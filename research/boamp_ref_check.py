"""Second way to link a 2026 award (DECP) to its BOAMP tender notice: the buyer's own reference number.

boamp_check.py links by title similarity, so it only keeps pairs whose titles already look alike.
Here the link does not use the text, which gives an unbiased view of how far the two titles differ.

Outputs: data/ref_tenders.parquet, data/ref_emb.npy (same layout as alt_tenders / alt_emb)
Run: .venv/bin/python test/boamp_ref_check.py
"""
import json
import re

import numpy as np
import pandas as pd
import torch
from sentence_transformers import SentenceTransformer

from boamp_check import DATA, EMB_MODEL, PERIOD, find_all, iter_notices, parse_notice, select_contracts, text_of


def norm(x):
    return re.sub(r"[^A-Z0-9]", "", str(x or "").upper())


def main():
    rows = []
    for rec, j in iter_notices():
        if PERIOD == "test" and rec["dateparution"] < "2025-01-01":
            continue  # keep the test linking identical to the first run
        ref = ""
        if "FNSimple" in j:
            ref = ((j["FNSimple"].get("initial") or {}).get("communication") or {}).get("identifiantInterne") or ""
        elif "EFORMS" in j:
            ref = text_of((next(iter(j["EFORMS"].values())).get("cac:ProcurementProject") or {}).get("cbc:ID"))
        elif "IDENTITE" in j:
            # Old format: the buyer's reference, when given, is stored under one of these keys
            for key in ("REFERENCE_MARCHE", "NUM_REFERENCE", "REF_MARCHE", "NUMERO_REFERENCE", "IDENTIFIANT_INTERNE"):
                found = find_all(j, key, [])
                if found:
                    ref = text_of(found[0])
                    break
        siret, lots = parse_notice(rec, j)
        siret = re.sub(r"\D", "", siret or "")
        if len(siret) == 14 and ref:
            rows.append((rec["idweb"], rec["dateparution"], siret[:9], norm(ref), rec.get("objet") or "", lots))
    N = pd.DataFrame(rows, columns=["idweb", "ndate", "buyer", "ref", "objet", "lots"])
    N["ndate"] = pd.to_datetime(N["ndate"])
    # A reference must be specific: at least 7 characters, or 6 with a letter, and some digits
    N = N[N["ref"].str.contains(r"\d{3}") & ((N["ref"].str.len() >= 7) | ((N["ref"].str.len() == 6) & N["ref"].str.contains("[A-Z]")))]

    df = pd.read_parquet(DATA / "works.parquet")
    titles = pd.read_parquet(DATA / "titles.parquet")
    T = df.loc[select_contracts(df), ["buyer", "date", "id", "title_id", "cpv"]].copy()
    T["tid"] = T.index
    T["nid"] = T["id"].map(norm)
    m = T.merge(N, on="buyer")
    gap = (m["date"] - m["ndate"]).dt.days
    m = m[(gap >= 7) & (gap <= 400)]
    m = m[[a in b or b in a for a, b in zip(m["ref"], m["nid"])]]
    m = m[m.groupby("tid")["idweb"].transform("nunique") == 1].drop_duplicates("tid").reset_index(drop=True)
    print("notices with a specific reference:", len(N), "| test contracts linked by reference:", len(m),
          f"({len(m) / len(T):.1%} of the test)")

    model = SentenceTransformer(EMB_MODEL, device="cuda")
    model.max_seq_length = 64
    model.half()

    def enc(texts):
        return torch.from_numpy(model.encode(["query: " + t[:300] for t in texts], batch_size=512,
                                             normalize_embeddings=True, show_progress_bar=False)).cuda().half()

    E = torch.from_numpy(np.load(DATA / "title_emb.npy")).cuda()
    out, embs = [], []
    for tid, title_id, cpv, objet, lots in zip(m["tid"], m["title_id"], m["cpv"], m["objet"], m["lots"]):
        lots = [(l.strip(), c) for l, c in lots]
        named = [(l, c) for l, c in lots if l and l.lower() != objet.lower()]
        if len(named) <= 1:
            # No named lot, or a single one: nothing to choose
            full = objet + " - " + named[0][0] if named else objet
            ncpv, rule = (named[0][1] if named else (lots[0][1] if lots else "")), "single"
            e = enc([full])
            best = float((enc([full, objet]) @ E[title_id]).float().max())
        else:
            texts = [objet + " - " + l for l, _ in named]
            e_all = enc(texts)
            s_full = (e_all @ E[title_id]).float().cpu().numpy()
            s_any = float(max(s_full.max(), float((enc([objet] + [l for l, _ in named]) @ E[title_id]).float().max())))
            order = np.argsort(-s_full)
            same = [i for i, (_, c) in enumerate(named) if c == cpv]
            if len(order) > 1 and s_full[order[0]] - s_full[order[1]] >= 0.01:
                i, rule = int(order[0]), "text"
            elif len(same) == 1:
                i, rule = same[0], "cpv"
            else:
                i, rule = int(order[0]), "ambiguous"
            full, ncpv, e, best = texts[i], named[i][1], e_all[i:i + 1], s_any
        out.append((tid, best, rule, full, re.sub(r"\D", "", ncpv or "")[:8], len(lots)))
        embs.append(e[0].cpu().numpy())
    R = pd.DataFrame(out, columns=["tid", "sim", "rule", "full", "ncpv", "n_lots"])
    print("similarity between award title and notice, quantiles:", R["sim"].quantile([.05, .1, .25, .5, .75]).round(3).tolist())
    for thr in (0.96, 0.93, 0.90, 0.85):
        print(f"  similarity >= {thr}: {(R['sim'] >= thr).mean():.1%}")
    print("lot identification:\n", R["rule"].value_counts().to_string())
    cp = df.loc[R["tid"], "cpv"].values
    print("same CPV, 8 digits:", f"{(cp == R['ncpv'].values).mean():.1%}", "| 4 digits:",
          f"{(pd.Series(cp).str[:4].values == R['ncpv'].str[:4].values).mean():.1%}")
    prefix = "ref" if PERIOD == "test" else "trainref"
    R.to_parquet(DATA / f"{prefix}_tenders.parquet", index=False)
    np.save(DATA / f"{prefix}_emb.npy", np.stack(embs).astype(np.float16))
    print("saved", len(R))


if __name__ == "__main__":
    main()
