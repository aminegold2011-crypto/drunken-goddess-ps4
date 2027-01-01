#!/usr/bin/env python3
"""fix12a helper agent-56: restart-round semantics audit (original exe + port).

Original evidence (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256
9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082,
image base 0x140000000, .text):

  * RestartMainGame 0x144df5ed0 sets the subsystem restart byte +0x459=1 at
    0x144df5ef8 (c6 81 59 04 00 00 01) immediately before calling
    [rax+0x2f8] (EndGamePhase), resets the {+0xb0,+0xb8} slots, clears
    [0x458]=0 at 0x144df5f7b, calls [rax+0x2f0] (StartGamePhase override
    0x144df8240) at 0x144df5f82 and clears [0x459]=0 at 0x144df5f88.
  * StartGamePhase override 0x144df8240 tests [rdi+0x459] at 0x144df831b
    (cmp byte ptr [rdi+0x459], r13b) and jumps at 0x144df8322
    (jne 0x144df8600), skipping 0x144df8328..0x144df85dc. That skipped block
    is the round/level parameter compute: it reads progress+0x274 at
    0x144df836c and increments it (`ff c6` inc esi at 0x144df8372), then
    calls TryAdvanceGameLevelOnRoundStart 0x144e35b20 at 0x144df8428.
  * Further [0x459] gates skip 0x144e06a30/[0x644] reset at 0x144df8608
    (jne 0x144df8658), skip the 0x144e0bd50 path at 0x144df8a6f
    (je 0x144df8ab1 -> call 0x144debb90) and skip the post-base extra path
    at 0x144df8b18 (jne 0x144df8bb0). Base StartGamePhase 0x144dd6b90 is
    still called at 0x144df8b07 in both cases.
  * Progress+0x274 (CurrentLevelWinCount) is advanced by the search-round
    clear path 0x144e05c10, not by RestartMainGame, so a BustBoth draw
    through T27 restarts the SAME round.

Port expectation (src/gameplay/main_game_session.{h,cpp}):
  * SessionContext::start_game_phase_restart mirrors native [0x459].
  * BustBothState completion sets it before replace_with(... Start, "T27").
  * StartState::on_enter consumes it and skips `round_index += 1` /
    refresh_recovered_level_state, recording a `start_game_phase_restart`
    witness row; normal Start entry still advances round_index 0 -> 1.
  * tests/gameplay/test_main_game_session_results.cpp carries
    `fix12a_bust_both_restart_keeps_round_and_level_runtime`.

Stdlib only. Usage (from any cwd):
  python tools/gameplay/fix12a_agent56_restart_audit.py
  python tools/gameplay/fix12a_agent56_restart_audit.py --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"

# (name, va, expected bytes) checked against the original executable.
RAW_BYTES = [
    ("RestartMainGame prologue (guard [rcx+0x58], mov rdi,rcx)", 0x144DF5ED0,
     "40 57 48 83 ec 30 80 79 58 00 48 8b f9"),
    ("RestartMainGame [rcx+0x458] guard", 0x144DF5EE3,
     "80 b9 58 04 00 00 00"),
    ("RestartMainGame sets [rcx+0x459]=1 before vtable+0x2f8", 0x144DF5EF8,
     "c6 81 59 04 00 00 01 ff 90 f8 02 00 00"),
    ("RestartMainGame clears [rdi+0x458]=0, calls vtable+0x2f0, clears [rdi+0x459]=0",
     0x144DF5F75,
     "48 8b 07 48 8b cf c6 87 58 04 00 00 00 ff 90 f0 02 00 00 "
     "c6 87 59 04 00 00 00"),
    ("StartGamePhase [rdi+0x459] check (cmp byte [rdi+0x459], r13b)", 0x144DF831B,
     "44 38 af 59 04 00 00"),
    ("StartGamePhase skipped block: mov esi,[rax+0x274]; inc esi", 0x144DF836C,
     "8b b0 74 02 00 00 ff c6"),
    ("StartGamePhase call TryAdvanceGameLevelOnRoundStart 0x144e35b20", 0x144DF8428,
     "e8 f3 d6 03 00"),
    ("StartGamePhase second [rdi+0x459] check before 0x144e06a30 reset", 0x144DF8608,
     "44 38 af 59 04 00 00"),
    ("StartGamePhase third [rdi+0x459] check before 0x144e0bd50 path", 0x144DF8A6F,
     "44 38 af 59 04 00 00"),
    ("StartGamePhase alternate call 0x144debb90", 0x144DF8AB1,
     "e8 da 30 ff ff"),
    ("StartGamePhase common base call 0x144dd6b90", 0x144DF8B07,
     "e8 84 e0 fd ff"),
    ("StartGamePhase fourth [rdi+0x459] check before post-base path", 0x144DF8B18,
     "44 38 af 59 04 00 00"),
]

# (name, branch_va, expected branch bytes, expected target va)
BRANCHES = [
    ("0x144df8322 jne 0x144df8600 skips 0x144df8328..0x144df85dc",
     0x144DF8322, "0f 85 d8 02 00 00", 0x144DF8600),
    ("0x144df860f jne 0x144df8658 skips 0x144e06a30/[0x644] reset",
     0x144DF860F, "75 47", 0x144DF8658),
    ("0x144df8a76 je 0x144df8ab1 skips 0x144e0bd50, calls 0x144debb90",
     0x144DF8A76, "74 39", 0x144DF8AB1),
    ("0x144df8b1f jne 0x144df8bb0 skips post-base extra path",
     0x144DF8B1F, "0f 85 8b 00 00 00", 0x144DF8BB0),
    ("0x144df8428 call 0x144e35b20 TryAdvanceGameLevelOnRoundStart",
     0x144DF8428, "e8 f3 d6 03 00", 0x144E35B20),
    ("0x144df8ab1 call 0x144debb90",
     0x144DF8AB1, "e8 da 30 ff ff", 0x144DEBB90),
    ("0x144df8b07 call 0x144dd6b90 base StartGamePhase",
     0x144DF8B07, "e8 84 e0 fd ff", 0x144DD6B90),
]


def load_pe(path: Path):
    data = path.read_bytes()
    if data[:2] != b"MZ":
        raise SystemExit("not a PE file: missing MZ")
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        raise SystemExit("not a PE file: missing PE signature")
    coff = pe_off + 4
    number_of_sections = struct.unpack_from("<H", data, coff + 2)[0]
    size_of_optional = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    if magic != 0x20B:
        raise SystemExit(f"expected PE32+ optional header, got {magic:#x}")
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    sections = []
    sec = opt + size_of_optional
    for _ in range(number_of_sections):
        raw_name = data[sec:sec + 8].rstrip(b"\0")
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, sec + 8)
        sections.append((raw_name.decode("ascii", "replace"), image_base + vaddr,
                         vsize, raw_ptr, raw_size))
        sec += 40
    return data, image_base, sections


def read_va(data, sections, va, size):
    for _name, start, vsize, raw_ptr, raw_size in sections:
        if start <= va < start + max(vsize, raw_size):
            delta = va - start
            if delta + size > raw_size:
                return None
            return data[raw_ptr + delta:raw_ptr + delta + size]
    return None


def check_branch(data, sections, branch_va, expected_hex, target_va):
    expected = bytes.fromhex(expected_hex)
    got = read_va(data, sections, branch_va, len(expected))
    if got != expected:
        return False, f"bytes {got.hex(' ') if got else 'unmapped'} != {expected_hex}"
    if got[0] == 0xE8:
        rel = struct.unpack_from("<i", got, 1)[0]
        size = 5
    elif got[0] == 0x0F and 0x80 <= got[1] <= 0x8F:
        rel = struct.unpack_from("<i", got, 2)[0]
        size = 6
    else:
        rel = struct.unpack_from("<b", got, 1)[0]
        size = 2
    actual_target = branch_va + size + rel
    if actual_target != target_va:
        return False, f"target {actual_target:#x} != {target_va:#x}"
    return True, f"{got.hex(' ')} -> target {actual_target:#x}"


def check_sources(repo: Path):
    checks = []
    header = repo / "src/gameplay/main_game_session.h"
    cpp = repo / "src/gameplay/main_game_session.cpp"
    tests = repo / "tests/gameplay/test_main_game_session_results.cpp"

    def expect_text(path: Path, needle: str, label: str):
        if not path.exists():
            checks.append((False, f"{label}: missing {path}"))
            return
        text = path.read_text(encoding="utf-8", errors="replace")
        if needle in text:
            checks.append((True, f"{label}: found {needle!r} in {path.name}"))
        else:
            checks.append((False, f"{label}: {needle!r} not found in {path.name}"))

    expect_text(header, "bool start_game_phase_restart = false;",
                "SessionContext restart flag mirrors native [0x459]")
    expect_text(cpp, "const bool restart_main_game = ctx.start_game_phase_restart;",
                "StartState consumes restart flag")
    expect_text(cpp, "c.start_game_phase_restart = true;",
                "BustBoth T27 sets restart flag")
    expect_text(cpp, "start_game_phase_restart", "restart trace witness action")
    expect_text(tests, "fix12a_bust_both_restart_keeps_round_and_level_runtime",
                "regression test present")
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    exe_results = []
    if not args.exe.exists():
        exe_results.append((False, f"missing original exe: {args.exe}"))
        data = None
        sections = []
    else:
        data, image_base, sections = load_pe(args.exe)
        sha = hashlib.sha256(data).hexdigest()
        exe_results.append((sha == EXE_SHA256,
                            f"exe sha256 {sha} (expected {EXE_SHA256})"))
        exe_results.append((image_base == 0x140000000,
                            f"image base {image_base:#x} (expected 0x140000000)"))
        for name, va, expected_hex in RAW_BYTES:
            expected = bytes.fromhex(expected_hex)
            got = read_va(data, sections, va, len(expected))
            ok = got == expected
            detail = "matched" if ok else (
                f"got {got.hex(' ') if got else 'unmapped'} expected {expected_hex}")
            exe_results.append((ok, f"{name} @ {va:#x}: {detail}"))
        for name, va, expected_hex, target in BRANCHES:
            ok, detail = check_branch(data, sections, va, expected_hex, target)
            exe_results.append((ok, f"{name} @ {va:#x}: {detail}"))

    source_results = check_sources(args.repo)
    all_results = exe_results + source_results
    failed = [msg for ok, msg in all_results if not ok]

    if args.json:
        print(json.dumps({
            "tool": "fix12a_agent56_restart_audit",
            "exe": str(args.exe),
            "exe_sha256_expected": EXE_SHA256,
            "checks": len(all_results),
            "passed": len(all_results) - len(failed),
            "failed": len(failed),
            "results": [{"ok": ok, "detail": msg} for ok, msg in all_results],
        }, indent=2))
    else:
        for ok, msg in all_results:
            print(("PASS " if ok else "FAIL ") + msg)
        print(f"Summary: {len(all_results) - len(failed)}/{len(all_results)} checks passed, "
              f"{len(failed)} failed")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
