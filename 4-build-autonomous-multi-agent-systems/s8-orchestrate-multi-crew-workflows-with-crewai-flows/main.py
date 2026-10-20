from fastapi import FastAPI, HTTPException
from models import ResumeRequest, ResumeResponse
from services import process_resume
import logging

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Resume Screening API",
    description="API for screening resumes using CrewAI Flows",
    version="1.0.0"
)

@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {"message": "Resume Screening API Boilerplate is running"}

@app.post("/screen", response_model=ResumeResponse)
async def screen_resume(request: ResumeRequest):
    """
    Screen a resume and provide AI-based feedback.
    """
    # Pydantic enforces min_length, but reject whitespace-only values too.
    if not all(value.strip() for value in (request.candidate_name, request.resume_text, request.applying_for)):
        raise HTTPException(status_code=400, detail="candidate_name, resume_text and applying_for must not be blank")

    try:
        flow, _ = await process_resume(request.candidate_name, request.resume_text, request.applying_for)
    except ValueError as exc:
        # Raised by the service when Azure OpenAI configuration is missing or invalid.
        logger.error("Configuration error while screening resume: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        logger.exception("Resume screening failed")
        raise HTTPException(status_code=500, detail=f"Resume screening failed: {exc}")

    return ResumeResponse(
        success=True,
        candidate_name=flow.state.candidate_name,
        classified_role=flow.state.classified_role,
        evaluator=flow.state.evaluator_role,
        feedback=flow.state.justification,
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
