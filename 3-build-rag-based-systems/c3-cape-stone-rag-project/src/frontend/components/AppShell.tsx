"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Bell,
  BookOpen,
  Keyboard,
  LayoutGrid,
  Layers,
  MessagesSquare,
  Plus,
  ScrollText,
  Search,
  Settings as SettingsIcon,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { AuthStatus } from "@/components/AuthStatus";
import { useOptionalAuth0 } from "@/lib/use-optional-auth0";
import { API_BASE_URL, getPapers } from "@/lib/api";
import { getChatCount, subscribeToChatCount } from "@/lib/chat-activity";
import { applyBodyFont, getBodyFont } from "@/lib/appearance";
import { CommandPalette } from "@/components/CommandPalette";
import { ShortcutsModal } from "@/components/ShortcutsModal";
import { RagHealthModal } from "@/components/RagHealthModal";

const LOGIN_PATHS = new Set(["/", "/login"]);

// Grouped exactly like the reference mockup's Sidebar: an ungrouped Overview item,
// then Knowledge / Conversation / AI Tools / System sections.
const NAV_GROUPS: {
  label: string | null;
  items: { href: string; label: string; icon: typeof BookOpen; countKey?: "documents" | "chats" }[];
}[] = [
  { label: null, items: [{ href: "/overview", label: "Overview", icon: LayoutGrid }] },
  {
    label: "Knowledge",
    items: [{ href: "/papers", label: "Documents", icon: BookOpen, countKey: "documents" }],
  },
  {
    label: "Conversation",
    items: [{ href: "/ask", label: "Chats", icon: MessagesSquare, countKey: "chats" }],
  },
  {
    label: "AI Tools",
    items: [
      { href: "/skills", label: "Skills", icon: Sparkles },
      { href: "/guards", label: "Guards", icon: ShieldCheck },
    ],
  },
  {
    label: "System",
    items: [
      { href: "/usage", label: "Usage", icon: ScrollText },
      { href: "/settings", label: "Settings", icon: SettingsIcon },
    ],
  },
];

type HealthState = "checking" | "healthy" | "unreachable";

function initialsFor(name?: string | null, email?: string | null): string {
  if (name) {
    const parts = name.trim().split(/\s+/);
    return parts.length > 1 ? `${parts[0][0]}${parts[1][0]}`.toUpperCase() : name.slice(0, 2).toUpperCase();
  }
  if (email) return email.slice(0, 2).toUpperCase();
  return "?";
}

