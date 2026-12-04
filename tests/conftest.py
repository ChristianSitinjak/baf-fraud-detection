"""Konfigurasi pytest: siapkan env dan model .joblib sebelum API diuji."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JOBLIB = ROOT / "models" / "model.joblib"
PKL = ROOT / "models" / "model.pkl"

os.environ.setdefault("API_KEY", "test-key")
os.environ.setdefault("MODEL_PATH", str(JOBLIB))


@pytest.fixture(scope="session", autouse=True)
def ensure_joblib() -> None:
    if not JOBLIB.exists():
        if not PKL.exists():
            pytest.skip("models/model.pkl tidak tersedia untuk ekspor joblib.")
        from scripts.export_joblib import export

        export(PKL, JOBLIB)
