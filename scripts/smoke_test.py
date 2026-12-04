"""Smoke test end-to-end: model .joblib, inferensi, dan endpoint API.

Jalankan dari root repo:
    python -m scripts.smoke_test

Exit code 0 = semua cek berhasil; 1 = ada yang gagal.
Tidak perlu menyalakan uvicorn karena memakai TestClient in-process.
"""
from __future__ import annotations

import copy
import json
import os
import pickle
import sys
import warnings
from pathlib import Path

# Siapkan environment SEBELUM src.api diimpor (lifespan membaca env ini).
ROOT = Path(__file__).resolve().parents[1]
JOBLIB = ROOT / "models" / "model.joblib"
PKL = ROOT / "models" / "model.pkl"
os.environ.setdefault("API_KEY", "smoke-test-key")
os.environ.setdefault("MODEL_PATH", str(JOBLIB))

from starlette.exceptions import StarletteDeprecationWarning

warnings.filterwarnings(
    "ignore",
    message=r"Using `httpx` with `starlette\.testclient` is deprecated.*",
    category=StarletteDeprecationWarning,
)

import numpy as np  # noqa: E402

from src.api import app  # noqa: E402
from src.inference import file_version, load_bundle, predict_records  # noqa: E402
from src.schema import FEATURE_COLUMNS, OPTIONAL_COLUMNS, SAMPLE_REQUEST, build_frame  # noqa: E402

API_KEY = os.environ["API_KEY"]
HEADERS = {"x-api-key": API_KEY}
FAILURES: list[tuple[str, Exception]] = []
PASSED = 0


def check(name: str, fn) -> None:
    global PASSED
    try:
        detail = fn()
        PASSED += 1
        print(f"[OK]    {name}" + (f"  ({detail})" if detail else ""))
    except Exception as exc:  # noqa: BLE001 - smoke test harus lanjut ke cek berikutnya
        FAILURES.append((name, exc))
        print(f"[GAGAL] {name}: {exc}")


