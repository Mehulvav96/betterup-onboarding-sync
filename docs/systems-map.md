# Systems map

One hire is one person, but the same fields live in a few different places, with different names.

| System | What it holds | Start date field |
|---|---|---|
| Ashby | offer / candidate | `start_date` |
| Workday | HR record, legal name, location | `HireDate` |
| Okta / Lumos | login, email, apps | `startDate` |
| ExpoIT | laptop + shipping | `ship_by` (start minus 5 days) |
| Cohort tracker | which onboarding class | `cohort_week` |

Slack, Google Workspace, Highspot consume this stuff but aren't sources of truth.

## How it moves today

```
Ashby  --(someone copies it)-->  Workday
  |                                 |
  |                                 v
  +----> Okta / Lumos  <---->  ExpoIT
  |
  +----> cohort tracker
```

There isn't a real integration. It's people copying fields between tools.

## Where it breaks

- Start date / name / address changes after the offer, or an off-cycle hire is created in Workday, and the other systems stay stale.
- A bad value in Ashby gets copied into Workday, then Okta, then the shipping label.
- Hardware form, background check, Okta provisioning have deadlines (~7 days before start) and someone chases them by hand.

## What this repo does

It takes a field-change event and fans it out to the downstream systems.

```
event (start_date / name / location)
        |
        v
  already seen this event_id?  --> stop (duplicate)
        |
        v
  does any system already hold a different value?  --> conflict / Claude
        |
        v
  map fields (HireDate, startDate, ship_by, cohort_week)
        |
        v
  write to each system, retry if it flakes
  anything still failing goes to a dead-letter list
```

Identity is one internal `person_id`. Ashby / Workday / Okta ids would hang off that.
