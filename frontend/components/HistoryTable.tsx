"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { VerdictBadge } from "./VerdictBadge";

import { ApiError, deleteScan, listScans } from "@/lib/api";
import { formatDateTime, TYPE_LABEL, truncate } from "@/lib/format";
import type { ScanListResponse, ScanType, Verdict } from "@/lib/types";

const PAGE_SIZE = 10;

const selectClass =
  "rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-800 focus:border-slate-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-900/20";

type LoadedState = {
  key: string;
  data?: ScanListResponse;
  error?: string;
};

function requestKey(type: string, verdict: string, query: string, page: number, reloadKey: number) {
  return [type, verdict, query, page, reloadKey].join("|");
}

/** Tabel riwayat dengan filter, paginasi, dan hapus. */
export function HistoryTable() {
  const router = useRouter();

  const [type, setType] = useState<"" | ScanType>("");
  const [verdict, setVerdict] = useState<"" | Verdict>("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const [reloadKey, setReloadKey] = useState(0);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const currentKey = requestKey(type, verdict, query, page, reloadKey);
  const [loaded, setLoaded] = useState<LoadedState | null>(null);

  // `loading` diturunkan dari key, bukan di-set di dalam effect.
  const loading = loaded?.key !== currentKey;
  const data = loaded?.key === currentKey ? loaded.data ?? null : null;
  const error = loaded?.key === currentKey ? loaded.error ?? null : null;

  useEffect(() => {
    let cancelled = false;
    const key = requestKey(type, verdict, query, page, reloadKey);

    listScans({
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
      type: type || undefined,
      verdict: verdict || undefined,
      q: query || undefined,
    })
      .then((response) => {
        if (!cancelled) setLoaded({ key, data: response });
      })
      .catch((caught) => {
        if (cancelled) return;
        setLoaded({
          key,
          error:
            caught instanceof ApiError
              ? caught.message
              : "Riwayat gagal dimuat. Silakan coba lagi.",
        });
      });

    return () => {
      cancelled = true;
    };
  }, [type, verdict, query, page, reloadKey]);

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const hasFilter = type !== "" || verdict !== "" || query !== "";

  function resetFilters() {
    setType("");
    setVerdict("");
    setSearch("");
    setQuery("");
    setPage(0);
  }

  async function handleDelete(id: string, preview: string) {
    const confirmed = window.confirm(
      `Hapus hasil analisis "${truncate(preview, 60)}"? Tindakan ini tidak bisa dibatalkan.`,
    );
    if (!confirmed) return;

    setDeletingId(id);

    try {
      await deleteScan(id);

      // Jika item terakhir di halaman ini dihapus, mundur satu halaman.
      if (items.length === 1 && page > 0) {
        setPage((current) => current - 1);
      } else {
        setReloadKey((current) => current + 1);
      }
    } catch (caught) {
      window.alert(
        caught instanceof ApiError
          ? caught.message
          : "Gagal menghapus hasil analisis. Silakan coba lagi.",
      );
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          setQuery(search.trim());
          setPage(0);
        }}
        className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
      >
        <div>
          <label htmlFor="filter-type" className="mb-1 block text-xs font-medium text-slate-600">
            Tipe
          </label>
          <select
            id="filter-type"
            value={type}
            onChange={(event) => {
              setType(event.target.value as "" | ScanType);
              setPage(0);
            }}
            className={selectClass}
          >
            <option value="">Semua</option>
            <option value="url">URL</option>
            <option value="email">Email</option>
            <option value="message">Pesan</option>
          </select>
        </div>

        <div>
          <label htmlFor="filter-verdict" className="mb-1 block text-xs font-medium text-slate-600">
            Verdict
          </label>
          <select
            id="filter-verdict"
            value={verdict}
            onChange={(event) => {
              setVerdict(event.target.value as "" | Verdict);
              setPage(0);
            }}
            className={selectClass}
          >
            <option value="">Semua</option>
            <option value="safe">Aman</option>
            <option value="suspicious">Mencurigakan</option>
            <option value="phishing">Phishing</option>
          </select>
        </div>

        <div className="min-w-52 flex-1">
          <label htmlFor="filter-search" className="mb-1 block text-xs font-medium text-slate-600">
            Cari input
          </label>
          <input
            id="filter-search"
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Cari URL/pesan…"
            className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-900/20"
          />
        </div>

        <button
          type="submit"
          className="rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-semibold text-white hover:bg-slate-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
        >
          Cari
        </button>

        {hasFilter && (
          <button
            type="button"
            onClick={resetFilters}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Reset
          </button>
        )}
      </form>

      {error && (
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
            Coba lagi
          </button>
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full min-w-[640px] border-collapse text-left text-sm">
          <caption className="sr-only">Daftar riwayat analisis</caption>
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th scope="col" className="px-3 py-2 font-semibold">Waktu</th>
              <th scope="col" className="px-3 py-2 font-semibold">Tipe</th>
              <th scope="col" className="px-3 py-2 font-semibold">Input</th>
              <th scope="col" className="px-3 py-2 font-semibold">Skor</th>
              <th scope="col" className="px-3 py-2 font-semibold">Verdict</th>
              <th scope="col" className="px-3 py-2 text-right font-semibold">Aksi</th>
            </tr>
          </thead>
          <tbody>
            {loading && (
              <tr>
                <td colSpan={6} className="px-3 py-8 text-center text-slate-500" role="status">
                  Memuat riwayat…
                </td>
              </tr>
            )}

            {!loading && items.length === 0 && !error && (
              <tr>
                <td colSpan={6} className="px-3 py-10 text-center text-slate-600">
                  <p>Belum ada analisis.</p>
                  <Link href="/" className="mt-1 inline-block font-medium text-slate-900 underline">
                    Coba periksa sebuah URL.
                  </Link>
                </td>
              </tr>
            )}

            {!loading &&
              items.map((item) => (
                <tr
                  key={item.id}
                  onClick={() => router.push(`/scan/${item.id}`)}
                  className="cursor-pointer border-t border-slate-100 hover:bg-slate-50"
                >
                  <td className="whitespace-nowrap px-3 py-2.5 text-slate-600">
                    {formatDateTime(item.created_at)}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-slate-700">
                    {TYPE_LABEL[item.type]}
                  </td>
                  <td className="px-3 py-2.5">
                    <Link
                      href={`/scan/${item.id}`}
                      onClick={(event) => event.stopPropagation()}
                      className="text-slate-800 underline-offset-2 hover:underline"
                    >
                      {truncate(item.input_preview, 72)}
                    </Link>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 font-semibold text-slate-800">
                    {item.risk_score}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5">
                    <VerdictBadge verdict={item.verdict} />
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-right">
                    <button
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        void handleDelete(item.id, item.input_preview);
                      }}
                      disabled={deletingId === item.id}
                      aria-label={`Hapus hasil analisis ${truncate(item.input_preview, 40)}`}
                      className="rounded-md border border-rose-200 px-2 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-60"
                    >
                      {deletingId === item.id ? "Menghapus…" : "Hapus"}
                    </button>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600" aria-live="polite">
          {loading ? "Memuat…" : `Total ${total} hasil · Halaman ${page + 1} dari ${totalPages}`}
        </p>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setPage((current) => Math.max(0, current - 1))}
            disabled={page === 0 || loading}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            ← Sebelumnya
          </button>
          <button
            type="button"
            onClick={() => setPage((current) => current + 1)}
            disabled={page + 1 >= totalPages || loading}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Berikutnya →
          </button>
        </div>
      </div>
    </div>
  );
}
