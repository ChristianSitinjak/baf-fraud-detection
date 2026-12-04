# Deploy ke VPS (Ubuntu) — mengikuti tugas di kelas

Panduan ini memetakan setiap item tugas ke langkah deploy di VPS:

| Item tugas | Di VPS |
|---|---|
| 1. Export model `.joblib` | `python -m scripts.export_joblib` |
| 1a. Verifikasi inferensi `.joblib` | `python -m scripts.verify_joblib` |
| 1a.i. Input seluruh fitur | 29 fitur (22 wajib, 7 opsional) |
| 1a.ii. Output dapat diatur | `--threshold` / query `?threshold=` |
| 2a. Endpoint `/predict` | Uvicorn + FastAPI, `src/api.py` |
| 2a.i. Load joblib | `joblib.load`, import sklearn/lightgbm |
| 2a.ii. Parameter fitur | Pydantic: 22 wajib, 7 opsional |
| 2a.iii. Response | `model_name`, `model_version`, `fraud_score`, `is_fraud`, `threshold` |
| 2b. Static key `x-api-key` | environment `API_KEY` |
| 2c. Postman/Swagger | `/docs` + koleksi di `postman/` |

Asumsi: VPS **Ubuntu 22.04/24.04**, punya akses SSH, dan project sudah ada di
GitHub (atau akan diunggah lewat `scp`/WinSCP). Domain bersifat opsional.

---

## 1. Masuk ke VPS

Dari PowerShell komputer lokal:

```powershell
ssh ubuntu@IP_VPS
```

Ganti `ubuntu` sesuai user VPS (bisa `root` atau user lain).

## 2. Install kebutuhan sistem

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-venv python3-pip git nginx libgomp1
python3 --version
```

`libgomp1` dibutuhkan LightGBM. Jika `python3 --version` masih 3.10/3.11,
project tetap bisa jalan selama wheel `scikit-learn==1.9.1` dan
`lightgbm==4.7.0` tersedia untuk versi Python tersebut.

## 3. Ambil project dari GitHub

```bash
sudo mkdir -p /opt/baf-fraud-detection
sudo chown -R "$USER":"$USER" /opt/baf-fraud-detection

git clone https://github.com/USERNAME/REPO.git /opt/baf-fraud-detection
cd /opt/baf-fraud-detection
```

Kalau belum memakai GitHub, dari Windows buat arsip tanpa `data/Base.csv`
(213 MB dan tidak dibutuhkan untuk serving):

```powershell
tar -czf baf-fraud-detection.tar.gz --exclude="baf-fraud-detection/data/Base.csv" baf-fraud-detection
scp baf-fraud-detection.tar.gz ubuntu@IP_VPS:/tmp/
```

Lalu di VPS:

```bash
sudo tar -xzf /tmp/baf-fraud-detection.tar.gz -C /opt
sudo chown -R "$USER":"$USER" /opt/baf-fraud-detection
```

## 4. Buat virtual environment dan install dependency

```bash
cd /opt/baf-fraud-detection
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## 5. Export dan verifikasi model `.joblib` (item 1)

```bash
python -m scripts.export_joblib
python -m scripts.verify_joblib
```

Output yang benar kira-kira:

```text
fitur      : 29/29 terisi (22 wajib, 7 opsional)
cocok      : skor .joblib == .pkl
{
  "model_name": "baf-lightgbm",
  ...
  "fraud_score": 0.0009303796496767981,
  "is_fraud": false,
  "threshold": 0.031742386767173926
}
```

Uji output yang dapat diatur:

```bash
python -m scripts.verify_joblib --threshold 0.05
```

Uji contoh penipuan:

```bash
python -m scripts.cek_fraud --contoh penipuan
```

## 6. Uji API secara manual sebelum dibuat permanen

```bash
API_KEY=rahasia .venv/bin/uvicorn src.api:app --host 0.0.0.0 --port 8000
```

Penting: `--host 0.0.0.0` agar bisa diakses dari luar VPS. Dari terminal lain:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/v1/models
```

Uji prediksi:

```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H "Content-Type: application/json" \
  -H "x-api-key: rahasia" \
  --data-binary @postman/contoh_penipuan.json
```

Response harus berisi `"is_fraud": true`.

Hentikan dengan `Ctrl + C`.

## 7. Jadikan service permanen (systemd)

Buat API key acak:

```bash
openssl rand -hex 24
```

Simpan ke file environment yang tidak ikut Git:

```bash
sudo tee /etc/baf-fraud.env >/dev/null <<'EOF'
API_KEY=ganti-dengan-hasil-openssl-di-atas
EOF
sudo chmod 600 /etc/baf-fraud.env
```

Buat service:

```bash
sudo tee /etc/systemd/system/baf-fraud.service >/dev/null <<EOF
[Unit]
Description=BAF Fraud Detection API
After=network.target

