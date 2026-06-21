# travel_tools.py
"""
Implements:
- Internal Tool: get_destination_info
- External Tool: get_user_location (via apiip.net)
"""


import os
from langchain_openai import ChatOpenAI

from dotenv import load_dotenv


# -------------------------------
# Environment Setup
# -------------------------------
load_dotenv()
API_KEY = os.getenv("APIIP_API_KEY")  # Ensure correct variable name in .env file
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_BASE_URL=os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
GEMINI_MODEL_NAME=os.getenv("GEMINI_MODEL_NAME", "gemini-2.0-flash")
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY is not set")

# -------------------------------
# LLM Initialization
# -------------------------------
llm = ChatOpenAI(
    api_key=GEMINI_API_KEY,
    base_url=GEMINI_BASE_URL,
    model=GEMINI_MODEL_NAME,
)

# -------------------------------
# Task 1: Internal Tool (LLM-powered)
# -------------------------------
#Implement a tool function that validates the destination input, invokes the LLM with a travel 
# prompt, and returns structured JSON with destination info or error messages.
def get_destination_info(destination: str) -> dict:
    """Return travel information for a destination using the LLM.

    Returns a dict with keys: destination, best_months, top_attractions, notable_features, raw_text
    Raises ValueError on invalid input or RuntimeError on LLM failures.
    """
    if not destination or not isinstance(destination, str):
        raise ValueError("destination must be a non-empty string")

    prompt = (
        f"Provide a concise travel summary for the destination '{destination}'."
        " Include: best months to visit (brief), 4-6 top attractions, notable features,"
        " and any practical travel tips. Return the answer as plain text"
    )

    try:
        # Support multiple LangChain LLM call styles
        if hasattr(llm, "invoke"):
            response = llm.invoke(prompt)
            raw = response.content if hasattr(response, "content") else str(response)
        elif hasattr(llm, "predict"):
            raw = llm.predict(prompt)
        elif hasattr(llm, "generate"):
            # Try several input shapes for generate to support multiple LangChain versions.
            gen = None
            last_err = None
            # Prefer a message dict (role/content) which many adapters accept
            try:
                gen = llm.generate([{"role": "user", "content": prompt}])
            except Exception as e:
                last_err = e
                try:
                    gen = llm.generate([prompt])
                except Exception as e2:
                    last_err = e2
                    try:
                        gen = llm.generate(prompt)
                    except Exception as e3:
                        last_err = e3
            if gen is None:
                raise RuntimeError(f"LLM generate call failed: {last_err}")

            # Attempt to extract text from common return shapes
            if hasattr(gen, "generations"):
                try:
                    raw = gen.generations[0][0].text
                except Exception:
                    raw = str(gen)
            elif isinstance(gen, dict) and "choices" in gen:
                try:
                    # OpenAI-style response
                    choice = gen["choices"][0]
                    raw = (choice.get("message") or {}).get("content") or choice.get("text") or str(choice)
                except Exception:
                    raw = str(gen)
            elif isinstance(gen, (list, tuple)) and len(gen) > 0:
                first = gen[0]
                if isinstance(first, dict):
                    raw = first.get("text") or first.get("message") or str(first)
                else:
                    raw = str(first)
            else:
                raw = str(gen)
        else:
            raise RuntimeError("LLM instance has no supported call method")
    except Exception as e:
        raise RuntimeError(f"LLM call failed: {e}")

    # Very small heuristic parsing to produce structured output
    try:
        text = raw if isinstance(raw, str) else str(raw)
        # Attempt to find a "Best months" line
        best_months = None
        top_attractions = []
        notable = None

        for line in text.splitlines():
            low = line.lower()
            if "month" in low and not best_months:
                best_months = line.strip()
            if any(word in low for word in ("attraction", "attractions", "things to do")):
                # split by ':' or '-' or ',' heuristically
                parts = line.split(":", 1)
                maybe = parts[-1] if len(parts) > 1 else parts[0]
                items = [i.strip() for i in maybe.replace("-", ",").split(",") if i.strip()]
                top_attractions.extend(items)
        if not top_attractions:
            # fallback: take first 5 comma-separated phrases from text
            pieces = [p.strip() for p in text.split(",")]
            top_attractions = pieces[1:6] if len(pieces) > 1 else pieces[:5]

        return {
            "destination": destination,
            "best_months": best_months or "",
            "top_attractions": top_attractions,
            "notable_features": notable or "",
            "raw_text": text,
        }
    except Exception as e:
        raise RuntimeError(f"Failed to parse LLM output: {e}")


