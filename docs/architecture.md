# Architecture

![Architecture](architecture.svg)

## Flow of a run

1. **Read and validate** the feed. Rows are normalised (email lower-cased, department trimmed). Any invalid row aborts the run.
2. **Plan.** For each row the engine reads the IdP's current state (user, status, groups) and produces a list of actions.
3. **Order.** Leavers, then movers, then joiners.
4. **Apply** (skipped with `--dry-run`). Each step writes an audit record, including failures. One user failing does not stop the run.
5. **Orphan report.** Users that exist in the IdP but not in the feed are logged with `event=orphan`.

## Why no local state file

The engine derives the "before" picture from the IdP (current groups and profile) instead of a local database. That keeps the job stateless and safe to run from ephemeral compute, and it means manual drift is corrected on the next run.

## SCIM

Downstream applications are provisioned by Okta's SCIM connectors when group membership changes. This job only manages the IdP side; it does not call application SCIM endpoints directly.

## Failure modes

| Failure | Behaviour |
|---|---|
| IdP 429 | Sleep until `X-Rate-Limit-Reset`, retry up to 5 times |
| IdP 5xx | Exponential backoff, 4 attempts, then record `outcome=error` for that user |
| Group name in config not found in IdP | Run aborts before changes (configuration error) |
| Partial leaver (e.g. sessions cleared but deactivate failed) | Audit shows which step failed; next run retries remaining steps |
