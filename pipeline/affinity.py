"""Matching lots of a firm: how much an open lot looks like the contracts it wins, and how many bids to expect.

See "Matching lots on the firm pages" in CONTRACT.md. The titles are compared with the vectors of `trade_text` (e5
fine-tuned on the titles won by the same firm). Three small LightGBM models, saved in models/:
- affinity_trade.txt: a lot the firm won against a random lot of the same region and quarter, text and CPV features.
  Its output is the `trade` score shown on the page. It is not a chance of winning.
- affinity_order.txt: the same classifier with the area, the distance and the buyer. It only sorts the lots.
- bids.txt: expected number of bids of a lot (Poisson, base e5 vectors).

    python -m pipeline.affinity --train    # train on 2025 Q1 to Q2, early stopping on Q3, report on the val quarter
    python -m pipeline.affinity --test     # saved models on the 2026 quarters, once, for the published figures
"""
import argparse
import json
import re
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from pipeline import trade_text
from pipeline.config import DATA_DIR, MODELS_DIR, TRAIN_Q, VALID_Q

MIN_TRADE = 0.70   # lots under this trade score are not shown
MAX_LOTS = 10      # lots written per firm: with 15, firm/ weighs 420 MB
AREA_KM = 100.0    # a firm sees the lots of the departments at most this far from a department where it won
SHORTLIST = 200    # lots per firm kept by the cheap linear score before the two classifiers
BIG_FIRM = 100     # contracts from which every lot of the area is scored: a large firm has no single trade
CHUNK = 1_000_000  # pairs scored at once
BATCH = 128        # lots compared at once with the whole history
SOFT = 40.0        # sharpness of the soft count of similar titles
MAX_BIDS = 20      # larger counts are the bids of a whole operation, or errors
FAR = 1e5
COLUMNS = ["f", "tid", "trade", "bids", "dept_wins", "near_dept", "buyer_wins", "buyer_last_year", "closest_title_id",
           "closest_year", "total"]

TEXT = ["smax", "scen", "ssoft", "z", "zc", "bg", "fbg", "logn"]
CHEAP = ["smax", "scen", "ssoft", "z", "zc", "bg"]
TRADE = TEXT + ["sh4", "sh3", "vague"]
ORDER = TRADE + ["dep_n", "dep_s", "reg_n", "reg_s", "buy_n", "buy_s", "km_mean", "km_min"]
BIDS_HISTORY = {"h_b": ["b"], "h_c": ["c"], "h_dc": ["d", "c"], "h_d": ["d"], "h_bc": ["b", "c"]}

AFFINITY_TRAIN_Q = ["2025-01-01", "2025-04-01"]
AFFINITY_STOP_Q = "2025-07-01"

