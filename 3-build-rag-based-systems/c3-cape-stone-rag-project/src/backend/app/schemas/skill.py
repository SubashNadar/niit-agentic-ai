"""Request/response schemas for /api/v1/skills — specs/004-graphite-workspace-redesign
contracts/skills-guards-api.md.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class SkillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    instructions: str = Field(min_length=1, max_length=4000)
    enabled: bool = True


class SkillUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    instructions: str | None = Field(default=None, min_length=1, max_length=4000)
    enabled: bool | None = None


class SkillOut(BaseModel):
    skill_id: uuid.UUID
    name: str
    instructions: str
    enabled: bool
    usage_count: int
    created_at: datetime
    updated_at: datetime | None

    model_config = {"from_attributes": True}


class SkillListResponse(BaseModel):
    items: list[SkillOut]
