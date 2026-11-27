"""Deterministic, educational synthetic-data model; not an agronomic forecast."""
import math
import random
from datetime import timedelta

from .models import Reading, SimulationConfig, parse_timestamp


class CoffeeFarmSimulator:
    def __init__(self, config: SimulationConfig):
        self.config = config
        self.rng = random.Random(config.seed)
        vertices = config.terrain_vertices if config.terrain_shape == "poligonal" else (
            (0, 0), (config.terrain_width_m, 0),
            (config.terrain_width_m, config.terrain_length_m), (0, config.terrain_length_m),
        )
        locations = list(config.sensor_positions) if config.sensor_positions else self._auto_positions(vertices)
        max_x = max(point[0] for point in vertices) or 1
        zone_count = max(1, min(4, config.sensors))
        self.sensors = []
        for i, (x, y) in enumerate(locations):
            zone = min(zone_count, int(x / max_x * zone_count) + 1)
            self.sensors.append((f"S{i + 1:03d}", zone, round(x, 1), round(y, 1),
                                 self.rng.uniform(-0.8, 0.8), self.rng.uniform(-3.5, 3.5)))
        self.soil = [self.rng.uniform(42, 58) for _ in self.sensors]
        self.tick = 0
        self.rain_left = 0
        self.rain_rate = 0.0
        self.event_start = max(2, int((config.days * 24 * 60 / config.interval_minutes) * 0.35))
        self.event_end = max(self.event_start + 1, int((config.days * 24 * 60 / config.interval_minutes) * 0.70))
        self.event_zone = self.rng.choice(sorted({sensor[1] for sensor in self.sensors}))

    def _auto_positions(self, polygon):
        """Spread points over the plot with deterministic farthest-point sampling."""
        cfg = self.config
        max_x = max(x for x, _ in polygon)
        max_y = max(y for _, y in polygon)
        candidates = []
        grid = 35
        for ix in range(grid):
            for iy in range(grid):
                x = (ix + 0.5) * max_x / grid
                y = (iy + 0.5) * max_y / grid
                if _inside_polygon((x, y), polygon):
                    candidates.append((x, y))
        if len(candidates) < cfg.sensors:
            raise ValueError("El terreno es demasiado pequeño para distribuir los sensores.")
        # Start in a seed-selected location, then maximize distance to the selected set.
        selected = [candidates.pop(self.rng.randrange(len(candidates)))]
        while len(selected) < cfg.sensors:
            best = max(candidates, key=lambda p: min((p[0]-q[0])**2 + (p[1]-q[1])**2 for q in selected))
            candidates.remove(best)
            selected.append(best)
        return selected

    def next_batch(self) -> list[Reading]:
        cfg = self.config
        now = parse_timestamp(cfg.start) + timedelta(minutes=self.tick * cfg.interval_minutes)
        hour = now.hour + now.minute / 60
        day = self.tick * cfg.interval_minutes / 1440
        # Approximate cooler highland conditions from altitude; bounded for stability.
        altitude_cooling = max(-2.5, min(2.5, (cfg.altitude_m - 1500) * 0.0055))
        seasonal = 0.8 * math.sin(2 * math.pi * day / 30)
        daily = math.sin(2 * math.pi * (hour - 9) / 24)
        base_temp = 19.5 - altitude_cooling + 3.8 * daily + seasonal + self.rng.gauss(0, 0.25)

        if self.rain_left <= 0 and self.rng.random() < 0.045:
            self.rain_left = self.rng.randint(2, 8)
            self.rain_rate = self.rng.uniform(0.4, 2.2)
        rain = self.rain_rate + self.rng.uniform(0, 0.25) if self.rain_left > 0 else 0.0
        self.rain_left = max(0, self.rain_left - 1)
        if cfg.scenario == "lluvia intensa" and self.event_start <= self.tick <= self.event_end:
            rain = max(rain, self.rng.uniform(5, 12))

        daylight = max(0.0, math.sin(math.pi * (hour - 6) / 12))
        base_rh = max(45, min(98, 81 - 1.0 * (base_temp - 19) + (9 if rain else 0) + self.rng.gauss(0, 1.4)))
        batch = []
        for idx, (sensor_id, zone, x, y, temp_offset, rh_offset) in enumerate(self.sensors):
            shade = cfg.shade_pct / 100
            temp = base_temp + temp_offset - 1.5 * shade + self.rng.gauss(0, 0.28)
            rh = max(35, min(100, base_rh + rh_offset + 4 * shade + self.rng.gauss(0, 1.2)))
            evap = max(0.03, 0.12 * daylight + 0.012 * max(temp - 20, 0) - 0.035 * shade)
            self.soil[idx] = max(8, min(cfg.soil_capacity_pct + 18, self.soil[idx] + rain * 1.15 - evap + self.rng.gauss(0, 0.28)))
            anomaly = False
            active = self.event_start <= self.tick <= self.event_end and zone == self.event_zone
            if active and cfg.scenario == "sequía localizada":
                self.soil[idx] = max(7, self.soil[idx] - 2.4)
                anomaly = True
            elif active and cfg.scenario == "exceso de humedad":
                self.soil[idx] = min(95, self.soil[idx] + 2.0)
                anomaly = True
            elif self.event_start <= self.tick <= self.event_end and cfg.scenario == "ola de calor":
                temp += 4.5
                rh = max(25, rh - 10)
                anomaly = True
            elif self.event_start <= self.tick <= self.event_end and cfg.scenario == "lluvia intensa":
                anomaly = True
            batch.append(Reading(
                timestamp=now.isoformat(timespec="seconds"), sensor_id=sensor_id, zone_id=zone,
                x_m=x, y_m=y, air_temperature_c=round(temp, 2),
                relative_humidity_pct=round(rh, 2), soil_moisture_pct=round(self.soil[idx], 2),
                precipitation_mm=round(rain, 2), is_injected_anomaly=anomaly,
            ))
        self.tick += 1
        return batch

    def generate_all(self) -> list[dict]:
        steps = int(self.config.days * 24 * 60 / self.config.interval_minutes) + 1
        return [reading.to_dict() for _ in range(steps) for reading in self.next_batch()]


def _inside_polygon(point, polygon):
    x, y = point
    inside = False
    previous = polygon[-1]
    for current in polygon:
        x1, y1 = previous
        x2, y2 = current
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / ((y2 - y1) or 1e-12) + x1:
            inside = not inside
        previous = current
    return inside
