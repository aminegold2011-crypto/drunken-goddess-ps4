#!/usr/bin/env python3
"""Tests for the fix06 PS4 gameplay-path closure check.

Run:
    python -m unittest tests.ps4.test_fix06_ps4_gameplay_path_check -v
"""

from __future__ import annotations

import importlib.util
import json
import struct
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "ps4" / "fix06" / "ps4_gameplay_path_check.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("fix06_ps4_gameplay_path_check", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


TOOL = load_tool()


def make_elf64_with_symbols(names: list[str]) -> bytes:
    """Build a minimal ELF64 little-endian file with one SHT_SYMTAB section."""
    # Layout: [ehdr 64][strtab][symtab][shdr symtab][shdr strtab][shdr null]
    strtab = b"\x00"
    offsets = []
    for n in names:
        offsets.append(len(strtab))
        strtab += n.encode() + b"\x00"
    # symtab: null symbol + one STT_FUNC defined symbol per name
    symtab = struct.pack("<IBBHQQ", 0, 0, 0, 0, 0, 0)
    for off in offsets:
        symtab += struct.pack("<IBBHQQ", off, 0x12, 0, 1, 0x1000, 16)
    ehdr_size = 64
    str_off = ehdr_size
    sym_off = str_off + len(strtab)
    sh_off = sym_off + len(symtab)
    sym_shndx = 1
    str_shndx = 2
    ehdr = bytearray(64)
    ehdr[0:4] = b"\x7fELF"
    ehdr[4] = 2  # ELFCLASS64
    ehdr[5] = 1  # little endian
    struct.pack_into("<Q", ehdr, 0x28, sh_off)   # e_shoff
    struct.pack_into("<H", ehdr, 0x3A, 64)       # e_shentsize
    struct.pack_into("<H", ehdr, 0x3C, 3)        # e_shnum

    def shdr(sh_type, sh_offset, sh_size, sh_link, sh_entsize):
        return struct.pack("<IIQQQQIIQQ", 0, sh_type, 0, 0, sh_offset, sh_size,
                           sh_link, 0, 8, sh_entsize)

    shdrs = b""
    shdrs += shdr(0, 0, 0, 0, 0)                                    # null
    shdrs += shdr(2, sym_off, len(symtab), str_shndx, 24)           # SHT_SYMTAB
    shdrs += shdr(3, str_off, len(strtab), 0, 0)                    # SHT_STRTAB
    return bytes(ehdr) + strtab + symtab + shdrs


class RepoCheckTests(unittest.TestCase):
    def test_repo_passes_all_checks(self):
        report = TOOL.run(REPO_ROOT, None)
        self.assertTrue(report["ok"], json.dumps(report, indent=1)[:2000])
        for name, chk in report["checks"].items():
            self.assertTrue(chk["ok"], f"{name}: {chk}")
        self.assertEqual(report["checks"]["ps4_guard_scan"]["violations"], [])

    def test_repo_gameplay_entry_is_real_event_script_path(self):
        chk = TOOL.check_gameplay_entry(REPO_ROOT)
        self.assertTrue(chk["ok"], chk)
        self.assertEqual(chk["entry_scripts"], ["CS_EVENT_000_00", "CS_Battle_Start"])

    def test_cmake_exports_target_selector_and_keeps_host_fixtures_out(self):
        chk = TOOL.check_cmake(REPO_ROOT)
        self.assertTrue(chk["ok"], chk)


