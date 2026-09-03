import logging
import os
from typing import List
from llama_index.core.tools import BaseTool
from llama_index.llms.azure_openai import AzureOpenAI
from llama_index.core.agent.workflow import ReActAgent

logger = logging.getLogger(__name__)

def create_llm():
    """
    Factory to create the Azure OpenAI LLM instance.
    """
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    deployment = os.getenv("AZURE_OPENAI_LLM_DEPLOYMENT")
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION")
    
    if not endpoint or not deployment:
        raise ValueError("Azure OpenAI configuration required. Set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_LLM_DEPLOYMENT.")
    
    if not api_key:
        raise ValueError("Azure OpenAI API key required. Set AZURE_OPENAI_API_KEY.")
    
    logger.info("Initializing Azure OpenAI LLM...")
    
    return AzureOpenAI(
        engine=deployment,
        api_key=api_key,
        azure_endpoint=endpoint,
        api_version=api_version,
        temperature=1
    )

def create_agent(tools: List[BaseTool], verbose: bool = True) -> ReActAgent:
    """
    Creates a ReActAgent configured with the provided tools and LLM.
    Uses the 0.14.10 workflow API.

    Args:
        tools (List[BaseTool]): The list of MCP-derived tools.
        verbose (bool): Whether to print chain-of-thought reasoning.

    Returns:
        ReActAgent: An initialized agent ready for use.
    """
    llm = create_llm()
    agent = ReActAgent(tools=tools, llm=llm, verbose=verbose)
    return agent
