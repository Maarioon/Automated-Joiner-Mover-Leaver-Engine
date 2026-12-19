# Automated-Joiner-Mover-Leaver-Engine

> **New here? Start with the [step-by-step guide](docs/STEP-BY-STEP.md)** and the **[hands-on walkthrough](docs/WALKTHROUGH.md).** The guide walks through prerequisites, setup, building each component, deploying, verifying, troubleshooting and adapting the project to your own.

Joiner / Mover / Leaver reconciliation between an HR export and Okta. HR is the source of truth for *who should have an account and which department they are in*; this job makes the identity provider agree with it and writes an audit record for every decision.

![Architecture](docs/architecture.svg)

## What it does

| Event | Trigger in the HR feed | Action in the IdP |
|---|---|---|
| Joiner | `Active` and no IdP user for the email | Create + activate the user, add baseline and department groups |
| Mover | `Active` / `DepartmentChange` and department differs from the user's profile or managed group set | Update profile, remove stale managed groups, add new ones |
| Leaver | `Terminated` and IdP user still active | Revoke sessions, remove all managed groups, deactivate |
| Orphan report | IdP user not present in the feed | Reported only. Never auto-deleted |

Only groups listed in `config/groups.json` are considered **managed**. Anything else (for example a manually granted app group) is left untouched on movers and reported on leavers.

## Layout

```
jml/            engine, feed reader, IdP clients, audit writer, CLI
config/         department -> group mapping
data/           sample HR feed
tests/          engine tests against an in-memory IdP
docs/           architecture notes
```

## Running it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

export OKTA_ORG_URL=https://your-org.okta.com
export OKTA_API_TOKEN=...            # read from your secret store, not a file

# Always start with a dry run; it prints the plan and writes audit records flagged dry_run=true
python -m jml --feed data/hr_feed.sample.csv --dry-run

python -m jml --feed data/hr_feed.sample.csv
```

Exit codes: `0` success, `1` one or more per-user failures (the run continues past failures), `2` bad input (feed validation).

### Without an Okta tenant

`--idp memory` seeds an in-memory directory so you can see the engine behave:

```bash
python -m jml --feed data/hr_feed.sample.csv --idp memory
```

## Operational notes

- **Idempotent.** Running twice produces no second set of changes. A leaver that is already deprovisioned is a no-op.
- **Fail closed on the feed.** Unknown `status` values or missing columns abort the run before any change is made.
- **Termination first.** Leavers are processed before joiners and movers so access is removed as early in the run as possible.
- **Rate limits.** The Okta client honours `429` and `X-Rate-Limit-Reset`.
- **Token scope.** Create the API token under a service account whose admin role is limited to user lifecycle and group membership.
- **Scheduling.** Run from a scheduler (cron, GitHub Actions schedule, Lambda). Alert on exit code `1` and on audit lines with `outcome=error`.

## Audit record

One JSON object per line in `audit/jml-YYYYMMDD.jsonl`:

```json
{"ts":"2026-12-18T09:00:03Z","event":"leaver","login":"sam.ortiz@example.com","step":"deactivate","outcome":"ok","dry_run":false,"detail":{"groups_removed":["eng-all","github-users"]}}
```

## Tests

```bash
pytest -q
```
