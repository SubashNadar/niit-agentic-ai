"""Application-level exceptions, translated to HTTP responses in app/main.py."""


class ResearchHubError(Exception):
    """Base class for application errors."""


class PaperNotFoundError(ResearchHubError):
    def __init__(self, paper_id: int) -> None:
        self.paper_id = paper_id
        super().__init__(f"Paper {paper_id} not found")


class EscalationNotFoundError(ResearchHubError):
    def __init__(self, escalation_id: str) -> None:
        self.escalation_id = escalation_id
        super().__init__(f"Escalation {escalation_id} not found")
