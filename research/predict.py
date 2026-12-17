"""Test: can we predict who wins a public works contract?

Chronological test. For each quarter, the history is every contract notified before the
quarter starts (with --strict: notified AND already published before it starts).
Baselines: popularity (department x trade), incumbent (last winner for this buyer).
Model: candidate generation, then LightGBM LambdaRank on firm x contract features.

Run: .venv/bin/python test/predict.py [--strict] [--long] [--aug] [--only-full] [--cand=wide] [--neg=N] [--val-only]
--cand: size of the candidate list (see CAND_PRESETS). --val-only: stop after the val scores, the test is not read.
--long: train on 2022 Q1 to 2025 Q3 instead of 2024 Q3 to 2025 Q3.
--aug: add to train and val the queries linked to a BOAMP notice, with the notice title and CPV
       (files trainref_* and trainalt_*, see boamp_ref_check.py and boamp_check.py --period=train).
The test queries linked to a notice (ref_* and alt_*) are always scored twice: award inputs, notice inputs.
"""
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import scipy.sparse as sp
import torch
from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
STRICT = "--strict" in sys.argv
LONG = "--long" in sys.argv
AUG = "--aug" in sys.argv
# Candidate sources: list sizes, and number of text neighbours searched (k_*). 0 = source not used.
CAND_PRESETS = {
    "base": dict(buyer=60, dept_cpv4=60, dept=0, k_dept=100, knn_dept=40, k_region=0, knn_region=0, neg=40),
    "wide": dict(buyer=200, dept_cpv4=100, dept=0, k_dept=300, knn_dept=100, k_region=300, knn_region=100, neg=100),
    "wider": dict(buyer=200, dept_cpv4=200, dept=200, k_dept=1000, knn_dept=200, k_region=1000, knn_region=200, neg=150),
}
CAND_NAME = next((a.split("=")[1] for a in sys.argv if a.startswith("--cand=")), "base")
CAND = CAND_PRESETS[CAND_NAME]
NEG_ARG = next((a.split("=")[1] for a in sys.argv if a.startswith("--neg=")), None)
NEG_PER_TENDER = int(NEG_ARG or CAND["neg"])
VAL_ONLY = "--val-only" in sys.argv
TAG = "+".join(t for t, on in (("long", LONG), ("aug", AUG), ("strict", STRICT), ("cand-" + CAND_NAME, CAND_NAME != "base"),
                               (f"neg{NEG_ARG}", bool(NEG_ARG))) if on) or "base"
OFFSET = 10_000_000  # added to the query id of a notice-input copy, so that it forms its own group

TRAIN_Q = ["2024-07-01", "2024-10-01", "2025-01-01", "2025-04-01", "2025-07-01"]
if LONG:
    TRAIN_Q = [str(d.date()) for d in pd.date_range("2022-01-01", "2025-07-01", freq="QS")]
VALID_Q = ["2025-10-01"]
TEST_Q = ["2026-01-01", "2026-04-01", "2026-07-01", "2026-10-01"]
REGIONS = {
    "ARA": "01 03 07 15 26 38 42 43 63 69 73 74", "BFC": "21 25 39 58 70 71 89 90", "BRE": "22 29 35 56",
    "CVL": "18 28 36 37 41 45", "COR": "20 2A 2B", "GES": "08 10 51 52 54 55 57 67 68 88",
    "HDF": "02 59 60 62 80", "IDF": "75 77 78 91 92 93 94 95", "NOR": "14 27 50 61 76",
    "NAQ": "16 17 19 23 24 33 40 47 64 79 86 87", "OCC": "09 11 12 30 31 32 34 46 48 65 66 81 82",
    "PDL": "44 49 53 72 85", "PAC": "04 05 06 13 83 84",
}
REGION_OF = {d: r for r, ds in REGIONS.items() for d in ds.split()}
DEV = "cuda" if torch.cuda.is_available() else "cpu"
RNG = np.random.default_rng(0)

t0 = time.time()


def log(*a):
    print(f"[{time.time() - t0:6.0f}s]", *a, flush=True)


