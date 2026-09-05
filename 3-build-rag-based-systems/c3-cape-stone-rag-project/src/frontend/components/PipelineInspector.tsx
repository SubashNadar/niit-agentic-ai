import type { Route, Source } from "@/lib/types";

interface GuardrailRow {
  label: string;
  ok: boolean;
}

/**
 * Persistent side panel carrying route confidence, sources, and per-citation
 * guardrail status continuously — design approach "D" from the "Show Your Work"
 * comparison. Kept behind a toggle (see ChatWorkspace's "Pipeline detail" button)
 * since it's more detail than most questions call for by default.
 */
export function PipelineInspector({
  route,
  confidence,
  candidatePapers,
  sources,
  guardrails,
}: {
  route: Route | null;
  confidence: number | null;
  candidatePapers: number | null;
  sources: Source[];
  guardrails: GuardrailRow[];
}) {
  return (
    <aside
      data-testid="pipeline-inspector"
      className="flex h-fit flex-col gap-5 border-2 border-ink bg-surface-2 p-4 text-xs"
    >
      <div>
        <h4 className="mb-2 font-[family-name:var(--font-mono)] text-[10.5px] font-bold uppercase tracking-widest text-ink-faint">
          Pipeline
        </h4>
        <dl className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between border-b border-ink/20 py-1">
            <dt className="text-ink-faint">Route</dt>
            <dd className="font-[family-name:var(--font-mono)] font-medium text-ink">{route ?? "—"}</dd>
          </div>
          <div className="flex items-center justify-between border-b border-ink/20 py-1">
            <dt className="text-ink-faint">Confidence</dt>
            <dd className="font-[family-name:var(--font-mono)] font-medium text-ink">
              {confidence !== null ? confidence.toFixed(2) : "—"}
            </dd>
          </div>
          <div className="flex items-center justify-between py-1">
            <dt className="text-ink-faint">Candidates</dt>
            <dd className="font-[family-name:var(--font-mono)] font-medium text-ink">{candidatePapers ?? "—"}</dd>
          </div>
        </dl>
      </div>

      <div>
        <h4 className="mb-2 font-[family-name:var(--font-mono)] text-[10.5px] font-bold uppercase tracking-widest text-ink-faint">
          Sources
        </h4>
        {sources.length === 0 ? (
          <p className="text-ink-faint">—</p>
        ) : (
          <ul className="flex flex-col gap-1.5">
            {sources.map((s, i) => (
              <li key={`${s.paper_id}-${i}`} className="border-b border-ink/20 py-1 last:border-0">
                <p className="truncate font-[family-name:var(--font-display)] italic text-ink">{s.title}</p>
                <p className="font-[family-name:var(--font-mono)] text-[10.5px] text-ink-faint">
                  score {s.score.toFixed(2)}
                </p>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <h4 className="mb-2 font-[family-name:var(--font-mono)] text-[10.5px] font-bold uppercase tracking-widest text-ink-faint">
          Guardrails
        </h4>
        {guardrails.length === 0 ? (
          <p className="text-ink-faint">—</p>
        ) : (
          <ul className="flex flex-col gap-1.5">
            {guardrails.map((g, i) => (
              <li key={i} className="flex items-center gap-1.5">
                <span className={`h-1.5 w-1.5 flex-none ${g.ok ? "bg-good" : "bg-warn"}`} />
                <span className="truncate text-ink-soft">{g.label}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </aside>
  );
}
