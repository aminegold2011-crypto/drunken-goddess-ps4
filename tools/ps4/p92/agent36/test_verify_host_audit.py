#!/usr/bin/env python3
"""Unit tests for tools/ps4/p92/agent36/verify_host_audit.py (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_host_audit as vha  # noqa: E402


CTEST_PASS = """
Test project C:/work/build
    Start 1: some.test
1/164 Test #1: some.test ........................   Passed    0.02 sec
163/164 Test #163: dg_ps4_runtime_engine_tests ...   Passed    0.98 sec
164/164 Test #164: dg_ps4_runtime_real_flow_tests    Passed    1.00 sec

100% tests passed, 0 tests failed out of 164

Total Test time (real) =  61.28 sec
"""

CTEST_FAIL = """
    Start 138: gameplay.scoring_ui
138/184 Test #138: gameplay.scoring_ui ...............***Failed    0.40 sec
183/184 Test #183: dg_ps4_app_tests ..................   Passed    0.10 sec

99% tests passed, 1 tests failed out of 184

Total Test time (real) =  37.09 sec
"""


class ParserTests(unittest.TestCase):
    def test_parse_ctest_pass(self) -> None:
        r = vha.parse_ctest(CTEST_PASS)
        self.assertTrue(r["passed"])
        self.assertEqual(r["tests_total"], 164)
        self.assertEqual(r["tests_failed"], 0)
        self.assertEqual(r["percent_passed"], 100)
        self.assertEqual(r["total_time_s"], 61.28)
        self.assertEqual(r["failed_names"], [])

    def test_parse_ctest_fail(self) -> None:
        r = vha.parse_ctest(CTEST_FAIL)
        self.assertFalse(r["passed"])
        self.assertEqual(r["tests_total"], 184)
        self.assertEqual(r["tests_failed"], 1)
        self.assertEqual(r["failed_names"], ["gameplay.scoring_ui"])

    def test_parse_ctest_empty(self) -> None:
        r = vha.parse_ctest("no tests here")
        self.assertFalse(r["passed"])
        self.assertIsNone(r["tests_total"])

    def test_parse_build_steps(self) -> None:
        out = "[1/561] Building CXX object x\n[560/561] Linking CXX executable bin\\a.exe\n"
        r = vha.parse_build_steps(out)
        self.assertEqual(r["steps_done"], 560)
        self.assertEqual(r["steps_total"], 561)
        self.assertEqual(r["failed_marker_count"], 0)
        r2 = vha.parse_build_steps("[1/2] x\nFAILED: foo\nninja: build stopped: subcommand failed.\n")
        self.assertEqual(r2["failed_marker_count"], 2)

    def test_parse_unittest(self) -> None:
        out = "......\n----------------------------------------------------------------------\nRan 17 tests in 0.018s\n\nOK\n"
        r = vha.parse_unittest(out)
        self.assertTrue(r["passed"])
        self.assertEqual(r["tests_run"], 17)
        self.assertEqual(r["duration_s"], 0.018)
        out2 = "Ran 3 tests in 0.1s\n\nFAILED (failures=1, errors=1)\n"
        r2 = vha.parse_unittest(out2)
        self.assertFalse(r2["passed"])
        self.assertEqual(r2["failed_detail"], "failures=1, errors=1")

    def test_summarize_audit_json_entry16_style(self) -> None:
        data = {
            "command": "source",
            "passed": False,
            "checks_passed": 7,
            "checks_total": 10,
            "checks": [
                {"name": "a", "ok": True, "detail": "ok"},
                {"name": "b", "ok": False, "detail": "broken"},
            ],
        }
        s = vha.summarize_audit_json(data)
        self.assertFalse(s["passed"])
        self.assertEqual(s["checks_passed"], 1)
        self.assertEqual(s["checks_total"], 2)
        self.assertEqual(s["failed_checks"], [{"name": "b", "detail": "broken"}])

    def test_summarize_audit_json_verify28_style(self) -> None:
        data = {
            "schema": "dg_p28_verify_v1",
            "command": "source-audit",
            "passed": True,
            "failed_checks": [],
            "checks": [{"name": "x", "ok": True, "detail": "d"}],
        }
        s = vha.summarize_audit_json(data)
        self.assertTrue(s["passed"])
        self.assertEqual(s["checks_passed"], 1)
        self.assertEqual(s["schema"], "dg_p28_verify_v1")

    def test_summarize_audit_json_non_dict(self) -> None:
        s = vha.summarize_audit_json([1, 2])
        self.assertIsNone(s["passed"])
        self.assertEqual(s["checks_total"], 0)

    def test_parse_build_info(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "build-info.txt"
            p.write_text("elf_bytes=10\nelf_sha256=abc\nrender_ps4_gnm=ON\n", encoding="utf-8")
            bi = vha.parse_build_info(p)
            self.assertEqual(bi["elf_sha256"], "abc")
            self.assertEqual(bi["render_ps4_gnm"], "ON")
            self.assertEqual(vha.parse_build_info(Path(td) / "missing.txt"), {})

    def test_write_vcvars_batch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            b = vha.write_vcvars_batch(Path(td), "step.cmd", r"C:\VS\vcvars64.bat", "cmake --version")
            text = b.read_text(encoding="ascii")
            self.assertIn('call "C:\\VS\\vcvars64.bat"', text)
            self.assertIn("cmake --version", text)
            self.assertTrue(text.startswith("@echo off"))
            self.assertIn("exit /b %ERRORLEVEL%", text)


FAKE_AUDIT = """#!/usr/bin/env python3
import argparse, json, sys
from pathlib import Path
p = argparse.ArgumentParser()
p.add_argument('cmd')
p.add_argument('--repo-root'); p.add_argument('--elf'); p.add_argument('--profile')
p.add_argument('--log'); p.add_argument('--out', required=True)
p.add_argument('--strict-script'); p.add_argument('--strict-out')
a = p.parse_args()
checks = [{"name": "fake_" + a.cmd, "ok": True, "detail": "synthetic"}]
Path(a.out).write_text(json.dumps({
    "schema": "fake_v1", "command": a.cmd, "passed": True,
    "checks_passed": 1, "checks_total": 1, "checks": checks, "failed_checks": []
}), encoding="utf-8")
print("ok")
"""

FAKE_UNITTEST = """import unittest
class T(unittest.TestCase):
    def test_ok(self):
        self.assertTrue(True)
