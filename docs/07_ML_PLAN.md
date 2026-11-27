# 07 — ML Plan

Dua model klasik, dilatih sekali offline, dimuat sekali saat pertama dipakai
(lazy singleton). Tanpa GPU. Seluruh proses training dapat direproduksi dengan
`python -m ml.train` dari folder `backend/`.

> **Status implementasi:** infrastruktur runtime, endpoint `/model/info`, dan
> vektor fitur sudah tersedia. Dataset & training (T3.1/T3.3/T3.5/T3.6)
> dikerjakan terpisah oleh pemilik ML pada fase berikutnya.

## 1. Model

| Model | Input | Algoritma | Output |
|---|---|---|---|
| **URL model** | Fitur lexical dari string URL | RandomForest (baseline: LogisticRegression) | P(phishing) |
| **Text model** | Teks pesan / body email | TF-IDF (word 1–2 gram + char 3–5 gram) + LogisticRegression (baseline: MultinomialNB) | P(phishing) |

## 2. Dataset

> **Penting:** dataset fitur siap-pakai (mis. UCI Phishing Websites) memuat fitur yang tidak bisa dihitung ulang dari URL mentah (page rank, traffic, dll). Jangan dipakai untuk inferensi nyata. Bangun dataset dari **URL mentah**.

### URL

| Kelas | Sumber (pilih yang tersedia) | Catatan |
|---|---|---|
| Phishing (1) | OpenPhish community feed, Phishing.Database (GitHub), PhishTank (butuh akun/API), dataset Kaggle "Phishing Site URLs" | Hanya **string URL**; jangan buka/unduh isinya |
| Benign (0) | Tranco top list (domain populer) + path umum | Tambahkan variasi path/query agar tidak hanya domain polos |

Target ukuran: 10–30 ribu URL per kelas (seimbang atau class_weight). Simpan di
`backend/ml/datasets/` (**tidak di-commit**; tulis cara unduh di
`datasets/README.md`).

Langkah bersih-bersih: lowercase host, hapus duplikat, buang URL > 2048 karakter,
buang URL internal/localhost, label konflik (muncul di kedua kelas) dibuang.

### Teks

| Kelas | Sumber | Catatan |
|---|---|---|
| Phishing/penipuan (1) | Nazario phishing corpus, dataset Kaggle phishing email, SMS spam/smishing dataset | Bahasa Inggris |
| Ham (0) | SpamAssassin ham / Enron sample, SMS ham | Bahasa Inggris |
| Indonesia (1 & 0) | **Dibuat sendiri**: 150–300 pesan sintetis berlabel (paket tertahan, APK undangan, OTP, hadiah, bank palsu vs. pesan normal) | Tulis templat + variasi; tandai sebagai sintetis di README |

Keterbatasan wajib ditulis: data Indonesia kecil & sintetis → performa di dunia
nyata bisa lebih rendah.

Kebijakan commit: korpus Inggris mentah **tidak** di-commit. Dataset teks
Indonesia sintetis yang kecil (`backend/ml/datasets/text_id.jsonl`, tanpa PII)
**boleh** di-commit agar transparan dan reproducible; `.gitignore` sudah
mengecualikan file ini.

## 3. Fitur URL (`app/analyzers/features.py`, dipakai juga saat inferensi)

Fungsi tunggal `extract_url_features(url) -> dict` adalah **satu-satunya sumber
perhitungan fitur** (dipakai training **dan** API — jangan menulis dua versi).

Untuk model, gunakan `url_feature_vector(url) -> list[float]`:

- mengambil nilai dari `extract_url_features`;
- mengikuti urutan tetap `FEATURE_NAMES`;
- membuang metadata string `registered_domain` (bukan fitur numerik);
- mengubah nilai bool menjadi 0/1.

`FEATURE_NAMES` adalah kontrak train/inferensi. Mengubah isi atau urutannya
berarti model **harus dilatih ulang** dan versinya dinaikkan.

| Kelompok | Fitur |
|---|---|
| Panjang | `len_url`, `len_host`, `len_path`, `len_query` |
| Karakter | `n_dots`, `n_hyphens`, `n_underscores`, `n_digits`, `n_special`, `digit_ratio`, `n_at`, `n_percent`, `n_slash` |
| Host | `is_ip_host`, `n_subdomains`, `has_punycode`, `tld_suspicious`, `host_entropy`, `has_port` |
| Skema | `is_https`, `has_userinfo` |
| Semantik | `n_sensitive_keywords` (login, verify, secure, akun, update, bank, …), `brand_in_subdomain_or_path`, `min_levenshtein_to_brand`, `is_official_brand_domain` |
| Lain | `is_shortener`, `path_depth`, `n_params` |
| Metadata (bukan fitur model) | `registered_domain` — dipakai untuk group split/analisis, tidak masuk vektor |

Tidak ada fitur yang butuh jaringan (WHOIS/TLS dipakai hanya di lapisan intel).

## 4. Prosedur training (`ml/train.py`)

1. Muat dataset → bersihkan → hitung fitur dengan `url_feature_vector`.
2. **Split berbasis domain** (`GroupShuffleSplit` per registered domain) 80/20 agar domain yang sama tidak muncul di train dan test (mencegah kebocoran).
3. Latih baseline (LogReg) dan model utama (RandomForest, `n_estimators` ~200, `class_weight="balanced"`), `random_state` tetap.
4. Validasi silang 5-fold pada train; laporkan rata-rata ± std.
5. Evaluasi pada test: precision, recall, F1, ROC-AUC, confusion matrix, daftar 20 FP & 20 FN contoh (disimpan ke `artifacts/errors_url.json`).
6. Pilih ambang keputusan; verdict API memakai skor kontinu, bukan ambang biner ML.
7. Simpan artefak (lihat tabel di bawah) + cetak ringkasan untuk disalin ke README.
8. Model teks: stratified split, hapus duplikat teks persis, latih Pipeline TF-IDF + LogReg, evaluasi keseluruhan dan subset Indonesia.

