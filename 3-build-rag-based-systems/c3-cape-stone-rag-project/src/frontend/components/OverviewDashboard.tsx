"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  MessagesSquare,
  ScrollText,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Upload,
} from "lucide-react";
import { getPapers, getUsage } from "@/lib/api";
import { getChatCount, subscribeToChatCount } from "@/lib/chat-activity";
import { useOptionalAuth0 } from "@/lib/use-optional-auth0";
import type { Paper, UsageSnapshot } from "@/lib/types";

function StatCard({
  icon: Icon,
  label,
  value,
}: {
  icon: typeof BookOpen;
  label: string;
  value: number | string | null;
}) {
  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <div className="flex items-center gap-2 font-[family-name:var(--font-mono)] text-[10.5px] uppercase tracking-wide text-ink-faint">
        <Icon aria-hidden="true" className="h-3.5 w-3.5" />
        {label}
      </div>
      <p className="mt-2 font-[family-name:var(--font-display)] text-2xl font-bold text-ink">
        {value ?? "—"}
      </p>
    </div>
  );
}

function BreakdownList({ title, counts }: { title: string; counts: Record<string, number> }) {
  const entries = Object.entries(counts);
  return (
    <div className="rounded-xl border border-border bg-surface">
      <div className="border-b border-border px-4 py-2.5 font-[family-name:var(--font-mono)] text-[10.5px] uppercase tracking-wide text-ink-faint">
        {title}
      </div>
      {entries.length === 0 ? (
        <p className="p-4 text-sm text-ink-faint">No data yet.</p>
      ) : (
        <div className="flex flex-col">
          {entries.map(([key, count], i) => (
            <div
              key={key}
              className={`flex items-center justify-between px-4 py-2.5 text-sm ${i > 0 ? "border-t border-border" : ""}`}
            >
              <span className="text-ink-soft">{key}</span>
              <span className="font-[family-name:var(--font-mono)] text-ink">{count}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function greeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

/**
 * Landing dashboard (specs/004-graphite-workspace-redesign FR-002), matching the
 * reference mockup's layout (greeting header, "Add files" CTA, 6-card stat grid,
 * two-column breakdown below) — every figure is real: usage stats from
 * GET /api/v1/usage, recent documents from GET /api/v1/papers, chat count from
 * this device's own activity (research.md #4 — no server-side chat persistence
 * exists to show a real "recent conversations" list, so that mockup panel is
 * replaced with the queries-by-route breakdown instead of fabricated data).
 */
export function OverviewDashboard() {
  const auth0 = useOptionalAuth0();
  const [usage, setUsage] = useState<UsageSnapshot | null>(null);
  const [recentDocs, setRecentDocs] = useState<Paper[]>([]);
  const [chatsCount, setChatsCount] = useState(() => getChatCount());

  useEffect(() => {
    let cancelled = false;
    getUsage()
      .then((data) => {
        if (!cancelled) setUsage(data);
      })
      .catch(() => {
        if (!cancelled) setUsage(null);
      });
    getPapers({ page_size: 5 })
      .then((res) => {
        if (!cancelled) setRecentDocs(res.items);
      })
      .catch(() => {
        if (!cancelled) setRecentDocs([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => subscribeToChatCount(setChatsCount), []);

  const firstName = auth0?.isAuthenticated ? auth0.user?.name?.split(" ")[0] : undefined;

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-[family-name:var(--font-display)] text-3xl font-bold tracking-tight text-ink sm:text-4xl">
            {greeting()}
            {firstName ? `, ${firstName}` : ""}.
          </h1>
          <p className="mt-1 text-sm text-ink-soft">Your knowledge workspace is ready.</p>
        </div>
        <Link
          href="/ask"
          className="flex w-fit items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-accent-ink transition hover:opacity-90"
        >
          <Upload aria-hidden="true" className="h-4 w-4" />
          Add files
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <StatCard icon={BookOpen} label="Documents" value={usage?.documents_indexed ?? null} />
        <StatCard icon={MessagesSquare} label="Chats (device)" value={chatsCount} />
        <StatCard icon={ScrollText} label="Queries (24h)" value={usage?.queries_last_24h ?? null} />
        <StatCard icon={ScrollText} label="Queries (7d)" value={usage?.queries_last_7d ?? null} />
        <StatCard icon={ShieldAlert} label="Open escalations" value={usage?.open_escalations ?? null} />
        <StatCard
          icon={ShieldCheck}
          label="Avg confidence (7d)"
          value={
            usage?.avg_confidence_last_7d != null
              ? `${Math.round(usage.avg_confidence_last_7d * 100)}%`
              : null
          }
        />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1.3fr_1fr]">
        <div className="flex flex-col gap-4">
          <BreakdownList title="Queries by route (7d)" counts={usage?.queries_by_route ?? {}} />
          <BreakdownList title="Documents by status" counts={usage?.documents_by_status ?? {}} />
        </div>

        <div className="rounded-xl border border-border bg-surface">
          <div className="flex items-center justify-between border-b border-border px-4 py-2.5">
            <span className="font-[family-name:var(--font-mono)] text-[10.5px] uppercase tracking-wide text-ink-faint">
              Recent documents
            </span>
            <Link href="/papers" className="text-xs text-accent hover:underline">
              View all →
            </Link>
          </div>
          {recentDocs.length === 0 ? (
            <p className="p-4 text-sm text-ink-faint">No documents yet.</p>
          ) : (
            <div className="flex flex-col">
              {recentDocs.map((doc, i) => (
                <Link
                  key={doc.paper_id}
                  href={`/papers/${doc.paper_id}`}
                  className={`flex items-center gap-3 px-4 py-2.5 transition-colors hover:bg-surface-2 ${i > 0 ? "border-t border-border" : ""}`}
                >
                  <div className="flex h-8 w-8 flex-none items-center justify-center rounded-lg bg-surface-2 text-accent">
                    <Sparkles aria-hidden="true" className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-ink">{doc.title}</p>
                    <p className="font-[family-name:var(--font-mono)] text-[10.5px] text-ink-faint">
                      {doc.publication_venue} · {doc.publication_year}
                    </p>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
