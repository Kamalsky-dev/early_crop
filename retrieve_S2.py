import ee
import os
import re
import requests
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# INITIALISATION
# ---------------------------------------------------------------------------
def initialize_gee(project_id='ee-marandskiykamal'):
    """
    Initialise Google Earth Engine. Falls back to interactive auth once, if
    the stored credentials are missing or expired.
    """
    try:
        ee.Initialize()
        print("GEE initialised.")
    except ee.ee_exception.EEException:
        print("GEE not authenticated – starting interactive flow…")
        ee.Authenticate()
        ee.Initialize(project=project_id)
        print("Authenticated and initialised.")

# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------
ROI_WKT = (
    "POLYGON ((25.498366 45.731883, 25.556184 45.732628, "
    "25.558036 45.660644, 25.500292 45.659901, 25.498366 45.731883))"
)


BAND_LIST = [
    "B1",  "B2",  "B3",  "B4",
    "B5",  "B6",  "B7",  "B8",
    "B8A", "B9",  "B11", "B12"
]

# Regex to capture dates in 'sentinel2_YYYY-MM-DD.tif'
FNAME_REGEX = re.compile(r"sentinel2_(\d{4}-\d{2}-\d{2})\.tif$", re.IGNORECASE)

def get_dates_from_subfolders(base_folder):
    """
    Walk every first-level sub-directory inside `base_folder` and yield tuples
    (date_string, year_string).  Duplicates are removed.
    """
    seen = set()
    for year in sorted(os.listdir(base_folder)):
        year_path = os.path.join(base_folder, year)
        if not os.path.isdir(year_path) or not year.isdigit():
            continue
        for fname in os.listdir(year_path):
            m = FNAME_REGEX.match(fname)
            if m:
                ds = m.group(1)    # 'YYYY-MM-DD'
                if ds not in seen:
                    seen.add(ds)
                    yield ds, year

def pick_s2_image(date_iso, roi):
    """
    Given 'YYYY-MM-DD', return the clearest Sentinel-2 SR image over the ROI
    on that day (or None if nothing available).
    """
    start = ee.Date(date_iso)
    end   = start.advance(1, "day")

    col = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
           .filterDate(start, end)
           .filterBounds(roi)
           .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 80))
           .sort("CLOUDY_PIXEL_PERCENTAGE"))

    img = col.first()
    return img if img else None

def download_image(image, out_path, roi, scale=10, crs="EPSG:32635"):
    """
    Trigger a direct download from GEE and stream the bytes to disk.
    """
    bands = image.select(BAND_LIST)          # keep native order
    bands = (bands
             .resample("bilinear")
             .reproject(crs=crs, scale=scale))

    download_id = ee.data.getDownloadId({
        "image": bands,
        "region": roi,
        "scale": scale,
        "crs": crs,
        "format": "GEO_TIFF",
        "filePerBand": False,                # single multiband GeoTIFF
    })
    url = ee.data.makeDownloadUrl(download_id)

    with requests.get(url, stream=True) as r:
        r.raise_for_status()
        with open(out_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):  # 1 MiB
                if chunk:
                    f.write(chunk)

# ---------------------------------------------------------------------------
# DRIVER
# ---------------------------------------------------------------------------
def main():
    initialize_gee()
    ROI = ee.Geometry.Polygon(
    [[25.498366, 45.731883],
     [25.556184, 45.732628],
     [25.558036, 45.660644],
     [25.500292, 45.659901],
     [25.498366, 45.731883]]
)
    src_root  = r"E:\early_crop\Sentinel-2"
    dst_root  = r"E:\early_crop\Sentinel-2_new"

    for date_str, year in get_dates_from_subfolders(src_root):
        try:
            img = pick_s2_image(date_str, ROI)
            if img is None:
                print(f"{date_str}: No Sentinel-2 L2A acquisition over ROI.")
                continue

            out_dir = os.path.join(dst_root, year)
            os.makedirs(out_dir, exist_ok=True)

            out_name = f"sentinel2_{date_str}.tif"
            out_path = os.path.join(out_dir, out_name)

            print(f"{date_str}: downloading → {out_name}")
            download_image(img, out_path, ROI)
            print(f"{date_str}: ✔ done")
        except Exception as exc:
            print(f"{date_str}: ⚠ {exc}")

if __name__ == "__main__":
    main()
