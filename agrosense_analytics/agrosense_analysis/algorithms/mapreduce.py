"""Zone-level MapReduce with an optional process-parallel map stage."""
import os
import time
from concurrent.futures import ProcessPoolExecutor

from .common import FEATURES, usable_rows


def map_chunk(rows):
    partial = {}
    for row in rows:
        key = str(row["zone_id"])
        aggregate = partial.setdefault(key, {"count": 0, **{name: 0.0 for name in FEATURES}})
        aggregate["count"] += 1
        for name in FEATURES:
            aggregate[name] += row[name]
    return partial


def reduce_partials(partials):
    reduced = {}
    for partial in partials:
        for key, values in partial.items():
            target = reduced.setdefault(key, {"count": 0, **{name: 0.0 for name in FEATURES}})
            target["count"] += values["count"]
            for name in FEATURES:
                target[name] += values[name]
    return {zone: {"reading_count": values["count"], **{f"mean_{name}": round(values[name]/values["count"], 4) for name in FEATURES}}
            for zone, values in sorted(reduced.items(), key=lambda item: int(item[0]))}


def analyze(rows, parallel=True, chunk_size=2500):
    data = usable_rows(rows)
    started = time.perf_counter()
    chunks = [data[i:i+chunk_size] for i in range(0, len(data), chunk_size)] or [[]]
    workers = min(len(chunks), os.cpu_count() or 1, 4)
    used_parallel = bool(parallel and workers > 1 and len(data) >= chunk_size * 2)
    if used_parallel:
        try:
            with ProcessPoolExecutor(max_workers=workers) as pool:
                partials = list(pool.map(map_chunk, chunks))
        except Exception:
            partials = [map_chunk(chunk) for chunk in chunks]
            used_parallel = False
    else:
        partials = [map_chunk(chunk) for chunk in chunks]
    result = reduce_partials(partials)
    return {"name": "Resumen paralelo por zonas", "technique": "Map por bloques + Reduce por zona",
            "rows_processed": len(data), "mapper_chunks": len(chunks), "workers": workers if used_parallel else 1,
            "parallel_execution": used_parallel, "map_output_key": "zone_id",
            "map_value": "conteo y sumas de las cuatro variables", "zones": result,
            "elapsed_seconds": round(time.perf_counter()-started, 4),
            "cost": "O(n) trabajo total; cada mapper procesa su bloque y el reducer combina resultados por zona."}
