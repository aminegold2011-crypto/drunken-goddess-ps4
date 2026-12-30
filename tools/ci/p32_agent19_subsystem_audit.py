#!/usr/bin/env python3
"""Independent subsystem/provenance audit for p32 (helper agent-19).

Reads the wave-5 release-gap register delivered by the p32 owner on
``origin/agent-51/p32`` and independently checks it against git objects:

  * every p77 baseline finding (716) and wave-5 gate finding (85),
  * every unresolved-mechanics table entry on main (65) and on p71/p72 (61),
  * every citation tuple (branch, path, line, quote) in the register (511),
  * all register count/ID reconciliation invariants,
  * per-subsystem gap index with exact path:line entries,
  * optional GitHub Releases API evidence for the post-snapshot p30 v2
    delivery, with committed analysis/bundle_v2 hash checks and optional
    tag-ref verification.

Standard library + git only. The default audit is offline and deterministic
(no timestamps generated; JSON written with sorted keys and LF newlines).
The optional ``--releases-json`` input is a GitHub Releases API response saved
locally by the caller; ``--board-json`` is a local ``fleet-board.py list --json``
snapshot. No secrets or network tokens are read or written.

Usage (from the repo root):
  python tools/ci/p32_agent19_subsystem_audit.py \
      --board-json "$TEMP/p32_agent19_board.json" \
      --releases-json "$TEMP/p32_agent19_releases.json" \
      --out-dir analysis/release
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA_AUDIT = "dgps4.p32-agent19-subsystem-audit/1"
SCHEMA_INDEX = "dgps4.p32-agent19-subsystem-gap-index/1"
SCHEMA_RELEASES = "dgps4.p32-agent19-release-verification/1"
AGENT = 19
TASK = "p32"
SUBSYSTEM_ORDER = [
    "boot_title",
    "localization_fonts",
    "audio",
    "video",
    "ui_screens",
    "gameplay_rules",
    "search",
    "scoring_result",
    "fam_tricks",
    "eventscript_flows",
    "saves_settings",
    "input",
    "renderer",
    "packaging",
    "telemetry",
]
SOURCE_ORDER = [
    "p77_placeholder_scan_main",
    "wave5_gate_main",
    "main_unresolved_mechanic",
    "branch_unresolved_mechanic",
]
UNRESOLVED_FILES = [
    ("bar", "src/gameplay/bar_rules.cpp"),
    ("search", "src/gameplay/search_collection.cpp"),
    ("scoring", "src/gameplay/scoring.cpp"),
]
P30_REPORT_COMMIT = "75e58829e1b0ba9230b0bef297bdadaef59a6fe2"
P30_BUILD_COMMIT = "744040a64907f18900d57cb252c30f858677607b"
P30_BUNDLE_V2_ARTIFACTS = {
    "analysis/bundle_v2/manifest.json": (
        1131680,
        "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
    ),
    "analysis/bundle_v2/bundle_lock.json": (
        21630,
        "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43",
    ),
    "analysis/bundle_v2/sha256_index.json": (
        15061,
        "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6",
    ),
    "analysis/bundle_v2/SHA256SUMS": (
        8165,
        "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8",
    ),
    "analysis/bundle_v2/reference.json": (
        1259,
        "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c",
    ),
}
EXPECTED_V2_RELEASES = {
    "ps4-fake-pkg-v2.0": {
        "id": 504042956,
        "published_at": "2026-12-30T14:24:03Z",
        "asset_count": 7,
        "total_bytes": 2574936406,
        "target_commit": P30_BUILD_COMMIT,
        "assets": {
            "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa": (
                1992294400,
                "56a2f7d0763aee9d23638ea67e7a0f578b08d30b49daef9b38709e74d1685a74",
            ),
            "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-ab": (
                582549504,
                "350c8e502de3b97ac7fa7afdcfa03963dc60fd993e03d5a49d05733a715f1aa7",
            ),
            "SHA256SUMS.txt": (
                800,
                "2f583690f22cd24525cc0c0f60b66e6cd889c9dc385aaca33ddb24109196d6ab",
            ),
            "build-info.txt": (
                2614,
                "be70f050a2b2e36d831d43dc3ab23559642fb3327057abe48584dd5db5fd793c",
            ),
            "package-report.json": (
                82266,
                "948fb418ab2d6b4c3d71688d4cf99a7bf9fa4ada912dc8185298f9799029b996",
            ),
            "release-manifest.json": (
                1758,
                "c1408dc7a789063d19b47a0977a3c145a8404d2e8b4e8977640359aff2358203",
            ),
            "reproduce.sh": (
                5064,
                "38c18d39a33616eb1bcb8e341b0b7341922d6253d25673aa694239a2591a5f33",
            ),
        },
    },
    "bundle-uniform720-v2": {
        "id": 504069780,
        "published_at": "2026-12-30T14:44:14Z",
        "asset_count": 102,
        "total_bytes": 2564463802,
        "target_commit": P30_BUILD_COMMIT,
        "assets": {
            "manifest.json": (
                1131680,
                "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
            ),
            "bundle_lock.json": (
                21630,
                "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43",
            ),
            "sha256_index.json": (
                15061,
                "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6",
            ),
            "SHA256SUMS": (
                8165,
                "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8",
            ),
            "bundle_report.json": (
                61430,
                "38900fe2af66813999752c09156ec50c975768052b0d5065de7cd7d24c21c665",
            ),
            "budget_report.json": (
                22906,
                "63cbb2a7abc58c3bd3e38dbf0fad709f2145c66943a79553cb8ed73643aa5455",
            ),
            "budget_report.md": (
                13139,
                "7613f77d9a6d2c1c4ebbf0faad2bd646ff8fffbde75172662053692aabb7c3ac",
            ),
        },
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


class Git:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._rev: Dict[str, str] = {}
        self._blobs: Dict[Tuple[str, str], Optional[List[str]]] = {}
        self._raw_blobs: Dict[Tuple[str, str], Optional[bytes]] = {}

    def run(self, *args: str, timeout: int = 120) -> bytes:
        proc = subprocess.run(
            ["git", "-C", str(self.root), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                "git %s failed (%d): %s"
                % (" ".join(args), proc.returncode, proc.stderr.decode("utf-8", "replace").strip())
            )
        return proc.stdout

    def try_run(self, *args: str, timeout: int = 120) -> Tuple[int, bytes, bytes]:
        proc = subprocess.run(
            ["git", "-C", str(self.root), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr

    def rev(self, ref: str) -> str:
        if ref not in self._rev:
            self._rev[ref] = self.run("rev-parse", "--verify", ref + "^{commit}").decode().strip()
        return self._rev[ref]

    def raw(self, ref: str, path: str) -> Optional[bytes]:
        commit = self.rev(ref)
        key = (commit, path)
        if key not in self._raw_blobs:
            code, out, _ = self.try_run("show", "%s:%s" % (commit, path))
            self._raw_blobs[key] = out if code == 0 else None
        return self._raw_blobs[key]

    def lines(self, ref: str, path: str) -> Optional[List[str]]:
        commit = self.rev(ref)
        key = (commit, path)
        if key not in self._blobs:
            raw = self.raw(ref, path)
            self._blobs[key] = None if raw is None else raw.decode("utf-8", "replace").splitlines()
        return self._blobs[key]

    def json(self, ref: str, path: str) -> Any:
        raw = self.raw(ref, path)
        if raw is None:
            raise RuntimeError("missing %s:%s" % (ref, path))
        return json.loads(raw.decode("utf-8"))

    def subject(self, ref: str) -> str:
        return self.run("show", "-s", "--format=%s", ref + "^{commit}").decode("utf-8", "replace").strip()


def walk_citations(obj: Any, loc: str = "") -> Iterable[Tuple[str, Dict[str, Any]]]:
    if isinstance(obj, dict):
        if {"branch", "path", "line", "quote"}.issubset(obj.keys()) and isinstance(obj.get("line"), int):
            yield loc, obj
        for k, v in obj.items():
            yield from walk_citations(v, loc + "/" + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_citations(v, loc + "[%d]" % i)


def norm_quote(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\ufffd", "")).strip()


def parse_unresolved_table(git: Git, ref: str, path: str) -> List[Dict[str, Any]]:
    lines = git.lines(ref, path)
    if lines is None:
        raise RuntimeError("missing %s:%s" % (ref, path))
    start = None
    for i, line in enumerate(lines):
        if "unresolved_mechanics()" in line and not line.lstrip().startswith("//"):
            start = i
            break
    if start is None:
        raise RuntimeError("unresolved_mechanics() not found in %s:%s" % (ref, path))
    entries: List[Dict[str, Any]] = []
    entry_re = re.compile(r'^\s*\{"(U\d\d)",\s*"(.*)",\s*$')
    for i in range(start + 1, len(lines)):
        line = lines[i]
        m = entry_re.match(line)
        if m:
            entries.append({"id": m.group(1), "description": m.group(2), "line": i + 1, "text": line.strip()})
            continue
        if entries and re.match(r"^\s*\};", line):
            break
        if not entries and i - start > 20:
            break
    if not entries:
        raise RuntimeError("no unresolved entries parsed in %s:%s" % (ref, path))
    return entries


def check(checks: List[Dict[str, Any]], check_id: str, ok: bool, observed: Any, expected: Any = None) -> None:
    item: Dict[str, Any] = {"id": check_id, "ok": bool(ok), "observed": observed}
    if expected is not None:
        item["expected"] = expected
    checks.append(item)


def verify_register(git: Git, args: argparse.Namespace) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    main_ref, owner_ref, p77_ref, gate_ref = args.main_ref, args.owner_ref, args.p77_ref, args.gate_ref
    main_sha = git.rev(main_ref)
    owner_sha = git.rev(owner_ref)

    owner_raw = git.raw(owner_ref, "analysis/release_gaps_wave5.json")
    if owner_raw is None:
        raise RuntimeError("owner wave-5 register not found on %s" % owner_ref)
    owner = json.loads(owner_raw.decode("utf-8"))
    p77 = git.json(p77_ref, "analysis/placeholder_scan.json")
    gate = git.json(gate_ref, "analysis/ps4/wave5_no_placeholder_baseline.json")
    q08 = git.json(main_ref, "analysis/release_gaps.json")

    checks: List[Dict[str, Any]] = []

    # --- source equivalence: p77 -------------------------------------------------
    p77_items = [x for x in owner["remaining_items"] if x["source"] == "p77_placeholder_scan_main"]
    key77 = lambda x: (x["rule"], x["path"], x["line"])
    owner77 = collections.defaultdict(list)
    for x in p77_items:
        owner77[key77(x)].append(x)
    p77_missing = 0
    p77_mismatch_fields = 0
    p77_duplicate_keys = 0
    for key, vals in owner77.items():
        if len(vals) > 1:
            p77_duplicate_keys += 1
    for f in p77["findings"]:
        cands = owner77.get(key77(f))
        if not cands:
            p77_missing += 1
            continue
        x = cands[0]
        if (
            x.get("line_hash") != f.get("line_hash")
            or x.get("severity") != f.get("severity")
            or x.get("match") != f.get("match")
            or sorted(x.get("legacy_gaps") or []) != sorted(f.get("gaps") or [])
            or x.get("excerpt") != f.get("text")
            or x.get("category") != f.get("category")
        ):
            p77_mismatch_fields += 1
    p77_extra = len(p77_items) - len(p77["findings"])
    check(checks, "SRC-P77-COUNT", len(p77_items) == len(p77["findings"]) == 716, {"owner": len(p77_items), "baseline": len(p77["findings"])}, 716)
    check(checks, "SRC-P77-EXACT-KEYS", p77_missing == 0 and p77_extra == 0 and p77_duplicate_keys == 0, {"missing": p77_missing, "extra": p77_extra, "duplicate_keys": p77_duplicate_keys})
    check(checks, "SRC-P77-EXACT-FIELDS", p77_mismatch_fields == 0, {"field_mismatches": p77_mismatch_fields}, 0)
    p77_summary_ok = (
        p77["summary"]["findings"] == 716
        and p77["summary"]["suppressed_benign"] == 136
        and p77["summary"]["files_scanned"] == 520
        and p77["summary"]["by_severity"] == {"blocker": 137, "high": 525, "medium": 54}
    )
    check(checks, "SRC-P77-BASELINE-COUNTS", p77_summary_ok, p77["summary"], {"findings": 716, "suppressed_benign": 136, "files_scanned": 520, "by_severity": {"blocker": 137, "high": 525, "medium": 54}})

    # --- source equivalence: gate ------------------------------------------------
    gate_items = [x for x in owner["remaining_items"] if x["source"] == "wave5_gate_main"]
    key_gate = lambda x: (x["rule"], x["path"], x["line"], x["pattern"], x["excerpt"])
    owner_gate = collections.Counter(key_gate(x) for x in gate_items)
    base_gate = collections.Counter(key_gate(dict(x, excerpt=x["excerpt"])) for x in gate["findings"])
    gate_missing = sum((base_gate - owner_gate).values())
    gate_extra = sum((owner_gate - base_gate).values())
    gate_rem_re = {r["id"]: r["remediation"] for r in gate["rules"]}
    gate_remediation_mismatch = sum(
        1 for x in gate_items if x.get("remediation") != gate_rem_re.get(x.get("rule"))
    )
    check(checks, "SRC-GATE-COUNT", len(gate_items) == len(gate["findings"]) == 85, {"owner": len(gate_items), "baseline": len(gate["findings"])}, 85)
    check(checks, "SRC-GATE-EXACT-FINDINGS", gate_missing == 0 and gate_extra == 0, {"missing": gate_missing, "extra": gate_extra})
    check(checks, "SRC-GATE-REMEDIATION", gate_remediation_mismatch == 0, {"mismatches": gate_remediation_mismatch}, 0)
    check(checks, "SRC-GATE-SUMMARY", gate["summary"] == {"strict": False, "status": "FAIL", "rules": 10, "rules_triggered": 10, "blockers": 44, "warnings": 41, "findings": 85, "files_scanned": 211}, gate["summary"])

    # --- optional independent local re-run verification --------------------------
    independent_reruns: Dict[str, Any] = {}
    if getattr(args, "p77_rerun_json", None):
        raw = Path(args.p77_rerun_json).read_bytes()
        obs_sha = sha256_bytes(raw)
        obs = json.loads(raw.decode("utf-8"))
        base_sha = sha256_bytes(git.raw(p77_ref, "analysis/placeholder_scan.json") or b"")
        ok = obs_sha == base_sha and obs.get("summary") == p77.get("summary")
        check(checks, "RERUN-P77-IDENTICAL", ok, {"sha256": obs_sha, "findings": obs.get("summary", {}).get("findings"), "suppressed_benign": obs.get("summary", {}).get("suppressed_benign")}, {"sha256": base_sha, "findings": 716, "suppressed_benign": 136})
        independent_reruns["p77"] = {
            "source": "clean `git archive origin/main` tree scanned by tools/qa/placeholder_scan.py from %s" % p77_ref,
            "sha256": obs_sha,
            "matches_committed_baseline": ok,
            "summary": obs.get("summary"),
        }
    if getattr(args, "gate_rerun_json", None):
        raw = Path(args.gate_rerun_json).read_bytes()
        obs_sha = sha256_bytes(raw)
        obs = json.loads(raw.decode("utf-8"))
        base_sha = sha256_bytes(git.raw(gate_ref, "analysis/ps4/wave5_no_placeholder_baseline.json") or b"")
        ok = obs_sha == base_sha and obs.get("summary") == gate.get("summary")
        check(checks, "RERUN-GATE-IDENTICAL", ok, {"sha256": obs_sha, "summary": obs.get("summary")}, {"sha256": base_sha, "summary": gate.get("summary")})
        independent_reruns["wave5_gate"] = {
            "source": "clean `git archive origin/main` tree scanned by tools/ci/check_wave5_no_placeholders.py from origin/agent-48/help-p85",
            "sha256": obs_sha,
            "matches_committed_baseline": ok,
            "summary": obs.get("summary"),
        }

    # hash references in owner verification_refresh
    vr = owner.get("audit_basis", {}).get("verification_refresh", {})
    p77_hash_ok = vr.get("p77_scan_rerun_main", {}).get("json_sha256") == sha256_bytes(git.raw(p77_ref, "analysis/placeholder_scan.json") or b"")
    gate_hash_ok = vr.get("wave5_gate_rerun_main", {}).get("json_sha256") == sha256_bytes(git.raw(gate_ref, "analysis/ps4/wave5_no_placeholder_baseline.json") or b"")
    check(checks, "HASH-P77-BASELINE", p77_hash_ok, sha256_bytes(git.raw(p77_ref, "analysis/placeholder_scan.json") or b""))
    check(checks, "HASH-GATE-MAIN", gate_hash_ok, sha256_bytes(git.raw(gate_ref, "analysis/ps4/wave5_no_placeholder_baseline.json") or b""))

    # --- unresolved mechanics: main ----------------------------------------------
    main_entries: List[Tuple[str, str, Dict[str, Any]]] = []
    for label, path in UNRESOLVED_FILES:
        for e in parse_unresolved_table(git, main_ref, path):
            main_entries.append((label, path, e))
    main_items = [x for x in owner["remaining_items"] if x["source"] == "main_unresolved_mechanic"]
    main_entries_map = {(label.upper(), e["id"]): (path, e) for label, path, e in main_entries}
    main_missing = []
    main_mismatch = []
    owner_main_keys = set()
    for x in main_items:
        label = "SCORING" if "scoring" in x["path"] else ("SEARCH" if "search" in x["path"] else "BAR")
        key = (label, x["mechanic_id"])
        owner_main_keys.add(key)
        if key not in main_entries_map:
            main_missing.append(x["id"])
            continue
        path, e = main_entries_map[key]
        if x["path"] != path or x["line"] != e["line"] or x["description"] != e["description"]:
            main_mismatch.append(x["id"])
    main_extra = set(main_entries_map) - owner_main_keys
    counts_by_label = collections.Counter(label for label, _, _ in main_entries)
    check(checks, "SRC-MAIN-UNRES-COUNT", len(main_items) == len(main_entries) == 65, {"owner": len(main_items), "parsed": len(main_entries), "by_table": dict(sorted(counts_by_label.items()))}, {"bar": 24, "search": 21, "scoring": 20})
    check(checks, "SRC-MAIN-UNRES-EXACT", not main_missing and not main_mismatch and not main_extra, {"missing": main_missing, "mismatch": main_mismatch, "extra": sorted(main_extra)})
    check(checks, "SRC-MAIN-UNRES-COUNTS", dict(counts_by_label) == {"bar": 24, "search": 21, "scoring": 20}, dict(sorted(counts_by_label.items())), {"bar": 24, "search": 21, "scoring": 20})

    # --- unresolved mechanics: branches ------------------------------------------
    branch_items = [x for x in owner["remaining_items"] if x["source"] == "branch_unresolved_mechanic"]
    branch_groups = collections.defaultdict(list)
    for x in branch_items:
        branch_groups[(x["branch"], x["path"])].append(x)
    branch_parse: Dict[str, Any] = {}
    branch_missing: List[str] = []
    branch_mismatch: List[str] = []
    for (branch, path), items in sorted(branch_groups.items()):
        entries = parse_unresolved_table(git, branch, path)
        branch_parse["%s:%s" % (branch, path)] = {"count": len(entries), "ids": [e["id"] for e in entries]}
        emap = {e["id"]: e for e in entries}
        for x in items:
            e = emap.get(x["mechanic_id"])
            if e is None:
                branch_missing.append(x["id"])
            elif x["line"] != e["line"] or x["description"] != e["description"]:
                branch_mismatch.append(x["id"])
        owner_ids = {x["mechanic_id"] for x in items}
        extra_ids = set(emap) - owner_ids
        if extra_ids:
            branch_mismatch.extend("%s extra %s" % (branch, sorted(extra_ids)))
    branch_counts = collections.Counter()
    for (branch, path), items in branch_groups.items():
        label = "BAR" if "bar_rules" in path else ("SEARCH" if "search_collection" in path else "SCORING")
        branch_counts[(branch.split("/")[-1], label)] = len(items)
    branch_count_rows = sorted((k[0], k[1], v) for k, v in branch_counts.items())
    check(checks, "SRC-BRANCH-UNRES-COUNT", len(branch_items) == 61, len(branch_items), 61)
    check(checks, "SRC-BRANCH-UNRES-EXACT", not branch_missing and not branch_mismatch, {"missing": branch_missing, "mismatch": branch_mismatch})
    check(checks, "SRC-BRANCH-UNRES-COUNTS", branch_count_rows == [("p71", "BAR", 22), ("p72", "SCORING", 18), ("p72", "SEARCH", 21)], branch_count_rows, [("p71", "BAR", 22), ("p72", "SCORING", 18), ("p72", "SEARCH", 21)])

    # --- resolve every remaining item's path:line on its cited ref --------------
    def excerpt_prefix(excerpt: str) -> str:
        ex = norm_quote(excerpt)
        return ex[:-3].strip() if ex.endswith("...") else ex

    p77_line_bad: List[Dict[str, Any]] = []
    for x in p77_items:
        ref = x.get("branch") or main_ref
        lines = git.lines(ref, x["path"])
        ln = x["line"]
        actual = lines[ln - 1] if lines is not None and 1 <= ln <= len(lines) else None
        ex = excerpt_prefix(x["excerpt"])
        ok = (
            actual is not None
            and (norm_quote(actual) == ex or norm_quote(actual).startswith(ex))
            and x.get("match", "").lower() in actual.lower()
        )
        if not ok:
            p77_line_bad.append({"id": x["id"], "path": x["path"], "line": ln, "actual": actual})
    gate_line_bad: List[Dict[str, Any]] = []
    for x in gate_items:
        ref = x.get("branch") or main_ref
        lines = git.lines(ref, x["path"])
        ln = x["line"]
        actual = lines[ln - 1] if lines is not None and 1 <= ln <= len(lines) else None
        ex = excerpt_prefix(x["excerpt"])
        pat = x["pattern"]
        if lines is None or actual is None:
            ok = False
        elif pat.startswith("require:"):
            token = pat[len("require:"):]
            full = "\n".join(lines)
            ok = token not in full and ex == norm_quote("required wave-5 marker missing: " + token)
        elif "(?s)" in pat or "\\n" in pat:
            full = "\n".join(lines)
            m = re.search(pat, full)
            start_line = full.count("\n", 0, m.start()) + 1 if m else None
            ok = m is not None and start_line == ln and (norm_quote(actual) == ex or norm_quote(actual).startswith(ex))
        else:
            ok = bool(re.search(pat, actual)) and (norm_quote(actual) == ex or norm_quote(actual).startswith(ex))
        if not ok:
            gate_line_bad.append({"id": x["id"], "path": x["path"], "line": ln, "actual": actual})
    unresolved_line_bad: List[Dict[str, Any]] = []
    for x in main_items + branch_items:
        ref = x["branch"]
        lines = git.lines(ref, x["path"])
        ln = x["line"]
        actual = lines[ln - 1] if lines is not None and 1 <= ln <= len(lines) else None
        if actual is None or ('{"%s"' % x["mechanic_id"]) not in actual or x["description"] not in actual:
            unresolved_line_bad.append({"id": x["id"], "ref": ref, "path": x["path"], "line": ln, "actual": actual})
    remaining_total_for_lines = len(p77_items) + len(gate_items) + len(main_items) + len(branch_items)
    check(
        checks,
        "REMAINING-ITEMS-SOURCE-LINES",
        remaining_total_for_lines == 927 and not p77_line_bad and not gate_line_bad and not unresolved_line_bad,
        {
            "checked": remaining_total_for_lines,
            "p77_bad": len(p77_line_bad),
            "gate_bad": len(gate_line_bad),
            "unresolved_bad": len(unresolved_line_bad),
            "p77_bad_examples": p77_line_bad[:5],
            "gate_bad_examples": gate_line_bad[:5],
            "unresolved_bad_examples": unresolved_line_bad[:5],
        },
        {"checked": 927, "p77_bad": 0, "gate_bad": 0, "unresolved_bad": 0},
    )

    # --- citation verification ---------------------------------------------------
    citations = list(walk_citations(owner))
    citation_mismatches: List[Dict[str, Any]] = []
    exact_quotes = 0
    norm_quotes = 0
    path_line_resolved = 0
    by_branch = collections.Counter()
    citation_scope_main = 0
    citation_scope_branch = 0
    late = owner.get("audit_basis", {}).get("late_owner_pushes", {})
    p36_snapshot_sha = late.get("p36", {}).get("sha")
    p36_snapshot_resolved = git.rev(p36_snapshot_sha) if p36_snapshot_sha else None
    stale_details: List[Dict[str, Any]] = []
    for loc, c in citations:
        ref = c["branch"]
        by_branch[ref] += 1
        if ref == main_ref:
            citation_scope_main += 1
        else:
            citation_scope_branch += 1
        lines = git.lines(ref, c["path"])
        if lines is None or c["line"] < 1 or c["line"] > len(lines):
            citation_mismatches.append({"loc": loc, "branch": ref, "path": c["path"], "line": c["line"], "reason": "path_or_line"})
            continue
        path_line_resolved += 1
        actual = lines[c["line"] - 1]
        quote = c["quote"]
        if quote in actual:
            exact_quotes += 1
            continue
        if norm_quote(quote) in norm_quote(actual):
            norm_quotes += 1
            continue
        detail = {
            "loc": loc,
            "branch": ref,
            "path": c["path"],
            "line": c["line"],
            "quote": quote[:160],
            "actual_tip_line": actual[:160],
        }
        if p36_snapshot_resolved and ref == "origin/agent-54/p36":
            snap_lines = git.lines(p36_snapshot_resolved, c["path"])
            if snap_lines and 1 <= c["line"] <= len(snap_lines) and (
                quote in snap_lines[c["line"] - 1] or norm_quote(quote) in norm_quote(snap_lines[c["line"] - 1])
            ):
                detail["snapshot_sha"] = p36_snapshot_resolved
                detail["matches_snapshot"] = True
                stale_details.append(detail)
                continue
        citation_mismatches.append(detail)
    check(checks, "EVIDENCE-CITATIONS-RESOLVE", path_line_resolved == len(citations) and not citation_mismatches, {"total": len(citations), "path_line_resolved": path_line_resolved, "mismatches": len(citation_mismatches)})
    exact_at_tip = exact_quotes + norm_quotes
    check(checks, "EVIDENCE-QUOTES-CURRENT-TIP", exact_at_tip == len(citations) - len(stale_details), {"total": len(citations), "matched_current_tip": exact_at_tip, "stale_tip_but_snapshot_matched": len(stale_details), "unresolved": len(citation_mismatches)}, {"stale_tip": 19})
    check(checks, "EVIDENCE-P36-SNAPSHOT-MATCH", len(stale_details) == 19 and p36_snapshot_resolved is not None, {"stale": len(stale_details), "snapshot_commit": p36_snapshot_resolved}, {"stale": 19})

    # --- count / ID reconciliation ----------------------------------------------
    ri = owner["remaining_items"]
    ids = [x["id"] for x in ri]
    by_source = dict(sorted(collections.Counter(x["source"] for x in ri).items()))
    by_sub = {sid: sum(1 for x in ri if x["subsystem"] == sid) for sid in SUBSYSTEM_ORDER}
    by_sub_nonzero = {k: v for k, v in by_sub.items() if v}
    branch_gaps = owner["branch_report_gaps"]
    bg_ids = [g["id"] for g in branch_gaps]
    bg_by_kind = dict(sorted(collections.Counter(g["kind"] for g in branch_gaps).items()))
    bg_by_sub = dict(sorted(collections.Counter(g["subsystem"] for g in branch_gaps).items()))
    statuses = [s["status"] for s in owner["subsystems"]]
    sub_ids = [s["id"] for s in owner["subsystems"]]
    check(checks, "IDS-REMAINING-UNIQUE", len(ids) == len(set(ids)) == 927, {"total": len(ids), "unique": len(set(ids))}, {"total": 927, "unique": 927})
    check(checks, "REMAINING-ALL-OPEN", dict(collections.Counter(x["status"] for x in ri)) == {"open": 927}, dict(sorted(collections.Counter(x["status"] for x in ri).items())), {"open": 927})
    check(checks, "IDS-BRANCH-GAPS-UNIQUE", len(bg_ids) == len(set(bg_ids)) == 79, {"total": len(bg_ids), "unique": len(set(bg_ids))}, {"total": 79, "unique": 79})
    bg_field_errors = [
        g["id"] for g in branch_gaps
        if g.get("status") != "open" or not g.get("summary") or not g.get("next_probe") or not g.get("evidence")
        or not all(isinstance(c.get("quote"), str) and c["quote"] for c in g.get("evidence", []))
    ]
    check(checks, "BRANCH-GAPS-FIELDS-COMPLETE", not bg_field_errors, bg_field_errors)
    parity_statuses = sorted(p["status"] for p in owner["parity_evidence"])
    check(checks, "PARITY-EVIDENCE-15-UNIQUE-STATUSES", len(parity_statuses) == len(set(parity_statuses)) == 15, parity_statuses)
    check(checks, "SUBSYSTEM-ORDER", sub_ids == SUBSYSTEM_ORDER, sub_ids, SUBSYSTEM_ORDER)
    check(checks, "SUBSYSTEM-STATUS-15-PARTIAL", len(statuses) == 15 and statuses == ["partial"] * 15, dict(collections.Counter(statuses)), {"partial": 15})
    check(checks, "REMAINING-BY-SOURCE", by_source == owner["counts"]["remaining_items_by_source"], by_source)
    check(
        checks,
        "REMAINING-BY-SUBSYSTEM",
        by_sub == owner["counts"]["remaining_items_by_subsystem"] and sum(by_sub.values()) == len(ri),
        {"with_zero_subsystems": by_sub, "nonzero": by_sub_nonzero, "owner_missing_zero_keys": sorted(set(owner["counts"]["remaining_items_by_subsystem"]) - set(by_sub_nonzero))},
        owner["counts"]["remaining_items_by_subsystem"],
    )
    check(checks, "BRANCH-GAPS-BY-KIND", bg_by_kind == owner["counts"]["branch_report_gaps_by_kind"], bg_by_kind)
    check(checks, "BRANCH-GAPS-BY-SUBSYSTEM", bg_by_sub == owner["counts"]["branch_report_gaps_by_subsystem"], bg_by_sub)

    # subsystem nested IDs reconcile
    nested_bad = []
    by_sub_items = collections.defaultdict(list)
    for x in ri:
        by_sub_items[x["subsystem"]].append(x["id"])
    gaps_by_sub = collections.defaultdict(list)
    for g in branch_gaps:
        gaps_by_sub[g["subsystem"]].append(g["id"])
    for s in owner["subsystems"]:
        rid = s["remaining_items"]["ids"]
        if sorted(rid) != sorted(by_sub_items.get(s["id"], [])):
            nested_bad.append({"subsystem": s["id"], "field": "remaining_items.ids"})
        if s["remaining_items"]["total"] != len(by_sub_items.get(s["id"], [])):
            nested_bad.append({"subsystem": s["id"], "field": "remaining_items.total"})
        if sorted(s.get("branch_gap_ids", [])) != sorted(gaps_by_sub.get(s["id"], [])):
            nested_bad.append({"subsystem": s["id"], "field": "branch_gap_ids"})
    check(checks, "SUBSYSTEM-NESTED-IDS", not nested_bad, nested_bad)
    check(checks, "COUNTS-PARITY-PROVEN-REJECTED", (owner["counts"]["parity_evidence_total"], owner["counts"]["proven_findings_total"], owner["counts"]["rejected_inflated_claims_total"]) == (len(owner["parity_evidence"]), len(owner["proven_findings"]), len(owner["rejected_inflated_claims"])) == (15, 10, 17), {"parity": len(owner["parity_evidence"]), "proven": len(owner["proven_findings"]), "rejected": len(owner["rejected_inflated_claims"])}, {"parity": 15, "proven": 10, "rejected": 17})
    hw = owner["hardware_acceptance_checklist"]
    gate_statuses = dict(collections.Counter(g["status"] for g in hw["gates"]))
    pre_statuses = dict(collections.Counter(p["status"] for p in hw["preconditions"]))
    dev_statuses = dict(collections.Counter(d["status"] for d in owner["device_evaluator_subsystems"]["subsystems"]))
    hardware_ok = (
        len(hw["gates"]) == 12
        and gate_statuses == {"PENDING": 12}
        and pre_statuses == {"PENDING": 4}
        and len(owner["device_evaluator_subsystems"]["subsystems"]) == 10
        and dev_statuses == {"PENDING": 10}
        and owner["device_evaluator_subsystems"]["pass"] == 0
        and owner["device_evaluator_subsystems"]["fail"] == 0
        and owner["device_evaluator_subsystems"]["pending"] == 10
    )
    check(checks, "HARDWARE-ALL-PENDING", hardware_ok, {"gates": gate_statuses, "preconditions": pre_statuses, "device_subsystems": dev_statuses}, {"gates": {"PENDING": 12}, "preconditions": {"PENDING": 4}, "device_subsystems": {"PENDING": 10}})
    main_wave5_reports = [
        p for p in git.run("ls-tree", "-r", "--name-only", main_ref, "reports/tasks").decode("utf-8", "replace").splitlines()
        if re.search(r"/p\d\d\.md$", p)
    ]
    check(checks, "MAIN-NO-WAVE5-REPORTS", len(main_wave5_reports) == 0, {"wave5_p_reports_on_main": len(main_wave5_reports)}, 0)
    check(checks, "MAIN-BASE-UNCHANGED", main_sha == owner["audit_basis"]["base_commit"], {"main_commit": main_sha, "owner_base_commit": owner["audit_basis"]["base_commit"]})

    # --- branch facts for all cited owner branches ------------------------------
    cited_branches = sorted(b for b in by_branch if b != main_ref)
    branch_facts: Dict[str, Any] = {}
    report_re = re.compile(r"^origin/agent-\d+/(p\d\d)$")
    for branch in cited_branches:
        try:
            commit = git.rev(branch)
        except RuntimeError:
            branch_facts[branch] = {"exists": False}
            continue
        task_m = report_re.match(branch)
        fact: Dict[str, Any] = {"exists": True, "commit": commit, "subject": git.subject(branch)}
        if task_m:
            task_id = task_m.group(1)
            report_path = "reports/tasks/%s.md" % task_id
            report_raw = git.raw(branch, report_path)
            fact["owner_task"] = task_id
            fact["report_path"] = report_path
            fact["report_exists"] = report_raw is not None
            if report_raw is not None:
                fact["report_bytes"] = len(report_raw)
                fact["report_sha256"] = sha256_bytes(report_raw)
            fact["commits_ahead_main"] = int(git.run("rev-list", "--count", "%s..%s" % (main_ref, branch)).decode().strip())
            changed = git.run("diff", "--name-only", "%s...%s" % (main_ref, branch)).decode("utf-8", "replace").splitlines()
            fact["changed_files"] = len(changed)
        branch_facts[branch] = fact

    # --- per-subsystem results ---------------------------------------------------
    q08_gap_to_sub = {
        p["id"]: s["id"] for s in q08["subsystems"] for p in s["placeholders_unknowns"]
    }
    gap_tags_by_sub = {sid: sorted(g for g, s in q08_gap_to_sub.items() if s == sid) for sid in SUBSYSTEM_ORDER}
    p77_items_by_sub = collections.defaultdict(list)
    for x in p77_items:
        p77_items_by_sub[x["subsystem"]].append(x)
    gate_items_by_sub = collections.defaultdict(list)
    for x in gate_items:
        gate_items_by_sub[x["subsystem"]].append(x)
    main_items_by_sub = collections.defaultdict(list)
    for x in main_items:
        main_items_by_sub[x["subsystem"]].append(x)
    branch_items_by_sub = collections.defaultdict(list)
    for x in branch_items:
        branch_items_by_sub[x["subsystem"]].append(x)

    sub_audit: List[Dict[str, Any]] = []
    index_subsystems: List[Dict[str, Any]] = []
    for s in owner["subsystems"]:
        sid = s["id"]
        sub_gaps = [g for g in branch_gaps if g["subsystem"] == sid]
        # citations in subsystem evidence + this subsystem's branch gaps
        scoped = list(walk_citations(s.get("evidence", []))) + list(walk_citations(sub_gaps))
        scoped_refs = sorted({c["branch"] for _, c in scoped if c["branch"] != main_ref})
        scoped_current = 0
        scoped_snapshot_fallback = 0
        scoped_unresolved = 0
        for _, c in scoped:
            lines = git.lines(c["branch"], c["path"])
            if lines and 1 <= c["line"] <= len(lines):
                actual = lines[c["line"] - 1]
                if c["quote"] in actual or norm_quote(c["quote"]) in norm_quote(actual):
                    scoped_current += 1
                    continue
            if p36_snapshot_resolved and c["branch"] == "origin/agent-54/p36":
                snap = git.lines(p36_snapshot_resolved, c["path"])
                if snap and 1 <= c["line"] <= len(snap) and (
                    c["quote"] in snap[c["line"] - 1] or norm_quote(c["quote"]) in norm_quote(snap[c["line"] - 1])
                ):
                    scoped_snapshot_fallback += 1
                    continue
            scoped_unresolved += 1
        # tasks explicitly mentioned in subsystem record text or branch refs
        text_blob = json.dumps({"summary": s.get("summary"), "pending": s.get("pending"), "proven": s.get("proven"), "gaps": sub_gaps}, ensure_ascii=False)
        mentioned_tasks = set(re.findall(r"\bp(\d\d)\b", text_blob))
        for ref in scoped_refs:
            m = re.search(r"/(?:help-)?p(\d\d)$", ref)
            if m:
                mentioned_tasks.add(m.group(1))
        mentioned_branches = sorted(scoped_refs)
        task_reports = {}
        for ref in mentioned_branches:
            fact = branch_facts.get(ref, {})
            if "owner_task" in fact:
                task_reports[ref] = {
                    "task": fact["owner_task"],
                    "report_exists": fact.get("report_exists"),
                    "report_bytes": fact.get("report_bytes"),
                    "report_sha256": fact.get("report_sha256"),
                    "commits_ahead_main": fact.get("commits_ahead_main"),
                    "changed_files": fact.get("changed_files"),
                }
        # legacy gap-tag overlap (non-exclusive multi-label)
        tags = set(gap_tags_by_sub[sid])
        overlap_items = [x for x in p77_items if any(g in tags for g in (x.get("legacy_gaps") or []))]
        overlap_by_gap = {
            tag: sum(1 for x in p77_items if tag in (x.get("legacy_gaps") or [])) for tag in sorted(tags)
        }
        overlap_by_rule = dict(sorted(collections.Counter(x["rule"] for x in overlap_items).items()))
        p77_sub = p77_items_by_sub.get(sid, [])
        gate_sub = gate_items_by_sub.get(sid, [])
        main_sub = main_items_by_sub.get(sid, [])
        branch_sub = branch_items_by_sub.get(sid, [])
        remaining_total = len(p77_sub) + len(gate_sub) + len(main_sub) + len(branch_sub)
        independent_status = "partial" if (remaining_total or sub_gaps or s["status"] == "partial") else s["status"]
        sub_audit.append(
            {
                "id": sid,
                "name": s["name"],
                "owner_status": s["status"],
                "independent_status": independent_status,
                "independent_status_basis": (
                    "owner declares partial; %d open remaining items; %d open branch-report gaps; console evidence PENDING; no full original-vs-port parity proof"
                    % (remaining_total, len(sub_gaps))
                ),
                "console_evidence": "PENDING",
                "parity_status": "no_full_original_vs_port_parity",
                "remaining_total": remaining_total,
                "remaining_by_source": {
                    "p77_placeholder_scan_main": len(p77_sub),
                    "wave5_gate_main": len(gate_sub),
                    "main_unresolved_mechanic": len(main_sub),
                    "branch_unresolved_mechanic": len(branch_sub),
                },
                "p77_by_rule": dict(sorted(collections.Counter(x["rule"] for x in p77_sub).items())),
                "p77_by_severity": dict(sorted(collections.Counter(x["severity"] for x in p77_sub).items())),
                "gate_by_rule": dict(sorted(collections.Counter(x["rule"] for x in gate_sub).items())),
                "legacy_gap_tag_overlap": {
                    "gap_ids": sorted(tags),
                    "counts_by_gap": overlap_by_gap,
                    "distinct_findings": len(overlap_items),
                    "by_rule": overlap_by_rule,
                    "note": "Non-exclusive legacy q08 gap tags; a finding can carry several tags and is not an alternative primary count.",
                },
                "branch_gap_count": len(sub_gaps),
                "branch_gap_ids": [g["id"] for g in sub_gaps],
                "owner_proven_statements": len(s.get("proven", [])),
                "owner_pending_statements": len(s.get("pending", [])),
                "scoped_citation_count": len(scoped),
                "scoped_citation_quote_matches_current_tip": scoped_current,
                "scoped_citation_snapshot_fallback": scoped_snapshot_fallback,
                "scoped_citation_unresolved": scoped_unresolved,
                "scoped_referenced_branches": mentioned_branches,
                "task_reports": task_reports,
                "referenced_tasks": ["p" + t for t in sorted(mentioned_tasks)],
            }
        )
        # index items
        items: List[Dict[str, Any]] = []
        for x in p77_sub:
            items.append(
                {
                    "id": x["id"],
                    "source": "p77_placeholder_scan_main",
                    "rule": x["rule"],
                    "severity": x["severity"],
                    "path": x["path"],
                    "line": x["line"],
                    "legacy_gaps": x.get("legacy_gaps") or [],
                    "excerpt": x.get("excerpt"),
                }
            )
        items.sort(key=lambda x: (x["source"], x["path"], x["line"], x.get("rule") or "", x["id"]))
        for x in gate_sub:
            items.append(
                {
                    "id": x["id"],
                    "source": "wave5_gate_main",
                    "rule": x["rule"],
                    "severity": x["severity"],
                    "path": x["path"],
                    "line": x["line"],
                    "pattern": x.get("pattern"),
                    "excerpt": x.get("excerpt"),
                }
            )
        items.sort(key=lambda x: (x["source"], x["path"], x["line"], x.get("rule") or "", x["id"]))
        for x in main_sub:
            items.append(
                {
                    "id": x["id"],
                    "source": "main_unresolved_mechanic",
                    "branch": x["branch"],
                    "path": x["path"],
                    "line": x["line"],
                    "mechanic_id": x["mechanic_id"],
                    "severity": x["severity"],
                    "description": x["description"],
                }
            )
        items.sort(key=lambda x: (x["source"], x["path"], x["line"], x["id"]))
        for x in branch_sub:
            items.append(
                {
                    "id": x["id"],
                    "source": "branch_unresolved_mechanic",
                    "branch": x["branch"],
                    "path": x["path"],
                    "line": x["line"],
                    "mechanic_id": x["mechanic_id"],
                    "severity": x["severity"],
                    "description": x["description"],
                }
            )
        items.sort(key=lambda x: (x["source"], x["path"], x["line"], x["id"]))
        index_subsystems.append(
            {
                "id": sid,
                "name": s["name"],
                "owner_status": s["status"],
                "remaining_total": len(items),
                "remaining_by_source": {
                    "p77_placeholder_scan_main": len(p77_sub),
                    "wave5_gate_main": len(gate_sub),
                    "main_unresolved_mechanic": len(main_sub),
                    "branch_unresolved_mechanic": len(branch_sub),
                },
                "p77_by_rule": dict(sorted(collections.Counter(x["rule"] for x in p77_sub).items())),
                "p77_by_severity": dict(sorted(collections.Counter(x["severity"] for x in p77_sub).items())),
                "legacy_gap_tag_overlap": {
                    "gap_ids": sorted(tags),
                    "counts_by_gap": overlap_by_gap,
                    "distinct_findings": len(overlap_items),
                    "by_rule": overlap_by_rule,
                    "note": "Non-exclusive legacy q08 gap tags; not an alternative primary count.",
                },
                "items": items,
            }
        )

    independent_partial = sum(1 for s in sub_audit if s["independent_status"] == "partial")
    check(
        checks,
        "SUBSYSTEMS-INDEPENDENT-PARTIAL",
        len(sub_audit) == 15 and independent_partial == 15 and all(s["independent_status"] == s["owner_status"] == "partial" for s in sub_audit),
        {"total": len(sub_audit), "partial": independent_partial, "statuses": dict(sorted(collections.Counter(s["independent_status"] for s in sub_audit).items()))},
        {"total": 15, "partial": 15, "statuses": {"partial": 15}},
    )

    citation_verification = {
        "total": len(citations),
        "main_scope": citation_scope_main,
        "branch_scope": citation_scope_branch,
        "path_line_resolved": path_line_resolved,
        "quote_exact_current_tip": exact_quotes,
        "quote_normalized_current_tip": norm_quotes,
        "quote_matched_current_tip_total": exact_quotes + norm_quotes,
        "quote_stale_on_current_tip": len(stale_details),
        "quote_unresolved": len(citation_mismatches),
        "stale_details": stale_details,
        "unresolved_details": citation_mismatches,
        "p36_snapshot_commit": p36_snapshot_resolved,
        "p36_snapshot_short": p36_snapshot_sha,
        "current_branch_tips": {b: git.rev(b) for b in sorted({c["branch"] for _, c in citations})},
        "owner_claim": owner.get("audit_basis", {}).get("verification_refresh", {}).get("register_evidence_verification"),
    }

    audit = {
        "schema": SCHEMA_AUDIT,
        "task": TASK,
        "agent": AGENT,
        "role": "helper",
        "audit_kind": "independent per-subsystem register/source/citation audit",
        "base_main": {
            "ref": main_ref,
            "commit": main_sha,
            "subject": git.subject(main_ref),
            "wave5_reports_on_main": len(main_wave5_reports),
        },
        "owner_register": {
            "ref": owner_ref,
            "commit": owner_sha,
            "subject": git.subject(owner_ref),
            "path": "analysis/release_gaps_wave5.json",
            "bytes": len(owner_raw),
            "sha256": sha256_bytes(owner_raw),
            "schema": owner.get("schema"),
            "generated_utc": owner.get("generated_utc"),
            "snapshot_captured_utc": owner.get("snapshot", {}).get("captured_utc"),
            "release_verdict_status": owner.get("release_verdict", {}).get("status"),
            "audit_basis_owner": owner.get("audit_basis", {}).get("finding"),
        },
        "source_baselines": {
            "p77": {
                "ref": p77_ref,
                "commit": git.rev(p77_ref),
                "path": "analysis/placeholder_scan.json",
                "bytes": len(git.raw(p77_ref, "analysis/placeholder_scan.json") or b""),
                "sha256": sha256_bytes(git.raw(p77_ref, "analysis/placeholder_scan.json") or b""),
                "summary": p77["summary"],
            },
            "wave5_gate": {
                "ref": gate_ref,
                "commit": git.rev(gate_ref),
                "path": "analysis/ps4/wave5_no_placeholder_baseline.json",
                "bytes": len(git.raw(gate_ref, "analysis/ps4/wave5_no_placeholder_baseline.json") or b""),
                "sha256": sha256_bytes(git.raw(gate_ref, "analysis/ps4/wave5_no_placeholder_baseline.json") or b""),
                "summary": gate["summary"],
            },
            "q08_historical": {
                "ref": main_ref,
                "path": "analysis/release_gaps.json",
                "schema": q08.get("schema"),
                "subsystems": len(q08["subsystems"]),
                "gap_items": sum(len(s["placeholders_unknowns"]) for s in q08["subsystems"]),
            },
        },
        "source_equivalence": {
            "p77": {"owner_items": len(p77_items), "baseline_findings": len(p77["findings"]), "missing": p77_missing, "extra": p77_extra, "field_mismatches": p77_mismatch_fields, "duplicate_keys": p77_duplicate_keys},
            "wave5_gate": {"owner_items": len(gate_items), "baseline_findings": len(gate["findings"]), "missing": gate_missing, "extra": gate_extra, "remediation_mismatches": gate_remediation_mismatch},
            "main_unresolved": {"owner_items": len(main_items), "parsed_entries": len(main_entries), "by_table": dict(sorted(counts_by_label.items())), "missing": main_missing, "mismatch": main_mismatch, "extra": sorted(main_extra)},
            "branch_unresolved": {"owner_items": len(branch_items), "parsed": branch_parse, "missing": branch_missing, "mismatch": branch_mismatch},
            "remaining_item_source_lines": {
                "checked": remaining_total_for_lines,
                "p77_line_verified": len(p77_items) - len(p77_line_bad),
                "gate_line_verified": len(gate_items) - len(gate_line_bad),
                "unresolved_line_verified": len(main_items) + len(branch_items) - len(unresolved_line_bad),
                "bad": p77_line_bad[:5] + gate_line_bad[:5] + unresolved_line_bad[:5],
            },
        },
        "checks": checks,
        "checks_summary": {"total": len(checks), "passed": sum(1 for c in checks if c["ok"]), "failed": sum(1 for c in checks if not c["ok"])},
        "independent_reruns": independent_reruns,
        "citation_verification": citation_verification,
        "branch_facts": branch_facts,
        "subsystems": sub_audit,
        "independent_verdict": {
            "release_ready": False,
            "status": "NOT_RELEASE_READY",
            "wave5_merged_to_main": len(main_wave5_reports) > 0,
            "subsystems_total": len(sub_audit),
            "subsystems_partial": independent_partial,
            "p77_genuine_findings_open": len(p77["findings"]),
            "p77_blockers_open": p77["summary"]["by_severity"]["blocker"],
            "wave5_gate_findings_open": len(gate["findings"]),
            "wave5_gate_blockers_open": gate["summary"]["blockers"],
            "main_unresolved_mechanics_open": len(main_entries),
            "branch_unresolved_mechanics_checked": len(branch_items),
            "hardware_gates_pass": sum(1 for g in hw["gates"] if g.get("status") == "PASS"),
            "hardware_gates_pending": sum(1 for g in hw["gates"] if g.get("status") == "PENDING"),
            "console_evidence": "PENDING",
            "reasons": [
                "No wave-5 branch is merged into origin/main (%s); main carries %d reports/tasks/pNN.md." % (main_sha[:12], len(main_wave5_reports)),
                "Main still fails the wave-5 no-placeholder gate: %d blockers / %d warnings / %d findings; p77 baseline has %d genuine findings including %d blockers." % (
                    gate["summary"]["blockers"], gate["summary"]["warnings"], len(gate["findings"]), len(p77["findings"]), p77["summary"]["by_severity"]["blocker"]
                ),
                "All %d subsystems remain partial; %d main + %d branch unresolved mechanics and %d branch report gaps are recorded." % (
                    len(sub_audit), len(main_entries), len(branch_items), len(branch_gaps)
                ),
                "No console run exists: %d PASS / %d PENDING hardware gates, %d preconditions PENDING, %d device-evaluator subsystems PENDING." % (
                    sum(1 for g in hw["gates"] if g.get("status") == "PASS"),
                    sum(1 for g in hw["gates"] if g.get("status") == "PENDING"),
                    sum(1 for g in hw["preconditions"] if g.get("status") == "PENDING"),
                    sum(1 for d in owner["device_evaluator_subsystems"]["subsystems"] if d.get("status") == "PENDING"),
                ),
                "Post-snapshot v2 release artifacts exist (verified separately in p32_agent19_release_verification.json when --releases-json is supplied), but they are branch-only, unsigned fake PKG/bundle releases and do not merge to main or close console/runtime gates.",
            ],
        },
        "limitations": [
            "This audit verifies register source equivalence, exact path:line provenance, citations and branch facts; it does not re-run gameplay/UI/audio/video parity harnesses (agent-30 helper audit covers parity provenance).",
            "P77/wave-5 gate checks here compare committed baseline JSONs; the report records independent local re-runs with identical SHA-256 outputs.",
            "Legacy q08 gap-tag overlap is non-exclusive and is not an alternative primary subsystem count.",
        ],
    }

    index = {
        "schema": SCHEMA_INDEX,
        "task": TASK,
        "agent": AGENT,
        "role": "helper",
        "source_register": {
            "ref": owner_ref,
            "commit": owner_sha,
            "path": "analysis/release_gaps_wave5.json",
            "bytes": len(owner_raw),
            "sha256": sha256_bytes(owner_raw),
        },
        "base_main": main_sha,
        "scope": "All 927 remaining_items from the owner wave-5 register, grouped by owner-assigned subsystem, with exact path:line, source, rule/severity or mechanic id. p77 legacy gap tags are included for cross-reference.",
        "counts": {
            "total": len(ri),
            "by_source": by_source,
            "by_subsystem": by_sub,
            "p77_severity": dict(sorted(collections.Counter(x["severity"] for x in p77_items).items())),
            "p77_rules": dict(sorted(collections.Counter(x["rule"] for x in p77_items).items())),
            "gate_rules": dict(sorted(collections.Counter(x["rule"] for x in gate_items).items())),
        },
        "subsystems": index_subsystems,
    }
    return audit, index, owner, checks, branch_facts


def verify_releases(git: Git, args: argparse.Namespace, owner: Dict[str, Any]) -> Dict[str, Any]:
    api = json.loads(Path(args.releases_json).read_text(encoding="utf-8"))
    checks: List[Dict[str, Any]] = []
    if isinstance(api, dict):
        api = [api]
    by_tag = {r.get("tag_name"): r for r in api}
    checks.append({"id": "REL-API-IS-LIST", "ok": isinstance(api, list) and len(api) >= 6, "observed": len(api)})
    release_rows = []
    for tag in sorted(by_tag):
        r = by_tag[tag]
        assets = r.get("assets", [])
        release_rows.append(
            {
                "tag": tag,
                "id": r.get("id"),
                "draft": r.get("draft"),
                "prerelease": r.get("prerelease"),
                "published_at": r.get("published_at"),
                "target_commitish": r.get("target_commitish"),
                "asset_count": len(assets),
                "total_bytes": sum(a.get("size", 0) for a in assets),
                "all_uploaded_with_sha256": all(
                    a.get("state") == "uploaded" and str(a.get("digest", "")).startswith("sha256:") for a in assets
                ),
            }
        )
    v2_verified: Dict[str, Any] = {}
    for tag, exp in EXPECTED_V2_RELEASES.items():
        r = by_tag.get(tag)
        if not r:
            checks.append({"id": "REL-%s-PRESENT" % tag, "ok": False, "observed": "absent"})
            continue
        assets = r.get("assets", [])
        amap = {a.get("name"): a for a in assets}
        tag_checks: List[Dict[str, Any]] = []
        def rcheck(cid: str, observed: Any, expected: Any) -> None:
            tag_checks.append({"id": cid, "ok": observed == expected, "observed": observed, "expected": expected})
        rcheck("id", r.get("id"), exp["id"])
        rcheck("published_at", r.get("published_at"), exp["published_at"])
        rcheck("draft", r.get("draft"), False)
        rcheck("prerelease", r.get("prerelease"), True)
        rcheck("target_commitish", r.get("target_commitish"), exp["target_commit"])
        rcheck("asset_count", len(assets), exp["asset_count"])
        rcheck("total_bytes", sum(a.get("size", 0) for a in assets), exp["total_bytes"])
        rcheck("all_uploaded_and_digest", all(a.get("state") == "uploaded" and str(a.get("digest", "")).startswith("sha256:") for a in assets), True)
        asset_checks = []
        for name, (size, digest) in sorted(exp["assets"].items()):
            a = amap.get(name)
            obs = None if a is None else {"size": a.get("size"), "digest": a.get("digest"), "state": a.get("state")}
            ok = bool(a and a.get("size") == size and a.get("digest") == "sha256:" + digest and a.get("state") == "uploaded")
            asset_checks.append({"name": name, "ok": ok, "observed": obs, "expected": {"size": size, "digest": "sha256:" + digest, "state": "uploaded"}})
        all_ok = all(c["ok"] for c in tag_checks) and all(c["ok"] for c in asset_checks)
        v2_verified[tag] = {
            "ok": all_ok,
            "checks": tag_checks,
            "asset_checks": asset_checks,
            "expected_target_commit": exp["target_commit"],
            "published_before_owner_generated_utc": exp["published_at"] <= owner.get("generated_utc", ""),
            "published_before_owner_snapshot_utc": exp["published_at"] <= owner.get("snapshot", {}).get("captured_utc", ""),
        }
        checks.append({"id": "REL-%s-VERIFIED" % tag, "ok": all_ok, "observed": {"assets": len(assets), "bytes": sum(a.get("size", 0) for a in assets), "published_at": r.get("published_at")}, "expected": {"assets": exp["asset_count"], "bytes": exp["total_bytes"], "published_at": exp["published_at"]}})

    # p30 report and committed bundle-v2 metadata
    p30_fact: Dict[str, Any] = {"ref": args.p30_ref}
    p30_raw = git.raw(args.p30_ref, "reports/tasks/p30.md")
    if p30_raw is None:
        checks.append({"id": "P30-REPORT-EXISTS", "ok": False, "observed": "missing"})
    else:
        p30_commit = git.rev(args.p30_ref)
        p30_fact.update(
            {
                "commit": p30_commit,
                "report_path": "reports/tasks/p30.md",
                "report_bytes": len(p30_raw),
                "report_sha256": sha256_bytes(p30_raw),
            }
        )
        checks.append({"id": "P30-REPORT-EXISTS", "ok": True, "observed": {"commit": p30_commit, "bytes": len(p30_raw), "sha256": sha256_bytes(p30_raw)}})
        # signed report commit exists on branch and build commit is an ancestor
        code_build, _, _ = git.try_run("merge-base", "--is-ancestor", P30_BUILD_COMMIT, args.p30_ref)
        code_report, _, _ = git.try_run("merge-base", "--is-ancestor", P30_REPORT_COMMIT, args.p30_ref)
        checks.append({"id": "P30-BUILD-COMMIT-ANCESTOR", "ok": code_build == 0, "observed": P30_BUILD_COMMIT, "expected": "ancestor of " + args.p30_ref})
        checks.append({"id": "P30-REPORT-COMMIT-ANCESTOR", "ok": code_report == 0, "observed": P30_REPORT_COMMIT, "expected": "ancestor of " + args.p30_ref})
    artifact_checks = []
    for path, (size, digest) in sorted(P30_BUNDLE_V2_ARTIFACTS.items()):
        raw = git.raw(P30_BUILD_COMMIT, path)
        obs = None if raw is None else {"bytes": len(raw), "sha256": sha256_bytes(raw)}
        ok = raw is not None and len(raw) == size and sha256_bytes(raw) == digest
        artifact_checks.append({"path": path, "ok": ok, "observed": obs, "expected": {"bytes": size, "sha256": digest}})
    checks.append({"id": "P30-BUNDLE-V2-ARTIFACTS", "ok": all(a["ok"] for a in artifact_checks), "observed": sum(1 for a in artifact_checks if a["ok"]), "expected": len(artifact_checks)})

    stale_v2 = [
        tag for tag, exp in EXPECTED_V2_RELEASES.items()
        if exp["published_at"] <= owner.get("generated_utc", "")
    ]
    before_snapshot = [
        tag for tag, exp in EXPECTED_V2_RELEASES.items()
        if exp["published_at"] <= owner.get("snapshot", {}).get("captured_utc", "")
    ]
    checks.append(
        {
            "id": "REL-OWNER-NO-V2-CLAIM-STALE",
            "ok": len(stale_v2) == 2 and before_snapshot == ["ps4-fake-pkg-v2.0"],
            "observed": {"published_before_owner_generated": stale_v2, "published_before_owner_snapshot": before_snapshot},
            "expected": {"published_before_owner_generated": sorted(EXPECTED_V2_RELEASES), "published_before_owner_snapshot": ["ps4-fake-pkg-v2.0"]},
        }
    )

    # --- v2 composition: ELF is p21 GNM-ON; p29 device-marker wiring not packaged
    def tree_files(ref: str) -> List[str]:
        return git.run("ls-tree", "-r", "--name-only", ref).decode("utf-8", "replace").splitlines()

    def file_text(ref: str, path: str) -> str:
        raw = git.raw(ref, path)
        return "" if raw is None else raw.decode("utf-8", "replace")

    p21_commit = git.rev(args.p21_ref)
    p29_commit = git.rev(args.p29_ref)
    p21_tree = tree_files(args.p21_ref)
    p29_tree = tree_files(args.p29_ref)
    p21_device_files = sorted(p for p in p21_tree if "device_marker" in p)
    p29_device_files = sorted(p for p in p29_tree if "device_marker" in p)
    p21_entry = file_text(args.p21_ref, "src/ps4_app/ps4_entry.cpp")
    p21_ports = file_text(args.p21_ref, "src/ps4_app/ps4_runtime_ports.cpp")
    p29_entry = file_text(args.p29_ref, "src/ps4_app/ps4_entry.cpp")
    p29_ports = file_text(args.p29_ref, "src/ps4_app/ps4_runtime_ports.cpp")
    p29_markers_cpp = file_text(args.p29_ref, "src/ps4_app/device_markers.cpp")
    p29_markers_h = file_text(args.p29_ref, "src/ps4_app/device_markers.h")
    p29_report = file_text(args.p29_ref, "reports/tasks/p29.md")
    p30_report = file_text(args.p30_ref, "reports/tasks/p30.md") if p30_raw is not None else ""
    p29_ok = (
        p29_device_files
        == [
            "src/ps4_app/device_markers.cpp",
            "src/ps4_app/device_markers.h",
            "tests/ps4_app/test_device_markers.cpp",
        ]
        and '#include "ps4_app/device_markers.h"' in p29_entry
        and '#include "ps4_app/device_markers.h"' in p29_ports
        and "format_audio_marker" in p29_markers_cpp
        and "format_video_marker" in p29_markers_cpp
        and "format_saves_marker" in p29_markers_cpp
        and "format_cleanup_marker" in p29_markers_cpp
    )
    p21_ok = not p21_device_files and "device_markers" not in p21_entry and "device_markers" not in p21_ports

    build_info_fact: Dict[str, Any] = {"path": "ps4-fake-pkg-v2.0/build-info.txt", "supplied": False}
    if getattr(args, "p30_build_info", None):
        raw = Path(args.p30_build_info).read_bytes()
        sha = sha256_bytes(raw)
        parsed: Dict[str, str] = {}
        for line in raw.decode("utf-8", "replace").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                parsed[k.strip()] = v.strip()
        api_asset = None
        for a in by_tag.get("ps4-fake-pkg-v2.0", {}).get("assets", []):
            if a.get("name") == "build-info.txt":
                api_asset = a
                break
        expected_sha = "be70f050a2b2e36d831d43dc3ab23559642fb3327057abe48584dd5db5fd793c"
        api_digest_ok = bool(api_asset and api_asset.get("digest") == "sha256:" + expected_sha and api_asset.get("size") == len(raw))
        elf_ok = (
            parsed.get("elf_sha256") == "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
            and parsed.get("elf_bytes") == "4212768"
            and parsed.get("eboot_sha256") == "b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f"
            and parsed.get("render_ps4_gnm") == "ON"
            and "p21_runtime_out" in parsed.get("shader_dir", "")
            and parsed.get("bundle_reference_label") == "bundle-uniform720-v2"
        )
        build_info_fact.update(
            {
                "supplied": True,
                "bytes": len(raw),
                "sha256": sha,
                "api_digest_matches": api_digest_ok,
                "parsed_selected": {k: parsed.get(k) for k in ("elf_sha256", "elf_bytes", "eboot_sha256", "render_ps4_gnm", "shader_dir", "bundle_reference_label", "pkg_sha256", "pkg_bytes", "pkg_validate_ok_checks", "pkg_validate_fail_checks", "pkg_extract_checked_files", "pkg_extract_matched_files")},
                "elf_is_p21_gnm_on": elf_ok,
            }
        )
        checks.append(
            {
                "id": "P30-BUILD-INFO-P21-ELF",
                "ok": api_digest_ok and elf_ok,
                "observed": {"sha256": sha, "api_digest_ok": api_digest_ok, "elf_sha256": parsed.get("elf_sha256"), "render_ps4_gnm": parsed.get("render_ps4_gnm"), "shader_dir": parsed.get("shader_dir")},
                "expected": {"sha256": expected_sha, "elf_sha256": "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c", "render_ps4_gnm": "ON"},
            }
        )

    checks.append({"id": "P29-DEVICE-MARKERS-BRANCH", "ok": p29_ok, "observed": {"commit": p29_commit, "device_marker_files": p29_device_files, "entry_includes_header": '#include "ps4_app/device_markers.h"' in p29_entry, "ports_includes_header": '#include "ps4_app/device_markers.h"' in p29_ports}, "expected": {"device_marker_files": ["src/ps4_app/device_markers.cpp", "src/ps4_app/device_markers.h", "tests/ps4_app/test_device_markers.cpp"]}})
    checks.append({"id": "P21-NO-DEVICE-MARKERS", "ok": p21_ok, "observed": {"commit": p21_commit, "device_marker_files": p21_device_files, "entry_mentions_markers": "device_markers" in p21_entry, "ports_mentions_markers": "device_markers" in p21_ports}, "expected": {"device_marker_files": []}})
    p29_pending_ok = "PENDING" in p29_report and "console PASS" in p29_report
    checks.append({"id": "P29-CONSOLE-PENDING-REPORT", "ok": p29_pending_ok, "observed": {"report_bytes": len(p29_report), "mentions_pending": "PENDING" in p29_report, "disclaims_console_pass": "console PASS" in p29_report}, "expected": {"mentions_pending": True, "disclaims_console_pass": True}})
    p30_notes_ok = "origin/agent-18/p29" in p30_report and "v2.1" in p30_report and "no console PASS" in p30_report
    checks.append({"id": "P30-REPORT-NOTES-NO-P29", "ok": p30_notes_ok, "observed": {"mentions_p29": "origin/agent-18/p29" in p30_report, "mentions_v2_1": "v2.1" in p30_report, "disclaims_console_pass": "no console PASS" in p30_report}, "expected": {"mentions_p29": True, "mentions_v2_1": True, "disclaims_console_pass": True}})
    composition = {
        "p21_ref": args.p21_ref,
        "p21_commit": p21_commit,
        "p21_device_marker_files": p21_device_files,
        "p21_sources_mention_device_markers": "device_markers" in p21_entry or "device_markers" in p21_ports,
        "p29_ref": args.p29_ref,
        "p29_commit": p29_commit,
        "p29_device_marker_files": p29_device_files,
        "p29_wiring_verified": p29_ok,
        "p30_build_info": build_info_fact,
        "p29_console_status": "PENDING",
        "conclusion": "v2 release ELF is the p21 GNM-ON build (sha256 796913c1...); p29 device-marker wiring (3 files, wired in ps4_entry/ps4_runtime_ports) exists only on unmerged origin/agent-18/p29 @ %s and is NOT in the published v2 package. A v2.1 repack after p29/p28 merge is required; console status remains PENDING." % p29_commit[:12],
    }
    checks.append({"id": "V2-COMPOSITION-EXCLUDES-P29", "ok": p29_ok and p21_ok and (not build_info_fact["supplied"] or build_info_fact.get("elf_is_p21_gnm_on")), "observed": {"p29_markers": len(p29_device_files), "p21_markers": len(p21_device_files), "build_info_checked": build_info_fact["supplied"]}})

    # remote tag refs (optional network step; failures are recorded, not hidden)
    tag_refs: Dict[str, Any] = {}
    try:
        out = git.run("ls-remote", "--tags", "origin", "refs/tags/ps4-fake-pkg-v2.0", "refs/tags/bundle-uniform720-v2", timeout=60).decode("utf-8", "replace")
        for line in out.splitlines():
            if "\t" in line:
                sha, ref = line.split("\t", 1)
                tag_refs[ref.replace("refs/tags/", "")] = sha
        for tag, exp in EXPECTED_V2_RELEASES.items():
            checks.append({"id": "TAG-%s-REF" % tag, "ok": tag_refs.get(tag) == exp["target_commit"], "observed": tag_refs.get(tag), "expected": exp["target_commit"]})
    except Exception as exc:  # pragma: no cover - network optional
        tag_refs = {"error": str(exc)}
        checks.append({"id": "TAG-REFS-CHECK", "ok": False, "observed": tag_refs})

    return {
        "schema": SCHEMA_RELEASES,
        "task": TASK,
        "agent": AGENT,
        "role": "helper",
        "source": "GitHub Releases API /repos/aminegold2011-crypto/drunken-goddess-ps4/releases (saved locally; no token stored)",
        "observed_releases": release_rows,
        "v2_releases_verified": v2_verified,
        "p30_branch": p30_fact,
        "p30_bundle_v2_artifacts": artifact_checks,
        "p29_v2_composition": composition,
        "remote_tag_refs": tag_refs,
        "owner_register_stale_claims": {
            "register_release_verdict_reasons": owner.get("release_verdict", {}).get("reasons"),
            "claim_w5_reject_06": next((x for x in owner.get("rejected_inflated_claims", []) if x.get("id") == "W5-REJECT-06"), None),
            "claim_w5_reject_01": next((x for x in owner.get("rejected_inflated_claims", []) if x.get("id") == "W5-REJECT-01"), None),
            "observed_correction": "p30 delivered reports/tasks/p30.md at 75e58829 and published ps4-fake-pkg-v2.0 (2026-12-30T14:24:03Z) and bundle-uniform720-v2 (2026-12-30T14:44:14Z) targeting 744040a6; both releases are uploaded and digest-verified. The overall NOT_RELEASE_READY verdict is unchanged because wave-5 is still unmerged on main, gate/p77 blockers remain, fake PKG is unsigned/unbooted, and all 12 hardware gates are PENDING.",
        },
        "checks": checks,
        "checks_summary": {"total": len(checks), "passed": sum(1 for c in checks if c["ok"]), "failed": sum(1 for c in checks if not c["ok"])},
    }


def load_board(args: argparse.Namespace) -> Optional[Dict[str, Any]]:
    if not args.board_json:
        return None
    raw = json.loads(Path(args.board_json).read_text(encoding="utf-8"))
    tasks = raw.get("tasks", [])
    wave5 = {}
    for t in tasks:
        tid = t.get("id", "")
        if re.match(r"^p\d\d$", tid) and 1 <= int(tid[1:]) <= 85:
            wave5[tid] = {
                "state": t.get("state"),
                "branch": t.get("branch"),
                "note": (t.get("note") or "")[:240],
            }
    return {
        "counts": raw.get("counts"),
        "wave5_task_count": len(wave5),
        "wave5_states": dict(sorted(collections.Counter(v["state"] for v in wave5.values()).items())),
        "non_done_wave5": {k: v for k, v in sorted(wave5.items()) if v["state"] != "done"},
        "tasks": dict(sorted(wave5.items())),
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--main-ref", default="origin/main")
    ap.add_argument("--owner-ref", default="origin/agent-51/p32")
    ap.add_argument("--p30-ref", default="origin/agent-4/p30")
    ap.add_argument("--p77-ref", default="origin/agent-9/p77")
    ap.add_argument("--gate-ref", default="origin/agent-2/p85")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--board-json", default=None, help="optional local `fleet-board.py list --json` output")
    ap.add_argument("--releases-json", default=None, help="optional local GitHub Releases API JSON response")
    ap.add_argument("--p77-rerun-json", default=None, help="optional local clean-main rerun of tools/qa/placeholder_scan.py")
    ap.add_argument("--gate-rerun-json", default=None, help="optional local clean-main rerun of tools/ci/check_wave5_no_placeholders.py")
    ap.add_argument("--p29-ref", default="origin/agent-18/p29")
    ap.add_argument("--p21-ref", default="origin/agent-4/p21")
    ap.add_argument("--p30-build-info", default=None, help="optional downloaded ps4-fake-pkg-v2.0 build-info.txt")
    args = ap.parse_args()

    root = Path(args.repo_root).resolve()
    out_dir = Path(args.out_dir) if args.out_dir else root / "analysis" / "release"
    out_dir.mkdir(parents=True, exist_ok=True)
    git = Git(root)

    audit, index, owner, checks, _ = verify_register(git, args)
    board = load_board(args)
    if board is not None:
        audit["live_board_snapshot"] = board
    if args.p30_ref:
        p30_raw = git.raw(args.p30_ref, "reports/tasks/p30.md")
        audit["p30_post_snapshot_observation"] = {
            "ref": args.p30_ref,
            "commit": git.rev(args.p30_ref),
            "report_exists": p30_raw is not None,
            "report_bytes": len(p30_raw) if p30_raw is not None else None,
            "report_sha256": sha256_bytes(p30_raw) if p30_raw is not None else None,
            "note": "Owner register snapshot saw p30 at 744040a6 without a report; report landed at 75e58829 (2026-12-30T14:56:02Z) and is audited in release verification.",
        }

    release_verification = None
    if args.releases_json:
        release_verification = verify_releases(git, args, owner)
        audit["release_verification"] = {
            "file": "analysis/release/p32_agent19_release_verification.json",
            "checks_summary": release_verification["checks_summary"],
            "v2_release_tags": sorted(release_verification["v2_releases_verified"]),
            "all_v2_verified": all(v["ok"] for v in release_verification["v2_releases_verified"].values()) and all(
                c["ok"] for c in release_verification["checks"] if c["id"].startswith("TAG-") and "REF" in c["id"]
            ),
            "owner_release_claim_status": "STALE_AFTER_P30_DELIVERY",
            "p29_v2_composition": release_verification["p29_v2_composition"]["conclusion"],
            "p29_v2_composition_verified": all(
                c["ok"] for c in release_verification["checks"] if c["id"] in ("P29-DEVICE-MARKERS-BRANCH", "P21-NO-DEVICE-MARKERS", "P29-CONSOLE-PENDING-REPORT", "P30-REPORT-NOTES-NO-P29", "V2-COMPOSITION-EXCLUDES-P29")
            ),
        }

    (out_dir / "p32_agent19_subsystem_audit.json").write_bytes(json_bytes(audit))
    (out_dir / "p32_agent19_subsystem_gap_index.json").write_bytes(json_bytes(index))
    if release_verification is not None:
        (out_dir / "p32_agent19_release_verification.json").write_bytes(json_bytes(release_verification))

    summary = audit["checks_summary"]
    print("p32 agent-19 subsystem audit: %d/%d checks passed" % (summary["passed"], summary["total"]))
    if summary["failed"]:
        for c in checks:
            if not c["ok"]:
                print("  FAILED %s observed=%r expected=%r" % (c["id"], c.get("observed"), c.get("expected")))
    print("  p77 exact: %s / gate exact: %s / main unresolved: %s / branch unresolved: %s" % (
        audit["source_equivalence"]["p77"]["missing"] == 0 and audit["source_equivalence"]["p77"]["field_mismatches"] == 0,
        audit["source_equivalence"]["wave5_gate"]["missing"] == 0,
        audit["source_equivalence"]["main_unresolved"]["owner_items"],
        audit["source_equivalence"]["branch_unresolved"]["owner_items"],
    ))
    cv = audit["citation_verification"]
    print("  citations: %d total, %d resolved path:line, %d matched current tip, %d stale (p36 snapshot matched)" % (
        cv["total"], cv["path_line_resolved"], cv["quote_matched_current_tip_total"], cv["quote_stale_on_current_tip"]
    ))
    print("  subsystems: %d; gap index items: %d" % (len(audit["subsystems"]), index["counts"]["total"]))
    if release_verification:
        rs = release_verification["checks_summary"]
        print("  release verification: %d/%d checks passed; v2 tags verified: %s" % (rs["passed"], rs["total"], sorted(release_verification["v2_releases_verified"])))
        comp = release_verification["p29_v2_composition"]
        print("  p29/p21 composition: p21 markers=%d p29 markers=%d p29_wired=%s build_info_checked=%s" % (
            len(comp["p21_device_marker_files"]), len(comp["p29_device_marker_files"]), comp["p29_wiring_verified"], comp["p30_build_info"].get("supplied")
        ))
    return 0 if summary["failed"] == 0 and (release_verification is None or release_verification["checks_summary"]["failed"] == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
