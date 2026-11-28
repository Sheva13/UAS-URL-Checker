"""Buat dataset pesan Indonesia sintetis untuk melatih model teks PhishLens.

Jalankan dari folder ``backend``:

    python -m ml.generate_text_id --count 6000

Output default: ``ml/datasets/text_id.jsonl`` dengan format::

    {"text": "...", "label": 0|1, "group": "phish_bank_01"}

Aturan penting:
- Semua tautan memakai domain reserved ``.example``; tidak ada domain nyata.
- Nama, nomor, dan rekening fiktif; tidak ada PII.
- ``group`` adalah ID family template. ``ml.prepare_data`` memakai group ini
  untuk split, sehingga semua varian template yang sama masuk split yang sama.
- Label 1 = phishing/spam, 0 = pesan sah.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from ml.prepare_data import normalize_text

ML_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT = ML_DIR / "datasets" / "text_id.jsonl"

SLOTS: dict[str, tuple[str, ...]] = {
    "sapaan": (
        "Halo",
        "Hai",
        "Selamat pagi",
        "Selamat siang",
        "Selamat malam",
        "Dear",
        "Bapak/Ibu",
        "Kak",
        "Bro",
        "Sis",
    ),
    "nama": (
        "Andi",
        "Budi",
        "Citra",
        "Dewi",
        "Eko",
        "Fajar",
        "Gita",
        "Hendra",
        "Indah",
        "Joko",
        "Kartika",
        "Lukman",
        "Maya",
        "Nanda",
        "Oki",
        "Putri",
        "Raka",
        "Sari",
        "Tono",
        "Umi",
        "Vina",
        "Wahyu",
        "Yuni",
        "Zaki",
    ),
    "bank": (
        "BCA",
        "Mandiri",
        "BRI",
        "BNI",
        "CIMB Niaga",
        "Permata",
        "Danamon",
        "BTN",
        "OCBC",
        "Panin",
    ),
    "ewallet": ("OVO", "DANA", "GoPay", "ShopeePay", "LinkAja", "Jenius"),
    "kurir": ("JNE", "J&T", "SiCepat", "Pos Indonesia", "AnterAja", "Ninja Xpress"),
    "nominal": (
        "Rp150.000",
        "Rp250.000",
        "Rp500.000",
        "Rp750.000",
        "Rp1.200.000",
        "Rp2.500.000",
        "Rp5.000.000",
        "Rp10.000.000",
    ),
    "tanggal": (
        "hari ini",
        "besok",
        "Senin",
        "Selasa",
        "Rabu",
        "Kamis",
        "Jumat",
        "Sabtu",
        "Minggu",
        "tanggal 25",
        "tanggal 30",
    ),
    "jam": ("08.00", "10.30", "13.00", "15.45", "19.00", "20.30"),
    "durasi": ("2", "6", "12", "24", "48"),
    "kota": (
        "Jakarta",
        "Bandung",
        "Surabaya",
        "Medan",
        "Semarang",
        "Makassar",
        "Yogyakarta",
        "Denpasar",
        "Palembang",
        "Balikpapan",
    ),
    "produk": (
        "dokumen",
        "elektronik",
        "pakaian",
        "makanan",
        "kosmetik",
        "buku",
        "obat",
        "peralatan",
    ),
    "no_resi": ("JP1234567890", "JT9876543210", "SC1122334455", "POS5566778899", "AJ0099887766"),
    "kode": ("4821", "7319", "2058", "9642", "1188", "6730"),
    "layanan": (
        "streaming film",
        "musik",
        "penyimpanan awan",
        "internet rumah",
        "berita digital",
        "kecantikan",
    ),
    "posisi": (
        "admin",
        "kasir",
        "staff gudang",
        "customer service",
        "driver",
        "analis data",
        "desainer",
        "programmer",
    ),
    "kegiatan": (
        "kuliah",
        "ujian",
        "seminar",
        "praktikum",
        "wisuda",
        "orientasi",
        "kerja bakti",
        "pelatihan",
    ),
    "program": (
        "pendidikan",
        "kesehatan",
        "bencana alam",
        "anak yatim",
        "lingkungan",
        "panti asuhan",
    ),
    "asuransi": ("kesehatan", "kendaraan", "jiwa", "perjalanan", "rumah"),
    "instrumen": ("emas", "saham", "reksa dana", "properti", "valas", "obligasi"),
    "kripto": ("BTC", "ETH", "USDT", "BNB", "SOL"),
    "tautan_phish": (
        "https://bca-verifikasi.example/akun",
        "https://mandiri-secure.example/login",
        "https://bri-update.example/otp",
        "https://paket-jne.example/bayar",
        "https://jnt-resi.example/cek",
        "https://hadiah.example/klaim",
        "https://undian.example/menang",
        "https://ewallet-aman.example/verifikasi",
        "https://akun.example/reset",
        "https://promo.example/cashback",
        "https://apk.example/instal",
        "https://tagihan.example/bayar",
        "https://investasi.example/daftar",
        "https://kurir.example/alamat",
        "https://sekolah.example/tagihan",
    ),
    "tautan_legit": (
        "https://bca.example/informasi",
        "https://mandiri.example/transaksi",
        "https://bri.example/notifikasi",
        "https://jne.example/lacak",
        "https://jnt.example/resi",
        "https://shopee.example/pesanan",
        "https://tokopedia.example/order",
        "https://sekolah.example/pengumuman",
        "https://kantor.example/jadwal",
        "https://bank.example/mutasi",
        "https://ewallet.example/topup",
        "https://travel.example/tiket",
        "https://hotel.example/booking",
        "https://kampus.example/nilai",
        "https://komunitas.example/acara",
    ),
}


@dataclass(frozen=True)
class TemplateGroup:
    """Satu family template; semua variannya berbagi ``group``."""

    group: str
    label: int
    variants: tuple[str, ...]


PHISHING_GROUPS: tuple[TemplateGroup, ...] = (
    TemplateGroup(
        "phish_bank_blokir",
        1,
        (
            "{sapaan} {nama}, akun {bank} Anda diblokir sementara karena aktivitas mencurigakan. "
            "Verifikasi sekarang di {tautan_phish} sebelum {tanggal}.",
            "Pemberitahuan {bank}: akun {nama} akan dinonaktifkan. "
            "Konfirmasi data di {tautan_phish} agar layanan kembali normal.",
        ),
    ),
    TemplateGroup(
        "phish_otp",
        1,
        (
            "{sapaan}, kode OTP {kode} Anda akan kedaluwarsa. "
            "Kirim kode ini ke admin {bank} untuk membatalkan transaksi {nominal}.",
            "Ada percobaan transfer {nominal} dari akun {bank} Anda. "
            "Balas pesan ini dengan OTP {kode} untuk menghentikannya.",
        ),
    ),
    TemplateGroup(
        "phish_hadiah",
        1,
        (
            "Selamat {nama}! Anda memenangkan {nominal} dari undian {bank}. "
            "Klaim hadiah di {tautan_phish} sebelum {tanggal}.",
            "{sapaan}, nomor Anda terpilih sebagai pemenang voucher {nominal}. "
            "Isi data penerima di {tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_paket",
        1,
        (
            "{sapaan}, paket {kurir} dengan resi {no_resi} tertahan di {kota}. "
            "Bayar biaya {nominal} di {tautan_phish} agar dikirim.",
            "Paket {produk} Anda ditahan karena alamat tidak lengkap. "
            "Konfirmasi di {tautan_phish} dalam {durasi} jam.",
        ),
    ),
    TemplateGroup(
        "phish_apk",
        1,
        (
            "{sapaan}, ini undangan pernikahan digital. "
            "Unduh APK di {tautan_phish} untuk melihat detail acara.",
            "Halo {nama}, file foto undangan Anda tersedia. "
            "Instal aplikasi di {tautan_phish} agar bisa dibuka.",
        ),
    ),
    TemplateGroup(
        "phish_pajak",
        1,
        (
            "Tagihan pajak {nama} sebesar {nominal} belum dibayar. "
            "Bayar melalui {tautan_phish} sebelum {tanggal} agar tidak didenda.",
            "Pemberitahuan denda pajak: segera lunasi {nominal} di {tautan_phish} "
            "untuk menghindari penyitaan.",
        ),
    ),
    TemplateGroup(
        "phish_investasi",
        1,
        (
            "{sapaan} {nama}, investasi {instrumen} dengan profit {nominal} per hari sudah "
            "dibuka. Daftar di {tautan_phish}.",
            "Pinjaman {nominal} tanpa jaminan sudah disetujui. "
            "Cairkan dana di {tautan_phish} sebelum {tanggal}.",
        ),
    ),
    TemplateGroup(
        "phish_reset",
        1,
        (
            "Permintaan reset password akun {bank} Anda diterima. "
            "Jika bukan Anda, batalkan di {tautan_phish}.",
            "Password akun {ewallet} Anda akan kedaluwarsa. Atur ulang sekarang di {tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_transfer",
        1,
        (
            "{sapaan}, ini {nama}. Aku sedang di {kota} dan butuh transfer {nominal}. "
            "Detail rekening ada di {tautan_phish}.",
            "Mohon bantu transfer {nominal} dulu, nanti kukembalikan {tanggal}. "
            "Hubungi {tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_cs",
        1,
        (
            "{sapaan}, saya customer service {bank}. Ada transaksi {nominal} yang perlu "
            "dikonfirmasi. "
            "Chat di {tautan_phish}.",
            "Layanan {ewallet} akan diperbarui. Hubungi CS di {tautan_phish} "
            "dan siapkan kode OTP {kode}.",
        ),
    ),
    TemplateGroup(
        "phish_bansos",
        1,
        (
            "Bantuan sosial {nominal} untuk {nama} sudah siap. "
            "Ambil di {tautan_phish} dengan KTP dan kode {kode}.",
            "Penerima bantuan {kota} diwajibkan mendaftar ulang di {tautan_phish} sebelum "
            "{tanggal}.",
        ),
    ),
    TemplateGroup(
        "phish_sekolah",
        1,
        (
            "{sapaan}, tagihan sekolah {nama} sebesar {nominal} belum masuk. "
            "Bayar di {tautan_phish} agar tidak dikeluarkan.",
            "Pembayaran study tour {nama} harus dilunasi {tanggal}. Konfirmasi di {tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_keluarga",
        1,
        (
            "{sapaan}, ini {nama}. HP-ku rusak, ini nomor baru. "
            "Kirim {nominal} ke {tautan_phish} untuk biaya rumah sakit.",
            "Aku kecelakaan di {kota} dan butuh {nominal} sekarang. "
            "Transfer ke rekening di {tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_alamat",
        1,
        (
            "{kurir} butuh konfirmasi alamat untuk paket {no_resi}. "
            "Lengkapi di {tautan_phish} sebelum paket dikembalikan.",
            "Alamat pengiriman {nama} tidak valid. Perbarui di {tautan_phish} dalam {durasi} jam.",
        ),
    ),
    TemplateGroup(
        "phish_refund",
        1,
        (
            "Refund {nominal} untuk pesanan {produk} Anda gagal diproses. Ambil di {tautan_phish}.",
            "Dana pengembalian {nominal} menunggu konfirmasi. Isi rekening di {tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_langganan",
        1,
        (
            "Langganan {layanan} Anda akan diperpanjang {nominal} pada {tanggal}. "
            "Batalkan di {tautan_phish} jika tidak ingin.",
            "Pembayaran langganan {layanan} gagal. Perbarui kartu di {tautan_phish} agar akun "
            "tidak diblokir.",
        ),
    ),
    TemplateGroup(
        "phish_hapus_akun",
        1,
        (
            "Akun {nama} di {ewallet} akan dihapus dalam {durasi} jam karena tidak aktif. "
            "Pulihkan di {tautan_phish}.",
            "Permintaan penghapusan akun {bank} diterima. Batalkan di {tautan_phish} sebelum "
            "{tanggal}.",
        ),
    ),
    TemplateGroup(
        "phish_keamanan",
        1,
        (
            "Peringatan keamanan: login baru ke akun {bank} dari {kota}. "
            "Jika bukan Anda, amankan di {tautan_phish}.",
            "Ada {kode} percobaan login gagal. Verifikasi identitas di {tautan_phish} sekarang.",
        ),
    ),
    TemplateGroup(
        "phish_cashback",
        1,
        (
            "{sapaan}, cashback {nominal} menunggu pencairan. Ambil di {tautan_phish} sebelum "
            "{tanggal}.",
            "Promo {ewallet}: dapatkan saldo {nominal} dengan mengisi kode {kode} di "
            "{tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_survei",
        1,
        (
            "Anda terpilih untuk survei {bank}. Selesaikan di {tautan_phish} dan dapatkan "
            "{nominal}.",
            "Survei singkat layanan {layanan} berhadiah {nominal}. Isi di {tautan_phish}, "
            "hanya {jam} menit.",
        ),
    ),
    TemplateGroup(
        "phish_kripto",
        1,
        (
            "{sapaan}, saldo kripto Anda {nominal} akan dibekukan. Verifikasi wallet di "
            "{tautan_phish}.",
            "Airdrop token {kripto} senilai {nominal} tersedia. Klaim di {tautan_phish} sebelum "
            "{tanggal}.",
        ),
    ),
    TemplateGroup(
        "phish_sewa",
        1,
        (
            "Kamar di {kota} seharga {nominal} per bulan masih tersedia. "
            "Transfer DP ke {tautan_phish} untuk booking.",
            "Apartemen di {kota} disewakan murah {nominal} per bulan. "
            "Konfirmasi di {tautan_phish} dan bayar DP.",
        ),
    ),
    TemplateGroup(
        "phish_hotel",
        1,
        (
            "Booking hotel {nama} di {kota} belum lunas. "
            "Bayar {nominal} di {tautan_phish} agar tidak dibatalkan.",
            "Reservasi {tanggal} membutuhkan verifikasi kartu. Lanjutkan di {tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_tiket",
        1,
        (
            "Tiket pesawat {nama} ke {kota} pada {tanggal} akan hangus. "
            "Bayar ulang {nominal} di {tautan_phish}.",
            "Jadwal penerbangan berubah. Konfirmasi kursi di {tautan_phish} sebelum {jam}.",
        ),
    ),
    TemplateGroup(
        "phish_medis",
        1,
        (
            "Hasil pemeriksaan {nama} memerlukan tindakan segera. Lihat detail di {tautan_phish}.",
            "Tagihan rumah sakit {nominal} belum dibayar. Settle di {tautan_phish} sebelum "
            "{tanggal}.",
        ),
    ),
    TemplateGroup(
        "phish_invoice",
        1,
        (
            "Invoice {no_resi} sebesar {nominal} jatuh tempo {tanggal}. Bayar di {tautan_phish}.",
            "Faktur {produk} untuk {nama} belum dibayar. Unduh dan bayar di {tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_payroll",
        1,
        (
            "{sapaan}, gaji {nama} sebesar {nominal} gagal ditransfer. "
            "Perbarui rekening di {tautan_phish}.",
            "Slip gaji {tanggal} sudah terbit. Konfirmasi data bank di {tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_ecommerce",
        1,
        (
            "Pesanan {produk} senilai {nominal} ditahan. Selesaikan pembayaran di {tautan_phish}.",
            "Pembayaran pesanan {no_resi} gagal. Ulangi di {tautan_phish} sebelum {jam}.",
        ),
    ),
    TemplateGroup(
        "phish_mutasi",
        1,
        (
            "Mutasi tidak dikenal {nominal} pada akun {bank}. Cek detail di {tautan_phish}.",
            "Ada transfer keluar {nominal} dari rekening {nama}. Batalkan di {tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_wa",
        1,
        (
            "Verifikasi WhatsApp {nama}: masukkan kode {kode} di {tautan_phish} agar akun tidak "
            "diblokir.",
            "Akun WhatsApp Anda akan dihapus. Konfirmasi di {tautan_phish} dengan kode {kode}.",
        ),
    ),
    TemplateGroup(
        "phish_telegram",
        1,
        (
            "{sapaan}, akun Telegram {nama} menerima login dari {kota}. Amankan di {tautan_phish}.",
            "Grup Telegram {kegiatan} meminta verifikasi. Klik {tautan_phish} dan masukkan "
            "kode {kode}.",
        ),
    ),
    TemplateGroup(
        "phish_otp_suara",
        1,
        (
            "Petugas {bank} akan menelepon {nama} untuk verifikasi. "
            "Siapkan OTP {kode} dan buka {tautan_phish}.",
            "Verifikasi suara diperlukan untuk transaksi {nominal}. Ikuti petunjuk di "
            "{tautan_phish}.",
        ),
    ),
    TemplateGroup(
        "phish_lowongan",
        1,
        (
            "{sapaan}, lowongan {posisi} di {kota} gaji {nominal} langsung diterima. "
            "Kirim biaya administrasi ke {tautan_phish}.",
            "Lamaran {nama} untuk posisi {posisi} disetujui. "
            "Aktifkan akun kerja di {tautan_phish} dengan membayar {nominal}.",
        ),
    ),
    TemplateGroup(
        "phish_asuransi",
        1,
        (
            "Klaim asuransi {asuransi} {nama} sebesar {nominal} sudah disetujui. "
            "Cairkan di {tautan_phish} sebelum {tanggal}.",
            "Premi asuransi {asuransi} gagal dibayar. "
            "Perbarui data di {tautan_phish} agar polis tidak hangus.",
        ),
    ),
    TemplateGroup(
        "phish_donasi",
        1,
        (
            "{sapaan}, donasi untuk {program} di {kota} masih kurang {nominal}. "
            "Salurkan sekarang ke {tautan_phish}.",
            "Bantuan {program} untuk {nama} membutuhkan biaya administrasi {nominal}. "
            "Bayar di {tautan_phish} agar bantuan dicairkan.",
        ),
    ),
    TemplateGroup(
        "phish_rumah",
        1,
        (
            "Rumah di {kota} dijual murah {nominal}. "
            "Kirim tanda jadi ke {tautan_phish} sebelum {tanggal}.",
            "{sapaan}, unit rumah {nama} di {kota} akan dilelang. "
            "Amankan dengan DP {nominal} di {tautan_phish}.",
        ),
    ),
)


LEGIT_GROUPS: tuple[TemplateGroup, ...] = (
    TemplateGroup(
        "legit_bank_transaksi",
        0,
        (
            "{sapaan} {nama}, transaksi {nominal} di {bank} berhasil pada {tanggal} pukul {jam}. "
            "Cek mutasi di {tautan_legit}.",
            "Notifikasi {bank}: transfer {nominal} ke rekening tujuan berhasil. Detail di "
            "{tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_otp",
        0,
        (
            "Kode OTP {bank} Anda adalah {kode}. "
            "Jangan berikan kode ini kepada siapa pun, termasuk petugas {bank}.",
            "OTP {ewallet}: {kode}. Kode berlaku {durasi} menit. Abaikan pesan ini jika bukan "
            "Anda.",
        ),
    ),
    TemplateGroup(
        "legit_paket",
        0,
        (
            "{sapaan}, paket {kurir} dengan resi {no_resi} sedang dikirim ke {kota}. "
            "Lacak di {tautan_legit}.",
            "Paket {produk} Anda sudah sampai di gudang {kota}. Jadwal antar {tanggal} pukul "
            "{jam}.",
        ),
    ),
    TemplateGroup(
        "legit_meeting",
        0,
        (
            "{sapaan}, rapat tim {produk} dijadwalkan {tanggal} pukul {jam} di {kota}. "
            "Agenda ada di {tautan_legit}.",
            "Reminder: meeting dengan klien {tanggal} pukul {jam}. Konfirmasi kehadiran ke {nama}.",
        ),
    ),
    TemplateGroup(
        "legit_keluarga",
        0,
        (
            "{sapaan}, ini {nama}. Nanti malam aku mampir ke rumah sekitar pukul {jam}. "
            "Titip beli {produk} ya.",
            "Ma, aku pulang {tanggal}. Jangan masak dulu, kita makan di {kota} bareng.",
        ),
    ),
    TemplateGroup(
        "legit_sekolah",
        0,
        (
            "Pengumuman sekolah: kegiatan {kegiatan} untuk {nama} dilaksanakan {tanggal} "
            "pukul {jam}. Info di {tautan_legit}.",
            "{sapaan}, nilai {nama} sudah diunggah. Silakan cek di {tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_promo",
        0,
        (
            "Newsletter {bank}: promo {produk} diskon hingga {nominal} berlaku sampai {tanggal}. "
            "Detail di {tautan_legit}.",
            "{sapaan}, ada promo {layanan} di {ewallet}. Cek syaratnya di {tautan_legit}, "
            "tidak perlu transfer ke siapa pun.",
        ),
    ),
    TemplateGroup(
        "legit_order",
        0,
        (
            "Pesanan {produk} senilai {nominal} sudah dikonfirmasi. Estimasi tiba {tanggal}. "
            "Lacak di {tautan_legit}.",
            "Terima kasih, pembayaran pesanan {no_resi} berhasil. Detail di {tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_receipt",
        0,
        (
            "Bukti pembayaran {produk} sebesar {nominal} tersedia di akun Anda. Unduh di "
            "{tautan_legit}.",
            "Pembayaran {nominal} untuk {produk} sudah kami terima pada {tanggal} pukul {jam}.",
        ),
    ),
    TemplateGroup(
        "legit_cs",
        0,
        (
            "{sapaan}, tiket bantuan {nama} sudah kami tanggapi. Balasan ada di {tautan_legit}. "
            "Tidak perlu mengirim OTP.",
            "Tim {bank} menghubungi terkait pertanyaan {nama}. "
            "Kami tidak pernah meminta PIN atau OTP.",
        ),
    ),
    TemplateGroup(
        "legit_password",
        0,
        (
            "Password akun {ewallet} Anda berhasil diubah pada {tanggal} pukul {jam}. "
            "Jika bukan Anda, hubungi CS resmi.",
            "Kami mencatat perubahan password akun {bank} pada {tanggal} pukul {jam}. "
            "Tidak ada tindakan lain yang diperlukan.",
        ),
    ),
    TemplateGroup(
        "legit_security",
        0,
        (
            "Login baru ke akun {bank} dari perangkat Anda di {kota} pada {tanggal}. "
            "Jika ini Anda, abaikan pesan ini.",
            "Peringatan keamanan: kami memblokir percobaan login mencurigakan dari {kota} "
            "pada {tanggal}. Tidak ada data yang perlu Anda kirim.",
        ),
    ),
    TemplateGroup(
        "legit_appointment",
        0,
        (
            "Reminder appointment {nama} di {kota} pada {tanggal} pukul {jam}. "
            "Datang 10 menit lebih awal.",
            "Jadwal konsultasi Anda {tanggal} pukul {jam} sudah dikonfirmasi. "
            "Hubungi {tautan_legit} untuk ubah jadwal.",
        ),
    ),
    TemplateGroup(
        "legit_statement",
        0,
        (
            "E-statement {bank} periode {tanggal} sudah tersedia di {tautan_legit}. "
            "Silakan unduh untuk arsip.",
            "Ringkasan mutasi rekening {nama} bulan ini bisa dilihat di {tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_salary",
        0,
        (
            "Gaji {nama} untuk periode {tanggal} sudah ditransfer ke rekening terdaftar. "
            "Slip ada di {tautan_legit}.",
            "Payroll: pembayaran {nominal} berhasil dikirim pada {tanggal} pukul {jam}.",
        ),
    ),
    TemplateGroup(
        "legit_topup",
        0,
        (
            "Top up {ewallet} sebesar {nominal} berhasil. Saldo terbaru bisa dicek di "
            "{tautan_legit}.",
            "Pembayaran {produk} via {ewallet} berhasil. Terima kasih, struk ada di "
            "{tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_refund",
        0,
        (
            "Refund {nominal} untuk pesanan {produk} sudah diproses ke rekening Anda. "
            "Cek di {tautan_legit}.",
            "Pengembalian dana {nominal} untuk {nama} berhasil. Tidak ada data tambahan yang "
            "perlu Anda kirim.",
        ),
    ),
    TemplateGroup(
        "legit_subscription",
        0,
        (
            "Langganan {layanan} Anda aktif sampai {tanggal}. Perpanjangan otomatis sebesar "
            "{nominal}.",
            "Pembayaran langganan {layanan} berhasil. Kelola di {tautan_legit} jika ingin "
            "berhenti.",
        ),
    ),
    TemplateGroup(
        "legit_hotel",
        0,
        (
            "Booking hotel {nama} di {kota} untuk {tanggal} sudah dikonfirmasi. Detail di "
            "{tautan_legit}.",
            "Reservasi kamar {nama} pukul {jam} siap. Tunjukkan email ini saat check-in.",
        ),
    ),
    TemplateGroup(
        "legit_tiket",
        0,
        (
            "Tiket {nama} ke {kota} pada {tanggal} pukul {jam} sudah terbit. Unduh di "
            "{tautan_legit}.",
            "Check-in penerbangan dibuka {jam} sebelum keberangkatan. Detail di {tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_interview",
        0,
        (
            "{sapaan} {nama}, kami mengundang Anda interview untuk posisi {posisi} pada "
            "{tanggal} pukul {jam}. Detail di {tautan_legit}.",
            "Terima kasih melamar posisi {posisi}. Jadwal wawancara {tanggal} pukul {jam} di "
            "{kota}.",
        ),
    ),
    TemplateGroup(
        "legit_bansos",
        0,
        (
            "Pemberitahuan resmi: bantuan {program} untuk {nama} dapat dicek di "
            "{tautan_legit}. Petugas tidak meminta OTP.",
            "Penerima bantuan di {kota} dapat melihat status di {tautan_legit}. "
            "Tidak ada biaya administrasi.",
        ),
    ),
    TemplateGroup(
        "legit_pajak",
        0,
        (
            "Pengingat pajak {nama}: batas lapor {tanggal}. Informasi resmi ada di {tautan_legit}.",
            "Pembayaran pajak {nominal} sudah tercatat. Bukti resmi bisa diunduh di "
            "{tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_kampus",
        0,
        (
            "Pengumuman kampus: jadwal {kegiatan} untuk {nama} pada {tanggal} pukul {jam}. "
            "Cek {tautan_legit}.",
            "Nilai mata kuliah {nama} semester ini sudah keluar. Silakan lihat di {tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_komunitas",
        0,
        (
            "{sapaan}, acara komunitas {kegiatan} di {kota} digelar {tanggal} pukul {jam}. "
            "Daftar di {tautan_legit}.",
            "Rapat warga {tanggal} pukul {jam} di balai {kota}. Membahas program {program}.",
        ),
    ),
    TemplateGroup(
        "legit_ulang_tahun",
        0,
        (
            "{sapaan} {nama}, selamat ulang tahun! Semoga sehat terus. "
            "Kita makan bareng {tanggal} di {kota}.",
            "Happy birthday {nama}! Acara kecil-kecilan di rumah {tanggal} pukul {jam}, datang ya.",
        ),
    ),
    TemplateGroup(
        "legit_deadline",
        0,
        (
            "Reminder: deadline {kegiatan} untuk {nama} jatuh pada {tanggal} pukul {jam}. "
            "Update di {tautan_legit}.",
            "{sapaan}, dokumen {produk} perlu dikirim sebelum {tanggal}. "
            "Kalau ada kendala, kabari {nama}.",
        ),
    ),
    TemplateGroup(
        "legit_invoice",
        0,
        (
            "Invoice {no_resi} sebesar {nominal} sudah kami kirim ke email {nama}. "
            "Pembayaran via kanal resmi di {tautan_legit}.",
            "Faktur {produk} periode {tanggal} tersedia di {tautan_legit}. "
            "Hubungi {nama} untuk pertanyaan.",
        ),
    ),
    TemplateGroup(
        "legit_alamat",
        0,
        (
            "{kurir} mengonfirmasi alamat pengiriman {nama} di {kota}. "
            "Jika sudah benar, tidak perlu tindakan.",
            "Pesanan {produk} akan dikirim ke alamat terdaftar di {kota}. "
            "Ubah alamat di {tautan_legit} bila perlu.",
        ),
    ),
    TemplateGroup(
        "legit_survei",
        0,
        (
            "Kami mengundang {nama} mengisi survei kepuasan layanan {layanan}. "
            "Tautan resmi: {tautan_legit}. Tanpa imbalan uang.",
            "Survei singkat untuk pengguna {ewallet} di {kota} pada {tanggal}. "
            "Partisipasi sukarela, tidak meminta data sensitif.",
        ),
    ),
    TemplateGroup(
        "legit_acara",
        0,
        (
            "Undangan acara {kegiatan} di {kota} pada {tanggal} pukul {jam}. "
            "RSVP ke {nama} atau {tautan_legit}.",
            "{sapaan}, seminar {program} akan diadakan {tanggal}. Registrasi di {tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_donasi",
        0,
        (
            "Terima kasih, donasi {nominal} dari {nama} sudah kami terima. Laporan ada di "
            "{tautan_legit}.",
            "Kwitansi donasi {program} sebesar {nominal} sudah tersedia di {tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_asuransi",
        0,
        (
            "Pengingat premi asuransi {asuransi} sebesar {nominal} jatuh tempo {tanggal}. "
            "Bayar di kanal resmi {tautan_legit}.",
            "Polis asuransi {nama} aktif sampai {tanggal}. Detail di {tautan_legit}.",
        ),
    ),
    TemplateGroup(
        "legit_medis",
        0,
        (
            "Jadwal kontrol {nama} di {kota} pada {tanggal} pukul {jam} sudah dikonfirmasi.",
            "Hasil laboratorium {nama} sudah tersedia. Ambil di {tautan_legit} atau datang ke "
            "{kota}.",
        ),
    ),
    TemplateGroup(
        "legit_perpustakaan",
        0,
        (
            "Reminder: buku {produk} yang dipinjam {nama} jatuh tempo {tanggal}. "
            "Perpanjang di {tautan_legit}.",
            "Buku pesanan {nama} sudah tersedia di perpustakaan {kota}. Ambil sebelum {tanggal}.",
        ),
    ),
    TemplateGroup(
        "legit_internet",
        0,
        (
            "Pemeliharaan jaringan di {kota} pada {tanggal} pukul {jam}. "
            "Layanan kembali normal setelah selesai.",
            "Tagihan internet {nominal} sudah dibayar. Terima kasih, cek riwayat di "
            "{tautan_legit}.",
        ),
    ),
)


def _clean(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text).strip()
    return re.sub(r"\n{3,}", "\n\n", text)


def _pick_slots(rng: random.Random) -> dict[str, str]:
    return {name: rng.choice(values) for name, values in SLOTS.items()}


def generate_records(count: int, seed: int = 42) -> list[dict]:
    """Hasilkan ``count`` pesan seimbang (dibulatkan ke bawah ke angka genap)."""
    count = max(2, count - count % 2)
    per_class = count // 2
    rng = random.Random(seed)
    records: list[dict] = []
    seen: set[str] = set()

    for groups, label in ((PHISHING_GROUPS, 1), (LEGIT_GROUPS, 0)):
        base, extra = divmod(per_class, len(groups))
        for index, group in enumerate(groups):
            quota = base + (1 if index < extra else 0)
            made = 0
            attempts = 0
            max_attempts = max(quota * 500, 1000)
            while made < quota:
                if attempts >= max_attempts:
                    raise RuntimeError(
                        f"Template {group.group} tidak menghasilkan cukup variasi unik "
                        f"({made}/{quota}). Tambah slot atau varian."
                    )
                variant = group.variants[made % len(group.variants)]
                text = _clean(variant.format(**_pick_slots(rng)))
                attempts += 1
                if "{" in text or "}" in text:
                    raise RuntimeError(f"Placeholder tidak terisi pada {group.group}: {text!r}")
                key = normalize_text(text)
                if not key or key in seen:
                    continue
                seen.add(key)
                records.append({"text": text, "label": label, "group": group.group})
                made += 1

    rng.shuffle(records)
    return records


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Buat dataset pesan Indonesia sintetis.")
    parser.add_argument("--count", type=int, default=6000, help="Jumlah pesan (default 6000).")
    parser.add_argument("--seed", type=int, default=42, help="Seed deterministik.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Path JSONL output.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.count < 2:
        raise SystemExit("--count minimal 2")
    records = generate_records(args.count, args.seed)
    write_jsonl(args.output, records)

    labels = Counter(record["label"] for record in records)
    groups = {record["group"] for record in records}
    print(f"[generate] {len(records)} pesan -> {args.output}")
    print(f"[generate]   label: {dict(sorted(labels.items()))}")
    print(f"[generate]   group unik: {len(groups)}")
    print(f"[generate]   contoh: {records[0]['text'][:100]}...")


if __name__ == "__main__":
    main()
