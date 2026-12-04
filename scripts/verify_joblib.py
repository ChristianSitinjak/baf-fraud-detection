"""Verifikasi inferensi model `.joblib` (item 1a tugas).

Menguji bahwa model hasil ekspor dapat dimuat mandiri dan menerima seluruh
29 fitur pengajuan, lalu mencetak response yang dapat disesuaikan ambangnya.

Contoh:
    python -m scripts.verify_joblib
    python -m scripts.verify_joblib --input data/Base.csv --row 0
    python -m scripts.verify_joblib --json postman/contoh_pengajuan.json --threshold 0.05
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from src.inference import DEFAULT_MODEL_PATH, file_version, load_bundle, predict_records
from src.schema import FEATURE_COLUMNS, OPTIONAL_COLUMNS, REQUIRED_COLUMNS, SAMPLE_REQUEST

ROOT = Path(__file__).resolve().parents[1]


def read_record(args) -> dict:
    if args.json:
        payload = json.loads(Path(args.json).read_text(encoding="utf-8"))
        if isinstance(payload, list):
            payload = payload[0]
        return payload

    if args.input:
        df = pd.read_csv(args.input, nrows=args.row + 1)
        if args.row >= len(df):
            raise IndexError(f"--row {args.row} di luar jangkauan ({len(df)} baris terbaca).")
        row = df.iloc[args.row]
        return {
            c: (None if pd.isna(row[c]) else row[c])
            for c in FEATURE_COLUMNS
            if c in row.index
        }

    return dict(SAMPLE_REQUEST)


def main() -> None:
    ap = argparse.ArgumentParser(description="Verifikasi inferensi model .joblib")
    ap.add_argument("--model", default=str(DEFAULT_MODEL_PATH))
    ap.add_argument("--pkl", default=str(ROOT / "models" / "model.pkl"),
                    help="Model .pkl pembanding (kosongkan dengan --no-compare)")
    ap.add_argument("--no-compare", action="store_true")
    ap.add_argument("--input", help="CSV berisi fitur pengajuan")
    ap.add_argument("--row", type=int, default=0)
    ap.add_argument("--json", help="File JSON berisi satu objek fitur")
    ap.add_argument("--threshold", type=float, default=None,
                    help="Timpa ambang (default: threshold_valid dari bundle)")
    ap.add_argument("--output", help="Tulis response JSON ke file ini")
    a = ap.parse_args()

    model_path = Path(a.model)
    bundle = load_bundle(model_path)
    version = file_version(model_path)
    record = read_record(a)

    present = [c for c in FEATURE_COLUMNS if c in record and record[c] is not None]
    missing_optional = [c for c in OPTIONAL_COLUMNS if c not in present]
    print(f"model      : {model_path}", file=sys.stderr)
    print(f"versi      : {version}", file=sys.stderr)
    print(f"fitur      : {len(present)}/{len(FEATURE_COLUMNS)} terisi "
          f"({len(REQUIRED_COLUMNS)} wajib, {len(OPTIONAL_COLUMNS)} opsional)", file=sys.stderr)
    if missing_optional:
        print(f"opsional -1: {', '.join(missing_optional)}", file=sys.stderr)

    response = predict_records(bundle, record, threshold=a.threshold, version=version)[0]
    text = json.dumps(response, indent=2, ensure_ascii=False)

    if not a.no_compare:
        pkl_path = Path(a.pkl)
        if pkl_path.exists():
            from src.schema import build_frame
            with open(pkl_path, "rb") as f:
                pkl_bundle = pickle.load(f)
            expected = float(pkl_bundle["pipeline"].predict_proba(build_frame(record))[:, 1][0])
            if not np.isclose(expected, response["fraud_score"], atol=1e-10):
                print(f"GAGAL: skor joblib {response['fraud_score']} != pkl {expected}", file=sys.stderr)
                sys.exit(1)
            print(f"cocok      : skor .joblib == .pkl ({expected:.10f})", file=sys.stderr)
        else:
            print(f"catatan    : {pkl_path} tidak ada, pembanding dilewati", file=sys.stderr)

    if a.output:
        Path(a.output).write_text(text + "\n", encoding="utf-8")
        print(f"response ditulis ke {a.output}", file=sys.stderr)
    else:
        print(text)


if __name__ == "__main__":
    main()
