
import pytest

from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import Base, build_engine
from app.db import models  # Registers ORM models

from app.db.models import (
    AuditEvent,
    ConversationRecord,
    EvidenceRecord,
    EvaluationRecord,
    PolicyRecord,
    ViolationRecord,
)


def test_database_schema_creates_all_tables():
    test_engine = build_engine("sqlite://")

    try:
        Base.metadata.create_all(bind=test_engine)

        actual_tables = set(
            inspect(test_engine).get_table_names()
        )

        expected_tables = {
            "conversation_records",
            "evaluation_records",
            "policy_versions",
            "violation_records",
            "evidence_records",
            "audit_events",
        }

        assert expected_tables == actual_tables

    finally:
        test_engine.dispose()


def test_sqlite_enforces_foreign_keys():
    test_engine = build_engine("sqlite://")

    try:
        Base.metadata.create_all(bind=test_engine)

        with Session(test_engine) as session:
            session.add(
                EvaluationRecord(
                    conversation_record_id="missing-conversation",
                    status="clear",
                    total_violations=0,
                    policies_snapshot=[],
                    result_snapshot={},
                )
            )

            with pytest.raises(IntegrityError):
                session.commit()

            session.rollback()

    finally:
        test_engine.dispose()


def test_complete_evaluation_graph_persists():
    test_engine = build_engine("sqlite://")

    try:
        Base.metadata.create_all(bind=test_engine)

        with Session(test_engine) as session:

            conversation = ConversationRecord(
                conversation_id="call-001",
                agent_id="agent-001",
                payload={"turns": []},
            )

            evaluation = EvaluationRecord(
                status="violations_found",
                total_violations=1,
                policies_snapshot=[],
                result_snapshot={
                    "status": "violations_found"
                },
            )

            conversation.evaluations.append(evaluation)

            violation = ViolationRecord(
                violation_id="violation-001",
                policy_id="POLICY-001",
                policy_version="1.0",
                policy_name="Test policy",
                category="privacy",
                severity="critical",
                rule_type="prohibited_phrase",
                message="Test violation",
            )

            evaluation.violations.append(violation)

            violation.evidence.append(
                EvidenceRecord(
                    source_type="transcript",
                    turn_index=0,
                    speaker="assistant",
                    excerpt="sensitive phrase",
                    matched_text="sensitive phrase",
                )
            )

            evaluation.audit_events.append(
                AuditEvent(
                    event_type="evaluation_completed",
                    details={"violation_count": 1},
                )
            )

            session.add(conversation)
            session.commit()

            loaded = session.get(
                EvaluationRecord,
                evaluation.evaluation_id,
            )

            assert loaded is not None
            assert loaded.conversation.conversation_id == "call-001"
            assert len(loaded.violations) == 1
            assert len(loaded.violations[0].evidence) == 1
            assert len(loaded.audit_events) == 1

    finally:
        test_engine.dispose()


def test_policy_id_and_version_must_be_unique():
    test_engine = build_engine("sqlite://")

    try:
        Base.metadata.create_all(bind=test_engine)

        with Session(test_engine) as session:

            definition = {
                "policy_id": "POLICY-001",
                "policy_version": "1.0",
                "name": "Test policy",
                "category": "privacy",
                "enabled": True,
                "definition": {"rule_type": "test"},
            }

            session.add_all([
                PolicyRecord(**definition),
                PolicyRecord(**definition),
            ])

            with pytest.raises(IntegrityError):
                session.commit()

            session.rollback()

    finally:
        test_engine.dispose()
