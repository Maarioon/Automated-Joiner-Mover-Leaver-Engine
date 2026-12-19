# Hands-on walkthrough: build a Joiner / Mover / Leaver engine

You will run, read and then rebuild a small identity-lifecycle job. HR says who should have an account and in which department; the job makes the identity provider (Okta) agree, and writes an audit record for every decision. You can run the whole thing **without an Okta tenant** using the in-memory identity provider, so you can practise safely first.

Time: about 60 minutes. Needs: Python 3.11+, Git.

---

## Step 1. Install and run the safe demo

```powershell
git clone https://github.com/Maarioon/Automated-Joiner-Mover-Leaver-Engine.git
cd Automated-Joiner-Mover-Leaver-Engine
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m jml --feed data/hr_feed.sample.csv --idp memory --dry-run
```

`--dry-run` plans but changes nothing. `--idp memory` swaps Okta for a fake directory seeded in `jml/cli.py` with two people: `sam.ortiz@example.com` (Engineering, four groups) and `old.contractor@example.com` (Sales, one group).

**You should see** (copied from a real run):

```text
planned  leaver  sam.ortiz@example.com            clear_sessions
planned  leaver  sam.ortiz@example.com            remove_group {'group': 'all-employees'}
...
planned  leaver  sam.ortiz@example.com            deactivate
planned  joiner  dana.whitfield@example.com       create_user {'department': 'Engineering'}
planned  joiner  dana.whitfield@example.com       add_group {'group': 'all-employees'}
...
warning  orphan  old.contractor@example.com       report {'groups': ['all-employees']}
```

Now run it for real (still against the fake directory):

```powershell
python -m jml --feed data/hr_feed.sample.csv --idp memory
```

The same lines now say `ok` instead of `planned`, and a file such as `audit/jml-YYYYMMDD.jsonl` appears with one JSON object per line. Run it a **second time**: `sam.ortiz` produces no output because he is already deprovisioned. That is idempotency, one of the most important properties of this kind of job.

---

## Step 2. Understand the input: the HR feed

`data/hr_feed.sample.csv`:

| employee_id | email | department | status |
|---|---|---|---|
| 1001 | dana.whitfield@example.com | Engineering | Active |
| 1003 | sam.ortiz@example.com | Engineering | Terminated |
| 1004 | priya.nair@example.com | Security | DepartmentChange |

`jml/feed.py` (`load_feed`) is deliberately strict. Before anything touches the IdP it checks that all six columns exist, lowercases emails, and rejects the **whole file** if any row has an unknown status (only `Active`, `DepartmentChange`, `Terminated` are valid), a missing `@`, or a duplicate email. The CLI then exits with code `2`. Reason: a half-trusted feed can cause mass deprovisioning; failing before any change is cheap, failing halfway is not.

Try it: add a row with status `Fired`, rerun, and read the message `feed rejected: row 7: unknown status 'Fired'`. Remove it again.

---

## Step 3. Understand the policy: department to groups

`config/groups.json` is the business rule, kept as data not code:

```json
"baseline_groups": ["all-employees", "sso-users"],
"departments": { "Engineering": ["eng-all", "github-users"], "Security": ["sec-all", "eng-all", "splunk-users"], ... }
```

`GroupConfig` in `jml/engine.py` exposes two ideas:

- `desired(department)` = baseline groups plus that department's groups. Unknown department raises `KeyError`, which the engine turns into an audited error for that person rather than crashing the run.
- `managed` = the union of every group named in the file. **Only managed groups are ever added or removed.** If someone was manually given a group the file does not mention, the engine leaves it alone on a mover and reports it on a leaver (`unmanaged_groups` warning). This is how you automate safely next to humans.

---

## Step 4. Read the engine in the order it executes

Open `jml/engine.py`. `Engine.run(feed)`:

1. `ensure_groups_exist(managed)`: make sure target groups exist.
2. Split the feed into leavers and everyone else. **Leavers are processed first** so access is removed as early as possible.
3. For each other person: `get_user(email)`. `None` means joiner, otherwise mover.
4. `_report_orphans`: any active IdP user not in the feed is *reported*, never deleted.

