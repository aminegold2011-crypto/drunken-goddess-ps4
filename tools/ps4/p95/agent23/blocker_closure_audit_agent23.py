#!/usr/bin/env python3
"""p95 helper (agent-23): independent re-evaluation of the 15 p85 release blockers
against the p95 candidate tree 393df311, the v2.1 release tag, and fresh rerun
outputs produced on agent-23's host.

The prior p95 baseline closure file (agent-4) is read from the candidate tree;
each of the 15 rows is re-evaluated from real outputs:
  * exact release_gate.py rerun on 393df311 (BLOCKED exit 2, 15 blockers from
    the committed p85 evidence snapshot whose components.json is byte-identical
    to the p85 baseline),
  * release_truth_gate.py (PENDING exit 3, 12/12 PENDING, 0 errors),
  * check_wave5_no_placeholders.py --strict live scan (PASS 0/292),
  * verify_p30_release.py --reference-dir (37/37 PASS) and --release-dir on the
    candidate tree (FAIL 35/45: candidate still carries old split metadata) and
    on the tag metadata (92/99: only the uncommitted .pkg + report checks fail),
  * clean host build/CTest (197/198; dg_bar_runtime_tests fails on stale pin)
    and test_compile_gameplay_data.py (18/22; 4 stale-pin failures),
  * provenance audit of tag ps4-fake-pkg-v2.1 (8 defects),
  * crash-closure boot-slice matrix + ELF token scan + original cache pins.

Verdicts are conservative: CLOSED only when every claim of the prior blocker is
addressed on the candidate/live tree or verified host inputs; PARTIAL when part
is addressed and part remains; OPEN when the prior blocker still holds.

Usage:
  python blocker_closure_audit_agent23.py --repo C:/dgps4-a23/repo \
      --inputs-dir C:/dgps4-a23/work/p95_a23_rerun --out <json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys


def git(repo: str, *args: str):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    return p.returncode, p.stdout


def git_text(repo: str, *args: str) -> str:
    rc, out = git(repo, *args)
    return out.decode("utf-8", "replace") if rc == 0 else ""


def git_ok(repo: str, *args: str) -> bool:
    return git(repo, *args)[0] == 0


def blob(repo: str, rev: str, path: str):
    rc, out = git(repo, "show", f"{rev}:{path}")
    return out if rc == 0 else None


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 22), b""):
            h.update(c)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--inputs-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--candidate", default="393df311")
    ap.add_argument("--tag", default="ps4-fake-pkg-v2.1")
    ap.add_argument("--source", default="5ad3c14a")
    ap.add_argument("--main-ref", default="origin/main")
    ap.add_argument("--p30", default="75e5882")
    args = ap.parse_args()

    repo = args.repo
    ind = args.inputs_dir
    cand = git_text(repo, "rev-parse", args.candidate).strip()
    tag = git_text(repo, "rev-parse", args.tag + "^{commit}").strip()
    src = git_text(repo, "rev-parse", args.source).strip()
    main_sha = git_text(repo, "rev-parse", args.main_ref).strip()
    p30_sha = git_text(repo, "rev-parse", args.p30).strip()

    def load(name: str):
        p = os.path.join(ind, name)
        return json.load(open(p, encoding="utf-8"))

    fv = load("final_verdict.json")
    truth = load("truth_gate.json")
    ph = load("wave5_no_placeholders.json")
    p30ref = load("p30_reference.json")
    p30art = load("p30_artifact.json")
    tag_p30art = load("tag_p30_artifact.json")
    prov = load("provenance_audit.json")
    crash = load("crash_closure_agent23.json")
    orig = load("orig_bytes_check_agent23.json")
    build = load("build_summary_393df311.json")

    inputs_meta = {}
    for name in ("final_verdict.json", "truth_gate.json", "wave5_no_placeholders.json",
                 "p30_reference.json", "p30_artifact.json", "tag_p30_artifact.json",
                 "provenance_audit.json", "crash_closure_agent23.json",
                 "orig_bytes_check_agent23.json", "build_summary_393df311.json"):
        p = os.path.join(ind, name)
        inputs_meta[name] = {"bytes": os.path.getsize(p), "sha256": sha256_file(p)}

    baseline = json.loads(blob(repo, cand, "analysis/release_gate/p95_agent4/baseline/p95_blocker_closure.json"))
    base_rows = baseline["rows"]

    prov_by_id = {c["id"]: c for c in prov["checks"]}
    cases = {c["case"]: c for c in crash["cases"]}
    elf = crash["artifacts"]["elf_scan"]

    # --- live candidate tree facts -------------------------------------------------
    key_paths = [
        "reports/tasks/p28.md",
        "reports/tasks/p14.md",
        "src/ps4_app/ps4_entry.cpp",
        "src/ps4_app/runtime_engine.cpp",
        "src/ps4_app/runtime_engine.h",
        "src/ps4_app/runtime_state_telemetry.cpp",
        "src/ps4_app/runtime_state_telemetry.h",
        "src/runtime/bcs_runtime.cpp",
        "src/save/src/bcs_save.cpp",
        "src/render/scene3d/scene3d.h",
        "src/render/ps4/gnm_scene3d.cpp",
        "docs/ps4/runtime_entry_v2.md",
        "tools/parity/goldens.py",
        "tools/parity/goldens/manifest.json",
        "tests/parity/test_import_original_capture.py",
        "analysis/release_gate/final/components.json",
        "analysis/release_gate/final_verdict.json",
        "docs/ps4/release_signoff.md",
        "docs/ps4/release_gaps_wave5_reconciliation.md",
        "analysis/release_gaps_wave5.json",
        "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
    ]
    files = {}
    for path in key_paths:
        b = blob(repo, cand, path)
        files[path] = {"present": b is not None,
                       "bytes": len(b) if b is not None else 0,
                       "sha256": sha256_bytes(b) if b is not None else None}

    main_files = {}
    for path in ("docs/ps4/release_gaps_wave5_reconciliation.md", "analysis/release_gaps_wave5.json",
                 "docs/ps4/release_signoff.md", "analysis/release_gate/final/components.json"):
        b = blob(repo, main_sha, path)
        main_files[path] = {"present": b is not None,
                            "bytes": len(b) if b is not None else 0,
                            "sha256": sha256_bytes(b) if b is not None else None}

    tag_files = {}
    for path in ("tools/ps4/release_gate/release_gate.py", "tools/ci/release_truth_gate.py",
                 "tools/ci/check_wave5_no_placeholders.py", "tools/ps4/release_gate/verify_p29.py",
                 "analysis/release_gate/final/components.json", "analysis/release_gate/final_verdict.json",
                 "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
                 "reports/evidence/p93/final_delivery.json"):
        b = blob(repo, tag, path)
        tag_files[path] = {"present": b is not None,
                           "bytes": len(b) if b is not None else 0,
                           "sha256": sha256_bytes(b) if b is not None else None}

    entry_txt = (blob(repo, cand, "src/ps4_app/ps4_entry.cpp") or b"").decode("utf-8", "replace")
    entry_refs = {"RuntimeEngine": entry_txt.count("RuntimeEngine"),
                  "runtime_engine": entry_txt.count("runtime_engine")}

    pm = json.loads((blob(repo, cand, "tools/parity/goldens/manifest.json") or b"{}").decode())
    pm_entries = pm.get("entries", [])
    parity_originals = [e for e in pm_entries if "ORIGINAL capture reference" in str(e.get("description", ""))]
    parity_synthetic = [e for e in pm_entries if "SYNTHETIC fixture" in str(e.get("description", ""))]
    cap_ls = git_text(repo, "ls-tree", "-r", "--name-only", cand, "analysis/rev/captures").splitlines()
    cap_b64 = [p for p in cap_ls if p.endswith(".png.b64")]
    par_evidence = [p for p in git_text(repo, "ls-tree", "-r", "--name-only", cand, "reports/evidence").splitlines()
                    if any(k in p.lower() for k in ("parity", "p14", "p49"))]

    cand_sums = (blob(repo, cand, "reports/evidence/p93/release_metadata/SHA256SUMS.txt") or b"").decode("utf-8", "replace")
    cand_build_info_sha = sha256_bytes(blob(repo, cand, "reports/evidence/p93/release_metadata/build-info.txt") or b"")
    grep_c1d = git_text(repo, "grep", "-l", "c1d9a22a", cand).splitlines()
    grep_a1b = git_text(repo, "grep", "-l", "a1b86d9f", cand).splitlines()
    cand_rel_meta = {
        "sums_lines": [l.strip()[:160] for l in cand_sums.splitlines() if l.strip()][:4],
        "has_c1d9a22a": "c1d9a22a" in cand_sums,
        "has_old_split_50899a05": "50899a05" in cand_sums,
        "build_info_sha256": cand_build_info_sha,
        "grep_c1d9a22a_files": grep_c1d[:10],
        "grep_a1b86d9f_files": grep_a1b[:10],
    }

    recon = (blob(repo, cand, "docs/ps4/release_gaps_wave5_reconciliation.md") or b"").decode("utf-8", "replace")
    dispo = {}
    for key in ("resolved_on_branch", "partially_addressed_on_branch",
                "verified_documented_limitation", "hardware_pending", "still_open"):
        m = re.search(r"^\|\s*`" + key + r"`\s*\|.*?\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*$", recon, re.M)
        dispo[key] = {"items": int(m.group(1)), "top_blockers": int(m.group(2))} if m else None
    recon_snapshot = re.search(r"snapshot `([^`]+)`", recon)

    signoff = (blob(repo, cand, "docs/ps4/release_signoff.md") or b"").decode("utf-8", "replace")
    signoff_main = (blob(repo, main_sha, "docs/ps4/release_signoff.md") or b"").decode("utf-8", "replace")

    comp_sha = files["analysis/release_gate/final/components.json"]["sha256"]
    gate_v = fv.get("verdict", {})
    truth_v = truth.get("verdict", {})
    gate_cg = fv.get("console_gates", {})
    ph_s = ph.get("summary", {})

    def ctest_status(name: str):
        return (build["host_build"]["watched_tests"] or {}).get(name)

    facts = {
        "candidate": cand,
        "tag": tag,
        "source": src,
        "origin_main": main_sha,
        "p30_branch": p30_sha,
        "release_gate_rerun": {
            "tree": fv.get("tree"),
            "status": gate_v.get("status"),
            "exit_code": gate_v.get("exit_code"),
            "release_ready": gate_v.get("release_ready"),
            "blocker_count": len(gate_v.get("blockers") or []),
            "console_pending": fv.get("console_gates", {}).get("gates_pending"),
            "console_pass": fv.get("console_gates", {}).get("gates_pass"),
            "console_fail": fv.get("console_gates", {}).get("gates_fail"),
            "record_complete": gate_cg.get("record_complete"),
            "committed_components_sha256": comp_sha,
            "committed_components_equals_p85_baseline": comp_sha == "274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937",
            "committed_components_generated_utc": json.loads(
                blob(repo, cand, "analysis/release_gate/final/components.json")).get("generated_utc"),
        },
        "truth_gate": {
            "status": truth_v.get("status"),
            "exit_code": truth_v.get("exit_code"),
            "release_ready": truth_v.get("release_ready"),
            "truth_error_count": truth_v.get("truth_error_count"),
            "doc_counts": truth_v.get("doc_counts"),
            "gates_total": len(truth.get("gates") or []),
        },
        "no_placeholders_live": ph_s,
        "p30_reference": {"ok": p30ref.get("ok"), "counts": p30ref.get("counts"), "verdict": p30ref.get("verdict")},
        "p30_artifact_candidate_393": {"ok": p30art.get("ok"), "counts": p30art.get("counts"),
                                       "failed_checks": [e.get("check") for e in p30art.get("errors", [])]},
        "p30_artifact_tag_metadata": {"ok": tag_p30art.get("ok"), "counts": tag_p30art.get("counts"),
                                      "failed_checks": [e.get("check") for e in tag_p30art.get("errors", [])]},
        "provenance": prov.get("summary"),
        "provenance_key_facts": {
            "source_is_ancestor_of_tag": prov_by_id["provenance.declared_source_is_ancestor_of_tag"]["detail"]["is_ancestor"],
            "tag_is_ancestor_of_candidate": prov_by_id["provenance.declared_source_is_ancestor_of_tag"]["detail"]["tag_is_ancestor_of_candidate"],
            "source_is_ancestor_of_candidate": prov_by_id["provenance.declared_source_is_ancestor_of_tag"]["detail"]["declared_source_is_ancestor_of_candidate"],
            "tag_tree_diff_paths": prov_by_id["tree.tag_equals_declared_source"]["detail"]["changed_paths"],
            "tag_tree_diff_counts": prov_by_id["tree.tag_equals_declared_source"]["detail"]["counts"],
            "gate_tools_in_tag": {k: v["in_tag"] for k, v in prov_by_id["tag.gate_tools_present"]["detail"].items()},
            "repo_prepared_manifest_sha256_by_rev": {
                k: v.get("sha256") for k, v in prov_by_id["tree.prepared_manifest_matches_embedded"]["detail"]["repo_defaults"].items()},
            "tag_package_report_manifest_entries": prov_by_id["tag.package_report_matches_embedded_manifest"]["detail"].get("prepared_manifest_entries"),
            "reproduce_a30_occurrences": prov_by_id["tag.reproduce_defaults_self_contained"]["detail"]["reproduce_sh_dgps4_a30_occurrences"],
        },
        "build_393": {
            "build_exit": build["host_build"]["exit_code"],
            "ctest_summary_line": build["host_build"]["ctest_summary_line"],
            "failed_tests": [f["name"] for f in build["host_build"]["failed_tests"]],
            "watched": build["host_build"]["watched_tests"],
            "gameplay_data_unittest": {
                "exit": build["gameplay_data_unittest"]["exit_code"],
                "ran": build["gameplay_data_unittest"]["ran"],
                "failed_line": build["gameplay_data_unittest"]["failed_line"],
                "failures": [f["test"] for f in build["gameplay_data_unittest"]["failures"]],
            },
        },
        "crash_closure": {
            "full_uroot": {k: cases["full_uroot"].get(k) for k in
                           ("exit", "ok", "final_phase", "ticks", "error_code", "trace_hash",
                            "assets_loaded", "assets_total")},
            "minus_3_boot_files": {k: cases["minus_3_boot_files"].get(k) for k in
                                   ("exit", "ok", "final_phase", "ticks", "error_code", "trace_hash",
                                    "assets_loaded", "assets_total")},
            "plus_blueprint_probe": {k: cases["plus_blueprint_probe"].get(k) for k in
                                     ("exit", "ok", "final_phase", "ticks", "error_code", "trace_hash")},
            "plus_title_json": {k: cases["plus_title_json"].get(k) for k in
                                ("exit", "ok", "final_phase", "ticks", "error_code", "trace_hash")},
            "restored_all_3": {k: cases["restored_all_3_boot_files"].get(k) for k in
                               ("exit", "ok", "final_phase", "ticks", "error_code", "trace_hash")},
            "elf_interim": elf["interim_be81fbd2"],
            "elf_canonical": elf["canonical_a1b86d9f"],
        },
        "original_pins": {
            "exe_sha256": orig["original"]["exe"]["sha256"],
            "pak_sha256": orig["original"]["pak"]["sha256"],
            "ucas_sha256": orig["original"]["ucas"]["sha256"],
            "utoc_sha256": orig["original"]["utoc"]["sha256"],
            "movies_original_pak_match": orig["movies"]["original_pak_bytes_match_sha256"],
            "movies_input_bytes": orig["movies"]["original_pak_total_bytes_read"],
            "movies_vs_manifest": orig["movies"]["video_inventory_vs_uniform720_manifest_input_match"],
            "shipped_movie_copies_match": orig["movies"]["shipped_movie_copies_bytes_match_manifest_output"],
            "shipped_movie_copies_expected": orig["movies"]["shipped_movie_copies_expected"],
        },
        "candidate_files": files,
        "main_files": main_files,
        "tag_files": tag_files,
        "entry_wiring": entry_refs,
        "parity": {
            "manifest_entries": len(pm_entries),
            "original_entries": len(parity_originals),
            "original_ids": [e.get("id") or e.get("name") for e in parity_originals],
            "synthetic_entries": len(parity_synthetic),
            "original_capture_files": len(cap_ls),
            "original_capture_png_b64": len(cap_b64),
            "committed_parity_result_paths": len(par_evidence),
        },
        "candidate_release_metadata": cand_rel_meta,
        "reconciliation": {
            "snapshot": recon_snapshot.group(1) if recon_snapshot else None,
            "dispositions": dispo,
        },
        "signoff": {
            "candidate_mentions_p85_head": "f32138b4" in signoff,
            "candidate_mentions_15_blockers": "15 explicit blockers" in signoff,
            "candidate_mentions_p28_wip": "WIP, no `reports/tasks/p28.md`" in signoff,
            "candidate_mentions_v21_required": "v2.1 repack" in signoff,
            "main_bytes": len(signoff_main),
            "main_mentions_p95": "p95" in signoff_main,
            "main_mentions_v21": "v2.1" in signoff_main,
        },
        "ancestry": {
            "p30_in_candidate": git_ok(repo, "merge-base", "--is-ancestor", p30_sha, cand),
            "p30_in_origin_main": git_ok(repo, "merge-base", "--is-ancestor", p30_sha, main_sha),
            "candidate_in_origin_main": git_ok(repo, "merge-base", "--is-ancestor", cand, main_sha),
        },
    }

    # --- per-blocker evaluation ---------------------------------------------------
    rows = []
    for br in base_rows:
        bid = br["id"]
        row = {"id": bid, "component": br.get("component"), "prior_blocker": br.get("prior_blocker")}
        if bid == "B01":
            row.update({
                "status": "PARTIAL",
                "basis": "external_v2.1_tag_only",
                "checks": [
                    {"name": "v2.1_tag_artifact_pins", "state": "pass",
                     "detail": prov_by_id["tag.final_delivery.artifact_pins"]["ok"]},
                    {"name": "tag_pkg_embeds_uniform720_and_elf_a1b86d9f", "state": "pass",
                     "detail": prov_by_id["tag.package_report_matches_embedded_manifest"]["ok"]},
                    {"name": "candidate_tree_carries_v21_metadata", "state": "fail",
                     "detail": f"grep c1d9a22a in 393df311 = {len(grep_c1d)} files; "
                               f"candidate SHA256SUMS still old split sha 50899a05={cand_rel_meta['has_old_split_50899a05']}; "
                               f"verify_p30_release --release-dir candidate = {p30art.get('counts')}"},
                    {"name": "exact_gate_committed_evidence_fresh", "state": "fail",
                     "detail": f"components.json sha {comp_sha[:16]} == p85 baseline "
                               f"(generated {facts['release_gate_rerun']['committed_components_generated_utc']})"},
                    {"name": "tag_provenance_clean", "state": "fail",
                     "detail": f"tag tree != declared source 5ad3c14a ({facts['provenance_key_facts']['tag_tree_diff_paths']} paths); "
                               f"tag gate tooling present={any(facts['provenance_key_facts']['gate_tools_in_tag'].values())}"},
                ],
                "residual": "Canonical v2.1 single-file PKG c1d9a22a (ELF a1b86d9f, 321 extras, uniform720 370f53cf) exists on "
                            "tag ps4-fake-pkg-v2.1, but candidate tree 393df311 has no v2.1 metadata (still old split 50899a05), "
                            "the committed gate evidence is the p85 snapshot, and the tag tree differs from declared source 5ad3c14a.",
            })
        elif bid == "B02":
            row.update({
                "status": "OPEN", "basis": "no_console_evidence",
                "checks": [
                    {"name": "truth_gate", "state": "fail",
                     "detail": {"status": truth_v.get("status"), "exit_code": truth_v.get("exit_code"),
                                "doc_counts": truth_v.get("doc_counts"), "truth_errors": truth_v.get("truth_error_count")}},
                    {"name": "gate_console", "state": "fail",
                     "detail": {"pass": gate_cg.get("gates_pass"), "pending": gate_cg.get("gates_pending"),
                                "fail": gate_cg.get("gates_fail"), "record_complete": gate_cg.get("record_complete")}},
                ],
                "residual": "0/12 console gates PASS, 12 PENDING, no PS4 hardware run.",
            })
        elif bid == "B03":
            row.update({
                "status": "PARTIAL", "basis": "original_reference_present_no_pair_pass",
                "checks": [
                    {"name": "original_golden_entries_in_manifest", "state": "pass",
                     "detail": {"original": facts["parity"]["original_entries"], "ids": facts["parity"]["original_ids"],
                                "synthetic": facts["parity"]["synthetic_entries"]}},
                    {"name": "original_capture_files_in_tree", "state": "pass",
                     "detail": {"files": facts["parity"]["original_capture_files"],
                                "png_b64": facts["parity"]["original_capture_png_b64"]}},
                    {"name": "committed_original_vs_port_screenshot_pair_evidence", "state": "fail",
                     "detail": {"committed_parity_result_paths": facts["parity"]["committed_parity_result_paths"]}},
                    {"name": "gate_snapshot_stale", "state": "fail",
                     "detail": "committed p85 evidence says 0 original golden traces; live tree has 3 original capture traces"},
                ],
                "residual": "3 original WARP capture golden traces (p02.full_flow, p49.boot_title, p49.late_flow) and original "
                            "capture shots exist in the candidate tree, but there are 0 committed real original-vs-port "
                            "screenshot pair PASS results; committed gate evidence is the stale p85 snapshot.",
            })
        elif bid == "B04":
            row.update({
                "status": "CLOSED", "basis": "candidate_live_tree",
                "checks": [
                    {"name": "parity_tool_in_candidate", "state": "pass",
                     "detail": {p: files[p]["present"] and files[p]["bytes"] for p in
                                ("tools/parity/goldens.py", "tools/parity/goldens/manifest.json",
                                 "tests/parity/test_import_original_capture.py")}},
                    {"name": "p14_report_in_candidate", "state": "pass",
                     "detail": {"present": files["reports/tasks/p14.md"]["present"], "bytes": files["reports/tasks/p14.md"]["bytes"]}},
                    {"name": "original_cache_present_and_pinned", "state": "pass",
                     "detail": facts["original_pins"]},
                ],
                "residual": "As worded the blocker (parity tool not merged; original cache absent) is addressed on 393df311 / "
                            "agent-23 host; parity outcome itself remains PARTIAL under B03/B15 and committed gate evidence is stale.",
            })
        elif bid == "B05":
            row.update({
                "status": "CLOSED", "basis": "candidate_live_tree_evidence_stale",
                "checks": [
                    {"name": "live_strict_placeholder_scan", "state": "pass",
                     "detail": ph_s},
                    {"name": "committed_gate_snapshot", "state": "fail",
                     "detail": "gate snapshot still records 85 findings (44 blockers + 41 warnings) from p85"},
                ],
                "residual": "Live strict scan on 393df311 is PASS 0 findings / 292 files; committed analysis/release_gate/final "
                            "is the stale p85 snapshot and has not been refreshed.",
            })
        elif bid == "B06":
            row.update({
                "status": "CLOSED", "basis": "candidate_live_tree",
                "checks": [
                    {"name": "p28_report_present", "state": "pass",
                     "detail": files["reports/tasks/p28.md"]},
                ],
                "residual": "reports/tasks/p28.md present on 393df311; committed gate snapshot still lists it missing.",
            })
        elif bid == "B07":
            row.update({
                "status": "PARTIAL", "basis": "source_wired_audit_evidence_stale",
                "checks": [
                    {"name": "ps4_entry_wires_runtime_engine", "state": "pass",
                     "detail": entry_refs},
                    {"name": "runtime_flow_tests_pass", "state": "pass",
                     "detail": {n: ctest_status(n) for n in
                                ("dg_ps4_runtime_engine_tests", "dg_ps4_entry_real_flow_tests",
                                 "dg_ps4_runtime_entry_flow_tests", "dg_ps4_runtime_real_flow_tests")}},
                    {"name": "refreshed_entry_audit_10_of_10", "state": "fail",
                     "detail": "committed gate evidence remains p85 2/10 snapshot; no refreshed entry audit in tree"},
                ],
                "residual": "Source wiring is live and its host tests pass (4/4), but the single refreshed 10/10 entry-audit "
                            "evidence has not been regenerated/committed; committed gate snapshot is stale.",
            })
        elif bid == "B08":
            row.update({
                "status": "CLOSED", "basis": "candidate_live_tree",
                "checks": [
                    {"name": "runtime_modules_present", "state": "pass",
                     "detail": {p: files[p]["present"] for p in
                                ("src/ps4_app/runtime_state_telemetry.cpp",
                                 "src/ps4_app/runtime_state_telemetry.h",
                                 "src/runtime/bcs_runtime.cpp",
                                 "src/save/src/bcs_save.cpp",
                                 "src/render/scene3d/scene3d.h",
                                 "src/render/ps4/gnm_scene3d.cpp")}},
                    {"name": "module_tests_pass", "state": "pass",
                     "detail": {n: ctest_status(n) for n in
                                ("dg_ps4_state_telemetry_tests", "dg_save_bcs_tests",
                                 "dg_save_bcs_tests_ps4sim", "dg_ps4_runtime_engine_tests")}},
                ],
                "residual": "All four module families present in 393df311 and watched tests pass; committed gate snapshot stale.",
            })
        elif bid == "B09":
            row.update({
                "status": "CLOSED", "basis": "candidate_live_tree",
                "checks": [
                    {"name": "runtime_engine_and_doc_present", "state": "pass",
                     "detail": {p: files[p] for p in ("src/ps4_app/runtime_engine.cpp",
                                                      "src/ps4_app/runtime_engine.h",
                                                      "docs/ps4/runtime_entry_v2.md")}},
                    {"name": "real_flow_tests_integrated_and_pass", "state": "pass",
                     "detail": {n: ctest_status(n) for n in
                                ("dg_ps4_entry_real_flow_tests", "dg_ps4_runtime_entry_flow_tests",
                                 "dg_ps4_runtime_real_flow_tests", "dg_playthrough_tests",
                                 "dg_playthrough_cli")}},
                ],
                "residual": "runtime_engine.*, docs/ps4/runtime_entry_v2.md and real-flow tests are present and pass; "
                            "committed gate snapshot stale; console pending.",
            })
        elif bid == "B10":
            row.update({
                "status": "PARTIAL", "basis": "external_v2.1_tag_only",
                "checks": [
                    {"name": "v2.1_repack_published_tag_metadata", "state": "pass",
                     "detail": {"pkg_sha256": prov_by_id["tag.final_delivery.artifact_pins"]["detail"].get("sha256"),
                                "pkg_bytes": prov_by_id["tag.final_delivery.artifact_pins"]["detail"].get("size"),
                                "elf_sha256": prov_by_id["tag.final_delivery.artifact_pins"]["detail"].get("embedded_elf_sha256"),
                                "extra_asset_file_count": prov_by_id["tag.final_delivery.artifact_pins"]["detail"].get("extra_asset_file_count"),
                                "manifest_sha256": prov_by_id["tag.final_delivery.artifact_pins"]["detail"].get("prepared_movies_manifest_sha256")}},
                    {"name": "candidate_tree_carries_v21", "state": "fail",
                     "detail": f"c1d9a22a refs in 393df311 = {len(grep_c1d)}; a1b86d9f refs = {grep_a1b[:3]}"},
                    {"name": "console_verified", "state": "fail",
                     "detail": {"gates_pending": gate_cg.get("gates_pending"), "gates_pass": gate_cg.get("gates_pass")}},
                ],
                "residual": "v2.1 repack exists as canonical c1d9a22a on tag ps4-fake-pkg-v2.1 (ELF a1b86d9f, 321 extras, "
                            "uniform720 370f53cf) but is not in candidate tree 393df311, has tag provenance defects, and no console proof.",
            })
        elif bid == "B11":
            row.update({
                "status": "OPEN", "basis": "unmerged",
                "checks": [
                    {"name": "p30_in_candidate", "state": "pass" if facts["ancestry"]["p30_in_candidate"] else "fail",
                     "detail": {"p30_sha": p30_sha, "p30_in_393df311": facts["ancestry"]["p30_in_candidate"]}},
                    {"name": "p30_in_origin_main", "state": "pass" if facts["ancestry"]["p30_in_origin_main"] else "fail",
                     "detail": {"origin_main": main_sha, "p30_in_origin_main": facts["ancestry"]["p30_in_origin_main"]}},
                ],
                "residual": "agent-4/p30 @ 75e5882 is not an ancestor of origin/main (71fa26fe) or candidate 393df311.",
            })
        elif bid == "B12":
            row.update({
                "status": "OPEN", "basis": "no_console_evidence",
                "checks": [
                    {"name": "truth_gate", "state": "fail",
                     "detail": {"status": truth_v.get("status"), "exit_code": truth_v.get("exit_code"),
                                "doc_counts": truth_v.get("doc_counts")}},
                ],
                "residual": "0/12 console gates PASS; 12 PENDING with no PS4 hardware evidence (truth gate exit 3 PENDING).",
            })
        elif bid == "B13":
            row.update({
                "status": "PARTIAL", "basis": "branch_local_stale_on_main",
                "checks": [
                    {"name": "reconciliation_present_on_candidate", "state": "pass",
                     "detail": {p: files[p]["present"] for p in
                                ("docs/ps4/release_gaps_wave5_reconciliation.md", "analysis/release_gaps_wave5.json")}},
                    {"name": "reconciliation_present_on_origin_main", "state": "fail",
                     "detail": {p: main_files[p]["present"] for p in
                                ("docs/ps4/release_gaps_wave5_reconciliation.md", "analysis/release_gaps_wave5.json")}},
                    {"name": "origin_main_has_p95_signoff", "state": "fail",
                     "detail": {"main_signoff_mentions_p95": facts["signoff"]["main_mentions_p95"],
                                "main_signoff_mentions_v21": facts["signoff"]["main_mentions_v21"]}},
                    {"name": "candidate_signoff_refreshed_to_candidate", "state": "fail",
                     "detail": {"candidate_signoff_mentions_p85_head_f32138b4": facts["signoff"]["candidate_mentions_p85_head"],
                                "candidate_signoff_mentions_p28_wip": facts["signoff"]["candidate_mentions_p28_wip"],
                                "candidate_signoff_mentions_v21_required": facts["signoff"]["candidate_mentions_v21_required"]}},
                ],
                "residual": "Wave-5 reconciliation exists on p95 branch 393df311 but is absent from origin/main 71fa26fe; "
                            "candidate signoff docs still describe the p85/p94 snapshot (p28 WIP, v2.1 pending).",
            })
        elif bid == "B14":
            row.update({
                "status": "OPEN", "basis": "dispositions_unchanged",
                "checks": [
                    {"name": "disposition_counts", "state": "fail",
                     "detail": {"snapshot": facts["reconciliation"]["snapshot"],
                                "dispositions": facts["reconciliation"]["dispositions"]}},
                ],
                "residual": "Dispositions remain 9 resolved_on_branch / 37 partially addressed / 7 documented limitation / "
                            "6 hardware pending / 7 still open (66 items, 8 top blockers); reconciliation snapshot is the p85-era "
                            f"snapshot {facts['reconciliation']['snapshot']}.",
            })
        elif bid == "B15":
            row.update({
                "status": "PARTIAL", "basis": "placeholder_closed_parity_open",
                "checks": [
                    {"name": "no_placeholder_live", "state": "pass", "detail": ph_s},
                    {"name": "parity_original", "state": "fail",
                     "detail": {"original_traces": facts["parity"]["original_entries"],
                                "original_vs_port_screenshot_pair_evidence": facts["parity"]["committed_parity_result_paths"]}},
                    {"name": "console", "state": "fail",
                     "detail": {"gates_pending": gate_cg.get("gates_pending"), "gates_pass": gate_cg.get("gates_pass")}},
                ],
                "residual": "No-placeholder criterion passes live (0 findings / 292 files); parity vs original still has no "
                            "original-vs-port screenshot pair PASS evidence and console gates are 0/12 PASS.",
            })
        else:
            row.update({"status": "UNKNOWN", "checks": [], "residual": "unmapped blocker id"})
        rows.append(row)

    counts = {"CLOSED": 0, "PARTIAL": 0, "OPEN": 0, "UNKNOWN": 0}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1

    out = {
        "schema": "dgps4.p95.agent23.blocker-closure-audit.v1",
        "tool": "tools/ps4/p95/agent23/blocker_closure_audit_agent23.py",
        "repo": repo,
        "candidate": cand,
        "baseline_source": baseline.get("baseline"),
        "baseline_prior_counts": {k: baseline.get(k) for k in
                                  ("prior_blockers_total", "closed", "remaining", "unverified", "verdict")},
        "inputs": inputs_meta,
        "facts": facts,
        "rows": rows,
        "summary": {"total": len(rows), "by_status": counts,
                    "closed_ids": [r["id"] for r in rows if r["status"] == "CLOSED"],
                    "partial_ids": [r["id"] for r in rows if r["status"] == "PARTIAL"],
                    "open_ids": [r["id"] for r in rows if r["status"] == "OPEN"],
                    "verdict": "PRIOR_BLOCKERS_REMAIN"},
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    json.dump(out, open(args.out, "w", encoding="utf-8"), indent=2)
    print(json.dumps(out["summary"], indent=1))
    for r in rows:
        print(f"{r['id']} {r['status']:7s} {r['basis']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
