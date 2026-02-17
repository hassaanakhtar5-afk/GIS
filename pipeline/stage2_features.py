"""
Stage 2 — Tiling + Feature Extraction
========================================
The raster is 357 × 5450 px at 10m resolution.
At TILE_SIZE=128: → 2 cols × 43 rows = ~86 windows (valid ones ~44-60)

For each tile window, we extract two feature vectors:

  Round A — Single-source (satellite spectral bands only)
    Uses ALLBANDS tif: B2,B3,B4,B8,B11,B12 + SCL mask
    Features: per-band mean/std/p25/p75 + computed NDVI/NDWI/NDBI

  Round B — Fused (satellite + pre-computed index files)
    Uses Round A features PLUS:
    - Pre-computed NDVI/NDWI/NDBI from separate tifs (if available)
    - Or pre-computed index bands already inside ALLBANDS (bands 28-30)
    - Texture (GLCM contrast proxy)
    - SCL land cover fractions
    - EVI, MNDWI, BSI (Bare Soil Index)

The difference between A and B is the FUSION — B uses the
pre-composited index files your colleague prepared, which gives
richer and more reliable index values than recalculating on-the-fly.

Returns:
  features_A  (n_valid_tiles, n_features_A)
  features_B  (n_valid_tiles, n_features_B)
  tile_meta   DataFrame — spatial position of each valid tile
  col_names   dict{"A": [...], "B": [...]}
"""

import os
import sys
import warnings
import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    TILE_SIZE, MIN_VALID_FRAC, BAND_IDX, KEY_BANDS,
    SCL_INVALID, PIXEL_SIZE_M, CRS
)


# ── Helper: robust statistics ────────────────────────────────────────────────
def band_stats(arr: np.ndarray, prefix: str) -> dict:
    """
    Compute mean, std, p10, p25, p75, p90 for a 2D band array.
    Ignores NaN values.
    """
    flat = arr.flatten().astype(np.float32)
    flat = flat[np.isfinite(flat)]
    if len(flat) < 4:
        return {f"{prefix}_{s}": np.nan
                for s in ["mean", "std", "p10", "p25", "p75", "p90"]}
    return {
        f"{prefix}_mean": float(np.mean(flat)),
        f"{prefix}_std":  float(np.std(flat)),
        f"{prefix}_p10":  float(np.percentile(flat, 10)),
        f"{prefix}_p25":  float(np.percentile(flat, 25)),
        f"{prefix}_p75":  float(np.percentile(flat, 75)),
        f"{prefix}_p90":  float(np.percentile(flat, 90)),
    }


def texture_contrast(arr: np.ndarray) -> float:
    """Fast GLCM contrast proxy = sum of squared differences between neighbors."""
    a = np.nan_to_num(arr.astype(np.float32))
    if a.size < 4:
        return 0.0
    dh = np.diff(a, axis=1)
    dv = np.diff(a, axis=0)
    return float(np.mean(dh**2) + np.mean(dv**2))


