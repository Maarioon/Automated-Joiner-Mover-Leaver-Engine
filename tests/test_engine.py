import pytest

from jml.audit import AuditLog
from jml.engine import Engine, GroupConfig
from jml.feed import FeedError, load_feed
from jml.idp import InMemoryIdP
from jml.models import Employee

CFG = GroupConfig(
    baseline=("all-employees",),
    departments={"Engineering": ("eng-all", "github-users"), "Sales": ("sales-all",), "Security": ("sec-all", "eng-all")},
)


def emp(email, dept="Engineering", status="Active"):
    return Employee("1", "Test", "User", email, dept, status)


def run(idp, feed, dry=False):
    audit = AuditLog(None, dry_run=dry)
    eng = Engine(idp, CFG, audit, dry_run=dry)
    eng.run(feed)
    return eng, audit


def test_joiner_creates_user_with_baseline_and_department_groups():
    idp = InMemoryIdP()
    run(idp, [emp("a@example.com")])
    u = idp.users["a@example.com"]
    assert u.groups == {"all-employees", "eng-all", "github-users"}
    assert u.department == "Engineering"


def test_mover_swaps_department_groups_and_keeps_unmanaged():
    idp = InMemoryIdP()
    idp.seed("a@example.com", "Engineering", {"all-employees", "eng-all", "github-users", "manual-vpn-access"})
    run(idp, [emp("a@example.com", "Sales", "DepartmentChange")])
    u = idp.users["a@example.com"]
    assert u.groups == {"all-employees", "sales-all", "manual-vpn-access"}
    assert u.department == "Sales"


def test_mover_keeps_shared_group_across_departments():
    idp = InMemoryIdP()
    idp.seed("a@example.com", "Engineering", {"all-employees", "eng-all", "github-users"})
    run(idp, [emp("a@example.com", "Security", "DepartmentChange")])
    assert idp.users["a@example.com"].groups == {"all-employees", "eng-all", "sec-all"}


def test_leaver_revokes_sessions_removes_managed_groups_and_deactivates():
    idp = InMemoryIdP()
    idp.seed("a@example.com", "Engineering", {"all-employees", "eng-all", "extra"})
    run(idp, [emp("a@example.com", status="Terminated")])
    u = idp.users["a@example.com"]
    assert u.status == "DEPROVISIONED"
    assert u.groups == {"extra"}  # unmanaged group is reported, not silently removed
    assert idp.sessions_cleared == ["a@example.com"]


def test_leaver_is_idempotent():
    idp = InMemoryIdP()
    idp.seed("a@example.com", "Engineering", {"eng-all"}, status="DEPROVISIONED")
    _, audit = run(idp, [emp("a@example.com", status="Terminated")])
    assert audit.records == []
    assert idp.sessions_cleared == []


def test_leavers_are_processed_before_joiners():
    idp = InMemoryIdP()
    idp.seed("gone@example.com", "Sales", {"sales-all"})
    _, audit = run(idp, [emp("new@example.com"), emp("gone@example.com", "Sales", "Terminated")])
    steps = [(r["event"], r["login"]) for r in audit.records]
    assert steps.index(("leaver", "gone@example.com")) < steps.index(("joiner", "new@example.com"))


def test_dry_run_changes_nothing_but_records_plan():
    idp = InMemoryIdP()
    idp.seed("a@example.com", "Engineering", {"all-employees", "eng-all"})
    _, audit = run(idp, [emp("a@example.com", status="Terminated"), emp("new@example.com")], dry=True)
    assert idp.users["a@example.com"].status == "ACTIVE"
    assert "new@example.com" not in idp.users
    assert audit.records and all(r["outcome"] in {"planned", "warning"} and r["dry_run"] for r in audit.records)


def test_orphan_is_reported_not_deleted():
    idp = InMemoryIdP()
    idp.seed("stray@example.com", "Sales", {"all-employees"})
    _, audit = run(idp, [emp("a@example.com")])
    assert any(r["event"] == "orphan" and r["login"] == "stray@example.com" for r in audit.records)
    assert idp.users["stray@example.com"].status == "ACTIVE"


def test_unknown_department_is_a_failure_not_a_crash():
    idp = InMemoryIdP()
    eng, audit = run(idp, [emp("a@example.com", "Legal"), emp("b@example.com")])
    assert eng.failures == 1
    assert "b@example.com" in idp.users


def test_feed_validation(tmp_path):
    p = tmp_path / "feed.csv"
    p.write_text("employee_id,first_name,last_name,email,department,status\n1,A,B,a@x.com,Sales,Fired\n")
    with pytest.raises(FeedError):
        load_feed(p)
    p.write_text("employee_id,first_name,last_name,email,department,status\n1,A,B,a@x.com,Sales,Active\n2,C,D,A@x.com,Sales,Active\n")
    with pytest.raises(FeedError):
        load_feed(p)
