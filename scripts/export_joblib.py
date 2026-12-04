"""Ekspor `models/model.pkl` menjadi `models/model.joblib`.

Contoh (dari root repo):
    python -m scripts.export_joblib
    python -m scripts.export_joblib --model models/model.pkl --out models/model.joblib
"""
from __future__ import annotations

import argparse
import pickle
from pathlib import Path

import joblib

from src.inference import DEFAULT_MODEL_NAME, file_version
from src.schema import FEATURE_COLUMNS, OPTIONAL_COLUMNS, REQUIRED_COLUMNS

ROOT = Path(__file__).resolve().parents[1]


def export(model_path: Path, out_path: Path) -> dict:
    with open(model_path, "rb") as f:
        bundle = pickle.load(f)
    if "pipeline" not in bundle:
        raise ValueError(f"{model_path} bukan bundle model yang valid (tidak ada 'pipeline').")

    metadata = dict(bundle.get("metadata", {}))
    metadata.setdefault("model_name", DEFAULT_MODEL_NAME)
    try:
        source_model = str(model_path.resolve().relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        source_model = str(model_path)
    metadata["source_model"] = source_model
    metadata["feature_columns"] = FEATURE_COLUMNS
    metadata["required_columns"] = REQUIRED_COLUMNS
    metadata["optional_columns"] = OPTIONAL_COLUMNS
    bundle["metadata"] = metadata

    out_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, out_path, compress=3)
    return bundle


def main() -> None:
    ap = argparse.ArgumentParser(description="Ekspor model.pkl ke model.joblib")
    ap.add_argument("--model", default=str(ROOT / "models" / "model.pkl"))
    ap.add_argument("--out", default=str(ROOT / "models" / "model.joblib"))
    a = ap.parse_args()

    model_path, out_path = Path(a.model), Path(a.out)
    bundle = export(model_path, out_path)
    print(f"OK  {out_path}  ({out_path.stat().st_size / 1024:.1f} KB)")
    print(f"    model_name    : {bundle['metadata']['model_name']}")
    print(f"    model_version : {file_version(out_path)}")
    print(f"    threshold     : {bundle['threshold_valid']:.6f}")
    print(f"    fitur         : {len(FEATURE_COLUMNS)} ({len(REQUIRED_COLUMNS)} wajib, "
          f"{len(OPTIONAL_COLUMNS)} opsional)")
    print(f"Verifikasi inferensi: python -m scripts.verify_joblib --model {out_path}")


if __name__ == "__main__":
    main()
