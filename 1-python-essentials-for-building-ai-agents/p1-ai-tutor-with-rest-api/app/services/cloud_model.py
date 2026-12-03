import os

try:
    from google import genai
    _GENAI_AVAILABLE = True
except Exception:
    genai = None
    _GENAI_AVAILABLE = False

# Client will be constructed lazily so tests can run without keys
_GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("CLOUD_MODEL")

client = None
if _GENAI_AVAILABLE and _GEMINI_API_KEY:
    client = genai.Client(api_key=_GEMINI_API_KEY)


def get_cloud_explanation(
    topic: str,
    level: str
):

    prompt = f"""
    Explain '{topic}' for a {level} learner.
    Keep it simple and structured.
    """

    # If the cloud client or model isn't configured, return a safe placeholder
    if client is None or not MODEL:
        return f"(placeholder) A {level} explanation of {topic}: start with the main idea, add an example, and a short summary."

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt
    )

    return response.text