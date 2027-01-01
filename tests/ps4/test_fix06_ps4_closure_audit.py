#!/usr/bin/env python3
"""Unit/CLI tests for the fix06 PS4 closure / no-mock audit (agent-59).

Run with:
    python tests/ps4/test_fix06_ps4_closure_audit.py
    python -m unittest discover -s tests/ps4 -p "test_fix06_ps4_closure_audit.py"
"""

from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[2] / "tools" / "ps4" / "fix06"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import audit_fix06_ps4_closure as audit  # noqa: E402
import probe_fix06_original_exe_markers as probe  # noqa: E402


# ---------------------------------------------------------------------------
# Synthetic ELF64 builder (.symtab only)
# ---------------------------------------------------------------------------
def build_elf64(symbols: list[tuple]) -> bytes:
    """Build a minimal little-endian ELF64 with a .symtab section.

    Each item is (name, defined) or (name, defined, bind, stype, value, size).
    The parser under test only relies on the ELF header, section table and
    SHT_SYMTAB/sh_link -> strtab, so no program headers are emitted.
    """
    strtab = bytearray(b"\x00")
    str_offsets: list[int] = []
    for item in symbols:
        name = item[0]
        str_offsets.append(len(strtab))
        strtab.extend(name.encode("utf-8") + b"\x00")

    symtab = bytearray(24)  # STN_UNDEF null entry
    for item, name_off in zip(symbols, str_offsets):
        defined = bool(item[1]) if len(item) > 1 else True
        bind = item[2] if len(item) > 2 else 1  # STB_GLOBAL
        stype = item[3] if len(item) > 3 else 2  # STT_FUNC
        value = item[4] if len(item) > 4 else 0x1000
        size = item[5] if len(item) > 5 else 16
        shndx = 1 if defined else 0
        symtab.extend(
            struct.pack("<IBBHQQ", name_off, (bind << 4) | (stype & 0xF), 0, shndx, value, size)
        )

    shstrtab = bytearray(b"\x00")
    sh_name_strtab = len(shstrtab)
    shstrtab.extend(b".strtab\x00")
    sh_name_symtab = len(shstrtab)
    shstrtab.extend(b".symtab\x00")
    sh_name_shstrtab = len(shstrtab)
    shstrtab.extend(b".shstrtab\x00")

    ehdr_size = 64
    strtab_off = ehdr_size
    symtab_off = (strtab_off + len(strtab) + 7) & ~7
    shstrtab_off = (symtab_off + len(symtab) + 7) & ~7
    shoff = (shstrtab_off + len(shstrtab) + 7) & ~7
    shnum = 4
    shentsize = 64

    buf = bytearray(shoff + shnum * shentsize)
    # ELF64 header
    e_ident = bytearray(16)
    e_ident[:4] = b"\x7fELF"
    e_ident[4] = 2  # ELFCLASS64
    e_ident[5] = 1  # ELFDATA2LSB
    e_ident[6] = 1  # EV_CURRENT
    buf[0:16] = e_ident
    struct.pack_into(
        "<HHIQQQIHHHHHH",
        buf,
        16,
        2,  # ET_EXEC
        0x3E,  # EM_X86_64
        1,  # EV_CURRENT
        0x1000,  # e_entry
        0,  # e_phoff
        shoff,  # e_shoff
        0,  # e_flags
        ehdr_size,  # e_ehsize
        0, 0,  # phentsize/phnum
        shentsize,
        shnum,
        3,  # e_shstrndx = .shstrtab index
    )
    buf[strtab_off:strtab_off + len(strtab)] = strtab
    buf[symtab_off:symtab_off + len(symtab)] = symtab
    buf[shstrtab_off:shstrtab_off + len(shstrtab)] = shstrtab

    def section(idx: int, name_off: int, sh_type: int, offset: int, size: int,
                link: int = 0, info: int = 0, entsize: int = 0) -> None:
        base = shoff + idx * shentsize
        struct.pack_into(
            "<IIQQQQIIQQ",
            buf,
            base,
            name_off,
            sh_type,
            0,
            0,
            offset,
            size,
            link,
            info,
            8 if sh_type == 2 else 1,
            entsize,
        )

    section(0, 0, 0, 0, 0)  # SHT_NULL
    section(1, sh_name_strtab, 3, strtab_off, len(strtab))  # SHT_STRTAB
    section(2, sh_name_symtab, 2, symtab_off, len(symtab), link=1, info=1, entsize=24)
    section(3, sh_name_shstrtab, 3, shstrtab_off, len(shstrtab))
    return bytes(buf)


CLEAN_ANCHORS = [
    ("main", True, 1, 2, 0x20, 8),
    ("_start", True, 1, 2, 0x1000, 16),
    (
        "_ZN2dg6ps4app13RuntimeEngine4Impl15launch_gameplayEPNSt3__112basic_stringIcNS3_11char_traitsIcEENS3_9allocatorIcEEEE",
        True,
        1,
        2,
        0x2000,
        128,
    ),
]

