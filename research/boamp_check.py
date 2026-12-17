"""Match the 2026 test contracts (award data, DECP) with their tender notice on BOAMP.

Goal: check that what is known at tender time (notice title, lot title, CPV) looks like
what the award record says, since the prediction test used the award record.

Outputs: data/alt_tenders.parquet (tid, notice text, notice CPV, similarity), data/alt_emb.npy
Run: .venv/bin/python test/boamp_check.py [--period=train]
--period=train links the 2022-2025 contracts instead (outputs trainalt_*), to augment the train set.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sentence_transformers import SentenceTransformer

DATA = Path(__file__).resolve().parent.parent / "data"
EMB_MODEL = "intfloat/multilingual-e5-base"
MAX_DAYS, MIN_DAYS = 400, 7  # a notice is published between 7 and 400 days before the award
DEV = "cuda" if torch.cuda.is_available() else "cpu"
PERIOD = next((a.split("=")[1] for a in sys.argv if a.startswith("--period=")), "test")
TRAIN_RANGE = ("2022-01-01", "2025-12-31")


def iter_notices():
    """Yield every downloaded BOAMP notice (all files) with its parsed payload."""
    for path in sorted(DATA.glob("boamp_works_notices*.jsonl")):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                rec = json.loads(line)
                try:
                    j = json.loads(rec.get("donnees") or "{}")
                except json.JSONDecodeError:
                    j = {}
                yield rec, j


def select_contracts(df):
    """Row ids of the contracts to link: the 2026 test set, or the competitive contracts of the train period."""
    if PERIOD == "test":
        return pd.read_parquet(DATA / "test_ranks_base.parquet").index
    m = df["date"].between(*TRAIN_RANGE) & ~df["proc"].str.contains("sans publicit", case=False, na=False)
    return df.index[m]


def as_list(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def text_of(x):
    # eForms values come as a string, a {"#text": ...} dict, or a list of those (one per language)
    if isinstance(x, list):
        return text_of(x[0]) if x else ""
    if isinstance(x, dict):
        return str(x.get("#text") or "")
    return str(x or "")


def find_all(o, key, out):
    """Collect every value stored under `key`, at any depth."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key:
                out.append(v)
            find_all(v, key, out)
    elif isinstance(o, list):
        for v in o:
            find_all(v, key, out)
    return out


def parse_notice(rec, j=None):
    """Return (buyer siret, [(lot title or '', cpv)]) for one BOAMP notice."""
    if j is None:
        try:
            j = json.loads(rec.get("donnees") or "{}")
        except json.JSONDecodeError:
            return None, []
    fam = rec.get("famille")
    if "IDENTITE" in j and "OBJET" in j:
        # Format used until the end of 2023
        siret = str((j.get("IDENTITE") or {}).get("CODE_IDENT_NATIONAL") or "")
        ob = j.get("OBJET") or {}
        main_cpv = "".join(str(c) for c in find_all(ob.get("CPV"), "PRINCIPAL", [])[:1])
        lots = []
        if "NON" not in (ob.get("DIV_EN_LOTS") or {}):
            for one in as_list((ob.get("LOTS") or {}).get("LOT") if isinstance(ob.get("LOTS"), dict) else None):
                if isinstance(one, dict):
                    title = text_of(one.get("INTITULE") or one.get("DESCRIPTION") or "")
                    cpv = "".join(str(c) for c in find_all(one.get("CPV"), "PRINCIPAL", [])[:1]) or main_cpv
                    lots.append((title, cpv))
        return siret, lots or [("", main_cpv)]
    if fam == "FNS" and "FNSimple" in j:
        f = j["FNSimple"]
        siret = str((f.get("organisme") or {}).get("codeIdentificationNational") or "")
        nm = (f.get("initial") or {}).get("natureMarche") or {}
        main_cpv = "".join(str(c) for c in find_all(nm.get("codeCPV"), "classPrincipale", [])[:1])
        lots = []
        # The lot list sits next to natureMarche, under initial/lots/lot
        for one in as_list(((f.get("initial") or {}).get("lots") or {}).get("lot")):
            if isinstance(one, dict):
                title = text_of(one.get("description") or one.get("intitule") or "")
                cpv = "".join(str(c) for c in find_all(one, "classPrincipale", [])[:1]) or main_cpv
                lots.append((str(title), cpv))
        return siret, lots or [("", main_cpv)]
    if fam == "JOUE" and "EFORMS" in j:
        cn = next(iter(j["EFORMS"].values()))
        buyer_ref = text_of((((cn.get("cac:ContractingParty") or {}) if isinstance(cn.get("cac:ContractingParty"), dict)
                              else as_list(cn.get("cac:ContractingParty"))[0]).get("cac:Party") or {})
                            .get("cac:PartyIdentification", {}).get("cbc:ID"))
        siret = ""
        for org in find_all(cn.get("ext:UBLExtensions"), "efac:Company", []):
            for c in as_list(org):
                oid = text_of((c.get("cac:PartyIdentification") or {}).get("cbc:ID") if isinstance(c.get("cac:PartyIdentification"), dict) else "")
                if oid == buyer_ref:
                    siret = str(text_of((c.get("cac:PartyLegalEntity") or {}).get("cbc:CompanyID")) if isinstance(c.get("cac:PartyLegalEntity"), dict) else "")
        pp = cn.get("cac:ProcurementProject") or {}
        main_cpv = text_of(((pp.get("cac:MainCommodityClassification") or {}).get("cbc:ItemClassificationCode")))
        lots = []
        for lot in as_list(cn.get("cac:ProcurementProjectLot")):
            p = lot.get("cac:ProcurementProject") or {}
            cpv = text_of(((p.get("cac:MainCommodityClassification") or {}).get("cbc:ItemClassificationCode"))) or main_cpv
            lots.append((text_of(p.get("cbc:Name")), cpv))
        return siret, lots or [("", main_cpv)]
    return None, []


