"use client";

import { useEffect, useState } from "react";
import { getUsage } from "@/lib/api";
import type { UsageSnapshot } from "@/lib/types";

function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <p className="font-[family-name:var(--font-mono)] text-[10.5px] uppercase tracking-wide text-ink-faint">
        {label}
      </p>
      <p className="mt-2 font-[family-name:var(--font-display)] text-2xl font-bold text-ink">
        {value}
      </p>
    </div>
  );
}

function BreakdownList({ title, counts }: { title: string; counts: Record<string, number> }) {
  const entries = Object.entries(counts);
  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <p className="mb-2 font-[family-name:var(--font-mono)] text-[10.5px] uppercase tracking-wide text-ink-faint">
        {title}
      </p>
      {entries.length === 0 ? (
        <p className="text-sm text-ink-faint">No data yet.</p>
      ) : (
        <dl className="flex flex-col gap-1">
          {entries.map(([key, count]) => (
            <div key={key} className="flex items-center justify-between text-sm">
              <dt className="text-ink-soft">{key}</dt>
              <dd className="font-[family-name:var(--font-mono)] text-ink">{count}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}

/**
 * Usage page (specs/004-graphite-workspace-redesign FR-015): real, workspace-wide
 * figures from GET /api/v1/usage — no auth required, no sample/placeholder data.
 */
export function UsageDashboard() {
  const [snapshot, setSnapshot] = useState<UsageSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getUsage()
      .then((data) => {
        if (!cancelled) setSnapshot(data);
      })
      .catch(() => {
        if (!cancelled) setError("Could not reach the ResearchHub API. Is the backend running?");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2 border-b border-border pb-6">
        <span className="font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-[0.2em] text-accent">
          Observability
        </span>
        <h1 className="font-[family-name:var(--font-display)] text-4xl font-bold tracking-tight text-ink sm:text-5xl">
          Usage
        </h1>
        <p className="max-w-2xl text-sm text-ink-soft">
          Real activity recorded across documents, retrieval, and escalations —
          workspace-wide.
        </p>
      </div>

      {error && <p className="text-sm text-bad">{error}</p>}

      {!snapshot && !error ? (
        <p className="text-sm text-ink-faint">Loading…</p>
      ) : snapshot ? (
        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <StatCard label="Documents indexed" value={snapshot.documents_indexed} />
            <StatCard label="Queries (24h)" value={snapshot.queries_last_24h} />
            <StatCard label="Queries (7d)" value={snapshot.queries_last_7d} />
            <StatCard
              label="Avg confidence (7d)"
              value={
                snapshot.avg_confidence_last_7d !== null
                  ? `${Math.round(snapshot.avg_confidence_last_7d * 100)}%`
                  : "—"
              }
            />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <BreakdownList title="Documents by status" counts={snapshot.documents_by_status} />
            <BreakdownList title="Queries by route (7d)" counts={snapshot.queries_by_route} />
            <BreakdownList
              title="Escalations"
              counts={{
                open: snapshot.open_escalations,
                resolved: snapshot.resolved_escalations,
              }}
            />
          </div>
        </div>
      ) : null}
    </div>
  );
}
