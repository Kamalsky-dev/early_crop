"""One picture: how sure the model is about every field, in each test."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

INK, MUTED, POTATO, OTHER = "#0b0b0b", "#52514e", "#2a78d6", "#b9b8b2"


def draw(scores, fields, path):
    real = scores[scores["labels"] == "real"].set_index("test")
    rng = np.random.default_rng(0)
    figure, axis = plt.subplots(figsize=(8, 1.15 * len(real) + 1.5), dpi=160)
    for row, test in enumerate(real.index):
        here = fields[fields["test"] == test]
        for is_potato, colour, size, layer in ((False, OTHER, 22, 2), (True, POTATO, 60, 3)):
            chance = here.loc[here["potato"] == is_potato, "chance"]
            axis.scatter(chance, row + rng.uniform(-0.2, 0.2, len(chance)), s=size, color=colour,
                         edgecolor="white", linewidth=0.8, zorder=layer,
                         label=("Potato field" if is_potato else "Other field") if row == 0 else None)
        found, total = real.loc[test, ["potato_fields_found", "potato_fields"]]
        axis.text(1.04, row, f"{found} of {total}", va="center", color=INK, fontsize=11)
    axis.text(1.04, -0.62, "Potato fields\nfound", va="center", color=MUTED, fontsize=9)
    axis.axvline(0.5, color=MUTED, linewidth=1, linestyle=(0, (4, 3)), zorder=1)
    axis.set(xlim=(-0.02, 1.02), ylim=(len(real) - 0.5, -0.5), xlabel="Average chance of potato given to each field")
    axis.set_yticks(range(len(real)), [f"Tested on\n{test}" for test in real.index], color=INK, fontsize=10)
    axis.xaxis.label.set_color(MUTED)
    axis.tick_params(length=0, colors=MUTED)
    axis.tick_params(axis="y", labelcolor=INK)
    axis.spines[:].set_visible(False)
    axis.grid(axis="x", color="#e8e7e2", linewidth=0.8, zorder=0)
    axis.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncols=2, frameon=False, fontsize=9, labelcolor=INK)
    figure.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(figure)
