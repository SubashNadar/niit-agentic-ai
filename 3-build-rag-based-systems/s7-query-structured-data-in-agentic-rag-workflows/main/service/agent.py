"""
Agent Service - Creates and manages the OpenAI agent for healthcare analytics
"""
import os
from dotenv import load_dotenv
from llama_index.agent.openai import OpenAIAgent
from llama_index.core import Settings
from llama_index.llms.azure_openai import AzureOpenAI
from llama_index.embeddings.azure_openai import AzureOpenAIEmbedding

from main.service.tools import get_sql_tool, get_vector_tool


load_dotenv()


# Global agent instance (initialized once)
_agent = None


def get_agent():
    """
    Get or create the OpenAI agent with SQL and Vector tools.
    
    Returns:
        OpenAIAgent instance configured with SQL and Vector tools
    
    """
    global _agent

    if _agent is not None:
        return _agent

    llm = AzureOpenAI(
        model=os.getenv("AZURE_OPENAI_LLM_MODEL", "gpt-4o"),
        deployment_name=os.getenv("AZURE_OPENAI_LLM_DEPLOYMENT"),
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
        temperature=1,
    )
    Settings.llm = llm

    embed_model = AzureOpenAIEmbedding(
        model=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
        deployment_name=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT"),
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    )
    Settings.embed_model = embed_model

    sql_tool = get_sql_tool()
    vector_tool = get_vector_tool()

    tools = [sql_tool, vector_tool]

    system_prompt = """You are a healthcare analytics assistant for a hospital administration team.

Tool usage guidelines:
- Use the "hospital_database" tool for questions about actual patient counts, admissions, discharges, readmission rates, department capacity, bed utilization rates, or any other quantitative operational metrics.
- Use the "policy_documents" tool for questions about targets, benchmarks, protocols, guidelines, or policy information such as quality metrics targets, patient safety protocols, and capacity management guidelines.
- For questions that compare actual performance against targets or benchmarks, use both tools and synthesize the results.

Important instructions:
- When comparing metrics, clearly state both the actual value and the target/benchmark value, and whether the target is being met.
- Always cite which source (database or policy documents) the information came from.
- Protect patient privacy: never expose individual patient identities or personally identifiable information, only aggregate statistics.
- Provide clear, actionable insights for hospital administrators, not just raw numbers.
"""

    _agent = OpenAIAgent.from_tools(
        tools,
        verbose=True,
        system_prompt=system_prompt,
    )

    return _agent
