"""Server-Sent Events helpers for the intake chat.

Frames look like `event: <name>\\ndata: <json>\\n\\n`. The event names are part
of the contract with web/src/lib/types.ts, so change both together.

    token          {text}                     streamed piece of the assistant reply
    state          {status, collected, missing, ready}
    ready          {}                         every detail is in; the summary was shown
    plan_created   {plan_id}                  the plan was drafted and a credit used
    done           {conversation_id, status}  last frame of every turn
"""

from __future__ import annotations

import json
import re
from typing import Any


def sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def chunk_text(text: str) -> list[str]:
    """Splits text into word-sized pieces that keep their trailing whitespace."""
    return re.findall(r"\S+\s*|\s+", text)
