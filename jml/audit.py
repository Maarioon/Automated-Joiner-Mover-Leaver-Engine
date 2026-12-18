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
