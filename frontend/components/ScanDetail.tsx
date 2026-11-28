"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ScanResultView } from "./ScanResultView";

import { ApiError, deleteScan, getScan, scanExportUrl } from "@/lib/api";
import type { ScanResult } from "@/lib/types";

type ScanDetailProps = {
  id: string;
};

type LoadedScan = {
  key: string;
  scan?: ScanResult;
  error?: string;
  notFound?: boolean;
};

/** Halaman detail satu hasil analisis + aksi ekspor/hapus. */
export function ScanDetail({ id }: ScanDetailProps) {
  const router = useRouter();

  const [reloadKey, setReloadKey] = useState(0);
  const [loaded, setLoaded] = useState<LoadedScan | null>(null);
  const [deleting, setDeleting] = useState(false);

  const currentKey = `${id}|${reloadKey}`;
  // `loading` diturunkan dari key agar tidak memanggil setState di dalam effect.
  const loading = loaded?.key !== currentKey;
  const scan = loaded?.key === currentKey ? loaded.scan ?? null : null;
  const error = loaded?.key === currentKey ? loaded.error ?? null : null;
  const notFound = loaded?.key === currentKey ? loaded.notFound === true : false;

  useEffect(() => {
    let cancelled = false;
    const key = `${id}|${reloadKey}`;

    getScan(id)
      .then((result) => {
        if (!cancelled) setLoaded({ key, scan: result });
      })
      .catch((caught) => {
        if (cancelled) return;

        if (caught instanceof ApiError && caught.status === 404) {
          setLoaded({ key, notFound: true });
          return;
        }

        setLoaded({
          key,
          error:
            caught instanceof ApiError
              ? caught.message
              : "Detail hasil gagal dimuat. Silakan coba lagi.",
        });
      });

    return () => {
      cancelled = true;
    };
  }, [id, reloadKey]);

  async function handleDelete() {
    if (!scan) return;

    const confirmed = window.confirm(
      "Hapus hasil analisis ini? Tindakan ini tidak bisa dibatalkan.",
    );
    if (!confirmed) return;

    setDeleting(true);

    try {
      await deleteScan(scan.id);
      router.push("/history");
    } catch (caught) {
      window.alert(
        caught instanceof ApiError
          ? caught.message
          : "Gagal menghapus hasil analisis. Silakan coba lagi.",
      );
      setDeleting(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/history"
          className="text-sm font-medium text-slate-700 underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
        >
          ← Kembali ke riwayat
        </Link>

        {scan && (
          <div className="flex flex-wrap gap-2">
            <a
              href={scanExportUrl(scan.id)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
            >
              Ekspor JSON
            </a>
            <button
              type="button"
              onClick={() => void handleDelete()}
              disabled={deleting}
              className="rounded-lg border border-rose-200 px-3 py-1.5 text-sm font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-60"
            >
              {deleting ? "Menghapus…" : "Hapus"}
            </button>
          </div>
        )}
      </div>

      {loading && (
        <p
          role="status"
          className="rounded-xl border border-slate-200 bg-white p-6 text-slate-600 shadow-sm"
        >
          Memuat detail hasil…
        </p>
      )}

      {!loading && notFound && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-900">Hasil tidak ditemukan</h2>
          <p className="mt-2 text-slate-600">
            Hasil analisis dengan ID tersebut tidak ada atau sudah dihapus.
          </p>
          <Link
            href="/history"
            className="mt-4 inline-block rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-semibold text-white hover:bg-slate-700"
          >
            Lihat riwayat
          </Link>
        </div>
      )}

      {!loading && error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800"
        >
          <p>{error}</p>
          <button
            type="button"
            onClick={() => setReloadKey((current) => current + 1)}
            className="mt-2 rounded-md border border-rose-300 bg-white px-2.5 py-1 text-xs font-semibold text-rose-800 hover:bg-rose-100"
          >
            Muat ulang
          </button>
        </div>
      )}

      {!loading && scan && <ScanResultView result={scan} />}
    </div>
  );
}
