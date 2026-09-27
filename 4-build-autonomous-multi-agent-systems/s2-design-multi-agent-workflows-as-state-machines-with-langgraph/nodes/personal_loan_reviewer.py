def personal_loan_reviewer(state):
    """
    Independently reviews credit and income details for personal loans.
    """
    applicant_info = state["applicant_info"]
    monthly_income = applicant_info.get("monthly_income", 0) or 0
    credit_score = applicant_info.get("credit_score", 0) or 0

    findings = []

    if monthly_income >= 5000:
        findings.append(f"Income Review: Monthly income ${monthly_income:,.2f} is sufficient for repayment.")
    elif monthly_income > 0:
        findings.append(f"Income Review: Monthly income ${monthly_income:,.2f} is low - repayment capacity is limited.")
    else:
        findings.append("Income Review: Monthly income not provided - unable to verify repayment capacity.")

    if credit_score >= 700:
        findings.append(f"Credit Review: Credit score {credit_score} meets personal loan requirements.")
    elif credit_score > 0:
        findings.append(f"Credit Review: Credit score {credit_score} is below the preferred threshold of 700.")
    else:
        findings.append("Credit Review: Credit score not provided.")

    if monthly_income >= 5000 and credit_score >= 700:
        findings.append("Eligibility: Applicant is eligible for a personal loan.")
    else:
        findings.append("Eligibility: Applicant requires further review before approval.")

    return {"findings": findings}
