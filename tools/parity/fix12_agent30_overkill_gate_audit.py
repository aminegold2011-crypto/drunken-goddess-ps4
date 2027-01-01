#!/usr/bin/env python3
"""Independent audit for the IsFamOverkill player-busted gate (fix12 helper agent-30).

Original shipping exe (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256
9c657b78...5aa082), image base 0x140000000:

* ``IsFamOverkill`` 0x144df26b0 reads ``PlayerStatus.byte_0x120`` at
  0x144df273c (``cmp byte ptr [rdx + 0x120], 0``); when the byte is non-zero
  (player busted) ``dl = 1`` (0x144df2745) and ``test dl, dl`` /
  ``jne 0x144df2779`` (0x144df2763/0x144df2765) returns false.
* ``CalcVictoryCoinReward`` 0x144ded2b0 calls it at 0x144ded350
  (``call 0x144df26b0``), ``je 0x144ded3a1`` skips the
  ``max(0, Rule+0xf0 or 5) * GetExcessAlcohol(Fam)`` overkill term.

The candidate must therefore (a) feed a ``player_busted`` flag into
``evaluate_overkill`` and the victory-coin reward's ``byte_0x120``, and (b)
evaluate overkill AFTER computing the Cheer busted outcome.  The fixed tree
carries two focused tests in ``dg_gameplay_session_tests``.

This tool uses only the Python standard library (PE section mapping + byte
anchors + source checks + optional test-binary run) so it can be rerun on any
Windows agent with the original cache present:

    python tools/parity/fix12_agent30_overkill_gate_audit.py \
        --repo-root . --exe C:\\dgps4-cache\\original\\...Shipping.exe \
        --session-tests work\\build\\bin\\dg_gameplay_session_tests.exe
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

# (label, va, expected bytes) - byte anchors disassembled with capstone 5.0.7.
IS_FAM_OVERKILL_ANCHORS = [
    ("cmp byte [rdx+0x120],0", 0x144DF273C, "80ba2001000000"),
    ("je dl=0 path", 0x144DF2743, "7404"),
    ("mov dl,1 (busted)", 0x144DF2745, "B201"),
    ("test dl,dl", 0x144DF2763, "84D2"),
    ("jne false (0x144df2779)", 0x144DF2765, "7512"),
    ("margin default 10", 0x144DF271F, "B80A000000"),
]
CALC_VICTORY_ANCHORS = [
    ("call IsFamOverkill", 0x144DED350, "E85B530000"),
    ("je skip overkill term", 0x144DED357, "7448"),
    ("call GetExcessAlcohol", 0x144DED367, "E864D1FBFF"),
    ("bonus default 5", 0x144DED386, "B905000000"),
]


def pe_map(data: bytes):
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    coff = e_lfanew + 4
    nsec = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    sec = opt + opt_size
    sections = []
    for i in range(nsec):
        off = sec + i * 40
        vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", data, off + 8)
        sections.append((vaddr, max(vsize, rsize), roff, rsize))

    def rva_to_off(rva: int) -> int:
        for vaddr, span, roff, rsize in sections:
            if vaddr <= rva < vaddr + span:
                delta = rva - vaddr
                if delta >= rsize:
                    raise KeyError(f"rva 0x{rva:x} in uninitialized tail")
                return roff + delta
        raise KeyError(f"rva 0x{rva:x} not mapped")

    return image_base, rva_to_off


def check_exe(exe: Path) -> tuple[dict, list[str]]:
    errors: list[str] = []
    data = exe.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    out = {"exe": str(exe), "bytes": len(data), "sha256": sha}
    if sha != EXE_SHA256:
        errors.append(f"unexpected original exe sha256 {sha} (expected {EXE_SHA256})")
    image_base, rva_to_off = pe_map(data)
    if image_base != IMAGE_BASE:
        errors.append(f"unexpected image base 0x{image_base:x}")
    anchors = {}
    for func, table in (
        ("is_fam_overkill_0x144df26b0", IS_FAM_OVERKILL_ANCHORS),
        ("calc_victory_coin_reward_0x144ded2b0", CALC_VICTORY_ANCHORS),
    ):
        rows = []
        for label, va, expected in table:
            off = rva_to_off(va - image_base)
            actual = data[off:off + len(expected) // 2].hex()
            ok = actual == expected.lower()
            rows.append({"label": label, "va": f"0x{va:x}", "expected": expected.lower(),
                         "actual": actual, "ok": ok})
            if not ok:
                errors.append(f"{func} anchor {label} @ 0x{va:x}: expected {expected.lower()} got {actual}")
        anchors[func] = rows
    out["anchors"] = anchors
    return out, errors


def check_candidate(repo_root: Path) -> tuple[dict, list[str]]:
    errors: list[str] = []
    scoring = (repo_root / "src/gameplay/scoring.cpp").read_text(encoding="utf-8")
    session = (repo_root / "src/gameplay/main_game_session.cpp").read_text(encoding="utf-8")
    checks = {}

    def req(name: str, cond: bool, detail: str) -> None:
        checks[name] = {"ok": bool(cond), "detail": detail}
        if not cond:
            errors.append(f"candidate check failed: {name}: {detail}")

    req("scoring_overkill_status_byte_uses_player_busted",
        'JsonValue::make_number(player_busted ? 1.0 : 0.0)' in scoring,
        "evaluate_overkill status_obj byte_0x120 must come from player_busted")
    req("scoring_victory_coin_status_byte_uses_input",
        'JsonValue::make_number(input.player_busted ? 1.0 : 0.0)' in scoring,
        "evaluate_victory_coin_reward status_obj byte_0x120 must come from input.player_busted")
    req("scoring_no_hardcoded_zero_status_byte",
        'status_obj["byte_0x120"] = JsonValue::make_number(0.0);' not in scoring,
        "old hardcoded byte_0x120=0 must be gone")

    call_idx = session.find("const scoring::OverkillEvaluation overkill = scoring::evaluate_overkill(")
    req("session_cheer_evaluates_overkill", call_idx >= 0, "CheerState evaluate_overkill call present")
    if call_idx >= 0:
        before = session[max(0, call_idx - 3000):call_idx]
        busted_idx = before.rfind("const bool player_busted = is_bust_outcome(player_app.outcome);")
        req("session_cheer_computes_player_busted_before_overkill", busted_idx >= 0,
            "CheerState must compute player_busted before evaluate_overkill")
        call_tail = session[call_idx:call_idx + 320]
        req("session_cheer_passes_player_busted",
            "ctx.scoring_hooks,\n            player_busted)" in call_tail or
            "ctx.scoring_hooks, player_busted)" in call_tail or
            "player_busted);" in call_tail,
            "evaluate_overkill call passes player_busted")
    req("session_victory_coin_sets_input_player_busted",
        "input.player_busted = ctx.last_player_busted;" in session,
        "evaluate_session_victory_coin sets input.player_busted from ctx.last_player_busted")

    tests = (repo_root / "tests/gameplay/test_main_game_session_results.cpp").read_text(encoding="utf-8")
    req("tests_unit_present", "DG_TEST(fix12_agent30_overkill_player_busted_gate_unit)" in tests,
        "unit test for evaluate_overkill/VictoryCoinInput player_busted gate")
    req("tests_session_present",
        "DG_TEST(fix12_agent30_overkill_player_busted_gate_session_bustboth)" in tests,
        "session test for BustBoth suppression + safe-player control")
    return {"checks": checks}, errors


def run_session_tests(exe: Path) -> tuple[dict, list[str]]:
    errors: list[str] = []
    proc = subprocess.run([str(exe)], capture_output=True, text=True, timeout=600)
    lines = (proc.stdout or "") + (proc.stderr or "")
    summary = [ln for ln in lines.splitlines() if ln.startswith("Summary:")]
    out = {
        "exe": str(exe),
        "returncode": proc.returncode,
        "summary": summary[-1] if summary else "",
        "unit_test_ok": "[  OK  ] fix12_agent30_overkill_player_busted_gate_unit" in lines,
        "session_test_ok": "[  OK  ] fix12_agent30_overkill_player_busted_gate_session_bustboth" in lines,
    }
    if proc.returncode != 0:
        errors.append(f"session tests exited {proc.returncode}")
    if not out["unit_test_ok"]:
        errors.append("fix12_agent30_overkill_player_busted_gate_unit not OK")
    if not out["session_test_ok"]:
        errors.append("fix12_agent30_overkill_player_busted_gate_session_bustboth not OK")
    return out, errors


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--session-tests", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--skip-exe", action="store_true", help="skip original-exe anchors (source/test checks only)")
    args = ap.parse_args()

    errors: list[str] = []
    report: dict = {"tool": "fix12_agent30_overkill_gate_audit_v1"}
    if not args.skip_exe:
        exe = Path(args.exe)
        if not exe.is_file():
            print(f"ERROR: original exe not found: {exe}", file=sys.stderr)
            return 2
        exe_res, exe_err = check_exe(exe)
        report["original_exe"] = exe_res
        errors += exe_err
    cand_res, cand_err = check_candidate(Path(args.repo_root))
    report["candidate"] = cand_res
    errors += cand_err
    if args.session_tests:
        tests_exe = Path(args.session_tests)
        if not tests_exe.is_file():
            print(f"ERROR: session tests exe not found: {tests_exe}", file=sys.stderr)
            return 2
        test_res, test_err = run_session_tests(tests_exe)
        report["session_tests"] = test_res
        errors += test_err
    report["errors"] = errors
    report["verdict"] = "PASS" if not errors else "FAIL"
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8", newline="\n")
    exe_sha = report.get("original_exe", {}).get("sha256", "(skipped)")
    print(f"exe_sha256={exe_sha}")
    if "session_tests" in report:
        st = report["session_tests"]
        print(f"session_tests rc={st['returncode']} summary={st['summary']!r} unit_ok={st['unit_test_ok']} session_ok={st['session_test_ok']}")
    print(f"candidate_checks={sum(1 for c in report['candidate']['checks'].values() if c['ok'])}/{len(report['candidate']['checks'])} pass")
    print(f"verdict={report['verdict']}")
    for err in errors:
        print(f"  FAIL: {err}", file=sys.stderr)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
