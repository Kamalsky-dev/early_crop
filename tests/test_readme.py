"""The numbers in the README must be the ones in results/scores.csv."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
SCORES = pd.read_csv(ROOT / "results" / "scores.csv")
REAL = SCORES[SCORES["labels"] == "real"].set_index("test")
FAKE = SCORES[SCORES["labels"] != "real"]


def test_table():
    names = {"random pixels": "Random pixels", "whole fields": "Whole fields the model never saw",
             "a new year": "A year the model never saw"}
    for test, name in names.items():
        r = REAL.loc[test]
        assert (f"| {name} | {r.pixel_f1:.2f} | {r.potato_fields_found:.0f} of {r.potato_fields:.0f} | "
                f"{r.field_auc:.2f} ({r.field_auc_low:.2f} to {r.field_auc_high:.2f}) |") in README


def test_made_up_labels():
    f1 = FAKE.loc[FAKE["test"] == "random pixels", "pixel_f1"]
    auc = FAKE.loc[FAKE["test"] == "whole fields", "field_auc"]
    assert f"the F1 was still {f1.min():.2f} to {f1.max():.2f}" in README
    assert f"the field AUC was {auc.min():.2f} to {auc.max():.2f}" in README


def test_summer_crops():
    auc = REAL["field_auc_summer_crops"]
    assert f"falls to {auc['whole fields']:.2f} (whole fields) and {auc['a new year']:.2f} (new year)" in README
