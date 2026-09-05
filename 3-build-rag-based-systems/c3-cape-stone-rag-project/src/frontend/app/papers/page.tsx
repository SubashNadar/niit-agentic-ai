"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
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

export default function PapersPage() {
  const [filters, setFilters] = useState<PaperFilters>(EMPTY_FILTERS);
  const [pendingFilters, setPendingFilters] =
    useState<PaperFilters>(EMPTY_FILTERS);
  const [papers, setPapers] = useState<Paper[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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

  return (
    <AuthGate>
      <div className="flex flex-col gap-6">
      <div className="border-b-4 border-ink pb-6">
        <span className="font-[family-name:var(--font-mono)] text-[11px] uppercase tracking-[0.2em] text-accent">
          The corpus index
        </span>
        <h1 className="font-[family-name:var(--font-display)] text-4xl font-black italic tracking-tight text-ink sm:text-5xl">
          Browse papers
        </h1>
        <p className="mt-1 text-sm text-ink-soft">
          Filter the ingested corpus by year, venue, author, or keyword.
        </p>
      </div>

      <form
        onSubmit={applyFilters}
        className="grid grid-cols-2 gap-3 border-2 border-ink bg-surface p-4 sm:grid-cols-4"
      >
        <label className="flex flex-col gap-1 text-xs font-medium text-ink-faint">
          Year
          <input
            type="number"
            value={pendingFilters.year ?? ""}
            onChange={(e) =>
              setPendingFilters((prev) => ({
                ...prev,
                year: e.target.value ? Number(e.target.value) : undefined,
              }))
            }
            className="rounded-none border border-ink bg-surface px-2 py-1.5 text-sm text-ink outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-ink-faint">
          Venue
          <input
            type="text"
            value={pendingFilters.venue ?? ""}
            onChange={(e) =>
              setPendingFilters((prev) => ({ ...prev, venue: e.target.value }))
            }
            className="rounded-none border border-ink bg-surface px-2 py-1.5 text-sm text-ink outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-ink-faint">
          Author
          <input
            type="text"
            value={pendingFilters.author ?? ""}
            onChange={(e) =>
              setPendingFilters((prev) => ({
                ...prev,
                author: e.target.value,
              }))
            }
            className="rounded-none border border-ink bg-surface px-2 py-1.5 text-sm text-ink outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-ink-faint">
          Keyword
          <input
            type="text"
            value={pendingFilters.keyword ?? ""}
            onChange={(e) =>
              setPendingFilters((prev) => ({
                ...prev,
                keyword: e.target.value,
              }))
            }
            className="rounded-none border border-ink bg-surface px-2 py-1.5 text-sm text-ink outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
          />
        </label>
        <div className="col-span-2 flex items-end gap-2 sm:col-span-4">
          <button
            type="submit"
            className="border-2 border-accent bg-accent px-4 py-1.5 font-[family-name:var(--font-mono)] text-sm font-semibold uppercase tracking-wide text-accent-ink hover:bg-ink hover:border-ink"
          >
            Apply filters
          </button>
          <button
            type="button"
            onClick={() => {
              setPendingFilters(EMPTY_FILTERS);
              setFilters(EMPTY_FILTERS);
            }}
            className="border-2 border-transparent px-4 py-1.5 font-[family-name:var(--font-mono)] text-sm font-medium uppercase tracking-wide text-ink-soft hover:text-ink"
          >
            Reset
          </button>
        </div>
      </form>

      {error && (
        <div
          role="alert"
          className="border-2 border-bad bg-bad-soft p-4 text-sm text-bad"
        >
          <p className="font-medium">Couldn&apos;t load papers</p>
          <p className="mt-1 text-bad">{error}</p>
        </div>
      )}

      {!error && loading && (
        <p className="text-sm text-ink-faint">
          Loading papers...
        </p>
      )}

      {!error && !loading && papers.length === 0 && (
        <p className="text-sm text-ink-faint">
          No papers match those filters.
        </p>
      )}

      {!error && papers.length > 0 && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {papers.map((paper) => (
              <Link
                key={paper.paper_id}
                href={`/papers/${paper.paper_id}`}
                className="group flex flex-col gap-2 border-2 border-ink bg-surface p-4 transition-colors hover:bg-accent-soft"
              >
                <h2 className="font-[family-name:var(--font-display)] text-lg font-bold italic text-ink group-hover:text-accent">
                  {paper.title}
                </h2>
                <p className="line-clamp-2 text-sm text-ink-soft">
                  {paper.abstract}
                </p>
                <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-faint">
                  <span>{paper.publication_venue}</span>
                  <span>&middot;</span>
                  <span>{paper.publication_year}</span>
                  <span>&middot;</span>
                  <span>{paper.citation_count} citations</span>
                </div>
              </Link>
            ))}
          </div>

          <div className="flex items-center justify-between text-sm">
            <span className="text-ink-faint">
              Page {page} of {totalPages} &middot; {total} papers
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => goToPage(page - 1)}
                className="border-2 border-ink px-3 py-1 font-[family-name:var(--font-mono)] font-medium uppercase tracking-wide text-ink-soft hover:bg-ink hover:text-surface disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-ink-soft"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => goToPage(page + 1)}
                className="border-2 border-ink px-3 py-1 font-[family-name:var(--font-mono)] font-medium uppercase tracking-wide text-ink-soft hover:bg-ink hover:text-surface disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-ink-soft"
              >
                Next
              </button>
            </div>
          </div>
        </>
      )}
      </div>
    </AuthGate>
  );
}
