"""Uji ekspor .joblib dan kesetaraan inferensinya dengan model.pkl."""
from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np

from src.inference import file_version, load_bundle, predict_records
from src.schema import FEATURE_COLUMNS, OPTIONAL_COLUMNS, SAMPLE_REQUEST, build_frame

ROOT = Path(__file__).resolve().parents[1]


def test_bundle_contains_feature_contract():
    bundle = load_bundle(ROOT / "models" / "model.joblib")
    meta = bundle["metadata"]
    assert meta["model_name"] == "baf-lightgbm"
    assert len(meta["feature_columns"]) == 29
    assert len(meta["required_columns"]) == 22
    assert len(meta["optional_columns"]) == 7
    assert len(file_version(ROOT / "models" / "model.joblib")) == 12


def test_joblib_score_matches_pkl():
    bundle = load_bundle(ROOT / "models" / "model.joblib")
    with open(ROOT / "models" / "model.pkl", "rb") as f:
        pkl_bundle = pickle.load(f)

    frame = build_frame(SAMPLE_REQUEST)
    expected = pkl_bundle["pipeline"].predict_proba(frame)[:, 1][0]
    actual = predict_records(bundle, SAMPLE_REQUEST)[0]["fraud_score"]
    assert np.isclose(actual, expected, atol=1e-10)


def test_omitted_optional_features_become_missing_sentinel():
    payload = {k: v for k, v in SAMPLE_REQUEST.items() if k not in OPTIONAL_COLUMNS}
    frame = build_frame(payload)
    assert list(frame.columns) == FEATURE_COLUMNS
    assert (frame[OPTIONAL_COLUMNS] == -1).all().all()

    bundle = load_bundle(ROOT / "models" / "model.joblib")
    result = predict_records(bundle, payload)[0]
    assert 0 <= result["fraud_score"] <= 1


def test_threshold_override_changes_flag_but_not_score():
    bundle = load_bundle(ROOT / "models" / "model.joblib")
    default = predict_records(bundle, SAMPLE_REQUEST)[0]
    custom = predict_records(bundle, SAMPLE_REQUEST, threshold=0.5)[0]
    assert default["fraud_score"] == custom["fraud_score"]
    assert custom["threshold"] == 0.5
    assert custom["is_fraud"] == (custom["fraud_score"] >= 0.5)


def test_single_row_matches_batch_row():
    bundle = load_bundle(ROOT / "models" / "model.joblib")
    one = predict_records(bundle, SAMPLE_REQUEST)[0]["fraud_score"]
    many = predict_records(bundle, [SAMPLE_REQUEST, SAMPLE_REQUEST])[0]["fraud_score"]
    assert np.isclose(one, many, atol=1e-12)


def test_build_frame_rejects_missing_required():
    payload = {k: v for k, v in SAMPLE_REQUEST.items() if k != "customer_age"}
    try:
        build_frame(payload)
    except ValueError as exc:
        assert "customer_age" in str(exc)
    else:
        raise AssertionError("build_frame seharusnya menolak fitur wajib yang hilang.")
