import type { Metadata } from "next";
import Link from "next/link";

import "./globals.css";

export const metadata: Metadata = {
  title: "PhishLens — Deteksi Phishing",
  description: "Periksa apakah tautan, email, atau pesan ini phishing.",
};

// Navigasi atas sesuai 06_UIUX_WIREFRAME.md: Analisis · Riwayat · Metodologi.
const navItems = [
  { href: "/", label: "Analisis" },
  { href: "/history", label: "Riwayat" },
  { href: "/methodology", label: "Metodologi" },
];

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="id">
      <body className="flex min-h-screen flex-col bg-white text-slate-900 antialiased">
        <header className="border-b border-slate-200">
          <nav aria-label="Navigasi utama" className="mx-auto flex w-full max-w-5xl items-center justify-between px-4 py-3">
            <Link href="/" className="text-lg font-semibold">
              PhishLens
            </Link>
            <ul className="flex gap-4 text-sm">
              {navItems.map((item) => (
                <li key={item.href}>
                  <Link href={item.href} className="text-slate-600 hover:text-slate-900 hover:underline">
                    {item.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </header>

        <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8">{children}</main>

        <footer className="mx-auto w-full max-w-5xl px-4 py-6 text-xs text-slate-500">
          <span aria-hidden="true">⚠</span> Hanya analisis pasif. Jangan menguji layanan tanpa izin.
          Hasil &quot;aman&quot; bukan jaminan mutlak.
        </footer>
      </body>
    </html>
  );
}
