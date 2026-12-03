from pydantic import BaseModel
from typing import Optional


class ConceptRequest(BaseModel):
    topic: str
    level: Optional[str] = "beginner"


class TutorResponse(BaseModel):
    topic: str
    explanation: str
    model_used: str


class ErrorResponse(BaseModel):
    detail: str
