"""Maximum contiguous environmental-stress episode using Kadane DP."""
from collections import defaultdict

from .common import usable_rows


def analyze(rows, minimum_cost_per_step=3.0):
    data = usable_rows(rows)
    per_zone_time = defaultdict(lambda: defaultdict(list))
    for row in data:
        timestamp = row.get("timestamp", "")
        severity = (max(0, 35-row["soil_moisture_pct"])
                    + 2*max(0, row["air_temperature_c"]-28)
                    + 0.5*max(0, row["relative_humidity_pct"]-95)
                    + max(0, row["precipitation_mm"]-8))
        per_zone_time[row["zone_id"]][timestamp].append(severity)
    episodes = []
    for zone, by_time in per_zone_time.items():
        points = [(time, sum(values)/len(values)) for time, values in sorted(by_time.items())]
        best_sum = current_sum = 0.0
        best_start = best_end = current_start = 0
        for i, (_, severity) in enumerate(points):
            contribution = severity - minimum_cost_per_step
            if current_sum <= 0:
                current_sum, current_start = contribution, i
            else:
                current_sum += contribution
            if current_sum > best_sum:
                best_sum, best_start, best_end = current_sum, current_start, i
        if best_sum > 0:
            episodes.append({"zone_id": zone, "start": points[best_start][0], "end": points[best_end][0],
                             "steps": best_end-best_start+1, "net_stress_score": round(best_sum, 3),
                             "mean_raw_severity": round(sum(value for _, value in points[best_start:best_end+1])/(best_end-best_start+1), 3)})
    episodes.sort(key=lambda item: item["net_stress_score"], reverse=True)
    return {"name": "Periodos de estrés persistente", "technique": "Máximo subarreglo contiguo (Kadane)",
            "state": "dp[i] = max(0, dp[i-1] + stress[i] - cost)", "base_case": "dp[0] = max(0, stress[0] - cost)",
            "episodes": episodes[:10], "cost_per_step": minimum_cost_per_step,
            "complexity": "O(n) para agregar las lecturas y O(T log T) para ordenar T instantes; Kadane usa O(1) estado adicional por zona.",
            "assumption": "Puntaje ilustrativo por humedad de suelo baja, calor, humedad del aire alta y lluvia intensa."}
