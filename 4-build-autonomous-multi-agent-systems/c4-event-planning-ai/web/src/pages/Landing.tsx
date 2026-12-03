import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { SendIcon } from "../components/chat/icons";
import type { ConversationSummary } from "../types";

// The four formats from the Kinetic home mockup. Each opens the chat with a prompt already written.
const FORMATS = [
  {
    title: "Workshop",
    tag: "Hands-on",
    body: "Interactive sprints, masterclasses, co-working labs and breakout set-ups.",
    cta: "Synthesize workshop",
    prompt: "A hands-on workshop for 150 people",
    tone: "rose",
  },
  {
    title: "Conference & expo",
    tag: "High scale",
    body: "Multi-track stages, keynote runs, exhibitor floors and sponsor activations.",
    cta: "Build stage matrix",
    prompt: "A conference and expo for 500 people",
    tone: "amber",
  },
  {
    title: "College fest",
    tag: "Energetic",
    body: "Campus headliners, battle of the bands, hack marathons and vendor fairs.",
    cta: "Map campus flows",
    prompt: "A college fest for 800 students",
    tone: "cyan",
  },
  {
    title: "Executive meetup",
    tag: "Curated",
    body: "Private dinners, confidential investor roundtables and executive retreats.",
    cta: "Arrange guest list",
    prompt: "An executive dinner for 40 guests",
    tone: "rose",
  },
] as const;

const QUICK_PROMPTS = [
  "AI hackathon for 150 people",
  "VIP investor dinner",
  "Global keynote for 350 people",
];

// Shares of the budget, as the planner splits it (same numbers as the specialists use).
const RING = [
  { label: "Venue and logistics", share: 40, color: "var(--role-logistics)" },
  { label: "Promotion", share: 15, color: "var(--role-marketing)" },
  { label: "Schedule", share: 8, color: "var(--role-schedule)" },
  { label: "Contingency", share: 10, color: "var(--role-risk)" },
  { label: "Finance", share: 2, color: "var(--role-budget)" },
  { label: "Reserve", share: 25, color: "rgba(255,255,255,0.12)" },
];

