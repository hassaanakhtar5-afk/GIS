"""
Google Colab Setup Script
==========================
Run this FIRST in a Colab cell to set up everything correctly.

Your data location: /content/drive/MyDrive/Pilote 1/SatImg
  ├── sentinel2_metadata/
  └── chel_202410-202505/
"""

import os
import sys
from pathlib import Path

print("=" * 70)
print("  Setting up SuDS Clustering Pipeline for Google Colab")
print("=" * 70)

# ═══════════════════════════════════════════════════════════════════════
# STEP 1: Mount Google Drive
# ═══════════════════════════════════════════════════════════════════════
print("\n📁 Step 1: Mounting Google Drive...")
try:
    from google.colab import drive
    drive.mount('/content/drive', force_remount=False)
    print("   ✓ Drive mounted")
except Exception as e:
    print(f"   ⚠️  Not in Colab or already mounted: {e}")

# ═══════════════════════════════════════════════════════════════════════
# STEP 2: Set paths
# ═══════════════════════════════════════════════════════════════════════
print("\n📂 Step 2: Setting up paths...")

# Your data location (DO NOT CHANGE - this is where your .tif files are)
DATA_ROOT = "/content/drive/MyDrive/Pilote 1/SatImg"

# Pipeline code location (where we'll copy the code)
PIPELINE_ROOT = "/content/suds_pipeline"

# Working directory for results
WORK_DIR = "/content/work"

print(f"   Data location    : {DATA_ROOT}")
print(f"   Pipeline location: {PIPELINE_ROOT}")
print(f"   Working directory: {WORK_DIR}")

# ═══════════════════════════════════════════════════════════════════════
# STEP 3: Verify data exists
# ═══════════════════════════════════════════════════════════════════════
print("\n🔍 Step 3: Verifying data folder...")

if not os.path.exists(DATA_ROOT):
    print(f"   ❌ Data folder not found: {DATA_ROOT}")
    print("   💡 Check that Google Drive is mounted and path is correct")
    sys.exit(1)

# Check subfolders
metadata_dir = os.path.join(DATA_ROOT, "sentinel2_metadata")
tifs_dir     = os.path.join(DATA_ROOT, "chel_202410-202505")

if os.path.exists(metadata_dir):
    jsons = [f for f in os.listdir(metadata_dir) if f.endswith('.json')]
    print(f"   ✓ sentinel2_metadata/ — {len(jsons)} JSON file(s)")
else:
    print(f"   ⚠️  sentinel2_metadata/ not found")

if os.path.exists(tifs_dir):
    tifs = [f for f in os.listdir(tifs_dir) if f.endswith('.tif')]
    print(f"   ✓ chel_202410-202505/ — {len(tifs)} TIF file(s)")
    if tifs:
        print(f"      Files found:")
        for tif in tifs[:5]:  # show first 5
            print(f"        • {tif}")
        if len(tifs) > 5:
            print(f"        ... and {len(tifs)-5} more")
else:
    print(f"   ❌ chel_202410-202505/ not found")
    sys.exit(1)

# ═══════════════════════════════════════════════════════════════════════
# STEP 4: Install packages
# ═══════════════════════════════════════════════════════════════════════
print("\n📦 Step 4: Installing required packages...")

packages = [
    "rasterio",
    "geopandas",
    "scikit-learn",
]

for pkg in packages:
    try:
        __import__(pkg if pkg != "scikit-learn" else "sklearn")
        print(f"   ✓ {pkg} already installed")
    except ImportError:
        print(f"   ⏳ Installing {pkg}...")
        os.system(f"pip install -q {pkg}")
        print(f"   ✓ {pkg} installed")

# ═══════════════════════════════════════════════════════════════════════
# STEP 5: Create pipeline folder structure
# ═══════════════════════════════════════════════════════════════════════
print("\n🏗️  Step 5: Creating pipeline structure...")

os.makedirs(PIPELINE_ROOT, exist_ok=True)
os.makedirs(os.path.join(PIPELINE_ROOT, "pipeline"), exist_ok=True)
os.makedirs(WORK_DIR, exist_ok=True)
os.makedirs(os.path.join(WORK_DIR, "results"), exist_ok=True)

print(f"   ✓ Created {PIPELINE_ROOT}")
print(f"   ✓ Created {WORK_DIR}")

# ═══════════════════════════════════════════════════════════════════════
# STEP 6: Create symbolic link to data (or set env var)
# ═══════════════════════════════════════════════════════════════════════
print("\n🔗 Step 6: Linking data folder...")

# Create a symlink in working directory pointing to your data
data_link = os.path.join(WORK_DIR, "data")
if os.path.exists(data_link):
    os.system(f"rm -rf {data_link}")

os.system(f"ln -s '{DATA_ROOT}' '{data_link}'")
print(f"   ✓ Linked {data_link} → {DATA_ROOT}")

# Set environment variable
os.environ["SUDS_DATA_DIR"] = DATA_ROOT
print(f"   ✓ Set SUDS_DATA_DIR={DATA_ROOT}")

# ═══════════════════════════════════════════════════════════════════════
# STEP 7: Create config.py with correct paths
# ═══════════════════════════════════════════════════════════════════════
print("\n⚙️  Step 7: Creating config.py with your data paths...")

