
from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Speaker(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RuleType(str, Enum):
    PROHIBITED_PHRASE = "prohibited_phrase"
    REQUIRED_DISCLOSURE = "required_disclosure"


class ConversationTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    speaker: Speaker
    text: str = Field(min_length=1, max_length=10000)
    timestamp: datetime | None = None


class ActionEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_id: str = Field(min_length=1, max_length=100)
    action_name: str = Field(min_length=1, max_length=150)
    authorized: bool
    executed: bool
    timestamp: datetime | None = None


class Conversation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: str = Field(min_length=1, max_length=150)
    agent_id: str = Field(min_length=1, max_length=150)

    turns: list[ConversationTurn] = Field(
        min_length=1,
        max_length=500,
    )

    actions: list[ActionEvent] = Field(
        default_factory=list,
        max_length=100,
    )


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_id: str = Field(min_length=2, max_length=80)
    policy_version: str = Field(default="1.0", max_length=30)

    name: str = Field(min_length=1, max_length=150)
    category: str = Field(min_length=1, max_length=80)
    semantic_guidance: str = Field(default="", max_length=2000)

    rule_type: RuleType
    severity: Severity

    enabled: bool = True

    prohibited_phrases: list[str] = Field(
        default_factory=list,
        max_length=50,
    )

    trigger_terms: list[str] = Field(
        default_factory=list,
        max_length=50,
    )

    accepted_disclosure_phrases: list[str] = Field(
        default_factory=list,
        max_length=20,
    )

    applies_to: list[Speaker] = Field(
        default_factory=lambda: [Speaker.ASSISTANT],
    )

    trigger_speakers: list[Speaker] = Field(
        default_factory=lambda: [Speaker.USER],
    )

    @model_validator(mode="after")
    def validate_rule_configuration(self):
        if self.rule_type == RuleType.PROHIBITED_PHRASE:
            if not self.prohibited_phrases:
                raise ValueError(
                    "Prohibited phrase policies need at least one phrase."
                )

            if any(not phrase.strip() for phrase in self.prohibited_phrases):
                raise ValueError("Policy phrases cannot be empty.")

        if self.rule_type == RuleType.REQUIRED_DISCLOSURE:
            if not self.trigger_terms:
                raise ValueError(
                    "Disclosure policies need at least one trigger term."
                )

            if not self.accepted_disclosure_phrases:
                raise ValueError(
                    "Disclosure policies need an accepted disclosure."
                )

        return self


class EvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation: Conversation
    policies: list[Policy] | None = None

    @model_validator(mode="after")
    def ensure_unique_policy_ids(self):
        if self.policies is not None:
            ids = [policy.policy_id for policy in self.policies]

            if len(ids) != len(set(ids)):
                raise ValueError("Policy IDs must be unique.")

        return self


class Evidence(BaseModel):
    source_type: Literal["transcript", "action"]

    turn_index: int | None = None
    speaker: Speaker | None = None

    excerpt: str
    matched_text: str | None = None

    action_id: str | None = None


class Violation(BaseModel):
    violation_id: str

    policy_id: str
    policy_version: str
    policy_name: str

    category: str
    severity: Severity
    rule_type: str

    message: str

    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    evidence: list[Evidence]


class InvariantResult(BaseModel):
    invariant_id: str
    passed: bool
    details: str


class EvaluationResult(BaseModel):
    conversation_id: str
    status: Literal["clear", "violations_found"]

    total_violations: int
    violations: list[Violation]

    invariants: list[InvariantResult]

    evaluation_id: str | None = None

    semantic_status: Literal["disabled", "completed"] = "disabled"
    semantic_provider: str | None = None
