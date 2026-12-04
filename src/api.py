"""Backend service deteksi penipuan BAF (FastAPI).

Jalankan dari root repo:
    API_KEY=rahasia python -m uvicorn src.api:app --port 8000
Swagger UI: http://localhost:8000/docs
"""
from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Security, status
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field

from .inference import DEFAULT_MODEL_PATH, file_version, load_bundle, model_name, predict_records
from .schema import FEATURE_COLUMNS, OPTIONAL_COLUMNS, SAMPLE_REQUEST

PaymentType = Literal["AA", "AB", "AC", "AD", "AE"]
EmploymentStatus = Literal["CA", "CB", "CC", "CD", "CE", "CF", "CG"]
HousingStatus = Literal["BA", "BB", "BC", "BD", "BE", "BF", "BG"]
Source = Literal["INTERNET", "TELEAPP"]
DeviceOS = Literal["linux", "macintosh", "other", "windows", "x11"]


class ApplicationRequest(BaseModel):
    """29 fitur pengajuan. 22 wajib; 7 kolom sentinel boleh dihilangkan."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"example": SAMPLE_REQUEST},
    )

    income: float = Field(..., description="Pendapatan bulanan (0-1).")
    name_email_similarity: float = Field(..., description="Kemiripan nama dengan email (0-1).")
    prev_address_months_count: int | None = Field(
        None, description="Lama di alamat sebelumnya (bulan). Opsional; -1/kosong = hilang."
    )
    current_address_months_count: int | None = Field(
        None, description="Lama di alamat sekarang (bulan). Opsional; -1/kosong = hilang."
    )
    customer_age: int = Field(..., description="Usia nasabah.")
    days_since_request: float = Field(..., description="Hari sejak pengajuan.")
    intended_balcon_amount: float | None = Field(
        None, description="Nominal balcon yang diminta. Opsional; -1/kosong = hilang."
    )
    payment_type: PaymentType = Field(..., description="Tipe pembayaran.")
    zip_count_4w: int = Field(..., description="Jumlah transaksi ZIP dalam 4 minggu.")
    velocity_6h: float | None = Field(
        None, description="Velocity 6 jam. Opsional; -1/kosong = hilang."
    )
    velocity_24h: float = Field(..., description="Velocity 24 jam.")
    velocity_4w: float = Field(..., description="Velocity 4 minggu.")
    bank_branch_count_8w: int = Field(..., description="Jumlah cabang bank dalam 8 minggu.")
    date_of_birth_distinct_emails_4w: int = Field(..., description="Email berbeda dengan tanggal lahir sama (4 minggu).")
    employment_status: EmploymentStatus = Field(..., description="Status pekerjaan.")
    credit_risk_score: int = Field(..., description="Skor risiko kredit.")
    email_is_free: int = Field(..., ge=0, le=1, description="1 jika email gratis.")
    housing_status: HousingStatus = Field(..., description="Status kepemilikan rumah.")
    phone_home_valid: int = Field(..., ge=0, le=1, description="1 jika telepon rumah valid.")
    phone_mobile_valid: int = Field(..., ge=0, le=1, description="1 jika telepon seluler valid.")
    bank_months_count: int | None = Field(
        None, description="Lama menjadi nasabah bank (bulan). Opsional; -1/kosong = hilang."
    )
    has_other_cards: int = Field(..., ge=0, le=1, description="1 jika punya kartu lain.")
    proposed_credit_limit: float = Field(..., description="Limit kredit yang diajukan.")
    foreign_request: int = Field(..., ge=0, le=1, description="1 jika permintaan dari luar negeri.")
    source: Source = Field(..., description="Sumber pengajuan.")
    session_length_in_minutes: float | None = Field(
        None, description="Durasi sesi (menit). Opsional; -1/kosong = hilang."
    )
    device_os: DeviceOS = Field(..., description="Sistem operasi perangkat.")
    keep_alive_session: int = Field(..., ge=0, le=1, description="1 jika sesi keep-alive.")
    device_distinct_emails_8w: int | None = Field(
        None, description="Email berbeda per perangkat (8 minggu). Opsional; -1/kosong = hilang."
    )


class PredictionResponse(BaseModel):
    """Response case_A; field mengikuti kontrak tugas."""

    model_name: str
    model_version: str
    fraud_score: float
    is_fraud: bool
    threshold: float


@asynccontextmanager
async def lifespan(app: FastAPI):
    api_key = os.getenv("API_KEY")
    if not api_key:
        raise RuntimeError("API_KEY belum diset. Contoh: API_KEY=rahasia uvicorn src.api:app")
    model_path = Path(os.getenv("MODEL_PATH", str(DEFAULT_MODEL_PATH)))
    bundle = load_bundle(model_path)

    app.state.api_key = api_key
    app.state.bundle = bundle
    app.state.model_path = model_path
    app.state.model_version = file_version(model_path)
    app.state.model_name = model_name(bundle)
    yield


app = FastAPI(
    title="BAF Fraud Detection API",
    version="1.0.0",
    description=(
        "Memberi skor risiko penipuan pada pengajuan pembukaan rekening. "
        "Kirim 29 fitur pengajuan dan header `x-api-key`."
    ),
    lifespan=lifespan,
)


api_key_header = APIKeyHeader(name="x-api-key", auto_error=False)


def require_api_key(
    request: Request,
    x_api_key: Annotated[str | None, Security(api_key_header)] = None,
) -> None:
    expected = getattr(request.app.state, "api_key", None)
    if not x_api_key or not expected or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="x-api-key tidak ada atau salah.",
            headers={"WWW-Authenticate": "ApiKey"},
        )


@app.get("/health", tags=["ops"])
def health(request: Request) -> dict:
    """Cek service tanpa API key."""
    return {
        "status": "ok",
        "model_name": request.app.state.model_name,
        "model_version": request.app.state.model_version,
    }


def _model_card(request: Request) -> dict:
    """Metadata model untuk endpoint kompatibilitas /v1/models."""
    return {
        "id": request.app.state.model_name,
        "object": "model",
        "created": int(request.app.state.model_path.stat().st_mtime),
        "owned_by": "baf-fraud-detection",
        "version": request.app.state.model_version,
        "endpoint": "/predict",
    }


@app.get("/v1/models", tags=["ops"])
def list_models(request: Request) -> dict:
    """Daftar model (kompatibilitas probe/monitoring, tanpa API key)."""
    return {"object": "list", "data": [_model_card(request)]}


@app.get("/v1/models/{model_id}", tags=["ops"])
def get_model(model_id: str, request: Request) -> dict:
    """Metadata satu model berdasarkan id."""
    if model_id != request.app.state.model_name:
        raise HTTPException(status_code=404, detail=f"Model '{model_id}' tidak ditemukan.")
    return _model_card(request)


@app.post(
    "/predict",
    response_model=PredictionResponse,
    dependencies=[Depends(require_api_key)],
    tags=["prediction"],
    summary="Skor satu pengajuan",
)
def predict(
    payload: ApplicationRequest,
    request: Request,
    threshold: Annotated[
        float | None,
        Query(ge=0, le=1, description="Timpa ambang klasifikasi (default: threshold_valid model)."),
    ] = None,
) -> PredictionResponse:
    try:
        result = predict_records(
            request.app.state.bundle,
            payload.model_dump(),
            threshold=threshold,
            version=request.app.state.model_version,
        )[0]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return PredictionResponse(**result)


@app.get("/", include_in_schema=False)
def root() -> dict:
    return {
        "service": "BAF Fraud Detection API",
        "docs": "/docs",
        "endpoint": "POST /predict",
        "features": len(FEATURE_COLUMNS),
        "optional_features": OPTIONAL_COLUMNS,
    }
