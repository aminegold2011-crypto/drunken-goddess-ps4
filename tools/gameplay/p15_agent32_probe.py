#!/usr/bin/env python3
"""p15 helper (agent-32) deterministic probe + evidence generator for U04/U05/U06.

Covers the native BCS_DrinkResultEffect consumer pipeline and subclass payloads:
  * DrinkResultEffects iteration order and clamp interaction (U04/U05/U06)
  * transform dispatch 0x144cf5720 / post-apply dispatch 0x144cf5990
  * AddAlcohol / GiveDeltaAlcohol / InvertAlcohol / OverkillOnly native payloads
  * 0x144da9910 bIgnorePerGlassAlcoholEffects branches
  * Preview 0x144daa870 (+ wrappers) and Core 0x144da9b50
  * TP (+0x5c read in pass 1, +0x198 clamp 0..3), AlcoholCurrent update, bust
  * 0x144dab980 GiveDeltaAlcohol post helper (Invert/Overkill/would-bust)

Usage (from repository root):
  python tools/gameplay/p15_agent32_probe.py
        Run the pure-Python model vectors + static table consistency checks.
  python tools/gameplay/p15_agent32_probe.py --exe <shipping exe>
        Additionally verify sha256/size, 32 raw 16-byte signatures, 5 vtable
        slot pairs and 141 capstone instruction assertions against the exe.
  python tools/gameplay/p15_agent32_probe.py --emit
        Write analysis/gameplay/p15_agent32_evidence.json (deterministic).
  python tools/gameplay/p15_agent32_probe.py --check
        Rebuild evidence and byte-compare with the committed JSON.

Exit codes: 0 pass, 1 failure/stale, 2 bad invocation (missing exe/capstone).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import p15_agent32_model as model  # noqa: E402

EVIDENCE_PATH = ROOT / "analysis" / "gameplay" / "p15_agent32_evidence.json"

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
IMAGE_BASE = 0x140000000

# Raw 16-byte signatures anchored at function entries / key blocks.
SIGNATURES = [
    {"va": "0x144cefe00", "unit": "U05", "role": "BCS_DrinkResultEffect base ctor -> vtable 0x1478c2a20", "bytes": "40534883ec20488b194885db7415488b"},
    {"va": "0x144cefe30", "unit": "U05", "role": "BCS_DrinkResultEffect_AddAlcohol ctor -> vtable 0x1478c2ce8", "bytes": "40534883ec20488b194885db7415488b"},
    {"va": "0x144dab950", "unit": "U05", "role": "GiveDeltaAlcohol ctor -> vtable 0x1478c2fb0, bDoOnce(+0x60)=1", "bytes": "40534883ec20488bd9e8a26974fc488b"},
    {"va": "0x144dabdd0", "unit": "U05", "role": "InvertAlcohol ctor -> vtable 0x1478c3370", "bytes": "40534883ec20488bd9e8226574fc488b"},
    {"va": "0x144dd6840", "unit": "U05", "role": "OverkillOnly ctor -> vtable 0x1478c3688, dword[+0x78]=6", "bytes": "40534883ec20488bd9e8b2ba71fc488b"},
    {"va": "0x144cf5720", "unit": "U05", "role": "GetApplyResultToAlcohol dispatch (native -> vtable+0x2b8; BP -> UFunction)", "bytes": "48895c24084889742410574883ec208b"},
    {"va": "0x144cf5990", "unit": "U05", "role": "PostApply dispatch (native -> vtable+0x2c0; BP -> UFunction)", "bytes": "48895c2408574883ec20488b152777e0"},
    {"va": "0x144cf57b0", "unit": "U05", "role": "BCS_DrinkResultEffect native apply = identity (mov eax,edx; ret)", "bytes": "8bc2c3cccccccccccccccccccccccccc"},
    {"va": "0x144479830", "unit": "U05", "role": "BCS_DrinkResultEffect native PostApply = ret (c2 00 00)", "bytes": "c20000cccccccccccccccccccccccccc"},
    {"va": "0x144dabbe0", "unit": "U05", "role": "AddAlcohol native apply: eax = [rcx+0x70] + edx", "bytes": "8b417003c2c3cccccccccccccccccccc"},
    {"va": "0x144dabbf0", "unit": "U05", "role": "GiveDeltaAlcohol native apply: [rcx+0x70]=max(edx,0); return 0", "bytes": "660f6eca0f57c00f5bc9f30f5fc8f30f"},
    {"va": "0x144dabe10", "unit": "U05", "role": "InvertAlcohol native apply", "bytes": "40534883ec204863da85d2750833c048"},
    {"va": "0x144dd6880", "unit": "U05", "role": "OverkillOnly native apply", "bytes": "48896c241856574154415541564883ec"},
    {"va": "0x144da9910", "unit": "U05", "role": "per-drink effect list application (two bIgnorePerGlass branches)", "bytes": "4883ec384885c9750733c04883c438c3"},
    {"va": "0x144daa870", "unit": "U05", "role": "PreviewAlcoholDelta pipeline", "bytes": "48894c24085553565741554156415748"},
    {"va": "0x144da9b50", "unit": "U05", "role": "Drink core pipeline", "bytes": "44884c24204c89442418488954241048"},
    {"va": "0x144da9a40", "unit": "U05", "role": "Drink wrapper: resolves other status, 0x144dab130 flag, calls 0x144da9b50", "bytes": "48895c240848896c2410488974241848"},
    {"va": "0x144dd6a00", "unit": "U04", "role": "move first OverkillOnly to end of TArray", "bytes": "48895c241048896c2418488974242041"},
    {"va": "0x144da90a0", "unit": "U04", "role": "stable filter removing all OverkillOnly from TArray", "bytes": "48894c2408574883ec5048637908897c"},
    {"va": "0x144dab980", "unit": "U05", "role": "GiveDeltaAlcohol post helper (Invert -> Overkill -> 0x144da9700 -> would-bust)", "bytes": "4c894c24204c89442418554155415748"},
    {"va": "0x144dab010", "unit": "U06", "role": "SetCurrentAlcoholInternal", "bytes": "40534883ec208b8124010000488bd989"},
    {"va": "0x144da9700", "unit": "U06", "role": "apply delta helper (total consumed; tail 0x144dab010)", "bytes": "48895c2408574883ec208bfa488bd985"},
    {"va": "0x144da9860", "unit": "U06", "role": "Bust(status)", "bytes": "48895c24104889742418574883ec2048"},
    {"va": "0x144da93b0", "unit": "U05", "role": "effect-list predicate helper (GiveDelta owner/valid filter)", "bytes": "48895c24084889742410574883ec2048"},
    {"va": "0x144dab130", "unit": "U05", "role": "effect list relation check used for core effect flag", "bytes": "48896c2420574883ec60488bfa4c8bc1"},
    {"va": "0x144da8ea0", "unit": "U05", "role": "merge TArray<Effect*> lists (player merge; exact semantics unresolved)", "bytes": "48894c240841554883ec504c6349084c"},
    {"va": "0x144dabce0", "unit": "U05", "role": "GiveDeltaAlcohol PostApply -> resolves status/actor, calls 0x144dab980", "bytes": "48895c24084889742410574883ec2048"},
    {"va": "0x144dabc10", "unit": "U05", "role": "AddAlcohol PostApply: dec OwnerSkillItem[+0xa4]", "bytes": "40574883ec20488b4168488bf94885c0"},
    {"va": "0x144daa850", "unit": "U05", "role": "preview wrapper flag=0", "bytes": "4883ec384c8d4c2458c7442458000000"},
    {"va": "0x144daacc0", "unit": "U05", "role": "preview wrapper flag=0", "bytes": "4883ec38c644242000e8a2fbffff4883"},
    {"va": "0x144daace0", "unit": "U05", "role": "preview wrapper flags=1 (removes OverkillOnly from L)", "bytes": "4883ec384c8d4c2458c7442458000000"},
    {"va": "0x144cf70e0", "unit": "U06", "role": "Drink UFunction thunk -> 0x144da9a40", "bytes": "48895c2408488974241048897c241855"},
]

# Native vtable slot expectations verified from .rdata.
VTABLE_SLOTS = [
    {"vtable": "0x1478c2a20", "class": "BCS_DrinkResultEffect", "apply_0x2b8": "0x144cf57b0", "post_0x2c0": "0x144479830"},
    {"vtable": "0x1478c2ce8", "class": "BCS_DrinkResultEffect_AddAlcohol", "apply_0x2b8": "0x144dabbe0", "post_0x2c0": "0x144dabc10"},
    {"vtable": "0x1478c2fb0", "class": "BCS_DrinkResultEffect_GiveDeltaAlcohol", "apply_0x2b8": "0x144dabbf0", "post_0x2c0": "0x144dabce0"},
    {"vtable": "0x1478c3370", "class": "BCS_DrinkResultEffect_InvertAlcohol", "apply_0x2b8": "0x144dabe10", "post_0x2c0": "0x144479830"},
    {"vtable": "0x1478c3688", "class": "BCS_DrinkResultEffect_OverkillOnly", "apply_0x2b8": "0x144dd6880", "post_0x2c0": "0x144479830"},
]

# Capstone instruction assertions (VA, mnemonic, op_str fragment).
INSTRUCTION_CHECKS = [
    (0x144da9c02, "mov", "edx, 0x63"),
    (0x144da9c07, "movd", "xmm0, dword ptr [r11 + 0x4c]"),
    (0x144da9c12, "cvtdq2ps", "xmm0, xmm0"),
    (0x144da9c15, "mulss", "xmm0, dword ptr [r9 + rax]"),
    (0x144da9c1b, "cvttss2si", "rax, xmm0"),
    (0x144da9c20, "cmp", "rax, rdx"),
    (0x144da9c32, "mov", "dword ptr [r9 + rax], ecx"),
    (0x144da9c36, "add", "edi, dword ptr [r11 + 0x5c]"),
    (0x144da9c3a, "mov", "dword ptr [r11 + 0x50], ecx"),
    (0x144da9c52, "mov", "rax, qword ptr [r15 + 0xb0]"),
    (0x144da9c69, "call", "0x144d49b10"),
    (0x144da9dbf, "call", "0x144da8ea0"),
    (0x144da9e58, "mov", "rdi, qword ptr [r12]"),
    (0x144da9f34, "xor", "ecx, ecx"),
    (0x144da9fb4, "xor", "r14d, r14d"),
    (0x144da9fe1, "call", "0x144ce4950"),
    (0x144daa038, "mov", "r12, qword ptr [rbp + 0x6f]"),
    (0x144daa06c, "call", "0x144da9910"),
    (0x144daa071, "mov", "dword ptr [rsi + 0x58], eax"),
    (0x144daa092, "call", "0x144dd6a00"),
    (0x144daa0b5, "call", "0x144ce4950"),
    (0x144daa0df, "call", "0x144cf5720"),
    (0x144daa123, "call", "0x144cf5990"),
    (0x144daa151, "cmp", "byte ptr [rax + 0x60], 0"),
    (0x144daa1d8, "movsxd", "rax, r13d"),
    (0x144daa203, "mov", "dword ptr [rsi + 0x1b0], r13d"),
    (0x144daa20e, "cmp", "r13d, 5"),
    (0x144daa219, "setge", "al"),
    (0x144daa227, "mov", "rcx, rax"),
    (0x144daa22a, "call", "0x144d9c800"),
    (0x144daa302, "call", "0x144d9c820"),
    (0x144daa31a, "mov", "eax, 3"),
    (0x144daa321, "cmovl", "eax, ecx"),
    (0x144daa32d, "cmovg", "r14d, eax"),
    (0x144daa331, "mov", "dword ptr [rsi + 0x198], r14d"),
    (0x144daa345, "lea", "rcx, [rsi + 0xf0]"),
    (0x144daa37a, "call", "0x142302eb0"),
    (0x144daa389, "mov", "eax, dword ptr [rsi + 0x12c]"),
    (0x144daa3a2, "mov", "byte ptr [rsi + 0x120], 1"),
    (0x144daa3ff, "call", "0x144df4960"),
    (0x144daa41f, "call", "0x142302eb0"),
    (0x144daa428, "mov", "byte ptr [rsi + 0x121], 0"),
    (0x144daa466, "xor", "al, al"),
    (0x144daa4ac, "mov", "al, 1"),
    (0x144da9914, "test", "rcx, rcx"),
    (0x144da9938, "movsxd", "rsi, edx"),
    (0x144da993d, "jne", "0x144da9966"),
    (0x144da9966, "cmp", "byte ptr [rcx + 0x54], 0"),
    (0x144da9990, "mov", "rcx, qword ptr [rbx]"),
    (0x144da9998, "mov", "rax, rbp"),
    (0x144da99ac, "mov", "edx, edi"),
    (0x144da99b3, "cmp", "eax, edi"),
    (0x144da99b7, "movsxd", "rsi, eax"),
    (0x144da99ec, "call", "0x144cf5720"),
    (0x144da99f1, "movsxd", "rsi, eax"),
    (0x144da99fd, "xor", "eax, eax"),
    (0x144da9a02, "cmovs", "rsi, rax"),
    (0x144da9a06, "mov", "r14, qword ptr [rsp + 0x28]"),
    (0x144da9a0b, "cmp", "rsi, rbp"),
    (0x144da9a13, "cmovl", "rbp, rsi"),
    (0x144da9a1c, "cmp", "rbp, -0x63"),
    (0x144da9a20, "cmovg", "r15d, ebp"),
    (0x144dabbe0, "mov", "eax, dword ptr [rcx + 0x70]"),
    (0x144dabbe3, "add", "eax, edx"),
    (0x144dabbf0, "movd", "xmm1, edx"),
    (0x144dabbfe, "cvttss2si", "eax, xmm1"),
    (0x144dabc02, "mov", "dword ptr [rcx + 0x70], eax"),
    (0x144dabc05, "xor", "eax, eax"),
    (0x144dabc07, "ret", ""),
    (0x144dabe19, "test", "edx, edx"),
    (0x144dabe1d, "xor", "eax, eax"),
    (0x144dabe78, "mov", "eax, dword ptr [r10 + 0x124]"),
    (0x144dabe81, "jle", "0x144dabe9c"),
    (0x144dabe85, "cmovg", "r9d, eax"),
    (0x144dabe90, "neg", "r9d"),
    (0x144dabe9c, "mov", "ecx, 0x63"),
    (0x144dabea4, "neg", "rax"),
    (0x144dabebc, "mov", "eax, r9d"),
    (0x144dabec5, "mov", "eax, ebx"),
    (0x144dd68ee, "movsxd", "r12, dword ptr [rdi + 0x124]"),
    (0x144dd68fb, "movsxd", "rdi, dword ptr [rdi + 0x12c]"),
    (0x144dd690b, "call", "qword ptr [rax + 0x170]"),
    (0x144dd69a1, "mov", "eax, dword ptr [rax + 0xec]"),
    (0x144dd69a7, "mov", "ecx, 1"),
    (0x144dd69bd, "movsxd", "rcx, eax"),
    (0x144dd69c3, "cmp", "rbp, rcx"),
    (0x144dd69c8, "cmp", "rbp, rdi"),
    (0x144dd69cd, "sub", "edi, dword ptr [rsi + 0x78]"),
    (0x144dd69d0, "cmovs", "edi, r13d"),
    (0x144dd69d4, "sub", "edi, r12d"),
    (0x144dd69d7, "mov", "eax, edi"),
    (0x144dab950, "push", "rbx"),
    (0x144dab970, "mov", "byte ptr [rbx + 0x60], 1"),
    (0x144dabdd0, "push", "rbx"),
    (0x144dd6840, "push", "rbx"),
    (0x144dd6860, "mov", "dword ptr [rbx + 0x78], 6"),
    (0x144cefe00, "push", "rbx"),
    (0x144cefe19, "lea", "rax, [rip + 0x2bd2c00]"),
    (0x144cefe30, "push", "rbx"),
    (0x144cefe49, "lea", "rax, [rip + 0x2bd2e98]"),
    (0x144dab010, "push", "rbx"),
    (0x144dab027, "test", "edx, edx"),
    (0x144dab032, "test", "r8b, r8b"),
    (0x144dab037, "mov", "dword ptr [rcx + 0x128], eax"),
    (0x144dab055, "divss", "xmm1, xmm0"),
    (0x144dab059, "minss", "xmm1, dword ptr [rip + 0x1b7b2d7]"),
    (0x144dab061, "comiss", "xmm1, dword ptr [rip + 0x1c67964]"),
    (0x144dab072, "mov", "byte ptr [rbx + 0x1a0], 2"),
    (0x144dab084, "mov", "byte ptr [rbx + 0x1a0], 1"),
    (0x144dab098, "mov", "byte ptr [rbx + 0x1a0], 0"),
    (0x144dab0ab, "lea", "rcx, [rbx + 0xd0]"),
    (0x144dab0bc, "call", "0x142302eb0"),
    (0x144da970f, "test", "edx, edx"),
    (0x144da9713, "add", "dword ptr [rcx + 0x19c], edx"),
    (0x144da9728, "mov", "edx, dword ptr [rbx + 0x124]"),
    (0x144da9731, "add", "edx, edi"),
    (0x144da9740, "jmp", "0x144dab010"),
    (0x144dab9e3, "movzx", "eax, byte ptr [r15 + 0x120]"),
    (0x144dab9fd, "mov", "rdi, qword ptr [r15 + 0x1a8]"),
    (0x144daba08, "mov", "eax, dword ptr [r15 + 0x124]"),
    (0x144dabaf3, "mov", "r13d, eax"),
    (0x144dabb10, "call", "0x144cf5720"),
    (0x144dabb21, "call", "0x144da9700"),
    (0x144dabb2d, "cmp", "dword ptr [r15 + 0x124], ecx"),
    (0x144dabb66, "test", "r13d, r13d"),
    (0x144dabb6b, "test", "rsi, rsi"),
    (0x144dabb71, "add", "ebp, ecx"),
    (0x144dabb77, "jge", "0x144dabb7d"),
    (0x144dabb7f, "cmp", "byte ptr [rsp + 0x70], 0"),
    (0x144dabb84, "jne", "0x144dabba7"),
    (0x144dabba2, "call", "0x144df2b70"),
    (0x144dabbaa, "call", "0x144da9860"),
    (0x144dabbb4, "mov", "eax, ebx"),
    (0x144dabbc5, "xor", "eax, eax"),
    (0x144da9dea, "test", "r13b, r13b"),
    (0x144da9fbb, "mov", "rbx, qword ptr [r15]"),
    (0x144dab130, "mov", "qword ptr [rsp + 0x20], rbp"),
    (0x144dab1d0, "cmp", "r8, rdi"),
    (0x144dab1e5, "call", "0x144d9c910"),
    (0x144dab207, "call", "0x144daa770"),
    (0x144dab2e8, "call", "0x144da93b0"),
]


def _status(**kw):
    base = {
        "alcohol_current": 0,
        "alcohol_previous": 0,
        "alcohol_max": 100,
        "percent": 0.0,
        "state": 0,
        "busted": False,
        "total_tp": 0,
        "total_alcohol_consumed": 0,
        "last_power_strong": False,
        "effects": [],
        "events": [],
        "owner_is_player": False,
        "fam_defeat_sealed": False,
    }
    base.update(kw)
    return base


def _drink(alcohol, tp=0, ignore=False, **kw):
    d = {
        "alcohol": alcohol,
        "tp": tp,
        "ignore_per_glass_effects": ignore,
        "final_alcohol": None,
        "result_alcohol": None,
    }
    d.update(kw)
    return d


def _e(kind, **kw):
    e = {"kind": kind}
    e.update(kw)
    return e


def run_model_vectors():
    """Deterministic vectors with independent literal expectations."""
    out = []

    def check(vid, unit, desc, actual, expected):
        ok = actual == expected
        out.append(
            {
                "id": vid,
                "unit": unit,
                "description": desc,
                "expected": expected,
                "actual": actual,
                "ok": ok,
            }
        )

    # --- individual payloads -------------------------------------------------
    check("MV01", "U04", "MultiplyAlco 0.5 positive truncation: 1->0,3->1,5->2,9->4",
          [model.multiply_alco_apply(x, 0.5) for x in (1, 3, 5, 9)], [0, 1, 2, 4])
    check("MV02", "U04", "MultiplyAlco zero/negative returned unchanged",
          [model.multiply_alco_apply(x, 0.5) for x in (0, -1, -3, -99)], [0, -1, -3, -99])
    check("MV03", "U05", "AddAlcohol native apply = alcohol + value",
          [model.add_alcohol_apply(a, v) for a, v in ((10, 1), (99, 5), (-4, 2))], [11, 104, -2])
    check("MV04", "U05", "GiveDeltaAlcohol apply stores max(alcohol,0) at +0x70 and returns 0",
          (lambda e: ([model.give_delta_alcohol_apply(e, a) for a in (7, -5)], e["delta"]))(_e("GiveDeltaAlcohol")),
          ([0, 0], 0))
    e4 = _e("GiveDeltaAlcohol")
    give_returns = [model.give_delta_alcohol_apply(e4, 7), e4["delta"],
                    model.give_delta_alcohol_apply(e4, -5), e4["delta"]]
    check("MV05", "U05", "GiveDeltaAlcohol payload overwritten each transform call",
          give_returns, [0, 7, 0, 0])
    check("MV06", "U05", "InvertAlcohol positive: charge cur, delta>cur -> -min(delta,cur)",
          [model.invert_alcohol_apply(d, _status(alcohol_current=c))
           for d, c in ((5, 3), (5, 9), (5, 0), (5, -4))],
          [-3, -5, 0, 0])
    check("MV07", "U05", "InvertAlcohol negative delta -> clamp(-delta,-99,99)",
          [model.invert_alcohol_apply(d, _status(alcohol_current=0)) for d in (-1, -50, -99)],
          [1, 50, 99])
    check("MV08", "U05", "InvertAlcohol 0 -> 0; missing weak status returns delta unchanged",
          [model.invert_alcohol_apply(0, _status()), model.invert_alcohol_apply(37, None),
           model.invert_alcohol_apply(-37, None)], [0, 37, -37])
    check("MV09", "U05", "OverkillOnly requires max <= start+cur < max+bonus; return max(max-6,0)-cur (may be negative)",
          [model.overkill_only_apply(s, _status(alcohol_current=c, alcohol_max=m), 6, 10)
           for s, c, m in ((10, 95, 100), (5, 95, 100), (20, 95, 100), (10, 90, 100), (10, 55, 50))],
          [-1, -1, 0, 4, 0])
    check("MV10", "U05", "OverkillOnly max-6 clamped >=0 before subtracting current (unclamped); missing status -> 0",
          [model.overkill_only_apply(10, _status(alcohol_current=3, alcohol_max=4), 6, 10),
           model.overkill_only_apply(0, _status(alcohol_current=4, alcohol_max=4), 6, 10),
           model.overkill_only_apply(10, None, 6, 10)],
          [-3, -4, 0])

    # --- 0x144da9910 ---------------------------------------------------------
    add3 = _e("AddAlcohol", value=3)
    add9 = _e("AddAlcohol", value=9)
    check("MV11", "U05", "0x144da9910 null drink -> 0; empty F -> clamp(delta,-99,99)",
          [model.drink_effect_chain_0x144da9910(None, 50, []),
           model.drink_effect_chain_0x144da9910(_drink(10), 150, []),
           model.drink_effect_chain_0x144da9910(_drink(10), -150, [])], [0, 99, -99])
    check("MV12", "U05", "0x144da9910 +0x54==0 overwrites and floors final at 0",
          [model.drink_effect_chain_0x144da9910(_drink(10), 5, [add3, add9]),
           model.drink_effect_chain_0x144da9910(_drink(10), 5, [add3, _e("MultiplyAlco", multiplier=0.5)]),
           model.drink_effect_chain_0x144da9910(_drink(10), 5, [_e("AddAlcohol", value=-20)])],
          [17, 4, 0])
    check("MV13", "U05", "0x144da9910 +0x54!=0 max-only: negative/non-improving results ignored",
          [model.drink_effect_chain_0x144da9910(_drink(10, ignore=True), 5, [add3, add9]),
           model.drink_effect_chain_0x144da9910(_drink(10, ignore=True), -5, [add3, _e("AddAlcohol", value=-20)]),
           model.drink_effect_chain_0x144da9910(_drink(10, ignore=True), 5, [_e("MultiplyAlco", multiplier=0.5)])],
          [17, -2, 5])
    check("MV14", "U05", "0x144da9910 clamps argument per effect and return to [-99,99]",
          [model.drink_effect_chain_0x144da9910(_drink(10), 5, [_e("AddAlcohol", value=200)]),
           model.drink_effect_chain_0x144da9910(_drink(10, ignore=True), 150, [add3]),
           model.drink_effect_chain_0x144da9910(_drink(10, ignore=True), -150, [add3])],
          [99, 99, -96])

    # --- preview -------------------------------------------------------------
    s = _status(effects=[_e("AddAlcohol", value=2), _e("MultiplyAlco", multiplier=0.5)])
    d1, d2 = _drink(30), _drink(9)
    p = model.preview_pipeline(s, [d1, None, d2], [1.0, 1.0, 0.5])
    check("MV15", "U05", "Preview per-drink deltas use f32 mult trunc+clamp and skip null; no drink writes",
          (p["deltas"], d1["final_alcohol"], d1["result_alcohol"], d2["final_alcohol"]),
          ([30, None, 4], None, None, None))
    # F=[AddAlcohol +2]: per drink (30->32, 9*0.5=4->6) sum=38; global loop MultiplyAlco 0.5 -> 19
    check("MV16", "U05", "Preview applies AddAlcohol per drink then non-Add global effects on running sum",
          p["delta"], 19)
    s2 = _status(effects=[_e("MultiplyAlco", multiplier=0.5), _e("OverkillOnly"),
                          _e("AddAlcohol", value=2), _e("OverkillOnly"),
                          _e("GiveDeltaAlcohol")])
    p2 = model.preview_pipeline(s2, [_drink(20)], [1.0], remove_overkill_flag=1)
    # remove_overkill -> [Multiply 0.5, Add +2, GiveDelta]
    # F=[Add +2]: 20+2=22; global: Multiply -> 11; GiveDelta apply stores 11, returns 0; out_total += 11
    check("MV17", "U05", "Preview flag=1 removes all OverkillOnly from L; GiveDelta zeroes running and fills out_total",
          (p2["delta"], p2["out_total"], [e["kind"] for e in p2["ordered_effects"]]),
          (0, 11, ["MultiplyAlco", "AddAlcohol", "GiveDeltaAlcohol"]))
    s3 = _status(effects=[_e("OverkillOnly"), _e("AddAlcohol", value=0)])
    # no flag: L keeps Overkill; F=Add 0 -> running 0; Overkill moved to end; Overkill(start=0,cur=0,max=100)->0
    p3 = model.preview_pipeline(s3, [_drink(20)], [1.0], remove_overkill_flag=0)
    check("MV18", "U04", "Preview flag=0 keeps OverkillOnly and moves first OverkillOnly to end of L",
          ([e["kind"] for e in p3["ordered_effects"]], p3["delta"]),
          (["AddAlcohol", "OverkillOnly"], 0))
    s4 = _status(effects=[_e("AddAlcohol", value=2)])
    p4 = model.preview_pipeline(s4, [_drink(10)], [1.0], owner_is_drinker=True, owner_gate_0x144d9c800=True)
    check("MV19", "U05", "Preview owner IsA BCS_Drinker && gate 0x144d9c800 true -> return 0 (still computes out_total)",
          (p4["delta"], p4["out_total"]), (0, 0))
    check("MV20", "U05", "per_drink_delta f32 truncation and clamp boundaries",
          [model.per_drink_delta(10, 0.25), model.per_drink_delta(-3, 0.5),
           model.per_drink_delta(200, 1.0), model.per_drink_delta(10, None)],
          [2, -1, 99, 10])

    # --- core ----------------------------------------------------------------
    cdr1, cdr2 = _drink(12, tp=1), _drink(30, tp=4)
    cs = _status(alcohol_current=20, alcohol_max=100, effects=[_e("AddAlcohol", value=2)])
    cr = model.core_pipeline(cs, [cdr1, cdr2], [1.0, 0.5], apply_effects_flag=1)
    # deltas 12 and 15; F=[Add +2]: results 14 and 17; sum=31; Add skipped in global; current 51
    check("MV21", "U05", "Core writes FinalAlcohol(+0x50), ResultAlcohol(+0x58), sums running; AddAlcohol excluded from global loop",
          (cr["deltas"], cdr1["final_alcohol"], cdr1["result_alcohol"],
           cdr2["final_alcohol"], cdr2["result_alcohol"], cr["delta"], cs["alcohol_current"]),
          ([12, 15], 12, 14, 15, 17, 31, 51))
    check("MV22", "U06", "Core TP reads drink+0x5c in pass 1 and clamps TotalTP(+0x198) to 0..3",
          cs["total_tp"], 3)
    check("MV23", "U06", "Core percent/state/previous/last_power/consumed updates",
          (cs["alcohol_previous"], cs["percent"] == model.f32(0.51), cs["state"],
           cs["last_power_strong"], cs["total_alcohol_consumed"]),
          (20, True, 1, True, 31))
    check("MV24", "U06", "Core broadcasts OnUpdatedAlcohol, OnUpdatedTotalTP, OnDrinked, OnUpdatedAlcoholByDrink",
          [e["event"] for e in cs["events"]],
          ["OnUpdatedAlcohol", "StatTags", "OnUpdatedTotalTP", "OnDrinked", "OnUpdatedAlcoholByDrink"])
    cs2 = _status(alcohol_current=60, alcohol_max=100, effects=[_e("AddAlcohol", value=50)])
    cr2 = model.core_pipeline(cs2, [_drink(10)], [1.0], apply_effects_flag=0)
    check("MV25", "U05", "Core flag=0 aliases status.DrinkResultEffects: Add+50 applied per drink (10+50=60) -> current 120 >= max -> bust",
          (cr2["delta"], cs2["alcohol_current"], cs2["effects"], cr2["ok"], cs2["busted"]),
          (60, 120, [{"kind": "AddAlcohol", "value": 50}], False, True))
    cs3 = _status(alcohol_current=95, alcohol_max=100, effects=[])
    cr3 = model.core_pipeline(cs3, [_drink(10)], [1.0], apply_effects_flag=0)
    check("MV26", "U06", "Core flag=0 and current>=max -> bBusted=1, OnBusted, returns 0",
          (cr3["ok"], cs3["busted"], cs3["events"][-1], cs3["fam_defeat_sealed"]),
          (False, True, {"event": "OnBusted", "source": "core"}, False))
    cs4 = _status(alcohol_current=95, alcohol_max=100, effects=[_e("AddAlcohol", value=50)])
    cr4 = model.core_pipeline(cs4, [_drink(10)], [1.0], apply_effects_flag=1)
    # flag!=0 skips bust check even when current>=max; AddAlcohol gives 10+50=60 -> current 155
    check("MV27", "U06", "Core flag!=0 skips bust even when current>=max; returns 1",
          (cr4["ok"], cs4["alcohol_current"], cs4["busted"]), (True, 155, False))
    cs5 = _status(alcohol_current=0, alcohol_max=100,
                  effects=[_e("MultiplyAlco", multiplier=0.5), _e("OverkillOnly", bound_status=None)])
    cr5 = model.core_pipeline(cs5, [_drink(20)], [1.0], apply_effects_flag=1)
    # delta 20; Multiply ->10; Overkill bound_status None -> 0; current 0
    check("MV28", "U04", "Core flag!=0 removes OverkillOnly from L copy (inline 0x144da90a0): only MultiplyAlco runs -> 20*0.5=10",
          (cr5["delta"], cs5["alcohol_current"]), (10, 10))
    cs6 = _status(alcohol_current=0, alcohol_max=100,
                  effects=[_e("OverkillOnly"), _e("AddAlcohol", value=0)])
    # flag!=0 filters OverkillOnly from the L copy; actual status array order is untouched.
    cr6 = model.core_pipeline(cs6, [_drink(20)], [1.0], apply_effects_flag=1)
    check("MV29", "U04", "Core flag!=0 filters OverkillOnly only from L copy; actual status effect order untouched; Add+0 per-drink -> 20",
          (cr6["delta"], cs6["alcohol_current"], [e["kind"] for e in cs6["effects"]]),
          (20, 20, ["OverkillOnly", "AddAlcohol"]))
    cs7 = _status(alcohol_current=0, alcohol_max=100, effects=[_e("GiveDeltaAlcohol")])
    # delta 20; F empty; global GiveDelta -> payload 20, returns 0; running=0; post-apply GiveDelta calls 0x144dab980(status,20)
    cr7 = model.core_pipeline(cs7, [_drink(20)], [1.0], apply_effects_flag=1)
    post_give = [e for e in cs7["events"] if e["event"] == "OnUpdatedAlcohol"]
    check("MV30", "U05", "Core post-apply GiveDeltaAlcohol invokes 0x144dab980 and effect (bDoOnce=1) is removed by cleanup",
          (cr7["delta"], cs7["alcohol_current"], cs7["effects"], len(post_give)),
          (0, 20, [], 2))
    cs8 = _status(alcohol_current=0, alcohol_max=100,
                  effects=[_e("AddAlcohol", value=5, b_do_once=True),
                           _e("AddAlcohol", value=7, owner_skill={"a3": 1, "a4": 2}),
                           _e("AddAlcohol", value=9, owner_skill={"a3": 0, "a4": 0})])
    model.core_pipeline(cs8, [_drink(10)], [1.0], apply_effects_flag=1)
    # cleanup removes b_do_once=True and owner(a3!=0,a4<=0 after decrement 2->1 stays); keep [5? no removed], 7 (a3=1,a4=1>0), 9 (a3=0)
    check("MV31", "U05", "Core cleanup keeps !bDoOnce && (owner null || owner.a3==0 || owner.a4>0), stable order",
          [e["value"] for e in cs8["effects"]], [7, 9])
    cs9 = _status(alcohol_current=0, alcohol_max=100,
                  effects=[_e("AddAlcohol", value=5, owner_skill={"a3": 1, "a4": 1})])
    cr9 = model.core_pipeline(cs9, [_drink(10)], [1.0], apply_effects_flag=1)
    # AddAlcohol PostApply decrements owner a4 1->0 => cleanup removes it
    check("MV32", "U05", "AddAlcohol PostApply decrements owner+0xa4 so effect is cleaned up when it hits <=0",
          ([e["value"] for e in cs9["effects"]], cr9["delta"]), ([], 15))
    cs10 = _status(alcohol_current=10, alcohol_max=100)
    cr10 = model.core_pipeline(cs10, [_drink(1000000)], [1.0], apply_effects_flag=1)
    check("MV33", "U05", "Core hard clamp delta at 99 and zero floor on new current",
          (cr10["deltas"], cs10["alcohol_current"], cs10["last_power_strong"]), ([99], 109, True))
    cs11 = _status(alcohol_current=10, alcohol_max=100, effects=[_e("AddAlcohol", value=-50)])
    cr11 = model.core_pipeline(cs11, [_drink(5)], [1.0], apply_effects_flag=1)
    # F add -50: 5->-45; branch +0x54==0 floors at 0 -> result 0; running 0
    check("MV34", "U05", "Core per-drink negative result floored to 0 after effect loop",
          (cr11["per_drink_result"], cr11["delta"], cs11["alcohol_current"]), ([0], 0, 10))
    cs12 = _status(alcohol_current=10, alcohol_max=100, total_tp=3)
    model.core_pipeline(cs12, [_drink(5, tp=1)], [1.0], apply_effects_flag=1)
    tp_events = [e for e in cs12["events"] if e["event"] == "OnUpdatedTotalTP"]
    check("MV35", "U06", "Core TP: old=3 + tp=1 raw differs -> clamps to 3 and still broadcasts",
          (cs12["total_tp"], len(tp_events)), (3, 1))
    cs13 = _status(alcohol_current=10, alcohol_max=100, total_tp=2)
    model.core_pipeline(cs13, [_drink(5, tp=0)], [1.0], apply_effects_flag=1)
    check("MV36", "U06", "Core TP: tp_total=0 -> raw == old -> no TotalTP broadcast",
          (cs13["total_tp"], [e["event"] for e in cs13["events"]].count("OnUpdatedTotalTP")), (2, 0))
    cs14 = _status(alcohol_current=10, alcohol_max=150, effects=[_e("AddAlcohol", value=20)])
    cr14 = model.core_pipeline(cs14, [_drink(10)], [1.0], apply_effects_flag=1, owner_alcohol_gate_0x144d9c800=True)
    check("MV37", "U05", "Core alcohol gate 0x144d9c800 true skips AlcoholCurrent/consumed/OnUpdatedAlcohol, still OnDrinked",
          (cs14["alcohol_current"], cs14["total_alcohol_consumed"],
           [e["event"] for e in cs14["events"]].count("OnUpdatedAlcohol"),
           [e["event"] for e in cs14["events"]].count("OnDrinked")),
          (10, 0, 0, 1))
    cs15 = _status(alcohol_current=10, alcohol_max=100, total_tp=0)
    cr15 = model.core_pipeline(cs15, [_drink(10, tp=2)], [1.0], apply_effects_flag=1, owner_tp_gate_0x144d9c820=True)
    check("MV38", "U06", "Core TP gate 0x144d9c820 true skips TotalTP update/broadcast",
          (cs15["total_tp"], [e["event"] for e in cs15["events"]].count("OnUpdatedTotalTP")), (0, 0))
    cs16 = _status(alcohol_current=5, alcohol_max=100, owner_is_player=True)
    cr16 = model.core_pipeline(cs16, [_drink(100)], [1.0], apply_effects_flag=0)
    check("MV39", "U06", "Core flag=0 bust (5+99>=100) with Owner player triggers PlayerBustWorldNotify",
          (cr16["ok"], cs16["busted"], [e["event"] for e in cs16["events"]][-2:]),
          (False, True, ["OnBusted", "PlayerBustWorldNotify"]))

    # --- GiveDeltaAlcohol post helper 0x144dab980 ---------------------------
    gs = _status(alcohol_current=80, alcohol_max=100, total_alcohol_consumed=0,
                 effects=[_e("InvertAlcohol", bound_status="SELF"), _e("OverkillOnly", bound_status="SELF")])
    gs["effects"][0]["bound_status"] = gs
    gs["effects"][1]["bound_status"] = gs
    # start=25; Invert(+25, cur80)->-25; Overkill(start=-25,cur80,max100)->0 (start+cur<max); apply 0; current 80 < max -> no bust
    ret = model.give_delta_post_0x144dab980(gs, 25, actor_bonus=10)
    check("MV40", "U05", "0x144dab980: Invert then Overkill then apply; returns post-transform delta",
          (ret, gs["alcohol_current"], gs["busted"]), (0, 80, False))
    gs2 = _status(alcohol_current=80, alcohol_max=100, effects=[_e("InvertAlcohol", bound_status="SELF")])
    gs2["effects"][0]["bound_status"] = gs2
    # start=10 -> Invert => -10; apply -> 70; no bust
    ret2 = model.give_delta_post_0x144dab980(gs2, 10)
    check("MV41", "U05", "0x144dab980 with Invert only: pos delta becomes negative capped by current",
          (ret2, gs2["alcohol_current"], gs2["total_alcohol_consumed"]), (-10, 70, 0))
    gs3 = _status(alcohol_current=60, alcohol_max=100, effects=[_e("OverkillOnly")])
    gs3["effects"][0]["bound_status"] = gs3
    # start=40 -> Overkill: start+cur=100, max=100, max+bonus=110 -> headroom max(100-6,0)-60=34
    ret3 = model.give_delta_post_0x144dab980(gs3, 40, actor_bonus=10)
    check("MV42", "U05", "0x144dab980 Overkill transforms delta to 34; new current 94 <100 no bust",
          (ret3, gs3["alcohol_current"], gs3["busted"], gs3["total_alcohol_consumed"]), (34, 94, False, 34))
    gs4 = _status(alcohol_current=60, alcohol_max=100, effects=[_e("OverkillOnly")])
    gs4["effects"][0]["bound_status"] = gs4
    # start=45 -> Overkill: total 105, max 100, bonus 10 -> headroom 100-6-60=34; new current 94? wait start delta used for r13=45; Overkill gives 34; apply -> 94 no bust. Need start where new >= max: start=50: total 110 >= max+10 ->0. Use max=100, cur=90, start=15: total 105 <110, headroom=4, new=94. Hmm overkill by design pulls back below max unless value>... cur=95,start=7: total102, headroom 100-6-95=-1 ->0; new=95. To reach >=max with Overkill, need cur close to max and headroom delta= max-6-cur => new = max-6 < max. So with value6 new never reaches max when Invert absent? unless Overkill returns? Actually new = max-6. Cannot bust! With Invert start positive can be negative; never bust. But GiveDelta post with no Overkill can bust when start large. Test no Overkill: cur=90, max=100, start=15 -> current 105 >=100; old=90 < max+0? threshold=max=100 (no overkill) so oldAlcohol=90<100 and r13=15>0 -> wouldBust true; call 0x144df2b70; always Bust.
    gs5 = _status(alcohol_current=90, alcohol_max=100, effects=[])
    ret5 = model.give_delta_post_0x144dab980(gs5, 15, actor_bonus=10)
    ev5 = [e["event"] for e in gs5["events"]]
    check("MV43", "U05", "0x144dab980 without Overkill: new>=max -> wouldBust calls 0x144df2b70 then always Bust",
          (ret5, gs5["alcohol_current"], gs5["busted"], [x for x in ev5 if x.startswith("Call_") or x == "OnBusted"]),
          (15, 105, True, ["Call_0x144df2b70", "OnBusted"]))
    gs6 = _status(alcohol_current=90, alcohol_max=100, effects=[], busted=True)
    ret6 = model.give_delta_post_0x144dab980(gs6, 15, actor_bonus=10)
    check("MV44", "U05", "0x144dab980 old bBusted=1 skips 0x144df2b70 but still calls Bust",
          ([e["event"] for e in gs6["events"] if e["event"].startswith("Call_")], gs6["busted"]), ([], True))
    gs7 = _status(alcohol_current=99, alcohol_max=100, effects=[])
    # start=1 -> new 100; old=99 < threshold 100 and r13>0 -> wouldBust true, call 0x144df2b70
    model.give_delta_post_0x144dab980(gs7, 1, actor_present=True, owner_skill_item_present=True)
    check("MV45", "U05", "0x144dab980 wouldBust boundary oldAlcohol < max (99<100 true)",
          [e for e in gs7["events"] if e["event"] == "Call_0x144df2b70"], [{"event": "Call_0x144df2b70", "actor_present": True}])
    gs8 = _status(alcohol_current=100, alcohol_max=100, effects=[])
    model.give_delta_post_0x144dab980(gs8, 1, actor_present=True, owner_skill_item_present=True)
    check("MV46", "U05", "0x144dab980 wouldBust false when oldAlcohol == max (100<100 false) but Bust still runs",
          ([e["event"] for e in gs8["events"] if e["event"] == "Call_0x144df2b70"], gs8["busted"]), ([], True))
    gs9 = _status(alcohol_current=50, alcohol_max=100, effects=[])
    ret9 = model.give_delta_post_0x144dab980(gs9, 100, actor_bonus=10)
    # new=150, threshold=100 (no Overkill), old=50<100, r13=100>0; actor/os present -> call
    check("MV47", "U05", "0x144dab980 large delta bust + total consumed increments by delta; return delta",
          (ret9, gs9["alcohol_current"], gs9["total_alcohol_consumed"], gs9["busted"]), (100, 150, 100, True))
    gs10 = _status(alcohol_current=50, alcohol_max=100, effects=[_e("OverkillOnly")])
    gs10["effects"][0]["bound_status"] = gs10
    # start=100 -> Overkill: start+cur=150 >= 110 -> 0; apply 0; no bust
    ret10 = model.give_delta_post_0x144dab980(gs10, 100, actor_bonus=10)
    check("MV48", "U05", "0x144dab980 Overkill returns 0 above bonus window (start+cur >= max+bonus)",
          (ret10, gs10["alcohol_current"], gs10["busted"]), (0, 50, False))

    # --- set_current_alcohol / percent / state -------------------------------
    st = _status(alcohol_current=10, alcohol_max=100)
    model.set_current_alcohol(st, 25, update_previous_flag=1)
    check("MV49", "U06", "0x144dab010 flag=1: previous=old current, current=max(new,0), floor 0",
          (st["alcohol_previous"], st["alcohol_current"], st["percent"] == model.f32(0.25), st["state"]),
          (10, 25, True, 1))
    st2 = _status(alcohol_current=10, alcohol_max=100)
    model.set_current_alcohol(st2, -5, update_previous_flag=0)
    check("MV50", "U06", "0x144dab010 flag=0: previous also overwritten with clamped new value",
          (st2["alcohol_previous"], st2["alcohol_current"], st2["percent"], st2["state"]), (0, 0, 0.0, 0))
    check("MV51", "U06", "state thresholds strict >0.6f -> 2, >0.2f -> 1, else 0; percent capped at 1.0f",
          [model.state_from_percent(v) for v in (0.0, 0.2, 0.2001, 0.6, 0.6001, 1.0)],
          [0, 0, 1, 1, 2, 2])
    check("MV52", "U06", "percent_for max<=0 -> 0; cur>max capped 1.0f",
          (model.percent_for(50, 0), model.percent_for(50, -1), model.percent_for(250, 100)),
          (0.0, 0.0, 1.0))
    st3 = _status(alcohol_current=10, alcohol_max=100, total_alcohol_consumed=0)
    model.apply_delta_0x144da9700(st3, 15)
    model.apply_delta_0x144da9700(st3, -5)
    check("MV53", "U06", "0x144da9700: total consumed += only positive delta; tail SetCurrentAlcohol(cur+delta, prev=current)",
          (st3["total_alcohol_consumed"], st3["alcohol_current"], st3["alcohol_previous"]), (15, 20, 25))

    # --- helper semantics -----------------------------------------------------
    effs = [_e("Base"), _e("OverkillOnly", tag=1), _e("AddAlcohol", value=1), _e("OverkillOnly", tag=2)]
    moved = model.move_first_overkill_to_end(list(effs))
    check("MV54", "U04", "0x144dd6a00 moves only the FIRST OverkillOnly to the end",
          [e["kind"] + (":" + str(e.get("tag", "")) if "tag" in e else "") for e in moved],
          ["Base", "AddAlcohol", "OverkillOnly:2", "OverkillOnly:1"])
    removed = model.remove_all_overkill(list(effs))
    check("MV55", "U04", "0x144da90a0 removes ALL OverkillOnly preserving order of the rest",
          [e["kind"] for e in removed], ["Base", "AddAlcohol"])
    check("MV56", "U05", "cleanup predicate exact truth table",
          [model.effect_survives_post_cleanup(e) for e in (
              _e("Base"), _e("Base", b_do_once=True), _e("Base", owner_skill={"a3": 1, "a4": 1}),
              _e("Base", owner_skill={"a3": 1, "a4": 0}), _e("Base", owner_skill={"a3": 0, "a4": 0}),
              _e("Base", owner_skill={"a3": 0, "a4": -2}))],
          [True, False, True, False, True, True])
    attempted = False
    try:
        model.apply_effect_result(_e("UnknownBP"), 5)
    except ValueError:
        attempted = True
    check("MV57", "U05", "unknown BP effect kind raises instead of inventing a transform", attempted, True)
    # overflow / owner player hooks not redefined; core parity of truncation with owner model is tested separately.
    return out


def load_pe_sections(data: bytes):
    if data[:2] != b"MZ":
        raise ValueError("not a PE file")
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
        raise ValueError("missing PE signature")
    nsec = struct.unpack_from("<H", data, e_lfanew + 6)[0]
    opt_size = struct.unpack_from("<H", data, e_lfanew + 20)[0]
    sec_off = e_lfanew + 24 + opt_size
    sections = []
    for i in range(nsec):
        o = sec_off + i * 40
        name = data[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, o + 8)
        sections.append((name, vaddr, vsize, raw_ptr, raw_size))
    return sections


def va_to_offset(sections, va: int) -> int:
    rva = va - IMAGE_BASE
    for name, vaddr, vsize, raw_ptr, raw_size in sections:
        span = max(vsize, raw_size)
        if vaddr <= rva < vaddr + span:
            off = raw_ptr + (rva - vaddr)
            if off + 16 <= raw_ptr + raw_size or raw_size == 0:
                return off
            return off
    raise ValueError(f"VA 0x{va:x} not mapped")


def verify_with_exe(exe_path: Path):
    data = exe_path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    ok = True
    checks = []
    size_ok = len(data) == EXE_SIZE
    sha_ok = sha == EXE_SHA256
    if not size_ok:
        checks.append({"check": "exe_size", "ok": False, "actual": len(data), "expected": EXE_SIZE})
    if not sha_ok:
        checks.append({"check": "exe_sha256", "ok": False, "actual": sha, "expected": EXE_SHA256})
    ok &= size_ok and sha_ok
    sections = load_pe_sections(data)
    sig_pass = 0
    for sig in SIGNATURES:
        va = int(sig["va"], 16)
        off = va_to_offset(sections, va)
        actual = data[off:off + len(sig["bytes"]) // 2].hex()
        good = actual == sig["bytes"]
        sig_pass += int(good)
        if not good:
            checks.append({"check": "signature", "va": sig["va"], "ok": False,
                           "actual": actual, "expected": sig["bytes"]})
            ok = False
    vt_pass = 0
    for vt in VTABLE_SLOTS:
        base = int(vt["vtable"], 16)
        off = va_to_offset(sections, base)
        apply_val = struct.unpack_from("<Q", data, off + 0x2B8)[0]
        post_val = struct.unpack_from("<Q", data, off + 0x2C0)[0]
        good = apply_val == int(vt["apply_0x2b8"], 16) and post_val == int(vt["post_0x2c0"], 16)
        vt_pass += int(good)
        if not good:
            checks.append({"check": "vtable", "vtable": vt["vtable"], "ok": False,
                           "actual_apply": hex(apply_val), "actual_post": hex(post_val)})
            ok = False
    ins_pass = 0
    try:
        import capstone  # type: ignore
    except ImportError as exc:  # pragma: no cover
        print(f"ERROR: capstone is required for --exe instruction checks: {exc}", file=sys.stderr)
        raise SystemExit(2)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    for va, mnemonic, fragment in INSTRUCTION_CHECKS:
        off = va_to_offset(sections, va)
        decoded = list(md.disasm(data[off:off + 16], va, 1))
        if not decoded:
            checks.append({"check": "instruction", "va": hex(va), "ok": False, "error": "decode failed"})
            ok = False
            continue
        ins = decoded[0]
        good = ins.mnemonic == mnemonic and fragment in ins.op_str
        ins_pass += int(good)
        if not good:
            checks.append({"check": "instruction", "va": hex(va), "ok": False,
                           "actual": f"{ins.mnemonic} {ins.op_str}".strip(),
                           "expected": f"{mnemonic} {fragment}".strip()})
            ok = False
    return ok, {
        "exe_path": str(exe_path),
        "sha256": sha,
        "size": len(data),
        "sections": [s[0] for s in sections],
        "signature_pass": sig_pass,
        "signature_total": len(SIGNATURES),
        "vtable_pass": vt_pass,
        "vtable_total": len(VTABLE_SLOTS),
        "instruction_pass": ins_pass,
        "instruction_total": len(INSTRUCTION_CHECKS),
        "failures": checks,
    }


def build_evidence():
    vectors = run_model_vectors()
    static_ok = True
    # static consistency checks that do not need the exe
    vas = [s["va"] for s in SIGNATURES]
    if len(vas) != len(set(vas)):
        static_ok = False
    for s in SIGNATURES:
        if len(bytes.fromhex(s["bytes"])) != 16:
            static_ok = False
    for vt in VTABLE_SLOTS:
        assert vt["apply_0x2b8"].startswith("0x144") and vt["post_0x2c0"].startswith("0x14")
    if not all(v["ok"] for v in vectors):
        static_ok = False
    evidence = {
        "schema": "p15_agent32_evidence_v1",
        "task": "p15",
        "unit_scope": ["U04", "U05", "U06"],
        "exe_sha256": EXE_SHA256,
        "exe_size": EXE_SIZE,
        "image_base": "0x140000000",
        "signatures": SIGNATURES,
        "vtable_slots": VTABLE_SLOTS,
        "instruction_checks": [
            {"va": hex(va), "mnemonic": m, "op_str_fragment": frag}
            for va, m, frag in INSTRUCTION_CHECKS
        ],
        "model_vectors": vectors,
        "field_offsets": {
            "BCS_DrinkResultEffect": {"bDoOnce": "0x60", "OwnerSkillItem": "0x68"},
            "BCS_DrinkResultEffect_AddAlcohol": {"Value": "0x70"},
            "BCS_DrinkResultEffect_GiveDeltaAlcohol": {"DeltaAlcohol": "0x70"},
            "BCS_DrinkResultEffect_InvertAlcohol": {"DrinkerStatus_weak": "0x70"},
            "BCS_DrinkResultEffect_OverkillOnly": {"DrinkerStatus_weak": "0x70", "Value": "0x78"},
            "BCS_DrinkDataAsset": {
                "Alcohol": "0x4c",
                "FinalAlcohol": "0x50",
                "bIgnorePerGlassAlcoholEffects": "0x54",
                "ResultAlcohol": "0x58",
                "TP": "0x5c",
                "bAlcoholFollowsBartender": "0x60",
            },
            "BCS_DrinkerStatusComponent": {
                "OwnerPrivate": "0xa8",
                "WorldPrivate": "0xb0",
                "OnBusted": "0xc0",
                "OnUpdatedAlcohol": "0xd0",
                "OnUpdatedTotalTP": "0xf0",
                "OnDrinked": "0x100",
                "OnUpdatedAlcoholByDrink": "0x110",
                "bBusted": "0x120",
                "bFamDefeatSealedOnCheer": "0x121",
                "AlcoholCurrent": "0x124",
                "AlcoholPrevious": "0x128",
                "AlcoholMax": "0x12c",
                "AlcoholCurrentPercent": "0x130",
                "DrinkHistory": "0x138",
                "TotalTP": "0x198",
                "TotalAlcoholConsumed": "0x19c",
                "AlcoholState": "0x1a0",
                "LastDrinkAlcoholPower": "0x1a1",
                "DrinkResultEffects": "0x1a8/count 0x1b0",
                "OwnerDrinker_weak": "0x1c8",
            },
        },
        "unresolved": [
            "0x144d9c800 / 0x144d9c820 owner-drinker gate semantics (FName globals 0x148b00888 / 0x148b00890)",
            "0x144da8ea0 extras pre-filter producer: what populates world+0x228 -> +0x300/+0x308 owner list is unresolved; filter predicate is modelled via extras_owners",
            "0x144dab130 / 0x144da9a40 determine the core effect flag (r9b of 0x144da9b50: nonzero filters OverkillOnly from L copy and skips bust); exact relation predicate is unresolved and passed explicitly as apply_effects_flag",
            "Fam rule 0006 / GA_FamSkillEffect_Astakila halving link to MultiplyAlco has no static link",
            "No live runtime breakpoint performed; all findings static exe/cooked data",
        ],
        "summary": {
            "signatures": len(SIGNATURES),
            "vtable_slots": len(VTABLE_SLOTS),
            "instruction_checks": len(INSTRUCTION_CHECKS),
            "model_vectors": len(vectors),
            "model_vectors_passed": sum(1 for v in vectors if v["ok"]),
            "static_ok": static_ok,
        },
    }
    # Normalize tuples to lists so the in-memory structure equals the JSON file.
    return json.loads(json.dumps(evidence, ensure_ascii=False))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", type=Path, help="path to original shipping exe for binary verification")
    ap.add_argument("--emit", action="store_true", help="write analysis/gameplay/p15_agent32_evidence.json")
    ap.add_argument("--check", action="store_true", help="compare rebuilt evidence with committed JSON")
    args = ap.parse_args(argv)

    evidence = build_evidence()
    ok = evidence["summary"]["static_ok"]
    print(f"p15_agent32 model vectors: {evidence['summary']['model_vectors_passed']}/{evidence['summary']['model_vectors']} PASS")
    if not ok:
        for v in evidence["model_vectors"]:
            if not v["ok"]:
                print(f"  FAIL {v['id']}: expected {v['expected']!r} actual {v['actual']!r}")
    if args.check:
        if not EVIDENCE_PATH.exists():
            print(f"CHECK FAIL: missing {EVIDENCE_PATH}")
            ok = False
        else:
            committed = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
            if committed != evidence:
                print("CHECK FAIL: committed evidence differs from rebuilt evidence")
                ok = False
            else:
                print(f"CHECK PASS: {EVIDENCE_PATH.relative_to(ROOT)} matches ({len(evidence['model_vectors'])} vectors, "
                      f"{len(evidence['signatures'])} signatures, {len(evidence['instruction_checks'])} instruction checks)")
    if args.emit:
        EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
        EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"WROTE {EVIDENCE_PATH.relative_to(ROOT)} ({EVIDENCE_PATH.stat().st_size} bytes)")
    if args.exe:
        if not args.exe.exists():
            print(f"ERROR: exe not found: {args.exe}", file=sys.stderr)
            return 2
        exe_ok, info = verify_with_exe(args.exe)
        print(
            "EXE verification: "
            f"sha256={'PASS' if info['sha256'] == EXE_SHA256 else 'FAIL'} size={'PASS' if info['size'] == EXE_SIZE else 'FAIL'} "
            f"signatures={info['signature_pass']}/{info['signature_total']} "
            f"vtables={info['vtable_pass']}/{info['vtable_total']} "
            f"instructions={info['instruction_pass']}/{info['instruction_total']}"
        )
        for failure in info["failures"][:20]:
            print("  FAIL", json.dumps(failure, ensure_ascii=False))
        ok = ok and exe_ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
