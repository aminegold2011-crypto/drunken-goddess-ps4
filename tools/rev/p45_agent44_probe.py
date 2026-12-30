#!/usr/bin/env python3
"""Deterministic RE probe for p45 helper slice (agent-44).

Scope: BCS_GameUserSettings native function table at 0x1479065f0 (31 entries)
and the helper bodies those thunks reach.  Excludes SaveSettings (0x144d19b70)
and the BCS_GameUserSettings vtable overrides (agent-50 / owner slice).

The probe is stdlib-only.  It parses the PE file directly so anchors and
constant bytes can be verified against the pinned shipping executable, and it
contains pure-Python reference models of the recovered arithmetic.  Those
models are pinned by hand-derived test vectors (``selftest``) and exported in
``analysis/rev/p45_agent44_bcs_settings.json``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p45_agent44.bcs_settings.v1"
EXE_NAME = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXE_SIZE = 151393064
IMAGE_BASE = 0x140000000
TABLE_VA = 0x1479065F0
TABLE_COUNT = 31
CLASS_NAME_VA = 0x1479067E0  # UTF-16 "BCS_GameUserSettings" right after table

# --------------------------------------------------------------------------
# Metadata recovered from disassembly (see docs/rev/p45_agent44_bcs_settings.md)
# --------------------------------------------------------------------------
TABLE = [
    {"index": 0, "name": "AdvanceTextReveal", "thunk": 0x144D1BC00, "core": 0x144DB6BF0,
     "params": ["cur:int* (read/write)", "target:int"], "returns": "void",
     "summary": "Advance *cur toward target by reveal delta (see reveal_step); fallback flag or interval==0 jumps to target."},
    {"index": 1, "name": "AdvanceTextRevealCount", "thunk": 0x144D1BCE0, "core": 0x144DB6D50,
     "params": ["cur:int", "target:int"], "returns": "int",
     "summary": "Same delta logic as index 0, returns min(target, cur+delta)."},
    {"index": 2, "name": "GetBacchusUserSettings", "thunk": 0x144D1E520, "core": 0x144DB7280,
     "params": [], "returns": "BCS_GameUserSettings* (or null)",
     "summary": "Resolve singleton from global 0x1489a1348 (0x1430490d0 + 0x144d09080 + GC token check); null if unavailable."},
    {"index": 3, "name": "GetBorderlessRenderResolution", "thunk": 0x144D1E640, "core": 0x144DB7490,
     "params": [], "returns": "FIntPoint (qword)",
     "summary": "Copies qword [this+0x1f4] to result."},
    {"index": 4, "name": "GetFrameRateIndex", "thunk": 0x144D1F800, "core": 0x144DB77F0,
     "params": [], "returns": "int",
     "summary": "0 if 0<[this+0xf8]<=30.0; else if VSync flag (0x14136ccc0) then 2 if rate<=0 else 1, else 1."},
    {"index": 5, "name": "GetLookSensitivity", "thunk": 0x144D1FFE0, "core": 0x144DB7870,
     "params": ["axis:FEnum(uint8)"], "returns": "int",
     "summary": "Clamp int at this+(axis==1?0x1d8:0x1d4) into [1,10]."},
    {"index": 6, "name": "GetLookSensitivityScale", "thunk": 0x144D20070, "core": 0x144DB78A0,
     "params": ["axis:FEnum(uint8)"], "returns": "float",
     "summary": "Clamp sensitivity 1..10, then 0x144db3e00(config, axis, value): TArray<float> at +0xd8 (axis!=1) or +0xe8 (axis==1), entry value-1, else 1.0f."},
    {"index": 7, "name": "GetMoveKeyPreset", "thunk": 0x144D201B0, "core": 0x144DB7920,
     "params": [], "returns": "FName (qword)",
     "summary": "Exact lookup of qword [this+0x1ec] in config preset array (+0x128,stride 0x58,count +0x130); if found return stored, else 0 (NAME_None) when empty else first entry FName."},
    {"index": 8, "name": "GetMoveKeyPresetIndex", "thunk": 0x144D201F0, "core": 0x144DB79B0,
     "params": [], "returns": "int",
     "summary": "Resolve effective preset FName as index 7 then 0x144db3da0 lookup; -1 if absent (or empty list)."},
    {"index": 9, "name": "GetQualityIndex", "thunk": 0x144D205F0, "core": 0x144DB7A60,
     "params": [], "returns": "int",
     "summary": "-1 if config+0x40==0; cur=vtable[0x2c8](this); if cur<0 cur=min of 11 ints at this+0x34..0x5c; argmin |config+0x38[i]-cur| (ties keep lower index)."},
    {"index": 10, "name": "GetSearchFieldOfView", "thunk": 0x144D20C30, "core": 0x144DB7BC0,
     "params": [], "returns": "int",
     "summary": "Snap raw [this+0x1e0] on grid config+0x100/+0x104/+0x108 (snap_grid formula, double math, +0.5, cvtsd2si, sar 1)."},
    {"index": 11, "name": "GetSearchMoveSpeedPercent", "thunk": 0x144D20C60, "core": 0x144DB7D20,
     "params": [], "returns": "int",
     "summary": "Snap raw [this+0x1e4] on grid config+0x114/+0x118/+0x11c (same formula)."},
    {"index": 12, "name": "GetTextRevealIntervalSeconds", "thunk": 0x144D21970, "core": 0x144DB7E00,
     "params": [], "returns": "float",
     "summary": "Static-like: resolves singleton and ignores wrapper this; interval=[singleton+0x1fc], effective param 0x144db74a0; returns 0.001f on flag or interval==0, max(param.value,0.001f) if interval==1.0, else max(delta/x,1/30)."},
    {"index": 13, "name": "GetTextSpeedParam", "thunk": 0x144D219A0, "core": 0x144DB7F50,
     "params": [], "returns": "struct{float value@0; int32 n@4; uint8 flag@8}",
     "summary": "Lookup config+0xc0 12-byte entry at type index byte[this+0x1c0]; if out of range fallback {0.1f,1,0}. Does NOT honor +0x200 override (unlike 0x144db74a0)."},
    {"index": 14, "name": "GetWindowModeIndex", "thunk": 0x144D21EC0, "core": 0x144DB8000,
     "params": [], "returns": "int",
     "summary": "raw=0x1428838a0(this)=map([this+0xb0]); result raw 0->1, 1->2, 2->0, other->2."},
    {"index": 15, "name": "IsLookYInverted", "thunk": 0x144D23AE0, "core": 0x144DB80A0,
     "params": ["axis:FEnum(uint8)"], "returns": "bool",
     "summary": "Read byte [this+(axis==1?0x1e9:0x1e8)]."},
    {"index": 16, "name": "IsSpecialScreenEffectEnabled", "thunk": 0x144D241B0, "core": None,
     "params": [], "returns": "bool",
     "summary": "Inline wrapper (no FFrame parse): returns byte [this+0x1dc]."},
    {"index": 17, "name": "RunQualityBenchmark", "thunk": 0x144D27720, "core": 0x144DB8350,
     "params": ["apply:FBool(bool)"], "returns": "int",
     "summary": "Snapshot quality state (0x38 scalar bytes + two TArrays); QPC; vtable[0x330](this,10,1.0,1.0); QPC; raw=[this+0x124]; multiplier=0x144db3440(config,raw,byte[0x1489c3b99]); valid=(raw>0 && _finite(raw)); optional borderless candidate update via 0x144db3710 when apply&&valid&&mode==1 (unchanged pair -> global 0x14891f288); compute res scale; if valid: idx=0x144db3b50; if idx!=-1 restore snapshot, SetQualityIndex(idx), 0x142d90c00(this+0x30,0), return idx; else restore snapshot and return -1."},
    {"index": 18, "name": "SetBorderlessRenderResolution", "thunk": 0x144D27D40, "core": 0x144DB8800,
     "params": ["value:FStruct(FIntPoint 8 bytes)"], "returns": "void",
     "summary": "Write qword [this+0x1f4] = arg."},
    {"index": 19, "name": "SetFrameRateIndex", "thunk": 0x144D28770, "core": 0x144DB88B0,
     "params": ["index:int"], "returns": "void",
     "summary": "0 -> vsync byte +0x28=0, rate +0xf8=30.0f; 1 -> vsync=1, 60.0f; 2 -> vsync=1, 0.0f; other -> vsync=1, 60.0f."},
    {"index": 20, "name": "SetLookSensitivity", "thunk": 0x144D28C50, "core": 0x144DB8910,
     "params": ["axis:FEnum(uint8)", "value:int"], "returns": "void",
     "summary": "Clamp value to [1,10]; write this+(axis==1?0x1d8:0x1d4)."},
    {"index": 21, "name": "SetLookSensitivityAll", "thunk": 0x144D28D20, "core": 0x144DB8940,
     "params": ["value:int"], "returns": "void",
     "summary": "Clamp value [1,10]; write both +0x1d4 and +0x1d8."},
    {"index": 22, "name": "SetLookYInverted", "thunk": 0x144D28DB0, "core": 0x144DB8970,
     "params": ["axis:FEnum(uint8)", "value:FBool(bool)"], "returns": "void",
     "summary": "Write byte this+(axis==1?0x1e9:0x1e8) = value."},
    {"index": 23, "name": "SetLookYInvertedAll", "thunk": 0x144D28E80, "core": 0x144DB8990,
     "params": ["value:FBool(bool)"], "returns": "void",
     "summary": "Write byte +0x1e8 and +0x1e9 = value."},
    {"index": 24, "name": "SetMoveKeyPreset", "thunk": 0x144D29050, "core": 0x144DB89A0,
     "params": ["name:FName(qword)"], "returns": "void",
     "summary": "Validate name in config preset array; no-op if invalid or unchanged; else store +0x1ec, then notification/compaction code using globals 0x14874f590/0x14874f598/0x14874f59c/0x14874f5a0/0x14874f5a4 (vtable+0x50/+0x28, 0x141151930, 0x1411400d0), then iterate subsystem array [0x1489a1348+0x12b0]/count+0x12b8 invoking callbacks through 0x142fafdd0 (downstream types not classified)."},
    {"index": 25, "name": "SetMoveKeyPresetByIndex", "thunk": 0x144D290E0, "core": 0x144DB8C20,
     "params": ["index:int"], "returns": "void",
     "summary": "If 0<=index<config+0x130: call SetMoveKeyPreset(config+0x128+index*0x58 FName)."},
    {"index": 26, "name": "SetQualityIndex", "thunk": 0x144D29330, "core": 0x144DB8C90,
     "params": ["index:int"], "returns": "void",
     "summary": "If 0<=index<config+0x40: vtable[0x2c0](this, config+0x38[index]); this+0x50=config+0x84; this+0x30=0x144db7b40(this)."},
    {"index": 27, "name": "SetSearchFieldOfView", "thunk": 0x144D293C0, "core": 0x144DB8D10,
     "params": ["value:int"], "returns": "void",
     "summary": "Store +0x1e0=value then call GetSearchFieldOfView and store snapped result back."},
    {"index": 28, "name": "SetSearchMoveSpeedPercent", "thunk": 0x144D29450, "core": 0x144DB8D30,
     "params": ["value:int"], "returns": "void",
     "summary": "Store +0x1e4=value then inline snap on config+0x114/+0x118/+0x11c and store snapped result back."},
    {"index": 29, "name": "SetSpecialScreenEffectEnabled", "thunk": 0x144D29A70, "core": None,
     "params": ["value:FBool(bool)"], "returns": "void",
     "summary": "Full wrapper parses FBool then inline writes byte [this+0x1dc] = (arg != 0)."},
    {"index": 30, "name": "SetWindowModeIndex", "thunk": 0x144D29C80, "core": 0x144DB8E20,
     "params": ["index:int"], "returns": "void",
     "summary": "Map index 0->2, 1->0, other->1; tail-call 0x14289b550(this, mapped)."},
]

CORES = {e["index"]: e["core"] for e in TABLE if e["core"]}


# Direct call site inside each table thunk that targets the core (verified rel32); entries 16 and 29 are inline.
CALL_SITES = {
    0: 0x144d1bcbc,
    1: 0x144d1bd8d,
    2: 0x144d1e53c,
    3: 0x144d1e663,
    4: 0x144d1f81e,
    5: 0x144d20053,
    6: 0x144d200e3,
    7: 0x144d201d3,
    8: 0x144d2020e,
    9: 0x144d2060e,
    10: 0x144d20c4e,
    11: 0x144d20c7e,
    12: 0x144d2198c,
    13: 0x144d219c3,
    14: 0x144d21ede,
    15: 0x144d23b53,
    17: 0x144d2779a,
    18: 0x144d27da6,
    19: 0x144d287de,
    20: 0x144d28d04,
    21: 0x144d28d8e,
    22: 0x144d28e68,
    23: 0x144d28ef2,
    24: 0x144d290c0,
    25: 0x144d2914e,
    26: 0x144d2939e,
    27: 0x144d2942e,
    28: 0x144d294be,
    30: 0x144d29cee,
}


HELPERS = [
    {"va": 0x144CEC630, "role": "Get BCS_DeveloperSettings_UserSettings accessor wrapper (bool arg selects 0x148afc818 / 0x148afc820; constructs via 0x1413ec640 with names '/Script/Bacchus' + 'BCS_DeveloperSettings_UserSettings' + 'Game').", "confidence": "confirmed"},
    {"va": 0x1413EE610, "role": "vtable[0x3f0] lazy getter resolving wrapper+0x118 config object.", "confidence": "confirmed"},
    {"va": 0x144DB3DA0, "role": "FName preset lookup: exact qword compare against entries at config+0x128 (stride 0x58, count +0x130); returns index or -1.", "confidence": "confirmed"},
    {"va": 0x144DB3E00, "role": "Sensitivity curve: TArray<float> at config+0xd8 (axis != 1) or config+0xe8 (axis==1), count at +8; value is 1-based; fallback 1.0f.", "confidence": "confirmed"},
    {"va": 0x142883420, "role": "Read float [this+0xf8] (FrameRateLimit).", "confidence": "confirmed"},
    {"va": 0x14289C970, "role": "Write byte [this+0x28] = dl (VSync flag).", "confidence": "confirmed"},
    {"va": 0x14289B540, "role": "Write float [this+0xf8] = xmm1 (FrameRateLimit).", "confidence": "confirmed"},
    {"va": 0x1428838A0, "role": "Read dword [this+0xb0] and map 0->0, 1->1, other->2.", "confidence": "confirmed"},
    {"va": 0x142884F00, "role": "Copy dwords [this+0x88], [this+0x8c] (ResolutionSizeX/Y) to result pair.", "confidence": "confirmed"},
    {"va": 0x14289B550, "role": "Internal window-mode setter: if [this+0xb0]!=arg map arg 0->0,1->1,else->2; [this+0xb0]=mapped; [this+0x100]=0; if byte[this+0x108]==0 maxss([this+0x30],0) else this+0x30=vtable[0x320](this).", "confidence": "confirmed"},
    {"va": 0x1428832A0, "role": "Query current display/borderless resolution pair: if global 0x148946490 non-null calls 0x141605890 else TLS/game-thread path; then TMap call 0x1415aa060 on this+0xc0/+0xd0 (entry stride 0x70) subtracts fields +0x40/+0x48 and +0x44/+0x4c; writes/returns 2 ints. Internal object semantics partly unresolved.", "confidence": "confirmed_partial"},
    {"va": 0x142D7FFF0, "role": "Min of eleven int32 at [base+0x4..0x2c] (called with this+0x30).", "confidence": "confirmed"},
    {"va": 0x144DB3AA0, "role": "Resolution percent: (override,current) valid iff all 4 ints >0 and override.height < current.height; then clamp(100.0f*override.height/current.height,0,100), else 100.0f.", "confidence": "confirmed"},
    {"va": 0x144DB7B40, "role": "Quality scale: if 0x1428838a0(this)==1 -> 0x144db3aa0(config, [this+0x1f4], current_pair_from_0x1428832a0); else 100.0f.", "confidence": "confirmed"},
    {"va": 0x144DB73F0, "role": "Resolution pair for quality input: if window mode raw==1 then current pair * (percent*0.02f) + 0.5f, cvtss2si>>1 each; else raw [this+0x88],[this+0x8c].", "confidence": "confirmed"},
    {"va": 0x144DB40F0, "role": "Resolution scale formula: if dims/base/f70 valid -> res * min(pow((baseW*baseH)/(w*h), f70), max(f74,1.0)), else res.", "confidence": "confirmed"},
    {"va": 0x144DB3B50, "role": "Quality index from resolution: count float32 thresholds <= res in array config+0x50 (count +0x58, cmpleps/comiss), clamp to [0, config+0x40-1]; -1 if config+0x40==0.", "confidence": "confirmed"},
    {"va": 0x144DB3440, "role": "Benchmark multiplier: if r8b!=0 or res<=0 or !_finite(res) or !_finite(config+0x64) or config+0x64<=1.0 -> res else res*config+0x64.", "confidence": "confirmed"},
    {"va": 0x144DB3710, "role": "Benchmark candidate pick: preconditions config+0x7c!=0, res>0 finite, config+0x40!=0, current.height>=config+0x78; build candidates via 0x144db34b0; scan reverse skipping height<config+0x78, recompute scale, accept first candidate whose 0x144db3b50 index == config+0x40-1; else last valid candidate or current.", "confidence": "confirmed_partial"},
    {"va": 0x144DB34B0, "role": "Benchmark candidate list builder from config+0xa0 (qword pairs, count +0xa8): invalid current -> copy config array; else for each {a,b} with 0<b<current.height, dedupe by b, width= a if |a-scaledW|<=1 else scaledW where scaledW=round_half_even(2*b*curW/curH+0.5)>>1; append current pair; then calls 0x144db1bc0 (unresolved postprocess).", "confidence": "confirmed_partial"},
    {"va": 0x144DB6970, "role": "Copy quality snapshot: copy 0x38 bytes dword-wise then two 16-byte blocks at +0x38/+0x48 via 0x14138fc30.", "confidence": "confirmed"},
    {"va": 0x144DB1BC0, "role": "Postprocess called by 0x144db34b0 on candidate array (quickselect/partition-like code); semantics unresolved.", "confidence": "blocker"},
]

SELF_FIELDS = [
    {"offset": "0x28", "type": "uint8", "name": "bUseVSync", "evidence": "0x14289c970 write from SetFrameRateIndex"},
    {"offset": "0x30", "type": "float", "name": "qualityScale", "evidence": "0x144db7b40 result; snapshot/restore in RunQualityBenchmark"},
    {"offset": "0x34..0x5c", "type": "int32[11]", "name": "scalabilityGroupValues", "evidence": "RunQualityBenchmark snapshot copies 14 dwords +0x30..+0x64 (float + 11 int32 + 2 floats); 0x142d7fff0 min reads [+4..+0x2c] = 11 ints"},
    {"offset": "0x50", "type": "int32", "name": "scalabilityGroupValues[7]", "evidence": "SetQualityIndex writes config+0x84"},
    {"offset": "0x60", "type": "float", "name": "qualityFloat60", "evidence": "RunQualityBenchmark snapshot"},
    {"offset": "0x64", "type": "float", "name": "qualityFloat64", "evidence": "RunQualityBenchmark snapshot"},
    {"offset": "0x68", "type": "ptr", "name": "qualityArray68.data", "evidence": "RunQualityBenchmark snapshot TArray element size 4"},
    {"offset": "0x70", "type": "int32", "name": "qualityArray68.count", "evidence": "RunQualityBenchmark snapshot TArray count"},
    {"offset": "0x78", "type": "ptr", "name": "qualityArray78.data", "evidence": "RunQualityBenchmark snapshot TArray element size 4"},
    {"offset": "0x80", "type": "int32", "name": "qualityArray78.count", "evidence": "RunQualityBenchmark snapshot TArray count"},
    {"offset": "0x88", "type": "int32", "name": "ResolutionSizeX", "evidence": "0x142884f00 read"},
    {"offset": "0x8c", "type": "int32", "name": "ResolutionSizeY", "evidence": "0x142884f00 read"},
    {"offset": "0xb0", "type": "int32", "name": "FullscreenModeRaw", "evidence": "0x1428838a0 map; 0x14289b550 write"},
    {"offset": "0xf8", "type": "float", "name": "FrameRateLimit", "evidence": "0x142883420 read; 0x14289b540 write"},
    {"offset": "0x100", "type": "int32", "name": "windowModeRelated100", "evidence": "zeroed by 0x14289b550"},
    {"offset": "0x108", "type": "uint8", "name": "windowModeRelated108", "evidence": "branch in 0x14289b550"},
    {"offset": "0x118", "type": "ptr", "name": "DeveloperSettingsObject", "evidence": "lazy config resolution in 0x144cec630 wrapper"},
    {"offset": "0x124", "type": "float", "name": "benchmarkRawScore", "evidence": "RunQualityBenchmark reads [this+0x124] after vtable[0x330] benchmark call"},
    {"offset": "0x1c0", "type": "uint8", "name": "TextSpeedType", "evidence": "GetTextSpeedParam reads byte"},
    {"offset": "0x1c4..0x1d0", "type": "int32[4]", "name": "SoundVolumeMaster/BGM/SE/Voice", "evidence": "owner p45 ctor/ini evidence; not touched by 31 entries"},
    {"offset": "0x1d4", "type": "int32", "name": "LookSensitivityMouse", "evidence": "Get/SetLookSensitivity axis!=1"},
    {"offset": "0x1d8", "type": "int32", "name": "LookSensitivityGamepad", "evidence": "Get/SetLookSensitivity axis==1"},
    {"offset": "0x1dc", "type": "uint8", "name": "bSpecialScreenEffect", "evidence": "inline getter/setter wrappers"},
    {"offset": "0x1e0", "type": "int32", "name": "SearchFieldOfView", "evidence": "Get/SetSearchFieldOfView"},
    {"offset": "0x1e4", "type": "int32", "name": "SearchMoveSpeedPercent", "evidence": "Get/SetSearchMoveSpeedPercent"},
    {"offset": "0x1e8", "type": "uint8", "name": "bInvertLookYMouse", "evidence": "Is/SetLookYInverted axis!=1"},
    {"offset": "0x1e9", "type": "uint8", "name": "bInvertLookYGamepad", "evidence": "Is/SetLookYInverted axis==1"},
    {"offset": "0x1ec", "type": "FName (qword)", "name": "MoveKeyPreset", "evidence": "Get/SetMoveKeyPreset"},
    {"offset": "0x1f4", "type": "FIntPoint (int32 x,y)", "name": "BorderlessRenderResolution", "evidence": "Get/SetBorderlessRenderResolution"},
    {"offset": "0x1fc", "type": "float", "name": "DialogueTextSpeedScale", "evidence": "GetTextRevealIntervalSeconds reads interval"},
    {"offset": "0x200", "type": "uint8", "name": "bDialogueIgnoreUserTextSpeed", "evidence": "0x144db74a0 override selector"},
]

CONFIG_FIELDS = [
    {"offset": "0x38", "type": "int32*", "name": "qualityLevelValues.data", "evidence": "GetQualityIndex/SetQualityIndex"},
    {"offset": "0x40", "type": "int32", "name": "qualityLevelCount", "evidence": "GetQualityIndex/SetQualityIndex/0x144db3b50/0x144db3710"},
    {"offset": "0x50", "type": "float*", "name": "qualityResolutionThresholds.data", "evidence": "0x144db3b50 and inlined copy in 0x144db3710 compare entries with cmpleps/comiss (float32), not integer"},
    {"offset": "0x58", "type": "int32", "name": "qualityResolutionThresholds.count", "evidence": "0x144db3b50/0x144db3710 loop count (independent of quality count at +0x40)"},
    {"offset": "0x64", "type": "float", "name": "benchmarkMultiplier", "evidence": "0x144db3440"},
    {"offset": "0x68", "type": "int32", "name": "scaleBaseWidth", "evidence": "0x144db40f0"},
    {"offset": "0x6c", "type": "int32", "name": "scaleBaseHeight", "evidence": "0x144db40f0"},
    {"offset": "0x70", "type": "float", "name": "scaleExponent", "evidence": "0x144db40f0 pow exponent"},
    {"offset": "0x74", "type": "float", "name": "scaleCap", "evidence": "0x144db40f0 maxss(cap,1.0)"},
    {"offset": "0x78", "type": "int32", "name": "benchmarkMinHeight", "evidence": "0x144db3710 precheck and candidate filter"},
    {"offset": "0x7c", "type": "uint8", "name": "benchmarkCandidateEnabled", "evidence": "0x144db3710 precheck"},
    {"offset": "0x84", "type": "int32", "name": "defaultQualityRelatedValue", "evidence": "SetQualityIndex copies to self+0x50"},
    {"offset": "0xa0", "type": "qword*", "name": "benchmarkCandidateResolutions.data", "evidence": "0x144db34b0"},
    {"offset": "0xa8", "type": "int32", "name": "benchmarkCandidateResolutions.count", "evidence": "0x144db34b0"},
    {"offset": "0xc0", "type": "struct[12]*", "name": "textSpeedParamTable.data", "evidence": "0x144db74a0/GetTextSpeedParam"},
    {"offset": "0xc8", "type": "int32", "name": "textSpeedParamTable.count", "evidence": "bounds check"},
    {"offset": "0xd0", "type": "int32", "name": "forcedTextSpeedTypeIndex", "evidence": "0x144db74a0 override clamp 0..3"},
    {"offset": "0xd8", "type": "TArray<float> (ptr@0,count@8)", "name": "sensitivityCurveAxis0", "evidence": "0x144db3e00 axis!=1"},
    {"offset": "0xe8", "type": "TArray<float> (ptr@0,count@8)", "name": "sensitivityCurveAxis1", "evidence": "0x144db3e00 axis==1"},
    {"offset": "0x100", "type": "int32", "name": "searchFovMin", "evidence": "GetSearchFieldOfView"},
    {"offset": "0x104", "type": "int32", "name": "searchFovMax", "evidence": "GetSearchFieldOfView"},
    {"offset": "0x108", "type": "int32", "name": "searchFovDivs", "evidence": "GetSearchFieldOfView"},
    {"offset": "0x114", "type": "int32", "name": "searchMoveSpeedMin", "evidence": "GetSearchMoveSpeedPercent"},
    {"offset": "0x118", "type": "int32", "name": "searchMoveSpeedMax", "evidence": "GetSearchMoveSpeedPercent"},
    {"offset": "0x11c", "type": "int32", "name": "searchMoveSpeedDivs", "evidence": "GetSearchMoveSpeedPercent"},
    {"offset": "0x128", "type": "struct[0x58]*", "name": "moveKeyPresets.data (FName@0, FString@0x48, int@0x50)", "evidence": "0x144db3da0/SetMoveKeyPresetByIndex/GetMoveKeyPreset fallback"},
    {"offset": "0x130", "type": "int32", "name": "moveKeyPresets.count", "evidence": "preset lookups"},
]

CONSTANTS = [
    {"va": 0x146926338, "value": 1.0, "kind": "f32", "bytes": "0000803f", "use": "1.0f thresholds / interval==1.0 / fallback scale"},
    {"va": 0x1469262C4, "value": 0.0010000000474974513, "kind": "f32", "bytes": "6f12833a", "use": "0.001f text-speed floor and fallback interval"},
    {"va": 0x146952CF4, "value": 0.10000000149011612, "kind": "f32", "bytes": "cdcccc3d", "use": "0.1f interval floor"},
    {"va": 0x146926430, "value": -0.5, "kind": "f32", "bytes": "000000bf", "use": "-0.5f rounding bias"},
    {"va": 0x147163318, "value": 0.06666667014360428, "kind": "f32", "bytes": "8988883d", "use": "1/15f text reveal divisor"},
    {"va": 0x146C1DAC8, "value": 0.03333333507180214, "kind": "f32", "bytes": "8988083d", "use": "1/30f minimum interval"},
    {"va": 0x146926380, "value": 0.5, "kind": "f64", "bytes": "000000000000e03f", "use": "0.5 double grid rounding bias"},
    {"va": 0x146952F20, "value": 30.0, "kind": "f32", "bytes": "0000f041", "use": "frame rate 30.0f"},
    {"va": 0x14694ED94, "value": 60.0, "kind": "f32", "bytes": "00007042", "use": "frame rate 60.0f"},
    {"va": 0x1469263F0, "value": 100.0, "kind": "f32", "bytes": "0000c842", "use": "100.0f resolution percent default"},
    {"va": 0x146A81350, "value": 0.019999999552965164, "kind": "f32", "bytes": "0ad7a33c", "use": "0.02f percent scale in 0x144db73f0"},
    {"va": 0x14692631C, "value": 0.5, "kind": "f32", "bytes": "0000003f", "use": "0.5f single-precision round bias"},
    {"va": 0x14692ABA0, "kind": "bytes16", "bytes": "01000000010000000100000001000000", "use": "cmpleps all-ones mask"},
]

STRING_ANCHORS = [
    {"va": 0x1478BC100, "encoding": "utf-16le", "text": "BCS_DeveloperSettings_UserSettings"},
    {"va": 0x1478458C0, "encoding": "utf-16le", "text": "/Script/Bacchus"},
    {"va": 0x146939A30, "encoding": "utf-16le", "text": "Game"},
    {"va": 0x1479067E0, "encoding": "utf-16le", "text": "BCS_GameUserSettings"},
]

ANCHORS = [
    {"va": '0x144d1bc00', "bytes": '48895c24084889742418', "insns": 2, "note": 'thunk0 AdvanceTextReveal prologue'},
    {"va": '0x144db7490', "bytes": '488b81f4010000488902488bc2', "insns": 3, "note": 'GetBorderlessRenderResolution core reads +0x1f4'},
    {"va": '0x144db8800', "bytes": '488991f4010000c3', "insns": 2, "note": 'SetBorderlessRenderResolution core writes +0x1f4'},
    {"va": '0x144db892e', "bytes": '448981d8010000c3', "insns": 2, "note": 'SetLookSensitivity write +0x1d8'},
    {"va": '0x144db8936', "bytes": '448981d4010000c3', "insns": 2, "note": 'SetLookSensitivity write +0x1d4'},
    {"va": '0x144db8975', "bytes": '448881e9010000c3', "insns": 2, "note": 'SetLookYInverted write +0x1e9'},
    {"va": '0x144db897d', "bytes": '448881e8010000c3', "insns": 2, "note": 'SetLookYInverted write +0x1e8'},
    {"va": '0x144db8990', "bytes": '8891e80100008891e9010000c3', "insns": 3, "note": 'SetLookYInvertedAll writes both'},
    {"va": '0x144db80a0', "bytes": '80fa0175080fb681e9010000c30fb681e8010000c3cccc', "insns": 8, "note": 'IsLookYInverted core select +0x1e9/+0x1e8'},
    {"va": '0x1428838a0', "bytes": '8b91b000000085d2741183fa017406b802000000c3b801000000c333c0c3', "insns": 11, "note": '0x1428838a0 maps +0xb0 0/1/else->0/1/2'},
    {"va": '0x142883420', "bytes": 'f30f1081f8000000c3', "insns": 2, "note": '0x142883420 reads +0xf8 float'},
    {"va": '0x14289c970', "bytes": '885128', "insns": 1, "note": '0x14289c970 writes vsync byte +0x28'},
    {"va": '0x14289b540', "bytes": 'f30f1189f8000000', "insns": 1, "note": '0x14289b540 writes +0xf8 float'},
    {"va": '0x144db7813', "bytes": '0f2f3506b7b901771233c00f28742430', "insns": 4, "note": 'GetFrameRateIndex compares <=30.0'},
    {"va": '0x144db7831', "bytes": 'e88a545bfc84c0741a33c00f2ff7', "insns": 5, "note": 'GetFrameRateIndex vsync branch'},
    {"va": '0x144db88d1', "bytes": 'f30f1035bb64b901b201eb0af30f10353ba6b90132d2', "insns": 5, "note": 'SetFrameRateIndex default 60.0 vsync=1'},
    {"va": '0x144db88dd', "bytes": 'f30f10353ba6b90132d2e88440aefd0f28ce488bcb', "insns": 5, "note": 'SetFrameRateIndex index0 30.0 vsync=0'},
    {"va": '0x144db7bc0', "bytes": '48895c2408574883ec20488bf933c9e85c4af3ff488bd84883b818010000007508488bc8e8276a63fc488b931801000041bb01000000448b87e0010000458bd38b9a000100008b8208010000413bc3440f4fd08b82040100002bc39941f7fa66410f6ec2413bc3f30fe6c0440f4fd88bc3458bcb450fafca4403cb453bc1418bc9410f4cc83bd90f4cc12bc3660f6ec8f30fe6c9f20f58c9f20f5ec8f20f580d1ce7b601f2480f2dd148d1fa8bca410fafca03cb413bc9440f4cda450fafda418d0c1b3bd90f4cd98bc3488b5c24304883c4205fc3cccccccccccccccccccccc', "insns": 69, "note": 'GetSearchFieldOfView full 69 insns (snap)'},
    {"va": '0x144db7d20', "bytes": '48895c2408574883ec20488bf933c9e8fc48f3ff488bd84883b818010000007508488bc8e8c76863fc488b931801000041bb01000000448b87e4010000458bd38b9a140100008b821c010000413bc3440f4fd08b82180100002bc39941f7fa66410f6ec2413bc3f30fe6c0440f4fd88bc3458bcb450fafca4403cb453bc1418bc9410f4cc83bd90f4cc12bc3660f6ec8f30fe6c9f20f58c9f20f5ec8f20f580dbce5b601f2480f2dd148d1fa8bca410fafca03cb413bc9440f4cda450fafda418d0c1b3bd90f4cd98bc3488b5c24304883c4205fc3cccccccccccccccccccc', "insns": 68, "note": 'GetSearchMoveSpeedPercent full 68 insns (snap)'},
    {"va": '0x144db8d10', "bytes": '40534883ec20488bd9', "insns": 3, "note": 'SetSearchFieldOfView store + getter resnap'},
    {"va": '0x144db8d30', "bytes": '48895c2408574883ec20', "insns": 3, "note": 'SetSearchMoveSpeedPercent store then inline snap'},
    {"va": '0x144db7a96', "bytes": 'b8ffffffff488b5c24384883c4205f', "insns": 4, "note": 'GetQualityIndex empty count -> -1'},
    {"va": '0x144db7ab9', "bytes": '488d4f30e82e85fcfd448bd08b7b40', "insns": 4, "note": 'GetQualityIndex fallback min(ints)'},
    {"va": '0x144db7af0', "bytes": '428b049e412bc28bd0', "insns": 3, "note": 'GetQualityIndex nearest scan'},
    {"va": '0x144db8cdb', "bytes": '8b14baff90c00200008b8384000000488bce894650e84beefffff30f114630', "insns": 7, "note": 'SetQualityIndex apply level / default quality / res scale'},
    {"va": '0x144db7b40', "bytes": '40574883ec20488bf9e852bdacfd83f801755233c948895c2430', "insns": 8, "note": '0x144db7b40 resolution percentage head'},
    {"va": '0x144db73f0', "bytes": '48895c2408574883ec20488bda488bf9e89bc4acfd488bcf83f8017563488d542440e889beacfd488bcfe821070000f30f5905299fcc01', "insns": 14, "note": '0x144db73f0 borderless current resolution path'},
    {"va": '0x144db40f0', "bytes": '40534883ec308b5168488bd90f297424200f28f185d27e7c8b496c85c97e754585c07e70498bc048c1e82085c07e65f30f1063700f57c00f2fe07658', "insns": 21, "note": '0x144db40f0 pow resolution scale formula'},
    {"va": '0x144db3b50', "bytes": '448b59400f28d10fc6d200488bc14585db7506', "insns": 6, "note": '0x144db3b50 level index head'},
    {"va": '0x144db3aa0', "bytes": '4585c07e4549c1e8204585c07e3c', "insns": 5, "note": '0x144db3aa0 resolution percent head'},
    {"va": '0x144db3440', "bytes": '40534883ec300f297424200f28f1488bd94584c075480f57c00f2ff07640', "insns": 10, "note": '0x144db3440 benchmark multiplier head'},
    {"va": '0x144db3710', "bytes": '4c894c2420535741574881ec8000000080797c00498bd90f297424604c8bfa440f29442440', "insns": 10, "note": '0x144db3710 candidate pick head'},
    {"va": '0x144db6970', "bytes": '48895c2408574883ec208b02', "insns": 4, "note": '0x144db6970 struct snapshot copy head'},
    {"va": '0x144db74a0', "bytes": '48895c24084889742410574883ec3080b90002000000488bda488bf1755233c9e86b51f3ff488bf84883b818010000007508488bc8e8367163fc488b97180100000fb686c00100003b82c80000007d6f488d0c40488b82c0000000f20f100488', "insns": 22, "note": '0x144db74a0 text speed param resolution'},
    {"va": '0x144db7f50', "bytes": '48895c24084889742410574883ec30488bf1488bfa33c9e8c446f3ff488bd84883b818010000007508488bc8e88f6663fc488b93180100000fb686c0010000', "insns": 15, "note": 'GetTextSpeedParam reads +0x1c0'},
    {"va": '0x144db7e00', "bytes": '40574883ec40488b0d3b95be03bf0100000048895c24504885c97457e8af1229fe488bd84885c0742533c9', "insns": 12, "note": 'GetTextRevealIntervalSeconds singleton resolution'},
    {"va": '0x144db7ec5', "bytes": 'f30f5f05f7e3b60148c1e9200f2e0d60e4b6017463f30f5f0d12aeb9013bcf8bc70f4fc1', "insns": 8, "note": 'GetTextRevealIntervalSeconds clamp/formula head'},
    {"va": '0x144db7f03', "bytes": 'f30f59050db43a02f30f5cc8f30f2dc1d1f8f7d83bc70f4cc7', "insns": 7, "note": 'GetTextRevealIntervalSeconds delta/interval math'},
    {"va": '0x144db6cd2', "bytes": '0f2e0d5ff6b6017446f30f5f0d11c0b9010f57d2660f6ec2f30f5f05d2f5b601f30f2ad1f30f5ed0', "insns": 8, "note": 'AdvanceTextReveal interval==1 and delta math'},
    {"va": '0x144db6d12', "bytes": 'f30f2dc9d1f9f7d9413bce410f4cce', "insns": 5, "note": 'AdvanceTextReveal rounding/negate/min1'},
    {"va": '0x144db89d8', "bytes": '488bd3e8c0b3ffff83f8ff0f841e020000', "insns": 4, "note": 'SetMoveKeyPreset validate + same check'},
    {"va": '0x144db89fd', "bytes": '8b0da16b9903448b058e6b9903ffc148896c24504032ed890d8a6b9903418d40ff4863f8', "insns": 8, "note": 'SetMoveKeyPreset listener scan init'},
    {"va": '0x144db8a47', "bytes": '488b01488bd3ff505084c0', "insns": 4, "note": 'SetMoveKeyPreset vtable+0x50 notify'},
    {"va": '0x144db8b2b', "bytes": '488b051688be034885c00f84c7000000488b98b0120000486380b8120000488d3cc3', "insns": 6, "note": 'SetMoveKeyPreset subsystem array head'},
    {"va": '0x144db8c64', "bytes": '488b9228010000486bcb58488b1411488bcee825fdffff', "insns": 5, "note": 'SetMoveKeyPresetByIndex lookup + tailcall'},
    {"va": '0x144db8e20', "bytes": '85d2741683fa01740aba01000000e91d27aefd33d2e91627aefdba02000000', "insns": 9, "note": 'SetWindowModeIndex full mapping'},
    {"va": '0x144d241b0', "bytes": '488b42204533c94885c0410f95c14c03c84c894a20', "insns": 6, "note": 'IsSpecialScreenEffectEnabled inline'},
    {"va": '0x144d29a70', "bytes": '48895c24104889742418574883ec2033ff488bda897c2430488bf1e8403c77fc488bcb48397b207410488b53184c8d442430e8a9ba7afceb1c4c8b8388000000488d542430498b4018', "insns": 19, "note": 'SetSpecialScreenEffectEnabled full wrapper'},
    {"va": '0x144db3440', "bytes": '4053', "insns": 1, "note": '0x144db3440 start'},
    {"va": '0x144db8350', "bytes": '4055564154488d6c24b94881ecf0000000448b0588afdb03', "insns": 6, "note": 'RunQualityBenchmark start/TLS guard'},
    {"va": '0x144db85fd', "bytes": 'e80eb1ffff488b457f3b4577', "insns": 3, "note": 'RunQualityBenchmark calls bench candidate helper'},
    {"va": '0x144db8647', "bytes": 'e8a4baffff0f28bc24b000000084db74360f28c8498bcee8edb4ffff8bd883f8ff7424', "insns": 10, "note": 'RunQualityBenchmark quality scale + index path'},
    {"va": '0x14289b550', "bytes": '40534883ec20488bd93991b0000000745c33c085d2741d83fa01740cc781b000000002000000eb12c781b000000001000000eb068981b00000008981000100003881080100007414488b01ff9020030000f30f1143304883c4205bc3f30f1049300f57c0f30f5fc8f30f1149304883c4205bc3', "insns": 31, "note": '0x14289b550 full window mode setter helper'},
    {"va": '0x142884f00', "bytes": '8b818800000089028b818c000000894204488bc2c3', "insns": 6, "note": '0x142884f00 reads ResolutionSizeX/Y +0x88/+0x8c'},
    {"va": '0x142d7fff0', "bytes": '8b51084c8bc13951048b410c0f4c51048b49103bd00f4cc23bc10f4cc8418b40143bc80f4cc1418b48183bc10f4cc8418b401c3bc80f4cc1418b48203bc10f4cc8418b40243bc80f4cc1418b48283bc10f4cc8418b402c3bc8', "insns": 30, "note": '0x142d7fff0 min of eleven ints'},
    {"va": '0x144d1bc00', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 0'},
    {"va": '0x144d1bce0', "bytes": '48895c24084889742420574883ec20', "insns": 4, "note": 'thunk start idx 1'},
    {"va": '0x144d1e520', "bytes": '40534883ec20488b422033c9', "insns": 4, "note": 'thunk start idx 2'},
    {"va": '0x144d1e640', "bytes": '40534883ec20488b42204533c9', "insns": 4, "note": 'thunk start idx 3'},
    {"va": '0x144d1f800', "bytes": '40534883ec20488b42204533c9', "insns": 4, "note": 'thunk start idx 4'},
    {"va": '0x144d1ffe0', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 5'},
    {"va": '0x144d20070', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 6'},
    {"va": '0x144d201b0', "bytes": '40534883ec20488b42204533c9', "insns": 4, "note": 'thunk start idx 7'},
    {"va": '0x144d201f0', "bytes": '40534883ec20488b42204533c9', "insns": 4, "note": 'thunk start idx 8'},
    {"va": '0x144d205f0', "bytes": '40534883ec20488b42204533c9', "insns": 4, "note": 'thunk start idx 9'},
    {"va": '0x144d20c30', "bytes": '40534883ec20488b42204533c9', "insns": 4, "note": 'thunk start idx 10'},
    {"va": '0x144d20c60', "bytes": '40534883ec20488b42204533c9', "insns": 4, "note": 'thunk start idx 11'},
    {"va": '0x144d21970', "bytes": '40534883ec20488b422033c9', "insns": 4, "note": 'thunk start idx 12'},
    {"va": '0x144d219a0', "bytes": '40534883ec30488b42204533c9', "insns": 4, "note": 'thunk start idx 13'},
    {"va": '0x144d21ec0', "bytes": '40534883ec20488b42204533c9', "insns": 4, "note": 'thunk start idx 14'},
    {"va": '0x144d23ae0', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 15'},
    {"va": '0x144d241b0', "bytes": '488b42204533c94885c0410f95c1', "insns": 4, "note": 'thunk start idx 16'},
    {"va": '0x144d27720', "bytes": '48895c240848896c2418488974242057', "insns": 4, "note": 'thunk start idx 17'},
    {"va": '0x144d27d40', "bytes": '48895c2408574883ec20488bda', "insns": 4, "note": 'thunk start idx 18'},
    {"va": '0x144d28770', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 19'},
    {"va": '0x144d28c50', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 20'},
    {"va": '0x144d28d20', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 21'},
    {"va": '0x144d28db0', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 22'},
    {"va": '0x144d28e80', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 23'},
    {"va": '0x144d29050', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 24'},
    {"va": '0x144d290e0', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 25'},
    {"va": '0x144d29330', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 26'},
    {"va": '0x144d293c0', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 27'},
    {"va": '0x144d29450', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 28'},
    {"va": '0x144d29a70', "bytes": '48895c24104889742418574883ec20', "insns": 4, "note": 'thunk start idx 29'},
    {"va": '0x144d29c80', "bytes": '48895c24084889742418574883ec20', "insns": 4, "note": 'thunk start idx 30'},
    {"va": '0x144db6bf0', "bytes": '48896c2410488974241848897c24204156', "insns": 4, "note": 'core start idx 0'},
    {"va": '0x144db6d50', "bytes": '48896c24104889742418574883ec40', "insns": 4, "note": 'core start idx 1'},
    {"va": '0x144db7280', "bytes": '40534883ec20488b0dbba0be034885c9', "insns": 4, "note": 'core start idx 2'},
    {"va": '0x144db7490', "bytes": '488b81f4010000488902488bc2c3', "insns": 4, "note": 'core start idx 3'},
    {"va": '0x144db77f0', "bytes": '40534883ec400f29742430488bd9', "insns": 4, "note": 'core start idx 4'},
    {"va": '0x144db7870', "bytes": '80fa01b8d8010000ba0a00000041b8d4010000', "insns": 4, "note": 'core start idx 5'},
    {"va": '0x144db78a0', "bytes": '48895c24084889742410574883ec20', "insns": 4, "note": 'core start idx 6'},
    {"va": '0x144db7920', "bytes": '48895c24084889742410574883ec20', "insns": 4, "note": 'core start idx 7'},
    {"va": '0x144db79b0', "bytes": '48895c24084889742410574883ec20', "insns": 4, "note": 'core start idx 8'},
    {"va": '0x144db7a60', "bytes": '48895c2410574883ec20488bf9', "insns": 4, "note": 'core start idx 9'},
    {"va": '0x144db7bc0', "bytes": '48895c2408574883ec20488bf9', "insns": 4, "note": 'core start idx 10'},
    {"va": '0x144db7d20', "bytes": '48895c2408574883ec20488bf9', "insns": 4, "note": 'core start idx 11'},
    {"va": '0x144db7e00', "bytes": '40574883ec40488b0d3b95be03bf01000000', "insns": 4, "note": 'core start idx 12'},
    {"va": '0x144db7f50', "bytes": '48895c24084889742410574883ec30', "insns": 4, "note": 'core start idx 13'},
    {"va": '0x144db8000', "bytes": '4883ec28e897b8acfd85c0741b', "insns": 4, "note": 'core start idx 14'},
    {"va": '0x144db80a0', "bytes": '80fa0175080fb681e9010000c3', "insns": 4, "note": 'core start idx 15'},
    {"va": '0x144db8350', "bytes": '4055564154488d6c24b9', "insns": 4, "note": 'core start idx 17'},
    {"va": '0x144db8800', "bytes": '488991f4010000c3cccc', "insns": 4, "note": 'core start idx 18'},
    {"va": '0x144db88b0', "bytes": '40534883ec300f29742420488bd9', "insns": 4, "note": 'core start idx 19'},
    {"va": '0x144db8910', "bytes": 'b80a000000443bc0410f4cc041b801000000', "insns": 4, "note": 'core start idx 20'},
    {"va": '0x144db8940', "bytes": '41b80a000000b801000000413bd0440f4cc2', "insns": 4, "note": 'core start idx 21'},
    {"va": '0x144db8970', "bytes": '80fa017508448881e9010000c3', "insns": 4, "note": 'core start idx 22'},
    {"va": '0x144db8990', "bytes": '8891e80100008891e9010000c3cc', "insns": 4, "note": 'core start idx 23'},
    {"va": '0x144db89a0', "bytes": '48895c24184889742420574883ec40', "insns": 4, "note": 'core start idx 24'},
    {"va": '0x144db8c20', "bytes": '48895c24084889742410574883ec20', "insns": 4, "note": 'core start idx 25'},
    {"va": '0x144db8c90', "bytes": '48895c24084889742410574883ec20', "insns": 4, "note": 'core start idx 26'},
    {"va": '0x144db8d10', "bytes": '40534883ec20488bd98991e0010000', "insns": 4, "note": 'core start idx 27'},
    {"va": '0x144db8d30', "bytes": '48895c2408574883ec20488bf9', "insns": 4, "note": 'core start idx 28'},
    {"va": '0x144db8e20', "bytes": '85d2741683fa01740a', "insns": 4, "note": 'core start idx 30'},
    {"va": '0x144db3aa0', "bytes": '4585c07e4549c1e8204585c07e3c85d27e3848c1ea2085d27e30413bd07d2b660f6ec20f5bc066410f6ec8f30f59051d29b7010f5bc9f30f5ec10f57c9f30f5d050b29b701f30f5fc1c3', "insns": 22, "note": '0x144db3aa0 full resolution percent function'},
    {"va": '0x144db3568', "bytes": '8b178bc266410f6ec9f30fe6c944898c2494000000660f6ec3f30fe6c0f20f59c866410f6ec6f30fe6c0f20f58c9f20f5ec8f20f58cef24c0f2dc149d1f8412bc08bc8', "insns": 17, "note": '0x144db34b0 per-candidate scaled width double math + |a-scaledW|>1 rule'},
]

# --------------------------------------------------------------------------
# PE parsing
# --------------------------------------------------------------------------
class PEImage:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        if self.data[:2] != b"MZ":
            raise ValueError("not a PE file: missing MZ")
        e = struct.unpack_from("<I", self.data, 0x3C)[0]
        if self.data[e:e + 4] != b"PE\x00\x00":
            raise ValueError("not a PE file: missing PE signature")
        nsec = struct.unpack_from("<H", self.data, e + 6)[0]
        optsz = struct.unpack_from("<H", self.data, e + 20)[0]
        opt = e + 24
        magic = struct.unpack_from("<H", self.data, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"expected PE32+ (0x20b), got {magic:#x}")
        self.sections = []
        sec = opt + optsz
        for i in range(nsec):
            off = sec + i * 40
            name = self.data[off:off + 8].rstrip(b"\x00").decode("ascii", "replace")
            vsize, va, rsize, raw = struct.unpack_from("<IIII", self.data, off + 8)
            self.sections.append((name, va, vsize, raw, rsize))

    def _section(self, va: int):
        rva = va - IMAGE_BASE
        if rva < 0:
            raise ValueError(f"VA below image base: {va:#x}")
        for name, sva, vsize, raw, rsize in self.sections:
            span = max(vsize, rsize)
            if sva <= rva < sva + span:
                return name, rva - sva, raw, rsize, vsize
        raise ValueError(f"VA not mapped: {va:#x}")

    def read(self, va: int, n: int) -> bytes:
        name, delta, raw, rsize, vsize = self._section(va)
        if delta + n <= rsize:
            return self.data[raw + delta: raw + delta + n]
        if delta >= rsize and delta + n <= vsize:
            return b"\x00" * n
        if delta < rsize:
            head = self.data[raw + delta: raw + rsize]
            return head + b"\x00" * (n - len(head))
        raise ValueError(f"VA {va:#x} length {n} outside section {name}")

    def u16(self, va): return struct.unpack("<H", self.read(va, 2))[0]
    def u32(self, va): return struct.unpack("<I", self.read(va, 4))[0]
    def u64(self, va): return struct.unpack("<Q", self.read(va, 8))[0]
    def f32(self, va): return struct.unpack("<f", self.read(va, 4))[0]
    def f64(self, va): return struct.unpack("<d", self.read(va, 8))[0]
    def cstr(self, va, maxlen=128):
        out = bytearray()
        for i in range(maxlen):
            b = self.read(va + i, 1)[0]
            if b == 0:
                break
            out.append(b)
        return out.decode("ascii", "replace")
    def utf16z(self, va, maxchars=128):
        raw = self.read(va, maxchars * 2)
        out = bytearray()
        for i in range(0, len(raw), 2):
            if raw[i] == 0 and raw[i + 1] == 0:
                break
            out += raw[i:i + 2]
        return out.decode("utf-16le", "replace")


def verify_exe(path: str | Path) -> dict:
    img = PEImage(path)
    sha = hashlib.sha256(img.data).hexdigest()
    errors = []
    if sha != EXE_SHA256:
        errors.append(f"sha256 mismatch: {sha}")
    if len(img.data) != EXE_SIZE:
        errors.append(f"size mismatch: {len(img.data)} != {EXE_SIZE}")

    # 31-entry table
    table_out = []
    table_ok = 0
    for i, exp in enumerate(TABLE):
        ent = TABLE_VA + i * 16
        nptr = img.u64(ent)
        thunk = img.u64(ent + 8)
        name = img.cstr(nptr, 64)
        good = True
        if name != exp["name"]:
            errors.append(f"table[{i}] name {name!r} != {exp['name']!r}")
            good = False
        if thunk != exp["thunk"]:
            errors.append(f"table[{i}] thunk {thunk:#x} != {exp['thunk']:#x}")
            good = False
        table_ok += int(good)
        table_out.append({"index": i, "name": name, "name_ptr": hex(nptr), "thunk": hex(thunk),
                          "core": hex(exp["core"]) if exp["core"] else None,
                          "call_site": hex(CALL_SITES[i]) if i in CALL_SITES else None})
    cls = img.utf16z(CLASS_NAME_VA, 32)
    if cls != "BCS_GameUserSettings":
        errors.append(f"post-table class string {cls!r} != 'BCS_GameUserSettings'")

    # thunk -> core call sites (rel32)
    calls_ok = 0
    for i, call_va in sorted(CALL_SITES.items()):
        b = img.read(call_va, 5)
        core = TABLE[i]["core"]
        if b[0] != 0xE8:
            errors.append(f"call[{i}] at {call_va:#x}: opcode {b[0]:#x} != 0xe8")
            continue
        rel = struct.unpack("<i", b[1:5])[0]
        tgt = call_va + 5 + rel
        if tgt != core:
            errors.append(f"call[{i}] at {call_va:#x}: target {tgt:#x} != core {core:#x}")
            continue
        calls_ok += 1

    # anchors
    anchor_fail = []
    for a in ANCHORS or []:
        va = int(a["va"], 16)
        exp = bytes.fromhex(a["bytes"])
        try:
            got = img.read(va, len(exp))
        except Exception as exc:  # pragma: no cover - defensive
            anchor_fail.append((a["va"], f"read error {exc}"))
            continue
        if got != exp:
            anchor_fail.append((a["va"], f"{got.hex()} != {exp.hex()}"))
    errors.extend(f"anchor {va}: {msg}" for va, msg in anchor_fail)

    # constants
    const_fail = []
    for c in CONSTANTS:
        va = c["va"]
        exp = bytes.fromhex(c["bytes"])
        got = img.read(va, len(exp))
        if got != exp:
            const_fail.append((hex(va), got.hex(), exp.hex()))
    errors.extend(f"constant {va}: {got} != {exp}" for va, got, exp in const_fail)

    # strings
    str_fail = []
    for s in STRING_ANCHORS:
        got = img.utf16z(s["va"], 96)
        if not got.startswith(s["text"]):
            str_fail.append((hex(s["va"]), got, s["text"]))
    errors.extend(f"string {va}: {got!r} does not start with {exp!r}" for va, got, exp in str_fail)

    return {
        "exe": str(path),
        "sha256": sha,
        "size": len(img.data),
        "image_base": hex(IMAGE_BASE),
        "table_entries_verified": table_ok,
        "table_entries_expected": TABLE_COUNT,
        "table": table_out,
        "post_table_class_string": cls,
        "call_sites_verified": calls_ok,
        "call_sites_expected": len(CALL_SITES),
        "anchors_verified": len(ANCHORS) - len(anchor_fail),
        "anchors_expected": len(ANCHORS),
        "constants_verified": len(CONSTANTS) - len(const_fail),
        "constants_expected": len(CONSTANTS),
        "strings_verified": len(STRING_ANCHORS) - len(str_fail),
        "strings_expected": len(STRING_ANCHORS),
        "errors": errors,
        "ok": not errors,
    }


# --------------------------------------------------------------------------
# float32 / x86 reference models
# --------------------------------------------------------------------------
F_0_1 = struct.unpack("<f", struct.pack("<I", 0x3DCCCCCD))[0]
F_0_001 = struct.unpack("<f", struct.pack("<I", 0x3A83126F))[0]
F_NEG_0_5 = -0.5
F_1_15 = struct.unpack("<f", struct.pack("<I", 0x3D888889))[0]
F_1_30 = struct.unpack("<f", struct.pack("<I", 0x3D088889))[0]
F_0_02 = struct.unpack("<f", struct.pack("<I", 0x3CA3D70A))[0]
F_1_0 = 1.0
F_100 = 100.0


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def i32_wrap(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x >= 0x80000000 else x


def _idiv(a: int, b: int) -> int:
    """C signed integer division (truncate toward zero)."""
    q = abs(a) // abs(b)
    return -q if (a < 0) ^ (b < 0) else q


def _sar(v: int, n: int) -> int:
    return v >> n  # Python >> floors, matching arithmetic sar for signed ints


def _round_even(x: float) -> int:
    """cvtsd2si/cvtss2si with default MXCSR round-to-nearest-even."""
    return int(round(x))


def clamp_int(v: int, lo: int, hi: int) -> int:
    # cmov-based clamp: min then max, with (v<hi) selecting v
    v = v if v < hi else hi
    v = v if v > lo else lo
    return v


# --- look sensitivity ------------------------------------------------------
def look_sensitivity_get(mouse: int, gamepad: int, axis: int) -> int:
    raw = gamepad if (axis & 0xFF) == 1 else mouse
    return clamp_int(raw, 1, 10)


def look_sensitivity_set(mouse: int, gamepad: int, axis: int, value: int):
    v = clamp_int(value, 1, 10)
    if (axis & 0xFF) == 1:
        return mouse, v
    return v, gamepad


def look_sensitivity_scale(curve_axis0, curve_axis1, axis: int, raw: int) -> float:
    v = clamp_int(raw, 1, 10)
    arr = curve_axis1 if (axis & 0xFF) == 1 else curve_axis0
    idx = v - 1
    if 0 <= idx < len(arr):
        return f32(arr[idx])
    return 1.0


# --- frame rate ------------------------------------------------------------
def frame_rate_get(rate: float, vsync: bool) -> int:
    rate = f32(rate)
    if rate > 0.0 and rate <= f32(30.0):
        return 0
    if vsync:
        return 2 if not (rate > 0.0) else 1   # setbe: rate <= 0 or NaN
    return 1


def frame_rate_set(index: int):
    if index == 0:
        return 0, f32(30.0)
    if index == 1:
        return 1, f32(60.0)
    if index == 2:
        return 1, f32(0.0)
    return 1, f32(60.0)


# --- window mode -----------------------------------------------------------
def window_mode_raw(field: int) -> int:
    if field == 0:
        return 0
    if field == 1:
        return 1
    return 2


def window_mode_get(field: int) -> int:
    raw = window_mode_raw(field)
    if raw == 0:
        return 1
    if raw == 1:
        return 2
    if raw == 2:
        return 0
    return 2


def window_mode_set_arg(index: int) -> int:
    if index == 0:
        return 2
    if index == 1:
        return 0
    return 1


# --- quality index ---------------------------------------------------------
def quality_min_eleven(values) -> int:
    assert len(values) == 11
    m = values[0]
    for v in values[1:]:
        if v < m:
            m = v
    return m


def quality_index(levels, cur: int, group_values=None) -> int:
    if len(levels) == 0:
        return -1
    if cur < 0:
        if group_values is None:
            raise ValueError("cur<0 requires group_values")
        cur = quality_min_eleven(group_values)
    best = 0
    best_d = abs(levels[0] - cur)
    for i in range(1, len(levels)):
        d = abs(levels[i] - cur)
        if d < best_d:  # tie keeps earlier/lower index
            best = i
            best_d = d
    return best


# --- search FOV / move speed snap -----------------------------------------
def snap_grid(raw: int, mn: int, mx: int, divs: int) -> int:
    r10 = divs if divs > 1 else 1
    diff = _idiv(mx - mn, r10)
    r11 = diff if diff > 1 else 1
    max_grid = i32_wrap(r11 * r10 + mn)
    ecx = raw if raw < max_grid else max_grid
    eax = ecx if mn < ecx else mn
    d = i32_wrap(eax - mn)
    x = (2.0 * float(d)) / float(r10) + 0.5
    q = _sar(_round_even(x), 1)
    if i32_wrap(q * r10 + mn) < max_grid:
        r11 = q
    out = i32_wrap(r11 * r10 + mn)
    return out if mn < out else mn


# --- text speed ------------------------------------------------------------
def text_speed_param(type_index: int, table, use_override: bool = False,
                     override_flag: bool = False, forced_index: int = 0):
    if use_override and override_flag:
        if table is None:
            return (F_0_1, 1, 0)
        idx = clamp_int(forced_index, 0, 3)
    else:
        idx = type_index & 0xFF
    if table is not None and 0 <= idx < len(table):
        v, n, flag = table[idx]
        return (f32(v), int(n), int(flag) & 0xFF)
    return (F_0_1, 1, 0)


def reveal_delta(param, interval: float):
    """Returns ('target', 0) or ('add', delta) per 0x144db6bf0/0x144db6d50."""
    pf, n, flag = param
    interval = f32(interval)
    if (flag & 0xFF) != 0:
        return ("target", 0)
    if interval == 0.0 or math.isnan(interval):
        return ("target", 0)
    n_eff = n if n > 1 else 1
    if interval == F_1_0:
        return ("add", n_eff)
    iv = interval if interval > F_0_1 else F_0_1
    pf_eff = f32(pf) if f32(pf) > F_0_001 else F_0_001
    x = f32(f32(float(n_eff) / pf_eff) * iv)
    arg = f32(F_NEG_0_5 - f32(x * F_1_15))
    e = _sar(_round_even(arg), 1)
    e = -e
    if e < 1:
        e = 1
    return ("add", e)


def advance_text_reveal(cur: int, target: int, param, interval: float) -> int:
    kind, delta = reveal_delta(param, interval)
    if kind == "target":
        return i32_wrap(target)
    cand = i32_wrap(cur + delta)
    return cand if cand < target else target


def reveal_interval(param, interval: float, singleton_present: bool = True) -> float:
    interval = f32(interval)
    if not singleton_present:
        param = (F_0_1, 1, 0)
        interval = F_1_0
    pf, n, flag = param
    if (flag & 0xFF) != 0:
        return F_0_001
    if interval == 0.0 or math.isnan(interval):
        return F_0_001
    eff = f32(pf) if f32(pf) > F_0_001 else F_0_001
    if interval == F_1_0:
        return eff
    iv = interval if interval > F_0_1 else F_0_1
    n_eff = n if n > 1 else 1
    x = f32(f32(float(n_eff) / eff) * iv)
    arg = f32(F_NEG_0_5 - f32(x * F_1_15))
    e = -_sar(_round_even(arg), 1)
    if e < 1:
        e = 1
    out = f32(float(e) / x)
    return out if out > F_1_30 else F_1_30


# --- resolution / quality scale -------------------------------------------
def unpack_pair(q: int):
    return q & 0xFFFFFFFF, (q >> 32) & 0xFFFFFFFF


def pack_pair(w: int, h: int) -> int:
    return (w & 0xFFFFFFFF) | ((h & 0xFFFFFFFF) << 32)


def resolution_percent(override_q: int, current_q: int) -> float:
    ow, oh = (x - 0x100000000 if x >= 0x80000000 else x for x in unpack_pair(override_q))
    cw, ch = (x - 0x100000000 if x >= 0x80000000 else x for x in unpack_pair(current_q))
    if cw <= 0 or ch <= 0 or ow <= 0 or oh <= 0:
        return F_100
    if oh >= ch:
        return F_100
    p = f32(f32(f32(float(oh)) * F_100) / f32(float(ch)))
    if p > F_100:
        p = F_100
    if p < 0.0:
        p = 0.0
    return p


def scaled_res_pair(current_q: int, percent: float):
    cw, ch = (x - 0x100000000 if x >= 0x80000000 else x for x in unpack_pair(current_q))
    scale = f32(f32(percent) * F_0_02)
    out = []
    for v in (cw, ch):
        t = f32(f32(f32(float(v)) * scale) + 0.5)
        e = _sar(_round_even(t), 1)
        out.append(i32_wrap(e))
    return pack_pair(*out)


def resolution_scale(base_w: int, base_h: int, exp: float, cap: float,
                     q: int, res: float) -> float:
    w, h = unpack_pair(q)
    w = w - 0x100000000 if w >= 0x80000000 else w
    h = h - 0x100000000 if h >= 0x80000000 else h
    exp = f32(exp)
    cap = f32(cap)
    res = f32(res)
    if base_w <= 0 or base_h <= 0 or w <= 0 or h <= 0 or not (exp > 0.0):
        return res
    base = float(base_w) * float(base_h)
    area = float(w) * float(h)
    if base <= 0.0 or area <= 0.0:
        return res
    p = math.pow(base / area, float(exp))
    capd = float(cap) if cap > 1.0 else 1.0
    if not (p <= capd):  # minsd returns cap on NaN as well
        p = capd
    return f32(f32(p) * res)


def benchmark_multiplier(res: float, cfg_mult: float, flag_byte: int) -> float:
    """0x144db3440(cfg, res, byte[0x1489c3b99])."""
    res = f32(res)
    cfg_mult = f32(cfg_mult)
    if (flag_byte & 0xFF) != 0:
        return res
    if not (res > 0.0) or not math.isfinite(res):
        return res
    if not math.isfinite(cfg_mult) or cfg_mult <= 1.0:
        return res
    return f32(res * cfg_mult)


def quality_level_index(thresholds, quality_count: int, res: float) -> int:
    """0x144db3b50: thresholds array is compared as float32; clamp by quality count."""
    if quality_count == 0:
        return -1
    res = f32(res)
    count = 0
    for t in thresholds:
        if f32(t) <= res:
            count += 1
    idx = count if count < quality_count - 1 else quality_count - 1
    return idx if idx > 0 else 0


def benchmark_candidate_pick(cfg: dict, current_q: int, res: float, candidates):
    cw, ch = unpack_pair(current_q)
    cw = cw - 0x100000000 if cw >= 0x80000000 else cw
    ch = ch - 0x100000000 if ch >= 0x80000000 else ch
    res = f32(res)
    if cfg.get("enabled", 0) == 0 or cw <= 0 or ch <= 0 or not (res > 0.0) or not math.isfinite(res):
        return current_q
    if cfg.get("quality_count", 0) == 0 or ch < cfg.get("min_height", 0):
        return current_q
    last = None
    for cand in reversed(candidates):
        w, h = unpack_pair(cand)
        if h < cfg.get("min_height", 0):
            continue
        adj = resolution_scale(cfg["base_w"], cfg["base_h"], cfg["exponent"], cfg["cap"], cand, res)
        idx = quality_level_index(cfg["thresholds"], cfg["quality_count"], adj)
        if idx == cfg["quality_count"] - 1:
            return cand
        last = cand
    return last if last is not None else current_q


# --- move-key presets ------------------------------------------------------
def preset_lookup(name, presets) -> int:
    for i, p in enumerate(presets):
        if p == name:
            return i
    return -1


def preset_resolve(stored, presets):
    if preset_lookup(stored, presets) != -1:
        return stored
    if len(presets) == 0:
        return 0
    return presets[0]


def preset_effective_index(stored, presets) -> int:
    eff = preset_resolve(stored, presets)
    return preset_lookup(eff, presets)


def preset_set_valid(name, stored, presets):
    if preset_lookup(name, presets) == -1:
        return False, stored
    if stored == name:
        return False, stored
    return True, name


# --------------------------------------------------------------------------
# Vectors (hand-derived expectations)
# --------------------------------------------------------------------------
def build_vectors() -> dict:
    v = {}
    v["frame_rate_get"] = []
    for rate, vsync, exp in [
        (30.0, 0, 0), (29.5, 0, 0), (30.0, 1, 0), (60.0, 0, 1), (60.0, 1, 1),
        (0.0, 0, 1), (0.0, 1, 2), (-5.0, 1, 2), (30.5, 1, 1), (30.5, 0, 1),
    ]:
        got = frame_rate_get(rate, bool(vsync))
        assert got == exp, f"frame_rate_get({rate},{vsync})={got}!={exp}"
        v["frame_rate_get"].append({"rate": rate, "vsync": vsync, "expect": exp})
    v["frame_rate_set"] = []
    for idx, exp in [(-1, [1, 60.0]), (0, [0, 30.0]), (1, [1, 60.0]), (2, [1, 0.0]), (3, [1, 60.0]), (99, [1, 60.0])]:
        vs, rate = frame_rate_set(idx)
        got = [vs, rate]
        assert got == exp, f"frame_rate_set({idx})={got}!={exp}"
        v["frame_rate_set"].append({"index": idx, "expect": got})
    v["window_mode_get"] = [[f, window_mode_get(f)] for f in (0, 1, 2, 3, 255)]
    assert [x[1] for x in v["window_mode_get"]] == [1, 2, 0, 0, 0]
    v["window_mode_set_arg"] = [[i, window_mode_set_arg(i)] for i in (0, 1, 2, -1, 99)]
    assert [x[1] for x in v["window_mode_set_arg"]] == [2, 0, 1, 1, 1]
    v["look_sensitivity"] = []
    for mouse, pad, axis, exp in [(5, 7, 0, 5), (5, 7, 1, 7), (0, 20, 0, 1), (0, 20, 1, 10), (11, 11, 2, 10), (-3, -3, 0, 1)]:
        got = look_sensitivity_get(mouse, pad, axis)
        assert got == exp
        v["look_sensitivity"].append({"mouse": mouse, "gamepad": pad, "axis": axis, "expect": exp})
    v["look_sensitivity_set"] = []
    for mouse, pad, axis, val, exp in [(5, 5, 0, 0, [1, 5]), (5, 5, 1, 20, [5, 10]), (5, 5, 2, 7, [7, 5]), (2, 9, 1, 3, [2, 3])]:
        m, p = look_sensitivity_set(mouse, pad, axis, val)
        assert [m, p] == exp
        v["look_sensitivity_set"].append({"mouse": mouse, "gamepad": pad, "axis": axis, "value": val, "expect": exp})
    v["look_sensitivity_scale"] = []
    curve0 = [1.0, 0.75, 0.5]
    curve1 = [2.0, 1.5, 1.0]
    for axis, raw, exp in [(0, 1, 1.0), (0, 2, 0.75), (0, 3, 0.5), (0, 0, 1.0), (0, 5, 1.0), (1, 2, 1.5), (1, 10, 1.0), (1, 3, 1.0)]:
        got = look_sensitivity_scale(curve0, curve1, axis, raw)
        assert got == f32(exp)
        v["look_sensitivity_scale"].append({"axis": axis, "raw": raw, "expect": got})
    v["quality_index"] = []
    groups = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 7]
    for levels, cur, grp_vals, exp in [
        ([], 0, None, -1), ([0, 1, 2, 3], 2, None, 2), ([0, 1, 2, 3], 99, None, 3),
        ([0, 2, 4], 1, None, 0), ([0, 2, 4], 3, None, 1), ([10, 20, 30], -1, groups, 0),
        ([0, 1, 2, 3], -1, groups, 1), ([0, 1, 2, 3], -1, [9, 8, 7, 6, 5, 4, 3, 2, 1, 0, 11], 0),
    ]:
        got = quality_index(levels, cur, grp_vals)
        assert got == exp, f"quality_index({levels},{cur})={got}!={exp}"
        v["quality_index"].append({"levels": levels, "cur": cur, "group_values": grp_vals, "expect": exp})
    v["snap_grid"] = []
    for raw, mn, mx, divs, exp in [
        (50, 50, 110, 5, 50), (57, 50, 110, 5, 55), (58, 50, 110, 5, 60),
        (110, 50, 110, 5, 110), (111, 50, 110, 5, 110), (49, 50, 110, 5, 50),
        (0, 0, 11, 5, 0), (6, 0, 11, 5, 5), (10, 0, 11, 5, 10), (11, 0, 11, 5, 10),
        (10, 0, 10, 0, 10), (3, 0, 10, 0, 3), (12, 0, 10, 0, 10),
        (80, 50, 110, 5, 80), (83, 50, 110, 5, 85), (82, 50, 110, 5, 80),
    ]:
        got = snap_grid(raw, mn, mx, divs)
        assert got == exp, f"snap_grid({raw},{mn},{mx},{divs})={got}!={exp}"
        v["snap_grid"].append({"raw": raw, "min": mn, "max": mx, "divs": divs, "expect": exp})
    v["text_speed_param"] = []
    table = [(0.1, 1, 0), (0.2, 2, 0), (0.05, 1, 1), (0.5, 3, 0)]
    for args, exp in [
        ({"type_index": 0, "table": table}, [F_0_1, 1, 0]),
        ({"type_index": 1, "table": table}, [f32(0.2), 2, 0]),
        ({"type_index": 2, "table": table}, [f32(0.05), 1, 1]),
        ({"type_index": 3, "table": table}, [0.5, 3, 0]),
        ({"type_index": 4, "table": table}, [F_0_1, 1, 0]),
        ({"type_index": 255, "table": table}, [F_0_1, 1, 0]),
        ({"type_index": 1, "table": None}, [F_0_1, 1, 0]),
        # GetTextSpeedParam ignores override flag/forced index (0x144db7f50): use_override=False
        ({"type_index": 0, "table": table, "use_override": False, "override_flag": True, "forced_index": 3}, [F_0_1, 1, 0]),
        # 0x144db74a0 override path: flag off -> user type index
        ({"type_index": 0, "table": table, "use_override": True, "override_flag": False, "forced_index": 3}, [F_0_1, 1, 0]),
        ({"type_index": 0, "table": table, "use_override": True, "override_flag": True, "forced_index": -5}, [F_0_1, 1, 0]),
        ({"type_index": 0, "table": table, "use_override": True, "override_flag": True, "forced_index": 3}, [0.5, 3, 0]),
        ({"type_index": 0, "table": table, "use_override": True, "override_flag": True, "forced_index": 99}, [0.5, 3, 0]),
        ({"type_index": 0, "table": table, "use_override": True, "override_flag": True, "forced_index": 9}, [0.5, 3, 0]),
        ({"type_index": 0, "table": None, "use_override": True, "override_flag": True, "forced_index": 3}, [F_0_1, 1, 0]),
    ]:
        got = list(text_speed_param(**args))
        assert got == exp, f"text_speed_param({args})={got}!={exp}"
        v["text_speed_param"].append({"args": {k: (list(val) if isinstance(val, tuple) else val) for k, val in args.items()}, "expect": got})
    v["text_reveal_step"] = []
    for cur, target, p, interval, exp in [
        (0, 10, [F_0_1, 1, 0], 1.0, 1),
        (0, 10, [0.2, 3, 0], 1.0, 3),        # interval==1 -> delta=max(1,n), NOT 1
        (0, 10, [0.2, 5, 0], 1.0, 5),
        (9, 10, [0.2, 5, 0], 1.0, 10),
        (8, 5, [0.2, 3, 0], 1.0, 5),
        (0, 10, [F_0_1, 1, 1], 1.0, 10),
        (3, 10, [F_0_1, 1, 0], 0.0, 10),
        (0, 10, [0.2, 10, 0], 2.0, 4),
        (0, 10, [F_0_1, 1, 0], 0.5, 1),
        (0, 10, [0.0, 1, 0], 0.5, 10),
        (10, 10, [0.2, 10, 0], 2.0, 10),
    ]:
        got = advance_text_reveal(cur, target, p, interval)
        assert got == exp, f"advance_text_reveal({cur},{target},{p},{interval})={got}!={exp}"
        v["text_reveal_step"].append({"cur": cur, "target": target, "param": p, "interval": interval, "expect": got})
    v["text_reveal_interval"] = []
    for p, interval, present, exp in [
        (None, 1.0, False, F_0_1),           # singleton absent -> fallback interval=1.0, flag=0 -> 0.1f
        ([0.2, 3, 0], 1.0, True, f32(0.2)),
        ([F_0_1, 1, 1], 1.0, True, F_0_001), # config entry flag!=0 -> 0.001f
        ([F_0_1, 1, 0], 0.0, True, F_0_001),
        ([0.2, 10, 0], 2.0, True, 0.03999999910593033),
        ([F_0_1, 1, 0], 0.5, True, 0.20000000298023224),
        ([0.0, 1, 0], 1.0, True, F_0_001),
        ([F_0_1, 1, 0], 1.0, True, F_0_1),
    ]:
        got = reveal_interval(p if p is not None else (F_0_1, 1, 0), interval, present)
        assert got == exp, f"reveal_interval({p},{interval},{present})={got}!={exp}"
        v["text_reveal_interval"].append({"param": p, "interval": interval, "singleton_present": present, "expect": got})
    v["resolution_percent"] = []
    for ov, cur, exp in [
        (pack_pair(0, 0), pack_pair(1920, 1080), 100.0),
        (pack_pair(1280, 720), pack_pair(1920, 1080), f32(100.0 * 720 / 1080)),
        (pack_pair(1000, 1080), pack_pair(1920, 1080), 100.0),
        (pack_pair(1000, 1081), pack_pair(1920, 1080), 100.0),
        (pack_pair(-1, 720), pack_pair(1920, 1080), 100.0),
        (pack_pair(1280, 720), pack_pair(0, 1080), 100.0),
        (pack_pair(1920, 540), pack_pair(1920, 1080), 50.0),
    ]:
        got = resolution_percent(ov, cur)
        assert got == exp, f"resolution_percent({ov:#x},{cur:#x})={got}!={exp}"
        v["resolution_percent"].append({"override": [ov & 0xffffffff, ov >> 32], "current": [cur & 0xffffffff, cur >> 32], "expect": got})
    v["scaled_res_pair"] = []
    for cur, pct, exp in [
        (pack_pair(1920, 1080), 50.0, pack_pair(960, 540)),
        (pack_pair(1920, 1080), f32(100.0 * 720 / 1080), pack_pair(1280, 720)),
        (pack_pair(1280, 720), 100.0, pack_pair(1280, 720)),
    ]:
        got = scaled_res_pair(cur, pct)
        assert got == exp, f"scaled_res_pair({cur:#x},{pct})={got:#x}!={exp:#x}"
        v["scaled_res_pair"].append({"current": [cur & 0xffffffff, cur >> 32], "percent": pct, "expect": [got & 0xffffffff, got >> 32]})
    v["resolution_scale"] = []
    for base_w, base_h, exp_f, cap, q, res, exp in [
        (1920, 1080, 0.5, 1.0, pack_pair(3840, 2160), 100.0, 50.0),
        (1920, 1080, 0.5, 1.0, pack_pair(1920, 1080), 100.0, 100.0),
        (1920, 1080, 0.5, 1.5, pack_pair(960, 540), 100.0, 150.0),
        (1920, 1080, 0.5, 0.5, pack_pair(960, 540), 100.0, 100.0),  # cap max(cap,1.0)
        (1920, 1080, 0.5, 1.0, pack_pair(0, 1080), 77.5, 77.5),
        (1920, 1080, 0.0, 1.0, pack_pair(960, 540), 77.5, 77.5),
        (0, 1080, 0.5, 1.0, pack_pair(960, 540), 77.5, 77.5),
    ]:
        got = resolution_scale(base_w, base_h, exp_f, cap, q, res)
        assert got == f32(exp), f"resolution_scale({base_w},{base_h},{exp_f},{cap},{q:#x},{res})={got}!={f32(exp)}"
        v["resolution_scale"].append({"base": [base_w, base_h], "exponent": exp_f, "cap": cap, "res_q": [q & 0xffffffff, q >> 32], "res": res, "expect": got})
    v["benchmark_multiplier"] = []
    for res, mult, flag, exp in [
        (50.0, 2.0, 0, 100.0), (50.0, 2.0, 1, 50.0), (50.0, 1.0, 0, 50.0),
        (50.0, 0.5, 0, 50.0), (0.0, 2.0, 0, 0.0), (-1.0, 2.0, 0, -1.0),
        (75.0, 1.5, 0, 112.5), (float("inf"), 2.0, 0, float("inf")),
    ]:
        got = benchmark_multiplier(res, mult, flag)
        assert got == f32(exp), f"benchmark_multiplier({res},{mult},{flag})={got}!={f32(exp)}"
        v["benchmark_multiplier"].append({"res": res, "cfg_mult": mult, "flag_byte": flag, "expect": got})
    v["quality_level_index"] = []
    for th, qc, res, exp in [
        ([], 0, 100.0, -1), ([], 2, 100.0, 0),
        ([25, 50, 75, 100], 4, 10.0, 0), ([25, 50, 75, 100], 4, 25.0, 1),
        ([25, 50, 75, 100], 4, 49.0, 1), ([25, 50, 75, 100], 4, 50.0, 2),
        ([25, 50, 75, 100], 4, 100.0, 3), ([25, 50, 75, 100], 4, 1000.0, 3),
        ([25, 50, 75, 100], 2, 100.0, 1),   # clamped by quality count - 1
        ([25], 1, 100.0, 0),
    ]:
        got = quality_level_index(th, qc, res)
        assert got == exp, f"quality_level_index({th},{qc},{res})={got}!={exp}"
        v["quality_level_index"].append({"thresholds": th, "quality_count": qc, "res": res, "expect": exp})
    v["benchmark_candidate_pick"] = []
    cfg = {"enabled": 1, "min_height": 720, "quality_count": 3, "thresholds": [80, 90, 100],
           "base_w": 1920, "base_h": 1080, "exponent": 0.0, "cap": 1.0}
    cands = [pack_pair(1920, 720), pack_pair(1280, 720), pack_pair(1920, 1080), pack_pair(1600, 600)]
    for label, c, cur, res, exp in [
        ("first_top_accepted", cfg, pack_pair(1280, 720), 95.0, pack_pair(1920, 1080)),
        ("none_top_returns_last_valid", cfg, pack_pair(1280, 720), 50.0, pack_pair(1920, 720)),
        ("current_below_min_height", cfg, pack_pair(1280, 600), 95.0, pack_pair(1280, 600)),
        ("disabled", dict(cfg, enabled=0), pack_pair(1280, 720), 95.0, pack_pair(1280, 720)),
        ("no_levels", dict(cfg, quality_count=0), pack_pair(1280, 720), 95.0, pack_pair(1280, 720)),
        ("non_positive_res", cfg, pack_pair(1280, 720), 0.0, pack_pair(1280, 720)),
        ("no_candidates_valid", cfg, pack_pair(1280, 720), 95.0, pack_pair(1280, 720)),
    ]:
        use_cands = [] if label == "no_candidates_valid" else cands
        got = benchmark_candidate_pick(c, cur, res, use_cands)
        assert got == exp, f"benchmark_candidate_pick({label})={got:#x}!={exp:#x}"
        v["benchmark_candidate_pick"].append({"case": label, "current": [cur & 0xffffffff, cur >> 32], "res": res, "candidates": [[x & 0xffffffff, x >> 32] for x in use_cands], "expect": [exp & 0xffffffff, exp >> 32]})
    v["preset"] = []
    presets = ["WASD", "IJKL", "Arrows"]
    for stored, exp_name, exp_idx in [
        ("IJKL", "IJKL", 1), ("Unknown", "WASD", 0), ("Arrows", "Arrows", 2),
    ]:
        eff = preset_resolve(stored, presets)
        idx = preset_effective_index(stored, presets)
        assert eff == exp_name and idx == exp_idx
        v["preset"].append({"stored": stored, "presets": presets, "effective": eff, "index": idx})
    for stored, exp_name, exp_idx in [("Unknown", 0, -1)]:
        assert preset_resolve(stored, []) == 0 and preset_effective_index(stored, []) == -1
        v["preset"].append({"stored": stored, "presets": [], "effective": 0, "index": -1})
    v["preset_set"] = []
    for name, stored, exp in [
        ("Arrows", "WASD", [True, "Arrows"]),
        ("WASD", "WASD", [False, "WASD"]),
        ("Nope", "WASD", [False, "WASD"]),
        ("IJKL", "WASD", [True, "IJKL"]),
    ]:
        ch, st = preset_set_valid(name, stored, presets)
        assert [ch, st] == exp
        v["preset_set"].append({"name": name, "stored": stored, "presets": presets, "expect": [ch, st]})
    # simple field mappings checked directly
    assert clamp_int(0, 1, 10) == 1 and clamp_int(11, 1, 10) == 10 and clamp_int(5, 1, 10) == 5
    assert window_mode_raw(7) == 2
    assert quality_min_eleven([3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 7]) == 1
    v["clamp_and_min"] = {"clamp_-5_1_10": clamp_int(-5, 1, 10), "clamp_11_1_10": clamp_int(11, 1, 10),
                          "min_eleven": quality_min_eleven([3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 7])}
    return v


def build_analysis(verification: dict | None = None) -> dict:
    vec = build_vectors()
    return {
        "schema": SCHEMA,
        "task": "p45",
        "agent": "agent-44",
        "scope": "BCS_GameUserSettings 31-entry native table 0x1479065f0 + helper bodies; excludes SaveSettings 0x144d19b70 and vtable overrides 0x144d18570/0x144db6f80/0x144db75b0",
        "source_binary": {"name": EXE_NAME, "sha256": EXE_SHA256, "size": EXE_SIZE, "image_base": hex(IMAGE_BASE)},
        "table_va": hex(TABLE_VA),
        "table_count": TABLE_COUNT,
        "table": [{**e, "thunk": hex(e["thunk"]), "core": hex(e["core"]) if e["core"] else None,
                   "call_site": hex(CALL_SITES[e["index"]]) if e["index"] in CALL_SITES else None} for e in TABLE],
        "helpers": [{**h, "va": hex(h["va"])} for h in HELPERS],
        "self_fields": SELF_FIELDS,
        "config_fields": CONFIG_FIELDS,
        "constants": [{**c, "va": hex(c["va"])} for c in CONSTANTS],
        "string_anchors": [{**s, "va": hex(s["va"])} for s in STRING_ANCHORS],
        "anchors": ANCHORS,
        "models": {
            "frame_rate_get": "0 if 0<rate<=30.0 else (vsync ? (rate<=0 ? 2 : 1) : 1)",
            "frame_rate_set": "0->(0,30.0); 1->(1,60.0); 2->(1,0.0); other->(1,60.0)",
            "window_mode_get": "raw=map(self+0xb0: 0->0,1->1,else->2); raw 0->1,1->2,2->0,else->2",
            "window_mode_set_arg": "0->2,1->0,else->1 (then 0x14289b550 maps raw 0->0,1->1,else->2)",
            "look_sensitivity": "axis==1->+0x1d8 else +0x1d4; clamp [1,10]",
            "quality_index": "argmin |levels[i]-cur| tie lower; cur<0 -> min(11 ints self+0x34..0x5c)",
            "snap_grid": "r10=max(1,divs); steps=max(1,trunc((mx-mn)/r10)); gridMax=mn+steps*r10; v=clamp(raw,mn,gridMax); d=v-mn; q=round_half_even(2*d/r10+0.5)>>1; if mn+q*r10<gridMax steps=q; out=max(mn,mn+steps*r10)",
            "text_speed_param": "effective table index = (override flag at +0x200 ? clamp(cfg+0xd0,0,3) : byte[+0x1c0]) (only 0x144db74a0 honors override); entry {f32 value,int32 n,uint8 flag}; fallback {0.1f,1,0}",
            "text_reveal_step": "flag!=0 or interval==0 -> target; n=max(1,param.n); interval==1 -> delta=n; else iv=max(interval,0.1f), pf=max(value,0.001f), x=(f32(n)/pf)*iv, delta=max(1, -((cvtss2si(-0.5 - x*(1/15)))>>1)); result=min(target,cur+delta)",
            "text_reveal_interval": "singleton absent -> param={0.1f,1,0}, interval=1.0; flag!=0 or interval==0 -> 0.001f; eff=max(value,0.001f); interval==1 -> eff; else iv=max(interval,0.1f), x=(f32(n)/eff)*iv, e=max(1,-((cvtss2si(-0.5-x*(1/15)))>>1)); out=max(e/x,1/30)",
            "resolution_percent": "100.0f unless override and current dims >0 and override.height<current.height; then clamp(100.0f*override.height/current.height,0,100)",
            "scaled_res_pair": "scale=f32(percent*0.02f); each dim=round_even(f32(dim*scale)+0.5f)>>1",
            "resolution_scale": "invalid if base/dims<=0 or !(exponent>0, so NaN too) -> res; else res * min(pow((baseW*baseH)/(w*h), exponent), max(cap,1.0))",
            "benchmark_multiplier": "0x144db3440: if flag_byte!=0 or res<=0 or !finite(res) or !finite(cfg+0x64) or cfg+0x64<=1.0 -> res; else res*cfg+0x64",
            "quality_level_index": "0x144db3b50: if cfg+0x40==0 -> -1; count float32 thresholds (cfg+0x50,count+0x58) <= res; idx=min(count,cfg+0x40-1); result=max(0,idx)",
            "benchmark_candidate_pick": "preconditions cfg+0x7c!=0,res>0 finite,cfg+0x40!=0,current.h>=cfg+0x78; scan candidates reverse; skip h<cfg+0x78; adjusted=resolution_scale; accept first whose quality_level_index==cfg+0x40-1; else last valid or current",
            "preset": "FName qword exact equality in cfg+0x128 stride 0x58 count +0x130; stored if found else 0 if empty else first entry; index=lookup(effective); set only if valid and different",
        },
        "vectors": vec,
        "verification": verification,
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="p45 agent-44 BCS_GameUserSettings RE probe")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_chk = sub.add_parser("check", help="verify pinned exe against table/anchors/constants")
    p_chk.add_argument("--exe", required=True)
    p_chk.add_argument("--json", dest="json_out")
    p_an = sub.add_parser("write-analysis", help="write machine-readable analysis JSON")
    p_an.add_argument("--out", required=True)
    p_an.add_argument("--exe")
    sub.add_parser("selftest", help="run hand-derived reference model vectors")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "check":
            res = verify_exe(args.exe)
            if args.json_out:
                Path(args.json_out).write_text(json.dumps(res, indent=2), encoding="utf-8")
            print(f"sha256={res['sha256']} size={res['size']} table={res['table_entries_verified']}/{res['table_entries_expected']} "
                  f"calls={res['call_sites_verified']}/{res['call_sites_expected']} "
                  f"anchors={res['anchors_verified']}/{res['anchors_expected']} constants={res['constants_verified']}/{res['constants_expected']} "
                  f"strings={res['strings_verified']}/{res['strings_expected']} ok={res['ok']}")
            for e in res["errors"]:
                print("ERROR:", e)
            return 0 if res["ok"] else 1
        if args.cmd == "write-analysis":
            verification = None
            if args.exe:
                verification = verify_exe(args.exe)
                if not verification["ok"]:
                    for e in verification["errors"]:
                        print("ERROR:", e)
                    return 1
            data = build_analysis(verification)
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
            print(f"wrote {out} ({out.stat().st_size} bytes)")
            return 0
        if args.cmd == "selftest":
            vec = build_vectors()
            n = sum(len(val) for val in vec.values() if isinstance(val, list))
            print(f"selftest ok: {len(vec)} vector groups, {n} cases")
            return 0
    except Exception as exc:
        print("ERROR:", exc)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
