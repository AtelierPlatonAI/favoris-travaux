"""Nightly job: favorites for the open works tenders of BOAMP, written as the JSON files read by the site.

Run:   python -m pipeline.live --data-dir <dir> --out <dir> [--today YYYY-MM-DD] [--max-name-requests N]
Check: python -m pipeline.live --check <out dir>

Files read in the data directory: works.parquet, titles.parquet, title_emb.npy.
Files kept in the data directory between runs: names.json (company names), buyers.parquet (buyer name to SIREN),
predictions.parquet (archive of the forecasts, one per notice and lot, made the first time the notice is seen).
"""
import argparse
import datetime
import gzip
import html
import http.client
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import boamp, buyers, names
from pipeline.config import MODELS_DIR, REGION_OF
from pipeline.departments import DEPARTMENTS

TOP_SHOWN = 5          # favorites shown on the site
TOP_ARCHIVED = 10      # ranks kept in the predictions archive
N_EVIDENCE = 2
EVIDENCE_TITLE_MAX = 160
FIRM_BYTES_LIMIT = 400e6  # size of firm/ from which `check` prints a warning (GitHub Pages: 1 GB for the site)
EVIDENCE_POOL = 8      # nearest contracts looked at before removing repeated titles
DEFAULT_NAME_REQUESTS = 4000
MAX_NOTICES_AGE = 3   # days: older saved notices are not used when BOAMP does not answer
SUM_TOLERANCE = 2e-4   # `confidence` is the sum of five `p` rounded to 4 decimals

STEPS: dict[str, float] = {}


class step:
    """Context manager that logs and records the duration of a step."""

    def __init__(self, name: str):
        self.name = name

    def __enter__(self):
        self.t0 = time.monotonic()
        print(f"[{self.name}] ...", flush=True)

    def __exit__(self, *exc):
        STEPS[self.name] = time.monotonic() - self.t0
        print(f"[{self.name}] {STEPS[self.name]:.1f}s", flush=True)


# ---------------------------------------------------------------------------------------------------------------
# Open lots

def load_open_lots(today: datetime.date, notices_path: Path, data_dir: Path, stats: dict) -> pd.DataFrame:
    """Open lots with a buyer SIREN, either given in the notice or found from the buyer name and department."""
    lots = boamp.parse_notices(notices_path, keep_without_siret=True)
    stats["notices_parsed"] = lots["idweb"].nunique()
    stats["lots_parsed"] = len(lots)
    no_siret = lots["buyer_siren"] == ""
    stats["notices_without_siret"] = lots.loc[no_siret, "idweb"].nunique()

    table = buyers.load_table(data_dir / "buyers.parquet")
    stats["buyers_table_rows_before"] = len(table)
    table = buyers.update_table(table, lots)
    found = buyers.resolve(table, lots.loc[no_siret, "buyer_name"], lots.loc[no_siret, "dept"])
    lots.loc[no_siret, "buyer_siren"] = found
    lots["buyer_from_table"] = False
    lots.loc[no_siret, "buyer_from_table"] = found != ""
    stats["notices_recovered"] = lots.loc[lots["buyer_from_table"], "idweb"].nunique()
    stats["buyers_table"] = table

    # A deadline earlier today is already closed: the download filter only looks at the day
    now = pd.Timestamp(today, tz="UTC") if today != datetime.date.today() else pd.Timestamp.now(tz="UTC")
    deadline = pd.to_datetime(lots["deadline"], utc=True, errors="coerce")
    # A deadline more than two years ahead is a typing error of the buyer (year 3025)
    still_open = (deadline >= now) & (deadline <= now + pd.Timedelta(days=730))
    stats["notices_already_closed"] = lots.loc[~still_open, "idweb"].nunique()
    keep = (lots["buyer_siren"] != "") & (lots["dept"] != "NA") & still_open
    stats["notices_dropped_no_buyer"] = lots.loc[lots["buyer_siren"] == "", "idweb"].nunique()
    stats["notices_dropped_dept_na"] = lots.loc[(lots["buyer_siren"] != "") & (lots["dept"] == "NA"), "idweb"].nunique()
    lots = lots[keep].sort_values(["idweb", "lot_n"]).reset_index(drop=True)
    lots["qid"] = np.arange(len(lots))
    return lots


def refine_departments(lots: pd.DataFrame, hist: pd.DataFrame) -> int:
    """When a notice lists several departments and the buyer postal code does not decide, take the listed
    department where the buyer has most past contracts. Returns the number of notices changed."""
    unsure = lots[~lots["dept_sure"]].drop_duplicates("idweb")
    if unsure.empty:
        return 0
    counts = hist[hist["buyer"].isin(unsure["buyer_siren"])].groupby(["buyer", "dept"]).size()
    changed = 0
    for row in unsure.itertuples():
        best = max(row.dept_codes, key=lambda c: counts.get((row.buyer_siren, c), 0), default=row.dept)
        if counts.get((row.buyer_siren, best), 0) > 0 and best != row.dept:
            lots.loc[lots["idweb"] == row.idweb, "dept"] = best
            changed += 1
    return changed


# ---------------------------------------------------------------------------------------------------------------
# Scoring

