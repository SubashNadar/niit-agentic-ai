import logging
import re
from typing import Dict, Any, Optional, List
from main.services.mcp_client import HuggingFaceMCPService
from main.services.agent_factory import create_agent
from main.tools.custom_tools import custom_inference_tool
from llama_index.core.workflow import Context
from main.routes.routes import SentimentLabel

logger = logging.getLogger(__name__)


class AgentService:
    """Service to manage agent lifecycle and execute product review sentiment analysis"""
    
    def __init__(self):
        self.agent = None
        self.tools = []
        self._initialized = False
        self._mcp_connected = False
    
    async def initialize(self):
        """
        Initialize MCP connection and agent.
        """
        if self._initialized:
            logger.info("Agent already initialized")
            return

        try:
            mcp_service = HuggingFaceMCPService()

            self.tools = await mcp_service.load_tools(allowed_tools=None)
            logger.info(f"Loaded {len(self.tools)} MCP tools")

            self.tools.append(custom_inference_tool)
            logger.info("Added hf_inference custom tool")

            self.agent = create_agent(self.tools, verbose=False)

            self._initialized = True
            self._mcp_connected = True
            logger.info("Agent service initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize agent service: {e}", exc_info=True)
            raise
    
    def is_initialized(self) -> bool:
        """Check if agent is initialized"""
        return self._initialized and self.agent is not None
    
    def is_mcp_connected(self) -> bool:
        """Check if MCP server is connected"""
        return self._mcp_connected
    
    def get_tools_count(self) -> int:
        """Get number of loaded tools"""
        return len(self.tools)
    
    async def analyze_review_sentiment(
        self, 
        review_text: str, 
        product_id: Optional[str] = None,
        product_name: Optional[str] = None,
        verbose: bool = False
    ) -> Dict[str, Any]:
        """
        Analyze sentiment of a product review using MCP workflow.
        
        Args:
            review_text: Product review text to analyze
            product_id: Optional product identifier
            product_name: Optional product name for context
            verbose: Show detailed agent reasoning
            
        Returns:
            Dict with sentiment, confidence, model_used, aspects, and success status
        """
        if not self.is_initialized():
            raise RuntimeError("Agent service not initialized")

        product_context = ""
        if product_name:
            product_context += f" for product: {product_name}"
        if product_id:
            product_context += f" (ID: {product_id})"

        prompt = f"""Analyze the sentiment of the following product review{product_context}.

Review: "{review_text}"

You MUST use tools to complete this task. Do not answer from your own judgment alone.

Instructions:
1. Use the 'model_search' MCP tool to find a suitable sentiment analysis model on Hugging Face (do not hardcode a model ID).
2. Use the 'hf_inference' tool with the discovered model_id and the review text to run inference. This step is mandatory - never skip straight to a final answer without calling 'hf_inference' at least once.
3. If the model fails, use 'model_search' again to find a different model and retry.
4. Identify key aspects mentioned in the review (e.g., price, quality, delivery, customer service).
5. Based on the actual inference results returned by the tool, determine the overall sentiment as one of: POSITIVE, NEGATIVE, NEUTRAL, MIXED.

Respond in EXACTLY this format at the end of your answer:
Sentiment: <POSITIVE|NEGATIVE|NEUTRAL|MIXED>
Confidence: <float between 0 and 1>
Model: <model_id used>
Aspects: <comma-separated list of aspects, or none>
"""

        try:
            ctx = Context(self.agent)
            handler = self.agent.run(prompt, ctx=ctx)
            response = await handler
            response_text = str(response)

            result = self._parse_response(response_text, review_text, product_id, product_name)

            if result:
                result["success"] = True
                return result

            return {
                "sentiment": SentimentLabel.NEUTRAL,
                "confidence": 0.0,
                "model_used": "parsing_failed",
                "aspects": [],
                "success": False,
                "error": "Failed to parse agent response",
                "raw_response": response_text
            }
        except Exception as e:
            logger.error(f"Error during sentiment analysis: {e}", exc_info=True)
            return {
                "sentiment": SentimentLabel.NEUTRAL,
                "confidence": 0.0,
                "model_used": "error",
                "aspects": [],
                "success": False,
                "error": str(e)
            }
    
    
    
    def _parse_response(self, response: str, review_text: str, product_id: Optional[str], product_name: Optional[str]) -> Optional[Dict[str, Any]]:
        """
        Parse agent response to extract sentiment, confidence, model, and aspects.
        
        Note: The underscore prefix (_) indicates this is a private/internal method.
        It's not part of the public API and should only be called from within this class.
        """
        try:
            sentiment_match = re.search(r"Sentiment:\s*([A-Za-z]+)", response, re.IGNORECASE)
            confidence_match = re.search(r"Confidence:\s*([0-9]*\.?[0-9]+)", response, re.IGNORECASE)
            model_match = re.search(r"Model:\s*([^\n\r]+)", response, re.IGNORECASE)
            aspects_match = re.search(r"Aspects:\s*([^\n\r]+)", response, re.IGNORECASE)

            if not sentiment_match:
                return None

            sentiment_str = sentiment_match.group(1).strip().upper()
            try:
                sentiment = SentimentLabel(sentiment_str)
            except ValueError:
                if sentiment_str in ("POS", "GOOD"):
                    sentiment = SentimentLabel.POSITIVE
                elif sentiment_str in ("NEG", "BAD"):
                    sentiment = SentimentLabel.NEGATIVE
                elif sentiment_str.startswith("MIX"):
                    sentiment = SentimentLabel.MIXED
                else:
                    sentiment = SentimentLabel.NEUTRAL

            confidence = float(confidence_match.group(1)) if confidence_match else 0.0
            model_used = model_match.group(1).strip() if model_match else "unknown"

            aspects: List[str] = []
            if aspects_match:
                aspects_str = aspects_match.group(1).strip()
                if aspects_str and aspects_str.lower() != "none":
                    aspects = [a.strip() for a in aspects_str.split(",") if a.strip()]

            return {
                "sentiment": sentiment,
                "confidence": confidence,
                "model_used": model_used,
                "aspects": aspects,
                "review_text": review_text,
                "product_id": product_id,
                "product_name": product_name
            }
        except Exception as e:
            logger.error(f"Error parsing agent response: {e}")
            return None
