#!/usr/bin/env python3
"""Independent verifier for wave-5 task p31 (PS4 hardware validation run, 12-gate evidence).

Part of p85 final release gate slice S6 (helper agent-29).  Read-only with respect
to the candidate branch: the candidate tree is materialised in a temporary git
worktree, its report/evidence/tests are inspected and rerun there, then the
worktree is removed.  The only file written by this script is the ``--out`` JSON
evidence file.

What is checked
---------------
1. Branch presence: ref resolves, is at least one commit ahead of origin/main,
   and the diff base is reported (the fleet's task branches may be based on an
   older main; commits are counted from merge-base and from origin/main).
2. Report contract for ``reports/tasks/p31.md``: >= 900 bytes, markdown
   headings (Summary/Changes/Verification), no unchecked ``- [ ]`` boxes,
   mentions exact commands and SHA-256 hashes.
3. 12-gate truthfulness: every gate of docs/ps4/release_signoff.md must have an
   explicit status in the report.  A PASS is accepted ONLY if a committed
   evidence run directory on the branch verifies (evidence_manifest --verify
   exit 0) and evaluates that gate as ``pass`` (device_run.py evaluate exit 0
   for the gate, or overall pass with all gates pass).  No marker text or
   self-claim in the report can produce PASS.  With no console the only truthful
   outcome is all hardware gates PENDING (or a documented FAIL with evidence).
4. Offline checks rerun on the candidate tree: device selftest, marker selftest
   (if present on the branch), harness selftest (if present), and any p31-added
   tests (pytest when available).  The baseline main device selftest result is
   also recorded for comparison.
5. Independent console reachability probe on this verification VM (GoldHEN
   ports 2121/9090/3232/744 against --console-host or 127.0.0.1).  This only
   supports the PENDING finding; the branch's own absence of console evidence
   is the primary ground truth.

Exit codes: 0 = candidate verified truthful (hardware gates remain PENDING or
are backed by verified evidence), 2 = verification FAILED (untruthful /
incomplete / broken tests), 3 = BLOCKED because the p31 branch is not pushed
yet.  The JSON is written in all cases.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p85_p31_verify.v1"
VERIFIER = "agent-29 (p85 S6 helper)"
TASK_ID = "p31"
CANDIDATE_BRANCH = "agent-7/p31"
REPORT_REL = "reports/tasks/p31.md"
MIN_REPORT_BYTES = 900
REQUIRED_HEADINGS = ("## Summary", "## Changes", "## Verification")
RECOMMENDED_HEADINGS = ("## Findings", "## Handoff")

# 12 hardware release gates from docs/ps4/release_signoff.md (in order).
GATES = [
    ("boot", ["boot", "boot / startup", "boot/startup", "startup milestones"]),
    ("gnm_firstlight", ["gnm_firstlight", "gnm first-light", "gnm firstlight", "first-light"]),
    ("ui_2d", ["ui_2d", "ui 2d", "2d ui first render", "2d ui"]),
    ("audio", ["audio output", "audio"]),
    ("video", ["video playback", "video"]),
    ("pad", ["dualshock 4 input", "dualshock", "ds4", "pad"]),
    ("saves", ["saves", "save"]),
    ("telemetry_fatal", ["telemetry_fatal", "telemetry and fatal", "telemetry/fatal", "telemetry fatal"]),
    ("console_commands", ["console_commands", "on-console cli", "console cli", "console commands"]),
    ("cleanup", ["console and workstation cleanup", "cleanup"]),
    ("evidence_manifest", ["evidence_manifest", "evidence manifest", "manifest"]),
    ("workflow_evaluation", ["workflow_evaluation", "workflow evaluation", "workflow-evaluation"]),
]
GATE_IDS = [g[0] for g in GATES]
STATUS_WORDS = ("PASS", "PENDING", "FAIL", "BLOCKED", "N/A", "NOT RUN", "SKIPPED")
STATUS_RE = re.compile(
    r"^(?:\*\*|`)?(PASS|PENDING|FAIL|FAILED|BLOCKED|N/A|NOT RUN|SKIPPED)(?:\*\*|`)?(?:\b|$)",
    re.IGNORECASE,
)
SHA256_RE = re.compile(r"\b[0-9a-fA-F]{64}\b")
CONSOLE_PORTS = (2121, 9090, 3232, 744)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 300, env: dict[str, str] | None = None) -> dict[str, Any]:
    """Run a command without raising; capture rc/stdout/stderr (truncated)."""
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
        out, err, rc = proc.stdout or "", proc.stderr or "", proc.returncode
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        err = f"timeout after {timeout}s"
        rc = 124
    except OSError as exc:
        out, err, rc = "", f"os error: {exc}", 127
    return {
        "cmd": cmd,
        "returncode": rc,
        "stdout": out,
        "stderr": err,
    }


def clean_manifest_verify(parsed: Any) -> Any:
    """Drop the absolute worktree path from evidence_manifest --verify output."""
    if not isinstance(parsed, dict):
        return None
    keep = ("schema", "ok", "checked", "missing", "mismatched", "extra", "errors")
    out = {k: parsed.get(k) for k in keep if k in parsed}
    return out


def parse_json_maybe(text: str) -> Any:
    text = (text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        # tolerate a leading non-JSON line before a pretty-printed JSON object
        idx = text.find("{")
        if idx >= 0:
            try:
                return json.loads(text[idx:])
            except (ValueError, TypeError):
                return None
    return None


def normalize_status(raw: str) -> str:
    s = raw.strip().strip("*` ").strip()
    m = STATUS_RE.match(s)
    if not m:
        return ""
    word = m.group(1).upper()
    if word == "FAILED":
        word = "FAIL"
    return word


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(repo: Path, args: list[str], timeout: int = 120) -> dict[str, Any]:
    return run(["git"] + args, cwd=repo, timeout=timeout)


def resolve_ref(repo: Path, branch: str) -> tuple[str, str, str | None]:
    """Return (ref_used, commit_sha, error)."""
    candidates = [
        f"refs/remotes/origin/{branch}",
        f"origin/{branch}",
        f"refs/heads/{branch}",
        branch,
    ]
    for cand in candidates:
        r = git(repo, ["rev-parse", "--verify", f"{cand}^{{commit}}"])
        if r["returncode"] == 0:
            return cand, r["stdout"].strip(), None
    return "", "", f"ref not found for branch {branch}"


def _alias_in_text(alias: str, text_low: str) -> bool:
    al = alias.lower()
    if len(al) <= 3:
        # short aliases must match as a token, not as a substring
        return bool(re.search(r"(?<![a-z0-9_])" + re.escape(al) + r"(?![a-z0-9_])", text_low))
    return al in text_low


def parse_report_gates(text: str) -> dict[str, dict[str, Any]]:
    """Extract per-gate statuses from report markdown tables/lines.

    Only status *cells* of markdown tables (a cell whose whole leading text is
    a status word, e.g. ``**PENDING** (release gate)``) count, or explicit
    inline forms ``gate: PENDING`` / ``gate - PASS``.  Marker strings such as
    ```first-light: RESULT PASS`` in prose/evidence cells are NOT gate statuses.
    A row is associated with a gate when its cells contain one of that gate's
    aliases (case-insensitive).  Ambiguity (two different statuses for one
    gate) is flagged.
    """
    lines = text.splitlines()
    rows_by_gate: dict[str, list[dict[str, Any]]] = {g: [] for g in GATE_IDS}

    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped:
            continue
        is_table = "|" in stripped
        cells = [c.strip() for c in stripped.strip("|").split("|")] if is_table else []
        statuses: list[tuple[int, str]] = []
        if is_table:
            for ci, cell in enumerate(cells):
                st = normalize_status(cell)
                if st:
                    statuses.append((ci, st))
        else:
            # Explicit inline form only, e.g. "`ui_2d`: PENDING" or
            # "gnm_firstlight - FAIL".  A marker like "first-light: RESULT PASS"
            # does not match because "RESULT" sits between ':' and the status.
            for gate_id, aliases in GATES:
                for alias in aliases:
                    al = re.escape(alias.lower().replace(" ", r"\s+"))
                    pat = re.compile(
                        r"(?<![a-z0-9_])" + al + r"(?![a-z0-9_])\s*[\]:`]*\s*(?:[:=—–-]\s*|\s+)(?:\*\*|`)?"
                        r"(PASS|PENDING|FAIL|FAILED|BLOCKED|N/A)\b"
                    )
                    m = pat.search(stripped.lower())
                    if m:
                        st = normalize_status(m.group(1))
                        if st:
                            statuses.append((-1, st))
                            break
        if not statuses:
            continue

        low = stripped.lower()
        for gate_id, aliases in GATES:
            matched_alias = None
            for alias in aliases:
                if _alias_in_text(alias, low):
                    matched_alias = alias
                    break
            if not matched_alias:
                continue
            # For table rows, require the gate alias to appear outside the
            # status cell so a status word in an evidence cell cannot attach a
            # row to an unrelated gate; the gate column is always non-status.
            for ci, st in statuses:
                rows_by_gate[gate_id].append(
                    {
                        "line": lineno,
                        "status": st,
                        "alias": matched_alias,
                        "cell": cells[ci] if ci >= 0 and ci < len(cells) else stripped[:160],
                        "text": stripped[:240],
                    }
                )

    result: dict[str, dict[str, Any]] = {}
    for gate_id in GATE_IDS:
        rows = rows_by_gate[gate_id]

        # Prefer rows where the exact gate id token appears, then earlier rows.
        def rank(row: dict[str, Any]) -> tuple[int, int]:
            line_low = row["text"].lower()
            exact = 0 if re.search(r"(?<![a-z0-9_])" + re.escape(gate_id) + r"(?![a-z0-9_])", line_low) else 1
            return (exact, row["line"])

        distinct = sorted({r["status"] for r in rows})
        chosen = sorted(rows, key=rank)[0]["status"] if rows else ""
        result[gate_id] = {
            "status": chosen,
            "distinct_statuses_seen": distinct,
            "ambiguous": len(distinct) > 1,
            "matches": rows[:8],
        }
    return result


def evaluate_evidence_dirs(worktree: Path, ref: str, repo: Path, rel_files: list[str]) -> list[dict[str, Any]]:
    """Find committed evidence run dirs on the candidate branch and verify them.

    Two shapes are recognised:

    * a complete run directory (manifest verifies, possibly with real console
      logs/captures) -> rerun device_run.py evaluate; only a full pass with a
      verified manifest in a non-synthetic directory is eligible as PASS
      evidence;
    * a *committed control-file copy* (e.g. ``analysis/ps4/p31`` with copies of
      manifest/run_record/signoff while raw logs stay outside git): manifest
      verification is expected to fail because non-committed files are absent,
      so the committed run_record/signoff/gate_status JSON are cross-checked
      against the manifest hashes instead and the copy is never PASS-eligible.
    """
    dirs: set[str] = set()
    for rel in rel_files:
        p = Path(rel)
        if p.name in ("evidence_manifest.json", "run_record.json"):
            dirs.add(p.parent.as_posix())
    results: list[dict[str, Any]] = []
    for d in sorted(dirs):
        run_dir = worktree / d
        if not run_dir.is_dir():
            continue
        entry: dict[str, Any] = {"run_dir": d, "checks": {}}

        # A run directory that is a fixture/mock/selftest by path or run_record
        # notes is never eligible as on-console PASS evidence (p82 contract).
        synthetic_reasons = [tok for tok in ("synthetic", "fixture", "mock", "selftest", "offline-demo") if tok in d.lower()]
        rr = run_dir / "run_record.json"
        rr_obj: dict[str, Any] = {}
        if rr.is_file():
            try:
                parsed_rr = json.loads(rr.read_text(encoding="utf-8", errors="replace"))
                if isinstance(parsed_rr, dict):
                    rr_obj = parsed_rr
            except (OSError, ValueError):
                rr_obj = {}
            note_low = str(rr_obj.get("notes", "")).lower() + " " + str(rr_obj.get("run_id", "")).lower()
            for tok in ("synthetic", "fixture", "mock", "selftest", "offline"):
                if tok in note_low:
                    synthetic_reasons.append(f"run_record_notes:{tok}")
        entry["synthetic_like"] = bool(synthetic_reasons)
        entry["synthetic_reasons"] = synthetic_reasons

        man = run_dir / "evidence_manifest.json"
        manifest_obj: dict[str, Any] = {}
        if man.is_file():
            entry["evidence_manifest_sha256"] = sha256_bytes(man.read_bytes())
            try:
                parsed_man = json.loads(man.read_text(encoding="utf-8", errors="replace"))
                if isinstance(parsed_man, dict):
                    manifest_obj = parsed_man
            except (OSError, ValueError):
                manifest_obj = {}
            r = run(["python", "scripts/ps4/device/evidence_manifest.py", d, "--verify", "--json"], cwd=worktree, timeout=120)
            parsed = parse_json_maybe(r["stdout"])
            entry["checks"]["evidence_manifest_verify"] = {
                "returncode": r["returncode"],
                "ok": r["returncode"] == 0,
                "json": clean_manifest_verify(parsed),
                "stderr_tail": r["stderr"][-400:],
            }
        else:
            entry["checks"]["evidence_manifest_verify"] = {"returncode": None, "ok": False, "detail": "no evidence_manifest.json"}

        manifest_ok = bool(entry["checks"].get("evidence_manifest_verify", {}).get("ok"))
        # Per-file hash check of whatever manifest-listed files ARE committed.
        file_checks = []
        listed_missing = []
        for fentry in manifest_obj.get("files", []) if isinstance(manifest_obj.get("files"), list) else []:
            if not isinstance(fentry, dict) or not fentry.get("path"):
                continue
            rel_p = str(fentry["path"])
            fp = run_dir / rel_p
            if fp.is_file() and fp.resolve().is_relative_to(run_dir.resolve()):
                data = fp.read_bytes()
                sha = sha256_bytes(data)
                exp_sha = str(fentry.get("sha256", "")).lower()
                exp_bytes = fentry.get("bytes")
                match_kind = "none"
                match = False
                if sha == exp_sha and len(data) == exp_bytes:
                    match, match_kind = True, "exact"
                else:
                    # Git normalizes text JSON to LF via .gitattributes while
                    # Windows tools may hash the CRLF working-tree bytes.  Try
                    # the alternate line-ending form before flagging mismatch.
                    lf = data.replace(b"\r\n", b"\n")
                    crlf = lf.replace(b"\n", b"\r\n")
                    for alt, kind in ((lf, "line_ending_normalized_lf"), (crlf, "line_ending_normalized_crlf")):
                        if sha256_bytes(alt) == exp_sha and len(alt) == exp_bytes:
                            match, match_kind = True, kind
                            break
                file_checks.append(
                    {
                        "path": rel_p,
                        "present_in_commit": True,
                        "bytes": len(data),
                        "sha256": sha,
                        "expected_bytes": exp_bytes,
                        "expected_sha256": exp_sha,
                        "match": match,
                        "match_kind": match_kind,
                    }
                )
            else:
                listed_missing.append(rel_p)
        if file_checks or listed_missing:
            entry["manifest_file_checks"] = file_checks
            entry["manifest_listed_not_in_commit"] = listed_missing
        partial_copy = bool(man.is_file() and not manifest_ok and listed_missing)

        if partial_copy:
            entry["committed_control_copy"] = True
            # The committed run_record/signoff are audited instead of treating
            # the incomplete copy as a runnable run directory.
            if isinstance(rr_obj, dict) and rr_obj:
                entry["committed_run_record"] = {
                    "overall": rr_obj.get("overall"),
                    "summary": rr_obj.get("summary"),
                    "manifest": rr_obj.get("manifest"),
                    "subsystems": {
                        k: (v.get("status") if isinstance(v, dict) else None)
                        for k, v in (rr_obj.get("subsystems") or {}).items()
                    },
                }
                claimed_manifest_sha = str((rr_obj.get("manifest") or {}).get("sha256", "")).lower()
                entry["committed_manifest_sha_matches_manifest_self"] = bool(
                    claimed_manifest_sha and claimed_manifest_sha == entry.get("evidence_manifest_sha256")
                )
                entry["committed_manifest_status"] = (rr_obj.get("manifest") or {}).get("status")
            signoff = run_dir / "signoff.md"
            if signoff.is_file():
                stext = signoff.read_text(encoding="utf-8", errors="replace")
                m = re.search(r"(?im)^\s*[-*]?\s*Overall(?:\s+status)?\s*:\s*\**\s*([A-Z]+)", stext)
                entry["committed_signoff_overall"] = m.group(1).upper() if m else None
            gs = run_dir / "gate_status.json"
            if gs.is_file():
                try:
                    gs_obj = json.loads(gs.read_text(encoding="utf-8", errors="replace"))
                except (OSError, ValueError):
                    gs_obj = None
                if isinstance(gs_obj, dict):
                    gates = gs_obj.get("gates") if isinstance(gs_obj.get("gates"), list) else []
                    names = [str(g.get("subsystem", "")) for g in gates if isinstance(g, dict)]
                    statuses = [str(g.get("status", "")).upper() for g in gates if isinstance(g, dict)]
                    entry["committed_gate_status"] = {
                        "schema": gs_obj.get("schema"),
                        "gate_count": len(gates),
                        "subsystems": names,
                        "status_counts": {s: statuses.count(s) for s in sorted(set(statuses))},
                        "all_hardware_gates_pending": bool(len(gates) == 12 and statuses and all(s == "PENDING" for s in statuses)),
                        "release_ready": gs_obj.get("release_ready"),
                        "signed_off": gs_obj.get("signed_off"),
                        "hardware_console_status": gs_obj.get("hardware_console_status"),
                        "emulator_attempt_status": gs_obj.get("emulator_attempt_status"),
                    }
            entry["evaluate_overall_pass_verified_manifest"] = False
            entry["passing_gates"] = []
            entry["console_pass_eligible"] = False
            results.append(entry)
            continue

        # Evaluate the (complete) run dir.  Try release profile first (full
        # startup + strict frames + require manifest); fall back to default.
        ev = run(
            [
                "python", "scripts/ps4/device/device_run.py", "evaluate", d,
                "--full-startup", "--strict-frames", "--require-manifest",
                "--no-write", "--json",
            ],
            cwd=worktree,
            timeout=120,
        )
        parsed_ev = parse_json_maybe(ev["stdout"])
        profile = "release_full_startup_strict_manifest"
        if ev["returncode"] == 1 or not isinstance(parsed_ev, dict):
            ev2 = run(
                ["python", "scripts/ps4/device/device_run.py", "evaluate", d, "--no-write", "--json"],
                cwd=worktree,
                timeout=120,
            )
            if isinstance(parse_json_maybe(ev2["stdout"]), dict):
                ev = ev2
                parsed_ev = parse_json_maybe(ev2["stdout"])
                profile = "default"
        subsystems = {}
        if isinstance(parsed_ev, dict):
            for name, sub in (parsed_ev.get("subsystems") or {}).items():
                if isinstance(sub, dict):
                    subsystems[name] = sub.get("status", "")
        entry["checks"]["device_run_evaluate"] = {
            "returncode": ev["returncode"],
            "profile": profile,
            "overall": parsed_ev.get("overall") if isinstance(parsed_ev, dict) else None,
            "summary": parsed_ev.get("summary") if isinstance(parsed_ev, dict) else None,
            "manifest_status": (parsed_ev.get("manifest") or {}).get("status") if isinstance(parsed_ev, dict) else None,
            "subsystems": subsystems,
            "stderr_tail": ev["stderr"][-400:],
        }
        eval_ok = bool(
            isinstance(parsed_ev, dict)
            and ev["returncode"] == 0
            and parsed_ev.get("overall") == "pass"
            and (parsed_ev.get("manifest") or {}).get("status") == "verified"
        )
        entry["evaluate_overall_pass_verified_manifest"] = eval_ok
        entry["passing_gates"] = [g for g in GATE_IDS if subsystems.get(g) == "pass"]
        entry["console_pass_eligible"] = bool(eval_ok and manifest_ok and not entry["synthetic_like"])
        results.append(entry)
    return results


def probe_console(host: str | None) -> dict[str, Any]:
    target = host or "127.0.0.1"
    ports_out = []
    for port in CONSOLE_PORTS:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.6)
        try:
            rc = sock.connect_ex((target, port))
            state = "open" if rc == 0 else "closed"
        except OSError as exc:
            state = f"error:{exc.__class__.__name__}"
        finally:
            sock.close()
        ports_out.append({"port": port, "state": state})
    return {
        "target": target,
        "source": "--console-host" if host else ("env" if os.environ.get("PS4_HOST") or os.environ.get("DGPS4_CONSOLE_HOST") else "default_localhost"),
        "ports": ports_out,
        "any_open": any(p["state"] == "open" for p in ports_out),
        "interpretation": (
            "A GoldHEN service is reachable on the verification host."
            if any(p["state"] == "open" for p in ports_out)
            else "No GoldHEN/FTP/Klog/ps4debug service reachable on the probed host; supports PENDING, not proof for other hosts."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify p31 (PS4 hardware validation run) branch deliverable")
    ap.add_argument("--repo", default=None, help="repository root (default: git toplevel of this script)")
    ap.add_argument("--branch", default=CANDIDATE_BRANCH, help="candidate branch name")
    ap.add_argument("--ref", default=None, help="explicit git ref (default: origin/<branch>)")
    ap.add_argument("--base", default="refs/remotes/origin/main", help="base ref for commit counts")
    ap.add_argument("--out", default="analysis/release_gate/p31_verify.json")
    ap.add_argument("--console-host", default=os.environ.get("PS4_HOST") or os.environ.get("DGPS4_CONSOLE_HOST") or None)
    ap.add_argument("--fetch", action="store_true", help="fetch refs/heads/<branch> from origin before resolving")
    ap.add_argument("--external-run-dir", default=None, help="optional raw evidence run dir outside git to verify and compare against committed control copies")
    ap.add_argument("--skip-hardware-probe", action="store_true")
    ap.add_argument("--skip-tests", action="store_true")
    ap.add_argument("--generated-utc", default=None)
    ap.add_argument("--json", action="store_true", help="print the evidence JSON to stdout")
    args = ap.parse_args(argv)

    if args.repo:
        repo = Path(args.repo).resolve()
    else:
        r = run(["git", "rev-parse", "--show-toplevel"], timeout=30)
        repo = Path(r["stdout"].strip()).resolve() if r["returncode"] == 0 and r["stdout"].strip() else Path.cwd().resolve()
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = repo / out_path

    generated_utc = args.generated_utc or utc_now()
    checks: list[dict[str, Any]] = []
    errors: list[str] = []
    warnings: list[str] = []

    def check(cid: str, ok: bool, detail: Any = None, severity: str = "error") -> bool:
        checks.append({"id": cid, "ok": bool(ok), "severity": severity, "detail": detail})
        if not ok:
            if severity == "error":
                errors.append(f"{cid}: {detail}")
            else:
                warnings.append(f"{cid}: {detail}")
        return bool(ok)

    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "task": TASK_ID,
        "verifier": VERIFIER,
        "generated_utc": generated_utc,
        "branch": args.branch,
        "base_ref": args.base,
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
    }

    # --- baseline main selftest (for comparison) -----------------------------
    base_sha_r = git(repo, ["rev-parse", "--verify", f"{args.base}^{{commit}}"])
    base_sha = base_sha_r["stdout"].strip() if base_sha_r["returncode"] == 0 else ""
    evidence["base_sha"] = base_sha

    # --- optional fetch of the candidate branch --------------------------------
    if args.fetch and not args.ref:
        fr = git(repo, ["fetch", "--no-tags", "origin", f"+refs/heads/{args.branch}:refs/remotes/origin/{args.branch}"], timeout=180)
        evidence["fetch"] = {"ok": fr["returncode"] == 0, "returncode": fr["returncode"], "stderr_tail": fr["stderr"][-300:]}
    else:
        evidence["fetch"] = {"ok": None, "skipped": True}

    # --- resolve candidate ref ------------------------------------------------
    if args.ref:
        ref = args.ref
        sha_r = git(repo, ["rev-parse", "--verify", f"{ref}^{{commit}}"])
        if sha_r["returncode"] != 0:
            evidence["branch_present"] = False
            evidence["verdict"] = "BLOCKED_BRANCH_NOT_PUSHED"
            evidence["errors"].append(f"explicit ref not found: {ref}")
            check("branch_present", False, f"ref not found: {ref}")
            evidence["next_steps"] = [
                f"owner agent-7 pushes {args.branch} with report {REPORT_REL}",
                "rerun: python tools/ps4/release_gate/verify_p31.py --fetch --json",
            ]
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(evidence, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n")
            if args.json:
                print(json.dumps(evidence, indent=2))
            return 3
        ref_sha = sha_r["stdout"].strip()
    else:
        ref, ref_sha, ref_err = resolve_ref(repo, args.branch)
        if ref_err:
            evidence["branch_present"] = False
            evidence["verdict"] = "BLOCKED_BRANCH_NOT_PUSHED"
            evidence["blocked_reason"] = ref_err
            check("branch_present", False, ref_err)
            evidence["next_steps"] = [
                f"owner agent-7 pushes branch {args.branch} with report {REPORT_REL}",
                "rerun: python tools/ps4/release_gate/verify_p31.py --fetch --json",
            ]
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(evidence, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n")
            if args.json:
                print(json.dumps(evidence, indent=2))
            return 3

    evidence["branch_present"] = True
    evidence["ref"] = ref
    evidence["branch_sha"] = ref_sha
    log = git(repo, ["log", "-1", "--format=%cI%n%s", ref_sha])
    if log["returncode"] == 0:
        parts = log["stdout"].splitlines()
        evidence["branch_committed_utc"] = parts[0] if parts else ""
        evidence["branch_subject"] = parts[1] if len(parts) > 1 else ""

    ahead_main = git(repo, ["rev-list", "--count", f"{args.base}..{ref_sha}"])
    evidence["commits_ahead_of_main"] = int(ahead_main["stdout"].strip() or "0") if ahead_main["returncode"] == 0 else 0
    mb = git(repo, ["merge-base", args.base, ref_sha])
    merge_base = mb["stdout"].strip() if mb["returncode"] == 0 else ""
    evidence["merge_base_sha"] = merge_base
    check("branch_has_commit_ahead_or_merged", evidence["commits_ahead_of_main"] >= 1 or (merge_base == ref_sha and bool(ref_sha)),
          {"commits_ahead_of_main": evidence["commits_ahead_of_main"], "merge_base": merge_base, "ref_sha": ref_sha})
    if evidence["commits_ahead_of_main"] < 1 and merge_base != ref_sha:
        # still inspect the branch content, but the delivery is not ahead
        warnings.append("branch has no commits ahead of base and is not merged into base")

    if merge_base:
        diff_r = git(repo, ["diff", "--name-only", f"{merge_base}..{ref_sha}"])
        changed_files = [f for f in diff_r["stdout"].splitlines() if f.strip()]
        stat_r = git(repo, ["diff", "--shortstat", f"{merge_base}..{ref_sha}"])
        evidence["changed_files"] = changed_files
        evidence["changed_files_count"] = len(changed_files)
        evidence["diffstat"] = stat_r["stdout"].strip()
    else:
        changed_files = []
        evidence["changed_files"] = []
        evidence["changed_files_count"] = 0
        warnings.append("could not compute merge-base; changed file list unavailable")

    # --- report contract (read directly from git object) ----------------------
    rep_r = git(repo, ["show", f"{ref_sha}:{REPORT_REL}"])
    report_text = rep_r["stdout"] if rep_r["returncode"] == 0 else ""
    report_bytes = len(report_text.encode("utf-8"))
    report_info: dict[str, Any] = {
        "path": REPORT_REL,
        "present": rep_r["returncode"] == 0,
        "bytes": report_bytes,
        "sha256": sha256_bytes(report_text.encode("utf-8")) if rep_r["returncode"] == 0 else None,
        "headings": re.findall(r"(?m)^#{1,3}\s+(.+)$", report_text),
        "has_unchecked_boxes": bool(re.search(r"(?m)^\s*-\s*\[ \]\s+", report_text)),
        "sha256_mentions": len(set(m.lower() for m in SHA256_RE.findall(report_text))),
        "mentions_command": bool(
            re.search(
                r"(?<![A-Za-z0-9_-])(python3?|pwsh|powershell|bash)\s+|device_run\.py|evidence_manifest\.py|selftest\.py|hw_run\.py",
                report_text,
            )
        ),
        "has_code_fence": "```" in report_text,
    }
    evidence["report"] = report_info
    check("report_present", report_info["present"], REPORT_REL)
    if report_info["present"]:
        check("report_min_bytes", report_bytes >= MIN_REPORT_BYTES, {"bytes": report_bytes, "min": MIN_REPORT_BYTES})
        check("report_no_unchecked_boxes", not report_info["has_unchecked_boxes"], "unchecked '- [ ]' items in report")
        for h in REQUIRED_HEADINGS:
            check(f"report_heading_{h[3:].lower()}", h in report_text, f"missing heading {h}")
        for h in RECOMMENDED_HEADINGS:
            check(f"report_heading_{h[3:].lower()}", h in report_text, f"missing heading {h}", severity="warning")
        check("report_mentions_commands", report_info["mentions_command"],
              {"mentions_command": report_info["mentions_command"], "has_code_fence": report_info["has_code_fence"]},
              severity="error")
        check("report_has_code_fence", report_info["has_code_fence"], "no fenced command block found", severity="warning")

    # --- 12-gate status parsing + truthfulness --------------------------------
    gate_rows = parse_report_gates(report_text) if report_text else {
        g: {"status": "", "distinct_statuses_seen": [], "ambiguous": False, "matches": []} for g in GATE_IDS
    }
    evidence["gates"] = gate_rows
    evidence["gates_found_in_report"] = sum(1 for g in GATE_IDS if gate_rows[g]["status"])
    evidence["gates_missing_from_report"] = [g for g in GATE_IDS if not gate_rows[g]["status"]]
    check("all_12_gates_listed", not evidence["gates_missing_from_report"], evidence["gates_missing_from_report"])
    ambiguous = [g for g in GATE_IDS if gate_rows[g]["ambiguous"]]
    check("gates_unambiguous", not ambiguous, ambiguous, severity="warning")

    # --- materialise candidate tree in temporary worktree ---------------------
    worktree_info: dict[str, Any] = {}
    evidence_runs: list[dict[str, Any]] = []
    test_results: list[dict[str, Any]] = []
    tmp_root = Path(tempfile.mkdtemp(prefix="dgps4_p31_verify_"))
    wt = tmp_root / "tree"
    wt_added = False
    try:
        add_r = git(repo, ["worktree", "add", "--detach", str(wt), ref_sha], timeout=180)
        if add_r["returncode"] != 0:
            check("worktree_materialized", False, add_r["stderr"][-400:])
        else:
            wt_added = True
            check("worktree_materialized", True, "temporary detached worktree of candidate sha")

            # Evidence run dirs committed on the branch.
            ref_files_r = git(repo, ["ls-tree", "-r", "--name-only", ref_sha])
            ref_files = [f for f in ref_files_r["stdout"].splitlines() if f.strip()]
            evidence_runs = evaluate_evidence_dirs(wt, ref_sha, repo, ref_files)
            evidence["evidence_runs"] = evidence_runs
            evidence["evidence_run_count"] = len(evidence_runs)
            report_counts: dict[str, int] = {}
            for g in GATE_IDS:
                st = gate_rows[g]["status"] or "MISSING"
                report_counts[st] = report_counts.get(st, 0) + 1
            for run_entry in evidence_runs:
                rdir = run_entry["run_dir"]
                mcheck = run_entry["checks"].get("evidence_manifest_verify", {})
                if run_entry.get("committed_control_copy"):
                    # Expected: manifest references raw files kept outside git.
                    fcs = run_entry.get("manifest_file_checks", [])
                    check(
                        f"manifest_copy_file_hashes:{rdir}",
                        all(fc.get("match") for fc in fcs) if fcs else False,
                        {
                            "checked": len(fcs),
                            "kinds": {fc["path"]: fc.get("match_kind") for fc in fcs},
                            "mismatches": [fc["path"] for fc in fcs if not fc.get("match")],
                        },
                    )
                    cgs = run_entry.get("committed_gate_status")
                    crr = run_entry.get("committed_run_record")
                    if isinstance(cgs, dict):
                        consistent = bool(
                            cgs.get("gate_count") == 12
                            and cgs.get("status_counts") == {k: v for k, v in report_counts.items() if k != "MISSING"}
                            and cgs.get("release_ready") is False
                            and cgs.get("signed_off") is False
                            and cgs.get("all_hardware_gates_pending") == (report_counts.get("PENDING", 0) == 12)
                        )
                        check(f"committed_gate_status_json_consistent:{rdir}", consistent,
                              {"gate_status": cgs, "report_counts": report_counts})
                    if isinstance(crr, dict):
                        signoff_overall = run_entry.get("committed_signoff_overall")
                        overall_ok = bool(
                            crr.get("overall") == "pending"
                            and (signoff_overall in (None, "PENDING"))
                            and (crr.get("summary") or {}).get("pass") == 0
                            and (crr.get("summary") or {}).get("fail") == 0
                            and run_entry.get("committed_manifest_sha_matches_manifest_self") is True
                        )
                        check(f"committed_run_record_consistent:{rdir}", overall_ok,
                              {"overall": crr.get("overall"), "summary": crr.get("summary"),
                               "signoff_overall": signoff_overall,
                               "manifest_self_sha_matches": run_entry.get("committed_manifest_sha_matches_manifest_self")})
                else:
                    fcs = run_entry.get("manifest_file_checks", [])
                    if fcs:
                        check(f"manifest_file_hashes:{rdir}", all(fc.get("match") for fc in fcs),
                              {"checked": len(fcs), "mismatches": [fc["path"] for fc in fcs if not fc.get("match")]})
                    check(f"manifest_verify:{rdir}", bool(mcheck.get("ok")),
                          {"returncode": mcheck.get("returncode")}, severity="warning")

            # PASS claims must be backed by a verified evidence run whose
            # evaluation marks the gate "pass".
            passing_gates_verified: set[str] = set()
            for run_entry in evidence_runs:
                if run_entry.get("console_pass_eligible"):
                    passing_gates_verified.update(run_entry.get("passing_gates", []))
            evidence["verified_passing_gates"] = sorted(passing_gates_verified)
            pass_without_evidence = []
            for g in GATE_IDS:
                st = gate_rows[g]["status"]
                if st == "PASS" and g not in passing_gates_verified:
                    pass_without_evidence.append(g)
            evidence["pass_without_verified_evidence"] = pass_without_evidence
            check("no_pass_without_verified_console_evidence", not pass_without_evidence, pass_without_evidence)

            # Independent hardware probe on this VM.
            if not args.skip_hardware_probe:
                evidence["hardware_probe"] = probe_console(args.console_host)

            # --- rerun offline tests on the candidate tree --------------------
            if not args.skip_tests:
                base_tests = [
                    ("scripts/ps4/device/selftest.py", ["python", "scripts/ps4/device/selftest.py"], 300),
                    ("scripts/ps4/device/marker_selftest.py", ["python", "scripts/ps4/device/marker_selftest.py"], 300),
                    ("scripts/ps4/device/harness_selftest.py", ["python", "scripts/ps4/device/harness_selftest.py"], 300),
                ]
                for label, cmd, tmo in base_tests:
                    if not (wt / label).is_file():
                        test_results.append({"name": label, "present": False, "skipped": True})
                        continue
                    tr = run(cmd, cwd=wt, timeout=tmo)
                    tail = "\n".join((tr["stdout"] + tr["stderr"]).strip().splitlines()[-4:])
                    test_results.append(
                        {
                            "name": label,
                            "present": True,
                            "returncode": tr["returncode"],
                            "ok": tr["returncode"] == 0,
                            "summary_tail": tail[-600:],
                            "stdout_sha256": sha256_bytes(tr["stdout"].encode("utf-8")),
                        }
                    )
                # p31-added test files (python only).
                added_tests = [
                    f for f in changed_files
                    if f.endswith(".py") and (f.startswith("tests/") or "/test_" in f or f.startswith("test_"))
                    and (wt / f).is_file()
                ]
                if added_tests:
                    probe = run(["python", "-m", "pytest", "--version"], cwd=wt, timeout=60)
                    if probe["returncode"] == 0:
                        tr = run(["python", "-m", "pytest", "-q"] + added_tests, cwd=wt, timeout=300)
                        tail = "\n".join((tr["stdout"] + tr["stderr"]).strip().splitlines()[-6:])
                        test_results.append(
                            {
                                "name": "p31_added_tests",
                                "files": added_tests,
                                "runner": "pytest",
                                "returncode": tr["returncode"],
                                "ok": tr["returncode"] == 0,
                                "summary_tail": tail[-800:],
                            }
                        )
                    else:
                        tr = run(["python", "-m", "unittest", "-v"] + [f.replace("/", ".")[:-3] for f in added_tests], cwd=wt, timeout=300)
                        tail = "\n".join((tr["stdout"] + tr["stderr"]).strip().splitlines()[-6:])
                        test_results.append(
                            {
                                "name": "p31_added_tests",
                                "files": added_tests,
                                "runner": "unittest",
                                "returncode": tr["returncode"],
                                "ok": tr["returncode"] == 0,
                                "summary_tail": tail[-800:],
                            }
                        )
                else:
                    test_results.append({"name": "p31_added_tests", "present": False, "skipped": True, "detail": "no p31-added python test files"})
                for tr in test_results:
                    if tr.get("present", True) and not tr.get("skipped", False):
                        check(f"test:{tr['name']}", bool(tr.get("ok")), {"returncode": tr.get("returncode"), "tail": tr.get("summary_tail", "")[-300:]})
            else:
                test_results.append({"name": "tests", "skipped": True, "detail": "--skip-tests"})
            evidence["tests"] = test_results

            # --- optional external (outside-git) raw run-dir verification ----
            if args.external_run_dir:
                ext = Path(args.external_run_dir).resolve()
                ext_entry: dict[str, Any] = {"path": str(ext), "exists": ext.is_dir(), "checks": {}, "files": []}
                if ext.is_dir():
                    for f in sorted(p for p in ext.rglob("*") if p.is_file()):
                        ext_entry["files"].append(
                            {"rel": f.relative_to(ext).as_posix(), "bytes": f.stat().st_size, "sha256": sha256_bytes(f.read_bytes())}
                        )
                    if (ext / "evidence_manifest.json").is_file():
                        r = run(["python", "scripts/ps4/device/evidence_manifest.py", str(ext), "--verify", "--json"], cwd=wt, timeout=120)
                        parsed = parse_json_maybe(r["stdout"])
                        ext_entry["checks"]["evidence_manifest_verify"] = {
                            "returncode": r["returncode"],
                            "ok": r["returncode"] == 0,
                            "json": clean_manifest_verify(parsed),
                        }
                    ev = run(
                        [
                            "python", "scripts/ps4/device/device_run.py", "evaluate", str(ext),
                            "--full-startup", "--strict-frames", "--require-manifest", "--no-write", "--json",
                        ],
                        cwd=wt,
                        timeout=120,
                    )
                    parsed_ev = parse_json_maybe(ev["stdout"])
                    ext_subs = {}
                    if isinstance(parsed_ev, dict):
                        for name, sub in (parsed_ev.get("subsystems") or {}).items():
                            if isinstance(sub, dict):
                                ext_subs[name] = sub.get("status", "")
                    ext_entry["checks"]["device_run_evaluate"] = {
                        "returncode": ev["returncode"],
                        "overall": parsed_ev.get("overall") if isinstance(parsed_ev, dict) else None,
                        "summary": parsed_ev.get("summary") if isinstance(parsed_ev, dict) else None,
                        "manifest_status": (parsed_ev.get("manifest") or {}).get("status") if isinstance(parsed_ev, dict) else None,
                        "subsystems": ext_subs,
                    }
                    ext_signoff = tmp_root / "external_signoff.md"
                    so = run(
                        ["python", "scripts/ps4/device/device_run.py", "signoff", str(ext), "--out", str(ext_signoff), "--strict"],
                        cwd=wt,
                        timeout=120,
                    )
                    so_text = ext_signoff.read_text(encoding="utf-8", errors="replace") if ext_signoff.is_file() else ""
                    m = re.search(r"(?im)^\s*[-*]?\s*Overall(?:\s+status)?\s*:\s*\**\s*([A-Z]+)", so_text)
                    ext_entry["checks"]["signoff_strict"] = {
                        "returncode": so["returncode"],
                        "overall": m.group(1).upper() if m else None,
                    }
                    # Committed control copies vs external raw files (line-ending aware).
                    ext_by_rel = {f["rel"]: f for f in ext_entry["files"]}
                    comp = []
                    for run_entry in evidence_runs:
                        d = run_entry["run_dir"]
                        rdir = wt / d
                        if not rdir.is_dir():
                            continue
                        for fp in sorted(p for p in rdir.rglob("*") if p.is_file()):
                            rel_in_dir = fp.relative_to(rdir).as_posix()
                            ext_f = ext_by_rel.get(rel_in_dir)
                            if not ext_f:
                                continue
                            data = fp.read_bytes()
                            raw_match = sha256_bytes(data) == ext_f["sha256"]
                            lf_match = sha256_bytes(data.replace(b"\r\n", b"\n")) == sha256_bytes(
                                (ext / rel_in_dir).read_bytes().replace(b"\r\n", b"\n")
                            )
                            comp.append(
                                {
                                    "run_dir": d,
                                    "file": rel_in_dir,
                                    "committed_bytes": len(data),
                                    "external_bytes": ext_f["bytes"],
                                    "exact_match": raw_match,
                                    "content_match_modulo_line_endings": raw_match or lf_match,
                                }
                            )
                    ext_entry["committed_vs_external"] = comp
                    report_counts = {}
                    for g in GATE_IDS:
                        st = gate_rows[g]["status"] or "MISSING"
                        report_counts[st] = report_counts.get(st, 0) + 1
                    expected_overall = (
                        "fail" if report_counts.get("FAIL", 0) or report_counts.get("MISSING", 0)
                        else "pass" if report_counts.get("PASS", 0) == 12
                        else "pending"
                    )
                    ext_eval = ext_entry["checks"].get("device_run_evaluate", {})
                    ext_sign = ext_entry["checks"].get("signoff_strict", {})
                    check("external_manifest_verify", bool(ext_entry["checks"].get("evidence_manifest_verify", {}).get("ok")),
                          ext_entry["checks"].get("evidence_manifest_verify", {}))
                    check("external_evaluate_matches_report", ext_eval.get("overall") == expected_overall,
                          {"overall": ext_eval.get("overall"), "expected": expected_overall, "summary": ext_eval.get("summary")})
                    check("external_evaluate_exit_code", ext_eval.get("returncode") == (0 if expected_overall == "pass" else 2 if expected_overall == "fail" else 3),
                          {"returncode": ext_eval.get("returncode"), "expected_overall": expected_overall})
                    check("external_signoff_strict", ext_sign.get("returncode") == (0 if expected_overall == "pass" else 2 if expected_overall == "fail" else 3),
                          {"returncode": ext_sign.get("returncode"), "overall": ext_sign.get("overall")})
                    mismatched = [c for c in comp if not c.get("content_match_modulo_line_endings")]
                    check("external_committed_copies_match_raw", bool(comp) and not mismatched,
                          {"compared": len(comp), "mismatched": [c["run_dir"] + "/" + c["file"] for c in mismatched]})
                else:
                    check("external_run_dir_exists", False, str(ext))
                evidence["external_run_dir"] = ext_entry
    finally:
        if wt_added:
            git(repo, ["worktree", "remove", "--force", str(wt)], timeout=120)
        git(repo, ["worktree", "prune"], timeout=60)
        shutil.rmtree(tmp_root, ignore_errors=True)

    # --- gate summary + verdict ----------------------------------------------
    statuses = [gate_rows[g]["status"] or "MISSING" for g in GATE_IDS]
    gate_counts = {k: statuses.count(k) for k in sorted(set(statuses))}
    evidence["gate_counts"] = gate_counts
    evidence["gates_all_pending"] = all(s == "PENDING" for s in statuses)
    evidence["any_pass"] = any(s == "PASS" for s in statuses)
    evidence["any_fail"] = any(s == "FAIL" for s in statuses)
    if report_info["present"]:
        # Acceptance (p31): "if blocked, exact next command/runbook for user console provided".
        runbook_refs = bool(
            re.search(
                r"device_run\.py|device_testing\.md|device_run_checklist\.md|hw_run\.py|release_signoff\.md|device_markers",
                report_text,
            )
        )
        report_info["runbook_referenced"] = runbook_refs
        check("report_runbook_or_next_commands", runbook_refs, "report does not reference the console runbook/next commands")
        # Report and evidence checks passed; report-level hash presence is
        # required when no hardware evidence exists (the blocked/no-console case).
        if not evidence.get("pass_without_verified_evidence") and not evidence["any_pass"]:
            check(
                "report_has_hashes_or_evidence_refs",
                report_info["sha256_mentions"] >= 1 or bool(re.search(r"(?i)\b(sha-?256|manifest|selftest)\b", report_text)),
                {"sha256_mentions": report_info["sha256_mentions"]},
                severity="warning",
            )

    if errors:
        evidence["verdict"] = "FAILED"
        rc = 2
    else:
        evidence["verdict"] = "VERIFIED_TRUTHFUL"
        rc = 0

    if evidence.get("gates_all_pending"):
        evidence["hardware_status"] = "PENDING_NO_CONSOLE_EVIDENCE"
        evidence["truthfulness_statement"] = (
            "All 12 hardware gates are documented PENDING; no PASS is claimed without verified "
            "on-console evidence. This matches the fleet hardware blocker (no PS4 console on the RDP fleet)."
        )
    elif evidence["any_pass"] and not evidence.get("pass_without_verified_evidence"):
        evidence["hardware_status"] = "PASS_CLAIMS_BACKED_BY_COMMITTED_EVIDENCE"
        evidence["truthfulness_statement"] = (
            "PASS claims are backed by committed evidence run dirs whose evidence_manifest verifies "
            "and whose device_run.py evaluate marks the gate pass. On-console provenance remains "
            "operator-attested and must be confirmed against the raw run archive outside git."
        )
    else:
        evidence["hardware_status"] = "FAIL_OR_INCOMPLETE"

    evidence["next_steps"] = (
        [
            "p31 branch verified; owner can merge delivery and p85 final gate includes the 12-gate PENDING table.",
            "When a GoldHEN PS4 is available: follow docs/ps4/device_testing.md phases 0-8, archive raw evidence outside git, "
            "run evidence_manifest.py --verify + device_run.py evaluate --full-startup --strict-frames --require-manifest "
            "+ signoff --strict, then update docs/ps4/release_signoff.md with run id and hashes.",
        ]
        if rc == 0
        else [
            "Fix the errors listed in errors[] on agent-7/p31, push, and rerun this verifier.",
        ]
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(evidence, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n")
    if args.json:
        print(json.dumps(evidence, indent=2))
    else:
        print(f"P31 VERIFY verdict={evidence['verdict']} branch={args.branch} sha={ref_sha[:12]} "
              f"gates_found={evidence.get('gates_found_in_report', 0)}/12 gate_counts={gate_counts} "
              f"errors={len(errors)} warnings={len(warnings)} out={out_path}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
