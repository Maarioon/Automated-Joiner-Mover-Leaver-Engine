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