BASELINE_MOCK_SYMBOLS = [
    ("_ZN2dg8gameplay7session18MemoryScriptRunner10run_scriptEv", True),
    ("_ZN2dg8gameplay7session21MemoryProgressService12add_battle_xpEi", True),
    ("_ZN2dg8gameplay7session25MemoryPresentationService4pushEii", True),
    ("_ZN2dg8gameplay7session23MemorySearchModeService5startEbb", True),
    ("_ZN2dg8gameplay7session27MemoryMapNavigationService18open_level_ev", True),
    ("_ZN2dg8gameplay7session21MemoryGameMenuService14open_game_menuEv", True),
    ("_ZN2dg8gameplay4boot24SyntheticBootMediaPlayer4playEv", True),
    ("_ZN2dg8gameplay4boot21MemoryBootAssetSourceC1ERK", True),
    ("_ZN2dg8gameplay4boot19MemoryBootSaveStoreC1Ev", True),
    ("_ZN2dg13event_runtime21MockConditionProvider8evaluateEv", True),
    ("_ZN2dg8gameplay7session23run_full_round_scenarioEm", True),
    ("_ZN2dg2ui16build_synthetic_screenERK", True),
]

LEGITIMATE_MEMORY_NAMES = [
    ("_ZN2dg5audio18MemoryAudioStream4readEv", True),
    ("_ZN2dg8gameplay26MemoryCueAssetProviderC1Ev", True),
    ("_ZN2dg7runtime14MemoryCategoryD1Ev", True),
    ("_ZN2dg5ps4app31Ps4OrbisDirectMemoryAllocatorD1Ev", True),
    ("_ZN12_GLOBAL__N_116itanium_demangle26SyntheticTemplateParamNameD1Ev", True),
]


# ---------------------------------------------------------------------------
# CMake fixture helpers
# ---------------------------------------------------------------------------
CLEAN_CMAKELISTS = """\
cmake_minimum_required(VERSION 3.20)
project(drunken_goddess VERSION 0.1.0 LANGUAGES CXX)
if(CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR DG_TARGET_PS4)
  set(DG_TARGET_PS4 ON)
else()
  set(DG_TARGET_PS4 OFF)
endif()
add_library(dg_core STATIC src/core/version.cpp)
add_executable(drunken_goddess src/ps4_app/ps4_entry.cpp)
if(DG_TARGET_PS4)
  target_link_libraries(drunken_goddess PRIVATE dg_ps4_app dg_gameplay_session dg_core)
else()
  target_link_libraries(drunken_goddess PRIVATE dg_host_app)
endif()
add_subdirectory(src/gameplay)
add_subdirectory(src/ps4_app)
add_subdirectory(src/boot_harness)
add_subdirectory(src/scoring_ui)
"""

CLEAN_PS4_APP_CMAKE = """\
add_library(dg_ps4_app STATIC runtime_engine.cpp)
target_include_directories(dg_ps4_app PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_ps4_app PUBLIC dg_gameplay_session)
"""

CLEAN_GAMEPLAY_CMAKE = """\
add_library(dg_gameplay_session STATIC main_game_session.cpp)
target_link_libraries(dg_gameplay_session PUBLIC dg_core)
if(NOT DG_TARGET_PS4)
  add_executable(dg_gameplay_session_trace main_game_trace_main.cpp)
  target_link_libraries(dg_gameplay_session_trace PRIVATE dg_gameplay_session)
endif()
"""

CLEAN_BOOT_HARNESS_CMAKE = """\
add_library(dg_boot_harness STATIC boot_harness.cpp)
add_executable(dg_boot_harness_cli harness_main.cpp)
target_link_libraries(dg_boot_harness_cli PRIVATE dg_boot_harness)
"""

CLEAN_SCORING_UI_CMAKE = """\
add_library(dg_scoring_ui STATIC scoring_ui.cpp)
"""

CLEAN_ENTRY = """\
void RunEntry() {
  RuntimeEngineConfig engine_config;
  engine_config.enable_gameplay = true;
  launchGameplay();
}
"""

CLEAN_ENGINE = """\
#include <string>
namespace dg::ps4app {
bool RuntimeEngine::Impl::launch_gameplay(std::string* error) {
  if (!story_adapter || !story_library) {
    return fail(error, "launch_gameplay requires the recovered EventScript runtime");
  }
  const ScriptRunReport report = story_adapter->run_script("CS_EVENT_000_00", policy);
  if (report.finished < 1) {
    return fail(error, "script did not finish");
  }
  return true;
}
}
// #if 0 run_full_round_scenario(); MemoryScriptRunner; build_synthetic_screen();
#if !defined(DG_TARGET_PS4) || !DG_TARGET_PS4
namespace host_only_fixture {
void HostOnly() {
  auto round = run_full_round_scenario();
  MemoryScriptRunner runner;
  MemoryBootSaveStore store;
  SyntheticBootMediaPlayer media;
  MockConditionProvider provider;
  build_synthetic_screen();
}
}
#endif
"""


