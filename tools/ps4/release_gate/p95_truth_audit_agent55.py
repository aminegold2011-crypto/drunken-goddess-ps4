#!/usr/bin/env python3
"""p95 independent truth/evidence + strict placeholder audit (agent-55, row P95-10).

Fail-closed auditor for a p95 candidate tree. It does NOT trust committed
evidence or reports: it reruns the live gates, recomputes file pins, inspects
ELF bytes for the host-path shader default defect, checks slice ancestry,
compares freshly produced traces with the committed golden, and derives a
truthful 15-blocker closure table (P85-B01..B15) from the observed outputs.

Verdict is RELEASE_READY (exit 0) only when every live gate exits 0, all 12
console gates are verified PASS, a final single-file v2.1 PKG is present and
bound to a clean ELF, and all 15 blockers are CLOSED. Otherwise BLOCKED (exit 2).
Input/usage errors exit 1.

Purely standard-library Python 3.8+; no network access.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.p95-truth-audit/1"
TOOL = "tools/ps4/release_gate/p95_truth_audit_agent55.py"

BAD_ELF_SHA = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
FIXED_ELF_SHA = "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208"
BAD_ELF_BYTES = 8424520
FIXED_ELF_BYTES = 8424520

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        119926,
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457,
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    ),
    "analysis/video/video_inventory.json": (
        491557,
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    ),
}

# Final slice heads to check for freshness/ancestry on the candidate tree.
SLICES = [
    ("p87", "origin/agent-50/p87", "385fbe40a29e99262612b801a440b06528920ec8"),
    ("p89", "origin/agent-34/p89", "890d7b8bceefdf1aeaf585f7be9f4bef2dd9d792"),
    ("p92", "origin/agent-48/p92", "078516f5b2bb18b582b5f602115b110b82889f88"),
    ("p94", "origin/agent-35/p94", "b4b9ec5624387b9de6a8acc46826305d808022c2"),
    ("p16", "origin/agent-60/p16", "5a820621175c23d5402cbf2f92e7d5d2a93b5670"),
    ("p20", "origin/agent-44/p20", "4838870172f38f0925c02722a5799bccef1c88cc"),
]

P85_BLOCKER_TEXT = {
    "P85-B01": ("release_artifacts",
                "published PKG v2 embeds p21 ELF 796913c1 with no p29 markers/p28 runtime: v2.1 repack required"),
    "P85-B02": ("release_artifacts",
                "0/12 console hardware sign-off gates PASS (all PENDING; no PS4 console run)"),
    "P85-B03": ("parity_original",
                "0 original golden traces / 0 real original-vs-port screenshot pairs; only synthetic fixtures pass"),
    "P85-B04": ("parity_original",
                "p14 parity tool not merged into candidate tree; original game cache not present on this host"),
    "P85-B05": ("no_placeholder",
                "44 blocker + 41 warning wave-5 placeholder/stub findings remain (85 total, 10/10 rules triggered)"),
    "P85-B06": ("p28_runtime",
                "origin/agent-13/p28 WIP with no reports/tasks/p28.md"),
    "P85-B07": ("p28_runtime",
                "ps4_entry.cpp does not wire RuntimeEngine / real-flow host driver (entry audit 2/10)"),
    "P85-B08": ("p28_runtime",
                "p28 recovered runtime modules (RuntimeStateTelemetry, bcs_runtime, scene3d, bcs_save) absent"),
    "P85-B09": ("p28_runtime",
                "no runtime_engine.* or docs/ps4/runtime_entry_v2.md; agent-9 host test not integrated"),
    "P85-B10": ("p30_release",
                "v2.1 repack with final p29+p28 runtime required (published PKG embeds p21 ELF 796913c1)"),
    "P85-B11": ("p30_release",
                "agent-4/p30 @75e5882 unmerged into main 4d32e97"),
    "P85-B12": ("docs_claims",
                "0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence"),
    "P85-B13": ("docs_claims",
                "canonical docs/register reconciliation is branch-local; origin/main retains stale wave-4 claims"),
    "P85-B14": ("docs_claims",
                "66-items dispositions: 37 partially addressed, 7 still open, 9 branch-only, 6 hardware pending"),
    "P85-B15": ("docs_claims",
                "wave-5 parity vs original and no-placeholder criteria unmet"),
}


# --------------------------------------------------------------------------
# basic helpers
# --------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path, limit: int | None = None) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            if limit is None:
                return fh.read()
            return fh.read(limit)
    except OSError:
        return ""


def read_json(path: Path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def run_cmd(argv, cwd: Path, timeout: int = 600):
    try:
        proc = subprocess.run(
            [str(a) for a in argv],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return {
            "argv": [str(a) for a in argv],
            "rc": proc.returncode,
            "stdout": proc.stdout[-1000000:],
            "stderr": proc.stderr[-1000000:],
            "stdout_tail": "\n".join(proc.stdout.splitlines()[-12:]),
            "stderr_tail": "\n".join(proc.stderr.splitlines()[-6:]),
        }
    except FileNotFoundError as exc:
        return {"argv": [str(a) for a in argv], "rc": 127, "error": str(exc),
                "stdout": "", "stderr": "", "stdout_tail": "", "stderr_tail": str(exc)}
    except subprocess.TimeoutExpired:
        return {"argv": [str(a) for a in argv], "rc": 124, "error": "timeout",
                "stdout": "", "stderr": "", "stdout_tail": "", "stderr_tail": "timeout after %ss" % timeout}


def git(root: Path, *args, timeout: int = 120):
    return run_cmd(["git", *args], root, timeout=timeout)


def git_out(root: Path, *args):
    res = git(root, *args)
    return res["stdout"].strip() if res["rc"] == 0 else None


# --------------------------------------------------------------------------
# ELF / binary hygiene
# --------------------------------------------------------------------------

def analyze_elf_bytes(data: bytes) -> dict:
    host = data.count(b"C:/Program Files/Git")
    cdrive = data.count(b"C:/")
    clean_shader = data.count(b"/app0/assets/shaders")
    # The default shader dir must be a standalone NUL-delimited string. In the
    # host-mangled ELF the substring also appears inside the mangled string
    # ("...Git/app0/assets/shaders"), so substring presence alone is not proof.
    nul_wrapped = data.count(b"\x00/app0/assets/shaders\x00")
    return {
        "bytes": len(data),
        "host_git_path_occurrences": host,
        "drive_c_path_occurrences": cdrive,
        "clean_shader_dir_occurrences": clean_shader,
        "clean_shader_dir_nul_wrapped": nul_wrapped,
        "contaminated": bool(host > 0 or cdrive > 0 or clean_shader != 1 or nul_wrapped != 1),
    }


def scan_elf_file(path: Path) -> dict:
    data = path.read_bytes()
    info = analyze_elf_bytes(data)
    info["path"] = str(path)
    info["sha256"] = hashlib.sha256(data).hexdigest()
    if info["sha256"] == BAD_ELF_SHA:
        info["known"] = "bad_be81fbd2"
    elif info["sha256"] == FIXED_ELF_SHA:
        info["known"] = "fixed_f5f288ed"
    elif info["contaminated"]:
        info["known"] = "contaminated_other"
    else:
        info["known"] = "clean_default"
    info["clean"] = not info["contaminated"]
    return info


def scan_msys_scripts(root: Path) -> dict:
    """Detect unguarded -DDG_PS4_SHADER_DIR=/app0/assets/shaders in Git-Bash build scripts."""
    rels = ["scripts/ps4/ci/build-ps4-gnm.sh", "scripts/ps4/ci/gnm_prepare.sh"]
    guards = ("MSYS_NO_PATHCONV", "MSYS2_ARG_CONV_EXCL")
    reports = []
    for rel in rels:
        p = root / rel
        if not p.is_file():
            reports.append({"script": rel, "present": False})
            continue
        text = read_text(p)
        lines = text.splitlines()
        define_lines = [
            {"line": i + 1, "text": ln.strip()}
            for i, ln in enumerate(lines)
            if "-DDG_PS4_SHADER_DIR=/app0/assets/shaders" in ln
        ]
        guard_lines = [
            i + 1 for i, ln in enumerate(lines) if any(g in ln for g in guards)
        ]
        unguarded = bool(define_lines) and not guard_lines
        reports.append({
            "script": rel,
            "present": True,
            "define_lines": define_lines,
            "msys_guard_lines": guard_lines,
            "unguarded": unguarded,
        })
    clean = all((not r.get("present")) or (not r.get("unguarded")) for r in reports)
    return {"scripts": reports, "clean": clean}


# --------------------------------------------------------------------------
# pins / markers / slices / docs
# --------------------------------------------------------------------------

def check_boot_pins(root: Path) -> dict:
    out = {}
    for rel, (exp_bytes, exp_sha) in BOOT_PINS.items():
        p = root / rel
        if not p.is_file():
            out[rel] = {"exists": False, "ok": False, "expected_bytes": exp_bytes,
                        "expected_sha256": exp_sha}
            continue
        size = p.stat().st_size
        sha = sha256_file(p)
        out[rel] = {
            "exists": True, "bytes": size, "sha256": sha,
            "expected_bytes": exp_bytes, "expected_sha256": exp_sha,
            "ok": size == exp_bytes and sha == exp_sha,
        }
    return {"files": out, "all_ok": all(v["ok"] for v in out.values())}


def diff_trace_lines(a_lines, b_lines) -> dict:
    differing = []
    for i in range(min(len(a_lines), len(b_lines))):
        if a_lines[i] != b_lines[i]:
            differing.append(i + 1)
    return {
        "records_a": len(a_lines),
        "records_b": len(b_lines),
        "differing_lines": differing,
        "differing_count": len(differing),
        "length_equal": len(a_lines) == len(b_lines),
    }


def audit_p20(root: Path, fresh_trace: Path | None) -> dict:
    rel = "analysis/parity/p20_full_playthrough.trace.jsonl"
    p = root / rel
    out = {"committed_trace": rel, "exists": p.is_file()}
    if p.is_file():
        raw = p.read_bytes()
        out["bytes"] = len(raw)
        out["sha256"] = hashlib.sha256(raw).hexdigest()
        out["records"] = len(raw.splitlines())
    golden = read_json(root / "analysis/parity/p20_trace_golden.json")
    if isinstance(golden, dict):
        out["golden_json_keys"] = sorted(golden.keys())[:12]
        for key in ("sha256", "trace_sha256", "golden_sha256"):
            if isinstance(golden.get(key), str):
                out["golden_json_sha256_field"] = golden[key]
    if fresh_trace is not None and fresh_trace.is_file() and p.is_file():
        a = p.read_text(encoding="utf-8", errors="replace").splitlines()
        b = fresh_trace.read_text(encoding="utf-8", errors="replace").splitlines()
        out["fresh_trace"] = str(fresh_trace)
        out["fresh_sha256"] = sha256_file(fresh_trace)
        out["diff_vs_committed"] = diff_trace_lines(a, b)
        out["golden_fresh"] = (
            out.get("fresh_sha256") == out.get("sha256")
            and not out["diff_vs_committed"]["differing_lines"]
        )
    else:
        out["golden_fresh"] = None
    return out


def audit_slices(root: Path) -> dict:
    head = git_out(root, "rev-parse", "HEAD")
    out = {"head": head, "slices": {}}
    for name, ref, expected in SLICES:
        rev = git_out(root, "rev-parse", "--verify", ref + "^{commit}")
        entry = {"ref": ref, "expected": expected, "resolved": rev}
        if rev:
            entry["matches_expected"] = rev == expected
            anc = git(root, "merge-base", "--is-ancestor", rev, "HEAD")
            entry["is_ancestor_of_head"] = anc["rc"] == 0
        else:
            entry["matches_expected"] = None
            entry["is_ancestor_of_head"] = None
        out["slices"][name] = entry
    # p87 content diff vs slice when resolvable and not an ancestor.
    p87 = out["slices"]["p87"]
    if p87.get("resolved"):
        rev = p87["resolved"]
        d = git(root, "diff", "--name-status", rev, "HEAD", "--",
                "src/gameplay", "data/gameplay", "tools/gameplay", "analysis/gameplay")
        counts = {"A": 0, "D": 0, "M": 0, "R": 0, "C": 0, "T": 0, "other": 0}
        samples = {"D": [], "M": []}
        if d["rc"] == 0:
            for line in d["stdout"].splitlines():
                parts = line.split("\t")
                if len(parts) < 2:
                    continue
                code = parts[0][:1]
                if code in counts:
                    counts[code] += 1
                else:
                    counts["other"] += 1
                if code in samples and len(samples[code]) < 8:
                    samples[code].append(parts[-1])
        p87["gameplay_path_diff"] = {"counts": counts, "samples": samples,
                                     "clean": counts["D"] == 0 and counts["M"] == 0}
        for rel in ("src/gameplay/bar_rules.cpp",
                    "analysis/gameplay/p87_fam_level_conformance.json"):
            r_slice = git_out(root, "rev-parse", "%s:%s" % (rev, rel))
            r_head = git_out(root, "rev-parse", "HEAD:%s" % rel)
            p87.setdefault("key_blobs", {})[rel] = {
                "slice": r_slice, "head": r_head,
                "identical": bool(r_slice and r_slice == r_head),
            }
    return out


def audit_docs(root: Path) -> dict:
    signoff_rel = "docs/ps4/release_signoff.md"
    signoff_path = root / signoff_rel
    text = read_text(signoff_path)
    pins = []
    for m in re.finditer(r"origin/main`?\s*at\s*`?([0-9a-f]{40})", text):
        pins.append(m.group(1))
    if not pins:
        for m in re.finditer(r"origin/main[^\n]{0,100}?([0-9a-f]{40})", text):
            pins.append(m.group(1))
    actual_main = git_out(root, "rev-parse", "--verify", "origin/main^{commit}")
    out = {
        "signoff": signoff_rel,
        "signoff_exists": signoff_path.is_file(),
        "signoff_bytes": signoff_path.stat().st_size if signoff_path.is_file() else 0,
        "signoff_sha256": sha256_file(signoff_path) if signoff_path.is_file() else None,
        "origin_main_pins_in_signoff": sorted(set(pins)),
        "origin_main_actual": actual_main,
        "origin_main_pin_stale": bool(pins and actual_main and any(p != actual_main for p in pins)),
        "claims_release_ready_literal": bool(re.search(r"RELEASE_READY|release_ready\s*[=:]\s*true", text)),
    }
    # p28 WIP claim vs candidate files.
    has_runtime = (root / "src/ps4_app/runtime_engine.cpp").is_file()
    has_p28_report = (root / "reports/tasks/p28.md").is_file()
    wip_claim = bool(re.search(r"p28[^\n]{0,80}WIP|WIP[^\n]{0,80}p28", text))
    out["p28_wip_claim_in_signoff"] = wip_claim
    out["p28_wip_claim_stale"] = bool(wip_claim and has_runtime and has_p28_report)
    out["p28_claim_stale_detail"] = {
        "runtime_engine_cpp": has_runtime, "p28_report": has_p28_report,
    }
    # origin/main reconciliation marker.
    main_p30 = git(root, "cat-file", "-e", "origin/main:reports/tasks/p30.md")["rc"] == 0
    main_p94 = git(root, "cat-file", "-e", "origin/main:reports/tasks/p94.md")["rc"] == 0
    main_verdict = git(root, "cat-file", "-e", "origin/main:analysis/release_gate/final_verdict.json")["rc"] == 0
    out["origin_main_has"] = {"p30_report": main_p30, "p94_report": main_p94,
                              "final_verdict_json": main_verdict}
    out["origin_main_reconciled"] = bool(main_p94 or main_verdict)
    gaps = read_json(root / "analysis/release_gate/release_gaps_wave5_agent11.json")
    if isinstance(gaps, dict):
        disp = gaps.get("items_by_disposition", {})
        out["wave5_dispositions"] = {
            "still_open": len(disp.get("still_open", [])) if isinstance(disp.get("still_open"), list) else disp.get("still_open"),
            "partially_addressed_on_branch": len(disp.get("partially_addressed_on_branch", [])) if isinstance(disp.get("partially_addressed_on_branch"), list) else disp.get("partially_addressed_on_branch"),
            "resolved_on_branch": len(disp.get("resolved_on_branch", [])) if isinstance(disp.get("resolved_on_branch"), list) else disp.get("resolved_on_branch"),
            "hardware_pending": len(disp.get("hardware_pending", [])) if isinstance(disp.get("hardware_pending"), list) else disp.get("hardware_pending"),
        }
        out["wave5_dispositions_values"] = {
            k: (v if not isinstance(v, list) else len(v)) for k, v in disp.items()
        }
    return out


def audit_parity(root: Path) -> dict:
    out = {}
    p89 = read_json(root / "analysis/parity/p89_port_vs_original.json")
    if isinstance(p89, dict):
        out["p89_verdict"] = p89.get("verdict")
        out["p89_summary"] = p89.get("summary")
        out["p89_blockers"] = p89.get("blockers_and_next_steps", [])
        out["p89_original_goldens"] = len(p89.get("originals", [])) if isinstance(p89.get("originals"), list) else None
    gate = read_json(root / "analysis/parity/p89_gate_report.json")
    if isinstance(gate, dict):
        out["p89_gate_pass"] = gate.get("pass")
        out["p89_gate_loaded_by_source"] = gate.get("loaded_by_source")
    p88 = read_json(root / "analysis/ui/runtime/p88_parity.json")
    if isinstance(p88, dict):
        s = p88.get("summary", {})
        out["p88_entries_total"] = s.get("entries_total")
        out["p88_entries_compared"] = s.get("entries_compared")
        out["p88_full_frame_pass"] = len(s.get("full_frame_pass_entries", [])) if isinstance(s.get("full_frame_pass_entries"), list) else s.get("full_frame_pass_entries")
        out["p88_full_frame_fail"] = len(s.get("full_frame_fail_entries", [])) if isinstance(s.get("full_frame_fail_entries"), list) else s.get("full_frame_fail_entries")
        out["p88_ui_near_match"] = len(s.get("ui_near_match_entries", [])) if isinstance(s.get("ui_near_match_entries"), list) else s.get("ui_near_match_entries")
        out["p88_ui_residual"] = len(s.get("ui_residual_entries", [])) if isinstance(s.get("ui_residual_entries"), list) else s.get("ui_residual_entries")
        out["p88_no_port_scenario"] = len(s.get("no_port_scenario_entries", [])) if isinstance(s.get("no_port_scenario_entries"), list) else s.get("no_port_scenario_entries")
        out["p88_mapping_classes"] = s.get("mapping_classes")
    out["parity_closed"] = (
        out.get("p89_verdict") not in (None, "ORIGINAL_PARITY_GAP")
        and (out.get("p88_full_frame_pass") or 0) > 0
        and out.get("p88_no_port_scenario") == 0
        and out.get("p88_entries_compared") == out.get("p88_entries_total")
    )
    out["parity_has_original_material"] = bool((out.get("p89_original_goldens") or 0) > 0
                                               or (out.get("p88_entries_total") or 0) > 0)
    return out


def marker_scan(root: Path) -> dict:
    """Supplementary placeholder/stub marker inventory (informational, not a release rule)."""
    code_ext = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx",
                ".py", ".sh", ".ps1", ".cmake", ".inl"}
    skip_dirs = {".git", "build", "third_party", "external", "__pycache__",
                 "node_modules", ".cache", "out"}
    tok_re = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")
    risk_re = re.compile(
        r"\b(placeholder|placeholders|stub|stubs|stubbed|synthetic|fake|5x7|"
        r"clean-room|cleanroom|unimplemented|not implemented)\b", re.I)
    comment_prefixes = ("//", "#", "/*", "*", "--", ";", "::", "rem ")
    token_files = {}
    risk_files = {}
    samples = []
    scanned = 0
    for base in ("src", "tools", "scripts"):
        base_dir = root / base
        if not base_dir.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base_dir):
            dirnames[:] = [d for d in dirnames if d not in skip_dirs]
            for fn in filenames:
                p = Path(dirpath) / fn
                if p.suffix.lower() not in code_ext:
                    continue
                if p.stat().st_size > 2 * 1024 * 1024:
                    continue
                scanned += 1
                rel = p.relative_to(root).as_posix()
                try:
                    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
                except OSError:
                    continue
                tok_hits = 0
                risk_hits = 0
                for ln in lines:
                    stripped = ln.strip()
                    if not stripped:
                        continue
                    is_comment = stripped.startswith(comment_prefixes)
                    if base == "src":
                        if tok_re.search(stripped):
                            tok_hits += 1
                            if len(samples) < 12:
                                samples.append({"file": rel, "kind": "token",
                                                "comment": is_comment, "text": stripped[:160]})
                        if (not is_comment) and risk_re.search(stripped):
                            risk_hits += 1
                            if len(samples) < 12:
                                samples.append({"file": rel, "kind": "risk-code",
                                                "comment": False, "text": stripped[:160]})
                    else:
                        if (not is_comment) and tok_re.search(stripped):
                            tok_hits += 1
                            if len(samples) < 12:
                                samples.append({"file": rel, "kind": "token-code",
                                                "comment": False, "text": stripped[:160]})
                if tok_hits:
                    token_files[rel] = tok_hits
                if risk_hits:
                    risk_files[rel] = risk_hits
    return {
        "informational": True,
        "files_scanned": scanned,
        "todo_fixme_hack_xxx_total": sum(token_files.values()),
        "todo_fixme_hack_xxx_files": dict(sorted(token_files.items(), key=lambda kv: -kv[1])[:25]),
        "src_noncomment_risk_hits_total": sum(risk_files.values()),
        "src_noncomment_risk_files": dict(sorted(risk_files.items(), key=lambda kv: -kv[1])[:25]),
        "samples": samples,
    }


# --------------------------------------------------------------------------
# live gates
# --------------------------------------------------------------------------

def run_live_gates(root: Path, skip: bool) -> dict:
    res = {"skipped": skip, "strict_placeholder": None, "truth_gate": None,
           "release_gate": None, "verify_p30_reference": None,
           "reconcile_gaps_check": None, "gameplay_data_check": None}
    if skip:
        return res
    py = sys.executable
    tmp = Path(tempfile.mkdtemp(prefix="p95audit_a55_"))
    try:
        # 1. strict placeholder scan
        script = root / "tools/ci/check_wave5_no_placeholders.py"
        if script.is_file():
            jout = tmp / "strict.json"
            r = run_cmd([py, script, "--root", root, "--strict", "--json-out", jout], root)
            d = read_json(jout) if jout.is_file() else None
            entry = {"rc": r["rc"], "stdout_tail": r["stdout_tail"]}
            if isinstance(d, dict):
                entry["report"] = d.get("summary")
            res["strict_placeholder"] = entry
        # 2. truth gate (with device selftest)
        script = root / "tools/ci/release_truth_gate.py"
        if script.is_file():
            jout = tmp / "truth.json"
            r = run_cmd([py, script, "--root", root, "--with-device-selftest",
                         "--out", jout, "--quiet"], root)
            d = read_json(jout) if jout.is_file() else None
            entry = {"rc": r["rc"]}
            if isinstance(d, dict):
                v = d.get("verdict", {})
                entry.update({
                    "verdict_status": v.get("status"),
                    "exit_code": v.get("exit_code"),
                    "truth_error_count": len(d.get("truth_errors", [])) if isinstance(d.get("truth_errors"), list) else d.get("truth_errors"),
                    "doc_counts": v.get("doc_counts"),
                    "verified_passes": v.get("verified_passes"),
                    "pending_rows": v.get("pending_rows"),
                    "selftest": {k: d.get("device_selftest", {}).get(k) for k in ("passed", "total", "ok")},
                    "gates": [
                        {"key": g.get("key"), "doc_status": g.get("doc_status"),
                         "evidence_status": g.get("evidence_status"), "result": g.get("result")}
                        for g in d.get("gates", [])
                    ],
                })
            res["truth_gate"] = entry
        # 3. release gate
        script = root / "tools/ps4/release_gate/release_gate.py"
        if script.is_file():
            jout = tmp / "rg.json"
            r = run_cmd([py, script, "--root", root, "--json-out", jout, "--quiet"], root)
            d = read_json(jout) if jout.is_file() else None
            entry = {"rc": r["rc"]}
            if isinstance(d, dict):
                v = d.get("verdict", {})
                cg = d.get("console_gates", {})
                entry.update({
                    "verdict_status": v.get("status"),
                    "exit_code": v.get("exit_code"),
                    "release_ready": v.get("release_ready"),
                    "blockers": v.get("blockers", []),
                    "console_gates": {k: cg.get(k) for k in ("status", "gates_pass", "gates_pending", "gates_fail")},
                    "components": {c.get("id"): c.get("status") for c in d.get("components", [])},
                    "tree_head": d.get("tree", {}).get("head"),
                })
            res["release_gate"] = entry
        # 4. p30 reference verify
        script = root / "tools/ps4/release_gate/verify_p30_release.py"
        if script.is_file() and (root / "analysis/bundle_v2").is_dir():
            jout = tmp / "p30.json"
            r = run_cmd([py, script, "--reference-dir", root / "analysis/bundle_v2",
                         "--json-out", jout], root)
            d = read_json(jout) if jout.is_file() else None
            entry = {"rc": r["rc"]}
            if isinstance(d, dict):
                entry.update({"ok": d.get("ok"), "mode": d.get("mode"),
                              "counts": d.get("counts"), "errors": len(d.get("errors", []))})
            res["verify_p30_reference"] = entry
        # 5. reconcile gaps --check
        script = root / "tools/ps4/release_gate/reconcile_release_gaps_agent11.py"
        if script.is_file():
            r = run_cmd([py, script, "--root", root, "--check"], root)
            combined = (r.get("stdout", "") + "\n" + r.get("stderr", "")).splitlines()
            errors = [ln.strip() for ln in combined if "ERROR" in ln]
            res["reconcile_gaps_check"] = {
                "rc": r["rc"], "errors": errors,
                "stdout_tail": r.get("stdout_tail", ""), "stderr_tail": r.get("stderr_tail", "")}
        # 6. compiled gameplay data pins (compile_gameplay_data.py --check)
        script = root / "tools/assets/compile_gameplay_data.py"
        if script.is_file():
            r = run_cmd([py, script, "--check"], root, timeout=240)
            lines = (r.get("stdout", "") + "\n" + r.get("stderr", "")).splitlines()
            errs = [ln.strip() for ln in lines if ln.startswith("error:")]
            res["gameplay_data_check"] = {
                "rc": r["rc"], "error_count": len(errs), "errors": errs[:10],
                "stdout_tail": r.get("stdout_tail", "")}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return res


def committed_evidence_snapshot(root: Path) -> dict:
    """Read committed frozen evidence to expose staleness vs live gates."""
    ev = root / "analysis/release_gate/final"
    ph = read_json(ev / "wave5_no_placeholders.json")
    ct = read_json(ev / "host_build_ctest.json")
    head = git_out(root, "rev-parse", "HEAD")
    out = {"evidence_dir": "analysis/release_gate/final", "candidate_head": head,
           "evidence_fresh_for_tree": None}
    if isinstance(ph, dict):
        out["committed_placeholder_summary"] = ph.get("summary")
    if isinstance(ct, dict):
        cf = ct.get("ctest_final", {})
        out["committed_ctest"] = {k: cf.get(k) for k in ("tests_passed", "tests_failed", "tests_total")}
    fv = read_json(root / "analysis/release_gate/final_verdict.json")
    if isinstance(fv, dict):
        out["committed_final_verdict"] = {
            "generated_utc": fv.get("generated_utc"),
            "tree": fv.get("tree"),
            "status": fv.get("verdict", {}).get("status"),
            "exit_code": fv.get("verdict", {}).get("exit_code"),
            "blocker_count": len(fv.get("verdict", {}).get("blockers", [])),
        }
        ev_head = fv.get("tree", {}).get("head")
        out["evidence_tree_head"] = ev_head
        out["evidence_fresh_for_tree"] = bool(ev_head and head and ev_head == head)
    return out


EXPECTED_SHADERS = [
    "clear.frag.sb", "dg_2d.frag.sb", "dg_2d.vert.sb", "dg_scene3d.frag.sb",
    "dg_scene3d.vert.sb", "tri_static.frag.sb", "tri_static.vert.sb",
]

CANONICAL_MANIFEST = {
    "policy": "uniform720",
    "videos": 85,
    "input_bytes": 484012981,
    "output_bytes": 118386369,
    "pack_digest_sha256": "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
    "width": 1280,
    "height": 720,
    "profile": "High",
    "level": 40,
}


def audit_manifest_semantics(manifest_path: Path, inventory_path: Path | None,
                             movies_dir: Path | None = None,
                             expected_digest: str | None = None) -> dict:
    """Validate a prepared_movies_manifest against the canonical uniform720 contract."""
    if expected_digest is None:
        expected_digest = CANONICAL_MANIFEST["pack_digest_sha256"]
    out = {"path": str(manifest_path), "reasons": []}
    reasons = out["reasons"]
    if not manifest_path.is_file():
        reasons.append("manifest missing")
        out["ok"] = False
        return out
    out["bytes"] = manifest_path.stat().st_size
    out["sha256"] = sha256_file(manifest_path)
    d = read_json(manifest_path)
    if not isinstance(d, dict):
        reasons.append("manifest is not valid JSON object")
        out["ok"] = False
        return out
    out["policy"] = d.get("policy")
    out["generated_utc"] = d.get("generated_utc")
    if d.get("policy") != CANONICAL_MANIFEST["policy"]:
        reasons.append("manifest policy=%r (expected uniform720)" % (d.get("policy"),))
    vids = d.get("videos")
    if not isinstance(vids, list):
        reasons.append("manifest videos list missing")
        out["ok"] = False
        return out
    out["videos_count"] = len(vids)
    if len(vids) != CANONICAL_MANIFEST["videos"]:
        reasons.append("manifest videos=%d (expected %d)" % (len(vids), CANONICAL_MANIFEST["videos"]))
    summary = d.get("summary") if isinstance(d.get("summary"), dict) else {}
    inv_map = {}
    if inventory_path is not None and inventory_path.is_file():
        inv = read_json(inventory_path)
        if isinstance(inv, dict) and isinstance(inv.get("movies"), list):
            inv_map = {x.get("pak_path_relative_to_mount"): x for x in inv["movies"]
                       if isinstance(x, dict)}
    else:
        reasons.append("video_inventory.json missing for input provenance check")
    ok_in = 0
    bad_in = []
    ok_out = 0
    bad_out = []
    lines = []
    total_out = 0
    total_in = 0
    seen_indices = set()
    try:
        ordered = sorted(vids, key=lambda v: int(v.get("index", -1)))
    except (TypeError, ValueError, AttributeError):
        ordered = vids
    for v in ordered:
        if not isinstance(v, dict):
            reasons.append("non-object video record")
            continue
        i = v.get("input") if isinstance(v.get("input"), dict) else {}
        o = v.get("output") if isinstance(v.get("output"), dict) else {}
        idx = v.get("index")
        seen_indices.add(idx)
        if v.get("ok") is not True:
            bad_out.append((idx, "ok!=true"))
        if not (o.get("width") == CANONICAL_MANIFEST["width"]
                and o.get("height") == CANONICAL_MANIFEST["height"]
                and o.get("profile") == CANONICAL_MANIFEST["profile"]
                and o.get("level") == CANONICAL_MANIFEST["level"]):
            bad_out.append((idx, "output not 1280x720 High@L4.0"))
        else:
            ok_out += 1
        total_out += int(o.get("bytes", 0) or 0)
        total_in += int(i.get("bytes", 0) or 0)
        src = inv_map.get(v.get("source_relpath"))
        if src and src.get("sha256") == i.get("sha256") and src.get("data_size") == i.get("bytes"):
            ok_in += 1
        else:
            bad_in.append(idx)
        lines.append("%s\t%s\t%s\t%s\t%s\n" % (
            idx, v.get("action"), i.get("sha256"), o.get("sha256"), o.get("bytes")))
    expected_indices = set(range(CANONICAL_MANIFEST["videos"]))
    if seen_indices != expected_indices:
        reasons.append("video indices not 0..84 (missing=%s extra=%s)" % (
            sorted(expected_indices - seen_indices)[:5], sorted(seen_indices - expected_indices)[:5]))
    digest = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
    out["input_provenance_ok"] = ok_in
    out["input_provenance_bad"] = len(bad_in)
    out["output_profile_ok"] = ok_out
    out["output_profile_bad"] = bad_out[:8]
    out["input_bytes"] = total_in
    out["output_bytes"] = total_out
    out["recomputed_pack_digest_sha256"] = digest
    out["summary_pack_digest_sha256"] = summary.get("pack_digest_sha256")
    out["summary_inputs"] = summary.get("inputs")
    out["summary_outputs"] = summary.get("outputs")
    out["summary_passed"] = summary.get("passed")
    out["summary_failed"] = summary.get("failed")
    if ok_in != CANONICAL_MANIFEST["videos"]:
        reasons.append("inputs matching original video_inventory: %d/85" % ok_in)
    if ok_out != CANONICAL_MANIFEST["videos"]:
        reasons.append("outputs 1280x720 High@L4.0: %d/85" % ok_out)
    if total_in != CANONICAL_MANIFEST["input_bytes"]:
        reasons.append("input_bytes=%d (expected %d)" % (total_in, CANONICAL_MANIFEST["input_bytes"]))
    if total_out != CANONICAL_MANIFEST["output_bytes"]:
        reasons.append("output_bytes=%d (expected %d)" % (total_out, CANONICAL_MANIFEST["output_bytes"]))
    if digest != expected_digest:
        reasons.append("recomputed pack_digest %s != expected %s" % (digest, expected_digest))
    if summary.get("pack_digest_sha256") != digest:
        reasons.append("summary.pack_digest_sha256 != recomputed digest")
    if summary.get("inputs") != 85 or summary.get("outputs") != 85 or summary.get("passed") != 85 or summary.get("failed") != 0:
        reasons.append("summary counts not 85/85/85/0")
    if movies_dir is not None:
        out["movies_dir"] = str(movies_dir)
        if not movies_dir.is_dir():
            reasons.append("movies dir missing in uroot")
        else:
            matched = 0
            bad_files = []
            total_files = 0
            for v in vids:
                if not isinstance(v, dict):
                    continue
                o = v.get("output") if isinstance(v.get("output"), dict) else {}
                rel = str(v.get("output_relpath", "")).replace("\\", "/")
                name = rel.split("/")[-1] if rel else ""
                fp = movies_dir / name
                if not fp.is_file():
                    bad_files.append((v.get("index"), "missing " + name))
                    continue
                total_files += 1
                if fp.stat().st_size == o.get("bytes") and sha256_file(fp) == o.get("sha256"):
                    matched += 1
                else:
                    bad_files.append((v.get("index"), "sha/bytes mismatch"))
            out["movie_files_matched"] = matched
            out["movie_files_bad"] = bad_files[:8]
            if matched != CANONICAL_MANIFEST["videos"]:
                reasons.append("uroot movie files matching manifest: %d/85" % matched)
    out["ok"] = not reasons
    return out


def audit_uroot(uroot: Path, build_info: dict | None = None) -> dict:
    """Audit an extracted PKG payload root (uroot) against boot/pin/manifest rules."""
    out = {"path": str(uroot), "exists": uroot.is_dir(), "reasons": []}
    reasons = out["reasons"]
    if not out["exists"]:
        reasons.append("uroot directory not found")
        out["ok"] = False
        return out
    files = []
    for dp, _dn, fn in os.walk(uroot):
        for f in fn:
            p = Path(dp) / f
            try:
                files.append((p, p.stat().st_size))
            except OSError:
                pass
    out["file_count"] = len(files)
    out["total_bytes"] = sum(sz for _p, sz in files)
    boot = check_boot_pins(uroot)
    out["boot_pins"] = boot
    if not boot["all_ok"]:
        reasons.append("boot pins mismatch/missing in uroot")
    shd = uroot / "assets/shaders"
    present = {}
    if shd.is_dir():
        for name in EXPECTED_SHADERS:
            p = shd / name
            if p.is_file():
                present[name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    out["shaders"] = {
        "expected_count": len(EXPECTED_SHADERS),
        "present_count": len(present),
        "all_present": len(present) == len(EXPECTED_SHADERS),
        "present": present,
    }
    if len(present) != len(EXPECTED_SHADERS):
        reasons.append("expected 7 shaders in uroot/assets/shaders, found %d" % len(present))
    manifests = sorted(p for p in uroot.rglob("prepared_movies_manifest*.json") if p.is_file())
    out["manifest_copies"] = [
        {"path": p.relative_to(uroot).as_posix(), "bytes": p.stat().st_size,
         "sha256": sha256_file(p)} for p in manifests]
    if not manifests:
        reasons.append("no prepared_movies_manifest*.json copies in uroot")
    else:
        shas = sorted({m["sha256"] for m in out["manifest_copies"]})
        if len(shas) != 1:
            reasons.append("manifest copies are not byte-identical: %s" % shas)
        for p in manifests:
            dd = read_json(p)
            if not isinstance(dd, dict) or dd.get("policy") != "uniform720":
                reasons.append("manifest copy not uniform720: %s" % p.relative_to(uroot).as_posix())
        inv = uroot / "analysis/video/video_inventory.json"
        sem = audit_manifest_semantics(manifests[0], inv if inv.is_file() else None,
                                       uroot / "movies")
        out["manifest_semantics"] = sem
        if not sem.get("ok"):
            reasons.append("manifest semantics failed: " + "; ".join(sem.get("reasons", [])))
    eb = uroot / "eboot.bin"
    if eb.is_file():
        out["eboot"] = {"bytes": eb.stat().st_size, "sha256": sha256_file(eb)}
        if build_info and build_info.get("eboot_sha256") and out["eboot"]["sha256"] != build_info["eboot_sha256"]:
            reasons.append("uroot eboot.bin sha256 != build-info eboot_sha256")
    else:
        reasons.append("uroot/eboot.bin missing")
    out["ok"] = not reasons
    return out


def parse_kv_file(path: Path | None) -> dict:
    kv = {}
    if path is not None and path.is_file():
        for ln in read_text(path).splitlines():
            if "=" in ln:
                k, v = ln.split("=", 1)
                kv[k.strip()] = v.strip()
    return kv


def audit_p93_evidence(root: Path, elf_reports: list, pkg: Path | None,
                       expect_pkg_sha: str | None, pkg_build_info: Path | None,
                       uroot: Path | None = None, uroot_report: dict | None = None,
                       observed_pkg_sha: str | None = None,
                       reproduce_sh: Path | None = None) -> dict:
    out = {"committed_refs": {}}
    fib = read_json(root / "reports/evidence/p93/final_elf_build_info.json")
    if isinstance(fib, dict):
        elf = fib.get("elf", {})
        out["final_elf_build_info"] = {
            "elf_sha256": elf.get("sha256"),
            "elf_bytes": elf.get("bytes"),
            "purpose": fib.get("purpose"),
            "base": fib.get("source_tree", {}).get("base_commit"),
            "pins_bad_elf": elf.get("sha256") == BAD_ELF_SHA,
            "pins_fixed_elf": elf.get("sha256") == FIXED_ELF_SHA,
        }
    # count committed evidence files that pin bad vs fixed ELF
    dirs = [root / "reports/evidence/p93", root / "analysis/release_gate"]
    bad_files, fixed_files = [], []
    for d in dirs:
        if not d.is_dir():
            continue
        for p in d.rglob("*"):
            if not p.is_file() or p.stat().st_size > 5 * 1024 * 1024:
                continue
            if p.suffix.lower() not in {".json", ".txt", ".md", ".py", ".sh"}:
                continue
            txt = read_text(p)
            if BAD_ELF_SHA in txt:
                bad_files.append(p.relative_to(root).as_posix())
            if FIXED_ELF_SHA in txt:
                fixed_files.append(p.relative_to(root).as_posix())
    out["committed_refs"] = {
        "bad_elf_sha_files": sorted(bad_files)[:40],
        "bad_elf_sha_file_count": len(bad_files),
        "fixed_elf_sha_files": sorted(fixed_files)[:40],
        "fixed_elf_sha_file_count": len(fixed_files),
    }
    # ELF reports provided by the caller
    out["elf_scans"] = elf_reports
    out["elf_scans_all_clean"] = bool(elf_reports) and all(e.get("clean") for e in elf_reports)
    scanned = {e["sha256"]: e for e in elf_reports}
    # optional build-info from a package build
    kv = parse_kv_file(pkg_build_info)
    if kv:
        elf_sha = kv.get("elf_sha256")
        info = {
            "path": str(pkg_build_info),
            "elf_sha256": elf_sha,
            "eboot_sha256": kv.get("eboot_sha256"),
            "pkg_sha256": kv.get("pkg_sha256"),
            "pkg_bytes": kv.get("pkg_bytes"),
            "packaging": kv.get("packaging"),
            "split_release": kv.get("split_release"),
            "extra_asset_file_count": kv.get("extra_asset_file_count"),
            "prepared_movies_manifest_sha256": kv.get("prepared_movies_manifest_sha256")
            or kv.get("prepared_manifest_uniform720"),
            "elf_is_known_fixed_f5f288ed": elf_sha == FIXED_ELF_SHA,
            "elf_is_bad": elf_sha == BAD_ELF_SHA,
        }
        match = scanned.get(elf_sha)
        info["elf_scan_sha_match"] = bool(match) if elf_sha else None
        info["elf_scanned_clean"] = bool(match.get("clean")) if match else None
        out["pkg_build_info"] = info
    # optional uroot audit (run locally via --uroot, or remotely via --uroot-report)
    uroot_audit = None
    if isinstance(uroot_report, dict):
        uroot_audit = uroot_report.get("uroot", uroot_report)
        uroot_audit["source"] = "uroot_report"
    elif uroot is not None:
        uroot_audit = audit_uroot(uroot, kv)
        uroot_audit["source"] = "local_uroot"
    if uroot_audit is not None:
        out["uroot_audit"] = uroot_audit
    # artifact evaluation: the PKG is verified only when:
    #  - its observed sha256 matches the declared expectation / build-info,
    #  - build-info reports packaging=ok, split_release=0,
    #  - the build-info ELF sha matches a scanned ELF with zero host-path tokens
    #    + exactly one NUL-wrapped /app0/assets/shaders default (any clean ELF
    #    sha is accepted; the canonical hash is a fleet decision),
    #  - an extracted payload root (uroot) passes boot pins, 7 shaders, 3
    #    byte-identical uniform720 manifests and eboot sha match.
    artifact = {"pkg_provided": pkg is not None, "verified": False, "reasons": []}
    bi = out.get("pkg_build_info")
    if pkg is not None and not pkg.is_file():
        artifact["reasons"].append("pkg path does not exist")
    elif pkg is not None:
        artifact["pkg_bytes"] = pkg.stat().st_size
        artifact["pkg_sha256"] = sha256_file(pkg)
        artifact["pkg_sha_source"] = "local_file"
    elif observed_pkg_sha:
        artifact["pkg_sha256"] = observed_pkg_sha.lower()
        artifact["pkg_sha_source"] = "observed_remote"
    if artifact.get("pkg_sha256"):
        if expect_pkg_sha:
            artifact["expect_pkg_sha256"] = expect_pkg_sha.lower()
            artifact["pkg_sha_matches"] = artifact["pkg_sha256"] == expect_pkg_sha.lower()
            if not artifact["pkg_sha_matches"]:
                artifact["reasons"].append("pkg sha256 != expected")
        if bi is not None and bi.get("pkg_sha256"):
            artifact["pkg_sha_matches_build_info"] = artifact["pkg_sha256"] == bi["pkg_sha256"].lower()
            if not artifact["pkg_sha_matches_build_info"]:
                artifact["reasons"].append("observed pkg sha256 != build-info pkg_sha256")
        if bi is not None and bi.get("pkg_bytes") and artifact.get("pkg_bytes") is not None:
            artifact["pkg_bytes_matches_build_info"] = (
                str(artifact["pkg_bytes"]) == str(bi["pkg_bytes"]))
            if not artifact["pkg_bytes_matches_build_info"]:
                artifact["reasons"].append("pkg bytes != build-info pkg_bytes")
    elif pkg is None:
        artifact["reasons"].append("no final single-file v2.1 PKG provided to auditor")
    if bi is None:
        artifact["reasons"].append("no --pkg-build-info provided; embedded ELF unverified")
    else:
        if bi.get("elf_is_bad"):
            artifact["reasons"].append("build-info elf_sha256 is host-path-contaminated be81fbd2")
        elif not bi.get("elf_scan_sha_match"):
            artifact["reasons"].append("build-info elf_sha256 not matched to a scanned ELF (pass --elf)")
        elif bi.get("elf_scanned_clean") is not True:
            artifact["reasons"].append("scanned build-info ELF is host-path contaminated")
        if bi.get("packaging") not in ("ok", "success", "passed"):
            artifact["reasons"].append("build-info packaging=%s" % bi.get("packaging"))
        if bi.get("split_release") not in (None, "0"):
            artifact["reasons"].append("build-info split_release=%s (single-file required)" % bi.get("split_release"))
    if uroot_audit is None:
        artifact["reasons"].append("no extracted payload root (uroot) audit provided")
    elif not isinstance(uroot_audit, dict) or not uroot_audit.get("ok"):
        ur = (uroot_audit or {}).get("reasons") if isinstance(uroot_audit, dict) else None
        artifact["reasons"].append("uroot audit failed: " + "; ".join(ur or ["invalid report"]))
    if artifact.get("reasons"):
        artifact["verified"] = False
    else:
        artifact["verified"] = True
    out["artifact"] = artifact
    # optional reproduce.sh provenance (# repo_commit_at_build=...)
    if reproduce_sh is not None and reproduce_sh.is_file():
        m = re.search(r"repo_commit_at_build='?([^'\s]*)'?", read_text(reproduce_sh))
        val = m.group(1) if m else None
        head = git_out(root, "rev-parse", "HEAD")
        out["reproduce_provenance"] = {
            "path": str(reproduce_sh),
            "repo_commit_at_build": val,
            "is_40hex": bool(val and re.fullmatch(r"[0-9a-f]{40}", val)),
            "matches_tree_head": bool(val and head and val == head),
            "tree_head": head,
        }
    return out


# --------------------------------------------------------------------------
# blocker closure + verdict
# --------------------------------------------------------------------------

def evaluate_release(gates: dict, strict_ok: bool, p30_ok: bool,
                     reconcile_ok: bool, console_pass: int,
                     artifact_verified: bool, blockers: list) -> tuple[bool, list]:
    reasons = []
    rg = gates.get("release_gate")
    if not rg or rg.get("rc") != 0:
        reasons.append("release_gate exit %s status %s blockers %s" % (
            rg.get("rc") if rg else "n/a",
            rg.get("verdict_status") if rg else "n/a",
            len(rg.get("blockers", [])) if rg else "n/a"))
    tg = gates.get("truth_gate")
    if not tg or tg.get("rc") != 0:
        reasons.append("release_truth_gate exit %s status %s" % (
            tg.get("rc") if tg else "n/a",
            tg.get("verdict_status") if tg else "n/a"))
    if not strict_ok:
        reasons.append("strict placeholder scan not PASS")
    if not p30_ok:
        reasons.append("verify_p30_release reference checks failed")
    if not reconcile_ok:
        reasons.append("reconcile_release_gaps --check reported drift")
    if console_pass < 12:
        reasons.append("%d/12 console hardware gates PASS" % console_pass)
    if not artifact_verified:
        reasons.append("no verified final single-file v2.1 PKG bound to clean ELF")
    open_ids = [b["id"] for b in blockers if b.get("status") != "CLOSED"]
    if open_ids:
        reasons.append("open/partial blockers: " + ", ".join(open_ids))
    return (len(reasons) == 0), reasons


def build_blocker_table(root: Path, gates: dict, parity: dict, slices: dict,
                        boot: dict, p93: dict, docs: dict, marker: dict) -> list:
    def exists(rel):
        return (root / rel).is_file()

    strict = gates.get("strict_placeholder") or {}
    strict_rep = strict.get("report") or {}
    strict_ok = (strict.get("rc") == 0 and strict_rep.get("status") == "PASS"
                 and strict_rep.get("findings") == 0 and strict_rep.get("blockers") == 0
                 and strict_rep.get("rules_triggered") == 0)
    tg = gates.get("truth_gate") or {}
    rg = gates.get("release_gate") or {}
    console_pass = (rg.get("console_gates") or {}).get("gates_pass")
    if console_pass is None:
        console_pass = (tg.get("verified_passes") or 0)

    re_cpp = exists("src/ps4_app/runtime_engine.cpp")
    re_h = exists("src/ps4_app/runtime_engine.h")
    entry_txt = read_text(root / "src/ps4_app/ps4_entry.cpp")
    entry_wires = ("runtime_engine.h" in entry_txt and "RuntimeEngine" in entry_txt
                   and ("RuntimeEngine engine" in entry_txt or "RuntimeEngine(" in entry_txt))
    wiring_counts = {t: entry_txt.count(t) for t in ("runtime_engine.h", "RuntimeEngine", "engine.tick", "engine(")}
    modules = {
        "runtime_state_telemetry": exists("src/ps4_app/runtime_state_telemetry.cpp"),
        "bcs_runtime": exists("src/runtime/bcs_runtime.cpp"),
        "scene3d": exists("src/render/scene3d/scene3d.h")
                    and (exists("src/render/scene3d/scene3d.cpp")
                         or exists("src/render/scene3d/scene3d_cli.cpp")),
        "bcs_save": exists("src/save/src/bcs_save.cpp"),
    }
    runtime_doc = exists("docs/ps4/runtime_entry_v2.md")
    runtime_test_refs = 0
    for rel in ("tests/CMakeLists.txt", "src/ps4_app/CMakeLists.txt", "src/CMakeLists.txt"):
        p = root / rel
        if p.is_file():
            t = read_text(p)
            runtime_test_refs += len(re.findall(r"runtime_(real_flow|entry_flow|real_flow_tests)", t))
    p28_report = exists("reports/tasks/p28.md")
    tool_p14 = (exists("tools/parity/run_parity.py") and exists("tools/parity/trace_contract.py")
                and exists("tools/parity/goldens.py") and exists("tools/parity/schema.py"))
    p14_report = exists("reports/tasks/p14.md")
    parity_closed = bool(parity.get("parity_closed"))
    parity_material = bool(parity.get("parity_has_original_material"))
    gap_disp = docs.get("wave5_dispositions_values", {})
    open_items = (gap_disp.get("still_open") or 0) + (gap_disp.get("partially_addressed_on_branch") or 0)
    artifact = p93.get("artifact", {})
    artifact_verified = bool(artifact.get("verified"))
    fib = p93.get("final_elf_build_info") or {}
    elf_reports = p93.get("elf_scans") or []
    # Committed p93 evidence pins the bad ELF -> B01 cannot be closed even if a
    # fresh artifact exists, until the committed evidence is refreshed to the
    # clean ELF. Reference --elf scans are diagnostics, not closure blockers.
    any_bad_elf = bool(fib.get("pins_bad_elf", False))
    origin_main = docs.get("origin_main_has", {})

    rows = []

    def add(bid, status, basis, evidence=None):
        comp, text = P85_BLOCKER_TEXT[bid]
        rows.append({"id": bid, "component": comp, "blocker": text,
                     "status": status, "basis": basis, "evidence": evidence or {}})

    # B01 / B10: final single-file v2.1 artifact bound to clean ELF
    art_basis = artifact.get("reasons") or []
    if artifact_verified and not any_bad_elf:
        s = "CLOSED"
        b = "final single-file PKG verified with clean ELF"
    else:
        s = "OPEN"
        b_parts = []
        if artifact_verified:
            b_parts.append("single-file PKG + clean ELF + uroot verified, but committed p93 evidence still pins be81fbd2")
        else:
            b_parts.append("final single-file v2.1 PKG not verified")
            if any_bad_elf:
                b_parts.append("ELF host-path contamination detected or pinned (be81fbd2)")
            if fib.get("pins_bad_elf"):
                b_parts.append("committed reports/evidence/p93/final_elf_build_info.json pins be81fbd2")
            if art_basis:
                b_parts.append("; ".join(art_basis))
        b = ": ".join(b_parts)
    add("P85-B01", s, b, {"p93_final_elf_build_info": fib,
                          "artifact": artifact,
                          "committed_ref_counts": {k: p93.get("committed_refs", {}).get(k)
                                                   for k in ("bad_elf_sha_file_count", "fixed_elf_sha_file_count")}})
    add("P85-B10", s, b, {"artifact_verified": artifact_verified, "any_bad_elf": any_bad_elf})

    # B02 / B12: console hardware gates
    cp = console_pass or 0
    s = "CLOSED" if cp == 12 else "OPEN"
    add("P85-B02", s, "console gates PASS=%d/12 (release_gate console_gates=%s)" % (
        cp, (rg.get("console_gates") or {})), {"console_gates": rg.get("console_gates")})
    add("P85-B12", s, "0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence" if cp < 12
        else "12/12 console gates verified PASS", {"verified_passes": cp})

    # B03: parity vs original
    if parity_closed:
        s = "CLOSED"
        b = "original parity demonstrated"
    elif parity_material:
        s = "PARTIAL"
        b = ("original corpus + reference frames exist (p89 originals=%s, p88 entries=%s) but parity fails: "
             "p89 verdict=%s, p88 compared=%s full_frame_pass=%s residual=%s no_scenario=%s") % (
            parity.get("p89_original_goldens"), parity.get("p88_entries_total"),
            parity.get("p89_verdict"), parity.get("p88_entries_compared"),
            parity.get("p88_full_frame_pass"), parity.get("p88_ui_residual"),
            parity.get("p88_no_port_scenario"))
    else:
        s = "OPEN"
        b = "no original golden traces or original-vs-port pairs"
    add("P85-B03", s, b, {"p89_verdict": parity.get("p89_verdict"),
                          "p89_original_goldens": parity.get("p89_original_goldens"),
                          "p88_summary": {k: parity.get(k) for k in (
                              "p88_entries_total", "p88_entries_compared", "p88_full_frame_pass",
                              "p88_ui_near_match", "p88_ui_residual", "p88_no_port_scenario")}})

    # B04: p14 parity tool merged + golden corpus
    if tool_p14 and p14_report:
        s = "CLOSED"
        b = "p14 parity harness files present in candidate tree (tools/parity/run_parity.py, trace_contract.py, goldens.py, schema.py) + reports/tasks/p14.md"
    else:
        s = "OPEN"
        b = "p14 parity tool files missing from candidate tree"
    add("P85-B04", s, b, {"tool_files_present": tool_p14, "p14_report": p14_report})

    # B05: strict placeholders
    s = "CLOSED" if strict_ok else "OPEN"
    b = "live strict scan rc=%s summary=%s" % (strict.get("rc"), strict_rep)
    add("P85-B05", s, b, {"strict": strict_rep,
                          "committed_placeholder_summary": None,
                          "supplementary_marker_scan": {
                              "informational": True,
                              "todo_fixme_hack_xxx_total": marker.get("todo_fixme_hack_xxx_total"),
                              "src_noncomment_risk_hits_total": marker.get("src_noncomment_risk_hits_total")}})

    # B06: p28 report
    s = "CLOSED" if (p28_report and re_cpp and re_h) else "OPEN"
    add("P85-B06", s, "reports/tasks/p28.md present=%s, runtime_engine.cpp/h present=%s/%s" % (
        p28_report, re_cpp, re_h), {"p28_report": p28_report})

    # B07: entry wiring
    s = "CLOSED" if entry_wires else "OPEN"
    add("P85-B07", s, "ps4_entry.cpp wiring symbols=%s wires=%s" % (wiring_counts, entry_wires),
        {"wiring_symbol_counts": wiring_counts})

    # B08: modules
    s = "CLOSED" if all(modules.values()) else "OPEN"
    add("P85-B08", s, "p28 modules present=%s" % modules, {"modules": modules})

    # B09: runtime engine + doc + host tests
    if re_cpp and re_h and runtime_doc and runtime_test_refs > 0:
        s = "CLOSED"
    elif re_cpp and re_h:
        s = "PARTIAL"
    else:
        s = "OPEN"
    add("P85-B09", s, "runtime_engine.cpp=%s h=%s doc=%s ctest_refs=%d" % (
        re_cpp, re_h, runtime_doc, runtime_test_refs),
        {"runtime_engine_cpp": re_cpp, "runtime_doc": runtime_doc,
         "runtime_test_refs": runtime_test_refs})

    # B11: main has p30 deliverables (candidate-tree presence = partial)
    p30_on_tree = exists("reports/tasks/p30.md") and exists("analysis/bundle_v2/reference.json")
    if origin_main.get("p30_report"):
        s = "CLOSED"
        b = "origin/main has reports/tasks/p30.md and p30 artifacts"
    elif p30_on_tree:
        s = "PARTIAL"
        b = "p30 report + analysis/bundle_v2/reference.json present on candidate tree; origin/main lacks reports/tasks/p30.md"
    else:
        s = "OPEN"
        b = "origin/main lacks reports/tasks/p30.md and candidate tree lacks p30 deliverables"
    add("P85-B11", s, b, {"origin_main_has": origin_main, "p30_on_tree": p30_on_tree})

    # B13: canonical reconciliation merged to main
    if docs.get("origin_main_reconciled"):
        s = "CLOSED"
        b = "origin/main carries p94 report/final_verdict reconciliation (head %s)" % docs.get("origin_main_actual")
    elif exists("docs/ps4/release_signoff.md") and exists("analysis/release_gate/release_gaps_wave5_agent11.json"):
        s = "PARTIAL"
        b = ("canonical docs + reconciliation present on candidate branch, but origin/main @ %s "
             "lacks p94 report/final_verdict.json (stale claims)" % (docs.get("origin_main_actual") or "?")[:12])
    else:
        s = "OPEN"
        b = "no canonical reconciliation present"
    add("P85-B13", s, b, {"origin_main_has": origin_main,
                          "origin_main_pin_stale": docs.get("origin_main_pin_stale")})

    # B14: 66-item dispositions
    if not gap_disp:
        s = "OPEN"
        b = "wave5 reconciliation dispositions missing"
    elif open_items == 0 and docs.get("origin_main_reconciled"):
        s = "CLOSED"
        b = "wave5 dispositions reconciled with zero open/partial items and merged to main"
    else:
        s = "PARTIAL"
        b = ("wave5 reconciliation written (%s) with %d open+partial of 66 items; "
             "not merged to main" % (gap_disp, open_items))
    add("P85-B14", s, b, {"dispositions": gap_disp})

    # B15: parity + placeholder compound
    if strict_ok and parity_closed:
        s = "CLOSED"
        b = "both no-placeholder and parity criteria met"
    elif strict_ok or parity_closed:
        s = "PARTIAL"
        b = "no-placeholder=%s parity=%s" % (strict_ok, parity_closed)
    else:
        s = "OPEN"
        b = "no-placeholder=%s parity=%s" % (strict_ok, parity_closed)
    add("P85-B15", s, b, {"strict_ok": strict_ok, "parity_closed": parity_closed})

    return rows


# --------------------------------------------------------------------------
# selftest
# --------------------------------------------------------------------------

def selftest() -> int:
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))

    # 1. ELF byte analyzer
    bad = analyze_elf_bytes(b"\x00C:/Program Files/Git/app0/assets/shaders\x00")
    good = analyze_elf_bytes(b"\x00/app0/assets/shaders\x00")
    check("elf_bad_detected", bad["contaminated"] and bad["host_git_path_occurrences"] == 1)
    check("elf_clean_accepted", (not good["contaminated"]) and good["clean_shader_dir_occurrences"] == 1
          and good["clean_shader_dir_nul_wrapped"] == 1)
    check("elf_missing_default_detected", analyze_elf_bytes(b"\x00nothing\x00")["contaminated"])
    # a standalone substring that is not NUL-delimited must be rejected
    check("elf_non_nul_default_detected",
          analyze_elf_bytes(b"\x00x/app0/assets/shadersx\x00")["contaminated"])

    # 2. boot pins
    tmp = Path(tempfile.mkdtemp(prefix="p95audit_selftest_"))
    try:
        missing = check_boot_pins(tmp)
        check("boot_pins_missing_detected", missing["all_ok"] is False
              and all(not v["exists"] for v in missing["files"].values()))
        for rel in BOOT_PINS:
            p = tmp / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"wrong")
        wrong = check_boot_pins(tmp)
        check("boot_pins_mismatch_detected", wrong["all_ok"] is False
              and all(not v["ok"] for v in wrong["files"].values()))

        # 3. MSYS script scanner
        (tmp / "scripts/ps4/ci").mkdir(parents=True)
        (tmp / "scripts/ps4/ci/build-ps4-gnm.sh").write_text(
            '"-DDG_PS4_SHADER_DIR=/app0/assets/shaders" \\\n', encoding="utf-8")
        unguarded = scan_msys_scripts(tmp)
        check("msys_unguarded_detected", unguarded["clean"] is False)
        (tmp / "scripts/ps4/ci/build-ps4-gnm.sh").write_text(
            'MSYS_NO_PATHCONV=1 cmake "-DDG_PS4_SHADER_DIR=/app0/assets/shaders"\n', encoding="utf-8")
        guarded = scan_msys_scripts(tmp)
        check("msys_guarded_accepted", guarded["clean"] is True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 4. trace diff
    d = diff_trace_lines(["a", "b", "c"], ["a", "x", "c"])
    check("trace_diff_line_detected", d["differing_lines"] == [2] and d["differing_count"] == 1)
    check("trace_identical", diff_trace_lines(["a"], ["a"])["differing_count"] == 0)

    # 5. verdict logic fail-closed
    all_closed = [{"id": "X", "status": "CLOSED"}]
    gates_ok = {"release_gate": {"rc": 0}, "truth_gate": {"rc": 0}}
    ready, reasons = evaluate_release(gates_ok, True, True, True, 12, True, all_closed)
    check("release_ready_all_green", ready is True and reasons == [])
    ready2, reasons2 = evaluate_release(gates_ok, True, True, True, 12, False, all_closed)
    check("blocked_without_artifact", ready2 is False and reasons2)
    ready3, _ = evaluate_release(gates_ok, True, True, True, 12, True,
                                 [{"id": "X", "status": "PARTIAL"}])
    check("blocked_with_partial_blocker", ready3 is False)
    ready4, _ = evaluate_release({"release_gate": {"rc": 2, "verdict_status": "BLOCKED", "blockers": ["b"]},
                                  "truth_gate": {"rc": 3, "verdict_status": "PENDING"}},
                                 True, True, True, 12, True, all_closed)
    check("blocked_by_gate_rc", ready4 is False)

    # 6. manifest semantics (uniform720) + uroot/artifact chain
    tmp2 = Path(tempfile.mkdtemp(prefix="p95audit_selftest2_"))
    try:
        inv = {"movies": []}
        videos = []
        in_total, out_total = CANONICAL_MANIFEST["input_bytes"], CANONICAL_MANIFEST["output_bytes"]
        for i in range(85):
            in_b = in_total // 85 + (1 if i < in_total % 85 else 0)
            out_b = out_total // 85 + (1 if i < out_total % 85 else 0)
            rel = "PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/M_%02d.mp4" % i
            ish = "%064x" % (i + 1)
            osh = "%064x" % (1000 + i)
            inv["movies"].append({"pak_path_relative_to_mount": rel, "sha256": ish,
                                  "data_size": in_b})
            videos.append({
                "index": i, "action": "transcode", "source_relpath": rel, "ok": True,
                "input": {"bytes": in_b, "sha256": ish},
                "output": {"bytes": out_b, "sha256": osh, "width": 1280, "height": 720,
                           "profile": "High", "level": 40},
                "output_relpath": "movies/M_%02d.mp4" % i,
            })
        lines = "".join("%d\ttranscode\t%s\t%s\t%d\n" % (
            v["index"], v["input"]["sha256"], v["output"]["sha256"], v["output"]["bytes"])
            for v in videos)
        digest = hashlib.sha256(lines.encode("ascii")).hexdigest()
        manifest = {
            "schema": "dgps4.prepared-movies.v1", "policy": "uniform720",
            "generated_utc": "2027-01-01T00:00:00Z", "videos": videos,
            "summary": {"inputs": 85, "outputs": 85, "passed": 85, "failed": 0,
                        "pack_digest_sha256": digest},
        }
        inv_p = tmp2 / "video_inventory.json"
        inv_p.write_text(json.dumps(inv), encoding="utf-8")
        good_m = tmp2 / "good_manifest.json"
        good_m.write_text(json.dumps(manifest), encoding="utf-8")
        sem = audit_manifest_semantics(good_m, inv_p, expected_digest=digest)
        check("manifest_semantics_good", sem["ok"] is True
              and sem["recomputed_pack_digest_sha256"] == digest)
        # the canonical contract must reject a self-consistent manifest whose
        # content does not hash to the fleet canonical pack_digest
        sem_canon = audit_manifest_semantics(good_m, inv_p)
        check("manifest_noncanonical_digest_detected",
              sem_canon["ok"] is False
              and any("pack_digest" in r for r in sem_canon["reasons"]))

        bad = json.loads(json.dumps(manifest))
        bad["videos"][0]["output"]["width"] = 1920
        bad_m = tmp2 / "bad_manifest.json"
        bad_m.write_text(json.dumps(bad), encoding="utf-8")
        check("manifest_bad_profile_detected",
              audit_manifest_semantics(bad_m, inv_p, expected_digest=digest)["ok"] is False)

        bad2 = json.loads(json.dumps(manifest))
        bad2["videos"][0]["output"]["bytes"] += 1
        bad2_m = tmp2 / "bad_manifest2.json"
        bad2_m.write_text(json.dumps(bad2), encoding="utf-8")
        check("manifest_bad_bytes_detected",
              audit_manifest_semantics(bad2_m, inv_p, expected_digest=digest)["ok"] is False)

        bad3 = json.loads(json.dumps(manifest))
        bad3["policy"] = "copy"
        bad3_m = tmp2 / "bad_manifest3.json"
        bad3_m.write_text(json.dumps(bad3), encoding="utf-8")
        check("manifest_wrong_policy_detected",
              audit_manifest_semantics(bad3_m, inv_p, expected_digest=digest)["ok"] is False)

        # uroot: empty dir must fail closed
        empty_u = tmp2 / "empty_uroot"
        empty_u.mkdir()
        ur = audit_uroot(empty_u)
        check("uroot_empty_rejected", ur["ok"] is False and len(ur["reasons"]) >= 2)

        # artifact chain: clean assortment must verify only when uroot passes too
        elf_sha = "a" * 64
        pkg_sha = "b" * 64
        bi_p = tmp2 / "build-info.txt"
        bi_p.write_text("\n".join([
            "elf_sha256=%s" % elf_sha, "eboot_sha256=%s" % ("c" * 64),
            "pkg_sha256=%s" % pkg_sha, "pkg_bytes=2784952320", "packaging=ok",
            "split_release=0", "extra_asset_file_count=321", ""]), encoding="utf-8")
        elf_rep = [{"sha256": elf_sha, "clean": True, "contaminated": False,
                    "bytes": 10, "host_git_path_occurrences": 0,
                    "drive_c_path_occurrences": 0, "clean_shader_dir_occurrences": 1,
                    "clean_shader_dir_nul_wrapped": 1, "known": "clean_default"}]
        root_p = tmp2 / "repo"
        root_p.mkdir()
        a_ok = audit_p93_evidence(root_p, elf_rep, None, pkg_sha, bi_p, uroot_report={
            "uroot": {"ok": True, "reasons": []}}, observed_pkg_sha=pkg_sha)["artifact"]
        check("artifact_verified_clean_chain", a_ok["verified"] is True and not a_ok["reasons"])
        a_no_u = audit_p93_evidence(root_p, elf_rep, None, pkg_sha, bi_p,
                                    observed_pkg_sha=pkg_sha)["artifact"]
        check("artifact_rejected_without_uroot", a_no_u["verified"] is False
              and any("uroot" in r for r in a_no_u["reasons"]))
        a_bad_u = audit_p93_evidence(root_p, elf_rep, None, pkg_sha, bi_p, observed_pkg_sha=pkg_sha,
                                     uroot_report={"uroot": {"ok": False, "reasons": ["boot pins mismatch"]}})["artifact"]
        check("artifact_rejected_on_bad_uroot", a_bad_u["verified"] is False)
        a_bad_sha = audit_p93_evidence(root_p, elf_rep, None, pkg_sha, bi_p,
                                       observed_pkg_sha="d" * 64,
                                       uroot_report={"uroot": {"ok": True}})["artifact"]
        check("artifact_rejected_on_pkg_sha_mismatch", a_bad_sha["verified"] is False)
        dirty_rep = [dict(elf_rep[0], clean=False, contaminated=True,
                          host_git_path_occurrences=1)]
        a_bad_elf = audit_p93_evidence(root_p, dirty_rep, None, pkg_sha, bi_p,
                                       observed_pkg_sha=pkg_sha,
                                       uroot_report={"uroot": {"ok": True}})["artifact"]
        check("artifact_rejected_on_dirty_elf", a_bad_elf["verified"] is False)
    finally:
        shutil.rmtree(tmp2, ignore_errors=True)

    passed = sum(1 for _, ok in checks if ok)
    for name, ok in checks:
        print("%s %s" % ("PASS" if ok else "FAIL", name))
    print("SELFTEST %d/%d PASS" % (passed, len(checks)))
    return 0 if passed == len(checks) else 1


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", default=None, help="candidate tree root (default: repo containing this tool)")
    ap.add_argument("--out", default=None, help="write JSON audit result to this path")
    ap.add_argument("--elf", action="append", default=[], help="ELF file to scan (repeatable)")
    ap.add_argument("--elf-dir", default=None, help="directory whose *.elf files are scanned")
    ap.add_argument("--pkg", default=None, help="final single-file v2.1 PKG path")
    ap.add_argument("--expect-pkg-sha256", default=None)
    ap.add_argument("--pkg-sha256-observed", default=None,
                    help="sha256 of the PKG measured independently (e.g. on the build RDP) when the file is not local")
    ap.add_argument("--pkg-build-info", default=None, help="build-info.txt from the PKG build")
    ap.add_argument("--uroot", default=None, help="extracted PKG payload root (directory) to audit")
    ap.add_argument("--uroot-report", default=None,
                    help="JSON report produced remotely with --uroot-only --uroot <dir>")
    ap.add_argument("--uroot-only", action="store_true",
                    help="only audit --uroot (+ optional --pkg-build-info) and write --out JSON")
    ap.add_argument("--reproduce-sh", default=None,
                    help="reproduce.sh from the PKG build (checks repo_commit_at_build provenance)")
    ap.add_argument("--fresh-trace", default=None, help="freshly generated p20 trace JSONL to diff vs committed golden")
    ap.add_argument("--skip-gates", action="store_true", help="skip live gate subprocesses (verdict stays BLOCKED)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    if args.uroot_only:
        if not args.uroot:
            print("error: --uroot-only requires --uroot <dir>", file=sys.stderr)
            return 1
        ur = Path(args.uroot)
        kv = parse_kv_file(Path(args.pkg_build_info) if args.pkg_build_info else None)
        audit = audit_uroot(ur, kv)
        report = {
            "schema": SCHEMA + ".uroot",
            "tool": TOOL,
            "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "uroot": audit,
        }
        text = json.dumps(report, indent=1, sort_keys=False)
        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(text + "\n", encoding="utf-8")
        if not args.quiet:
            print("uroot audit: ok=%s files=%s bytes=%s reasons=%s" % (
                audit.get("ok"), audit.get("file_count"), audit.get("total_bytes"),
                audit.get("reasons")))
        return 0 if audit.get("ok") else 2

    default_root = Path(__file__).resolve().parents[3]
    root = Path(args.repo_root).resolve() if args.repo_root else default_root
    if not root.is_dir():
        print("error: repo root not found: %s" % root, file=sys.stderr)
        return 1

    elf_paths = [Path(p) for p in args.elf]
    if args.elf_dir:
        d = Path(args.elf_dir)
        if d.is_dir():
            elf_paths.extend(sorted(d.glob("*.elf")))
    elf_reports = [scan_elf_file(p) for p in elf_paths if p.is_file()]

    pkg = Path(args.pkg) if args.pkg else None
    bi = Path(args.pkg_build_info) if args.pkg_build_info else None
    fresh = Path(args.fresh_trace) if args.fresh_trace else None
    uroot = Path(args.uroot) if args.uroot else None
    uroot_report = read_json(Path(args.uroot_report)) if args.uroot_report else None
    reproduce_sh = Path(args.reproduce_sh) if args.reproduce_sh else None

    head = git_out(root, "rev-parse", "HEAD")
    tree = git_out(root, "rev-parse", "HEAD^{tree}")
    status = git(root, "status", "--porcelain")
    result = {
        "schema": SCHEMA,
        "tool": TOOL,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo_root": str(root),
        "tree": {"head": head, "tree": tree, "dirty": bool(status["stdout"].strip()),
                 "dirty_entries": status["stdout"].splitlines()[:10]},
    }
    if result["tree"]["dirty"]:
        result["tree"]["warning"] = "candidate worktree is dirty; tree state not clean"

    result["committed_evidence"] = committed_evidence_snapshot(root)
    result["boot_file_pins"] = check_boot_pins(root)
    result["msys_build_scripts"] = scan_msys_scripts(root)
    result["slices"] = audit_slices(root)
    result["p20_golden"] = audit_p20(root, fresh)
    result["parity"] = audit_parity(root)
    result["docs_claims"] = audit_docs(root)
    result["p93"] = audit_p93_evidence(root, elf_reports, pkg, args.expect_pkg_sha256, bi,
                                       uroot=uroot, uroot_report=uroot_report,
                                       observed_pkg_sha=args.pkg_sha256_observed,
                                       reproduce_sh=reproduce_sh)
    result["gates"] = run_live_gates(root, args.skip_gates)
    result["supplementary_marker_scan"] = marker_scan(root)

    gates = result["gates"]
    strict = gates.get("strict_placeholder") or {}
    srep = strict.get("report") or {}
    strict_ok = (strict.get("rc") == 0 and srep.get("status") == "PASS"
                 and srep.get("findings") == 0 and srep.get("blockers") == 0
                 and srep.get("rules_triggered") == 0)
    p30_ok = bool((gates.get("verify_p30_reference") or {}).get("rc") == 0)
    rec_ok = bool((gates.get("reconcile_gaps_check") or {}).get("rc") == 0)
    rg = gates.get("release_gate") or {}
    console_pass = (rg.get("console_gates") or {}).get("gates_pass") or 0
    artifact_verified = bool(result["p93"]["artifact"].get("verified"))

    blockers = build_blocker_table(root, gates, result["parity"], result["slices"],
                                   result["boot_file_pins"], result["p93"],
                                   result["docs_claims"], result["supplementary_marker_scan"])
    result["blockers_15"] = blockers
    counts = {"CLOSED": 0, "PARTIAL": 0, "OPEN": 0}
    for b in blockers:
        counts[b["status"]] = counts.get(b["status"], 0) + 1
    result["blocker_summary"] = counts

    ready, reasons = evaluate_release(gates, strict_ok, p30_ok, rec_ok,
                                      int(console_pass), artifact_verified, blockers)
    if args.skip_gates:
        if "live gates skipped" not in reasons:
            reasons.append("live gates skipped")
        ready = False
    result["verdict"] = {
        "status": "RELEASE_READY" if ready else "BLOCKED",
        "exit_code": 0 if ready else 2,
        "release_ready": ready,
        "reasons": reasons,
    }

    # Additional truth flags for the report.
    result["truth_flags"] = {
        "boot_pins_all_ok": result["boot_file_pins"]["all_ok"],
        "msys_build_scripts_clean": result["msys_build_scripts"]["clean"],
        "strict_placeholder_pass": strict_ok,
        "p20_golden_fresh": result["p20_golden"].get("golden_fresh"),
        "origin_main_pin_stale": result["docs_claims"].get("origin_main_pin_stale"),
        "reconcile_gaps_drift": not rec_ok,
        "committed_evidence_ctest_total": result["committed_evidence"].get("committed_ctest", {}).get("tests_total"),
        "committed_evidence_placeholder_findings": result["committed_evidence"].get("committed_placeholder_summary", {}).get("findings"),
        "p87_slice_fresh": bool(result["slices"]["slices"].get("p87", {}).get("is_ancestor_of_head")),
        "evidence_bundle_fresh_for_tree": result["committed_evidence"].get("evidence_fresh_for_tree"),
        "artifact_verified": artifact_verified,
        "uroot_audit_ok": (result["p93"].get("uroot_audit") or {}).get("ok")
        if isinstance(result["p93"].get("uroot_audit"), dict) else None,
        "gameplay_data_check_rc": (gates.get("gameplay_data_check") or {}).get("rc"),
        "gameplay_data_check_errors": (gates.get("gameplay_data_check") or {}).get("error_count"),
        "reproduce_repo_commit_ok": ((result["p93"].get("reproduce_provenance") or {})
                                     .get("is_40hex")),
        "reproduce_repo_commit_matches_head": ((result["p93"].get("reproduce_provenance") or {})
                                               .get("matches_tree_head")),
    }

    text = json.dumps(result, indent=1, sort_keys=False)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text + "\n", encoding="utf-8")
    if not args.quiet:
        print("p95 truth audit (agent-55) candidate=%s tree=%s dirty=%s" % (
            head[:12] if head else "?", tree[:12] if tree else "?", result["tree"]["dirty"]))
        for gname in ("strict_placeholder", "truth_gate", "release_gate",
                      "verify_p30_reference", "reconcile_gaps_check",
                      "gameplay_data_check"):
            g = gates.get(gname)
            if g is not None:
                extra = ""
                if gname == "gameplay_data_check":
                    extra = " errors=%s" % g.get("error_count")
                elif gname == "truth_gate":
                    extra = " status=%s" % g.get("verdict_status")
                elif gname == "release_gate":
                    extra = " status=%s blockers=%d console_pass=%s" % (
                        g.get("verdict_status"), len(g.get("blockers", [])),
                        (g.get("console_gates") or {}).get("gates_pass"))
                elif gname == "strict_placeholder":
                    extra = " summary=%s" % g.get("report")
                elif gname == "verify_p30_reference":
                    extra = " ok=%s counts=%s" % (g.get("ok"), g.get("counts"))
                print("  %-24s rc=%s%s" % (gname, g.get("rc"), extra))
        print("  blockers: %s" % counts)
        for b in blockers:
            if b["status"] != "CLOSED":
                print("    %-8s %-10s %-7s %s" % (b["id"], b["component"], b["status"], b["basis"][:130]))
        print("  verdict: %s" % result["verdict"]["status"])
        for reason in reasons:
            print("    - %s" % reason)
        if args.out:
            print("  json: %s" % args.out)
    return 0 if ready else 2


if __name__ == "__main__":
    sys.exit(main())
