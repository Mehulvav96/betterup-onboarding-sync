# onboarding-sync

When a hire field changes (start date, name, location), this pushes the update to Workday, Okta, ExpoIT, and the cohort tracker.

Connectors are mocked so it runs without credentials. Mapping, retries, and the sqlite event log are real. Stdlib only.

## Run

From this folder:

```bash
python demo/run_demo.py
```

That walks through a start-date change, a duplicate delivery, a flaky Okta call, ExpoIT being down, and a location conflict.

To hit sqlite (so it survives a restart):

```bash
python -m src handle samples/start_date_changed.json
python -m src handle samples/start_date_changed.json   # same event_id -> duplicate
python -m src audit
```

`python -m src demo` is the same as `python demo/run_demo.py`.

## Layout

```
config/field_map.json   field names + transforms per system
config/settings.json    retry count, sqlite path
samples/                example events (what a webhook would look like)
src/orchestrator.py     dedupe -> validate -> map -> write
src/connectors.py       mocked workday / okta / expoit / tracker
src/claude_handler.py   conflict resolver (rules first, model only if needed)
data/sync.db            created on first `python -m src handle`
```

To add a system that only needs a rename, edit `config/field_map.json`. Anything that needs new math goes in `src/transforms.py`.
