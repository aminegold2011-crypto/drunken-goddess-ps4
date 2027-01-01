#!/usr/bin/env python3
"""fix12 helper agent-39: independent original-shipping-exe anchor verification.

Re-derives from the original PE bytes (read-only) the three claims relevant to
open fix12 integration findings:
  1. IsFamOverkill 0x144df26b0 tests live player DrinkerStatus byte[+0x120]
     and returns false when nonzero.
  2. CalcVictoryCoinReward 0x144ded2b0 calls IsFamOverkill at 0x144ded350 and
     skips the +OverkillCoinPerAlcohol*excess bonus branch when it returns 0.
  3. ResetProgressForNewGame 0x144e106f0 has early returns for the retry-restore
     branches before the rebuild, and 0x144e1075a writes [rdi+0x1b8]
     (subsystem-relative), not [save+0x1b8]. The Challenge tail 0x144e0ea8a
     writes [save+0x1b8]=1.

Stdlib + capstone/pefile only. Outputs compact deterministic JSON (instruction
anchors, not the original binary).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

import pefile
from capstone import CS_ARCH_X86, CS_MODE_64, Cs

EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_SIZE = 151393064
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
IS_FAM = 0x144DF26B0
CALC = 0x144DED2B0
RESET = 0x144E106F0
RESET_END = 0x144E11540
CHALLENGE = 0x144E0E970
CHALLENGE_END = 0x144E0EB40


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument(
        "--out",
        default=str(Path(__file__).with_name("original_exe_anchors.json")),
    )
    args = ap.parse_args()
    data = Path(args.exe).read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    if sha != EXPECTED_SHA256 or len(data) != EXPECTED_SIZE:
        raise SystemExit(f"bad original exe: sha256={sha} size={len(data)}")
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    text = next(s for s in pe.sections if s.Name.rstrip(b"\x00") == b".text")
    text_va = base + text.VirtualAddress
    text_data = text.get_data()
    md = Cs(CS_ARCH_X86, CS_MODE_64)

    def insns(start: int, end: int) -> list[dict]:
        off = start - text_va
        n = end - start
        out = []
        for ins in md.disasm(text_data[off : off + n], start):
            out.append(
                {
                    "va": f"0x{ins.address:x}",
                    "bytes": ins.bytes.hex(),
                    "mnemonic": ins.mnemonic,
                    "op_str": ins.op_str,
                }
            )
        return out

    def by_va(rows: list[dict]) -> dict[str, dict]:
        return {r["va"]: r for r in rows}

    def has(rows_by_va: dict[str, dict], va: int, mnemonic: str, op_str: str) -> bool:
        r = rows_by_va.get(f"0x{va:x}")
        return bool(r and r["mnemonic"] == mnemonic and r["op_str"] == op_str)

    is_fam_rows = insns(IS_FAM, 0x144DF2790)
    calc_rows = insns(CALC, 0x144DED3D0)
    reset_rows = insns(RESET, RESET_END)
    chall_rows = insns(CHALLENGE, CHALLENGE_END)
    is_fam = by_va(is_fam_rows)
    calc = by_va(calc_rows)
    reset = by_va(reset_rows)
    chall = by_va(chall_rows)

    # Direct E8 callers of IsFamOverkill.
    callers = []
    for i in range(len(text_data) - 5):
        if text_data[i] != 0xE8:
            continue
        va = text_va + i
        target = va + 5 + struct.unpack_from("<i", text_data, i + 1)[0]
        if target == IS_FAM:
            callers.append(f"0x{va:x}")

    checks: dict[str, bool] = {
        "is_fam_player_status_load": has(is_fam, 0x144DF2730, "mov", "rdx, qword ptr [rcx + 0x340]"),
        "is_fam_cmp_player_byte_0x120": has(is_fam, 0x144DF273C, "cmp", "byte ptr [rdx + 0x120], 0"),
        "is_fam_je_not_busted_path": has(is_fam, 0x144DF2743, "je", "0x144df2749"),
        "is_fam_mov_dl_1_when_busted": has(is_fam, 0x144DF2745, "mov", "dl, 1"),
        "is_fam_test_dl": has(is_fam, 0x144DF2763, "test", "dl, dl"),
        "is_fam_jne_return_false": has(is_fam, 0x144DF2765, "jne", "0x144df2779"),
        "is_fam_return_true_only_safe": has(is_fam, 0x144DF2767, "mov", "al, 1"),
        "is_fam_return_false_xor": has(is_fam, 0x144DF277E, "xor", "al, al"),
        "calc_calls_is_fam_overkill": has(calc, 0x144DED350, "call", "0x144df26b0"),
        "calc_overkill_caller_scan": "0x144ded350" in callers,
        "calc_test_al": has(calc, 0x144DED355, "test", "al, al"),
        "calc_je_skip_bonus": has(calc, 0x144DED357, "je", "0x144ded3a1"),
        "calc_call_get_excess_after_gate": has(calc, 0x144DED367, "call", "0x144daa4d0"),
        "calc_default_overkill_coin_per_alcohol_5": has(calc, 0x144DED386, "mov", "ecx, 5"),
        "reset_1075a_writes_subsystem_1b8": has(reset, 0x144E1075A, "mov", "byte ptr [rdi + 0x1b8], sil"),
        "reset_blocked_cmp_418": has(reset, 0x144E1072C, "cmp", "byte ptr [rdi + 0x418], sil"),
        "reset_blocked_cmp_419": has(reset, 0x144E10739, "cmp", "byte ptr [rdi + 0x419], sil"),
        "reset_pending_token_cmp": has(reset, 0x144E10746, "mov", "edx, dword ptr [rdi + 0x1b0]"),
        "reset_pending_token_ret_true": has(reset, 0x144E10773, "mov", "al, 1")
        and (("0x144e1077f" in reset) or any(r["mnemonic"].startswith("ret") for r in reset_rows if r["va"] == "0x144e1077e" or r["va"] == "0x144e1077f")),
        "reset_consumed_continue_mov_al_1": has(reset, 0x144E1082F, "mov", "al, 1"),
        "reset_restored_last_battle_jmp": has(reset, 0x144E10CA4, "jmp", "0x144e1082f"),
        "reset_blocked_return_false": has(reset, 0x144E1152D, "xor", "al, al"),
        "reset_rebuild_delete_old_save_call": has(reset, 0x144E11135, "call", "0x144e11540"),
        "challenge_tail_save_ptr_3d8": has(chall, 0x144E0EA78, "mov", "rax, qword ptr [rbx + 0x3d8]"),
        "challenge_tail_write_save_1b8_1": has(chall, 0x144E0EA8A, "mov", "byte ptr [rax + 0x1b8], cl"),
    }
    out = {
        "schema": "fix12.agent39.original_exe_anchors.v1",
        "source_exe": Path(args.exe).name,
        "source_sha256": sha,
        "source_size": len(data),
        "image_base": f"0x{base:x}",
        "text_va": f"0x{text_va:x}",
        "is_fam_overkill_va": f"0x{IS_FAM:x}",
        "calc_victory_coin_reward_va": f"0x{CALC:x}",
        "reset_progress_for_new_game_va": f"0x{RESET:x}",
        "direct_e8_callers_of_is_fam_overkill": callers,
        "checks": checks,
        "checks_passed": sum(checks.values()),
        "checks_total": len(checks),
        "verdict": "PASS" if all(checks.values()) else "FAIL",
        "anchor_instructions": {
            "is_fam": [r for r in is_fam_rows if 0x144DF2724 <= int(r["va"], 16) <= 0x144DF278A],
            "calc": [r for r in calc_rows if 0x144DED343 <= int(r["va"], 16) <= 0x144DED3A1],
            "reset_branch_anchors": [
                r
                for r in reset_rows
                if int(r["va"], 16)
                in {
                    0x144E10711,
                    0x144E10727,
                    0x144E1072C,
                    0x144E10739,
                    0x144E10746,
                    0x144E1075A,
                    0x144E10773,
                    0x144E1077F,
                    0x144E1082F,
                    0x144E10843,
                    0x144E10CA4,
                    0x144E11135,
                    0x144E1152D,
                }
            ],
            "challenge_tail": [r for r in chall_rows if 0x144E0EA50 <= int(r["va"], 16) <= 0x144E0EAA0],
        },
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"verdict={out['verdict']} {out['checks_passed']}/{out['checks_total']} "
        f"callers={len(callers)} {callers} out={out_path} "
        f"sha256={hashlib.sha256(out_path.read_bytes()).hexdigest()}"
    )
    return 0 if out["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
