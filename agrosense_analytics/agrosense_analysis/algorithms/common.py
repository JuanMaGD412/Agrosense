FEATURES = {
    "air_temperature_c": (-10.0, 55.0),
    "relative_humidity_pct": (0.0, 100.0),
    "soil_moisture_pct": (0.0, 100.0),
    "precipitation_mm": (0.0, 50.0),
}


def usable_rows(rows):
    result = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("sensor_id"):
            continue
        if any(row.get(key) in (None, "") for key in FEATURES):
            continue
        try:
            copy = dict(row)
            for key in FEATURES:
                copy[key] = float(copy[key])
            copy["zone_id"] = int(copy.get("zone_id", 1))
            copy["x_m"] = float(copy.get("x_m", 0))
            copy["y_m"] = float(copy.get("y_m", 0))
            result.append(copy)
        except (ValueError, TypeError):
            continue
    return result
