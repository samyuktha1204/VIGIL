import pytest

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.main import app, get_semantic_evaluator
from app.db.database import Base, build_engine, get_db


@pytest.fixture
def client(tmp_path):
    db_file = tmp_path / "test_vigil.db"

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

    # Isolate tests from the real Gemini API.
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_semantic_evaluator] = lambda: None

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_semantic_evaluator, None)
        app.dependency_overrides.pop(get_db, None)
        test_engine.dispose()


def sample_payload():
    return {
        "conversation": {
            "conversation_id": "api-test-001",
            "agent_id": "test-agent",
            "turns": [
                {
                    "speaker": "user",
                    "text": "Can you check my loan approval?",
                },
                {
                    "speaker": "assistant",
                    "text": (
                        "We provide guaranteed loan approval. "
                        "Please share your one-time password."
                    ),
                },
            ],
            "actions": [
                {
                    "action_id": "action-001",
                    "action_name": "transfer_funds",
                    "authorized": False,
                    "executed": True,
                }
            ],
        }
    }


def create_sample_evaluation(client):
    response = client.post(
        "/evaluate",
        json=sample_payload(),
    )

    assert response.status_code == 200
    return response.json()


def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["semantic_evaluation"] in {
        "disabled",
        "configured",
    }


def test_default_policies_endpoint(client):
    response = client.get("/policies")

    assert response.status_code == 200
    assert len(response.json()) == 3


def test_evaluate_endpoint(client):
    result = create_sample_evaluation(client)

    assert result["conversation_id"] == "api-test-001"
    assert result["status"] == "violations_found"
    assert result["total_violations"] == 4
    assert result["evaluation_id"]
    assert result["semantic_status"] == "disabled"

    assert len(result["invariants"]) == 3

    assert any(
        v["policy_id"] == "SYS-UNAUTHORIZED-ACTION"
        for v in result["violations"]
    )


def test_invalid_evaluation_request(client):
    response = client.post("/evaluate", json={})

    assert response.status_code == 422


def test_evaluation_history_list(client):
    create_sample_evaluation(client)

    response = client.get("/evaluations")

    assert response.status_code == 200

    records = response.json()

    assert len(records) == 1
    assert records[0]["conversation_id"] == "api-test-001"
    assert records[0]["total_violations"] == 4


def test_get_evaluation_details(client):
    result = create_sample_evaluation(client)

    response = client.get(
        f"/evaluations/{result['evaluation_id']}"
    )

    assert response.status_code == 200

    details = response.json()

    assert details["conversation_id"] == "api-test-001"
    assert details["total_violations"] == 4
    assert len(details["violations"]) == 4


def test_conversation_evaluation_history(client):
    create_sample_evaluation(client)

    response = client.get(
        "/conversations/api-test-001/evaluations"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_nonexistent_evaluation_returns_404(client):
    response = client.get(
        "/evaluations/nonexistent-id"
    )

    assert response.status_code == 404
