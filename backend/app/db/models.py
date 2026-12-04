
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ConversationRecord(Base):
    __tablename__ = "conversation_records"

    record_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    conversation_id: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        index=True,
    )

    agent_id: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        index=True,
    )

    payload: Mapped[dict] = mapped_column(JSON, nullable=False)

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    evaluations: Mapped[list[EvaluationRecord]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
    )


class EvaluationRecord(Base):
    __tablename__ = "evaluation_records"

    evaluation_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    conversation_record_id: Mapped[str] = mapped_column(
        ForeignKey("conversation_records.record_id"),
        nullable=False,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    total_violations: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    policies_snapshot: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    result_snapshot: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True,
    )

    conversation: Mapped[ConversationRecord] = relationship(
        back_populates="evaluations",
    )

    violations: Mapped[list[ViolationRecord]] = relationship(
        back_populates="evaluation",
        cascade="all, delete-orphan",
    )

    audit_events: Mapped[list[AuditEvent]] = relationship(
        back_populates="evaluation",
        cascade="all, delete-orphan",
    )


class PolicyRecord(Base):
    __tablename__ = "policy_versions"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    policy_id: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    policy_version: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    category: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    definition: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "policy_id",
            "policy_version",
            name="uq_policy_id_version",
        ),
    )


class ViolationRecord(Base):
    __tablename__ = "violation_records"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    evaluation_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_records.evaluation_id"),
        nullable=False,
        index=True,
    )

    violation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    policy_id: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    policy_version: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    policy_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    category: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    rule_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    evaluation: Mapped[EvaluationRecord] = relationship(
        back_populates="violations",
    )

    evidence: Mapped[list[EvidenceRecord]] = relationship(
        back_populates="violation",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint(
            "evaluation_id",
            "violation_id",
            name="uq_evaluation_violation",
        ),
    )


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    violation_record_id: Mapped[int] = mapped_column(
        ForeignKey("violation_records.id"),
        nullable=False,
        index=True,
    )

    source_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    turn_index: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    speaker: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    excerpt: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    matched_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    action_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    violation: Mapped[ViolationRecord] = relationship(
        back_populates="evidence",
    )



class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    evaluation_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_records.evaluation_id"),
        nullable=False,
        index=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    details: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    evaluation: Mapped[EvaluationRecord] = relationship(
        back_populates="audit_events",
    )



# Useful indexes for frequently queried records.
Index(
    "ix_violation_category_severity",
    ViolationRecord.category,
    ViolationRecord.severity,
)

