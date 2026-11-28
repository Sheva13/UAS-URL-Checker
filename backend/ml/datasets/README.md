# Dataset ML PhishLens

Folder ini berisi data mentah, data olahan, dan dataset teks Indonesia sintetis
untuk melatih model ML. **Data mentah dan hasil olahan tidak di-commit** karena
ukurannya besar dan berisi teks dari sumber pihak ketiga. Yang di-commit hanya
`text_id.jsonl` (sintetis, tanpa PII) dan README ini.

## Struktur

```
ml/datasets/
├── README.md            # file ini (di-commit)
├── text_id.jsonl        # 6.000 pesan Indonesia sintetis (di-commit, ~924 KB)
├── raw/                 # data mentah (gitignored)
│   ├── phishing_email/  # CSV Kaggle: CEAS_08, Nazario, Nigerian_Fraud, SpamAssasin
│   ├── sms/             # SMSSpamCollection (UCI SMS Spam Collection)
│   └── url/             # phishing-links-ACTIVE.txt, openphish-feed.txt, tranco-top-1m.csv
└── processed/           # JSONL siap latih + statistik (gitignored)
```

## Sumber data

| Dataset | Dipakai untuk | Sumber |
|---|---|---|
| CEAS_08, Nazario, Nigerian_Fraud, SpamAssasin | Teks email bahasa Inggris (body mentah) | Kaggle **Phishing Email Dataset** (`subhajournal/phishingemails`) |
| SMS Spam Collection | Teks SMS bahasa Inggris | [UCI ML Repository — SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection) |
| `text_id.jsonl` | Teks pesan Indonesia (phishing vs sah) | Dibuat oleh `ml/generate_text_id.py` di proyek ini |
| Phishing.Database ACTIVE | URL phishing | [Phishing.Database](https://github.com/Phishing-Database/Phishing.Database) |
| OpenPhish feed | Evaluasi eksternal URL phishing | [OpenPhish](https://openphish.com/) |
| Tranco top-1M | URL benign | [Tranco](https://tranco-list.eu/) |

Lisensi mengikuti sumber masing-masing. Sebelum mendistribusikan ulang data
mentah, cek syarat di halaman sumber. Dataset sintetis `text_id.jsonl` dibuat
untuk proyek ini dan tidak memuat data pribadi.

## Aturan dataset Indonesia (`text_id.jsonl`)

- Format JSONL: `{"text": "...", "label": 0|1, "group": "phish_bank_blokir"}`.
- `label` 1 = phishing/spam, 0 = pesan sah.
- Semua tautan memakai domain reserved `.example`; tidak ada domain nyata.
- Nama, nomor rekening, dan nomor transaksi fiktif.
- `group` adalah ID family template. `ml.prepare_data` memakai `group` untuk
  split, sehingga semua varian template yang sama masuk split yang sama.
  Tanpa ini, metrik test hanya mengukur hafalan template.
- Generator deterministik: `--seed 42` menghasilkan file yang sama.

## Cara membuat ulang

Dari folder `backend`:

```bash
# 1) Dataset teks Indonesia (tidak butuh internet)
python -m ml.generate_text_id --count 6000

# 2) Siapkan data teks (butuh data mentah email/SMS di raw/)
python -m ml.prepare_data --dataset text

# 3) Latih model teks
python -m ml.train --model text
```

Dataset URL (butuh internet, hanya mengunduh daftar URL, tidak membuka isinya):

```bash
python -m ml.prepare_data --dataset url --download
python -m ml.train --model url
```

Data mentah email/SMS diletakkan manual:

```
ml/datasets/raw/phishing_email/CEAS_08.csv
ml/datasets/raw/phishing_email/Nazario.csv
ml/datasets/raw/phishing_email/Nigerian_Fraud.csv
ml/datasets/raw/phishing_email/SpamAssasin.csv
ml/datasets/raw/sms/SMSSpamCollection
```

## Output training

- Model: `ml/artifacts/url_model.pkl`, `ml/artifacts/text_model.pkl`
- Metrik: `ml/artifacts/metrics.json` (termasuk metrik per sumber dan evaluasi
  eksternal OpenPhish)
- Checksum: `ml/artifacts/checksums.txt`; runtime hanya memuat model bila
  SHA-256 cocok.
- Contoh error: `ml/artifacts/errors_text.json`, `errors_url.json` (tidak
  di-commit karena memuat teks/URL nyata).

Batas ukuran artefak adalah 25 MB per file `.pkl`; training akan gagal keras
bila melewati batas itu.

## Catatan split

- Teks: 80/10/10 berdasarkan hash. Record dengan `group` memakai hash group.
- URL: group split per `registered_domain` agar domain yang sama tidak muncul
  di train dan test sekaligus.
- Threshold dipilih dari validation; test tidak dipakai untuk menyetel
  threshold.