class GuardScanTests(unittest.TestCase):
    def scan(self, text: str):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.cpp"
            p.write_text(text, encoding="utf-8")
            return TOOL.scan_guards(p, "x.cpp")[0]

    def test_unguarded_memory_service_is_violation(self):
        v = self.scan("void f() { auto s = std::make_shared<MemoryProgressService>(); }\n")
        self.assertEqual([x["token"] for x in v], ["MemoryProgressService"])

    def test_host_only_ifdef_guard_hides_tokens(self):
        text = (
            "#if !defined(DG_TARGET_PS4) || !DG_TARGET_PS4\n"
            "class MemoryScriptRunner {};\n"
            "void f() { run_full_round_scenario(); }\n"
            "#endif\n"
            "void real() {}\n"
        )
        self.assertEqual(self.scan(text), [])

    def test_ps4_only_ifdef_else_branch_is_host_only(self):
        text = (
            "#if defined(DG_TARGET_PS4) && DG_TARGET_PS4\n"
            "void real() {}\n"
            "#else\n"
            "auto s = std::make_shared<MemoryBootAssetSource>();\n"
            "#endif\n"
        )
        self.assertEqual(self.scan(text), [])

    def test_ps4_only_ifdef_main_branch_is_scanned(self):
        text = (
            "#if defined(DG_TARGET_PS4) && DG_TARGET_PS4\n"
            "auto s = std::make_shared<MemoryBootSaveStore>();\n"
            "#endif\n"
        )
        self.assertEqual([x["token"] for x in self.scan(text)], ["MemoryBootSaveStore"])

    def test_nested_unknown_condition_is_conservative(self):
        text = (
            "#if !defined(DG_TARGET_PS4) || !DG_TARGET_PS4\n"
            "#ifdef SOME_HOST_FLAG\n"
            "#endif\n"
            "auto x = std::make_shared<MockConditionProvider>();\n"
            "#endif\n"
            "void ok() {}\n"
        )
        self.assertEqual(self.scan(text), [])

    def test_comments_and_strings_are_ignored(self):
        text = (
            "// MemoryBootSaveStore mention in prose\n"
            "const char* s = \"use --memory-save MemoryBootSaveStore\";\n"
            "/* MockConditionProvider in block comment */\n"
            "int ok = 0;\n"
        )
        self.assertEqual(self.scan(text), [])

    def test_load_synthetic_member_call_detected_but_not_screen_symbol(self):
        self.assertEqual([x["token"] for x in self.scan("rt.load_synthetic(json);\n")],
                         ["load_synthetic"])
        # load_synthetic_screen must not be reported as the bare member name
        toks = [x["token"] for x in self.scan("load_synthetic_screen(text, &m, &e);\n")]
        self.assertEqual(toks, ["load_synthetic_screen"])

    def test_load_synthetic_screen_is_detected(self):
        toks = [x["token"] for x in self.scan("load_synthetic_screen(text, &m, &e);\n")]
        self.assertEqual(toks, ["load_synthetic_screen"])

    def test_synthetic_ui_builder_detected(self):
        toks = [x["token"] for x in self.scan("build_synthetic_screen(root, out, err);\n")]
        self.assertEqual(toks, ["build_synthetic_screen"])

    def test_synthetic_boot_media_player_detected(self):
        toks = [x["token"] for x in self.scan("auto p = std::make_shared<SyntheticBootMediaPlayer>();\n")]
        self.assertEqual(toks, ["SyntheticBootMediaPlayer"])


class GameplayEntryTests(unittest.TestCase):
    def make_repo(self, engine_cpp: str, cmake: str | None = None):
        td = tempfile.TemporaryDirectory()
        root = Path(td.name)
        (root / "src" / "ps4_app").mkdir(parents=True)
        (root / "src" / "ps4_app" / "runtime_engine.cpp").write_text(engine_cpp, encoding="utf-8")
        (root / "src" / "gameplay").mkdir()
        (root / "src" / "runtime").mkdir()
        (root / "src" / "ui").mkdir()
        (root / "CMakeLists.txt").write_text(cmake if cmake is not None else (
            "if(DG_TARGET_PS4)\n  set(_dg_tests_default OFF)\n  add_compile_definitions(DG_TARGET_PS4=1)\nendif()\n"
            "if(NOT DG_TARGET_PS4)\n  add_subdirectory(src/playthrough)\nendif()\n"), encoding="utf-8")
        (root / "src" / "gameplay" / "CMakeLists.txt").write_text(
            "if(NOT DG_TARGET_PS4)\n  add_executable(dg_gameplay_session_trace main_game_trace_main.cpp)\nendif()\n",
            encoding="utf-8")
        (root / "src" / "runtime" / "CMakeLists.txt").write_text(
            "if(NOT DG_TARGET_PS4 AND _dg_runtime_app_have_deps)\n  add_library(dg_runtime_app STATIC runtime_app.cpp)\nendif()\n",
            encoding="utf-8")
        (root / "src" / "ui" / "CMakeLists.txt").write_text(
            "if(DG_UI_TARGET_PS4 AND DG_UI_BUILD_TESTS)\n  set(DG_UI_BUILD_TESTS OFF)\nendif()\n",
            encoding="utf-8")
        return td, root

    GOOD_ENGINE = r'''
bool RuntimeEngine::Impl::launch_gameplay(std::string* error) {
  // comment mentioning run_full_round_scenario is fine
  if (config.enable_gameplay) {
    const char* const kEntryScripts[] = {
        "/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_00",
        "/Game/Bacchus/EventScript/Battle/CS_Battle_Start",
    };
    for (const char* script : kEntryScripts) {
      const auto report = story_adapter->run_script(script, policy);
      (void)report;
    }
  }
  return true;
}
'''

    def test_good_entry_passes(self):
        td, root = self.make_repo(self.GOOD_ENGINE)
        try:
            chk = TOOL.check_gameplay_entry(root)
            self.assertTrue(chk["ok"], chk)
            self.assertTrue(TOOL.check_cmake(root)["ok"])
        finally:
            td.cleanup()

    def test_scenario_call_fails(self):
        bad = self.GOOD_ENGINE.replace(
            "const auto report = story_adapter->run_script(script, policy);",
            "const auto round = dg::gameplay::session::run_full_round_scenario();")
        td, root = self.make_repo(bad)
        try:
            chk = TOOL.check_gameplay_entry(root)
            self.assertFalse(chk["ok"])
            self.assertTrue(any("run_full_round_scenario" in i for i in chk["issues"]))
            self.assertTrue(any("story_adapter->run_script" in i for i in chk["issues"]))
        finally:
            td.cleanup()

    def test_main_game_session_include_fails(self):
        bad = '#include "gameplay/main_game_session.h"\n' + self.GOOD_ENGINE
        td, root = self.make_repo(bad)
        try:
            chk = TOOL.check_gameplay_entry(root)
            self.assertFalse(chk["ok"])
            self.assertTrue(any("main_game_session.h" in i for i in chk["issues"]))
        finally:
            td.cleanup()

    def test_missing_cmake_define_fails(self):
        td, root = self.make_repo(self.GOOD_ENGINE, cmake="")
        try:
            chk = TOOL.check_cmake(root)
            self.assertFalse(chk["ok"])
            self.assertTrue(any("add_compile_definitions" in i for i in chk["issues"]))
            self.assertTrue(any("playthrough" in i for i in chk["issues"]))
        finally:
            td.cleanup()


