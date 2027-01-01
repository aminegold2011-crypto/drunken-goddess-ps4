#!/usr/bin/env python3
"""p16 agent-15 static provenance probe for C12/U20 param3 and C09 seed order.

Reads the original shipping executable directly from C:\\dgps4-cache (never committed),
pins its size/SHA-256, and verifies only static facts that were established from the
recovered disassembly:

  * C12/U20: the DrawSearchAssignments param3 (mode bool) static caller chain
    Draw <- Build <- {reflection wrapper BuildSearchAssignments, helper 0x144e2e4e0}
    <- {reflection wrapper HandleSearchStarted, state fn 0x144e175b0}
    <- {ActivateInteractPointsByLose, ActivateInteractPointsByWin} thunks,
    including literal dl=0 (Lose) and dl=1 (Win) call sites.
  * C09: startup seed init 0x144468744..0x144468885 (FixedSeed branch seeds both
    CRT rand and float stream with r15d=0; non-fixed branch seeds from two QPC
    low dwords), the two and only two static srand() call sites, the rand() call
    in BuildSearchAssignments, and the two rand() calls in 0x144e16ae0.

Static facts only. Process-wide rand() call order before the first
BuildSearchAssignments call remains runtime-unproven and is recorded as a note,
never as a pass. Python 3 stdlib only. Exit 0 pass, 1 fail, 2 missing exe.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p16.agent15.search_provenance.v1"
GENERATOR = "tools/rev/p16_agent15_search_provenance_probe.py"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

TEXT_VA = 0x140001000
TEXT_SIZE = 0x68EFBAC
RDATA_VA = 0x1468F1000

# (id, va, expected_hex, note) -- expected bytes copied from recovered disassembly,
# never computed from the file under test.
BYTE_CHECKS = [
    # ---- C12/U20: BuildSearchAssignments + DrawSearchAssignments ----
    ("build_entry", 0x144E2A3F0, "488bc45741544883ec7848895810", "BuildSearchAssignments 0x144e2a3f0 entry"),
    ("build_param3_capture", 0x144E2A405, "410fb6d8", "movzx ebx,r8b captures param3 bool at entry"),
    ("build_rand_call", 0x144E2A418, "ff150a8aac01", "call qword [rip+0x1ac8a0a] -> rand IAT 0x1468f2e28"),
    ("build_draw_outptr", 0x144E2A41E, "4c8d8c2490000000", "lea r9,[rsp+0x90] seed pair out pointer"),
    ("build_param3_forward", 0x144E2A426, "440fb6c3", "movzx r8d,bl forwards param3 to Draw"),
    ("build_seed_store_a", 0x144E2A42D, "89842490000000", "mov [rsp+0x90],eax first seed dword"),
    ("build_seed_store_b", 0x144E2A437, "89842494000000", "mov [rsp+0x94],eax second seed dword"),
    ("build_draw_call", 0x144E2A43E, "e83d1c0000", "call 0x144e2c080 DrawSearchAssignments"),
    ("draw_entry", 0x144E2C080, "4055535657415441564157488dac2470", "DrawSearchAssignments 0x144e2c080 entry"),
    ("draw_param3_capture", 0x144E2C0B2, "410fb6f8", "movzx edi,r8b captures param3 mode bool"),
    ("draw_param3_spill", 0x144E2C0C0, "4488442430", "mov byte [rsp+0x30],r8b spills param3 mode bool"),
    ("draw_param3_use1", 0x144E2C2B8, "0fb67c2430", "movzx edi,byte [rsp+0x30] mode use in first pass"),
    ("draw_param3_use2", 0x144E2C548, "0fb67c2430", "movzx edi,byte [rsp+0x30] mode use in second pass"),
    ("draw_lcg_imul", 0x144E2C9A8, "695f043584b30b81c36b6319", "imul/add CRT LCG evolution (0x0bb38435/0x3619636b)"),
    # ---- reflection wrappers ----
    ("build_wrapper_entry", 0x144D1C7E0, "48895c240848896c24184889742420574883ec30", "registered BuildSearchAssignments wrapper 0x144d1c7e0 entry"),
    ("build_wrapper_argread_call", 0x144D1C838, "e8438d7bfc", "call 0x1414d5580 reads reflection dword arg into [rsp+0x48]"),
    ("build_wrapper_cmp_arg", 0x144D1C852, "396c2448", "cmp dword [rsp+0x48],ebp (ebp=0)"),
    ("build_wrapper_setne", 0x144D1C85D, "410f95c0", "setne r8b -> param3 = (arg != 0)"),
    ("build_wrapper_call_build", 0x144D1C861, "e88adb1000", "call 0x144e2a3f0 BuildSearchAssignments"),
    ("handle_wrapper_entry", 0x144D22860, "48895c24084889742418574883ec20", "registered HandleSearchStarted wrapper 0x144d22860 entry"),
    ("handle_wrapper_cmp_arg", 0x144D228C6, "837c243800", "cmp dword [rsp+0x38],0"),
    ("handle_wrapper_setne", 0x144D228CF, "0f95c2", "setne dl -> param3 = (arg != 0)"),
    ("handle_wrapper_call_helper", 0x144D228D2, "e809bc1000", "call 0x144e2e4e0"),
    # ---- internal helper 0x144e2e4e0 ----
    ("helper_spill_dl", 0x144E2E4E3, "885010", "mov [rax+0x10],dl saves param3 (reloads at [rsp+0xa8])"),
    ("helper_movzx_edi", 0x144E2E50D, "0fb6fa", "movzx edi,dl"),
    ("helper_gate_test", 0x144E2E567, "4084ff", "test dil,dil"),
    ("helper_gate_je", 0x144E2E56A, "0f847a010000", "je 0x144e2e6ea skips internal scan when param3==0"),
    ("helper_reload_saved", 0x144E2E6D8, "0fb6bc24a8000000", "movzx edi,byte [rsp+0xa8] reloads saved param3"),
    ("helper_forward_r8d", 0x144E2E756, "440fb6c7", "movzx r8d,dil forwards param3 to Build"),
    ("helper_call_build", 0x144E2E762, "e889bcffff", "call 0x144e2a3f0 BuildSearchAssignments"),
    # ---- state fn 0x144e175b0 ----
    ("state_entry", 0x144E175B0, "48895c240848896c2410488974241848897c242041564883ec30", "0x144e175b0 entry"),
    ("state_capture_dl", 0x144E175CA, "0fb6f2", "movzx esi,dl captures param3"),
    ("state_forward_dl", 0x144E176C8, "400fb6d6", "movzx edx,sil forwards param3 to helper"),
    ("state_call_helper", 0x144E176CF, "e80c6e0100", "call 0x144e2e4e0"),
    # ---- ActivateInteractPointsByLose path 0x144e15ce0 (dl=0) ----
    ("lose_call_init", 0x144E15FB8, "e863070000", "call 0x144e16720"),
    ("lose_xor_edx_a", 0x144E15FBD, "33d2", "xor edx,edx -> dl=0 for 0x144e16ae0"),
    ("lose_call_scan", 0x144E15FC2, "e8190b0000", "call 0x144e16ae0 with dl=0"),
    ("lose_lea_r8", 0x144E15FC7, "4c8d4520", "lea r8,[rbp+0x20]"),
    ("lose_xor_edx_b", 0x144E15FCB, "33d2", "xor edx,edx -> dl=0 for 0x144e175b0"),
    ("lose_call_state", 0x144E15FD0, "e8db150000", "call 0x144e175b0 with dl=0"),
    # ---- ActivateInteractPointsByWin path 0x144e16190 (dl=1) ----
    ("win_mov_dl_a", 0x144E1649E, "b201", "mov dl,1 for 0x144e16ae0"),
    ("win_call_scan", 0x144E164A3, "e838060000", "call 0x144e16ae0 with dl=1"),
    ("win_lea_r8", 0x144E164A8, "4c8d4520", "lea r8,[rbp+0x20]"),
    ("win_mov_dl_b", 0x144E164AC, "b201", "mov dl,1 for 0x144e175b0"),
    ("win_call_state", 0x144E164B1, "e8fa100000", "call 0x144e175b0 with dl=1"),
    # ---- thunks referenced by native function table (no .pdata entry) ----
    ("thunk_lose_head", 0x144D1AF70, "488b42204533c04885c0410f95c04c03c04c894220", "ActivateInteractPointsByLose thunk: advances [rdx+0x20] slot"),
    ("thunk_lose_jmp", 0x144D1AF85, "e956ad0f00", "jmp 0x144e15ce0"),
    ("thunk_win_head", 0x144D1AF90, "488b42204533c04885c0410f95c04c03c04c894220", "ActivateInteractPointsByWin thunk: advances [rdx+0x20] slot"),
    ("thunk_win_jmp", 0x144D1AFA5, "e9e6b10f00", "jmp 0x144e16190"),
    # ---- two rand() calls inside 0x144e16ae0 ----
    ("scan_rand_1", 0x144E1702E, "ff15f4bdad01", "call qword [rip+0x1adbdf4] -> rand IAT"),
    ("scan_rand_2", 0x144E172EB, "ff1537bbad01", "call qword [rip+0x1adbb37] -> rand IAT"),
    # ---- C09 startup seed init 0x1444679b0 (segment 0x144468744..0x144468885) ----
    ("seed_init_entry", 0x1444679B0, "4055535741544155488dac24", "seed init 0x1444679b0 entry"),
    ("seed_r15_zero_a", 0x14446813F, "4533ff", "xor r15d,r15d"),
    ("seed_r15_zero_b", 0x14446869A, "4533ff", "xor r15d,r15d"),
    ("seed_r14d_1", 0x144468744, "41be01000000", "mov r14d,1"),
    ("seed_global_b9_init0", 0x14446874A, "c60568b93a0400", "mov byte [rip+0x43ab968],0 -> 0x1488140b9"),
    ("seed_flag_deterministic_call", 0x144468760, "e85bb1e6fc", "call 0x1412d38c0 flag query (Deterministic)"),
    ("seed_flag_fixedstep_call", 0x14446877B, "e840b1e6fc", "call 0x1412d38c0 flag query (UseFixedTimeStep)"),
    ("seed_branch_deterministic", 0x144468821, "4084ff7543", "test dil,dil; jne 0x144468869 fixed path"),
    ("seed_cmp_global_b9", 0x144468826, "40383d8cb83a04", "cmp byte [rip+0x43ab88c],dil -> 0x1488140b9 (dil=0 here)"),
    ("seed_branch_global_b9", 0x14446882D, "753a", "jne 0x144468869 fixed path"),
    ("seed_fixedseed_query", 0x144468837, "488d155ab40e03", "lea rdx,[rip+0x30eb45a] -> wide FixedSeed"),
    ("seed_fixedseed_call", 0x14446883E, "e87db0e6fc", "call 0x1412d38c0 FixedSeed flag query"),
    ("seed_branch_fixedseed", 0x144468843, "84c07522", "test al,al; jne 0x144468869 fixed path"),
    ("seed_nonfixed_mov_b8_0", 0x14446884B, "880567b83a04", "mov byte [rip+0x43ab867],al (al=0) -> 0x1488140b8"),
    ("seed_qpc_call_1", 0x144468851, "ff15e9924802", "call qword [rip+0x24892e9] -> QPC IAT 0x1468f1b40"),
    ("seed_qpc_call_2", 0x14446885E, "ff15dc924802", "call qword [rip+0x24892dc] -> QPC IAT 0x1468f1b40"),
    ("seed_nonfixed_jmp", 0x144468867, "eb0d", "jmp 0x144468876"),
    ("seed_fixed_mov_b8_1", 0x144468869, "c60548b83a0401", "mov byte [rip+0x43ab848],1 -> 0x1488140b8"),
    ("seed_fixed_mov_ebx_r15d", 0x144468870, "418bdf", "mov ebx,r15d"),
    ("seed_fixed_mov_edi_r15d", 0x144468873, "418bff", "mov edi,r15d"),
    ("seed_mov_ecx_ebx", 0x144468876, "8bcb", "mov ecx,ebx"),
    ("seed_srand_call", 0x144468878, "ff15c2a54802", "call qword [rip+0x248a5c2] -> srand IAT 0x1468f2e40"),
    ("seed_mov_ecx_edi", 0x14446887E, "8bcf", "mov ecx,edi"),
    ("seed_float_stream_call", 0x144468880, "e83bb8d3fc", "call 0x1411a40c0 float seed stream"),
    # ---- GuardedRun 0x14132d4e0 (second srand site) ----
    ("guarded_entry", 0x14132D4E0, "48894c2408534883ec30488bd9", "GuardedRun 0x14132d4e0 entry"),
    ("guarded_gate_cmp", 0x14132D516, "803d9b6b4e0700", "cmp byte [rip+0x74e6b9b],0 -> 0x1488140b8"),
    ("guarded_gate_jne", 0x14132D51D, "7515", "jne 0x14132d534 skips QPC+srand when fixed-seed byte != 0"),
    ("guarded_qpc_call", 0x14132D524, "ff1516465c05", "call qword [rip+0x55c4616] -> QPC IAT"),
    ("guarded_mov_ecx_low", 0x14132D52A, "8b4c2448", "mov ecx,[rsp+0x48] QPC low dword"),
    ("guarded_srand_call", 0x14132D52E, "ff150c595c05", "call qword [rip+0x55c590c] -> srand IAT"),
    ("guarded_getcmdline_call", 0x14132D534, "ff1596455c05", "call qword [rip+0x55c4596] -> GetCommandLineW IAT"),
    ("guarded_jmp_thunk", 0x14132BC24, "e9b7180000", "jmp 0x14132d4e0"),
]

# (id, site, opcode "e8"|"e9", expected_target, note)
REL32_CHECKS = [
    ("rel_build_to_draw", 0x144E2A43E, "e8", 0x144E2C080, "BuildSearchAssignments calls DrawSearchAssignments"),
    ("rel_build_wrapper_argread", 0x144D1C838, "e8", 0x1414D5580, "reflection arg dword read into [rsp+0x48]"),
    ("rel_build_wrapper_to_build", 0x144D1C861, "e8", 0x144E2A3F0, "BuildSearchAssignments wrapper calls Build"),
    ("rel_handle_wrapper_to_helper", 0x144D228D2, "e8", 0x144E2E4E0, "HandleSearchStarted wrapper calls helper"),
    ("rel_helper_to_build", 0x144E2E762, "e8", 0x144E2A3F0, "helper 0x144e2e4e0 calls Build"),
    ("rel_state_to_helper", 0x144E176CF, "e8", 0x144E2E4E0, "state fn 0x144e175b0 calls helper"),
    ("rel_lose_to_init", 0x144E15FB8, "e8", 0x144E16720, "Lose path calls init fn"),
    ("rel_lose_to_scan", 0x144E15FC2, "e8", 0x144E16AE0, "Lose path calls 0x144e16ae0 (dl=0)"),
    ("rel_lose_to_state", 0x144E15FD0, "e8", 0x144E175B0, "Lose path calls 0x144e175b0 (dl=0)"),
    ("rel_win_to_init", 0x144E16468, "e8", 0x144E16720, "Win path calls init fn"),
    ("rel_win_to_scan", 0x144E164A3, "e8", 0x144E16AE0, "Win path calls 0x144e16ae0 (dl=1)"),
    ("rel_win_to_state", 0x144E164B1, "e8", 0x144E175B0, "Win path calls 0x144e175b0 (dl=1)"),
    ("rel_thunk_lose_jmp", 0x144D1AF85, "e9", 0x144E15CE0, "ByLose thunk jumps to 0x144e15ce0"),
    ("rel_thunk_win_jmp", 0x144D1AFA5, "e9", 0x144E16190, "ByWin thunk jumps to 0x144e16190"),
    ("rel_seed_init_caller", 0x1444637E2, "e8", 0x1444679B0, "FEngineLoop startup calls seed init"),
    ("rel_seed_init_float_stream", 0x144468880, "e8", 0x1411A40C0, "seed init calls float seed stream"),
    ("rel_guarded_jmp", 0x14132BC24, "e9", 0x14132D4E0, "thunk jump to GuardedRun"),
]

# (id, site, opcode_prefix_hex, expected_iat_slot, note)
RIP_INDIRECT_CHECKS = [
    ("ind_build_rand", 0x144E2A418, "ff15", 0x1468F2E28, "BuildSearchAssignments rand() call"),
    ("ind_scan_rand_1", 0x144E1702E, "ff15", 0x1468F2E28, "0x144e16ae0 rand() call #1"),
    ("ind_scan_rand_2", 0x144E172EB, "ff15", 0x1468F2E28, "0x144e16ae0 rand() call #2"),
    ("ind_seed_qpc_1", 0x144468851, "ff15", 0x1468F1B40, "seed init QueryPerformanceCounter #1"),
    ("ind_seed_qpc_2", 0x14446885E, "ff15", 0x1468F1B40, "seed init QueryPerformanceCounter #2"),
    ("ind_seed_srand", 0x144468878, "ff15", 0x1468F2E40, "seed init srand"),
    ("ind_guarded_qpc", 0x14132D524, "ff15", 0x1468F1B40, "GuardedRun QueryPerformanceCounter"),
    ("ind_guarded_srand", 0x14132D52E, "ff15", 0x1468F2E40, "GuardedRun srand"),
    ("ind_guarded_getcmdline", 0x14132D534, "ff15", 0x1468F1AD0, "GuardedRun GetCommandLineW"),
]

# (id, site, insn_len, disp_offset, expected_target_va, note)
RIP_MEM_CHECKS = [
    ("mem_deterministic_str", 0x144468759, 7, 3, 0x147553C50, "lea rdx -> wide Deterministic"),
    ("mem_fixedstep_str", 0x144468774, 7, 3, 0x147553C70, "lea rdx -> wide UseFixedTimeStep"),
    ("mem_fixedseed_str", 0x144468837, 7, 3, 0x147553C98, "lea rdx -> wide FixedSeed"),
    ("mem_global_b9_init", 0x14446874A, 7, 2, 0x1488140B9, "mov byte [0x1488140b9],0"),
    ("mem_global_b9_cmp", 0x144468826, 7, 3, 0x1488140B9, "cmp byte [0x1488140b9],dil (dil=0)"),
    ("mem_global_b8_nonfixed", 0x14446884B, 6, 2, 0x1488140B8, "mov byte [0x1488140b8],0 non-fixed"),
    ("mem_global_b8_fixed", 0x144468869, 7, 2, 0x1488140B8, "mov byte [0x1488140b8],1 fixed"),
    ("mem_guarded_gate", 0x14132D516, 7, 2, 0x1488140B8, "cmp byte [0x1488140b8],0 (same fixed-seed state byte written by seed init)"),
]

# (slot_va, expected_dll, expected_import_name)
IMPORT_SLOT_CHECKS = [
    (0x1468F2E28, "api-ms-win-crt-utility-l1-1-0.dll", "rand"),
    (0x1468F2E40, "api-ms-win-crt-utility-l1-1-0.dll", "srand"),
    (0x1468F1B40, "KERNEL32.dll", "QueryPerformanceCounter"),
    (0x1468F1AD0, "KERNEL32.dll", "GetCommandLineW"),
]

# (id, entry_va, expected_name, expected_fn, note)
TABLE_CHECKS = [
    ("table_AcquireSoul", 0x147921240, "AcquireSoul", 0x144D1AD20, "native function table entry"),
    ("table_BuildSearchAssignments", 0x147921250, "BuildSearchAssignments", 0x144D1C7E0, "native function table entry"),
    ("table_CanAcquireSoul", 0x147921260, "CanAcquireSoul", 0x144D1CAD0, "native function table entry"),
    ("table_HandleSearchStarted", 0x147921400, "HandleSearchStarted", 0x144D22860, "native function table entry"),
    ("table_ActivateInteractPoints", 0x14791B300, "ActivateInteractPoints", 0x144D1ADE0, "native function table entry"),
    ("table_ActivateInteractPointsByLose", 0x14791B310, "ActivateInteractPointsByLose", 0x144D1AF70, "native function table entry"),
    ("table_ActivateInteractPointsByWin", 0x14791B320, "ActivateInteractPointsByWin", 0x144D1AF90, "native function table entry"),
]

ASCII_STRINGS = [
    ("str_context", 0x147553900, "FEngineLoop::PreInitPreStartupScreen", "caller context string for seed init"),
]

UTF16_STRINGS = [
    ("wstr_Deterministic", 0x147553C50, "Deterministic", "startup flag name"),
    ("wstr_UseFixedTimeStep", 0x147553C70, "UseFixedTimeStep", "startup flag name"),
    ("wstr_FixedSeed", 0x147553C98, "FixedSeed", "startup flag name"),
]

# Direct rel32 call/jmp caller sets: (id, target, [(kind, site), ...]) sorted by site.
CALLER_TARGETS = [
    ("callers_DrawSearchAssignments", 0x144E2C080, [("call", 0x144E2A43E)]),
    ("callers_BuildSearchAssignments", 0x144E2A3F0, [("call", 0x144D1C861), ("call", 0x144E2E762)]),
    ("callers_helper_0x144e2e4e0", 0x144E2E4E0, [("call", 0x144D228D2), ("call", 0x144E176CF)]),
    ("callers_state_0x144e175b0", 0x144E175B0, [("call", 0x144E15FD0), ("call", 0x144E164B1)]),
    ("callers_lose_0x144e15ce0", 0x144E15CE0, [("jmp", 0x144D1AF85)]),
    ("callers_win_0x144e16190", 0x144E16190, [("jmp", 0x144D1AFA5)]),
    ("callers_scan_0x144e16ae0", 0x144E16AE0, [("call", 0x144E15FC2), ("call", 0x144E164A3)]),
    ("callers_seed_init_0x1444679b0", 0x1444679B0, [("call", 0x1444637E2)]),
    ("callers_guarded_0x14132d4e0", 0x14132D4E0, [("jmp", 0x14132BC24)]),
]

NOTES = [
    "C12/U20 static chain (all rel32/indirect edges asserted in checks): "
    "DrawSearchAssignments 0x144e2c080 <- BuildSearchAssignments 0x144e2a3f0 (param3 r8b forwarded unchanged) "
    "<- {registered BuildSearchAssignments wrapper 0x144d1c7e0 passes arg != 0; helper 0x144e2e4e0 forwards dl} "
    "<- {registered HandleSearchStarted wrapper 0x144d22860 passes arg != 0; state fn 0x144e175b0 forwards dl} "
    "<- {thunk 0x144d1af70 ActivateInteractPointsByLose -> 0x144e15ce0 passes dl=0; "
    "thunk 0x144d1af90 ActivateInteractPointsByWin -> 0x144e16190 passes dl=1}.",
    "C12/U20 remains a static provenance result, not a runtime trace: a libc rand() value at 0x144e2a418 "
    "still determines the seed pair, and how often the wrappers are invoked per search-start event is not "
    "measured here.",
    "C09 static result: in 0x1444679b0 seed init, the fixed branch at 0x144468869 moves ebx=edi=r15d "
    "(r15d zeroed at 0x14446813f and 0x14446869a; capstone register-write scan in exploratory tooling found "
    "no other r15/r15d write before 0x144468870), then calls srand(ecx) at 0x144468878 and float stream "
    "0x1411a40c0(ecx) at 0x144468880 -> both seeded with 0. Fixed path condition: Deterministic flag true "
    "(0x144468821), or global byte 0x1488140b9 != 0 (0x144468826, byte initialized 0 at 0x14446874a; no "
    "static writer to 0x1488140b9 was located), or FixedSeed flag true (0x144468843). The non-fixed path "
    "seeds ebx and edi from the low dwords of two QueryPerformanceCounter readings (0x144468851/0x14446885e).",
    "C09 static result: the process has exactly two static srand call sites (ff 15 -> srand IAT 0x1468f2e40): "
    "seed init 0x144468878 and GuardedRun 0x14132d52e. GuardedRun calls QPC+srand only when byte "
    "0x1488140b8 == 0 (cmp at 0x14132d516) — the same fixed-seed state byte that seed init writes 0 "
    "(0x14446884b) or 1 (0x144468869). If GuardedRun executes after seed init in fixed-seed mode its own "
    "srand is skipped; the static execution order between GuardedRun and seed init 0x1444679b0 was not "
    "established (GuardedRun direct caller is only the jmp thunk at 0x14132bc24; its callers were not traced).",
    "C09 static result: rand IAT 0x1468f2e28 has 251 unique direct call sites (171 at VA >= 0x144000000), "
    "including BuildSearchAssignments 0x144e2a418 and two calls inside 0x144e16ae0 "
    "(0x144e1702e, 0x144e172eb; 0x144e16ae0 is called at 0x144e15fc2 with dl=0 and 0x144e164a3 with dl=1). "
    "The exact process-wide rand() call sequence between startup and the first BuildSearchAssignments "
    "call is NOT proven statically; a runtime trace is required (next probe: instrument rand/srand IAT "
    "hits and 0x144e2a418/0x144e2c080 during a scripted new-game -> first search-start flow).",
    "Scans cover direct rel32 e8/e9 edges in .text and ff 15 indirect calls through the rand/srand IAT slots; "
    "indirect/virtual dispatch and calls from other sections are out of scope.",
]


class PEImage:
    def __init__(self, raw: bytes):
        self.raw = raw
        if raw[:2] != b"MZ":
            raise ValueError("not a PE (missing MZ)")
        pe_off = struct.unpack_from("<I", raw, 0x3C)[0]
        if raw[pe_off : pe_off + 4] != b"PE\0\0":
            raise ValueError("bad PE signature")
        coff = pe_off + 4
        self.nsec = struct.unpack_from("<H", raw, coff + 2)[0]
        opt_size = struct.unpack_from("<H", raw, coff + 16)[0]
        opt = coff + 20
        if struct.unpack_from("<H", raw, opt)[0] != 0x20B:
            raise ValueError("not PE32+")
        self.image_base = struct.unpack_from("<Q", raw, opt + 24)[0]
        self.opt = opt
        self.opt_size = opt_size
        self.sec_off = opt + opt_size
        self.sections = []
        for i in range(self.nsec):
            off = self.sec_off + i * 40
            name = raw[off : off + 8].rstrip(b"\0").decode("latin1")
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", raw, off + 8)
            self.sections.append(
                {"name": name, "vaddr": vaddr, "vsize": vsize, "rawsize": rawsize, "rawptr": rawptr}
            )
        ndir = struct.unpack_from("<I", raw, opt + 108)[0]
        self.data_dirs = []
        for i in range(min(ndir, 16)):
            rva, size = struct.unpack_from("<II", raw, opt + 112 + i * 8)
            self.data_dirs.append((rva, size))
        self.imports = self._parse_imports()

    def sec(self, name: str) -> dict:
        for s in self.sections:
            if s["name"] == name:
                return s
        raise KeyError(name)

    def va_to_off(self, va: int) -> int | None:
        rva = va - self.image_base
        for s in self.sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["rawsize"]):
                delta = rva - s["vaddr"]
                if delta >= s["rawsize"]:
                    return None
                return s["rawptr"] + delta
        return None

    def read_va(self, va: int, length: int) -> bytes | None:
        off = self.va_to_off(va)
        if off is None:
            return None
        blob = self.raw[off : off + length]
        return blob if len(blob) == length else None

    def read_cstr(self, va: int, maxlen: int = 256) -> str | None:
        off = self.va_to_off(va)
        if off is None:
            return None
        end = self.raw.find(b"\0", off, off + maxlen)
        if end < 0:
            return None
        return self.raw[off:end].decode("latin1")

    def read_wstr(self, va: int, maxlen: int = 256) -> str | None:
        off = self.va_to_off(va)
        if off is None:
            return None
        out = []
        for i in range(maxlen):
            b = self.raw[off + i * 2 : off + i * 2 + 2]
            if len(b) < 2:
                return None
            c = struct.unpack("<H", b)[0]
            if c == 0:
                return "".join(out)
            out.append(chr(c))
        return None

    def _cstr_rva(self, rva: int) -> str | None:
        off = self.va_to_off(self.image_base + rva)
        if off is None:
            return None
        end = self.raw.find(b"\0", off, off + 256)
        if end < 0:
            return None
        return self.raw[off:end].decode("latin1", errors="replace")

    def _parse_imports(self) -> dict[int, tuple[str, str]]:
        imports: dict[int, tuple[str, str]] = {}
        if len(self.data_dirs) < 2:
            return imports
        imp_rva, imp_size = self.data_dirs[1]
        if not imp_rva:
            return imports
        base_off = self.va_to_off(self.image_base + imp_rva)
        if base_off is None:
            return imports
        pos = base_off
        desc_limit = base_off + (imp_size if imp_size > 0 else 20 * 512)
        desc_count = 0
        while pos + 20 <= len(self.raw) and pos + 20 <= desc_limit and desc_count < 512:
            oft, ts, fwd, name_rva, ft = struct.unpack_from("<IIIII", self.raw, pos)
            if oft == 0 and name_rva == 0 and ft == 0:
                break
            dll = self._cstr_rva(name_rva) or ""
            thunk_rva = oft if oft else ft
            tpos = self.va_to_off(self.image_base + thunk_rva)
            if tpos is not None:
                idx = 0
                while idx < 0x4000 and tpos + 8 <= len(self.raw):
                    val = struct.unpack_from("<Q", self.raw, tpos)[0]
                    if val == 0:
                        break
                    if val & 0x8000000000000000:
                        name = f"ordinal:{val & 0xFFFF}"
                    else:
                        nm_off = self.va_to_off(self.image_base + (val & 0x7FFFFFFF))
                        if nm_off is None:
                            break
                        end = self.raw.find(b"\0", nm_off + 2, nm_off + 258)
                        if end < 0:
                            break
                        name = self.raw[nm_off + 2 : end].decode("latin1", errors="replace")
                    iat_va = self.image_base + ft + idx * 8
                    imports[iat_va] = (dll, name)
                    idx += 1
                    tpos += 8
            pos += 20
            desc_count += 1
        return imports


def scan_indirect_iat_calls(text: bytes, text_va: int, wanted_slots: set[int]) -> dict[int, list[int]]:
    result: dict[int, list[int]] = {slot: [] for slot in wanted_slots}
    pos = 0
    n = len(text)
    while True:
        j = text.find(b"\xff\x15", pos)
        if j < 0 or j + 6 > n:
            break
        disp = struct.unpack_from("<i", text, j + 2)[0]
        slot = text_va + j + 6 + disp
        if slot in result:
            result[slot].append(text_va + j)
        pos = j + 1
    return result


def scan_rel32_targets(text: bytes, text_va: int, targets: set[int]) -> dict[int, list[tuple[str, int]]]:
    """Find direct e8/e9 rel32 branches in .text whose target is in targets."""
    found: dict[int, list[tuple[str, int]]] = {t: [] for t in targets}
    n = len(text)
    for op_byte, kind in ((0xE8, "call"), (0xE9, "jmp")):
        needle = bytes([op_byte])
        pos = 0
        while True:
            j = text.find(needle, pos)
            if j < 0 or j + 5 > n:
                break
            rel = struct.unpack_from("<i", text, j + 1)[0]
            tgt = text_va + j + 5 + rel
            if tgt in found:
                found[tgt].append((kind, text_va + j))
            pos = j + 1
    return found


def build_report(pe: PEImage, exe_size: int, exe_sha: str) -> dict:
    checks: list[dict] = []

    def add(cid: str, kind: str, ok: bool, **details) -> None:
        row = {"id": cid, "kind": kind, "ok": bool(ok)}
        row.update(details)
        checks.append(row)

    for cid, va, expected_hex, note in BYTE_CHECKS:
        actual = pe.read_va(va, len(bytes.fromhex(expected_hex)))
        actual_hex = actual.hex() if actual is not None else None
        add(cid, "bytes", actual_hex == expected_hex,
            va=hex(va), expected_hex=expected_hex, actual_hex=actual_hex, note=note)

    for cid, site, opcode_hex, expected_target, note in REL32_CHECKS:
        actual = pe.read_va(site, 5)
        actual_target = None
        ok = False
        if actual is not None and actual[0] == int(opcode_hex, 16):
            rel = struct.unpack_from("<i", actual, 1)[0]
            actual_target = site + 5 + rel
            ok = actual_target == expected_target
        add(cid, "rel32", ok, site=hex(site), opcode=opcode_hex,
            expected_target=hex(expected_target),
            actual_target=hex(actual_target) if actual_target is not None else None, note=note)

    for cid, site, prefix_hex, expected_slot, note in RIP_INDIRECT_CHECKS:
        prefix = bytes.fromhex(prefix_hex)
        actual = pe.read_va(site, len(prefix) + 4)
        actual_slot = None
        ok = False
        if actual is not None and actual[: len(prefix)] == prefix:
            disp = struct.unpack_from("<i", actual, len(prefix))[0]
            actual_slot = site + len(prefix) + 4 + disp
            ok = actual_slot == expected_slot
        add(cid, "rip_indirect", ok, site=hex(site), expected_slot=hex(expected_slot),
            actual_slot=hex(actual_slot) if actual_slot is not None else None, note=note)

    for cid, site, insn_len, disp_offset, expected_target, note in RIP_MEM_CHECKS:
        actual = pe.read_va(site, insn_len)
        actual_target = None
        ok = False
        if actual is not None:
            disp = struct.unpack_from("<i", actual, disp_offset)[0]
            actual_target = site + insn_len + disp
            ok = actual_target == expected_target
        add(cid, "rip_mem", ok, site=hex(site), insn_len=insn_len, disp_offset=disp_offset,
            expected_target=hex(expected_target),
            actual_target=hex(actual_target) if actual_target is not None else None, note=note)

    for slot, exp_dll, exp_name in IMPORT_SLOT_CHECKS:
        got = pe.imports.get(slot)
        ok = got is not None and got[1] == exp_name and got[0].lower() == exp_dll.lower()
        add(f"import_{exp_name}", "import_slot", ok, slot=hex(slot), expected_dll=exp_dll,
            expected_name=exp_name, actual_dll=got[0] if got else None,
            actual_name=got[1] if got else None, note="IAT import resolution")

    for cid, entry_va, exp_name, exp_fn, note in TABLE_CHECKS:
        raw = pe.read_va(entry_va, 16)
        name = None
        fn = None
        ok = False
        if raw is not None:
            name_ptr, fn = struct.unpack("<QQ", raw)
            name = pe.read_cstr(name_ptr)
            ok = name == exp_name and fn == exp_fn
        add(cid, "table_entry", ok, va=hex(entry_va), expected_name=exp_name,
            expected_fn=hex(exp_fn), actual_name=name, actual_fn=hex(fn) if fn is not None else None,
            note=note)

    for cid, va, exp, note in ASCII_STRINGS:
        actual = pe.read_cstr(va)
        add(cid, "ascii_string", actual == exp, va=hex(va), expected=exp, actual=actual, note=note)

    for cid, va, exp, note in UTF16_STRINGS:
        actual = pe.read_wstr(va)
        add(cid, "utf16_string", actual == exp, va=hex(va), expected=exp, actual=actual, note=note)

    text_sec = pe.sec(".text")
    text_va = pe.image_base + text_sec["vaddr"]
    text_raw = pe.raw[text_sec["rawptr"] : text_sec["rawptr"] + text_sec["rawsize"]]

    # Direct rel32 call/jmp caller sets
    target_set = {t for _, t, _ in CALLER_TARGETS}
    callers = scan_rel32_targets(text_raw, text_va, target_set)
    for cid, target, expected in CALLER_TARGETS:
        got = sorted(((k, s) for k, s in callers.get(target, [])), key=lambda x: (x[1], x[0]))
        exp_norm = sorted(expected, key=lambda x: (x[1], x[0]))
        ok = got == exp_norm
        add(cid, "caller_set", ok, target=hex(target),
            expected=[{"kind": k, "site": hex(s)} for k, s in exp_norm],
            actual=[{"kind": k, "site": hex(s)} for k, s in got],
            note="direct rel32 e8/e9 callers in .text only (no indirect/vtable)")

    # rand/srand IAT indirect call scans
    rand_slot = 0x1468F2E28
    srand_slot = 0x1468F2E40
    scans = scan_indirect_iat_calls(text_raw, text_va, {rand_slot, srand_slot})
    rand_sites = sorted(set(scans[rand_slot]))
    srand_sites = sorted(set(scans[srand_slot]))
    rand_game = [s for s in rand_sites if s >= 0x144000000]
    add("scan_srand_sites", "iat_scan", srand_sites == [0x14132D52E, 0x144468878],
        slot=hex(srand_slot), expected_sites=[hex(0x14132D52E), hex(0x144468878)],
        actual_sites=[hex(s) for s in srand_sites], note="all ff 15 call sites through srand IAT in .text")
    add("scan_rand_counts", "iat_scan", len(rand_sites) == 251 and len(rand_game) == 171,
        slot=hex(rand_slot), expected_total=251, actual_total=len(rand_sites),
        expected_game_module=171, actual_game_module=len(rand_game),
        note="all ff 15 call sites through rand IAT in .text; game module = VA >= 0x144000000")
    required_rand = [0x144E2A418, 0x144E1702E, 0x144E172EB]
    add("scan_rand_required_sites", "iat_scan_membership",
        all(s in rand_sites for s in required_rand) and len(set(required_rand)) == 3,
        required_sites=[hex(s) for s in required_rand],
        present={hex(s): (s in rand_sites) for s in required_rand},
        note="BuildSearchAssignments rand call and both 0x144e16ae0 rand calls present in scan")

    failed = [c["id"] for c in checks if not c["ok"]]
    meta_ok = exe_size == EXE_SIZE and exe_sha == EXE_SHA256 and pe.image_base == IMAGE_BASE
    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "exe": {
            "label": "original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "size": exe_size,
            "sha256": exe_sha,
            "expected_size": EXE_SIZE,
            "expected_sha256": EXE_SHA256,
            "size_ok": exe_size == EXE_SIZE,
            "sha256_ok": exe_sha == EXE_SHA256,
            "image_base": hex(pe.image_base),
            "image_base_ok": pe.image_base == IMAGE_BASE,
            "section_count": len(pe.sections),
            "sections": [s["name"] for s in pe.sections],
        },
        "result": {
            "checks_total": len(checks),
            "checks_passed": len(checks) - len(failed),
            "checks_failed": len(failed),
            "failed": failed,
            "pass": (not failed) and meta_ok,
            "static_only": True,
            "runtime_rand_order_proven": False,
        },
        "scans": {
            "rand_iat_slot": hex(rand_slot),
            "rand_sites_total": len(rand_sites),
            "rand_sites_game_module": len(rand_game),
            "rand_required_sites": [hex(s) for s in required_rand],
            "srand_iat_slot": hex(srand_slot),
            "srand_sites": [hex(s) for s in srand_sites],
        },
        "notes": NOTES,
        "checks": checks,
    }


def dumps(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--emit", metavar="PATH", help="write deterministic probe JSON")
    ap.add_argument("--check", action="store_true", help="return nonzero if any check fails")
    ap.add_argument("--expect-json", metavar="PATH", help="compare generated JSON with saved file")
    ap.add_argument("--json", action="store_true", help="print full JSON")
    args = ap.parse_args(argv)

    path = Path(args.exe)
    if not path.is_file():
        print(f"[MISSING] original exe not found: {path}", file=sys.stderr)
        return 2
    raw = path.read_bytes()
    pe = PEImage(raw)
    doc = build_report(pe, len(raw), hashlib.sha256(raw).hexdigest())
    text = dumps(doc)
    if args.emit:
        Path(args.emit).parent.mkdir(parents=True, exist_ok=True)
        Path(args.emit).write_text(text, encoding="utf-8", newline="\n")
    if args.expect_json:
        saved = Path(args.expect_json).read_text(encoding="utf-8")
        if saved != text:
            print(f"[FAIL] generated probe JSON differs from {args.expect_json}", file=sys.stderr)
            return 1
        print(f"[PASS] generated probe JSON matches {args.expect_json}")
    if args.json:
        print(text, end="")
    else:
        r = doc["result"]
        print(f"exe size={doc['exe']['size']} sha256={doc['exe']['sha256']} image_base={doc['exe']['image_base']}")
        print(f"checks {r['checks_passed']}/{r['checks_total']} passed; failed={len(r['failed'])}")
        for cid in r["failed"][:20]:
            print(f"  FAIL {cid}")
        print(f"rand sites={doc['scans']['rand_sites_total']} (game={doc['scans']['rand_sites_game_module']}); "
              f"srand sites={doc['scans']['srand_sites']}")
    if args.check and not doc["result"]["pass"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
