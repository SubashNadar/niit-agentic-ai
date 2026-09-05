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
    <header className="border-b border-border bg-surface/85 backdrop-blur">
      <nav className="mx-auto flex max-w-5xl items-center justify-between px-4 py-4 sm:px-6">
        <Link
          href="/login"
          className="flex items-center gap-2 font-[family-name:var(--font-display)] text-lg font-extrabold tracking-tight text-ink"
        >
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-accent text-sm text-accent-ink">
            R
          </span>
          ResearchHub
        </Link>
        {showAppNav && (
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-1.5 text-sm font-semibold">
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
                    className={`rounded-md px-3 py-1.5 transition-colors ${
                      isActive
                        ? "bg-accent-soft text-accent"
                        : "text-ink-soft hover:bg-surface-2 hover:text-accent"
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
