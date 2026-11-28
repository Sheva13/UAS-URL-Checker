import type { Metadata } from "next";
import Link from "next/link";

import { SiteNav } from "@/components/SiteNav";

import "./globals.css";

export const metadata: Metadata = {
  title: "PhishLens — Deteksi Phishing",
  description: "Periksa apakah tautan, email, atau pesan ini phishing.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="id">
      <body className="flex min-h-screen flex-col bg-white text-neutral-900 antialiased">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:border focus:border-neutral-900 focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:font-semibold"
        >
          Lewati ke konten utama
        </a>

        <header className="border-b border-neutral-900">
          <div className="flex w-full flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-6 lg:px-8">
            <Link
              href="/"
              className="flex items-center gap-2 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-neutral-900"
            >
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={2}
                strokeLinecap="round"
                className="h-6 w-6"
              >
                <circle cx="10.5" cy="10.5" r="6.5" />
                <path d="m20 20-4.2-4.2" />
              </svg>
              <span className="font-mono text-xl font-bold tracking-tight">PhishLens</span>
              <span className="font-mono text-[11px] text-neutral-500">v0.1</span>
            </Link>

            <SiteNav />
          </div>
        </header>

        <main
          id="main-content"
          className="w-full flex-1 px-4 py-8 sm:px-6 sm:py-10 lg:px-8"
        >
          {children}
        </main>

        <footer className="border-t border-neutral-200">
          <div className="w-full px-4 py-5 font-mono text-[11px] leading-relaxed text-neutral-500 sm:px-6 lg:px-8">
            <span aria-hidden="true">⚠</span> Hanya analisis pasif. Jangan menguji layanan
            tanpa izin. Hasil &quot;aman&quot; bukan jaminan mutlak.
          </div>
        </footer>
      </body>
    </html>
  );
}
