"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AuthGate } from "@/components/AuthGate";
import { ApiError, getEscalations } from "@/lib/api";
import type { Escalation, EscalationStatus } from "@/lib/types";

const TABS: { status: EscalationStatus; label: string }[] = [
  { status: "pending", label: "Pending" },
  { status: "in_review", label: "In review" },
  { status: "resolved", label: "Resolved" },
];

const STATUS_STYLES: Record<EscalationStatus, string> = {
  pending: "bg-bad-soft text-bad",
  in_review: "bg-warn-soft text-warn",
  resolved: "bg-good-soft text-good",
};

const ROUTE_STYLES: Record<string, string> = {
  RAG: "bg-route-rag-soft text-route-rag",
  SQL: "bg-route-sql-soft text-route-sql",
  HYBRID: "bg-route-hybrid-soft text-route-hybrid",
  CLARIFY: "bg-route-clarify-soft text-route-clarify",
};

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function firstQuestion(escalation: Escalation): string {
  return escalation.conversation.find((m) => m.role === "user")?.content ?? "(no query recorded)";
}

export default function EscalationsPage() {
  const [status, setStatus] = useState<EscalationStatus>("pending");
  const [escalations, setEscalations] = useState<Escalation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true);
    setError(null);

    getEscalations(status)
      .then((res) => {
        if (!cancelled) setEscalations(res);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const message =
          err instanceof ApiError
            ? err.message
            : "Could not reach the ResearchHub API. Is the backend running?";
        setError(message);
        setEscalations([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [status]);

  return (
    <AuthGate>
      <div className="flex flex-col gap-6">
        <div>
          <h1 className="font-[family-name:var(--font-display)] text-2xl font-extrabold tracking-tight text-ink sm:text-3xl">
            Escalation review
          </h1>
          <p className="mt-1 text-sm text-ink-soft">
            Questions the system couldn&apos;t answer with confidence — a failed
            citation check, low routing confidence, or a low-relevance retrieval.
            Every packet below carries the full conversation, the draft answer, and
            exactly which guardrail flagged it.
          </p>
        </div>

        <div
          role="tablist"
          className="flex w-fit gap-1 rounded-lg border border-border bg-surface p-1"
        >
          {TABS.map((tab) => (
            <button
              key={tab.status}
              type="button"
              role="tab"
              aria-selected={status === tab.status}
              onClick={() => setStatus(tab.status)}
              className={`rounded-md px-3 py-1.5 text-sm font-semibold transition-colors ${
                status === tab.status
                  ? "bg-accent-soft text-accent"
                  : "text-ink-soft hover:text-ink"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-bad/30 bg-bad-soft p-4 text-sm text-bad"
          >
            <p className="font-medium">Couldn&apos;t load escalations</p>
            <p className="mt-1 text-bad">{error}</p>
          </div>
        )}

        {!error && loading && (
          <p className="text-sm text-ink-faint">Loading escalations...</p>
        )}

        {!error && !loading && escalations.length === 0 && (
          <p className="text-sm text-ink-faint">
            No {TABS.find((t) => t.status === status)?.label.toLowerCase()} escalations.
          </p>
        )}

        {!error && escalations.length > 0 && (
          <div className="flex flex-col gap-3">
            {escalations.map((escalation) => {
              const route = escalation.routing_trace.route;
              const confidence = escalation.routing_trace.confidence;
              return (
                <Link
                  key={escalation.escalation_id}
                  href={`/escalations/${escalation.escalation_id}`}
                  className="group flex flex-col gap-3 rounded-md border border-l-2 border-border border-l-bad bg-surface p-4 transition-all hover:border-accent hover:shadow-md"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-md px-2 py-0.5 font-mono text-xs font-semibold ${STATUS_STYLES[escalation.status]}`}
                    >
                      {escalation.status.replace("_", " ")}
                    </span>
                    {route && (
                      <span
                        className={`rounded-md px-2 py-0.5 font-mono text-xs font-semibold ${ROUTE_STYLES[route] ?? "bg-surface-2 text-ink-soft"}`}
                      >
                        {route}
                        {typeof confidence === "number"
                          ? ` · ${Math.round(confidence * 100)}%`
                          : ""}
                      </span>
                    )}
                    {escalation.failed_guardrails.map((g) => (
                      <span
                        key={g}
                        className="rounded-md bg-surface-2 px-2 py-0.5 text-xs font-medium text-ink-soft"
                      >
                        {g.replace(/_/g, " ")}
                      </span>
                    ))}
                    <span className="ml-auto text-xs text-ink-faint">
                      {formatDate(escalation.created_at)}
                    </span>
                  </div>
                  <p className="line-clamp-1 text-sm font-medium text-ink group-hover:text-accent">
                    {firstQuestion(escalation)}
                  </p>
                  {escalation.final_answer_attempt && (
                    <p className="line-clamp-2 text-sm text-ink-soft">
                      {escalation.final_answer_attempt}
                    </p>
                  )}
                </Link>
              );
            })}
          </div>
        )}
      </div>
    </AuthGate>
  );
}
