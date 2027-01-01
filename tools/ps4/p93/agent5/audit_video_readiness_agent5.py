#!/usr/bin/env python3
"""p93 agent-5 helper: movie/video playback readiness audit.

Deterministic, stdlib-only verifier with four evidence modes plus a suite run:

  elf       Parse an Orbis/ELF64 binary and report:
            - sha256/bytes/ELF header/PT_LOAD/needed libs/key section sizes
            - defined/undefined symbol counts and OpenH264 / PS4 decode symbols
            - compiled-flag function bytes (ps4OpenH264HookCompiled,
              ps4FfmpegHookCompiled) with a conservative bool-return classifier
            - string marker counts (decoder availability, hook errors)
            - clean NUL-wrapped '/app0/assets/shaders' token + host-path scan
            - decoder_ready verdict (OpenH264 compiled flag + WelsCreateDecoder
              defined + ISVCDecoder symbol + backend string)
  elf-diff  Compare two ELF scans (sections, NEEDED, defined-symbol delta,
            marker delta) to judge drop-in equivalence.
  source    Static call-path audit of a repo source tree (5ad3c14a or any
            candidate): proves whether PS4 runtime code actually calls
            VideoService::preload/play, wires a presentation service, or
            constructs FamCharacterRuntime, and how boot logo playback works.
  original  Compare the canonical staged movie manifest / video inventory /
            boot config against the original Windows shipping build:
            - original shipping exe string table (ASCII + UTF-16LE)
            - original Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak:
              read every movie at its recorded offset, verify ftyp magic and
              SHA-256 against the inventory (85 movies, 484,012,981 bytes)
            - original pak/ucas/utoc/global.ucas string scan for logo/event/fam
              movie paths and scripted movie command classes
            - staged manifest 85/85 names/source paths/input hashes/categories,
              uniform720 1280x720 High@L4.0 has_ctts=false, -bf 0 args
            - boot_config logo URIs vs inventory Logo category
  suite     Run every mode on pinned local artifacts and emit pass/fail checks
            plus per-mode JSON files into --out-dir.

--self-test runs unit tests for the scanner primitives on synthetic bytes.
Exit code is 0 when the selected mode succeeds (suite: all checks pass).
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import struct
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Pinned identifiers (canonical p93 candidate, 2027-01-01)
# ---------------------------------------------------------------------------
PINNED = {
    "canonical_elf_sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    "canonical_elf_bytes": 8561560,
    "openh264_on_elf_sha256": "8a3b199b44d062ad45c901a848828d5caa5d237df615eeab492f4c823650f7d4",
    "openh264_on_elf_bytes": 9092056,
    "p16_fixed_elf_sha256": "9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3",
    "p16_fixed_elf_bytes": 8561560,
    "p16_openh264_elf_sha256": "881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d",
    "p16_openh264_elf_bytes": 9092056,
    "canonical_manifest_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "canonical_video_inventory_sha256": "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    "canonical_boot_config_sha256": "79292385cd714a6988385a7e52bc5a276411196f9e15824049511c2e985750c2",
    "original_exe_sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
    "original_exe_bytes": 151393064,
    "original_pak_bytes": 592471391,
    "movie_count": 85,
    "movie_categories": {"Event": 14, "Fam": 54, "Logo": 3, "Player": 14},
    "movie_input_bytes": 484012981,
    "manifest_output_bytes": 118386369,
    "manifest_pack_digest": "a670e088",
}

HOST_TOKENS: Sequence[Tuple[str, bytes]] = (
    ("C:/Program Files/Git", b"C:/Program Files/Git"),
    ("Program Files", b"Program Files"),
    ("C:/", b"C:/"),
    ("C:\\", b"C:\\"),
    ("dgps4-a", b"dgps4-a"),
    ("/c/dgps4", b"/c/dgps4"),
    ("\\Users\\", b"\\Users\\"),
    ("/Users/", b"/Users/"),
    ("AppData", b"AppData"),
)

CLEAN_SHADER = b"/app0/assets/shaders"

# name -> raw bytes searched in the ELF file image
ELF_MARKERS: Sequence[Tuple[str, bytes]] = (
    ("openh264_off_marker", b"DG_VIDEO_ENABLE_OPENH264=OFF"),
    ("openh264_on_marker", b"DG_VIDEO_ENABLE_OPENH264=ON"),
    ("openh264_not_compiled_msg",
     b"OpenH264 software decode hook not compiled in this build"),
    ("openh264_compiled_msg",
     b"OpenH264 v2.6.0 software decode hook + in-tree MP4 demuxer compiled in"),
    ("openh264_backend_string", b"ps4-openh264-software-decode"),
    ("wels_create_decoder_string", b"WelsCreateDecoder"),
    ("isvc_decoder_string", b"ISVCDecoder"),
    ("openh264_factory_string", b"createPs4OpenH264DecodeHook"),
    ("decode_hook_null_msg", b"PS4 decode hook factory returned null"),
    ("video_preload_failed_msg", b"video preload failed"),
    ("ffmpeg_not_compiled_msg",
     b"FFmpeg software decode hook is not compiled in this build"),
    ("ffmpeg_compiled_msg", b"FFmpeg software decode hook compiled in"),
    ("videodec2_not_enabled_msg", b"hardware sceVideodec2 is not enabled"),
    ("bframe_reject_msg",
     b"composition offsets (B-frame reordering) are not supported"),
    ("avplayer_rejected_msg", b"sceAvPlayer"),
    ("fam_character_runtime_string", b"FamCharacterRuntime"),
    ("av_loop_adapter_string", b"AvLoopAdapter"),
    ("av_runtime_string", b"AvRuntime"),
    ("video_smoke_string", b"video_smoke"),
)

ORIGINAL_PACKAGE_TOKENS: Sequence[Tuple[str, str]] = (
    ("pak", "T_PRERENDER_OP_EN"),
    ("pak", "T_PRERENDER_OP_JP"),
    ("pak", "T_PRERENDER_OP_SC"),
    ("pak", "Movie/Logo"),
    ("pak", "Movie/Event"),
    ("pak", "Movie/Fam"),
    ("pak", "Bacchus/Movie"),
    ("ucas", "T_PRERENDER_OP_EN"),
    ("ucas", "T_PRERENDER_OP_JP"),
    ("ucas", "T_PRERENDER_OP_SC"),
    ("ucas", "Movie/Logo"),
    ("ucas", "Movie/Event"),
    ("ucas", "Movie/Fam"),
    ("ucas", "Bacchus/Movie"),
    ("utoc", "T_PRERENDER_OP_EN"),
    ("utoc", "T_PRERENDER_OP_JP"),
    ("utoc", "T_PRERENDER_OP_SC"),
    ("global.ucas", "BCS_ChobiCommand_PlayMovie"),
    ("global.ucas", "BCS_ChobiCommand_PreloadMovie"),
    ("global.ucas", "PlayFamTrickCutIn"),
    ("global.ucas", "OpenAndPlayMovie"),
    ("global.ucas", "LogoMovie"),
    ("global.ucas", "PlayMovie"),
)

DECODE_SYMBOL_TOKENS = (
    "WelsCreateDecoder",
    "WelsDestroyDecoder",
    "WelsGetCodecVersion",
    "ISVCDecoder",
    "OpenH264DecodeHook",
    "createPs4OpenH264DecodeHook",
    "ps4OpenH264HookCompiled",
    "createPs4FfmpegDecodeHook",
    "ps4FfmpegHookCompiled",
    "createPs4VideoDecodeHook",
    "queryPs4VideoBackendAvailability",
    "selectPs4DecodeBackend",
    "createPs4VideoDecodeSource",
    "Ps4VideoDecodeSource",
)

EXE_TOKENS: Sequence[str] = (
    "T_PRERENDER_OP_EN",
    "T_PRERENDER_OP_JP",
    "T_PRERENDER_OP_SC",
    "Movie/Logo",
    "BCS_ChobiCommand_PlayMovie",
    "BCS_ChobiCommand_PreloadMovie",
    "BCS_ChobiCommand_PlayFullscreenMovie",
    "BCS_ChobiCommand_PlaySkillMovie",
    "BCS_ChobiCommand_PauseMovie",
    "BCS_ChobiCommand_StopMovie",
    "PlayMovie",
    "PreloadMovie",
    "PlayFullscreenMovie",
    "PlaySkillMovie",
    "PlayFamTrickCutIn",
    "OpenAndPlayMovie",
    "MoviePlayer",
    "Movie/Event",
    "Bacchus/Movie",
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def count_nul_wrapped(data: bytes, token: bytes) -> int:
    """Exact NUL-before and NUL-after occurrence count (not substring)."""
    return data.count(b"\x00" + token + b"\x00")


def find_all(data: bytes, token: bytes, limit: int = 16) -> List[int]:
    out: List[int] = []
    start = 0
    while len(out) < limit:
        idx = data.find(token, start)
        if idx < 0:
            break
        out.append(idx)
        start = idx + 1
    return out


def classify_bool_return(head: bytes) -> Optional[bool]:
    """Conservative classifier for tiny x86-64 bool-return functions."""
    b = head[:16]
    if b"\xb0\x01" in b[:12] or b"\xb8\x01\x00\x00\x00" in b[:14]:
        return True
    if (b"\x31\xc0" in b[:12] or b"\xb0\x00" in b[:12]
            or b"\xb8\x00\x00\x00\x00" in b[:14]):
        return False
    return None


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def code_part(line: str) -> str:
    """Strip // comments and surrounding whitespace (audit is line-based)."""
    idx = line.find("//")
    if idx >= 0:
        line = line[:idx]
    return line.strip()


