# main.py

import os
import requests

from dotenv import load_dotenv
from openai import OpenAI

# ------------------------------------------------
# Load Environment Variables
# ------------------------------------------------

load_dotenv()

GEMINI_API_KEY = os.getenv(
    "GEMINI_API_KEY"
)

# ------------------------------------------------
# Configure Gemini Client
# ------------------------------------------------

cloud_client = OpenAI(
    api_key=GEMINI_API_KEY,
    base_url=(
        "https://generativelanguage."
        "googleapis.com/v1beta/openai/"
    )
)

# ------------------------------------------------
# Gemini Cloud Explanation
# ------------------------------------------------


def get_cloud_explanation_streaming(
    user_query
):

    try:

        response = (
            cloud_client.chat.completions.create(
                model="gemini-2.0-flash",
                messages=[
                    {
                        "role": "system",
                        "content":
                            "You are an "
                            "expert AI tutor."
                    },
                    {
                        "role": "user",
                        "content":
                            f"Explain clearly: "
                            f"{user_query}"
                    }
                ]
            )
        )

        return (
            response
            .choices[0]
            .message
            .content
        )

    except Exception as error:

        return (
            "[ERROR: Could not "
            "complete Cloud Model Call]\n"
            f"Details: {error}"
        )


# ------------------------------------------------
# Llama Local Personalization
# ------------------------------------------------


def get_local_personalization(
    gemini_explanation
):

    prompt = (
        "Rewrite this technical "
        "explanation in a highly "
        "engaging, fun, and personally "
        "relatable story or analogy "
        "for a beginner student "
        "exploring Agentic AI. "
        "Be creative and do not "
        "exceed 4 sentences.\n\n"
        "The explanation is:\n\n"
        f"---\n{gemini_explanation}"
    )

    try:

        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "minimax-m2:cloud",
                "prompt": prompt,
                "stream": False
            },
            timeout=120
        )

        response.raise_for_status()

        return response.json()["response"]

    except Exception as error:

        return (
            "[ERROR: Could not "
            "complete Local Model Call]\n"
            "Please check your "
            "setup/connection.\n"
            f"Details: {error}"
        )


# ------------------------------------------------
# Ollama Connection Check
# ------------------------------------------------


def check_ollama():

    try:

        response = requests.get(
            "http://localhost:11434",
            timeout=5
        )

        return response.status_code == 200

    except Exception:

        return False


# ------------------------------------------------
# Main Program
# ------------------------------------------------


def main():

    print("=" * 60)

    print(
        "Study Buddy - "
        "A Personalized AI Tutor "
        "with LLM Models"
    )

    print("=" * 60)

    print(
        "Step 1 (Cloud): "
        "Factual Explanation."
    )

    print(
        "Step 2 (Local): "
        "Creative Personalization.\n"
    )

    # -----------------------------------------
    # Ollama Status
    # -----------------------------------------

    if check_ollama():

        print(
            "[OK] The Local Model "
            "(Ollama) is connected.\n"
        )

    else:

        print(
            "[IMPORTANT] The Local "
            "Model (Ollama) is NOT "
            "currently connected.\n"
        )

    while True:

        user_query = input(
            "Enter an Agentic AI "
            "concept (e.g., RAG, "
            "LLM, Planning) "
            "or 'quit': "
        )

        if user_query.lower() == "quit":

            print(
                "\nGoodbye! "
                "Keep learning with AI."
            )

            break

        # -------------------------------------
        # Cloud Step
        # -------------------------------------

        print(
            "\n--- [1] CLOUD MODEL "
            "(Gemini) - "
            "Factual Explanation ---\n"
        )

        gemini_explanation = (
            get_cloud_explanation_streaming(
                user_query
            )
        )

        print(gemini_explanation)

        # -------------------------------------
        # Local Step
        # -------------------------------------

        print(
            "\n--- [2] LOCAL MODEL "
            "(Llama 3.1) - "
            "Private Personalization ---\n"
        )

        personalized_response = (
            get_local_personalization(
                gemini_explanation
            )
        )

        print(personalized_response)

        print("\n" + "-" * 60)


# ------------------------------------------------
# Entry Point
# ------------------------------------------------

if __name__ == "__main__":

    main()