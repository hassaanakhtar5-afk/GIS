"""
Stage 6 — Visualization
=========================
All figures for the RA report + GeoJSON export for QGIS/PostGIS.

Figures produced:
  1. elbow_silhouette.png     — K selection curves
  2. pca_scatter.png          — PC1 vs PC2 scatter (A and B side-by-side)
  3. cluster_map.png          — Spatial tile map of Chelmsford strip
  4. feature_importance.png   — Top PCA loadings (which bands drive clustering)
  5. cluster_profiles.png     — NDVI / NDWI / NDBI per cluster
  6. fusion_comparison.png    — Metric bars A vs B
  7. suds_priority_map.png    — SuDS priority score heatmap
  8. cluster_map.geojson      — For QGIS overlay with flood risk layers

Chelmsford strip: 357 × 5450 px → narrow-tall layout used throughout.
"""

import os, sys, json, pickle, warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import ListedColormap, BoundaryNorm
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
warnings.filterwarnings("ignore")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ── Colour palette ────────────────────────────────────────────────────────────
CLUSTER_COLORS = [
    "#2D6A4F",   # dark green   — vegetation/forest
    "#52B788",   # mid green    — urban greenspace
    "#D62828",   # brick red    — dense urban
    "#3A86FF",   # blue         — surface water
    "#FFBE0B",   # amber        — floodplain/fields
    "#FB5607",   # orange       — mixed/transition
    "#8338EC",   # purple
    "#023E8A",   # navy
]
OUTLIER_COLOR = "#BBBBBB"
FIG_DPI = 150

def _style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": True,
        "grid.alpha": 0.25, "figure.facecolor": "white",
        "axes.facecolor": "#F8F8F8",
    })

def _save(path):
    plt.tight_layout()
    plt.savefig(path, dpi=FIG_DPI, bbox_inches="tight")
    plt.close()
    print(f"  💾 {path}")


# ── 1. Elbow + Silhouette ─────────────────────────────────────────────────────
def fig_elbow(labels_A, labels_B):
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    fig.suptitle("K Selection — Inertia & Silhouette Score\n"
                 "Pilot 1: SuDS Chelmsford (Sentinel-2, May 2025)",
                 fontsize=11, fontweight="bold")
    k_vals = list(range(2, 2 + len(labels_A["inertias"])))

    for ax, title, yA, yB, ylabel in [
        (axes[0], "Inertia (Elbow)", labels_A["inertias"],   labels_B["inertias"],   "Inertia"),
        (axes[1], "Silhouette Score", labels_A["silhouettes"], labels_B["silhouettes"], "Silhouette"),
    ]:
        ax.plot(k_vals, yA, "o-", color="#D62828", lw=2, ms=7, label="A: satellite only")
        ax.plot(k_vals, yB, "s--", color="#3A86FF", lw=2, ms=7, label="B: fused")
        if title == "Silhouette Score":
            bA, bB = labels_A["best_k"], labels_B["best_k"]
            ax.axvline(bA, color="#D62828", ls=":", alpha=0.6)
            ax.axvline(bB, color="#3A86FF", ls=":", alpha=0.6)
            ax.annotate(f"k={bA}", (bA, yA[bA-2]), xytext=(5,4),
                        textcoords="offset points", color="#D62828", fontsize=9)
            ax.annotate(f"k={bB}", (bB, yB[bB-2]), xytext=(5,-12),
                        textcoords="offset points", color="#3A86FF", fontsize=9)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("k (clusters)", fontsize=9)
        ax.set_ylabel(ylabel, fontsize=9)
        ax.set_xticks(k_vals)
        ax.legend(fontsize=8)
    _save("results/elbow_silhouette.png")


# ── 2. PCA Scatter ────────────────────────────────────────────────────────────
def fig_pca_scatter(feat_A, feat_B, labels_A, labels_B):
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    fig.suptitle("PCA Scatter — PC1 vs PC2  |  Chelmsford SuDS Pilot 1",
                 fontsize=11, fontweight="bold")

    for feat, lbl_dict, ax, title in [
        (feat_A, labels_A, axes[0], "A — Satellite only"),
        (feat_B, labels_B, axes[1], "B — Fused"),
    ]:
        X = feat.copy()
        X[~np.isfinite(X)] = 0
        X = StandardScaler().fit_transform(X)
        Xp = PCA(n_components=2, random_state=42).fit_transform(X)
        labels = lbl_dict["kmeans"]

        for i, lbl in enumerate(sorted(set(labels))):
            m = labels == lbl
            c = OUTLIER_COLOR if lbl == -1 else CLUSTER_COLORS[i % len(CLUSTER_COLORS)]
            ax.scatter(Xp[m, 0], Xp[m, 1], c=c,
                       label="Outlier" if lbl == -1 else f"Cluster {lbl}",
                       s=15, alpha=0.7, linewidths=0)

        ax.set_title(title, fontsize=10)
        ax.set_xlabel("PC1", fontsize=9)
        ax.set_ylabel("PC2", fontsize=9)
        ax.legend(fontsize=7, markerscale=2)
    _save("results/pca_scatter.png")