class ElfScanTests(unittest.TestCase):
    def test_clean_elf_passes(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "clean.elf"
            p.write_bytes(make_elf64_with_symbols([
                "_ZN2dg8gameplay8session15MainGameSessionC1Ev",
                "_ZN2dg6render12RealRenderer5frameEv",
            ]))
            chk = TOOL.check_elf(p)
            self.assertTrue(chk["ok"], chk)
            self.assertEqual(chk["forbidden_symbol_count"], 0)

    def test_forbidden_symbols_detected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "dirty.elf"
            p.write_bytes(make_elf64_with_symbols([
                "_ZN2dg8gameplay7session19MemoryProgressServiceC1Ev",
                "_ZN2dg8gameplay7session18MemoryScriptRunner10run_scriptEv",
                "_ZN2dg8gameplay4boot19MemoryBootSaveStore4loadEv",
                "_ZN2dg2ui21build_synthetic_screenERKNS_8JsonValueEPNS_11ScreenModelEPNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEE",
                "_ZN2dg8gameplay7session24run_full_round_scenarioEm",
                "_ZN2dg2ui13ScreenRuntime14load_syntheticERKNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEPS6_",
            ]))
            chk = TOOL.check_elf(p)
            self.assertFalse(chk["ok"])
            self.assertGreaterEqual(chk["forbidden_symbol_count"], 6)
            joined = " ".join(sorted(chk["hits"]))
            for needle in ("MemoryProgressService", "MemoryScriptRunner", "MemoryBootSaveStore",
                           "build_synthetic_screen", "run_full_round_scenario", "load_synthetic"):
                self.assertIn(needle, joined)

    def test_non_elf_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "junk.bin"
            p.write_bytes(b"not an elf")
            with self.assertRaises(ValueError):
                TOOL.parse_elf64_symtab(p.read_bytes())


class HostOnlySourceTests(unittest.TestCase):
    def test_known_host_only_paths_skipped(self):
        self.assertTrue(TOOL.is_host_only_source("src/playthrough/playthrough.cpp"))
        self.assertTrue(TOOL.is_host_only_source("src/gameplay/main_game_trace_main.cpp"))
        self.assertTrue(TOOL.is_host_only_source("src/runtime/runtime_app.cpp"))
        self.assertTrue(TOOL.is_host_only_source("src/ui/tests/test_ui_runtime.cpp"))
        self.assertFalse(TOOL.is_host_only_source("src/ps4_app/runtime_engine.cpp"))
        self.assertFalse(TOOL.is_host_only_source("src/gameplay/main_game_session.cpp"))
        self.assertFalse(TOOL.is_host_only_source("src/runtime/video_service.cpp"))


if __name__ == "__main__":
    unittest.main()
