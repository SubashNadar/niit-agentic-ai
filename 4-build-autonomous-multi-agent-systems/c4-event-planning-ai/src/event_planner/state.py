"""Graph state for one planning run.

`reports` uses a merge reducer keyed by role, so a re-run of a specialist
replaces its previous report instead of appending a duplicate.
"""

from __future__ import annotations

from typing import Annotated, TypedDict


def merge_dicts(left: dict, right: dict) -> dict:
    return {**left, **right}


class PlanState(TypedDict, total=False):
    brief: dict
    iteration: int
    cost_ceiling: float
    feedback: list[str]
    reports: Annotated[dict, merge_dicts]
    conflicts: list[str]
    reflection: dict
    blueprint: dict


class SpecialistInput(TypedDict):
    """Payload sent to one specialist via `Send`."""

    role: str
    brief: dict
    cost_ceiling: float
    feedback: list[str]
