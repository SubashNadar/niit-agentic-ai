import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { SkillsPanel } from "@/components/SkillsPanel";

const { authState, getSkillsMock, createSkillMock, updateSkillMock, deleteSkillMock } =
  vi.hoisted(() => ({
    authState: { isAuthenticated: true },
    getSkillsMock: vi.fn(),
    createSkillMock: vi.fn(),
    updateSkillMock: vi.fn(),
    deleteSkillMock: vi.fn(),
  }));

vi.mock("@/lib/use-optional-auth0", () => ({
  useOptionalAuth0: () => ({
    isAuthenticated: authState.isAuthenticated,
    getAccessTokenSilently: async () => "fake-token",
  }),
}));

vi.mock("@/lib/api", () => ({
  getSkills: (...args: unknown[]) => getSkillsMock(...args),
  createSkill: (...args: unknown[]) => createSkillMock(...args),
  updateSkill: (...args: unknown[]) => updateSkillMock(...args),
  deleteSkill: (...args: unknown[]) => deleteSkillMock(...args),
}));

afterEach(() => {
  vi.clearAllMocks();
  authState.isAuthenticated = true;
});

describe("SkillsPanel", () => {
  it("shows a sign-in prompt when the user isn't authenticated", async () => {
    authState.isAuthenticated = false;
    render(<SkillsPanel />);
    expect(await screen.findByText(/sign in to create and manage/i)).toBeInTheDocument();
  });

  it("lists existing skills", async () => {
    getSkillsMock.mockResolvedValue({
      items: [
        {
          skill_id: "s1",
          name: "Bullets only",
          instructions: "Answer in bullet points.",
          enabled: true,
          usage_count: 0,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: null,
        },
      ],
    });
    render(<SkillsPanel />);
    expect(await screen.findByText("Bullets only")).toBeInTheDocument();
    expect(screen.getByText("Answer in bullet points.")).toBeInTheDocument();
  });

  it("creates a new skill via the form", async () => {
    getSkillsMock.mockResolvedValue({ items: [] });
    createSkillMock.mockResolvedValue({
      skill_id: "s2",
      name: "Terse answers",
      instructions: "Be concise.",
      enabled: true,
      usage_count: 0,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: null,
    });
    render(<SkillsPanel />);

    fireEvent.click(await screen.findByRole("button", { name: /new skill/i }));
    fireEvent.change(screen.getByLabelText(/^name$/i), { target: { value: "Terse answers" } });
    fireEvent.change(screen.getByLabelText(/instructions/i), {
      target: { value: "Be concise." },
    });
    fireEvent.click(screen.getByRole("button", { name: /create skill/i }));

    await waitFor(() => {
      expect(createSkillMock).toHaveBeenCalledWith("fake-token", {
        name: "Terse answers",
        instructions: "Be concise.",
      });
    });
    expect(await screen.findByText("Terse answers")).toBeInTheDocument();
  });

  it("toggles a skill's enabled state", async () => {
    getSkillsMock.mockResolvedValue({
      items: [
        {
          skill_id: "s1",
          name: "Bullets only",
          instructions: "Answer in bullet points.",
          enabled: true,
          usage_count: 0,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: null,
        },
      ],
    });
    updateSkillMock.mockResolvedValue({
      skill_id: "s1",
      name: "Bullets only",
      instructions: "Answer in bullet points.",
      enabled: false,
      usage_count: 0,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-02T00:00:00Z",
    });
    render(<SkillsPanel />);

    fireEvent.click(await screen.findByRole("button", { name: /enabled/i }));

    await waitFor(() => {
      expect(updateSkillMock).toHaveBeenCalledWith("fake-token", "s1", { enabled: false });
    });
    expect(await screen.findByRole("button", { name: /disabled/i })).toBeInTheDocument();
  });

  it("deletes a skill", async () => {
    getSkillsMock.mockResolvedValue({
      items: [
        {
          skill_id: "s1",
          name: "Bullets only",
          instructions: "Answer in bullet points.",
          enabled: true,
          usage_count: 0,
          created_at: "2026-01-01T00:00:00Z",
          updated_at: null,
        },
      ],
    });
    deleteSkillMock.mockResolvedValue(undefined);
    render(<SkillsPanel />);

    fireEvent.click(await screen.findByRole("button", { name: /delete bullets only/i }));

    await waitFor(() => {
      expect(deleteSkillMock).toHaveBeenCalledWith("fake-token", "s1");
    });
    await waitFor(() => {
      expect(screen.queryByText("Bullets only")).not.toBeInTheDocument();
    });
  });
});
