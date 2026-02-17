# AI4MultiGIS — Pilot 1 SuDS Clustering Pipeline
# Google Colab Notebook
# ================================================

# ═══════════════════════════════════════════════════════════════════════════
# CELL 1: Mount Google Drive & Install Packages
# ═══════════════════════════════════════════════════════════════════════════

from google.colab import drive
drive.mount('/content/drive')

# Install required packages
!pip install -q rasterio geopandas scikit-learn

print("✓ Packages installed")

# ═══════════════════════════════════════════════════════════════════════════
# CELL 2: Upload Pipeline Files from Your Computer
# ═══════════════════════════════════════════════════════════════════════════

# Option A: Upload all files at once
from google.colab import files
import zipfile
import os

print("📤 Upload the suds_v2.zip file (or individual .py files)...")
uploaded = files.upload()

# If you uploaded a zip file:
if any(f.endswith('.zip') for f in uploaded.keys()):
    zip_file = [f for f in uploaded.keys() if f.endswith('.zip')][0]
    with zipfile.ZipFile(zip_file, 'r') as zip_ref:
        zip_ref.extractall('/content/')
    print(f"✓ Extracted {zip_file}")
else:
    print("✓ Individual files uploaded")

# ═══════════════════════════════════════════════════════════════════════════
# CELL 3: Set Up Paths & Configuration
# ═══════════════════════════════════════════════════════════════════════════

import os
import sys

# YOUR DATA LOCATION (where your .tif files are)
DATA_ROOT = "/content/drive/MyDrive/Pilote 1/SatImg"

# Pipeline code location
PIPELINE_ROOT = "/content/suds_v2"  # or wherever you uploaded the files

# Working directory
WORK_DIR = "/content/work"
os.makedirs(WORK_DIR, exist_ok=True)
os.makedirs(f"{WORK_DIR}/results", exist_ok=True)

# Add to Python path
sys.path.insert(0, PIPELINE_ROOT)
os.chdir(WORK_DIR)

# Create symlink to your data
!rm -rf {WORK_DIR}/data
!ln -s "{DATA_ROOT}" {WORK_DIR}/data

print(f"✓ Data linked: {WORK_DIR}/data → {DATA_ROOT}")
print(f"✓ Working directory: {WORK_DIR}")
print(f"✓ Pipeline code: {PIPELINE_ROOT}")

# Verify data exists
!ls -lh "{DATA_ROOT}/chel_202410-202505" | head -10

# ═══════════════════════════════════════════════════════════════════════════
# CELL 4: Update config.py with Your Data Path
# ═══════════════════════════════════════════════════════════════════════════

# Create config.py with your actual data location
config_content = f'''
import os
DATA_ROOT    = "{DATA_ROOT}"
METADATA_DIR = os.path.join(DATA_ROOT, "sentinel2_metadata")
TIFS_DIR     = os.path.join(DATA_ROOT, "chel_202410-202505")
RESULTS_DIR  = "{WORK_DIR}/results"

RASTER_WIDTH = 357
RASTER_HEIGHT = 5450
PIXEL_SIZE_M = 10
CRS = "EPSG:32630"
ACQUISITION_DATE = "2025-05-12"
S2_TILE_ID = "30UYC"
CLOUD_COVER_PCT = 3.84823475
CLOUD_THRESHOLD = 10.0

BAND_NAMES = ["B1","B2","B3","B4","B5","B6","B7","B8","B8A","B9","B11","B12",
              "AOT","WVP","SCL","TCI_R","TCI_G","TCI_B","MSK_CLDPRB","MSK_SNWPRB",
              "QA10","QA20","QA60","MSK_CLASSI_OPAQUE","MSK_CLASSI_CIRRUS",
              "MSK_CLASSI_SNOW_ICE","RGB","NDVI","NDBI","NDWI"]

BAND_IDX = {{name: i+1 for i, name in enumerate(BAND_NAMES)}}

KEY_BANDS = {{"blue":"B2","green":"B3","red":"B4","nir":"B8","re1":"B5",
              "re2":"B6","swir1":"B11","swir2":"B12","scl":"SCL","cld":"MSK_CLDPRB"}}

INDEX_BANDS = {{"ndvi":"NDVI","ndbi":"NDBI","ndwi":"NDWI"}}

SCL_CLASSES = {{0:"No Data",1:"Saturated",2:"Dark Area",3:"Cloud Shadow",
               4:"Vegetation",5:"Bare Soil",6:"Water",7:"Unclassified",
               8:"Cloud Medium",9:"Cloud High",10:"Thin Cirrus",11:"Snow/Ice"}}
SCL_INVALID = {{0,1,3,8,9,10,11}}

TILE_SIZE = 128
MIN_VALID_FRAC = 0.60
K_RANGE = range(2,9)
KMEANS_N_INIT = 20
KMEANS_SEED = 42
DBSCAN_MIN_SAMP = 3
PCA_VARIANCE = 0.90

SEMANTIC_LABELS = [
    ("Surface Water",{{"ndwi":(0.15,1.0)}}),
    ("Dense Urban",{{"ndbi":(0.05,1.0),"ndvi":(-1.0,0.15)}}),
    ("Suburban / Roads",{{"ndbi":(0.0,0.1),"ndvi":(0.0,0.25)}}),
    ("Urban Greenspace",{{"ndbi":(-0.1,0.1),"ndvi":(0.2,0.4)}}),
    ("Vegetation / Forest",{{"ndvi":(0.35,1.0)}}),
    ("Floodplain / Fields",{{"ndvi":(0.1,0.4),"ndwi":(-0.1,0.2)}}),
    ("Mixed / Transition",{{}})
]
'''