The three handlers:

- `_joiner`: resolve wanted groups, `create_user`, then `add_to_group` for each group in sorted order (sorted so output and audit are deterministic).
- `_mover`: skip if the account is not active; compute `to_add = wanted - current_managed` and `to_remove = current_managed - wanted`; if both are empty and the department matches, **return without doing anything** (idempotent). Otherwise update department, remove stale groups, add new ones.
- `_leaver`: if already gone, return. Otherwise `clear_sessions` first (kills live logins), remove managed groups, warn about unmanaged groups, then `deactivate`.

Every individual change goes through `_step(...)`. It is the safety net:

```python
if self.dry_run:  audit "planned"; return True
try: fn()
except Exception: self.failures += 1; audit "error"; return False
audit "ok"
```

One failing user is recorded and the run **continues**; the CLI returns exit code `1` at the end so a scheduler can alert. Dry-run and real-run share the exact same code path, so the plan you review is the plan that executes.

---

## Step 5. Understand the adapter boundary

`jml/idp.py` defines `IdentityProvider`, an abstract class with eight small methods (`get_user`, `create_user`, `add_to_group`, `remove_from_group`, `clear_sessions`, `deactivate`, ...). The engine only knows this interface.

- `InMemoryIdP` is a dictionary-backed fake used by the tests and `--idp memory`.
- `OktaClient` implements the same interface against the Okta Management API with a `requests` session, `Authorization: SSWS <token>`, retry on HTTP 429 (honouring the rate-limit reset header, up to `MAX_RETRIES = 5`).

To support another IdP (Entra ID, Google Workspace) you write one new class with those eight methods. The engine and tests do not change. Practise: write `class LoggingIdP(InMemoryIdP)` that prints every call and pass it from a small script.

---

## Step 6. Run it against a real Okta org (optional)

1. In Okta create a service account whose admin role is limited to user lifecycle and group membership (not Super Admin).
2. Create an API token for it. Treat it as a password.
3. Set the environment variables in the same terminal:

   ```powershell
   $env:OKTA_ORG_URL  = "https://your-org.okta.com"
   $env:OKTA_API_TOKEN = "<token from your secret store>"
   ```
4. **Always dry-run first** and read every `planned` line:

   ```powershell
   python -m jml --feed data/hr_feed.sample.csv --dry-run
   ```
5. Only then run without `--dry-run`. Schedule it (cron, GitHub Actions schedule, Lambda) and alert on exit code `1` and on audit lines with `outcome=error`.

---

## Step 7. Read the audit trail

Each record from `jml/audit.py` has `ts`, `event` (joiner/mover/leaver/orphan), `login`, `step`, `outcome` (`ok`, `planned`, `error`, `skipped`, `warning`), `dry_run` and `detail`. It is append-only JSON Lines, so you can answer "who removed which group from whom, when" with a one-liner:

```powershell
Select-String '"login": "sam.ortiz' audit\*.jsonl
```

---

## Step 8. Prove behaviour with tests, then change something

```powershell
pytest -q
```

The tests drive the engine against `InMemoryIdP`. Exercise: add a **new department** end to end.

1. Add `"Legal": ["legal-all", "docusign-users"]` to `config/groups.json`.
2. Add a Legal employee to a copy of the CSV and run `--dry-run`; confirm the four expected groups.
3. Write a test next to the existing ones asserting that a Legal joiner ends with exactly baseline + legal groups.
4. Run `pytest -q`.

## Common mistakes to avoid

| Mistake | What this project does instead |
|---|---|
| Deleting accounts that are not in the feed | Orphans are reported only |
| Removing every group on a mover | Only managed groups are touched |
| Failing halfway on bad input | Feed validated first, exit code 2 |
| One error stopping everyone | Per-step try/except, run continues, exit code 1 |
| Re-running makes duplicates | Every handler checks current state first |
| Token in a file | Token comes from the environment |
