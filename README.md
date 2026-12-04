# Kasus A — Deteksi Penipuan Pembukaan Rekening Bank (BAF Base)

Memberi skor risiko penipuan pada tiap pengajuan buka rekening online. **Tujuan:** tangkap penipu sebanyak mungkin dengan nasabah jujur yang ikut tertandai ≤ 5%. **Metrik:** TPR pada FPR 5%.

## Data
Bank Account Fraud (Feedzai), varian **Base**, hanya baris `month` 0–3: 547.975 pengajuan, 5.288 penipu (0,97%). `Base.csv` (213 MB) **tidak disertakan** karena melebihi batas GitHub; taruh di `data/Base.csv` (atau set `BAF_DATA_PATH`).

## Metode
- **Pra-pemrosesan** (`src/features.py`): nilai negatif pada 7 kolom (mis. `prev_address_months_count`) bermakna *data hilang* → diubah ke NaN + kolom penanda; fitur kategorikal bertipe `category`; `device_fraud_count` dibuang (konstan 0).
- **Model:** LightGBM (gradient boosting), pipeline lengkap (pra-pemrosesan + model) disimpan di `models/model.pkl`. **Baseline:** regresi logistik.
- **Alasan memilih LightGBM:** menangani fitur campuran dan nilai hilang secara native, menangkap interaksi non-linear, dan kuat pada data tabular yang sangat tidak seimbang. Terbukti lebih baik dari baseline di validasi dan uji. Early stopping memakai TPR@FPR5% langsung.

## Pembagian data (temporal, berdasarkan `month`)
| Bagian | Bulan | Fungsi |
|---|---|---|
| Train | 0–1 | melatih model tahap validasi |
| **Validasi** | 2 | early stopping, jumlah pohon, dan pemilihan ambang |
| Train akhir | 0–2 | latih ulang model final |
| **Uji** | 3 | skor akhir; tidak dipakai memilih hiperparameter maupun ambang final |

Split acak tidak dipakai agar tidak bocor informasi masa depan.

## Skor (target: FPR ≤ 5%)
**Validasi (bulan 2)** — TPR@FPR5%: regresi logistik 50,3%, **LightGBM 54,9%** (optimistis, karena early stopping dan ambang dipilih dari bulan ini).

**Uji (bulan 3), LightGBM:**
| Cara menentukan ambang | TPR | FPR |
|---|---|---|
| Ambang dari validasi, tidak diubah (**hasil final**) | 70,5% | 9,0% (melebihi 5%) |
| Tandai 5% skor tertinggi per batch (default `predict.py`) | 55,1% | 4,5% |
| Ambang ideal dari label bulan 3 (eksploratif, ukuran kemampuan memeringkat) | 57,0% (CI 95%: 54,2–59,7%) | 5,0% |

AUC uji 0,914; baseline regresi logistik (ambang ideal) 54,0%. Skor bergeser antarbulan, sehingga ambang tetap dari validasi gagal menjaga FPR 5%. Nasabah jujur usia 50+ juga tertandai jauh lebih sering daripada usia <30 (perlu dipantau).

## Aturan penandaan (`src/predict.py`)
| Aturan | Cara kerja | Kapan dipakai | Catatan |
|---|---|---|---|
| **Per batch** (default) | tandai 5% skor tertinggi dalam satu batch | batch ≥ 1.000 pengajuan; tanpa label | FPR terkontrol (≲ 5%); TPR bergantung komposisi batch |
| **Ambang tetap** (`--threshold`) | skor ≥ `threshold_valid` (0,0317) | satu pengajuan atau batch kecil | FPR bergeser (9% di bulan uji); kalibrasi ulang dengan data berlabel terbaru |

Batch < 1.000 tanpa `--threshold` **ditolak** dengan peringatan, agar 1 dari N pengajuan tidak otomatis ditandai.

## Backend service (`/predict`)
`models/model.joblib` (hasil `python -m scripts.export_joblib`) dimuat oleh FastAPI (`src/api.py`). `POST /predict` menerima 29 fitur pengajuan (22 wajib, 7 opsional) dengan header `x-api-key`, dan membalas `model_name`, `model_version`, `fraud_score`, `is_fraud`, `threshold`. Ambang dapat diatur lewat query `?threshold=...`. Jalankan: `API_KEY=... uvicorn src.api:app --port 8000`. Detail, koleksi Postman, dan Swagger: `docs/API.md`.

Melihat hasil fraud/tidak dari terminal:

```powershell
# interaktif, tanpa perlu menyalakan API
python -m scripts.cek_fraud

# langsung contoh
python -m scripts.cek_fraud --contoh normal     # BUKAN FRAUD
python -m scripts.cek_fraud --contoh penipuan   # FRAUD

# lewat API yang sedang berjalan
$env:API_KEY="rahasia"
python -m scripts.request_prediction --input postman/contoh_pengajuan.json
python -m scripts.request_prediction --input postman/contoh_penipuan.json
```

## Cara menjalankan
```bash
pip install -r requirements.txt

# 1) Notebook (opsional; model.pkl sudah tersedia)
jupyter nbconvert --to notebook --execute --inplace notebooks/fraud_detection.ipynb   # atau buka & Run All

# 2) Ekspor + verifikasi inferensi .joblib (29 fitur)
python -m scripts.export_joblib
python -m scripts.verify_joblib

# 3) Skor batch via model.pkl
python -m src.predict --input data/pengajuan_baru.csv --output reports/skor.csv        # batch >= 1000
python -m src.predict --input data/satu_pengajuan.csv --threshold 0.0317             # batch kecil/satu baris

# 4) Backend service (bash)
API_KEY=rahasia python -m uvicorn src.api:app --port 8000
# PowerShell: $env:API_KEY="rahasia"; python -m uvicorn src.api:app --port 8000

# 5) Cek cepat end-to-end (model + API)
python -m scripts.smoke_test

# 6) Uji unit/integrasi
python -m pytest -q
```
Struktur: `notebooks/` (notebook), `src/` (fitur, prediksi, API), `models/` (model.pkl, model.joblib), `scripts/` (export & verifikasi joblib), `postman/`, `docs/`, `tests/`, `reports/`.

Panduan deploy ke VPS (Ubuntu + systemd + Nginx/HTTPS): `docs/DEPLOY_VPS.md`.
Panduan untuk penguji (fokus `POST /predict`): `docs/PANDUAN_PENGUJI.md`.
Checklist pengumpulan tugas + daftar screenshot: `docs/CHECKLIST_PENGUMPULAN.md`.
