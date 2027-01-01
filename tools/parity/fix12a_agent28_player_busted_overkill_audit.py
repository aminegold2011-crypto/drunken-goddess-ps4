#!/usr/bin/env python3
"""fix12a helper (agent-28 round 4): BustBoth/T27 player-busted overkill gate.

Original-evidence chain (shipping exe
PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256 9c657b78...aa082):

  * IsFamOverkill 0x144df26b0 loads the player object [rdi+0xb0], its status
    [rcx+0x340], compares byte [rdx+0x120] against 0 (0x144df273c) and sets
    dl=1 when the byte is non-zero ("player busted"), then returns false at
    0x144df2779 when dl != 0 (test dl,dl / jne 0x144df2779).
  * CalcVictoryCoinReward 0x144ded2b0 calls IsFamOverkill at 0x144ded350,
    tests al,al and jumps over the +Rule.OverkillCoinPerAlcohol (+0xf0, CDO 5)
    * FamExcess bonus block at 0x144ded3a1 when the predicate is false.

On a fresh save the port previously hardcoded playerStatus.byte_0x120 = 0 in
evaluate_overkill / evaluate_victory_coin_reward and evaluated overkill before
computing the Cheer bust flags, so BustBoth/T27 (player and Fam both busted,
Fam overflow >= margin 10) awarded the overkill bonus the original excludes.

This audit checks the original instruction anchors, the port wiring, and (when
--build-dir is given) runs the regression binaries. It is deterministic and
needs pefile + capstone for the original-exe checks.

Usage:
  python tools/parity/fix12a_agent28_player_busted_overkill_audit.py \
      --repo-root . --exe C:/dgps4-cache/original/.../PUKEY_...exe \
      --build-dir C:/dgps4-a28/work/build-r4 --json-out evidence.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_BYTES = 151393064
IMAGE_BASE = 0x140000000
IS_FAM_OVERKILL = 0x144DF26B0
CALC_VICTORY_COIN = 0x144DED2B0


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _has(text: str, pattern: str, flags: int = re.S) -> bool:
    return re.search(pattern, text, flags) is not None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--exe", default=(
        "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
        "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"))
    parser.add_argument("--build-dir", default=None)
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)

    root = Path(args.repo_root).resolve()
    checks: list[dict[str, object]] = []

    def check(name: str, ok: bool, detail: object = None) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    # ---- original exe anchors -------------------------------------------------
    exe_path = Path(args.exe)
    if not exe_path.is_file():
        check("exe.present", False, str(exe_path))
        disasm_window = []
    else:
        import capstone
        import pefile

        raw = exe_path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        pe = pefile.PE(data=raw, fast_load=True)
        base = pe.OPTIONAL_HEADER.ImageBase
        check("exe.identity",
              sha == EXPECTED_SHA256 and len(raw) == EXPECTED_BYTES and base == IMAGE_BASE,
              {"sha256": sha, "bytes": len(raw)})
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        off = pe.get_offset_from_rva(IS_FAM_OVERKILL - base)
        overkill_insns = [(i.address, i.mnemonic, i.op_str)
                          for i in md.disasm(raw[off:off + 0xE0], IS_FAM_OVERKILL)]
        off2 = pe.get_offset_from_rva(CALC_VICTORY_COIN - base)
        coin_insns = [(i.address, i.mnemonic, i.op_str)
                      for i in md.disasm(raw[off2:off2 + 0x100], CALC_VICTORY_COIN)]
        disasm_window = [[hex(a), m, o] for a, m, o in overkill_insns]

        def has_insn(insns, addr, mnemonic, op_str):
            return any(a == addr and m == mnemonic and o == op_str
                       for a, m, o in insns)

        check("exe.is_fam_overkill_reads_player_status",
              has_insn(overkill_insns, 0x144DF2724, "mov", "rcx, qword ptr [rdi + 0xb0]") and
              has_insn(overkill_insns, 0x144DF2730, "mov", "rdx, qword ptr [rcx + 0x340]") and
              has_insn(overkill_insns, 0x144DF273C, "cmp", "byte ptr [rdx + 0x120], 0"),
              "IsFamOverkill reads playerStatus.byte_0x120 (0x144df273c)")
        check("exe.is_fam_overkill_busted_flag_returns_false",
              has_insn(overkill_insns, 0x144DF2745, "mov", "dl, 1") and
              has_insn(overkill_insns, 0x144DF2763, "test", "dl, dl") and
              has_insn(overkill_insns, 0x144DF2765, "jne", "0x144df2779") and
              has_insn(overkill_insns, 0x144DF277E, "xor", "al, al"),
              "byte!=0 sets dl=1 -> jne 0x144df2779 (return false)")
        check("exe.is_fam_overkill_excess_margin",
              has_insn(overkill_insns, 0x144DF275F, "cmp", "esi, eax") and
              has_insn(overkill_insns, 0x144DF2761, "jl", "0x144df2779") and
              has_insn(overkill_insns, 0x144DF2767, "mov", "al, 1"),
              "returns true only if excess >= margin and not busted")
        check("exe.calc_victory_coin_calls_is_fam_overkill",
              has_insn(coin_insns, 0x144DED350, "call", "0x144df26b0") and
              has_insn(coin_insns, 0x144DED355, "test", "al, al") and
              has_insn(coin_insns, 0x144DED357, "je", "0x144ded3a1"),
              "CalcVictoryCoinReward gates the bonus on IsFamOverkill")
        check("exe.calc_victory_coin_bonus_block",
              has_insn(coin_insns, 0x144DED367, "call", "0x144daa4d0") and
              has_insn(coin_insns, 0x144DED378, "mov", "ecx, dword ptr [rcx + 0xf0]"),
              "rate Rule+0xf0 over GetExcessAlcohol; skipped when al==0")

    # ---- port source checks ---------------------------------------------------
    scoring_h = _read(root / "src/gameplay/scoring.h")
    scoring_cpp = _read(root / "src/gameplay/scoring.cpp")
    session_cpp = _read(root / "src/gameplay/main_game_session.cpp")
    cond_h = _read(root / "src/event_runtime/include/dg/event_runtime/condition_providers.hpp")
    cond_cpp = _read(root / "src/event_runtime/src/condition_providers.cpp")
    router_h = _read(root / "src/event_runtime/include/dg/event_runtime/event_router.hpp")
    router_cpp = _read(root / "src/event_runtime/src/event_router.cpp")
    engine_cpp = _read(root / "src/ps4_app/runtime_engine.cpp")
    sui_h = _read(root / "src/scoring_ui/scoring_ui.h")
    sui_cpp = _read(root / "src/scoring_ui/scoring_ui.cpp")

    check("port.coin_input_player_busted",
          _has(scoring_h, r"struct VictoryCoinInput \{.*?bool player_busted = false;"),
          "VictoryCoinInput::player_busted")
    check("port.overkill_signature_player_busted",
          _has(scoring_h, r"evaluate_overkill\(int intoxication, int alcohol_max,\s*"
                          r"const ScoringHooks& hooks = ScoringHooks\{\},\s*"
                          r"bool player_busted = false\);"),
          "evaluate_overkill(..., bool player_busted = false)")
    check("port.coin_status_byte_120_from_player_busted",
          _has(scoring_cpp,
               r'status_obj\["byte_0x120"\] = JsonValue::make_number\(input\.player_busted \? 1\.0 : 0\.0\);'),
          "evaluate_victory_coin_reward status byte")
    check("port.overkill_status_byte_120_from_player_busted",
          _has(scoring_cpp,
               r'status_obj\["byte_0x120"\] = JsonValue::make_number\(player_busted \? 1\.0 : 0\.0\);'),
          "evaluate_overkill status byte")
    # Require the flag computation to appear before the evaluate_overkill call
    # in Cheer (first occurrence of the ordered pair).
    pb_pos = session_cpp.find("const bool player_busted = is_bust_outcome(player_app.outcome);")
    ev_pos = session_cpp.find("scoring::evaluate_overkill(")
    ev_end = session_cpp.find(");", ev_pos)
    ev_block = session_cpp[ev_pos:ev_end] if ev_pos >= 0 else ""
    check("port.cheer_flags_before_overkill",
          pb_pos >= 0 and ev_pos > pb_pos and "player_busted" in ev_block,
          {"player_busted_pos": pb_pos, "evaluate_overkill_pos": ev_pos})
    check("port.cheer_passes_player_busted", "player_busted" in ev_block, ev_block[:200])
    check("port.session_coin_input_player_busted",
          "input.player_busted = ctx.last_player_busted;" in session_cpp)
    check("port.story_runner_overkill_receives_player_busted",
          _has(session_cpp,
               r"apply_fam_overkill\(\s*story_runner->condition_state\(\), ctx\.fam_intoxication,\s*"
               r"ctx\.fam_alcohol_max, ctx\.scoring_hooks,\s*ctx\.last_player_busted\);"))
    check("port.runtime_engine_overkill_receives_player_busted",
          _has(engine_cpp, r"apply_battle_overkill\(\s*ctx\.fam_intoxication, ctx\.fam_alcohol_max, "
                           r"ctx\.scoring_hooks,\s*ctx\.last_player_busted\);"))
    check("port.event_runtime_apply_fam_overkill_pass_through",
          "bool player_busted = false);" in cond_h and
          _has(cond_cpp, r"evaluate_overkill\(fam_intoxication, fam_alcohol_max,\s*hooks, player_busted\);"))
    check("port.event_router_apply_battle_overkill_pass_through",
          "bool player_busted = false);" in router_h and
          _has(router_cpp, r"return apply_fam_overkill\(state_, fam_intoxication, fam_alcohol_max, hooks,\s*player_busted\);"))
    check("port.scoring_ui_bind_overkill_player_busted",
          "bool player_busted = false);" in sui_h and
          "predicate.player_status_byte_0x120 = player_busted ? 1 : 0;" in sui_cpp)

    # ---- regression tests -----------------------------------------------------
    results_cpp = _read(root / "tests/gameplay/test_main_game_session_results.cpp")
    facade_cpp = _read(root / "tests/gameplay/test_p16_agent47_scoring_facade.cpp")
    sui_test = _read(root / "tests/scoring_ui/test_scoring_ui.cpp")
    router_test = _read(root / "tests/event_runtime/test_event_router.cpp")
    check("tests.session_bust_both_overkill_gate",
          "DG_TEST(fix12a_agent28_bust_both_player_busted_blocks_fam_overkill_bonus)" in results_cpp and
          "base=68 coins=68 resolved=true unresolved=" in results_cpp and
          "base=91 coins=91 resolved=true" in results_cpp)
    check("tests.facade_busted_overkill_and_reward",
          "busted_reward.coins_before_multipliers, 84" in facade_cpp and
          "evaluate_overkill(24, 14, ScoringHooks{}, true)" in facade_cpp)
    check("tests.scoring_ui_player_busted",
          "sui::bind_overkill(binder, 120, 100,\n                                                  scoring::ScoringHooks{}, true)" in sui_test)
    check("tests.event_router_player_busted",
          "apply_battle_overkill(100, 50, dg::gameplay::scoring::ScoringHooks{},\n                                        true)" in router_test)

    binary_runs = []
    if args.build_dir:
        bdir = Path(args.build_dir) / "bin"
        runs = [
            ("dg_gameplay_session_tests.exe", "fix12a_agent28_bust_both_player_busted_blocks_fam_overkill_bonus"),
            ("dg_p16_agent47_scoring_facade_tests.exe", "p16_agent47_coin_signed_step_and_victory_parity"),
            ("dg_p16_agent47_scoring_facade_tests.exe", "p16_agent47_deck_bonus_and_overkill_parity"),
            ("dg_scoring_ui_tests.exe", "overkill_is_data_only_because_widget_tree_is_empty"),
            ("dg_event_runtime_tests.exe", "runtime_gameplay_apply_battle_overkill"),
        ]
        cached: dict[str, tuple[int, str]] = {}
        for exe_name, needle in runs:
            exe = bdir / exe_name
            if exe_name not in cached:
                if not exe.is_file():
                    cached[exe_name] = (-1, "")
                else:
                    proc = subprocess.run([str(exe)], capture_output=True, timeout=300)
                    out = (proc.stdout + proc.stderr).decode("utf-8", "replace")
                    cached[exe_name] = (proc.returncode, out)
            rc, out = cached[exe_name]
            ok = rc == 0 and needle in out
            binary_runs.append({"exe": exe_name, "needle": needle, "returncode": rc,
                                "needle_found": needle in out, "ok": ok})
            check(f"binary.{exe_name}.{needle}", ok,
                  {"returncode": rc, "needle_found": needle in out})

    failed = [c["name"] for c in checks if not c["ok"]]
    payload = {
        "tool": "tools/parity/fix12a_agent28_player_busted_overkill_audit.py",
        "helper": "agent-28",
        "task": "fix12a",
        "exe": args.exe.replace("\\", "/"),
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed),
        "checks_failed": failed,
        "verdict": "PASS" if not failed else "FAIL",
        "checks": checks,
        "binary_runs": binary_runs,
    }
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    print(f"checks={len(checks)} passed={len(checks) - len(failed)} failed={len(failed)} "
          f"verdict={payload['verdict']}")
    for item in checks:
        print(f"  [{'PASS' if item['ok'] else 'FAIL'}] {item['name']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
