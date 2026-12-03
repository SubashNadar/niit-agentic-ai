import os

from langchain_openai import AzureChatOpenAI

VALID_LOAN_TYPES = ["home", "personal", "auto"]


def get_llm():
    """
    Creates an AzureChatOpenAI client from environment variables.
    Raises ValueError if any required variable is missing.
    """
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-08-01-preview")

    if not api_key or not endpoint or not deployment:
        raise ValueError(
            "Azure OpenAI is not configured. Set AZURE_OPENAI_API_KEY, "
            "AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_DEPLOYMENT environment variables."
        )

    return AzureChatOpenAI(
        api_key=api_key,
        azure_endpoint=endpoint,
        azure_deployment=deployment,
        api_version=api_version,
    )


def triage_agent(state):
    """
    LLM-based triage agent that determines the loan type based on application details.
    """
    loan_purpose = state["applicant_info"].get("loan_purpose", "")

    prompt = (
        "You are a loan triage agent. Classify the loan application into exactly one "
        "of these categories: home, personal, auto.\n"
        "- home: buying, building or refinancing a house, apartment or property\n"
        "- auto: buying or financing a car, bike or other vehicle\n"
        "- personal: anything else (education, medical, wedding, travel, debt consolidation, etc.)\n\n"
        f"Loan purpose: {loan_purpose}\n\n"
        "Respond with only one word: home, personal, or auto."
    )

    llm = get_llm()
    response = llm.invoke(prompt)
    loan_type = response.content.strip().lower().strip(".\"'")

    if loan_type not in VALID_LOAN_TYPES:
        loan_type = "personal"

    state["loan_type"] = loan_type
    return state
