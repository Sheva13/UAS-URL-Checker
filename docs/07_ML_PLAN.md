# 07 — ML Plan

Dua model klasik, dilatih sekali offline, dimuat saat API start. Tanpa GPU. Seluruh proses dapat direproduksi dengan `python -m ml.train`.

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

Target ukuran: 10–30 ribu URL per kelas (seimbang atau class_weight). Simpan di `backend/ml/datasets/` (**tidak di-commit**; tulis cara unduh di `datasets/README.md`).

Langkah bersih-bersih: lowercase host, hapus duplikat, buang URL > 2048 karakter, buang URL internal/localhost, label konflik (muncul di kedua kelas) dibuang.

### Teks

| Kelas | Sumber | Catatan |
|---|---|---|
| Phishing/penipuan (1) | Nazario phishing corpus, dataset Kaggle phishing email, SMS spam/smishing dataset | Bahasa Inggris |
| Ham (0) | SpamAssassin ham / Enron sample, SMS ham | Bahasa Inggris |
| Indonesia (1 & 0) | **Dibuat sendiri**: 150–300 pesan sintetis berlabel (paket tertahan, APK undangan, OTP, hadiah, bank palsu vs. pesan normal) | Tulis templat + variasi; tandai sebagai sintetis di README |

Keterbatasan wajib ditulis: data Indonesia kecil & sintetis → performa di dunia nyata bisa lebih rendah.

## 3. Fitur URL (`ml/features.py`, dipakai juga saat inferensi)

Fungsi tunggal `extract_url_features(url) -> dict` (dipakai oleh training **dan** API — jangan menulis dua versi).

| Kelompok | Fitur |
|---|---|
| Panjang | `len_url`, `len_host`, `len_path`, `len_query` |
| Karakter | `n_dots`, `n_hyphens`, `n_underscores`, `n_digits`, `n_special`, `digit_ratio`, `n_at`, `n_percent`, `n_slash` |
| Host | `is_ip_host`, `n_subdomains`, `has_punycode`, `tld_suspicious`, `host_entropy`, `has_port` |
| Skema | `is_https`, `has_userinfo` |
| Semantik | `n_sensitive_keywords` (login, verify, secure, akun, update, bank, …), `brand_in_subdomain_or_path`, `min_levenshtein_to_brand` |
| Lain | `is_shortener`, `path_depth`, `n_params` |

Tidak ada fitur yang butuh jaringan (WHOIS/TLS dipakai hanya di lapisan intel).

## 4. Prosedur training (`ml/train.py`)

1. Muat dataset → bersihkan → hitung fitur.
2. **Split berbasis domain** (`GroupShuffleSplit` per registered domain) 80/20 agar domain yang sama tidak muncul di train dan test (mencegah kebocoran).
3. Latih baseline (LogReg) dan model utama (RandomForest, `n_estimators` ~200, `class_weight="balanced"`), `random_state` tetap.
4. Validasi silang 5-fold pada train; laporkan rata-rata ± std.
5. Evaluasi pada test: precision, recall, F1, ROC-AUC, confusion matrix, daftar 20 FP & 20 FN contoh (disimpan ke `artifacts/errors_url.csv`).
6. Pilih ambang keputusan; verdict API memakai skor kontinu, bukan ambang biner ML.
7. Simpan: `url_model.pkl`, `text_model.pkl`, `metrics.json` (metrik + versi + tanggal + ukuran data + seed), `checksums.txt` (SHA-256).
8. Cetak ringkasan untuk disalin ke README.

Model teks: sama, tanpa group split (gunakan stratified split) dan hapus duplikat teks persis.

## 5. Target & pelaporan

| Metrik | Target (bukan jaminan) |
|---|---|
| URL F1 (test, group split) | ≥ 0.90 |
| Teks F1 (test) | ≥ 0.90 (Inggris); laporkan terpisah untuk subset Indonesia |
| Latensi inferensi | < 50 ms per prediksi |
| Ukuran `.pkl` | < 25 MB (turunkan `n_estimators`/`max_depth` bila perlu) |

Laporkan angka **aktual** apa adanya, termasuk jika di bawah target, beserta analisis FP/FN. Jangan menyetel model pada data uji.

## 6. Integrasi runtime (`app/ml_runtime.py`)

- Muat model sekali saat startup; verifikasi checksum terhadap `checksums.txt`; jika gagal → `ml.available=false` dan log peringatan (aplikasi tetap jalan).
- `predict_url(url) -> float` dan `predict_text(text) -> float`.
- Versi model dikirim ke respons (`ml.model_version`) dan `/model/info`.
- `joblib.load` hanya untuk file buatan sendiri dengan checksum cocok.

## 7. Pengujian ML

- Unit test `extract_url_features` pada contoh pasti (IP host, punycode, `@`, panjang).
- Test bahwa training dan inferensi memakai fungsi fitur yang sama.
- Smoke test: URL phishing sintetis jelas → P > 0.5; domain besar jelas aman → P < 0.5 (gunakan model kecil di fixture agar cepat).
- Uji ketahanan sederhana: tambahkan parameter query acak pada URL aman → skor tidak naik drastis (catat sebagai keterbatasan bila gagal).

## 8. Risiko model

| Risiko | Mitigasi |
|---|---|
| Bias sumber (benign = situs populer saja) | Tambah variasi path, domain mid-tier; catat di keterbatasan |
| Concept drift (phishing berubah) | Jelaskan bahwa retraining periodik diperlukan; skrip siap pakai |
| Overfitting ke pola dataset | Group split, CV, bandingkan dengan baseline |
| Data Indonesia kecil | Tandai sintetis; rule `MSG_*` sebagai penopang |
