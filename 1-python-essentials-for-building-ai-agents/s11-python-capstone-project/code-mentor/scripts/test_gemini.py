"""Quick Gemini connectivity check (reads .env)."""
from app.config import Settings, clear_settings_cache, get_settings
from app.services.llm import LLMClient

MODELS = [
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-1.5-flash",
    "gemini-1.5-flash-8b",
]


def main() -> None:
    clear_settings_cache()
    base = get_settings()
    print(f"gemini_enabled={base.gemini_enabled} ollama_enabled={base.ollama_enabled}")

    for model in MODELS:
        settings = Settings(
            gemini_api_key=base.gemini_api_key,
            gemini_model=model,
            ollama_base_url="",
        )
        client = LLMClient(settings)
        raw, provider = client.complete(
            'Return JSON: {"summary": "ok"}',
            "Reply with summary ok",
        )
        if provider == "gemini":
            print(f"OK model={model} preview={raw[:80]!r}")
            return
        print(f"SKIP model={model} (fell back to {provider})")


if __name__ == "__main__":
    main()
