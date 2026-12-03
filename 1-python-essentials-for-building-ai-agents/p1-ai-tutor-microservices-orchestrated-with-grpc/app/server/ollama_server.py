import concurrent.futures
import logging
import httpx
import grpc
from app.proto import ollama_service_pb2, ollama_service_pb2_grpc

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)


class OllamaServiceServicer(ollama_service_pb2_grpc.OllamaServiceServicer):

    def GenerateExplanation(self, request, context):
        try:
            # Build the full prompt by combining system + user prompts
            full_prompt = f"{request.system_prompt}\n\n{request.user_prompt}"

            logger.info(
                f"[OllamaServer] GenerateExplanation called with "
                f"model={request.model_name!r}, "
                f"system_prompt_len={len(request.system_prompt)}, "
                f"user_prompt_len={len(request.user_prompt)}"
            )

            response = httpx.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": request.model_name,   # matches proto field
                    "prompt": full_prompt,          # Ollama REST API expects "prompt"
                    "stream": False,
                },
                timeout=300.0,
            )
            response.raise_for_status()
            data = response.json()
            explanation = data.get("response", "")
            logger.info("[OllamaServer] Ollama HTTP call succeeded.")

            return ollama_service_pb2.OllamaResponse(
                explanation=explanation,
                success=True,
                error_message="",
            )

        except httpx.HTTPStatusError as e:
            msg = f"Ollama HTTP error {e.response.status_code}: {e.response.text}"
            logger.error(f"[OllamaServer] {msg}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(msg)
            return ollama_service_pb2.OllamaResponse(
                explanation="",
                success=False,
                error_message=msg,
            )

        except httpx.TimeoutException as e:
            msg = f"Ollama HTTP request timed out: {e}"
            logger.error(f"[OllamaServer] {msg}")
            context.set_code(grpc.StatusCode.DEADLINE_EXCEEDED)
            context.set_details(msg)
            return ollama_service_pb2.OllamaResponse(
                explanation="",
                success=False,
                error_message=msg,
            )

        except Exception as e:
            msg = f"Unexpected error calling Ollama: {e}"
            logger.error(f"[OllamaServer] {msg}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(msg)
            return ollama_service_pb2.OllamaResponse(
                explanation="",
                success=False,
                error_message=msg,
            )


def serve():
    server = grpc.server(concurrent.futures.ThreadPoolExecutor(max_workers=10))
    ollama_service_pb2_grpc.add_OllamaServiceServicer_to_server(
        OllamaServiceServicer(), server
    )
    server.add_insecure_port("[::]:50052")
    logger.info("🚀 Ollama gRPC Service starting on port 50052...")
    server.start()
    server.wait_for_termination()


if __name__ == "__main__":
    serve()