#!/usr/bin/env python3
"""p95 helper (agent-33): p88 host UI parity evidence audit for the final release gate.

Reads the p88 owner evidence (parity JSON + capture harness report + shot mapping)
from a candidate worktree, verifies the pinned hashes/provenance, extracts the
measured original-vs-port counts, lists the explicit p88 blockers, and checks
whether the final release-gate evidence bundle actually references the p88 UI
parity evidence.  Deterministic, read-only on the candidate tree.

Usage:
    python tools/ps4/p95/agent33/p95_p88_ui_parity_audit.py \
        --repo-root <candidate> --out-json <audit.json> --out-md <audit.md>

Exit codes: 0 audit written; 2 precondition/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.p95.p88-ui-parity-audit.v1"
P88_HEAD = "b9c4a2427139fa1deb8a254f97e8cb8e217a3a86"
P88_MERGE = "a87c20152e6dba07b0fa8363a75948779113c649"
PARITY_PATH = "analysis/ui/runtime/p88_parity.json"
PARITY_SHA = "9ad5c993273db9b525a8222a8e83d445d64f4a7cd7af13e99a9309f65b7c543e"
PARITY_BYTES = 571117
HARNESS_PATH = "analysis/ui/runtime/p88_capture_harness.json"
HARNESS_SHA = "68d8044a3babb07064c61fb7420700d648216d7567656c1340b1f45d69e8b38f"
HARNESS_BYTES = 35666
MAPPING_PATH = "analysis/ui/runtime/p88_shot_mapping.json"
MAPPING_SHA = "b3ff1b05278313bef94f14f29c7513e60c85d322106e8f2370640508eb20ed16"
PORT_EXE_SHA = "f949d6c95d5f22fed85b1df6da763616ca15ee40f5651ce80964362361fa45d4"
P88_HEAD_FILES = [
    "src/ui/runtime/ui_parse.cpp",
    "src/ui/flow/ui_runtime_content.cpp",
    "src/ui/flow/ui_runtime_content.h",
    "src/ui/flow/ui_flow_runtime.cpp",
    "src/ui/flow/ui_flow_runtime.h",
    "src/ui/flow/ui_title_state_agent12.cpp",
    "src/ui/flow/ui_title_state_agent12.h",
    "src/ui/real/real_screen_renderer.cpp",
    "tools/ui/p88_parity.py",
    "tools/ui/p88_capture_harness.py",
    "tests/ui/test_p88_parity.py",
    "tests/ui/test_p88_capture_harness.py",
    "analysis/ui/runtime/p88_shot_mapping.json",
    "analysis/ui/runtime/p88_parity.json",
    "analysis/ui/runtime/p88_capture_harness.json",
    "analysis/ui/runtime/p88_agent56_runtime_content.json",
    "reports/tasks/p88.md",
    "reports/helpers/p88-agent-19.md",
    "reports/helpers/p88-agent-22.md",
    "reports/helpers/p88-agent-56.md",
]

# Explicit p88 blockers (source: reports/tasks/p88.md "Handoff / Next steps").
P88_EXPLICIT_BLOCKERS = [
    {
        "id": "p88_b1_ud7_glyph_atlas",
        "title": "U+00D7 glyph missing from main-stack font atlas (real asset blocker)",
        "evidence": "p88_capture_harness.json render.scenarios settings_basic/settings_confirm "
                    "text_missing_glyphs=1 (native GetOptionTexts formats %dx%d -> '960x720'); "
                    "committed atlas has codepoint 215 only in promptfont (112/120).",
    },
    {
        "id": "p88_b2_wb_setting_overlay",
        "title": "WB_Setting center-panel overlay/layout (PanelOverlay/BackgroundImage hides settings tabs/rows 1-2)",
        "evidence": "p88.md handoff: helper a3 isolated WB_Common_Frame + PanelOverlay/BackgroundImage "
                    "(DialogueBox_sub) overlay; settings UI MAE 21-27.",
    },
    {
        "id": "p88_b3_disabled_continue_style",
        "title": "Disabled Continue label styling unresolved (host C0C0C0 opaque vs original FF005A ~0.45 alpha)",
        "evidence": "p88.md handoff: native UINavButton disabled-content opacity/colour rule not recovered; "
                    "no native constant evidence.",
    },
    {
        "id": "p88_b4_title_version_string",
        "title": "Title version string host DEMO vs original Ver.1.0.2; Button_DeleteSaveGame enabled state unresolved",
        "evidence": "p88.md handoff: SYS_VERSION_DEMO_000 vs Ver.1.0.2; no recovered state-dependent rule / "
                    "SetIsEnabled call.",
    },
    {
        "id": "p88_b5_no_live_backgrounds",
        "title": "No live title 3D candle scene / movie / in-game 3D compositing in standalone host frames",
        "evidence": "p88_parity.json: 0/57 full-frame PASS, 57 full-frame FAIL; 4 UI_NEAR_MATCH / 53 UI_RESIDUAL.",
    },
    {
        "id": "p88_b6_unmapped_originals",
        "title": "9 original shots have no host port scenario",
        "evidence": "p88_shot_mapping.json: 9 no_port_scenario entries (splash/boot video card, probe, "
                    "after-level-rule, continue-load, after-fade).",
    },
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_out(root: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    return proc.stdout.strip() if proc.returncode == 0 else ""


def load_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def file_info(root: Path, rel: str) -> dict:
    p = root / rel
    if not p.is_file():
        return {"path": rel, "present": False}
    return {"path": rel, "present": True, "bytes": p.stat().st_size,
            "sha256": sha256_file(p)}


def audit_slice(root: Path) -> dict:
    head = git_out(root, "rev-parse", "HEAD")
    branch = git_out(root, "rev-parse", "--abbrev-ref", "HEAD")
    status = git_out(root, "status", "--porcelain")
    info = {
        "head": head, "branch": branch, "dirty": bool(status),
        "p88_head": P88_HEAD, "p88_merge_commit": P88_MERGE,
        "p88_head_is_ancestor": None,
        "merge_commit_is_ancestor": None,
        "key_files": [], "key_files_identical_to_p88_head": 0,
        "key_files_changed_by_later_slices": [],
    }
    if not head:
        return info
    r = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", P88_HEAD, head])
    info["p88_head_is_ancestor"] = r.returncode == 0
    r = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", P88_MERGE, head])
    info["merge_commit_is_ancestor"] = r.returncode == 0
    for rel in P88_HEAD_FILES:
        a = git_out(root, "rev-parse", f"{P88_HEAD}:{rel}")
        b = git_out(root, "rev-parse", f"HEAD:{rel}")
        same = bool(a) and a == b
        entry = {"path": rel, "p88_head_blob": a[:12] if a else None,
                 "candidate_blob": b[:12] if b else None, "same": same}
        info["key_files"].append(entry)
        if same:
            info["key_files_identical_to_p88_head"] += 1
        else:
            info["key_files_changed_by_later_slices"].append(rel)
    return info


def audit_evidence(root: Path) -> dict:
    out = {"parity": None, "harness": None, "mapping": None, "port_exe_sha256": PORT_EXE_SHA}
    parity = load_json(root / PARITY_PATH)
    if parity is not None:
        info = file_info(root, PARITY_PATH)
        info["matches_pinned_sha256"] = info.get("sha256") == PARITY_SHA
        info["matches_pinned_bytes"] = info.get("bytes") == PARITY_BYTES
        info["schema"] = parity.get("schema")
        summary = parity.get("summary") or {}
        info["entries_total"] = summary.get("entries_total")
        info["entries_compared"] = summary.get("entries_compared")
        info["entries_no_port_scenario"] = summary.get("entries_no_port_scenario")
        info["full_frame_pass"] = len(summary.get("full_frame_pass_entries") or [])
        info["full_frame_fail"] = len(summary.get("full_frame_fail_entries") or [])
        info["ui_near_match"] = len(summary.get("ui_near_match_entries") or [])
        info["ui_residual"] = len(summary.get("ui_residual_entries") or [])
        info["mapping_classes"] = summary.get("mapping_classes")
        info["matte_mode_counts"] = summary.get("matte_mode_counts")
        info["manifest_sha_checks"] = summary.get("manifest_sha_checks")
        info["sidecar_checks"] = summary.get("sidecar_checks")
        info["port_run"] = parity.get("port_run")
        out["parity"] = info
    harness = load_json(root / HARNESS_PATH)
    if harness is not None:
        info = file_info(root, HARNESS_PATH)
        info["matches_pinned_sha256"] = info.get("sha256") == HARNESS_SHA
        info["matches_pinned_bytes"] = info.get("bytes") == HARNESS_BYTES
        info["schema"] = harness.get("schema")
        info["ok"] = harness.get("ok")
        info["errors"] = harness.get("errors")
        render = harness.get("render") or {}
        info["frames_expected"] = render.get("frames_expected")
        info["scenarios_total"] = render.get("scenarios_total")
        info["render_failures"] = render.get("failures")
        missing = []
        for s in render.get("scenarios") or []:
            if isinstance(s, dict) and s.get("text_missing_glyphs"):
                missing.append({"scenario": s.get("scenario"),
                                "text_missing_glyphs": s.get("text_missing_glyphs"),
                                "draw_calls": s.get("draw_calls")})
        info["scenarios_with_missing_glyphs"] = missing
        par = harness.get("parity") or {}
        info["parity_evidence_sha256"] = par.get("evidence_sha256")
        info["parity_evidence_sha256_matches"] = par.get("evidence_sha256") == PARITY_SHA
        info["full_frame_pass_count"] = par.get("full_frame_pass_count")
        info["full_frame_fail_count"] = par.get("full_frame_fail_count")
        out["harness"] = info
    mapping = load_json(root / MAPPING_PATH)
    if mapping is not None:
        info = file_info(root, MAPPING_PATH)
        info["matches_pinned_sha256"] = info.get("sha256") == MAPPING_SHA
        entries = mapping.get("entries") if isinstance(mapping.get("entries"), list) else []
        info["entries"] = len(entries)
        info["mapping_classes"] = {}
        for e in entries:
            if isinstance(e, dict):
                k = str(e.get("mapping_class") or e.get("mapping") or "unknown")
                info["mapping_classes"][k] = info["mapping_classes"].get(k, 0) + 1
        out["mapping"] = info
    return out


def audit_wiring(root: Path, bundle_rel: str) -> dict:
    bundle = root / bundle_rel
    result = {
        "bundle_dir": bundle_rel,
        "bundle_present": bundle.is_dir(),
        "p88_parity_referenced_in_bundle": False,
        "p88_ui_parity_audit_in_bundle": False,
        "parity_component_evidence": [],
        "files_mentioning_p88_parity": [],
        "files_mentioning_p88_blockers": [],
        "notes": [],
    }
    if not bundle.is_dir():
        result["notes"].append("gate evidence bundle directory absent")
        return result
    comp = load_json(bundle / "components.json") or {}
    for c in comp.get("components") or []:
        if isinstance(c, dict) and c.get("id") == "parity_original":
            ev = c.get("evidence") or c.get("evidence_paths") or []
            result["parity_component_evidence"] = [
                e.get("path") if isinstance(e, dict) else e for e in ev]
    p88_tokens = ("p88_parity", "p88_ui_parity_audit", "p88-8d3e39a0",
                  "UI_NEAR_MATCH", "UI_RESIDUAL")
    blocker_tokens = ("U+00D7", "WB_Setting", "text_missing_glyphs", "Ver.1.0.2",
                      "p88_b1_ud7", "PanelOverlay")
    for p in sorted(bundle.rglob("*")):
        if not p.is_file():
            continue
        rel = str(p.relative_to(bundle)).replace("\\", "/")
        if p.suffix.lower() not in (".json", ".txt", ".md"):
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        if any(t in text for t in p88_tokens):
            result["files_mentioning_p88_parity"].append(rel)
        if any(t in text for t in blocker_tokens):
            result["files_mentioning_p88_blockers"].append(rel)
        if rel == "p88_ui_parity_audit.json":
            result["p88_ui_parity_audit_in_bundle"] = True
    result["p88_parity_referenced_in_bundle"] = any(
        "p88" in str(e) for e in result["parity_component_evidence"])
    if not result["p88_parity_referenced_in_bundle"]:
        result["notes"].append(
            "parity_original component evidence does not reference any p88 file "
            "(p88 real original-vs-port pairs not wired into gate evidence)")
    if not result["files_mentioning_p88_blockers"]:
        result["notes"].append(
            "no gate evidence file documents the p88 explicit blockers "
            "(U+00D7 atlas, WB_Setting overlay, disabled Continue, version, no live backgrounds)")
    return result


def audit_candidate_port_exe(path_str: str) -> dict | None:
    if not path_str:
        return None
    p = Path(path_str)
    if not p.is_file():
        return {"path": str(p), "present": False, "pinned_sha256": PORT_EXE_SHA}
    sha = sha256_file(p)
    return {"path": str(p), "present": True, "bytes": p.stat().st_size,
            "sha256": sha, "pinned_sha256": PORT_EXE_SHA,
            "matches_pinned": sha == PORT_EXE_SHA}


def build_audit(root: Path, bundle_rel: str, port_exe: str = "") -> dict:
    sl = audit_slice(root)
    ev = audit_evidence(root)
    wiring = audit_wiring(root, bundle_rel)
    parity = ev.get("parity") or {}
    harness = ev.get("harness") or {}
    port_exe_info = audit_candidate_port_exe(port_exe)
    evidence_provenance = {
        "pinned_port_exe_sha256": PORT_EXE_SHA,
        "candidate_built_port_exe": port_exe_info,
        "reproducible_on_candidate_build": (
            None if port_exe_info is None else bool(port_exe_info.get("matches_pinned"))),
        "note": "p88_parity.json port_run.exe pins the p88-head build; if the tracked "
                "candidate build differs (e.g. after p90 real_flow_demo changes), the "
                "parity evidence must be regenerated before gate use.",
    }
    checks = [
        {"id": "p88_head_merged", "ok": bool(sl["p88_head_is_ancestor"])},
        {"id": "p88_merge_commit_present", "ok": bool(sl["merge_commit_is_ancestor"])},
        {"id": "p88_parity_sha_pinned", "ok": bool(parity.get("matches_pinned_sha256"))},
        {"id": "p88_parity_bytes_pinned", "ok": bool(parity.get("matches_pinned_bytes"))},
        {"id": "p88_harness_sha_pinned", "ok": bool(harness.get("matches_pinned_sha256"))},
        {"id": "p88_harness_bytes_pinned", "ok": bool(harness.get("matches_pinned_bytes"))},
        {"id": "p88_mapping_sha_pinned",
         "ok": bool((ev.get("mapping") or {}).get("matches_pinned_sha256"))},
        {"id": "p88_harness_ok", "ok": harness.get("ok") is True and not harness.get("errors")},
        {"id": "p88_parity_provenance_manifest_66",
         "ok": bool((((parity.get("manifest_sha_checks") or {}).get("mismatched_entries") == [])
                     and ((parity.get("manifest_sha_checks") or {}).get("missing_manifest_sha_entries") == [])))},
        {"id": "p88_parity_three_clear_matte_57",
         "ok": (parity.get("matte_mode_counts") or {}).get("three_clear_matte") == 57},
        {"id": "p88_port_exe_pinned",
         "ok": ((parity.get("port_run") or {}).get("exe") or {}).get("sha256") == PORT_EXE_SHA},
        {"id": "p88_gate_bundle_documents_blockers",
         "ok": bool(wiring["files_mentioning_p88_blockers"])},
        {"id": "p88_gate_parity_component_references_p88",
         "ok": bool(wiring["p88_parity_referenced_in_bundle"])},
    ]
    if port_exe_info is not None:
        checks.append({
            "id": "p88_port_exe_matches_candidate_build",
            "ok": bool(port_exe_info.get("matches_pinned")),
        })
    failed_checks = [c["id"] for c in checks if not c["ok"]]
    return {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "tool": "tools/ps4/p95/agent33/p95_p88_ui_parity_audit.py",
        "candidate_root": str(root),
        "candidate": sl,
        "evidence": ev,
        "evidence_provenance": evidence_provenance,
        "explicit_blockers": P88_EXPLICIT_BLOCKERS,
        "gate_evidence_wiring": wiring,
        "checks": checks,
        "failed_checks": failed_checks,
        "parity_verdict": {
            "full_frame_pass": parity.get("full_frame_pass"),
            "full_frame_fail": parity.get("full_frame_fail"),
            "ui_near_match": parity.get("ui_near_match"),
            "ui_residual": parity.get("ui_residual"),
            "entries_compared": parity.get("entries_compared"),
            "status": "BLOCKED" if parity.get("full_frame_pass") == 0 else "CHECK",
        },
    }


def render_md(a: dict) -> str:
    sl = a["candidate"]
    ev = a["evidence"]
    par = ev.get("parity") or {}
    har = ev.get("harness") or {}
    w = a["gate_evidence_wiring"]
    lines = [
        "# p95 agent-33 — p88 UI parity evidence audit",
        "",
        f"- generated_utc: `{a['generated_utc']}`",
        f"- candidate head: `{sl.get('head')}` dirty={sl.get('dirty')}",
        f"- p88 head `{P88_HEAD[:8]}` ancestor: **{sl.get('p88_head_is_ancestor')}**; "
        f"merge `{P88_MERGE[:8]}` ancestor: **{sl.get('merge_commit_is_ancestor')}**",
        f"- key p88 files identical to p88 head: **{sl.get('key_files_identical_to_p88_head')}/{len(sl.get('key_files') or [])}**; "
        f"changed by later slices: {sl.get('key_files_changed_by_later_slices')}",
        "",
        "## Evidence (pinned hashes)",
        f"- `p88_parity.json`: {par.get('bytes')} B sha256 `{par.get('sha256')}` "
        f"pinned_match={par.get('matches_pinned_sha256')}",
        f"- `p88_capture_harness.json`: {har.get('bytes')} B sha256 `{har.get('sha256')}` "
        f"pinned_match={har.get('matches_pinned_sha256')} ok={har.get('ok')}",
        f"- `p88_shot_mapping.json`: sha256 `{(ev.get('mapping') or {}).get('sha256')}` "
        f"pinned_match={(ev.get('mapping') or {}).get('matches_pinned_sha256')}",
        "",
        "## Measured parity verdict",
        f"- entries total `{par.get('entries_total')}`, compared `{par.get('entries_compared')}`, "
        f"no_port_scenario `{par.get('entries_no_port_scenario')}`",
        f"- full-frame: **{par.get('full_frame_pass')} PASS / {par.get('full_frame_fail')} FAIL**",
        f"- UI layer: **{par.get('ui_near_match')} UI_NEAR_MATCH / {par.get('ui_residual')} UI_RESIDUAL**",
        f"- matte: `{par.get('matte_mode_counts')}`",
        f"- port exe sha256 `{((par.get('port_run') or {}).get('exe') or {}).get('sha256')}`",
        f"- candidate-built port exe: `{a.get('evidence_provenance', {}).get('candidate_built_port_exe')}`",
        f"- harness frames_expected `{har.get('frames_expected')}`, failures `{har.get('render_failures')}`; "
        f"scenarios with missing glyphs: `{har.get('scenarios_with_missing_glyphs')}`",
        "",
        "## Explicit p88 blockers",
    ]
    for b in a["explicit_blockers"]:
        lines.append(f"- **{b['id']}** — {b['title']}  \n  {b['evidence']}")
    lines += [
        "",
        "## Gate evidence wiring",
        f"- bundle: `{w.get('bundle_dir')}` present={w.get('bundle_present')}",
        f"- parity_original evidence: `{w.get('parity_component_evidence')}`",
        f"- files mentioning p88 parity: `{w.get('files_mentioning_p88_parity')}`",
        f"- files mentioning p88 blockers: `{w.get('files_mentioning_p88_blockers')}`",
        f"- notes: `{w.get('notes')}`",
        "",
        "## Checks",
    ]
    for c in a["checks"]:
        lines.append(f"- `{c['id']}`: {'PASS' if c['ok'] else 'FAIL'}")
    lines.append(f"\n- failed checks: `{a['failed_checks']}`")
    lines.append(f"- parity verdict: **{a['parity_verdict']['status']}** (full-frame "
                 f"{a['parity_verdict']['full_frame_pass']}/"
                 f"{(a['parity_verdict']['full_frame_pass'] or 0) + (a['parity_verdict']['full_frame_fail'] or 0)} PASS)")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--bundle-rel", default="analysis/release_gate/final")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-md", default="")
    ap.add_argument("--port-exe", default="",
                    help="optional path to the candidate-built dg_ui_real_flow_demo.exe "
                         "to compare against the p88 evidence pin")
    args = ap.parse_args(argv)
    root = Path(args.repo_root).resolve()
    if not root.is_dir():
        print(f"ERROR: repo root not found: {root}", file=sys.stderr)
        return 2
    audit = build_audit(root, args.bundle_rel, args.port_exe)
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8", newline="\n")
    if args.out_md:
        out_md = Path(args.out_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_md(audit), encoding="utf-8", newline="\n")
    print(f"p88 audit: verdict={audit['parity_verdict']['status']} "
          f"full_frame={audit['parity_verdict']['full_frame_pass']} PASS / "
          f"{audit['parity_verdict']['full_frame_fail']} FAIL "
          f"failed_checks={audit['failed_checks']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