# Prefectures (latitude, longitude): distances are between departments only
_PREFECTURES = """01 46.20 5.22;02 49.56 3.62;03 46.57 3.33;04 44.09 6.24;05 44.56 6.08;06 43.70 7.27;07 44.74 4.60
08 49.77 4.72;09 42.97 1.61;10 48.30 4.08;11 43.21 2.35;12 44.35 2.57;13 43.30 5.37;14 49.18 -0.37;15 44.93 2.44
16 45.65 0.16;17 46.16 -1.15;18 47.08 2.40;19 45.27 1.77;20 41.93 8.74;21 47.32 5.04;22 48.51 -2.76;23 46.17 1.87
24 45.18 0.72;25 47.24 6.02;26 44.93 4.89;27 49.02 1.15;28 48.45 1.49;29 48.00 -4.10;30 43.84 4.36;31 43.60 1.44
32 43.65 0.59;33 44.84 -0.58;34 43.61 3.88;35 48.11 -1.68;36 46.81 1.69;37 47.39 0.69;38 45.19 5.72;39 46.67 5.55
40 43.89 -0.50;41 47.59 1.33;42 45.44 4.39;43 45.04 3.88;44 47.22 -1.55;45 47.90 1.90;46 44.45 1.44;47 44.20 0.62
48 44.52 3.50;49 47.47 -0.55;50 49.12 -1.09;51 48.96 4.36;52 48.11 5.14;53 48.07 -0.77;54 48.69 6.18;55 48.77 5.16
56 47.66 -2.76;57 49.12 6.18;58 46.99 3.16;59 50.63 3.06;60 49.43 2.08;61 48.43 0.09;62 50.29 2.78;63 45.78 3.08
64 43.30 -0.37;65 43.23 0.07;66 42.69 2.90;67 48.57 7.75;68 48.08 7.36;69 45.76 4.84;70 47.62 6.16;71 46.31 4.83
72 48.01 0.20;73 45.57 5.92;74 45.90 6.13;75 48.86 2.35;76 49.44 1.10;77 48.54 2.66;78 48.80 2.13;79 46.32 -0.46
80 49.89 2.30;81 43.93 2.15;82 44.02 1.36;83 43.12 5.93;84 43.95 4.81;85 46.67 -1.43;86 46.58 0.34;87 45.83 1.26
88 48.17 6.45;89 47.80 3.57;90 47.64 6.86;91 48.63 2.44;92 48.89 2.21;93 48.91 2.45;94 48.79 2.46;95 49.04 2.04
971 16.00 -61.70;972 14.60 -61.07;973 4.93 -52.33;974 -20.88 55.45;976 -12.78 45.23"""


def _dept_km(depts) -> np.ndarray:
    """Distances in km between the departments of the engine, plus one last row and column for "unknown". The
    distance to itself is 0, an unknown place is FAR."""
    where = {k: (float(a), float(b)) for k, a, b in (x.split() for x in re.split(r"[;\n]", _PREFECTURES))}
    pos = np.radians(np.array([where.get(str(d), (np.nan, np.nan)) for d in depts] + [(np.nan, np.nan)]))
    la, lo = pos[:, 0], pos[:, 1]
    h = np.sin((la[:, None] - la) / 2) ** 2 + np.cos(la)[:, None] * np.cos(la) * np.sin((lo[:, None] - lo) / 2) ** 2
    return np.nan_to_num(2 * 6371 * np.arcsin(np.sqrt(np.clip(h, 0, 1))), nan=FAR).astype("float32")


def _rows(V: torch.Tensor, ids) -> torch.Tensor:
    """Vectors of the given title ids, in single precision."""
    return V[torch.as_tensor(np.asarray(ids), device=V.device)].float()


class FirmHistory:
    """What the features need from the contracts public before a day. V: vectors of the titles by trade."""

    def __init__(self, eng, V: torch.Tensor, H: pd.DataFrame, background: np.ndarray):
        self.eng, self.nf = eng, int(eng.df["f"].max()) + 1
        H = H.sort_values("f", kind="stable")
        self.H, f = H, H["f"].values
        self.n = np.bincount(f, minlength=self.nf).astype("float32")
        self.firms, self.starts = np.unique(f, return_index=True)      # firms with a history, start of their block
        self.slot = np.full(self.nf, -1)
        self.slot[self.firms] = np.arange(len(self.firms))
        dev = eng.dev
        self.Eh = _rows(V, H["title_id"].values)
        C = torch.zeros((self.nf, self.Eh.shape[1]), device=dev).index_add_(0, torch.as_tensor(f, device=dev), self.Eh)
        self.C = C / C.norm(dim=1, keepdim=True).clamp_min(1e-6)
        self.BG = torch.as_tensor(background, device=dev).float()
        self.cb = (self.C @ self.BG.T).mean(1).cpu().numpy()
        self.km = _dept_km(eng._depts)
        W = np.zeros((self.nf, len(self.km)), "float32")
        np.add.at(W, (f, H["d"].values), 1)
        self.dept_wins = W
        known = np.append(np.array([d != "NA" for d in eng._depts]), False) & (self.km.min(1) < FAR)
        Wk = np.where(known, W, 0)
        self.km_mean = np.where(Wk.sum(1, keepdims=True) > 0, Wk @ np.minimum(self.km, FAR)
                                / np.maximum(Wk.sum(1, keepdims=True), 1), FAR).astype("float32")
        self.km_min = np.full_like(W, FAR)
        self.near = np.full(W.shape, -1, "int16")
        for j in np.flatnonzero(known):
            closer = (Wk[:, [j]] > 0) & (self.km[j] < self.km_min)
            self.km_min = np.where(closer, self.km[j], self.km_min)
            self.near = np.where(closer, j, self.near)
        self.known_dept = known
        self.region = self._counts("r")
        self.buyer = self._counts("b")
        self.cpv4, self.cpv3 = self._counts("cpv4"), self._counts("cpv3")

    def _counts(self, col: str) -> pd.Series:
        key = self.H["cpv"].str[:3] if col == "cpv3" else self.H[col]
        return self.H.groupby([self.H["f"], key.rename(col)]).size()

    def lookup(self, table: pd.Series, firm: np.ndarray, value: np.ndarray) -> np.ndarray:
        return table.reindex(pd.MultiIndex.from_arrays([firm, value])).fillna(0).values.astype("float32")


