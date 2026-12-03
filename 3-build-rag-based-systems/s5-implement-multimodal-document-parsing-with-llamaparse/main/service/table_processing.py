"""Table Processing Service Module
Handles table summarization and node creation from extracted tables.

This module provides:
- Table summarization interface
- Node creation interface for table summaries
"""
import logging
from typing import List, Dict, Any

from llama_index.core.schema import TextNode
from llama_index.llms.azure_openai import AzureOpenAI

logger = logging.getLogger(__name__)


def _fallback_table_summary(table_md: str) -> str:
    """Build a simple deterministic summary when the LLM call fails."""
    lines = [line for line in table_md.strip().splitlines() if line.strip()]
    if not lines:
        return "Table with no readable content."

    header_cells = [cell.strip() for cell in lines[0].strip("|").split("|") if cell.strip()]
    row_count = max(len(lines) - 2, 0)  # minus header + separator rows

    if header_cells:
        return f"Table with columns: {', '.join(header_cells)} ({row_count} data row(s))."
    return f"Table containing {row_count} data row(s)."


def summarize_table(llm: AzureOpenAI, table_md: str) -> str:
    """
    Summarize a markdown table into a natural language description.

    Args:
        llm: The language model instance
        table_md: Markdown table string

    Returns:
        Single-sentence summary of the table
    """
    logger.info("Summarizing table")

    prompt = (
        "Summarize the following markdown table in one concise, factual sentence. "
        "Include key figures or relationships, especially any nutritional or dietary "
        "information.\n\n"
        f"{table_md}\n\nSummary:"
    )

    try:
        response = llm.complete(prompt)
        summary = getattr(response, "text", str(response)).strip()
        if not summary:
            raise ValueError("LLM returned an empty summary")
        return summary
    except Exception as e:
        logger.warning(f"Table summarization failed, using fallback summary: {e}")
        return _fallback_table_summary(table_md)


def build_nodes_from_tables(
    source_name: str, 
    table_markdowns: List[str], 
    llm: AzureOpenAI,
    additional_metadata: Dict[str, Any] = None
) -> List[TextNode]:
    """
    Build TextNode objects from table markdowns with summaries.
    
    Args:
        source_name: Name of the source document
        table_markdowns: List of markdown table strings
        llm: Language model instance for summarization
        additional_metadata: Optional additional metadata to include
        
    Returns:
        List of TextNode objects with table summaries
    """
    logger.info(f"Building nodes from {len(table_markdowns)} table(s)")

    nodes: List[TextNode] = []
    for table_index, table_md in enumerate(table_markdowns):
        summary = summarize_table(llm, table_md)

        metadata: Dict[str, Any] = {
            "source": source_name,
            "content_type": "table_summary",
            "table_index": table_index,
        }
        if additional_metadata:
            metadata.update(additional_metadata)

        nodes.append(TextNode(text=summary, metadata=metadata))

    return nodes
