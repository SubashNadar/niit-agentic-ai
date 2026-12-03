"""Embedding client for chunk/query vectors.

Real path: Azure OpenAI `text-embedding-3-small` deployment (1536-dim, matches
app/db/models/chunk.py's `Vector(1536)` column). Offline fallback: a deterministic
pseudo-embedding seeded from a hash of the text, so retrieval is still exercisable
end-to-end (same text always produces the same vector, and cosine similarity between
related fallback vectors is meaningless beyond "identical text is identical") when Azure
OpenAI isn't configured — this is explicitly a stand-in for demoing the pipeline shape,
not a real semantic embedding.
"""

import hashlib
import logging

from app.config import Settings
from app.db.models.chunk import EMBEDDING_DIM

logger = logging.getLogger(__name__)


def _fallback_embedding(text: str) -> list[float]:
    # random.Random is seeded from a stable hash of the text (not Python's salted
    # built-in hash()) so the fallback is reproducible across process restarts.
    import random

    seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest(), 16) % (2**32)
    rng = random.Random(seed)
    return [rng.uniform(-1.0, 1.0) for _ in range(EMBEDDING_DIM)]


def embed_text(text: str, settings: Settings) -> list[float]:
    if settings.has_azure_openai:
        try:
            from openai import AzureOpenAI

            client = AzureOpenAI(
                api_key=settings.azure_openai_api_key,
                azure_endpoint=settings.azure_openai_endpoint,
                api_version=settings.azure_openai_api_version,
            )
            response = client.embeddings.create(
                model=settings.azure_openai_embedding_deployment, input=text
            )
            return response.data[0].embedding
        except Exception:  # noqa: BLE001 - fall back rather than crash the request
            logger.warning(
                "Azure OpenAI embedding call failed; using offline fallback", exc_info=True
            )
    return _fallback_embedding(text)
