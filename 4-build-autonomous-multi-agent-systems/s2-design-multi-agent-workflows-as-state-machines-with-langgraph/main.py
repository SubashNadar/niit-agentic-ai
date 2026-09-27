from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

from graph.build_graph import build_graph

load_dotenv()

app = FastAPI(
    title="Loan Application Assessment API",
    description="Multi-Agent Loan Application Assessment System using LangGraph",
    version="1.0"
)

graph = build_graph()


class LoanApplicationRequest(BaseModel):
    """
    Request model for loan application assessment.
    """
    loan_purpose: str
    credit_score: int = 0
    monthly_income: float = 0
    property_value: float = 0
    property_address: str = ""
    vehicle_make: str = ""
    vehicle_model: str = ""
    vehicle_value: float = 0


@app.post("/assess-loan")
def assess_loan(request: LoanApplicationRequest):
    """
    Assess a loan application using the multi-agent workflow.
    """
    initial_state = {
        "loan_type": "",
        "applicant_info": request.model_dump(),
        "findings": [],
        "final_decision": "",
    }

    try:
        result = graph.invoke(initial_state)
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Loan assessment failed: {e}")

    # Deduplicate findings (workaround for state merge), preserving order
    findings = list(dict.fromkeys(result.get("findings", [])))

    return {
        "loan_type": result.get("loan_type", ""),
        "findings": findings,
        "final_decision": result.get("final_decision", ""),
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
