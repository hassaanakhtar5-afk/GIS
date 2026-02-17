"""
Stage 4 — Clustering
======================
K-Means (best k via silhouette) + DBSCAN (outlier detection).
Applied to both Round A and Round B reduced feature spaces.
"""

import os, sys, pickle, warnings
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import K_RANGE, KMEANS_N_INIT, KMEANS_SEED, DBSCAN_MIN_SAMP

from sklearn.cluster import KMeans, DBSCAN
from sklearn.metrics import silhouette_score, davies_bouldin_score


def find_best_k(X):
    inertias, silhouettes = [], []
    for k in K_RANGE:
        km = KMeans(n_clusters=k, init="k-means++",
                    n_init=KMEANS_N_INIT, random_state=KMEANS_SEED)
        lbl = km.fit_predict(X)
        inertias.append(km.inertia_)
        sil = silhouette_score(X, lbl, sample_size=min(1000, len(X))) \
              if len(set(lbl)) > 1 else -1
        silhouettes.append(sil)
    best_k = list(K_RANGE)[int(np.argmax(silhouettes))]
    return best_k, inertias, silhouettes


def run(reduced_A, reduced_B, tile_meta):
    print("\n── Stage 4: Clustering ─────────────────────────────────────────")
    results = {}

    for X, key, name in [
        (reduced_A, "A", "Round A — satellite only"),
        (reduced_B, "B", "Round B — fused"),
    ]:
        print(f"\n  ▶ {name}")

        best_k, inertias, silhouettes = find_best_k(X)
        km = KMeans(n_clusters=best_k, init="k-means++",
                    n_init=KMEANS_N_INIT, random_state=KMEANS_SEED)
        km_lbl = km.fit_predict(X)

        sil = silhouette_score(X, km_lbl, sample_size=min(1000, len(X)))
        db  = davies_bouldin_score(X, km_lbl)
        print(f"    Best k={best_k} | Silhouette={sil:.3f} | Davies-Bouldin={db:.3f}")

        # Cluster distribution
        uniq, cnts = np.unique(km_lbl, return_counts=True)
        for u, c in zip(uniq, cnts):
            print(f"      Cluster {u}: {c} tiles")

        # DBSCAN for outlier detection
        from sklearn.neighbors import NearestNeighbors
        nbrs = NearestNeighbors(n_neighbors=min(DBSCAN_MIN_SAMP, len(X)-1)+1).fit(X)
        dists, _ = nbrs.kneighbors(X)
        eps = max(float(np.percentile(dists[:, -1], 5)), 0.01)
        dbs_lbl = DBSCAN(eps=eps, min_samples=DBSCAN_MIN_SAMP).fit_predict(X)
        n_out = int(np.sum(dbs_lbl == -1))
        n_cl  = len(set(dbs_lbl)) - (1 if -1 in dbs_lbl else 0)
        print(f"    DBSCAN: {n_cl} clusters, {n_out} outlier tiles")

        results[key] = {
            "kmeans": km_lbl, "dbscan": dbs_lbl,
            "best_k": best_k, "inertias": inertias,
            "silhouettes": silhouettes, "sil_score": sil, "db_score": db,
        }

    # Save + annotate tile_meta
    os.makedirs("results", exist_ok=True)
    with open("results/cluster_labels.pkl", "wb") as f:
        pickle.dump(results, f)

    tm = tile_meta.copy()
    tm["cluster_A"] = results["A"]["kmeans"]
    tm["cluster_B"] = results["B"]["kmeans"]
    tm["dbscan_A"]  = results["A"]["dbscan"]
    tm["dbscan_B"]  = results["B"]["dbscan"]
    tm.to_csv("results/tile_cluster_assignments.csv", index=False)
    print("\n  ✅ Saved results/tile_cluster_assignments.csv")

    return results["A"], results["B"]
