import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryChat } from "@/components/QueryChat";
import { SSE_FIXTURE_TEXT, textToByteStream } from "../fixtures/sse-fixture";

function mockStreamingFetch() {
  return vi.spyOn(global, "fetch").mockImplementation(async () => {
    return new Response(textToByteStream(SSE_FIXTURE_TEXT), {
      status: 200,
      headers: { "Content-Type": "text/event-stream" },
    });
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("QueryChat", () => {
  it("submits a query and renders the live SSE pipeline state", async () => {
    mockStreamingFetch();
    render(<QueryChat />);

    const input = screen.getByRole("textbox", { name: /research question/i });
    fireEvent.change(input, {
      target: { value: "Compare attention-efficiency approaches." },
    });
    fireEvent.click(screen.getByRole("button", { name: /ask/i }));

    // Routing badge from the routing_decision event.
    await waitFor(() => {
      const badge = screen.getByTestId("routing-badge");
      expect(badge).toHaveTextContent("HYBRID");
      expect(badge).toHaveTextContent("82%");
    });

    // Source card from the sources_retrieved event.
    expect(
      await screen.findByText("Attention Is All You Need"),
    ).toBeInTheDocument();

    // Streamed answer text from the token event.
    expect(
      await screen.findByText(/recent work on transformer efficiency/i),
    ).toBeInTheDocument();

    // Guardrail flag strip from the guardrail_flag event.
    expect(
      await screen.findByText(/1 guardrail flag raised/i),
    ).toBeInTheDocument();

    // Aggregate confidence meter from the done event.
    const confidenceMeter = await screen.findByTestId("final-confidence");
    expect(confidenceMeter).toHaveTextContent("91%");
  });

  it("shows a graceful error state when the backend is unreachable", async () => {
    vi.spyOn(global, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    render(<QueryChat />);

    fireEvent.change(screen.getByRole("textbox", { name: /research question/i }), {
      target: { value: "Anything" },
    });
    fireEvent.click(screen.getByRole("button", { name: /ask/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /could not reach the researchhub api/i,
    );
  });
});
