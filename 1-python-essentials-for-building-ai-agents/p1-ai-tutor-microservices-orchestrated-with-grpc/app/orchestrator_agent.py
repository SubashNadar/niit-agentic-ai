import os
import logging
import grpc
from dotenv import load_dotenv
from google import genai
from google.genai import types

from app.proto import prompts_pb2, prompts_pb2_grpc
from app.proto import ollama_service_pb2, ollama_service_pb2_grpc

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)


class OrchestratorAgent:
    def __init__(self):
        self.prompt_channel = grpc.insecure_channel("localhost:50051")
        self.prompt_stub = prompts_pb2_grpc.PromptManagerStub(self.prompt_channel)

        self.ollama_channel = grpc.insecure_channel("localhost:50052")
        self.ollama_stub = ollama_service_pb2_grpc.OllamaServiceStub(self.ollama_channel)

        self.gemini_key = os.getenv("GEMINI_API_KEY")
        self.client = genai.Client(api_key=self.gemini_key) if self.gemini_key else None
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # ------------------------------------------------------------------
    # Step 1 — Fetch prompts from Prompt Manager gRPC service
    # ------------------------------------------------------------------
    def get_system_prompt(self, concept: str) -> tuple[str, str]:
        """
        Returns (system_prompt, user_prompt).
        Falls back to generic prompts if the gRPC service is unavailable.
        """
        try:
            logger.info(f"[Orchestrator] Fetching prompts for concept: {concept!r}")
            response = self.prompt_stub.GetPrompt(
                prompts_pb2.PromptRequest(concept=concept),
                timeout=10.0,
            )
            logger.info("[Orchestrator] Prompts fetched successfully.")
            return response.system_prompt, response.user_prompt

        except grpc.RpcError as e:
            logger.error(
                f"[Orchestrator] gRPC error fetching prompts "
                f"(code={e.code()}, details={e.details()})"
            )
            return (
                f"You are a helpful AI tutor.",
                f"Provide a comprehensive explanation of {concept}.",
            )

        except Exception as e:
            logger.error(f"[Orchestrator] Unexpected error fetching prompts: {e}")
            return (
                f"You are a helpful AI tutor.",
                f"Provide a comprehensive explanation of {concept}.",
            )

    # ------------------------------------------------------------------
    # Step 2a — Call Gemini (sync, via google-genai client)
    # ------------------------------------------------------------------
    def call_gemini(self, system_prompt: str, user_prompt: str) -> dict:
        """Returns structured dict with explanation, success, error_message."""
        logger.info("[Orchestrator] Calling Gemini.")
        if not self.client:
            msg = "Gemini API key is missing. Check your .env configuration."
            logger.warning(f"[Orchestrator] {msg}")
            return {"model": self.gemini_model, "explanation": msg,
                    "success": False, "error_message": msg}
        try:
            response = self.client.models.generate_content(
                model=self.gemini_model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.7,
                ),
            )
            logger.info("[Orchestrator] Gemini call succeeded.")
            return {"model": self.gemini_model, "explanation": response.text,
                    "success": True, "error_message": ""}

        except Exception as e:
            msg = str(e)
            logger.error(f"[Orchestrator] Gemini call failed: {msg}")
            return {"model": self.gemini_model,
                    "explanation": "Gemini service is currently unavailable.",
                    "success": False, "error_message": msg}

    # ------------------------------------------------------------------
    # Step 2b — Call Ollama via gRPC
    # ------------------------------------------------------------------
    def call_ollama(self, system_prompt: str, user_prompt: str) -> dict:
        """Returns structured dict with explanation, success, error_message."""
        model_name = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
        logger.info(f"[Orchestrator] Calling Ollama gRPC service (model={model_name!r}).")
        try:
            response = self.ollama_stub.GenerateExplanation(
                ollama_service_pb2.OllamaRequest(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    model_name=model_name,
                ),
                timeout=310.0,
            )

            if response.success:
                logger.info("[Orchestrator] Ollama explanation received successfully.")
                return {"model": model_name, "explanation": response.explanation,
                        "success": True, "error_message": ""}
            else:
                logger.warning(
                    f"[Orchestrator] Ollama returned failure: {response.error_message}"
                )
                return {"model": model_name,
                        "explanation": "Ollama service returned an error.",
                        "success": False, "error_message": response.error_message}

        except grpc.RpcError as e:
            msg = f"gRPC error (code={e.code()}, details={e.details()})"
            logger.error(f"[Orchestrator] Ollama {msg}")
            return {"model": model_name,
                    "explanation": "Ollama service is currently unavailable.",
                    "success": False, "error_message": msg}

        except Exception as e:
            msg = str(e)
            logger.error(f"[Orchestrator] Unexpected Ollama error: {msg}")
            return {"model": model_name,
                    "explanation": "Unexpected error from Ollama.",
                    "success": False, "error_message": msg}

    # ------------------------------------------------------------------
    # Main orchestration entry point
    # ------------------------------------------------------------------
    def orchestrate_dual_explanation(self, concept: str) -> dict:
        """
        Fetches prompts, calls both Gemini and Ollama, returns a unified
        response dict. All failures are captured — never raises.
        """
        logger.info(f"[Orchestrator] Starting dual explanation for concept: {concept!r}")

        # Step 1 — prompts
        sys_p, usr_p = self.get_system_prompt(concept)
        logger.info("[Orchestrator] Prompt step complete.")

        # Step 2a — Gemini
        gemini_result = self.call_gemini(sys_p, usr_p)
        logger.info("[Orchestrator] Gemini step complete.")

        # Step 2b — Ollama
        ollama_result = self.call_ollama(sys_p, usr_p)
        logger.info("[Orchestrator] Ollama step complete.")

        logger.info(
            f"[Orchestrator] Orchestration complete — "
            f"gemini_success={gemini_result['success']}, "
            f"ollama_success={ollama_result['success']}"
        )
        # Return a flat response that matches the API schema (DualExplanationResponse)
        return {
            "gemini_explanation": gemini_result.get("explanation", ""),
            "ollama_explanation": ollama_result.get("explanation", ""),
            "gemini_success": bool(gemini_result.get("success", False)),
            "gemini_error": gemini_result.get("error_message", ""),
            "ollama_success": bool(ollama_result.get("success", False)),
            "ollama_error": ollama_result.get("error_message", ""),
        }

    def close(self):
        self.prompt_channel.close()
        self.ollama_channel.close()