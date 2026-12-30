#!/usr/bin/env python3
"""Unit tests for tools/ps4/p92/verify_ci_integration.py (stdlib unittest).

Run from the repository root:
    python -m unittest tools/ps4/p92/test_verify_ci_integration.py -v
or:
    python tools/ps4/p92/test_verify_ci_integration.py
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import verify_ci_integration as vci  # noqa: E402

PKG_NAME = vci.PKG_NAME
STATES = (
    "boot",
    "title",
    "menu",
    "bar",
    "search",
    "result",
    "pause",
    "settings",
    "save_load",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write(path: Path, data: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
    else:
        path.write_text(data, encoding="utf-8")


class RepoFixture:
    """Minimal repository tree exercising every static check."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.build_static()

    def build_static(self) -> None:
        root = self.root
        jobs = []
        for job_name, script in (
            ("ps4-runtime", "build-ps4-runtime.sh"),
            ("ps4-gnm", "build-ps4-gnm.sh"),
            ("ps4-full-package", "build-ps4-full-package.sh"),
        ):
            jobs.append(
                f"  {job_name}:\n"
                "    runs-on: ubuntu-latest\n"
                "    steps:\n"
                "      - run: sudo apt-get install -y clang-18 lld-18 python3-yaml python3-mako\n"
                f"      - run: bash scripts/ps4/ci/{script}\n"
                "      - run: bash scripts/ps4/ci/install-glslang-ci.sh\n"
            )
        workflow = (
            "name: build-ps4\n"
            "on:\n"
            "  workflow_dispatch:\n"
            "  pull_request:\n"
            "  push:\n"
            "env:\n"
            '  OPENORBIS_VERSION: "v0.5.4"\n'
            '  GLSLANG_VERSION: "16.7.0"\n'
            '  GLSLANG_SHA256: "d0b5b4e5c49555481787cbe609dc1852e5b3c2c077d2ff2c1c1286f2d8697b9c"\n'
            "jobs:\n" + "".join(jobs)
        )
        write(root / ".github/workflows/build-ps4.yml", workflow)
        write(
            root / "scripts/ps4/ci/build-ps4-runtime.sh",
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            'RENDER_GNM="${PS4_RENDER_PS4_GNM:-ON}"\n'
            "# gnm_prepare.sh prepare_gnm_toolchain -DDG_RENDER_PS4_GNM=$RENDER_GNM\n"
            "# sceGnmSubmitAndFlipCommandBuffers /app0/assets/shaders\n"
            "# render_ps4_gnm= gnm_backend= shader_sb_count= pkg_validate_ok_checks= SHA256SUMS.txt\n"
            "echo runtime-ok\n",
        )
        write(
            root / "scripts/ps4/ci/gnm_prepare.sh",
            "#!/usr/bin/env bash\n"
            "# scripts/ps4/opengnm/build_psbc.py src/render/ps4/scripts/compile_shaders.py\n"
            "# --require-psbc scripts/ps4/opengnm/validate_sb.py --manifest\n"
            "# scripts/ps4/opengnm/build_opengnm_ps4.py /app0/assets/shaders\n"
            "echo prepare-ok\n",
        )
        write(
            root / "scripts/ps4/ci/validate-workflow.py",
            "#!/usr/bin/env python3\n"
            "# GNM_PREPARE_REL PS4_RENDER_PS4_GNM:-ON install-glslang-ci.sh python3-yaml python3-mako\n"
            "import argparse\n"
            "parser = argparse.ArgumentParser()\n"
            "parser.add_argument('--root')\n"
            "parser.parse_args()\n"
            "print('validate-workflow: OK')\n",
        )
        for name, token in (
            ("src/ps4_app/runtime_engine.h", "RuntimeEngine"),
            ("src/ps4_app/runtime_engine.cpp", "RuntimeEngine"),
            ("src/ps4_app/runtime_state_telemetry.h", "RuntimeStateTelemetry"),
            ("src/ps4_app/runtime_state_telemetry.cpp", "RuntimeStateTelemetry"),
            ("src/ps4_app/replay_runtime_input.hpp", "RuntimeInput"),
            ("src/ps4_app/replay_runtime_input.cpp", "RuntimeInput"),
            ("tests/ps4_app/test_runtime_engine.cpp", "RuntimeEngine"),
            ("tests/ps4_app/test_runtime_real_flow.cpp", "RuntimeEngine"),
            ("src/render/ps4/gnm_scene3d.h", "GnmScene3d"),
            ("src/render/ps4/gnm_scene3d.cpp", "GnmScene3d"),
            ("src/render/ps4/gnm_scene3d_ps4.h", "GnmScene3dPs4"),
            ("src/render/ps4/gnm_scene3d_ps4.cpp", "GnmScene3dPs4"),
            ("src/render/ps4/shaders/dg_scene3d.vert.glsl", "#version 450"),
            ("src/render/ps4/shaders/dg_scene3d.frag.glsl", "#version 450"),
            ("src/render/ps4/scripts/compile_shaders.py", "dg_scene3d.vert dg_scene3d.frag"),
        ):
            write(root / name, f"// {token}\n" if name.endswith((".h", ".cpp")) else f"{token}\n")
        write(
            root / "src/ps4_app/CMakeLists.txt",
            "add_library(dg_ps4_app STATIC\n"
            "  runtime_facade.cpp\n"
            "  runtime_engine.cpp\n"
            "  runtime_state_telemetry.cpp\n"
            "  replay_runtime_input.cpp\n"
            ")\n",
        )
        write(
            root / "tests/ps4_app/CMakeLists.txt",
            "add_executable(dg_ps4_runtime_engine_tests test_runtime_engine.cpp)\n"
            "add_executable(dg_ps4_runtime_real_flow_tests test_runtime_real_flow.cpp)\n",
        )

    def add_p91(self) -> None:
        root = self.root
        states_sentence = ", ".join(STATES)
        doc = (
            "# PS4 runtime entry v2\n\n"
            "This document covers the ps4_entry wiring, runtime_engine flow, GNM "
            "render path, build and test commands. States: " + states_sentence + ".\n\n"
            "Hardware/console status: PENDING.\n\n"
            + ("Filler paragraph describing the real runtime flow and telemetry.\n" * 30)
        )
        write(root / "docs/ps4/runtime_entry_v2.md", doc)
        write(
            root / "src/ps4_app/ps4_entry.cpp",
            "// RuntimeEngine wiring\n"
            "int main() {\n"
            "  RuntimeEngine engine;\n"
            "  engine.attachTelemetry(nullptr);\n"
            "  engine.tick(0.016f);\n"
            "  engine.finishStateTelemetry();\n"
            "  overlay();\n"
            "  return 0;\n"
            "}\n",
        )
        write(
            root / "src/ps4_app/ps4_runtime_ports.cpp",
            "// fail-fast ports, no fallback text and no black-frame shell\n"
            "void beginFrame() {}\n",
        )


