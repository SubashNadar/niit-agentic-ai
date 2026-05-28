import json
import logging
import os
import re
import time
from typing import Any

import requests

from app.config import Settings

# Initialize logging early (safe no-op if root already configured by app)
def _ensure_logging_configured() -> None:
    """
    Configure basic logging using environment variables:
      - LOG_LEVEL (INFO by default)
      - LOG_TO_FILE (false by default)
      - LOG_FILE (path when file logging enabled)
    This is a light fallback so module-level logs are visible when the app
    doesn't configure logging before importing this module.
    """
    root = logging.getLogger()
    if root.handlers:
        # app likely configured logging already
        return

    load_level = os.environ.get("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, load_level, logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s", "%Y-%m-%d %H:%M:%S"
    )

    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    root.setLevel(level)
    root.addHandler(console_handler)

    if os.environ.get("LOG_TO_FILE", "false").lower() in ("1", "true", "yes"):
        log_file = os.environ.get("LOG_FILE", "logs/code-mentor.log")
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)


# Load .env if python-dotenv is available (no-op if not)
try:
    from dotenv import load_dotenv
    # prefer project .env
    _env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
    if os.path.exists(_env_path):
        load_dotenv(_env_path)
except Exception:
    pass

# ensure logging configured before module logging occurs
_ensure_logging_configured()

logger = logging.getLogger(__name__)


class LLMError(Exception):
    pass


class LLMClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        # backoff timestamp (epoch seconds) - when set, skip Gemini until this time
        self._gemini_backoff_until = 0.0

        # Prefer explicit Settings attributes, but fall back to environment variables
        # and sensible defaults so timeouts/retries can be tuned without changing code.
        try:
            self.ollama_connect_timeout = float(getattr(settings, "ollama_connect_timeout"))
        except Exception:
            self.ollama_connect_timeout = float(os.environ.get("OLLAMA_CONNECT_TIMEOUT", 5))

        try:
            self.ollama_timeout = float(getattr(settings, "ollama_timeout"))
        except Exception:
            self.ollama_timeout = float(os.environ.get("OLLAMA_TIMEOUT", 120))

        try:
            self.ollama_max_retries = int(getattr(settings, "ollama_max_retries"))
        except Exception:
            self.ollama_max_retries = int(os.environ.get("OLLAMA_MAX_RETRIES", 6))

        # Reuse a session for keep-alive and reduced connection overhead
        self.session = requests.Session()
        # store last error for debugging
        self._last_ollama_error: str | None = None

        # Determine effective enablement using explicit flags if present,
        # but fall back to presence of required config (API key / base URL).
        gem_api_key = getattr(settings, "gemini_api_key", "") or ""
        self.gemini_enabled = bool(getattr(settings, "gemini_enabled", False)) or bool(gem_api_key.strip())

        ollama_base = getattr(settings, "ollama_base_url", "") or ""
        self.ollama_enabled = bool(getattr(settings, "ollama_enabled", False)) or bool(ollama_base.strip())

        logger.debug(
            "LLMClient initialized: gemini_enabled=%s (key_present=%s), "
            "ollama_enabled=%s (base_url=%s), ollama_model=%s, "
            "ollama_connect_timeout=%s, ollama_timeout=%s, ollama_max_retries=%s",
            self.gemini_enabled,
            bool(gem_api_key.strip()),
            self.ollama_enabled,
            ollama_base,
            getattr(settings, "ollama_model", None),
            self.ollama_connect_timeout,
            self.ollama_timeout,
            self.ollama_max_retries,
        )

    def complete(self, system_prompt: str, user_prompt: str) -> tuple[str, str]:
        # Prefer Ollama if configured and reachable (avoid Gemini quota errors)
        if getattr(self, "ollama_enabled", False):
            try:
                conn = self.test_ollama_connection()
                logger.debug("Ollama connection check: %s", conn)
                if conn.get("reachable"):
                    try:
                        return self._ollama_complete(system_prompt, user_prompt), "ollama"
                    except LLMError as exc:
                        # If Ollama fails unexpectedly, log and continue to try other providers
                        logger.warning("Ollama reachable but request failed: %s", exc)
            except Exception as exc:
                logger.debug("Ollama connectivity test raised: %s", exc)

        # skip Gemini temporarily if in backoff due to quota/errors
        now = time.time()
        if self.gemini_enabled and now < getattr(self, "_gemini_backoff_until", 0):
            logger.warning(
                "Skipping Gemini due to recent quota/error; backoff until %s",
                time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self._gemini_backoff_until)),
            )
        else:
            if self.gemini_enabled:
                try:
                    return self._gemini_complete(system_prompt, user_prompt), "gemini"
                except LLMError as exc:
                    # If Gemini returned a quota-related error we've set backoff in _gemini_complete
                    logger.warning("Gemini failed: %s", exc)
            else:
                logger.debug("Skipping Gemini: gemini_enabled is False")

        if self.ollama_enabled:
            try:
                return self._ollama_complete(system_prompt, user_prompt), "ollama"
            except LLMError as exc:
                logger.warning(
                    "Ollama failed: %s; ollama_base_url=%s, ollama_model=%s",
                    exc,
                    getattr(self.settings, "ollama_base_url", None),
                    getattr(self.settings, "ollama_model", None),
                )
        else:
            logger.debug("Skipping Ollama: not enabled or base URL missing")

        logger.info("No LLM provider succeeded; returning mock response")
        return self._mock_complete(user_prompt), "mock"

    def _gemini_complete(self, system_prompt: str, user_prompt: str) -> str:
        model = self.settings.gemini_model.strip()
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.settings.gemini_api_key.strip(),
        }
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "responseMimeType": "application/json",
            },
        }
        response = requests.post(url, json=payload, headers=headers, timeout=90)
        if response.status_code != 200:
            body_snippet = response.text[:1000].replace("\n", " ")
            # detect quota / rate-limit situations and set a short backoff
            if response.status_code == 429 or "Quota exceeded" in body_snippet or "rate limit" in body_snippet.lower():
                backoff_seconds = 300  # 5 minutes; adjust as needed
                self._gemini_backoff_until = time.time() + backoff_seconds
                logger.error("Gemini quota/rate-limit detected; backing off for %s seconds", backoff_seconds)
                raise LLMError(f"Gemini quota/rate-limit: {body_snippet}")
            raise LLMError(f"Gemini API error {response.status_code}: {body_snippet}")
        data = response.json()
        try:
            candidate = data["candidates"][0]
            finish = candidate.get("finishReason", "")
            if finish and finish not in ("STOP", "MAX_TOKENS"):
                logger.warning("Gemini finishReason=%s", finish)
            return candidate["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as exc:
            raise LLMError("Unexpected Gemini response shape") from exc

    def _ollama_complete(self, system_prompt: str, user_prompt: str) -> str:
        base = getattr(self.settings, "ollama_base_url", "") or ""
        if not base.strip():
            raise LLMError("Ollama base URL not configured")
        url = f"{base.rstrip('/')}/api/chat"

        # Defensive: strip model name (remove accidental trailing spaces)
        raw_model = getattr(self.settings, "ollama_model", None)
        model = raw_model.strip() if isinstance(raw_model, str) else raw_model

        payload = {
            "model": model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        max_retries = int(getattr(self, "ollama_max_retries", self.ollama_max_retries))
        backoff = 1.0
        # Use connect/read timeout tuple: (connect_timeout, read_timeout)
        timeout_tuple = (float(getattr(self, "ollama_connect_timeout", self.ollama_connect_timeout)),
                         float(getattr(self, "ollama_timeout", self.ollama_timeout)))

        for attempt in range(1, max_retries + 1):
            start = time.time()
            try:
                logger.debug("Ollama request attempt %s to %s (model=%s)", attempt, url, model)
                response = self.session.post(url, json=payload, timeout=timeout_tuple)
                elapsed = time.time() - start
                logger.debug("Ollama attempt %s elapsed=%.2fs status=%s", attempt, elapsed, response.status_code)
            except requests.RequestException as exc:
                elapsed = time.time() - start
                err_msg = f"Ollama request attempt {attempt} failed after {elapsed:.2f}s: {exc}"
                logger.warning(err_msg)
                self._last_ollama_error = err_msg
                if attempt == max_retries:
                    raise LLMError(f"Ollama connection error after {max_retries} attempts: {exc}") from exc
                # increase backoff (cap to avoid extremely long waits)
                time.sleep(backoff)
                backoff = min(backoff * 2, 20)
                continue

            if response.status_code != 200:
                snippet = response.text[:1000].replace("\n", " ")
                # retry on server (5xx) errors
                if 500 <= response.status_code < 600 and attempt < max_retries:
                    logger.warning("Ollama server error %s, retrying (attempt %s/%s)", response.status_code, attempt, max_retries)
                    self._last_ollama_error = f"HTTP {response.status_code}: {snippet}"
                    time.sleep(backoff)
                    backoff = min(backoff * 2, 20)
                    continue
                raise LLMError(f"Ollama API error {response.status_code}: {snippet}")

            try:
                data = response.json()
            except ValueError as exc:
                body_snippet = response.text[:1000].replace("\n", " ")
                self._last_ollama_error = f"Non-JSON body: {body_snippet}"
                raise LLMError(f"Ollama returned non-JSON body: {body_snippet}") from exc

            try:
                # clear last error on success
                self._last_ollama_error = None
                return data["message"]["content"]
            except (KeyError, IndexError) as exc:
                logger.debug("Unexpected Ollama response JSON: %s", json.dumps(data)[:2000])
                self._last_ollama_error = f"Unexpected JSON shape: {json.dumps(data)[:1000]}"
                raise LLMError("Unexpected Ollama response shape") from exc

    # New helper: quick Ollama connectivity test (useful from a REPL or an endpoint)
    def test_ollama_connection(self) -> dict[str, Any]:
        """
        Returns diagnostic info about Ollama usage:
        - enabled: whether ollama is effectively enabled
        - base_url_present: whether base URL looks set
        - reachable: True if a simple request succeeded (or False with error)
        - last_status / message: status or exception text
        """
        info: dict[str, Any] = {
            "enabled": self.ollama_enabled,
            "base_url": getattr(self.settings, "ollama_base_url", None),
            "model": getattr(self.settings, "ollama_model", None),
            "reachable": False,
            "message": None,
        }
        if not info["enabled"]:
            info["message"] = "Ollama not enabled (missing base URL or flag)"
            return info
        base = info["base_url"]
        if not base:
            info["message"] = "ollama_base_url not configured"
            return info
        # Try a lightweight connectivity check: GET base URL (keep timeout small)
        try:
            resp = self.session.get(base.rstrip("/") or base, timeout=(self.ollama_connect_timeout, 5))
            info["reachable"] = resp.status_code < 400
            info["message"] = f"GET {base} returned {resp.status_code}"
            # include a small snippet for visibility
            if resp.text:
                info["snippet"] = resp.text[:500]
            # include last recorded error so operator sees recent failures
            if getattr(self, "_last_ollama_error", None):
                info["last_error"] = self._last_ollama_error
            return info
        except requests.RequestException as exc:
            info["message"] = f"Connection error: {exc}"
            info["last_error"] = getattr(self, "_last_ollama_error", None)
            return info


def parse_llm_json(raw: str) -> dict[str, Any]:
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise LLMError("LLM returned non-JSON content") from None
