def final_aggregator(state):
    """
    Aggregates results from all reviewer agents into a consolidated loan decision report.
    This node runs after all parallel branches complete (fan-in/join pattern).
    """
    findings = state.get("findings", [])

    # Deduplicate while preserving order (workaround for state merge edge cases)
    unique_findings = list(dict.fromkeys(findings))

    loan_type = state.get("loan_type") or "unknown"
    lines = [
        "Loan Assessment Report",
        f"Loan Type: {loan_type}",
        f"Total Findings: {len(unique_findings)}",
        "Findings:",
    ]
    lines += [f"{i}. {finding}" for i, finding in enumerate(unique_findings, start=1)]

    state["final_decision"] = "\n".join(lines)
    return state
