"""Table Extraction Service Module
Handles table extraction operations from markdown text.

This module provides:
- Markdown table extraction interface
"""
import logging
import re
from typing import List, Tuple

logger = logging.getLogger(__name__)

# A markdown table separator row, e.g. "|---|:---:|" or "---|---" with optional
# alignment colons around each cell's dashes.
_SEPARATOR_ROW_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")


def _strip_newline(line: str) -> str:
    return line.rstrip("\n").rstrip("\r")


def find_markdown_tables(md_text: str) -> List[Tuple[int, int, str]]:
    """
    Extract markdown table blocks from text.

    Returns a list of tuples: (start_index, end_index, table_string)

    Args:
        md_text: Markdown text to search for tables

    Returns:
        List of tuples containing (start_char_index, end_char_index, table_markdown)
    """
    logger.info("Extracting markdown tables")

    if not md_text:
        return []

    lines = md_text.splitlines(keepends=True)
    line_starts = []
    offset = 0
    for line in lines:
        line_starts.append(offset)
        offset += len(line)

    tables: List[Tuple[int, int, str]] = []
    i = 0
    n = len(lines)
    while i < n:
        header = _strip_newline(lines[i])
        if "|" in header and i + 1 < n:
            separator = _strip_newline(lines[i + 1])
            if "-" in separator and _SEPARATOR_ROW_RE.match(separator):
                start_idx = line_starts[i]
                j = i + 2
                while j < n:
                    row = _strip_newline(lines[j])
                    if "|" not in row or not row.strip():
                        break
                    j += 1
                last_line_idx = j - 1
                end_idx = line_starts[last_line_idx] + len(_strip_newline(lines[last_line_idx]))
                tables.append((start_idx, end_idx, md_text[start_idx:end_idx]))
                i = j
                continue
        i += 1

    logger.info(f"Found {len(tables)} markdown table(s)")
    return tables
