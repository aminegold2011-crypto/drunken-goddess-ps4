#!/usr/bin/env python3
"""fix12 helper agent-49 audit: ResetProgressForNewGame 0x144e106f0 retry
branches vs the host MemoryProgressService baseline reset.

Bug audited (found in the a6 retry-save merge on agent-20/fix12 f6a226f7 and
carried into the fix12d shared WB_GameOver Retry handler):
  the shared handler called MemoryProgressService::reset_progress_for_new_game()
  unconditionally *before* applying the recovered RetrySaveState transition.
  In the original Shipping exe the UMG thunk 0x144d273e0 calls 0x144e106f0 once,
  and 0x144e106f0 early-returns for the retry-restore branches *before* the
  new-game rebuild at 0x144e10ca9 (DeleteOldSave 0x144e11540 at 0x144e11135 and
  the LP/level baseline recompute 0x144e10cb7..0x144e111ff):
    * Blocked          -> 0x144e1152d xor al,al; ret (no progress change)
    * PendingToken1b0  -> 0x144e10773 mov al,1 ... ret at 0x144e1077f
    * ConsumedContinue -> 0x144e1082f mov al,1 ... ret at 0x144e10843
    * RestoredLastBattle -> 0x144e10ca4 jmp 0x144e1082f (same early return)
  Only ClearedToNewGame reaches 0x144e10ca9..0x144e11528 (save deleted and
  recreated, so bHasWonAgainstFam [save+0x1b8] defaults false). The Challenge
  tail 0x144e0e970 does not return to the fall-through path either: it rebuilds
  the save and explicitly stores save+0x1b8 = 1 (0x144e0ea58 mov ecx,1;
  0x144e0ea78 mov rax,[rbx+0x3d8]; 0x144e0ea8a mov [rax+0x1b8],cl).

Second finding (a9 saved-progress bridge attribution):
  MarkFamWon 0x144e0d530 reads/writes save+0x1b8 via [rcx+0x3d8] (0x144e0d53a
  mov rbx,[rcx+0x3d8]; 0x144e0d5d2 cmp byte [rbx+0x1b8],0; 0x144e0d5e8 mov
  byte [rbx+0x1b8],1). Inside 0x144e106f0 the only +0x1b8 accesses are
  subsystem-relative ([rdi+0x1b8]) at 0x144e1075a / 0x144e107e0 / 0x144e1080c
  (previous-search marker, passed in bl to 0x144e05f80); 0x144e1075a is NOT
  save+0x1b8 and does not clear bHasWonAgainstFam. No instruction in
  0x144e106f0 writes save+0x1b8 on the retry-restore branches (the restore
  helpers 0x144e05f80 / 0x144e0d290 / 0x144e0e090 do not copy +0x1b8 either),
  so fam_won must be preserved there.

Stdlib only. Deterministic JSON (no paths, no timestamps).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.fix12-agent49-retry-branch-progress-audit/1"
TOOL = "tools/parity/fix12_agent49_retry_branch_progress_audit.py"
DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_SIZE = 151393064
EXPECTED_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000
RESET_VA = 0x144E106F0
RESET_END_VA = 0x144E1153A


class Image:
    def __init__(self, path: Path) -> None:
        self.data = path.read_bytes()
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.data, pe + 6)[0]
        opt_size = struct.unpack_from("<H", self.data, pe + 20)[0]
        sh = pe + 24 + opt_size
        self.sections = []
        for i in range(nsec):
            o = sh + i * 40
            name = self.data[o : o + 8].rstrip(b"\x00").decode("ascii", "replace")
            vsize, vaddr, rsize, raddr = struct.unpack_from("<IIII", self.data, o + 8)
            self.sections.append((name, vaddr, vsize, raddr, rsize))

    def foff(self, va: int) -> int:
        rva = va - IMAGE_BASE
        for _name, vaddr, vsize, raddr, rsize in self.sections:
            if vaddr <= rva < vaddr + max(vsize, rsize):
                return raddr + (rva - vaddr)
        raise ValueError(f"VA 0x{va:x} not mapped")

    def read(self, va: int, size: int) -> bytes:
        o = self.foff(va)
        return self.data[o : o + size]


def rel32_target(va: int, insn: bytes) -> int:
    # Near Jcc (0F 8x rel32) is 6 bytes; call/jmp rel32 is 5 bytes.
    if insn[0] == 0x0F and 0x80 <= insn[1] <= 0x8F:
        rel = struct.unpack_from("<i", insn, 2)[0]
        return va + 6 + rel
    rel = struct.unpack_from("<i", insn, 1)[0]
    return va + 5 + rel


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument(
        "--out",
        default="reports/evidence/fix12/agent-49/retry_branch_progress_audit.json",
    )
    ap.add_argument("--skip-exe", action="store_true")
    args = ap.parse_args()

    repo_root = Path(args.repo_root).resolve()
    checks: list[dict] = []
    errors: list[str] = []

    def check(cid: str, ok: bool, detail: str, **extra) -> None:
        item = {"id": cid, "pass": bool(ok), "detail": detail}
        item.update(extra)
        checks.append(item)
        if not ok:
            errors.append(f"{cid}: {detail}")

    exe_path = Path(args.exe)
    report: dict = {"schema": SCHEMA, "tool": TOOL}

    if not args.skip_exe:
        data = exe_path.read_bytes()
        size_ok = len(data) == EXPECTED_SIZE
        sha = hashlib.sha256(data).hexdigest()
        check("exe.size", size_ok, f"size {len(data)} == {EXPECTED_SIZE}", actual=len(data))
        check("exe.sha256", sha == EXPECTED_SHA256, "pinned original Shipping exe sha256",
              actual=sha)
        img = Image(exe_path)

        # --- UMG thunk WB_GameOver K[40] @1252: 0x144d273e0 calls 0x144e106f0.
        thunk = img.read(0x144D273E0, 0x2B)
        check("thunk.entry", thunk[:9] == bytes.fromhex("40 53 48 83 ec 20 48 8b 42"),
              "0x144d273e0 UMG thunk prologue")
        call = img.read(0x144D273FE, 5)
        check("thunk.call_reset", call[0] == 0xE8 and rel32_target(0x144D273FE, call) == RESET_VA,
              "0x144d273fe call rel32 -> ResetProgressForNewGame 0x144e106f0",
              target=f"0x{rel32_target(0x144D273FE, call):x}")

        # --- ResetProgressForNewGame 0x144e106f0 branch structure.
        anchors = [
            ("reset.demo_flag_call", 0x144E10708, "e8 73 ff 66 ff",
             "call 0x144480680 ShippingDemoFlag"),
            ("reset.challenge_cmp_3f0", 0x144E10711, "80 bf f0 03 00 00 01",
             "cmp byte [rdi+0x3f0],1"),
            ("reset.challenge_tail_jmp", 0x144E10727, "e9 44 e2 ff ff",
             "jmp 0x144e0e970 Challenge tail"),
            ("reset.blocked_cmp_418", 0x144E1072C, "40 38 b7 18 04 00 00",
             "cmp [rdi+0x418],sil -> Blocked"),
            ("reset.blocked_cmp_419", 0x144E10739, "40 38 b7 19 04 00 00",
             "cmp [rdi+0x419],sil -> Blocked"),
            ("reset.blocked_return_false", 0x144E1152D, "32 c0",
             "xor al,al (Blocked returns false before any rebuild)"),
            ("reset.pending_token_cmp", 0x144E10746, "8b 97 b0 01 00 00 85 d2",
             "mov edx,[rdi+0x1b0]; test edx,edx -> PendingToken1b0"),
            ("reset.pending_token_clear_sub_1b8", 0x144E1075A, "40 88 b7 b8 01 00 00",
             "mov byte [rdi+0x1b8],sil (SUBSYSTEM previous-search marker, not save+0x1b8)"),
            ("reset.pending_token_callback", 0x144E1076E, "e8 1d d9 ff ff",
             "call 0x144e0e090(this, old token)"),
            ("reset.pending_token_early_ret_true", 0x144E10773, "b0 01",
             "mov al,1 ... ret at 0x144e1077f (early return before 0x144e10ca9)"),
            ("reset.search_pending_cmp", 0x144E10788, "40 38 b7 b6 01 00 00",
             "cmp byte [rdi+0x1b6],sil -> ConsumedContinue"),
            ("reset.search_reads_sub_1b8", 0x144E107E0, "0f b6 9f b8 01 00 00",
             "movzx ebx, byte [rdi+0x1b8] (subsystem previous-search marker)"),
            ("reset.search_set_word_1b6", 0x144E107F5, "66 c7 87 b6 01 00 00 00 01",
             "mov word [rdi+0x1b6],0x100 (1b7=1)"),
            ("reset.search_clear_sub_1b8", 0x144E1080C, "40 88 b7 b8 01 00 00",
             "mov byte [rdi+0x1b8],sil (subsystem)"),
            ("reset.search_restore_call", 0x144E10813, "e8 68 57 ff ff",
             "call 0x144e05f80(this, pending_copy, bl)"),
            ("reset.search_early_ret_true", 0x144E1082F, "b0 01",
             "mov al,1 ... ret at 0x144e10843 (early return before 0x144e10ca9)"),
            ("reset.last_battle_cmp", 0x144E10852, "40 38 b7 b4 01 00 00",
             "cmp byte [rdi+0x1b4],sil -> RestoredLastBattle"),
            ("reset.last_battle_not_ca9", 0x144E10859, "0f 84 4a 04 00 00",
             "je 0x144e10ca9 only when +0x1b4==0 (fall-through to new-game rebuild)"),
            ("reset.last_battle_set_41c", 0x144E10C98, "c6 87 1c 04 00 00 01",
             "mov byte [rdi+0x41c],1"),
            ("reset.last_battle_tail_call", 0x144E10C9F, "e8 ec c5 ff ff",
             "call 0x144e0d290"),
            ("reset.last_battle_early_ret", 0x144E10CA4, "e9 86 fb ff ff",
             "jmp 0x144e1082f (early return true before 0x144e10ca9)"),
            ("reset.newgame_rebuild_start", 0x144E10CA9, "48 89 b7 c8 01 00 00",
             "mov [rdi+0x1c8],rsi = start of ClearedToNewGame rebuild"),
            ("reset.newgame_clear_word_1b5", 0x144E10D17, "66 89 b7 b5 01 00 00",
             "mov word [rdi+0x1b5],si"),
            ("reset.newgame_delete_old_save", 0x144E11135, "e8 06 04 00 00",
             "call 0x144e11540 DeleteOldSave"),
            ("reset.newgame_get_max_level", 0x144E11157, "e8 14 a5 ff ff",
             "call 0x144e0b670 GetMaxPlayerLevel"),
            ("reset.newgame_effective_xp", 0x144E111B5, "e8 b6 9b ff ff",
             "call 0x144e0ad70 GetEffectiveTotalXP"),
            ("reset.newgame_calc_level", 0x144E111C5, "e8 e6 6d ff ff",
             "call 0x144e07fb0 CalcLevelForXP"),
            ("reset.newgame_store_level", 0x144E111E9, "89 87 4c 02 00 00",
             "mov [rdi+0x24c],eax"),
            ("reset.newgame_get_row", 0x144E111EF, "e8 3c 9f ff ff",
             "call 0x144e0b130 GetLevelRow"),
            ("reset.newgame_apply_row", 0x144E111FF, "e8 4c 4c ff ff",
             "call 0x144e05e50 ApplyLevelRow (LP/MaxLP)"),
        ]
        for cid, va, hexbytes, detail in anchors:
            want = bytes.fromhex(hexbytes)
            got = img.read(va, len(want))
            check(cid, got == want, detail, va=f"0x{va:x}", bytes=got.hex(" "))

        # Rel32 call/jmp targets pinned inside 0x144e106f0.
        rel_checks = [
            ("reset.demo_flag_target", 0x144E10708, 0x144480680, "call ShippingDemoFlag"),
            ("reset.challenge_tail_target", 0x144E10727, 0x144E0E970, "jmp Challenge tail"),
            ("reset.pending_token_cb_target", 0x144E1076E, 0x144E0E090, "call token callback"),
            ("reset.search_restore_target", 0x144E10813, 0x144E05F80, "call pending-copy restore"),
            ("reset.je_newgame_target", 0x144E10859, 0x144E10CA9, "je new-game rebuild start"),
            ("reset.last_battle_tail_target", 0x144E10C9F, 0x144E0D290, "call last-battle tail"),
            ("reset.last_battle_early_ret_target", 0x144E10CA4, 0x144E1082F, "jmp early return"),
            ("reset.newgame_delete_save_target", 0x144E11135, 0x144E11540, "call DeleteOldSave"),
            ("reset.newgame_max_level_target", 0x144E11157, 0x144E0B670, "call GetMaxPlayerLevel"),
            ("reset.newgame_effective_xp_target", 0x144E111B5, 0x144E0AD70, "call GetEffectiveTotalXP"),
            ("reset.newgame_calc_level_target", 0x144E111C5, 0x144E07FB0, "call CalcLevelForXP"),
            ("reset.newgame_get_row_target", 0x144E111EF, 0x144E0B130, "call GetLevelRow"),
            ("reset.newgame_apply_row_target", 0x144E111FF, 0x144E05E50, "call ApplyLevelRow"),
        ]
        for cid, va, target, detail in rel_checks:
            insn = img.read(va, 6)
            tgt = rel32_target(va, insn)
            check(cid, tgt == target, detail, va=f"0x{va:x}", target=f"0x{tgt:x}")

        # Only subsystem+0x1b8 accesses exist inside 0x144e106f0 (displacement
        # pattern b8 01 00 00); none is a save-relative access.
        body = img.read(RESET_VA, RESET_END_VA - RESET_VA)
        disp = bytes.fromhex("b8 01 00 00")
        hits = []
        pos = 0
        while True:
            i = body.find(disp, pos)
            if i < 0:
                break
            # The disp32 b8 01 00 00 immediately follows its ModRM byte;
            # require mod=10 (disp32) and rm != 4 (not a SIB operand) so
            # opcode immediates that merely contain b8 01 00 00 are not
            # counted.
            modrm = body[i - 1] if i >= 1 else 0
            if (modrm & 0xC0) == 0x80 and (modrm & 7) != 4:
                hits.append(RESET_VA + i - 1)
            pos = i + 1
        # ModRM addresses of the three [rdi+0x1b8] accesses:
        #   0x144e1075a: 40 88 b7 ...  (mov [rdi+0x1b8],sil)
        #   0x144e107e0: 0f b6 9f ...  (movzx ebx,byte [rdi+0x1b8])
        #   0x144e1080c: 40 88 b7 ...  (mov [rdi+0x1b8],sil)
        expected = [0x144E1075C, 0x144E107E2, 0x144E1080E]
        check("reset.only_three_1b8_refs", hits == expected,
              "only +0x1b8 memory accesses in 0x144e106f0 are the three subsystem [rdi+0x1b8] reads/writes" +
              " (modrm addresses)",
              actual=[f"0x{h:x}" for h in hits], expected=[f"0x{h:x}" for h in expected])
        # All three encode rdi as base (modrm reg bits: b7 rm=7, 9f rm=7
        # with mod=10, so [rdi+disp32]).
        check("reset.no_save_1b8_access",
              img.read(0x144E1075B, 3)[1] == 0xB7
              and img.read(0x144E107E1, 3)[1] == 0x9F
              and img.read(0x144E1080D, 3)[1] == 0xB7,
              "[rdi+0x1b8] base register rdi at all three accesses; save+0x1b8 untouched")

        # --- Challenge tail 0x144e0e970 stores save+0x1b8 = 1.
        chk = [
            ("challenge.mov_ecx_1", 0x144E0EA58, "b9 01 00 00 00",
             "mov ecx,1"),
            ("challenge.save_ptr", 0x144E0EA78, "48 8b 83 d8 03 00 00",
             "mov rax,[rbx+0x3d8] (save)"),
            ("challenge.set_save_1b8", 0x144E0EA8A, "88 88 b8 01 00 00",
             "mov [rax+0x1b8],cl (bHasWonAgainstFam = 1)"),
        ]
        for cid, va, hexbytes, detail in chk:
            want = bytes.fromhex(hexbytes)
            got = img.read(va, len(want))
            check(cid, got == want, detail, va=f"0x{va:x}")

        # --- MarkFamWon 0x144e0d530 uses [save+0x1b8] via [rcx+0x3d8].
        mf = [
            ("markfamwon.load_save", 0x144E0D53A, "48 8b 99 d8 03 00 00",
             "mov rbx,[rcx+0x3d8]"),
            ("markfamwon.test_save_1b8", 0x144E0D5D2, "80 bb b8 01 00 00 00",
             "cmp byte [rbx+0x1b8],0"),
            ("markfamwon.set_save_1b8", 0x144E0D5E8, "c6 83 b8 01 00 00 01",
             "mov byte [rbx+0x1b8],1"),
        ]
        for cid, va, hexbytes, detail in mf:
            want = bytes.fromhex(hexbytes)
            got = img.read(va, len(want))
            check(cid, got == want, detail, va=f"0x{va:x}")

        # Restore helpers do not write save+0x1b8: 0x144e05f80 (ConsumedContinue),
        # 0x144e0d290 (RestoredLastBattle tail) have no +0x1b8 displacement.
        for name, start, end in [
            ("restore.05f80_no_save_1b8", 0x144E05F80, 0x144E062E0),
            ("restore.0d290_no_save_1b8", 0x144E0D290, 0x144E0D460),
        ]:
            blob = img.read(start, end - start)
            check(name, b"\xb8\x01\x00\x00" not in blob,
                  f"helper 0x{start:x}..0x{end:x} has no +0x1b8 access")

        # DeleteOldSave 0x144e11540 (called by the new-game rebuild at
        # 0x144e11135) never clears save+0x1b8 in place: it clears the search
        # sub-record save+0x280 (0x144e04bc0), clears the subsystem retry state
        # via 0x144e08ae0 and then drops the save pointer ([subsystem+0x3d8]=0).
        # fam_won resets on ClearedToNewGame only because the old save object is
        # discarded and the rebuilt save defaults false.
        del_anchors = [
            ("deletesave.load_save_ptr", 0x144E11557, "48 8b 89 d8 03 00 00",
             "mov rcx,[rcx+0x3d8] (save)"),
            ("deletesave.clear_subsystem_state", 0x144E115D2, "e8 09 75 ff ff",
             "call 0x144e08ae0 (clears subsystem +0x1b8 previous-search marker)"),
            ("deletesave.drop_save_ptr", 0x144E115D7, "48 89 bb d8 03 00 00",
             "mov [rbx+0x3d8],rdi (0) drops the old save object"),
        ]
        for cid, va, hexbytes, detail in del_anchors:
            want = bytes.fromhex(hexbytes)
            got = img.read(va, len(want))
            check(cid, got == want, detail, va=f"0x{va:x}")
        insn = img.read(0x144E115D2, 6)
        check("deletesave.clear_state_target",
              rel32_target(0x144E115D2, insn) == 0x144E08AE0,
              "0x144e115d2 call 0x144e08ae0")
        del_body = img.read(0x144E11540, 0x144E11618 - 0x144E11540)
        check("deletesave.no_save_1b8_clear", b"\xb8\x01\x00\x00" not in del_body,
              "DeleteOldSave body 0x144e11540..0x144e11618 has no +0x1b8 access")
        rebuild_drop = [
            ("rebuild.drop_save_1", 0x144E112AA, "4c 89 bf d8 03 00 00"),
            ("rebuild.drop_save_2", 0x144E11304, "4c 89 bf d8 03 00 00"),
        ]
        for cid, va, hexbytes in rebuild_drop:
            got = img.read(va, 7)
            check(cid, got == bytes.fromhex(hexbytes),
                  "ClearedToNewGame rebuild zeroes [rdi+0x3d8] before creating the fresh save",
                  va=f"0x{va:x}")

    # --- Source checks on the host port.
    session_cpp = (repo_root / "src/gameplay/main_game_session.cpp").read_text(encoding="utf-8")
    session_h = (repo_root / "src/gameplay/main_game_session.h").read_text(encoding="utf-8")

    check("source.apply_helper_present",
          "RetryStateApplication apply_retry_save_state(SessionContext& ctx)" in session_cpp,
          "retry state transition applied before choosing the progress rebuild")
    check("source.old_unconditional_call_removed",
          "project_retry_save_state(ctx, sm, trace_state);" not in session_cpp,
          "old unconditional baseline reset + project order removed")
    m = re.search(
        r"const RetryStateApplication retry_apply = apply_retry_save_state\(ctx\);\s*"
        r"const bool challenge_rebuilt\s*=\s*(.*?);\s*"
        r"const bool rebuild_progress\s*=\s*(.*?);\s*if \(rebuild_progress\) \{\s*"
        r"ctx\.progress->reset_progress_for_new_game\(\);\s*(.*?)\}\s*"
        r'ctx\.record\("reset_progress_for_new_game"',
        session_cpp,
        re.S,
    )
    check("source.rebuild_gate_found", m is not None,
          "handler gates reset_progress_for_new_game on rebuild_progress")
    if m is not None:
        ch_cond, cond, inside = (m.group(1).strip(), m.group(2).strip(),
                                 m.group(3))
        check("source.challenge_gate_requires_returned_true",
              "retry_apply.applied" in ch_cond
              and "RetryResetBranch::Challenge" in ch_cond
              and "retry_apply.returned_true" in ch_cond,
              "Challenge rebuild gate requires applied + branch==Challenge + returned_true"
              " (0x144e0e99f cmp +0x419 -> 0x144e0eb34 xor al,al; ret skips save rebuild)",
              actual=ch_cond)
        check("source.rebuild_only_newgame_or_challenge",
              "!retry_apply.applied" in cond
              and "RetryResetBranch::ClearedToNewGame" in cond
              and "challenge_rebuilt" in cond,
              "baseline rebuild only for unengaged, ClearedToNewGame, successful Challenge",
              actual=cond)
        check("source.challenge_marks_fam_won",
              "if (challenge_rebuilt)" in inside and "mark_fam_won()" in inside,
              "Challenge branch sets save+0x1b8=1 via mark_fam_won (0x144e0ea8a)")
    # Trace row order preserved: reset row before retry_reset_state row.
    i_reset = session_cpp.find('ctx.record("reset_progress_for_new_game", trace_state')
    i_retry = session_cpp.find('ctx.record("retry_reset_state", trace_state')
    check("source.trace_order_preserved",
          0 <= i_reset < i_retry,
          "reset_progress_for_new_game row recorded before retry_reset_state row")
    check("source.header_comment_corrected",
          "early\n    //     returns in 0x144e106f0" in session_h
          and "0x144e0ea8a" in session_h,
          "MemoryProgressService header documents retry-restore preservation + Challenge=1")

    result = {
        "pass": not errors,
        "errors": errors,
        "checks": checks,
        "summary": {"total": len(checks), "passed": len(checks) - len(errors),
                    "failed": len(errors)},
        "findings": {
            "original_branch_behavior": {
                "Blocked": "returns false at 0x144e1152d; progress/save untouched",
                "PendingToken1b0": "returns true at 0x144e10773..0x144e1077f; progress/save untouched",
                "ConsumedContinue": "returns true at 0x144e1082f..0x144e10843 after 0x144e05f80 restore; no new-game rebuild",
                "RestoredLastBattle": "jmp 0x144e1082f at 0x144e10ca4; no new-game rebuild",
                "Challenge": "0x144e0e970 rebuild; 0x144e0ea8a sets save+0x1b8=1 (fam_won true)",
                "ClearedToNewGame": "0x144e10ca9..0x144e11528 DeleteOldSave 0x144e11540 + LP/level recompute; fresh save fam_won false",
            },
            "port_defect_fixed": "unconditional MemoryProgressService::reset_progress_for_new_game() wiped fam_won/run_alcohol/baseline on early-return retry branches and on Challenge",
            "challenge_rejected_guard": "0x144e0e99f cmp +0x419 / jne 0x144e0eb34 xor al,al; ret -> no save rebuild, fam_won preserved; port gates the Challenge rebuild on returned_true",
            "fam_won_reset_mechanism": "ClearedToNewGame resets bHasWonAgainstFam only by discarding the old save: DeleteOldSave 0x144e11540 drops [subsystem+0x3d8] (0x144e115d7) after clearing subsystem state 0x144e08ae0; the freshly built save defaults +0x1b8=0. No instruction writes save+0x1b8=0 in place.",
            "a9_sub_1b8_attribution": "0x144e1075a clears subsystem+0x1b8 (previous-search marker, passed in bl to 0x144e05f80), not save+0x1b8 (bHasWonAgainstFam). The a9 audit's reset_clear_0x1b8_va=0x144e1075a claim is misattributed.",
        },
    }
    report.update(result)

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = repo_root / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for item in checks:
        print(("PASS " if item["pass"] else "FAIL ") + item["id"] + ": " + item["detail"])
    print(f"{result['summary']['passed']}/{result['summary']['total']} checks passed")
    print("wrote:", out_path)
    print("VERDICT:", "PASS" if result["pass"] else "FAIL")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
