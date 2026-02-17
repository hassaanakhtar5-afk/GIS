"""
Stage 1 — Data Loading & Validation
=====================================
What this stage does:
  1. Reads the metadata JSON (S2_median_20250512_metadata.json)
  2. Discovers all .tif files in chel_202410-202505/
  3. Classifies each .tif by type: ALLBANDS, RGB, NDVI, NDWI, NDBI
  4. Validates raster properties (CRS, size, band count)
  5. Confirms cloud cover is acceptable (already 3.85% from metadata)
  6. Returns a dict of validated file paths ready for Stage 2

Known from metadata:
  - Single composite: S2_median_20250512
  - Size: 357 × 5450 px at 10m → covers ~3.57km × 54.5km
  - 30 bands in ALLBANDS tif
  - Pre-computed: NDVI, NDWI, NDBI (either as separate tifs or inside allbands)
  - Cloud cover: 3.85% — no filtering needed (already median-composited)
"""

import os
import sys
import json
import glob
import warnings
import numpy as np
import rasterio
from pathlib import Path

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    DATA_ROOT, METADATA_DIR, TIFS_DIR, CRS,
    RASTER_WIDTH, RASTER_HEIGHT, BAND_NAMES
)


# ── File type detection ──────────────────────────────────────────────────────
# Keywords to classify tif files. Order matters — more specific first.
TIF_TYPE_KEYWORDS = {
    "allbands": ["allband", "all_band", "allbands", "all_bands", "median"],
    "rgb":      ["_rgb", "-rgb"],
    "ndvi":     ["ndvi"],
    "ndwi":     ["ndwi"],
    "ndbi":     ["ndbi"],
}


def classify_tif(filepath: str) -> str:
    """Return the type label for a .tif file based on its filename."""
    name = os.path.basename(filepath).lower()
    for label, keywords in TIF_TYPE_KEYWORDS.items():
        if any(kw in name for kw in keywords):
            return label
    return "unknown"


def validate_raster(path: str, expected_type: str) -> dict:
    """
    Open a raster and return its properties + validation status.
    """
    result = {
        "path":    path,
        "type":    expected_type,
        "valid":   False,
        "width":   None, "height": None,
        "n_bands": None, "crs":    None,
        "dtype":   None, "nodata": None,
        "issues":  [],
    }
    try:
        with rasterio.open(path) as src:
            result["width"]   = src.width
            result["height"]  = src.height
            result["n_bands"] = src.count
            result["crs"]     = str(src.crs)
            result["dtype"]   = str(src.dtypes[0])
            result["nodata"]  = src.nodata
            result["transform"] = src.transform

            # Validate CRS
            if "32630" not in str(src.crs):
                result["issues"].append(f"CRS is {src.crs} — expected EPSG:32630")

            # Validate size (allow small tolerance for reprojection differences)
            if abs(src.width - RASTER_WIDTH) > 5:
                result["issues"].append(
                    f"Width {src.width} differs from expected {RASTER_WIDTH}")
            if abs(src.height - RASTER_HEIGHT) > 20:
                result["issues"].append(
                    f"Height {src.height} differs from expected {RASTER_HEIGHT}")

            # Band count expectations
            expected_bands = {
                "allbands": len(BAND_NAMES),  # 30
                "rgb":      3,
                "ndvi":     1,
                "ndwi":     1,
                "ndbi":     1,
            }
            exp = expected_bands.get(expected_type)
            if exp and src.count != exp:
                # Not necessarily an error — just informational
                result["issues"].append(
                    f"Band count {src.count} (expected ~{exp} for {expected_type})")

            result["valid"] = True   # readable = valid enough to proceed

    except Exception as e:
        result["issues"].append(f"Cannot open: {e}")

    return result


def load_metadata(metadata_dir: str) -> dict:
    """
    Load the JSON metadata file. Returns the parsed dict or empty dict.
    Searches for any .json in the metadata dir (flat or subdirs).
    """
    search_paths = [
        os.path.join(metadata_dir, "*.json"),
        os.path.join(metadata_dir, "**", "*.json"),
        os.path.join(metadata_dir, "cloud_lt_10", "*.json"),
    ]
    found = []
    for pattern in search_paths:
        found.extend(glob.glob(pattern, recursive=True))
    found = list(set(found))

    if not found:
        print(f"  ⚠️  No JSON metadata found in {metadata_dir}")
        return {}

    # Use the first (or only) JSON file
    with open(found[0], "r") as f:
        meta = json.load(f)
    print(f"  📋 Metadata loaded: {found[0]}")
    print(f"     ID          : {meta.get('id', 'unknown')}")
    print(f"     Date        : {meta.get('date', 'unknown')}")
    print(f"     Cloud cover : {meta.get('cloud_cover', 'unknown'):.2f}%")
    print(f"     Size        : {meta.get('width')} × {meta.get('height')} px")
    print(f"     Bands       : {len(meta.get('bands', []))}")
    print(f"     CRS         : {meta.get('srs', 'unknown')}")
    return meta


