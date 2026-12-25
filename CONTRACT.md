# Contract

Shared decisions: data formats, engine API, conventions.

## What the project does

A static site that shows, for each open public works tender published on BOAMP (France), the 5 firms
most likely to win, with reasons, plus a verification page (predicted vs actual on 2026).
A nightly GitHub Actions job recomputes the JSON files and redeploys GitHub Pages. No database.

Model: candidate generation, then LightGBM LambdaRank. Validated in `research/predict.py --cand=wide`
(reference: winner in the top 5 for 36.7 % of 2,129 test tenders of 2026 with notice inputs, 19.7 % for the
incumbent rule). `research/` is read-only reference code.

## Conventions

- Code, identifiers and comments in English. Text shown on the site in French, with correct accents.
- Never use an em dash or an en dash anywhere (code, comments, site text).
- Python 3.12, dependencies in `requirements.txt`.
- Heavy data is not in git. It lives in `data/` at the repository root, downloaded from the `data` release
  (set `FAVORIS_DATA` to use another directory).
- Paths and constants come from `pipeline/config.py`.
- Run modules from the repository root: `python -m pipeline.<module>`.
- Outbound HTTP: generic User-Agent `favoris-travaux`, no personal data, timeouts and retries with backoff.

## Data files (in `DATA_DIR`)

- `works.parquet`: one row per awarded contract. Columns: `id, src, firm, firm2, firm3, buyer, date, pubdate, amount,
  offers, cpv, dept, proc, ccag, title_id`. `firm` and `buyer` are 9-digit SIREN strings. `dept` is a department
  code string ("59", "20" for Corsica, "971", "NA" when unknown). `proc` is the DECP procedure label.
- `titles.parquet`: column `title`; row position = `title_id`.
- `title_emb.npy`: float16 `[n_titles, 768]`, L2-normalised e5 embeddings of the titles.
- `backtest/`: links between 2026 contracts and their BOAMP notice (`ref_*`, `alt_*`, `trainref_*`, `trainalt_*`).
- Written by `pipeline.live` at each run: `names.json` (company names by SIREN), `buyers.parquet` (buyer name and
  department to SIREN), `predictions.parquet` (first prediction made for each open lot, never rewritten),
  `notices.jsonl.gz` and `notices_date.txt` (last notices downloaded from BOAMP, used when BOAMP does not answer).

## Engine API (`pipeline/engine.py`)

```python
FEATURES: list[str]          # exact feature order of the model

class Engine:
    def __init__(self, data_dir: Path = DATA_DIR, device: str | None = None): ...
        # device None = cuda if available else cpu. On cpu the embeddings are held as float32.
    df: pd.DataFrame          # history, with integer codes f (firm), b (buyer), d (dept), r (region), c (cpv4), pc (proc)
    titles: pd.DataFrame

    def embed(self, texts: list[str]) -> np.ndarray
        # float32 [n, 768], normalised; EMB_PREFIX + text[:TEXT_MAX_CHARS], max_seq_length EMB_MAX_LEN

    def register_titles(self, texts: list[str], emb: np.ndarray | None = None) -> np.ndarray
        # appends texts to the embedding matrix and the TF-IDF matrix (embeds them if emb is None); returns their title ids

    def make_queries(self, rows: pd.DataFrame) -> pd.DataFrame
        # rows: qid (unique int), buyer (9-digit SIREN), dept (str), cpv (8 digits or ""), proc (DECP label or ""), title (str)
        # returns the tender frame expected by build_block; unseen buyer, dept, cpv or proc get a code that matches nothing

    def build_block(self, T: pd.DataFrame, start: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]
        # history = contracts notified before `start`. Returns (P, info). P has one row per (query, candidate firm):
        # tid (= qid), f (firm code), y (1 if f is the true winner, 0 otherwise or when unknown), rnd, and every column of FEATURES

    def firm_siren(self, f) -> np.ndarray      # firm codes -> SIREN strings

def load_model(models_dir: Path = MODELS_DIR)   # lightgbm.Booster from models/model.txt
def win_probability(P: pd.DataFrame, scores: np.ndarray, models_dir: Path = MODELS_DIR) -> np.ndarray
    # calibrated probability that each candidate wins: softmax of the scores inside each tid, then the
    # monotone mapping stored in models/calibration.json ({"x": [...], "y": [...]}, applied with np.interp):
    # Platt scaling since 2026-12-21, p = sigmoid(a * logit(share) + b), a and b also stored, x a dense grid
```

