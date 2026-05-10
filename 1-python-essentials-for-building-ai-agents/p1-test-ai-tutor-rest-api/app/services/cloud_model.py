import os

try:
    from google import genai
    _GENAI_AVAILABLE = True
except Exception:
    genai = None
    _GENAI_AVAILABLE = False

# Client will be constructed so tests can patch client.models.generate_content even
# when the real Google GenAI SDK is not installed. We still prefer a real client
# when available and an API key is provided.
_GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("CLOUD_MODEL")


class _DummyModels:
    def generate_content(self, model, contents):
        class _Resp:
            text = f"(placeholder) A {model if model else 'model'} explanation: {contents}"
        return _Resp()


class _DummyClient:
    def __init__(self):
        self.models = _DummyModels()


client = None
if _GENAI_AVAILABLE and _GEMINI_API_KEY:
    client = genai.Client(api_key=_GEMINI_API_KEY)
else:
    # Provide a dummy client object so unit tests can patch
    # `app.services.cloud_model.client.models.generate_content` safely.
    client = _DummyClient()


def get_cloud_explanation(
    topic: str,
    level: str
):

    prompt = f"""
    Explain '{topic}' for a {level} learner.
    Keep it simple and structured.
    """

    # If no model is configured, return a safe placeholder without calling
    # the client. The dummy client exists to make patching easier in tests.
    if not MODEL:
        return f"(placeholder) A {level} explanation of {topic}: start with the main idea, add an example, and a short summary."

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt
    )

    return response.text