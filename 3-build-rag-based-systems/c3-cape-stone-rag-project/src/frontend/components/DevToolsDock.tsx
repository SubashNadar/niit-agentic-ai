"use client";

import { useRef, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import type { GuardrailResult, Route, Source } from "@/lib/types";

export type DockGuardrailRow = GuardrailResult;

interface DevToolsDockProps {
  route: Route | null;
  confidence: number | null;
  candidatePapers: number | null;
  sources: Source[];
  guardrails: DockGuardrailRow[];
  tokensUsed: number;
  tokenBudget: number;
  exchangeCount: number;
  sourceCount: number;
  uploadCount: number;
  /** Controlled tab, e.g. driven by a message's "Sources"/"Why this answer?"
   * button (ChatThread). Falls back to internal state when omitted. */
  activeTab?: DockTab;
  onTabChange?: (tab: DockTab) => void;
}

export type DockTab = "sources" | "retrieval" | "context" | "guards";

const TABS: { id: DockTab; label: string }[] = [
  { id: "sources", label: "Sources" },
  { id: "retrieval", label: "Retrieval" },
  { id: "context", label: "Context" },
  { id: "guards", label: "Guards" },
];

const MIN_HEIGHT = 120;
const MAX_HEIGHT = 480;
const DEFAULT_HEIGHT = 240;

/**
 * Resizable bottom dev-tools dock (specs/004-graphite-workspace-redesign FR-006),
 * replacing the former side-rail PipelineInspector placement in ChatWorkspace.
 * Reads the same per-exchange data the side rail read — this is a layout
 * change, not new backend data (plan.md's Summary).
 */
export function DevToolsDock(props: DevToolsDockProps) {
  const [internalTab, setInternalTab] = useState<DockTab>("sources");
  const tab = props.activeTab ?? internalTab;
  function setTab(next: DockTab) {
    setInternalTab(next);
    props.onTabChange?.(next);
  }
  const [collapsed, setCollapsed] = useState(false);
  const [height, setHeight] = useState(DEFAULT_HEIGHT);
  const dragState = useRef<{ startY: number; startHeight: number } | null>(null);
  const stopDragRef = useRef<() => void>(() => {});

  function onDragStart(e: React.MouseEvent) {
    dragState.current = { startY: e.clientY, startHeight: height };

    function onDragMove(moveEvent: MouseEvent) {
      if (!dragState.current) return;
      const delta = dragState.current.startY - moveEvent.clientY;
      const next = Math.min(
        MAX_HEIGHT,
        Math.max(MIN_HEIGHT, dragState.current.startHeight + delta),
      );
      setHeight(next);
    }
    function onDragEnd() {
      dragState.current = null;
      stopDragRef.current();
    }
    stopDragRef.current = () => {
      window.removeEventListener("mousemove", onDragMove);
      window.removeEventListener("mouseup", onDragEnd);
    };

    window.addEventListener("mousemove", onDragMove);
    window.addEventListener("mouseup", onDragEnd);
  }

  return (
    <div className="flex flex-none flex-col border-t border-border bg-surface" data-testid="dev-tools-dock">
      {!collapsed && (
        <div
          onMouseDown={onDragStart}
          className="h-1.5 flex-none cursor-row-resize hover:bg-accent/40"
          data-testid="dock-resize-handle"
        />
      )}

      <div className="flex flex-none items-center border-b border-border px-2">
        {TABS.map(({ id, label }) => (
          <button
            key={id}
            type="button"
            onClick={() => {
              setTab(id);
              setCollapsed(false);
            }}
            className={`h-9 px-3 text-xs font-medium transition-colors ${
              !collapsed && tab === id
                ? "border-b-2 border-accent text-ink"
                : "border-b-2 border-transparent text-ink-faint hover:text-ink-soft"
            }`}
          >
            {label}
            {id === "guards" && props.guardrails.length > 0 && (
              <span className="ml-1.5 font-[family-name:var(--font-mono)] text-[10px] text-ink-faint">
                {props.guardrails.filter((g) => !g.passed).length > 0
                  ? `${props.guardrails.filter((g) => !g.passed).length} flagged`
                  : props.guardrails.length}
              </span>
            )}
          </button>
        ))}
        <div className="flex-1" />
        <button
          type="button"
          onClick={() => setCollapsed((v) => !v)}
          aria-label={collapsed ? "Expand dev tools" : "Collapse dev tools"}
          className="flex h-9 w-9 items-center justify-center text-ink-faint hover:text-ink"
        >
          {collapsed ? (
            <ChevronUp aria-hidden="true" className="h-4 w-4" />
          ) : (
            <ChevronDown aria-hidden="true" className="h-4 w-4" />
          )}
        </button>
      </div>

      {!collapsed && (
        <div
          style={{ height }}
          className="overflow-y-auto p-4 text-xs"
          data-testid="dock-panel"
        >
          {tab === "sources" && <SourcesTab sources={props.sources} />}
          {tab === "retrieval" && (
            <RetrievalTab
              route={props.route}
              confidence={props.confidence}
              candidatePapers={props.candidatePapers}
            />
          )}
          {tab === "context" && (
            <ContextTab
              tokensUsed={props.tokensUsed}
              tokenBudget={props.tokenBudget}
              exchangeCount={props.exchangeCount}
              sourceCount={props.sourceCount}
              uploadCount={props.uploadCount}
            />
          )}
          {tab === "guards" && <GuardsTab guardrails={props.guardrails} />}
        </div>
      )}
    </div>
  );
}

function SourcesTab({ sources }: { sources: Source[] }) {
  if (sources.length === 0) return <p className="text-ink-faint">No sources yet.</p>;
  return (
    <ul className="flex flex-col gap-2">
      {sources.map((s, i) => (
        <li
          key={`${s.paper_id}-${i}`}
          className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3 py-2"
        >
          <span className="truncate text-ink">{s.title}</span>
          <span className="flex-none font-[family-name:var(--font-mono)] text-ink-faint">
            {Math.round(s.score * 100)}%
          </span>
        </li>
      ))}
    </ul>
  );
}

function RetrievalTab({
  route,
  confidence,
  candidatePapers,
}: {
  route: Route | null;
  confidence: number | null;
  candidatePapers: number | null;
}) {
  const rows: [string, string][] = [
    ["Route", route ?? "—"],
    ["Confidence", confidence !== null ? confidence.toFixed(2) : "—"],
    ["Candidate chunks", candidatePapers !== null ? String(candidatePapers) : "—"],
  ];
  return (
    <dl className="flex flex-col gap-1.5">
      {rows.map(([label, value]) => (
        <div key={label} className="flex items-center justify-between border-b border-border py-1.5">
          <dt className="text-ink-faint">{label}</dt>
          <dd className="font-[family-name:var(--font-mono)] font-medium text-ink">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function ContextTab({
  tokensUsed,
  tokenBudget,
  exchangeCount,
  sourceCount,
  uploadCount,
}: {
  tokensUsed: number;
  tokenBudget: number;
  exchangeCount: number;
  sourceCount: number;
  uploadCount: number;
}) {
  const percent = Math.min(100, Math.round((tokensUsed / tokenBudget) * 100));
  return (
    <div className="flex flex-col gap-3">
      <div>
        <div className="mb-1.5 flex items-baseline justify-between">
          <span className="text-ink-soft">Context used</span>
          <span className="font-[family-name:var(--font-mono)] font-medium text-ink">{percent}%</span>
        </div>
        <div className="h-1.5 rounded-full bg-surface-2">
          <div className="h-full rounded-full bg-accent" style={{ width: `${percent}%` }} />
        </div>
      </div>
      <dl className="flex flex-col gap-1.5">
        <div className="flex items-center justify-between border-b border-border py-1.5">
          <dt className="text-ink-faint">Tokens</dt>
          <dd className="font-[family-name:var(--font-mono)] text-ink">
            {tokensUsed.toLocaleString()} / {tokenBudget.toLocaleString()}
          </dd>
        </div>
        <div className="flex items-center justify-between border-b border-border py-1.5">
          <dt className="text-ink-faint">Exchanges this session</dt>
          <dd className="font-[family-name:var(--font-mono)] text-ink">{exchangeCount}</dd>
        </div>
        <div className="flex items-center justify-between border-b border-border py-1.5">
          <dt className="text-ink-faint">Sources cited</dt>
          <dd className="font-[family-name:var(--font-mono)] text-ink">{sourceCount}</dd>
        </div>
        <div className="flex items-center justify-between py-1.5">
          <dt className="text-ink-faint">Papers attached</dt>
          <dd className="font-[family-name:var(--font-mono)] text-ink">{uploadCount}</dd>
        </div>
      </dl>
    </div>
  );
}

function GuardsTab({ guardrails }: { guardrails: DockGuardrailRow[] }) {
  if (guardrails.length === 0) return <p className="text-ink-faint">No guardrail results yet.</p>;
  return (
    <ul className="flex flex-col gap-2">
      {guardrails.map((g, i) => (
        <li
          key={`${g.name}-${i}`}
          className={`rounded-lg border px-3 py-2 ${
            g.passed ? "border-border bg-surface-2" : "border-bad bg-bad-soft"
          }`}
        >
          <div className="flex items-center justify-between gap-3">
            <span className={`font-medium ${g.passed ? "text-ink" : "text-bad"}`}>{g.name}</span>
            <span className={`flex-none font-[family-name:var(--font-mono)] text-[10px] uppercase ${g.passed ? "text-good" : "text-bad"}`}>
              {g.passed ? "passed" : "failed"}
            </span>
          </div>
          {g.detail && <p className="mt-1 text-ink-faint">{g.detail}</p>}
        </li>
      ))}
    </ul>
  );
}
