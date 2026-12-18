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
