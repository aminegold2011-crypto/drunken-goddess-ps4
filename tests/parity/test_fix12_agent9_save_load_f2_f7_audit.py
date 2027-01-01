#!/usr/bin/env python3
"""Unit tests for tools/parity/fix12_agent9_save_load_f2_f7_audit.py.

Pure standard library. Exercises the function-body extractor, static source /
evidence / test checks (positive on the real tree, negative on mutated temp
copies), the path-free portability check and the full static audit run. No
compiled binaries are required; the executable run is recorded in
reports/evidence/fix12/agent-9/fix12_agent9_save_load_f2_f7_audit.json.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "parity"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import fix12_agent9_save_load_f2_f7_audit as audit  # noqa: E402

SOURCE_FILES = [
    "src/gameplay/main_game_session.h",
    "src/gameplay/main_game_session.cpp",
    "src/gameplay/saved_progress_bridge.h",
    "src/ps4_app/runtime_engine.cpp",
    "src/ps4_app/runtime_engine.h",
    "src/gameplay/search_runtime.h",
    "src/gameplay/search_runtime.cpp",
    "src/playthrough/playthrough.cpp",
    "src/save/include/dg/save/bcs_save.hpp",
    "tests/ps4_app/CMakeLists.txt",
    "tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp",
]


def _copy_tree(dest: Path) -> Path:
    for rel in SOURCE_FILES:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / rel, target)
    for rel in (audit.A53_EVIDENCE, audit.P16_EVIDENCE, audit.B20_EVIDENCE):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / rel, target)
    return dest


def _failed_ids(result: dict) -> set[str]:
    return {c["id"] for c in result["checks"] if not c["pass"]}


class FunctionBodyExtractorTests(unittest.TestCase):
    def test_extract_simple_body(self):
        text = "void Foo::bar(int x) {\n  y = x;\n  if (a) { z(); }\n}\nvoid next() {}"
        body = audit.extract_function_body(text, r"void\s+Foo::bar\s*\([^)]*\)")
        self.assertIsNotNone(body)
        self.assertTrue(body.startswith("{"))
        self.assertTrue(body.endswith("}"))
        self.assertIn("if (a) { z(); }", body)
        self.assertNotIn("next", body)

    def test_extract_missing_returns_none(self):
        self.assertIsNone(audit.extract_function_body("int x;", r"void\s+Missing\s*\("))


class StaticChecksOnRealTreeTests(unittest.TestCase):
    def test_source_checks_pass(self):
        res = audit.check_source(REPO_ROOT)
        self.assertTrue(res["pass"], res["errors"])
        self.assertEqual(res["errors"], [])

    def test_evidence_checks_pass(self):
        res = audit.check_evidence(REPO_ROOT)
        self.assertTrue(res["pass"], res["errors"])
        ids = {c["id"] for c in res["checks"]}
        self.assertEqual(ids, {
            "evidence.a53_markfamwon_polarity",
            "evidence.p16_newgame_reset_path",
            "evidence.b20_savegame_schema",
        })

    def test_test_registration_checks_pass(self):
        res = audit.check_tests(REPO_ROOT)
        self.assertTrue(res["pass"], res["errors"])


class MutatedTreeNegativeTests(unittest.TestCase):
    def _mutated(self, rel: str, old: str, new: str) -> Path:
        tmp = Path(tempfile.mkdtemp(prefix="dg_audit_a9_"))
        self.addCleanup(shutil.rmtree, tmp, True)
        root = _copy_tree(tmp / "repo")
        path = root / rel
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        return root

    def test_restore_impl_without_fam_won_assignment_fails(self):
        root = self._mutated(
            "src/gameplay/main_game_session.cpp",
            "snapshot_.fam_won = saved_has_won_against_fam;",
            "// removed",
        )
        res = audit.check_source(root)
        self.assertFalse(res["pass"])
        self.assertIn("source.restore_impl_semantics", _failed_ids(res))

    def test_three_arg_scenario_not_delegating_fails(self):
        root = self._mutated(
            "src/gameplay/main_game_session.cpp",
            "std::shared_ptr<MemoryProgressService>{});",
            "std::make_shared<MemoryProgressService>());",
        )
        res = audit.check_source(root)
        self.assertIn("source.scenario_3arg_delegates", _failed_ids(res))

    def test_newgame_without_saved_reset_fails(self):
        root = Path(tempfile.mkdtemp(prefix="dg_audit_a9_"))
        self.addCleanup(shutil.rmtree, root, True)
        _copy_tree(root)
        path = root / "src/ps4_app/runtime_engine.cpp"
        text = path.read_text(encoding="utf-8")
        self.assertIn("search_runtime->reset_saved_fam_won_for_new_game();", text)
        path.write_text(
            text.replace("search_runtime->reset_saved_fam_won_for_new_game();", "// dropped", 1),
            encoding="utf-8",
        )
        res = audit.check_source(root)
        self.assertIn("source.runtime_newgame_resets_before_save", _failed_ids(res))

    def test_launch_without_seeding_fails(self):
        root = Path(tempfile.mkdtemp(prefix="dg_audit_a9_"))
        self.addCleanup(shutil.rmtree, root, True)
        _copy_tree(root)
        path = root / "src/ps4_app/runtime_engine.cpp"
        text = path.read_text(encoding="utf-8")
        self.assertIn("restore_saved_progress(*session_progress, bridge);", text)
        path.write_text(
            text.replace("restore_saved_progress(*session_progress, bridge);", "// dropped", 1),
            encoding="utf-8",
        )
        res = audit.check_source(root)
        self.assertIn("source.runtime_launch_seeds_progress", _failed_ids(res))

    def test_search_reset_clearing_endings_fails(self):
        root = Path(tempfile.mkdtemp(prefix="dg_audit_a9_"))
        self.addCleanup(shutil.rmtree, root, True)
        _copy_tree(root)
        path = root / "src/gameplay/search_runtime.cpp"
        text = path.read_text(encoding="utf-8")
        old = "base_profile_.has_won_against_fam = false;\n}"
        self.assertIn(old, text)
        path.write_text(
            text.replace(
                old,
                "base_profile_.has_won_against_fam = false;\n"
                "  base_profile_.achieved_ending_ids.clear();\n}",
                1,
            ),
            encoding="utf-8",
        )
        res = audit.check_source(root)
        self.assertIn("source.search_reset_helper_impl", _failed_ids(res))

    def test_tampered_polarity_evidence_fails(self):
        root = Path(tempfile.mkdtemp(prefix="dg_audit_a9_"))
        self.addCleanup(shutil.rmtree, root, True)
        _copy_tree(root)
        path = root / audit.A53_EVIDENCE
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["original_kismet"]["mapping"]["mark_fam_won_false"] = "CS_EVENT_010_00"
        path.write_text(json.dumps(doc), encoding="utf-8")
        res = audit.check_evidence(root)
        self.assertIn("evidence.a53_markfamwon_polarity", _failed_ids(res))

    def test_missing_evidence_file_fails(self):
        root = Path(tempfile.mkdtemp(prefix="dg_audit_a9_"))
        self.addCleanup(shutil.rmtree, root, True)
        _copy_tree(root)
        (root / audit.P16_EVIDENCE).unlink()
        res = audit.check_evidence(root)
        self.assertIn("evidence.p16_newgame_reset_path", _failed_ids(res))

    def test_missing_test_file_fails(self):
        root = Path(tempfile.mkdtemp(prefix="dg_audit_a9_"))
        self.addCleanup(shutil.rmtree, root, True)
        _copy_tree(root)
        (root / "tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp").unlink()
        res = audit.check_tests(root)
        self.assertFalse(res["pass"])
        self.assertIn("test.assertions_pin_f2_f7_bridge", _failed_ids(res))


class PortabilityTests(unittest.TestCase):
    def test_drive_path_leak_detected(self):
        res = audit.portable_evidence({"x": "C:\\dgps4-a9\\repo\\src"})
        self.assertFalse(res["pass"])
        self.assertTrue(res["leaks"])

    def test_posix_home_leak_detected(self):
        res = audit.portable_evidence({"x": "/home/agent/repo"})
        self.assertFalse(res["pass"])
        self.assertTrue(res["leaks"])

    def test_tokens_pass(self):
        res = audit.portable_evidence({"trace": "<work>/playthrough/trace.jsonl"})
        self.assertTrue(res["pass"], res["leaks"])


class SkipExeEndToEndTests(unittest.TestCase):
    def test_static_audit_passes_and_is_deterministic(self):
        payload = audit.run_audit(REPO_ROOT, None, None, skip_exe=True)
        self.assertTrue(payload["pass"], payload["errors"])
        self.assertEqual(payload["schema"], audit.SCHEMA)
        self.assertTrue(payload["portable_evidence"]["pass"], payload["portable_evidence"])
        s = payload["summary"]
        self.assertTrue(s["executable_checks_skipped"])
        self.assertEqual(s["checks_skipped"], 1)
        self.assertEqual(s["checks_failed"], 0)
        self.assertEqual(s["checks_passed"], 22)
        self.assertEqual(s["checks_total"],
                         s["checks_passed"] + s["checks_failed"] + s["checks_skipped"])
        self.assertEqual(s["checks_total"], 23)

        again = audit.run_audit(REPO_ROOT, None, None, skip_exe=True)
        self.assertEqual(
            json.dumps(payload, sort_keys=True),
            json.dumps(again, sort_keys=True),
        )

    def test_exe_checks_require_build_dir(self):
        payload = audit.run_audit(REPO_ROOT, None, None, skip_exe=False)
        self.assertFalse(payload["pass"])
        self.assertIn("executables: --build-dir is required unless --skip-exe is passed",
                      payload["errors"])

    def test_missing_bridge_binary_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = audit.run_audit(REPO_ROOT, Path(tmp), Path(tmp) / "work", skip_exe=False)
        self.assertFalse(payload["pass"])
        ids = {c["id"] for g in payload["checks"].values() for c in g["checks"]
               if not c["pass"]}
        self.assertIn("exe.bridge_tests", ids)
        self.assertIn("exe.session_trace_fresh", ids)
        self.assertIn("exe.playthrough", ids)


if __name__ == "__main__":
    unittest.main()
