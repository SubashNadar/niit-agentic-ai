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
  pending: "border-bad text-bad",
  in_review: "border-warn text-warn",
  resolved: "border-good text-good",
};

const ROUTE_STYLES: Record<string, string> = {
  RAG: "border-route-rag text-route-rag",
  SQL: "border-route-sql text-route-sql",
  HYBRID: "border-route-hybrid text-route-hybrid",
  CLARIFY: "border-route-clarify text-route-clarify",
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
        <div className="border-b-4 border-ink pb-6">
          <span className="font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-[0.2em] text-accent">
            The correction desk
          </span>
          <h1 className="font-[family-name:var(--font-display)] text-4xl font-black italic tracking-tight text-ink sm:text-5xl">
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
          className="flex w-fit gap-1 border-2 border-ink bg-surface p-1"
        >
          {TABS.map((tab) => (
            <button
              key={tab.status}
              type="button"
              role="tab"
              aria-selected={status === tab.status}
              onClick={() => setStatus(tab.status)}
              className={`px-3 py-1.5 font-[family-name:var(--font-mono)] text-sm font-semibold uppercase tracking-wide transition-colors ${
                status === tab.status
                  ? "bg-ink text-surface"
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
            className="border-2 border-bad bg-bad-soft p-4 text-sm text-bad"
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
                  className="group flex flex-col gap-3 border-2 border-ink bg-surface p-4 transition-colors hover:bg-accent-soft"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`border px-2 py-0.5 font-[family-name:var(--font-mono)] text-xs font-semibold uppercase tracking-wide ${STATUS_STYLES[escalation.status]}`}
                    >
                      {escalation.status.replace("_", " ")}
                    </span>
                    {route && (
                      <span
                        className={`border px-2 py-0.5 font-[family-name:var(--font-mono)] text-xs font-semibold uppercase tracking-wide ${ROUTE_STYLES[route] ?? "border-ink-faint text-ink-soft"}`}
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
                        className="border border-ink px-2 py-0.5 font-[family-name:var(--font-mono)] text-xs font-medium uppercase tracking-wide text-ink-soft"
                      >
                        {g.replace(/_/g, " ")}
                      </span>
                    ))}
                    <span className="ml-auto text-xs text-ink-faint">
                      {formatDate(escalation.created_at)}
                    </span>
                  </div>
                  <p className="line-clamp-1 font-[family-name:var(--font-display)] text-base italic text-ink group-hover:text-accent">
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
