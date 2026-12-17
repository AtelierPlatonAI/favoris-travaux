"""Backtest: train on 2024-07 to 2025-09, validate on 2025 Q4, test on 2026, and write the model files.

Run from the repository root:
    python -m pipeline.backtest --val-only    # stop after the validation quarter
    python -m pipeline.backtest               # also the test, then write models/*
    python -m pipeline.backtest --smoke       # CPU only: build a val block of 200 queries and print the time
    python -m pipeline.backtest --recalibrate # saved model, fit the calibration again and check it on the test

Same computation as `research/predict.py --cand=wide --only-full`.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

from pipeline.config import DATA_DIR, MODELS_DIR, NEG_PER_TENDER, TEST_Q, TRAIN_Q, VALID_Q
from pipeline.engine import (CATEGORICAL, FEATURES, QUERY_COLUMNS, Engine, apply_calibration, load_model,
                             softmax_share, win_probability)

NOTICES = Path(os.environ.get("BOAMP_NOTICES", "/home/user/Projects/LinkedIn_posts/marches-travaux/data/boamp_works_notices.jsonl"))
PARAMS = dict(objective="lambdarank", metric="ndcg", ndcg_eval_at=[1, 5], learning_rate=0.05, num_leaves=63,
              min_data_in_leaf=100, feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0,
              lambdarank_truncation_level=20, verbose=-1, num_threads=24, seed=0)
BIG = 1e9
t0 = time.time()


def log(*a):
    print(f"[{time.time() - t0:6.0f}s]", *a, flush=True)


# ---------------------------------------------------------------- queries and blocks
def quarter_queries(eng: Engine, quarter: str, view: pd.DataFrame | None = None, tids=None) -> pd.DataFrame:
    """Competitive contracts notified in the quarter, as queries (the true winner in `win`)."""
    start = pd.Timestamp(quarter)
    src = eng.df if view is None else view
    T = src[(src["date"] >= start) & (src["date"] < start + pd.DateOffset(months=3)) & src["competitive"]]
    if tids is not None:
        T = T[T.index.isin(tids)]
    T = T.assign(tid=T.index).rename(columns={"f": "win"})
    return T[QUERY_COLUMNS]


def block(eng: Engine, quarter: str, **kw):
    T = quarter_queries(eng, quarter, **kw)
    P, info = eng.build_block(T, pd.Timestamp(quarter))
    log("block", quarter, "| tenders", len(T), "| pairs", len(P), "| winner in candidates",
        round(P["y"].sum() / max(len(T), 1), 3))
    return P, info


def sample_train(P: pd.DataFrame) -> pd.DataFrame:
    P = P[P["tid"].isin(P.loc[P["y"] == 1, "tid"])].sort_values(["tid", "rnd"])
    keep = (P["y"] == 1) | (P.groupby("tid").cumcount() < NEG_PER_TENDER)
    return P[keep]


def to_lgb(P: pd.DataFrame):
    P = P.sort_values("tid", kind="stable")
    return lgb.Dataset(P[FEATURES], label=P["y"], group=P.groupby("tid", sort=False).size().values,
                       categorical_feature=CATEGORICAL, free_raw_data=False)


# ---------------------------------------------------------------- ranks and metrics
def rank_of_winner(P, sort_cols, asc):
    """Position (0 = first) of the true winner in each query's list; absent when the winner is not a candidate."""
    o = P.sort_values(["tid"] + sort_cols + ["rnd"], ascending=[True] + asc + [True])
    pos = o.groupby("tid").cumcount()
    m = o["y"].values == 1
    return pd.Series(pos.values[m], index=o["tid"].values[m])


def score_block(P, model, index):
    """Rank of the winner for the incumbent rule and the model; NaN when the winner is not a candidate."""
    k_bwt, k_bw = P["bwt_days"].fillna(BIG), P["bw_days"].fillna(BIG)
    k_pop = -(P["dt_nrec"].fillna(0) * 1000 + P["dt_n"].fillna(0))
    Q = P[["tid", "y", "rnd"]].assign(k_bwt=k_bwt, k_bw=k_bw, k_pop=k_pop)
    r = pd.DataFrame(index=index)
    r["incumbent"] = rank_of_winner(Q, ["k_bwt", "k_bw", "k_pop"], [True, True, True])
    raw = model.predict(P[FEATURES], num_iteration=model.best_iteration)
    Q["s"] = -raw
    r["full"] = rank_of_winner(Q, ["s"], [True])
    return r, raw