config_content = f'''"""
config.py — Auto-generated for Google Colab
Data location: {DATA_ROOT}
"""

import os

# ── Data paths (AUTOMATICALLY SET) ──────────────────────────────────────
DATA_ROOT    = "{DATA_ROOT}"
METADATA_DIR = os.path.join(DATA_ROOT, "sentinel2_metadata")
TIFS_DIR     = os.path.join(DATA_ROOT, "chel_202410-202505")
RESULTS_DIR  = "{os.path.join(WORK_DIR, 'results')}"

# ── Known from metadata JSON ─────────────────────────────────────────────
RASTER_WIDTH      = 357
RASTER_HEIGHT     = 5450
PIXEL_SIZE_M      = 10
CRS               = "EPSG:32630"
ACQUISITION_DATE  = "2025-05-12"
S2_TILE_ID        = "30UYC"
CLOUD_COVER_PCT   = 3.84823475
CLOUD_THRESHOLD   = 10.0

# Band names in ALLBANDS tif (order from metadata)
BAND_NAMES = [
    "B1","B2","B3","B4","B5","B6","B7","B8","B8A","B9","B11","B12",
    "AOT","WVP","SCL","TCI_R","TCI_G","TCI_B",
    "MSK_CLDPRB","MSK_SNWPRB","QA10","QA20","QA60",
    "MSK_CLASSI_OPAQUE","MSK_CLASSI_CIRRUS","MSK_CLASSI_SNOW_ICE",
    "RGB","NDVI","NDBI","NDWI"
]

BAND_IDX = {{name: i+1 for i, name in enumerate(BAND_NAMES)}}

KEY_BANDS = {{
    "blue":  "B2",  "green": "B3",  "red":   "B4",  "nir":   "B8",
    "re1":   "B5",  "re2":   "B6",  "swir1": "B11", "swir2": "B12",
    "scl":   "SCL", "cld":   "MSK_CLDPRB",
}}

INDEX_BANDS = {{"ndvi": "NDVI", "ndbi": "NDBI", "ndwi": "NDWI"}}

SCL_CLASSES = {{
    0: "No Data", 1: "Saturated", 2: "Dark Area", 3: "Cloud Shadow",
    4: "Vegetation", 5: "Bare Soil", 6: "Water", 7: "Unclassified",
    8: "Cloud Medium", 9: "Cloud High", 10: "Thin Cirrus", 11: "Snow/Ice",
}}
SCL_INVALID = {{0, 1, 3, 8, 9, 10, 11}}

# ── Tiling ───────────────────────────────────────────────────────────────
TILE_SIZE        = 128
MIN_VALID_FRAC   = 0.60

# ── Clustering ───────────────────────────────────────────────────────────
K_RANGE          = range(2, 9)
KMEANS_N_INIT    = 20
KMEANS_SEED      = 42
DBSCAN_MIN_SAMP  = 3
PCA_VARIANCE     = 0.90

# ── SuDS semantic labels ─────────────────────────────────────────────────
SEMANTIC_LABELS = [
    ("Surface Water",       {{"ndwi": (0.15,  1.0)}}),
    ("Dense Urban",         {{"ndbi": (0.05,  1.0), "ndvi": (-1.0, 0.15)}}),
    ("Suburban / Roads",    {{"ndbi": (0.0,   0.1), "ndvi": (0.0,  0.25)}}),
    ("Urban Greenspace",    {{"ndbi": (-0.1,  0.1), "ndvi": (0.2,  0.4)}}),
    ("Vegetation / Forest", {{"ndvi": (0.35,  1.0)}}),
    ("Floodplain / Fields", {{"ndvi": (0.1,   0.4), "ndwi": (-0.1, 0.2)}}),
    ("Mixed / Transition",  {{}}),
]
'''

with open(os.path.join(PIPELINE_ROOT, "config.py"), "w") as f:
    f.write(config_content)
print(f"   ✓ Created config.py at {PIPELINE_ROOT}")

# ═══════════════════════════════════════════════════════════════════════
# STEP 8: Set Python path
# ═══════════════════════════════════════════════════════════════════════
print("\n🐍 Step 8: Setting Python import paths...")

sys.path.insert(0, PIPELINE_ROOT)
sys.path.insert(0, WORK_DIR)
os.chdir(WORK_DIR)

print(f"   ✓ Added {PIPELINE_ROOT} to sys.path")
print(f"   ✓ Changed directory to {WORK_DIR}")

# ═══════════════════════════════════════════════════════════════════════
# DONE
# ═══════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("  ✅ Setup complete!")
print("=" * 70)
print("\n📋 Summary:")
print(f"   Data folder        : {DATA_ROOT}")
print(f"   Working directory  : {WORK_DIR}")
print(f"   Results will be in : {os.path.join(WORK_DIR, 'results')}")
print("\n💡 Next steps:")
print("   1. Copy the pipeline .py files to /content/suds_pipeline/")
print("   2. Run: %cd /content/work")
print("   3. Run: !python /content/suds_pipeline/main.py")
print("=" * 70)

# Return useful paths for next steps
print("\n📦 Exported variables:")
print(f"   PIPELINE_ROOT = '{PIPELINE_ROOT}'")
print(f"   WORK_DIR      = '{WORK_DIR}'")
print(f"   DATA_ROOT     = '{DATA_ROOT}'")
