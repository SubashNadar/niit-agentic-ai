import {
  Archive,
  Clock,
  FileText,
  Layers,
  RotateCcw,
  Upload,
  X,
} from "lucide-react";
import type { ArchivedSession, Exchange, UploadItem } from "@/lib/chat-session";

const UPLOAD_STATUS_LABEL: Record<UploadItem["status"], string> = {
  processing: "processing…",
  ready: "ready",
  failed: "not available",
};

function UploadRow({
  upload,
  onRemove,
}: {
  upload: UploadItem;
  onRemove: (id: string) => void;
}) {
  const statusColor =
    upload.status === "failed"
      ? "text-bad"
      : upload.status === "processing"
        ? "text-accent"
        : "text-ink-faint";

  return (
    <div className="flex items-start gap-1.5 rounded-none px-2 py-1.5">
      <FileText aria-hidden="true" className="mt-0.5 h-3.5 w-3.5 flex-none text-accent" />
      <div className="min-w-0 flex-1">
        <p className="truncate text-[11.5px] font-medium text-ink">{upload.fileName}</p>
        <p className={`flex items-center gap-1 font-mono text-[9.5px] ${statusColor}`}>
          {upload.status === "processing" ? (
            <Clock aria-hidden="true" className="h-[9px] w-[9px] animate-spin" />
          ) : (
            <Clock aria-hidden="true" className="h-[9px] w-[9px]" />
          )}
          {UPLOAD_STATUS_LABEL[upload.status]}
        </p>
        {upload.status === "failed" && (
          <p className="mt-0.5 text-[9.5px] leading-snug text-ink-faint">{upload.detail}</p>
        )}
      </div>
      <button
        type="button"
        onClick={() => onRemove(upload.id)}
        title="Remove"
        className="flex-none rounded p-0.5 text-ink-faint hover:bg-bad-soft hover:text-bad"
      >
        <X aria-hidden="true" className="h-3 w-3" />
      </button>
    </div>
  );
}

interface SessionRailProps {
  exchanges: Exchange[];
  archivedSessions: ArchivedSession[];
  uploads: UploadItem[];
  onRemoveUpload: (id: string) => void;
}

/** History rail: uploaded papers (own clock, unaffected by handovers),
 * this session's questions, and earlier sessions ended by a handover. */
export function SessionRail({
  exchanges,
  archivedSessions,
  uploads,
  onRemoveUpload,
}: SessionRailProps) {
  return (
    <aside
      data-testid="session-rail"
      className="flex w-full flex-col gap-3.5 overflow-y-auto border-b-2 border-ink bg-surface-2 p-2.5 sm:w-56 sm:flex-none sm:border-b-0 sm:border-r-2"
    >
      <div>
        <div className="flex items-center gap-1.5 px-1.5 pb-1.5 text-[10px] font-bold uppercase tracking-wide text-ink-faint">
          <Upload aria-hidden="true" className="h-3 w-3" />
          Your papers
        </div>
        {uploads.length === 0 ? (
          <p className="px-2 text-[11px] italic text-ink-faint">None yet</p>
        ) : (
          <div className="flex flex-col gap-0.5">
            {uploads.map((u) => (
              <UploadRow key={u.id} upload={u} onRemove={onRemoveUpload} />
            ))}
          </div>
        )}
      </div>

      <div className="h-px bg-ink/20" />

      <div>
        <div className="flex items-center gap-1.5 px-1.5 pb-1.5 text-[10px] font-bold uppercase tracking-wide text-ink-faint">
          <Layers aria-hidden="true" className="h-3 w-3" />
          Current session
        </div>
        {exchanges.length === 0 ? (
          <p className="px-2 text-[11px] italic text-ink-faint">No questions yet</p>
        ) : (
          <div className="flex flex-col gap-0.5">
            {exchanges.map((ex, i) => (
              <div
                key={ex.id}
                className={`rounded-none px-2 py-1.5 ${i === exchanges.length - 1 ? "bg-accent-soft" : ""}`}
              >
                <p
                  className={`line-clamp-2 text-[12px] leading-snug ${
                    i === exchanges.length - 1
                      ? "font-semibold text-ink"
                      : "text-ink-soft"
                  }`}
                >
                  {ex.query}
                </p>
                {ex.route && (
                  <p className="mt-0.5 font-mono text-[9.5px] text-ink-faint">{ex.route}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {archivedSessions.length > 0 && (
        <div>
          <div className="flex items-center gap-1.5 px-1.5 pb-1.5 text-[10px] font-bold uppercase tracking-wide text-ink-faint">
            <Archive aria-hidden="true" className="h-3 w-3" />
            Earlier
          </div>
          <div className="flex flex-col gap-0.5">
            {archivedSessions.map((session) => {
              const first = session.exchanges[0];
              return (
                <div key={session.id} className="rounded-none px-2 py-1.5 opacity-80">
                  <p className="line-clamp-1 text-[12px] text-ink-soft">
                    {first?.query ?? "Session"}
                  </p>
                  <p className="mt-0.5 font-mono text-[9.5px] text-ink-faint">
                    {session.exchanges.length} question
                    {session.exchanges.length === 1 ? "" : "s"}
                  </p>
                  {session.reason === "handover" && (
                    <p className="mt-0.5 flex items-center gap-1 font-mono text-[9px] text-warn">
                      <RotateCcw aria-hidden="true" className="h-2 w-2" />
                      Handed over &middot; limit reached
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </aside>
  );
}
