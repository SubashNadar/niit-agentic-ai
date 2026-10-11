"""Command-line entry point: `python -m event_planner.cli --event-type workshop ...`"""

from __future__ import annotations

import argparse
import sys

from pydantic import ValidationError

from .graph import EventPlanner
from .models import Blueprint, EventBrief


def render_markdown(bp: Blueprint) -> str:
    lines = [
        f"# {bp.brief.event_type[:1].upper()}{bp.brief.event_type[1:]} plan: {bp.status}",
        "",
        bp.strategy,
        "",
        "## Budget",
        "| Role | Allocation (INR) |",
        "|---|---|",
        *[f"| {role} | {amount:,.2f} |" for role, amount in bp.budget_allocation.items()],
        f"| **Total** | **{bp.total_cost_inr:,.2f}** |",
        f"| Remaining | {bp.budget_remaining_inr:,.2f} |",
        "",
        "## Agenda",
        *[f"- {line}" for line in bp.schedule],
        "",
        "## Preparation timeline",
        *[f"- {line}" for line in bp.preparation_timeline],
        "",
        "## Risks",
        *[f"- {line}" for line in bp.risks],
    ]
    if bp.conflicts:
        lines += ["", "## Open conflicts", *[f"- {line}" for line in bp.conflicts]]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Plan an event with the multi-agent team.")
    parser.add_argument("--event-type", required=True)
    parser.add_argument("--objective", required=True)
    parser.add_argument("--attendees", type=int, required=True)
    parser.add_argument("--budget", type=float, required=True, dest="budget_inr")
    parser.add_argument("--duration", type=float, default=8, dest="duration_hours")
    parser.add_argument("--city")
    parser.add_argument("--date")
    parser.add_argument("--venue-preference")
    parser.add_argument("--json", action="store_true", help="print the blueprint as JSON")
    args = parser.parse_args(argv)

    fields = {k: v for k, v in vars(args).items() if k != "json" and v is not None}
    try:
        brief = EventBrief(**fields)
    except ValidationError as exc:
        parser.error(str(exc))

    _, blueprint = EventPlanner().plan(brief)
    print(blueprint.model_dump_json(indent=2) if args.json else render_markdown(blueprint))
    return 0


if __name__ == "__main__":
    sys.exit(main())
