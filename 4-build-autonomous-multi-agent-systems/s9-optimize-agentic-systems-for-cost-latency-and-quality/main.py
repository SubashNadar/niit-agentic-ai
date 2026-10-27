import os
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from openai import OpenAI
from dotenv import load_dotenv
from router import assess_complexity

load_dotenv()

# ---------- Configuration & Clients ----------
# LiteLLM already handles the model routing via config
LITELLM_GATEWAY_URL = "http://localhost:4000/v1"

# Initialize the OpenAI client pointing to the LiteLLM Gateway
client = OpenAI(api_key=os.getenv("LITELLM_API_KEY", "local-testing-key"), base_url=LITELLM_GATEWAY_URL)

app = FastAPI(title="Support Gateway Router")

# ---------- Schema ----------
# Define the Pydantic model for the incoming request (TicketRequest)
# It should ONLY take a 'description' field.
class TicketRequest(BaseModel):
    description: str

# ---------- Core Logic ----------

@app.post("/resolve")
async def resolve_ticket(ticket: TicketRequest):
    """
    TASK 2: Implement the Gateway Router Logic.

    Steps:
    1. Call the 'assess_complexity' function from router.py.
    2. Determine which model tier to use:
       - complexity == "complex" -> "complex-agent"
       - complexity == "simple"  -> "simple-agent"
    3. Call the LiteLLM Gateway via the OpenAI client.
    4. Return the resolution and the routing metadata.
    """

    # Step 1: Assess ticket complexity using heuristics
    complexity_assessment = assess_complexity(ticket.description)

    # Step 2: Determine which model tier to use based on complexity
    routed_model_tier = "complex-agent" if complexity_assessment == "complex" else "simple-agent"

    try:
        # Step 3: Call the LiteLLM Gateway via the OpenAI client
        response = client.chat.completions.create(
            model=routed_model_tier,
            messages=[
                {
                    "role": "system",
                    "content": "You are a professional customer support assistant. Provide helpful and concise resolutions."
                },
                {
                    "role": "user",
                    "content": ticket.description
                }
            ]
        )

        # Step 4: Extract the resolution and return it with the routing metadata
        resolution = response.choices[0].message.content

        return {
            "complexity_assessment": complexity_assessment,
            "routed_model_tier": routed_model_tier,
            "resolution": resolution
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gateway Error: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
