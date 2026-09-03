"""
LLM-as-a-Judge Evaluators and Evaluation Pipeline
Implements faithfulness and answer relevance evaluators, plus end-to-end evaluation pipeline.
"""

import re
import asyncio
import logging
from typing import Dict, Any, Optional
from dotenv import load_dotenv
from langfuse import Langfuse
from llama_index.core.settings import Settings

from main.service.rag_service import initialize_services, get_query_engine, add_documents_to_index
from main.service.indexing import load_documents
from main.evaluation.dataset import get_langfuse_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load env vars
load_dotenv()

DATASET_NAME = "product_manual"

# Service-level objectives for aggregate compliance reporting
SLO_FAITHFULNESS = 0.7
SLO_ANSWER_RELEVANCE = 0.7


def _extract_score(judgment_text: str) -> float:
    """Extract a 0.0-1.0 score from an LLM judgment that contains a 'Score: <n>' line."""
    match = re.search(r"score\s*:\s*([0-9]*\.?[0-9]+)", judgment_text, re.IGNORECASE)
    if not match:
        logger.warning(f"Could not parse score from judgment: {judgment_text[:200]}")
        return 0.0
    score = float(match.group(1))
    return max(0.0, min(1.0, score))


async def evaluate_faithfulness_score(
    langfuse,
    trace_id: str,
    query: str,
    context: str,
    answer: str,
) -> float:
    """
    Evaluate if answer is grounded in retrieved context (0.0 - 1.0).
    """
    judge_prompt = f"""You are an impartial judge evaluating whether an AI-generated answer is \
faithful to (fully grounded in) the retrieved context, with no hallucinated or unsupported claims.

Question:
{query}

Retrieved Context:
{context}

Answer:
{answer}

Score the faithfulness of the answer on a scale from 0.0 to 1.0:
- 1.0 = every claim in the answer is directly supported by the context
- 0.5 = the answer is partially supported, with some unsupported or extraneous claims
- 0.0 = the answer contradicts the context or is unrelated to it

Respond in exactly this format:
Score: <a number between 0.0 and 1.0>
Reasoning: <one or two sentence explanation>
"""
    try:
        judgment = await Settings.llm.acomplete(judge_prompt)
        judgment_text = str(judgment)
        score = _extract_score(judgment_text)

        langfuse.create_score(
            trace_id=trace_id,
            name="faithfulness",
            value=score,
            comment=judgment_text,
        )
        return score
    except Exception as e:
        logger.error(f"Error evaluating faithfulness: {e}", exc_info=True)
        return 0.0


async def evaluate_answer_relevance(
    langfuse,
    trace_id: str,
    query: str,
    answer: str,
) -> float:
    """
    Evaluate how well the answer addresses the question (0.0 - 1.0).
    """
    judge_prompt = f"""You are an impartial judge evaluating how well an AI-generated answer \
addresses the user's question, regardless of whether the answer is factually correct.

Question:
{query}

Answer:
{answer}

Score the relevance of the answer on a scale from 0.0 to 1.0:
- 1.0 = the answer directly and completely addresses the question
- 0.5 = the answer partially addresses the question or includes irrelevant information
- 0.0 = the answer does not address the question at all

Respond in exactly this format:
Score: <a number between 0.0 and 1.0>
Reasoning: <one or two sentence explanation>
"""
    try:
        judgment = await Settings.llm.acomplete(judge_prompt)
        judgment_text = str(judgment)
        score = _extract_score(judgment_text)

        langfuse.create_score(
            trace_id=trace_id,
            name="answer_relevance",
            value=score,
            comment=judgment_text,
        )
        return score
    except Exception as e:
        logger.error(f"Error evaluating answer relevance: {e}", exc_info=True)
        return 0.0