# ── 3. Spatial Cluster Map ────────────────────────────────────────────────────
def fig_cluster_map(tile_meta, labels_A, labels_B):
    """
    Chelmsford strip is 357px wide × 5450px tall.
    We plot tiles as rectangles using real UTM coordinates.
    Use a tall figure to match the strip shape.
    """
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(10, 14))
    fig.suptitle("Spatial Cluster Map — Chelmsford, Essex\n"
                 "EPSG:32630 | Sentinel-2 10m | May 2025",
                 fontsize=11, fontweight="bold")

    use_geo = "x_min" in tile_meta.columns

    for ax, km_labels, title in [
        (axes[0], labels_A["kmeans"], "A — Satellite only"),
        (axes[1], labels_B["kmeans"], "B — Fused"),
    ]:
        df = tile_meta.copy()
        df["cluster"] = km_labels
        handles = []

        for i, lbl in enumerate(sorted(df["cluster"].unique())):
            sub = df[df["cluster"] == lbl]
            color = OUTLIER_COLOR if lbl == -1 else CLUSTER_COLORS[i % len(CLUSTER_COLORS)]
            name  = "Outlier" if lbl == -1 else f"C{lbl}"

            if use_geo:
                for _, row in sub.iterrows():
                    w = abs(row["x_max"] - row["x_min"])
                    h = abs(row["y_max"] - row["y_min"])
                    rect = plt.Rectangle(
                        (row["x_min"], row["y_min"]), w, h,
                        lw=0.2, ec="white", fc=color, alpha=0.85)
                    ax.add_patch(rect)
                ax.autoscale_view()
                ax.set_xlabel("Easting (m)", fontsize=8)
                ax.set_ylabel("Northing (m)", fontsize=8)
                ax.ticklabel_format(style="sci", axis="both", scilimits=(0,0))
            else:
                ax.scatter(sub["col_off"], -sub["row_off"],
                           c=color, s=30, marker="s",
                           alpha=0.85, linewidths=0)
                ax.set_xlabel("Col offset", fontsize=8)
                ax.set_ylabel("Row offset", fontsize=8)

            handles.append(mpatches.Patch(color=color, label=name))

        ax.set_title(title, fontsize=10)
        ax.legend(handles=handles, fontsize=7, loc="upper right")
        ax.set_aspect("equal")

    plt.subplots_adjust(wspace=0.35)
    _save("results/cluster_map.png")


# ── 4. Feature Importance ─────────────────────────────────────────────────────
def fig_feature_importance(pca, col_names):
    if pca.n_components_ < 2:
        return
    _style()
    n_show = min(18, len(col_names))
    load = pd.DataFrame(pca.components_[:2].T,
                        index=col_names, columns=["PC1", "PC2"])
    load["abs1"] = load["PC1"].abs()
    top = load.nlargest(n_show, "abs1")

    fig, ax = plt.subplots(figsize=(10, 6))
    fig.suptitle("Feature Importance — PCA Loadings (Round A)\n"
                 "Top contributing features to PC1 & PC2",
                 fontsize=11, fontweight="bold")

    y = np.arange(n_show)
    ax.barh(y,       top["PC1"].values, 0.4, color="#D62828", alpha=0.8, label="PC1")
    ax.barh(y + 0.4, top["PC2"].values, 0.4, color="#3A86FF", alpha=0.7, label="PC2")
    ax.set_yticks(y + 0.2)
    ax.set_yticklabels(
        [c.replace("_calc", "").replace("_file", "").replace("_mean", "")
         for c in top.index],
        fontsize=9)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("Loading coefficient", fontsize=9)
    ax.legend(fontsize=9)
    ax.invert_yaxis()
    _save("results/feature_importance.png")


