import logging

from app.config import Settings, get_settings
from app.models.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    CodeIssue,
    MentorAction,
    SnippetSuggestion,
)
from app.services.llm import LLMClient, LLMError, parse_llm_json
from app.services.user_profile import UserProfileStore, profile_store
from app.utils.code_parser import truncate_code, validate_code_input

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are Code Mentor, an expert AI pair programmer.
Respond ONLY with valid JSON matching this schema:
{
  "summary": "string — 1-2 sentence overview",
  "explanation": "string — clear explanation tailored to experience level",
  "issues": [{"severity": "error|warning|info", "line_hint": "string|null", "message": "string", "suggestion": "string|null"}],
  "improved_code": "string|null — rewritten code when action is improve or full_review",
  "best_practices": ["string"],
  "alternatives": ["string — alternative approaches"],
  "snippets": [{"title": "string", "code": "string", "rationale": "string"}]
}
Be constructive, security-aware, and precise. Do not invent file paths."""

ACTION_INSTRUCTIONS = {
    MentorAction.explain: "Focus on explaining what the code does step by step.",
    MentorAction.debug: "Focus on finding bugs, logic errors, and fixes.",
    MentorAction.improve: "Focus on cleaner, more efficient code; provide improved_code.",
    MentorAction.best_practices: "Focus on style, security, maintainability, and patterns.",
    MentorAction.full_review: "Provide explanation, issues, improvements, and best practices.",
}


class MentorService:
    def __init__(
        self,
        settings: Settings | None = None,
        llm: LLMClient | None = None,
        profiles: UserProfileStore | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.llm = llm or LLMClient(self.settings)
        self.profiles = profiles or profile_store

    def analyze(self, request: AnalyzeRequest) -> AnalyzeResponse:
        pre_warnings = validate_code_input(request.code, request.language)
        code = truncate_code(request.code)

        if request.user_id:
            self.profiles.record_language(request.user_id, request.language)
            self.profiles.get_or_create(request.user_id, request.experience_level)

        personalization = self.profiles.personalization_hint(request.user_id)
        user_prompt = self._build_user_prompt(request, code, pre_warnings, personalization)

        try:
            raw, provider = self.llm.complete(SYSTEM_PROMPT, user_prompt)
            data = parse_llm_json(raw)
        except (LLMError, Exception) as exc:
            logger.exception("Analysis failed: %s", exc)
            return self._fallback_response(request, pre_warnings, str(exc))

        issues = [
            CodeIssue(**item) if isinstance(item, dict) else CodeIssue(severity="info", message=str(item))
            for item in data.get("issues", [])
        ]
        for warning in pre_warnings:
            issues.insert(0, CodeIssue(severity="warning", message=warning))

        snippets = [
            SnippetSuggestion(**s) for s in data.get("snippets", []) if isinstance(s, dict)
        ]

        return AnalyzeResponse(
            action=request.action,
            language=request.language,
            summary=data.get("summary", "Analysis complete."),
            explanation=data.get("explanation", ""),
            issues=issues,
            improved_code=data.get("improved_code"),
            best_practices=data.get("best_practices", []),
            alternatives=data.get("alternatives", []),
            snippets=snippets,
            provider=provider,
            personalized_note=personalization,
        )

    def _build_user_prompt(
        self,
        request: AnalyzeRequest,
        code: str,
        pre_warnings: list[str],
        personalization: str | None,
    ) -> str:
        parts = [
            f"Action: {request.action.value}",
            f"Instruction: {ACTION_INSTRUCTIONS[request.action]}",
            f"Language: {request.language}",
            f"Experience level: {request.experience_level.value}",
        ]
        if request.context:
            parts.append(f"Additional context: {request.context}")
        if personalization:
            parts.append(f"User profile: {personalization}")
        if pre_warnings:
            parts.append(f"Pre-check warnings: {'; '.join(pre_warnings)}")
        parts.append(f"Code:\n```\n{code}\n```")
        return "\n".join(parts)

    def _fallback_response(
        self,
        request: AnalyzeRequest,
        pre_warnings: list[str],
        error: str,
    ) -> AnalyzeResponse:
        issues = [CodeIssue(severity="warning", message=w) for w in pre_warnings]
        issues.append(
            CodeIssue(
                severity="error",
                message="LLM analysis unavailable",
                suggestion="Check GEMINI_API_KEY or start Ollama, then retry.",
            )
        )
        return AnalyzeResponse(
            action=request.action,
            language=request.language,
            summary="Analysis could not be completed.",
            explanation=f"Error: {error}",
            issues=issues,
            provider="none",
        )
