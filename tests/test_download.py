import importlib.util
from pathlib import Path
from unittest.mock import MagicMock

spec = importlib.util.spec_from_file_location(
    "download_sentinel2", Path(__file__).parents[1] / "scripts" / "download_sentinel2.py")
download = importlib.util.module_from_spec(spec)
spec.loader.exec_module(download)


def fake_earth_engine(found):
    ee = MagicMock()
    images = ee.ImageCollection.return_value.filterDate.return_value.filterBounds.return_value.filter.return_value
    images.size.return_value.getInfo.return_value = found
    return ee, images


def test_a_day_without_images_gives_none():
    ee, _ = fake_earth_engine(found=0)
    assert download.clearest_image(ee, "2023-05-23", None) is None


def test_the_least_cloudy_image_is_taken():
    ee, images = fake_earth_engine(found=2)
    assert download.clearest_image(ee, "2023-05-23", None) is images.sort.return_value.first.return_value
    images.sort.assert_called_once_with("CLOUDY_PIXEL_PERCENTAGE")
