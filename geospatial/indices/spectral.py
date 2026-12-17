"""Sentinel-2 vegetation and moisture index formulas with strict band validation."""

import numpy as np


def _normalized_difference(band_a: np.ndarray, band_b: np.ndarray) -> np.ndarray:
    a = band_a.astype(np.float64)
    b = band_b.astype(np.float64)
    denom = a + b
    result = np.full_like(denom, np.nan, dtype=np.float64)
    valid = np.isfinite(a) & np.isfinite(b) & (np.abs(denom) > 1e-9)
    result[valid] = (a[valid] - b[valid]) / denom[valid]
    return np.clip(result, -1.0, 1.0)


def compute_ndvi(nir_b08: np.ndarray, red_b04: np.ndarray) -> np.ndarray:
    """NDVI = (B08 - B04) / (B08 + B04): vegetation greenness."""
    return _normalized_difference(nir_b08, red_b04)


def compute_ndwi_mcfeeters(green_b03: np.ndarray, nir_b08: np.ndarray) -> np.ndarray:
    """McFeeters NDWI = (B03 - B08) / (B03 + B08): surface water / inundation."""
    return _normalized_difference(green_b03, nir_b08)


def compute_ndmi(nir_b08: np.ndarray, swir1_b11: np.ndarray) -> np.ndarray:
    """NDMI = (B08 - B11) / (B08 + B11): vegetation canopy moisture content."""
    return _normalized_difference(nir_b08, swir1_b11)


def compute_ndre(nir_b08: np.ndarray, red_edge1_b05: np.ndarray) -> np.ndarray:
    """NDRE = (B08 - B05) / (B08 + B05): red-edge chlorophyll sensitivity."""
    return _normalized_difference(nir_b08, red_edge1_b05)


def scl_valid_vegetation_mask(scl: np.ndarray) -> np.ndarray:
    """Return boolean mask keeping clear Sentinel-2 L2A land/vegetation pixels (SCL 4, 5, 6, 7)."""
    # SCL classes: 4=Vegetation, 5=Not vegetated, 6=Water, 7=Unclassified; excludes clouds/shadows (3,8,9,10)
    return np.isin(scl, [4, 5, 6, 7])
