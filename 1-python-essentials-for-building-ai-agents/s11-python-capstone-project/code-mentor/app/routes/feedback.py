from fastapi import APIRouter, HTTPException

from app.models.schemas import FeedbackRequest, FeedbackResponse, UserProfile
from app.services.user_profile import profile_store

router = APIRouter(prefix="/api/v1", tags=["feedback"])


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(request: FeedbackRequest) -> FeedbackResponse:
    """Record user feedback to refine future recommendations."""
    profile_store.apply_feedback(request)
    return FeedbackResponse(
        message="Thank you — your preferences will shape future mentoring.",
        user_id=request.user_id,
        profile_updated=True,
    )


@router.get("/profile/{user_id}", response_model=UserProfile)
async def get_user_profile(user_id: str) -> UserProfile:
    """Return stored personalization profile for a user."""
    profile = profile_store.get(user_id)
    if not profile:
        raise HTTPException(status_code=404, detail="User profile not found")
    return profile
