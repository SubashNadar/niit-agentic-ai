from typing import TypedDict, Annotated
import operator

class LoanApplicationState(TypedDict):
    """
    State schema for the loan application assessment workflow.

    findings uses operator.add as a reducer so that updates from parallel
    branches (credit_score_reviewer and property_assessor) are concatenated
    instead of overwriting each other.
    """
    loan_type: str
    applicant_info: dict
    findings: Annotated[list, operator.add]
    final_decision: str
