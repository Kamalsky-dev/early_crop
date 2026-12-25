"""Read pixel tables: from the public DACIA5 archive, or from your own files."""

import io
import re
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import ndimage
from scipy.io import loadmat

from early_crop.features import pixel_features

YEARS = range(2020, 2025)
POTATO_LABELS = {5, 6, 7, 8}    # late potatoes, other potato crop, two kinds of seed potatoes
SUMMER_CROPS = {3, 9, 13, 14, 17}  # corn, sugar beet, corn silage, soybean, sunflower: also bare in May
PIXELS_PER_FIELD = 200          # so that a few large fields do not decide the result


def image_date(name):
    found = re.search(r"_(\d{4})(\d{2})(\d{2})\.tif$", name)
    return date(*map(int, found.groups())) if found else None


def choose_images(names, year):
    """The last Sentinel-2 image in May, and the Sentinel-1 image closest to it."""
    optical = [n for n in names if "Images_Sentinel2_12bands" in n and image_date(n)]
    radar = [n for n in names if "Images_Sentinel1_2bands" in n and image_date(n)]
    may = [n for n in optical if (image_date(n).year, image_date(n).month) == (year, 5)]
    if not may:
        raise ValueError(f"No Sentinel-2 image in May {year}")
    s2 = max(may, key=image_date)
    s1 = min(radar, key=lambda n: (abs((image_date(n) - image_date(s2)).days), image_date(n)))
    return s2, s1


def label_fields(crop_map):
    """Number the fields: a field is a connected patch of one crop. 0 means no field."""
    fields = np.zeros(crop_map.shape, dtype=int)
    count = 0
    for crop in np.unique(crop_map[crop_map > 0]):
        patches, n = ndimage.label(crop_map == crop)
        fields[patches > 0] = patches[patches > 0] + count
        count += n
    return fields


def read_dacia5(archive, years=YEARS, seed=42):
    """One row per pixel: the features, the field, the year, the crop label and potato yes/no."""
    import rasterio.io

    def image(name):
        with rasterio.io.MemoryFile(z.read(name)) as memory, memory.open() as source:
            return source.read()

    tables = []
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        for year in years:
            mask = next(n for n in names if n.endswith(f"Labels_mask_{year}.mat"))
            crop_map = loadmat(io.BytesIO(z.read(mask)))["mask"]
            fields = label_fields(crop_map)
            s2, s1 = choose_images(names, year)
            features = pixel_features(image(s2), image(s1))
            inside = fields > 0
            table = pd.DataFrame({name: values[inside] for name, values in features.items()})
            table["field"] = [f"{year}-{f:02d}" for f in fields[inside]]
            table["year"] = year
            table["crop"] = crop_map[inside].astype(int)
            table["s2_date"], table["s1_date"] = str(image_date(s2)), str(image_date(s1))
            tables.append(table)
    table = pd.concat(tables, ignore_index=True)
    table["potato"] = table["crop"].isin(POTATO_LABELS)
    return thin(table, seed)


def thin(table, seed=42, limit=PIXELS_PER_FIELD):
    """Keep at most `limit` pixels of each field, drawn at random."""
    order = np.random.default_rng(seed).permutation(len(table))
    rank = table.iloc[order].groupby("field").cumcount()
    return table.loc[np.sort(rank.index[rank < limit])].reset_index(drop=True)


def read_tables(folder, potato, other, seed=42):
    """Your own pixel tables: one .parquet or .csv per field, with the same columns in each."""
    tables = []
    for name, is_potato in [(n, True) for n in potato] + [(n, False) for n in other]:
        path = next((p for end in (".parquet", ".csv") if (p := Path(folder) / f"{name}{end}").exists()), None)
        if path is None:
            raise FileNotFoundError(f"No {name}.parquet or {name}.csv in {folder}")
        table = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
        tables.append(table.assign(field=name, potato=is_potato))
    return thin(pd.concat(tables, ignore_index=True), seed)


def feature_columns(table):
    """Everything the model may use. Positions and labels are left out on purpose."""
    never = {"field", "year", "crop", "s2_date", "s1_date", "potato",
             "latitude", "longitude", "lat", "lon", "x", "y",
             "local", "proj_local", "ellipsoid"}    # radar viewing angles: they give away the position
    return [c for c in table.columns if c.lower() not in never]