def score_lots(eng, lots: pd.DataFrame, today: datetime.date):
    """Candidates, scores and calibrated probabilities. Returns (T, P) with P sorted by tid, score descending."""
    from pipeline.engine import FEATURES, load_model, win_probability

    rows = pd.DataFrame({"qid": lots["qid"], "buyer": lots["buyer_siren"], "dept": lots["dept"], "cpv": lots["cpv"],
                         "proc": lots["proc"], "title": lots["text"]})
    with step("embed queries"):
        T = eng.make_queries(rows)
    with step("candidates and features"):
        P, _ = eng.build_block(T, start=pd.Timestamp(today))
    with step("model scores"):
        model = load_model(MODELS_DIR)
        P["score"] = model.predict(P[FEATURES])
        P["p"] = win_probability(P, P["score"].values, MODELS_DIR)
    P = P.sort_values(["tid", "score", "rnd"], ascending=[True, False, True], ignore_index=True)
    P["rank"] = P.groupby("tid").cumcount() + 1
    return T, P


# ---------------------------------------------------------------------------------------------------------------
# Evidence: past contracts of a favorite that look like the tender

# "Lot 3 : ", "Lot n°3 - ", "03 : ", "2) " at the start of a lot title
_LOT_PREFIX = re.compile(r"^\s*(?:lot\s*(?:n\s*[°ºo]?\s*|num[ée]ro\s*)?(\d{1,3})\b|(\d{1,3})(?=\s*[:)\-.]))"
                         r"\s*[:)\-.\u2013\u2014]?\s*", re.IGNORECASE)


def _lot_display(title, n: int) -> str:
    """Lot title for the site: without the lot number already shown beside it, without a repeated half."""
    t = _clean_title(title)
    m = _LOT_PREFIX.match(t)
    if m and n > 0 and int(m.group(1) or m.group(2)) == n and t[m.end():].strip():
        t = t[m.end():].strip()
    m = re.fullmatch(r"(.+?)\s*[.:]\s+(.+)", t)
    if m and m.group(1).strip().lower() == m.group(2).strip().lower():
        t = m.group(1).strip()
    return t


def _clean_title(title) -> str:
    """Contract title for display: HTML tags and entities left in the source data removed, literal "\\n" and long
    dashes of the source data replaced, spaces collapsed."""
    text = html.unescape(re.sub(r"<[^>]*>", " ", str(title))).replace("\\n", " ")
    return " ".join(re.sub(r"[\u2013\u2014]", "-", text).split())


def build_evidence(eng, favs: pd.DataFrame, T: pd.DataFrame, today: datetime.date) -> dict:
    """{(tid, f): [{"title", "year", "same_buyer"}]}: the 2 closest past contracts of the firm.

    Looked up among the firm's contracts of the region of the query, among all its contracts when there is none.
    Batched by firm: one matrix product per firm for all the queries that list it.
    """
    import torch

    df = eng.df
    hist = np.flatnonzero((df["known"] < pd.Timestamp(today)).values)  # public before the run day, as the model
    h_f, h_r = df["f"].values[hist], df["r"].values[hist]
    h_b, h_tid, h_year = df["b"].values[hist], df["title_id"].values[hist], df["date"].dt.year.values[hist]
    by_firm = pd.Series(np.arange(len(hist))).groupby(h_f).indices
    titles = eng.titles["title"].values
    q = T.set_index("tid")
    out = {}
    for f, pos in favs.groupby("f").indices.items():
        ci = by_firm.get(f)
        if ci is None:
            continue
        tids = favs["tid"].values[pos]
        qt = q.loc[tids]
        Eq = eng.E[torch.as_tensor(np.array(qt["title_id"].values), device=eng.E.device)].float().cpu().numpy()
        Eh = eng.E[torch.as_tensor(np.array(h_tid[ci]), device=eng.E.device)].float().cpu().numpy()
        S = Eq @ Eh.T
        same_region = h_r[ci][None, :] == qt["r"].values[:, None]
        use_region = same_region.any(axis=1)[:, None]
        S = np.where(same_region | ~use_region, S, -np.inf)
        k = min(EVIDENCE_POOL, S.shape[1])
        pool = np.argpartition(-S, k - 1, axis=1)[:, :k]
        for row, tid in enumerate(tids):
            cand = pool[row][np.argsort(-S[row, pool[row]])]
            picked, seen = [], set()
            for c in cand:
                if not np.isfinite(S[row, c]):
                    continue
                title = _clean_title(titles[h_tid[ci][c]])
                if title.lower() in seen:
                    continue
                seen.add(title.lower())
                picked.append({"title": title[:EVIDENCE_TITLE_MAX], "year": int(h_year[ci][c]),
                               "same_buyer": bool(h_b[ci][c] == qt["b"].values[row])})
                if len(picked) == N_EVIDENCE:
                    break
            out[(int(tid), int(f))] = picked
    return out


# ---------------------------------------------------------------------------------------------------------------
# Names

def resolve_names(favorite_sirens: list, other_sirens: list, data_dir: Path, max_requests: int) -> dict:
    """Names of the SIREN, with at most `max_requests` new API requests, favorites of the open tenders first."""
    cache_path = data_dir / "names.json"
    cache = names._load(cache_path)
    ordered = list(dict.fromkeys(list(favorite_sirens) + list(other_sirens)))
    missing = [s for s in ordered if s not in cache]
    wanted = [s for s in ordered if s in cache] + missing[:max(0, max_requests)]
    resolved = names.resolve(wanted, cache_path)
    print(f"names: {len(ordered)} SIREN, {len(ordered) - len(missing)} in the cache, {min(len(missing), max_requests)} "
          f"requested, {len(missing) - min(len(missing), max_requests)} left for a later night")
    return resolved


def display_name(resolved: dict, siren: str) -> str:
    return names.clean(resolved.get(siren) or "") or f"SIREN {siren}"


