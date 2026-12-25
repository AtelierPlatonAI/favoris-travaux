"""Prediction engine: candidate generation and features, then scoring with a LightGBM LambdaRank model.

This is `research/predict.py` (configuration `--cand=wide --only-full`) turned into a reusable module.
The computation is unchanged: same candidate sources, same features, same random draws.
"""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
import torch
from sklearn.feature_extraction.text import TfidfVectorizer

from pipeline.config import (CAND, DATA_DIR, EMB_MAX_LEN, EMB_MODEL, EMB_PREFIX, EMB_REVISION, MODELS_DIR, REGION_OF,
                             TEXT_MAX_CHARS)

# The amount is only known after the award: it is never given to the model.
FEATS_HIST = ["bw_n", "bw_days", "bw_share", "bwt_n", "bwt_days", "dt_n", "dt_days", "dt_nrec", "d_n", "ft_n",
              "f_n", "f_days", "f_n12", "f_nbuyers", "b_n", "b_nfirms", "b_conc", "f_dept_share",
              "f_trade_share", "rk_bw", "rk_dt", "n_cand", "c", "pc",
              "d_nrec", "rk_d", "r_n", "rt_n", "rt_nrec"]
FEATS_TEXT = ["knn_w", "knn_max", "knn_cnt", "rk_knn", "bsim_emb", "bsim_tfidf",
              "knr_w", "knr_max", "knr_cnt", "rk_knr"]
FEATURES = FEATS_HIST + FEATS_TEXT
CATEGORICAL = ["c", "pc"]

# Columns that a query frame given to `build_block` must have
QUERY_COLUMNS = ["tid", "b", "d", "r", "c", "pc", "title_id", "win"]


def add_rank(frame, by, sort_cols, asc, name):
    order = frame.sort_values(by + sort_cols, ascending=[True] * len(by) + asc)
    frame[name] = order.groupby(by).cumcount()


