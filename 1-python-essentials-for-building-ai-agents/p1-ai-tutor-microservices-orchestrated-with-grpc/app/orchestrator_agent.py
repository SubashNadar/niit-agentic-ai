import os
import grpc
from dotenv import load_dotenv
# 1. Import the official Google GenAI library
from google import genai
from google.genai import types

from app.proto import prompts_pb2, prompts_pb2_grpc
from app.proto import ollama_service_pb2, ollama_service_pb2_grpc

load_dotenv()

class OrchestratorAgent:
    def __init__(self):
        self.prompt_channel = grpc.insecure_channel('localhost:50051')
        self.prompt_stub = prompts_pb2_grpc.PromptManagerStub(self.prompt_channel)
        
        self.ollama_channel = grpc.insecure_channel('localhost:50052')
        self.ollama_stub = ollama_service_pb2_grpc.OllamaServiceStub(self.ollama_channel)
        
        # 2. Initialize the official GenAI Client using your API key
        self.gemini_key = os.getenv("GEMINI_API_KEY")
        self.client = genai.Client(api_key=self.gemini_key) if self.gemini_key else None
        
        # Use gemini-2.5-flash as the standard, stable model
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    def get_system_prompt(self, concept: str):
        request = prompts_pb2.PromptRequest(concept=concept)
        return self.prompt_stub.GetPrompt(request)

    def call_ollama(self, system_prompt: str, user_prompt: str) -> str:
        request = ollama_service_pb2.OllamaRequest(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model_name="minimax-m2:cloud"
        )
        response = self.ollama_stub.GenerateExplanation(request)
        return response.explanation

    def call_gemini(self, system_prompt: str, user_prompt: str) -> str:
        if not self.client:
            return "Gemini API key is missing. Verify your configuration values inside the local .env."
            
        # 3. Call the direct Google API endpoint with system instructions
        response = self.client.models.generate_content(
            model=self.gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.7,
            ),
        )
        return response.text

    def orchestrate_dual_explanation(self, concept: str) -> dict:
        try:
            prompts = self.get_system_prompt(concept)
            sys_p, usr_p = prompts.system_prompt, prompts.user_prompt
        except Exception as e:
            sys_p, usr_p = f"Explain {concept}", f"Provide information on {concept}"

        gemini_result = {"model": self.gemini_model, "explanation": "", "success": False, "error_message": ""}
        try:
            gemini_result["explanation"] = self.call_gemini(sys_p, usr_p)
            gemini_result["success"] = True
        except Exception as e:
            gemini_result["error_message"] = str(e)

        ollama_result = {"model": "gemma3:270m", "explanation": "", "success": False, "error_message": ""}
        try:
            ollama_result["explanation"] = self.call_ollama(sys_p, usr_p)
            ollama_result["success"] = True
        except Exception as e:
            ollama_result["error_message"] = str(e)

        return {
            "concept": concept,
            "gemini_response": gemini_result,
            "ollama_response": ollama_result
        }

    def close(self):
        self.prompt_channel.close()
        self.ollama_channel.close()