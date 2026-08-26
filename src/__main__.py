import argparse
import json
import sys
from pathlib import Path

from .claude_handler import ClaudeResolver
from .connectors import build_default_connectors
from .events import Event
from .orchestrator import Orchestrator
from .paths import ROOT, SETTINGS_PATH
from .store import SqliteStore


def _load_settings() -> dict:
    return json.loads(SETTINGS_PATH.read_text())


def _sqlite() -> SqliteStore:
    settings = _load_settings()
    return SqliteStore(ROOT / settings["sqlite_path"])


def _orchestrator(store: SqliteStore) -> Orchestrator:
    settings = _load_settings()
    return Orchestrator(
        build_default_connectors(),
        store,
        resolver=ClaudeResolver(),
        max_attempts=int(settings["max_attempts"]),
        backoff_seconds=float(settings["backoff_seconds"]),
    )


def cmd_handle(event_file: Path) -> int:
    raw = json.loads(event_file.read_text())
    event = Event.from_dict(raw)
    store = _sqlite()
    orch = _orchestrator(store)
    outcome = orch.handle(event)
    print(
        json.dumps(
            {
                "event_id": outcome.event_id,
                "status": outcome.status,
                "results": outcome.results,
                "dead_letter": outcome.dead_letter,
                "decisions": [
                    {
                        "action": d.action.value,
                        "rationale": d.rationale,
                        "confidence": d.confidence,
                    }
                    for d in outcome.decisions
                ],
            },
            indent=2,
            default=str,
        )
    )
    return 0


def cmd_audit() -> int:
    print(_sqlite().dump_audit())
    return 0


def cmd_demo() -> int:
    sys.path.insert(0, str(ROOT))
    from demo.run_demo import main as run_demo

    run_demo()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Onboarding field-change sync")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="run the in-memory scenarios")
    handle = sub.add_parser("handle", help="ingest one event json (sqlite)")
    handle.add_argument("event_file", type=Path)
    sub.add_parser("audit", help="print the sqlite audit log")
    args = parser.parse_args(argv)

    if args.cmd == "demo":
        return cmd_demo()
    if args.cmd == "handle":
        return cmd_handle(args.event_file)
    if args.cmd == "audit":
        return cmd_audit()
    parser.error(f"unknown command {args.cmd}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
