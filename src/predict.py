"""Muat models/model.pkl dan beri skor pengajuan baru.
Contoh (dari root repo):
    python -m src.predict --input data/pengajuan_baru.csv --output reports/skor.csv
"""
import argparse
import pickle
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def load_model(path=ROOT / "models" / "model.pkl"):
    with open(path, "rb") as f:
        return pickle.load(f)   # dict: pipeline, threshold, metadata


def score(df: pd.DataFrame, bundle=None, threshold=None) -> pd.DataFrame:
    bundle = bundle or load_model()
    thr = bundle["threshold"] if threshold is None else threshold
    out = pd.DataFrame(index=df.index)
    out["fraud_score"] = bundle["pipeline"].predict_proba(df)[:, 1]
    out["flag"] = (out["fraud_score"] >= thr).astype(int)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", default=str(ROOT / "reports" / "skor.csv"))
    ap.add_argument("--threshold", type=float, default=None)
    a = ap.parse_args()
    res = score(pd.read_csv(a.input), threshold=a.threshold)
    res.to_csv(a.output, index=False)
    print(f"{len(res)} baris dinilai, {int(res.flag.sum())} ditandai -> {a.output}")
