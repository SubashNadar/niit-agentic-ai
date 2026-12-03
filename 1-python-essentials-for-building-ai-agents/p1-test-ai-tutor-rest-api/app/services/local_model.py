import ollama
import os

MODEL = os.getenv("LOCAL_MODEL")


def get_local_explanation(topic: str):

    prompt = f"""
    Explain {topic} in a fun and personalized way.
    """

    # If no local model is configured, return a safe placeholder explanation
    if not MODEL:
        return f"(placeholder) A friendly explanation of {topic} with a simple example and summary."

    response = ollama.chat(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    # Ollama client returns a mapping with message->content in the previous
    # implementation. Keep that shape so tests can patch it.
    return response["message"]["content"]
