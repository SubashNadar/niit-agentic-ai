import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { ChatWorkspace } from "@/components/ChatWorkspace";
import { SSE_FIXTURE_TEXT, textToByteStream } from "../fixtures/sse-fixture";

function mockStreamingFetch(sseText: string = SSE_FIXTURE_TEXT) {
  return vi.spyOn(global, "fetch").mockImplementation(async () => {
    return new Response(textToByteStream(sseText), {
      status: 200,
      headers: { "Content-Type": "text/event-stream" },
    });
  });
}

/** The send button is icon-only (no accessible text name), so submit via the
 * form's submit event rather than clicking a button by name. */
function submitQuery(question: string) {
  const input = screen.getByRole("textbox", { name: /research question/i });
  fireEvent.change(input, { target: { value: question } });
  const form = input.closest("form");
  if (!form) throw new Error("ask form not found");
  fireEvent.submit(form);
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("ChatWorkspace", () => {
  it("submits a query and renders the live SSE pipeline state", async () => {
    mockStreamingFetch();
    render(<ChatWorkspace />);

    submitQuery("Compare attention-efficiency approaches.");

    await waitFor(() => {
      const badge = screen.getByTestId("routing-badge");
      expect(badge).toHaveTextContent("HYBRID");
      expect(badge).toHaveTextContent("82%");
    });

    // Sources render as a compact chip by default (Perplexity-style) — expand
    // it to reveal the actual source card with its title.
    fireEvent.click(await screen.findByTestId("sources-toggle"));
    expect(
      await screen.findByText("Attention Is All You Need"),
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/recent work on transformer efficiency/i),
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/1 guardrail flag raised/i),
    ).toBeInTheDocument();

    const confidenceMeter = await screen.findByTestId("final-confidence");
    expect(confidenceMeter).toHaveTextContent("91%");
  });

  it("shows a graceful error state when the backend is unreachable", async () => {
    vi.spyOn(global, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    render(<ChatWorkspace />);

    submitQuery("Anything");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /could not reach the researchhub api/i,
    );
  });

  it("shows an AI-powered badge when answer_mode is full_ai", async () => {
    mockStreamingFetch();
    render(<ChatWorkspace />);
    submitQuery("Compare attention-efficiency approaches.");

    const badge = await screen.findByTestId("answer-mode-badge");
    expect(badge).toHaveTextContent("AI-powered");
  });

  it("shows a Standard badge when answer_mode is fallback", async () => {
    const fallbackSseText = SSE_FIXTURE_TEXT.replace(
      '"answer_mode":"full_ai"',
      '"answer_mode":"fallback"',
    );
    mockStreamingFetch(fallbackSseText);
    render(<ChatWorkspace />);
    submitQuery("Compare attention-efficiency approaches.");

    const badge = await screen.findByTestId("answer-mode-badge");
    expect(badge).toHaveTextContent("Standard");
  });

  it("renders one trace line per pipeline event as the stream progresses", async () => {
    mockStreamingFetch();
    render(<ChatWorkspace />);
    submitQuery("Compare attention-efficiency approaches.");

    const feed = await screen.findByTestId("pipeline-trace-feed");
    await waitFor(() => {
      expect(feed).toHaveTextContent("Routed to HYBRID");
      expect(feed).toHaveTextContent("Writing answer");
      expect(feed).toHaveTextContent("Citation verified");
      expect(feed).toHaveTextContent("Citation flagged");
      expect(feed).toHaveTextContent("Done");
    });
  });

  it("shows the dev tools dock only after the toggle is clicked", async () => {
    mockStreamingFetch();
    render(<ChatWorkspace />);
    submitQuery("Compare attention-efficiency approaches.");
    await screen.findByTestId("pipeline-trace-feed");

    expect(screen.queryByTestId("dev-tools-dock")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /dev tools/i }));

    const dock = await screen.findByTestId("dev-tools-dock");
    await waitFor(() => {
      expect(dock).toHaveTextContent("Attention Is All You Need");
    });

    fireEvent.click(screen.getByRole("button", { name: /^retrieval/i }));
    await waitFor(() => {
      expect(dock).toHaveTextContent("HYBRID");
    });
  });

  it("keeps prior exchanges visible when a follow-up question is asked", async () => {
    mockStreamingFetch();
    render(<ChatWorkspace />);

    submitQuery("What is self-attention?");
    await waitFor(() => expect(screen.getAllByTestId("exchange")).toHaveLength(1));

    // Wait for the first exchange to actually finish (not just for its last SSE
    // byte to arrive) before sending a follow-up: the reveal-buffer fix keeps
    // `isStreaming` true until the answer text has finished animating in, so a
    // second submit while that's still in flight would be a no-op — matching
    // real chat UIs that block sending until the previous answer is done.
    await screen.findByTestId("final-confidence");

    submitQuery("How does it scale with sequence length?");
    await waitFor(() => expect(screen.getAllByTestId("exchange")).toHaveLength(2));

    // Match on the question text itself rather than a specific bubble markup.
    const [firstExchange, secondExchange] = screen.getAllByTestId("exchange");
    expect(within(firstExchange).getByText(/What is self-attention\?/)).toBeInTheDocument();
    expect(
      within(secondExchange).getByText(/How does it scale with sequence length\?/),
    ).toBeInTheDocument();

    const rail = screen.getByTestId("session-rail");
    expect(within(rail).getByText("What is self-attention?")).toBeInTheDocument();
    expect(
      within(rail).getByText("How does it scale with sequence length?"),
    ).toBeInTheDocument();
  });

  it("disables the input and offers a handover once the session limit is reached", async () => {
    mockStreamingFetch();
    render(<ChatWorkspace />);

    // MAX_CONTEXT_TOKENS_PER_SESSION is 4200 and the fixture's `done` event
    // reports context_tokens: 700 per exchange, so 6 exchanges in sequence
    // exactly reaches the budget — waiting for each to fully complete before
    // asking the next.
    for (let i = 0; i < 6; i++) {
      submitQuery(`Question number ${i}`);
      await waitFor(() =>
        expect(screen.getAllByTestId("final-confidence")).toHaveLength(i + 1),
      );
    }

    const input = await screen.findByRole("textbox", { name: /research question/i });
    expect(input).toBeDisabled();
    expect(screen.getByTestId("start-new-session")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("start-new-session"));

    // Thread clears and the input re-enables for the new session.
    await waitFor(() => expect(screen.queryAllByTestId("exchange")).toHaveLength(0));
    expect(screen.getByRole("textbox", { name: /research question/i })).not.toBeDisabled();

    // The prior session shows up in the rail, tagged as a handover.
    const rail = screen.getByTestId("session-rail");
    expect(within(rail).getByText(/handed over/i)).toBeInTheDocument();
  });

  it("shows an uploaded file in the rail as processing, then ready", async () => {
    let accepted = false;
    vi.spyOn(global, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/v1/uploads") && method === "POST") {
        accepted = true;
        return new Response(
          JSON.stringify({ paper_id: 42, filename: "my-paper.pdf", upload_status: "processing" }),
          { status: 202, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.endsWith("/api/v1/uploads") && method === "GET") {
        const items = accepted
          ? [
              {
                paper_id: 42,
                filename: "my-paper.pdf",
                upload_status: "ready",
                status_detail: null,
                uploaded_at: "2026-09-03T00:00:00Z",
                expires_at: "2026-09-04T00:00:00Z",
              },
            ]
          : [];
        return new Response(JSON.stringify({ items }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      throw new Error(`Unexpected fetch in this test: ${method} ${url}`);
    });

    render(<ChatWorkspace />);

    const fileInput = document.querySelector('input[type="file"]');
    expect(fileInput).not.toBeNull();

    const file = new File(["%PDF-1.4 test"], "my-paper.pdf", {
      type: "application/pdf",
    });
    Object.defineProperty(fileInput as HTMLInputElement, "files", {
      value: [file],
    });
    fireEvent.change(fileInput as HTMLInputElement);

    const rail = screen.getByTestId("session-rail");
    await waitFor(() => expect(within(rail).getByText("my-paper.pdf")).toBeInTheDocument());
    expect(within(rail).getByText(/processing/i)).toBeInTheDocument();

    // The component polls GET /api/v1/uploads (1.5s interval) until the real backend
    // reports it's left "processing" — this waits out one real poll tick.
    await waitFor(
      () => expect(within(rail).getByText(/^ready$/i)).toBeInTheDocument(),
      { timeout: 3000 },
    );
  });
});
