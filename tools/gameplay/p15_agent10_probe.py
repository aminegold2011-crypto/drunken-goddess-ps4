#!/usr/bin/env python3
"""p15 / agent-10 helper probe: U02 (RequiredFamAlcoholPercent) and U10
(BCS_DrinkDataAsset::bAlcoholFollowsBartender snapshot + Blessing multiplier).

This tool is a *helper-owned* addendum to the p04 dossier
(docs/gameplay/bar_rules_recovered.md).  It is pure standard-library Python
(no capstone/pefile required) and performs two independent jobs:

1. ``--check`` / ``--emit`` (requires the original shipping exe, never
   committed): verifies the exact shipping-exe bytes at every VA cited by the
   U02/U10 recovery, the reflection property records (setter thunks and encoded
   field offsets), the class vtables' slot-84/slots-148-150 entries, the
   float constants used by the Fam-state setter and the UTF-16 class-name
   anchors.  It then emits a deterministic evidence JSON.
2. ``--self-test`` / ``--check-evidence`` (offline, no exe): executes the
   recovered integer/float models on the replayable vector suite stored in the
   evidence JSON and checks that the committed evidence matches this tool's
   embedded anchor table.

Source of truth:
  C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/
      PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
  sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
  size   151393064 bytes

Usage from the repository root:
  python tools/gameplay/p15_agent10_probe.py --check
  python tools/gameplay/p15_agent10_probe.py --emit
  python tools/gameplay/p15_agent10_probe.py --self-test
  python tools/gameplay/p15_agent10_probe.py --check-evidence
  python tools/gameplay/p15_agent10_probe.py --exe <path> --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
IMAGE_BASE = 0x140000000

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EVIDENCE_PATH = (
    REPO_ROOT / "analysis" / "gameplay" / "p15_agent10_u02_u10_evidence.json"
)

# ---------------------------------------------------------------------------
# Embedded shipping-exe anchors (VA -> exact bytes).
# Every range was read from the shipping exe named above; --check re-reads and
# compares these exact bytes so the evidence cannot silently drift.
# ---------------------------------------------------------------------------
ANCHORS: List[Dict[str, str]] = [
    {
        "name": "cmp_op_dispatch_0x144d61630",
        "va": "0x144d61630",
        "hex": "80f90577414c8d0dc4e929fb0fb6c1418b84817c16d6044903c1ffe0493bd00f94c0c3493bd00f95c0c3493bd00f9cc0c3493bd00f9ec0c3493bd00f9fc0c3493bd00f9dc0c3",
        "role": "ECBS_CompareOp leaf comparator (cl=op, rdx=lhs, r8=rhs): op 0..5 -> EQ/NE/LT/LE/GT/GE, op>5 -> false",
    },
    {
        "name": "cmp_op_jump_table_0x144d6167c",
        "va": "0x144d6167c",
        "hex": "4c16d6045316d6045a16d6046116d6046816d6046f16d604",
        "role": "6 rel32 case offsets added to image base (0x144d6164c..0x144d6166f)",
    },
    {
        "name": "fam_alcohol_percent_cond_ctor_0x144d912d0",
        "va": "0x144d912d0",
        "hex": "40534883ec20488bd9e8221076fc488bd0488bcbe8070cf5ff488d05e85cb002c6433805488903488bc3c7433c320000004883c4205bc3",
        "role": "BCS_ChobiCondition_FamAlcoholPercent ctor: vtable 0x147896fd8, Op[+0x38]=5, Value[+0x3c]=50",
    },
    {
        "name": "fam_alcohol_percent_evaluate_0x144d91310",
        "va": "0x144d91310",
        "hex": "48895c2408574883ec20488bf9e85e54fcff4885c07475488bc8e8e158fcff4885c07468803d8576b80300488b9840030000740f4885db7453488bcbe84f8f68fceb054885db74444863932c01000033c985d27e1d8b832401000085c00f4fc84863c1488bca486bc064489948f7f9488bc84c63473c4863d10fb64f38488b5c24304883c4205fe99402fdff488b5c243032c04883c4205fc3",
        "role": "Percent Evaluate: denom=[fam+0x12c]; cur=max([fam+0x124],0); percent=trunc((cur*100)/denom) or 0; tail-jump compare(op[+0x38], percent, value[+0x3c])",
    },
    {
        "name": "fam_alcohol_state_cond_ctor_0x144d913b0",
        "va": "0x144d913b0",
        "hex": "40534883ec20488bd9e8420f76fc488bd0488bcbe8270bf5ff488d05105fb00266c743380000488903488bc34883c4205bc3",
        "role": "BCS_ChobiCondition_FamAlcoholState ctor: vtable 0x1478972e0, word[+0x38]=0 (Op=0 Equal, Value=0)",
    },
    {
        "name": "fam_alcohol_state_evaluate_0x144d913f0",
        "va": "0x144d913f0",
        "hex": "48895c2408574883ec20488bf9e87e53fcff4885c07450488bc8e80158fcff4885c07443803da575b80300488b9840030000740f4885db742e488bcbe86f8e68fceb054885db741f440fb647390fb693a00100000fb64f38488b5c24304883c4205fe9d901fdff488b5c243032c04883c4205fc3",
        "role": "State Evaluate: edx=byte[fam+0x1a0], ecx=byte[cond+0x38], r8b=byte[cond+0x39], tail-jump same comparator",
    },
    {
        "name": "fam_skill_gate_0x144dcda50",
        "va": "0x144dcda50",
        "hex": "48895c24084889742410574883ec204963d9488bf94963f0e88306000084c07438807c245000751f4863875001000085c07e1485db7e22486bce64488bd0480fafd3483bca7c12b001488b5c2430488b7424384883c4205fc3488b5c243032c0488b7424384883c4205fc3",
        "role": "U02 Fam-skill gate: unlocked gate && (arg5 || pct<=0 || (max>0 && (int64)cur*100 >= (int64)pct*max))",
    },
    {
        "name": "fam_skill_unlocked_gate_0x144dce0f0",
        "va": "0x144dce0f0",
        "hex": "48895c241855565741564157488d6c24c94881eca0000000488b05f10ca2034833c4488945278b81380100004c8bfa4c8bf185c07f1583b948010000000f84e701000085c00f8e27010000498b1f496347084c89a424d80000004533e4418bd44c8965d7418bcc4c8965df488d34c34c8965f7448965ff418bfcc7450380000000c74507ffffffff89550b48894d174489651f483bde74414c8b034d85c0742641387830742041387848741a4138784975144983c034488d55c74533c9488d4dd7e8ca7549fc4883c308483bde75c9488b4d178b550b8b7ddf2bfa4489651f4885c97405e857623ffc448965df443965e37424488d45e34533c048894424284c8d4dd7ba040000004489642420b90c000000e8c91e37fc817d03800000004489650b448965ff4c8ba424d8000000c74507ffffffff761233d2c7450380000000488d4de7e8272f38fc488b4df74885c97405e8e9613ffc488b4dd74885c97405e8db613ffc413bbe380100000f8ca7000000498bbe4001000049638648010000488d0c80488d34cf483bfe0f8499000000488bcfe827036efc488bd84885c0751f48394708488d4f08746e4533c033d2e8eb7770fc488bcfe803036efc488bd84885db745433c9e8e4ebf1ff488b53104c8d4030486340383b42387f3c488bc8488b42304c3904c8752f498b0749634f084c8d04c8493bc0741f660f1f440000488b104885d274088b4b34394a34740d4883c008493bc075e732c0eb0f4883c728483bfe0f8567ffffffb001488b4d274833cce828c19f01488b9c24e00000004881c4a0000000415f415e5f5e5dc3",
        "role": "Unlocked gate: RequiredUnlockedSpecialDrinkCount(+0x138) unique enabled+special+non-drawonly unlocked DrinkIDs; RequiredUnlockedDrinks(+0x140/+0x148 stride 0x28) each resolved class-checked DrinkID present in unlocked array",
    },
    {
        "name": "follows_bartender_consumer_0x144deb320",
        "va": "0x144deb320",
        "hex": "48895c2408574883ec20488bfa488bd94885d20f84ac000000807a60000f84a200000048394a200f8598000000488b81b80000004885c00f84880000004883b84003000000747e4881c1e8030000e85dac71fc84c07409448b83f0030000eb15488b83b8000000488b8840030000448b81240100008b87ac000000ba100000003bc20f4cd033c985d2b8010000000f4fcaba63000000d3e04863c84963c0480fafc8b89dffffff483bca480f4cd14883fa9d0f4fc289474cb001488b5c24304883c4205fc3488b5c243032c04883c4205fc3",
        "role": "bAlcoholFollowsBartender(+0x60) consumer: guards; base = snapshot ctx[+0x3e8/+0x3f0] if weak valid else Bartender[+0xb8]->DrinkerStatus[+0x340][+0x124]; alcohol = clamp((1<<clamp(AppliedBlessingCount,0,16))*base,-99,99)",
    },
    {
        "name": "snapshot_setter_0x144df6d40",
        "va": "0x144df6d40",
        "hex": "48895c2410574883ec20803d6f1cb20300418bd8488bf94889542430740d4885d27408488bcae8353562fc488d8fe8030000488d542430e874c070fc33c085db0f4fc3488b5c24388987f00300004883c4205f",
        "role": "Writes weakptr ctx[+0x3e8]=key and int32 ctx[+0x3f0]=max(value,0); only direct caller 0x144dd28dd (Halve ability activate)",
    },
    {
        "name": "snapshot_clearer_0x144dedad0",
        "va": "0x144dedad0",
        "hex": "48895c24084889742410574883ec20488bf9488bf24881c1e8030000e8df8471fc84c07411488d8fe8030000e89f6f71fc483bc6750f33c0488987e80300008987f0030000488b5c2430488b7424384883c4205f",
        "role": "Clears ctx[+0x3e8] qword and ctx[+0x3f0] dword if weakptr invalid or Get()==key; tail-jumped from Halve deactivate 0x144dd2910",
    },
    {
        "name": "halve_ability_ctor_0x144dd2760",
        "va": "0x144dd2760",
        "hex": "40534883ec20488bd9e872130000488d05b36daf02488903488d056172af0248894328488bc34883c4205b",
        "role": "BCS_FamSkillAbility_HalveFamAlcoholAstequila ctor: vtable 0x1478c9528",
    },
    {
        "name": "halve_ability_activate_0x144dd2790",
        "va": "0x144dd2790",
        "hex": "48896c2418564883ec20488b01488bea488bf1ff90700100004885c00f8445010000488bc848897c2438e85173f7ff488bf84885c00f84270100008b400c4533c93b053193b4037d1f0fb7c8448bc0488b051a93b40349c1e810488d14494a8b0cc0488d04d1eb03498bc1488b0048c1f820a9000020100f85e5000000488b87b80000004885c00f84d50000008b480c3b0de292b4037d1c0fb7c148c1e910488d1440488b05c692b403488b0cc8488d04d1eb03498bc1488b0048c1f820a9000020100f8599000000488b87b8000000488b88400300004885c90f84820000008b410c3b058f92b4037d1c8bc80fb7c048c1e910488d1440488b057192b403488b0cc84c8d0cd1498b0148c1f820a900002010754d488b87b800000041b00148895c2430488b9840030000488bcb8b8324010000992bc2d1f88bd0e84087fdff448b8324010000488bd6488bcfe85e440200488bd5488bcee863120000488b5c2430488b7c2438488b6c24404883c4205ec3",
        "role": "Halve activate: ctx=0x144d49b10(world); Fam=ctx[+0xb8]->[+0x340]; new=trunc(cur/2); 0x144dab010(fam,new,keepPrev=1); snapshot=post-halve cur via 0x144df6d40; base activate 0x144dd3b50",
    },
    {
        "name": "halve_ability_deactivate_0x144dd2910",
        "va": "0x144dd2910",
        "hex": "40534883ec20488bd9e8b2120000488b03488bcbff90700100004885c0745a488bc8e8d971f7ff4c8bc84885c0744a8b400c3b05c091b4037d1f0fb7c8448bc0488b05a991b40349c1e810488d14494a8b0cc0488d04d1eb0233c0488b0048c1f820a9000020107510488bd3498bc94883c4205be947b101004883c4205bc3",
        "role": "Halve deactivate: base deactivate 0x144dd3bd0; resolves ctx; tail-jumps 0x144dedad0(ctx,key=this)",
    },
    {
        "name": "fam_state_setter_0x144dab010",
        "va": "0x144dab010",
        "hex": "40534883ec208b8124010000488bd989812801000033c085d20f4fc28981240100004584c075068981280100008b892c01000085c97e46660f6ec80f5bc9660f6ec10f5bc0f30f5ec8f30f5d0dd7b2b7010f2f0d6479c601f30f118b300100007609c683a001000002eb240f2f0d1ee8bb017614c683a001000001eb120f57c0f30f118330010000c683a001000000488d8bc8010000e8f59975fc488d8bd00000004889442430488d542430e8ef7d55fd4883c4205bc3",
        "role": "SetCurrentAlcoholInternal(fam,new,keepPrev): prev=cur; cur=max(new,0); if !keepPrev prev=cur; ratio=min(f32(cur)/f32(max),1.0f) or 0; state = ratio>0.6f?2:ratio>0.2f?1:0",
    },
    {
        "name": "runtime_drink_copy_0x144df2a60",
        "va": "0x144df2a60",
        "hex": "48895c24084889742418574883ec20488bfa488bf14885d20f84b100000033c033c94889442438e814a4efff4c8b4c24384c8bc6488bd7488bc8e8f1cf6ffc488bd84885c00f84840000008b96d80100008d4a01898ed80100008990a80000008bbfac00000089b8ac00000048397020754a8b5034488bcee883e5ffffba100000003bc20f4cd03bfa7d318b434c66904898b9630000004803c0483bc1480f4cc8b89dffffff4883f99d0f4fc1ffc73bfa7cdd89bbac00000089434c488bc3488b5c2430488b7424404883c4205fc3488b5c243033c0488b7424404883c4205fc3",
        "role": "DuplicateRuntimeDrink(ctx,template): copy ID=ctx[+0x1d8]++, count=template[+0xac]; if outer==ctx: target=min(GetDrinkBlessingCount(DrinkID),16); while count<target double Alcohol with per-step clamp [-99,99]",
    },
    {
        "name": "blessing_map_lookup_head_0x144df1060",
        "va": "0x144df1060",
        "hex": "8b81800100004c8bc93b81ac01000074474c8b81b8010000488d81b00100008b89c00100004d85c04c0f44c0ffc98bc2",
        "role": "GetDrinkBlessingCount TMap lookup at ctx+0x178 keyed by int32 DrinkID; missing key -> 0 (head anchor; full function not required by model)",
    },
    {
        "name": "bool_setter_bIsEnabled_thunk_0x144afe130",
        "va": "0x144afe130",
        "hex": "c6413001c3",
        "role": "Generated bool setter for DrinkDataAsset.bIsEnabled at +0x30",
    },
    {
        "name": "bool_setter_bIsSpecial_thunk_0x144cebea0",
        "va": "0x144cebea0",
        "hex": "c6414801c3",
        "role": "Generated bool setter for DrinkDataAsset.bIsSpecial at +0x48",
    },
    {
        "name": "bool_setter_bDrawOnlyByTransform_thunk_0x144cecb10",
        "va": "0x144cecb10",
        "hex": "c6414901c3",
        "role": "Generated bool setter for DrinkDataAsset.bDrawOnlyByTransform at +0x49",
    },
    {
        "name": "bool_setter_bIgnorePerGlassAlcoholEffects_thunk_0x144cecb50",
        "va": "0x144cecb50",
        "hex": "c6415401c3",
        "role": "Generated bool setter for DrinkDataAsset.bIgnorePerGlassAlcoholEffects at +0x54",
    },
    {
        "name": "bool_setter_bAlcoholFollowsBartender_thunk_0x144ce5590",
        "va": "0x144ce5590",
        "hex": "c6416001c3",
        "role": "Generated bool setter for DrinkDataAsset.bAlcoholFollowsBartender at +0x60",
    },
]

JUMP_TABLE_VA = 0x144D6167C
JUMP_TABLE_EXPECTED = [
    0x144D6164C,
    0x144D61653,
    0x144D6165A,
    0x144D61661,
    0x144D61668,
    0x144D6166F,
]

# Reflection property records (first 8 bytes anchor + encoded offset / thunk).
PROPERTY_RECORD_CHECKS: List[Dict[str, Any]] = [
    {
        "class": "BCS_DrinkDataAsset",
        "property": "bIsEnabled",
        "record_va": "0x1478b1c50",
        "first8": "c02b394701000000",
        "kind": "bool",
        "offset": 0x30,
        "thunk_va": "0x144afe130",
    },
    {
        "class": "BCS_DrinkDataAsset",
        "property": "bIsSpecial",
        "record_va": "0x1478b1d20",
        "first8": "28268b4701000000",
        "kind": "bool",
        "offset": 0x48,
        "thunk_va": "0x144cebea0",
    },
    {
        "class": "BCS_DrinkDataAsset",
        "property": "bDrawOnlyByTransform",
        "record_va": "0x1478b1d60",
        "first8": "38268b4701000000",
        "kind": "bool",
        "offset": 0x49,
        "thunk_va": "0x144cecb10",
    },
    {
        "class": "BCS_DrinkDataAsset",
        "property": "bIgnorePerGlassAlcoholEffects",
        "record_va": "0x1478b1e80",
        "first8": "68268b4701000000",
        "kind": "bool",
        "offset": 0x54,
        "thunk_va": "0x144cecb50",
    },
    {
        "class": "BCS_DrinkDataAsset",
        "property": "bAlcoholFollowsBartender",
        "record_va": "0x1478b1f50",
        "first8": "c0268b4701000000",
        "kind": "bool",
        "offset": 0x60,
        "thunk_va": "0x144ce5590",
    },
    {
        "class": "BCS_DrinkDataAsset",
        "property": "AppliedBlessingCount",
        "record_va": "0x1478b21d0",
        "first8": "60278b4701000000",
        "kind": "uint16_at_plus_32",
        "offset": 0xAC,
    },
    {
        "class": "BCS_FamSkillItemDataAsset",
        "property": "RequiredUnlockedSpecialDrinkCount",
        "record_va": "0x1478d7050",
        "first8": "587c8d4701000000",
        "kind": "uint16_at_plus_32",
        "offset": 0x138,
    },
    {
        "class": "BCS_FamSkillItemDataAsset",
        "property": "RequiredUnlockedDrinks",
        "record_va": "0x1478d7100",
        "first8": "807c8d4701000000",
        "kind": "uint16_at_plus_32",
        "offset": 0x140,
    },
    {
        "class": "BCS_FamSkillItemDataAsset",
        "property": "RequiredFamAlcoholPercent",
        "record_va": "0x1478d7140",
        "first8": "e87c8d4701000000",
        "kind": "uint16_at_plus_32",
        "offset": 0x150,
    },
    {
        "class": "BCS_ChobiCondition_FamAlcoholPercent",
        "property": "Op",
        "record_va": "0x147885f00",
        "first8": "30c6cb4601000000",
        "kind": "uint16_at_plus_32",
        "offset": 0x38,
    },
    {
        "class": "BCS_ChobiCondition_FamAlcoholPercent",
        "property": "Value",
        "record_va": "0x147885f40",
        "first8": "3c3a984601000000",
        "kind": "uint16_at_plus_32",
        "offset": 0x3C,
    },
    {
        "class": "BCS_ChobiCondition_FamAlcoholState",
        "property": "Op",
        "record_va": "0x1478839c0",
        "first8": "30c6cb4601000000",
        "kind": "uint16_at_plus_32",
        "offset": 0x38,
    },
    {
        "class": "BCS_ChobiCondition_FamAlcoholState",
        "property": "Value",
        "record_va": "0x147883a80",
        "first8": "3c3a984601000000",
        "kind": "uint16_at_plus_32",
        "offset": 0x39,
    },
]

VTABLE_SLOT_CHECKS: List[Dict[str, Any]] = [
    {
        "class": "BCS_ChobiCondition_FamAlcoholPercent",
        "vtable": "0x147896fd8",
        "slot": 84,
        "expected": "0x144d91310",
        "role": "Evaluate (vtable entry 0x147897278)",
    },
    {
        "class": "BCS_ChobiCondition_FamAlcoholState",
        "vtable": "0x1478972e0",
        "slot": 84,
        "expected": "0x144d913f0",
        "role": "Evaluate (vtable entry 0x147897580)",
    },
    {
        "class": "BCS_FamSkillAbility_HalveFamAlcoholAstequila",
        "vtable": "0x1478c9528",
        "slot": 148,
        "expected": "0x144dd2790",
        "role": "Activate (vtable entry 0x1478c99c8)",
    },
    {
        "class": "BCS_FamSkillAbility_HalveFamAlcoholAstequila",
        "vtable": "0x1478c9528",
        "slot": 150,
        "expected": "0x144dd2910",
        "role": "Deactivate (vtable entry 0x1478c99d8)",
    },
]

FLOAT_CONSTANT_CHECKS: List[Dict[str, Any]] = [
    {"va": "0x146926338", "hex": "0000803f", "value": 1.0, "role": "minss cap on cur/max ratio in 0x144dab010"},
    {"va": "0x146a129cc", "hex": "9a99193f", "value": 0.6000000238418579, "role": "state 2 threshold (ratio > 0.6f)"},
    {"va": "0x1469698a0", "hex": "cdcc4c3e", "value": 0.20000000298023224, "role": "state 1 threshold (ratio > 0.2f)"},
]

CLASS_NAME_CHECKS: List[Dict[str, str]] = [
    {"name": "BCS_DrinkDataAsset", "va": "0x1478b2e3a"},
    {"name": "BCS_MainGameSubsystem", "va": "0x1478eae42"},
    {"name": "BCS_FamSkillItemDataAsset", "va": "0x1478db542"},
    {"name": "BCS_ChobiCondition_FamAlcoholPercent", "va": "0x147886002"},
    {"name": "BCS_ChobiCondition_FamAlcoholPercent", "va": "0x147897290"},
    {"name": "BCS_ChobiCondition_FamAlcoholState", "va": "0x147883ea2"},
    {"name": "BCS_ChobiCondition_FamAlcoholState", "va": "0x147897590"},
    {"name": "BCS_FamSkillAbility_HalveFamAlcoholAstequila", "va": "0x1478b17b2"},
]


# ---------------------------------------------------------------------------
# Minimal PE mapping (pure standard library)
# ---------------------------------------------------------------------------
class PeImage:
    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.size = len(self.data)
        if self.data[:2] != b"MZ":
            raise ValueError("not a PE file")
        e_lfanew = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[e_lfanew : e_lfanew + 4] != b"PE\x00\x00":
            raise ValueError("missing PE signature")
        coff = e_lfanew + 4
        self.n_sections = struct.unpack_from("<H", self.data, coff + 2)[0]
        opt_size = struct.unpack_from("<H", self.data, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", self.data, opt)[0]
        if magic != 0x20B:
            raise ValueError("expected PE32+ (x64)")
        self.image_base = struct.unpack_from("<Q", self.data, opt + 24)[0]
        sec_off = opt + opt_size
        self.sections: List[Tuple[str, int, int, int, int]] = []
        for i in range(self.n_sections):
            off = sec_off + i * 40
            name = self.data[off : off + 8].rstrip(b"\x00").decode("ascii", "replace")
            vsize = struct.unpack_from("<I", self.data, off + 8)[0]
            vaddr = struct.unpack_from("<I", self.data, off + 12)[0]
            raw_size = struct.unpack_from("<I", self.data, off + 16)[0]
            raw_ptr = struct.unpack_from("<I", self.data, off + 20)[0]
            self.sections.append((name, vaddr, vsize, raw_ptr, raw_size))

    def va2off(self, va: int) -> Optional[int]:
        rva = va - self.image_base
        for _name, vaddr, vsize, raw_ptr, raw_size in self.sections:
            span = min(vsize, raw_size)
            if vaddr <= rva < vaddr + span:
                return raw_ptr + (rva - vaddr)
        return None

    def read(self, va: int, size: int) -> bytes:
        off = self.va2off(va)
        if off is None:
            raise ValueError(f"VA {va:#x} is not mapped to file data")
        out = self.data[off : off + size]
        if len(out) != size:
            raise ValueError(f"short read at {va:#x} ({size} bytes)")
        return out

    def qword(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def dword(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def word(self, va: int) -> int:
        return struct.unpack("<H", self.read(va, 2))[0]


# ---------------------------------------------------------------------------
# Recovered models (pure Python; C int32/int64/float32 semantics emulated)
# ---------------------------------------------------------------------------
def s32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def s64(x: int) -> int:
    x &= 0xFFFFFFFFFFFFFFFF
    return x - 0x10000000000000000 if x & 0x8000000000000000 else x


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def trunc_div2_i32(x: int) -> int:
    """C signed division x/2 (cdq/sub/sar sequence at 0x144dd28be)."""
    x = s32(x)
    return -(abs(x) // 2) if x < 0 else x // 2


def compare_op(op: int, lhs: int, rhs: int) -> bool:
    """0x144d61630 ECBS_CompareOp dispatch (signed 64-bit lhs/rhs, uint8 op)."""
    op &= 0xFF
    lhs, rhs = s64(lhs), s64(rhs)
    if op == 0:
        return lhs == rhs
    if op == 1:
        return lhs != rhs
    if op == 2:
        return lhs < rhs
    if op == 3:
        return lhs <= rhs
    if op == 4:
        return lhs > rhs
    if op == 5:
        return lhs >= rhs
    return False


def alcohol_percent_int(fam_cur: int, fam_max: int) -> int:
    """0x144d9135f..0x144d9137f: int64 trunc(cur*100 / max) or 0."""
    denom = s32(fam_max)
    if denom <= 0:
        return 0
    cur = s32(fam_cur)
    cur = cur if cur > 0 else 0
    numerator = s64(s64(cur) * 100)
    # Truncate toward zero with exact integer arithmetic (denom > 0 here).
    q = abs(numerator) // abs(denom)
    if (numerator < 0) != (denom < 0):
        q = -q
    return s32(q)


def fam_alcohol_percent_condition(
    cond_op: int, cond_value: int, fam_cur: int, fam_max: int
) -> bool:
    """BCS_ChobiCondition_FamAlcoholPercent::Evaluate 0x144d91310."""
    percent = alcohol_percent_int(fam_cur, fam_max)
    return compare_op(cond_op, percent, s32(cond_value))


def fam_alcohol_state_condition(cond_op: int, cond_value: int, fam_state: int) -> bool:
    """BCS_ChobiCondition_FamAlcoholState::Evaluate 0x144d913f0."""
    return compare_op(cond_op, s32(fam_state) & 0xFF, s32(cond_value) & 0xFF)


@dataclass
class ProbeDrink:
    drink_id: int = 0
    alcohol: int = 0
    applied_blessing_count: int = 0
    b_alcohol_follows_bartender: bool = False
    outer: Any = None
    is_enabled: bool = True
    is_special: bool = False
    draw_only_by_transform: bool = False
    internal_id: int = 0


@dataclass
class ProbeFamState:
    alcohol_current: int = 0
    alcohol_prev: int = 0
    alcohol_max: int = 0
    ratio: float = 0.0
    state: int = 0


@dataclass
class ProbeBartender:
    drinker_status: Optional[ProbeFamState] = None


@dataclass
class ProbeCtx:
    bartender: Optional[ProbeBartender] = None
    blessing_counts: Dict[int, int] = field(default_factory=dict)
    next_internal_id: int = 0
    snapshot_valid: bool = False
    snapshot_key: Any = None
    snapshot_value: int = 0


@dataclass
class ProbeFamRule:
    required_unlocked_special_drink_count: int = 0
    required_fam_alcohol_percent: int = 0
    required_unlocked_drink_ids: List[Optional[int]] = field(default_factory=list)


def unlocked_gate(rule: ProbeFamRule, unlocked: Sequence[Optional[ProbeDrink]]) -> bool:
    """0x144dce0f0 unlocked-drinks gate (modelled over ProbeDrink objects)."""
    req_count = s32(rule.required_unlocked_special_drink_count)
    req_drinks = rule.required_unlocked_drink_ids
    if req_count <= 0 and len(req_drinks) == 0:
        return True
    if req_count > 0:
        ids = set()
        for drink in unlocked:
            if drink is None:
                continue
            if (
                drink.is_enabled
                and drink.is_special
                and not drink.draw_only_by_transform
            ):
                ids.add(s32(drink.drink_id))
        if len(ids) < req_count:
            return False
    for required_id in req_drinks:
        if required_id is None:
            return False
        if not any(
            d is not None and s32(d.drink_id) == s32(required_id) for d in unlocked
        ):
            return False
    return True


def fam_skill_gate(
    rule: ProbeFamRule,
    unlocked: Sequence[Optional[ProbeDrink]],
    fam_cur: int,
    fam_max: int,
    bypass_percent_flag: bool,
) -> bool:
    """0x144dcda50 Fam-skill eligibility gate.

    arg5 (caller stack [rsp+0x20] = al from 0x144de6360(ctx,item)) is a
    membership-test result; when true the percent requirement is skipped.
    """
    if not unlocked_gate(rule, unlocked):
        return False
    if bypass_percent_flag:
        return True
    pct = s32(rule.required_fam_alcohol_percent)
    if pct <= 0:
        return True
    maximum = s32(fam_max)
    if maximum <= 0:
        return False
    return s64(s64(s32(fam_cur)) * 100) >= s64(s64(pct) * s64(maximum))


def fam_state_set(fam: ProbeFamState, new_cur: int, keep_prev: bool) -> None:
    """0x144dab010 SetCurrentAlcoholInternal."""
    old_cur = s32(fam.alcohol_current)
    fam.alcohol_prev = old_cur
    new_val = s32(new_cur)
    cur = new_val if new_val > 0 else 0
    fam.alcohol_current = cur
    if not keep_prev:
        fam.alcohol_prev = cur
    maximum = s32(fam.alcohol_max)
    if maximum > 0:
        ratio = f32(f32(float(cur)) / f32(float(maximum)))
        ratio = min(ratio, 1.0)
        fam.ratio = ratio
        if ratio > f32(0.6):
            fam.state = 2
        elif ratio > f32(0.2):
            fam.state = 1
        else:
            fam.state = 0
    else:
        fam.ratio = 0.0
        fam.state = 0


def snapshot_set(ctx: ProbeCtx, key: Any, value: int) -> None:
    """0x144df6d40: weakptr ctx+0x3e8=key, int32 ctx+0x3f0=max(value,0)."""
    ctx.snapshot_valid = True
    ctx.snapshot_key = key
    ctx.snapshot_value = max(s32(value), 0)


def snapshot_clear(ctx: ProbeCtx, key: Any) -> None:
    """0x144dedad0: clear if weakptr invalid or Get()==key."""
    if (not ctx.snapshot_valid) or ctx.snapshot_key == key:
        ctx.snapshot_valid = False
        ctx.snapshot_key = None
        ctx.snapshot_value = 0


def snapshot_set_stale(ctx: ProbeCtx) -> None:
    """Model GC invalidation of the weakptr (IsValid(ctx+0x3e8) == false)."""
    ctx.snapshot_valid = False
    ctx.snapshot_key = None


def halve_ability_activate(ctx: ProbeCtx, ability_key: Any) -> None:
    """BCS_FamSkillAbility_HalveFamAlcoholAstequila::Activate 0x144dd2790."""
    if ctx.bartender is None or ctx.bartender.drinker_status is None:
        return
    fam = ctx.bartender.drinker_status
    halved = trunc_div2_i32(fam.alcohol_current)
    fam_state_set(fam, halved, keep_prev=True)
    snapshot_set(ctx, ability_key, fam.alcohol_current)


def halve_ability_deactivate(ctx: ProbeCtx, ability_key: Any) -> None:
    """0x144dd2910 -> 0x144dedad0(ctx, key=this)."""
    if ctx.bartender is None or ctx.bartender.drinker_status is None:
        return
    snapshot_clear(ctx, ability_key)


def drink_blessing_count(ctx: ProbeCtx, drink_id: int) -> int:
    """0x144df1060 TMap lookup ctx+0x178[DrinkID]; missing -> 0."""
    return s32(ctx.blessing_counts.get(s32(drink_id), 0))


def follows_bartender_alcohol(ctx: ProbeCtx, drink: Optional[ProbeDrink]) -> bool:
    """0x144deb320 bAlcoholFollowsBartender consumer; returns True if wrote."""
    if drink is None:
        return False
    if not drink.b_alcohol_follows_bartender:
        return False
    if drink.outer is not ctx:
        return False
    if ctx.bartender is None or ctx.bartender.drinker_status is None:
        return False
    if ctx.snapshot_valid:
        base = ctx.snapshot_value
    else:
        base = ctx.bartender.drinker_status.alcohol_current
    count = s32(drink.applied_blessing_count)
    capped = count if count < 16 else 16
    shift = capped if capped > 0 else 0
    factor = s32(1 << shift)
    product = s64(s64(factor) * s64(s32(base)))
    clamped = max(min(product, 99), -99)
    drink.alcohol = s32(clamped)
    return True


def duplicate_runtime_drink(ctx: ProbeCtx, template: Optional[ProbeDrink]) -> Optional[ProbeDrink]:
    """0x144df2a60 DuplicateRuntimeDrink + Blessing doubling pre-step."""
    if template is None:
        return None
    copy = ProbeDrink(
        drink_id=template.drink_id,
        alcohol=s32(template.alcohol),
        applied_blessing_count=s32(template.applied_blessing_count),
        b_alcohol_follows_bartender=template.b_alcohol_follows_bartender,
        outer=ctx,
        is_enabled=template.is_enabled,
        is_special=template.is_special,
        draw_only_by_transform=template.draw_only_by_transform,
        internal_id=s32(ctx.next_internal_id),
    )
    ctx.next_internal_id = s32(ctx.next_internal_id + 1)
    if copy.outer is ctx:
        map_count = drink_blessing_count(ctx, copy.drink_id)
        target = map_count if map_count < 16 else 16
        count = s32(copy.applied_blessing_count)
        while count < target:
            doubled = s64(s64(s32(copy.alcohol)) * 2)
            copy.alcohol = s32(max(min(doubled, 99), -99))
            count += 1
        copy.applied_blessing_count = count
    return copy


# ---------------------------------------------------------------------------
# Replayable vector suite
# ---------------------------------------------------------------------------
def run_model_vectors() -> Dict[str, Any]:
    vectors: List[Dict[str, Any]] = []

    def add(vid: str, unit: str, inputs: Any, expected: Any, actual: Any) -> None:
        vectors.append(
            {
                "id": vid,
                "unit": unit,
                "inputs": inputs,
                "expected": expected,
                "actual": actual,
                "ok": actual == expected,
            }
        )

    # --- ECBS_CompareOp / comparator -------------------------------------
    for i, (op, lhs, rhs, exp) in enumerate(
        [
            (0, 5, 5, True),
            (0, 4, 5, False),
            (1, 4, 5, True),
            (1, 5, 5, False),
            (2, 4, 5, True),
            (2, 5, 5, False),
            (2, -1, 0, True),
            (3, 5, 5, True),
            (3, 6, 5, False),
            (4, 6, 5, True),
            (4, 5, 5, False),
            (5, 5, 5, True),
            (5, 4, 5, False),
            (6, 5, 5, False),
            (7, 5, 5, False),
            (255, 5, 5, False),
        ]
    ):
        add(
            f"cmp_{i:02d}",
            "compare_op",
            {"op": op, "lhs": lhs, "rhs": rhs},
            exp,
            compare_op(op, lhs, rhs),
        )

    # --- FamAlcoholPercent condition -------------------------------------
    pct_cases = [
        (5, 50, 50, 100, True),
        (5, 50, 49, 100, False),
        (0, 33, 1, 3, True),
        (0, 33, 2, 3, False),
        (5, 0, -5, 100, True),
        (5, 0, 5, 0, True),
        (5, 1, 5, 0, False),
        (5, 50, 50, 0, False),
        (5, 50, 200, 100, True),
        (2, 50, 50, 100, False),
        (3, 50, 50, 100, True),
        (4, 50, 50, 100, False),
        (6, 50, 50, 100, False),
        (5, 50, 100, 100, True),
    ]
    for i, (op, val, cur, mx, exp) in enumerate(pct_cases):
        add(
            f"u02_pct_{i:02d}",
            "fam_alcohol_percent_condition",
            {"op": op, "value": val, "cur": cur, "max": mx},
            exp,
            fam_alcohol_percent_condition(op, val, cur, mx),
        )

    # --- FamAlcoholState condition ---------------------------------------
    state_cases = [
        (0, 2, 2, True),
        (5, 2, 2, True),
        (2, 2, 1, True),
        (4, 1, 2, True),
        (4, 2, 1, False),
        (0, 0, 0, True),
    ]
    for i, (op, val, state, exp) in enumerate(state_cases):
        add(
            f"u02_state_{i:02d}",
            "fam_alcohol_state_condition",
            {"op": op, "value": val, "state": state},
            exp,
            fam_alcohol_state_condition(op, val, state),
        )

    # --- Unlocked gate ----------------------------------------------------
    def d(drink_id: int, **kw: Any) -> ProbeDrink:
        base = dict(
            drink_id=drink_id,
            is_enabled=True,
            is_special=True,
            draw_only_by_transform=False,
        )
        base.update(kw)
        return ProbeDrink(**base)

    unlocked_cases = [
        ("u02_unlock_empty", ProbeFamRule(0, 50, []), [], True),
        ("u02_unlock_one", ProbeFamRule(1, 50, []), [d(120, draw_only_by_transform=True)], True),
        ("u02_unlock_drawonly", ProbeFamRule(1, 50, []), [d(120, draw_only_by_transform=True), d(121, draw_only_by_transform=True)], True),
        ("u02_unlock_need2_dup", ProbeFamRule(2, 50, []), [d(120), d(120)], False),
        ("u02_unlock_need2_ok", ProbeFamRule(2, 50, []), [d(120), d(121)], True),
        ("u02_unlock_non_special", ProbeFamRule(1, 50, []), [d(120, is_special=False)], False),
        ("u02_unlock_disabled", ProbeFamRule(1, 50, []), [d(120, is_enabled=False)], False),
        ("u02_req_drink_present", ProbeFamRule(0, 50, [120]), [d(120, is_enabled=False)], True),
        ("u02_req_drink_missing", ProbeFamRule(0, 50, [120]), [d(20)], False),
        ("u02_req_drink_unresolved", ProbeFamRule(0, 50, [None]), [d(120)], False),
    ]
    # Fix the first two "one"/"drawonly" vectors: with one draw-only entry the
    # unique special count is 0, so req_count=1 must be False; a non-draw-only
    # special entry is required for True.  Keep vectors explicit and correct.
    unlocked_cases[1] = ("u02_unlock_drawonly_only_false", ProbeFamRule(1, 50, []), [d(120, draw_only_by_transform=True)], False)
    unlocked_cases[2] = ("u02_unlock_mixed_true", ProbeFamRule(1, 50, []), [d(120, draw_only_by_transform=True), d(121)], True)
    for vid, rule, unlocked, exp in unlocked_cases:
        add(
            vid,
            "unlocked_gate",
            {
                "req_special": rule.required_unlocked_special_drink_count,
                "req_drinks": rule.required_unlocked_drink_ids,
                "unlocked": [
                    {
                        "id": x.drink_id,
                        "enabled": x.is_enabled,
                        "special": x.is_special,
                        "draw_only": x.draw_only_by_transform,
                    }
                    for x in unlocked
                ],
            },
            exp,
            unlocked_gate(rule, unlocked),
        )

    # --- Fam-skill gate (U02) ---------------------------------------------
    gate_unlocked = [d(120, draw_only_by_transform=True)]
    gate_cases = [
        ("u02_gate_50_ge", 50, 50, 100, False, True),
        ("u02_gate_49_lt", 50, 49, 100, False, False),
        ("u02_gate_100_ge", 50, 100, 100, False, True),
        ("u02_gate_200_ge", 50, 200, 100, False, True),
        ("u02_gate_pct0", 0, 0, 0, False, True),
        ("u02_gate_pct_neg", -5, 0, 0, False, True),
        ("u02_gate_max0", 50, 0, 0, False, False),
        ("u02_gate_cur_neg", 50, -1, 100, False, False),
        ("u02_gate_bypass", 100, 0, 100, True, True),
        ("u02_gate_max_neg", 50, 50, -100, False, False),
        ("u02_gate_pct1_lt", 1, 0, 1, False, False),
        ("u02_gate_pct1_ge", 1, 1, 1, False, True),
        ("u02_gate_0006_eq", 50, 60, 120, False, True),
        ("u02_gate_0006_lt", 50, 59, 120, False, False),
    ]
    for vid, pct, cur, mx, bypass, exp in gate_cases:
        rule = ProbeFamRule(0, pct, [120])
        add(
            vid,
            "fam_skill_gate",
            {"pct": pct, "cur": cur, "max": mx, "bypass": bypass},
            exp,
            fam_skill_gate(rule, gate_unlocked, cur, mx, bypass),
        )
    # Gate must still fail when unlocked gate fails even with bypass/pct<=0.
    add(
        "u02_gate_unlocked_fail_bypass",
        "fam_skill_gate",
        {"pct": 100, "cur": 0, "max": 100, "bypass": True, "unlocked": []},
        False,
        fam_skill_gate(ProbeFamRule(0, 100, [120]), [], 0, 100, True),
    )
    # Rule 0006 exact cooked data: req_special=0, required=[120], pct=50.
    add(
        "u02_gate_0006_cooked_data_equality",
        "fam_skill_gate",
        {"rule": "0006", "pct": 50, "cur": 60, "max": 120, "unlocked": [120]},
        True,
        fam_skill_gate(ProbeFamRule(0, 50, [120]), [d(120, draw_only_by_transform=True)], 60, 120, False),
    )

    # --- Fam state setter thresholds --------------------------------------
    def setter_case(cur: int, mx: int, new_cur: int, keep_prev: bool) -> Dict[str, Any]:
        fam = ProbeFamState(alcohol_current=cur, alcohol_max=mx)
        fam_state_set(fam, new_cur, keep_prev)
        return {
            "cur": fam.alcohol_current,
            "prev": fam.alcohol_prev,
            "state": fam.state,
            "ratio": fam.ratio,
        }

    setter_cases = [
        ("state_40pct", 10, 100, 40, False, {"cur": 40, "prev": 40, "state": 1, "ratio": f32(0.4)}),
        ("state_61pct", 10, 100, 61, False, {"cur": 61, "prev": 61, "state": 2, "ratio": f32(0.61)}),
        ("state_60pct_strict", 10, 100, 60, False, {"cur": 60, "prev": 60, "state": 1, "ratio": f32(0.6)}),
        ("state_20pct_strict", 10, 100, 20, False, {"cur": 20, "prev": 20, "state": 0, "ratio": f32(0.2)}),
        ("state_21pct", 10, 100, 21, False, {"cur": 21, "prev": 21, "state": 1, "ratio": f32(0.21)}),
        ("state_clamp_neg", 80, 100, -5, False, {"cur": 0, "prev": 0, "state": 0, "ratio": 0.0}),
        ("state_max0", 80, 0, 30, False, {"cur": 30, "prev": 30, "state": 0, "ratio": 0.0}),
        ("state_cap_ratio", 10, 100, 150, False, {"cur": 150, "prev": 150, "state": 2, "ratio": 1.0}),
        ("state_keep_prev_true", 80, 100, 30, True, {"cur": 30, "prev": 80, "state": 1, "ratio": f32(0.3)}),
        ("state_keep_prev_false", 80, 100, 30, False, {"cur": 30, "prev": 30, "state": 1, "ratio": f32(0.3)}),
        ("state_max_neg", 80, -100, 30, False, {"cur": 30, "prev": 30, "state": 0, "ratio": 0.0}),
    ]
    for vid, cur, mx, new_cur, keep, exp in setter_cases:
        add(
            vid,
            "fam_state_set",
            {"cur": cur, "max": mx, "new": new_cur, "keep_prev": keep},
            exp,
            setter_case(cur, mx, new_cur, keep),
        )

    # --- Halve + snapshot lifecycle ---------------------------------------
    def make_ctx(cur: int = 80, mx: int = 100) -> ProbeCtx:
        return ProbeCtx(bartender=ProbeBartender(drinker_status=ProbeFamState(alcohol_current=cur, alcohol_max=mx)))

    ctx = make_ctx(51, 100)
    fam = ctx.bartender.drinker_status
    halve_ability_activate(ctx, "halve#1")
    add(
        "halve_51",
        "halve_activate",
        {"cur": 51},
        {"cur": 25, "prev": 51, "snapshot_valid": True, "snapshot_value": 25},
        {
            "cur": fam.alcohol_current,
            "prev": fam.alcohol_prev,
            "snapshot_valid": ctx.snapshot_valid,
            "snapshot_value": ctx.snapshot_value,
        },
    )
    drink = ProbeDrink(
        drink_id=120,
        alcohol=1,
        applied_blessing_count=0,
        b_alcohol_follows_bartender=True,
        outer=ctx,
    )
    fam_state_set(fam, 80, keep_prev=False)  # live value changes after activation
    follows_bartender_alcohol(ctx, drink)
    add(
        "snapshot_overrides_live_cur",
        "halve_snapshot_consumer",
        {"snapshot": 25, "live_after": 80, "blessings": 0, "template_alcohol": 1},
        25,
        drink.alcohol,
    )
    halve_ability_deactivate(ctx, "other#2")
    add(
        "snapshot_kept_for_other_key",
        "snapshot_clear",
        {"key": "other#2"},
        {"snapshot_valid": True, "snapshot_value": 25},
        {"snapshot_valid": ctx.snapshot_valid, "snapshot_value": ctx.snapshot_value},
    )
    halve_ability_deactivate(ctx, "halve#1")
    follows_bartender_alcohol(ctx, drink)
    add(
        "snapshot_cleared_uses_live",
        "halve_snapshot_consumer",
        {"snapshot_valid": False, "live": 80, "blessings": 0},
        80,
        drink.alcohol,
    )
    add(
        "snapshot_cleared_state",
        "snapshot_clear",
        {"key": "halve#1"},
        {"snapshot_valid": False, "snapshot_value": 0},
        {"snapshot_valid": ctx.snapshot_valid, "snapshot_value": ctx.snapshot_value},
    )
    ctx2 = make_ctx(1, 100)
    halve_ability_activate(ctx2, "halve#1")
    add(
        "halve_1_to_0",
        "halve_activate",
        {"cur": 1},
        {"cur": 0, "snapshot_value": 0},
        {"cur": ctx2.bartender.drinker_status.alcohol_current, "snapshot_value": ctx2.snapshot_value},
    )
    add(
        "halve_neg_trunc_then_clamp",
        "halve_activate",
        {"cur": -3},
        {"cur": 0, "prev": -3, "snapshot_value": 0},
        (lambda c: (
            halve_ability_activate(c, "k"),
            {
                "cur": c.bartender.drinker_status.alcohol_current,
                "prev": c.bartender.drinker_status.alcohol_prev,
                "snapshot_value": c.snapshot_value,
            },
        )[1])(make_ctx(-3, 100)),
    )
    add(
        "trunc_div2_values",
        "trunc_div2",
        {"inputs": [5, 1, 0, -1, -3, -4]},
        [2, 0, 0, 0, -1, -2],
        [trunc_div2_i32(x) for x in (5, 1, 0, -1, -3, -4)],
    )
    # Stale weakptr: clearer clears and consumer falls back to live.
    ctx3 = make_ctx(40, 100)
    halve_ability_activate(ctx3, "halve#1")
    snapshot_set_stale(ctx3)
    snapshot_clear(ctx3, "halve#1")
    add(
        "snapshot_stale_clears",
        "snapshot_clear",
        {"weak_valid": False},
        {"snapshot_valid": False, "snapshot_value": 0},
        {"snapshot_valid": ctx3.snapshot_valid, "snapshot_value": ctx3.snapshot_value},
    )
    # Old key deactivate must not clear a newer ability's snapshot.
    ctx4 = make_ctx(40, 100)
    halve_ability_activate(ctx4, "halve#1")
    fam_state_set(ctx4.bartender.drinker_status, 63, False)
    halve_ability_activate(ctx4, "halve#2")
    halve_ability_deactivate(ctx4, "halve#1")
    add(
        "snapshot_reactivation_old_key_no_clear",
        "snapshot_clear",
        {"cur_before": 63, "activate": ["#1", "#2"], "deactivate": "#1"},
        {"snapshot_valid": True, "snapshot_value": 31},
        {"snapshot_valid": ctx4.snapshot_valid, "snapshot_value": ctx4.snapshot_value},
    )

    # --- bAlcoholFollowsBartender formula ---------------------------------
    fb_cases = [
        ("fb_live_37_b0", 37, 0, 200, True, True, 37),
        ("fb_live_37_b1", 37, 1, 200, True, True, 74),
        ("fb_live_37_b2_clamp", 37, 2, 200, True, True, 99),
        ("fb_zero_base", 0, 5, 200, True, True, 0),
        ("fb_neg_base", -5, 0, 200, True, True, -5),
        ("fb_neg_clamp", -50, 2, 200, True, True, -99),
        ("fb_bless16_clamp", 1, 16, 200, True, True, 99),
        ("fb_bless17_saturates16", 1, 17, 200, True, True, 99),
        ("fb_bless_neg_clamped0", 10, -3, 200, True, True, 10),
        ("fb_b3_base10", 10, 3, 200, True, True, 80),
        ("fb_b4_clamp", 10, 4, 200, True, True, 99),
    ]
    for vid, base, bless, _mx, follows, outer_ok, exp in fb_cases:
        c = make_ctx(base, 200)
        dr = ProbeDrink(
            drink_id=120,
            alcohol=1,
            applied_blessing_count=bless,
            b_alcohol_follows_bartender=follows,
            outer=c if outer_ok else object(),
        )
        wrote = follows_bartender_alcohol(c, dr)
        add(
            vid,
            "follows_bartender_alcohol",
            {"base": base, "blessings": bless, "follows": follows, "outer_ok": outer_ok},
            {"wrote": True, "alcohol": exp},
            {"wrote": wrote, "alcohol": dr.alcohol},
        )
    # Guard vectors: no write, alcohol unchanged.
    for vid, follows, outer_ok, bartender_ok, status_ok in [
        ("fb_guard_flag_false", False, True, True, True),
        ("fb_guard_outer_mismatch", True, False, True, True),
        ("fb_guard_no_bartender", True, True, False, True),
        ("fb_guard_no_drinker_status", True, True, True, False),
    ]:
        c = make_ctx(20, 100)
        if not bartender_ok:
            c.bartender = None
        elif not status_ok:
            c.bartender.drinker_status = None
        dr = ProbeDrink(
            drink_id=20,
            alcohol=7,
            applied_blessing_count=2,
            b_alcohol_follows_bartender=follows,
            outer=c if outer_ok else object(),
        )
        wrote = follows_bartender_alcohol(c, dr)
        add(
            vid,
            "follows_bartender_alcohol",
            {"follows": follows, "outer_ok": outer_ok, "bartender": bartender_ok, "status": status_ok},
            {"wrote": False, "alcohol": 7},
            {"wrote": wrote, "alcohol": dr.alcohol},
        )
    # Snapshot with blessing count: 25 * (1<<2) = 100 -> clamp 99.
    c = make_ctx(80, 100)
    halve_ability_activate(c, "halve#1")  # snapshot 40
    dr = ProbeDrink(
        drink_id=120,
        alcohol=1,
        applied_blessing_count=2,
        b_alcohol_follows_bartender=True,
        outer=c,
    )
    follows_bartender_alcohol(c, dr)
    add(
        "fb_snapshot_40_b2_clamp99",
        "follows_bartender_alcohol",
        {"snapshot": 40, "blessings": 2},
        {"wrote": True, "alcohol": 99},
        {"wrote": True, "alcohol": dr.alcohol},
    )

    # --- Runtime copy + Blessing doubling pre-step -------------------------
    c = make_ctx(0, 100)
    tmpl = ProbeDrink(drink_id=10, alcohol=1, applied_blessing_count=0)
    copy0 = duplicate_runtime_drink(c, tmpl)
    add(
        "copy_basic",
        "duplicate_runtime_drink",
        {"drink_id": 10, "alcohol": 1, "count": 0},
        {"internal_id": 0, "alcohol": 1, "count": 0, "template_alcohol": 1},
        {
            "internal_id": copy0.internal_id,
            "alcohol": copy0.alcohol,
            "count": copy0.applied_blessing_count,
            "template_alcohol": tmpl.alcohol,
        },
    )
    add("copy_null", "duplicate_runtime_drink", {"template": None}, None, duplicate_runtime_drink(c, None))

    def copy_case(ctx_bless: Dict[int, int], drink_id: int, alcohol: int, count: int) -> Dict[str, Any]:
        cc = make_ctx(0, 100)
        cc.blessing_counts = dict(ctx_bless)
        t = ProbeDrink(drink_id=drink_id, alcohol=alcohol, applied_blessing_count=count)
        cp = duplicate_runtime_drink(cc, t)
        return {
            "id": cp.internal_id,
            "alcohol": cp.alcohol,
            "count": cp.applied_blessing_count,
            "template_alcohol": t.alcohol,
            "template_count": t.applied_blessing_count,
        }

    copy_cases = [
        ("copy_bless0", {}, 10, 1, 0, {"id": 0, "alcohol": 1, "count": 0, "template_alcohol": 1, "template_count": 0}),
        ("copy_bless2_from0", {10: 2}, 10, 1, 0, {"id": 0, "alcohol": 4, "count": 2, "template_alcohol": 1, "template_count": 0}),
        ("copy_bless2_from1", {10: 2}, 10, 5, 1, {"id": 0, "alcohol": 10, "count": 2, "template_alcohol": 5, "template_count": 1}),
        ("copy_bless20_cap16_clamp99", {10: 20}, 10, 1, 0, {"id": 0, "alcohol": 99, "count": 16, "template_alcohol": 1, "template_count": 0}),
        ("copy_neg_double", {10: 2}, 10, -10, 0, {"id": 0, "alcohol": -40, "count": 2, "template_alcohol": -10, "template_count": 0}),
        ("copy_neg_clamp_per_step", {10: 2}, 10, -60, 0, {"id": 0, "alcohol": -99, "count": 2, "template_alcohol": -60, "template_count": 0}),
        ("copy_partial_counts", {10: 5}, 10, 30, 2, {"id": 0, "alcohol": 99, "count": 5, "template_alcohol": 30, "template_count": 2}),
        ("copy_no_change_when_at_cap", {10: 3}, 10, 7, 4, {"id": 0, "alcohol": 7, "count": 4, "template_alcohol": 7, "template_count": 4}),
    ]
    for vid, bmap, did, alc, cnt, exp in copy_cases:
        add(
            vid,
            "duplicate_runtime_drink",
            {"map": bmap, "drink_id": did, "alcohol": alc, "count": cnt},
            exp,
            copy_case(bmap, did, alc, cnt),
        )
    # Combined 0120 flow: blessing map 2, template alcohol 1, Halve snapshot 25.
    c = make_ctx(50, 100)
    halve_ability_activate(c, "halve#1")  # cur 25, snapshot 25
    c.blessing_counts = {120: 2}
    t120 = ProbeDrink(
        drink_id=120,
        alcohol=1,
        applied_blessing_count=0,
        b_alcohol_follows_bartender=True,
    )
    cp120 = duplicate_runtime_drink(c, t120)
    pre_alcohol = cp120.alcohol
    pre_count = cp120.applied_blessing_count
    follows_bartender_alcohol(c, cp120)
    add(
        "combined_0120_halve_bless2_snapshot25",
        "combined_runtime_copy",
        {"halve_cur": 50, "blessing_map": 2, "template_alcohol": 1},
        {"pre_step_alcohol": 4, "pre_step_count": 2, "final_alcohol": 99},
        {"pre_step_alcohol": pre_alcohol, "pre_step_count": pre_count, "final_alcohol": cp120.alcohol},
    )

    passed = sum(1 for v in vectors if v["ok"])
    return {
        "total": len(vectors),
        "passed": passed,
        "failed": len(vectors) - passed,
        "vectors": vectors,
    }


# ---------------------------------------------------------------------------
# Shipping-exe verification
# ---------------------------------------------------------------------------
def verify_exe(exe_path: Path) -> Dict[str, Any]:
    img = PeImage(exe_path)
    checks: List[Dict[str, Any]] = []

    def chk(group: str, name: str, expected: Any, actual: Any, detail: str = "") -> None:
        checks.append(
            {
                "group": group,
                "name": name,
                "expected": expected,
                "actual": actual,
                "ok": expected == actual,
                "detail": detail,
            }
        )

    chk("exe", "sha256", EXE_SHA256, img.sha256)
    chk("exe", "size", EXE_SIZE, img.size)
    chk("exe", "image_base", IMAGE_BASE, img.image_base)

    for a in ANCHORS:
        va = int(a["va"], 16)
        expected = a["hex"]
        actual = img.read(va, len(expected) // 2).hex()
        chk("anchor", a["name"], expected, actual, a["role"])

    # Jump-table rel32 entries resolve to the six compare cases.
    rel = [struct.unpack("<i", img.read(JUMP_TABLE_VA + 4 * i, 4))[0] for i in range(6)]
    targets = [img.image_base + r for r in rel]
    chk("jump_table", "cmp_op_targets", JUMP_TABLE_EXPECTED, targets)
    # Each case starts with `cmp rdx,r8` (49 3b d0) followed by setcc.
    setcc = {
        0: "0f94c0c3",  # sete al; ret
        1: "0f95c0c3",  # setne al; ret
        2: "0f9cc0c3",  # setl al; ret
        3: "0f9ec0c3",  # setle al; ret
        4: "0f9fc0c3",  # setg al; ret
        5: "0f9dc0c3",  # setge al; ret
    }
    for i, tgt in enumerate(JUMP_TABLE_EXPECTED):
        body = img.read(tgt, 7).hex()
        chk("jump_table", f"case_{i}_body", "493bd0" + setcc[i], body)

    for rec in PROPERTY_RECORD_CHECKS:
        va = int(rec["record_va"], 16)
        first8 = img.read(va, 8).hex()
        chk("property_record", f"{rec['class']}.{rec['property']}.first8", rec["first8"], first8)
        if rec["kind"] == "bool":
            thunk_ptr = img.qword(va + 0x38)
            expected_ptr = int(rec["thunk_va"], 16)
            chk(
                "property_record",
                f"{rec['class']}.{rec['property']}.thunk_ptr",
                expected_ptr,
                thunk_ptr,
            )
            # Setter thunk writes the byte offset encoded in its own bytes:
            # c6 41 <imm8 offset> 01 c3 (modrm 0x41 = [rcx+disp8]).
            tb = img.read(expected_ptr, 5)
            expected_tb = bytes([0xC6, 0x41, rec["offset"], 0x01, 0xC3])
            chk(
                "property_record",
                f"{rec['class']}.{rec['property']}.thunk_bytes",
                expected_tb.hex(),
                tb.hex(),
            )
            chk(
                "property_record",
                f"{rec['class']}.{rec['property']}.thunk_offset",
                rec["offset"],
                tb[2],
            )
        else:
            encoded = img.word(va + 0x32)
            chk(
                "property_record",
                f"{rec['class']}.{rec['property']}.encoded_offset",
                rec["offset"],
                encoded,
            )

    for slot in VTABLE_SLOT_CHECKS:
        vt = int(slot["vtable"], 16)
        va = vt + int(slot["slot"]) * 8
        actual = img.qword(va)
        chk(
            "vtable_slot",
            f"{slot['class']}.slot{slot['slot']}",
            int(slot["expected"], 16),
            actual,
            f"{slot['role']} at {va:#x}",
        )

    for fc in FLOAT_CONSTANT_CHECKS:
        va = int(fc["va"], 16)
        actual = img.read(va, 4).hex()
        chk("float_constant", f"{fc['va']}_{fc['role']}", fc["hex"], actual)
        val = struct.unpack("<f", bytes.fromhex(actual))[0]
        chk("float_constant", f"{fc['va']}_value", fc["value"], val)

    for cn in CLASS_NAME_CHECKS:
        va = int(cn["va"], 16)
        expected = (cn["name"] + "\x00").encode("utf-16-le").hex()
        actual = img.read(va, len(expected) // 2).hex()
        chk("class_name", f"{cn['name']}@{cn['va']}", expected, actual)

    passed = sum(1 for c in checks if c["ok"])
    return {
        "exe_path": str(exe_path),
        "sha256": img.sha256,
        "size": img.size,
        "image_base": img.image_base,
        "checks_total": len(checks),
        "checks_passed": passed,
        "checks_failed": len(checks) - passed,
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Evidence document
# ---------------------------------------------------------------------------
CONSUMER_SCAN_ROWS = [
    {
        "function": "0x144deb320",
        "role": "confirmed bAlcoholFollowsBartender (+0x60) consumer",
        "evidence": "byte[drink+0x60]!=0 && drink.outer[+0x20]==ctx && ctx[+0xb8]->[+0x340] nonnull; reads +0xac AppliedBlessingCount; writes +0x4c Alcohol; returns bool",
    },
    {
        "function": "0x144c60190",
        "role": "unrelated class",
        "evidence": "test byte[rdi+0x60],1 (bit0 test); [rdi+0x48] weakptr IsValid and [rdi+0x50] object ptr -> layout differs",
    },
    {
        "function": "0x144ccf7b0",
        "role": "unrelated class",
        "evidence": "cmp byte[rcx+0x60],0 after IsValid(rcx+0x50) weakptr check -> layout differs",
    },
    {
        "function": "0x144d55d60",
        "role": "unrelated class",
        "evidence": "weakptr at +0x50 (0x141504aa0 Get) + int at +0x64 -> layout differs",
    },
    {
        "function": "0x144d56180",
        "role": "unrelated class",
        "evidence": "same struct as 0x144d55d60 (weakptr +0x50, byte +0x60, int +0x64); sets byte +0x60=1",
    },
    {
        "function": "0x144da2060",
        "role": "value-struct field copy helper",
        "evidence": "copies fields at +0x40/+0x50 via 0x14115e910, byte +0x60, qword +0x68, bytes +0x70..+0x72 -> different struct layout",
    },
    {
        "function": "0x144da9b50",
        "role": "DrinkerStatus +0x1a8 array element check",
        "evidence": "reads [rsi+0x1a8] elements: byte[elem+0x60], ptr[elem+0x68]->bytes[+0xa3]/[+0xa4]; rsi also holds DrinkerStatus +0x124/+0x12c/+0x1a0/+0x1c8 -> different struct",
    },
    {
        "function": "0x144dcefc0",
        "role": "unrelated class duplicate/clone",
        "evidence": "duplicates via 0x1414efa90 and stores weakptr at [copy+0x64]; DrinkDataAsset has Icon at +0x68 -> layout differs",
    },
    {
        "function": "0x144dfe140",
        "role": "unrelated state sync",
        "evidence": "toggles/compares byte[rsi+0x60] with a bool arg and writes it 0/1; not a data-asset read",
    },
    {
        "function": "0x144e19060",
        "role": "unrelated subsystem path",
        "evidence": "reads byte[r14+0x60] in large world/array sync function; r14 is not a BCS_DrinkDataAsset",
    },
    {
        "function": "0x144e1b940",
        "role": "unrelated subsystem path",
        "evidence": "reads byte[rsi+0x60] after calling 0x144e1a3c0; operates on unrelated subsystem structures",
    },
    {
        "function": "0x144e8d0c0",
        "role": "unrelated class",
        "evidence": "class check [obj+0x58]==[0x148842e30] then reads/writes byte[obj+0x60] 0/1",
    },
    {
        "function": "0x144e8d1f0",
        "role": "unrelated class",
        "evidence": "same class check [obj+0x58]==[0x148842e30] then returns/clears byte[obj+0x60]",
    },
]


def build_evidence(verify: Dict[str, Any], vectors: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "schema": "p15_agent10_u02_u10_evidence_v1",
        "task": "p15",
        "helper": "agent-10",
        "base_branch": "agent-20/p15",
        "source_exe": {
            "name": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
            "sha256": EXE_SHA256,
            "size": EXE_SIZE,
            "image_base": "0x140000000",
        },
        "summary": {
            "U02": "resolved in shipping exe: Fam-skill eligibility gate 0x144dcda50 compares (int64)cur*100 >= (int64)RequiredFamAlcoholPercent(+0x150)*max with cur=[Fam+0x124], max=[Fam+0x12c]; EventScript condition 0x144d91310 uses integer trunc percent against Op(+0x38)/Value(+0x3c) with ECBS_CompareOp 0..5.",
            "U10": "resolved in shipping exe: 0x144deb320 recomputes runtime drink copy Alcohol(+0x4c) for bAlcoholFollowsBartender(+0x60) drinks as clamp((1<<clamp(AppliedBlessingCount(+0xac),0,16))*base, -99, 99), base = ctx[+0x3e8] weakptr valid ? ctx[+0x3f0] snapshot : Bartender(ctx[+0xb8])->DrinkerStatus(+0x340)->AlcoholCurrent(+0x124). Snapshot is written only by Halve ability activate 0x144dd2790 via 0x144df6d40(ctx, ability, post-halve cur) and cleared only by its deactivate 0x144dd2910 via 0x144dedad0 or ctx reset.",
            "scope_note": "Helper recovered native consumers/formulas; owner bar_rules.h/cpp integration remains agent-20's edit (helper did not touch owner files).",
        },
        "units": {
            "U02": {
                "old_status": "blocked",
                "new_status": "resolved",
                "confidence": "high (exact shipping-exe bytes + reflection records + cooked data fields; runtime breakpoint not run)",
                "consumers": [
                    {
                        "name": "BCS_FamSkillItemDataAsset eligibility gate",
                        "va": "0x144dcda50",
                        "args": "rcx=item(BCS_FamSkillItemDataAsset), rdx=unlocked TArray<BCS_DrinkDataAsset*>*, r8d=cur, r9d=max, stack arg5=bypass byte (from 0x144de6360(ctx,item) membership result)",
                        "pseudocode": [
                            "if !unlocked_gate_0x144dce0f0(item, unlocked): return false",
                            "if arg5 != 0: return true",
                            "pct = (int32)item[+0x150]  // RequiredFamAlcoholPercent",
                            "if pct <= 0: return true",
                            "if (int32)max <= 0: return false",
                            "return (int64)(int32)cur * 100 >= (int64)pct * (int64)(int32)max  // signed 64-bit imul/cmp/jl",
                        ],
                        "formula": "eligible = unlocked_gate && (arg5 || pct<=0 || (max>0 && s64(cur)*100 >= s64(pct)*max))",
                        "callers": ["0x144df37d2", "0x144df384c", "0x144df64ba", "0x144df6765"],
                        "unlocked_gate": {
                            "va": "0x144dce0f0",
                            "fields": "RequiredUnlockedSpecialDrinkCount=+0x138; RequiredUnlockedDrinks.pointer=+0x140; .count=+0x148; stride=0x28; entry resolves via 0x1414ae5b0/0x1414d5a90 and class-checks BCS_DrinkDataAsset",
                            "pseudocode": [
                                "reqSpecial = (int32)item[+0x138]; reqN = (int32)item[+0x148]",
                                "if reqSpecial <= 0 && reqN == 0: return true",
                                "if reqSpecial > 0:",
                                "  count distinct DrinkID(+0x34) among unlocked entries d where d && d.enabled(+0x30) && d.special(+0x48) && !d.drawOnly(+0x49)  // TSet insert",
                                "  if distinct_count < reqSpecial: return false",
                                "for each RequiredUnlockedDrinks entry (stride 0x28):",
                                "  resolve soft ref; null or class != BCS_DrinkDataAsset -> false",
                                "  if no unlocked entry with [d+0x34]==[reqDrink+0x34]: return false",
                                "return true",
                            ],
                        },
                        "evidence_vectors": "u02_gate_0006_eq / u02_gate_0006_lt / u02_gate_0006_cooked_data_equality",
                    },
                    {
                        "name": "BCS_ChobiCondition_FamAlcoholPercent::Evaluate",
                        "va": "0x144d91310",
                        "vtable": "0x147896fd8",
                        "slot": 84,
                        "fields": "Op=byte[+0x38] (ECBS_CompareOp; ctor default 5=GreaterOrEqual); Value=int32[+0x3c] (ctor default 50); bNegate property exists at schema index 2 but Evaluate does not read it (handling outside Evaluate not inspected)",
                        "pseudocode": [
                            "world = cond->GetWorld(); ctx = 0x144d56780(world); holder = 0x144d56c10(ctx); if !holder or !holder[+0x340]: return false",
                            "fam = holder[+0x340]  // DrinkerStatus",
                            "denom = (int64)(int32)fam[+0x12c]  // AlcoholMax",
                            "percent = 0",
                            "if denom > 0:",
                            "  cur = max((int32)fam[+0x124], 0)  // AlcoholCurrent",
                            "  percent = (int64)cur * 100 / denom  // idiv, trunc toward 0; low 32 bits sign-extended",
                            "return CompareOp((uint8)cond[+0x38], (int64)percent, (int64)(int32)cond[+0x3c])",
                        ],
                        "formula": "percent = denom>0 ? trunc_i64(max(cur,0)*100 / denom) : 0; result = compare(op, percent, value)",
                        "enum": {
                            "ECBS_CompareOp": {
                                "0": "Equal",
                                "1": "NotEqual",
                                "2": "Less",
                                "3": "LessOrEqual",
                                "4": "Greater",
                                "5": "GreaterOrEqual",
                                "6": "ECBS_MAX (>5 returns false)",
                            }
                        },
                    },
                    {
                        "name": "BCS_ChobiCondition_FamAlcoholState::Evaluate",
                        "va": "0x144d913f0",
                        "vtable": "0x1478972e0",
                        "slot": 84,
                        "fields": "Op=byte[+0x38] (ctor word[+0x38]=0 => op 0 Equal, value 0); Value=byte[+0x39]",
                        "pseudocode": [
                            "fam = resolved as above; if null return false",
                            "return CompareOp(byte[cond+0x38], (int64)byte[fam+0x1a0], (int64)byte[cond+0x39])",
                        ],
                    },
                ],
                "comparator": {
                    "va": "0x144d61630",
                    "jump_table": "0x144d6167c",
                    "cases": {"0": "sete", "1": "setne", "2": "setl", "3": "setle", "4": "setg", "5": "setge", ">5": "false"},
                },
                "fam_state_setter": {
                    "va": "0x144dab010",
                    "pseudocode": [
                        "prev[+0x128] = old cur[+0x124]",
                        "cur[+0x124] = max(new, 0)  // signed",
                        "if !keepPrev: prev[+0x128] = cur[+0x124]",
                        "if max[+0x12c] > 0: ratio[+0x130] = min(f32(cur)/f32(max), 1.0f) else ratio=0.0f",
                        "state[+0x1a0] = ratio > 0.6f ? 2 : ratio > 0.2f ? 1 : 0  // float32 strict >",
                        "broadcast 0x141504aa0([this+0x1c8]) and 0x142302eb0([this+0xd0])",
                    ],
                },
                "unresolved_or_out_of_scope": [
                    "bNegate (schema index 2) is not read inside 0x144d91310; where the base condition wrapper applies negation was not traced.",
                    "Semantic label of ctx[+0x10]/[+0x18] TArray queried by 0x144de6360 (the membership test whose result bypasses the percent check) is not confirmed; only the code path is confirmed.",
                    "Rule 0006 cooked data has pct=50 and required=[0120]; the gate formula is recovered, but live Play-In-The-Middle observation of when rule 0006 is evaluated is agent-2/owner scope.",
                ],
            },
            "U10": {
                "old_status": "blocked",
                "new_status": "resolved",
                "confidence": "high (exact shipping-exe bytes + unique writer/clearer xrefs + property records; runtime breakpoint not run)",
                "snapshot_fields": {
                    "ctx_plus_0x3e8": "8-byte TWeakObjectPtr key {index@+0, serial@+4} of the active Halve ability object",
                    "ctx_plus_0x3f0": "int32 snapshot value; set to max(value, 0)",
                    "is_valid_fn": "0x141505fd0 (weakptr valid), get_fn 0x141504aa0",
                },
                "writer": {
                    "name": "HalveFamAlcoholAstequila activate",
                    "va": "0x144dd2790",
                    "vtable": "0x1478c9528",
                    "slot": 148,
                    "pseudocode": [
                        "world = [[this]+0x170](); if !world return",
                        "ctx = 0x144d49b10(world); validate ctx/ctx[+0xb8]/ctx[+0xb8][+0x340] with UE GC checks",
                        "fam = ctx[+0xb8][+0x340]  // Bartender's DrinkerStatus (ctx+0xb8 = Bartender per ctx metadata block 0x1478e2e00..0x1478e3a90; label high-confidence inference)",
                        "halved = trunc_i32(fam[+0x124] / 2)  // cdq/sub/sar => toward zero",
                        "0x144dab010(fam, halved, keepPrev=1)",
                        "snapshot = fam[+0x124] (post-halve clamped >=0)",
                        "0x144df6d40(ctx, key=this, value=snapshot)  // writes weakptr ctx[+0x3e8], int32 ctx[+0x3f0]",
                        "0x144dd3b50(this, arg2)  // base ModifyDrinkDraw activate",
                    ],
                    "unique_xref": "0x144df6d40 has exactly one direct caller: 0x144dd28dd (inside 0x144dd2790)",
                },
                "clearer": {
                    "name": "HalveFamAlcoholAstequila deactivate",
                    "va": "0x144dd2910",
                    "vtable": "0x1478c9528",
                    "slot": 150,
                    "pseudocode": [
                        "0x144dd3bd0(this)  // base deactivate",
                        "resolve ctx via vtable+0x170 -> 0x144d49b10 and validate GC checks; if valid tail-jump 0x144dedad0(ctx, key=this)",
                    ],
                    "clearer_0x144dedad0": "if !IsValid(ctx[+0x3e8]) || Get(ctx[+0x3e8]) == key: qword[ctx+0x3e8]=0 and dword[ctx+0x3f0]=0; else leave untouched",
                },
                "consumer": {
                    "name": "BCS_DrinkDataAsset::bAlcoholFollowsBartender consumer",
                    "va": "0x144deb320",
                    "signature": "bool f(UBCS_MainGameSubsystem* ctx, BCS_DrinkDataAsset* drink)",
                    "pseudocode": [
                        "if !drink return false",
                        "if byte[drink+0x60] == 0 return false           // bAlcoholFollowsBartender",
                        "if [drink+0x20] != ctx return false             // Outer == ctx",
                        "if !ctx[+0xb8] || !ctx[+0xb8][+0x340] return false // Bartender->DrinkerStatus",
                        "if IsValid(ctx[+0x3e8]): base = (int32)ctx[+0x3f0]  // snapshot",
                        "else: base = (int32)ctx[+0xb8][+0x340][+0x124]      // live AlcoholCurrent",
                        "count = (int32)drink[+0xac]                     // AppliedBlessingCount",
                        "capped = min_signed(count, 16)",
                        "shift = max(capped, 0)",
                        "alcohol = clamp64((int64)(int32)(1 << shift) * (int64)(int32)base, -99, 99)",
                        "drink[+0x4c] = (int32)alcohol                   // Alcohol",
                        "return true",
                    ],
                    "formula": "alcohol = clamp_i64((1 << clamp(AppliedBlessingCount, 0, 16)) * base, -99, 99) where base = snapshot if ctx[+0x3e8] valid else Bartender[+0xb8]->DrinkerStatus[+0x340]->AlcoholCurrent[+0x124]",
                    "callers": [
                        "0x144deb239 (inside 0x144deb190 add-drink path)",
                        "0x144df423e (inside 0x144df4170 hand->played path)",
                        "0x144df7938",
                        "0x144df79d8",
                        "0x144df7a9c",
                        "0x144df7b4d",
                        "0x144df7bfe (five pairs inside 0x144df7710 SetupDrinkDeck runtime-copy loop)",
                    ],
                },
                "runtime_copy_prestep": {
                    "name": "DuplicateRuntimeDrink 0x144df2a60",
                    "pseudocode": [
                        "if !template return null",
                        "copy = 0x1414efa90(BCS_DrinkDataAsset::StaticClass(), template, outer=ctx, 0)",
                        "if !copy return null",
                        "copy[+0xa8] = ctx[+0x1d8]++; copy[+0xac] = template[+0xac]",
                        "if copy[+0x20] == ctx:",
                        "  target = min_signed(GetDrinkBlessingCount_0x144df1060(ctx, copy[+0x34] DrinkID), 16)",
                        "  count = copy[+0xac]; alcohol = copy[+0x4c]",
                        "  while count < target: alcohol = clamp64(alcohol * 2, -99, 99); count++",
                        "  copy[+0xac] = count; copy[+0x4c] = (int32)alcohol",
                        "return copy",
                    ],
                    "note": "For follows-bartender drinks the next 0x144deb320 call overwrites copy[+0x4c] using the same blessing count shift factor but with the bartender/snapshot base instead of template Alcohol. 0x144df1060 map value semantics = blessing count per DrinkID (named GetDrinkBlessingCount in p04 bar_rules_signatures U12).",
                },
                "ordering_answer": "Halve occurs at ability activate (0x144dd2790): fam_state_setter(keepPrev=1) halves current and updates ratio/state, then 0x144df6d40 stores the post-halve cur in ctx[+0x3e8/+0x3f0]. While that ability object stays valid, 0x144deb320 uses that snapshot instead of live AlcoholCurrent; after deactivate (matching key) or GC invalidation it uses live AlcoholCurrent. Thus the Astaquila base is sampled at Halve activation (post-halve), not at glass transform/draw; later changes to live Fam cur do not affect the snapshot until Halve is deactivated. Blessing multiplier 1<<clamped_count is applied inside 0x144deb320 on top of that base (and also in 0x144df2a60 pre-step for the copy's template alcohol).",
                "unresolved_or_out_of_scope": [
                    "ctx+0xb8 is labelled Bartender from the ctx property metadata block 0x1478e2e00..0x1478e3a90; that block is not directly pointer-linked to the UBCS_MainGameSubsystem class record (high-confidence inference, not direct proof).",
                    "Exact ctx reset/init function entry containing the [+0x3e8]/[+0x3f0] zero writes near 0x144defce4 was not confirmed as a function start; not relied on by formula.",
                    "Whether other per-glass multipliers after 0x144deb320 run on the final glass pipeline is owner p04 U05/U20 scope; this slice only proves 0x144deb320's write to copy[+0x4c].",
                ],
            },
        },
        "consumer_scan_plus0x60": {
            "method": "capstone disassembly of every .pdata-registered function chunk in VA range 0x144c00000..0x144e90000; selected 1-byte memory operands with base register != rsp/rbp and disp == 0x60 (leaf generated reflection thunks are not in .pdata and were checked separately)",
            "hits": 92,
            "distinct_reading_functions": sorted({r["function"] for r in CONSUMER_SCAN_ROWS}),
            "rows": CONSUMER_SCAN_ROWS,
            "conclusion": "0x144deb320 is the sole reader in the scanned gameplay range whose field layout matches BCS_DrinkDataAsset (+0x20 Outer, +0x60 bool, +0xac AppliedBlessingCount, +0x4c Alcohol). All other byte +0x60 readers have incompatible layouts or unrelated class checks.",
            "caveat": "Does not claim exhaustiveness outside 0x144c00000..0x144e90000 or for code reached only through reflection/vtable thunks without .pdata.",
        },
        "model": {
            "note": "Integer/float semantics mirrored in tools/gameplay/p15_agent10_probe.py; vectors are replayable offline via --self-test and tests/gameplay/test_p15_agent10_u02_u10.py",
            "vectors_total": vectors["total"],
            "vectors_passed": vectors["passed"],
            "vectors_failed": vectors["failed"],
            "vectors": vectors["vectors"],
        },
        "verification": {
            "exe_checks_total": verify["checks_total"],
            "exe_checks_passed": verify["checks_passed"],
            "exe_checks_failed": verify["checks_failed"],
            "groups": {
                g: sum(1 for c in verify["checks"] if c["group"] == g)
                for g in sorted({c["group"] for c in verify["checks"]})
            },
            "checks": verify["checks"],
        },
        "commands": {
            "check": "python tools/gameplay/p15_agent10_probe.py --check",
            "emit": "python tools/gameplay/p15_agent10_probe.py --emit",
            "self_test": "python tools/gameplay/p15_agent10_probe.py --self-test",
            "check_evidence": "python tools/gameplay/p15_agent10_probe.py --check-evidence",
            "tests": "python -m unittest tests.gameplay.test_p15_agent10_u02_u10 -v  (or: python tests/gameplay/test_p15_agent10_u02_u10.py -v)",
        },
        "hypotheses": [
            "ctx+0xb8 == Bartender named reference and ctx+0xb8->[+0x340] == DrinkerStatus from the ctx property metadata block 0x1478e2e00..0x1478e3a90 (property records at 0x1478aa040 etc.); the block matches the observed offsets but direct pointer linkage to the UBCS_MainGameSubsystem class record was not verified.",
            "0x144de6360(ctx,item) membership test result passed as arg5 to 0x144dcda50 bypasses the percent check; the semantic name of the ctx[+0x10]/[+0x18] array entries is unconfirmed.",
            "bNegate is not consumed inside 0x144d91310; likely applied by a condition wrapper/base class, not traced.",
        ],
        "non_claims": [
            "No claim that 0x144deb320 is the only +0x60 byte reader in the entire 110 MB executable; scan covered .pdata functions in 0x144c00000..0x144e90000.",
            "No runtime breakpoint/live-game trace was executed by agent-10; all findings are static shipping-exe bytes + property metadata + cooked data fields.",
            "No owner files (src/gameplay/bar_rules.*, main_game_session.*, generator, docs) were modified by this helper slice.",
        ],
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def resolve_exe(arg: Optional[str]) -> Path:
    if arg:
        return Path(arg)
    env = os.environ.get("DG_ORIGINAL_EXE")
    if env:
        return Path(env)
    return DEFAULT_EXE


def emit_evidence(path: Path) -> Tuple[int, Dict[str, Any]]:
    exe = resolve_exe(None)
    verify = verify_exe(exe)
    vectors = run_model_vectors()
    evidence = build_evidence(verify, vectors)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(evidence, indent=2, ensure_ascii=True) + "\n"
    # Write LF explicitly so the on-disk bytes and hash are identical on
    # Windows and Linux (Path.write_text translates \n to \r\n on Windows).
    path.write_bytes(text.encode("utf-8"))
    ok = verify["checks_failed"] == 0 and vectors["failed"] == 0
    return (0 if ok else 1), evidence


def check_evidence_file(path: Path) -> int:
    if not path.exists():
        print(f"FAIL missing evidence file {path}")
        return 1
    evidence = json.loads(path.read_text(encoding="utf-8"))
    errors: List[str] = []
    if evidence.get("schema") != "p15_agent10_u02_u10_evidence_v1":
        errors.append("schema mismatch")
    exe = evidence.get("source_exe", {})
    if exe.get("sha256") != EXE_SHA256:
        errors.append("source_exe.sha256 mismatch")
    # Check embedded anchors exactly match the evidence verification table.
    checks = evidence.get("verification", {}).get("checks", [])
    by_name = {
        c["name"]: c for c in checks if c.get("group") == "anchor"
    }
    for a in ANCHORS:
        c = by_name.get(a["name"])
        if c is None:
            errors.append(f"missing anchor check {a['name']}")
            continue
        if c.get("expected") != a["hex"] or c.get("ok") is not True:
            errors.append(f"anchor mismatch {a['name']}")
    # Property record checks present and ok.
    for rec in PROPERTY_RECORD_CHECKS:
        prefix = f"{rec['class']}.{rec['property']}."
        found = [c for c in checks if c.get("group") == "property_record" and c["name"].startswith(prefix)]
        if not found or any(c.get("ok") is not True for c in found):
            errors.append(f"property record check failed {prefix}")
    for slot in VTABLE_SLOT_CHECKS:
        name = f"{slot['class']}.slot{slot['slot']}"
        found = [c for c in checks if c.get("group") == "vtable_slot" and c["name"] == name]
        if not found or found[0].get("ok") is not True:
            errors.append(f"vtable slot check failed {name}")
    # Re-run model vectors offline and compare IDs/expected/actual.
    offline = run_model_vectors()
    if offline["failed"] != 0:
        errors.append(f"offline self-test failed {offline['failed']}/{offline['total']}")
    stored = evidence.get("model", {}).get("vectors", [])
    if len(stored) != len(offline["vectors"]):
        errors.append(f"stored vector count {len(stored)} != {len(offline['vectors'])}")
    else:
        for s, o in zip(stored, offline["vectors"]):
            if (s.get("id"), s.get("expected"), s.get("actual"), s.get("ok")) != (
                o["id"],
                o["expected"],
                o["actual"],
                o["ok"],
            ):
                errors.append(f"stored vector mismatch {o['id']}")
    total = len(ANCHORS) + len(PROPERTY_RECORD_CHECKS) + len(VTABLE_SLOT_CHECKS) + len(offline["vectors"])
    if errors:
        for e in errors:
            print(f"FAIL {e}")
        print(f"RESULT=FAIL errors={len(errors)}")
        return 1
    print(
        f"EVIDENCE_OK anchors={len(ANCHORS)} property_records={len(PROPERTY_RECORD_CHECKS)} "
        f"vtable_slots={len(VTABLE_SLOT_CHECKS)} vectors={offline['total']} "
        f"exe_checks={evidence.get('verification', {}).get('exe_checks_total')} "
        f"RESULT=PASS"
    )
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--exe", help="path to original shipping exe (never commit)")
    parser.add_argument("--check", action="store_true", help="verify all shipping-exe anchors")
    parser.add_argument("--emit", action="store_true", help="verify and write evidence JSON")
    parser.add_argument("--out", help="evidence JSON output path (default analysis/gameplay/p15_agent10_u02_u10_evidence.json)")
    parser.add_argument("--self-test", action="store_true", help="offline model vector self-test")
    parser.add_argument("--check-evidence", action="store_true", help="offline consistency check of committed evidence JSON")
    args = parser.parse_args(argv)

    if not (args.check or args.emit or args.self_test or args.check_evidence):
        parser.print_help()
        return 2

    rc = 0
    if args.self_test:
        vectors = run_model_vectors()
        print(
            f"SELF_TEST total={vectors['total']} passed={vectors['passed']} "
            f"failed={vectors['failed']} RESULT={'PASS' if vectors['failed'] == 0 else 'FAIL'}"
        )
        if vectors["failed"]:
            for v in vectors["vectors"]:
                if not v["ok"]:
                    print(
                        f"  FAIL {v['id']} inputs={v['inputs']} expected={v['expected']} actual={v['actual']}"
                    )
            rc = 1

    if args.check or args.emit:
        exe = resolve_exe(args.exe)
        try:
            verify = verify_exe(exe)
        except Exception as exc:  # noqa: BLE001 - report exact path/error
            print(f"ERROR cannot verify exe {exe}: {exc}")
            return 1
        print(
            f"EXE sha256={verify['sha256']} size={verify['size']} "
            f"checks={verify['checks_passed']}/{verify['checks_total']} failed={verify['checks_failed']}"
        )
        for c in verify["checks"]:
            if not c["ok"]:
                print(
                    f"  FAIL [{c['group']}] {c['name']} expected={c['expected']} actual={c['actual']}"
                )
        print(f"RESULT={'PASS' if verify['checks_failed'] == 0 else 'FAIL'}")
        if verify["checks_failed"]:
            rc = 1
        if args.emit:
            vectors = run_model_vectors()
            evidence = build_evidence(verify, vectors)
            out = Path(args.out) if args.out else EVIDENCE_PATH
            out.parent.mkdir(parents=True, exist_ok=True)
            text = json.dumps(evidence, indent=2, ensure_ascii=True) + "\n"
            raw = text.encode("utf-8")
            # Write LF explicitly so the on-disk bytes and reported hash are
            # identical on Windows and Linux.
            out.write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            print(
                f"WROTE {out} bytes={len(raw)} sha256={digest} "
                f"vectors={vectors['passed']}/{vectors['total']}"
            )
            if vectors["failed"]:
                rc = 1

    if args.check_evidence:
        rc = max(rc, check_evidence_file(EVIDENCE_PATH))

    return rc


if __name__ == "__main__":
    sys.exit(main())
