"""Image Captioning Service Module
Handles image captioning operations.

This module provides:
- Caption generation interface for extracted images
"""
import base64
import logging
import os
from pathlib import Path
from typing import Optional

from openai import AzureOpenAI as AzureOpenAIClient

logger = logging.getLogger(__name__)

_MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}


def generate_caption(image_path: str, prompt: Optional[str] = None) -> str:
    """
    Generate a caption for an image.

    Args:
        image_path: Path to the image file
        prompt: Optional custom prompt for caption generation

    Returns:
        str: Generated caption text
    """
    logger.info(f"Generating caption for image: {image_path}")

    if prompt is None:
        prompt = (
            "Describe the content and purpose of this image in a concise caption, "
            "focusing on any nutritional or dietary information."
        )

    endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT")
    api_key = os.environ.get("AZURE_OPENAI_API_KEY")
    api_version = os.environ.get("AZURE_OPENAI_API_VERSION")
    deployment = os.environ.get("AZURE_OPENAI_LLM_DEPLOYMENT")

    missing = [
        name
        for name, val in [
            ("AZURE_OPENAI_ENDPOINT", endpoint),
            ("AZURE_OPENAI_API_KEY", api_key),
            ("AZURE_OPENAI_API_VERSION", api_version),
            ("AZURE_OPENAI_LLM_DEPLOYMENT", deployment),
        ]
        if not val
    ]
    if missing:
        logger.error(f"Missing environment variables: {', '.join(missing)}")
        raise EnvironmentError("Missing environment variables: " + ", ".join(missing))

    with open(image_path, "rb") as f:
        image_bytes = f.read()
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")
    mime_type = _MIME_TYPES.get(Path(image_path).suffix.lower(), "image/png")

    client = AzureOpenAIClient(
        api_key=api_key,
        azure_endpoint=endpoint,
        api_version=api_version,
    )

    response = client.chat.completions.create(
        model=deployment,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime_type};base64,{image_b64}"},
                    },
                ],
            }
        ],
        max_tokens=300,
    )

    caption = (response.choices[0].message.content or "").strip()
    logger.info(f"Generated caption ({len(caption)} chars) for: {image_path}")
    return caption