class ArtifactFixture:
    """Synthetic GNM-ON artifact bundle matching build-ps4-runtime.sh."""

    def __init__(self, root: Path, repo_root: Path) -> None:
        self.root = root
        self.repo_root = repo_root
        self.build()

    def build(self) -> None:
        root = self.root
        root.mkdir(parents=True, exist_ok=True)
        elf_header = (
            b"\x7fELF\x02\x01\x01" + bytes(9)
            + struct.pack("<HHIQ", 3, 62, 1, 0x1000)
        )
        assert len(elf_header) == 32
        markers = b" clear.frag.sb dg_2d.vert.sb dg_2d.frag.sb sceGnmSubmitAndFlipCommandBuffers "
        elf = elf_header + bytes(1_000_000) + markers
        write(root / "drunken_goddess.elf", elf)
        write(root / "drunken_goddess.oelf", b"\x7fELF" + bytes(200))
        write(root / "drunken_goddess.eboot.bin", b"\x4f\x15\x3d\x1d" + bytes(200))
        write(root / PKG_NAME, b"\x7fCNT" + bytes(500))

        shader_names = sorted(vci.REQUIRED_SHADER_NAMES)
        entries = []
        for name in shader_names:
            data = "sb:" .encode() + name.encode()
            write(root / "app0/assets/shaders" / name, data)
            entries.append(
                {"file": name, "size": len(data), "sha256": sha256_bytes(data)}
            )
        manifest = {"schema": 1, "target": "base", "shaders": entries}
        write(root / "shader-manifest.json", json.dumps(manifest, indent=2) + "\n")

        write(
            root / "build-info.txt",
            "\n".join(
                [
                    "compiler=clang version 20.1.8",
                    "linker=LLD 20.1.8 (compatible with GNU linkers)",
                    "cmake=cmake version 3.31.6",
                    "render_ps4_gnm=ON",
                    "gnm_backend=opengnm",
                    "psbc_bytes=123",
                    "psbc_sha256=" + "a" * 64,
                    "libopengnm_bytes=456",
                    "libopengnm_sha256=" + "b" * 64,
                    "shader_sb_count=7",
                    "elf_bytes=" + str(len(elf)),
                    "oelf_bytes=" + str((root / "drunken_goddess.oelf").stat().st_size),
                    "eboot_bytes=" + str((root / "drunken_goddess.eboot.bin").stat().st_size),
                    "pkg_bytes=" + str((root / PKG_NAME).stat().st_size),
                    "pkg_validate_ok_checks=28",
                    "packaging=ok",
                ]
            )
            + "\n",
        )
        write(root / "drunken_goddess.readelf-header.txt", "ELF64\n  Type: DYN\n  Machine: X86-64\n")
        write(
            root / "drunken_goddess.imports.txt",
            "== dynamic ==\n"
            "Shared library: [libkernel.so]\n"
            "Shared library: [libSceGnmDriver.so]\n"
            "Shared library: [libSceVideoOut.so]\n"
            "== undefined symbols ==\n"
            "sceGnmSubmitAndFlipCommandBuffers\n",
        )
        write(root / "drunken_goddess.pkg-build.txt", "".join(f"[OK] check {i}\n" for i in range(28)))
        write(root / "psbc-build-info.txt", "psbc=ok\n")
        write(root / "opengnm-ps4-build-info.txt", "opengnm=ok\n")
        listed = [
            "drunken_goddess.elf",
            "drunken_goddess.oelf",
            "drunken_goddess.eboot.bin",
            PKG_NAME,
            "build-info.txt",
            "shader-manifest.json",
            "drunken_goddess.pkg-build.txt",
            "drunken_goddess.readelf-header.txt",
            "drunken_goddess.imports.txt",
            "psbc-build-info.txt",
            "opengnm-ps4-build-info.txt",
        ]
        sums = []
        for rel in listed:
            sums.append(f"{vci.sha256_file(root / rel)} *{rel}")
        for name in shader_names:
            rel = f"app0/assets/shaders/{name}"
            sums.append(f"{vci.sha256_file(root / rel)} *{rel}")
        write(root / "SHA256SUMS.txt", "\n".join(sums) + "\n")

        self.gnm_log = root.parent / "gnm-build.log"
        write(
            self.gnm_log,
            "[ps4-runtime] GNM renderer enabled (DG_RENDER_PS4_GNM=ON)\n"
            "[ps4-runtime] GNM prerequisites ready\n"
            "[ps4-runtime] runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)\n",
        )
        self.host_log = root.parent / "host-ctest.log"
        write(self.host_log, "100% tests passed, 0 tests failed out of 164\n")

    def audits(self, out_dir: Path, source=(True, 10, 10), elf=(True, 7, 7), state=(True, 5, 5)):
        paths = {}
        for cmd, spec in (("source", source), ("elf", elf), ("state", state)):
            passed, ok_count, total = spec
            data = {
                "command": cmd,
                "passed": passed,
                "checks_passed": ok_count,
                "checks_total": total,
                "checks": [
                    {"name": f"c{i}", "ok": (i < ok_count)}
                    for i in range(total)
                ],
            }
            path = out_dir / f"{cmd}_audit.json"
            write(path, json.dumps(data))
            paths[cmd] = path
        return paths