# ---------------------------------------------------------------- data
df = pd.read_parquet(DATA / "works.parquet")
titles = pd.read_parquet(DATA / "titles.parquet")
E = torch.from_numpy(np.load(DATA / "title_emb.npy")).to(DEV)
if DEV == "cpu":
    E = E.float()
VEC = TfidfVectorizer(strip_accents="unicode", lowercase=True, ngram_range=(1, 2), min_df=2,
                      max_features=300_000, sublinear_tf=True, dtype=np.float32)
X = VEC.fit_transform(titles["title"])
log("contracts", len(df), "| titles", len(titles), "| tfidf", X.shape, "| device", DEV, "| mode", TAG)

df["f"] = pd.factorize(df["firm"])[0]
df["b"] = pd.factorize(df["buyer"])[0]
df["d"] = pd.factorize(df["dept"])[0]
df["r"] = pd.factorize(df["dept"].map(REGION_OF).fillna(df["dept"]))[0]
df["cpv4"] = df["cpv"].str[:4]
df["c"] = pd.factorize(df["cpv4"])[0]
df["pc"] = pd.factorize(df["proc"])[0]
df["log_amt"] = np.log10(df["amount"]).astype("float32")
# Rounded amount: at tender time only an estimate is known, not the awarded amount
df["amt_bucket"] = (np.round(df["log_amt"] * 2) / 2).astype("float32")
df["competitive"] = ~df["proc"].str.contains("sans publicit", case=False, na=False)
df["known"] = df["date"]
if STRICT:
    df["known"] = df[["date", "pubdate"]].max(axis=1)
NA_DEPT = int(df.loc[df["dept"] == "NA", "d"].iloc[0]) if (df["dept"] == "NA").any() else -1


def add_rank(frame, by, sort_cols, asc, name):
    order = frame.sort_values(by + sort_cols, ascending=[True] * len(by) + asc)
    frame[name] = order.groupby(by).cumcount()


def text_neighbours(T, H, key, k, prefix):
    """For each tender, the k most similar past titles in the same department or region, grouped by winner."""
    hf, ht = H["f"].values, H["title_id"].values
    tt, tid = T["title_id"].values, T["tid"].values
    known_dept = T["d"].values != NA_DEPT
    h_idx, out = H.groupby(key).indices, []
    for code, ti in T.groupby(key).indices.items():
        hi = h_idx.get(code)
        ti = ti[known_dept[ti]]
        if hi is None or len(ti) == 0:
            continue
        Eh = E[torch.as_tensor(ht[hi], device=DEV)]
        kk = min(k, len(hi))
        parts = []
        for s in range(0, len(ti), 2048):
            tj = ti[s:s + 2048]
            S = E[torch.as_tensor(tt[tj], device=DEV)] @ Eh.T
            val, idx = S.float().topk(kk, dim=1)
            parts.append(pd.DataFrame({"tid": np.repeat(tid[tj], kk),
                                       "f": hf[hi][idx.cpu().numpy().ravel()],
                                       "sim": val.cpu().numpy().ravel()}))
        long = pd.concat(parts, ignore_index=True)
        long["w"] = np.exp(20 * (long["sim"] - 1))
        out.append(long.groupby(["tid", "f"]).agg(**{prefix + "_w": ("w", "sum"), prefix + "_max": ("sim", "max"),
                                                     prefix + "_cnt": ("sim", "size")}).reset_index())
    return pd.concat(out, ignore_index=True).sort_values(["tid", "f"], ignore_index=True)


