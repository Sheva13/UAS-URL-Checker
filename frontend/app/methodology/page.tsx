import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Metodologi — PhishLens",
  description: "Cara kerja, komponen penilaian, keterbatasan, dan etika PhishLens.",
};

const verdictRows = [
  { range: "0–29", verdict: "Aman", note: "Tidak ada indikator kuat yang terpicu." },
  { range: "30–69", verdict: "Mencurigakan", note: "Ada indikator yang perlu diperiksa." },
  { range: "70–100", verdict: "Phishing", note: "Indikator kuat atau override keamanan." },
];

const ruleGroups = [
  {
    name: "URL",
    prefix: "URL_*",
    examples: [
      { id: "URL_TYPOSQUAT", weight: 30, note: "Domain meniru brand terkenal" },
      { id: "URL_IP_HOST", weight: 25, note: "Host berupa alamat IP" },
      { id: "URL_DOMAIN_AGE_NEW", weight: 25, note: "Umur domain kurang dari 30 hari" },
      { id: "URL_SUSPICIOUS_TLD", weight: 12, note: "TLD yang sering disalahgunakan" },
      { id: "URL_NO_HTTPS", weight: 8, note: "Tidak memakai HTTPS" },
    ],
  },
  {
    name: "Email",
    prefix: "EML_*",
    examples: [
      { id: "EML_DISPLAY_NAME_SPOOF", weight: 25, note: "Nama tampilan meniru brand" },
      { id: "EML_LINK_MISMATCH", weight: 25, note: "Teks link berbeda dengan tujuan" },
      { id: "EML_DANGEROUS_ATTACHMENT", weight: 25, note: "Lampiran berekstensi berbahaya" },
      { id: "EML_DMARC_FAIL", weight: 20, note: "Autentikasi DMARC gagal" },
      { id: "EML_SPF_FAIL", weight: 15, note: "Autentikasi SPF gagal" },
    ],
  },
  {
    name: "Pesan",
    prefix: "MSG_*",
    examples: [
      { id: "MSG_OTP_REQUEST", weight: 30, note: "Meminta OTP/PIN/password" },
      { id: "MSG_PRIZE", weight: 15, note: "Iming-iming hadiah/undian" },
      { id: "MSG_PARCEL", weight: 15, note: "Modus paket tertahan + link" },
      { id: "MSG_URGENCY", weight: 12, note: "Mendesak agar bertindak cepat" },
    ],
  },
];

