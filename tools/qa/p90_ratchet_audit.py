#!/usr/bin/env python3
"""Audit a p77 no-placeholder baseline ratchet (task p90).

Compares a *before* scan JSON (e.g. the committed baseline on main, or a
pre-cleanup candidate scan) with an *after* scan JSON (fresh scan of the
cleaned candidate tree) and emits a deterministic evidence record:

  * per-rule and total finding counts before/after/delta;
  * gate identity diff using the p77 key ``(rule, path, line_hash)``:
    ``new`` findings present only after, ``stale`` findings present only
    before;
  * classification of every ``new`` finding (file added/moved in the
    candidate, or same file with a changed line hash) so reviewers can see
    that a ratchet does not hide newly introduced placeholders;
  * config_sha256 match check between the two scans.

Exit codes: 0 = audit ok (no unexplained new finding category, totals not
increased), 1 = audit failed, 2 = usage/IO error.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

KEY_FIELDS = ("rule", "path", "line_hash")


def _key(finding: Dict[str, Any]) -> Tuple[str, str, str]:
    return tuple(str(finding.get(k, "")) for k in KEY_FIELDS)  # type: ignore[return-value]


def _load(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        raise ValueError(f"{path}: not a placeholder-scan report (no findings array)")
    return data


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_audit(before_path: Path, after_path: Path) -> Dict[str, Any]:
    before = _load(before_path)
    after = _load(after_path)

    before_findings: List[Dict[str, Any]] = list(before["findings"])
    after_findings: List[Dict[str, Any]] = list(after["findings"])

    before_counter = collections.Counter(_key(f) for f in before_findings)
    after_counter = collections.Counter(_key(f) for f in after_findings)
    new_keys = sorted((after_counter - before_counter).elements())
    stale_keys = sorted((before_counter - after_counter).elements())

    after_by_key = {_key(f): f for f in after_findings}
    before_paths = {f.get("path", "") for f in before_findings}
    before_rules = {f.get("rule", "") for f in before_findings}
    before_rule_path = collections.Counter(
        (str(f.get("rule", "")), str(f.get("path", ""))) for f in before_findings
    )

    new_records: List[Dict[str, Any]] = []
    unexplained: List[Dict[str, Any]] = []
    for key in new_keys:
        finding = after_by_key[key]
        rule, path, line_hash = key
        path_known = path in before_paths
        rule_known = rule in before_rules
        if before_rule_path[(rule, path)] > 0:
            change_kind = "same_path_rule_changed_line"
        elif rule_known:
            change_kind = "rule_exists_other_path"
        else:
            change_kind = "new_rule"
        record = {
            "rule": rule,
            "path": path,
            "line": finding.get("line"),
            "line_hash": line_hash,
            "match": finding.get("match"),
            "category": finding.get("category"),
            "severity": finding.get("severity"),
            "text": finding.get("text"),
            "path_in_before": path_known,
            "rule_in_before": rule_known,
            "change_kind": change_kind,
        }
        new_records.append(record)
        if not rule_known:
            unexplained.append(record)

    def by_rule(findings: List[Dict[str, Any]]) -> Dict[str, int]:
        counts = collections.Counter(str(f.get("rule", "")) for f in findings)
        return {rule: counts.get(rule, 0) for rule in sorted(set(counts) | set())}

    before_rules_count = by_rule(before_findings)
    after_rules_count = by_rule(after_findings)
    all_rules = sorted(set(before_rules_count) | set(after_rules_count))
    per_rule = {
        rule: {
            "before": before_rules_count.get(rule, 0),
            "after": after_rules_count.get(rule, 0),
            "delta": after_rules_count.get(rule, 0) - before_rules_count.get(rule, 0),
        }
        for rule in all_rules
    }

    before_cfg = str(before.get("config_sha256", ""))
    after_cfg = str(after.get("config_sha256", ""))
    totals_ok = len(after_findings) <= len(before_findings)
    audit_ok = bool(totals_ok and not unexplained and before_cfg == after_cfg)

    return {
        "schema": "dgps4.p90-ratchet-audit.v1",
        "tool": "tools/qa/p90_ratchet_audit.py",
        "before": {
            "path": before_path.as_posix(),
            "sha256": _sha256(before_path),
            "findings": len(before_findings),
            "files_scanned": before.get("summary", {}).get("files_scanned"),
            "config_sha256": before_cfg,
        },
        "after": {
            "path": after_path.as_posix(),
            "sha256": _sha256(after_path),
            "findings": len(after_findings),
            "files_scanned": after.get("summary", {}).get("files_scanned"),
            "config_sha256": after_cfg,
        },
        "config_match": before_cfg == after_cfg,
        "total_delta": len(after_findings) - len(before_findings),
        "per_rule": per_rule,
        "new_count": len(new_keys),
        "stale_count": len(stale_keys),
        "new_by_rule": dict(sorted(collections.Counter(r["rule"] for r in new_records).items())),
        "new_by_change_kind": dict(
            sorted(collections.Counter(r["change_kind"] for r in new_records).items())
        ),
        "new_by_path": dict(sorted(collections.Counter(r["path"] for r in new_records).items())),
        "new_findings": new_records,
        "unexplained_new_rules": unexplained,
        "audit_ok": audit_ok,
    }


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, help="before scan JSON")
    parser.add_argument("--after", required=True, help="after scan JSON")
    parser.add_argument("--json-out", default=None, help="write audit JSON here")
    args = parser.parse_args(argv)

    before_path = Path(args.before)
    after_path = Path(args.after)
    if not before_path.is_file():
        print(f"error: before scan not found: {before_path}", file=sys.stderr)
        return 2
    if not after_path.is_file():
        print(f"error: after scan not found: {after_path}", file=sys.stderr)
        return 2
    try:
        audit = build_audit(before_path, after_path)
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(audit, handle, indent=2, sort_keys=True)
            handle.write("\n")

    print(f"p90 ratchet audit: {'PASS' if audit['audit_ok'] else 'FAIL'}")
    print(
        f"  findings: {audit['before']['findings']} -> {audit['after']['findings']} "
        f"(delta {audit['total_delta']:+d})"
    )
    print(
        f"  gate diff: new={audit['new_count']} stale={audit['stale_count']} "
        f"config_match={audit['config_match']} unexplained_new_rules={len(audit['unexplained_new_rules'])}"
    )
    if audit["new_by_change_kind"]:
        print("  new findings by change kind:")
        for kind, count in audit["new_by_change_kind"].items():
            print(f"    {kind}: {count}")
    for rule, row in audit["per_rule"].items():
        if row["delta"] != 0:
            print(f"  {rule}: {row['before']} -> {row['after']} ({row['delta']:+d})")
    return 0 if audit["audit_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
