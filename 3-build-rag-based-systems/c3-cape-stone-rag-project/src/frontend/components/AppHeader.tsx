"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LOGIN_PATHS = new Set(["/", "/login"]);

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
          <div className="flex items-center gap-6 text-sm font-medium text-ink-soft">
            <Link href="/ask" className="transition-colors hover:text-accent">
              Ask
            </Link>
            <Link href="/papers" className="transition-colors hover:text-accent">
              Papers
            </Link>
          </div>
        )}
      </nav>
    </header>
  );
}
