"""Reservoir sampling and finite-population mean estimates."""
import math
import random

from .common import FEATURES, usable_rows


def analyze(rows, sample_size=400, seed=42, confidence=0.95):
    data = usable_rows(rows)
    k = min(max(1, int(sample_size)), len(data))
    reservoir = []
    rng = random.Random(int(seed))
    for i, row in enumerate(data):
        if i < k:
            reservoir.append(row)
        else:
            j = rng.randrange(i + 1)
            if j < k:
                reservoir[j] = row
    means = {}
    delta = 1.0 - confidence
    for name, (low, high) in FEATURES.items():
        mean = sum(row[name] for row in reservoir) / k if k else 0.0
        # Hoeffding bound is conservative and assumes values lie in the declared range.
        epsilon = (high - low) * math.sqrt(math.log(2 / delta) / (2 * k)) if k and k < len(data) else 0.0
        means[name] = {"sample_mean": round(mean, 4), "hoeffding_error_bound": round(epsilon, 4),
                       "range_assumption": [low, high], "estimate_interval": [round(max(low, mean-epsilon), 4), round(min(high, mean+epsilon), 4)]}
    return {"name": "Estimación representativa", "technique": "Reservoir sampling (Algorithm R)",
            "total_rows": len(data), "sample_size": k, "seed": int(seed), "confidence": confidence,
            "per_reading_inclusion_probability": round(k/len(data), 8) if data else 0,
            "hoeffding_failure_probability_bound": round(delta, 4),
            "memory_complexity": f"O({k}) lecturas", "means": means,
            "interpretation": "El reservorio conserva una muestra uniforme del flujo. El margen Hoeffding es conservador y depende de los rangos declarados."}