# ---------------------------------------------------------------------------
# ELF64 parser
# ---------------------------------------------------------------------------
def parse_elf64(data: bytes) -> Dict[str, Any]:
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("not an ELF file")
    if data[4] != 2 or data[5] != 1:
        raise ValueError("expected ELF64 little-endian")
    (e_type, e_machine, e_version, e_entry, e_phoff, e_shoff, e_flags,
     e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum,
     e_shstrndx) = struct.unpack_from("<HHIQQQIHHHHHH", data, 16)

    phdrs: List[Dict[str, Any]] = []
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        (p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz,
         p_align) = struct.unpack_from("<IIQQQQQQ", data, off)
        phdrs.append({
            "index": i, "p_type": p_type, "p_flags": p_flags,
            "p_offset": p_offset, "p_vaddr": p_vaddr, "p_filesz": p_filesz,
            "p_memsz": p_memsz, "p_align": p_align,
        })

    raw_sh: List[Dict[str, Any]] = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        (sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size, sh_link,
         sh_info, sh_addralign, sh_entsize) = struct.unpack_from(
            "<IIQQQQIIQQ", data, off)
        raw_sh.append({
            "index": i, "name_off": sh_name, "sh_type": sh_type,
            "sh_flags": sh_flags, "sh_addr": sh_addr, "sh_offset": sh_offset,
            "sh_size": sh_size, "sh_link": sh_link, "sh_info": sh_info,
            "sh_addralign": sh_addralign, "sh_entsize": sh_entsize,
        })

    shstr = b""
    if 0 <= e_shstrndx < len(raw_sh):
        s = raw_sh[e_shstrndx]
        shstr = data[s["sh_offset"]:s["sh_offset"] + s["sh_size"]]

    def cstr(buf: bytes, off: int) -> str:
        if off < 0 or off >= len(buf):
            return ""
        end = buf.find(b"\x00", off)
        if end < 0:
            end = len(buf)
        return buf[off:end].decode("utf-8", "replace")

    sections: Dict[str, Dict[str, Any]] = {}
    for s in raw_sh:
        s["name"] = cstr(shstr, s["name_off"])
        sections[s["name"]] = s

    needed: List[str] = []
    dyn = sections.get(".dynamic")
    dynstr_sh = sections.get(".dynstr")
    if dyn and dynstr_sh:
        dynstr = data[dynstr_sh["sh_offset"]:
                      dynstr_sh["sh_offset"] + dynstr_sh["sh_size"]]
        step = 16
        for off in range(dyn["sh_offset"], dyn["sh_offset"] + dyn["sh_size"], step):
            d_tag, d_val = struct.unpack_from("<qQ", data, off)
            if d_tag == 0:
                break
            if d_tag == 1:  # DT_NEEDED
                needed.append(cstr(dynstr, d_val))

    syms: List[Dict[str, Any]] = []
    for table in (".dynsym", ".symtab"):
        s = sections.get(table)
        if not s or s["sh_entsize"] < 24:
            continue
        link = s["sh_link"]
        strtab = b""
        if 0 <= link < len(raw_sh):
            ls = raw_sh[link]
            strtab = data[ls["sh_offset"]:ls["sh_offset"] + ls["sh_size"]]
        n = s["sh_size"] // s["sh_entsize"]
        for i in range(n):
            off = s["sh_offset"] + i * s["sh_entsize"]
            st_name, st_info, st_other, st_shndx, st_value, st_size = (
                struct.unpack_from("<IBBHQQ", data, off))
            name = cstr(strtab, st_name)
            if not name:
                continue
            syms.append({
                "table": table, "name": name, "value": st_value,
                "size": st_size, "shndx": st_shndx,
                "bind": st_info >> 4, "type": st_info & 0xF,
                "defined": st_shndx != 0,
            })

    return {
        "header": {
            "e_type": e_type, "e_machine": e_machine, "e_version": e_version,
            "e_entry": e_entry, "e_phoff": e_phoff, "e_shoff": e_shoff,
            "e_flags": e_flags, "e_ehsize": e_ehsize, "e_phentsize": e_phentsize,
            "e_phnum": e_phnum, "e_shentsize": e_shentsize, "e_shnum": e_shnum,
            "e_shstrndx": e_shstrndx,
        },
        "phdrs": phdrs,
        "sections": sections,
        "needed": needed,
        "syms": syms,
    }


def vaddr_to_offset(elf: Dict[str, Any], vaddr: int) -> Optional[int]:
    for p in elf["phdrs"]:
        if (p["p_type"] == 1 and p["p_vaddr"] <= vaddr
                < p["p_vaddr"] + p["p_filesz"]):
            return p["p_offset"] + (vaddr - p["p_vaddr"])
    return None


def scan_elf(path: str) -> Dict[str, Any]:
    data = open(path, "rb").read()
    elf = parse_elf64(data)
    defined = [s for s in elf["syms"] if s["defined"]]
    undefined = [s for s in elf["syms"] if not s["defined"]]
    defined_names = sorted({s["name"] for s in defined})
    undefined_names = {s["name"] for s in undefined}

    def find_defined_symbol(token: str) -> List[Dict[str, Any]]:
        return [s for s in defined if token in s["name"]]

    def find_undefined_symbol(token: str) -> List[str]:
        return sorted({s["name"] for s in undefined if token in s["name"]})

    decode_symbols: Dict[str, Any] = {}
    for tok in DECODE_SYMBOL_TOKENS:
        ds = find_defined_symbol(tok)
        us = find_undefined_symbol(tok)
        decode_symbols[tok] = {
            "defined_count": len(ds),
            "undefined_count": len(us),
            "defined": [
                {"name": s["name"], "value": hex(s["value"]), "size": s["size"],
                 "type": s["type"], "bind": s["bind"], "table": s["table"]}
                for s in ds[:8]
            ],
            "undefined_sample": us[:4],
        }

    bool_flags: Dict[str, Any] = {}
    for flag_tok in ("ps4OpenH264HookCompiled", "ps4FfmpegHookCompiled",
                     "createPs4OpenH264DecodeHook", "createPs4VideoDecodeHook"):
        hits = find_defined_symbol(flag_tok)
        entry: Dict[str, Any] = {"defined_count": len(hits)}
        if hits:
            sym = sorted(hits, key=lambda s: s["size"], reverse=True)[0]
            file_off = vaddr_to_offset(elf, sym["value"])
            n = sym["size"] if 0 < sym["size"] <= 64 else 24
            head = data[file_off:file_off + n] if file_off is not None else b""
            entry.update({
                "symbol": sym["name"], "value": hex(sym["value"]),
                "size": sym["size"], "file_offset": file_off,
                "head_hex": head[:16].hex(),
            })
            if flag_tok.endswith("HookCompiled"):
                entry["returns_true"] = classify_bool_return(head)
        bool_flags[flag_tok] = entry

    markers: Dict[str, Any] = {}
    for name, tok in ELF_MARKERS:
        cnt = data.count(tok)
        markers[name] = {"count": cnt, "first_offset": data.find(tok)}

    host_scan: Dict[str, Any] = {}
    for name, tok in HOST_TOKENS:
        pos = find_all(data, tok, limit=8)
        host_scan[name] = {"count": data.count(tok), "first_positions": pos}

    clean_token = {
        "token": CLEAN_SHADER.decode("ascii"),
        "raw_count": data.count(CLEAN_SHADER),
        "nul_wrapped_count": count_nul_wrapped(data, CLEAN_SHADER),
        "nul_terminated_count": data.count(CLEAN_SHADER + b"\x00"),
        "raw_positions": find_all(data, CLEAN_SHADER, limit=8),
        "contexts": [],
    }
    for pos in find_all(data, CLEAN_SHADER, limit=4):
        lo = max(0, pos - 48)
        hi = min(len(data), pos + len(CLEAN_SHADER) + 24)
        clean_token["contexts"].append({
            "position": pos,
            "pre_hex": data[lo:pos].hex(),
            "post_hex": data[pos + len(CLEAN_SHADER):hi].hex(),
        })

    key_sections = (".text", ".rodata", ".data", ".data.rel.ro", ".bss",
                    ".symtab", ".strtab", ".dynsym", ".dynstr", ".shstrtab",
                    ".dynamic", ".got", ".plt", ".eh_frame")
    section_sizes = {}
    for name in key_sections:
        s = elf["sections"].get(name)
        if s:
            section_sizes[name] = {
                "size": s["sh_size"], "offset": s["sh_offset"],
                "addr": s["sh_addr"], "type": s["sh_type"],
            }

    load_segments = [{
        "index": p["index"], "flags": p["p_flags"], "offset": p["p_offset"],
        "vaddr": p["p_vaddr"], "filesz": p["p_filesz"],
        "memsz": p["p_memsz"],
    } for p in elf["phdrs"] if p["p_type"] == 1]

    openh264_flag = bool_flags["ps4OpenH264HookCompiled"].get("returns_true")
    ffmpeg_flag = bool_flags["ps4FfmpegHookCompiled"].get("returns_true")
    wels_defined = decode_symbols["WelsCreateDecoder"]["defined_count"] > 0
    # ISVCDecoder is a COM-style OpenH264 interface (no symbol table entry);
    # its presence is proven by the interface name in rodata/libc++ strings.
    isvc_string = markers["isvc_decoder_string"]["count"] > 0
    backend_string = markers["openh264_backend_string"]["count"] > 0
    openh264_factory_defined = (
        decode_symbols["createPs4OpenH264DecodeHook"]["defined_count"] > 0)
    decoder_ready = bool(
        openh264_flag is True and wels_defined and isvc_string
        and backend_string and openh264_factory_defined)
    ffmpeg_ready = bool(ffmpeg_flag is True
                        and decode_symbols["createPs4FfmpegDecodeHook"]["defined_count"] > 0)

    def sym_type_counts(items: Iterable[Dict[str, Any]]) -> Dict[str, int]:
        c: collections.Counter = collections.Counter()
        for s in items:
            kind = {0: "notype", 1: "object", 2: "func", 3: "section",
                    4: "file"}.get(s["type"], str(s["type"]))
            c[kind] += 1
        return dict(sorted(c.items()))

    return {
        "path": os.path.abspath(path),
        "sha256": sha256_bytes(data),
        "bytes": len(data),
        "elf_header": elf["header"],
        "needed_libs": elf["needed"],
        "load_segments": load_segments,
        "key_sections": section_sizes,
        "all_section_count": len(elf["sections"]),
        "symbol_counts": {
            "total": len(elf["syms"]),
            "defined": len(defined),
            "undefined": len(undefined),
            "defined_by_type": sym_type_counts(defined),
            "undefined_by_type": sym_type_counts(undefined),
            "defined_unique_names": len(defined_names),
            "undefined_unique_names": len(undefined_names),
        },
        "decode_symbols": decode_symbols,
        "bool_flags": bool_flags,
        "markers": markers,
        "host_token_scan": host_scan,
        "clean_shader_token": clean_token,
        "verdict": {
            "openh264_compiled_flag_true": openh264_flag,
            "ffmpeg_compiled_flag_true": ffmpeg_flag,
            "wels_create_decoder_defined": wels_defined,
            "isvc_decoder_symbol_defined": decode_symbols["ISVCDecoder"]["defined_count"] > 0,
            "isvc_decoder_string_present": isvc_string,
            "openh264_backend_string_present": backend_string,
            "openh264_factory_defined": openh264_factory_defined,
            "openH264_decoder_ready": decoder_ready,
            "ffmpeg_decoder_ready": ffmpeg_ready,
            "any_decode_hook_ready": bool(decoder_ready or ffmpeg_ready),
        },
    }


