#!/usr/bin/env python3
"""fix12a helper agent-16: IsFamOverkill player-busted (+0x120) gate audit.

Original evidence (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256
9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082,
image base 0x140000000):

  * IsFamOverkill 0x144df26b0:
      - 0x144df26f5 call GetExcessAlcohol 0x144daa4d0 (Fam status at
        [subsys+0xb8]->+0x340);
      - 0x144df270d..0x144df2724 margin = rule ? max(int[rule+0xec], 1) : 10;
      - 0x144df273c `cmp byte ptr [rdx + 0x120], 0` on the Player status
        ([subsys+0xb0]->+0x340), 0x144df2745 `mov dl, 1` when non-zero;
      - 0x144df275f `cmp esi, eax; jl false` (overflow >= margin) then
        0x144df2763 `test dl, dl; jne false` and 0x144df2767 `mov al, 1`.
  * CalcVictoryCoinReward 0x144ded2b0:
      - 0x144ded350 calls IsFamOverkill 0x144df26b0;
      - 0x144ded355 `test al, al; je 0x144ded3a1` skips the overkill term when
        false; 0x144ded3a1 returns the base (level multiplier * alcohol sum);
      - the true path calls GetExcessAlcohol 0x144daa4d0 at 0x144ded367 and
        adds Rule.OverkillCoinPerAlcohol ([rule+0xf0], CDO 5) * excess at
        0x144ded397.
  * Drink apply 0x144daa389..0x144daa3a2: when current ([rsi+0x124]) >=
    max ([rsi+0x12c]) it executes `mov byte ptr [rsi + 0x120], 1`, so the
    Player status byte is 1 after a bust (including BustBoth).

Port expectation (src/gameplay): VictoryCoinInput::player_busted, the
evaluate_overkill(..., player_busted) reference predicate, Cheer resolving
player_busted before overkill, evaluate_session_victory_coin forwarding
ctx.last_player_busted, and event-runtime apply_fam_overkill /
apply_battle_overkill plus RuntimeEngine forwarding it. Regression tests:
tests/gameplay/test_scoring.cpp
fix12a_agent16_is_fam_overkill_excludes_busted_player,
tests/gameplay/test_main_game_session_results.cpp
fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player,
tests/event_runtime/test_event_router.cpp and tests/scoring_ui/test_scoring_ui.cpp.

Stdlib only. Usage (from any cwd):
  python tools/gameplay/fix12a_agent16_overkill_busted_audit.py
  python tools/gameplay/fix12a_agent16_overkill_busted_audit.py --json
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

# (name, va, expected bytes) against the original executable.
RAW_BYTES = [
    ("IsFamOverkill 0x144df26b0 prologue", 0x144DF26B0,
     "48 89 5c 24 08 48 89 74 24 10 57 48 83 ec 20"),
    ("IsFamOverkill margin rule+0xec clamp max(int,1)",
     0x144DF270D,
     "8b 80 ec 00 00 00 b9 01 00 00 00 3b c1 0f 4c c1"),
    ("IsFamOverkill default margin 10", 0x144DF271F,
     "b8 0a 00 00 00"),
    ("IsFamOverkill playerStatus+0x120 busted byte check",
     0x144DF273C,
     "80 ba 20 01 00 00 00 74 04 b2 01 eb 02 32 d2"),
    ("IsFamOverkill overflow>=margin then !busted -> mov al,1",
     0x144DF275F,
     "3b f0 7c 16 84 d2 75 12 b0 01"),
    ("CalcVictoryCoinReward IsFamOverkill test/skip branch",
     0x144DED355,
     "84 c0 74 48"),
    ("CalcVictoryCoinReward Rule.OverkillCoinPerAlcohol rule+0xf0 clamp",
     0x144DED378,
     "8b 89 f0 00 00 00 85 c9 41 0f 48 ce eb 05 b9 05 00 00 00"),
    ("CalcVictoryCoinReward overkill add rcx,rbp",
     0x144DED397,
     "48 03 cd"),
    ("CalcVictoryCoinReward no-overkill base path at 0x144ded3a1",
     0x144DED3A1,
     "0f 57 c0 f2 48 0f 2a c5"),
    ("Drink apply current>=max guard before setting busted byte",
     0x144DAA389,
     "8b 86 2c 01 00 00 39 86 24 01 00 00 0f 8c cf 00 00 00"),
    ("Drink apply busted flag mov byte ptr [rsi+0x120],1",
     0x144DAA39B,
     "48 8d 8e c8 01 00 00 c6 86 20 01 00 00 01"),
]

# (name, call_va, expected call bytes, expected target va)
CALLS = [
    ("IsFamOverkill calls GetExcessAlcohol 0x144daa4d0",
     0x144DF26F5, "e8 d6 7d fb ff", 0x144DAA4D0),
    ("CalcVictoryCoinReward calls IsFamOverkill 0x144df26b0",
     0x144DED350, "e8 5b 53 00 00", 0x144DF26B0),
    ("CalcVictoryCoinReward overkill path calls GetExcessAlcohol",
     0x144DED367, "e8 64 d1 fb ff", 0x144DAA4D0),
]

# (name, jcc_va, expected branch bytes, expected target va)
BRANCHES = [
    ("IsFamOverkill overflow<margin jumps to false 0x144df2779",
     0x144DF2761, "7c 16", 0x144DF2779),
    ("IsFamOverkill busted flag jumps to false 0x144df2779",
     0x144DF2765, "75 12", 0x144DF2779),
    ("CalcVictoryCoinReward IsFamOverkill false skips overkill term",
     0x144DED357, "74 48", 0x144DED3A1),
    ("Drink apply safe path jumps past busted flag write",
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


def check_branch(data, sections, va, expected_hex, target_va, call=False):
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


def reference_is_fam_overkill(args):
    overflow, fam_present, fam_status_present, player_status_present, \
        target_busted, rule_present, item_margin = args
    if not (fam_present and fam_status_present and player_status_present):
        return False
    margin = max(1, int(item_margin)) if rule_present else 10
    return bool(overflow >= margin and not target_busted)


def check_vectors(repo: Path):
    path = repo / "analysis/gameplay/bar_rule_vectors.json"
    checks = []
    if not path.exists():
        return [(False, f"missing {path}")]
    data = json.loads(path.read_text(encoding="utf-8"))
    cases = [c for c in data.get("cases", []) if c.get("fn") == "is_fam_overkill"]
    by_id = {c["id"]: c for c in cases}
    checks.append((len(cases) == 11, f"is_fam_overkill vectors count {len(cases)} (expected 11)"))
    for cid in ("V125", "V128"):
        c = by_id.get(cid)
        checks.append((c is not None, f"vector {cid} present"))
    if "V125" in by_id:
        c = by_id["V125"]
        checks.append((c["args"][4] is False and c["expect"] is True,
                       f"V125 non-busted overflow 10 >= 10 -> true: args={c['args']} expect={c['expect']}"))
    if "V128" in by_id:
        c = by_id["V128"]
        checks.append((c["args"][4] is True and c["expect"] is False,
                       f"V128 busted player overflow 10 >= 10 -> false: args={c['args']} expect={c['expect']}"))
    mismatches = []
    for c in cases:
        got = reference_is_fam_overkill(c["args"])
        if got != c["expect"]:
            mismatches.append(f"{c['id']}: got {got} expected {c['expect']}")
    checks.append((not mismatches,
                   "all is_fam_overkill vectors match reference" if not mismatches
                   else "mismatches: " + "; ".join(mismatches)))
    return checks


def check_sources(repo: Path):
    checks = []

    def read(rel: str) -> str:
        p = repo / rel
        return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""

    def expect(rel: str, needle: str, label: str):
        text = read(rel)
        checks.append((needle in text, f"{label}: {needle!r} in {rel}"))

    scoring_h = read("src/gameplay/scoring.h")
    scoring_cpp = read("src/gameplay/scoring.cpp")
    session_cpp = read("src/gameplay/main_game_session.cpp")
    runtime_cpp = read("src/ps4_app/runtime_engine.cpp")
    scoring_ui_cpp = read("src/scoring_ui/scoring_ui.cpp")

    expect("src/gameplay/scoring.h", "bool player_busted = false;",
           "VictoryCoinInput player_busted field")
    expect("src/gameplay/scoring.h", "bool player_busted = false);",
           "evaluate_overkill player_busted parameter")
    expect("src/gameplay/scoring.cpp", "status_obj[\"byte_0x120\"] =\n        JsonValue::make_number(input.player_busted ? 1.0 : 0.0);",
           "evaluate_victory_coin_reward feeds player_busted into byte_0x120")
    expect("src/gameplay/scoring.cpp", "JsonValue::make_number(player_busted ? 1.0 : 0.0)",
           "evaluate_overkill feeds player_busted into byte_0x120")
    expect("src/event_runtime/src/condition_providers.cpp",
           "hooks, player_busted);",
           "apply_fam_overkill forwards player_busted")
    expect("src/event_runtime/include/dg/event_runtime/condition_providers.hpp",
           "bool player_busted = false);",
           "apply_fam_overkill declaration")
    expect("src/ps4_app/runtime_engine.cpp",
           "ctx.fam_alcohol_max, ctx.scoring_hooks,\n                ctx.last_player_busted);",
           "RuntimeEngine forwards ctx.last_player_busted to apply_battle_overkill")
    expect("src/scoring_ui/scoring_ui.cpp",
           "predicate.player_status_byte_0x120 = player_busted ? 1 : 0;",
           "bind_overkill honours player_busted")
    expect("tests/gameplay/test_scoring.cpp",
           "fix12a_agent16_is_fam_overkill_excludes_busted_player",
           "scoring regression test")
    expect("tests/gameplay/test_main_game_session_results.cpp",
           "fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player",
           "BustBoth Draw coin regression test")
    expect("tests/event_runtime/test_event_router.cpp",
           "apply_battle_overkill(60, 50, {}, true)",
           "event-router busted-player test")

    # Ordering in CheerState::on_enter: resolve player_busted before overkill.
    bust_pos = session_cpp.find("const bool player_busted = is_bust_outcome(player_app.outcome);")
    eval_pos = session_cpp.find("ctx.fam_intoxication, ctx.fam_alcohol_max, ctx.scoring_hooks,\n            player_busted);")
    excess_pos = session_cpp.find("ctx.overkill_excess = overkill.overkill ? overkill.excess : 0;")
    checks.append((bust_pos >= 0 and eval_pos > bust_pos and excess_pos > eval_pos,
                   "CheerState resolves player_busted before evaluate_overkill/overkill_excess"))
    checks.append(("input.player_busted = ctx.last_player_busted;" in session_cpp,
                   "evaluate_session_victory_coin forwards ctx.last_player_busted"))
    checks.append(("ctx.fam_alcohol_max, ctx.scoring_hooks,\n                    ctx.last_player_busted);" in session_cpp,
                   "full-round StoryScriptRunner apply_fam_overkill receives ctx.last_player_busted"))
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
        for name, va, expected_hex in RAW_BYTES:
            expected = bytes.fromhex(expected_hex)
            got = read_va(data, sections, va, len(expected))
            ok = got == expected
            detail = "matched" if ok else (
                f"got {got.hex(' ') if got else 'unmapped'} expected {expected_hex}")
            results.append((ok, f"{name} @ {va:#x}: {detail}"))
        for name, va, expected_hex, target in CALLS:
            ok, detail = check_branch(data, sections, va, expected_hex, target)
            results.append((ok, f"{name} @ {va:#x}: {detail}"))
        for name, va, expected_hex, target in BRANCHES:
            ok, detail = check_branch(data, sections, va, expected_hex, target)
            results.append((ok, f"{name} @ {va:#x}: {detail}"))

    results += check_vectors(args.repo)
    results += check_sources(args.repo)
    failed = [msg for ok, msg in results if not ok]

    if args.json:
        print(json.dumps({
            "tool": "fix12a_agent16_overkill_busted_audit",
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
