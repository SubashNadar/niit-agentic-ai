import { describe, expect, it } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { DevToolsDock } from "@/components/DevToolsDock";
import type { GuardrailResult, Source } from "@/lib/types";

const sources: Source[] = [{ paper_id: 1, title: "Attention Is All You Need", score: 0.91 }];
const guardrails: GuardrailResult[] = [
  { name: "citation_grounding", passed: true, detail: "0/2 unverified" },
  { name: "No funding speculation", passed: false, detail: "violated the rule" },
];

function renderDock(overrides: Partial<React.ComponentProps<typeof DevToolsDock>> = {}) {
  return render(
    <DevToolsDock
      route="HYBRID"
      confidence={0.82}
      candidatePapers={14}
      sources={sources}
      guardrails={guardrails}
      tokensUsed={1200}
      tokenBudget={4200}
      exchangeCount={2}
      sourceCount={1}
      uploadCount={0}
      {...overrides}
    />,
  );
}

describe("DevToolsDock", () => {
  it("defaults to the Sources tab and shows the retrieved sources", () => {
    renderDock();
    const panel = screen.getByTestId("dock-panel");
    expect(within(panel).getByText("Attention Is All You Need")).toBeInTheDocument();
  });

  it("switches to the Retrieval tab and shows route/confidence/candidates", () => {
    renderDock();
    fireEvent.click(screen.getByRole("button", { name: /^retrieval/i }));
    const panel = screen.getByTestId("dock-panel");
    expect(within(panel).getByText("HYBRID")).toBeInTheDocument();
    expect(within(panel).getByText("0.82")).toBeInTheDocument();
    expect(within(panel).getByText("14")).toBeInTheDocument();
  });

  it("switches to the Context tab and shows token/exchange figures", () => {
    renderDock();
    fireEvent.click(screen.getByRole("button", { name: /^context/i }));
    const panel = screen.getByTestId("dock-panel");
    expect(within(panel).getByText("1,200 / 4,200")).toBeInTheDocument();
  });

  it("switches to the Guards tab and shows both built-in and user-Guard results", () => {
    renderDock();
    fireEvent.click(screen.getByRole("button", { name: /^guards/i }));
    const panel = screen.getByTestId("dock-panel");
    expect(within(panel).getByText("citation_grounding")).toBeInTheDocument();
    expect(within(panel).getByText("No funding speculation")).toBeInTheDocument();
    expect(within(panel).getByText("violated the rule")).toBeInTheDocument();
  });

  it("collapses and re-expands via the collapse button", () => {
    renderDock();
    expect(screen.getByTestId("dock-panel")).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText(/collapse dev tools/i));
    expect(screen.queryByTestId("dock-panel")).not.toBeInTheDocument();

    fireEvent.click(screen.getByLabelText(/expand dev tools/i));
    expect(screen.getByTestId("dock-panel")).toBeInTheDocument();
  });

  it("resizes when the drag handle is dragged", () => {
    renderDock();
    const panel = screen.getByTestId("dock-panel");
    const initialHeight = panel.style.height;

    const handle = screen.getByTestId("dock-resize-handle");
    fireEvent.mouseDown(handle, { clientY: 300 });
    fireEvent.mouseMove(window, { clientY: 200 });
    fireEvent.mouseUp(window);

    expect(screen.getByTestId("dock-panel").style.height).not.toBe(initialHeight);
  });
});
