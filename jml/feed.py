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
