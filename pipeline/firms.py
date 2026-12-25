"""Firm pages: one JSON file per firm of the history, and the search index `firms.json`.

Called by `pipeline.live.run` (see "Firm pages" and "Matching lots on the firm pages" in CONTRACT.md). The history is
processed with vectorised pandas and numpy operations; only the assembly of the 51,000 small documents is a Python loop.
"""
import datetime
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline import affinity, names
from pipeline.cpv import trade_label

MAX_COMPETITORS = 6
MAX_BUYERS = 8
MAX_PARTNERS = 5
MAX_TRADES = 6
MAX_SHARED = 2            # shared buyers and markets shown per competitor
FIRST_YEAR = 2018
WINDOW_DAYS = 1096        # 36 months, window of the competitors
RECENT_DAYS = 730         # `wins_24m`
CELL_TOP = 30             # candidates per cell and per buyer
MIN_STRENGTH = 0.05
MIN_SHARED_WINS = 2
MIN_WINDOW_WINS = 3       # a firm with fewer wins in the window gets no competitor
MIN_AMOUNTS = 3
CHUNK_ENTRIES = 8_000_000  # entries expanded at once when comparing two firms: bounds the memory
TOP_RANK = 10


# ---------------------------------------------------------------------------------------------------------------
# History helpers (also used by `live` to order the names to resolve)

def valid_siren(siren: str) -> bool:
    """A real SIREN: 9 digits with a valid Luhn key (La Poste, 356000000, is the known exception), never 000000000."""
    s = str(siren or "")
    if len(s) != 9 or not s.isdigit() or s == "000000000":
        return False
    if s == "356000000":
        return True
    total = 0
    for i, ch in enumerate(reversed(s)):
        d = int(ch) * (2 if i % 2 else 1)
        total += d - 9 if d > 9 else d
    return total % 10 == 0


def history(eng, today: datetime.date) -> pd.DataFrame:
    """Contracts public before the run day, as used by the model."""
    return eng.df[eng.df["known"] < pd.Timestamp(today)]


def firm_sirens_by_wins(eng, today: datetime.date) -> list:
    """SIREN of every firm of the history, most wins first."""
    wins = history(eng, today)["firm"].value_counts()
    return wins.sort_index().sort_values(ascending=False, kind="stable").index.tolist()


def _window(H: pd.DataFrame, today: datetime.date, days: int) -> pd.DataFrame:
    return H[H["date"] >= pd.Timestamp(today) - pd.Timedelta(days=days)]


def buyer_table(H: pd.DataFrame, today: datetime.date) -> pd.DataFrame:
    """The buyers shown in the profiles: per firm at most MAX_BUYERS rows (f, b, buyer, wins, last)."""
    g = H.groupby(["f", "b"]).agg(buyer=("buyer", "first"), wins=("date", "size"), last=("date", "max")).reset_index()
    g = g.sort_values(["f", "wins", "last", "buyer"], ascending=[True, False, False, True], kind="stable")
    return g[g.groupby("f").cumcount() < MAX_BUYERS].reset_index(drop=True)


def shown_buyer_sirens(eng, today: datetime.date) -> list:
    """SIREN of the buyers shown in the profiles, the most shown first."""
    return buyer_table(history(eng, today), today)["buyer"].value_counts().index.tolist()


# ---------------------------------------------------------------------------------------------------------------
# Profiles