## JSON read by the site (`site/public/data/`)

All files are UTF-8, compact. Dates are ISO strings. SIREN are strings.

`meta.json`
```json
{"generated_at": "2026-12-18T04:10:00Z", "notices_date": "2026-12-18", "history_until": "2026-12-05",
 "open_tenders": 1517, "open_lots": 4980,
 "departments": [{"code": "59", "name": "Nord", "tenders": 42, "lots": 130}],
 "model": {"test_queries": 2129, "test_period": "2026", "top1": 0.156, "top5": 0.367, "top10": 0.469,
           "incumbent_top5": 0.197, "recall": 0.791, "firms": 51483, "contracts": 617372}}
```
`notices_date` is the day the notices were downloaded from BOAMP (an earlier day than `generated_at` when BOAMP did
not answer and the saved notices of a previous run were used).
`departments` lists every department that has at least one open tender. Corsica uses the code "20".
Development fixtures carry `"sample": true` in `meta.json`; real pipeline output never has this key.
`site/public/data/` is not committed: the pipeline regenerates it.

`tenders.json` (search index, every open tender of France, sorted by `deadline` ascending)
```json
[{"id": "26-122107", "dept": "44", "title": "Remplacement de la toiture du groupe scolaire", "buyer": "VILLE DE X",
  "deadline": "2027-01-29T12:00:00+00:00", "lots": 1}]
```

`dept/<code>.json`
```json
{"code": "59", "name": "Nord", "tenders": [
  {"id": "26-122107", "title": "Remplacement de la toiture du groupe scolaire", "buyer": "VILLE DE X",
   "buyer_siren": "214400205", "published": "2026-12-17", "deadline": "2027-01-29T12:00:00+00:00",
   "url": "https://www.boamp.fr/pages/avis/?q=idweb:26-122107", "procedure": "Procédure adaptée",
   "trades": ["Couverture"], "buyer_known": true,
   "lots": [
     {"n": 1, "title": "Couverture bac acier", "cpv": "45261000", "confidence": 0.52,
      "favorites": [
        {"siren": "123456789", "name": "SOPREMA ENTREPRISES", "p": 0.21,
         "reasons": {"buyer_wins": 4, "buyer_last_year": 2025, "dept_trade_wins": 12, "similar_wins": 3, "total_wins": 57},
         "evidence": [{"title": "Réfection de la couverture de l'école", "year": 2025, "same_buyer": true}]}
      ]}
   ]}
]}
```
- A tender without lots has one lot with `n: 0` and `title: ""`.
- `favorites`: at most 5, sorted by `p` descending. `p` is the calibrated probability of winning (0 to 1).
- `confidence`: sum of `p` over the 5 favorites, i.e. the probability that the winner is among them.
- `reasons` values are integers or null: wins with this buyer, year of the last one, wins in the same department and trade,
  number of the 300 most similar past contracts of the department won by this firm, total wins in the history.
- `evidence`: at most 2 past contracts of the firm, the most similar to the tender.
- `buyer_known`: false when the buyer has no contract in the history.
- Tenders are sorted by `deadline` ascending.

`scoreboard.json`
```json
{"summary": {"n": 2129, "top1": 0.156, "top5": 0.367, "top10": 0.469, "incumbent_top5": 0.197, "period": "2026"},
 "cases": [
  {"id": "26-12345", "title": "Travaux de voirie", "lot": "Lot 2 : enrobés", "buyer": "COMMUNE DE Y", "dept": "59",
   "published": "2026-02-03", "awarded": "2026-05-10",
   "favorites": [{"siren": "123456789", "name": "COLAS FRANCE"}],
   "winner": {"siren": "987654321", "name": "EIFFAGE ROUTE NORD EST"}, "rank": 3}
 ]}
```
- `rank`: 1-based position of the real winner in the model's list, null when the winner was not in the candidate list.
  The winner is "found" when `rank` is 1 to 5. `favorites` holds the 5 first firms.
- Cases are sorted by `awarded` descending.

## Firm pages (added 2026-12-21)

