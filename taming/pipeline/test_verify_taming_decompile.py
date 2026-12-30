#!/usr/bin/env python3
"""Unit tests for verify_taming_decompile.py (stdlib unittest, no network).

Optional env vars enable regression tests against real local checkouts:
  TAMING_CI_REPO     CI repo at c0f9f1e (or any commit)
  TAMING_CI_OWNER    CI repo with the tam03 owner overlay applied (ILSpy 11.3)
  TAMING_OLD_SCRIPTS extracted run 52746669712 Scripts directory
  TAMING_OLD_LOG     extracted run 52746669712 export.log

Run:
  python -m unittest discover -s taming/pipeline -p 'test_*.py' -v
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_taming_decompile as v  # noqa: E402


def _env_path(name: str) -> Path | None:
    raw = os.environ.get(name)
    return Path(raw) if raw else None


CI_REPO = _env_path("TAMING_CI_REPO")
CI_OWNER = _env_path("TAMING_CI_OWNER")
OLD_ARTIFACT_SCRIPTS = _env_path("TAMING_OLD_SCRIPTS")
OLD_ARTIFACT_LOG = _env_path("TAMING_OLD_LOG")


def make_fixture(root: Path, total: int, dummy: int, empty: int = 0, il_warn: int = 0,
                 target_aspect: bool = False, drop_key: str | None = None) -> Path:
    return v._write_fixture(root, total, dummy, empty, il_warn, target_aspect, drop_key)


class ScriptAuditTests(unittest.TestCase):
    def test_fixed_fixture_passes_final_and_strict(self):
        with tempfile.TemporaryDirectory() as td:
            scripts = make_fixture(Path(td), total=331, dummy=0)
            out = v.scan_scripts(scripts)
            self.assertTrue(out["final_guard_pass"], out["final_guard_checks"])
            self.assertTrue(out["strict_pass"], out["strict_checks"])
            self.assertTrue(out["c0f9f1e_guard_pass"], out["c0f9f1e_guard_checks"])
            self.assertEqual(out["metrics"]["total_scripts"], 331)
            self.assertEqual(out["metrics"]["real_scripts"], 331)
            self.assertEqual(out["metrics"]["dummy_scripts"], 0)

    def test_dummy10_passes_legacy_thresholds_but_fails_final_guard(self):
        with tempfile.TemporaryDirectory() as td:
            scripts = make_fixture(Path(td), total=331, dummy=10)
            out = v.scan_scripts(scripts)
            self.assertTrue(out["c0f9f1e_guard_pass"], out["c0f9f1e_guard_checks"])
            self.assertFalse(out["final_guard_pass"], out["final_guard_checks"])
            self.assertFalse(out["strict_pass"])
            self.assertEqual(out["metrics"]["dummy_scripts"], 10)

    def test_boundaries_match_guards(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            cases = [
                ("total_299", dict(total=299, dummy=0), "min_total_300", "c0f9f1e"),
                ("real_149", dict(total=331, dummy=0, empty=182), "min_real_150", "c0f9f1e"),
                ("dummy_41", dict(total=331, dummy=41), "max_dummy_40", "c0f9f1e"),
            ]
            for name, kwargs, key, which in cases:
                scripts = make_fixture(base / name, **kwargs)
                out = v.scan_scripts(scripts)
                checks = out["c0f9f1e_guard_checks"] if which == "c0f9f1e" else out["final_guard_checks"]
                self.assertFalse(checks[key], (name, checks))

            # Final guard requirements: zero Dummy, zero empty, all key scripts, no canary.
            for name, kwargs, key in [
                ("dummy1", dict(total=331, dummy=1), "dummy_zero"),
                ("empty1", dict(total=331, dummy=0, empty=1), "empty_zero"),
                ("missing_key", dict(total=331, dummy=0, drop_key="WRMY/Lobby/ChoiceOverlay.cs"), "key_scripts_ok"),
                ("canary", dict(total=331, dummy=0, target_aspect=True), "canary_absent"),
            ]:
                scripts = make_fixture(base / name, **kwargs)
                out = v.scan_scripts(scripts)
                self.assertFalse(out["final_guard_checks"][key], (name, out["final_guard_checks"]))

    def test_il_warnings_fail_strict_only(self):
        with tempfile.TemporaryDirectory() as td:
            scripts = make_fixture(Path(td), total=331, dummy=0, il_warn=3)
            out = v.scan_scripts(scripts)
            self.assertTrue(out["final_guard_pass"], out["final_guard_checks"])
            self.assertFalse(out["strict_pass"], out["strict_checks"])
            self.assertEqual(out["metrics"]["il_warn_files"], 3)

    def test_old_artifact_regression_when_available(self):
        if OLD_ARTIFACT_SCRIPTS is None or not OLD_ARTIFACT_SCRIPTS.is_dir():
            self.skipTest("set TAMING_OLD_SCRIPTS to run old-artifact regression")
        out = v.scan_scripts(OLD_ARTIFACT_SCRIPTS)
        for k, expected in v.OLD_RUN_EXPECTED.items():
            self.assertEqual(out["metrics"][k], expected, k)
        self.assertFalse(out["c0f9f1e_guard_pass"])
        self.assertFalse(out["final_guard_pass"])
        self.assertFalse(out["strict_pass"])
        self.assertEqual(out["metrics"]["total_scripts"], 331)
        self.assertEqual(out["metrics"]["dummy_scripts"], 295)
        self.assertEqual(out["metrics"]["real_scripts"], 34)
        self.assertEqual(out["metrics"]["empty_scripts"], 2)

    def test_old_artifact_log_regression_when_available(self):
        if OLD_ARTIFACT_LOG is None or not OLD_ARTIFACT_LOG.is_file():
            self.skipTest("set TAMING_OLD_LOG to run old-log regression")
        out = v.audit_log(OLD_ARTIFACT_LOG)
        m = out["metrics"]
        self.assertEqual(m["error_decompiling_count"], 2)
        self.assertEqual(m["error_decompiling_occurrences"], 4)
        self.assertEqual(m["aggregate_exception_count"], 1)
        self.assertEqual(m["methods_successfully_decompiled_lines"], 0)
        self.assertEqual(m["key_function_addresses_found_lines"], 0)
        self.assertFalse(out["pass"])
        self.assertIn("@06000171 Hstatus2Manager.CollectRows", out["error_methods"])
        self.assertIn(
            "@060010FF DemoShowcase.<>c__DisplayClass69_0.<NewTextButton>b__0", out["error_methods"]
        )


class GuardTests(unittest.TestCase):
    def test_old_guard_requires_dooutput_line(self):
        # Old guard = `if ! grep -q 'methods successfully decompiled' export.log`; the
        # line is only emitted by Cpp2IL's DoOutput (never called by AssetRipper) and
        # is absent from 1.0.9 and 1.0.11 BuildAssemblies logs.
        self.assertFalse(v.old_guard_passes("Cpp2IL : Initialized Metadata in 900ms\n"))
        self.assertFalse(v.old_guard_passes("Cpp2IL : Finding key function addresses...\n"))
        self.assertTrue(v.old_guard_passes("methods successfully decompiled\n"))

    def test_c0f9f1e_inline_guard_on_synthetic_fixtures(self):
        if CI_REPO is None or not (CI_REPO / ".github/workflows/taming-decompile.yml").is_file():
            self.skipTest("set TAMING_CI_REPO to run inline guard tests")
        wf = CI_REPO / ".github/workflows/taming-decompile.yml"
        with tempfile.TemporaryDirectory() as td:
            good = make_fixture(Path(td) / "good", total=331, dummy=10)
            res = v.run_guard(wf, good)
            self.assertTrue(res["pass"], res)
            self.assertEqual(res["kind"], "heredoc")
            bad = make_fixture(Path(td) / "bad", total=331, dummy=41)
            res_bad = v.run_guard(wf, bad)
            self.assertFalse(res_bad["pass"], res_bad)
            self.assertIn("IL recovery incomplete", res_bad["stderr_tail"])
            target = make_fixture(Path(td) / "target", total=331, dummy=10, target_aspect=True)
            res_t = v.run_guard(wf, target)
            self.assertFalse(res_t["pass"], res_t)
            self.assertIn("mis-resolves static fields", res_t["stderr_tail"])

    def test_c0f9f1e_inline_guard_rejects_old_artifact_when_available(self):
        if CI_REPO is None or not (CI_REPO / ".github/workflows/taming-decompile.yml").is_file():
            self.skipTest("set TAMING_CI_REPO")
        if OLD_ARTIFACT_SCRIPTS is None or not OLD_ARTIFACT_SCRIPTS.is_dir():
            self.skipTest("set TAMING_OLD_SCRIPTS")
        res = v.run_guard(CI_REPO / ".github/workflows/taming-decompile.yml", OLD_ARTIFACT_SCRIPTS)
        self.assertFalse(res["pass"])
        self.assertIn("real=34 dummy=295 empty=2", res["stderr_tail"])

    def test_owner_overlay_guard_on_synthetic_and_old(self):
        if CI_OWNER is None or not (CI_OWNER / ".github/workflows/taming-decompile.yml").is_file():
            self.skipTest("set TAMING_CI_OWNER to the owner-overlay repo checkout")
        wf = CI_OWNER / ".github/workflows/taming-decompile.yml"
        with tempfile.TemporaryDirectory() as td:
            good = make_fixture(Path(td) / "good", total=331, dummy=0)
            res = v.run_guard(wf, good)
            self.assertTrue(res["pass"], res)
            self.assertEqual(res["kind"], "script")
            self.assertIn("VERDICT: PASS", res["stdout_tail"])
            bad = make_fixture(Path(td) / "bad", total=331, dummy=1)
            res_bad = v.run_guard(wf, bad)
            self.assertFalse(res_bad["pass"], res_bad)
            self.assertIn("1 Dummy class files", res_bad["stdout_tail"])
            target = make_fixture(Path(td) / "target", total=331, dummy=0, target_aspect=True)
            res_t = v.run_guard(wf, target)
            self.assertFalse(res_t["pass"], res_t)
            self.assertIn("static-field canary", res_t["stdout_tail"])
            if OLD_ARTIFACT_SCRIPTS is not None and OLD_ARTIFACT_SCRIPTS.is_dir():
                res_old = v.run_guard(wf, OLD_ARTIFACT_SCRIPTS)
                self.assertFalse(res_old["pass"], res_old)
                self.assertIn("VERDICT: FAIL", res_old["stdout_tail"])


class WorkflowTests(unittest.TestCase):
    def _apply_patch_to_copy(self, src: Path, td: Path) -> Path:
        patch = HERE / "taming-decompile-fetch-retry.patch"
        self.assertTrue(patch.is_file())
        copy = td / "ci"
        (copy / ".github/workflows").mkdir(parents=True)
        shutil.copytree(src / "scripts" / "taming", copy / "scripts" / "taming")
        shutil.copy2(src / ".github/workflows/taming-decompile.yml", copy / ".github/workflows/taming-decompile.yml")
        subprocess.run(["git", "init", "-q"], cwd=copy, check=True)
        subprocess.run(["git", "apply", str(patch)], cwd=copy, check=True)
        return copy

    def test_c0f9f1e_structural_checks(self):
        if CI_REPO is None or not (CI_REPO / ".github/workflows/taming-decompile.yml").is_file():
            self.skipTest("set TAMING_CI_REPO")
        out = v.check_workflow(CI_REPO)
        self.assertTrue(out["pass"], {k: v_ for k, v_ in out["checks"].items() if not v_})
        self.assertEqual(out["guard_kind"], "heredoc")
        # c0f9f1e still has the un-retried git fetch / curl (run 52749228736 failure).
        self.assertFalse(out["checks"]["cli_fetch_retry_with_codeload_fallback"])
        self.assertFalse(out["checks"]["upstream_archive_retry_all_errors"])
        out_req = v.check_workflow(CI_REPO, require_fetch_retry=True)
        self.assertFalse(out_req["pass"])

    def test_patched_c0f9f1e_workflow_passes_fetch_retry_check(self):
        if CI_REPO is None or not (CI_REPO / ".github/workflows/taming-decompile.yml").is_file():
            self.skipTest("set TAMING_CI_REPO")
        with tempfile.TemporaryDirectory() as td:
            copy = self._apply_patch_to_copy(CI_REPO, Path(td))
            out = v.check_workflow(copy, require_fetch_retry=True)
            self.assertTrue(out["pass"], {k: v_ for k, v_ in out["checks"].items() if not v_})

    def test_owner_overlay_structural_checks_and_patch(self):
        if CI_OWNER is None or not (CI_OWNER / ".github/workflows/taming-decompile.yml").is_file():
            self.skipTest("set TAMING_CI_OWNER")
        out = v.check_workflow(CI_OWNER, require_overlay=True)
        self.assertTrue(out["pass"], {k: v_ for k, v_ in out["checks"].items() if not v_})
        self.assertEqual(out["guard_kind"], "script")
        self.assertFalse(out["checks"]["cli_fetch_retry_with_codeload_fallback"])
        self.assertFalse(v.check_workflow(CI_OWNER, require_overlay=True, require_fetch_retry=True)["pass"])
        with tempfile.TemporaryDirectory() as td:
            copy = self._apply_patch_to_copy(CI_OWNER, Path(td))
            out_patched = v.check_workflow(copy, require_overlay=True, require_fetch_retry=True)
            self.assertTrue(out_patched["pass"], {k: v_ for k, v_ in out_patched["checks"].items() if not v_})


if __name__ == "__main__":
    unittest.main()
