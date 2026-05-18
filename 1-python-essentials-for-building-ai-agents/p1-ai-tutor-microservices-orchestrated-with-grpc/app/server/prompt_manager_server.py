import concurrent.futures
import grpc
from app.proto import prompts_pb2, prompts_pb2_grpc

class PromptManagerServicer(prompts_pb2_grpc.PromptManagerServicer):
    def __init__(self):
        # In-memory mock database of system prompt frameworks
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
        # Default prompt structure if concept is not found in database
        prompt_data = self.db.get(concept, {
            "system_prompt": f"You are a helpful AI tutor teaching a student about {concept}.",
            "user_prompt": f"Provide a comprehensive, easy-to-understand explanation of {concept}."
        })
        
        return prompts_pb2.PromptResponse(
            system_prompt=prompt_data["system_prompt"],
            user_prompt=prompt_data["user_prompt"]
        )

def serve():
    server = grpc.server(concurrent.futures.ThreadPoolExecutor(max_workers=10))
    prompts_pb2_grpc.add_PromptManagerServicer_to_server(PromptManagerServicer(), server)
    server.add_insecure_port('[::]:50051')
    print("🚀 Prompt Manager gRPC Server starting on port 50051...")
    server.start()
    server.wait_for_termination()

if __name__ == '__main__':
    serve()