# ── 5. Cluster Profiles ───────────────────────────────────────────────────────
def fig_cluster_profiles(prof_A, prof_B):
    _style()
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    fig.suptitle("Cluster Spectral Profiles — NDVI / NDWI / NDBI\n"
                 "SuDS Pilot 1: Chelmsford",
                 fontsize=11, fontweight="bold")

    for ax, prof, title in [
        (axes[0], prof_A, "A — Satellite only"),
        (axes[1], prof_B, "B — Fused"),
    ]:
        index_data = {}
        for key, label, color in [
            ("ndvi", "NDVI", "#2D6A4F"),
            ("ndwi", "NDWI", "#3A86FF"),
            ("ndbi", "NDBI", "#D62828"),
            ("bsi",  "BSI",  "#FFBE0B"),
        ]:
            col = next((c for c in prof.columns
                        if key in c and "mean" in c), None)
            if col:
                index_data[label] = (prof[col].values, color)

        if not index_data:
            ax.text(0.5, 0.5, "No index columns", ha="center",
                    va="center", transform=ax.transAxes)
            continue

        x = np.arange(len(prof))
        w = 0.8 / len(index_data)
        for j, (label, (vals, color)) in enumerate(index_data.items()):
            ax.bar(x + j*w, vals, w, label=label, color=color, alpha=0.85)

        tick_labels = [
            f"C{i}\n{prof['semantic_label'].iloc[i][:9]}"
            for i in range(len(prof))
        ]
        ax.set_xticks(x + w * (len(index_data)-1) / 2)
        ax.set_xticklabels(tick_labels, fontsize=8)
        ax.axhline(0, color="black", lw=0.7, ls="--", alpha=0.5)
        ax.set_ylabel("Mean Index Value", fontsize=9)
        ax.set_title(title, fontsize=10)
        ax.legend(fontsize=8)
    _save("results/cluster_profiles.png")


# ── 6. Fusion Comparison Bars ─────────────────────────────────────────────────
def fig_fusion_comparison(metrics):
    _style()
    fig, axes = plt.subplots(1, 4, figsize=(16, 4))
    fig.suptitle("Fusion Quality Comparison — Single-source vs Fused\n"
                 "Pilot 1: SuDS Chelmsford | Sentinel-2 May 2025",
                 fontsize=11, fontweight="bold")

    items = [
        ("Silhouette Score\n(↑ better)",         metrics["sil_A"], metrics["sil_B"]),
        ("Davies-Bouldin\n(↓ better)",           metrics["db_A"],  metrics["db_B"]),
        ("Spatial Consistency\n(Moran proxy ↑)", metrics["sp_A"],  metrics["sp_B"]),
        ("Calinski-Harabasz\n(↑ better)",        metrics["ch_A"],  metrics["ch_B"]),
    ]
    for ax, (title, vA, vB) in zip(axes, items):
        if pd.isna(vA) or pd.isna(vB):
            ax.text(0.5, 0.5, "N/A", ha="center", va="center",
                    transform=ax.transAxes, fontsize=13)
        else:
            bars = ax.bar(["A\n(satellite)", "B\n(fused)"],
                          [vA, vB], color=["#D62828", "#3A86FF"],
                          alpha=0.85, width=0.5)
            for b, v in zip(bars, [vA, vB]):
                ax.text(b.get_x() + b.get_width()/2,
                        b.get_height() + abs(b.get_height()) * 0.02,
                        f"{v:.4f}", ha="center", va="bottom", fontsize=8)
        ax.set_title(title, fontsize=9)
    _save("results/fusion_comparison.png")


