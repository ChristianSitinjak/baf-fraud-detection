"""Pemuatan model `.joblib` dan inferensi bersama untuk API/verifikasi."""
from __future__ import annotations

import hashlib
from pathlib import Path

import joblib
import lightgbm  # noqa: F401  (class LGBMClassifier di-unpickle saat joblib.load)
import sklearn  # noqa: F401  (Pipeline/FunctionTransformer di-unpickle saat joblib.load)

from .schema import build_frame

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = ROOT / "models" / "model.joblib"
DEFAULT_MODEL_NAME = "baf-lightgbm"


def file_version(path: Path, length: int = 12) -> str:
    """Versi model = 12 karakter pertama SHA-256 dari isi file .joblib."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()[:length]


def load_bundle(path: Path | str = DEFAULT_MODEL_PATH) -> dict:
    """Muat bundle joblib (pipeline sklearn + threshold + metadata)."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Model {path} tidak ditemukan. Jalankan: python -m scripts.export_joblib"
        )
    bundle = joblib.load(path)  # mengimpor sklearn/lightgbm sesuai yang dipakai saat dump
    if "pipeline" not in bundle:
        raise ValueError(f"{path} bukan bundle model yang valid (tidak ada 'pipeline').")
    return bundle


def model_name(bundle: dict) -> str:
    return bundle.get("metadata", {}).get("model_name", DEFAULT_MODEL_NAME)


def predict_records(
    bundle: dict,
    records: list[dict] | dict,
    *,
    threshold: float | None = None,
    version: str | None = None,
) -> list[dict]:
    """Nilai satu/lebih pengajuan dan kembalikan response yang siap di-JSON-kan."""
    frame = build_frame(records)
    scores = bundle["pipeline"].predict_proba(frame)[:, 1]
    used_threshold = float(bundle["threshold_valid"] if threshold is None else threshold)

    return [
        {
            "model_name": model_name(bundle),
            "model_version": version,
            "fraud_score": float(score),
            "is_fraud": bool(score >= used_threshold),
            "threshold": used_threshold,
        }
        for score in scores
    ]