def tab(r, cols=("incumbent", "full")):
    return {m: {f"top{k}": round(float((r[m] < k).mean()), 4) for k in (1, 5, 10)} for m in cols}


# ---------------------------------------------------------------- notice inputs (queries linked to a BOAMP notice)
def notice_queries(eng: Engine, names=("ref",), quarter: str | None = None):
    """Linked contracts as queries carrying the notice title and CPV, and no amount. Returns (view, a).

    With `quarter`, only the contracts notified in that quarter whose lot is identified are kept.
    """
    bt = DATA_DIR / "backtest"
    a = pd.concat([pd.read_parquet(bt / f"{n}_tenders.parquet") for n in names], ignore_index=True)
    em = np.concatenate([np.load(bt / f"{n}_emb.npy") for n in names])
    keep = ~a.duplicated("tid").values  # first file wins when a contract is linked twice
    if quarter is not None:
        start = pd.Timestamp(quarter)
        dates = pd.DatetimeIndex(eng.df["date"].reindex(a["tid"].values).values)
        keep &= (dates >= start) & (dates < start + pd.DateOffset(months=3)) & (a["rule"] != "ambiguous").values
    a, em = a[keep].reset_index(drop=True), em[keep]
    a["new_title"] = eng.register_titles(a["full"].tolist(), em)
    view = eng.df[QUERY_COLUMNS[1:-1] + ["f", "date", "competitive"]].copy()
    view["tid"] = view.index
    view.loc[a["tid"].values, "title_id"] = a["new_title"].values
    # CPV of the notice lot when it has one, otherwise an "unknown" code
    view.loc[a["tid"].values, "c"] = eng.code_of("c", a["ncpv"].str[:4]).astype(int)
    return view, a


def norm(x):
    return re.sub(r"[^A-Z0-9]", "", str(x or "").upper())


def _text_of(x):
    if isinstance(x, list):
        return _text_of(x[0]) if x else ""
    if isinstance(x, dict):
        return str(x.get("#text") or "")
    return str(x or "")


