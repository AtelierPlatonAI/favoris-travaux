"""Fine-tune e5 on the titles won by the same firm, for the trade score of the firm pages (pipeline/trade_text.py).

Contrastive training (InfoNCE, temperature 0.05) on the contracts public before 2025-01-01: the quarters used to train,
tune and test `pipeline.affinity` come after.
- positive pair: two titles won by one firm with two different buyers, half of the time of the same CPV class;
- hard negative: another lot of the same operation (same buyer, same day), won by another firm;
- other titles of the batch: negatives, except the ones of the same firm.

About 15 minutes on a 24 GB GPU. Writes e5-trade.tar, title_emb_trade.npy and title_emb_trade.json in the data
directory.

    python -m research.finetune_trade --data-dir data
"""
import argparse
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

from pipeline import trade_text
from pipeline.config import DATA_DIR, EMB_MAX_LEN, EMB_MODEL, EMB_PREFIX, EMB_REVISION, TEXT_MAX_CHARS

CUTOFF = "2025-01-01"
PER_FIRM = 12      # most anchors per firm, so that the largest firms do not dominate
BATCH, TEMPERATURE, LR, WARMUP = 128, 0.05, 2e-5, 200


def make_pairs(data_dir: Path, rng) -> np.ndarray:
    """Rows (anchor title, positive title, hard negative title or -1, firm code)."""
    df = pd.read_parquet(data_dir / "works.parquet")
    pub = df["pubdate"].where(df["pubdate"] <= pd.Timestamp.now())
    df["known"] = pub.fillna(df["date"]).where(lambda k: k >= df["date"], df["date"])
    H = df[df["known"] < CUTOFF].drop_duplicates(["firm", "title_id"]).reset_index(drop=True)
    H["cpv4"], H["fc"] = H["cpv"].str[:4], pd.factorize(H["firm"])[0]
    several = H.groupby("fc")["buyer"].transform("nunique") >= 2
    A = H[several].assign(u=rng.random(int(several.sum())))
    A = A[A.groupby("fc")["u"].rank() <= PER_FIRM]
    by_firm = {f: (g["title_id"].values, g["buyer"].values, g["cpv4"].values) for f, g in H[several].groupby("fc")}
    by_operation = {k: (g["title_id"].values, g["fc"].values) for k, g in H.groupby(["buyer", "date"])
                    if g["fc"].nunique() > 1}
    rows = []
    for r in A.itertuples():
        t, b, c = by_firm[r.fc]
        other = b != r.buyer
        if not other.any():
            continue
        same = other & (c == r.cpv4)
        positive = rng.choice(t[same] if same.any() and rng.random() < 0.5 else t[other])
        negative, operation = -1, by_operation.get((r.buyer, r.date))
        if operation is not None:
            pool = operation[0][(operation[1] != r.fc) & (operation[0] != r.title_id)]
            if len(pool):
                negative = rng.choice(pool)
        rows.append((r.title_id, positive, negative, r.fc))
    R = np.array(rows, dtype=np.int64)
    rng.shuffle(R)
    return R


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--steps", type=int, default=3000)
    args = ap.parse_args()
    torch.manual_seed(0)
    titles = pd.read_parquet(args.data_dir / "titles.parquet")["title"].tolist()
    R = make_pairs(args.data_dir, np.random.default_rng(0))
    print(len(R), "pairs,", round(float((R[:, 2] >= 0).mean()), 2), "with a hard negative", flush=True)

    tok = AutoTokenizer.from_pretrained(EMB_MODEL, revision=EMB_REVISION)
    net = AutoModel.from_pretrained(EMB_MODEL, revision=EMB_REVISION).cuda()
    torch.nn.Module.train(net, True)   # not net.train(): it would fetch optional kernels from the Hugging Face Hub

    def encode(ids) -> torch.Tensor:
        batch = tok([EMB_PREFIX + titles[i][:TEXT_MAX_CHARS] for i in ids], padding=True, truncation=True,
                    max_length=EMB_MAX_LEN, return_tensors="pt").to("cuda")
        with torch.autocast("cuda", dtype=torch.bfloat16):
            hidden = net(**batch).last_hidden_state
        mask = batch.attention_mask[..., None]
        return F.normalize((hidden.float() * mask).sum(1) / mask.sum(1), dim=1)

    opt = torch.optim.AdamW(net.parameters(), lr=LR, weight_decay=0.01)
    plan = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, s / WARMUP) * max(0.0, 1 - s / args.steps))
    y = torch.arange(BATCH, device="cuda")
    for step in range(args.steps):
        q = R[np.arange(step * BATCH, (step + 1) * BATCH) % len(R)]
        hard = q[q[:, 2] >= 0]
        e = encode(np.concatenate([q[:, 0], q[:, 1], hard[:, 2]]))
        S = e[:BATCH] @ e[BATCH:].T / TEMPERATURE
        firm = torch.as_tensor(np.concatenate([q[:, 3], np.full(len(hard), -1)]), device="cuda")
        same = firm[:BATCH, None] == firm[None, :]
        same[y, y] = False
        loss = F.cross_entropy(S.masked_fill(same, -1e4), y)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        opt.step()
        plan.step()
        opt.zero_grad(set_to_none=True)
        if step % 500 == 499:
            print(step + 1, "loss", round(loss.item(), 3), flush=True)

    torch.nn.Module.train(net, False)
    folder = args.data_dir / "e5-trade"
    net.half().save_pretrained(folder)
    tok.save_pretrained(folder)
    with tarfile.open(args.data_dir / trade_text.MODEL_TAR, "w") as tar:
        tar.add(folder, arcname="e5-trade")
    trade_text.save(args.data_dir, trade_text.embed(titles, args.data_dir), titles)


if __name__ == "__main__":
    main()
