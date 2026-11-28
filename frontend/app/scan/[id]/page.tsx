import { ScanDetail } from "@/components/ScanDetail";

type ScanDetailPageProps = {
  params: Promise<{ id: string }>;
};

export default async function ScanDetailPage({ params }: ScanDetailPageProps) {
  const { id } = await params;

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Detail hasil</h1>
      <ScanDetail id={id} />
    </div>
  );
}
