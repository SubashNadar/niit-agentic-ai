from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ExperienceLevel(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"


class MentorAction(str, Enum):
    explain = "explain"
    debug = "debug"
    improve = "improve"
    best_practices = "best_practices"
    full_review = "full_review"


class AnalyzeRequest(BaseModel):
    code: str = Field(..., min_length=1, description="Source code to analyze")
    language: str = Field(
        default="python",
        description="Programming language (python, java, javascript, etc.)",
    )
    action: MentorAction = Field(
        default=MentorAction.full_review,
        description="Type of assistance requested",
    )
    experience_level: ExperienceLevel = Field(
        default=ExperienceLevel.intermediate,
        description="Tailors explanation depth",
    )
    user_id: Optional[str] = Field(
        default=None,
        description="Optional user id for personalized guidance",
    )
    context: Optional[str] = Field(
        default=None,
        description="Extra context: error message, framework, goal",
    )


class CodeIssue(BaseModel):
    severity: str = Field(description="error | warning | info")
    line_hint: Optional[str] = None
    message: str
    suggestion: Optional[str] = None


class SnippetSuggestion(BaseModel):
    title: str
    code: str
    rationale: str


class AnalyzeResponse(BaseModel):
    action: MentorAction
    language: str
    summary: str
    explanation: str
    issues: list[CodeIssue] = Field(default_factory=list)
    improved_code: Optional[str] = None
    best_practices: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)
    snippets: list[SnippetSuggestion] = Field(default_factory=list)
    provider: str = Field(description="LLM provider used (gemini | ollama | mock)")
    personalized_note: Optional[str] = None


class FeedbackRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    session_id: Optional[str] = None
    rating: int = Field(..., ge=1, le=5, description="1–5 usefulness rating")
    helpful: bool = True
    comment: Optional[str] = None
    preferred_style: Optional[str] = Field(
        default=None,
        description="e.g. concise, detailed, examples-heavy",
    )


class FeedbackResponse(BaseModel):
    message: str
    user_id: str
    profile_updated: bool


class UserProfile(BaseModel):
    user_id: str
    experience_level: ExperienceLevel = ExperienceLevel.intermediate
    preferred_style: str = "balanced"
    languages_used: list[str] = Field(default_factory=list)
    feedback_count: int = 0
    average_rating: float = 0.0
