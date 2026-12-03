import json
import os
import time
from llama_index.core.tools import FunctionTool

# Import HuggingFace library with fallback
try:
    from huggingface_hub import InferenceClient
    HF_HUB_AVAILABLE = True
except ImportError:
    HF_HUB_AVAILABLE = False
    import requests

def hf_inference_api(model_id: str, text: str) -> str:
    """
    Runs inference on a specific Hugging Face model using the Inference API.
    This tool is optimized for product review sentiment analysis.
    
    Use this ONLY when you have a specific model ID from the model_search MCP tool.
    If a model fails, ask the agent to search for a different model instead of 
    using hardcoded fallbacks.
    
    Args:
        model_id (str): The exact model ID from Hugging Face Hub (e.g., 'distilbert-base-uncased-finetuned-sst-2-english').
        text (str): The product review text to analyze.
        
    Returns:
        str: JSON-formatted response containing results and scores, or an error message.
    """
    if HF_HUB_AVAILABLE:
        return _call_with_hub_client(model_id, text)
    return _call_with_requests(model_id, text)

def _call_with_hub_client(model_id: str, text: str) -> str:
    """
    Call inference using the HuggingFace Hub client library.
    
    Args:
        model_id (str): The ID of the model.
        text (str): The product review text to analyze.
        
    Returns:
        str: JSON-formatted response or error message.
    """
    token = os.getenv("HF_TOKEN")
    if not token:
        return json.dumps({
            "error": "HF_TOKEN not configured",
            "details": "HF_TOKEN environment variable is not set",
            "suggestion": "Set HF_TOKEN to a valid token from https://huggingface.co/settings/tokens"
        }, indent=2)

    try:
        client = InferenceClient(token=token)
        results = client.text_classification(text, model=model_id)
        formatted = [{"label": r.label, "score": r.score} for r in results]
        return json.dumps(formatted, indent=2)
    except Exception as e:
        return json.dumps({
            "error": f"Model '{model_id}' failed",
            "details": str(e),
            "suggestion": "Use the model_search tool to find a different sentiment analysis model."
        }, indent=2)

def _call_with_requests(model_id: str, text: str) -> str:
    """
    Fallback method using requests library directly.
    
    Args:
        model_id (str): The ID of the model.
        text (str): The product review text to analyze.
        
    Returns:
        str: JSON-formatted response or error message.
    """
    import requests

    token = os.getenv("HF_TOKEN")
    if not token:
        return json.dumps({
            "error": "HF_TOKEN not configured",
            "details": "HF_TOKEN environment variable is not set",
            "suggestion": "Set HF_TOKEN to a valid token from https://huggingface.co/settings/tokens"
        }, indent=2)

    api_url = f"https://api-inference.huggingface.co/models/{model_id}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    payload = {"inputs": text}

    try:
        response = requests.post(api_url, json=payload, headers=headers, timeout=30)

        if response.status_code == 200:
            return response.text

        if response.status_code == 503:
            time.sleep(5)
            retry_response = requests.post(api_url, json=payload, headers=headers, timeout=30)
            if retry_response.status_code == 200:
                return retry_response.text
            return json.dumps({
                "error": f"Model '{model_id}' is still loading",
                "details": "The model did not finish loading after retrying.",
                "suggestion": "Try again shortly, or use model_search to find a different model."
            }, indent=2)

        return json.dumps({
            "error": f"Request failed with status code {response.status_code}",
            "details": response.text,
            "suggestion": "Use the model_search tool to find a different sentiment analysis model."
        }, indent=2)
    except Exception as e:
        return json.dumps({
            "error": "Request failed",
            "details": str(e),
            "suggestion": "Use the model_search tool to find a different sentiment analysis model."
        }, indent=2)

custom_inference_tool = FunctionTool.from_defaults(
    fn=hf_inference_api,
    name="hf_inference",
    description="""Runs sentiment analysis inference on a specific Hugging Face model.

Use this tool ONLY after you have obtained a specific model ID from the
'model_search' MCP tool. This tool is optimized for product review sentiment
analysis and should not be used to search for or discover models.

If inference fails for a given model_id, do NOT retry the same model_id or
substitute a hardcoded fallback model. Instead, call 'model_search' again to
find a different suitable model and retry with that new model_id.

Args:
    model_id (str): The exact model ID from Hugging Face Hub
        (e.g., 'distilbert-base-uncased-finetuned-sst-2-english').
    text (str): The product review text to analyze.

Returns:
    str: JSON-formatted string. On success, a list of objects with "label"
    and "score" fields. On failure, an object with "error", "details", and
    "suggestion" fields describing what went wrong and how to recover.
"""
)
