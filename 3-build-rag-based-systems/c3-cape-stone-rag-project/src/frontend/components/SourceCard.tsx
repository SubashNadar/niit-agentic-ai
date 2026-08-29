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
      className="group flex flex-col gap-2 rounded-xl border border-slate-200 bg-white p-3 transition-all hover:border-indigo-300 hover:shadow-md dark:border-slate-700 dark:bg-slate-800 dark:hover:border-indigo-500/50"
    >
      <p className="line-clamp-2 text-sm font-medium text-slate-800 group-hover:text-indigo-600 dark:text-slate-100 dark:group-hover:text-indigo-400">
        {source.title}
      </p>
      <div className="flex items-center gap-2">
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-700">
          <div
            className="h-full rounded-full bg-gradient-to-r from-indigo-400 to-indigo-600"
            style={{ width: `${scorePercent}%` }}
          />
        </div>
        <span className="text-xs tabular-nums text-slate-500 dark:text-slate-400">
          {scorePercent}%
        </span>
      </div>
    </Link>
  );
}
