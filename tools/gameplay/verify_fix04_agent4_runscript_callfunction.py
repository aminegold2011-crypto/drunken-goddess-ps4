#!/usr/bin/env python3
"""Independent original-exe vs port verifier for fix04 RunScript/CallFunction
(agent-4 helper review of agent-24's fix04 branch).

Focus (assigned helper subtask, declared in #fix04):
  * CBS_Command_RunScript Execute 0x14448eb60 (1140 bytes)
  * CBS_Command_CallFunction Execute 0x14448da90 (1245 bytes)

Unlike tools/gameplay/verify_par02_c_vm_original_vs_port.py (owner/agent-35),
this probe re-derives the original semantics directly from the shipping exe
with capstone/pefile and checks the candidate tree (--port-root) for the
exact control flow, including the RunScript call-chain source used by the
recursion / origin / depth checks.

It is designed to run from a helper branch based on origin/main (which does
not contain the recovered VM sources) while pointing --port-root at the
candidate worktree/branch under review.

Usage:
  python tools/gameplay/verify_fix04_agent4_runscript_callfunction.py \
      --port-root C:\\dgps4-a4\\work\\cand-pushed

Exit codes: 0 = no MISMATCH rows, 1 = at least one MISMATCH, 2 = setup error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

try:
    import pefile
    import capstone
    from capstone.x86 import X86_OP_MEM, X86_OP_IMM, X86_REG_RIP
except Exception as exc:  # pragma: no cover
    sys.stderr.write("setup error: capstone/pefile required: %s\n" % exc)
    sys.exit(2)

DEFAULT_EXE = (
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SIZE = 151393064
EXPECTED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)

RUNSCRIPT_VA = 0x14448EB60
RUNSCRIPT_SIZE = 1140
COMPILED_CHECK_VA = 0x144487D30
CALLFUNCTION_VA = 0x14448DA90
CALLFUNCTION_SIZE = 1245
CLASS_SCRIPTINSTANCE_VA = 0x14447C740
CLASS_RUNSCRIPT_VA = 0x14447C820
CLASS_SETTINGS_VA = 0x14447A580
ARG_CONVERT_VA = 0x14448D3F0

STR_SCRIPT_UNRESOLVED = 0x14756C310
STR_COMPILED_NEVER = 0x14756C180
STR_COMPILED_STALE = 0x14756C1D0
STR_NOT_COMPILED_FMT = 0x14756C360
STR_ALREADY_RUNNING = 0x14756C3B0
STR_ORIGIN = 0x14756C430
STR_DEPTH_FMT = 0x14756C4A0
STR_SUBCOMMANDS = 0x147560120

ROWS = []


def record(status, check_id, detail):
    ROWS.append((status, check_id, detail))
    print("%-8s %s: %s" % (status, check_id, detail))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Image:
    def __init__(self, path):
        self.path = path
        self.data = open(path, "rb").read()
        self.pe = pefile.PE(data=self.data, fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = []
        for s in self.pe.sections:
            self.sections.append(
                (self.base + s.VirtualAddress,
                 self.base + s.VirtualAddress + max(s.Misc_VirtualSize, s.SizeOfRawData),
                 s.PointerToRawData, s.SizeOfRawData, s.Name.rstrip(b"\0").decode("ascii", "replace")))
        self.md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.md.detail = True

    def va_to_off(self, va):
        for start, end, raw, raw_size, name in self.sections:
            if start <= va < end:
                off = raw + (va - start)
                if off < raw + raw_size:
                    return off
                if name in (".bss",):
                    return None
        return None

    def read(self, va, n):
        off = self.va_to_off(va)
        if off is None:
            return None
        return self.data[off:off + n]

    def disasm(self, va, size):
        off = self.va_to_off(va)
        if off is None:
            return []
        return list(self.md.disasm(self.data[off:off + size], va))

    def read_cstr_ascii(self, va, limit=96):
        b = self.read(va, limit)
        if not b:
            return None
        out = bytearray()
        for ch in b:
            if ch == 0:
                break
            if ch < 0x20 or ch > 0x7E:
                return None
            out.append(ch)
        return out.decode("ascii") if len(out) >= 4 else None

    def read_wide(self, va, limit=256):
        b = self.read(va, limit)
        if not b or len(b) < 4:
            return None
        out = []
        for i in range(0, len(b) - 1, 2):
            c = b[i] | (b[i + 1] << 8)
            if c == 0:
                break
            if c < 0x20 or c > 0x7E:
                return None
            out.append(chr(c))
        return "".join(out) if len(out) >= 4 else None

    def strings_in_function(self, va, size):
        """Wide and ascii strings referenced by lea [rip+...] in the range."""
        found = []
        for insn in self.disasm(va, size):
            for op in insn.operands:
                if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                    target = insn.address + insn.size + op.mem.disp
                    txt = self.read_wide(target) or self.read_cstr_ascii(target)
                    if txt:
                        found.append(txt)
        return found


def rip_lea_targets(insns):
    out = []
    for insn in insns:
        if insn.mnemonic == "lea":
            for op in insn.operands:
                if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP:
                    out.append(insn.address + insn.size + op.mem.disp)
    return out


def direct_calls(insns):
    out = []
    for insn in insns:
        if insn.mnemonic == "call":
            for op in insn.operands:
                if op.type == X86_OP_IMM:
                    out.append((insn.address, op.imm))
    return out


def find_insn(insns, mnemonic=None, op_str=None, address=None):
    for insn in insns:
        if address is not None and insn.address != address:
            continue
        if mnemonic is not None and insn.mnemonic != mnemonic:
            continue
        if op_str is not None and insn.op_str != op_str:
            continue
        return insn
    return None


def extract_function(text, start_marker, end_marker):
    i = text.find(start_marker)
    if i < 0:
        return ""
    j = text.find(end_marker, i + len(start_marker))
    if j < 0:
        j = len(text)
    return text[i:j]


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


# ---------------------------------------------------------------------------
# Original exe checks
# ---------------------------------------------------------------------------
def check_original(img):
    # --- RunScript disassembly ---
    run = img.disasm(RUNSCRIPT_VA, RUNSCRIPT_SIZE)
    run_calls = direct_calls(run)
    run_call_targets = [t for _, t in run_calls]
    run_leas = rip_lea_targets(run)

    # class getter identities (imported class names from the getter body)
    cls_run = img.strings_in_function(CLASS_RUNSCRIPT_VA, 0xD0)
    cls_inst = img.strings_in_function(CLASS_SCRIPTINSTANCE_VA, 0xD0)
    cls_set = img.strings_in_function(CLASS_SETTINGS_VA, 0xE0)
    id_ok = (
        "CBS_Command_RunScript" in cls_run
        and "CBS_ScriptInstance" in cls_inst
        and "CBS_Settings" in cls_set
    )
    record(
        "PASS" if id_ok else "MISMATCH",
        "ORIG-CLASS-GETTERS",
        "0x14447c820->%s, 0x14447c740->%s, 0x14447a580->%s"
        % (cls_run, cls_inst, cls_set),
    )

    # (a) compiled-cache check is called before the call-chain walk
    call_compiled = next((a for a, t in run_calls if t == COMPILED_CHECK_VA), None)
    call_inst = next((a for a, t in run_calls if t == CLASS_SCRIPTINSTANCE_VA), None)
    call_run_cls = next((a for a, t in run_calls if t == CLASS_RUNSCRIPT_VA), None)
    order_ok = (
        call_compiled is not None
        and call_inst is not None
        and call_run_cls is not None
        and call_compiled < call_inst < call_run_cls
    )
    record(
        "PASS" if order_ok else "MISMATCH",
        "ORIG-RUNSCRIPT-ORDER",
        "call compiled@%s < class CBS_ScriptInstance@%s < class CBS_Command_RunScript@%s"
        % (hex(call_compiled) if call_compiled else None,
           hex(call_inst) if call_inst else None,
           hex(call_run_cls) if call_run_cls else None),
    )

    # (b) strings and success-path markers
    strings_ok = all(
        va in run_leas for va in (
            STR_SCRIPT_UNRESOLVED, STR_NOT_COMPILED_FMT, STR_ALREADY_RUNNING,
            STR_ORIGIN, STR_DEPTH_FMT, STR_SUBCOMMANDS))
    frame_push = 0x144486E60 in run_call_targets
    # (c) depth load [r8d] from [CBS_Settings CDO + 0xa8], clamp cmovs, cmp esi,r8d
    load_depth = find_insn(run, "mov", "r8d, dword ptr [rax + 0xa8]")
    test_depth = find_insn(run, "test", "r8d, r8d")
    clamp = find_insn(run, "cmovs", "r8d, r12d")
    cmp_depth = find_insn(run, "cmp", "esi, r8d")
    jl_ok = None
    if cmp_depth is not None:
        i = run.index(cmp_depth)
        if i + 1 < len(run):
            nxt = run[i + 1]
            jl_ok = nxt.mnemonic in ("jl", "jle", "jge", "jb", "jae") and nxt.mnemonic == "jl"
            jl_target = int(nxt.op_str, 16) if jl_ok and nxt.op_str.startswith("0x") else None
        else:
            jl_target = None
    else:
        jl_target = None
    # (d) esi counter increments only inside the CBS_Command_RunScript IsA branch
    inc_esi = find_insn(run, "inc", "esi")
    counter_ok = False
    counter_detail = "inc esi not found"
    if inc_esi is not None:
        idx = run.index(inc_esi)
        prev_calls = [t for a, t in run_calls if a < inc_esi.address]
        # nearest class getter call before inc esi must be CBS_Command_RunScript
        # (0x14447c820), with the CBS_ScriptInstance test (0x14447c740) earlier.
        sorted_gets = [(a, t) for a, t in run_calls
                       if t in (CLASS_SCRIPTINSTANCE_VA, CLASS_RUNSCRIPT_VA)
                       and a < inc_esi.address]
        nxt_call = next((t for a, t in run_calls if a > inc_esi.address), None)
        loop_ok = (bool(sorted_gets)
                   and sorted_gets[-1][1] == CLASS_RUNSCRIPT_VA
                   and any(t == CLASS_SCRIPTINSTANCE_VA for _, t in sorted_gets)
                   and nxt_call == 0x1414C51D0)
        counter_ok = loop_ok
        counter_detail = (
            "inc esi@%s after class tests %s, next call %s (container compare 0x1414c51d0)"
            % (hex(inc_esi.address),
               [(hex(a), hex(t)) for a, t in sorted_gets], hex(nxt_call) if nxt_call else None))
    # (e) success path: copies container to cmd+0xa0, stores version cmd+0xc8,
    # FName SubCommands via 0x141303e40 then frame_push 0x144486e60.
    store_a0 = find_insn(run, "movups", "xmmword ptr [r13 + 0xa0], xmm0")
    store_c8 = find_insn(run, "mov", "dword ptr [r13 + 0xc8], eax")
    fname_call = next((a for a, t in run_calls if t == 0x141303E40), None)
    push_call = next((a for a, t in run_calls if t == 0x144486E60), None)
    success_ok = bool(store_a0 and store_c8 and fname_call and push_call
                      and fname_call < push_call
                      and STR_SUBCOMMANDS in [t for t in run_leas if t == STR_SUBCOMMANDS])
    rs_ok = (strings_ok and frame_push and load_depth and test_depth and clamp
             and cmp_depth and jl_ok and counter_ok and success_ok)
    record(
        "PASS" if rs_ok else "MISMATCH",
        "ORIG-RUNSCRIPT-DISASM",
        "strings=%s frame_push=%s depth_load=%s clamp=%s cmp='%s' jl=%s "
        "counter_ok=%s(%s) success=%s"
        % (strings_ok, frame_push, bool(load_depth), bool(clamp),
           cmp_depth.op_str if cmp_depth else None, jl_ok, counter_ok,
           counter_detail, success_ok),
    )
    # depth message format: rdx = 0x14756c4a0, r8d = clamped limit at failure
    fmt_depth = find_insn(run, "lea", "rdx, [rip + 0x30dd703]")
    depth_fmt_ok = bool(
        fmt_depth is not None
        and (fmt_depth.address + fmt_depth.size
             + next(op.mem.disp for op in fmt_depth.operands
                    if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP)) == STR_DEPTH_FMT
        and cmp_depth is not None
        and fmt_depth.address > cmp_depth.address)
    # compiled check details
    comp = img.disasm(COMPILED_CHECK_VA, 0x60)
    comp_cmp4 = find_insn(comp, "cmp", "edx, 4")
    comp_state_load = find_insn(comp, "mov", "edx, dword ptr [rcx + 0x40]")
    comp_strings = rip_lea_targets(comp)
    comp_ok = (
        comp_state_load is not None and comp_cmp4 is not None
        and STR_COMPILED_NEVER in comp_strings
        and STR_COMPILED_STALE in comp_strings
        and find_insn(comp, "mov", "al, 1") is not None
    )
    record(
        "PASS" if (comp_ok and depth_fmt_ok) else "MISMATCH",
        "ORIG-COMPILED-CHECK-AND-DEPTH-FMT",
        "compiled_check state=[rcx+0x40] cmp4=%s strings=%s AL1=%s; depth fmt lea@%s -> 0x14756c4a0 r8d(clamped esi compare at %s)"
        % (bool(comp_cmp4), [hex(x) for x in comp_strings],
           bool(find_insn(comp, "mov", "al, 1")),
           hex(fmt_depth.address) if fmt_depth else None,
           hex(cmp_depth.address) if cmp_depth else None),
    )

    # --- CallFunction disassembly ---
    cf = img.disasm(CALLFUNCTION_VA, CALLFUNCTION_SIZE)
    cf_calls = direct_calls(cf)
    cf_targets = [t for _, t in cf_calls]
    call_ctx = next((a for a, t in cf_calls if t == 0x144486A90), None)
    call_findfn = next((a for a, t in cf_calls if t == 0x1414CA610), None)
    call_convert = next((a for a, t in cf_calls if t == ARG_CONVERT_VA), None)
    pe_call_1 = find_insn(cf, "call", "qword ptr [rax + 0x250]")
    destroy = find_insn(cf, "call", "qword ptr [rax + 0x138]")
    xor_al = find_insn(cf, address=0x14448DF42)
    fn_check = find_insn(cf, "cmp", "qword ptr [r13 + 0x80], rsi")
    parms_size = find_insn(cf, "movzx", "edx, word ptr [r15 + 0xb6]")
    count_cmp = find_insn(cf, "cmp", "eax, dword ptr [r13 + 0x90]")
    pe_calls = [i.address for i in cf if i.mnemonic == "call" and i.op_str == "qword ptr [rax + 0x250]"]
    # Code layout order in 0x14448da90:
    #   FunctionName==0 check (db73) -> context resolve (db8b) -> FindFunction (dbbb)
    #   -> param collect/count check (dc69) -> metadata loop -> ParmsSize==0 branch
    #      ProcessEvent(..., nullptr) (dd45)
    #   -> buffer path: defaults -> arg convert (de91) -> ProcessEvent(buffer) (deb2)
    #   -> post-call destroy loop (dee7..df06) -> xor al,al (df42).
    order_cf_ok = bool(
        call_ctx is not None and call_findfn is not None and call_convert is not None
        and len(pe_calls) == 2 and count_cmp is not None
        and fn_check is not None
        and fn_check.address < call_ctx < call_findfn < count_cmp.address
        and pe_calls[0] < call_convert < pe_calls[1]
        and destroy is not None and pe_calls[1] < destroy.address
        and xor_al is not None and destroy.address < xor_al.address
    )
    cf_ok = (
        order_cf_ok and fn_check is not None and parms_size is not None
        and xor_al is not None and xor_al.mnemonic == "xor" and xor_al.op_str == "al, al"
        and destroy is not None
        and find_insn(cf, "cmp", "qword ptr [r13 + 0x80], rsi") is not None
    )
    # function-name check must precede the context resolve call
    fn_before_ctx = bool(fn_check is not None and call_ctx is not None
                         and fn_check.address < call_ctx)
    cf_ok = cf_ok and fn_before_ctx
    conv = img.disasm(ARG_CONVERT_VA, 646)
    conv_span = (conv[-1].address + conv[-1].size - ARG_CONVERT_VA) if conv else 0
    record(
        "PASS" if cf_ok else "MISMATCH",
        "ORIG-CALLFUNCTION-DISASM",
        "fn_check@%s<ctx@%s; findfn@%s; count_cmp@%s; ProcessEvent [rax+0x250]@%s; convert@%s; "
        "destroy [rax+0x138]@%s; xor al,al@%s; parms_size word[r15+0xb6]@%s; argconvert span=%d bytes (%d insns)"
        % (hex(fn_check.address) if fn_check else None,
           hex(call_ctx) if call_ctx else None,
           hex(call_findfn) if call_findfn else None,
           hex(count_cmp.address) if count_cmp else None,
           [hex(x) for x in pe_calls],
           hex(call_convert) if call_convert else None,
           hex(destroy.address) if destroy else None,
           hex(xor_al.address) if xor_al else None,
           hex(parms_size.address) if parms_size else None,
           conv_span, len(conv)),
    )
    return {
        "runscript_inc_esi": inc_esi.address if inc_esi else None,
        "callfunction_pe": pe_calls,
    }


# ---------------------------------------------------------------------------
# Candidate tree checks
# ---------------------------------------------------------------------------
def check_port(port_root, exe_facts):
    vm_cpp = read_text(os.path.join(port_root, "src/story/src/recovered_vm.cpp"))
    vm_hpp = read_text(os.path.join(port_root, "src/story/include/dg/story/recovered_vm.hpp"))
    cbs_cpp = read_text(os.path.join(port_root, "src/story/src/recovered_cbs_control.cpp"))
    cbs_hpp = read_text(os.path.join(port_root, "src/story/include/dg/story/recovered_cbs_control.hpp"))
    core_hpp = read_text(os.path.join(port_root, "src/story/include/dg/story/recovered_core_handlers.hpp"))
    ref_py = read_text(os.path.join(port_root, "tools/gameplay/eventscript_vm_reference.py"))

    missing = [name for name, txt in (
        ("recovered_vm.cpp", vm_cpp), ("recovered_vm.hpp", vm_hpp),
        ("recovered_cbs_control.cpp", cbs_cpp),
        ("recovered_cbs_control.hpp", cbs_hpp),
        ("recovered_core_handlers.hpp", core_hpp),
        ("eventscript_vm_reference.py", ref_py)) if txt is None]
    if missing:
        record("MISMATCH", "PORT-SOURCES",
               "missing candidate files under %s: %s (pass --port-root pointing at the candidate tree)"
               % (port_root, missing))
        return

    vm_nc = strip_comments(vm_cpp)
    run_body = extract_function(vm_nc, "bool RecoveredVm::exec_run_script(",
                                "bool RecoveredVm::exec_wait(")
    cf_body = extract_function(vm_nc, "bool RecoveredVm::exec_call_function(",
                               "bool RecoveredVm::default_native_outcome(")
    jump_body = extract_function(vm_nc, "bool RecoveredVm::relocate_jump_target(",
                                 "bool RecoveredVm::abort(")
    cbs_body = extract_function(strip_comments(cbs_cpp),
                                "CallFunctionResult cbs_command_call_function_execute(",
                                "Shared no-op leaf")

    rows = {}
    # ---- default depth 8 in all three places
    hpp_default = "int nested_script_depth_limit = 8;" in vm_hpp
    core_default = "kRunScriptNestedDepthLimit = 8;" in (core_hpp or "")
    ref_default = "nested_script_depth_limit=8" in (ref_py or "")
    rows["PORT-RUNSCRIPT-DEFAULT-8"] = (
        hpp_default and core_default and ref_default,
        "VmConfig default8=%s, kRunScriptNestedDepthLimit=8=%s, reference default8=%s"
        % (hpp_default, core_default, ref_default))

    # ---- compiled reasons / VAs / clamp / %d / order in exec_run_script
    checks = {
        "unresolved_va": '"0x14756c310"' in run_body and "the script asset could not be resolved" in run_body,
        "compiled_reasons": ('"The script has never been compiled"' in run_body
                             and '"The compiled command cache is stale"' in run_body),
        "compiled_va": '"0x14756c360"' in run_body and "the target script is not compiled: " in run_body,
        "already_va": '"0x14756c3b0"' in run_body,
        "origin_va": '"0x14756c430"' in run_body,
        "depth_va": '"0x14756c4a0"' in run_body and '"the nested script depth limit of %d was reached"' in run_body,
        "clamp0": "if (depth_limit < 0)" in run_body and "depth_limit = 0;" in run_body,
        "depth_ge": ">= depth_limit" in run_body,
    }
    order_vals = [run_body.find(x) for x in (
        "resolve_run_script_target", "target_script == nullptr",
        "compile_state != 4", "already_running", "depth_limit")]
    order_ok = all(v >= 0 for v in order_vals) and order_vals == sorted(order_vals)
    rows["PORT-RUNSCRIPT-DIAGNOSTICS"] = (
        all(checks.values()) and order_ok,
        "checks=%s order_resolve<compiled<recursion<depth=%s"
        % ({k: v for k, v in checks.items() if not v} or "all", order_ok))

    # ---- origin/recursion/depth derivation from frames_
    chain_from_frames = ("for (const Frame& frame : frames_)" in run_body
                         and "chain.push_back(frame.asset_path);" in run_body)
    origin_is_chain0 = ("const bool is_origin = !chain.empty() && target == chain[0];" in run_body)
    nested_counts_nonorigin = ("for (std::size_t i = 1; i < chain.size(); ++i)" in run_body
                               and "if (chain[i] != chain[0])" in run_body
                               and "++nested_depth;" in run_body)
    rows["PORT-RUNSCRIPT-CHAIN-SOURCE"] = (
        chain_from_frames and origin_is_chain0 and nested_counts_nonorigin,
        "chain from frames_=%s; origin==chain[0]=%s; nested_depth counts all frames after root with asset!=chain[0]=%s "
        "(orig inc esi@%s only counts CBS_Command_RunScript ancestors via 0x14447c820 / stops at CBS_ScriptInstance 0x14447c740; "
        "expected call chain must be root + run_script frames, origin should be an explicit run origin)"
        % (chain_from_frames, origin_is_chain0, nested_counts_nonorigin,
           hex(exe_facts.get("runscript_inc_esi") or 0)))

    # ---- Jump relocation interaction (J04)
    jump_clears = ("frames_.clear();" in jump_body
                   and 'frames_.emplace_back(cmd.asset_path, root_commands, position, "jump_target");' in jump_body)
    ref_jump_clears = bool(ref_py and re.search(
        r"self\.frames\s*=\s*\[Frame\(cmd\.asset_path,\s*root_cmds,\s*pos,\s*'jump_target'\)\]", ref_py))
    rows["PORT-RUNSCRIPT-JUMP-INTERACTION-J04"] = (
        not (jump_clears or ref_jump_clears),
        "relocate_jump_target clears ALL frames_ (C++=%s) and Python reference replaces self.frames with a single "
        "jump_target frame (%s). Original: RunScript duplicates subcommands as children of the RunScript command "
        "(0x1414efa90 r8=r13 at 0x14448eebf) and pushes a frame (0x144486e60) while parent commands stay alive; "
        "a Jump inside a nested script only relocates within that script, so active CBS_Command_RunScript ancestors "
        "(counted by esi at inc esi@%s) and the origin ctx+0xd0 check (0x14448ecc5..0x14448ed5f) survive. "
        "In the port, any Jump in a RunScript-nested script destroys the caller chain: return-to-caller is lost, "
        "nested depth under-counts (depth limit bypass), and the B->A recursion check is allowed and later mislabels "
        "B as the origin (0x14756c430). Counterexample: tools/gameplay/fix04_agent4_counterexample.cpp."
        % (jump_clears, ref_jump_clears,
           hex(exe_facts.get("runscript_inc_esi") or 0)))

    # ---- success path frame push
    success_push = ("frames_.emplace_back(target, sub_commands, 0, \"run_script\");" in run_body
                    and "nested_frame_pushed_ = true;" in run_body)
    rows["PORT-RUNSCRIPT-SUCCESS-FRAME"] = (
        success_push and "cmd.sub_commands = sub_commands;" in run_body,
        "success copies sub_commands into cmd and pushes run_script frame=%s" % success_push)

    # ---- CallFunction wiring
    cf_wired = ("recovered::cbs_command_call_function_execute(" in cf_body
                and "return false;" in cf_body and "0x14448df42" in vm_cpp
                and "recovered::CallFunctionCommandView view;" in cf_body)
    order_cf = [cf_body.find(x) for x in (
        "function_name_nonzero = ", "cbs_command_call_function_execute(")]
    cf_order = all(v >= 0 for v in order_cf) and order_cf == sorted(order_cf)
    rows["PORT-CALLFUNCTION-WIRING"] = (
        cf_wired and cf_order,
        "exec_call_function builds CallFunctionCommandView, calls cbs_command_call_function_execute, returns false "
        "(xor al,al 0x14448df42)=%s" % (cf_wired and cf_order))

    cbs_checks = {
        "fn_none_first": "if (!cmd.function_name_nonzero)" in cbs_body,
        "ctx": "if (!env.active_context_resolved)" in cbs_body,
        "target": "if (!env.target_object_resolved)" in cbs_body,
        "function": "if (!env.function_found)" in cbs_body,
        "count": "if (collected.size() != cmd.args.size())" in cbs_body,
        "parms_zero": "if (function.parms_size == 0)" in cbs_body,
        "process_event": "result.process_event_invoked = true;" in cbs_body,
        "destroy": "cbs_call_param_destroyed_after_call" in cbs_body,
        "ret0": "result.execute_return = 0;" in cbs_body,
    }
    cbs_order = [cbs_body.find(x) for x in (
        "if (!cmd.function_name_nonzero)", "if (!env.active_context_resolved)",
        "if (!env.target_object_resolved)", "if (!env.function_found)",
        "collected.size() != cmd.args.size()", "if (function.parms_size == 0)",
        "if (result.argument_conversion_ok)", "cbs_call_param_destroyed_after_call")]
    cbs_order_ok = all(v >= 0 for v in cbs_order) and cbs_order == sorted(cbs_order)
    rows["PORT-CALLFUNCTION-BODY"] = (
        all(cbs_checks.values()) and cbs_order_ok,
        "checks=%s order=%s (matches original call order: fn check@0x14448db73, ctx@0x14448db8b, "
        "FindFunction@0x14448dbbb, count@0x14448dc69, ParmsSize@0x14448dd2b, ProcessEvent@0x14448dd45/0x14448deb2, "
        "destroy@0x14448dee7..0x14448df06)" % ({k: v for k, v in cbs_checks.items() if not v} or "all", cbs_order_ok))

    # ---- CallFunction default env abstraction / Args parser coverage
    default_env = ("env.active_context_resolved = true;" in cf_body
                   and "env.target_object_resolved = true;" in cf_body
                   and "env.function_found = true;" in cf_body
                   and "env.function.parms_size = 0;" in cf_body)
    args_parser_object_only = ('raw_arg.find("Kind")' in cf_body and 'raw_arg.find("Text")' in cf_body)
    record(
        "NOTE",
        "PORT-CALLFUNCTION-ENV-ABSTRACTION",
        "default env is synthetic (active_context/target/function found=true, parms_size=0 => %s); the host has no "
        "UFunction reflection, so a real CallFunction whose UFunction has ParmsSize>0 or collected params would not "
        "match the synthetic zero-param env unless config_.call_function_env is injected. Args parser reads object "
        "{Kind,Text}/{properties:{Kind,Text}} entries only (%s); decoded corpus has Args omitted for all CallFunction "
        "exports, so both paths are unexercised by cooked data."
        % (default_env, args_parser_object_only))

    # ---- corpus evidence
    corpus_path = os.path.join(port_root, "analysis/gameplay/eventscript_vm_recovered.json")
    corpus = None
    try:
        with open(corpus_path, "r", encoding="utf-8") as f:
            corpus = json.load(f)
    except Exception:
        corpus = None
    if corpus:
        cmds = corpus.get("commands", {})
        rs = cmds.get("CBS_Command_RunScript", {})
        cf_cmd = cmds.get("CBS_Command_CallFunction", {})
        cf_props = {p["name"]: p for p in cf_cmd.get("schema", {}).get("properties", [])}
        args_obs = cf_props.get("Args", {}).get("observed", {})
        fn_obs = cf_props.get("FunctionName", {}).get("observed", {})
        record(
            "NOTE",
            "CORPUS-RUNSCRIPT-CALLFUNCTION",
            "RunScript decoded_exports=%s; CallFunction decoded_exports=%s; FunctionName present=%s shapes=%s; "
            "Args present=%s omitted=%s (default zero-param env assumption not checked against real UFunction "
            "metadata in the host)."
            % (rs.get("decoded_exports"), cf_cmd.get("decoded_exports"),
               fn_obs.get("present"), fn_obs.get("shapes"),
               args_obs.get("present"), args_obs.get("omitted")))
    else:
        record("NOTE", "CORPUS-RUNSCRIPT-CALLFUNCTION",
               "analysis/gameplay/eventscript_vm_recovered.json not found under port-root")

    # ---- production reachability (P02C-10)
    refs_outside = []
    src_root = os.path.join(port_root, "src")
    for dirpath, _dirs, files in os.walk(src_root):
        rel = os.path.relpath(dirpath, port_root).replace("\\", "/")
        if rel.startswith("src/story"):
            continue
        for fn in files:
            if not fn.endswith((".cpp", ".hpp", ".h", ".cc")):
                continue
            p = os.path.join(dirpath, fn)
            txt = read_text(p) or ""
            if "RecoveredVm" in txt or "recovered_vm.hpp" in txt:
                refs_outside.append(os.path.relpath(p, port_root).replace("\\", "/"))
    record(
        "NOTE",
        "P02C-10-REACHABILITY",
        "RecoveredVm referenced outside src/story: %s (production runtime still uses legacy ScriptVm; "
        "this is the documented fix04 wiring note, not hidden)." % refs_outside)

    for check_id, (ok, detail) in rows.items():
        record("PASS" if ok else "MISMATCH", check_id, detail)

    # ---- owner verifier / tests presence
    test_cpp = read_text(os.path.join(port_root, "tests/event_runtime/test_recovered_vm_agent29.cpp")) or ""
    has_depth8 = "nested_script_depth_limit = 1;" in test_cpp and "CS_ChainA" in test_cpp
    nested_jump_test = bool(re.search(r"CS_CE", test_cpp)) or bool(
        re.search(r"run_script[\s\S]{0,1200}(relocate|jump_target)", test_cpp))
    record(
        "NOTE",
        "PORT-TESTS-COVERAGE",
        "owner tests include RunScript depth chain fixtures=%s; a test combining Jump inside a RunScript-nested "
        "script is %s (the Jump test comment says 'frames are replaced with a jump_target frame', which encodes the "
        "bug as expected behavior)." % (has_depth8, "present" if nested_jump_test else "absent"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port-root", default=os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..")))
    ap.add_argument("--exe", default=DEFAULT_EXE)
    args = ap.parse_args()

    record("INFO", "EXE-IDENTITY",
           "checking %s" % args.exe)
    if not os.path.exists(args.exe):
        record("MISMATCH", "EXE-IDENTITY", "original exe not found at %s (run python bin/ps4-fetch.py ensure)" % args.exe)
        summary()
        return 1
    size = os.path.getsize(args.exe)
    digest = sha256_file(args.exe)
    ok = size == EXPECTED_EXE_SIZE and digest == EXPECTED_EXE_SHA256
    record("PASS" if ok else "MISMATCH", "EXE-IDENTITY",
           "size=%d sha256=%s" % (size, digest))
    img = Image(args.exe)
    facts = check_original(img)
    check_port(args.port_root, facts)
    return summary()


def summary():
    p = sum(1 for s, _, _ in ROWS if s == "PASS")
    m = sum(1 for s, _, _ in ROWS if s == "MISMATCH")
    n = sum(1 for s, _, _ in ROWS if s == "NOTE")
    verdict = "PASS" if m == 0 else "FAIL"
    print("SUMMARY pass=%d mismatch=%d note=%d verdict=%s" % (p, m, n, verdict))
    return 0 if m == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
