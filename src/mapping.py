import json
from dataclasses import dataclass
from typing import Callable

from .paths import FIELD_MAP_PATH
from .transforms import bind, identity


@dataclass(frozen=True)
class Target:
    system: str
    field: str
    transform: Callable[[object], object] = identity


def _load_field_map() -> dict[str, dict[str, Target]]:
    raw = json.loads(FIELD_MAP_PATH.read_text())
    loaded: dict[str, dict[str, Target]] = {}
    for system, fields in raw.items():
        loaded[system] = {}
        for source_field, spec in fields.items():
            transform_name = spec.get("transform", "identity")
            extra = {k: v for k, v in spec.items() if k not in {"field", "transform"}}
            loaded[system][source_field] = Target(
                system=system,
                field=spec["field"],
                transform=bind(transform_name, **extra),
            )
    return loaded


FIELD_MAP: dict[str, dict[str, Target]] = _load_field_map()


def map_event(system: str, source_field: str, new_value: object) -> dict[str, object]:
    targets = FIELD_MAP.get(system, {})
    target = targets.get(source_field)
    if target is None:
        return {}
    return {target.field: target.transform(new_value)}


def mapped_systems(source_field: str) -> list[str]:
    return [sys for sys, targets in FIELD_MAP.items() if source_field in targets]
