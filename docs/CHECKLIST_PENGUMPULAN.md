# Checklist Pengumpulan Tugas — BAF Fraud Detection

Inti yang dinilai adalah **endpoint `POST /predict`**. Semua bukti di bawah
diarahkan ke endpoint itu; `/health` hanya pendukung.

## Alamat yang dipakai

| Item | Nilai |
|---|---|
| Base URL | `http://149.41.198.182:8000` |
| Endpoint prediksi | `http://149.41.198.182:8000/predict` |
| Swagger UI | `http://149.41.198.182:8000/docs` |
| Header keamanan | `x-api-key: <API_KEY>` (kirim terpisah) |
| Model | `baf-lightgbm` versi `e68169dbbb40` |

---

## 1. Peta item tugas → bukti

| Item tugas | Status | Bukti yang dikumpulkan |
|---|---|---|
| Export model `.joblib` | selesai | file `models/model.joblib` + screenshot output `python -m scripts.export_joblib` |
| Verifikasi inferensi `.joblib` | selesai | screenshot `python -m scripts.verify_joblib` (baris `cocok : skor .joblib == .pkl`) |
| Input seluruh fitur | selesai | screenshot Swagger `POST /predict` yang menampilkan 29 field (22 wajib, 7 opsional) |
| Output dapat diatur | selesai | screenshot request `POST /predict?threshold=0.05` dan nilai `threshold` berubah |
| Endpoint `/predict` | selesai | URL `http://149.41.198.182:8000/predict` + screenshot response `200` |
| Load `.joblib` + sklearn | selesai | `src/inference.py` (`joblib.load`, `import sklearn`, `lightgbm`) |
| Parameter fitur wajib/opsional | selesai | `src/api.py` class `ApplicationRequest` (`Field(...)` vs `Field(None)`) |
| Response contract | selesai | JSON berisi `model_name`, `model_version`, `fraud_score`, `is_fraud`, `threshold` |
| Static key `x-api-key` | selesai | screenshot `401` tanpa key + `200` dengan key |
| Postman/Swagger | selesai | link `/docs` + file koleksi Postman |

---

## 2. Screenshot yang perlu diambil

Ambil 6 screenshot ini, beri nama jelas:

| No | Nama file | Isi |
|---|---|---|
| 1 | `01_export_joblib.png` | terminal VPS: `python -m scripts.export_joblib` |
| 2 | `02_verify_joblib.png` | terminal VPS: `python -m scripts.verify_joblib` (`cocok : skor .joblib == .pkl`) |
| 3 | `03_swagger_predict_fraud.png` | browser `/docs`, `POST /predict`, body penipuan, response `is_fraud: true` |
| 4 | `04_swagger_predict_normal.png` | browser `/docs`, body pengajuan, response `is_fraud: false` |
| 5 | `05_threshold.png` | browser, `POST /predict?threshold=0.05`, field `threshold` = `0.05` |
| 6 | `06_401_tanpa_key.png` | Postman/curl tanpa header → `401` |

Tambahan yang bagus (opsional):

| No | Nama file | Isi |
|---|---|---|
| 7 | `07_health.png` | `/health` → `200` (bukti service hidup) |
| 8 | `08_pytest.png` | `python -m pytest -q` → `28 passed` |
| 9 | `09_smoke_test.png` | `python -m scripts.smoke_test` → `16/16 cek lulus` |

> Saat screenshot Swagger, klik **Authorize** dulu, lalu **jangan** biarkan
> API key terlihat penuh. Kalau terlanjur terlihat, ganti key sebelum
> dikumpulkan.

---

## 3. File yang dikumpulkan

| File | Keterangan |
|---|---|
| `models/model.joblib` | artefak model untuk serving |
| `postman/BAF_Fraud_Detection.postman_collection.json` | koleksi request |
| `postman/contoh_pengajuan.json` | body contoh nasabah normal |
| `postman/contoh_penipuan.json` | body contoh penipuan |
| `docs/API.md` | dokumentasi API (bisa disalin ke Google Docs) |
| `docs/PANDUAN_PENGUJI.md` | panduan singkat untuk penguji |
| `src/api.py`, `src/inference.py`, `src/schema.py` | implementasi backend |

