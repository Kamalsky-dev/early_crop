import numpy as np
import pandas as pd
import pytest

from early_crop.data import choose_images, feature_columns, label_fields, read_tables, thin

S2 = "D/Images_Sentinel2_12bands_GeoTIFF/Sentinel2_{0}/Sentinel2_L2A_{0}{1}.tif"
S1 = "D/Images_Sentinel1_2bands_GeoTIFF/Sentinel1_{0}/Sentinel1_GRD_{0}{1}.tif"


def test_last_may_image_and_closest_radar_image_are_chosen():
    names = [S2.format(2022, d) for d in ("0513", "0520", "0602")] + [S1.format(2022, d) for d in ("0516", "0521", "0602")]
    names += [S2.format(2023, "0523"), S1.format(2023, "0523")]
    assert choose_images(names, 2022) == (S2.format(2022, "0520"), S1.format(2022, "0521"))
    with pytest.raises(ValueError):
        choose_images(names, 2021)


def test_fields_are_connected_patches_of_one_crop():
    crop_map = np.array([[1, 1, 0, 1], [2, 2, 0, 1], [0, 0, 0, 0], [1, 0, 0, 0]])
    fields = label_fields(crop_map)
    assert len(np.unique(fields[fields > 0])) == 4
    assert fields[0, 0] == fields[0, 1] != fields[1, 0]
    assert (fields[crop_map == 0] == 0).all()


def test_thinning_limits_large_fields_and_keeps_small_ones():
    table = pd.DataFrame({"field": ["a"] * 50 + ["b"] * 3, "v": range(53)})
    kept = thin(table, limit=10)
    assert kept["field"].value_counts().to_dict() == {"a": 10, "b": 3}
    assert not kept["v"].duplicated().any()
    pd.testing.assert_frame_equal(kept, thin(table, limit=10))


def test_positions_and_labels_are_never_features():
    columns = ["Latitude", "Longitude", "X", "Y", "field", "year", "crop", "potato", "s2_date", "s1_date",
               "Local", "Proj_Local", "Ellipsoid", "NDVI"]
    assert feature_columns(pd.DataFrame(columns=columns)) == ["NDVI"]


def test_own_tables_are_read_with_their_labels(tmp_path):
    for name in ("p1", "c1"):
        pd.DataFrame({"NDVI": [0.1, 0.2]}).to_csv(tmp_path / f"{name}.csv", index=False)
    table = read_tables(tmp_path, ["p1"], ["c1"])
    assert table.groupby("field")["potato"].first().to_dict() == {"c1": False, "p1": True}
    with pytest.raises(FileNotFoundError):
        read_tables(tmp_path, ["missing"], ["c1"])
