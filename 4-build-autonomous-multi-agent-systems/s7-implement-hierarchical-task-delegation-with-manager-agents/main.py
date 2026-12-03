from fastapi import FastAPI, HTTPException

from models import ExpensePolicyRequest, ExpensePolicyResponse
from services import validate_expense_policy


app = FastAPI(
    title="Expense Policy Validator API",
    description="API for validating an expense claim against a simple company policy using a hierarchical CrewAI crew",
    version="1.0.0",
)


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Expense Policy Validator API",
        "version": "1.0.0",
        "endpoints": {
            "POST /expense/validate": "Validate an expense claim against policy",
            "GET /health": "Health check endpoint",
        },
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "expense-policy-validator"}


@app.post("/expense/validate", response_model=ExpensePolicyResponse)
async def validate_expense(request: ExpensePolicyRequest):
    """Validate an expense claim against policy using the hierarchical crew."""
    if not request.expense_type or not request.expense_type.strip():
        raise HTTPException(status_code=400, detail="expense_type must not be empty")
    if not request.business_purpose or not request.business_purpose.strip():
        raise HTTPException(status_code=400, detail="business_purpose must not be empty")
    if request.amount <= 0:
        raise HTTPException(status_code=400, detail="amount must be greater than 0")
    if request.policy_limit <= 0:
        raise HTTPException(status_code=400, detail="policy_limit must be greater than 0")

    try:
        decision = validate_expense_policy(request)
        return ExpensePolicyResponse(
            success=True,
            decision=decision,
            message="Expense claim validated successfully",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error validating expense: {e}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
