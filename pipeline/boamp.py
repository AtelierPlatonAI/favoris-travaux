"""Open works tenders from BOAMP: download (Opendatasoft export) and parse into one row per (notice, lot).

Run: python -m pipeline.boamp --out <directory>   (writes notices.jsonl and lots.parquet)
"""
import argparse
import datetime
import gzip
import html
import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zoneinfo
from pathlib import Path

import pandas as pd

from pipeline.departments import norm_dept

EXPORT_URL = "https://boamp-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/boamp/exports/jsonl"
SELECT = ("idweb,objet,dateparution,datelimitereponse,nomacheteur,code_departement,famille,type_procedure,"
          "procedure_libelle,descripteur_libelle,url_avis,donnees")
USER_AGENT = "favoris-travaux"
PARIS = zoneinfo.ZoneInfo("Europe/Paris")
MAX_TRIES = 7           # the BOAMP API has outages of several minutes: wait up to 25 minutes in all
LOT_TITLE_MAX = 200

# DECP procedure labels (the ones of the training set)
P_ADAPTED = "Procédure adaptée"
P_OPEN = "Appel d'offres ouvert"
P_RESTRICTED = "Appel d'offres restreint"
P_NEGOTIATED = "Procédure avec négociation"
P_DIALOGUE = "Dialogue compétitif"

# BOAMP type_procedure to DECP label, for notices that are not national simplified or MAPA notices.
# Anything else (AUTRE, DSP, PARTENARIAT_INNOVATION, empty) is left undetermined.
TYPE_TO_PROC = {
    "OUVERT": P_OPEN,
    "RESTREINT": P_RESTRICTED,
    "NEGOCIE": P_NEGOTIATED,
    "DIALOGUE": P_DIALOGUE,
}
# The national simplified notice (famille FNS) and the MAPA notice are below-threshold forms. Measured on 1,500
# notices linked to their award (DECP): 96 % of the FNS notices are awarded as "Procédure adaptée", whatever
# BOAMP calls the procedure ("Procédure Ouverte"), so they take the adapted label.
ADAPTED_FAMILIES = {"FNS", "MAPA"}
# Display label of the procedure, French, from the BOAMP libellé when nothing better is known
DISPLAY = {
    "OUVERT": "Procédure ouverte",
    "RESTREINT": "Procédure restreinte",
    "NEGOCIE": "Procédure avec négociation",
    "DIALOGUE": "Dialogue compétitif",
    "PROCEDURE_ADAPTE": "Procédure adaptée",
    "PARTENARIAT_INNOVATION": "Partenariat d'innovation",
}


# ---------------------------------------------------------------------------------------------------------------
# Download

