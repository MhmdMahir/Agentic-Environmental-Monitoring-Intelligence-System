"""Download the UCI Occupancy Detection dataset into data/vds/occupancy.csv.

Run from backend/:  python -m vds.fetch_occupancy
"""
import io
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

URL = "https://archive.ics.uci.edu/static/public/357/occupancy+detection.zip"
OUT = Path(__file__).resolve().parents[2] / "data" / "vds" / "occupancy.csv"
FILES = ["datatraining.txt", "datatest.txt", "datatest2.txt"]


def main() -> None:
    with urllib.request.urlopen(URL) as r:
        zf = zipfile.ZipFile(io.BytesIO(r.read()))
    df = pd.concat([pd.read_csv(zf.open(f), index_col=0) for f in FILES])
    df = df.sort_values("date").drop_duplicates("date")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"wrote {len(df)} rows to {OUT}")


if __name__ == "__main__":
    main()