def run_verify(argv: list[str]) -> tuple[int, dict]:
    argv = list(argv)
    out_dir = Path(tempfile.mkdtemp(prefix="p92-vci-out-"))
    out_json = Path(argv[argv.index("--out-json") + 1]) if "--out-json" in argv else out_dir / "result.json"
    out_md = Path(argv[argv.index("--out-md") + 1]) if "--out-md" in argv else out_dir / "result.md"
    if "--out-json" not in argv:
        argv += ["--out-json", str(out_json), "--out-md", str(out_md)]
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = vci.main(argv)
        data = json.loads(out_json.read_text(encoding="utf-8"))
        if out_md.exists():
            assert out_md.read_text(encoding="utf-8").startswith("# p92 CI integration verification")
    finally:
        shutil.rmtree(out_dir, ignore_errors=True)
    return rc, data


class StaticTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="p92-vci-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        self.fixture = RepoFixture(self.repo)

    def test_p28_fixture_passes(self) -> None:
        argv = ["--repo-root", str(self.repo), "--label", "fixture"]
        rc, data = run_verify(argv)
        self.assertEqual(rc, 0, data)
        self.assertTrue(data["ok"])
        self.assertEqual(data["failed"], 0)
        self.assertEqual(data["passed"], 6)
        names = {c["name"] for c in data["checks"]}
        self.assertEqual(
            names,
            {
                "ci_workflow_runtime_gnm",
                "ci_runtime_script_gnm_on",
                "ci_gnm_prepare_contract",
                "ci_workflow_validator",
                "ci_scripts_syntax",
                "p28_inputs_present",
            },
        )

    def test_old_p95_tree_fails_ci_checks(self) -> None:
        write(
            self.repo / "scripts/ps4/ci/build-ps4-runtime.sh",
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            "# -DDG_RENDER_PS4_GNM=OFF hardcoded old script\n"
            "echo old\n",
        )
        (self.repo / "scripts/ps4/ci/gnm_prepare.sh").unlink()
        wf = self.repo / ".github/workflows/build-ps4.yml"
        wf.write_text(
            wf.read_text(encoding="utf-8").replace("install-glslang-ci.sh", "echo skip")
            .replace("python3-yaml", "python3")
            .replace("python3-mako", "python3"),
            encoding="utf-8",
        )
        validator = self.repo / "scripts/ps4/ci/validate-workflow.py"
        validator.write_text(
            "import argparse\nparser = argparse.ArgumentParser()\n"
            "parser.add_argument('--root')\nparser.parse_args()\nprint('validate-workflow: OK')\n",
            encoding="utf-8",
        )
        rc, data = run_verify(["--repo-root", str(self.repo), "--label", "old"])
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("ci_workflow_runtime_gnm", failed)
        self.assertIn("ci_runtime_script_gnm_on", failed)
        self.assertIn("ci_gnm_prepare_contract", failed)
        self.assertIn("ci_workflow_validator", failed)

    def test_missing_scene3d_input_fails_p28_inputs(self) -> None:
        (self.repo / "src/render/ps4/shaders/dg_scene3d.frag.glsl").unlink()
        compiler = self.repo / "src/render/ps4/scripts/compile_shaders.py"
        compiler.write_text("# only the five old shaders\n", encoding="utf-8")
        rc, data = run_verify(["--repo-root", str(self.repo), "--label", "no-scene3d"])
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertEqual(failed, {"p28_inputs_present"})
        detail = next(c["detail"] for c in data["checks"] if c["name"] == "p28_inputs_present")
        self.assertIn("dg_scene3d.frag.glsl", detail)
        self.assertIn("dg_scene3d.vert", detail)

    def test_require_p91_fails_without_entry_wiring(self) -> None:
        rc, data = run_verify(
            ["--repo-root", str(self.repo), "--require-p91", "--label", "p28-p91-missing"]
        )
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("p91_doc_contract", failed)
        self.assertIn("p91_entry_wiring", failed)
        self.assertIn("p91_ports_no_shell", failed)
        # test_runtime_real_flow.cpp exists and is registered, so the host-flow
        # check itself passes even though the entry wiring/doc are still missing.
        self.assertNotIn("p91_host_flow_test", failed)

    def test_require_p91_passes_on_wired_fixture(self) -> None:
        self.fixture.add_p91()
        rc, data = run_verify(
            ["--repo-root", str(self.repo), "--require-p91", "--label", "wired"]
        )
        self.assertEqual(rc, 0, data)
        self.assertEqual(data["passed"], 10)
        self.assertEqual(data["failed"], 0)

    def test_require_p91_detects_fallback_phrase(self) -> None:
        self.fixture.add_p91()
        with (self.repo / "src/ps4_app/ps4_runtime_ports.cpp").open("a", encoding="utf-8") as fh:
            fh.write('// clean comment is stripped\nconst char* msg = "continuing without audio";\n')
        rc, data = run_verify(["--repo-root", str(self.repo), "--require-p91", "--label", "shell"])
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertEqual(failed, {"p91_ports_no_shell"})


class ArtifactTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="p92-vci-art-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        repo_fixture = RepoFixture(self.repo)
        repo_fixture.add_p91()
        self.art = self.tmp / "out"
        self.fixture = ArtifactFixture(self.art, self.repo)
        self.compare = self.tmp / "compare"
        shutil.copytree(self.art, self.compare)
        self.audits = self.fixture.audits(self.tmp / "audits")
        self.out_json = self.tmp / "report.json"
        self.out_md = self.tmp / "report.md"

    def base_argv(self, artifacts: Path | None = None) -> list[str]:
        return [
            "--repo-root", str(self.repo),
            "--artifacts", str(artifacts or self.art),
            "--gnm-log", str(self.fixture.gnm_log),
            "--host-log", str(self.fixture.host_log),
            "--audit-source", str(self.audits["source"]),
            "--audit-elf", str(self.audits["elf"]),
            "--audit-state", str(self.audits["state"]),
            "--compare-out", str(self.compare),
            "--require-p91",
            "--label", "final",
            "--out-json", str(self.out_json),
            "--out-md", str(self.out_md),
        ]

    def test_full_fixture_passes(self) -> None:
        rc, data = run_verify(self.base_argv())
        self.assertEqual(rc, 0, [c for c in data["checks"] if c["status"] != "PASS"])
        self.assertTrue(data["ok"])
        self.assertEqual(data["failed"], 0)
        # 10 static + 13 artifact checks (7 core + gnm log + host log + 3 audits + compare)
        self.assertEqual(len(data["checks"]), 23)
        self.assertEqual(data["passed"], 23)
        self.assertTrue(self.out_json.is_file())
        self.assertTrue(self.out_md.is_file())
        text = self.out_md.read_text(encoding="utf-8")
        self.assertIn("# p92 CI integration verification (final)", text)
        self.assertIn("Checks: 23/23 PASS", text)

    def test_sha_mismatch_fails(self) -> None:
        sums = self.art / "SHA256SUMS.txt"
        text = sums.read_text(encoding="utf-8")
        lines = text.splitlines()
        name = "drunken_goddess.elf"
        tampered = []
        for line in lines:
            if line.endswith("*" + name):
                tampered.append("0" * 64 + " *" + name)
            else:
                tampered.append(line)
        sums.write_text("\n".join(tampered) + "\n", encoding="utf-8")
        rc, data = run_verify(self.base_argv())
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("sha256sums_integrity", failed)

    def test_missing_elf_shader_marker_fails(self) -> None:
        elf = self.art / "drunken_goddess.elf"
        data = elf.read_bytes().replace(b"clear.frag.sb", b"missing.frag.sb")
        elf.write_bytes(data)
        # Keep SHA256SUMS consistent so only the marker check fails.
        sums = self.art / "SHA256SUMS.txt"
        lines = []
        for line in sums.read_text(encoding="utf-8").splitlines():
            if line.endswith("*drunken_goddess.elf"):
                lines.append(f"{vci.sha256_file(elf)} *drunken_goddess.elf")
            else:
                lines.append(line)
        sums.write_text("\n".join(lines) + "\n", encoding="utf-8")
        info = self.art / "build-info.txt"
        info.write_text(
            info.read_text(encoding="utf-8").replace(
                f"elf_bytes={len(data) + len(b'clear.frag.sb') - len(b'missing.frag.sb')}",
                f"elf_bytes={len(data)}",
            ),
            encoding="utf-8",
        )
        rc, data = run_verify(self.base_argv())
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("gnm_imports_and_markers", failed)

    def test_manifest_shader_count_mismatch_fails(self) -> None:
        manifest = self.art / "shader-manifest.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["shaders"] = data["shaders"][:-1]
        manifest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        rc, result = run_verify(self.base_argv())
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in result["checks"] if c["status"] == "FAIL"}
        self.assertIn("shader_manifest_staged_match", failed)

    def test_pkg_validate_failure_line_fails(self) -> None:
        log = self.art / "drunken_goddess.pkg-build.txt"
        log.write_text(log.read_text(encoding="utf-8") + "[FAIL] (Hash) Broken\n", encoding="utf-8")
        rc, data = run_verify(self.base_argv())
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("pkg_validate_clean", failed)

    def test_cross_build_mismatch_fails(self) -> None:
        compare_elf = self.compare / "drunken_goddess.elf"
        compare_elf.write_bytes(compare_elf.read_bytes() + b"\x00")
        rc, data = run_verify(self.base_argv())
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("cross_build_elf_match", failed)

    def test_failed_audit_json_fails(self) -> None:
        bad = self.fixture.audits(self.tmp / "audits-bad", source=(False, 1, 10))
        argv = self.base_argv()
        argv[argv.index("--audit-source") + 1] = str(bad["source"])
        rc, data = run_verify(argv)
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("audit_source", failed)

    def test_gnm_log_error_line_fails(self) -> None:
        self.fixture.gnm_log.write_text(
            self.fixture.gnm_log.read_text(encoding="utf-8")
            + "[ps4-runtime] ERROR: something broke\n",
            encoding="utf-8",
        )
        rc, data = run_verify(self.base_argv())
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("gnm_build_log_complete", failed)

    def test_host_log_failed_tests_fails(self) -> None:
        self.fixture.host_log.write_text(
            "97% tests passed, 1 tests failed out of 184\n", encoding="utf-8"
        )
        rc, data = run_verify(self.base_argv())
        self.assertEqual(rc, 2)
        failed = {c["name"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("host_ctest_all_passed", failed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
