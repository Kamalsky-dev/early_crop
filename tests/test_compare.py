"""The splits must do what they promise, shown on made-up fields."""

import numpy as np
import pandas as pd
import pytest

from early_crop import compare as c
from early_crop.__main__ import main


@pytest.fixture(autouse=True)
def small_forest(monkeypatch):
    monkeypatch.setattr(c, "forest", lambda: c.RandomForestClassifier(20, class_weight="balanced", random_state=0))


def made_up(signal, fields=30, pixels=30, seed=0):
    """Every field has its own look. Potato fields differ from others only by `signal`."""
    rng = np.random.default_rng(seed)
    tables = []
    for f in range(fields):
        potato = f % 3 == 0
        look = rng.normal(size=4) + signal * potato
        table = pd.DataFrame(look + rng.normal(scale=0.1, size=(pixels, 4)), columns=list("abcd"))
        tables.append(table.assign(field=f"f{f}", year=2020 + f % 5, crop=int(potato), potato=potato))
    return pd.concat(tables, ignore_index=True)


def test_every_pixel_is_tested_once_in_every_way():
    table = made_up(0)
    for way in (c.RANDOM, c.FIELDS, c.YEAR):
        tested = np.concatenate([test for _, test in c.splits(table, way)])
        assert sorted(tested) == list(range(len(table)))


def test_whole_fields_and_years_never_sit_on_both_sides():
    table = made_up(0)
    for way, column in ((c.FIELDS, "field"), (c.YEAR, "year")):
        for train, test in c.splits(table, way):
            assert not set(table[column].iloc[train]) & set(table[column].iloc[test])


def test_random_pixels_share_fields_between_both_sides():
    table = made_up(0)
    train, test = next(iter(c.splits(table, c.RANDOM)))
    assert set(table["field"].iloc[test]) <= set(table["field"].iloc[train])


def test_random_pixels_look_perfect_even_when_there_is_nothing_to_learn():
    table = made_up(signal=0)
    assert c.score(table, c.predict(table, c.RANDOM))["pixel_auc"] > 0.95
    assert c.score(table, c.predict(table, c.FIELDS))["pixel_auc"] < 0.7


def test_whole_fields_find_a_real_signal():
    table = made_up(signal=5)
    result = c.score(table, c.predict(table, c.FIELDS))
    assert result["field_auc"] == 1
    assert result["potato_fields_found"] == result["potato_fields"] == 10
    assert result["other_fields_called_potato"] == 0


def test_fake_labels_move_whole_fields_and_keep_the_count():
    table = made_up(0)
    fake = c.fake_labels(table, 1)
    per_field = fake.groupby("field")["potato"]
    assert (per_field.nunique() == 1).all()
    assert per_field.first().sum() == table.groupby("field")["potato"].first().sum()
    assert not fake["potato"].equals(table["potato"])


def test_summer_crop_check_ignores_the_easy_crops():
    fields = pd.DataFrame({"potato": [True, False, False], "crop": [5, 3, 1], "chance": [0.3, 0.4, 0.0]})
    assert c.auc_among_summer_crops(fields) == 0
    assert np.isnan(c.auc_among_summer_crops(fields.drop(columns="crop")))


def test_range_contains_the_field_auc():
    fields = pd.DataFrame({"potato": [True] * 10 + [False] * 40, "chance": np.random.default_rng(0).random(50)})
    low, high = c.field_auc_range(fields)
    assert 0 <= low < c.roc_auc_score(fields["potato"], fields["chance"]) < high <= 1


def test_command_line_keeps_the_two_lists_apart(tmp_path):
    """The old script took both lists without names, and nearly every file became 'potato'."""
    names = {True: [], False: []}
    for name, table in made_up(signal=5, fields=12).groupby("field"):
        table[list("abcd")].to_csv(tmp_path / f"{name}.csv", index=False)
        names[bool(table["potato"].iloc[0])].append(name)
    out = tmp_path / "out"
    main(["--out", str(out), "tables", str(tmp_path), "--potato", *names[True], "--other", *names[False]])
    fields = pd.read_csv(out / "fields.csv")
    assert set(fields.loc[fields["potato"], "field"]) == set(names[True])
    assert (out / "comparison.png").stat().st_size > 10_000
