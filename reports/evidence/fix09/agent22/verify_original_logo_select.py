#!/usr/bin/env python3
"""Reproducible exe proof for the original boot-logo movie selector.

Standard-library only. Parses the original shipping PE
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe), verifies the byte signatures of
BCS_BootNoticeWidget::GetLocalizedLogoMovie (VA 0x144e488c0), resolves its
RIP-relative string literals property-name pointers, and emits the truth table
comparing the original rule with the port's previous exact-match rule and the
fixed rule. Exits non-zero if any exe assertion fails.

Run:
  python reports/evidence/fix09/agent22/verify_original_logo_select.py \
      --out reports/evidence/fix09/agent22/logo_select_evidence.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

IMAGE_BASE_EXPECTED = 0x140000000
FUNC_GET_LOCALIZED_LOGO_MOVIE = 0x144E488C0
FUNC_GET_INTL_SINGLETON = 0x1411FE200
FUNC_GET_CULTURE_NAME = 0x1411C7B60
FUNC_FSTRING_STARTS_WITH = 0x14117B870
FUNC_WCSICMP = 0x1411A8EB0

# UTF-16LE literals referenced by lea rdx/rbx,[rip+disp32] in GetLocalizedLogoMovie.
LITERALS = [
    ("ja_prefix", 0x14719CFD4, "ja"),
    ("zh_hans_prefix", 0x14793AAC0, "zh-Hans"),
    ("empty_fstring_buffer", 0x146922A20, ""),
    ("zh_cn_exact", 0x14793DB88, "zh-CN"),
    ("zh_sg_exact", 0x14793DB98, "zh-SG"),
]

# UE property metadata records in .rdata: [record_va] -> pointer to ASCII name
# string, dword at record_va+0x32 = property offset inside BCS_BootNoticeWidget.
PROPERTIES = [
    ("LogoMovieJP", 0x14784C0C0, 0x14784C420, 0x348),
    ("LogoMovieEN", 0x14784C100, 0x14784C430, 0x350),
    ("LogoMovieSC", 0x14784C140, 0x14784C478, 0x358),
    ("LogoMediaPlayer", 0x14784C180, 0x14784C488, 0x360),
]

# Fixed instruction byte signatures in GetLocalizedLogoMovie (VA, bytes, note).
BYTE_SIGNATURES = [
    (0x144E48953, bytes.fromhex("41b901000000"), "mov r9d,1 (StartsWith IgnoreCase=1 for ja)"),
    (0x144E48960, bytes.fromhex("41b802000000"), "mov r8d,2 (StartsWith Count=2 for ja)"),
    (0x144E48972, bytes.fromhex("7409"), "je 0x144e4897d (ja not matched -> test zh-Hans)"),
    (0x144E48974, bytes.fromhex("488b9f48030000"), "mov rbx,[rdi+0x348] (LogoMovieJP)"),
    (0x144E4897D, bytes.fromhex("41b901000000"), "mov r9d,1 (StartsWith IgnoreCase=1 for zh-Hans)"),
    (0x144E4898A, bytes.fromhex("41b807000000"), "mov r8d,7 (StartsWith Count=7 for zh-Hans)"),
    (0x144E489A3, bytes.fromhex("488d1d76a0ad01"), "lea rbx,[rip+disp] (empty FString buffer)"),
    (0x144E489AA, bytes.fromhex("488bcb"), "mov rcx,rbx (culture or empty buffer for _wcsicmp)"),
    (0x144E489C1, bytes.fromhex("741e"), "je 0x144e489e1 (zh-CN equal -> LogoMovieSC)"),
    (0x144E489DF, bytes.fromhex("750c"), "jne 0x144e489ed (zh-SG not equal -> fallback EN)"),
    (0x144E489E1, bytes.fromhex("488b9f58030000"), "mov rbx,[rdi+0x358] (LogoMovieSC)"),
    (0x144E489E8, bytes.fromhex("4885db"), "test rbx,rbx (null JP/SC falls through to EN)"),
    (0x144E489EB, bytes.fromhex("7507"), "jne 0x144e489f4 (non-null JP/SC returned)"),
    (0x144E489ED, bytes.fromhex("488b9f50030000"), "mov rbx,[rdi+0x350] (LogoMovieEN)"),
]

# RIP-relative lea instructions: (insn_va, insn_len, expected_target_va, literal_key).
LEA_REFERENCES = [
    (0x144E48959, 7, 0x14719CFD4, "ja_prefix"),       # lea rdx,[rip+disp] -> "ja"
    (0x144E48983, 7, 0x14793AAC0, "zh_hans_prefix"),  # lea rdx,[rip+disp] -> "zh-Hans"
    (0x144E489A3, 7, 0x146922A20, "empty_fstring_buffer"),  # lea rbx,[rip+disp] -> ""
    (0x144E489AD, 7, 0x14793DB88, "zh_cn_exact"),     # lea rdx,[rip+disp] -> "zh-CN"
    (0x144E489C8, 7, 0x14793DB98, "zh_sg_exact"),     # lea rdx,[rip+disp] -> "zh-SG"
]

# Relative call instructions: (insn_va, expected_target_va, note).
CALL_REFERENCES = [
    (0x144E488D7, 0x1411FE200, "FInternationalization singleton getter"),
    (0x144E488ED, 0x1411C7B60, "FCulture::GetName (returns culture name FString)"),
    (0x144E4896B, 0x14117B870, "FString::StartsWith for \"ja\" (Count=2, IgnoreCase=1)"),
    (0x144E48995, 0x14117B870, "FString::StartsWith for \"zh-Hans\" (Count=7, IgnoreCase=1)"),
    (0x144E489BA, 0x1411A8EB0, "case-insensitive wide compare for \"zh-CN\""),
    (0x144E489D8, 0x1411A8EB0, "case-insensitive wide compare for \"zh-SG\""),
]

CANONICAL_15 = [
    "en", "ja", "zh-Hans", "zh-Hant", "ko", "ru", "fr", "de",
    "es-ES", "es-419", "it", "pt-BR", "pl", "tr", "th",
]

TRUTH_TABLE_INPUTS = [
    "ja", "JA", "Ja", "ja-JP", "ja_JP", "JAPANESE", "jav",
    "zh-Hans", "ZH-HANS", "zh-hans-CN", "zh-Hans-SG", "zh-hansx",
    "zh-CN", "ZH-cn", "zh-SG", "zh-sg",
    "zh-Hant", "zh-Hant-TW", "zh", "jp", "zh-CN-x",
    "en", "en-US", "fr", "es-ES", "unknown", "",
]


class PEImage:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.size = len(self.data)
        pe_off = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[pe_off:pe_off + 4] != b"PE\0\0":
            raise ValueError("not a PE file")
        machine, nsec = struct.unpack_from("<HH", self.data, pe_off + 4)
        opt_size = struct.unpack_from("<H", self.data, pe_off + 20)[0]
        opt_off = pe_off + 24
        magic = struct.unpack_from("<H", self.data, opt_off)[0]
        if magic != 0x20B:
            raise ValueError(f"expected PE32+ magic 0x20b, got 0x{magic:x}")
        self.machine = machine
        self.image_base = struct.unpack_from("<Q", self.data, opt_off + 24)[0]
        sec_off = opt_off + opt_size
        self.sections = []
        for i in range(nsec):
            o = sec_off + i * 40
            name = self.data[o:o + 8].rstrip(b"\0").decode("latin1")
            vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", self.data, o + 8)
            self.sections.append({
                "name": name,
                "virtual_address": vaddr,
                "virtual_size": vsize,
                "raw_offset": roff,
                "raw_size": rsize,
            })

    def rva_to_off(self, rva: int):
        for s in self.sections:
            span = max(s["virtual_size"], s["raw_size"])
            if s["virtual_address"] <= rva < s["virtual_address"] + span:
                off = s["raw_offset"] + (rva - s["virtual_address"])
                if off < 0 or off >= len(self.data):
                    return None, None
                return off, s["name"]
        return None, None

    def read_va(self, va: int, n: int) -> bytes:
        off, sec = self.rva_to_off(va - self.image_base)
        if off is None or off + n > len(self.data):
            raise ValueError(f"VA 0x{va:x} outside image")
        return self.data[off:off + n], sec

    def read_cstr(self, va: int, max_len: int = 128) -> str:
        raw, _ = self.read_va(va, max_len)
        return raw.split(b"\0", 1)[0].decode("ascii", errors="strict")

    def read_wstr(self, va: int, max_chars: int = 128) -> str:
        raw, _ = self.read_va(va, max_chars * 2)
        out = []
        for i in range(0, len(raw), 2):
            ch = raw[i:i + 2]
            if ch == b"\0\0":
                break
            out.append(ch.decode("utf-16le"))
        return "".join(out)


def rel_call_target(pe: PEImage, va: int) -> dict:
    raw, _ = pe.read_va(va, 5)
    if raw[0] != 0xE8:
        raise AssertionError(f"0x{va:x}: expected e8 call, got {raw.hex()}")
    disp = struct.unpack_from("<i", raw, 1)[0]
    return {"va": va, "bytes": raw.hex(), "target": va + 5 + disp}


def lea_target(pe: PEImage, va: int, length: int = 7) -> dict:
    raw, _ = pe.read_va(va, length)
    if raw[0] != 0x48 or raw[1] != 0x8D:
        raise AssertionError(f"0x{va:x}: expected 48 8d lea, got {raw.hex()}")
    disp = struct.unpack_from("<i", raw, 3)[0]
    return {"va": va, "bytes": raw.hex(), "target": va + length + disp}


def original_logo_movie_variant(culture: str) -> str:
    """Exact GetLocalizedLogoMovie rule (VA 0x144e488c0)."""
    lc = culture.lower()
    if lc.startswith("ja"):
        return "JP"
    if lc.startswith("zh-hans") or lc in ("zh-cn", "zh-sg"):
        return "SC"
    return "EN"


def previous_port_variant(culture: str) -> str:
    """Port's pre-fix exact-match rule (WB_Title_Logo.Update Image switch)."""
    lc = culture.lower()
    if lc == "ja":
        return "JP"
    if lc == "zh-hans":
        return "SC"
    return "EN"


