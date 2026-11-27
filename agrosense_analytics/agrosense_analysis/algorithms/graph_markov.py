"""Spatial k-nearest-neighbour graph, local contrast and PageRank walk."""
import math
from collections import defaultdict, deque

from .common import FEATURES, usable_rows


def analyze(rows, k=3, damping=0.85, iterations=80):
    data = usable_rows(rows)
    latest = {}
    for row in data:
        if row["sensor_id"] not in latest or row.get("timestamp", "") >= latest[row["sensor_id"]].get("timestamp", ""):
            latest[row["sensor_id"]] = row
    nodes = sorted(latest)
    if not nodes:
        return {"name": "Desviación en sensores próximos", "node_count": 0, "edge_count": 0, "flagged_sensors": []}
    adjacency = {node: set() for node in nodes}
    for node in nodes:
        origin = latest[node]
        nearest = sorted((other for other in nodes if other != node), key=lambda other:
                          (latest[other]["x_m"]-origin["x_m"])**2 + (latest[other]["y_m"]-origin["y_m"])**2)[:max(1, k)]
        for other in nearest:
            adjacency[node].add(other)
            adjacency[other].add(node)
    # Random walk with teleportation; power iteration converges to a stationary distribution.
    rank = {node: 1 / len(nodes) for node in nodes}
    for _ in range(iterations):
        next_rank = {node: (1-damping)/len(nodes) for node in nodes}
        dangling = sum(rank[node] for node in nodes if not adjacency[node])
        for node in nodes:
            next_rank[node] += damping * dangling / len(nodes)
            if adjacency[node]:
                share = damping * rank[node] / len(adjacency[node])
                for neighbor in adjacency[node]:
                    next_rank[neighbor] += share
        rank = next_rank

    # Contrast each sensor's latest values against the local neighbourhood.
    thresholds = {"air_temperature_c": 3.0, "relative_humidity_pct": 18.0, "soil_moisture_pct": 18.0}
    scores = {}
    for node in nodes:
        neighbors = adjacency[node]
        deviations = []
        for key, threshold in thresholds.items():
            peer_mean = sum(latest[n][key] for n in neighbors) / len(neighbors) if neighbors else latest[node][key]
            deviations.append((key, abs(latest[node][key]-peer_mean), threshold))
        flagged = [key for key, delta, threshold in deviations if delta >= threshold]
        scores[node] = {"sensor_id": node, "anomalous_variables": flagged,
                        "max_neighbor_deviation": round(max((delta/threshold for _, delta, threshold in deviations), default=0), 3),
                        "neighbors": sorted(neighbors), "pagerank_stationary_probability": round(rank[node], 6),
                        "zone_id": latest[node]["zone_id"], "x_m": latest[node]["x_m"], "y_m": latest[node]["y_m"]}
    flagged_nodes = {node for node in nodes if scores[node]["anomalous_variables"]}
    clusters, seen = [], set()
    for root in sorted(flagged_nodes):
        if root in seen:
            continue
        queue, group = deque([root]), []
        seen.add(root)
        while queue:
            current = queue.popleft(); group.append(current)
            for neighbor in adjacency[current] & flagged_nodes:
                if neighbor not in seen:
                    seen.add(neighbor); queue.append(neighbor)
        clusters.append(sorted(group))
    cluster_details = []
    for group in clusters:
        zone_counts = defaultdict(int)
        for node in group:
            zone_counts[scores[node]["zone_id"]] += 1
        priority = sum(scores[node]["max_neighbor_deviation"] * rank[node] for node in group)
        cluster_details.append({"sensors":group, "zones":sorted(zone_counts), "sensor_count":len(group),
                                "pagerank_mass":round(sum(rank[node] for node in group),6),
                                "mean_local_deviation_score":round(sum(scores[node]["max_neighbor_deviation"] for node in group)/len(group),3),
                                "priority_score":round(priority,6)})
    cluster_details.sort(key=lambda item:item["priority_score"],reverse=True)
    return {"name": "Desviación en sensores próximos", "technique": "Grafo k-NN espacial + caminata aleatoria/PageRank",
            "node_count": len(nodes), "edge_count": sum(map(len, adjacency.values()))//2, "k_neighbors": k,
            "latest_timestamp": max((row.get("timestamp", "") for row in latest.values()), default=""),
            "stationary_distribution": {node: round(rank[node], 6) for node in nodes},
            "flagged_sensors": [scores[node] for node in sorted(flagged_nodes)], "spatial_clusters": clusters,
            "cluster_details":cluster_details,
            "assumption": "Contraste local en la lectura más reciente; umbrales educativos, no límites agronómicos.",
            "interpretation": "Aristas unen sensores cercanos. PageRank aproxima la distribución estacionaria; grupos conectados de sensores con desviación local sugieren zonas para inspeccionar."}
