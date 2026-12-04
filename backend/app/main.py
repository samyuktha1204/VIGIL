from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query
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
    version="0.2.0",
    lifespan=lifespan,
)

policy_engine = PolicyEvaluationEngine()


@app.get("/")
def root():
    return {
        "name": "VIGIL",
        "description": "AI Agent Safety Verification Platform",
        "status": "operational",
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/policies", response_model=list[Policy])
def list_policies():
    return get_demo_policies()


@app.post("/evaluate", response_model=EvaluationResult)
def evaluate_conversation(
    request: EvaluationRequest,
    db: Session = Depends(get_db),
):
    policies = (
        request.policies
        if request.policies is not None
        else get_demo_policies()
    )

    result = policy_engine.evaluate(
        conversation=request.conversation,
        policies=policies,
    )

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

    return [_evaluation_summary(record) for record in records]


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

    return [_evaluation_summary(record) for record in records]
