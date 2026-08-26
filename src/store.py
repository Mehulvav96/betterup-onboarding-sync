import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Store(Protocol):
    def is_seen(self, event_id: str) -> bool: ...
    def mark_seen(self, event_id: str) -> None: ...
    def record(self, event_id: str, status: str, detail: dict) -> None: ...
    def dump_audit(self) -> str: ...


@dataclass
class MemoryStore:
    seen: set[str] = field(default_factory=set)
    audit_log: list[dict] = field(default_factory=list)

    def is_seen(self, event_id: str) -> bool:
        return event_id in self.seen

    def mark_seen(self, event_id: str) -> None:
        self.seen.add(event_id)

    def record(self, event_id: str, status: str, detail: dict) -> None:
        self.audit_log.append(
            {
                "event_id": event_id,
                "status": status,
                "detail": detail,
                "at": _now_iso(),
            }
        )

    def dump_audit(self) -> str:
        return json.dumps(self.audit_log, indent=2, default=str)


class SqliteStore:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._conn = sqlite3.connect(path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS seen ("
            "event_id TEXT PRIMARY KEY, at TEXT NOT NULL)"
        )
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS audit ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "event_id TEXT NOT NULL,"
            "status TEXT NOT NULL,"
            "detail TEXT NOT NULL,"
            "at TEXT NOT NULL)"
        )
        self._conn.commit()

    def is_seen(self, event_id: str) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM seen WHERE event_id = ?", (event_id,)
        ).fetchone()
        return row is not None

    def mark_seen(self, event_id: str) -> None:
        self._conn.execute(
            "INSERT OR IGNORE INTO seen (event_id, at) VALUES (?, ?)",
            (event_id, _now_iso()),
        )
        self._conn.commit()

    def record(self, event_id: str, status: str, detail: dict) -> None:
        self._conn.execute(
            "INSERT INTO audit (event_id, status, detail, at) VALUES (?, ?, ?, ?)",
            (event_id, status, json.dumps(detail, default=str), _now_iso()),
        )
        self._conn.commit()

    def dump_audit(self) -> str:
        rows = self._conn.execute(
            "SELECT event_id, status, detail, at FROM audit ORDER BY id"
        ).fetchall()
        log = [
            {
                "event_id": event_id,
                "status": status,
                "detail": json.loads(detail),
                "at": at,
            }
            for event_id, status, detail, at in rows
        ]
        return json.dumps(log, indent=2)