[Service]
User=$USER
WorkingDirectory=/opt/baf-fraud-detection
EnvironmentFile=/etc/baf-fraud.env
ExecStart=/opt/baf-fraud-detection/.venv/bin/uvicorn src.api:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
```

Aktifkan:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now baf-fraud
sudo systemctl status baf-fraud --no-pager
```

Lihat log:

```bash
journalctl -u baf-fraud -f
```

## 8. Nginx + HTTPS (disarankan)

Kalau punya domain yang diarahkan ke IP VPS (misalnya `api.contoh.com`):

```bash
sudo tee /etc/nginx/sites-available/baf-fraud >/dev/null <<'EOF'
server {
    listen 80;
    server_name api.contoh.com;

    client_max_body_size 2m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

sudo ln -s /etc/nginx/sites-available/baf-fraud /etc/nginx/sites-enabled/baf-fraud
sudo nginx -t
sudo systemctl reload nginx
```

Pasang HTTPS gratis:

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d api.contoh.com
```

Buka firewall:

```bash
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable
```

Kalau **tanpa domain** dan ingin langsung port 8000:

```bash
# ubah ExecStart menjadi --host 0.0.0.0, lalu:
sudo ufw allow 8000/tcp
```

Jangan lupa buka port yang sama di firewall panel VPS (AWS Security Group,
GCP Firewall, atau panel penyedia lain).

## 9. Uji dari komputer lokal

```powershell
curl.exe https://api.contoh.com/health
curl.exe https://api.contoh.com/v1/models
```

Atau tanpa domain:

```powershell
curl.exe http://IP_VPS:8000/health
```

Uji prediksi dari PowerShell:

```powershell
$body = Get-Content "postman/contoh_penipuan.json" -Raw

Invoke-RestMethod -Method Post `
  -Uri "https://api.contoh.com/predict" `
  -Headers @{"x-api-key"="API_KEY_ANDA"} `
  -ContentType "application/json" `
  -Body $body | ConvertTo-Json
```

## 10. Swagger dan Postman (item 2c)

- Swagger: `https://api.contoh.com/docs`
  1. Klik **Authorize**.
  2. Isi `x-api-key` dengan `API_KEY`.
  3. Buka `POST /predict` → **Try it out** → **Execute**.
- Postman:
  1. Import `postman/BAF_Fraud_Detection.postman_collection.json`.
  2. Set `baseUrl` = `https://api.contoh.com`.
  3. Set `apiKey` = nilai `API_KEY`.
- Google Docs: salin isi `docs/API.md` ke Google Docs, lalu cantumkan URL
  Swagger dan contoh request/response. Jangan menulis API key asli di dokumen
  yang dibagikan publik.

## 11. Checklist keberhasilan

Jalankan di VPS:

```bash
cd /opt/baf-fraud-detection
source .venv/bin/activate
python -m scripts.smoke_test
python -m pytest -q
```

Yang harus terlihat:

```text
HASIL: SEMUA BERHASIL - 16/16 cek lulus
28 passed
```

Lalu dari luar VPS:

| Cek | Hasil benar |
|---|---|
| `GET /health` | `200` + `status: ok` |
| `GET /v1/models` | `200` + metadata model |
| `POST /predict` + key | `200` + `fraud_score`, `is_fraud` |
| `POST /predict` tanpa key | `401` |
| Body fitur wajib hilang | `422` |
| `/docs` | Swagger terbuka |

## Troubleshooting

| Gejala | Penyebab / solusi |
|---|---|
| `Connection refused` dari luar | Uvicorn masih `127.0.0.1`, atau port belum dibuka di `ufw`/security group |
| `502 Bad Gateway` (Nginx) | Service mati: `systemctl status baf-fraud`, `journalctl -u baf-fraud -e` |
| `401` | Header `x-api-key` tidak dikirim / beda dengan `API_KEY` |
| `422` | Fitur wajib hilang, tipe salah, atau nama field typo |
| `Model ... tidak ditemukan` | Jalankan `python -m scripts.export_joblib` |
| `libgomp.so.1: cannot open shared object file` | `sudo apt install -y libgomp1` |
| Error versi sklearn/lightgbm saat load | Pastikan `pip install -r requirements.txt` memakai versi yang sama dengan saat model dibuat |
| `Address already in use` | Hentikan proses lama atau ganti port |
