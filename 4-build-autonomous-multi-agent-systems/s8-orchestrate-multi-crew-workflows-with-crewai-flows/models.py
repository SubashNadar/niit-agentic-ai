from pydantic import BaseModel, Field
from typing import Optional

# Step 1 - Flow state: holds the inputs and outputs of a single screening run.
class ResumeFlowState(BaseModel):
    """Flow state model for resume screening."""
    candidate_name: str = Field(default="", description="Name of the candidate")
    resume_text: str = Field(default="", description="Raw resume text")
    applying_for: str = Field(default="", description="Role the candidate is applying for")
    classified_role: str = Field(default="", description="Role inferred from the resume")
    justification: str = Field(default="", description="Evaluator feedback")
    evaluator_role: str = Field(default="", description="Title of the evaluator that ran")

# Step 2 - API input payload.
class ResumeRequest(BaseModel):
    """Request model for resume screening."""
    candidate_name: str = Field(..., min_length=1, description="Candidate's full name")
    resume_text: str = Field(..., min_length=1, description="Full text of the resume")
    applying_for: str = Field(..., min_length=1, description="Position being applied for")

# Step 3 - Structured API response.
class ResumeResponse(BaseModel):
    """Response model for resume screening."""
    success: bool
    candidate_name: str
    classified_role: Optional[str] = None
    evaluator: Optional[str] = None
    feedback: Optional[str] = None
