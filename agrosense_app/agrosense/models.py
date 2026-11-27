from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class SimulationConfig:
    days: float = 2
    interval_minutes: int = 30
    sensors: int = 12
    seed: int = 42
    scenario: str = "normal"
    start: str = "2026-01-15T00:00"
    altitude_m: int = 1600
    shade_pct: int = 45
    soil_capacity_pct: int = 55
    terrain_shape: str = "rectangular"
    terrain_width_m: float = 100
    terrain_length_m: float = 80
    terrain_vertices: tuple[tuple[float, float], ...] = ()
    sensor_positions: tuple[tuple[float, float], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Reading:
    timestamp: str
    sensor_id: str
    zone_id: int
    x_m: float
    y_m: float
    air_temperature_c: float
    relative_humidity_pct: float
    soil_moisture_pct: float
    precipitation_mm: float
    is_injected_anomaly: bool = False
    source: str = "simulation"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value)
