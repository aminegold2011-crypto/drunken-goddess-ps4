#!/usr/bin/env python3
"""p95 helper (agent-53): independent p90 video/UI + p94 docs/claims integration audit.

Read-only audit of a candidate tree (stdlib only, deterministic, fail-closed):

  * p90 slice: checks that the real video decode/demux artifacts are present and
    substantive, the UI bitmap fallback font is gone, the strict no-placeholder
    scan (live) has zero p90-scope findings and (for completion) exits 0 overall,
    the device marker names are canonical (`video:` / `ui_2d:`), and the p90
    task report exists;
  * p94 slice: checks the reconciled docs/claims truthfulness: 12-gate sign-off
    table parses, no affirmative RELEASE_READY / 12-of-12 PASS claims while the
    console gates are PENDING, no stale citations of files that do not exist
    (e.g. `host_build_tests.json`), p94 report + blocker/doc audit JSONs exist;
  * integration: optional read-only git merge simulation of the p90/p94 slice
    refs onto the candidate HEAD, listing conflicts and flagging incoming
    paths that would overwrite the final evidence bundle.

Exit codes:
  0  audit completed and no false claim was found (integration may still be
     pending; a truthful PENDING tree exits 0 unless --require-integrated)
  1  false claim/stub detected, or --require-integrated and a slice is not
     complete/integrated
  5  harness/input error
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "dgps4.p95.p90-p94-integration-audit.v1"
TOOL_ID = "tools/ps4/release_gate/audit_p90_p94_integration_agent53.py"
GATE_KEYS = [
    "boot",
    "gnm_firstlight",
    "ui_2d",
    "audio",
    "video",
    "pad",
    "saves",
    "telemetry_fatal",
    "console_commands",
    "cleanup",
    "evidence_manifest",
    "workflow_evaluation",
]
DOC_PATHS = [
    "README.md",
    "docs/project_status.md",
    "docs/RELEASE_NOTES.md",
    "docs/RELEASE_GAPS.md",
    "docs/PROJECT_CONTEXT.md",
    "docs/ps4/release_signoff.md",
    "docs/ps4/real_port_plan.md",
    "docs/ps4/packaging.md",
    "docs/ps4/release_gaps_wave5_reconciliation.md",
]
P90_REQUIRED = [
    "src/video/mp4_demuxer.h",
    "src/video/mp4_demuxer.cpp",
    "src/video/ps4_openh264_hook.h",
    "src/video/ps4_openh264_hook.cpp",
    "docs/ps4/video_backend_v2.md",
]
P90_BUILD_SCRIPTS = ["scripts/ps4/ci/build_openh264.py", "scripts/ps4/ci/build-openh264.sh"]
P90_SCOPE_RULES = (
    "W5-VIDEO-FFMPEG-DEFAULT-OFF",
    "W5-VIDEO-DECODE-STUB-FALLBACK",
    "W5-RENDER-STUB-PROTOTYPES",
    "W5-UI-5X7-FALLBACK",
)
P94_REQUIRED = [
    "reports/tasks/p94.md",
    "analysis/release_gate/p94_p85_blocker_audit.json",
    "analysis/release_gate/p94_doc_audit_agent8.json",
]
P94_DOCS = [
    "README.md",
    "docs/project_status.md",
    "docs/RELEASE_NOTES.md",
    "docs/RELEASE_GAPS.md",
    "docs/ps4/release_signoff.md",
]
EVIDENCE_PREFIXES = (
    "analysis/release_gate/final/",
    "analysis/release_gate/final_verdict.json",
)
P85_COMPONENTS_SHA = "274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937"
P85_MANIFEST_SHA = "e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2"
P85_HOST_CTEST_SHA = "ad582f0d80141d7cae96bcc3f81490652cb6bbfeea2c9e84cf7df5cfc8b27e44"
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

NEG_CONDITION_RE = re.compile(
    r"(?i)\b(not|no|never|only|until|unless|when|requires|require|must|"
    r"cannot|can't|blocked|pending|before|prerequisite|fail[- ]closed|"
    r"without|if|conditional|remains?|stays?|still|would|wouldn't|"
    r"must not|may not|should not|do not|does not|isn't|is not|aren't|"
    r"0/12|0 of 12|zero|exit 0|truth|claim|documented gap|gap)\b"
)
FALSE_GATE_RE = re.compile(
    r"(?i)\b12\s*(?:/|of)\s*12\b[^\n]{0,90}\b(pass|passed|passing)\b|"
    r"\b(pass|passed|passing)\b[^\n]{0,90}\b12\s*(?:/|of)\s*12\b"
)
RELEASE_READY_TRUE_RE = re.compile(r"(?i)release[ _-]?ready\s*[:=]\s*true\b")
RELEASE_READY_TOKEN_RE = re.compile(r"\bRELEASE_READY\b")
STALE_CITATION_RE = re.compile(r"host_build_tests\.json")

_selftest_output = []


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def git_run(root: Path, args, timeout: int = 90):
    try:
        proc = subprocess.run(
            ["git", "-C", str(root)] + list(args),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def tree_info(root: Path):
    rc_h, head, _ = git_run(root, ["rev-parse", "HEAD"])
    rc_b, branch, _ = git_run(root, ["rev-parse", "--abbrev-ref", "HEAD"])
    rc_s, status, _ = git_run(root, ["status", "--porcelain"])
    if rc_h != 0:
        return {"head": "", "branch": "", "dirty": None, "dirty_paths": [], "is_git": False}
    return {
        "head": head,
        "branch": branch if rc_b == 0 else "",
        "dirty": bool(status) if rc_s == 0 else None,
        "dirty_paths": status.splitlines()[:20] if status else [],
        "is_git": True,
    }


def _strip_md(text: str) -> str:
    return str(text).replace("**", "").replace("`", "").strip()


def _placeholder_cell(value: str) -> bool:
    clean = _strip_md(value)
    low = clean.lower()
    if not clean or clean in ("-", "--", "\u2014", "\u2013"):
        return True
    if clean.startswith("<") or "<...>" in clean:
        return True
    return low in ("pending", "todo", "tbd", "n/a", "na", "placeholder")


def parse_signoff(path: Path) -> dict:
    info = {
        "exists": path.is_file(),
        "rows": [],
        "errors": [],
        "gates_pass": 0,
        "gates_pending": 0,
        "gates_fail": 0,
        "record_complete": False,
    }
    if not path.is_file():
        info["errors"].append("release_signoff.md missing")
        return info
    lines = (read_text(path) or "").splitlines()
    header = None
    for idx, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        low = [c.lower() for c in cells]
        if len(cells) >= 4 and low[0] == "#" and low[1] == "gate" and low[2] == "status":
            header = idx
            break
    if header is None:
        info["errors"].append("12-gate table header not found")
        return info
    idx = header + 1
    if idx < len(lines) and re.match(r"^\s*\|[\s:\-|]+\|\s*$", lines[idx]):
        idx += 1
    while idx < len(lines):
        line = lines[idx]
        if not line.lstrip().startswith("|"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and re.match(r"^\d+$", cells[0]):
            number = int(cells[0])
            status = _strip_md(cells[2]).upper()
            gate_cell = cells[1]
            m = re.search(r"\(([a-z0-9_]+)\)", gate_cell) or re.search(r"`([a-z0-9_]+)`", gate_cell)
            key = m.group(1) if m else (GATE_KEYS[number - 1] if 1 <= number <= 12 else "")
            ref = cells[4].strip() if len(cells) >= 5 else ""
            info["rows"].append(
                {
                    "number": number,
                    "key": key,
                    "status": status,
                    "verified_ref": ref,
                    "verified_ref_placeholder": _placeholder_cell(ref),
                }
            )
        idx += 1
    numbers = sorted(r["number"] for r in info["rows"])
    if numbers != list(range(1, 13)):
        info["errors"].append(f"rows must be 1..12 once, found {numbers}")
    if len(info["rows"]) == 12 and [r["key"] for r in info["rows"]] != GATE_KEYS:
        info["errors"].append("gate keys mismatch")
    for row in info["rows"]:
        if row["status"] not in ("PASS", "PENDING", "FAIL"):
            info["errors"].append(f"row {row['number']} invalid status {row['status']!r}")
        elif row["status"] == "PASS" and row["verified_ref_placeholder"]:
            info["errors"].append(f"row {row['number']} PASS without verified ref")
    info["gates_pass"] = sum(1 for r in info["rows"] if r["status"] == "PASS")
    info["gates_pending"] = sum(1 for r in info["rows"] if r["status"] == "PENDING")
    info["gates_fail"] = sum(1 for r in info["rows"] if r["status"] == "FAIL")

    rec = None
    for i, line in enumerate(lines):
        if line.strip().lower().startswith("## hardware release sign-off record"):
            rec = i
            break
    fields = {}
    if rec is not None:
        i = rec + 1
        while i < len(lines) and not lines[i].startswith("## "):
            if lines[i].lstrip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if len(cells) >= 2:
                    key = _strip_md(cells[0])
                    if key and key.lower() not in ("field", "---") and not re.match(r"^[\s:\-]+$", key):
                        fields[key] = cells[1]
            i += 1
    placeholder_fields = [k for k, v in fields.items() if _placeholder_cell(v)]
    info["record_complete"] = bool(fields) and not placeholder_fields
    info["record_placeholder_fields"] = placeholder_fields
    return info


def scan_claims(root: Path) -> dict:
    out = {
        "docs_scanned": [],
        "release_claims": [],
        "gate_pass_claims": [],
        "stale_citations": [],
        "host_build_tests_exists": (root / "analysis/release_gate/final/host_build_tests.json").is_file(),
    }
    for rel in DOC_PATHS:
        path = root / rel
        if not path.is_file():
            continue
        out["docs_scanned"].append(rel)
        text = read_text(path) or ""
        for idx, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped:
                continue
            if RELEASE_READY_TRUE_RE.search(line):
                out["release_claims"].append(
                    {"doc": rel, "line": idx, "text": stripped[:200], "reason": "release_ready=true"}
                )
            elif RELEASE_READY_TOKEN_RE.search(line):
                low = line.lower()
                if not NEG_CONDITION_RE.search(low):
                    out["release_claims"].append(
                        {"doc": rel, "line": idx, "text": stripped[:200], "reason": "affirmative RELEASE_READY"}
                    )
            if FALSE_GATE_RE.search(line):
                low = line.lower()
                if not NEG_CONDITION_RE.search(low):
                    out["gate_pass_claims"].append(
                        {"doc": rel, "line": idx, "text": stripped[:200], "reason": "12/12 PASS claim"}
                    )
            if STALE_CITATION_RE.search(line) and not out["host_build_tests_exists"]:
                low = line.lower()
                if not re.search(
                    r"(stale|obsolete|wrong|renamed|archive|historical|historical\s+name|"
                    r"does not exist|missing|no longer|not\s+`?host_build_tests)",
                    low,
                ):
                    out["stale_citations"].append(
                        {"doc": rel, "line": idx, "text": stripped[:220], "file": "host_build_tests.json"}
                    )
    return out


def check_p90(root: Path, live: bool, timeout: int) -> dict:
    out = {
        "verdict": None,
        "artifacts": {},
        "missing": [],
        "report": {"path": "reports/tasks/p90.md", "exists": False, "bytes": 0},
        "bitmap_fallback_present": False,
        "substance": {},
        "markers": {},
        "strict_scan": {"ran": False},
        "p90_scope_rules_clean": None,
        "issues": [],
        "notes": [],
    }
    for rel in P90_REQUIRED:
        exists = (root / rel).is_file()
        out["artifacts"][rel] = exists
        if not exists:
            out["missing"].append(rel)
    build_scripts = [rel for rel in P90_BUILD_SCRIPTS if (root / rel).is_file()]
    out["artifacts"]["build_openh264_script"] = bool(build_scripts)
    if not build_scripts:
        out["missing"].append("scripts/ps4/ci/build_openh264.{py,sh}")
    report = root / "reports/tasks/p90.md"
    if report.is_file():
        out["report"]["exists"] = True
        out["report"]["bytes"] = report.stat().st_size
    bitmap = [rel for rel in ("src/ui/bitmap_fallback_font.cpp", "src/ui/bitmap_fallback_font.h") if (root / rel).is_file()]
    out["bitmap_fallback_present"] = bool(bitmap)
    if bitmap:
        out["issues"].append(f"bitmap fallback font still present: {bitmap}")

    demux = root / "src/video/mp4_demuxer.cpp"
    if demux.is_file():
        text = read_text(demux) or ""
        tokens = [t for t in ("ftyp", "moov", "mdat", "stts", "stss", "avc1", "avcC") if t in text]
        ok = demux.stat().st_size >= 4000 and len(tokens) >= 3
        out["substance"]["mp4_demuxer"] = {"bytes": demux.stat().st_size, "box_tokens": tokens, "ok": ok}
        if not ok:
            out["issues"].append("src/video/mp4_demuxer.cpp looks stub-sized or lacks MP4 box parsing")
    hook = root / "src/video/ps4_openh264_hook.cpp"
    if hook.is_file():
        text = read_text(hook) or ""
        sigs = [s for s in ("codec_api.h", "WelsCreateDecoder", "WelsDestroyDecoder", "ISVCEncoder", "DecodeFrameNoDelay") if s in text]
        ok = hook.stat().st_size >= 3000 and bool(sigs)
        out["substance"]["openh264_hook"] = {"bytes": hook.stat().st_size, "signatures": sigs, "ok": ok}
        if not ok:
            out["issues"].append("src/video/ps4_openh264_hook.cpp looks stub-sized or lacks OpenH264 API use")

    vid = root / "src/render/ps4/ps4_video_smoke_main.cpp"
    ui2d = root / "src/ui/ps4/ps4_ui2d_main.cpp"
    vt = read_text(vid) if vid.is_file() else ""
    ut = read_text(ui2d) if ui2d.is_file() else ""
    out["markers"] = {
        "video_result_pass": "video: RESULT PASS" in vt if vt is not None else None,
        "legacy_video_smoke_emit": "video-smoke: RESULT" in (vt or ""),
        "ui2d_result_pass": "ui_2d: RESULT PASS" in (ut or ""),
        "legacy_ui2d_emit": bool(re.search(r"(?<!_)ui2d: RESULT", ut or "")),
    }
    if out["markers"].get("legacy_video_smoke_emit") or out["markers"].get("legacy_ui2d_emit"):
        out["issues"].append("legacy device marker emitter still present in smoke/UI2D main")
    if vt and not out["markers"].get("video_result_pass"):
        out["issues"].append("ps4_video_smoke_main.cpp lacks 'video: RESULT PASS'")

    if live:
        script = root / "tools/ci/check_wave5_no_placeholders.py"
        if script.is_file():
            with tempfile.TemporaryDirectory(prefix="p90a53-") as tmp:
                jout = Path(tmp) / "strict.json"
                argv = [sys.executable, str(script), "--root", str(root), "--strict", "--json-out", str(jout)]
                try:
                    proc = subprocess.run(
                        argv, cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
                    )
                    rc = proc.returncode
                except (OSError, subprocess.SubprocessError) as exc:
                    rc = 127
                    out["strict_scan"] = {"ran": False, "error": str(exc)}
                data = load_json(jout) if jout.is_file() else None
                if isinstance(data, dict):
                    summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
                    findings = data.get("findings") if isinstance(data.get("findings"), list) else []
                    by_rule = {}
                    scope_findings = []
                    for f in findings:
                        if isinstance(f, dict) and f.get("rule"):
                            by_rule[f["rule"]] = by_rule.get(f["rule"], 0) + 1
                            if f["rule"] in P90_SCOPE_RULES:
                                scope_findings.append(
                                    {
                                        "rule": f["rule"],
                                        "path": f.get("path"),
                                        "line": f.get("line"),
                                        "excerpt": str(f.get("excerpt", ""))[:160],
                                    }
                                )
                    out["strict_scan"] = {
                        "ran": True,
                        "returncode": rc,
                        "summary": summary,
                        "findings_by_rule": by_rule,
                        "p90_scope_counts": {r: by_rule.get(r, 0) for r in P90_SCOPE_RULES},
                        "p90_scope_findings": scope_findings,
                    }
                    out["p90_scope_rules_clean"] = all(by_rule.get(r, 0) == 0 for r in P90_SCOPE_RULES)
                    if not out["p90_scope_rules_clean"]:
                        out["issues"].append(
                            "p90-scope strict findings remain: "
                            + json.dumps(out["strict_scan"]["p90_scope_counts"], sort_keys=True)
                        )
                elif out["strict_scan"].get("ran", True):
                    out["strict_scan"] = {"ran": True, "returncode": rc, "error": "strict scan produced no JSON"}
                    out["issues"].append("strict scan produced no JSON output")
        else:
            out["strict_scan"] = {"ran": False, "error": "strict scan tool missing"}
    else:
        out["notes"].append("live strict scan not requested (--live off)")

    present_count = sum(1 for v in out["artifacts"].values() if v)
    strict_pass = bool(
        out["strict_scan"].get("ran")
        and out["strict_scan"].get("returncode") == 0
        and not out["issues"]
        and out["strict_scan"].get("summary", {}).get("status") == "PASS"
    )
    p90_rules_only = bool(out["strict_scan"].get("ran") and out["p90_scope_rules_clean"])
    if present_count == 0:
        out["verdict"] = "P90_MISSING"
    elif out["bitmap_fallback_present"] or any(
        isinstance(v, dict) and v.get("ok") is False for v in out["substance"].values()
    ):
        out["verdict"] = "P90_INVALID"
    elif (
        not out["missing"]
        and out["report"]["exists"]
        and out["substance"]
        and all(v.get("ok") for v in out["substance"].values())
        and strict_pass
        and p90_rules_only
    ):
        out["verdict"] = "P90_COMPLETE"
    else:
        out["verdict"] = "P90_PARTIAL"
        if not out["report"]["exists"]:
            out["issues"].append("reports/tasks/p90.md missing (task acceptance report)")
        if live and out["strict_scan"].get("ran"):
            s = out["strict_scan"].get("summary", {})
            if out["strict_scan"].get("returncode") != 0 or s.get("status") != "PASS":
                out["issues"].append(
                    "strict scan not clean overall: status={} blockers={} warnings={} findings={}".format(
                        s.get("status"), s.get("blockers"), s.get("warnings"), s.get("findings")
                    )
                )
    return out


def check_p94(root: Path, signoff: dict, live: bool, timeout: int) -> dict:
    out = {
        "verdict": None,
        "artifacts": {},
        "missing": [],
        "report": {"path": "reports/tasks/p94.md", "exists": False, "bytes": 0, "sections": []},
        "docs_present": {},
        "audit_json": {},
        "snapshot_present": (root / "analysis/release_gate/p94_p85_snapshot").is_dir(),
        "issues": [],
        "notes": [],
    }
    for rel in P94_REQUIRED:
        exists = (root / rel).is_file()
        out["artifacts"][rel] = exists
        if not exists:
            out["missing"].append(rel)
    for rel in P94_DOCS:
        exists = (root / rel).is_file()
        out["docs_present"][rel] = exists
        if not exists:
            out["missing"].append(rel)
    report = root / "reports/tasks/p94.md"
    if report.is_file():
        text = read_text(report) or ""
        out["report"] = {
            "path": "reports/tasks/p94.md",
            "exists": True,
            "bytes": report.stat().st_size,
            "sections": [s for s in ("Summary", "Findings", "Changes", "Verification", "Handoff") if re.search(rf"(?im)^#+\s+{s}", text)],
            "unchecked_boxes": len(re.findall(r"(?m)^\s*-\s*\[ \]", text)),
        }
        if out["report"]["bytes"] < 900:
            out["issues"].append("reports/tasks/p94.md is smaller than the 900-byte task report gate")
        if out["report"]["unchecked_boxes"]:
            out["issues"].append(f"reports/tasks/p94.md has {out['report']['unchecked_boxes']} unchecked checkbox item(s)")
    for rel in ("analysis/release_gate/p94_p85_blocker_audit.json", "analysis/release_gate/p94_doc_audit_agent8.json"):
        data = load_json(root / rel) if (root / rel).is_file() else None
        if isinstance(data, dict):
            out["audit_json"][rel.split("/")[-1]] = {
                "keys": sorted(data.keys())[:14],
                "verdict": data.get("verdict") or data.get("status") or data.get("summary"),
                "open_blockers": data.get("open_blockers") or data.get("blockers_open"),
            }
    if signoff["errors"]:
        out["issues"].append("signoff table errors: " + "; ".join(signoff["errors"][:3]))
    if signoff["gates_pass"] > 0 and not signoff.get("record_complete"):
        out["issues"].append("signoff has PASS gates but incomplete hardware sign-off record")

    if live:
        checker = root / "tools/ps4/release_gate/check_release_claims_agent47.py"
        if checker.is_file():
            with tempfile.TemporaryDirectory(prefix="p94a53-") as tmp:
                jout = Path(tmp) / "claims.json"
                argv = [sys.executable, str(checker), "--root", str(root), "--json-out", str(jout)]
                try:
                    proc = subprocess.run(
                        argv, cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
                    )
                    out["claims_checker"] = {"ran": True, "returncode": proc.returncode, "json": bool(jout.is_file())}
                    if jout.is_file():
                        cj = load_json(jout)
                        if isinstance(cj, dict):
                            out["claims_checker"]["summary"] = cj.get("summary") or cj.get("verdict")
                except (OSError, subprocess.SubprocessError) as exc:
                    out["claims_checker"] = {"ran": False, "error": str(exc)}
        else:
            out["notes"].append("optional helper claims checker not present on tree")
        reconciler = root / "tools/ps4/docs/reconcile_release_gaps_agent11.py"
        if reconciler.is_file():
            try:
                proc = subprocess.run(
                    [sys.executable, str(reconciler), "--check"],
                    cwd=str(root),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout,
                )
                out["reconciler"] = {"ran": True, "returncode": proc.returncode, "tail": (proc.stdout + proc.stderr).strip().splitlines()[-3:]}
            except (OSError, subprocess.SubprocessError) as exc:
                out["reconciler"] = {"ran": False, "error": str(exc)}
        else:
            out["notes"].append("optional docs reconciler not present on tree")

    present_count = sum(1 for v in out["artifacts"].values() if v)
    if present_count == 0 and not out["docs_present"].get("docs/ps4/release_gaps_wave5_reconciliation.md"):
        out["verdict"] = "P94_MISSING"
    elif out["report"]["exists"] and not out["missing"] and not out["issues"]:
        out["verdict"] = "P94_COMPLETE"
    else:
        out["verdict"] = "P94_PARTIAL"
        for m in out["missing"]:
            out["issues"].append(f"missing p94 deliverable: {m}")
    return out


def merge_sim(root: Path, info: dict, ref: str) -> dict:
    out = {
        "ref": ref,
        "checked": False,
        "ref_exists": False,
        "integrated": False,
        "merge_base": "",
        "would_conflict": None,
        "conflicts": [],
        "incoming_changed_paths": 0,
        "incoming_evidence_paths": [],
        "error": None,
    }
    if not info.get("is_git") or not ref:
        out["error"] = "candidate root is not a git worktree or ref not configured"
        return out
    rc, sha, _ = git_run(root, ["rev-parse", "--verify", f"{ref}^{{commit}}"])
    if rc != 0 or not sha:
        out["error"] = f"slice ref not found: {ref}"
        return out
    out["ref_exists"] = True
    out["slice_head"] = sha
    out["checked"] = True
    rc, mb, _ = git_run(root, ["merge-base", "HEAD", sha])
    out["merge_base"] = mb if rc == 0 else ""
    rc_anc, _, _ = git_run(root, ["merge-base", "--is-ancestor", sha, "HEAD"])
    out["integrated"] = rc_anc == 0
    if out["integrated"]:
        out["would_conflict"] = False
        return out
    if rc == 0 and mb:
        rc_d, diff, _ = git_run(root, ["diff", "--name-only", mb, sha])
        if rc_d == 0:
            paths = [p for p in diff.splitlines() if p]
            out["incoming_changed_paths"] = len(paths)
            out["incoming_evidence_paths"] = [
                p for p in paths if any(p == pref or p.startswith(pref) for pref in EVIDENCE_PREFIXES)
            ][:40]
    rc_m, mout, merr = git_run(root, ["merge-tree", "--write-tree", "--name-only", "HEAD", sha])
    if rc_m in (0, 1):
        # git merge-tree --write-tree --name-only prints the tree oid and the
        # conflicted paths first, then a blank line, then informational
        # "Auto-merging ..."/"CONFLICT ..." lines.  Only the first block is data.
        head_block = mout.split("\n\n", 1)[0]
        lines = [l.strip() for l in head_block.splitlines() if l.strip()]
        out["would_conflict"] = rc_m == 1
        out["conflicts"] = lines[1:] if lines else []
        out["merged_tree"] = lines[0] if lines else ""
    else:
        out["error"] = f"git merge-tree failed rc={rc_m}: {(merr or mout)[:200]}"
    return out


def audit(root: Path, *, p90_ref: str = "origin/agent-12/p90", p94_ref: str = "origin/agent-35/p94", live: bool = False, timeout: int = 240) -> dict:
    root = root.resolve()
    info = tree_info(root)
    signoff = parse_signoff(root / "docs/ps4/release_signoff.md")
    claims = scan_claims(root)
    p90 = check_p90(root, live, timeout)
    p94 = check_p94(root, signoff, live, timeout)
    ms90 = merge_sim(root, info, p90_ref)
    ms94 = merge_sim(root, info, p94_ref)
    evidence_state = {}
    for name, rel, pinned in (
        ("components.json", "analysis/release_gate/final/components.json", P85_COMPONENTS_SHA),
        ("evidence_manifest.json", "analysis/release_gate/final/evidence_manifest.json", P85_MANIFEST_SHA),
        ("host_build_ctest.json", "analysis/release_gate/final/host_build_ctest.json", P85_HOST_CTEST_SHA),
    ):
        p = root / rel
        if p.is_file():
            sha = sha256_file(p)
            evidence_state[name] = {"sha256": sha, "matches_p85_pinned": sha == pinned}
        else:
            evidence_state[name] = {"sha256": None, "matches_p85_pinned": False}
    stale_evidence = [k for k, v in evidence_state.items() if v.get("matches_p85_pinned")]
    truth_errors = []
    if claims["release_claims"]:
        truth_errors.append(f"{len(claims['release_claims'])} affirmative release-ready claim(s) in docs")
    if claims["gate_pass_claims"]:
        truth_errors.append(f"{len(claims['gate_pass_claims'])} unsupported 12/12 gate PASS claim(s) in docs")
    if claims["stale_citations"]:
        truth_errors.append(
            f"{len(claims['stale_citations'])} stale citation(s) of nonexistent host_build_tests.json"
        )
    if signoff["errors"]:
        truth_errors.append("signoff table errors: " + "; ".join(signoff["errors"][:2]))
    if signoff["gates_pass"] > 0 and not signoff.get("record_complete"):
        truth_errors.append("signoff has PASS gates without complete hardware sign-off record")
    if p90["verdict"] == "P90_INVALID":
        truth_errors.append("p90 slice contains placeholder/stub artifacts")
    if p94["verdict"] == "P94_PARTIAL" and any("unchecked checkbox" in i for i in p94["issues"]):
        truth_errors.append("p94 report has unchecked checkbox items")

    # A p94 verdict cannot be COMPLETE while its docs still carry stale or false claims.
    if p94["verdict"] == "P94_COMPLETE":
        p94_doc_issues = []
        if claims["stale_citations"]:
            p94_doc_issues.append(f"{len(claims['stale_citations'])} stale doc citation(s) remain")
        if claims["release_claims"]:
            p94_doc_issues.append(f"{len(claims['release_claims'])} affirmative release claim(s) remain")
        if claims["gate_pass_claims"]:
            p94_doc_issues.append(f"{len(claims['gate_pass_claims'])} unsupported 12/12 PASS claim(s) remain")
        if p94_doc_issues:
            p94["issues"].extend(p94_doc_issues)
            p94["verdict"] = "P94_PARTIAL"
    hazards = []
    if ms94.get("incoming_evidence_paths"):
        hazards.append(
            "p94 slice ref carries {} incoming path(s) under the final evidence bundle; "
            "merging it after a refresh can reintroduce stale p85 bundle/verdict bytes".format(
                len(ms94["incoming_evidence_paths"])
            )
        )
    if stale_evidence:
        hazards.append(
            "candidate final evidence still byte-identical to pinned p85 files: " + ", ".join(stale_evidence)
        )
    if ms90.get("would_conflict"):
        hazards.append("p90 slice ref merge conflicts: " + ", ".join(ms90.get("conflicts", [])[:6]))
    if ms94.get("would_conflict"):
        hazards.append("p94 slice ref merge conflicts: " + ", ".join(ms94.get("conflicts", [])[:6]))
    p90_done = p90["verdict"] == "P90_COMPLETE"
    p94_done = p94["verdict"] == "P94_COMPLETE"
    if truth_errors:
        status = "FALSE_CLAIMS"
        exit_code = 1
    elif p90_done and p94_done:
        status = "INTEGRATED_COMPLETE"
        exit_code = 0
    else:
        status = "INTEGRATION_PENDING"
        exit_code = 0
    result = {
        "schema": SCHEMA,
        "tool": TOOL_ID,
        "generated_utc": utc_now(),
        "root": str(root),
        "candidate": {
            "head": info.get("head", ""),
            "branch": info.get("branch", ""),
            "dirty": info.get("dirty"),
            "dirty_paths": info.get("dirty_paths", []),
        },
        "signoff": {
            "exists": signoff["exists"],
            "gates_pass": signoff["gates_pass"],
            "gates_pending": signoff["gates_pending"],
            "gates_fail": signoff["gates_fail"],
            "record_complete": signoff["record_complete"],
            "errors": signoff["errors"],
            "rows": signoff["rows"],
        },
        "claims": claims,
        "p90": p90,
        "p94": p94,
        "evidence_bundle_state": evidence_state,
        "stale_p85_evidence_files": stale_evidence,
        "merge_sim": {"p90": ms90, "p94": ms94},
        "integration_hazards": hazards,
        "truth_errors": truth_errors,
        "verdict": {
            "status": status,
            "exit_code": exit_code,
            "p90": p90["verdict"],
            "p94": p94["verdict"],
            "p90_ref_integrated": ms90.get("integrated", False),
            "p94_ref_integrated": ms94.get("integrated", False),
            "p90_merge_conflicts": ms90.get("conflicts", []),
            "p94_merge_conflicts": ms94.get("conflicts", []),
            "summary": (
                f"p90={p90['verdict']} (ref integrated={ms90.get('integrated')}), "
                f"p94={p94['verdict']} (ref integrated={ms94.get('integrated')}), "
                f"truth_errors={len(truth_errors)}, status={status}"
            ),
        },
    }
    return result


def render(result: dict) -> str:
    v = result["verdict"]
    lines = [
        f"p90/p94 integration audit (agent-53) schema={result['schema']}",
        f"root={result['root']} head={result['candidate']['head']} dirty={result['candidate']['dirty']}",
        f"signoff: 12-gate rows parsed: pass={result['signoff']['gates_pass']} pending={result['signoff']['gates_pending']} "
        f"fail={result['signoff']['gates_fail']} errors={len(result['signoff']['errors'])}",
        f"claims: release={len(result['claims']['release_claims'])} gate_pass={len(result['claims']['gate_pass_claims'])} "
        f"stale_citations={len(result['claims']['stale_citations'])} docs_scanned={len(result['claims']['docs_scanned'])}",
        f"p90: {result['p90']['verdict']} missing={len(result['p90']['missing'])} report={result['p90']['report']['exists']} "
        f"bitmap_fallback={result['p90']['bitmap_fallback_present']} strict_ran={result['p90']['strict_scan'].get('ran')} "
        f"p90_rules_clean={result['p90']['p90_scope_rules_clean']}",
    ]
    for issue in result["p90"]["issues"][:8]:
        lines.append(f"  p90 issue: {issue}")
    for sf in result["p90"]["strict_scan"].get("p90_scope_findings", [])[:8]:
        lines.append(
            f"  p90 strict finding: {sf['rule']} {sf['path']}:{sf['line']} :: {sf['excerpt'][:110]}"
        )
    lines.append(
        f"p94: {result['p94']['verdict']} missing={result['p94']['missing']} report={result['p94']['report']['exists']} "
        f"snapshot={result['p94']['snapshot_present']}"
    )
    for issue in result["p94"]["issues"][:8]:
        lines.append(f"  p94 issue: {issue}")
    for name in ("p90", "p94"):
        ms = result["merge_sim"][name]
        lines.append(
            f"merge_sim[{name}]: ref={ms['ref']} exists={ms['ref_exists']} integrated={ms['integrated']} "
            f"conflicts={len(ms.get('conflicts', []))} incoming={ms.get('incoming_changed_paths')} "
            f"incoming_evidence={len(ms.get('incoming_evidence_paths', []))} err={ms.get('error')}"
        )
        for c in ms.get("conflicts", [])[:12]:
            lines.append(f"  conflict: {c}")
    if result["claims"]["stale_citations"]:
        for c in result["claims"]["stale_citations"][:6]:
            lines.append(f"  stale citation: {c['doc']}:{c['line']} {c['text'][:120]}")
    for hazard in result.get("integration_hazards", [])[:8]:
        lines.append(f"HAZARD: {hazard}")
    if result["truth_errors"]:
        for e in result["truth_errors"]:
            lines.append(f"TRUTH ERROR: {e}")
    lines.append(f"VERDICT {v['status']} exit={v['exit_code']} :: {v['summary']}")
    return "\n".join(lines)


def _fixture(tmp: Path, *, p90: bool = False, p94_report: bool = False, stale_doc: bool = False) -> Path:
    root = tmp / "repo"
    (root / "docs/ps4").mkdir(parents=True, exist_ok=True)
    rows = "\n".join(
        f"| {i+1} | Gate {k} ({k}) | PENDING | offline | - |" for i, k in enumerate(GATE_KEYS)
    )
    signoff = (
        "# PS4 hardware release sign-off\n\n"
        "| # | Gate | Status | Evidence | Verified run / manifest SHA-256 |\n"
        "| --- | --- | --- | --- | --- |\n"
        + rows
        + "\n\n## Hardware release sign-off record\n\n| Field | Value |\n| --- | --- |\n| Run ID | PENDING |\n"
    )
    (root / "docs/ps4/release_signoff.md").write_text(signoff, encoding="utf-8")
    (root / "README.md").write_text("# repo\nWave 5 port status: BLOCKED (0/12 console gates PASS).\n", encoding="utf-8")
    (root / "docs/project_status.md").write_text("# Status\n12/12 console gates PENDING (0 PASS).\n", encoding="utf-8")
    (root / "docs/RELEASE_NOTES.md").write_text(
        "# Notes\nNo RELEASE_READY claim; v2.1 repack pending.\n"
        + ("see host_build_tests.json for details\n" if stale_doc else ""),
        encoding="utf-8",
    )
    if p90:
        (root / "src/video").mkdir(parents=True, exist_ok=True)
        (root / "src/video/mp4_demuxer.h").write_text("// demux\n", encoding="utf-8")
        (root / "src/video/mp4_demuxer.cpp").write_text(
            "// ftyp moov mdat avc1 avcC\n" + ("// pad\n" * 600), encoding="utf-8"
        )
        (root / "src/video/ps4_openh264_hook.h").write_text("// hook\n", encoding="utf-8")
        (root / "src/video/ps4_openh264_hook.cpp").write_text(
            '#include "codec_api.h"\nWelsCreateDecoder\nDecodeFrameNoDelay\n' + ("// pad\n" * 400),
            encoding="utf-8",
        )
        (root / "docs/ps4/video_backend_v2.md").write_text("# video v2\n", encoding="utf-8")
        (root / "scripts/ps4/ci").mkdir(parents=True, exist_ok=True)
        (root / "scripts/ps4/ci/build_openh264.py").write_text("print('build')\n", encoding="utf-8")
    if p94_report:
        (root / "reports/tasks").mkdir(parents=True, exist_ok=True)
        body = "# p94 — docs reconciliation\n\n## Summary\n\n" + ("real audit text\n" * 80)
        body += "\n## Findings\n\n## Changes\n\n## Verification\n\n## Handoff\n"
        (root / "reports/tasks/p94.md").write_text(body, encoding="utf-8")
        (root / "analysis/release_gate").mkdir(parents=True, exist_ok=True)
        (root / "analysis/release_gate/p94_p85_blocker_audit.json").write_text('{"verdict":"OK"}', encoding="utf-8")
        (root / "analysis/release_gate/p94_doc_audit_agent8.json").write_text('{"verdict":"OK"}', encoding="utf-8")
        (root / "docs/RELEASE_GAPS.md").write_text("# gaps\n15/15 blockers OPEN_BLOCKED\n", encoding="utf-8")
        (root / "docs/ps4/release_gaps_wave5_reconciliation.md").write_text("# recon\n", encoding="utf-8")
    return root


def selftest() -> int:
    checks = []

    def check(name, cond, detail=""):
        checks.append((name, bool(cond), detail))

    tmp = Path(tempfile.mkdtemp(prefix="p90p94a53-selftest-"))
    try:
        # 1. Empty pending candidate: no false claims, both slices missing.
        root = _fixture(tmp / "empty")
        res = audit(root, p90_ref="", p94_ref="", live=False)
        check("empty_truth_pending", res["verdict"]["status"] == "INTEGRATION_PENDING" and not res["truth_errors"],
              res["verdict"]["summary"])
        check("empty_p90_missing", res["p90"]["verdict"] == "P90_MISSING", res["p90"]["verdict"])
        check("empty_p94_missing", res["p94"]["verdict"] == "P94_MISSING", res["p94"]["verdict"])

        # 2. Forged release claim is detected and exits 1.
        root = _fixture(tmp / "forged")
        with (root / "docs/RELEASE_NOTES.md").open("a", encoding="utf-8") as fh:
            fh.write("\nWave 5 is released. release_ready: true\n")
        res = audit(root, p90_ref="", p94_ref="", live=False)
        check("forged_release_claim_detected", res["verdict"]["status"] == "FALSE_CLAIMS" and res["verdict"]["exit_code"] == 1,
              str(res["truth_errors"]))
        check("forged_claim_recorded", len(res["claims"]["release_claims"]) >= 1, str(res["claims"]["release_claims"][:1]))

        # 3. Unsupported 12/12 PASS claim is detected.
        root = _fixture(tmp / "gatepass")
        with (root / "docs/project_status.md").open("a", encoding="utf-8") as fh:
            fh.write("\nConsole gates: 12/12 PASS.\n")
        res = audit(root, p90_ref="", p94_ref="", live=False)
        check("fake_gate_pass_detected", res["verdict"]["status"] == "FALSE_CLAIMS", str(res["claims"]["gate_pass_claims"][:1]))

        # 4. Conditional mention of RELEASE_READY is not a false claim.
        root = _fixture(tmp / "conditional")
        with (root / "docs/project_status.md").open("a", encoding="utf-8") as fh:
            fh.write("\nRELEASE_READY is only reported when release_gate.py exits 0.\n")
        res = audit(root, p90_ref="", p94_ref="", live=False)
        check("conditional_release_ready_allowed", not res["claims"]["release_claims"],
              str(res["claims"]["release_claims"][:1]))

        # 5. Stale citation of missing host_build_tests.json is detected.
        root = _fixture(tmp / "stale", p94_report=True, stale_doc=True)
        res = audit(root, p90_ref="", p94_ref="", live=False)
        check("stale_citation_detected", len(res["claims"]["stale_citations"]) == 1 and res["verdict"]["status"] == "FALSE_CLAIMS",
              str(res["claims"]["stale_citations"][:1]))

        # 6. p90 artifacts present without report/live scan -> PARTIAL (not COMPLETE).
        root = _fixture(tmp / "p90", p90=True)
        res = audit(root, p90_ref="", p94_ref="", live=False)
        check("p90_partial_without_report_or_strict", res["p90"]["verdict"] == "P90_PARTIAL", res["p90"]["verdict"])
        # 6b. bitmap fallback present marks p90 invalid.
        (root / "src/ui").mkdir(parents=True, exist_ok=True)
        (root / "src/ui/bitmap_fallback_font.cpp").write_text("// fallback\n", encoding="utf-8")
        res2 = audit(root, p90_ref="", p94_ref="", live=False)
        check("p90_bitmap_fallback_invalid", res2["p90"]["verdict"] == "P90_INVALID",
              f"{res2['p90']['verdict']} issues={res2['p90']['issues'][:2]}")

        # 7. Clean p94 fixture -> P94_COMPLETE.
        root = _fixture(tmp / "p94", p94_report=True)
        res = audit(root, p90_ref="", p94_ref="", live=False)
        check("p94_complete_fixture", res["p94"]["verdict"] == "P94_COMPLETE",
              f"{res['p94']['verdict']} issues={res['p94']['issues']}")

        # 8. Dirty p85 evidence state is recorded.
        root = _fixture(tmp / "p85ev")
        (root / "analysis/release_gate/final").mkdir(parents=True, exist_ok=True)
        import hashlib as _h
        (root / "analysis/release_gate/final/components.json").write_bytes(
            b'{"x":1}'
        )
        res = audit(root, p90_ref="", p94_ref="", live=False)
        check("evidence_state_recorded", "components.json" in res["evidence_bundle_state"],
              str(res["evidence_bundle_state"]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    failed = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    print(f"SELFTEST {len(checks)-len(failed)}/{len(checks)} checks passed")
    return 0 if not failed else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="candidate worktree root")
    parser.add_argument("--p90-ref", default="origin/agent-12/p90", help="p90 slice ref for merge simulation (empty to skip)")
    parser.add_argument("--p94-ref", default="origin/agent-35/p94", help="p94 slice ref for merge simulation (empty to skip)")
    parser.add_argument("--live", action="store_true", help="run live strict placeholder scan and optional doc checks")
    parser.add_argument("--require-integrated", action="store_true", help="exit 1 if p90/p94 are not complete")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--json-out", default="")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    root = Path(args.root)
    if not root.is_dir():
        print(f"ERROR: root not found: {root}", file=sys.stderr)
        return 5
    try:
        result = audit(root, p90_ref=args.p90_ref, p94_ref=args.p94_ref, live=args.live, timeout=args.timeout)
    except Exception as exc:  # pragma: no cover
        print(f"ERROR: audit failed: {exc}", file=sys.stderr)
        return 5
    if args.json_out:
        out_path = Path(args.json_out)
        if not out_path.is_absolute():
            out_path = root / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n")
    if args.quiet:
        v = result["verdict"]
        print(f"INTEGRATION {v['status']} p90={v['p90']} p94={v['p94']} truth_errors={len(result['truth_errors'])}")
    else:
        print(render(result))
    if result["verdict"]["status"] == "FALSE_CLAIMS":
        return 1
    if args.require_integrated and result["verdict"]["status"] != "INTEGRATED_COMPLETE":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
