import ast
from typing import Optional

EXTENSION_TO_LANGUAGE = {
    ".py": "python",
    ".java": "java",
    ".js": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".jsx": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".cpp": "cpp",
    ".c": "c",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".kt": "kotlin",
    ".swift": "swift",
}


def detect_language_from_filename(filename: str) -> str:
    lower = filename.lower()
    for ext, lang in EXTENSION_TO_LANGUAGE.items():
        if lower.endswith(ext):
            return lang
    return "unknown"


def validate_code_input(code: str, language: str) -> list[str]:
    """Lightweight pre-checks before sending code to the LLM."""
    warnings: list[str] = []
    stripped = code.strip()
    if not stripped:
        warnings.append("Code input is empty.")
        return warnings
    if len(stripped) > 50_000:
        warnings.append("Code exceeds recommended size; analysis may be truncated.")
    if language.lower() == "python":
        try:
            ast.parse(stripped)
        except SyntaxError as exc:
            warnings.append(f"Python syntax error detected: {exc.msg} (line {exc.lineno})")
    return warnings


def truncate_code(code: str, max_chars: int = 12_000) -> str:
    if len(code) <= max_chars:
        return code
    half = max_chars // 2
    return (
        code[:half]
        + "\n\n# ... [truncated for analysis] ...\n\n"
        + code[-half:]
    )
