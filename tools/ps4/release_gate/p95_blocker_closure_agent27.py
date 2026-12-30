#!/usr/bin/env python3
"""Agent-27 p95 helper: independent audit of p85 baseline blocker closure evidence.

Does NOT trust the committed evidence bundle or any upstream helper's summary.
For a candidate git worktree it:

1. loads the 15 baseline blockers from the frozen p85 final verdict
   (``origin/agent-2/p85:analysis/release_gate/final_verdict.json`` by default);
2. reruns ``release_gate.py`` on the candidate working tree (read-only, JSON
   output to a temp file) and records the fresh verdict;
3. runs the strict wave-5 no-placeholder scan on the candidate tree;
4. probes the real candidate files/git history for evidence relevant to each
   baseline blocker (release v2.1 proof, console sign-off rows, parity tool /
   original golden manifest / port-vs-original diffs, p28 runtime modules and
   entry wiring, p30/p28/main merge state, p94/docs reconciliation and
   dispositions);
5. emits a truthful CLOSED / PARTIAL / OPEN row for each of the 15 blockers.

It never edits the candidate tree and never treats a stale evidence bundle as
proof of closure: the fresh gate verdict is included only as one signal, and
``RELEASE_READY`` is reported as permitted only if the fresh gate returns exit 0
AND all 15 baseline blockers are CLOSED.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "dgps4.p95.blocker-closure-audit.v1"
TOOL_ID = "tools/ps4/release_gate/p95_blocker_closure_agent27.py"
BASELINE_REF_DEFAULT = "origin/agent-2/p85"
BASELINE_VERDICT_REL = "analysis/release_gate/final_verdict.json"
UPSTREAM_REFS = {
    "p28": "origin/agent-13/p28",
    "p30": "origin/agent-4/p30",
    "p89": "origin/agent-34/p89",
    "p92": "origin/agent-48/p92",
    "p93": "origin/agent-51/p93",
    "p94": "origin/agent-35/p94",
    "main": "origin/main",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_sha256(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def run(cmd, cwd=None, timeout=900):
    proc = subprocess.run(
        [str(c) for c in cmd], cwd=str(cwd) if cwd else None,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def git(repo: Path, *args, check=False):
    rc, out, err = run(["git", "-C", str(repo), *args], timeout=120)
    if check and rc != 0:
        raise RuntimeError(f"git {' '.join(args)} failed ({rc}): {err.strip() or out.strip()}")
    return rc, out.strip(), err.strip()


def load_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8", newline="\n")


def parse_baseline_blockers(verdict_doc):
    """Return [(component, text, raw)] for the p85 baseline blocker strings."""
    out = []
    raw_blockers = verdict_doc.get("verdict", {}).get("blockers") or []
    for raw in raw_blockers:
        text = str(raw)
        m = re.match(r"^\[([a-z0-9_]+)\]\s*(.*)$", text, re.S)
        if m:
            out.append((m.group(1), m.group(2).strip(), text))
        else:
            out.append(("unknown", text.strip(), text))
    return out


def parse_scan_summary(text: str):
    """Parse the Summary line emitted by check_wave5_no_placeholders.py."""
    m = re.search(
        r"status=([A-Za-z_]+)\s+blockers=(\d+)\s+warnings=(\d+)\s+findings=(\d+)"
        r"\s+rules_triggered=(\d+)/(\d+)\s+files_scanned=(\d+)", text)
    if not m:
        return None
    return {
        "status": m.group(1),
        "blockers": int(m.group(2)),
        "warnings": int(m.group(3)),
        "findings": int(m.group(4)),
        "rules_triggered": int(m.group(5)),
        "rules_total": int(m.group(6)),
        "files_scanned": int(m.group(7)),
    }


def parse_signoff_table(text: str):
    """Count console gate table rows by status (PASS/PENDING/FAIL)."""
    counts = {"PASS": 0, "PENDING": 0, "FAIL": 0}
    rows = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        m = re.match(r"^\d+$", cells[0])
        if not m:
            continue
        status = None
        for c in cells:
            if c in counts:
                status = c
                break
        if status:
            counts[status] += 1
            rows.append({"n": int(cells[0]), "status": status, "title": cells[1]})
    return {"counts": counts, "rows": rows}


def git_ref_exists(repo: Path, ref_or_sha: str) -> bool:
    rc, _, _ = git(repo, "cat-file", "-e", ref_or_sha + "^{commit}")
    return rc == 0


def git_tip(repo: Path, ref: str):
    rc, out, _ = git(repo, "rev-parse", ref)
    return out if rc == 0 and out else None


def git_has_path(repo: Path, ref: str, rel: str):
    rc, _, _ = git(repo, "cat-file", "-e", f"{ref}:{rel}")
    return rc == 0


def git_show_text(repo: Path, ref: str, rel: str):
    rc, out, _ = run(["git", "-C", str(repo), "show", f"{ref}:{rel}"], timeout=300)
    return out if rc == 0 else None


def git_is_ancestor(repo: Path, ancestor: str, descendant: str):
    if not git_ref_exists(repo, ancestor) or not git_ref_exists(repo, descendant):
        return None
    rc, _, _ = git(repo, "merge-base", "--is-ancestor", ancestor, descendant)
    return rc == 0


def list_candidate_files(root: Path):
    rc, out, _ = git(root, "ls-files")
    if rc == 0 and out:
        return [ln.strip() for ln in out.splitlines() if ln.strip()]
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def probe_release_v21(root: Path):
    """Look for real evidence that a v2.1 PKG with the final runtime is published."""
    ev_dir = root / "analysis/release_gate/final"
    evidence = []
    final_runtime_true = []
    repack_required_false = []
    tags_v21 = []
    if ev_dir.is_dir():
        for p in sorted(ev_dir.glob("*.json")):
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if "ps4-fake-pkg-v2.1" in text or '"v2.1"' in text:
                tags_v21.append(p.name)
            try:
                doc = json.loads(text)
            except json.JSONDecodeError:
                continue
            verdict = doc.get("verdict") if isinstance(doc, dict) else None
            if isinstance(verdict, dict):
                if verdict.get("published_pkg_contains_final_runtime") is True:
                    final_runtime_true.append(p.name)
                if verdict.get("repack_required") is False:
                    repack_required_false.append(p.name)
            if isinstance(doc, dict) and doc.get("published_pkg_contains_final_runtime") is True:
                final_runtime_true.append(p.name)
            if isinstance(doc, dict) and doc.get("repack_required") is False:
                repack_required_false.append(p.name)
            evidence.append(p.name)
    live = ev_dir / "live_release_verification_agent51.json"
    live_verdict = None
    if live.is_file():
        try:
            live_verdict = (load_json(live).get("verdict") or {})
        except Exception:
            live_verdict = None
    return {
        "evidence_json_files": len(evidence),
        "live_release_verification_present": live.is_file(),
        "live_release_verdict": live_verdict,
        "published_pkg_contains_final_runtime_true_in": sorted(set(final_runtime_true)),
        "repack_required_false_in": sorted(set(repack_required_false)),
        "files_mentioning_v21": sorted(set(tags_v21)),
    }


def probe_console(root: Path, fresh_gate_doc):
    signoff = root / "docs/ps4/release_signoff.md"
    signoff_text = signoff.read_text(encoding="utf-8", errors="replace") if signoff.is_file() else ""
    table = parse_signoff_table(signoff_text)
    cg = (fresh_gate_doc or {}).get("console_gates") or {}
    rows = cg.get("rows") or []
    row_status = {}
    for r in rows:
        if isinstance(r, dict):
            row_status[str(r.get("key"))] = r.get("status")
    pending_keys = [k for k, v in row_status.items() if v == "PENDING"]
    pass_keys = [k for k, v in row_status.items() if v == "PASS"]
    fail_keys = [k for k, v in row_status.items() if v == "FAIL"]
    return {
        "signoff_table": table,
        "verdict_console_status": cg.get("status"),
        "verdict_gates_pass": cg.get("gates_pass"),
        "verdict_gates_pending": cg.get("gates_pending"),
        "verdict_gates_fail": cg.get("gates_fail"),
        "verdict_run_dir_verified": cg.get("run_dir_verified"),
        "verdict_row_status_counts": {
            "PASS": len(pass_keys), "PENDING": len(pending_keys), "FAIL": len(fail_keys),
        },
        "verdict_row_keys_pending": sorted(pending_keys),
        "verdict_row_keys_pass": sorted(pass_keys),
        "no_console_run_evidence": (cg.get("gates_pass") == 0 and cg.get("run_dir_verified") is not True),
    }


def probe_parity(root: Path, files):
    manifest_path = root / "tools/parity/goldens/manifest.json"
    manifest = {
        "present": manifest_path.is_file(),
        "entries_total": 0,
        "entries_original": 0,
        "entries_original_gate_true": 0,
        "entries_original_gate_false": 0,
        "entries_synthetic": 0,
    }
    if manifest_path.is_file():
        try:
            m = load_json(manifest_path)
            entries = m.get("entries") or []
            manifest["entries_total"] = len(entries)
            for e in entries:
                src = e.get("source")
                if src == "original":
                    manifest["entries_original"] += 1
                    if e.get("gate") is True:
                        manifest["entries_original_gate_true"] += 1
                    else:
                        manifest["entries_original_gate_false"] += 1
                elif src == "synthetic":
                    manifest["entries_synthetic"] += 1
            manifest["sha256"] = sha256_file(manifest_path)
        except Exception as exc:
            manifest["parse_error"] = str(exc)
    # Look for committed port-vs-original parity reports.
    reports = []
    for rel in files:
        if rel.startswith("analysis/parity/") and rel.endswith(".json") and (
                "port_vs_original" in rel or "p89" in rel or "parity_report" in rel):
            p = root / rel
            rec = {"path": rel}
            try:
                d = load_json(p)
                rec["verdict"] = d.get("verdict")
                de = d.get("diffs_exact")
                if isinstance(de, dict):
                    rec["diffs_exact_passed"] = de.get("passed")
                    rec["diffs_exact_failed"] = de.get("failed")
                dr = d.get("diffs_runtime")
                if isinstance(dr, dict):
                    rec["diffs_runtime_passed"] = dr.get("passed")
                    rec["diffs_runtime_failed"] = dr.get("failed")
                cov = d.get("coverage_gaps")
                if isinstance(cov, dict):
                    rec["missing_port_screens"] = cov.get("missing_port_screens")
                rec["schema"] = d.get("schema")
            except Exception as exc:
                rec["error"] = str(exc)
            reports.append(rec)
    tools = {
        "run_parity.py": (root / "tools/parity/run_parity.py").is_file(),
        "diff.py": (root / "tools/parity/diff.py").is_file(),
        "import_original_capture.py": (root / "tools/parity/import_original_capture.py").is_file(),
    }
    return {"manifest": manifest, "reports": reports, "tools": tools}


def probe_entry_and_modules(root: Path, files):
    entry = root / "src/ps4_app/ps4_entry.cpp"
    text = entry.read_text(encoding="utf-8", errors="replace") if entry.is_file() else ""
    markers = {
        "RuntimeEngine": "RuntimeEngine" in text,
        "RuntimeStateTelemetry": "RuntimeStateTelemetry" in text,
        "D04RenderSink": "D04RenderSink" in text,
        "RecoveredFlowDriver": "RecoveredFlowDriver" in text,
        "flow_advance": "flow.advance" in text,
        "dispatchEntryFlowInput": "dispatchEntryFlowInput" in text,
        "just_pressed": "just_pressed" in text,
        "engine_tick": "engine.tick" in text,
        "exit_requested": "exit_requested" in text,
    }
    test_candidates = [
        "tests/ps4_app/test_entry_real_flow.cpp",
        "tests/ps4_app/test_runtime_real_flow.cpp",
        "tests/ps4_app/test_runtime_engine.cpp",
    ]
    tests_present = [t for t in test_candidates if (root / t).is_file()]
    module_paths = {
        "RuntimeStateTelemetry": ["src/ps4_app/runtime_state_telemetry.cpp",
                                   "src/ps4_app/runtime_state_telemetry.h"],
        "bcs_runtime": ["src/runtime/bcs_runtime.cpp", "src/runtime/bcs_runtime.h"],
        "bcs_save": ["src/save/src/bcs_save.cpp", "src/save/include/dg/save/bcs_save.hpp"],
        "runtime_engine": ["src/ps4_app/runtime_engine.cpp", "src/ps4_app/runtime_engine.h"],
    }
    modules = {k: all((root / p).is_file() for p in paths) for k, paths in module_paths.items()}
    scene3d_files = [f for f in files if "scene3d" in f.lower()]
    modules["scene3d"] = bool(scene3d_files)
    return {
        "entry_present": entry.is_file(),
        "entry_markers": markers,
        "host_tests_present": tests_present,
        "runtime_docs_present": (root / "docs/ps4/runtime_entry_v2.md").is_file(),
        "modules": modules,
        "scene3d_files": scene3d_files[:12],
        "scene3d_file_count": len(scene3d_files),
        "input_driven_markers": markers["dispatchEntryFlowInput"] or markers["just_pressed"],
        "auto_advance_driver": markers["RecoveredFlowDriver"] and markers["flow_advance"],
    }


def probe_reports_and_docs(root: Path, repo: Path, files):
    canonical_docs = [
        "docs/ps4/release_signoff.md", "docs/project_status.md", "docs/RELEASE_NOTES.md",
        "docs/ps4/real_port_plan.md", "docs/ps4/packaging.md",
    ]
    main_ref = UPSTREAM_REFS["main"]
    docs = {}
    main_has_p94 = False
    main_stale_cleanroom_docs = []
    if git_ref_exists(repo, main_ref):
        main_has_p94 = git_has_path(repo, main_ref, "reports/tasks/p94.md")
        for rel in canonical_docs:
            main_text = git_show_text(repo, main_ref, rel)
            cand_text = ((root / rel).read_text(encoding="utf-8", errors="replace")
                         if (root / rel).is_file() else None)
            rec = {
                "candidate_sha256": hashlib.sha256(cand_text.encode("utf-8")).hexdigest() if cand_text is not None else None,
                "main_sha256": hashlib.sha256(main_text.encode("utf-8")).hexdigest() if main_text is not None else None,
                "same": main_text == cand_text,
                "main_has_cleanroom_marker": ("clean-room" in main_text.lower()) if main_text else None,
                "main_has_wave5_marker": ("wave-5" in main_text.lower() or "wave 5" in main_text.lower()) if main_text else None,
            }
            if rec["main_has_cleanroom_marker"]:
                main_stale_cleanroom_docs.append(rel)
            docs[rel] = rec
    else:
        docs["error"] = "origin/main not available in repo clone"
    recon_path = root / "analysis/release_gate/final/release_gaps_wave5_agent11.json"
    dispositions = None
    if recon_path.is_file():
        try:
            d = load_json(recon_path)
            dispositions = {
                "present": True,
                "path": "analysis/release_gate/final/release_gaps_wave5_agent11.json",
                "sha256": sha256_file(recon_path),
                "summary": d.get("summary"),
                "hardware_truth": d.get("hardware_truth"),
                "origin_main": d.get("origin_main"),
            }
        except Exception as exc:
            dispositions = {"present": True, "error": str(exc)}
    else:
        dispositions = {"present": False}
    return {
        "candidate_reports": {
            "reports/tasks/p28.md": (root / "reports/tasks/p28.md").is_file(),
            "reports/tasks/p30.md": (root / "reports/tasks/p30.md").is_file(),
            "reports/tasks/p85.md": (root / "reports/tasks/p85.md").is_file(),
            "reports/tasks/p89.md": (root / "reports/tasks/p89.md").is_file(),
            "reports/tasks/p91.md": (root / "reports/tasks/p91.md").is_file(),
            "reports/tasks/p93.md": (root / "reports/tasks/p93.md").is_file(),
            "reports/tasks/p94.md": (root / "reports/tasks/p94.md").is_file(),
        },
        "main": {
            "ref": main_ref,
            "tip": git_tip(repo, main_ref),
            "has_p94_report": main_has_p94,
            "canonical_docs": docs,
            "stale_cleanroom_docs": main_stale_cleanroom_docs,
        },
        "dispositions": dispositions,
    }


def status_row(index, component, baseline_text, status, evidence, note=""):
    return {
        "index": index,
        "id": f"B{index:02d}",
        "component": component,
        "baseline_text": baseline_text,
        "status": status,
        "closed": status == "CLOSED",
        "evidence": evidence,
        "note": note,
    }


def build_audit(repo: Path, candidate_root: Path, baseline_ref: str, original_cache: Path,
                baseline_commit_override=None):
    repo = repo.resolve()
    candidate_root = candidate_root.resolve()
    rc, baseline_verdict_text, err = git(repo, "show", f"{baseline_ref}:{BASELINE_VERDICT_REL}")
    if rc != 0:
        raise RuntimeError(f"cannot read baseline verdict from {baseline_ref}: {err}")
    baseline_doc = json.loads(baseline_verdict_text)
    baseline_blockers = parse_baseline_blockers(baseline_doc)
    baseline_sha = hashlib.sha256(baseline_verdict_text.encode("utf-8")).hexdigest()

    rc, cand_head, _ = git(candidate_root, "rev-parse", "HEAD")
    cand_head = cand_head if rc == 0 else None
    rc, cand_tree, _ = git(candidate_root, "rev-parse", "HEAD^{tree}")
    cand_tree = cand_tree if rc == 0 else None
    rc, cand_status, _ = git(candidate_root, "status", "--porcelain")
    files = list_candidate_files(candidate_root)

    # fresh release_gate run (read-only on candidate; JSON to temp)
    tmpdir = Path(tempfile.mkdtemp(prefix="p95_closure_agent27_"))
    gate_json = tmpdir / "fresh_gate.json"
    gate_py = candidate_root / "tools/ps4/release_gate/release_gate.py"
    gate_res = {
        "tool_present": gate_py.is_file(),
        "exit_code": None, "status": None, "exit_code_field": None,
        "blockers_count": None, "blockers": [], "components": {},
        "console": None,
    }
    fresh_doc = {}
    if gate_py.is_file():
        rc, out, err = run([sys.executable, str(gate_py), "--root", str(candidate_root),
                            "--evidence-dir", str(candidate_root / "analysis/release_gate/final"),
                            "--tree-label", "agent-27 closure audit fresh rerun",
                            "--json-out", str(gate_json), "--quiet"], timeout=900)
        gate_res["exit_code"] = rc
        if gate_json.is_file():
            try:
                fresh_doc = load_json(gate_json)
            except Exception as exc:
                gate_res["parse_error"] = str(exc)
        if fresh_doc:
            v = fresh_doc.get("verdict") or {}
            gate_res.update({
                "status": v.get("status"),
                "exit_code_field": v.get("exit_code"),
                "blockers_count": len(v.get("blockers") or []),
                "blockers": list(v.get("blockers") or []),
                "components": {c.get("id"): c.get("status") for c in (fresh_doc.get("components") or [])
                               if isinstance(c, dict)},
                "tree_head": (fresh_doc.get("tree") or {}).get("head"),
                "release_ready": v.get("release_ready"),
                "host_checks_passed": v.get("host_checks_passed"),
                "console_pending": list(v.get("console_pending") or []),
            })

    # strict placeholder scan
    scan = {"tool_present": False, "exit_code": None, "summary": None, "findings": []}
    scan_py = candidate_root / "tools/ci/check_wave5_no_placeholders.py"
    if scan_py.is_file():
        scan_json = tmpdir / "scan.json"
        rc, out, err = run([sys.executable, str(scan_py), "--root", str(candidate_root),
                            "--strict", "--json-out", str(scan_json)], timeout=600)
        scan.update({"tool_present": True, "exit_code": rc})
        summary = parse_scan_summary(out)
        if summary:
            scan["summary"] = summary
        if scan_json.is_file():
            try:
                sj = load_json(scan_json)
                findings = sj.get("findings") or []
                scan["findings"] = findings
                if not summary:
                    sev = [f.get("severity") for f in findings if isinstance(f, dict)]
                    scan["summary"] = {
                        "blockers": sev.count("blocker"),
                        "warnings": sev.count("warning"),
                        "findings": len(findings),
                    }
            except Exception as exc:
                scan["parse_error"] = str(exc)

    probes = {
        "release_v21": probe_release_v21(candidate_root),
        "console": probe_console(candidate_root, fresh_doc),
        "parity": probe_parity(candidate_root, files),
        "entry_modules": probe_entry_and_modules(candidate_root, files),
        "reports_docs": probe_reports_and_docs(candidate_root, repo, files),
    }

    # upstream branch probes (for truthful pending-merge notes)
    upstream = {}
    for name in ("p28", "p30", "p89", "p92", "p93", "p94", "main"):
        ref = UPSTREAM_REFS[name]
        if not git_ref_exists(repo, ref):
            upstream[name] = {"ref": ref, "available": False}
            continue
        upstream[name] = {
            "ref": ref, "available": True, "tip": git_tip(repo, ref),
            "has_report": {
                "p28": git_has_path(repo, ref, "reports/tasks/p28.md"),
                "p30": git_has_path(repo, ref, "reports/tasks/p30.md"),
                "p89": git_has_path(repo, ref, "reports/tasks/p89.md"),
                "p92": git_has_path(repo, ref, "reports/tasks/p92.md"),
                "p93": git_has_path(repo, ref, "reports/tasks/p93.md"),
                "p94": git_has_path(repo, ref, "reports/tasks/p94.md"),
                "main": False,
            }.get(name),
        }
        if name == "p89":
            m_txt = git_show_text(repo, ref, "tools/parity/goldens/manifest.json")
            upstream[name]["manifest_original_entries"] = None
            upstream[name]["manifest_original_gate_true"] = None
            if m_txt:
                try:
                    entries = (json.loads(m_txt).get("entries") or [])
                    orig = [e for e in entries if e.get("source") == "original"]
                    upstream[name]["manifest_original_entries"] = len(orig)
                    upstream[name]["manifest_original_gate_true"] = sum(1 for e in orig if e.get("gate") is True)
                except Exception:
                    pass
        if name == "main":
            upstream[name]["p30_ancestor_of_main"] = git_is_ancestor(
                repo, UPSTREAM_REFS["p30"], ref)
            upstream[name]["main_has_p30_report"] = git_has_path(repo, ref, "reports/tasks/p30.md")
            upstream[name]["main_has_p94_report"] = git_has_path(repo, ref, "reports/tasks/p94.md")
            main_signoff = git_show_text(repo, ref, "docs/ps4/release_signoff.md") or ""
            upstream[name]["main_signoff_has_cleanroom"] = "clean-room" in main_signoff.lower()

    # original cache probe
    cache = {"path": str(original_cache), "exists": Path(original_cache).exists()}
    if cache["exists"]:
        n, total = 0, 0
        for p in Path(original_cache).rglob("*"):
            if p.is_file():
                n += 1
                try:
                    total += p.stat().st_size
                except OSError:
                    pass
        cache.update({"file_count": n, "bytes": total})

    rows = []
    if len(baseline_blockers) != 15:
        raise RuntimeError(f"expected 15 baseline blockers, got {len(baseline_blockers)}")

    rv = probes["release_v21"]
    rel_v21_closed = bool(
        rv["published_pkg_contains_final_runtime_true_in"]
        and rv["repack_required_false_in"]
        and not (rv.get("live_release_verdict") or {}).get("repack_required", True)
    )
    console = probes["console"]
    console_closed = bool(
        console["verdict_gates_pass"] == 12 and console["verdict_gates_pending"] == 0
        and console["verdict_run_dir_verified"] is True
        and console["signoff_table"]["counts"]["PASS"] == 12
    )
    parity = probes["parity"]
    manifest = parity["manifest"]
    parity_reports = parity["reports"]
    real_parity_gap = any((r.get("verdict") == "ORIGINAL_PARITY_GAP") or
                          (r.get("diffs_exact_passed") == 0 and r.get("diffs_exact_failed", 0) > 0)
                          for r in parity_reports)
    real_parity_pass = any(
        (r.get("diffs_exact_passed") or 0) > 0 and (r.get("diffs_exact_failed") or 0) == 0
        for r in parity_reports)
    parity_closed = bool(
        manifest["entries_original"] > 0
        and manifest["entries_original_gate_true"] > 0
        and real_parity_pass and not real_parity_gap
    )
    parity_partial = bool(
        not parity_closed
        and (manifest["entries_original"] > 0 or bool(parity_reports))
    )
    em = probes["entry_modules"]
    mod_present = sum(1 for k in ("RuntimeStateTelemetry", "bcs_runtime", "scene3d", "bcs_save")
                      if em["modules"].get(k))
    modules_closed = mod_present == 4
    entry_closed = bool(em["entry_present"] and em["entry_markers"]["RuntimeEngine"]
                        and em["entry_markers"]["exit_requested"]
                        and bool(em["host_tests_present"]))
    entry_caveat = "auto-advance RecoveredFlowDriver present (input-driven flow not yet on this candidate)" \
        if em["auto_advance_driver"] and not em["input_driven_markers"] else ""
    runtime_core_closed = bool(em["modules"].get("runtime_engine") and em["runtime_docs_present"]
                               and bool(em["host_tests_present"]))
    rd = probes["reports_docs"]
    p28_report_candidate = rd["candidate_reports"]["reports/tasks/p28.md"]
    p28_report_upstream = bool(upstream.get("p28", {}).get("has_report"))
    scan_summary = scan.get("summary") or {}
    noplace_closed = bool(scan["tool_present"] and scan["exit_code"] == 0
                          and scan_summary.get("blockers") == 0 and scan_summary.get("findings") == 0)
    noplace_partial = bool(scan["tool_present"] and scan["exit_code"] != 0
                           and scan_summary.get("findings", 0) < 85)
    main_info = upstream.get("main", {})
    p30_merged_main = bool(main_info.get("p30_ancestor_of_main")
                           or main_info.get("main_has_p30_report"))
    # docs reconciliation on main: main must carry p94 report and no clean-room marker
    docs_main_closed = bool(main_info.get("available")
                            and main_info.get("main_has_p94_report") is True
                            and not main_info.get("main_signoff_has_cleanroom"))
    disp = rd["dispositions"]
    disp_summary = (disp or {}).get("summary") or {}
    counts = disp_summary.get("items_by_disposition") or {}
    disp_closed = bool(disp.get("present") and counts.get("still_open") == 0
                       and counts.get("partially_addressed_on_branch") == 0
                       and rd["candidate_reports"]["reports/tasks/p94.md"])
    base_disp = {"still_open": 7, "partially_addressed_on_branch": 37,
                 "resolved_on_branch": 9, "hardware_pending": 6,
                 "verified_documented_limitation": 7}
    disp_partial = bool(disp.get("present") and not disp_closed
                        and counts != base_disp)

    def map_status(component, text, ev, note=""):
        t = text.lower()
        if "v2.1 repack required" in t or "v2.1 repack with final" in t:
            return status_row(0, component, text, "CLOSED" if rel_v21_closed else "OPEN",
                              ev, note or ("contains final runtime proof present"
                                           if rel_v21_closed else "no published v2.1 PKG with final runtime proof"))
        if "0/12 console" in t:
            return status_row(0, component, text, "CLOSED" if console_closed else "OPEN",
                              ev, note or ("12/12 PASS with verified run dir" if console_closed
                                           else "0/12 console gates PASS; all PENDING/no verified PS4 run dir"))
        if "0 original golden traces" in t:
            st = "CLOSED" if parity_closed else ("PARTIAL" if parity_partial else "OPEN")
            return status_row(0, component, text, st, ev, note or (
                "original corpus + passing port-vs-original report" if parity_closed else
                ("original goldens/tool merged but no passing real port-vs-original parity" if parity_partial
                 else "0 source=original goldens / no port-vs-original parity report in candidate tree")))
        if "p14 parity tool not merged" in t:
            tool_ok = parity["tools"]["run_parity.py"] and parity["tools"]["diff.py"]
            st = "CLOSED" if (tool_ok and cache["exists"]) else ("PARTIAL" if tool_ok else "OPEN")
            return status_row(0, component, text, st, ev, note or (
                f"p14 tool present={tool_ok}; original cache present={cache['exists']} on audit host"))
        if "placeholder/stub findings remain" in t:
            st = "CLOSED" if noplace_closed else ("PARTIAL" if noplace_partial else "OPEN")
            return status_row(0, component, text, st, ev, note or (
                f"strict scan exit={scan['exit_code']} blockers={scan_summary.get('blockers')} "
                f"warnings={scan_summary.get('warnings')} findings={scan_summary.get('findings')} "
                f"rules={scan_summary.get('rules_triggered')}/{scan_summary.get('rules_total')} "
                f"(baseline 44/41/85 10/10)"))
        if "reports/tasks/p28.md" in t:
            st = "CLOSED" if p28_report_candidate else ("PARTIAL" if p28_report_upstream else "OPEN")
            return status_row(0, component, text, st, ev, note or (
                f"candidate p28 report={p28_report_candidate}; upstream p28 report={p28_report_upstream}"))
        if "does not wire runtimeengine" in t:
            st = "CLOSED" if entry_closed else ("PARTIAL" if em["entry_present"] else "OPEN")
            return status_row(0, component, text, st, ev, note or (
                "RuntimeEngine wired in ps4_entry.cpp + host entry test" + (f"; CAVEAT: {entry_caveat}" if entry_caveat else "")
                if entry_closed else "entry wiring incomplete"))
        if "p28 recovered runtime modules" in t:
            st = "CLOSED" if modules_closed else ("PARTIAL" if mod_present > 0 else "OPEN")
            return status_row(0, component, text, st, ev, note or (
                f"{mod_present}/4 modules present in candidate: {em['modules']}"))
        if "no runtime_engine.*" in t:
            st = "CLOSED" if runtime_core_closed else ("PARTIAL" if em["modules"].get("runtime_engine") else "OPEN")
            return status_row(0, component, text, st, ev, note or (
                f"runtime_engine={em['modules'].get('runtime_engine')} docs={em['runtime_docs_present']} "
                f"host_tests={em['host_tests_present']}"))
        if "agent-4/p30" in t and "unmerged into main" in t:
            return status_row(0, component, text, "CLOSED" if p30_merged_main else "OPEN", ev,
                              note or (f"main={main_info.get('tip')} p30_ancestor_of_main="
                                       f"{main_info.get('p30_ancestor_of_main')} "
                                       f"main_has_p30_report={main_info.get('main_has_p30_report')}"))
        if "canonical docs/register reconciliation" in t:
            return status_row(0, component, text, "CLOSED" if docs_main_closed else "OPEN", ev,
                              note or (f"p94 report candidate={rd['candidate_reports']['reports/tasks/p94.md']} "
                                       f"main={main_info.get('tip')} main_has_p94="
                                       f"{main_info.get('main_has_p94_report')} "
                                       f"main_cleanroom_docs={rd['main'].get('stale_cleanroom_docs')}"))
        if "66-items dispositions" in t:
            st = "CLOSED" if disp_closed else ("PARTIAL" if disp_partial else "OPEN")
            return status_row(0, component, text, st, ev, note or (
                f"dispositions={counts or 'missing'}; baseline={base_disp}; p94 report="
                f"{rd['candidate_reports']['reports/tasks/p94.md']}"))
        if "parity vs original and no-placeholder criteria unmet" in t:
            st = "CLOSED" if (parity_closed and noplace_closed) else "OPEN"
            return status_row(0, component, text, st, ev, note or (
                f"parity_closed={parity_closed}; no_placeholder_closed={noplace_closed}"))
        return status_row(0, component, text, "OPEN", ev, note or "unclassified blocker")

    for idx, (comp, text, raw) in enumerate(baseline_blockers, 1):
        if idx == 1:
            row = map_status(comp, text, {"release_v21": rv})
        elif idx == 2:
            row = map_status(comp, text, {"console": console})
        elif idx == 3:
            row = map_status(comp, text, {"parity": parity})
        elif idx == 4:
            row = map_status(comp, text, {"parity_tools": parity["tools"], "original_cache": cache})
        elif idx == 5:
            row = map_status(comp, text, {"scan": scan_summary, "scan_exit": scan["exit_code"]})
        elif idx == 6:
            row = map_status(comp, text, {"p28_upstream": upstream.get("p28"),
                                          "candidate_report": p28_report_candidate})
        elif idx == 7:
            row = map_status(comp, text, {"entry_modules": em})
        elif idx == 8:
            row = map_status(comp, text, {"modules": em["modules"], "scene3d_files": em["scene3d_files"],
                                          "p28_upstream": upstream.get("p28")})
        elif idx == 9:
            row = map_status(comp, text, {"runtime_engine": em["modules"].get("runtime_engine"),
                                          "docs": em["runtime_docs_present"],
                                          "host_tests": em["host_tests_present"]})
        elif idx == 10:
            row = map_status(comp, text, {"release_v21": rv})
        elif idx == 11:
            row = map_status(comp, text, {"main": main_info, "p30_upstream": upstream.get("p30")})
        elif idx == 12:
            row = map_status(comp, text, {"console": console})
        elif idx == 13:
            row = map_status(comp, text, {"main": rd["main"], "main_upstream": main_info})
        elif idx == 14:
            row = map_status(comp, text, {"dispositions": disp})
        elif idx == 15:
            row = map_status(comp, text, {"parity_closed": parity_closed,
                                          "noplace_closed": noplace_closed})
        else:
            row = status_row(idx, comp, text, "OPEN", {})
        row["index"] = idx
        row["id"] = f"B{idx:02d}"
        rows.append(row)

    closed = sum(1 for r in rows if r["status"] == "CLOSED")
    partial = sum(1 for r in rows if r["status"] == "PARTIAL")
    open_count = sum(1 for r in rows if r["status"] == "OPEN")
    gate_exit_zero = gate_res["exit_code"] == 0
    all_closed = closed == len(rows)
    release_ready_permitted = bool(gate_exit_zero and all_closed)
    if release_ready_permitted:
        recommended = "RELEASE_READY"
    else:
        recommended = "BLOCKED"

    summary = {
        "baseline_blocker_count": len(rows),
        "closed": closed,
        "partial": partial,
        "open": open_count,
        "remaining_not_closed": partial + open_count,
        "fresh_gate_exit_code": gate_res["exit_code"],
        "fresh_gate_status": gate_res["status"],
        "fresh_gate_blockers_count": gate_res["blockers_count"],
        "evidence_bundle_stale_vs_candidate": (
            (fresh_doc.get("tree") or {}).get("head") is not None),
        "release_ready_permitted": release_ready_permitted,
        "recommended_verdict": recommended,
        "note": ("Fresh release_gate status is included as a signal only; the candidate "
                 "evidence bundle is stale unless regenerated on the candidate head and "
                 "verified with --require-fresh-evidence."),
    }

    result = {
        "schema": SCHEMA,
        "tool": TOOL_ID,
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "baseline_ref": baseline_ref,
        "baseline_verdict_sha256": baseline_sha,
        "candidate": {
            "root": str(candidate_root),
            "head": cand_head,
            "tree": cand_tree,
            "dirty": bool(cand_status),
            "tracked_file_count": len(files),
        },
        "fresh_gate": gate_res,
        "placeholder_scan": {
            "tool_present": scan["tool_present"],
            "exit_code": scan["exit_code"],
            "summary": scan["summary"],
        },
        "probes": {
            "release_v21": rv,
            "console": console,
            "parity": {
                "manifest": manifest,
                "reports": parity_reports,
                "tools": parity["tools"],
                "original_cache": cache,
                "parity_closed": parity_closed,
                "real_parity_gap": real_parity_gap,
            },
            "entry_modules": em,
            "reports_docs": rd,
        },
        "upstream": upstream,
        "summary": summary,
        "blockers": rows,
    }
    return result


def render_markdown(result):
    s = result["summary"]
    lines = [
        "# p95 blocker closure audit (agent-27)",
        "",
        f"- Baseline: `{result['baseline_ref']}` verdict sha256 `{result['baseline_verdict_sha256']}` "
        f"({s['baseline_blocker_count']} blockers)",
        f"- Candidate: head `{result['candidate']['head']}` tree `{result['candidate']['tree']}` "
        f"dirty={result['candidate']['dirty']}",
        f"- Fresh release_gate exit `{s['fresh_gate_exit_code']}` status `{s['fresh_gate_status']}` "
        f"blockers `{s['fresh_gate_blockers_count']}`",
        f"- Placeholder strict scan: exit `{result['placeholder_scan']['exit_code']}` "
        f"summary `{result['placeholder_scan']['summary']}`",
        f"- Closure: **{s['closed']} CLOSED / {s['partial']} PARTIAL / {s['open']} OPEN** "
        f"({s['remaining_not_closed']} not closed)",
        f"- Recommended verdict: **{s['recommended_verdict']}** "
        f"(RELEASE_READY permitted={str(s['release_ready_permitted']).lower()})",
        "",
        "| # | Component | Status | Evidence / note | Baseline blocker |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in result["blockers"]:
        note = (r.get("note") or "").replace("|", "\\|")
        text = r["baseline_text"].replace("|", "\\|")
        lines.append(f"| {r['id']} | `{r['component']}` | {r['status']} | {note} | {text} |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="project git clone containing upstream refs/objects")
    ap.add_argument("--candidate-root", required=True, help="candidate git worktree to audit")
    ap.add_argument("--baseline-ref", default=BASELINE_REF_DEFAULT)
    ap.add_argument("--original-cache", default=r"C:\dgps4-cache\original",
                    help="original game cache path to probe (existence only)")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(argv)
    try:
        result = build_audit(Path(args.repo), Path(args.candidate_root),
                             args.baseline_ref, Path(args.original_cache))
    except Exception as exc:
        print(f"AUDIT ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        write_json(Path(args.json_out), result)
    if args.md_out:
        Path(args.md_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md_out).write_text(render_markdown(result) + "\n", encoding="utf-8", newline="\n")
    s = result["summary"]
    print(f"CLOSURE AUDIT candidate={result['candidate']['head']} "
          f"closed={s['closed']} partial={s['partial']} open={s['open']} "
          f"fresh_gate_exit={s['fresh_gate_exit_code']} status={s['fresh_gate_status']} "
          f"recommended={s['recommended_verdict']}")
    for r in result["blockers"]:
        print(f"  {r['id']} {r['status']:<7} [{r['component']}] {r['note'][:150]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
