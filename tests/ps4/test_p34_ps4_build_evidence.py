#!/usr/bin/env python3
"""Tests for p34 PS4 cross-build evidence of the optimized renderer.

Tool under test: tools/ps4/perf/p34_ps4_build_evidence.py
Committed evidence: analysis/perf/p34_ps4_build_evidence.{json,md}

Run from the repository root:

  python tests/ps4/test_p34_ps4_build_evidence.py -v

Build-path evidence only: no PS4 console was available, so console execution
remains PENDING-HARDWARE. No original game files are read.
"""

from __future__ import annotations

import importlib.util
import json
import struct
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_PATH = REPO_ROOT / "tools" / "ps4" / "perf" / "p34_ps4_build_evidence.py"
COMMITTED_JSON = REPO_ROOT / "analysis" / "perf" / "p34_ps4_build_evidence.json"
COMMITTED_MD = REPO_ROOT / "analysis" / "perf" / "p34_ps4_build_evidence.md"
SOURCE_PATH = REPO_ROOT / "src" / "render" / "software_backend.cpp"


def _load_tool():
    spec = importlib.util.spec_from_file_location("p34_ps4_build_evidence", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _fake_elf64_rel() -> bytes:
    header = bytearray(64)
    header[0:4] = b"\x7fELF"
    header[4] = 2  # ELFCLASS64
    header[5] = 1  # ELFDATA2LSB
    struct.pack_into("<H", header, 16, 1)  # ET_REL
    struct.pack_into("<H", header, 18, 62)  # EM_X86_64
    return bytes(header)


class P34PS4BuildEvidenceParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = _load_tool()

    def test_parse_elf_header_ok(self) -> None:
        info = self.tool.parse_elf_header(_fake_elf64_rel())
        self.assertEqual(info["class"], "ELF64")
        self.assertEqual(info["type"], 1)
        self.assertEqual(info["type_name"], "REL")
        self.assertEqual(info["machine"], 62)
        self.assertEqual(info["machine_name"], "X86-64")

    def test_parse_elf_header_rejects_bad_input(self) -> None:
        with self.assertRaises(ValueError):
            self.tool.parse_elf_header(b"not an elf")
        with self.assertRaises(ValueError):
            bad_class = bytearray(_fake_elf64_rel())
            bad_class[4] = 1
            self.tool.parse_elf_header(bytes(bad_class))

    def test_parse_archive_detects_member_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "libdg_render.a"
            path.write_bytes(b"!<arch>\nsoftware_backend.cpp.obj/")
            info = self.tool.parse_archive_file(path, "software_backend.cpp.obj")
            self.assertTrue(info["magic_ok"])
            self.assertTrue(info["contains_software_backend_object"])
            self.assertEqual(info["kind"], "ar_archive")

            bad = Path(tmp) / "bad.a"
            bad.write_bytes(b"not an archive")
            with self.assertRaises(ValueError):
                self.tool.parse_archive_file(bad, "software_backend.cpp.obj")

    def test_parse_cmake_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "CMakeCache.txt"
            cache.write_text(
                "# comment\n"
                "CMAKE_BUILD_TYPE:STRING=Release\n"
                "CMAKE_HOME_DIRECTORY:INTERNAL=C:/repo\n"
                "//comment=ignored\n"
                "DG_RENDER_PS4_GNM:BOOL=OFF\n",
                encoding="utf-8",
            )
            values = self.tool.parse_cmake_cache(cache)
        self.assertEqual(values["CMAKE_BUILD_TYPE"], "Release")
        self.assertEqual(values["CMAKE_HOME_DIRECTORY"], "C:/repo")
        self.assertEqual(values["DG_RENDER_PS4_GNM"], "OFF")
        self.assertNotIn("comment", values)

    def test_build_evidence_end_to_end_synthetic_layout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            (repo / "src" / "render").mkdir(parents=True)
            (repo / "src" / "render" / "software_backend.cpp").write_text(
                "int backend_probe() { return 1; }\n", encoding="utf-8"
            )
            build = root / "build"
            obj_rel = Path("src/render/CMakeFiles/dg_render.dir/software_backend.cpp.obj")
            lib_rel = Path("lib/libdg_render.a")
            (build / obj_rel).parent.mkdir(parents=True)
            (build / obj_rel).write_bytes(_fake_elf64_rel())
            (build / lib_rel).parent.mkdir(parents=True)
            (build / lib_rel).write_bytes(b"!<arch>\nsoftware_backend.cpp.obj/")
            (build / "CMakeCache.txt").write_text(
                "CMAKE_BUILD_TYPE:STRING=Release\n"
                "CMAKE_CXX_COMPILER:STRING=C:/toolchain/clang++.exe\n"
                "CMAKE_HOME_DIRECTORY:INTERNAL=C:/repo\n"
                "PS4_TOOLCHAIN:STRING=C:/toolchain\n"
                "DG_RENDER_PS4_GNM:STRING=OFF\n",
                encoding="utf-8",
            )
            command = (
                "C:/toolchain/bin/clang++.exe --target=x86_64-pc-freebsd12-elf "
                "-D__ORBIS__ -D__PS4__ -O3 -DNDEBUG -std=c++20 "
                "-o src/render/CMakeFiles/dg_render.dir/software_backend.cpp.obj "
                "-c src/render/software_backend.cpp"
            )
            (build / "compile_commands.json").write_text(
                json.dumps(
                    [
                        {
                            "directory": "C:/build",
                            "file": "C:/repo/src/render/software_backend.cpp",
                            "command": command,
                        }
                    ]
                ),
                encoding="utf-8",
            )
            p81 = root / "ps4_build_path.json"
            p81.write_text(
                json.dumps(
                    {
                        "schema": "dg.perf.ps4_build/1",
                        "scope": "synthetic",
                        "ok": True,
                        "checks": [{"name": "sample", "ok": True, "detail": "ok"}],
                        "artifacts": {},
                        "toolchain": {"name": "OpenOrbis", "version": "v0.5.4"},
                    }
                ),
                encoding="utf-8",
            )
            result = self.tool.build_evidence(repo, build, None, p81)
        self.assertTrue(result["ok"])
        self.assertEqual(result["console_execution"], "PENDING-HARDWARE")
        self.assertTrue(all(c["ok"] for c in result["checks"]))
        self.assertTrue(all(result["compile_compile_flags"].values()))
        self.assertEqual(
            result["render_artifacts"]["software_backend_object"]["type_name"], "REL"
        )
        self.assertTrue(
            result["render_artifacts"]["dg_render_archive"][
                "contains_software_backend_object"
            ]
        )


class P34PS4CommittedEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = _load_tool()
        self.data = json.loads(COMMITTED_JSON.read_text(encoding="utf-8"))

    def test_schema_and_checks_pass(self) -> None:
        data = self.data
        self.assertEqual(data["schema"], "dg.perf.p34_ps4_build_evidence/1")
        self.assertTrue(data["ok"])
        self.assertEqual(len(data["checks"]), 12)
        self.assertTrue(all(c["ok"] for c in data["checks"]))
        self.assertEqual(data["console_execution"], "PENDING-HARDWARE")

    def test_source_hash_matches_current_source(self) -> None:
        digest, size = self.tool.sha256_file(SOURCE_PATH)
        self.assertEqual(self.data["source"]["sha256"], digest)
        self.assertEqual(self.data["source"]["bytes"], size)

    def test_render_artifacts(self) -> None:
        obj = self.data["render_artifacts"]["software_backend_object"]
        arc = self.data["render_artifacts"]["dg_render_archive"]
        self.assertEqual(obj["class"], "ELF64")
        self.assertEqual(obj["type"], 1)
        self.assertEqual(obj["type_name"], "REL")
        self.assertEqual(obj["machine"], 62)
        self.assertEqual(obj["machine_name"], "X86-64")
        self.assertEqual(obj["bytes"], 67536)
        self.assertEqual(
            obj["sha256"],
            "b90e5f0a13444f544a34a1b2e7326bab78f127105806fe025382c23c9d0aef64",
        )
        self.assertTrue(arc["magic_ok"])
        self.assertTrue(arc["contains_software_backend_object"])
        self.assertEqual(arc["bytes"], 282824)
        self.assertEqual(
            arc["sha256"],
            "b2b14ec62234eeab419fcf0f3965575461d71592624292d9e8d2007363845b5d",
        )

    def test_compile_flags(self) -> None:
        flags = self.data["compile_compile_flags"]
        for name in (
            "target_freebsd12_elf",
            "defines_orbis",
            "defines_ps4",
            "opt_o3",
            "defines_ndebug",
            "ps4_clang_driver",
        ):
            self.assertTrue(flags[name], name)

    def test_p81_sample_evidence(self) -> None:
        sample = self.data["p81_sample_evidence"]
        self.assertEqual(sample["schema"], "dg.perf.ps4_build/1")
        self.assertTrue(sample["ok"])
        self.assertEqual(len(sample["checks"]), 7)
        self.assertTrue(all(c["ok"] for c in sample["checks"]))
        matches = sample["artifact_matches_in_build_dir"]
        self.assertEqual(len(matches), 4)
        self.assertTrue(all(m["matches_committed_p81"] for m in matches.values()))
        self.assertEqual(
            sample["artifact_sha256"]["ps4_sample_elf"]["sha256"],
            "1eef87e1abc803a4e4c60e57ef478cc490ddf61b1d4ce9e47de01a0ae35604c6",
        )

    def test_markdown_matches_renderer_output(self) -> None:
        rendered = self.tool.render_markdown(self.data)
        self.assertEqual(
            COMMITTED_MD.read_text(encoding="utf-8"),
            rendered,
            "analysis/perf/p34_ps4_build_evidence.md must equal tool output",
        )
        self.assertIn("PENDING-HARDWARE", rendered)
        self.assertNotIn("- [ ]", rendered)


if __name__ == "__main__":
    unittest.main(verbosity=2)
