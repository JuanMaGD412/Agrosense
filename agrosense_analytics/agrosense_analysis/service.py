import threading
from collections import deque

from .algorithms.pipeline import analyze_all
from .algorithms.streams import DataStreamAnalyzer
from .algorithms.common import usable_rows
from .connectors.simulator_client import SimulatorClient


class AnalyticsService:
    def __init__(self):
        self.lock = threading.RLock()
        self.rows = deque(maxlen=30_000)
        self.stream_engine = DataStreamAnalyzer()
        self.subscribers = []
        self.client = None
        self.pump_thread = None
        self.last_analysis = None
        self.live_status = "idle"
        self.source_error = ""
        self.live_context = None

    def analyze_json(self, rows, seed=42, source_metadata=None):
        valid = usable_rows(rows)
        result = analyze_all(valid, seed=seed, include_spark=True)
        result["metadata"]["source"] = "json"
        result["metadata"]["terrain"] = self._terrain_from_metadata(source_metadata, valid)
        with self.lock:
            self.last_analysis = result
            self.rows = deque(valid[-30_000:], maxlen=30_000)
        return result

    def _terrain_from_metadata(self, metadata, rows):
        metadata = metadata if isinstance(metadata, dict) else {}
        config = metadata.get("config", metadata)
        if not isinstance(config, dict): config = {}
        sensor_map = {}
        for row in rows:
            sensor_map[row["sensor_id"]] = {"sensor_id":row["sensor_id"], "zone_id":row["zone_id"], "x_m":row["x_m"], "y_m":row["y_m"]}
        raw_positions=config.get("sensor_positions") or list(sensor_map.values())
        positions=[]
        for index, position in enumerate(raw_positions):
            if isinstance(position, dict):
                positions.append(position)
            elif isinstance(position, (list, tuple)) and len(position)>=2:
                sensor_id=f"S{index+1:03d}"
                measured=sensor_map.get(sensor_id,{})
                positions.append({"sensor_id":sensor_id,"zone_id":measured.get("zone_id",1),"x_m":position[0],"y_m":position[1]})
        return {"shape":config.get("terrain_shape","rectangular"), "width_m":config.get("terrain_width_m",100),
                "length_m":config.get("terrain_length_m",80), "vertices":config.get("terrain_vertices",[]),
                "sensors":positions}

    def connect_live(self, base_url):
        self.disconnect_live()
        client = SimulatorClient(base_url)
        client.connect()
        with self.lock:
            self.rows.clear()
            self.stream_engine = DataStreamAnalyzer()
            self.live_context = None
            self.client = client
            self.live_status = "connected_waiting"
            self.source_error = ""
        self.pump_thread = threading.Thread(target=client.pump,
            args=(self._receive_reading, self._source_error, self._live_complete, self._live_stopped, self._receive_session), daemon=True, name="agrosense-live-source")
        self.pump_thread.start()
        return {"status":"connected", "message":"Conectado al flujo. Inicia la simulación desde AgroSense."}

    def disconnect_live(self):
        with self.lock:
            client = self.client
            self.client = None
            if client:
                self.live_status = "stopping"
        if client:
            client.stop()
        with self.lock:
            self.live_status = "idle"

    def _source_error(self, message):
        with self.lock:
            client = self.client
            self.client = None
            self.source_error = message
            self.live_status = "error"
        if client:
            client.stop()
        self._broadcast({"type":"error", "message":message})

    def _live_complete(self):
        with self.lock:
            self.live_status = "completed"
            self.client = None
        self._broadcast({"type":"complete"})

    def _live_stopped(self):
        with self.lock:
            self.live_status = "stopped"
            self.client = None
        self._broadcast({"type":"stopped"})

    def _receive_session(self, context):
        terrain=context.get("terrain",{})
        with self.lock:
            self.live_context={**terrain,"sensors":context.get("sensors",[])}
            if self.live_status=="connected_waiting": self.live_status="receiving"
        self._broadcast({"type":"session","terrain":terrain,"sensors":context.get("sensors",[]),"config":context.get("config",{})})

    def _receive_reading(self, row):
        valid = usable_rows([row])
        if not valid:
            return
        normalized = valid[0]
        with self.lock:
            self.rows.append(normalized)
            self.stream_engine.update(normalized)
            summary = self.stream_engine.summary()
            if self.live_status=="connected_waiting": self.live_status="receiving"
        self._broadcast({"type":"reading", "reading":normalized, "stream_summary":summary})

    def live_snapshot(self):
        with self.lock:
            return list(self.rows), self.stream_engine.summary(), self.live_status, self.source_error, self.live_context

    def analyze_live(self, seed=42):
        rows, stream_summary, status, error, context = self.live_snapshot()
        if not rows:
            raise ValueError("Aún no han llegado lecturas del simulador.")
        result = analyze_all(rows, seed=seed, include_spark=True)
        result["metadata"].update({"source":"live_buffer", "buffered_rows":len(rows), "live_status":status})
        result["metadata"]["terrain"] = context or self._terrain_from_metadata(None, rows)
        result["modules"]["data_streams_live"] = {"name":"Variación ambiental acumulada en vivo", **stream_summary}
        if error:
            result["metadata"]["source_error"] = error
        with self.lock:
            self.last_analysis = result
        return result

    def subscribe(self):
        queue = deque(maxlen=1200)
        with self.lock:
            self.subscribers.append(queue)
        return queue

    def unsubscribe(self, queue):
        with self.lock:
            if queue in self.subscribers:
                self.subscribers.remove(queue)

    def _broadcast(self, event):
        with self.lock:
            subscribers=list(self.subscribers)
        for queue in subscribers:
            queue.append(event)

    def status(self):
        with self.lock:
            return {"live_status":self.live_status, "rows_buffered":len(self.rows),
                    "source_error":self.source_error, "live_context":self.live_context,
                    "latest_readings":list(self.rows)[-7:],
                    "last_analysis":self.last_analysis}
