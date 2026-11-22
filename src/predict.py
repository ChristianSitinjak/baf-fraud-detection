"""Muat models/model.pkl dan beri skor pengajuan baru. Ada DUA aturan penandaan:

1) Per batch (default): tandai `flag_rate` (5%) skor tertinggi dalam satu batch. Butuh peringkat seluruh batch,
   jadi hanya dipakai jika batch >= `min_batch_size` pengajuan. Tanpa label; FPR terkontrol (~<= 5%),
   TPR bergantung komposisi batch.
2) Ambang tetap (--threshold): skor >= ambang. Bisa untuk satu pengajuan, tetapi FPR bergeser antarbulan
   (9% di bulan uji untuk `threshold_valid`), jadi ambang perlu dikalibrasi ulang dengan data berlabel terbaru.

Contoh (dari root repo):
    python -m src.predict --input data/pengajuan_baru.csv --output reports/skor.csv            # per batch
    python -m src.predict --input satu_pengajuan.csv --threshold 0.0317                        # ambang tetap
"""
import argparse
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def load_model(path=ROOT / "models" / "model.pkl"):
    with open(path, "rb") as f:
        return pickle.load(f)   # dict: pipeline, threshold_valid, flag_rate, min_batch_size, metadata


def score(df: pd.DataFrame, bundle=None, threshold=None, flag_rate=None) -> pd.DataFrame:
    bundle = bundle or load_model()
    s = bundle["pipeline"].predict_proba(df)[:, 1]
    if threshold is not None:                                # aturan 2: ambang tetap
        flag = s >= threshold
    else:                                                    # aturan 1: peringkat per batch
        min_n = bundle.get("min_batch_size", 1000)
        if len(s) < min_n:
            raise ValueError(
                f"Batch terlalu kecil ({len(s)} < {min_n}) untuk aturan 'top-{bundle['flag_rate']:.0%} per batch'. "
                f"Beri ambang tetap lewat threshold/--threshold (mis. threshold_valid={bundle['threshold_valid']:.4f}).")
        rate = bundle["flag_rate"] if flag_rate is None else flag_rate
        k = max(1, int(np.ceil(rate * len(s))))
        flag = s >= np.sort(s)[-k]
    return pd.DataFrame({"fraud_score": s, "flag": flag.astype(int)}, index=df.index)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", default=str(ROOT / "reports" / "skor.csv"))
    ap.add_argument("--threshold", type=float, default=None, help="ambang tetap (menonaktifkan aturan per batch)")
    ap.add_argument("--flag-rate", type=float, default=None, help="persentase teratas per batch (default dari model)")
    a = ap.parse_args()
    try:
        res = score(pd.read_csv(a.input), threshold=a.threshold, flag_rate=a.flag_rate)
    except ValueError as e:
        sys.exit(f"PERINGATAN: {e}")
    res.to_csv(a.output, index=False)
    print(f"{len(res)} baris dinilai, {int(res.flag.sum())} ditandai -> {a.output}")