# ── 7. SuDS Priority Map ──────────────────────────────────────────────────────
def fig_suds_priority(tile_meta, labels_B, prof_B):
    """Colour tiles by SuDS priority score (0-10)."""
    _style()
    fig, ax = plt.subplots(figsize=(6, 14))
    fig.suptitle("SuDS Priority Score Map — Chelmsford\n"
                 "Round B (Fused) | 0=low 10=urgent intervention",
                 fontsize=11, fontweight="bold")

    df = tile_meta.copy()
    df["cluster"] = labels_B["kmeans"]

    # Map cluster → priority score
    score_map = {}
    if "suds_priority_score" in prof_B.columns:
        for idx, row in prof_B.iterrows():
            score_map[int(idx)] = float(row["suds_priority_score"])

    df["priority"] = df["cluster"].map(score_map).fillna(0)

    use_geo = "x_min" in df.columns
    cmap = plt.cm.RdYlGn_r   # red=high priority, green=low
    norm = plt.Normalize(0, 10)

    for _, row in df.iterrows():
        color = cmap(norm(row["priority"]))
        if use_geo:
            w = abs(row["x_max"] - row["x_min"])
            h = abs(row["y_max"] - row["y_min"])
            rect = plt.Rectangle(
                (row["x_min"], row["y_min"]), w, h,
                lw=0.1, ec="white", fc=color, alpha=0.9)
            ax.add_patch(rect)
        else:
            ax.scatter(row["col_off"], -row["row_off"],
                       c=[color], s=80, marker="s",
                       alpha=0.9, linewidths=0)

    if use_geo:
        ax.autoscale_view()
        ax.set_xlabel("Easting (m)", fontsize=8)
        ax.set_ylabel("Northing (m)", fontsize=8)
        ax.ticklabel_format(style="sci", axis="both", scilimits=(0,0))

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    plt.colorbar(sm, ax=ax, label="SuDS Priority Score (0–10)",
                 shrink=0.4, pad=0.04)
    ax.set_aspect("equal")
    _save("results/suds_priority_map.png")


# ── 8. GeoJSON Export ─────────────────────────────────────────────────────────
def export_geojson(tile_meta, labels_A, labels_B, prof_B):
    if "x_min" not in tile_meta.columns:
        print("  ⚠️  No spatial coords — skipping GeoJSON export")
        return

    df = tile_meta.copy()
    df["cluster_A"] = labels_A["kmeans"]
    df["cluster_B"] = labels_B["kmeans"]
    df["dbscan_A"]  = labels_A["dbscan"]
    df["dbscan_B"]  = labels_B["dbscan"]

    # Attach semantic labels from profiles
    sem_map = {}
    pri_map = {}
    if "semantic_label" in prof_B.columns:
        for idx, row in prof_B.iterrows():
            sem_map[int(idx)] = str(row["semantic_label"])
            pri_map[int(idx)] = float(row.get("suds_priority_score", 0))

    features = []
    for _, row in df.iterrows():
        x0, x1 = float(row["x_min"]), float(row["x_max"])
        y0, y1 = float(row["y_min"]), float(row["y_max"])
        clB = int(row["cluster_B"])

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[x0,y0],[x1,y0],[x1,y1],[x0,y1],[x0,y0]]]
            },
            "properties": {
                "tile_uid":          str(row["tile_uid"]),
                "cluster_A":         int(row["cluster_A"]),
                "cluster_B":         clB,
                "dbscan_A":          int(row["dbscan_A"]),
                "dbscan_B":          int(row["dbscan_B"]),
                "semantic_label":    sem_map.get(clB, "unknown"),
                "suds_priority":     pri_map.get(clB, 0),
                "valid_frac":        float(row.get("valid_frac", 1)),
                "acq_date":          str(row.get("acq_date", "2025-05-12")),
                "crs":               "EPSG:32630",
            }
        })

    geojson = {
        "type": "FeatureCollection",
        "crs":  {"type": "name", "properties":
                 {"name": "urn:ogc:def:crs:EPSG::32630"}},
        "features": features,
    }
    out = "results/cluster_map.geojson"
    with open(out, "w") as f:
        json.dump(geojson, f, indent=2)
    print(f"  💾 {out} ({len(features)} features — load in QGIS with flood risk layers)")


# ── Main ──────────────────────────────────────────────────────────────────────
def run(tile_meta, labels_A, labels_B, features_A, features_B, pca_A, metrics):
    print("\n── Stage 6: Visualization ──────────────────────────────────────")
    os.makedirs("results", exist_ok=True)

    try:
        with open("results/feature_columns.pkl", "rb") as f:
            cols = pickle.load(f)
        cols_A = cols["A"]
    except FileNotFoundError:
        cols_A = [f"f{i}" for i in range(features_A.shape[1])]

    fig_elbow(labels_A, labels_B)
    fig_pca_scatter(features_A, features_B, labels_A, labels_B)
    fig_cluster_map(tile_meta, labels_A, labels_B)
    if pca_A.n_components_ >= 2:
        fig_feature_importance(pca_A, cols_A)
    fig_cluster_profiles(metrics["profile_A"], metrics["profile_B"])
    fig_fusion_comparison(metrics)
    fig_suds_priority(tile_meta, labels_B, metrics["profile_B"])
    export_geojson(tile_meta, labels_A, labels_B, metrics["profile_B"])

    print("\n  ✅ All figures saved to results/")
