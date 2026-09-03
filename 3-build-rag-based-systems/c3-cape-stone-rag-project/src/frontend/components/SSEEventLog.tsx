import {
  CheckCircle2,
  Compass,
  Flag,
  FlagTriangleRight,
  Search,
  type LucideIcon,
} from "lucide-react";
import type { SSEEvent } from "@/lib/types";

interface SSEEventLogProps {
  events: SSEEvent[];
}

function describe(
  event: SSEEvent,
): { Icon: LucideIcon; text: string } | null {
  switch (event.event) {
    case "routing_decision":
      return {
        Icon: Compass,
        text: `Routed to ${event.data.route} (${Math.round(event.data.confidence * 100)}% confidence)`,
      };
    case "retrieval_started":
      return {
        Icon: Search,
        text: `Searching ${event.data.candidate_papers} candidate paper${event.data.candidate_papers === 1 ? "" : "s"}...`,
      };
    case "sources_retrieved":
      return {
        Icon: Search,
        text: `Found ${event.data.sources.length} relevant source${event.data.sources.length === 1 ? "" : "s"}`,
      };
    case "citation_verified":
      return {
        Icon: event.data.status === "confirmed" ? CheckCircle2 : Flag,
        text: `Citation ${event.data.status}: "${event.data.claim}"`,
      };
    case "guardrail_flag":
      return {
        Icon: FlagTriangleRight,
        text: `Guardrail flag (${event.data.status}): "${event.data.claim}"`,
      };
    case "done":
      return {
        Icon: CheckCircle2,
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
        described: { Icon: LucideIcon; text: string };
      } => e.described !== null,
    );

  if (entries.length === 0) {
    return (
      <p className="text-xs text-ink-faint">No pipeline events yet.</p>
    );
  }

  return (
    <ol className="flex flex-col gap-1.5" aria-label="Pipeline event log">
      {entries.map(({ event, i, described }) => (
        <li
          key={`${event.event}-${i}`}
          className="flex items-start gap-2 text-xs text-ink-soft"
        >
          <described.Icon
            aria-hidden="true"
            className="mt-0.5 h-3.5 w-3.5 flex-none text-ink-faint"
          />
          <span>{described.text}</span>
        </li>
      ))}
    </ol>
  );
}
