"""Rekomendasi default (dihasilkan rule, SELALU ada di respons).

Teks bergantung verdict dan tipe scan. LLM (opsional) boleh menambah
`llm.recommendations`, tetapi daftar default ini tidak pernah kosong.
"""

_BASE = {
    "phishing": [
        "Jangan membuka tautan atau lampiran ini.",
        "Jangan memasukkan data login, PIN, atau kode OTP.",
        "Laporkan ke pihak resmi terkait melalui kanal yang terverifikasi.",
    ],
    "suspicious": [
        "Berhati-hatilah; verifikasi pengirim lewat kanal resmi terpisah.",
        "Jangan terburu-buru mengklik tautan atau mengunduh lampiran.",
    ],
    "safe": [
        "Tidak ada indikasi phishing yang kuat, tetapi tetap waspada.",
        "Pastikan alamat situs benar sebelum memasukkan data sensitif.",
    ],
}


def default_recommendations(verdict: str, scan_type: str) -> list[str]:
    """Kembalikan daftar rekomendasi default untuk verdict & tipe tertentu."""
    recs = list(_BASE.get(verdict, _BASE["suspicious"]))
    if scan_type == "email":
        recs.append("Periksa header pengirim dan jangan buka lampiran mencurigakan.")
    elif scan_type == "message":
        recs.append("Jangan membalas pesan atau mengirim uang/OTP kepada pengirim.")
    return recs
