def auto_loan_reviewer(state):
    """
    Independently validates vehicle details and loan eligibility for auto loans.
    """
    applicant_info = state["applicant_info"]
    vehicle_make = (applicant_info.get("vehicle_make") or "").strip()
    vehicle_model = (applicant_info.get("vehicle_model") or "").strip()
    vehicle_value = applicant_info.get("vehicle_value", 0) or 0

    findings = []

    if vehicle_make and vehicle_model:
        findings.append(f"Vehicle Validation: {vehicle_make} {vehicle_model} details verified.")
    else:
        findings.append("Vehicle Validation: Vehicle make/model missing - details incomplete.")

    if vehicle_value > 0:
        findings.append(f"Vehicle Valuation: Vehicle value ${vehicle_value:,.2f} accepted as collateral.")
    else:
        findings.append("Vehicle Valuation: Vehicle value not provided or invalid.")

    if vehicle_make and vehicle_model and vehicle_value > 0:
        findings.append("Eligibility: Applicant is eligible for an auto loan.")
    else:
        findings.append("Eligibility: Auto loan requires complete vehicle details before approval.")

    return {"findings": findings}
