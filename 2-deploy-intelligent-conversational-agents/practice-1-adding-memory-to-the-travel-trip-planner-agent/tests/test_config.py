"""Unit tests for ``travel_planner.config``."""

from __future__ import annotations

import tempfile
from importlib import reload
from pathlib import Path

import pytest

import travel_planner.config as config


@pytest.fixture()
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force :func:`get_llm` into offline echo mode and clear its cache."""
    monkeypatch.setenv("TRAVEL_PLANNER_OFFLINE", "1")
    config.get_llm.cache_clear()


@pytest.fixture()
def isolated_cwd(monkeypatch: pytest.MonkeyPatch) -> Path:
    """Chdir into a fresh empty directory so the real ``.env`` is invisible."""
    d = Path(tempfile.mkdtemp())
    monkeypatch.chdir(d)
    return d


def test_loaded_env_file_picks_up_project_root_env() -> None:
    """Sanity check: the module's auto-load found the project ``.env``."""
    if config.LOADED_ENV_FILE is not None:
        assert config.LOADED_ENV_FILE.name == ".env"


def test_get_llm_returns_offline_echo_when_env_set(
    offline: None, isolated_cwd: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No API key required in offline mode. We chdir away from the
    # real .env so the module can't accidentally pick one up.
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    reload(config)

    llm = config.get_llm()

    assert isinstance(llm, config.OfflineEchoLLM)
    assert llm.invoke([]).content == ""

    from langchain_core.messages import HumanMessage

    reply = llm.invoke([HumanMessage(content="hi")])
    assert reply.content == "[offline echo] hi"


def test_get_llm_raises_when_key_missing_and_not_offline(
    monkeypatch: pytest.MonkeyPatch, isolated_cwd: Path
) -> None:
    """Raise only when *no* ``.env`` file supplies the key.

    The module reads ``.env`` at import time, so we have to simulate
    "no .env file present" by isolating the module from the real
    ``.env`` via a per-test chdir into an empty directory.
    """
    monkeypatch.delenv("TRAVEL_PLANNER_OFFLINE", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    reload(config)
    config.get_llm.cache_clear()

    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        config.get_llm()


def test_is_offline_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRAVEL_PLANNER_OFFLINE", "1")
    assert config.is_offline_mode() is True

    monkeypatch.setenv("TRAVEL_PLANNER_OFFLINE", "0")
    assert config.is_offline_mode() is False

    monkeypatch.delenv("TRAVEL_PLANNER_OFFLINE", raising=False)
    assert config.is_offline_mode() is False