def diff_elf_scans(base: Dict[str, Any], other: Dict[str, Any]) -> Dict[str, Any]:
    base_syms = set(base["_defined_symbol_names"])
    other_syms = set(other["_defined_symbol_names"])
    added = sorted(other_syms - base_syms)
    removed = sorted(base_syms - other_syms)

    def is_openh264_symbol(name: str) -> bool:
        lo = name.lower()
        return any(k in lo for k in (
            "openh264", "wels", "isvc", "svc_decoder", "vcd", "codec_api",
            "decoder", "param_set", "slice", "fmo", "nal_", "fragment",
            "crypto", "expand", "deblock", "intra", "inter", "me_", "mc_",
            "score", "wels", "au_", "bitstream", "cabac", "cavlc", "rec_",
            "memory", "thread", "utils", "as264", "pic_", "layer_",
            "parse", "decode", "video_hook", "video::"))

    added_open = [n for n in added if is_openh264_symbol(n)]
    added_other = [n for n in added if n not in set(added_open)]
    removed_open = [n for n in removed if is_openh264_symbol(n)]
    removed_other = [n for n in removed if n not in set(removed_open)]

    sec_names = set(base["key_sections"]) | set(other["key_sections"])
    sec_delta: Dict[str, Any] = {}
    for name in sorted(sec_names):
        b = base["key_sections"].get(name, {}).get("size", 0)
        o = other["key_sections"].get(name, {}).get("size", 0)
        if b != o or (name in base["key_sections"]) != (name in other["key_sections"]):
            sec_delta[name] = {"base": b, "other": o, "delta": o - b}

    marker_delta: Dict[str, Any] = {}
    for name in sorted(set(base["markers"]) | set(other["markers"])):
        b = base["markers"].get(name, {}).get("count", 0)
        o = other["markers"].get(name, {}).get("count", 0)
        if b != o:
            marker_delta[name] = {"base": b, "other": o, "delta": o - b}

    host_delta = {}
    for name in sorted(base["host_token_scan"]):
        b = base["host_token_scan"][name]["count"]
        o = other["host_token_scan"][name]["count"]
        if b != o:
            host_delta[name] = {"base": b, "other": o, "delta": o - b}

    return {
        "base": {"path": base["path"], "sha256": base["sha256"], "bytes": base["bytes"]},
        "other": {"path": other["path"], "sha256": other["sha256"], "bytes": other["bytes"]},
        "bytes_delta": other["bytes"] - base["bytes"],
        "needed_libs_equal": base["needed_libs"] == other["needed_libs"],
        "base_needed_libs": base["needed_libs"],
        "other_needed_libs": other["needed_libs"],
        "elf_entry_equal": base["elf_header"]["e_entry"] == other["elf_header"]["e_entry"],
        "phdr_count_delta": (other["elf_header"]["e_phnum"] - base["elf_header"]["e_phnum"]),
        "section_size_deltas": sec_delta,
        "symbol_counts": {
            "base": base["symbol_counts"],
            "other": other["symbol_counts"],
        },
        "defined_symbols_added_count": len(added),
        "defined_symbols_removed_count": len(removed),
        "added_openh264_classified_count": len(added_open),
        "added_other_symbols_sample": added_other[:40],
        "added_other_symbols_count": len(added_other),
        "removed_symbols_sample": removed[:40],
        "removed_other_symbols_count": len(removed_other),
        "marker_deltas": marker_delta,
        "host_token_deltas": host_delta,
        "verdict": {
            "base_decoder_ready": base["verdict"]["openH264_decoder_ready"],
            "other_decoder_ready": other["verdict"]["openH264_decoder_ready"],
            "same_needed_libs": base["needed_libs"] == other["needed_libs"],
            "zero_removed_defined_symbols": len(removed) == 0,
        },
    }