def buyer_text_sim(T, H, BW):
    """Max similarity between the tender title and the titles a firm already won with this buyer."""
    top = BW.loc[BW["rk"] < CAND["buyer"], ["b", "f"]]
    Hb = H.loc[H["b"].isin(T["b"].unique()), ["b", "f", "title_id"]].merge(top, on=["b", "f"])
    hg, tg = Hb.groupby("b").indices, T.groupby("b").indices
    hf, ht = Hb["f"].values, Hb["title_id"].values
    tt, tid = T["title_id"].values, T["tid"].values
    r_tid, r_f, r_e, r_x = [], [], [], []
    for bcode, ti in tg.items():
        hi = hg.get(bcode)
        if hi is None:
            continue
        hi = hi[-5000:]
        fl, inv = np.unique(hf[hi], return_inverse=True)
        inv_t = torch.as_tensor(inv, device=DEV).unsqueeze(0).expand(len(ti), -1)
        Se = (E[torch.as_tensor(tt[ti], device=DEV)] @ E[torch.as_tensor(ht[hi], device=DEV)].T).float()
        oe = torch.full((len(ti), len(fl)), -1.0, device=DEV).scatter_reduce(1, inv_t, Se, reduce="amax")
        Sx = torch.as_tensor((X[tt[ti]] @ X[ht[hi]].T).toarray(), device=DEV)
        ox = torch.zeros((len(ti), len(fl)), device=DEV).scatter_reduce(1, inv_t, Sx, reduce="amax")
        r_tid.append(np.repeat(tid[ti], len(fl)))
        r_f.append(np.tile(fl, len(ti)))
        r_e.append(oe.cpu().numpy().ravel())
        r_x.append(ox.cpu().numpy().ravel())
    return pd.DataFrame({"tid": np.concatenate(r_tid), "f": np.concatenate(r_f),
                         "bsim_emb": np.concatenate(r_e), "bsim_tfidf": np.concatenate(r_x)})


