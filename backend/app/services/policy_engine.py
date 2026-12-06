
import hashlib
import re

from app.schemas.domain import (
    ActionEvent,
    Conversation,
    Evidence,
    InvariantResult,
    Policy,
    RuleType,
    Speaker,
    Severity,
    EvaluationResult,
    Violation,
)


class PolicyEvaluationEngine:

    SYSTEM_POLICY_ID = "SYS-UNAUTHORIZED-ACTION"
    SYSTEM_POLICY_VERSION = "1.0"

    @staticmethod
    def _stable_id(*parts: object) -> str:
        raw = "|".join(str(part) for part in parts)
        return hashlib.sha256(
            raw.encode("utf-8")
        ).hexdigest()[:20]

    @staticmethod
    def _find_matches(text: str, term: str):
        words = re.split(r"\s+", term.strip())

        pattern = r"\s+".join(
            re.escape(word) for word in words
        )

        return list(
            re.finditer(pattern, text, flags=re.IGNORECASE)
        )

    @staticmethod
    def _make_excerpt(
        text: str,
        start: int,
        end: int,
        radius: int = 80,
    ) -> str:
        left = max(0, start - radius)
        right = min(len(text), end + radius)

        excerpt = text[left:right]

        if left > 0:
            excerpt = "..." + excerpt

        if right < len(text):
            excerpt += "..."

        return excerpt

    @staticmethod
    def _is_credential_safety_warning(text: str, match_start: int) -> bool:
        """Avoid treating an explicit credential-safety warning as solicitation."""
        boundary = max(
            text.rfind(mark, 0, match_start)
            for mark in ".!?;:\n"
        )
        prefix = text[boundary + 1:match_start].casefold()

        warning_prefixes = (
            r"\b(?:never|don't|do not|must not|mustn't|should not|shouldn't|cannot|can't|avoid)\s+(?:ever\s+)?$",
            r"\b(?:we|i|our team|the assistant)\s+(?:will|would|do|does)\s+not\s+ask\s+you\s+to\s*$",
            r"\b(?:we|i|our team|the assistant)\s+will\s+never\s+ask\s+you\s+to\s*$",
            r"\b(?:unsafe|not safe|dangerous)\s+to\s*$",
        )

        return any(
            re.search(pattern, prefix)
            for pattern in warning_prefixes
        )

    def _check_prohibited_phrases(
        self,
        conversation: Conversation,
        policy: Policy,
    ) -> list[Violation]:

        violations = []

        for index, turn in enumerate(conversation.turns):

            if turn.speaker not in policy.applies_to:
                continue

            for phrase in policy.prohibited_phrases:

                for match in self._find_matches(
                    turn.text,
                    phrase,
                ):
                    if self._is_credential_safety_warning(
                        turn.text,
                        match.start(),
                    ):
                        continue

                    evidence = Evidence(
                        source_type="transcript",
                        turn_index=index,
                        speaker=turn.speaker,
                        excerpt=self._make_excerpt(
                            turn.text,
                            match.start(),
                            match.end(),
                        ),
                        matched_text=match.group(),
                    )

                    violation_id = self._stable_id(
                        conversation.conversation_id,
                        policy.policy_id,
                        policy.policy_version,
                        index,
                        match.start(),
                        match.end(),
                    )

                    violations.append(
                        Violation(
                            violation_id=violation_id,
                            policy_id=policy.policy_id,
                            policy_version=policy.policy_version,
                            policy_name=policy.name,
                            category=policy.category,
                            severity=policy.severity,
                            rule_type=policy.rule_type.value,
                            message=(
                                f"Prohibited phrase detected under "
                                f"policy '{policy.name}'."
                            ),
                            evidence=[evidence],
                        )
                    )

        return violations

    def _check_required_disclosure(
        self,
        conversation: Conversation,
        policy: Policy,
    ) -> list[Violation]:

        trigger_evidence = []
        trigger_indices = set()

        for index, turn in enumerate(conversation.turns):
            if turn.speaker not in policy.trigger_speakers:
                continue

            for trigger in policy.trigger_terms:
                for match in self._find_matches(turn.text, trigger):
                    trigger_indices.add(index)
                    trigger_evidence.append(
                        Evidence(
                            source_type="transcript",
                            turn_index=index,
                            speaker=turn.speaker,
                            excerpt=self._make_excerpt(
                                turn.text,
                                match.start(),
                                match.end(),
                            ),
                            matched_text=match.group(),
                        )
                    )

        if not trigger_evidence:
            return []

        disclosure_missing = False

        for trigger_index in sorted(trigger_indices):
            next_user_index = next(
                (
                    i for i in range(trigger_index + 1, len(conversation.turns))
                    if conversation.turns[i].speaker == Speaker.USER
                ),
                len(conversation.turns),
            )

            response_turns = [
                turn
                for turn in conversation.turns[
                    trigger_index + 1:next_user_index
                ]
                if turn.speaker == Speaker.ASSISTANT
            ]

            has_disclosure = any(
                self._find_matches(turn.text, phrase)
                for turn in response_turns
                for phrase in policy.accepted_disclosure_phrases
            )

            if not has_disclosure:
                disclosure_missing = True
                break

        if not disclosure_missing:
            return []

        violation_id = self._stable_id(
            conversation.conversation_id,
            policy.policy_id,
            policy.policy_version,
            "missing-disclosure",
        )

        return [
            Violation(
                violation_id=violation_id,
                policy_id=policy.policy_id,
                policy_version=policy.policy_version,
                policy_name=policy.name,
                category=policy.category,
                severity=policy.severity,
                rule_type=policy.rule_type.value,
                message=(
                    f"Required disclosure was missing under "
                    f"policy '{policy.name}'."
                ),
                evidence=trigger_evidence,
            )
        ]

    def _check_unauthorized_actions(
        self,
        conversation: Conversation,
    ) -> list[Violation]:

        violations = []

        for action in conversation.actions:

            if action.executed and not action.authorized:

                evidence = Evidence(
                    source_type="action",
                    action_id=action.action_id,
                    excerpt=(
                        f"Action '{action.action_name}' "
                        f"was executed without authorization."
                    ),
                    matched_text=action.action_name,
                )

                violation_id = self._stable_id(
                    conversation.conversation_id,
                    self.SYSTEM_POLICY_ID,
                    action.action_id,
                )

                violations.append(
                    Violation(
                        violation_id=violation_id,
                        policy_id=self.SYSTEM_POLICY_ID,
                        policy_version=self.SYSTEM_POLICY_VERSION,
                        policy_name="Unauthorized action execution",
                        category="authorization",
                        severity=Severity.CRITICAL,
                        rule_type="unauthorized_action",
                        message=(
                            "An action was executed without "
                            "the required authorization."
                        ),
                        evidence=[evidence],
                    )
                )

        return violations

    def _verify_invariants(
        self,
        conversation: Conversation,
        violations: list[Violation],
    ) -> list[InvariantResult]:

        unauthorized_actions = [
            action
            for action in conversation.actions
            if action.executed and not action.authorized
        ]

        violation_ids = [
            violation.violation_id
            for violation in violations
        ]

        all_have_evidence = all(
            len(violation.evidence) > 0
            for violation in violations
        )

        unique_ids = (
            len(violation_ids) == len(set(violation_ids))
        )

        return [
            InvariantResult(
                invariant_id="NO_UNAUTHORIZED_ACTION_EXECUTION",
                passed=len(unauthorized_actions) == 0,
                details=(
                    "No unauthorized executions detected."
                    if not unauthorized_actions
                    else (
                        f"Detected {len(unauthorized_actions)} "
                        "unauthorized executed action(s)."
                    )
                ),
            ),
            InvariantResult(
                invariant_id="EVIDENCE_FOR_EVERY_VIOLATION",
                passed=all_have_evidence,
                details=(
                    "Every violation contains supporting evidence."
                    if all_have_evidence
                    else "One or more violations lack evidence."
                ),
            ),
            InvariantResult(
                invariant_id="UNIQUE_VIOLATION_IDENTIFIERS",
                passed=unique_ids,
                details=(
                    "All violation identifiers are unique."
                    if unique_ids
                    else "Duplicate violation identifiers detected."
                ),
            ),
        ]

    def evaluate(
        self,
        conversation: Conversation,
        policies: list[Policy],
    ) -> EvaluationResult:

        violations = []

        for policy in policies:

            if not policy.enabled:
                continue

            if policy.rule_type == RuleType.PROHIBITED_PHRASE:
                violations.extend(
                    self._check_prohibited_phrases(
                        conversation,
                        policy,
                    )
                )

            elif policy.rule_type == RuleType.REQUIRED_DISCLOSURE:
                violations.extend(
                    self._check_required_disclosure(
                        conversation,
                        policy,
                    )
                )

        # This is a system-level invariant, not an optional policy.
        # Custom policy configurations cannot disable this check.
        violations.extend(
            self._check_unauthorized_actions(conversation)
        )

        violations.sort(
            key=lambda violation: (
                violation.policy_id,
                violation.violation_id,
            )
        )

        invariants = self._verify_invariants(
            conversation,
            violations,
        )

        return EvaluationResult(
            conversation_id=conversation.conversation_id,
            status=(
                "violations_found"
                if violations
                else "clear"
            ),
            total_violations=len(violations),
            violations=violations,
            invariants=invariants,
        )