def _segments(S: torch.Tensor, hist: FirmHistory):
    """Per lot (rows) and firm with a history (columns): best similarity and soft count of similar titles."""
    if S.device.type == "cpu":
        a = S.numpy()
        return (np.maximum.reduceat(a, hist.starts, axis=1),
                np.add.reduceat(np.exp(SOFT * (a - 1)), hist.starts, axis=1))
    ix = torch.as_tensor(hist.slot[hist.H["f"].values], device=S.device).unsqueeze(0).expand(len(S), -1)
    shape = (len(S), len(hist.firms))
    best = torch.full(shape, -1.0, device=S.device).scatter_reduce(1, ix, S, reduce="amax")
    soft = torch.zeros(shape, device=S.device).scatter_add_(1, ix, torch.exp(SOFT * (S - 1)))
    return best.cpu().numpy(), soft.cpu().numpy()


def text_features(hist: FirmHistory, El: torch.Tensor, lot: np.ndarray, firm: np.ndarray) -> pd.DataFrame:
    """Similarity features of the pairs (lot position, firm code)."""
    out = np.zeros((len(lot), 3), "float32")
    order = np.argsort(lot, kind="stable")
    sorted_lot = lot[order]
    for s in range(0, len(El), BATCH):
        a, b = np.searchsorted(sorted_lot, [s, s + BATCH])
        idx = order[a:b]
        if len(idx):
            best, soft = _segments(El[s:s + BATCH] @ hist.Eh.T, hist)
            cen = (El[s:s + BATCH] @ hist.C.T).cpu().numpy()
            i, j = lot[idx] - s, hist.slot[firm[idx]]
            out[idx] = np.stack([best[i, j], cen[i, firm[idx]],
                                 np.log(soft[i, j] / np.maximum(hist.n[firm[idx]], 1) + 1e-9)], 1)
    return _text_frame(hist, El, lot, firm, out)


def _text_frame(hist, El, lot, firm, sims) -> pd.DataFrame:
    bg = El @ hist.BG.T
    mean, std = bg.mean(1).cpu().numpy(), bg.std(1).cpu().numpy()
    X = pd.DataFrame(sims, columns=["smax", "scen", "ssoft"])
    X["z"] = (X["smax"] - mean[lot]) / std[lot]
    X["zc"] = X["scen"] - hist.cb[firm]
    X["bg"], X["fbg"], X["logn"] = mean[lot], hist.cb[firm], np.log1p(hist.n[firm])
    return X


