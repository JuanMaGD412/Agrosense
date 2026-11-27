"""Runs the independent course techniques against one validated dataset."""
import time

from . import ann_lsh, dynamic_programming, graph_markov, mapreduce, randomized, spark, streams
from .common import usable_rows

MAX_ANALYSIS_ROWS = 200_000


def analyze_all(rows, seed=42, include_spark=True):
    data = usable_rows(rows)
    if len(data) > MAX_ANALYSIS_ROWS:
        raise ValueError(f"El análisis está limitado a {MAX_ANALYSIS_ROWS:,} lecturas por ejecución.")
    if not data:
        raise ValueError("No hay lecturas válidas para analizar.")
    started = time.perf_counter()
    modules = [
        ("randomized", lambda: randomized.analyze(data, seed=seed)),
        ("data_streams", lambda: streams.analyze(data)),
        ("graphs_markov", lambda: graph_markov.analyze(data)),
        ("mapreduce", lambda: mapreduce.analyze(data)),
        ("dynamic_programming", lambda: dynamic_programming.analyze(data)),
        ("ann_lsh", lambda: ann_lsh.analyze(data, seed=seed)),
    ]
    results = {}
    for key, run in modules:
        try:
            results[key] = run()
        except Exception as exc:
            results[key] = {"name": key, "error": f"{type(exc).__name__}: {exc}"}
    if include_spark:
        try:
            results["spark"] = spark.analyze(data)
        except Exception as exc:
            results["spark"] = {"name": "Apache Spark", "available": False, "error": f"{type(exc).__name__}: {exc}"}
    return {"metadata": {"app": "AgroSense Analytics", "rows_received": len(rows), "valid_rows": len(data),
                          "sensors": len({row['sensor_id'] for row in data}),
                          "zones": len({row['zone_id'] for row in data}), "seed": seed,
                          "elapsed_seconds": round(time.perf_counter()-started, 4)}, "modules": results}
