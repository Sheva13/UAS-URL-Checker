"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { VerdictBadge } from "./VerdictBadge";

import { listScans } from "@/lib/api";
import { formatDateTime, formatTime, truncate, TYPE_LABEL } from "@/lib/format";
import {
  card,
  cardBody,
  cardHeader,
  cardTitle,
  linkMuted,
  tableCell,
  tableHead,
} from "@/lib/ui";
import type { ScanListItem } from "@/lib/types";

type LoadState = {
  key: number;
  items: ScanListItem[];
  error: string | null;
};

/** Tabel 5 analisis terakhir (gaya "RIWAYAT TERBARU" pada mockup). */
export function RecentScans() {
  const [reloadKey, setReloadKey] = useState(0);
  const [state, setState] = useState<LoadState>({ key: -1, items: [], error: null });

  // Muat ulang saat ada analisis baru dari form.
  useEffect(() => {
    function onCreated() {
      setReloadKey((value) => value + 1);
    }

    window.addEventListener("phishlens:scan-created", onCreated);
    return () => window.removeEventListener("phishlens:scan-created", onCreated);
  }, []);

  useEffect(() => {
    let cancelled = false;

    listScans({ limit: 5 })
      .then((response) => {
        if (!cancelled) setState({ key: reloadKey, items: response.items, error: null });
      })
      .catch((caught: unknown) => {
        if (!cancelled) {
          setState({
            key: reloadKey,
            items: [],
            error:
              caught instanceof Error ? caught.message : "Gagal memuat riwayat terbaru.",
          });
        }
      });

    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const loading = state.key !== reloadKey;
  const items = loading ? [] : state.items;

  return (
    <section className={card}>
      <div className={cardHeader}>
        <h2 className={cardTitle}>Riwayat terbaru</h2>
        <Link href="/history" className={linkMuted}>
          Lihat semua →
        </Link>
      </div>

      <div className={cardBody}>
        {loading ? (
          <p className="py-6 text-center font-mono text-xs uppercase tracking-[0.08em] text-neutral-500">
            Memuat riwayat…
          </p>
        ) : state.error ? (
          <div className="border border-rose-700 bg-rose-50 p-3 text-sm text-rose-800">
            <p>{state.error}</p>
            <button
              type="button"
              onClick={() => setReloadKey((value) => value + 1)}
              className="mt-2 rounded-none border border-rose-700 bg-white px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-[0.08em] hover:bg-rose-100"
            >
              Coba lagi
            </button>
          </div>
        ) : items.length === 0 ? (
          <p className="border border-dashed border-neutral-400 p-6 text-center text-sm text-neutral-600">
            Belum ada analisis. Mulai dari form di atas.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[620px] border-collapse text-left">
              <thead className={tableHead}>
                <tr>
                  <th scope="col" className="px-3 py-2 font-semibold">
                    Waktu
                  </th>
                  <th scope="col" className="px-3 py-2 font-semibold">
                    Tipe
                  </th>
                  <th scope="col" className="px-3 py-2 font-semibold">
                    Input
                  </th>
                  <th scope="col" className="px-3 py-2 text-right font-semibold">
                    Skor
                  </th>
                  <th scope="col" className="px-3 py-2 font-semibold">
                    Verdict
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-neutral-50">
                    <td className={`${tableCell} whitespace-nowrap font-mono text-xs`}>
                      <Link
                        href={`/scan/${item.id}`}
                        title={formatDateTime(item.created_at)}
                        className="hover:underline hover:underline-offset-4"
                      >
                        {formatTime(item.created_at)}
                      </Link>
                    </td>
                    <td className={`${tableCell} whitespace-nowrap font-mono text-xs uppercase`}>
                      {TYPE_LABEL[item.type]}
                    </td>
                    <td className={`${tableCell} max-w-[22rem]`}>
                      <Link
                        href={`/scan/${item.id}`}
                        className="block truncate text-neutral-700 hover:text-neutral-900 hover:underline hover:underline-offset-4"
                        title={item.input_preview}
                      >
                        {truncate(item.input_preview, 70)}
                      </Link>
                    </td>
                    <td
                      className={`${tableCell} whitespace-nowrap text-right font-mono text-xs font-bold`}
                    >
                      {item.risk_score}/100
                    </td>
                    <td className={`${tableCell} whitespace-nowrap`}>
                      <VerdictBadge verdict={item.verdict} variant="inline" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