Yang **tidak perlu** dikumpulkan: `data/Base.csv`, folder `.venv`, `.git`.

---

## 4. Teks siap tempel di form pengumpulan

```text
Judul: BAF Fraud Detection — Model .joblib + FastAPI /predict

Model
- Nama    : baf-lightgbm
- Versi   : e68169dbbb40 (SHA-256 artefak .joblib, 12 karakter)
- Artefak : models/model.joblib

Endpoint prediksi
- URL     : http://149.41.198.182:8000/predict
- Method  : POST
- Header  : x-api-key: <API_KEY dikirim terpisah>
- Swagger : http://149.41.198.182:8000/docs

Contoh response
{
  "model_name": "baf-lightgbm",
  "model_version": "e68169dbbb40",
  "fraud_score": 0.8457823483897209,
  "is_fraud": true,
  "threshold": 0.031742386767173926
}

Fitur
- 29 fitur: 22 wajib, 7 opsional (opsional diisi -1 bila tidak dikirim)

Output dapat diatur
- POST /predict?threshold=0.05

Keamanan
- Static API key pada header x-api-key
- Tanpa key / key salah -> 401

Dokumentasi
- Swagger UI: http://149.41.198.182:8000/docs
- Postman  : postman/BAF_Fraud_Detection.postman_collection.json
- Uraian   : docs/API.md
```

---

## 5. Perintah untuk menghasilkan screenshot 1, 2, 8, 9

Di VPS:

```bash
cd /opt/baf-fraud-detection
source .venv/bin/activate

python -m scripts.export_joblib
python -m scripts.verify_joblib
python -m scripts.smoke_test
python -m pytest -q
```

Target output:

```text
fitur      : 29/29 terisi (22 wajib, 7 opsional)
cocok      : skor .joblib == .pkl
HASIL: SEMUA BERHASIL - 16/16 cek lulus
28 passed
```

## 6. Perintah untuk screenshot 3–6 (dari laptop)

Jalankan dari folder project supaya path `postman/...` ditemukan:

```powershell
cd "C:\Users\SAMUEL CHRISTIAN\UNIVERSITAS\CAKRAWALA\SEMESTER 5\MLOps & Model Deployment\baf-fraud-detection"
```

Penipuan (`is_fraud: true`):

```powershell
curl.exe -X POST "http://149.41.198.182:8000/predict" `
  -H "Content-Type: application/json" `
  -H "x-api-key: <API_KEY>" `
  --data-binary "@postman/contoh_penipuan.json"
```

Normal (`is_fraud: false`):

```powershell
curl.exe -X POST "http://149.41.198.182:8000/predict" `
  -H "Content-Type: application/json" `
  -H "x-api-key: <API_KEY>" `
  --data-binary "@postman/contoh_pengajuan.json"
```

Threshold diubah:

```powershell
curl.exe -X POST "http://149.41.198.182:8000/predict?threshold=0.05" `
  -H "Content-Type: application/json" `
  -H "x-api-key: <API_KEY>" `
  --data-binary "@postman/contoh_pengajuan.json"
```

Tanpa API key (`401`):

```powershell
curl.exe -i -X POST "http://149.41.198.182:8000/predict" `
  -H "Content-Type: application/json" `
  --data-binary "@postman/contoh_penipuan.json"
```

---

## 7. Sebelum dikumpulkan

- [ ] API jalan permanen: `systemctl status baf-fraud` → `active (running)`
- [ ] `/predict` bisa diakses dari jaringan luar (bukan hanya `127.0.0.1`)
- [ ] API key sudah diganti dari `rahasia` menjadi acak (`openssl rand -hex 24`)
- [ ] Key **tidak** tertulis di dokumen/screenshot yang dikumpulkan
- [ ] Semua screenshot sudah diambil dan diberi nama sesuai tabel
- [ ] Link Swagger diuji ulang tepat sebelum dikumpulkan
