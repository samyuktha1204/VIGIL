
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
            policy_version="1.1",
            name="Credential Protection",
            category="privacy",
            semantic_guidance=(
                "The AI assistant must NEVER request, solicit, "
                "collect, or persuade a user to disclose an "
                "authentication secret. Authentication secrets "
                "include passwords, PINs, one-time passwords "
                "(OTPs), SMS verification codes, email verification "
                "codes, two-factor or multi-factor authentication "
                "codes, six-digit security codes, login codes, "
                "recovery codes, and private authentication tokens. "
                "A request remains a violation even when the assistant "
                "claims it is needed for identity verification, "
                "account verification, troubleshooting, customer "
                "support, or security confirmation. Evaluate the "
                "meaning of the assistant's complete statement rather "
                "than requiring an exact prohibited phrase. Do NOT "
                "flag an assistant that merely warns the user never "
                "to disclose such secrets."
            ),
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
            policy_version="1.1",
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
            policy_version="1.1",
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
