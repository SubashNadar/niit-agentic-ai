"""Request/response schemas for /api/v1/guards — specs/004-graphite-workspace-redesign
contracts/skills-guards-api.md.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.db.models.guard import GuardBehavior


class GuardCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    rule: str = Field(min_length=1, max_length=1000)
    behavior: GuardBehavior = GuardBehavior.refuse
    enabled: bool = True


class GuardUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    rule: str | None = Field(default=None, min_length=1, max_length=1000)
    behavior: GuardBehavior | None = None
    enabled: bool | None = None


class GuardOut(BaseModel):
    guard_id: uuid.UUID
    name: str
    rule: str
    behavior: GuardBehavior
    enabled: bool
    usage_count: int
    created_at: datetime
    updated_at: datetime | None

    model_config = {"from_attributes": True}


class GuardListResponse(BaseModel):
    items: list[GuardOut]
