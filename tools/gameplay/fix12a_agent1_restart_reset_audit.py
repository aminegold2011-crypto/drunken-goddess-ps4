#!/usr/bin/env python3
"""fix12a helper agent-1: T27 RestartMainGame actor-status reset audit.

Original evidence (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256
9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082,
image base 0x140000000):

  * RestartMainGame 0x144df5ed0:
      - 0x144df5ed6 `cmp byte [rcx+0x58], 0; je` and 0x144df5ee3
        `cmp byte [rcx+0x458], 0; jne` guards;
      - 0x144df5ef8 `mov byte [rcx+0x459], 1` then 0x144df5eff
        `call qword [rax+0x2f8]` (EndGamePhase);
      - 0x144df5f05 stores the two actor slots `[rdi+0xb0]`/`[rdi+0xb8]`
        on the stack and 0x144df5f22..0x144df5f5a loops over both:
        0x144df5f2a loads status `[actor+0x340]`, 0x144df5f36 executes
        `mov byte [rax+0x120], 0` (clears the busted flag), 0x144df5f3d
        `xor r8d, r8d`, 0x144df5f47 `xor edx, edx`, 0x144df5f49
        `call 0x144dab010`; 0x144df5f52..0x144df5f5a advances the slot
        pointer by 8 and loops while it is below the end of the two-entry
        array (`lea rax,[rsp+0x30]; cmp rbx,rax; jne 0x144df5f22`).
  * Status hydrate 0x144dab010(status, edx=0, r8b=0):
      - 0x144dab016 loads current `[rcx+0x124]`, saves it to `[rcx+0x128]`;
      - 0x144dab025..0x144dab02c `xor eax,eax; test edx,edx;
        cmovg eax,edx; mov [rcx+0x124],eax` => max(0, 0) = 0;
      - 0x144dab032 `test r8b,r8b; jne 0x144dab03d`; with r8b=0,
        0x144dab037 stores prev `[rcx+0x128] = 0` as well;
      - 0x144dab03d loads max `[rcx+0x12c]`; max<=0 jumps to 0x144dab08d
        (pct +0x130 = 0, state byte +0x1a0 = 0).
  * Drink apply 0x144daa389..0x144daa3a2 sets `byte [rsi+0x120] = 1` when
    current >= max; the safe path 0x144daa46a only clears byte `+0x121`,
    so the busted flag is sticky until an explicit reset such as
    RestartMainGame.

Port expectation (src/gameplay/main_game_session.cpp): the
`plan.runs_restart_main_game` body in BustBoth T27 CS_Battle_Draw resets
player/fam intoxication to 0 and clears last_player_busted / last_fam_busted /
overkill_excess / battle_alcohol_score before setting
start_game_phase_restart = true, so T27 Start keeps round/level runtime with
native zeroed actor statuses. Regression test:
tests/gameplay/test_main_game_session_results.cpp
fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags.

Stdlib only. Usage:
  python tools/gameplay/fix12a_agent1_restart_reset_audit.py
  python tools/gameplay/fix12a_agent1_restart_reset_audit.py --json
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

RAW_BYTES = [
    ("RestartMainGame prologue + [0x58]/[0x458] guards",
     0x144DF5ED0, 0x27,
     "40 57 48 83 ec 30 80 79 58 00 48 8b f9 0f 84 b2 00 00 00 "
     "80 b9 58 04 00 00 00 0f 85 a5 00 00 00 48 8b 01 48 89 5c 24"),
    ("RestartMainGame sets [0x459]=1 and calls vtable+0x2f8 EndGamePhase",
     0x144DF5EF8, 0x0D,
     "c6 81 59 04 00 00 01 ff 90 f8 02 00 00"),
    ("RestartMainGame loads both actor slots [rdi+0xb0]/[rdi+0xb8]",
     0x144DF5F05, 0x1D,
     "48 8b 87 b0 00 00 00 48 8d 5c 24 20 48 89 44 24 20 48 8b 87 "
     "b8 00 00 00 48 89 44 24 28"),
    ("RestartMainGame loop clears [status+0x120] and calls 0x144dab010",
     0x144DF5F22, 0x30,
     "48 8b 0b 48 85 c9 74 24 48 8b 81 40 03 00 00 48 85 c0 74 18 "
     "c6 80 20 01 00 00 00 45 33 c0 48 8b 89 40 03 00 00 33 d2 "
     "e8 c2 50 fb ff 48 83 c3 08"),
    ("RestartMainGame advances 8-byte slot pointer and loops while < end",
     0x144DF5F4E, 0x0E,
     "48 83 c3 08 48 8d 44 24 30 48 3b d8 75 c6"),
    ("0x144dab010 current=+0x124/save prev +0x128/max(0,edx)=0/prev=0",
     0x144DAB016, 0x2D,
     "8b 81 24 01 00 00 48 8b d9 89 81 28 01 00 00 33 c0 85 d2 "
     "0f 4f c2 89 81 24 01 00 00 45 84 c0 75 06 89 81 28 01 00 00 "
     "8b 89 2c 01 00 00"),
    ("0x144dab010 prev-store guard test r8b,r8b / jne / store",
     0x144DAB032, 0x11,
     "45 84 c0 75 06 89 81 28 01 00 00 8b 89 2c 01 00 00"),
    ("0x144dab010 max<=0 path pct+0x130=0 and state+0x1a0=0",
     0x144DAB08D, 0x12,
     "0f 57 c0 f3 0f 11 83 30 01 00 00 c6 83 a0 01 00 00 00"),
    ("Drink apply current>=max guard and +0x120=1 store",
     0x144DAA389, 0x20,
     "8b 86 2c 01 00 00 39 86 24 01 00 00 0f 8c cf 00 00 00 "
     "48 8d 8e c8 01 00 00 c6 86 20 01 00 00 01"),
]

CALLS = [
    ("RestartMainGame loop calls status hydrate 0x144dab010",
     0x144DF5F49, "e8 c2 50 fb ff", 0x144DAB010),
]

BRANCHES = [
    ("RestartMainGame null actor skips reset (je 0x144df5f4e)",
     0x144DF5F28, "74 24", 0x144DF5F4E),
    ("RestartMainGame null status skips reset (je 0x144df5f4e)",
     0x144DF5F34, "74 18", 0x144DF5F4E),
    ("RestartMainGame loop repeats for the second actor slot",
     0x144DF5F5A, "75 c6", 0x144DF5F22),
    ("0x144dab010 r8b!=0 skips prev=0 store (with r8b=0 stores 0)",
     0x144DAB035, "75 06", 0x144DAB036 + 0x06 + 1),
    ("0x144dab010 max<=0 jumps to zero pct/state path 0x144dab08d",
     0x144DAB045, "7e 46", 0x144DAB08D),
    ("Drink apply safe path jumps past +0x120=1 store (0x144daa46a)",
     0x144DAA395, "0f 8c cf 00 00 00", 0x144DAA46A),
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


def check_branch(data, sections, va, expected_hex, target_va):
    expected = bytes.fromhex(expected_hex)
    got = read_va(data, sections, va, len(expected))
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
    actual_target = va + size + rel
    if actual_target != target_va:
        return False, f"target {actual_target:#x} != {target_va:#x}"
    return True, f"{got.hex(' ')} -> target {actual_target:#x}"


def check_sources(repo: Path):
    checks = []

    def read(rel: str) -> str:
        p = repo / rel
        return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""

    session_cpp = read("src/gameplay/main_game_session.cpp")
    native_cpp = read("src/gameplay/native_script_effects.cpp")
    test_cpp = read("tests/gameplay/test_main_game_session_results.cpp")

    # Locate the T27 CS_Battle_Draw restart body inside BustBothState.
    restart_start = session_cpp.find('c.record("restart_main_game", "BustBoth"')
    flag_pos = session_cpp.find("c.start_game_phase_restart = true;", restart_start)
    checks.append((restart_start >= 0 and flag_pos > restart_start,
                   "BustBoth T27 restart body sets start_game_phase_restart after "
                   "recording restart_main_game"))
    block = session_cpp[restart_start:flag_pos] if restart_start >= 0 and flag_pos > restart_start else ""
    resets = [
        ("player_intoxication", "c.player_intoxication = 0;"),
        ("fam_intoxication", "c.fam_intoxication = 0;"),
        ("last_player_busted", "c.last_player_busted = false;"),
        ("last_fam_busted", "c.last_fam_busted = false;"),
        ("overkill_excess", "c.overkill_excess = 0;"),
        ("battle_alcohol_score", "c.battle_alcohol_score = 0;"),
    ]
    positions = []
    for label, needle in resets:
        pos = block.find(needle)
        positions.append(pos)
        checks.append((pos >= 0,
                       f"RestartMainGame body resets {label}: {needle!r}"))
    checks.append((all(p >= 0 for p in positions) and
                   positions == sorted(positions),
                   "all six actor-status mirrors reset inside the "
                   "plan.runs_restart_main_game body before T27 flag"))

    # The reset must follow the decoded script commands (which compute the
    # payout from the pre-restart status), not precede them.
    cmd_pos = session_cpp.find('apply_battle_result_script_commands(c, "BustBoth"')
    checks.append((cmd_pos >= 0 and restart_start > cmd_pos,
                   "decoded CS_Battle_Draw commands (CalcVictoryCoinReward/AddCoin/"
                   "HideCoinUI) execute before the RestartMainGame reset"))

    # Native effect model already represented both slot resets; keep cross-check.
    checks.append(("state_.slot_inner_flag[i] = false;" in native_cpp and
                   "inner+0x340 -> inner[0x120]=0" in native_cpp,
                   "NativeScriptEffects models both {+0xb0,+0xb8} slot resets "
                   "(inner[0x120]=0 + 0x144dab010)"))

    # Cheer -> bust flag -> coin input plumbing that consumes the reset flags.
    checks.append(("const bool player_busted = is_bust_outcome(player_app.outcome);" in session_cpp
                   and "ctx.last_player_busted = player_busted;" in session_cpp,
                   "CheerState publishes live player busted flag"))
    checks.append(("input.player_busted = ctx.last_player_busted;" in session_cpp,
                   "evaluate_session_victory_coin forwards ctx.last_player_busted"))

    # Regression test presence and observable assertions.
    test_name = "fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags"
    checks.append((test_name in test_cpp, f"regression test present: {test_name}"))
    idx = test_cpp.find(test_name)
    if idx >= 0:
        body = test_cpp[idx:idx + 6500]
        for needle, label in [
            ("DG_CHECK_EQ(rig.ctx().player_intoxication, 0);", "asserts player alcohol reset"),
            ("DG_CHECK_EQ(rig.ctx().fam_intoxication, 0);", "asserts fam alcohol reset"),
            ("DG_CHECK(!rig.ctx().last_player_busted);", "asserts player bust flag clear"),
            ("DG_CHECK(!rig.ctx().last_fam_busted);", "asserts fam bust flag clear"),
            ("DG_CHECK_EQ(rig.ctx().overkill_excess, 0);", "asserts overkill excess reset"),
            ("DG_CHECK_EQ(rig.ctx().battle_alcohol_score, 0);", "asserts alcohol score reset"),
            ("DG_CHECK(trace_has(next, \"cheer_safe\", \"Cheer\"));", "asserts next Cheer is safe"),
        ]:
            checks.append((needle in body, f"regression test {label}"))
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    results = []
    if not args.exe.exists():
        results.append((False, f"missing original exe: {args.exe}"))
    else:
        data, image_base, sections = load_pe(args.exe)
        sha = hashlib.sha256(data).hexdigest()
        results.append((sha == EXE_SHA256,
                        f"exe sha256 {sha} (expected {EXE_SHA256})"))
        results.append((image_base == 0x140000000,
                        f"image base {image_base:#x} (expected 0x140000000)"))
        for name, va, size, expected_hex in RAW_BYTES:
            expected = bytes.fromhex(expected_hex)
            got = read_va(data, sections, va, size)
            ok = got == expected
            detail = "matched" if ok else (
                f"got {got.hex(' ') if got else 'unmapped'} expected {expected_hex}")
            results.append((ok, f"{name} @ {va:#x} ({size} bytes): {detail}"))
        for name, va, expected_hex, target in CALLS:
            ok, detail = check_branch(data, sections, va, expected_hex, target)
            results.append((ok, f"{name} @ {va:#x}: {detail}"))
        for name, va, expected_hex, target in BRANCHES:
            ok, detail = check_branch(data, sections, va, expected_hex, target)
            results.append((ok, f"{name} @ {va:#x}: {detail}"))

    results += check_sources(args.repo)
    failed = [msg for ok, msg in results if not ok]

    if args.json:
        print(json.dumps({
            "tool": "fix12a_agent1_restart_reset_audit",
            "exe": str(args.exe),
            "exe_sha256_expected": EXE_SHA256,
            "checks": len(results),
            "passed": len(results) - len(failed),
            "failed": len(failed),
            "results": [{"ok": ok, "detail": msg} for ok, msg in results],
        }, indent=2))
    else:
        for ok, msg in results:
            print(("PASS " if ok else "FAIL ") + msg)
        print(f"Summary: {len(results) - len(failed)}/{len(results)} checks passed, "
              f"{len(failed)} failed")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
