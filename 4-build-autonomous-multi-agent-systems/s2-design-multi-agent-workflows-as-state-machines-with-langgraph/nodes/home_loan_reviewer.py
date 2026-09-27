def home_loan_reviewer(state):
    """
    Coordinates the parallel sub-agents for home loan processing.
    This node acts as a pass-through to trigger parallel execution of
    credit_score_reviewer and property_assessor.
    """
    return state
