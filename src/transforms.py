from datetime import date, timedelta
from typing import Callable


def identity(value: object, **_kwargs: object) -> object:
    return value


def minus_days(value: object, days: int = 5, **_kwargs: object) -> object:
    # calendar days, not business days
    start = date.fromisoformat(str(value))
    return (start - timedelta(days=int(days))).isoformat()


REGISTRY: dict[str, Callable[..., object]] = {
    "identity": identity,
    "minus_days": minus_days,
}


def bind(name: str, **kwargs: object) -> Callable[[object], object]:
    if name not in REGISTRY:
        raise ValueError(f"unknown transform {name!r}; known: {sorted(REGISTRY)}")
    fn = REGISTRY[name]

    def _apply(value: object) -> object:
        return fn(value, **kwargs)

    _apply.__name__ = name
    return _apply