def add_facts(hist: FirmHistory, X: pd.DataFrame, L: pd.DataFrame, lot: np.ndarray, firm: np.ndarray) -> pd.DataFrame:
    """CPV, area, distance and buyer features. L: one row per lot with cpv, d, r, b."""
    n = np.maximum(hist.n[firm], 1)
    cpv = L["cpv"].fillna("").astype(str)
    c4, c3 = cpv.str[:4].values[lot], cpv.str[:3].values[lot]
    X["sh4"] = hist.lookup(hist.cpv4, firm, c4) / n
    X["sh3"] = hist.lookup(hist.cpv3, firm, c3) / n
    X["vague"] = np.isin(c4, ["4500", ""])
    d = np.minimum(L["d"].values, len(hist.km) - 1)[lot]
    for name, count in (("dep", hist.dept_wins[firm, d]), ("reg", hist.lookup(hist.region, firm, L["r"].values[lot])),
                        ("buy", hist.lookup(hist.buyer, firm, L["b"].values[lot]))):
        X[name + "_n"], X[name + "_s"] = np.log1p(count), count / n
    known = hist.known_dept[d]
    X["km_mean"] = np.where(known, hist.km_mean[firm, d], np.nan)
    X["km_min"] = np.where(known, hist.km_min[firm, d], np.nan)
    return X


# ---------------------------------------------------------------- number of bids
def _proc_kind(proc: pd.Series) -> np.ndarray:
    p = proc.fillna("").astype(str).str.lower()
    return np.select([p.str.contains("adapt"), p.str.contains("ouvert"), p.str.contains("restreint"),
                      p.str.contains("gociat|gociation")], [1, 2, 3, 4], 0)


def with_bids(df: pd.DataFrame) -> pd.Series:
    """Usable number of bids: not the count of a whole operation (3 contracts or more of a buyer on one day with the
    same count), not above MAX_BIDS, and a tender open to competition."""
    g = df[df["offers"].notna()].groupby(["buyer", "date"])["offers"].agg(["size", "nunique"]).reset_index()
    m = df[["buyer", "date"]].merge(g, on=["buyer", "date"], how="left")
    whole = ((m["size"] >= 3) & (m["nunique"] == 1)).values
    ok = ~whole & (df["offers"] <= MAX_BIDS) & df["competitive"] & (df["date"] >= "2024-01-01")
    return df["offers"].where(ok)


def bids_features(eng, H: pd.DataFrame, L: pd.DataFrame, El: torch.Tensor, basis: dict) -> pd.DataFrame:
    """H: past contracts with a usable `N`. L: lots with b, c, d, cpv, proc."""
    inv, mean = 1 / H["N"], float((1 / H["N"]).mean())
    X = pd.DataFrame(index=range(len(L)))
    for name, keys in BIDS_HISTORY.items():
        s = inv.groupby([H[k] for k in keys]).agg(["sum", "size"])
        s[name], s[name + "_n"] = (s["sum"] + 10 * mean) / (s["size"] + 10), s["size"]
        X[[name, name + "_n"]] = L[keys].merge(s[[name, name + "_n"]].reset_index(), on=keys, how="left")[
            [name, name + "_n"]].values
    X["proc"] = _proc_kind(L["proc"])
    X["cpv"] = pd.to_numeric(L["cpv"].fillna("").astype(str).str[:4], errors="coerce").fillna(0).values
    Eh = _rows(eng.E, H["title_id"])
    ih, near = torch.as_tensor(inv.values, dtype=torch.float32, device=eng.dev), []
    for s in range(0, len(El), 512):
        v, i = (El[s:s + 512] @ Eh.T).topk(50, dim=1)
        w = torch.exp(20 * (v - 1))
        near.append(((w * ih[i]).sum(1) / w.sum(1)).cpu().numpy())
    X["knn_inv"] = np.concatenate(near)
    pc = ((El.cpu().numpy() - basis["mean"]) @ basis["axes"]).astype("float32")
    return pd.concat([X, pd.DataFrame(pc, columns=[f"e{k}" for k in range(pc.shape[1])])], axis=1)


# ---------------------------------------------------------------- open lots of the day
def _load(name: str):
    import lightgbm as lgb
    return lgb.Booster(model_file=str(MODELS_DIR / name))


def _basis() -> dict:
    with np.load(MODELS_DIR / "affinity_basis.npz") as z:
        return {k: z[k].astype("float32") for k in z.files}


