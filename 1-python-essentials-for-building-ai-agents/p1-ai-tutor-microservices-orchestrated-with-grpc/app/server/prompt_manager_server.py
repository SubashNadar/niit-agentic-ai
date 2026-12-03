import concurrent.futures
import logging
import grpc
from app.proto import prompts_pb2, prompts_pb2_grpc

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)


class PromptManagerServicer(prompts_pb2_grpc.PromptManagerServicer):
    def __init__(self):
        self.db = {
            "RAG": {
                "system_prompt": "You are an expert AI engineer. Explain Retrieval-Augmented Generation (RAG) clearly with an analogy.",
                "user_prompt": "Explain what RAG is, how it utilizes vector databases, and why it prevents LLM hallucinations."
            },
            "gRPC": {
                "system_prompt": "You are a backend architect. Explain gRPC clearly.",
                "user_prompt": "Explain what gRPC is, how it uses HTTP/2, and why Protocol Buffers make it performant."
            }
        }

    def GetPrompt(self, request, context):
        concept = request.concept
        logger.info(f"[PromptServer] GetPrompt called for concept: {concept!r}")

        try:
            prompt_data = self.db.get(concept, {
                "system_prompt": f"You are a helpful AI tutor teaching a student about {concept}.",
                "user_prompt": f"Provide a comprehensive, easy-to-understand explanation of {concept}."
            })
            logger.info(f"[PromptServer] Returning prompt for concept: {concept!r}")
            return prompts_pb2.PromptResponse(
                system_prompt=prompt_data["system_prompt"],
                user_prompt=prompt_data["user_prompt"]
            )

        except Exception as e:
            msg = f"Unexpected error building prompt for {concept!r}: {e}"
            logger.error(f"[PromptServer] {msg}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(msg)
            return prompts_pb2.PromptResponse(
                system_prompt=f"You are a helpful AI tutor.",
                user_prompt=f"Explain {concept}."
            )


def serve():
    server = grpc.server(concurrent.futures.ThreadPoolExecutor(max_workers=10))
    prompts_pb2_grpc.add_PromptManagerServicer_to_server(PromptManagerServicer(), server)
    server.add_insecure_port("[::]:50051")
    logger.info("🚀 Prompt Manager gRPC Server starting on port 50051...")
    server.start()
    server.wait_for_termination()


if __name__ == "__main__":
    serve()