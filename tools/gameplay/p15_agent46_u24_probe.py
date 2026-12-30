#!/usr/bin/env python3
"""Helper agent-46 probe for p15 residual unit U24 (BCS_FamSkillAbility_LockRandomTrickType).

Read-only w.r.t. owner files. Re-derives the committed evidence artifact
``analysis/gameplay/p15_agent46_u24.json`` from the shipping-exe disassembly facts
(recorded as VA/16-byte signatures + exact pseudocode) and from committed cooked
data (DA_FamSkillItem_0012, localization, class hierarchy, reflection tokens).

Usage (from repository root):
  python tools/gameplay/p15_agent46_u24_probe.py
  python tools/gameplay/p15_agent46_u24_probe.py --check
  python tools/gameplay/p15_agent46_u24_probe.py --write
  python tools/gameplay/p15_agent46_u24_probe.py --exe <path-to-shipping-exe>

Default validates the committed artifact and prints a summary (never writes).
``--write`` regenerates the artifact; ``--check`` byte-compares it; ``--exe``
also checks the original exe sha256/size and every 16-byte function signature
through a pure-Python PE VA->raw mapping (the exe is never copied into the repo).

No original game files, binaries, media or dumps are read into the repository.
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

SCHEMA = "dgps4.rev.p15_agent46_u24/1"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
EXE_IMAGE_BASE = 0x140000000

FAM_SKILLS_PATH = ROOT / "analysis" / "gameplay" / "extracted" / "data" / "fam_skills.json"
FAM_LOC_PATH = ROOT / "analysis" / "gameplay" / "extracted" / "text" / "DA_LocalizeTextData_FamRule.json"
CLASSES_PATH = ROOT / "analysis" / "gameplay" / "classes.json"
B20_PATH = ROOT / "analysis" / "gameplay" / "b20_token_evidence.json"
B18_PATH = ROOT / "analysis" / "gameplay" / "boot_b18_state_probe.json"
SIGNATURES_PATH = TOOLS / "bar_rules_signatures.py"
OUT_PATH = ROOT / "analysis" / "gameplay" / "p15_agent46_u24.json"

CHANGE_EVENT_NAME = "HandleCurrentSkillItemsChanged"

# 16-byte raw signatures at function entry from the shipping exe (base 0x140000000).
# ``--exe`` re-verifies every row against the original binary at the mapped raw offset.
FUNCTIONS = [
    {
        "va": "0x144dd2990",
        "role": "BCS_FamSkillAbility_LockRandomTrickType constructor",
        "signature16": "48895c2408574883ec20488bd9e8fe87",
        "notes": "Calls base ctor 0x144d3b1a0; writes primary vtable 0x1478c9a90 at [this] and "
                 "secondary vtable 0x1478c9f48 at [this+0x28]; zeroes +0x4e8/+0x4f0/+0x4f8 and "
                 "constructs 16-byte TArray at +0x500..+0x50f (0x141178c10); float[+0x510]=0x3eaaaaab "
                 "(1/3f); zeroes +0x518/+0x520..+0x527; int[+0x528]=-1; qword[+0x52c]=0.",
    },
    {
        "va": "0x144cf83a0",
        "role": "HandleCurrentSkillItemsChanged UFunction thunk (reflection table 0x1478c9f98)",
        "signature16": "488b42204533c04885c0410f95c04c03",
        "notes": "Thunk referenced by the class's UFunction metadata block; forwards to impl 0x144dd2a20.",
    },
    {
        "va": "0x144dd2a20",
        "role": "HandleCurrentSkillItemsChanged impl (delegate handler; existing p04 wrapper name LockRandomTrickType)",
        "signature16": "405556488d6c24b14881eca800000048",
        "notes": "Gate 0x1448810c0(this); require int[this+0x528]!=-1; A=resolve([this+0x52c]); "
                 "B=0x144d49b10([vtable+0x170](this)); validate both UObjects; collect unsealed valid "
                 "nonmatching items from 0x144e0a9e0(A); seal them and append to this+0x518 with dedup.",
    },
    {
        "va": "0x144dd2e50",
        "role": "vtable+0x4a0 picker (choose one locked skill id, seal others, bind delegate)",
        "signature16": "4055535641564157488d6c24c94881ec",
        "notes": "Clears this+0x518 and sets this+0x528=-1; unsubscribes 0x144dd39c0; resolves B and A; "
                 "computes preferred id from +0x4e8 path; filters current items; eligibility filter "
                 "0x144ded680; unique-id random pick with optional reroll using float[+0x510]; binds "
                 "delegate on A+0x178; sets this+0x52c=A; seals and appends non-selected filtered items.",
    },
    {
        "va": "0x144dd3800",
        "role": "vtable+0x4b0 clear/unseal lock state",
        "signature16": "4053574883ec480fb6da488bf9e8ae01",
        "notes": "Unsubscribes own delegate; this+0x528=-1; calls no-op 0x144479830; resolves B; resolves "
                 "this+0x518 weak pointers to raw item pointers; SetSkillItemsSealed(B, list, 0); clears array.",
    },
    {
        "va": "0x144dd39c0",
        "role": "unsubscribe own HandleCurrentSkillItemsChanged binding from object at this+0x52c",
        "signature16": "405641564883ec38488bf14881c12c05",
        "notes": "Resolves +0x52c via 0x141504aa0; builds FName from 0x14793b280 "
                 "(\"HandleCurrentSkillItemsChanged\"); scans +0x178 16-byte array entries matching name "
                 "and resolving (0x141504cc0) to this; removes entries via 0x1467d653b; clears +0x52c.",
    },
    {
        "va": "0x144c97f10",
        "role": "bind FScriptDelegate helper for A+0x178",
        "signature16": "48895c24184889742420574883ec400f",
        "notes": "Builds FScriptDelegate{weak(this), FName}; adds/dedups (0x14148dbe0) into 16-byte-element "
                 "multicast delegate TArray at A+0x178; notifies delegate via 0x141486b20.",
    },
    {
        "va": "0x14487fe90",
        "role": "vtable+0x170 forwarding accessor on ability",
        "signature16": "8b4108a810740333c0c3488b4920488b",
        "notes": "If byte[rcx+8]&0x10 return 0; else follow [rcx+0x20], load its vtable and tail-jump "
                 "[vtable+0x170]. Used by handler/clear and picker before 0x144d49b10.",
    },
    {
        "va": "0x144d49b10",
        "role": "resolve/cast accessor result to state object B",
        "signature16": "48895c2408574883ec20488bf933c9e8",
        "notes": "Called on non-null result of ability vtable+0x170; returns B passed as rcx to "
                 "CanUseTrick 0x144ded680 and SetSkillItemsSealed 0x144df74b0.",
    },
    {
        "va": "0x144cfba40",
        "role": "helper used during A resolution (and UObject/class comparison)",
        "signature16": "4c8bdc4883ec7884c90f85a700000048",
        "notes": "Called with ecx=0 around B+0x228+0x100; result compared via [obj+0x30]/[obj+0x38] "
                 "against second call result before 0x142f072e0.",
    },
    {
        "va": "0x142f072e0",
        "role": "resolve progress object A from [B+0x228]+0x100 and checked object",
        "signature16": "48895c2408574883ec20488bda488bf9",
        "notes": "Returns A stored at [rbp+0x17]; A is later validated as UObject and read at "
                 "+0x300/+0x308 (items), +0x178 (delegate).",
    },
    {
        "va": "0x1448810c0",
        "role": "U24 gate helper called at start of handler 0x144dd2a20",
        "signature16": "833d91972604000fb681cf0000007504",
        "notes": "See exact decompiled branch logic in gate_0x1448810c0. Shared helper (also called by "
                 "slot 0x440 target 0x144d3ee90 via 0x144881160); exact schema name unresolved.",
    },
    {
        "va": "0x144dd00d0",
        "role": "skill-item predicate (called by filter helper, picker, handler and 8 other sites)",
        "signature16": "8b81b00000004c8bc13b81dc0000000f",
        "notes": "See exact decompiled branch logic in predicate_0x144dd00d0. Schema name unresolved.",
    },
    {
        "va": "0x144e0a9e0",
        "role": "current skill item filter helper (A -> TArray<item*>)",
        "signature16": "488974241848897c242041564883ec30",
        "notes": "Clears out array; walks A+0x300 data / A+0x308 count; keeps non-null items with "
                 "byte[item+0xa1]!=0 and 0x144dd00d0(item)==true; returns out (rax=rsi).",
    },
    {
        "va": "0x144ded680",
        "role": "CanUseTrick impl (existing U19; picker eligibility filter)",
        "signature16": "40555641564883ec50488b057017a003",
        "notes": "Existing recovered U19 function; called with rcx=B, rdx=item, r8=&status byte in picker; "
                 "picker only tests al (true = allowed).",
    },
    {
        "va": "0x144df74b0",
        "role": "SetSkillItemsSealed impl (existing U19; seal/unseal raw item list)",
        "signature16": "4c8bdc49894b0855564154498d6ba148",
        "notes": "Walks raw item pointers; skips null; if byte[item+0x130]==sealByte skip; sets "
                 "byte[item+0x130]=sealByte; changed count>0 calls 0x142302eb0(B+0x468, ...). "
                 "Wrapper 0x144d295e0. Debug label for +0x130: UTF-16 \"\\u5c01\\u5370\" (sealed) vs "
                 "\"\\u4f7f\\u7528\\u53ef\\u80fd\" (usable) at 0x14793b2a0 / 0x14793b2a8.",
    },
    {
        "va": "0x144d3ee90",
        "role": "vtable+0x440 fallback target invoked by picker when B/A/skill list invalid/empty",
        "signature16": "48895c241048896c2418488974242041",
        "notes": "Calls 0x144881160(this, edx, r8); checks this+0x38c / +0x4e2 / +0x4e0 / +0x4b8 / "
                 "+0x4c8 / +0x328 and calls 0x144d3c130. Exact method name unresolved.",
    },
    {
        "va": "0x144479830",
        "role": "vtable+0x4a8 target (called by clear 0x144dd3800)",
        "signature16": "c20000cccccccccccccccccccccccccc",
        "notes": "Immediate ret 0; takes rcx=this, edx=bl (ignored); no observable effect.",
    },
    {
        "va": "0x144b0b300",
        "role": "FWeakObjectPtr equality helper (handler dedup in +0x518)",
        "signature16": "40534883ec208b02488bda390175088b",
        "notes": "Called with rcx=&existing weakptr, rdx=&new weakptr; returns true when equal. "
                 "Handler appends only when scan finds no match.",
    },
    {
        "va": "0x141504aa0",
        "role": "FWeakObjectPtr resolve/get helper",
        "signature16": "448b49044585c974488b0185c078423b",
        "notes": "Used on this+0x52c and each 8-byte weakptr element in this+0x518.",
    },
    {
        "va": "0x141502df0",
        "role": "FWeakObjectPtr assign helper",
        "signature16": "40534883ec20488b12488bd94885d274",
        "notes": "Used to write this+0x52c and each weak pointer appended to this+0x518.",
    },
    {
        "va": "0x141304350",
        "role": "FName construction helper from ASCII string literal",
        "signature16": "48895c2410574883ec30488954242048",
        "notes": "Called with rdx=0x14793b280 \"HandleCurrentSkillItemsChanged\" before bind/unsubscribe.",
    },
    {
        "va": "0x141ea8830",
        "role": "random integer in inclusive range [min,max] used for pick and reroll",
        "signature16": "48895c24084889742410574883ec208b",
        "notes": "Called twice as 0x141ea8830(0, count-1) in picker.",
    },
    {
        "va": "0x144881130",
        "role": "gate neighbor helper (shared object state query)",
        "signature16": "833d2197260400740b80b9cf00000000",
        "notes": "Returns byte[this+0x38b]; returns 1 if global[0x148aea858]!=0 and byte[this+0xcf]==0; "
                 "exact name unresolved.",
    },
    {
        "va": "0x144881150",
        "role": "gate neighbor helper (shared object state query)",
        "signature16": "0fb68114040000c3cccccccccccccccc",
        "notes": "Returns byte[this+0x414]; exact name unresolved.",
    },
    {
        "va": "0x144881160",
        "role": "gate neighbor helper called by slot 0x440 target",
        "signature16": "48895c2408574883ec2080b988030000",
        "notes": "Checks +0x388/+0x389, global 0x148aea858, +0xcf, then weakptr r8+0x20 -> 0x141504aa0 -> "
                 "0x1448d95a0/0x1448e4e70; else calls gate 0x1448810c0.",
    },
    {
        "va": "0x144d3c130",
        "role": "helper called by slot 0x440 target 0x144d3ee90",
        "signature16": "4c8bdc49895b10555657415641574883",
        "notes": "Reached only from the picker fallback path via 0x144d3ee90; exact method name unresolved.",
    },
]

# Fields belonging to the ability instance (this), NOT to the state object B (owner's "MS").
ABILITY_FIELDS = {
    "this+0x4e8": {
        "size": 8,
        "ctor": "0",
        "role": "preferred/forced skill id source: if qword[this+0x4f0]==0, preferred base is "
                "0x144e03a70()+0x1d0 else &this+0x4e8; then 0x1414ae5b0(base) -> object; compare via "
                "0x144cff420 and [obj+0x10] against table [obj+0x30]/[obj+0x38]; read int[obj+0x34] "
                "as preferred skill id. Exact field type/name unresolved.",
        "confidence": "high for instruction flow; low for schema name",
    },
    "this+0x4f0": {
        "size": 8,
        "ctor": "0",
        "role": "tested for null in preferred-id path above; exact type/name unresolved.",
        "confidence": "high for use; low for name",
    },
    "this+0x4f8": {
        "size": 8,
        "ctor": "0",
        "role": "zeroed by ctor; not touched by U24 picker/handler/clear bodies (residual).",
        "confidence": "observed ctor zero",
    },
    "this+0x500..0x50f": {
        "size": 16,
        "ctor": "TArray ctor 0x141178c10 on &this+0x500",
        "role": "16-byte TArray (data,count,cap); not touched by U24 picker/handler/clear bodies.",
        "confidence": "observed ctor",
    },
    "this+0x510": {
        "size": 4,
        "type": "float32",
        "ctor": "0x3eaaaaab (0.3333333432674408f = 1/3f)",
        "role": "preferred-id reroll probability used by picker: prob>=1.0 always rerolls; prob<=0.0 "
                "never; otherwise reroll iff ((rng_u32 & 0x7fff) * (1/32768.0f)) < prob.",
        "confidence": "high",
    },
    "this+0x518": {
        "size": 8,
        "type": "TArray<FWeakObjectPtr> data pointer",
        "ctor": "0",
        "role": "parallel to +0x520 count / +0x524 capacity; holds weak pointers to skill items sealed "
                "by this ability (picker appends non-selected filtered items without dedup; handler "
                "appends newly sealed nonmatching items with weakptr dedup 0x144b0b300; clear resolves "
                "them and unseals). Matching/locked skill id is NOT appended.",
        "confidence": "high",
    },
    "this+0x520": {
        "size": 4,
        "type": "int32 count of +0x518 TArray",
        "ctor": "0 (written as qword zero with +0x524)",
        "role": "array count; capacity at +0x524 (TArray growth helper 0x14113f360 align 0x408).",
        "confidence": "high",
    },
    "this+0x528": {
        "size": 4,
        "type": "int32 selected/locked skill id",
        "ctor": "-1",
        "role": "picker writes unique_ids[pick]; handler returns early if -1 and skips items whose "
                "+0x34 equals it; clear sets -1.",
        "confidence": "high",
    },
    "this+0x52c": {
        "size": 8,
        "type": "FWeakObjectPtr to object A",
        "ctor": "0",
        "role": "typed state/progress object A whose +0x178 delegate receives "
                "HandleCurrentSkillItemsChanged. Assigned by picker via 0x141502df0 after binding; "
                "resolved by handler/clear/unsubscribe via 0x141504aa0; cleared by unsubscribe. "
                "Never stores the selected item pointer.",
        "confidence": "high",
    },
    "this+0xcf": {
        "size": 1,
        "type": "uint8 (inherited shared object field)",
        "role": "gate 0x1448810c0 branch selector (0/1 -> stored flag this+0x388; otherwise UObject validity).",
        "confidence": "high for branch behavior; name unresolved",
    },
    "this+0x388": {
        "size": 1,
        "type": "uint8 (inherited shared object field)",
        "role": "gate 0x1448810c0 stored boolean result when global==0&&cf==0 or cf==1.",
        "confidence": "high for behavior; name unresolved",
    },
    "this+0xd4..0xe4": {
        "size": 20,
        "role": "copied by picker fallback calls and forwarded as r9 argument to slot 0x440 target.",
        "confidence": "observed",
    },
    "this+0x328": {
        "size": 8,
        "role": "r8 argument forwarded by picker fallback call to slot 0x440 target.",
        "confidence": "observed",
    },
    "this+0x330": {
        "size": 4,
        "role": "edx argument forwarded by picker fallback call to slot 0x440 target.",
        "confidence": "observed",
    },
}

PICKER_STEPS = [
    "0x144dd2e50 entry (slot vtable+0x4a0). Set local preferred_id [rbp+0x77]=-1. Clear own +0x518 "
    "array count and set own +0x528=-1.",
    "Call 0x144dd39c0(this): resolve +0x52c -> A; if non-null remove entries from A+0x178 whose name "
    "is HandleCurrentSkillItemsChanged and whose delegate object resolves to this; clear +0x52c.",
    "B = 0x144d49b10([vtable+0x170](this)); if accessor or 0x144d49b10 returns null -> fallback slot "
    "0x440. Validate B UObject (+0xc index into GUObjectArray 0x14891bb00/0x14891bb08, flags mask "
    "0x10200000 must be clear) -> else fallback.",
    "Require [B+0x228]!=0. A = 0x142f072e0([B+0x228]+0x100, checked object via 0x144cfba40); validate "
    "A UObject similarly -> else fallback.",
    "Preferred id: base = &this+0x4e8 if [this+0x4f0]!=0 else 0x144e03a70()+0x1d0; rbx=0x1414ae5b0(base) "
    "(with 0x1414d5a90 fallback + retry); if match with 0x144cff420()'s table entry then [rbx+0x34] -> "
    "preferred_id. Otherwise stays -1.",
    "raw = 0x144e0a9e0(A): non-null entries of A+0x300/+0x308 with byte[+0xa1]!=0 and 0x144dd00d0(item). "
    "If raw count==0 -> fallback slot 0x440.",
    "Stable-compact raw keeping items with byte[+0x130]==0 (not sealed) and 0x144dd00d0(item)!=0 -> "
    "filtered. If filtered count==0 -> fallback slot 0x440.",
    "elig = [item in filtered where 0x144ded680(B, item, &status)==true]. choices = elig if nonempty else "
    "filtered.",
    "Dedup choices by dword[item+0x34] keeping first occurrence -> parallel arrays unique_ids (TArray<int32>) "
    "and unique_items (TArray<item*>).",
    "pick = 0x141ea8830(0, unique_ids.count-1) (inclusive). If preferred_id!=-1 and unique_ids[pick]==preferred_id: "
    "prob=float[this+0x510]; if prob>=1.0 reroll; elif prob<=0.0 keep; else draw r=(call [0x1468f2e28] & 0x7fff) * "
    "float[0x146952cb4=1/32768]; reroll iff r<prob; reroll sets pick=0x141ea8830(0, unique_ids.count-1).",
    "Set this+0x528 = unique_ids[pick]; selected_item = unique_items[pick]. Build debug string for selected item.",
    "Build others = [item in filtered where dword[item+0x34] != this+0x528]. IMPORTANT: built from filtered, "
    "not from choices, so items failing CanUseTrick are still in others and get sealed/locked.",
    "Bind delegate: FName(0x14793b280 \"HandleCurrentSkillItemsChanged\") via 0x141304350; "
    "0x144c97f10(A+0x178, this, name); assign this+0x52c = weak(A) via 0x141502df0.",
    "If others nonempty: 0x144df74b0(B, &others, 1) then for each item append weak(item) to this+0x518 with "
    "NO dedup (plain TArray append via 0x141502df0 + 0x14113f360). Free temps and return.",
    "Fallback (all four paths): call [vtable+0x440](this, edx=[this+0x330], r8=[this+0x328], r9=&copy of "
    "this+0xd4..+0xe4 (20 bytes), stack byte 1, stack byte 0), then clean up and return.",
]

HANDLER_STEPS = [
    "0x144dd2a20 entry (UFunction HandleCurrentSkillItemsChanged; thunk 0x144cf83a0; metadata 0x1478c9f98).",
    "If 0x1448810c0(this)==false -> return. If dword[this+0x528]==-1 -> return.",
    "A = 0x141504aa0(&this+0x52c) (weak resolve). B = 0x144d49b10([vtable+0x170](this)) (null-safe). "
    "If A or B null or fails UObject validity (flags mask 0x10200000) -> return.",
    "raw = 0x144e0a9e0(A) (non-null A+0x300/+0x308 entries, byte[+0xa1]!=0, 0x144dd00d0 true).",
    "temp = [item in raw where item non-null, byte[item+0x130]==0, 0x144dd00d0(item) true, and "
    "dword[item+0x34] != dword[this+0x528]]. Matching/locked items are skipped and left unsealed; "
    "they are NOT added to this+0x518.",
    "If temp nonempty: 0x144df74b0(B, &temp, 1) seals every temp item (sets byte[+0x130]=1).",
    "For each item in temp: build weak(item) via 0x141502df0; scan this+0x518 existing weakptr elements "
    "with 0x144b0b300(equal); append only if not already present (dedup).",
    "Debug-only tail: iterates A+0x300 items, calls 0x144dd00d0, builds FString via 0x1411756b0 / "
    "0x141161ee0 with ',' and \"%d:%s\" and sealed/usable labels (\\u5c01\\u5370 / \\u4f7f\\u7528\\u53ef\\u80fd); "
    "frees temps; no gameplay state change.",
]

CLEAR_STEPS = [
    "0x144dd3800 entry (slot vtable+0x4b0; edx boolean forwarded only to no-op).",
    "Call 0x144dd39c0(this) (unsubscribe delegate from +0x52c target A and clear +0x52c).",
    "Set dword[this+0x528] = -1. Call 0x144479830(this, dl) (immediate ret 0, no effect).",
    "B = 0x144d49b10([vtable+0x170](this)); validate B; if invalid return.",
    "Copy each +0x518 weakptr through 0x141504aa0; skip unresolved nulls -> raw pointer temp list.",
    "0x144df74b0(B, &temp, 0) unseals every resolved item (byte[+0x130]=0).",
    "Clear +0x518 array count to 0 and free backing storage; free temp; return.",
]

GATE_PSEUDOCODE = [
    "bool gate_0x1448810c0(this):",
    "  global = dword[0x148aea858]; cf = byte[this+0xcf]",
    "  if global == 0 and cf == 0: return byte[this+0x388] != 0",
    "  if cf == 1: return byte[this+0x388] != 0",
    "  return isValidUObject(this)  # index [this+0xc] into GUObjectArray [0x14891bb00]/[0x14891bb08]; true iff (flags & 0x10200000) == 0",
]

PREDICATE_PSEUDOCODE = [
    "bool predicate_0x144dd00d0(item):",
    "  if dword[item+0xb0] == dword[item+0xdc]: return false",
    "  entries = qword[item+0xa8]; stride = 0xa8; key_base = qword[item+0xe8] ? qword[item+0xe8] : (item+0xe0)",
    "  start1 = dword[key_base]",
    "  if start1 != -1:",
    "    idx = start1",
    "    while idx != -1:",
    "      entry = entries + idx*0xa8",
    "      if byte[entry] == 0: return true",
    "      idx = dword[entry+0xa0]",
    "  start2 = dword[key_base + ((dword[item+0xf0]-1) & 1)*4]",
    "  if start2 == -1: return false",
    "  idx = start2",
    "  while idx != -1:",
    "    entry = entries + idx*0xa8",
    "    if byte[entry] == 1: return true",
    "    idx = dword[entry+0xa0]",
    "  return false",
]

PREDICATE_CALL_SITES = [
    "0x144d2306e",
    "0x144dd2b76",
    "0x144dd2d6b",
    "0x144dd310e",
    "0x144dd3142",
    "0x144dd625f",
    "0x144dd62a2",
    "0x144e08396",
    "0x144e085ec",
    "0x144e087c4",
    "0x144e0aa67",
]

RESOLVED = [
    "BCS_FamSkillAbility_LockRandomTrickType ctor initializes +0x510=1/3f, +0x528=-1, +0x52c=0, "
    "+0x518/+0x520 TArray, and zeroes +0x4e8/+0x4f0/+0x4f8/+0x500 TArray.",
    "All +0x4e8..+0x52c fields used by 0x144dd2a20/0x144dd2e50/0x144dd3800 belong to the ability "
    "instance (this), not to state object B / owner's MS.",
    "Picker 0x144dd2e50 (vtable+0x4a0) clears +0x518/+0x528, unsubscribes old binding, resolves B and A, "
    "filters A's current skill items, applies CanUseTrick 0x144ded680 eligibility (fallback to filtered "
    "when none eligible), dedups by +0x34, randomly selects one skill id, rerolls with probability "
    "float[+0x510] when the preferred id (+0x4e8 path) was picked, stores id in +0x528, binds "
    "HandleCurrentSkillItemsChanged on A+0x178, stores A in +0x52c, seals non-selected filtered items "
    "via 0x144df74b0(B, others, 1), and appends them to +0x518 with no dedup.",
    "Handler 0x144dd2a20 (UFunction HandleCurrentSkillItemsChanged, thunk 0x144cf83a0) requires gate "
    "0x1448810c0(this) and +0x528!=-1, seals only unsealed valid nonmatching items from 0x144e0a9e0(A), "
    "appends only those to +0x518 with weakptr dedup 0x144b0b300, and never appends the matching id. "
    "Old p04 claim that matching entries are appended is wrong.",
    "Clear/unseal 0x144dd3800 (vtable+0x4b0) unsubscribes, resets +0x528=-1, resolves +0x518 weakptrs, "
    "calls SetSkillItemsSealed(B, resolved, 0), and frees +0x518.",
    "Unsubscribe 0x144dd39c0 removes A+0x178 entries named HandleCurrentSkillItemsChanged whose delegate "
    "resolves to this, then clears +0x52c.",
    "Gate 0x1448810c0 exact branch behavior recovered (global 0x148aea858, +0xcf, +0x388, UObject flags).",
    "Predicate 0x144dd00d0 exact two-linked-list traversal recovered (+0xb0==+0xdc false; byte==0 search "
    "from key[0]; then byte==1 search from key[(+0xf0-1)&1]; entries stride 0xa8 next at +0xa0).",
    "DA_FamSkillItem_0012 (SkillItemID 12, EBCS_FamTrickCategory::Card) activates "
    "BCS_SkillEffect_ActivateDirectorAbility_Fam with FamAbilityClass "
    "/Script/Bacchus.BCS_FamSkillAbility_LockRandomTrickType; localization SYS_01RUL_12_00/01 read "
    "\"Limit\" / \"You will only be able to use one random type of Drunken Deception card this turn.\"",
]

UNRESOLVED = [
    "Schema/UPROPERTY names and high-level meaning of gate 0x1448810c0 (shared helper; test sites in 86 "
    "functions; neighbors 0x144881130/0x144881150/0x144881160); behavior is exact but name is unknown.",
    "Schema/UPROPERTY name and gameplay role of predicate 0x144dd00d0; it traverses two linked lists in "
    "item+0xa8 entries (stride 0xa8 next at +0xa0) looking for entry byte 0 / byte 1. Exact field names "
    "(+0xa1, +0xb0, +0xdc, +0xe0/+0xe8/+0xf0, +0x130) not mapped to UPROPERTY names except +0x130 "
    "sealed confirmed by U19 owner and debug label \"\\u5c01\\u5370\".",
    "Exact UCLASS names of A (weakptr at ability+0x52c, +0x178 delegate, +0x300/+0x308 skill list) and B "
    "(rcx to CanUseTrick/SetSkillItemsSealed, reached from ability vtable+0x170 -> 0x14487fe90 -> 0x144d49b10). "
    "HYPOTHESIS only: A ~ BCS_PlayerProgressSubsystem (reflected OnCurrentSkillItemsChanged delegate and "
    "CurrentSkillItems array), B ~ owner's MS state object (likely BCS_MainGameSubsystem). Not proven by "
    "static name xref.",
    "Exact UFUNCTION names for vtable slot +0x4a0 (picker 0x144dd2e50), +0x4b0 (clear 0x144dd3800), "
    "+0x440 (fallback 0x144d3ee90), and +0x4a8 (ret 0 0x144479830); class metadata block has "
    "HandleCurrentSkillItemsChanged at 0x1478b2400 / thunk 0x144cf83a0 / 0x1478c9f98.",
    "Preferred-id source through ability+0x4e8/+0x4f0 -> 0x144e03a70()+0x1d0 -> 0x1414ae5b0 / "
    "0x144cff420 -> [obj+0x34] is not resolved to a schema field name.",
    "Runtime confirmation on original game (breakpoints on 0x144dd2e50 / 0x144dd2a20 / 0x144dd3800 / "
    "0x1448810c0 / 0x144dd00d0 and watching ability+0x518/+0x528/+0x52c) has not been captured.",
]

NEXT_PROBES = [
    "Dump UFunction/UPROPERTY metadata for BCS_FamSkillAbility_LockRandomTrickType and parent "
    "BCS_FamSkillGameplayAbility (usmap already exposes class registration at 0x144cec960); map "
    "slot +0x4a0/+0x440/+0x4b0/+0x4a8 to function names.",
    "Trace callers of vtable slot +0x4a0 and +0x4b0 (or wrapper 0x144cf83a0 registration) to confirm which "
    "game phase calls picker vs handler vs clear.",
    "Recover names/owners of gate 0x1448810c0 and predicate 0x144dd00d0 from runtime breakpoints or "
    "caller class metadata; current evidence gives exact behavior only.",
    "Verify A/B class identity by following 0x144d49b10 and 0x142f072e0 in a live/emulated trace or by "
    "matching returned class pointers to usmap class slots (BCS_PlayerProgressSubsystem / BCS_MainGameSubsystem).",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dumps_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=False) + "\n"


def _find_key(obj, key: str):
    if isinstance(obj, dict):
        if obj.get("name") == key:
            return obj
        for value in obj.values():
            found = _find_key(value, key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for value in obj:
            found = _find_key(value, key)
            if found is not None:
                return found
    return None


def derive_crosschecks() -> dict:
    fam = load_json(FAM_SKILLS_PATH)
    loc = load_json(FAM_LOC_PATH)
    classes = load_json(CLASSES_PATH)
    b20 = load_json(B20_PATH)
    b18 = load_json(B18_PATH)

    asset = next(a for a in fam["assets"] if a.get("name") == "DA_FamSkillItem_0012")
    props = asset["properties"]
    active = None
    for entry in props["SkillDataMap"]:
        if entry.get("Key") == "EBCS_SkillType::ActiveSkill":
            active = entry["Value"]
            break
    assert active is not None
    rank0 = active["RankDataMap"][0]["Value"]
    effect_ref = rank0["SkillEffects"][0]["$ref"]
    effect_key = effect_ref.rsplit("/", 1)[-1]
    effect = asset["objects"][effect_key]
    ability_name = effect["properties"]["FamAbilityClass"]["name"]

    loc_by_key = {e["key"]: e["texts"] for e in loc["entries"]}
    loc_12_00 = loc_by_key["SYS_01RUL_12_00"]
    loc_12_01 = loc_by_key["SYS_01RUL_12_01"]

    cls = _find_key(classes, ability_name)
    assert cls is not None
    chain = list(cls.get("inheritance_chain", []))

    prog_props = b20["native_reflection"]["related_classes"]["BCS_PlayerProgressSubsystem"]
    prog_names = [p["name"] for p in prog_props]
    msm_props = b20["native_reflection"]["related_classes"]["BCS_MainGameSubsystem"]
    msm_names = [p["name"] for p in msm_props]
    b18_prop_entries = b18["mappings"]["BCS_PlayerProgressSubsystem"]["properties"]

    return {
        "source_files": {
            "fam_skills": {
                "path": "analysis/gameplay/extracted/data/fam_skills.json",
                "sha256": sha256_file(FAM_SKILLS_PATH),
            },
            "fam_localization": {
                "path": "analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json",
                "sha256": sha256_file(FAM_LOC_PATH),
            },
            "classes": {
                "path": "analysis/gameplay/classes.json",
                "sha256": sha256_file(CLASSES_PATH),
            },
            "b20_token_evidence": {
                "path": "analysis/gameplay/b20_token_evidence.json",
                "sha256": sha256_file(B20_PATH),
            },
            "boot_b18_state_probe": {
                "path": "analysis/gameplay/boot_b18_state_probe.json",
                "sha256": sha256_file(B18_PATH),
            },
            "bar_rules_signatures": {
                "path": "tools/gameplay/bar_rules_signatures.py",
                "sha256": sha256_file(SIGNATURES_PATH),
            },
        },
        "fam_skill_item": {
            "asset": asset["asset"],
            "class": asset["className"],
            "name": asset["name"],
            "SkillItemID": props.get("SkillItemID"),
            "CutInCategory": props.get("CutInCategory"),
            "ItemName_key": props.get("ItemName", {}).get("key"),
            "SkillType": active.get("SkillType"),
            "rank0_effect_class": effect["className"],
            "rank0_effect_object": effect["name"],
            "FamAbilityClass": ability_name,
            "FamAbilityClass_nativeModule": effect["properties"]["FamAbilityClass"].get("nativeModule"),
            "effect_magnitude_present": "EventMagnitude" in effect["properties"],
        },
        "localization": {
            "SYS_01RUL_12_00_en": loc_12_00.get("en"),
            "SYS_01RUL_12_01_en": loc_12_01.get("en"),
            "language_count": len(loc.get("languages", [])),
        },
        "ability_class": {
            "name": ability_name,
            "parent": cls.get("parent"),
            "inheritance_chain": chain,
            "registration_func_va": cls.get("reflection", {}).get("registration_func_va"),
            "class_slot_va": cls.get("reflection", {}).get("class_slot_va"),
        },
        "reflection_tokens": {
            "BCS_PlayerProgressSubsystem_property_count": len(prog_names),
            "OnCurrentSkillItemsChanged": "OnCurrentSkillItemsChanged" in prog_names,
            "OnCurrentSkillItemsChanged_type": next(
                (p["type"] for p in prog_props if p["name"] == "OnCurrentSkillItemsChanged"), None
            ),
            "OnCurrentSkillItemsRearranged": "OnCurrentSkillItemsRearranged" in prog_names,
            "CurrentSkillItems_type": next(
                (p["type"] for p in prog_props if p["name"] == "CurrentSkillItems"), None
            ),
            "b18_mapping_has_OnCurrentSkillItemsChanged": any(
                "OnCurrentSkillItemsChanged" in s for s in b18_prop_entries
            ),
            "BCS_MainGameSubsystem_property_count": len(msm_names),
            "BCS_MainGameSubsystem_TrickUseRestriction": "TrickUseRestriction" in msm_names,
            "BCS_MainGameSubsystem_OnTrickUseConditionChanged": "OnTrickUseConditionChanged" in msm_names,
        },
        "metadata_strings": {
            "HandleCurrentSkillItemsChanged_ascii_va": "0x14793b280",
            "HandleCurrentSkillItemsChanged_ascii": CHANGE_EVENT_NAME,
            "sealed_label_utf16_va": "0x14793b2a0",
            "sealed_label_utf16": "\u5c01\u5370",
            "usable_label_utf16_va": "0x14793b2a8",
            "usable_label_utf16": "\u4f7f\u7528\u53ef\u80fd",
            "primary_vtable": "0x1478c9a90",
            "secondary_vtable_at_this_plus_0x28": "0x1478c9f48",
            "uobject_metadata_block_0x1478c9f90": {
                "0x1478c9f90": "ptr to ASCII \"HandleCurrentSkillItemsChanged\" at 0x1478b2400",
                "0x1478c9f98": "UFunction thunk 0x144cf83a0",
                "0x1478c9fa0": "UTF-16 class name BCS_FamSkillAbility_LockRandomTrickType",
                "0x1478c9ff0": "UTF-16 BCS_FamSkillAbility_ModifyDrinkDraw",
                "0x1478ca038": "0x144cf4690",
            },
            "vtable_slots": {
                "0x170": "0x14487fe90",
                "0x440": "0x144d3ee90",
                "0x488": "0x144d3c720",
                "0x490": "0x144d3cc10",
                "0x498": "0x144d3c2d0",
                "0x4a0": "0x144dd2e50 (U24 picker)",
                "0x4a8": "0x144479830 (ret 0)",
                "0x4b0": "0x144dd3800 (U24 clear/unseal)",
            },
        },
    }


# ---------------------------------------------------------------------------
# Reference model derived from the disassembly (used by tests/self-traces only).
# It intentionally mirrors observed instruction-level behavior, including the
# subtle points: fields live on the ability, picker "others" comes from the
# filtered list (not the CanUseTrick subset), picker appends +0x518 without
# dedup, handler dedups and never appends the locked id, matching item is not
# sealed/appended by either path.
# ---------------------------------------------------------------------------
class SkillItem:
    def __init__(self, oid, skill_id, sealed=0, a1=1, pred=True, can_use=True, name=None):
        self.oid = oid
        self.skill_id = int(skill_id)
        self.sealed = int(sealed)
        self.a1 = int(a1)
        self.pred = bool(pred)
        self.can_use = bool(can_use)
        self.name = name or "item%02d" % oid


class ProgressObject:
    def __init__(self, valid=True):
        self.valid = bool(valid)
        self.items = []
        self.delegates = []  # list of (event_name, ability_object)


class StateObject:
    def __init__(self, valid=True):
        self.valid = bool(valid)


class AbilityObject:
    def __init__(self, gate=True, prob=1.0 / 3.0, preferred_id=-1):
        self.gate = bool(gate)
        self.prob = float(prob)
        self.preferred_id = int(preferred_id)
        self.locked_id = -1
        self.sealed_weak = []  # weakptr list at +0x518 (None entries represent null weak pointers)
        self.bound_state = None  # +0x52c weakptr to A
        self.fallback_calls = []


def gate_0x1448810c0(global_flag, cf, byte_388, valid_uobject):
    global_flag = int(global_flag)
    cf = int(cf)
    if global_flag == 0 and cf == 0:
        return bool(byte_388)
    if cf == 1:
        return bool(byte_388)
    return bool(valid_uobject)


def predicate_0x144dd00d0(item):
    """item: dict with b0, dc, entries[{byte,next}], inline_keys[2], override_keys or None, count."""
    if int(item["b0"]) == int(item["dc"]):
        return False
    entries = item["entries"]
    keys = item["override_keys"] if item.get("override_keys") is not None else item["inline_keys"]

    def walk(start, target):
        idx = int(start)
        while idx != -1:
            entry = entries[idx]
            if int(entry["byte"]) == target:
                return True
            idx = int(entry["next"])
        return False

    start1 = int(keys[0])
    if start1 != -1 and walk(start1, 0):
        return True
    start2 = int(keys[(int(item["count"]) - 1) & 1])
    if start2 == -1:
        return False
    return walk(start2, 1)


def filter_current_items_0x144e0a9e0(progress):
    return [it for it in progress.items if it is not None and it.a1 != 0 and it.pred]


def set_skill_items_sealed_0x144df74b0(state, items, seal_byte):
    changed = 0
    for it in items:
        if it is None:
            continue
        if it.sealed == int(seal_byte):
            continue
        it.sealed = int(seal_byte)
        changed += 1
    return changed


def unsubscribe_0x144dd39c0(ability):
    target = ability.bound_state
    if target is None:
        return False
    before = len(target.delegates)
    target.delegates[:] = [
        entry for entry in target.delegates
        if not (entry[0] == CHANGE_EVENT_NAME and entry[1] is ability)
    ]
    ability.bound_state = None
    return len(target.delegates) != before


def bind_delegate_0x144c97f10(progress, ability):
    key = (CHANGE_EVENT_NAME, ability)
    if not any(e[0] == key[0] and e[1] is key[1] for e in progress.delegates):
        progress.delegates.append(key)


def _fallback_picker(ability):
    ability.fallback_calls.append({"stack_flag_0x20": 1, "stack_flag_0x28": 0})
    return {"fallback": True}


def picker_0x144dd2e50(ability, progress, state, rng_index, rng_u32):
    ability.sealed_weak = []
    ability.locked_id = -1
    unsubscribe_0x144dd39c0(ability)
    if state is None or not state.valid or progress is None or not progress.valid:
        return _fallback_picker(ability)
    raw = filter_current_items_0x144e0a9e0(progress)
    if not raw:
        return _fallback_picker(ability)
    filtered = [it for it in raw if it.sealed == 0 and it.pred]
    if not filtered:
        return _fallback_picker(ability)
    eligible = [it for it in filtered if it.can_use]
    choices = eligible if eligible else filtered
    unique_ids = []
    unique_items = []
    for it in choices:
        if it.skill_id not in unique_ids:
            unique_ids.append(it.skill_id)
            unique_items.append(it)
    pick = int(rng_index(0, len(unique_ids) - 1))
    preferred = int(ability.preferred_id)
    if preferred != -1 and unique_ids[pick] == preferred:
        p = ability.prob
        reroll = False
        if p >= 1.0:
            reroll = True
        elif p > 0.0:
            roll = (int(rng_u32()) & 0x7FFF) * (1.0 / 32768.0)
            reroll = roll < p
        if reroll:
            pick = int(rng_index(0, len(unique_ids) - 1))
    selected_id = unique_ids[pick]
    selected = unique_items[pick]
    ability.locked_id = selected_id
    others = [it for it in filtered if it.skill_id != selected_id]
    bind_delegate_0x144c97f10(progress, ability)
    ability.bound_state = progress
    if others:
        set_skill_items_sealed_0x144df74b0(state, others, 1)
        for it in others:
            ability.sealed_weak.append(it)
    return {"fallback": False, "selected_id": selected_id, "selected_item": selected.oid}


def handler_0x144dd2a20(ability, progress, state):
    if not ability.gate:
        return {"ran": False, "reason": "gate"}
    if ability.locked_id == -1:
        return {"ran": False, "reason": "locked_id_-1"}
    if state is None or not state.valid or progress is None or not progress.valid:
        return {"ran": False, "reason": "invalid_object"}
    raw = filter_current_items_0x144e0a9e0(progress)
    temp = [
        it for it in raw
        if it is not None and it.sealed == 0 and it.pred and it.skill_id != ability.locked_id
    ]
    if temp:
        set_skill_items_sealed_0x144df74b0(state, temp, 1)
    for it in temp:
        if not any(existing is it for existing in ability.sealed_weak):
            ability.sealed_weak.append(it)
    return {"ran": True, "sealed_now": [it.oid for it in temp]}


def clear_0x144dd3800(ability, state):
    unsubscribe_0x144dd39c0(ability)
    ability.locked_id = -1
    if state is None or not state.valid:
        return {"ran": False}
    resolved = [it for it in ability.sealed_weak if it is not None]
    changed = set_skill_items_sealed_0x144df74b0(state, resolved, 0) if resolved else 0
    ability.sealed_weak = []
    return {"ran": True, "unsealed": changed}


def _trace_picker(ability, progress, state, idx_seq, u32_seq, items_spec):
    progress.items = [
        SkillItem(**spec) for spec in items_spec
    ]
    it_idx = iter(idx_seq)
    it_u32 = iter(u32_seq)
    result = picker_0x144dd2e50(
        ability, progress, state, lambda lo, hi: next(it_idx), lambda: next(it_u32)
    )
    oid_by_id = {}
    for it in progress.items:
        oid_by_id.setdefault(it.skill_id, it.oid)
    return {
        "result": result,
        "locked_id": ability.locked_id,
        "sealed_weak_oids": [it.oid if it is not None else None for it in ability.sealed_weak],
        "sealed_flags_after": {
            "item%02d" % spec["oid"]: it.sealed
            for spec, it in zip(items_spec, progress.items)
        },
        "delegate_bound": any(
            e[0] == CHANGE_EVENT_NAME and e[1] is ability for e in progress.delegates
        ),
        "bound_state_is_progress": ability.bound_state is progress,
        "fallback_calls": len(ability.fallback_calls),
    }


def run_reference_traces() -> dict:
    traces = {}

    # T1 picker: CanUseTrick subset only affects which item can be picked, not "others".
    ab = AbilityObject(gate=True, prob=0.5, preferred_id=-1)
    pr = ProgressObject()
    st = StateObject()
    specs = [
        {"oid": 1, "skill_id": 10, "can_use": True},
        {"oid": 2, "skill_id": 20, "can_use": False},
        {"oid": 3, "skill_id": 30, "can_use": True},
        {"oid": 4, "skill_id": 40, "pred": False},
        {"oid": 5, "skill_id": 50, "sealed": 1},
        {"oid": 6, "skill_id": 60, "a1": 0},
    ]
    traces["T1_picker_others_from_filtered_includes_can_use_false_item"] = _trace_picker(
        ab, pr, st, [0], [], specs
    )

    # T2 picker: preferred id picked with prob=1.0 rerolls to second index.
    ab2 = AbilityObject(gate=True, prob=1.0, preferred_id=5)
    pr2 = ProgressObject()
    st2 = StateObject()
    specs2 = [
        {"oid": 11, "skill_id": 5},
        {"oid": 12, "skill_id": 6},
    ]
    traces["T2_picker_preferred_reroll_probability_1"] = _trace_picker(
        ab2, pr2, st2, [0, 1], [], specs2
    )

    # T3 picker: preferred id picked, roll below prob -> reroll; with roll >= prob no reroll tested in unit tests.
    ab3 = AbilityObject(gate=True, prob=0.5, preferred_id=5)
    pr3 = ProgressObject()
    st3 = StateObject()
    specs3 = [
        {"oid": 21, "skill_id": 5},
        {"oid": 22, "skill_id": 6},
    ]
    traces["T3_picker_preferred_reroll_low_roll"] = _trace_picker(
        ab3, pr3, st3, [0, 1], [100], specs3
    )

    # T4 picker fallback: filtered empty after predicate removes all.
    ab4 = AbilityObject(gate=True, prob=1.0 / 3.0, preferred_id=-1)
    pr4 = ProgressObject()
    st4 = StateObject()
    specs4 = [{"oid": 31, "skill_id": 5, "pred": False}]
    traces["T4_picker_fallback_on_empty_filtered"] = _trace_picker(
        ab4, pr4, st4, [], [], specs4
    )

    # T5 handler + dedup + matching skipped + gate.
    ab5 = AbilityObject(gate=True)
    ab5.locked_id = 10
    pr5 = ProgressObject()
    st5 = StateObject()
    specs5 = [
        {"oid": 41, "skill_id": 10, "sealed": 0},
        {"oid": 42, "skill_id": 20, "sealed": 0},
        {"oid": 43, "skill_id": 30, "sealed": 0},
        {"oid": 44, "skill_id": 40, "sealed": 1},
        {"oid": 45, "skill_id": 50, "pred": False},
    ]
    pr5.items = [SkillItem(**s) for s in specs5]
    h1 = handler_0x144dd2a20(ab5, pr5, st5)
    state_after_h1 = {
        "locked_id": ab5.locked_id,
        "sealed_weak_oids": [it.oid for it in ab5.sealed_weak],
        "sealed_flags": {("item%02d" % it.oid): it.sealed for it in pr5.items},
    }
    # unseal item42 externally but keep weakptr in +0x518; rerun handler -> re-seals, dedup keeps one entry
    pr5.items[1].sealed = 0
    h2 = handler_0x144dd2a20(ab5, pr5, st5)
    state_after_h2 = {
        "sealed_weak_oids": [it.oid for it in ab5.sealed_weak],
        "sealed_flags": {("item%02d" % it.oid): it.sealed for it in pr5.items},
    }
    ab5.gate = False
    h3 = handler_0x144dd2a20(ab5, pr5, st5)
    traces["T5_handler_seal_dedup_matching_skipped_gate"] = {
        "first_call": h1,
        "after_first": state_after_h1,
        "second_call_after_external_unseal_of_item42": h2,
        "after_second": state_after_h2,
        "gate_false_call": h3,
    }

    # T6 clear: unsubscribe + unseal all + reset locked id.
    ab6 = AbilityObject(gate=True)
    ab6.locked_id = 10
    pr6 = ProgressObject()
    st6 = StateObject()
    pr6.items = [
        SkillItem(oid=51, skill_id=10, sealed=0),
        SkillItem(oid=52, skill_id=20, sealed=1),
        SkillItem(oid=53, skill_id=30, sealed=1),
    ]
    pr6.delegates.append((CHANGE_EVENT_NAME, ab6))
    ab6.bound_state = pr6
    ab6.sealed_weak = [pr6.items[1], pr6.items[2], None]
    c = clear_0x144dd3800(ab6, st6)
    traces["T6_clear_unsubscribe_unseal"] = {
        "result": c,
        "locked_id": ab6.locked_id,
        "sealed_weak": ab6.sealed_weak,
        "sealed_flags": {("item%02d" % it.oid): it.sealed for it in pr6.items},
        "delegate_remaining": len(pr6.delegates),
        "bound_state_is_none": ab6.bound_state is None,
    }

    # T7 predicate traces.
    entries = [
        {"byte": 1, "next": 1},
        {"byte": 0, "next": -1},
        {"byte": 1, "next": -1},
    ]
    pred_cases = {
        "list1_finds_byte0": {
            "b0": 1, "dc": 2, "entries": entries, "inline_keys": [0, -1], "override_keys": None, "count": 2,
        },
        "list2_finds_byte1": {
            "b0": 1, "dc": 2, "entries": entries, "inline_keys": [2, 2], "override_keys": None, "count": 2,
        },
        "b0_equals_dc_false": {
            "b0": 2, "dc": 2, "entries": entries, "inline_keys": [1, -1], "override_keys": None, "count": 2,
        },
        "override_keys_used": {
            "b0": 1, "dc": 2, "entries": entries, "inline_keys": [-1, -1],
            "override_keys": [2, 2], "count": 2,
        },
        "all_missing_false": {
            "b0": 1, "dc": 2, "entries": entries, "inline_keys": [-1, -1],
            "override_keys": None, "count": 2,
        },
    }
    traces["T7_predicate"] = {
        name: predicate_0x144dd00d0(case) for name, case in pred_cases.items()
    }

    # T8 gate traces.
    traces["T8_gate"] = {
        "global0_cf0_returns_388": gate_0x1448810c0(0, 0, 1, False),
        "cf1_returns_388": gate_0x1448810c0(1, 1, 0, True),
        "global1_cf0_uses_validity_true": gate_0x1448810c0(1, 0, 0, True),
        "global1_cf2_uses_validity_false": gate_0x1448810c0(1, 2, 1, False),
    }
    return traces


def build_artifact() -> dict:
    cross = derive_crosschecks()
    return {
        "schema": SCHEMA,
        "task": "p15",
        "agent": 46,
        "slice": "U24",
        "title": "BCS_FamSkillAbility_LockRandomTrickType: ability fields, picker, "
                 "HandleCurrentSkillItemsChanged handler, clear/unseal, gate and predicate",
        "base": {
            "owner_branch": "agent-20/p15",
            "owner_commit": "edf747b46cec102fd370f1b6317740291dd8def6",
            "helper_branch": "agent-46/help-p15",
            "scope": "helper-prefixed new files only; owner files not modified",
        },
        "source": {
            "exe_name": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "exe_sha256": EXE_SHA256,
            "exe_size": EXE_SIZE,
            "image_base": hex(EXE_IMAGE_BASE),
            "disassembler": "capstone 5.0.9 + pefile 2024.8.26 (local analysis only)",
            "original_game_files_committed": False,
            "ios_port_used": False,
        },
        "corrections_to_owner_u24": [
            "Owner U24 text attributes +0x4e8/+0x518/+0x520/+0x528/+0x52c to 'MS'. Disassembly of "
            "ctor 0x144dd2990, handler 0x144dd2a20, picker 0x144dd2e50 and clear 0x144dd3800 shows "
            "these are fields of the BCS_FamSkillAbility_LockRandomTrickType instance (rsi/r15/rdi=this). "
            "The state object B passed as rcx to CanUseTrick/SetSkillItemsSealed is a separate object "
            "(owner calls it MS); A (weakptr at ability+0x52c) is the object owning the skill list and "
            "delegate, also separate.",
            "Owner U24 says matching entries (item+0x34 == +0x528) are appended to the locked list. "
            "Both picker and handler skip matching entries: picker builds others = filtered items with "
            "id != +0x528 and only seals/appends those; handler skips id == +0x528 and only seals/appends "
            "unsealed nonmatching items. The matching item stays unsealed and is not in +0x518.",
            "Owner U24 describes only handler 0x144dd2a20 and calls it 'filter/seal/list'. 0x144dd2a20 is "
            "the HandleCurrentSkillItemsChanged UFunction body (thunk 0x144cf83a0). The writer of +0x528 "
            "and initial sealer is the picker 0x144dd2e50 (vtable+0x4a0); 0x144dd3800 (vtable+0x4b0) "
            "clears +0x528 and unseals +0x518.",
            "Handler 0x144dd2a20 appends to +0x518 with weakptr dedup 0x144b0b300; picker 0x144dd2e50 "
            "appends others with NO dedup after sealing via 0x144df74b0(B,&others,1).",
            "Gate 0x1448810c0 is called only by the handler (not by picker or clear). Picker resolves B/A "
            "and UObject validity instead.",
        ],
        "functions": FUNCTIONS,
        "ability_fields": ABILITY_FIELDS,
        "object_roles": {
            "this": "BCS_FamSkillAbility_LockRandomTrickType instance; owns +0x4e8..+0x52c.",
            "A": "Object resolved from ability+0x52c weakptr. Has current skill item array at "
                 "A+0x300 (data) / A+0x308 (count) / A+0x30c (capacity) and multicast delegate "
                 "TArray at A+0x178 (16-byte elements: 8-byte weakptr + FName). Hypothesis only: "
                 "A ~ BCS_PlayerProgressSubsystem (reflected OnCurrentSkillItemsChanged delegate and "
                 "CurrentSkillItems array in b20_token_evidence.json).",
            "B": "State object returned by 0x144d49b10(ability vtable+0x170 result); passed as rcx to "
                 "CanUseTrick 0x144ded680 and SetSkillItemsSealed 0x144df74b0 and read at +0x47c/+0x478 "
                 "+0x480/+0x484/+0x488/+0x48c/+0x568/+0x468. Owner calls this object MS; hypothesis "
                 "only: B ~ BCS_MainGameSubsystem.",
        },
        "picker_0x144dd2e50": {
            "vtable_slot": "0x4a0",
            "signature16": "4055535641564157488d6c24c94881ec",
            "returns": "void",
            "steps": PICKER_STEPS,
            "constants": {
                "this+0x510_ctor_float_hex": "0x3eaaaaab",
                "this+0x510_ctor_float": 0.3333333432674408,
                "float_one_va": "0x146926338",
                "float_one": 1.0,
                "rng_unit_scale_va": "0x146952cb4",
                "rng_unit_scale": 3.0518509447574615e-05,
                "rng_call_slot_va": "0x1468f2e28",
                "rng_mask": "0x7fff",
                "fallback_slot": "vtable+0x440 -> 0x144d3ee90",
            },
        },
        "handler_0x144dd2a20": {
            "uFunction_name": CHANGE_EVENT_NAME,
            "thunk_va": "0x144cf83a0",
            "metadata_va": "0x1478c9f98",
            "signature16": "405556488d6c24b14881eca800000048",
            "steps": HANDLER_STEPS,
        },
        "clear_0x144dd3800": {
            "vtable_slot": "0x4b0",
            "signature16": "4053574883ec480fb6da488bf9e8ae01",
            "steps": CLEAR_STEPS,
        },
        "delegate_binding": {
            "event_name": CHANGE_EVENT_NAME,
            "name_ascii_va": "0x14793b280",
            "bind_helper_va": "0x144c97f10",
            "unsubscribe_va": "0x144dd39c0",
            "delegate_array_offset": "A+0x178",
            "element_size": 16,
            "element_layout": "FWeakObjectPtr object (8 bytes) + FName (8 bytes)",
            "weak_target_field": "ability+0x52c (FWeakObjectPtr to A)",
            "reflection_match": "b20_token_evidence.json native_reflection.related_classes."
                                "BCS_PlayerProgressSubsystem contains OnCurrentSkillItemsChanged "
                                "(MulticastDelegateProperty); b18 mapping matches.",
        },
        "gate_0x1448810c0": {
            "pseudocode": GATE_PSEUDOCODE,
            "global_va": "0x148aea858",
            "uobject_array_vars": ["0x14891bb00", "0x14891bb08"],
            "uobject_flags_mask": "0x10200000",
            "neighbors": {
                "0x144881130": "returns byte[this+0x38b]; or 1 when global!=0 && byte[+0xcf]==0",
                "0x144881150": "returns byte[this+0x414]",
                "0x144881160": "checks +0x388/+0x389, global, +0xcf, then weakptr r8+0x20 -> "
                               "0x141504aa0 -> 0x1448d95a0/0x1448e4e70; else calls gate 0x1448810c0",
            },
            "known_writes": {
                "0x144860fc0": "writes +0x388/+0x389/+0xcf region",
                "0x144861b60": "writes +0x388/+0x389/+0xcf region",
                "0x1448631e0": "writes +0x388/+0x389/+0xcf region",
                "0x144863380": "writes +0x388/+0x389/+0xcf region",
                "0x1448770f8": "writes +0x388/+0x389/+0xcf region",
            },
            "semantic_status": "behavior confirmed; schema name unresolved",
        },
        "predicate_0x144dd00d0": {
            "pseudocode": PREDICATE_PSEUDOCODE,
            "call_sites": PREDICATE_CALL_SITES,
            "semantic_status": "behavior confirmed; schema name/role unresolved",
        },
        "filter_helper_0x144e0a9e0": {
            "inputs": "rcx=A progress object, rdx=out TArray<item*> (zeroed first)",
            "keeps": "item != null && byte[item+0xa1] != 0 && 0x144dd00d0(item)",
            "returns": "out (rax=rdx)",
        },
        "eligibility_0x144ded680": {
            "role": "existing U19 CanUseTrick; called by picker with rcx=B, rdx=item, r8=&status; only al tested",
            "note": "Owner U19 already documents reason codes; unchanged by this helper.",
        },
        "seal_helper_0x144df74b0": {
            "role": "existing U19 SetSkillItemsSealed impl; sets byte[item+0x130]=sealByte for raw item list, "
                    "returns changed count, broadcasts 0x142302eb0(B+0x468) when changed count>0",
            "callers_in_u24": [
                "picker 0x144dd2e50 calls with sealByte=1 on others (filtered items with id!=+0x528)",
                "handler 0x144dd2a20 calls with sealByte=1 on temp (unsealed nonmatching items)",
                "clear 0x144dd3800 calls with sealByte=0 on resolved +0x518 weakptr list",
            ],
        },
        "data_crosscheck": cross,
        "resolved": RESOLVED,
        "unresolved": UNRESOLVED,
        "next_probes": NEXT_PROBES,
        "proposed_owner_patch": {
            "note": "Helper did not edit owner files. Apply in owner's branch agent-20/p15.",
            "targets": [
                "tools/gameplay/bar_rules_units.json U24 record (line ~1076)",
                "analysis/gameplay/bar_rules_recovered.json /units/23 U24 and /blockers/17 (regenerate via verify_bar_rules_recovered.py after units change)",
                "docs/gameplay/bar_rules_recovered.md U24 section (regenerated)",
                "tools/gameplay/bar_rule_model.py lock_random_trick_filter docstring/note and optionally add "
                "picker/handler/clear reference helpers from p15_agent46_u24_probe.py",
                "analysis/gameplay/bar_rule_vectors.json W188-W193 note strings (regenerate after model change)",
            ],
            "u24_unit": {
                "id": "U24",
                "title": "BCS_FamSkillAbility_LockRandomTrickType: ability fields, picker 0x144dd2e50, "
                         "HandleCurrentSkillItemsChanged handler 0x144dd2a20, clear 0x144dd3800, "
                         "gate 0x1448810c0 and predicate 0x144dd00d0",
                "status": "partial",
                "confidence": "high for all disassembled U24 behavior and fields; partial for exact "
                              "schema names of gate/predicate/vtable slots and A/B UCLASS identity",
                "question": "How does LockRandomTrickType choose one random trick type, seal the rest, "
                            "handle current-skill-item changes, and clear/unseal?",
                "formula": "ability fields: +0x510 prob(float, ctor 1/3), +0x518 TArray<WeakObjPtr> "
                           "sealed-others (count +0x520), +0x528 selected skill id (ctor -1), +0x52c "
                           "weakptr to progress object A (delegate target). picker 0x144dd2e50 "
                           "(vtable+0x4a0): clear +0x518/+0x528; unsubscribe; resolve B/A; filtered = "
                           "items of 0x144e0a9e0(A) with +0x130==0 && 0x144dd00d0(item); empty->fallback "
                           "slot 0x440; choices = filtered items with CanUseTrick 0x144ded680(B,item) "
                           "true else filtered; dedup by +0x34; random pick; reroll with prob +0x510 "
                           "when pick==preferred id (+0x4e8 path); +0x528=chosen id; bind "
                           "HandleCurrentSkillItemsChanged on A+0x178; +0x52c=A; others=filtered items "
                           "with id!=+0x528; seal 0x144df74b0(B,others,1); append others weakptrs to "
                           "+0x518 no dedup. handler 0x144dd2a20 (UFunction, thunk 0x144cf83a0): if "
                           "!gate(0x1448810c0)(this) || +0x528==-1 return; seal unsealed valid items of "
                           "0x144e0a9e0(A) with id!=+0x528; append them to +0x518 dedup 0x144b0b300; "
                           "matching item NOT appended and NOT sealed. clear 0x144dd3800 (vtable+0x4b0): "
                           "unsubscribe; +0x528=-1; resolve +0x518; 0x144df74b0(B,list,0); free +0x518.",
                "pseudocode": "\n".join(
                    ["PICKER 0x144dd2e50 (vtable+0x4a0):"]
                    + ["  " + s for s in PICKER_STEPS]
                    + ["HANDLER 0x144dd2a20 (UFunction HandleCurrentSkillItemsChanged, thunk 0x144cf83a0):"]
                    + ["  " + s for s in HANDLER_STEPS]
                    + ["CLEAR 0x144dd3800 (vtable+0x4b0):"]
                    + ["  " + s for s in CLEAR_STEPS]
                    + ["GATE 0x1448810c0:"]
                    + ["  " + s for s in GATE_PSEUDOCODE]
                    + ["PREDICATE 0x144dd00d0:"]
                    + ["  " + s for s in PREDICATE_PSEUDOCODE]
                ),
                "functions": [
                    {"name": "LockRandomTrickType_Picker_0x144dd2e50", "va": "0x144dd2e50",
                     "role": "vtable+0x4a0 select random trick type, seal others, bind delegate"},
                    {"name": "HandleCurrentSkillItemsChanged", "va": "0x144dd2a20",
                     "role": "UFunction handler (thunk 0x144cf83a0): seal/append newly invalid nonmatching items"},
                    {"name": "LockRandomTrickType_Clear_0x144dd3800", "va": "0x144dd3800",
                     "role": "vtable+0x4b0 clear lock and unseal"},
                    {"name": "UnsubscribeCurrentSkillItemsChanged_0x144dd39c0", "va": "0x144dd39c0",
                     "role": "remove own delegate entry from A+0x178 and clear +0x52c"},
                    {"name": "Gate_0x1448810c0", "va": "0x1448810c0", "role": "handler gate helper"},
                    {"name": "SkillItemPredicate_0x144dd00d0", "va": "0x144dd00d0",
                     "role": "two-list entry predicate on skill item"},
                    {"name": "CurrentSkillItemsFilter_0x144e0a9e0", "va": "0x144e0a9e0",
                     "role": "filter A+0x300/+0x308 by nonnull, +0xa1!=0, predicate"},
                    {"name": "CanUseTrick", "va": "0x144ded680", "role": "U19 eligibility filter used by picker"},
                    {"name": "SetSkillItemsSealed", "va": "0x144df74b0", "role": "U19 seal/unseal impl used by all 3 paths"},
                ],
                "evidence": [
                    "Ctor 0x144dd2990 writes vtables 0x1478c9a90/0x1478c9f48 and initializes ability "
                    "fields +0x4e8..+0x52c (+0x510=1/3f, +0x528=-1).",
                    "Picker 0x144dd2e50: clears +0x518/+0x528, unsubscribes 0x144dd39c0, resolves B via "
                    "vtable+0x170=0x14487fe90 -> 0x144d49b10 and A via [B+0x228]+0x100 -> "
                    "0x144cfba40/0x142f072e0, filters via 0x144e0a9e0/0x144dd00d0, CanUseTrick "
                    "0x144ded680, dedups by +0x34, random pick 0x141ea8830 with reroll from float[+0x510] "
                    "and RNG slot 0x1468f2e28, sets +0x528, binds 0x144c97f10 on A+0x178 with "
                    "HandleCurrentSkillItemsChanged, sets +0x52c, seals others with 0x144df74b0(B,&others,1) "
                    "and appends weakptrs to +0x518 with no dedup.",
                    "Handler 0x144dd2a20 (metadata 0x1478c9f98 -> thunk 0x144cf83a0): gate 0x1448810c0, "
                    "+0x528!=-1, resolves A from +0x52c and B from vtable+0x170, 0x144e0a9e0 filter, skips "
                    "sealed and id==+0x528, seals remaining via 0x144df74b0(B,&temp,1), appends weakptrs to "
                    "+0x518 with dedup 0x144b0b300. Debug labels at 0x14793b2a0/0x14793b2a8 are UTF-16 "
                    "\"\\u5c01\\u5370\" (sealed) / \"\\u4f7f\\u7528\\u53ef\\u80fd\" (usable).",
                    "Clear 0x144dd3800: unsubscribes, +0x528=-1, no-op 0x144479830, resolves +0x518 weakptrs "
                    "via 0x141504aa0 and unseals via 0x144df74b0(B,&list,0), frees +0x518.",
                    "Gate 0x1448810c0: global 0x148aea858 / byte[+0xcf] / byte[+0x388] / UObject flags "
                    "0x10200000 logic in formula.",
                    "Predicate 0x144dd00d0: +0xb0==+0xdc false; traverse item+0xa8 entries stride 0xa8 "
                    "(next +0xa0) from key[0] seeking byte 0, else from key[(+0xf0-1)&1] seeking byte 1.",
                    "DA_FamSkillItem_0012 (SkillItemID 12, Card) activates BCS_SkillEffect_ActivateDirectorAbility_Fam "
                    "with FamAbilityClass BCS_FamSkillAbility_LockRandomTrickType; localization SYS_01RUL_12_01 "
                    "en = \"You will only be able to use one random type of Drunken Deception card this turn.\"",
                ],
                "model": [
                    "lock_random_trick_filter",
                    "lock_random_trick_select_0x144dd2e50",
                    "lock_random_trick_apply_0x144dd2a20",
                    "lock_random_trick_clear_0x144dd3800",
                ],
                "resolved": RESOLVED,
                "unresolved": UNRESOLVED,
                "next_probe": "See p15_agent46_u24.json next_probes: map ability UFUNCTION names for "
                              "slots +0x4a0/+0x4b0/+0x440/+0x4a8 via usmap/reflection; recover schema names "
                              "for gate 0x1448810c0 and predicate 0x144dd00d0; capture runtime trace of "
                              "0x144dd2e50/0x144dd2a20/0x144dd3800 to confirm A/B class identity.",
            },
            "model_function_fix": {
                "function": "lock_random_trick_filter (tools/gameplay/bar_rule_model.py)",
                "problem": "Existing docstring/return labels attribute +0x518/+0x528 to MS and call "
                           "match_indices the locked list. Disassembly: handler skips id==locked_id "
                           "entirely and appends only nonmatching sealed items (dedup); matching items "
                           "are neither sealed nor appended. The writer of +0x528 is the picker.",
                "docstring_replacement": "0x144dd2a20 HandleCurrentSkillItemsChanged handler (thunk "
                    "0x144cf83a0). Requires gate 0x1448810c0 and ability+0x528 != -1. Iterates "
                    "0x144e0a9e0(A) and skips sealed (+0x130 != 0), !0x144dd00d0 and skill id (+0x34) == "
                    "locked_id. Remaining unsealed valid nonmatching items are sealed via "
                    "SetSkillItemsSealed(0x144df74b0, B, list, 1) and appended to ability+0x518 "
                    "(dedup by 0x144b0b300). The matching item is left unsealed and is NOT appended. "
                    "Returns indices: seal_indices -> items sealed/appended; skipped_locked_indices -> "
                    "matching items skipped (kept unsealed, not appended).",
                "suggested_return_keys": {
                    "seal_indices": "indices of unsealed valid nonmatching entries sealed and appended to ability+0x518 (dedup 0x144b0b300)",
                    "match_indices": "existing key name; matching entries skipped (left unsealed, NOT appended to ability+0x518)",
                    "present": "false for null entries skipped",
                    "already_sealed": "already sealed entries skipped",
                    "predicate_false": "invalid entries skipped",
                },
                "note": "Keep lock_random_trick_filter return shape (seal_indices/match_indices) for W188-W193 "
                        "compatibility, but fix docstring/notes to say fields belong to the ability and that "
                        "match_indices entries are skipped, not appended; add exact picker/handler/clear "
                        "reference functions from p15_agent46_u24_probe.py for new vectors.",
            },
            "vector_note_fix": {
                "W188-W193_note": "0x144dd2a20 HandleCurrentSkillItemsChanged handler: requires gate "
                    "0x1448810c0 and ability+0x528 != -1; skips null/sealed(+0x130)/predicate-false "
                    "(0x144dd00d0)/matching id(+0x34==+0x528); seals and appends only unsealed valid "
                    "nonmatching items (seal_indices) to ability+0x518 (dedup 0x144b0b300); match_indices "
                    "are matching items skipped, left unsealed and NOT appended to +0x518. Gate and "
                    "locked id are ability-object context (not MS); gate check happens in handler only "
                    "(picker 0x144dd2e50 resolves B/A and selects +0x528).",
                "new_vectors_recommended": [
                    "picker selects one id by rng, seals all other filtered items (including CanUseTrick-"
                    "ineligible items), binds delegate on A+0x178, sets ability+0x52c=A, appends sealed "
                    "items to ability+0x518 with no dedup",
                    "picker preferred id picked with prob>=1.0 rerolls; prob<=0 does not; 0<prob<1 uses "
                    "(rng & 0x7fff)/32768 < prob",
                    "picker falls back to slot 0x440 when B/A invalid or filtered list empty",
                    "handler leaves matching id unsealed and absent from +0x518; dedups repeated weakptr",
                    "clear unsubscribes, sets +0x528=-1 and unseals resolved +0x518 items",
                ],
            },
            "blocker_u24_replacement": {
                "id": "U24",
                "status": "partial",
                "unresolved": UNRESOLVED,
                "next_probe": "Dump UFUNCTION metadata for BCS_FamSkillAbility_LockRandomTrickType "
                              "(slots +0x4a0/+0x4b0/+0x440/+0x4a8) and resolve names/owners of gate "
                              "0x1448810c0 and predicate 0x144dd00d0; live/runtime trace of "
                              "0x144dd2e50/0x144dd2a20/0x144dd3800 to confirm A/B UCLASS identity.",
            },
        },
        "reference_traces": run_reference_traces(),
        "verification": {
            "offline": "python tools/gameplay/p15_agent46_u24_probe.py --check",
            "unit_test": "python -m unittest discover -s tests/gameplay -p \"test_p15_agent46_u24.py\" -v",
            "exe": "python tools/gameplay/p15_agent46_u24_probe.py --check --exe "
                   "C:\\dgps4-cache\\agent46\\exe.bin",
        },
    }


def check_offline_inputs(artifact: dict) -> None:
    # 1. Signatures overlapping owner's signature table must match byte-for-byte.
    sys.path.insert(0, str(TOOLS))
    import bar_rules_signatures as sigs  # noqa: E402

    owner_by_va = {entry["va"]: entry for entry in sigs.SIGNATURES}
    for fn in FUNCTIONS:
        if fn["va"] in owner_by_va:
            owner_sig = owner_by_va[fn["va"]]["bytes"].lower()
            if fn["signature16"].lower() != owner_sig:
                raise RuntimeError(
                    "signature mismatch with bar_rules_signatures for %s: %s != %s"
                    % (fn["va"], fn["signature16"], owner_sig)
                )
        raw = bytes.fromhex(fn["signature16"])
        if len(raw) != 16:
            raise RuntimeError("non-16-byte signature for %s" % fn["va"])

    # 2. Self-traces must equal freshly computed reference traces.
    fresh = run_reference_traces()
    if json.dumps(artifact.get("reference_traces"), sort_keys=True) != json.dumps(fresh, sort_keys=True):
        raise RuntimeError("reference_traces mismatch with reference model")

    # 3. Cross-check derived data was not hand-edited incorrectly.
    fresh_cross = derive_crosschecks()
    if json.dumps(artifact.get("data_crosscheck"), sort_keys=True) != json.dumps(fresh_cross, sort_keys=True):
        raise RuntimeError("data_crosscheck mismatch with committed inputs")


def pe_va_to_offset(data: bytes, image_base: int, va: int) -> int:
    if len(data) < 0x40:
        raise RuntimeError("exe too small")
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        raise RuntimeError("missing PE signature")
    num_sections = struct.unpack_from("<H", data, pe_off + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe_off + 20)[0]
    opt_off = pe_off + 24
    magic = struct.unpack_from("<H", data, opt_off)[0]
    if magic not in (0x20B, 0x10B):
        raise RuntimeError("unknown optional header magic %#x" % magic)
    if struct.unpack_from("<Q", data, opt_off + 24)[0] != image_base:
        raise RuntimeError("image base mismatch")
    sec_off = opt_off + opt_size
    rva = va - image_base
    for i in range(num_sections):
        off = sec_off + i * 40
        vsize, vaddr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, off + 8)
        if vaddr <= rva < vaddr + max(vsize, raw_size):
            if rva - vaddr >= raw_size:
                break
            return raw_ptr + (rva - vaddr)
    raise RuntimeError("VA %#x not mapped in a raw PE section" % va)


def check_exe(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) != EXE_SIZE:
        raise RuntimeError("exe size mismatch: %d != %d" % (len(data), EXE_SIZE))
    sha = sha256_bytes(data)
    if sha != EXE_SHA256:
        raise RuntimeError("exe sha256 mismatch: %s != %s" % (sha, EXE_SHA256))
    checked = 0
    for fn in FUNCTIONS:
        va = int(fn["va"], 16)
        off = pe_va_to_offset(data, EXE_IMAGE_BASE, va)
        raw = data[off:off + 16]
        expected = bytes.fromhex(fn["signature16"])
        if raw != expected:
            raise RuntimeError(
                "%s signature mismatch: exe %s != recorded %s"
                % (fn["va"], raw.hex(), expected.hex())
            )
        checked += 1
    return {
        "exe_sha256": sha,
        "exe_size": len(data),
        "signatures_checked": checked,
        "matched": checked,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate artifact and byte-compare it")
    parser.add_argument("--write", action="store_true", help="regenerate the artifact JSON")
    parser.add_argument("--exe", help="optional path to original shipping exe for signature verification")
    args = parser.parse_args(argv)

    artifact = build_artifact()
    check_offline_inputs(artifact)
    text = dumps_json(artifact)

    if args.write:
        OUT_PATH.write_text(text, encoding="utf-8", newline="\n")
        print("wrote %s (%d bytes)" % (OUT_PATH.relative_to(ROOT).as_posix(), len(text.encode("utf-8"))))
    else:
        if not OUT_PATH.exists():
            raise RuntimeError("artifact missing: run --write")
        committed = OUT_PATH.read_text(encoding="utf-8")
        check_offline_inputs(load_json(OUT_PATH))
        if args.check and committed != text:
            raise RuntimeError("artifact is stale: run --write")
        if committed != text:
            print("note: artifact differs from regenerated text (run --write)")

    if args.exe:
        res = check_exe(Path(args.exe))
        print(
            "exe verified: size=%d sha256=%s signatures=%d/%d"
            % (res["exe_size"], res["exe_sha256"], res["matched"], res["signatures_checked"])
        )

    print(
        "p15 agent-46 U24 probe OK: functions=%d picker_steps=%d handler_steps=%d clear_steps=%d "
        "predicate_call_sites=%d traces=%d"
        % (
            len(FUNCTIONS),
            len(PICKER_STEPS),
            len(HANDLER_STEPS),
            len(CLEAR_STEPS),
            len(PREDICATE_CALL_SITES),
            len(artifact["reference_traces"]),
        )
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print("ERROR: %s" % exc, file=sys.stderr)
        sys.exit(1)
