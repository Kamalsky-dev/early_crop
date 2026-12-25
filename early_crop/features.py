"""Turn satellite bands into the numbers the model sees for each pixel."""

import numpy as np

S2_BANDS = ["B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "B08A", "B09", "B11", "B12"]


def remove_offset(bands):
    """Undo the +1000 that Copernicus adds to newer Sentinel-2 files.

    Files made with processing baseline 04.00 or later (from January 2022, and
    older images that were processed again) store reflectance x 10000 + 1000.
    Red light (B04) is dark over crops, so if even the darkest 1% of its pixels
    lie above 1000, the offset is there.
    """
    bands = bands.astype(float)
    if np.percentile(bands[S2_BANDS.index("B04")], 1) > 1000:
        bands = np.clip(bands - 1000, 0, None)
    return bands


def ratio(a, b):
    """(a - b) / (a + b), and 0 where both are 0."""
    total = a + b
    return np.divide(a - b, total, out=np.zeros_like(total, dtype=float), where=total != 0)


def local_binary_pattern(image):
    """Texture code from 0 to 255: which of the 8 neighbours are at least as bright.

    Neighbours are read clockwise from the top left, as in matlab/extract_pixels.m.
    The outermost pixels have no full neighbourhood and stay 0.
    """
    image = np.asarray(image, dtype=float)
    rows, cols = image.shape
    centre = image[1:-1, 1:-1]
    code = np.zeros((rows, cols), dtype=np.uint8)
    neighbours = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]
    for k, (dr, dc) in enumerate(neighbours):
        shifted = image[1 + dr:rows - 1 + dr, 1 + dc:cols - 1 + dc]
        code[1:-1, 1:-1] += (shifted >= centre).astype(np.uint8) << (7 - k)
    return code


def pixel_features(s2, s1):
    """Name -> image, for one Sentinel-2 image (12 bands) and one Sentinel-1 image (VV, VH in dB)."""
    s2 = remove_offset(s2)
    b = dict(zip(S2_BANDS, s2))
    vv, vh = s1
    features = {f"S2_{name}": band for name, band in b.items()}
    features["NDVI"] = ratio(b["B08"], b["B04"])                        # green plants
    features["NDMI"] = ratio(b["B08"], b["B11"])                        # moisture
    features["BSI"] = ratio(b["B11"] + b["B04"], b["B08"] + b["B02"])   # bare soil
    features["S1_VV"] = vv
    features["S1_VH"] = vh
    features["S1_VV_minus_VH"] = vv - vh                                # a ratio, because dB are logarithms
    features["S1_VV_LBP"] = local_binary_pattern(vv)
    features["S1_VH_LBP"] = local_binary_pattern(vh)
    return features
