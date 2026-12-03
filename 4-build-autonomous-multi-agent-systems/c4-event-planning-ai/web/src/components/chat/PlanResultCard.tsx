import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../../api";
import { useAuth } from "../../auth";
import { budgetShare, formatInr } from "../../format";
import type { Blueprint } from "../../types";

const ROLE_LABEL: Record<string, string> = {
  logistics: "Venue and logistics",
  budget: "Finance and fees",
  marketing: "Promotion",
  schedule: "Schedule and production",
  risk: "Contingency and risk",
};

interface Props {
  planId: string;
  onChangeBudget: () => void;
}

/** Shown in the chat once a plan is drafted: an itemised budget table, the status, and the next actions. */
export default function PlanResultCard({ planId, onChangeBudget }: Props) {
  const { token } = useAuth();
  const [blueprint, setBlueprint] = useState<Blueprint | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    api
      .getPlan(token, planId)
      .then((payload) => setBlueprint(payload.blueprint))
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load the plan."));
  }, [token, planId]);

  if (error) {
    return (
      <div className="result-card">
        <p className="error">{error}</p>
      </div>
    );
  }
  if (!blueprint) {
    return (
      <div className="result-card">
        <p className="muted">Loading the budget</p>
      </div>
    );
  }

  const budget = blueprint.brief.budget_inr;
  const total = blueprint.total_cost_inr;
  const reserve = Math.max(0, blueprint.budget_remaining_inr);
  const withinBudget = total <= budget;

  return (
    <div className="result-card">
      <div className="result-head">
        <div className="result-title">
          <h3>Itemised budget</h3>
          <span className={`status-badge ${withinBudget ? "confirmed" : "pending"}`}>
            {withinBudget ? `Within budget · ${formatInr(reserve)} reserve` : "Over budget"}
          </span>
        </div>
        <p className="muted small">Estimates from the five planning agents, checked against your budget.</p>
      </div>

      <div className="split-bar" aria-hidden="true">
        {Object.entries(blueprint.budget_allocation).map(([role, amount]) => (
          <span
            key={role}
            className={`seg seg-${role}`}
            style={{ width: `${budgetShare(amount, budget)}%` }}
            title={`${ROLE_LABEL[role] ?? role}: ${formatInr(amount)}`}
          />
        ))}
      </div>

      <div className="table-shell">
        <table className="split-table">
          <thead>
            <tr>
              <th scope="col">Category</th>
              <th scope="col">Details</th>
              <th scope="col" className="num">
                Amount
              </th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(blueprint.budget_allocation).map(([role, amount]) => (
              <tr key={role}>
                <th scope="row">{ROLE_LABEL[role] ?? role}</th>
                <td className="muted">{blueprint.sections[role]?.summary ?? ""}</td>
                <td className="num tabular">{formatInr(amount)}</td>
              </tr>
            ))}
            <tr className="total">
              <th scope="row">Total planned</th>
              <td className="muted">Of {formatInr(budget)} budget</td>
              <td className="num tabular">{formatInr(total)}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="result-actions">
        <Link className="btn" to={`/plans/${planId}`}>
          Open call sheet
        </Link>
        <button type="button" className="btn btn-secondary" onClick={onChangeBudget}>
          Change budget
        </button>
      </div>
    </div>
  );
}
