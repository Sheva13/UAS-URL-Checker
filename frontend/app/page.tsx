import { AnalyzerForm } from "@/components/AnalyzerForm";
import { AnalyzerSidebar } from "@/components/AnalyzerSidebar";
import { RecentScans } from "@/components/RecentScans";
import { pageSubtitle, pageTitle } from "@/lib/ui";

export default function AnalyzerPage() {
  return (
    <div className="space-y-8">
      <section>
        <p className="font-mono text-[11px] font-bold uppercase tracking-[0.18em] text-neutral-500">
          Analisis cepat
        </p>
        <h1 className={`mt-2 ${pageTitle}`}>
          Periksa apakah tautan, email, atau pesan ini phishing
        </h1>
        <p className={pageSubtitle}>
          Tempel URL, unggah file email .eml, atau tempel teks pesan. Hasil berisi
          verdict, skor risiko, indikator, dan rekomendasi tindakan.
        </p>
      </section>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="min-w-0">
          <AnalyzerForm />
        </div>
        <AnalyzerSidebar />
      </div>

      <RecentScans />
    </div>
  );
}