def main():
    # ---- notices, one row per (notice, lot)
    rows, n_notice, fam_count = [], 0, {}
    for rec, j in iter_notices():
        if PERIOD == "test" and rec["dateparution"] < "2025-01-01":
            continue  # keep the test linking identical to the first run
        n_notice += 1
        fam_count[rec.get("famille")] = fam_count.get(rec.get("famille"), 0) + 1
        siret, lots = parse_notice(rec, j)
        siret = re.sub(r"\D", "", siret or "")
        if len(siret) != 14:
            continue
        for lot_title, cpv in lots:
            rows.append((rec["idweb"], rec["dateparution"], siret[:9], rec.get("objet") or "", lot_title.strip()[:200],
                         re.sub(r"\D", "", cpv or "")[:8], len(lots)))
    U = pd.DataFrame(rows, columns=["idweb", "ndate", "buyer", "objet", "lot", "ncpv", "n_lots"])
    U["ndate"] = pd.to_datetime(U["ndate"])
    # One-lot notices of the eForms kind often repeat the notice title as lot title
    same = U["lot"].str.lower() == U["objet"].str.lower()
    U.loc[same, "lot"] = ""
    U["full"] = np.where(U["lot"] != "", U["objet"] + " - " + U["lot"], U["objet"])
    print("notices", n_notice, fam_count, "| with a buyer SIRET:", U["idweb"].nunique(), "| notice x lot rows:", len(U),
          "| notices with several lots:", int(U.loc[U["n_lots"] > 1, "idweb"].nunique()))

    # ---- test contracts
    df = pd.read_parquet(DATA / "works.parquet")
    titles = pd.read_parquet(DATA / "titles.parquet")
    T = df.loc[select_contracts(df), ["buyer", "date", "title_id", "cpv", "amount", "proc"]].copy()
    T["tid"] = T.index
    T["title"] = titles["title"].values[T["title_id"].values]
    in_boamp = T["buyer"].isin(U["buyer"])
    print("test contracts", len(T), "| buyer has at least one works notice on BOAMP since 2025:", f"{in_boamp.mean():.1%}")

    # ---- embeddings of notice texts (three variants) and best match per contract
    model = SentenceTransformer(EMB_MODEL, device=DEV)
    model.max_seq_length = 64
    if DEV == "cuda":
        model.half()

    def emb(texts):
        return torch.from_numpy(model.encode(["query: " + t[:300] for t in texts], batch_size=512,
                                             normalize_embeddings=True, show_progress_bar=False)).to(DEV)

    E = torch.from_numpy(np.load(DATA / "title_emb.npy")).to(DEV)
    Ef = emb(U["full"].tolist())
    Eo = emb(U["objet"].tolist())
    El = emb(np.where(U["lot"] != "", U["lot"], U["objet"]).tolist())
    und = torch.as_tensor(U["ndate"].values.astype("datetime64[D]").astype(np.int64), device=DEV)
    ug, tg = U.groupby("buyer").indices, T.groupby("buyer").indices
    tdate = T["date"].values.astype("datetime64[D]").astype(np.int64)
    ttl = T["title_id"].values
    best_sim = np.full(len(T), np.nan, dtype=np.float32)
    best_u = np.full(len(T), -1)
    n_window = np.zeros(len(T), dtype=int)
    for b, ti in tg.items():
        ui = ug.get(b)
        if ui is None:
            continue
        ui_t = torch.as_tensor(ui, device=DEV)
        et = E[torch.as_tensor(ttl[ti], device=DEV)]
        S = torch.maximum(torch.maximum(et @ Ef[ui_t].T, et @ Eo[ui_t].T), et @ El[ui_t].T).float()
        gap = torch.as_tensor(tdate[ti], device=DEV).unsqueeze(1) - und[ui_t].unsqueeze(0)
        ok = (gap >= MIN_DAYS) & (gap <= MAX_DAYS)
        S = torch.where(ok, S, torch.full_like(S, -1.0))
        val, idx = S.max(dim=1)
        has = ok.any(dim=1).cpu().numpy()
        best_sim[ti[has]] = val.cpu().numpy()[has]
        best_u[ti[has]] = ui[idx.cpu().numpy()[has]]
        n_window[ti] = ok.sum(dim=1).cpu().numpy()
    T["sim"], T["u"], T["n_window"] = best_sim, best_u, n_window

    has = T["u"] >= 0
    print("contracts with at least one notice of the same buyer in the time window:", f"{has.mean():.1%}")
    print("best similarity, quantiles:", T.loc[has, "sim"].quantile([.1, .25, .5, .75, .9]).round(3).tolist())
    for thr in (0.80, 0.85, 0.90, 0.93, 0.96):
        print(f"  contracts matched at similarity >= {thr}: {(T['sim'] >= thr).mean():.1%}")
    M = T[has].join(U[["idweb", "ndate", "objet", "lot", "full", "ncpv", "n_lots"]], on="u")
    M["days"] = (M["date"] - M["ndate"]).dt.days
    pd.set_option("display.width", 250)
    for lo, hi in ((0.97, 1.01), (0.93, 0.97), (0.90, 0.93), (0.86, 0.90), (0.80, 0.86)):
        s = M[(M["sim"] >= lo) & (M["sim"] < hi)]
        print(f"\n=== similarity {lo} to {hi}: {len(s)} contracts")
        for _, x in s.sample(min(6, len(s)), random_state=1).iterrows():
            print(f"  [{x['sim']:.3f}, {x['days']} d, cpv {x['cpv']} / notice {x['ncpv']}]")
            print("     award : ", x["title"][:150])
            print("     notice: ", x["full"][:150])

    # ---- which lot of the notice is this award for?
    # single: the notice has one lot. text: the award title names the lot (clear margin over the other lots).
    # cpv: the title is the operation only, exactly one lot has the award's CPV. Otherwise ambiguous.
    M = M[M["sim"] >= 0.93].copy()
    units_of = U.groupby("idweb").indices
    u_cpv = U["ncpv"].values
    rule, chosen = [], []
    for tid, title_id, idweb, cpv in zip(M["tid"].values, M["title_id"].values, M["idweb"].values, M["cpv"].values):
        ui = units_of[idweb]
        if len(ui) == 1:
            rule.append("single"); chosen.append(ui[0]); continue
        s = (Ef[torch.as_tensor(ui, device=DEV)] @ E[title_id]).float().cpu().numpy()
        order = np.argsort(-s)
        same_cpv = ui[u_cpv[ui] == cpv]
        if s[order[0]] - s[order[1]] >= 0.01:
            rule.append("text"); chosen.append(ui[order[0]])
        elif len(same_cpv) == 1:
            rule.append("cpv"); chosen.append(same_cpv[0])
        else:
            rule.append("ambiguous"); chosen.append(ui[order[0]])
    M["rule"], M["u"] = rule, chosen
    M = M.drop(columns=["idweb", "ndate", "objet", "lot", "full", "ncpv", "n_lots"]).join(
        U[["idweb", "objet", "lot", "full", "ncpv", "n_lots"]], on="u")
    print("\nlot identification among contracts matched at >= 0.93:\n", M["rule"].value_counts().to_string())
    good = M[M["rule"] != "ambiguous"]
    print("same CPV as the notice lot, 8 digits:", f"{(good['cpv'] == good['ncpv']).mean():.1%}",
          "| 4 digits:", f"{(good['cpv'].str[:4] == good['ncpv'].str[:4]).mean():.1%}")
    print("days between notice and award (quantiles):", good["days"].quantile([.1, .5, .9]).tolist())
    for name in ("text", "cpv"):
        print(f"\n=== lot found by {name}")
        for _, x in M[M["rule"] == name].sample(5, random_state=2).iterrows():
            print(f"  [cpv {x['cpv']} / notice {x['ncpv']}]\n     award : {x['title'][:140]}\n     notice: {x['full'][:160]}")

    out = M[["tid", "sim", "rule", "idweb", "days", "full", "ncpv", "n_lots"]].reset_index(drop=True)
    prefix = "alt" if PERIOD == "test" else "trainalt"
    out.to_parquet(DATA / f"{prefix}_tenders.parquet", index=False)
    np.save(DATA / f"{prefix}_emb.npy", Ef[torch.as_tensor(M["u"].values.copy(), device=DEV)].cpu().numpy().astype(np.float16))
    print("\nsaved", len(out), "matched contracts")


if __name__ == "__main__":
    main()
