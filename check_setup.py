#!/usr/bin/env python3
"""
Quick diagnostic script - run this BEFORE main.py to check your setup
"""

import os
import sys

print("=" * 65)
print("  Diagnostic Check — SuDS Pipeline Environment")
print("=" * 65)

# 1. Check Python version
print(f"\n✓ Python version: {sys.version}")

# 2. Check required packages
print("\n📦 Checking required packages...")
required = {
    "rasterio": "1.3+",
    "numpy": "1.24+",
    "pandas": "2.0+",
    "sklearn": "1.3+",
    "matplotlib": "3.7+"
}

missing = []
for pkg, ver in required.items():
    try:
        if pkg == "sklearn":
            import sklearn
            print(f"   ✓ scikit-learn {sklearn.__version__}")
        else:
            mod = __import__(pkg)
            v = getattr(mod, "__version__", "unknown")
            print(f"   ✓ {pkg} {v}")
    except ImportError:
        print(f"   ✗ {pkg} — NOT FOUND")
        missing.append(pkg)

if missing:
    print(f"\n❌ Missing packages: {', '.join(missing)}")
    print("\n💡 Install with:")
    print("   pip install rasterio numpy pandas scikit-learn matplotlib")
    sys.exit(1)

# 3. Check directory structure
print("\n📁 Checking directory structure...")
cwd = os.getcwd()
print(f"   Current directory: {cwd}")

required_dirs = {
    "pipeline": "Pipeline modules",
    "data": "Data folder (create if missing)",
}

for dirname, desc in required_dirs.items():
    path = os.path.join(cwd, dirname)
    if os.path.isdir(path):
        print(f"   ✓ {dirname}/ — {desc}")
    else:
        if dirname == "data":
            os.makedirs(path, exist_ok=True)
            print(f"   ⚠ {dirname}/ created — {desc}")
        else:
            print(f"   ✗ {dirname}/ — MISSING")

# 4. Check for pipeline files
print("\n📄 Checking pipeline files...")
pipeline_files = [
    "config.py",
    "main.py",
    "pipeline/__init__.py",
    "pipeline/stage1_load.py",
    "pipeline/stage2_features.py",
    "pipeline/stage3_reduce.py",
    "pipeline/stage4_cluster.py",
    "pipeline/stage5_evaluate.py",
    "pipeline/stage6_visualize.py",
]

all_ok = True
for filepath in pipeline_files:
    if os.path.isfile(filepath):
        print(f"   ✓ {filepath}")
    else:
        print(f"   ✗ {filepath} — MISSING")
        all_ok = False

# 5. Check data folder contents
print("\n📂 Checking data folder contents...")
data_dir = os.path.join(cwd, "data")
if os.path.isdir(data_dir):
    subdirs = [d for d in os.listdir(data_dir) if os.path.isdir(os.path.join(data_dir, d))]
    if subdirs:
        for subdir in subdirs:
            full_path = os.path.join(data_dir, subdir)
            tifs = [f for f in os.listdir(full_path) if f.endswith(".tif")]
            jsons = [f for f in os.listdir(full_path) if f.endswith(".json")]
            print(f"   📁 {subdir}/ — {len(tifs)} .tif file(s), {len(jsons)} .json file(s)")
            if tifs:
                for tif in tifs[:3]:  # show first 3
                    print(f"      • {tif}")
    else:
        print("   ⚠ data/ is empty")
        print("\n💡 Create folder structure:")
        print("   data/")
        print("     chel_202410-202505/")
        print("       *allbands*.tif")
        print("       *ndvi*.tif (optional)")
        print("       *ndwi*.tif (optional)")
        print("       *ndbi*.tif (optional)")
        print("     sentinel2_metadata/")
        print("       S2_median_20250512_metadata.json")

# 6. Final verdict
print("\n" + "=" * 65)
if all_ok and not missing:
    print("  ✅  Environment check PASSED")
    print("  💡 Ready to run: python main.py")
else:
    print("  ❌  Environment check FAILED")
    print("  💡 Fix the issues above before running main.py")
print("=" * 65)
