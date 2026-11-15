# 01 — Product Requirements Document (PRD)

**Produk:** PhishLens — Phishing Detection (Tema 5)
**Konteks:** Tugas Proyek Ethical Hacking, Teknik Informatika Polines (IK-3), PBL, individu atau maks. 3 orang
**Status:** Draft v1.0

## 1. Latar belakang

Phishing adalah vektor serangan paling umum yang mengandalkan manusia. Korban sering kesulitan menilai apakah sebuah tautan, email, atau pesan (SMS/WhatsApp) aman. Modus lokal seperti "paket tertahan", "APK undangan", "pemblokiran rekening", dan permintaan OTP sering lolos dari filter generik. Pengguna awam butuh alat yang bukan hanya memberi label, tetapi **menjelaskan alasan** dan **rekomendasi tindakan**.

## 2. Tujuan

| ID | Tujuan | Ukuran keberhasilan |
|---|---|---|
| G1 | Mendeteksi URL/email/pesan phishing secara akurat dan transparan | F1 ≥ 0.90 pada data uji (target, lihat `07_ML_PLAN.md`) |
| G2 | Menjelaskan alasan setiap verdict lewat daftar indikator | Setiap hasil memuat ≥ 1 indikator bila skor ≥ 30 |
| G3 | Berfungsi tanpa AI generatif; AI sebagai nilai tambah | Seluruh fitur jalan dengan `LLM_PROVIDER=none` |
| G4 | Memenuhi seluruh syarat tugas & rubrik | Checklist di bagian 9 lengkap |
| G5 | Aman & etis | Tidak ada eksekusi/pembukaan konten target; data dimasking sebelum ke LLM |

## 3. Non-goals

- Bukan filter email produksi / plugin mail server.
- Bukan pemblokir real-time di jaringan.
- Tidak melakukan eksploitasi, scanning agresif, atau mengunduh payload.
- Tidak ada autentikasi multi-user pada MVP.

## 4. Persona

| Persona | Kebutuhan | Skenario |
|---|---|---|
| **Pengguna awam (Rina)** | Cek cepat "ini aman atau tidak?" dengan penjelasan sederhana | Menempel SMS "paket tertahan" + link |
| **Mahasiswa/analis junior (Dimas)** | Melihat indikator teknis (header, SPF, domain age) | Mengunggah `.eml` dan membaca temuan |
| **Dosen penilai** | Memverifikasi fungsi, pengujian, dokumentasi | Menjalankan `docker compose up`, mencoba 3 fitur, membaca README |

## 4a. Cakupan fitur

| ID | Fitur | Deskripsi singkat | Prioritas |
|---|---|---|---|
| F1 | URL Analyzer | Analisis lexical, typosquatting, domain age, TLS, blocklist + ML URL | Must |
| F2 | Email Analyzer | Parse `.eml`: autentikasi, mismatch pengirim, link, lampiran + teks | Must |
| F3 | Message Analyzer | Analisis teks SMS/WhatsApp: pola social engineering + ML teks | Must |
| F4 | Risk Report & History | Skor, verdict, indikator, rekomendasi, riwayat, ekspor | Must |
| F5 | LLM Explainer | Penjelasan bahasa awam + rekomendasi (opsional) | Should |
| F6 | Feedback FP/FN | Pengguna menandai hasil salah untuk analisis keterbatasan | Could |
| F7 | Batch URL | Unggah daftar URL | Could |

## 5. User stories utama

- **US-1** Sebagai pengguna, saya menempel URL dan mendapat verdict + alasan dalam < 5 detik (tanpa LLM).
- **US-2** Sebagai pengguna, saya mengunggah file `.eml` dan melihat hasil autentikasi (SPF/DKIM/DMARC), kecocokan pengirim, dan URL di dalamnya yang dianalisis otomatis.
- **US-3** Sebagai pengguna, saya menempel teks pesan dan mendapat jenis modus (mis. "penipuan paket", "permintaan OTP").
- **US-4** Sebagai pengguna, saya melihat riwayat scan dan membuka detail hasil lama.
- **US-5** Sebagai pengguna, saya mengunduh laporan hasil dalam JSON (PDF bila sempat).
- **US-6** Sebagai dosen, saya menjalankan seluruh sistem dengan satu perintah dan mengikuti README.
- **US-7** Sebagai pengguna, saya mendapat penjelasan bahasa awam dan langkah yang harus dilakukan (LLM aktif).

## 6. Kebutuhan fungsional