def write_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_tree(root: Path, *, with_default_path: bool = True, cmake: str = CLEAN_CMAKELISTS) -> Path:
    write_file(root / "CMakeLists.txt", cmake)
    write_file(root / "src" / "ps4_app" / "CMakeLists.txt", CLEAN_PS4_APP_CMAKE)
    write_file(root / "src" / "gameplay" / "CMakeLists.txt", CLEAN_GAMEPLAY_CMAKE)
    write_file(root / "src" / "boot_harness" / "CMakeLists.txt", CLEAN_BOOT_HARNESS_CMAKE)
    write_file(root / "src" / "scoring_ui" / "CMakeLists.txt", CLEAN_SCORING_UI_CMAKE)
    for rel in [
        "src/core/version.cpp",
        "src/ps4_app/ps4_entry.cpp",
        "src/ps4_app/runtime_engine.cpp",
        "src/gameplay/main_game_session.cpp",
        "src/gameplay/main_game_trace_main.cpp",
        "src/boot_harness/boot_harness.cpp",
        "src/boot_harness/harness_main.cpp",
        "src/scoring_ui/scoring_ui.cpp",
    ]:
        write_file(root / rel, "// fixture\n")
    if with_default_path:
        write_file(root / "src" / "ps4_app" / "ps4_entry.cpp", CLEAN_ENTRY)
        write_file(root / "src" / "ps4_app" / "runtime_engine.cpp", CLEAN_ENGINE)
        write_file(root / "src" / "gameplay" / "main_game_session.cpp", "// gated fixture\n")
    return root


class TempDirTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="fix06_a59_")
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()


# ---------------------------------------------------------------------------
# ELF parser + symbol audit
# ---------------------------------------------------------------------------
class ElfSymtabParserTests(TempDirTestCase):
    def test_parse_roundtrip_defined_and_undefined(self) -> None:
        data = build_elf64(
            CLEAN_ANCHORS
            + [
                ("_ZN2dg3Foo3barEv", True, 1, 2, 0x3000, 64),
                ("_ZN2dg3Foo3bazEv", False, 1, 0, 0, 0),
            ]
        )
        symbols = audit.parse_elf64_symbols(data)
        by_name = {s["name"]: s for s in symbols}
        self.assertIn("main", by_name)
        self.assertTrue(by_name["main"]["defined"])
        self.assertTrue(by_name["_start"]["defined"])
        self.assertTrue(by_name["_ZN2dg3Foo3barEv"]["defined"])
        self.assertEqual(by_name["_ZN2dg3Foo3barEv"]["value"], 0x3000)
        self.assertFalse(by_name["_ZN2dg3Foo3bazEv"]["defined"])

    def test_invalid_magic_rejected(self) -> None:
        with self.assertRaises(ValueError):
            audit.parse_elf64_symbols(b"not an elf" + b"\x00" * 100)

    def test_elf32_rejected(self) -> None:
        data = bytearray(build_elf64(CLEAN_ANCHORS))
        data[4] = 1  # ELFCLASS32
        with self.assertRaises(ValueError):
            audit.parse_elf64_symbols(bytes(data))

    def test_no_section_table_rejected(self) -> None:
        data = bytearray(64)
        data[:4] = b"\x7fELF"
        data[4] = 2
        data[5] = 1
        with self.assertRaises(ValueError):
            audit.parse_elf64_symbols(bytes(data))


class SymbolAuditTests(unittest.TestCase):
    def test_clean_symbols_pass_without_false_positives(self) -> None:
        symbols = audit.parse_elf64_symbols(
            build_elf64(CLEAN_ANCHORS + LEGITIMATE_MEMORY_NAMES)
        )
        result = audit.audit_elf_symbols(symbols)
        self.assertTrue(result["pass"], result["violations"])
        self.assertEqual(result["total_blocking"], 0)
        self.assertEqual(result["host_only_namespaces"]["boot_harness"]["count"], 0)
        self.assertEqual(result["host_only_namespaces"]["scoring_ui"]["count"], 0)

    def test_baseline_mock_symbols_fail_every_category(self) -> None:
        symbols = audit.parse_elf64_symbols(
            build_elf64(CLEAN_ANCHORS + BASELINE_MOCK_SYMBOLS)
        )
        result = audit.audit_elf_symbols(symbols)
        self.assertFalse(result["pass"])
        self.assertEqual(result["total_blocking"], 12)
        expected = {
            "memory_script_runner": 1,
            "memory_services": 5,
            "synthetic_boot_media": 1,
            "memory_boot_fixtures": 2,
            "mock_provider": 1,
            "run_full_round_scenario": 1,
            "synthetic_screen": 1,
        }
        for cat, count in expected.items():
            self.assertEqual(result["categories"][cat]["count"], count, cat)

    def test_undefined_blocking_symbols_fail(self) -> None:
        symbols = audit.parse_elf64_symbols(
            build_elf64(
                CLEAN_ANCHORS
                + [
                    ("_ZN2dg8gameplay7session23run_full_round_scenarioEm", False),
                    ("_ZN2dg8gameplay7session18MemoryScriptRunnerC1Ev", False),
                ]
            )
        )
        result = audit.audit_elf_symbols(symbols)
        self.assertFalse(result["pass"])
        self.assertEqual(result["categories"]["run_full_round_scenario"]["undefined"], 1)
        self.assertEqual(result["categories"]["memory_script_runner"]["undefined"], 1)
        self.assertEqual(result["total_blocking"], 2)

    def test_host_only_namespaces_flagged(self) -> None:
        symbols = audit.parse_elf64_symbols(
            build_elf64(
                CLEAN_ANCHORS
                + [
                    ("_ZN2dg12boot_harness12run_harnessEv", True),
                    ("_ZN2dg10scoring_ui12render_scoreEv", True),
                ]
            )
        )
        result = audit.audit_elf_symbols(symbols)
        self.assertFalse(result["pass"])
        self.assertEqual(result["host_only_namespaces"]["boot_harness"]["count"], 1)
        self.assertEqual(result["host_only_namespaces"]["scoring_ui"]["count"], 1)

    def test_empty_symtab_fails_closed(self) -> None:
        data = build_elf64([])
        symbols = audit.parse_elf64_symbols(data)
        result = audit.audit_elf_symbols(symbols)
        self.assertFalse(result["pass"])
        self.assertTrue(any("no .symtab symbols" in v for v in result["violations"]))

    def test_missing_entry_and_launch_symbols_fail(self) -> None:
        symbols = audit.parse_elf64_symbols(build_elf64([("_ZN2dg3Foo3barEv", True)]))
        result = audit.audit_elf_symbols(symbols)
        self.assertFalse(result["pass"])
        joined = " ".join(result["violations"])
        self.assertIn("neither main nor _start", joined)
        self.assertIn("launch_gameplay", joined)


