# API Deteksi Penipuan BAF

Backend service FastAPI memuat model hasil ekspor `models/model.joblib` dan
mengekspos `POST /predict`.

## Menjalankan

```bash
pip install -r requirements.txt
python -m scripts.export_joblib          # model.pkl -> model.joblib
API_KEY=rahasia uvicorn src.api:app --port 8000
```

PowerShell:

```powershell
$env:API_KEY="rahasia"; python -m uvicorn src.api:app --port 8000
```

| Variabel | Default | Keterangan |
|---|---|---|
| `API_KEY` | *(wajib)* | Static security key; service menolak start jika kosong. |
| `MODEL_PATH` | `models/model.joblib` | Lokasi bundle model. |

- Swagger UI: <http://localhost:8000/docs> — klik **Authorize**, isi `x-api-key` dengan nilai `API_KEY`.
- OpenAPI JSON: <http://localhost:8000/openapi.json>
- Health check: `GET /health` (tanpa API key)
- Metadata model: `GET /v1/models` dan `GET /v1/models/{id}` (tanpa API key, untuk probe/monitoring)

## Autentikasi

Semua request `POST /predict` wajib menyertakan header:

```
x-api-key: <API_KEY>
```

Key dibandingkan dengan `secrets.compare_digest`. Key salah atau tidak ada
menghasilkan `401 Unauthorized`.

## Metadata model

Probe/monitoring dapat memanggil tanpa API key:

```bash
curl http://localhost:8000/v1/models
```

```json
{
  "object": "list",
  "data": [
    {
      "id": "baf-lightgbm",
      "object": "model",
      "created": 1780000000,
      "owned_by": "baf-fraud-detection",
      "version": "e68169dbbb40",
      "endpoint": "/predict"
    }
  ]
}
```

`GET /v1/models/{id}` mengembalikan metadata model yang sama, atau `404` jika
id tidak dikenal. Endpoint ini bukan endpoint inferensi; prediksi tetap lewat
`POST /predict`.

## Request `POST /predict`

Body berupa satu objek JSON berisi **29 fitur pengajuan**: **22 wajib** dan
**7 opsional** (kolom sentinel; omitting atau nilai `-1` berarti data hilang).

| Fitur | Tipe | Wajib | Keterangan |
|---|---|:---:|---|
| `income` | float | ya | Pendapatan (0-1). |
| `name_email_similarity` | float | ya | Kemiripan nama dengan email (0-1). |
| `prev_address_months_count` | int | tidak | Lama di alamat sebelumnya (bulan). |
| `current_address_months_count` | int | tidak | Lama di alamat sekarang (bulan). |
| `customer_age` | int | ya | Usia nasabah. |
| `days_since_request` | float | ya | Hari sejak pengajuan. |
| `intended_balcon_amount` | float | tidak | Nominal balcon yang diminta. |
| `payment_type` | enum | ya | `AA`, `AB`, `AC`, `AD`, `AE`. |
| `zip_count_4w` | int | ya | Jumlah transaksi ZIP dalam 4 minggu. |
| `velocity_6h` | float | tidak | Velocity 6 jam. |
| `velocity_24h` | float | ya | Velocity 24 jam. |
| `velocity_4w` | float | ya | Velocity 4 minggu. |
| `bank_branch_count_8w` | int | ya | Jumlah cabang bank dalam 8 minggu. |
| `date_of_birth_distinct_emails_4w` | int | ya | Email berbeda dengan tanggal lahir sama. |
| `employment_status` | enum | ya | `CA`-`CG`. |
| `credit_risk_score` | int | ya | Skor risiko kredit. |
| `email_is_free` | int (0/1) | ya | Email gratis. |
| `housing_status` | enum | ya | `BA`-`BG`. |
| `phone_home_valid` | int (0/1) | ya | Telepon rumah valid. |
| `phone_mobile_valid` | int (0/1) | ya | Telepon seluler valid. |
| `bank_months_count` | int | tidak | Lama menjadi nasabah (bulan). |
| `has_other_cards` | int (0/1) | ya | Punya kartu lain. |
| `proposed_credit_limit` | float | ya | Limit kredit yang diajukan. |
| `foreign_request` | int (0/1) | ya | Permintaan dari luar negeri. |
| `source` | enum | ya | `INTERNET`, `TELEAPP`. |
| `session_length_in_minutes` | float | tidak | Durasi sesi (menit). |
| `device_os` | enum | ya | `linux`, `macintosh`, `other`, `windows`, `x11`. |
| `keep_alive_session` | int (0/1) | ya | Sesi keep-alive. |
| `device_distinct_emails_8w` | int | tidak | Email berbeda per perangkat (8 minggu). |

