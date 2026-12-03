import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { SSEEventLog } from "@/components/SSEEventLog";
import type { SSEEvent } from "@/lib/types";

describe("SSEEventLog", () => {
  it("shows a placeholder when there are no events", () => {
    render(<SSEEventLog events={[]} />);
    expect(screen.getByText(/no pipeline events yet/i)).toBeInTheDocument();
  });

  it("renders a human-readable line for each non-token event", () => {
    const events: SSEEvent[] = [
      { event: "routing_decision", data: { route: "HYBRID", confidence: 0.82 } },
      { event: "retrieval_started", data: { candidate_papers: 14 } },
      {
        event: "sources_retrieved",
        data: { sources: [{ paper_id: 1, title: "Paper A", score: 0.9 }] },
      },
      { event: "token", data: { text: "hello" } },
      {
        event: "citation_verified",
        data: { claim: "X causes Y.", node_id: "chunk-1", status: "confirmed" },
      },
      {
        event: "guardrail_flag",
        data: { claim: "Z is true.", status: "unverified" },
      },
      { event: "done", data: { final_confidence: 0.91 } },
    ];

    render(<SSEEventLog events={events} />);

    expect(screen.getByText(/routed to hybrid \(82% confidence\)/i)).toBeInTheDocument();
    expect(screen.getByText(/searching 14 candidate papers/i)).toBeInTheDocument();
    expect(screen.getByText(/found 1 relevant source/i)).toBeInTheDocument();
    expect(screen.getByText(/citation confirmed: "x causes y\."/i)).toBeInTheDocument();
    expect(
      screen.getByText(/guardrail flag \(unverified\): "z is true\."/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/final confidence 91%/i)).toBeInTheDocument();
    // Token events are rendered elsewhere (the streaming answer), not as log lines.
    expect(screen.queryByText("hello")).not.toBeInTheDocument();
  });
});
