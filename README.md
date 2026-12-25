# Finding potato fields from space in May

Potatoes are planted in ridges. Can satellites use that to tell potato fields from others in May, when the potato plants are still small?
This project tests it with one Sentinel-2 (optical) and one Sentinel-1 (radar) image per year, for a farming area near Brașov, Romania, from 2020 to 2024.

**Short answer: not reliably with one image pair. And the usual way of testing hides it.**

![How sure the model is about each field, in three tests](results/comparison.png)

Same pixels, same model (a random forest). Only the test changes:

| Tested on | Pixel F1 | Potato fields found | Field AUC (95% range) |
|---|---|---|---|
| Random pixels | 0.88 | 14 of 14 | 1.00 (1.00 to 1.00) |
| Whole fields the model never saw | 0.15 | 1 of 14 | 0.79 (0.69 to 0.88) |
| A year the model never saw | 0.05 | 0 of 14 | 0.85 (0.76 to 0.93) |

- **Random pixels are too easy.** Pixels of one field look alike. If some are used for learning and others for testing, the model only has to recognise the field.
- **A check with made-up labels shows it.** I called 14 fields "potato" at random, three times. Tested on random pixels, the F1 was still 0.80 to 0.86. Tested on whole fields, the field AUC was 0.44 to 0.50, no better than guessing.
- **There is a real but weak signal.** On unseen fields, potato fields still rank above most others. But against other summer crops, which are also bare or small in May, the field AUC falls to 0.62 (whole fields) and 0.70 (new year). I looked at this after seeing the main results.

F1 is 1 when all potato pixels are found without false alarms. AUC is how often a potato field gets a higher chance than another field: 0.5 is guessing, 1 is perfect.

## Run it

You need Python 3.10 or newer and the public [DACIA5 archive](https://doi.org/10.5281/zenodo.14915950) (3.4 GB; it does not have to be unpacked).

```
pip install -r requirements.txt
python -m early_crop dacia5 "AI4AGRI DACIA5 dataset.zip"
python -m pytest
```

The comparison takes about two minutes and writes everything in `results/`. The tests need no data.

**Your own data:** save one table per field (`.parquet` or `.csv`, one row per pixel), then:

```
python -m early_crop --out my_results tables FOLDER --potato field1 field2 --other field3 field4
```

## How it works

1. For each year, take the last Sentinel-2 image in May and the Sentinel-1 image closest to it. All pairs are at most two days apart.
2. Remove the +1000 that Copernicus adds to newer Sentinel-2 files. Without this, 2020 cannot be compared with the other years.
3. Give each pixel 20 numbers: 12 optical bands, three indices (plants, moisture, bare soil), radar VV, VH and their difference, and a simple texture code for each radar band.
4. Keep at most 200 pixels per field, so that a few large fields do not decide the result.
5. Train and test in the three ways above. A field counts as found if its average chance of potato is above 0.5.

| Folder | What is in it |
|---|---|
| `early_crop/` | The program: reading data, features, tests, chart |
| `results/` | Scores, the chance given to each field, the chart |
| `tests/` | Automatic checks, for example that no field is on both sides |
| `scripts/` | Download more Sentinel-2 dates from Google Earth Engine |
| `matlab/`, `snap/` | Cut fields out of your own images, and prepare TerraSAR-X radar images |

## Limits

- Only 14 potato fields in five years, all in one area. The ranges are wide.
- One image pair per year. A series of images over the season would show much more.
- Sentinel pixels are at best 10 m wide, far wider than a ridge. TerraSAR-X is sharper, but its images are not public, so they are not part of these results.
- The MATLAB, SNAP and Earth Engine files were tidied but not run again.

## Sources and thanks

- Data: DACIA5, [doi.org/10.5281/zenodo.14915950](https://doi.org/10.5281/zenodo.14915950), CC BY 4.0, described in Băicoianu et al. (2025), *Big Earth Data*, [doi.org/10.1080/20964471.2025.2512685](https://doi.org/10.1080/20964471.2025.2512685). I am one of its authors. Field labels come from the National Institute of Research and Development for Potato and Sugar Beet, Brașov. The files in `results/` are derived from it. Contains modified Copernicus Sentinel data 2020 to 2024.
- The idea comes from K. Marandskiy and M. Ivanovici (2024), *Early Identification of Potato Fields using Data Fusion and Artificial Neural Network*, ISETC, [doi.org/10.1109/ISETC63109.2024.10797316](https://doi.org/10.1109/ISETC63109.2024.10797316). That paper tested on shuffled pixels from 2023; this project adds the stricter tests.
- Thanks to Matei Debu and Mihai Ivanovici, Transilvania University of Brașov, with whom I worked on this question.

Code: MIT licence. By Kamal Marandskiy.
