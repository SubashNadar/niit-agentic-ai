"""
Query Service - Handles hybrid agent queries and tool tracking
"""
import logging
from typing import Optional, List, Dict, Any

from main.service.agent import get_agent


logger = logging.getLogger(__name__)


class QueryResult:
    """Result of a hybrid query with tool tracking"""
    def __init__(self, question: str, answer: str, tools_used: Optional[List[str]] = None):
        self.question = question
        self.answer = answer
        self.tools_used = tools_used or []
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API response"""
        sources_description = None
        if self.tools_used:
            sources_description = f"Agent used: {', '.join(self.tools_used)}"
        else:
            sources_description = "Agent reasoning without external tools"
            
        return {
            "question": self.question,
            "answer": self.answer,
            "tools_used": self.tools_used if self.tools_used else None,
            "sources_used": sources_description
        }


def execute_hybrid_query(question: str) -> QueryResult:
    """
    Execute a hybrid agentic query that can use SQL database, vector store, or both.
    
    Args:
        question: The user's question
        
    Returns:
        QueryResult with answer and tools used
        
    Raises:
        Exception: If query execution fails
    
    """
    agent = get_agent()

    response = agent.chat(question)

    tools_used = _extract_tools_used(agent, response)

    return QueryResult(question, str(response), tools_used)


def _extract_tools_used(agent, response) -> List[str]:
    """
    Extract which tools the agent used during query execution.
    
    Args:
        agent: The OpenAI agent instance
        response: The agent's response object
        
    Returns:
        List of tool names used
    
    """
    tools_used: List[str] = []

    # Method 1: response sources
    if hasattr(response, "sources") and response.sources:
        for source in response.sources:
            if hasattr(source, "tool_name"):
                tool_name = source.tool_name
                if tool_name not in tools_used:
                    tools_used.append(tool_name)

    # Method 2: chat history tool calls
    if not tools_used and hasattr(agent, "chat_history"):
        for message in agent.chat_history:
            if hasattr(message, "additional_kwargs"):
                tool_calls = message.additional_kwargs.get("tool_calls", [])
                for tool_call in tool_calls:
                    if isinstance(tool_call, dict) and "function" in tool_call:
                        function_name = tool_call["function"].get("name")
                        friendly_name = _map_tool_name(function_name)
                        if friendly_name is not None and friendly_name not in tools_used:
                            tools_used.append(friendly_name)

    return tools_used


def _map_tool_name(internal_name: str) -> Optional[str]:
    """
    Map internal tool function names to user-friendly names.
    
    Args:
        internal_name: Internal function/tool name from the agent
        
    Returns:
        User-friendly tool name or None if not recognized
    """
    # Map internal names to friendly names
    if 'hospital_database' in internal_name or internal_name == 'hospital_database':
        return 'Hospital Database (hospital_database)'
    elif 'policy_documents' in internal_name or internal_name == 'policy_documents':
        return 'Policy Documents (policy_documents)'
    else:
        # Return the original name if we don't have a mapping
        return internal_name if internal_name else None
