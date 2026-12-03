from fastapi import APIRouter, HTTPException
from typing import Optional, List
from enum import Enum
import logging
from pydantic import BaseModel, Field


# Models
class SentimentLabel(str, Enum):
    """Sentiment classification labels"""
    POSITIVE = "POSITIVE"
    NEGATIVE = "NEGATIVE"
    NEUTRAL = "NEUTRAL"
    MIXED = "MIXED"


class ReviewRequest(BaseModel):
    """Request model for single review analysis"""
    review_text: str = Field(..., min_length=1, max_length=5000, description="Product review text to analyze")
    product_id: Optional[str] = Field(None, description="Optional product identifier")
    product_name: Optional[str] = Field(None, description="Optional product name for context")


class SentimentAnalysisResult(BaseModel):
    """Single review analysis result"""
    review_text: str
    sentiment: SentimentLabel
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score between 0 and 1")
    model_used: str
    product_id: Optional[str] = None
    product_name: Optional[str] = None
    aspects: Optional[List[str]] = Field(None, description="Key aspects mentioned in the review")


class SentimentResponse(BaseModel):
    """Single review analysis response"""
    result: SentimentAnalysisResult




# AgentService import 
from main.services.agent_service import AgentService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["reviews"])

# Global agent service
agent_service: Optional[AgentService] = None


def set_agent_service(service: AgentService):
    """Set the global agent service instance"""
    global agent_service
    agent_service = service


@router.post("/reviews/analyze", response_model=SentimentResponse)
async def analyze_review(request: ReviewRequest):
    """
    Analyze sentiment of a single product review.
    
    Returns sentiment classification (POSITIVE/NEGATIVE/NEUTRAL/MIXED),
    confidence score, model used, and key aspects mentioned in the review.
    """
    if agent_service is None or not agent_service.is_initialized():
        raise HTTPException(status_code=503, detail="Service not ready. Please wait for initialization.")

    try:
        result = await agent_service.analyze_review_sentiment(
            review_text=request.review_text,
            product_id=request.product_id,
            product_name=request.product_name
        )

        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error", "Analysis failed"))

        return SentimentResponse(
            result=SentimentAnalysisResult(
                review_text=request.review_text,
                sentiment=result.get("sentiment"),
                confidence=result.get("confidence"),
                model_used=result.get("model_used"),
                product_id=result.get("product_id"),
                product_name=result.get("product_name"),
                aspects=result.get("aspects")
            )
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")