def safe_index(num: np.ndarray, den: np.ndarray) -> np.ndarray:
    """Compute (num - den) / (num + den) safely."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(
            (num + den) != 0,
            (num - den) / (num + den),
            np.nan
        )


# ── Read a window from a raster, masking nodata ──────────────────────────────
def read_window(src, band: int, window: Window | None) -> np.ndarray:
    """Read one band as float32, replacing nodata with NaN."""
    kw = {"window": window} if window else {}
    data = src.read(band, **kw).astype(np.float32)
    nd = src.nodata
    if nd is not None:
        data[data == nd] = np.nan
    data[~np.isfinite(data)] = np.nan
    return data


# ── SCL-based valid pixel mask ────────────────────────────────────────────────
def scl_valid_mask(scl_arr: np.ndarray) -> np.ndarray:
    """True where pixel is valid (not cloud, shadow, snow, nodata)."""
    mask = np.ones(scl_arr.shape, dtype=bool)
    for invalid_val in SCL_INVALID:
        mask &= (scl_arr != invalid_val)
    return mask


# ── Main feature extraction for one tile window ──────────────────────────────
def extract_tile_features(
    allbands_src,
    ndvi_src,
    ndwi_src,
    ndbi_src,
    window: Window | None,
    n_bands_allbands: int,
) -> tuple[dict, dict, float]:
    """
    Extract Round A and Round B feature dicts for a single tile window.

    Returns
    -------
    feat_A      : dict — satellite spectral features (single-source)
    feat_B_extra: dict — additional fused features (pre-computed indices)
    valid_frac  : float — fraction of valid (non-cloud) pixels
    """
    feat_A = {}
    feat_B_extra = {}

    # ── Read core spectral bands from ALLBANDS ────────────────────────────
    bands = {}
    for name, band_name in KEY_BANDS.items():
        idx = BAND_IDX.get(band_name)
        if idx and idx <= n_bands_allbands:
            bands[name] = read_window(allbands_src, idx, window)
        else:
            bands[name] = None

    # ── SCL-based cloud/shadow masking ────────────────────────────────────
    scl_idx = BAND_IDX.get("SCL")
    if scl_idx and scl_idx <= n_bands_allbands:
        scl = read_window(allbands_src, scl_idx, window)
        valid_mask = scl_valid_mask(scl)
        valid_frac = float(np.mean(valid_mask))

        # Apply mask to all bands
        for name in bands:
            if bands[name] is not None:
                bands[name] = np.where(valid_mask, bands[name], np.nan)

        # SCL land cover fractions — useful fusion features
        scl_clean = scl.astype(float)
        feat_B_extra["scl_veg_frac"]     = float(np.mean(scl_clean == 4))
        feat_B_extra["scl_soil_frac"]    = float(np.mean(scl_clean == 5))
        feat_B_extra["scl_water_frac"]   = float(np.mean(scl_clean == 6))
        feat_B_extra["scl_cloud_frac"]   = float(np.mean(np.isin(
            scl_clean.astype(int), [3, 8, 9, 10])))
    else:
        valid_frac = 1.0

    # ── Check valid fraction ───────────────────────────────────────────────
    feat_A["valid_frac"] = valid_frac

    # ── Per-band statistics (spectral features — Round A) ─────────────────
    for name in ["blue", "green", "red", "nir", "re1", "re2", "swir1", "swir2"]:
        arr = bands.get(name)
        if arr is not None:
            feat_A.update(band_stats(arr, name))

    # ── Compute spectral indices from raw bands (Round A) ─────────────────
    red   = bands.get("red")
    nir   = bands.get("nir")
    green = bands.get("green")
    blue  = bands.get("blue")
    swir1 = bands.get("swir1")
    swir2 = bands.get("swir2")
    re1   = bands.get("re1")

    if red is not None and nir is not None:
        ndvi_calc = safe_index(nir, red)
        feat_A.update(band_stats(ndvi_calc, "ndvi_calc"))
        feat_A["ndvi_green_frac"] = float(np.nanmean(ndvi_calc > 0.30))
        feat_A["ndvi_dense_frac"] = float(np.nanmean(ndvi_calc > 0.50))

    if green is not None and nir is not None:
        ndwi_calc = safe_index(green, nir)
        feat_A.update(band_stats(ndwi_calc, "ndwi_calc"))
        feat_A["ndwi_water_frac"] = float(np.nanmean(ndwi_calc > 0.10))

    if swir1 is not None and nir is not None:
        ndbi_calc = safe_index(swir1, nir)
        feat_A.update(band_stats(ndbi_calc, "ndbi_calc"))
        feat_A["ndbi_urban_frac"] = float(np.nanmean(ndbi_calc > 0.0))

    # MNDWI (Modified NDWI) — better for urban water detection
    if green is not None and swir1 is not None:
        mndwi = safe_index(green, swir1)
        feat_A.update(band_stats(mndwi, "mndwi"))

    # EVI — Enhanced Vegetation Index (less soil noise than NDVI)
    if nir is not None and red is not None and blue is not None:
        with np.errstate(divide="ignore", invalid="ignore"):
            denom = nir + 6 * red - 7.5 * blue + 1
            evi   = np.where(denom != 0, 2.5 * (nir - red) / denom, np.nan)
        feat_A.update(band_stats(evi, "evi"))

    # BSI — Bare Soil Index (important for SuDS drainage modelling)
    if swir1 is not None and red is not None and nir is not None and blue is not None:
        with np.errstate(divide="ignore", invalid="ignore"):
            bsi_num = (swir1 + red) - (nir + blue)
            bsi_den = (swir1 + red) + (nir + blue)
            bsi = np.where(bsi_den != 0, bsi_num / bsi_den, np.nan)
        feat_A.update(band_stats(bsi, "bsi"))

    # Red Edge NDVI — sensitive to vegetation stress (useful near floodplains)
    if re1 is not None and red is not None:
        rendvi = safe_index(re1, red)
        feat_A.update(band_stats(rendvi, "rendvi"))

    # ── Texture features (Round B) ────────────────────────────────────────
    for name in ["nir", "red", "swir1"]:
        arr = bands.get(name)
        if arr is not None:
            feat_B_extra[f"texture_{name}"] = texture_contrast(
                np.nan_to_num(arr))

    # Spectral ratios (Round B — useful for distinguishing subtle land covers)
    if nir is not None and red is not None and np.nanstd(red) > 0:
        with np.errstate(divide="ignore", invalid="ignore"):
            feat_B_extra["ratio_nir_red"]   = float(np.nanmean(
                nir / np.where(red > 0, red, np.nan)))
            feat_B_extra["ratio_swir1_nir"] = float(np.nanmean(
                swir1 / np.where(nir > 0, nir, np.nan))) if swir1 is not None else np.nan
            feat_B_extra["ratio_nir_swir2"] = float(np.nanmean(
                nir / np.where(swir2 > 0, swir2, np.nan))) if swir2 is not None else np.nan

    # ── Pre-computed index files (FUSION — Round B only) ──────────────────
    kw = {"window": window} if window else {}

    for name, src in [("ndvi_file", ndvi_src),
                       ("ndwi_file", ndwi_src),
                       ("ndbi_file", ndbi_src)]:
        if src is not None:
            try:
                arr = src.read(1, **kw).astype(np.float32)
                nd  = src.nodata
                if nd is not None:
                    arr[arr == nd] = np.nan
                arr[~np.isfinite(arr)] = np.nan
                feat_B_extra.update(band_stats(arr, name))

                # Threshold fractions
                if "ndvi" in name:
                    feat_B_extra["ndvi_file_green"] = float(np.nanmean(arr > 0.30))
                elif "ndwi" in name:
                    feat_B_extra["ndwi_file_water"] = float(np.nanmean(arr > 0.10))
                elif "ndbi" in name:
                    feat_B_extra["ndbi_file_urban"] = float(np.nanmean(arr > 0.0))
            except Exception:
                pass

    # ── Also read pre-computed bands INSIDE ALLBANDS (bands 28-30) ────────
    for band_label, band_name in [("ndvi_ab", "NDVI"), ("ndwi_ab", "NDWI"), ("ndbi_ab", "NDBI")]:
        idx = BAND_IDX.get(band_name)
        if idx and idx <= n_bands_allbands:
            try:
                arr = read_window(allbands_src, idx, window)
                feat_B_extra.update(band_stats(arr, band_label))
            except Exception:
                pass

    return feat_A, feat_B_extra, valid_frac


# ── Generate tile windows ─────────────────────────────────────────────────────
def generate_windows(width: int, height: int, tile_size: int):
    """
    Yield (Window, row_off, col_off) for a raster of given size.
    For 357×5450 at tile_size=128:
      cols: 0, 128, 229 (partial) → 3 windows
      rows: 0, 128, 256, ... 5376 → 43 windows
      Total: ~129 windows, valid ones ~50-80
    """
    for row_off in range(0, height, tile_size):
        for col_off in range(0, width, tile_size):
            win_w = min(tile_size, width  - col_off)
            win_h = min(tile_size, height - row_off)
            # Skip very small edge windows
            if win_w < tile_size // 2 or win_h < tile_size // 2:
                continue
            yield Window(col_off, row_off, win_w, win_h), row_off, col_off


# ── Main ──────────────────────────────────────────────────────────────────────
def run(data_files: dict) -> tuple[np.ndarray, np.ndarray, pd.DataFrame, dict]:
    """
    Execute Stage 2.

    Returns
    -------
    features_A  : np.ndarray (n_tiles, p_A)
    features_B  : np.ndarray (n_tiles, p_B)  — A + extra fused features
    tile_meta   : DataFrame — spatial metadata per valid tile
    col_names   : {"A": [...], "B": [...]}
    """
    print("\n── Stage 2: Tiling + Feature Extraction ────────────────────────")

    allbands_path = data_files["allbands"]
    ndvi_path     = data_files.get("ndvi")
    ndwi_path     = data_files.get("ndwi")
    ndbi_path     = data_files.get("ndbi")

    # Open all sources (keep open throughout for efficiency)
    allbands_src = rasterio.open(allbands_path)
    ndvi_src     = rasterio.open(ndvi_path)  if ndvi_path else None
    ndwi_src     = rasterio.open(ndwi_path)  if ndwi_path else None
    ndbi_src     = rasterio.open(ndbi_path)  if ndbi_path else None

    n_bands      = allbands_src.count
    width        = allbands_src.width
    height       = allbands_src.height
    transform    = allbands_src.transform

    # Estimate tile count for progress display
    windows_list = list(generate_windows(width, height, TILE_SIZE))
    print(f"  📐 Raster size   : {width} × {height} px")
    print(f"  📐 Tile size     : {TILE_SIZE} × {TILE_SIZE} px")
    print(f"  📐 Total windows : {len(windows_list)} (before validity filter)")
    print(f"  📐 Expected valid: ~{int(len(windows_list)*0.7)} tiles")

    rows_A, rows_B, meta_rows = [], [], []
    skipped = 0

    for i, (window, row_off, col_off) in enumerate(windows_list):
        try:
            feat_A, feat_B_extra, valid_frac = extract_tile_features(
                allbands_src, ndvi_src, ndwi_src, ndbi_src,
                window, n_bands
            )

            if valid_frac < MIN_VALID_FRAC:
                skipped += 1
                continue

            rows_A.append(feat_A)
            rows_B.append({**feat_A, **feat_B_extra})

            # Compute real-world bounding box (EPSG:32630)
            x_min = transform.c + col_off * transform.a
            y_max = transform.f + row_off * transform.e
            x_max = x_min + window.width  * transform.a
            y_min = y_max + window.height * transform.e

            meta_rows.append({
                "tile_uid":    f"tile_r{row_off:05d}_c{col_off:05d}",
                "row_off":     row_off,
                "col_off":     col_off,
                "win_width":   window.width,
                "win_height":  window.height,
                "x_min":       float(x_min),
                "y_min":       float(min(y_min, y_max)),
                "x_max":       float(x_max),
                "y_max":       float(max(y_min, y_max)),
                "cx":          float((x_min + x_max) / 2),
                "cy":          float((min(y_min,y_max) + max(y_min,y_max)) / 2),
                "valid_frac":  valid_frac,
                "crs":         CRS,
                "acq_date":    data_files.get("metadata", {}).get("date", "2025-05-12"),
            })

        except Exception as e:
            skipped += 1
            if i < 5:
                print(f"  ⚠️  Window r{row_off}/c{col_off}: {e}")

    # Close rasters
    allbands_src.close()
    for src in [ndvi_src, ndwi_src, ndbi_src]:
        if src:
            src.close()

    if not rows_A:
        raise ValueError(
            "❌ No valid tiles extracted.\n"
            f"   All {len(windows_list)} windows were skipped.\n"
            f"   Try lowering MIN_VALID_FRAC in config.py (current: {MIN_VALID_FRAC})"
        )

    # Build DataFrames
    df_A = pd.DataFrame(rows_A).fillna(0)
    df_B = pd.DataFrame(rows_B).fillna(0)
    tile_meta = pd.DataFrame(meta_rows)

    feat_A = df_A.values.astype(np.float32)
    feat_B = df_B.values.astype(np.float32)

    col_names = {"A": list(df_A.columns), "B": list(df_B.columns)}

    # Save column names for later stages
    import pickle
    os.makedirs("results", exist_ok=True)
    with open("results/feature_columns.pkl", "wb") as f:
        pickle.dump(col_names, f)

    print(f"\n  ✅ Extraction complete:")
    print(f"     Valid tiles       : {len(rows_A)}")
    print(f"     Skipped (cloud)   : {skipped}")
    print(f"     Features Round A  : {feat_A.shape[1]}  (satellite only)")
    print(f"     Features Round B  : {feat_B.shape[1]}  (fused)")
    print(f"     Coverage          : ~{len(rows_A)*TILE_SIZE*TILE_SIZE*PIXEL_SIZE_M**2/1e6:.2f} km²")

    return feat_A, feat_B, tile_meta, col_names