The site turned around: one page per firm of the history (51,483 SIREN), with the open lots where it is best placed
and why, its main competitors and why, and its history. Route `#/entreprise/<siren>`, search page `#/entreprises`.

### Who gets a file

Every SIREN of the `firm` column of `works.parquet` (contracts known before the run day), except (decision of
2026-12-21) the excluded firms:
- not diffusible: the names cache holds `[NON-DIFFUSIBLE]` (test with `names.is_hidden`);
- not a real SIREN: `pipeline.firms.valid_siren` is false (000000000, wrong Luhn key; La Poste 356000000 is valid).
An excluded firm has no file, is absent from `firms.json`, from every competitor list and every partner list. Where it
still appears (favorites of `dept/`, `ahead`), the site shows it without a link: "Entreprise non diffusible" for a
hidden one (`name` "" in `ahead`, `[NON-DIFFUSIBLE]` in `dept/`), its name or "SIREN <siren>" otherwise. The site
applies the same SIREN test before making a link. `hidden` is kept in the files and is always false.
Co-contractors that never won as main contractor get no file. Individual entrepreneurs are shown like any firm.

### Definitions

- History window for competitors: contracts of the last 36 months before the run day (`date >= today - 1096 days`),
  among those public before the run day, as everywhere in `live`.
- Cell = (department, 4-digit CPV). Trade labels come from `pipeline.cpv.trade_label`.
- Main department of a firm: the one with the most wins in the window, else over the whole history.
- Driver families (SHAP of the pair, `model.predict(X, pred_contrib=True)`, raw contributions, not relative):
  - `text`: knn_w knn_max knn_cnt rk_knn bsim_emb bsim_tfidf knr_w knr_max knr_cnt rk_knr
  - `buyer`: bw_n bw_days bw_share bwt_n bwt_days rk_bw
  - `local`: dt_n dt_days dt_nrec rk_dt d_n d_nrec rk_d f_dept_share r_n rt_n rt_nrec
  - `profile`: f_n f_days f_n12 f_nbuyers ft_n f_trade_share
  - b_n b_nfirms b_conc n_cand c pc describe the tender, not the firm: left out.
  Sum the contributions per family, keep the positive sums, share = sum / total of the positive sums, rounded to
  0.01, drop shares under 0.05, sort by share descending. `drivers` may be empty.
- Competitor strength of B for firm A, over the window: a_X(cell) and u_X(buyer) are the wins of X in a cell and with a
  buyer. strength = (sum over cells of min(a_A, a_B) + sum over buyers of min(u_A, u_B)) / (2 * wins of A in the
  window), in 0..1. Candidates B: for each cell and each buyer of A, the 30 firms with the most wins there in the
  window. Keep B when strength >= 0.05 and at least 2 shared wins (cells and buyers counted together), A itself and
  hidden firms excluded. Sort by strength, then by B's wins in the window. At most 6.

### JSON read by the site (`site/public/data/`, next to the files above)

`firms.json` (search index, compact rows, sorted by `wins` descending)
```json
{"generated_at": "2026-12-21T04:10:00Z", "fields": ["siren", "name", "dept", "wins", "top10", "top1"],
 "rows": [["329338883", "COLAS FRANCE", "69", 2412, 37, 31]]}
```
- `name`: display name (`names.clean`), "" when unknown (still searchable by SIREN). Hidden firms are absent.
- `dept`: main department code, "" when unknown. `wins`: wins in the whole history.
- `top10`, `top1`: open lots where the firm is ranked 1 to 10, ranked 1.

