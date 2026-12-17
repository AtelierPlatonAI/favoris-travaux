"""Weekly incremental update of the awarded works contracts history.

Downloads the works contracts of the DECP 2022 dataset published recently, cleans them exactly like
research/prepare.py, appends the new rows and the new title embeddings to the files of DATA_DIR.

Run: python -m pipeline.history [--data-dir DIR]
"""
import argparse
import os
import re
import shutil
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.config import DATA_DIR, EMB_MAX_LEN, EMB_MODEL, EMB_PREFIX, EMB_REVISION, TEXT_MAX_CHARS

API = "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/decp-2022-marches-valides/exports/csv"
WORKS_FILTER = 'codecpv like "45*" or ccag="Travaux"'
SELECT = ("id,nature,objet,codecpv,procedure,titulaire_id_1,titulaire_typeidentifiant_1,titulaire_id_2,"
          "titulaire_id_3,acheteur_id,dureemois,datenotification,datepublicationdonnees,montant,formeprix,"
          "offresrecues,ccag,idaccordcadre,lieuexecution_code,lieuexecution_typecode,techniques,"
          "idmodification,source")
USER_AGENT = "favoris-travaux"
OVERLAP_DAYS = 30  # re-download this much before the last known publication date, dedupe removes the overlap
KEY = ["buyer", "id", "firm"]


# ---------------------------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------------------------