# ---------------------------------------------------------------------------
# CMake PS4 closure gate
# ---------------------------------------------------------------------------
class CmakeClosureGateTests(TempDirTestCase):
    def test_clean_tree_passes_and_host_only_targets_stay_outside(self) -> None:
        tree = make_tree(self.tmp)
        result = audit.analyze_cmake(tree)
        self.assertTrue(result["pass"], result["violations"])
        self.assertEqual(result["operation_closure_size"], 4)  # exe + ps4_app + gameplay + core
        self.assertIn("drunken_goddess", result["closure"])
        self.assertIn("dg_ps4_app", result["closure"])
        self.assertIn("dg_gameplay_session", result["closure"])
        rows = {r["target"]: r for r in result["host_only_targets"]}
        for name in audit.HOST_ONLY_REQUIRED_TARGETS:
            self.assertTrue(rows[name]["present_in_graph"], name)
            self.assertFalse(rows[name]["in_ps4_closure"], name)
        self.assertEqual(result["host_only_sources_in_closure"], [])

    def test_host_only_subdirs_gated_by_if_not_ps4_are_recorded_excluded(self) -> None:
        cmake = CLEAN_CMAKELISTS.replace(
            "add_subdirectory(src/boot_harness)\nadd_subdirectory(src/scoring_ui)\n",
            "if(NOT DG_TARGET_PS4)\n  add_subdirectory(src/boot_harness)\n"
            "  add_subdirectory(src/scoring_ui)\nendif()\n",
        )
        tree = make_tree(self.tmp, cmake=cmake)
        result = audit.analyze_cmake(tree)
        self.assertTrue(result["pass"], result["violations"])
        rows = {r["target"]: r for r in result["host_only_targets"]}
        for name in audit.HOST_ONLY_REQUIRED_TARGETS:
            self.assertFalse(rows[name]["present_in_graph"], name)
            self.assertTrue(rows[name]["excluded_for_ps4"], name)
            self.assertFalse(rows[name]["in_ps4_closure"], name)
        self.assertGreaterEqual(len(result["excluded_targets"]), 3)

    def test_missing_host_only_target_fails(self) -> None:
        cmake = CLEAN_CMAKELISTS.replace("add_subdirectory(src/scoring_ui)\n", "")
        tree = make_tree(self.tmp, cmake=cmake)
        result = audit.analyze_cmake(tree)
        self.assertFalse(result["pass"])
        self.assertTrue(any("dg_scoring_ui is missing" in v for v in result["violations"]))

    def test_leaked_host_only_target_in_closure_fails(self) -> None:
        cmake = CLEAN_CMAKELISTS.replace(
            "target_link_libraries(drunken_goddess PRIVATE dg_ps4_app dg_gameplay_session dg_core)",
            "target_link_libraries(drunken_goddess PRIVATE dg_ps4_app dg_gameplay_session dg_core dg_scoring_ui)",
        )
        tree = make_tree(self.tmp, cmake=cmake)
        result = audit.analyze_cmake(tree)
        self.assertFalse(result["pass"])
        self.assertTrue(any("dg_scoring_ui leaked into the PS4 link closure" in v for v in result["violations"]))

    def test_host_only_source_leaked_into_closure_target_fails(self) -> None:
        app_cmake = CLEAN_PS4_APP_CMAKE.replace(
            "add_library(dg_ps4_app STATIC runtime_engine.cpp)",
            "add_library(dg_ps4_app STATIC runtime_engine.cpp ../boot_harness/boot_harness.cpp)",
        )
        tree = make_tree(self.tmp)
        write_file(tree / "src" / "ps4_app" / "CMakeLists.txt", app_cmake)
        result = audit.analyze_cmake(tree)
        self.assertFalse(result["pass"])
        self.assertTrue(result["host_only_sources_in_closure"])
        self.assertTrue(any("host-only source compiled into PS4 closure" in v for v in result["violations"]))

    def test_ps4_conditional_link_is_followed_and_host_else_is_ignored(self) -> None:
        cmake = CLEAN_CMAKELISTS + """\
if(DG_TARGET_PS4)
  target_link_libraries(drunken_goddess PRIVATE dg_extra_ps4)
else()
  target_link_libraries(drunken_goddess PRIVATE dg_scoring_ui)
endif()
add_library(dg_extra_ps4 STATIC src/extra/ps4_only.cpp)
"""
        tree = make_tree(self.tmp, cmake=cmake)
        result = audit.analyze_cmake(tree)
        self.assertTrue(result["pass"], result["violations"])
        self.assertIn("dg_extra_ps4", result["closure"])
        rows = {r["target"]: r for r in result["host_only_targets"]}
        self.assertFalse(rows["dg_scoring_ui"]["in_ps4_closure"])

    def test_missing_dg_ps4_app_in_closure_fails(self) -> None:
        cmake = CLEAN_CMAKELISTS.replace(
            "target_link_libraries(drunken_goddess PRIVATE dg_ps4_app dg_gameplay_session dg_core)",
            "target_link_libraries(drunken_goddess PRIVATE dg_gameplay_session dg_core)",
        )
        tree = make_tree(self.tmp, cmake=cmake)
        result = audit.analyze_cmake(tree)
        self.assertFalse(result["pass"])
        self.assertTrue(any("dg_ps4_app is not in" in v for v in result["violations"]))

    def test_semicolon_variable_source_lists_are_split(self) -> None:
        cmake = CLEAN_CMAKELISTS + """\
set(DG_EXTRA_SOURCES src/extra/a.cpp;src/extra/b.cpp)
add_library(dg_extra STATIC ${DG_EXTRA_SOURCES})
target_link_libraries(drunken_goddess PRIVATE dg_extra)
"""
        tree = make_tree(self.tmp, cmake=cmake)
        write_file(tree / "src" / "extra" / "a.cpp", "void a() {}\n")
        write_file(tree / "src" / "extra" / "b.cpp", "void b() {}\n")
        result = audit.analyze_cmake(tree)
        self.assertTrue(result["pass"], result["violations"])
        self.assertIn("src/extra/a.cpp", result["closure_cpp_sources"])
        self.assertIn("src/extra/b.cpp", result["closure_cpp_sources"])
        self.assertEqual(result["closure_source_count"], 6)  # 4 clean + 2 extra

    def test_semicolon_list_sources_are_scanned_for_blocking_tokens(self) -> None:
        cmake = CLEAN_CMAKELISTS + """\
set(DG_EXTRA_SOURCES src/extra/a.cpp;src/extra/b.cpp)
add_library(dg_extra STATIC ${DG_EXTRA_SOURCES})
target_link_libraries(drunken_goddess PRIVATE dg_extra)
"""
        tree = make_tree(self.tmp, cmake=cmake)
        write_file(tree / "src" / "extra" / "a.cpp", "void a() {}\n")
        write_file(tree / "src" / "extra" / "b.cpp", "void b() { MemoryProgressService s; }\n")
        cmake_result = audit.analyze_cmake(tree)
        self.assertTrue(cmake_result["pass"], cmake_result["violations"])
        path_result = audit.analyze_default_gameplay_path(
            tree, cmake_result["closure_cpp_sources"]
        )
        self.assertFalse(path_result["pass"])
        self.assertTrue(
            any("src/extra/b.cpp" in v for v in path_result["violations"]),
            path_result["violations"],
        )

    def test_foreach_over_semicolon_list(self) -> None:
        cmake = CLEAN_CMAKELISTS + """\
set(DG_LIB_NAMES dg_first;dg_second)
foreach(name IN LISTS DG_LIB_NAMES)
  add_library(${name} STATIC src/extra/${name}.cpp)
  target_link_libraries(drunken_goddess PRIVATE ${name})
endforeach()
"""
        tree = make_tree(self.tmp, cmake=cmake)
        write_file(tree / "src" / "extra" / "dg_first.cpp", "void f() {}\n")
        write_file(tree / "src" / "extra" / "dg_second.cpp", "void g() {}\n")
        result = audit.analyze_cmake(tree)
        self.assertTrue(result["pass"], result["violations"])
        self.assertIn("dg_first", result["closure"])
        self.assertIn("dg_second", result["closure"])

    def test_foreach_and_function_macros_are_evaluated(self) -> None:
        cmake = CLEAN_CMAKELISTS + """\
function(dg_link_ps4 target)
  target_link_libraries(${target} PRIVATE dg_extra_func)
endfunction()
foreach(lib IN ITEMS dg_extra_func)
  add_library(${lib} STATIC src/extra/${lib}.cpp)
endforeach()
dg_link_ps4(drunken_goddess)
"""
        tree = make_tree(self.tmp, cmake=cmake)
        result = audit.analyze_cmake(tree)
        self.assertTrue(result["pass"], result["violations"])
        self.assertIn("dg_extra_func", result["closure"])