`firm/<siren>.json`
```json
{"siren": "329338883", "name": "COLAS FRANCE", "hidden": false,
 "generated_at": "2026-12-21T04:10:00Z", "history_until": "2026-12-05",
 "profile": {
   "wins": 2412, "wins_24m": 610, "first": "2018-01-12", "last": "2026-11-30", "main_dept": "69",
   "years": [{"year": 2018, "wins": 120}],
   "depts": [{"code": "59", "wins": 312}],
   "trades": [{"cpv4": "4523", "label": "Voirie, réseaux et canalisations", "wins": 900, "share": 0.37}],
   "buyers": [{"siren": "215900350", "name": "COMMUNE DE LILLE", "wins": 40, "last": "2026-10-01"}],
   "partners": [{"siren": "552100554", "name": "EIFFAGE ROUTE", "together": 5}],
   "amount_median": 85000},
 "open": {
   "candidate": 128, "top10": 37, "top1": 31,
   "lots": [
     {"tender": "26-122107", "lot": 1, "title": "Remplacement de la toiture du groupe scolaire",
      "lot_title": "Couverture bac acier", "buyer": "VILLE DE X", "dept": "44",
      "published": "2026-12-17", "deadline": "2027-01-29T12:00:00+00:00",
      "p": 0.21, "rank": 2, "candidates": 266,
      "ahead": [{"siren": "552100554", "name": "EIFFAGE ROUTE", "p": 0.24}],
      "drivers": [{"family": "text", "share": 0.62}, {"family": "buyer", "share": 0.25}],
      "facts": {"buyer_wins": 4, "buyer_last_year": 2025, "dept_trade_wins": 12, "region_trade_wins": 40,
                "similar_wins": 3, "trade_share": 0.37, "total_wins": 2412},
      "evidence": [{"title": "Réfection de la couverture de l'école", "year": 2025, "same_buyer": true}]}
   ]},
 "competitors": [
   {"siren": "552100554", "name": "EIFFAGE ROUTE", "strength": 0.42, "wins_36m": 380,
    "shared_buyers": 8,
    "buyers": [{"siren": "215900350", "name": "COMMUNE DE LILLE", "you": 3, "them": 5}],
    "markets": [{"dept": "59", "cpv4": "4523", "label": "Voirie, réseaux et canalisations", "you": 25, "them": 40}],
    "ahead_open": 3,
    "example": {"title": "Réfection de la rue Nationale", "year": 2026, "buyer": "COMMUNE DE LILLE"}}
 ]}
```
- Hidden firm: `name` is "" and `hidden` is true; everything else is filled as usual.
- `profile.years`: every year from 2018 to the run year, zeros included. `depts`: every department with a win, wins
  descending. `trades`: at most 6, wins descending, `share` = wins / profile wins, rounded to 0.01. `buyers`: at most 8,
  by whole-history wins descending, then the most recent; `last` = date of the last win there. `partners`: at most 5
  co-contractors, both directions (`firm2`, `firm3` of its contracts, and contracts where it is `firm2`/`firm3`),
  only firms that have a page, hidden firms excluded. `amount_median`: median `amount` of its contracts with an amount over 0, rounded to the
  thousand, null when fewer than 3. `wins_24m`: wins in the last 730 days. `main_dept`: "" when unknown.
- Buyer names: names cache (SIRENE name, `names.clean`), else the name of `buyers.parquet`, else "".
- `open.candidate`: open lots where the firm is in the candidate list; `top10`, `top1`: ranked 1 to 10, ranked 1.
  `open.lots`: at most 10, the firm's best `p` first, among the lots where it ranks 50 or better
  (`MAX_SHOWN_RANK`: without it `firm/` weighs 420 MB, the extra lots are at p < 0.005); `rank` is its 1-based rank in the lot, `candidates` the size of
  the lot's candidate list; `ahead`: the firms ranked just above it, at most 2, nearest first (empty when rank 1), with
  `name` "" for a hidden firm and "SIREN <siren>" for an unknown name, as the favorites. `facts`: integers or null, as `reasons` of the favorites (null when absent or zero),
  plus `region_trade_wins` (`rt_n`) and `trade_share` (`f_trade_share`, a 0..1 number rounded to 0.01, or null).
  `evidence`: same as for the favorites, at most 2. `drivers`: see Definitions.
- `competitors`: at most 6, see Definitions. `wins_36m`: B's wins in the window. `buyers`: at most 2 shared buyers by
  min(you, them) descending; `markets`: at most 2 shared cells, same order; `you`/`them` are wins in the window.
  `ahead_open`: open lots where B is ranked above A, both in their top 10. `example`: B's latest win in the window
  with one of the shared buyers (null when none). Empty list when A has fewer than 3 wins in the window.
- Files are compact JSON. Total size of `firm/` must stay under 400 MB.

### Pipeline

