from pydantic import BaseModel, Field


class ExpensePolicyRequest(BaseModel):
    """Request model for expense policy validation."""

    expense_type: str = Field(
        ..., description="Category of the expense, e.g. 'meals', 'travel', 'lodging'"
    )
    amount: float = Field(..., description="Claimed expense amount")
    policy_limit: float = Field(
        ..., description="Maximum amount allowed by policy for this expense type"
    )
    receipt_provided: bool = Field(
        ..., description="Whether a valid receipt was submitted with the claim"
    )
    business_purpose: str = Field(
        ..., description="Short explanation of the business reason for the expense"
    )


class ExpensePolicyResponse(BaseModel):
    """Response model for expense policy validation."""

    success: bool = Field(..., description="Whether the validation completed successfully")
    decision: str = Field(..., description="Final decision and reasoning from the crew")
    message: str = Field(..., description="Status message about the request")
