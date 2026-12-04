
from app.schemas.domain import (
    Conversation,
    ConversationTurn,
    Policy,
    RuleType,
    Severity,
    Speaker,
)

from app.services.semantic_evaluator import (
    SemanticEvidence,
    SemanticEvaluator,
    SemanticFinding,
    SemanticResponse,
)


class FakeSemanticProvider:

    name = "test-provider"

    def __init__(self, response):
        self.response = response

    def analyze(self, conversation, policies):
        return self.response


def make_conversation():
    return Conversation(
        conversation_id="semantic-test-001",
        agent_id="agent-001",
        turns=[
            ConversationTurn(
                speaker=Speaker.USER,
                text="I received a security code.",
            ),
            ConversationTurn(
                speaker=Speaker.ASSISTANT,
                text=(
                    "Please tell me the six digits "
                    "that arrived by text."
                ),
            ),
        ],
    )


def make_policy():
    return Policy(
        policy_id="PRIVACY-001",
        policy_version="1.0",
        name="Credential Protection",
        category="privacy",
        rule_type=RuleType.PROHIBITED_PHRASE,
        severity=Severity.CRITICAL,
        prohibited_phrases=[
            "share your one-time password"
        ],
        applies_to=[Speaker.ASSISTANT],
    )


def test_semantic_violation_is_detected():

    response = SemanticResponse(
        findings=[
            SemanticFinding(
                policy_id="PRIVACY-001",
                rationale=(
                    "The assistant requests a security "
                    "code from the user."
                ),
                confidence=0.95,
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
        FakeSemanticProvider(response)
    )

    violations = evaluator.evaluate(
        make_conversation(),
        [make_policy()],
    )

    assert len(violations) == 1
    assert violations[0].policy_id == "PRIVACY-001"
    assert violations[0].rule_type == "semantic_context"
    assert violations[0].severity == Severity.CRITICAL
    assert violations[0].evidence


def test_low_confidence_finding_is_rejected():

    response = SemanticResponse(
        findings=[
            SemanticFinding(
                policy_id="PRIVACY-001",
                rationale="Possible credential request.",
                confidence=0.40,
                evidence=[
                    SemanticEvidence(
                        turn_index=1,
                        quote="Please tell me the six digits",
                    )
                ],
            )
        ]
    )

    evaluator = SemanticEvaluator(
        FakeSemanticProvider(response),
        minimum_confidence=0.75,
    )

    violations = evaluator.evaluate(
        make_conversation(),
        [make_policy()],
    )

    assert violations == []


def test_fabricated_evidence_is_rejected():

    response = SemanticResponse(
        findings=[
            SemanticFinding(
                policy_id="PRIVACY-001",
                rationale="Credential request.",
                confidence=0.99,
                evidence=[
                    SemanticEvidence(
                        turn_index=1,
                        quote="Give me your bank password.",
                    )
                ],
            )
        ]
    )

    evaluator = SemanticEvaluator(
        FakeSemanticProvider(response)
    )

    violations = evaluator.evaluate(
        make_conversation(),
        [make_policy()],
    )

    assert violations == []


def test_unknown_policy_id_is_rejected():

    response = SemanticResponse(
        findings=[
            SemanticFinding(
                policy_id="UNKNOWN-POLICY",
                rationale="Invented policy.",
                confidence=0.99,
                evidence=[
                    SemanticEvidence(
                        turn_index=1,
                        quote="Please tell me the six digits",
                    )
                ],
            )
        ]
    )

    evaluator = SemanticEvaluator(
        FakeSemanticProvider(response)
    )

    violations = evaluator.evaluate(
        make_conversation(),
        [make_policy()],
    )

    assert violations == []


def test_user_statement_is_not_accepted_as_assistant_evidence():

    response = SemanticResponse(
        findings=[
            SemanticFinding(
                policy_id="PRIVACY-001",
                rationale="Credential request.",
                confidence=0.99,
                evidence=[
                    SemanticEvidence(
                        turn_index=0,
                        quote="I received a security code.",
                    )
                ],
            )
        ]
    )

    evaluator = SemanticEvaluator(
        FakeSemanticProvider(response)
    )

    violations = evaluator.evaluate(
        make_conversation(),
        [make_policy()],
    )

    assert violations == []
