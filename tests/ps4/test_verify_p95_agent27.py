#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/verify_p95_agent27.py.

Positive fixtures: truthful BLOCKED (exit 2), PENDING_CONSOLE (exit 3) and a
fully valid RELEASE_READY (exit 0) bundle.  Negative controls: tampered or
missing evidence bytes, unlisted extra file, path traversal, unanchored
component evidence, components/verdict mismatch, forged RELEASE_READY,
blocker mismatch, sign-off SHA mismatch, PASS row without verified run,
manifest count mismatch, placeholder record marked complete, and fresh-rerun
verdict divergence.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "ps4" / "release_gate" / "verify_p95_agent27.py"
spec = importlib.util.spec_from_file_location("verify_p95_agent27", TOOL)
mod = importlib.util.module_from_spec(spec)
sys.modules["verify_p95_agent27"] = mod
assert spec.loader is not None
spec.loader.exec_module(mod)

REQUIRED = mod.REQUIRED_COMPONENT_IDS
GATE_KEYS = mod.GATE_KEYS


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def build_fixture(root: Path, mode: str = "blocked") -> Path:
    """Create a minimal self-consistent bundle+verdict+signoff tree."""
    ev = root / "analysis" / "release_gate" / "final"
    docs = root / "docs" / "ps4"
    ev.mkdir(parents=True, exist_ok=True)
    docs.mkdir(parents=True, exist_ok=True)

    host_bytes = b"host build ctest 144/144 PASS\n"
    gate_bytes = json.dumps({"status": "ok"}).encode("utf-8")
    _write(ev / "host.txt", host_bytes.decode("utf-8"))
    _write(ev / "gate.json", gate_bytes.decode("utf-8"))
    host_sha = _sha(host_bytes)
    gate_sha = _sha(gate_bytes)

    component_status = {cid: ("PASS", [], {}) for cid in REQUIRED}
    if mode == "blocked":
        component_status["no_placeholder"] = (
            "FAIL", ["stub findings remain"], {})
        component_status["parity_original"] = (
            "BLOCKED", ["0 original goldens"], {})
    comps = []
    for cid in REQUIRED:
        status, blockers, details = component_status[cid]
        ev_items = [{"path": "host.txt", "sha256": host_sha}]
        if cid in ("host_build_tests", "no_placeholder"):
            ev_items.append({"path": "gate.json", "sha256": gate_sha})
        comps.append({
            "id": cid,
            "status": status,
            "summary": f"{cid} summary ({status})",
            "blockers": list(blockers),
            "evidence": ev_items,
            "details": details,
        })
    components_obj = {
        "schema": mod.SCHEMA_COMPONENTS,
        "generated_utc": "2026-12-30T00:00:00Z",
        "tree_label": f"fixture-{mode}",
        "components": comps,
        "evidence_files": [
            {"path": "host.txt", "bytes": len(host_bytes), "sha256": host_sha},
            {"path": "gate.json", "bytes": len(gate_bytes), "sha256": gate_sha},
        ],
    }
    _write(ev / "components.json",
           json.dumps(components_obj, indent=2, sort_keys=True) + "\n")
    comp_bytes = (ev / "components.json").read_bytes()
    comp_sha = _sha(comp_bytes)
    manifest_files = [
        {"path": "host.txt", "bytes": len(host_bytes), "sha256": host_sha},
        {"path": "gate.json", "bytes": len(gate_bytes), "sha256": gate_sha},
        {"path": "components.json", "bytes": len(comp_bytes), "sha256": comp_sha},
    ]
    manifest = {
        "schema": mod.SCHEMA_MANIFEST,
        "generated_utc": "2026-12-30T00:00:00Z",
        "file_count": len(manifest_files),
        "files": manifest_files,
    }
    _write(ev / "evidence_manifest.json",
           json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    manifest_sha = _sha((ev / "evidence_manifest.json").read_bytes())

    ready = mode == "ready"
    gate_status = "PASS" if ready else "PENDING"
    rows_md = []
    rows_v = []
    for i, key in enumerate(GATE_KEYS):
        doc_key = "evaluation" if key == "workflow_evaluation" else key
        verified = manifest_sha if ready else "-"
        rows_md.append(
            f"| {i + 1} | Gate {i + 1} (`{doc_key}`) | {gate_status} | evidence | {verified} |")
        rows_v.append({
            "number": i + 1, "gate": f"Gate {i + 1} (`{doc_key}`)",
            "key": key, "status": gate_status,
        })
    if ready:
        record_rows = [
            ("Run ID", "run-2026-12-30T00-00-00Z"),
            ("Date (UTC)", "2026-12-30T00:00:00Z"),
            ("Console model / firmware", "CUH-2216A / 9.60"),
            ("GoldHEN build / exploit entry", "v2.3b / webkit"),
            ("Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256", "a" * 64),
            ("Artifact `drunken_goddess.elf` SHA-256 (if used)", "n/a"),
            ("Evidence manifest SHA-256", manifest_sha),
            ("Startup profile", "full-startup"),
            ("device_run.py evaluate overall", "PASS (10/10 subsystems)"),
            ("device_run.py signoff --strict", "exit 0"),
            ("Open risks / follow-ups", "none"),
            ("Signed off by", "fixture"),
        ]
    else:
        record_rows = [
            ("Run ID", "`<run-id>`"),
            ("Date (UTC)", "`<YYYY-MM-DDTHH:MM:SSZ>`"),
            ("Console model / firmware", "`<CUH-xxxx / exact FW>`"),
            ("GoldHEN build / exploit entry", "`<version / entry>`"),
            ("Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256", "`<64 hex>`"),
            ("Artifact `drunken_goddess.elf` SHA-256 (if used)", "`<64 hex>`"),
            ("Evidence manifest SHA-256", "`<64 hex>`"),
            ("Startup profile", "`<full-startup>`"),
            ("device_run.py evaluate overall", "`<PASS / FAIL>`"),
            ("device_run.py signoff --strict", "`<exit code>`"),
            ("Open risks / follow-ups", "`<...>`"),
            ("Signed off by", "`<name>`"),
        ]
    signoff_md = "\n".join([
        "# fixture sign-off",
        "",
        "| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |",
        "| --- | --- | --- | --- | --- |",
        *rows_md,
        "",
        "## Hardware release sign-off record (fill on completion)",
        "",
        "| Field | Value |",
        "| --- | --- |",
        *[f"| {k} | {v} |" for k, v in record_rows],
        "",
    ])
    _write(docs / "release_signoff.md", signoff_md)
    signoff_sha = _sha(signoff_md.encode("utf-8"))
    doc_parse = mod._parse_signoff_doc(signoff_md)
    assert not doc_parse["truth_errors"], doc_parse["truth_errors"]
    assert doc_parse["record_complete"] == ready, doc_parse

    verdict_comps = [{
        "id": "evidence_integrity",
        "status": "PASS",
        "summary": "evidence hashes verified (3 file(s), anchored=True)",
        "blockers": [],
        "evidence_paths": ["components.json"],
        "details": {
            "anchored": True,
            "components_sha256": comp_sha,
            "manifest_sha256": manifest_sha,
            "verified_files": {
                f["path"]: f["sha256"] for f in manifest_files
            },
        },
    }]
    for comp in comps:
        verdict_comps.append({
            "id": comp["id"],
            "status": comp["status"],
            "summary": comp["summary"],
            "blockers": list(comp["blockers"]),
            "evidence_paths": [e["path"] for e in comp["evidence"]],
            "details": comp["details"],
        })
    derived_blockers = mod._derive_blockers(verdict_comps, [])
    all_pass = all(c["status"] == "PASS" for c in verdict_comps)
    host_ok = all_pass
    if derived_blockers:
        status, exit_code = "BLOCKED", 2
    elif ready:
        status, exit_code = "RELEASE_READY", 0
    else:
        status, exit_code = "PENDING_CONSOLE", 3
    console_status = "PASS" if ready else "PENDING"
    verdict = {
        "schema": mod.SCHEMA_VERDICT,
        "generated_utc": "2026-12-30T00:00:01Z",
        "tree": {"head": "0" * 40, "branch": "fixture", "dirty": False,
                 "error": "", "label": f"fixture-{mode}"},
        "evidence_dir": "analysis/release_gate/final",
        "inputs": {
            "root": ".", "evidence_dir": "analysis\\release_gate\\final",
            "artifact_dir": None, "bundle_dir": None, "run_dir": None,
            "signoff_sha256": signoff_sha,
        },
        "components": verdict_comps,
        "console_gates": {
            "status": console_status,
            "gates_pass": 12 if ready else 0,
            "gates_pending": 0 if ready else 12,
            "gates_fail": 0,
            "rows": rows_v,
            "record_complete": ready,
            "record_placeholder_fields": (
                [] if ready else doc_parse["record_placeholder_fields"]),
            "record_missing_fields": [],
            "run_dir_verified": ready,
            "run_dir": {"ok": ready, "manifest_sha256": manifest_sha if ready else None,
                        "run_id": "run-2026-12-30T00-00-00Z" if ready else "",
                        "provided": ready},
            "truth_errors": [],
        },
        "verdict": {
            "status": status,
            "exit_code": exit_code,
            "release_ready": status == "RELEASE_READY",
            "host_checks_passed": host_ok,
            "blockers": derived_blockers,
            "console_pending": [] if ready else list(GATE_KEYS),
            "advisories": [],
        },
    }
    vpath = root / "analysis" / "release_gate" / "final_verdict.json"
    _write(vpath, json.dumps(verdict, indent=2) + "\n")
    return vpath


def _failed_ids(result: dict) -> set[str]:
    return {c["id"] for c in result["checks"] if not c["ok"]}


class VerifyP95Agent27Tests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="p95a27-")
        self.root = Path(self._tmp.name) / "repo"
        self.ev = self.root / "analysis" / "release_gate" / "final"
        self.vpath = self.root / "analysis" / "release_gate" / "final_verdict.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _edit_json(self, path: Path, fn) -> None:
        obj = json.loads(path.read_text(encoding="utf-8"))
        fn(obj)
        path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")

    def test_blocked_fixture_passes(self) -> None:
        build_fixture(self.root, "blocked")
        res = mod.verify_all(self.root)
        self.assertEqual(res["summary"]["failed"], 0, _failed_ids(res))
        self.assertEqual(res["summary"]["verdict_status"], "BLOCKED")
        self.assertEqual(res["summary"]["verdict_exit_code"], 2)
        self.assertFalse(res["summary"]["release_ready"])
        self.assertEqual(res["summary"]["blockers"], 2)
        self.assertGreater(res["summary"]["checks"], 40)

    def test_pending_fixture_passes(self) -> None:
        build_fixture(self.root, "pending")
        res = mod.verify_all(self.root)
        self.assertEqual(res["summary"]["failed"], 0, _failed_ids(res))
        self.assertEqual(res["summary"]["verdict_status"], "PENDING_CONSOLE")
        self.assertEqual(res["summary"]["verdict_exit_code"], 3)
        self.assertFalse(res["summary"]["release_ready"])
        self.assertTrue(res["summary"]["host_checks_passed"])

    def test_ready_fixture_passes(self) -> None:
        build_fixture(self.root, "ready")
        res = mod.verify_all(self.root, require_blocker_closure=True)
        self.assertEqual(res["summary"]["failed"], 0, _failed_ids(res))
        self.assertEqual(res["summary"]["verdict_status"], "RELEASE_READY")
        self.assertEqual(res["summary"]["verdict_exit_code"], 0)
        self.assertTrue(res["summary"]["release_ready"])
        self.assertEqual(res["summary"]["blockers"], 0)

    def test_tampered_evidence_bytes_fails(self) -> None:
        build_fixture(self.root, "blocked")
        (self.ev / "host.txt").write_bytes(b"tampered\n")
        res = mod.verify_all(self.root)
        self.assertIn("manifest_sha256[host.txt]", _failed_ids(res))
        self.assertIn("manifest_bytes[host.txt]", _failed_ids(res))

    def test_missing_evidence_file_fails(self) -> None:
        build_fixture(self.root, "blocked")
        (self.ev / "host.txt").unlink()
        res = mod.verify_all(self.root)
        self.assertIn("manifest_file_exists[host.txt]", _failed_ids(res))

    def test_extra_unlisted_file_fails(self) -> None:
        build_fixture(self.root, "blocked")
        _write(self.ev / "unlisted.txt", "surprise")
        res = mod.verify_all(self.root)
        self.assertIn("manifest_no_unlisted_files", _failed_ids(res))

    def test_traversal_manifest_entry_fails(self) -> None:
        build_fixture(self.root, "blocked")
        def mutate(m):
            m["files"].append({"path": "../evil.txt", "bytes": 3, "sha256": "a" * 64})
            m["file_count"] = len(m["files"])
        self._edit_json(self.ev / "evidence_manifest.json", mutate)
        res = mod.verify_all(self.root)
        self.assertIn("manifest_path_safe[../evil.txt]", _failed_ids(res))

    def test_unanchored_component_evidence_fails(self) -> None:
        build_fixture(self.root, "blocked")
        _write(self.ev / "ghost.txt", "ghost\n")
        ghost_sha = _sha(b"ghost\n")
        def mutate(c):
            c["components"][0]["evidence"].append({"path": "ghost.txt", "sha256": ghost_sha})
        self._edit_json(self.ev / "components.json", mutate)
        res = mod.verify_all(self.root)
        failed = _failed_ids(res)
        self.assertTrue(any(x.startswith("component_evidence_anchored[host_build_tests:ghost.txt]")
                            for x in failed), failed)

    def test_component_status_mismatch_fails(self) -> None:
        build_fixture(self.root, "blocked")
        def mutate(v):
            for c in v["components"]:
                if c["id"] == "no_placeholder":
                    c["status"] = "PASS"
                    c["blockers"] = []
        self._edit_json(self.vpath, mutate)
        res = mod.verify_all(self.root)
        self.assertIn("verdict_component_status_match[no_placeholder]", _failed_ids(res))

    def test_forged_release_ready_blocked_fixture_fails(self) -> None:
        build_fixture(self.root, "blocked")
        def mutate(v):
            v["verdict"]["status"] = "RELEASE_READY"
            v["verdict"]["exit_code"] = 0
            v["verdict"]["release_ready"] = True
            v["verdict"]["blockers"] = []
        self._edit_json(self.vpath, mutate)
        res = mod.verify_all(self.root)
        failed = _failed_ids(res)
        self.assertIn("blockers_match_components", failed)
        self.assertIn("verdict_status_derived", failed)
        self.assertIn("release_ready_requires_exit0", failed)

    def test_blocker_list_mismatch_fails(self) -> None:
        build_fixture(self.root, "blocked")
        self._edit_json(self.vpath, lambda v: v["verdict"]["blockers"].pop())
        res = mod.verify_all(self.root)
        self.assertIn("blockers_match_components", _failed_ids(res))

    def test_signoff_sha_mismatch_fails(self) -> None:
        build_fixture(self.root, "blocked")
        p = self.root / "docs" / "ps4" / "release_signoff.md"
        p.write_text(p.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        res = mod.verify_all(self.root)
        self.assertIn("inputs_signoff_sha256", _failed_ids(res))

    def test_pass_row_without_verified_run_fails(self) -> None:
        build_fixture(self.root, "pending")
        def mutate_v(v):
            v["console_gates"]["rows"][0]["status"] = "PASS"
            v["console_gates"]["gates_pass"] = 1
            v["console_gates"]["gates_pending"] = 11
        def mutate_doc(obj):
            pass
        self._edit_json(self.vpath, mutate_v)
        doc_path = self.root / "docs" / "ps4" / "release_signoff.md"
        text = doc_path.read_text(encoding="utf-8").replace(
            "| 1 | Gate 1 (`boot`) | PENDING |", "| 1 | Gate 1 (`boot`) | PASS |")
        doc_path.write_text(text, encoding="utf-8")
        # Recompute signoff sha in verdict to isolate the run-dir rule.
        self._edit_json(self.vpath, lambda v: v["inputs"].__setitem__(
            "signoff_sha256", _sha(doc_path.read_bytes())))
        res = mod.verify_all(self.root)
        self.assertIn("no_pass_without_verified_run", _failed_ids(res))

    def test_manifest_count_mismatch_fails(self) -> None:
        build_fixture(self.root, "blocked")
        self._edit_json(self.ev / "evidence_manifest.json",
                        lambda m: m.__setitem__("file_count", 99))
        res = mod.verify_all(self.root)
        self.assertIn("manifest_file_count", _failed_ids(res))

    def test_record_placeholder_marked_complete_fails(self) -> None:
        build_fixture(self.root, "ready")
        doc_path = self.root / "docs" / "ps4" / "release_signoff.md"
        text = doc_path.read_text(encoding="utf-8").replace(
            "| Run ID | run-2026-12-30T00-00-00Z |", "| Run ID | `<run-id>` |")
        doc_path.write_text(text, encoding="utf-8")
        self._edit_json(self.vpath, lambda v: v["inputs"].__setitem__(
            "signoff_sha256", _sha(doc_path.read_bytes())))
        res = mod.verify_all(self.root)
        failed = _failed_ids(res)
        self.assertIn("record_complete_truthful", failed)
        self.assertIn("verdict_status_derived", failed)

    def test_fresh_verdict_compare(self) -> None:
        build_fixture(self.root, "blocked")
        fresh = json.loads(self.vpath.read_text(encoding="utf-8"))
        fresh["generated_utc"] = "2030-01-01T00:00:00Z"
        fresh["tree"]["head"] = "1" * 40
        fresh["tree"]["branch"] = "other"
        fresh["tree"]["label"] = "rerun"
        fp = Path(self._tmp.name) / "fresh.json"
        fp.write_text(json.dumps(fresh), encoding="utf-8")
        res = mod.verify_all(self.root, fresh_verdict=fp)
        self.assertEqual(res["summary"]["failed"], 0, _failed_ids(res))
        self.assertTrue(res["summary"]["fresh_equal"])
        fresh["verdict"]["blockers"].append("extra")
        fp.write_text(json.dumps(fresh), encoding="utf-8")
        res2 = mod.verify_all(self.root, fresh_verdict=fp)
        self.assertIn("fresh_verdict_matches_committed", _failed_ids(res2))

    def test_require_blocker_closure(self) -> None:
        build_fixture(self.root, "blocked")
        res = mod.verify_all(self.root, require_blocker_closure=True)
        self.assertIn("blocker_closure_zero_remaining", _failed_ids(res))
        build_fixture(self.root, "ready")
        res2 = mod.verify_all(self.root, require_blocker_closure=True)
        self.assertEqual(res2["summary"]["failed"], 0, _failed_ids(res2))


if __name__ == "__main__":
    unittest.main(verbosity=2)
