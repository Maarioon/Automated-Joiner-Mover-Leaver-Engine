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
