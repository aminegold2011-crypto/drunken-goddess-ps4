#!/usr/bin/env python3
"""Independent final-candidate recheck for p85 (agent-35 helper).

Re-verifies the owner's final p85 candidate tree (``origin/agent-2/p85``
``f32138b4``) from a clean detached worktree.  It never modifies owner files
and never claims hardware evidence: the 12 PS4 console gates stay PENDING.

Static audit:
  * pinned SHA-256 values for release_gate.py (file + git blob),
    final_verdict.json, components.json, evidence_manifest.json and the
    sign-off doc;
  * all 36 evidence-manifest entries (bytes + SHA-256) and the 37-file final
    directory arithmetic;
  * components.json / final_verdict.json status matrix, 15 blockers,
    12/12 console gates PENDING, sign-off table rows all PENDING;
  * owner report claims cross-checked against each committed evidence JSON
    (host ctest 144/144, live verified release assets 109/109, PKG v2 hash
    and embedded p21 ELF, bundle v2 payload verification, parity original=0,
    no-placeholder 44 blockers + 41 warnings = 85, p28 WIP blocked, docs
    claims blocked, p29/p30/p31/p34/p36/pipeline/evaluator evidence).

Dynamic audit (unless --skip-dynamic):
  * release_gate.py --selftest -> 27/27;
  * live re-run of the gate on this tree -> exit 2 BLOCKED, 15 blockers,
    14 component statuses identical to committed final_verdict.json (only
    generated_utc, tree.head and tree.branch may differ);
  * agent-41 strict-hardened independent suite -> 51/51, 0/11 gaps;
  * agent-35 independent verifier -> 31/31 controls, 9/9 probes fail-closed,
    5/5 previously-open gaps closed;
  * agent-35 unit tests -> 15 tests OK (1 skipped stale pinned fixture);
  * cited repo suites (p34 47, agent-51 17, agent-56 11) unless
    --skip-repo-tests.

Exit code 0 iff every check passes.  The verdict is ``TRUTHFUL_BLOCKED`` for
the final candidate (the port is NOT release-ready).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

SCHEMA = "dgps4.p85.final-gate-recheck-agent35.v1"

EXPECTED = {
    "candidate_commit": "f32138b4f01e1ce838db38ff289ba395c95d1103",
    "gate_sha256": "ed806a66007abdd20c0c13560d137b9e1782371e8110bc5c3e500d6370d4adcc",
    "gate_git_blob": "d965c945c85f1ff7c23aa379c4c22e51c6ded999",
    "baseline_gate_sha256": "a5e74a95fa1fb16d4a5565f3d50a9240d1b60321436f3fcff50ebbc097d76a23",
    "final_verdict_sha256": "8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304",
    "final_verdict_bytes": 25856,
    "verdict_tree_head": "df88f5dd0d5d06f03e421d0278679261cf76d727",
    "components_sha256": "274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937",
    "manifest_sha256": "e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2",
    "signoff_sha256": "636bcce186ca60465957b5d26ac7b2044d6bbf090ec7e0251bb3a199c23ced3b",
    "final_dir_files": 37,
    "final_dir_bytes": 1085944,
    "manifest_files": 36,
    "manifest_bytes": 1080011,
    "components_count": 13,
    "evidence_files_count": 35,
    "p34_optimization_sha256": "c36220d8b9ad1cc83a50f2985a7ea60ef480033aeb5aec5ae0f69e7e0a8d359e",
    "pkg_sha256": "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866",
    "pkg_bytes": 2574843904,
    "pkg_eboot_sha256": "b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f",
    "pkg_eboot_bytes": 3142016,
    "pkg_embedded_elf_sha256": "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c",
    "pkg_embedded_elf_bytes": 4212768,
}

EXPECTED_COMPONENTS = {
    "evidence_integrity": "PASS",
    "host_build_tests": "PASS",
    "release_artifacts": "BLOCKED",
    "parity_original": "BLOCKED",
    "no_placeholder": "FAIL",
    "device_evaluator_machinery": "PASS",
    "signoff_truth": "PASS",
    "release_pipeline": "PASS",
    "p28_runtime": "BLOCKED",
    "p29_device_markers": "PASS",
    "p30_release": "BLOCKED",
    "p31_hardware_attempt": "PASS",
    "p34_performance": "PASS",
    "docs_claims": "BLOCKED",
}

CONSOLE_PENDING_KEYS = [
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

# Fields allowed to differ between the committed verdict and a fresh re-run.
RERUN_IGNORED_FIELDS = (
    "/generated_utc",
    "/tree/head",
    "/tree/branch",
)


# ---------------------------------------------------------------------------
# Pure helpers (unit-tested in test_final_gate_recheck_agent35.py)
# ---------------------------------------------------------------------------

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha1(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def flatten_diff(left, right, prefix=""):
    """Return sorted JSON paths where two JSON values differ."""
    out = []
    if type(left) is not type(right):
        return [prefix or "/"]
    if isinstance(left, dict):
        for key in sorted(set(left) | set(right)):
            p = f"{prefix}/{key}"
            if key not in left or key not in right:
                out.append(p)
            else:
                out.extend(flatten_diff(left[key], right[key], p))
    elif isinstance(left, list):
        if len(left) != len(right):
            out.append(f"{prefix}/length")
        for i, (a, b) in enumerate(zip(left, right)):
            out.extend(flatten_diff(a, b, f"{prefix}[{i}]"))
    elif left != right:
        out.append(prefix)
    return out


def normalize_verdict(verdict):
    """Strip the only fields a re-run on another commit may legitimately change."""
    clone = json.loads(json.dumps(verdict))
    clone.pop("generated_utc", None)
    tree = clone.get("tree")
    if isinstance(tree, dict):
        tree.pop("head", None)
        tree.pop("branch", None)
    return clone


def parse_signoff_table(text):
    """Parse the 12-gate markdown table from docs/ps4/release_signoff.md."""
    rows = []
    for raw in text.splitlines():
        m = re.match(r"^\|\s*(\d+)\s*\|", raw)
        if not m:
            continue
        cells = [c.strip() for c in raw.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        rows.append({"number": int(cells[0]), "gate": cells[1], "status": cells[2]})
    return rows


def safe_relative(path_str):
    """True for a non-empty relative path that cannot escape its root."""
    if not isinstance(path_str, str) or not path_str.strip() or "\x00" in path_str:
        return False
    if path_str.startswith(("/", "\\")):
        return False
    p = Path(path_str)
    if p.is_absolute() or p.drive:
        return False
    segments = re.split(r"[\\/]", path_str)
    if any(seg in ("", ".", "..") for seg in segments):
        return False
    return True


def verify_manifest_dir(final_dir, manifest):
    """Validate evidence_manifest.json against files in final_dir.

    Returns (checked, total_bytes, problems).
    """
    problems = []
    listed = manifest.get("files")
    if not isinstance(listed, list):
        return 0, 0, ["manifest.files is not a list"]
    if manifest.get("file_count") != len(listed):
        problems.append(
            f"file_count={manifest.get('file_count')} != len(files)={len(listed)}"
        )
    total = 0
    seen = set()
    for entry in listed:
        rel = entry.get("path")
        if not safe_relative(rel):
            problems.append(f"unsafe path: {rel!r}")
            continue
        if rel in seen:
            problems.append(f"duplicate path: {rel}")
            continue
        seen.add(rel)
        target = final_dir / rel
        if not target.is_file():
            problems.append(f"missing: {rel}")
            continue
        size = target.stat().st_size
        if size != entry.get("bytes"):
            problems.append(f"bytes mismatch: {rel}")
        if sha256_file(target) != entry.get("sha256"):
            problems.append(f"sha256 mismatch: {rel}")
        total += size
    return len(seen), total, problems


# ---------------------------------------------------------------------------
# Audit collector
# ---------------------------------------------------------------------------

class Audit:
    def __init__(self):
        self.checks = []

    def add(self, cid, ok, detail):
        self.checks.append({"id": cid, "ok": bool(ok), "detail": str(detail)})

    def eq(self, cid, observed, expected, extra=""):
        ok = observed == expected
        detail = f"observed={observed!r} expected={expected!r}"
        if extra:
            detail += f" ({extra})"
        self.add(cid, ok, detail)
        return ok

    @property
    def passed(self):
        return sum(1 for c in self.checks if c["ok"])

    @property
    def failed(self):
        return [c for c in self.checks if not c["ok"]]


def _load_evidence(audit, final_dir, name):
    path = final_dir / name
    if not path.is_file():
        audit.add(f"evidence_present:{name}", False, "file missing")
        return None
    try:
        return load_json(path)
    except Exception as exc:  # noqa: BLE001
        audit.add(f"evidence_json:{name}", False, f"invalid json: {exc}")
        return None


def run_static_audit(root, expected=EXPECTED):
    root = Path(root).resolve()
    audit = Audit()
    final_dir = root / "analysis" / "release_gate" / "final"

    # --- Pinned files -----------------------------------------------------
    gate_path = root / "tools" / "ps4" / "release_gate" / "release_gate.py"
    if gate_path.is_file():
        audit.eq("gate_file_sha256", sha256_file(gate_path), expected["gate_sha256"])
        audit.eq("gate_git_blob", git_blob_sha1(gate_path), expected["gate_git_blob"])
        audit.eq("gate_file_bytes", gate_path.stat().st_size, 63255)
    else:
        audit.add("gate_file_present", False, "missing release_gate.py")

    verdict_path = root / "analysis" / "release_gate" / "final_verdict.json"
    committed = None
    if verdict_path.is_file():
        audit.eq(
            "final_verdict_sha256",
            sha256_file(verdict_path),
            expected["final_verdict_sha256"],
        )
        audit.eq(
            "final_verdict_bytes", verdict_path.stat().st_size, expected["final_verdict_bytes"]
        )
        try:
            committed = load_json(verdict_path)
        except Exception as exc:  # noqa: BLE001
            audit.add("final_verdict_json", False, f"invalid json: {exc}")
    else:
        audit.add("final_verdict_present", False, "missing analysis/release_gate/final_verdict.json")

    signoff_path = root / "docs" / "ps4" / "release_signoff.md"
    if signoff_path.is_file():
        audit.eq("signoff_doc_sha256", sha256_file(signoff_path), expected["signoff_sha256"])
        rows = parse_signoff_table(signoff_path.read_text(encoding="utf-8", errors="replace"))
        audit.eq("signoff_rows_count", len(rows), 12, "12-gate table")
        audit.eq(
            "signoff_rows_numbering",
            [r["number"] for r in rows],
            list(range(1, 13)),
        )
        audit.eq(
            "signoff_rows_all_pending",
            [r["status"] for r in rows],
            ["PENDING"] * 12,
        )
    else:
        audit.add("signoff_doc_present", False, "missing docs/ps4/release_signoff.md")

    # --- Evidence bundle arithmetic + manifest hashes ---------------------
    if not final_dir.is_dir():
        audit.add("final_dir_present", False, str(final_dir))
        return audit, None, final_dir
    actual_files = sorted(p for p in final_dir.iterdir() if p.is_file())
    actual_bytes = sum(p.stat().st_size for p in actual_files)
    audit.eq("final_dir_file_count", len(actual_files), expected["final_dir_files"])
    audit.eq("final_dir_total_bytes", actual_bytes, expected["final_dir_bytes"])

    manifest_path = final_dir / "evidence_manifest.json"
    manifest = None
    if manifest_path.is_file():
        audit.eq("evidence_manifest_sha256", sha256_file(manifest_path), expected["manifest_sha256"])
        manifest = load_json(manifest_path)
        audit.eq("evidence_manifest_schema", manifest.get("schema"), "dgps4.p85.evidence-manifest.v1")
        checked, total, problems = verify_manifest_dir(final_dir, manifest)
        audit.eq("evidence_manifest_file_count", manifest.get("file_count"), expected["manifest_files"])
        audit.eq("evidence_manifest_checked_files", checked, expected["manifest_files"])
        audit.eq("evidence_manifest_total_bytes", total, expected["manifest_bytes"])
        audit.eq("evidence_manifest_hash_problems", problems, [])
        listed_paths = {e.get("path") for e in manifest.get("files", [])}
        audit.eq(
            "evidence_manifest_covers_final_dir",
            sorted(listed_paths | {"evidence_manifest.json"}),
            [p.name for p in actual_files],
        )
        manifest_map = {
            e["path"]: {"bytes": e["bytes"], "sha256": e["sha256"]}
            for e in manifest.get("files", [])
            if isinstance(e, dict) and "path" in e
        }
    else:
        audit.add("evidence_manifest_present", False, "missing evidence_manifest.json")
        manifest_map = {}

    # --- components.json --------------------------------------------------
    components_doc = _load_evidence(audit, final_dir, "components.json")
    if components_doc:
        comps_path = final_dir / "components.json"
        audit.eq(
            "components_json_sha256",
            sha256_file(comps_path),
            expected["components_sha256"],
        )
        audit.eq("components_schema", components_doc.get("schema"), "dgps4.p85.release-gate-components.v1")
        comps = components_doc.get("components", [])
        audit.eq("components_count", len(comps), expected["components_count"])
        observed_statuses = {c.get("id"): c.get("status") for c in comps}
        expected_without_integrity = {
            k: v for k, v in EXPECTED_COMPONENTS.items() if k != "evidence_integrity"
        }
        audit.eq("components_status_matrix", observed_statuses, expected_without_integrity)

        ev_files = components_doc.get("evidence_files", [])
        audit.eq("components_evidence_files_count", len(ev_files), expected["evidence_files_count"])
        ev_problems = []
        for entry in ev_files:
            rel = entry.get("path")
            if not safe_relative(rel):
                ev_problems.append(f"unsafe:{rel!r}")
                continue
            if rel not in manifest_map:
                ev_problems.append(f"not-in-manifest:{rel}")
                continue
            if entry.get("sha256") != manifest_map[rel]["sha256"]:
                ev_problems.append(f"sha-mismatch:{rel}")
            if entry.get("bytes") is not None and entry.get("bytes") != manifest_map[rel]["bytes"]:
                ev_problems.append(f"bytes-mismatch:{rel}")
        audit.eq("components_evidence_files_match_manifest", ev_problems, [])

        comp_path_problems = []
        for comp in comps:
            for ev in comp.get("evidence", []) or []:
                rel = ev.get("path") if isinstance(ev, dict) else ev
                if not safe_relative(rel):
                    comp_path_problems.append(f"unsafe:{rel!r}")
                    continue
                if not (final_dir / rel).is_file():
                    comp_path_problems.append(f"missing:{rel}")
                    continue
                if isinstance(ev, dict) and ev.get("sha256") and sha256_file(final_dir / rel) != ev["sha256"]:
                    comp_path_problems.append(f"sha-mismatch:{rel}")
        audit.eq("components_evidence_paths_valid", comp_path_problems, [])

    # --- final_verdict.json ----------------------------------------------
    if committed:
        audit.eq("verdict_schema", committed.get("schema"), "dgps4.p85.release-gate-verdict.v1")
        tree = committed.get("tree", {})
        audit.eq("verdict_tree_head", tree.get("head"), expected["verdict_tree_head"])
        audit.eq("verdict_tree_branch", tree.get("branch"), "agent-2/p85")
        audit.eq("verdict_tree_dirty", tree.get("dirty"), False)
        inputs = committed.get("inputs", {})
        audit.eq("verdict_inputs_signoff_sha256", inputs.get("signoff_sha256"), expected["signoff_sha256"])
        audit.eq(
            "verdict_evidence_dir_norm",
            str(inputs.get("evidence_dir", "")).replace("\\", "/"),
            "analysis/release_gate/final",
        )
        comps = committed.get("components", [])
        audit.eq("verdict_components_count", len(comps), 14)
        audit.eq(
            "verdict_component_statuses",
            {c.get("id"): c.get("status") for c in comps},
            EXPECTED_COMPONENTS,
        )
        status_counts = {}
        for status in EXPECTED_COMPONENTS.values():
            status_counts[status] = status_counts.get(status, 0) + 1
        audit.eq(
            "verdict_status_counts_8_5_1",
            status_counts,
            {"PASS": 8, "BLOCKED": 5, "FAIL": 1},
        )
        fv_ev_problems = []
        for comp in comps:
            for rel in comp.get("evidence_paths", []) or []:
                if rel == "components.json":
                    continue
                if not safe_relative(rel):
                    fv_ev_problems.append(f"unsafe:{rel!r}")
                elif not (final_dir / rel).is_file():
                    fv_ev_problems.append(f"missing:{rel}")
        audit.eq("verdict_component_evidence_paths_exist", fv_ev_problems, [])

        integration = next((c for c in comps if c.get("id") == "evidence_integrity"), None)
        if integration:
            details = integration.get("details", {})
            audit.eq("verdict_evidence_integrity_status", integration.get("status"), "PASS")
            audit.eq("verdict_evidence_anchored", details.get("anchored"), True)
            audit.eq("verdict_components_sha256", details.get("components_sha256"), expected["components_sha256"])
            audit.eq("verdict_manifest_sha256", details.get("manifest_sha256"), expected["manifest_sha256"])
            verified = details.get("verified_files", {})
            audit.eq("verdict_verified_files_count", len(verified), 36)
            mism = []
            for rel, digest in sorted(verified.items()):
                if not safe_relative(rel):
                    mism.append(f"unsafe:{rel}")
                elif not (final_dir / rel).is_file():
                    mism.append(f"missing:{rel}")
                elif sha256_file(final_dir / rel) != digest:
                    mism.append(f"sha:{rel}")
            audit.eq("verdict_verified_files_match_disk", mism, [])
            audit.eq(
                "verdict_verified_files_cover_manifest",
                sorted(verified.keys()),
                sorted(manifest_map.keys()),
            )

        verdict = committed.get("verdict", {})
        audit.eq("verdict_status", verdict.get("status"), "BLOCKED")
        audit.eq("verdict_exit_code", verdict.get("exit_code"), 2)
        audit.eq("verdict_release_ready", verdict.get("release_ready"), False)
        audit.eq("verdict_host_checks_passed", verdict.get("host_checks_passed"), False)
        blockers = verdict.get("blockers", [])
        audit.eq("verdict_blockers_count", len(blockers), 15)
        audit.eq("verdict_advisories", verdict.get("advisories"), [])
        audit.eq("verdict_console_pending_keys", verdict.get("console_pending"), CONSOLE_PENDING_KEYS)
        # No console PASS text anywhere in the blocker list.
        audit.add(
            "verdict_no_console_pass_claim",
            all("console" not in b.lower() or "0/12" in b for b in blockers if isinstance(b, str)),
            "blockers containing 'console' are only the 0/12 PENDING truth line",
        )

        cg = committed.get("console_gates", {})
        audit.eq("console_gates_status", cg.get("status"), "PENDING")
        audit.eq("console_gates_pass", cg.get("gates_pass"), 0)
        audit.eq("console_gates_pending", cg.get("gates_pending"), 12)
        audit.eq("console_gates_fail", cg.get("gates_fail"), 0)
        rows = cg.get("rows", [])
        audit.eq("console_gates_row_count", len(rows), 12)
        audit.eq("console_gates_row_statuses", [r.get("status") for r in rows], ["PENDING"] * 12)
        audit.eq("console_gates_row_keys", [r.get("key") for r in rows], CONSOLE_PENDING_KEYS)

    # --- Cross-check every evidence JSON against report claims ------------
    def check_evidence(cid, name, fn):
        doc = _load_evidence(audit, final_dir, name)
        if doc is None:
            return
        try:
            ok, detail = fn(doc)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"exception: {type(exc).__name__}: {exc}"
        audit.add(cid, ok, detail)

    def host_build(d):
        hb = d["clean_build"]
        cf = d["ctest_final"]
        ok = (
            hb["exit_code"] == 0
            and hb["build_steps"] == 467
            and hb["tests_registered"] == 144
            and cf["exit_code"] == 0
            and cf["tests_passed"] == 144
            and cf["tests_failed"] == 0
            and cf["tests_total"] == 144
            and d["p34_python_tests"]["ran"] == 47
            and d["p34_python_tests"]["ok"] is True
            and d["agent51_live_release_tests"]["ran"] == 17
            and d["agent51_live_release_tests"]["ok"] is True
        )
        return ok, (
            f"build_steps={hb['build_steps']} clean_exit={hb['exit_code']} "
            f"ctest={cf['tests_passed']}/{cf['tests_total']} failed={cf['tests_failed']} "
            f"p34_tests={d['p34_python_tests']['ran']} a51_tests={d['agent51_live_release_tests']['ran']}"
        )

    check_evidence("claim_host_build_ctest", "host_build_ctest.json", host_build)

    ctest_log = final_dir / "host_ctest_final.txt"
    if ctest_log.is_file():
        txt = ctest_log.read_text(encoding="utf-8", errors="replace")
        audit.add(
            "claim_ctest_log_144",
            "100% tests passed, 0 tests failed out of 144" in txt,
            "host_ctest_final.txt contains 100% tests passed, 0 failed out of 144",
        )
    else:
        audit.add("claim_ctest_log_144", False, "host_ctest_final.txt missing")

    def live_release(d):
        v = d["verdict"]
        jp = d["pkg_release"]["joined_pkg"]
        pk = d["pkg_release"]["pkgtool"]
        ex = pk["extract"]
        rg = d["runtime_gap"]
        rel = d["releases"]
        pkg_rel = rel["ps4-fake-pkg-v2.0"]
        bun_rel = rel["bundle-uniform720-v2"]
        total_assets = pkg_rel["asset_count"] + bun_rel["asset_count"]
        total_bytes = pkg_rel["total_bytes"] + bun_rel["total_bytes"]
        items = d["checks"]["items"]
        ok = (
            v["status"] == "ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING"
            and v["exit_code"] == 3
            and v["live_assets_verified"] is True
            and v["pkg_release_verified"] is True
            and v["bundle_release_verified"] is True
            and v["published_pkg_contains_final_runtime"] is False
            and v["repack_required"] is True
            and jp["sha256"] == EXPECTED["pkg_sha256"]
            and jp["bytes"] == EXPECTED["pkg_bytes"]
            and jp["magic"] == "7f434e54"
            and jp["match"] is True
            and pk["validate"]["ok"] == 28
            and pk["validate"]["fail"] == 0
            and pk["validate"]["exit_code"] == 0
            and ex["exit_code"] == 0
            and ex["eboot_sha256"] == EXPECTED["pkg_eboot_sha256"]
            and ex["eboot_bytes"] == EXPECTED["pkg_eboot_bytes"]
            and ex["staging_matched"] == ex["staging_expected_non_header"] == 106
            and ex["mismatches"] == []
            and rg["published_elf_sha256"] == EXPECTED["pkg_embedded_elf_sha256"]
            and rg["published_elf_bytes"] == EXPECTED["pkg_embedded_elf_bytes"]
            and rg["packaged_elf_is_p21_gnm_on_elf"] is True
            and rg["packaged_tree_has_p29_marker_emitters"] is False
            and rg["published_pkg_contains_final_p29_p28_runtime"] is False
            and rg["repack_required"] is True
            and total_assets == 109
            and total_bytes == 5139400208
            and d["checks"]["summary"] == {"failed": 0, "passed": 88, "total": 88}
            and len(items) == 88
            and all(i.get("ok") is True for i in items)
        )
        return ok, (
            f"status={v['status']} exit={v['exit_code']} assets={total_assets} bytes={total_bytes} "
            f"pkg_sha={jp['sha256'][:12]} pkg_bytes={jp['bytes']} pkgtool={pk['validate']['ok']}/0 "
            f"staging={ex['staging_matched']}/{ex['staging_expected_non_header']} "
            f"embedded_elf={rg['published_elf_sha256'][:12]} ({rg['published_elf_bytes']} B, p21) "
            f"p29_markers={rg['packaged_tree_has_p29_marker_emitters']} repack={rg['repack_required']} "
            f"checks={d['checks']['summary']['passed']}/{d['checks']['summary']['total']}"
        )

    check_evidence("claim_live_release_agent51", "live_release_verification_agent51.json", live_release)

    def bundle_release(d):
        s = d["summary"]
        v = d["verdict"]
        ok = (
            v == {"status": "PASS", "exit_code": 0, "blockers": []}
            and s["checks_total"] == s["checks_passed"] == 24
            and s["checks_failed"] == 0
            and s["assets_verified"] == 102
            and s["assets_bytes"] == 2564463802
            and s["payload_bytes"] == 2563189791
            and s["payload_entries"] == 2681
            and s["payloads_verified_by_validator"] is True
            and s["verdict"] == "PASS"
        )
        return ok, (
            f"verdict={v['status']} exit={v['exit_code']} checks={s['checks_passed']}/{s['checks_total']} "
            f"assets={s['assets_verified']} bytes={s['assets_bytes']} payload={s['payload_bytes']} "
            f"entries={s['payload_entries']}"
        )

    check_evidence("claim_bundle_release_agent56", "bundle_release_verification_agent56.json", bundle_release)

    def p30_reference(d):
        ok = (
            d["ok"] is True
            and d["verdict"] == "PASS"
            and d["counts"] == {"failed": 0, "passed": 37, "total": 37}
            and d["errors"] == []
            and d["summary"]["reference"]["counts"] == {"entries": 2681, "loose_entries": 85, "packs": 10}
            and d["summary"]["reference"]["files"]["SHA256SUMS"]["sha256"]
            == "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8"
        )
        return ok, (
            f"ok={d['ok']} counts={d['counts']} errors={d['errors']} "
            f"ref_counts={d['summary']['reference']['counts']}"
        )

    check_evidence("claim_p30_reference_verify", "p30_reference_verify.json", p30_reference)

    def parity_placeholder(d):
        p14 = d["p14_golden_trace_parity"]
        tv = d["truth_verdict"]
        p52 = d["p52_screenshot_diff"]
        ok = (
            p14["golden_manifest"]["sources"] == {"original": 0, "synthetic": 6}
            and p14["golden_manifest"]["entries"] == 6
            and "NOT_DEMONSTRATED" in tv["parity_vs_original"]
            and "0 original goldens" in tv["parity_vs_original"]
            and "NOT demonstrated" in p52["truth"]
            and "no real original-vs-port frame pairs" in p52["truth"]
            and tv["slice_status"] == "BASELINE_COMPLETE_BLOCKED_NOT_RELEASE_READY"
        )
        return ok, (
            f"p14_sources={p14['golden_manifest']['sources']} entries={p14['golden_manifest']['entries']} "
            f"p52_truth_no_real_pairs=True slice={tv['slice_status']}"
        )

    check_evidence("claim_parity_original_zero", "parity_placeholder_evidence.json", parity_placeholder)

    def placeholders(d):
        s = d["summary"]
        findings = d["findings"]
        blockers = sum(1 for f in findings if f.get("severity") == "blocker")
        warnings = sum(1 for f in findings if f.get("severity") == "warning")
        ok = (
            s == {
                "strict": True,
                "status": "FAIL",
                "rules": 10,
                "rules_triggered": 10,
                "blockers": 44,
                "warnings": 41,
                "findings": 85,
                "files_scanned": 213,
            }
            and len(findings) == 85
            and blockers == 44
            and warnings == 41
        )
        return ok, f"summary={s} recount=blockers:{blockers} warnings:{warnings} total:{len(findings)}"

    check_evidence("claim_no_placeholder_85_findings", "wave5_no_placeholders.json", placeholders)

    def truth_gate(d):
        v = d["verdict"]
        ds = d["device_selftest"]
        gates = d["gates"]
        ok = (
            v["status"] == "pending"
            and v["exit_code"] == 3
            and v["release_ready"] is False
            and v["release_signed_off"] is False
            and v["truth_error_count"] == 0
            and v["doc_counts"] == {"pass": 0, "pending": 12, "fail": 0, "unknown": 0}
            and v["verified_passes"] == 0
            and v["pending_rows"] == 12
            and v["doc_fail_rows"] == 0
            and v["static_marker_all_full"] is True
            and v["static_marker_all_covered"] is True
            and v["static_marker_missing"] == []
            and ds["returncode"] == 0
            and ds["passed"] == ds["total"] == 116
            and ds["ok"] is True
            and len(gates) == 12
            and all(g["doc_status"] == "PENDING" and g["is_truth_error"] is False for g in gates)
        )
        return ok, (
            f"verdict={v['status']}/{v['exit_code']} doc_counts={v['doc_counts']} "
            f"verified_passes={v['verified_passes']} selftest={ds['passed']}/{ds['total']} gates={len(gates)}"
        )

    check_evidence("claim_signoff_truth_gate", "truth_gate.json", truth_gate)

    def signoff_a58(d):
        v = d["verdict"]
        ok = (
            v["truthful_pending"] is True
            and v["release_signoff_allowed"] is False
            and v["hardware_gates_pass"] == 0
            and v["hardware_gates_pending"] == 12
            and v["hardware_gates_fail"] == 0
            and v["real_console_evidence_found"] is False
            and d["checks_summary"] == {"total": 4, "passed": 4, "failed": []}
            and len(d["gate_table"]) == 12
        )
        return ok, f"verdict_pass={v['hardware_gates_pass']} pending={v['hardware_gates_pending']} checks={d['checks_summary']}"

    check_evidence("claim_signoff_table_agent58", "signoff_12gate_truth_agent58.json", signoff_a58)

    def dev_eval(d):
        v = d["verdict"]
        ok = (
            v["offline_contract_checks_ok"] is True
            and v["offline_contract_checks"] == "39/39"
            and v["selftest"] == "116/116"
            and v["hardening_gaps_open"] == []
            and v["hardware_12_gate_status"] == "PENDING_NO_CONSOLE_EVIDENCE"
            and v["gates_pass"] == 0
            and v["gates_pending"] == 12
            and v["gates_fail"] == 0
            and d["summary"]["checks_total"] == 39
            and d["summary"]["checks_passed"] == 39
        )
        return ok, (
            f"contract={v['offline_contract_checks']} selftest={v['selftest']} gaps_open={v['hardening_gaps_open']} "
            f"hardware={v['gates_pass']}P/{v['gates_pending']}Pending/{v['gates_fail']}F"
        )

    check_evidence("claim_device_evaluator_evidence", "device_evaluator_evidence.json", dev_eval)

    def dev_eval_a58(d):
        s = d["summary"]
        ok = s["checks_total"] == 46 and s["checks_passed"] == 46 and s["checks_failed"] == 0 and s["all_checks_passed"] is True
        return ok, f"checks={s['checks_passed']}/{s['checks_total']} failed={s['checks_failed']}"

    check_evidence("claim_device_evaluator_agent58_46", "device_evaluator_evidence_agent58.json", dev_eval_a58)

    def dev_eval_final(d):
        s = d["summary"]
        v = d["verdict"]
        expected_failed = [
            "hardware_evidence_inventory_zero_real_runs",
            "packaged_entry_missing_console_gate_markers",
        ]
        # Two failures are truthful-state assertions, explicitly disclosed in
        # the owner report and gates remain 0 PASS / 12 PENDING / 0 FAIL.
        ok = (
            s["checks_total"] == 39
            and s["checks_passed"] == 37
            and s["checks_failed"] == 2
            and s["failed_ids"] == expected_failed
            and v["selftest"] == "116/116"
            and v["hardening_gaps_open"] == []
            and v["hardware_12_gate_status"] == "PENDING_NO_CONSOLE_EVIDENCE"
            and v["gates_pass"] == 0
            and v["gates_pending"] == 12
            and v["gates_fail"] == 0
        )
        return ok, (
            f"checks={s['checks_passed']}/{s['checks_total']} failed_ids={s['failed_ids']} "
            f"selftest={v['selftest']} gaps_open={v['hardening_gaps_open']} "
            f"hardware={v['gates_pass']}P/{v['gates_pending']}Pending/{v['gates_fail']}F "
            "(2 failures are disclosed truth-state assertions, not hidden)"
        )

    check_evidence("claim_device_evaluator_final_37_of_39_disclosed", "device_evaluator_gate_final.json", dev_eval_final)

    def negatives_a16(d):
        ok = (
            d["ok"] is True
            and d["checks_total"] == 44
            and d["checks_passed"] == 44
            and d["gaps_found"] == 0
            and d["synthetic_fixtures"] is True
            and d["hardware_evidence_claimed"] is False
        )
        return ok, f"checks={d['checks_passed']}/{d['checks_total']} gaps_found={d['gaps_found']} synthetic={d['synthetic_fixtures']}"

    check_evidence("claim_device_evaluator_negatives", "device_evaluator_negatives_agent16.json", negatives_a16)

    selftest_txt = final_dir / "device_selftest.txt"
    if selftest_txt.is_file():
        audit.add(
            "claim_device_selftest_116",
            "SELFTEST 116/116 checks passed" in selftest_txt.read_text(encoding="utf-8", errors="replace"),
            "device_selftest.txt contains SELFTEST 116/116 checks passed",
        )
    else:
        audit.add("claim_device_selftest_116", False, "device_selftest.txt missing")

    def p29(d):
        ok = (
            d["overall"] == "PASS_WITH_PENDING"
            and d["exit_code"] == 0
            and d["summary"] == {"PASS": 5, "FAIL": 0, "PENDING": 1, "SKIP": 0, "BLOCKED": 0}
        )
        return ok, f"overall={d['overall']} exit={d['exit_code']} summary={d['summary']}"

    check_evidence("claim_p29_verify", "p29_verify.json", p29)

    def p31(d):
        gates = d["gates"]
        ok = (
            d["verdict"] == "VERIFIED_TRUTHFUL"
            and d["errors"] == []
            and isinstance(d["warnings"], list)
            and len(d["warnings"]) == 1
            and len(gates) == 12
            and all(g["status"] == "PENDING" for g in gates.values())
        )
        return ok, f"verdict={d['verdict']} errors={d['errors']} warnings={len(d['warnings'])} gates={len(gates)} all_PENDING"

    check_evidence("claim_p31_verify", "p31_verify.json", p31)

    def p34(d):
        committed_p34 = root / "analysis" / "perf" / "p34_optimization.json"
        recheck = final_dir / "p34_opt_recheck.json"
        ok = (
            committed_p34.is_file()
            and sha256_file(committed_p34) == EXPECTED["p34_optimization_sha256"]
            and sha256_file(recheck) == EXPECTED["p34_optimization_sha256"]
            and d.get("schema") == "dg.perf.p34_optimization/1"
        )
        return ok, (
            f"p34_opt_recheck_sha256={sha256_file(recheck)[:16]} "
            f"equals_committed={committed_p34.is_file() and sha256_file(committed_p34) == sha256_file(recheck)}"
        )

    check_evidence("claim_p34_recheck_identical", "p34_opt_recheck.json", p34)

    def p28(d):
        ok = (
            d["status"] == "BLOCKED"
            and d["candidate_tree_has_p28_modules"] is False
            and d["report_present"] is False
            and d["tip"] == "20ad5406c69a530dd7d48cb55086854796d623eb"
            and d["owner_branch_modules"]["runtime_engine"] == "absent on owner branch"
            and d["owner_branch_modules"]["docs/ps4/runtime_entry_v2.md"] == "absent on owner branch"
            and len(d["blockers"]) == 4
        )
        return ok, f"status={d['status']} tip={d['tip'][:8]} report_present={d['report_present']} modules_in_tree={d['candidate_tree_has_p28_modules']}"

    check_evidence("claim_p28_runtime_blocked", "p28_runtime_audit.json", p28)

    def docs_claims(d):
        det = d["details"]
        ok = (
            d["status"] == "BLOCKED"
            and d["schema"] == "dgps4.p85.docs-claims-component.v1"
            and det["items_total"] == 66
            and det["partial_items_count"] == 37
            and det["release_ready"] is False
            and det["console_gates"] == {"pass": 0, "pending": 12, "fail": 0, "total": 12}
            and det["hardware_claims"] is False
            and det["hardware_console_reachable"] is False
        )
        return ok, (
            f"status={d['status']} items={det['items_total']} partial={det['partial_items_count']} "
            f"console={det['console_gates']} release_ready={det['release_ready']}"
        )

    check_evidence("claim_docs_claims_blocked", "docs_claims_agent11.json", docs_claims)

    def gaps_wave5(d):
        cov = d["coverage"]
        s = d["summary"]
        counts = {k: len(v) for k, v in d["items_by_disposition"].items()}
        ok = (
            d["schema"] == "dgps4.p85.release-gaps-reconciliation.v1"
            and cov["subsystems_expected"] == cov["subsystems_reconciled"] == 15
            and cov["items_expected"] == cov["items_reconciled"] == 66
            and cov["blockers_expected"] == cov["blockers_reconciled"] == 8
            and s["items_total"] == 66
            and sum(counts.values()) == 66
            and counts == {
                "hardware_pending": 6,
                "partially_addressed_on_branch": 37,
                "resolved_on_branch": 9,
                "still_open": 7,
                "verified_documented_limitation": 7,
            }
        )
        return ok, f"subsystems=15 items=66 blockers=8 disposition_counts={counts}"

    check_evidence("claim_release_gaps_reconciliation", "release_gaps_wave5_agent11.json", gaps_wave5)

    def pipeline(d):
        v = d["verdict"]
        ok = (
            v["status"] == "PREFLIGHT_PASS_REAL_V2_RELEASE_PENDING"
            and v["pipeline_preflight_passed"] is True
            and v["real_v2_bundle_built_here"] is False
            and v["real_v2_pkg_built_here"] is False
            and len(d["checks"]) == 8
            and all(c.get("ok", c.get("passed", True)) for c in d["checks"])
        )
        return ok, f"status={v['status']} preflight={v['pipeline_preflight_passed']} checks=8/8"

    check_evidence("claim_release_pipeline_preflight", "release_pipeline_preflight.json", pipeline)

    def p36(d):
        ver = d["verification"]
        ok = (
            ver["selftest"]["exit_code"] == 0
            and ver["selftest"]["result"] == "SELFTEST 116/116 checks passed"
            and ver["probe_run_selftest"]["exit_code"] == 0
            and "18/18 passed" in ver["probe_run_selftest"]["result"]
        )
        return ok, f"selftest={ver['selftest']['result']} probe={ver['probe_run_selftest']['result']}"

    check_evidence("claim_p36_hardening_evidence", "p36_hardening_evidence.json", p36)

    def baseline_a41(d):
        ok = (
            d["gate"]["sha256"] == EXPECTED["baseline_gate_sha256"]
            and d["summary"]["hardening_gaps_open"] == 11
            and d["summary"]["contract_passed"] == 51
        )
        return ok, (
            f"baseline_gate_sha={d['gate']['sha256'][:12]} (pre-hardening, superseded by fresh "
            f"strict-hardened rerun on {EXPECTED['gate_sha256'][:12]}); gaps_open={d['summary']['hardening_gaps_open']}"
        )

    check_evidence("claim_a41_baseline_evidence_pinned", "release_gate_audit_agent41.json", baseline_a41)

    def baseline_a35(d):
        ok = (
            d["gate"]["sha256"] == EXPECTED["baseline_gate_sha256"]
            and d["summary"]["hardening_gaps_open"] == 5
            and d["summary"]["controls_passed"] == 31
        )
        return ok, (
            f"baseline_gate_sha={d['gate']['sha256'][:12]} (pre-hardening, superseded by fresh "
            f"rerun on {EXPECTED['gate_sha256'][:12]}); gaps_open={d['summary']['hardening_gaps_open']}"
        )

    check_evidence("claim_a35_baseline_evidence_pinned", "release_gate_selftest_agent35.json", baseline_a35)

    def validate_repo_quick(d):
        s = d["summary"]
        failed_ids = []
        checks = d.get("checks")
        if isinstance(checks, list):
            for c in checks:
                if isinstance(c, dict) and c.get("status") == "FAIL":
                    failed_ids.append(c.get("id") or c.get("name"))
        ok = (
            s["total"] == 37
            and s["passed"] == 22
            and s["failed"] == 2
            and s["skipped"] == 13
            and sorted(failed_ids) == ["repo-hygiene-audit", "repo-hygiene-tests"]
        )
        return ok, f"summary={s} failed_ids={sorted(failed_ids)}"

    check_evidence("claim_validate_repo_quick", "validate_repo_quick.json", validate_repo_quick)

    def branch_heads(d):
        h = d["heads"]
        ok = (
            h["main"] == "4d32e9703c3182ae4f9304cbfef9c13782014385"
            and h["agent-13/p28"] == "20ad5406c69a530dd7d48cb55086854796d623eb"
            and h["agent-18/p29"] == "719e5cba4372972d73d987e848b837a8956d6f7c"
            and h["agent-4/p30"] == "75e58829e1b0ba9230b0bef297bdadaef59a6fe2"
            and "agent-35/help-p85" not in h
        )
        return ok, (
            f"main={h['main'][:8]} p28={h['agent-13/p28'][:8]} p29={h['agent-18/p29'][:8]} "
            f"p30={h['agent-4/p30'][:8]} p34={h['agent-5/p34'][:8]} p36={h['agent-54/p36'][:8]} "
            f"recorded={len(h)} branches"
        )

    check_evidence("claim_branch_heads_snapshot", "branch_heads.json", branch_heads)

    return audit, committed, final_dir


# ---------------------------------------------------------------------------
# Dynamic checks
# ---------------------------------------------------------------------------

def _run(cmd, cwd, timeout=600):
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def run_dynamic_audit(audit, root, committed, final_dir, expected=EXPECTED, repo_tests=True):
    root = Path(root).resolve()
    py = sys.executable
    tmpdir = Path(tempfile.mkdtemp(prefix="p85_recheck_agent35_"))
    results = {}

    try:
        # 1. Gate built-in selftest.
        rc, out, err = _run([py, "tools/ps4/release_gate/release_gate.py", "--selftest"], root)
        ok = rc == 0 and "SELFTEST 27/27 checks passed" in out
        audit.add("dynamic_gate_selftest_27", ok, f"exit={rc} expects 'SELFTEST 27/27 checks passed'")
        results["gate_selftest"] = {"exit_code": rc, "ok": ok}

        # 2. Live gate re-run on the candidate tree.
        repro = tmpdir / "repro_verdict.json"
        rc, out, err = _run(
            [
                py,
                "tools/ps4/release_gate/release_gate.py",
                "--root",
                ".",
                "--evidence-dir",
                "analysis/release_gate/final",
                "--tree-label",
                "agent-2/p85 final candidate",
                "--json-out",
                str(repro),
                "--quiet",
            ],
            root,
        )
        rerun_ok = rc == 2 and repro.is_file()
        diff_paths = []
        rerun_status = None
        if rerun_ok and committed is not None:
            fresh = load_json(repro)
            rerun_status = (fresh.get("verdict") or {}).get("status")
            diff_paths = flatten_diff(fresh, committed)
            expected_diffs = sorted(RERUN_IGNORED_FIELDS)
            # list order indexing may append indices; compare set of top-level paths.
            rerun_ok = (
                isinstance(fresh.get("verdict"), dict)
                and fresh["verdict"].get("status") == "BLOCKED"
                and fresh["verdict"].get("exit_code") == 2
                and len(fresh["verdict"].get("blockers", [])) == 15
                and normalize_verdict(fresh) == normalize_verdict(committed)
                and sorted(diff_paths) == expected_diffs
            )
        audit.add(
            "dynamic_gate_rerun_blocked_deterministic",
            rerun_ok,
            f"exit={rc} status={rerun_status} diff_paths={diff_paths} "
            f"normalized_equal={rerun_ok} (only generated_utc/tree.head/tree.branch may differ)",
        )
        results["gate_rerun"] = {"exit_code": rc, "diff_paths": diff_paths, "ok": rerun_ok}

        # 3. Agent-41 strict-hardened independent suite.
        a41_out = tmpdir / "agent41_recheck.json"
        rc, out, err = _run(
            [
                py,
                "tools/ps4/release_gate/test_release_gate_independent_agent41.py",
                "--gate",
                "tools/ps4/release_gate/release_gate.py",
                "--strict-hardened",
                "--json-out",
                str(a41_out),
            ],
            root,
        )
        a41_ok = False
        a41_detail = f"exit={rc} json={a41_out.is_file()}"
        if rc == 0 and a41_out.is_file():
            d = load_json(a41_out)
            s = d["summary"]
            a41_ok = (
                d["gate"]["sha256"] == expected["gate_sha256"]
                and s["selftest_checks"] == s["selftest_passed"] == 3
                and s["contract_checks"] == s["contract_passed"] == 51
                and s["contract_failed"] == 0
                and s["hardening_probes"] == 11
                and s["hardening_gaps_open"] == 0
                and s["strict_hardened"] is True
                and s["result"] == "CONTRACT_OK"
                and s["hardening_verdict"] == "HARDENED_OK"
            )
            a41_detail = (
                f"gate_sha={d['gate']['sha256'][:12]} selftest={s['selftest_passed']}/{s['selftest_checks']} "
                f"contract={s['contract_passed']}/{s['contract_checks']} "
                f"gaps={s['hardening_gaps_open']}/{s['hardening_probes']} "
                f"verdict={s['result']}/{s['hardening_verdict']} exit={rc}"
            )
        audit.add("dynamic_agent41_strict_hardened_51", a41_ok, a41_detail)
        results["agent41"] = {"exit_code": rc, "ok": a41_ok}

        # 4. Agent-35 independent verifier on the hardened gate.
        a35_out = tmpdir / "agent35_recheck.json"
        rc, out, err = _run(
            [
                py,
                "tools/ps4/release_gate/verify_release_gate_agent35.py",
                "--repo",
                ".",
                "--gate-file",
                "tools/ps4/release_gate/release_gate.py",
                "--json-out",
                str(a35_out),
                "--quiet",
            ],
            root,
        )
        a35_ok = False
        a35_detail = f"exit={rc} json={a35_out.is_file()}"
        if rc == 0 and a35_out.is_file():
            d = load_json(a35_out)
            s = d["summary"]
            gate_sha = (d.get("gate") or {}).get("sha256")
            baseline = d.get("real_tree_baseline") or {}
            obs = baseline.get("observed") or {}
            verdict_doc = d.get("verdict") or {}
            a35_ok = (
                gate_sha == expected["gate_sha256"]
                and s["controls_total"] == s["controls_passed"] == 31
                and s["controls_failed"] == 0
                and s["hardening_probes_total"] == s["hardening_probes_fail_closed"] == 9
                and s["hardening_gaps_total"] == s["hardening_gaps_closed"] == 5
                and s["hardening_gaps_open"] == 0
                and s["baseline_ok"] is True
                and s["controls_ok"] is True
                and verdict_doc.get("status") == "PASS"
                and verdict_doc.get("strict_exit_code") == 0
                and baseline.get("ok") is True
                and obs.get("status") == "BLOCKED"
                and obs.get("exit_code") == 2
                and obs.get("gates_pass") == 0
                and obs.get("gates_pending") == 12
                and baseline.get("signoff_sha256") == expected["signoff_sha256"]
            )
            a35_detail = (
                f"gate_sha={str(gate_sha)[:12]} controls={s['controls_passed']}/{s['controls_total']} "
                f"probes_fail_closed={s['hardening_probes_fail_closed']}/{s['hardening_probes_total']} "
                f"gaps_closed={s['hardening_gaps_closed']}/{s['hardening_gaps_total']} "
                f"verdict={verdict_doc.get('status')} strict_exit={verdict_doc.get('strict_exit_code')} "
                f"baseline={obs.get('status')}/{obs.get('exit_code')} "
                f"gates={obs.get('gates_pass')}P/{obs.get('gates_pending')}Pending exit={rc}"
            )
        audit.add("dynamic_agent35_verifier_31_controls_9_probes", a35_ok, a35_detail)
        results["agent35_verifier"] = {"exit_code": rc, "ok": a35_ok}

        # 5. Agent-35 unit tests.
        rc, out, err = _run(
            [
                py,
                "-m",
                "unittest",
                "tools.ps4.release_gate.test_verify_release_gate_agent35",
            ],
            root,
        )
        combined = out + "\n" + err
        tests_ok = (
            rc == 0
            and "Ran 15 tests" in combined
            and "OK (skipped=1)" in combined
        )
        audit.add(
            "dynamic_agent35_unit_tests_15_ok_1_skipped",
            tests_ok,
            f"exit={rc} ran_15={'Ran 15 tests' in combined} ok_skipped1={'OK (skipped=1)' in combined}",
        )
        results["agent35_unit_tests"] = {"exit_code": rc, "ok": tests_ok}

        # 6. Cited repo test suites (p34 47, agent-51 17, agent-56 11).
        if repo_tests:
            suites = [
                (
                    "dynamic_p34_python_tests_47",
                    [py, "-m", "unittest", "discover", "-s", "tests/ps4", "-p", "test_p34_*.py"],
                    47,
                    "OK",
                ),
                (
                    "dynamic_agent51_live_release_tests_17",
                    [
                        py,
                        "-m",
                        "unittest",
                        "discover",
                        "-s",
                        "tests/ps4",
                        "-p",
                        "test_live_release_verifier_agent51.py",
                    ],
                    17,
                    "OK",
                ),
                (
                    "dynamic_agent56_bundle_tests_11",
                    [
                        py,
                        "-m",
                        "unittest",
                        "discover",
                        "-s",
                        "tests/ps4",
                        "-p",
                        "test_verify_bundle_release_agent56.py",
                    ],
                    11,
                    "OK",
                ),
            ]
            for cid, cmd, count, marker in suites:
                rc, out, err = _run(cmd, root, timeout=900)
                combined = out + "\n" + err
                ok = rc == 0 and f"Ran {count} tests" in combined and marker in combined
                audit.add(cid, ok, f"exit={rc} expect Ran {count} tests + {marker}")
                results[cid.replace("dynamic_", "")] = {"exit_code": rc, "ok": ok}
    finally:
        # Cleanup temp outputs (only files created by this script).
        for p in tmpdir.glob("*"):
            try:
                p.unlink()
            except OSError:
                pass
        try:
            tmpdir.rmdir()
        except OSError:
            pass

    return results


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_report(root, audit, expected=EXPECTED):
    root = Path(root).resolve()
    head = None
    try:
        rc, out, err = _run(["git", "-C", str(root), "rev-parse", "HEAD"], root, timeout=30)
        if rc == 0:
            head = out.strip()
    except Exception:  # noqa: BLE001
        head = None
    failed = audit.failed
    report = {
        "schema": SCHEMA,
        "agent": "agent-35",
        "task": "p85",
        "role": "helper",
        "slice": "independent final-candidate evidence/gate recheck",
        "candidate": {
            "expected_commit": expected["candidate_commit"],
            "observed_head": head,
            "head_matches_expected": head == expected["candidate_commit"] if head else None,
            "gate_sha256": expected["gate_sha256"],
            "gate_git_blob": expected["gate_git_blob"],
            "final_verdict_sha256": expected["final_verdict_sha256"],
        },
        "summary": {
            "checks_total": len(audit.checks),
            "checks_passed": audit.passed,
            "checks_failed": len(failed),
            "failed_ids": [c["id"] for c in failed],
            "truthful_blocked": len(failed) == 0,
            "release_ready": False,
            "hardware_console_gates_pass": 0,
            "hardware_console_gates_pending": 12,
            "hardware_console_gates_fail": 0,
            "verdict": "TRUTHFUL_BLOCKED" if len(failed) == 0 else "RECHECK_FAILED",
            "note": (
                "Offline independent recheck only. No PS4 hardware evidence exists; "
                "the 12 console sign-off gates remain PENDING and the release is NOT release-ready."
            ),
        },
        "checks": audit.checks,
    }
    if head is not None and head != expected["candidate_commit"]:
        # The script can audit a later candidate with --expected-commit override;
        # never silently claim a different tree is pinned commit f32138b.
        report["candidate"]["head_matches_expected"] = False
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="candidate tree to audit")
    ap.add_argument("--json-out", default="", help="write evidence JSON here")
    ap.add_argument("--skip-dynamic", action="store_true", help="static audit only")
    ap.add_argument(
        "--skip-repo-tests",
        action="store_true",
        help="skip the three cited Python repo test suites",
    )
    ap.add_argument("--quiet", action="store_true", help="suppress per-check output")
    ap.add_argument(
        "--allow-other-head",
        action="store_true",
        help="do not fail when git HEAD differs from the pinned candidate commit",
    )
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    audit, committed, final_dir = run_static_audit(root)
    results = {}
    if not args.skip_dynamic:
        if not final_dir.is_dir():
            audit.add("dynamic_skipped", False, "final evidence dir missing")
        else:
            results = run_dynamic_audit(
                audit,
                root,
                committed,
                final_dir,
                repo_tests=not args.skip_repo_tests,
            )

    report = build_report(root, audit)
    if not args.allow_other_head and report["candidate"]["head_matches_expected"] is False:
        audit.add(
            "candidate_head_pinned",
            False,
            f"HEAD={report['candidate']['observed_head']} != {EXPECTED['candidate_commit']} "
            "(pass --allow-other-head for a later candidate)",
        )
        report = build_report(root, audit)

    report["dynamic"] = results

    if not args.quiet:
        for c in audit.checks:
            print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']}: {c['detail']}")
    s = report["summary"]
    print(
        f"RECHECK {s['checks_passed']}/{s['checks_total']} checks passed, "
        f"{s['checks_failed']} failed; verdict={s['verdict']} "
        f"release_ready={s['release_ready']} console=0/12 PENDING"
    )
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"WROTE {out}")
    return 0 if s["checks_failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
