"""Kontrak 29 fitur BAF Base untuk layanan `/predict`.

Fitur di sini adalah fitur *pengajuan mentah* (belum diproses). Pipeline di
`models/model.joblib` sudah memuat `src.features.make_features`, jadi API cukup
mengirim DataFrame dengan urutan kolom yang sama seperti saat pelatihan.

7 kolom bertanda sentinel (-1 = data hilang) bersifat opsional. Jika klien
menghilangkannya, API mengisinya dengan -1 agar indikator `*_missing` yang
dibuat pipeline bernilai 1 (konsisten dengan data pelatihan).
"""
from __future__ import annotations

import pandas as pd

# Urutan ini sama dengan urutan kolom Base.csv setelah fraud_bool, month, dan
# device_fraud_count dibuang (lihat src/features.py).
FEATURE_COLUMNS = [
    "income",
    "name_email_similarity",
    "prev_address_months_count",
    "current_address_months_count",
    "customer_age",
    "days_since_request",
    "intended_balcon_amount",
    "payment_type",
    "zip_count_4w",
    "velocity_6h",
    "velocity_24h",
    "velocity_4w",
    "bank_branch_count_8w",
    "date_of_birth_distinct_emails_4w",
    "employment_status",
    "credit_risk_score",
    "email_is_free",
    "housing_status",
    "phone_home_valid",
    "phone_mobile_valid",
    "bank_months_count",
    "has_other_cards",
    "proposed_credit_limit",
    "foreign_request",
    "source",
    "session_length_in_minutes",
    "device_os",
    "keep_alive_session",
    "device_distinct_emails_8w",
]

# Nilai negatif pada kolom ini bermakna data hilang (datasheet BAF).
OPTIONAL_COLUMNS = [
    "prev_address_months_count",
    "current_address_months_count",
    "bank_months_count",
    "session_length_in_minutes",
    "device_distinct_emails_8w",
    "intended_balcon_amount",
    "velocity_6h",
]
REQUIRED_COLUMNS = [c for c in FEATURE_COLUMNS if c not in OPTIONAL_COLUMNS]

CATEGORICAL_VALUES = {
    "payment_type": ["AA", "AB", "AC", "AD", "AE"],
    "employment_status": ["CA", "CB", "CC", "CD", "CE", "CF", "CG"],
    "housing_status": ["BA", "BB", "BC", "BD", "BE", "BF", "BG"],
    "source": ["INTERNET", "TELEAPP"],
    "device_os": ["linux", "macintosh", "other", "windows", "x11"],
}

# Contoh lengkap 29 fitur (dipakai Swagger, Postman, dan verifikasi joblib).
SAMPLE_REQUEST = {
    "income": 0.3,
    "name_email_similarity": 0.986506310633034,
    "prev_address_months_count": 10,
    "current_address_months_count": 25,
    "customer_age": 40,
    "days_since_request": 0.0067353870811739,
    "intended_balcon_amount": 102.45371092469456,
    "payment_type": "AA",
    "zip_count_4w": 1059,
    "velocity_6h": 13096.035018400871,
    "velocity_24h": 7850.955007125409,
    "velocity_4w": 6742.080561007602,
    "bank_branch_count_8w": 5,
    "date_of_birth_distinct_emails_4w": 5,
    "employment_status": "CB",
    "credit_risk_score": 163,
    "email_is_free": 1,
    "housing_status": "BC",
    "phone_home_valid": 0,
    "phone_mobile_valid": 1,
    "bank_months_count": 9,
    "has_other_cards": 0,
    "proposed_credit_limit": 1500.0,
    "foreign_request": 0,
    "source": "INTERNET",
    "session_length_in_minutes": 16.224843433978073,
    "device_os": "linux",
    "keep_alive_session": 1,
    "device_distinct_emails_8w": 1,
}


def build_frame(records: list[dict] | dict) -> pd.DataFrame:
    """Bangun DataFrame 29 kolom dengan urutan yang diharapkan pipeline."""
    rows = [records] if isinstance(records, dict) else list(records)
    if not rows:
        raise ValueError("Minimal satu baris pengajuan diperlukan.")

    normalized = []
    for row in rows:
        missing = [c for c in REQUIRED_COLUMNS if row.get(c) is None]
        if missing:
            raise ValueError(f"Fitur wajib tidak lengkap: {', '.join(missing)}")
        normalized.append({c: (-1 if row.get(c) is None else row[c]) for c in FEATURE_COLUMNS})

    return pd.DataFrame(normalized, columns=FEATURE_COLUMNS)
