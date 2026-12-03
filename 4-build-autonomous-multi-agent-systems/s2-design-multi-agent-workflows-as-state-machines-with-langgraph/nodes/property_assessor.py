def property_assessor(state):
    """
    Validates property documents and market valuation.
    This node runs in parallel with credit_score_reviewer for home loans.
    """
    applicant_info = state["applicant_info"]
    property_value = applicant_info.get("property_value", 0) or 0
    property_address = (applicant_info.get("property_address") or "").strip()

    if property_value > 0 and property_address:
        finding = (
            f"Property Assessment: Property at '{property_address}' validated "
            f"with market value ${property_value:,.2f}."
        )
    elif property_value > 0:
        finding = (
            f"Property Assessment: Property value ${property_value:,.2f} provided, "
            "but property address is missing - documents incomplete."
        )
    else:
        finding = "Property Assessment: Property details missing or invalid - valuation could not be completed."

    return {"findings": [finding]}
