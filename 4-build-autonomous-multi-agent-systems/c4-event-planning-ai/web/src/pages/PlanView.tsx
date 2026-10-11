import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { budgetShare, formatInr, sessionCount } from "../format";
import type { Blueprint, PlanStatus } from "../types";

const ROLE_LABEL: Record<string, string> = {
  logistics: "Venue and logistics",
  budget: "Finance and fees",
  marketing: "Promotion",
  schedule: "Schedule and production",
  risk: "Contingency and risk",
};

const STATUS_TEXT: Record<PlanStatus, string> = {
  ready: "AI synthesis complete",
  ready_with_warnings: "Complete, with open warnings",
  needs_revision: "Needs revision before it can run",
};

function splitTimeline(line: string): { when: string; what: string } {
  const space = line.indexOf(" ");
  return space === -1 ? { when: "", what: line } : { when: line.slice(0, space), what: line.slice(space + 1) };
}

/**
 * The results page, from the Kinetic synthesis mock: a quotation model with the net investment,
 * the line items, the budget utilisation spectrum, and the schedule, preparation and risks beside it.
 */
export default function PlanView() {
  const { planId = "" } = useParams();
  const { token, refresh } = useAuth();
  const [blueprint, setBlueprint] = useState<Blueprint | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [outOfCredits, setOutOfCredits] = useState(false);
  const [busy, setBusy] = useState(false);
  const [adjust, setAdjust] = useState({ budget_inr: "", attendees: "", duration_hours: "" });
  const adjustRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!token) return;
    api
      .getPlan(token, planId)
      .then((payload) => {
        setBlueprint(payload.blueprint);
        setAdjust({
          budget_inr: String(payload.blueprint.brief.budget_inr),
          attendees: String(payload.blueprint.brief.attendees),
          duration_hours: String(payload.blueprint.brief.duration_hours),
        });
      })
      .catch((err) =>
        setError(err instanceof ApiError && err.status === 404 ? "This plan does not exist." : "Could not load the plan."),
      );
  }, [token, planId]);

  async function onAdjust(event: FormEvent) {
    event.preventDefault();
    if (!token || !blueprint) return;
    setBusy(true);
    setError(null);
    setOutOfCredits(false);
    try {
      const payload = await api.adjustPlan(token, planId, {
        budget_inr: Number(adjust.budget_inr),
        attendees: Number(adjust.attendees),
        duration_hours: Number(adjust.duration_hours),
      });
      setBlueprint(payload.blueprint);
      await refresh();
    } catch (err) {
      if (err instanceof ApiError && err.status === 402) {
        setOutOfCredits(true);
        setError("No credits left. Buy a credit pack to re-plan.");
      } else {
        setError(err instanceof ApiError ? err.message : "Re-planning failed. Try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  if (error && !blueprint) {
    return (
      <section className="stack">
        <h1>Plan unavailable</h1>
        <p className="error" role="alert">
          {error}
        </p>
        <Link to="/plans">Back to events</Link>
      </section>
    );
  }
  if (!blueprint) return <p className="muted loading">Loading the synthesis</p>;

  const { brief } = blueprint;
  const budget = brief.budget_inr;
  const total = blueprint.total_cost_inr;
  const withinBudget = total <= budget;
  const saved = Math.max(0, budget - total);
  const sessions = sessionCount(blueprint.schedule);
  const allocation = Object.entries(blueprint.budget_allocation);
  const committedPct = Math.round((total / budget) * 100);

  return (
    <article className="results reveal">
      {blueprint.conflicts.length > 0 && (
        <div className="notice-bar" role="status">
          <span className="notice-dot" aria-hidden="true" />
          <span>Open issues: {blueprint.conflicts.join(" · ")}</span>
        </div>
      )}

      <header className="results-head">
        <div>
          <Link to="/plans" className="back-link">
            ← Back to events
          </Link>
          <div className="results-badges">
            <span className="status-pill">
              <span className="dot" aria-hidden="true" />
              {STATUS_TEXT[blueprint.status]}
            </span>
          </div>
          <h1>
            Executive synthesis pack <span className="results-sub">{brief.event_type}</span>
          </h1>
        </div>
        <div className="results-actions">
          <button type="button" className="btn btn-secondary" onClick={() => adjustRef.current?.scrollIntoView({ behavior: "smooth" })}>
            Adjust plan
          </button>
        </div>
      </header>

      <div className="bento">
        <section className="bento-card quote" aria-labelledby="quote-title">
          <div className="card-head">
            <div className="card-title-row">
              <span className="card-icon tone-rose" aria-hidden="true">
                ₹
              </span>
              <div>
                <h2 id="quote-title">Quotation model</h2>
                <p className="muted small">Estimates from the five planning agents, checked against your budget.</p>
              </div>
            </div>
            <span className={`verdict ${withinBudget ? "ok" : "warn"}`}>
              {withinBudget ? `Within budget (${formatInr(saved)} saved)` : "Over budget"}
            </span>
          </div>

          <div className="net-panel">
            <div>
              <span className="eyebrow">Projected net investment</span>
              <p className="net-figure tabular">{formatInr(total)}</p>
            </div>
            <p className="muted small tabular">Target cap {formatInr(budget)}</p>
          </div>

          <div className="line-head">
            <span className="eyebrow">Primary allocation line items</span>
            <span className="eyebrow">Allocated subtotal</span>
          </div>
          <ul className="line-items">
            {allocation.map(([role, amount]) => (
              <li key={role}>
                <div>
                  <p className="line-title">{ROLE_LABEL[role] ?? role}</p>
                  <p className="muted small">{blueprint.sections[role]?.summary ?? ""}</p>
                </div>
                <span className="tabular line-amount">{formatInr(amount)}</span>
              </li>
            ))}
          </ul>

          <div className="spectrum">
            <div className="spectrum-head">
              <span>Budget utilisation spectrum</span>
              <span className="tabular committed">{committedPct}% committed</span>
            </div>
            <div className="spectrum-track" aria-hidden="true">
              {allocation.map(([role, amount]) => (
                <span key={role} className={`spectrum-seg seg-${role}`} style={{ width: `${budgetShare(amount, budget)}%` }} />
              ))}
            </div>
            <div className="spectrum-legend tabular">
              {allocation.map(([role, amount]) => (
                <span key={role}>
                  {ROLE_LABEL[role] ?? role} {total > 0 ? Math.round((amount / total) * 100) : 0}%
                </span>
              ))}
            </div>
          </div>
        </section>

        <div className="bento-side">
          <section className="bento-card" aria-labelledby="runshow-title">
            <div className="card-title-row">
              <span className="card-icon tone-cyan" aria-hidden="true">
                ▤
              </span>
              <div>
                <h2 id="runshow-title">Run of show</h2>
                <p className="muted small">
                  {sessions} sessions across {brief.duration_hours} hours
                  {brief.city ? `, ${brief.city}` : ""}.
                </p>
              </div>
            </div>
            <ul className="timeline">
              {blueprint.schedule.map((line) => {
                const { when, what } = splitTimeline(line);
                return (
                  <li key={line}>
                    <span className="when tabular">{when}</span>
                    <span>{what}</span>
                  </li>
                );
              })}
            </ul>
          </section>

          <section className="bento-card" aria-labelledby="prep-title">
            <div className="card-title-row">
              <span className="card-icon tone-amber" aria-hidden="true">
                ◷
              </span>
              <div>
                <h2 id="prep-title">Preparation</h2>
                <p className="muted small">Lead times before the event.</p>
              </div>
            </div>
            <ol className="prep-list">
              {blueprint.preparation_timeline.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ol>
          </section>

          <section className="bento-card" aria-labelledby="risk-title">
            <div className="card-title-row">
              <span className="card-icon tone-rose" aria-hidden="true">
                !
              </span>
              <div>
                <h2 id="risk-title">Risks</h2>
                <p className="muted small">Each risk has a mitigation in the plan.</p>
              </div>
            </div>
            <ul className="plain-rows">
              {blueprint.risks.map((risk) => (
                <li key={risk}>{risk}</li>
              ))}
            </ul>
          </section>
        </div>

        <section className="bento-card adjust" ref={adjustRef} aria-labelledby="adjust-title">
          <div>
            <h2 id="adjust-title">Adjust this plan</h2>
            <p className="muted small">Changing a number re-runs the whole team. This uses one credit.</p>
          </div>
          <form className="adjust-form" onSubmit={onAdjust}>
            <label className="field">
              <span>Budget (INR)</span>
              <input
                type="number"
                min={1}
                value={adjust.budget_inr}
                onChange={(e) => setAdjust((p) => ({ ...p, budget_inr: e.target.value }))}
              />
            </label>
            <label className="field">
              <span>Attendees</span>
              <input
                type="number"
                min={1}
                value={adjust.attendees}
                onChange={(e) => setAdjust((p) => ({ ...p, attendees: e.target.value }))}
              />
            </label>
            <label className="field">
              <span>Duration (hours)</span>
              <input
                type="number"
                min={2}
                step="0.5"
                value={adjust.duration_hours}
                onChange={(e) => setAdjust((p) => ({ ...p, duration_hours: e.target.value }))}
              />
            </label>
            {error && (
              <p className="error" role="alert">
                {error}{" "}
                {outOfCredits && <Link to="/pricing">See credit packs</Link>}
              </p>
            )}
            <div className="adjust-actions">
              <button className="btn" type="submit" disabled={busy}>
                {busy ? "Re-planning" : "Re-plan"}
              </button>
              <p className="muted small">
                {blueprint.iterations === 0
                  ? "Passed review on the first draft."
                  : `Revised ${blueprint.iterations} ${blueprint.iterations === 1 ? "time" : "times"} by the manager.`}
              </p>
            </div>
          </form>
        </section>
      </div>
    </article>
  );
}
