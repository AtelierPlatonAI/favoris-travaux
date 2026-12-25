"""Tests of the matching lots on the firm pages: what `build_firm_files` writes in `match`, and what `check_firms`
refuses. `affinity.match_lots` is replaced by a fabricated frame, the history is a few fabricated contracts.

Run: python -m unittest discover tests
"""
import contextlib
import copy
import datetime
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

from pipeline import affinity, firms, live

TODAY = datetime.date(2026, 12, 17)

# Three real SIREN (valid Luhn key) and one that is not
ALPHA, BETA, GAMMA, BAD = "356000000", "552100554", "329338883", "123456789"
SIRENS = [ALPHA, BETA, GAMMA, BAD]
NAMES = {ALPHA: "ALPHA TRAVAUX", BETA: "BETA ROUTE"}
LONG_TITLE = "Réfection <b>de</b>\\nla toiture \u2013 " + "x" * 200
TITLES = ["Voirie du centre", LONG_TITLE, "Peinture de l'école"]

LOT_KEYS = ["tender", "lot", "title", "lot_title", "buyer", "dept", "published", "deadline", "trade", "bids",
            "dept_wins", "near_dept", "buyer_wins", "buyer_last_year", "closest"]


class FakeEngine:
    """The part of `Engine` read by the firm step. GAMMA has a single win, in an unknown department ("NA")."""

    na_dept = 2

    def __init__(self):
        # firm code, buyer code, department code, date, title id
        rows = [(0, 0, 0, "2025-03-01", 0), (0, 0, 0, "2025-06-01", 1), (0, 1, 1, "2024-05-01", 2),
                (1, 0, 0, "2025-04-01", 0), (2, 1, 2, "2024-02-01", 2), (3, 0, 0, "2024-02-01", 2)]
        f, b, d, date, title_id = (list(x) for x in zip(*rows))
        depts = ["59", "62", "NA"]
        self.df = pd.DataFrame({
            "f": f, "b": b, "d": d, "c": 0, "cpv4": "4523", "firm": [SIRENS[i] for i in f], "firm2": None,
            "firm3": None, "buyer": [["215900350", "216200410"][i] for i in b], "dept": [depts[i] for i in d],
            "date": pd.to_datetime(date), "known": pd.to_datetime(date), "amount": 1000.0, "title_id": title_id})
        self.titles = pd.DataFrame({"title": TITLES})

    def firm_siren(self, f):
        return np.asarray(SIRENS, dtype=object)[np.asarray(f)]


LOTS = pd.DataFrame({
    "qid": [0, 1], "idweb": ["26-1", "26-2"], "lot_n": [0, 3], "title": ["Réhabilitation\u2014école", "Voirie"],
    "lot_title": ["", "Lot 3 : Couverture"], "buyer_name": ["VILLE A", "VILLE B"], "dept": ["75", "59"],
    "published": ["2026-12-05", "2026-12-06"], "deadline": ["2027-01-11T11:00:00+00:00", "2027-01-12T11:00:00+00:00"]})

PAIRS = pd.DataFrame({"f": [0, 1, 0], "tid": [0, 0, 1], "rank": [2, 1, 1], "p": [0.2, 0.5, 0.4]})


def fake_match_lots(eng, T, lots, today):
    """ALPHA: two lots, best order first although its `trade` is lower. GAMMA: one lot, no department known."""
    rows = [
        # f, tid, trade, bids, dept_wins, near_dept, buyer_wins, buyer_last_year, closest_title_id, closest_year, total
        (0, 1, 0.7012, 5.24, 2, "", 2, 2025, 1, 2025, 18),
        (0, 0, 0.9149, 1.0, 0, "62", 0, 0, -1, 0, 18),
        (2, 0, 0.7999, 3.0, 0, "", 0, 0, 2, 2024, 1),
    ]
    return pd.DataFrame(rows, columns=affinity.COLUMNS)


