#!/usr/bin/env python3
"""Probe the original Windows shipping exe for fix06 anchor/mock markers.

fix06 removes the clean-room memory/mock gameplay path from the PS4 build so the
port stops depending on synthetic fixtures.  This probe records, with
reproducible offsets inside the pinned original exe, that:

  * the real game subsystems/flow exist in the original binary
    (BCS_MainGameSubsystem, BCS_SearchModeSubsystem, ...), and
  * all clean-room memory/synthetic/mock identifiers are absent from it (they
    are port inventions, not recovered original names).

Usage:
    python tools/ps4/fix06/probe_fix06_original_exe_markers.py \
        [--exe C:/dgps4-cache/original/.../PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe] \
        [--json-out reports/evidence/fix06/agent59/original_exe_markers.json]

Exit 0 when every expected anchor is present at its pinned RVA, every blocked
clean-room marker is absent, and the exe sha256 matches the pin.  Exit 1 on any
mismatch.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

TOOL_VERSION = "fix06-agent59-original-probe-v1"

PINNED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
PINNED_SIZE = 151393064

DEFAULT_EXE = (
    "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

# Real original game anchors, with the RVA confirmed in the pinned exe
# (VA 0x1478eae42 = image base 0x140000000 + RVA 0x78eae42).
EXPECTED_PRESENT: list[dict] = [
    {"marker": "BCS_MainGameSubsystem", "rva": 0x78EAE42, "section": ".rdata"},
    {"marker": "BCS_MainGameStateAbility", "rva": 0x78D41DA, "section": ".rdata"},
    {"marker": "BCS_PlayerProgressSubsystem", "rva": 0x78FBED2, "section": ".rdata"},
    {"marker": "BCS_SearchModeSubsystem", "rva": 0x78FC8FA, "section": ".rdata"},
    {"marker": "BCS_GlassPlacementHandler", "rva": 0x78E3B72, "section": ".rdata"},
    {"marker": "OpenLevelBySoftObjectPtr", "rva": 0x6F05D80, "section": ".rdata"},
    {"marker": "SearchMode", "rva": 0x7869220, "section": ".rdata"},
    {"marker": "MainGameRule", "rva": 0x78E9A4A, "section": ".rdata"},
    {"marker": "GameOver", "rva": 0x693A578, "section": ".rdata"},
]

# Clean-room / synthetic identifiers that must NOT exist in the original game.
BLOCKED_ABSENT: list[str] = [
    "MemoryScriptRunner",
    "MemoryProgressService",
    "MemoryPresentationService",
    "MemorySearchModeService",
    "MemoryMapNavigationService",
    "MemoryGameMenuService",
    "MemoryBootAssetSource",
    "MemoryBootSaveStore",
    "SyntheticBootMediaPlayer",
    "SyntheticBuilder",
    "MockConditionProvider",
    "run_full_round_scenario",
    "build_synthetic_screen",
]


def parse_pe_sections(data: bytes) -> list[dict]:
    """Parse PE32/PE32+ section headers into file-offset/RVA mappings."""
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise ValueError("not a PE file (missing MZ)")
    (e_lfanew,) = struct.unpack_from("<I", data, 0x3C)
    if e_lfanew + 24 > len(data) or data[e_lfanew:e_lfanew + 4] != b"PE\x00\x00":
        raise ValueError("not a PE file (missing PE signature)")
    coff = e_lfanew + 4
    machine, num_sections, _, _, _, opt_size, _ = struct.unpack_from(
        "<HHIIIHH", data, coff
    )
    opt_off = coff + 20
    if opt_size < 2:
        raise ValueError("PE optional header missing")
    magic = struct.unpack_from("<H", data, opt_off)[0]
    if magic == 0x20B:  # PE32+
        (image_base,) = struct.unpack_from("<Q", data, opt_off + 24)
    elif magic == 0x10B:  # PE32
        (image_base,) = struct.unpack_from("<I", data, opt_off + 28)
    else:
        raise ValueError("unknown PE optional header magic 0x%x" % magic)
    sec_off = opt_off + opt_size
    sections: list[dict] = []
    for i in range(num_sections):
        base = sec_off + i * 40
        if base + 40 > len(data):
            raise ValueError("section table truncated at index %d" % i)
        raw_name = data[base:base + 8]
        name = raw_name.split(b"\x00", 1)[0].decode("ascii", errors="replace")
        vsize, vaddr, raw_size, raw_ptr, _, _, _, _, _ = struct.unpack_from(
            "<IIIIIIHHI", data, base + 8
        )
        sections.append(
            {
                "name": name,
                "virtual_size": vsize,
                "virtual_address": vaddr,
                "raw_size": raw_size,
                "raw_ptr": raw_ptr,
            }
        )
    return sections


def bounds_summary(sections: list[dict]) -> dict:
    return {
        "section_count": len(sections),
        "sections": [
            {
                "name": s["name"],
                "virtual_address": "0x%x" % s["virtual_address"],
                "virtual_size": s["virtual_size"],
                "raw_ptr": "0x%x" % s["raw_ptr"],
                "raw_size": s["raw_size"],
            }
            for s in sections
        ],
    }


def file_offset_to_info(offset: int, sections: list[dict]) -> dict:
    for s in sections:
        start = s["raw_ptr"]
        end = start + s["raw_size"]
        if start <= offset < end:
            rva = s["virtual_address"] + (offset - start)
            return {"section": s["name"], "rva": rva, "rva_hex": "0x%x" % rva}
    return {"section": None, "rva": None, "rva_hex": None}


def find_occurrences(
    data: bytes,
    needle: str,
    sections: list[dict],
    limit: int = 5,
    encodings: tuple[str, ...] = ("ascii", "utf-16le"),
) -> list[dict]:
    """Find needle in the given encodings and map each hit to section/RVA.

    UE5 FName/class strings in the shipping exe are a mix of ANSI (.rdata
    FName entries, e.g. OpenLevelBySoftObjectPtr) and UTF-16LE (reflected
    FString class names, e.g. BCS_* / GameOver).  Both are original evidence.
    """
    out: list[dict] = []
    for enc in encodings:
        try:
            p = needle.encode(enc)
        except UnicodeEncodeError:
            continue
        start = 0
        found = 0
        step = 1 if enc == "ascii" else len(p)
        while found < limit:
            off = data.find(p, start)
            if off < 0:
                break
            info = file_offset_to_info(off, sections)
            out.append(
                {
                    "encoding": enc,
                    "file_offset": off,
                    "file_offset_hex": "0x%x" % off,
                    "section": info["section"],
                    "rva": info["rva"],
                    "rva_hex": info["rva_hex"],
                    "va_hex": ("0x%x" % (0x140000000 + info["rva"]))
                    if info["rva"] is not None
                    else None,
                }
            )
            found += 1
            start = off + step
    out.sort(key=lambda o: o["file_offset"])
    return out


def probe(exe: Path) -> dict:
    exe = Path(exe)
    if not exe.exists():
        raise FileNotFoundError("original exe not found: %s" % exe)
    data = exe.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    sections = parse_pe_sections(data)
    pin_ok = (sha == PINNED_SHA256) and (len(data) == PINNED_SIZE)

    violations: list[str] = []
    if not pin_ok:
        violations.append(
            "exe pin mismatch: sha256=%s size=%d (expected sha256=%s size=%d)"
            % (sha, len(data), PINNED_SHA256, PINNED_SIZE)
        )

    present_rows: list[dict] = []
    for exp in EXPECTED_PRESENT:
        marker = exp["marker"]
        occ = find_occurrences(data, marker, sections)
        row = {
            "marker": marker,
            "expected_rva": "0x%x" % exp["rva"],
            "expected_va": "0x%x" % (0x140000000 + exp["rva"]),
            "expected_section": exp["section"],
            "found": bool(occ),
            "matched_encodings": sorted({o["encoding"] for o in occ}),
            "match_at_expected_rva_encoding": next(
                (o["encoding"] for o in occ if o["rva"] == exp["rva"]), None
            ),
            "occurrences": occ,
            "present_at_expected_rva": any(o["rva"] == exp["rva"] for o in occ),
        }
        if not occ:
            violations.append("expected original marker %r absent from exe" % marker)
        elif not row["present_at_expected_rva"]:
            violations.append(
                "original marker %r present but not at expected RVA 0x%x (found %s)"
                % (marker, exp["rva"], [o["rva_hex"] for o in occ])
            )
        present_rows.append(row)

    absent_rows: list[dict] = []
    for marker in BLOCKED_ABSENT:
        occ = find_occurrences(data, marker, sections, limit=3)
        row = {
            "marker": marker,
            "found": bool(occ),
            "occurrences": occ,
        }
        if occ:
            violations.append(
                "clean-room marker %r unexpectedly present in original exe at %s"
                % (marker, occ[0]["file_offset_hex"])
            )
        absent_rows.append(row)

    return {
        "tool": TOOL_VERSION,
        "exe": str(exe.resolve()).replace("\\", "/"),
        "size": len(data),
        "sha256": sha,
        "pin": {
            "expected_sha256": PINNED_SHA256,
            "expected_size": PINNED_SIZE,
            "ok": pin_ok,
        },
        "pe": bounds_summary(sections),
        "expected_present": present_rows,
        "blocked_absent": absent_rows,
        "summary": {
            "expected_present_count": len(present_rows),
            "expected_present_found": sum(1 for r in present_rows if r["found"]),
            "expected_present_at_pinned_rva": sum(
                1 for r in present_rows if r["present_at_expected_rva"]
            ),
            "blocked_absent_count": len(absent_rows),
            "blocked_absent_clean": sum(1 for r in absent_rows if not r["found"]),
        },
        "verdict": "PASS" if not violations else "FAIL",
        "violations": violations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exe", default=DEFAULT_EXE, help="original Windows shipping exe")
    parser.add_argument("--json-out", help="write JSON probe result here")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    try:
        result = probe(Path(args.exe))
    except Exception as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if not args.quiet:
        print("fix06 original-exe marker probe: %s" % result["verdict"])
        print("  exe: %s (%d bytes)" % (result["exe"], result["size"]))
        print("  sha256: %s (pin ok: %s)" % (result["sha256"], result["pin"]["ok"]))
        s = result["summary"]
        print(
            "  original anchors present: %d/%d (at pinned RVA: %d)"
            % (s["expected_present_found"], s["expected_present_count"], s["expected_present_at_pinned_rva"])
        )
        print(
            "  clean-room markers absent: %d/%d"
            % (s["blocked_absent_clean"], s["blocked_absent_count"])
        )
        for v in result["violations"]:
            print("  VIOLATION: %s" % v)
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
