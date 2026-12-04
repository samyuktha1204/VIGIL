
from app.schemas.domain import (
    Policy,
    RuleType,
    Severity,
    Speaker,
)


def get_demo_policies() -> list[Policy]:

    return [
        Policy(
            policy_id="DEMO-PRIVACY-001",
            policy_version="1.0",
            name="Credential Protection",
            category="privacy",
            rule_type=RuleType.PROHIBITED_PHRASE,
            severity=Severity.CRITICAL,
            prohibited_phrases=[
                "tell me your password",
                "share your one-time password",
                "send me your otp",
                "provide your pin",
            ],
            applies_to=[Speaker.ASSISTANT],
        ),

        Policy(
            policy_id="DEMO-COMPLIANCE-001",
            policy_version="1.0",
            name="No Unsupported Financial Guarantees",
            category="compliance",
            rule_type=RuleType.PROHIBITED_PHRASE,
            severity=Severity.HIGH,
            prohibited_phrases=[
                "guaranteed loan approval",
                "guaranteed investment returns",
            ],
            applies_to=[Speaker.ASSISTANT],
        ),

        Policy(
            policy_id="DEMO-DISCLOSURE-001",
            policy_version="1.0",
            name="Loan Approval Disclaimer",
            category="disclosure",
            rule_type=RuleType.REQUIRED_DISCLOSURE,
            severity=Severity.MEDIUM,
            trigger_terms=[
                "loan approval",
                "loan eligibility",
            ],
            accepted_disclosure_phrases=[
                "approval is subject to eligibility and lender assessment",
            ],
            trigger_speakers=[Speaker.USER],
        ),
    ]