def build(out: Path, match_lots=fake_match_lots) -> dict:
    with mock.patch.object(affinity, "match_lots", match_lots), contextlib.redirect_stdout(io.StringIO()):
        return firms.build_firm_files(FakeEngine(), pd.DataFrame(), PAIRS, LOTS, NAMES, {"215900350": "VILLE A"},
                                      TODAY, out)


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class BuildMatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        cls.stats = build(cls.out)
        cls.docs = {p.stem: read(p) for p in (cls.out / "firm").glob("*.json")}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_match_keeps_the_order_and_total(self):
        match = self.docs[ALPHA]["match"]
        self.assertEqual(match["total"], 18)
        self.assertEqual([lot["tender"] for lot in match["lots"]], ["26-2", "26-1"])
        self.assertEqual(list(match["lots"][0]), LOT_KEYS)

    def test_fields_of_a_lot(self):
        first, second = self.docs[ALPHA]["match"]["lots"]
        self.assertEqual(first, {
            "tender": "26-2", "lot": 3, "title": "Voirie", "lot_title": "Couverture", "buyer": "VILLE B", "dept": "59",
            "published": "2026-12-06", "deadline": "2027-01-12T11:00:00+00:00", "trade": 0.7, "bids": 5.2,
            "dept_wins": 2, "near_dept": "", "buyer_wins": 2, "buyer_last_year": 2025,
            "closest": {"title": live._clean_title(LONG_TITLE)[:live.EVIDENCE_TITLE_MAX], "year": 2025}})
        self.assertEqual(second["title"], "Réhabilitation-école")
        self.assertEqual((second["trade"], second["bids"], second["near_dept"]), (0.91, 1.0, "62"))
        self.assertIsNone(second["buyer_last_year"])
        self.assertIsNone(second["closest"])

    def test_firm_without_matching_lot(self):
        self.assertEqual(self.docs[BETA]["match"], {"total": 0, "lots": []})

    def test_open_has_no_lots(self):
        self.assertEqual(self.docs[ALPHA]["open"], {"candidate": 2, "top10": 2, "top1": 1})

    def test_index_and_excluded_firm(self):
        index = read(self.out / "firms.json")
        self.assertEqual(index["fields"], ["siren", "name", "dept", "wins", "top10", "top1", "match"])
        self.assertEqual({r[0]: r[6] for r in index["rows"]}, {ALPHA: 18, BETA: 0, GAMMA: 1})
        self.assertNotIn(BAD, self.docs)
        self.assertEqual(self.stats["lots_shown"], 3)

    def test_empty_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            stats = build(Path(tmp), lambda *a: fake_match_lots(*a).iloc[:0])
            self.assertEqual(stats["lots_shown"], 0)
            self.assertEqual(read(Path(tmp) / "firm" / f"{ALPHA}.json")["match"], {"total": 0, "lots": []})


class CheckFirmsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)
        build(self.out)
        self.tenders = {"26-1", "26-2"}

    def errors(self) -> list:
        found = []
        live.check_firms(self.out, self.tenders, found.append)
        return found

    def refused(self, path: Path, change, message: str):
        """`check_firms` reports `message` once `change` is applied to the document, which is then restored."""
        original = read(path)
        doc = copy.deepcopy(original)
        change(doc)
        path.write_text(json.dumps(doc), encoding="utf-8")
        with self.subTest(message=message, doc=path.name):
            errors = self.errors()
            self.assertTrue(any(message in e for e in errors), errors)
        path.write_text(json.dumps(original), encoding="utf-8")

    def test_valid_output(self):
        self.assertEqual(self.errors(), [])

    def test_unknown_department_tolerates_an_empty_near_dept(self):
        doc = read(self.out / "firm" / f"{GAMMA}.json")
        self.assertEqual(doc["profile"]["depts"], [])
        self.assertEqual(doc["match"]["lots"][0]["near_dept"], "")

    def test_match_refusals(self):
        path = self.out / "firm" / f"{ALPHA}.json"

        def lot(i, **values):
            return lambda d: d["match"]["lots"][i].update(values)

        bad = "match (total or lots missing"
        self.refused(path, lambda d: d.pop("match"), bad)
        self.refused(path, lambda d: d["match"].pop("total"), bad)
        self.refused(path, lambda d: d["match"].update(lots={}), bad)
        self.refused(path, lambda d: d["match"].update(lots=d["match"]["lots"][:1] * (affinity.MAX_LOTS + 1)), bad)
        for key in LOT_KEYS:
            self.refused(path, lambda d: d["match"]["lots"][0].pop(key), bad)
        for key, value in (("tender", 1), ("lot", "3"), ("title", None), ("trade", "0.8"), ("bids", None),
                           ("dept_wins", 1.5), ("near_dept", None), ("buyer_wins", True), ("buyer_last_year", "2025"),
                           ("closest", {"title": "x"}), ("closest", "x")):
            self.refused(path, lot(0, **{key: value}), bad)
        self.refused(path, lambda d: d["match"].update(total=1), "match.total under the number of lots")
        self.refused(path, lot(0, tender="26-9"), "tender missing from tenders.json")
        self.refused(path, lot(0, trade=affinity.MIN_TRADE - 0.01), "trade out of range")
        self.refused(path, lot(0, trade=1.01), "trade out of range")
        self.refused(path, lot(0, bids=0.9), "bids under 1")
        self.refused(path, lot(0, near_dept="62"), "near_dept inconsistent")
        self.refused(path, lot(1, near_dept=""), "near_dept inconsistent")
        self.refused(path, lot(1, buyer_last_year=2025), "a buyer_last_year and no buyer_wins")
        self.refused(path, lambda d: d["open"].update(lots=[]), "open.candidate, top10 or top1")
        self.refused(path, lambda d: d["open"].pop("top1"), "open.candidate, top10 or top1")

    def test_index_refusals(self):
        path = self.out / "firms.json"
        self.refused(path, lambda d: d["fields"].pop(), "bad generated_at, fields or rows")
        self.refused(path, lambda d: d["rows"][0].pop(), "wrong length or types")
        self.refused(path, lambda d: d["rows"][0].__setitem__(6, "18"), "wrong length or types")
        self.refused(path, lambda d: d["rows"][0].__setitem__(6, 17), "match differs from match.total")
        self.refused(path, lambda d: d["rows"].reverse(), "not sorted by wins")
        self.refused(path, lambda d: d["rows"].append(d["rows"][-1]), "duplicate siren")
        self.refused(path, lambda d: d["rows"].append(["000000018", "", "", 0, 0, 0, 0]), "without a file")

    def test_firm_file_refusals(self):
        path = self.out / "firm" / f"{ALPHA}.json"
        self.refused(path, lambda d: d.update(siren=BETA), "bad siren, name, hidden")
        self.refused(path, lambda d: d.update(hidden=True), "excluded firm")
        self.refused(path, lambda d: d.update(hidden=True), "lists an excluded firm")
        for key in ("wins", "wins_24m", "first", "last", "main_dept", "amount_median", "years", "depts", "trades",
                    "buyers", "partners"):
            wrong = 1 if key in ("first", "last", "main_dept") else "x"
            self.refused(path, lambda d: d["profile"].update({key: wrong}), "profile")
        self.refused(path, lambda d: d.update(competitors=[{}]), "competitors")
        rival = {"siren": BETA, "name": "", "strength": 0.1, "wins_36m": 3, "shared_buyers": 0, "buyers": [],
                 "markets": [], "ahead_open": 0, "example": None}
        unsorted = [rival, {**rival, "strength": 0.5}]
        self.refused(path, lambda d: d.update(competitors=unsorted), "not sorted by strength")
        self.refused(path, lambda d: d.update(competitors=[{**rival, "siren": BAD}]), "a competitor has no file")

    def test_unreadable_files(self):
        (self.out / "firm" / f"{ALPHA}.json").write_text("{", encoding="utf-8")
        self.assertTrue(any("cannot read" in e for e in self.errors()))
        (self.out / "firms.json").write_text("{", encoding="utf-8")
        self.assertTrue(any("firms.json: cannot read" in e for e in self.errors()))


if __name__ == "__main__":
    unittest.main()