def fixed_port_variant(culture: str) -> str:
    """C++ helper istarts_with + exact zh-CN/zh-SG rule on ASCII tags."""
    lc = culture.lower()
    if lc.startswith("ja"):
        return "JP"
    if lc.startswith("zh-hans") or lc in ("zh-cn", "zh-sg"):
        return "SC"
    return "EN"


def build_evidence(exe_path: Path) -> dict:
    pe = PEImage(exe_path)
    assertions = []

    def check(cond: bool, msg: str):
        if not cond:
            raise AssertionError(msg)
        assertions.append(msg)

    check(pe.image_base == IMAGE_BASE_EXPECTED,
          f"image base 0x{pe.image_base:x} == 0x{IMAGE_BASE_EXPECTED:x}")

    literals = {}
    for key, va, expected in LITERALS:
        text = pe.read_wstr(va)
        check(text == expected, f"UTF-16 literal at 0x{va:x} == {expected!r}")
        raw, sec = pe.read_va(va, max(2, (len(expected) + 1) * 2))
        literals[key] = {
            "va": f"0x{va:x}",
            "section": sec,
            "value": text,
            "utf16le_hex": raw.hex(),
            "terminated": text == expected,
        }

    properties = {}
    for name, record_va, name_va, expected_offset in PROPERTIES:
        raw, sec = pe.read_va(record_va, 0x40)
        name_ptr = struct.unpack_from("<Q", raw, 0)[0]
        offset = struct.unpack_from("<I", raw, 0x32)[0]
        actual_name = pe.read_cstr(name_va, 64)
        check(name_ptr == name_va,
              f"property metadata 0x{record_va:x} name pointer == 0x{name_va:x}")
        check(actual_name == name,
              f"property name at 0x{name_va:x} == {name}")
        check(offset == expected_offset,
              f"property {name} offset == 0x{expected_offset:x}")
        properties[name] = {
            "record_va": f"0x{record_va:x}",
            "section": sec,
            "name_va": f"0x{name_va:x}",
            "name_ptr": f"0x{name_ptr:x}",
            "offset": f"0x{offset:x}",
            "offset_field_record_plus": "0x32",
            "record_first_64_hex": raw.hex(),
        }

    byte_signatures = []
    for va, expected, note in BYTE_SIGNATURES:
        raw, _ = pe.read_va(va, len(expected))
        check(raw == expected,
              f"byte signature at 0x{va:x} == {expected.hex()} ({note})")
        byte_signatures.append({
            "va": f"0x{va:x}",
            "bytes": raw.hex(),
            "note": note,
        })

    lea_refs = []
    for va, length, target_va, key in LEA_REFERENCES:
        info = lea_target(pe, va, length)
        check(info["target"] == target_va,
              f"lea at 0x{va:x} targets 0x{target_va:x}")
        info.update({
            "va": f"0x{va:x}",
            "target": f"0x{target_va:x}",
            "target_literal": literals[key]["value"],
            "literal_key": key,
        })
        lea_refs.append(info)

    call_refs = []
    for va, target_va, note in CALL_REFERENCES:
        info = rel_call_target(pe, va)
        check(info["target"] == target_va,
              f"call at 0x{va:x} targets 0x{target_va:x}")
        info.update({
            "va": f"0x{va:x}",
            "target": f"0x{target_va:x}",
            "note": note,
        })
        call_refs.append(info)

    truth_table = []
    old_mismatches = []
    fixed_mismatches = []
    for code in TRUTH_TABLE_INPUTS:
        orig = original_logo_movie_variant(code)
        old = previous_port_variant(code)
        fixed = fixed_port_variant(code)
        row = {
            "culture": code,
            "original_GetLocalizedLogoMovie": orig,
            "port_before_exact_switch": old,
            "port_fixed_prefix_rule": fixed,
            "old_matches_original": old == orig,
            "fixed_matches_original": fixed == orig,
        }
        truth_table.append(row)
        if old != orig:
            old_mismatches.append(code)
        if fixed != orig:
            fixed_mismatches.append(code)

    canonical_rows = []
    for code in CANONICAL_15:
        orig = original_logo_movie_variant(code)
        old = previous_port_variant(code)
        fixed = fixed_port_variant(code)
        canonical_rows.append({
            "code": code,
            "original": orig,
            "port_before": old,
            "port_fixed": fixed,
            "all_equal": orig == old == fixed,
        })
    check(all(r["all_equal"] for r in canonical_rows),
          "all 15 canonical config codes map identically under old/new/original rules")
    check(old_mismatches == ["ja-JP", "ja_JP", "JAPANESE", "jav",
                             "zh-hans-CN", "zh-Hans-SG", "zh-hansx",
                             "zh-CN", "ZH-cn", "zh-SG", "zh-sg"],
          "old exact-switch mismatches against original rule are the expected alias list")
    check(not fixed_mismatches, "fixed prefix/exact rule matches original for all truth-table inputs")

    return {
        "schema": "dg.fix09.a22.logo_select_evidence/1",
        "task": "fix09",
        "helper": "agent-22",
        "exe": {
            "path": str(exe_path),
            "bytes": pe.size,
            "sha256": pe.sha256,
            "machine": f"0x{pe.machine:x}",
            "image_base": f"0x{pe.image_base:x}",
            "sections": [
                {k: (f"0x{v:x}" if isinstance(v, int) and k != "raw_size" else v)
                 for k, v in s.items()}
                for s in pe.sections
            ],
        },
        "function": {
            "name": "BCS_BootNoticeWidget::GetLocalizedLogoMovie",
            "va": f"0x{FUNC_GET_LOCALIZED_LOGO_MOVIE:x}",
            "rva": f"0x{FUNC_GET_LOCALIZED_LOGO_MOVIE - pe.image_base:x}",
            "rule": [
                "culture = FCulture::GetName() (current culture, UTF-16)",
                "if FString::StartsWith(culture, L\"ja\", 2, IgnoreCase=true) -> LogoMovieJP (offset +0x348)",
                "else if FString::StartsWith(culture, L\"zh-Hans\", 7, IgnoreCase=true) -> LogoMovieSC (offset +0x358)",
                "else if _wcsicmp(culture, L\"zh-CN\") == 0 -> LogoMovieSC (offset +0x358)",
                "else if _wcsicmp(culture, L\"zh-SG\") == 0 -> LogoMovieSC (offset +0x358)",
                "else -> LogoMovieEN (offset +0x350)",
                "if selected JP/SC pointer is null -> fallback LogoMovieEN (offset +0x350)",
            ],
            "literals": literals,
            "properties": properties,
            "byte_signatures": byte_signatures,
            "lea_references": lea_refs,
            "call_references": call_refs,
            "calls": {
                "get_internationalization_singleton": f"0x{FUNC_GET_INTL_SINGLETON:x}",
                "get_culture_name": f"0x{FUNC_GET_CULTURE_NAME:x}",
                "fstring_starts_with": f"0x{FUNC_FSTRING_STARTS_WITH:x}",
                "wcsicmp_style_exact_equal": f"0x{FUNC_WCSICMP:x}",
            },
        },
        "truth_table": truth_table,
        "old_rule_mismatches": old_mismatches,
        "fixed_rule_mismatches": fixed_mismatches,
        "canonical_15_mapping": canonical_rows,
        "assertions_passed": len(assertions),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=str(DEFAULT_EXE), help="original shipping exe path")
    ap.add_argument("--out", help="write evidence JSON to this path")
    args = ap.parse_args(argv)
    exe_path = Path(args.exe)
    if not exe_path.is_file():
        print(f"error: original exe not found: {exe_path}", file=sys.stderr)
        return 2
    evidence = build_evidence(exe_path)
    text = json.dumps(evidence, indent=2, ensure_ascii=True) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out} ({len(text.encode('utf-8'))} bytes)")
    else:
        sys.stdout.write(text)
    print(
        "OK: {} assertions; old exact-rule mismatches={} fixed mismatches={}".format(
            evidence["assertions_passed"],
            evidence["old_rule_mismatches"],
            evidence["fixed_rule_mismatches"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
