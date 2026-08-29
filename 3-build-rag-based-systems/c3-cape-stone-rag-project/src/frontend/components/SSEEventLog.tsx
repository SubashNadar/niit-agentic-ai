import type { SSEEvent } from "@/lib/types";

interface SSEEventLogProps {
  events: SSEEvent[];
}

function describe(event: SSEEvent): { icon: string; text: string } | null {
  switch (event.event) {
    case "routing_decision":
      return {
        icon: "\u{1F9ED}",
        text: `Routed to ${event.data.route} (${Math.round(event.data.confidence * 100)}% confidence)`,
      };
    case "retrieval_started":
      return {
        icon: "\u{1F50D}",
        text: `Searching ${event.data.candidate_papers} candidate paper${event.data.candidate_papers === 1 ? "" : "s"}...`,
      };
    case "sources_retrieved":
      return {
        icon: "\u{1F4DA}",
        text: `Found ${event.data.sources.length} relevant source${event.data.sources.length === 1 ? "" : "s"}`,
      };
    case "citation_verified":
      return {
        icon: event.data.status === "confirmed" ? "✅" : "⚠️",
        text: `Citation ${event.data.status}: "${event.data.claim}"`,
      };
    case "guardrail_flag":
      return {
        icon: "\u{1F6A9}",
        text: `Guardrail flag (${event.data.status}): "${event.data.claim}"`,
      };
    case "done":
      return {
        icon: "\u{1F3C1}",
        text: `Completed — final confidence ${Math.round(event.data.final_confidence * 100)}%`,
      };
    case "token":
      // Token events drive the streaming answer text elsewhere; they'd be
      // pure noise as individual log lines.
      return null;
    default:
      return null;
  }
}

/**
 * Chronological, human-readable log of the pipeline's SSE events — the
 * "show your work" trace that sits alongside the streamed answer.
 */
export function SSEEventLog({ events }: SSEEventLogProps) {
  const entries = events
    .map((event, i) => ({ event, i, described: describe(event) }))
    .filter(
      (
        e,
      ): e is {
        event: SSEEvent;
        i: number;
        described: { icon: string; text: string };
      } => e.described !== null,
    );

  if (entries.length === 0) {
    return (
      <p className="text-xs text-slate-400 dark:text-slate-500">
        No pipeline events yet.
      </p>
    );
  }

  return (
    <ol className="flex flex-col gap-1.5" aria-label="Pipeline event log">
      {entries.map(({ event, i, described }) => (
        <li
          key={`${event.event}-${i}`}
          className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300"
        >
          <span aria-hidden="true">{described.icon}</span>
          <span>{described.text}</span>
        </li>
      ))}
    </ol>
  );
}
