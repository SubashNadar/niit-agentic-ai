import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { AppShell } from "@/components/AppShell";

const { getMockPathname, setMockPathname } = vi.hoisted(() => {
  let pathname = "/overview";
  return {
    getMockPathname: () => pathname,
    setMockPathname: (next: string) => {
      pathname = next;
    },
  };
});
vi.mock("next/navigation", () => ({
  usePathname: () => getMockPathname(),
}));

vi.mock("@/lib/api", () => ({
  API_BASE_URL: "http://localhost:8000",
  getPapers: vi.fn().mockResolvedValue({ items: [], total: 3 }),
}));

afterEach(() => {
  vi.restoreAllMocks();
  setMockPathname("/overview");
});

function mockHealthFetch() {
  return vi.spyOn(global, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ status: "ok", db: "ok" }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

describe("AppShell", () => {
  it("renders every nav item and marks the active section", async () => {
    mockHealthFetch();
    render(
      <AppShell>
        <div>page content</div>
      </AppShell>,
    );

    for (const label of ["Overview", "Documents", "Chats", "Skills", "Guards", "Usage", "Settings"]) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }

    const overviewLink = screen.getByRole("link", { name: /overview/i });
    expect(overviewLink).toHaveAttribute("aria-current", "page");

    const documentsLink = screen.getByRole("link", { name: /documents/i });
    expect(documentsLink).not.toHaveAttribute("aria-current");
  });

  it("keeps the shell mounted while switching the active section", async () => {
    mockHealthFetch();
    setMockPathname("/papers");
    const { rerender } = render(
      <AppShell>
        <div>page content</div>
      </AppShell>,
    );
    expect(screen.getByRole("link", { name: /documents/i })).toHaveAttribute(
      "aria-current",
      "page",
    );

    setMockPathname("/ask");
    rerender(
      <AppShell>
        <div>different content</div>
      </AppShell>,
    );

    expect(screen.getByRole("link", { name: /chats/i })).toHaveAttribute(
      "aria-current",
      "page",
    );
    // The shell itself (all nav items) is still present, not unmounted.
    expect(screen.getByText("Skills")).toBeInTheDocument();
    expect(screen.getByText("different content")).toBeInTheDocument();
  });

  it("renders a minimal brand-only bar with no sidebar on the login path", () => {
    mockHealthFetch();
    setMockPathname("/login");
    render(
      <AppShell>
        <div>login content</div>
      </AppShell>,
    );

    expect(screen.queryByText("Documents")).not.toBeInTheDocument();
    expect(screen.queryByText("Skills")).not.toBeInTheDocument();
    expect(screen.getByText("login content")).toBeInTheDocument();
  });
});
