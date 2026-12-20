from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Sequence, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

numbers = Sequence("request_numbers", metadata=Base.metadata)


class AccessRequest(Base):
    __tablename__ = "access_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','manager_review','revision','parallel_review',"
            "'approved','granted','rejected','expired','cancelled')"
        ),
        CheckConstraint("access_level IN ('read','write','admin')"),
        CheckConstraint("access_days BETWEEN 1 AND 365"),
        CheckConstraint("owner_decision IN ('approved','rejected')"),
        CheckConstraint("security_decision IN ('approved','rejected')"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    number: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(index=True, default="draft")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now()
    )
    employee_name: Mapped[str]
    system_name: Mapped[str]
    access_level: Mapped[str]
    justification: Mapped[str]
    access_days: Mapped[int]
    owner_decision: Mapped[str | None]
    security_decision: Mapped[str | None]


class History(Base):
    __tablename__ = "access_request_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[UUID] = mapped_column(
        ForeignKey("access_requests.id"), index=True
    )
    action: Mapped[str]
    from_status: Mapped[str | None]
    to_status: Mapped[str]
    actor_role: Mapped[str]
    actor: Mapped[str]
    comment: Mapped[str | None]
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.clock_timestamp()
    )
