"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AuthGate } from "@/components/AuthGate";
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
    <AuthGate>
      <div className="flex flex-col gap-6">
      <Link
        href="/papers"
        className="w-fit text-sm font-medium text-accent hover:opacity-80"
      >
        &larr; Back to papers
      </Link>

      {error && (
        <div
          role="alert"
          className="border-2 border-bad bg-bad-soft p-4 text-sm text-bad"
        >
          <p className="font-medium">Couldn&apos;t load this paper</p>
          <p className="mt-1 text-bad">{error}</p>
        </div>
      )}

      {!error && loading && (
        <p className="text-sm text-ink-faint">
          Loading paper...
        </p>
      )}

      {!error && !loading && paper && (
        <article className="flex flex-col gap-6">
          <header className="flex flex-col gap-2">
            <h1 className="font-[family-name:var(--font-display)] text-3xl font-black italic tracking-tight text-ink sm:text-4xl">
              {paper.title}
            </h1>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-soft">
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
              {paper.external_metadata?.citation_count != null && (
                <>
                  <span>&middot;</span>
                  <span>
                    {paper.external_metadata.url ? (
                      <a
                        href={paper.external_metadata.url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-accent hover:opacity-80"
                      >
                        {paper.external_metadata.citation_count} citations on
                        Semantic Scholar
                      </a>
                    ) : (
                      `${paper.external_metadata.citation_count} citations on Semantic Scholar`
                    )}
                  </span>
                </>
              )}
            </div>
            {paper.authors.length > 0 && (
              <p className="text-sm text-ink-soft">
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
                  className="border border-ink px-3 py-1 font-[family-name:var(--font-mono)] text-xs font-medium uppercase tracking-wide text-ink-soft"
                >
                  {kw}
                </span>
              ))}
            </div>
          )}

          <section className="border-l-4 border-ink bg-surface p-5">
            <h2 className="mb-2 font-[family-name:var(--font-mono)] text-xs font-bold uppercase tracking-widest text-ink-faint">
              Abstract
            </h2>
            <p className="text-sm leading-relaxed text-ink-soft">
              {paper.abstract}
            </p>
          </section>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <section className="rounded-none border-2 border-ink bg-surface p-4">
              <h2 className="mb-2 font-[family-name:var(--font-mono)] text-xs font-bold uppercase tracking-widest text-ink-faint">
                Cites
              </h2>
              {paper.cited_papers.length > 0 ? (
                <ul className="flex flex-col gap-1 text-sm text-ink-soft">
                  {paper.cited_papers.map((cited) => (
                    <li key={cited.paper_id}>{cited.title}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-ink-faint">
                  None recorded.
                </p>
              )}
            </section>
            <section className="rounded-none border-2 border-ink bg-surface p-4">
              <h2 className="mb-2 font-[family-name:var(--font-mono)] text-xs font-bold uppercase tracking-widest text-ink-faint">
                Cited by
              </h2>
              {paper.citing_papers.length > 0 ? (
                <ul className="flex flex-col gap-1 text-sm text-ink-soft">
                  {paper.citing_papers.map((citing) => (
                    <li key={citing.paper_id}>{citing.title}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-ink-faint">
                  None recorded.
                </p>
              )}
            </section>
          </div>
        </article>
      )}
      </div>
    </AuthGate>
  );
}
