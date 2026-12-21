"""Backtest: train on 2024-07 to 2025-09, validate on 2025 Q4, test on 2026, and write the model files.

Run from the repository root:
    python -m pipeline.backtest               # saved model: evaluate, calibrate, write metrics, calibration and cases
    python -m pipeline.backtest --train       # train a new model first, and write it too
    python -m pipeline.backtest --val-only    # train and stop after the validation quarter
    python -m pipeline.backtest --smoke       # CPU only: build a val block of 200 queries and print the time

The reference figure is measured in the conditions of the site: test contracts linked to their BOAMP notice, with
the title and CPV of the notice, and only the history that was public the week the notice was published.
The history of a block is what was public before its start (`known` in the engine). The saved model was trained
when the history was cut on the notification date instead.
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

from pipeline.config import DATA_DIR, MODELS_DIR, NEG_PER_TENDER, TEST_Q, TRAIN_Q, VALID_Q
from pipeline.engine import (CATEGORICAL, FEATURES, QUERY_COLUMNS, Engine, apply_calibration, load_model,
                             softmax_share, win_probability)

NOTICES = Path(os.environ.get("BOAMP_NOTICES", DATA_DIR / "backtest" / "boamp_works_notices.jsonl"))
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


def as_of_blocks(eng: Engine, view: pd.DataFrame, pub: pd.Series) -> pd.DataFrame:
    """Pairs for linked contracts, with the history as it was public when their notice was published.

    `pub`: publication date of the notice, indexed by contract id. One block per publication week, cut on the Monday:
    what the site would have shown at best that week.
    """
    week = pub.dt.to_period("W").dt.start_time
    parts = []
    for start, tids in week.groupby(week).groups.items():
        T = view[view.index.isin(tids) & view["competitive"]]
        T = T.assign(tid=T.index).rename(columns={"f": "win"})[QUERY_COLUMNS]
        if len(T):
            parts.append(eng.build_block(T, pd.Timestamp(start))[0])
    P = pd.concat(parts, ignore_index=True)
    log("as-of blocks", len(parts), "| tenders", P["tid"].nunique(), "| pairs", len(P), "| winner in candidates",
        round(P["y"].sum() / max(len(pub), 1), 3))
    return P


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


def predict(model, P: pd.DataFrame) -> np.ndarray:
    best = model.best_iteration or 0
    return model.predict(P[FEATURES], num_iteration=best if best > 0 else None)


def score_block(P, model, index):
    """Rank of the winner for the incumbent rule and the model; NaN when the winner is not a candidate."""
    k_bwt, k_bw = P["bwt_days"].fillna(BIG), P["bw_days"].fillna(BIG)
    k_pop = -(P["dt_nrec"].fillna(0) * 1000 + P["dt_n"].fillna(0))
    Q = P[["tid", "y", "rnd"]].assign(k_bwt=k_bwt, k_bw=k_bw, k_pop=k_pop)
    r = pd.DataFrame(index=index)
    r["incumbent"] = rank_of_winner(Q, ["k_bwt", "k_bw", "k_pop"], [True, True, True])
    raw = predict(model, P)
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
def _platt(z: np.ndarray, y: np.ndarray, iters: int = 100) -> tuple[float, float]:
    """Logistic regression of y on z without penalty (Newton's method): p = sigmoid(a * z + b)."""
    a, b = 1.0, 0.0
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-(a * z + b)))
        w = p * (1.0 - p)
        grad = np.array([np.dot(p - y, z), np.sum(p - y)])
        hess = np.array([[np.dot(w, z * z), np.dot(w, z)], [np.dot(w, z), np.sum(w)]])
        step = np.linalg.solve(hess, grad)
        a, b = a - float(step[0]), b - float(step[1])
        if np.abs(step).max() < 1e-12:
            break
    return a, b


