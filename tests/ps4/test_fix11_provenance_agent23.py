#!/usr/bin/env python3
"""fix11 helper tests (agent-23): portable provenance + host-path-free eboot.

Covers the release-provenance guarantees on the merged fix11 branch:
* ``scripts/ps4/ci/write_reproduce.py`` resolves in-checkout inputs (reference
  dir, shader dir, prepared-movies manifest, extra files) via ``$REPO_ROOT``
  so replay works from any checkout path; declared-lock builds emit no
  build-host paths; non-repo extra/shader inputs stay caller-overridable
  defaults (documented residual outside declared-lock mode);
* ``scripts/ps4/ci/build-ps4-full-package.sh`` runs ``create-fself`` from the
  output directory with a bare relative ``-in=drunken_goddess.elf`` so the
  fSELF metadata never embeds a build-host path;
* ``build-info.txt`` emits ``pkg_report_sha256`` as the SHA-256 of
  ``package-report.json`` instead of duplicating the PKG SHA-256.

Run: python -m unittest tests.ps4.test_fix11_provenance_agent23 -v
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_PS4_CI = REPO_ROOT / "scripts" / "ps4" / "ci"
if str(SCRIPTS_PS4_CI) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_PS4_CI))

import write_reproduce as wr  # noqa: E402

BASH = shutil.which("bash")
BUILD_SCRIPT = REPO_ROOT / "scripts" / "ps4" / "ci" / "build-ps4-full-package.sh"

STUB_BUILD_SCRIPT = """#!/usr/bin/env bash
set -euo pipefail
mkdir -p "$PS4_OUT_DIR"
if [[ -z "${PS4_EXTRA_FILES+x}" ]]; then
    printf '%s' '<unset>' > "$PS4_OUT_DIR/stub-extra-files.txt"
else
    printf '%s' "$PS4_EXTRA_FILES" > "$PS4_OUT_DIR/stub-extra-files.txt"
