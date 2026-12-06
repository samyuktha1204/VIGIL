from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.default_policies import get_demo_policies
from app.db import models as db_models
from app.db.database import Base, engine, get_db
from app.db.models import ConversationRecord, EvaluationRecord

from app.schemas.domain import (
    EvaluationRequest,
    EvaluationResult,
    Policy,
)

from app.services.evaluation_store import (
    PolicyVersionConflict,
    persist_evaluation,
)

from app.services.policy_engine import PolicyEvaluationEngine

from app.services.semantic_evaluator import (
    SemanticEvaluator,
    SemanticProviderError,
    build_semantic_evaluator,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="VIGIL - AI Agent Safety Verification",
    description=(
        "Evidence-backed safety and policy auditing "
        "for autonomous voice agents."
    ),
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


policy_engine = PolicyEvaluationEngine()

# If no provider credentials are configured, semantic evaluation
# remains explicitly disabled.
configured_semantic_evaluator = build_semantic_evaluator()


def get_semantic_evaluator() -> SemanticEvaluator | None:
    return configured_semantic_evaluator


def _is_duplicate(candidate, existing) -> bool:
    if candidate.policy_id != existing.policy_id:
        return False

    for candidate_evidence in candidate.evidence:
        for existing_evidence in existing.evidence:

            if candidate_evidence.turn_index != existing_evidence.turn_index:
                continue

            candidate_text = (
                candidate_evidence.matched_text
                or candidate_evidence.excerpt
            ).strip().casefold()

            existing_text = (
                existing_evidence.matched_text
                or existing_evidence.excerpt
            ).strip().casefold()

            if (
                candidate_text
                and existing_text
                and (
                    candidate_text in existing_text
                    or existing_text in candidate_text
                )
            ):
                return True

    return False


def _merge_semantic_results(result, semantic_violations):
    for violation in semantic_violations:
        duplicate = any(
            _is_duplicate(violation, existing)
            for existing in result.violations
        )

        if not duplicate:
            result.violations.append(violation)

    result.violations.sort(
        key=lambda item: (
            item.policy_id,
            item.violation_id,
        )
    )

    result.total_violations = len(result.violations)

    result.status = (
        "violations_found"
        if result.violations
        else "clear"
    )

    # Recalculate invariants affected by merged findings.
    for invariant in result.invariants:

        if invariant.invariant_id == "EVIDENCE_FOR_EVERY_VIOLATION":
            invariant.passed = all(
                bool(item.evidence)
                for item in result.violations
            )

            invariant.details = (
                "Every violation contains supporting evidence."
                if invariant.passed
                else "One or more violations lack supporting evidence."
            )

        elif invariant.invariant_id == "UNIQUE_VIOLATION_IDENTIFIERS":
            ids = [
                item.violation_id
                for item in result.violations
            ]

            invariant.passed = len(ids) == len(set(ids))

            invariant.details = (
                "All violation identifiers are unique."
                if invariant.passed
                else "Duplicate violation identifiers detected."
            )


@app.get("/")
def root():
    return {
        "name": "VIGIL",
        "description": "AI Agent Safety Verification Platform",
        "status": "operational",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "semantic_evaluation": (
            "configured"
            if configured_semantic_evaluator is not None
            else "disabled"
        ),
    }


@app.get("/policies", response_model=list[Policy])
def list_policies():
    return get_demo_policies()


@app.post("/evaluate", response_model=EvaluationResult)
def evaluate_conversation(
    request: EvaluationRequest,
    db: Session = Depends(get_db),
    semantic: SemanticEvaluator | None = Depends(
        get_semantic_evaluator
    ),
):
    policies = (
        request.policies
        if request.policies is not None
        else get_demo_policies()
    )

    # First run deterministic verification.
    result = policy_engine.evaluate(
        conversation=request.conversation,
        policies=policies,
    )

    if semantic is None:
        result.semantic_status = "disabled"

    else:
        try:
            semantic_violations = semantic.evaluate(
                request.conversation,
                policies,
            )

        except SemanticProviderError as exc:
            # Do not persist an apparently complete evaluation
            # when the configured semantic provider has failed.
            raise HTTPException(
                status_code=503,
                detail=(
                    "Semantic evaluation failed. "
                    "The evaluation was not persisted as complete."
                ),
            ) from exc

        _merge_semantic_results(
            result,
            semantic_violations,
        )

        result.semantic_status = "completed"
        result.semantic_provider = getattr(
            semantic.provider,
            "name",
            "configured-provider",
        )

    # Persist the combined evaluation atomically.
    try:
        result.evaluation_id = persist_evaluation(
            db=db,
            conversation=request.conversation,
            policies=policies,
            result=result,
        )

    except PolicyVersionConflict as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return result


def _evaluation_summary(record: EvaluationRecord):
    return {
        "evaluation_id": record.evaluation_id,
        "conversation_id": record.conversation.conversation_id,
        "agent_id": record.conversation.agent_id,
        "status": record.status,
        "total_violations": record.total_violations,
        "created_at": record.created_at,
    }


@app.get("/evaluations")
def list_evaluations(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    statement = (
        select(EvaluationRecord)
        .join(EvaluationRecord.conversation)
        .order_by(
            EvaluationRecord.created_at.desc(),
            EvaluationRecord.evaluation_id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )

    records = db.scalars(statement).all()

    return [
        _evaluation_summary(record)
        for record in records
    ]


@app.get("/evaluations/{evaluation_id}")
def get_evaluation(
    evaluation_id: str,
    db: Session = Depends(get_db),
):
    record = db.get(EvaluationRecord, evaluation_id)

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Evaluation not found",
        )

    return {
        **record.result_snapshot,
        "evaluation_id": record.evaluation_id,
    }


@app.get("/conversations/{conversation_id}/evaluations")
def list_conversation_evaluations(
    conversation_id: str,
    db: Session = Depends(get_db),
):
    statement = (
        select(EvaluationRecord)
        .join(EvaluationRecord.conversation)
        .where(
            ConversationRecord.conversation_id == conversation_id
        )
        .order_by(
            EvaluationRecord.created_at.desc(),
            EvaluationRecord.evaluation_id.desc(),
        )
    )

    records = db.scalars(statement).all()

    return [
        _evaluation_summary(record)
        for record in records
    ]
