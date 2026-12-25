"""Download Sentinel-2 images of the study area from Google Earth Engine.

Only needed for dates that DACIA5 does not have. You need your own Earth Engine project:

    pip install earthengine-api requests
    python scripts/download_sentinel2.py --project YOUR-PROJECT --out images 2023-05-23 2023-06-02
"""

import argparse
from datetime import date
from pathlib import Path

BANDS = ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8", "B8A", "B9", "B11", "B12"]
AREA = [[25.498366, 45.731883], [25.556184, 45.732628], [25.558036, 45.660644], [25.500292, 45.659901]]


def clearest_image(ee, day, area, max_cloud=80):
    """The least cloudy Sentinel-2 image of that day, or None if there is none."""
    start = ee.Date(day)
    images = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")     # the +1000 offset is already removed
              .filterDate(start, start.advance(1, "day"))
              .filterBounds(area)
              .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_cloud)))
    # first() returns an object even when nothing was found, so count instead.
    if images.size().getInfo() == 0:
        return None
    return images.sort("CLOUDY_PIXEL_PERCENTAGE").first()


def download(ee, image, area, path):
    import requests

    url = image.select(BANDS).resample("bilinear").getDownloadURL({
        "region": area, "scale": 10, "crs": "EPSG:32635", "format": "GEO_TIFF"})
    with requests.get(url, stream=True, timeout=300) as answer:
        answer.raise_for_status()
        with open(path, "wb") as file:
            for part in answer.iter_content(chunk_size=1 << 20):
                file.write(part)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("days", nargs="+", type=date.fromisoformat, help="days as YYYY-MM-DD")
    parser.add_argument("--project", required=True, help="your Earth Engine project")
    parser.add_argument("--out", type=Path, default=Path("images"))
    args = parser.parse_args()

    import ee

    ee.Initialize(project=args.project)     # run `earthengine authenticate` once before
    area = ee.Geometry.Polygon(AREA)
    args.out.mkdir(parents=True, exist_ok=True)
    for day in args.days:
        image = clearest_image(ee, day.isoformat(), area)
        if image is None:
            print(f"{day}: no image")
            continue
        download(ee, image, area, args.out / f"sentinel2_{day}.tif")
        print(f"{day}: saved")


if __name__ == "__main__":
    main()