def build_block(start, src=None, tids=None):
    """History always comes from the award data; tenders can come from `src` (notice inputs)."""
    start = pd.Timestamp(start)
    end = start + pd.DateOffset(months=3)
    src = df if src is None else src
    H = df[df["known"] < start].copy()
    T = src[(src["date"] >= start) & (src["date"] < end) & src["competitive"]].copy()
    if tids is not None:
        T = T[T.index.isin(tids)]
    T["tid"] = T.index
    T = T.rename(columns={"f": "win"})
    H["days"] = (start - H["date"]).dt.days.astype("float32")
    H["rec24"] = (H["days"] <= 730).astype("int32")
    H["rec12"] = (H["days"] <= 365).astype("int32")

    BW = H.groupby(["b", "f"]).agg(bw_n=("days", "size"), bw_days=("days", "min")).reset_index()
    BWT = H.groupby(["b", "c", "f"]).agg(bwt_n=("days", "size"), bwt_days=("days", "min")).reset_index()
    DT = H.groupby(["d", "c", "f"]).agg(dt_n=("days", "size"), dt_days=("days", "min"), dt_nrec=("rec24", "sum")).reset_index()
    D = H.groupby(["d", "f"]).agg(d_n=("days", "size"), d_nrec=("rec24", "sum")).reset_index()
    RT = H.groupby(["r", "c", "f"]).agg(rt_n=("days", "size"), rt_nrec=("rec24", "sum")).reset_index()
    RG = H.groupby(["r", "f"]).size().rename("r_n").reset_index()
    FT = H.groupby(["f", "c"]).size().rename("ft_n").reset_index()
    F = H.groupby("f").agg(f_n=("days", "size"), f_days=("days", "min"), f_n12=("rec12", "sum"),
                           f_medamt=("log_amt", "median"), f_nbuyers=("b", "nunique")).reset_index()
    B = H.groupby("b").agg(b_n=("days", "size"), b_nfirms=("f", "nunique")).reset_index()

    # Candidates: firms already seen with this buyer, most active in department x trade,
    # winners of the most similar past titles in the department; optionally most active in the
    # department (all trades) and winners of the most similar past titles in the region
    add_rank(BW, ["b"], ["bw_days", "bw_n"], [True, False], "rk")
    add_rank(DT, ["d", "c"], ["dt_nrec", "dt_n"], [False, False], "rk")
    KNN = text_neighbours(T, H, "d", CAND["k_dept"], "knn")
    add_rank(KNN, ["tid"], ["knn_w"], [False], "rk")
    sources = [
        T[["tid", "b"]].merge(BW.loc[BW["rk"] < CAND["buyer"], ["b", "f"]], on="b")[["tid", "f"]],
        T[["tid", "d", "c"]].merge(DT.loc[DT["rk"] < CAND["dept_cpv4"], ["d", "c", "f"]], on=["d", "c"])[["tid", "f"]],
        KNN.loc[KNN["rk"] < CAND["knn_dept"], ["tid", "f"]],
    ]
    if CAND["dept"]:
        add_rank(D, ["d"], ["d_nrec", "d_n"], [False, False], "rk")
        sources.append(T[["tid", "d"]].merge(D.loc[D["rk"] < CAND["dept"], ["d", "f"]], on="d")[["tid", "f"]])
    KNR = None
    if CAND["knn_region"]:
        KNR = text_neighbours(T, H, "r", CAND["k_region"], "knr")
        add_rank(KNR, ["tid"], ["knr_w"], [False], "rk")
        sources.append(KNR.loc[KNR["rk"] < CAND["knn_region"], ["tid", "f"]])
    cand = pd.concat(sources).drop_duplicates()
    BS = buyer_text_sim(T, H, BW)

    P = cand.merge(T[["tid", "b", "d", "r", "c", "pc", "amt_bucket", "win"]], on="tid")
    P = P.merge(BW[["b", "f", "bw_n", "bw_days"]], on=["b", "f"], how="left")
    P = P.merge(BWT, on=["b", "c", "f"], how="left")
    P = P.merge(DT[["d", "c", "f", "dt_n", "dt_days", "dt_nrec"]], on=["d", "c", "f"], how="left")
    P = P.merge(D[["d", "f", "d_n", "d_nrec"]], on=["d", "f"], how="left").merge(FT, on=["f", "c"], how="left")
    P = P.merge(F, on="f", how="left").merge(B, on="b", how="left")
    P = P.merge(KNN.drop(columns="rk"), on=["tid", "f"], how="left").merge(BS, on=["tid", "f"], how="left")
    P = P.merge(RT, on=["r", "c", "f"], how="left").merge(RG, on=["r", "f"], how="left")
    if KNR is not None:
        P = P.merge(KNR.drop(columns="rk"), on=["tid", "f"], how="left")
        P["rk_knr"] = P.groupby("tid")["knr_w"].rank(method="min", ascending=False, na_option="bottom")
    P["rk_d"] = P.groupby("tid")["d_nrec"].rank(method="min", ascending=False, na_option="bottom")
    P["y"] = (P["f"] == P["win"]).astype("int8")
    P["bw_share"] = P["bw_n"] / P["b_n"]
    P["b_conc"] = P["b_nfirms"] / P["b_n"]
    P["f_dept_share"] = P["d_n"] / P["f_n"]
    P["f_trade_share"] = P["ft_n"] / P["f_n"]
    P["amt_diff"] = P["amt_bucket"] - P["f_medamt"]
    P["rk_bw"] = P.groupby("tid")["bw_days"].rank(method="min", na_option="bottom")
    P["rk_dt"] = P.groupby("tid")["dt_nrec"].rank(method="min", ascending=False, na_option="bottom")
    P["rk_knn"] = P.groupby("tid")["knn_w"].rank(method="min", ascending=False, na_option="bottom")
    P["n_cand"] = P.groupby("tid")["f"].transform("size")
    P["rnd"] = RNG.random(len(P))

    # Per-tender facts used for the ceiling and the breakdowns
    info = T[["tid", "b", "win", "amount", "offers", "cpv4", "dept"]].copy()
    info["quarter"] = str(start.date())
    info["win_seen"] = info["win"].isin(F["f"])
    seen_b = BW[["b", "f"]].rename(columns={"f": "win"}).assign(win_buyer=True)
    info = info.merge(seen_b, on=["b", "win"], how="left")
    info["win_buyer"] = info["win_buyer"].fillna(False).astype(bool)
    num = P.select_dtypes("float64").columns
    P[num] = P[num].astype("float32")
    log("block", start.date(), "| tenders", len(T), "| pairs", len(P), "| winner in candidates",
        round(P["y"].sum() / max(len(T), 1), 3))
    return P.drop(columns=["b", "d", "r", "win"]), info


FEATS_HIST = ["bw_n", "bw_days", "bw_share", "bwt_n", "bwt_days", "dt_n", "dt_days", "dt_nrec", "d_n", "ft_n",
              "f_n", "f_days", "f_n12", "f_nbuyers", "b_n", "b_nfirms", "b_conc", "f_dept_share",
              "f_trade_share", "rk_bw", "rk_dt", "n_cand", "c", "pc"]
