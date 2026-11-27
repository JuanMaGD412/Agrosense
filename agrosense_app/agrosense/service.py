import threading
import uuid
from collections import deque

from .models import Reading, SimulationConfig
from .simulator import CoffeeFarmSimulator


class AgroSenseService:
    def __init__(self):
        self.lock = threading.RLock()
        self.sessions = {}
        self.subscribers = []
        self.history = deque(maxlen=30_000)
        self.last_session_metadata = None
        self.last_session_reason = None

    def generate_json(self, config: SimulationConfig) -> dict:
        rows = CoffeeFarmSimulator(config).generate_all()
        return {"metadata": {"app": "AgroSense", "mode": "synthetic_batch", "config": config.to_dict(),
                             "record_count": len(rows), "synthetic": True}, "readings": rows}

    def start_session(self, config: SimulationConfig, speed_ms: int) -> str:
        with self.lock:
            session_id = uuid.uuid4().hex[:10]
            simulator = CoffeeFarmSimulator(config)
            stop = threading.Event()
            self.history.clear()
            metadata = self._session_metadata(session_id, simulator)
            self.last_session_metadata = metadata
            self.last_session_reason = None
            thread = threading.Thread(target=self._run_session, args=(session_id, simulator, stop, speed_ms), daemon=True)
            self.sessions[session_id] = {"stop": stop, "thread": thread, "simulator": simulator, "metadata": metadata}
            subscribers = list(self.subscribers)
            for queue in subscribers:
                queue.append(metadata)
            thread.start()
            return session_id

    def _session_metadata(self, session_id, simulator):
        config = simulator.config
        sensors = [{"sensor_id": sensor[0], "zone_id": sensor[1], "x_m": sensor[2], "y_m": sensor[3]}
                   for sensor in simulator.sensors]
        return {"_event": "session", "session_id": session_id,
                "terrain": {"shape": config.terrain_shape, "width_m": config.terrain_width_m,
                            "length_m": config.terrain_length_m,
                            "vertices": [list(point) for point in config.terrain_vertices]},
                "sensors": sensors, "config": config.to_dict()}

    def _run_session(self, session_id, simulator, stop, speed_ms):
        config = simulator.config
        total_steps = int(config.days * 24 * 60 / config.interval_minutes) + 1
        for step in range(total_steps):
            if stop.is_set():
                return
            for reading in simulator.next_batch():
                self.publish(reading.to_dict())
            if step < total_steps - 1 and stop.wait(speed_ms / 1000):
                return
        self._complete_session(session_id, "completed")

    def _complete_session(self, session_id, reason):
        with self.lock:
            session = self.sessions.pop(session_id, None)
            if session is None:
                return
            self.last_session_metadata = session["metadata"]
            self.last_session_reason = reason
            subscribers = list(self.subscribers)
        event = {"_event": "complete", "session_id": session_id, "reason": reason}
        for queue in subscribers:
            queue.append(event)

    def stop_session(self, session_id: str) -> bool:
        with self.lock:
            session = self.sessions.get(session_id)
            if not session:
                return False
            session["stop"].set()
        self._complete_session(session_id, "stopped")
        return True

    def publish(self, reading: dict):
        with self.lock:
            self.history.append(reading)
            subscribers = list(self.subscribers)
        for queue in subscribers:
            try:
                queue.append(reading)
            except Exception:
                pass

    def subscribe(self):
        queue = deque(maxlen=1000)
        with self.lock:
            self.subscribers.append(queue)
            initial = list(self.history)
            active = next(reversed(self.sessions.values()), None) if self.sessions else None
            if active:
                initial.insert(0, active["metadata"])
            elif self.last_session_metadata:
                initial.insert(0, self.last_session_metadata)
                initial.append({"_event":"complete", "session_id":self.last_session_metadata["session_id"],
                                "reason":self.last_session_reason or "completed"})
        return queue, initial

    def unsubscribe(self, queue):
        with self.lock:
            if queue in self.subscribers:
                self.subscribers.remove(queue)

    def ingest(self, payload: dict) -> dict:
        required = ("sensor_id", "timestamp", "air_temperature_c", "relative_humidity_pct", "soil_moisture_pct", "precipitation_mm")
        if not all(key in payload for key in required):
            raise ValueError("Faltan campos requeridos para la lectura.")
        try:
            from datetime import datetime
            datetime.fromisoformat(str(payload["timestamp"]))
            temp = float(payload["air_temperature_c"])
            rh = float(payload["relative_humidity_pct"])
            soil = float(payload["soil_moisture_pct"])
            rain = float(payload["precipitation_mm"])
            zone = int(payload.get("zone_id", 1))
            x, y = float(payload.get("x_m", 0)), float(payload.get("y_m", 0))
        except (ValueError, TypeError) as exc:
            raise ValueError("La lectura contiene valores inválidos.") from exc
        if not -20 <= temp <= 60 or not 0 <= rh <= 100 or not 0 <= soil <= 100 or not 0 <= rain <= 500 or zone < 1:
            raise ValueError("La lectura está fuera de los límites admitidos por la API.")
        reading = Reading(str(payload["timestamp"]), str(payload["sensor_id"])[:40], zone, x, y, temp, rh, soil, rain, False, "external").to_dict()
        self.publish(reading)
        return reading
