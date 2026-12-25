"""Matching lots of a firm: how much an open lot looks like the contracts it wins, and how many bids to expect.

See "Matching lots on the firm pages" in CONTRACT.md. Stub: the real module comes from the coordinator.
"""
import pandas as pd

MIN_TRADE = 0.70   # lots under this trade score are not shown
MAX_LOTS = 15      # lots written per firm
COLUMNS = ["f", "tid", "trade", "bids", "dept_wins", "near_dept", "buyer_wins", "buyer_last_year", "closest_title_id",
           "closest_year", "total"]


def match_lots(eng, T: pd.DataFrame, lots: pd.DataFrame, today) -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype="object" if c == "near_dept" else "float64" if c in ("trade", "bids") else "int64")
                         for c in COLUMNS})
