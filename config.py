"""
config.py — Central configuration for the SuDS Clustering Pipeline
===================================================================
All parameters derived from real metadata:
  S2_median_20250512_metadata.json

Known raster properties:
  - Size      : 357 × 5450 pixels
  - Resolution: 10 m/pixel
  - CRS       : EPSG:32630 (WGS 84 / UTM zone 30N)
  - Bands     : 30 total (B1–B12, indices, masks, RGB, NDVI, NDBI, NDWI)
  - Cloud     : 3.85% (median composite — already clean)
  - Date      : 2025-05-12
  - S2 Tile   : 30UYC
"""

import os

# ── Data paths ──────────────────────────────────────────────────────────────
# Set SUDS_DATA_DIR environment variable or edit DATA_ROOT below
DATA_ROOT    = os.environ.get("SUDS_DATA_DIR", "data")
METADATA_DIR = os.path.join(DATA_ROOT, "sentinel2_metadata")
TIFS_DIR     = os.path.join(DATA_ROOT, "chel_202410-202505")
RESULTS_DIR  = "results"

# ── Known from metadata JSON ─────────────────────────────────────────────────
RASTER_WIDTH      = 357
RASTER_HEIGHT     = 5450
PIXEL_SIZE_M      = 10          # metres per pixel
CRS               = "EPSG:32630"
ACQUISITION_DATE  = "2025-05-12"
S2_TILE_ID        = "30UYC"
CLOUD_COVER_PCT   = 3.84823475  # already below threshold — no filtering needed
CLOUD_THRESHOLD   = 10.0        # kept for future multi-date support

# Known band names in the ALLBANDS tif (order from metadata "bands" array)
# Index 0-based: B1=0, B2=1, B3=2, B4=3, B5=4, B6=5, B7=6, B8=7,
#                B8A=8, B9=9, B11=10, B12=11, AOT=12, WVP=13, SCL=14,
#                TCI_R=15, TCI_G=16, TCI_B=17, MSK_CLDPRB=18, MSK_SNWPRB=19,
#                QA10=20, QA20=21, QA60=22, MSK_CLASSI_OPAQUE=23,
#                MSK_CLASSI_CIRRUS=24, MSK_CLASSI_SNOW_ICE=25,
#                RGB=26, NDVI=27, NDBI=28, NDWI=29
BAND_NAMES = [
    "B1","B2","B3","B4","B5","B6","B7","B8","B8A","B9","B11","B12",
    "AOT","WVP","SCL","TCI_R","TCI_G","TCI_B",
    "MSK_CLDPRB","MSK_SNWPRB","QA10","QA20","QA60",
    "MSK_CLASSI_OPAQUE","MSK_CLASSI_CIRRUS","MSK_CLASSI_SNOW_ICE",
    "RGB","NDVI","NDBI","NDWI"
]

# Band indices (1-based for rasterio) for the ALLBANDS tif
BAND_IDX = {name: i+1 for i, name in enumerate(BAND_NAMES)}

# Key spectral bands for feature extraction
KEY_BANDS = {
    "blue":  "B2",    # 490 nm
    "green": "B3",    # 560 nm
    "red":   "B4",    # 665 nm
    "nir":   "B8",    # 842 nm (10m)
    "re1":   "B5",    # 705 nm — red edge 1
    "re2":   "B6",    # 740 nm — red edge 2
    "swir1": "B11",   # 1610 nm
    "swir2": "B12",   # 2190 nm
    "scl":   "SCL",   # Scene Classification Layer
    "cld":   "MSK_CLDPRB",  # Cloud probability mask
}

# Pre-computed index bands (single-band tifs OR bands inside ALLBANDS)
INDEX_BANDS = {
    "ndvi": "NDVI",   # band 28 in allbands
    "ndbi": "NDBI",   # band 29
    "ndwi": "NDWI",   # band 30
}

# SCL class values (Sentinel-2 Scene Classification Layer)
SCL_CLASSES = {
    0:  "No Data",
    1:  "Saturated/Defective",
    2:  "Dark Area",
    3:  "Cloud Shadow",
    4:  "Vegetation",
    5:  "Bare Soil",
    6:  "Water",
    7:  "Unclassified",
    8:  "Cloud Medium Prob",
    9:  "Cloud High Prob",
    10: "Thin Cirrus",
    11: "Snow/Ice",
}
# SCL values to mask as invalid
SCL_INVALID = {0, 1, 3, 8, 9, 10, 11}

# ── Tiling ───────────────────────────────────────────────────────────────────
# 357 × 5450 at 256px tiles → ~2 cols × 22 rows = ~44 tiles
# Using 128px gives finer spatial resolution for Chelmsford
TILE_SIZE        = 128    # pixels
MIN_VALID_FRAC   = 0.60   # skip tiles with > 40% nodata/cloud

# ── Clustering ───────────────────────────────────────────────────────────────
K_RANGE          = range(2, 9)
KMEANS_N_INIT    = 20
KMEANS_SEED      = 42
DBSCAN_MIN_SAMP  = 3
PCA_VARIANCE     = 0.90

# ── SuDS semantic labels ─────────────────────────────────────────────────────
# Will be assigned to clusters based on mean spectral profiles
SEMANTIC_LABELS = [
    ("Surface Water",       {"ndwi": (0.15,  1.0)}),
    ("Dense Urban",         {"ndbi": (0.05,  1.0), "ndvi": (-1.0, 0.15)}),
    ("Suburban / Roads",    {"ndbi": (0.0,   0.1), "ndvi": (0.0,  0.25)}),
    ("Urban Greenspace",    {"ndbi": (-0.1,  0.1), "ndvi": (0.2,  0.4)}),
    ("Vegetation / Forest", {"ndvi": (0.35,  1.0)}),
    ("Floodplain / Fields", {"ndvi": (0.1,   0.4), "ndwi": (-0.1, 0.2)}),
    ("Mixed / Transition",  {}),   # fallback
]