def _key(s) -> str:
    s = unicodedata.normalize("NFD", str(s or "").lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def latest_notices(lots: pd.DataFrame) -> np.ndarray:
    """Positions of the lots to keep: a corrected notice replaces the earlier ones (same buyer, title and lot title)."""
    k = pd.DataFrame({"b": lots["buyer_siren"].values, "t": lots["title"].map(_key).values,
                      "l": lots["lot_title"].map(_key).values, "p": lots["published"].astype(str).values,
                      "i": lots["idweb"].values, "n": lots["lot_n"].values})
    # Lots without a title of their own are told apart by their number
    k["l"] = k["l"].where(k["l"] != "", "lot " + k["n"].astype(str))
    return np.sort(k.sort_values(["p", "i"], kind="stable").drop_duplicates(["b", "t", "l"], keep="last").index.values)


def _candidates(hist: FirmHistory, El: torch.Tensor, L: pd.DataFrame, firms: np.ndarray, k: int, cheap: np.ndarray):
    """The k lots of the area of each firm with the best cheap score (a linear model on the similarities).
    Returns (lot positions, firm codes, similarity features)."""
    d = np.minimum(L["d"].values, len(hist.km) - 1)
    bg = El @ hist.BG.T
    mean, std = bg.mean(1).cpu().numpy(), bg.std(1).cpu().numpy()
    slot, log_n, cb = hist.slot[firms], np.log(np.maximum(hist.n[firms], 1)), hist.cb[firms]
    C = hist.C[torch.as_tensor(firms, device=El.device)]
    rows = np.arange(len(firms))[:, None]
    top_s = np.empty((len(firms), 0), "float32")
    top_l, sims = np.empty((len(firms), 0), "int32"), np.empty((len(firms), 0, 3), "float32")
    for s in range(0, len(El) if len(firms) else 0, BATCH):
        best, soft = _segments(El[s:s + BATCH] @ hist.Eh.T, hist)
        best, cen = best[:, slot], (El[s:s + BATCH] @ C.T).cpu().numpy()
        soft = np.log(soft[:, slot] + 1e-9 * hist.n[firms]) - log_n
        m, sd = mean[s:s + BATCH, None], std[s:s + BATCH, None]
        score = (cheap[0] * best + cheap[1] * cen + cheap[2] * soft + cheap[3] * (best - m) / sd + cheap[4] * (cen - cb)
                 + cheap[5] * m).astype("float32")
        score = np.where(hist.km_min[np.ix_(firms, d[s:s + BATCH])].T <= AREA_KM, score, -np.inf).T
        new_l = np.broadcast_to(np.arange(s, s + score.shape[1], dtype="int32"), score.shape)
        top_s, top_l = np.concatenate([top_s, score], 1), np.concatenate([top_l, new_l], 1)
        sims = np.concatenate([sims, np.stack([best.T, cen.T, soft.T], 2).astype("float32")], 1)
        if top_s.shape[1] > k:
            pick = np.argpartition(-top_s, k - 1, axis=1)[:, :k]
            top_s, top_l, sims = top_s[rows, pick], top_l[rows, pick], sims[rows, pick]
    i, j = np.nonzero(np.isfinite(top_s))
    return top_l[i, j].astype("int64"), firms[i], sims[i, j]


def match_lots(eng, T: pd.DataFrame, lots: pd.DataFrame, today) -> pd.DataFrame:
    """Open lots of the trade of each firm, best first (see CONTRACT.md for the columns)."""
    today, basis = pd.Timestamp(today), _basis()
    texts = eng.titles["title"]
    V = torch.from_numpy(trade_text.title_vectors(eng.data_dir, texts.iloc[:eng.n_history_titles].tolist())).to(eng.dev)
    hist = FirmHistory(eng, V, eng.df[eng.df["known"] < today], basis["background"])
    keep = latest_notices(lots.reset_index(drop=True))
    L = T[["tid", "b", "d", "r", "c", "title_id"]].reset_index(drop=True)
    L["cpv"], L["proc"] = lots["cpv"].values, lots["proc"].values
    L = L.iloc[keep].reset_index(drop=True)
    El = torch.from_numpy(trade_text.embed(texts.iloc[L["title_id"].values].tolist(), eng.data_dir)).to(eng.dev)

    # Two passes: every lot of the area for the large firms, a shortlist for the others
    big = hist.n[hist.firms] >= BIG_FIRM
    parts = [_candidates(hist, El, L, hist.firms[big], len(L), basis["cheap"]),
             _candidates(hist, El, L, hist.firms[~big], min(SHORTLIST, len(L)), basis["cheap"])]
    trade_model, kept = _load("affinity_trade.txt"), []
    for lot, firm, sims in parts:
        for s in range(0, len(lot), CHUNK):
            i, j = lot[s:s + CHUNK], firm[s:s + CHUNK]
            X = add_facts(hist, _text_frame(hist, El, i, j, sims[s:s + CHUNK]), L, i, j)
            score = trade_model.predict(X[TRADE])
            ok = score >= MIN_TRADE
            kept.append((X[ok], i[ok], j[ok], score[ok]))
    X = pd.concat([k[0] for k in kept], ignore_index=True)
    lot, firm, trade = (np.concatenate([k[c] for k in kept]) for c in (1, 2, 3))
    order = _load("affinity_order.txt").predict(X[ORDER])

    M = pd.DataFrame({"f": firm, "lot": lot, "trade": trade, "order": order})
    M = M.sort_values(["f", "order", "trade", "lot"], ascending=[True, False, False, True], ignore_index=True)
    M["total"] = M.groupby("f")["f"].transform("size")
    M = M[M.groupby("f").cumcount() < MAX_LOTS].reset_index(drop=True)

    past = eng.df[eng.df["known"] < today].assign(N=with_bids(eng.df[eng.df["known"] < today]))
    Xb = bids_features(eng, past[past["N"].notna()], L, _rows(eng.E, L["title_id"]), basis)
    bids = _load("bids.txt").predict(Xb)
    f, li, d = M["f"].values, M["lot"].values, np.minimum(L["d"].values, len(hist.km) - 1)
    M["tid"], M["bids"] = L["tid"].values[li], np.maximum(bids[li], 1.0)
    M["dept_wins"] = hist.dept_wins[f, d[li]].astype(int)
    near = hist.near[f, d[li]]
    M["near_dept"] = [str(eng._depts[j]) if j >= 0 and w == 0 else "" for j, w in zip(near, M["dept_wins"])]
    M["buyer_wins"] = hist.lookup(hist.buyer, f, L["b"].values[li]).astype(int)
    last = hist.H.groupby(["f", "b"])["date"].max().dt.year
    M["buyer_last_year"] = hist.lookup(last, f, L["b"].values[li]).astype(int)
    M["closest_title_id"], M["closest_year"] = _closest(hist, El, li, f)
    return M[COLUMNS]


def _closest(hist: FirmHistory, El: torch.Tensor, lot: np.ndarray, firm: np.ndarray):
    """The won contract with the most similar title, the latest one when several have the same title."""
    ids, years = hist.H["title_id"].values, hist.H["date"].dt.year.values
    day = hist.H["date"].values.astype("datetime64[D]").astype("int64")
    ends = np.append(hist.starts[1:], len(ids))
    best = np.zeros(len(lot), "int64")
    E, Eh = El.cpu().numpy(), hist.Eh.cpu().numpy()
    for f in np.unique(firm):
        rows = np.flatnonzero(firm == f) if len(firm) < 1000 else np.arange(*np.searchsorted(firm, [f, f + 1]))
        a, b = hist.starts[hist.slot[f]], ends[hist.slot[f]]
        s = np.round(E[lot[rows]] @ Eh[a:b].T, 4) + 1e-9 * day[a:b]
        best[rows] = a + s.argmax(1)
    return ids[best], years[best]


# ---------------------------------------------------------------- training and evaluation
def _quarter(eng, q: str):
    start = pd.Timestamp(q)
    df = eng.df
    T = df[(df["date"] >= start) & (df["date"] < start + pd.DateOffset(months=3)) & df["competitive"]]
    return df[df["known"] < start], T.reset_index(drop=True)


def _pairs(eng, V, q: str, basis: dict, rng):
    """Balanced pairs of a quarter: the lots won by firms already seen, and for each a random lot of the region."""
    H, T = _quarter(eng, q)
    hist, pos = FirmHistory(eng, V, H, basis["background"]), np.flatnonzero(np.isin(T["f"].values, H["f"].unique()))
    by_region = T.groupby("r").indices
    neg = np.array([rng.choice(by_region[r]) for r in T["r"].values[pos]])
    ok = T["f"].values[neg] != T["f"].values[pos]
    lot, firm = np.concatenate([pos, neg[ok]]), np.concatenate([T["f"].values[pos], T["f"].values[pos][ok]])
    X = add_facts(hist, text_features(hist, _rows(V, T["title_id"]), lot, firm), T, lot, firm)
    return X, np.r_[np.ones(len(pos)), np.zeros(ok.sum())], T, hist


def _bids_rows(eng, q: str, basis: dict):
    df = eng.df
    start = pd.Timestamp(q)
    end = start + pd.DateOffset(months=3)
    T = df[df["N"].notna() & (df["date"] >= start) & (df["date"] < end)].reset_index(drop=True)
    H = df[df["N"].notna() & (df["known"] < start)]
    return bids_features(eng, H, T, _rows(eng.E, T["title_id"]), basis), T["N"].values


def _auc(y, p) -> float:
    r = pd.Series(p).rank().values
    n1 = y.sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1)))


