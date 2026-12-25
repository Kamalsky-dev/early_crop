import numpy as np

from early_crop.features import S2_BANDS, local_binary_pattern, pixel_features, ratio, remove_offset


def test_offset_is_removed_only_where_it_exists():
    old = np.full((12, 5, 5), 400.0)
    new = old + 1000
    assert np.array_equal(remove_offset(old), old)
    assert np.array_equal(remove_offset(new), old)


def test_ratio_handles_empty_pixels():
    assert ratio(np.array([3.0, 0.0]), np.array([1.0, 0.0])).tolist() == [0.5, 0.0]


def test_texture_code_reads_neighbours_clockwise_from_top_left():
    bright_top_left = np.array([[9, 0, 0], [0, 5, 0], [0, 0, 0]])
    bright_left = np.array([[0, 0, 0], [9, 5, 0], [0, 0, 0]])
    assert local_binary_pattern(bright_top_left)[1, 1] == 128
    assert local_binary_pattern(bright_left)[1, 1] == 1
    assert local_binary_pattern(np.ones((3, 3)))[1, 1] == 255
    assert local_binary_pattern(np.ones((3, 3)))[0, 0] == 0


def test_indices_use_the_right_bands():
    s2 = np.full((12, 3, 3), 100.0)
    s2[S2_BANDS.index("B08")] = 300
    features = pixel_features(s2, np.array([np.full((3, 3), -12.0), np.full((3, 3), -20.0)]))
    assert features["NDVI"][1, 1] == 0.5
    assert features["NDMI"][1, 1] == 0.5
    assert features["BSI"][1, 1] == (200 - 400) / 600
    assert features["S1_VV_minus_VH"][1, 1] == 8
