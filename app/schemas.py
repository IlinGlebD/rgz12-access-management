from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Role = Literal["employee", "manager", "owner", "security", "system"]
Decision = Literal["approved", "rejected"]
Status = Literal[
    "draft",
    "manager_review",
    "revision",
    "parallel_review",
    "approved",
    "granted",
    "rejected",
    "expired",
    "cancelled",
]


class Fields(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, from_attributes=True
    )
    employee_name: str = Field(min_length=1, max_length=120)
    system_name: str = Field(min_length=1, max_length=100)
    access_level: Literal["read", "write", "admin"]
    justification: str = Field(min_length=1, max_length=1000)
    access_days: int = Field(strict=True, ge=1, le=365)


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    comment: str | None = Field(default=None, min_length=1, max_length=500)
    fields: Fields | None = None
    decision: Decision | None = None


class RequestOut(Fields):
    id: UUID
    number: str
    status: Status
    created_at: datetime
    updated_at: datetime
    owner_decision: Decision | None
    security_decision: Decision | None


class Page(BaseModel):
    total: int
    items: list[RequestOut]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    request_id: UUID
    action: str
    from_status: Status | None
    to_status: Status
    actor_role: Role
    actor: str
    comment: str | None
    occurred_at: datetime


class Health(BaseModel):
    status: str
    db: str


class Error(BaseModel):
    error: str
    detail: str
