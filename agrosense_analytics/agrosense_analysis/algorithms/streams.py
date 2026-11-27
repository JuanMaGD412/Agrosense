"""One-pass online moments (Welford) with previous-state outlier flags."""
from collections import Counter, defaultdict

from .common import FEATURES, usable_rows


class Moments:
    def __init__(self):
        self.n = 0
        self.mean = 0.0
        self.m2 = 0.0

    def add(self, value):
        self.n += 1
        delta = value - self.mean
        self.mean += delta / self.n
        self.m2 += delta * (value - self.mean)

    @property
    def variance(self):
        return self.m2 / (self.n - 1) if self.n > 1 else 0.0


class DataStreamAnalyzer:
    def __init__(self):
        self.count = 0
        self.stats = {key: Moments() for key in FEATURES}
        self.sensor_stats = defaultdict(lambda: {key: Moments() for key in FEATURES})
        self.sensor_outliers = Counter()
        self.outlier_counts = Counter()

    def update(self, row):
        self.count += 1
        sensor_stats = self.sensor_stats[row.get("sensor_id", "?")]
        for key, (low, high) in FEATURES.items():
            value = float(row[key])
            stat = self.stats[key]
            local = sensor_stats[key]
            if local.n >= 8:
                sd = local.variance ** 0.5
                if sd and abs(value - local.mean) > 3 * sd:
                    self.outlier_counts[key] += 1
                    self.sensor_outliers[row.get("sensor_id", "?")] += 1
            stat.add(value)
            local.add(value)

    def summary(self):
        return {"processed_rows": self.count,
                "variables": {key: {"count": v.n, "mean": round(v.mean, 4), "variance": round(v.variance, 4)} for key, v in self.stats.items()},
                "outlier_counts_3sigma": dict(self.outlier_counts),
                "top_sensors_by_outliers": self.sensor_outliers.most_common(8),
                "sensors_tracked": len(self.sensor_stats),
                "state_size": f"O(sensores × {len(self.stats)} variables)",
                "method": "Media y varianza incremental de Welford por sensor; cada lectura se contrasta con su propio historial antes de actualizarlo."}


def analyze(rows):
    data = usable_rows(rows)
    engine = DataStreamAnalyzer()
    for row in data:
        engine.update(row)
    return {"name": "Variación frente al historial", "technique": "Momentos incrementales de Welford", **engine.summary(),
            "interpretation": "Una pasada por las lecturas; la memoria depende del número de sensores y variables, no del tamaño total del historial."}