# -------------------------------
# Task 2: External Tool
# -------------------------------
import requests
import logging

logger = logging.getLogger(__name__)

def get_user_location() -> dict:
    """Retrieve the user's location using a geolocation API with multiple fallbacks.

    Behavior:
    - If `API_KEY` (APIIP_API_KEY) is present, include it in headers (best-effort)
    - Attempt to resolve the public IP, then call a free geolocation fallback
    - Return dict with keys: ip, city, region, country, raw
    """
    try:
        # Step 1: get public IP
        resp = requests.get("https://api.ipify.org?format=json", timeout=5)
        resp.raise_for_status()
        ip = resp.json().get("ip")
    except Exception:
        ip = None

    headers = {}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"

    errors = []

    # Try 1: ipapi.co
    try:
        if ip:
            geo_url = f"https://ipapi.co/{ip}/json/"
        else:
            geo_url = "https://ipapi.co/json/"
        r = requests.get(geo_url, headers=headers, timeout=6)
        r.raise_for_status()
        j = r.json()
        if "error" not in j:
            return {
                "ip": j.get("ip", ip),
                "city": j.get("city"),
                "region": j.get("region"),
                "country": j.get("country_name") or j.get("country"),
                "raw": j,
            }
        else:
            logger.error(f"ipapi.co returned error: {j.get('reason', j)}")
            errors.append(f"ipapi.co returned error: {j.get('reason', j)}")
    except Exception as e:
        logger.error(f"ipapi.co failed: {e}")
        errors.append(f"ipapi.co failed: {e}")

    # Try 2: ip-api.com
    try:
        if ip:
            geo_url = f"http://ip-api.com/json/{ip}"
        else:
            geo_url = "http://ip-api.com/json/"
        r = requests.get(geo_url, timeout=6)
        r.raise_for_status()
        j = r.json()
        if j.get("status") == "success":
            return {
                "ip": j.get("query", ip),
                "city": j.get("city"),
                "region": j.get("regionName") or j.get("region"),
                "country": j.get("country"),
                "raw": j,
            }
        else:
            logger.error(f"ip-api.com returned status: {j.get('status')}")
            errors.append(f"ip-api.com returned status: {j.get('status')}")
    except Exception as e:
        logger.error(f"ip-api.com failed: {e}")
        errors.append(f"ip-api.com failed: {e}")

    # Try 3: freeipapi.com
    try:
        if ip:
            geo_url = f"https://freeipapi.com/api/json/{ip}"
        else:
            geo_url = "https://freeipapi.com/api/json/"
        r = requests.get(geo_url, timeout=6)
        r.raise_for_status()
        j = r.json()
        return {
            "ip": j.get("ipAddress", ip),
            "city": j.get("cityName"),
            "region": j.get("regionName"),
            "country": j.get("countryName"),
            "raw": j,
        }
    except Exception as e:
        logger.error(f"freeipapi.com failed: {e}")
        errors.append(f"freeipapi.com failed: {e}")

    # Fallback default location if all services fail
    return {
        "ip": ip or "127.0.0.1",
        "city": "Mumbai",
        "region": "Maharashtra",
        "country": "India",
        "raw": {"fallback": True, "errors": errors}
    }