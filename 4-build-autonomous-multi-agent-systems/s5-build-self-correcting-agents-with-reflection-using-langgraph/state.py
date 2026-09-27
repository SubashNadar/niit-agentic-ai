from typing import TypedDict, Annotated, List
import operator


class DocumentationReflectionState(TypedDict):
    """State schema for technical documentation generation agent with self-reflection."""

    # Conversation history (appended across nodes)
    messages: Annotated[list, operator.add]
    # The Python code or task description provided by the user
    task_description: str
    # Current draft of the generated documentation
    draft_output: str
    # Critiques from each reflection pass (appended across iterations)
    reflection_feedback: Annotated[List[str], operator.add]
    # Current refinement iteration (starts at 0)
    iteration_count: int
    # Latest quality score (0-10) assigned by the reflector
    quality_score: float
    # Minimum score required for approval
    quality_threshold: float
    # Maximum number of refinement iterations allowed
    max_iterations: int
    # Whether the documentation has been approved
    output_approved: bool