def _bounds(sorted_codes: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Start and end positions of each code 0..n-1 in a sorted array of codes."""
    ends = np.cumsum(np.bincount(sorted_codes, minlength=n))
    counts = np.bincount(sorted_codes, minlength=n)
    return ends - counts, ends


def _by_firm(frame: pd.DataFrame, cols: list, nf: int) -> tuple[list, np.ndarray, np.ndarray]:
    """Rows of a frame sorted by `f` as tuples, with the bounds of each firm."""
    rows = list(zip(*(frame[c].tolist() for c in cols)))
    start, end = _bounds(frame["f"].values, nf)
    return rows, start, end


def _iso(series: pd.Series) -> list:
    return series.dt.strftime("%Y-%m-%d").tolist()


def _partner_table(H: pd.DataFrame, firm_set: set, hidden: set) -> pd.DataFrame:
    """Rows (a, b, together): `b` is a co-contractor of `a` on `together` contracts, both directions.
    Only partners that have a page (main contractor of at least one contract) are kept."""
    parts = []
    for col in ("firm2", "firm3"):
        sub = H.loc[H[col].notna(), ["firm", col]]
        parts.append(pd.DataFrame({"row": sub.index.values, "a": sub["firm"].values, "b": sub[col].values}))
        parts.append(pd.DataFrame({"row": sub.index.values, "a": sub[col].values, "b": sub["firm"].values}))
    pairs = pd.concat(parts, ignore_index=True)
    pairs = pairs[(pairs["a"] != pairs["b"]) & pairs["a"].isin(firm_set) & pairs["b"].isin(firm_set)
                  & ~pairs["b"].isin(hidden)]
    pairs = pairs.drop_duplicates(["row", "a", "b"])
    return pairs.groupby(["a", "b"]).size().rename("together").reset_index()


def build_profiles(eng, H: pd.DataFrame, today: datetime.date, hidden: set, buyer_names: dict, display) -> tuple:
    """Returns ({f: profile dict} for every firm of the history, wins per firm code, main department per firm code)."""
    nf = int(eng.df["f"].max()) + 1
    wins = np.bincount(H["f"].values, minlength=nf)
    cut24 = pd.Timestamp(today) - pd.Timedelta(days=RECENT_DAYS)
    wins24 = np.bincount(H.loc[H["date"] >= cut24, "f"].values, minlength=nf)
    span = H.groupby("f")["date"].agg(["min", "max"]).reindex(range(nf))

    n_years = today.year - FIRST_YEAR + 1
    year_idx = (H["date"].dt.year.values - FIRST_YEAR).clip(0, n_years - 1)
    years = np.bincount(H["f"].values * n_years + year_idx, minlength=nf * n_years).reshape(nf, n_years)

    dept_of = H.drop_duplicates("d").set_index("d")["dept"]
    known_dept = H[H["d"] != eng.na_dept]
    dg = known_dept.groupby(["f", "d"]).size().rename("wins").reset_index()
    dg["dept"] = dept_of.reindex(dg["d"]).values
    dg = dg.merge(_window(known_dept, today, WINDOW_DAYS).groupby(["f", "d"]).size().rename("wins_w").reset_index(),
                  on=["f", "d"], how="left")
    dg["wins_w"] = dg["wins_w"].fillna(0)
    main = dg.sort_values(["f", "wins_w", "wins", "dept"], ascending=[True, False, False, True], kind="stable")
    main_dept = main.drop_duplicates("f").set_index("f")["dept"].reindex(range(nf)).fillna("").tolist()
    dg = dg.sort_values(["f", "wins", "dept"], ascending=[True, False, True], kind="stable")
    dept_rows, d_start, d_end = _by_firm(dg, ["dept", "wins"], nf)

    tg = H[H["c"] >= 0].groupby(["f", "c"]).agg(cpv4=("cpv4", "first"), wins=("date", "size")).reset_index()
    tg = tg.sort_values(["f", "wins", "cpv4"], ascending=[True, False, True], kind="stable")
    tg = tg[tg.groupby("f").cumcount() < MAX_TRADES]
    trade_rows, t_start, t_end = _by_firm(tg, ["cpv4", "wins"], nf)

    bt = buyer_table(H, today)
    bt["last"] = _iso(bt["last"])
    buyer_rows, b_start, b_end = _by_firm(bt, ["buyer", "wins", "last"], nf)

    sirens = eng.firm_siren(np.arange(nf))
    pt = _partner_table(H, set(sirens[wins > 0]) - hidden, hidden)
    code_of = pd.Series(np.arange(nf), index=sirens)
    pt["f"] = code_of.reindex(pt["a"]).values
    pt = pt.sort_values(["f", "together", "b"], ascending=[True, False, True], kind="stable")
    pt = pt[pt.groupby("f").cumcount() < MAX_PARTNERS]
    partner_rows, p_start, p_end = _by_firm(pt, ["b", "together"], nf)

    amounts = H.loc[H["amount"] > 0].groupby("f")["amount"].agg(["median", "size"]).reindex(range(nf))
    median = np.where(amounts["size"].fillna(0).values >= MIN_AMOUNTS, np.round(amounts["median"].values, -3), np.nan)

    profiles = {}
    for f in np.flatnonzero(wins):
        w = int(wins[f])
        profiles[int(f)] = {
            "wins": w, "wins_24m": int(wins24[f]), "first": span["min"].iloc[f].strftime("%Y-%m-%d"),
            "last": span["max"].iloc[f].strftime("%Y-%m-%d"), "main_dept": main_dept[f],
            "years": [{"year": FIRST_YEAR + i, "wins": int(n)} for i, n in enumerate(years[f])],
            "depts": [{"code": c, "wins": int(n)} for c, n in dept_rows[d_start[f]:d_end[f]]],
            "trades": [{"cpv4": c, "label": trade_label(c), "wins": int(n), "share": round(n / w, 2)}
                       for c, n in trade_rows[t_start[f]:t_end[f]]],
            "buyers": [{"siren": s, "name": buyer_names.get(s, ""), "wins": int(n), "last": last}
                       for s, n, last in buyer_rows[b_start[f]:b_end[f]]],
            "partners": [{"siren": s, "name": display(s), "together": int(n)}
                         for s, n in partner_rows[p_start[f]:p_end[f]]],
            "amount_median": None if np.isnan(median[f]) else int(median[f]),
        }
    return profiles, wins, main_dept


# ---------------------------------------------------------------------------------------------------------------
# Matching lots

def _lot_info(lots: pd.DataFrame) -> dict:
    """{tid: the fields of the lot, as shown on a firm page}."""
    from pipeline import live

    return {int(r.qid): {"tender": r.idweb, "lot": int(r.lot_n), "title": live._clean_title(r.title),
                         "lot_title": live._lot_display(r.lot_title, int(r.lot_n)), "buyer": r.buyer_name,
                         "dept": r.dept, "published": r.published, "deadline": r.deadline}
            for r in lots.itertuples(index=False)}


def _closest_titles(eng, title_ids: np.ndarray) -> list:
    """Title of each closest contract, cleaned and cut as the evidence of the favorites; None for -1.
    Each distinct title is cleaned once."""
    from pipeline.live import EVIDENCE_TITLE_MAX, _clean_title

    ids, inverse = np.unique(title_ids, return_inverse=True)
    titles = eng.titles["title"].values

    def cut(title: str) -> str:
        if len(title) <= EVIDENCE_TITLE_MAX:
            return title
        return title[:EVIDENCE_TITLE_MAX].rsplit(" ", 1)[0].rstrip(" ,;:(/-") + "…"

    cleaned = [None if i < 0 else cut(_clean_title(titles[i])) for i in ids.tolist()]
    return np.array(cleaned, dtype=object)[inverse].tolist()


def build_matches(eng, M: pd.DataFrame, nf: int) -> tuple:
    """Rows of `affinity.match_lots` as tuples grouped by firm, in their order (best first), the bounds of each firm
    and `match.total` per firm code."""
    M = M.sort_values("f", kind="stable").reset_index(drop=True)  # stable: the order inside a firm is the ranking
    f = M["f"].to_numpy("int64")
    total = np.zeros(nf, dtype="int64")
    total[f] = M["total"].to_numpy("int64")
    cols = [M["tid"].to_numpy("int64").tolist(),
            np.round(M["trade"].to_numpy("float64"), 2).tolist(),
            np.round(M["bids"].to_numpy("float64"), 1).tolist(),
            M["dept_wins"].to_numpy("int64").tolist(),
            M["near_dept"].fillna("").tolist(),
            M["buyer_wins"].to_numpy("int64").tolist(),
            M["buyer_last_year"].to_numpy("int64").tolist(),
            _closest_titles(eng, M["closest_title_id"].to_numpy("int64")),
            M["closest_year"].to_numpy("int64").tolist()]
    start, end = _bounds(f, nf)
    return list(zip(*cols)), start, end, total


def _match_lot(lot_info: dict, row: tuple) -> dict:
    tid, trade, bids, dept_wins, near_dept, buyer_wins, last_year, title, year = row
    return {**lot_info[tid], "trade": trade, "bids": bids, "dept_wins": dept_wins, "near_dept": near_dept,
            "buyer_wins": buyer_wins, "buyer_last_year": last_year or None,
            "closest": None if title is None else {"title": title, "year": year}}


# ---------------------------------------------------------------------------------------------------------------
# Competitors

class _Counts:
    """Sorted table of the counts per (firm, item): key = f * width + item."""

    def __init__(self, f: np.ndarray, item: np.ndarray, width: int, nf: int):
        self.width = width
        self.key, self.n = np.unique(f.astype("int64") * width + item, return_counts=True)
        owner = self.key // width
        self.count = np.bincount(owner, minlength=nf)
        self.start = np.cumsum(self.count) - self.count

    def entries(self, x: np.ndarray, y: np.ndarray):
        """Entries of firm x[i] with the count of firm y[i] on the same item (0 when absent): (pid, item, nx, ny)."""
        cnt = self.count[x]
        total = int(cnt.sum())
        pid = np.repeat(np.arange(len(x)), cnt)
        idx = np.repeat(self.start[x], cnt) + (np.arange(total) - np.repeat(np.cumsum(cnt) - cnt, cnt))
        item = self.key[idx] % self.width
        want = y[pid].astype("int64") * self.width + item
        pos = np.minimum(np.searchsorted(self.key, want), len(self.key) - 1)
        ny = np.where(self.key[pos] == want, self.n[pos], 0)
        return pid, item, self.n[idx], ny

    def shared_sum(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """Per pair, the sum over items of min(count of a, count of b). Walks the firm with the fewer entries."""
        swap = self.count[a] > self.count[b]
        x, y = np.where(swap, b, a), np.where(swap, a, b)
        out = np.zeros(len(a))
        cum = np.cumsum(self.count[x])
        lo = 0
        while lo < len(x):
            hi = max(lo + 1, int(np.searchsorted(cum, (cum[lo - 1] if lo else 0) + CHUNK_ENTRIES, side="right")))
            pid, _, nx, ny = self.entries(x[lo:hi], y[lo:hi])
            out[lo:hi] = np.bincount(pid, weights=np.minimum(nx, ny), minlength=hi - lo)
            lo = hi
        return out


def _top_per_group(group: np.ndarray, f: np.ndarray, n: np.ndarray, k: int) -> pd.DataFrame:
    """The k firms with most wins in each group (items: cell or buyer)."""
    t = pd.DataFrame({"g": group, "f": f, "n": n}).sort_values(["g", "n", "f"], ascending=[True, False, True],
                                                              kind="stable")
    return t[t.groupby("g").cumcount() < k][["g", "f"]]


def _candidate_pairs(cells: _Counts, buyers: _Counts, eligible: np.ndarray, hidden_f: np.ndarray, nf: int) -> np.ndarray:
    """Sorted unique keys a * nf + b of the candidate competitors b of each eligible firm a."""
    keys = []
    for tab in (cells, buyers):
        owner, item = tab.key // tab.width, tab.key % tab.width
        top = _top_per_group(item, owner, tab.n, CELL_TOP)
        mine = pd.DataFrame({"a": owner[eligible[owner]], "g": item[eligible[owner]]})
        pairs = mine.merge(top.rename(columns={"f": "b"}), on="g")
        pairs = pairs[(pairs["a"] != pairs["b"]) & ~hidden_f[pairs["b"].values]]
        keys.append(np.unique(pairs["a"].values.astype("int64") * nf + pairs["b"].values))
    return np.unique(np.concatenate(keys))


def build_competitors(eng, H: pd.DataFrame, today: datetime.date, hidden_f: np.ndarray, rank_pairs: pd.Series,
                      buyer_names: dict, display, nf: int) -> dict:
    """{f: [competitor dict]} for the firms with enough wins in the window (see CONTRACT.md)."""
    from pipeline.live import EVIDENCE_TITLE_MAX, _clean_title

    W = _window(H, today, WINDOW_DAYS)
    wins_w = np.bincount(W["f"].values, minlength=nf)
    eligible = wins_w >= MIN_WINDOW_WINS
    n_cpv = int(eng.df["c"].max()) + 2
    n_dept = int(eng.df["d"].max()) + 1
    cell_ok = (W["d"].values != eng.na_dept) & (W["c"].values >= 0)
    cells = _Counts(W["f"].values[cell_ok], (W["d"].values * n_cpv + W["c"].values)[cell_ok], n_dept * n_cpv, nf)
    n_buyer = int(eng.df["b"].max()) + 1
    buyers = _Counts(W["f"].values, W["b"].values, n_buyer, nf)

    keys = _candidate_pairs(cells, buyers, eligible, hidden_f, nf)
    a, b = keys // nf, keys % nf
    shared = cells.shared_sum(a, b) + buyers.shared_sum(a, b)
    strength = shared / (2.0 * wins_w[a])
    keep = (shared >= MIN_SHARED_WINS) & (strength >= MIN_STRENGTH)
    a, b, strength = a[keep], b[keep], strength[keep]
    order = np.lexsort((b, -wins_w[b], -strength, a))
    a, b, strength = a[order], b[order], strength[order]
    first = np.concatenate([[0], np.flatnonzero(a[1:] != a[:-1]) + 1]) if len(a) else np.array([], dtype=int)
    within = np.arange(len(a)) - np.repeat(first, np.diff(np.append(first, len(a))))
    top = within < MAX_COMPETITORS
    a, b, strength = a[top], b[top], strength[top]

    # Shared buyers and markets of the retained pairs
    pid_b, item_b, you_b, them_b = buyers.entries(a, b)
    share_b = them_b > 0
    pid_b, item_b, you_b, them_b = pid_b[share_b], item_b[share_b], you_b[share_b], them_b[share_b]
    pid_c, item_c, you_c, them_c = cells.entries(a, b)
    share_c = them_c > 0
    pid_c, item_c, you_c, them_c = pid_c[share_c], item_c[share_c], you_c[share_c], them_c[share_c]
    n_shared_buyers = np.bincount(pid_b, minlength=len(a))

    def best(pid, item, you, them):
        o = np.lexsort((item, -them, -np.minimum(you, them), pid))
        pid, item, you, them = pid[o], item[o], you[o], them[o]
        start = np.searchsorted(pid, np.arange(len(a)))
        pos = np.arange(len(pid)) - start[pid]
        k = pos < MAX_SHARED
        return pid[k], item[k], you[k], them[k]

    bp, bi, by, bt = best(pid_b, item_b, you_b, them_b)
    cp, ci, cy, ct = best(pid_c, item_c, you_c, them_c)
    buyer_siren = H.drop_duplicates("b").set_index("b")["buyer"].reindex(range(n_buyer)).values
    dept_of = H.drop_duplicates("d").set_index("d")["dept"]
    cpv_of = H.drop_duplicates("c").set_index("c")["cpv4"]
    buyers_of, markets_of = {}, {}
    for pid, item, you, them in zip(bp.tolist(), bi.tolist(), by.tolist(), bt.tolist()):
        s = buyer_siren[item]
        buyers_of.setdefault(pid, []).append({"siren": s, "name": buyer_names.get(s, ""), "you": you, "them": them})
    for pid, item, you, them in zip(cp.tolist(), ci.tolist(), cy.tolist(), ct.tolist()):
        d, c = dept_of[item // n_cpv], cpv_of[item % n_cpv]
        markets_of.setdefault(pid, []).append({"dept": d, "cpv4": c, "label": trade_label(c), "you": you, "them": them})

    # Latest win of the competitor with one of the shared buyers
    latest = W.sort_values(["f", "b", "date", "title_id"]).drop_duplicates(["f", "b"], keep="last")
    latest_key = latest["f"].values.astype("int64") * n_buyer + latest["b"].values
    want = b[pid_b].astype("int64") * n_buyer + item_b
    pos = np.minimum(np.searchsorted(latest_key, want), len(latest_key) - 1)
    ex = pd.DataFrame({"pid": pid_b, "date": latest["date"].values[pos], "tid": latest["title_id"].values[pos],
                       "buyer": item_b}).sort_values(["pid", "date", "tid"]).drop_duplicates("pid", keep="last")
    titles = eng.titles["title"].values
    example = {int(p): {"title": _clean_title(titles[t])[:EVIDENCE_TITLE_MAX], "year": int(pd.Timestamp(d).year),
                        "buyer": buyer_names.get(buyer_siren[bu], "")}
               for p, d, t, bu in zip(ex["pid"], ex["date"], ex["tid"], ex["buyer"])}

    ahead_open = rank_pairs.reindex(a * nf + b).fillna(0).astype(int).tolist()
    sirens = eng.firm_siren(np.arange(nf))
    out: dict = {}
    for i, (fa, fb, s) in enumerate(zip(a.tolist(), b.tolist(), strength.tolist())):
        out.setdefault(fa, []).append({
            "siren": sirens[fb], "name": display(sirens[fb]), "strength": round(s, 2), "wins_36m": int(wins_w[fb]),
            "shared_buyers": int(n_shared_buyers[i]), "buyers": buyers_of.get(i, []), "markets": markets_of.get(i, []),
            "ahead_open": ahead_open[i], "example": example.get(i)})
    return out


def ahead_counts(P: pd.DataFrame, nf: int) -> pd.Series:
    """Number of open lots where firm b is ranked above firm a, both in the top 10: indexed by a * nf + b."""
    t = P.loc[P["rank"] <= TOP_RANK, ["tid", "f", "rank"]]
    m = t.merge(t, on="tid")
    m = m[m["rank_x"] > m["rank_y"]]
    return (m["f_x"].astype("int64") * nf + m["f_y"]).value_counts()


# ---------------------------------------------------------------------------------------------------------------
# Assembly

def build_firm_files(eng, T: pd.DataFrame, P: pd.DataFrame, lots: pd.DataFrame, resolved: dict, buyer_names: dict,
                     today: datetime.date, out: Path) -> dict:
    """Write out/firms.json and out/firm/<siren>.json. Returns the stats of the step (sizes, counts, timings)."""
    from pipeline import live

    t_start = time.monotonic()
    timing: dict = {}

    def lap(name, t0):
        timing[name] = round(time.monotonic() - t0, 1)
        print(f"  firms/{name}: {timing[name]}s", flush=True)

    out = Path(out)
    H = history(eng, today)
    nf = int(eng.df["f"].max()) + 1
    sirens = eng.firm_siren(np.arange(nf))
    hidden_set = {s for s in sirens if names.is_hidden(resolved.get(s) or "")}
    invalid_set = {s for s in sirens if not valid_siren(s)}
    # Excluded firms (decision of 2026-12-21): no page, never a competitor or a partner, not in firms.json
    excluded_set = hidden_set | invalid_set
    excluded_f = np.array([s in excluded_set for s in sirens])
    cache: dict = {}

    def display(siren: str) -> str:
        if siren not in cache:
            cache[siren] = "" if siren in hidden_set else names.clean(resolved.get(siren) or "")
        return cache[siren]

    t0 = time.monotonic()
    profiles, wins, main_dept = build_profiles(eng, H, today, excluded_set, buyer_names, display)
    lap("profiles", t0)

    t0 = time.monotonic()
    M = affinity.match_lots(eng, T, lots, today)
    match_rows, m_start, m_end, match_total = build_matches(eng, M, nf)
    lot_info = _lot_info(lots)
    lap("match", t0)

    # Open lots where each firm is a candidate, is ranked in the top 10, is ranked first
    P_f, P_rank = P["f"].values, P["rank"].values
    cand_n = np.bincount(P_f, minlength=nf)
    top10_n = np.bincount(P_f[P_rank <= TOP_RANK], minlength=nf)
    top1_n = np.bincount(P_f[P_rank == 1], minlength=nf)

    t0 = time.monotonic()
    competitors = build_competitors(eng, H, today, excluded_f, ahead_counts(P, nf), buyer_names, display, nf)
    lap("competitors", t0)

    t0 = time.monotonic()
    generated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    past = eng.df["date"][eng.df["date"] <= pd.Timestamp(today)]
    history_until = past.max().date().isoformat()
    folder = out / "firm"
    folder.mkdir(parents=True, exist_ok=True)
    total_bytes, lots_shown, rows = 0, 0, []
    for f, profile in profiles.items():
        if excluded_f[f]:
            continue
        siren = sirens[f]
        matching = [_match_lot(lot_info, r) for r in match_rows[m_start[f]:m_end[f]]]
        lots_shown += len(matching)
        doc = {"siren": siren, "name": display(siren), "hidden": False, "generated_at": generated,
               "history_until": history_until, "profile": profile,
               "open": {"candidate": int(cand_n[f]), "top10": int(top10_n[f]), "top1": int(top1_n[f])},
               "match": {"total": int(match_total[f]), "lots": matching},
               "competitors": competitors.get(f, [])}
        text = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        (folder / f"{siren}.json").write_bytes(text)
        total_bytes += len(text)
        rows.append([siren, display(siren), main_dept[f], profile["wins"], int(top10_n[f]), int(top1_n[f]),
                     int(match_total[f])])
    rows.sort(key=lambda r: (-r[3], r[0]))
    index = {"generated_at": generated, "fields": ["siren", "name", "dept", "wins", "top10", "top1", "match"],
             "rows": rows}
    total_bytes += live.dump(index, out / "firms.json")
    lap("write", t0)

    active = set(sirens[wins > 0])
    return {"firms": len(rows), "firm_bytes": total_bytes, "lots_shown": lots_shown,
            "seconds": round(time.monotonic() - t_start, 1), "timing": timing,
            "hidden": len(hidden_set & active), "invalid": len((invalid_set - hidden_set) & active)}
