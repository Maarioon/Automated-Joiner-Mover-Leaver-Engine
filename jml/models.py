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