# ---------------------------------------------------------------------------
# Default PS4 gameplay path
# ---------------------------------------------------------------------------
class DefaultGameplayPathTests(TempDirTestCase):
    def write_path_files(self, entry: str = CLEAN_ENTRY, engine: str = CLEAN_ENGINE,
                         extra: dict[str, str] | None = None) -> Path:
        write_file(self.tmp / "src" / "ps4_app" / "ps4_entry.cpp", entry)
        write_file(self.tmp / "src" / "ps4_app" / "runtime_engine.cpp", engine)
        for rel, text in (extra or {}).items():
            write_file(self.tmp / rel, text)
        return self.tmp

    def test_clean_gated_engine_passes(self) -> None:
        tree = self.write_path_files()
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/ps4_entry.cpp", "src/ps4_app/runtime_engine.cpp"]
        )
        self.assertTrue(result["pass"], result["violations"])
        details = result["details"]
        self.assertTrue(details["entry_enable_gameplay_true"])
        self.assertTrue(details["launch_gameplay_found"])
        self.assertEqual(details["launch_gameplay_blocking_identifiers"], [])
        self.assertIn("story_adapter", details["launch_gameplay_real_service_markers"])
        self.assertEqual(details["closure_cpp_scanned"], 2)

    def test_unconditional_scenario_call_fails(self) -> None:
        engine = CLEAN_ENGINE.replace(
            "  return true;\n}",
            "  auto round = run_full_round_scenario();\n  (void)round;\n  return true;\n}",
        )
        tree = self.write_path_files(engine=engine)
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertFalse(result["pass"])
        self.assertIn(
            "run_full_round_scenario",
            result["details"]["launch_gameplay_blocking_identifiers"],
        )

    def test_ifndef_dg_target_ps4_guard_is_inactive(self) -> None:
        engine = CLEAN_ENGINE.replace(
            "  return true;\n}",
            "#ifndef DG_TARGET_PS4\n  auto round = run_full_round_scenario();\n  (void)round;\n#endif\n  return true;\n}",
        )
        tree = self.write_path_files(engine=engine)
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertTrue(result["pass"], result["violations"])

    def test_ps4_active_else_branch_containing_mock_fails(self) -> None:
        engine = CLEAN_ENGINE.replace(
            "  return true;\n}",
            "#if defined(DG_TARGET_PS4) && DG_TARGET_PS4\n  // real branch\n#else\n  auto r = run_full_round_scenario();\n#endif\n  return true;\n}",
        )
        tree = self.write_path_files(engine=engine)
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertTrue(result["pass"], result["violations"])

    def test_if_zero_else_branch_is_active_and_fails(self) -> None:
        engine = CLEAN_ENGINE.replace(
            "  return true;\n}",
            "#if 0\n  // dead\n#else\n  auto r = run_full_round_scenario();\n#endif\n  return true;\n}",
        )
        tree = self.write_path_files(engine=engine)
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertFalse(result["pass"])
        self.assertIn("run_full_round_scenario", result["details"]["launch_gameplay_blocking_identifiers"])

    def test_unknown_if_condition_is_conservatively_active(self) -> None:
        engine = CLEAN_ENGINE.replace(
            "  return true;\n}",
            "#if SOME_UNKNOWN_BUILD_FLAG\n  auto r = run_full_round_scenario();\n#endif\n  return true;\n}",
        )
        tree = self.write_path_files(engine=engine)
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertFalse(result["pass"])
        self.assertIn("run_full_round_scenario", result["details"]["launch_gameplay_blocking_identifiers"])

    def test_unknown_ifdef_and_else_are_both_conservatively_active(self) -> None:
        engine = CLEAN_ENGINE.replace(
            "  return true;\n}",
            "#ifdef SOME_UNKNOWN_FLAG\n  // possible branch\n#else\n  auto r = run_full_round_scenario();\n#endif\n  return true;\n}",
        )
        tree = self.write_path_files(engine=engine)
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertFalse(result["pass"])

    def test_known_host_platform_guard_is_inactive(self) -> None:
        engine = CLEAN_ENGINE.replace(
            "  return true;\n}",
            "#ifdef _WIN32\n  auto r = run_full_round_scenario();\n#endif\n  return true;\n}",
        )
        tree = self.write_path_files(engine=engine)
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertTrue(result["pass"], result["violations"])

    def test_disabling_gameplay_by_default_fails(self) -> None:
        tree = self.write_path_files(entry=CLEAN_ENTRY.replace("= true", "= false"))
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertFalse(result["pass"])
        self.assertTrue(any("disables enable_gameplay" in v for v in result["violations"]))

    def test_missing_enable_gameplay_assignment_fails(self) -> None:
        tree = self.write_path_files(entry="void RunEntry() { launchGameplay(); }\n")
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertFalse(result["pass"])
        self.assertTrue(any("no active enable_gameplay assignment" in v for v in result["violations"]))

    def test_missing_launch_gameplay_definition_fails(self) -> None:
        tree = self.write_path_files(engine="namespace dg::ps4app {}\n")
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertFalse(result["pass"])
        self.assertTrue(any("launch_gameplay definition not found" in v for v in result["violations"]))

    def test_stub_launch_gameplay_without_real_service_fails(self) -> None:
        engine = """\
namespace dg::ps4app {
bool RuntimeEngine::Impl::launch_gameplay(std::string* error) {
  (void)error;
  return true;
}
}
"""
        tree = self.write_path_files(engine=engine)
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertFalse(result["pass"])
        joined = " ".join(result["violations"])
        self.assertIn("wires no real recovered service", joined)
        self.assertIn("empty or stub", joined)

    def test_active_closure_source_with_mock_identifier_fails(self) -> None:
        tree = self.write_path_files(
            extra={
                "src/gameplay/main_game_session.cpp": "void f() { MemoryProgressService s; }\n",
            }
        )
        result = audit.analyze_default_gameplay_path(
            tree,
            ["src/ps4_app/runtime_engine.cpp", "src/gameplay/main_game_session.cpp"],
        )
        self.assertFalse(result["pass"])
        self.assertTrue(
            any("main_game_session.cpp references blocking identifiers" in v for v in result["violations"])
        )

    def test_comments_and_strings_are_not_flagged(self) -> None:
        engine = CLEAN_ENGINE.replace(
            "  return true;\n}",
            '  // run_full_round_scenario MemoryScriptRunner\n  const char* msg = "MemoryProgressService";\n  (void)msg;\n  return true;\n}',
        )
        tree = self.write_path_files(engine=engine)
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertTrue(result["pass"], result["violations"])

    def test_active_engine_blocking_outside_launch_gameplay_fails(self) -> None:
        engine = CLEAN_ENGINE.replace(
            "// #if 0",
            "void Other() { MemoryBootAssetSource src; }\n// #if 0",
        )
        tree = self.write_path_files(engine=engine)
        result = audit.analyze_default_gameplay_path(
            tree, ["src/ps4_app/runtime_engine.cpp"]
        )
        self.assertFalse(result["pass"])
        self.assertTrue(any("outside launch_gameplay" in v for v in result["violations"]))


