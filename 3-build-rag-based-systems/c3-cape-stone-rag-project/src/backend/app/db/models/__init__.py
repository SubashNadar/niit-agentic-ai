"""Import every model module so `Base.metadata` is fully populated for Alembic
autogenerate and for `Base.metadata.create_all()` in tests.
"""

from app.db.models.chunk import Chunk, NodeType, SectionType
from app.db.models.escalation import Escalation, EscalationStatus
from app.db.models.paper import Author, Citation, Keyword, Paper, PaperAuthor, PaperKeyword
from app.db.models.query_log import QueryLog, RouteType

__all__ = [
    "Author",
    "Chunk",
    "Citation",
    "Escalation",
    "EscalationStatus",
    "Keyword",
    "NodeType",
    "Paper",
    "PaperAuthor",
    "PaperKeyword",
    "QueryLog",
    "RouteType",
    "SectionType",
]