if __name__ == '__main__':
    unittest.main()
"""


class EndToEndTests(unittest.TestCase):
    def _make_repo(self, td: Path, audit_ok: bool = True) -> dict[str, Path]:
        repo = td / "repo"
        (repo / "tools" / "ps4" / "p28" / "agent16").mkdir(parents=True)
        repo.mkdir(parents=True, exist_ok=True)
        (repo / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.20)\n", encoding="utf-8")
        script = FAKE_AUDIT
        if not audit_ok:
            script = script.replace('"passed": True', '"passed": False')
        for rel in ("tools/ps4/p28/verify_p28.py", "tools/ps4/p28/agent16/entry_audit.py"):
            (repo / rel).write_text(script, encoding="utf-8")
        for rel in ("tools/ps4/p28/test_verify_p28.py", "tools/ps4/p28/agent16/test_entry_audit.py"):
            (repo / rel).write_text(FAKE_UNITTEST, encoding="utf-8")
        elf = td / "out" / "drunken_goddess.elf"
        elf.parent.mkdir(parents=True)
        elf.write_bytes(b"\x7fELF" + b"fake elf bytes")
        sha = hashlib.sha256(elf.read_bytes()).hexdigest()
        (elf.parent / "build-info.txt").write_text(
            f"elf_bytes={elf.stat().st_size}\nelf_sha256={sha}\nrender_ps4_gnm=ON\n", encoding="utf-8"
        )
        log = td / "telemetry.log"
        log.write_text("STATE ...\n", encoding="utf-8")
        return {"repo": repo, "elf": elf, "log": log, "out": td / "evidence"}

    def test_run_all_gates_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tds:
            td = Path(tds)
            paths = self._make_repo(td)
            out_dir = paths["out"]
            argv = [
                sys.executable, str(Path(__file__).resolve().parent / "verify_host_audit.py"),
                "run", "--repo-root", str(paths["repo"]), "--out-dir", str(out_dir),
                "--label", "synthetic", "--skip-configure", "--skip-build", "--skip-ctest",
                "--elf", str(paths["elf"]), "--telemetry-log", str(paths["log"]),
                "--verify-p91", str(paths["repo"] / "tools" / "ps4" / "p28" / "verify_p28.py"),
            ]
            rec = subprocess.run(argv, capture_output=True, text=True, timeout=180)
            self.assertEqual(rec.returncode, 0, rec.stdout + rec.stderr)
            data = json.loads((out_dir / "host_audit.json").read_text(encoding="utf-8"))
            self.assertTrue(data["overall_pass"], data["failed_gates"])
            self.assertTrue(data["gates"]["source:entry_audit"])
            self.assertTrue(data["gates"]["elf:verify_p28"])
            self.assertTrue(data["gates"]["state:entry_audit"])
            self.assertTrue(data["gates"]["elf_build_info_match"])
            self.assertTrue(data["gates"]["unit:verify_p28_tests"])
            self.assertTrue(data["gates"]["p91_verifier"])
            self.assertEqual(data["artifacts"]["elf"]["bytes"], paths["elf"].stat().st_size)
            self.assertTrue((out_dir / "host_audit.md").is_file())
            md = (out_dir / "host_audit.md").read_text(encoding="utf-8")
            self.assertIn("Overall pass: **True**", md)

    def test_run_gate_failure_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tds:
            td = Path(tds)
            paths = self._make_repo(td, audit_ok=False)
            out_dir = paths["out"]
            argv = [
                sys.executable, str(Path(__file__).resolve().parent / "verify_host_audit.py"),
                "run", "--repo-root", str(paths["repo"]), "--out-dir", str(out_dir),
                "--skip-configure", "--skip-build", "--skip-ctest",
            ]
            rec = subprocess.run(argv, capture_output=True, text=True, timeout=180)
            self.assertEqual(rec.returncode, 2, rec.stdout + rec.stderr)
            data = json.loads((out_dir / "host_audit.json").read_text(encoding="utf-8"))
            self.assertFalse(data["overall_pass"])
            self.assertIn("source:entry_audit", data["failed_gates"])
            # --report-only turns a failing baseline run into exit 0.
            argv.append("--report-only")
            rec2 = subprocess.run(argv, capture_output=True, text=True, timeout=180)
            self.assertEqual(rec2.returncode, 0, rec2.stdout + rec2.stderr)

    def test_build_info_mismatch_fails_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tds:
            td = Path(tds)
            paths = self._make_repo(td)
            (paths["elf"].parent / "build-info.txt").write_text(
                "elf_bytes=1\nelf_sha256=deadbeef\n", encoding="utf-8"
            )
            out_dir = paths["out"]
            argv = [
                sys.executable, str(Path(__file__).resolve().parent / "verify_host_audit.py"),
                "run", "--repo-root", str(paths["repo"]), "--out-dir", str(out_dir),
                "--skip-configure", "--skip-build", "--skip-ctest", "--elf", str(paths["elf"]),
            ]
            rec = subprocess.run(argv, capture_output=True, text=True, timeout=180)
            self.assertEqual(rec.returncode, 2)
            data = json.loads((out_dir / "host_audit.json").read_text(encoding="utf-8"))
            self.assertIn("elf_build_info_match", data["failed_gates"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