| ID | Kebutuhan |
|---|---|
| FR-01 | Sistem menerima URL (maks. 2048 karakter), memvalidasi format, dan menormalisasi. |
| FR-02 | Sistem menghitung fitur lexical URL dan menjalankan rule URL (`URL_*`). |
| FR-03 | Sistem mendeteksi typosquatting terhadap daftar brand (konfigurabel di `data/brands.json`). |
| FR-04 | Sistem mengecek umur domain (WHOIS), validitas TLS, dan keberadaan di blocklist lokal (feed OpenPhish/URLhaus yang diunduh berkala). |
| FR-05 | Sistem menjalankan model ML URL dan mengembalikan probabilitas phishing. |
| FR-06 | Sistem menerima file `.eml` (maks. 2 MB) dan mem-parse header, body (text/html), link, lampiran (nama + ekstensi + hash saja, tidak dibuka). |
| FR-07 | Sistem membaca `Authentication-Results` untuk SPF/DKIM/DMARC dan mendeteksi mismatch From/Reply-To/Return-Path, display-name spoofing, link text ≠ href. |
| FR-08 | Setiap URL yang ditemukan di email/pesan dianalisis oleh URL Analyzer (maks. 10 URL per scan). |
| FR-09 | Sistem menerima teks pesan (maks. 5000 karakter) dan menjalankan rule `MSG_*` serta model ML teks. |
| FR-10 | Risk scoring menggabungkan rule, ML, threat intel menjadi skor 0–100 dan verdict. |
| FR-11 | Jika LLM aktif, sistem menambahkan penjelasan, jenis modus, rekomendasi, dan penyesuaian skor terbatas ±10. |
| FR-12 | Setiap scan tersimpan di PostgreSQL beserta indikatornya. |
| FR-13 | Riwayat dapat difilter (tipe, verdict), dipaginasi, dan dihapus. |
| FR-14 | Hasil dapat diekspor sebagai JSON (PDF = Could). |
| FR-15 | Halaman "Metodologi" menampilkan versi model, metrik, dan keterbatasan. |

## 7. Kebutuhan non-fungsional

| ID | Kebutuhan | Target |
|---|---|---|
| NFR-01 | Performa (tanpa LLM) | URL < 5 s, email < 8 s, pesan < 2 s (jaringan normal) |
| NFR-02 | Ketersediaan LLM | Kegagalan LLM tidak menggagalkan scan |
| NFR-03 | Keamanan input | Validasi ukuran/tipe, anti-SSRF, tidak ada eksekusi konten |
| NFR-04 | Privasi | Masking PII sebelum ke LLM; tidak menyimpan lampiran |
| NFR-05 | Portabilitas | `docker compose up` tanpa langkah manual selain `.env` |
| NFR-06 | Kemudahan dipahami | Kode sederhana, modul kecil, README menjelaskan alur |
| NFR-07 | Observabilitas | Log terstruktur per scan (id, tipe, durasi, verdict) tanpa isi sensitif |
| NFR-08 | Aksesibilitas UI | Responsif, kontras memadai, bahasa Indonesia |

## 8. Risiko & mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Dataset URL tidak seimbang / bias | Model buruk di dunia nyata | Bangun dataset sendiri dari URL mentah; group split per domain; laporkan FP/FN |
| Fitur UCI tidak bisa dihitung dari URL mentah | Model tak bisa dipakai saat inferensi | Gunakan fitur lexical yang dihitung sendiri |
| WHOIS lambat/gagal | Scan lambat | Timeout 4 s, cache, fallback "unknown" (bukan penalti besar) |
| Prompt injection lewat email | Verdict dimanipulasi | Delimiter, skema JSON, bobot LLM terbatas, test khusus |
| API key LLM bocor | Penyalahgunaan | `.env` di-gitignore, `.env.example` saja di repo |
| Kuota/biaya LLM | Demo gagal | Tombol/flag LLM, fallback `none`, cache hasil |
| Data sampel phishing asli berbahaya | Risiko keamanan | Hanya sampel sintetis; domain `.example`; tidak mengunduh payload |
| Waktu terbatas | Fitur tak selesai | MVP ketat, urutan prioritas jelas |

## 9. Traceability ke tugas & rubrik

| Ketentuan tugas | Dipenuhi oleh |
|---|---|
| Berbasis web, ≥ 3 fitur berfungsi | F1, F2, F3 (+F4) |
| Fungsi keamanan jelas (input, proses, output) | `03_ARCHITECTURE.md` alur data; `04_API_SPEC.md` |
| AI opsional (Cloud/Local LLM) | F5, lapisan `llm/` provider |
| ≥ 3 skenario pengujian (input, expected, actual, kesimpulan) | `09_TEST_PLAN.md` (target 8 skenario) |
| README lengkap (10 butir) | `11_REPO_SETUP.md` template README |
| GitHub Private + undang dosen | `11_REPO_SETUP.md` checklist |
| Video YouTube 3–5 menit | `11_REPO_SETUP.md` skrip video |
| Etika & batasan pengujian | `08_SECURITY_ETHICS.md` |

| Rubrik | Bobot | Strategi |
|---|---|---|
| Kreativitas & relevansi cybersecurity | 15% | Modus lokal Indonesia, ML + rule + threat intel, uji prompt injection |
| Fungsionalitas web | 30% | 3 fitur inti stabil + riwayat + ekspor |
| Kualitas solusi/desain/inovasi | 10% | Skor transparan, LLM terbatas sebagai nilai tambah |
| Pengujian & validasi keamanan | 20% | Metrik ML + 8 skenario + uji SSRF/injection |
| README, diagram, screenshot, GitHub Private | 10% | Template README + Mermaid + screenshot asli |
| Video demo | 10% | Skrip di `11_REPO_SETUP.md` |
| Pemahaman & penjelasan | 5% | Kode sederhana, `AGENTS.md` mewajibkan kejelasan |

## 10. Definisi sukses MVP

Dosen dapat menjalankan `docker compose up`, membuka web, memakai tiga fitur dengan hasil benar pada sampel uji, melihat riwayat, membaca README lengkap, dan menonton video demo 3–5 menit.