# ---------------------------------------------------------------------------
# Source call-path audit
# ---------------------------------------------------------------------------
def audit_source(repo: str) -> Dict[str, Any]:
    repo = os.path.abspath(repo)
    ps4_app_dir = os.path.join(repo, "src", "ps4_app")
    files: Dict[str, str] = {}
    for root, _dirs, names in os.walk(ps4_app_dir):
        for n in names:
            if n.endswith((".cpp", ".h", ".hpp")):
                p = os.path.join(root, n)
                files[os.path.relpath(p, repo).replace("\\", "/")] = read_text(p)

    def grep_files(rel_files: Dict[str, str], pattern: str,
                   code_only: bool = True) -> List[Dict[str, Any]]:
        rx = re.compile(pattern)
        hits = []
        for rel, text in sorted(rel_files.items()):
            for i, line in enumerate(text.splitlines(), 1):
                target = code_part(line) if code_only else line
                if code_only and not target:
                    continue
                if rx.search(target):
                    hits.append({"file": rel, "line": i, "text": line.strip()})
        return hits

    video_play_preload_hits = grep_files(
        files,
        r"(?:video|video_service|videoService|presentation)\s*(?:->|\.)\s*"
        r"(?:preload|play|preloadMovie|playMovie)\s*\(")
    decode_hook_hits = grep_files(
        files,
        r"createPs4VideoDecodeHook|createPs4OpenH264DecodeHook|"
        r"createPs4FfmpegDecodeHook")
    presentation_service_hits = grep_files(
        files, r"adopt_presentation_service|set_presentation_service")
    fam_hits = grep_files(files, r"FamCharacterRuntime|fam_runtime")
    host_player_hits = grep_files(
        files, r"AvRuntime|AvLoopAdapter|openHostSource|preloadMovie|playMovie")

    entry = files.get("src/ps4_app/ps4_entry.cpp", "")
    ports_cpp = files.get("src/ps4_app/ps4_runtime_ports.cpp", "")
    ports_h = files.get("src/ps4_app/ps4_runtime_ports.h", "")
    engine_cpp = files.get("src/ps4_app/runtime_engine.cpp", "")
    engine_h = files.get("src/ps4_app/runtime_engine.h", "")

    def lines_matching(text: str, pattern: str) -> List[Dict[str, Any]]:
        rx = re.compile(pattern)
        out = []
        for i, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                out.append({"line": i, "text": line.strip()})
        return out

    engine_video_calls = lines_matching(
        engine_cpp,
        r"(?:video_service|service)\s*(?:->|\.)\s*(?:preload|play|"
        r"preloadMovie|playMovie)\s*\(")
    engine_manifest_lines = lines_matching(engine_cpp, r"loadManifest\(")
    engine_update_lines = lines_matching(engine_cpp, r"video_service->update\(")
    engine_run_story_lines = lines_matching(engine_cpp, r"run_story_script|runStoryScript")
    ports_video_lines = lines_matching(
        ports_cpp,
        r"makePs4VideoServiceConfig|Ps4VideoPresentation|loadManifest\(|"
        r"presentation->tick|video->update|video->stop")
    ports_preload_hits = lines_matching(
        ports_cpp,
        r"(?:video|presentation)\s*(?:->|\.)\s*(?:preload|play)\s*\(")

    # EventRouter::bind_runtime_services body
    router_path = os.path.join(repo, "src", "event_runtime", "src", "event_router.cpp")
    router = read_text(router_path) if os.path.exists(router_path) else ""
    m = re.search(
        r"RuntimeGameplayService& EventRouter::bind_runtime_services\([^)]*\)\s*\{",
        router)
    bind_body = ""
    if m:
        depth = 0
        start = m.end() - 1
        for pos in range(start, len(router)):
            if router[pos] == "{":
                depth += 1
            elif router[pos] == "}":
                depth -= 1
                if depth == 0:
                    bind_body = router[start:pos + 1]
                    break
    router_routes_movie_to_presentation = bool(re.search(
        r"case\s+RouteCategory::Movie:[\s\S]{0,600}presentation_", router))
    router_null_presentation_unrouted = bool(re.search(
        r"if\s*\(\s*presentation_\s*==\s*nullptr\s*\)\s*\{\s*mark_unrouted\(\)",
        router))

    # Boot slice
    boot_dir = os.path.join(repo, "src", "bootslice")
    boot_files: Dict[str, str] = {}
    for root, _dirs, names in os.walk(boot_dir):
        for n in names:
            if n.endswith((".cpp", ".h")):
                p = os.path.join(root, n)
                boot_files[os.path.relpath(p, repo).replace("\\", "/")] = read_text(p)
    boot_decoder_hits = grep_files(
        boot_files,
        r"createPs4VideoDecodeHook|Ps4VideoDecodeHook|Ps4VideoDecodeSource|"
        r"VideoService|Ps4VideoPresentation")
    boot = boot_files.get("src/bootslice/boot_slice.cpp", "")
    boot_timer_facts = {
        "has_ConvertedBootMediaPlayer": "ConvertedBootMediaPlayer::" in boot,
        "references_video_inventory_json": "video_inventory.json" in boot,
        "play_sets_timer_duration": bool(re.search(
            r"d\.duration\s*=\s*duration;\s*\n\s*d\.elapsed\s*=\s*0\.0;\s*\n"
            r"\s*d\.status\s*=\s*boot::BootMediaStatus::Playing;", boot)),
        "update_advances_elapsed_timer": bool(re.search(
            r"if\s*\(dt\s*>\s*0\.0\)\s*d\.elapsed\s*\+=\s*dt;", boot)),
        "uses_metadata_verified_logo": "info.metadata_verified && info.uri == uri" in boot,
        "no_decoder_symbols": len(boot_decoder_hits) == 0,
        "decoder_symbol_hits": boot_decoder_hits,
    }

    # Story bundle movie command census
    story_path = os.path.join(repo, "analysis", "gameplay", "story_bundle.json")
    movie_class_counts: Dict[str, int] = {}
    movie_scripts = 0
    story_assets = 0
    if os.path.exists(story_path):
        sb = json.load(open(story_path, "r", encoding="utf-8"))
        assets = sb.get("assets", [])
        story_assets = len(assets) if isinstance(assets, list) else 0
        def walk(o: Any, counter: collections.Counter) -> None:
            if isinstance(o, dict):
                cn = o.get("class_name")
                if isinstance(cn, str) and "Movie" in cn:
                    counter[cn] += 1
                for v in o.values():
                    walk(v, counter)
            elif isinstance(o, list):
                for v in o:
                    walk(v, counter)
        total: collections.Counter = collections.Counter()
        if isinstance(assets, list):
            for a in assets:
                c: collections.Counter = collections.Counter()
                walk(a, c)
                if c:
                    movie_scripts += 1
                total.update(c)
        movie_class_counts = dict(sorted(total.items()))

    return {
        "repo": repo,
        "files_scanned_ps4_app": len(files),
        "call_path": {
            "ps4_app_video_preload_or_play_callsites": len(video_play_preload_hits) + len(ports_preload_hits),
            "ps4_app_video_preload_or_play_hits": video_play_preload_hits + ports_preload_hits,
            "ps4_app_decode_hook_callsites": len(decode_hook_hits),
            "ps4_app_decode_hook_hits": decode_hook_hits,
            "ps4_app_presentation_service_wiring_callsites": len(presentation_service_hits),
            "ps4_app_presentation_service_wiring_hits": presentation_service_hits,
            "ps4_app_fam_runtime_references": len(fam_hits),
            "ps4_app_fam_runtime_hits": fam_hits,
            "ps4_app_host_player_references": len(host_player_hits),
            "ps4_app_host_player_hits": host_player_hits,
            "engine_video_preload_or_play_callsites": len(engine_video_calls),
            "engine_video_preload_or_play_hits": engine_video_calls,
            "engine_load_manifest_lines": engine_manifest_lines,
            "engine_video_update_lines": engine_update_lines,
            "engine_story_script_hits": engine_run_story_lines,
            "ports_video_wiring_lines": ports_video_lines,
            "ports_preload_or_play_lines": ports_preload_hits,
        },
        "entry_config": {
            "default_repo_root_app0": 'kDefaultRepoRoot = "/app0"' in entry,
            "default_asset_root": 'kDefaultAssetRoot = "/app0/assets"' in entry,
            "enable_boot_slice_true": "engine_config.enable_boot_slice = true;" in entry,
            "enable_video_from_ports": "engine_config.enable_video = ports.config().enable_video;" in entry,
            "allow_missing_assets_false": "engine_config.allow_missing_assets = false;" in entry,
            "ports_enable_video_default_true": "bool enable_video = true;" in ports_h,
        },
        "event_router": {
            "bind_runtime_services_body": bind_body.strip(),
            "bind_runtime_services_adopts_presentation": "presentation" in bind_body,
            "movie_category_routes_to_presentation": router_routes_movie_to_presentation,
            "null_presentation_marks_unrouted": router_null_presentation_unrouted,
        },
        "bootslice": boot_timer_facts,
        "story_bundle": {
            "path": "analysis/gameplay/story_bundle.json",
            "asset_scripts": story_assets,
            "scripts_with_movie_commands": movie_scripts,
            "movie_class_counts": movie_class_counts,
            "movie_command_instances_total": sum(movie_class_counts.values()),
        },
        "verdict": {
            "ps4_app_has_movie_play_callsite": (
                len(video_play_preload_hits) + len(ports_preload_hits)) > 0,
            "ps4_app_has_presentation_service": len(presentation_service_hits) > 0,
            "ps4_app_uses_fam_character_runtime": len(fam_hits) > 0,
            "ps4_app_uses_host_av_player": len(host_player_hits) > 0,
            "ps4_app_calls_decode_hook": len(decode_hook_hits) > 0,
            "bootslice_depends_on_video_decoder": len(boot_decoder_hits) > 0,
            "bootslice_logo_playback_is_metadata_timer_only": bool(
                boot_timer_facts["has_ConvertedBootMediaPlayer"]
                and boot_timer_facts["uses_metadata_verified_logo"]
                and boot_timer_facts["play_sets_timer_duration"]
                and boot_timer_facts["update_advances_elapsed_timer"]
                and boot_timer_facts["no_decoder_symbols"]),
        },
    }


