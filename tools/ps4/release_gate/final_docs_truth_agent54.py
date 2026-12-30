#!/usr/bin/env python3
"""Final wave-5 documentation truth auditor (p85 helper agent-54).

Deterministic, stdlib-only audit of the canonical status/release documents of
a candidate tree against the pinned post-v2 release facts (snapshot
2026-12-30T15:55Z, after the owner p85 final verdict at f32138b4):

  * README.md
  * docs/project_status.md
  * docs/RELEASE_NOTES.md
  * docs/ps4/real_port_plan.md
  * docs/ps4/release_signoff.md
  * docs/ps4/final_release_gate_status.md (post-v2 reconciliation addendum)

It checks two independent classes of problems:

  1. STALE CLAIMS - statements that were true at the 13:52Z pre-v2 snapshot
     but are contradicted by published releases, completed tasks, or the
     final BLOCKED release-gate verdict:

       - "no v2 bundle/PKG release exists" / "NOT PUBLISHED" / "no v2 release"
       - final tasks (p29/p30/p31/p32/p33/p34/p36/p85) still "claimed", "not
         done", "no pushed owner branch", or "not delivered"
       - pre-v2 counts ("74 done", "11 claimed", "17 claimed")
       - pre-v2 snapshot headers presented as current (13:52Z, b4cdd43c)
       - p28 described as "no pushed branch" (it has WIP 20ad5406) or p28
         descr as "claimed, progress 10" pre-push.

  2. REQUIRED TRUTH INVARIANTS - the reconciled document set must positively
     assert the pinned facts (v2 tags, exact hashes, BLOCKED verdict, 0 PASS /
     12 PENDING, v2.1 repack), keep the 12-gate signoff table all PENDING, and
     agree with analysis/release_gate/final_verdict.json when that verdict is
     present (or required via --require-verdict).

Usage:

  python tools/ps4/release_gate/final_docs_truth_agent54.py \
      --tree reconciled=C:\\path\\to\\reconciled-tree \
      --tree baseline=C:\\path\\to\\owner-f32138b4 \
      --expect-unclean baseline \
      --json-out analysis/release_gate/final_docs_audit_agent54.json

Built-in fixture self-test (no arguments, no external files):

  python tools/ps4/release_gate/final_docs_truth_agent54.py --self-test

Exit codes:
  0  every tree not listed in --expect-unclean is clean
  1  at least one unexpected tree has stale findings or a failed invariant
  2  usage / internal error (missing tree, malformed JSON, etc.)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

SCHEMA = "dgps4.p85.final-docs-truth-audit.v1"
SNAPSHOT_UTC = "2026-12-30T15:55Z"
TASK = "p85"
HELPER = "agent-54"

CORE_DOCS = (
    "README.md",
    "docs/project_status.md",
    "docs/RELEASE_NOTES.md",
    "docs/ps4/real_port_plan.md",
    "docs/ps4/release_signoff.md",
)
ADDENDUM_DOC = "docs/ps4/final_release_gate_status.md"
AUDITED_DOCS = CORE_DOCS + (ADDENDUM_DOC,)
DEFAULT_VERDICT = "analysis/release_gate/final_verdict.json"

# Pinned facts (snapshot 2026-12-30T15:55Z). Every value below is derived from
# committed evidence on origin/agent-2/p85 @ f32138b4 and origin/done refs:
#   - origin/agent-2/p85 = f32138b4 (final verdict commit; clean gate tree
#     df88f5dd; p85 board done a0d5775a at 2026-12-30T15:45:15Z)
#   - origin/main = 4d32e970 (fleet docs only; no wave-5 port merge)
#   - analysis/release_gate/final_verdict.json (schema
#     dgps4.p85.release-gate-verdict.v1, generated 2026-12-30T15:41:38Z,
#     25,856 B, sha256 8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304)
#   - analysis/release_gate/final/live_release_verification_agent51.json
#     (109/109 live assets verified, 88/88 checks, exit 3
#     ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING)
#   - analysis/release_gate/final/bundle_release_verification_agent56.json
#     (102/102 bundle assets, 24/24 checks PASS)
#   - reports/tasks/p85.md (owner final report)
FACTS = {
    "snapshot_utc": SNAPSHOT_UTC,
    "owner_branch": {"ref": "origin/agent-2/p85", "head": "f32138b4"},
    "gate_tree": "df88f5dd",
    "origin_main": {
        "head": "4d32e970",
        "wave5_port_merged": False,
    },
    "board": {
        "p_tasks_total": 85,
        "p_tasks_done": 82,
        "p_tasks_in_progress": 3,
        "in_progress": {
            "p16": {"owner": "agent-60", "progress": 86, "branch": "agent-60/p16", "head": "b6fd9a2f", "report": False},
            "p20": {"owner": "agent-44", "progress": 25, "branch": "agent-44/p20", "head": "486a7c44", "report": False},
            "p28": {"owner": "agent-13", "progress": 25, "branch": "agent-13/p28", "head": "20ad5406", "report": False},
        },
        "done_since_1352z": ["p29", "p30", "p31", "p32", "p33", "p34", "p36"],
        "done_branch_heads": {
            "p29": {"branch": "agent-18/p29", "head": "719e5cba"},
            "p30": {"branch": "agent-4/p30", "head": "75e58829"},
            "p31": {"branch": "agent-7/p31", "head": "58e74e59"},
            "p32": {"branch": "agent-51/p32", "head": "e9b7f2d0"},
            "p33": {"branch": "agent-30/p33", "head": "b1cedfce"},
            "p34": {"branch": "agent-5/p34", "head": "238474f6"},
            "p36": {"branch": "agent-54/p36", "head": "3a01b23e"},
            "p82": {"branch": "agent-32/p82", "head": "26ee9962"},
            "p85": {"branch": "agent-2/p85", "head": "f32138b4"},
        },
    },
    "releases": {
        "ps4-fake-pkg-v2.0": {
            "published_utc": "2026-12-30T14:24:03Z",
            "prerelease": True,
            "assets": 7,
            "total_bytes": 2574936406,
            "joined_pkg": {
                "name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
                "bytes": 2574843904,
                "sha256": "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866",
                "magic": "7f434e54",
            },
            "embedded_elf": {
                "origin_task": "p21",
                "bytes": 4212768,
                "sha256": "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c",
                "eboot_sha256": "b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f",
                "has_p29_markers": False,
                "has_p28_runtime": False,
            },
            "pkg_validate": {"ok": 28, "fail": 0},
            "pkg_extract": {"matched": 106, "checked": 106},
        },
        "bundle-uniform720-v2": {
            "published_utc": "2026-12-30T14:44:14Z",
            "prerelease": True,
            "assets": 102,
            "total_bytes": 2564463802,
            "payload": {
                "entries": 2681,
                "packed_entries": 2596,
                "loose_entries": 85,
                "packs": 10,
                "total_bytes": 2563189791,
                "pack_bytes": 2444803422,
                "loose_bytes": 118386369,
                "budget_bytes": 2684354560,
                "headroom_bytes": 121164769,
            },
            "metadata_sha256": {
                "manifest.json": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
                "bundle_lock.json": "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43",
                "sha256_index.json": "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6",
                "SHA256SUMS": "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8",
                "analysis/bundle_v2/reference.json": "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c",
            },
        },
        "historical_tags": ["originals", "bundle-uniform720-v1", "ps4-fake-pkg-v1.0", "agent-state"],
    },
    "live_verification": {
        "assets_verified": 109,
        "assets_total": 109,
        "bytes_verified": 5139400208,
        "checks_passed": 88,
        "checks_total": 88,
        "verifier_exit_code": 3,
        "status": "ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING",
        "pkg_contains_final_runtime": False,
        "repack_required": "v2.1",
    },
    "final_verdict": {
        "schema": "dgps4.p85.release-gate-verdict.v1",
        "generated_utc": "2026-12-30T15:41:38Z",
        "file_bytes": 25856,
        "file_sha256": "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304",
        "status": "BLOCKED",
        "exit_code": 2,
        "release_ready": False,
        "host_checks_passed": False,
        "components_total": 14,
        "components": {"PASS": 8, "BLOCKED": 5, "FAIL": 1},
        "component_ids": {
            "PASS": [
                "evidence_integrity",
                "host_build_tests",
                "device_evaluator_machinery",
                "signoff_truth",
                "release_pipeline",
                "p29_device_markers",
                "p31_hardware_attempt",
                "p34_performance",
            ],
            "BLOCKED": [
                "release_artifacts",
                "parity_original",
                "p28_runtime",
                "p30_release",
                "docs_claims",
            ],
            "FAIL": ["no_placeholder"],
        },
        "blockers": 15,
        "console_gates": {"PASS": 0, "PENDING": 12, "FAIL": 0},
        "host_build_tests": {"passed": 144, "total": 144},
        "no_placeholder": {"findings": 85, "blockers": 44, "warnings": 41, "rules": "10/10", "files": 213},
        "parity_original": {"original_goldens": 0, "synthetic_vectors": 6},
        "p28": {"branch": "agent-13/p28", "head": "20ad5406", "report": False, "state": "WIP"},
    },
}

STALE_RULES = (
    {
        "id": "S01-no-v2-release",
        "severity": "high",
        "description": "Claims no wave-5 v2 release exists (contradicted by published ps4-fake-pkg-v2.0 / bundle-uniform720-v2).",
        "regex": re.compile(
            r"(?i)("
            r"\bno v2 (bundle|release|pkg)"
            r"|\bno wave-5 (final )?release exists"
            r"|\bno wave-5 release exists"
            r"|\bthere is no `?bundle-uniform720-v2"
            r"|\bno `?bundle-uniform720-v2"
            r"|\bno `?ps4-fake-pkg-v2\.0"
            r"|\bno such tag, asset, size, hash"
            r"|\bno v2 bundle/pk"
            r")"
        ),
    },
    {
        "id": "S02-not-published",
        "severity": "high",
        "description": "Marks the v2 bundle/PKG or wave-5 final release as NOT PUBLISHED (both v2 tags were published at 14:24Z/14:44Z).",
        "regex": re.compile(
            r"(?i)("
            r"\*\*NOT PUBLISHED\*\*"
            r"|\bWave-5 final release:\s*NOT PUBLISHED\b"
            r"|\bno v2 release was built or published\b"
            r"|\b(v2|wave-5)\b[^\n|]{0,40}\bnot published\b"
            r"|\bnot published\b[^\n|]{0,40}\b(v2|wave-5)\b"
            r")"
        ),
    },
    {
        "id": "S03-final-task-claimed",
        "severity": "high",
        "description": "Describes a completed final task (p29/p30/p31/p32/p33/p34/p36/p85) as claimed, not done, not delivered, or without a pushed owner branch.",
        "regex": re.compile(
            r"(?i)\b(p29|p30|p31|p32|p33|p34|p36|p85)\b.{0,100}"
            r"\b(claimed|still claimed|board not done|not done\b|no pushed owner branch|no pushed branch|not delivered|no owner branch)\b"
        ),
    },
    {
        "id": "S04-stale-counts",
        "severity": "medium",
        "description": "Uses pre-v2 board counts (74 done wave-5 branches / 11 claimed p tasks / 17 claimed) instead of 82 done + 3 in progress.",
        "regex": re.compile(
            r"(?i)("
            r"\b74 (done|board-done|wave-5|p-task)"
            r"|\b74\b.{0,40}\bp(-task )?branches"
            r"|\b11 (tasks|p tasks|wave-5 p tasks)\b.{0,30}\b(are )?(still )?claimed"
            r"|\b11 still claimed\b"
            r"|\b17 claimed\b"
            r")"
        ),
    },
    {
        "id": "S05-stale-snapshot-1352z",
        "severity": "medium",
        "description": "Presents the 2026-12-30T13:52Z / b4cdd43c pre-v2 snapshot as the current status header.",
        "regex": re.compile(
            r"(?i)("
            r"\bsnapshot\b[^\n]{0,30}2026-12-30T13:52Z"
            r"|\bAt 2026-12-30T13:52Z\b"
            r"|\breconciled 2026-12-30T13:52Z\b"
            r"|\b2026-12-30T13:52Z\b[^\n]{0,40}\borigin/main\b"
            r"|\borigin/main\b[^\n]{0,40}2026-12-30T13:52Z\b"
            r"|\bsnapshot\b[^\n]{0,30}\bb4cdd43c\b"
            r"|\bb4cdd43c\b[^\n]{0,40}13:52Z\b"
            r")"
        ),
    },
    {
        "id": "S06-no-pushed-branch",
        "severity": "medium",
        "description": "Claims a task has no pushed owner branch (all wave-5 tasks now have pushed branches, including p16/p20/p28).",
        "regex": re.compile(r"(?i)(no pushed owner branch|no owner branch pushed|no pushed branch)"),
    },
    {
        "id": "S07-p28-pre-push",
        "severity": "medium",
        "description": "Describes p28 as having no pushed branch or pre-push progress 10 (p28 WIP is pushed at 20ad5406, progress 25, no report).",
        "regex": re.compile(r"(?i)\bp28\b[^\n]{0,110}(no pushed|claimed, progress 10|progress 10;|, progress 10\b)"),
    },
    {
        "id": "S08-stale-main-claim",
        "severity": "medium",
        "description": "Says origin/main has 139 reports or zero wave-5 reports as a current snapshot while contradicting the final docs baseline.",
        "regex": re.compile(r"(?i)(\b139 task reports\b.{0,60}\bzero\b.{0,40}reports/tasks/p|\b139 task reports\b)"),
    },
)

# Required positive facts per core document (all must appear in the reconciled doc set).
REQUIRED_SUBSTRINGS = {
    "README.md": (
        SNAPSHOT_UTC,
        "BLOCKED",
        "bundle-uniform720-v2",
        "ps4-fake-pkg-v2.0",
        "0 PASS / 12 PENDING",
        "v2.1",
        "final_release_gate_status.md",
    ),
    "docs/project_status.md": (
        SNAPSHOT_UTC,
        "BLOCKED",
        "bundle-uniform720-v2",
        "ps4-fake-pkg-v2.0",
        "0 PASS / 12 PENDING",
        "v2.1",
        "final_release_gate_status.md",
        "82",
    ),
    "docs/RELEASE_NOTES.md": (
        SNAPSHOT_UTC,
        "BLOCKED",
        "bundle-uniform720-v2",
        "ps4-fake-pkg-v2.0",
        "0 PASS / 12 PENDING",
        "v2.1",
        "final_release_gate_status.md",
        FACTS["releases"]["ps4-fake-pkg-v2.0"]["joined_pkg"]["sha256"],
    ),
    "docs/ps4/real_port_plan.md": (
        SNAPSHOT_UTC,
        "BLOCKED",
        "bundle-uniform720-v2",
        "ps4-fake-pkg-v2.0",
        "0 PASS / 12 PENDING",
        "v2.1",
        "final_release_gate_status.md",
    ),
    "docs/ps4/release_signoff.md": (
        "BLOCKED",
        "0 PASS / 12 PENDING",
        "v2.1",
        "final_release_gate_status.md",
        "796913c1",
    ),
}

ADDENDUM_REQUIRED = (
    SNAPSHOT_UTC,
    "BLOCKED",
    "exit 2",
    "8 PASS / 5 BLOCKED / 1 FAIL",
    "15 blockers",
    "0 PASS / 12 PENDING",
    "v2.1",
    "144/144",
    "109/109",
    "bundle-uniform720-v2",
    "ps4-fake-pkg-v2.0",
    "82",
    "p16",
    "p20",
    "p28",
    "20ad5406",
    FACTS["releases"]["ps4-fake-pkg-v2.0"]["joined_pkg"]["sha256"],
    FACTS["releases"]["ps4-fake-pkg-v2.0"]["embedded_elf"]["sha256"],
    FACTS["releases"]["bundle-uniform720-v2"]["metadata_sha256"]["manifest.json"],
    FACTS["final_verdict"]["file_sha256"],
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_facts_override(_unused=None):
    return FACTS


def audit_stale_claims(tree):
    """Scan audited docs for stale pre-v2 claims. Returns (findings, documents)."""
    findings = []
    documents = {}
    for rel in AUDITED_DOCS:
        path = os.path.join(tree, rel)
        if not os.path.isfile(path):
            documents[rel] = {"exists": False}
            continue
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        documents[rel] = {
            "exists": True,
            "bytes": os.path.getsize(path),
            "lines": len(text.splitlines()),
            "sha256": sha256_file(path),
        }
        for lineno, line in enumerate(text.splitlines(), 1):
            for rule in STALE_RULES:
                m = rule["regex"].search(line)
                if m:
                    excerpt = line.strip()
                    if len(excerpt) > 220:
                        excerpt = excerpt[:217] + "..."
                    findings.append(
                        {
                            "file": rel,
                            "line": lineno,
                            "rule": rule["id"],
                            "severity": rule["severity"],
                            "match": m.group(0),
                            "excerpt": excerpt,
                        }
                    )
    # Stable order: file order, line, rule id.
    order = {name: idx for idx, name in enumerate(AUDITED_DOCS)}
    findings.sort(key=lambda f: (order.get(f["file"], 999), f["line"], f["rule"]))
    return findings, documents


def parse_signoff_table(text):
    """Extract numbered gate rows from docs/ps4/release_signoff.md."""
    rows = []
    for line in text.splitlines():
        m = re.match(r"^\|\s*(\d+)\s*\|([^|]*)\|([^|]*)\|", line)
        if m:
            rows.append(
                {
                    "number": int(m.group(1)),
                    "gate": m.group(2).strip(),
                    "status": m.group(3).strip(),
                }
            )
    return rows


def check_invariants(tree, verdict_path, require_verdict):
    """Check required truth invariants. Returns (invariants, verdict_info)."""
    invariants = []
    verdict_info = {"checked": False, "path": DEFAULT_VERDICT}

    # I1: all audited docs present.
    missing = [rel for rel in AUDITED_DOCS if not os.path.isfile(os.path.join(tree, rel))]
    invariants.append(
        {
            "id": "I1-docs-present",
            "passed": not missing,
            "detail": "all audited docs present" if not missing else "missing: " + ", ".join(missing),
        }
    )

    # Per-doc required substrings.
    req_results = []
    for rel, required in REQUIRED_SUBSTRINGS.items():
        path = os.path.join(tree, rel)
        if not os.path.isfile(path):
            req_results.append({"file": rel, "ok": False, "missing": list(required)})
            continue
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        miss = [s for s in required if s not in text]
        req_results.append({"file": rel, "ok": not miss, "missing": miss})
    invariants.append(
        {
            "id": "I2-core-doc-required-facts",
            "passed": all(r["ok"] for r in req_results),
            "detail": req_results,
        }
    )

    # Addendum required substrings.
    add_path = os.path.join(tree, ADDENDUM_DOC)
    if os.path.isfile(add_path):
        with open(add_path, "r", encoding="utf-8", errors="replace") as fh:
            add_text = fh.read()
        miss = [s for s in ADDENDUM_REQUIRED if s not in add_text]
        invariants.append(
            {
                "id": "I3-addendum-required-facts",
                "passed": not miss,
                "detail": {"file": ADDENDUM_DOC, "missing": miss},
            }
        )
    else:
        invariants.append(
            {
                "id": "I3-addendum-required-facts",
                "passed": False,
                "detail": {"file": ADDENDUM_DOC, "missing": list(ADDENDUM_REQUIRED)},
            }
        )

    # I4: release_signoff.md 12 numbered rows all PENDING, no PASS/FAIL row.
    signoff_path = os.path.join(tree, "docs/ps4/release_signoff.md")
    if os.path.isfile(signoff_path):
        with open(signoff_path, "r", encoding="utf-8", errors="replace") as fh:
            signoff_text = fh.read()
        rows = parse_signoff_table(signoff_text)
        numbers = [r["number"] for r in rows]
        statuses = [r["status"] for r in rows]
        bad_rows = [r for r in rows if r["status"] != "PENDING"]
        ok = numbers == list(range(1, 13)) and not bad_rows
        invariants.append(
            {
                "id": "I4-signoff-12-gates-pending",
                "passed": ok,
                "detail": {
                    "row_count": len(rows),
                    "numbers": numbers,
                    "statuses": sorted(set(statuses)),
                    "non_pending_rows": bad_rows,
                    "mentions_zero_pass": "0 PASS / 12 PENDING" in signoff_text,
                },
            }
        )
        # I4b: no non-pending hardware gate status allowed anywhere in the table.
        invariants[-1]["passed"] = bool(
            ok
            and "0 PASS / 12 PENDING" in signoff_text
        )
    else:
        invariants.append(
            {"id": "I4-signoff-12-gates-pending", "passed": False, "detail": "release_signoff.md missing"}
        )

    # I5: cross-check final verdict JSON if present or required.
    vpath = verdict_path if verdict_path else os.path.join(tree, DEFAULT_VERDICT)
    if not os.path.isabs(vpath):
        vpath = os.path.join(tree, vpath)
    if os.path.isfile(vpath):
        try:
            with open(vpath, "r", encoding="utf-8") as fh:
                verdict = json.load(fh)
        except Exception as exc:  # pragma: no cover - defensive
            invariants.append(
                {
                    "id": "I5-final-verdict-consistency",
                    "passed": False,
                    "detail": "invalid verdict JSON: %s" % exc,
                }
            )
        else:
            v = verdict.get("verdict", {})
            comps = verdict.get("components", [])
            counts = {"PASS": 0, "BLOCKED": 0, "FAIL": 0}
            for c in comps:
                st = c.get("status")
                counts[st] = counts.get(st, 0) + 1
            cg = verdict.get("console_gates", {})
            blockers = v.get("blockers", [])
            status_ok = v.get("status") == FACTS["final_verdict"]["status"]
            exit_ok = v.get("exit_code") == FACTS["final_verdict"]["exit_code"]
            rel_ok = v.get("release_ready") is False
            comp_ok = counts == FACTS["final_verdict"]["components"]
            blockers_ok = len(blockers) == FACTS["final_verdict"]["blockers"]
            gates_ok = (
                cg.get("gates_pass") == 0
                and cg.get("gates_pending") == 12
                and cg.get("gates_fail") == 0
                and all(r.get("status") == "PENDING" for r in cg.get("rows", []))
                and len(cg.get("rows", [])) == 12
            )
            ok = all([status_ok, exit_ok, rel_ok, comp_ok, blockers_ok, gates_ok])
            verdict_info = {
                "checked": True,
                "path": DEFAULT_VERDICT,
                "status": v.get("status"),
                "exit_code": v.get("exit_code"),
                "release_ready": v.get("release_ready"),
                "component_counts": counts,
                "components": counts,
                "component_ids": {
                    st: sorted(c.get("id") for c in comps if c.get("status") == st)
                    for st in sorted(counts)
                },
                "blockers": len(blockers),
                "console_gates": {
                    "pass": cg.get("gates_pass"),
                    "pending": cg.get("gates_pending"),
                    "fail": cg.get("gates_fail"),
                    "rows": len(cg.get("rows", [])),
                },
                "verdict_file_sha256": sha256_file(vpath),
                "matches_pinned_facts": ok,
            }
            invariants.append(
                {
                    "id": "I5-final-verdict-consistency",
                    "passed": ok,
                    "detail": "verdict BLOCKED/exit 2, 8 PASS / 5 BLOCKED / 1 FAIL, 15 blockers, 12/12 PENDING"
                    if ok
                    else "final_verdict.json does not match pinned facts",
                }
            )
    elif require_verdict:
        invariants.append(
            {
                "id": "I5-final-verdict-consistency",
                "passed": False,
                "detail": "final_verdict.json missing (required by --require-verdict)",
            }
        )
    else:
        invariants.append(
            {
                "id": "I5-final-verdict-consistency",
                "passed": True,
                "skipped": True,
                "detail": "final_verdict.json not present in tree; cross-check skipped",
            }
        )

    return invariants, verdict_info


def audit_tree(tree, label="tree", verdict_path=None, require_verdict=False, expect_unclean=False):
    if not os.path.isdir(tree):
        raise FileNotFoundError("tree not found: %s" % tree)
    findings, documents = audit_stale_claims(tree)
    invariants, verdict_info = check_invariants(tree, verdict_path, require_verdict)
    invariants_ok = all(i["passed"] for i in invariants)
    clean = (not findings) and invariants_ok
    return {
        "label": label,
        "expected_unclean": bool(expect_unclean),
        "clean": clean,
        "stale_findings_count": len(findings),
        "stale_findings_by_severity": {
            sev: sum(1 for f in findings if f["severity"] == sev)
            for sev in ("high", "medium", "low")
            if any(f["severity"] == sev for f in findings)
        },
        "stale_findings": findings,
        "invariants": invariants,
        "invariants_passed": invariants_ok,
        "documents": documents,
        "final_verdict_crosscheck": verdict_info,
    }


def build_report(tree_specs, verdict_path=None, require_verdict=False, expect_unclean=()):
    trees = {}
    for spec in tree_specs:
        if "=" not in spec:
            raise ValueError("--tree expects LABEL=PATH, got %r" % spec)
        label, path = spec.split("=", 1)
        if not label or not path:
            raise ValueError("--tree expects LABEL=PATH, got %r" % spec)
        if label in trees:
            raise ValueError("duplicate tree label %r" % label)
        trees[label] = audit_tree(
            path,
            label=label,
            verdict_path=verdict_path,
            require_verdict=require_verdict,
            expect_unclean=(label in expect_unclean),
        )
    unexpected_failures = [
        label
        for label, t in trees.items()
        if (not t["clean"]) and label not in expect_unclean
    ]
    report = {
        "schema": SCHEMA,
        "task": TASK,
        "helper": HELPER,
        "tool": "tools/ps4/release_gate/final_docs_truth_agent54.py",
        "facts": FACTS,
        "stale_rules": [
            {"id": r["id"], "severity": r["severity"], "description": r["description"]}
            for r in STALE_RULES
        ],
        "trees": {label: trees[label] for label in sorted(trees)},
        "summary": {
            "tree_count": len(trees),
            "clean_trees": sorted(l for l, t in trees.items() if t["clean"]),
            "unclean_trees": sorted(l for l, t in trees.items() if not t["clean"]),
            "expected_unclean": sorted(l for l, t in trees.items() if t["expected_unclean"]),
            "unexpected_failures": sorted(unexpected_failures),
            "all_ok": not unexpected_failures,
        },
    }
    return report, bool(unexpected_failures)


def write_json(path, data):
    parent = os.path.dirname(os.path.abspath(path))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")


def _write_fixture_tree(root):
    """Write a minimal synthetic reconciled tree satisfying all invariants."""
    docs = {
        "README.md": REQUIRED_SUBSTRINGS["README.md"],
        "docs/ps4/real_port_plan.md": REQUIRED_SUBSTRINGS["docs/ps4/real_port_plan.md"],
        "docs/RELEASE_NOTES.md": REQUIRED_SUBSTRINGS["docs/RELEASE_NOTES.md"],
        "docs/project_status.md": REQUIRED_SUBSTRINGS["docs/project_status.md"],
    }
    for rel, parts in docs.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("# fixture\n\n" + "\n".join("- " + p for p in parts) + "\n")

    signoff = ["# signoff", ""]
    signoff.extend(REQUIRED_SUBSTRINGS["docs/ps4/release_signoff.md"])
    signoff.append("")
    signoff.append("| # | Gate | Status | Required evidence | Verified |")
    signoff.append("| --- | --- | --- | --- | --- |")
    for n in range(1, 13):
        signoff.append("| %d | gate_%02d | PENDING | evidence | - |" % (n, n))
    path = os.path.join(root, "docs/ps4/release_signoff.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(signoff) + "\n")

    path = os.path.join(root, ADDENDUM_DOC)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# addendum fixture\n\n" + "\n".join("- " + p for p in ADDENDUM_REQUIRED) + "\n")


def run_self_test():
    """Built-in deterministic self-test. Returns (ok, checks)."""
    import shutil
    import tempfile

    checks = []

    def check(name, cond):
        checks.append({"name": name, "passed": bool(cond)})

    base = tempfile.mkdtemp(prefix="final_docs_truth_selftest_")
    try:
        clean = os.path.join(base, "clean")
        os.makedirs(clean)
        _write_fixture_tree(clean)
        result = audit_tree(clean, label="clean")
        check("clean tree has zero stale findings", result["stale_findings_count"] == 0)
        check("clean tree invariants pass", result["invariants_passed"])
        check("clean tree clean", result["clean"])

        # S01: stale "no v2 release" claim detected.
        stale = os.path.join(base, "stale")
        shutil.copytree(clean, stale)
        with open(os.path.join(stale, "README.md"), "a", encoding="utf-8", newline="\n") as fh:
            fh.write("\nThere is no v2 release yet.\n")
        result = audit_tree(stale, label="stale")
        rules = {f["rule"] for f in result["stale_findings"]}
        check("stale v2 claim detected by S01", "S01-no-v2-release" in rules)
        check("stale tree unclean", not result["clean"])

        # I4: flipping a signoff row to PASS must fail the all-PENDING invariant.
        bad_signoff = os.path.join(base, "bad_signoff")
        shutil.copytree(clean, bad_signoff)
        p = os.path.join(bad_signoff, "docs/ps4/release_signoff.md")
        with open(p, "r", encoding="utf-8", newline="") as fh:
            txt = fh.read()
        txt = txt.replace("| 3 | gate_03 | PENDING |", "| 3 | gate_03 | PASS |", 1)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(txt)
        result = audit_tree(bad_signoff, label="bad_signoff")
        inv = {i["id"]: i for i in result["invariants"]}
        check("non-PENDING signoff row fails I4", not inv["I4-signoff-12-gates-pending"]["passed"])
        check("bad signoff tree unclean", not result["clean"])

        # I2: removing a required fact must fail the core-doc invariant.
        missing_fact = os.path.join(base, "missing_fact")
        shutil.copytree(clean, missing_fact)
        p = os.path.join(missing_fact, "docs/RELEASE_NOTES.md")
        with open(p, "r", encoding="utf-8", newline="") as fh:
            txt = fh.read()
        txt = txt.replace("v2.1", "vX")
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(txt)
        result = audit_tree(missing_fact, label="missing_fact")
        inv = {i["id"]: i for i in result["invariants"]}
        check("missing required fact fails I2", not inv["I2-core-doc-required-facts"]["passed"])

        # I5: verdict JSON consistency against pinned facts.
        vtree = os.path.join(base, "verdict")
        shutil.copytree(clean, vtree)
        vdir = os.path.join(vtree, "analysis/release_gate")
        os.makedirs(vdir, exist_ok=True)
        good_verdict = {
            "verdict": {
                "status": "BLOCKED",
                "exit_code": 2,
                "release_ready": False,
                "host_checks_passed": False,
                "blockers": ["b%d" % i for i in range(15)],
            },
            "components": (
                [{"id": "p%d" % i, "status": "PASS"} for i in range(8)]
                + [{"id": "b%d" % i, "status": "BLOCKED"} for i in range(5)]
                + [{"id": "f0", "status": "FAIL"}]
            ),
            "console_gates": {
                "gates_pass": 0,
                "gates_pending": 12,
                "gates_fail": 0,
                "rows": [{"gate": "g%d" % i, "status": "PENDING"} for i in range(12)],
            },
        }
        vpath = os.path.join(vdir, "final_verdict.json")
        write_json(vpath, good_verdict)
        result = audit_tree(vtree, label="verdict", require_verdict=True)
        inv = {i["id"]: i for i in result["invariants"]}
        check("matching verdict passes I5", inv["I5-final-verdict-consistency"]["passed"])
        check("verdict tree clean", result["clean"])
        bad_verdict = json.loads(json.dumps(good_verdict))
        bad_verdict["verdict"]["status"] = "PASS"
        bad_verdict["components"][0]["status"] = "BLOCKED"
        write_json(vpath, bad_verdict)
        result = audit_tree(vtree, label="bad_verdict", require_verdict=True)
        inv = {i["id"]: i for i in result["invariants"]}
        check("mismatched verdict fails I5", not inv["I5-final-verdict-consistency"]["passed"])
        check("bad verdict tree unclean", not result["clean"])
    finally:
        shutil.rmtree(base, ignore_errors=True)

    failed = [c["name"] for c in checks if not c["passed"]]
    ok = not failed
    for c in checks:
        print("SELFTEST %s %s" % ("PASS" if c["passed"] else "FAIL", c["name"]))
    print("SELFTEST SUMMARY %d/%d passed" % (len(checks) - len(failed), len(checks)))
    return ok, checks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--tree",
        action="append",
        default=[],
        metavar="LABEL=PATH",
        help="tree to audit, repeatable",
    )
    parser.add_argument("--json-out", help="write deterministic JSON report to this path")
    parser.add_argument(
        "--expect-unclean",
        action="append",
        default=[],
        metavar="LABEL",
        help="label whose stale findings/failed invariants are expected (baseline tree)",
    )
    parser.add_argument("--verdict", help="path to final_verdict.json (default: <tree>/analysis/release_gate/final_verdict.json)")
    parser.add_argument("--require-verdict", action="store_true", help="fail if final_verdict.json is absent")
    parser.add_argument("--self-test", action="store_true", help="run built-in fixture self-test and exit")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        ok, _checks = run_self_test()
        return 0 if ok else 1

    if not args.tree:
        parser.error("at least one --tree LABEL=PATH is required")

    try:
        report, failed = build_report(
            args.tree,
            verdict_path=args.verdict,
            require_verdict=args.require_verdict,
            expect_unclean=set(args.expect_unclean),
        )
    except (ValueError, FileNotFoundError) as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2

    if args.json_out:
        write_json(args.json_out, report)

    if not args.quiet:
        for label in sorted(report["trees"]):
            t = report["trees"][label]
            print(
                "TREE %s clean=%s stale=%d invariants_passed=%s expected_unclean=%s"
                % (
                    label,
                    t["clean"],
                    t["stale_findings_count"],
                    t["invariants_passed"],
                    t["expected_unclean"],
                )
            )
            for f in t["stale_findings"]:
                print("  STALE [%s] %s %s:%d: %s" % (f["severity"], f["rule"], f["file"], f["line"], f["excerpt"][:140]))
            for inv in t["invariants"]:
                if not inv["passed"]:
                    print("  INVARIANT-FAIL %s: %s" % (inv["id"], str(inv["detail"])[:300]))
        print(
            "SUMMARY trees=%d clean=%d unclean=%d expected_unclean=%d unexpected_failures=%d"
            % (
                report["summary"]["tree_count"],
                len(report["summary"]["clean_trees"]),
                len(report["summary"]["unclean_trees"]),
                len(report["summary"]["expected_unclean"]),
                len(report["summary"]["unexpected_failures"]),
            )
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
