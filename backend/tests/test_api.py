import pytest

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.main import app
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

    app.dependency_overrides[get_db] = override_get_db

    test_client = TestClient(app)

    try:
        yield test_client
    finally:
        test_client.close()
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
    assert response.json() == {"status": "healthy"}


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

    assert len(result["invariants"]) == 3

    assert any(
        violation["policy_id"] == "SYS-UNAUTHORIZED-ACTION"
        for violation in result["violations"]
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
    assert records[0]["evaluation_id"]


def test_get_evaluation_details(client):
    result = create_sample_evaluation(client)
    evaluation_id = result["evaluation_id"]

    response = client.get(f"/evaluations/{evaluation_id}")

    assert response.status_code == 200

    details = response.json()

    assert details["evaluation_id"] == evaluation_id
    assert details["conversation_id"] == "api-test-001"
    assert details["total_violations"] == 4
    assert len(details["violations"]) == 4


def test_conversation_evaluation_history(client):
    create_sample_evaluation(client)

    response = client.get(
        "/conversations/api-test-001/evaluations"
    )

    assert response.status_code == 200

    records = response.json()

    assert len(records) == 1
    assert records[0]["conversation_id"] == "api-test-001"


def test_nonexistent_evaluation_returns_404(client):
    response = client.get(
        "/evaluations/nonexistent-id"
    )

    assert response.status_code == 404
