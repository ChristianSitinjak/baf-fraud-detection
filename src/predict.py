"""Muat models/model.pkl dan beri skor pengajuan baru.

Default CLI: tandai `flag_rate` (5%) skor tertinggi per batch (tahan pergeseran
skor antarbulan). Untuk batch kecil (< 1000 baris) atau satu pengajuan, wajib
memakai ambang tetap `--threshold` agar tidak otomatis menandai 1 dari N baris.

Opsi: --threshold untuk ambang tetap, --flag-rate untuk persentase lain.
Contoh (dari root repo):
    python -m src.predict --input data/pengajuan_baru.csv --output reports/skor.csv
    python -m src.predict --input satu_pengajuan.csv --threshold 0.0317
"""
import argparse
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from .schema import OPTIONAL_COLUMNS, REQUIRED_COLUMNS

ROOT = Path(__file__).resolve().parents[1]
MIN_BATCH_SIZE = 1000


def load_model(path=ROOT / "models" / "model.pkl"):
    with open(path, "rb") as f:
        return pickle.load(f)   # dict: pipeline, threshold_valid, flag_rate, metadata


def score(df: pd.DataFrame, bundle=None, threshold=None, flag_rate=None) -> pd.DataFrame:
    if len(df) == 0:
        raise ValueError("Input kosong: tidak ada pengajuan untuk dinilai.")
    if threshold is not None and not 0 <= threshold <= 1:
        raise ValueError(f"threshold harus di antara 0 dan 1, bukan {threshold}.")
    if flag_rate is not None and not 0 < flag_rate <= 1:
        raise ValueError(f"flag_rate harus di antara 0 dan 1, bukan {flag_rate}.")

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Fitur wajib tidak ada: {', '.join(missing)}")
    df = df.copy()
    for c in OPTIONAL_COLUMNS:                 # 7 fitur opsional: kosong = data hilang
        df[c] = df[c].fillna(-1) if c in df.columns else -1

    bundle = bundle or load_model()
    s = bundle["pipeline"].predict_proba(df)[:, 1]
    if threshold is not None:                               # ambang tetap
        flag = s >= threshold
    else:                                                   # top-k% per batch
        rate = bundle["flag_rate"] if flag_rate is None else flag_rate
        k = max(1, int(np.ceil(rate * len(s))))
        flag = s >= np.sort(s)[-k]
    return pd.DataFrame({"fraud_score": s, "flag": flag.astype(int)}, index=df.index)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Skor pengajuan dengan model.pkl")
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", default=str(ROOT / "reports" / "skor.csv"))
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--threshold", type=float, default=None,
                      help="Ambang tetap (wajib untuk batch < 1000 baris).")
    mode.add_argument("--flag-rate", type=float, default=None,
                      help="Tandai proporsi skor tertinggi per batch (default 0.05).")
    a = ap.parse_args(argv)

    df = pd.read_csv(a.input)
    if a.threshold is None and len(df) < MIN_BATCH_SIZE:
        ap.error(
            f"Batch {len(df)} baris < {MIN_BATCH_SIZE}. Tanpa label, top-k% akan "
            "menandai sebagian pengajuan secara arbitrer. Gunakan --threshold, "
            "misalnya --threshold 0.0317."
        )

    res = score(df, threshold=a.threshold, flag_rate=a.flag_rate)
    out = Path(a.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    res.to_csv(out, index=False)
    print(f"{len(res)} baris dinilai, {int(res.flag.sum())} ditandai -> {out}")


if __name__ == "__main__":
    main()
