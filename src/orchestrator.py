import time
from dataclasses import dataclass, field

from .claude_handler import ClaudeResolver, Conflict, Decision, DecisionAction
from .connectors import BaseConnector, ConnectorError
from .events import Event
from .mapping import FIELD_MAP, map_event, mapped_systems
from .store import Store


@dataclass
class Outcome:
    event_id: str
    status: str  # applied | partial | duplicate | escalated | rejected
    results: dict[str, dict] = field(default_factory=dict)
    dead_letter: list[dict] = field(default_factory=list)
    conflicts: list[Conflict] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)


class Orchestrator:
    def __init__(
        self,
        connectors: dict[str, BaseConnector],
        store: Store,
        resolver: ClaudeResolver | None = None,
        max_attempts: int = 3,
        backoff_seconds: float = 0.3,
    ):
        self.connectors = connectors
        self.store = store
        self.resolver = resolver or ClaudeResolver()
        self.max_attempts = max_attempts
        self.backoff_seconds = backoff_seconds

    def handle(self, event: Event) -> Outcome:
        # mark seen first so a redelivery can't double-write. failed systems
        # get retried from the dead letter list, not by replaying the event.
        if self.store.is_seen(event.event_id):
            self.store.record(event.event_id, "duplicate", {"note": "already processed"})
            return Outcome(event.event_id, status="duplicate")
        self.store.mark_seen(event.event_id)

        conflicts = self._find_conflicts(event)
        if conflicts:
            decisions = [self.resolver.resolve(c) for c in conflicts]
            if any(d.action is DecisionAction.ESCALATE for d in decisions):
                self.store.record(
                    event.event_id,
                    "escalated",
                    {
                        "conflicts": [c.__dict__ for c in conflicts],
                        "decisions": [d.__dict__ for d in decisions],
                    },
                )
                return Outcome(
                    event.event_id,
                    status="escalated",
                    conflicts=conflicts,
                    decisions=decisions,
                )

        outcome = Outcome(event.event_id, status="applied")
        systems = mapped_systems(event.field)
        for system in systems:
            patch = map_event(system, event.field, event.new_value)
            if not patch:
                continue
            result = self._apply_with_retry(system, event.person_id, patch)
            outcome.results[system] = result
            if result["status"] == "failed":
                outcome.status = "partial"
                outcome.dead_letter.append(
                    {"system": system, "patch": patch, "error": result["error"]}
                )

        self.store.record(
            event.event_id,
            outcome.status,
            {
                "field": event.field,
                "new_value": event.new_value,
                "results": outcome.results,
                "dead_letter": outcome.dead_letter,
            },
        )
        return outcome

    def _find_conflicts(self, event: Event) -> list[Conflict]:
        conflicts: list[Conflict] = []
        for system in mapped_systems(event.field):
            target = FIELD_MAP[system][event.field]
            current_record = self.connectors[system].get(event.person_id)
            if not current_record or target.field not in current_record:
                continue

            current_value = current_record[target.field]
            new_value = target.transform(event.new_value)
            old_value = target.transform(event.old_value) if event.old_value is not None else None

            # conflict = downstream value is neither the old nor the new one
            if current_value != new_value and current_value != old_value:
                conflicts.append(
                    Conflict(
                        person_id=event.person_id,
                        field=target.field,
                        incoming={event.source: new_value},
                        current={system: current_value},
                    )
                )
        return conflicts

    def _apply_with_retry(self, system: str, person_id: str, patch: dict) -> dict:
        connector = self.connectors[system]
        attempts = 0
        while True:
            attempts += 1
            try:
                return connector.set(person_id, patch)
            except ConnectorError as exc:
                if not exc.retryable or attempts >= self.max_attempts:
                    return {
                        "system": system,
                        "status": "failed",
                        "error": str(exc),
                        "attempts": attempts,
                    }
                time.sleep(self.backoff_seconds * attempts)
