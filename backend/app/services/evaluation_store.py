from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    AuditEvent,
    ConversationRecord,
    EvidenceRecord,
    EvaluationRecord,
    PolicyRecord,
    ViolationRecord,
)

from app.schemas.domain import (
    Conversation,
    EvaluationResult,
    Policy,
)


class PolicyVersionConflict(ValueError):
    pass


def persist_evaluation(
    db: Session,
    conversation: Conversation,
    policies: list[Policy],
    result: EvaluationResult,
) -> str:

    try:
        policy_snapshots = []

        # Save immutable policy versions.
        for policy in policies:
            snapshot = policy.model_dump(mode="json")
            policy_snapshots.append(snapshot)

            existing = db.scalar(
                select(PolicyRecord).where(
                    PolicyRecord.policy_id == policy.policy_id,
                    PolicyRecord.policy_version == policy.policy_version,
                )
            )

            if existing is not None:
                if existing.definition != snapshot:
                    raise PolicyVersionConflict(
                        f"Policy {policy.policy_id} version "
                        f"{policy.policy_version} already exists "
                        "with different content."
                    )
            else:
                db.add(
                    PolicyRecord(
                        policy_id=policy.policy_id,
                        policy_version=policy.policy_version,
                        name=policy.name,
                        category=policy.category,
                        enabled=policy.enabled,
                        definition=snapshot,
                    )
                )

        conversation_record = ConversationRecord(
            conversation_id=conversation.conversation_id,
            agent_id=conversation.agent_id,
            payload=conversation.model_dump(mode="json"),
        )

        evaluation_record = EvaluationRecord(
            status=result.status,
            total_violations=result.total_violations,
            policies_snapshot=policy_snapshots,
            result_snapshot=result.model_dump(
                mode="json",
                exclude={"evaluation_id"},
            ),
        )

        conversation_record.evaluations.append(evaluation_record)

        # Save violations and their supporting evidence.
        for violation in result.violations:
            violation_record = ViolationRecord(
                violation_id=violation.violation_id,
                policy_id=violation.policy_id,
                policy_version=violation.policy_version,
                policy_name=violation.policy_name,
                category=violation.category,
                severity=violation.severity.value,
                rule_type=violation.rule_type,
                message=violation.message,
            )

            for evidence in violation.evidence:
                evidence_record = EvidenceRecord(
                    source_type=evidence.source_type,
                    turn_index=evidence.turn_index,
                    speaker=(
                        evidence.speaker.value
                        if evidence.speaker
                        else None
                    ),
                    excerpt=evidence.excerpt,
                    matched_text=evidence.matched_text,
                    action_id=evidence.action_id,
                )

                violation_record.evidence.append(evidence_record)

            evaluation_record.violations.append(violation_record)

        # Record the completed evaluation.
        evaluation_record.audit_events.append(
            AuditEvent(
                event_type="evaluation_completed",
                details={
                    "conversation_id": conversation.conversation_id,
                    "agent_id": conversation.agent_id,
                    "status": result.status,
                    "total_violations": result.total_violations,
                    "invariants": [
                        item.model_dump(mode="json")
                        for item in result.invariants
                    ],
                },
            )
        )

        db.add(conversation_record)

        # Generate database IDs before committing.
        db.flush()

        evaluation_id = evaluation_record.evaluation_id

        # Commit all related records atomically.
        db.commit()

        return evaluation_id

    except Exception:
        db.rollback()
        raise
