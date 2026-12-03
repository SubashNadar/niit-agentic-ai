import os

from crewai import LLM, Agent, Crew, Process, Task
from dotenv import load_dotenv

from models import ExpensePolicyRequest

load_dotenv()


POLICY_TEXT = """\
Company Expense Policy:
1. Each expense type has a policy limit. Amounts at or below the limit are within policy.
2. Any amount above the limit is "excess" and is not reimbursable.
3. A receipt is required for every expense claim. Claims without a receipt are rejected.
4. Every claim must state a clear, legitimate business purpose. Claims without one are rejected.
5. Decisions:
   - APPROVED: receipt provided, valid business purpose, amount <= limit.
   - PARTIALLY APPROVED: receipt provided, valid business purpose, amount > limit
     (reimburse up to the limit; the excess is not reimbursed).
   - REJECTED: missing receipt or missing/invalid business purpose.
"""


def _build_azure_llm() -> LLM:
    """Build and return a configured Azure OpenAI LLM instance."""
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    deployment_name = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION")

    missing = [
        name
        for name, value in {
            "AZURE_OPENAI_API_KEY": api_key,
            "AZURE_OPENAI_ENDPOINT": endpoint,
            "AZURE_OPENAI_DEPLOYMENT_NAME": deployment_name,
        }.items()
        if not value
    ]
    if missing:
        raise ValueError(f"Missing required environment variables: {', '.join(missing)}")

    llm = LLM(
        model=deployment_name,
        provider="azure_openai",
        api_key=api_key,
        endpoint=endpoint,
        api_version=api_version,
    )

    # Newer Azure models (e.g. GPT-5 family behind a custom deployment name such as
    # "gpt-chat-latest") reject the `stop` parameter and non-default temperature. CrewAI
    # only detects this from the model name, so disable server-side stop words; CrewAI
    # still trims them client-side.
    object.__setattr__(llm, "supports_stop_words", lambda: False)
    return llm


def validate_expense_policy(request: ExpensePolicyRequest) -> str:
    """
    Create and execute the Expense Policy Validator hierarchical crew.

    Returns the final decision as a string.
    """
    llm = _build_azure_llm()

    policy_interpreter = Agent(
        role="Policy Interpreter",
        goal="Interpret the company expense policy and state exactly which rules apply to a given expense claim",
        backstory=(
            "You are a corporate compliance specialist who reads expense policies precisely "
            "and explains which rules apply to a claim, without making the final decision."
        ),
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )

    expense_validator = Agent(
        role="Expense Validator",
        goal="Check an expense claim against the applicable policy rules and calculate any excess amount",
        backstory=(
            "You are a meticulous expense auditor. You verify receipts, business purpose and "
            "amounts against limits, and compute exact excess amounts."
        ),
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )

    finance_manager = Agent(
        role="Finance Manager",
        goal=(
            "Coordinate the Policy Interpreter and Expense Validator to reach a correct, "
            "auditable decision on each expense claim"
        ),
        backstory=(
            "You lead the finance review team. You delegate policy interpretation and compliance "
            "checks to your specialists, review their findings, and issue the final decision."
        ),
        llm=llm,
        allow_delegation=True,
        verbose=True,
    )

    receipt_text = "Yes" if request.receipt_provided else "No"
    validation_task = Task(
        description=(
            f"{POLICY_TEXT}\n"
            "Expense Claim:\n"
            f"- Expense type: {request.expense_type}\n"
            f"- Amount claimed: {request.amount:.2f}\n"
            f"- Policy limit: {request.policy_limit:.2f}\n"
            f"- Receipt provided: {receipt_text}\n"
            f"- Business purpose: {request.business_purpose}\n\n"
            "Validate this claim against the policy. Have the Policy Interpreter identify the "
            "applicable rules, have the Expense Validator check compliance and calculate any "
            "excess amount, then issue the final decision."
        ),
        expected_output=(
            "A markdown decision summary containing:\n"
            "- Decision: APPROVED, PARTIALLY APPROVED, or REJECTED\n"
            "- Approved (reimbursable) amount\n"
            "- Excess amount (0 if none)\n"
            "- Policy rules applied\n"
            "- Concise reasoning for the decision"
        ),
        output_file="expense_decision.md",
    )

    crew = Crew(
        agents=[policy_interpreter, expense_validator],
        tasks=[validation_task],
        process=Process.hierarchical,
        manager_agent=finance_manager,
        verbose=True,
    )

    result = crew.kickoff()
    return str(result)