def build_buyer_names(resolved: dict, table: pd.DataFrame) -> dict:
    """Buyer SIREN to display name: the name of the names cache, else the most frequent name of the buyers table."""
    best = table.sort_values(["n", "name"], ascending=[False, True]).drop_duplicates("siren")
    out = dict(zip(best["siren"], best["name"]))
    for siren, raw in resolved.items():
        if names.is_hidden(raw):
            out[siren] = ""
        elif names.clean(raw):
            out[siren] = names.clean(raw)
    return out


def frequency_order(series: pd.Series) -> list:
    return series.value_counts().index.tolist()


# ---------------------------------------------------------------------------------------------------------------
# JSON files

def _count(x):
    """Integer count, or None when absent or zero."""
    return None if pd.isna(x) or x <= 0 else int(x)


def reasons_of(row, today: datetime.date) -> dict:
    last_year = None
    if _count(row.bw_n) is not None and not pd.isna(row.bw_days):
        last_year = (pd.Timestamp(today) - pd.Timedelta(days=float(row.bw_days))).year
    return {"buyer_wins": _count(row.bw_n), "buyer_last_year": last_year, "dept_trade_wins": _count(row.dt_n),
            "similar_wins": _count(row.knn_cnt), "total_wins": _count(row.f_n)}


def build_tenders(lots: pd.DataFrame, top: pd.DataFrame, evidence: dict, resolved: dict, known_buyers: set,
                  today: datetime.date) -> list:
    """The tender records of the department files (all France), sorted by deadline."""
    fav_by_tid = {}
    for row in top.itertuples(index=False):
        if row.rank > TOP_SHOWN:
            continue
        fav_by_tid.setdefault(int(row.tid), []).append({
            "siren": row.siren, "name": display_name(resolved, row.siren), "p": round(float(row.p), 4),
            "reasons": reasons_of(row, today), "evidence": evidence.get((int(row.tid), int(row.f)), [])})
    tenders = []
    for idweb, g in lots.groupby("idweb", sort=False):
        first = g.iloc[0]
        lot_list = []
        for r in g.itertuples(index=False):
            favs = fav_by_tid.get(int(r.qid), [])
            conf = round(min(1.0, sum(f["p"] for f in favs)), 4)
            lot_list.append({"n": int(r.lot_n), "title": _lot_display(r.lot_title, int(r.lot_n)), "cpv": r.cpv, "confidence": conf,
                             "favorites": favs})
        tenders.append({"id": idweb, "dept": first["dept"], "title": _clean_title(first["title"]), "buyer": first["buyer_name"],
                        "buyer_siren": first["buyer_siren"], "published": first["published"],
                        "deadline": first["deadline"], "url": first["url"], "procedure": first["procedure"],
                        "trades": [str(t) for t in first["trades"]],
                        "buyer_known": first["buyer_siren"] in known_buyers, "lots": lot_list})
    tenders.sort(key=lambda t: (t["deadline"], t["id"]))
    return tenders


def build_meta(tenders: list, eng, today: datetime.date) -> dict:
    metrics = json.loads((MODELS_DIR / "metrics.json").read_text(encoding="utf-8"))
    ident = metrics["test_notice_lot_identified"]
    hist = eng.df[eng.df["date"] < pd.Timestamp(today)]
    past = eng.df["date"][eng.df["date"] <= pd.Timestamp(today)]  # last notification date that is not in the future
    per_dept: dict = {}
    for t in tenders:
        d = per_dept.setdefault(t["dept"], {"tenders": 0, "lots": 0})
        d["tenders"] += 1
        d["lots"] += len(t["lots"])
    return {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "history_until": past.max().date().isoformat(),
        "open_tenders": len(tenders), "open_lots": sum(len(t["lots"]) for t in tenders),
        "departments": [{"code": c, "name": DEPARTMENTS[c], **per_dept[c]} for c in sorted(per_dept)],
        "model": {"test_queries": ident["n"], "test_period": "2026", "top1": round(ident["full"]["top1"], 4),
                  "top5": round(ident["full"]["top5"], 4), "top10": round(ident["full"]["top10"], 4),
                  "incumbent_top5": round(metrics["incumbent_top5_notice"], 4),
                  "recall": round(metrics["test_notice_lot_identified"]["winner_in_candidates"], 4),
                  "firms": int(hist["firm"].nunique()), "contracts": int(len(hist))},
    }


def load_cases() -> list:
    return json.loads((MODELS_DIR / "backtest_cases.json").read_text(encoding="utf-8"))


def build_scoreboard(cases: list, resolved: dict) -> dict:
    metrics = json.loads((MODELS_DIR / "metrics.json").read_text(encoding="utf-8"))
    ident = metrics["test_notice_lot_identified"]

    def firm(siren):
        return {"siren": siren, "name": display_name(resolved, siren)}

    out = [{"id": c["id"], "title": _clean_title(c["title"]), "lot": _clean_title(c["lot"]),
            "buyer": _clean_title(c["buyer"]), "dept": c["dept"],
            "published": c["published"], "awarded": c["awarded"], "favorites": [firm(s) for s in c["favorites"][:5]],
            "winner": firm(c["winner"]), "rank": c["rank"]} for c in cases]
    out.sort(key=lambda c: c["awarded"], reverse=True)
    return {"summary": {"n": ident["n"], "top1": round(ident["full"]["top1"], 4), "top5": round(ident["full"]["top5"], 4),
                        "top10": round(ident["full"]["top10"], 4),
                        "incumbent_top5": round(metrics["incumbent_top5_notice"], 4), "period": "2026"},
            "cases": out}


