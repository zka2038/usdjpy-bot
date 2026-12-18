"""Build data/calendars/us_releases.csv (spec 008): BLS Employment Situation (NFP) and CPI release
dates 2007-2024, 08:30 ET.

    python scripts/build_us_releases.py empsit.htm cpi.htm

Inputs are the BLS archive index pages, saved from a browser (bls.gov answers scripted clients
with 403):
  https://www.bls.gov/bls/news-release/empsit.htm
  https://www.bls.gov/bls/news-release/cpi.htm
Each archived release is linked as .../empsit_MMDDYYYY.(htm|txt|pdf) or .../cpi_MMDDYYYY.*, and
the MMDDYYYY is the release date (checked against the release text; docs/DATA.md). Every release
in 2007-2024 carries an "embargoed until 8:30 a.m." line, so time_et is 08:30 for all rows.
"""
from __future__ import annotations

import pathlib
import re
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "calendars" / "us_releases.csv"
NAMES = {"empsit": "NFP", "cpi": "CPI"}


def dates_from_index(html: str, key: str) -> list[str]:
    pat = re.compile(rf"/{key}_(\d{{2}})(\d{{2}})(\d{{4}})\.(?:htm|txt|pdf)")
    ds = {f"{y}-{m}-{d}" for m, d, y in pat.findall(html)}
    return sorted(x for x in ds if "2007-01-01" <= x < "2025-01-01")


def build(paths: dict[str, str]) -> pd.DataFrame:
    rows = []
    for key, path in paths.items():
        for d in dates_from_index(pathlib.Path(path).read_text(errors="ignore"), key):
            rows.append({"date": d, "release": NAMES[key], "time_et": "08:30", "bls_file": f"{key}_{d[5:7]}{d[8:]}{d[:4]}"})
    return pd.DataFrame(rows).sort_values(["date", "release"]).reset_index(drop=True)


if __name__ == "__main__":
    df = build({"empsit": sys.argv[1], "cpi": sys.argv[2]})
    df.to_csv(OUT, index=False)
    print(df.groupby("release").size().to_dict(), "->", OUT)
