from state import DocumentationReflectionState

# Scores at or above this (but below the threshold) are considered good enough to approve
BORDERLINE_SCORE = 7.0


def should_continue(state: DocumentationReflectionState) -> str:
    """Determine next step based on quality and iterations."""
    quality_score = state.get("quality_score", 0.0)
    iteration_count = state.get("iteration_count", 0)
    max_iterations = state.get("max_iterations", 3)
    quality_threshold = state.get("quality_threshold", 8.0)

    if iteration_count >= max_iterations:
        state["output_approved"] = True
        return "approve"

    if quality_score >= quality_threshold:
        state["output_approved"] = True
        return "approve"

    if BORDERLINE_SCORE <= quality_score < quality_threshold:
        state["output_approved"] = True
        return "approve"

    return "refine"