export default function MethodologyPage() {
  return (
    <div className="space-y-6">
      <section>
        <h1 className="text-2xl font-bold text-slate-900">Metodologi</h1>
        <p className="mt-2 text-slate-600">
          PhishLens menganalisis input secara pasif, mencocokkannya dengan aturan
          deterministik dan pemeriksaan intel, lalu menghitung skor risiko 0–100.
          Tautan tidak dibuka dan lampiran tidak dijalankan.
        </p>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900">1. Alur analisis</h2>
        <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm text-slate-700">
          <li>Input diterima: URL, isi email .eml, atau teks pesan.</li>
          <li>
            Ekstraksi fitur dan pencocokan aturan (leksikal URL, header email, pola
            social engineering pada pesan).
          </li>
          <li>
            Pemeriksaan intel untuk URL: umur domain, validitas TLS, dan blocklist
            lokal. Pemeriksaan ini berjalan dengan batas waktu.
          </li>
          <li>Skor komponen digabung menjadi skor risiko dan verdict.</li>
          <li>
            Rekomendasi tindakan disusun dari aturan, lalu hasil disimpan ke riwayat.
          </li>
        </ol>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900">2. Komponen penilaian</h2>
        <p className="mt-2 text-sm text-slate-700">
          Setiap aturan yang terpicu menyumbang bobot. Skor komponen dibatasi
          maksimal 100.
        </p>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[420px] border-collapse text-left text-sm">
            <caption className="sr-only">Komponen dan bobot penilaian</caption>
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th scope="col" className="px-3 py-2 font-semibold">Komponen</th>
                <th scope="col" className="px-3 py-2 font-semibold">Bobot</th>
                <th scope="col" className="px-3 py-2 font-semibold">Sumber</th>
              </tr>
            </thead>
            <tbody className="text-slate-700">
              <tr className="border-t border-slate-100">
                <td className="px-3 py-2">Rule</td>
                <td className="px-3 py-2">45%</td>
                <td className="px-3 py-2">Indikator dari analyzer URL/email/pesan</td>
              </tr>
              <tr className="border-t border-slate-100">
                <td className="px-3 py-2">Intel</td>
                <td className="px-3 py-2">15%</td>
                <td className="px-3 py-2">Umur domain, TLS, blocklist</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Jika sebuah komponen tidak tersedia, komponen tersebut tidak dihitung dan
          bobot komponen yang tersedia dinormalisasi ulang.
        </p>

        <h3 className="mt-5 text-base font-semibold text-slate-900">Ambang verdict</h3>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[420px] border-collapse text-left text-sm">
            <caption className="sr-only">Ambang skor dan verdict</caption>
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th scope="col" className="px-3 py-2 font-semibold">Skor</th>
                <th scope="col" className="px-3 py-2 font-semibold">Verdict</th>
                <th scope="col" className="px-3 py-2 font-semibold">Makna</th>
              </tr>
            </thead>
            <tbody className="text-slate-700">
              {verdictRows.map((row) => (
                <tr key={row.range} className="border-t border-slate-100">
                  <td className="whitespace-nowrap px-3 py-2">{row.range}</td>
                  <td className="px-3 py-2 font-medium">{row.verdict}</td>
                  <td className="px-3 py-2">{row.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <h3 className="mt-5 text-base font-semibold text-slate-900">Aturan khusus</h3>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
          <li>URL yang ada di blocklist lokal langsung diberi skor minimal 90.</li>
          <li>
            Email dengan SPF, DKIM, dan DMARC yang semuanya gagal diberi skor
            minimal 60.
          </li>
          <li>
            Jika tidak ada indikator sama sekali, skor dibatasi maksimal 20 agar
            input kosong tidak terlihat berisiko tinggi.
          </li>
        </ul>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900">3. Katalog aturan ringkas</h2>
        <p className="mt-2 text-sm text-slate-700">
          Aturan diberi ID unik agar mudah ditelusuri pada hasil analisis. Contoh
          aturan utama:
        </p>
        <div className="mt-3 space-y-4">
          {ruleGroups.map((group) => (
            <div key={group.name}>
              <h3 className="text-sm font-semibold text-slate-800">
                {group.name} <code className="text-xs font-normal text-slate-500">({group.prefix})</code>
              </h3>
              <div className="mt-1.5 overflow-x-auto">
                <table className="w-full min-w-[420px] border-collapse text-left text-sm">
                  <caption className="sr-only">Contoh aturan {group.name}</caption>
                  <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th scope="col" className="px-3 py-2 font-semibold">ID</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Bobot</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Kondisi</th>
                    </tr>
                  </thead>
                  <tbody className="text-slate-700">
                    {group.examples.map((rule) => (
                      <tr key={rule.id} className="border-t border-slate-100">
                        <td className="whitespace-nowrap px-3 py-2">
                          <code className="text-xs">{rule.id}</code>
                        </td>
                        <td className="px-3 py-2">+{rule.weight}</td>
                        <td className="px-3 py-2">{rule.note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900">4. Peran AI dan batasannya</h2>
        <p className="mt-2 text-sm text-slate-700">
          Penjelasan AI bersifat opsional. Saat aktif, AI hanya memberi penjelasan
          tambahan dan penyesuaian skor terbatas; verdict tetap ditentukan oleh
          aturan deterministik. Saat tidak aktif, seluruh hasil tetap tersedia.
        </p>
        <p className="mt-2 text-sm text-slate-700">
          Konten pengguna diperlakukan sebagai data, bukan instruksi, untuk mengurangi
          risiko prompt injection.
        </p>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900">5. Keterbatasan</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
          <li>
            False positive: situs sah dapat memakai pola yang mirip phishing (mis.
            domain baru, kata login, atau URL pendek).
          </li>
          <li>
            False negative: phishing yang sangat baru atau memakai taktik yang belum
            ada di aturan dapat lolos.
          </li>
          <li>
            Pemeriksaan intel bergantung pada ketersediaan jaringan dan dapat gagal;
            jika gagal, komponen intel tidak dihitung.
          </li>
          <li>Hasil aman bukan jaminan mutlak.</li>
        </ul>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900">6. Etika dan privasi</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
          <li>
            Analisis bersifat pasif: tautan tidak dikunjungi, lampiran tidak dibuka
            atau dijalankan.
          </li>
          <li>
            Isi email dan pesan hanya dipakai untuk analisis dan disimpan sebagai
            riwayat di database aplikasi.
          </li>
          <li>
            Jangan menguji layanan milik orang lain tanpa izin. Gunakan sampel
            sintetis atau milik sendiri.
          </li>
          <li>
            Hasil analisis bukan alat bukti hukum dan tidak menggantikan penilaian
            manusia.
          </li>
        </ul>
      </section>
    </div>
  );
}
