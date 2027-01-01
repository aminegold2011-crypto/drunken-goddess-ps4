#!/usr/bin/env python3
"""Deterministic generator for the p17 helper slice (agent-5).

Slice: recovered CBS control-flow built-ins and the shared no-op leaf:
  * CBS_Command_If           0x14448e340 (with condition pointer array cmd+0x80)
  * switch_case_match        0x14448e290 (callee of Switch)
  * CBS_Command_Switch       0x14448f070
  * CBS_Command_CallFunction 0x14448da90 (+ arg converter 0x14448d3f0)
  * CBS_Command_Comment/Label/Log shared no-op 0x144480680

Outputs (both deterministic, sorted keys where applicable):
  * analysis/gameplay/cbs_control_recovered.json
  * tests/vectors/cbs_control_vectors.json

When the original shipping executable is available (env DG_ORIGINAL_EXE or the
standard C:\\dgps4-cache\\original path) the generator verifies the exact
function SHA-256 digests, entry bytes, FName string bytes and Bool literals
before recording the evidence. If it is unavailable the script still produces
the artifacts from the committed decoded corpus / p09 contract and records
exe_verified=false.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DECODED_PATH = ROOT / "analysis" / "gameplay" / "event_scripts_decoded.json"
RECOVERED_PATH = ROOT / "analysis" / "gameplay" / "eventscript_vm_recovered.json"
SCHEMA_PATH = ROOT / "analysis" / "gameplay" / "event_command_schema.json"
P09_VECTORS_PATH = ROOT / "tests" / "vectors" / "eventscript_vm_vectors.json"
OUT_ANALYSIS = ROOT / "analysis" / "gameplay" / "cbs_control_recovered.json"
OUT_VECTORS = ROOT / "tests" / "vectors" / "cbs_control_vectors.json"
ORIGINAL_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
IMAGE_BASE = 0x140000000

# Exact function hashes from the original shipping exe (image base 0x140000000).
# Boundaries are the pdata function ranges (p09 contract) / first `ret`+next
# function start for the 0x14448d3f0 argument converter.
FUNC_CHECKS = [
    {
        "name": "CBS_Command_If.Execute",
        "va": 0x14448E340,
        "size": 236,
        "sha256": "883a98c0accb7f81df2c7fea0b67ec091f9a0a0a5b55a2e4cc7e9595690ff4a6",
        "entry_hex": "405741564883ec284c8bf14883c130",
        "evidence": "pdata range 0x14448e340-0x14448e42c",
    },
    {
        "name": "switch_case_match",
        "va": 0x14448E290,
        "size": 163,
        "sha256": "24ebbe3333c8592eacefd679f001e7a395ddd3a38a1738c23b5ada92d34f929a",
        "entry_hex": "48895c240848896c24104889742418",
        "evidence": "callee of Switch at 0x14448f0cc; body 0x14448e290-0x14448e332",
    },
    {
        "name": "CBS_Command_Switch.Execute",
        "va": 0x14448F070,
        "size": 311,
        "sha256": "30b86ff8d0f1aacb40d3bf26d6a4e4eed0a4da4e23055d83b66c9a81cee758f2",
        "entry_hex": "48895c241848896c2420565741564883",
        "evidence": "pdata range 0x14448f070-0x14448f1a7",
    },
    {
        "name": "CBS_Command_CallFunction.Execute",
        "va": 0x14448DA90,
        "size": 1245,
        "sha256": "fe0fec1de2e01416eadf1a2d8481ac787ea3cadd07d61280594a8d0ac8e88718",
        "entry_hex": "405541544155415641574883ec60488d",
        "evidence": "pdata range 0x14448da90-0x14448df6d",
    },
    {
        "name": "CBS_CallArgument.Convert",
        "va": 0x14448D3F0,
        "size": 646,
        "sha256": "49b6c3f4b4c433e0170dcac64590dde7df2fec163a67ea66323c1707012f04eb",
        "entry_hex": "48895c2408555657415641574883ec40",
        "evidence": "first ret at 0x14448d675; next function starts 0x14448d676",
    },
    {
        "name": "CBS_Command_Comment.Label.Log.noop",
        "va": 0x144480680,
        "size": 3,
        "sha256": "01cb47d078b4841b8408ec4fe278efa83115c6f6e101972987507d2b2b57dcf0",
        "entry_hex": "32c0c3",
        "evidence": "leaf disassembly: xor al,al; ret (slot 84 of Comment/Label/Log)",
    },
]

SNIPPET_CHECKS = [
    ("noop_xor_al_al_ret", 0x144480680, "32c0c3"),
    ("if_entry", 0x14448E340, "405741564883ec284c8bf14883c130"),
    ("if_abort_cmp_generation", 0x14448E3B0, "39af14010000"),
    ("if_abort_state_byte", 0x14448E3B8, "0fb68f10010000"),
    ("if_branch_then_fname", 0x14448E3E6, "4c8d05"),
    ("if_return_al_1", 0x14448E413, "b001"),
    ("matcher_init_out_true", 0x14448E2AA, "41c60001"),
    ("matcher_abort_return_zero", 0x14448E32F, "32c0"),
    ("matcher_false_out_zero", 0x14448E329, "41c60600"),
    ("switch_entry", 0x14448F070, "48895c241848896c2420565741564883"),
    ("switch_null_case_skip", 0x14448F0B3, "4885ff"),
    ("switch_no_match_return_zero", 0x14448F0E9, "32c0"),
    ("switch_selected_case_reset", 0x14448F105, "33c9"),
    ("switch_selected_case_append", 0x14448F158, "8d5001"),
    ("callfunction_entry", 0x14448DA90, "405541544155415641574883ec60488d"),
    ("callfunction_fname_none_test", 0x14448DB73, "4939b580000000"),
    ("callfunction_zero_parms_branch", 0x14448DD33, "6685d2"),
    ("callfunction_null_parms_process_event", 0x14448DD38, "498b04 24".replace(" ", "")),
    ("callfunction_arg_convert_call", 0x14448DE91, "e8"),
    ("callfunction_convert_fail_jump", 0x14448DE96, "84c0"),
    ("callfunction_collect_bit7_jns", 0x14448DC07, "84c07940"),
    ("callfunction_collect_bit10_jb", 0x14448DC0B, "480fbae00a7239"),
    ("callfunction_collect_bit8_jae", 0x14448DC12, "480fbae0087307"),
    ("callfunction_collect_bit27_jae", 0x14448DC19, "480fbae01b732b"),
    ("callfunction_meta_bit17", 0x14448DCA3, "48c1e911f6c1017572"),
    ("callfunction_meta_bit24", 0x14448DCB8, "48c1e918f6c101755d"),
    ("callfunction_meta_bit48", 0x14448DCC1, "f64026017557"),
    ("callfunction_meta_bit14", 0x14448DCCA, "48c1e90ef6c101754b"),
    ("callfunction_meta_bit13", 0x14448DCD6, "48c1e90df6c101753f"),
    ("callfunction_meta_bit30", 0x14448DCE2, "48c1e91ef6c1017533"),
    ("callfunction_meta_bit20_je_fail", 0x14448DCEE, "48c1e914f6c1010f842b020000"),
    ("callfunction_owner_cmp", 0x14448DD02, "488b4b704885c97505"),
    ("callfunction_parms_nonzero_jne", 0x14448DD33, "6685d27518"),
    ("callfunction_destroy_bit7_jns", 0x14448DEEB, "84c0791d"),
    ("callfunction_destroy_bit36_not_test", 0x14448DEEF, "48c1e824f6d0a801"),
    ("callfunction_destroy_selector", 0x14448DEE7, "488b4338"),
    ("callfunction_void_xor_al", 0x14448DF42, "32c0"),
    ("converter_entry", 0x14448D3F0, "48895c2408555657415641574883ec40"),
]

FNAME_CHECKS = [
    (0x14755C360, b"ThenCommands\x00\x00\x00\x00", "ThenCommands"),
    (0x14755C370, b"ElseCommands\x00\x00\x00\x00", "ElseCommands"),
    (0x147560508, b"SelectedCase\x00\x00\x00\x00", "SelectedCase"),
]

BOOL_LITERAL_CHECKS = [
    (0x14693A9F0, "true", "true\x00".encode("utf-16le") + b"\x00\x00" * 2),
    (0x14693AA00, "false", "false\x00".encode("utf-16le") + b"\x00\x00" * 2),
]

HANDLERS = [
    {
        "class_name": "CBS_Command_If",
        "short_name": "If",
        "execute_va": "0x14448e340",
        "execute_size": 236,
        "ctor_va": "0x14448e230",
        "vtable_va": "0x1475634f0",
        "slot84_va": "0x147563790",
        "slot84_offset": "0x2a0",
        "decoded_exports": 71,
        "fname_constants": {
            "ThenCommands": {"va": "0x14755c360", "chars": 12},
            "ElseCommands": {"va": "0x14755c370", "chars": 12},
        },
        "recovered_semantics": [
            "ctx = weakptr(cmd+0x30); null -> return 0 with no frame push (0x14448e357-0x14448e363)",
            "generation snapshot = ctx+0x114; matched = true",
            "for each Conditions slot (cmd+0x80 Data, cmd+0x88 Num): null slot passes; else cond_wrap 0x144486ff0(cond,ctx) reads cond_eval XOR bNegate",
            "after every slot (null or non-null) abort when ctx+0x114 != snapshot or state byte ctx+0x110 in {3,4}: return AL=1, no push",
            "false condition clears matched and breaks before the abort check of later slots",
            "empty Conditions or count<=0 evaluates true (loop skipped; state not re-checked)",
            "select FName ThenCommands (0x14755c360) if matched else ElseCommands (0x14755c370), resolve 0x141303e40, frame_push 0x144486e60(cmd, FName); return AL=1",
            "curated p09 'returns_true_and_false' raw tokens 1/0: 0 is the null-context path, otherwise AL=1",
        ],
        "evidence": "analysis/gameplay/eventscript_vm_recovered.json + direct capstone disassembly 0x14448e340-0x14448e42c",
    },
    {
        "class_name": "CBS_Command_Switch",
        "short_name": "Switch",
        "execute_va": "0x14448f070",
        "execute_size": 311,
        "ctor_va": "0x14448efe0",
        "vtable_va": "0x147564718",
        "slot84_va": "0x1475649b8",
        "slot84_offset": "0x2a0",
        "decoded_exports": 57,
        "callee": {"name": "switch_case_match", "va": "0x14448e290", "size": 163},
        "fname_constants": {"SelectedCase": {"va": "0x147560508", "chars": 12}},
        "recovered_semantics": [
            "ctx = weakptr(cmd+0x30); null -> return 0 (0x14448f08e-0x14448f094)",
            "iterate Cases slots (cmd+0x80 Data, cmd+0x88 Num); null case slots skipped at 0x14448f0b3",
            "for each non-null Case call switch_case_match(case+0x80, ctx, &out) with out pre-zeroed at 0x14448f0bf",
            "matcher AL==0 (abort) -> return AL=1 immediately, no push (0x14448f0d1-0x14448f0d3 -> 0x14448f1a0)",
            "matcher out!=0 -> reset SelectedCase (cmd+0x90 Data/+0x98 Num/+0x9c Max), append Case pointer, resolve FName SelectedCase (0x147560508), frame_push 0x144486e60, return 1",
            "no case matched -> return 0 (0x14448f0e9), no push",
            "case Conditions lives at case+0x80; Case execution (push Commands, 0x14448e150) is the agent-27 slice",
        ],
        "evidence": "analysis/gameplay/eventscript_vm_recovered.json + direct capstone disassembly 0x14448f070-0x14448f1a7 and 0x14448e290-0x14448e332",
    },
    {
        "class_name": "CBS_Command_CallFunction",
        "short_name": "CallFunction",
        "execute_va": "0x14448da90",
        "execute_size": 1245,
        "ctor_va": "0x14448d3a0",
        "vtable_va": "0x1475628b8",
        "slot84_va": "0x147562b58",
        "slot84_offset": "0x2a0",
        "decoded_exports": 13,
        "callee": {"name": "CBS_CallArgument.Convert", "va": "0x14448d3f0", "size": 646},
        "recovered_semantics": [
            "ALWAYS returns 0 (xor al,al at 0x14448df42) on every path: void Execute; pump completes and runs post_exec",
            "ctor zeroes FunctionName (cmd+0x80) and Args array (cmd+0x88 Data/+0x90 Num/+0x94 Max); all 13 corpus exports omit Args",
            "FunctionName raw FName == 0 -> return 0, no ProcessEvent (0x14448db73)",
            "active context via 0x144486a90(cmd,&out); null -> return 0",
            "target object weakptr at active_context+0x80 via 0x141504aa0; null -> return 0",
            "UFunction found via 0x1414ca610(target, FunctionName); null -> return 0",
            "collect properties in linked-list order iff flags bit7 set, bit10 clear, and (bit8 clear or bit27 set); skip otherwise (0x14448dc03-0x14448dc1e)",
            "collected count must equal Args.Num (cmd+0x90); mismatch -> return 0 (0x14448dc69-0x14448dc70)",
            "validate each collected property (0x14448dc90-0x14448dd25): non-null; class flags [prop+8]+0x20 bits 17,24,48(byte +0x26 bit0),14,13,30 bypass remaining checks; otherwise bit20 must be set and the owner-tag compare at [prop+0x70] vs 0x144385080(0) must pass (both null or equal)",
            "UFunction ParmsSize word [r15+0xb6] == 0 -> ProcessEvent vtable slot +0x250 (r12, r15, null, null), skip post-call property destructor loop",
            "ParmsSize != 0 -> 16-aligned stack buffer zeroed (0x1467d6541), default-init loop over all properties with bit7 set (bit9 set -> memset size at +0x34*+0x30 at offset +0x44; else vtable +0x150), bind each collected param with 0x14448d3f0(Args[i], prop_i, buffer+offset)",
            "conversion failure skips ProcessEvent (0x14448de96 je 0x14448deb8) but still runs post-call destructor loop",
            "post-call loop over all properties: when flags bit7 set and bit36 clear call vtable +0x138(prop, buffer+offset) (0x14448dee7-0x14448df06)",
            "converter 0x14448d3f0: Bool kind 0 accepted only with FString text L\"true\"/L\"false\" (0x14693a9f0/0x14693aa00); Number kind 1 parsed and converted to numeric property types",
        ],
        "evidence": "analysis/gameplay/eventscript_vm_recovered.json + direct capstone disassembly 0x14448da90-0x14448df6d and 0x14448d3f0-0x14448d675",
    },
    {
        "class_name": "CBS_Command_Case",
        "short_name": "Case",
        "execute_va": "0x14448e150",
        "execute_size": 56,
        "ctor_va": "0x14448e100",
        "vtable_va": "0x147562bd0",
        "slot84_va": "0x147562e70",
        "slot84_offset": "0x2a0",
        "decoded_exports": 262,
        "role": "context only: Switch Cases array entries; Case.Execute is shared with Weight and owned by agent-27",
        "evidence": "p09 contract; verified every one of the 262 Switch case refs resolves to class CBS_Command_Case",
    },
    {
        "class_name": "CBS_Command_Comment",
        "short_name": "Comment",
        "execute_va": "0x144480680",
        "execute_size": 3,
        "ctor_va": "0x14448e190",
        "vtable_va": "0x147562ed8",
        "slot84_va": "0x147563178",
        "slot84_offset": "0x2a0",
        "decoded_exports": 1547,
        "shared_handler_group": ["CBS_Command_Comment", "CBS_Command_Label", "CBS_Command_Log"],
        "recovered_semantics": [
            "shared Execute 0x144480680 is 3 bytes: 32 c0 c3 (xor al,al; ret) -> returns false",
            "no fields read; pump runs post_exec 0x14448a1d0 and completes the command",
        ],
        "evidence": "p09 contract + direct byte check 0x144480680 = 32 c0 c3",
    },
    {
        "class_name": "CBS_Command_Label",
        "short_name": "Label",
        "execute_va": "0x144480680",
        "execute_size": 3,
        "ctor_va": "0x14448e500",
        "vtable_va": "0x147563af8",
        "slot84_va": "0x147563d98",
        "slot84_offset": "0x2a0",
        "decoded_exports": 27,
        "shared_handler_group": ["CBS_Command_Comment", "CBS_Command_Label", "CBS_Command_Log"],
        "evidence": "p09 contract + direct byte check 0x144480680 = 32 c0 c3",
    },
    {
        "class_name": "CBS_Command_Log",
        "short_name": "Log",
        "execute_va": "0x144480680",
        "execute_size": 3,
        "ctor_va": "0x14448e590",
        "vtable_va": "0x147563e00",
        "slot84_va": "0x1475640a0",
        "slot84_offset": "0x2a0",
        "decoded_exports": 2,
        "shared_handler_group": ["CBS_Command_Comment", "CBS_Command_Label", "CBS_Command_Log"],
        "evidence": "p09 contract + direct byte check 0x144480680 = 32 c0 c3",
    },
]

RECOVERED_CONSTANTS = {
    "image_base": "0x140000000",
    "cbs_condition_wrap_va": "0x144486ff0",
    "cbs_context_helper_va": "0x144486a90",
    "cbs_frame_push_va": "0x144486e60",
    "cbs_context_resolve_weakptr_va": "0x141504aa0",
    "cbs_fname_resolve_va": "0x141303e40",
    "cbs_find_function_va": "0x1414ca610",
    "cbs_process_event_slot_offset": "0x250",
    "if_execute_va": "0x14448e340",
    "if_execute_size": 236,
    "if_ctor_va": "0x14448e230",
    "if_vtable_va": "0x1475634f0",
    "switch_case_match_va": "0x14448e290",
    "switch_case_match_size": 163,
    "switch_execute_va": "0x14448f070",
    "switch_execute_size": 311,
    "switch_ctor_va": "0x14448efe0",
    "switch_vtable_va": "0x147564718",
    "callfunction_execute_va": "0x14448da90",
    "callfunction_execute_size": 1245,
    "callfunction_ctor_va": "0x14448d3a0",
    "callfunction_vtable_va": "0x1475628b8",
    "callfunction_convert_va": "0x14448d3f0",
    "callfunction_convert_size": 646,
    "noop_execute_va": "0x144480680",
    "noop_execute_size": 3,
    "noop_execute_bytes": "32c0c3",
    "noop_execute_return": 0,
    "then_commands_fname_va": "0x14755c360",
    "then_commands_fname": "ThenCommands",
    "else_commands_fname_va": "0x14755c370",
    "else_commands_fname": "ElseCommands",
    "selected_case_fname_va": "0x147560508",
    "selected_case_fname": "SelectedCase",
    "bool_true_literal_va": "0x14693a9f0",
    "bool_false_literal_va": "0x14693aa00",
    "context_weakptr_offset": "0x30",
    "context_state_byte_offset": "0x110",
    "context_generation_offset": "0x114",
    "abort_state_values": [3, 4],
    "if_conditions_offset": "0x80",
    "if_conditions_num_offset": "0x88",
    "if_then_commands_offset": "0x90",
    "if_else_commands_offset": "0xa0",
    "switch_cases_offset": "0x80",
    "switch_cases_num_offset": "0x88",
    "switch_selected_case_offset": "0x90",
    "switch_selected_case_num_offset": "0x98",
    "switch_selected_case_max_offset": "0x9c",
    "case_conditions_offset": "0x80",
    "callfunction_name_offset": "0x80",
    "callfunction_args_offset": "0x88",
    "callfunction_args_num_offset": "0x90",
    "callfunction_args_max_offset": "0x94",
    "callargument_size": 0x18,
    "callargument_kind_offset": "0x0",
    "callargument_text_offset": "0x8",
    "callargument_text_num_offset": "0x10",
    "function_parms_size_offset": "0xb6",
    "property_flags_offset": "0x38",
    "property_offset_offset": "0x44",
    "property_owner_tag_offset": "0x70",
    "property_collection": {
        "bit7_required": True,
        "bit10_must_be_clear": True,
        "bit8_or_bit27_required": True,
        "formula": "bit7 set && bit10 clear && (!bit8 || bit27)",
        "skip_examples": ["0x0", "0x400", "0x180", "0x8000580"],
        "collect_examples": ["0x80", "0x08000180", "0x08000080"],
        "evidence_range": "0x14448dc03-0x14448dc1e",
    },
    "metadata_validation": {
        "bypass_bits": [17, 24, 48, 14, 13, 30],
        "required_bit": 20,
        "owner_tag_offset": "0x70",
        "owner_tag_compare_va": "0x144385080",
        "rule": "null prop fails; bypass bits pass; else bit20 set and ([prop+0x70]==0 && rax==0 || [prop+0x70]==rax)",
    },
    "post_call_destroy": {"bit7_set": True, "bit36_clear": True},
    "call_argument_kinds": [
        {"value": 0, "name": "Bool"},
        {"value": 1, "name": "Number"},
        {"value": 2, "name": "String"},
        {"value": 3, "name": "Identifier"},
        {"value": 4, "name": "ECBS_MAX"},
    ],
}


# ---------------------------------------------------------------------------
# Small stdlib PE reader (fallback if pefile is unavailable)
# ---------------------------------------------------------------------------
class PeImage:
    def __init__(self, path: Path):
        self.data = path.read_bytes()
        if self.data[:2] != b"MZ":
            raise ValueError("not a PE file")
        e_lfanew = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[e_lfanew:e_lfanew + 4] != b"PE\x00\x00":
            raise ValueError("missing PE signature")
        coff = e_lfanew + 4
        num_sections = struct.unpack_from("<H", self.data, coff + 2)[0]
        size_opt = struct.unpack_from("<H", self.data, coff + 16)[0]
        opt = coff + 20
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        sec_off = opt + size_opt
        self.sections = []
        for i in range(num_sections):
            base = sec_off + i * 40
            vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", self.data, base + 8)
            self.sections.append((vaddr, max(vsize, raw_size), raw_ptr, raw_size))

    def read_va(self, va: int, size: int) -> bytes:
        rva = va - self.image_base
        for vaddr, span, raw_ptr, raw_size in self.sections:
            if vaddr <= rva < vaddr + span:
                off = raw_ptr + (rva - vaddr)
                if rva - vaddr + size > raw_size:
                    raise ValueError(f"VA {va:#x} range crosses section raw end")
                return self.data[off:off + size]
        raise ValueError(f"VA {va:#x} not in any section")


def verify_exe() -> dict:
    exe_path = Path(os.environ.get("DG_ORIGINAL_EXE", str(ORIGINAL_EXE)))
    result = {
        "exe_expected_path": str(ORIGINAL_EXE),
        "exe_available": exe_path.exists(),
        "exe_verified": False,
        "checks": [],
        "failures": [],
    }
    if not exe_path.exists():
        return result
    pe = PeImage(exe_path)
    result["exe_path"] = str(exe_path)
    result["exe_size"] = len(pe.data)
    result["exe_sha256"] = hashlib.sha256(pe.data).hexdigest()
    result["image_base"] = hex(pe.image_base)
    if pe.image_base != IMAGE_BASE:
        result["failures"].append(f"unexpected image base {pe.image_base:#x}")
    for item in FUNC_CHECKS:
        raw = pe.read_va(item["va"], item["size"])
        digest = hashlib.sha256(raw).hexdigest()
        entry_ok = raw[:len(bytes.fromhex(item["entry_hex"]))].hex() == item["entry_hex"]
        result["checks"].append({
            "name": item["name"] + ".sha256",
            "va": hex(item["va"]),
            "size": item["size"],
            "expected": item["sha256"],
            "actual": digest,
            "ok": digest == item["sha256"] and entry_ok,
        })
        if digest != item["sha256"]:
            result["failures"].append(f"{item['name']} sha256 mismatch at {item['va']:#x}")
        if not entry_ok:
            result["failures"].append(f"{item['name']} entry bytes mismatch at {item['va']:#x}")
    for name, va, expected_hex in SNIPPET_CHECKS:
        raw = pe.read_va(va, len(bytes.fromhex(expected_hex)))
        actual = raw.hex()
        result["checks"].append({
            "name": name,
            "va": hex(va),
            "expected": expected_hex,
            "actual": actual,
            "ok": actual == expected_hex,
        })
        if actual != expected_hex:
            result["failures"].append(f"snippet {name} at {va:#x}: {actual} != {expected_hex}")
    for va, expected, text in FNAME_CHECKS:
        raw = pe.read_va(va, len(expected))
        ok = raw == expected
        result["checks"].append({
            "name": f"fname_{text}",
            "va": hex(va),
            "expected_hex": expected.hex(),
            "actual_hex": raw.hex(),
            "text": text,
            "ok": ok,
        })
        if not ok:
            result["failures"].append(f"FName bytes mismatch for {text} at {va:#x}")
    for va, text, expected in BOOL_LITERAL_CHECKS:
        raw = pe.read_va(va, len(expected))
        ok = raw == expected
        result["checks"].append({
            "name": f"bool_literal_{text}",
            "va": hex(va),
            "expected_hex": expected.hex(),
            "actual_hex": raw.hex(),
            "text": text,
            "ok": ok,
        })
        if not ok:
            result["failures"].append(f"Bool literal {text} mismatch at {va:#x}")
    if result["failures"]:
        raise RuntimeError("exe verification failed: " + "; ".join(result["failures"]))
    result["exe_verified"] = True
    result["check_count"] = len(result["checks"])
    return result


# ---------------------------------------------------------------------------
# Corpus extraction (decoded 126 EventScripts)
# ---------------------------------------------------------------------------
def props_of(export: dict) -> dict:
    return {p["name"]: p["value"] for p in export.get("properties", [])}


def build_corpus(decoded: dict) -> tuple[dict, dict]:
    counts = {}
    if_exports = []
    switch_exports = []
    cf_exports = []
    condition_class_counts = {"if": {}, "switch": {}}
    counts_by_script = {}

    def bump(table, key):
        table[key] = table.get(key, 0) + 1

    for asset in decoded["assets"]:
        path = asset["asset_path"]
        exports = asset["exports"]
        # Unreal package indices in property object refs are 1-based
        # (package_index == export_index + 1) and export_index is contiguous.
        for pos, ex in enumerate(exports):
            assert ex["export_index"] == pos, (path, pos, ex["export_index"])
        by_idx = {e["export_index"] + 1: e for e in exports}
        script_counts = {}
        for e in exports:
            cls = e["class_name"]
            bump(counts, cls)
            bump(script_counts, cls)
            props = props_of(e)
            if cls == "CBS_Command_If":
                cond_refs = props.get("Conditions") or []
                conditions = []
                for r in cond_refs:
                    ce = by_idx[r["package_index"]]
                    conditions.append({
                        "export_index": ce["export_index"],
                        "name": ce.get("name", ""),
                        "class_name": ce["class_name"],
                    })
                    bump(condition_class_counts["if"], ce["class_name"])
                then_refs = props.get("ThenCommands") or []
                else_refs = props.get("ElseCommands") or []
                has_else = "ElseCommands" in props
                if_exports.append({
                    "asset_path": path,
                    "export_index": e["export_index"],
                    "export_name": e.get("name", ""),
                    "outer_export_index": e.get("outer_export_index"),
                    "conditions": conditions,
                    "condition_classes": [c["class_name"] for c in conditions],
                    "then_commands": [
                        {"export_index": by_idx[r["package_index"]]["export_index"],
                         "class_name": by_idx[r["package_index"]]["class_name"]}
                        for r in then_refs
                    ],
                    "else_commands": [
                        {"export_index": by_idx[r["package_index"]]["export_index"],
                         "class_name": by_idx[r["package_index"]]["class_name"]}
                        for r in else_refs
                    ],
                    "then_count": len(then_refs),
                    "else_count": len(else_refs),
                    "has_else_property": has_else,
                })
            elif cls == "CBS_Command_Switch":
                case_refs = props.get("Cases") or []
                cases = []
                for r in case_refs:
                    ce = by_idx[r["package_index"]]
                    cp = props_of(ce)
                    c_refs = cp.get("Conditions") or []
                    cmd_refs = cp.get("Commands") or []
                    c_conditions = []
                    for cr in c_refs:
                        cce = by_idx[cr["package_index"]]
                        c_conditions.append({
                            "export_index": cce["export_index"],
                            "name": cce.get("name", ""),
                            "class_name": cce["class_name"],
                        })
                        bump(condition_class_counts["switch"], cce["class_name"])
                    cmds = []
                    for mr in cmd_refs:
                        me = by_idx[mr["package_index"]]
                        cmds.append({
                            "export_index": me["export_index"],
                            "name": me.get("name", ""),
                            "class_name": me["class_name"],
                        })
                    cases.append({
                        "export_index": ce["export_index"],
                        "export_name": ce.get("name", ""),
                        "class_name": ce["class_name"],
                        "conditions": c_conditions,
                        "condition_classes": [c["class_name"] for c in c_conditions],
                        "commands": cmds,
                        "command_classes": [c["class_name"] for c in cmds],
                    })
                switch_exports.append({
                    "asset_path": path,
                    "export_index": e["export_index"],
                    "export_name": e.get("name", ""),
                    "outer_export_index": e.get("outer_export_index"),
                    "cases": cases,
                    "case_count": len(cases),
                })
            elif cls == "CBS_Command_CallFunction":
                args = props.get("Args") or []
                cf_exports.append({
                    "asset_path": path,
                    "export_index": e["export_index"],
                    "export_name": e.get("name", ""),
                    "outer_export_index": e.get("outer_export_index"),
                    "function_name": props.get("FunctionName", ""),
                    "has_args_property": "Args" in props,
                    "args_count": len(args),
                    "args": args,
                })
        if script_counts:
            counts_by_script[path] = script_counts

    # Core corpus invariants confirmed while building this slice.
    assert counts.get("CBS_Command_If") == 71, counts.get("CBS_Command_If")
    assert counts.get("CBS_Command_Switch") == 57, counts.get("CBS_Command_Switch")
    assert counts.get("CBS_Command_CallFunction") == 13, counts.get("CBS_Command_CallFunction")
    assert counts.get("CBS_Command_Case") == 262, counts.get("CBS_Command_Case")
    assert counts.get("CBS_Command_Comment") == 1547
    assert counts.get("CBS_Command_Label") == 27
    assert counts.get("CBS_Command_Log") == 2
    total_cases = sum(s["case_count"] for s in switch_exports)
    assert total_cases == 262, total_cases
    for s in switch_exports:
        for c in s["cases"]:
            assert c["class_name"] == "CBS_Command_Case", c["class_name"]
    for e in cf_exports:
        assert not e["args_count"], "all corpus CallFunction omit Args"

    cond_hist = {}
    for e in if_exports:
        key = str(len(e["conditions"]))
        cond_hist[key] = cond_hist.get(key, 0) + 1

    switch_cases = [c for s in switch_exports for c in s["cases"]]
    corpus = {
        "total_assets": len(decoded["assets"]),
        "total_exports": sum(len(a["exports"]) for a in decoded["assets"]),
        "counts": {
            "CBS_Command_If": counts.get("CBS_Command_If", 0),
            "CBS_Command_Switch": counts.get("CBS_Command_Switch", 0),
            "CBS_Command_CallFunction": counts.get("CBS_Command_CallFunction", 0),
            "CBS_Command_Case": counts.get("CBS_Command_Case", 0),
            "CBS_Command_Comment": counts.get("CBS_Command_Comment", 0),
            "CBS_Command_Label": counts.get("CBS_Command_Label", 0),
            "CBS_Command_Log": counts.get("CBS_Command_Log", 0),
        },
        "if": {
            "exports": len(if_exports),
            "conditions_length_histogram": dict(sorted(cond_hist.items(), key=lambda kv: int(kv[0]))),
            "then_commands_never_empty": all(e["then_count"] > 0 for e in if_exports),
            "else_property_omitted": sum(1 for e in if_exports if not e["has_else_property"]),
            "explicit_else_never_empty": all(e["else_count"] > 0 for e in if_exports if e["has_else_property"]),
            "condition_classes": dict(sorted(condition_class_counts["if"].items())),
            "exports_detail": if_exports,
        },
        "switch": {
            "exports": len(switch_exports),
            "cases_total": total_cases,
            "cases_per_switch_min": min(s["case_count"] for s in switch_exports),
            "cases_per_switch_max": max(s["case_count"] for s in switch_exports),
            "cases_empty_conditions": sum(1 for c in switch_cases if not c["conditions"]),
            "cases_empty_commands": sum(1 for c in switch_cases if not c["commands"]),
            "all_cases_are_cbs_case": True,
            "condition_classes": dict(sorted(condition_class_counts["switch"].items())),
            "exports_detail": switch_exports,
        },
        "callfunction": {
            "exports": len(cf_exports),
            "scripts_with_callfunction": len({e["asset_path"] for e in cf_exports}),
            "args_property_omitted": sum(1 for e in cf_exports if not e["has_args_property"]),
            "function_names": {
                name: sum(1 for e in cf_exports if e["function_name"] == name)
                for name in sorted({e["function_name"] for e in cf_exports})
            },
            "exports_detail": cf_exports,
        },
    }
    return corpus, {"if": if_exports, "switch": switch_exports, "callfunction": cf_exports}


# ---------------------------------------------------------------------------
# Python reference models for synthetic + corpus vector expectations
# ---------------------------------------------------------------------------
STATE_ABORTING = 3
STATE_STOPPED = 4


def ctx_of(state=1, generation=7, context_present=True):
    return {"state": state, "generation": generation, "context_present": context_present}


def cond(value=True, null_pointer=False, mutate=None):
    d = {"null_pointer": bool(null_pointer), "value": bool(value)}
    if mutate:
        d["mutate"] = dict(mutate)
    return d


def apply_mutate(ctx, condition):
    m = condition.get("mutate")
    if not m:
        return
    if "set_generation" in m:
        ctx["generation"] = int(m["set_generation"])
    elif "generation_delta" in m:
        ctx["generation"] = int(ctx["generation"]) + int(m["generation_delta"])
    if "set_state" in m:
        ctx["state"] = int(m["set_state"])


def is_abort(ctx, gen0):
    return ctx["generation"] != gen0 or ctx["state"] in (STATE_ABORTING, STATE_STOPPED)


def ref_if(vec):
    res = {
        "execute_return": 0,
        "frame_pushed": False,
        "branch": "none",
        "pushed_fname": "",
        "pushed_fname_va": "0x0",
        "aborted": False,
        "context_missing": False,
        "conditions_processed": 0,
        "condition_evaluations": 0,
    }
    ctx = dict(vec["context"])
    if not ctx.get("context_present", True):
        res["context_missing"] = True
        return res
    gen0 = ctx["generation"]
    matched = True
    for c in vec["conditions"]:
        if c.get("null_pointer", False):
            value = True
        else:
            value = bool(c.get("value", True))
            apply_mutate(ctx, c)
            res["condition_evaluations"] += 1
        res["conditions_processed"] += 1
        if is_abort(ctx, gen0):
            res["execute_return"] = 1
            res["aborted"] = True
            return res
        if not value:
            matched = False
            break
    if matched:
        res["branch"] = "ThenCommands"
        res["pushed_fname"] = "ThenCommands"
        res["pushed_fname_va"] = "0x14755c360"
    else:
        res["branch"] = "ElseCommands"
        res["pushed_fname"] = "ElseCommands"
        res["pushed_fname_va"] = "0x14755c370"
    res["frame_pushed"] = True
    res["execute_return"] = 1
    return res


def ref_switch_match(vec):
    res = {
        "return_value": 1,
        "out_flag": True,
        "matched": False,
        "aborted": False,
        "conditions_processed": 0,
        "condition_evaluations": 0,
    }
    ctx = dict(vec["context"])
    gen0 = ctx["generation"]
    for c in vec["conditions"]:
        if c.get("null_pointer", False):
            value = True
        else:
            value = bool(c.get("value", True))
            apply_mutate(ctx, c)
            res["condition_evaluations"] += 1
        res["conditions_processed"] += 1
        if is_abort(ctx, gen0):
            res["return_value"] = 0
            res["aborted"] = True
            res["matched"] = False
            return res
        if not value:
            res["out_flag"] = False
            res["return_value"] = 1
            res["matched"] = False
            return res
    res["return_value"] = 1
    res["matched"] = res["out_flag"]
    return res


def ref_switch(vec):
    res = {
        "execute_return": 0,
        "frame_pushed": False,
        "aborted": False,
        "context_missing": False,
        "selected_case_index": -1,
        "selected_case_id": -1,
        "selected_case_array": [],
        "selected_case_commands": [],
        "pushed_fname": "",
        "pushed_fname_va": "0x0",
        "cases_examined": 0,
        "conditions_processed": 0,
        "condition_evaluations": 0,
    }
    ctx = dict(vec["context"])
    if not ctx.get("context_present", True):
        res["context_missing"] = True
        return res
    for idx, case in enumerate(vec["cases"]):
        if case.get("null_pointer", False):
            continue
        res["cases_examined"] += 1
        # Evaluate the case with the shared ctx so probe mutations are visible
        # to later matchers; the matcher snapshots generation at entry.
        gen0 = ctx["generation"]
        abort = False
        eval_count = 0
        processed = 0
        outcome = True
        for c in case["conditions"]:
            if c.get("null_pointer", False):
                value = True
            else:
                value = bool(c.get("value", True))
                apply_mutate(ctx, c)
                eval_count += 1
            processed += 1
            if is_abort(ctx, gen0):
                abort = True
                break
            if not value:
                outcome = False
                break
        res["conditions_processed"] += processed
        res["condition_evaluations"] += eval_count
        if abort:
            res["aborted"] = True
            res["frame_pushed"] = False
            res["execute_return"] = 1
            return res
        if outcome:
            case_id = case.get("case_id", idx)
            res["selected_case_array"] = [case_id]
            res["selected_case_index"] = idx
            res["selected_case_id"] = case_id
            res["selected_case_commands"] = list(case.get("commands", []))
            res["pushed_fname"] = "SelectedCase"
            res["pushed_fname_va"] = "0x147560508"
            res["frame_pushed"] = True
            res["execute_return"] = 1
            return res
    res["execute_return"] = 0
    return res


def vec_if(vid, conditions, *, state=1, generation=7, context_present=True,
           then_count=1, else_count=1, has_else=True, **extra):
    v = {
        "id": vid,
        "context": ctx_of(state, generation, context_present),
        "conditions": conditions,
        "then_command_count": then_count,
        "else_command_count": else_count,
        "has_else_property": has_else,
    }
    v.update(extra)
    v["expected"] = ref_if(v)
    return v


def vec_switch_match(vid, conditions, *, state=1, generation=7, **extra):
    v = {"id": vid, "context": ctx_of(state, generation, True), "conditions": conditions}
    v.update(extra)
    v["expected"] = ref_switch_match(v)
    return v


def make_case(case_id, conditions, commands, name=None, null_pointer=False):
    if null_pointer:
        return {
            "case_id": case_id,
            "name": name or f"NullCase_{case_id}",
            "null_pointer": True,
            "conditions": [],
            "commands": [],
        }
    return {
        "case_id": case_id,
        "name": name or f"Case_{case_id}",
        "null_pointer": False,
        "conditions": conditions,
        "commands": list(commands),
    }


def vec_switch(vid, cases, *, state=1, generation=7, context_present=True, **extra):
    v = {
        "id": vid,
        "context": ctx_of(state, generation, context_present),
        "cases": cases,
    }
    v.update(extra)
    v["expected"] = ref_switch(v)
    return v


def build_if_vectors():
    vectors = []
    vectors.append(vec_if("syn.if_null_context", [cond(True)], context_present=False))
    vectors.append(vec_if("syn.if_all_true_two_conditions", [cond(True), cond(True)],
                          then_count=2, else_count=1))
    vectors.append(vec_if("syn.if_first_false_of_three_short_circuits",
                          [cond(False), cond(True), cond(True)], then_count=1, else_count=2))
    vectors.append(vec_if("syn.if_null_condition_slot_passes",
                          [cond(null_pointer=True), cond(True)], then_count=2, else_count=1))
    vectors.append(vec_if("syn.if_null_slot_then_false",
                          [cond(null_pointer=True), cond(False)], then_count=2, else_count=1))
    vectors.append(vec_if("syn.if_aborting_at_entry_empty_conditions",
                          [], state=STATE_ABORTING, then_count=1, else_count=1))
    vectors.append(vec_if("syn.if_stopped_at_entry_null_slot_aborts",
                          [cond(null_pointer=True)], state=STATE_STOPPED,
                          then_count=1, else_count=1))
    vectors.append(vec_if("syn.if_abort_generation_during_second",
                          [cond(True), cond(True, mutate={"generation_delta": 1}), cond(True)],
                          then_count=1, else_count=1))
    vectors.append(vec_if("syn.if_false_condition_also_aborts",
                          [cond(False, mutate={"generation_delta": 1})],
                          then_count=1, else_count=1))
    vectors.append(vec_if("syn.if_no_else_property_false_pushes_else_fname",
                          [cond(False)], then_count=1, else_count=0, has_else=False))
    vectors.append(vec_if("syn.if_waiting_state_not_abort", [cond(True)], state=2))
    vectors.append(vec_if("syn.if_idle_state_not_abort", [cond(True)], state=0))
    vectors.append(vec_if("syn.if_generation_change_after_true_only",
                          [cond(True, mutate={"set_generation": 8}), cond(True)]))
    vectors.append(vec_if("syn.if_state_aborting_after_second",
                          [cond(True), cond(True, mutate={"set_state": STATE_ABORTING}), cond(True)]))
    vectors.append(vec_if("syn.if_empty_conditions_no_else_property",
                          [], then_count=1, else_count=0, has_else=False))

    # Pin key expectations explicitly (independent of the Python model).
    by_id = {v["id"]: v for v in vectors}
    assert by_id["syn.if_null_context"]["expected"] == {
        "execute_return": 0, "frame_pushed": False, "branch": "none",
        "pushed_fname": "", "pushed_fname_va": "0x0", "aborted": False,
        "context_missing": True, "conditions_processed": 0, "condition_evaluations": 0}
    e = by_id["syn.if_null_condition_slot_passes"]["expected"]
    assert e["branch"] == "ThenCommands" and e["conditions_processed"] == 2
    assert e["condition_evaluations"] == 1 and e["frame_pushed"] is True
    e = by_id["syn.if_aborting_at_entry_empty_conditions"]["expected"]
    assert e["execute_return"] == 1 and e["frame_pushed"] is True and e["aborted"] is False
    e = by_id["syn.if_stopped_at_entry_null_slot_aborts"]["expected"]
    assert e["execute_return"] == 1 and e["frame_pushed"] is False and e["aborted"] is True
    assert e["conditions_processed"] == 1 and e["condition_evaluations"] == 0
    e = by_id["syn.if_false_condition_also_aborts"]["expected"]
    assert e["aborted"] is True and e["frame_pushed"] is False and e["execute_return"] == 1
    e = by_id["syn.if_no_else_property_false_pushes_else_fname"]["expected"]
    assert e["branch"] == "ElseCommands" and e["pushed_fname"] == "ElseCommands"
    assert e["frame_pushed"] is True and e["pushed_fname_va"] == "0x14755c370"
    return vectors


def build_switch_match_vectors():
    vectors = []
    vectors.append(vec_switch_match("syn.sm_empty_conditions", []))
    vectors.append(vec_switch_match("syn.sm_null_slot_passes", [cond(null_pointer=True)]))
    vectors.append(vec_switch_match("syn.sm_all_true", [cond(True), cond(True), cond(True)]))
    vectors.append(vec_switch_match("syn.sm_false_first", [cond(False), cond(True)]))
    vectors.append(vec_switch_match("syn.sm_abort_generation_after_true",
                                    [cond(True, mutate={"generation_delta": 1})]))
    vectors.append(vec_switch_match("syn.sm_abort_generation_before_false",
                                    [cond(False, mutate={"generation_delta": 1})]))
    vectors.append(vec_switch_match("syn.sm_abort_state3_on_null_slot",
                                    [cond(null_pointer=True)], state=STATE_ABORTING))
    vectors.append(vec_switch_match("syn.sm_state3_empty_conditions_matches",
                                    [], state=STATE_ABORTING))
    vectors.append(vec_switch_match("syn.sm_stopped_after_second",
                                    [cond(True), cond(True, mutate={"set_state": STATE_STOPPED}), cond(True)]))
    vectors.append(vec_switch_match("syn.sm_waiting_state_not_abort", [cond(True)], state=2))
    by_id = {v["id"]: v for v in vectors}
    assert by_id["syn.sm_empty_conditions"]["expected"] == {
        "return_value": 1, "out_flag": True, "matched": True, "aborted": False,
        "conditions_processed": 0, "condition_evaluations": 0}
    e = by_id["syn.sm_abort_generation_before_false"]["expected"]
    assert e["return_value"] == 0 and e["out_flag"] is True and e["aborted"] is True
    assert e["matched"] is False and e["conditions_processed"] == 1
    e = by_id["syn.sm_abort_state3_on_null_slot"]["expected"]
    assert e["return_value"] == 0 and e["out_flag"] is True and e["conditions_processed"] == 1
    assert e["condition_evaluations"] == 0
    e = by_id["syn.sm_state3_empty_conditions_matches"]["expected"]
    assert e["return_value"] == 1 and e["matched"] is True and e["out_flag"] is True
    assert e["aborted"] is False
    e = by_id["syn.sm_false_first"]["expected"]
    assert e["return_value"] == 1 and e["out_flag"] is False and e["matched"] is False
    assert e["conditions_processed"] == 1 and e["condition_evaluations"] == 1
    return vectors


def build_switch_vectors():
    vectors = []
    vectors.append(vec_switch("syn.sw_null_context",
                              [make_case(100, [cond(True)], ["Comment"])], context_present=False))
    vectors.append(vec_switch("syn.sw_zero_cases", []))
    vectors.append(vec_switch("syn.sw_null_case_slots_skipped", [
        make_case(100, [], [], null_pointer=True),
        make_case(101, [cond(True)], ["Comment"], name="C1"),
    ]))
    vectors.append(vec_switch("syn.sw_only_null_cases", [
        make_case(100, [], [], null_pointer=True),
        make_case(101, [], [], null_pointer=True),
    ]))
    vectors.append(vec_switch("syn.sw_abort_matcher_returns_one_no_push", [
        make_case(100, [cond(True, mutate={"generation_delta": 1})], ["Comment"]),
        make_case(101, [], ["Label"]),
    ]))
    vectors.append(vec_switch("syn.sw_abort_on_false_mutating_condition", [
        make_case(100, [cond(False, mutate={"set_state": STATE_ABORTING})], ["X"]),
    ]))
    vectors.append(vec_switch("syn.sw_first_match_skips_later_cases", [
        make_case(100, [cond(True), cond(True)], ["A"]),
        make_case(101, [cond(False)], ["B"]),
        make_case(102, [], ["C"]),
    ]))
    vectors.append(vec_switch("syn.sw_second_case_selected", [
        make_case(100, [cond(True), cond(False)], ["A"]),
        make_case(101, [cond(True), cond(True)], ["B", "C"]),
        make_case(102, [], ["D"]),
    ]))
    vectors.append(vec_switch("syn.sw_default_empty_conditions_first", [
        make_case(100, [], ["D"]),
        make_case(101, [cond(True)], ["A"]),
    ]))
    vectors.append(vec_switch("syn.sw_empty_conditions_in_aborting_ctx_matches",
                              [make_case(100, [], ["D"])], state=STATE_ABORTING))
    vectors.append(vec_switch("syn.sw_selected_case_array_reset_single", [
        make_case(100, [cond(False)], ["A"]),
        make_case(101, [cond(True), cond(True)], ["B"]),
    ]))
    vectors.append(vec_switch("syn.sw_null_condition_slot_passes_false_second", [
        make_case(100, [cond(null_pointer=True), cond(False)], ["A"]),
        make_case(101, [cond(True)], ["B"]),
    ]))
    vectors.append(vec_switch("syn.sw_abort_on_null_condition_slot_state4", [
        make_case(100, [cond(null_pointer=True)], ["A"]),
        make_case(101, [cond(True)], ["B"]),
    ], state=STATE_STOPPED))
    by_id = {v["id"]: v for v in vectors}
    e = by_id["syn.sw_null_context"]["expected"]
    assert e["execute_return"] == 0 and e["frame_pushed"] is False and e["context_missing"] is True
    e = by_id["syn.sw_zero_cases"]["expected"]
    assert e["execute_return"] == 0 and e["frame_pushed"] is False and e["aborted"] is False
    e = by_id["syn.sw_null_case_slots_skipped"]["expected"]
    assert e["selected_case_index"] == 1 and e["selected_case_id"] == 101
    assert e["selected_case_array"] == [101] and e["selected_case_commands"] == ["Comment"]
    assert e["cases_examined"] == 1 and e["pushed_fname"] == "SelectedCase"
    assert e["pushed_fname_va"] == "0x147560508"
    e = by_id["syn.sw_abort_matcher_returns_one_no_push"]["expected"]
    assert e["execute_return"] == 1 and e["frame_pushed"] is False and e["aborted"] is True
    assert e["selected_case_index"] == -1 and e["selected_case_array"] == []
    assert e["pushed_fname"] == "" and e["cases_examined"] == 1
    e = by_id["syn.sw_first_match_skips_later_cases"]["expected"]
    assert e["selected_case_index"] == 0 and e["cases_examined"] == 1
    assert e["conditions_processed"] == 2 and e["condition_evaluations"] == 2
    e = by_id["syn.sw_second_case_selected"]["expected"]
    assert e["selected_case_index"] == 1 and e["selected_case_commands"] == ["B", "C"]
    assert e["conditions_processed"] == 4 and e["cases_examined"] == 2
    e = by_id["syn.sw_empty_conditions_in_aborting_ctx_matches"]["expected"]
    assert e["selected_case_index"] == 0 and e["frame_pushed"] is True and e["aborted"] is False
    assert e["conditions_processed"] == 0 and e["cases_examined"] == 1
    e = by_id["syn.sw_abort_on_null_condition_slot_state4"]["expected"]
    assert e["aborted"] is True and e["execute_return"] == 1 and e["frame_pushed"] is False
    assert e["cases_examined"] == 1 and e["conditions_processed"] == 1
    return vectors


def cf_expected(**kw):
    base = {
        "execute_return": 0,
        "function_name_nonzero": True,
        "active_context_resolved": False,
        "target_object_resolved": False,
        "function_found": False,
        "collected_param_count": 0,
        "arg_count": 0,
        "param_count_match": False,
        "metadata_valid": False,
        "invalid_param_index": -1,
        "buffer_allocated": False,
        "parms_size": 0,
        "defaults_initialized": False,
        "argument_conversion_ok": True,
        "failed_argument_index": -1,
        "process_event_invoked": False,
        "process_event_received_buffer": False,
        "post_call_destroy_calls": 0,
        "post_call_destroyed_params": [],
        "function_name": "F",
        "trace": [],
    }
    base.update(kw)
    return base


def param(name, *, offset=0, flags="0x80", class_flags="0x100000",
          owner_tag=True, present=True, ptype="Other", default_bytes=None):
    return {
        "name": name,
        "present": present,
        "offset": offset,
        "property_flags": flags,
        "class_cast_flags": class_flags,
        "owner_tag_matches": owner_tag,
        "type": ptype,
        "default_bytes": default_bytes,
    }


def build_callfunction_vectors():
    vectors = []

    def add(vid, *, function_name="F", function_name_nonzero=True, args=None,
            active_context_resolved=True, target_object_resolved=True,
            function_found=True, function=None, converter_mode="default",
            expected=None, note=None):
        env_function = function or {"name": function_name, "parms_size": 0, "params": []}
        vec = {
            "id": vid,
            "command": {
                "function_name_nonzero": function_name_nonzero,
                "function_name": function_name,
                "args": list(args or []),
            },
            "env": {
                "active_context_resolved": active_context_resolved,
                "target_object_resolved": target_object_resolved,
                "function_found": function_found,
                "function": env_function,
                "converter_mode": converter_mode,
            },
            "expected": expected,
        }
        if note:
            vec["note"] = note
        vectors.append(vec)

    add("syn.cf_function_name_none", function_name_nonzero=False, function_name="",
        expected=cf_expected(function_name_nonzero=False, function_name="",
                             arg_count=0, trace=["function_name_none"]))

    add("syn.cf_active_context_null", active_context_resolved=False,
        expected=cf_expected(trace=["active_context_null"]))

    add("syn.cf_target_object_null", target_object_resolved=False,
        expected=cf_expected(active_context_resolved=True,
                             trace=["target_object_null"]))

    add("syn.cf_function_not_found", function_name="Missing", function_found=False,
        function={"name": "Missing", "parms_size": 8, "params": []},
        expected=cf_expected(function_name="Missing", parms_size=8,
                             active_context_resolved=True, target_object_resolved=True,
                             trace=["function_not_found"]))

    add("syn.cf_param_count_mismatch_too_few_args", function_name="SetX",
        function={"name": "SetX", "parms_size": 4,
                  "params": [param("A", offset=0, ptype="Int")]},
        args=[],
        expected=cf_expected(function_name="SetX", parms_size=4,
                             active_context_resolved=True, target_object_resolved=True,
                             function_found=True,
                             collected_param_count=1, arg_count=0,
                             trace=["param_count_mismatch"]))

    add("syn.cf_param_count_mismatch_too_many_args", function_name="Zero",
        function={"name": "Zero", "parms_size": 0, "params": []},
        args=[{"kind": "Number", "text": "1"}],
        expected=cf_expected(function_name="Zero", arg_count=1,
                             active_context_resolved=True, target_object_resolved=True,
                             function_found=True,
                             collected_param_count=0,
                             trace=["param_count_mismatch"]))

    add("syn.cf_collection_filter_skips_non_parm", function_name="Mixed",
        function={"name": "Mixed", "parms_size": 12, "params": [
            param("NotParm", offset=0, flags="0x0", ptype="Int"),
            param("RetParm", offset=4, flags="0x8000580", ptype="Int"),
            param("Kept", offset=8, flags="0x80", ptype="Int"),
        ]},
        args=[{"kind": "Number", "text": "7"}],
        expected=cf_expected(
            function_name="Mixed", parms_size=12,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=2, post_call_destroyed_params=["RetParm", "Kept"],
            parameter_buffer_hex="000000000000000007000000",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_metadata_invalid_null_property", function_name="Bad",
        function={"name": "Bad", "parms_size": 4,
                  "params": [param("Missing", present=False, ptype="Int")]},
        args=[{"kind": "Number", "text": "1"}],
        expected=cf_expected(
            function_name="Bad", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=False, invalid_param_index=0,
            trace=["param_metadata_invalid"]))

    add("syn.cf_metadata_invalid_no_bit20", function_name="Bad",
        function={"name": "Bad", "parms_size": 4,
                  "params": [param("P0", class_flags="0x0", ptype="Int")]},
        args=[{"kind": "Number", "text": "1"}],
        expected=cf_expected(
            function_name="Bad", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=False, invalid_param_index=0,
            trace=["param_metadata_invalid"]))

    add("syn.cf_metadata_invalid_owner_tag", function_name="Bad",
        function={"name": "Bad", "parms_size": 4,
                  "params": [param("P0", owner_tag=False, ptype="Int")]},
        args=[{"kind": "Number", "text": "1"}],
        expected=cf_expected(
            function_name="Bad", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=False, invalid_param_index=0,
            trace=["param_metadata_invalid"]))

    add("syn.cf_metadata_bypass_bit17_ignores_owner_tag", function_name="Bypass",
        function={"name": "Bypass", "parms_size": 4,
                  "params": [param("P0", offset=0, class_flags="0x20000",
                                   owner_tag=False, ptype="Int")]},
        args=[{"kind": "Number", "text": "3"}],
        expected=cf_expected(
            function_name="Bypass", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=1, post_call_destroyed_params=["P0"],
            parameter_buffer_hex="03000000",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_parms_size_zero_skips_destroy_loop", function_name="Odd",
        function={"name": "Odd", "parms_size": 0,
                  "params": [param("Odd", ptype="String")]},
        args=[{"kind": "String", "text": "x"}],
        expected=cf_expected(
            function_name="Odd", parms_size=0,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=False,
            process_event_invoked=True, process_event_received_buffer=False,
            post_call_destroy_calls=0,
            trace=["process_event_null_buffer"]))

    add("syn.cf_zero_args_zero_props_parms_nonzero", function_name="Tick",
        function={"name": "Tick", "parms_size": 4, "params": []},
        args=[],
        expected=cf_expected(
            function_name="Tick", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=0, arg_count=0, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            parameter_buffer_hex="00000000",
            trace=["process_event_buffer"]))

    add("syn.cf_bool_true_binding", function_name="SetFlag",
        function={"name": "SetFlag", "parms_size": 1,
                  "params": [param("A", offset=0, ptype="Bool")]},
        args=[{"kind": "Bool", "text": "true"}],
        expected=cf_expected(
            function_name="SetFlag", parms_size=1,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="01",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_bool_false_binding", function_name="SetFlag",
        function={"name": "SetFlag", "parms_size": 1,
                  "params": [param("A", offset=0, ptype="Bool")]},
        args=[{"kind": "Bool", "text": "false"}],
        expected=cf_expected(
            function_name="SetFlag", parms_size=1,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="00",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_bool_invalid_text_rejected", function_name="SetFlag",
        function={"name": "SetFlag", "parms_size": 1,
                  "params": [param("A", offset=0, ptype="Bool")]},
        args=[{"kind": "Bool", "text": "1"}],
        expected=cf_expected(
            function_name="SetFlag", parms_size=1,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            argument_conversion_ok=False, failed_argument_index=0,
            process_event_invoked=False, process_event_received_buffer=False,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="00",
            trace=["argument_conversion_failed", "post_call_destroy"]))

    add("syn.cf_bool_kind_mismatch_rejected", function_name="SetFlag",
        function={"name": "SetFlag", "parms_size": 1,
                  "params": [param("A", offset=0, ptype="Bool")]},
        args=[{"kind": "Number", "text": "1"}],
        expected=cf_expected(
            function_name="SetFlag", parms_size=1,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            argument_conversion_ok=False, failed_argument_index=0,
            process_event_invoked=False, process_event_received_buffer=False,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="00",
            trace=["argument_conversion_failed", "post_call_destroy"]))

    add("syn.cf_int_negative_binding", function_name="SetInt",
        function={"name": "SetInt", "parms_size": 4,
                  "params": [param("A", offset=0, ptype="Int")]},
        args=[{"kind": "Number", "text": "-42"}],
        expected=cf_expected(
            function_name="SetInt", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="d6ffffff",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_int_overflow_rejected", function_name="SetInt",
        function={"name": "SetInt", "parms_size": 4,
                  "params": [param("A", offset=0, ptype="Int")]},
        args=[{"kind": "Number", "text": "2147483648"}],
        expected=cf_expected(
            function_name="SetInt", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            argument_conversion_ok=False, failed_argument_index=0,
            process_event_invoked=False, process_event_received_buffer=False,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="00000000",
            trace=["argument_conversion_failed", "post_call_destroy"]))

    add("syn.cf_uint_max_binding", function_name="SetUInt",
        function={"name": "SetUInt", "parms_size": 4,
                  "params": [param("A", offset=0, ptype="UInt")]},
        args=[{"kind": "Number", "text": "4294967295"}],
        expected=cf_expected(
            function_name="SetUInt", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="ffffffff",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_float_binding", function_name="SetFloat",
        function={"name": "SetFloat", "parms_size": 4,
                  "params": [param("A", offset=0, ptype="Float")]},
        args=[{"kind": "Number", "text": "1.5"}],
        expected=cf_expected(
            function_name="SetFloat", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="0000c03f",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_double_binding", function_name="SetDouble",
        function={"name": "SetDouble", "parms_size": 8,
                  "params": [param("A", offset=0, ptype="Double")]},
        args=[{"kind": "Number", "text": "-2.5"}],
        expected=cf_expected(
            function_name="SetDouble", parms_size=8,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="00000000000004c0",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_default_bytes_and_two_params", function_name="Two",
        function={"name": "Two", "parms_size": 8, "params": [
            param("A", offset=0, ptype="Int", default_bytes="01000000"),
            param("B", offset=4, ptype="Int"),
        ]},
        args=[{"kind": "Number", "text": "5"}, {"kind": "Number", "text": "6"}],
        expected=cf_expected(
            function_name="Two", parms_size=8,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=2, arg_count=2, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=2, post_call_destroyed_params=["A", "B"],
            parameter_buffer_hex="0500000006000000",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_default_bytes_only_for_bit7", function_name="Defaults",
        function={"name": "Defaults", "parms_size": 12, "params": [
            param("NoParm", offset=0, flags="0x0", ptype="Int", default_bytes="aabbccdd"),
            param("A", offset=4, flags="0x80", ptype="Int", default_bytes="ffffffff"),
            param("B", offset=8, flags="0x80", ptype="Int", default_bytes="eeeeeeee"),
        ]},
        args=[{"kind": "Number", "text": "9"}, {"kind": "Number", "text": "10"}],
        expected=cf_expected(
            function_name="Defaults", parms_size=12,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=2, arg_count=2, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=2, post_call_destroyed_params=["A", "B"],
            parameter_buffer_hex="00000000090000000a000000",
            trace=["process_event_buffer", "post_call_destroy"]))

    # Default-init loop 0x14448de10 checks only bit7 (not the collection filter):
    # a bit7+bit10 property is skipped by the collection filter (not bound) but
    # is still default-initialised and later enters the destructor loop.
    add("syn.cf_default_applied_to_uncollected_bit7_property", function_name="DefaultRet",
        function={"name": "DefaultRet", "parms_size": 8, "params": [
            param("RetParm", offset=0, flags="0x480", ptype="Int", default_bytes="aabbccdd"),
            param("A", offset=4, flags="0x80", ptype="Int", default_bytes="ffffffff"),
        ]},
        args=[{"kind": "Number", "text": "5"}],
        expected=cf_expected(
            function_name="DefaultRet", parms_size=8,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=2, post_call_destroyed_params=["RetParm", "A"],
            parameter_buffer_hex="aabbccdd05000000",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_destroy_bit36_suppresses_destroy", function_name="NoDestroy",
        function={"name": "NoDestroy", "parms_size": 4, "params": [
            param("A", offset=0, flags="0x1000000080", ptype="Int"),
        ]},
        args=[{"kind": "Number", "text": "1"}],
        expected=cf_expected(
            function_name="NoDestroy", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=0, post_call_destroyed_params=[],
            parameter_buffer_hex="01000000",
            trace=["process_event_buffer"]))

    add("syn.cf_custom_converter_accept", function_name="Custom",
        function={"name": "Custom", "parms_size": 8,
                  "params": [param("Custom", offset=2, ptype="Other")]},
        args=[{"kind": "String", "text": "hello"}],
        converter_mode="custom_accept",
        expected=cf_expected(
            function_name="Custom", parms_size=8,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            process_event_invoked=True, process_event_received_buffer=True,
            post_call_destroy_calls=1, post_call_destroyed_params=["Custom"],
            parameter_buffer_hex="0000ab0000000000",
            trace=["process_event_buffer", "post_call_destroy"]))

    add("syn.cf_custom_converter_reject_second", function_name="CustomTwo",
        function={"name": "CustomTwo", "parms_size": 8, "params": [
            param("A", offset=0, ptype="Int"),
            param("B", offset=4, ptype="Int"),
        ]},
        args=[{"kind": "Number", "text": "1"}, {"kind": "Number", "text": "2"}],
        converter_mode="custom_reject_second",
        expected=cf_expected(
            function_name="CustomTwo", parms_size=8,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=2, arg_count=2, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            argument_conversion_ok=False, failed_argument_index=1,
            process_event_invoked=False, process_event_received_buffer=False,
            post_call_destroy_calls=2, post_call_destroyed_params=["A", "B"],
            parameter_buffer_hex="0000000000000000",
            trace=["argument_conversion_failed", "post_call_destroy"]))

    add("syn.cf_out_of_bounds_param_offset_rejected", function_name="OOB",
        function={"name": "OOB", "parms_size": 4,
                  "params": [param("A", offset=8, ptype="Int")]},
        args=[{"kind": "Number", "text": "1"}],
        expected=cf_expected(
            function_name="OOB", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            argument_conversion_ok=False, failed_argument_index=0,
            process_event_invoked=False, process_event_received_buffer=False,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="00000000",
            trace=["argument_conversion_failed", "post_call_destroy"]))

    add("syn.cf_float_invalid_text_rejected", function_name="SetFloat",
        function={"name": "SetFloat", "parms_size": 4,
                  "params": [param("A", offset=0, ptype="Float")]},
        args=[{"kind": "Number", "text": "1e3"}],
        expected=cf_expected(
            function_name="SetFloat", parms_size=4,
            active_context_resolved=True, target_object_resolved=True, function_found=True,
            collected_param_count=1, arg_count=1, param_count_match=True,
            metadata_valid=True, buffer_allocated=True, defaults_initialized=True,
            argument_conversion_ok=False, failed_argument_index=0,
            process_event_invoked=False, process_event_received_buffer=False,
            post_call_destroy_calls=1, post_call_destroyed_params=["A"],
            parameter_buffer_hex="00000000",
            trace=["argument_conversion_failed", "post_call_destroy"]))

    return vectors


def build_noop_vectors():
    return [
        {"id": "syn.noop_comment", "class_name": "CBS_Command_Comment", "is_noop": True, "execute_return": 0},
        {"id": "syn.noop_label", "class_name": "CBS_Command_Label", "is_noop": True, "execute_return": 0},
        {"id": "syn.noop_log", "class_name": "CBS_Command_Log", "is_noop": True, "execute_return": 0},
        {"id": "syn.noop_if_not", "class_name": "CBS_Command_If", "is_noop": False, "execute_return": None},
        {"id": "syn.noop_switch_not", "class_name": "CBS_Command_Switch", "is_noop": False, "execute_return": None},
        {"id": "syn.noop_case_not", "class_name": "CBS_Command_Case", "is_noop": False, "execute_return": None},
        {"id": "syn.noop_callfunction_not", "class_name": "CBS_Command_CallFunction", "is_noop": False, "execute_return": None},
        {"id": "syn.noop_empty_not", "class_name": "", "is_noop": False, "execute_return": None},
    ]


def build_p09_behavioral():
    """Map the 9 published p09 behavioral vectors touching this slice onto the
    host-vector representation. Inputs and expected values mirror the committed
    tests/vectors/eventscript_vm_vectors.json entries verbatim."""
    p09 = json.loads(P09_VECTORS_PATH.read_text(encoding="utf-8"))
    by_id = {v["id"]: v for v in p09["behavioral_vectors"]}
    out = []

    def add(vec_id, kind, vector, evidence):
        src = by_id[vec_id]
        out.append({
            "id": vec_id,
            "kind": kind,
            "description": src.get("description", ""),
            "p09_input": src["input"],
            "p09_expected": src["expected"],
            "evidence": src.get("evidence", evidence),
            "vector": vector,
        })

    # cond.switch_match_true
    v = vec_switch_match("p09.cond.switch_match_true", [cond(True), cond(True)])
    assert v["expected"]["return_value"] == 1 and v["expected"]["matched"] is True
    add("cond.switch_match_true", "switch_match", v, "0x14448e290")

    # cond.switch_match_false
    v = vec_switch_match("p09.cond.switch_match_false", [cond(True), cond(False), cond(True)])
    assert v["expected"]["return_value"] == 1 and v["expected"]["matched"] is False
    add("cond.switch_match_false", "switch_match", v, "0x14448e290")

    # cond.switch_match_aborted (generation changes during first evaluation)
    v = vec_switch_match("p09.cond.switch_match_aborted",
                         [cond(True, mutate={"generation_delta": 1})])
    assert v["expected"]["return_value"] == 0 and v["expected"]["matched"] is False
    add("cond.switch_match_aborted", "switch_match", v, "0x14448e290")

    # cbs.if_empty_conditions_true
    v = vec_if("p09.cbs.if_empty_conditions_true", [], then_count=1, else_count=1)
    assert v["expected"]["branch"] == "ThenCommands"
    assert v["expected"]["execute_return"] == 1 and v["expected"]["frame_pushed"] is True
    add("cbs.if_empty_conditions_true", "if", v, "0x14448e340; FName ThenCommands 0x14755c360")

    # cbs.if_false_picks_else
    v = vec_if("p09.cbs.if_false_picks_else", [cond(False)], then_count=1, else_count=1)
    assert v["expected"]["branch"] == "ElseCommands" and v["expected"]["frame_pushed"] is True
    add("cbs.if_false_picks_else", "if", v, "0x14448e340; FName ElseCommands 0x14755c370")

    # cbs.if_abort_generation
    v = vec_if("p09.cbs.if_abort_generation",
               [cond(True, mutate={"generation_delta": 1})], then_count=1, else_count=1)
    assert v["expected"]["execute_return"] == 1 and v["expected"]["frame_pushed"] is False
    assert v["expected"]["aborted"] is True
    add("cbs.if_abort_generation", "if", v, "0x14448e340 abort branch")

    # cbs.switch_first_match_wins
    v = vec_switch("p09.cbs.switch_first_match_wins", [
        make_case(100, [cond(False)], ["Comment"]),
        make_case(101, [cond(True)], ["Label", "Wait"]),
        make_case(102, [], ["Log"]),
    ])
    assert v["expected"]["selected_case_index"] == 1
    assert v["expected"]["selected_case_commands"] == ["Label", "Wait"]
    assert v["expected"]["execute_return"] == 1 and v["expected"]["frame_pushed"] is True
    add("cbs.switch_first_match_wins", "switch", v,
        "0x14448f070 Switch; 0x14448e290 matcher; 0x14448e150 Case handler")

    # cbs.switch_default_empty_conditions
    v = vec_switch("p09.cbs.switch_default_empty_conditions", [
        make_case(100, [cond(False)], ["Comment"]),
        make_case(101, [], ["Label"]),
    ])
    assert v["expected"]["selected_case_index"] == 1
    assert v["expected"]["selected_case_commands"] == ["Label"]
    assert v["expected"]["execute_return"] == 1
    add("cbs.switch_default_empty_conditions", "switch", v, "0x14448e290 matcher; p54 57-switch inventory")

    # cbs.switch_no_match_completes
    v = vec_switch("p09.cbs.switch_no_match_completes", [
        make_case(100, [cond(False)], ["Label"]),
    ])
    assert v["expected"]["execute_return"] == 0 and v["expected"]["frame_pushed"] is False
    add("cbs.switch_no_match_completes", "switch", v, "0x14448f070")

    # cbs.callfunction_void_completes (host model resolves FunctionName "F" to a
    # found UFunction with ParmsSize=0; see analysis limitations/host mapping)
    cf_env_params = cf_expected(
        function_name="F", parms_size=0,
        active_context_resolved=True, target_object_resolved=True, function_found=True,
        collected_param_count=0, arg_count=0, param_count_match=True, metadata_valid=True,
        process_event_invoked=True, process_event_received_buffer=False,
        trace=["process_event_null_buffer"])
    cf_vec = {
        "id": "p09.cbs.callfunction_void_completes",
        "command": {"function_name_nonzero": True, "function_name": "F", "args": []},
        "env": {
            "active_context_resolved": True,
            "target_object_resolved": True,
            "function_found": True,
            "function": {"name": "F", "parms_size": 0, "params": []},
            "converter_mode": "default",
        },
        "expected": cf_env_params,
        "note": "Host model: the p09 vector's FunctionName 'F' resolves to a UFunction with ParmsSize=0; native ProcessEvent called with null parms buffer.",
    }
    add("cbs.callfunction_void_completes", "callfunction", cf_vec, "0x14448da90 CallFunction; 0x1414ca610; slot74 0x1414cf160")
    return out


def build_corpus_vectors(corpus_inventory):
    if_vectors = []
    for e in corpus_inventory["if"]:
        n = len(e["conditions"])
        base = {
            "asset_path": e["asset_path"],
            "export_index": e["export_index"],
            "export_name": e["export_name"],
        }
        for variant, values in (("all_true", [True] * n), ("first_false", [False] + [True] * (n - 1))):
            if variant == "first_false" and n == 0:
                continue
            vid = f"corpus.if.{Path(e['asset_path']).name}.{e['export_name']}.{variant}"
            v = {
                "id": vid,
                "corpus_source": base,
                "context": ctx_of(1, 42, True),
                "conditions": [cond(val) for val in values],
                "then_command_count": e["then_count"],
                "else_command_count": e["else_count"],
                "has_else_property": e["has_else_property"],
            }
            v["expected"] = ref_if(v)
            if variant == "all_true":
                assert v["expected"]["branch"] == "ThenCommands"
                assert v["expected"]["frame_pushed"] is True
                assert v["expected"]["conditions_processed"] == n
                assert v["expected"]["condition_evaluations"] == n
            else:
                assert v["expected"]["branch"] == "ElseCommands"
                assert v["expected"]["frame_pushed"] is True
                assert v["expected"]["conditions_processed"] == 1
                assert v["expected"]["condition_evaluations"] == 1
            if_vectors.append(v)

    switch_vectors = []
    for e in corpus_inventory["switch"]:
        cases = e["cases"]
        if not cases:
            continue
        base = {
            "asset_path": e["asset_path"],
            "export_index": e["export_index"],
            "export_name": e["export_name"],
        }

        def build_cases(value_fn):
            out = []
            for idx, c in enumerate(cases):
                vals = value_fn(idx, c)
                out.append({
                    "case_id": c["export_index"],
                    "name": c["export_name"],
                    "null_pointer": False,
                    "conditions": [cond(val) for val in vals],
                    "commands": list(c["command_classes"]),
                })
            return out

        variants = [
            ("first_case_matches", lambda idx, c: [True] * len(c["conditions"])),
            ("all_false", lambda idx, c: [False] * len(c["conditions"])),
            ("last_case_matches", lambda idx, c: [idx == len(cases) - 1] * len(c["conditions"])),
        ]
        for variant, fn in variants:
            vid = f"corpus.switch.{Path(e['asset_path']).name}.{e['export_name']}.{variant}"
            v = {
                "id": vid,
                "corpus_source": base,
                "context": ctx_of(1, 42, True),
                "cases": build_cases(fn),
            }
            v["expected"] = ref_switch(v)
            if variant == "first_case_matches":
                assert v["expected"]["selected_case_index"] == 0
                assert v["expected"]["frame_pushed"] is True
                assert v["expected"]["execute_return"] == 1
                assert v["expected"]["selected_case_array"] == [cases[0]["export_index"]]
            if variant == "all_false":
                default_idx = next((i for i, c in enumerate(cases) if not c["conditions"]), None)
                if default_idx is None:
                    assert v["expected"]["execute_return"] == 0
                    assert v["expected"]["frame_pushed"] is False
                else:
                    assert v["expected"]["selected_case_index"] == default_idx
            if variant == "last_case_matches":
                assert v["expected"]["frame_pushed"] is True
                assert v["expected"]["selected_case_index"] == len(cases) - 1
            switch_vectors.append(v)

    cf_vectors = []
    for e in corpus_inventory["callfunction"]:
        vid = f"corpus.callfunction.{Path(e['asset_path']).name}.{e['export_name']}"
        v = {
            "id": vid,
            "corpus_source": {
                "asset_path": e["asset_path"],
                "export_index": e["export_index"],
                "export_name": e["export_name"],
            },
            "command": {
                "function_name_nonzero": bool(e["function_name"]),
                "function_name": e["function_name"],
                "args": [],
            },
            "env": {
                "active_context_resolved": True,
                "target_object_resolved": True,
                "function_found": True,
                "function": {"name": e["function_name"], "parms_size": 0, "params": []},
                "converter_mode": "default",
            },
            "expected": cf_expected(
                function_name=e["function_name"], parms_size=0,
                active_context_resolved=True, target_object_resolved=True,
                function_found=True, collected_param_count=0, arg_count=0,
                param_count_match=True, metadata_valid=True,
                process_event_invoked=True, process_event_received_buffer=False,
                trace=["process_event_null_buffer"]),
            "note": "Corpus export omits Args; host model resolves the native UFunction with ParmsSize=0 (metadata not in decoded script package).",
        }
        cf_vectors.append(v)
    return {
        "if": if_vectors,
        "switch": switch_vectors,
        "callfunction": cf_vectors,
    }


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    decoded = json.loads(DECODED_PATH.read_text(encoding="utf-8"))
    recovered = json.loads(RECOVERED_PATH.read_text(encoding="utf-8"))
    exe_report = verify_exe()
    corpus, inventory = build_corpus(decoded)

    # Cross-check p09 contract handler metadata against our header constants.
    p09_handlers = recovered["commands"]
    for h in HANDLERS:
        cls = h["class_name"]
        p09h = p09_handlers[cls]["handler"]
        assert h["execute_va"] == p09h["execute_va"], cls
        assert h["execute_size"] == p09h["execute_size"], cls
        assert h["ctor_va"] == p09h["ctor_va"], cls
        assert h["vtable_va"] == p09h["vtable"], cls
        assert h["slot84_va"] == p09h["slot84_va"], cls
        assert h["slot84_offset"] == p09h["slot84_offset"], cls
        assert h["decoded_exports"] == p09_handlers[cls]["decoded_exports"], cls
    assert recovered["commands"]["CBS_Command_Case"]["handler"]["execute_va"] == "0x14448e150"
    assert recovered["commands"]["CBS_Command_Case"]["semantics"]["summary"].startswith("CBS Case and Weight execute")

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    kind_enum = schema["enums"]["ECBS_CallArgumentKind"]["entries"]
    call_arg = schema["structs"]["CBS_CallArgument"]
    assert [(e["value"], e["name"]) for e in kind_enum] == [
        (0, "Bool"), (1, "Number"), (2, "String"), (3, "Identifier"), (4, "ECBS_MAX")]
    assert call_arg["own_property_count"] == 2
    assert call_arg["properties"][0]["name"] == "Kind"
    assert call_arg["properties"][1]["name"] == "Text"

    if_vectors = build_if_vectors()
    sm_vectors = build_switch_match_vectors()
    sw_vectors = build_switch_vectors()
    cf_vectors = build_callfunction_vectors()
    noop_vectors = build_noop_vectors()
    p09_behavioral = build_p09_behavioral()
    corpus_vectors = build_corpus_vectors(inventory)

    # Verify every corpus vector got generated for every recorded export.
    assert len(corpus_vectors["if"]) == sum(
        2 if e["conditions"] else 1 for e in inventory["if"]) == 71 + len(
        [e for e in inventory["if"] if e["conditions"]])
    assert len(corpus_vectors["switch"]) == 3 * len(inventory["switch"]) == 171
    assert len(corpus_vectors["callfunction"]) == len(inventory["callfunction"]) == 13

    vector_counts = {
        "p09_behavioral": len(p09_behavioral),
        "if_synthetic": len(if_vectors),
        "switch_case_match_synthetic": len(sm_vectors),
        "switch_synthetic": len(sw_vectors),
        "callfunction_synthetic": len(cf_vectors),
        "noop_synthetic": len(noop_vectors),
        "corpus_if": len(corpus_vectors["if"]),
        "corpus_switch": len(corpus_vectors["switch"]),
        "corpus_callfunction": len(corpus_vectors["callfunction"]),
    }
    vector_counts["total_handler_vectors"] = (
        vector_counts["p09_behavioral"] + vector_counts["if_synthetic"] +
        vector_counts["switch_case_match_synthetic"] + vector_counts["switch_synthetic"] +
        vector_counts["callfunction_synthetic"] + vector_counts["noop_synthetic"] +
        vector_counts["corpus_if"] + vector_counts["corpus_switch"] +
        vector_counts["corpus_callfunction"])

    vectors_doc = {
        "schema": "dgps4.cbs_control_vectors/1",
        "task": "p17",
        "helper_agent": 5,
        "generator": "tools/gameplay/gen_cbs_control_vectors.py",
        "description": (
            "Host-independent vectors for the recovered CBS control-flow handlers "
            "(If / switch_case_match / Switch / CallFunction) and the shared "
            "Comment/Label/Log no-op leaf. Expected values are derived from the "
            "verified native disassembly and cross-checked against the published "
            "p09 behavioral vectors plus the 126-script decoded corpus."
        ),
        "source": {
            "decoded_sha256": sha256_file(DECODED_PATH),
            "recovered_sha256": sha256_file(RECOVERED_PATH),
            "schema_sha256": sha256_file(SCHEMA_PATH),
            "p09_vectors_sha256": sha256_file(P09_VECTORS_PATH),
        },
        "counts": vector_counts,
        "p09_behavioral": p09_behavioral,
        "if_vectors": if_vectors,
        "switch_match_vectors": sm_vectors,
        "switch_vectors": sw_vectors,
        "callfunction_vectors": cf_vectors,
        "noop_vectors": noop_vectors,
        "corpus_vectors": corpus_vectors,
    }
    OUT_VECTORS.write_text(json.dumps(vectors_doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    analysis_doc = {
        "schema": "dgps4.cbs_control_recovered/1",
        "task": "p17",
        "helper_agent": 5,
        "title": "Recovered CBS control-flow built-ins (If/Switch/CallFunction) and shared no-op leaf",
        "module": {
            "header": "src/story/include/dg/story/recovered_cbs_control.hpp",
            "source": "src/story/src/recovered_cbs_control.cpp",
            "tests": "tests/event_runtime/test_recovered_cbs_control.cpp",
            "test_filter": "event_cbs_recovered",
            "ctest": "event_runtime.recovered_cbs_control",
            "generator": "tools/gameplay/gen_cbs_control_vectors.py",
            "vectors": "tests/vectors/cbs_control_vectors.json",
        },
        "source_hashes": {
            "algorithm": "sha256",
            "analysis/gameplay/event_scripts_decoded.json": sha256_file(DECODED_PATH),
            "analysis/gameplay/eventscript_vm_recovered.json": sha256_file(RECOVERED_PATH),
            "analysis/gameplay/event_command_schema.json": sha256_file(SCHEMA_PATH),
            "tests/vectors/eventscript_vm_vectors.json": sha256_file(P09_VECTORS_PATH),
        },
        "exe_verification": exe_report,
        "handlers": HANDLERS,
        "recovered_constants": RECOVERED_CONSTANTS,
        "corpus_usage": corpus,
        "vectors": {
            "file": "tests/vectors/cbs_control_vectors.json",
            "counts": vector_counts,
            "p09_behavioral_ids": [v["id"] for v in p09_behavioral],
        },
        "limitations": [
            "CallFunction host model resolves the active context, target object and UFunction metadata through the CallFunctionEnvironment struct; the native resolution helpers 0x144486a90, 0x141504aa0, 0x1414ca610 and 0x144385080 are represented by explicit resolved/not-resolved flags and FunctionInfo rather than executed natively.",
            "The CBS extern UFunction metadata for the 8 corpus function names (HideDialogueForSearch, HideSoul, StopSoulLoopSE, ShowDialogueForSearch, ShowChoiseWidget, PlayVanish, ShowCoinPanel, HideCoinPanel) lives in cooked Blueprint/class packages, not in the decoded EventScript exports; corpus CallFunction vectors therefore model a resolved UFunction with ParmsSize=0 (the p09 vector convention) and assert only the recovered handler contract.",
            "CBS_CallArgument.Convert 0x14448d3f0 is 646 bytes of reflection coercion across all property types. The host module implements exact primitive Bool (FString true/false) and Int/UInt/Float/Double decimal bindings and accepts an injectable converter for FString/FName/struct/object parameters; the non-primitive coercion paths (FString normalize/parse helper 0x1411a8eb0 and 0x14448dfb0) are not reimplemented bit-for-bit.",
            "The 16-aligned stack allocation and property default-initialisation slot (+0x150) / memset paths are modelled as a zeroed ParmsSize buffer plus CallParamSpec::default_bytes; property vtable pointers themselves are not modelled.",
            "Native out-of-bounds property offset writes are not reproduced; the host primitive binder rejects writes outside the ParmsSize buffer as a safe boundary condition (documented in the synth out_of_bounds vector).",
            "Switch SelectedCase TArray capacity growth (0x1411400d0 / 0x14113f360) is abstracted as vector reset+append; observable SelectedCase content is a single Case pointer.",
            "Agent-5 helper module is additive and does not modify the clean-room ScriptVm or command dispatch; integration of these handlers into ScriptVm is the p17 owner's task.",
        ],
        "verification": {
            "generator_command": "python tools/gameplay/gen_cbs_control_vectors.py",
            "test_command": "ctest --test-dir build -R event_runtime.recovered_cbs_control --output-on-failure",
            "test_filter": "event_cbs_recovered",
        },
    }
    OUT_ANALYSIS.write_text(json.dumps(analysis_doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"exe_verified={exe_report['exe_verified']} checks={len(exe_report['checks'])}")
    print(f"corpus counts={corpus['counts']}")
    print(f"if exports={corpus['if']['exports']} hist={corpus['if']['conditions_length_histogram']} "
          f"else_omitted={corpus['if']['else_property_omitted']} then_never_empty={corpus['if']['then_commands_never_empty']}")
    print(f"switch exports={corpus['switch']['exports']} cases={corpus['switch']['cases_total']} "
          f"empty_cond={corpus['switch']['cases_empty_conditions']} empty_cmds={corpus['switch']['cases_empty_commands']} "
          f"min={corpus['switch']['cases_per_switch_min']} max={corpus['switch']['cases_per_switch_max']}")
    print(f"callfunction exports={corpus['callfunction']['exports']} scripts={corpus['callfunction']['scripts_with_callfunction']} "
          f"names={corpus['callfunction']['function_names']}")
    print(f"vectors={json.dumps(vector_counts, sort_keys=True)}")
    print(f"wrote {OUT_VECTORS.relative_to(ROOT)} ({OUT_VECTORS.stat().st_size} bytes, sha256={sha256_file(OUT_VECTORS)})")
    print(f"wrote {OUT_ANALYSIS.relative_to(ROOT)} ({OUT_ANALYSIS.stat().st_size} bytes, sha256={sha256_file(OUT_ANALYSIS)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