# ---------------------------------------------------------------------------
# Original game comparison
# ---------------------------------------------------------------------------
def audit_original(pak: str, exe: str, inventory_path: str,
                   manifest_path: str, boot_config_path: str,
                   analysis_repo: Optional[str] = None) -> Dict[str, Any]:
    inv_bytes = open(inventory_path, "rb").read()
    inv = json.loads(inv_bytes.decode("utf-8"))
    man = json.load(open(manifest_path, "r", encoding="utf-8"))
    boot = json.load(open(boot_config_path, "r", encoding="utf-8"))

    pak_stat = os.stat(pak)
    pak_sha = sha256_file(pak)
    movies = inv.get("movies", [])
    inv_by_name = {m["name"] + ".mp4": m for m in movies}
    inv_by_rel = {m["pak_path_relative_to_mount"]: m for m in movies}

    # Read each original movie at its recorded pak offset and verify bytes/hash.
    per_movie_results = []
    verified = 0
    total_bytes = 0
    ftyp_ok = 0
    category_counts: collections.Counter = collections.Counter()
    mismatches = []
    with open(pak, "rb") as f:
        for m in movies:
            off = int(m["data_offset"])
            size = int(m["data_size"])
            f.seek(off)
            blob = f.read(size)
            got_len = len(blob)
            got_sha = sha256_bytes(blob)
            ok_len = got_len == size
            ok_sha = got_sha == m.get("sha256")
            ok_ftyp = len(blob) >= 12 and blob[4:8] == b"ftyp"
            if ok_len and ok_sha and ok_ftyp:
                verified += 1
            else:
                mismatches.append({
                    "name": m.get("name"), "offset": off, "size": size,
                    "got_len": got_len, "ok_sha": ok_sha, "ok_ftyp": ok_ftyp,
                    "expected_sha256": m.get("sha256"), "got_sha256": got_sha,
                })
            if ok_ftyp:
                ftyp_ok += 1
            total_bytes += got_len
            category_counts[m.get("category", "?")] += 1
            per_movie_results.append({
                "name": m.get("name"), "category": m.get("category"),
                "relative_path": m.get("relative_path"),
                "data_offset": off, "data_size": size,
                "ftyp_ok": ok_ftyp, "sha256_matches_inventory": ok_sha,
            })

    # Manifest vs inventory
    vids = man.get("videos", [])
    manifest_issues = []
    matched_inventory = 0
    output_ok = 0
    action_counts: collections.Counter = collections.Counter()
    profiles: collections.Counter = collections.Counter()
    levels: collections.Counter = collections.Counter()
    has_ctts: collections.Counter = collections.Counter()
    bf0 = 0
    for v in vids:
        m = inv_by_name.get(v.get("filename"))
        if m is None:
            manifest_issues.append({"filename": v.get("filename"),
                                    "issue": "not_in_inventory"})
        else:
            inp = v.get("input") or {}
            ok = (inp.get("sha256") == m.get("sha256")
                  and inp.get("bytes") == m.get("data_size")
                  and v.get("source_relpath") == m.get("pak_path_relative_to_mount")
                  and v.get("category") == m.get("category"))
            if ok:
                matched_inventory += 1
            else:
                manifest_issues.append({"filename": v.get("filename"),
                                        "issue": "input_mismatch"})
        out = v.get("output") or {}
        args = v.get("ffmpeg_args") or []
        out_ok = (
            out.get("width") == 1280 and out.get("height") == 720
            and out.get("video_codec") == "h264"
            and out.get("profile") == "High"
            and out.get("level") == 40
            and out.get("pix_fmt") == "yuv420p"
            and out.get("has_ctts") is False
            and out.get("top_level_boxes", [])[:2] == ["ftyp", "moov"]
            and "-bf" in args and args[args.index("-bf") + 1:args.index("-bf") + 2] == ["0"]
            and out.get("faststart") is True
        )
        if out_ok:
            output_ok += 1
        else:
            manifest_issues.append({"filename": v.get("filename"),
                                    "issue": "output_not_uniform720_no_bframes"})
        if "-bf" in args and args[args.index("-bf") + 1:args.index("-bf") + 2] == ["0"]:
            bf0 += 1
        action_counts[v.get("action")] += 1
        profiles[out.get("profile")] += 1
        levels[out.get("level")] += 1
        has_ctts[str(out.get("has_ctts"))] += 1

    # Boot config logo URIs vs inventory Logo movies
    logo_movies = boot.get("logo_movies", {})
    logo_checks = {}
    logo_by_stripped = {m["relative_path"]: m for m in movies
                        if m.get("category") == "Logo"}
    for variant, uri in logo_movies.items():
        rel = uri[len("Movie/"):] if uri.startswith("Movie/") else uri
        m = logo_by_stripped.get(rel)
        logo_checks[variant] = {
            "uri": uri, "inventory_present": m is not None,
            "inventory_name": m.get("name") if m else None,
            "inventory_bytes": m.get("data_size") if m else None,
            "inventory_sha256": m.get("sha256") if m else None,
        }

    # Original shipping exe strings (ASCII + UTF-16LE)
    exe_bytes = open(exe, "rb").read()
    exe_scan = {}
    for tok in EXE_TOKENS:
        a = tok.encode("ascii")
        u = tok.encode("utf-16le")
        exe_scan[tok] = {
            "ascii_count": exe_bytes.count(a),
            "ascii_first_offset": exe_bytes.find(a),
            "utf16le_count": exe_bytes.count(u),
            "utf16le_first_offset": exe_bytes.find(u),
        }

    # Original package container strings (pak directory index, IoStore
    # containers) proving the original game ships and references these movies
    # and scripted movie commands.
    pak_abs = os.path.abspath(pak)
    pak_dir = os.path.dirname(pak_abs)
    pak_stem = pak_abs[:-4] if pak_abs.lower().endswith(".pak") else pak_abs
    container_paths = {
        "pak": pak_abs,
        "ucas": pak_stem + ".ucas",
        "utoc": pak_stem + ".utoc",
        "global.ucas": os.path.join(pak_dir, "global.ucas"),
    }
    package_scan: Dict[str, Any] = {"containers": {}, "tokens": {}}
    container_data: Dict[str, bytes] = {}
    for kind, path in container_paths.items():
        if not os.path.exists(path):
            package_scan["containers"][kind] = {
                "path": path, "present": False, "bytes": None, "sha256": None}
            continue
        blob = open(path, "rb").read()
        container_data[kind] = blob
        package_scan["containers"][kind] = {
            "path": path, "present": True, "bytes": len(blob),
            "sha256": sha256_bytes(blob),
        }
    for kind, tok in ORIGINAL_PACKAGE_TOKENS:
        key = kind + ":" + tok
        blob = container_data.get(kind)
        if blob is None:
            package_scan["tokens"][key] = {
                "container": kind, "token": tok, "present": False,
                "count": 0, "first_offset": None}
        else:
            ascii_tok = tok.encode("ascii")
            package_scan["tokens"][key] = {
                "container": kind, "token": tok, "present": True,
                "count": blob.count(ascii_tok),
                "first_offset": blob.find(ascii_tok),
            }

    # Optional: story bundle runtime script census from a repo analysis tree.
    story_census = None
    if analysis_repo:
        sb_path = os.path.join(analysis_repo, "analysis", "gameplay",
                               "story_bundle.json")
        if os.path.exists(sb_path):
            sb = json.load(open(sb_path, "r", encoding="utf-8"))
            total: collections.Counter = collections.Counter()
            def walk(o: Any) -> None:
                if isinstance(o, dict):
                    cn = o.get("class_name")
                    if isinstance(cn, str) and "Movie" in cn:
                        total[cn] += 1
                    for v in o.values():
                        walk(v)
                elif isinstance(o, list):
                    for v in o:
                        walk(v)
            walk(sb.get("assets", []))
            story_census = {
                "story_bundle": "analysis/gameplay/story_bundle.json",
                "movie_class_counts": dict(sorted(total.items())),
                "movie_command_instances_total": sum(total.values()),
            }

    inv_summary = inv.get("summary", {})
    msum = man.get("summary") or {}
    checks = {
        "original_pak_bytes_match_inventory": (
            inv.get("source", {}).get("pak", {}).get("bytes") in (None, pak_stat.st_size)),
        "original_pak_sha256_recorded": (
            inv.get("source", {}).get("pak", {}).get("sha256") in (None, pak_sha)),
        "original_exe_pinned_sha256": sha256_bytes(exe_bytes) == PINNED["original_exe_sha256"],
        "movie_count_85": len(movies) == PINNED["movie_count"],
        "movie_categories_match": dict(category_counts) == PINNED["movie_categories"],
        "movie_total_bytes_match": total_bytes == PINNED["movie_input_bytes"],
        "all_85_original_movies_ftyp_and_sha256_verified": verified == len(movies) == 85,
        "manifest_video_count_85": len(vids) == 85,
        "manifest_85_match_inventory_inputs": matched_inventory == 85,
        "manifest_85_uniform720_no_ctts_bf0": output_ok == 85 and bf0 == 85,
        "manifest_output_bytes_match": (
            (man.get("summary") or {}).get("output_bytes") == PINNED["manifest_output_bytes"]),
        "manifest_all_transcode": dict(action_counts) == {"transcode": 85},
        "manifest_high_l40": dict(profiles) == {"High": 85} and dict(levels) == {40: 85},
        "manifest_has_ctts_all_false": dict(has_ctts) == {"False": 85},
        "manifest_summary_85_85_0": (
            msum.get("inputs") == 85 and msum.get("outputs") == 85
            and msum.get("passed") == 85 and msum.get("failed") == 0),
        "manifest_summary_checks_all_85": (
            bool(msum.get("checks"))
            and all(v == 85 for v in msum.get("checks", {}).values())),
        "manifest_pack_digest_pinned": (
            str(msum.get("pack_digest_sha256", "")).startswith(
                PINNED["manifest_pack_digest"])),
        "boot_config_3_logo_movies_in_inventory": (
            len(logo_movies) == 3
            and all(v["inventory_present"] for v in logo_checks.values())),
        "original_exe_has_movie_command_classes_utf16le": all(
            exe_scan[t]["utf16le_count"] > 0 for t in (
                "BCS_ChobiCommand_PlayMovie",
                "BCS_ChobiCommand_PreloadMovie",
                "BCS_ChobiCommand_PlayFullscreenMovie",
                "BCS_ChobiCommand_PlaySkillMovie",
                "BCS_ChobiCommand_PauseMovie",
                "BCS_ChobiCommand_StopMovie",
            )),
        "original_exe_has_PlayFamTrickCutIn": (
            exe_scan["PlayFamTrickCutIn"]["utf16le_count"] > 0),
        "original_pak_lists_logo_movies": all(
            package_scan["tokens"].get("pak:" + t, {}).get("count", 0) > 0
            for t in ("T_PRERENDER_OP_EN", "T_PRERENDER_OP_JP",
                      "T_PRERENDER_OP_SC", "Movie/Logo")),
        "original_pak_lists_movie_categories": all(
            package_scan["tokens"].get("pak:" + t, {}).get("count", 0) > 0
            for t in ("Movie/Event", "Movie/Fam", "Bacchus/Movie")),
        "original_ucas_utoc_list_logo_and_movie_paths": all(
            package_scan["tokens"].get(k + ":" + t, {}).get("count", 0) > 0
            for k in ("ucas", "utoc")
            for t in ("T_PRERENDER_OP_EN", "T_PRERENDER_OP_JP",
                      "T_PRERENDER_OP_SC")),
        "original_global_ucas_has_movie_command_classes": all(
            package_scan["tokens"].get("global.ucas:" + t, {}).get("count", 0)
            > 0 for t in ("BCS_ChobiCommand_PlayMovie",
                          "BCS_ChobiCommand_PreloadMovie",
                          "PlayFamTrickCutIn", "OpenAndPlayMovie", "PlayMovie")),
    }

    return {
        "artifacts": {
            "pak": {"path": os.path.abspath(pak), "bytes": pak_stat.st_size,
                    "sha256": pak_sha},
            "exe": {"path": os.path.abspath(exe), "bytes": len(exe_bytes),
                    "sha256": sha256_bytes(exe_bytes)},
            "inventory": {
                "path": os.path.abspath(inventory_path),
                "bytes": len(inv_bytes),
                "sha256": sha256_bytes(inv_bytes),
            },
            "manifest": {
                "path": os.path.abspath(manifest_path),
                "bytes": os.path.getsize(manifest_path),
                "sha256": sha256_file(manifest_path),
            },
            "boot_config": {
                "path": os.path.abspath(boot_config_path),
                "bytes": os.path.getsize(boot_config_path),
                "sha256": sha256_file(boot_config_path),
            },
        },
        "original_inventory": {
            "movies": len(movies),
            "verified_ftyp_and_sha256": verified,
            "total_bytes": total_bytes,
            "category_counts": dict(sorted(category_counts.items())),
            "summary_from_inventory": {
                "movie_count": inv_summary.get("movie_count"),
                "total_bytes": inv_summary.get("total_bytes"),
                "by_category": inv_summary.get("by_category"),
            },
            "mismatches": mismatches[:10],
            "logo_movies": [m for m in per_movie_results
                            if m["category"] == "Logo"],
            "per_movie_sample": per_movie_results[:3],
        },
        "canonical_manifest": {
            "videos": len(vids),
            "matched_inventory_inputs": matched_inventory,
            "uniform720_high_l40_no_ctts_bf0": output_ok,
            "output_bytes": (man.get("summary") or {}).get("output_bytes"),
            "input_bytes": (man.get("summary") or {}).get("input_bytes"),
            "actions": dict(action_counts),
            "profiles": dict(profiles),
            "levels": dict(levels),
            "has_ctts": dict(has_ctts),
            "bf0_arg_count": bf0,
            "policy": man.get("policy"),
            "summary": man.get("summary"),
            "issues": manifest_issues[:10],
        },
        "boot_logo_checks": logo_checks,
        "original_exe_string_scan": exe_scan,
        "original_package_scan": package_scan,
        "story_bundle_census": story_census,
        "checks": checks,
        "verdict": {
            "all_checks_pass": all(checks.values()),
            "failed_checks": [k for k, v in checks.items() if not v],
        },
    }


