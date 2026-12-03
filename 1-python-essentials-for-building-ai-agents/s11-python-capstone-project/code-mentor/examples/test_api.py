#!/usr/bin/env python3
"""
Code Mentor API test script — text (JSON) and file (multipart) examples.

Prerequisites:
  1. Start the server:  uv run uvicorn app.main:app --reload --port 8000
  2. Run from project root:  uv run python examples/test_api.py

Uses mock LLM responses when GEMINI_API_KEY and Ollama are unavailable.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

BASE_URL = "http://127.0.0.1:8000"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLES_DIR = Path(__file__).resolve().parent / "samples"


def print_section(title: str) -> None:
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)


def print_response(label: str, response: requests.Response) -> None:
    print(f"\n--- {label} ---")
    print(f"Status: {response.status_code}")
    try:
        data = response.json()
        print(json.dumps(data, indent=2))
    except json.JSONDecodeError:
        print(response.text)


def check_server() -> bool:
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=5)
        r.raise_for_status()
        print("Server health:", r.json())
        return True
    except requests.RequestException as exc:
        print(f"Cannot reach {BASE_URL}/health — start the server first.\n  {exc}")
        return False


# ---------------------------------------------------------------------------
# TEXT INPUT — POST /api/v1/analyze (JSON body)
# ---------------------------------------------------------------------------

def test_analyze_text_explain() -> None:
    payload = {
        "code": "for i in range(10):\n    print(i)",
        "language": "python",
        "action": "explain",
        "experience_level": "beginner",
        "user_id": "dev-001",
        "context": "Learning Python basics",
    }
    r = requests.post(f"{BASE_URL}/api/v1/analyze", json=payload, timeout=60)
    print_response("Text — explain (beginner Python loop)", r)


def test_analyze_text_debug() -> None:
    payload = {
        "code": (
            "def divide(a, b):\n"
            "    return a / b\n\n"
            "def average(numbers):\n"
            "    total = sum(numbers)\n"
            "    return divide(total, len(numbers))\n\n"
            "print(average([]))"
        ),
        "language": "python",
        "action": "debug",
        "experience_level": "intermediate",
        "user_id": "dev-001",
        "context": "Getting ZeroDivisionError when list is empty",
    }
    r = requests.post(f"{BASE_URL}/api/v1/analyze", json=payload, timeout=60)
    print_response("Text — debug (ZeroDivisionError)", r)


def test_analyze_text_improve() -> None:
    payload = {
        "code": (
            "def f(x):\n"
            "    r=[]\n"
            "    for i in range(len(x)):\n"
            "        if x[i]%2==0:\n"
            "            r.append(x[i]*2)\n"
            "        else:\n"
            "            r.append(x[i])\n"
            "    return r"
        ),
        "language": "python",
        "action": "improve",
        "experience_level": "advanced",
        "user_id": "dev-002",
    }
    r = requests.post(f"{BASE_URL}/api/v1/analyze", json=payload, timeout=60)
    print_response("Text — improve (refactor loop)", r)


# ---------------------------------------------------------------------------
# FILE INPUT — POST /api/v1/analyze/file (multipart/form-data)
# ---------------------------------------------------------------------------

def test_analyze_file_debug() -> None:
    file_path = SAMPLES_DIR / "buggy_divide.py"
    with file_path.open("rb") as fh:
        r = requests.post(
            f"{BASE_URL}/api/v1/analyze/file",
            files={"file": (file_path.name, fh, "text/plain")},
            data={
                "action": "debug",
                "experience_level": "beginner",
                "user_id": "dev-001",
                "context": "App crashes on empty input list",
            },
            timeout=60,
        )
    print_response(f"File — debug ({file_path.name})", r)


def test_analyze_file_improve() -> None:
    file_path = SAMPLES_DIR / "messy_loop.py"
    with file_path.open("rb") as fh:
        r = requests.post(
            f"{BASE_URL}/api/v1/analyze/file",
            files={"file": (file_path.name, fh, "text/plain")},
            data={
                "action": "improve",
                "experience_level": "intermediate",
                "user_id": "dev-002",
            },
            timeout=60,
        )
    print_response(f"File — improve ({file_path.name})", r)


def test_analyze_file_explain_js() -> None:
    """Language auto-detected from .js extension when omitted."""
    file_path = SAMPLES_DIR / "greet.js"
    with file_path.open("rb") as fh:
        r = requests.post(
            f"{BASE_URL}/api/v1/analyze/file",
            files={"file": (file_path.name, fh, "text/plain")},
            data={
                "action": "explain",
                "experience_level": "beginner",
            },
            timeout=60,
        )
    print_response(f"File — explain JS auto-detect ({file_path.name})", r)


# ---------------------------------------------------------------------------
# FEEDBACK & PROFILE
# ---------------------------------------------------------------------------

def test_feedback_and_profile() -> None:
    feedback = {
        "user_id": "dev-001",
        "rating": 5,
        "helpful": True,
        "preferred_style": "concise",
        "comment": "Debug suggestion was very helpful",
    }
    r = requests.post(f"{BASE_URL}/api/v1/feedback", json=feedback, timeout=10)
    print_response("Feedback", r)

    r = requests.get(f"{BASE_URL}/api/v1/profile/dev-001", timeout=10)
    print_response("Profile (dev-001)", r)


def main() -> int:
    print_section("Code Mentor API — Text & File Examples")
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Base URL:     {BASE_URL}")

    if not check_server():
        return 1

    print_section("1. TEXT INPUT — POST /api/v1/analyze")
    test_analyze_text_explain()
    test_analyze_text_debug()
    test_analyze_text_improve()

    print_section("2. FILE INPUT — POST /api/v1/analyze/file")
    test_analyze_file_debug()
    test_analyze_file_improve()
    test_analyze_file_explain_js()

    print_section("3. FEEDBACK & PROFILE")
    test_feedback_and_profile()

    print("\nDone.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
