"""Minimal structured logging setup — stdlib `logging` with a consistent format. Real
production tracing/cost/faithfulness-score reporting is Langfuse
(`app/core/observability.py`, STRATEGY.md §8), not this module.
"""

import logging
import sys


def configure_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if root.handlers:
        # Already configured (e.g. re-imported under a test runner) — don't duplicate.
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    root.addHandler(handler)
    root.setLevel(level)
