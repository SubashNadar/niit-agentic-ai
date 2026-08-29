"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ApiError, getPaper } from "@/lib/api";
import type { PaperDetail } from "@/lib/types";

export default function PaperDetailPage() {
  const params = useParams<{ paperId: string }>();
  const paperId = Number(params.paperId);
  const invalidId = Number.isNaN(paperId);

  const [paper, setPaper] = useState<PaperDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);

  useEffect(() => {
    // The invalid-id case is derived straight from the route param at
    // render time below, not fetched, so this effect only ever runs for a
    // real numeric id.
    if (invalidId) return;

    let cancelled = false;
    // Standard data-fetching effect pattern (react.dev/learn/synchronizing-with-effects#fetching-data):
    // reset loading/error before kicking off the request for this id.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true);
    setFetchError(null);

    getPaper(paperId)
      .then((res) => {
        if (!cancelled) setPaper(res);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const message =
          err instanceof ApiError
            ? err.message
            : "Could not reach the ResearchHub API. Is the backend running?";
        setFetchError(message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [paperId, invalidId]);

  const error = invalidId ? "Invalid paper id." : fetchError;

  return (
    <div className="flex flex-col gap-6">
      <Link
        href="/papers"
        className="w-fit text-sm font-medium text-indigo-600 hover:text-indigo-500 dark:text-indigo-400"
      >
        &larr; Back to papers
      </Link>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/50 dark:bg-red-950/40 dark:text-red-300"
        >
          <p className="font-medium">Couldn&apos;t load this paper</p>
          <p className="mt-1 text-red-600 dark:text-red-400">{error}</p>
        </div>
      )}

      {!error && loading && (
        <p className="text-sm text-slate-400 dark:text-slate-500">
          Loading paper...
        </p>
      )}

      {!error && !loading && paper && (
        <article className="flex flex-col gap-6">
          <header className="flex flex-col gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-50 sm:text-3xl">
              {paper.title}
            </h1>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-500 dark:text-slate-400">
              <span>{paper.publication_venue}</span>
              <span>&middot;</span>
              <span>{paper.publication_year}</span>
              <span>&middot;</span>
              <span>{paper.citation_count} citations</span>
              {paper.doi && (
                <>
                  <span>&middot;</span>
                  <span className="font-mono text-xs">DOI: {paper.doi}</span>
                </>
              )}
              {paper.arxiv_id && (
                <>
                  <span>&middot;</span>
                  <span className="font-mono text-xs">
                    arXiv: {paper.arxiv_id}
                  </span>
                </>
              )}
            </div>
            {paper.authors.length > 0 && (
              <p className="text-sm text-slate-600 dark:text-slate-300">
                {paper.authors
                  .map((a) =>
                    a.affiliation ? `${a.name} (${a.affiliation})` : a.name,
                  )
                  .join(", ")}
              </p>
            )}
          </header>

          {paper.keywords.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {paper.keywords.map((kw) => (
                <span
                  key={kw}
                  className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                >
                  {kw}
                </span>
              ))}
            </div>
          )}

          <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-800">
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400 dark:text-slate-500">
              Abstract
            </h2>
            <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-200">
              {paper.abstract}
            </p>
          </section>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <section className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
              <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400 dark:text-slate-500">
                Cites
              </h2>
              {paper.cited_papers.length > 0 ? (
                <ul className="flex flex-col gap-1 text-sm text-slate-600 dark:text-slate-300">
                  {paper.cited_papers.map((title) => (
                    <li key={title}>{title}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-slate-400 dark:text-slate-500">
                  None recorded.
                </p>
              )}
            </section>
            <section className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
              <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400 dark:text-slate-500">
                Cited by
              </h2>
              {paper.citing_papers.length > 0 ? (
                <ul className="flex flex-col gap-1 text-sm text-slate-600 dark:text-slate-300">
                  {paper.citing_papers.map((title) => (
                    <li key={title}>{title}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-slate-400 dark:text-slate-500">
                  None recorded.
                </p>
              )}
            </section>
          </div>
        </article>
      )}
    </div>
  );
}