### Artefak yang dihasilkan

| File | Isi |
|---|---|
| `url_model.pkl` | Model sklearn untuk vektor numerik URL (`predict_proba`) |
| `text_model.pkl` | Pipeline sklearn (TF-IDF + classifier) untuk teks mentah |
| `metrics.json` | Versi, tanggal, dataset, metrik tiap model |
| `checksums.txt` | SHA-256 artefak, format `<sha256>  <nama-file>` per baris |
| `errors_url.json` | Contoh FP/FN URL untuk analisis di README |

`metrics.json` minimal:

```json
{
  "url": {
    "version": "url-rf-2026-11-27",
    "trained_on": "2026-11-27",
    "dataset": { "source": "OpenPhish + Tranco", "n_train": 16000, "n_test": 4000 },
    "metrics": { "precision": 0.93, "recall": 0.91, "f1": 0.92, "roc_auc": 0.97 }
  },
  "text": {
    "version": "text-lr-2026-11-27",
    "trained_on": "2026-11-27",
    "dataset": { "source": "Nazario + SMS spam + sintetis ID", "n_train": 8000, "n_test": 2000 },
    "metrics": { "precision": 0.90, "recall": 0.88, "f1": 0.89, "roc_auc": 0.95 }
  }
}
```

`checksums.txt`:

```
<sha256-url_model.pkl>  url_model.pkl
<sha256-text_model.pkl>  text_model.pkl
```

## 5. Target & pelaporan

| Metrik | Target (bukan jaminan) |
|---|---|
| URL F1 (test, group split) | ≥ 0.90 |
| Teks F1 (test) | ≥ 0.90 (Inggris); laporkan terpisah untuk subset Indonesia |
| Latensi inferensi | < 50 ms per prediksi |
| Ukuran `.pkl` | < 25 MB per file (turunkan `n_estimators`/`max_depth` bila perlu) |

Laporkan angka **aktual** apa adanya, termasuk jika di bawah target, beserta
analisis FP/FN. Jangan menyetel model pada data uji.

## 6. Integrasi runtime (`app/ml_runtime.py`)

Kontrak yang dipakai analyzer/scoring:

```python
get_ml_runtime().predict_url(url)   -> float | None
get_ml_runtime().predict_text(text) -> float | None
```

- **Lazy singleton:** model dimuat sekali saat pertama dipakai (termasuk
  `/health` atau scan pertama), bukan setiap request.
- **Lokasi artefak:** `ML_ARTIFACTS_DIR` bila diisi; default
  `backend/ml/artifacts/`.
- **Verifikasi checksum:** model hanya dimuat bila SHA-256 cocok dengan
  `checksums.txt`. Checksum hilang/salah → model itu dilewati, `available=false`
  untuk model tersebut, dan log peringatan. Model lain tetap bisa dipakai.
- **Fallback:** `None` berarti model terkait tidak tersedia; scan tetap selesai
  dengan rule+intel (`ml.available=false`, `ml.probability=null`).
- **Versi nyata:** `url_version`/`text_version` dibaca dari `metrics.json`
  (bukan string `"loaded"`). `ScanResult.ml.model_version` hanya diisi bila
  model yang relevan benar-benar dipakai.
- **Status parsial:** `/health` melaporkan `ml: ok` (kedua model),
  `partial` (satu model), atau `unavailable` (tidak ada).
- **`/model/info`:** mengembalikan objek model (versi, `trained_on`, dataset,
  metrik) atau `null` bila model tidak tersedia; endpoint tetap 200.
- **Keamanan:** `joblib.load` hanya untuk artefak buatan sendiri yang sudah
  lolos verifikasi checksum.

## 7. Pengujian ML

- `test_features.py`: `extract_url_features` pada contoh pasti + kontrak
  `FEATURE_NAMES`/`url_feature_vector` (jumlah, urutan, tipe float, tanpa
  `registered_domain`).
- `test_ml_runtime.py`: muat model kecil fixture; checksum valid/salah/hilang;
  model parsial; fallback saat model tidak ada; prediksi 0..1.
- `test_model_info.py`: `/model/info` 200, model `null`, status LLM, statistik
  blocklist.
- Smoke test: URL phishing sintetis jelas → P > 0.5; domain besar jelas aman →
  P < 0.5 (gunakan model kecil di fixture agar cepat).
- Uji ketahanan sederhana: tambahkan parameter query acak pada URL aman → skor
  tidak naik drastis (catat sebagai keterbatasan bila gagal).

## 8. Risiko model

| Risiko | Mitigasi |
|---|---|
| Bias sumber (benign = situs populer saja) | Tambah variasi path, domain mid-tier; catat di keterbatasan |
| Concept drift (phishing berubah) | Jelaskan bahwa retraining periodik diperlukan; skrip siap pakai |
| Overfitting ke pola dataset | Group split, CV, bandingkan dengan baseline |
| Data Indonesia kecil | Tandai sintetis; rule `MSG_*` sebagai penopang |
| Artefak rusak/tidak cocok versi | Checksum + `metrics.json`; gagal muat → fallback, bukan crash |
