"use client";

import { useState } from "react";
import {
  Archive,
  Clock,
  FileText,
  Layers,
  RotateCcw,
  Search,
  Trash2,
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
  const badgeClass =
    upload.status === "failed"
      ? "bg-bad-soft text-bad"
      : upload.status === "processing"
        ? "bg-accent-soft text-accent"
        : "bg-good-soft text-good";

  return (
    <div className="flex items-start gap-1.5 rounded-lg px-2 py-1.5">
      <FileText aria-hidden="true" className="mt-0.5 h-3.5 w-3.5 flex-none text-accent" />
      <div className="min-w-0 flex-1">
        <p className="truncate text-[11.5px] font-medium text-ink">{upload.fileName}</p>
        <span
          className={`mt-1 inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 font-mono text-[9.5px] ${badgeClass}`}
        >
          {upload.status === "processing" && (
            <Clock aria-hidden="true" className="h-[9px] w-[9px] animate-spin" />
          )}
          {UPLOAD_STATUS_LABEL[upload.status]}
        </span>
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
  onViewArchived: (session: ArchivedSession) => void;
  onDeleteArchived: (sessionId: string) => void;
}

/** History rail: uploaded papers (own clock, unaffected by handovers),
 * this session's questions, and earlier sessions ended by a handover —
 * searchable, viewable, and deletable (specs/004-graphite-workspace-redesign
 * gap analysis: chat history parity with the reference mockup). */
export function SessionRail({
  exchanges,
  archivedSessions,
  uploads,
  onRemoveUpload,
  onViewArchived,
  onDeleteArchived,
}: SessionRailProps) {
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();

  const filteredExchanges = q
    ? exchanges.filter((ex) => ex.query.toLowerCase().includes(q))
    : exchanges;
  const filteredArchived = q
    ? archivedSessions.filter((session) =>
        session.exchanges.some((ex) => ex.query.toLowerCase().includes(q)),
      )
    : archivedSessions;

  return (
    <aside
      data-testid="session-rail"
      className="flex w-full flex-col gap-3.5 overflow-y-auto border-b border-border bg-surface-2 p-2.5 sm:w-56 sm:flex-none sm:border-b-0 sm:border-r"
    >
      {(exchanges.length > 0 || archivedSessions.length > 0) && (
        <div className="flex items-center gap-1.5 rounded-lg border border-border bg-surface px-2 py-1.5">
          <Search aria-hidden="true" className="h-3 w-3 flex-none text-ink-faint" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search chats…"
            className="min-w-0 flex-1 bg-transparent text-[11.5px] text-ink outline-none placeholder:text-ink-faint"
          />
        </div>
      )}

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
        {filteredExchanges.length === 0 ? (
          <p className="px-2 text-[11px] italic text-ink-faint">
            {q ? "No matches" : "No questions yet"}
          </p>
        ) : (
          <div className="flex flex-col gap-0.5">
            {filteredExchanges.map((ex) => (
              <div
                key={ex.id}
                className={`rounded-lg px-2 py-1.5 ${ex.id === exchanges[exchanges.length - 1]?.id ? "bg-accent-soft" : ""}`}
              >
                <p
                  className={`line-clamp-2 text-[12px] leading-snug ${
                    ex.id === exchanges[exchanges.length - 1]?.id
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
          {filteredArchived.length === 0 ? (
            <p className="px-2 text-[11px] italic text-ink-faint">No matches</p>
          ) : (
            <div className="flex flex-col gap-0.5">
              {filteredArchived.map((session) => {
                const first = session.exchanges[0];
                return (
                  <div
                    key={session.id}
                    className="group flex items-start gap-1 rounded-lg px-2 py-1.5 opacity-80 hover:bg-surface hover:opacity-100"
                  >
                    <button
                      type="button"
                      onClick={() => onViewArchived(session)}
                      className="min-w-0 flex-1 text-left"
                    >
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
                    </button>
                    <button
                      type="button"
                      onClick={() => onDeleteArchived(session.id)}
                      aria-label="Delete this archived chat"
                      className="flex-none rounded p-1 text-ink-faint opacity-0 hover:bg-bad-soft hover:text-bad group-hover:opacity-100"
                    >
                      <Trash2 aria-hidden="true" className="h-3 w-3" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