export default function Landing() {
  const { token, me } = useAuth();
  const navigate = useNavigate();
  const promptRef = useRef<HTMLTextAreaElement>(null);
  const [draft, setDraft] = useState("");
  const [recent, setRecent] = useState<ConversationSummary[] | null>(null);

  useEffect(() => {
    if (!token) return;
    api
      .listConversations(token)
      .then((items) => setRecent(items.slice(0, 4)))
      .catch(() => setRecent([]));
  }, [token]);

  function start(prompt: string) {
    const text = prompt.trim();
    if (!text) return;
    navigate("/plans/new", { state: { prompt: text } });
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    start(draft);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      start(draft);
    }
  }

  let offset = 0;
  const circumference = 2 * Math.PI * 70;

  return (
    <div className="home">
      <section className="home-hero" aria-labelledby="home-title">
        <span className="hero-pill">
          <span className="dot" aria-hidden="true" />
          Planpulse synthesis
          <span className="hero-pill-status">
            {me ? `${me.credits} ${me.credits === 1 ? "credit" : "credits"} ready` : "Five planning agents ready"}
          </span>
        </span>

        <h1 id="home-title">
          What are we <span className="grad">planning</span>?
        </h1>
        <p className="home-lede">
          Describe the event in your own words. Planpulse synthesizes the timeline, venue needs, run-of-show and a
          line-item budget in rupees.
        </p>

        <form className="prompt-bar" onSubmit={onSubmit}>
          <span className="prompt-icon" aria-hidden="true">
            ✦
          </span>
          <label className="visually-hidden" htmlFor="home-prompt">
            Describe your event
          </label>
          <textarea
            id="home-prompt"
            ref={promptRef}
            rows={1}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={onKeyDown}
            maxLength={2000}
            placeholder="E.g. one-day AI workshop for 150 people in Pune with a ₹5 lakh budget"
          />
          <button className="send send-hero" type="submit" disabled={!draft.trim()} aria-label="Start planning">
            <SendIcon />
          </button>
        </form>

        <div className="quick-prompts">
          <span className="quick-label">Quick prompts</span>
          {QUICK_PROMPTS.map((prompt) => (
            <button key={prompt} type="button" className="quick-pill" onClick={() => start(prompt)}>
              {prompt}
            </button>
          ))}
        </div>
      </section>

      <section className="format-grid" id="formats" aria-label="Formats">
        {FORMATS.map((item) => (
          <button key={item.title} type="button" className={`format-card tone-${item.tone}`} onClick={() => start(item.prompt)}>
            <span className="format-head">
              <span className="format-title">{item.title}</span>
              <span className="format-tag">{item.tag}</span>
            </span>
            <span className="format-body">{item.body}</span>
            <span className="format-cta">
              {item.cta} <span aria-hidden="true">→</span>
            </span>
          </button>
        ))}
      </section>

      <section className="engine" aria-labelledby="engine-title">
        <div className="engine-copy">
          <p className="eyebrow">
            <span className="eyebrow-dot" aria-hidden="true" />
            Five planning agents
          </p>
          <h2 id="engine-title">One plan, checked before you see it</h2>
          <p className="muted">
            Logistics, budget, marketing, schedule and risk each draft their part. The event manager then checks the
            arithmetic and the dependencies, and sends back anything that does not add up.
          </p>
          <dl className="engine-facts">
            <div>
              <dt>Agents</dt>
              <dd>5</dd>
            </div>
            <div>
              <dt>Per plan</dt>
              <dd>1 credit</dd>
            </div>
            <div>
              <dt>Budgets</dt>
              <dd>INR</dd>
            </div>
          </dl>
        </div>

        <figure className="ring" aria-label="How the budget is split">
          <svg viewBox="0 0 180 180" width="180" height="180" role="img" aria-hidden="true">
            <circle cx="90" cy="90" r="70" fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="14" />
            {RING.map((part) => {
              const length = (part.share / 100) * circumference;
              const segment = (
                <circle
                  key={part.label}
                  cx="90"
                  cy="90"
                  r="70"
                  fill="none"
                  stroke={part.color}
                  strokeWidth="14"
                  strokeDasharray={`${length - 2} ${circumference}`}
                  strokeDashoffset={-offset}
                  transform="rotate(-90 90 90)"
                />
              );
              offset += length;
              return segment;
            })}
          </svg>
          <figcaption className="ring-center">
            <span className="ring-figure tabular">75%</span>
            <span className="muted small">allocated</span>
          </figcaption>
        </figure>
      </section>

      {token ? (
        <section className="home-section" aria-labelledby="recent-title">
          <div className="section-head">
            <h2 id="recent-title">Recent briefs</h2>
            <Link to="/plans" className="link-quiet">
              All events
            </Link>
          </div>
          {recent === null && <p className="muted">Loading</p>}
          {recent?.length === 0 && <p className="muted">Your briefs will appear here once you start one.</p>}
          {recent && recent.length > 0 && (
            <ul className="recent-list">
              {recent.map((item) => (
                <li key={item.id}>
                  <Link to={`/chat/${item.id}`}>
                    <span className="recent-title">{item.title}</span>
                    <span className="muted small">
                      {item.status === "planned" ? "Drafted" : item.status === "ready" ? "Ready to draft" : `${item.progress}% of brief`}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : (
        <section className="home-section home-cta">
          <p>Create an account to keep your briefs. You get one free plan.</p>
          <div className="actions">
            <Link className="btn" to="/signup">
              Create account
            </Link>
            <Link className="btn btn-secondary" to="/pricing">
              See credit packs
            </Link>
          </div>
        </section>
      )}

      <nav className="dock-bar" aria-label="Quick actions">
        <button type="button" className="dock-item" onClick={() => promptRef.current?.focus()}>
          Prompt engine <kbd>/</kbd>
        </button>
        <span className="dock-sep" aria-hidden="true" />
        <Link className="dock-item" to="/plans">
          Briefs
        </Link>
        <a className="dock-item" href="#formats">
          Formats
        </a>
      </nav>
    </div>
  );
}
