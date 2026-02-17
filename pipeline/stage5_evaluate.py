"""
Stage 5 — Fusion Quality Evaluation
======================================
Three metric families:
  1. Fusion Quality  : Silhouette, Davies-Bouldin, Calinski-Harabasz
  2. System Behavior : Spatial consistency, adaptability score
  3. Decision-Support: Cluster profiles, SuDS priority, single vs fused table

Specific to this dataset:
  - 30 bands including SCL, cloud masks
  - Pre-computed NDVI/NDWI/NDBI (fusion layer)
  - 357×5450px raster, EPSG:32630
"""

import os, sys, pickle, warnings
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import SEMANTIC_LABELS

from sklearn.metrics import (silhouette_score, davies_bouldin_score,
                              calinski_harabasz_score)


def spatial_consistency(labels, tile_meta):
    """
    Fraction of tile neighbors sharing the same cluster.
    Uses actual row/col grid positions.
    """
    df = tile_meta[["row_off", "col_off"]].copy()
    df["lbl"] = labels
    pos = {(int(r["row_off"]), int(r["col_off"])): int(r["lbl"])
           for _, r in df.iterrows()}

    fracs = []
    for (r, c), lbl in pos.items():
        if lbl == -1:
            continue
        nbrs = [pos.get((r-128, c)), pos.get((r+128, c)),
                pos.get((r, c-128)), pos.get((r, c+128))]
        nbrs = [n for n in nbrs if n is not None and n != -1]
        if nbrs:
            fracs.append(sum(n == lbl for n in nbrs) / len(nbrs))

    return float(np.mean(fracs)) if fracs else np.nan


def assign_semantic(ndvi, ndwi, ndbi):
    for name, rules in SEMANTIC_LABELS:
        ok = True
        for idx, (lo, hi) in rules.items():
            v = {"ndvi": ndvi, "ndwi": ndwi, "ndbi": ndbi}.get(idx, 0) or 0
            if not (lo <= v <= hi):
                ok = False; break
        if ok:
            return name
    return "Mixed / Transition"


def suds_priority(ndvi, ndwi, ndbi):
    """0–10 score: high = urgent SuDS intervention needed."""
    imp  = max(0, ndbi or 0)
    lowv = max(0, -( ndvi or 0) + 0.5) / 1.5
    watr = max(0, ndwi or 0)
    return round(float(np.clip((0.5*imp + 0.3*watr + 0.2*lowv) * 10, 0, 10)), 2)


def cluster_profiles(features, labels, col_names, round_name):
    df = pd.DataFrame(features, columns=col_names)
    df["cluster"] = labels

    key_cols = [c for c in col_names if any(
        k in c for k in ["ndvi", "ndwi", "ndbi", "mndwi", "evi",
                          "bsi", "nir_mean", "red_mean", "valid_frac",
                          "scl_", "_frac"])]
    if not key_cols:
        key_cols = col_names[:15]

    prof = df.groupby("cluster")[key_cols].mean().round(4)
    prof["n_tiles"] = df.groupby("cluster").size()
    prof["round"]   = round_name

    # Semantic labels + SuDS score
    def _get(row, patterns):
        for p in patterns:
            c = next((c for c in row.index if p in c and "mean" in c), None)
            if c:
                return row.get(c, 0) or 0
        return 0

    prof["semantic_label"]     = prof.apply(
        lambda r: assign_semantic(_get(r, ["ndvi"]), _get(r, ["ndwi"]),
                                   _get(r, ["ndbi"])), axis=1)
    prof["suds_priority_score"] = prof.apply(
        lambda r: suds_priority(_get(r, ["ndvi"]), _get(r, ["ndwi"]),
                                 _get(r, ["ndbi"])), axis=1)
    return prof