FEATS_AMT = ["amt_bucket", "f_medamt", "amt_diff"]
FEATS_TEXT = ["knn_w", "knn_max", "knn_cnt", "rk_knn", "bsim_emb", "bsim_tfidf"]
# The amount is only known after the award: it is never given to the model (decision of 2026-12-17).
# FEATS_AMT is kept for reference only.
if CAND_NAME != "base":
    # Features that describe the wider sources (department all trades, region)
    FEATS_HIST += ["d_nrec", "rk_d", "r_n", "rt_n", "rt_nrec"]
    if CAND["knn_region"]:
        FEATS_TEXT += ["knr_w", "knr_max", "knr_cnt", "rk_knr"]
MODELS = {"full": FEATS_HIST + FEATS_TEXT, "no_text": FEATS_HIST}
if "--only-full" in sys.argv:
    MODELS = {"full": MODELS["full"]}


def notice_view(names, drop_ambiguous):
    """Copy of the contracts table where the linked contracts carry the notice title and CPV, and no amount."""
    global E, X
    a = pd.concat([pd.read_parquet(DATA / f"{n}_tenders.parquet") for n in names], ignore_index=True)
    em = np.concatenate([np.load(DATA / f"{n}_emb.npy") for n in names])
    keep = ~a.duplicated("tid").values  # first file wins when a contract is linked twice
    if drop_ambiguous:
        keep &= (a["rule"] != "ambiguous").values
    a, em = a[keep].reset_index(drop=True), em[keep]
    a["new_title"] = E.shape[0] + np.arange(len(a))
    E = torch.cat([E, torch.from_numpy(em).to(DEV).to(E.dtype)])
    X = sp.vstack([X, VEC.transform(a["full"])]).tocsr()
    code_of = df.drop_duplicates("cpv4").set_index("cpv4")["c"]
    view = df.copy()
    view.loc[a["tid"].values, "title_id"] = a["new_title"].values
    # CPV of the notice lot when it has one, otherwise an "unknown" code
    view.loc[a["tid"].values, "c"] = a["ncpv"].str[:4].map(code_of).fillna(df["c"].max() + 1).astype(int).values
    view.loc[a["tid"].values, ["amt_bucket", "log_amt"]] = np.nan
    return view, a


def notice_block(q, view, a):
    """Pairs of one quarter for the linked queries only, with notice inputs; None if the quarter has none."""
    s0 = pd.Timestamp(q)
    d = df.loc[a["tid"].values, "date"]
    if not ((d >= s0) & (d < s0 + pd.DateOffset(months=3))).any():
        return None
    P = build_block(q, view, set(a["tid"]))[0]
    P["tid"] += OFFSET
    return P


def sample_train(P):
    P = P[P["tid"].isin(P.loc[P["y"] == 1, "tid"])].sort_values(["tid", "rnd"])
    keep = (P["y"] == 1) | (P.groupby("tid").cumcount() < NEG_PER_TENDER)
    return P[keep]


def to_lgb(P, feats):
    P = P.sort_values("tid", kind="stable")
    return lgb.Dataset(P[feats], label=P["y"], group=P.groupby("tid", sort=False).size().values,
                       categorical_feature=["c", "pc"], free_raw_data=False), P


def rank_of_winner(P, sort_cols, asc):
    """Position (0 = first) of the true winner in each tender's list, for a given ordering."""
    o = P.sort_values(["tid"] + sort_cols + ["rnd"], ascending=[True] + asc + [True])
    pos = o.groupby("tid").cumcount()
    m = o["y"].values == 1
    return pd.Series(pos.values[m], index=o["tid"].values[m])


# ---------------------------------------------------------------- run: train and val
val_award, vinfo = build_block(VALID_Q[0])
parts, vparts, n_aug = [], [val_award], 0
if AUG:
    aug_view, aug = notice_view(["trainref", "trainalt"], drop_ambiguous=True)
    log("train augmentation: contracts with a notice", len(aug))
for q in TRAIN_Q:
    parts.append(sample_train(build_block(q)[0]))
    if AUG and (P := notice_block(q, aug_view, aug)) is not None:
        P = sample_train(P)
        n_aug += P["tid"].nunique()
        parts.append(P)
