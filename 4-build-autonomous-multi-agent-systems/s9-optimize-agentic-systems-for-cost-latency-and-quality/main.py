import os
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from openai import AsyncOpenAI
from dotenv import load_dotenv
from router import assess_complexity

load_dotenv()

# ---------- Configuration & Clients ----------
# LiteLLM already handles the model routing via config
LITELLM_GATEWAY_URL = "http://localhost:4000/v1"

client = AsyncOpenAI(
    base_url=LITELLM_GATEWAY_URL,
    api_key=os.getenv("LITELLM_API_KEY", "sk-local-dev"),
)

app = FastAPI(title="Support Gateway Router")

# ---------- Schema ----------
class TicketRequest(BaseModel):
    description: str = Field(..., min_length=1)

# ---------- Core Logic ----------

@app.post("/resolve")
async def resolve_ticket(ticket: TicketRequest):
    complexity = assess_complexity(ticket.description)
    model_tier = "complex-agent" if complexity == "complex" else "simple-agent"

    try:
        response = await client.chat.completions.create(
            model=model_tier,
            messages=[
                {
                    "role": "system",
                    "content": "You are a professional customer support assistant. Provide helpful and concise resolutions.",
                },
                {"role": "user", "content": ticket.description},
            ],
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gateway Error: {str(e)}")

    return {
        "complexity_assessment": complexity,
        "routed_model_tier": model_tier,
        "resolution": response.choices[0].message.content,
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