class Engine:
    def __init__(self, data_dir: Path = DATA_DIR, device: str | None = None):
        data_dir = self.data_dir = Path(data_dir)
        self.dev = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.rng = np.random.default_rng(0)
        df = pd.read_parquet(data_dir / "works.parquet")
        self.titles = pd.read_parquet(data_dir / "titles.parquet")
        self.n_history_titles = len(self.titles)   # the titles registered later are the ones of the queries
        E = torch.from_numpy(np.load(data_dir / "title_emb.npy")).to(self.dev)
        self.E = E.float() if self.dev == "cpu" else E
        self.vec = TfidfVectorizer(strip_accents="unicode", lowercase=True, ngram_range=(1, 2), min_df=2,
                                   max_features=300_000, sublinear_tf=True, dtype=np.float32)
        self.X = self.vec.fit_transform(self.titles["title"])
        self._model = None

        df["f"], self._firms = pd.factorize(df["firm"])
        df["b"], self._buyers = pd.factorize(df["buyer"])
        df["d"], self._depts = pd.factorize(df["dept"])
        df["r"], self._regions = pd.factorize(df["dept"].map(REGION_OF).fillna(df["dept"]))
        df["cpv4"] = df["cpv"].str[:4]
        df["c"], self._cpv4s = pd.factorize(df["cpv4"])
        df["pc"], self._procs = pd.factorize(df["proc"])
        df["competitive"] = ~df["proc"].str.contains("sans publicit", case=False, na=False)
        # Day a contract became public: its publication in the open data, never before the notification.
        # Publication dates in the future are data errors.
        pub = df["pubdate"].where(df["pubdate"] <= pd.Timestamp.now())
        df["known"] = pub.fillna(df["date"]).where(lambda k: k >= df["date"], df["date"])
        self.df = df
        self.na_dept = int(df.loc[df["dept"] == "NA", "d"].iloc[0]) if (df["dept"] == "NA").any() else -1
        self._code = {name: {v: i for i, v in enumerate(idx)} for name, idx in
                      (("b", self._buyers), ("d", self._depts), ("r", self._regions), ("c", self._cpv4s),
                       ("pc", self._procs))}
        self._firm_arr = np.asarray(self._firms, dtype=object)

    # ------------------------------------------------------------ text
    def embed(self, texts: list[str]) -> np.ndarray:
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(EMB_MODEL, device=self.dev, revision=EMB_REVISION)
            self._model.max_seq_length = EMB_MAX_LEN
            if self.dev == "cuda":
                self._model.half()
        out = self._model.encode([EMB_PREFIX + t[:TEXT_MAX_CHARS] for t in texts], batch_size=256,
                                 normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True)
        return np.asarray(out, dtype=np.float32)

    def register_titles(self, texts: list[str], emb: np.ndarray | None = None) -> np.ndarray:
        texts = list(texts)
        if emb is None:
            emb = self.embed(texts)
        first = self.E.shape[0]
        self.E = torch.cat([self.E, torch.from_numpy(np.asarray(emb)).to(self.dev).to(self.E.dtype)])
        self.X = sp.vstack([self.X, self.vec.transform(texts)]).tocsr()
        self.titles = pd.concat([self.titles, pd.DataFrame({"title": texts})], ignore_index=True)
        return first + np.arange(len(texts))

    def firm_siren(self, f) -> np.ndarray:
        return self._firm_arr[np.asarray(f)]

    # ------------------------------------------------------------ queries
    def code_of(self, name: str, values) -> np.ndarray:
        """Integer codes of `values` in the history; unseen values get one extra code that matches nothing."""
        table = self._code[name]
        unseen = len(table)
        return np.array([table.get(v, unseen) for v in values], dtype=int)

    def make_queries(self, rows: pd.DataFrame) -> pd.DataFrame:
        """Tender frame for `build_block` from external rows (qid, buyer, dept, cpv, proc, title)."""
        rows = rows.reset_index(drop=True)
        dept = rows["dept"].fillna("").astype(str)
        region = dept.map(lambda x: REGION_OF.get(x, x))
        cpv4 = rows["cpv"].fillna("").astype(str).str[:4]
        T = pd.DataFrame({
            "tid": rows["qid"].astype("int64").values,
            "b": self.code_of("b", rows["buyer"].fillna("").astype(str)),
            "d": self.code_of("d", dept),
            "r": self.code_of("r", region),
            "c": self.code_of("c", cpv4),
            "pc": self.code_of("pc", rows["proc"].fillna("").astype(str)),
            "win": -1,
        })
        T["title_id"] = self.register_titles(rows["title"].fillna("").astype(str).tolist())
        return T

    # ------------------------------------------------------------ neighbours
    def text_neighbours(self, T, H, key, k, prefix):
        """For each tender, the k most similar past titles in the same department or region, grouped by winner."""
        E, dev = self.E, self.dev
        hf, ht = H["f"].values, H["title_id"].values
        tt, tid = T["title_id"].values, T["tid"].values
        known_dept = T["d"].values != self.na_dept
        h_idx, out = H.groupby(key).indices, []
        for code, ti in T.groupby(key).indices.items():
            hi = h_idx.get(code)
            ti = ti[known_dept[ti]]
            if hi is None or len(ti) == 0:
                continue
            Eh = E[torch.as_tensor(ht[hi], device=dev)]
            kk = min(k, len(hi))
            parts = []
            for s in range(0, len(ti), 2048):
                tj = ti[s:s + 2048]
                S = E[torch.as_tensor(tt[tj], device=dev)] @ Eh.T
                val, idx = S.float().topk(kk, dim=1)
                parts.append(pd.DataFrame({"tid": np.repeat(tid[tj], kk),
                                           "f": hf[hi][idx.cpu().numpy().ravel()],
                                           "sim": val.cpu().numpy().ravel()}))
            long = pd.concat(parts, ignore_index=True)
            long["w"] = np.exp(20 * (long["sim"] - 1))
            out.append(long.groupby(["tid", "f"]).agg(**{prefix + "_w": ("w", "sum"), prefix + "_max": ("sim", "max"),
                                                         prefix + "_cnt": ("sim", "size")}).reset_index())
        if not out:
            return pd.DataFrame({"tid": np.array([], dtype="int64"), "f": np.array([], dtype="int64"),
                                 prefix + "_w": np.array([], dtype="float64"),
                                 prefix + "_max": np.array([], dtype="float32"),
                                 prefix + "_cnt": np.array([], dtype="int64")})
        return pd.concat(out, ignore_index=True).sort_values(["tid", "f"], ignore_index=True)

    def buyer_text_sim(self, T, H, BW):
        """Max similarity between the tender title and the titles a firm already won with this buyer."""
        E, X, dev = self.E, self.X, self.dev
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
            inv_t = torch.as_tensor(inv, device=dev).unsqueeze(0).expand(len(ti), -1)
            Se = (E[torch.as_tensor(tt[ti], device=dev)] @ E[torch.as_tensor(ht[hi], device=dev)].T).float()
            oe = torch.full((len(ti), len(fl)), -1.0, device=dev).scatter_reduce(1, inv_t, Se, reduce="amax")
            Sx = torch.as_tensor((X[tt[ti]] @ X[ht[hi]].T).toarray(), device=dev)
            ox = torch.zeros((len(ti), len(fl)), device=dev).scatter_reduce(1, inv_t, Sx, reduce="amax")
            r_tid.append(np.repeat(tid[ti], len(fl)))
            r_f.append(np.tile(fl, len(ti)))
            r_e.append(oe.cpu().numpy().ravel())
            r_x.append(ox.cpu().numpy().ravel())
        if not r_tid:
            return pd.DataFrame({"tid": np.array([], dtype="int64"), "f": np.array([], dtype="int64"),
                                 "bsim_emb": np.array([], dtype="float32"), "bsim_tfidf": np.array([], dtype="float32")})
        return pd.DataFrame({"tid": np.concatenate(r_tid), "f": np.concatenate(r_f),
                             "bsim_emb": np.concatenate(r_e), "bsim_tfidf": np.concatenate(r_x)})

    # ------------------------------------------------------------ block
    def build_block(self, T: pd.DataFrame, start: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Pairs (query, candidate firm) with features. History = contracts public before `start`."""
        start = pd.Timestamp(start)
        df = self.df
        H = df[df["known"] < start].copy()
        T = T[QUERY_COLUMNS].copy().reset_index(drop=True)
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
                               f_nbuyers=("b", "nunique")).reset_index()
        B = H.groupby("b").agg(b_n=("days", "size"), b_nfirms=("f", "nunique")).reset_index()

        # Candidates: firms already seen with this buyer, most active in department x trade,
        # winners of the most similar past titles in the department and in the region
        add_rank(BW, ["b"], ["bw_days", "bw_n"], [True, False], "rk")
        add_rank(DT, ["d", "c"], ["dt_nrec", "dt_n"], [False, False], "rk")
        KNN = self.text_neighbours(T, H, "d", CAND["k_dept"], "knn")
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
            KNR = self.text_neighbours(T, H, "r", CAND["k_region"], "knr")
            add_rank(KNR, ["tid"], ["knr_w"], [False], "rk")
            sources.append(KNR.loc[KNR["rk"] < CAND["knn_region"], ["tid", "f"]])
        cand = pd.concat(sources).drop_duplicates()
        BS = self.buyer_text_sim(T, H, BW)

        P = cand.merge(T[["tid", "b", "d", "r", "c", "pc", "win"]], on="tid")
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
        P["rk_bw"] = P.groupby("tid")["bw_days"].rank(method="min", na_option="bottom")
        P["rk_dt"] = P.groupby("tid")["dt_nrec"].rank(method="min", ascending=False, na_option="bottom")
        P["rk_knn"] = P.groupby("tid")["knn_w"].rank(method="min", ascending=False, na_option="bottom")
        P["n_cand"] = P.groupby("tid")["f"].transform("size")
        P["rnd"] = self.rng.random(len(P))

        # Per-query facts
        info = T[["tid", "b", "win"]].copy()
        info["win_seen"] = info["win"].isin(F["f"])
        seen_b = BW[["b", "f"]].rename(columns={"f": "win"}).assign(win_buyer=True)
        info = info.merge(seen_b, on=["b", "win"], how="left")
        info["win_buyer"] = info["win_buyer"].fillna(False).astype(bool)
        num = P.select_dtypes("float64").columns
        P[num] = P[num].astype("float32")
        return P.drop(columns=["b", "d", "r", "win"]), info


# ---------------------------------------------------------------- model and calibration
def load_model(models_dir: Path = MODELS_DIR):
    import lightgbm as lgb
    return lgb.Booster(model_file=str(Path(models_dir) / "model.txt"))


@lru_cache(maxsize=4)
def _calibration(path: str):
    cal = json.loads(Path(path).read_text())
    return np.asarray(cal["x"], dtype="float64"), np.asarray(cal["y"], dtype="float64")


def softmax_share(tid: np.ndarray, scores: np.ndarray) -> np.ndarray:
    """Softmax of the scores inside each query."""
    s = pd.Series(np.asarray(scores, dtype="float64"))
    g = s.groupby(np.asarray(tid))
    e = np.exp(s - g.transform("max"))
    return (e / e.groupby(np.asarray(tid)).transform("sum")).values


def apply_calibration(share: np.ndarray, cal_x: np.ndarray, cal_y: np.ndarray) -> np.ndarray:
    return np.interp(share, cal_x, cal_y)


def win_probability(P: pd.DataFrame, scores: np.ndarray, models_dir: Path = MODELS_DIR) -> np.ndarray:
    """Calibrated probability that each candidate wins (softmax inside each tid, then the stored monotone map)."""
    x, y = _calibration(str(Path(models_dir) / "calibration.json"))
    return apply_calibration(softmax_share(P["tid"].values, scores), x, y)
