"""Service layer for LLM explanations and database persistence."""

import json
import logging
import os
from typing import AsyncGenerator

from dotenv import load_dotenv
from openai import APIError, OpenAI

from app.schemas import ConceptRequest, ExplanationResponse
from db.db_operations import insert_query_record

load_dotenv()

logger = logging.getLogger(__name__)

api_key = os.getenv("GEMINI_API_KEY")
base_url = os.getenv("GEMINI_BASE_URL")
model = os.getenv("GEMINI_MODEL")

if not api_key:
    raise ValueError("GEMINI_API_KEY not found in .env file!")


class LLMAppService:
    """Handles Gemini API calls and storing query records."""

    def __init__(self) -> None:
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    def _build_prompt(self, concept: str) -> str:
        return (
            f"Explain {concept} in Agentic AI clearly and concisely for a beginner."
        )

    def store_query(self, user_query: str, llm_response: str) -> None:
        """Persist query and response; log errors without raising."""
        try:
            insert_query_record(user_query=user_query, llm_response=llm_response)
        except Exception as db_error:
            logger.error("Failed to store query in database: %s", db_error)

    def get_explanation(self, concept_request: ConceptRequest) -> ExplanationResponse:
        """Generate a non-streaming explanation for the given concept."""
        logger.info("Processing explanation request for concept: %s", concept_request.concept)
        messages = [{
            "role": "user",
            "content": self._build_prompt(concept_request.concept),
        }]
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
        )
        explanation = response.choices[0].message.content
        logger.info(
            "Successfully generated explanation for concept: %s",
            concept_request.concept,
        )
        self.store_query(concept_request.concept, explanation)
        return ExplanationResponse(
            concept=concept_request.concept,
            explanation=explanation,
            model=self.model,
        )

    async def stream_explanation(
        self, concept_request: ConceptRequest
    ) -> AsyncGenerator[str, None]:
        """Yield Server-Sent Events for a streaming explanation."""
        def format_sse(data: dict) -> str:
            return f"data: {json.dumps(data)}\n\n"

        collected_content: list[str] = []
        try:
            logger.info("Streaming explanation for: %s", concept_request.concept)
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=[{
                    "role": "user",
                    "content": self._build_prompt(concept_request.concept),
                }],
                stream=True,
            )
            yield format_sse({
                "type": "metadata",
                "concept": concept_request.concept,
                "model": self.model,
            })
            for chunk in stream:
                content = chunk.choices[0].delta.content
                if content:
                    collected_content.append(content)
                    yield format_sse({"type": "content", "content": content})
            full_response = "".join(collected_content)
            self.store_query(concept_request.concept, full_response)
            yield format_sse({"type": "done"})
            logger.info("Completed streaming for: %s", concept_request.concept)
        except Exception as e:
            error_type = "API Error" if isinstance(e, APIError) else "Internal Error"
            logger.error("%s in streaming: %s", error_type, e)
            yield format_sse({
                "type": "error",
                "error": error_type,
                "message": str(e),
            })


llm_service = LLMAppService()