async def query_with_evaluation(
    langfuse: Langfuse,
    question: str,
    expected_output: Optional[str] = None,
    similarity_top_k: int = 2,
) -> Dict[str, Any]:
    """
    Execute a RAG query and trigger automated evaluation.
    """
    span = langfuse.start_span(
        name="dataset_evaluation_query",
        input={"question": question},
        metadata={"expected_output": expected_output, "similarity_top_k": similarity_top_k},
    )
    trace_id = span.trace_id

    try:
        query_engine = get_query_engine(similarity_top_k=similarity_top_k)
        response = await asyncio.to_thread(query_engine.query, question)
        answer = str(response)

        context_chunks = []
        if hasattr(response, "source_nodes") and response.source_nodes:
            for node in response.source_nodes:
                text = getattr(node, "text", "") or ""
                if text:
                    context_chunks.append(text)
        context = "\n\n".join(context_chunks)

        faithfulness_score, relevance_score = await asyncio.gather(
            evaluate_faithfulness_score(langfuse, trace_id, question, context, answer),
            evaluate_answer_relevance(langfuse, trace_id, question, answer),
        )

        span.update(output={
            "answer": answer,
            "faithfulness": faithfulness_score,
            "answer_relevance": relevance_score,
        })

        return {
            "question": question,
            "answer": answer,
            "trace_id": trace_id,
            "faithfulness": faithfulness_score,
            "answer_relevance": relevance_score,
        }
    except Exception as e:
        logger.error(f"Error during query_with_evaluation for '{question}': {e}", exc_info=True)
        span.update(output={"error": str(e)})
        return {
            "question": question,
            "answer": None,
            "trace_id": trace_id,
            "faithfulness": 0.0,
            "answer_relevance": 0.0,
            "error": str(e),
        }
    finally:
        span.end()


async def run_dataset_evaluation():
    """
    Evaluation Pipeline: Initialize RAG, load dataset, run evaluation on all items, calculate metrics.
    """
    initialize_services()

    try:
        documents = load_documents()
        add_documents_to_index(documents)
    except Exception as e:
        logger.warning(f"Skipping (re)indexing before evaluation: {e}")

    langfuse = get_langfuse_client()
    dataset = langfuse.get_dataset(DATASET_NAME)

    results = []
    for item in dataset.items:
        result = await query_with_evaluation(
            langfuse=langfuse,
            question=item.input,
            expected_output=item.expected_output,
        )
        result["metadata"] = item.metadata
        results.append(result)
        logger.info(
            f"Q: {str(item.input)[:60]}... | faithfulness={result['faithfulness']:.2f} "
            f"| answer_relevance={result['answer_relevance']:.2f}"
        )

    langfuse.flush()

    total = len(results)
    if total:
        avg_faithfulness = sum(r["faithfulness"] for r in results) / total
        avg_relevance = sum(r["answer_relevance"] for r in results) / total
    else:
        avg_faithfulness = avg_relevance = 0.0

    faithfulness_compliant = sum(1 for r in results if r["faithfulness"] >= SLO_FAITHFULNESS)
    relevance_compliant = sum(1 for r in results if r["answer_relevance"] >= SLO_ANSWER_RELEVANCE)
    lowest_scoring = sorted(results, key=lambda r: r["faithfulness"] + r["answer_relevance"])[:3]

    logger.info("=" * 60)
    logger.info("EVALUATION SUMMARY")
    logger.info(f"Total questions evaluated: {total}")
    logger.info(f"Average faithfulness:      {avg_faithfulness:.3f} (SLO >= {SLO_FAITHFULNESS})")
    logger.info(f"Average answer relevance:  {avg_relevance:.3f} (SLO >= {SLO_ANSWER_RELEVANCE})")
    if total:
        logger.info(
            f"Faithfulness SLO compliance:     {faithfulness_compliant}/{total} "
            f"({faithfulness_compliant / total * 100:.1f}%)"
        )
        logger.info(
            f"Answer relevance SLO compliance: {relevance_compliant}/{total} "
            f"({relevance_compliant / total * 100:.1f}%)"
        )
    logger.info("Lowest scoring questions:")
    for r in lowest_scoring:
        logger.info(
            f"  - {r['question']} (faithfulness={r['faithfulness']:.2f}, "
            f"answer_relevance={r['answer_relevance']:.2f})"
        )
    logger.info("=" * 60)

    return results


if __name__ == "__main__":
    asyncio.run(run_dataset_evaluation())
