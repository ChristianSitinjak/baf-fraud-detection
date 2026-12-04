"""Kirim satu pengajuan ke API /predict dan cetak hasilnya.

Jalankan API lebih dulu di terminal lain:
    $env:API_KEY="rahasia"; python -m uvicorn src.api:app --port 8000

Lalu:
    $env:API_KEY="rahasia"
    python -m scripts.request_prediction --input postman/contoh_pengajuan.json
    python -m scripts.request_prediction --input postman/contoh_penipuan.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser(description="Kirim satu pengajuan ke /predict dan lihat hasilnya")
    ap.add_argument("--url", default="http://127.0.0.1:8000/predict")
    ap.add_argument("--api-key", default=os.getenv("API_KEY"),
                    help="Default: environment variable API_KEY")
    ap.add_argument("--input", default=str(ROOT / "postman" / "contoh_pengajuan.json"),
                    help="File JSON berisi 29 fitur pengajuan")
    ap.add_argument("--threshold", type=float, default=None,
                    help="Timpa ambang model (opsional)")
    a = ap.parse_args()

    if not a.api_key:
        print("API_KEY belum diset. Contoh: $env:API_KEY=\"rahasia\"", file=sys.stderr)
        return 2

    input_path = Path(a.input)
    try:
        payload = json.loads(input_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"File input tidak ditemukan: {input_path}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"File input bukan JSON valid: {exc}", file=sys.stderr)
        return 2

    url = a.url
    if a.threshold is not None:
        url += f"?threshold={a.threshold}"

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-api-key": a.api_key},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print(f"HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(f"Tidak bisa terhubung ke {url}. Pastikan API sedang berjalan.", file=sys.stderr)
        print(f"Detail: {exc.reason}", file=sys.stderr)
        return 1

    print("=" * 52)
    print(f"Input      : {input_path}")
    print(f"Model      : {body['model_name']} ({body['model_version']})")
    print(f"Skor fraud : {body['fraud_score']:.6f}")
    print(f"Threshold  : {body['threshold']:.6f}")
    print("-" * 52)
    if body["is_fraud"]:
        print("HASIL: FRAUD  (skor >= threshold)")
    else:
        print("HASIL: BUKAN FRAUD  (skor < threshold)")
    print("=" * 52)
    print(json.dumps(body, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