def discover_tifs(tifs_dir: str) -> dict[str, list]:
    """
    Scan the tifs directory and classify all .tif files.
    Returns dict: { type_label: [list of file paths] }
    """
    # Search recursively
    all_tifs = glob.glob(os.path.join(tifs_dir, "**", "*.tif"), recursive=True)
    all_tifs += glob.glob(os.path.join(tifs_dir, "*.tif"))
    all_tifs = sorted(set(all_tifs))

    if not all_tifs:
        raise FileNotFoundError(
            f"\n❌ No .tif files found in: {tifs_dir}\n"
            f"   Please place your tif files there or set SUDS_DATA_DIR.\n"
            f"   Expected files like:\n"
            f"     *_allbands.tif  or  *allbands*.tif\n"
            f"     *_rgb.tif\n"
            f"     *_ndwi.tif\n"
            f"     *_ndbi.tif\n"
        )

    classified = {
        "allbands": [], "rgb": [], "ndvi": [],
        "ndwi":     [], "ndbi": [], "unknown": []
    }
    for tif in all_tifs:
        label = classify_tif(tif)
        classified[label].append(tif)

    return classified


def run() -> dict:
    """
    Execute Stage 1.

    Returns
    -------
    data_files : dict with keys:
        "metadata"   → parsed JSON dict
        "allbands"   → path to allbands tif (required)
        "rgb"        → path to RGB tif (optional)
        "ndvi"       → path to NDVI tif (optional)
        "ndwi"       → path to NDWI tif (optional)
        "ndbi"       → path to NDBI tif (optional)
        "raster_info"→ dict of validated raster properties
    """
    print("\n── Stage 1: Data Loading & Validation ──────────────────────────")

    # 1. Load metadata JSON
    meta = load_metadata(METADATA_DIR)

    # 2. Discover tifs
    print(f"\n  🔍 Scanning: {TIFS_DIR}")
    classified = discover_tifs(TIFS_DIR)

    print(f"\n  📁 Files found:")
    for label, files in classified.items():
        if files:
            for f in files:
                print(f"     [{label:10s}] {os.path.basename(f)}")

    # 3. Validate each type
    raster_info = {}
    data_files  = {"metadata": meta}

    for label in ["allbands", "rgb", "ndvi", "ndwi", "ndbi"]:
        files = classified.get(label, [])
        if not files:
            data_files[label] = None
            continue

        # Use the first file of each type (there should be one per type)
        path = files[0]
        info = validate_raster(path, label)
        raster_info[label] = info
        data_files[label]  = path

        status = "✅" if info["valid"] else "❌"
        issues = f" — {', '.join(info['issues'])}" if info["issues"] else ""
        print(f"\n  {status} {label.upper():10s}: {os.path.basename(path)}")
        print(f"     Size : {info['width']} × {info['height']} px")
        print(f"     Bands: {info['n_bands']}  |  CRS: {info['crs']}{issues}")

    # 4. Check that at minimum ALLBANDS is present
    if data_files.get("allbands") is None:
        raise FileNotFoundError(
            "❌ ALLBANDS tif not found. This is required.\n"
            "   Expected a file with 'allband' or 'allbands' in its name."
        )

    data_files["raster_info"] = raster_info

    # 5. Summary
    print(f"\n  📊 Summary:")
    print(f"     Required ALLBANDS  : {'✅' if data_files['allbands'] else '❌'}")
    print(f"     Optional RGB       : {'✅' if data_files['rgb']      else '⚪ not found (ok)'}")
    print(f"     Optional NDVI      : {'✅' if data_files['ndvi']     else '⚪ not found (ok)'}")
    print(f"     Optional NDWI      : {'✅' if data_files['ndwi']     else '⚪ not found (ok)'}")
    print(f"     Optional NDBI      : {'✅' if data_files['ndbi']     else '⚪ not found (ok)'}")
    print(f"\n  ℹ️  Cloud cover: {meta.get('cloud_cover', 0):.2f}% — "
          f"{'✅ below threshold, no filtering needed' if meta.get('cloud_cover', 100) < 10 else '⚠️ above 10%'}")

    print(f"\n  ✅ Stage 1 complete — data validated and ready")
    return data_files


if __name__ == "__main__":
    result = run()
