#!/usr/bin/env python3
"""Unit/integration tests for the tam07 CI slice (stdlib unittest; PyYAML).

Run from anywhere:
  python -m unittest discover -s taming/ci/tam07/tests -v
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TAM07 = HERE.parent
FILES = TAM07 / "files"
TOOLS = TAM07 / "tools"
WORKFLOW = FILES / ".github" / "workflows" / "taming-ios.yml"
OVERLAY_SCRIPT = FILES / "scripts" / "taming" / "apply_taming_overlay.py"
DELETIONS = FILES / "taming-overrides" / "deletions.json"
BASELINE_WORKFLOW = TAM07 / "baseline" / "taming-ios.yml"
BASELINE_OVERLAY = TAM07 / "baseline" / "apply_taming_overlay.py"
EVIDENCE = TAM07 / "evidence"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


INVARIANTS = load_module("tam07_check_workflow_invariants", TOOLS / "check_workflow_invariants.py")
OVERLAY = load_module("tam07_apply_taming_overlay", OVERLAY_SCRIPT)
EVIDENCE_TOOL = load_module("tam07_collect_ci_evidence", TOOLS / "collect_ci_evidence.py")

EXPECTED_DELETIONS = {
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shader",
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shader.meta",
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shader",
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shader.meta",
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shader",
    "Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shader.meta",
}


def make_overlay(root):
    root = Path(root)
    (root / "Assets").mkdir(parents=True, exist_ok=True)
    (root / "Assets" / "New.cs").write_text("public class New {}\n", encoding="utf-8")
    return root


def make_project(root):
    root = Path(root)
    (root / "Assets" / "Shader").mkdir(parents=True, exist_ok=True)
    (root / "Assets" / "Shader" / "Stub.shader").write_text("Shader \"Stub\" {}\n", encoding="utf-8")
    (root / "Assets" / "Shader" / "Stub.shader.meta").write_text("fileFormatVersion: 2\n", encoding="utf-8")
    (root / "Assets" / "Keep.txt").write_text("keep\n", encoding="utf-8")
    return root


class WorkflowInvariantTests(unittest.TestCase):
    def test_candidate_workflow_passes_all_invariants(self):
        checks, meta = INVARIANTS.run_checks(str(WORKFLOW), str(OVERLAY_SCRIPT), str(DELETIONS))
        failed = [c for c in checks if not c["ok"]]
        self.assertEqual(failed, [], "candidate workflow invariant failures: %r" % failed)
        self.assertEqual(len(checks), 11)
        self.assertEqual(meta["workflow_sha256"], INVARIANTS.sha256_file(str(WORKFLOW)))

    def test_baseline_workflow_fails_known_gaps(self):
        checks, _meta = INVARIANTS.run_checks(str(BASELINE_WORKFLOW), str(BASELINE_OVERLAY))
        failed = {c["id"] for c in checks if not c["ok"]}
        self.assertEqual(failed, {
            "export_run_id_default",
            "overlay_revision_default",
            "library_cache_key_scoped",
            "overlay_before_preflight_before_unity",
            "deletions_support",
        })
        # The baseline already had diagnostics upload, cache save-on-success and Unix compile gates.
        passed = {c["id"] for c in checks if c["ok"]}
        self.assertIn("diagnostics_upload_complete", passed)
        self.assertIn("library_cache_saved_on_success", passed)
        self.assertIn("unity_compile_log_gates", passed)

    def test_candidate_workflow_every_run_block_valid_bash(self):
        import yaml
        bash = os.environ.get("BASH") or shutil.which("bash")
        for candidate in (bash, r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe", "/bin/bash"):
            if candidate and os.path.isfile(candidate):
                bash = candidate
                break
        if not bash:
            self.skipTest("bash not found on PATH")
        doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        steps = doc["jobs"]["build"]["steps"]
        checked = 0
        for index, step in enumerate(steps):
            script = step.get("run")
            if not script:
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False, encoding="utf-8", newline="\n") as handle:
                handle.write(script)
                path = handle.name
            try:
                proc = subprocess.run([bash, "-n", path], capture_output=True, text=True)
            finally:
                os.unlink(path)
            checked += 1
            self.assertEqual(proc.returncode, 0, "bash -n failed for step %r: %s" % (step.get("name", index), proc.stderr[:400]))
        self.assertGreaterEqual(checked, 15)


class DeletionManifestTests(unittest.TestCase):
    def test_sample_deletions_manifest_matches_tam05_removed_files(self):
        payload = json.loads(DELETIONS.read_text(encoding="utf-8"))
        self.assertEqual(set(payload["delete"]), EXPECTED_DELETIONS)
        self.assertEqual(len(payload["delete"]), 6)
        self.assertEqual(OVERLAY.load_deletions(str(DELETIONS)), sorted(EXPECTED_DELETIONS, key=payload["delete"].index))

    def test_list_and_object_forms_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            list_file = tmp / "list.json"
            list_file.write_text(json.dumps(["Assets/a.shader", "Assets/a.shader.meta"]), encoding="utf-8")
            self.assertEqual(OVERLAY.load_deletions(str(list_file)), ["Assets/a.shader", "Assets/a.shader.meta"])
            obj_file = tmp / "obj.json"
            obj_file.write_text(json.dumps({"delete": ["Packages/manifest.json"]}), encoding="utf-8")
            self.assertEqual(OVERLAY.load_deletions(str(obj_file)), ["Packages/manifest.json"])
            self.assertEqual(OVERLAY.load_deletions(None), [])

    def test_invalid_deletions_manifests_rejected(self):
        bad_payloads = [
            {"delete": ["Assets/a"], "extra": 1},
            {"remove": ["Assets/a"]},
            {"delete": "Assets/a"},
            [123],
            [""],
            [" Assets/a"],
            ["Assets\\a.shader"],
            ["/Assets/a.shader"],
            ["Assets/../Assets/a.shader"],
            ["Assets//a.shader"],
            ["Assets/./a.shader"],
            ["C:/Assets/a.shader"],
            ["README.md"],
            ["Other/a.txt"],
            ["Assets/a.shader", "Assets/a.shader"],
            ["Assets/a\x00.shader"],
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            for payload in bad_payloads:
                path.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(OVERLAY.OverlayError, msg="payload should fail: %r" % (payload,)):
                    OVERLAY.load_deletions(str(path))
            path.write_text("{not json", encoding="utf-8")
            with self.assertRaises(OVERLAY.OverlayError):
                OVERLAY.load_deletions(str(path))


class ApplyOverlayDeletionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.overlay = make_overlay(self.root / "overlay")
        self.project = make_project(self.root / "project")

    def tearDown(self):
        self.tmp.cleanup()

    def write_deletions(self, payload):
        (self.overlay / "deletions.json").write_text(json.dumps(payload), encoding="utf-8")

    def test_apply_deletes_records_manifest_and_is_idempotent(self):
        self.write_deletions({"delete": [
            "Assets/Shader/Stub.shader",
            "Assets/Shader/Stub.shader.meta",
            "Assets/Shader/Missing.shader",
        ]})
        manifest = self.root / "overlay-manifest.json"
        res = OVERLAY.apply_overlay(str(self.overlay), str(self.project), manifest=str(manifest))
        self.assertEqual(res["files"], 1)  # deletions.json is not copied
        self.assertEqual(res["total_bytes"], (self.overlay / "Assets" / "New.cs").stat().st_size)
        self.assertEqual(res["deletions_requested"], 3)
        self.assertEqual(res["deleted"], 2)
        self.assertEqual(res["already_missing"], 1)
        actions = {d["path"]: d["action"] for d in res["deletions"]}
        self.assertEqual(actions, {
            "Assets/Shader/Stub.shader": "delete",
            "Assets/Shader/Stub.shader.meta": "delete",
            "Assets/Shader/Missing.shader": "already_missing",
        })
        self.assertFalse((self.project / "Assets/Shader/Stub.shader").exists())
        self.assertFalse((self.project / "Assets/Shader/Stub.shader.meta").exists())
        self.assertTrue((self.project / "Assets/Keep.txt").exists())
        self.assertTrue((self.project / "Assets/New.cs").exists())
        saved = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(saved["deleted"], 2)
        self.assertEqual(saved["already_missing"], 1)
        self.assertEqual(saved["files"], 1)

        second = OVERLAY.apply_overlay(str(self.overlay), str(self.project))
        self.assertEqual(second["deleted"], 0)
        self.assertEqual(second["already_missing"], 3)

    def test_dry_run_plans_deletions_without_removing(self):
        self.write_deletions(["Assets/Shader/Stub.shader"])
        res = OVERLAY.apply_overlay(str(self.overlay), str(self.project), dry_run=True)
        self.assertEqual(res["deleted"], 1)
        self.assertTrue((self.project / "Assets/Shader/Stub.shader").exists())
        self.assertFalse((self.project / "Assets/New.cs").exists())

    def test_overlap_between_copy_and_delete_rejected_before_writes(self):
        self.write_deletions(["Assets/New.cs"])
        with self.assertRaises(OVERLAY.OverlayError):
            OVERLAY.apply_overlay(str(self.overlay), str(self.project))
        self.assertFalse((self.project / "Assets/New.cs").exists())
        self.assertTrue((self.project / "Assets/Shader/Stub.shader").exists())

    def test_directory_deletion_target_rejected_before_writes(self):
        self.write_deletions(["Assets/Shader"])
        with self.assertRaises(OVERLAY.OverlayError):
            OVERLAY.apply_overlay(str(self.overlay), str(self.project))
        self.assertTrue((self.project / "Assets/Shader/Stub.shader").exists())
        self.assertFalse((self.project / "Assets/New.cs").exists())

    def test_deletions_json_symlink_or_wrong_type_rejected(self):
        (self.overlay / "deletions.json").mkdir()
        with self.assertRaises(OVERLAY.OverlayError):
            OVERLAY.apply_overlay(str(self.overlay), str(self.project))
        (self.overlay / "deletions.json").rmdir()
        (self.overlay / "deletions.json").write_text("{\"delete\": [\"Assets/Keep.txt\"]}", encoding="utf-8")
        # A normal project file under Assets/ can be deleted when explicitly listed.
        res = OVERLAY.apply_overlay(str(self.overlay), str(self.project))
        self.assertEqual(res["deleted"], 1)
        self.assertFalse((self.project / "Assets/Keep.txt").exists())

    def test_overlay_without_deletions_is_backward_compatible(self):
        res = OVERLAY.apply_overlay(str(self.overlay), str(self.project))
        self.assertEqual(res["files"], 1)
        self.assertEqual(res["deletions_requested"], 0)
        self.assertEqual(res["deleted"], 0)
        self.assertEqual(res["already_missing"], 0)


class EvidenceToolTests(unittest.TestCase):
    def test_scan_log_text_extracts_compile_and_iosbuild_markers(self):
        text = "\n".join([
            "Assets/Scripts/A.cs(10,5): error CS0103: The name 'x' does not exist",
            "Assets/Scripts/B.cs(20,2): error CS1002: ; expected",
            "Scripts have compiler errors.",
            "[iOSBuild] Verified configured iOS PlayerSettings.",
        ])
        scan = EVIDENCE_TOOL.scan_log_text(text)
        self.assertEqual(scan["error_cs_count"], 2)
        self.assertEqual(len(scan["error_cs_samples"]), 2)
        self.assertTrue(scan["iosbuild_verified_player_settings"])
        self.assertFalse(scan["iosbuild_exported_xcode"])
        self.assertIn("error CS", scan["compile_blocked_markers"])

    def test_analyze_extracted_files_summarizes_artifacts(self):
        files = {
            "overlay.log": b"overlay: delete Assets/Shader/x.shader\noverlay OK: files=420 bytes=2810000 deletions=6 already_missing=0\n",
            "unity-import.log": b"[iOSBuild] Verified configured iOS PlayerSettings.\n",
            "project-preflight.json": json.dumps({
                "counts": {
                    "hard_marker_files": 4,
                    "hard_marker_occurrences": 5,
                    "hard_markers": {"Assets/Scripts/A.cs": [{"line": 1}]},
                    "dummy_class_cs": 0,
                    "zero_byte_cs": 0,
                    "dummy_shaders": 2,
                    "missing_cs_meta": [],
                },
                "errors": ["4 C# file(s) contain unrecovered IL markers that cannot compile: Assets/Scripts/A.cs"],
                "warnings": ["2/56 shader(s) are AssetRipper DummyShaderTextExporter stubs"],
            }).encode("utf-8"),
            "overlay-manifest.json": json.dumps({
                "files": 420, "total_bytes": 2810000, "deletions_requested": 6,
                "deleted": 6, "already_missing": 0, "dry_run": False,
            }).encode("utf-8"),
            "verify-overlay.json": json.dumps({
                "ok": True, "checks": [{"name": "a", "ok": True}, {"name": "b", "ok": True}],
                "guid_mode": "reexport_project_guids_preserved",
            }).encode("utf-8"),
        }
        analysis = EVIDENCE_TOOL.analyze_extracted_files(files)
        self.assertTrue(analysis["unity_log_found"])
        self.assertTrue(analysis["unity_log_scan"]["iosbuild_verified_player_settings"])
        self.assertEqual(analysis["preflight"]["hard_marker_files"], 4)
        self.assertEqual(analysis["preflight"]["hard_marker_paths"], ["Assets/Scripts/A.cs"])
        self.assertEqual(analysis["overlay_manifest"]["deleted"], 6)
        self.assertEqual(analysis["verify_overlay"]["passed_checks"], 2)
        self.assertIn("overlay.log", analysis["logs"])


class EvidenceArtifactTests(unittest.TestCase):
    def test_committed_simulation_evidence_meets_acceptance(self):
        path = EVIDENCE / "sim-summary.json"
        self.assertTrue(path.is_file(), "missing evidence/sim-summary.json")
        sim = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(sim["ok"])
        apply_step = sim["steps"]["apply_overlay"]
        self.assertEqual(apply_step["returncode"], 0)
        self.assertEqual(apply_step["deleted"], 6)
        self.assertEqual(apply_step["already_missing"], 0)
        verify = sim["steps"]["verify_overlay"]
        self.assertTrue(verify["ok"])
        self.assertEqual((verify["passed_checks"], verify["total_checks"]), (15, 15))
        preflight = sim["steps"]["preflight"]
        self.assertEqual(preflight["status"], "BLOCKED_KNOWN_4_IL_MARKERS")
        self.assertEqual(preflight["counts"]["hard_marker_files"], 4)
        self.assertEqual(set(preflight["hard_marker_files"]), {
            "Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs",
            "Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs",
            "Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs",
            "Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs",
        })

    def test_committed_workflow_audit_evidence_passes(self):
        path = EVIDENCE / "workflow-invariants-candidate.json"
        self.assertTrue(path.is_file(), "missing evidence/workflow-invariants-candidate.json")
        audit = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(audit["ok"])
        self.assertEqual(audit["failed"], 0)
        self.assertEqual(audit["total"], 11)


if __name__ == "__main__":
    unittest.main(verbosity=2)