def dump(obj, path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def write_outputs(out: Path, meta: dict, tenders: list, scoreboard: dict, extra=None) -> int:
    """Write everything in a temporary directory next to `out`, then swap it in. Returns the total size in bytes.

    `extra(tmp) -> int`, when given, writes more files in the temporary directory (the firm pages) before the check
    and returns their size in bytes."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=out.name + ".tmp-", dir=out.parent))
    os.chmod(tmp, 0o755)  # mkdtemp creates it private
    try:
        size = dump(meta, tmp / "meta.json")
        size += dump([{"id": t["id"], "dept": t["dept"], "title": t["title"], "buyer": t["buyer"],
                       "deadline": t["deadline"], "lots": len(t["lots"])} for t in tenders], tmp / "tenders.json")
        for d in meta["departments"]:
            size += dump({"code": d["code"], "name": d["name"],
                          "tenders": [t for t in tenders if t["dept"] == d["code"]]}, tmp / "dept" / f"{d['code']}.json")
        size += dump(scoreboard, tmp / "scoreboard.json")
        if extra is not None:
            size += extra(tmp)
        check(tmp)
        old = None
        if out.exists():
            old = out.with_name(out.name + f".old-{os.getpid()}")
            out.replace(old)
        tmp.replace(out)
        if old is not None:
            shutil.rmtree(old, ignore_errors=True)
        return size
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


# ---------------------------------------------------------------------------------------------------------------
# Archive of the forecasts

def update_archive(path: Path, lots: pd.DataFrame, top: pd.DataFrame, today: datetime.date) -> tuple[int, int]:
    """Append the forecasts of the (notice, lot) pairs that were never archived. Returns (new pairs, total rows)."""
    path = Path(path)
    cols = ["run_date", "idweb", "lot_n", "text", "buyer_siren", "dept", "cpv", "rank", "siren", "p"]
    old = pd.read_parquet(path) if path.exists() else None
    seen = set(zip(old["idweb"], old["lot_n"])) if old is not None else set()
    meta = lots[["qid", "idweb", "lot_n", "text", "buyer_siren", "dept", "cpv"]]
    rows = top[top["rank"] <= TOP_ARCHIVED][["tid", "rank", "siren", "p"]].merge(meta, left_on="tid", right_on="qid")
    rows["run_date"] = today.isoformat()
    rows["p"] = rows["p"].astype("float64").round(6)
    rows["rank"] = rows["rank"].astype("int64")
    rows["lot_n"] = rows["lot_n"].astype("int64")
    is_new = [(i, n) not in seen for i, n in zip(rows["idweb"], rows["lot_n"])]
    new = rows[is_new][cols].sort_values(["idweb", "lot_n", "rank"])
    total = pd.concat([old, new], ignore_index=True) if old is not None else new
    tmp = path.with_name(path.name + ".tmp")
    total.to_parquet(tmp, index=False)
    tmp.replace(path)
    return new[["idweb", "lot_n"]].drop_duplicates().shape[0], len(total)


# ---------------------------------------------------------------------------------------------------------------
# Check against the contract

def check_firms(d: Path, tender_ids: set, err) -> int:
    """Validate firms.json and firm/<siren>.json against CONTRACT.md. Returns the number of firm files."""
    from pipeline.affinity import MAX_LOTS, MIN_TRADE
    from pipeline.firms import valid_siren

    def is_int(x):
        return isinstance(x, int) and not isinstance(x, bool)

    def is_num(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool)

    def is_str(x):
        return isinstance(x, str)

    def listed(obj, key, limit, keys):
        """True when obj[key] is a list of at most `limit` dicts with the given keys and types."""
        items = obj.get(key) if isinstance(obj, dict) else None
        return isinstance(items, list) and len(items) <= limit and all(
            isinstance(x, dict) and all(k in x and ok(x[k]) for k, ok in keys.items()) for x in items)

    try:
        index = json.loads((d / "firms.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        err(f"firms.json: cannot read ({exc})")
        return 0
    fields = ["siren", "name", "dept", "wins", "top10", "top1", "match"]
    rows = index.get("rows") if isinstance(index, dict) else None
    if not isinstance(rows, list) or index.get("fields") != fields or not is_str(index.get("generated_at")):
        err("firms.json: bad generated_at, fields or rows")
        return 0
    types = [is_str, is_str, is_str, is_int, is_int, is_int, is_int]
    if not all(isinstance(r, list) and len(r) == len(fields) and all(ok(v) for ok, v in zip(types, r)) for r in rows):
        err("firms.json: a row has the wrong length or types")
    wins = [r[3] for r in rows if len(r) == len(fields)]
    if wins != sorted(wins, reverse=True):
        err("firms.json: rows not sorted by wins descending")
    listed_sirens = {r[0] for r in rows if r}
    if len(listed_sirens) != len(rows):
        err("firms.json: duplicate siren")

    seen_firm, hidden, rivals, match_totals, n_files, n_bytes = set(), set(), set(), {}, 0, 0
    for path in sorted((d / "firm").glob("*.json")) if (d / "firm").is_dir() else []:
        n_files += 1
        n_bytes += path.stat().st_size
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            err(f"firm/{path.name}: cannot read ({exc})")
            continue
        where = f"firm/{path.name}"
        prof, op = doc.get("profile"), doc.get("open")
        if (doc.get("siren") != path.stem or not is_str(doc.get("name")) or not isinstance(doc.get("hidden"), bool)
                or not is_str(doc.get("generated_at")) or not is_str(doc.get("history_until"))
                or not isinstance(prof, dict) or not isinstance(op, dict)
                or not isinstance(doc.get("competitors"), list)):
            err(f"{where}: bad siren, name, hidden, dates, profile, open or competitors")
            continue
        seen_firm.add(path.stem)
        if doc["hidden"] or not valid_siren(path.stem):
            hidden.add(path.stem)
            err(f"{where}: excluded firm (not diffusible or not a real SIREN) with a page")
        for key in ("wins", "wins_24m"):
            if not is_int(prof.get(key)):
                err(f"{where}: profile.{key} missing or not an integer")
        if not (is_str(prof.get("first")) and is_str(prof.get("last")) and is_str(prof.get("main_dept"))):
            err(f"{where}: profile first, last or main_dept missing")
        if not (prof.get("amount_median") is None or is_int(prof.get("amount_median"))):
            err(f"{where}: profile.amount_median")
        if not listed(prof, "years", 99, {"year": is_int, "wins": is_int}):
            err(f"{where}: profile.years")
        if not listed(prof, "depts", 999, {"code": is_str, "wins": is_int}):
            err(f"{where}: profile.depts")
        if not listed(prof, "trades", 6, {"cpv4": is_str, "label": is_str, "wins": is_int, "share": is_num}):
            err(f"{where}: profile.trades")
        if not listed(prof, "buyers", 8, {"siren": is_str, "name": is_str, "wins": is_int, "last": is_str}):
            err(f"{where}: profile.buyers")
        if not listed(prof, "partners", 5, {"siren": is_str, "name": is_str, "together": is_int}):
            err(f"{where}: profile.partners")
        if set(op) != {"candidate", "top10", "top1"} or not all(is_int(v) for v in op.values()):
            err(f"{where}: open.candidate, top10 or top1 missing, not an integer, or another key")
        match = doc.get("match")
        lot_keys = {"tender": is_str, "lot": is_int, "title": is_str, "lot_title": is_str, "buyer": is_str,
                    "dept": is_str, "published": is_str, "deadline": is_str, "trade": is_num, "bids": is_num,
                    "dept_wins": is_int, "near_dept": is_str, "buyer_wins": is_int,
                    "buyer_last_year": lambda x: x is None or is_int(x),
                    "closest": lambda x: x is None or (isinstance(x, dict) and is_str(x.get("title"))
                                                       and is_int(x.get("year")))}
        if not (listed(match, "lots", MAX_LOTS, lot_keys) and is_int(match.get("total"))):
            err(f"{where}: match (total or lots missing, too many lots, or a lot with a bad key or type)")
        else:
            lots_ = match["lots"]
            match_totals[path.stem] = match["total"]
            if match["total"] < len(lots_):
                err(f"{where}: match.total under the number of lots")
            if any(l["tender"] not in tender_ids for l in lots_):
                err(f"{where}: a matching lot points to a tender missing from tenders.json")
            if any(not MIN_TRADE <= l["trade"] <= 1 for l in lots_):
                err(f"{where}: matching lot with trade out of range")
            if any(not l["bids"] >= 1 for l in lots_):
                err(f"{where}: matching lot with bids under 1")
            # near_dept says where the firm won, when not in the department of the lot; a firm may have none known
            if any(l["near_dept"] != "" if l["dept_wins"] != 0 else l["near_dept"] == "" and bool(prof.get("depts"))
                   for l in lots_):
                err(f"{where}: matching lot with near_dept inconsistent with dept_wins")
            if any(l["buyer_wins"] == 0 and l["buyer_last_year"] is not None for l in lots_):
                err(f"{where}: matching lot with a buyer_last_year and no buyer_wins")
        comp_keys = {"siren": is_str, "name": is_str, "strength": is_num, "wins_36m": is_int, "shared_buyers": is_int,
                     "buyers": lambda x: isinstance(x, list) and len(x) <= 2 and all(
                         isinstance(b, dict) and is_str(b.get("siren")) and is_str(b.get("name")) and is_int(b.get("you"))
                         and is_int(b.get("them")) for b in x),
                     "markets": lambda x: isinstance(x, list) and len(x) <= 2 and all(
                         isinstance(m, dict) and is_str(m.get("dept")) and is_str(m.get("cpv4")) and is_str(m.get("label"))
                         and is_int(m.get("you")) and is_int(m.get("them")) for m in x),
                     "ahead_open": is_int,
                     "example": lambda x: x is None or (isinstance(x, dict) and is_str(x.get("title"))
                                                        and is_int(x.get("year")) and is_str(x.get("buyer")))}
        if not listed(doc, "competitors", 6, comp_keys):
            err(f"{where}: competitors")
        else:
            strengths = [c["strength"] for c in doc["competitors"]]
            if strengths != sorted(strengths, reverse=True):
                err(f"{where}: competitors not sorted by strength descending")
            rivals.update(c["siren"] for c in doc["competitors"])
    if listed_sirens - seen_firm:
        err(f"firms.json: {len(listed_sirens - seen_firm)} siren without a file in firm/")
    if listed_sirens & hidden:
        err("firms.json: lists an excluded firm")
    if any(r[6] != match_totals[r[0]] for r in rows if len(r) == len(fields) and r[0] in match_totals):
        err("firms.json: match differs from match.total of the firm file")
    if rivals - seen_firm:
        err("firm files: a competitor has no file")
    if n_bytes > FIRM_BYTES_LIMIT:
        print(f"warning: firm/ weighs {n_bytes / 1e6:.0f} MB, over the {FIRM_BYTES_LIMIT / 1e6:.0f} MB of CONTRACT.md")
    return n_files


def check(directory: Path) -> None:
    """Validate an output directory against CONTRACT.md. Raises SystemExit with the list of problems."""
    d = Path(directory)
    errors: list[str] = []

    def err(msg):
        errors.append(msg)

    def load(rel):
        try:
            return json.loads((d / rel).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            err(f"{rel}: cannot read ({exc})")
            return None

    def is_int(x):
        return isinstance(x, int) and not isinstance(x, bool)

    def is_num(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool)

    meta, tenders, board = load("meta.json"), load("tenders.json"), load("scoreboard.json")
    if meta is None or tenders is None or board is None:
        raise SystemExit("check failed:\n  " + "\n  ".join(errors))

    # meta.json
    for key in ("generated_at", "history_until", "open_tenders", "open_lots", "departments", "model"):
        if key not in meta:
            err(f"meta.json: missing key {key}")
    if "sample" in meta:
        err("meta.json: key sample must not be present")
    model_keys = {"test_queries": is_int, "test_period": lambda x: isinstance(x, str), "top1": is_num, "top5": is_num,
                  "top10": is_num, "incumbent_top5": is_num, "recall": is_num, "firms": is_int, "contracts": is_int}
    for key, ok in model_keys.items():
        if key not in meta.get("model", {}) or not ok(meta["model"][key]):
            err(f"meta.json: model.{key} missing or of the wrong type")
    dept_files = {p.stem for p in (d / "dept").glob("*.json")} if (d / "dept").is_dir() else set()
    listed = {x.get("code") for x in meta.get("departments", [])}
    for code in sorted(listed - dept_files):
        err(f"meta.json: department {code} has no file dept/{code}.json")
    for code in sorted(dept_files - listed):
        err(f"dept/{code}.json is not listed in meta.json")

    # tenders.json
    tender_keys = ("id", "dept", "title", "buyer", "deadline", "lots")
    for i, t in enumerate(tenders):
        if any(k not in t for k in tender_keys) or not is_int(t.get("lots")):
            err(f"tenders.json[{i}]: missing key or wrong type")
            break
    deadlines = [t.get("deadline", "") for t in tenders]
    if deadlines != sorted(deadlines):
        err("tenders.json: not sorted by deadline ascending")
    search_ids = [t.get("id") for t in tenders]
    if len(set(search_ids)) != len(search_ids):
        err("tenders.json: duplicate ids")

    # dept/<code>.json
    ids, n_lots = [], 0
    dept_stats: dict = {}
    for code in sorted(dept_files):
        dep = load(f"dept/{code}.json")
        if dep is None:
            continue
        if dep.get("code") != code or not isinstance(dep.get("name"), str) or not isinstance(dep.get("tenders"), list):
            err(f"dept/{code}.json: bad code, name or tenders")
            continue
        dl = [t.get("deadline", "") for t in dep["tenders"]]
        if dl != sorted(dl):
            err(f"dept/{code}.json: tenders not sorted by deadline ascending")
        dept_stats[code] = [len(dep["tenders"]), 0]
        for t in dep["tenders"]:
            where = f"dept/{code}.json {t.get('id')}"
            for key, typ in (("id", str), ("title", str), ("buyer", str), ("buyer_siren", str), ("published", str),
                             ("deadline", str), ("url", str), ("procedure", str), ("trades", list),
                             ("buyer_known", bool), ("lots", list)):
                if not isinstance(t.get(key), typ):
                    err(f"{where}: key {key} missing or not {typ.__name__}")
            if t.get("dept", code) != code:
                err(f"{where}: dept {t.get('dept')} in the file of {code}")
            ids.append(t.get("id"))
            if not t.get("lots"):
                err(f"{where}: no lot")
            for lot in t.get("lots") or []:
                n_lots += 1
                dept_stats[code][1] += 1
                lw = f"{where} lot {lot.get('n')}"
                for key, typ in (("title", str), ("cpv", str), ("favorites", list)):
                    if not isinstance(lot.get(key), typ):
                        err(f"{lw}: key {key} missing or not {typ.__name__}")
                if not is_int(lot.get("n")) or not is_num(lot.get("confidence")):
                    err(f"{lw}: n or confidence missing or of the wrong type")
                    continue
                favs = lot.get("favorites") or []
                if len(favs) > TOP_SHOWN:
                    err(f"{lw}: {len(favs)} favorites")
                ps = [f.get("p") for f in favs]
                if not all(is_num(p) and 0 <= p <= 1 for p in ps):
                    err(f"{lw}: p missing or outside 0..1")
                    continue
                if ps != sorted(ps, reverse=True):
                    err(f"{lw}: favorites not sorted by p descending")
                if not 0 <= lot["confidence"] <= 1 or abs(lot["confidence"] - min(1.0, sum(ps))) > SUM_TOLERANCE:
                    err(f"{lw}: confidence {lot['confidence']} differs from the sum of p {sum(ps):.4f}")
                for f in favs:
                    if not (isinstance(f.get("siren"), str) and len(f["siren"]) == 9 and isinstance(f.get("name"), str)):
                        err(f"{lw}: favorite with a bad siren or name")
                    reasons = f.get("reasons")
                    keys = {"buyer_wins", "buyer_last_year", "dept_trade_wins", "similar_wins", "total_wins"}
                    if not isinstance(reasons, dict) or set(reasons) != keys or not all(
                            v is None or is_int(v) for v in reasons.values()):
                        err(f"{lw}: bad reasons for {f.get('siren')}")
                    ev = f.get("evidence")
                    if not isinstance(ev, list) or len(ev) > N_EVIDENCE or not all(
                            isinstance(e, dict) and isinstance(e.get("title"), str) and is_int(e.get("year"))
                            and isinstance(e.get("same_buyer"), bool) for e in ev):
                        err(f"{lw}: bad evidence for {f.get('siren')}")
    if len(set(ids)) != len(ids):
        err("dept files: a tender id appears twice")
    if not (len(set(ids)) == len(tenders) == meta.get("open_tenders")):
        err(f"open_tenders: meta {meta.get('open_tenders')}, tenders.json {len(tenders)}, dept files {len(set(ids))}")
    if set(ids) != set(search_ids):
        err("tenders.json and the dept files do not list the same ids")
    if meta.get("open_lots") != n_lots:
        err(f"open_lots: meta {meta.get('open_lots')}, dept files {n_lots}")
    if sum(t.get("lots", 0) for t in tenders if isinstance(t.get("lots"), int)) != n_lots:
        err("tenders.json: the lots counts do not add up to the lots of the dept files")
    for x in meta.get("departments", []):
        got = dept_stats.get(x.get("code"))
        if got is not None and [x.get("tenders"), x.get("lots")] != got:
            err(f"meta.json: department {x.get('code')} counts {[x.get('tenders'), x.get('lots')]} differ from {got}")

    # scoreboard.json
    summary = board.get("summary", {})
    for key in ("n", "top1", "top5", "top10", "incumbent_top5", "period"):
        if key not in summary:
            err(f"scoreboard.json: summary.{key} missing")
    cases = board.get("cases")
    if not isinstance(cases, list):
        err("scoreboard.json: cases missing")
    else:
        awarded = [c.get("awarded", "") for c in cases]
        if awarded != sorted(awarded, reverse=True):
            err("scoreboard.json: cases not sorted by awarded descending")
        for c in cases:
            ok = all(k in c for k in ("id", "title", "lot", "buyer", "dept", "published", "awarded", "favorites",
                                      "winner", "rank"))
            ok = ok and isinstance(c["favorites"], list) and len(c["favorites"]) <= TOP_SHOWN and all(
                isinstance(f, dict) and "siren" in f and "name" in f for f in c["favorites"])
            ok = ok and isinstance(c["winner"], dict) and "siren" in c["winner"] and "name" in c["winner"]
            ok = ok and (c["rank"] is None or is_int(c["rank"]))
            if not ok:
                err(f"scoreboard.json: bad case {c.get('id')}")
                break
    n_firms = check_firms(d, set(search_ids), err)
    if errors:
        shown = errors[:30]
        more = f"\n  ... and {len(errors) - 30} more" if len(errors) > 30 else ""
        raise SystemExit("check failed:\n  " + "\n  ".join(shown) + more)
    print(f"check passed: {meta['open_tenders']} tenders, {meta['open_lots']} lots, {len(dept_files)} departments, "
          f"{len(cases)} scoreboard cases, {n_firms} firm files")


# ---------------------------------------------------------------------------------------------------------------

def fetch_or_reuse(today: datetime.date, notices: Path, data_dir: Path) -> str:
    """Download the open notices, and keep a copy for a night when BOAMP does not answer.

    The BOAMP API has outages of several hours. The copy of a previous night is then used, when it is at most
    MAX_NOTICES_AGE days old: the tenders closed since then are dropped as usual, only the new ones are missing.
    Returns the day the notices were downloaded.
    """
    saved, stamp = data_dir / "notices.jsonl.gz", data_dir / "notices_date.txt"
    try:
        boamp.fetch_open_notices(today, notices, max_tries=5)
    except (OSError, http.client.HTTPException, EOFError) as exc:
        last = stamp.read_text().strip() if stamp.exists() and saved.exists() else ""
        if not last or (today - datetime.date.fromisoformat(last)).days > MAX_NOTICES_AGE:
            raise
        print(f"BOAMP does not answer ({type(exc).__name__}): using the notices downloaded on {last}")
        with gzip.open(saved, "rb") as src, open(notices, "wb") as dst:
            shutil.copyfileobj(src, dst)
        return last
    tmp = saved.with_name(saved.name + ".tmp")
    with open(notices, "rb") as src, gzip.open(tmp, "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst)
    tmp.replace(saved)
    stamp.write_text(today.isoformat() + "\n")
    return today.isoformat()


def run(args) -> None:
    today = datetime.date.fromisoformat(args.today) if args.today else datetime.date.today()
    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    stats: dict = {}
    with tempfile.TemporaryDirectory(prefix="favoris-live-") as tmpdir:
        notices = Path(args.notices) if args.notices else Path(tmpdir) / "notices.jsonl"
        with step("download"):
            stats["notices_date"] = today.isoformat() if args.notices else fetch_or_reuse(today, notices, data_dir)
            with open(notices, encoding="utf-8") as fh:
                stats["notices_downloaded"] = sum(1 for line in fh if line.strip())
        with step("parse and buyers"):
            lots = load_open_lots(today, notices, data_dir, stats)
    if lots.empty:
        raise SystemExit("no open tender with a known buyer: nothing to write")

    from pipeline.engine import Engine
    with step("load engine"):
        eng = Engine(data_dir)
    stats["notices_dept_refined"] = refine_departments(lots, eng.df)
    stats["notices_dept_unsure"] = int(lots.loc[~lots["dept_sure"], "idweb"].nunique())
    T, P = score_lots(eng, lots, today)

    top = P[P["rank"] <= TOP_ARCHIVED].copy()
    top["siren"] = eng.firm_siren(top["f"].values)
    shown = top[top["rank"] <= TOP_SHOWN]
    with step("evidence"):
        evidence = build_evidence(eng, shown[["tid", "f"]].reset_index(drop=True), T, today)

    cases = load_cases()
    case_sirens = pd.Series([s for c in cases for s in list(c["favorites"][:5]) + [c["winner"]]])
    from pipeline import firms
    with step("names"):
        # Order of the budget: favorites, cases of the scoreboard, every firm of the history by wins, buyers of the profiles
        others = frequency_order(case_sirens) + firms.firm_sirens_by_wins(eng, today) + firms.shown_buyer_sirens(eng, today)
        resolved = resolve_names(frequency_order(shown["siren"]), others, data_dir, args.max_name_requests)
    buyer_names = build_buyer_names(resolved, stats["buyers_table"])
    firm_stats: dict = {}

    def write_firms(tmp: Path) -> int:
        with step("firms"):
            firm_stats.update(firms.build_firm_files(eng, T, P, lots, resolved, buyer_names, today, tmp))
        return firm_stats["firm_bytes"]

    with step("write json"):
        known_buyers = set(eng.df["buyer"].unique())
        tenders = build_tenders(lots, top, evidence, resolved, known_buyers, today)
        meta = build_meta(tenders, eng, today)
        meta["notices_date"] = stats["notices_date"]  # day the notices were downloaded from BOAMP
        size = write_outputs(Path(args.out), meta, tenders, build_scoreboard(cases, resolved), extra=write_firms)
    STEPS["write json"] -= STEPS.get("firms", 0.0)  # the firm pages are written inside it, timed on their own
    with step("archive"):
        new_pairs, total_rows = update_archive(data_dir / "predictions.parquet", lots, top, today)
        buyers.save_table(stats["buyers_table"], data_dir / "buyers.parquet")
    report(stats, lots, tenders, T, P, shown, size, new_pairs, total_rows, resolved, firm_stats)


def report(stats, lots, tenders, T, P, shown, size, new_pairs, total_rows, resolved, firm_stats) -> None:
    all_lots = [(t, lot) for t in tenders for lot in t["lots"]]
    conf = pd.Series([lot["confidence"] for _, lot in all_lots])
    known = pd.Series([t["buyer_known"] for t, _ in all_lots])
    q = conf.quantile([0.25, 0.5, 0.75])
    print("\n=== report ===")
    print(f"notices downloaded: {stats['notices_downloaded']}")
    print(f"notices parsed: {stats['notices_parsed']} ({stats['notices_without_siret']} without a SIRET, "
          f"{stats['notices_recovered']} recovered by the buyers table)")
    print(f"notices dropped: {stats['notices_dropped_no_buyer']} without a buyer SIREN, "
          f"{stats['notices_dropped_dept_na']} with department NA")
    print(f"notices already closed today: {stats['notices_already_closed']} | department unsure: "
          f"{stats['notices_dept_unsure']}, of which changed from the buyer history: {stats['notices_dept_refined']}")
    print(f"notices kept: {len(tenders)}, lots: {len(all_lots)}")
    print(f"lots with a buyer known from the history: {known.mean():.1%}")
    print(f"confidence: mean {conf.mean():.3f}, quartiles {q[0.25]:.3f} / {q[0.5]:.3f} / {q[0.75]:.3f}")
    print(f"lots without favorite: {(conf == 0).mean():.2%} ({int((conf == 0).sum())})")
    named = sum(1 for s in shown["siren"].unique() if resolved.get(s))
    print(f"favorite firms with a name: {named} / {shown['siren'].nunique()}")
    print(f"JSON size: {size / 1e6:.2f} MB")
    timing = ", ".join(f"{k} {v:.0f}s" for k, v in firm_stats["timing"].items())
    print(f"firm pages: {firm_stats['firms']} files (excluded: {firm_stats['hidden']} not diffusible, "
          f"{firm_stats['invalid']} not a real SIREN), "
          f"{firm_stats['firm_bytes'] / 1e6:.1f} MB, {firm_stats['lots_shown']} matching lots shown, "
          f"{firm_stats['seconds']:.0f}s ({timing})")
    print(f"archive: {new_pairs} new (notice, lot) pairs, {total_rows} rows")
    print("steps: " + ", ".join(f"{k} {v:.0f}s" for k, v in STEPS.items()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, help="directory with works.parquet, titles.parquet, title_emb.npy")
    ap.add_argument("--out", type=Path, help="output directory, replaced atomically")
    ap.add_argument("--today", help="YYYY-MM-DD, default: today")
    ap.add_argument("--max-name-requests", type=int, default=DEFAULT_NAME_REQUESTS,
                    help="most new SIREN asked to the companies API in one run (default %(default)s)")
    ap.add_argument("--notices", type=Path, help="development: use this JSONL instead of downloading the notices")
    ap.add_argument("--check", type=Path, metavar="DIR", help="validate an output directory and exit")
    args = ap.parse_args()
    if args.check:
        check(args.check)
        return
    if not args.data_dir or not args.out:
        ap.error("--data-dir and --out are required")
    run(args)


if __name__ == "__main__":
    main()
