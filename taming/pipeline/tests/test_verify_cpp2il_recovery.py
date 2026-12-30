#!/usr/bin/env python3
"""Self-contained tests for verify_cpp2il_recovery.py (stdlib unittest)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "taming" / "verify_cpp2il_recovery.py"

spec = importlib.util.spec_from_file_location("verify_cpp2il_recovery", SCRIPT)
guard = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(guard)


def make_real_script(index: int) -> str:
    return (
        "using UnityEngine;\n"
        f"public class RecoveredType{index} : MonoBehaviour\n"
        "{\n"
        "    private float TargetAspect = 1.7777778f;\n"
        "    private void Update()\n"
        "    {\n"
        "        float aspect = TargetAspect;\n"
        "        if (aspect > 0f) { transform.localScale = Vector3.one; }\n"
        "    }\n"
        "}\n"
    )


def write_good_fixture(root: Path, *, count: int = 320, log_extra: str = "") -> tuple[Path, Path, Path]:
    scripts = root / "output/taming/ExportedProject/Assets/Scripts"
    scripts.mkdir(parents=True)
    for i in range(count):
        (scripts / f"RecoveredType{i}.cs").write_text(make_real_script(i), encoding="utf-8")
    (scripts / "Letterbox16x9.cs").write_text(make_real_script(9999), encoding="utf-8")

    dll_dir = root / "output/taming/AuxiliaryFiles/GameAssemblies"
    dll_dir.mkdir(parents=True)
    dll = dll_dir / "Assembly-CSharp.dll"
    blob = b"MZ" + b"\0" * 32
    blob += "Method not found @1803F2F90".encode("utf-16le")
    blob += "Unmanaged memory load: [v1 @ rcx+20]".encode("utf-16le")
    dll.write_bytes(blob)

    log = root / "export.log"
    log.write_text(
        "Cpp2IL : Initializing Metadata...\n"
        "Cpp2IL : Finding key function addresses...\n"
        "Cpp2IL : Key function addresses found in 123.4ms\n"
        "Cpp2IL : Cpp2IL.Core assembly: Cpp2IL.Core 1.0.11.0 "
        "informational=1.0.11+9b2ca1a5a29acf20d1ac8581b887f643f64c9c58\n"
        "Cpp2IL : Cpp2IL output format: dll_il_recovery (DLL files with IL Recovery), "
        "scriptContentLevel=Level3\n"
        "Cpp2IL : Cpp2IL method decompile log: warnings=0 errors=0\n"
        "Cpp2IL : Cpp2IL IL recovery diagnostics: assemblies=1 methods=70000 "
        "methods_with_diagnostics=2 methods_with_invalid_body=0 unmanaged_memory_load=1 "
        "method_not_found=1 indirect_call=0 constructor_not_found=0 warnings=0 other=0 total=2\n"
        + log_extra,
        encoding="utf-8",
    )
    return scripts, dll, log


class GuardCliTests(unittest.TestCase):
    def run_guard(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            text=True,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )

    def test_good_1_0_11_export_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_good_fixture(root)
            report_path = root / "report.json"
            proc = self.run_guard(
                "--export-root",
                str(root / "output/taming"),
                "--export-log",
                str(root / "export.log"),
                "--json-out",
                str(report_path),
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["verdict"], "pass")
            self.assertEqual(report["scripts"]["real"], 321)
            self.assertEqual(report["scripts"]["dummy"], 0)
            self.assertEqual(report["log"]["diagnostics_summary"]["total"], 2)
            self.assertEqual(report["dll"]["marker_literals"]["method_not_found"], 1)
            self.assertEqual(report["failures"], [])

    def test_old_1_0_9_style_export_fails_expected_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts, dll, log = write_good_fixture(root)
            # Simulate the run 52746669712 failure modes: 295 Dummy fallback files,
            # only 34 real scripts, static-const bug, and old export.log without
            # KFA/version/diagnostics lines.
            for i in range(33, 320):
                (scripts / f"RecoveredType{i}.cs").unlink()
            for i in range(45):
                (scripts / f"Dummy{i}.cs").write_text("// Dummy class\n", encoding="utf-8")
            for i in range(2):
                (scripts / f"Empty{i}.cs").write_text("", encoding="utf-8")
            (scripts / "Letterbox16x9.cs").write_text(
                "public class Letterbox16x9 { void Boot() { TargetAspect = (float)letterbox16x; } }\n",
                encoding="utf-8",
            )
            log.write_text(
                "Cpp2IL : Initializing Metadata...\n"
                "Export : Decompiling Assembly-CSharp\n"
                "Error decompiling @06000171 Hstatus2Manager.CollectRows\n",
                encoding="utf-8",
            )
            proc = self.run_guard(
                "--scripts-root",
                str(scripts),
                "--assembly",
                str(dll),
                "--export-log",
                str(log),
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("scripts.dummy", proc.stderr)
            self.assertIn("scripts.empty", proc.stderr)
            self.assertIn("scripts.real", proc.stderr)
            self.assertIn("scripts.static_const_field_bug", proc.stderr)
            self.assertIn("log.cpp2il_1_0_11_kfa", proc.stderr)
            self.assertIn("log.cpp2il_diagnostics_summary", proc.stderr)

    def test_missing_export_log_is_usage_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts, dll, _ = write_good_fixture(root)
            proc = self.run_guard(
                "--scripts-root",
                str(scripts),
                "--assembly",
                str(dll),
                "--export-log",
                str(root / "missing.log"),
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("export log does not exist", proc.stderr)

    def test_override_telemetry_can_be_disabled_but_kfa_still_required(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts, dll, log = write_good_fixture(root)
            log.write_text(
                "Cpp2IL : Finding key function addresses...\n"
                "Cpp2IL : Key function addresses found in 10ms\n",
                encoding="utf-8",
            )
            strict = self.run_guard(
                "--scripts-root",
                str(scripts),
                "--assembly",
                str(dll),
                "--export-log",
                str(log),
            )
            self.assertEqual(strict.returncode, 1)
            self.assertIn("log.cpp2il_assembly_version", strict.stderr)

            relaxed = self.run_guard(
                "--scripts-root",
                str(scripts),
                "--assembly",
                str(dll),
                "--export-log",
                str(log),
                "--no-require-override-telemetry",
            )
            self.assertEqual(relaxed.returncode, 0, relaxed.stdout + relaxed.stderr)

    def test_ilspy_error_budget_uses_total_not_sample_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts, dll, log = write_good_fixture(root)
            log.write_text(
                log.read_text(encoding="utf-8")
                + "".join(
                    f"Error decompiling @0600{i:04X} Some.Type.Method\n" for i in range(25)
                ),
                encoding="utf-8",
            )
            proc = self.run_guard(
                "--scripts-root",
                str(scripts),
                "--assembly",
                str(dll),
                "--export-log",
                str(log),
                "--max-ilspy-errors",
                "20",
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("log.ilspy_error_budget", proc.stderr)
            self.assertIn("ILSpy Error decompiling lines=25", proc.stderr)

    def test_dll_marker_scan_detects_utf16_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dll = Path(tmp) / "Assembly-CSharp.dll"
            dll.write_bytes(
                b"\0" * 16
                + "Method not found @1803F2F90".encode("utf-16le")
                + "Indirect call: x".encode("utf-16le")
                + "Constructor not found for: Type: X".encode("utf-16le")
                + "Warning: Method ends with non empty stack".encode("utf-16le")
            )
            counts = guard.scan_dll_markers(dll)
            self.assertEqual(counts["method_not_found"], 1)
            self.assertEqual(counts["indirect_call"], 1)
            self.assertEqual(counts["constructor_not_found"], 1)
            self.assertEqual(counts["warnings"], 1)
            self.assertEqual(counts["unmanaged_memory_load"], 0)

    def test_dll_marker_scan_odd_and_even_alignment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dll = Path(tmp) / "Assembly-CSharp.dll"
            even = b"\0" * 16 + "Method not found @1803F2F90".encode("utf-16le")
            odd = b"\0" * 15 + "Method not found @1803F2F91".encode("utf-16le")
            dll.write_bytes(even + odd)
            counts = guard.scan_dll_markers(dll)
            self.assertEqual(counts["method_not_found"], 2)

    def test_log_parser_extracts_override_telemetry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, _, log = write_good_fixture(root, log_extra="Cpp2IL : Skipping Foo.Bar: DecompilerException\n")
            signals = guard.parse_export_log(log)
            self.assertEqual(signals["kfa_start_count"], 1)
            self.assertEqual(signals["kfa_done_ms"], [123.4])
            self.assertTrue(signals["cpp2il_version_ok"])
            self.assertTrue(signals["cpp2il_commit_ok"])
            self.assertEqual(signals["diagnostics_summary"]["total"], 2)
            self.assertEqual(signals["decompile_log"], {"warnings": 0, "errors": 0})


if __name__ == "__main__":
    unittest.main(verbosity=2)
