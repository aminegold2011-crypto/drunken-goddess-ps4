#!/usr/bin/env python3
"""Deterministic PE probe for the recovered boot/title flow (task p03).

Reads the original Windows UE 5.8 shipping executable (never committed to git)
with the Python standard library only, verifies the executable identity, maps
every cited virtual address to file bytes, records string/function/immediate
facts and scans the ``.text`` section for exact call/jump/lea cross references.
The probe output is committed as ``analysis/rev/p03_exe_probe.json`` so that
the gameplay model, docs, schema and tests can be regenerated and re-verified
without the original executable present.

Usage (from the repo root):
    python -X utf8 tools/rev/p03_boot_flow_probe.py --check
    python -X utf8 tools/rev/p03_boot_flow_probe.py --write

The executable defaults to the fleet cache path and can be overridden with
``--exe`` or the ``DGPS4_ORIGINAL_EXE`` environment variable. No host paths,
timestamps or machine-specific values are written to the JSON output.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_REL = "analysis/rev/p03_exe_probe.json"
EXE_NAME = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
DEFAULT_EXE = Path(
    os.environ.get(
        "DGPS4_ORIGINAL_EXE",
        r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
        r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    )
)

SCHEMA = "dgps4.rev.boot-flow-exe-probe.v1"
TASK = "p03"
AGENT = "agent-10"
GENERATOR = "tools/rev/p03_boot_flow_probe.py"

EXPECTED_SIZE = 151_393_064
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_IMAGE_BASE = 0x140000000
EXPECTED_ENTRY_RVA = 0x67CB628

# String VAs verified in the shipping executable.  ``encoding`` describes how
# the bytes at ``va`` are stored; ``text`` must match the bytes exactly.
STRINGS = [
    ("class_bootflow_utf16", 0x14785CBD0, "utf-16-le", "BCS_BootFlowSubsystem"),
    ("class_bootnotice_utf16", 0x14785D168, "utf-16-le", "BCS_BootNoticeWidget"),
    ("class_langselect_utf16", 0x147913100, "utf-16-le", "BCS_LanguageSelectWidget"),
    ("class_langselect_utf16_alt", 0x1478EF8A2, "utf-16-le", "BCS_LanguageSelectWidget"),
    ("fname_handle_lang_decided", 0x14793DAB0, "ascii", "HandleLanguageDecided"),
    ("fname_handle_lang_decided_alt", 0x14784F1F0, "ascii", "HandleLanguageDecided"),
    ("delegate_on_lang_decided_sig", 0x1478EE4A4, "ascii", "OnLanguageDecided__DelegateSignature"),
    ("name_on_lang_decided", 0x1478EEE20, "ascii", "OnLanguageDecided"),
    ("name_decide_button", 0x1478EEE60, "ascii", "DecideButton"),
    ("fname_set_lang_index", 0x14792A848, "ascii", "SetLanguageByIndex"),
    ("name_menu_utf16", 0x14793DAC8, "utf-16-le", "Menu"),
    ("name_from_utf16", 0x146964608, "utf-16-le", "From"),
    ("name_no_language_select_utf16", 0x14793ABC0, "utf-16-le", "NoLanguageSelect"),
    ("name_boot_notice_autoadvance_utf16", 0x14793DB58, "utf-16-le", "BootNoticeAutoAdvance"),
    ("fname_handle_logo_movie_end", 0x14793DAD8, "ascii", "HandleLogoMovieEndReached"),
    ("lang_ja_utf16", 0x14719CFD4, "utf-16-le", "ja"),
    ("lang_zh_hans_utf16", 0x14793AAC0, "utf-16-le", "zh-Hans"),
    ("lang_zh_cn_utf16", 0x14793DB88, "utf-16-le", "zh-CN"),
    ("lang_zh_sg_utf16", 0x14793DB98, "utf-16-le", "zh-SG"),
    ("name_system_data_utf16", 0x14793AA88, "utf-16-le", "SystemData"),
    ("name_startup_movies_ascii", 0x14716D4D8, "ascii", "StartupMovies"),
]

# Function evidence spans.  ``size`` is the verified byte span in .text
# (pdata unwind chunks where present; explicit instruction span for small
# thunks that have no pdata entry).  ``pdata`` records whether the entry has a
# .pdata unwind entry.
FUNCTIONS = [
    # id, symbol, va, size, pdata
    ("bootflow_static_class", "BCS_BootFlowSubsystem::StaticClass", 0x144CC4200, 0xE1, True),
    ("bootflow_should_thunk", "BCS_BootFlowSubsystem::ShouldPlayBootFlow_thunk", 0x144CD22D0, 0x84, True),
    ("bootflow_should_impl", "BCS_BootFlowSubsystem::ShouldPlayBootFlow_impl", 0x144E481B0, 0xDD, True),
    ("bootflow_gate", "BCS_BootFlowSubsystem::ShouldPlayBootFlow_gate", 0x144E47D70, 0x2F5, True),
    ("bootflow_has_played_thunk", "BCS_BootFlowSubsystem::HasPlayedBootFlow_thunk", 0x144CCF540, 0x1D, False),
    ("settings_get", "BCS_UserSettingsSubsystem::Get_144DBDC30", 0x144DBDC30, 0x98, True),
    ("settings_needs_lang", "BCS_UserSettingsSubsystem::NeedsFirstLanguageSelect", 0x144DC0750, 0x36, True),
    ("settings_set_lang", "BCS_UserSettingsSubsystem::SetLanguageByIndex", 0x144DC1EF0, 0x78, True),
    ("settings_apply_lang_entry", "BCS_UserSettingsSubsystem::ApplyLanguageEntry_144DC1920", 0x144DC1920, 0x97, True),
    ("settings_save_lang", "BCS_UserSettingsSubsystem::SaveCurrentLanguageIfNotSaved", 0x144DC19C0, 0x159, True),
    ("settings_get_cur_lang", "BCS_UserSettingsSubsystem::GetCurrentLanguageIndex", 0x144DBDCD0, 0xD1, True),
    ("settings_delete_lang", "BCS_UserSettingsSubsystem::DeleteSavedLanguage", 0x144DBD7D0, 0x76, True),
    ("settings_default_culture", "BCS_UserSettingsSubsystem::GetDefaultCulture", 0x144DBDDB0, 0x871, True),
    ("settings_find_culture", "BCS_UserSettingsSubsystem::FindCultureIndex_144DB3C30", 0x144DB3C30, 0xAD, True),
    ("settings_candidate_list", "BCS_UserSettingsSubsystem::GetCandidateList_144DBF460", 0x144DBF460, 0xB3, True),
    ("langselect_show_thunk", "BCS_AsyncAction_FirstLanguageSelect::ShowFirstLanguageSelectIfNeeded", 0x144CD2360, 0x11C, True),
    ("langselect_show_impl", "BCS_AsyncAction_FirstLanguageSelect::ShowFirstLanguageSelectIfNeeded_impl", 0x144E47C60, 0x10A, True),
    ("langselect_activate", "BCS_AsyncAction_FirstLanguageSelect::Activate", 0x144E477B0, 0x256, True),
    ("langselect_validate_class", "BCS_AsyncAction_FirstLanguageSelect::ValidateClass_144E47750", 0x144E47750, 0x60, True),
    ("langselect_complete", "BCS_AsyncAction_FirstLanguageSelect::Complete_144E47A10", 0x144E47A10, 0x55, True),
    ("langselect_decided_thunk", "BCS_AsyncAction_FirstLanguageSelect::HandleLanguageDecided_thunk", 0x144CCF200, 0x1A, False),
    ("langselect_decided_impl", "BCS_AsyncAction_FirstLanguageSelect::HandleLanguageDecided_impl", 0x144E47A70, 0x5A, True),
    ("langselect_cleanup", "BCS_AsyncAction_FirstLanguageSelect::Cleanup_144E47AD0", 0x144E47AD0, 0x79, True),
    ("langselect_unbind", "BCS_AsyncAction_FirstLanguageSelect::Unbind_144E47B50", 0x144E47B50, 0x104, True),
    ("langselect_class", "BCS_LanguageSelectWidget::StaticClass", 0x144D05FA0, 0xDD, True),
    ("langselect_ctor", "BCS_LanguageSelectWidget::ctor", 0x144D0ED30, 0xA1, True),
    ("langselect_construct_bind", "BCS_LanguageSelectWidget::Construct_bind_144E49B60", 0x144E49B60, 0x5F, True),
    ("langselect_construct_tail", "BCS_LanguageSelectWidget::Construct_tail_144E493D0", 0x144E493D0, 0x2F9, True),
    ("langselect_commit", "BCS_LanguageSelectWidget::CommitLanguage_144E49730", 0x144E49730, 0x89, True),
    ("bootnotice_static_class", "BCS_BootNoticeWidget::StaticClass", 0x144CC4710, 0xE1, True),
    ("bootnotice_cdo_ctor", "BCS_BootNoticeWidget::CDOConstructor", 0x144CC9220, 0xAB, True),
    ("bootnotice_init", "BCS_BootNoticeWidget::Init", 0x144E48C80, 0x205, True),
    ("bootnotice_localized_movie", "BCS_BootNoticeWidget::GetLocalizedLogoMovie", 0x144E488C0, 0x15B, True),
    ("bootnotice_begin_thunk", "BCS_BootNoticeWidget::BeginLogoMovie_thunk", 0x144CCD5A0, 0x85, True),
    ("bootnotice_begin_impl", "BCS_BootNoticeWidget::BeginLogoMovie_impl", 0x144E48530, 0x240, True),
    ("bootnotice_common_finish", "BCS_BootNoticeWidget::CommonFinish_144E48770", 0x144E48770, 0x13D, True),
    ("bootnotice_end_thunk", "BCS_BootNoticeWidget::HandleLogoMovieEndReached_thunk", 0x144CCF220, 0x1A, False),
    ("bootnotice_end_impl", "BCS_BootNoticeWidget::HandleLogoMovieEndReached_impl", 0x144E48AF0, 0xE, False),
    ("bootnotice_skip_handler", "BCS_BootNoticeWidget::SkipHandler", 0x144E48B80, 0x18, False),
    ("bootnotice_finish_helper", "BCS_BootNoticeWidget::FinishHelper_144CCC4C0", 0x144CCC4C0, 0x37, True),
    ("skip_set_available", "BCS_SkipButton::SetSkipAvailable_impl", 0x144E5BCA0, 0x2EC, True),
]

# Byte-pattern checks documenting exact immediates / field offsets.
# Each entry: id, va, bytes_hex, meaning, function_id
PATTERN_CHECKS = [
    (
        "cdo_hold_time_store",
        0x144CC9244,
        "c783380300000000a040",
        "mov dword ptr [rbx+0x338], 0x40a00000 (float 5.0)",
        "bootnotice_cdo_ctor",
    ),
    (
        "cdo_fade_in_end_store",
        0x144CC92B1,
        "c7833c0300000000003f",
        "mov dword ptr [rbx+0x33c], 0x3f000000 (float 0.5)",
        "bootnotice_cdo_ctor",
    ),
    (
        "cdo_min_input_time_store",
        0x144CC92BB,
        "c783400300000000003f",
        "mov dword ptr [rbx+0x340], 0x3f000000 (float 0.5)",
        "bootnotice_cdo_ctor",
    ),
    (
        "needs_lang_culture_len_check",
        0x144DC0779,
        "837b70010f9ec0",
        "cmp dword ptr [rbx+0x70], 1 ; setle al  (SavedCulture.Len() < 2)",
        "settings_needs_lang",
    ),
    (
        "langselect_commit_index_check",
        0x144E49762,
        "8b8b b0050000".replace(" ", ""),
        "mov ecx, dword ptr [rbx+0x5b0] (selected language index)",
        "langselect_commit",
    ),
]

# External UE engine helpers whose call/jmp sites are recorded by exact VA.
EXTERNAL_TARGETS = {
    0x143DC4F40: "engine::SetWidgetTimeout",
    0x143DC77F0: "engine::CreateWidget",
    0x144B38A20: "engine::BindDynamicDelegate",
    0x144C9B3C0: "engine::AddDelegateToMulticast",
    0x144D05FA0: "langselect_class",
}

# Strings whose RIP-relative LEA references are recorded in full.
REF_STRING_IDS = [
    "class_bootflow_utf16",
    "class_bootnotice_utf16",
    "class_langselect_utf16",
    "fname_handle_lang_decided",
    "name_menu_utf16",
    "name_from_utf16",
    "name_no_language_select_utf16",
    "name_boot_notice_autoadvance_utf16",
    "fname_handle_logo_movie_end",
    "lang_ja_utf16",
    "lang_zh_hans_utf16",
    "lang_zh_cn_utf16",
    "lang_zh_sg_utf16",
    "name_system_data_utf16",
]


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class PEImage:
    """Minimal PE32+ image reader (no third-party dependency)."""

    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        if self.data[:2] != b"MZ":
            raise ValueError("not an MZ executable")
        pe_off = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe_off : pe_off + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        coff_off = pe_off + 4
        machine, n_sections, _, _, _, opt_size, _ = struct.unpack_from("<HHIIIHH", self.data, coff_off)
        if machine != 0x8664:
            raise ValueError(f"expected x86-64 machine 0x8664, got 0x{machine:x}")
        opt_off = coff_off + 20
        if struct.unpack_from("<H", self.data, opt_off)[0] != 0x20B:
            raise ValueError("expected PE32+ optional header")
        self.entry_rva = struct.unpack_from("<I", self.data, opt_off + 16)[0]
        self.image_base = struct.unpack_from("<Q", self.data, opt_off + 24)[0]
        self.section_alignment = struct.unpack_from("<I", self.data, opt_off + 32)[0]
        self.file_alignment = struct.unpack_from("<I", self.data, opt_off + 36)[0]
        sec_off = opt_off + opt_size
        self.sections = []
        for i in range(n_sections):
            off = sec_off + i * 40
            name_raw = self.data[off : off + 8]
            name = name_raw.split(b"\0", 1)[0].decode("latin1")
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", self.data, off + 8)
            self.sections.append(
                {
                    "name": name,
                    "virtual_address": vaddr,
                    "virtual_size": vsize,
                    "raw_size": raw_size,
                    "raw_pointer": raw_ptr,
                }
            )

    def section_for_va(self, va: int):
        rva = va - self.image_base
        for s in self.sections:
            if s["virtual_address"] <= rva < s["virtual_address"] + max(s["virtual_size"], s["raw_size"]):
                return s
        raise ValueError(f"VA 0x{va:x} not mapped by any section")

    def va_to_off(self, va: int) -> int:
        s = self.section_for_va(va)
        rva = va - self.image_base
        delta = rva - s["virtual_address"]
        if delta >= s["raw_size"]:
            raise ValueError(f"VA 0x{va:x} lies in uninitialized tail of section {s['name']}")
        return s["raw_pointer"] + delta

    def read_va(self, va: int, size: int) -> bytes:
        off = self.va_to_off(va)
        if off + size > len(self.data):
            raise ValueError(f"read past end of file at VA 0x{va:x}")
        return self.data[off : off + size]

    def read_cstr(self, va: int, encoding: str) -> tuple[str, bytes]:
        off = self.va_to_off(va)
        if encoding == "ascii":
            end = self.data.index(b"\0", off)
            raw = self.data[off:end]
            return raw.decode("ascii"), raw
        if encoding == "utf-16-le":
            pos = off
            while self.data[pos : pos + 2] != b"\0\0":
                pos += 2
            raw = self.data[off:pos]
            return raw.decode("utf-16-le"), raw
        raise ValueError(f"unsupported encoding {encoding}")


def verify_pattern_checks(img: PEImage, funcs_by_id: dict) -> list[dict]:
    out = []
    for check_id, va, hexbytes, meaning, func_id in PATTERN_CHECKS:
        pattern = bytes.fromhex(hexbytes)
        actual = img.read_va(va, len(pattern))
        if actual != pattern:
            raise AssertionError(
                f"pattern check {check_id} failed at 0x{va:x}: expected {pattern.hex()}, got {actual.hex()}"
            )
        func = funcs_by_id[func_id]
        func_va = int(func["va"], 16)
        if not (func_va <= va < func_va + func["size"]):
            raise AssertionError(f"pattern check {check_id} at 0x{va:x} is outside {func_id}")
        out.append(
            {
                "id": check_id,
                "function": func_id,
                "va": f"0x{va:x}",
                "bytes_hex": hexbytes,
                "meaning": meaning,
            }
        )
    return out


def scan_text_refs(img: PEImage) -> tuple[list[dict], list[dict]]:
    text = next(s for s in img.sections if s["name"] == ".text")
    tva = img.image_base + text["virtual_address"]
    tb = img.data[text["raw_pointer"] : text["raw_pointer"] + text["raw_size"]]
    # Resolve call targets to known function symbols by VA.
    func_by_va = {f[2]: f[0] for f in FUNCTIONS}
    func_by_va.update(EXTERNAL_TARGETS)

    call_hits = []
    n = len(tb)
    for i in range(n - 5):
        op = tb[i]
        if op == 0xE8 or op == 0xE9:
            rel = struct.unpack_from("<i", tb, i + 1)[0]
            from_va = tva + i
            target = from_va + 5 + rel
            if target in func_by_va:
                call_hits.append(
                    {
                        "from": f"0x{from_va:x}",
                        "kind": "call_rel32" if op == 0xE8 else "jmp_rel32",
                        "target": f"0x{target:x}",
                        "target_id": func_by_va.get(target),
                    }
                )

    ref_targets = {}
    for sid, va, enc, text_value in STRINGS:
        if sid in REF_STRING_IDS:
            ref_targets[va] = sid
    # Function-pointer LEA targets in the language-select widget.
    fp_targets = {
        0x144E49730: "langselect_commit",
        0x144E47A10: "langselect_complete",
        0x144E47AD0: "langselect_cleanup",
        0x144E48B80: "bootnotice_skip_handler",
    }
    ref_hits = []
    for i in range(n - 7):
        if tb[i] in (0x48, 0x4C) and tb[i + 1] == 0x8D and (tb[i + 2] & 0xC7) == 0x05:
            disp = struct.unpack_from("<i", tb, i + 3)[0]
            from_va = tva + i
            target = from_va + 7 + disp
            if target in ref_targets:
                ref_hits.append(
                    {
                        "from": f"0x{from_va:x}",
                        "kind": "lea_rip_rel",
                        "target": f"0x{target:x}",
                        "target_id": ref_targets[target],
                    }
                )
            elif target in fp_targets:
                ref_hits.append(
                    {
                        "from": f"0x{from_va:x}",
                        "kind": "lea_rip_rel_funcptr",
                        "target": f"0x{target:x}",
                        "target_id": fp_targets[target],
                    }
                )
    call_hits.sort(key=lambda x: (int(x["from"], 16), x["target"]))
    ref_hits.sort(key=lambda x: (int(x["from"], 16), x["target"]))
    return call_hits, ref_hits


def compute_pdata_chunks(img: PEImage) -> list[tuple[int, int]]:
    pdata = next(s for s in img.sections if s["name"] == ".pdata")
    raw = img.data[pdata["raw_pointer"] : pdata["raw_pointer"] + pdata["virtual_size"]]
    chunks = []
    for i in range(0, len(raw) - 11, 12):
        begin, end, _unwind = struct.unpack_from("<III", raw, i)
        if begin or end:
            chunks.append((img.image_base + begin, img.image_base + end))
    return chunks


def build_probe(exe_path: Path) -> dict:
    img = PEImage(exe_path)
    size = len(img.data)
    digest = sha256_hex(img.data)
    if size != EXPECTED_SIZE:
        raise AssertionError(f"unexpected executable size {size} != {EXPECTED_SIZE}")
    if digest != EXPECTED_SHA256:
        raise AssertionError(f"unexpected executable sha256 {digest} != {EXPECTED_SHA256}")
    if img.image_base != EXPECTED_IMAGE_BASE:
        raise AssertionError(f"unexpected image base 0x{img.image_base:x}")
    if img.entry_rva != EXPECTED_ENTRY_RVA:
        raise AssertionError(f"unexpected entry RVA 0x{img.entry_rva:x}")

    pdata_chunks = compute_pdata_chunks(img)
    pdata_starts = {a for a, _b in pdata_chunks}

    strings_out = []
    for sid, va, encoding, text in STRINGS:
        decoded, raw = img.read_cstr(va, encoding)
        if decoded != text:
            raise AssertionError(f"string {sid} at 0x{va:x}: expected {text!r}, got {decoded!r}")
        strings_out.append(
            {
                "id": sid,
                "va": f"0x{va:x}",
                "encoding": encoding,
                "text": decoded,
                "byte_length": len(raw),
                "sha256": sha256_hex(raw),
            }
        )

    functions_out = []
    funcs_by_id = {}
    for fid, symbol, va, fsize, has_pdata in FUNCTIONS:
        if fsize == 0:
            # Resolve the size dynamically from the contiguous pdata chunks
            # only for functions whose exact extent is not needed by evidence
            # (kept small and explicit below).
            raise AssertionError(f"function {fid} needs an explicit size")
        code = img.read_va(va, fsize)
        covered = [[f"0x{a:x}", f"0x{b:x}"] for a, b in pdata_chunks if not (b <= va or a >= va + fsize)]
        if has_pdata and va not in pdata_starts:
            raise AssertionError(f"expected pdata entry for {fid} at 0x{va:x}")
        if not has_pdata and va in pdata_starts:
            raise AssertionError(f"unexpected pdata entry for thunk {fid} at 0x{va:x}")
        entry = {
            "id": fid,
            "symbol": symbol,
            "va": f"0x{va:x}",
            "size": fsize,
            "code_sha256": sha256_hex(code),
            "pdata_entry": has_pdata,
            "pdata_chunks": covered,
        }
        functions_out.append(entry)
        funcs_by_id[fid] = entry
    functions_out.sort(key=lambda x: int(x["va"], 16))

    immediate_checks = verify_pattern_checks(img, funcs_by_id)
    call_sites, ref_sites = scan_text_refs(img)

    # Ensure the recorded call/ref tables contain our cited anchor sites.
    call_pairs = {(c["from"], c["target"]) for c in call_sites}
    for from_va, target_va in [
        (0x144CD233D, 0x144E481B0),
        (0x144E4827B, 0x144E47D70),
        (0x144E4789B, 0x144DC0750),
        (0x144E4797B, 0x14793DAB0),
        (0x144E47999, 0x144C9B3C0),
        (0x144E479A5, 0x143DC4F40),
        (0x144E4977E, 0x144DBDC30),
        (0x144E49798, 0x144DC1EF0),
        (0x144E49B82, 0x144E49730),
        (0x144E49BAD, 0x144B38A20),
        (0x144E47767, 0x144D05FA0),
        (0x144CCD610, 0x144E48530),
    ]:
        if from_va in (0x144E4797B, 0x144E49B82):
            # LEA references are recorded in ref_sites, not call_sites.
            ok = any(r["from"] == f"0x{from_va:x}" and r["target"] == f"0x{target_va:x}" for r in ref_sites)
        else:
            ok = (f"0x{from_va:x}", f"0x{target_va:x}") in call_pairs
        if not ok:
            raise AssertionError(f"anchor site 0x{from_va:x} -> 0x{target_va:x} not found")

    sections_out = [
        {
            "name": s["name"],
            "virtual_address": f"0x{s['virtual_address']:x}",
            "virtual_size": f"0x{s['virtual_size']:x}",
            "raw_pointer": f"0x{s['raw_pointer']:x}",
            "raw_size": f"0x{s['raw_size']:x}",
        }
        for s in img.sections
    ]

    return {
        "schema": SCHEMA,
        "task": TASK,
        "agent": AGENT,
        "generator": GENERATOR,
        "exe": {
            "file_name": EXE_NAME,
            "size": size,
            "sha256": digest,
            "image_base": f"0x{img.image_base:x}",
            "entry_rva": f"0x{img.entry_rva:x}",
            "sections": sections_out,
        },
        "scan_method": {
            "call_sites": "linear byte scan of .text for 0xE8/0xE9 rel32 resolving exactly to a listed target VA",
            "ref_sites": "linear byte scan of .text for REX.W 0x8D RIP-relative LEA resolving exactly to a listed string/function VA",
            "pdata_entries": len(pdata_chunks),
        },
        "strings": strings_out,
        "functions": functions_out,
        "immediate_checks": immediate_checks,
        "call_sites": call_sites,
        "ref_sites": ref_sites,
    }


def serialize(obj: dict) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE, help="path to original shipping exe")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / OUTPUT_REL)
    ap.add_argument("--write", action="store_true", help="write the probe JSON")
    ap.add_argument("--check", action="store_true", help="verify committed JSON matches the exe probe")
    args = ap.parse_args(argv)
    if not args.exe.exists():
        print(f"ERROR: original executable not found: {args.exe}", file=sys.stderr)
        return 2
    probe = build_probe(args.exe)
    text = serialize(probe)
    if args.write:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8", newline="\n")
        print(
            f"wrote {args.out} ({len(text.encode('utf-8'))} bytes, "
            f"{len(probe['functions'])} functions, {len(probe['strings'])} strings, "
            f"{len(probe['call_sites'])} call/jmp sites, {len(probe['ref_sites'])} lea sites)"
        )
    if args.check:
        if not args.out.exists():
            print(f"ERROR: missing {args.out}", file=sys.stderr)
            return 2
        current = args.out.read_text(encoding="utf-8")
        if current != text:
            print(f"ERROR: {args.out} differs from fresh exe probe", file=sys.stderr)
            return 1
        print(
            f"OK {args.out} matches exe probe "
            f"({len(probe['functions'])} functions, {len(probe['strings'])} strings, "
            f"{len(probe['immediate_checks'])} immediate checks, "
            f"{len(probe['call_sites'])} call/jmp sites, {len(probe['ref_sites'])} lea sites)"
        )
    if not args.write and not args.check:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
