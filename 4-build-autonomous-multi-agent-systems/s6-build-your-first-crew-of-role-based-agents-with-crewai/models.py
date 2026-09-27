from pydantic import BaseModel, Field


class ProductReviewRequest(BaseModel):
    """Request model for product review analysis."""
    product: str = Field(..., description="Product name to analyze reviews for")


class ProductReviewResponse(BaseModel):
    """Response model for product review analysis."""
    insights: str = Field(..., description="Generated insights report")
    status: str = Field(default="success", description="Status of the analysis")
    message: str = Field(
        default="Review analysis completed successfully",
        description="Human-readable status message",
    )