def download_csv(cutoff: pd.Timestamp, dest: Path, retries: int = 5) -> None:
    """Download the works contracts published on or after `cutoff` to `dest` (same filter as research/download.sh)."""
    where = f'({WORKS_FILTER}) and datepublicationdonnees >= "{cutoff:%Y-%m-%d}"'
    params = urllib.parse.urlencode({"where": where, "select": SELECT, "delimiter": ";"}, quote_via=urllib.parse.quote)
    req = urllib.request.Request(f"{API}?{params}", headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp, open(dest, "wb") as out:
                if resp.headers.get("Content-Encoding") == "gzip":
                    import gzip
                    with gzip.GzipFile(fileobj=resp) as gz:
                        shutil.copyfileobj(gz, out)
                else:
                    shutil.copyfileobj(resp, out)
            return
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
            if attempt == retries - 1:
                raise RuntimeError(f"download failed after {retries} attempts: {exc}") from exc
            wait = 5 * 2 ** attempt
            print(f"download error ({exc}), retrying in {wait}s")
            time.sleep(wait)


# ---------------------------------------------------------------------------------------------
# Cleaning (copied from research/prepare.py)
# ---------------------------------------------------------------------------------------------

def load(path: Path, src: str) -> pd.DataFrame:
    df = pd.read_csv(path, sep=";", dtype=str, encoding="utf-8-sig", on_bad_lines="skip")
    df["src"] = src
    # "CDL" and "MQ NC" are placeholders for missing values in the new format
    df = df.replace({"CDL": np.nan, "MQ NC": np.nan, "": np.nan})
    return df


def digits(s: pd.Series) -> pd.Series:
    # Keep digits only; numeric exports may come as "12345678900012.0"
    s = s.fillna("").str.replace(r"\.0$", "", regex=True).str.replace(r"\D", "", regex=True)
    return s


def siren_from_siret(s: pd.Series) -> pd.Series:
    d = digits(s)
    # A SIRET read as a number loses its leading zeros
    d = d.where(~d.str.len().between(10, 13), d.str.zfill(14))
    return d.where(d.str.len() == 14).str[:9]


def dept_from_place(code: pd.Series, kind: pd.Series) -> pd.Series:
    c = code.fillna("").str.strip().str.upper()
    k = kind.fillna("").str.lower()
    out = pd.Series(np.nan, index=c.index, dtype=object)
    # Corsica: one department code for simplicity
    c = c.str.replace(r"^2[AB]", "20", regex=True)
    num = c.str.fullmatch(r"\d{2,5}")
    is_dept = k.str.contains("partement") & c.str.fullmatch(r"\d{1,3}")
    out[is_dept] = c[is_dept].str.zfill(2)
    # postal, commune, arrondissement and canton codes all start with the department
    sub = num & (k.str.contains("postal") | k.str.contains("commune") | k.str.contains("arrondissement") | k.str.contains("canton")) & (c.str.len() >= 3)
    head = c.where(~c.str.startswith(("97", "98")), c.str[:3]).str[:3]
    two = c.str[:2]
    out[sub] = np.where(c[sub].str.startswith(("97", "98")), head[sub], two[sub])
    return out


def clean_title(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:300]


def clean(raw: pd.DataFrame, history: pd.DataFrame, today: pd.Timestamp) -> pd.DataFrame:
    """Apply the prepare.py cleaning to the downloaded rows. Returns rows with a `title` column (no title_id yet)."""
    df = raw.copy()
    df["firm"] = siren_from_siret(df["titulaire_id_1"])
    df["firm2"] = siren_from_siret(df["titulaire_id_2"])
    df["firm3"] = siren_from_siret(df["titulaire_id_3"])
    df["buyer"] = siren_from_siret(df["acheteur_id"])
    df["date"] = pd.to_datetime(df["datenotification"], errors="coerce")
    df["pubdate"] = pd.to_datetime(df["datepublicationdonnees"], errors="coerce")
    df["amount"] = pd.to_numeric(df["montant"], errors="coerce")
    df.loc[(df["amount"] <= 0) | (df["amount"] > 1e9), "amount"] = np.nan
    df["offers"] = pd.to_numeric(df["offresrecues"], errors="coerce")
    df["cpv"] = digits(df["codecpv"]).str[:8]
    df["dept"] = dept_from_place(df["lieuexecution_code"], df["lieuexecution_typecode"])
    df["title"] = df["objet"].fillna("").map(clean_title)
    df["proc"] = df["procedure"].fillna("NA")

    # prepare.py hard-codes 2026-12-31 as the upper bound; follow the calendar so that 2027 is not dropped
    upper = max(pd.Timestamp("2026-12-31"), today)
    df = df[df["firm"].notna() & df["buyer"].notna() & df["date"].between("2018-01-01", upper)]
    df = df[df["cpv"].str.len() == 8]

    # One row per (buyer, contract id, winner), earliest publication date kept
    df = df.sort_values(["pubdate", "src"])
    df = df.drop_duplicates(["acheteur_id", "id", "firm"], keep="first")

    # Missing department: fall back on the buyer's most frequent department (history and new rows together)
    known = pd.concat([
        history.loc[history["dept"] != "NA", ["buyer", "dept"]],
        df.dropna(subset=["dept"])[["buyer", "dept"]],
    ], ignore_index=True)
    miss = df["dept"].isna()
    known = known[known["buyer"].isin(df.loc[miss, "buyer"].unique())]
    main_dept = known.groupby("buyer")["dept"].agg(lambda s: s.mode().iat[0])
    df.loc[miss, "dept"] = df.loc[miss, "buyer"].map(main_dept)
    df["dept"] = df["dept"].fillna("NA")

    return df.sort_values("date", kind="stable").reset_index(drop=True)


# ---------------------------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------------------------

def embed(texts: list[str]) -> np.ndarray:
    """L2-normalised e5 embeddings (float16) of the titles."""
    import torch
    from sentence_transformers import SentenceTransformer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = SentenceTransformer(EMB_MODEL, device=device, revision=EMB_REVISION)
    model.max_seq_length = EMB_MAX_LEN
    if device == "cuda":
        model.half()
    inputs = [EMB_PREFIX + t[:TEXT_MAX_CHARS] for t in texts]
    emb = model.encode(inputs, batch_size=256 if device == "cuda" else 64, normalize_embeddings=True,
                       show_progress_bar=False, convert_to_numpy=True)
    return emb.astype(np.float16)


# ---------------------------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------------------------

def update(data_dir: Path = DATA_DIR) -> dict:
    data_dir = Path(data_dir)
    works = pd.read_parquet(data_dir / "works.parquet")
    titles = pd.read_parquet(data_dir / "titles.parquet")
    emb = np.load(data_dir / "title_emb.npy")
    if len(titles) != emb.shape[0]:
        raise RuntimeError(f"titles ({len(titles)}) and embeddings ({emb.shape[0]}) are out of sync")

    today = pd.Timestamp.today().normalize()
    known_pub = works["pubdate"].dropna()
    known_pub = known_pub[known_pub <= today]  # the column holds aberrant dates (year 5021)
    cutoff = known_pub.max() - pd.Timedelta(days=OVERLAP_DAYS)
    print(f"downloading contracts published since {cutoff:%Y-%m-%d}")

    with tempfile.TemporaryDirectory() as tmp:
        csv_path = Path(tmp) / "decp2022_new.csv"
        download_csv(cutoff, csv_path)
        raw = load(csv_path, "new")
    n_downloaded = len(raw)

    new = clean(raw, works, today)
    # Drop what is already in the history (also drops duplicates created by the SIREN reduction of the buyer)
    new = new.drop_duplicates(KEY, keep="first")
    existing_keys = pd.MultiIndex.from_frame(works[KEY])
    new = new[~pd.MultiIndex.from_frame(new[KEY]).isin(existing_keys)].reset_index(drop=True)

    # Titles: reuse the id of a known title, append the others in order of first appearance
    title_id = {t: i for i, t in zip(range(len(titles) - 1, -1, -1), titles["title"].iloc[::-1])}
    new_titles = [t for t in pd.unique(new["title"]) if t not in title_id]
    for k, t in enumerate(new_titles):
        title_id[t] = len(titles) + k
    new["title_id"] = new["title"].map(title_id)

    if new_titles:
        print(f"embedding {len(new_titles)} new titles")
        new_emb = embed(new_titles)
        emb = np.concatenate([emb, new_emb], axis=0)
        titles = pd.concat([titles, pd.DataFrame({"title": new_titles})], ignore_index=True)

    new = new[list(works.columns)].astype(works.dtypes.to_dict())
    works = pd.concat([works, new], ignore_index=True) if len(new) else works

    assert len(titles) == emb.shape[0]
    assert works["title_id"].max() < len(titles)
    # the history itself may hold a few duplicates from older runs (same SIREN, different SIRET): only check the new rows
    assert not new.duplicated(KEY).any()

    # Atomic write: temporary files in data_dir, then renames
    tmp_paths = {name: data_dir / f".{name}.tmp" for name in ("works.parquet", "titles.parquet", "title_emb.npy")}
    try:
        works.to_parquet(tmp_paths["works.parquet"], index=False)
        titles.to_parquet(tmp_paths["titles.parquet"], index=False)
        with open(tmp_paths["title_emb.npy"], "wb") as f:
            np.save(f, emb)
        for name, path in tmp_paths.items():
            os.replace(path, data_dir / name)
    finally:
        for path in tmp_paths.values():
            path.unlink(missing_ok=True)

    summary = {
        "downloaded": n_downloaded,
        "added": len(new),
        "new_titles": len(new_titles),
        "last_notification": str(works["date"].max().date()),
        "total": len(works),
    }
    print(summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args()
    update(args.data_dir)


if __name__ == "__main__":
    main()
