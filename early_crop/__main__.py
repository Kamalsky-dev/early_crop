"""Command line: python -m early_crop dacia5 ARCHIVE.zip  |  python -m early_crop tables FOLDER ..."""

import argparse
from pathlib import Path

from early_crop.compare import compare
from early_crop.data import read_dacia5, read_tables
from early_crop.plot import draw


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m early_crop", description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("results"), help="folder for the results")
    source = parser.add_subparsers(dest="source", required=True)
    public = source.add_parser("dacia5", help="the public DACIA5 archive from Zenodo")
    public.add_argument("archive", type=Path)
    own = source.add_parser("tables", help="your own pixel tables, one file per field")
    own.add_argument("folder", type=Path)
    own.add_argument("--potato", nargs="+", required=True, help="file names without ending")
    own.add_argument("--other", nargs="+", required=True, help="file names without ending")
    args = parser.parse_args(argv)

    if args.source == "dacia5":
        table = read_dacia5(args.archive)
    else:
        table = read_tables(args.folder, args.potato, args.other)
    scores, fields = compare(table)

    args.out.mkdir(parents=True, exist_ok=True)
    scores.round(4).to_csv(args.out / "scores.csv", index=False, lineterminator="\n")
    fields.round(4).to_csv(args.out / "fields.csv", index=False, lineterminator="\n")
    draw(scores, fields, args.out / "comparison.png")
    print(scores.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