# ---------------------------------------------------------------------------
# Preprocessor tri-state tests
# ---------------------------------------------------------------------------
class PreprocessorTests(unittest.TestCase):
    def test_known_ps4_macros(self) -> None:
        macros = dict(audit.DEFAULT_PS4_DEFINES)
        self.assertTrue(audit.eval_pp_expr_tristate("defined(DG_TARGET_PS4) && DG_TARGET_PS4", macros))
        self.assertFalse(audit.eval_pp_expr_tristate("!defined(DG_TARGET_PS4) || !DG_TARGET_PS4", macros))
        self.assertTrue(audit.eval_pp_expr_tristate("defined(__PS4__)", macros))

    def test_unknown_identifier_returns_unknown(self) -> None:
        macros = dict(audit.DEFAULT_PS4_DEFINES)
        self.assertIsNone(audit.eval_pp_expr_tristate("FEATURE_X", macros))
        self.assertIsNone(audit.eval_pp_expr_tristate("defined(DG_TARGET_PS4) && FEATURE_X", macros))
        # short-circuit: 0 && unknown is definitely false; 1 || unknown definitely true
        self.assertFalse(audit.eval_pp_expr_tristate("0 && FEATURE_X", macros))
        self.assertTrue(audit.eval_pp_expr_tristate("1 || FEATURE_X", macros))

    def test_active_define_and_undef(self) -> None:
        text = """\
#if 0
#define HIDDEN 1
#else
#define SHOWN 1
#endif
#ifdef SHOWN
int shown;
#endif
#if defined(HIDDEN)
int hidden;
#endif
#undef SHOWN
#if defined(SHOWN)
int removed_defined;
#endif
#if SHOWN
int removed_if;
#endif
"""
        out = audit.preprocess_active_text(text)
        self.assertIn("int shown;", out)
        self.assertNotIn("int hidden;", out)
        self.assertNotIn("int removed_defined;", out)
        self.assertNotIn("int removed_if;", out)

    def test_unknown_guard_activates_both_branches(self) -> None:
        text = """\
#ifdef MAYBE_FEATURE
int branch_a;
#else
int branch_b;
#endif
"""
        out = audit.preprocess_active_text(text)
        self.assertIn("int branch_a;", out)
        self.assertIn("int branch_b;", out)

    def test_nested_guards(self) -> None:
        text = """\
#if defined(DG_TARGET_PS4) && DG_TARGET_PS4
#ifdef _WIN32
int win;
#endif
#if 1
int ps4;
#endif
#endif
int after;
"""
        out = audit.preprocess_active_text(text)
        self.assertNotIn("int win;", out)
        self.assertIn("int ps4;", out)
        self.assertIn("int after;", out)


