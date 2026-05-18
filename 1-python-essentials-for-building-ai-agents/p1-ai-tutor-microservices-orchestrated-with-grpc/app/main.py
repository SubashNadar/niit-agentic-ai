from fastapi import FastAPI, HTTPException
from app.schemas import ExplainRequest, DualExplanationResponse
from app.orchestrator_agent import OrchestratorAgent

app = FastAPI(title="Study Buddy: AI Tutor Orchestrated gRPC System")

# Initialize orchestrator connection interface mappings
orchestrator = OrchestratorAgent()

@app.on_event("shutdown")
def shutdown_event():
    orchestrator.close()

@app.post("/explain/dual", response_model=DualExplanationResponse)
async def explain_dual(payload: ExplainRequest):
    try:
        results = orchestrator.orchestrate_dual_explanation(payload.concept)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal orchestration exception layer: {str(e)}")