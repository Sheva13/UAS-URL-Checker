"use client";

import {
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
  type KeyboardEvent,
} from "react";

import { ScanResultCard } from "./ScanResultCard";

import { analyzeEmail, analyzeMessage, analyzeUrl, ApiError, getScan, listScans } from "@/lib/api";
import { formatBytes } from "@/lib/format";
import { btnPrimary, input, sectionLabel } from "@/lib/ui";
import type { ScanResult } from "@/lib/types";

const MAX_EML_BYTES = 2 * 1024 * 1024;
const MAX_MESSAGE_LENGTH = 5000;

const TABS = [
  { id: "url", label: "URL" },
  { id: "email", label: "Email (.eml)" },
  { id: "message", label: "Pesan teks" },
] as const;

type TabId = (typeof TABS)[number]["id"];

/** Form analisis dengan 3 tab: URL, email (.eml), dan pesan teks. */
export function AnalyzerForm() {
  const [tab, setTab] = useState<TabId>("url");
  const [url, setUrl] = useState("");
  const [message, setMessage] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ScanResult | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const resultRef = useRef<HTMLDivElement>(null);
  const hasAnalyzed = useRef(false);

  // Tampilkan hasil terakhir saat halaman dibuka (seperti "HASIL TERBARU").
  useEffect(() => {
    let cancelled = false;

    async function loadLatest() {
      try {
        const list = await listScans({ limit: 1 });
        const latest = list.items[0];
        if (!latest) return;

        const scan = await getScan(latest.id);
        if (!cancelled && !hasAnalyzed.current) setResult(scan);
      } catch {
        // Diamkan: kartu hasil tetap menampilkan empty state.
      }
    }

    void loadLatest();
    return () => {
      cancelled = true;
    };
  }, []);

  function switchTab(nextTab: TabId) {
    setTab(nextTab);
    setError(null);
  }

  function handleTabKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;

    event.preventDefault();
    const delta = event.key === "ArrowRight" ? 1 : -1;
    const nextTab = TABS[(index + delta + TABS.length) % TABS.length];
    switchTab(nextTab.id);
    document.getElementById(`tab-${nextTab.id}`)?.focus();
  }

  function pickFile(nextFile: File | null) {
    setError(null);

    if (!nextFile) {
      setFile(null);
      return;
    }

    if (!nextFile.name.toLowerCase().endsWith(".eml")) {
      setError("File harus berekstensi .eml.");
      setFile(null);
      return;
    }

    if (nextFile.size > MAX_EML_BYTES) {
      setError(`Ukuran file melebihi 2 MB (${formatBytes(nextFile.size)}).`);
      setFile(null);
      return;
    }

    setFile(nextFile);
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const nextFile = event.target.files?.[0] ?? null;
    pickFile(nextFile);

    // Izinkan memilih file yang sama lagi setelah file tidak valid.
    if (!nextFile) event.target.value = "";
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    pickFile(event.dataTransfer.files?.[0] ?? null);
  }

  function validate(): string | null {
    if (tab === "url" && url.trim().length === 0) {
      return "Masukkan URL terlebih dahulu.";
    }
    if (tab === "message" && message.trim().length === 0) {
      return "Masukkan teks pesan terlebih dahulu.";
    }
    if (tab === "email" && !file) {
      return "Pilih file .eml terlebih dahulu.";
    }
    return null;
  }

  async function runAnalysis() {
    const validationError = validate();
    if (validationError) {
      setError(validationError);
      return;
    }

    setError(null);
    setLoading(true);

    try {
      const data =
        tab === "url"
          ? await analyzeUrl(url.trim())
          : tab === "email"
            ? await analyzeEmail(file as File)
            : await analyzeMessage(message.trim());

      hasAnalyzed.current = true;
      setResult(data);
      window.dispatchEvent(new Event("phishlens:scan-created"));
      requestAnimationFrame(() => {
        resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Terjadi kesalahan tak terduga. Silakan coba lagi.",
      );
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void runAnalysis();
  }

  const submitButton = (
    <button type="submit" disabled={loading} className={btnPrimary}>
      {loading && (
        <span
          aria-hidden="true"
          className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/40 border-t-white"
        />
      )}
      {loading
        ? tab === "email"
          ? "Mengurai email…"
          : "Menganalisis…"
        : "Analisis"}
    </button>
  );

  return (
    <div className="space-y-5">
      <form onSubmit={handleSubmit} className="space-y-4">
        <div
          role="tablist"
          aria-label="Jenis analisis"
          className="flex flex-wrap gap-2"
        >
          {TABS.map((item, index) => {
            const active = tab === item.id;

            return (
              <button
                key={item.id}
                id={`tab-${item.id}`}
                type="button"
                role="tab"
                aria-selected={active}
                aria-controls={`panel-${item.id}`}
                tabIndex={active ? 0 : -1}
                onClick={() => switchTab(item.id)}
                onKeyDown={(event) => handleTabKeyDown(event, index)}
                className={`rounded-none border px-4 py-2 font-mono text-xs font-bold uppercase tracking-[0.08em] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-neutral-900 ${
                  active
                    ? "border-neutral-900 bg-neutral-900 text-white"
                    : "border-neutral-400 bg-white text-neutral-700 hover:bg-neutral-100"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </div>

        <div id={`panel-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`}>
          {tab === "url" && (
            <div>
              <label htmlFor="url-input" className={`mb-1.5 block ${sectionLabel}`}>
                URL yang ingin diperiksa
              </label>
              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  id="url-input"
                  type="text"
                  inputMode="url"
                  autoComplete="off"
                  spellCheck={false}
                  value={url}
                  onChange={(event) => setUrl(event.target.value)}
                  placeholder="https://contoh.com/login"
                  className={`${input} min-w-0 flex-1`}
                />
                {submitButton}
              </div>
              <p className="mt-1.5 text-xs text-neutral-500">
                Analisis bersifat pasif: tautan tidak dibuka.
              </p>
            </div>
          )}

          {tab === "email" && (
            <div>
              <div className="mb-1.5 flex flex-wrap items-baseline justify-between gap-1">
                <p className={sectionLabel}>File email (.eml)</p>
                <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-neutral-500">
                  maks. 2 MB untuk .eml
                </p>
              </div>
              <div
                onDragOver={(event) => {
                  event.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={handleDrop}
                className={`border-2 border-dashed p-5 text-center transition-colors ${
                  dragging ? "border-neutral-900 bg-neutral-50" : "border-neutral-400 bg-white"
                }`}
              >
                <input
                  ref={fileInputRef}
                  id="eml-file"
                  type="file"
                  accept=".eml,message/rfc822"
                  onChange={handleFileChange}
                  className="sr-only"
                />
                <label
                  htmlFor="eml-file"
                  className="inline-flex cursor-pointer items-center rounded-none border border-neutral-900 bg-white px-3 py-1.5 font-mono text-xs font-bold uppercase tracking-[0.08em] text-neutral-900 hover:bg-neutral-100 focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-neutral-900"
                >
                  Pilih file .eml
                </label>
                <p className="mt-2 text-sm text-neutral-600">
                  atau seret dan lepas file ke area ini
                </p>
                {file && (
                  <p className="mt-3 break-all border border-neutral-300 bg-neutral-50 px-2 py-1 font-mono text-xs text-neutral-800">
                    Terpilih: {file.name} ({formatBytes(file.size)})
                  </p>
                )}
              </div>
              <div className="mt-3 flex items-center gap-3">{submitButton}</div>
            </div>
          )}

          {tab === "message" && (
            <div>
              <label htmlFor="message-input" className={`mb-1.5 block ${sectionLabel}`}>
                Teks pesan (SMS/WhatsApp)
              </label>
              <textarea
                id="message-input"
                rows={5}
                maxLength={MAX_MESSAGE_LENGTH}
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                placeholder="Paket Anda tertahan. Bayar biaya pengiriman di http://..."
                className={input}
              />
              <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2">
                <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-neutral-500">
                  {message.length}/{MAX_MESSAGE_LENGTH} karakter
                </p>
              </div>
              <div className="mt-3 flex items-center gap-3">{submitButton}</div>
            </div>
          )}
        </div>

        {error && (
          <div
            role="alert"
            className="border border-rose-700 bg-rose-50 p-3 text-sm text-rose-800"
          >
            <p>{error}</p>
            <button
              type="button"
              onClick={() => void runAnalysis()}
              disabled={loading}
              className="mt-2 rounded-none border border-rose-700 bg-white px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-[0.08em] text-rose-800 hover:bg-rose-100 disabled:opacity-60"
            >
              Coba lagi
            </button>
          </div>
        )}

        <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-neutral-500" aria-live="polite">
          {loading ? "Mohon tunggu, analisis sedang berjalan." : ""}
        </p>
      </form>

      <div ref={resultRef} aria-live="polite">
        <ScanResultCard result={result} />
      </div>
    </div>
  );
}
