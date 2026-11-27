"""Random-hyperplane LSH for approximate nearest-neighbour anomaly scoring."""
import math
import random
from collections import defaultdict

from .common import FEATURES, usable_rows


def _features(data):
    matrix = []
    for row in data:
        values = []
        for key, (lo, hi) in FEATURES.items():
            values.append(max(0.0, min(1.0, (row[key]-lo)/(hi-lo))))
        matrix.append(values)
    return matrix


def _distance(a, b):
    return math.sqrt(sum((x-y)**2 for x, y in zip(a, b)))


def _signature(vector, planes):
    return tuple(1 if sum(x*w for x, w in zip(vector, plane)) >= 0 else 0 for plane in planes)


def analyze(rows, seed=41, tables=8, bits=6, neighbors=5):
    source = usable_rows(rows)
    # Bound the interactive demo for very large files while preserving deterministic coverage.
    cap = 15000
    if len(source) > cap:
        stride = len(source)/cap
        data = [source[int(i*stride)] for i in range(cap)]
    else:
        data = source
    n = len(data)
    if n < 2:
        return {"name": "Lecturas ambientalmente parecidas", "technique": "LSH con hiperplanos aleatorios", "indexed_rows": n, "results": []}
    vectors = _features(data)
    rng = random.Random(seed)
    planes = [[ [rng.gauss(0,1) for _ in FEATURES] for _ in range(bits)] for _ in range(tables)]
    buckets = []
    signatures = []
    for table_planes in planes:
        table = defaultdict(list)
        sigs = []
        for index, vector in enumerate(vectors):
            signature = _signature(vector, table_planes)
            table[signature].append(index);sigs.append(signature)
        buckets.append(table);signatures.append(sigs)
    # Retrieve candidates from equal and one-bit-neighbouring buckets.
    neighbor_ids, mean_distances = [], []
    for index, vector in enumerate(vectors):
        candidate_votes = defaultdict(int)
        for t in range(tables):
            sig = signatures[t][index]
            for other in buckets[t][sig]: candidate_votes[other] += 2
            for bit in range(bits):
                near = sig[:bit] + (1-sig[bit],) + sig[bit+1:]
                for other in buckets[t].get(near, ()): candidate_votes[other] += 1
        candidate_votes.pop(index, None)
        candidates = list(candidate_votes)
        if len(candidates) > 700:
            candidates = sorted(candidates, key=lambda other: (-candidate_votes[other], other))[:700]
        # A deterministic candidate fallback prevents empty buckets on small data.
        if len(candidates) < min(neighbors, n-1):
            for offset in range(1, min(n, neighbors+1)):
                candidates.append((index+offset) % n)
                candidates.append((index-offset) % n)
        candidates = set(candidates)
        ordered = sorted(((other, _distance(vector, vectors[other])) for other in candidates if other != index), key=lambda pair: pair[1])[:neighbors]
        neighbor_ids.append([other for other, _ in ordered])
        mean_distances.append(sum(distance for _, distance in ordered)/len(ordered) if ordered else 0.0)
    worst = sorted(range(n), key=lambda i: mean_distances[i], reverse=True)[:min(12,n)]

    # Empirical recall@k against exact search on a small deterministic audit subset.
    audit = list(range(min(n, 80)))
    recalls = []
    for index in audit:
        exact = sorted((other for other in range(n) if other != index), key=lambda other: _distance(vectors[index], vectors[other]))[:neighbors]
        found = set(neighbor_ids[index])
        recalls.append(len(found & set(exact))/max(1,len(exact)))
    recall = round(sum(recalls)/len(recalls), 4) if recalls else None
    return {"name": "Lecturas ambientalmente parecidas", "technique": "LSH con hiperplanos aleatorios",
            "indexed_rows": n, "source_rows": len(source), "truncated_for_demo": len(source)>cap,
            "tables": tables, "bits_per_table": bits, "neighbors_k": neighbors,
            "recall_at_k_sample": recall,
            "audit_queries": len(recalls), "top_outliers_by_mean_neighbor_distance": [
                {"sensor_id": data[i].get("sensor_id"), "timestamp": data[i].get("timestamp"), "mean_neighbor_distance": round(mean_distances[i],5), "nearest_sensor_ids": [data[j].get("sensor_id") for j in neighbor_ids[i]]}
                for i in worst],
            "quality_note": ("Recall bajo en esta auditoría: los vecinos aproximados pueden ser poco fiables." if recall is not None and recall < 0.5 else "Recall de auditoría aceptable para esta muestra; revisar con más conjuntos."),
            "complexity_note": "Indexa firmas en varias tablas; la búsqueda revisa candidatos por colisión. El recall se estima contra búsqueda exacta en hasta 80 consultas.",
            "interpretation": "Una distancia media alta a vecinos puede señalar una lectura ambiental aislada; calibrar escalas y revisar recall antes de usar resultados."}