fi
{
    echo "THE_REPO_ROOT=${DG_REPO_ROOT:-}"
    echo "PS4_EXTRA_FILE_LIST=${PS4_EXTRA_FILE_LIST-<unset>}"
    echo "PS4_SHADER_DIR=${PS4_SHADER_DIR-<unset>}"
    echo "PS4_PREPARED_MOVIES_MANIFEST=${PS4_PREPARED_MOVIES_MANIFEST-<unset>}"
    echo "PS4_REFERENCE_DIR=${PS4_REFERENCE_DIR-<unset>}"
    echo "OO_PS4_TOOLCHAIN=${OO_PS4_TOOLCHAIN-<unset>}"
    echo "PYTHON=${PYTHON-<unset>}"
} > "$PS4_OUT_DIR/stub-env.txt"
"""


def _write_report(path: Path) -> None:
    path.write_text(
        '{"schema":"dg.ps4-package-report/1","status":"ok","dry_run":false,'
        '"bundle":{"manifest":{"build_id":"fixture","sha256":"' + "a" * 64 + '"},'
        '"counts":{"packs":1,"entries":2,"loose_entries":0},'
        '"totals":{"total_bytes":10},"reference":{"reference_verified":true,'
        '"reference_kind":"versioned-reference-json","reference_label":"x"}},'
        '"app":{"fself":"created-from-elf","eboot":{"sha256":"' + "b" * 64 + '"}},'
        '"package":{"name":"x.pkg","bytes":1,"sha256":"' + "c" * 64 + '"},'
        '"staging":{"extra_asset_file_count":0,"extra_asset_total_bytes":0}}\n',
        encoding="utf-8",
    )


class WriteReproducePortabilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="dg-fix11-a23-")
        self.tmp = Path(self._tmp.name)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        build = self.repo / "scripts" / "ps4" / "ci" / "build-ps4-full-package.sh"
        build.parent.mkdir(parents=True, exist_ok=True)
        build.write_text(STUB_BUILD_SCRIPT, encoding="utf-8", newline="\n")
        build.chmod(build.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        self.report = self.tmp / "package-report.json"
        _write_report(self.report)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _args(self, out: Path, *extra: str):
        return wr.build_parser().parse_args(
            [
                "--out",
                str(out),
                "--repo-root",
                str(self.repo),
                "--repo-commit",
                "abc123",
                "--mode",
                "full",
                "--dry-run",
                "0",
                "--content-id",
                "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                "--title-id",
                "DGOD00001",
                "--title",
                "Drunken Goddess Reflux",
                "--version",
                "1.00",
                "--toolchain",
                "/opt/author-host/openorbis",
                "--toolchain-version",
                "v0.5.4",
                "--toolchain-sha256",
                "3c7cd5bb",
                "--python",
                "/opt/author-host/python3",
                "--bundle-dir",
                "/data/author-host/bundle_v2",
                "--reference-dir",
                str(self.repo / "analysis" / "bundle_v2"),
                "--build-report",
                str(self.report),
                "--generated-utc",
                "2027-01-01T00:00:00Z",
                *extra,
            ]
        )

    def _executed_lines(self, text: str) -> str:
        return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))

    def _run_script(self, script: Path, extra_env: dict[str, str] | None = None):
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            not in (
                "PS4_EXTRA_FILES",
                "PS4_EXTRA_FILE_LIST",
                "PS4_SHADER_DIR",
                "PS4_PREPARED_MOVIES_MANIFEST",
                "PS4_REFERENCE_DIR",
                "PS4_BUNDLE_DIR",
                "DG_REPO_ROOT",
                "OO_PS4_TOOLCHAIN",
                "OPENORBIS_ROOT",
                "PYTHON",
            )
        }
        env["DG_REPO_ROOT"] = str(self.repo)
        env["PYTHON"] = sys.executable
        env["PS4_BUNDLE_DIR"] = "/replay/bundle"
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            [BASH, str(script)],
            cwd=str(self.tmp),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def _read_env(self) -> dict[str, str]:
        dump = self.tmp / "artifacts-reproduce" / "stub-env.txt"
        self.assertTrue(dump.is_file(), "generated reproduce.sh did not invoke the build script")
        out = {}
        for line in dump.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            out[key] = value
        return out

    def _read_extra_files(self) -> str:
        path = self.tmp / "artifacts-reproduce" / "stub-extra-files.txt"
        self.assertTrue(path.is_file(), "generated reproduce.sh did not invoke the build script")
        return path.read_text(encoding="utf-8")

    def test_in_checkout_inputs_are_repo_relative_and_extras_expand(self) -> None:
        out = self.tmp / "reproduce.sh"
        args = self._args(
            out,
            "--reference-dir",
            str(self.repo / "analysis" / "bundle_v2"),
            "--shader-dir",
            str(self.repo / "build" / "shaders"),
            "--prepared-movies-manifest",
            str(self.repo / "analysis" / "video" / "prepared_movies_manifest.json"),
            "--extra-file",
            str(self.repo / "data" / "a.bin"),
            "analysis/a.bin",
            "--extra-file",
            str(self.repo / "analysis" / "b.txt"),
            "analysis/b.txt",
        )
        wr.write_reproduce(args)
        text = out.read_text(encoding="utf-8")
        self.assertIn('REPO_ROOT="${DG_REPO_ROOT:-$PWD}"', text)
        self.assertIn(
            'export PS4_REFERENCE_DIR="${PS4_REFERENCE_DIR:-$REPO_ROOT/analysis/bundle_v2}"', text
        )
        self.assertIn('export PS4_SHADER_DIR="${PS4_SHADER_DIR:-$REPO_ROOT/build/shaders}"', text)
        self.assertIn(
            'export PS4_PREPARED_MOVIES_MANIFEST="${PS4_PREPARED_MOVIES_MANIFEST:-$REPO_ROOT/analysis/video/prepared_movies_manifest.json}"',
            text,
        )
        self.assertIn('export PS4_EXTRA_FILES="$REPO_ROOT/data/a.bin"$', text)
        executed = self._executed_lines(text)
        for host_token in (
            str(self.repo),
            str(self.repo).replace("\\", "/"),
            "/opt/author-host",
            "/data/author-host",
        ):
            self.assertNotIn(host_token, executed)
        # Full-mode build-host inputs are never emitted even in comments.
        self.assertNotIn("/data/author-host", text)
        self.assertNotIn("toolchain_at_build", text)
        self.assertNotIn("python_at_build", text)
        if not BASH:
            self.skipTest("bash not available")
        proc = self._run_script(out)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        env = self._read_env()
        # $REPO_ROOT preserves the checkout spelling; the appended relative
        # parts always use POSIX '/' separators and expand correctly in bash.
        self.assertEqual(env["PS4_SHADER_DIR"], f"{self.repo}/build/shaders")
        self.assertEqual(
            env["PS4_PREPARED_MOVIES_MANIFEST"],
            f"{self.repo}/analysis/video/prepared_movies_manifest.json",
        )
        self.assertEqual(env["PS4_REFERENCE_DIR"], f"{self.repo}/analysis/bundle_v2")
        self.assertEqual(env["OO_PS4_TOOLCHAIN"], "/opt/pacbrew/ps4/openorbis")
        self.assertEqual(env["PYTHON"], sys.executable)
        self.assertEqual(
            self._read_extra_files(),
            f"{self.repo}/data/a.bin\tanalysis/a.bin\n"
            f"{self.repo}/analysis/b.txt\tanalysis/b.txt\n",
        )

    def test_external_inputs_are_caller_overridable_defaults(self) -> None:
        # Non-repo shader/prepared/extras are outside declared-lock mode and
        # remain caller-overridable defaults (documented residual; declared
        # lock builds never pass them and emit zero host-path tokens).
        out = self.tmp / "reproduce-ext.sh"
        args = self._args(
            out,
            "--shader-dir",
            "/data/author-host/shaders",
            "--prepared-movies-manifest",
            "/data/author-host/manifest.json",
            "--extra-file",
            "/data/author-host/runtime_inputs/movie_00.mp4",
            "movies/movie_00.mp4",
            "--extra-file",
            "/data/author-host/runtime_inputs/font_00.r8",
            "analysis/fonts/atlas/font_atlas_000.r8",
        )
        wr.write_reproduce(args)
        text = out.read_text(encoding="utf-8")
        self.assertIn(
            'export PS4_SHADER_DIR="${PS4_SHADER_DIR:-/data/author-host/shaders}"', text
        )
        self.assertIn(
            'export PS4_PREPARED_MOVIES_MANIFEST="${PS4_PREPARED_MOVIES_MANIFEST:-/data/author-host/manifest.json}"',
            text,
        )
        self.assertIn(
            "PS4_EXTRA_FILES=$'/data/author-host/runtime_inputs/movie_00.mp4\\tmovies/movie_00.mp4\\n"
            "/data/author-host/runtime_inputs/font_00.r8\\tanalysis/fonts/atlas/font_atlas_000.r8\\n'",
            text,
        )
        self.assertNotIn("PS4_EXTRA_FILES+=", text)
        if not BASH:
            self.skipTest("bash not available")
        override = (
            "/replay/shader/movie_00.mp4\tmovies/movie_00.mp4\n"
            "/replay/shader/font_00.r8\tanalysis/fonts/atlas/font_atlas_000.r8\n"
        )
        ok = self._run_script(
            out,
            {
                "PS4_SHADER_DIR": "/replay/shaders",
                "PS4_PREPARED_MOVIES_MANIFEST": "/replay/manifest.json",
                "PS4_EXTRA_FILES": override,
            },
        )
        self.assertEqual(ok.returncode, 0, ok.stderr + ok.stdout)
        env = self._read_env()
        self.assertEqual(env["PS4_SHADER_DIR"], "/replay/shaders")
        self.assertEqual(env["PS4_PREPARED_MOVIES_MANIFEST"], "/replay/manifest.json")
        self.assertEqual(self._read_extra_files(), override)

    def test_mixed_extras_rewrite_in_repo_hosts_and_keep_external(self) -> None:
        out = self.tmp / "reproduce-mixed.sh"
        args = self._args(
            out,
            "--extra-file",
            str(self.repo / "analysis" / "a.txt"),
            "analysis/a.txt",
            "--extra-file",
            "/data/author-host/movie_00.mp4",
            "movies/movie_00.mp4",
        )
        wr.write_reproduce(args)
        text = out.read_text(encoding="utf-8")
        executed = self._executed_lines(text)
        self.assertNotIn(str(self.repo), executed)
        self.assertNotIn("PS4_EXTRA_FILES+=", executed)
        self.assertIn(
            'export PS4_EXTRA_FILES="$REPO_ROOT/analysis/a.txt"$\'\\tanalysis/a.txt\\n\''
            "$'/data/author-host/movie_00.mp4\\tmovies/movie_00.mp4\\n'",
            text,
        )
        if not BASH:
            self.skipTest("bash not available")
        # Relocate the checkout: the rewritten host must follow DG_REPO_ROOT.
        other = self.tmp / "relocated"
        (other / "scripts" / "ps4" / "ci").mkdir(parents=True)
        shutil.copyfile(
            self.repo / "scripts" / "ps4" / "ci" / "build-ps4-full-package.sh",
            other / "scripts" / "ps4" / "ci" / "build-ps4-full-package.sh",
        )
        proc = self._run_script(out, {"DG_REPO_ROOT": str(other)})
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertEqual(
            self._read_extra_files(),
            f"{other}/analysis/a.txt\tanalysis/a.txt\n"
            "/data/author-host/movie_00.mp4\tmovies/movie_00.mp4\n",
        )

    def test_repo_relative_only_extras_need_no_env(self) -> None:
        out = self.tmp / "reproduce-repoext.sh"
        args = self._args(
            out,
            "--extra-file",
            str(self.repo / "data" / "a.bin"),
            "data/a.bin",
        )
        wr.write_reproduce(args)
        text = out.read_text(encoding="utf-8")
        self.assertIn(
            'export PS4_EXTRA_FILES="$REPO_ROOT/data/a.bin"$\'\\tdata/a.bin\\n\'', text
        )
        self.assertNotIn(str(self.repo), text)
        if not BASH:
            self.skipTest("bash not available")
        proc = self._run_script(out)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self._read_env()
        self.assertEqual(self._read_extra_files(), f"{self.repo}/data/a.bin\tdata/a.bin\n")


class BuildScriptFix11Tests(unittest.TestCase):
    def test_static_create_fself_relative_in_and_report_hash(self) -> None:
        text = BUILD_SCRIPT.read_text(encoding="utf-8")
        # create-fself runs from the output dir with a bare relative -in
        # argument so build-host paths never enter the fSELF metadata.
        self.assertIn('cd "$OUT_DIR"', text)
        self.assertIn('"-in=drunken_goddess.elf"', text)
        self.assertIn('"-out=drunken_goddess.oelf"', text)
        self.assertIn('"-eboot=drunken_goddess.eboot.bin"', text)
        self.assertNotIn('"-in=$(native "$APP_ELF")"', text)
        self.assertNotIn('-in="$APP_ELF"', text)
        # pkg_report_sha256 = sha256(package-report.json), not package.sha256.
        self.assertIn(
            "printf 'pkg_report_sha256=%s\\n' \"$(sha256_of \"$OUT_DIR/package-report.json\")\"",
            text,
        )
        self.assertNotIn('pkg_report_sha256=%s\\n\' "$PKG_SHA', text)

    def test_build_script_bash_syntax(self) -> None:
        if not BASH:
            self.skipTest("bash not available")
        proc = subprocess.run(
            [BASH, "-n", str(BUILD_SCRIPT)], capture_output=True, text=True, encoding="utf-8"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_create_fself_relative_in_is_path_free_when_available(self) -> None:
        """Real OpenOrbis create-fself regression (opt-in via env).

        Set DG_TEST_OPENORBIS_TOOLCHAIN=<.../PS4Toolchain> and
        DG_TEST_PS4_ELF=<built ELF> (canonical 5ad3c14a ELF a1b86d9f... ideally).
        Verifies the literal -in argument is the only thing that leaks into
        eboot/oelf: relative -in=drunken_goddess.elf -> path-free 438d8177 /
        a4e1caf3 for the canonical ELF.
        """
        toolchain = os.environ.get("DG_TEST_OPENORBIS_TOOLCHAIN")
        elf_src = os.environ.get("DG_TEST_PS4_ELF")
        if not toolchain or not elf_src:
            self.skipTest("DG_TEST_OPENORBIS_TOOLCHAIN/DG_TEST_PS4_ELF not set")
        if sys.platform.startswith("win"):
            create_fself = Path(toolchain) / "bin" / "windows" / "create-fself.exe"
        elif sys.platform == "darwin":
            create_fself = Path(toolchain) / "bin" / "macos" / "create-fself-macos"
        else:
            create_fself = Path(toolchain) / "bin" / "linux" / "create-fself"
        if not create_fself.is_file() or not Path(elf_src).is_file():
            self.skipTest("create-fself or test ELF not found")
        import hashlib

        with tempfile.TemporaryDirectory(prefix="dg-fix11-fself-") as td:
            tmp = Path(td)
            shutil.copyfile(elf_src, tmp / "drunken_goddess.elf")
            env = dict(os.environ)
            env["OO_PS4_TOOLCHAIN"] = str(toolchain)
            proc = subprocess.run(
                [
                    str(create_fself),
                    "-in=drunken_goddess.elf",
                    "-out=drunken_goddess.oelf",
                    "-eboot=drunken_goddess.eboot.bin",
                    "--paid",
                    "0x3800000000000011",
                ],
                cwd=str(tmp),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            eboot = (tmp / "drunken_goddess.eboot.bin").read_bytes()
            oelf = (tmp / "drunken_goddess.oelf").read_bytes()
            self.assertEqual(eboot[:4].hex(), "4f153d1d")
            self.assertEqual(oelf[:4].hex(), "7f454c46")
            for blob in (eboot, oelf):
                self.assertIn(b"drunken_goddess.elf", blob)
                for token in (b"C:/", b"C:\\", b"/c/", b"dgps4-a", b"/Users/", b"\\Users\\"):
                    self.assertNotIn(token, blob)
            elf_sha = hashlib.sha256(Path(elf_src).read_bytes()).hexdigest()
            if elf_sha == "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7":
                self.assertEqual(len(eboot), 6904208)
                self.assertEqual(
                    hashlib.sha256(eboot).hexdigest(),
                    "438d8177371f31b20999a993441f80e4d8367d48a06a05ad7ca3b5f91a5c508b",
                )
                self.assertEqual(len(oelf), 8797288)
                self.assertEqual(
                    hashlib.sha256(oelf).hexdigest(),
                    "a4e1caf39470541f4ad2afd1c8fc53fd78064fff7f26b0a27ed0d9890de69ad6",
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
