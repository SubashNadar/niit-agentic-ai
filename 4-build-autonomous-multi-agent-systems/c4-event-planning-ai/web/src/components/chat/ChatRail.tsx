import { useEffect, useMemo, useState } from "react";
import { Link, NavLink } from "react-router-dom";
import { api, ApiError } from "../../api";
import { useAuth } from "../../auth";
import { formatCredits } from "../../format";
import type { ConversationSummary } from "../../types";
import { PlusIcon, SearchIcon, SettingsIcon } from "./icons";

type Group = "Today" | "Yesterday" | "Previous 7 days" | "Earlier";
const GROUP_ORDER: Group[] = ["Today", "Yesterday", "Previous 7 days", "Earlier"];

function groupFor(iso: string | null, now = new Date()): Group {
  if (!iso) return "Earlier";
  const when = new Date(iso);
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const dayMs = 24 * 60 * 60 * 1000;
  if (when >= startOfToday) return "Today";
  if (when >= new Date(startOfToday.getTime() - dayMs)) return "Yesterday";
  if (when >= new Date(startOfToday.getTime() - 7 * dayMs)) return "Previous 7 days";
  return "Earlier";
}

function statusLine(item: ConversationSummary): string {
  if (item.status === "planned") return "Drafted";
  if (item.status === "ready") return "Ready to draft";
  return `In progress · ${item.progress}% of brief`;
}

interface Props {
  refreshKey: number;
  activeId: string | null;
  open: boolean;
  onClose: () => void;
}

/** Left rail: a new event, search, earlier events grouped by date, and the account footer. */
export default function ChatRail({ refreshKey, activeId, open, onClose }: Props) {
  const { token, me } = useAuth();
  const [conversations, setConversations] = useState<ConversationSummary[] | null>(null);
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    api
      .listConversations(token)
      .then(setConversations)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load earlier events."));
  }, [token, refreshKey]);

  const groups = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const visible = (conversations ?? []).filter((item) => !needle || item.title.toLowerCase().includes(needle));
    return GROUP_ORDER.map((name) => ({
      name,
      items: visible.filter((item) => groupFor(item.updated_at) === name),
    })).filter((group) => group.items.length > 0);
  }, [conversations, query]);

  const credits = me ? me.credits : null;

  return (
    <aside className={`rail${open ? " open" : ""}`} aria-label="Events and history">
      <div className="rail-top">
        <Link className="btn rail-new" to="/plans/new" onClick={onClose}>
          <PlusIcon />
          New event
        </Link>
        <label className="rail-search">
          <SearchIcon />
          <span className="visually-hidden">Search events</span>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search events"
          />
        </label>
      </div>

      <nav className="rail-list" aria-label="Earlier events">
        {error && <p className="error">{error}</p>}
        {conversations === null && !error && <p className="muted rail-empty">Loading</p>}
        {conversations?.length === 0 && <p className="muted rail-empty">Your events will appear here.</p>}
        {conversations && conversations.length > 0 && groups.length === 0 && (
          <p className="muted rail-empty">No events match “{query}”.</p>
        )}
        {groups.map((group) => (
          <section key={group.name} className="rail-group" aria-label={group.name}>
            <h2 className="rail-heading">{group.name}</h2>
            {group.items.map((item) => (
              <NavLink
                key={item.id}
                to={`/chat/${item.id}`}
                className={`rail-item${item.id === activeId ? " active" : ""}`}
                onClick={onClose}
              >
                <span className="rail-title">{item.title}</span>
                <span className="rail-meta">{statusLine(item)}</span>
              </NavLink>
            ))}
          </section>
        ))}
      </nav>

      <div className="rail-account">
        {credits !== null && (
          <div className="rail-credits">
            <div className="rail-credits-row">
              <span>Plan credits</span>
              <span className="tabular strong-text">{formatCredits(credits)}</span>
            </div>
            <Link to="/pricing" className="rail-link">
              Buy more credits
            </Link>
          </div>
        )}
        {me && (
          <div className="rail-user">
            <span className="avatar" aria-hidden="true">
              {me.email.charAt(0).toUpperCase()}
            </span>
            <span className="rail-email" title={me.email}>
              {me.email}
            </span>
            <Link to="/pricing" className="icon-button" aria-label="Account and billing">
              <SettingsIcon />
            </Link>
          </div>
        )}
      </div>
    </aside>
  );
}
