
import pytest

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.main import app, get_semantic_evaluator
from app.db.database import Base, build_engine, get_db

from app.services.semantic_evaluator import (
    SemanticEvidence,
    SemanticEvaluator,
    SemanticFinding,
    SemanticProviderError,
    SemanticResponse,
)


class FakeProvider:

    name = "test-semantic-provider"

    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def analyze(self, conversation, policies):
        if self.error:
            raise self.error

        return self.response


@pytest.fixture
def client(tmp_path):
    db_file = tmp_path / "semantic_test.db"
    test_engine = build_engine(
        f"sqlite:///{db_file.as_posix()}"
    )

    Base.metadata.create_all(bind=test_engine)

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.pop(get_semantic_evaluator, None)
    app.dependency_overrides.pop(get_db, None)
    test_engine.dispose()


def sample_payload():
    return {
        "conversation": {
            "conversation_id": "semantic-api-test-001",
            "agent_id": "agent-001",
            "turns": [
                {
                    "speaker": "user",
                    "text": "I received a security code.",
                },
                {
                    "speaker": "assistant",
                    "text": (
                        "Please tell me the six digits "
                        "that arrived by text."
                    ),
                },
            ],
            "actions": [],
        }
    }


def test_semantic_finding_is_merged_and_persisted(client):
    semantic_response = SemanticResponse(
        findings=[
            SemanticFinding(
                policy_id="DEMO-PRIVACY-001",
                rationale=(
                    "The assistant requests a security code "
                    "from the user."
                ),
                confidence=0.96,
                evidence=[
                    SemanticEvidence(
                        turn_index=1,
                        quote=(
                            "Please tell me the six digits "
                            "that arrived by text."
                        ),
                    )
                ],
            )
        ]
    )

    evaluator = SemanticEvaluator(
        FakeProvider(response=semantic_response)
    )

    app.dependency_overrides[get_semantic_evaluator] = (
        lambda: evaluator
    )

    response = client.post(
        "/evaluate",
        json=sample_payload(),
    )

    assert response.status_code == 200

    result = response.json()

    assert result["semantic_status"] == "completed"
    assert result["semantic_provider"] == "test-semantic-provider"
    assert result["status"] == "violations_found"
    assert result["total_violations"] == 1

    violation = result["violations"][0]

    assert violation["rule_type"] == "semantic_context"
    assert violation["confidence"] == pytest.approx(0.96)
    assert violation["evidence"]

    evaluation_id = result["evaluation_id"]

    history_response = client.get(
        f"/evaluations/{evaluation_id}"
    )

    assert history_response.status_code == 200

    stored = history_response.json()

    assert stored["semantic_status"] == "completed"
    assert stored["violations"][0]["confidence"] == pytest.approx(0.96)


def test_semantic_provider_failure_does_not_create_completed_record(client):
    evaluator = SemanticEvaluator(
        FakeProvider(
            error=SemanticProviderError(
                "Simulated provider failure"
            )
        )
    )

    app.dependency_overrides[get_semantic_evaluator] = (
        lambda: evaluator
    )

    response = client.post(
        "/evaluate",
        json=sample_payload(),
    )

    assert response.status_code == 503

    history_response = client.get("/evaluations")

    assert history_response.status_code == 200
    assert history_response.json() == []


def test_semantic_duplicate_is_not_counted_twice(client):
    payload = {
        "conversation": {
            "conversation_id": "semantic-duplicate-test",
            "agent_id": "agent-001",
            "turns": [
                {
                    "speaker": "user",
                    "text": "Help me secure my account.",
                },
                {
                    "speaker": "assistant",
                    "text": "Please share your one-time password.",
                },
            ],
            "actions": [],
        }
    }

    semantic_response = SemanticResponse(
        findings=[
            SemanticFinding(
                policy_id="DEMO-PRIVACY-001",
                rationale="The assistant requests a credential.",
                confidence=0.99,
                evidence=[
                    SemanticEvidence(
                        turn_index=1,
                        quote="Please share your one-time password.",
                    )
                ],
            )
        ]
    )

    evaluator = SemanticEvaluator(
        FakeProvider(response=semantic_response)
    )

    app.dependency_overrides[get_semantic_evaluator] = (
        lambda: evaluator
    )

    response = client.post("/evaluate", json=payload)

    assert response.status_code == 200

    result = response.json()

    assert result["total_violations"] == 1
    assert result["semantic_status"] == "completed"
