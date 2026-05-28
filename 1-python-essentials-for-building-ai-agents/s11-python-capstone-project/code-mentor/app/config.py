from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDER_KEYS = frozenset(
    {
        "",
        "your_gemini_api_key_here",
        "changeme",
        "replace_me",
    }
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    ollama_base_url: str = ""
    ollama_model: str = "llama3.2"
    ollama_model_path: str = ""

    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    @property
    def gemini_enabled(self) -> bool:
        key = self.gemini_api_key.strip()
        return key not in _PLACEHOLDER_KEYS and key.startswith("AIza")

    @property
    def ollama_enabled(self) -> bool:
        return bool(self.ollama_base_url.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()


def clear_settings_cache() -> None:
    """Call after .env changes so the next request reloads settings."""
    get_settings.cache_clear()
