import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.claude_handler import ClaudeResolver
from src.connectors import ExpoIT, Okta, build_default_connectors
from src.events import Event
from src.orchestrator import Orchestrator, Outcome
from src.store import MemoryStore


def fresh(store=None, connectors=None):
    store = store or MemoryStore()
    connectors = connectors or build_default_connectors()
    return Orchestrator(connectors, store, resolver=ClaudeResolver()), store, connectors


def banner(title: str) -> None:
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def show_state(connectors, person_id="P-0001") -> None:
    print("  final state:")
    for name, conn in connectors.items():
        print(f"    {name:<8} {conn.get(person_id)}")


def run(event: Event, orch: Orchestrator) -> Outcome:
    print(
        f"  event_id={event.event_id} field={event.field} "
        f"{event.old_value} -> {event.new_value}"
    )
    return orch.handle(event)


def scenario_1_happy_path():
    banner("1. happy path — start date change")
    orch, _, connectors = fresh()
    event = Event(
        event_id="evt_0001", type="hire.updated", person_id="P-0001",
        source="ashby", field="start_date",
        old_value="2026-09-08", new_value="2026-09-15",
    )
    outcome = run(event, orch)
    print(f"  status: {outcome.status}")
    show_state(connectors)


def scenario_2_idempotency():
    banner("2. same event delivered twice")
    orch, _, connectors = fresh()
    event = Event(
        event_id="evt_0001", type="hire.updated", person_id="P-0001",
        source="ashby", field="start_date",
        old_value="2026-09-08", new_value="2026-09-15",
    )
    run(event, orch)
    outcome = run(event, orch)
    print(f"  replay status: {outcome.status}")
    show_state(connectors)


def scenario_3_transient_retry():
    banner("3. okta flakes once, then recovers")
    connectors = build_default_connectors()
    connectors["okta"] = Okta("okta", data=connectors["okta"].data, transient_failures=1)
    orch, _, connectors = fresh(connectors=connectors)
    event = Event(
        event_id="evt_0002", type="hire.updated", person_id="P-0001",
        source="ashby", field="start_date",
        old_value="2026-09-08", new_value="2026-09-22",
    )
    outcome = run(event, orch)
    print(f"  status: {outcome.status}")
    print(f"  okta result: {outcome.results['okta']}")
    show_state(connectors)


def scenario_4_partial_failure():
    banner("4. expoit down, other systems still write")
    connectors = build_default_connectors()
    connectors["expoit"] = ExpoIT("expoit", data=connectors["expoit"].data, down=True)
    orch, _, connectors = fresh(connectors=connectors)
    event = Event(
        event_id="evt_0003", type="hire.updated", person_id="P-0001",
        source="ashby", field="start_date",
        old_value="2026-09-08", new_value="2026-09-29",
    )
    outcome = run(event, orch)
    print(f"  status: {outcome.status}")
    print(f"  dead-letter: {outcome.dead_letter}")
    show_state(connectors)


def scenario_5_conflict_escalation():
    banner("5. workday location doesn't match, stop and ask")
    connectors = build_default_connectors()
    connectors["workday"].set("P-0001", {"Location": "San Francisco"})
    orch, store, connectors = fresh(connectors=connectors)
    event = Event(
        event_id="evt_0004", type="hire.updated", person_id="P-0001",
        source="ashby", field="location",
        old_value="London", new_value="New York",
    )
    outcome = run(event, orch)
    print(f"  status: {outcome.status}")
    for d in outcome.decisions:
        print(f"  decision: {d.action.value}  confidence={d.confidence}  ({d.rationale})")
    show_state(connectors)


def main():
    scenario_1_happy_path()
    scenario_2_idempotency()
    scenario_3_transient_retry()
    scenario_4_partial_failure()
    scenario_5_conflict_escalation()

    banner("audit log")
    orch, store, connectors = fresh()
    event = Event(
        event_id="evt_0005", type="hire.updated", person_id="P-0001",
        source="ashby", field="start_date",
        old_value="2026-09-08", new_value="2026-09-30",
    )
    orch.handle(event)
    print(store.dump_audit())


if __name__ == "__main__":
    main()
