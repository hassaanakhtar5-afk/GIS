# Troubleshooting Guide — SuDS Clustering Pipeline

## Quick Fixes for Common Errors

### ❌ Error: `ModuleNotFoundError: No module named 'pipeline'`

**Cause:** Running from wrong directory or Python can't find the pipeline folder.

**Fix:**
```bash
# Make sure you're in the suds_v2 folder
cd /path/to/suds_v2

# Verify structure (should show pipeline/ folder)
ls -la

# Run from this directory
python main.py
```

**Alternative fix (Google Colab):**
```python
# If using Colab, add this at the top of main.py:
import sys
sys.path.insert(0, '/content/GIS')  # adjust path
```

---

### ❌ Error: `No .tif files found in: data/chel_202410-202505`

**Cause:** Data folder is empty or in wrong location.

**Fix:**
```bash
# Create the folder structure
mkdir -p data/chel_202410-202505
mkdir -p data/sentinel2_metadata

# Move your .tif files there
mv /path/to/your/*.tif data/chel_202410-202505/
mv S2_median_20250512_metadata.json data/sentinel2_metadata/

# Verify
ls data/chel_202410-202505/*.tif
```

**Expected files:**
- At minimum: 1 file with "allband" in its name (required)
- Optionally: files with "ndvi", "ndwi", "ndbi", "rgb" in their names

---

### ❌ Error: `ImportError: No module named 'rasterio'`

**Cause:** Missing Python packages.

**Fix:**
```bash
pip install rasterio numpy pandas scikit-learn matplotlib
```

**If pip fails on rasterio (common on Windows):**
```bash
# Use conda instead
conda install -c conda-forge rasterio numpy pandas scikit-learn matplotlib
```

---

### ❌ Error: `No valid tiles extracted`

**Cause:** All tiles were filtered out due to high cloud cover or nodata.

**Fix Option 1 — Lower the threshold:**
Edit `config.py`:
```python
MIN_VALID_FRAC = 0.40   # was 0.60 — allows tiles with 60% nodata
```

**Fix Option 2 — Use smaller tiles:**
Edit `config.py`:
```python
TILE_SIZE = 64    # was 128 — creates more tiles
```

---

### ❌ Error: `ValueError: all input arrays must have the same shape`

**Cause:** NDVI/NDWI/NDBI .tif files have different sizes than ALLBANDS.

**Fix:**
Check raster sizes:
```python
import rasterio
for f in ["allbands.tif", "ndvi.tif", "ndwi.tif", "ndbi.tif"]:
    with rasterio.open(f"data/chel_202410-202505/{f}") as src:
        print(f"{f}: {src.width} × {src.height}")
```

If sizes differ, the pipeline will skip the mismatched files (not critical).

---

### ❌ Warning: `Width 360 differs from expected 357`

**Cause:** Minor reprojection differences (normal).

**Action:** This is just a warning — pipeline continues. If difference is >10px, check CRS.

---

### ❌ Error: `KeyError: 'B8'` or `Band index out of range`

**Cause:** ALLBANDS file doesn't have 30 bands, or band order is different.

**Fix:**
Check actual band count:
```python
import rasterio
with rasterio.open("data/chel_202410-202505/your_allbands.tif") as src:
    print(f"Bands: {src.count}")
    print(f"Band names: {src.descriptions}")
```

Then edit `config.py` → `BAND_NAMES` list to match your actual band order.

---

## Step-by-Step Debug Process

### 1. Run the diagnostic script first
```bash
python check_setup.py
```
This will tell you exactly what's missing.

### 2. Check your folder structure
```
suds_v2/
├── main.py              ← YOU ARE HERE when you run python main.py
├── config.py
├── check_setup.py
├── pipeline/
│   ├── __init__.py
│   ├── stage1_load.py
│   ├── stage2_features.py
│   ├── stage3_reduce.py
│   ├── stage4_cluster.py
│   ├── stage5_evaluate.py
│   └── stage6_visualize.py
├── data/
│   ├── chel_202410-202505/
│   │   ├── *allbands*.tif     ← REQUIRED
│   │   ├── *ndvi*.tif          ← optional
│   │   ├── *ndwi*.tif          ← optional
│   │   └── *ndbi*.tif          ← optional
│   └── sentinel2_metadata/
│       └── S2_median_20250512_metadata.json
└── results/                    ← created automatically
```

### 3. Verify imports manually
```bash
cd /path/to/suds_v2
python -c "from pipeline.stage1_load import run; print('✓ Import works')"
```

### 4. Run stage-by-stage (for debugging)
```python
# In Python console from suds_v2/ directory
import sys
sys.path.insert(0, '.')

from pipeline.stage1_load import run as stage1
data_files = stage1()  # If this works, stage 1 is OK

from pipeline.stage2_features import run as stage2
feat_A, feat_B, tile_meta, cols = stage2(data_files)  # Test stage 2
```

---

## Google Colab Specific Issues

If running in Colab:

```python
# 1. Upload files
from google.colab import files
uploaded = files.upload()  # Upload your .tif files

# 2. Organize
!mkdir -p data/chel_202410-202505
!mkdir -p data/sentinel2_metadata
!mv *.tif data/chel_202410-202505/
!mv *.json data/sentinel2_metadata/

# 3. Install packages
!pip install rasterio

# 4. Fix imports in main.py
import sys
sys.path.insert(0, '/content')

# 5. Run
!python main.py
```

---

## Minimal Test Case

If nothing works, try this minimal test:

```python
# test_minimal.py
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))

print("Testing imports...")
try:
    from pipeline.stage1_load import run as stage1
    print("✓ Stage 1 imported")
    
    from config import TILE_SIZE, CRS
    print(f"✓ Config loaded: TILE_SIZE={TILE_SIZE}, CRS={CRS}")
    
    print("\nTesting rasterio...")
    import rasterio
    print(f"✓ Rasterio {rasterio.__version__}")
    
    print("\n✅ All basic imports work!")
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
```

Run: `python test_minimal.py`

---

## Still Stuck?

**Share this diagnostic output:**
```bash
python check_setup.py > setup_log.txt 2>&1
```

Then share `setup_log.txt` so I can see exactly what's wrong.