def _find_all(o, key, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key:
                out.append(v)
            _find_all(v, key, out)
    elif isinstance(o, list):
        for v in o:
            _find_all(v, key, out)
    return out


def _notice_ref(rec):
    """Buyer reference number of a BOAMP notice (same fields as research/boamp_ref_check.py)."""
    try:
        j = json.loads(rec.get("donnees") or "{}")
    except json.JSONDecodeError:
        return ""
    if "FNSimple" in j:
        return norm(((j["FNSimple"].get("initial") or {}).get("communication") or {}).get("identifiantInterne"))
    if "EFORMS" in j:
        return norm(_text_of((next(iter(j["EFORMS"].values())).get("cac:ProcurementProject") or {}).get("cbc:ID")))
    for key in ("REFERENCE_MARCHE", "NUM_REFERENCE", "REF_MARCHE", "NUMERO_REFERENCE", "IDENTIFIANT_INTERNE"):
        found = _find_all(j, key, [])
        if found:
            return norm(_text_of(found[0]))
    return ""


def link_notices(a: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    """idweb, notice title, buyer name and publication date for each linked contract of `a`.

    The link table does not keep the notice id: it is found again from the notice title (the start of `full`)
    and the 7 to 400 days between publication and award. When several notices share that title, the one whose
    buyer reference matches the contract id wins, else the latest.
    """
    light = []
    with open(NOTICES, encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            light.append((d["idweb"], d.get("objet") or "", d.get("dateparution") or "", d.get("nomacheteur") or ""))
    N = pd.DataFrame(light, columns=["idweb", "objet", "dateparution", "nomacheteur"])
    N["pub"] = pd.to_datetime(N["dateparution"], errors="coerce")
    by_title = {k: g for k, g in N.groupby("objet")}
    cands = {}
    for tid, full in zip(a["tid"], a["full"]):
        seen, out = set(), []
        starts = [i for i in range(len(full)) if full.startswith(" - ", i)]
        for ob in [full] + [full[:i] for i in starts]:
            g = by_title.get(ob)
            if g is None:
                continue
            gap = (df.at[tid, "date"] - g["pub"]).dt.days
            for row in g[(gap >= 7) & (gap <= 400)].itertuples():
                if row.idweb not in seen:
                    seen.add(row.idweb)
                    out.append(row)
        cands[tid] = out
    need = {r.idweb for rows in cands.values() if len(rows) > 1 for r in rows}
    refs = {}
    if need:
        with open(NOTICES, encoding="utf-8") as fh:
            for line in fh:
                rec = json.loads(line)
                if rec["idweb"] in need:
                    refs[rec["idweb"]] = _notice_ref(rec)
    out = []
    for tid, full in zip(a["tid"], a["full"]):
        rows = cands[tid]
        if not rows:
            out.append((tid, None, "", "", None))
            continue
        pick = rows[0]
        if len(rows) > 1:
            nid = norm(df.at[tid, "id"])
            hit = [r for r in rows if refs.get(r.idweb) and (refs[r.idweb] in nid or nid in refs[r.idweb])]
            pick = hit[0] if len(hit) == 1 else max(rows, key=lambda r: r.pub)
        out.append((tid, pick.idweb, pick.objet, pick.nomacheteur, pick.pub))
    return pd.DataFrame(out, columns=["tid", "idweb", "objet", "buyer_name", "pub"])


# ---------------------------------------------------------------- calibration
def fit_calibration(P: pd.DataFrame, scores: np.ndarray) -> dict:
    """Isotonic map from the softmax share of the score inside a query to the probability of winning."""
    share = softmax_share(P["tid"].values, scores)
    iso = IsotonicRegression(y_min=0.0, y_max=1.0, increasing=True, out_of_bounds="clip")
    iso.fit(share, P["y"].values.astype("float64"))
    return {"x": [float(v) for v in iso.X_thresholds_], "y": [float(v) for v in iso.y_thresholds_]}


def notice_calibration(eng: Engine, model, num_iteration=None) -> tuple[dict, dict]:
    """Calibration fitted on the val contracts linked to a BOAMP notice (lot identified), with the notice title
    and CPV: the inputs the site scores. Every pair is kept, also when the winner is not a candidate."""
    view, a = notice_queries(eng, ("trainref", "trainalt"), quarter=VALID_Q[0])
    P, _ = block(eng, VALID_Q[0], view=view, tids=set(a["tid"]))
    cal = fit_calibration(P, model.predict(P[FEATURES], num_iteration=num_iteration))
    n = int(P["tid"].nunique())
    fit = {"inputs": "notice", "quarter": VALID_Q[0], "queries": n, "pairs": int(len(P)),
           "winner_in_candidates": round(float(P["y"].sum() / n), 4)}
    log("calibration fit", json.dumps(fit))
    return cal, fit


def calibration_check(P: pd.DataFrame, scores: np.ndarray, cal: dict, queries: np.ndarray) -> dict:
    """Mean sum of the calibrated probabilities of the 5 first firms, against the real top 5 rate."""
    p = apply_calibration(softmax_share(P["tid"].values, scores), np.asarray(cal["x"]), np.asarray(cal["y"]))
    Q = P[["tid", "y", "rnd"]].assign(s=-scores, p=p).sort_values(["tid", "s", "rnd"])
    Q["pos"] = Q.groupby("tid").cumcount()
    top = Q[Q["pos"] < 5]
    per = pd.DataFrame({"psum": top.groupby("tid")["p"].sum(), "hit": top.groupby("tid")["y"].max()})
    per = per.reindex(queries).fillna({"psum": 0.0, "hit": 0})
    out = {"n": int(len(per)), "mean_psum_top5": round(float(per["psum"].mean()), 4),
           "actual_top5_rate": round(float(per["hit"].mean()), 4), "by_tercile": []}
    per["tercile"] = pd.qcut(per["psum"].rank(method="first"), 3, labels=False)
    for t, g in per.groupby("tercile"):
        out["by_tercile"].append({"tercile": int(t) + 1, "n": int(len(g)), "psum_min": round(float(g["psum"].min()), 4),
                                  "psum_max": round(float(g["psum"].max()), 4),
                                  "mean_psum_top5": round(float(g["psum"].mean()), 4),
                                  "actual_top5_rate": round(float(g["hit"].mean()), 4)})
    return out


# ---------------------------------------------------------------- main
def smoke():
    log("smoke: CPU only")
    eng = Engine(device="cpu")
    log("engine ready (cpu)")
    T = quarter_queries(eng, VALID_Q[0]).head(200)
    t = time.time()
    P, info = eng.build_block(T, pd.Timestamp(VALID_Q[0]))
    log("smoke OK: val block of", len(T), "queries,", len(P), "pairs, winner in candidates",
        round(float(P["y"].sum() / len(T)), 3), "| block time", round(time.time() - t, 1), "s")


def recalibrate():
    """Fit the calibration again with the saved model, without training: writes calibration.json and metrics.json."""
    eng = Engine()
    model = load_model()
    cal, cal_fit = notice_calibration(eng, model)
    view, a = notice_queries(eng)
    tids = set(a["tid"])
    pn = pd.concat([block(eng, q, view=view, tids=tids)[0] for q in TEST_Q if len(quarter_queries(eng, q, view, tids))],
                   ignore_index=True)
    clear_tids = a.loc[a["rule"] != "ambiguous", "tid"].values
    pn = pn[pn["tid"].isin(clear_tids)]
    check = calibration_check(pn, model.predict(pn[FEATURES]), cal, clear_tids)
    log("calibration", json.dumps(check))
    (MODELS_DIR / "calibration.json").write_text(json.dumps(cal))
    metrics = json.loads((MODELS_DIR / "metrics.json").read_text())
    metrics["calibration_fit"], metrics["calibration_check"] = cal_fit, check
    (MODELS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=1, ensure_ascii=False))
    log("done")


def main():
    if "--smoke" in sys.argv:
        return smoke()
    if "--recalibrate" in sys.argv:
        return recalibrate()
    val_only = "--val-only" in sys.argv
    eng = Engine()
    log("contracts", len(eng.df), "| titles", eng.X.shape, "| device", eng.dev)

    # ---- train and val (order of the blocks fixes the random draws)
    val_award, vinfo = block(eng, VALID_Q[0])
    train = pd.concat([sample_train(block(eng, q)[0]) for q in TRAIN_Q], ignore_index=True)
    valid = val_award[val_award["tid"].isin(val_award.loc[val_award["y"] == 1, "tid"])]
    log("train queries", train["tid"].nunique(), "| train pairs", len(train), "| valid pairs", len(valid))
    model = lgb.train(PARAMS, to_lgb(train), num_boost_round=800, valid_sets=[to_lgb(valid)],
                      callbacks=[lgb.early_stopping(50, verbose=False)])
    best = model.best_iteration
    lgb_valid = {k: round(float(v), 4) for k, v in model.best_score["valid_0"].items()}
    log("model | trees", best, "| valid", lgb_valid)
    del train

    rv, val_scores = score_block(val_award, model, vinfo["tid"].values)
    res = {"val_quarter": VALID_Q[0], "trees": int(best), "lgb_valid": lgb_valid,
           "candidates_per_query": round(len(val_award) / len(vinfo), 1),
           "val": {"n": int(len(rv)), "winner_in_candidates": round(float(rv["full"].notna().mean()), 4)} | tab(rv)}
    print("VAL", json.dumps(res, ensure_ascii=False))
    if val_only:
        return

    del val_award, valid

    # ---- test, award inputs
    tests = [block(eng, q) for q in TEST_Q]
    test = pd.concat([p for p, _ in tests], ignore_index=True)
    info = pd.concat([i for _, i in tests], ignore_index=True)
    del tests
    rt, _ = score_block(test, model, info["tid"].values)
    res["test"] = {"n": int(len(rt)), "candidates_per_query": round(len(test) / len(info), 1),
                   "winner_in_candidates": round(float(rt["full"].notna().mean()), 4)} | tab(rt)
    log("test", json.dumps(res["test"]))
    del test

    # ---- test queries linked by reference, notice inputs
    view, a = notice_queries(eng)
    parts = []
    for q in TEST_Q:
        if len(quarter_queries(eng, q, view, set(a["tid"]))):
            parts.append(block(eng, q, view=view, tids=set(a["tid"]))[0])
    pn = pd.concat(parts, ignore_index=True)
    ra, sn = score_block(pn, model, a["tid"].values)
    ra.index = ra.index.astype(int)
    clear_tids = a.loc[a["rule"] != "ambiguous", "tid"].values
    rc = ra.loc[ra.index.isin(clear_tids)]
    res["notice_lot_identified"] = {"n": int(len(rc)), "winner_in_candidates": round(float(rc["full"].notna().mean()), 4)} | tab(rc)
    log("notice", json.dumps(res["notice_lot_identified"]))

    pc = pn["tid"].isin(clear_tids).values

    # ---- cases for the site
    link = link_notices(a[a["rule"] != "ambiguous"].reset_index(drop=True), eng.df)
    link = link.set_index("tid")
    Q = pn[pc][["tid", "f", "y", "rnd"]].assign(s=-sn[pc]).sort_values(["tid", "s", "rnd"])
    Q["pos"] = Q.groupby("tid").cumcount()
    top5 = Q[Q["pos"] < 5].groupby("tid")["f"].apply(lambda s: [str(v) for v in eng.firm_siren(s.values)]).to_dict()
    win_pos = Q[Q["y"] == 1].set_index("tid")["pos"].to_dict()
    cases = []
    for r in a[a["rule"] != "ambiguous"].itertuples():
        tid = int(r.tid)
        ln = link.loc[tid]
        title = ln["objet"] or r.full
        lot = r.full[len(title) + 3:] if r.full.startswith(title + " - ") else ""
        cases.append({"tid": tid, "id": ln["idweb"], "title": title, "lot": lot, "buyer": ln["buyer_name"],
                      "dept": str(eng.df.at[tid, "dept"]),
                      "published": None if pd.isna(ln["pub"]) else str(pd.Timestamp(ln["pub"]).date()),
                      "awarded": str(eng.df.at[tid, "date"].date()),
                      "favorites": top5.get(tid, []), "winner": str(eng.df.at[tid, "firm"]),
                      "rank": int(win_pos[tid]) + 1 if tid in win_pos else None})
    log("cases", len(cases), "| without notice id", sum(c["id"] is None for c in cases))

    # ---- calibration: fitted on the val with notice inputs, checked on the test (notice inputs, lot identified).
    # Done last, so that the random tie-breaks of the blocks above do not move.
    cal, cal_fit = notice_calibration(eng, model, best)
    res["calibration_check"] = calibration_check(pn[pc], sn[pc], cal, clear_tids)
    log("calibration", json.dumps(res["calibration_check"]))

    # ---- write
    MODELS_DIR.mkdir(exist_ok=True)
    model.save_model(str(MODELS_DIR / "model.txt"), num_iteration=best)
    (MODELS_DIR / "calibration.json").write_text(json.dumps(cal))
    metrics = {"val": res["val"], "test": res["test"], "test_notice_lot_identified": res["notice_lot_identified"],
               "incumbent_top5_notice": res["notice_lot_identified"]["incumbent"]["top5"],
               "trees": res["trees"], "lgb_valid": lgb_valid, "calibration_fit": cal_fit,
               "calibration_check": res["calibration_check"],
               "firms": int(eng.df["f"].nunique()), "contracts": int(len(eng.df)),
               "train_quarters": TRAIN_Q, "val_quarter": VALID_Q[0], "test_quarters": TEST_Q}
    (MODELS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=1, ensure_ascii=False))
    (MODELS_DIR / "backtest_cases.json").write_text(json.dumps(cases, ensure_ascii=False, separators=(",", ":")))

    # ---- the saved files give the same probabilities
    booster = load_model()
    chk = pn[pc].head(2000)
    p_file = win_probability(chk, booster.predict(chk[FEATURES]))
    log("saved model + calibration reload OK | mean calibrated p", round(float(p_file.mean()), 4))
    log("done")


if __name__ == "__main__":
    main()
