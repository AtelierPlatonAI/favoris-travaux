"""Buyer SIREN from the buyer name and department, for the notices that carry no buyer SIRET (eForms).

The table `buyers.parquet` counts, for each (normalised buyer name, department), how many past notices with a SIRET
gave each SIREN. A name is resolved only when one SIREN accounts for at least 90 % of its occurrences.

Run: python -m pipeline.buyers --build <out.parquet> <notices.jsonl> [<notices.jsonl> ...]
"""
import argparse
import re
import unicodedata
from pathlib import Path
from typing import Iterable

import pandas as pd

from pipeline import boamp

MIN_SHARE = 0.9
COLUMNS = ["name", "dept", "siren", "n"]


def norm_name(name) -> str:
    """Upper case, no accents, punctuation removed, spaces collapsed."""
    s = unicodedata.normalize("NFKD", str(name or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).upper()
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", s).split())


def empty_table() -> pd.DataFrame:
    return pd.DataFrame({"name": pd.Series(dtype="object"), "dept": pd.Series(dtype="object"),
                         "siren": pd.Series(dtype="object"), "n": pd.Series(dtype="int64")})


def load_table(path: Path) -> pd.DataFrame:
    """The saved table, or an empty one when the file does not exist."""
    path = Path(path)
    if not path.exists():
        return empty_table()
    return pd.read_parquet(path)[COLUMNS]


def save_table(table: pd.DataFrame, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    table[COLUMNS].to_parquet(tmp, index=False)
    tmp.replace(path)


def _pairs(notices: pd.DataFrame) -> pd.DataFrame:
    """One row per notice with a SIREN and a known department: (name, dept, siren)."""
    one = notices.drop_duplicates("idweb")
    one = one[(one["buyer_siren"].str.len() == 9) & (one["dept"] != "NA")]
    return pd.DataFrame({"name": one["buyer_name"].map(norm_name), "dept": one["dept"], "siren": one["buyer_siren"]})


def build_table(jsonl_paths: Iterable[Path]) -> pd.DataFrame:
    """Count (name, dept, siren) over the notices of the given BOAMP JSONL files (one count per notice)."""
    seen, parts = set(), []
    for path in jsonl_paths:
        notices = boamp.parse_notices(Path(path))
        notices = notices[~notices["idweb"].isin(seen)]  # the files overlap: count each notice once
        seen.update(notices["idweb"].unique())
        parts.append(_pairs(notices))
        print(f"{path}: {notices['idweb'].nunique()} notices, {len(parts[-1])} with a SIREN and a department")
    pairs = pd.concat(parts, ignore_index=True) if parts else empty_table()[["name", "dept", "siren"]]
    pairs = pairs[pairs["name"] != ""]
    table = pairs.groupby(["name", "dept", "siren"]).size().rename("n").reset_index()
    return table[COLUMNS]


def update_table(table: pd.DataFrame, notices: pd.DataFrame) -> pd.DataFrame:
    """Add the (name, dept, siren) triples seen in `notices` that the table does not hold yet, with a count of 1.

    A triple already in the table is left alone: the same open notice is seen on many nights and must not
    weigh more each time.
    """
    pairs = _pairs(notices)
    pairs = pairs[pairs["name"] != ""].drop_duplicates()
    new = pairs.merge(table[["name", "dept", "siren"]], on=["name", "dept", "siren"], how="left", indicator=True)
    new = new[new["_merge"] == "left_only"].drop(columns="_merge")
    if new.empty:
        return table
    return pd.concat([table, new.assign(n=1)], ignore_index=True)[COLUMNS]


def resolve_table(table: pd.DataFrame) -> pd.DataFrame:
    """(name, dept) -> siren, only for the pairs where one SIREN holds at least 90 % of the occurrences."""
    if table.empty:
        return pd.DataFrame({"name": [], "dept": [], "siren": []})
    total = table.groupby(["name", "dept"])["n"].transform("sum")
    best = table[table["n"] >= table.groupby(["name", "dept"])["n"].transform("max")]
    best = best.assign(share=best["n"] / total[best.index])
    best = best[best["share"] >= MIN_SHARE].drop_duplicates(["name", "dept"])  # share >= 0.9: no tie can remain
    return best[["name", "dept", "siren"]].reset_index(drop=True)


def resolve(table: pd.DataFrame, names: pd.Series, depts: pd.Series) -> pd.Series:
    """SIREN for each (buyer name, department); "" when the name is unknown or ambiguous. Keeps the index of `names`."""
    keys = pd.DataFrame({"name": names.map(norm_name), "dept": depts.astype(str)}, index=names.index)
    merged = keys.reset_index(drop=True).merge(resolve_table(table), on=["name", "dept"], how="left")
    return pd.Series(merged["siren"].fillna("").values, index=names.index, dtype="object")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--build", type=Path, required=True, metavar="OUT.parquet", help="where to write the table")
    ap.add_argument("jsonl", type=Path, nargs="+", help="BOAMP notices (same format as the daily export)")
    args = ap.parse_args()
    table = build_table(args.jsonl)
    save_table(table, args.build)
    kept = resolve_table(table)
    print(f"table: {len(table)} rows, {table[['name', 'dept']].drop_duplicates().shape[0]} (name, dept) pairs, "
          f"{len(kept)} resolved to one SIREN (>= {MIN_SHARE:.0%})")


if __name__ == "__main__":
    main()