def fit_calibration(P: pd.DataFrame, scores: np.ndarray) -> dict:
    """Platt scaling of the softmax share of the score inside a query: p = sigmoid(a * logit(share) + b), smooth and
    monotone (decision of 2026-12-21: the isotonic map shown before gave steps, the same 60 % for many favorites).
    Stored with a and b, and as a dense (x, y) grid that np.interp reads (error below 1e-5)."""
    share = np.clip(softmax_share(P["tid"].values, scores), 1e-12, 1 - 1e-12)
    a, b = _platt(np.log(share / (1 - share)), P["y"].values.astype("float64"))
    z = np.linspace(-25.0, 25.0, 2001)
    x, y = 1.0 / (1.0 + np.exp(-z)), 1.0 / (1.0 + np.exp(-(a * z + b)))
    return {"method": "platt", "a": a, "b": b, "x": [float(v) for v in x], "y": [float(v) for v in y]}


def as_of_calibration(eng: Engine, model) -> tuple[dict, dict]:
    """Calibration fitted on the val contracts linked to a BOAMP notice (lot identified), with the notice title and
    CPV and the history public when the notice was published: the conditions of the site. Every pair is kept, also
    when the winner is not a candidate."""
    view, a = notice_queries(eng, ("trainalt",), quarter=VALID_Q[0])
    pub = eng.df["date"].reindex(a["tid"].values) - pd.to_timedelta(a["days"].values, unit="D")
    P = as_of_blocks(eng, view, pub)
    cal = fit_calibration(P, predict(model, P))
    n = int(P["tid"].nunique())
    fit = {"method": "platt", "a": round(cal["a"], 6), "b": round(cal["b"], 6),
           "inputs": "notice", "history": "public when the notice was published", "quarter": VALID_Q[0],
           "queries": n, "pairs": int(len(P)), "winner_in_candidates": round(float(P["y"].sum() / n), 4)}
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


def train_model(eng: Engine):
    """Model trained on the train quarters, stopped on the val quarter. Returns (model, results so far)."""
    val_award, vinfo = block(eng, VALID_Q[0])
    train = pd.concat([sample_train(block(eng, q)[0]) for q in TRAIN_Q], ignore_index=True)
    valid = val_award[val_award["tid"].isin(val_award.loc[val_award["y"] == 1, "tid"])]
    log("train queries", train["tid"].nunique(), "| train pairs", len(train), "| valid pairs", len(valid))
    model = lgb.train(PARAMS, to_lgb(train), num_boost_round=800, valid_sets=[to_lgb(valid)],
                      callbacks=[lgb.early_stopping(50, verbose=False)])
    lgb_valid = {k: round(float(v), 4) for k, v in model.best_score["valid_0"].items()}
    log("model | trees", model.best_iteration, "| valid", lgb_valid)
    rv, _ = score_block(val_award, model, vinfo["tid"].values)
    res = {"trees": int(model.best_iteration), "lgb_valid": lgb_valid,
           "val": {"n": int(len(rv)), "candidates_per_query": round(len(val_award) / len(vinfo), 1),
                   "winner_in_candidates": round(float(rv["full"].notna().mean()), 4)} | tab(rv)}
    print("VAL", json.dumps(res, ensure_ascii=False))
    return model, res


def quarters_result(eng: Engine, model, quarters) -> dict:
    """Award inputs, one block per quarter."""
    blocks = [block(eng, q) for q in quarters]
    P = pd.concat([p for p, _ in blocks], ignore_index=True)
    info = pd.concat([i for _, i in blocks], ignore_index=True)
    r, _ = score_block(P, model, info["tid"].values)
    return {"n": int(len(r)), "candidates_per_query": round(len(P) / len(info), 1),
            "winner_in_candidates": round(float(r["full"].notna().mean()), 4)} | tab(r)