/**
 * Persistent top bar + left sidebar shell for every authenticated screen
 * (specs/004-graphite-workspace-redesign FR-002), structurally matching the
 * reference mockup: a brand mark + search + health pill topbar with a
 * notification bell and workspace/avatar chip, and a sidebar grouped into
 * Knowledge / Conversation / AI Tools / System sections with a "New Chat" CTA
 * pinned to the bottom. Renders a minimal brand-only bar with no sidebar on
 * the login screen.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isLoginPath = LOGIN_PATHS.has(pathname);
  const auth0 = useOptionalAuth0();

  const [health, setHealth] = useState<HealthState>("checking");
  const [healthDetail, setHealthDetail] = useState<{ status?: string; db?: string }>({});
  const [documentsCount, setDocumentsCount] = useState<number | null>(null);
  const [chatsCount, setChatsCount] = useState(() => getChatCount());
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [healthModalOpen, setHealthModalOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_BASE_URL}/health`)
      .then((res) => (res.ok ? res.json() : Promise.reject(res)))
      .then((body: { status?: string; db?: string }) => {
        if (!cancelled) {
          setHealth(body.status === "ok" && body.db === "ok" ? "healthy" : "unreachable");
          setHealthDetail(body);
        }
      })
      .catch(() => {
        if (!cancelled) setHealth("unreachable");
      });
    return () => {
      cancelled = true;
    };
  }, [pathname]);

  useEffect(() => {
    let cancelled = false;
    getPapers()
      .then((res) => {
        if (!cancelled) setDocumentsCount(res.total);
      })
      .catch(() => {
        if (!cancelled) setDocumentsCount(null);
      });
    return () => {
      cancelled = true;
    };
  }, [pathname]);

  useEffect(() => subscribeToChatCount(setChatsCount), []);

  useEffect(() => {
    applyBodyFont(getBodyFont());
  }, []);

  useEffect(() => {
    if (isLoginPath) return;
    function onKeyDown(e: KeyboardEvent) {
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      } else if (e.key === "?" && !paletteOpen) {
        setShortcutsOpen(true);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isLoginPath, paletteOpen]);

  const counts: Partial<Record<"documents" | "chats", number>> = {
    documents: documentsCount ?? undefined,
    chats: chatsCount,
  };

  if (isLoginPath) {
    return (
      <div className="flex min-h-full flex-1 flex-col">
        <div className="flex h-14 flex-none items-center justify-between border-b border-border bg-surface px-4 sm:px-6 lg:px-10">
          <span className="font-[family-name:var(--font-display)] text-lg font-bold text-ink">
            ResearchHub
          </span>
        </div>
        <main className="flex flex-1 flex-col">{children}</main>
      </div>
    );
  }

  const user = auth0?.isAuthenticated ? auth0.user : undefined;

  return (
    <div className="flex min-h-full flex-1 flex-col">
      <header className="flex h-[52px] flex-none items-center gap-3.5 border-b border-border bg-surface px-3.5">
        <Link href="/overview" className="flex flex-none items-center gap-2.5 pr-1.5">
          <span className="flex h-[26px] w-[26px] items-center justify-center rounded-md bg-[linear-gradient(155deg,var(--color-accent),#a8541c)]">
            <Layers aria-hidden="true" className="h-3.5 w-3.5 text-accent-ink" />
          </span>
          <span className="font-[family-name:var(--font-display)] text-[15px] font-bold text-ink">
            ResearchHub
          </span>
        </Link>

        <button
          type="button"
          onClick={() => setPaletteOpen(true)}
          className="flex h-8 w-full max-w-[380px] items-center gap-2 rounded-lg border border-border bg-surface-2 px-3 text-xs text-ink-faint transition-colors hover:border-border-strong"
        >
          <Search aria-hidden="true" className="h-3.5 w-3.5" />
          <span className="flex-1 text-left">Search documents, chats, commands…</span>
          <span className="rounded border border-border-strong bg-surface px-1 py-0.5 font-[family-name:var(--font-mono)] text-[10px]">
            ⌘K
          </span>
        </button>

        <button
          type="button"
          onClick={() => setHealthModalOpen(true)}
          className="flex h-7 flex-none items-center gap-2 rounded-full border border-border bg-surface-2 px-3 text-xs text-ink-soft transition-colors hover:border-border-strong"
          title={`Backend: ${health}`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              health === "healthy" ? "bg-good" : health === "checking" ? "bg-warn" : "bg-bad"
            }`}
          />
          {health === "healthy" ? "Healthy" : health === "checking" ? "Checking…" : "Unreachable"}
        </button>

        <div className="flex-1" />

        <button
          type="button"
          onClick={() => setShortcutsOpen(true)}
          aria-label="Keyboard shortcuts"
          title="Keyboard shortcuts"
          className="flex h-8 w-8 flex-none items-center justify-center rounded-lg text-ink-faint hover:bg-surface-2 hover:text-ink"
        >
          <Keyboard aria-hidden="true" className="h-4 w-4" />
        </button>

        <div className="relative">
          <button
            type="button"
            onClick={() => setNotificationsOpen((v) => !v)}
            aria-label="Notifications"
            title="Notifications"
            className="flex h-8 w-8 flex-none items-center justify-center rounded-lg text-ink-faint hover:bg-surface-2 hover:text-ink"
          >
            <Bell aria-hidden="true" className="h-4 w-4" />
          </button>
          {notificationsOpen && (
            <>
              <div className="fixed inset-0 z-40" onClick={() => setNotificationsOpen(false)} />
              <div className="absolute right-0 top-10 z-50 w-64 rounded-xl border border-border-strong bg-surface p-3 text-xs text-ink-faint shadow-lg">
                No new notifications.
              </div>
            </>
          )}
        </div>

        <div className="flex flex-none items-center gap-2 rounded-full border border-border bg-surface-2 py-0.5 pl-0.5 pr-3">
          <span className="flex h-[22px] w-[22px] items-center justify-center rounded-full bg-[linear-gradient(155deg,var(--color-route-sql),var(--color-accent))] font-[family-name:var(--font-display)] text-[9.5px] font-bold text-accent-ink">
            {initialsFor(user?.name, user?.email)}
          </span>
          <AuthStatus />
        </div>
      </header>

      {paletteOpen && <CommandPalette onClose={() => setPaletteOpen(false)} />}
      {shortcutsOpen && <ShortcutsModal onClose={() => setShortcutsOpen(false)} />}
      {healthModalOpen && (
        <RagHealthModal
          onClose={() => setHealthModalOpen(false)}
          status={health}
          backendStatus={healthDetail.status}
          dbStatus={healthDetail.db}
        />
      )}

      <div className="flex flex-1 min-h-0">
        <nav className="flex w-[216px] flex-none flex-col overflow-y-auto border-r border-border bg-surface p-2.5">
          {NAV_GROUPS.map((group, i) => (
            <div key={group.label ?? `group-${i}`} className="mb-0.5">
              {group.label && (
                <div className="px-2 pb-1.5 pt-3 font-[family-name:var(--font-mono)] text-[10px] uppercase tracking-wide text-ink-faint">
                  {group.label}
                </div>
              )}
              {group.items.map(({ href, label, icon: Icon, countKey }) => {
                const isActive = pathname === href || pathname.startsWith(`${href}/`);
                const count = countKey ? counts[countKey] : undefined;
                return (
                  <Link
                    key={href}
                    href={href}
                    aria-current={isActive ? "page" : undefined}
                    className={`mb-px flex items-center gap-2.5 rounded-lg px-2 py-[7px] text-[12.8px] font-medium transition-colors ${
                      isActive
                        ? "bg-accent-soft text-accent"
                        : "text-ink-soft hover:bg-surface-2 hover:text-ink"
                    }`}
                  >
                    <Icon className="h-[15px] w-[15px] flex-none" aria-hidden="true" />
                    <span>{label}</span>
                    {count != null && (
                      <span className="ml-auto font-[family-name:var(--font-mono)] text-[10.5px] text-ink-faint">
                        {count}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          ))}

          <div className="mt-auto border-t border-border pt-2.5">
            <Link
              href="/ask"
              className="flex h-[34px] items-center justify-center gap-1.5 rounded-lg bg-accent text-[12.5px] font-semibold text-accent-ink shadow-sm transition hover:opacity-90"
            >
              <Plus aria-hidden="true" className="h-3.5 w-3.5" />
              New Chat
            </Link>
          </div>
        </nav>

        <main className="flex min-w-0 flex-1 flex-col overflow-y-auto px-4 py-8 sm:px-6 lg:px-10">
          {children}
        </main>
      </div>
    </div>
  );
}
