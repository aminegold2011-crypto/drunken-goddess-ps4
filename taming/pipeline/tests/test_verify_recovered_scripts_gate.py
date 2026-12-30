#!/usr/bin/env python3
"""Tests for verify_recovered_scripts.py (including agent-7 IL placeholder gate).

Run after applying the tam03 overlay (and the agent-7 placeholder-gate patch):
    python3 taming/pipeline/tests/test_verify_recovered_scripts_gate.py

Or point at a specific guard script:
    TAMING_VERIFY_SCRIPT=/path/to/verify_recovered_scripts.py \
        python3 taming/pipeline/tests/test_verify_recovered_scripts_gate.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DEFAULT_GUARD = (
    Path(__file__).resolve().parents[1] / "scripts" / "taming" / "verify_recovered_scripts.py"
)
GUARD = Path(os.environ.get("TAMING_VERIFY_SCRIPT", DEFAULT_GUARD)).resolve()

KEY_FILES = {
    "Hstatus1Manager.cs": "public class Hstatus1Manager {}\n",
    "Hstatus2Manager.cs": "public class Hstatus2Manager {}\n",
    "DemoShowcase.cs": "public class DemoShowcase {}\n",
    "Letterbox16x9.cs": (
        "public class Letterbox16x9\n{\n"
        "\tprivate const float TargetAspect = 1.7777778f;\n"
        "\tprivate void Boot() { float f = TargetAspect; }\n"
        "}\n"
    ),
    "WRMY/Lobby/ChoiceOverlay.cs": "public class ChoiceOverlay {}\n",
    "WRMY/Lobby/MeasureDatabasePage.cs": "public class MeasureDatabasePage {}\n",
    "WRMY/Lobby/MeasureDetailPage.cs": "public class MeasureDetailPage {}\n",
    "ArinController.cs": "public class ArinController {}\n",
    "DialogueManager.cs": "public class DialogueManager {}\n",
    "PlayerData.cs": "public class PlayerData {}\n",
}


def make_fixture(root: Path, filler: int = 300) -> Path:
    scripts = root / "Assets" / "Scripts"
    asm = scripts / "Assembly-CSharp"
    (asm / "WRMY" / "Lobby").mkdir(parents=True, exist_ok=True)
    for name, body in KEY_FILES.items():
        target = asm / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    for i in range(filler):
        (asm / f"Filler{i:03d}.cs").write_text(f"public class Filler{i:03d} {{}}\n", encoding="utf-8")
    return scripts


def run_guard(scripts_root: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(GUARD), str(scripts_root), *extra],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


class GuardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="taming-guard-test-"))
        self.scripts = make_fixture(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def target(self, name: str) -> Path:
        return self.scripts / "Assembly-CSharp" / name

    def test_guard_script_exists(self) -> None:
        self.assertTrue(GUARD.is_file(), f"guard not found: {GUARD}")

    def test_clean_fixture_passes(self) -> None:
        proc = run_guard(self.scripts)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("VERDICT: PASS", proc.stdout)
        self.assertIn("il_error_placeholder_files=0 il_error_placeholders=0", proc.stdout)

    def test_il_error_placeholder_fails(self) -> None:
        p = self.target("Hstatus2Manager.cs")
        p.write_text(
            "public class Hstatus2Manager\n{\n"
            "\tprivate void CollectRows()\n\t{\n"
            "\t\tvoid obj = /*Error near IL_0012: Stack underflow*/;\n"
            "\t}\n}\n",
            encoding="utf-8",
        )
        proc = run_guard(self.scripts)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("il_error_placeholder_files=1 il_error_placeholders=1", proc.stdout)
        self.assertIn("1 syntax-invalid ILSpy Error placeholders in 1 files (max 0)", proc.stdout)
        self.assertIn("Hstatus2Manager.cs: 1", proc.stdout)

    def test_il_error_placeholder_budget_override(self) -> None:
        p = self.target("WRMY/Lobby/ChoiceOverlay.cs")
        p.write_text(
            "public class ChoiceOverlay { void F() { int x = /*Error near IL_0001: Stack underflow*/; } }\n",
            encoding="utf-8",
        )
        proc = run_guard(self.scripts, "--max-il-error-placeholders", "1")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("VERDICT: PASS", proc.stdout)

    def test_multiple_placeholders_counted(self) -> None:
        p = self.target("DemoShowcase.cs")
        p.write_text(
            "public class DemoShowcase { void F() { void a = /*Error near IL_0001: Stack underflow*/; "
            "int b = /*Error near IL_0002: Stack underflow*/; } }\n",
            encoding="utf-8",
        )
        proc = run_guard(self.scripts)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("il_error_placeholder_files=1 il_error_placeholders=2", proc.stdout)

    def test_dummy_class_fails(self) -> None:
        self.target("ArinController.cs").write_text("// Dummy class\npublic class ArinController {}\n", encoding="utf-8")
        proc = run_guard(self.scripts)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("Dummy class files", proc.stdout)

    def test_empty_file_fails(self) -> None:
        self.target("PlayerData.cs").write_text("", encoding="utf-8")
        proc = run_guard(self.scripts)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("1 empty script files", proc.stdout)

    def test_missing_key_script_fails(self) -> None:
        self.target("DialogueManager.cs").unlink()
        proc = run_guard(self.scripts)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("VERDICT: FAIL", proc.stdout)
        self.assertIn("missing key script: DialogueManager.cs", proc.stdout)

    def test_letterbox_canary_fails(self) -> None:
        self.target("Letterbox16x9.cs").write_text(
            "public class Letterbox16x9\n{\n"
            "\tprivate const float TargetAspect = 1.7777778f;\n"
            "\tprivate void Boot()\n\t{\n"
            "\t\tTargetAspect = (float)letterbox16x;\n"
            "\t\t((Letterbox16x9)TargetAspect).Scan();\n"
            "\t}\n}\n",
            encoding="utf-8",
        )
        proc = run_guard(self.scripts)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("Cpp2IL static-field canary present", proc.stdout)
        self.assertIn("TargetAspect = (float)... x1", proc.stdout)
        self.assertIn("(Letterbox16x9)TargetAspect x1", proc.stdout)

    def test_decompile_error_comment_budget(self) -> None:
        def make_block(count: int) -> str:
            return (
                "public class DialogueManager\n{\n"
                + "".join(
                    f"\t// ILSpy could not decompile this member: Error decompiling @{0x06000000 + i:08X} "
                    f"DialogueManager.M{i}: Index was outside the bounds of the array.\n"
                    for i in range(count)
                )
                + "}\n"
            )

        p = self.target("DialogueManager.cs")
        p.write_text(make_block(11), encoding="utf-8")
        proc = run_guard(self.scripts)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("11 ILSpy per-method decompile errors (max 10)", proc.stdout)
        p.write_text(make_block(10), encoding="utf-8")
        proc = run_guard(self.scripts)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("decompile_errors=10", proc.stdout)


if __name__ == "__main__":
    if not GUARD.is_file():
        sys.exit(f"guard script not found: {GUARD} (set TAMING_VERIFY_SCRIPT)")
    unittest.main(verbosity=2)