def evaluate(eng, V, quarters, basis, n_lists: int = 4000) -> dict:
    """AUC, calibration, and the share of won lots among the 10 first lots of their region and month."""
    trade, order, bids = _load("affinity_trade.txt"), _load("affinity_order.txt"), _load("bids.txt")
    P, Y, hits, small, nhat, n = [], [], [], [], [], []
    for q in quarters:
        rng = np.random.default_rng(1)
        X, y, T, hist = _pairs(eng, V, q, basis, rng)
        P.append(trade.predict(X[TRADE]))
        Y.append(y)
        T["mo"] = T["date"].dt.month
        pos = rng.permutation(np.flatnonzero(np.isin(T["f"].values, hist.firms)))[:n_lists // len(quarters)]
        g = T.groupby(["r", "mo"]).indices
        pool = [g[(T["r"].values[i], T["mo"].values[i])] for i in pos]
        qid, lot = np.repeat(np.arange(len(pos)), [len(a) for a in pool]), np.concatenate(pool)
        firm = T["f"].values[pos][qid]
        R = add_facts(hist, text_features(hist, _rows(V, T["title_id"]), lot, firm), T, lot, firm)
        rank = pd.Series(order.predict(R[ORDER])).groupby(qid).rank(ascending=False).values
        hits.append(rank[lot == pos[qid]] <= 10)
        small.append(hist.n[T["f"].values[pos]] <= 20)
        Xb, nb = _bids_rows(eng, q, basis)
        nhat.append(bids.predict(Xb))
        n.append(nb)
    p, y, hit, small, nhat, n = map(np.concatenate, (P, Y, hits, small, nhat, n))
    bins = pd.cut(p, [0, .1, .3, .5, .7, .8, .9, 1])
    cal = pd.DataFrame({"bin": bins.astype(str), "announced": p, "real": y}).groupby("bin").agg(
        announced=("announced", "mean"), real=("real", "mean"), n=("real", "size")).round(3)
    dec = pd.qcut(nhat, 5, labels=False)
    return {"trade_auc": round(_auc(y, p), 4), "trade_calibration": cal.reset_index().to_dict("records"),
            "top10": round(float(hit.mean()), 4), "top10_small_firms": round(float(hit[small].mean()), 4),
            "lists": len(hit),
            "win_rate_if_bid": [{"announced": round(float(1 / nhat[dec == k].mean()), 3),
                                 "real": round(float((dec == k).sum() / n[dec == k].sum()), 3)} for k in range(5)]}


def _cheap_weights(X: pd.DataFrame, y: np.ndarray) -> np.ndarray:
    """Weights of the linear score of the shortlist. The features that only depend on the firm are fitted too, then
    left out: they do not change the order of the lots of a firm."""
    from sklearn.linear_model import LogisticRegression
    cols = CHEAP + ["fbg", "logn"]
    std = X[cols].std().values
    fit = LogisticRegression(max_iter=1000).fit(X[cols] / std, y)
    return (fit.coef_[0] / std)[:len(CHEAP)]


def train(eng, V) -> None:
    import lightgbm as lgb
    rng = np.random.default_rng(0)
    ids = rng.choice(len(eng.titles), 30_000, replace=False)
    S = _rows(eng.E, np.sort(ids))
    mean = S.mean(0)
    axes = torch.linalg.eigh((S - mean).T @ (S - mean))[1][:, -64:]
    basis = {"background": _rows(V, ids[:1000]).cpu().numpy(),
             "mean": mean.cpu().numpy(), "axes": axes.cpu().numpy()}
    parts = [_pairs(eng, V, q, basis, rng)[:2] for q in AFFINITY_TRAIN_Q]
    X, y = pd.concat([p[0] for p in parts]), np.concatenate([p[1] for p in parts])
    basis["cheap"] = _cheap_weights(X, y)
    np.savez_compressed(MODELS_DIR / "affinity_basis.npz",
                        **{k: v.astype("float32" if k == "cheap" else "float16") for k, v in basis.items()})
    basis = _basis()
    Xs, ys = _pairs(eng, V, AFFINITY_STOP_Q, basis, rng)[:2]
    common = dict(num_leaves=31, min_data_in_leaf=200, verbose=-1, num_threads=12, seed=0, deterministic=True)
    for name, cols in (("affinity_trade.txt", TRADE), ("affinity_order.txt", ORDER)):
        m = lgb.train(dict(objective="binary", learning_rate=.05, **common), lgb.Dataset(X[cols], y), 1500,
                      valid_sets=[lgb.Dataset(Xs[cols], ys)], callbacks=[lgb.early_stopping(40, verbose=False)])
        m.save_model(str(MODELS_DIR / name))
    rows = [_bids_rows(eng, q, basis) for q in TRAIN_Q]
    m = lgb.train(dict(objective="poisson", learning_rate=.03, feature_fraction=.5, bagging_fraction=.8, bagging_freq=1,
                       **{**common, "num_leaves": 63, "min_data_in_leaf": 100}),
                  lgb.Dataset(pd.concat([r[0] for r in rows[:-1]]), np.concatenate([r[1] for r in rows[:-1]]),
                              categorical_feature=["proc", "cpv"]), 1500,
                  valid_sets=[lgb.Dataset(rows[-1][0], rows[-1][1])], callbacks=[lgb.early_stopping(50, verbose=False)])
    m.save_model(str(MODELS_DIR / "bids.txt"))


def main() -> None:
    from pipeline.config import TEST_Q
    from pipeline.engine import Engine
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--test", action="store_true")
    args = ap.parse_args()
    t0 = time.monotonic()
    eng = Engine(args.data_dir)
    eng.df["N"] = with_bids(eng.df)
    V = torch.from_numpy(trade_text.title_vectors(args.data_dir, eng.titles["title"].tolist())).to(eng.dev)
    path = MODELS_DIR / "affinity_metrics.json"
    res = json.loads(path.read_text()) if path.exists() else {}
    if args.train:
        train(eng, V)
        res = {"val": evaluate(eng, V, VALID_Q, _basis())}
    if args.test:
        res["test"] = evaluate(eng, V, TEST_Q, _basis())
    path.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1), f"\n{time.monotonic() - t0:.0f}s")


if __name__ == "__main__":
    main()
