import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { UsageDashboard } from "@/components/UsageDashboard";

const { getUsageMock } = vi.hoisted(() => ({ getUsageMock: vi.fn() }));

vi.mock("@/lib/api", () => ({
  getUsage: (...args: unknown[]) => getUsageMock(...args),
}));

afterEach(() => {
  vi.clearAllMocks();
});

describe("UsageDashboard", () => {
  it("renders real figures from a mocked GET /api/v1/usage response", async () => {
    getUsageMock.mockResolvedValue({
      documents_indexed: 6,
      documents_by_status: { seeded: 6 },
      queries_last_24h: 12,
      queries_last_7d: 84,
      queries_by_route: { RAG: 50, SQL: 20, HYBRID: 10, CLARIFY: 4 },
      avg_confidence_last_7d: 0.81,
      open_escalations: 2,
      resolved_escalations: 9,
    });

    render(<UsageDashboard />);

    expect(await screen.findByText("12")).toBeInTheDocument();
    expect(screen.getByText("84")).toBeInTheDocument();
    expect(screen.getByText("81%")).toBeInTheDocument();
    expect(screen.getByText("50")).toBeInTheDocument();
    expect(screen.getAllByText("6").length).toBeGreaterThan(0);
  });

  it("shows a real zero/empty state for a workspace with no activity", async () => {
    getUsageMock.mockResolvedValue({
      documents_indexed: 0,
      documents_by_status: {},
      queries_last_24h: 0,
      queries_last_7d: 0,
      queries_by_route: {},
      avg_confidence_last_7d: null,
      open_escalations: 0,
      resolved_escalations: 0,
    });

    render(<UsageDashboard />);

    expect(await screen.findByText("Documents indexed")).toBeInTheDocument();
    expect(screen.getAllByText("0").length).toBeGreaterThan(0);
    expect(screen.getAllByText("No data yet.").length).toBeGreaterThan(0);
  });

  it("shows an error when the API is unreachable", async () => {
    getUsageMock.mockRejectedValue(new Error("network error"));
    render(<UsageDashboard />);
    expect(await screen.findByText(/could not reach the researchhub api/i)).toBeInTheDocument();
  });
});
