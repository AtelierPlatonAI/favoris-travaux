"""pipeline.affinity on a small made-up history: area, totals, corrected notices, odd values of the open data."""
import types
import unittest
from unittest import mock

import numpy as np
import pandas as pd
import torch

from pipeline import affinity as A


class FakeModel:
    """The trade score is the best similarity with a won title."""
    def predict(self, X):
        return X["smax"].to_numpy("float64")


def engine():
    # Three trades on three axes. Firm 0: roofs in 69, firm 1: roads in 06 (written "006"), firm 2: paint in 974
    depts = pd.Index(["69", "06", "006", "974", "NA"])
    df = pd.DataFrame({"f": [0, 0, 1, 2], "d": [0, 0, 2, 3], "r": [0, 0, 1, 2], "b": [0, 1, 2, 3], "title_id": [0, 0, 1, 2],
                       "cpv": ["45261000", "45261000", "45233000", "45442100"], "cpv4": ["4526", "4526", "4523", "4544"],
                       "date": pd.to_datetime(["2024-01-01"] * 4)})
    return types.SimpleNamespace(df=df, _depts=depts, dev="cpu"), torch.eye(3, 8)


class AffinityTest(unittest.TestCase):
    def setUp(self):
        self.eng, self.V = engine()
        self.hist = A.FirmHistory(self.eng, self.V, self.eng.df, np.eye(3, 8, dtype="float32"))

    def test_padded_department(self):
        self.assertEqual(self.hist.dept_wins[1, 1], 1)            # the win written "006" counts for "06"
        self.assertEqual(self.hist.km_min[1, 1], 0)
        self.assertEqual(self.hist.dept(np.array([99]))[0], 5)    # never seen: the extra row, far from everything
        self.assertGreater(self.hist.km_min[0, 5], A.AREA_KM)

    def test_every_lot_of_the_area_is_kept(self):
        # 400 roofs in 69, 1 roof overseas, 5 roads in 69: firm 0 matches exactly the 400 first lots
        L = pd.DataFrame({"d": [0] * 400 + [3] + [0] * 5, "r": 0, "b": 9, "cpv": "45261000"})
        El = torch.cat([self.V[[0] * 401], self.V[[1] * 5]])
        M = A.score_area(self.hist, El, L, FakeModel())
        self.assertEqual(set(M["f"]), {0})
        self.assertEqual(sorted(M["lot"]), list(range(400)))

    def test_no_pair_over_the_threshold(self):
        L = pd.DataFrame({"d": [0], "r": 0, "b": 9, "cpv": "45233000"})
        self.assertTrue(A.score_area(self.hist, self.V[[1]], L, FakeModel()).empty)

    def test_batches_give_the_same_pairs(self):
        L = pd.DataFrame({"d": [0] * 10, "r": 0, "b": 9, "cpv": "45261000"})
        El = self.V[[0, 1] * 5]
        whole = A.score_area(self.hist, El, L, FakeModel())
        with mock.patch.object(A, "BATCH", 3):
            pd.testing.assert_frame_equal(whole, A.score_area(self.hist, El, L, FakeModel()))

    def test_corrected_notice(self):
        lots = pd.DataFrame({"buyer_siren": "1", "title": ["École", "ECOLE ", "École", "École"],
                             "lot_title": ["Toiture", "toiture", "", ""], "lot_n": [1, 1, 2, 3],
                             "published": ["2026-12-01", "2026-12-05", "2026-12-01", "2026-12-01"],
                             "idweb": ["26-1", "26-2", "26-1", "26-1"]})
        self.assertEqual(A.latest_notices(lots).tolist(), [1, 2, 3])

    def test_same_lot_title_in_one_notice(self):
        lots = pd.DataFrame({"buyer_siren": "1", "title": "Travaux", "lot_title": "Secteur", "lot_n": [1, 2],
                             "published": "2026-12-01", "idweb": "26-1"})
        self.assertEqual(A.latest_notices(lots).tolist(), [0, 1])

    def test_usable_number_of_bids(self):
        df = pd.DataFrame({"offers": [0, 1, 21, 4, 4, 4, np.nan], "buyer": [1, 2, 3, 4, 4, 4, 5], "competitive": True,
                           "date": pd.Timestamp("2025-01-01")})
        self.assertEqual(A.with_bids(df).notna().tolist(), [False, True, False, False, False, False, False])

    def test_long_title_leaves_room_for_the_lot(self):
        text = A.lot_texts(pd.Series(["x" * 400, "Mairie"]), pd.Series(["Peinture", ""]))
        self.assertTrue(text[0].endswith(" - Peinture") and len(text[0]) <= A.TITLE_ROOM + 3)
        self.assertEqual(text[1], "Mairie")


if __name__ == "__main__":
    unittest.main()
