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
      className="group flex flex-col gap-2 rounded-md border border-l-2 border-border border-l-accent bg-surface p-3 transition-all hover:border-accent hover:shadow-md"
    >
      <p className="line-clamp-2 text-sm font-medium text-ink group-hover:text-accent">
        {source.title}
      </p>
      <div className="flex items-center gap-2">
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-2">
          <div
            className="h-full rounded-full bg-accent"
            style={{ width: `${scorePercent}%` }}
          />
        </div>
        <span className="font-mono text-xs tabular-nums text-ink-soft">
          {scorePercent}%
        </span>
      </div>
    </Link>
  );
}
