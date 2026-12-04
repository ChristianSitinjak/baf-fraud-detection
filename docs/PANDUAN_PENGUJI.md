# Panduan Penguji — Endpoint `/predict` (BAF Fraud Detection)

Dokumen ini untuk dosen/teman/reviewer yang akan menguji model. Yang diuji
adalah **`POST /predict`**, bukan `/health`.

> Ganti `http://149.41.198.182:8000` dengan alamat VPS kamu kalau berubah,
> dan isi API key lewat jalur pribadi (jangan ditulis di dokumen publik).

## Informasi akses

| Item | Nilai |
|---|---|
| **Endpoint yang diuji** | **`POST /predict`** |
| Base URL | `http://149.41.198.182:8000` |
| URL lengkap | `http://149.41.198.182:8000/predict` |
| Swagger UI | `http://149.41.198.182:8000/docs` |
| Header keamanan | `x-api-key: <API_KEY>` |
| Koleksi Postman | `postman/BAF_Fraud_Detection.postman_collection.json` |
| Body contoh (fraud) | `postman/contoh_penipuan.json` |
| Body contoh (normal) | `postman/contoh_pengajuan.json` |

`/health` dan `/v1/models` hanya pengecekan internal pemilik VPS (lihat
bagian **Lampiran** di bawah). Keduanya **tidak** menjalankan model.

---

## Cara 1 — Swagger (paling mudah, disarankan)

1. Buka `http://149.41.198.182:8000/docs`
2. Klik tombol **Authorize** di kanan atas.
3. Isi kolom **Value** dengan API key → **Authorize** → **Close**.
4. Buka endpoint **`POST /predict`** → klik **Try it out**.
5. Tempel isi salah satu file body:
   - `postman/contoh_penipuan.json` → hasil harus **FRAUD**
   - `postman/contoh_pengajuan.json` → hasil harus **BUKAN FRAUD**
6. Klik **Execute**.
7. Cek response `200` dan field `fraud_score`, `is_fraud`, `threshold`.

## Cara 2 — Postman

1. Import `postman/BAF_Fraud_Detection.postman_collection.json`.
2. Buka tab **Variables** koleksi, isi:
   - `baseUrl` = `http://149.41.198.182:8000`
   - `apiKey` = API key
3. Jalankan request **Predict - contoh penipuan** → harus `200` dan
   `is_fraud: true`.
4. Opsional, uji kasus negatif:
   - **Negatif - tanpa API key** → `401`
   - **Negatif - API key salah** → `401`
   - **Negatif - fitur wajib hilang** → `422`

## Cara 3 — curl / PowerShell

Prediksi contoh penipuan (jalankan dari folder project, karena memakai
path relatif `postman/...`):

```bash
curl -X POST http://149.41.198.182:8000/predict \
  -H "Content-Type: application/json" \
  -H "x-api-key: API_KEY_DEMO" \
  --data-binary @postman/contoh_penipuan.json
```

PowerShell:

```powershell
cd "C:\Users\SAMUEL CHRISTIAN\UNIVERSITAS\CAKRAWALA\SEMESTER 5\MLOps & Model Deployment\baf-fraud-detection"

$body = Get-Content "postman\contoh_penipuan.json" -Raw

Invoke-RestMethod -Method Post `
  -Uri "http://149.41.198.182:8000/predict" `
  -Headers @{"x-api-key"="API_KEY_DEMO"} `
  -ContentType "application/json" `
  -Body $body | ConvertTo-Json
```

---

## Response yang diharapkan

Contoh penipuan (`postman/contoh_penipuan.json`):

```json
{
  "model_name": "baf-lightgbm",
  "model_version": "e68169dbbb40",
  "fraud_score": 0.8457823483897209,
  "is_fraud": true,
  "threshold": 0.031742386767173926
}
```

Contoh nasabah normal (`postman/contoh_pengajuan.json`):

```json
{
  "model_name": "baf-lightgbm",
  "model_version": "e68169dbbb40",
  "fraud_score": 0.0009303796496767981,
  "is_fraud": false,
  "threshold": 0.031742386767173926
}
```

Arti field:

| Field | Arti |
|---|---|
| `model_name` | Nama model (`baf-lightgbm`) |
| `model_version` | Versi artefak `.joblib` (hash SHA-256, 12 karakter) |
| `fraud_score` | Probabilitas penipuan 0–1 |
| `is_fraud` | `true` jika `fraud_score >= threshold` |
| `threshold` | Ambang yang dipakai |

`is_fraud: true` = **FRAUD**, `is_fraud: false` = **BUKAN FRAUD**.

## Output yang dapat diatur

Tambahkan query `?threshold=` pada URL `/predict`. Contoh, ambang dilonggarkan
menjadi `0.05`:

```bash
curl -X POST "http://149.41.198.182:8000/predict?threshold=0.05" \
  -H "Content-Type: application/json" \
  -H "x-api-key: API_KEY_DEMO" \
  --data-binary @postman/contoh_pengajuan.json
```

Nilai `threshold` di response akan berubah menjadi `0.05`, dan `is_fraud`
dihitung ulang dari `fraud_score >= threshold`.

## Fitur yang dikirim

Model memakai **29 fitur**:

- **22 wajib** — kalau tidak dikirim, response `422`.
- **7 opsional** — boleh dihilangkan; nilainya diisi `-1` dan ditandai
  sebagai *missing* oleh model.

Field asing (misalnya `fraud_bool`) ditolak `422` karena schema memakai
`extra="forbid"`.

## Error yang umum

| Status | Penyebab |
|---|---|
| `401` | Header `x-api-key` tidak ada atau salah |
| `422` | Fitur wajib hilang, tipe data salah, atau nama field typo |
| `404` | URL salah (harus berakhir `/predict`) |
| `405` | Memakai `GET`, padahal `/predict` hanya menerima `POST` |
| `502` | Service mati (kalau di belakang Nginx) |

---

## Lampiran — endpoint internal (bukan untuk pengujian model)

Hanya dipakai pemilik VPS untuk memastikan service hidup:

| Endpoint | Fungsi | Menjalankan model? |
|---|---|---|
| `GET /health` | cek server hidup + model sudah ter-load | tidak |
| `GET /v1/models` | metadata model (kompatibilitas monitoring) | tidak |
| `GET /docs` | Swagger UI | tidak |

Kalau `/health` mengembalikan `200` tetapi `/predict` gagal, masalahnya ada
pada API key atau body request — bukan pada server.

## Checklist pemilik VPS sebelum dibagikan

- [ ] `POST /predict` + API key → `200` dan `is_fraud` sesuai contoh
- [ ] Tanpa API key → `401`
- [ ] Body fitur wajib hilang → `422`
- [ ] `?threshold=0.05` mengubah nilai `threshold` di response
- [ ] Swagger `/docs` bisa dibuka dari luar VPS dan tombol **Authorize** muncul
- [ ] `GET /health` → `200` dan `status: ok`
- [ ] `python -m scripts.smoke_test` → `16/16 cek lulus`
- [ ] `python -m pytest -q` → `28 passed`
- [ ] API key dikirim lewat jalur pribadi, bukan di repo publik
- [ ] Port 8000 terbuka di firewall VPS **dan** panel penyedia
- [ ] Service systemd aktif: `systemctl status baf-fraud`
