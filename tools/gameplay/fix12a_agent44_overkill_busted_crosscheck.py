#!/usr/bin/env python3
"""fix12a independent cross-check (agent-44): IsFamOverkill player-busted gate.

Independently re-derives, from the original shipping executable and the
committed original vectors, the *player-busted* (PlayerStatus + 0x120) gate
that must be honoured by the overkill predicate and the victory coin reward,
then audits the port source tree for correct wiring and regression coverage.

Original evidence (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe,
sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082,
image base 0x140000000):

  * IsFamOverkill 0x144df26b0:
      0x144df273c  cmp byte ptr [rdx+0x120], 0   (rdx = [subsys+0xb0]->+0x340)
      0x144df273c..0x144df274b: dl = (byte != 0)
      0x144df275f  cmp esi, eax                  (excess vs margin)
      0x144df2761  jl  false
      0x144df2763  test dl, dl
      0x144df2765  jne false                     (busted player -> false)
      0x144df2767  mov al, 1
  * CalcVictoryCoinReward 0x144ded2b0:
      0x144ded350  call IsFamOverkill
      0x144ded355  test al, al
      0x144ded357  je 0x144ded3a1                (base path: level_mult * alcohol sum)
      0x144ded367  call GetExcessAlcohol(Fam)
      0x144ded378  mov ecx, [rule+0xf0]          (OverkillCoinPerAlcohol, CDO 5)
      0x144ded393  imul rcx, rax
      0x144ded397  add rcx, rbp                  (base + per_alcohol * excess)
  * Drink apply 0x144daa389..0x144daa3a2:
      cmp current [rsi+0x124] vs max [rsi+0x12c]; if current >= max,
      0x144daa3a2 mov byte ptr [rsi+0x120], 1    (bust sets the live byte).

The port previously (owner head 91579662) hardcoded
`status_obj["byte_0x120"] = 0.0` in both scoring.cpp functions and evaluated
overkill before resolving player_busted in CheerState.  This script reports
FAIL for that tree and PASS once the player_busted gate is wired (helper
agent-16 branch).

Stdlib only.  Usage:
  python tools/gameplay/fix12a_agent44_overkill_busted_crosscheck.py
  python tools/gameplay/fix12a_agent44_overkill_busted_crosscheck.py --json out.json
  ... --exe C:/path/to/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --repo .
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

# (label, va, expected raw bytes hex) - original exe instruction bytes.
RAW_CHECKS = [
    ("is_fam_overkill.player_status_0x120_cmp_je_mov_xor",
     0x144DF273C, "80 ba 20 01 00 00 00 74 04 b2 01 eb 02 32 d2"),
    ("is_fam_overkill.excess_vs_margin_and_busted_false_branch",
     0x144DF275F, "3b f0 7c 16 84 d2 75 12 b0 01"),
    ("is_fam_overkill.margin_clamp_min1",
     0x144DF270D, "8b 80 ec 00 00 00 b9 01 00 00 00 3b c1 0f 4c c1"),
    ("is_fam_overkill.default_margin_10",
     0x144DF271F, "b8 0a 00 00 00"),
    ("calc_victory_coin_reward.isfamoverkill_false_skip_branch",
     0x144DED355, "84 c0 74 48"),
    ("calc_victory_coin_reward.overkill_rule_field_0xf0_cdo5",
     0x144DED378, "8b 89 f0 00 00 00 85 c9 41 0f 48 ce eb 05 b9 05 00 00 00"),
    ("calc_victory_coin_reward.overkill_imul_add_base",
     0x144DED393, "48 0f af c8 48 03 cd"),
    ("calc_victory_coin_reward.no_overkill_base_path",
     0x144DED3A1, "0f 57 c0 f2 48 0f 2a c5"),
    ("drink_apply.bust_guard_cmp_current_vs_max",
     0x144DAA389, "8b 86 2c 01 00 00 39 86 24 01 00 00 0f 8c cf 00 00 00"),
    ("drink_apply.set_busted_byte_0x120_on_bust",
     0x144DAA3A2, "c6 86 20 01 00 00 01"),
]

# (label, call_va, call_site_bytes hex, target_va)
CALL_CHECKS = [
    ("is_fam_overkill.calls_get_excess_alcohol", 0x144DF26F5, "e8 d6 7d fb ff", 0x144DAA4D0),
    ("calc_victory_coin_reward.calls_is_fam_overkill", 0x144DED350, "e8 5b 53 00 00", 0x144DF26B0),
    ("calc_victory_coin_reward.calls_get_excess_alcohol", 0x144DED367, "e8 64 d1 fb ff", 0x144DAA4D0),
]


def load_pe(path: Path):
    data = path.read_bytes()
    if data[:2] != b"MZ":
        raise ValueError("not a PE (missing MZ)")
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        raise ValueError("not a PE (missing PE signature)")
    coff = pe_off + 4
    nsec = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    if struct.unpack_from("<H", data, opt)[0] != 0x20B:
        raise ValueError("expected PE32+ optional header")
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    sections = []
    sec = opt + opt_size
    for _ in range(nsec):
        name = data[sec:sec + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, sec + 8)
        sections.append((name, image_base + vaddr, vsize, rptr, rsize))
        sec += 40
    return data, image_base, sections


def read_va(data, sections, va, size):
    for _name, start, vsize, rptr, rsize in sections:
        if start <= va < start + max(vsize, rsize):
            delta = va - start
            if delta + size > rsize:
                return None
            return data[rptr + delta:rptr + delta + size]
    return None


def check_call(data, sections, va, expected_hex, target):
    expected = bytes.fromhex(expected_hex)
    got = read_va(data, sections, va, len(expected))
    if got != expected:
        return False, f"bytes {got.hex(' ') if got else 'unmapped'} != {expected_hex}"
    rel = struct.unpack_from("<i", got, 1)[0]
    actual = va + 5 + rel
    if actual != target:
        return False, f"target {actual:#x} != {target:#x}"
    return True, f"{got.hex(' ')} targets {actual:#x}"


def reference_is_fam_overkill(excess, margin, busted):
    # IsFamOverkill 0x144df26b0 with fam/player components and status present.
    return bool(excess >= margin and not busted)


def reference_calc_victory_coin(fam_alcohol, fam_max, player_alcohol,
                                status_byte_0x120, level_mult=2,
                                overkill_per_alcohol=5, margin=10):
    base = level_mult * (fam_alcohol + player_alcohol)
    excess = max(0, fam_alcohol - fam_max)
    if reference_is_fam_overkill(excess, margin, status_byte_0x120 != 0):
        base += overkill_per_alcohol * excess
    return base


def check_vectors(repo: Path):
    checks = []
    # 1) Original p07 vectors: overkill status byte blocks the reward bonus.
    vectors_path = repo / "analysis/gameplay/scoring_vectors.json"
    by_id = {}
    if vectors_path.exists():
        doc = json.loads(vectors_path.read_text(encoding="utf-8"))
        by_id = {v.get("id"): v for v in doc.get("vectors", []) if isinstance(v, dict)}
    checks.append((vectors_path.exists(), f"scoring_vectors.json present ({vectors_path})"))
    for vid, fam_a, fam_m, pl_a, byte, exp_overkill, exp_reward in [
        ("H7_U08_005_victory_reward_overkill", 60, 40, 10, 0, True, 240),
        ("H7_U08_006_victory_reward_overkill_blocked_by_status", 60, 40, 10, 1, False, 140),
    ]:
        v = by_id.get(vid)
        ok = bool(v and v.get("expected", {}).get("overkill") is exp_overkill
                  and v.get("expected", {}).get("reward") == exp_reward
                  and v.get("inputs", {}).get("player_status", {}).get("byte_0x120") == byte)
        ref = reference_calc_victory_coin(fam_a, fam_m, pl_a, byte)
        checks.append((ok and ref == exp_reward,
                       f"{vid}: expected overkill={exp_overkill} reward={exp_reward}, "
                       f"committed={v.get('expected') if v else None}, independent_ref={ref}"))
    o = by_id.get("H9_U10_007_overkill_status_byte_nonzero")
    checks.append((bool(o and o.get("expected") is False
                        and o.get("inputs", {}).get("player_status", {}).get("byte_0x120") == 1
                        and not reference_is_fam_overkill(20, 10, True)),
                   "H9_U10_007 overkill with status byte 1 -> false"))

    # 2) bar_rule_vectors is_fam_overkill V125 (non-busted) / V128 (busted).
    bar_path = repo / "analysis/gameplay/bar_rule_vectors.json"
    bar_cases = {}
    if bar_path.exists():
        doc = json.loads(bar_path.read_text(encoding="utf-8"))
        for c in doc.get("cases", []):
            if c.get("fn") == "is_fam_overkill":
                bar_cases[c.get("id")] = c
    for cid, want_busted, want_expect in [("V125", False, True), ("V128", True, False)]:
        c = bar_cases.get(cid)
        ok = bool(c and c["args"][4] is want_busted and c.get("expect") is want_expect)
        checks.append((ok, f"bar_rule_vectors {cid}: target_busted={want_busted} "
                           f"expect={want_expect} (got {c.get('args') if c else None} "
                           f"-> {c.get('expect') if c else None})"))

    # 3) Session-level arithmetic used by the BustBoth regression test.
    checks.append((reference_calc_victory_coin(16, 6, 15, 1) == 62
                   and reference_calc_victory_coin(16, 6, 15, 0) == 112,
                   "BustBoth arithmetic: fam 16/6 + player 15 (sum 31, excess 10) "
                   "-> busted base 62, non-busted 112"))
    checks.append((reference_calc_victory_coin(42, 30, 0, 0) == 144
                   and reference_calc_victory_coin(42, 30, 0, 1) == 84,
                   "Facade arithmetic: alcohol_score 42, excess 12 -> "
                   "non-busted 144, busted 84"))
    return checks


def _slice(text: str, start_pat: str, end_pat: str) -> str:
    m = re.search(start_pat, text, re.S)
    if not m:
        return ""
    rest = text[m.start():]
    m2 = re.search(end_pat, rest[1:], re.S)
    return rest[:m2.start() + 1] if m2 else rest


def check_sources(repo: Path):
    checks = []

    def read(rel: str) -> str:
        p = repo / rel
        return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""

    def add(ok: bool, msg: str):
        checks.append((bool(ok), msg))

    scoring_h = read("src/gameplay/scoring.h")
    scoring_cpp = read("src/gameplay/scoring.cpp")
    session_cpp = read("src/gameplay/main_game_session.cpp")
    cond_cpp = read("src/event_runtime/src/condition_providers.cpp")
    cond_h = read("src/event_runtime/include/dg/event_runtime/condition_providers.hpp")
    router_cpp = read("src/event_runtime/src/event_router.cpp")
    router_h = read("src/event_runtime/include/dg/event_runtime/event_router.hpp")
    engine_cpp = read("src/ps4_app/runtime_engine.cpp")
    sui_cpp = read("src/scoring_ui/scoring_ui.cpp")
    sui_h = read("src/scoring_ui/scoring_ui.h")

    add(bool(re.search(r"struct VictoryCoinInput\s*\{[^}]*\bbool player_busted\b", scoring_h, re.S)),
        "scoring.h: VictoryCoinInput declares player_busted")
    add(bool(re.search(r"OverkillEvaluation evaluate_overkill\s*\([^;]*bool player_busted", scoring_h, re.S)),
        "scoring.h: evaluate_overkill declares bool player_busted parameter")
    add(bool(re.search(r"OverkillEvaluation evaluate_overkill\s*\([^)]*bool player_busted", scoring_cpp, re.S)),
        "scoring.cpp: evaluate_overkill definition accepts player_busted")

    vcr = _slice(scoring_cpp, r"VictoryCoinReward evaluate_victory_coin_reward\s*\(",
                 r"\nBattleCoinFlowPlan plan_battle_coin_flow")
    add(bool(re.search(r'status_obj\["byte_0x120"\]\s*=[^;]*input\.player_busted', vcr, re.S))
        and not re.search(r'status_obj\["byte_0x120"\]\s*=\s*JsonValue::make_number\(\s*0(?:\.0)?\s*\)', vcr),
        "scoring.cpp: evaluate_victory_coin_reward status byte_0x120 driven by input.player_busted (not hardcoded 0)")

    oe = _slice(scoring_cpp, r"OverkillEvaluation evaluate_overkill\s*\(",
                r"BoardScoreCountPlan plan_board_score_count")
    add(bool(re.search(r'status_obj\["byte_0x120"\]\s*=[^;]*player_busted', oe, re.S))
        and not re.search(r'status_obj\["byte_0x120"\]\s*=\s*JsonValue::make_number\(\s*0(?:\.0)?\s*\)', oe),
        "scoring.cpp: evaluate_overkill status byte_0x120 driven by player_busted (not hardcoded 0)")

    # CheerState: player_busted computed before evaluate_overkill and passed in.
    cheer = _slice(session_cpp, r"class CheerState", r"class BustPlayerState")
    bust_pos = cheer.find("is_bust_outcome(player_app.outcome)")
    ev = re.search(r"evaluate_overkill\s*\(([^;]*)\)\s*;", cheer, re.S)
    add(bust_pos >= 0 and ev is not None and ev.start() > bust_pos and "player_busted" in ev.group(1),
        "main_game_session.cpp CheerState: player_busted resolved before evaluate_overkill and forwarded")
    add(bool(re.search(r"ctx\.last_player_busted\s*=\s*player_busted", cheer))
        and ev is not None
        and cheer.find("ctx.last_player_busted = player_busted") < ev.start(),
        "main_game_session.cpp CheerState: last_player_busted published before overkill observer callbacks")

    evc = _slice(session_cpp, r"scoring::VictoryCoinReward evaluate_session_victory_coin\s*\(",
                 r"int award_victory_coin\s*\(")
    add("input.player_busted = ctx.last_player_busted;" in evc,
        "main_game_session.cpp evaluate_session_victory_coin: forwards ctx.last_player_busted")

    add(bool(re.search(r"apply_fam_overkill\s*\(\s*story_runner->condition_state\(\)[^;]*ctx\.last_player_busted", session_cpp, re.S)),
        "main_game_session.cpp full-round: StoryScriptRunner apply_fam_overkill receives ctx.last_player_busted")
    add(bool(re.search(r"apply_fam_overkill\s*\([^;]*bool player_busted", cond_cpp, re.S))
        and bool(re.search(r"evaluate_overkill\s*\([^;]*player_busted", cond_cpp, re.S)),
        "condition_providers.cpp: apply_fam_overkill forwards player_busted to evaluate_overkill")
    add(bool(re.search(r"apply_fam_overkill\s*\([^;]*bool player_busted\s*=\s*false", cond_h, re.S)),
        "condition_providers.hpp: apply_fam_overkill declaration gains player_busted")
    add(bool(re.search(r"apply_battle_overkill\s*\([^;]*bool player_busted", router_cpp, re.S))
        and bool(re.search(r"apply_battle_overkill\s*\([^;]*bool player_busted", router_h, re.S)),
        "event_router: apply_battle_overkill accepts/forwards player_busted")
    add(bool(re.search(r"apply_battle_overkill\s*\([^;]*ctx\.last_player_busted", engine_cpp, re.S)),
        "runtime_engine.cpp: observer passes ctx.last_player_busted")
    add(bool(re.search(r"bind_overkill\s*\([^)]*bool player_busted", sui_cpp, re.S))
        and bool(re.search(r"player_status_byte_0x120\s*=\s*player_busted\s*\?\s*1\s*:\s*0", sui_cpp))
        and bool(re.search(r"bind_overkill\s*\([^;]*bool player_busted\s*=\s*false", sui_h, re.S)),
        "scoring_ui: bind_overkill accepts player_busted and sets player_status_byte_0x120")

    # Regression coverage in port tests.
    tsc = read("tests/gameplay/test_scoring.cpp")
    tses = read("tests/gameplay/test_main_game_session_results.cpp")
    ter = read("tests/event_runtime/test_event_router.cpp")
    tsui = read("tests/scoring_ui/test_scoring_ui.cpp")
    add("evaluate_overkill(24, 14, ScoringHooks{}, true)" in tsc
        and "busted_input.player_busted = true" in tsc,
        "tests/gameplay/test_scoring.cpp: busted overkill + victory coin regression")
    add("fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player" in tses
        and "base=62 coins=62" in tses,
        "tests/gameplay/test_main_game_session_results.cpp: BustBoth Draw coin regression")
    add("apply_battle_overkill(60, 50, {}, true)" in ter,
        "tests/event_runtime/test_event_router.cpp: busted player overkill router regression")
    add("bind_overkill(binder, 120, 100, {}, true)" in tsui,
        "tests/scoring_ui/test_scoring_ui.cpp: busted player bind_overkill regression")
    return checks


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--json", default="", help="write JSON report to this path")
    ap.add_argument("--label", default="", help="optional tree label for the JSON report")
    args = ap.parse_args(argv)

    results = []
    exe_ok = args.exe.exists()
    results.append((exe_ok, f"original exe present: {args.exe}"))
    if exe_ok:
        try:
            data, image_base, sections = load_pe(args.exe)
            sha = hashlib.sha256(data).hexdigest()
            results.append((sha == EXE_SHA256, f"exe sha256 {sha} == {EXE_SHA256}"))
            results.append((image_base == IMAGE_BASE, f"image base {image_base:#x} == {IMAGE_BASE:#x}"))
            for label, va, exp in RAW_CHECKS:
                got = read_va(data, sections, va, len(bytes.fromhex(exp)))
                ok = got is not None and got.hex(" ") == exp
                results.append((ok, f"exe {label} @ {va:#x}: "
                                    + ("matched" if ok else f"got {got.hex(' ') if got else 'unmapped'}")))
            for label, va, exp, target in CALL_CHECKS:
                ok, detail = check_call(data, sections, va, exp, target)
                results.append((ok, f"exe {label} @ {va:#x}: {detail}"))
        except Exception as exc:  # noqa: BLE001 - report parse failures as failed checks
            results.append((False, f"exe parse error: {exc}"))
    else:
        results.append((False, f"exe unreadable: {args.exe}"))

    results += check_vectors(args.repo)
    results += check_sources(args.repo)

    failed = [m for ok, m in results if not ok]
    passed = len(results) - len(failed)
    report = {
        "tool": "fix12a_agent44_overkill_busted_crosscheck",
        "label": args.label,
        "repo": str(args.repo),
        "exe": str(args.exe),
        "exe_sha256_expected": EXE_SHA256,
        "checks_total": len(results),
        "passed": passed,
        "failed": len(failed),
        "verdict": "PASS" if not failed else "FAIL",
        "results": [{"ok": ok, "detail": msg} for ok, msg in results],
    }
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for ok, msg in results:
        print(("PASS " if ok else "FAIL ") + msg)
    print(f"Summary: {passed}/{len(results)} checks passed, {len(failed)} failed -> {report['verdict']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
