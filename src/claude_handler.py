from dataclasses import dataclass
from enum import Enum


class DecisionAction(str, Enum):
    USE_INCOMING = "use_incoming"
    USE_CURRENT = "use_current"
    ESCALATE = "escalate_human"


@dataclass(frozen=True)
class Conflict:
    person_id: str
    field: str
    incoming: dict[str, object]
    current: dict[str, object]


@dataclass(frozen=True)
class Decision:
    action: DecisionAction
    canonical_value: object
    rationale: str
    confidence: float


class ClaudeResolver:
    def resolve(self, conflict: Conflict) -> Decision:
        incoming_values = [v for v in conflict.incoming.values() if v is not None]
        current_values = [v for v in conflict.current.values() if v is not None]

        # empty vs present is not really a conflict
        if incoming_values and not current_values:
            return Decision(
                DecisionAction.USE_INCOMING,
                incoming_values[0],
                "other systems hold no value for this field",
                1.0,
            )
        if current_values and not incoming_values:
            return Decision(
                DecisionAction.USE_CURRENT,
                current_values[0],
                "incoming change has no value for this field",
                1.0,
            )

        if set(map(str, incoming_values)) == set(map(str, current_values)):
            return Decision(
                DecisionAction.USE_INCOMING,
                incoming_values[0],
                "systems agree; no conflict",
                1.0,
            )

        return self._call_claude(conflict, incoming_values, current_values)

    def _call_claude(
        self, conflict: Conflict, incoming_values: list, current_values: list
    ) -> Decision:
        prompt = self._build_prompt(conflict, incoming_values, current_values)
        # mocked; same json shape as a real messages/mcp call
        raw = self._mock_model(prompt)
        return Decision(
            action=DecisionAction(raw["action"]),
            canonical_value=raw["canonical_value"],
            rationale=raw["rationale"],
            confidence=float(raw["confidence"]),
        )

    @staticmethod
    def _build_prompt(conflict: Conflict, incoming: list, current: list) -> str:
        return (
            "You are reconciling employee onboarding data across HR systems.\n"
            f"Person {conflict.person_id}, field '{conflict.field}'.\n"
            f"Incoming change (source: {', '.join(conflict.incoming)}): {incoming}\n"
            f"Conflicting value already in system(s) ({', '.join(conflict.current)}): {current}\n"
            "Decide the canonical value and reply with JSON: "
            '{"action": "use_incoming"|"use_current"|"escalate_human", '
            '"canonical_value": ..., "rationale": "...", "confidence": 0.0-1.0}.'
        )

    @staticmethod
    def _mock_model(prompt: str) -> dict:
        return {
            "action": "escalate_human",
            "canonical_value": None,
            "rationale": "Values differ in a way that could cascade to legal name, "
            "email, and shipping; a human should confirm before we overwrite.",
            "confidence": 0.55,
        }
