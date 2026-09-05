"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AuthStatus } from "@/components/AuthStatus";

const LOGIN_PATHS = new Set(["/", "/login"]);

const NAV_LINKS = [
  { href: "/ask", label: "Ask" },
  { href: "/papers", label: "Papers" },
  { href: "/escalations", label: "Review" },
];

export function AppHeader() {
  const pathname = usePathname();
  const showAppNav = !LOGIN_PATHS.has(pathname);

  return (
    <header className="border-b-4 border-ink bg-surface">
      <div className="hidden items-center justify-between border-b border-border px-4 py-1.5 font-[family-name:var(--font-mono)] text-[10px] uppercase tracking-[0.2em] text-ink-faint sm:flex sm:px-6 lg:px-10">
        <span>№ 01 — Citation Intelligence Desk</span>
        <span>Hybrid retrieval · Guardrailed citations</span>
      </div>
      <nav className="flex w-full items-end justify-between px-4 py-4 sm:px-6 lg:px-10">
        <Link
          href="/login"
          className="font-[family-name:var(--font-display)] text-2xl font-black italic tracking-tight text-ink"
        >
          ResearchHub
        </Link>
        {showAppNav && (
          <div className="flex items-center gap-6">
            <div className="flex items-center gap-5 font-[family-name:var(--font-mono)] text-xs font-semibold uppercase tracking-widest">
              {NAV_LINKS.map((link) => {
                // Match /papers and /papers/[paperId] as the same active nav item.
                const isActive =
                  pathname === link.href ||
                  pathname.startsWith(`${link.href}/`);
                return (
                  <Link
                    key={link.href}
                    href={link.href}
                    aria-current={isActive ? "page" : undefined}
                    className={`border-b-2 pb-0.5 transition-colors ${
                      isActive
                        ? "border-accent text-accent"
                        : "border-transparent text-ink-soft hover:border-ink-faint hover:text-ink"
                    }`}
                  >
                    {link.label}
                  </Link>
                );
              })}
            </div>
            <AuthStatus />
          </div>
        )}
      </nav>
    </header>
  );
}
