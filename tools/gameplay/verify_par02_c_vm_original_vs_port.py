#!/usr/bin/env python3
"""par02 row P02-C secondary verification: recovered EventScript VM vs original exe.

Compares the pinned recovered-VM candidate sources against the original shipping
executable (instruction/constant evidence) and emits PASS / MISMATCH / NOTE rows.

Usage (Windows host with the original extracted under C:\\dgps4-cache\\original):
  python tools/gameplay/verify_par02_c_vm_original_vs_port.py
  python tools/gameplay/verify_par02_c_vm_original_vs_port.py \
      --port-root C:\\dgps4-a24\\repo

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
# Candidate pin: agent-24/fix04 (first delivery commit with the P02C fixes)
EXPECTED_PORT_FILES = {
    "src/story/src/recovered_vm.cpp": (
        "a01a467737255254407e14d16f8a5efda6257abb0defa9b77ed221ba776cbba5"
    ),
    "src/story/src/recovered_cbs_control.cpp": (
        "dcb0a4c1680166beea8d254b8c80924d88751293dd5cba00d9d1a76bc04caa88"
    ),
    "src/story/include/dg/story/recovered_vm.hpp": (
        "cc291c9a6926c43a89ffbcd28b55e007868dfa6a949e8afa176a90016f89116b"
    ),
    "analysis/gameplay/eventscript_vm_recovered.json": (
        "3c1541bbcb4b555e2755de47475e27247f31eaf1f52ce5ec9a5a277995c64b7d"
    ),
    "analysis/gameplay/eventscript_vm_inputs.json": (
        "15983c4e02f2aab403fec9e1af4b5fa014fd8ab5e4667cd36a1aa7f1de81b1f4"
    ),
    "tools/gameplay/vm_recovered_vectors.py": (
        "792df50d9ff07b8f3b367482dd598882e6f499f724b042b59a522e1f148a3165"
    ),
    "tools/gameplay/eventscript_vm_reference.py": (
        "746c9894514b8f3c7b0a8f242bd033afa87704387f5cb6e2321d40521c5114c7"
    ),
    "tests/vectors/eventscript_vm_vectors.json": (
        "4669c708d7307412b7b601bd8867426d651774a654a5ea5781f479cf7cf96481"
    ),
}
PIN_COMMIT = "6621c1123bc6914b2fcc0a15beba36c75896a644"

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
        port_root = Path(__file__).resolve().parents[2]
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
    ref_py = (port_root / "tools/gameplay/eventscript_vm_reference.py").read_text(
        encoding="utf-8"
    )
    oracle_py = (port_root / "tools/gameplay/recovered_oracle.py").read_text(
        encoding="utf-8"
    )
    dossier_json = (port_root / "analysis/gameplay/eventscript_vm_recovered.json").read_text(
        encoding="utf-8"
    )
    vectors_json = (port_root / "tests/vectors/eventscript_vm_vectors.json").read_text(
        encoding="utf-8"
    )
    behavioral = {v.get("id"): v for v in json.loads(vectors_json).get("behavioral_vectors", [])}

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
    port_cond_eval_all = (
        "for (int index : refs)" in cond_body
        and "all_true = false;" in cond_body
        and "if (!result.value) { return false; }" not in cond_body
        and "break;" not in cond_body
        and "return all_true;" in cond_body
    )
    ref_cond = squash(
        extract_between(ref_py, "def cond_array(self, asset_path, refs):", "def switch_case_match")
    )
    ref_cond_eval_all = (
        "for idx in refs" in ref_cond
        and "all_true = False" in ref_cond
        and "if not val: return False" not in ref_cond
        and "break" not in ref_cond
        and "return all_true" in ref_cond
    )
    cond_vec = behavioral.get("cond.array_and_short_circuit", {})
    cond_vec_exp = cond_vec.get("expected", {})
    vector_eval_all = (
        cond_vec_exp.get("evaluated_count") == 3
        and cond_vec_exp.get("result") is False
        and "every entry" in cond_vec.get("description", "")
    )
    if orig_cond_ok and port_cond_eval_all and ref_cond_eval_all and vector_eval_all:
        record(
            "PASS",
            "P02C-01-cond_array",
            "orig 0x1444afbb0 evaluates every entry (2 call [reg+0x2a0], 0 test-al, cmovb 0x1444afc1f, "
            "jl loop 0x1444afc2a->0x1444afc00); port/ref loop over all entries with no early return/break; "
            "vector cond.array_and_short_circuit expected evaluated_count=3 result=false",
        )
    else:
        record(
            "MISMATCH",
            "P02C-01-cond_array",
            "orig=%s port_eval_all=%s ref_eval_all=%s vector_eval_all=%s (expected=%r)"
            % (orig_cond_ok, port_cond_eval_all, ref_cond_eval_all, vector_eval_all, cond_vec_exp),
        )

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
    swm_eval_pos = swm_body.find("evaluate_condition_export(asset_path, index)")
    swm_guard_token = "if (generation_ != expected_generation ||"
    swm_guard_pos = swm_body.find(swm_guard_token)
    swm_guard_blocks = swm_body.count(swm_guard_token)
    swm_guard_block = (
        swm_body[swm_guard_pos : swm_guard_pos + 240] if swm_guard_pos >= 0 else ""
    )
    port_swm_eval_before_guard = swm_eval_pos >= 0 and swm_guard_pos > swm_eval_pos
    port_swm_single_guard = swm_guard_blocks == 1
    port_swm_abort_keeps_out = (
        "return {0, matched};" in swm_guard_block
        and "return {0, false};" not in swm_guard_block
    )
    port_swm_false_clears = (
        swm_body.find("return {1, false};") > swm_guard_pos >= 0
    )
    port_swm_empty_ok = (
        "bool matched = true;" in swm_body
        and "return {1, matched};" in swm_body
    )
    port_swm_ok = (
        port_swm_eval_before_guard
        and port_swm_single_guard
        and port_swm_abort_keeps_out
        and port_swm_false_clears
        and port_swm_empty_ok
    )

    ref_swm = squash(
        extract_between(
            ref_py,
            "def switch_case_match(self, asset_path, case_export_index):",
            "def execute_command",
        )
    )
    ref_swm_ok = (
        "matched = True" in ref_swm
        and "return 0, matched" in ref_swm
        and "return 1, False" in ref_swm
        and "return 1, matched" in ref_swm
        and "return 0, False" not in ref_swm
    )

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
        and "result.return_value = 0;" in cbs_abort_block
        and "result.aborted = true;" in cbs_abort_block
    )
    cbs_probe_before_abort = cbs_swm.find("ConditionProbe p;") < cbs_swm.find(
        "if (abort_check(ctx, start_generation))"
    )
    swm_vec_exp = behavioral.get("cond.switch_match_aborted", {}).get("expected", {})
    vector_abort_ok = swm_vec_exp.get("ret") == 0 and swm_vec_exp.get("matched") is True
    if (
        orig_swm_ok
        and port_swm_ok
        and ref_swm_ok
        and cbs_preserves_out
        and cbs_probe_before_abort
        and vector_abort_ok
    ):
        record(
            "PASS",
            "P02C-02-switch_case_match",
            "orig 0x14448e290: out=1 init 0x14448e2aa, cond_wrap 0x14448e2db before single in-loop guard "
            "0x14448e2e6, abort returns AL=0 with out untouched=1, clear out only on false, empty list "
            "je 0x14448e2c8->0x14448e30c returns 1/out=1 with no guard. Port: eval-before-guard=%s "
            "guard_blocks=%d abort_keeps_out=%s false_clears=%s empty_ok=%s; ref returns (0,matched); "
            "vector matched=true; cbs preserves out_flag (probe-before-abort=%s)."
            % (
                port_swm_eval_before_guard,
                swm_guard_blocks,
                port_swm_abort_keeps_out,
                port_swm_false_clears,
                port_swm_empty_ok,
                cbs_probe_before_abort,
            ),
        )
    else:
        record(
            "MISMATCH",
            "P02C-02-switch_case_match",
            "orig=%s port_ok=%s(ref=%s eval_before=%s single_guard=%s abort_keeps=%s false_clears=%s "
            "empty=%s) ref_ok=%s cbs_out=%s cbs_probe_first=%s vector_ok=%s (expected=%r)"
            % (
                orig_swm_ok,
                port_swm_ok,
                ref_swm_ok,
                port_swm_eval_before_guard,
                port_swm_single_guard,
                port_swm_abort_keeps_out,
                port_swm_false_clears,
                port_swm_empty_ok,
                ref_swm_ok,
                cbs_preserves_out,
                cbs_probe_before_abort,
                vector_abort_ok,
                swm_vec_exp,
            ),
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
            extract_between(
                vm_cpp, "bool RecoveredVm::exec_wait(", "void RecoveredVm::wait_helper("
            )
        )
    )
    wait_helper_body = squash(
        strip_cpp_comments(
            extract_between(
                vm_cpp, "void RecoveredVm::wait_helper(", "bool RecoveredVm::exec_call_function("
            )
        )
    )
    hpp_flat = squash(vm_hpp)
    port_wait_float = (
        "double wait_seconds" not in hpp_flat
        and "float wait_seconds = 0.0f;" in hpp_flat
        and all(
            field in hpp_flat
            for field in (
                "float wait_delay_seconds = 0.0f;",
                "bool wait_aborted = false;",
                "bool wait_timer_allocated = false;",
                "bool wait_callback_registered = false;",
            )
        )
    )
    port_wait_exec = (
        "const float seconds" in wait_body
        and "wait_helper(cmd, seconds)" in wait_body
        and 'property_number(*cmd.export_value, "Seconds", 0.0)' in wait_body
        and "cmd.wait_seconds = seconds;" in wait_body
        and "return true;" in wait_body
    )
    port_wait_helper = (
        "cmd.wait_flag = 1;" in wait_helper_body
        and "cmd.wait_delay_seconds = 0.0f;" in wait_helper_body
        and "cmd.wait_aborted = false;" in wait_helper_body
        and "cmd.wait_aborted = true;" in wait_helper_body
        and "seconds = 0.0f;" in wait_helper_body
        and "cmd.wait_callback_registered = true;" in wait_helper_body
        and "cmd.wait_timer_allocated = true;" in wait_helper_body
        and "seconds > 0.0f" in wait_helper_body
    )
    ref_wait = squash(
        extract_between(ref_py, "def _exec_wait(self, cmd):", "def _exec_call_function(self, cmd):")
    )
    ref_wait_ok = (
        "_f32(float(cmd.properties.get('Seconds', 0.0)))" in ref_wait
        and "cmd.wait_delay_seconds = _f32(delay)" in ref_wait
        and "cmd.wait_aborted = aborted" in ref_wait
        and "cmd.wait_callback_registered = True" in ref_wait
    )
    if orig_wait_ok and port_wait_float and port_wait_exec and port_wait_helper and ref_wait_ok:
        record(
            "PASS",
            "P02C-05-wait",
            "orig 0x14448f1f0 bytes=%s: movss float32 [rcx+0x80], call wait_helper 0x144486710 "
            "(623B: cmd_init 0x144486310, cmd+0x4d=1, ctx+0x135 aborting->delay 0, timer alloc 0x141166460 "
            "size 0x28, callback 0x144486980), returns AL=1. Port: float wait_seconds, every slot "
            "wait_delay_seconds/wait_aborted/wait_timer_allocated/wait_callback_registered, exec_wait calls "
            "wait_helper(cmd, float), wait_helper models cmd_init/flag/abort-zero/manager+fallback; ref mirrors."
            % wait_bytes,
        )
    else:
        record(
            "MISMATCH",
            "P02C-05-wait",
            "orig=%s port_float=%s port_exec=%s port_helper=%s ref=%s"
            % (orig_wait_ok, port_wait_float, port_wait_exec, port_wait_helper, ref_wait_ok),
        )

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
    port_bad_comment = "0x14448e7a0" in exec_body_raw
    port_jump_calls_register = (
        "jump_register(cmd)" in exec_body and "jump_target_ = &cmd;" not in exec_body
    )
    jump_reg_body = squash(
        strip_cpp_comments(
            extract_between(
                vm_cpp, "bool RecoveredVm::jump_register(", "bool RecoveredVm::jump_handler("
            )
        )
    )
    port_jump_register_ok = (
        "if (current_cmd_ == nullptr || current_cmd_ != &cmd)" in jump_reg_body
        and "if (cmd.generation != generation_)" in jump_reg_body
        and "state_ == VmState::Aborting || state_ == VmState::Stopped" in jump_reg_body
        and "if (cmd.sequence != sequence_)" in jump_reg_body
        and "jump_target_ = &cmd;" in jump_reg_body
        and jump_reg_body.find("jump_target_ = &cmd;")
        > jump_reg_body.find("if (cmd.sequence != sequence_)")
    )
    jump_handler_orig = disasm(0x144488C50, 3144)
    jh_markers = (
        has_insn(jump_handler_orig, "mov", "qword ptr [rcx + 0xb8], 0") is not None
        and any(i.mnemonic == "mov" and rip_target(i) == 0x14891BB00 for i in jump_handler_orig)
    )
    port_jh = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::jump_handler(", "bool RecoveredVm::relocate_jump_target(")
        )
    )
    port_jh_ok = (
        "jump_target_ = nullptr;" in port_jh
        and "cmd.generation != generation_" in port_jh
        and "state_ == VmState::Aborting" in port_jh
        and "state_ == VmState::Stopped" in port_jh
        and "return relocate_jump_target(cmd);" in port_jh
        and 'property("TargetPath")' not in port_jh
    )
    port_reloc = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::relocate_jump_target(", "bool RecoveredVm::abort(")
        )
    )
    port_reloc_ok = (
        'property("TargetPath")' in port_reloc
        and "script->execution_order" in port_reloc
        and "frames_.emplace_back" in port_reloc
        and "state_ = VmState::Active;" in port_reloc
    )
    port_jh_detail_ok = port_jh_ok and port_reloc_ok
    post_exec_body = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::post_exec(", "bool RecoveredVm::jump_register(")
        )
    )
    port_post_exec_jump_ok = (
        "jump_handler(*target)" in post_exec_body and "jump_target_ = nullptr;" in post_exec_body
    )
    port_jump_ok = (
        port_jump_calls_register
        and port_jump_register_ok
        and port_jh_detail_ok
        and port_post_exec_jump_ok
        and not port_bad_comment
        and "0x14448aa80" in exec_body_raw
    )
    if orig_jump_ok and jr_ok and e7a0_not_func and port_jump_ok:
        record(
            "PASS",
            "P02C-06-jump",
            "orig Jump 0x14448e4d0 calls jump_register 0x14448aa80 then xor al,al; jump_register 0x14448aa80 "
            "only writes ctx+0xb8 when ctx+0xc8==cmd, generation match, state not 3/4, ctx+0x118==cmd+0x44 "
            "(markers=%s); 0x14448e7a0 is not a function start (inside Random 0x14448e6b0..0x14448ea24). Port: "
            "execute_command calls jump_register(cmd), jump_register applies all four guards before "
            "jump_target_=&cmd, wrong 0x14448e7a0 comment removed, post_exec consumes+clears the target, "
            "jump_handler clears target first and validates generation/state (FName relocation isolated in "
            "relocate_jump_target: documented host TargetPath/execution_order abstraction); orig jump_handler "
            "markers=%s." % (jr_markers, jh_markers),
        )
    else:
        record(
            "MISMATCH",
            "P02C-06-jump",
            "orig=%s jr=%s e7a0_not_func=%s port_ok=%s (calls_register=%s reg_guards=%s bad_comment=%s "
            "jh=%s reloc=%s post_exec=%s)"
            % (
                orig_jump_ok,
                jr_ok,
                e7a0_not_func,
                port_jump_ok,
                port_jump_calls_register,
                port_jump_register_ok,
                port_bad_comment,
                port_jh_ok,
                port_reloc_ok,
                port_post_exec_jump_ok,
            ),
        )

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
    legacy_roll = max(0.0, min(1.0, float(r_max) * k_double))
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
    legacy_pick = select(legacy_roll)
    rand_body = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::exec_random(", "bool RecoveredVm::exec_run_script(")
        )
    )
    rand_roll_body = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "float rand_roll_unit(const VmConfig& config)", "bool starts_with(")
        )
    )
    vm_flat = squash(vm_cpp)
    port_rand_rng_config = "rng_int" not in vm_cpp and "rng_int" not in vm_hpp
    port_rand_source = (
        "std::function<int()> rand_source" in squash(vm_hpp)
        and "config.rand_source" in rand_roll_body
    )
    port_rand_float32 = (
        "constexpr float kRandScaleFloat = 3.0518509447574615e-05f;" in vm_flat
        and "constexpr double kRandScale" not in vm_cpp
        and "float roll = static_cast<float>(raw & 0x7fff) * kRandScaleFloat;" in rand_roll_body
        and "std::min(roll, 1.0f)" in rand_roll_body
        and "std::max(roll, 0.0f)" in rand_roll_body
        and "std::vector<float> weights;" in rand_body
        and "const float roll32 = rand_roll_unit(config_);" in rand_body
        and "const double roll = static_cast<double>(roll32);" in rand_body
        and "const double threshold = roll * total;" in rand_body
        and "cumulative > threshold" in rand_body
    )
    port_rand_null = (
        "weights.push_back(0.0f);" in rand_body
        and "unknown random candidate export" not in rand_body
        and "!std::isfinite(wide)" in rand_body
        and "pick = last_positive;" in rand_body
    )
    # 0x14448e7e8: orig calls rand() after building the weight array and
    # before the sum/validation loop, so failing Randoms still consume one draw.
    rand_roll_pos = rand_body.find("const float roll32 = rand_roll_unit(config_);")
    port_rand_order = (
        rand_roll_pos > 0
        and rand_body.find("weights.push_back(weight);") < rand_roll_pos
        and rand_roll_pos
        < rand_body.find("if (!(total > 0.0) || last_positive < 0)")
    )
    ref_rand = squash(
        extract_between(ref_py, "def _exec_random(self, cmd):", "def _exec_run_script(self, cmd):")
    )
    ref_rand_pos = ref_rand.find("roll = self._rand_roll()")
    ref_rand_ok = (
        "weights.append(0.0)" in ref_rand
        and "self._rand_roll()" in ref_rand
        and "threshold = roll * total" in ref_rand
        and "w = _f32(float(w))" in ref_rand
        and "last_positive" in ref_rand
        and ref_rand_pos > ref_rand.find("weights.append(w)")
        and ref_rand_pos < ref_rand.find("if not (total > 0.0) or last_positive is None:")
    )
    port_rand_ok = (
        port_rand_rng_config
        and port_rand_source
        and port_rand_float32
        and port_rand_null
        and port_rand_order
        and ref_rand_ok
    )
    if orig_rand_ok and port_rand_ok and orig_pick == 1 and legacy_pick == 0:
        record(
            "PASS",
            "P02C-07-random",
            "orig 0x14448e6b0: float32 roll mulss 0x38000100 then minss 1.0f/maxss/cvtss2sd, "
            "rand()&0x7fff, _finite & >0 only, null candidate weight 0 (no error), fallback last positive; "
            "r=32767 orig_roll=%r picks %d with weights [1.0,%r] (legacy double roll %r picks %d); port uses "
            "callable rand_source + float32 rand_roll_unit, float weights, null weight 0, finite filter, "
            "rand() draw after weight array and before validation, double cumulative > roll*total, fallback "
            "last positive; ref mirrors." % (orig_roll, orig_pick, w1, legacy_roll, legacy_pick),
        )
    else:
        record(
            "MISMATCH",
            "P02C-07-random",
            "orig=%s port_ok=%s(rng_config=%s rand_source=%s float32=%s null=%s order=%s ref=%s) "
            "orig_roll=%r orig_pick=%d legacy_roll=%r legacy_pick=%d"
            % (
                orig_rand_ok,
                port_rand_ok,
                port_rand_rng_config,
                port_rand_source,
                port_rand_float32,
                port_rand_null,
                port_rand_order,
                ref_rand_ok,
                orig_roll,
                orig_pick,
                legacy_roll,
                legacy_pick,
            ),
        )

    # ------------------------------------------------------------------
    # F7b: CBS_Condition_Random 0x14448f6a0 - float32 strict prob > roll.
    # ------------------------------------------------------------------
    dis_cond_rand = disasm(0x14448F6A0, 67)
    cr_movss = has_insn(dis_cond_rand, "movss", "xmm1, dword ptr [rbx + 0x38]")
    cr_min = has_insn(dis_cond_rand, "minss", "xmm1")
    cr_max = has_insn(dis_cond_rand, "maxss", "xmm1, xmm0")
    cr_mul = has_insn(dis_cond_rand, "mulss", "xmm2")
    cr_cmp = has_insn(dis_cond_rand, "comiss", "xmm1, xmm2")
    cr_seta = has_insn(dis_cond_rand, "seta", "al")
    cr_bits_ok = (
        has_insn(dis_cond_rand, "and", "eax, 0x7fff") is not None
        and any(i.mnemonic == "mulss" and rip_target(i) == 0x146952CB4 for i in dis_cond_rand)
        and any(i.mnemonic == "minss" and rip_target(i) == 0x146926338 for i in dis_cond_rand)
    )
    orig_cond_rand_ok = all(
        [cr_movss, cr_min, cr_max, cr_mul, cr_cmp, cr_seta, cr_bits_ok]
    )
    cond_rand_body = squash(
        strip_cpp_comments(
            extract_between(
                vm_cpp,
                'if (cls == "CBS_Condition_Random")',
                'if (cls == "BCS_ChobiCondition_DemoBuild")',
            )
        )
    )
    port_cond_rand_ok = (
        "float probability32 = static_cast<float>(probability);" in cond_rand_body
        and "if (!(probability32 < 1.0f))" in cond_rand_body
        and "if (!(probability32 > 0.0f))" in cond_rand_body
        and "return probability32 > roll;" in cond_rand_body
        and "static_cast<double>(roll) < probability" not in cond_rand_body
        and "return prob > roll" in ref_py
        and "prob = _f32(float(props.get('Probability', props.get('Value', 0.5))))" in ref_py
        and 'self._f32(float(case.get("Probability", common_prob)))' in oracle_py
        and "got = prob > roll" in oracle_py
    )
    cr_vec = behavioral.get("cond.cbs_random_threshold", {})
    cr_cases = cr_vec.get("input", {}).get("rng_cases", [])
    vector_cond_rand_ok = (
        cr_vec.get("expected", {}).get("all_match") is True
        and any(
            c.get("rng") == 32767 and c.get("Probability") == 1.0 and c.get("expected") is False
            for c in cr_cases
        )
        and any(c.get("rng") == 16384 and c.get("expected") is False for c in cr_cases)
    )
    if orig_cond_rand_ok and port_cond_rand_ok and vector_cond_rand_ok:
        record(
            "PASS",
            "P02C-07b-condition-random",
            "orig 0x14448f6a0: movss prob=[rbx+0x38], and eax,0x7fff, minss 1.0f @0x146926338, maxss 0.0f, "
            "mulss 0x38000100 @0x146952cb4, comiss prob,roll, seta => strict float32 prob>roll; port uses "
            "float32 clamp + probability32 > roll, reference uses _f32 and prob > roll, vector expects "
            "Probability=1.0@32767 false and 0.5@16384 false",
        )
    else:
        record(
            "MISMATCH",
            "P02C-07b-condition-random",
            "orig=%s port=%s vector=%s (cases=%r)"
            % (orig_cond_rand_ok, port_cond_rand_ok, vector_cond_rand_ok, cr_cases),
        )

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
    orig_run_ok = (
        all(run_markers.values())
        and run_strings["depth"] == "the nested script depth limit of %d was reached"
        and run_strings["not_compiled"] == "the target script is not compiled: %s"
    )
    hpp_flat = squash(vm_hpp)
    try:
        engine_meta = json.loads(
            (port_root / "analysis/metadata/engine.json").read_text(encoding="utf-8")
        )
        cooked_depth = (
            engine_meta.get("configs", {})
            .get("default_game_ini", {})
            .get("chobi_script_settings", {})
            .get("MaxNestedScriptDepth")
        )
    except (OSError, ValueError):
        cooked_depth = None
    core_headers = (port_root / "src/story/include/dg/story/recovered_core_handlers.hpp").read_text(
        encoding="utf-8"
    )
    ref_source = (port_root / "tools/gameplay/eventscript_vm_reference.py").read_text(
        encoding="utf-8"
    )
    port_depth_default = (
        "int nested_script_depth_limit = 8;" in hpp_flat
        and "int nested_script_depth_limit = 64;" not in hpp_flat
        and "int nested_script_depth_limit = -1;" not in hpp_flat
        and cooked_depth == "8"
        and "kRunScriptNestedDepthLimit = 8;" in core_headers
        and "nested_script_depth_limit=8," in ref_source
    )
    run_body = squash(
        strip_cpp_comments(
            extract_between(vm_cpp, "bool RecoveredVm::exec_run_script(", "bool RecoveredVm::exec_wait(")
        )
    )
    port_depth_disabled_guard = "if (config_.nested_script_depth_limit >= 0)" in run_body
    port_depth_clamp = "if (depth_limit < 0) { depth_limit = 0; }" in run_body
    port_depth_always = "if (static_cast<int>(nested_depth) >= depth_limit)" in run_body
    port_depth_text = '"the nested script depth limit of %d was reached"' in run_body
    port_not_compiled = (
        '"the target script is not compiled: "' in run_body
        and '"0x14756c360"' in run_body
        and "compile_state != 4" in run_body
        and "config_.script_compile_state" in run_body
    )
    ref_run = squash(
        extract_between(ref_py, "def _exec_run_script(self, cmd):", "def _source_version(")
    )
    ref_run_ok = (
        "max(0, int(self.nested_script_depth_limit))" in ref_run
        and "'the target script is not compiled: ' + detail" in ref_run
        and "'the nested script depth limit of %d was reached' % depth_limit" in ref_run
        and "nested_depth >= depth_limit" in ref_run
    )
    port_run_ok = (
        port_depth_default
        and port_depth_clamp
        and port_depth_always
        and port_depth_text
        and port_not_compiled
        and not port_depth_disabled_guard
        and ref_run_ok
    )
    if orig_run_ok and port_run_ok:
        record(
            "PASS",
            "P02C-08-runscript",
            "orig 0x14448eb60 markers=%s strings=%r; limit [uclass+0x118]->[cdo+0xa8] "
            "(CBS_Settings MaxNestedScriptDepth=%s per DefaultGame.ini/analysis/metadata/engine.json), "
            "clamp negative->0 via cmovs, depth check applied unconditionally, not-compiled branch "
            "0x144487d30->0x14756c360 reachable. Port: default 8 in VmConfig, recovered_core_handlers and "
            "reference, negative clamped to 0, %%d depth message, not-compiled prefix + reasons emitted with "
            "string_va 0x14756c360, no >=0 disable guard; reference mirrors."
            % (run_markers, run_strings, cooked_depth),
        )
    else:
        record(
            "MISMATCH",
            "P02C-08-runscript",
            "orig=%s markers=%s strings=%r port_ok=%s(default=%s clamp=%s always=%s disabled_guard=%s "
            "depth_text=%s not_compiled=%s ref=%s)"
            % (
                orig_run_ok,
                run_markers,
                run_strings,
                port_run_ok,
                port_depth_default,
                port_depth_clamp,
                port_depth_always,
                port_depth_disabled_guard,
                port_depth_text,
                port_not_compiled,
                ref_run_ok,
            ),
        )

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
    port_cf_calls_cbs = "recovered::cbs_command_call_function_execute(view, env)" in cf_body
    port_cf_stores_result = (
        "last_call_function_result_ = recovered::cbs_command_call_function_execute(view, env);"
        in cf_body
    )
    port_cf_builds_view = (
        "recovered::CallFunctionCommandView view;" in cf_body
        and "recovered::CallFunctionEnvironment env;" in cf_body
        and "recovered::parse_call_argument_kind(kind_value->as_string(), parsed)" in cf_body
    )
    port_cf_returns_zero = 'return false;' in cf_body and 'event.kind = "call_function";' in cf_body
    port_cf_comment_bad = "0x14448e030" in cf_body_raw or "0x14448e030" in vm_cpp
    cbs_defines_cf = "CallFunctionResult cbs_command_call_function_execute(" in cbs_cpp
    # Is the cbs CallFunction model wired anywhere outside its own definition?
    wired_hits = []
    for p in (port_root / "src").rglob("*"):
        if p.suffix not in (".cpp", ".cc", ".cxx", ".h", ".hpp"):
            continue
        if p.name in ("recovered_cbs_control.cpp", "recovered_cbs_control.hpp"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if "cbs_command_call_function_execute" in txt:
            wired_hits.append(str(p.relative_to(port_root)).replace("\\", "/"))
    port_cf_ok = (
        port_cf_calls_cbs
        and port_cf_stores_result
        and port_cf_builds_view
        and port_cf_returns_zero
        and not port_cf_comment_bad
        and cbs_defines_cf
        and "src/story/src/recovered_vm.cpp" in wired_hits
    )
    if orig_cf_ok and port_cf_ok:
        record(
            "PASS",
            "P02C-09-callfunction",
            "orig 0x14448da90 (1245B) returns AL=0 (xor al,al 0x14448df42) after resolve 0x144486a90, "
            "arg convert 0x14448d3f0, ProcessEvent [rax+0x250] at 0x14448dd45/0x14448deb2 and param "
            "destroy [rax+0x138] 0x14448df06. Port RecoveredVm::exec_call_function builds the recovered "
            "CallFunctionCommandView/Environment and calls recovered::cbs_command_call_function_execute, "
            "stores last_call_function_result_, returns false with 0x14448df42 citation; wrong "
            "0x14448e030 comment absent; wired hits=%s."
            % (wired_hits,),
        )
    else:
        record(
            "MISMATCH",
            "P02C-09-callfunction",
            "orig=%s port_ok=%s(calls_cbs=%s stores_result=%s builds_view=%s returns_zero=%s bad_comment=%s "
            "cbs_def=%s wired=%s)"
            % (
                orig_cf_ok,
                port_cf_ok,
                port_cf_calls_cbs,
                port_cf_stores_result,
                port_cf_builds_view,
                port_cf_returns_zero,
                port_cf_comment_bad,
                cbs_defines_cf,
                wired_hits,
            ),
        )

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
    for p in (port_root / "src").rglob("*"):
        if p.suffix not in (".cpp", ".cc", ".cxx", ".h", ".hpp"):
            continue
        rel = str(p.relative_to(port_root)).replace("\\", "/")
        if rel.startswith("src/story/"):
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if "ScriptVm" in txt:
            scriptvm_hits.append(rel)
    record(
        "NOTE",
        "P02C-10-reachability",
        "RecoveredVm referenced outside src/story: %s; production trace/runtime code still uses legacy "
        "ScriptVm in %s; candidate self-tests execute RecoveredVm directly. Wiring decision (documented in "
        "reports/tasks/fix04.md): keep legacy ScriptVm in production paths for this fix and treat RecoveredVm "
        "as the original-faithful host reference/conformance oracle; switching production runtime_engine to "
        "RecoveredVm is tracked as a separate wiring task because it needs the full event/save host bridge."
        % (other_hits, scriptvm_hits),
    )
    # dossier summary-vs-pseudocode consistency (root cause for F1/F2 drift)
    stale_early_exit = re.search(r"(?<!no )early exit on false", dossier_json) is not None
    says_no_early_exit = "no early exit on false" in dossier_json
    pseudo_all_entries = "if (bVar2 < bVar1)" in dossier_json
    if says_no_early_exit and not stale_early_exit and pseudo_all_entries:
        record(
            "PASS",
            "P02C-11-dossier",
            "dossier cond_array summary says 'no early exit on false' and its pseudocode loops over all "
            "entries (if (bVar2 < bVar1)); summary and pseudocode agree",
        )
    else:
        record(
            "MISMATCH",
            "P02C-11-dossier",
            "dossier cond_array summary/pseudocode drift: says_no_early_exit=%s stale_early_exit=%s "
            "pseudo_all_entries=%s" % (says_no_early_exit, stale_early_exit, pseudo_all_entries),
        )

    passes = sum(1 for s, _, _ in RESULTS if s == "PASS")
    mismatches = sum(1 for s, _, _ in RESULTS if s == "MISMATCH")
    notes = sum(1 for s, _, _ in RESULTS if s == "NOTE")
    verdict = "MISMATCH" if mismatches else "PASS"
    print("SUMMARY pass=%d mismatch=%d note=%d verdict=%s" % (passes, mismatches, notes, verdict))
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
