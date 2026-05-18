import concurrent.futures
import httpx
import grpc
from app.proto import ollama_service_pb2, ollama_service_pb2_grpc

class OllamaServiceServicer(ollama_service_pb2_grpc.OllamaServiceServicer):
    def GenerateExplanation(self, request, context):
        # Prepare the traditional REST payload required by the local Ollama instance
        ollama_url = "http://localhost:11434/api/generate"
        combined_prompt = f"System Instruction: {request.system_prompt}\nUser Request: {request.user_prompt}"
        
        payload = {
            "model": request.model_name,
            "prompt": combined_prompt,
            "stream": False
        }
        
        try:
            # Make the HTTP call to your local running instance of Ollama
            with httpx.Client(timeout=60.0) as client:
                response = client.post(ollama_url, json=payload)
                response.raise_for_status()
                data = response.json()
                explanation_text = data.get("response", "No response content generated.")
        except Exception as e:
            # Propagate error details gracefully within the framework
            explanation_text = f"Ollama local service connection error: {str(e)}"
            
        return ollama_service_pb2.OllamaResponse(explanation=explanation_text)

def serve():
    server = grpc.server(concurrent.futures.ThreadPoolExecutor(max_workers=10))
    ollama_service_pb2_grpc.add_OllamaServiceServicer_to_server(OllamaServiceServicer(), server)
    server.add_insecure_port('[::]:50052')
    print("🚀 Ollama gRPC Service Server starting on port 50052...")
    server.start()
    server.wait_for_termination()

if __name__ == '__main__':
    serve()