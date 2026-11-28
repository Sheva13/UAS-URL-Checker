import { HistoryTable } from "@/components/HistoryTable";

export default function HistoryPage() {
  return (
    <div className="space-y-4">
      <section>
        <h1 className="text-2xl font-bold text-slate-900">Riwayat</h1>
        <p className="mt-2 text-slate-600">
          Semua hasil analisis tersimpan di sini. Klik baris untuk melihat detail,
          gunakan filter untuk mempersempit daftar.
        </p>
      </section>

      <HistoryTable />
    </div>
  );
}
