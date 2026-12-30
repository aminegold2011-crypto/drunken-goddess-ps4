#!/usr/bin/env python3
"""p17 helper (agent-6): exe-recovered EventScript condition-semantics manifest.

Additive helper tooling.  It carries a canonical descriptor for all 53
EventScript condition classes (46 BCS_ChobiCondition_* + 7 CBS_Condition_*)
derived from the shipping exe's native `Evaluate` bodies and the helper
functions they call, then deterministically emits:

  * analysis/gameplay/p17_agent6_condition_semantics.json
  * src/event_runtime/src/recovered_condition_table.inc

The C++ evaluator (`src/event_runtime/src/recovered_condition_model.cpp`)
consumes the generated `.inc` table and expresses the recovery status of each
condition honestly:

  exact                    predicate fully decoded and evaluated from typed
                           state slots (37 classes)
  delegated_gate           exact eval gate/accessor preconditions implemented;
                           the helper predicate body is delegated to a caller
                           supplied resolver with the helper VAs recorded
                           (8 classes: 5 BCS + 3 CBS arg lookups)
  delegated_int_compare    eval lookup + helper 0x144e0b900 value delegated via
                           an int resolver, then the recovered 0x14448d300
                           signed compare is applied exactly (1 class)
  delegated                whole predicate delegated (7 complex registry /
                           array / probability helpers); exact VA chains kept

Modes
-----
  --emit             Write the JSON manifest and C++ table from this tool.
  --check            Regenerate both in memory and compare byte-for-byte with
                     the committed files; also cross-check condition names,
                     Evaluate VAs and sizes against
                     analysis/gameplay/eventscript_vm_recovered.json.
  --exe PATH         Optional provenance verification against the original
                     shipping exe: verifies Evaluate body SHA-256, helper
                     entry-prefix SHA-256 and (when capstone is importable)
                     direct call/jmp targets decoded from each Evaluate body.

Exit codes: 0 OK, 1 mismatch, 2 usage/tool error.

The tool is stdlib-only for --emit/--check.  It never copies original game
bytes into the repo: only SHA-256 digests and decoded semantics are emitted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "analysis/gameplay/p17_agent6_condition_semantics.json"
TABLE_PATH = ROOT / "src/event_runtime/src/recovered_condition_table.inc"
RECOVERED_PATH = ROOT / "analysis/gameplay/eventscript_vm_recovered.json"
SOURCE_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)

SCHEMA = "dgps4.p17_agent6_condition_semantics/1"

# ---------------------------------------------------------------------------
# Canonical per-condition descriptors.
#
# Offset summary (per condition object `this`/rcx, and nested command block):
#   this+0x38..0x44 : serialized condition properties (op / value / key / tag)
#   ctx+0x1e0       : ca0 weak ptr  (144d56ca0 locks it; 144d56c10 locks it and
#                                     then reads [+0xb8] for the c10 base)
#   ctx+0x1e8       : dc0 weak ptr  (144d56dc0)
#   ctx+0x1f8       : d30 weak ptr  (144d56d30)
#   ctx gate        : 144d56780 (thunk -> 144d61720) must return non-null
# ---------------------------------------------------------------------------

SPECS = [
    {
        "name": "BCS_ChobiCondition_AdvanceConditionMetOnWin",
        "support": "delegated", "kind": "delegate_full", "accessor": "none",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "delegated: owner[vtable+0x170][0x228] + registry 0x144cff6e0 map[0x100] lookup (0x142f072e0) -> helper 0x144e35e40(obj) composite (0x144e2dc40 -> 0x144e0a7a0/0x144e2e820)",
        "downstream": ["0x144e35e40", "0x144e2dc40", "0x144e0a7a0", "0x144e2e820"],
    },
    {
        "name": "BCS_ChobiCondition_AfterRetry",
        "support": "exact", "kind": "byte_flag", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x199, "param": 0,
        "command_offsets": {},
        "formula": "context_gate(0x144d56780) && d30.present && d30.byte[0x199] != 0",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_BarDrinkUsed",
        "support": "exact", "kind": "byte_flag", "accessor": "dc0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x212, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && dc0.present && dc0.byte[0x212] != 0",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_CanResumeSearch",
        "support": "exact", "kind": "can_resume_search", "accessor": "dc0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x28, "param": 0x280,
        "command_offsets": {},
        "formula": "context_gate && dc0.present && helper 0x144e181a0(dc0): search_resume.present && search_resume.int[0x28] >= 7 && search_resume.byte[0x280] != 0",
        "downstream": ["0x144e1a2a0", "0x142f07690"],
    },
    {
        "name": "BCS_ChobiCondition_ChallengeBGMLevel",
        "support": "exact", "kind": "challenge_bgm_level", "accessor": "challenge",
        "comparator": 2, "op_offset": 0x38, "value_offset": 0x3C,
        "field_offset": None, "param": 0,
        "command_offsets": {"op": "0x38", "value_i32": "0x3c"},
        "formula": "challenge.present && lhs = helper 0x144e0a460(challenge): (has_sub_2d0 && sub_2d0[0x120] > 1 && level[0x19c] == sub_2d0[0x120] && bgm[0x1e4] >= 1 && bgm[0x1e4] <= max(1, sub_2d0[0x120])) ? bgm[0x1e4] : 0; then signed_i32_compare(op=cmd+0x38, lhs, rhs=cmd+0x3c via 0x14448d300)",
        "downstream": ["0x144e0a460"],
    },
    {
        "name": "BCS_ChobiCondition_ChallengeCanAdvance10",
        "support": "exact", "kind": "challenge_can_advance", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 10,
        "command_offsets": {},
        "formula": "context_gate && d30.present && helper 0x144e08170(d30, n=10): has_challenge_2d0 && max_level[0x120] > 1 && level[0x19c] == max_level[0x120] && advance_ctx 0x144e0aec0 present && entry[key=n].value >= 0 && advance_ctx.byte[0x90] != 0 && counter[0x274]+1 >= 1 && threshold[0x238] >= entry.value && advance_ctx.limit[0xa8] > 0 && (int64)(counter+1) + n <= (int64)limit",
        "downstream": ["0x144e0aec0"],
    },
    {
        "name": "BCS_ChobiCondition_ChallengeCanAdvance5",
        "support": "exact", "kind": "challenge_can_advance", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 5,
        "command_offsets": {},
        "formula": "context_gate && d30.present && helper 0x144e08170(d30, n=5) (identical predicate to ChallengeCanAdvance10 with n=5)",
        "downstream": ["0x144e0aec0"],
    },
    {
        "name": "BCS_ChobiCondition_ChallengeMode",
        "support": "exact", "kind": "challenge_mode", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && d30.present && helper 0x144e0c540(d30): has_challenge_2d0 && challenge[0x120] > 1 && d30[0x19c] == challenge[0x120]",
        "downstream": ["0x144e0c540"],
    },
    {
        "name": "BCS_ChobiCondition_CurrentPhase",
        "support": "exact", "kind": "compare_field_i32", "accessor": "ca0",
        "comparator": 1, "op_offset": 0x38, "value_offset": 0x3C,
        "field_offset": 0xC0, "param": 0,
        "command_offsets": {"op": "0x38", "value_i32": "0x3c"},
        "formula": "context_gate && ca0.present && signed_i64_compare(op=cmd+0x38, (int64)ca0.i32[0xc0], (int64)cmd.i32[0x3c]) via 0x144d61630",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_CurrentRound",
        "support": "exact", "kind": "current_round_inline", "accessor": "challenge",
        "comparator": 3, "op_offset": 0x38, "value_offset": 0x3C,
        "field_offset": 0x26C, "param": 0,
        "command_offsets": {"op": "0x38", "value_i32": "0x3c"},
        "formula": "challenge.present (owner[vtable+0x170][0x228] + 0x144cfba40 map lookup 0x142f072e0) && op=cmd+0x38 in 0..5 && signed_i32_compare(op, challenge.i32[0x26c], cmd.i32[0x3c]) via inline jump table (0==,1!=,2<,3<=,4>,5>=; op>5 -> false)",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_CurrentTurn",
        "support": "exact", "kind": "compare_field_i32", "accessor": "ca0",
        "comparator": 1, "op_offset": 0x38, "value_offset": 0x3C,
        "field_offset": 0x37C, "param": 1,
        "command_offsets": {"op": "0x38", "value_i32": "0x3c"},
        "formula": "context_gate && ca0.present && signed_i64_compare(op=cmd+0x38, (int64)ca0.i32[0x37c] + 1, (int64)cmd.i32[0x3c]) via 0x144d61630",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_DemoBuild",
        "support": "exact", "kind": "constant_false", "accessor": "none",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "constant false: 6-byte tail jmp -> 0x144480680 (`xor al, al; ret`)",
        "downstream": ["0x144480680"],
    },
    {
        "name": "BCS_ChobiCondition_EndingAchieved",
        "support": "exact", "kind": "ending_achieved", "accessor": "ending",
        "comparator": 0, "op_offset": None, "value_offset": 0x38,
        "field_offset": 0x158, "param": 0,
        "command_offsets": {"ending_id_i32": "0x38"},
        "formula": "ending.present && id=cmd.i32[0x38] != 0 && (ptr_3e0 ? contains(ptr_3e0[0x158..0x160], id) : (flag_3f0 == 0 && has_3d8 && contains(obj_3d8[0x158..0x160], id))) via helper 0x144e0c480",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_EndingReachedThisRun",
        "support": "exact", "kind": "ending_reached_this_run", "accessor": "ending",
        "comparator": 0, "op_offset": None, "value_offset": 0x38,
        "field_offset": 0x168, "param": 0,
        "command_offsets": {"ending_id_i32": "0x38"},
        "formula": "ending.present && id=cmd.i32[0x38] != 0 && has_3d8 && contains(obj_3d8[0x168..0x170], id) via helper 0x144e0c4e0",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_EverAcquiredKey",
        "support": "exact", "kind": "ever_acquired_key", "accessor": "key_registry",
        "comparator": 0, "op_offset": None, "value_offset": 0x38,
        "field_offset": 0xD8, "param": 0,
        "command_offsets": {"key_ptr_u64": "0x38"},
        "formula": "key=cmd.u64[0x38] != 0 && key_registry.present && contains(ever_acquired[0xd8..0xe0], key) via helper 0x144e2e7a0",
        "downstream": ["0x144e2e7a0"],
    },
    {
        "name": "BCS_ChobiCondition_FamAlcoholPercent",
        "support": "exact", "kind": "alcohol_percent", "accessor": "c10",
        "comparator": 1, "op_offset": 0x38, "value_offset": 0x3C,
        "field_offset": 0x12C, "param": 0,
        "command_offsets": {"op": "0x38", "value_i32": "0x3c"},
        "formula": "context_gate && c10.present (144d56c10 chain) && denom=c10.i32[0x12c] > 0 && lhs=((int64)max(0, c10.i32[0x124]) * 100) / denom && signed_i64_compare(op=cmd+0x38, lhs, (int64)cmd.i32[0x3c]) via 0x144d61630",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_FamAlcoholState",
        "support": "exact", "kind": "compare_byte_rhs", "accessor": "c10",
        "comparator": 1, "op_offset": 0x38, "value_offset": 0x39,
        "field_offset": 0x1A0, "param": 0,
        "command_offsets": {"op": "0x38", "value_u8": "0x39"},
        "formula": "context_gate && c10.present && signed_i64_compare(op=cmd+0x38, (int64)c10.byte[0x1a0], (int64)cmd.byte[0x39]) via 0x144d61630",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_FamDefeatSealedOnCheer",
        "support": "exact", "kind": "fam_defeat_sealed", "accessor": "fam_defeat",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x121, "param": 0,
        "command_offsets": {},
        "formula": "6-byte tail jmp -> 0x144d9cac0: condition non-null -> vtable[0x170] -> 0x144d49b10 (0x144d01be0 default + weak ptr [0x9e8]) -> [+0xb8] -> [+0x340]; fam_defeat.present && fam_defeat.byte[0x121] != 0",
        "downstream": ["0x144d9cac0", "0x144d49b10", "0x144d01be0"],
    },
    {
        "name": "BCS_ChobiCondition_FamInRoom",
        "support": "exact", "kind": "byte_flag", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x25C, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && d30.present && d30.byte[0x25c] != 0 (helper 0x144e0c520 reads [rcx+0x25c])",
        "downstream": ["0x144e0c520"],
    },
    {
        "name": "BCS_ChobiCondition_FamOverkill",
        "support": "delegated_gate", "kind": "delegate_gate_ca0", "accessor": "ca0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && ca0.present -> resolver(class, state, cmd) == helper 0x144df26b0(ca0) (complex c10/trick/subsystem composite; delegated)",
        "downstream": ["0x144df26b0"],
    },
    {
        "name": "BCS_ChobiCondition_FamRetreatOnWin",
        "support": "delegated_gate", "kind": "delegate_gate_ca0", "accessor": "ca0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && ca0.present -> resolver(class, state, cmd) == helper 0x144df7ef0(ca0) (delegated)",
        "downstream": ["0x144df7ef0"],
    },
    {
        "name": "BCS_ChobiCondition_FamRoomDocumentsRead",
        "support": "exact", "kind": "byte_flag", "accessor": "dc0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x211, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && dc0.present && dc0.byte[0x211] != 0",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_FamRoomMorningTalk",
        "support": "exact", "kind": "byte_flag", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x25D, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && d30.present && d30.byte[0x25d] != 0 (helper 0x144e0c530 reads [rcx+0x25d])",
        "downstream": ["0x144e0c530"],
    },
    {
        "name": "BCS_ChobiCondition_FamTableLevel",
        "support": "delegated_int_compare", "kind": "delegate_int_compare", "accessor": "challenge",
        "comparator": 2, "op_offset": 0x38, "value_offset": 0x3C,
        "field_offset": None, "param": 0,
        "command_offsets": {"op": "0x38", "value_i32": "0x3c"},
        "formula": "challenge.present -> lhs = resolve_int(class, state) (helper 0x144e0b900(challenge) -> 0x144e0aec0/0x144de6b00/0x144e0add0); if absent false; signed_i32_compare(op=cmd+0x38, lhs, rhs=cmd+0x3c via 0x14448d300)",
        "downstream": ["0x144e0b900", "0x144e0aec0", "0x144de6b00", "0x144e0add0"],
    },
    {
        "name": "BCS_ChobiCondition_FamTrickCutIn",
        "support": "exact", "kind": "cutin_kind_compare", "accessor": "ca0",
        "comparator": 1, "op_offset": 0x38, "value_offset": 0x39,
        "field_offset": 0x154, "param": 0,
        "command_offsets": {"op": "0x38", "value_u8": "0x39"},
        "formula": "context_gate && ca0.present && result = cutin_kind(first two non-null items' byte[0x154] from ca0 TArray[0x2b8] via 0x144df0ed0/0x144dce340): (b0==0)!=(b1==0)->0; lo=min,hi=max: lo==0: hi==1->1,2->2,3->3,else 0; lo==1: hi==1->4,2->5,else 6; lo==2: hi==2->7,else 8; lo>=3->9; then signed_i64_compare(op=cmd+0x38, (int64)result, (int64)cmd.byte[0x39]) via 0x144d61630",
        "downstream": ["0x144df0ed0", "0x144dce340"],
    },
    {
        "name": "BCS_ChobiCondition_FirstCheer",
        "support": "exact", "kind": "byte_is_zero", "accessor": "ca0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x378, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && ca0.present && ca0.byte[0x378] == 0",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_GameLevel",
        "support": "exact", "kind": "compare_field_i32", "accessor": "challenge",
        "comparator": 2, "op_offset": 0x38, "value_offset": 0x3C,
        "field_offset": 0x19C, "param": 0,
        "command_offsets": {"op": "0x38", "value_i32": "0x3c"},
        "formula": "challenge.present && signed_i32_compare(op=cmd+0x38, challenge.i32[0x19c], cmd.i32[0x3c]) via 0x14448d300",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_HasEscapeSpecialSoul",
        "support": "delegated", "kind": "delegate_full", "accessor": "none",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "delegated: registry 0x144cff6e0 map[0x100] lookup -> 0x144e03a70/0x144d063e0 array scans -> 0x144e2ea20 count[0x78] > 0",
        "downstream": ["0x144e03a70", "0x144d063e0", "0x144e2ea20", "0x1414ae5b0", "0x1414d5a90"],
    },
    {
        "name": "BCS_ChobiCondition_HasKey",
        "support": "exact", "kind": "held_key", "accessor": "key_registry",
        "comparator": 0, "op_offset": None, "value_offset": 0x38,
        "field_offset": 0xC8, "param": 0,
        "command_offsets": {"key_ptr_u64": "0x38"},
        "formula": "key=cmd.u64[0x38] != 0 && key_registry.present && contains(held[0xc8..0xd0], key) via helper 0x144e2e7e0",
        "downstream": ["0x144e2e7e0"],
    },
    {
        "name": "BCS_ChobiCondition_KeyItemSpitOnWin",
        "support": "delegated", "kind": "delegate_full", "accessor": "none",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "delegated: registry 0x144cff6e0 + 0x144d01be0 map lookups -> 936-byte helper chain 0x144e2b260/0x144e35de0 key-item shuffle/spit",
        "downstream": ["0x144d01be0", "0x144e2b260", "0x144e35de0"],
    },
    {
        "name": "BCS_ChobiCondition_KeyItemsReturnOnWin",
        "support": "delegated", "kind": "delegate_full", "accessor": "none",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "delegated: registry 0x144cff6e0 map[0x100] lookup -> helper 0x144e35d20(obj): 0x144e2b060 list cross-checked against obj[0xc8]/obj[0xe8]",
        "downstream": ["0x144e35d20", "0x144e2b060"],
    },
    {
        "name": "BCS_ChobiCondition_Language",
        "support": "delegated", "kind": "delegate_full", "accessor": "none",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {"arg_name_ptr": "0x38", "lang_param_i32": "0x40"},
        "formula": "delegated: registry 0x144d2cbf0 map lookup -> 0x144cec630/0x144dbdcd0 language row index -> 0x1411a8eb0 FName equality with cmd+0x38 under row field [0x8] + cmd+0x40",
        "downstream": ["0x144cec630", "0x1413ee610", "0x144dbdcd0", "0x1411a8eb0"],
    },
    {
        "name": "BCS_ChobiCondition_LevelAdvanced",
        "support": "exact", "kind": "byte_flag", "accessor": "ca0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x45A, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && ca0.present && ca0.byte[0x45a] != 0",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_LoseSearch",
        "support": "exact", "kind": "zero_pair", "accessor": "dc0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0xC8, "param": 0x70,
        "command_offsets": {},
        "formula": "context_gate && dc0.present && dc0.byte[0xc8] == 0 && dc0.byte[0x70] == 0",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_NewGame",
        "support": "exact", "kind": "byte_flag", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x198, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && d30.present && d30.byte[0x198] != 0",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_OneNightEnding",
        "support": "exact", "kind": "one_night_ending", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x260, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && d30.present && global_save(0x144e03a70).present && req=global_save.i32[0x2b4] > 0 && (int64)d30.i32[0x260] + 1 >= (int64)req (0x144e0b710 reads d30+0x260)",
        "downstream": ["0x144e03a70", "0x144e0b710"],
    },
    {
        "name": "BCS_ChobiCondition_PlayerGoesFirst",
        "support": "exact", "kind": "byte_flag", "accessor": "ca0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x394, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && ca0.present && ca0.byte[0x394] != 0",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_RabbitHasMemo",
        "support": "exact", "kind": "rabbit_has_memo", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x200, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && d30.present && d30[0x80] target resolved via 0x144cfc020 (rabbit_memo.target_present) && dc0.present && helper 0x144e1a340(dc0,target): scan dc0 TArray[0x200] stride 0x20; on first entry with matching target weak ptr: return entry.byte[0x1c]==0 ? (entry.qword[4] != 0) : continue; none -> false",
        "downstream": ["0x144cfc020", "0x141504aa0", "0x144e1a340"],
    },
    {
        "name": "BCS_ChobiCondition_RabbitMemoAcquired",
        "support": "delegated_gate", "kind": "delegate_gate_d30", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && d30.present -> resolver == helper 0x144e0bdb0(d30, key=global [0x148b00408]) (memo list [0x180]/[0x17d]/[0x3e0]/[0x3f0]; delegated)",
        "downstream": ["0x144e0bdb0"],
    },
    {
        "name": "BCS_ChobiCondition_RemainLife",
        "support": "exact", "kind": "compare_field_i32", "accessor": "challenge",
        "comparator": 2, "op_offset": 0x38, "value_offset": 0x3C,
        "field_offset": 0x244, "param": 0,
        "command_offsets": {"op": "0x38", "value_i32": "0x3c"},
        "formula": "challenge.present && signed_i32_compare(op=cmd+0x38, challenge.i32[0x244], cmd.i32[0x3c]) via 0x14448d300",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_SearchResumed",
        "support": "exact", "kind": "byte_flag", "accessor": "dc0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x1F0, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && dc0.present && dc0.byte[0x1f0] != 0",
        "downstream": [],
    },
    {
        "name": "BCS_ChobiCondition_SeenFirstPlayHelp",
        "support": "exact", "kind": "seen_first_play_help", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": 0x17A, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && d30.present && helper 0x144e0bfa0(d30): (ptr_3e0 ? ptr_3e0.byte[0x17a] != 0 : (flag_3f0 == 0 && ptr_3d8 && ptr_3d8.byte[0x17a] != 0))",
        "downstream": ["0x144e0bfa0"],
    },
    {
        "name": "BCS_ChobiCondition_SoulEnduresRecall",
        "support": "delegated", "kind": "delegate_full", "accessor": "none",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "delegated: owner[0x228] + registry 0x144cff6e0 map[0x100] lookup -> construct FName from wide string @0x147939960 (\"KEY_\") via 0x141304720 -> 0x144e2e7e0 registry[0xc8..0xd0] contains",
        "downstream": ["0x141304720", "0x144e2e7e0"],
    },
    {
        "name": "BCS_ChobiCondition_TipAcquired",
        "support": "delegated_gate", "kind": "delegate_gate_d30_key_nonzero", "accessor": "d30",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {"tip_ptr_u64": "0x38"},
        "formula": "cmd.u64[0x38] != 0 && context_gate && d30.present -> resolver == helper 0x144e0bdb0(d30, key=cmd+0x38) (delegated)",
        "downstream": ["0x144e0bdb0"],
    },
    {
        "name": "BCS_ChobiCondition_TrickOveruse",
        "support": "delegated_gate", "kind": "delegate_gate_ca0", "accessor": "ca0",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "context_gate && ca0.present -> resolver == helper 0x144df0120(ca0, &out0,&out1,&out2) composite with 0x144e03a70 (delegated)",
        "downstream": ["0x144df0120", "0x144e03a70"],
    },
    {
        "name": "BCS_ChobiCondition_TripDeath",
        "support": "delegated", "kind": "delegate_full", "accessor": "none",
        "comparator": 0, "op_offset": None, "value_offset": None,
        "field_offset": None, "param": 0,
        "command_offsets": {},
        "formula": "delegated: gate -> d30/ca0/0x144e03a70 -> ca0.byte[0x66b] && 0x144e0c480(global, ending_id=[global+0x254]) then probability=clamp(global.float[0x24c or 0x250],0,1) and (rand()&0x7fff)*0x1.0002p-15 < probability",
        "downstream": ["0x144e03a70", "0x144e0c480"],
    },
    {
        "name": "CBS_Condition_ArgBool",
        "support": "delegated_gate", "kind": "delegate_gate_cbs_arg", "accessor": "cbs_arg_provider",
        "comparator": 0, "op_offset": None, "value_offset": 0x38,
        "field_offset": None, "param": 0,
        "command_offsets": {"arg_key_ptr": "0x38"},
        "formula": "cbs_arg_provider(0x144487040(cmd)) present -> resolver: helper 0x144487660(provider, key=cmd+0x38) map[0x128] -> byte arg; else fallback lookups 0x14447c820/0x14447c740 -> 0x1414f4060; missing -> false",
        "downstream": ["0x144487660", "0x1444875d0", "0x14447c820", "0x14447c740"],
    },
    {
        "name": "CBS_Condition_ArgInt",
        "support": "delegated_gate", "kind": "delegate_gate_cbs_arg", "accessor": "cbs_arg_provider",
        "comparator": 2, "op_offset": 0x40, "value_offset": 0x44,
        "field_offset": None, "param": 0,
        "command_offsets": {"arg_key_ptr": "0x38", "op": "0x40", "value_i32": "0x44"},
        "formula": "cbs_arg_provider present -> resolver: helper 0x1444876a0(provider, key=cmd+0x38) map[0xd8] -> int arg (fallback 0x14447c820/0x14447c740); then signed_i32_compare(op=cmd+0x40, lhs=arg, rhs=cmd+0x44) via 0x14448d300",
        "downstream": ["0x1444876a0", "0x1418274d0", "0x14448d300", "0x14447c820", "0x14447c740"],
    },
    {
        "name": "CBS_Condition_ArgTag",
        "support": "delegated_gate", "kind": "delegate_gate_cbs_arg", "accessor": "cbs_arg_provider",
        "comparator": 0, "op_offset": None, "value_offset": 0x40,
        "field_offset": None, "param": 0,
        "command_offsets": {"arg_key_ptr": "0x38", "tag_qword": "0x40"},
        "formula": "cbs_arg_provider present -> resolver: helper 0x1444876e0(provider, key=cmd+0x38) map[0x88] -> FName qword arg (fallback 0x14447c820/0x14447c740); then 0x144392080(&arg, &cmd+0x40) FName equality (cmd tag 0 -> arg == 0)",
        "downstream": ["0x1444876e0", "0x141509bc0", "0x144392080", "0x14447c820", "0x14447c740"],
    },
    {
        "name": "CBS_Condition_Bool",
        "support": "exact", "kind": "cbs_bool", "accessor": "none",
        "comparator": 0, "op_offset": None, "value_offset": 0x38,
        "field_offset": None, "param": 0,
        "command_offsets": {"bool_u8": "0x38"},
        "formula": "5-byte leaf `movzx eax, byte [rcx+0x38]; ret` -> cmd.bool[0x38] != 0",
        "downstream": [],
    },
    {
        "name": "CBS_Condition_Random",
        "support": "exact", "kind": "cbs_random", "accessor": "none",
        "comparator": 0, "op_offset": None, "value_offset": 0x38,
        "field_offset": None, "param": 0,
        "command_offsets": {"probability_f32": "0x38"},
        "formula": "p = clamp(float cmd[0x38]) via minss(p,1.0f) then maxss(p,0.0f); u = (rand() & 0x7fff) * 3.051851e-05f (0x38000100 @0x146952cb4); return p > u (comiss p,u; seta)",
        "downstream": [],
    },
    {
        "name": "CBS_Condition_ResultIndex",
        "support": "exact", "kind": "cbs_result_index", "accessor": "cbs_arg_provider",
        "comparator": 2, "op_offset": 0x38, "value_offset": 0x3C,
        "field_offset": 0x180, "param": 0,
        "command_offsets": {"op": "0x38", "value_i32": "0x3c"},
        "formula": "cbs_arg_provider present && lhs=provider.i32[0x180] (0x144487810) && signed_i32_compare(op=cmd+0x38, lhs, rhs=cmd+0x3c) via 0x14448d300",
        "downstream": ["0x144487810", "0x14448d300"],
    },
    {
        "name": "CBS_Condition_ResultTag",
        "support": "exact", "kind": "cbs_result_tag", "accessor": "cbs_arg_provider",
        "comparator": 0, "op_offset": None, "value_offset": 0x38,
        "field_offset": 0x178, "param": 0,
        "command_offsets": {"tag_qword": "0x38"},
        "formula": "cbs_arg_provider present && provider.tag[0x178] (0x144487820) == cmd.tag[0x38] (0x144392080 FName equality; zero tag matches zero result)",
        "downstream": ["0x144487820", "0x144392080"],
    },
]

# Mechanical evidence extracted from the shipping exe (SHA-256 only; no bytes
# are stored in the repo): evaluate VA/size/body digest and all direct
# call/jmp targets outside the function body.
EVIDENCE = {'BCS_ChobiCondition_AdvanceConditionMetOnWin': {'sha256': 'de45fac2a31d1dd7dcd55f832d8b18902d4ecaf8fac392ea1a20339371d855fc',
                                                 'size': 180,
                                                 'targets': ['0x144cff6e0',
                                                             '0x14141a2a0',
                                                             '0x142f072e0',
                                                             '0x144e35e40'],
                                                 'va': '0x144d90820'},
 'BCS_ChobiCondition_AfterRetry': {'sha256': '5e876532a3f3f4541abf5ac4aab88d5a7641489927fb67820d27a92f6c105bb4',
                                   'size': 46,
                                   'targets': ['0x144d56780', '0x144d56d30'],
                                   'va': '0x144d90910'},
 'BCS_ChobiCondition_BarDrinkUsed': {'sha256': 'd8b8a385c93bd2e154212f691508c7727710cf49b42162ca5c8601edc87a9fc3',
                                     'size': 50,
                                     'targets': ['0x144d56780', '0x144d56dc0'],
                                     'va': '0x144d90970'},
 'BCS_ChobiCondition_CanResumeSearch': {'sha256': 'c55c418a7735aa722ecff9bb56bc13445f31222777ec040a314ce172ddb7ff7d',
                                        'size': 53,
                                        'targets': ['0x144d56780', '0x144d56dc0', '0x144e181a0'],
                                        'va': '0x144d909e0'},
 'BCS_ChobiCondition_ChallengeBGMLevel': {'sha256': '427fe06b2ce83e05813884dd6a33833d2fc9523f5cd391159895fe515d7f9c60',
                                          'size': 212,
                                          'targets': ['0x144cfba40',
                                                      '0x14141a2a0',
                                                      '0x142f072e0',
                                                      '0x144e0a460',
                                                      '0x14448d300'],
                                          'va': '0x144d90a60'},
 'BCS_ChobiCondition_ChallengeCanAdvance10': {'sha256': '5c5fe4ef5b78bd542647ac572494dc6744fb963cbc5c29eb62757a73ad951a5e',
                                              'size': 58,
                                              'targets': ['0x144d56780', '0x144d56d30', '0x144e08170'],
                                              'va': '0x144d90b70'},
 'BCS_ChobiCondition_ChallengeCanAdvance5': {'sha256': 'a92ab999f8fed9c97e9726073b9574368dc85dfbcb34ed3ff78a9839e9d2fca9',
                                             'size': 58,
                                             'targets': ['0x144d56780', '0x144d56d30', '0x144e08170'],
                                             'va': '0x144d90be0'},
 'BCS_ChobiCondition_ChallengeMode': {'sha256': '7b30cf75beeec2d443894fa5bef7015c14e2e20e145ce1ef1798caa2e40cc91d',
                                      'size': 53,
                                      'targets': ['0x144d56780', '0x144d56d30', '0x144e0c540'],
                                      'va': '0x144d90c50'},
 'BCS_ChobiCondition_CurrentPhase': {'sha256': '9c32b060415835f8a36d53c089699c633cf37ee5b415756d48a377c5c5e9e472',
                                     'size': 65,
                                     'targets': ['0x144d56780', '0x144d56ca0', '0x144d61630'],
                                     'va': '0x144d90cd0'},
 'BCS_ChobiCondition_CurrentRound': {'sha256': 'c0bbf937931da0f05289891dabb66bef5ae6c501cb1230a85b6be0b9ff4c7564',
                                     'size': 348,
                                     'targets': ['0x144cfba40', '0x14141a2a0', '0x142f072e0'],
                                     'va': '0x144d90d60'},
 'BCS_ChobiCondition_CurrentTurn': {'sha256': 'dd0d764a1cf89dc8faf9f303be88d4e97378cfd6acd3819c00165ab02f6093be',
                                    'size': 68,
                                    'targets': ['0x144d56780', '0x144d56ca0', '0x144d61630'],
                                    'va': '0x144d90f00'},
 'BCS_ChobiCondition_DemoBuild': {'sha256': 'aafd68f87be73c4708917bc022278e87374f9c9d8107baaa3baec87c76f5a647',
                                  'size': 6,
                                  'targets': ['0x144480680'],
                                  'va': '0x144d90f80'},
 'BCS_ChobiCondition_EndingAchieved': {'sha256': 'c6fcd7091ba0409fab385082d01d4374b3ab66d7438e03b3ee45022e7596e8d0',
                                       'size': 207,
                                       'targets': ['0x144cfba40',
                                                   '0x14141a2a0',
                                                   '0x142f072e0',
                                                   '0x144e0c480'],
                                       'va': '0x144d90fd0'},
 'BCS_ChobiCondition_EndingReachedThisRun': {'sha256': '469b9b7962de9aaa77bd6812b0048e6f5d4a32dff159c33fbc497c13941cbdd0',
                                             'size': 207,
                                             'targets': ['0x144cfba40',
                                                         '0x14141a2a0',
                                                         '0x142f072e0',
                                                         '0x144e0c4e0'],
                                             'va': '0x144d910e0'},
 'BCS_ChobiCondition_EverAcquiredKey': {'sha256': 'e58539df87a03cb413ba5c2b7838a4ac80c0e88a63eb8c4d58040541e753da29',
                                        'size': 214,
                                        'targets': ['0x144cff6e0',
                                                    '0x14141a2a0',
                                                    '0x142f072e0',
                                                    '0x144e2e7a0'],
                                        'va': '0x144d911f0'},
 'BCS_ChobiCondition_FamAlcoholPercent': {'sha256': '9d797402f7328613343627758fcb284e7aca8bb3d96b7988ce7ab2a75fc1bad7',
                                          'size': 153,
                                          'targets': ['0x144d56780',
                                                      '0x144d56c10',
                                                      '0x14141a2a0',
                                                      '0x144d61630'],
                                          'va': '0x144d91310'},
 'BCS_ChobiCondition_FamAlcoholState': {'sha256': '28bc6aabf1d583c0e261862fda2bc89f6e1fc286c33183b96e8508ac805605e1',
                                        'size': 116,
                                        'targets': ['0x144d56780',
                                                    '0x144d56c10',
                                                    '0x14141a2a0',
                                                    '0x144d61630'],
                                        'va': '0x144d913f0'},
 'BCS_ChobiCondition_FamDefeatSealedOnCheer': {'sha256': 'aa8125ae9ebbc184cd53746d33a05f1dd653cf4fd54a2386e488ac1c44465596',
                                               'size': 6,
                                               'targets': ['0x144d9cac0'],
                                               'va': '0x144d914a0'},
 'BCS_ChobiCondition_FamInRoom': {'sha256': '625d4cf6cc27c2a6b9d322169b8388769abc2b330b5a96e26430ca427972f2f1',
                                  'size': 53,
                                  'targets': ['0x144d56780', '0x144d56d30', '0x144e0c520'],
                                  'va': '0x144d914e0'},
 'BCS_ChobiCondition_FamOverkill': {'sha256': '347053ebae358f1ed7ab071b16f5e1278b9d0a38ec09d3344fcb175e0c60dd64',
                                    'size': 53,
                                    'targets': ['0x144d56780', '0x144d56ca0', '0x144df26b0'],
                                    'va': '0x144d91550'},
 'BCS_ChobiCondition_FamRetreatOnWin': {'sha256': '2303c9f5f483a69d145c8470a9134dd59d7c27999bd707d677ec5358d2b449ec',
                                        'size': 53,
                                        'targets': ['0x144d56780', '0x144d56ca0', '0x144df7ef0'],
                                        'va': '0x144d915c0'},
 'BCS_ChobiCondition_FamRoomDocumentsRead': {'sha256': '57d4018c424f4b9d6ecc7986e31c8a646e3daf443f6247995fe7b03040fccf38',
                                             'size': 50,
                                             'targets': ['0x144d56780', '0x144d56dc0'],
                                             'va': '0x144d91630'},
 'BCS_ChobiCondition_FamRoomMorningTalk': {'sha256': '3c357bf02587e32a246e7ebb28f7e38a417b6897337a40389aae318a8dd9b7aa',
                                           'size': 53,
                                           'targets': ['0x144d56780', '0x144d56d30', '0x144e0c530'],
                                           'va': '0x144d916a0'},
 'BCS_ChobiCondition_FamTableLevel': {'sha256': 'cfa7d642bf6b4dc59e4677786495a0a6111bbeb95b41078321a03c3afa5b0a1b',
                                      'size': 212,
                                      'targets': ['0x144cfba40',
                                                  '0x14141a2a0',
                                                  '0x142f072e0',
                                                  '0x144e0b900',
                                                  '0x14448d300'],
                                      'va': '0x144d91720'},
 'BCS_ChobiCondition_FamTrickCutIn': {'sha256': '729d658a2df2ce024aa0ba1237f56079d9155606780b6a93735db20501c9772b',
                                      'size': 124,
                                      'targets': ['0x144d56780',
                                                  '0x144d56ca0',
                                                  '0x144df0ed0',
                                                  '0x144dce340',
                                                  '0x1411c4430',
                                                  '0x144d61630'],
                                      'va': '0x144d91840'},
 'BCS_ChobiCondition_FirstCheer': {'sha256': 'fb074b9bc44a17d3a0413d96a98c4c55c7c7ecbd556a4a04e472340675399ef4',
                                   'size': 49,
                                   'targets': ['0x144d56780', '0x144d56ca0'],
                                   'va': '0x144d918f0'},
 'BCS_ChobiCondition_GameLevel': {'sha256': '40e10f4d0aef0d6afad93f8da44672a73cdb711687ac0f3822fd38f4bc9c03c1',
                                  'size': 252,
                                  'targets': ['0x144cfba40',
                                              '0x14141a2a0',
                                              '0x142f072e0',
                                              '0x14448d300',
                                              '0x1414f2300',
                                              '0x144ce1ef0'],
                                  'va': '0x144d91970'},
 'BCS_ChobiCondition_HasEscapeSpecialSoul': {'sha256': 'a5225931f96ebbd10459cd77a9a995b2d64f5975ecff9cf669e0c479d8eb26ca',
                                             'size': 497,
                                             'targets': ['0x144cff6e0',
                                                         '0x14141a2a0',
                                                         '0x142f072e0',
                                                         '0x144e03a70',
                                                         '0x1414ae5b0',
                                                         '0x1414d5a90',
                                                         '0x144d063e0',
                                                         '0x144e2ea20'],
                                             'va': '0x144d91a70'},
 'BCS_ChobiCondition_HasKey': {'sha256': '3cb679116cf0b4625d067a65c72cdcdd4b6e8ffe720776e7d3d02b3f64b91cb0',
                               'size': 212,
                               'targets': ['0x144cff6e0', '0x14141a2a0', '0x142f072e0', '0x144e2e7e0'],
                               'va': '0x144d91cb0'},
 'BCS_ChobiCondition_KeyItemSpitOnWin': {'sha256': '9bbe5a50e84e75eb589cee2ed5eb311554a3367f1b2e582d91bbf9aee6d5d65e',
                                         'size': 936,
                                         'targets': ['0x144cff6e0',
                                                     '0x14141a2a0',
                                                     '0x142f072e0',
                                                     '0x144d01be0',
                                                     '0x144e2b260',
                                                     '0x141162180',
                                                     '0x14113f360',
                                                     '0x1411c4430',
                                                     '0x1413126a0',
                                                     '0x144e35de0',
                                                     '0x141159940'],
                                         'va': '0x144d91dc0'},
 'BCS_ChobiCondition_KeyItemsReturnOnWin': {'sha256': '5cc12343e769fd92262659eef1a24ba9ffde115834eaf83c9d791151faeefe21',
                                            'size': 180,
                                            'targets': ['0x144cff6e0',
                                                        '0x14141a2a0',
                                                        '0x142f072e0',
                                                        '0x144e35d20'],
                                            'va': '0x144d921a0'},
 'BCS_ChobiCondition_Language': {'sha256': '43877d6934913ba550a15746f5f8230e5c35fa0d565f532897de84e07f4a2c61',
                                 'size': 364,
                                 'targets': ['0x144d2cbf0',
                                             '0x14141a2a0',
                                             '0x142f072e0',
                                             '0x144cec630',
                                             '0x1413ee610',
                                             '0x144dbdcd0',
                                             '0x1411a8eb0',
                                             '0x1414f2300',
                                             '0x144ce1ef0'],
                                 'va': '0x144d922a0'},
 'BCS_ChobiCondition_LevelAdvanced': {'sha256': '0d23571622b72a3440eb3042d96a22f73974e01eaa9616546d0f5f9c9303a1d0',
                                      'size': 46,
                                      'targets': ['0x144d56780', '0x144d56ca0'],
                                      'va': '0x144d92410'},
 'BCS_ChobiCondition_LoseSearch': {'sha256': '539aa49d51c0a7e132afaf5bac7ff6e54f9abe5470dab1aa1e1fad8df2c131fb',
                                   'size': 56,
                                   'targets': ['0x144d56780', '0x144d56dc0'],
                                   'va': '0x144d92470'},
 'BCS_ChobiCondition_NewGame': {'sha256': 'efb7e2ee53123b6d481277faa55fa97987e2e9c4771db5425dd27438ebbf9ed8',
                                'size': 46,
                                'targets': ['0x144d56780', '0x144d56d30'],
                                'va': '0x144d924e0'},
 'BCS_ChobiCondition_OneNightEnding': {'sha256': 'b47b3cf774c454515acf25026c1aaae99747d9a5d7be56c05eca5374dd3a63df',
                                       'size': 107,
                                       'targets': ['0x144d56780',
                                                   '0x144d56d30',
                                                   '0x144e03a70',
                                                   '0x144e0b710'],
                                       'va': '0x144d92540'},
 'BCS_ChobiCondition_PlayerGoesFirst': {'sha256': '64838c1c3be98dce7839118c7ec53df2f2ca17f07aaa182ecadc88ed8988664e',
                                        'size': 46,
                                        'targets': ['0x144d56780', '0x144d56ca0'],
                                        'va': '0x144d925e0'},
 'BCS_ChobiCondition_RabbitHasMemo': {'sha256': 'c312e293b795bd1f2fc4e5723466dec2f76fb64f71f58202d9447e7850927879',
                                      'size': 143,
                                      'targets': ['0x144d56780',
                                                  '0x141504aa0',
                                                  '0x144cfc020',
                                                  '0x144d56dc0',
                                                  '0x144e1a340'],
                                      'va': '0x144d92640'},
 'BCS_ChobiCondition_RabbitMemoAcquired': {'sha256': 'c72c294f88356091acdc770731edf96940abca91048439754c841b360080cc26',
                                           'size': 60,
                                           'targets': ['0x144d56780', '0x144d56d30', '0x144e0bdb0'],
                                           'va': '0x144d92700'},
 'BCS_ChobiCondition_RemainLife': {'sha256': '472f59e3efab236f5310494fc3772d949a7b11a10ae9e49eae461d2b161e0d91',
                                   'size': 252,
                                   'targets': ['0x144cfba40',
                                               '0x14141a2a0',
                                               '0x142f072e0',
                                               '0x14448d300',
                                               '0x1414f2300',
                                               '0x144ce1ef0'],
                                   'va': '0x144d92780'},
 'BCS_ChobiCondition_SearchResumed': {'sha256': '2ef9daaa1c9d3906177c13ad2e3d65514457c4a512408791792da70b28f84265',
                                      'size': 50,
                                      'targets': ['0x144d56780', '0x144d56dc0'],
                                      'va': '0x144d92880'},
 'BCS_ChobiCondition_SeenFirstPlayHelp': {'sha256': 'b21adc5c5ff40ff14f7c60061a6a9b1600c59f3b444655d03189cda8d38f2bf1',
                                          'size': 46,
                                          'targets': ['0x144d56780', '0x144d56d30', '0x144e0bfa0'],
                                          'va': '0x144d928f0'},
 'BCS_ChobiCondition_SoulEnduresRecall': {'sha256': 'eeb2e446daa2aabb5ce5ff0381179ed2e8f19175c8cff744b328b7f32318120d',
                                          'size': 214,
                                          'targets': ['0x144cff6e0',
                                                      '0x14141a2a0',
                                                      '0x142f072e0',
                                                      '0x141304720',
                                                      '0x144e2e7e0'],
                                          'va': '0x144d92950'},
 'BCS_ChobiCondition_TipAcquired': {'sha256': 'e827f6957d6a663d7781c76b5448c10491aa775ca16a29b1d7451107b4251a15',
                                    'size': 108,
                                    'targets': ['0x144d56780',
                                                '0x144d56d30',
                                                '0x144e0bdb0',
                                                '0x1414f2300',
                                                '0x144ce1ef0'],
                                    'va': '0x144d92a70'},
 'BCS_ChobiCondition_TrickOveruse': {'sha256': '8898ed900def7c5d3998f561beafa33bbd43d35ae0ac9b474c788dc4048f3d2b',
                                     'size': 82,
                                     'targets': ['0x144d56780', '0x144d56ca0', '0x144df0120'],
                                     'va': '0x144d92ae0'},
 'BCS_ChobiCondition_TripDeath': {'sha256': '04de7e3b55b03f11c0bcb679132eff5d9685fab446f11b3e64c3ae870cb703ff',
                                  'size': 293,
                                  'targets': ['0x144d56780',
                                              '0x144d56ca0',
                                              '0x144d56d30',
                                              '0x144e03a70',
                                              '0x144e0c480'],
                                  'va': '0x144d92b70'},
 'CBS_Condition_ArgBool': {'sha256': 'd7a72fae03a1f05d21ef7d016aa53ccf551ac6a0f1c8676d36c74c9b98038bce',
                           'size': 228,
                           'targets': ['0x144487040',
                                       '0x144487660',
                                       '0x14447c820',
                                       '0x1414f4400',
                                       '0x141504aa0',
                                       '0x1414f4060',
                                       '0x14447c740',
                                       '0x14115ec10',
                                       '0x1411c4430'],
                           'va': '0x14448f2a0'},
 'CBS_Condition_ArgInt': {'sha256': 'af9a81c3e76c9f4d9995b17deedef71a84c7051540584ae6c65f7b2cfa7d27c5',
                          'size': 243,
                          'targets': ['0x144487040',
                                      '0x1444876a0',
                                      '0x14447c820',
                                      '0x1414f4400',
                                      '0x141504aa0',
                                      '0x1414f4060',
                                      '0x14447c740',
                                      '0x14115ec10',
                                      '0x1411c4430',
                                      '0x14448d300'],
                          'va': '0x14448f3d0'},
 'CBS_Condition_ArgTag': {'sha256': '8ab527c215ca323942de5878d8de2c2c55096d7ae6eef2537a6f7feefd6d43ae',
                          'size': 263,
                          'targets': ['0x144487040',
                                      '0x1444876e0',
                                      '0x14447c820',
                                      '0x1414f4400',
                                      '0x141504aa0',
                                      '0x1414f4060',
                                      '0x14447c740',
                                      '0x14115ec10',
                                      '0x1411c4430',
                                      '0x144392080'],
                          'va': '0x14448f510'},
 'CBS_Condition_Bool': {'sha256': 'e3d994c9dec2007c9417004921ee138de0e19659c3776e2dc16c0289b7bf2c28',
                        'size': 5,
                        'targets': [],
                        'va': '0x14448f650'},
 'CBS_Condition_Random': {'sha256': 'ffa7cf560fb2dd2bd3fb47b81450af67287c6706c90671dc355685f7b406fae3',
                          'size': 67,
                          'targets': [],
                          'va': '0x14448f6a0'},
 'CBS_Condition_ResultIndex': {'sha256': 'ffcf15d648bcdaa0d47df6ce3f470c0e2b830c2cc38b82a2ff73c23c10260ded',
                               'size': 88,
                               'targets': ['0x144487040', '0x144487810', '0x14448d300'],
                               'va': '0x14448f730'},
 'CBS_Condition_ResultTag': {'sha256': '8271575d1ce02cabfdebb049d97718142c33343ce7ba2db0e66f8980b99bd0cf',
                             'size': 94,
                             'targets': ['0x144487040', '0x144487820', '0x144392080'],
                             'va': '0x14448f7d0'}}

# SHA-256 of the first 32 bytes at each referenced helper entry VA.
HELPER_PREFIX32_SHA256 = {'0x14115ec10': '01a50ed9a3ab387a133ac73e751ec98dc47463b9fc7676d0611a5de4d0bff076',
 '0x1411a8eb0': 'a71357ce4fe94879af0753f028c6a12cfeaf06a6c4cc6b9930e663e4e8aa81dd',
 '0x1411c4430': '9ce41e3542ae2c39f2ea3229d30a24d0fc7bbeca33a7fa306d940d6e632f35cf',
 '0x141304720': 'e6427d3c1062dd28f7e0acfe6331fc7bc257a1e0ae87aea514c8e1a895a109e0',
 '0x1413ee610': '9e1e8052b854d65456176fc661e8348a354caf576918fd7955201634ffe90aed',
 '0x14141a2a0': 'dc97e92b37ab459457900e98b7ded03722711e567271f86902ae533cd99cecf5',
 '0x1414ae5b0': '7430dac00d062345719ca8c503af059672f2864292cdeecd24db12b3641f95b5',
 '0x1414d5a90': '468f9b06de99983bd6cda7a62f9f821fe7129e1b1575c36b808a59e2d495d19e',
 '0x141504aa0': 'e9544ba5a2bd51f217be6f9c9690cc423a3e1ffcad411a20679f53269a25a93f',
 '0x1414f4060': 'a5709f2eb12f8f22e6bca7ee20c1a688f5d6864d803e9d13e39c915a845f2906',
 '0x1414f4400': 'b3bef8c74f71f3f50394b9d4354dddf3708a80661b1bb4df70c68cd27eb9b23a',
 '0x141509bc0': 'e49f23536e785fd71760b297538c88877dde7704a6315713abd2e39bcb953cf4',
 '0x1418274d0': 'e49f23536e785fd71760b297538c88877dde7704a6315713abd2e39bcb953cf4',
 '0x142f057b0': '63d2668643ce46a4035610ac22db26412ecef6f0fba32e84c9201c372845451d',
 '0x142f072e0': '68a332ca0c1a96c7ca7451f31650f1bf8b480cde66e1c9ef114f7f22d203c09d',
 '0x142f07690': '2f766f7312d913238f58a430a4508f58113320e56c9b6964dacd6797ba348fcb',
 '0x144392080': '82f0f667a56b0ec4712933224901231a117ba0f6a952b4a43d17f3de601fb7ed',
 '0x14447c740': '0980559d4bafdb3b4230075d14d42b51a61f8cbe7dce02357818f07b5b6fe390',
 '0x14447c820': '3611268d34fb4f94d80c9a227c57d5c64fb9cfb1fda0f33eb36bb8108c13caf7',
 '0x144480680': '05f2a80f50509af600a2175b11ee1995e7fae809dd1c34dfcd47abe9246e7847',
 '0x144487040': 'e8cea7a09bedd2bdf01248ddd3f246e286502428e9c3b06c08c1401cef7b3fab',
 '0x1444875d0': 'e49f23536e785fd71760b297538c88877dde7704a6315713abd2e39bcb953cf4',
 '0x144487660': '08a66d01b4830b8717a419455e98da0d44e4f1ce0aa616879772228e65bbc79a',
 '0x1444876a0': '3549b2d0d3b96fd154a273c089cad457a5b5a66b3230fc4f38b12b38afd2a659',
 '0x1444876e0': '7c948a8400935336efb747874ae2de74b625796cbd91e46c100282aaa120f4f1',
 '0x144487810': '2977d6a8fce086ba29a33aa628cb88f3226a8bc5bb5446c3ce2c89b783d5c1aa',
 '0x144487820': 'ad8a860bd196922f480aa8839f536a781f688f533026bb3ababe6f9423d3b48e',
 '0x14448d300': '097ae25d75d96928593cd79e83bdd1f90c9595b04ecc399bfe26f0ddfcc42cfc',
 '0x144cec630': '8e78a60ba4d065761060326f9c75093b09f04401b857f2b7c21cdab7cf2b6d44',
 '0x144cfba40': '2689091072155e127bd943229bc004ede3b9a9c3b1a8ff55d3678b3440b3b0cf',
 '0x144cfc020': '4e6e051d5d54d3fa367159889d17eab28add772d55adb8812c9b7764b9bfedb3',
 '0x144cff6e0': 'dff63ec374a0d69f721894001aff09f516b6fc1f931f10291545bcaf10548090',
 '0x144d01be0': '923fa23c1df4d2d39300b19e0ae49d3957b033d7d07b7e19f026d0b41e7767b9',
 '0x144d063e0': '7e1c24853131cc145e5cf07ba3a223458413b6e033ba3a0c2d3d57573a63262d',
 '0x144d2cbf0': '94ef7ce58d86ba17c75dbe47eb6d5ac2c5ab7f5e3910b1e9ec445e15ac093895',
 '0x144d49b10': 'ea2d06a45e3261e5818c4222b1d33cf23894ba8cb4d3a0581eaed3ba618a1b20',
 '0x144d56780': 'ff29e9bef82b1592efdaa368c2e8a07e6e805c6e6e7535715fdf41a79f13648b',
 '0x144d56c10': '54ba2e3e7153434fb1928a221cb4a8d266769da20ee1ae2bdc061c7927b186f6',
 '0x144d56ca0': '136ea547c1672e23d1634ef5b85f2afe19752af0a7706ccf6a77a8415e79829c',
 '0x144d56d30': '491fa7b4a340460ea55f0c8ee0953cfb3caa1c51e40a85b8549a1a31e65e8cf2',
 '0x144d56dc0': 'cf7e121063b446fc2e5266347b2e1b41c8ab2aff8745b69eaf869fb37d6fe354',
 '0x144d61630': 'db718ebe699fdbbced58798e783bc7457be725245e9629408c0a97f5ff5545d1',
 '0x144d61720': '9329c6c730ed0a00d776a3d8344450cfe791428e58875f5c196db00758ed5bbd',
 '0x144d90820': '30cf7111e983b9aa196b64cc1ed4d6fdbde389a5b7712f51811ca66c6947e6ba',
 '0x144d9cac0': '02234d877d7d2e98bf7e8bf9006f35657d4c266832c96c2d6540744173ba43fd',
 '0x144dbdcd0': 'b0780db90c36c0513a021f87a1aeeb5bcb964f1691ad42b212abaf56e4664f1a',
 '0x144dce340': '3b1ddd09f5299aa80550f9736a49243bff1041d6029b97945b3939fbdff8aeeb',
 '0x144de6b00': '1e78bdfac29cad6e53f95a186fdced6ce53ee05bca5f6a15974fefad9a7a586e',
 '0x144df0120': '8aec216564b8aa1af1b8811b9adb0605585da2181bf273beb2ceae9e5568743c',
 '0x144df0ed0': '1f6572d6ccc21e4cf5ce44f43fd29363c58274a41aa47d76a18e351a8e0b23a6',
 '0x144df26b0': '409e0a14339c1573e19df36a784e26a0c510cf3dc7a7d7ea064e4664dd86a1de',
 '0x144df7ef0': 'c4c8af5a1b9163ad50232190303f2fb721ad2b984836e8a5428d6fa7537d1376',
 '0x144e03a70': '0d2062c8d0222115dd7695cc7df9d5ecec4a68f14a228e400557dd33536f2d62',
 '0x144e08170': '8473756cdc5cd22298375260cf6c21aa1757552b3501b6884c8c887d15878946',
 '0x144e0a460': 'ce4397b5ee4ca423492be1aabca50bef32ed49b4164312cd9bbeb1972c930a56',
 '0x144e0a7a0': '2bbcc8ef577db394196dd6ff9ba7f79e2c2fb8d5087bc6c1c95c778512466207',
 '0x144e0add0': '19c024a9b0e3d966d6d8ee5b3b916c624978fda9d4f0febfd828d6e6ccf9a6f5',
 '0x144e0aec0': 'e83be11ace3c14fcb8bbcd4879a5011f01dc01c4bf776e7152298b05d92d19da',
 '0x144e0b710': '53fdd029cc846477da9e8925cd6e5838d8fdc298e9eeb686aecb7b0a4d37edbf',
 '0x144e0b900': 'ba0fab1edbf994096299fc039d26e0d3f306ef0d1676fd2878eda717625d65a1',
 '0x144e0bdb0': 'ef46c0fdcf9b7222cce19dee93c0a88227c4d499edc4345ea547e84ab1f16a4f',
 '0x144e0bfa0': '96ea8519e5b4263bf1d73ea1b5497c37fffde9ba5e56f758f8ad234381914001',
 '0x144e0c480': '6abba9df0f9a8f3e32cafb06f11e3934bbe0b3461938b9c104165fa227e7f7fb',
 '0x144e0c4e0': '9b335e107a94c6ed79e4d5ca9fdc56bc4960b23362c414e5b30b523ac472f908',
 '0x144e0c520': 'bc73329ac8ea7c5126ba0b4b7e1a1810b286346c3e7d84fe8e10c5ea01102ce3',
 '0x144e0c530': 'c7b9f26dab2ca99d3209451c10e2044e170d03979c93bf10f13539192028e36e',
 '0x144e0c540': 'bb9f8d70ce9fd1020b3799fc2d7ebc59fe141b59dbc09f1d953822e350f3d950',
 '0x144e181a0': '96e5ee2d20e107b0c6f7d39f6da90a2201a356262fec6145cd01e99c9e611dc5',
 '0x144e1a2a0': '46a630813f3572b56abf3ccc3798338ea82a33fd0723729773342f102cc10f25',
 '0x144e1a340': '2705c8fc940faa56ca94ec0bbaaf5ed16f23c572c5953b00cd63af814d643d7e',
 '0x144e2b060': 'f22dac1fd416518295015f5d96d77f4742a625a35bdaf9124502c854acd6433d',
 '0x144e2b260': 'b2f064293b836281d28f6876d1d21425f07594dae4616342cc5e9269da52e4bd',
 '0x144e2dc40': '5a226b60765f5152858d2f890f1874f9084bf4a7e91682da8922ee760a1c02c7',
 '0x144e2e7a0': 'c461d2dc553521c80ecd1beb0f946230c7e63b94afe1f5dd5cd4101cf8d2e418',
 '0x144e2e7e0': '2ba2dc5c5c7a044e1c412110af8e0c0cb9c4c59a7c3458a636c002b805c4f294',
 '0x144e2e820': 'e458b92dcf2b3c297a321f647825266b792b1f4823d670cb2377f934dc1b3dbd',
 '0x144e2ea20': 'd760e962939ac60d1b48d10194c47f8ca59593ed005e693777de2f4bb382a5bd',
 '0x144e35d20': '6eacbe93a6ea52dbdb5d1e608ab25c8100df9776925604ad6a99c114444c7217',
 '0x144e35de0': 'ad81083933db628764bf5cfddb16c9003ba6ee876fc35f88f0d00e30a9f6f36e',
 '0x144e35e40': 'b84ecd52126bd79f9f5b3882708e64803fd8518e0cb931487c37693840784352',
 '0x14113f360': '3397d1aed94b8aad3f213fdf0aeecda5c75c41c3fc3b13db8dbb75a43e8d004f',
 '0x141159940': 'c10c95922254b747382cad9f49522e9e129e2d4492ebb4a7e742d0d5bacf21e8',
 '0x141162180': '5c1864da6ef2165076ab7d499cf5f5bda794ad9bee736542fb76ae5aad48ced1',
 '0x1413126a0': '758bf6038084837c90e94720442e78df33e5bac69c9b0283580cb498dfdacfd9',
 '0x1414f2300': '6a6dde1d5a8e62a7049dbcf532a2084cc1f123cbcb7a74a10107f89ddfccb91b',
 '0x144ce1ef0': 'f5feb98c48e8cd09c1057b985beac1356f219cd346436174c77354ce9fdbe114'
}

FAMILIES = {"BCS": "BCS_ChobiCondition_", "CBS": "CBS_Condition_"}
EXACT_SUPPORTS = {"exact"}
DELEGATED_SUPPORTS = {"delegated_gate", "delegated_int_compare", "delegated"}

KIND_ENUM = {
    "constant_false": "ConstantFalse",
    "byte_flag": "ByteFlag",
    "byte_is_zero": "ByteIsZero",
    "zero_pair": "ZeroPair",
    "compare_field_i32": "CompareFieldI32",
    "compare_byte_rhs": "CompareByteRhs",
    "alcohol_percent": "AlcoholPercent",
    "cutin_kind_compare": "CutInKindCompare",
    "challenge_bgm_level": "ChallengeBgmLevel",
    "challenge_mode": "ChallengeMode",
    "challenge_can_advance": "ChallengeCanAdvance",
    "current_round_inline": "CurrentRoundInline",
    "ending_achieved": "EndingAchieved",
    "ending_reached_this_run": "EndingReachedThisRun",
    "one_night_ending": "OneNightEnding",
    "ever_acquired_key": "EverAcquiredKey",
    "held_key": "HeldKey",
    "can_resume_search": "CanResumeSearch",
    "seen_first_play_help": "SeenFirstPlayHelp",
    "rabbit_has_memo": "RabbitHasMemo",
    "fam_defeat_sealed": "FamDefeatSealed",
    "cbs_bool": "CbsBool",
    "cbs_random": "CbsRandom",
    "cbs_result_index": "CbsResultIndex",
    "cbs_result_tag": "CbsResultTag",
    "delegate_gate_ca0": "DelegateGateCa0",
    "delegate_gate_d30": "DelegateGateD30",
    "delegate_gate_d30_key_nonzero": "DelegateGateD30KeyNonzero",
    "delegate_gate_cbs_arg": "DelegateGateCbsArg",
    "delegate_int_compare": "DelegateIntCompare",
    "delegate_full": "DelegateFull",
}
ACCESSOR_ENUM = {
    "none": "None",
    "ca0": "Ca0",
    "dc0": "Dc0",
    "d30": "D30",
    "c10": "C10",
    "challenge": "Challenge",
    "ending": "Ending",
    "key_registry": "KeyRegistry",
    "cbs_arg_provider": "CbsArgProvider",
    "fam_defeat": "FamDefeat",
}
FAMILY_ENUM = {"BCS": "Bcs", "CBS": "Cbs"}
SUPPORT_ENUM = {
    "exact": "Exact",
    "delegated_gate": "DelegatedGate",
    "delegated_int_compare": "DelegatedIntCompare",
    "delegated": "Delegated",
}

COMPARATORS = {
    "0x144d61630": {
        "signature": "bool f(uint8 op, int64 lhs, int64 rhs)",
        "compare": "signed 64-bit (cmp rdx,r8; sete/setne/setl/setle/setg/setge), cl>5 -> false",
        "ops": {"0": "equal", "1": "not_equal", "2": "less", "3": "less_or_equal", "4": "greater", "5": "greater_or_equal"},
    },
    "0x14448d300": {
        "signature": "bool f(uint8 op, int32 lhs, int32 rhs)",
        "compare": "signed 32-bit (cmp edx,r8d; sete/setne/setl/setle/setg/setge), cl>5 -> false",
        "ops": {"0": "equal", "1": "not_equal", "2": "less", "3": "less_or_equal", "4": "greater", "5": "greater_or_equal"},
    },
    "inline_0x144d90d60": {
        "signature": "bool f(uint8 op, int32 lhs=[obj+0x26c], int32 rhs=cmd+0x3c)",
        "compare": "signed 32-bit, jump table for op 0..5 inside CurrentRound Evaluate; op>5 -> false",
        "ops": {"0": "equal", "1": "not_equal", "2": "less", "3": "less_or_equal", "4": "greater", "5": "greater_or_equal"},
    },
}

ACCESSORS_DOC = {
    "context_gate": "0x144d56780 (thunk -> 0x144d61720): global 0x144ce7f70 identity/ownership check; null -> Evaluate returns false",
    "ca0": "ctx+0x1e0 via 0x144d56ca0 -> weak ptr lock 0x141504aa0",
    "dc0": "ctx+0x1e8 via 0x144d56dc0 -> weak ptr lock 0x141504aa0",
    "d30": "ctx+0x1f8 via 0x144d56d30 -> weak ptr lock 0x141504aa0",
    "c10": "0x144d56c10: lock ctx+0x1e0, validate [obj+0xb8] (index guard + 0x5d flags), base=[+0xb8]; c10 object = [base+0x340]",
    "challenge": "vtable[0x170] -> [obj+0x228] -> 144cfba40 singleton membership (map 0x142f072e0) -> challenge object",
    "ending": "vtable[0x170] -> [obj+0x228] -> 144cfba40 map lookup 0x142f072e0 -> object [0x3e0]/[0x3f0]/[0x3d8]",
    "key_registry": "vtable[0x170] -> [obj+0x228] -> 144cff6e0 registry membership -> obj[0x100] map lookup 0x142f072e0 -> registry object ([0xd8]/[0xc8]/[0xe8])",
    "cbs_arg_provider": "0x144487040(cmd, &out): command-context/arg provider lookup; null -> false",
    "fam_defeat": "0x144d9cac0: vtable[0x170] -> 0x144d49b10 (0x144d01be0 default singleton + weak ptr [0x9e8]) -> [+0xb8] -> [+0x340]",
}


def build_manifest():
    recovered = json.loads(RECOVERED_PATH.read_text(encoding="utf-8"))
    conds = recovered["conditions"]
    specs = sorted(SPECS, key=lambda s: s["name"])
    if len(specs) != 53:
        raise SystemExit(f"expected 53 condition specs, found {len(specs)}")
    rows = []
    helper_vas = []
    seen_names = set()
    for spec in specs:
        name = spec["name"]
        if name in seen_names:
            raise SystemExit(f"duplicate condition spec {name}")
        seen_names.add(name)
        if name not in EVIDENCE:
            raise SystemExit(f"missing EVIDENCE for {name}")
        ev = EVIDENCE[name]
        rec = conds.get(name)
        if rec is None:
            raise SystemExit(f"{name} missing from {RECOVERED_PATH}")
        handler = rec["handler"]
        rec_va = int(handler["evaluate_va"], 16)
        rec_size = int(handler["evaluate_size"])
        if rec_va != int(ev["va"], 16) or rec_size != int(ev["size"]):
            raise SystemExit(
                f"{name}: VA/size mismatch recovered={handler['evaluate_va']}/{rec_size} "
                f"evidence={ev['va']}/{ev['size']}"
            )
        observed = rec.get("observed") or {}
        export_count = int(observed.get("export_count") or 0)
        script_count = int(observed.get("script_count") or 0)
        family = "BCS" if name.startswith("BCS_ChobiCondition_") else "CBS"
        if not name.startswith(FAMILIES[family]):
            raise SystemExit(f"bad family prefix for {name}")
        if spec["kind"] not in KIND_ENUM:
            raise SystemExit(f"unknown kind {spec['kind']} for {name}")
        if spec["accessor"] not in ACCESSOR_ENUM:
            raise SystemExit(f"unknown accessor {spec['accessor']} for {name}")
        helper_chain = list(ev["targets"])
        for h in helper_chain:
            if h not in helper_vas:
                helper_vas.append(h)
        for h in spec["downstream"]:
            if h not in HELPER_PREFIX32_SHA256:
                raise SystemExit(f"missing helper prefix hash for {h} ({name})")
        row = {
            "name": name,
            "family": family,
            "evaluate_va": ev["va"],
            "evaluate_size": int(ev["size"]),
            "evaluate_sha256": ev["sha256"],
            "support": spec["support"],
            "kind": spec["kind"],
            "accessor": spec["accessor"],
            "comparator": int(spec["comparator"]),
            "op_offset": spec["op_offset"],
            "value_offset": spec["value_offset"],
            "field_offset": spec["field_offset"],
            "param": int(spec["param"]),
            "command_offsets": spec["command_offsets"],
            "formula": spec["formula"],
            "helper_chain": helper_chain,
            "downstream_chain": list(spec["downstream"]),
            "observed": {
                "export_count": export_count,
                "script_count": script_count,
                "used": export_count > 0,
            },
        }
        rows.append(row)

    missing = sorted(set(conds) - seen_names)
    if missing:
        raise SystemExit(f"recovered conditions without spec: {missing}")

    for spec in specs:
        # Ensure every direct eval target used in EVIDENCE is covered either by
        # helper_chain (all targets) or downstream_chain documentation.
        for h in spec["downstream"]:
            if h.startswith("0x") and h not in HELPER_PREFIX32_SHA256:
                raise SystemExit(f"downstream helper {h} lacks prefix hash")

    supports = {"exact": 0, "delegated_gate": 0, "delegated_int_compare": 0, "delegated": 0}
    for row in rows:
        supports[row["support"]] += 1
    used = sum(1 for r in rows if r["observed"]["used"])
    helper_map = {}
    for h in sorted(helper_vas, key=lambda x: int(x, 16)):
        helper_map[h] = {"entry_sha256_first32": HELPER_PREFIX32_SHA256[h]}
    manifest = {
        "schema": SCHEMA,
        "task": "p17",
        "helper": "agent-6",
        "title": "Exact exe predicates and typed state model for all 53 EventScript condition classes",
        "source": {
            "recovered_conditions": "analysis/gameplay/eventscript_vm_recovered.json",
            "shipping_exe_sha256": SOURCE_EXE_SHA256,
            "shipping_exe_note": "Original exe is not stored in the repo; hashes are verified locally with --exe.",
        },
        "summary": {
            "condition_classes": len(rows),
            "bcs": sum(1 for r in rows if r["family"] == "BCS"),
            "cbs": sum(1 for r in rows if r["family"] == "CBS"),
            "used_classes": used,
            "unused_classes": len(rows) - used,
            "exact": supports["exact"],
            "delegated_gate": supports["delegated_gate"],
            "delegated_int_compare": supports["delegated_int_compare"],
            "delegated": supports["delegated"],
        },
        "accessors": ACCESSORS_DOC,
        "comparators": COMPARATORS,
        "helpers": helper_map,
        "conditions": rows,
    }
    return manifest


def cpp_string(s: str) -> str:
    out = s.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + out + '"'


def build_table_inc(manifest) -> str:
    rows = manifest["conditions"]
    helper_vas = []
    for row in rows:
        for h in row["helper_chain"]:
            if h not in helper_vas:
                helper_vas.append(h)
    helper_vas.sort(key=lambda x: int(x, 16))
    # Per-row direct helper chains are stored contiguously in a flat array so
    # recovered_condition_helper_chain() can return a pointer + count.  The
    # sorted unique VA array above remains the canonical dedup'd helper set.
    helper_refs = []
    row_begin = []
    for row in rows:
        row_begin.append(len(helper_refs))
        helper_refs.extend(row["helper_chain"])

    lines = []
    lines.append("// Generated by tools/gameplay/p17_agent6_condition_semantics.py --emit.")
    lines.append("// Do not edit by hand; run --emit or --check.")
    lines.append("// Canonical manifest: analysis/gameplay/p17_agent6_condition_semantics.json")
    lines.append("static const uint64_t kRecoveredConditionHelperVas[] = {")
    for i in range(0, len(helper_vas), 4):
        chunk = ", ".join(f"{h}ull" for h in helper_vas[i : i + 4])
        lines.append(f"  {chunk},")
    lines.append("};")
    lines.append("")
    lines.append("// Concatenated direct helper chains, in descriptor order.  Each")
    lines.append("// descriptor's helper_begin is an index into this array (0 for rows")
    lines.append("// with helper_count == 0).")
    lines.append("static const uint64_t kRecoveredConditionHelperRefs[] = {")
    for i in range(0, len(helper_refs), 4):
        chunk = ", ".join(f"{h}ull" for h in helper_refs[i : i + 4])
        lines.append(f"  {chunk},")
    lines.append("};")
    lines.append("")
    lines.append("static const RecoveredConditionDescriptor kRecoveredConditionDescriptors[] = {")
    for row_index, row in enumerate(rows):
        first = row_begin[row_index]
        count = len(row["helper_chain"])
        op = "0u" if row["op_offset"] is None else f"0x{int(row['op_offset']):x}u"
        val = "0u" if row["value_offset"] is None else f"0x{int(row['value_offset']):x}u"
        fld = "0u" if row["field_offset"] is None else f"0x{int(row['field_offset']):x}u"
        fields = [
            cpp_string(row["name"]),
            f"ConditionFamily::{FAMILY_ENUM[row['family']]}",
            f"ConditionSupport::{SUPPORT_ENUM[row['support']]}",
            f"ConditionKind::{KIND_ENUM[row['kind']]}",
            f"AccessorId::{ACCESSOR_ENUM[row['accessor']]}",
            f"{row['comparator']}u",
            op,
            val,
            fld,
            f"{row['param']}",
            f"{row['observed']['export_count']}u",
            f"{row['observed']['script_count']}u",
            f"{row['evaluate_va']}ull",
            f"{row['evaluate_size']}u",
            cpp_string(row["evaluate_sha256"]),
            cpp_string(row["formula"]),
            f"{first}u",
            f"{count}u",
        ]
        lines.append("  {" + ", ".join(fields) + "},")
    lines.append("};")
    lines.append("")
    lines.append("static const size_t kRecoveredConditionDescriptorCount =")
    lines.append("    sizeof(kRecoveredConditionDescriptors) /")
    lines.append("    sizeof(kRecoveredConditionDescriptors[0]);")
    lines.append("")
    lines.append("static const size_t kRecoveredConditionHelperCount =")
    lines.append("    sizeof(kRecoveredConditionHelperVas) /")
    lines.append("    sizeof(kRecoveredConditionHelperVas[0]);")
    lines.append("")
    return "\n".join(lines)


def emit_outputs():
    manifest = build_manifest()
    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=True) + "\n"
    table_text = build_table_inc(manifest)
    return manifest_text, table_text, manifest


def verify_exe(exe_path: Path, manifest) -> int:
    data = exe_path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SOURCE_EXE_SHA256:
        print(f"exe sha256 mismatch: got {digest} expected {SOURCE_EXE_SHA256}", file=sys.stderr)
        return 1
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe : pe + 4] != b"PE\0\0":
        print("not a PE file", file=sys.stderr)
        return 2
    coff = pe + 4
    nsec = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    if struct.unpack_from("<H", data, opt)[0] != 0x20B:
        print("expected PE32+", file=sys.stderr)
        return 2
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    nsec_off = opt + opt_size
    sections = []
    for i in range(nsec):
        off = nsec_off + i * 40
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, off + 8)
        sections.append((vaddr, vsize, rptr, rsize))

    def read_va(va: int, n: int) -> bytes:
        rva = va - image_base
        for vaddr, vsize, rptr, rsize in sections:
            if vaddr <= rva < vaddr + max(vsize, rsize):
                o = rptr + (rva - vaddr)
                return data[o : o + n]
        raise ValueError(f"VA not mapped: {va:#x}")

    failures = 0
    checked_bodies = 0
    checked_helpers = 0
    for row in manifest["conditions"]:
        va = int(row["evaluate_va"], 16)
        size = int(row["evaluate_size"])
        body = read_va(va, size)
        got = hashlib.sha256(body).hexdigest()
        checked_bodies += 1
        if got != row["evaluate_sha256"]:
            print(f"BODY HASH MISMATCH {row['name']} got={got} expected={row['evaluate_sha256']}")
            failures += 1
        for h in row["helper_chain"] + row["downstream_chain"]:
            hva = int(h, 16)
            got_h = hashlib.sha256(read_va(hva, 32)).hexdigest()
            checked_helpers += 1
            expected_h = HELPER_PREFIX32_SHA256[h]
            if got_h != expected_h:
                print(f"HELPER HASH MISMATCH {row['name']} {h} got={got_h} expected={expected_h}")
                failures += 1
    # Direct target verification with capstone when available.
    target_checked = 0
    try:
        from capstone import CS_ARCH_X86, CS_MODE_64, Cs  # type: ignore

        md = Cs(CS_ARCH_X86, CS_MODE_64)
        for row in manifest["conditions"]:
            va = int(row["evaluate_va"], 16)
            size = int(row["evaluate_size"])
            body = read_va(va, size)
            expected = {int(h, 16) for h in row["helper_chain"]}
            seen = set()
            for ins in md.disasm(body, va):
                if ins.mnemonic in ("call", "jmp") and ins.op_str.startswith("0x"):
                    tgt = int(ins.op_str, 16)
                    if va <= tgt < va + size:
                        continue
                    seen.add(tgt)
            target_checked += 1
            if seen != expected:
                print(
                    f"TARGET MISMATCH {row['name']} seen={sorted(hex(x) for x in seen)} "
                    f"expected={sorted(hex(x) for x in expected)}"
                )
                failures += 1
    except ImportError:
        print("capstone not importable: skipped direct call/jmp target verification")
    print(
        f"exe-verify: bodies={checked_bodies} helper_refs={checked_helpers} "
        f"targets_checked={target_checked} failures={failures}"
    )
    return 0 if failures == 0 else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--emit", action="store_true", help="write manifest JSON and generated .inc")
    mode.add_argument("--check", action="store_true", help="verify committed artifacts are up to date")
    ap.add_argument("--exe", type=Path, default=None, help="optional shipping exe for provenance verification")
    args = ap.parse_args(argv)

    if args.emit:
        manifest_text, table_text, manifest = emit_outputs()
        MANIFEST_PATH.write_text(manifest_text, encoding="utf-8", newline="\n")
        TABLE_PATH.write_text(table_text, encoding="utf-8", newline="\n")
        s = manifest["summary"]
        print(
            f"emitted {MANIFEST_PATH.relative_to(ROOT)} and {TABLE_PATH.relative_to(ROOT)}: "
            f"{s['condition_classes']} conditions (BCS {s['bcs']}, CBS {s['cbs']}; "
            f"used {s['used_classes']}, unused {s['unused_classes']}; exact {s['exact']}, "
            f"delegated_gate {s['delegated_gate']}, delegated_int_compare {s['delegated_int_compare']}, "
            f"delegated {s['delegated']})"
        )
        return 0

    manifest_text, table_text, manifest = emit_outputs()
    rc = 0
    for path, expected in ((MANIFEST_PATH, manifest_text), (TABLE_PATH, table_text)):
        if not path.exists():
            print(f"MISSING {path.relative_to(ROOT)}")
            rc = 1
            continue
        actual = path.read_text(encoding="utf-8")
        if actual != expected:
            print(f"STALE {path.relative_to(ROOT)}: regenerate with --emit")
            rc = 1
        else:
            print(f"OK {path.relative_to(ROOT)} sha256={hashlib.sha256(expected.encode('utf-8')).hexdigest()[:16]}")
    # Cross-check names/VA/size against the shared recovered inventory.
    recovered = json.loads(RECOVERED_PATH.read_text(encoding="utf-8"))
    conds = recovered["conditions"]
    if set(conds) != {r["name"] for r in manifest["conditions"]}:
        print("MISMATCH condition set vs eventscript_vm_recovered.json")
        rc = 1
    s = manifest["summary"]
    if (s["condition_classes"], s["bcs"], s["cbs"], s["used_classes"]) != (53, 46, 7, 41):
        print(f"MISMATCH summary invariants: {s}")
        rc = 1
    if rc == 0:
        print(
            f"check OK: 53 conditions, exact={s['exact']} delegated_gate={s['delegated_gate']} "
            f"delegated_int_compare={s['delegated_int_compare']} delegated={s['delegated']}"
        )
    if args.exe is not None:
        exe_rc = verify_exe(args.exe, manifest)
        rc = max(rc, exe_rc)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