if AUG and (P := notice_block(VALID_Q[0], aug_view, aug)) is not None:
    vparts.append(P)
train = pd.concat(parts, ignore_index=True)
valid = pd.concat(vparts, ignore_index=True)
valid = valid[valid["tid"].isin(valid.loc[valid["y"] == 1, "tid"])]
del parts, vparts
log("train queries", train["tid"].nunique(), "| of which notice-input copies", n_aug, "| quarters", len(TRAIN_Q),
    "| train pairs", len(train), "| valid pairs", len(valid), "| candidates", CAND_NAME, "| negatives", NEG_PER_TENDER)

params = dict(objective="lambdarank", metric="ndcg", ndcg_eval_at=[1, 5], learning_rate=0.05, num_leaves=63,
              min_data_in_leaf=100, feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0,
              lambdarank_truncation_level=20, verbose=-1, num_threads=24, seed=0)
importance, models = {}, {}
for name, feats in MODELS.items():
    dtr, _ = to_lgb(train, feats)
    dva, _ = to_lgb(valid, feats)
    model = lgb.train(params, dtr, num_boost_round=800, valid_sets=[dva],
                      callbacks=[lgb.early_stopping(50, verbose=False)])
    models[name] = model
    log("model", name, "| trees", model.best_iteration, "| valid", dict(model.best_score["valid_0"]))
    if name == "full":
        gain = pd.Series(model.feature_importance("gain"), index=feats).sort_values(ascending=False)
        importance = (gain / gain.sum()).round(3).head(12).to_dict()

big = 1e9


def tab(r, cols=("incumbent", "full")):
    return {m: {f"top{k}": round(float((r[m] < k).mean()), 3) for k in (1, 5, 10)} for m in cols}


def score_block(P, index):
    """Rank of the winner for the incumbent rule and the full model; NaN when the winner is not a candidate."""
    k_bwt, k_bw = P["bwt_days"].fillna(big), P["bw_days"].fillna(big)
    k_pop = -(P["dt_nrec"].fillna(0) * 1000 + P["dt_n"].fillna(0))
    Q = P[["tid", "y", "rnd"]].assign(k_bwt=k_bwt, k_bw=k_bw, k_pop=k_pop)
    r = pd.DataFrame(index=index)
    r["incumbent"] = rank_of_winner(Q, ["k_bwt", "k_bw", "k_pop"], [True, True, True])
    Q["s"] = -models["full"].predict(P[MODELS["full"]], num_iteration=models["full"].best_iteration)
    r["full"] = rank_of_winner(Q, ["s"], [True])
    return r


# ---------------------------------------------------------------- val scores, same metric as the test
rng_state = RNG.bit_generator.state  # the blocks built here must not shift the random draws of the test
rv = score_block(val_award, vinfo["tid"].values)
res_val = {"config": TAG, "val_quarter": VALID_Q[0], "trees": int(models["full"].best_iteration),
           "candidates_per_query": round(len(val_award) / len(vinfo), 1),
           "lgb_valid": {k: round(float(v), 4) for k, v in models["full"].best_score["valid_0"].items()},
           "all_val_award_inputs": {"n": int(len(rv)), "winner_in_candidates": round(float(rv["full"].notna().mean()), 3)} | tab(rv),
           "feature_importance_full": importance}
for name in ("trainref", "trainalt"):
    view, a = notice_view([name], drop_ambiguous=True)
    P = notice_block(VALID_Q[0], view, a)
    P["tid"] -= OFFSET
    idx = np.intersect1d(a["tid"].values, vinfo["tid"].values)
    P = P[P["tid"].isin(idx)]
    res_val[name + "_lot_identified"] = {"n": int(len(idx)), "award_inputs": tab(rv.loc[idx]), "notice_inputs": tab(score_block(P, idx))}
(ROOT / "test" / f"results_val_{TAG}.json").write_text(json.dumps(res_val, indent=1, ensure_ascii=False))
print("VAL", json.dumps(res_val, ensure_ascii=False))
log("val done")
RNG.bit_generator.state = rng_state
if VAL_ONLY:
    sys.exit(0)
del val_award, valid

