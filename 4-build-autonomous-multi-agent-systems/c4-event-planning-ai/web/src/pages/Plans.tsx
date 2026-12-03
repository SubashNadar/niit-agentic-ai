import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { formatCredits, formatInr } from "../format";
import type { PlanSummary } from "../types";

export default function Plans() {
  const { token, me } = useAuth();
  const [plans, setPlans] = useState<PlanSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    api
      .listPlans(token)
      .then(setPlans)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load plans."));
  }, [token]);

  const noCredits = me !== null && me.credits === 0;

  return (
    <section className="stack">
      <div className="split">
        <div className="stack">
          <h1>Your plans</h1>
          <p className="muted tabular">{me ? formatCredits(me.credits) : ""} left</p>
        </div>
        <div className="stack" style={{ justifySelf: "start", alignContent: "start" }}>
          {noCredits ? (
            <Link className="btn" to="/pricing">
              Buy credits to plan
            </Link>
          ) : (
            <Link className="btn" to="/plans/new">
              New plan
            </Link>
          )}
        </div>
      </div>

      <hr className="rule" />

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {plans === null && !error && <p className="muted">Loading plans</p>}
      {plans?.length === 0 && (
        <p className="muted">No plans yet. Start one, and it will appear here with its budget and agenda.</p>
      )}
      {plans && plans.length > 0 && (
        <ul className="plan-list">
          {plans.map((plan) => (
            <li key={plan.id}>
              <Link to={`/plans/${plan.id}`}>{plan.event_type}</Link>
              <span className="muted tabular">
                {plan.attendees} people, {formatInr(plan.total_cost_inr)} of {formatInr(plan.budget_inr)}, {plan.status.replace(/_/g, " ")}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