def main() -> int:
    print("=" * 62)
    print("SMOKE TEST - BAF Fraud Detection")
    print("=" * 62)

    check("models/model.pkl ada", lambda: f"{PKL.stat().st_size / 1024:.0f} KB")
    check("models/model.joblib ada", lambda: f"{JOBLIB.stat().st_size / 1024:.0f} KB")

    bundle = load_bundle(JOBLIB)
    version = file_version(JOBLIB)

    def check_bundle():
        assert "pipeline" in bundle
        assert bundle["metadata"]["model_name"] == "baf-lightgbm"
        assert len(bundle["metadata"]["feature_columns"]) == 29
        return f"versi {version}"

    check("bundle joblib valid + 29 fitur", check_bundle)

    def check_single_inference():
        result = predict_records(bundle, SAMPLE_REQUEST, version=version)[0]
        assert set(result) == {"model_name", "model_version", "fraud_score", "is_fraud", "threshold"}
        assert 0 <= result["fraud_score"] <= 1
        assert result["is_fraud"] == (result["fraud_score"] >= result["threshold"])
        assert result["model_version"] == version
        return f"skor {result['fraud_score']:.6f}"

    check("inferensi 29 fitur dari joblib", check_single_inference)

    def check_fraud_sample():
        path = ROOT / "postman" / "contoh_penipuan.json"
        if not path.exists():
            return "contoh penipuan tidak ada, dilewati"
        record = json.loads(path.read_text(encoding="utf-8"))
        result = predict_records(bundle, record, version=version)[0]
        assert result["is_fraud"] is True, f"skor {result['fraud_score']} < threshold"
        return f"skor {result['fraud_score']:.6f} -> is_fraud true"

    check("contoh penipuan terdeteksi", check_fraud_sample)

    def check_matches_pkl():
        with open(PKL, "rb") as f:
            pkl_bundle = pickle.load(f)
        expected = float(pkl_bundle["pipeline"].predict_proba(build_frame(SAMPLE_REQUEST))[:, 1][0])
        actual = predict_records(bundle, SAMPLE_REQUEST, version=version)[0]["fraud_score"]
        assert np.isclose(actual, expected, atol=1e-10), f"{actual} != {expected}"
        return f"skor sama ({actual:.10f})"

    check("skor joblib == pkl", check_matches_pkl)

    def check_threshold():
        result = predict_records(bundle, SAMPLE_REQUEST, threshold=0.5, version=version)[0]
        assert result["threshold"] == 0.5
        assert result["is_fraud"] == (result["fraud_score"] >= 0.5)
        return "threshold query dihormati"

    check("ambang dapat diatur", check_threshold)

    def check_optional():
        payload = {k: v for k, v in SAMPLE_REQUEST.items() if k not in OPTIONAL_COLUMNS}
        result = predict_records(bundle, payload, version=version)[0]
        assert 0 <= result["fraud_score"] <= 1
        return f"{len(OPTIONAL_COLUMNS)} fitur opsional dihilangkan"

    check("fitur opsional boleh hilang", check_optional)

    from fastapi.testclient import TestClient

    with TestClient(app) as client:

        def check_health():
            r = client.get("/health")
            assert r.status_code == 200, r.text
            assert r.json()["status"] == "ok"
            return r.json()["model_version"]

        check("GET /health", check_health)

        def check_models():
            r = client.get("/v1/models")
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["object"] == "list"
            assert body["data"][0]["id"] == "baf-lightgbm"
            return body["data"][0]["version"]

        check("GET /v1/models", check_models)

        def check_401():
            r = client.post("/predict", json=SAMPLE_REQUEST)
            assert r.status_code == 401, f"status {r.status_code}"
            return "tanpa x-api-key"

        check("POST /predict menolak tanpa API key", check_401)

        def check_401_wrong():
            r = client.post("/predict", json=SAMPLE_REQUEST, headers={"x-api-key": "salah"})
            assert r.status_code == 401, f"status {r.status_code}"
            return "key salah"

        check("POST /predict menolak API key salah", check_401_wrong)

        def check_predict():
            r = client.post("/predict", json=SAMPLE_REQUEST, headers=HEADERS)
            assert r.status_code == 200, r.text
            body = r.json()
            assert list(body) == ["model_name", "model_version", "fraud_score", "is_fraud", "threshold"]
            assert body["is_fraud"] == (body["fraud_score"] >= body["threshold"])
            return f"skor {body['fraud_score']:.6f}"

        check("POST /predict sukses", check_predict)

        def check_predict_threshold():
            r = client.post("/predict?threshold=0.5", json=SAMPLE_REQUEST, headers=HEADERS)
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["threshold"] == 0.5
            assert body["is_fraud"] == (body["fraud_score"] >= 0.5)
            return "threshold=0.5"

        check("POST /predict?threshold=0.5", check_predict_threshold)

        def check_422_missing():
            payload = copy.deepcopy(SAMPLE_REQUEST)
            payload.pop("income")
            r = client.post("/predict", json=payload, headers=HEADERS)
            assert r.status_code == 422, f"status {r.status_code}"
            return "fitur wajib hilang"

        check("POST /predict menolak fitur wajib hilang", check_422_missing)

        def check_422_category():
            payload = copy.deepcopy(SAMPLE_REQUEST)
            payload["payment_type"] = "ZZ"
            r = client.post("/predict", json=payload, headers=HEADERS)
            assert r.status_code == 422, f"status {r.status_code}"
            return "kategori tidak dikenal"

        check("POST /predict menolak kategori salah", check_422_category)

    print("-" * 62)
    if FAILURES:
        print(f"HASIL: GAGAL - {len(FAILURES)} dari {PASSED + len(FAILURES)} cek bermasalah")
        for name, exc in FAILURES:
            print(f"  - {name}: {exc}")
        return 1

    print(f"HASIL: SEMUA BERHASIL - {PASSED}/{PASSED} cek lulus")
    return 0


if __name__ == "__main__":
    sys.exit(main())
