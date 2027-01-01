#!/usr/bin/env python3
"""P02-A audit: ELF symbol/function/string coverage vs original shipping exe.

Task: par02 row P02-A (agent-33 helper).  The original Windows shipping
executable is stripped (no COFF symbol table), so a literal exe-symbol vs
ELF-symbol name diff is impossible.  This tool therefore records hard,
reproducible evidence instead:

  * identity pins (SHA-256/size) of the original exe and the candidate ELF;
  * PE structure: sections, exports/imports, symbol-table absence, loaded
    string corpora (.rdata/.data);
  * ELF structure: loaded sections, dynamic NEEDED libraries, .symtab
    function counts, dg namespace histogram, missing module namespaces;
  * curated stub/hypothesis/mock/synthetic symbols with exact function bytes,
    trivial-body classification, heuristic call/rip/data-relocation xrefs;
  * curated admission/limitation strings that are actually referenced by
    compiled dg functions (RIP-relative lea/mov scan in .text);
  * loaded-string overlap and domain-token coverage exe vs ELF;
  * candidate-tree inventory of original-exe VA citations (9-hex-digit
    0x14xxxxxxx VAs validated against PE sections; SHA-256 8-digit constants
    such as 0x14292967 are excluded by construction), with per-src-module and
    top-dir counts;
  * PS4 link closure derived from CMakeLists (conditions evaluated for
    DG_TARGET_PS4=ON) to identify host-only modules whose exe-VA-backed logic
    is not linked into the PS4 ELF;
  * source cross-check of unresolved_mechanics() tables when --tree is given.

This is a static host-side audit.  It does not run the ELF on a PS4 console.

Usage:
  python tools/ps4/par02/agent33/audit_p02a_elf_exe_coverage.py \
      --original-exe <PUKEY_...-Win64-Shipping.exe> \
      --elf <a44_final_p95p87_elf.elf> \
      --tree <candidate-source-tree> \
      --out-dir reports/evidence/par02/agent33
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import os
import re
import struct
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

SCHEMA = "dgps4.par02.p02a.elf-exe-coverage.v1"

PIN_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
PIN_EXE_SIZE = 151393064
PIN_ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
PIN_ELF_SIZE = 8561560
PIN_SOURCE_TREE = "5ad3c14af19980e608cbaf7f840f82773c52d967"
PIN_CANDIDATE_TREE = "origin/agent-2/p95@2c594d427ecd8ce812937b0572227aa940326d69"

CMAKE_KEYWORDS = {
    "PRIVATE", "PUBLIC", "INTERFACE", "LINK_PRIVATE", "LINK_PUBLIC",
    "LINK_INTERFACE_LIBRARIES", "STATIC", "SHARED", "MODULE", "OBJECT",
    "ALIAS", "IMPORTED", "GLOBAL", "EXCLUDE_FROM_ALL",
}
SCAN_TOP_DIRS = ["src", "analysis", "tools", "reports", "tests", "docs", "schemas"]
SCAN_EXTS = {
    ".cpp", ".cc", ".c", ".h", ".hpp", ".hh", ".md", ".json", ".py", ".txt",
    ".csv", ".yaml", ".yml", ".cmake",
}

# Original-exe VAs are image-base 0x140000000 + RVA, i.e. exactly nine hex
# digits beginning with "14" for this binary (SizeOfImage 0x93de000).  The
# bounded pattern deliberately rejects 8-digit 0x14xxxxxx constants (e.g.
# SHA-256 K constants 0x14292967 in sha256.cpp / trace_json.cpp).
VA_RE = re.compile(r"(?<![0-9A-Za-z_])0x14[0-9a-fA-F]{7}\b")

CURATED_SYMBOLS = [
    ("video_backend_disabled",
     r"ps4FfmpegHookCompiled|createPs4FfmpegDecodeHook|ps4OpenH264HookCompiled|"
     r"createPs4OpenH264DecodeHook|queryPs4VideoBackendAvailability|"
     r"createPs4VideoDecodeHook|selectPs4DecodeBackend|Ps4VideoBackendAvailability"),
    ("hypothesis_flag", r"cumulative_xp_is_hypothesis"),
    ("hypothesis_formula", r"skill_draw_weight_hypothesis"),
    ("fallback_constant", r"game_level_victory_coin_multiplier_fallback"),
    ("bar_fallback", r"fallback_slot_strong|fallback_pattern"),
    ("mock_provider", r"MockConditionProvider"),
    ("synthetic_boot_media", r"SyntheticBootMediaPlayer"),
    ("synthetic_ui_builder", r"SyntheticBuilder|build_synthetic_screen"),
    ("memory_script_runner", r"MemoryScriptRunner"),
    ("memory_services",
     r"Memory(?:Progress|Presentation|SearchMode|MapNavigation|GameMenu)Service|"
     r"MemoryBootAssetSource|MemoryBootSaveStore"),
]

ADMISSION_RE = re.compile(
    r"hypothes|unverified|invented|not traced|not implemented|not emulated|"
    r"\bpending\b|capture pending|\bblocked\b", re.I)
BENIGN_PLACEHOLDER_RE = re.compile(r"placeholder", re.I)
VIDEO_LIMIT_RE = re.compile(
    r"OPENH264=OFF|not compiled|no PS4 decode backend|no software decoder|"
    r"hardware-videodec2|software fallback", re.I)
RENDER_LIMIT_RE = re.compile(
    r"not implemented|capture is not implemented|are tiled", re.I)
SYNTHETIC_TEXT_RE = re.compile(r"synthetic|mock", re.I)

TOKENS = [
    "EventScript", "Bacchus", "Fam", "Drink", "Skill", "Search", "Widget",
    "Movie", "Localize", "/Game", "Boot.umap", "CS_EVENT", "app0", "shader",
    "OpenH264", "FFmpeg", "T_PRERENDER", "Gnm", "sceGnm", "Save", "Result",
    "Overkill", "FamSkill", "Unreal", "Gameplay", "Blueprint", "UMG",
    "SaveGame", "Audio", "Cue", "Video", "Frame", "logo",
]


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def u16(buf: bytes, off: int) -> int:
    return struct.unpack_from("<H", buf, off)[0]


def u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def s32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<i", buf, off)[0]


def read_cstr(buf: bytes, off: int, limit: int = 512) -> str | None:
    if off < 0 or off >= len(buf):
        return None
    end = buf.find(b"\x00", off, min(len(buf), off + limit))
    if end < 0:
        return None
    return buf[off:end].decode("latin-1")


def extract_ascii_strings(buf: bytes, min_len: int = 5) -> list[str]:
    pat = re.compile(rb"[\x20-\x7e]{%d,}" % min_len)
    return [m.group().decode("latin-1") for m in pat.finditer(buf)]


def extract_utf16_strings(buf: bytes, min_len: int = 5) -> list[str]:
    pat = re.compile(rb"(?:[\x20-\x7e]\x00){%d,}" % min_len)
    out = []
    for m in pat.finditer(buf):
        out.append(m.group().decode("utf-16le", errors="ignore"))
    return out


def classify_function(body: bytes) -> str:
    """Classify exact function bytes; only unambiguous trivial bodies match."""
    b = body
    if b.startswith(b"\x55\x48\x89\xe5"):  # push rbp; mov rbp,rsp
        b = b[4:]
    if b.endswith(b"\x5d\xc3"):  # pop rbp; ret
        b = b[:-2]
    elif b.endswith(b"\xc3"):
        b = b[:-1]
    if b in (b"\x31\xc0", b"\x33\xc0"):
        return "return_false_stub"
    if len(b) == 5 and b[0] == 0xB8:
        val = int.from_bytes(b[1:], "little", signed=True)
        return "return_const_2" if val == 2 else "return_const_other"
    if b == b"\x48\x89\xf8\x48\xc7\x07\x00\x00\x00\x00":
        return "write_null_out_param_stub"
    if b == b"":
        return "empty_ret"
    return "nontrivial"


def demangle_itanium(name: str) -> str | None:
    """Small Itanium subset for dg:: nested names (display only)."""
    if not name.startswith("_Z"):
        return None
    s = name[2:]
    if not s.startswith("N"):
        return None
    s = s[1:]
    if s.startswith("K"):
        s = s[1:]
    comps: list[str] = []
    while s and s[0] != "E":
        if s.startswith("St"):
            comps.append("std")
            s = s[2:]
            continue
        if s[0] == "B":  # ABI tag
            s = s[1:]
            m = re.match(r"\d+", s)
            if not m:
                break
            s = s[m.end() + int(m.group()):]
            continue
        m = re.match(r"(\d+)", s)
        if not m:
            break
        n = int(m.group(1))
        s = s[m.end():]
        if len(s) < n:
            break
        comps.append(s[:n])
        s = s[n:]
        if s.startswith("I"):
            break  # template args: display without args
    if not comps:
        return None
    return "::".join(comps) + "()"


# ---------------------------------------------------------------------------
# PE parser
# ---------------------------------------------------------------------------

class PEImage:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        d = self.data
        if d[:2] != b"MZ":
            raise ValueError("not a PE file (missing MZ)")
        lfanew = u32(d, 0x3C)
        if d[lfanew:lfanew + 4] != b"PE\x00\x00":
            raise ValueError("not a PE file (missing PE signature)")
        (self.machine, nsec, self.timestamp, self.symtab_ptr, self.symtab_count,
         opt_size, self.characteristics) = struct.unpack_from("<HHIIIHH", d, lfanew + 4)
        opt = lfanew + 24
        self.opt_magic = u16(d, opt)
        if self.opt_magic != 0x20B:
            raise ValueError("expected PE32+ optional header")
        self.image_base = struct.unpack_from("<Q", d, opt + 24)[0]
        self.section_alignment = u32(d, opt + 32)
        self.file_alignment = u32(d, opt + 36)
        self.size_of_image = u32(d, opt + 56)
        self.size_of_headers = u32(d, opt + 60)
        self.checksum = u32(d, opt + 64)
        self.entry_rva = u32(d, opt + 16)
        self.num_rva_sizes = u32(d, opt + 108)
        dd = opt + 112
        self.dirs = []
        for i in range(min(self.num_rva_sizes, 16)):
            rva, size = struct.unpack_from("<II", d, dd + i * 8)
            self.dirs.append({"index": i, "rva": rva, "size": size})
        self.sections = []
        sec_off = opt + opt_size
        for i in range(nsec):
            o = sec_off + i * 40
            name = d[o:o + 8].rstrip(b"\x00").decode("latin-1")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", d, o + 8)
            chars = u32(d, o + 36)
            self.sections.append({
                "name": name, "vaddr": vaddr, "vsize": vsize,
                "raw_ptr": rptr, "raw_size": rsize, "characteristics": chars,
            })
        self._parse_exports()
        self._parse_imports()
        self._parse_strings()

    def rva_to_off(self, rva: int, need_size: int = 1) -> int | None:
        for s in self.sections:
            span = max(s["vsize"], s["raw_size"])
            if s["vaddr"] <= rva < s["vaddr"] + span:
                delta = rva - s["vaddr"]
                if delta + need_size <= s["raw_size"]:
                    return s["raw_ptr"] + delta
                return None
        return None

    def section_for_va(self, va: int) -> dict | None:
        rva = va - self.image_base
        if rva < 0 or rva >= self.size_of_image:
            return None
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["raw_size"]):
                return s
        return None

    def _parse_exports(self):
        self.export_dll = None
        self.exports = []
        info = dict(self.dirs[0])
        if info["rva"] == 0:
            return
        eo = self.rva_to_off(info["rva"], 40)
        if eo is None:
            return
        (chars, ts, maj, minv, name_rva, base, nfuncs, nnames,
         addr_funcs, addr_names, addr_ords) = struct.unpack_from("<IIHHIIIIIII", self.data, eo)
        self.export_dll = read_cstr(self.data, self.rva_to_off(name_rva, 2) or -1)
        for i in range(nnames):
            nr_off = self.rva_to_off(addr_names + i * 4, 4)
            if nr_off is None:
                break
            nr = u32(self.data, nr_off)
            no = self.rva_to_off(nr, 2)
            nm = read_cstr(self.data, no) if no is not None else None
            if nm:
                self.exports.append(nm)

    def _parse_imports(self):
        self.imports = []
        self.import_dlls = []
        info = dict(self.dirs[1])
        if info["rva"] == 0:
            return
        io = self.rva_to_off(info["rva"], 20)
        while io is not None:
            oft, td, fc, name_rva, ft = struct.unpack_from("<IIIII", self.data, io)
            if name_rva == 0:
                break
            no = self.rva_to_off(name_rva, 2)
            dll = read_cstr(self.data, no) if no is not None else None
            if dll is None:
                break
            self.import_dlls.append(dll)
            thunk_rva = oft or ft
            th = self.rva_to_off(thunk_rva, 8)
            k = 0
            while th is not None:
                ent = struct.unpack_from("<Q", self.data, th + 8 * k)[0]
                if ent == 0:
                    break
                if ent >> 63:
                    sym = "ord_%d" % (ent & 0xFFFF)
                else:
                    so = self.rva_to_off(ent & 0x7FFFFFFF, 3)
                    sym = (read_cstr(self.data, so + 2) if so is not None else None)
                    if sym is None:
                        sym = "unreadable_0x%x" % (ent & 0x7FFFFFFF)
                self.imports.append({"dll": dll, "symbol": sym})
                k += 1
            io += 20

    def _parse_strings(self):
        buf = b""
        sections_used = []
        for s in self.sections:
            if s["name"] in (".rdata", ".data"):
                buf += self.data[s["raw_ptr"]:s["raw_ptr"] + s["raw_size"]] + b"\x00"
                sections_used.append(s["name"])
        self.string_sections = sections_used
        self.ascii_strings = extract_ascii_strings(buf, 5)
        self.utf16_strings = extract_utf16_strings(buf, 5)
        self.ascii_unique = set(self.ascii_strings)
        self.utf16_unique = set(self.utf16_strings)


# ---------------------------------------------------------------------------
# ELF parser
# ---------------------------------------------------------------------------

class ELFImage:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        d = self.data
        if d[:4] != b"\x7fELF" or d[4] != 2 or d[5] != 1:
            raise ValueError("expected ELF64 little-endian")
        (self.e_type, self.e_machine, self.e_version, self.e_entry,
         self.e_phoff, self.e_shoff, self.e_flags, self.e_ehsize,
         self.e_phentsize, self.e_phnum, self.e_shentsize, self.e_shnum,
         self.e_shstrndx) = struct.unpack_from("<HHIQQQIHHHHHH", d, 16)
        self.phdrs = []
        for i in range(self.e_phnum):
            o = self.e_phoff + i * self.e_phentsize
            p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = \
                struct.unpack_from("<IIQQQQQQ", d, o)
            self.phdrs.append({
                "type": p_type, "flags": p_flags, "offset": p_offset,
                "vaddr": p_vaddr, "filesz": p_filesz, "memsz": p_memsz,
            })
        raw_secs = []
        for i in range(self.e_shnum):
            o = self.e_shoff + i * self.e_shentsize
            (name_off, typ, flags, addr, offset, size, link, info,
             align, entsize) = struct.unpack_from("<IIQQQQIIQQ", d, o)
            raw_secs.append({
                "index": i, "name_off": name_off, "type": typ, "flags": flags,
                "addr": addr, "offset": offset, "size": size, "link": link,
                "info": info, "align": align, "entsize": entsize,
            })
        shstr = raw_secs[self.e_shstrndx]
        shstr_data = d[shstr["offset"]:shstr["offset"] + shstr["size"]]
        for s in raw_secs:
            off = s["name_off"]
            end = shstr_data.find(b"\x00", off)
            s["name"] = shstr_data[off:end if end >= 0 else None].decode("latin-1")
        self.sections = raw_secs
        self.by_name = {s["name"]: s for s in raw_secs}
        self.loads = [p for p in self.phdrs if p["type"] == 1]
        self.needed = self._parse_needed()
        self._parse_symbols()
        self._parse_relocs()
        self._parse_strings()

    def section(self, name: str) -> dict | None:
        return self.by_name.get(name)

    def _parse_needed(self) -> list[str]:
        dyn = self.section(".dynamic")
        dstr = self.section(".dynstr")
        if not dyn or not dstr:
            return []
        out = []
        dstr_data = self.data[dstr["offset"]:dstr["offset"] + dstr["size"]]
        off = dyn["offset"]
        end = off + dyn["size"]
        while off + 16 <= end:
            tag, val = struct.unpack_from("<qQ", self.data, off)
            if tag == 0:
                break
            if tag == 1:
                s = read_cstr(dstr_data, val)
                if s:
                    out.append(s)
            off += 16
        return out

    def _parse_symbols(self):
        self.symbols = []
        self.symtab_present = False
        symtab = self.section(".symtab")
        strtab = self.section(".strtab")
        if symtab and strtab:
            self.symtab_present = True
            sd = self.data[strtab["offset"]:strtab["offset"] + strtab["size"]]
            for i in range(symtab["size"] // 24):
                no, info, other, shndx, val, sz = struct.unpack_from(
                    "<IBBHQQ", self.data, symtab["offset"] + i * 24)
                if no == 0:
                    continue
                nm = read_cstr(sd, no)
                if nm is None:
                    continue
                self.symbols.append({
                    "name": nm, "type": info & 0xF, "bind": info >> 4,
                    "shndx": shndx, "value": val, "size": sz,
                })
        # dynamic symbol table (for completeness / UND imports)
        self.dynsyms = []
        dynsym = self.section(".dynsym")
        dynstr = self.section(".dynstr")
        if dynsym and dynstr:
            dd = self.data[dynstr["offset"]:dynstr["offset"] + dynstr["size"]]
            for i in range(dynsym["size"] // 24):
                no, info, other, shndx, val, sz = struct.unpack_from(
                    "<IBBHQQ", self.data, dynsym["offset"] + i * 24)
                if no == 0:
                    continue
                nm = read_cstr(dd, no)
                if nm is None:
                    continue
                self.dynsyms.append({
                    "name": nm, "type": info & 0xF, "bind": info >> 4,
                    "shndx": shndx, "value": val, "size": sz,
                })
        self.defined_funcs = [s for s in self.symbols
                              if s["type"] == 2 and s["shndx"] != 0]
        self.undef_symbols = [s for s in self.symbols if s["shndx"] == 0]

    def _parse_relocs(self):
        """Parse .rela.dyn R_X86_64_RELATIVE addends (function/data ptr refs)."""
        self.rela_dyn = []
        sec = self.section(".rela.dyn")
        if not sec:
            return
        for i in range(sec["size"] // 24):
            off, info, addend = struct.unpack_from("<QQq", self.data, sec["offset"] + i * 24)
            self.rela_dyn.append({
                "offset": off, "type": info & 0xFFFFFFFF, "sym": info >> 32,
                "addend": addend,
            })

    def _parse_strings(self):
        self.string_sections = [".rodata", ".data.rel.ro", ".data"]
        self.loaded_data_ranges = []
        buf = b""
        for name in self.string_sections:
            s = self.section(name)
            if not s:
                continue
            self.loaded_data_ranges.append((s["addr"], s["addr"] + s["size"],
                                            s["offset"], name))
            buf += self.data[s["offset"]:s["offset"] + s["size"]] + b"\x00"
        self.ascii_strings = extract_ascii_strings(buf, 5)
        self.utf16_strings = extract_utf16_strings(buf, 5)
        self.ascii_unique = set(self.ascii_strings)
        self.utf16_unique = set(self.utf16_strings)

    def va_to_off(self, va: int) -> tuple[int, str] | None:
        for a, b, off, name in self.loaded_data_ranges:
            if a <= va < b:
                return off + (va - a), name
        return None

    def section_of_va(self, va: int) -> dict | None:
        for s in self.sections:
            if not (s["flags"] & 0x2) or s["type"] == 8:
                continue
            if s["addr"] <= va < s["addr"] + s["size"]:
                return s
        return None

    def text_bytes(self) -> bytes:
        t = self.section(".text")
        return self.data[t["offset"]:t["offset"] + t["size"]]


# ---------------------------------------------------------------------------
# ELF analysis helpers
# ---------------------------------------------------------------------------

def build_function_index(elf: ELFImage):
    funcs = sorted(
        [s for s in elf.defined_funcs if s["size"] > 0 and s["name"]],
        key=lambda s: (s["value"], s["name"]))
    starts = [f["value"] for f in funcs]
    start_map = {}
    for f in funcs:
        start_map.setdefault(f["value"], f)
    return funcs, starts, start_map


def fn_at(starts, funcs, va):
    i = bisect.bisect_right(starts, va) - 1
    if i >= 0 and funcs[i]["value"] <= va < funcs[i]["value"] + funcs[i]["size"]:
        return funcs[i]
    return None


def scan_xrefs(elf: ELFImage, funcs, starts, start_map):
    """Heuristic byte scan for RIP-relative mem refs and direct E8 calls."""
    tb = elf.text_bytes()
    text_va = elf.section(".text")["addr"]
    rip_refs = defaultdict(list)  # target_va -> [instr_va]
    for m in re.finditer(rb"[\x48\x4c][\x8d\x8b][\x05\x0d\x15\x1d\x25\x2d\x35\x3d]", tb):
        pos = m.start()
        if pos + 7 > len(tb):
            continue
        disp = struct.unpack_from("<i", tb, pos + 3)[0]
        target = text_va + pos + 7 + disp
        rip_refs[target].append(text_va + pos)
    callers = defaultdict(list)  # target_va -> [caller fn va]
    for m in re.finditer(rb"\xe8", tb):
        pos = m.start()
        if pos + 5 > len(tb):
            continue
        rel = struct.unpack_from("<i", tb, pos + 1)[0]
        target = text_va + pos + 5 + rel
        if target in start_map:
            caller = fn_at(starts, funcs, text_va + pos)
            callers[target].append(caller["value"] if caller else text_va + pos)
    return rip_refs, callers


def analyze_dg_namespaces(elf: ELFImage) -> dict:
    ns_counter = Counter()
    dg_symbols = 0
    total_defined_funcs = 0
    for s in elf.defined_funcs:
        total_defined_funcs += 1
        nm = s["name"]
        if not (nm.startswith("_ZN2dg") or nm.startswith("_ZNK2dg")):
            continue
        dg_symbols += 1
        dm = demangle_itanium(nm)
        if dm and dm.startswith("dg::"):
            parts = dm[:-2].split("::") if dm.endswith("()") else dm.split("::")
            if len(parts) >= 3:
                key = "dg::" + parts[1]
            else:
                key = "dg"
            ns_counter[key] += 1
        else:
            ns_counter["dg::(undecoded)"] += 1
    hist = [{"namespace": k, "functions": v} for k, v in ns_counter.most_common()]
    probes = [
        "settings_ui", "scoring_ui", "dg::slice", "boot_harness", "host_av",
        "playthrough", "dg::perf", "PauseMenuController", "SettingsUiController",
        "SettingsOptions", "recovered_result_composition", "VerticalSlice",
    ]
    probe_counts = {}
    all_names = [s["name"] for s in elf.symbols]
    for p in probes:
        probe_counts[p] = sum(1 for n in all_names if p in n)
    return {
        "defined_functions_total": total_defined_funcs,
        "dg_qualified_functions": dg_symbols,
        "namespace_histogram": hist,
        "probe_symbols": probe_counts,
    }


def analyze_curated_symbols(elf: ELFImage, funcs, starts, start_map,
                            rip_refs, callers) -> list[dict]:
    text = elf.section(".text")
    tb = elf.text_bytes()
    text_va = text["addr"]
    loaded_raw = b""
    for name in (".rodata", ".data.rel.ro", ".data"):
        s = elf.section(name)
        if s:
            loaded_raw += elf.data[s["offset"]:s["offset"] + s["size"]]
    reloc_addends = Counter()
    for r in elf.rela_dyn:
        if r["type"] == 8 and r["addend"] > 0:
            reloc_addends[r["addend"]] += 1
    out = []
    seen = set()  # (category, va): de-duplicate C1/C2 ctor aliases and templates
    for category, pattern in CURATED_SYMBOLS:
        rx = re.compile(pattern)
        for f in funcs:
            nm = f["name"]
            # Only top-level dg:: symbols; exclude std::__1 template instantiations
            # whose mangled names merely contain a dg type argument.
            if not (nm.startswith("_ZN2dg") or nm.startswith("_ZNK2dg")
                    or nm.startswith("_ZZN2dg") or nm.startswith("_ZNK2dg")):
                continue
            if not rx.search(nm):
                continue
            key = (category, f["value"])
            if key in seen:
                continue
            seen.add(key)
            off = f["value"] - text_va
            body = tb[off:off + f["size"]] if 0 <= off < len(tb) else b""
            kind = classify_function(body)
            call_sites = callers.get(f["value"], [])
            caller_names = []
            for cva in call_sites[:5]:
                cf = fn_at(starts, funcs, cva)
                caller_names.append({
                    "va": "0x%x" % cva,
                    "name": cf["name"] if cf else None,
                })
            raw_ptr = loaded_raw.count(struct.pack("<Q", f["value"]))
            out.append({
                "category": category,
                "name": nm,
                "demangled": demangle_itanium(nm),
                "va": "0x%x" % f["value"],
                "size": f["size"],
                "body_kind": kind,
                "bytes_prefix_hex": body[:24].hex(" "),
                "call_xrefs_heuristic": len(call_sites),
                "caller_samples": caller_names,
                "reloc_pointer_refs": reloc_addends.get(f["value"], 0),
                "raw_pointer_occurrences": raw_ptr,
                "rip_refs": len(rip_refs.get(f["value"], [])),
            })
    out.sort(key=lambda e: (e["category"], int(e["va"], 16)))
    return out


def pattern_scan_dg(elf: ELFImage, funcs) -> dict:
    tb = elf.text_bytes()
    text_va = elf.section(".text")["addr"]
    counts = Counter()
    dg_hits = defaultdict(list)
    for f in funcs:
        off = f["value"] - text_va
        if off < 0 or off + f["size"] > len(tb):
            continue
        kind = classify_function(tb[off:off + f["size"]])
        counts[kind] += 1
        if kind in ("return_false_stub", "write_null_out_param_stub", "return_const_2"):
            if "2dg" in f["name"]:
                dg_hits[kind].append({
                    "va": "0x%x" % f["value"],
                    "size": f["size"],
                    "name": f["name"],
                    "demangled": demangle_itanium(f["name"]),
                })
    return {
        "all_defined_functions_by_kind": dict(sorted(counts.items())),
        "dg_trivial_stub_candidates": {
            k: v[:120] for k, v in sorted(dg_hits.items())
        },
        "dg_trivial_stub_counts": {k: len(v) for k, v in sorted(dg_hits.items())},
    }


def collect_string_refs(elf: ELFImage, funcs, starts, rip_refs):
    """Yield (va, text, [fn symbols]) for referenced loaded C strings."""
    out = []
    for va, instrs in rip_refs.items():
        mapped = elf.va_to_off(va)
        if not mapped:
            continue
        off, _sec = mapped
        end = elf.data.find(b"\x00", off, min(len(elf.data), off + 400))
        if end < 0:
            continue
        raw = elf.data[off:end]
        if len(raw) < 5:
            continue
        if any(c < 0x20 or c > 0x7E for c in raw):
            continue
        fns = []
        seen_fn = set()
        for ins in instrs:
            f = fn_at(starts, funcs, ins)
            if f and f["value"] not in seen_fn and "2dg" in f["name"]:
                seen_fn.add(f["value"])
                fns.append(f)
        if not fns:
            continue
        out.append((va, raw.decode("latin-1"), fns))
    out.sort(key=lambda x: x[0])
    return out


def analyze_marker_strings(elf, funcs, starts, rip_refs) -> dict:
    refs = collect_string_refs(elf, funcs, starts, rip_refs)
    admissions = defaultdict(list)
    video = []
    render = []
    synthetic = []
    synthetic_benign = []
    placeholder_benign = 0
    seen_keys = set()
    for va, text, fns in refs:
        fn_names = [f["name"] for f in fns]
        entry = {
            "va": "0x%x" % va,
            "text": text[:300],
            "functions": fn_names[:4],
        }
        if BENIGN_PLACEHOLDER_RE.search(text) and any(
                ("4text" in n or "loc_ui" in n) for n in fn_names):
            placeholder_benign += 1
        unm = [n for n in fn_names if "unresolved_mechanics" in n]
        if unm and ADMISSION_RE.search(text):
            key = (va, text)
            if key not in seen_keys:
                seen_keys.add(key)
                group = "unresolved"
                n0 = unm[0]
                if "bar" in n0:
                    group = "bar"
                elif "scoring" in n0:
                    group = "scoring"
                elif "search" in n0:
                    group = "search"
                admissions[group].append(entry)
        if any(re.search(r"Ps4Video|Ps4Decode|selectPs4DecodeBackend|VideoBackend",
                         n) for n in fn_names) and VIDEO_LIMIT_RE.search(text):
            if (va, text) not in seen_keys:
                seen_keys.add((va, text))
                video.append(entry)
        if any("Ps4GnmDeviceImpl" in n for n in fn_names) and RENDER_LIMIT_RE.search(text):
            if (va, text) not in seen_keys:
                seen_keys.add((va, text))
                render.append(entry)
        if any(re.search(r"Synthetic|MockConditionProvider", n) for n in fn_names):
            if SYNTHETIC_TEXT_RE.search(text):
                if (va, text) not in seen_keys:
                    seen_keys.add((va, text))
                    synthetic.append(entry)
            else:
                synthetic_benign.append(entry)
    return {
        "admission_strings_by_group": {k: v for k, v in sorted(admissions.items())},
        "admission_string_counts": {k: len(v) for k, v in sorted(admissions.items())},
        "video_backend_strings": video,
        "render_limitation_strings": render,
        "synthetic_or_mock_strings": synthetic,
        "synthetic_other_string_ref_count": len(synthetic_benign),
        "benign_placeholder_formatting_strings": placeholder_benign,
    }


def analyze_strings_coverage_from_sets(exe_unique: set[str],
                                       elf_unique: set[str]) -> dict:
    """Exact/casefold ASCII overlap between two loaded-string sets."""
    shared = sorted(exe_unique & elf_unique, key=lambda s: (-len(s), s))
    norm_shared = {s.lower() for s in exe_unique} & {s.lower() for s in elf_unique}
    return {
        "exe_unique_ascii_strings": len(exe_unique),
        "elf_unique_ascii_strings": len(elf_unique),
        "shared_exact_ascii_strings": len(shared),
        "shared_ascii_ratio_of_elf": round(
            len(shared) / max(1, len(elf_unique)), 4),
        "shared_casefold_unique_count": len(norm_shared),
        "shared_ascii_sample_top40": [
            {"len": len(s), "text": s[:200]} for s in shared[:40]
        ],
    }


def analyze_strings_coverage(exe: PEImage, elf: ELFImage) -> dict:
    ea = exe.ascii_unique
    ee = elf.ascii_unique
    shared = sorted(ea & ee, key=lambda s: (-len(s), s))
    token_rows = []
    for tok in TOKENS:
        exe_n = sum(1 for s in ea if tok in s)
        elf_n = sum(1 for s in ee if tok in s)
        shared_n = sum(1 for s in shared if tok in s)
        token_rows.append({
            "token": tok, "exe_strings": exe_n, "elf_strings": elf_n,
            "shared_exact_strings": shared_n,
        })
    base = analyze_strings_coverage_from_sets(ea, ee)
    return {
        "exe_loaded_ascii_strings": len(exe.ascii_strings),
        "exe_unique_ascii_strings": base["exe_unique_ascii_strings"],
        "elf_loaded_ascii_strings": len(elf.ascii_strings),
        "elf_unique_ascii_strings": base["elf_unique_ascii_strings"],
        "shared_exact_ascii_strings": base["shared_exact_ascii_strings"],
        "shared_ascii_ratio_of_elf": base["shared_ascii_ratio_of_elf"],
        "shared_casefold_unique_count": base["shared_casefold_unique_count"],
        "exe_loaded_utf16_strings": len(exe.utf16_strings),
        "exe_unique_utf16_strings": len(exe.utf16_unique),
        "elf_loaded_utf16_strings": len(elf.utf16_strings),
        "shared_exact_utf16_strings": len(exe.utf16_unique & elf.utf16_unique),
        "shared_ascii_sample_top40": base["shared_ascii_sample_top40"],
        "token_table": token_rows,
    }


# ---------------------------------------------------------------------------
# CMake link closure
# ---------------------------------------------------------------------------

def _strip_cmake_comment(line: str) -> str:
    out = []
    in_quote = False
    for ch in line:
        if ch == '"':
            in_quote = not in_quote
        if ch == '#' and not in_quote:
            break
        out.append(ch)
    return "".join(out)


def _paren_balance(text: str) -> int:
    bal = 0
    in_quote = False
    for ch in text:
        if ch == '"':
            in_quote = not in_quote
        elif not in_quote:
            if ch == '(':
                bal += 1
            elif ch == ')':
                bal -= 1
    return bal


def split_cmake_commands(text: str) -> list[str]:
    cmds = []
    buf = ""
    for raw in text.splitlines():
        line = _strip_cmake_comment(raw).strip()
        if not line:
            continue
        buf = (buf + " " + line).strip() if buf else line
        if "(" in buf and _paren_balance(buf) <= 0:
            cmds.append(buf)
            buf = ""
    if buf:
        cmds.append(buf)
    return cmds


def eval_ps4_condition(cond: str, known_targets: set[str] | None = None) -> bool:
    """Evaluate CMake conditions for a DG_TARGET_PS4=ON configure.

    Ordering matters for `if(TARGET x)`: known_targets accumulates targets as
    CMakeLists files are processed in add_subdirectory order.
    """
    known = known_targets or set()
    c = cond.strip()
    if " OR " in c:
        return any(eval_ps4_condition(x, known) for x in c.split(" OR "))
    if " AND " in c:
        return all(eval_ps4_condition(x, known) for x in c.split(" AND "))
    neg = False
    if c.startswith("NOT "):
        neg = True
        c = c[4:].strip()
    if c == "DG_TARGET_PS4":
        r = True
    elif c.startswith("TARGET "):
        r = c[7:].strip() in known
    elif c.startswith("CMAKE_SOURCE_DIR") or c.startswith("CMAKE_CURRENT_SOURCE_DIR"):
        r = False
    elif c.startswith("DEFINED ") or c.startswith("EXISTS "):
        r = False
    elif c in ("WIN32", "MSVC", "APPLE", "UNIX", "ANDROID", "DG_VIDEO_PS4_ORBIS",
               "DG_VIDEO_ENABLE_OPENH264", "DG_VIDEO_ENABLE_FFMPEG"):
        r = False
    else:
        r = False
    return (not r) if neg else r


def _cmd_args(cmd: str) -> tuple[str, str]:
    i = cmd.find("(")
    if i < 0:
        return cmd.strip().lower(), ""
    name = cmd[:i].strip().lower()
    body = cmd[i + 1:]
    if body.endswith(")"):
        body = body[:-1]
    return name, body


def _resolve_source(token: str, cmake_dir: Path, tree: Path) -> str:
    token = token.strip('"')
    p1 = (cmake_dir / token)
    try:
        rel = p1.resolve().relative_to(tree.resolve())
        return rel.as_posix()
    except Exception:
        return token.replace("\\", "/")


def _expand_tokens(tokens: list[str], variables: dict[str, list[str]]) -> list[str]:
    out = []
    for tok in tokens:
        t = tok.strip('"')
        m = re.fullmatch(r"\$\{([A-Za-z0-9_]+)\}", t)
        if m:
            out.extend(variables.get(m.group(1), []))
        elif "$" not in t:
            out.append(t)
    return out


def discover_cmake_targets(tree: Path) -> dict:
    """Parse CMake target graph in add_subdirectory order (DG_TARGET_PS4=ON)."""
    tree = tree.resolve()
    targets: dict[str, dict] = {}
    aliases: dict[str, str] = {}
    variables: dict[str, list[str]] = {}
    processed_files: list[str] = []

    def known_targets() -> set[str]:
        return set(targets.keys()) | set(aliases.keys())

    def snapshot_links() -> None:
        for t in targets.values():
            t["links"] = [aliases.get(x, x) for x in t["links"]]

    def process_file(cm: Path) -> None:
        try:
            text = cm.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        try:
            rel_cm = cm.resolve().relative_to(tree).as_posix()
        except Exception:
            rel_cm = cm.name
        processed_files.append(rel_cm)
        cmake_dir = cm.parent
        # block stack entries: [parent_active, branch_taken, active]
        stack: list[list[bool]] = []

        def active() -> bool:
            return all(b[2] for b in stack)

        for cmd in split_cmake_commands(text):
            name, body = _cmd_args(cmd)
            raw_args = body.replace("(", " ").replace(")", " ").split()
            if name == "if":
                parent = active()
                cond = eval_ps4_condition(body, known_targets())
                stack.append([parent, cond, parent and cond])
                continue
            if name == "elseif":
                if stack:
                    parent, taken, _ = stack[-1]
                    cond = eval_ps4_condition(body, known_targets())
                    cur = parent and not taken and cond
                    stack[-1] = [parent, taken or cond, cur]
                continue
            if name == "else":
                if stack:
                    parent, taken, _ = stack[-1]
                    stack[-1] = [parent, True, parent and not taken]
                continue
            if name == "endif":
                if stack:
                    stack.pop()
                continue
            if not active():
                continue
            args = _expand_tokens(raw_args, variables)
            if name == "set":
                if len(raw_args) >= 1 and not raw_args[0].startswith("$"):
                    vals = _expand_tokens(raw_args[1:], variables)
                    vals = [v for v in vals if v not in ("CACHE", "PARENT_SCOPE", "FORCE")]
                    variables[raw_args[0]] = vals
                continue
            if name == "add_subdirectory":
                if not raw_args:
                    continue
                d = raw_args[0].strip('"')
                if "$" in d:
                    continue
                sub_dir = (cmake_dir / d).resolve()
                try:
                    sub_dir.relative_to(tree)
                except ValueError:
                    continue
                # Only the src tree is relevant to the PS4 link closure.
                if not (sub_dir == tree / "src" or str(sub_dir).startswith(str(tree / "src") + os.sep)):
                    continue
                sub_cm = sub_dir / "CMakeLists.txt"
                if sub_cm.exists():
                    process_file(sub_cm)
                continue
            if name in ("add_library", "add_executable"):
                if not args:
                    continue
                tname = args[0]
                if tname.startswith("${"):
                    continue
                rest = args[1:]
                if name == "add_library" and rest and rest[0] == "ALIAS" and len(rest) >= 2:
                    aliases[tname] = rest[1]
                    continue
                kind = "library" if name == "add_library" else "executable"
                if rest and rest[0] in ("STATIC", "SHARED", "MODULE", "OBJECT", "INTERFACE"):
                    kind = rest[0]
                    rest = rest[1:]
                srcs = [t for t in rest if re.search(r"\.(cpp|cc|c|h|hpp)$", t)]
                t = targets.setdefault(tname, {
                    "kind": kind, "defined_in": rel_cm, "sources": [],
                    "links": [],
                })
                t["kind"] = kind
                t["defined_in"] = rel_cm
                for s in srcs:
                    r = _resolve_source(s, cmake_dir, tree)
                    if r not in t["sources"]:
                        t["sources"].append(r)
            elif name == "target_sources":
                if not args or args[0].startswith("${") or args[0] in CMAKE_KEYWORDS:
                    continue
                t = targets.setdefault(args[0], {
                    "kind": "library", "defined_in": "(referenced)",
                    "sources": [], "links": [],
                })
                for tok in args[1:]:
                    if re.search(r"\.(cpp|cc|c|h|hpp)$", tok):
                        r = _resolve_source(tok, cmake_dir, tree)
                        if r not in t["sources"]:
                            t["sources"].append(r)
            elif name == "target_link_libraries":
                if not args or args[0].startswith("${") or args[0] in CMAKE_KEYWORDS:
                    continue
                t = targets.setdefault(args[0], {
                    "kind": "library", "defined_in": "(referenced)",
                    "sources": [], "links": [],
                })
                for tok in args[1:]:
                    if tok in ("PRIVATE", "PUBLIC", "INTERFACE", "LINK_PRIVATE", "LINK_PUBLIC"):
                        continue
                    if "$" in tok or tok.startswith("$<"):
                        continue
                    if tok not in t["links"]:
                        t["links"].append(tok)

    root_cm = tree / "CMakeLists.txt"
    if root_cm.exists():
        process_file(root_cm)
    snapshot_links()
    return {"targets": targets, "aliases": aliases,
            "cmake_files": processed_files}


def compute_closure(targets: dict, root_target: str) -> list[str]:
    seen = set()
    order = []
    q = deque([root_target])
    while q:
        t = q.popleft()
        if t in seen or t not in targets:
            continue
        seen.add(t)
        order.append(t)
        for dep in targets[t]["links"]:
            if dep not in seen:
                q.append(dep)
    return sorted(order)


def analyze_cmake(tree: Path) -> dict:
    data = discover_cmake_targets(tree)
    targets = data["targets"]
    closure = compute_closure(targets, "drunken_goddess")
    closure_set = set(closure)
    # module map by CMakeLists location
    module_targets = defaultdict(list)
    for tname, t in targets.items():
        d = t["defined_in"]
        m = re.match(r"src/([^/]+)/(?:.*/)?CMakeLists\.txt$", d)
        if m:
            module_targets[m.group(1)].append(tname)
        elif d == "src/CMakeLists.txt":
            module_targets["(src/CMakeLists root)"].append(tname)
        elif d == "CMakeLists.txt":
            module_targets["(root)"].append(tname)
        elif d == "(referenced)":
            module_targets["(referenced-only)"].append(tname)
    module_rows = []
    for mod in sorted(module_targets):
        tnames = sorted(module_targets[mod])
        linked = [t for t in tnames if t in closure_set]
        excluded = [t for t in tnames if t not in closure_set]
        srcs = sorted({s for t in tnames for s in targets[t]["sources"]})
        module_rows.append({
            "module": mod,
            "targets": tnames,
            "linked_targets": linked,
            "excluded_targets": excluded,
            "linked_any": bool(linked),
            "source_files": len(srcs),
        })
    excluded_targets = []
    for tname in sorted(targets):
        if tname in closure_set or tname in ("drunken_goddess",):
            continue
        t = targets[tname]
        excluded_targets.append({
            "target": tname, "kind": t["kind"], "defined_in": t["defined_in"],
            "source_count": len(t["sources"]),
        })
    return {
        "target_count": len(targets),
        "closure_root": "drunken_goddess",
        "ps4_closure_targets": closure,
        "closure_size": len(closure),
        "excluded_targets": excluded_targets,
        "module_rows": module_rows,
    }


# ---------------------------------------------------------------------------
# Evidence inventory
# ---------------------------------------------------------------------------

def analyze_evidence_inventory(tree: Path, pe: PEImage) -> dict:
    tree = tree.resolve()
    top_stats = {}
    src_mod = defaultdict(lambda: {"files": 0, "files_with_citations": 0,
                                   "citations": 0, "distinct_vas": set(),
                                   "valid": 0, "invalid": 0})
    va_counts = Counter()
    va_files = defaultdict(set)
    invalid_samples = []
    section_counts = Counter()
    total_files_scanned = 0
    total_citations = 0
    files_with = 0
    distinct_vas = set()
    for top in SCAN_TOP_DIRS:
        base = tree / top
        st = {"files": 0, "files_with_citations": 0, "citations": 0,
              "distinct_vas": set(), "valid": 0, "invalid": 0}
        if not base.exists():
            top_stats[top] = {"files": 0, "files_with_citations": 0,
                              "citations": 0, "distinct_vas": 0,
                              "valid": 0, "invalid": 0}
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix.lower() not in SCAN_EXTS:
                continue
            if path.name == "CMakeLists.txt":
                continue
            rel = path.relative_to(tree).as_posix()
            if "/.git/" in "/" + rel:
                continue
            try:
                if path.stat().st_size > 8 * 1024 * 1024:
                    continue
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            st["files"] += 1
            total_files_scanned += 1
            hits = [m.group(0) for m in VA_RE.finditer(text)]
            if top == "src":
                parts = rel.split("/")
                mod = parts[1] if len(parts) >= 2 else "(src root)"
                src_mod[mod]["files"] += 1
            if not hits:
                continue
            st["files_with_citations"] += 1
            files_with += 1
            st["citations"] += len(hits)
            total_citations += len(hits)
            file_valid = 0
            for h in hits:
                va = int(h, 16)
                distinct_vas.add(va)
                va_counts[va] += 1
                va_files[va].add(rel)
                sec = pe.section_for_va(va)
                if va == pe.image_base:
                    # Image-base reference (module base, RVA 0): valid PE address
                    # but not inside a named section.
                    st["valid"] += 1
                    st["distinct_vas"].add(va)
                    section_counts["(image_base)"] += 1
                    file_valid += 1
                elif sec is None:
                    st["invalid"] += 1
                    if len(invalid_samples) < 50:
                        invalid_samples.append({"va": h, "file": rel})
                else:
                    st["valid"] += 1
                    st["distinct_vas"].add(va)
                    section_counts[sec["name"]] += 1
                    file_valid += 1
                if top == "src":
                    parts = rel.split("/")
                    mod = parts[1] if len(parts) >= 2 else "(src root)"
                    src_mod[mod]["citations"] += 1
                    src_mod[mod]["distinct_vas"].add(va)
                    if sec is None:
                        src_mod[mod]["invalid"] += 1
                    else:
                        src_mod[mod]["valid"] += 1
            if top == "src" and file_valid:
                parts = rel.split("/")
                mod = parts[1] if len(parts) >= 2 else "(src root)"
                src_mod[mod]["files_with_citations"] += 1
        top_stats[top] = {
            "files": st["files"],
            "files_with_citations": st["files_with_citations"],
            "citations": st["citations"],
            "distinct_vas": len(st["distinct_vas"]),
            "valid": st["valid"], "invalid": st["invalid"],
        }
    src_rows = []
    for mod in sorted(src_mod):
        s = src_mod[mod]
        src_rows.append({
            "module": mod, "files": s["files"],
            "files_with_citations": s["files_with_citations"],
            "citations": s["citations"],
            "distinct_vas": len(s["distinct_vas"]),
            "valid": s["valid"], "invalid": s["invalid"],
        })
    top_vas = []
    for va, cnt in va_counts.most_common(20):
        sec = pe.section_for_va(va)
        top_vas.append({
            "va": "0x%x" % va, "citations": cnt,
            "section": sec["name"] if sec else None,
            "sample_files": sorted(va_files[va])[:3],
        })
    return {
        "regex": r"(?<![0-9A-Za-z_])0x14[0-9a-fA-F]{7}\b",
        "scan_top_dirs": SCAN_TOP_DIRS,
        "files_scanned": total_files_scanned,
        "files_with_citations": files_with,
        "citations_total": total_citations,
        "distinct_vas": len(distinct_vas),
        "valid_citations": total_citations - sum(
            v["invalid"] for v in top_stats.values()),
        "invalid_citations": sum(v["invalid"] for v in top_stats.values()),
        "section_citation_counts": dict(sorted(section_counts.items())),
        "invalid_samples": invalid_samples,
        "top_dirs": top_stats,
        "src_modules": src_rows,
        "top_cited_vas": top_vas,
    }


def analyze_unresolved_source_tables(tree: Path) -> list[dict]:
    rows = []
    tree = tree.resolve()
    pat_fn = re.compile(
        r"const std::vector<UnresolvedMechanic>& unresolved_mechanics\(\)\s*\{(.*?)\n\}",
        re.S)
    pat_id = re.compile(r'\{\s*"([A-Z]+\d+)"\s*,\s*"')
    for path in sorted((tree / "src").rglob("*.cpp")):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "unresolved_mechanics" not in text:
            continue
        m = pat_fn.search(text)
        if not m:
            continue
        ids = pat_id.findall(m.group(1))
        rows.append({
            "file": path.relative_to(tree).as_posix(),
            "entries": len(ids),
            "ids": ids,
        })
    return rows


# ---------------------------------------------------------------------------
# Findings & verdict
# ---------------------------------------------------------------------------

def build_findings(identity, pe_summary, elf_summary, curated, patterns,
                   markers, strings_cov, evidence, cmake, unresolved_src,
                   tree_provided) -> dict:
    findings = []
    findings.append({
        "id": "P02A-01",
        "status": "LIMITATION",
        "title": "Original shipping exe is stripped: literal exe-vs-ELF symbol-name diff impossible",
        "detail": (
            "PE PointerToSymbolTable=0x%x NumberOfSymbols=%d; exports=%d (middleware only); "
            "imports=%d from %d DLLs. Coverage is therefore measured by PE section/VA "
            "validation, loaded string/token overlap, ELF namespace inventory and recovered "
            "exe-VA citations in the candidate tree, not by symbol-name equality."
            % (pe_summary["coff_symbol_table_rva"], pe_summary["coff_symbol_count"],
               pe_summary["export_count"], pe_summary["import_count"],
               pe_summary["import_dll_count"])),
    })
    video_syms = [s for s in curated if s["category"] == "video_backend_disabled"]
    stub_video = [s for s in video_syms if s["body_kind"] in
                  ("return_false_stub", "write_null_out_param_stub")]
    findings.append({
        "id": "P02A-02",
        "status": "MISMATCH",
        "title": "Candidate ELF has no compiled video decode backend",
        "detail": (
            "%d curated video-backend symbols; %d are exact return-false / null-writer stubs "
            "(ps4FfmpegHookCompiled, createPs4FfmpegDecodeHook, ps4OpenH264HookCompiled, "
            "createPs4OpenH264DecodeHook). queryPs4VideoBackendAvailability references %d "
            "disabled-backend strings (DG_VIDEO_ENABLE_OPENH264=OFF, FFmpeg hook not compiled), "
            "and selectPs4DecodeBackend reports no software decoder / hardware-videodec2 not enabled."
            % (len(video_syms), len(stub_video), len(markers["video_backend_strings"]))),
        "evidence": {
            "symbols": [{"va": s["va"], "name": s["name"],
                         "body_kind": s["body_kind"],
                         "bytes": s["bytes_prefix_hex"]}
                        for s in video_syms],
            "strings": [{"va": s["va"], "text": s["text"]}
                        for s in markers["video_backend_strings"]],
        },
    })
    mem_syms = [s for s in curated if s["category"] in
                ("memory_script_runner", "memory_services", "mock_provider",
                 "synthetic_boot_media", "synthetic_ui_builder")]
    mem_by_cat = Counter(s["category"] for s in mem_syms)
    boot_media_reloc = sum(s["reloc_pointer_refs"] for s in mem_syms
                           if s["category"] == "synthetic_boot_media")
    mem_repr = []
    for cat in sorted(mem_by_cat):
        group = [s for s in mem_syms if s["category"] == cat]
        for s in group[:8]:
            mem_repr.append({
                "category": s["category"], "va": s["va"], "name": s["name"],
                "size": s["size"], "body_kind": s["body_kind"],
                "call_xrefs_heuristic": s["call_xrefs_heuristic"],
                "reloc_pointer_refs": s["reloc_pointer_refs"],
            })
    findings.append({
        "id": "P02A-03",
        "status": "MISMATCH",
        "title": "Synthetic/mock service implementations are compiled into the PS4 ELF and substitute for original runtime providers",
        "detail": (
            "%d dg-qualified curated mock/synthetic/memory-service symbols in .symtab (%s). "
            "SyntheticBootMediaPlayer symbols carry %d R_X86_64_RELATIVE relocation refs "
            "(vtable/typeinfo) and BootFlow() installs SyntheticBootMediaPlayer when no media "
            "dependency is bound; MockConditionProvider, SyntheticBuilder, MemoryScriptRunner "
            "and Memory*Service classes are compiled in. The PS4 RuntimeEngine default "
            "(enable_gameplay=true) runs run_full_round_scenario(), whose SessionDependencies "
            "bind MemoryScriptRunner(true) and Memory*Service adapters (source cross-check, "
            "see audit report)."
            % (len(mem_syms), dict(sorted(mem_by_cat.items())), boot_media_reloc)),
        "evidence": {
            "symbol_counts_by_category": dict(sorted(mem_by_cat.items())),
            "representative_symbols": mem_repr,
            "synthetic_mock_strings": markers["synthetic_or_mock_strings"],
        },
    })
    unr_total = sum(r["entries"] for r in unresolved_src) if unresolved_src else None
    admission_total = sum(markers["admission_string_counts"].values())
    findings.append({
        "id": "P02A-04",
        "status": "MISMATCH",
        "title": "ELF embeds unresolved_mechanics() admission tables and hypothesis/fallback functions",
        "detail": (
            "ELF compiles unresolved_mechanics() for gameplay bar/scoring/search; %d referenced "
            "admission strings match pending/hypothesis/unverified/invented/blocked/not-implemented "
            "keywords (%s). Source table entry count=%s (scoring/bar/search). Hypothesis/fallback "
            "symbols compiled: cumulative_xp_is_hypothesis(), skill_draw_weight_hypothesis(), "
            "game_level_victory_coin_multiplier_fallback() (returns 2), fallback_slot_strong(), "
            "fallback_pattern()."
            % (admission_total, markers["admission_string_counts"],
               unr_total if unr_total is not None else "n/a (tree not given)")),
        "evidence": {
            "source_unresolved_tables": unresolved_src,
            "admission_strings": markers["admission_strings_by_group"],
            "curated_hypothesis_fallback": [
                {"va": s["va"], "name": s["name"], "category": s["category"],
                 "body_kind": s["body_kind"], "bytes": s["bytes_prefix_hex"]}
                for s in curated if s["category"] in
                ("hypothesis_flag", "hypothesis_formula", "fallback_constant", "bar_fallback")
            ],
        },
    })
    unlinked_citing = []
    for row in evidence["src_modules"]:
        mod = row["module"]
        module_row = next((m for m in cmake["module_rows"] if m["module"] == mod), None)
        if row["citations"] > 0 and module_row and not module_row["linked_any"]:
            unlinked_citing.append({
                "module": mod, "citations": row["citations"],
                "distinct_vas": row["distinct_vas"],
                "files_with_citations": row["files_with_citations"],
                "excluded_targets": module_row["excluded_targets"],
            })
    findings.append({
        "id": "P02A-05",
        "status": "MISMATCH",
        "title": "Host-only src modules with original-exe VA citations are outside the PS4 link closure",
        "detail": (
            "CMake PS4 closure from drunken_goddess has %d targets; excluded targets=%d. "
            "Modules with exe-VA citations but no linked target: %s. "
            "Probe symbols in ELF: settings_ui=%d, scoring_ui=%d, boot_harness=%d."
            % (cmake["closure_size"], len(cmake["excluded_targets"]),
               [u["module"] for u in unlinked_citing],
               elf_summary["probe_symbols"]["settings_ui"],
               elf_summary["probe_symbols"]["scoring_ui"],
               elf_summary["probe_symbols"]["boot_harness"])),
        "evidence": {"unlinked_citing_modules": unlinked_citing,
                     "excluded_targets": cmake["excluded_targets"]},
    })
    findings.append({
        "id": "P02A-06",
        "status": "MISMATCH",
        "title": "Render device limitations compiled into ELF (GNM capture/MSAA not implemented)",
        "detail": ("%d render limitation strings referenced by Ps4GnmDeviceImpl: %s"
                   % (len(markers["render_limitation_strings"]),
                      [s["text"][:90] for s in markers["render_limitation_strings"]])),
        "evidence": {"strings": markers["render_limitation_strings"]},
    })
    findings.append({
        "id": "P02A-07",
        "status": "INFO",
        "title": "Loaded string overlap is low; ELF strings are port-authored error/format text plus recovered identifiers",
        "detail": (
            "exe loaded ASCII unique=%d (UTF-16 unique=%d); ELF loaded ASCII unique=%d; "
            "exact ASCII overlap=%d (%.2f%% of ELF unique); casefold overlap=%d. "
            "Shared strings are dominated by recovered UEnum/asset identifiers. "
            "Token coverage table in evidence."
            % (strings_cov["exe_unique_ascii_strings"],
               strings_cov["exe_unique_utf16_strings"],
               strings_cov["elf_unique_ascii_strings"],
               strings_cov["shared_exact_ascii_strings"],
               100.0 * strings_cov["shared_ascii_ratio_of_elf"],
               strings_cov["shared_casefold_unique_count"])),
    })
    ev_status = "PASS" if evidence["invalid_citations"] == 0 else "WARN"
    findings.append({
        "id": "P02A-08",
        "status": ev_status,
        "title": "Candidate-tree exe-VA citations validate against PE sections",
        "detail": (
            "%d files with citations (%d scanned), %d citations, %d distinct 9-hex-digit VAs; "
            "valid=%d invalid=%d. Section distribution: %s."
            % (evidence["files_with_citations"], evidence["files_scanned"],
               evidence["citations_total"], evidence["distinct_vas"],
               evidence["valid_citations"], evidence["invalid_citations"],
               evidence["section_citation_counts"])),
    })
    statuses = [f["status"] for f in findings]
    verdict = "MISMATCH" if "MISMATCH" in statuses else (
        "BLOCKED" if "BLOCKED" in statuses else "PASS")
    return {"verdict": verdict, "findings": findings}


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------

def _md_escape(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def render_markdown(result: dict) -> str:
    L = []
    a = L.append
    ident = result["identity"]
    a("# P02-A - ELF symbol/function/string coverage vs original shipping exe")
    a("")
    a("Schema: `%s`" % result["schema"])
    a("")
    a("## Verdict")
    a("")
    a("**%s** - candidate ELF `a1b86d9f...` contains confirmed disabled/stub video backend "
      "code, compiled-in synthetic/mock services, embedded unresolved-mechanics admission "
      "tables, and host-only modules with exe-VA-backed logic outside the PS4 link closure."
      % result["verdict"]["verdict"])
    a("")
    a("| id | status | finding |")
    a("|---|---|---|")
    for f in result["verdict"]["findings"]:
        a("| %s | %s | %s |" % (f["id"], f["status"], _md_escape(f["title"])))
    a("")
    a("## Inputs / identity")
    a("")
    a("| input | path | size | sha256 | pin match |")
    a("|---|---|---:|---|---|")
    for k in ("original_exe", "candidate_elf"):
        i = ident[k]
        a("| %s | `%s` | %d | `%s` | %s |" % (
            k, i["path"], i["size"], i["sha256"], "yes" if i["pin_match"] else "NO"))
    a("")
    a("Candidate source tree: `%s`; source pin %s; candidate pin %s."
      % (ident["tree"]["path"], PIN_SOURCE_TREE, PIN_CANDIDATE_TREE))
    a("")

    pe = result["pe"]
    a("## 1. Original exe structure (PE32+)")
    a("")
    a("- Machine `0x%x`, `.text` RVA `0x%x`, SizeOfImage `0x%x`, entry RVA `0x%x`; "
      "PointerToSymbolTable=`0x%x`, NumberOfSymbols=%d (stripped)."
      % (pe["machine"], pe["text_rva"], pe["size_of_image"], pe["entry_rva"],
         pe["coff_symbol_table_rva"], pe["coff_symbol_count"]))
    a("- Exports: %d (%s) - middleware/plugin exports only; no game/engine symbols."
      % (pe["export_count"], ", ".join(pe["exports"][:12]) + (" ..." if pe["export_count"] > 12 else "")))
    a("- Imports: %d symbols from %d DLLs."
      % (pe["import_count"], pe["import_dll_count"]))
    a("- Loaded string corpus from sections %s: ASCII %d (unique %d), UTF-16LE %d (unique %d)."
      % (pe["string_sections"], pe["ascii_strings"], pe["ascii_unique"],
         pe["utf16_strings"], pe["utf16_unique"]))
    a("")
    a("| PE section | RVA | vsize | raw ptr | raw size |")
    a("|---|---:|---:|---:|---:|")
    for s in pe["sections"]:
        a("| %s | 0x%x | 0x%x | 0x%x | 0x%x |" % (
            s["name"], s["vaddr"], s["vsize"], s["raw_ptr"], s["raw_size"]))
    a("")

    el = result["elf"]
    a("## 2. Candidate ELF structure and symbols")
    a("")
    a("- ELF64 ET_DYN x86-64 PIE, entry `0x%x`, sections=%d, PT_LOAD=%d."
      % (el["entry"], el["sections"], el["pt_load_count"]))
    a("- Loaded sections: %s."
      % ", ".join("%s addr=0x%x size=0x%x off=0x%x" % (
          s["name"], s["addr"], s["size"], s["offset"]) for s in el["loaded_sections"]))
    a("- NEEDED libraries: %s." % ", ".join(el["needed"]))
    a("- `.symtab`: %d symbols (defined FUNC=%d, undefined=%d); `.dynsym`: %d; "
      "dg-qualified functions=%d."
      % (el["symtab_symbols"], el["defined_functions"], el["undefined_symbols"],
         el["dynsym_symbols"], el["dg_qualified_functions"]))
    a("- dg namespace histogram: %s."
      % ", ".join("%s=%d" % (h["namespace"], h["functions"])
                  for h in el["namespace_histogram"]))
    a("- Namespace probes (symbol-name substring counts): %s."
      % ", ".join("%s=%d" % (k, v) for k, v in el["probe_symbols"].items()))
    a("")
    a("### Curated stub / hypothesis / mock / synthetic symbols")
    a("")
    a("| category | va | size | body kind | call xrefs* | reloc ptrs | raw ptrs | symbol |")
    a("|---|---|---:|---|---:|---:|---:|---|")
    by_cat = defaultdict(list)
    for s in result["curated_symbols"]:
        by_cat[s["category"]].append(s)
    for cat in sorted(by_cat):
        group = by_cat[cat]
        shown = group if cat != "memory_services" else group[:20]
        for s in shown:
            a("| %s | %s | %d | %s | %d | %d | %d | `%s` |" % (
                s["category"], s["va"], s["size"], s["body_kind"],
                s["call_xrefs_heuristic"], s["reloc_pointer_refs"],
                s["raw_pointer_occurrences"], _md_escape(s["demangled"] or s["name"])))
        if len(shown) < len(group):
            a("| %s | ... | | | | | | %d more symbols in JSON evidence |" % (
                cat, len(group) - len(shown)))
    a("")
    a("\\* Call xrefs are a heuristic byte scan for `E8 rel32` targets; reloc ptrs are "
      "`R_X86_64_RELATIVE` addends in `.rela.dyn` (vtable/function-pointer refs); raw ptrs "
      "are literal 8-byte VA occurrences in loaded data.")
    a("")
    a("### Binary trivial-body scan (all defined functions)")
    a("")
    a("| body kind | count |")
    a("|---|---:|")
    for k, v in result["pattern_scan"]["all_defined_functions_by_kind"].items():
        a("| %s | %d |" % (k, v))
    a("")
    a("dg-qualified trivial stub candidates: %s."
      % result["pattern_scan"]["dg_trivial_stub_counts"])
    for kind, items in result["pattern_scan"]["dg_trivial_stub_candidates"].items():
        if items:
            a("")
            a("- `%s`: %s" % (kind, ", ".join(
                "%s@%s" % (i["demangled"] or i["name"], i["va"]) for i in items[:20])))
    a("")

    mk = result["marker_strings"]
    a("## 3. Referenced marker strings in compiled dg functions")
    a("")
    a("Keyword-matched strings actually referenced via RIP-relative lea/mov in `.text` "
      "and owned by a dg function (benign `placeholder` formatting strings in text/loc_ui: %d)."
      % mk["benign_placeholder_formatting_strings"])
    a("")
    a("### Admission strings from unresolved_mechanics() (%s)"
      % mk["admission_string_counts"])
    for group, items in mk["admission_strings_by_group"].items():
        a("")
        a("**%s (%d)**" % (group, len(items)))
        for it in items:
            a("- `%s` %s - `%s`" % (it["va"], _md_escape(it["text"]),
                                     _md_escape(it["functions"][0])))
    a("")
    a("### Disabled video backend strings (%d)" % len(mk["video_backend_strings"]))
    for it in mk["video_backend_strings"]:
        a("- `%s` %s" % (it["va"], _md_escape(it["text"])))
    a("")
    a("### Render limitations (%d)" % len(mk["render_limitation_strings"]))
    for it in mk["render_limitation_strings"]:
        a("- `%s` %s - `%s`" % (it["va"], _md_escape(it["text"]),
                                 _md_escape(it["functions"][0])))
    a("")
    a("### Synthetic/mock strings (%d)" % len(mk["synthetic_or_mock_strings"]))
    for it in mk["synthetic_or_mock_strings"]:
        a("- `%s` %s - `%s`" % (it["va"], _md_escape(it["text"]),
                                 _md_escape(it["functions"][0])))
    a("")

    sc = result["string_coverage"]
    a("## 4. Loaded string overlap and token coverage")
    a("")
    a("- exe unique ASCII=%d, ELF unique ASCII=%d, exact shared=%d (%.2f%% of ELF), "
      "casefold-shared=%d."
      % (sc["exe_unique_ascii_strings"], sc["elf_unique_ascii_strings"],
         sc["shared_exact_ascii_strings"],
         100 * sc["shared_ascii_ratio_of_elf"], sc["shared_casefold_unique_count"]))
    a("- UTF-16LE: exe unique=%d, ELF=%d, shared=%d."
      % (sc["exe_unique_utf16_strings"], sc["elf_loaded_utf16_strings"],
         sc["shared_exact_utf16_strings"]))
    a("")
    a("| token | exe strings | ELF strings | shared exact strings |")
    a("|---|---:|---:|---:|")
    for t in sc["token_table"]:
        a("| %s | %d | %d | %d |" % (
            t["token"], t["exe_strings"], t["elf_strings"], t["shared_exact_strings"]))
    a("")
    a("Longest shared exact ASCII strings (top 15):")
    for s in sc["shared_ascii_sample_top40"][:15]:
        a("- (%d) `%s`" % (s["len"], _md_escape(s["text"][:160])))
    a("")

    ev = result["evidence_inventory"]
    a("## 5. Candidate-tree original-exe VA citations")
    a("")
    a("- Regex `%s` (excludes 8-digit 0x14xxxxxx SHA-256 constants); scanned dirs %s."
      % (ev["regex"], ev["scan_top_dirs"]))
    a("- Files scanned=%d; files with citations=%d; citations=%d; distinct VAs=%d; "
      "valid=%d; invalid=%d."
      % (ev["files_scanned"], ev["files_with_citations"], ev["citations_total"],
         ev["distinct_vas"], ev["valid_citations"], ev["invalid_citations"]))
    a("- Valid citations by PE section: %s." % ev["section_citation_counts"])
    a("")
    a("| top dir | files | files w/ cites | citations | distinct VAs | valid | invalid |")
    a("|---|---:|---:|---:|---:|---:|---:|")
    for d, s in ev["top_dirs"].items():
        a("| %s | %d | %d | %d | %d | %d | %d |" % (
            d, s["files"], s["files_with_citations"], s["citations"],
            s["distinct_vas"], s["valid"], s["invalid"]))
    a("")
    linked_mods = {m["module"]: m for m in result["cmake"]["module_rows"]}
    a("| src module | files | files w/ cites | citations | distinct VAs | PS4 linked targets | excluded targets |")
    a("|---|---:|---:|---:|---:|---|---|")
    for r in ev["src_modules"]:
        m = linked_mods.get(r["module"], {})
        a("| %s | %d | %d | %d | %d | %s | %s |" % (
            r["module"], r["files"], r["files_with_citations"], r["citations"],
            r["distinct_vas"],
            ", ".join(m.get("linked_targets", [])) or "-",
            ", ".join(m.get("excluded_targets", [])) or "-"))
    a("")
    a("Top cited VAs: %s."
      % "; ".join("%sx%d(%s)" % (t["va"], t["citations"], t["section"])
                  for t in ev["top_cited_vas"][:10]))
    a("")
    if ev["invalid_samples"]:
        a("Invalid citation samples: %s" % ev["invalid_samples"][:10])
        a("")
    if result["unresolved_source_tables"]:
        a("### Source unresolved_mechanics() table cross-check")
        for r in result["unresolved_source_tables"]:
            a("- `%s`: %d entries (%s)" % (
                r["file"], r["entries"], ", ".join(r["ids"])))
        a("")

    cm = result["cmake"]
    a("## 6. CMake PS4 link closure (DG_TARGET_PS4=ON)")
    a("")
    a("- Targets parsed=%d; closure from `drunken_goddess`=%d: %s."
      % (cm["target_count"], cm["closure_size"],
         ", ".join(cm["ps4_closure_targets"])))
    a("- Excluded targets (%d) with exe-VA-citing source modules flagged above: %s."
      % (len(cm["excluded_targets"]),
         ", ".join("%s(%s)" % (t["target"], t["defined_in"])
                   for t in cm["excluded_targets"])))
    a("")
    a("## 7. Limitations / next probes")
    a("")
    a("- No PS4 console was exercised; everything here is host-side static evidence "
      "(binary bytes, ELF headers/symbols/relocations, PE structure, candidate tree).")
    a("- Original exe has no COFF symbols; mapping original pseudocode functions to port "
      "functions relies on exe VA citations in source/analysis, which were validated only "
      "for address range/section, not for semantic equivalence (owned by P02-C).")
    a("- Call/data-pointer xref counts are byte-scan heuristics (not a full disassembler).")
    a("- Re-run this tool when a new candidate ELF is produced; pins would need updating.")
    a("")
    a("## 8. Reproduce")
    a("")
    a("```")
    a("python tools/ps4/par02/agent33/audit_p02a_elf_exe_coverage.py \\")
    a("  --original-exe <original exe> --elf <candidate elf> \\")
    a("  --tree <candidate source tree> --out-dir reports/evidence/par02/agent33")
    a("```")
    a("")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def run_audit(exe_path: Path, elf_path: Path, tree: Path | None) -> dict:
    pe = PEImage(exe_path)
    elf = ELFImage(elf_path)
    exe_sha = sha256_file(exe_path)
    elf_sha = sha256_file(elf_path)
    identity = {
        "original_exe": {
            "path": str(exe_path), "size": exe_path.stat().st_size,
            "sha256": exe_sha,
            "pin_match": exe_sha == PIN_EXE_SHA256 and exe_path.stat().st_size == PIN_EXE_SIZE,
        },
        "candidate_elf": {
            "path": str(elf_path), "size": elf_path.stat().st_size,
            "sha256": elf_sha,
            "pin_match": elf_sha == PIN_ELF_SHA256 and elf_path.stat().st_size == PIN_ELF_SIZE,
        },
        "tree": {"path": str(tree) if tree else None},
    }
    text_sec = next((s for s in pe.sections if s["name"] == ".text"), None)
    pe_summary = {
        "machine": pe.machine,
        "timestamp": pe.timestamp,
        "text_rva": text_sec["vaddr"] if text_sec else 0,
        "text_vsize": text_sec["vsize"] if text_sec else 0,
        "size_of_image": pe.size_of_image,
        "entry_rva": pe.entry_rva,
        "coff_symbol_table_rva": pe.symtab_ptr,
        "coff_symbol_count": pe.symtab_count,
        "export_dll": pe.export_dll,
        "export_count": len(pe.exports),
        "exports": pe.exports,
        "import_count": len(pe.imports),
        "import_dll_count": len(set(pe.import_dlls)),
        "import_dlls": sorted(set(pe.import_dlls)),
        "sections": pe.sections,
        "string_sections": pe.string_sections,
        "ascii_strings": len(pe.ascii_strings),
        "ascii_unique": len(pe.ascii_unique),
        "utf16_strings": len(pe.utf16_strings),
        "utf16_unique": len(pe.utf16_unique),
    }

    loaded_secs = []
    for s in elf.sections:
        if s["flags"] & 0x2 and s["type"] == 1 and s["name"] in (
                ".text", ".rodata", ".data.rel.ro", ".data", ".plt"):
            loaded_secs.append({
                "name": s["name"], "addr": s["addr"], "size": s["size"],
                "offset": s["offset"], "flags": s["flags"],
            })
    ns = analyze_dg_namespaces(elf)
    elf_summary = {
        "e_type": elf.e_type, "e_machine": elf.e_machine, "entry": elf.e_entry,
        "sections": len(elf.sections),
        "pt_load_count": len(elf.loads),
        "loaded_sections": loaded_secs,
        "needed": elf.needed,
        "symtab_present": elf.symtab_present,
        "symtab_symbols": len(elf.symbols),
        "dynsym_symbols": len(elf.dynsyms),
        "defined_functions": len(elf.defined_funcs),
        "undefined_symbols": len(elf.undef_symbols),
        "dg_qualified_functions": ns["dg_qualified_functions"],
        "namespace_histogram": ns["namespace_histogram"],
        "probe_symbols": ns["probe_symbols"],
    }

    funcs, starts, start_map = build_function_index(elf)
    rip_refs, callers = scan_xrefs(elf, funcs, starts, start_map)
    curated = analyze_curated_symbols(elf, funcs, starts, start_map,
                                      rip_refs, callers)
    patterns = pattern_scan_dg(elf, funcs)
    markers = analyze_marker_strings(elf, funcs, starts, rip_refs)
    strings_cov = analyze_strings_coverage(pe, elf)
    evidence = analyze_evidence_inventory(tree, pe) if tree else None
    cmake = analyze_cmake(tree) if tree else None
    unresolved_src = analyze_unresolved_source_tables(tree) if tree else []
    if evidence is None:
        evidence = {
            "regex": VA_RE.pattern, "scan_top_dirs": SCAN_TOP_DIRS,
            "files_scanned": 0, "files_with_citations": 0, "citations_total": 0,
            "distinct_vas": 0, "valid_citations": 0, "invalid_citations": 0,
            "section_citation_counts": {}, "invalid_samples": [], "top_dirs": {},
            "src_modules": [], "top_cited_vas": [],
        }
    if cmake is None:
        cmake = {"target_count": 0, "closure_root": "drunken_goddess",
                 "ps4_closure_targets": [], "closure_size": 0,
                 "excluded_targets": [], "module_rows": []}
    verdict = build_findings(identity, pe_summary, elf_summary, curated, patterns,
                             markers, strings_cov, evidence, cmake, unresolved_src,
                             tree is not None)
    return {
        "schema": SCHEMA,
        "identity": identity,
        "verdict": verdict,
        "pe": pe_summary,
        "elf": elf_summary,
        "curated_symbols": curated,
        "pattern_scan": patterns,
        "marker_strings": markers,
        "string_coverage": strings_cov,
        "evidence_inventory": evidence,
        "unresolved_source_tables": unresolved_src,
        "cmake": cmake,
    }


def main(argv: list[str] | None = None) -> int:
    here = Path(__file__).resolve()
    repo_root = here.parents[4] if len(here.parents) > 4 else Path.cwd()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--original-exe", required=True, help="original Win64 shipping exe")
    ap.add_argument("--elf", required=True, help="candidate PS4 ELF")
    ap.add_argument("--tree", default=None, help="candidate source tree root")
    ap.add_argument("--out-dir", default=str(repo_root / "reports" / "evidence" / "par02" / "agent33"))
    ap.add_argument("--json-name", default="p02a_elf_exe_coverage.json")
    ap.add_argument("--md-name", default="p02a_elf_exe_coverage.md")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    exe_path = Path(args.original_exe)
    elf_path = Path(args.elf)
    tree = Path(args.tree).resolve() if args.tree else None
    if not exe_path.exists():
        print("error: original exe not found: %s" % exe_path, file=sys.stderr)
        return 2
    if not elf_path.exists():
        print("error: ELF not found: %s" % elf_path, file=sys.stderr)
        return 2
    result = run_audit(exe_path, elf_path, tree)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / args.json_name
    md_path = out_dir / args.md_name
    json_path.write_text(json.dumps(result, indent=1, sort_keys=False) + "\n",
                         encoding="utf-8")
    md_path.write_text(render_markdown(result), encoding="utf-8")
    if not args.quiet:
        v = result["verdict"]
        print("P02-A verdict: %s" % v["verdict"])
        for f in v["findings"]:
            print("  [%s] %s: %s" % (f["status"], f["id"], f["title"]))
        print("wrote %s" % json_path)
        print("wrote %s" % md_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
