"""Uji aturan batch pada CLI src.predict."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from src.predict import MIN_BATCH_SIZE, load_model, score
from src.schema import SAMPLE_REQUEST

ROOT = Path(__file__).resolve().parents[1]


def rows(n: int) -> pd.DataFrame:
    """Baris bervariasi agar skor tidak semuanya identik."""
    base = dict(SAMPLE_REQUEST)
    records = []
    for i in range(n):
        record = dict(base)
        record["customer_age"] = 20 + (i % 60)
        record["zip_count_4w"] = 100 + (i * 7) % 5000
        record["income"] = 0.1 + (i % 9) / 10
        records.append(record)
    return pd.DataFrame(records)


@pytest.fixture(scope="module")
def bundle():
    return load_model()


def test_small_batch_without_threshold_is_rejected(tmp_path):
    inp = tmp_path / "satu.csv"
    out = tmp_path / "skor.csv"
    rows(1).to_csv(inp, index=False)

    result = subprocess.run(
        [sys.executable, "-m", "src.predict", "--input", str(inp), "--output", str(out)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 2
    assert f"Batch 1 baris < {MIN_BATCH_SIZE}" in result.stderr
    assert not out.exists()


def test_small_batch_with_threshold_is_accepted(tmp_path):
    inp = tmp_path / "satu.csv"
    out = tmp_path / "skor.csv"
    rows(1).to_csv(inp, index=False)

    result = subprocess.run(
        [sys.executable, "-m", "src.predict", "--input", str(inp),
         "--output", str(out), "--threshold", "0.0317"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    result_df = pd.read_csv(out)
    assert len(result_df) == 1
    assert result_df["flag"].isin([0, 1]).all()


def test_large_batch_default_flags_about_5_percent(tmp_path):
    inp = tmp_path / "batch.csv"
    out = tmp_path / "skor.csv"
    rows(1000).to_csv(inp, index=False)

    result = subprocess.run(
        [sys.executable, "-m", "src.predict", "--input", str(inp), "--output", str(out)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    result_df = pd.read_csv(out)
    assert len(result_df) == 1000
    assert int(result_df["flag"].sum()) == 50


def test_score_rejects_invalid_arguments(bundle):
    with pytest.raises(ValueError, match="Input kosong"):
        score(pd.DataFrame(), bundle=bundle)
    with pytest.raises(ValueError, match="threshold"):
        score(rows(1), bundle=bundle, threshold=1.5)
    with pytest.raises(ValueError, match="flag_rate"):
        score(rows(1), bundle=bundle, flag_rate=0)


def test_score_accepts_missing_optional_columns(bundle):
    from src.schema import OPTIONAL_COLUMNS

    df = rows(3).drop(columns=OPTIONAL_COLUMNS)
    result = score(df, bundle=bundle, threshold=0.5)
    assert len(result) == 3
    assert result["fraud_score"].between(0, 1).all()


def test_score_rejects_missing_required_column(bundle):
    df = rows(3).drop(columns=["income"])
    with pytest.raises(ValueError, match="income"):
        score(df, bundle=bundle, threshold=0.5)
