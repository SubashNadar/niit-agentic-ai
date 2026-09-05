import Link from "next/link";
import type { Source } from "@/lib/types";

interface SourceCardProps {
  source: Source;
}

/** A compact card for one retrieved source paper, shown as sources arrive. */
export function SourceCard({ source }: SourceCardProps) {
  const scorePercent = Math.round(source.score * 100);

  return (
    <Link
      href={`/papers/${source.paper_id}`}
      className="group flex flex-col gap-2 border-2 border-ink bg-surface p-3 transition-colors hover:bg-accent-soft"
    >
      <p className="font-[family-name:var(--font-mono)] text-[10px] uppercase tracking-widest text-ink-faint">
        Source
      </p>
      <p className="line-clamp-2 font-[family-name:var(--font-display)] text-sm font-bold italic text-ink group-hover:text-accent">
        {source.title}
      </p>
      <div className="flex items-center gap-2">
        <div className="h-1.5 flex-1 border border-ink bg-surface">
          <div className="h-full bg-accent" style={{ width: `${scorePercent}%` }} />
        </div>
        <span className="font-[family-name:var(--font-mono)] text-xs tabular-nums text-ink-soft">
          {scorePercent}%
        </span>
      </div>
    </Link>
  );
}