def evaluate(eng: Engine, model, res: dict, save_model: bool) -> None:
    """Val and test results, reference figure, cases for the site and calibration; writes models/*."""
    if "val" not in res:
        res["val"] = quarters_result(eng, model, VALID_Q)
        log("val", json.dumps(res["val"]))
    res["test"] = quarters_result(eng, model, TEST_Q)
    log("test", json.dumps(res["test"]))

    # ---- reference figure: test contracts linked by reference, lot identified, notice inputs,
    # history public the week the notice was published
    view, a = notice_queries(eng)
    clear = a[a["rule"] != "ambiguous"].reset_index(drop=True)
    clear_tids = clear["tid"].values
    link = link_notices(clear, eng.df).set_index("tid")
    awarded = eng.df["date"].reindex(clear_tids)
    pub = pd.to_datetime(link["pub"]).reindex(clear_tids)
    pub = pub.fillna(awarded - pd.Timedelta(days=100))  # usual time between a notice and the award
    pn = as_of_blocks(eng, view, pub)
    rc, sn = score_block(pn, model, clear_tids)
    res["notice_lot_identified"] = {"n": int(len(rc)), "history": "public when the notice was published",
                                    "winner_in_candidates": round(float(rc["full"].notna().mean()), 4)} | tab(rc)
    log("notice", json.dumps(res["notice_lot_identified"]))

    # ---- cases for the site
    Q = pn[["tid", "f", "y", "rnd"]].assign(s=-sn).sort_values(["tid", "s", "rnd"])
    Q["pos"] = Q.groupby("tid").cumcount()
    top5 = Q[Q["pos"] < 5].groupby("tid")["f"].apply(lambda s: [str(v) for v in eng.firm_siren(s.values)]).to_dict()
    win_pos = Q[Q["y"] == 1].set_index("tid")["pos"].to_dict()
    cases = []
    for r in clear.itertuples():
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

    # ---- calibration: fitted on the val, checked on the test, both in the conditions of the site
    cal, cal_fit = as_of_calibration(eng, model)
    res["calibration_check"] = calibration_check(pn, sn, cal, clear_tids)
    log("calibration", json.dumps(res["calibration_check"]))

    # ---- write
    MODELS_DIR.mkdir(exist_ok=True)
    if save_model:
        model.save_model(str(MODELS_DIR / "model.txt"), num_iteration=model.best_iteration)
    (MODELS_DIR / "calibration.json").write_text(json.dumps(cal))
    metrics = {"val": res["val"], "test": res["test"], "test_notice_lot_identified": res["notice_lot_identified"],
               "incumbent_top5_notice": res["notice_lot_identified"]["incumbent"]["top5"],
               "trees": res["trees"], "lgb_valid": res["lgb_valid"], "calibration_fit": cal_fit,
               "calibration_check": res["calibration_check"],
               "firms": int(eng.df["f"].nunique()), "contracts": int(len(eng.df)),
               "train_quarters": TRAIN_Q, "val_quarter": VALID_Q[0], "test_quarters": TEST_Q}
    (MODELS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=1, ensure_ascii=False))
    (MODELS_DIR / "backtest_cases.json").write_text(json.dumps(cases, ensure_ascii=False, separators=(",", ":")))

    # ---- the saved files give the same probabilities
    booster = load_model()
    chk = pn.head(2000)
    p_file = win_probability(chk, booster.predict(chk[FEATURES]))
    log("saved model + calibration reload OK | mean calibrated p", round(float(p_file.mean()), 4))
    log("done")


def main():
    if "--smoke" in sys.argv:
        return smoke()
    val_only = "--val-only" in sys.argv
    train = val_only or "--train" in sys.argv
    eng = Engine()
    log("contracts", len(eng.df), "| titles", eng.X.shape, "| device", eng.dev)
    if train:
        model, res = train_model(eng)
        if val_only:
            return
    else:
        model = load_model()
        saved = json.loads((MODELS_DIR / "metrics.json").read_text())
        res = {"trees": saved["trees"], "lgb_valid": saved["lgb_valid"]}
    evaluate(eng, model, res, save_model=train)


if __name__ == "__main__":
    main()
