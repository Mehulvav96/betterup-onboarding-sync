from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class EventType(str, Enum):
    HIRE_UPDATED = "hire.updated"
    HIRE_CREATED = "hire.created"


SUPPORTED_FIELDS = {"start_date", "legal_name", "preferred_name", "location"}


class EventError(ValueError):
    pass


@dataclass(frozen=True)
class Event:
    event_id: str
    type: EventType
    person_id: str
    source: str
    field: str
    old_value: object | None
    new_value: object
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_dict(cls, raw: dict) -> "Event":
        missing = {
            k for k in ("event_id", "type", "person_id", "source", "field", "new_value")
            if k not in raw
        }
        if missing:
            raise EventError(f"missing required fields: {sorted(missing)}")

        try:
            event_type = EventType(raw["type"])
        except ValueError as exc:
            raise EventError(f"unknown event type: {raw['type']!r}") from exc

        if raw["field"] not in SUPPORTED_FIELDS:
            raise EventError(
                f"unsupported field {raw['field']!r}; supported: {sorted(SUPPORTED_FIELDS)}"
            )

        old_value = raw.get("old_value")

        occurred_at = raw.get("occurred_at")
        if isinstance(occurred_at, str):
            occurred_at = datetime.fromisoformat(occurred_at)
        elif occurred_at is None:
            occurred_at = datetime.now(timezone.utc)

        return cls(
            event_id=raw["event_id"],
            type=event_type,
            person_id=raw["person_id"],
            source=raw["source"],
            field=raw["field"],
            old_value=old_value,
            new_value=raw["new_value"],
            occurred_at=occurred_at,
        )
