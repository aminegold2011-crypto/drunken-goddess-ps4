#!/usr/bin/env python3
"""par02 row P02-C secondary verification: recovered EventScript VM vs original exe.

Compares the pinned recovered-VM candidate sources against the original shipping
executable (instruction/constant evidence) and emits PASS / MISMATCH / NOTE rows.

Usage (Windows host with the original extracted under C:\\dgps4-cache\\original):
  python tools/gameplay/verify_par02_c_vm_original_vs_port.py \
      --port-root C:\\dgps4-a35\\work\\cand-p95

Exit codes: 0 = all checks PASS (notes allowed), 1 = at least one MISMATCH,
2 = blocked (original exe or dependencies missing, or exe hash mismatch).

The script never writes into the candidate tree and never copies game bytes into
the repository. It recomputes everything from the original exe and the pinned
candidate files on each run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
EXPECTED_EXE_SIZE = 151393064
# Candidate pin: origin/agent-2/p95 @ 2c594d42 (worktree cand-p95)
EXPECTED_PORT_FILES = {
    "src/story/src/recovered_vm.cpp": (
        "d965172728042e3a98deb728906d17a1070e655b985c2d4fdc86e37c20ea673f"
    ),
    "src/story/src/recovered_cbs_control.cpp": (
        "dcb0a4c1680166beea8d254b8c80924d88751293dd5cba00d9d1a76bc04caa88"
    ),
    "src/story/include/dg/story/recovered_vm.hpp": (
        "c7dfbf3e9d2a1b9a09bab607b418fa825a0de590e7552232621c153d421ffca6"
    ),
    "analysis/gameplay/eventscript_vm_recovered.json": (
        "c12451a6f23266ac68e058e393e118b43916abac222693e89b5c2d08f0d66642"
    ),
}
PIN_COMMIT = "2c594d42"

RESULTS = []  # (status, check_id, detail)


def record(status, check_id, detail):
    RESULTS.append((status, check_id, detail))
    print("%-8s %s: %s" % (status, check_id, detail))


def squash(text):
    return re.sub(r"\s+", " ", text)


def strip_cpp_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_between(text, start, end):
    a = text.find(start)
    if a < 0:
        return ""
    b = text.find(end, a + len(start))
    return text[a:b] if b >= 0 else text[a:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument(
        "--port-root",
        default=None,
        help="candidate worktree root (default: DG_PORT_ROOT or <workspace>/work/cand-p95)",
    )
    args = ap.parse_args()
    exe_path = Path(args.exe)
    if not exe_path.is_file():
        record("BLOCKED", "P02C-ENV-EXE", "original exe missing: %s" % exe_path)
        return 2
    exe_sha = sha256_file(exe_path)
    exe_size = exe_path.stat().st_size
    if exe_sha != EXPECTED_EXE_SHA256 or exe_size != EXPECTED_EXE_SIZE:
        record(
            "BLOCKED",
            "P02C-ENV-EXE",
            "exe identity mismatch size=%d sha256=%s" % (exe_size, exe_sha),
        )
        return 2
    record(
        "PASS",
        "P02C-EXE",
        "size=%d sha256=%s" % (exe_size, exe_sha),
    )

    port_root = args.port_root
    if not port_root:
        port_root = r"C:\dgps4-a35\work\cand-p95"
    port_root = Path(port_root)
    if not (port_root / "src/story/src/recovered_vm.cpp").is_file():
        record(
            "BLOCKED",
            "P02C-ENV-PORT",
            "candidate worktree not found / incomplete: %s" % port_root,
        )
        return 2
    print("INFO     P02C-PORT-ROOT: %s" % port_root)

    port_hashes = {}
    pin_ok = True
    for rel, expected in EXPECTED_PORT_FILES.items():
        p = port_root / rel
        actual = sha256_file(p) if p.is_file() else "<missing>"
        port_hashes[rel] = actual
        if actual != expected:
            pin_ok = False
            print("INFO     P02C-PORT-FILE: %s sha256=%s (pin=%s)" % (rel, actual, expected))
        else:
            print("INFO     P02C-PORT-FILE: %s sha256=%s" % (rel, actual))
    git_head = None
    try:
        git_head = subprocess.run(
            ["git", "-C", str(port_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        ).stdout.strip()
    except Exception:
        pass
    if pin_ok:
        record(
            "PASS",
            "P02C-PORT-PIN",
            "all %d pinned files match candidate %s%s"
            % (
                len(EXPECTED_PORT_FILES),
                PIN_COMMIT,
                (" (git HEAD %s)" % git_head[:8]) if git_head else "",
            ),
        )
    else:
        record(
            "MISMATCH",
            "P02C-PORT-PIN",
            "candidate files differ from pin %s (git HEAD %s); results describe the current tree"
            % (PIN_COMMIT, (git_head or "unknown")[:8]),
        )

    try:
        import capstone
        import pefile
    except ImportError as exc:
        record("BLOCKED", "P02C-ENV-DEPS", "pip install capstone pefile required: %s" % exc)
        return 2

    pe = pefile.PE(str(exe_path), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    pe.parse_data_directories(
        directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]]
    )
    pdata = []
    for entry in pe.DIRECTORY_ENTRY_EXCEPTION:
        begin = entry.struct.BeginAddress + image_base
        end = entry.struct.EndAddress + image_base
        pdata.append((begin, end))
    pdata.sort()

    imports = {}
    try:
        pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]]
        )
        for desc in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in desc.imports:
                if imp.name is not None:
                    imports[imp.address] = imp.name.decode("ascii", "ignore")
    except Exception:
        pass

    def read_bytes(va, n):
        off = pe.get_offset_from_rva(va - image_base)
        return pe.__data__[off : off + n]

    def read_u16_string(va, limit=256):
        raw = read_bytes(va, limit)
        return raw.decode("utf-16le", "ignore").split("\x00")[0]

    def function_start(va):
        for begin, end in pdata:
            if begin <= va < end:
                return begin
        return None

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True

    def disasm(va, size):
        return list(md.disasm(read_bytes(va, size), va))

    def rip_target(insn):
        for op in insn.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                return insn.address + insn.size + op.mem.disp
        return None

    def direct_calls(insns):
        out = []
        for insn in insns:
            if insn.mnemonic == "call":
                try:
                    out.append((insn.address, int(insn.op_str, 16)))
                except ValueError:
                    pass
        return out

    def has_insn(insns, mnemonic, op_substr):
        for insn in insns:
            if insn.mnemonic == mnemonic and op_substr in insn.op_str:
                return insn
        return None

    vm_cpp = (port_root / "src/story/src/recovered_vm.cpp").read_text(encoding="utf-8")
    vm_hpp = (port_root / "src/story/include/dg/story/recovered_vm.hpp").read_text(
        encoding="utf-8"
    )
    cbs_cpp = (port_root / "src/story/src/recovered_cbs_control.cpp").read_text(
        encoding="utf-8"
    )
    vectors_py = (port_root / "tools/gameplay/vm_recovered_vectors.py").read_text(
        encoding="utf-8"
    )
    dossier_json = (port_root / "analysis/gameplay/eventscript_vm_recovered.json").read_text(
        encoding="utf-8"
    )

    # ------------------------------------------------------------------
    # F1: cond_array 0x1444afbb0 - original evaluates every condition.
    # ------------------------------------------------------------------
    dis_cond = disasm(0x1444AFBB0, 149)
    cond_calls = [i for i in dis_cond if i.mnemonic == "call" and "0x2a0" in i.op_str]
    cond_tests = [i for i in dis_cond if i.mnemonic == "test"]
    cond_cmov = [i for i in dis_cond if i.mnemonic == "cmovb"]
    cond_jl = [i for i in dis_cond if i.mnemonic == "jl"]
    loop_ok = False
    if cond_jl:
        try:
            target = int(cond_jl[-1].op_str, 16)
            loop_ok = target == 0x1444AFC00
        except ValueError:
            loop_ok = False
    orig_cond_ok = (
        len(cond_calls) == 2
        and len(cond_tests) == 0
        and len(cond_cmov) == 1
        and loop_ok
        and has_insn(dis_cond, "cmp", "dword ptr [rcx + 0x58], 0") is not None
        and has_insn(dis_cond, "xor", "al, al") is not None
    )
    cond_body = squash(
        strip_cpp_comments(
            extract_between(
                vm_cpp,
                "bool RecoveredVm::cond_array(",
                "SwitchMatchResult RecoveredVm::switch_case_match(",
            )
        )
    )
    port_cond_early = "if (!result.value) { return false; }" in cond_body
    ref_py = (port_root / "tools/gameplay/eventscript_vm_reference.py").read_text(
        encoding="utf-8"
    )
    ref_cond = squash(
        extract_between(ref_py, "def cond_array(self, asset_path, refs):", "def switc")
    )
    ref_cond_early = "if not val: return False" in ref_cond
    vector_early = (
        "'cond.array_and_short_circuit'" in vectors_py
        and "'evaluated_count': 2" in vectors_py
    )
    if orig_cond_ok and (port_cond_early or ref_cond_early or vector_early):
        record(
            "MISMATCH",
            "P02C-01-cond_array",
            "orig 0x1444afbb0: slot84 called for every entry "
            "(2 call [reg+0x2a0], 0 test-al, cmovb 0x1444afc1f, jl loop 0x1444afc2a->0x1444afc00; "
            "dossier pseudocode computes min over all entries) BUT port early-exit=%s ref=%s vector_eval2=%s"
            % (port_cond_early, ref_cond_early, vector_early),
        )
    elif orig_cond_ok:
        record("PASS", "P02C-01-cond_array", "orig and port both evaluate all entries")
    else:
        record("MISMATCH", "P02C-01-cond_array", "unexpected orig disassembly shape")

    # ------------------------------------------------------------------
    # F2: switch_case_match 0x14448e290 - guard ordering and out flag.
    # ------------------------------------------------------------------
    dis_swm = disasm(0x14448E290, 163)
    swm_condwrap = direct_calls(dis_swm)
    condwrap_at = [a for a, t in swm_condwrap if t == 0x144486FF0]
    cmp_gen = [
        i.address
        for i in dis_swm
        if i.mnemonic == "cmp" and "[rdi + 0x114]" in i.op_str
    ]
    tests_al = [i for i in dis_swm if i.mnemonic == "test" and "al, al" in i.op_str]
    test_al = tests_al[-1] if tests_al else None
    abort_xor = has_insn(dis_swm, "xor", "al, al")
    clear_out = [
        i
        for i in dis_swm
        if i.mnemonic == "mov" and "byte ptr [r14], 0" in i.op_str
    ]
    out_init = read_bytes(0x14448E2AA, 4).hex() == "41c60001"
    empty_je = None
    for idx, insn in enumerate(dis_swm):
        if insn.mnemonic == "je" and insn.address in (0x14448E2C8, 0x14448E2CE):
            try:
                empty_je = int(insn.op_str, 16)
            except ValueError:
                pass
    guard_count = len(cmp_gen)
    order_ok = (
        len(condwrap_at) == 1
        and len(cmp_gen) == 1
        and test_al is not None
        and condwrap_at[0] < cmp_gen[0] < test_al.address
    )
    abort_keeps_out = (
        abort_xor is not None
        and len(clear_out) == 1
        and clear_out[0].address < abort_xor.address
        and "r14" not in abort_xor.op_str
    )
    empty_direct = empty_je == 0x14448E30C and guard_count == 1
    orig_swm_ok = out_init and order_ok and abort_keeps_out and empty_direct
    swm_body = squash(
        strip_cpp_comments(
            extract_between(
                vm_cpp,
                "SwitchMatchResult RecoveredVm::switch_case_match(",
                "bool RecoveredVm::push_property(",
            )
        )
    )
    pre_guard = swm_body.find("if (generation_ != expected_generation ||") < (
        swm_body.find("evaluate_condition_export(asset_path, index)")
    )
    guard_blocks = swm_body.count("if (generation_ != expected_generation ||")
    abort_returns_false = "return {0, false};" in swm_body
    cbs_swm = squash(
        strip_cpp_comments(
            extract_between(
                cbs_cpp,
                "SwitchCaseMatchResult cbs_switch_case_match(",
                "// CBS_Command_If",
            )
        )
    )
    cbs_abort_block = extract_between(
        cbs_swm,
        "if (abort_check(ctx, start_generation))",
        "if (!value)",
    )
    cbs_preserves_out = (
        "result.out_flag = true;" in cbs_swm
        and "out_flag = false" not in cbs_abort_block
        and "out_flag = false" in cbs_swm
    )
    cbs_probe_before_abort = cbs_swm.find("ConditionProbe p;") < cbs_swm.find(
        "if (abort_check(ctx, start_generation))"
    )
    if orig_swm_ok and (pre_guard or guard_blocks >= 2 or abort_returns_false):
        record(
            "MISMATCH",
            "P02C-02-switch_case_match",
            "orig 0x14448e290: out=1 init 0x14448e2aa, cond_wrap 0x14448e2db BEFORE guard "
            "0x14448e2e6, only 1 guard check (inside loop), abort 0x14448e32f returns AL=0 with "
            "out untouched=1, clear out 0x14448e329 only on false, empty list je 0x14448e2c8->0x14448e30c "
            "returns 1/out=1 without guard. Port pre-eval guard=%s guard_blocks=%d abort_return_false=%s "
            "(cbs model preserves out=%s probe_before_abort=%s)."
            % (pre_guard, guard_blocks, abort_returns_false, cbs_preserves_out, cbs_probe_before_abort),
        )
    elif orig_swm_ok and not (pre_guard or guard_blocks >= 2 or abort_returns_false):
        record("PASS", "P02C-02-switch_case_match", "port matches original guard/out-flag flow")
    else:
        record("MISMATCH", "P02C-02-switch_case_match", "unexpected orig/port shape")

    vector_abort_false = (
        "'cond.switch_match_aborted'" in vectors_py and "'matched': False" in vectors_py
    )
    if vector_abort_false:
        record(
            "NOTE",
            "P02C-02b-vector",
            "cond.switch_match_aborted vector expects matched=false; original out byte stays 1 on abort",
        )

    # ------------------------------------------------------------------
    # F3: CBS_Command_If 0x14448e340 (expected match).
    # ------------------------------------------------------------------
    dis_if = disasm(0x14448E340, 236)
    if_call = direct_calls(dis_if)
    if_condwrap = [a for a, t in if_call if t == 0x144486FF0]
    if_cmp = [
        i.address
        for i in dis_if
        if i.mnemonic == "cmp" and "[rdi + 0x114]" in i.op_str
    ]
    if_tests_al = [i for i in dis_if if i.mnemonic == "test" and "al, al" in i.op_str]
    if_test = if_tests_al[-1] if if_tests_al else None
    if_xor_r15 = has_insn(dis_if, "xor", "r15b, r15b")
    if_mov_r15 = has_insn(dis_if, "mov", "r15b, 1")
    if_then_else = [i for i in dis_if if i.mnemonic == "lea" and rip_target(i) in (
        0x14755C360, 0x14755C370)]
    orig = bool(
        len(if_condwrap) == 1 and if_cmp and if_test and if_xor_r15 and if_mov_r15
        and len(if_then_else) == 2 and if_condwrap[0] < if_cmp[0] < if_test.address
    )
    if_body = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::exec_if(", "bool RecoveredVm::exec_switch(")
        )
    )
    port_if_match = (
        "matched = false; break;" in if_body
        and 'push_property(cmd, "ThenCommands", "if_then")' in if_body
        and 'push_property(cmd, "ElseCommands", "if_else")' in if_body
    )
    if orig and port_if_match:
        record(
            "PASS",
            "P02C-03-if",
            "orig 0x14448e340 early-exits false via xor r15b,r15b 0x14448e3d8; guard after cond_wrap; "
            "empty->Then; evaluates cond before guard; port matches (edge note: port has extra post-loop "
            "guard check not present on orig empty path)",
        )
    else:
        record("MISMATCH", "P02C-03-if", "orig=%s port=%s" % (orig, port_if_match))

    # ------------------------------------------------------------------
    # F4: CBS_Command_Switch 0x14448f070 (dispatch matches; inherits F2).
    # ------------------------------------------------------------------
    dis_switch = disasm(0x14448F070, 311)
    sw_calls = direct_calls(dis_switch)
    sw_has_match_call = any(t == 0x14448E290 for _, t in sw_calls)
    sw_abort_ret = has_insn(dis_switch, "je", "0x14448f1a0") is not None
    sw_al1_at = None
    for insn in dis_switch:
        if insn.address == 0x14448F1A0 and insn.mnemonic == "mov" and insn.op_str == "al, 1":
            sw_al1_at = insn.address
    sw_fname_ok = any(
        i.mnemonic == "lea" and rip_target(i) == 0x147560508 for i in dis_switch
    )
    sw_frame_push = any(t == 0x144486E60 for _, t in sw_calls)
    sw_has_xor_al = has_insn(dis_switch, "xor", "al, al") is not None
    orig_sw_ok = (
        sw_has_match_call and sw_abort_ret and sw_al1_at and sw_fname_ok and sw_frame_push
        and sw_has_xor_al
    )
    sw_port_body = squash(
        extract_between(vm_cpp, "bool RecoveredVm::exec_switch(", "bool RecoveredVm::exec_random(")
    )
    port_sw_ok = (
        "if (match.ret == 0) { return true;" in sw_port_body
        and "if (match.matched)" in sw_port_body
        and "selected_case.assign(1, case_index)" in sw_port_body
    )
    if orig_sw_ok and port_sw_ok:
        record(
            "PASS",
            "P02C-04-switch",
            "orig 0x14448f070 keeps original dispatch: ctx null/empty/no match->0, matcher AL=0->return 1 "
            "without push (0x14448f1a0), match resets SelectedCase cmd+0x90 + FName 0x147560508 + "
            "frame_push; port exec_switch matches, but inherits P02C-02 through switch_case_match",
        )
    else:
        record("MISMATCH", "P02C-04-switch", "orig=%s port=%s" % (orig_sw_ok, port_sw_ok))

    # ------------------------------------------------------------------
    # F5: CBS_Command_Wait 0x14448f1f0 -> wait_helper 0x144486710.
    # ------------------------------------------------------------------
    wait_bytes = read_bytes(0x14448F1F0, 24).hex()
    dis_wait = disasm(0x14448F1F0, 24)
    wait_call = direct_calls(dis_wait)
    wait_movss = has_insn(dis_wait, "movss", "xmm1, dword ptr [rcx + 0x80]")
    wait_al1 = has_insn(dis_wait, "mov", "al, 1")
    wait_call_ok = len(wait_call) == 1 and wait_call[0][1] == 0x144486710
    wait_helper = disasm(0x144486710, 623)
    wh_call_targets = [t for _, t in direct_calls(wait_helper)]
    wh_markers = (
        has_insn(wait_helper, "mov", "byte ptr [rbx + 0x4d], 1") is not None
        and has_insn(wait_helper, "cmp", "byte ptr [rax + 0x135], 0") is not None
        and 0x141166460 in wh_call_targets
        and 0x144486980 in [rip_target(i) for i in wait_helper if i.mnemonic == "lea"]
        and 0x144486310 in wh_call_targets
    )
    orig_wait_ok = bool(wait_movss and wait_al1 and wait_call_ok and wh_markers)
    wait_body = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::exec_wait(", "bool RecoveredVm::exec_call_function(")
        )
    )
    port_wait_double = "double wait_seconds = 0.0;" in squash(vm_hpp)
    port_wait_flag = (
        "cmd.wait_flag = 1;" in wait_body
        and 'property_number(*cmd.export_value, "Seconds", 0.0)' in wait_body
    )
    port_wait_helper_modeled = bool(
        re.search(r"\bwait_helper\s*\(", strip_cpp_comments(vm_cpp))
    ) or "0x135" in wait_body or "144486980" in wait_body
    if orig_wait_ok and (not port_wait_double or not port_wait_helper_modeled):
        record(
            "MISMATCH",
            "P02C-05-wait",
            "orig 0x14448f1f0 bytes=%s: movss float32 [rcx+0x80], call wait_helper 0x144486710 "
            "(623B: cmd_init 0x144486310, cmd+0x4d=1, ctx+0x135 aborting->delay 0, timer alloc 0x141166460 "
            "size 0x28, callback 0x144486980), returns AL=1. Port: double wait_seconds=%s, flag/property=%s, "
            "wait_helper side effects modeled=%s (only wait_flag/wait_seconds stored)."
            % (wait_bytes, port_wait_double, port_wait_flag, port_wait_helper_modeled),
        )
    elif orig_wait_ok:
        record("PASS", "P02C-05-wait", "wait float32 + wait_helper modeled")
    else:
        record("MISMATCH", "P02C-05-wait", "unexpected orig wait disassembly shape")

    # ------------------------------------------------------------------
    # F6: CBS_Command_Jump 0x14448e4d0 + jump_register 0x14448aa80.
    # ------------------------------------------------------------------
    dis_jump = disasm(0x14448E4D0, 42)
    jump_calls = direct_calls(dis_jump)
    jump_xor_al = has_insn(dis_jump, "xor", "al, al")
    jump_targets = [t for _, t in jump_calls]
    orig_jump_ok = (
        0x141504AA0 in jump_targets
        and 0x14448AA80 in jump_targets
        and jump_xor_al is not None
        and jump_xor_al.address == 0x14448E4F2
    )
    dis_jr = disasm(0x14448AA80, 115)
    jr_markers = {
        "[rcx + 0xc8]": has_insn(dis_jr, "mov", "qword ptr [rcx + 0xc8]") is not None,
        "cmp rax, rdx": has_insn(dis_jr, "cmp", "rax, rdx") is not None,
        "ctx_gen": has_insn(dis_jr, "cmp", "dword ptr [rcx + 0x114], eax") is not None,
        "state3": has_insn(dis_jr, "cmp", "al, 3") is not None,
        "state4": has_insn(dis_jr, "cmp", "al, 4") is not None,
        "cmd44": has_insn(dis_jr, "cmp", "dword ptr [rdx + 0x44], eax") is not None,
        "store_b8": has_insn(dis_jr, "mov", "qword ptr [rdi + 0xb8], rbx") is not None,
    }
    jr_ok = all(jr_markers.values())
    e7a0_start = function_start(0x14448E7A0)
    e7a0_not_func = (
        0x14448E7A0 not in [b for b, _ in pdata]
        and e7a0_start is not None
        and 0x14448E6B0 <= e7a0_start < 0x14448EA24
    )
    exec_body_raw = squash(
        extract_between(vm_cpp, "bool RecoveredVm::execute_command(", "}  // namespace recovered_vm")
    )
    exec_body = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::execute_command(", "}  // namespace recovered_vm")
        )
    )
    port_bad_comment = "0x14448e7a0 registers ctx+0xb8" in exec_body_raw
    port_jump_unconditional = "jump_target_ = &cmd;" in exec_body and "0x14448aa80" not in exec_body
    jump_handler_orig = disasm(0x144488C50, 3144)
    jh_markers = (
        has_insn(jump_handler_orig, "mov", "qword ptr [rcx + 0xb8], 0") is not None
        and any(i.mnemonic == "mov" and rip_target(i) == 0x14891BB00 for i in jump_handler_orig)
    )
    port_jh = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::jump_handler(", "bool RecoveredVm::abort(")
        )
    )
    port_jh_shape = 'property("TargetPath")' in port_jh and "execution_order" in port_jh
    if orig_jump_ok and jr_ok and e7a0_not_func and (
        port_bad_comment or port_jump_unconditional or port_jh_shape
    ):
        record(
            "MISMATCH",
            "P02C-06-jump",
            "orig Jump 0x14448e4d0 calls jump_register 0x14448aa80 then xor al,al; jump_register only "
            "writes ctx+0xb8 when ctx+0xc8==cmd, generation match, state not 3/4, ctx+0x118==cmd+0x44 "
            "(markers=%s). 0x14448e7a0 is NOT a function start (inside Random 0x14448e6b0..0x14448ea24, "
            "pdata fragment start 0x14448e6fa); "
            "port comment cites 0x14448e7a0=%s and sets jump_target_ unconditionally=%s; port jump_handler "
            "uses TargetPath/execution_order=%s vs original 3144B 0x144488c50 reading ctx+0xb8 and FName "
            "globals (markers=%s)."
            % (jr_markers, port_bad_comment, port_jump_unconditional, port_jh_shape, jh_markers),
        )
    else:
        record("MISMATCH" if not (orig_jump_ok and jr_ok and e7a0_not_func) else "PASS",
               "P02C-06-jump", "orig=%s jr=%s e7a0=%s port_comment=%s port_unchecked=%s jh=%s"
               % (orig_jump_ok, jr_ok, e7a0_not_func, port_bad_comment, port_jump_unconditional, port_jh_shape))

    # ------------------------------------------------------------------
    # F7: CBS_Command_Random 0x14448e6b0 - float32 roll and null handling.
    # ------------------------------------------------------------------
    dis_rand = disasm(0x14448E6B0, 884)
    rand_raw = read_bytes(0x14448E6B0, 884)
    scale_bits = struct.unpack("<I", read_bytes(0x146952CB4, 4))[0]
    one_bits = struct.unpack("<I", read_bytes(0x146926338, 4))[0]
    rand_seq_ok = (
        rand_raw.find(bytes.fromhex("f3440f59158a444c02")) >= 0
        and rand_raw.find(bytes.fromhex("f3440f5d15b67a4902")) >= 0
        and rand_raw.find(bytes.fromhex("f3450f5fd1")) >= 0
        and rand_raw.find(bytes.fromhex("f3450f5ad2")) >= 0
    )
    rand_iat_ok = imports.get(0x1468F2E28) == "rand" and imports.get(0x1468F2910) == "_finite"
    rand_calls = direct_calls(dis_rand)
    rand_frame_ok = any(t == 0x144486E60 for _, t in rand_calls)
    rand_fname_ok = any(
        i.mnemonic == "lea" and rip_target(i) == 0x14755F980 for i in dis_rand
    )
    null_candidate_zero = (
        has_insn(dis_rand, "test", "rax, rax") is not None
        and has_insn(dis_rand, "movss", "xmm6, dword ptr [rax + 0x80]") is not None
        and has_insn(dis_rand, "movaps", "xmm6, xmm9") is not None
    )
    orig_rand_ok = bool(
        scale_bits == 0x38000100
        and one_bits == 0x3F800000
        and rand_seq_ok
        and rand_iat_ok
        and rand_frame_ok
        and rand_fname_ok
        and null_candidate_zero
    )
    k_float = struct.unpack("<f", struct.pack("<I", 0x38000100))[0]
    k_double = 3.0518509447574615e-05
    r_max = 32767
    orig_roll = struct.unpack(
        "<f", struct.pack("<f", struct.unpack("<f", struct.pack("<f", float(r_max)))[0] * k_float)
    )[0]
    orig_roll = max(0.0, min(1.0, orig_roll))
    port_roll = max(0.0, min(1.0, float(r_max) * k_double))
    # Selection demonstration with a tiny trailing positive weight.
    w0, w1 = 1.0, struct.unpack("<f", struct.pack("<f", 1e-10))[0]
    total = float(w0) + float(w1)

    def select(roll):
        cumulative = 0.0
        pick = -1
        for idx, w in enumerate((w0, w1)):
            pick = idx
            cumulative += float(w)
            if cumulative > roll * total:
                return idx
        return pick

    orig_pick = select(orig_roll)
    port_pick = select(port_roll)
    rand_body = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::exec_random(", "bool RecoveredVm::exec_run_script(")
        )
    )
    port_rand_double = (
        "constexpr double kRandScale = 3.0518509447574615e-05;" in squash(vm_cpp)
        and "static_cast<double>(config_.rng_int & 0x7fff) * kRandScale" in rand_body
    )
    port_rand_rng_config = "config_.rng_int" in rand_body
    port_rand_null_error = (
        "unknown random candidate export" in rand_body and "return false;" in rand_body
    )
    if orig_rand_ok and (
        port_rand_double or port_rand_null_error or orig_pick != port_pick
    ):
        record(
            "MISMATCH",
            "P02C-07-random",
            "orig 0x14448e6b0: roll=float32 mulss 0x38000100 then minss 1.0f/maxss/cvtss2sd, "
            "rand()&0x7fff, _finite & >0 only, null candidate weight 0 (no error), fallback last positive; "
            "r=32767 orig_roll=%r port_roll=%r; weights=[1.0,%r] pick orig=%d port=%d; port double_roll=%s "
            "rng=config_.rng_int=%s null_candidate_hard_error=%s."
            % (orig_roll, port_roll, w1, orig_pick, port_pick, port_rand_double,
               port_rand_rng_config, port_rand_null_error),
        )
    elif orig_rand_ok:
        record("PASS", "P02C-07-random", "random float32/null/RNG matches")
    else:
        record("MISMATCH", "P02C-07-random", "unexpected orig Random disassembly shape")

    # ------------------------------------------------------------------
    # F8: CBS_Command_RunScript 0x14448eb60 - depth limit and diagnostics.
    # ------------------------------------------------------------------
    dis_run = disasm(0x14448EB60, 1140)
    run_calls = direct_calls(dis_run)
    run_call_targets = [t for _, t in run_calls]
    run_lea_targets = [rip_target(i) for i in dis_run if i.mnemonic == "lea"]
    run_markers = {
        "compiled_check_144487d30": 0x144487D30 in run_call_targets,
        "subcommands_fname": 0x147560120 in run_lea_targets,
        "frame_push": 0x144486E60 in run_call_targets,
        "depth_cfg_load": has_insn(dis_run, "mov", "r8d, dword ptr [rax + 0xa8]") is not None,
        "depth_neg_clamp": has_insn(dis_run, "cmovs", "r8d, r12d") is not None,
        "depth_cmp": has_insn(dis_run, "cmp", "esi, r8d") is not None,
        "str_not_compiled": 0x14756C360 in run_lea_targets,
        "str_depth": 0x14756C4A0 in run_lea_targets,
    }
    run_strings = {
        "not_compiled": read_u16_string(0x14756C360),
        "depth": read_u16_string(0x14756C4A0),
        "self": read_u16_string(0x14756C3B0),
        "origin": read_u16_string(0x14756C430),
    }
    orig_run_ok = all(run_markers.values()) and run_strings["depth"] == (
        "the nested script depth limit of %d was reached"
    )
    hpp_depth_default = "int nested_script_depth_limit = -1;" in squash(vm_hpp)
    run_body = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::exec_run_script(", "bool RecoveredVm::exec_wait(")
        )
    )
    port_depth_guard = "if (config_.nested_script_depth_limit >= 0)" in run_body
    port_depth_text = '"the nested script depth limit was reached"' in run_body
    port_not_compiled = "the target script is not compiled" in run_body
    if orig_run_ok and (hpp_depth_default and port_depth_guard or not port_depth_text or not port_not_compiled):
        record(
            "MISMATCH",
            "P02C-08-runscript",
            "orig 0x14448eb60 markers=%s strings=%r; negative limit is cmovs-clamped to 0 (always reject), "
            "not-compiled branch 0x144487d30->0x14756c360 reachable. Port default=-1 disabled=%s guard>=0=%s, "
            "depth text=%r (missing 'of %%d'), not-compiled branch emitted=%s."
            % (run_markers, run_strings, hpp_depth_default, port_depth_guard,
               "the nested script depth limit was reached", port_not_compiled),
        )
    else:
        record("PASS", "P02C-08-runscript", "RunScript depth/diagnostics match")

    # ------------------------------------------------------------------
    # F9: CBS_Command_CallFunction 0x14448da90 - full path vs event stub.
    # ------------------------------------------------------------------
    dis_cf = disasm(0x14448DA90, 1245)
    cf_calls = direct_calls(dis_cf)
    cf_direct = [t for _, t in cf_calls]
    cf_tail_xor = has_insn(dis_cf, "xor", "al, al")
    cf_pe_calls = [
        i.address for i in dis_cf
        if i.mnemonic == "call" and "qword ptr [rax + 0x250]" in i.op_str
    ]
    cf_destroy = any(
        i.mnemonic == "call" and "qword ptr [rax + 0x138]" in i.op_str for i in dis_cf
    )
    orig_cf_ok = (
        cf_tail_xor is not None
        and cf_tail_xor.address == 0x14448DF42
        and 0x144486A90 in cf_direct
        and 0x14448D3F0 in cf_direct
        and cf_pe_calls == [0x14448DD45, 0x14448DEB2]
        and cf_destroy
    )
    cf_body_raw = squash(
        extract_between(vm_cpp, "bool RecoveredVm::exec_call_function(", "bool RecoveredVm::default_native_outcome(")
    )
    cf_body = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::exec_call_function(", "bool RecoveredVm::default_native_outcome(")
        )
    )
    port_cf_event_only = (
        'event.kind = "call_function";' in cf_body
        and "return false;" in cf_body
        and "0x144486a90" not in cf_body
        and "0x250" not in cf_body
        and "cbs_command_call_function_execute" not in cf_body
    )
    port_cf_comment_bad = "0x14448e030" in cf_body_raw
    # Is the cbs CallFunction model wired anywhere outside its own definition?
    wired_hits = []
    for p in (port_root / "src").rglob("*"):
        if p.suffix not in (".cpp", ".cc", ".cxx", ".h", ".hpp"):
            continue
        if p.name in ("recovered_cbs_control.cpp", "recovered_cbs_control.hpp"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if "cbs_command_call_function_execute" in txt:
            wired_hits.append(str(p.relative_to(port_root)))
    if orig_cf_ok and (port_cf_event_only or wired_hits == []):
        record(
            "MISMATCH",
            "P02C-09-callfunction",
            "orig 0x14448da90 (1245B) returns AL=0 (xor al,al 0x14448df42) after resolve 0x144486a90, "
            "arg convert 0x14448d3f0, ProcessEvent [rax+0x250] at 0x14448dd45/0x14448deb2 and "
            "param destroy [rax+0x138] 0x14448df06. Port RecoveredVm::exec_call_function is event-only=%s "
            "(no resolve/convert/ProcessEvent call), cites wrong helper VA 0x14448e030=%s; "
            "cbs_command_call_function_execute wired outside its own files: %s."
            % (port_cf_event_only, port_cf_comment_bad, wired_hits),
        )
    elif orig_cf_ok:
        record("PASS", "P02C-09-callfunction", "CallFunction path modeled")
    else:
        record("MISMATCH", "P02C-09-callfunction", "unexpected orig CallFunction disassembly shape")

    # ------------------------------------------------------------------
    # F10: reachability / integration note (truthful scope statement).
    # ------------------------------------------------------------------
    other_hits = []
    for p in (port_root / "src").rglob("*"):
        if p.suffix not in (".cpp", ".cc", ".cxx", ".h", ".hpp"):
            continue
        rel = str(p.relative_to(port_root)).replace("\\", "/")
        if rel.startswith("src/story/"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if "RecoveredVm" in txt:
            other_hits.append(rel)
    scriptvm_hits = []
    for rel in ("src/event_runtime/src/trace_harness.cpp", "src/ps4_app/runtime_engine.h"):
        p = port_root / rel
        if p.is_file() and "ScriptVm" in p.read_text(encoding="utf-8", errors="ignore"):
            scriptvm_hits.append(rel)
    record(
        "NOTE",
        "P02C-10-reachability",
        "RecoveredVm referenced outside src/story: %s; production trace/runtime uses legacy ScriptVm in %s; "
        "candidate self-tests execute the recovered VM directly."
        % (other_hits, scriptvm_hits),
    )
    # dossier summary-vs-pseudocode inconsistency (root cause for F1/F2 drift)
    synopsis_bad = (
        "early exit on false" in dossier_json
        and "if (bVar2 < bVar1)" in dossier_json
    )
    record(
        "NOTE",
        "P02C-11-dossier",
        "dossier cond_array summary says 'early exit on false' while its own pseudocode loops over all "
        "entries with 'if (bVar2 < bVar1)': %s" % synopsis_bad,
    )

    passes = sum(1 for s, _, _ in RESULTS if s == "PASS")
    mismatches = sum(1 for s, _, _ in RESULTS if s == "MISMATCH")
    notes = sum(1 for s, _, _ in RESULTS if s == "NOTE")
    verdict = "MISMATCH" if mismatches else "PASS"
    print("SUMMARY pass=%d mismatch=%d note=%d verdict=%s" % (passes, mismatches, notes, verdict))
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
