#!/usr/bin/env python3
"""fix12 final-integration pin audit.

The fix12 final integration merges fix12a..fix12e and regenerates the r15 /
p20 golden pins ONCE on the final tree.  The c73d1677 early-integration merge
showed how easy it is to leave stale pins behind in places ``ctest`` does not
cover: committed trace/golden files, python parity tools/tests, evidence JSON
and docs (6 of 201 ctest targets failed, and ``p20_trace_tool.py
check-golden`` + ``p20_agent47_scoring_flow_audit.py`` failed on top).

This audit closes that gap:

  1. With ``--bin-dir`` (built tree), derive the authoritative values by
     running the real binaries:
       dg_gameplay_session_trace full_round
       dg_gameplay_session_trace full_round --seed 12345
       dg_playthrough --repo-root <root> ...  (twice, determinism)
     and compare them byte-for-byte with the committed
     ``analysis/gameplay/r15_full_round_trace.txt`` and
     ``analysis/parity/p20_full_playthrough.trace.jsonl``.
  2. With ``--skip-run`` (no build), derive the expected values from the
     committed artifacts (trace footer / tail + golden + evidence JSON) and
     use the a47 audit tool constants for the seed-12345 values.
  3. Validate ``p20_trace_golden.json`` and
     ``p20_agent21_reference_flow_evidence.json`` against the committed trace
     and r15 values (trace bytes/sha256/records/record_counts/runs/bar_round).
  4. Check every committed pin site via explicit regexes:
       tests/gameplay/test_main_game_session_scenario.cpp
       tests/gameplay/test_story_script_runner.cpp
       tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp
       tests/ps4_app/test_runtime_engine.cpp
       tests/ps4_app/test_runtime_real_flow.cpp
       tests/playthrough/test_playthrough.cpp
       tests/playthrough/CMakeLists.txt
       tools/parity/p20_agent47_scoring_flow_audit.py
       tests/parity/test_p20_agent47_scoring_flow_audit.py
       tests/parity/test_p20_agent21_reference_flow.py
       tools/parity/p20_agent21_reference_flow/run_reference_flow.py
       docs/gameplay/session_controller.md
       docs/parity_playthrough.md
  5. Scan tests/, tools/ and analysis/parity/*.json for active (non-comment,
     pin-like) occurrences of historical trace hashes that are not one of the
     derived values.  Historical hashes in comments/docstrings/docs prose are
     reported as narrative mentions, not failures.

Exit code 0 iff every non-skipped check passes.

Usage::

    python tools/parity/fix12_final_pin_audit.py --repo-root . \
        --bin-dir build/bin [--work-dir DIR] [--json] [--out FILE]
    python tools/parity/fix12_final_pin_audit.py --repo-root . --skip-run
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

SCHEMA = "dg-fix12-pin-audit-v1"

R15_REL = "analysis/gameplay/r15_full_round_trace.txt"
P20_REL = "analysis/parity/p20_full_playthrough.trace.jsonl"
GOLDEN_REL = "analysis/parity/p20_trace_golden.json"
A21_EVIDENCE_REL = "analysis/parity/p20_agent21_reference_flow_evidence.json"
A21_EVIDENCE_SHA_REL = "analysis/parity/p20_agent21_reference_flow_evidence.json"

R15_TOOL_PY = "tools/parity/p20_agent47_scoring_flow_audit.py"

# Historical trace / golden hashes seen on pre-final fix12 branches.  Anything
# here that is not one of the derived current values and appears in an active
# pin-like line is a stale pin.
HISTORICAL_HASHES = {
    # r15 session trace hashes
    "aa251774ca587d40",  # pre-a13 568 entries
    "59cf0e5d7ee1cf6e",  # a13 576 entries
    "571eb369dfbe3c52",  # a18 F5 589 entries / a57 R3
    "0d71289b94f44938",  # a57 R3 seed 12345
    "3a80607ffc002bcb",  # a20 r2 pre-F3/F4 576/32
    "4e4b5d9d06901372",  # a20 r2 seed 12345
    "d4693f732f73531a",  # a57 R3 + a20 F1/F2 union 597/153
    "d0bde3b8aeb579cc",  # F1/F2 union seed 12345
    "a6ce4727d645f155",  # a10 superset (fix03 etc.)
    "581e1b878bc2cfbb",  # a10 superset seed 12345
    "4f1f61627e6647aa",  # a2 F1/F2 candidate
    "33757f4f2ab19a07",  # a2 candidate seed 12345
    "c98f26a4ad3313af",  # a9 saved-progress candidate
    "703b4651f574a8a0",  # a13 seed before a18
    "11582cb9482299e1",  # pre-a13 seed
    # p20 playthrough trace sha256
    "b4422c30a78f493ab985f260ba1e7420dd216bd249787661c225c0e9d9d0e7dc",  # a20 r2 748 rec
    "1f0bf01b7fbc39bfd44ece7d404c380e2380e86ae2c3cc48d3d27862476c3db6",  # a57 R3 762 rec
    "a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7",  # F1/F2 union 769 rec
    "f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12",  # a10 superset 769 rec
    "81f186e9",  # a2 candidate prefix
}

P20_RESULT_RE = re.compile(
    r"ok=(\d+)\s+records=(\d+)\s+body_records=(\d+)\s+final_tick=(\d+)"
    r"\s+final_screen=(\S+)\s+sha256=([0-9a-f]{64})"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


class Report:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def check(self, cid: str, ok: bool, detail: str, *, skipped: bool = False) -> None:
        self.checks.append(
            {"id": cid, "ok": bool(ok), "skipped": bool(skipped), "detail": detail}
        )

    @property
    def pass_count(self) -> int:
        return sum(1 for c in self.checks if c["ok"] and not c["skipped"])

    @property
    def fail_count(self) -> int:
        return sum(1 for c in self.checks if not c["ok"] and not c["skipped"])

    @property
    def skip_count(self) -> int:
        return sum(1 for c in self.checks if c["skipped"])

    @property
    def passed(self) -> bool:
        return self.fail_count == 0


def parse_r15_text(text: str) -> dict:
    """Parse the r15 full-round trace text (header + numbered entries + footer)."""
    lines = text.splitlines()
    entries = []
    ticks = None
    trace_hash = None
    states: list[str] = []
    footer_counts: dict[str, int] = {}
    for line in lines:
        if re.match(r"^\d+\|", line):
            entries.append(line)
            continue
        m = re.match(r"^ticks=(\d+)$", line)
        if m:
            ticks = int(m.group(1))
            footer_counts["ticks"] = footer_counts.get("ticks", 0) + 1
            continue
        m = re.match(r"^hash=([0-9a-f]{16})$", line)
        if m:
            trace_hash = m.group(1)
            footer_counts["hash"] = footer_counts.get("hash", 0) + 1
            continue
        m = re.match(r"^states=(.*)$", line)
        if m:
            states = [s for s in m.group(1).split(",") if s]
            footer_counts["states"] = footer_counts.get("states", 0) + 1
    sequence_ok = True
    last_tick = None
    for i, line in enumerate(entries):
        parts = line.split("|")
        try:
            seq = int(parts[0])
            tick = int(parts[1])
        except (ValueError, IndexError):
            sequence_ok = False
            break
        if seq != i + 1:
            sequence_ok = False
        last_tick = tick
    return {
        "entries": len(entries),
        "ticks": ticks,
        "hash": trace_hash,
        "states": states,
        "sequence_ok": sequence_ok,
        "last_tick": last_tick,
        "footer_counts": footer_counts,
    }


def parse_p20_trace_bytes(data: bytes) -> dict:
    """Parse a p20 trace JSONL byte string."""
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()
    recs: list[dict] = []
    for i, line in enumerate(lines):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            return {"error": f"line {i + 1}: {exc}"}
        if not isinstance(rec, dict):
            return {"error": f"line {i + 1}: not a JSON object"}
        recs.append(rec)
    counts = Counter(str(r.get("type", "")) for r in recs)
    header = recs[0] if recs else {}
    summary = recs[-1] if recs else {}
    counters = summary.get("counters", {})
    if not isinstance(counters, dict):
        counters = {}
    return {
        "error": None,
        "records": len(recs),
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "body_records": len(recs) - 2,
        "record_counts": dict(sorted(counts.items())),
        "header_type": header.get("type"),
        "summary_type": summary.get("type"),
        "summary_result": summary.get("result"),
        "final_screen": summary.get("final_screen"),
        "summary_tick": summary.get("tick"),
        "counters": counters,
    }


def parse_p20_cli(stdout: str) -> dict | None:
    for line in reversed(stdout.splitlines()):
        m = P20_RESULT_RE.search(line.strip())
        if m:
            return {
                "ok": int(m.group(1)),
                "records": int(m.group(2)),
                "body_records": int(m.group(3)),
                "final_tick": int(m.group(4)),
                "final_screen": m.group(5),
                "sha256": m.group(6),
            }
    return None


def find_bin(bin_dir: Path, name: str) -> Path | None:
    for cand in (bin_dir / f"{name}.exe", bin_dir / name):
        if cand.is_file():
            return cand
    return None


def run_cmd(args: list, cwd: Path, timeout: int) -> tuple[int, bytes, bytes]:
    try:
        proc = subprocess.run(
            [str(a) for a in args],
            cwd=str(cwd),
            capture_output=True,
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except Exception as exc:  # pragma: no cover - environment failure path
        return 255, b"", str(exc).encode("utf-8", errors="replace")


def pin_single(
    report: Report,
    cid: str,
    root: Path,
    rel: str,
    pattern: str,
    expected,
    *,
    min_matches: int = 1,
) -> None:
    path = root / rel
    if not path.is_file():
        report.check(cid, False, f"missing file {rel}")
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    matches = list(re.finditer(pattern, text, re.MULTILINE))
    if len(matches) < min_matches:
        report.check(
            cid,
            False,
            f"{rel}: pin pattern matched {len(matches)}x (need >= {min_matches}): {pattern}",
        )
        return
    if expected is None:
        report.check(cid, True, f"{rel}: skipped (no derived value yet)", skipped=True)
        return
    got = [m.group(1) for m in matches]
    exp = str(expected)
    ok = all(g == exp for g in got)
    report.check(cid, ok, f"{rel}: got={got} expected={exp}")


def pin_groups(
    report: Report,
    cid: str,
    root: Path,
    rel: str,
    pattern: str,
    expected_by_group: dict[int, object],
    *,
    min_matches: int = 1,
) -> None:
    path = root / rel
    if not path.is_file():
        report.check(cid, False, f"missing file {rel}")
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    matches = list(re.finditer(pattern, text, re.MULTILINE | re.DOTALL))
    if len(matches) < min_matches:
        report.check(
            cid,
            False,
            f"{rel}: pin pattern matched {len(matches)}x (need >= {min_matches}): {pattern}",
        )
        return
    if any(v is None for v in expected_by_group.values()):
        report.check(cid, True, f"{rel}: skipped (no derived value yet)", skipped=True)
        return
    ok = True
    detail_parts = []
    for gi, exp_val in expected_by_group.items():
        exp = str(exp_val)
        got = [m.group(gi) for m in matches]
        good = all(g == exp for g in got)
        ok = ok and good
        detail_parts.append(f"g{gi}: got={got} expected={exp}")
    report.check(cid, ok, f"{rel}: " + "; ".join(detail_parts))


def pin_contains(
    report: Report,
    cid: str,
    root: Path,
    rel: str,
    tokens: list[str],
) -> None:
    path = root / rel
    if not path.is_file():
        report.check(cid, False, f"missing file {rel}")
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    missing = [t for t in tokens if t not in text]
    report.check(
        cid,
        not missing,
        f"{rel}: missing tokens={missing}" if missing else f"{rel}: all {len(tokens)} tokens present",
    )


def pin_regexes(
    report: Report,
    cid: str,
    root: Path,
    rel: str,
    patterns: list[tuple[str, str]],
) -> None:
    path = root / rel
    if not path.is_file():
        report.check(cid, False, f"missing file {rel}")
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    missing = [f"{label} ({pat})" for label, pat in patterns if not re.search(pat, text)]
    report.check(
        cid,
        not missing,
        f"{rel}: missing pattern-regexes={missing}" if missing else f"{rel}: all {len(patterns)} regex tokens present",
    )


def _is_comment_line(stripped: str) -> bool:
    return (
        stripped.startswith("//")
        or stripped.startswith("#")
        or stripped.startswith("*")
        or stripped.startswith("/*")
    )


def _token_is_pin_like(line: str, token: str) -> bool:
    # Quoted literal, assignment, JSON value, or an explicit check call.
    if f'"{token}"' in line or f"'{token}'" in line:
        return True
    if re.search(rf"[=:]\s*{re.escape(token)}\b", line):
        return True
    if re.search(rf"\b{re.escape(token)}\b", line) and re.search(
        r"\b(CHECK|CHECK_EQ|CHECK_STR|ASSERT|EXPECT|assert|assertEqual|assertIn)\b",
        line,
    ):
        return True
    return False


def scan_stale_tokens(
    report: Report,
    root: Path,
    current_hashes: set[str],
) -> list[str]:
    stale = HISTORICAL_HASHES - current_hashes
    violations: list[str] = []
    narrative: list[str] = []
    evidence_notes: list[str] = []

    def scan(path: Path, *, docs: bool, evidence_json: bool = False) -> None:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        rel = path.relative_to(root).as_posix()
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if _is_comment_line(stripped):
                continue
            for token in stale:
                if token in line:
                    ref = f"{rel}:{lineno}: {token}"
                    if evidence_json:
                        # analysis/parity/*.json are round evidence outputs that
                        # legitimately record earlier-round baselines; report them
                        # for the owner but do not fail the gate on them.
                        evidence_notes.append(ref)
                    elif not docs and _token_is_pin_like(line, token):
                        violations.append(ref)
                    else:
                        narrative.append(ref)

    text_suffixes = {".py", ".cpp", ".cc", ".h", ".hpp", ".txt", ".cmake", ".md", ".ps1", ".sh"}
    for sub in ("tests", "tools"):
        base = root / sub
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix not in text_suffixes and path.name != "CMakeLists.txt":
                continue
            scan(path, docs=False)
    parity_dir = root / "analysis" / "parity"
    if parity_dir.is_dir():
        for path in parity_dir.glob("*.json"):
            scan(path, docs=False, evidence_json=True)
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        for path in docs_dir.rglob("*.md"):
            scan(path, docs=True)

    def _summarize(items: list[str], keep: int = 12) -> str:
        if not items:
            return "none"
        shown = "; ".join(items[:keep])
        if len(items) > keep:
            shown += f"; (+{len(items) - keep} more)"
        return shown

    report.check(
        "stale.active_pins",
        not violations,
        "no active stale hash pins in tests/tools"
        if not violations
        else _summarize(violations, 20),
    )
    report.check(
        "stale.evidence_json_mentions",
        True,
        f"{len(evidence_notes)} historical hash mentions in analysis/parity/*.json evidence "
        f"(round outputs, not test/tool pins): {_summarize(evidence_notes, 8)}",
    )
    report.check(
        "stale.narrative_mentions",
        True,
        f"{len(narrative)} historical hash mentions in comments/prose (not pins): "
        f"{_summarize(narrative, 8)}",
    )
    return violations + narrative + evidence_notes


def audit_repo(
    repo_root: Path,
    *,
    bin_dir: Path | None = None,
    work_dir: Path | None = None,
    skip_run: bool = False,
    timeout: int = 600,
) -> dict:
    repo_root = repo_root.resolve()
    report = Report()

    # ------------------------------------------------------------------ read
    r15_path = repo_root / R15_REL
    p20_path = repo_root / P20_REL
    golden_path = repo_root / GOLDEN_REL
    a21_path = repo_root / A21_EVIDENCE_REL

    r15_raw = r15_path.read_bytes() if r15_path.is_file() else None
    r15_committed = parse_r15_text(r15_raw.decode("utf-8", errors="replace")) if r15_raw is not None else None
    p20_raw = p20_path.read_bytes() if p20_path.is_file() else None
    p20_committed = parse_p20_trace_bytes(p20_raw) if p20_raw is not None else None

    # ------------------------------------------ committed artifact checks
    if r15_raw is None or r15_committed is None:
        report.check("r15.committed.parse", False, f"missing {R15_REL}")
    else:
        rc15 = r15_committed
        ok = (
            rc15["hash"] is not None
            and rc15["ticks"] is not None
            and rc15["entries"] > 0
            and rc15["sequence_ok"]
            and rc15["last_tick"] == rc15["ticks"]
            and len(rc15["states"]) > 0
            and rc15["footer_counts"].get("hash") == 1
            and rc15["footer_counts"].get("ticks") == 1
            and b"\r" not in r15_raw
        )
        report.check(
            "r15.committed.parse",
            ok,
            f"entries={rc15['entries']} ticks={rc15['ticks']} hash={rc15['hash']} "
            f"states={len(rc15['states'])} sequence_ok={rc15['sequence_ok']} "
            f"last_tick={rc15['last_tick']} bytes={len(r15_raw)} "
            f"sha256={sha256_bytes(r15_raw)} lf_only={b'\r' not in r15_raw}",
        )

    if p20_raw is None or p20_committed is None:
        report.check("p20.committed.parse", False, f"missing {P20_REL}")
    else:
        pc = p20_committed
        ok = (
            pc.get("error") is None
            and pc["header_type"] == "header"
            and pc["summary_type"] == "summary"
            and pc["record_counts"].get("header") == 1
            and pc["record_counts"].get("summary") == 1
            and pc["records"] > 2
        )
        report.check(
            "p20.committed.parse",
            ok,
            f"error={pc.get('error')} records={pc['records']} body={pc['body_records']} "
            f"bytes={pc['bytes']} sha256={pc['sha256']} counts={pc['record_counts']} "
            f"final_screen={pc.get('final_screen')}",
        )

    # --------------------------------------------------------- binary runs
    derived: dict = {}
    run_mode = not skip_run
    binaries = (None, None)
    if run_mode:
        if bin_dir is None:
            for cand in (
                repo_root / "build" / "bin",
                repo_root / "build" / "bin" / "Release",
                repo_root / "build",
            ):
                if cand.is_dir():
                    bin_dir = cand
                    break
        trace_exe = find_bin(bin_dir, "dg_gameplay_session_trace") if bin_dir else None
        play_exe = find_bin(bin_dir, "dg_playthrough") if bin_dir else None
        binaries = (trace_exe, play_exe)
        present = trace_exe is not None and play_exe is not None
        report.check(
            "runs.binaries",
            present,
            f"bin_dir={bin_dir} trace={trace_exe} playthrough={play_exe}",
        )
        if present:
            rc, out, err = run_cmd([trace_exe, "full_round"], repo_root, timeout)
            text = out.decode("utf-8", errors="replace")
            parsed = parse_r15_text(text)
            ok = rc == 0 and parsed["hash"] is not None and parsed["ticks"] is not None and parsed["entries"] > 0
            report.check(
                "r15.run.full",
                ok,
                f"rc={rc} entries={parsed['entries']} ticks={parsed['ticks']} hash={parsed['hash']} "
                f"bytes={len(out)} stderr={err.decode('utf-8', errors='replace')[:160]!r}",
            )
            if r15_raw is not None:
                actual_norm = normalize_lf(out).rstrip(b"\r\n")
                commit_norm = normalize_lf(r15_raw).rstrip(b"\r\n")
                content_ok = actual_norm == commit_norm
                report.check(
                    "r15.committed.content",
                    content_ok,
                    f"actual_lf_trim_bytes={len(actual_norm)} actual_lf_trim_sha256={sha256_bytes(actual_norm)} "
                    f"committed_bytes={len(r15_raw)} committed_sha256={sha256_bytes(r15_raw)}",
                )
            derived["r15_full"] = parsed

            rc, out, err = run_cmd(
                [trace_exe, "full_round", "--seed", "12345"], repo_root, timeout
            )
            text = out.decode("utf-8", errors="replace")
            parsed_seed = parse_r15_text(text)
            ok = (
                rc == 0
                and parsed_seed["hash"] is not None
                and parsed_seed["ticks"] is not None
                and parsed_seed["entries"] > 0
            )
            report.check(
                "r15.run.seed12345",
                ok,
                f"rc={rc} entries={parsed_seed['entries']} ticks={parsed_seed['ticks']} "
                f"hash={parsed_seed['hash']} stderr={err.decode('utf-8', errors='replace')[:160]!r}",
            )
            derived["r15_seed12345"] = parsed_seed

            if work_dir is None:
                work_dir = Path(tempfile.mkdtemp(prefix="fix12_pin_audit_"))
            else:
                work_dir = Path(work_dir)
                work_dir.mkdir(parents=True, exist_ok=True)
            p20_runs = []
            for run_idx in (1, 2):
                out_dir = work_dir / f"p20_run{run_idx}"
                out_dir.mkdir(parents=True, exist_ok=True)
                trace_out = out_dir / "trace.jsonl"
                summary_out = out_dir / "summary.json"
                rc, out, err = run_cmd(
                    [
                        play_exe,
                        "--repo-root", repo_root,
                        "--out", out_dir,
                        "--trace", trace_out,
                        "--summary", summary_out,
                    ],
                    repo_root,
                    timeout,
                )
                text = out.decode("utf-8", errors="replace")
                parsed_cli = parse_p20_cli(text)
                trace_bytes = trace_out.read_bytes() if trace_out.is_file() else None
                p20_runs.append(
                    {
                        "rc": rc,
                        "cli": parsed_cli,
                        "trace_bytes": trace_bytes,
                        "stderr": err.decode("utf-8", errors="replace")[:200],
                    }
                )
            r1, r2 = p20_runs
            cli1, cli2 = r1["cli"], r2["cli"]
            ok1 = (
                r1["rc"] == 0
                and cli1 is not None
                and cli1["ok"] == 1
                and r1["trace_bytes"] is not None
                and cli1["sha256"] == sha256_bytes(r1["trace_bytes"])
                and cli1["records"] == len(r1["trace_bytes"].splitlines())
                and cli1["body_records"] == cli1["records"] - 2
            )
            report.check(
                "p20.run",
                ok1,
                f"run1 rc={r1['rc']} cli={cli1} trace_bytes={len(r1['trace_bytes']) if r1['trace_bytes'] is not None else None} "
                f"stderr={r1['stderr']!r}",
            )
            det = (
                r1["trace_bytes"] is not None
                and r2["trace_bytes"] is not None
                and r1["trace_bytes"] == r2["trace_bytes"]
                and cli1 is not None
                and cli2 is not None
                and cli1 == cli2
            )
            report.check(
                "p20.determinism",
                det,
                f"run1_sha={sha256_bytes(r1['trace_bytes']) if r1['trace_bytes'] is not None else None} "
                f"run2_sha={sha256_bytes(r2['trace_bytes']) if r2['trace_bytes'] is not None else None} "
                f"cli2={cli2}",
            )
            if r1["trace_bytes"] is not None and p20_raw is not None:
                bytes_ok = r1["trace_bytes"] == p20_raw
                report.check(
                    "p20.committed.content",
                    bytes_ok,
                    f"run1_bytes={len(r1['trace_bytes'])} run1_sha256={sha256_bytes(r1['trace_bytes'])} "
                    f"committed_bytes={len(p20_raw)} committed_sha256={sha256_bytes(p20_raw)}",
                )
            derived["p20"] = {
                "cli": cli1,
                "trace_bytes": r1["trace_bytes"],
                "parsed": parse_p20_trace_bytes(r1["trace_bytes"]) if r1["trace_bytes"] is not None else None,
            }
        else:
            for cid in (
                "r15.run.full",
                "r15.run.seed12345",
                "r15.committed.content",
                "p20.run",
                "p20.determinism",
                "p20.committed.content",
            ):
                report.check(cid, True, "skipped: binaries not located", skipped=True)
    else:
        for cid in (
            "runs.binaries",
            "r15.run.full",
            "r15.run.seed12345",
            "r15.committed.content",
            "p20.run",
            "p20.determinism",
            "p20.committed.content",
        ):
            report.check(cid, True, "skipped: --skip-run", skipped=True)

    # ------------------------------------------------------ ground truth
    r15_full_derived = derived.get("r15_full")
    seed_derived = derived.get("r15_seed12345")
    p20_derived_cli = (derived.get("p20") or {}).get("cli") if derived.get("p20") else None

    gt: dict = {
        "r15_entries": None,
        "r15_ticks": None,
        "r15_hash": None,
        "r15_states": None,
        "seed_hash": None,
        "seed_entries": None,
        "seed_ticks": None,
        "p20_records": None,
        "p20_body_records": None,
        "p20_sha256": None,
        "p20_bytes": None,
        "p20_final_tick": None,
        "p20_final_screen": None,
    }
    if r15_full_derived:
        gt.update(
            r15_entries=r15_full_derived["entries"],
            r15_ticks=r15_full_derived["ticks"],
            r15_hash=r15_full_derived["hash"],
            r15_states=len(r15_full_derived["states"]),
        )
    elif r15_committed:
        gt.update(
            r15_entries=r15_committed["entries"],
            r15_ticks=r15_committed["ticks"],
            r15_hash=r15_committed["hash"],
            r15_states=len(r15_committed["states"]),
        )
    if seed_derived:
        gt.update(
            seed_hash=seed_derived["hash"],
            seed_entries=seed_derived["entries"],
            seed_ticks=seed_derived["ticks"],
        )
    else:
        # Fallback for --skip-run: a47 audit tool constants (cross-checked below).
        tool_path = repo_root / R15_TOOL_PY
        if tool_path.is_file():
            ttext = tool_path.read_text(encoding="utf-8", errors="replace")
            m = re.search(r'P86_SEED12345_HASH\s*=\s*"([0-9a-f]{16})"', ttext)
            if m:
                gt["seed_hash"] = m.group(1)
            m = re.search(r"P86_SEED12345_ENTRIES\s*=\s*(\d+)", ttext)
            if m:
                gt["seed_entries"] = int(m.group(1))
            m = re.search(r"P86_SESSION_TICKS\s*=\s*(\d+)", ttext)
            if m:
                gt["seed_ticks"] = int(m.group(1))

    if p20_derived_cli:
        gt.update(
            p20_records=p20_derived_cli["records"],
            p20_body_records=p20_derived_cli["body_records"],
            p20_sha256=p20_derived_cli["sha256"],
            p20_bytes=len(derived["p20"]["trace_bytes"]),
            p20_final_tick=p20_derived_cli["final_tick"],
            p20_final_screen=p20_derived_cli["final_screen"],
        )
    elif p20_raw is not None and p20_committed and p20_committed.get("error") is None:
        gt.update(
            p20_records=p20_committed["records"],
            p20_body_records=p20_committed["body_records"],
            p20_sha256=p20_committed["sha256"],
            p20_bytes=p20_committed["bytes"],
            p20_final_tick=p20_committed.get("summary_tick"),
            p20_final_screen=p20_committed.get("final_screen"),
        )

    # ------------------------------------------ golden + evidence checks
    golden = None
    if not golden_path.is_file():
        report.check("golden.present", False, f"missing {GOLDEN_REL}")
    else:
        try:
            golden = json.loads(golden_path.read_text(encoding="utf-8"))
            report.check("golden.present", True, f"loaded {GOLDEN_REL}")
        except Exception as exc:
            report.check("golden.present", False, f"{GOLDEN_REL}: {exc}")

    if golden is not None and p20_committed is not None:
        checks = [
            ("golden.schema", golden.get("schema") == "dg-p20-trace-golden-v1",
             f"schema={golden.get('schema')!r}"),
            ("golden.scenario", golden.get("scenario") == "p20.full_playthrough",
             f"scenario={golden.get('scenario')!r}"),
            ("golden.records", golden.get("records") == p20_committed["records"],
             f"golden={golden.get('records')} committed={p20_committed['records']}"),
            ("golden.trace_bytes", golden.get("trace_bytes") == p20_committed["bytes"],
             f"golden={golden.get('trace_bytes')} committed={p20_committed['bytes']}"),
            ("golden.trace_sha256", golden.get("trace_sha256") == p20_committed["sha256"],
             f"golden={golden.get('trace_sha256')} committed={p20_committed['sha256']}"),
            ("golden.record_counts", golden.get("record_counts") == p20_committed["record_counts"],
             f"golden={golden.get('record_counts')} committed={p20_committed['record_counts']}"),
        ]
        for cid, ok, detail in checks:
            report.check(cid, ok, detail)

    if p20_committed is not None and p20_committed.get("error") is None and r15_committed is not None:
        counters = p20_committed["counters"]
        ok = (
            counters.get("session_entries") == gt["r15_entries"]
            and counters.get("session_ticks") == gt["r15_ticks"]
            and counters.get("session_trace_hash") == gt["r15_hash"]
            and (("records" not in counters) or counters.get("records") == p20_committed["records"])
            and (("body_records" not in counters) or counters.get("body_records") == p20_committed["body_records"])
        )
        report.check(
            "p20.summary.session_pins",
            ok,
            f"summary session_entries={counters.get('session_entries')} (expected {gt['r15_entries']}) "
            f"session_ticks={counters.get('session_ticks')} (expected {gt['r15_ticks']}) "
            f"session_trace_hash={counters.get('session_trace_hash')} (expected {gt['r15_hash']})",
        )

    a21 = None
    if not a21_path.is_file():
        report.check("a21.evidence.structure", False, f"missing {A21_EVIDENCE_REL}")
    else:
        try:
            a21 = json.loads(a21_path.read_text(encoding="utf-8"))
        except Exception as exc:
            report.check("a21.evidence.structure", False, f"{A21_EVIDENCE_REL}: {exc}")
    a21_sha = None
    a21_records = None
    if isinstance(a21, dict):
        trace_obj = a21.get("trace") if isinstance(a21.get("trace"), dict) else {}
        runs = trace_obj.get("runs") if isinstance(trace_obj.get("runs"), list) else []
        a21_sha = trace_obj.get("sha256")
        a21_records = trace_obj.get("records")
        runs_ok = (
            len(runs) >= 2
            and all(
                isinstance(r, dict)
                and r.get("sha256") == a21_sha
                and r.get("bytes") == trace_obj.get("bytes")
                and r.get("records") == a21_records
                for r in runs
            )
            and trace_obj.get("deterministic") is True
            and isinstance(a21_sha, str)
            and re.fullmatch(r"[0-9a-f]{64}", a21_sha or "") is not None
        )
        bar = ((a21.get("stages") or {}).get("bar_round") if isinstance(a21.get("stages"), dict) else None) or {}
        bar_ok = (
            bar.get("entries") == gt["r15_entries"]
            and bar.get("ticks") == gt["r15_ticks"]
            and bar.get("trace_hash") == gt["r15_hash"]
            and (gt["r15_states"] is None or bar.get("visited_states") == gt["r15_states"])
        )
        report.check(
            "a21.evidence.runs",
            runs_ok,
            f"runs={len(runs)} sha256={a21_sha} records={a21_records} bytes={trace_obj.get('bytes')} "
            f"deterministic={trace_obj.get('deterministic')}",
        )
        report.check(
            "a21.evidence.bar_round",
            bar_ok,
            f"bar_round={bar} expected entries={gt['r15_entries']} ticks={gt['r15_ticks']} "
            f"hash={gt['r15_hash']} states={gt['r15_states']}",
        )
        oracle_checks = a21.get("oracle_checks")
        if isinstance(oracle_checks, dict):
            oracle_values = list(oracle_checks.values())
            oracle_count = len(oracle_checks)
        elif isinstance(oracle_checks, list):
            oracle_values = oracle_checks
            oracle_count = len(oracle_checks)
        else:
            oracle_values = []
            oracle_count = 0
        oracle_ok = (
            a21.get("oracle_all_passed") is True
            and oracle_count > 0
            and a21.get("oracle_check_count") == oracle_count
            and all(
                (v.get("ok", v.get("passed", v.get("pass", True))) if isinstance(v, dict) else bool(v))
                for v in oracle_values
            )
        )
        report.check(
            "a21.evidence.oracle",
            oracle_ok,
            f"oracle_all_passed={a21.get('oracle_all_passed')} count={a21.get('oracle_check_count')} "
            f"parsed={oracle_count}",
        )

    # ------------------------------------------------------- pin checking
    entries = gt["r15_entries"]
    ticks = gt["r15_ticks"]
    trace_hash = gt["r15_hash"]
    seed_hash = gt["seed_hash"]
    seed_entries = gt["seed_entries"]
    seed_ticks = gt["seed_ticks"] if gt["seed_ticks"] is not None else ticks
    p20_records = gt["p20_records"]
    p20_body = gt["p20_body_records"]
    p20_sha = gt["p20_sha256"]
    p20_bytes = gt["p20_bytes"]
    r15_committed_sha = sha256_bytes(r15_raw) if r15_raw is not None else None
    visited_states = gt["r15_states"]

    # C++ tests / CMake
    pin_single(report, "pin.cpp.main_scenario.entries", repo_root,
               "tests/gameplay/test_main_game_session_scenario.cpp",
               r"(?:first|second)\.trace\.size\(\),\s*static_cast<std::size_t>\((\d+)\)",
               entries, min_matches=2)
    pin_single(report, "pin.cpp.main_scenario.ticks", repo_root,
               "tests/gameplay/test_main_game_session_scenario.cpp",
               r"(?:first|second)\.ticks,\s*(\d+)ULL", ticks, min_matches=2)
    pin_single(report, "pin.cpp.main_scenario.hash", repo_root,
               "tests/gameplay/test_main_game_session_scenario.cpp",
               r'first\.trace_hash,\s*std::string\("([0-9a-f]{16})"\)', trace_hash)
    pin_groups(report, "pin.cpp.main_scenario.last_line", repo_root,
               "tests/gameplay/test_main_game_session_scenario.cpp",
               r'"(\d+)\|(\d+)\|transition\|GameOver\|to=LV_Sandbox_MainGame G10 options=From=NewGame\?"',
               {1: entries, 2: ticks})
    pin_single(report, "pin.cpp.main_scenario.seed_ticks", repo_root,
               "tests/gameplay/test_main_game_session_scenario.cpp",
               r"other_seed\.ticks,\s*(\d+)ULL", seed_ticks)
    pin_single(report, "pin.cpp.main_scenario.seed_entries", repo_root,
               "tests/gameplay/test_main_game_session_scenario.cpp",
               r"other_seed\.trace\.size\(\),\s*static_cast<std::size_t>\((\d+)\)", seed_entries)
    pin_single(report, "pin.cpp.main_scenario.seed_hash", repo_root,
               "tests/gameplay/test_main_game_session_scenario.cpp",
               r'other_seed\.trace_hash,\s*std::string\("([0-9a-f]{16})"\)', seed_hash)

    pin_single(report, "pin.cpp.story_runner.ticks", repo_root,
               "tests/gameplay/test_story_script_runner.cpp",
               r"with_runner\.ticks,\s*(\d+)ULL", ticks)
    pin_single(report, "pin.cpp.story_runner.entries", repo_root,
               "tests/gameplay/test_story_script_runner.cpp",
               r"with_runner\.trace\.size\(\),\s*static_cast<std::size_t>\((\d+)\)", entries)
    pin_single(report, "pin.cpp.story_runner.hash", repo_root,
               "tests/gameplay/test_story_script_runner.cpp",
               r'with_runner\.trace_hash,\s*std::string\("([0-9a-f]{16})"\)', trace_hash)

    pin_single(report, "pin.cpp.overkill_bridge.ticks", repo_root,
               "tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp",
               r"round\.ticks,\s*std::uint64_t\((\d+)\)", ticks)
    pin_single(report, "pin.cpp.overkill_bridge.entries", repo_root,
               "tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp",
               r"round\.trace\.size\(\),\s*std::size_t\((\d+)\)", entries)
    pin_single(report, "pin.cpp.overkill_bridge.hash", repo_root,
               "tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp",
               r'CHECK_STR\(round\.trace_hash,\s*std::string\("([0-9a-f]{16})"\)\)', trace_hash)
    pin_single(report, "pin.cpp.overkill_bridge.status_hash", repo_root,
               "tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp",
               r'status\.gameplay_trace_hash,\s*std::string\("([0-9a-f]{16})"\)', trace_hash)

    pin_single(report, "pin.cpp.runtime_engine.ticks", repo_root,
               "tests/ps4_app/test_runtime_engine.cpp",
               r"gameplay_round_ticks,\s*std::uint64_t\((\d+)\)", ticks)
    pin_single(report, "pin.cpp.runtime_engine.hash", repo_root,
               "tests/ps4_app/test_runtime_engine.cpp",
               r'CHECK_STR\(status\.gameplay_trace_hash,\s*std::string\("([0-9a-f]{16})"\)\)',
               trace_hash)

    pin_single(report, "pin.cpp.runtime_real_flow.ticks", repo_root,
               "tests/ps4_app/test_runtime_real_flow.cpp",
               r"CHECK\(round\.ticks == (\d+)\)", ticks)
    pin_single(report, "pin.cpp.runtime_real_flow.entries", repo_root,
               "tests/ps4_app/test_runtime_real_flow.cpp",
               r"CHECK\(round\.trace\.size\(\) == (\d+)\)", entries)

    pin_single(report, "pin.cpp.playthrough.entries", repo_root,
               "tests/playthrough/test_playthrough.cpp",
               r'get_number\("session_entries",\s*0\),\s*(\d+)\.0\)', entries)
    pin_groups(report, "pin.cmake.playthrough_cli.regex", repo_root,
               "tests/playthrough/CMakeLists.txt",
               r"records=(\d+)\s+body_records=(\d+)",
               {1: p20_records, 2: p20_body})

    # Python parity tools/tests
    pin_single(report, "pin.tool.p20_agent47.hash", repo_root, R15_TOOL_PY,
               r'P86_SESSION_TRACE_HASH\s*=\s*"([0-9a-f]{16})"', trace_hash)
    pin_single(report, "pin.tool.p20_agent47.entries", repo_root, R15_TOOL_PY,
               r"P86_SESSION_ENTRIES\s*=\s*(\d+)", entries)
    pin_single(report, "pin.tool.p20_agent47.ticks", repo_root, R15_TOOL_PY,
               r"P86_SESSION_TICKS\s*=\s*(\d+)", ticks)
    pin_single(report, "pin.tool.p20_agent47.seed_hash", repo_root, R15_TOOL_PY,
               r'P86_SEED12345_HASH\s*=\s*"([0-9a-f]{16})"', seed_hash)
    pin_single(report, "pin.tool.p20_agent47.seed_entries", repo_root, R15_TOOL_PY,
               r"P86_SEED12345_ENTRIES\s*=\s*(\d+)", seed_entries)

    pin_single(report, "pin.test.p20_agent47.entries", repo_root,
               "tests/parity/test_p20_agent47_scoring_flow_audit.py",
               r'"session_entries":\s*(\d+)', entries)
    pin_single(report, "pin.test.p20_agent47.ticks", repo_root,
               "tests/parity/test_p20_agent47_scoring_flow_audit.py",
               r'"session_ticks":\s*(\d+)', ticks)
    pin_single(report, "pin.test.p20_agent47.hash", repo_root,
               "tests/parity/test_p20_agent47_scoring_flow_audit.py",
               r'"session_trace_hash":\s*"([0-9a-f]{16})"', trace_hash)

    pin_groups(report, "pin.test.p20_agent21.bar_round", repo_root,
               "tests/parity/test_p20_agent21_reference_flow.py",
               r'"entries":\s*(\d+),\s*"ticks":\s*(\d+),\s*"visited_states":\s*(\d+),\s*"trace_hash":\s*"([0-9a-f]{16})"',
               {1: entries, 2: ticks, 3: visited_states, 4: trace_hash})
    pin_single(report, "pin.test.p20_agent21.bar_round_steps", repo_root,
               "tests/parity/test_p20_agent21_reference_flow.py",
               r'"bar_round_steps"\],\s*(\d+)\)', entries)

    pin_single(report, "pin.tool.p20_agent21.entries", repo_root,
               "tools/parity/p20_agent21_reference_flow/run_reference_flow.py",
               r'bar_done\[0\]\["data"\]\.get\("entries"\)\s*==\s*(\d+)', entries)
    pin_single(report, "pin.tool.p20_agent21.ticks", repo_root,
               "tools/parity/p20_agent21_reference_flow/run_reference_flow.py",
               r'bar_done\[0\]\["data"\]\.get\("ticks"\)\s*==\s*(\d+)', ticks)
    pin_single(report, "pin.tool.p20_agent21.hash", repo_root,
               "tools/parity/p20_agent21_reference_flow/run_reference_flow.py",
               r'bar_done\[0\]\["data"\]\.get\("trace_hash"\)\s*==\s*"([0-9a-f]{16})"',
               trace_hash)
    pin_single(report, "pin.tool.p20_agent21.steps", repo_root,
               "tools/parity/p20_agent21_reference_flow/run_reference_flow.py",
               r"len\(bar_steps\)\s*==\s*(\d+)", entries)

    # Docs
    if entries is not None and ticks is not None and trace_hash is not None:
        doc_tokens = [trace_hash]
        if seed_hash:
            doc_tokens.append(seed_hash)
        if r15_committed_sha:
            doc_tokens.append(r15_committed_sha)
        pin_contains(report, "pin.docs.session_controller.tokens", repo_root,
                     "docs/gameplay/session_controller.md", doc_tokens)
        pin_regexes(report, "pin.docs.session_controller.counts", repo_root,
                    "docs/gameplay/session_controller.md",
                    [
                        ("entries", rf"{entries}[^\n]{{0,25}}entries"),
                        ("ticks", rf"{ticks}[^\n]{{0,25}}ticks"),
                    ])

    if trace_hash is not None and p20_sha is not None:
        parity_tokens = [trace_hash, p20_sha, p20_sha[:8], str(p20_records), str(p20_bytes)]
        if seed_hash:
            parity_tokens.append(seed_hash)
        if a21_sha:
            parity_tokens.extend([a21_sha[:8], str(a21_records)])
        pin_contains(report, "pin.docs.parity_playthrough.tokens", repo_root,
                     "docs/parity_playthrough.md", parity_tokens)

    # --------------------------------------------------------- stale scan
    current_hashes = {h for h in (trace_hash, seed_hash, p20_sha, a21_sha, r15_committed_sha) if h}
    scan_stale_tokens(report, repo_root, current_hashes)

    # ------------------------------------------------------------ result
    return {
        "schema": SCHEMA,
        "repo_root": str(repo_root),
        "mode": "skip-run" if skip_run else "run",
        "bin_dir": str(bin_dir) if bin_dir else None,
        "ground_truth": {
            "r15": {
                "entries": entries,
                "ticks": ticks,
                "hash": trace_hash,
                "states": visited_states,
                "seed12345": {"hash": seed_hash, "entries": seed_entries, "ticks": seed_ticks},
                "committed_bytes": len(r15_raw) if r15_raw is not None else None,
                "committed_sha256": r15_committed_sha,
            },
            "p20": {
                "records": p20_records,
                "body_records": p20_body,
                "bytes": p20_bytes,
                "sha256": p20_sha,
                "final_tick": gt["p20_final_tick"],
                "final_screen": gt["p20_final_screen"],
            },
            "a21_reference_flow": {"records": a21_records, "sha256": a21_sha},
        },
        "checks": report.checks,
        "summary": {
            "total": len(report.checks),
            "pass": report.pass_count,
            "fail": report.fail_count,
            "skip": report.skip_count,
        },
        "pass": report.passed,
    }


def _human(result: dict) -> str:
    lines = []
    gt = result["ground_truth"]
    lines.append(
        "fix12 final pin audit: mode={mode} repo={repo}".format(
            mode=result["mode"], repo=result["repo_root"]
        )
    )
    lines.append(
        "derived r15: entries={e} ticks={t} hash={h} seed12345={sh}"
        " | p20: records={r} body={b} bytes={by} sha256={ps}"
        " | a21: records={ar} sha256={as_}".format(
            e=gt["r15"]["entries"], t=gt["r15"]["ticks"], h=gt["r15"]["hash"],
            sh=gt["r15"]["seed12345"]["hash"],
            r=gt["p20"]["records"], b=gt["p20"]["body_records"],
            by=gt["p20"]["bytes"], ps=gt["p20"]["sha256"],
            ar=gt["a21_reference_flow"]["records"],
            as_=gt["a21_reference_flow"]["sha256"],
        )
    )
    for c in result["checks"]:
        status = "SKIP" if c["skipped"] else ("PASS" if c["ok"] else "FAIL")
        lines.append(f"[{status}] {c['id']}: {c['detail']}")
    s = result["summary"]
    lines.append(
        f"SUMMARY total={s['total']} pass={s['pass']} fail={s['fail']} skip={s['skip']}"
    )
    lines.append("RESULT: " + ("PASS" if result["pass"] else "FAIL"))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo-root",
        default=str(Path(__file__).resolve().parents[2]),
        help="repository root (default: parent of tools/)",
    )
    parser.add_argument("--bin-dir", default=None, help="directory with dg_gameplay_session_trace and dg_playthrough")
    parser.add_argument("--work-dir", default=None, help="scratch dir for dg_playthrough runs")
    parser.add_argument("--skip-run", action="store_true", help="do not invoke binaries; use committed artifacts")
    parser.add_argument("--timeout", type=int, default=600, help="per-command timeout seconds")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of human text")
    parser.add_argument("--out", default=None, help="write JSON report to this file")
    args = parser.parse_args(argv)

    result = audit_repo(
        Path(args.repo_root),
        bin_dir=Path(args.bin_dir) if args.bin_dir else None,
        work_dir=Path(args.work_dir) if args.work_dir else None,
        skip_run=args.skip_run,
        timeout=args.timeout,
    )
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        print(_human(result))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
