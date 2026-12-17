"""Shared paths and constants. Owned by the coordinator: do not edit from a worker branch."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("FAVORIS_DATA", ROOT / "data"))  # heavy files, not in git (release assets in CI)
MODELS_DIR = ROOT / "models"                                     # small files, committed
SITE_DATA = ROOT / "site" / "public" / "data"                    # JSON read by the site

EMB_MODEL = "intfloat/multilingual-e5-base"
EMB_REVISION = "d128750597153bb5987e10b1c3493a34e5a4502a"  # pinned: the stored title embeddings come from it
EMB_PREFIX = "query: "
EMB_MAX_LEN = 64
TEXT_MAX_CHARS = 300

# Candidate list validated on the val quarter (research/predict.py --cand=wide)
CAND = dict(buyer=200, dept_cpv4=100, dept=0, k_dept=300, knn_dept=100, k_region=300, knn_region=100)
NEG_PER_TENDER = 100
TRAIN_Q = ["2024-07-01", "2024-10-01", "2025-01-01", "2025-04-01", "2025-07-01"]
VALID_Q = ["2025-10-01"]
TEST_Q = ["2026-01-01", "2026-04-01", "2026-07-01", "2026-10-01"]

REGIONS = {
    "ARA": "01 03 07 15 26 38 42 43 63 69 73 74", "BFC": "21 25 39 58 70 71 89 90", "BRE": "22 29 35 56",
    "CVL": "18 28 36 37 41 45", "COR": "20 2A 2B", "GES": "08 10 51 52 54 55 57 67 68 88",
    "HDF": "02 59 60 62 80", "IDF": "75 77 78 91 92 93 94 95", "NOR": "14 27 50 61 76",
    "NAQ": "16 17 19 23 24 33 40 47 64 79 86 87", "OCC": "09 11 12 30 31 32 34 46 48 65 66 81 82",
    "PDL": "44 49 53 72 85", "PAC": "04 05 06 13 83 84",
}
REGION_OF = {d: r for r, ds in REGIONS.items() for d in ds.split()}
