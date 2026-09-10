"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  BookOpen,
  ChevronLeft,
  ChevronRight,
  LayoutGrid,
  List,
  Search,
  Upload,
} from "lucide-react";
import { AuthGate } from "@/components/AuthGate";
import { ApiError, getPapers } from "@/lib/api";
import type { Paper, PaperFilters } from "@/lib/types";

const PAGE_SIZE = 12;

const EMPTY_FILTERS: PaperFilters = {
  year: undefined,
  venue: "",
  author: "",
  keyword: "",
  page: 1,
  page_size: PAGE_SIZE,
};

type ViewMode = "grid" | "list";

function PaperMeta({ paper }: { paper: Paper }) {
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 font-[family-name:var(--font-mono)] text-[11px] text-ink-faint">
      <span className="truncate">{paper.publication_venue}</span>
      <span>&middot;</span>
      <span>{paper.publication_year}</span>
      <span>&middot;</span>
      <span>{paper.citation_count} citations</span>
    </div>
  );
}

function KeywordChips({ keywords }: { keywords: string[] }) {
  if (keywords.length === 0) return null;
  const shown = keywords.slice(0, 3);
  const rest = keywords.length - shown.length;
  return (
    <div className="flex flex-wrap gap-1.5">
      {shown.map((kw) => (
        <span
          key={kw}
          className="rounded-full border border-border bg-surface-2 px-2 py-0.5 font-[family-name:var(--font-mono)] text-[10px] text-ink-faint"
        >
          {kw}
        </span>
      ))}
      {rest > 0 && (
        <span className="rounded-full border border-border px-2 py-0.5 font-[family-name:var(--font-mono)] text-[10px] text-ink-faint">
          +{rest}
        </span>
      )}
    </div>
  );
}

/**
 * Documents / knowledge-base browser (specs/004-graphite-workspace-redesign
 * "right panel screens" parity pass) — the corpus-browsing counterpart of the
 * mockup's Knowledge page. Uploading stays honestly scoped to where it's real:
 * uploads are session-scoped to a chat (specs/002-user-paper-upload), not a
 * standalone corpus-wide ingestion endpoint, so "Add files" here links to
 * /ask (AttachTray) rather than faking an upload control on this page.
 */