# ---------------------------------------------------------------- test
tests = [build_block(q) for q in TEST_Q]
test = pd.concat([p for p, _ in tests], ignore_index=True)
info = pd.concat([i for _, i in tests], ignore_index=True).set_index("tid")
del tests
log("test pairs", len(test), "| test tenders", len(info))

test["k_bwt"] = test["bwt_days"].fillna(big)
test["k_bw"] = test["bw_days"].fillna(big)
test["k_pop"] = -(test["dt_nrec"].fillna(0) * 1000 + test["dt_n"].fillna(0))
ranks = pd.DataFrame(index=info.index)
ranks["popularity"] = rank_of_winner(test, ["k_pop"], [True])
ranks["incumbent"] = rank_of_winner(test, ["k_bwt", "k_bw", "k_pop"], [True, True, True])
for name, feats in MODELS.items():
    test["s"] = -models[name].predict(test[feats], num_iteration=models[name].best_iteration)
    ranks[name] = rank_of_winner(test, ["s"], [True])


def hit_table(mask=None):
    r = ranks if mask is None else ranks[mask]
    return {m: {f"top{k}": round(float((r[m] < k).mean()), 3) for k in (1, 5, 10)} for m in ranks.columns}


info["in_cand"] = ranks["full"].notna()
amt = pd.cut(info["amount"], [0, 1e5, 3e5, 1e6, 1e12], labels=["<100k", "100k-300k", "300k-1M", ">1M"])
off = pd.cut(info["offers"], [0, 1, 3, 6, 1000], labels=["1", "2-3", "4-6", "7+"])
res = {
    "mode": TAG, "test_tenders": int(len(info)), "candidates_per_query": round(len(test) / len(info), 1),
    "ceiling": {"winner_never_seen_before": round(float(1 - info["win_seen"].mean()), 3),
                "winner_already_won_with_buyer": round(float(info["win_buyer"].mean()), 3),
                "winner_in_candidates": round(float(info["in_cand"].mean()), 3)},
    "all": hit_table(),
    "by_quarter": {q: hit_table(info["quarter"] == q) | {"n": int((info["quarter"] == q).sum())} for q in TEST_Q},
    "by_amount": {str(a): hit_table(amt == a) | {"n": int((amt == a).sum())} for a in amt.cat.categories},
    "by_offers": {str(a): hit_table(off == a) | {"n": int((off == a).sum())} for a in off.cat.categories},
    "generic_cpv_4500": hit_table(info["cpv4"] == "4500") | {"n": int((info["cpv4"] == "4500").sum())},
    "winner_new_to_buyer": hit_table(~info["win_buyer"]) | {"n": int((~info["win_buyer"]).sum())},
    "feature_importance_full": importance,
}
(ROOT / "test" / f"results_{TAG}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
info.join(ranks).to_parquet(DATA / f"test_ranks_{TAG}.parquet")
print(json.dumps(res, indent=1, ensure_ascii=False))
log("done")
del test

# ---------------------------------------------------------------- test queries with notice inputs (BOAMP)
res_notice = {"config": TAG, "train_quarters": len(TRAIN_Q), "train_queries": int(train["tid"].nunique()),
              "train_notice_copies": int(n_aug), "all_test_award_inputs": tab(ranks)}
for name in ("ref", "alt"):
    view, a = notice_view([name], drop_ambiguous=False)
    ta = pd.concat([P for q in TEST_Q if (P := notice_block(q, view, a)) is not None], ignore_index=True)
    ta["tid"] -= OFFSET
    ra = score_block(ta, a["tid"].values)
    rb = ranks.loc[ra.index]
    clear = (a["rule"] != "ambiguous").values
    res_notice[name] = {"n": int(len(ra)), "award_inputs": tab(rb), "notice_inputs": tab(ra),
                        "lot_identified": {"n": int(clear.sum()), "award_inputs": tab(rb[clear]),
                                           "notice_inputs": tab(ra[clear])}}
    ra.to_parquet(DATA / f"notice_ranks_{name}_{TAG}.parquet")
(ROOT / "test" / f"results_notice_{TAG}.json").write_text(json.dumps(res_notice, indent=1, ensure_ascii=False))
print("NOTICE", json.dumps(res_notice, ensure_ascii=False))
log("notice done")
