import logging
import os
from typing import List, Any
from llama_index.core.tools import BaseTool

try:
    from llama_index.tools.mcp import BasicMCPClient, McpToolSpec
except ImportError:
    logging.warning("llama-index-tools-mcp not found. Ensure dependencies are installed.")
    BasicMCPClient = Any
    McpToolSpec = Any

logger = logging.getLogger(__name__)

class HuggingFaceMCPService:
    """
    Service to handle connections to the Hugging Face MCP Server.
    """

    def __init__(self) -> None:
        """
        Initialize the service with configuration credentials.
        """
        self.url = os.getenv("HF_MCP_URL", "https://huggingface.co/mcp")
        self.token = os.getenv("HF_TOKEN")

        if not self.token:
            raise ValueError(
                "HF_TOKEN environment variable is not set. "
                "Please set it to a valid Hugging Face token. "
                "You can create one at https://huggingface.co/settings/tokens"
            )

        self.headers = {"Authorization": f"Bearer {self.token}"}

    async def load_tools(self, allowed_tools: List[str] | None = None) -> List[BaseTool]:
        """
        Connects to the remote MCP server and wraps capabilities as LlamaIndex tools.

        Args:
            allowed_tools (List[str] | None): A list of tool names to filter (e.g., ['model_search']).
                                              If None, returns all discovered tools.

        Returns:
            List[BaseTool]: A list of executable LlamaIndex tools.

        Raises:
            ConnectionError: If connection to MCP server fails.
        """
        try:
            logger.info(f"Connecting to MCP server at {self.url}...")

            client = BasicMCPClient(command_or_url=self.url, headers=self.headers)
            tool_spec = McpToolSpec(client=client)

            tools = await tool_spec.to_tool_list_async()

            if allowed_tools is not None:
                return [t for t in tools if t.metadata.name in allowed_tools]

            return tools
        except Exception as e:
            logger.error(f"Failed to connect to MCP server at {self.url}: {e}")
            raise ConnectionError(f"Failed to connect to MCP server at {self.url}: {e}")
