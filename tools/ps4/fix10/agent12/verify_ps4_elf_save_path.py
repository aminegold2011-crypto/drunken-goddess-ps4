#!/usr/bin/env python3
"""agent-12 fix10 helper: independent PS4 ELF save-path verifier.

Reads a PS4 (Orbis) ELF64 produced by cmake/toolchains/ps4.cmake and checks
whether the *linked binary* really carries the recovered BCS persistence path
(GVAS SystemData.sav / GameData.sav / ChallengeData.sav + GameUserSettings.ini)
or only the legacy r28 DGRS PersistenceService path.

Pure stdlib ELF64 parser (no external tools): section headers, .symtab/.strtab,
and printable string extraction from allocated sections.

Usage:
  python verify_ps4_elf_save_path.py --elf <drunken_goddess> [--baseline <elf>]
         [--json out.json] [--expect bcs|legacy]

Exit code 0 iff the ELF is a valid ELF64 x86-64 PIE and the requested
expectation holds (default: bcs = fixed tree).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

SHT_SYMTAB = 2
SHT_STRTAB = 3
SHF_ALLOC = 0x2
SHT_NOBITS = 8

# Symbol regex groups (mangled Itanium names are matched by substring).
SYM_GROUPS = {
    "bcs_gvas_codec": [
        r"bcs_save", r"bcs_settings_ini", r"bcs_paths", r"gvas",
        r"BcsSaveGame", r"BcsSystemSave", r"BcsGameUserSettings",
        r"load_bcs_", r"save_bcs_", r"parse_gvas", r"serialize_gvas",
        r"BcsPaths",
    ],
    "bcs_runtime": [
        r"bcs_runtime", r"bcs_persistence", r"BcsBootSaveStore",
        r"BcsPersistence", r"BcsProfileLoadResult", r"BcsChallengeLoadResult",
        r"BcsSettingsLoadResult", r"load_bcs_settings", r"save_bcs_settings",
        r"bcs_runtime_paths",
    ],
    "legacy_dgrs_persistence": [
        r"dg11persistence", r"dg::persistence", r"PersistenceService",
        r"PersistencePaths", r"resolve_persistence_paths",
        r"DgrsCodec", r"dgrs",
    ],
    "runtime_engine": [r"16RuntimeEngine", r"RuntimeEngine"],
    "ps4_entry": [r"ps4_entry", r"ps4_main", r"dg_ps4_main"],
}

# Literal strings that must be embedded in a fixed PS4 ELF (.rodata/.data).
# File names are built at runtime from the recovered slot names
# ("GameData"/"SystemData" + ".sav", see src/save/src/bcs_paths.cpp), so the
# ELF carries the slot tokens and error/log strings ("GameData.sav encode: ")
# rather than a standalone "GameData.sav" literal.  Checks therefore match
# substrings across all printable allocated strings.
STR_REQUIRED_BCS = [
    "GVAS",
    "GameData",
    "SystemData",
    "GameUserSettings.ini",
    "[/Script/Bacchus.BCS_GameUserSettings]",
    "SaveDataVersion",
    "/Script/Bacchus.BCS_SaveGame",
    "/Script/Bacchus.BCS_SystemSaveGame",
]
STR_LEGACY = [
    "DGRS",
    "profile.sav",
    "challenge.sav",
    "system.sav",
    "slots",
]
STR_PS4_ROOT = ["/data/DrunkenGoddessReflux", "DrunkenGoddessReflux"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_elf(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise SystemExit(f"not an ELF: {path}")
    ei_class, ei_data = data[4], data[5]
    if ei_class != 2 or ei_data != 1:
        raise SystemExit("expected ELF64 little-endian")
    (e_type, e_machine, _ver, e_entry, e_phoff, e_shoff, _flags, _ehsize,
     _phentsize, _phnum, e_shentsize, e_shnum, e_shstrndx) = struct.unpack_from(
        "<HHIQQQIHHHHHH", data, 16)
    sections = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        (sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size,
         sh_link, sh_info, sh_addralign, sh_entsize) = struct.unpack_from(
            "<IIQQQQIIQQ", data, off)
        sections.append({
            "index": i, "name_off": sh_name, "type": sh_type, "flags": sh_flags,
            "addr": sh_addr, "offset": sh_offset, "size": sh_size,
            "link": sh_link, "info": sh_info, "entsize": sh_entsize,
        })
    shstr = sections[e_shstrndx]
    shstr_bytes = data[shstr["offset"]: shstr["offset"] + shstr["size"]]

    def cstr(buf: bytes, off: int) -> str:
        end = buf.find(b"\x00", off)
        if end < 0:
            end = len(buf)
        return buf[off:end].decode("utf-8", "replace")

    for sec in sections:
        sec["name"] = cstr(shstr_bytes, sec["name_off"])

    by_name = {s["name"]: s for s in sections}
    symbols = []
    symtab = by_name.get(".symtab")
    if symtab:
        strtab = sections[symtab["link"]]
        str_bytes = data[strtab["offset"]: strtab["offset"] + strtab["size"]]
        entsize = symtab["entsize"] or 24
        n = symtab["size"] // entsize
        for i in range(n):
            off = symtab["offset"] + i * entsize
            st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from(
                "<IBBHQQ", data, off)
            name = cstr(str_bytes, st_name)
            if not name:
                continue
            symbols.append({
                "name": name,
                "bind": st_info >> 4,
                "type": st_info & 0xF,
                "shndx": st_shndx,
                "value": st_value,
                "size": st_size,
            })

    strings = set()
    for sec in sections:
        if not (sec["flags"] & SHF_ALLOC) or sec["type"] == SHT_NOBITS:
            continue
        blob = data[sec["offset"]: sec["offset"] + sec["size"]]
        for m in re.finditer(rb"[\x20-\x7e]{4,}", blob):
            strings.add(m.group(0).decode("ascii"))

    sec_sizes = {s["name"]: s["size"] for s in sections
                 if s["name"] in (".text", ".rodata", ".data", ".bss",
                                  ".data.rel.ro", ".eh_frame", ".symtab",
                                  ".strtab")}
    return {
        "path": str(path),
        "size": len(data),
        "sha256": sha256_file(path),
        "e_type": e_type,
        "e_machine": e_machine,
        "e_entry": e_entry,
        "section_count": len(sections),
        "sections": sec_sizes,
        "symbol_count": len(symbols),
        "defined_symbol_count": sum(1 for s in symbols if s["shndx"] != 0),
        "symbols": symbols,
        "strings": strings,
    }


def classify(info: dict) -> dict:
    names = [s["name"] for s in info["symbols"]]
    groups = {}
    for g, pats in SYM_GROUPS.items():
        rx = re.compile("|".join(pats))
        hit = sorted({n for n in names if rx.search(n)})
        groups[g] = {"count": len(hit), "sample": hit[:12]}
    blob = "\n".join(info["strings"])
    present = {}
    for st in STR_REQUIRED_BCS + STR_LEGACY + STR_PS4_ROOT:
        present[st] = st in info["strings"]
    substr = {st: (st in blob) for st in STR_REQUIRED_BCS}
    legacy_sav = sorted(s for s in info["strings"]
                        if re.search(r"\.sav$", s) and len(s) < 64 and "/" not in s)
    return {
        "groups": groups,
        "strings": present,
        "required_substrings": substr,
        "sav_strings": legacy_sav,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", required=True, type=Path)
    ap.add_argument("--baseline", type=Path)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--expect", choices=["bcs", "legacy"], default="bcs")
    args = ap.parse_args()

    cand = parse_elf(args.elf)
    cand_cls = classify(cand)
    checks = []

    def chk(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    chk("elf64-x86_64-pie", cand["e_machine"] == 62 and cand["e_type"] == 3,
        f"machine={cand['e_machine']} type={cand['e_type']}")
    chk("has_symtab", cand["symbol_count"] > 1000,
        f"symbols={cand['symbol_count']} defined={cand['defined_symbol_count']}")
    g = cand_cls["groups"]
    st = cand_cls["strings"]
    if args.expect == "bcs":
        chk("bcs_gvas_codec_linked", g["bcs_gvas_codec"]["count"] > 0,
            f"count={g['bcs_gvas_codec']['count']}")
        chk("bcs_runtime_linked", g["bcs_runtime"]["count"] > 0,
            f"count={g['bcs_runtime']['count']}")
        for s in STR_REQUIRED_BCS:
            chk(f"string[{s}]", cand_cls["required_substrings"][s])
        chk("bcs_persistence_wired", any(
            "BcsPersistence" in sym["name"] for sym in cand["symbols"]),
            f"bcs_runtime_symbols={g['bcs_runtime']['count']}")
        chk("runtime_engine_linked", g["runtime_engine"]["count"] > 0,
            f"count={g['runtime_engine']['count']}")
        legacy = g["legacy_dgrs_persistence"]["count"]
        chk("legacy_dgrs_symbols", True,
            f"count={legacy} (informational: bootslice/device_markers still link dg_persistence)")
    else:
        chk("legacy_persistence_linked", g["legacy_dgrs_persistence"]["count"] > 0,
            f"count={g['legacy_dgrs_persistence']['count']}")
        chk("legacy_dgrs_string", st["DGRS"])
        chk("no_bcs_runtime_in_legacy", g["bcs_runtime"]["count"] == 0,
            f"count={g['bcs_runtime']['count']}")

    out = {
        "tool": "verify_ps4_elf_save_path.py",
        "expect": args.expect,
        "elf": {k: cand[k] for k in ("path", "size", "sha256", "e_type",
                                     "e_machine", "e_entry", "section_count",
                                     "sections", "symbol_count",
                                     "defined_symbol_count")},
        "classification": cand_cls,
        "checks": checks,
        "passed": sum(1 for c in checks if c["ok"]),
        "failed": sum(1 for c in checks if not c["ok"]),
    }

    if args.baseline:
        base = parse_elf(args.baseline)
        base_cls = classify(base)
        cn = {s["name"] for s in cand["symbols"]}
        bn = {s["name"] for s in base["symbols"]}
        added = sorted(cn - bn)
        removed = sorted(bn - cn)

        def in_group(name: str) -> str | None:
            for gname, pats in SYM_GROUPS.items():
                if re.search("|".join(pats), name):
                    return gname
            return None

        added_by_group = {}
        for n in added:
            gname = in_group(n) or "other"
            added_by_group.setdefault(gname, []).append(n)
        removed_by_group = {}
        for n in removed:
            gname = in_group(n) or "other"
            removed_by_group.setdefault(gname, []).append(n)
        out["baseline"] = {
            "path": str(args.baseline),
            "size": base["size"],
            "sha256": base["sha256"],
            "symbol_count": base["symbol_count"],
            "classification": base_cls,
        }
        out["delta"] = {
            "symbols_added": len(added),
            "symbols_removed": len(removed),
            "strings_added": len(cand["strings"] - base["strings"]),
            "strings_removed": len(base["strings"] - cand["strings"]),
            "added_by_group": {k: {"count": len(v), "sample": v[:20]}
                               for k, v in sorted(added_by_group.items())},
            "removed_by_group": {k: {"count": len(v), "sample": v[:20]}
                                 for k, v in sorted(removed_by_group.items())},
            "bcs_related_strings_added": sorted(
                s for s in (cand["strings"] - base["strings"])
                if re.search(r"GVAS|\.sav|GameUserSettings\.ini|BCS_|SaveDataVersion",
                             s) and len(s) < 80),
            "bcs_related_strings_removed": sorted(
                s for s in (base["strings"] - cand["strings"])
                if re.search(r"GVAS|\.sav|GameUserSettings\.ini|BCS_|SaveDataVersion",
                             s) and len(s) < 80),
        }
        out["verdict"] = ("FIXED_TREE_BCS_LINKED"
                          if args.expect == "bcs" and out["failed"] == 0
                          else "LEGACY_ONLY" if args.expect == "legacy"
                          else "NOT_YET_BCS")
    else:
        out["verdict"] = "PASS" if out["failed"] == 0 else "FAIL"

    text = json.dumps(out, indent=2, sort_keys=True)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("verdict", "elf", "checks",
                                          "passed", "failed")}, indent=2))
    if "delta" in out:
        print("DELTA:", json.dumps({
            "symbols_added": out["delta"]["symbols_added"],
            "symbols_removed": out["delta"]["symbols_removed"],
            "added_by_group": {k: v["count"] for k, v in out["delta"]["added_by_group"].items()},
            "removed_by_group": {k: v["count"] for k, v in out["delta"]["removed_by_group"].items()},
            "bcs_strings_added": out["delta"]["bcs_related_strings_added"][:40],
        }, indent=2))
    return 0 if out["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
