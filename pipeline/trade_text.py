"""Titles read by trade: e5 fine-tuned so that the titles won by one firm are close to each other.

The base model puts "faux plafonds" close to "ravalement" because both are building works. This one was trained on pairs
of titles won by the same firm with different buyers (contracts public before 2025), against the other lots of the same
operations: see research/finetune_trade.py. Only `pipeline.affinity` uses it, the favorites keep the base model.

Files of the data directory (release assets):
- e5-trade.tar: the model (half precision weights, tokenizer)
- title_emb_trade.npy: float16 vectors of titles.parquet, same order; title_emb_trade.json: {"rows", "sha256"} of the
  titles they were computed from

    python -m pipeline.trade_text --data-dir data     # embed the titles added by the weekly update
"""
import argparse
import hashlib
import json
import os
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from pipeline.config import DATA_DIR, EMB_MAX_LEN, EMB_PREFIX, TEXT_MAX_CHARS

MODEL_TAR, VECTORS, STAMP = "e5-trade.tar", "title_emb_trade.npy", "title_emb_trade.json"
MAX_NEW = 60_000   # titles embedded in one run: far more than a weekly update, about 15 minutes on a CPU runner


def _digest(titles) -> str:
    h = hashlib.sha256()
    for t in titles:
        h.update(str(t).encode("utf-8") + b"\n")
    return h.hexdigest()


def embed(texts: list[str], data_dir: Path) -> np.ndarray:
    """L2-normalised vectors (float32) of the texts."""
    from sentence_transformers import SentenceTransformer
    data_dir = Path(data_dir)
    folder = data_dir / "e5-trade"
    if not (folder / "model.safetensors").exists():
        with tarfile.open(data_dir / MODEL_TAR) as tar:
            tar.extractall(data_dir, filter="data")
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = SentenceTransformer(str(folder), device=dev)
    model = model.half() if dev == "cuda" else model.float()   # half precision is very slow on a CPU
    model.max_seq_length = EMB_MAX_LEN
    out = model.encode([EMB_PREFIX + t[:TEXT_MAX_CHARS] for t in texts], batch_size=256 if dev == "cuda" else 64,
                       normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True)
    return np.asarray(out, dtype=np.float32)


def title_vectors(data_dir: Path, titles: list[str]) -> np.ndarray:
    """Vectors (float16) of the titles of titles.parquet. The ones added since the file was written are embedded, and
    the file is updated."""
    data_dir = Path(data_dir)
    E, stamp = np.load(data_dir / VECTORS), json.loads((data_dir / STAMP).read_text())
    n = len(E)
    if stamp["rows"] != n or n > len(titles) or stamp["sha256"] != _digest(titles[:n]):
        raise RuntimeError(f"{VECTORS} was not computed from this titles.parquet")
    if n < len(titles):
        new = titles[n:]
        if len(new) > MAX_NEW:
            raise RuntimeError(f"{len(new)} titles without a vector: run pipeline.trade_text on a GPU first")
        print(f"embedding {len(new)} new titles by trade")
        E = np.concatenate([E, embed(new, data_dir).astype("float16")])
        save(data_dir, E, titles)
    return E


def save(data_dir: Path, E: np.ndarray, titles: list[str]) -> None:
    assert len(E) == len(titles)
    data_dir = Path(data_dir)
    tmp = data_dir / f".{VECTORS}.tmp"
    with open(tmp, "wb") as fh:
        np.save(fh, E.astype("float16"))
    os.replace(tmp, data_dir / VECTORS)
    (data_dir / STAMP).write_text(json.dumps({"rows": len(E), "sha256": _digest(titles)}) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = ap.parse_args()
    titles = pd.read_parquet(args.data_dir / "titles.parquet")["title"].tolist()
    print("titles with a vector:", len(title_vectors(args.data_dir, titles)))


if __name__ == "__main__":
    main()