def _open_stream(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
    resp = urllib.request.urlopen(req, timeout=90)
    if (resp.headers.get("Content-Encoding") or "").lower() == "gzip":
        return resp, gzip.GzipFile(fileobj=resp)
    return resp, resp


def fetch_open_notices(today: datetime.date, out_path: Path, max_tries: int = MAX_TRIES) -> int:
    """Download the open works tenders (deadline today or later) as JSONL. Returns the number of notices."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    where = f"type_marche='TRAVAUX' and nature='APPEL_OFFRE' and datelimitereponse>=date'{today.isoformat()}'"
    url = EXPORT_URL + "?" + urllib.parse.urlencode({"where": where, "select": SELECT})
    tmp = out_path.with_name(out_path.name + ".part")
    for attempt in range(1, max_tries + 1):
        resp = None
        try:
            resp, stream = _open_stream(url)
            n = 0
            with open(tmp, "wb") as fh:
                for line in stream:
                    if line.strip():
                        fh.write(line if line.endswith(b"\n") else line + b"\n")
                        n += 1
            resp.close()
            tmp.replace(out_path)
            return n
        except (urllib.error.URLError, http.client.HTTPException, OSError, EOFError) as exc:
            code = getattr(exc, "code", None)
            if code is not None and code < 500 and code != 429:
                raise  # client error that a retry will not fix
            if attempt == max_tries:
                raise
            wait = min(30 * 2 ** (attempt - 1), 600)
            print(f"download failed ({type(exc).__name__}), retry {attempt}/{max_tries - 1} in {wait}s")
            time.sleep(wait)
        finally:
            if resp is not None:
                resp.close()
    raise RuntimeError("unreachable")


# ---------------------------------------------------------------------------------------------------------------
# Parsing (logic copied from research/boamp_check.py)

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
    """Return (buyer siret, [(lot title or '', cpv, lot number or None)], procedure keys) for one BOAMP notice.

    The lot number is the one written in the notice (eForms lot id, or a leading "Lot 3 :" in the description);
    None when there is none. The procedure keys are the keys starting with "procedure" in the FNSimple form.
    """
    if j is None:
        try:
            j = json.loads(rec.get("donnees") or "{}")
        except json.JSONDecodeError:
            return None, [], []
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
                    lots.append((title, cpv, _number_in_title(title)))
        return siret, lots or [("", main_cpv, None)], []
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
                lots.append((str(title), cpv, _number_in_title(str(title))))
        proc = (f.get("initial") or {}).get("procedure") or {}
        keys = [k for k in proc if k.startswith("procedure")] if isinstance(proc, dict) else []
        return siret, lots or [("", main_cpv, None)], keys
    if "MAPA" in j:
        # Small national notices: no buyer SIRET and no CPV, lots under initial/lots/lot
        lots = []
        for one in as_list((((j["MAPA"] or {}).get("initial") or {}).get("lots") or {}).get("lot")):
            if isinstance(one, dict):
                title = str(text_of(one.get("description") or ""))
                num = re.sub(r"\D", "", str(one.get("numLot") or ""))[:3]
                lots.append((title, "", int(num) if num else _number_in_title(title)))
        return "", lots or [("", "", None)], []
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
            m = re.search(r"(\d+)\s*$", text_of(lot.get("cbc:ID")))  # "LOT-0003"
            lots.append((text_of(p.get("cbc:Name")), cpv, int(m.group(1)) if m else None))
        return siret, lots or [("", main_cpv, None)], []
    return None, [], []


def buyer_postcode(j: dict) -> str:
    """Postal code of the buyer when the notice gives it, "" otherwise."""
    if "FNSimple" in j:
        org = j["FNSimple"].get("organisme") or {}
        return re.sub(r"\D", "", str(org.get("cp") or ""))[:5]
    if "MAPA" in j:
        adr = ((j["MAPA"] or {}).get("organisme") or {}).get("adr") or {}
        return re.sub(r"\D", "", str(adr.get("cp") or ""))[:5] if isinstance(adr, dict) else ""
    if "EFORMS" in j:
        cn = next(iter(j["EFORMS"].values()))
        party = as_list(cn.get("cac:ContractingParty"))
        ident = ((party[0].get("cac:Party") or {}).get("cac:PartyIdentification") or {}) if party else {}
        ref = text_of(ident.get("cbc:ID")) if isinstance(ident, dict) else ""
        for org in find_all(cn.get("ext:UBLExtensions"), "efac:Company", []):
            for c in as_list(org):
                pid = c.get("cac:PartyIdentification") if isinstance(c, dict) else None
                if ref and isinstance(pid, dict) and text_of(pid.get("cbc:ID")) == ref:
                    zones = find_all(c.get("cac:PostalAddress"), "cbc:PostalZone", [])
                    return re.sub(r"\D", "", text_of(zones[0]) if zones else "")[:5]
    return ""


def deadline_utc(rec: dict, j: dict) -> str:
    """Deadline as an ISO instant in UTC, "" when missing.

    Outside eForms, BOAMP stores the Paris wall-clock time and labels it UTC ("12:00:00+00:00" for noon in Paris).
    """
    raw = rec.get("datelimitereponse") or ""
    try:
        d = datetime.datetime.fromisoformat(raw)
    except ValueError:
        return ""
    if "EFORMS" not in j:
        d = d.replace(tzinfo=PARIS)
    elif d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d.astimezone(datetime.timezone.utc).isoformat()


def pick_dept(codes: list, postcode: str) -> tuple[str, list, bool]:
    """Department of a notice, the departments it lists, and whether the choice is certain.

    BOAMP lists the department of the works together with neighbouring departments where the notice is also
    shown, sorted by code: the first one is often the wrong one. The buyer postal code decides when it is in the list.
    """
    codes = [c for c in dict.fromkeys(norm_dept(c) for c in codes) if c != "NA"]
    cp_dept = "NA"
    if len(postcode) == 5:
        cp_dept = norm_dept(postcode[:3] if postcode[:2] in ("97", "98") else postcode[:2])
    if cp_dept != "NA" and (cp_dept in codes or not codes):
        return cp_dept, codes, True
    if len(codes) == 1:
        return codes[0], codes, True
    if not codes:
        return "NA", codes, False
    return codes[0], codes, False


# "Lot 3 : ...", "Lot n°3 - ...", "03 : ...", "2) ...". A bare leading number needs a separator after it.
_LOT_NUM = re.compile(r"^\s*(?:lot\s*(?:n\s*[°ºo]?\s*|num[ée]ro\s*)?(\d{1,3})\b|(\d{1,3})\s*[:)\-.])", re.IGNORECASE)


def _number_in_title(title: str):
    m = _LOT_NUM.match(title or "")
    return int(m.group(1) or m.group(2)) if m else None


def _lot_numbers(numbers: list) -> list[int]:
    """Numbers written in the notice when they are all present, positive and distinct; else positions from 1."""
    if all(n is not None and n >= 1 for n in numbers) and len(set(numbers)) == len(numbers):
        return list(numbers)
    return list(range(1, len(numbers) + 1))


def proc_of(rec: dict, keys: list) -> str:
    """DECP procedure label of a notice, "" when it cannot be determined."""
    if rec.get("famille") in ADAPTED_FAMILIES or any(k.startswith("procedureAdaptee") for k in keys):
        return P_ADAPTED
    if rec.get("type_procedure") == "PROCEDURE_ADAPTE":
        return P_ADAPTED
    return TYPE_TO_PROC.get(rec.get("type_procedure") or "", "")


def procedure_display(rec: dict, keys: list) -> str:
    """French procedure label shown on the site."""
    if "procedureAdapteeO" in keys:
        return "Procédure adaptée ouverte"
    if "procedureAdapteeR" in keys:
        return "Procédure adaptée restreinte"
    if rec.get("famille") == "MAPA":
        return "Procédure adaptée"
    shown = DISPLAY.get(rec.get("type_procedure") or "")
    if shown:
        return shown
    libelle = (rec.get("procedure_libelle") or "").strip()
    if not libelle or libelle.lower() == "procédure nc":
        return "Procédure non précisée"
    return libelle[:1].upper() + libelle[1:].lower()


def parse_notices(path: Path, keep_without_siret: bool = False) -> pd.DataFrame:
    """One row per (notice, lot) from the downloaded JSONL.

    Notices without a 14-digit buyer SIRET are dropped, unless `keep_without_siret` is true: they are then kept
    with `buyer_siren` = "".
    """
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            try:
                j = json.loads(rec.get("donnees") or "{}")
            except json.JSONDecodeError:
                continue
            siret, lots, keys = parse_notice(rec, j)
            siret = re.sub(r"\D", "", siret or "")
            if len(siret) not in (9, 14):  # a 9-digit SIREN is enough
                if not keep_without_siret or not lots:
                    continue
                siret = ""
            title = " ".join(html.unescape(rec.get("objet") or "").split())  # the export keeps some HTML entities
            lots = [(" ".join(html.unescape(t).split())[:LOT_TITLE_MAX], re.sub(r"\D", "", c or "")[:8], n) for t, c, n in lots]
            # A lot titled like the notice is not a named lot
            lots = [("" if t.lower() == title.lower() else t, c if len(c) == 8 else "", n) for t, c, n in lots]
            if not any(t for t, _, _ in lots):
                lots = [("", lots[0][1], 0)]  # no named lot: a single row, lot_n 0
                numbers = [0]
            else:
                numbers = _lot_numbers([n for _, _, n in lots])
            dept, dept_codes, dept_sure = pick_dept(rec.get("code_departement") or [], buyer_postcode(j))
            base = {
                "idweb": rec["idweb"], "published": rec.get("dateparution") or "",
                "deadline": deadline_utc(rec, j), "buyer_name": html.unescape(rec.get("nomacheteur") or ""),
                "buyer_siren": siret[:9], "dept": dept, "dept_codes": dept_codes, "dept_sure": dept_sure, "title": title,
                "proc": proc_of(rec, keys), "procedure": procedure_display(rec, keys),
                "url": rec.get("url_avis") or "", "trades": list(rec.get("descripteur_libelle") or []),
            }
            for (lot_title, cpv, _), n in zip(lots, numbers):
                rows.append({**base, "lot_n": n, "lot_title": lot_title, "cpv": cpv,
                             "text": f"{title} - {lot_title}" if lot_title else title})
    cols = ["idweb", "published", "deadline", "buyer_name", "buyer_siren", "dept", "dept_codes", "dept_sure", "title",
            "lot_n", "lot_title", "cpv", "proc", "procedure", "url", "trades", "text"]
    df = pd.DataFrame(rows, columns=cols)
    return df.drop_duplicates(["idweb", "lot_n"]).reset_index(drop=True)


# ---------------------------------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True, help="output directory")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    notices = args.out / "notices.jsonl"
    n = fetch_open_notices(datetime.date.today(), notices)
    print("notices downloaded:", n)
    fam = {}
    with open(notices, encoding="utf-8") as fh:
        for line in fh:
            f = json.loads(line).get("famille")
            fam[f] = fam.get(f, 0) + 1
    print("notices per family:", fam)
    df = parse_notices(notices)
    df.to_parquet(args.out / "lots.parquet", index=False)
    per_notice = df.groupby("idweb").size()
    print("notices kept (buyer SIRET with 14 digits):", df["idweb"].nunique(), "| rows:", len(df))
    print("lots per notice:\n" + per_notice.clip(upper=10).value_counts().sort_index().rename(lambda k: f"{k}{'+' if k == 10 else ''}").to_string())
    print("proc:\n" + df["proc"].replace("", "(empty)").value_counts().to_string())
    print("procedure shown:\n" + df.drop_duplicates("idweb")["procedure"].value_counts().to_string())
    print("top 10 departments (rows):\n" + df["dept"].value_counts().head(10).to_string())
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 50):
        print(df.sample(5, random_state=0).to_string())


if __name__ == "__main__":
    main()