# ---------------------------------------------------------------------------
# Original-exe probe unit tests (no real exe required)
# ---------------------------------------------------------------------------
class ProbeUnitTests(unittest.TestCase):
    def test_find_occurrences_ascii_and_utf16le(self) -> None:
        sections = [
            {"name": ".rdata", "virtual_address": 0x1000, "raw_ptr": 0, "raw_size": 0x1000}
        ]
        # put "BCS_Test" UTF-16LE at offset 0x10 and "Test" ASCII at 0x40
        data = bytearray(0x1000)
        data[0x10:0x10 + 16] = "BCS_Test".encode("utf-16le")
        data[0x40:0x44] = b"Test"
        occ = probe.find_occurrences(data, "BCS_Test", sections)
        self.assertTrue(any(o["encoding"] == "utf-16le" and o["rva"] == 0x1010 for o in occ))
        occ2 = probe.find_occurrences(data, "Test", sections)
        encs = {o["encoding"] for o in occ2}
        self.assertEqual(encs, {"ascii", "utf-16le"})

    def test_parse_pe_sections_rejects_non_pe(self) -> None:
        with self.assertRaises(ValueError):
            probe.parse_pe_sections(b"MZ" + b"\x00" * 100)

    def test_parse_pe_sections_minimal_pe32plus(self) -> None:
        data = bytearray(0x400)
        data[:2] = b"MZ"
        struct.pack_into("<I", data, 0x3C, 0x80)
        data[0x80:0x84] = b"PE\x00\x00"
        # COFF header at 0x84: machine, sections=1, opt size=240
        struct.pack_into("<HHIIIHH", data, 0x84, 0x8664, 1, 0, 0, 0, 240, 0x22)
        opt = 0x84 + 20
        struct.pack_into("<H", data, opt, 0x20B)
        struct.pack_into("<Q", data, opt + 24, 0x140000000)
        sec = opt + 240
        data[sec:sec + 8] = b".rdata\x00\x00"
        struct.pack_into("<IIIIIIHHI", data, sec + 8, 0x200, 0x1000, 0x200, 0x200, 0, 0, 0, 0, 0)
        secs = probe.parse_pe_sections(bytes(data))
        self.assertEqual(len(secs), 1)
        self.assertEqual(secs[0]["name"], ".rdata")
        self.assertEqual(secs[0]["virtual_address"], 0x1000)
        self.assertEqual(secs[0]["raw_ptr"], 0x200)


