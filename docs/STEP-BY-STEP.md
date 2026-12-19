# Automated-Joiner-Mover-Leaver-Engine: step-by-step guide

> Follow this document from top to bottom and you will have the whole project running on your own machine, understand every moving part, and know exactly what to change to build your own version. Commands are given for **Windows PowerShell** and for **macOS / Linux (bash)** wherever they differ.

## Contents

1. [What you are building](#what-you-are-building)
2. [Prerequisites](#prerequisites)
3. [Get the code](#get-the-code)
4. [Project map: what every file is for](#project-map-what-every-file-is-for)
5. [Set up your local environment](#set-up-your-local-environment)
6. [Build and understand it, step by step](#build-and-understand-it-step-by-step)
7. [Verify it works](#verify-it-works)
8. [How the CI pipeline protects you](#how-the-ci-pipeline-protects-you)
9. [Make it your own](#make-it-your-own)
10. [Troubleshooting](#troubleshooting)
11. [Clean up](#clean-up)
12. [Further reading](#further-reading)

## What you are building

Joiner / Mover / Leaver reconciliation between an HR export and Okta. HR is the source of truth for *who should have an account and which department they are in*; this job makes the identity provider agree with it and writes an audit record for every decision.

![Architecture](architecture.svg)

*Figure 1: the architecture you will assemble. The same diagram, with a written walkthrough of every box and arrow, is in [architecture.md](architecture.md).*

| | |
|---|---|
| Difficulty | Beginner-friendly |
| Time to reproduce | 1 to 2 hours |
| What you need | Git, Python 3.11+, GNU Make (optional) |
| Cloud cost | Nothing. Everything runs locally. |

**How much has been verified.** The unit tests pass (10 tests on the last run). Anything not listed here is a design described in the documentation rather than something measured.

## Prerequisites

Install each tool below, then run its check command. Every check should print a version number rather than an error.

| Tool | Windows (PowerShell) | macOS (Homebrew) | Check |
|---|---|---|---|
| Git | `winget install --id Git.Git -e` | `brew install git` | `git --version` |
| Python 3.12+ | `winget install --id Python.Python.3.12 -e` | `brew install python@3.12` | `python --version` |
| GNU Make (optional) | `winget install --id GnuWin32.Make -e` | `xcode-select --install` | `make --version` |

On Linux use your package manager (`apt`, `dnf`, ...) or the vendor's download page for the same tools.

## Get the code

```bash
git clone https://github.com/Maarioon/Automated-Joiner-Mover-Leaver-Engine.git
cd Automated-Joiner-Mover-Leaver-Engine
```
Look around before you run anything:

```bash
ls            # macOS / Linux
dir           # Windows
```
## Project map: what every file is for

| Path | What it is |
|---|---|
| `.editorconfig` | Editor formatting rules |
| `.github/workflows/ci.yml` | GitHub Actions pipeline (lint, test, validate on every push and pull request) |
| `.gitignore` | Files Git must never track (virtualenvs, state, secrets) |
| `LICENSE` | MIT license |
| `Makefile` | Shortcut targets: dev, test, lint, dry-run |
| `README.md` | Project overview |
| `config/groups.json` | JSON data or policy document |
| `data/hr_feed.sample.csv` | Sample data |
| `docs/architecture.md` | Documentation |
| `docs/architecture.svg` | Architecture diagram (vector) |
| `jml/__init__.py` | Package marker |
| `jml/__main__.py` | Python module |
| `jml/audit.py` | Python module |
| `jml/cli.py` | Python module |
| `jml/engine.py` | Python module |
| `jml/feed.py` | Python module |
| `jml/idp.py` | Identity-provider adapters. |
| `jml/models.py` | Python module |
| `pyproject.toml` | Python package metadata and tool settings |
| `tests/conftest.py` | pytest configuration so tests can import the project from the repo root |
| `tests/test_engine.py` | Unit tests (10 test functions) |

## Set up your local environment

**Step 1. Create an isolated Python environment** so this project's packages do not mix with anything else on your machine.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
If PowerShell refuses to run the script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry.

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```
Your prompt now starts with `(.venv)`. Everything you install from here stays inside this folder.

**Step 2. Install the dependencies.**

```bash
pip install -e ".[dev]"
```
**Step 3. Run the tests.** This is the quickest way to prove your environment is correct.

```bash
python -m pytest -v
```
What you should see: every test line ending in `PASSED`, and a final summary like:

```text
10 passed, 1 warning in 0.11s
```
## Build and understand it, step by step

This is the heart of the guide. Each step explains **what** you are building, **why** it is designed that way, and shows the real code from this repository so you can copy the approach for your own project.

### Step 1. The jml/__main__.py module

**What and why.** The `jml/__main__.py` module

**Files for this step:** `jml/__main__.py`

<details>
<summary><code>jml/__main__.py</code> (3 lines) &mdash; click to read the full file</summary>

```python
from jml.cli import main

raise SystemExit(main())
```

</details>

**Checkpoint 1.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 2. The jml/audit.py module

**What and why.** The `jml/audit.py` module

**Files for this step:** `jml/audit.py`

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `AuditLog` | class | `` | Append-only JSON-lines audit writer. Methods: `write`, `close` |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `AuditLog.__init__` (line 11)
  - **Takes** `directory` (`str | Path | None`), `dry_run` (`bool`)
  - **Decides on** `directory`
  - **Calls** `Path`, `mkdir`, `strftime`, `open`, `now`
  - **Updates state** `self.dry_run`, `self.records`, `self._fh`
- `AuditLog.write` (line 21)
  - **Takes** `event` (`str`), `login` (`str`), `step` (`str`), `outcome` (`str`)
  - **Decides on** `self._fh`
  - **Calls** `strftime`, `write`, `flush`, `now`, `dumps`
  - **Returns** `rec`
- `AuditLog.close` (line 37)
  - **Decides on** `self._fh`
  - **Calls** `close`

<details>
<summary><code>jml/audit.py</code> (39 lines) &mdash; click to read the full file</summary>

```python
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


class AuditLog:
    """Append-only JSON-lines audit writer."""

    def __init__(self, directory: str | Path | None, dry_run: bool = False):
        self.dry_run = dry_run
        self.records: list[dict] = []
        self._fh = None
        if directory:
            d = Path(directory)
            d.mkdir(parents=True, exist_ok=True)
            name = datetime.now(timezone.utc).strftime("jml-%Y%m%d.jsonl")
            self._fh = (d / name).open("a", encoding="utf-8")

    def write(self, event: str, login: str, step: str, outcome: str = "ok", **detail) -> dict:
        rec = {
            "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "event": event,
            "login": login,
            "step": step,
            "outcome": outcome,
            "dry_run": self.dry_run,
            "detail": detail,
        }
        self.records.append(rec)
        if self._fh:
            self._fh.write(json.dumps(rec, sort_keys=True) + "\n")
            self._fh.flush()
        return rec

    def close(self) -> None:
        if self._fh:
            self._fh.close()
```

</details>

**Checkpoint 2.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 3. The jml/cli.py module

**What and why.** The `jml/cli.py` module

**Files for this step:** `jml/cli.py`

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `build_parser` | def | `() -> argparse.ArgumentParser` | see source |
| `main` | def | `(argv: list[str] | None=None) -> int` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `build_parser` (line 13)
  - **Calls** `ArgumentParser`, `add_argument`
  - **Returns** `ap`
- `main` (line 23)
  - **Takes** `argv` (`list[str] | None`)
  - **Decides on** `args.idp == 'memory'`; `not url or not token`
  - **Calls** `parse_args`, `load`, `AuditLog`, `Engine`, `load_feed`, `InMemoryIdP`, `seed`, `OktaClient`
  - **Returns** `1 if engine.failures else 0`; `2`

<details>
<summary><code>jml/cli.py</code> (54 lines) &mdash; click to read the full file</summary>

```python
from __future__ import annotations

import argparse
import os
import sys

from jml.audit import AuditLog
from jml.engine import Engine, GroupConfig
from jml.feed import FeedError, load_feed
from jml.idp import InMemoryIdP, OktaClient


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="jml", description="Reconcile an HR feed with the identity provider")
    ap.add_argument("--feed", required=True, help="CSV or JSON HR export")
    ap.add_argument("--config", default="config/groups.json")
    ap.add_argument("--audit-dir", default="audit")
    ap.add_argument("--idp", choices=["okta", "memory"], default="okta")
    ap.add_argument("--dry-run", action="store_true", help="plan only; make no changes")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        feed = load_feed(args.feed)
    except FeedError as exc:
        print(f"feed rejected: {exc}", file=sys.stderr)
        return 2

    cfg = GroupConfig.load(args.config)

    if args.idp == "memory":
        idp = InMemoryIdP()
        idp.seed("sam.ortiz@example.com", "Engineering", {"all-employees", "sso-users", "eng-all", "github-users"})
        idp.seed("old.contractor@example.com", "Sales", {"all-employees"})
    else:
        url, token = os.environ.get("OKTA_ORG_URL"), os.environ.get("OKTA_API_TOKEN")
        if not url or not token:
            print("OKTA_ORG_URL and OKTA_API_TOKEN must be set", file=sys.stderr)
            return 2
        idp = OktaClient(url, token)

    audit = AuditLog(args.audit_dir, dry_run=args.dry_run)
    engine = Engine(idp, cfg, audit, dry_run=args.dry_run)
    try:
        engine.run(feed)
    finally:
        audit.close()

    for r in audit.records:
        print(f"{r['outcome']:<8} {r['event']:<7} {r['login']:<32} {r['step']} {r['detail'] or ''}")
    return 1 if engine.failures else 0
```

</details>

**Checkpoint 3.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 4. The jml/engine.py module

**What and why.** The `jml/engine.py` module

**Files for this step:** `jml/engine.py`

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `GroupConfig` | class | `` | Methods: `load`, `managed`, `desired` |
| `Engine` | class | `` | Methods: `_step`, `run`, `_joiner`, `_mover`, `_leaver`, `_report_orphans` |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `GroupConfig.load` (line 19)
  - **Takes** `path` (`str | Path`)
  - **Calls** `loads`, `cls`, `read_text`, `tuple`, `Path`
  - **Returns** `cls(baseline=tuple(raw['baseline_groups']), departments={k: tuple(v) f`
- `GroupConfig.managed` (line 27)
  - **Calls** `update`
  - **Returns** `out`
- `GroupConfig.desired` (line 33)
  - **Takes** `department` (`str`)
  - **Decides on** `department not in self.departments`
  - **Calls** `KeyError`
  - **Returns** `set(self.baseline) | set(self.departments[department])`
  - **Raises** `KeyError(department)`
- `Engine.__init__` (line 40)
  - **Takes** `idp` (`IdentityProvider`), `cfg` (`GroupConfig`), `audit` (`AuditLog`), `dry_run` (`bool`)
  - **Updates state** `self.failures`
- `Engine.run` (line 59)
  - **Takes** `feed` (`list[Employee]`)
  - **Decides on** `user is None`
  - **Calls** `ensure_groups_exist`, `_report_orphans`, `_leaver`, `get_user`, `_joiner`, `_mover`

<details>
<summary><code>jml/engine.py</code> (133 lines) &mdash; click to read the full file</summary>

```python
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from jml.audit import AuditLog
from jml.idp import IdentityProvider
from jml.models import Employee, IdpUser


@dataclass(frozen=True)
class GroupConfig:
    baseline: tuple[str, ...]
    departments: dict[str, tuple[str, ...]]

    @classmethod
    def load(cls, path: str | Path) -> "GroupConfig":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            baseline=tuple(raw["baseline_groups"]),
            departments={k: tuple(v) for k, v in raw["departments"].items()},
        )

    @property
    def managed(self) -> set[str]:
        out = set(self.baseline)
        for v in self.departments.values():
            out.update(v)
        return out

    def desired(self, department: str) -> set[str]:
        if department not in self.departments:
            raise KeyError(department)
        return set(self.baseline) | set(self.departments[department])


class Engine:
    def __init__(self, idp: IdentityProvider, cfg: GroupConfig, audit: AuditLog, dry_run: bool = False):
        self.idp, self.cfg, self.audit, self.dry_run = idp, cfg, audit, dry_run
        self.failures = 0

    # -- helpers ----------------------------------------------------------
    def _step(self, event: str, login: str, step: str, fn: Callable[[], None], **detail) -> bool:
        if self.dry_run:
            self.audit.write(event, login, step, "planned", **detail)
            return True
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - one user must not stop the run
            self.failures += 1
            self.audit.write(event, login, step, "error", error=str(exc), **detail)
            return False
        self.audit.write(event, login, step, "ok", **detail)
        return True

    # -- entry point ------------------------------------------------------
    def run(self, feed: list[Employee]) -> None:
        self.idp.ensure_groups_exist(self.cfg.managed)

        leavers = [e for e in feed if e.status == "Terminated"]
        others = [e for e in feed if e.status != "Terminated"]

        for emp in leavers:
            self._leaver(emp)
        for emp in others:
            user = self.idp.get_user(emp.email)
            if user is None:
                self._joiner(emp)
            else:
                self._mover(emp, user)

        self._report_orphans(feed)

    # -- joiner / mover / leaver -------------------------------------------
    def _joiner(self, emp: Employee) -> None:
        try:
            wanted = self.cfg.desired(emp.department)
        except KeyError:
            self.failures += 1
            self.audit.write("joiner", emp.email, "resolve_groups", "error", error=f"no mapping for department {emp.department!r}")
            return
        holder: dict[str, IdpUser] = {}

        def create():
            holder["u"] = self.idp.create_user(emp.email, emp.first_name, emp.last_name, emp.department, emp.employee_id)

        if not self._step("joiner", emp.email, "create_user", create, department=emp.department):
            return
        for g in sorted(wanted):
            self._step("joiner", emp.email, "add_group", lambda g=g: self.idp.add_to_group(holder["u"], g), group=g)

    def _mover(self, emp: Employee, user: IdpUser) -> None:
        if not user.is_active:
            self.audit.write("mover", emp.email, "skip", "skipped", reason=f"idp status {user.status}")
            return
        try:
            wanted = self.cfg.desired(emp.department)
        except KeyError:
            self.failures += 1
            self.audit.write("mover", emp.email, "resolve_groups", "error", error=f"no mapping for department {emp.department!r}")
            return
        current_managed = user.groups & self.cfg.managed
        to_add, to_remove = wanted - current_managed, current_managed - wanted
        if not to_add and not to_remove and user.department == emp.department:
            return  # already correct
        if user.department != emp.department:
            self._step("mover", emp.email, "set_department", lambda: self.idp.set_department(user, emp.department),
                       old=user.department, new=emp.department)
        for g in sorted(to_remove):
            self._step("mover", emp.email, "remove_group", lambda g=g: self.idp.remove_from_group(user, g), group=g)
        for g in sorted(to_add):
            self._step("mover", emp.email, "add_group", lambda g=g: self.idp.add_to_group(user, g), group=g)

    def _leaver(self, emp: Employee) -> None:
        user = self.idp.get_user(emp.email)
        if user is None or not user.is_active:
            return  # nothing to do; idempotent
        self._step("leaver", emp.email, "clear_sessions", lambda: self.idp.clear_sessions(user))
        managed = sorted(user.groups & self.cfg.managed)
        for g in managed:
            self._step("leaver", emp.email, "remove_group", lambda g=g: self.idp.remove_from_group(user, g), group=g)
        unmanaged = sorted(user.groups - self.cfg.managed)
        if unmanaged:
            self.audit.write("leaver", emp.email, "unmanaged_groups", "warning", groups=unmanaged)
        self._step("leaver", emp.email, "deactivate", lambda: self.idp.deactivate(user))

    def _report_orphans(self, feed: list[Employee]) -> None:
        known = {e.email for e in feed}
        for u in self.idp.list_users():
            if u.login not in known and u.is_active:
                self.audit.write("orphan", u.login, "report", "warning", groups=sorted(u.groups))
```

</details>

**Checkpoint 4.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 5. The jml/feed.py module

**What and why.** The `jml/feed.py` module

**Files for this step:** `jml/feed.py`

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `FeedError` | class | `(ValueError)` | see source |
| `load_feed` | def | `(path: str | Path) -> list[Employee]` | Raises: `FeedError(f'row {i}: unknown status {emp.status!r}')`; `FeedError(f'row {i}: invalid email {emp.email!r}')`; `FeedError(f'row {i}: duplicate email {emp.email}')` |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `load_feed` (line 16)
  - **Takes** `path` (`str | Path`)
  - **Decides on** `p.suffix.lower() == '.json'`; `emp.status not in VALID_STATUSES`; `'@' not in emp.email`; `emp.email in seen`
  - **Calls** `Path`, `loads`, `read_text`, `open`, `DictReader`, `Employee`, `FeedError`
  - **Returns** `employees`
  - **Raises** `FeedError(f'row {i}: unknown status {emp.status!r}')`; `FeedError(f'row {i}: invalid email {emp.email!r}')`; `FeedError(f'row {i}: duplicate email {emp.email}')`

<details>
<summary><code>jml/feed.py</code> (50 lines) &mdash; click to read the full file</summary>

```python
from __future__ import annotations

import csv
import json
from pathlib import Path

from jml.models import VALID_STATUSES, Employee

REQUIRED = ["employee_id", "first_name", "last_name", "email", "department", "status"]


class FeedError(ValueError):
    pass


def load_feed(path: str | Path) -> list[Employee]:
    p = Path(path)
    if p.suffix.lower() == ".json":
        rows = json.loads(p.read_text(encoding="utf-8"))
    else:
        with p.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
            if missing:
                raise FeedError(f"feed is missing columns: {', '.join(missing)}")
            rows = list(reader)

    employees: list[Employee] = []
    seen: set[str] = set()
    for i, row in enumerate(rows, start=2):
        try:
            emp = Employee(
                employee_id=str(row["employee_id"]).strip(),
                first_name=row["first_name"].strip(),
                last_name=row["last_name"].strip(),
                email=row["email"].strip().lower(),
                department=row["department"].strip(),
                status=row["status"].strip(),
            )
        except KeyError as exc:
            raise FeedError(f"row {i}: missing field {exc}") from exc
        if emp.status not in VALID_STATUSES:
            raise FeedError(f"row {i}: unknown status {emp.status!r}")
        if "@" not in emp.email:
            raise FeedError(f"row {i}: invalid email {emp.email!r}")
        if emp.email in seen:
            raise FeedError(f"row {i}: duplicate email {emp.email}")
        seen.add(emp.email)
        employees.append(emp)
    return employees
```

</details>

**Checkpoint 5.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 6. Identity-provider adapters.

**What and why.** Identity-provider adapters.

**Files for this step:** `jml/idp.py`

`jml/idp.py` explained: Identity-provider adapters. `IdentityProvider` is the narrow interface the engine needs. `OktaClient` implements it against the Okta Management API; `InMemoryIdP` is used by the tests and by `--idp memory`.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `IdpError` | class | `(RuntimeError)` | see source |
| `IdentityProvider` | class | `(ABC)` | Methods: `get_user`, `list_users`, `create_user`, `set_department`, `add_to_group`, `remove_from_group`, `clear_sessions`, `deactivate` |
| `InMemoryIdP` | class | `(IdentityProvider)` | Methods: `seed`, `get_user`, `list_users`, `create_user`, `set_department`, `add_to_group`, `remove_from_group`, `clear_sessions` |
| `OktaClient` | class | `(IdentityProvider)` | Methods: `_request`, `_ok`, `_group_id`, `ensure_groups_exist`, `_to_user`, `get_user`, `list_users`, `create_user` |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `IdentityProvider.get_user` (line 23)
  - **Takes** `login` (`str`)
- `IdentityProvider.list_users` (line 26)
- `IdentityProvider.create_user` (line 29)
  - **Takes** `login` (`str`), `first` (`str`), `last` (`str`), `department` (`str`), `employee_id` (`str`)
- `IdentityProvider.set_department` (line 32)
  - **Takes** `user` (`IdpUser`), `department` (`str`)
- `IdentityProvider.add_to_group` (line 35)
  - **Takes** `user` (`IdpUser`), `group` (`str`)
- `IdentityProvider.remove_from_group` (line 38)
  - **Takes** `user` (`IdpUser`), `group` (`str`)
- `IdentityProvider.clear_sessions` (line 41)
  - **Takes** `user` (`IdpUser`)
- `IdentityProvider.deactivate` (line 44)
  - **Takes** `user` (`IdpUser`)
- `IdentityProvider.ensure_groups_exist` (line 46)
  - **Takes** `names` (`set[str]`)
  - **Returns** `None`
- `InMemoryIdP.__init__` (line 51)
  - **Takes** `groups` (`set[str] | None`)
  - **Updates state** `self.users`, `self.known_groups`, `self.sessions_cleared`, `self._seq`
- `InMemoryIdP.seed` (line 57)
  - **Takes** `login` (`str`), `department` (`str`), `groups` (`set[str] | None`), `status` (`str`)
  - **Calls** `IdpUser`
  - **Updates state** `self._seq`
  - **Returns** `u`
- `InMemoryIdP.get_user` (line 63)
  - **Takes** `login`
  - **Returns** `self.users.get(login)`
- `InMemoryIdP.list_users` (line 66)
- `InMemoryIdP.create_user` (line 69)
  - **Takes** `login`, `first`, `last`, `department`, `employee_id`
  - **Calls** `seed`
  - **Returns** `self.seed(login, department)`

<details>
<summary><code>jml/idp.py</code> (188 lines) &mdash; click to read the full file</summary>

```python
"""Identity-provider adapters.

`IdentityProvider` is the narrow interface the engine needs. `OktaClient` implements it against the
Okta Management API; `InMemoryIdP` is used by the tests and by `--idp memory`.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Iterator

import requests

from jml.models import IdpUser


class IdpError(RuntimeError):
    pass


class IdentityProvider(ABC):
    @abstractmethod
    def get_user(self, login: str) -> IdpUser | None: ...

    @abstractmethod
    def list_users(self) -> Iterator[IdpUser]: ...

    @abstractmethod
    def create_user(self, login: str, first: str, last: str, department: str, employee_id: str) -> IdpUser: ...

    @abstractmethod
    def set_department(self, user: IdpUser, department: str) -> None: ...

    @abstractmethod
    def add_to_group(self, user: IdpUser, group: str) -> None: ...

    @abstractmethod
    def remove_from_group(self, user: IdpUser, group: str) -> None: ...

    @abstractmethod
    def clear_sessions(self, user: IdpUser) -> None: ...

    @abstractmethod
    def deactivate(self, user: IdpUser) -> None: ...

    def ensure_groups_exist(self, names: set[str]) -> None:  # pragma: no cover - optional hook
        return None


class InMemoryIdP(IdentityProvider):
    def __init__(self, groups: set[str] | None = None):
        self.users: dict[str, IdpUser] = {}
        self.known_groups = set(groups or [])
        self.sessions_cleared: list[str] = []
        self._seq = 0

    def seed(self, login: str, department: str = "", groups: set[str] | None = None, status: str = "ACTIVE") -> IdpUser:
        self._seq += 1
        u = IdpUser(id=f"00u{self._seq:04d}", login=login, status=status, department=department, groups=set(groups or []))
        self.users[login] = u
        return u

    def get_user(self, login):
        return self.users.get(login)

    def list_users(self):
        yield from list(self.users.values())

    def create_user(self, login, first, last, department, employee_id):
        return self.seed(login, department)

    def set_department(self, user, department):
        user.department = department

    def add_to_group(self, user, group):
        if self.known_groups and group not in self.known_groups:
            raise IdpError(f"unknown group {group}")
        user.groups.add(group)

    def remove_from_group(self, user, group):
        user.groups.discard(group)

    def clear_sessions(self, user):
        self.sessions_cleared.append(user.login)

    def deactivate(self, user):
        user.status = "DEPROVISIONED"


class OktaClient(IdentityProvider):
    MAX_RETRIES = 5

    def __init__(self, org_url: str, api_token: str, timeout: int = 20):
        self.base = org_url.rstrip("/")
        self.s = requests.Session()
        self.s.headers.update({
            "Authorization": f"SSWS {api_token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        })
        self.timeout = timeout
        self._group_ids: dict[str, str] = {}

    # -- http -------------------------------------------------------------
    def _request(self, method: str, path: str, **kw) -> requests.Response:
        url = path if path.startswith("http") else f"{self.base}{path}"
        for attempt in range(1, self.MAX_RETRIES + 1):
            r = self.s.request(method, url, timeout=self.timeout, **kw)
            if r.status_code == 429:
                reset = int(r.headers.get("X-Rate-Limit-Reset", time.time() + 2))
                time.sleep(max(1, reset - int(time.time())))
                continue
            if r.status_code >= 500 and attempt < self.MAX_RETRIES:
                time.sleep(2 ** attempt)
                continue
            return r
        raise IdpError(f"{method} {path}: retries exhausted")

    def _ok(self, r: requests.Response, *allowed: int) -> requests.Response:
        if r.status_code not in (allowed or (200,)):
            raise IdpError(f"{r.request.method} {r.url} -> {r.status_code}: {r.text[:300]}")
        return r

    # -- groups -----------------------------------------------------------
    def _group_id(self, name: str) -> str:
        if name not in self._group_ids:
            r = self._ok(self._request("GET", "/api/v1/groups", params={"q": name, "limit": 50}))
            for g in r.json():
                self._group_ids[g["profile"]["name"]] = g["id"]
            if name not in self._group_ids:
                raise IdpError(f"group {name!r} does not exist in Okta")
        return self._group_ids[name]

    def ensure_groups_exist(self, names):
        for n in sorted(names):
            self._group_id(n)

    # -- users ------------------------------------------------------------
    def _to_user(self, d: dict) -> IdpUser:
        gr = self._ok(self._request("GET", f"/api/v1/users/{d['id']}/groups")).json()
        return IdpUser(
            id=d["id"],
            login=d["profile"]["login"].lower(),
            status=d["status"],
            department=d["profile"].get("department") or "",
            groups={g["profile"]["name"] for g in gr},
        )

    def get_user(self, login):
        r = self._request("GET", f"/api/v1/users/{login}")
        if r.status_code == 404:
            return None
        return self._to_user(self._ok(r).json())

    def list_users(self):
        url = "/api/v1/users?limit=200"
        while url:
            r = self._ok(self._request("GET", url))
            for d in r.json():
                yield self._to_user(d)
            url = r.links.get("next", {}).get("url")

    def create_user(self, login, first, last, department, employee_id):
        body = {"profile": {
            "firstName": first, "lastName": last, "email": login, "login": login,
            "department": department, "employeeNumber": employee_id,
        }}
        r = self._ok(self._request("POST", "/api/v1/users", params={"activate": "true"}, json=body))
        return self._to_user(r.json())

    def set_department(self, user, department):
        self._ok(self._request("POST", f"/api/v1/users/{user.id}", json={"profile": {"department": department}}))
        user.department = department

    def add_to_group(self, user, group):
        self._ok(self._request("PUT", f"/api/v1/groups/{self._group_id(group)}/users/{user.id}"), 204)
        user.groups.add(group)

    def remove_from_group(self, user, group):
        self._ok(self._request("DELETE", f"/api/v1/groups/{self._group_id(group)}/users/{user.id}"), 204)
        user.groups.discard(group)

    def clear_sessions(self, user):
        self._ok(self._request("DELETE", f"/api/v1/users/{user.id}/sessions"), 204)

    def deactivate(self, user):
        self._ok(self._request("POST", f"/api/v1/users/{user.id}/lifecycle/deactivate", params={"sendEmail": "false"}), 200)
        user.status = "DEPROVISIONED"
```

</details>

**Checkpoint 6.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 7. The jml/models.py module

**What and why.** The `jml/models.py` module

**Files for this step:** `jml/models.py`

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `Employee` | class | `` | see source |
| `IdpUser` | class | `` | Methods: `is_active` |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `IdpUser.is_active` (line 27)
  - **Returns** `self.status not in {'DEPROVISIONED'}`

<details>
<summary><code>jml/models.py</code> (28 lines) &mdash; click to read the full file</summary>

```python
from __future__ import annotations

from dataclasses import dataclass, field

VALID_STATUSES = {"Active", "DepartmentChange", "Terminated"}


@dataclass(frozen=True)
class Employee:
    employee_id: str
    first_name: str
    last_name: str
    email: str
    department: str
    status: str


@dataclass
class IdpUser:
    id: str
    login: str
    status: str  # ACTIVE, DEPROVISIONED, SUSPENDED, ...
    department: str = ""
    groups: set[str] = field(default_factory=set)

    @property
    def is_active(self) -> bool:
        return self.status not in {"DEPROVISIONED"}
```

</details>

**Checkpoint 7.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Shortcut commands

The `Makefile` wraps the common commands. Available targets:

```text
dev
test
lint
dry-run
```
Run one with `make <target>`. On Windows without `make`, open the `Makefile` and run the listed commands by hand.

### Environment variables this project reads

Set these in the same terminal before running the commands that need them. Never commit real values.

| Variable | Used in |
|---|---|
| `OKTA_API_TOKEN` | `jml/cli.py` |
| `OKTA_ORG_URL` | `jml/cli.py` |

Windows PowerShell:

```powershell
$env:OKTA_API_TOKEN = "your-value-here"
$env:OKTA_ORG_URL = "your-value-here"
```
macOS / Linux:

```bash
export OKTA_API_TOKEN="your-value-here"
export OKTA_ORG_URL="your-value-here"
```
### Commands and notes from the project documentation

These sections come from the project's own README and cover the project-specific commands in the order the author uses them.

**Running it**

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

**Tests**

```bash
pytest -q
```

## Verify it works

The tests are the executable specification of the behaviour. Run them all, then one file or one test while you work:

```bash
python -m pytest -v
python -m pytest tests/ -k <word-in-test-name> -v
```
| Test file | Test | What it proves |
|---|---|---|
| `tests/test_engine.py` | `test_joiner_creates_user_with_baseline_and_department_groups` | Joiner creates user with baseline and department groups. |
| `tests/test_engine.py` | `test_mover_swaps_department_groups_and_keeps_unmanaged` | Mover swaps department groups and keeps unmanaged. |
| `tests/test_engine.py` | `test_mover_keeps_shared_group_across_departments` | Mover keeps shared group across departments. |
| `tests/test_engine.py` | `test_leaver_revokes_sessions_removes_managed_groups_and_deactivates` | Leaver revokes sessions removes managed groups and deactivates. |
| `tests/test_engine.py` | `test_leaver_is_idempotent` | Leaver is idempotent. |
| `tests/test_engine.py` | `test_leavers_are_processed_before_joiners` | Leavers are processed before joiners. |
| `tests/test_engine.py` | `test_dry_run_changes_nothing_but_records_plan` | Dry run changes nothing but records plan. |
| `tests/test_engine.py` | `test_orphan_is_reported_not_deleted` | Orphan is reported not deleted. |
| `tests/test_engine.py` | `test_unknown_department_is_a_failure_not_a_crash` | Unknown department is a failure not a crash. |
| `tests/test_engine.py` | `test_feed_validation` | Feed validation. |

To see that a test genuinely protects behaviour, break the code on purpose (for example change a threshold constant), run the tests, watch the matching test fail with a clear message, then undo the change.

## How the CI pipeline protects you

`.github/workflows/ci.yml` runs automatically on every push and pull request on GitHub, so nobody can merge code that breaks the checks. Its steps, in order:


Open the **Actions** tab of your fork to watch it run. A red cross means a step failed; click it to read the log, fix the cause locally with the same command, and push again.

<details>
<summary><code>.github/workflows/ci.yml</code> (24 lines) &mdash; click to read the full file</summary>

```yaml
name: ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python: ["3.10", "3.12"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python }}
      - run: pip install -e ".[dev]"
      - run: ruff check .
      - run: pytest -q
```

</details>

## Make it your own

Follow this checklist to turn the project into your own, not a copy of mine:

1. **Fork or copy.** Click *Fork* on GitHub (or `git clone` then delete `.git` and run `git init`) so history starts clean.
2. **Rename identifiers.** Search for the project's resource and package names and replace them with yours: `git grep -n "<old-name>"`.
3. **Swap the inputs.** Replace sample data and config values with your own sources, keeping the data shapes the tests expect.
4. **Change one behaviour at a time.** Write or edit a test first, watch it fail, change the code until it passes.
5. **Keep the tests green.** They are your safety net when you change thresholds, schemas or rules.
6. **Update the diagram** in `docs/architecture.svg` and the notes in `docs/architecture.md` whenever the design changes, so the documentation stays true.
7. **Never commit secrets or account IDs.** Use environment variables or a secret manager; `.gitignore` already excludes common secret files.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `python` is not recognized | Python not on PATH | Reinstall and tick *Add python.exe to PATH*; or use `py` on Windows |
| `ModuleNotFoundError` when running tests | Virtual environment not active or dependencies not installed | Activate `.venv`, then re-run the install command |
| PowerShell: *running scripts is disabled* | Execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pytest` collects 0 tests | Wrong directory | Run it from the repository root, where `conftest.py` lives |

## Clean up

Leave the Python environment with `deactivate` and delete the `.venv` folder when you no longer need it.

## Further reading

- [Okta developer docs](https://developer.okta.com/docs/)
- [pytest documentation](https://docs.pytest.org/)
- [GitHub Actions documentation](https://docs.github.com/actions)

- Architecture write-up for this repo: [architecture.md](architecture.md)

