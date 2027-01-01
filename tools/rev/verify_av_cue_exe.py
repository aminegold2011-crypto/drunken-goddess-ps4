#!/usr/bin/env python3
"""Verify the p47 A/V cue recovery against the original shipping executable.

Checks (all against bytes of the original exe, never committed):
  * executable identity (SHA-256, size, PE image base);
  * every recovered function entry lies in .text and is either a .pdata
    RUNTIME_FUNCTION start or one of the 14 documented inline/thunk entries;
  * every recovered Ghidra pseudocode blob matches its committed hash/length;
  * all 24 recovered vtables have 6 slot pointers (0x2a0..0x2c8) matching
    av_cue_pseudocode.json byte-for-byte (144 slot checks);
  * all 23 command constructors: expected direct base calls, vtable store,
    and immediate field defaults;
  * key direct call edges inside all 23 executor functions;
  * 24 referenced string literals and their encodings.

Usage:
  python tools/rev/verify_av_cue_exe.py [--exe PATH] [--out PATH]
If the original executable is missing the script emits a JSON blocker and
exits 2 (packaged/CI runs can still use the committed verification JSON).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import av_cue_semantics as S  # noqa: E402

SCHEMA = "dgps4.av-cue-exe-verification/1"
DEFAULT_EXE = Path(r"C:\dgps4-cache\original") / S.EXE_RELATIVE
DEFAULT_OUT = REPO / "analysis" / "rev" / "av_cue_exe_verification.json"
PSEUDOCODE_JSON = REPO / "analysis" / "rev" / "av_cue_pseudocode.json"

# Key direct call targets that must be present in each executor.
EXEC_CALL_CHECKS = {
    "PlayBGM": [0x144D4DC20, 0x144484390, 0x144D56750, 0x144D64500, 0x144D4F700],
    "PlaySE": [0x144484390, 0x144D4DC20, 0x144D4EC80, 0x144D4E820, 0x144D64A50, 0x144D56750],
    "StopBGM": [0x144D4DC20, 0x144D4D070],
    "StopSE": [0x144D4DC20, 0x144D4FE20],
    "SetBGMVolume": [0x144D4DC20, 0x144D65070, 0x144D56750, 0x144D4FAE0, 0x144D563D0],
    "SetChallengeBGMLevel": [0x144D56740, 0x144D56D30, 0x144E12700],
    "SetVoiceEffect": [0x144D528C0, 0x141304720],
    "ClearVoiceEffect": [0x144D51C90, 0x144D56750],
    "PlayMovie": [0x144D816A0, 0x144D56C10, 0x144484390, 0x144D55C10, 0x144DAF700,
                  0x144D563D0, 0x144D56700],
    "PlayFullscreenMovie": [0x143C1D6A0, 0x144484390, 0x144D5A180, 0x144D563D0,
                            0x144D80150, 0x144D80DC0],
    "PlaySkillMovie": [0x144D81E10, 0x144D56560, 0x144D61F60, 0x144D61C90, 0x144E7D8C0,
                       0x144D61BC0, 0x144D563D0],
    "PreloadMovie": [0x144D56740, 0x144D55C10, 0x144D55AF0, 0x144D5B380, 0x144D5BCD0,
                     0x144D563D0],
    "PauseMovie": [0x144D56740, 0x144D56C10, 0x144D4A1C0, 0x143C2DD20, 0x143C2EF70],
    "StopMovie": [0x144D56740, 0x144D56C10, 0x144D4A1C0, 0x144DA49F0],
    "HideFullscreenMovie": [0x144D5A0C0],
    "WaitFullscreenMovie": [0x144D8E640, 0x144D80150, 0x144D563D0],
    "WaitMovieTime": [0x144D8E920, 0x144D56560, 0x144D56750, 0x144D56740, 0x144D55C10,
                      0x143C2DD20, 0x143C2DD10, 0x143C2CBD0, 0x144D563D0],
    "PlaySequence": [0x144D66E10, 0x144D67060, 0x144D56740, 0x144484390, 0x1443B7DF0,
                     0x144D563D0, 0x143EC2D40],
    "Dialogue": [0x144D7C2A0, 0x141205D30, 0x144D56C90, 0x144DE36C0, 0x144D7DEC0,
                 0x144D7E3A0, 0x144D8F910, 0x144DE29B0, 0x144DE2CE0],
    "DialogueNoVoice": [0x144D7C2A0, 0x144D7DEC0, 0x144D7E3A0, 0x144D8F910],
    "VoiceSyncDialogue": [0x144D7C2A0, 0x144D7DEC0, 0x144D7E3A0, 0x144D8F910],
    "AcceptDialogue": [0x144D616A0, 0x144D04390, 0x1411E85C0],
    "ChoiceDialogue": [0x144D616A0, 0x144D04390, 0x1411E85C0],
}

REG64 = {
    "rax": "rax", "eax": "rax", "ax": "rax", "al": "rax", "ah": "rax",
    "rbx": "rbx", "ebx": "rbx", "bx": "rbx", "bl": "rbx", "bh": "rbx",
    "rcx": "rcx", "ecx": "rcx", "cx": "rcx", "cl": "rcx", "ch": "rcx",
    "rdx": "rdx", "edx": "rdx", "dx": "rdx", "dl": "rdx", "dh": "rdx",
    "rsi": "rsi", "esi": "rsi", "si": "rsi", "sil": "rsi",
    "rdi": "rdi", "edi": "rdi", "di": "rdi", "dil": "rdi",
    "rbp": "rbp", "ebp": "rbp", "bp": "rbp", "bpl": "rbp",
    "rsp": "rsp", "esp": "rsp", "sp": "rsp", "spl": "rsp",
    "r8": "r8", "r8d": "r8", "r8w": "r8", "r8b": "r8",
    "r9": "r9", "r9d": "r9", "r9w": "r9", "r9b": "r9",
    "r10": "r10", "r10d": "r10", "r10w": "r10", "r10b": "r10",
    "r11": "r11", "r11d": "r11", "r11w": "r11", "r11b": "r11",
    "r12": "r12", "r12d": "r12", "r12w": "r12", "r12b": "r12",
    "r13": "r13", "r13d": "r13", "r13w": "r13", "r13b": "r13",
    "r14": "r14", "r14d": "r14", "r14w": "r14", "r14b": "r14",
    "r15": "r15", "r15d": "r15", "r15w": "r15", "r15b": "r15",
}


def _version(pkg):
    try:
        return importlib.metadata.version(pkg)
    except Exception:
        return "unknown"


def _hex(v):
    return "0x%x" % v


def _import_pe_tools():
    import capstone  # noqa: F401
    import pefile  # noqa: F401
    return pefile, capstone


def load_pseudocode():
    return json.loads(PSEUDOCODE_JSON.read_text(encoding="utf-8"))


def _pdata_rows(pe, data):
    sec = None
    for s in pe.sections:
        if s.Name.rstrip(b"\0") == b".pdata":
            sec = s
            break
    if sec is None:
        return [], []
    raw = data[sec.PointerToRawData:sec.PointerToRawData + sec.Misc_VirtualSize]
    rows = [struct.unpack_from("<III", raw, i * 12) for i in range(len(raw) // 12)]
    return rows, [r[0] for r in rows]


def _function_chunks(entry_rva, by_start):
    cur = entry_rva
    if cur not in by_start:
        return []
    chunks = []
    seen = set()
    while cur in by_start and cur not in seen:
        seen.add(cur)
        begin, end, _unwind = by_start[cur]
        if end <= cur:
            break
        chunks.append((cur, end))
        if end in by_start and by_start[end][1] > end:
            cur = end
        else:
            break
    return chunks


def _disasm_chunks(md, pe, data, base, chunks):
    out = []
    for r, e in chunks:
        off = pe.get_offset_from_rva(r)
        blob = data[off:off + (e - r)]
        for ins in md.disasm(blob, base + r):
            out.append(ins)
    return out


def _disasm_function(md, pe, data, base, va, by_start):
    chunks = _function_chunks(va - base, by_start)
    if chunks:
        return _disasm_chunks(md, pe, data, base, chunks)
    # Fallback: disassemble linearly until ret (only used for diagnostic).
    off = pe.get_offset_from_rva(va - base)
    out = []
    for ins in md.disasm(data[off:off + 0x400], va):
        out.append(ins)
        if ins.mnemonic in ("ret", "int3"):
            break
    return out


def _verify_ctor(cmd, spec, md, pe, data, base, capstone):
    expected = S.CTOR_CHECKS[cmd]
    va = expected["ctor"]
    chunks = _function_chunks(va - base, pe._p47_by_start)
    if chunks:
        insns = _disasm_chunks(md, pe, data, base, chunks)
    else:
        off = pe.get_offset_from_rva(va - base)
        insns = []
        for ins in md.disasm(data[off:off + 0x400], va):
            insns.append(ins)
            if ins.mnemonic == "ret":
                break
    calls = []
    stores = []
    vtable_stored = False
    this_aliases = {"rcx"}
    regs = {}
    for ins in insns:
        mnemonic = ins.mnemonic
        ops = ins.operands
        if mnemonic == "xor" and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_REG \
                and ops[1].type == capstone.x86.X86_OP_REG \
                and ops[0].reg == ops[1].reg:
            name = REG64.get(ins.reg_name(ops[0].reg))
            if name:
                regs[name] = 0
            continue
        if mnemonic == "mov" and len(ops) == 2 and \
                ops[0].type == capstone.x86.X86_OP_REG:
            dst, src = ops
            if dst.type == capstone.x86.X86_OP_REG:
                dname = REG64.get(ins.reg_name(dst.reg))
                if dname:
                    if src.type == capstone.x86.X86_OP_IMM:
                        regs[dname] = src.imm
                    elif src.type == capstone.x86.X86_OP_REG:
                        sraw = ins.reg_name(src.reg)
                        sname = REG64.get(sraw)
                        # Track 'this' aliases only for full 64-bit movs.
                        if sraw in ("rcx", "rbx", "rdi", "rsi", "rdx", "r8", "r9",
                                    "r10", "r11", "r12", "r13", "r14", "r15") \
                                and sraw in this_aliases and dname == sraw:
                            this_aliases.add(dname)
                        draw = ins.reg_name(dst.reg)
                        if sraw in this_aliases and draw in (
                                "rax", "rbx", "rcx", "rdx", "rsi", "rdi", "rbp", "rsp",
                                "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"):
                            this_aliases.add(dname)
                        if sname in regs:
                            regs[dname] = regs[sname]
            continue
        if mnemonic == "lea" and len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_REG:
            dname = REG64.get(ins.reg_name(ops[0].reg))
            mem = ops[1].mem if ops[1].type == capstone.x86.X86_OP_MEM else None
            if dname and mem is not None and mem.base == capstone.x86.X86_REG_RIP:
                target = ins.address + ins.size + mem.disp
                regs[dname] = target
            continue
        if mnemonic == "call" and len(ops) == 1 and ops[0].type == capstone.x86.X86_OP_IMM:
            calls.append(ops[0].imm)
            continue
        # Memory store with immediate or tracked register.
        if len(ops) == 2 and ops[0].type == capstone.x86.X86_OP_MEM:
            mem = ops[0].mem
            base_name = ins.reg_name(mem.base) if mem.base else None
            is_this = base_name in this_aliases
            val = None
            if ops[1].type == capstone.x86.X86_OP_IMM:
                val = ops[1].imm
            elif ops[1].type == capstone.x86.X86_OP_REG:
                sname = REG64.get(ins.reg_name(ops[1].reg))
                if sname in regs:
                    val = regs[sname]
            if is_this and val is not None:
                width = ops[0].size
                disp = mem.disp
                stores.append((width, disp, val))
                if disp == 0 and width == 8 and val == expected["vtable"]:
                    vtable_stored = True
    call_set = set(calls)
    call_checks = []
    for target in expected["calls"]:
        call_checks.append({"target": _hex(target), "ok": target in call_set})
    stores_found = set(stores)
    store_checks = []
    for width, offset, value in expected["stores"]:
        w = int(width)
        ok = (w, offset, value) in stores_found
        store_checks.append({"width": w, "offset": _hex(offset),
                             "value": _hex(value) if value > 0xffff else value,
                             "ok": ok})
    return {
        "command": cmd,
        "ctor_va": _hex(va),
        "instruction_count": len(insns),
        "direct_calls": sorted({_hex(c) for c in calls}),
        "calls_ok": all(c["ok"] for c in call_checks),
        "call_checks": call_checks,
        "vtable_stored_ok": vtable_stored,
        "expected_vtable": _hex(expected["vtable"]),
        "store_checks": store_checks,
        "stores_ok": all(s["ok"] for s in store_checks),
        "observed_this_stores": len(stores),
    }


def verify(exe_path):
    pefile, capstone = _import_pe_tools()
    exe_path = Path(exe_path)
    result = {
        "schema": SCHEMA,
        "task": S.TASK,
        "tool": {"name": "tools/rev/verify_av_cue_exe.py", "version": "1.0.0"},
        "tooling": {"python": sys.version.split()[0], "pefile": _version("pefile"),
                    "capstone": _version("capstone")},
        "source_exe": {"relative_path": S.EXE_RELATIVE, "expected_sha256": S.EXE_SHA256,
                       "expected_size_bytes": S.EXE_SIZE_BYTES},
        "checks": {},
        "summary": {},
    }
    if not exe_path.exists():
        result["error"] = "original executable not found: %s" % exe_path
        result["summary"] = {"passed": False, "blocker": "exe_missing", "failed_checks": 1,
                             "total_checks": 1}
        return result, 2
    data = exe_path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    failures = []
    identity_ok = (sha == S.EXE_SHA256 and len(data) == S.EXE_SIZE_BYTES)
    if not identity_ok:
        failures.append("exe_identity")
    result["source_exe"].update({"sha256": sha, "size_bytes": len(data),
                                 "image_base": "0x%x" % S.IMAGE_BASE, "identity_ok": identity_ok})
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    if base != S.IMAGE_BASE:
        failures.append("image_base")
    sections = []
    text_sec = None
    for s in pe.sections:
        name = s.Name.rstrip(b"\0").decode("ascii", "replace")
        rec = {"name": name, "va": _hex(base + s.VirtualAddress),
               "virtual_size": s.Misc_VirtualSize, "raw_size": s.SizeOfRawData,
               "characteristics": _hex(s.Characteristics)}
        sections.append(rec)
        if name == ".text":
            text_sec = s
    result["checks"]["sections"] = sections
    rows, starts = _pdata_rows(pe, data)
    by_start = {r[0]: r for r in rows}
    result["checks"]["pdata_runtime_functions"] = len(rows)

    pseudo = load_pseudocode()
    functions = pseudo["functions"]
    vtables = pseudo["vtables"]
    func_entry_set = {int(f["entry_va"], 16) for f in functions}
    vtable_set = {int(v["vtable_va"], 16) for v in vtables}

    # ---- functions membership + pseudocode hashes -------------------------
    fn_fail = []
    in_text = 0
    in_pdata = 0
    non_pdata = []
    text_lo = base + text_sec.VirtualAddress
    text_hi = text_lo + text_sec.Misc_VirtualSize
    for f in functions:
        va = int(f["entry_va"], 16)
        if not (text_lo <= va < text_hi):
            fn_fail.append({"label": f["label"], "entry_va": _hex(va), "reason": "not_in_.text"})
            continue
        in_text += 1
        if va - base in by_start:
            in_pdata += 1
        elif f["label"] in S.NON_PDATA_FUNCTIONS and \
                int(S.NON_PDATA_FUNCTIONS[f["label"]], 16) == va:
            non_pdata.append(f["label"])
        else:
            fn_fail.append({"label": f["label"], "entry_va": _hex(va),
                            "reason": "not_pdata_start_and_not_whitelisted"})
    if set(S.NON_PDATA_FUNCTIONS) != set(non_pdata):
        fn_fail.append({"reason": "non_pdata_whitelist_mismatch",
                        "expected": sorted(S.NON_PDATA_FUNCTIONS), "actual": sorted(non_pdata)})
    fn_ok = len(functions) - len([x for x in fn_fail if x.get("label")])
    result["checks"]["functions"] = {
        "total": len(functions), "in_text": in_text, "pdata_starts": in_pdata,
        "non_pdata_whitelisted": len(non_pdata), "non_pdata_labels": sorted(non_pdata),
        "ok_count": fn_ok, "failed": fn_fail,
    }
    if fn_fail:
        failures.append("functions")
    hash_fail = []
    for f in functions:
        raw = f["pseudocode_text"].encode("utf-8")
        if hashlib.sha256(raw).hexdigest() != f["pseudocode_sha256"] or \
                len(raw) != f["pseudocode_bytes"] or \
                len(f["pseudocode_text"].splitlines()) != f["pseudocode_lines"]:
            hash_fail.append(f["label"])
    result["checks"]["pseudocode_integrity"] = {
        "total": len(functions), "ok_count": len(functions) - len(hash_fail),
        "failed": hash_fail,
    }
    if hash_fail:
        failures.append("pseudocode_integrity")

    # ---- vtables ----------------------------------------------------------
    vt_fail = []
    slot_total = 0
    slot_ok = 0
    vt_detail = []
    for v in vtables:
        va = int(v["vtable_va"], 16)
        row = {"label": v["label"], "vtable_va": _hex(va), "slots": []}
        for off in S.VTABLE_SLOT_OFFSETS:
            slot_total += 1
            off_key = _hex(off)
            expected = v["slots"].get(off_key)
            actual = None
            rva = va + off - base
            try:
                b = pe.get_data(rva, 8)
                if len(b) == 8:
                    actual = struct.unpack("<Q", b)[0]
            except Exception:
                actual = None
            # Slot pointers must resolve into the executable .text range.
            target_in_text = actual is not None and text_lo <= actual < text_hi
            ok = expected is not None and actual is not None and \
                int(expected, 16) == actual and target_in_text
            if ok:
                slot_ok += 1
            else:
                vt_fail.append({"vtable": v["label"], "slot": off_key,
                                "expected": expected, "actual": None if actual is None else _hex(actual)})
            row["slots"].append({"slot": off_key,
                                 "target": None if actual is None else _hex(actual), "ok": ok})
        vt_detail.append(row)
    result["checks"]["vtables"] = {
        "total_vtables": len(vtables), "slots_per_vtable": len(S.VTABLE_SLOT_OFFSETS),
        "slot_checks": slot_total, "slot_ok": slot_ok, "failed": vt_fail,
        "detail": vt_detail,
    }
    if vt_fail:
        failures.append("vtables")

    # ---- constructor checks ----------------------------------------------
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    pe._p47_by_start = by_start
    ctor_details = []
    ctor_fail = []
    for cmd in S.COMMANDS:
        rec = _verify_ctor(cmd, S.COMMAND_SEMANTICS[cmd], md, pe, data, base, capstone)
        ctor_details.append(rec)
        if not rec["calls_ok"] or not rec["vtable_stored_ok"] or not rec["stores_ok"]:
            ctor_fail.append(cmd)
    ctor_call_checks = sum(len(r["call_checks"]) for r in ctor_details)
    ctor_store_checks = sum(len(r["store_checks"]) for r in ctor_details)
    result["checks"]["constructors"] = {
        "commands": len(ctor_details),
        "ctor_entry_checks": len(ctor_details),
        "call_checks": ctor_call_checks,
        "vtable_store_checks": len(ctor_details),
        "store_checks": ctor_store_checks,
        "failed": ctor_fail,
        "detail": ctor_details,
    }
    if ctor_fail:
        failures.append("constructors")

    # ---- executor direct call edges --------------------------------------
    exec_details = []
    exec_fail = []
    exec_call_checks = 0
    for cmd in S.COMMANDS:
        spec = S.COMMAND_SEMANTICS[cmd]
        va = int(spec["execute"], 16)
        insns = _disasm_function(md, pe, data, base, va, by_start)
        direct = sorted({op.imm for ins in insns if ins.mnemonic == "call"
                         for op in ins.operands
                         if op.type == capstone.x86.X86_OP_IMM})
        targets = EXEC_CALL_CHECKS[cmd]
        missing = [t for t in targets if t not in direct]
        exec_call_checks += len(targets)
        rec = {"command": cmd, "execute_va": _hex(va), "ok": not missing,
               "required_calls": [_hex(t) for t in targets],
               "missing": [_hex(t) for t in missing],
               "direct_call_count": len(direct)}
        exec_details.append(rec)
        if missing:
            exec_fail.append(cmd)
    result["checks"]["executor_calls"] = {
        "commands": len(exec_details), "call_checks": exec_call_checks,
        "failed": exec_fail, "detail": exec_details,
    }
    if exec_fail:
        failures.append("executor_calls")

    # ---- semantics mapping vs recovered functions/vtables ----------------
    mapping_fail = []
    for cmd in S.COMMANDS:
        spec = S.COMMAND_SEMANTICS[cmd]
        ctor_va = int(spec["ctor"], 16)
        exec_va = int(spec["execute"], 16)
        vt_va = int(spec["vtable"], 16)
        if ctor_va not in func_entry_set:
            mapping_fail.append({"command": cmd, "field": "ctor", "va": spec["ctor"]})
        if exec_va not in func_entry_set:
            mapping_fail.append({"command": cmd, "field": "execute", "va": spec["execute"]})
        if vt_va not in vtable_set:
            mapping_fail.append({"command": cmd, "field": "vtable", "va": spec["vtable"]})
        if ctor_va != S.CTOR_CHECKS[cmd]["ctor"]:
            mapping_fail.append({"command": cmd, "field": "ctor",
                                 "reason": "semantics_vs_ctor_checks_mismatch"})
        if vt_va != S.CTOR_CHECKS[cmd]["vtable"]:
            mapping_fail.append({"command": cmd, "field": "vtable",
                                 "reason": "semantics_vs_ctor_checks_mismatch"})
    result["checks"]["semantics_mapping"] = {
        "commands": len(S.COMMANDS), "checks": len(S.COMMANDS) * 3,
        "ok_count": len(S.COMMANDS) * 3 - len(mapping_fail), "failed": mapping_fail,
    }
    if mapping_fail:
        failures.append("semantics_mapping")

    # ---- literals ---------------------------------------------------------
    lit_fail = []
    lit_detail = []
    for sva, encoding, text in S.LITERAL_CHECKS:
        va = int(sva, 16)
        expected_bytes = (text.encode("utf-16le") + b"\x00\x00") if encoding == "utf16le" \
            else (text.encode("ascii") + b"\x00")
        try:
            off = pe.get_offset_from_rva(va - base)
            got = data[off:off + len(expected_bytes)]
            ok = got == expected_bytes
        except Exception:
            got = b""
            ok = False
        lit_detail.append({"va": sva, "encoding": encoding, "text": text, "ok": ok,
                           "byte_length": len(expected_bytes)})
        if not ok:
            lit_fail.append({"va": sva, "encoding": encoding, "text": text,
                             "expected_hex": expected_bytes.hex(), "got_hex": got.hex()})
    result["checks"]["literals"] = {
        "total": len(S.LITERAL_CHECKS), "ok_count": len(S.LITERAL_CHECKS) - len(lit_fail),
        "failed": lit_fail, "detail": lit_detail,
    }
    if lit_fail:
        failures.append("literals")

    # ---- summary totals ---------------------------------------------------
    total_checks = 0
    passed_checks = 0
    total_checks += 2  # sha256 + size
    passed_checks += 2 if identity_ok else 0
    total_checks += 1  # image base
    passed_checks += 1 if base == S.IMAGE_BASE else 0
    total_checks += len(functions)
    passed_checks += fn_ok
    total_checks += len(functions)
    passed_checks += len(functions) - len(hash_fail)
    total_checks += slot_total
    passed_checks += slot_ok
    total_checks += len(ctor_details) * 2 + ctor_call_checks + ctor_store_checks
    passed_checks += sum(1 for r in ctor_details if r["calls_ok"]) + \
        sum(1 for r in ctor_details if r["vtable_stored_ok"]) + \
        sum(1 for r in ctor_details for c in r["call_checks"] if c["ok"]) + \
        sum(1 for r in ctor_details for c in r["store_checks"] if c["ok"])
    total_checks += exec_call_checks
    passed_checks += exec_call_checks - sum(len(r["missing"]) for r in exec_details)
    total_checks += len(S.COMMANDS) * 3
    passed_checks += len(S.COMMANDS) * 3 - len(mapping_fail)
    total_checks += len(S.LITERAL_CHECKS)
    passed_checks += len(S.LITERAL_CHECKS) - len(lit_fail)

    result["failures"] = failures
    result["summary"] = {
        "passed": not failures,
        "total_checks": total_checks,
        "passed_checks": passed_checks,
        "failed_checks": total_checks - passed_checks,
        "failed_groups": failures,
    }
    return result, 0 if not failures else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=os.environ.get("DGPS4_ORIGINAL_EXE", str(DEFAULT_EXE)))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)
    result, code = verify(args.exe)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    if code == 2:
        print(json.dumps({"error": result.get("error"), "blocker": "exe_missing"}, indent=2))
    else:
        s = result["summary"]
        print("verified=%s passed_checks=%d/%d failed=%d out=%s" % (
            s["passed"], s["passed_checks"], s["total_checks"], s["failed_checks"],
            out_path))
        if not s["passed"]:
            print(json.dumps(result["failures"], indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