# ---------------------------------------------------------------------------
# Suite
# ---------------------------------------------------------------------------
def run_suite(args: argparse.Namespace) -> Dict[str, Any]:
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    def write_json(name: str, obj: Any) -> str:
        p = os.path.join(out_dir, name)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, sort_keys=True)
            f.write("\n")
        return p

    def with_names(scan_obj: Dict[str, Any], path: str) -> Dict[str, Any]:
        out = dict(scan_obj)
        out["_defined_symbol_names"] = sorted({
            s["name"] for s in parse_elf64(open(path, "rb").read())["syms"]
            if s["defined"]})
        return out

    elf_canonical = scan_elf(args.elf_canonical)
    elf_openh264 = scan_elf(args.elf_openh264)
    elf_p16 = scan_elf(args.elf_p16)
    elf_p16_oh264 = scan_elf(args.elf_p16_openh264)
    elf_canonical_nosyms = with_names(elf_canonical, args.elf_canonical)
    elf_openh264_nosyms = with_names(elf_openh264, args.elf_openh264)
    elf_p16_nosyms = with_names(elf_p16, args.elf_p16)
    elf_p16_oh264_nosyms = with_names(elf_p16_oh264,
                                       args.elf_p16_openh264)

    diff_on = diff_elf_scans(elf_canonical_nosyms, elf_openh264_nosyms)
    diff_p16 = diff_elf_scans(elf_canonical_nosyms, elf_p16_nosyms)
    diff_combined = diff_elf_scans(elf_canonical_nosyms,
                                   elf_p16_oh264_nosyms)
    diff_combined_vs_on = diff_elf_scans(elf_openh264_nosyms,
                                         elf_p16_oh264_nosyms)
    diff_combined_vs_p16 = diff_elf_scans(elf_p16_nosyms,
                                          elf_p16_oh264_nosyms)
    source = audit_source(args.repo)
    original = audit_original(
        args.pak, args.exe, args.inventory, args.manifest, args.boot_config,
        args.repo)

    files = {
        "elf_canonical_a1b86d9f.json": write_json(
            "elf_canonical_a1b86d9f.json", elf_canonical),
        "elf_openh264_on_8a3b199b.json": write_json(
            "elf_openh264_on_8a3b199b.json", elf_openh264),
        "elf_p16_fixed_9f39fd06.json": write_json(
            "elf_p16_fixed_9f39fd06.json", elf_p16),
        "elf_p16_openh264_881542f9.json": write_json(
            "elf_p16_openh264_881542f9.json", elf_p16_oh264),
        "elf_diff_openh264_on_vs_canonical.json": write_json(
            "elf_diff_openh264_on_vs_canonical.json", diff_on),
        "elf_diff_p16_vs_canonical.json": write_json(
            "elf_diff_p16_vs_canonical.json", diff_p16),
        "elf_diff_p16_openh264_vs_canonical.json": write_json(
            "elf_diff_p16_openh264_vs_canonical.json", diff_combined),
        "elf_diff_p16_openh264_vs_openh264_on.json": write_json(
            "elf_diff_p16_openh264_vs_openh264_on.json",
            diff_combined_vs_on),
        "elf_diff_p16_openh264_vs_p16.json": write_json(
            "elf_diff_p16_openh264_vs_p16.json", diff_combined_vs_p16),
        "source_callpath_audit.json": write_json(
            "source_callpath_audit.json", source),
        "original_game_video_comparison.json": write_json(
            "original_game_video_comparison.json", original),
    }

    def host_zero(scan: Dict[str, Any]) -> bool:
        return all(v["count"] == 0 for v in scan["host_token_scan"].values())

    clean_shader_ok = lambda scan: (
        scan["clean_shader_token"]["nul_wrapped_count"] == 1
        and scan["clean_shader_token"]["raw_count"] == 1)

    checks = {
        "canonical_elf_sha256_pinned": (
            elf_canonical["sha256"] == PINNED["canonical_elf_sha256"]
            and elf_canonical["bytes"] == PINNED["canonical_elf_bytes"]),
        "canonical_elf_zero_host_tokens": host_zero(elf_canonical),
        "canonical_elf_single_clean_shader_token": clean_shader_ok(elf_canonical),
        "canonical_elf_decoder_not_ready_documented_gap": (
            elf_canonical["verdict"]["openH264_decoder_ready"] is False),
        "canonical_elf_has_null_factory_error_string": (
            elf_canonical["markers"]["decode_hook_null_msg"]["count"] == 1),
        "openh264_on_elf_sha256_pinned": (
            elf_openh264["sha256"] == PINNED["openh264_on_elf_sha256"]
            and elf_openh264["bytes"] == PINNED["openh264_on_elf_bytes"]),
        "openh264_on_elf_decoder_ready": (
            elf_openh264["verdict"]["openH264_decoder_ready"] is True),
        "openh264_on_elf_zero_host_tokens": host_zero(elf_openh264),
        "openh264_on_elf_single_clean_shader_token": clean_shader_ok(elf_openh264),
        "openh264_on_elf_same_needed_libs_as_canonical": (
            diff_on["needed_libs_equal"] is True),
        "openh264_on_elf_only_adds_symbols_no_removals": (
            diff_on["defined_symbols_removed_count"] == 0),
        "p16_elf_sha256_pinned": (
            elf_p16["sha256"] == PINNED["p16_fixed_elf_sha256"]
            and elf_p16["bytes"] == PINNED["p16_fixed_elf_bytes"]),
        "p16_elf_decoder_still_not_ready": (
            elf_p16["verdict"]["openH264_decoder_ready"] is False),
        "p16_openh264_elf_sha256_pinned": (
            elf_p16_oh264["sha256"] == PINNED["p16_openh264_elf_sha256"]
            and elf_p16_oh264["bytes"] == PINNED["p16_openh264_elf_bytes"]),
        "p16_openh264_elf_decoder_ready": (
            elf_p16_oh264["verdict"]["openH264_decoder_ready"] is True),
        "p16_openh264_elf_zero_host_tokens": host_zero(elf_p16_oh264),
        "p16_openh264_elf_single_clean_shader_token":
            clean_shader_ok(elf_p16_oh264),
        "p16_openh264_elf_same_needed_libs_as_canonical": (
            diff_combined["needed_libs_equal"] is True),
        "p16_openh264_elf_only_adds_symbols_no_removals": (
            diff_combined["defined_symbols_removed_count"] == 0),
        "p16_openh264_equals_openh264_on_plus_p16_text_delta": (
            diff_combined_vs_on["bytes_delta"] == 0
            and diff_combined_vs_on["defined_symbols_added_count"] == 0
            and diff_combined_vs_on["defined_symbols_removed_count"] == 0
            and diff_combined_vs_on["needed_libs_equal"] is True
            and list(diff_combined_vs_on["section_size_deltas"].keys())
                == [".text"]
            and diff_combined_vs_on["section_size_deltas"][".text"]["delta"]
                == 16),
        "p16_openh264_equals_p16_plus_openh264_delta": (
            diff_combined_vs_p16["bytes_delta"] == diff_on["bytes_delta"]
            and diff_combined_vs_p16["defined_symbols_added_count"]
                == diff_on["defined_symbols_added_count"]
            and diff_combined_vs_p16["defined_symbols_removed_count"] == 0
            and diff_combined_vs_p16["needed_libs_equal"] is True),
        "source_ps4_app_zero_movie_play_callsites": (
            source["verdict"]["ps4_app_has_movie_play_callsite"] is False),
        "source_ps4_app_no_presentation_service": (
            source["verdict"]["ps4_app_has_presentation_service"] is False),
        "source_ps4_app_no_decode_hook_calls": (
            source["verdict"]["ps4_app_calls_decode_hook"] is False),
        "source_ps4_app_no_fam_character_runtime": (
            source["verdict"]["ps4_app_uses_fam_character_runtime"] is False),
        "source_ps4_app_no_host_av_player": (
            source["verdict"]["ps4_app_uses_host_av_player"] is False),
        "canonical_and_openh264_elfs_exclude_fam_av_smoke": all(
            scan["markers"][m]["count"] == 0
            for scan in (elf_canonical, elf_openh264)
            for m in ("fam_character_runtime_string", "av_loop_adapter_string",
                      "av_runtime_string", "video_smoke_string")),
        "source_bootslice_no_decoder_dependency": (
            source["verdict"]["bootslice_depends_on_video_decoder"] is False
            and source["verdict"]["bootslice_logo_playback_is_metadata_timer_only"]
            is True),
        "source_event_router_bind_has_no_presentation": (
            source["event_router"]["bind_runtime_services_adopts_presentation"] is False
            and source["event_router"]["movie_category_routes_to_presentation"] is True
            and source["event_router"]["null_presentation_marks_unrouted"] is True),
        "source_entry_config_app0_bootslice_video": all(
            source["entry_config"].values()),
        "original_all_checks_pass": original["verdict"]["all_checks_pass"],
        "canonical_manifest_sha_pinned": (
            original["artifacts"]["manifest"]["sha256"] == PINNED["canonical_manifest_sha256"]),
        "canonical_video_inventory_sha_pinned": (
            original["artifacts"]["inventory"]["sha256"] == PINNED["canonical_video_inventory_sha256"]),
        "canonical_boot_config_sha_pinned": (
            original["artifacts"]["boot_config"]["sha256"] == PINNED["canonical_boot_config_sha256"]),
        "story_bundle_has_movie_commands": (
            source["story_bundle"]["movie_command_instances_total"] > 0),
        "original_exe_movie_classes_present": (
            original["checks"]["original_exe_has_movie_command_classes_utf16le"]
            and original["checks"]["original_exe_has_PlayFamTrickCutIn"]),
    }

    aggregate = {
        "schema": "dgps4.p93.agent5.video-readiness.v1",
        "generated_by": "tools/ps4/p93/agent5/audit_video_readiness_agent5.py",
        "pinned": PINNED,
        "checks_total": len(checks),
        "checks_passed": sum(1 for v in checks.values() if v),
        "checks": checks,
        "failed_checks": [k for k, v in checks.items() if not v],
        "verdict": "VIDEO_READINESS_AUDIT_PASS" if all(checks.values())
        else "VIDEO_READINESS_AUDIT_FAIL",
        "summary": {
            "canonical_elf": {
                "sha256": elf_canonical["sha256"],
                "bytes": elf_canonical["bytes"],
                "decoder_ready": elf_canonical["verdict"]["openH264_decoder_ready"],
                "wels_defined": elf_canonical["verdict"]["wels_create_decoder_defined"],
                "null_factory_msg_count": elf_canonical["markers"]["decode_hook_null_msg"]["count"],
            },
            "openh264_on_elf": {
                "sha256": elf_openh264["sha256"],
                "bytes": elf_openh264["bytes"],
                "decoder_ready": elf_openh264["verdict"]["openH264_decoder_ready"],
                "wels_defined": elf_openh264["verdict"]["wels_create_decoder_defined"],
                "isvc_decoder_string_present":
                    elf_openh264["verdict"]["isvc_decoder_string_present"],
                "ps4OpenH264HookCompiled_head_hex":
                    elf_openh264["bool_flags"]["ps4OpenH264HookCompiled"].get("head_hex"),
                "needed_libs": elf_openh264["needed_libs"],
            },
            "p16_elf": {
                "sha256": elf_p16["sha256"],
                "bytes": elf_p16["bytes"],
                "decoder_ready": elf_p16["verdict"]["openH264_decoder_ready"],
            },
            "p16_openh264_elf": {
                "sha256": elf_p16_oh264["sha256"],
                "bytes": elf_p16_oh264["bytes"],
                "decoder_ready":
                    elf_p16_oh264["verdict"]["openH264_decoder_ready"],
                "wels_defined":
                    elf_p16_oh264["verdict"]["wels_create_decoder_defined"],
                "isvc_decoder_string_present":
                    elf_p16_oh264["verdict"]
                    ["isvc_decoder_string_present"],
                "ps4OpenH264HookCompiled_head_hex":
                    elf_p16_oh264["bool_flags"]["ps4OpenH264HookCompiled"]
                    .get("head_hex"),
                "needed_libs": elf_p16_oh264["needed_libs"],
            },
            "elf_diff_p16_openh264_vs_canonical": {
                "bytes_delta": diff_combined["bytes_delta"],
                "section_size_deltas": diff_combined["section_size_deltas"],
                "added_defined_symbols":
                    diff_combined["defined_symbols_added_count"],
                "removed_defined_symbols":
                    diff_combined["defined_symbols_removed_count"],
                "same_needed_libs": diff_combined["needed_libs_equal"],
            },
            "elf_diff_p16_openh264_vs_openh264_on": {
                "bytes_delta": diff_combined_vs_on["bytes_delta"],
                "section_size_deltas":
                    diff_combined_vs_on["section_size_deltas"],
                "added_defined_symbols":
                    diff_combined_vs_on["defined_symbols_added_count"],
                "removed_defined_symbols":
                    diff_combined_vs_on["defined_symbols_removed_count"],
                "same_needed_libs":
                    diff_combined_vs_on["needed_libs_equal"],
            },
            "elf_diff_openh264_on": {
                "bytes_delta": diff_on["bytes_delta"],
                "section_size_deltas": diff_on["section_size_deltas"],
                "added_defined_symbols": diff_on["defined_symbols_added_count"],
                "removed_defined_symbols": diff_on["defined_symbols_removed_count"],
                "added_other_symbols_count": diff_on["added_other_symbols_count"],
                "same_needed_libs": diff_on["needed_libs_equal"],
            },
            "elf_diff_p16": {
                "bytes_delta": diff_p16["bytes_delta"],
                "section_size_deltas": diff_p16["section_size_deltas"],
                "added_defined_symbols": diff_p16["defined_symbols_added_count"],
                "removed_defined_symbols": diff_p16["defined_symbols_removed_count"],
            },
            "source": {
                "ps4_app_video_preload_or_play_callsites":
                    source["call_path"]["ps4_app_video_preload_or_play_callsites"],
                "ps4_app_decode_hook_callsites":
                    source["call_path"]["ps4_app_decode_hook_callsites"],
                "ps4_app_presentation_service_wiring_callsites":
                    source["call_path"]["ps4_app_presentation_service_wiring_callsites"],
                "bootslice_logo_playback_is_metadata_timer_only":
                    source["verdict"]["bootslice_logo_playback_is_metadata_timer_only"],
                "story_bundle_movie_command_instances":
                    source["story_bundle"]["movie_command_instances_total"],
                "story_bundle_movie_class_counts":
                    source["story_bundle"]["movie_class_counts"],
            },
            "original": {
                "movies_verified": original["original_inventory"]["verified_ftyp_and_sha256"],
                "movie_bytes": original["original_inventory"]["total_bytes"],
                "manifest_uniform720_ok":
                    original["canonical_manifest"]["uniform720_high_l40_no_ctts_bf0"],
                "manifest_output_bytes":
                    original["canonical_manifest"]["output_bytes"],
                "manifest_pack_digest_sha256":
                    original["canonical_manifest"]["summary"].get(
                        "pack_digest_sha256"),
                "exe_movie_class_utf16_counts": {
                    t: original["original_exe_string_scan"][t]["utf16le_count"]
                    for t in ("BCS_ChobiCommand_PlayMovie",
                              "BCS_ChobiCommand_PreloadMovie",
                              "BCS_ChobiCommand_PlayFullscreenMovie",
                              "BCS_ChobiCommand_PlaySkillMovie",
                              "BCS_ChobiCommand_PauseMovie",
                              "BCS_ChobiCommand_StopMovie",
                              "PlayFamTrickCutIn")
                },
                "original_package_token_counts": {
                    k: v["count"] for k, v in
                    sorted(original["original_package_scan"]["tokens"].items())
                },
                "original_package_container_bytes": {
                    k: v["bytes"] for k, v in
                    original["original_package_scan"]["containers"].items()
                },
            },
        },
        "artifact_files": {k: os.path.basename(v) for k, v in files.items()},
    }
    agg_path = write_json("video_readiness_audit.json", aggregate)
    aggregate["artifact_files"]["video_readiness_audit.json"] = os.path.basename(agg_path)
    write_json("video_readiness_audit.json", aggregate)
    return aggregate


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------
def run_self_test() -> Dict[str, Any]:
    checks: List[Tuple[str, bool]] = []
    clean = b"\x00/app0/assets/shaders\x00"

    checks.append(("nul_wrapped_clean_exact_1",
                   count_nul_wrapped(clean, CLEAN_SHADER) == 1))
    checks.append(("nul_wrapped_mangled_host_path_is_0",
                   count_nul_wrapped(
                       b"\x00C:/Program Files/Git/app0/assets/shaders\x00",
                       CLEAN_SHADER) == 0))
    checks.append(("nul_wrapped_requires_trailing_nul",
                   count_nul_wrapped(b"\x00/app0/assets/shadersx\x00",
                                     CLEAN_SHADER) == 0))
    doubled = b"\x00/app0/assets/shaders\x00xx\x00/app0/assets/shaders\x00"
    checks.append(("nul_wrapped_double_counts_2",
                   count_nul_wrapped(doubled, CLEAN_SHADER) == 2))

    mangled = b"xxC:/Program Files/Git/app0/assets/shadersyy"
    checks.append(("host_token_detect_git_msys",
                   mangled.count(b"C:/Program Files/Git") == 1
                   and mangled.count(b"Program Files") == 1))
    checks.append(("host_token_detect_clean_none",
                   clean.count(b"C:/") == 0 and clean.count(b"Program Files") == 0))

    checks.append(("bool_return_true_mov_al1",
                   classify_bool_return(bytes.fromhex("554889e5b0015dc3")) is True))
    checks.append(("bool_return_true_mov_eax1",
                   classify_bool_return(bytes.fromhex("b801000000c3")) is True))
    checks.append(("bool_return_false_xor_eax",
                   classify_bool_return(bytes.fromhex("31c0c3")) is False))
    checks.append(("bool_return_false_mov_al0",
                   classify_bool_return(bytes.fromhex("b000c3")) is False))
    checks.append(("bool_return_unknown_none",
                   classify_bool_return(bytes.fromhex("90909090")) is None))

    # Minimal synthetic ELF64 with one PT_LOAD and .text/.shstrtab.
    # Exercises parse_elf64 header/segment/section parsing fail-closed.
    text = b"\x90" * 16
    shstr = b"\x00.text\x00.shstrtab\x00"
    # Layout: ehdr(64) | phdr(56) | text(16) | shstr | shdr(.text) | shdr(.shstrtab) | null shdr
    phoff = 64
    text_off = phoff + 56
    shstr_off = text_off + len(text)
    shoff = shstr_off + len(shstr)
    shoff = (shoff + 7) & ~7
    ehdr = bytearray(64)
    ehdr[0:4] = b"\x7fELF"
    ehdr[4] = 2
    ehdr[5] = 1
    ehdr[6] = 1
    struct.pack_into("<HHIQQQIHHHHHH", ehdr, 16,
                     2, 62, 1, 0x1000, phoff, shoff, 0, 64, 56, 1, 64, 3, 2)
    phdr = struct.pack("<IIQQQQQQ", 1, 5, text_off, 0x1000, 0x1000,
                       len(text), len(text), 0x1000)
    sh0 = struct.pack("<IIQQQQIIQQ", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    sh_text = struct.pack("<IIQQQQIIQQ", 1, 1, 6, 0x1000, text_off, len(text), 0, 0, 0, 0)
    sh_shstr = struct.pack("<IIQQQQIIQQ", 7, 3, 0, 0, shstr_off, len(shstr), 0, 0, 1, 0)
    blob = bytes(ehdr) + phdr + text + shstr
    blob += b"\x00" * (shoff - len(blob))
    blob += sh0 + sh_text + sh_shstr
    parsed = parse_elf64(blob)
    checks.append(("synthetic_elf_machine_x86_64", parsed["header"]["e_machine"] == 62))
    checks.append(("synthetic_elf_needed_empty", parsed["needed"] == []))
    checks.append(("synthetic_elf_text_section_size",
                   parsed["sections"][".text"]["sh_size"] == 16))
    checks.append(("synthetic_elf_vaddr_maps_to_text",
                   vaddr_to_offset(parsed, 0x1000) == text_off))
    try:
        parse_elf64(b"not an elf" * 16)
        checks.append(("elf_rejects_non_elf", False))
    except ValueError:
        checks.append(("elf_rejects_non_elf", True))

    failed = [name for name, ok in checks if not ok]
    return {
        "self_test": "PASS" if not failed else "FAIL",
        "total": len(checks),
        "passed": len(checks) - len(failed),
        "failed": failed,
        "checks": [{"name": n, "ok": ok} for n, ok in checks],
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--self-test", action="store_true",
                    help="run scanner unit tests")
    ap.add_argument("--mode", choices=("elf", "elf-diff", "source", "original",
                                       "suite"))
    ap.add_argument("--elf")
    ap.add_argument("--base")
    ap.add_argument("--other")
    ap.add_argument("--repo")
    ap.add_argument("--pak")
    ap.add_argument("--exe")
    ap.add_argument("--inventory")
    ap.add_argument("--manifest")
    ap.add_argument("--boot-config")
    ap.add_argument("--analysis-repo")
    ap.add_argument("--elf-canonical")
    ap.add_argument("--elf-openh264")
    ap.add_argument("--elf-p16")
    ap.add_argument("--elf-p16-openh264")
    ap.add_argument("--out-dir")
    ap.add_argument("--json-out")
    ap.add_argument("--compact", action="store_true",
                    help="print only summary verdict lines")
    args = ap.parse_args(argv)

    def emit(obj: Any) -> None:
        if args.json_out:
            os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
            with open(args.json_out, "w", encoding="utf-8") as f:
                json.dump(obj, f, indent=2, sort_keys=True)
                f.write("\n")
        if args.compact:
            summary = {k: obj[k] for k in obj if k in (
                "verdict", "self_test", "checks_total", "checks_passed",
                "failed_checks", "total", "passed")}
            if "sha256" in obj:
                summary["sha256"] = obj["sha256"]
                summary["bytes"] = obj["bytes"]
            if "base" in obj:
                summary["base_sha256"] = obj["base"]["sha256"]
                summary["other_sha256"] = obj["other"]["sha256"]
            print(json.dumps(summary, indent=2, sort_keys=True))
        else:
            print(json.dumps(obj, indent=2, sort_keys=True))

    if args.self_test:
        res = run_self_test()
        emit(res)
        return 0 if res["self_test"] == "PASS" else 1

    if args.mode == "elf":
        if not args.elf:
            ap.error("--mode elf requires --elf PATH")
        res = scan_elf(args.elf)
        emit(res)
        return 0
    if args.mode == "elf-diff":
        if not (args.base and args.other):
            ap.error("--mode elf-diff requires --base and --other")
        b = scan_elf(args.base)
        o = scan_elf(args.other)
        b["_defined_symbol_names"] = sorted({
            s["name"] for s in parse_elf64(open(args.base, "rb").read())["syms"]
            if s["defined"]})
        o["_defined_symbol_names"] = sorted({
            s["name"] for s in parse_elf64(open(args.other, "rb").read())["syms"]
            if s["defined"]})
        res = diff_elf_scans(b, o)
        emit(res)
        return 0
    if args.mode == "source":
        if not args.repo:
            ap.error("--mode source requires --repo PATH")
        res = audit_source(args.repo)
        emit(res)
        return 0
    if args.mode == "original":
        for need in ("pak", "exe", "inventory", "manifest", "boot_config"):
            if not getattr(args, need):
                ap.error(f"--mode original requires --{need.replace('_', '-')}")
        res = audit_original(args.pak, args.exe, args.inventory, args.manifest,
                             args.boot_config, args.analysis_repo or args.repo)
        emit(res)
        return 0 if res["verdict"]["all_checks_pass"] else 1
    if args.mode == "suite":
        need = ("elf_canonical", "elf_openh264", "elf_p16",
                "elf_p16_openh264", "repo", "pak", "exe", "inventory",
                "manifest", "boot_config", "out_dir")
        missing = [n for n in need if not getattr(args, n)]
        if missing:
            ap.error("--mode suite missing: " + ", ".join(
                "--" + m.replace("_", "-") for m in missing))
        res = run_suite(args)
        emit(res)
        return 0 if res["verdict"] == "VIDEO_READINESS_AUDIT_PASS" else 1
    ap.error("choose --self-test or --mode ...")
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