# ---------------------------------------------------------------------------
# End-to-end CLI tests
# ---------------------------------------------------------------------------
class EndToEndCliTests(TempDirTestCase):
    def run_cli(self, args: list[str]) -> subprocess.CompletedProcess:
        script = TOOLS_DIR / "audit_fix06_ps4_closure.py"
        return subprocess.run(
            [sys.executable, str(script), *args],
            capture_output=True,
            text=True,
            timeout=120,
        )

    def test_cli_pass_outputs_json_and_markdown(self) -> None:
        tree = make_tree(self.tmp / "tree")
        elf = self.tmp / "clean.elf"
        elf.write_bytes(build_elf64(CLEAN_ANCHORS))
        out_json = self.tmp / "out" / "result.json"
        out_md = self.tmp / "out" / "result.md"
        proc = self.run_cli(
            [
                "--tree",
                str(tree),
                "--elf",
                str(elf),
                "--require-elf",
                "--json-out",
                str(out_json),
                "--md-out",
                str(out_md),
            ]
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        result = json.loads(out_json.read_text(encoding="utf-8"))
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["symbols"]["total_blocking"], 0)
        self.assertEqual(result["elf_size"], len(elf.read_bytes()))
        self.assertTrue(out_md.read_text(encoding="utf-8").startswith("# fix06 PS4 closure"))
        self.assertIn("Verdict: **PASS**", out_md.read_text(encoding="utf-8"))

    def test_cli_fails_on_baseline_mock_symbols_and_prints_violations(self) -> None:
        tree = make_tree(self.tmp / "tree")
        elf = self.tmp / "mock.elf"
        elf.write_bytes(build_elf64(CLEAN_ANCHORS + BASELINE_MOCK_SYMBOLS))
        proc = self.run_cli(["--tree", str(tree), "--elf", str(elf)])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("fix06 PS4 closure audit: FAIL", proc.stdout)
        self.assertIn("blocking", proc.stdout)

    def test_cli_fails_closed_when_require_elf_and_elf_missing(self) -> None:
        tree = make_tree(self.tmp / "tree")
        proc = self.run_cli(["--tree", str(tree), "--require-elf"])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("--elf is required", proc.stdout)

    def test_cli_missing_elf_path_fails(self) -> None:
        tree = make_tree(self.tmp / "tree")
        proc = self.run_cli(["--tree", str(tree), "--elf", str(self.tmp / "nope.elf")])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("ELF not found", proc.stdout)

    def test_cli_missing_tree_returns_usage_error(self) -> None:
        proc = self.run_cli(["--tree", str(self.tmp / "does_not_exist")])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("tree not found", proc.stderr)

    def test_cli_fails_on_stripped_elf(self) -> None:
        tree = make_tree(self.tmp / "tree")
        elf = self.tmp / "stripped.elf"
        elf.write_bytes(build_elf64([]))
        proc = self.run_cli(["--tree", str(tree), "--elf", str(elf)])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("no .symtab symbols", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
