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
| **Validasi** | 2 | early stopping & pemilihan jumlah pohon |
| Train akhir | 0–2 | latih ulang model final |
| **Uji** | 3 | skor akhir, tidak dipakai untuk tuning |

Split acak tidak dipakai agar tidak bocor informasi masa depan.

## Skor (TPR pada FPR 5%)
| Model | Validasi (bulan 2) | Uji (bulan 3) |
|---|---|---|
| Regresi logistik | 50,3% | 54,0% |
| **LightGBM** | **54,9%** | **57,0%** (CI 95%: 54,2–59,7%) |

AUC uji 0,914. Catatan: ambang skor dari validasi tidak stabil di bulan berikutnya (FPR naik ke ~9%), jadi ambang di `model.pkl` dikalibrasi pada bulan terbaru dan perlu dikalibrasi ulang berkala. Pada ambang global, nasabah jujur usia 50+ tertandai jauh lebih sering daripada usia <30 (perlu dipantau).

## Cara menjalankan
```bash
pip install -r requirements.txt
jupyter nbconvert --to notebook --execute --inplace notebooks/fraud_detection.ipynb   # atau buka & Run All
python -m src.predict --input data/pengajuan_baru.csv --output reports/skor.csv        # pakai model.pkl
```
Struktur: `notebooks/` (notebook), `src/` (fitur & prediksi), `models/model.pkl`, `reports/` (metrics.json, ROC).
