# AI4MultiGIS — Pilot 1 SuDS Chelmsford
## Clustering Pipeline | Research Assistant Module

---

## Your Dataset (from metadata JSON)

| Property | Value |
|---|---|
| ID | `S2_median_20250512` |
| Date | 2025-05-12 |
| Raster size | **357 × 5450 px** at 10m resolution |
| Coverage | ~3.57 km × 54.5 km strip over Chelmsford |
| CRS | **EPSG:32630** (WGS 84 / UTM Zone 30N) |
| Cloud cover | **3.85%** — already clean, no filtering needed |
| Bands in ALLBANDS | **30**: B1–B12, NDVI, NDBI, NDWI, RGB, SCL, masks |
| S2 Tile | 30UYC |

---

## What This Pipeline Does (RA Experiment)

### Research Question
> Does fusing pre-computed spectral index files (NDWI, NDBI, NDVI)
> with raw Sentinel-2 band statistics produce more spatially coherent,
> semantically meaningful, and SuDS-relevant clusters than satellite
> bands alone?

### Round A vs Round B

| | Round A — Single-source | Round B — Fused |
|---|---|---|
| Input | ALLBANDS tif (band statistics + computed indices) | Round A + pre-computed NDWI/NDBI/NDVI tifs + texture + SCL fractions |
| Bands used | B2,B3,B4,B8,B8A,B11,B12 + SCL | Same + dedicated index tifs |
| Features | ~60 | ~85 |
| Purpose | Baseline | Fusion test |

### Tiling Strategy
- The 357×5450 raster is windowed into **128×128 px tiles**
- ~3 cols × 43 rows = ~129 windows
- After filtering (valid pixels > 60%): ~50–80 valid tiles
- Each tile = **1.28km × 1.28km** of Chelmsford

### Three Metric Families Evaluated

| Family | Metrics |
|---|---|
| 1. Fusion Quality | Silhouette, Davies-Bouldin, Calinski-Harabasz |
| 2. System Behavior | Spatial consistency (neighbor agreement %), feature scalability |
| 3. Decision-Support | SuDS priority score, semantic cluster labels, single vs fused table |

### Semantic Cluster Labels (SuDS-relevant)
- Surface Water
- Dense Urban
- Suburban / Roads
- Urban Greenspace
- Vegetation / Forest
- Floodplain / Fields
- Mixed / Transition

---

## Quick Start

### 1. Place your data
```
data/
  chel_202410-202505/
    *allbands*.tif       ← REQUIRED (30-band raster)
    *rgb*.tif            ← optional
    *ndwi*.tif           ← optional but improves fusion
    *ndbi*.tif           ← optional but improves fusion
    *ndvi*.tif           ← optional but improves fusion
  sentinel2_metadata/
    S2_median_20250512_metadata.json   ← already provided
```

### 2. Install
```bash
pip install rasterio numpy pandas scikit-learn matplotlib
```

### 3. Run
```bash
python main.py
```

Custom data path:
```bash
SUDS_DATA_DIR=/path/to/your/data python main.py
```

---

## Outputs

| File | Description |
|---|---|
| `cluster_map.geojson` | Load in QGIS → overlay with V3/V4/V5 flood risk layers |
| `cluster_map.png` | Visual side-by-side: A vs B cluster maps |
| `suds_priority_map.png` | Heatmap of SuDS intervention urgency |
| `fusion_comparison.csv` | **Your RA comparison table** |
| `cluster_profiles_A.csv` | Mean NDVI/NDWI/NDBI per cluster — satellite only |
| `cluster_profiles_B.csv` | Mean NDVI/NDWI/NDBI per cluster — fused |
| `elbow_silhouette.png` | K selection justification plot |
| `pca_scatter.png` | Feature space visualization |
| `feature_importance.png` | Which bands drive the clustering |

---

## QGIS Validation Steps
1. Load `cluster_map.geojson`
2. Style by `cluster_B` (Categorized)
3. Add V4 (Surface Water Flood Risk polygons)
4. Check: do high-priority SuDS tiles (cluster_B with high `suds_priority`) overlap flood risk zones?
5. This visual check validates the decision-support relevance metric

---

## Troubleshooting

| Problem | Fix |
|---|---|
| "No .tif files found" | Set `SUDS_DATA_DIR` or place files in `data/chel_202410-202505/` |
| "No valid tiles extracted" | Lower `MIN_VALID_FRAC` in `config.py` (try 0.4) |
| Only 1 tile found | Filename doesn't contain "allband" — rename file or add keyword to `TIF_TYPE_KEYWORDS` in stage1 |
| Low silhouette (<0.2) | Try `TILE_SIZE=64` in `config.py` for finer granularity |
