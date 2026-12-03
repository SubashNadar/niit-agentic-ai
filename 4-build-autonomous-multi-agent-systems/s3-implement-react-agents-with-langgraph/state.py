from typing import TypedDict, List, Dict, Annotated
import operator

class CustomerSupportState(TypedDict):
    """
    State schema with ReAct tracking fields.

    List fields use Annotated with operator.add so node updates append
    rather than overwrite.
    """
    messages: Annotated[List, operator.add]                # Conversation history
    thought_history: Annotated[List[str], operator.add]    # Agent's reasoning traces
    action_log: Annotated[List[Dict], operator.add]        # Tools called and their inputs
    observation_results: Annotated[List[str], operator.add]  # Tool outputs
    task_complete: bool                                    # Termination flag
