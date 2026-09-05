"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AuthGate } from "@/components/AuthGate";
import { SourceCard } from "@/components/SourceCard";
import {
  ApiError,
  claimEscalation,
  getEscalation,
  resolveEscalation,
} from "@/lib/api";
import type { Escalation, EscalationStatus } from "@/lib/types";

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

export default function EscalationDetailPage() {
  const params = useParams<{ escalationId: string }>();
  const escalationId = params.escalationId;

  const [escalation, setEscalation] = useState<Escalation | null>(null);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionPending, setActionPending] = useState(false);
  const [resolutionAnswer, setResolutionAnswer] = useState("");
  const [resolutionNotes, setResolutionNotes] = useState("");

  function load() {
    let cancelled = false;
    setLoading(true);
    setFetchError(null);

    getEscalation(escalationId)
      .then((res) => {
        if (cancelled) return;
        setEscalation(res);
        setResolutionAnswer(res.resolution_answer ?? res.final_answer_attempt ?? "");
        setResolutionNotes(res.resolution_notes ?? "");
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const message =
          err instanceof ApiError
            ? err.message
            : "Could not reach the ResearchHub API. Is the backend running?";
        setFetchError(message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    return load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [escalationId]);

  async function handleClaim() {
    setActionPending(true);
    setActionError(null);
    try {
      const updated = await claimEscalation(escalationId);
      setEscalation(updated);
    } catch (err: unknown) {
      setActionError(
        err instanceof ApiError ? err.message : "Could not claim this escalation.",
      );
    } finally {
      setActionPending(false);
    }
  }

  async function handleResolve(e: React.FormEvent) {
    e.preventDefault();
    setActionPending(true);
    setActionError(null);
    try {
      const updated = await resolveEscalation(escalationId, {
        resolution_answer: resolutionAnswer.trim() || undefined,
        resolution_notes: resolutionNotes.trim() || undefined,
      });
      setEscalation(updated);
    } catch (err: unknown) {
      setActionError(
        err instanceof ApiError ? err.message : "Could not resolve this escalation.",
      );
    } finally {
      setActionPending(false);
    }
  }

  const error = fetchError;
  const route = escalation?.routing_trace.route;
  const confidence = escalation?.routing_trace.confidence;

  return (
    <AuthGate>
      <div className="flex flex-col gap-6">
        <Link
          href="/escalations"
          className="w-fit text-sm font-medium text-accent hover:opacity-80"
        >
          &larr; Back to escalation review
        </Link>

        {error && (
          <div
            role="alert"
            className="border-2 border-bad bg-bad-soft p-4 text-sm text-bad"
          >
            <p className="font-medium">Couldn&apos;t load this escalation</p>
            <p className="mt-1 text-bad">{error}</p>
          </div>
        )}

        {!error && loading && (
          <p className="text-sm text-ink-faint">Loading escalation...</p>
        )}

        {!error && !loading && escalation && (
          <article className="flex flex-col gap-6">
            <header className="flex flex-col gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`border px-2.5 py-1 font-[family-name:var(--font-mono)] text-xs font-semibold uppercase tracking-wide ${STATUS_STYLES[escalation.status]}`}
                >
                  {escalation.status.replace("_", " ")}
                </span>
                {route && (
                  <span
                    className={`border px-2.5 py-1 font-[family-name:var(--font-mono)] text-xs font-semibold uppercase tracking-wide ${ROUTE_STYLES[route] ?? "border-ink-faint text-ink-soft"}`}
                  >
                    {route}
                    {typeof confidence === "number"
                      ? ` · ${Math.round(confidence * 100)}% confidence`
                      : ""}
                  </span>
                )}
                <span className="font-[family-name:var(--font-mono)] text-xs text-ink-faint">
                  {escalation.escalation_id}
                </span>
              </div>
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-faint">
                <span>Created {formatDate(escalation.created_at)}</span>
                {escalation.resolved_at && (
                  <span>Resolved {formatDate(escalation.resolved_at)}</span>
                )}
              </div>
              {escalation.failed_guardrails.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {escalation.failed_guardrails.map((g) => (
                    <span
                      key={g}
                      className="border border-bad px-2.5 py-1 font-[family-name:var(--font-mono)] text-xs font-medium uppercase tracking-wide text-bad"
                    >
                      Failed: {g.replace(/_/g, " ")}
                    </span>
                  ))}
                </div>
              )}
            </header>

            <section className="flex flex-col gap-2 border-2 border-ink bg-surface p-4">
              <h2 className="font-[family-name:var(--font-mono)] text-xs font-bold uppercase tracking-widest text-ink-faint">
                Conversation
              </h2>
              <div className="flex flex-col gap-2">
                {escalation.conversation.map((message, i) => (
                  <div key={i} className="text-sm">
                    <span className="font-semibold text-ink-soft">
                      {message.role === "user" ? "User: " : "Assistant: "}
                    </span>
                    <span className="text-ink">{message.content}</span>
                  </div>
                ))}
              </div>
            </section>

            {escalation.final_answer_attempt && (
              <section className="border-l-4 border-ink bg-surface p-4">
                <h2 className="mb-2 font-[family-name:var(--font-mono)] text-xs font-bold uppercase tracking-widest text-ink-faint">
                  Draft answer (unresolved)
                </h2>
                <p className="text-sm leading-relaxed text-ink-soft">
                  {escalation.final_answer_attempt}
                </p>
              </section>
            )}

            {escalation.retrieved_sources.length > 0 && (
              <section className="flex flex-col gap-2">
                <h2 className="font-[family-name:var(--font-mono)] text-xs font-bold uppercase tracking-widest text-ink-faint">
                  Retrieved sources
                </h2>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {escalation.retrieved_sources.map((source, i) => (
                    <SourceCard key={`${source.paper_id}-${i}`} source={source} />
                  ))}
                </div>
              </section>
            )}

            {escalation.suggested_reviewer_expertise.length > 0 && (
              <section className="flex flex-wrap items-center gap-2 text-sm text-ink-soft">
                <span className="font-[family-name:var(--font-mono)] text-xs font-bold uppercase tracking-widest text-ink-faint">
                  Suggested expertise:
                </span>
                {escalation.suggested_reviewer_expertise.map((exp) => (
                  <span
                    key={exp}
                    className="border border-ink px-2.5 py-1 font-[family-name:var(--font-mono)] text-xs font-medium uppercase tracking-wide text-ink-soft"
                  >
                    {exp}
                  </span>
                ))}
              </section>
            )}

            {actionError && (
              <div
                role="alert"
                className="border-2 border-bad bg-bad-soft p-3 text-sm text-bad"
              >
                {actionError}
              </div>
            )}

            {escalation.status !== "resolved" && (
              <section className="flex flex-col gap-4 border-2 border-ink bg-surface p-4">
                <div className="flex items-center justify-between">
                  <h2 className="font-[family-name:var(--font-mono)] text-xs font-bold uppercase tracking-widest text-ink-faint">
                    Reviewer action
                  </h2>
                  {escalation.status === "pending" && (
                    <button
                      type="button"
                      disabled={actionPending}
                      onClick={handleClaim}
                      className="border-2 border-ink px-3 py-1.5 font-[family-name:var(--font-mono)] text-xs font-semibold uppercase tracking-wide text-ink-soft hover:bg-ink hover:text-surface disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      Claim for review
                    </button>
                  )}
                  {escalation.status === "in_review" && (
                    <span className="text-xs font-medium text-warn">
                      Claimed &mdash; awaiting resolution
                    </span>
                  )}
                </div>

                <form onSubmit={handleResolve} className="flex flex-col gap-3">
                  <label className="flex flex-col gap-1 text-xs font-medium text-ink-faint">
                    Corrected / approved answer
                    <textarea
                      value={resolutionAnswer}
                      onChange={(e) => setResolutionAnswer(e.target.value)}
                      rows={4}
                      className="rounded-none border border-ink bg-surface px-3 py-2 text-sm text-ink outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
                      placeholder="Edit the draft above into a verified answer, or write a new one."
                    />
                  </label>
                  <label className="flex flex-col gap-1 text-xs font-medium text-ink-faint">
                    Reviewer notes
                    <textarea
                      value={resolutionNotes}
                      onChange={(e) => setResolutionNotes(e.target.value)}
                      rows={2}
                      className="rounded-none border border-ink bg-surface px-3 py-2 text-sm text-ink outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
                      placeholder="What was wrong, and how you verified the correction (optional)."
                    />
                  </label>
                  <button
                    type="submit"
                    disabled={actionPending}
                    className="w-fit border-2 border-accent bg-accent px-4 py-1.5 font-[family-name:var(--font-mono)] text-sm font-semibold uppercase tracking-wide text-accent-ink hover:bg-ink hover:border-ink disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    Mark resolved
                  </button>
                </form>
              </section>
            )}

            {escalation.status === "resolved" && (
              <section className="flex flex-col gap-3 border-l-4 border-ink bg-surface p-4">
                <h2 className="font-[family-name:var(--font-mono)] text-xs font-bold uppercase tracking-widest text-ink-faint">
                  Verified answer
                </h2>
                <p className="text-sm leading-relaxed text-ink">
                  {escalation.resolution_answer || "(no corrected answer recorded)"}
                </p>
                {escalation.resolution_notes && (
                  <p className="text-xs leading-relaxed text-ink-soft">
                    Reviewer notes: {escalation.resolution_notes}
                  </p>
                )}
              </section>
            )}
          </article>
        )}
      </div>
    </AuthGate>
  );
}