with open(f"{PIPELINE_ROOT}/config.py", "w") as f:
    f.write(config_content)

print("✓ config.py updated with your data paths")

# ═══════════════════════════════════════════════════════════════════════════
# CELL 5: Run Diagnostic Check
# ═══════════════════════════════════════════════════════════════════════════

!python {PIPELINE_ROOT}/check_setup.py

# ═══════════════════════════════════════════════════════════════════════════
# CELL 6: RUN THE PIPELINE!
# ═══════════════════════════════════════════════════════════════════════════

%cd {WORK_DIR}
!python {PIPELINE_ROOT}/main.py

# ═══════════════════════════════════════════════════════════════════════════
# CELL 7: View Results
# ═══════════════════════════════════════════════════════════════════════════

import os
results_dir = f"{WORK_DIR}/results"

print("📊 Results generated:")
for f in sorted(os.listdir(results_dir)):
    size = os.path.getsize(f"{results_dir}/{f}") / 1024
    print(f"  • {f:<35} ({size:.1f} KB)")

# ═══════════════════════════════════════════════════════════════════════════
# CELL 8: Display Key Outputs
# ═══════════════════════════════════════════════════════════════════════════

import pandas as pd
from IPython.display import Image, display

# Show fusion comparison table
print("=" * 70)
print("FUSION COMPARISON TABLE (your RA results)")
print("=" * 70)
comparison = pd.read_csv(f"{results_dir}/fusion_comparison.csv")
display(comparison)

# Show cluster profiles
print("\n" + "=" * 70)
print("CLUSTER PROFILES — Round B (Fused)")
print("=" * 70)
profiles = pd.read_csv(f"{results_dir}/cluster_profiles_B.csv")
display(profiles[["cluster_id","n_tiles","semantic_label","suds_priority_score"]])

# Display maps
print("\n📍 Cluster Maps:")
display(Image(f"{results_dir}/cluster_map.png"))

print("\n📍 SuDS Priority Map:")
display(Image(f"{results_dir}/suds_priority_map.png"))

print("\n📊 PCA Scatter:")
display(Image(f"{results_dir}/pca_scatter.png"))

# ═══════════════════════════════════════════════════════════════════════════
# CELL 9: Download Results to Your Computer
# ═══════════════════════════════════════════════════════════════════════════

from google.colab import files
import zipfile

# Zip all results
!cd {WORK_DIR} && zip -r results.zip results/

print("📥 Downloading results.zip...")
files.download(f"{WORK_DIR}/results.zip")

print("✓ Done! Extract results.zip to see all outputs")

# ═══════════════════════════════════════════════════════════════════════════
# CELL 10: Copy Results to Google Drive (Alternative)
# ═══════════════════════════════════════════════════════════════════════════

# Copy results to your Google Drive instead of downloading
DRIVE_OUTPUT = "/content/drive/MyDrive/Pilote 1/SuDS_Results"
!mkdir -p "{DRIVE_OUTPUT}"
!cp -r {WORK_DIR}/results/* "{DRIVE_OUTPUT}/"

print(f"✓ Results copied to: {DRIVE_OUTPUT}")
print("  You can access them in your Google Drive")