Contoh body lengkap: [`postman/contoh_pengajuan.json`](../postman/contoh_pengajuan.json)
(nasabah normal) dan [`postman/contoh_penipuan.json`](../postman/contoh_penipuan.json)
(contoh penipuan, menghasilkan `is_fraud: true`).

### Ambang yang dapat diatur

Default ambang adalah `threshold_valid` dari bundle (`0,031742`). Untuk
menyesuaikan output, kirim query parameter `threshold` (0-1):

```bash
curl -X POST "http://localhost:8000/predict?threshold=0.05" \
  -H "Content-Type: application/json" \
  -H "x-api-key: rahasia" \
  -d @postman/contoh_pengajuan.json
```

Nilai `threshold` pada response selalu menunjukkan ambang yang dipakai, dan
`is_fraud` dihitung sebagai `fraud_score >= threshold`.

### Melihat hasil dari terminal

Tanpa perlu API, mode interaktif:

```powershell
python -m scripts.cek_fraud

python -m scripts.cek_fraud --contoh normal     # BUKAN FRAUD
python -m scripts.cek_fraud --contoh penipuan   # FRAUD
```

Lewat API yang sedang berjalan:

```powershell
$env:API_KEY="rahasia"
python -m scripts.request_prediction --input postman/contoh_pengajuan.json   # BUKAN FRAUD
python -m scripts.request_prediction --input postman/contoh_penipuan.json    # FRAUD
```

## Response

```json
{
  "model_name": "baf-lightgbm",
  "model_version": "e68169dbbb40",
  "fraud_score": 0.0009303796496767981,
  "is_fraud": false,
  "threshold": 0.031742386767173926
}
```

| Field | Tipe | Keterangan |
|---|---|---|
| `model_name` | string | Nama model dari metadata bundle. |
| `model_version` | string | 12 karakter pertama SHA-256 file `model.joblib`. |
| `fraud_score` | float | Probabilitas penipuan (0-1). |
| `is_fraud` | bool | `fraud_score >= threshold`. |
| `threshold` | float | Ambang yang dipakai untuk request ini. |

## Error

| Status | Penyebab |
|---|---|
| `401` | Header `x-api-key` tidak ada / salah. |
| `422` | Fitur wajib hilang, tipe salah, kategori tidak dikenal, atau field tambahan. |
| `500` | Model gagal dimuat / error internal. |

## Verifikasi model `.joblib`

```bash
python -m scripts.export_joblib
python -m scripts.verify_joblib                          # contoh 29 fitur
python -m scripts.verify_joblib --input data/Base.csv --row 0
python -m scripts.verify_joblib --json postman/contoh_pengajuan.json --threshold 0.05
python -m scripts.smoke_test                             # cek end-to-end model + API
```

Script memuat `.joblib` secara mandiri, menjalankan inferensi dengan seluruh
29 fitur, membandingkan skornya dengan `models/model.pkl`, lalu mencetak
response JSON yang ambangnya dapat diatur lewat `--threshold`.

## Postman

Import [`postman/BAF_Fraud_Detection.postman_collection.json`](../postman/BAF_Fraud_Detection.postman_collection.json),
lalu set collection variable:

- `baseUrl` = `http://localhost:8000`
- `apiKey` = nilai `API_KEY` yang dipakai saat menjalankan service

Koleksi berisi request sukses (ambang default dan kustom), fitur opsional
dihilangkan, serta kasus negatif `401`/`422`.
