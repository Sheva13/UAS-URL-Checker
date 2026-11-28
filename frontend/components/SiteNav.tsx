"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const navItems = [
  { href: "/", label: "Analisis" },
  { href: "/history", label: "Riwayat" },
  { href: "/methodology", label: "Metodologi" },
];

/** Navigasi atas dengan penanda halaman aktif (seperti mockup). */
export function SiteNav() {
  const pathname = usePathname();

  function isActive(href: string): boolean {
    if (href === "/") return pathname === "/";
    return pathname.startsWith(href);
  }

  return (
    <nav aria-label="Navigasi utama" className="flex flex-wrap items-center gap-4">
      <ul className="flex flex-wrap items-center gap-4 text-sm">
        {navItems.map((item) => {
          const active = isActive(item.href);

          return (
            <li key={item.href}>
              <Link
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`rounded-none pb-0.5 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-neutral-900 ${
                  active
                    ? "font-semibold text-neutral-900 underline decoration-2 underline-offset-[6px]"
                    : "text-neutral-600 hover:text-neutral-900 hover:underline hover:underline-offset-4"
                }`}
              >
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
