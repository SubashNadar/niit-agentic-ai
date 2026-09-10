import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { GuardsPanel } from "@/components/GuardsPanel";

const { authState, getGuardsMock, createGuardMock, updateGuardMock, deleteGuardMock } =
  vi.hoisted(() => ({
    authState: { isAuthenticated: true },
    getGuardsMock: vi.fn(),
    createGuardMock: vi.fn(),
    updateGuardMock: vi.fn(),
    deleteGuardMock: vi.fn(),
  }));

vi.mock("@/lib/use-optional-auth0", () => ({
  useOptionalAuth0: () => ({
    isAuthenticated: authState.isAuthenticated,
    getAccessTokenSilently: async () => "fake-token",
  }),
}));

vi.mock("@/lib/api", () => ({
  getGuards: (...args: unknown[]) => getGuardsMock(...args),
  createGuard: (...args: unknown[]) => createGuardMock(...args),
  updateGuard: (...args: unknown[]) => updateGuardMock(...args),
  deleteGuard: (...args: unknown[]) => deleteGuardMock(...args),
}));

afterEach(() => {
  vi.clearAllMocks();
  authState.isAuthenticated = true;
});

describe("GuardsPanel", () => {
  it("shows a sign-in prompt when the user isn't authenticated", async () => {
    authState.isAuthenticated = false;
    render(<GuardsPanel />);
    expect(await screen.findByText(/sign in to create and manage/i)).toBeInTheDocument();
  });

  it("lists existing guards with their behavior", async () => {
    getGuardsMock.mockResolvedValue({
      items: [
        {
          guard_id: "g1",
          name: "No funding speculation",
          rule: "Never speculate about a paper's funding source.",
          behavior: "refuse",
          enabled: true,
          usage_count: 0,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: null,
        },
      ],
    });
    render(<GuardsPanel />);
    expect(await screen.findByText("No funding speculation")).toBeInTheDocument();
    expect(screen.getByText("refuse")).toBeInTheDocument();
  });

  it("creates a new guard via the form, defaulting to refuse behavior", async () => {
    getGuardsMock.mockResolvedValue({ items: [] });
    createGuardMock.mockResolvedValue({
      guard_id: "g2",
      name: "Stay on topic",
      rule: "Never discuss unrelated topics.",
      behavior: "refuse",
      enabled: true,
      usage_count: 0,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: null,
    });
    render(<GuardsPanel />);

    fireEvent.click(await screen.findByRole("button", { name: /new guard/i }));
    fireEvent.change(screen.getByLabelText(/^name$/i), { target: { value: "Stay on topic" } });
    fireEvent.change(screen.getByLabelText(/^rule$/i), {
      target: { value: "Never discuss unrelated topics." },
    });
    fireEvent.click(screen.getByRole("button", { name: /create guard/i }));

    await waitFor(() => {
      expect(createGuardMock).toHaveBeenCalledWith("fake-token", {
        name: "Stay on topic",
        rule: "Never discuss unrelated topics.",
        behavior: "refuse",
      });
    });
    expect(await screen.findByText("Stay on topic")).toBeInTheDocument();
  });

  it("switches behavior to warn before creating", async () => {
    getGuardsMock.mockResolvedValue({ items: [] });
    createGuardMock.mockResolvedValue({
      guard_id: "g3",
      name: "Soft rule",
      rule: "Prefer citing recent papers.",
      behavior: "warn",
      enabled: true,
      usage_count: 0,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: null,
    });
    render(<GuardsPanel />);

    fireEvent.click(await screen.findByRole("button", { name: /new guard/i }));
    fireEvent.change(screen.getByLabelText(/^name$/i), { target: { value: "Soft rule" } });
    fireEvent.change(screen.getByLabelText(/^rule$/i), {
      target: { value: "Prefer citing recent papers." },
    });
    fireEvent.click(screen.getByRole("button", { name: "warn" }));
    fireEvent.click(screen.getByRole("button", { name: /create guard/i }));

    await waitFor(() => {
      expect(createGuardMock).toHaveBeenCalledWith(
        "fake-token",
        expect.objectContaining({ behavior: "warn" }),
      );
    });
  });

  it("toggles a guard's enabled state", async () => {
    getGuardsMock.mockResolvedValue({
      items: [
        {
          guard_id: "g1",
          name: "No funding speculation",
          rule: "Never speculate.",
          behavior: "refuse",
          enabled: true,
          usage_count: 0,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: null,
        },
      ],
    });
    updateGuardMock.mockResolvedValue({
      guard_id: "g1",
      name: "No funding speculation",
      rule: "Never speculate.",
      behavior: "refuse",
      enabled: false,
      usage_count: 0,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-02T00:00:00Z",
    });
    render(<GuardsPanel />);

    fireEvent.click(await screen.findByRole("button", { name: /enabled/i }));

    await waitFor(() => {
      expect(updateGuardMock).toHaveBeenCalledWith("fake-token", "g1", { enabled: false });
    });
    expect(await screen.findByRole("button", { name: /disabled/i })).toBeInTheDocument();
  });

  it("deletes a guard", async () => {
    getGuardsMock.mockResolvedValue({
      items: [
        {
          guard_id: "g1",
          name: "No funding speculation",
          rule: "Never speculate.",
          behavior: "refuse",
          enabled: true,
          usage_count: 0,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: null,
        },
      ],
    });
    deleteGuardMock.mockResolvedValue(undefined);
    render(<GuardsPanel />);

    fireEvent.click(await screen.findByRole("button", { name: /delete no funding speculation/i }));

    await waitFor(() => {
      expect(deleteGuardMock).toHaveBeenCalledWith("fake-token", "g1");
    });
    await waitFor(() => {
      expect(screen.queryByText("No funding speculation")).not.toBeInTheDocument();
    });
  });
});
