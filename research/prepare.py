"""Clean the two DECP exports into one table of works contracts, then embed the titles on GPU.

Outputs (in ../data): works.parquet, titles.parquet, title_emb.npy
Run: .venv/bin/python test/prepare.py [--no-emb]
"""
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
EMB_MODEL = "intfloat/multilingual-e5-base"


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


def main() -> None:
    new = load(DATA / "decp2022_works.csv", "new")
    old = load(DATA / "decpv3_works.csv", "old")
    print("rows new", len(new), "| rows old", len(old))
    df = pd.concat([new, old], ignore_index=True)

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

    n0 = len(df)
    df = df[df["firm"].notna() & df["buyer"].notna() & df["date"].between("2018-01-01", "2026-12-31")]
    df = df[df["cpv"].str.len() == 8]
    print("kept after basic filters", len(df), "of", n0)

    # One row per (buyer, contract id, winner): drops modifications and cross-format duplicates.
    # Keep the earliest publication date as "date the information became public".
    df = df.sort_values(["pubdate", "src"])
    key = ["acheteur_id", "id", "firm"]
    df = df.drop_duplicates(key, keep="first")
    print("after dedupe", len(df))

    # Missing department: fall back on the buyer's most frequent department
    main_dept = df.dropna(subset=["dept"]).groupby("buyer")["dept"].agg(lambda s: s.mode().iat[0])
    miss = df["dept"].isna()
    df.loc[miss, "dept"] = df.loc[miss, "buyer"].map(main_dept)
    df["dept"] = df["dept"].fillna("NA")
    print("dept filled from buyer:", int(miss.sum()), "| still NA:", int((df["dept"] == "NA").sum()))
    print("place code kinds:\n", df["lieuexecution_typecode"].value_counts(dropna=False).head(10).to_string())
    print("departments:", df["dept"].nunique(), "| top:", df["dept"].value_counts().head(8).to_dict())

    df = df.sort_values("date").reset_index(drop=True)
    titles = pd.DataFrame({"title": df["title"].unique()})
    titles["title_id"] = np.arange(len(titles))
    df = df.merge(titles, on="title", how="left")

    cols = ["id", "src", "firm", "firm2", "firm3", "buyer", "date", "pubdate", "amount", "offers",
            "cpv", "dept", "proc", "ccag", "title_id"]
    df[cols].to_parquet(DATA / "works.parquet", index=False)
    titles.to_parquet(DATA / "titles.parquet", index=False)

    print("\ncontracts", len(df), "| firms", df["firm"].nunique(), "| buyers", df["buyer"].nunique(),
          "| unique titles", len(titles))
    print("\nby year:\n", df.groupby(df["date"].dt.year).size().to_string())
    print("\nprocedures:\n", df["proc"].value_counts().head(15).to_string())
    lag = (df["pubdate"] - df["date"]).dt.days
    print("\npublication lag in days (quantiles):\n", lag.describe(percentiles=[.1, .25, .5, .75, .9]).to_string())
    print("\nlag by year (median days):\n", lag.groupby(df["date"].dt.year).median().to_string())

    if "--no-emb" in sys.argv:
        return
    import torch
    from sentence_transformers import SentenceTransformer

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    print("\nembedding", len(titles), "titles with", EMB_MODEL, "on", dev)
    model = SentenceTransformer(EMB_MODEL, device=dev)
    model.max_seq_length = 64
    if dev == "cuda":
        model.half()
    emb = model.encode(("query: " + titles["title"]).tolist(), batch_size=512, normalize_embeddings=True,
                       show_progress_bar=False, convert_to_numpy=True)
    np.save(DATA / "title_emb.npy", emb.astype(np.float16))
    print("saved embeddings", emb.shape)


if __name__ == "__main__":
    main()
