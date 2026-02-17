"""
AI4MultiGIS — Pilot 1: SuDS Chelmsford
Clustering Pipeline — Research Assistant Module
================================================
Run: python main.py
"""

import os
import sys

# Fix import path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

os.makedirs("results", exist_ok=True)

print("=" * 65)
print("  AI4MultiGIS — Pilot 1 SuDS Clustering Pipeline")
print("  Chelmsford, Essex | Sentinel-2 | May 2025")
print("=" * 65)

try:
    from pipeline.stage1_load      import run as stage1
    from pipeline.stage2_features  import run as stage2
    from pipeline.stage3_reduce    import run as stage3
    from pipeline.stage4_cluster   import run as stage4
    from pipeline.stage5_evaluate  import run as stage5
    from pipeline.stage6_visualize import run as stage6
except ModuleNotFoundError as e:
    print(f"\n❌ Import error: {e}")
    print("\n📋 Current directory structure:")
    for root, dirs, files in os.walk("."):
        level = root.replace(".", "", 1).count(os.sep)
        indent = " " * 2 * level
        print(f"{indent}{os.path.basename(root)}/")
        subindent = " " * 2 * (level + 1)
        for file in files:
            if file.endswith((".py", ".json")):
                print(f"{subindent}{file}")
    print("\n💡 Make sure you're running from the project root:")
    print("   cd /path/to/suds_v2")
    print("   python main.py")
    sys.exit(1)

# Execute
data_files              = stage1()
feat_A, feat_B, \
tile_meta, col_names    = stage2(data_files)
red_A, red_B, \
pca_A, pca_B            = stage3(feat_A, feat_B)
labels_A, labels_B      = stage4(red_A, red_B, tile_meta)
metrics                 = stage5(feat_A, feat_B, labels_A, labels_B, tile_meta)
stage6(tile_meta, labels_A, labels_B, feat_A, feat_B, pca_A, metrics)

print("\n" + "=" * 65)
print("  ✅  Pipeline complete!")
print("  📁  Results in: results/")
print("=" * 65)
