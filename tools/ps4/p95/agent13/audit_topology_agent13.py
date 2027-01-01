#!/usr/bin/env python3
"""Read-only git topology / provenance audit for the p95 final signoff.

Agent-13 helper evidence generator.  Reads only local git objects (no network)
and reports machine-readable JSON:

  * ancestry matrix and ahead/behind counts between the p93 final delivery
    branch/tag, the p95 owner candidate, the merged candidate tree and
    origin/main;
  * presence of the p95 gate tools / final bundle / p95 report across trees;
  * sha256 of the tracked default prepared_movies_manifest.json in each tree
    (stale action-policy 1df0c144 vs canonical uniform720 370f53cf);
  * which ELF/package pins the committed p93 and p95 evidence on each tree
    references (stale be81fbd2 / a1b86d9f / corrected a19 candidates).

Usage:
  python audit_topology_agent13.py --repo <repo> --json-out <file>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys

REVS = [
    "origin/main",
    "refs/tags/ps4-fake-pkg-v2.1",
    "origin/agent-51/p93",
    "origin/agent-2/p95",
    "393df311",
    "4bf6eace",
    "5ad3c14a",
    "7ffbe084",
    "a8fc9f2a",
    "a900566a",
]
REVS = list(dict.fromkeys(REVS))

PATHS = [
    "tools/ps4/release_gate/release_gate.py",
    "tools/ps4/release_gate/verify_p30_release.py",
    "tools/ps4/release_gate/p95_refresh_final_evidence_agent4.py",
    "tools/ci/release_truth_gate.py",
    "tools/ci/check_wave5_no_placeholders.py",
    "tools/ps4/release_gate/verify_p30_release.py",
    "analysis/release_gate/final/components.json",
    "analysis/release_gate/final/final_verdict.json",
    "analysis/release_gate/final/refresh_run_agent4.json",
    "analysis/release_gate/final/evidence_manifest.json",
    "analysis/release_gate/final/host_build_ctest.json",
    "analysis/video/prepared_movies_manifest.json",
    "reports/tasks/p93.md",
    "reports/tasks/p95.md",
    "reports/evidence/p93/release_metadata/build-info.txt",
    "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
    "reports/evidence/p93/final_elf_build_info.json",
    "reports/evidence/p93/verify_p30_release_v21_artifact.json",
    "src/gameplay/search_collection.cpp",
    "src/gameplay/search_native_rules.cpp",
    "src/gameplay/search_native_rules.h",
    "tests/gameplay/test_p16_agent20_search_native_overflow.cpp",
    "tests/gameplay/p16_agent6_search_parity_probe.cpp",
]

PIN_TOKENS = [
    "be81fbd2",
    "a1b86d9f",
    "9f39fd06",
    "881542f9",
    "c1d9a22a",
    "515bfc8f",
    "961a4c82",
    "1df0c144",
    "370f53cf",
    "6c411665",
]

PIN_FILES = [
    "reports/evidence/p93/release_metadata/build-info.txt",
    "reports/evidence/p93/final_elf_build_info.json",
    "reports/evidence/p93/verify_p30_release_v21_artifact.json",
    "analysis/release_gate/final/components.json",
    "reports/tasks/p95.md",
]


def run_git(repo: str, *args: str) -> tuple[int, bytes]:
    proc = subprocess.run(
        ["git", "-C", repo, *args], capture_output=True
    )
    return proc.returncode, proc.stdout


def git_text(repo: str, *args: str) -> str:
    rc, out = run_git(repo, *args)
    return out.decode("utf-8", "replace") if rc == 0 else ""


def blob(repo: str, rev: str, path: str) -> bytes | None:
    rc, out = run_git(repo, "cat-file", "blob", f"{rev}:{path}")
    return out if rc == 0 else None


def rev_ok(repo: str, rev: str) -> bool:
    rc, _ = run_git(repo, "rev-parse", "--verify", f"{rev}^{{commit}}")
    return rc == 0


def anc(repo: str, a: str, b: str) -> bool:
    return subprocess.run(
        ["git", "-C", repo, "merge-base", "--is-ancestor", a, b],
        capture_output=True,
    ).returncode == 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--json-out", required=True)
    args = ap.parse_args(argv)
    repo = args.repo

    existing = [r for r in REVS if rev_ok(repo, r)]
    out: dict[str, object] = {
        "schema": "dgps4.p95.agent13.topology/1",
        "tool": "tools/ps4/p95/agent13/audit_topology_agent13.py",
        "repo": repo,
        "revisions": {},
        "ancestry": {},
        "ahead_behind": {},
        "tree_presence": {},
        "manual_manifest_sha256": {},
        "pin_tokens": {},
    }
    revs = out["revisions"]
    for rev in existing:
        sha = git_text(repo, "rev-parse", rev).strip()
        committer_date = git_text(repo, "show", "-s", "--format=%cI", rev).strip()
        subject = git_text(repo, "show", "-s", "--format=%s", rev).strip()
        revs[rev] = {"sha": sha, "date": committer_date, "subject": subject}

    row = {}
    for a in existing:
        row[a] = {b: anc(repo, a, b) for b in existing}
    out["ancestry"] = row

    pairs = [
        ("35e15dee", "5ad3c14a"),
        ("35e15dee", "origin/agent-2/p95"),
        ("35e15dee", "393df311"),
        ("35e15dee", "4bf6eace"),
        ("origin/agent-2/p95", "origin/agent-51/p93"),
        ("origin/agent-2/p95", "5ad3c14a"),
        ("origin/main", "origin/agent-2/p95"),
        ("origin/main", "origin/agent-51/p93"),
        ("5ad3c14a", "393df311"),
        ("393df311", "4bf6eace"),
        ("393df311", "origin/agent-51/p93"),
    ]
    ab = {}
    for a, b in pairs:
        if a not in existing or b not in existing:
            continue
        text = git_text(repo, "rev-list", "--left-right", "--count", f"{a}...{b}").split()
        ab[f"{a}...{b}"] = {
            "left_only": int(text[0]) if len(text) > 0 else None,
            "right_only": int(text[1]) if len(text) > 1 else None,
        }
    out["ahead_behind"] = ab

    presence = {}
    for rev in existing:
        names = set(git_text(repo, "ls-tree", "-r", "--name-only", rev).splitlines())
        presence[rev] = {p: (p in names) for p in PATHS}
    out["tree_presence"] = presence

    man = {}
    for rev in existing:
        data = blob(repo, rev, "analysis/video/prepared_movies_manifest.json")
        man[rev] = (
            None
            if data is None
            else {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        )
    out["manual_manifest_sha256"] = man

    pins = {}
    for rev in existing:
        rpins = {}
        for path in PIN_FILES:
            data = blob(repo, rev, path)
            if data is None:
                rpins[path] = None
                continue
            text = data.decode("utf-8", "replace")
            rpins[path] = {
                "bytes": len(data),
                "tokens": {t: text.count(t) for t in PIN_TOKENS if text.count(t)},
            }
        pins[rev] = rpins
    out["pin_tokens"] = pins

    # File hashes for the committed final bundle metadata (when present).
    meta = {}
    for rev in [r for r in ["393df311", "4bf6eace", "origin/agent-2/p95"] if r in existing]:
        entry = {}
        for name in ["components.json", "evidence_manifest.json", "host_build_ctest.json",
                     "refresh_run_agent4.json", "final_verdict.json"]:
            data = blob(repo, rev, f"analysis/release_gate/final/{name}")
            entry[name] = (
                None
                if data is None
                else {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            )
        meta[rev] = entry
    out["committed_final_bundle"] = meta

    text = json.dumps(out, indent=1, sort_keys=True) + "\n"
    with open(args.json_out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print(f"wrote {args.json_out} ({len(text)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
