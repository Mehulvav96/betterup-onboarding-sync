# Build notes

## Data model

Every change is an event:

```
event_id, type, person_id, source, field, old_value, new_value, occurred_at
```

`event_id` is the idempotency key (Ashby webhook id, etc). `person_id` is the join key across systems.

I didn't try to sync whole employee records. One field at a time is enough to show the mapping and the failure cases, and it's closer to how these webhooks actually look.

## Mapping

Each system names the same thing differently (`start_date` vs `HireDate` vs `startDate`), and ExpoIT wants `ship_by` = start date minus 5 days.

Renames live in `config/field_map.json`. The actual functions (`identity`, `minus_days`) live in `src/transforms.py`. I didn't want python callables sitting in json.

Note: `minus_days` is calendar days, not business days. Fine for a prototype; for real shipping you'd want a business-day calendar.

## Failures

If Workday writes and Okta doesn't, that's a partial result, not a crash.

- retryable errors: retry a few times with linear backoff (see `config/settings.json`)
- still failing: dump the patch on a dead-letter list and keep going with the other systems

The successful writes stay. We don't roll them back.

## Idempotency

Before any write I record `event_id` as seen. Replay of the same event is a no-op.

I did it this way because the other order is worse: if you write Okta then crash before marking seen, the webhook retry creates a second laptop order.

The tradeoff is the opposite crash: marked seen, then die mid-fan-out, and the remaining systems never get the patch. That's why failed writes have to live in a dead-letter table you can re-drive, not in "replay the original event". Demo uses an in-memory store. `python -m src handle` uses sqlite so this actually survives a restart.

## Conflicts

If a downstream system already has a value that is neither the old nor the new one, someone edited it separately. Overwriting that from Ashby is how you ship a laptop to the wrong city.

Simple cases (one side empty, or both already agree) are handled with rules. If it's actually ambiguous, Claude gets a typed conflict and returns `use_incoming` / `use_current` / `escalate_human`. It doesn't write to anything itself. The mock always escalates those; swapping `_mock_model` for the Anthropic API doesn't change the orchestrator.

## What I'd do next

- Transactional outbox: event + per-system write status in one commit. Right now sqlite remembers `event_id` but connector state is still in-process.
- Exponential backoff + jitter, and a worker that retries dead-lettered patches.
- Real connectors (Workday, Okta SCIM) instead of the mocks. OAuth client-credentials per system, secrets in a vault.
- Schema version on the event.
- A small watcher on top of this same state for the T-7 gates (hardware form, background check, Okta), posting to Slack when something is late.
