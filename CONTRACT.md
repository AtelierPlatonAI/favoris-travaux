# Contract

Shared decisions. Every worker follows this file; only the coordinator edits it.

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
- Python 3.12. Local interpreter with all dependencies: `/home/user/Projects/LinkedIn_posts/marches-travaux/.venv/bin/python`.
- Heavy data is not in git. Locally it lives in `/home/user/Projects/favoris-travaux/data` (set `FAVORIS_DATA` to that
  path when working from a worktree). Never write into that directory from a worker: copy what you need to a
  scratch directory first, except where your task says otherwise.
- Paths and constants come from `pipeline/config.py` (do not edit it; ask the coordinator).
- Run modules from the repository root: `python -m pipeline.<module>`.
- Outbound HTTP: generic User-Agent `favoris-travaux`, no personal data, timeouts and retries with backoff.
- No commit trailer of any kind. Commit only on your own branch.

## Data files (in `DATA_DIR`)

- `works.parquet`: one row per awarded contract. Columns: `id, src, firm, firm2, firm3, buyer, date, pubdate, amount,
  offers, cpv, dept, proc, ccag, title_id`. `firm` and `buyer` are 9-digit SIREN strings. `dept` is a department
  code string ("59", "20" for Corsica, "971", "NA" when unknown). `proc` is the DECP procedure label.
- `titles.parquet`: column `title`; row position = `title_id`.
- `title_emb.npy`: float16 `[n_titles, 768]`, L2-normalised e5 embeddings of the titles.
- `backtest/`: links between 2026 contracts and their BOAMP notice (`ref_*`, `alt_*`, `trainref_*`, `trainalt_*`).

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
    # monotone mapping stored in models/calibration.json ({"x": [...], "y": [...]}, applied with np.interp)
```

## JSON read by the site (`site/public/data/`)

All files are UTF-8, compact. Dates are ISO strings. SIREN are strings.

`meta.json`
```json
{"generated_at": "2026-12-18T04:10:00Z", "history_until": "2026-12-05",
 "open_tenders": 1517, "open_lots": 4980,
 "departments": [{"code": "59", "name": "Nord", "tenders": 42, "lots": 130}],
 "model": {"test_queries": 2129, "test_period": "2026", "top1": 0.156, "top5": 0.367, "top10": 0.469,
           "incumbent_top5": 0.197, "recall": 0.791, "firms": 51483, "contracts": 617372}}
```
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

## Ownership

| Path | Owner |
|---|---|
| `pipeline/config.py`, `CONTRACT.md`, `README.md`, `requirements.txt` | coordinator |
| `pipeline/engine.py`, `pipeline/backtest.py`, `models/` | engine worker |
| `pipeline/boamp.py`, `pipeline/names.py`, `pipeline/departments.py` | boamp worker |
| `pipeline/history.py` | history worker |
| `pipeline/live.py` | live worker |
| `site/` | site worker |
| `.github/` | ci worker |
