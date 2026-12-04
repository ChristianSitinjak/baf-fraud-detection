"""Uji kontrak endpoint /predict, autentikasi, dan response case_A."""
from __future__ import annotations

import copy

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.inference import file_version
from src.schema import OPTIONAL_COLUMNS, SAMPLE_REQUEST

HEADERS = {"x-api-key": "test-key"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_without_key(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_list_models_without_key(client):
    r = client.get("/v1/models")
    assert r.status_code == 200
    body = r.json()
    assert body["object"] == "list"
    assert body["data"][0]["id"] == "baf-lightgbm"
    assert body["data"][0]["endpoint"] == "/predict"


def test_get_model_by_id(client):
    model_version = client.app.state.model_version
    r = client.get("/v1/models/baf-lightgbm")
    assert r.status_code == 200
    assert r.json()["version"] == model_version
    assert client.get("/v1/models/tidak-ada").status_code == 404


@pytest.mark.parametrize("headers", [{}, {"x-api-key": "salah"}])
def test_predict_rejects_bad_key(client, headers):
    r = client.post("/predict", json=SAMPLE_REQUEST, headers=headers)
    assert r.status_code == 401


def test_predict_response_contract(client):
    r = client.post("/predict", json=SAMPLE_REQUEST, headers=HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert list(body) == ["model_name", "model_version", "fraud_score", "is_fraud", "threshold"]
    assert body["model_name"] == "baf-lightgbm"
    assert body["model_version"] == file_version(client.app.state.model_path)
    assert len(body["model_version"]) == 12
    assert 0 <= body["fraud_score"] <= 1
    assert body["is_fraud"] == (body["fraud_score"] >= body["threshold"])


def test_threshold_query_is_adjustable(client):
    r = client.post("/predict?threshold=0.5", json=SAMPLE_REQUEST, headers=HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["threshold"] == 0.5
    assert body["is_fraud"] == (body["fraud_score"] >= 0.5)


@pytest.mark.parametrize("threshold", [-0.1, 1.1])
def test_threshold_out_of_range_rejected(client, threshold):
    r = client.post(f"/predict?threshold={threshold}", json=SAMPLE_REQUEST, headers=HEADERS)
    assert r.status_code == 422


def test_optional_features_can_be_omitted(client):
    payload = {k: v for k, v in SAMPLE_REQUEST.items() if k not in OPTIONAL_COLUMNS}
    r = client.post("/predict", json=payload, headers=HEADERS)
    assert r.status_code == 200
    assert isinstance(r.json()["fraud_score"], float)


def test_missing_required_feature_rejected(client):
    payload = copy.deepcopy(SAMPLE_REQUEST)
    payload.pop("income")
    r = client.post("/predict", json=payload, headers=HEADERS)
    assert r.status_code == 422
    assert "income" in r.text


def test_invalid_category_rejected(client):
    payload = copy.deepcopy(SAMPLE_REQUEST)
    payload["payment_type"] = "ZZ"
    r = client.post("/predict", json=payload, headers=HEADERS)
    assert r.status_code == 422


def test_extra_field_rejected(client):
    payload = copy.deepcopy(SAMPLE_REQUEST)
    payload["fraud_bool"] = 1
    r = client.post("/predict", json=payload, headers=HEADERS)
    assert r.status_code == 422


def test_swagger_available(client):
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert "/predict" in schema["paths"]
    request_schema = schema["components"]["schemas"]["ApplicationRequest"]
    assert len(request_schema["properties"]) == 29
