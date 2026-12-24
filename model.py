"""Spatial clustering in kilometres; one shared great-circle distance matrix."""
from math import radians, sin, cos, asin, sqrt, isfinite
from collections import deque, Counter
from functools import lru_cache
from time import perf_counter

try:
    import numpy as np
    from sklearn.cluster import OPTICS, HDBSCAN
    import sklearn
except (ImportError, OSError):
    np = None
    OPTICS = HDBSCAN = None
    sklearn = None

EARTH_KM = 6371.0088
ALGORITHMS = ("dbscan", "optics", "hdbscan")


def available_algorithms():
    return {"dbscan": True, "optics": OPTICS is not None, "hdbscan": HDBSCAN is not None}


def haversine(a, b):
    la, lo = map(radians, a)
    lb, lob = map(radians, b)
    h = sin((lb-la)/2)**2 + cos(la)*cos(lb)*sin((lob-lo)/2)**2
    return EARTH_KM * 2 * asin(sqrt(max(0, min(1, h))))


@lru_cache(maxsize=2)
def distance_matrix(points):
    if not all(len(p) == 2 and all(isfinite(x) for x in p) and -90 <= p[0] <= 90 and -180 <= p[1] <= 180 for p in points):
        raise ValueError("Invalid GPS coordinate")
    if np is not None:
        coords = np.radians(np.asarray(points, dtype=float).reshape(-1, 2))
        lat, lon = coords.T
        h = np.sin((lat[:, None]-lat[None, :])/2)**2
        h += np.cos(lat[:, None])*np.cos(lat[None, :])*np.sin((lon[:, None]-lon[None, :])/2)**2
        d = EARTH_KM * 2 * np.arcsin(np.sqrt(np.clip(h, 0, 1)))
        np.fill_diagonal(d, 0)
        d.setflags(write=False)
        return d
    return [[haversine(a, b) for b in points] for a in points]


def dbscan(points, eps=1, min_samples=4, distances=None):
    if not isfinite(eps) or eps <= 0 or min_samples < 1:
        raise ValueError("Invalid DBSCAN parameters")
    n = len(points)
    distances = distances if distances is not None else distance_matrix(tuple(map(tuple, points)))
    if np is not None and isinstance(distances, np.ndarray):
        neighbors = [np.flatnonzero(row <= eps).tolist() for row in distances]
    else:
        neighbors = [[j for j,d in enumerate(row) if d <= eps] for row in distances]
    labels = [-2]*n
    cid = 0
    for i in range(n):
        if labels[i] != -2: continue
        if len(neighbors[i]) < min_samples:
            labels[i] = -1
            continue
        labels[i] = cid
        queue, queued = deque(neighbors[i]), set(neighbors[i])
        while queue:
            j = queue.popleft()
            if labels[j] == -1: labels[j] = cid
            if labels[j] != -2: continue
            labels[j] = cid
            if len(neighbors[j]) >= min_samples:
                for k in neighbors[j]:
                    if k not in queued:
                        queued.add(k)
                        queue.append(k)
        cid += 1
    return labels, distances


def summarize(labels, distances):
    labels = list(labels)
    groups = {}
    for i,c in enumerate(labels):
        if c >= 0: groups.setdefault(c,[]).append(i)
    clustered = sum(map(len, groups.values()))
    noise = labels.count(-1)
    silhouettes = []
    if len(groups) >= 2 and len(groups) < clustered:
        for c, members in groups.items():
            for i in members:
                if len(members) <= 1:
                    silhouettes.append(0.0); continue
                a = sum(distances[i][j] for j in members if i!=j)/(len(members)-1)
                b = min(sum(distances[i][j] for j in other)/len(other)
                        for k,other in groups.items() if k!=c)
                silhouettes.append(float((b-a)/max(a,b)) if max(a,b)>0 else 0)
    total = len(labels)
    s = sum(silhouettes)/len(silhouettes) if silhouettes else None
    return {"clusters": len(groups), "noise": noise, "clustered": clustered,
            "total": total, "noise_ratio": round(noise/total, 6) if total else None,
            "clustered_ratio": round(clustered/total, 6) if total else None,
            "noise_pct": round(100*noise/total, 2) if total else None,
            "clustered_pct": round(100*clustered/total, 2) if total else None,
            "silhouette": round(s, 3) if s is not None else None,
            "silhouette_n": clustered if s is not None else 0,
            "cluster_sizes": dict(Counter(c for c in labels if c>=0))}


def fit(points, algorithm="dbscan", eps=1.0, min_samples=4, xi=.05, min_cluster_size=5):
    if algorithm not in ALGORITHMS:
        raise ValueError("Unknown clustering algorithm")
    if not (2 <= min_samples <= 25 and 2 <= min_cluster_size <= 50 and .1 <= eps <= 20 and .01 <= xi <= .25):
        raise ValueError("Invalid clustering parameters")
    if not available_algorithms()[algorithm]:
        raise RuntimeError("Install requirements.txt for OPTICS/HDBSCAN")
    t = perf_counter()
    points = tuple(map(tuple, points))
    d = distance_matrix(points)
    n = len(points)
    if n < min_samples or (algorithm != "dbscan" and n < min_cluster_size):
        labels = [-1]*n
    elif algorithm == "dbscan":
        labels, _ = dbscan(points, eps, min_samples, distances=d)
    elif algorithm == "optics":
        labels = OPTICS(metric="precomputed", min_samples=min_samples, xi=xi,
                        min_cluster_size=min_cluster_size,
                        cluster_method="xi", max_eps=float("inf")).fit_predict(d.copy()).tolist()
    else:
        labels = HDBSCAN(metric="precomputed", min_cluster_size=min_cluster_size,
                         min_samples=min_samples, cluster_selection_method="eom",
                         allow_single_cluster=False, copy=True).fit_predict(d.copy()).tolist()
    labels = [int(c) if c >= 0 else -1 for c in labels]
    params = {"eps_km": eps if algorithm == "dbscan" else None,
              "min_samples": min_samples, "xi": xi if algorithm == "optics" else None,
              "min_cluster_size": min_cluster_size if algorithm != "dbscan" else None}
    return labels, {**summarize(labels, d), **params, "algorithm": algorithm,
                    "runtime_ms": round((perf_counter()-t)*1000, 1)}


def configurations(algorithm):
    """15 configurations per algorithm; the original DBSCAN grid remains intact."""
    if algorithm == "dbscan":
        return [dict(eps=e, min_samples=m) for e in (.5, 1, 2, 3, 5) for m in (3, 4, 5)]
    if algorithm == "optics":
        return [dict(xi=x, min_samples=m, min_cluster_size=5) for x in (.03,.05,.08,.12,.18) for m in (3,4,5)]
    if algorithm == "hdbscan":
        return [dict(min_cluster_size=c,min_samples=m) for c in (5,8,12,16,20) for m in (3,4,5)]
    raise ValueError("Unknown algorithm")


def pareto_flags(rows):
    """A row is Pareto-efficient if neither metric can improve without worsening the other.
    Undefined silhouettes cannot be compared. No arbitrary composite score.
    """
    valid = [r for r in rows if r["silhouette"] is not None and r["clustered_pct"] is not None]
    for r in rows:
        r["pareto"] = r in valid and not any(
            o["silhouette"] >= r["silhouette"] and o["clustered_pct"] >= r["clustered_pct"]
            and (o["silhouette"] > r["silhouette"] or o["clustered_pct"] > r["clustered_pct"])
            for o in valid)
    return rows