def run(features_A, features_B, labels_A, labels_B, tile_meta):
    print("\n── Stage 5: Fusion Quality Evaluation ──────────────────────────")

    try:
        with open("results/feature_columns.pkl", "rb") as f:
            cols = pickle.load(f)
        cols_A, cols_B = cols["A"], cols["B"]
    except FileNotFoundError:
        cols_A = [f"f{i}" for i in range(features_A.shape[1])]
        cols_B = [f"f{i}" for i in range(features_B.shape[1])]

    km_A, km_B = labels_A["kmeans"], labels_B["kmeans"]

    def sm(fn, X, lbl, **kw):
        try:
            return round(float(fn(X, lbl, **kw)), 4)
        except Exception:
            return np.nan

    # ── Metric Family 1 ───────────────────────────────────────────────────
    sil_A = sm(silhouette_score,       features_A, km_A, sample_size=min(1000, len(km_A)))
    sil_B = sm(silhouette_score,       features_B, km_B, sample_size=min(1000, len(km_B)))
    db_A  = sm(davies_bouldin_score,   features_A, km_A)
    db_B  = sm(davies_bouldin_score,   features_B, km_B)
    ch_A  = sm(calinski_harabasz_score, features_A, km_A)
    ch_B  = sm(calinski_harabasz_score, features_B, km_B)

    print(f"\n  ┌{'─'*65}┐")
    print(f"  │ {'Metric':<32} {'A (satellite)':>12} {'B (fused)':>10} {'Δ':>8} │")
    print(f"  ├{'─'*65}┤")
    for mname, vA, vB, hi_good in [
        ("Silhouette Score     (↑ better)", sil_A, sil_B, True),
        ("Davies-Bouldin Index (↓ better)", db_A,  db_B,  False),
        ("Calinski-Harabasz   (↑ better)", ch_A,  ch_B,  True),
    ]:
        d = vB - vA if not (np.isnan(vA) or np.isnan(vB)) else np.nan
        better = (d > 0) if hi_good else (d < 0)
        sym = "✅" if better else "❌"
        ds = f"{d:+.3f}" if not np.isnan(d) else "  —  "
        print(f"  │ {mname:<32} {vA:>12.4f} {vB:>10.4f} {ds:>8} {sym}│")
    print(f"  └{'─'*65}┘")

    # ── Metric Family 2 ───────────────────────────────────────────────────
    sp_A = spatial_consistency(km_A, tile_meta)
    sp_B = spatial_consistency(km_B, tile_meta)
    print(f"\n  Metric Family 2 — Spatial Consistency (↑ = more coherent)")
    print(f"    Single-source A : {sp_A:.4f}" if not np.isnan(sp_A) else "    A : N/A")
    print(f"    Fused B         : {sp_B:.4f}" if not np.isnan(sp_B) else "    B : N/A")
    if not (np.isnan(sp_A) or np.isnan(sp_B)):
        print(f"    Improvement     : {sp_B-sp_A:+.4f} {'✅' if sp_B > sp_A else '❌'}")

    # Feature scalability note
    p_A = features_A.shape[1]
    p_B = features_B.shape[1]
    print(f"\n    Scalability: {p_A} → {p_B} features "
          f"(+{p_B-p_A} fusion features, {((p_B-p_A)/p_A*100):.0f}% increase)")

    # ── Metric Family 3 ───────────────────────────────────────────────────
    prof_A = cluster_profiles(features_A, km_A, cols_A, "satellite_only")
    prof_B = cluster_profiles(features_B, km_B, cols_B, "fused")
    n_out_A = int(np.sum(labels_A["dbscan"] == -1))
    n_out_B = int(np.sum(labels_B["dbscan"] == -1))

    print(f"\n  Metric Family 3 — Decision-Support Relevance")
    print(f"    Outlier tiles: A={n_out_A}, B={n_out_B}")
    print(f"\n  Cluster Profiles — Round A:")
    print(prof_A[["n_tiles", "semantic_label", "suds_priority_score"]].to_string())
    print(f"\n  Cluster Profiles — Round B:")
    print(prof_B[["n_tiles", "semantic_label", "suds_priority_score"]].to_string())

    # ── Save ──────────────────────────────────────────────────────────────
    os.makedirs("results", exist_ok=True)
    prof_A.to_csv("results/cluster_profiles_A.csv")
    prof_B.to_csv("results/cluster_profiles_B.csv")

    comparison = pd.DataFrame({
        "Metric":           ["Silhouette ↑", "Davies-Bouldin ↓",
                             "Calinski-Harabasz ↑", "Spatial Consistency ↑",
                             "Best k", "Outliers (DBSCAN)",
                             "Feature count"],
        "Single-source (A)":[sil_A, db_A, ch_A, sp_A,
                              labels_A["best_k"], n_out_A, p_A],
        "Fused (B)":        [sil_B, db_B, ch_B, sp_B,
                              labels_B["best_k"], n_out_B, p_B],
    })
    comparison.to_csv("results/fusion_comparison.csv", index=False)
    print("\n  ✅ Saved fusion_comparison.csv + cluster_profiles_*.csv")

    return {
        "sil_A": sil_A, "sil_B": sil_B,
        "db_A":  db_A,  "db_B":  db_B,
        "ch_A":  ch_A,  "ch_B":  ch_B,
        "sp_A":  sp_A,  "sp_B":  sp_B,
        "profile_A": prof_A, "profile_B": prof_B,
        "comparison": comparison,
        "n_outliers_A": n_out_A, "n_outliers_B": n_out_B,
        "n_features_A": p_A,     "n_features_B": p_B,
    }