`pipeline/firms.py`, called by `pipeline.live.run` after the names step:
```python
def build_firm_files(eng, T: pd.DataFrame, P: pd.DataFrame, lots: pd.DataFrame, resolved: dict,
                     buyer_names: dict, today: datetime.date, out: Path) -> dict
    # T, P as returned by score_lots (P sorted by tid then score, with p and rank); lots as load_open_lots.
    # resolved: SIREN -> raw cached name (hidden test on it, display with names.clean).
    # buyer_names: buyer SIREN -> display name.
    # Writes out/firms.json and out/firm/<siren>.json; returns stats {"firms", "firm_bytes", "lots_shown", "seconds"}.
```
- `out` is the temporary directory of `write_outputs`, so the firm files are swapped in with the rest; `check` validates
  them too (keys, types, every `open.lots[].tender` exists in `tenders.json`).
- Names budget of a run (`--max-name-requests`, default 4,000): favorites of the open tenders first, then the cases of
  the scoreboard, then every firm of the history by wins descending, then the buyers shown in the profiles.
- Budget of the firm step on the developer machine: under 4 minutes with LightGBM `num_threads=4`, under 4 GB of extra
  memory. SHAP is computed only for the pairs written in `open.lots`.

## Matching lots on the firm pages (added 2026-12-25, replaces `open.lots`)

A firm page no longer shows the chance of being THE winner (0 % for most firms). It shows the open lots of the firm's
trade. This section wins over "Firm pages" above wherever they differ.

- `trade` (0..1, shown): how much the lot looks like the contracts the firm wins. Binary LightGBM, a lot the firm won
  against a random lot of the same region and quarter (one for one), text and CPV features only. It is NOT a chance of winning.
  The titles are compared with `trade_text`: e5 fine-tuned on the titles won by the same firm (`research/finetune_trade.py`).
- order (never written, never shown): the same classifier with area, distance and buyer features. It only sorts the lots.
- `bids`: expected number of bids of the lot (LightGBM, Poisson). The page shows "1 chance sur round(bids)" if the firm bids.
- Area of a firm: departments at most 100 km (prefecture to prefecture) from a department where it won, its own included.
- Every lot of its area is scored for a firm with `affinity.BIG_FIRM` contracts or more, a shortlist of `affinity.SHORTLIST`
  lots for the others.
- A corrected notice (same buyer, same title, same lot title) replaces the earlier one: the last published is kept.

`firm/<siren>.json`: `open` keeps only `candidate`, `top10`, `top1` (`open.lots` is removed). New key:
```json
"match": {
  "total": 18,
  "lots": [
    {"tender": "26-118877", "lot": 0, "title": "Réhabilitation énergétique", "lot_title": "", "buyer": "RATP Habitat",
     "dept": "75", "published": "2026-12-05", "deadline": "2027-01-11T11:00:00+00:00",
     "trade": 0.88, "bids": 5.2, "dept_wins": 0, "near_dept": "93", "buyer_wins": 0, "buyer_last_year": null,
     "closest": {"title": "Marché de travaux de rénovation énergétique de la résidence", "year": 2024}}
  ]}
```
- `total`: lots of its area with `trade` >= `affinity.MIN_TRADE`. `lots`: the first `affinity.MAX_LOTS`, best order first
  (NOT sorted by `trade`: keep the order of the file). `trade` rounded to 0.01, `bids` to 0.1 (>= 1).
- `dept_wins`: wins of the firm in the lot's department. `near_dept`: when `dept_wins` is 0, the nearest department where it
  won, else "". `buyer_wins`: wins with this buyer; `buyer_last_year`: null when 0. `closest`: its won contract with the
  most similar title, title cleaned and cut as the evidence of the favorites; null when there is none.

`firms.json`: `fields` becomes `["siren", "name", "dept", "wins", "top10", "top1", "match"]`, `match` = `match.total`.

`pipeline/affinity.py` (owned by the coordinator):
```python
def match_lots(eng, T, lots, today) -> pd.DataFrame
    # T, lots as in build_firm_files. One row per written pair, sorted by f then best order first. Columns:
    # f, tid, trade, bids, dept_wins, near_dept, buyer_wins, buyer_last_year (0 when none),
    # closest_title_id (-1 when none), closest_year, total (match.total of the firm, repeated)
```
The SHAP step of `firms.py` (drivers, facts, families) and the evidence of the firm lots are removed with `open.lots`.

Release assets used by `trade_text`: `e5-trade.tar` (the model), `title_emb_trade.npy` and `title_emb_trade.json` (vectors of
`titles.parquet`, extended by the weekly workflow).
