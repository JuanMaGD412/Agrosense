from dataclasses import fields
from datetime import datetime

from .models import SimulationConfig

SCENARIOS = {"normal", "sequía localizada", "exceso de humedad", "ola de calor", "lluvia intensa"}


def config_from_payload(payload: dict) -> SimulationConfig:
    allowed = {f.name for f in fields(SimulationConfig)}
    values = {key: value for key, value in payload.items() if key in allowed}
    try:
        config = SimulationConfig(
            days=float(values.get("days", 2)),
            interval_minutes=int(values.get("interval_minutes", 30)),
            sensors=int(values.get("sensors", 12)),
            seed=int(values.get("seed", 42)),
            scenario=str(values.get("scenario", "normal")),
            start=str(values.get("start", "2026-01-15T00:00")),
            altitude_m=int(values.get("altitude_m", 1600)),
            shade_pct=int(values.get("shade_pct", 45)),
            soil_capacity_pct=int(values.get("soil_capacity_pct", 55)),
            terrain_shape=str(values.get("terrain_shape", "rectangular")),
            terrain_width_m=float(values.get("terrain_width_m", 100)),
            terrain_length_m=float(values.get("terrain_length_m", 80)),
            terrain_vertices=tuple((float(p[0]), float(p[1])) for p in values.get("terrain_vertices", [])),
            sensor_positions=tuple((float(p[0]), float(p[1])) for p in values.get("sensor_positions", [])),
        )
        datetime.fromisoformat(config.start)
    except (ValueError, TypeError) as exc:
        raise ValueError("Revisa que los parámetros tengan un formato válido.") from exc
    if not 0.25 <= config.days <= 30:
        raise ValueError("La duración debe estar entre 0.25 y 30 días.")
    if not 5 <= config.interval_minutes <= 1440:
        raise ValueError("El intervalo debe estar entre 5 y 1440 minutos.")
    if not 1 <= config.sensors <= 100:
        raise ValueError("Usa entre 1 y 100 sensores.")
    if not 0 <= config.seed <= 2**32 - 1:
        raise ValueError("La semilla debe estar entre 0 y 4,294,967,295.")
    if config.scenario not in SCENARIOS:
        raise ValueError("Escenario desconocido.")
    if not 800 <= config.altitude_m <= 2400:
        raise ValueError("La altitud simulada debe estar entre 800 y 2400 m.")
    if not 0 <= config.shade_pct <= 90:
        raise ValueError("La sombra debe estar entre 0 y 90%.")
    if not 25 <= config.soil_capacity_pct <= 80:
        raise ValueError("La capacidad de retención simulada debe estar entre 25 y 80%.")
    if config.terrain_shape not in {"rectangular", "poligonal"}:
        raise ValueError("La forma del terreno no es válida.")
    if not 10 <= config.terrain_width_m <= 5000 or not 10 <= config.terrain_length_m <= 5000:
        raise ValueError("El ancho y el largo deben estar entre 10 y 5000 metros.")
    if config.terrain_shape == "poligonal" and len(config.terrain_vertices) < 3:
        raise ValueError("El terreno poligonal debe tener al menos 3 vértices.")
    vertices = config.terrain_vertices if config.terrain_shape == "poligonal" else (
        (0, 0), (config.terrain_width_m, 0),
        (config.terrain_width_m, config.terrain_length_m), (0, config.terrain_length_m),
    )
    if any(x < 0 or y < 0 or x > config.terrain_width_m or y > config.terrain_length_m for x, y in vertices):
        raise ValueError("Todos los vértices deben estar dentro de las dimensiones del terreno.")
    if config.sensor_positions:
        if len(config.sensor_positions) > 100:
            raise ValueError("Puedes ubicar manualmente hasta 100 sensores.")
        if any(x < 0 or y < 0 or x > config.terrain_width_m or y > config.terrain_length_m for x, y in config.sensor_positions):
            raise ValueError("Todos los sensores deben estar dentro de las dimensiones del terreno.")
        if any(not _inside_polygon(point, vertices) for point in config.sensor_positions):
            raise ValueError("Hay sensores ubicados fuera del polígono del terreno.")
        config = SimulationConfig(**{**config.to_dict(), "sensors": len(config.sensor_positions)})
    record_count = (int(config.days * 24 * 60 / config.interval_minutes) + 1) * config.sensors
    if record_count > 200_000:
        raise ValueError("Esta combinación generaría más de 200.000 lecturas. Reduce duración, sensores o frecuencia para que el JSON sea manejable.")
    return config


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
