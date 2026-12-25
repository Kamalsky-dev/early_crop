"""Test the same model on the same pixels in three ways, from easy to honest."""

import os

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, balanced_accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import LeaveOneGroupOut, StratifiedGroupKFold, StratifiedKFold

from early_crop.data import SUMMER_CROPS, feature_columns

SEED = 42
RANDOM, FIELDS, YEAR = "random pixels", "whole fields", "a new year"


def forest():
    """200 trees; both classes count equally, although potato is rare."""
    return RandomForestClassifier(200, class_weight="balanced", random_state=SEED,
                                  n_jobs=max(1, (os.cpu_count() or 2) // 2))


def splits(table, way, folds=5):
    """Pairs of (training rows, test rows)."""
    y = table["potato"].to_numpy()
    if way == RANDOM:       # pixels of one field land on both sides
        return StratifiedKFold(folds, shuffle=True, random_state=SEED).split(y, y)
    if way == FIELDS:       # a field is either learned from or tested on, never both
        smallest = table.groupby("potato")["field"].nunique().min()
        cut = StratifiedGroupKFold(min(folds, smallest), shuffle=True, random_state=SEED)
        return cut.split(y, y, table["field"])
    if way == YEAR:         # learn from the other years, test on this one
        return LeaveOneGroupOut().split(y, y, table["year"])
    raise ValueError(way)


def predict(table, way):
    """The chance of potato for every pixel, always from a model that did not see that pixel."""
    x, y = table[feature_columns(table)], table["potato"].to_numpy()
    chance = np.full(len(table), np.nan)
    for train, test in splits(table, way):
        chance[test] = forest().fit(x.iloc[train], y[train]).predict_proba(x.iloc[test])[:, 1]
    return chance


def by_field(table, chance):
    """One row per field: its average chance of potato."""
    keep = [c for c in ("year", "crop") if c in table]
    return (table.assign(chance=chance).groupby("field")
            .agg(**{c: (c, "first") for c in keep}, potato=("potato", "first"),
                 pixels=("potato", "size"), chance=("chance", "mean")))


def field_auc_range(fields, draws=2000):
    """95% range of the field AUC, from drawing the fields again and again."""
    rng = np.random.default_rng(SEED)
    yes, no = (fields.loc[fields["potato"] == v, "chance"].to_numpy() for v in (True, False))
    # AUC = how often a potato field gets a higher chance than another field (a tie counts half).
    wins = (yes[:, None] > no) + 0.5 * (yes[:, None] == no)
    values = [wins[rng.integers(len(yes), size=len(yes))][:, rng.integers(len(no), size=len(no))].mean()
              for _ in range(draws)]
    return np.percentile(values, [2.5, 97.5])


def score(table, chance):
    y, said = table["potato"].to_numpy(), chance > 0.5
    fields = by_field(table, chance)
    called = fields["chance"] > 0.5
    low, high = field_auc_range(fields)
    return {
        "pixel_f1": f1_score(y, said),
        "pixel_auc": roc_auc_score(y, chance),
        "pixel_average_precision": average_precision_score(y, chance),
        "pixel_balanced_accuracy": balanced_accuracy_score(y, said),
        "field_auc": roc_auc_score(fields["potato"], fields["chance"]),
        "field_auc_low": low, "field_auc_high": high,
        "potato_fields": int(fields["potato"].sum()),
        "potato_fields_found": int((called & fields["potato"]).sum()),
        "other_fields": int((~fields["potato"]).sum()),
        "other_fields_called_potato": int((called & ~fields["potato"]).sum()),
    }


def auc_among_summer_crops(fields):
    """Field AUC against the crops that look most like potato in May. Empty without crop labels."""
    if "crop" not in fields:
        return np.nan
    alike = fields[fields["potato"] | fields["crop"].isin(SUMMER_CROPS)]
    return roc_auc_score(alike["potato"], alike["chance"]) if alike["potato"].nunique() == 2 else np.nan


def fake_labels(table, seed):
    """Call the same number of fields 'potato', but choose them at random."""
    real = table.groupby("field")["potato"].first()
    drawn = np.random.default_rng(seed).permutation(real.to_numpy())
    return table.assign(potato=table["field"].map(dict(zip(real.index, drawn))))


def compare(table, fake_draws=3):
    """Scores for every test, and the average chance of every field in each test."""
    ways = [RANDOM, FIELDS] + ([YEAR] if "year" in table and table["year"].nunique() > 1 else [])
    rows, fields = [], []
    for way in ways:
        chance = predict(table, way)
        chances = by_field(table, chance)
        rows.append({"labels": "real", "test": way, **score(table, chance),
                     "field_auc_summer_crops": auc_among_summer_crops(chances)})
        fields.append(chances.assign(test=way).reset_index())
    for seed in range(fake_draws):
        fake = fake_labels(table, seed)
        for way in (RANDOM, FIELDS):
            rows.append({"labels": f"made up, draw {seed + 1}", "test": way, **score(fake, predict(fake, way))})
    return pd.DataFrame(rows), pd.concat(fields, ignore_index=True)
