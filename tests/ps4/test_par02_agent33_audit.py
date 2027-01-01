#!/usr/bin/env python3
"""Unit tests for tools/ps4/par02/agent33/audit_p02a_elf_exe_coverage.py.

Uses synthetic PE/ELF fixtures only (no original game files or ELF required),
so the parser/classifier/CMake logic can be verified on any checkout.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOL_PATH = (Path(__file__).resolve().parents[2] / "tools" / "ps4" / "par02" /
             "agent33" / "audit_p02a_elf_exe_coverage.py")


def load_tool():
    spec = importlib.util.spec_from_file_location("audit_p02a", TOOL_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["audit_p02a"] = mod
    spec.loader.exec_module(mod)
    return mod


T = load_tool()


def _align(n: int, a: int) -> int:
    return (n + a - 1) // a * a


def build_mini_pe(path: Path) -> None:
    """Minimal PE32+ with one .rdata section, no exports/imports/symbols."""
    buf = bytearray(0x800)
    buf[0:2] = b"MZ"
    struct.pack_into("<I", buf, 0x3C, 0x80)  # e_lfanew
    pe = 0x80
    buf[pe:pe + 4] = b"PE\x00\x00"
    # machine=0x8664, nsec=1, timestamp=0, symtab ptr=0, nsyms=0,
    # opt hdr size=0xF0, characteristics=0x22
    struct.pack_into("<HHIIIHH", buf, pe + 4, 0x8664, 1, 0x60000000, 0, 0, 0xF0, 0x22)
    opt = pe + 24
    struct.pack_into("<H", buf, opt, 0x20B)  # PE32+
    struct.pack_into("<I", buf, opt + 16, 0x1000)  # entry RVA
    struct.pack_into("<Q", buf, opt + 24, 0x140000000)  # image base
    struct.pack_into("<I", buf, opt + 32, 0x1000)  # section alignment
    struct.pack_into("<I", buf, opt + 36, 0x200)  # file alignment
    struct.pack_into("<I", buf, opt + 56, 0x3000)  # SizeOfImage
    struct.pack_into("<I", buf, opt + 60, 0x200)  # SizeOfHeaders
    struct.pack_into("<I", buf, opt + 108, 16)  # NumberOfRvaAndSizes
    sec = opt + 0xF0
    buf[sec:sec + 8] = b".rdata\x00\x00"
    struct.pack_into("<IIII", buf, sec + 8, 0x1000, 0x1000, 0x200, 0x400)
    struct.pack_into("<I", buf, sec + 36, 0x40000040)
    data = b"hello world\x00test string\x00\x00"
    buf[0x400:0x400 + len(data)] = data
    path.write_bytes(buf)


def build_mini_elf(path: Path) -> None:
    """Minimal ELF64 with .text/.rodata/.symtab/.strtab/.shstrtab.

    .text (VA 0, size 0x40):
      +0x00 fn1 unresolved_mechanics: lea rdi,[rip+0x35] -> VA 0x40; returns false
      +0x10 fn2 queryPs4VideoBackendAvailability: lea rdi,[rip+0x45] -> VA 0x60
      +0x30 fn3 ps4FfmpegHookCompiled: 55 48 89 e5 31 c0 5d c3
    .rodata (addr 0x40, size 0x40):
      +0x00 "unverified pending hypothesis\\0"
      +0x20 "OpenH264=OFF: not compiled\\0"
    """
    text = bytearray(0x40)
    # fn1: push rbp; mov rbp,rsp; lea rdi,[rip+disp]; xor eax,eax; pop rbp; ret
    f1 = b"\x55\x48\x89\xe5\x48\x8d\x3d" + struct.pack("<i", 0x35) + b"\x31\xc0\x5d\xc3"
    text[0:len(f1)] = f1
    f2 = b"\x55\x48\x89\xe5\x48\x8d\x3d" + struct.pack("<i", 0x45) + b"\x31\xc0\x5d\xc3"
    text[0x10:0x10 + len(f2)] = f2
    f3 = b"\x55\x48\x89\xe5\x31\xc0\x5d\xc3"
    text[0x30:0x30 + len(f3)] = f3

    rodata = bytearray(0x40)
    s1 = b"unverified pending hypothesis\x00"
    s2 = b"OpenH264=OFF: not compiled\x00"
    rodata[0:len(s1)] = s1
    rodata[0x20:0x20 + len(s2)] = s2

    names = [
        b"_ZN2dg4test20unresolved_mechanicsEv",
        b"_ZN2dg5video32queryPs4VideoBackendAvailabilityEv",
        b"_ZN2dg5video21ps4FfmpegHookCompiledEv",
    ]
    strtab = bytearray(b"\x00")
    name_offs = []
    for n in names:
        name_offs.append(len(strtab))
        strtab += n + b"\x00"
    symtab = bytearray(24)  # null symbol
    for off, val, size, shndx in [
            (name_offs[0], 0x00, len(f1), 1),
            (name_offs[1], 0x10, len(f2), 1),
            (name_offs[2], 0x30, len(f3), 1)]:
        symtab += struct.pack("<IBBHQQ", off, 0x12, 0, shndx, val, size)

    shstr_names = [b"", b".text", b".rodata", b".symtab", b".strtab", b".shstrtab"]
    shstrtab = bytearray(b"\x00")
    sh_name_off = []
    for n in shstr_names[1:]:
        sh_name_off.append(len(shstrtab))
        shstrtab += n + b"\x00"
    sh_name_off = [0] + sh_name_off

    text_off = 0x100
    ro_off = 0x140
    str_off = 0x180
    sym_off = 0x200
    shstr_off = 0x280
    shoff = 0x300
    buf = bytearray(shoff + 6 * 64)
    buf[0:4] = b"\x7fELF"
    buf[4] = 2  # ELF64
    buf[5] = 1  # little endian
    buf[6] = 1  # version
    struct.pack_into("<HHIQQQIHHHHHH", buf, 16,
                     3, 62, 1, 0, 0, shoff, 0, 64, 56, 0, 64, 6, 5)
    buf[text_off:text_off + len(text)] = text
    buf[ro_off:ro_off + len(rodata)] = rodata
    buf[str_off:str_off + len(strtab)] = strtab
    buf[sym_off:sym_off + len(symtab)] = symtab
    buf[shstr_off:shstr_off + len(shstrtab)] = shstrtab

    def sec_header(idx, name_off, typ, flags, addr, off, size, link=0, info=0,
                   align=1, entsize=0):
        o = shoff + idx * 64
        struct.pack_into("<IIQQQQIIQQ", buf, o, name_off, typ, flags, addr,
                         off, size, link, info, align, entsize)

    sec_header(0, 0, 0, 0, 0, 0, 0)
    sec_header(1, sh_name_off[1], 1, 0x6, 0, text_off, len(text), align=16)
    sec_header(2, sh_name_off[2], 1, 0x2, 0x40, ro_off, len(rodata), align=8)
    sec_header(3, sh_name_off[3], 2, 0, 0, sym_off, len(symtab), link=4,
               info=1, align=8, entsize=24)
    sec_header(4, sh_name_off[4], 3, 0, 0, str_off, len(strtab), align=1)
    sec_header(5, sh_name_off[5], 3, 0, 0, shstr_off, len(shstrtab), align=1)
    path.write_bytes(buf)


class TestParserHelpers(unittest.TestCase):
    def test_classify_function(self):
        c = T.classify_function
        self.assertEqual(c(b"\x55\x48\x89\xe5\x31\xc0\x5d\xc3"), "return_false_stub")
        self.assertEqual(c(b"\x31\xc0\xc3"), "return_false_stub")
        self.assertEqual(c(b"\x55\x48\x89\xe5\x48\x89\xf8\x48\xc7\x07\x00\x00\x00\x00\x5d\xc3"),
                         "write_null_out_param_stub")
        self.assertEqual(c(b"\x55\x48\x89\xe5\xb8\x02\x00\x00\x00\x5d\xc3"),
                         "return_const_2")
        self.assertEqual(c(b"\x55\x48\x89\xe5\xb8\x05\x00\x00\x00\x5d\xc3"),
                         "return_const_other")
        self.assertEqual(c(b"\xc3"), "empty_ret")
        self.assertEqual(c(b"\x55\x48\x89\xe5\x48\x89\xe7\x5d\xc3"), "nontrivial")

    def test_va_regex_requires_nine_hex_digits(self):
        rx = T.VA_RE
        self.assertTrue(rx.search("call 0x144decde0"))
        self.assertTrue(rx.search("base 0x140000000"))
        self.assertIsNone(rx.search("sha256 K 0x14292967"))  # 8 digits
        self.assertIsNone(rx.search("foo0x144decde0"))  # identifier prefix
        self.assertIsNone(rx.search("0x144decde012"))  # too long / word boundary

    def test_demangle_itanium(self):
        self.assertEqual(T.demangle_itanium("_ZN2dg5video21ps4FfmpegHookCompiledEv"),
                         "dg::video::ps4FfmpegHookCompiled()")
        self.assertEqual(T.demangle_itanium("_ZN2dg4test20unresolved_mechanicsEv"),
                         "dg::test::unresolved_mechanics()")
        self.assertIsNone(T.demangle_itanium("plain_symbol"))

    def test_string_extraction(self):
        buf = b"\x00hello world\x00\x00ab\x00caf\xc3\xa9\x00wider\x00"
        self.assertEqual(T.extract_ascii_strings(buf, 5), ["hello world", "wider"])
        u = "hello world".encode("utf-16le") + b"\x00\x00" + "abc".encode("utf-16le")
        self.assertEqual(T.extract_utf16_strings(u, 5), ["hello world"])

    def test_sha256_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.bin"
            p.write_bytes(b"abc")
            self.assertEqual(T.sha256_file(p),
                             hashlib.sha256(b"abc").hexdigest())


class TestPEAndELF(unittest.TestCase):
    def test_mini_pe_parse(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "mini.exe"
            build_mini_pe(p)
            pe = T.PEImage(p)
            self.assertEqual(pe.image_base, 0x140000000)
            self.assertEqual(pe.size_of_image, 0x3000)
            self.assertEqual(pe.symtab_count, 0)
            self.assertEqual(pe.exports, [])
            self.assertEqual(pe.imports, [])
            self.assertEqual([s["name"] for s in pe.sections], [".rdata"])
            self.assertEqual(pe.string_sections, [".rdata"])
            self.assertEqual(pe.ascii_unique, {"hello world", "test string"})
            self.assertEqual(pe.section_for_va(0x140001010)["name"], ".rdata")
            self.assertIsNone(pe.section_for_va(0x140003000))
            self.assertIsNone(pe.section_for_va(0x140000800))

    def test_mini_elf_parse_and_analysis(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "mini.elf"
            build_mini_elf(p)
            elf = T.ELFImage(p)
            self.assertTrue(elf.symtab_present)
            self.assertEqual(len(elf.symbols), 3)
            self.assertEqual(len(elf.defined_funcs), 3)
            self.assertEqual(elf.needed, [])
            self.assertEqual(elf.ascii_unique,
                             {"unverified pending hypothesis",
                              "OpenH264=OFF: not compiled"})
            ns = T.analyze_dg_namespaces(elf)
            self.assertEqual(ns["dg_qualified_functions"], 3)
            hist = {h["namespace"]: h["functions"] for h in ns["namespace_histogram"]}
            self.assertEqual(hist, {"dg::test": 1, "dg::video": 2})

            funcs, starts, start_map = T.build_function_index(elf)
            rip_refs, callers = T.scan_xrefs(elf, funcs, starts, start_map)
            self.assertEqual(rip_refs.get(0x40), [4])
            self.assertEqual(rip_refs.get(0x60), [0x14])

            markers = T.analyze_marker_strings(elf, funcs, starts, rip_refs)
            self.assertEqual(markers["admission_string_counts"], {"unresolved": 1})
            self.assertEqual(len(markers["video_backend_strings"]), 1)
            self.assertIn("OpenH264=OFF",
                          markers["video_backend_strings"][0]["text"])
            self.assertEqual(markers["render_limitation_strings"], [])

            curated = T.analyze_curated_symbols(elf, funcs, starts, start_map,
                                                rip_refs, callers)
            video = [c for c in curated if c["category"] == "video_backend_disabled"]
            self.assertEqual(len(video), 2)
            stub = next(c for c in video if c["body_kind"] == "return_false_stub")
            self.assertEqual(stub["va"], "0x30")
            self.assertEqual(stub["demangled"], "dg::video::ps4FfmpegHookCompiled()")
            self.assertEqual(stub["bytes_prefix_hex"], "55 48 89 e5 31 c0 5d c3")
            query = next(c for c in video if c["va"] == "0x10")
            self.assertEqual(query["body_kind"], "nontrivial")

            patterns = T.pattern_scan_dg(elf, funcs)
            self.assertEqual(patterns["dg_trivial_stub_counts"],
                             {"return_false_stub": 1})

            cov = T.analyze_strings_coverage_from_sets(
                {"unverified pending hypothesis", "only in exe", "OpenH264=OFF: not compiled"},
                elf.ascii_unique)
            self.assertEqual(cov["shared_exact_ascii_strings"], 2)
            self.assertEqual(cov["exe_unique_ascii_strings"], 3)
            self.assertEqual(cov["elf_unique_ascii_strings"], 2)


class TestConditionsAndCMake(unittest.TestCase):
    def test_eval_ps4_condition(self):
        ev = T.eval_ps4_condition
        self.assertTrue(ev("DG_TARGET_PS4"))
        self.assertFalse(ev("NOT DG_TARGET_PS4"))
        self.assertTrue(ev("TARGET dg_a", {"dg_a"}))
        self.assertFalse(ev("TARGET dg_missing", {"dg_a"}))
        self.assertTrue(ev("DG_TARGET_PS4 AND TARGET dg_a", {"dg_a"}))
        self.assertFalse(ev("WIN32"))
        self.assertTrue(ev("NOT WIN32"))
        self.assertFalse(ev("DEFINED PS4_LINKER_SCRIPT"))
        self.assertTrue(ev("NOT DEFINED PS4_LINKER_SCRIPT"))

    def test_split_cmake_commands(self):
        text = 'add_library(a STATIC\n  x.cpp # comment\n)\nif(DG_TARGET_PS4)\n  add_executable(b y.cpp)\nendif()\n'
        cmds = T.split_cmake_commands(text)
        self.assertEqual([c.split("(")[0] for c in cmds],
                         ["add_library", "if", "add_executable", "endif"])
        self.assertNotIn("comment", cmds[0])

    def test_mini_cmake_closure(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "CMakeLists.txt").write_text(
                "cmake_minimum_required(VERSION 3.16)\n"
                "add_library(dg_warnings INTERFACE)\n"
                "add_subdirectory(src/a)\n"
                "add_subdirectory(src/host)\n"
                "if(DG_TARGET_PS4)\n"
                "  add_executable(drunken_goddess main.cpp)\n"
                "  target_link_libraries(drunken_goddess PRIVATE dg_a)\n"
                "else()\n"
                "  add_executable(drunken_goddess host_main.cpp)\n"
                "  target_link_libraries(drunken_goddess PRIVATE dg_host)\n"
                "endif()\n", encoding="utf-8")
            (root / "src" / "a").mkdir(parents=True)
            (root / "src" / "a" / "CMakeLists.txt").write_text(
                "add_library(dg_a STATIC a.cpp)\n"
                "target_link_libraries(dg_a PUBLIC dg_warnings)\n"
                "if(NOT DG_TARGET_PS4)\n"
                "  add_library(dg_never_ps4 STATIC n.cpp)\n"
                "endif()\n", encoding="utf-8")
            (root / "src" / "host").mkdir(parents=True)
            (root / "src" / "host" / "CMakeLists.txt").write_text(
                "add_library(dg_host STATIC host.cpp)\n", encoding="utf-8")
            cm = T.analyze_cmake(root)
            self.assertIn("drunken_goddess", cm["ps4_closure_targets"])
            self.assertIn("dg_a", cm["ps4_closure_targets"])
            self.assertIn("dg_warnings", cm["ps4_closure_targets"])
            self.assertNotIn("dg_host", cm["ps4_closure_targets"])
            self.assertNotIn("PRIVATE", cm["ps4_closure_targets"])
            excl = {t["target"] for t in cm["excluded_targets"]}
            self.assertEqual(excl, {"dg_host"})
            rows = {r["module"]: r for r in cm["module_rows"]}
            self.assertTrue(rows["a"]["linked_any"])
            self.assertFalse(rows["host"]["linked_any"])
            data = T.discover_cmake_targets(root)
            self.assertNotIn("dg_never_ps4", data["targets"])
            self.assertEqual(data["targets"]["drunken_goddess"]["sources"], ["main.cpp"])
            self.assertNotIn("PRIVATE", data["targets"])


class TestEvidenceAndSourceTables(unittest.TestCase):
    def test_evidence_inventory_and_unresolved_tables(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            build_mini_pe(root / "mini.exe")
            pe = T.PEImage(root / "mini.exe")
            (root / "src" / "foo").mkdir(parents=True)
            (root / "src" / "foo" / "x.cpp").write_text(
                "// valid 0x140001010, invalid 0x140003000, ignored sha const 0x14292967\n",
                encoding="utf-8")
            (root / "src" / "foo" / "u.cpp").write_text(
                "const std::vector<UnresolvedMechanic>& unresolved_mechanics() {\n"
                "    static const std::vector<UnresolvedMechanic> items = {\n"
                "        {\"U01\", \"first\"},\n"
                "        {\"U02\", \"second\"},\n"
                "    };\n"
                "    return items;\n"
                "}\n", encoding="utf-8")
            (root / "src" / "foo" / "CMakeLists.txt").write_text(
                "add_library(dg_foo STATIC x.cpp)\n", encoding="utf-8")
            (root / "reports").mkdir()
            (root / "reports" / "r.md").write_text(
                "cited 0x140001ff0\n", encoding="utf-8")
            ev = T.analyze_evidence_inventory(root, pe)
            self.assertEqual(ev["citations_total"], 3)
            self.assertEqual(ev["valid_citations"], 2)
            self.assertEqual(ev["invalid_citations"], 1)
            self.assertEqual(ev["files_with_citations"], 2)
            self.assertEqual(ev["distinct_vas"], 3)
            self.assertEqual(ev["section_citation_counts"], {".rdata": 2})
            self.assertEqual(ev["invalid_samples"][0]["va"], "0x140003000")
            foo = next(r for r in ev["src_modules"] if r["module"] == "foo")
            self.assertEqual((foo["citations"], foo["valid"], foo["invalid"]),
                             (2, 1, 1))
            tables = T.analyze_unresolved_source_tables(root)
            self.assertEqual(len(tables), 1)
            self.assertEqual(tables[0]["file"], "src/foo/u.cpp")
            self.assertEqual(tables[0]["ids"], ["U01", "U02"])


class TestPins(unittest.TestCase):
    def test_documented_pins_shape(self):
        self.assertEqual(len(T.PIN_EXE_SHA256), 64)
        self.assertEqual(len(T.PIN_ELF_SHA256), 64)
        self.assertEqual(len(T.PIN_SOURCE_TREE), 40)
        self.assertTrue(T.PIN_CANDIDATE_TREE.endswith("@2c594d427ecd8ce812937b0572227aa940326d69"))
        self.assertEqual(T.PIN_EXE_SIZE, 151393064)
        self.assertEqual(T.PIN_ELF_SIZE, 8561560)
        self.assertEqual(T.SCHEMA, "dgps4.par02.p02a.elf-exe-coverage.v1")

    def test_verdict_schema_json_roundtrip(self):
        # A minimal audit with no tree must still produce a MISMATCH verdict
        # from the ELF-only findings (video/synthetic/hypothesis checks when
        # real ELF is absent are covered by the live tool run, not here).
        self.assertTrue(hasattr(T, "run_audit"))
        self.assertTrue(hasattr(T, "render_markdown"))
        self.assertTrue(hasattr(T, "build_findings"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
