#!/usr/bin/env python3
"""Independent shipping-exe closure probe for p17 agent-7 residual unknowns.

Scope (all facts re-derived from the shipping PE, independent of p09 curated
pseudocode; the p09 dossier is read only for its sha256 cross-reference):

  U10  CBS_Command::FinishExecute native body and downstream call chain
  U4   BCS_ChobiCondition_FamDefeatSealedOnCheer jmp target 0x144d9cac0
  U7   BCS_ChobiContext accessor / weak-target graph used by conditions
  U6   Native ctor defaults for six CBS command/condition classes

The probe verifies the shipping exe size + sha256, decodes every function from
the PE with capstone, follows `.pdata` RUNTIME_FUNCTION chunks (several UE
virtuals are split into contiguous `.pdata` fragments), and asserts the
recovered facts.  It emits:

  analysis/gameplay/p17_agent7_exe_closure.json

Usage:
  python tools/gameplay/p17_agent7_exe_closure_probe.py --build
  python tools/gameplay/p17_agent7_exe_closure_probe.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

try:
    import capstone
    import pefile
except ImportError as exc:  # pragma: no cover
    raise SystemExit("pefile and capstone are required: %s" % exc)

ROOT = Path(__file__).resolve().parents[2]
EXE_PATH = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
DOSSIER_PATH = ROOT / "analysis/gameplay/eventscript_vm_recovered.json"
OUT_PATH = ROOT / "analysis/gameplay/p17_agent7_exe_closure.json"

TEXT_START = 0x140001000
HEX_RE = re.compile(r"^0x[0-9a-f]+$")
FIELD_RE = re.compile(r"\[([a-z0-9]+)(?: \+ (0x[0-9a-f]+))?(?:\])")
RIP_RE = re.compile(r"\[rip ([+-]) (0x[0-9a-f]+)\]")


def hx(value: int) -> str:
    return "0x%x" % value


def hex_sorted(values) -> list[str]:
    return [hx(v) for v in sorted(set(values))]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Checks:
    def __init__(self):
        self.total = 0
        self.failures: list[str] = []

    def check(self, name: str, condition: bool, detail: str = "") -> None:
        self.total += 1
        if not condition:
            self.failures.append("%s%s" % (name, (": " + detail) if detail else ""))

    def require(self, name: str, condition: bool, detail: str = "") -> None:
        if not condition:
            raise SystemExit("fatal probe precondition failed: %s (%s)" % (name, detail))


class PeImage:
    def __init__(self, path: Path):
        self.path = path
        self.size = path.stat().st_size
        self.sha256 = sha256_file(path)
        self.pe = pefile.PE(str(path), fast_load=True)
        self.pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]]
        )
        self.image_base = self.pe.OPTIONAL_HEADER.ImageBase
        self.sections = []
        for sec in self.pe.sections:
            self.sections.append(
                (
                    sec.Name.rstrip(b"\0").decode("ascii", "replace"),
                    self.image_base + sec.VirtualAddress,
                    self.image_base + sec.VirtualAddress + max(sec.Misc_VirtualSize, sec.SizeOfRawData),
                )
            )
        self.text_lo, self.text_hi = self.section_bounds(".text")
        pdata_lo, pdata_hi = self.section_bounds(".pdata")
        raw = self.read_va(pdata_lo, pdata_hi - pdata_lo)
        runtime = []
        for pos in range(0, len(raw) - 11, 12):
            begin, end, _unwind = struct.unpack_from("<III", raw, pos)
            if begin == 0 or end <= begin:
                continue
            runtime.append((self.image_base + begin, self.image_base + end))
        runtime.sort()
        self.runtime = runtime
        self.cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        self.cs.detail = False

    def section_bounds(self, name: str):
        for sec_name, lo, hi in self.sections:
            if sec_name == name:
                return lo, hi
        raise SystemExit("missing PE section %s" % name)

    def read_va(self, va: int, size: int) -> bytes:
        if not any(lo <= va < hi for _name, lo, hi in self.sections):
            return b""
        try:
            return self.pe.get_data(va - self.image_base, size)
        except pefile.PEFormatError:
            return b""

    def group_for(self, va: int):
        """Return contiguous .pdata group (chunks) containing va, or None."""
        for index, (begin, end) in enumerate(self.runtime):
            if begin <= va < end:
                chunks = [(begin, end)]
                cursor = end
                for nxt_begin, nxt_end in self.runtime[index + 1:]:
                    if nxt_begin != cursor:
                        break
                    chunks.append((nxt_begin, nxt_end))
                    cursor = nxt_end
                return chunks
        return None

    def disasm_insns(self, va: int, size: int, stop_after_jmp: bool = False):
        code = self.read_va(va, size)
        insns = []
        for insn in self.cs.disasm(code, va):
            if insn.mnemonic == "int3":
                break
            insns.append(insn)
            if stop_after_jmp and insn.mnemonic == "jmp" and HEX_RE.match(insn.op_str):
                break
        return insns

    def disasm_leaf(self, va: int, max_bytes: int = 64):
        return self.disasm_insns(va, max_bytes, stop_after_jmp=True)

    def read_cstr(self, va: int, max_len: int = 96):
        raw = self.read_va(va, max_len)
        end = raw.find(b"\0")
        if end < 0:
            return None
        try:
            text = raw[:end].decode("ascii")
        except UnicodeDecodeError:
            return None
        if not text or any(ord(ch) < 32 or ord(ch) > 126 for ch in text):
            return None
        return text

    def read_wstr(self, va: int, max_chars: int = 128):
        raw = self.read_va(va, max_chars * 2)
        chars = []
        for pos in range(0, len(raw) - 1, 2):
            code = struct.unpack_from("<H", raw, pos)[0]
            if code == 0:
                break
            if code < 32 or code > 126:
                return None
            chars.append(chr(code))
        return "".join(chars) if chars else None


def analyze_insns(va: int, insns) -> dict:
    calls: list[str] = []
    unconditional_jmps: list[str] = []
    fields: set[int] = set()
    immediates: set[int] = set()
    rip_refs: set[int] = set()
    branch_mnemonics: set[str] = set()
    ret_vas: list[str] = []
    texts: list[str] = []

    for insn in insns:
        mnemonic = insn.mnemonic
        operand = insn.op_str
        text = ("%s %s" % (mnemonic, operand)).strip()
        texts.append(text)
        if mnemonic == "call":
            if HEX_RE.match(operand):
                calls.append(operand)
            else:
                calls.append("indirect:%s" % operand)
        elif mnemonic == "jmp":
            if HEX_RE.match(operand):
                unconditional_jmps.append(operand)
        elif mnemonic.startswith("j"):
            branch_mnemonics.add(mnemonic)
        if mnemonic == "ret":
            ret_vas.append(hx(insn.address))

        for match in FIELD_RE.finditer(operand):
            reg, disp = match.group(1), match.group(2)
            if disp and reg not in ("rsp", "rbp", "rip"):
                value = int(disp, 16)
                if value < 0x10000:
                    fields.add(value)
        for match in RIP_RE.finditer(operand):
            offset = int(match.group(2), 16)
            target = insn.address + insn.size + (offset if match.group(1) == "+" else -offset)
            rip_refs.add(target)
        if mnemonic not in ("call", "jmp") and not mnemonic.startswith("j") and "[" not in operand.split(",")[-1]:
            # Operand list parsing: only standalone hex/decimal immediate operands.
            for part in [p.strip() for p in operand.split(",")]:
                if HEX_RE.match(part):
                    immediates.add(int(part, 16))

    last = insns[-1] if insns else None
    end_va = (last.address + last.size) if last else va
    tail_target = None
    if last is not None and last.mnemonic == "jmp" and HEX_RE.match(last.op_str):
        tail_target = last.op_str
    facts = {
        "va": hx(va),
        "end_va": hx(end_va),
        "bytes": end_va - va,
        "instruction_count": len(insns),
        "calls": calls,
        "unconditional_jmps": unconditional_jmps,
        "tail_target": tail_target,
        "fields": hex_sorted(fields),
        "immediates": hex_sorted(immediates),
        "rip_refs": hex_sorted(rip_refs),
        "branch_mnemonics": sorted(branch_mnemonics),
        "ret_vas": ret_vas,
        "last_insn": ("%s %s" % (last.mnemonic, last.op_str)).strip() if last else None,
    }
    if len(insns) <= 40:
        facts["instructions"] = texts
    return facts, texts


def record_function(img: PeImage, checks: Checks, key: str, va: int, *, leaf: bool = False,
                    stop_after_jmp: bool = False, size: int | None = None,
                    expected_calls: list[str] | None = None,
                    end_va: int | None = None):
    chunks = None
    if leaf:
        insns = img.disasm_leaf(va)
        group = img.group_for(va)
        if group:
            chunks = [[hx(a), hx(b)] for a, b in group]
    else:
        group = img.group_for(va)
        if group is not None:
            checks.check("%s:pdata_starts_at_va" % key, group[0][0] == va,
                         "group starts %s expected %s" % (hx(group[0][0]), hx(va)))
            end = group[-1][1]
            if end_va is not None:
                checks.check("%s:end_limit_in_group" % key,
                             any(a < end_va <= b for a, b in group),
                             "end=%s group_end=%s" % (hx(end_va), hx(end)))
                end = end_va
            raw_chunks = []
            for a, b in group:
                if a >= end:
                    break
                raw_chunks.append((a, min(b, end)))
            chunks = [[hx(a), hx(b)] for a, b in raw_chunks]
            insns = img.disasm_insns(va, end - va, stop_after_jmp=stop_after_jmp)
        else:
            insns = img.disasm_leaf(va)
    checks.check("%s:decoded" % key, len(insns) > 0, "no instructions decoded at %s" % hx(va))
    facts, texts = analyze_insns(va, insns)
    if chunks:
        facts["pdata_chunks"] = chunks
        facts["pdata_span_bytes"] = sum(int(b, 16) - int(a, 16) for a, b in chunks)
    else:
        facts["pdata_chunks"] = []
        facts["pdata_span_bytes"] = 0
    if size is not None:
        checks.check("%s:pdata_span" % key, facts["pdata_span_bytes"] == size,
                     "pdata_span=%d expected %d" % (facts["pdata_span_bytes"], size))
    if expected_calls is not None:
        checks.check("%s:calls" % key, facts["calls"] == expected_calls,
                     "calls=%s expected=%s" % (facts["calls"], expected_calls))
    facts["_texts"] = texts
    return facts


def public_facts(facts: dict) -> dict:
    return {k: v for k, v in facts.items() if not k.startswith("_")}


def fields_exact(checks: Checks, key: str, facts: dict, expected: list[str]) -> None:
    checks.check("%s:fields_exact" % key, facts["fields"] == expected,
                 "fields=%s expected=%s" % (facts["fields"], expected))


def fields_include(checks: Checks, key: str, facts: dict, required: list[str]) -> None:
    missing = [x for x in required if x not in facts["fields"]]
    checks.check("%s:fields_include" % key, not missing, "missing=%s" % missing)


def imms_include(checks: Checks, key: str, facts: dict, required: list[str]) -> None:
    missing = [x for x in required if x not in facts["immediates"]]
    checks.check("%s:imms_include" % key, not missing, "missing=%s" % missing)


def rips_include(checks: Checks, key: str, facts: dict, required: list[str]) -> None:
    missing = [x for x in required if x not in facts["rip_refs"]]
    checks.check("%s:rips_include" % key, not missing, "missing=%s" % missing)


def has_text(checks: Checks, key: str, facts: dict, text: str) -> None:
    checks.check("%s:text[%s]" % (key, text), text in facts["_texts"], "not found")


# ---------------------------------------------------------------------------
# U10 - CBS_Command::FinishExecute native body
# ---------------------------------------------------------------------------
def build_u10(img: PeImage, checks: Checks) -> dict:
    # Native function table at 0x147562800: (ASCII name VA, native fn VA) pairs.
    table_va = 0x147562800
    raw = img.read_va(table_va, 0x200)
    entries = []
    for index in range(0, len(raw) // 16):
        name_va, fn_va = struct.unpack_from("<QQ", raw, index * 16)
        name = img.read_cstr(name_va, 96)
        if name is None or not (img.text_lo <= fn_va < img.text_hi):
            break
        entries.append({"index": index, "entry_va": hx(table_va + index * 16),
                        "name_va": hx(name_va), "name": name, "fn_va": hx(fn_va)})
    by_name = {e["name"]: e for e in entries}
    expected_table = {
        "BuildDetailsTitle": "0x144480f80",
        "Execute": "0x144481480",
        "FinishAfterSeconds": "0x144481740",
        "FinishExecute": "0x1444817c0",
        "FinishOnNextTick": "0x1444817e0",
        "GetContextAs": "0x144481900",
        "GetDebugLabel": "0x144481ac0",
        "GetDetailsChipColor": "0x144481b80",
        "GetInstance": "0x144481c30",
        "RunSectionThenFinish": "0x144483850",
    }
    checks.check("u10:table_entry_count", len(entries) == len(expected_table),
                 "found %d entries %s" % (len(entries), [e["name"] for e in entries]))
    for name, fn in expected_table.items():
        checks.check("u10:table[%s]" % name,
                     name in by_name and by_name[name]["fn_va"] == fn,
                     "observed=%s expected=%s" % (by_name.get(name, {}).get("fn_va"), fn))

    functions = {}

    # FinishExecute / FinishOnNextTick thunks (FInt8/Frame pointer advance at
    # FFrame+0x20 then tail-jump to the native body).
    for key, va, tail in (
        ("FinishExecute_thunk", 0x1444817c0, "0x144486980"),
        ("FinishOnNextTick_thunk", 0x1444817e0, "0x1444869f0"),
    ):
        facts = record_function(img, checks, "u10:" + key, va, leaf=True)
        functions[key] = facts
        checks.check("u10:%s:bytes" % key, facts["bytes"] == 26, "bytes=%d" % facts["bytes"])
        checks.check("u10:%s:tail" % key, facts["tail_target"] == tail,
                     "tail=%s expected=%s" % (facts["tail_target"], tail))
        checks.check("u10:%s:instructions" % key,
                     facts.get("instructions") == [
                         "mov rax, qword ptr [rdx + 0x20]",
                         "xor r8d, r8d",
                         "test rax, rax",
                         "setne r8b",
                         "add r8, rax",
                         "mov qword ptr [rdx + 0x20], r8",
                         "jmp " + tail,
                     ],
                     "instructions=%s" % facts.get("instructions"))
        fields_exact(checks, "u10:" + key, facts, ["0x20"])

    facts = record_function(img, checks, "u10:FinishOnNextTick_zero_delay", 0x1444869f0, leaf=True)
    functions["FinishOnNextTick_zero_delay"] = facts
    checks.check("u10:FinishOnNextTick_zero_delay:instructions",
                 facts.get("instructions") == ["xorps xmm1, xmm1", "jmp 0x144486710"],
                 "instructions=%s" % facts.get("instructions"))
    checks.check("u10:FinishOnNextTick_zero_delay:bytes", facts["bytes"] == 8,
                 "bytes=%d" % facts["bytes"])

    # FinishExecute native body 0x144486980.
    facts = record_function(img, checks, "u10:FinishExecute_body", 0x144486980,
                            expected_calls=["0x141504aa0"])
    functions["FinishExecute_body"] = facts
    checks.check("u10:FinishExecute_body:pdata_span", facts["pdata_span_bytes"] == 107,
                 "span=%d" % facts["pdata_span_bytes"])
    checks.check("u10:FinishExecute_body:jmp_engine",
                 facts["unconditional_jmps"] == ["0x14448a680"],
                 "jmps=%s" % facts["unconditional_jmps"])
    fields_exact(checks, "u10:FinishExecute_body", facts,
                 ["0x40", "0x44", "0x4c", "0xc8", "0x110", "0x114", "0x118"])
    for text in (
        "cmp byte ptr [rcx + 0x4c], 0",
        "cmp dword ptr [rax + 0x114], r8d",
        "cmp dword ptr [rax + 0x118], r9d",
        "cmp qword ptr [rax + 0xc8], rbx",
        "cmp cl, 2",
        "cmp cl, 1",
        "mov byte ptr [rbx + 0x4c], 1",
    ):
        has_text(checks, "u10:FinishExecute_body", facts, text)

    # Finishing engine: 0x14448a680 (entry), 0x14448a1d0 (post-execution),
    # 0x144488b70 (pump), 0x144486310 (transient reset), 0x144486710 (delayed).
    facts = record_function(img, checks, "u10:finish_engine", 0x14448a680)
    functions["finish_engine_0x14448a680"] = facts
    checks.check("u10:finish_engine:pdata_span", facts["pdata_span_bytes"] == 0x10a,
                 "span=%d" % facts["pdata_span_bytes"])
    checks.check("u10:finish_engine:calls",
                 facts["calls"] == ["0x141402360", "0x14448a1d0", "0x144488b70", "0x1414d0a20"],
                 "calls=%s" % facts["calls"])
    fields_exact(checks, "u10:finish_engine", facts,
                 ["0xc", "0xc8", "0x110", "0x114", "0x118", "0x128", "0x131"])
    checks.check("u10:finish_engine:immediates",
                 facts["immediates"] == ["0x10", "0x20", "0x10200000"],
                 "immediates=%s" % facts["immediates"])
    checks.check("u10:finish_engine:rip_refs",
                 facts["rip_refs"] == ["0x14891bb00", "0x14891bb08"],
                 "rip_refs=%s" % facts["rip_refs"])

    facts = record_function(img, checks, "u10:post_exec", 0x14448a1d0)
    functions["post_exec_0x14448a1d0"] = facts
    checks.check("u10:post_exec:calls",
                 facts["calls"] == ["0x141402360", "0x144486310", "0x144489b50",
                                    "0x1414d0a20", "0x144488c50"],
                 "calls=%s" % facts["calls"])
    fields_include(checks, "u10:post_exec", facts,
                   ["0x40", "0x44", "0x4c", "0x58", "0xb8", "0xc8",
                    "0x110", "0x114"])
    imms_include(checks, "u10:post_exec", facts, ["0x10", "0x20", "0x10200000"])
    checks.check("u10:post_exec:pdata_span", facts["pdata_span_bytes"] == 0x11a,
                 "span=%d" % facts["pdata_span_bytes"])

    facts = record_function(img, checks, "u10:resume_pump", 0x144488b70)
    functions["resume_pump_0x144488b70"] = facts
    checks.check("u10:resume_pump:pdata_span", facts["pdata_span_bytes"] == 0xd2,
                 "span=%d" % facts["pdata_span_bytes"])
    checks.check("u10:resume_pump:calls_include",
                 set(["0x141402360", "0x14448b2d0", "0x1414d0a20"]).issubset(set(facts["calls"])),
                 "calls=%s" % facts["calls"])
    fields_include(checks, "u10:resume_pump", facts, ["0xc", "0x110", "0x131", "0x132"])
    checks.check("u10:resume_pump:rip_refs",
                 facts["rip_refs"] == ["0x14891bb00", "0x14891bb08"],
                 "rip_refs=%s" % facts["rip_refs"])

    facts = record_function(img, checks, "u10:reset_transient", 0x144486310)
    functions["reset_transient_0x144486310"] = facts
    for call in ("0x141504aa0", "0x142fb0e70", "0x142f3cdc0", "0x142f42cc0",
                 "0x141177390", "0x141505fd0", "0x141176cc0"):
        checks.check("u10:reset_transient:call[%s]" % call, call in facts["calls"],
                     "calls=%s" % facts["calls"])
    fields_include(checks, "u10:reset_transient", facts,
                   ["0x38", "0x4d", "0x50", "0x58", "0x68", "0x70", "0x78"])

    facts = record_function(img, checks, "u10:finish_after_seconds", 0x144486710)
    functions["finish_after_seconds_0x144486710"] = facts
    checks.check("u10:finish_after_seconds:pdata_span", facts["pdata_span_bytes"] == 0x26f,
                 "span=%d" % facts["pdata_span_bytes"])
    checks.check("u10:finish_after_seconds:call_reset", "0x144486310" in facts["calls"],
                 "calls=%s" % facts["calls"])
    checks.check("u10:finish_after_seconds:call_getworld",
                 "indirect:qword ptr [rax + 0x170]" in facts["calls"],
                 "calls=%s" % facts["calls"])
    checks.check("u10:finish_after_seconds:callback",
                 "0x144486980" in facts["rip_refs"],
                 "rip_refs=%s" % facts["rip_refs"])
    fields_include(checks, "u10:finish_after_seconds", facts,
                   ["0x30", "0x38", "0x4d", "0x50", "0x135"])
    has_text(checks, "u10:finish_after_seconds", facts, "mov byte ptr [rbx + 0x4d], 1")

    facts = record_function(img, checks, "u10:bcs_finish_hook", 0x144d56700)
    functions["bcs_finish_hook_0x144d56700"] = facts
    checks.check("u10:bcs_finish_hook:pdata_span", facts["pdata_span_bytes"] == 0x35,
                 "span=%d" % facts["pdata_span_bytes"])
    checks.check("u10:bcs_finish_hook:calls", facts["calls"] == ["0x144d56560"],
                 "calls=%s" % facts["calls"])
    checks.check("u10:bcs_finish_hook:jmps",
                 facts["unconditional_jmps"] == ["0x144d56560", "0x144486980"],
                 "jmps=%s" % facts["unconditional_jmps"])
    fields_exact(checks, "u10:bcs_finish_hook", facts, ["0x90"])
    has_text(checks, "u10:bcs_finish_hook", facts, "cmp byte ptr [rcx + 0x90], 0")
    has_text(checks, "u10:bcs_finish_hook", facts, "mov byte ptr [rcx + 0x90], 1")

    # Structural facts for the two downstream pump helpers (not lifted to C).
    for key, va, expected_span, end_va, required_fields in (
        ("pump_iteration", 0x14448b2d0, 0x615, 0x14448b8e5, ["0xc8", "0x110", "0x114"]),
        ("pump_post_step", 0x144488c50, 0x2b8, 0x144488f08, ["0x110", "0x114", "0x118"]),
    ):
        facts = record_function(img, checks, "u10:" + key, va, end_va=end_va)
        functions[key + "_" + hx(va)] = facts
        checks.check("u10:%s:pdata_span" % key, facts["pdata_span_bytes"] == expected_span,
                     "span=%d" % facts["pdata_span_bytes"])
        fields_include(checks, "u10:" + key, facts, required_fields)

    table_lookup = {name: by_name[name]["fn_va"] for name in expected_table if name in by_name}
    return {
        "status": "resolved",
        "summary": (
            "Native table entry FinishExecute=0x1444817c0 is a 26-byte thunk that advances the "
            "FFrame bytecode pointer at FFrame+0x20 iff non-null, then tail-jumps to native body "
            "0x144486980. Body validates cmd+0x4c==0, resolves weakptr cmd+0x30 to CBS_ExecutionContext "
            "at 0x141504aa0, requires ctx+0x114==cmd+0x40, ctx+0x118==cmd+0x44, ctx+0xc8==cmd and "
            "ctx+0x110 in {1,2}; sets cmd+0x4c=1 and tail-jumps to finish engine 0x14448a680."
        ),
        "native_table": {"va": hx(table_va), "entries": entries, "lookup": table_lookup},
        "functions": {k: public_facts(v) for k, v in functions.items()},
        "contract": {
            "entry": "0x1444817c0",
            "body": "0x144486980",
            "engine": "0x14448a680",
            "post_exec": "0x14448a1d0",
            "resume_pump": "0x144488b70",
            "transient_reset": "0x144486310",
            "delayed_wait": "0x144486710",
            "bcs_finish_hook": "0x144d56700",
            "state_machine": (
                "cmd+0x4c completed guard; cmd+0x30 weakptr -> ctx; generation/seq at "
                "cmd+0x40/0x44 must match ctx+0x114/0x118; ctx+0xc8 must equal cmd; "
                "ctx+0x110 in {1,2}; engine sets ctx+0x110=1, optionally clears ctx+0x128 "
                "when ctx+0x131==0, runs post_exec, then pumps while ctx+0x110==1"
            ),
        },
        "remaining": [
            "Downstream pump helpers 0x14448b2d0 (%d decoded insns) and 0x144488c50 "
            "(%d decoded insns) are structurally checked (calls/fields/pdata) but not "
            "lifted line-by-line; not required for the FinishExecute entry contract." % (
                functions["pump_iteration_0x14448b2d0"]["instruction_count"],
                functions["pump_post_step_0x144488c50"]["instruction_count"],
            )
        ],
    }


# ---------------------------------------------------------------------------
# U4 - BCS_ChobiCondition_FamDefeatSealedOnCheer target
# ---------------------------------------------------------------------------
def build_u4(img: PeImage, checks: Checks) -> dict:
    functions = {}

    eval_facts = record_function(img, checks, "u4:evaluate", 0x144d914a0,
                                 stop_after_jmp=True)
    functions["evaluate_0x144d914a0"] = eval_facts
    checks.check("u4:evaluate:jmp_target",
                 eval_facts["tail_target"] == "0x144d9cac0",
                 "tail=%s" % eval_facts["tail_target"])
    checks.check("u4:evaluate:instruction_count", eval_facts["instruction_count"] == 1,
                 "count=%d" % eval_facts["instruction_count"])

    target = record_function(img, checks, "u4:target", 0x144d9cac0,
                             expected_calls=["indirect:qword ptr [rax + 0x170]", "0x144d49b10"])
    functions["target_0x144d9cac0"] = target
    checks.check("u4:target:pdata_span", target["pdata_span_bytes"] == 0x53,
                 "span=%d" % target["pdata_span_bytes"])
    checks.check("u4:target:instruction_count", target["instruction_count"] == 25,
                 "count=%d" % target["instruction_count"])
    fields_exact(checks, "u4:target", target, ["0xb8", "0x121", "0x170", "0x340"])
    for text in (
        "call qword ptr [rax + 0x170]",
        "call 0x144d49b10",
        "mov rax, qword ptr [rax + 0xb8]",
        "mov rax, qword ptr [rax + 0x340]",
        "cmp byte ptr [rax + 0x121], 0",
        "mov al, 1",
        "xor al, al",
    ):
        has_text(checks, "u4:target", target, text)

    getter = record_function(img, checks, "u4:subsystem_resolver", 0x144d49b10)
    functions["subsystem_resolver_0x144d49b10"] = getter
    checks.check("u4:subsystem_resolver:calls",
                 getter["calls"] == ["0x144d01be0", "0x14141a2a0", "0x144d01be0"],
                 "calls=%s" % getter["calls"])
    checks.check("u4:subsystem_resolver:tail", getter["tail_target"] == "0x142f072e0",
                 "tail=%s" % getter["tail_target"])
    fields_include(checks, "u4:subsystem_resolver", getter, ["0x30", "0x38", "0x9e8"])
    has_text(checks, "u4:subsystem_resolver", getter, "lea rcx, [rdi + 0x9e8]")

    class_getter = record_function(img, checks, "u4:main_game_subsystem_class", 0x144d01be0)
    functions["main_game_subsystem_class_getter_0x144d01be0"] = class_getter
    checks.check("u4:class_getter:name",
                 img.read_wstr(0x147915e60) == "BCS_MainGameSubsystem",
                 "name=%r" % img.read_wstr(0x147915e60))
    checks.check("u4:class_getter:class_size", "0x6c8" in class_getter["immediates"],
                 "immediates=%s" % class_getter["immediates"])
    rips_include(checks, "u4:class_getter", class_getter,
                 ["0x147915e60", "0x1478e77d0", "0x148afdf80", "0x148afdf88", "0x144d0f260"])
    for call in ("0x1413ec640", "0x1414edc40"):
        checks.check("u4:class_getter:call[%s]" % call, call in class_getter["calls"],
                     "calls=%s" % class_getter["calls"])

    return {
        "status": "resolved_chain_semantic_names_open",
        "summary": (
            "FamDefeatSealedOnCheer evaluate 0x144d914a0 is a leaf jmp to 0x144d9cac0. Target: "
            "if arg rcx non-null, call vtable slot +0x170 (GetWorld, 0x144487200); resolve "
            "BCS_MainGameSubsystem via world+0x9e8 (0x144d49b10 -> 0x142f072e0); read [MGS+0xb8] "
            "-> [obj+0x340] -> byte [obj+0x121]; return that byte != 0, false on any null."
        ),
        "class_getter": {
            "va": "0x144d01be0",
            "class_name": "BCS_MainGameSubsystem",
            "name_string_va": "0x147915e60",
            "class_slot_va": "0x148afdf80",
            "metadata_va": "0x1478e77d0",
            "secondary_slot_va": "0x148afdf88",
            "class_size": "0x6c8",
            "ctor_wrapper": "0x144d0f260",
        },
        "chain": [
            {"step": 1, "va": "0x144d9cacc", "op": "call qword ptr [rax + 0x170] (GetWorld)"},
            {"step": 2, "va": "0x144d9cada", "op": "call 0x144d49b10 (world -> BCS_MainGameSubsystem)"},
            {"step": 3, "va": "0x144d9cae4", "op": "mov rax, qword ptr [rax + 0xb8]"},
            {"step": 4, "va": "0x144d9caf0", "op": "mov rax, qword ptr [rax + 0x340]"},
            {"step": 5, "va": "0x144d9cafc", "op": "cmp byte ptr [rax + 0x121], 0"},
            {"step": 6, "va": "0x144d9cb05", "op": "mov al, 1 iff non-null chain and byte != 0"},
        ],
        "functions": {k: public_facts(v) for k, v in functions.items()},
        "remaining": [
            "Semantic property/class names for MGS+0xb8, object+0x340 and byte+0x121 are not "
            "bound by this static probe; field offsets and null/bool contract are confirmed.",
            "Next probe: map UClass property offsets in the exe registration block or attach a "
            "debugger to 0x144d9cac0 and inspect object class names at each dereference."
        ],
    }


# ---------------------------------------------------------------------------
# U7 - BCS_ChobiContext accessor / weak target graph
# ---------------------------------------------------------------------------
CONDITION_EVALS = [
    # (class short name, evaluate VA, second accessor, tested byte offset, load form)
    ("BCS_ChobiCondition_BarDrinkUsed", 0x144d90970, 0x144d56dc0, 0x212, "cmp byte ptr [rax + 0x212], 0"),
    ("BCS_ChobiCondition_SearchResumed", 0x144d92880, 0x144d56dc0, 0x1f0, "cmp byte ptr [rax + 0x1f0], 0"),
    ("BCS_ChobiCondition_FamRoomDocumentsRead", 0x144d91630, 0x144d56dc0, 0x211, "cmp byte ptr [rax + 0x211], 0"),
    ("BCS_ChobiCondition_NewGame", 0x144d924e0, 0x144d56d30, 0x198, "movzx eax, byte ptr [rax + 0x198]"),
    ("BCS_ChobiCondition_AfterRetry", 0x144d90910, 0x144d56d30, 0x199, "movzx eax, byte ptr [rax + 0x199]"),
    ("BCS_ChobiCondition_LevelAdvanced", 0x144d92410, 0x144d56ca0, 0x45a, "movzx eax, byte ptr [rax + 0x45a]"),
]


def build_u7(img: PeImage, checks: Checks) -> dict:
    functions = {}

    # Leaf dispatch wrappers used by commands (0x144d56740) and conditions
    # (0x144d56780).
    for key, va, target in (
        ("cmd_root_accessor_0x144d56740", 0x144d56740, "0x144d616a0"),
        ("condition_accessor_0x144d56780", 0x144d56780, "0x144d61720"),
    ):
        facts = record_function(img, checks, "u7:" + key, va, leaf=True)
        functions[key] = facts
        checks.check("u7:%s:tail" % key, facts["tail_target"] == target,
                     "tail=%s expected=%s" % (facts["tail_target"], target))
        checks.check("u7:%s:instructions" % key,
                     facts.get("instructions") == ["jmp " + target],
                     "instructions=%s" % facts.get("instructions"))

    cmd_val = record_function(img, checks, "u7:cmd_context_validator", 0x144d616a0)
    functions["cmd_context_validator_0x144d616a0"] = cmd_val
    checks.check("u7:cmd_context_validator:class_getter_calls",
                 cmd_val["calls"].count("0x144ce7f70") == 2,
                 "calls=%s" % cmd_val["calls"])
    checks.check("u7:cmd_context_validator:helper", "0x144486a90" in cmd_val["calls"],
                 "calls=%s" % cmd_val["calls"])
    fields_include(checks, "u7:cmd_context_validator", cmd_val, ["0x10", "0x30", "0x38"])

    cond_val = record_function(img, checks, "u7:condition_context_validator", 0x144d61720)
    functions["condition_context_validator_0x144d61720"] = cond_val
    checks.check("u7:condition_context_validator:class_getter_calls",
                 cond_val["calls"].count("0x144ce7f70") == 2,
                 "calls=%s" % cond_val["calls"])
    checks.check("u7:condition_context_validator:helper", "0x144487040" in cond_val["calls"],
                 "calls=%s" % cond_val["calls"])
    fields_include(checks, "u7:condition_context_validator", cond_val, ["0x10", "0x30", "0x38"])

    class_getter = record_function(img, checks, "u7:bcs_chobi_context_class", 0x144ce7f70)
    functions["bcs_chobi_context_class_getter_0x144ce7f70"] = class_getter
    checks.check("u7:class_getter:name",
                 img.read_wstr(0x1478b5670) == "BCS_ChobiContext",
                 "name=%r" % img.read_wstr(0x1478b5670))
    checks.check("u7:class_getter:class_size", "0x200" in class_getter["immediates"],
                 "immediates=%s" % class_getter["immediates"])
    rips_include(checks, "u7:class_getter", class_getter,
                 ["0x1478b5670", "0x148afcde8", "0x148afcdf0", "0x1478b0b70", "0x144ceec80"])

    ctor = record_function(img, checks, "u7:context_ctor", 0x144ceec80,
                           end_va=0x144ceed10)
    functions["bcs_chobi_context_ctor_0x144ceec80"] = ctor
    checks.check("u7:context_ctor:base_call", ctor["calls"] == ["0x14447e9a0"],
                 "calls=%s" % ctor["calls"])
    checks.check("u7:context_ctor:vtable", "0x1478b5348" in ctor["rip_refs"],
                 "rip_refs=%s" % ctor["rip_refs"])
    fields_include(checks, "u7:context_ctor", ctor,
                   ["0x188", "0x190", "0x1a8", "0x1b0", "0x1b4", "0x1b8", "0x1bc",
                    "0x1c8", "0x1d0", "0x1d8", "0x1e0", "0x1e8", "0x1f0", "0x1f8"])
    imms_include(checks, "u7:context_ctor", ctor, ["0x80", "0xffffffff"])

    sec_ctor = record_function(img, checks, "u7:context_secondary_ctor", 0x144ceed10)
    functions["bcs_chobi_context_secondary_ctor_0x144ceed10"] = sec_ctor
    checks.check("u7:secondary_ctor:base_call", sec_ctor["calls"] == ["0x142ef1070"],
                 "calls=%s" % sec_ctor["calls"])
    checks.check("u7:secondary_ctor:vtable", "0x1478b5bd0" in sec_ctor["rip_refs"],
                 "rip_refs=%s" % sec_ctor["rip_refs"])
    fields_include(checks, "u7:secondary_ctor", sec_ctor, ["0x38", "0x40", "0x48", "0x50"])

    weak_gate = record_function(img, checks, "u7:weak_context_gate", 0x144d56750)
    functions["weak_context_gate_0x144d56750"] = weak_gate
    checks.check("u7:weak_context_gate:calls", weak_gate["calls"] == ["0x141504aa0"],
                 "calls=%s" % weak_gate["calls"])
    fields_exact(checks, "u7:weak_context_gate", weak_gate, ["0x135"])
    imms_include(checks, "u7:weak_context_gate", weak_gate, ["0x30"])
    has_text(checks, "u7:weak_context_gate", weak_gate, "cmp byte ptr [rax + 0x135], 0")

    weak_targets = {}
    for name, va, offset in (
        ("weak_target_a_from_ctx_1e0", 0x144d56ca0, "0x1e0"),
        ("weak_target_b_from_ctx_1e8", 0x144d56dc0, "0x1e8"),
        ("weak_target_c_from_ctx_1f8", 0x144d56d30, "0x1f8"),
    ):
        facts = record_function(img, checks, "u7:" + name, va, leaf=True)
        functions[name] = facts
        add_text = "add rcx, %s" % offset
        checks.check("u7:%s:tail" % name, facts["tail_target"] == "0x141504aa0",
                     "tail=%s" % facts["tail_target"])
        checks.check("u7:%s:instructions" % name,
                     facts.get("instructions") == [add_text, "jmp 0x141504aa0"],
                     "instructions=%s" % facts.get("instructions"))
        weak_targets[offset] = hx(va)

    typed_specs = [
        ("typed_a_0x144d56c10", 0x144d56c10, ["0xc", "0x5d", "0xb8"], ["0x1e0", "0x10200000", "0x10", "0x18"]),
        ("typed_a_0x144d56cb0", 0x144d56cb0, ["0xc", "0x5d", "0xb0"], ["0x1e0", "0x10200000", "0x10", "0x18"]),
        ("typed_b_0x144d56d40", 0x144d56d40, ["0xc", "0x5d", "0x60"], ["0x1e8", "0x10200000", "0x10", "0x18"]),
    ]
    for name, va, exp_fields, exp_imms in typed_specs:
        facts = record_function(img, checks, "u7:" + name, va)
        functions[name] = facts
        fields_exact(checks, "u7:" + name, facts, exp_fields)
        imms_include(checks, "u7:" + name, facts, exp_imms)
        checks.check("u7:%s:weak_resolve_calls" % name,
                     facts["calls"].count("0x141504aa0") >= 1,
                     "calls=%s" % facts["calls"])

    facts = record_function(img, checks, "u7:typed_b_vtable2e8", 0x144d56ae0)
    functions["typed_b_vtable2e8_0x144d56ae0"] = facts
    fields_include(checks, "u7:typed_b_vtable2e8", facts, ["0xc", "0x5d", "0x60", "0x1e8", "0x2e8"])
    imms_include(checks, "u7:typed_b_vtable2e8", facts, ["0x1e8", "0x10200000"])
    checks.check("u7:typed_b_vtable2e8:indirect_slot",
                 "indirect:qword ptr [rdx + 0x2e8]" in facts["calls"],
                 "calls=%s" % facts["calls"])
    checks.check("u7:typed_b_vtable2e8:weak_resolve_calls",
                 facts["calls"].count("0x141504aa0") == 4,
                 "calls=%s" % facts["calls"])

    evaluate = {}
    for class_name, va, accessor, byte_off, load_text in CONDITION_EVALS:
        key = class_name.rsplit("_", 1)[-1]
        facts = record_function(img, checks, "u7:eval:" + key, va)
        functions["evaluate_" + key] = facts
        expected_size = 46 if load_text.startswith("movzx") else 50
        checks.check("u7:eval:%s:size" % key, facts["pdata_span_bytes"] == expected_size,
                     "span=%d expected=%d" % (facts["pdata_span_bytes"], expected_size))
        checks.check("u7:eval:%s:calls" % key,
                     facts["calls"] == ["0x144d56780", hx(accessor)],
                     "calls=%s" % facts["calls"])
        fields_exact(checks, "u7:eval:" + key, facts, [hx(byte_off)])
        has_text(checks, "u7:eval:" + key, facts, load_text)
        evaluate[class_name] = {
            "evaluate_va": hx(va),
            "accessor_va": hx(accessor),
            "read_offset": hx(byte_off),
            "load": load_text,
            "return_contract": "byte nonzero" if load_text.startswith("cmp") else "byte value zero-extended",
        }

    return {
        "status": "resolved_accessor_graph_target_classes_open",
        "summary": (
            "Commands resolve execution context via 0x144d56740 -> 0x144d616a0 (validates "
            "BCS_ChobiContext through class getter 0x144ce7f70 + 0x144486a90); conditions resolve "
            "it via 0x144d56780 -> 0x144d61720 (class getter + 0x144487040). Both leaf dispatch "
            "wrappers are 5-byte jmps. BCS_ChobiContext is class size 0x200 with ctor "
            "0x144ceec80 (vtable 0x1478b5348) zeroing weakptr fields +0x1e0/+0x1e8/+0x1f8."
        ),
        "context_class": {
            "name": "BCS_ChobiContext",
            "class_getter_va": "0x144ce7f70",
            "class_slot_va": "0x148afcde8",
            "metadata_va": "0x1478b0b70",
            "secondary_slot_va": "0x148afcdf0",
            "class_size": "0x200",
            "ctor_wrapper": "0x144ceec80",
            "vtable": "0x1478b5348",
            "secondary_ctor_wrapper": "0x144ceed10",
            "secondary_vtable": "0x1478b5bd0",
        },
        "accessor_graph": {
            "cmd_accessor": {"va": "0x144d56740", "jmptarget": "0x144d616a0", "helper": "0x144486a90"},
            "condition_accessor": {"va": "0x144d56780", "jmptarget": "0x144d61720", "helper": "0x144487040"},
            "weak_target_resolvers": weak_targets,
            "typed_accessors": {
                "0x144d56c10": "ctx+0x1e0 weak -> validate GC/class byte +0x5d -> return [obj+0xb8]",
                "0x144d56cb0": "ctx+0x1e0 weak -> validate GC/class byte +0x5d -> return [obj+0xb0]",
                "0x144d56d40": "ctx+0x1e8 weak -> validate GC/class byte +0x5d -> resolve [obj+0x60] weak -> return object",
                "0x144d56ae0": "ctx+0x1e8 weak -> call vtable slot +0x2e8 -> re-resolve -> return [obj+0x60]",
            },
            "condition_evaluates": evaluate,
        },
        "functions": {k: public_facts(v) for k, v in functions.items()},
        "remaining": [
            "Exact classes/identities of the objects reached through BCS_ChobiContext weakptr "
            "fields +0x1e0 (targets A: +0xc0/+0x45a/+0x66b and +0xb0/+0xb8), +0x1e8 (target B: "
            "+0x1f0/+0x211/+0x212 and weak +0x60, vtable+0x2e8), +0x1f8 (target C: +0x198/+0x199) "
            "remain unbound by this exe probe.",
            "Next probe: locate all TWeakObjectPtr assignments into ctx+0x1e0/+0x1e8/+0x1f8 or "
            "correlate with a usmap/reflection dump; BCS_ChobiContext has no own schema properties "
            "in the generated usmap, so these are native-only fields.",
        ],
    }


# ---------------------------------------------------------------------------
# U6 - native ctor defaults
# ---------------------------------------------------------------------------
def extract_ctor(img: PeImage, checks: Checks, class_name: str, va: int):
    group = img.group_for(va)
    if group is not None:
        checks.check("u6:%s:pdata_start" % class_name, group[0][0] == va,
                     "starts %s" % hx(group[0][0]))
        chunks = [[hx(a), hx(b)] for a, b in group]
        insns = img.disasm_insns(group[0][0], group[-1][1] - group[0][0])
    else:
        chunks = []
        insns = img.disasm_leaf(va, 96)
    checks.check("u6:%s:decoded" % class_name, len(insns) > 0, "no insns")
    facts, texts = analyze_insns(va, insns)
    regs: dict[str, int] = {}
    stores = []
    width_map = {"byte": 1, "word": 2, "dword": 4, "qword": 8}
    immediate_stores = []
    for insn in insns:
        mnemonic, operand = insn.mnemonic, insn.op_str
        if mnemonic == "lea":
            match = re.match(r"^(r[a-z0-9]+), \[rip ([+-]) (0x[0-9a-f]+)\]$", operand)
            if match:
                dest = match.group(1)
                off = int(match.group(3), 16)
                target = insn.address + insn.size + (off if match.group(2) == "+" else -off)
                regs[dest] = target
        elif mnemonic == "xor" and operand in ("eax, eax", "rax, rax"):
            regs["rax"] = 0
        elif mnemonic == "mov":
            match = re.match(r"^(byte|word|dword|qword) ptr \[rbx \+ (0x[0-9a-f]+)\], (.+)$", operand)
            if match:
                width_name, off_text, src = match.group(1), match.group(2), match.group(3)
                off = int(off_text, 16)
            else:
                match = re.match(r"^(byte|word|dword|qword) ptr \[rbx\], (.+)$", operand)
                if not match:
                    continue
                width_name, off, src = match.group(1), 0, match.group(2)
            value = None
            if HEX_RE.match(src) or re.fullmatch(r"[0-9]+", src):
                value = int(src, 0)
            elif src in regs:
                value = regs[src]
            elif src in ("al", "ax", "eax") and "rax" in regs:
                value = regs["rax"] & ((1 << (8 * width_map[width_name])) - 1)
            stores.append({
                "offset": hx(off),
                "width": width_map[width_name],
                "source": src,
                "value": hx(value) if value is not None else None,
                "at_va": hx(insn.address),
            })
            immediate_stores.append((insn.address, off, width_map[width_name], value))

    return {
        "class": class_name,
        "va": hx(va),
        "pdata_chunks": chunks,
        "pdata_span_bytes": sum(int(b, 16) - int(a, 16) for a, b in chunks),
        "instruction_count": facts["instruction_count"],
        "calls": facts["calls"],
        "rip_refs": facts["rip_refs"],
        "stores": stores,
        "_texts": texts,
    }


def build_u6(img: PeImage, checks: Checks) -> dict:
    specs = [
        ("CBS_Command_Wait", 0x14448f1b0, "0x147564a20", "0x14447e910",
         {"0x80": (4, "0x0")}),
        ("CBS_Command_Weight", 0x14448f210, "0x147564d28", "0x14447e910",
         {"0x80": (4, "0x3f800000"), "0x88": (8, "0x0"), "0x90": (8, "0x0")}),
        ("CBS_Condition_ArgInt", 0x14448f390, "0x147565610", "0x14447e970",
         {"0x38": (8, "0x0"), "0x40": (1, "0x0"), "0x44": (4, "0x0")}),
        ("CBS_Condition_ResultIndex", 0x14448f6f0, "0x147566188", "0x14447e970",
         {"0x38": (1, "0x0"), "0x3c": (4, "0x1")}),
        ("CBS_Command_Jump", 0x14448e430, "0x1475637f0", "0x14447e910",
         {"0x80": (8, "0x0"), "0x88": (8, "0x0"), "0x90": (8, "0x0"), "0x98": (1, "0x0")}),
        ("CBS_Condition_Random", 0x14448f660, "0x147565ea8", "0x14447e970",
         {"0x38": (4, "0x3f000000")}),
    ]
    ctors = {}
    for class_name, va, expected_vtable, expected_base_call, expected_defaults in specs:
        ctor = extract_ctor(img, checks, class_name, va)
        ctors[class_name] = ctor
        checks.check("u6:%s:call_alloc" % class_name,
                     ctor["calls"] and ctor["calls"][0] == "0x1414f2300",
                     "calls=%s" % ctor["calls"])
        checks.check("u6:%s:base_call" % class_name, expected_base_call in ctor["calls"],
                     "calls=%s" % ctor["calls"])
        checks.check("u6:%s:vtable_lea" % class_name,
                     expected_vtable in ctor["rip_refs"],
                     "rip_refs=%s" % ctor["rip_refs"])
        observed_defaults = {}
        vtable_value = None
        for store in ctor["stores"]:
            if store["offset"] == "0x0":
                vtable_value = store["value"]
            else:
                observed_defaults[store["offset"]] = (store["width"], store["value"])
        checks.check("u6:%s:vtable_store" % class_name,
                     vtable_value == expected_vtable,
                     "vtable_store=%s expected=%s" % (vtable_value, expected_vtable))
        checks.check("u6:%s:defaults" % class_name,
                     observed_defaults == expected_defaults,
                     "defaults=%s expected=%s" % (observed_defaults, expected_defaults))
        ctor["vtable"] = vtable_value
        ctor["defaults"] = {
            off: {"width": width, "value": value}
            for off, (width, value) in observed_defaults.items()
        }
        float_notes = {}
        if class_name == "CBS_Command_Weight":
            float_notes["0x80"] = "1.0f (0x3f800000)"
        elif class_name == "CBS_Command_Wait":
            float_notes["0x80"] = "0.0f (0x0)"
        elif class_name == "CBS_Condition_Random":
            float_notes["0x38"] = "0.5f (0x3f000000)"
        if float_notes:
            ctor["float_defaults"] = float_notes

    return {
        "status": "native_ctor_defaults_reconfirmed_cdo_open",
        "summary": (
            "Re-derived from each ctor's RIP-relative vtable LEA and immediate/zero stores: "
            "CBS_Command_Wait Seconds(+0x80)=0.0f; CBS_Command_Weight Weight(+0x80)=1.0f, "
            "Commands(+0x88/+0x90) empty; CBS_Condition_ArgInt +0x38/+0x40/+0x44 all 0; "
            "CBS_Condition_ResultIndex byte +0x38=0, dword +0x3c=1; CBS_Command_Jump "
            "Label/TargetPath (+0x80/+0x88/+0x90) empty and bBackward(+0x98)=false; "
            "CBS_Condition_Random prob(+0x38)=0.5f."
        ),
        "constructors": {name: public_facts(ctor) for name, ctor in ctors.items()},
        "remaining": [
            "Cooked CDO serialized values for these classes were not dumped in this probe.",
            "Extra-schema check (CUE4Parse usmap, not part of exe probe): CBS_Condition only "
            "exposes bNegate and ActiveInstance; ArgTag/Bool/Random/ResultTag properties are "
            "absent from the generated usmap, so native ctor offsets remain the source of truth.",
        ],
    }


def build_manifest(img: PeImage, checks: Checks) -> dict:
    dossier_sha = sha256_file(DOSSIER_PATH) if DOSSIER_PATH.exists() else None
    checks.check("source:exe_size", img.size == EXE_SIZE, "size=%d" % img.size)
    checks.check("source:exe_sha256", img.sha256 == EXE_SHA256, "sha256=%s" % img.sha256)
    if checks.failures:
        raise SystemExit("shipping exe verification failed: %s" % "; ".join(checks.failures))

    u10 = build_u10(img, checks)
    u4 = build_u4(img, checks)
    u7 = build_u7(img, checks)
    u6 = build_u6(img, checks)

    checks.check("manifest:no_failures", not checks.failures,
                 "failures=%d" % len(checks.failures))

    return {
        "schema": "p17_agent7_exe_closure/v1",
        "task": "p17",
        "agent": 7,
        "title": "p17 residual-exe closure slice: FinishExecute, FamDefeatSealedOnCheer, BCS_ChobiContext accessors, CBS ctor defaults",
        "builder": "tools/gameplay/p17_agent7_exe_closure_probe.py",
        "source_exe": {
            "path": EXE_PATH.as_posix(),
            "size": img.size,
            "sha256": img.sha256,
        },
        "source_dossier": {
            "path": "analysis/gameplay/eventscript_vm_recovered.json",
            "sha256": dossier_sha,
            "role": "cross-reference only (residual unknown IDs and condition names)",
        },
        "scope": {
            "u10_finish_execute_native_body": "resolved",
            "u4_famdefeatsealed_target": "resolved_chain_semantic_names_open",
            "u7_condition_accessor_identity": "resolved_accessor_graph_target_classes_open",
            "u6_ctor_defaults": "reconfirmed_cdo_open",
        },
        "closure": {
            "U10_finish_execute": u10,
            "U4_famdefeatsealed_target": u4,
            "U7_condition_accessor_identity": u7,
            "U6_ctor_defaults": u6,
        },
        "verification": {
            "checks": checks.total,
            "failures": len(checks.failures),
        },
    }


def dumps(doc: dict) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true", help="verify exe and write closure JSON")
    mode.add_argument("--check", action="store_true", help="verify exe and compare committed JSON byte-exact")
    args = parser.parse_args(argv)

    if not EXE_PATH.exists():
        raise SystemExit("shipping exe missing: %s" % EXE_PATH)

    img = PeImage(EXE_PATH)
    checks = Checks()
    manifest = build_manifest(img, checks)
    text = dumps(manifest)

    if checks.failures:
        print("FAIL checks=%d failures=%d" % (checks.total, len(checks.failures)))
        for failure in checks.failures[:40]:
            print("  - " + failure)
        return 1

    if args.build:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_text(text, encoding="utf-8", newline="\n")
        print("wrote %s (%d bytes, sha256 %s)" % (
            OUT_PATH.relative_to(ROOT).as_posix(), len(text.encode("utf-8")),
            hashlib.sha256(text.encode("utf-8")).hexdigest()))
        print("checks=%d failures=0 closure_sections=%d" % (
            checks.total, len(manifest["closure"])))
        return 0

    if not OUT_PATH.exists():
        print("MISSING %s" % OUT_PATH)
        return 1
    current = OUT_PATH.read_text(encoding="utf-8")
    if current != text:
        print("MISMATCH %s" % OUT_PATH.relative_to(ROOT).as_posix())
        return 1
    print("OK %s sha256 %s" % (
        OUT_PATH.relative_to(ROOT).as_posix(),
        hashlib.sha256(text.encode("utf-8")).hexdigest()))
    print("checks=%d failures=0 closure_sections=%d" % (
        checks.total, len(manifest["closure"])))
    print("[p17-agent7-check] OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
