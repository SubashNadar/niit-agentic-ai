def credit_score_reviewer(state):
    """
    Checks applicant's credit profile and repayment history.
    This node runs in parallel with property_assessor for home loans.
    """
    credit_score = state["applicant_info"].get("credit_score", 0) or 0

    if credit_score >= 750:
        finding = f"Credit Review: Excellent credit score ({credit_score}). Strong repayment history - low risk."
    elif credit_score >= 650:
        finding = f"Credit Review: Good credit score ({credit_score}). Acceptable repayment history - moderate risk."
    elif credit_score > 0:
        finding = f"Credit Review: Poor credit score ({credit_score}). High risk - additional guarantees required."
    else:
        finding = "Credit Review: Credit score not provided. Unable to assess credit profile."

    return {"findings": [finding]}
