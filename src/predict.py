"""Muat models/model.pkl dan beri skor pengajuan baru.
Default: tandai `flag_rate` (5%) skor tertinggi per batch (tahan pergeseran skor antarbulan).
Opsi: --threshold untuk ambang tetap, --flag-rate untuk persentase lain.
Contoh (dari root repo):
    python -m src.predict --input data/pengajuan_baru.csv --output reports/skor.csv
"""
import argparse
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def load_model(path=ROOT / "models" / "model.pkl"):
    with open(path, "rb") as f:
        return pickle.load(f)   # dict: pipeline, threshold_valid, flag_rate, metadata


def score(df: pd.DataFrame, bundle=None, threshold=None, flag_rate=None) -> pd.DataFrame:
    bundle = bundle or load_model()
    s = bundle["pipeline"].predict_proba(df)[:, 1]
    if threshold is not None:                               # ambang tetap
        flag = s >= threshold
    else:                                                   # top-k% per batch
        rate = bundle["flag_rate"] if flag_rate is None else flag_rate
        k = max(1, int(np.ceil(rate * len(s))))
        flag = s >= np.sort(s)[-k]
    return pd.DataFrame({"fraud_score": s, "flag": flag.astype(int)}, index=df.index)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", default=str(ROOT / "reports" / "skor.csv"))
    ap.add_argument("--threshold", type=float, default=None)
    ap.add_argument("--flag-rate", type=float, default=None)
    a = ap.parse_args()
    res = score(pd.read_csv(a.input), threshold=a.threshold, flag_rate=a.flag_rate)
    res.to_csv(a.output, index=False)
    print(f"{len(res)} baris dinilai, {int(res.flag.sum())} ditandai -> {a.output}")