export default function PapersPage() {
  const [filters, setFilters] = useState<PaperFilters>(EMPTY_FILTERS);
  const [pendingFilters, setPendingFilters] =
    useState<PaperFilters>(EMPTY_FILTERS);
  const [papers, setPapers] = useState<Paper[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<ViewMode>("grid");

  useEffect(() => {
    let cancelled = false;
    // Resetting loading/error synchronously when `filters` changes is the
    // standard data-fetching effect pattern (react.dev/learn/synchronizing-with-effects#fetching-data);
    // this lint rule's cascading-render concern targets deriving state from
    // props, not kicking off a request.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true);
    setError(null);

    getPapers(filters)
      .then((res) => {
        if (cancelled) return;
        setPapers(res.items);
        setTotal(res.total);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const message =
          err instanceof ApiError
            ? err.message
            : "Could not reach the ResearchHub API. Is the backend running?";
        setError(message);
        setPapers([]);
        setTotal(0);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [filters]);

  function applyFilters(e: React.FormEvent) {
    e.preventDefault();
    setFilters({ ...pendingFilters, page: 1 });
  }

  function goToPage(page: number) {
    setFilters((prev) => ({ ...prev, page }));
  }

  const page = filters.page ?? 1;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const filtersActive =
    Boolean(pendingFilters.year) || Boolean(pendingFilters.venue) || Boolean(pendingFilters.author);

  return (
    <AuthGate>
      <div className="flex flex-col gap-6">
        <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <span className="font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-[0.2em] text-accent">
              Knowledge
            </span>
            <h1 className="font-[family-name:var(--font-display)] text-4xl font-bold tracking-tight text-ink sm:text-5xl">
              Documents
            </h1>
            <p className="mt-1 text-sm text-ink-soft">
              Browse the ingested corpus. Filter by year, venue, author, or keyword.
            </p>
          </div>
          <Link
            href="/ask"
            className="flex w-fit items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-accent-ink transition hover:opacity-90"
          >
            <Upload aria-hidden="true" className="h-4 w-4" />
            Add files
          </Link>
        </div>

        <form
          onSubmit={applyFilters}
          className="flex flex-col gap-3 rounded-xl border border-border bg-surface p-3"
        >
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex h-9 min-w-[220px] flex-1 items-center gap-2 rounded-lg border border-border-strong bg-surface-2 px-3">
              <Search aria-hidden="true" className="h-3.5 w-3.5 flex-none text-ink-faint" />
              <input
                type="text"
                value={pendingFilters.keyword ?? ""}
                onChange={(e) =>
                  setPendingFilters((prev) => ({ ...prev, keyword: e.target.value }))
                }
                placeholder="Search title, abstract, or keyword…"
                className="min-w-0 flex-1 bg-transparent text-sm text-ink outline-none placeholder:text-ink-faint"
              />
            </div>
            <input
              type="number"
              value={pendingFilters.year ?? ""}
              onChange={(e) =>
                setPendingFilters((prev) => ({
                  ...prev,
                  year: e.target.value ? Number(e.target.value) : undefined,
                }))
              }
              placeholder="Year"
              className="h-9 w-24 rounded-lg border border-border-strong bg-surface-2 px-3 text-sm text-ink outline-none placeholder:text-ink-faint focus:border-accent"
            />
            <input
              type="text"
              value={pendingFilters.venue ?? ""}
              onChange={(e) => setPendingFilters((prev) => ({ ...prev, venue: e.target.value }))}
              placeholder="Venue"
              className="h-9 w-36 rounded-lg border border-border-strong bg-surface-2 px-3 text-sm text-ink outline-none placeholder:text-ink-faint focus:border-accent"
            />
            <input
              type="text"
              value={pendingFilters.author ?? ""}
              onChange={(e) => setPendingFilters((prev) => ({ ...prev, author: e.target.value }))}
              placeholder="Author"
              className="h-9 w-36 rounded-lg border border-border-strong bg-surface-2 px-3 text-sm text-ink outline-none placeholder:text-ink-faint focus:border-accent"
            />
            <button
              type="submit"
              className="flex h-9 flex-none items-center rounded-lg bg-accent px-3.5 text-sm font-semibold text-accent-ink transition hover:opacity-90"
            >
              Apply
            </button>
            {(filtersActive || pendingFilters.keyword) && (
              <button
                type="button"
                onClick={() => {
                  setPendingFilters(EMPTY_FILTERS);
                  setFilters(EMPTY_FILTERS);
                }}
                className="flex h-9 flex-none items-center rounded-lg px-3 text-sm font-medium text-ink-faint transition-colors hover:text-ink"
              >
                Reset
              </button>
            )}
            <div className="flex-1" />
            <div className="flex flex-none items-center gap-0.5 rounded-lg border border-border-strong bg-surface-2 p-0.5">
              <button
                type="button"
                onClick={() => setView("grid")}
                aria-pressed={view === "grid"}
                aria-label="Grid view"
                className={`flex h-7 w-7 items-center justify-center rounded-md transition-colors ${
                  view === "grid" ? "bg-accent-soft text-accent" : "text-ink-faint hover:text-ink"
                }`}
              >
                <LayoutGrid aria-hidden="true" className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setView("list")}
                aria-pressed={view === "list"}
                aria-label="List view"
                className={`flex h-7 w-7 items-center justify-center rounded-md transition-colors ${
                  view === "list" ? "bg-accent-soft text-accent" : "text-ink-faint hover:text-ink"
                }`}
              >
                <List aria-hidden="true" className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </form>

        {error && (
          <div role="alert" className="rounded-xl border border-bad bg-bad-soft p-4 text-sm text-bad">
            <p className="font-medium">Couldn&apos;t load papers</p>
            <p className="mt-1">{error}</p>
          </div>
        )}

        {!error && loading && <p className="text-sm text-ink-faint">Loading papers…</p>}

        {!error && !loading && papers.length === 0 && (
          <div className="flex flex-col items-center gap-3 rounded-xl border border-border bg-surface p-10 text-center">
            <Search aria-hidden="true" className="h-6 w-6 text-ink-faint" />
            <p className="text-sm text-ink-soft">No documents match those filters.</p>
          </div>
        )}

        {!error && papers.length > 0 && (
          <>
            {view === "grid" ? (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {papers.map((paper) => (
                  <Link
                    key={paper.paper_id}
                    href={`/papers/${paper.paper_id}`}
                    className="group flex flex-col gap-3 rounded-xl border border-border bg-surface p-4 transition-colors hover:border-border-strong hover:bg-surface-2"
                  >
                    <div className="flex items-start gap-3">
                      <span className="flex h-9 w-9 flex-none items-center justify-center rounded-lg bg-accent-soft text-accent">
                        <BookOpen aria-hidden="true" className="h-4 w-4" />
                      </span>
                      <h2 className="line-clamp-2 font-[family-name:var(--font-display)] text-base font-bold text-ink group-hover:text-accent">
                        {paper.title}
                      </h2>
                    </div>
                    <p className="line-clamp-2 text-sm text-ink-soft">{paper.abstract}</p>
                    <PaperMeta paper={paper} />
                    <KeywordChips keywords={paper.keywords} />
                  </Link>
                ))}
              </div>
            ) : (
              <div className="overflow-hidden rounded-xl border border-border bg-surface">
                {papers.map((paper, i) => (
                  <Link
                    key={paper.paper_id}
                    href={`/papers/${paper.paper_id}`}
                    className={`flex items-center gap-3 px-4 py-3 transition-colors hover:bg-surface-2 ${
                      i > 0 ? "border-t border-border" : ""
                    }`}
                  >
                    <span className="flex h-8 w-8 flex-none items-center justify-center rounded-lg bg-accent-soft text-accent">
                      <BookOpen aria-hidden="true" className="h-4 w-4" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium text-ink">{paper.title}</p>
                      <PaperMeta paper={paper} />
                    </div>
                    <ChevronRight aria-hidden="true" className="h-4 w-4 flex-none text-ink-faint" />
                  </Link>
                ))}
              </div>
            )}

            <div className="flex items-center justify-between text-sm">
              <span className="text-ink-faint">
                Page {page} of {totalPages} &middot; {total} documents
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => goToPage(page - 1)}
                  className="flex items-center gap-1 rounded-lg border border-border-strong px-3 py-1.5 text-sm font-medium text-ink-soft transition-colors hover:bg-surface-2 hover:text-ink disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent"
                >
                  <ChevronLeft aria-hidden="true" className="h-3.5 w-3.5" />
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => goToPage(page + 1)}
                  className="flex items-center gap-1 rounded-lg border border-border-strong px-3 py-1.5 text-sm font-medium text-ink-soft transition-colors hover:bg-surface-2 hover:text-ink disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent"
                >
                  Next
                  <ChevronRight aria-hidden="true" className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </AuthGate>
  );
}
