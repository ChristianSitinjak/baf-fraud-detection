"""Pra-pemrosesan fitur BAF. Dipakai bersama oleh notebook dan predict.py
(wajib bisa di-import saat memuat model.pkl)."""
import numpy as np
import pandas as pd

CAT_COLS = ["payment_type", "employment_status", "housing_status", "source", "device_os"]
# Kolom yang memakai nilai negatif (-1) sebagai penanda data hilang (lihat datasheet BAF)
SENTINEL_COLS = [
    "prev_address_months_count", "current_address_months_count", "bank_months_count",
    "session_length_in_minutes", "device_distinct_emails_8w", "intended_balcon_amount", "velocity_6h",
]
DROP_COLS = ["fraud_bool", "month", "device_fraud_count"]  # device_fraud_count konstan 0 di Base


def make_features(df: pd.DataFrame) -> pd.DataFrame:
    required = set(CAT_COLS + SENTINEL_COLS)
    missing = sorted(required.difference(df.columns))
    if missing:
        raise ValueError(
            "Kolom wajib untuk preprocessing tidak ditemukan: "
            + ", ".join(missing)
            + ". Pastikan CSV memakai skema data BAF Base."
        )
    X = df.drop(columns=[c for c in DROP_COLS if c in df.columns]).copy()
    for c in SENTINEL_COLS:
        X[c + "_missing"] = (X[c] < 0).astype("int8")
        X.loc[X[c] < 0, c] = np.nan
    for c in CAT_COLS:
        X[c] = X[c].astype("category")
    return X
