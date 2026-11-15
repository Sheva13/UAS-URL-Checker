type ScanDetailPageProps = {
  params: Promise<{ id: string }>;
};

export default async function ScanDetailPage({ params }: ScanDetailPageProps) {
  const { id } = await params;

  return (
    <section>
      <h1 className="text-2xl font-bold">Detail Hasil</h1>
      <p className="mt-2 text-slate-600">
        Detail untuk scan <code className="rounded bg-slate-100 px-1">{id}</code> akan diisi pada
        task T5.4.
      </p>
    </section>
  );
}
