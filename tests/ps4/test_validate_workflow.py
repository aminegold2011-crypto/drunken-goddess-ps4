#!/usr/bin/env python3
"""Regression tests for scripts/ps4/ci/validate-workflow.py fix05 GNM closure gates.

Each test copies the workflow + scripts/ps4 tree to a temporary root, applies
one targeted mutation, and asserts validate-workflow.py fails with the expected
error (or passes on the unmutated baseline). Only text files are copied; no
game content or network access is involved.

Run from the repository root:
    python tests/ps4/test_validate_workflow.py -v
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = Path("scripts/ps4/ci/validate-workflow.py")


class ValidateWorkflowGnmTests(unittest.TestCase):
    def _run_validator(self, mutate=None):
        with tempfile.TemporaryDirectory(prefix="dgps4-valwf-") as td:
            root = Path(td)
            shutil.copytree(REPO_ROOT / ".github", root / ".github")
            shutil.copytree(REPO_ROOT / "scripts" / "ps4", root / "scripts" / "ps4")
            if mutate is not None:
                mutate(root)
            proc = subprocess.run(
                [sys.executable, str(root / VALIDATOR), "--root", str(root)],
                capture_output=True,
                text=True,
            )
            return proc

    def _assert_mutation_fails(self, rel: str, old: str, new: str, needle: str) -> None:
        def mutate(root: Path) -> None:
            target = root / rel
            text = target.read_text(encoding="utf-8")
            self.assertIn(old, text)
            target.write_text(text.replace(old, new), encoding="utf-8")

        proc = self._run_validator(mutate)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        combined = proc.stdout + proc.stderr
        self.assertIn(needle, combined)

    def test_clean_baseline_passes(self) -> None:
        proc = self._run_validator()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("0 error(s)", proc.stdout)

    def test_full_package_requires_gnm_on_env(self) -> None:
        self._assert_mutation_fails(
            ".github/workflows/build-ps4.yml",
            'PS4_RENDER_PS4_GNM: "ON"',
            'PS4_RENDER_PS4_GNM: "OFF"',
            'must set PS4_RENDER_PS4_GNM: "ON"',
        )

    def test_full_package_requires_glslang_install(self) -> None:
        self._assert_mutation_fails(
            ".github/workflows/build-ps4.yml",
            "run: bash scripts/ps4/ci/install-glslang-ci.sh",
            "run: echo skipped glslang",
            "ps4-full-package job does not install pinned glslang",
        )

    def test_full_package_requires_yaml_mako(self) -> None:
        self._assert_mutation_fails(
            ".github/workflows/build-ps4.yml",
            "clang-18 lld-18 binutils ninja-build python3-yaml python3-mako",
            "clang-18 lld-18 binutils ninja-build",
            "does not install python3-yaml/python3-mako",
        )

    def test_builder_requires_gnm_on_default(self) -> None:
        self._assert_mutation_fails(
            "scripts/ps4/ci/build-ps4-full-package.sh",
            'RENDER_GNM="${PS4_RENDER_PS4_GNM:-ON}"',
            'RENDER_GNM="${PS4_RENDER_PS4_GNM:-OFF}"',
            "missing PS4_RENDER_PS4_GNM:-ON",
        )

    def test_builder_requires_gnm_prepare_source(self) -> None:
        self._assert_mutation_fails(
            "scripts/ps4/ci/build-ps4-full-package.sh",
            'source "$SCRIPT_DIR/gnm_prepare.sh"',
            "# source removed",
            'missing source "$SCRIPT_DIR/gnm_prepare.sh"',
        )

    def test_builder_requires_gnm_import_gate(self) -> None:
        self._assert_mutation_fails(
            "scripts/ps4/ci/build-ps4-full-package.sh",
            "sceGnmSubmitAndFlipCommandBuffers",
            "sceGnmRemovedImport",
            "missing sceGnmSubmitAndFlipCommandBuffers",
        )

    def test_builder_requires_failfast_diagnostic_gate(self) -> None:
        self._assert_mutation_fails(
            "scripts/ps4/ci/build-ps4-full-package.sh",
            "PS4 GNM renderer required but this build was configured with",
            "PS4 GNM removed diagnostic",
            "missing PS4 GNM renderer required but this build was configured with",
        )

    def test_reproduce_must_export_render_gnm(self) -> None:
        self._assert_mutation_fails(
            "scripts/ps4/ci/write_reproduce.py",
            "PS4_RENDER_PS4_GNM",
            "PS4_RENDER_REMOVED",
            "missing PS4_RENDER_PS4_GNM",
        )

    def test_builder_must_pass_reproduce_gnm_arg(self) -> None:
        self._assert_mutation_fails(
            "scripts/ps4/ci/build-ps4-full-package.sh",
            "--render-ps4-gnm",
            "--render-removed",
            "missing --render-ps4-gnm",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
