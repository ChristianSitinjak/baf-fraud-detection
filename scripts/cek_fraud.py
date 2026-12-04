"""Cek fraud secara interaktif, tanpa perlu menyalakan API.

Jalankan dari root repo:
    python -m scripts.cek_fraud

Mode:
  1. Cepat   -> isi 10 fitur utama, sisanya memakai nilai contoh
  2. Lengkap -> isi seluruh 29 fitur (Enter = nilai default)
  3. Contoh  -> pakai contoh nasabah normal / penipuan
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.inference import DEFAULT_MODEL_PATH, file_version, load_bundle, predict_records
from src.schema import SAMPLE_REQUEST

ROOT = Path(__file__).resolve().parents[1]

# (nama fitur, label, tipe, pilihan valid)
QUICK_FIELDS = [
    ("customer_age", "Usia nasabah", int, None),
    ("income", "Pendapatan (0-1)", float, None),
    ("credit_risk_score", "Skor risiko kredit", int, None),
    ("proposed_credit_limit", "Limit kredit diajukan", float, None),
    ("name_email_similarity", "Kemiripan nama-email (0-1)", float, None),
    ("foreign_request", "Permintaan dari luar negeri? (0/1)", int, [0, 1]),
    ("email_is_free", "Email gratis? (0/1)", int, [0, 1]),
    ("phone_mobile_valid", "Nomor HP valid? (0/1)", int, [0, 1]),
    ("source", "Sumber (INTERNET/TELEAPP)", str, ["INTERNET", "TELEAPP"]),
    ("payment_type", "Tipe pembayaran (AA-AE)", str, ["AA", "AB", "AC", "AD", "AE"]),
]

FULL_FIELDS = [
    ("income", "Pendapatan (0-1)", float, None),
    ("name_email_similarity", "Kemiripan nama-email (0-1)", float, None),
    ("prev_address_months_count", "Lama di alamat sebelumnya, bulan (opsional, -1=hilang)", int, None),
    ("current_address_months_count", "Lama di alamat sekarang, bulan (opsional, -1=hilang)", int, None),
    ("customer_age", "Usia nasabah", int, None),
    ("days_since_request", "Hari sejak pengajuan", float, None),
    ("intended_balcon_amount", "Nominal balcon (opsional, -1=hilang)", float, None),
    ("payment_type", "Tipe pembayaran (AA-AE)", str, ["AA", "AB", "AC", "AD", "AE"]),
    ("zip_count_4w", "Jumlah transaksi ZIP 4 minggu", int, None),
    ("velocity_6h", "Velocity 6 jam (opsional, -1=hilang)", float, None),
    ("velocity_24h", "Velocity 24 jam", float, None),
    ("velocity_4w", "Velocity 4 minggu", float, None),
    ("bank_branch_count_8w", "Jumlah cabang bank 8 minggu", int, None),
    ("date_of_birth_distinct_emails_4w", "Email berbeda dengan tanggal lahir sama", int, None),
    ("employment_status", "Status pekerjaan (CA-CG)", str, ["CA", "CB", "CC", "CD", "CE", "CF", "CG"]),
    ("credit_risk_score", "Skor risiko kredit", int, None),
    ("email_is_free", "Email gratis? (0/1)", int, [0, 1]),
    ("housing_status", "Status rumah (BA-BG)", str, ["BA", "BB", "BC", "BD", "BE", "BF", "BG"]),
    ("phone_home_valid", "Telepon rumah valid? (0/1)", int, [0, 1]),
    ("phone_mobile_valid", "Nomor HP valid? (0/1)", int, [0, 1]),
    ("bank_months_count", "Lama jadi nasabah, bulan (opsional, -1=hilang)", int, None),
    ("has_other_cards", "Punya kartu lain? (0/1)", int, [0, 1]),
    ("proposed_credit_limit", "Limit kredit diajukan", float, None),
    ("foreign_request", "Permintaan dari luar negeri? (0/1)", int, [0, 1]),
    ("source", "Sumber (INTERNET/TELEAPP)", str, ["INTERNET", "TELEAPP"]),
    ("session_length_in_minutes", "Durasi sesi, menit (opsional, -1=hilang)", float, None),
    ("device_os", "OS perangkat (linux/macintosh/other/windows/x11)", str,
     ["linux", "macintosh", "other", "windows", "x11"]),
    ("keep_alive_session", "Sesi keep-alive? (0/1)", int, [0, 1]),
    ("device_distinct_emails_8w", "Email berbeda per perangkat (opsional, -1=hilang)", int, None),
]


def ask(label: str, default, cast, choices):
    while True:
        raw = input(f"  {label} [{default}]: ").strip()
        if raw == "":
            return default
        try:
            value = cast(raw)
        except ValueError:
            print(f"    Nilai harus berupa {cast.__name__}.")
            continue
        if choices is not None and value not in choices:
            print(f"    Pilihan yang valid: {', '.join(map(str, choices))}")
            continue
        return value


def fill(record: dict, fields) -> dict:
    for name, label, cast, choices in fields:
        record[name] = ask(label, record[name], cast, choices)
    return record


def show(record: dict, source: str, bundle: dict, version: str, threshold: float | None) -> None:
    result = predict_records(bundle, record, threshold=threshold, version=version)[0]
    print("\n" + "=" * 56)
    print(f"Sumber     : {source}")
    print(f"Model      : {result['model_name']} ({result['model_version']})")
    print(f"Skor fraud : {result['fraud_score']:.6f}")
    print(f"Threshold  : {result['threshold']:.6f}")
    print("-" * 56)
    if result["is_fraud"]:
        print("HASIL: FRAUD  (skor >= threshold)")
    else:
        print("HASIL: BUKAN FRAUD  (skor < threshold)")
    print("=" * 56)


def load_sample(name: str) -> dict:
    path = ROOT / "postman" / name
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Cek fraud interaktif (tanpa API)")
    ap.add_argument("--threshold", type=float, default=None)
    ap.add_argument("--json", help="Langsung nilai file JSON tanpa mode interaktif")
    ap.add_argument("--contoh", choices=["normal", "penipuan"],
                    help="Langsung pakai contoh tanpa mode interaktif")
    a = ap.parse_args()

    try:
        bundle = load_bundle(DEFAULT_MODEL_PATH)
    except FileNotFoundError:
        print("Model .joblib tidak ada. Jalankan: python -m scripts.export_joblib", file=sys.stderr)
        return 2
    version = file_version(DEFAULT_MODEL_PATH)

    if a.json:
        show(json.loads(Path(a.json).read_text(encoding="utf-8")), a.json, bundle, version, a.threshold)
        return 0
    if a.contoh:
        name = "contoh_pengajuan.json" if a.contoh == "normal" else "contoh_penipuan.json"
        show(load_sample(name), name, bundle, version, a.threshold)
        return 0

    print("=" * 56)
    print("CEK FRAUD - BAF Fraud Detection")
    print("=" * 56)
    print("1. Cepat   (10 fitur utama, sisanya default)")
    print("2. Lengkap (29 fitur, Enter = nilai default)")
    print("3. Contoh nasabah normal")
    print("4. Contoh penipuan")
    print("q. Keluar")
    choice = input("Pilihan [1]: ").strip().lower() or "1"

    if choice == "q":
        return 0
    if choice == "3":
        show(load_sample("contoh_pengajuan.json"), "contoh nasabah normal", bundle, version, a.threshold)
        return 0
    if choice == "4":
        show(load_sample("contoh_penipuan.json"), "contoh penipuan", bundle, version, a.threshold)
        return 0

    record = dict(SAMPLE_REQUEST)
    if choice == "2":
        print("\nIsi 29 fitur. Tekan Enter untuk memakai nilai default.\n")
        fill(record, FULL_FIELDS)
        source = "input manual (29 fitur)"
    else:
        print("\nIsi 10 fitur utama. Tekan Enter untuk memakai nilai default.")
        print("Fitur lain memakai nilai contoh.\n")
        fill(record, QUICK_FIELDS)
        source = "input manual (10 fitur utama)"

    show(record, source, bundle, version, a.threshold)
    return 0


if __name__ == "__main__":
    sys.exit(main())
