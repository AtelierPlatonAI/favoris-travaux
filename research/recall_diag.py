"""Where are the winners that the candidate list misses? Diagnostic on the VAL quarter only (never the test).

For each val query, compute the rank of the true winner in several ranked candidate sources,
then print the recall of each source at several list sizes and the recall of a few unions.

Run: .venv/bin/python test/recall_diag.py [--quarter=2025-10-01]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

DATA = Path(__file__).resolve().parent.parent / "data"
QUARTER = next((a.split("=")[1] for a in sys.argv if a.startswith("--quarter=")), "2025-10-01")
assert QUARTER < "2026-01-01", "the diagnostic must not look at the test quarters"
DEV = "cuda"

REGIONS = {
    "ARA": "01 03 07 15 26 38 42 43 63 69 73 74", "BFC": "21 25 39 58 70 71 89 90", "BRE": "22 29 35 56",
    "CVL": "18 28 36 37 41 45", "COR": "20 2A 2B", "GES": "08 10 51 52 54 55 57 67 68 88",
    "HDF": "02 59 60 62 80", "IDF": "75 77 78 91 92 93 94 95", "NOR": "14 27 50 61 76",
    "NAQ": "16 17 19 23 24 33 40 47 64 79 86 87", "OCC": "09 11 12 30 31 32 34 46 48 65 66 81 82",
    "PDL": "44 49 53 72 85", "PAC": "04 05 06 13 83 84",
}
REGION_OF = {d: r for r, ds in REGIONS.items() for d in ds.split()}

df = pd.read_parquet(DATA / "works.parquet")
E = torch.from_numpy(np.load(DATA / "title_emb.npy")).to(DEV)
df["f"] = pd.factorize(df["firm"])[0]
df["b"] = pd.factorize(df["buyer"])[0]
df["d"] = pd.factorize(df["dept"])[0]
df["r"] = pd.factorize(df["dept"].map(REGION_OF).fillna(df["dept"]))[0]
df["c"] = pd.factorize(df["cpv"].str[:4])[0]
df["c3"] = pd.factorize(df["cpv"].str[:3])[0]
df["all"] = 0
competitive = ~df["proc"].str.contains("sans publicit", case=False, na=False)

start = pd.Timestamp(QUARTER)
H = df[df["date"] < start].copy()
T = df[(df["date"] >= start) & (df["date"] < start + pd.DateOffset(months=3)) & competitive].copy()
T["tid"] = T.index
T = T.rename(columns={"f": "win"})
H["days"] = (start - H["date"]).dt.days
H["rec24"] = (H["days"] <= 730).astype(int)
print(f"quarter {QUARTER} | queries {len(T)} | history {len(H)} | dept unknown {float((T['dept'] == 'NA').mean()):.1%}")

R = pd.DataFrame(index=T["tid"].values)  # rank of the winner in each source, NaN if absent


def count_rank(keys, name):
    """Source = firms ranked by recent activity inside the group `keys` (e.g. department x trade)."""
    G = H.groupby(keys + ["f"]).agg(n=("days", "size"), nrec=("rec24", "sum"), last=("days", "min")).reset_index()
    o = G.sort_values(keys + ["nrec", "n"], ascending=[True] * len(keys) + [False, False])
    G["rk"] = o.groupby(keys).cumcount()
    m = T[["tid"] + keys + ["win"]].merge(G.rename(columns={"f": "win"})[keys + ["win", "rk"]], on=keys + ["win"], how="left")
    R[name] = m.set_index("tid")["rk"].reindex(R.index).values
    return G


# Buyer history: ranked by recency, as in predict.py
BW = H.groupby(["b", "f"]).agg(n=("days", "size"), last=("days", "min")).reset_index()
o = BW.sort_values(["b", "last", "n"], ascending=[True, True, False])
BW["rk"] = o.groupby("b").cumcount()
m = T[["tid", "b", "win"]].merge(BW.rename(columns={"f": "win"})[["b", "win", "rk"]], on=["b", "win"], how="left")
R["buyer"] = m.set_index("tid")["rk"].reindex(R.index).values

count_rank(["d", "c"], "dept_cpv4")
count_rank(["d", "c3"], "dept_cpv3")
count_rank(["d"], "dept")
count_rank(["r", "c"], "region_cpv4")
count_rank(["r"], "region")


def knn_rank(key, k, name):
    """Source = winners of the k most similar past titles inside the group `key`, ranked by summed weight."""
    hf, ht = H["f"].values, H["title_id"].values
    tt, tid, win = T["title_id"].values, T["tid"].values, T["win"].values
    h_idx, out = H.groupby(key).indices, {}
    for code, ti in T.groupby(key).indices.items():
        hi = h_idx.get(code)
        if hi is None:
            continue
        Eh = E[torch.as_tensor(ht[hi], device=DEV)]
        kk = min(k, len(hi))
        fh = torch.as_tensor(hf[hi], device=DEV)
        for s in range(0, len(ti), 512):
            tj = ti[s:s + 512]
            val, idx = (E[torch.as_tensor(tt[tj], device=DEV)] @ Eh.T).float().topk(kk, dim=1)
            long = pd.DataFrame({"tid": np.repeat(tid[tj], kk), "f": fh[idx].cpu().numpy().ravel(),
                                 "w": np.exp(20 * (val.cpu().numpy().ravel() - 1))})
            g = long.groupby(["tid", "f"], sort=False)["w"].sum().reset_index()
            g["rk"] = g.sort_values(["tid", "w"], ascending=[True, False]).groupby("tid").cumcount()
            g = g.merge(pd.DataFrame({"tid": tid[tj], "f": win[tj]}), on=["tid", "f"])
            out.update(zip(g["tid"], g["rk"]))
    R[name] = pd.Series(out).reindex(R.index).values


for key, k, name in (("d", 100, "knn_dept_100"), ("d", 300, "knn_dept_300"), ("d", 1000, "knn_dept_1000"),
                     ("r", 300, "knn_region_300"), ("r", 1000, "knn_region_1000"), ("all", 1000, "knn_all_1000")):
    knn_rank(key, k, name)
    print("done", name, flush=True)

seen = T["win"].isin(H["f"]).values
R["seen"] = seen
R.to_parquet(DATA / f"recall_diag_{QUARTER}.parquet")


def hit(col, n):
    return (R[col] < n).values


current = hit("buyer", 60) | hit("dept_cpv4", 60) | hit("knn_dept_100", 40)
print(f"\nwinner never seen in the history: {1 - seen.mean():.1%}")
print(f"current list (buyer 60 + dept x cpv4 60 + knn dept 40): recall {current.mean():.1%}")
miss = ~current & seen
print(f"missed although known: {miss.mean():.1%} of the queries, of which")
for label, mask in (("already won with this buyer", R["buyer"].notna()), ("already won in the department", R["dept"].notna()),
                    ("already won in the region, not in the department", R["region"].notna() & R["dept"].isna()),
                    ("never won in the region", R["region"].isna())):
    print(f"   {label}: {(miss & mask.values).mean():.1%}")

print("\nrecall of each source alone, and gain over the current list, by list size")
sizes = (40, 60, 100, 200, 500, 100000)
print(f"{'source':18s}" + "".join(f"{('all' if n > 9999 else n):>14}" for n in sizes))
for col in [c for c in R.columns if c != "seen"]:
    print(f"{col:18s}" + "".join(f"{hit(col, n).mean():7.1%} {(hit(col, n) & ~current).mean():+6.1%}" for n in sizes))

print("\nunions (recall):")
unions = {
    "current": current,
    "buyer 200": hit("buyer", 200) | hit("dept_cpv4", 60) | hit("knn_dept_100", 40),
    "+ knn dept 300, top 100": current | hit("knn_dept_300", 100),
    "+ knn dept 1000, top 200": current | hit("knn_dept_1000", 200),
    "+ dept x cpv4 200": current | hit("dept_cpv4", 200),
    "+ dept 200": current | hit("dept", 200),
    "+ region x cpv4 100": current | hit("region_cpv4", 100),
    "+ knn region 300, top 100": current | hit("knn_region_300", 100),
    "+ knn all 1000, top 100": current | hit("knn_all_1000", 100),
    "wide: buyer 200 + dept x cpv4 100 + knn dept 300/100 + knn region 300/100":
        hit("buyer", 200) | hit("dept_cpv4", 100) | hit("knn_dept_300", 100) | hit("knn_region_300", 100),
    "wider: buyer all + dept x cpv4 200 + dept 200 + knn dept 1000/200 + knn region 1000/200 + knn all 1000/100":
        hit("buyer", 10**6) | hit("dept_cpv4", 200) | hit("dept", 200) | hit("knn_dept_1000", 200)
        | hit("knn_region_1000", 200) | hit("knn_all_1000", 100),
}
for k, v in unions.items():
    print(f"   {v.mean():6.1%}  {k}")
