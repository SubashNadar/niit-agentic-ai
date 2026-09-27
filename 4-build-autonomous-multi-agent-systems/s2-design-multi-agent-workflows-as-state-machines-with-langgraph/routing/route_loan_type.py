def route_loan_type(state) -> str:
    """
    Routing function that determines the next node based on loan type.
    Returns the name of the next node to execute (a key in the conditional edge mapping).
    """
    loan_type = (state.get("loan_type") or "").lower()

    if "home" in loan_type:
        return "home_loan_reviewer"
    if "personal" in loan_type:
        return "personal_loan_reviewer"
    if "auto" in loan_type:
        return "auto_loan_reviewer"
    return "final_aggregator"
