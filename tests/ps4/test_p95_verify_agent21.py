#!/usr/bin/env python3
"""Unit tests for p95_verify_agent21.py (helper agent-21, task p95)."""
from __future__ import annotations

import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "ps4" / "release_gate" / "p95_verify_agent21.py"
BASELINE_PATH = REPO_ROOT / "analysis" / "release_gate" / "p85_baseline_blockers_agent21.json"


def load_tool():
    spec = importlib.util.spec_from_file_location("p95_verify_agent21", str(TOOL_PATH))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class P95VerifyAgent21Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()

    def test_selftest_all_controls_pass(self):
        passed, total, msgs = self.tool.selftest()
        self.assertEqual(passed, total, "\n".join(m for m in msgs if m.startswith("FAIL")))
        self.assertGreaterEqual(total, 14)

    def test_baseline_blockers_file_is_pinned_p85_15(self):
        b = self.tool.load_baseline(BASELINE_PATH)
        self.assertEqual(len(b["blockers"]), 15)
        self.assertEqual(b["source_sha256"], self.tool.P85_VERDICT_SHA256)
        self.assertEqual([x["id"] for x in b["blockers"]], [f"B{i:02d}" for i in range(1, 16)])
        comps = [x["component"] for x in b["blockers"]]
        self.assertEqual(comps.count("release_artifacts"), 2)
        self.assertEqual(comps.count("parity_original"), 2)
        self.assertEqual(comps.count("no_placeholder"), 1)
        self.assertEqual(comps.count("p28_runtime"), 4)
        self.assertEqual(comps.count("p30_release"), 2)
        self.assertEqual(comps.count("docs_claims"), 4)

    def test_status_exit_mapping_and_forgery(self):
        comps = {"schema": self.tool.SCHEMA_COMPONENTS, "components": [
            {"id": cid, "status": "PASS" if cid != "no_placeholder" else "FAIL",
             "blockers": [] if cid != "no_placeholder" else ["findings"], "evidence": []}
            for cid in self.tool.ALL_COMPONENTS
        ], "evidence_files": []}
        signoff = {"exists": True, "rows": [{"number": i, "gate": f"g{i}", "status": "PENDING"} for i in range(1, 13)],
                   "pass_rows": 0, "pending_rows": 12, "fail_rows": 0}
        verdict = {
            "schema": self.tool.SCHEMA_VERDICT,
            "components": comps["components"],
            "console_gates": {"gates_pass": 0, "gates_pending": 12, "gates_fail": 0,
                              "rows": [{"key": k, "status": "PENDING"} for k in self.tool.GATE_KEYS],
                              "run_dir_verified": False, "record_complete": False, "truth_errors": []},
            "verdict": {"status": "BLOCKED", "exit_code": 2, "release_ready": False,
                        "host_checks_passed": False, "blockers": ["[no_placeholder] findings"]},
        }
        checks = self.tool.validate_verdict_truth(verdict, comps, signoff, False)
        self.assertTrue(all(c["pass"] for c in checks), [c for c in checks if not c["pass"]])
        # Forge exit 0 while BLOCKED.
        verdict["verdict"]["exit_code"] = 0
        checks2 = self.tool.validate_verdict_truth(verdict, comps, signoff, False)
        failed = {c["id"] for c in checks2 if not c["pass"]}
        self.assertIn("verdict_exit_matches_status", failed)
        # Forge RELEASE_READY with blocker + pending console.
        verdict["verdict"].update({"exit_code": 0, "status": "RELEASE_READY", "release_ready": True})
        checks3 = self.tool.validate_verdict_truth(verdict, comps, signoff, False)
        failed3 = {c["id"] for c in checks3 if not c["pass"]}
        self.assertIn("release_ready_console_12_pass", failed3)
        self.assertIn("release_ready_run_dir_verified", failed3)
        self.assertIn("release_ready_all_components_pass", failed3)

    def test_evidence_bundle_tamper_and_unlisted_fail(self):
        tmp = Path(tempfile.mkdtemp(prefix="p95_test_"))
        try:
            ev = tmp / "ev"
            ev.mkdir()
            (ev / "x.json").write_text('{"ok": true}\n', encoding="utf-8")
            comp = {"schema": self.tool.SCHEMA_COMPONENTS, "components": [
                {"id": cid, "status": "PASS", "blockers": [], "evidence": ["x.json"]} for cid in self.tool.ALL_COMPONENTS
            ], "evidence_files": [{"path": "x.json", "bytes": (ev / "x.json").stat().st_size,
                                   "sha256": self.tool.sha256_file(ev / "x.json")}]}
            (ev / "components.json").write_text(json.dumps(comp), encoding="utf-8")
            man = {"schema": self.tool.SCHEMA_MANIFEST, "file_count": 2, "files": [
                {"path": "x.json", "bytes": (ev / "x.json").stat().st_size, "sha256": self.tool.sha256_file(ev / "x.json")},
                {"path": "components.json", "bytes": (ev / "components.json").stat().st_size,
                 "sha256": self.tool.sha256_file(ev / "components.json")},
            ]}
            (ev / "evidence_manifest.json").write_text(json.dumps(man), encoding="utf-8")
            checks = []
            info = self.tool.verify_evidence_bundle(ev, comp, checks)
            self.assertTrue(info["ok"], [c for c in checks if not c["pass"]])
            # tamper
            (ev / "x.json").write_text('{"ok": false}\n', encoding="utf-8")
            checks = []
            info = self.tool.verify_evidence_bundle(ev, comp, checks)
            self.assertFalse(info["ok"])
            # restore and add unlisted
            (ev / "x.json").write_text('{"ok": true}\n', encoding="utf-8")
            (ev / "stray.json").write_text("{}\n", encoding="utf-8")
            checks = []
            info = self.tool.verify_evidence_bundle(ev, comp, checks)
            self.assertFalse(info["ok"])
            self.assertTrue(any(c["id"] == "evidence_manifest_no_unlisted_files" and not c["pass"] for c in checks))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_release_artifacts_closure_requires_non_p21_elf_and_new_tag(self):
        tmp = Path(tempfile.mkdtemp(prefix="p95_test_"))
        try:
            old_obj = {"status": "PASS", "exit_code": 0, "release_tag": "ps4-fake-pkg-v2.0",
                       "packaged_elf_sha256": self.tool.P85_PKG_ELF_SHA256}
            old_docs = [("release_v20.json", old_obj, json.dumps(old_obj))]
            r_old = self.tool.evaluate_release_artifacts(tmp, tmp, old_docs,
                                                         {"components": [{"id": "release_artifacts", "status": "PASS"}]})
            self.assertFalse(r_old["closed"])
            new_obj = {"status": "PASS", "exit_code": 0, "release_tag": "ps4-fake-pkg-v2.1",
                       "packaged_elf_sha256": "b" * 64}
            new_docs = [("live_release_v2.1.json", new_obj, json.dumps(new_obj))]
            # Evidence alone must not close B01 while release components stay BLOCKED.
            r_unbacked = self.tool.evaluate_release_artifacts(tmp, tmp, new_docs,
                                                              {"components": [{"id": "release_artifacts", "status": "BLOCKED"},
                                                                              {"id": "p30_release", "status": "BLOCKED"}]})
            self.assertFalse(r_unbacked["closed"])
            self.assertIn("release_artifacts=BLOCKED", r_unbacked["reason"])
            r_new = self.tool.evaluate_release_artifacts(tmp, tmp, new_docs,
                                                         {"components": [{"id": "release_artifacts", "status": "PASS"},
                                                                         {"id": "p30_release", "status": "PASS"}]})
            self.assertTrue(r_new["closed"])
            # A failing v2.1 verification must not close the blocker.
            bad = dict(new_obj, status="FAIL", ok=False, errors=["hash mismatch"])
            r_bad = self.tool.evaluate_release_artifacts(tmp, tmp, [("live_release_v2.1.json", bad, json.dumps(bad))],
                                                         {"components": [{"id": "release_artifacts", "status": "PASS"}]})
            self.assertFalse(r_bad["closed"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_console_closure_requires_12_pass_and_run_dir(self):
        comps = {"components": []}
        v_pending = {"console_gates": {"gates_pass": 0, "gates_pending": 12, "gates_fail": 0,
                                       "run_dir_verified": False, "record_complete": False, "truth_errors": []}}
        self.assertFalse(self.tool.evaluate_console(v_pending, comps)["closed"])
        v_forged = {"console_gates": {"gates_pass": 12, "gates_pending": 0, "gates_fail": 0,
                                      "run_dir_verified": False, "record_complete": False, "truth_errors": []}}
        self.assertFalse(self.tool.evaluate_console(v_forged, comps)["closed"])
        v_pass = {"console_gates": {"gates_pass": 12, "gates_pending": 0, "gates_fail": 0,
                                    "run_dir_verified": True, "record_complete": True, "truth_errors": []}}
        self.assertTrue(self.tool.evaluate_console(v_pass, comps)["closed"])

    def test_parity_closure_requires_original_counts_and_component_pass(self):
        tmp = Path(tempfile.mkdtemp(prefix="p95_test_"))
        try:
            for f in ("tools/parity/run_parity.py", "tools/parity/diff.py",
                      "tools/parity/goldens.py", "tools/parity/runner.py"):
                p = tmp / f
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("# test fixture\n", encoding="utf-8")
            zero = {"original_count": 0, "synthetic_count": 6}
            r_zero = self.tool.evaluate_parity(tmp, tmp, [("analysis/parity/p89.json", zero, json.dumps(zero))],
                                               {"components": [{"id": "parity_original", "status": "PASS"}]})
            self.assertFalse(r_zero["closed"])
            pos = {"original_count": 4, "synthetic_count": 6}
            r_pos = self.tool.evaluate_parity(tmp, tmp, [("analysis/parity/p89.json", pos, json.dumps(pos))],
                                              {"components": [{"id": "parity_original", "status": "PASS"}]})
            self.assertTrue(r_pos["closed"], r_pos)
            r_blocked = self.tool.evaluate_parity(tmp, tmp, [("analysis/parity/p89.json", pos, json.dumps(pos))],
                                                  {"components": [{"id": "parity_original", "status": "BLOCKED"}]})
            self.assertFalse(r_blocked["closed"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_docs_stale_patterns_detected(self):
        tmp = Path(tempfile.mkdtemp(prefix="p95_test_"))
        try:
            (tmp / "docs").mkdir()
            (tmp / "docs" / "RELEASE_GAPS.md").write_text("No v2 release exists yet.\n", encoding="utf-8")
            hits = self.tool.stale_doc_hits(tmp)
            self.assertGreaterEqual(len(hits), 1)
            (tmp / "docs" / "RELEASE_GAPS.md").write_text("v2.1 release published and verified.\n", encoding="utf-8")
            self.assertEqual(len(self.tool.stale_doc_hits(tmp)), 0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_report_check_requires_headings_size_and_no_unchecked_boxes(self):
        tmp = Path(tempfile.mkdtemp(prefix="p95_test_"))
        try:
            p = tmp / "p28.md"
            p.write_text("# p28\n## Summary\n" + ("x" * 950) + "\n## Findings\n## Changes\n## Verification\n## Handoff\n",
                         encoding="utf-8")
            r = self.tool.check_report_file(p)
            self.assertTrue(r["valid"], r)
            p.write_text(p.read_text(encoding="utf-8") + "\n- [ ] open item\n", encoding="utf-8")
            self.assertFalse(self.tool.check_report_file(p)["valid"])
            p2 = tmp / "short.md"
            p2.write_text("## Summary\n## Findings\n## Changes\n## Verification\n## Handoff\n", encoding="utf-8")
            self.assertFalse(self.tool.check_report_file(p2)["valid"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_entry_wiring_negative_on_service_shell(self):
        tmp = Path(tempfile.mkdtemp(prefix="p95_test_"))
        try:
            (tmp / "src/ps4_app").mkdir(parents=True)
            (tmp / "src/ps4_app/ps4_entry.cpp").write_text("int main(){ while(1){} }\n", encoding="utf-8")
            res = self.tool.evaluate_entry_wiring(tmp, ["src/ps4_app/ps4_entry.cpp"])
            self.assertFalse(res["closed"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _write_wired_tree(self, tmp: Path) -> None:
        app = tmp / "src" / "ps4_app"
        app.mkdir(parents=True, exist_ok=True)
        (app / "ps4_entry.cpp").write_text(
            "#include \"runtime_engine.h\"\n"
            "int main() {\n"
            "  AppTelemetry tel;\n"
            "  RuntimeEngine engine;\n"
            "  engine.attachTelemetry(&tel);\n"
            "  RuntimeFlowState st = RuntimeFlowState::Boot;\n"
            "  engine.start();\n"
            "  engine.tick();\n"
            "  finishStateTelemetry(tel);\n"
            "  return 0;\n}\n",
            encoding="utf-8",
        )
        states = "\n".join(f"  void enter_{s}() {{ engine.enter(RuntimeFlowState::{s}); }}" for s in self.tool.STRICT_FLOW_STATES)
        (app / "runtime_flow.cpp").write_text(
            "#include \"runtime_engine.h\"\n"
            "// TODO placeholder comment must be stripped by the audit\n"
            "void RealScreenRenderer::render() { overlay_callback = &drawOverlay; }\n"
            "class StoryEvent { EventScript script; ScriptVm vm; };\n"
            "class Gameplay { MainGameSession session; };\n"
            "class Ui { UiFlowRuntime flow; };\n"
            "class Render { Renderer r; Ps4VideoPresenter p; };\n"
            "class Audio { Mixer m; CueController c; };\n"
            "class Input { InputManager im; InputRouter ir; };\n"
            "class Video { VideoService vs; };\n"
            "class Persistence { PersistenceService ps; SaveSlot ss; };\n"
            "class Assets { AssetRegistry ar; };\n"
            "void step(RuntimeEngine& engine) { engine.tick(); }\n" + states + "\n",
            encoding="utf-8",
        )
        doc = tmp / "docs" / "ps4"
        doc.mkdir(parents=True, exist_ok=True)
        doc_text = (
            "# runtime entry v2\nps4_entry gnm build tests pending hardware\n"
            + " ".join(self.tool.STRICT_FLOW_STATES) + "\n" + ("details line\n" * 120)
        )
        (doc / "runtime_entry_v2.md").write_text(doc_text, encoding="utf-8")
        tests = tmp / "tests" / "ps4_app"
        tests.mkdir(parents=True, exist_ok=True)
        (tests / "test_runtime_real_flow.cpp").write_text(
            "// RuntimeEngine drives the real flow\n"
            "void test_flow() { RuntimeEngine engine; engine.enter(RuntimeFlowState::Boot); }\n",
            encoding="utf-8",
        )
        (tests / "CMakeLists.txt").write_text("add_executable(test_runtime_real_flow test_runtime_real_flow.cpp)\n",
                                             encoding="utf-8")

    def test_entry_wiring_strict_positive_and_missing_state_negative(self):
        tmp = Path(tempfile.mkdtemp(prefix="p95_test_"))
        try:
            self._write_wired_tree(tmp)
            res = self.tool.evaluate_entry_wiring(tmp, [])
            self.assertTrue(res["closed"], res)
            self.assertTrue(all(res["static_checks"].values()), res["static_checks"])
            # Dropping one flow-state enter call must fail the strict audit.
            flow = tmp / "src" / "ps4_app" / "runtime_flow.cpp"
            flow.write_text(flow.read_text(encoding="utf-8").replace(
                "engine.enter(RuntimeFlowState::SaveLoad);", ""), encoding="utf-8")
            res2 = self.tool.evaluate_entry_wiring(tmp, [])
            self.assertFalse(res2["closed"])
            self.assertFalse(res2["static_checks"]["flow_states_entered"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_p28_modules_require_all_four_groups(self):
        tmp = Path(tempfile.mkdtemp(prefix="p95_test_"))
        try:
            for rel in ("src/ps4_app/runtime_state_telemetry.h", "src/ps4_app/runtime_state_telemetry.cpp",
                        "src/runtime/bcs_runtime.h", "src/runtime/bcs_runtime.cpp",
                        "src/save/include/dg/save/bcs_save.hpp", "src/save/src/bcs_save.cpp",
                        "src/render/scene3d/scene3d.h", "src/render/ps4/gnm_scene3d.cpp"):
                p = tmp / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("// module\n", encoding="utf-8")
            files = self.tool.tree_files(tmp)
            res = self.tool.evaluate_p28_modules(tmp, files)
            self.assertTrue(res["closed"], res)
            (tmp / "src" / "runtime" / "bcs_runtime.cpp").unlink()
            files2 = self.tool.tree_files(tmp)
            res2 = self.tool.evaluate_p28_modules(tmp, files2)
            self.assertFalse(res2["closed"])
            self.assertIn("bcs_runtime", res2["reason"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_runtime_engine_artifacts_require_engine_doc_and_registered_test(self):
        tmp = Path(tempfile.mkdtemp(prefix="p95_test_"))
        try:
            for rel, content in (
                ("src/ps4_app/runtime_engine.h", "#pragma once\n" + "// engine header\n" * 20),
                ("src/ps4_app/runtime_engine.cpp", "#include \"runtime_engine.h\"\n" + "// impl\n" * 40),
                ("docs/ps4/runtime_entry_v2.md", "# doc\n" + "entry flow test pending\n" * 100),
                ("tests/ps4_app/test_runtime_real_flow.cpp", "// real flow test\n"),
                ("tests/ps4_app/CMakeLists.txt", "add_executable(test_runtime_real_flow test_runtime_real_flow.cpp)\n"),
            ):
                p = tmp / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding="utf-8")
            files = self.tool.tree_files(tmp)
            res = self.tool.evaluate_runtime_engine_artifacts(tmp, files)
            self.assertTrue(res["closed"], res)
            (tmp / "docs" / "ps4" / "runtime_entry_v2.md").unlink()
            files2 = self.tool.tree_files(tmp)
            res2 = self.tool.evaluate_runtime_engine_artifacts(tmp, files2)
            self.assertFalse(res2["closed"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_manifest_original_entries_counts_only_real_originals(self):
        manifest = {"entries": [
            {"id": "synthetic.bar_round", "path": "synthetic/synthetic.bar_round.jsonl", "source": "synthetic"},
            {"id": "p02.full_flow", "path": "originals/p02/p02.full_flow.jsonl", "source": "original"},
            {"id": "p49.boot_title", "path": "originals/p49/p49.boot_title.jsonl", "source": "original"},
            {"id": "mislabelled", "path": "synthetic/x.jsonl", "source": "original"},
        ]}
        count, ids = self.tool.manifest_original_entries(manifest)
        self.assertEqual(count, 2)
        self.assertEqual(ids, ["p02.full_flow", "p49.boot_title"])
        self.assertEqual(self.tool.manifest_original_entries({"entries": [
            {"id": "synthetic.x", "path": "synthetic/x.jsonl", "source": "synthetic"}]}), (0, []))

    def test_original_counts_reject_sizes_and_synthetic(self):
        obj = {
            "original_count": 0,
            "synthetic_count": 6,
            "original_exe_bytes": 123456789,
            "original_sha256": "a" * 64,
            "originals": {
                "original_golden_count": 3,
                "original_bytes": 999,
            },
        }
        counts = self.tool.extract_original_counts(obj)
        self.assertIn(("originals.original_golden_count", 3), counts)
        self.assertFalse(any("bytes" in k or "sha" in k or "synthetic" in k for k, _ in counts), counts)
        # zero originals never yields a positive count
        self.assertEqual(self.tool.extract_original_counts({"original_count": 0, "originals": []}), [])

    def test_candidate_freshness_reports_mismatch_and_stale_evidence(self):
        tmp = Path(tempfile.mkdtemp(prefix="p95_test_"))
        try:
            ev = tmp / "ev"
            ev.mkdir()
            vp = tmp / "final_verdict.json"
            vp.write_text(json.dumps({"tree": {"head": "a" * 40}, "verdict": {"status": "BLOCKED"}}), encoding="utf-8")
            (ev / "components.json").write_text(json.dumps({"components": [
                {"id": "host_build_tests", "status": "PASS", "details": {"ctest_total": 144}}]}), encoding="utf-8")
            (ev / "evidence_manifest.json").write_text("{}", encoding="utf-8")
            (ev / "host_build_ctest.json").write_text(json.dumps({
                "generated_utc": "2026-12-30T15:31:58Z",
                "clean_build": {"build_steps": 467},
                "ctest_final": {"tests_total": 144},
                "host_build_note": "interim note"}), encoding="utf-8")
            fr = self.tool.candidate_freshness(tmp, {"head": "b" * 40}, {"tree": {"head": "a" * 40}},
                                               ev, vp, {"components": [{"id": "host_build_tests",
                                                                        "details": {"ctest_total": 144}}]})
            self.assertFalse(fr["head_matches_verdict_tree"])
            self.assertEqual(fr["verdict_tree_head"], "a" * 40)
            self.assertFalse(fr["evidence_reused_from_pinned_p85_bundle"])
            self.assertEqual(fr["evidence_manual_ctest_total_fields"], [144, 144])
            self.assertEqual(fr["evidence_build_steps"], 467)
            self.assertEqual(fr["evidence_host_build_note"], "interim note")
            fr2 = self.tool.candidate_freshness(tmp, {"head": "a" * 40}, {"tree": {"head": "a" * 40}},
                                                ev, vp, {"components": []})
            self.assertTrue(fr2["head_matches_verdict_tree"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
