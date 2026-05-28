from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.models.schemas import AnalyzeRequest, AnalyzeResponse, ExperienceLevel, MentorAction
from app.services.mentor import MentorService
from app.utils.code_parser import detect_language_from_filename

router = APIRouter(prefix="/api/v1", tags=["mentor"])


def _mentor_service() -> MentorService:
    """Fresh service so LLM client picks up current .env on each request."""
    return MentorService()


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_code(request: AnalyzeRequest) -> AnalyzeResponse:
    """Analyze code from JSON body (text input)."""
    return _mentor_service().analyze(request)


@router.post("/analyze/file", response_model=AnalyzeResponse)
async def analyze_code_file(
    file: UploadFile = File(...),
    action: MentorAction = Form(MentorAction.full_review),
    experience_level: ExperienceLevel = Form(ExperienceLevel.intermediate),
    language: str | None = Form(None),
    user_id: str | None = Form(None),
    context: str | None = Form(None),
) -> AnalyzeResponse:
    """Analyze code uploaded as a file."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    raw = await file.read()
    try:
        code = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="File must be UTF-8 text") from exc

    detected = language or detect_language_from_filename(file.filename)
    request = AnalyzeRequest(
        code=code,
        language=detected,
        action=action,
        experience_level=experience_level,
        user_id=user_id,
        context=context,
    )
    return _mentor_service().analyze(request)
