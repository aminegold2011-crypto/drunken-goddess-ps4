#!/usr/bin/env python3
"""Static native-exe probe for the recovered IMC_Search input modifiers (U07/C01).

Recovered by p16 agent-52 from the original shipping executable (never
committed, read from C:\\dgps4-cache\\original) and the committed cooked-asset
manifest analysis/input/cooked_input_assets.json:

1. FInputActionValue layout: double x@0, y@8, z@0x10; ValueType tag byte@0x18
   (0 Boolean, 1 Axis1D, 2 Axis2D, 3 Axis3D; 32-byte stride).  Raw tag for
   IMC_Search actions comes from UInputAction ValueType byte +0x40
   (read at 0x1444c128b in 0x1444c1200): IA_Move / IA_Look are Axis2D (tag 2),
   IA_Interact is Boolean (tag 0).
2. CDO defaults from the four modifier constructors and the LookSettings
   constructor:
     DeadZone    0x1444bfe90 Lower=0.2f +0x28, Upper=1.0f +0x2c, Type=1 +0x30
     Scalar      0x1444bffe0 X/Y/Z = 1.0 double at +0x28/+0x30/+0x38
     Negate      0x1444bff10 bX/bY/bZ = true at +0x28/+0x29/+0x2a
     SwizzleAxis 0x1444c0130 Order=0 (YXZ) at +0x28
     LookSettings 0x144d0ea10 Device=0 (Mouse) at +0x28
3. ModifyRawValue semantics (all five functions byte-pinned by window sha256):
     DeadZone    0x1444cf350 tag 0 copies 32 bytes; Axial type 0 float32
                 per-axis remap with precomputed reciprocal; Radial type 1 /
                 UnscaledRadial type 2 double sqrt/div over normalized
                 direction; out.tag=3.
     Scalar      0x1444cfd40 tag 0 copies 32 bytes; else per-axis double
                 multiply; out.tag=3.
     SwizzleAxis 0x1444d0830 orders 0..4 (YXZ ZYX XZY YZX ZXY), >=5 identity;
                 tag preserved; tag 0/1 => y=z=0, tag 2 => z=0.
     Negate      0x1444cfa60 per-axis +-1 double multiply; out.tag=3 always.
     LookSettings 0x144dc2b30 null settings => copy 32 bytes unchanged (no
                 masking); else device=[this+0x28], sensitivity from
                 0x144db78a0 (index [settings+0x1d4 mouse/+0x1d8 gamepad]
                 clamped [1,10], lookup 0x144db3e00 over TArray<float>
                 [settings+0xd8 mouse/+0xe8 gamepad], missing slot => 1.0f),
                 invert from 0x144db80a0 ([settings+0x1e8 mouse/+0x1e9
                 gamepad]), x' = x*double(sens), y' = y*double(f32(factor*sens))
                 with factor +1.0f/-1.0f, z' = z, tag preserved, then masking
                 tag 0/1 => y=z=0, tag 2 => z=0.
4. LookSettings state owner is BCS_GameUserSettings (ctor 0x144d0e3f0,
   StaticClass 0x144d09080): indices +0x1d4/+0x1d8 initialized to 5/5, invert
   word +0x1e8 zeroed, and the ctor stores nothing into the sensitivity TArrays
   +0xd8/+0xe8 (base ctor 0x142870310 zeroes +0xd8/+0xe0, i.e. mouse TArray
   ptr/num/max; gamepad +0xe8 relies on zero-initialized UObject memory).  The
   CDO arrays are therefore empty and 0x144db3e00 falls back to 1.0f for both
   devices.  Runtime population of those arrays was NOT recovered; tests may
   inject explicit non-default tables and this probe labels such vectors
   "configured_test_only".
5. Cooked /Game/Bacchus/Gameplay/Input/IMC_Search manifest (15 exports, 15
   mappings) pins export parameters and mapping modifier chains from
   analysis/input/cooked_input_assets.json.  Only Negate_0 serializes bX=false
   and bZ=false (bY stays default true); LookSettings_1 serializes
   Device=Gamepad; all other modifier exports have no serialized properties.

The probe is static and deterministic: --emit writes the committed evidence
JSON, --expect-json compares byte-for-byte.  Model vectors encode expected
outputs that were independently reproduced against the original exe functions
with Unicorn during recovery (25,052 checks, 0 mismatches); the probe itself
re-checks the pinned outputs with a stdlib-only model and never requires
capstone/unicorn/pefile.  It never commits the original exe.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p16.agent52.input_modifiers.v1"
GENERATOR = "tools/rev/p16_agent52_input_modifier_probe.py"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXE_SIZE = 151393064
EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
IMAGE_BASE = 0x140000000

# (id, va, length, expected_sha256, note)
WINDOW_CHECKS = [
    ("deadzone_ctor", 0x1444BFE90, 0x3B,
     "55d42c2d5ca5027e93bf1cb260be5242f81be914c7cbe9630f6f2cda1c4cfdfa",
     "InputModifierDeadZone CDO ctor: Lower=0.2f, Upper=1.0f, Type=1"),
    ("scalar_ctor", 0x1444BFFE0, 0x41,
     "e02f8627a8461462253aa45d3eea5bf0435802a915e371bbd3fae1bf98327721",
     "InputModifierScalar CDO ctor: X=Y=Z=1.0 double"),
    ("negate_ctor", 0x1444BFF10, 0x33,
     "1574a15a694fea10aac217777dfa221db9b6ee4bca6cd11f1f1b1def4ae0f56c",
     "InputModifierNegate CDO ctor: bX=bY=bZ=true"),
    ("swizzle_ctor", 0x1444C0130, 0x2D,
     "6639e85c54e1c9e335002199c8ce72a45bed9d21c21537b857cf8a52bb3c0868",
     "InputModifierSwizzleAxis CDO ctor: Order=0 YXZ"),
    ("look_ctor", 0x144D0EA10, 0x2D,
     "17dd33fcd8d92e93d3cfdd96c766515ecb105a2c5f21c25ed843e842bfbef1b2",
     "BCS_InputModifier_LookSettings CDO ctor: Device=0 Mouse"),
    ("look_registration", 0x144CFDF60, 0xDD,
     "d0b2c90d985af169132ef9d09a94c027e9d3aeb793ada2f057bd5690c4ef9c80",
     "BCS_InputModifier_LookSettings class registration (class name/module/size 0x30)"),
    ("deadzone_modify", 0x1444CF350, 0x613,
     "99c990782a0746cc696108ceed6115075e0d748c645148a38d0cac647bc6f963",
     "InputModifierDeadZone::ModifyRawValue pdata window"),
    ("negate_modify", 0x1444CFA60, 0x75,
     "90f92f8c1a6a778f60a98639f04a1d24b74f00d8b759ca514ac3fc7573a5c85f",
     "InputModifierNegate::ModifyRawValue"),
    ("scalar_modify", 0x1444CFD40, 0x5A,
     "201efbc5b56e644444062f2552b37646581f7755da6d8f51566d8df4b4816de2",
     "InputModifierScalar::ModifyRawValue"),
    ("swizzle_modify", 0x1444D0830, 0x100,
     "6b091977be3bed30f3125ebd5a58210d04f1acdd3b45ce8d2d840381d01b980a",
     "InputModifierSwizzleAxis::ModifyRawValue pdata window"),
    ("look_modify", 0x144DC2B30, 0xF1,
     "da05de9004eac2a1f83704b00bcf77bdfab910ee5073f304bb4fea484397aa26",
     "BCS_InputModifier_LookSettings::ModifyRawValue contiguous 3-fragment total"),
    ("look_modify_frag0", 0x144DC2B30, 0x44,
     "1afc63775a369bfbc20fc6a9e80d0e74601d1f69cd91522b8e29196fd86aaaa6",
     "LookSettings ModifyRawValue fragment 0 (settings lookup/null copy/device)"),
    ("look_modify_frag1", 0x144DC2B74, 0x81,
     "b6c68d94a6302ce0c1445cdd52c4ca1ecb2666e7f8b663d37066c2f83e97bd86",
     "LookSettings ModifyRawValue fragment 1 (sensitivity/invert/scale)"),
    ("look_modify_frag2", 0x144DC2BF5, 0x2C,
     "aa7ae771fc13d6736e5b74816b76923163bf7f5cccfd1ecd745f74431c9ffcce",
     "LookSettings ModifyRawValue fragment 2 (tag masking/epilogue)"),
    ("get_settings", 0x144DB7280, 0x4F,
     "29a7f07ce458c16a5a621592837af88d538ed95743897f0474ed75c6013d81ba",
     "LookSettings settings accessor -> BCS_GameUserSettings*"),
    ("look_sensitivity", 0x144DB78A0, 0x7A,
     "aa8f742522e569d346018038b68fb5fda104ae89c84711d052eb7a432501fbc1",
     "sensitivity index select/load/clamp [1,10] + tail-jump lookup"),
    ("look_lookup", 0x144DB3E00, 0x38,
     "ce8836ad6faa6c58853263f21842e7a83e3188d461cb2b10578f3c3708453134",
     "TArray<float> lookup (+0xd8/+0xe8), fallback +1.0f for missing slot"),
    ("look_invert", 0x144DB80A0, 0x15,
     "67ccc9481e98d1d05504a175e05774932cc52e85e9078e9e3ae544f44bec341e",
     "invert byte getter (+0x1e8 mouse / +0x1e9 gamepad)"),
    ("gus_ctor", 0x144D0E3F0, 0xE0,
     "92520563543be2460bb56edf1ee625fda2d34446751262f9ac6294df16fc63de",
     "BCS_GameUserSettings CDO ctor (indices 5/5, invert false, no TArray populate)"),
    ("gus_staticclass", 0x144D09080, 0xE1,
     "7ce2cd7bfd8110c4296590a2e58c9e169f7b0cbd2e5281a8f16346343a51bf78",
     "BCS_GameUserSettings StaticClass (size 0x208, vtable, /Script/Bacchus)"),
    ("base_ctor", 0x142870310, 0xE9,
     "2d55a52635d7df9ce26d89402cd9cb28cf63bced62244de33a603a46113d9ef4",
     "BCS_GameUserSettings base ctor (zeroes +0xd8/+0xe0 mouse TArray)"),
    ("get_look_sens_thunk", 0x144D20070, 0x8C,
     "6626811489b34b79b3b9da4bfb06b0137d86f2a94e21b26c28b507c97e7b7861",
     "GetLookSensitivity Blueprint thunk"),
    ("invert_getter_thunk", 0x144D23AE0, 0x8A,
     "e19cdc6abb390930f0d93eea18b9649a9884f36e755f822a57415bb67ff3dee8",
     "invert getter Blueprint thunk"),
    ("devsettings_singleton", 0x144CEC630, 0xDD,
     "cc06be3c8dc0fce9cdb053f8f71b027b271f910d0a4974837ac275e620fdb90e",
     "static class getter singleton; holds BCS_GameUserSettings* at +0x118"),
]

# (id, va, expected_hex, note)
BYTE_CHECKS = [
    # --- DeadZone ModifyRawValue ------------------------------------------
    ("dz_entry", 0x1444CF350, "4055488bec4883ec60",
     "DeadZone ModifyRawValue prologue (pdata entry)"),
    ("dz_tag_test", 0x1444CF361, "4584c07519",
     "test r8b(tag),r8b; jne non-boolean path"),
    ("dz_tag0_copy", 0x1444CF366, "410f1001",
     "tag 0: movups xmm0,[r9] 32-byte unchanged copy"),
    ("dz_type_load", 0x1444CF383, "0fb65130",
     "movzx edx, byte [rcx+0x30] (DeadZoneType)"),
    ("dz_dispatch_axial", 0x1444CF3A6, "85d20f84ad040000",
     "test edx,edx; je 0x1444cf85b type 0 Axial"),
    ("dz_dispatch_radial", 0x1444CF3AE, "83ea010f8435020000",
     "sub edx,1; je 0x1444cf5ec type 1 Radial"),
    ("dz_dispatch_unscaled", 0x1444CF3B7, "83fa010f8576050000",
     "cmp edx,1; jne 0x1444cf936 type 2 UnscaledRadial else passthrough"),
    ("dz_radial_tag3_test", 0x1444CF5EC, "4180f803",
     "cmp r8b,3 (Radial 3D branch)"),
    ("dz_axial_divss", 0x1444CF88C, "f30f5ee8",
     "divss xmm5,xmm0 precomputed float 1/(upper-lower)"),
    ("dz_axial_maxss", 0x1444CF89E, "f30f5fd1",
     "maxss xmm2,xmm1 clamp >= 0"),
    ("dz_axial_mulss", 0x1444CF8A2, "f30f59d5",
     "mulss xmm2,xmm5 clamped * reciprocal"),
    ("dz_axial_minss", 0x1444CF8A6, "f30f5dd7",
     "minss xmm2,xmm7 clamp <= 1"),
    ("dz_axial_sign_branch", 0x1444CF8AA, "770a",
     "ja positive; jae zero; else xor sign mask"),
    ("dz_passthrough_tag3", 0x1444CF952, "41c6421803",
     "type > 2: values copied, tag set to 3"),
    # --- Negate ModifyRawValue --------------------------------------------
    ("neg_bz_cmp", 0x1444CFA64, "80792a00",
     "cmp byte [rcx+0x2a],0 (bZ)"),
    ("neg_plus_one_load", 0x1444CFA72, "f20f10151e694502",
     "movsd xmm2,[rip+...] +1.0 double at 0x146926398"),
    ("neg_minus_one_load", 0x1444CFA7A, "f20f100d66f74602",
     "movsd xmm1,[rip+...] -1.0 double at 0x14693f1e8"),
    ("neg_tag3_store", 0x1444CFACC, "c6421803",
     "mov byte [rdx+0x18],3 (tag 3 always, even tag 0)"),
    # --- Scalar ModifyRawValue --------------------------------------------
    ("scalar_tag0_test", 0x1444CFD44, "4180791800",
     "cmp byte [r9+0x18],0"),
    ("scalar_tag0_je", 0x1444CFD49, "488bc27437",
     "mov rax,rdx; je 0x1444cfd85 copy path"),
    ("scalar_scale_z", 0x1444CFD58, "f20f595138",
     "mulsd xmm2,[rcx+0x38] scalar z double"),
    ("scalar_tag3_store", 0x1444CFD7C, "c6421803",
     "mov byte [rdx+0x18],3 non-boolean path"),
    ("scalar_tag0_copy", 0x1444CFD85, "410f1001",
     "tag 0: 32-byte unchanged copy"),
    # --- SwizzleAxis ModifyRawValue ---------------------------------------
    ("swizzle_order_load", 0x1444D0838, "440fb64128",
     "movzx r8d, byte [rcx+0x28] (Order)"),
    ("swizzle_dispatch0", 0x1444D084D, "4585c00f848d000000",
     "test r8d,r8d; je 0x1444d08e3 order 0 YXZ"),
    ("swizzle_tag_load", 0x1444D08F2, "410fb64918",
     "movzx ecx, byte [r9+0x18] tag preserved"),
    ("swizzle_mask_cmp1", 0x1444D0913, "83f901",
     "cmp ecx,1 (tag 2 clears z only)"),
    ("swizzle_mask_y0", 0x1444D0920, "48894208",
     "mov qword [rdx+8], rax y=0 for tags 0/1"),
    ("swizzle_mask_z0", 0x1444D0924, "48894210",
     "mov qword [rdx+0x10], rax z=0 for tags 0/1/2"),
    # --- LookSettings ModifyRawValue --------------------------------------
    ("look_null_test", 0x144DC2B55, "4885c07513",
     "test rax,rax; jne 0x144dc2b6d non-null settings path"),
    ("look_null_copy", 0x144DC2B5A, "0f1007",
     "null settings: copies 32 bytes unchanged, no tag masking"),
    ("look_device_load", 0x144DC2B6D, "0fb65528",
     "movzx edx, byte [rbp+0x28] (Device 0 Mouse 1 Gamepad)"),
    ("look_call_sensitivity", 0x144DC2B79, "e8224dffff",
     "call 0x144db78a0 sensitivity lookup"),
    ("look_cvtss2sd_x", 0x144DC2B93, "f30f5ace",
     "cvtss2sd xmm1,xmm6 sensitivity f32 -> double"),
    ("look_x_mulsd", 0x144DC2B97, "f20f59d1",
     "mulsd xmm2,xmm1 x' = x * double(sens)"),
    ("look_call_invert", 0x144DC2BA1, "e8fa54ffff",
     "call 0x144db80a0 invert getter"),
    ("look_invert_branch", 0x144DC2BA8, "740a",
     "test al,al; je +0x0a (invert ? -1.0f : +1.0f)"),
    ("look_neg_factor", 0x144DC2BAA, "f30f1005deb2b701",
     "movss xmm0,[rip+...] -1.0f at 0x14693de90"),
    ("look_pos_factor", 0x144DC2BB4, "f30f10057c37b601",
     "movss xmm0,[rip+...] +1.0f at 0x146926338"),
    ("look_factor_mulss", 0x144DC2BC8, "f30f59c6",
     "mulss xmm0,xmm6 factor * sens in float32"),
    ("look_tag_store", 0x144DC2BCC, "884b18",
     "mov byte [rbx+0x18],cl tag = input tag"),
    ("look_y_cvtps2pd", 0x144DC2BD4, "0f5ac0",
     "cvtps2pd xmm0,xmm0 f32 y factor -> double"),
    ("look_y_mulsd", 0x144DC2BD7, "f20f59c8",
     "mulsd xmm1,xmm0 y' = y * double(f32(factor*sens))"),
    ("look_mask_cmp_tag", 0x144DC2BF1, "85c9",
     "test ecx,ecx tag 0 clears y and z"),
    ("look_mask_tag0", 0x144DC2BF3, "740c",
     "je 0x144dc2c01 clear y then fallthrough clear z"),
    ("look_mask_tag1", 0x144DC2BF8, "7407",
     "sub ecx,1; je 0x144dc2c01 clear y then z"),
    ("look_mask_tag2", 0x144DC2BFD, "7406",
     "cmp ecx,1; je 0x144dc2c05 clear z only"),
    ("look_mask_y0", 0x144DC2C01, "48894308",
     "mov qword [rbx+8], rax y=0"),
    ("look_mask_z0", 0x144DC2C05, "48894310",
     "mov qword [rbx+0x10], rax z=0"),
    # --- 0x144db78a0 sensitivity index/select/clamp -----------------------
    ("sens_call_singleton", 0x144DB78B7, "e8744df3ff",
     "call 0x144cec630 singleton getter"),
    ("sens_ensure_check", 0x144DB78BF, "4883b81801000000",
     "cmp qword [rax+0x118],0 (BCS_GameUserSettings*)"),
    ("sens_ensure_call", 0x144DB78CC, "e83f6d63fc",
     "call 0x1413ee610 ensure settings object"),
    ("sens_get_gus", 0x144DB78D1, "488b8b18010000",
     "mov rcx,[rbx+0x118] settings object"),
    ("sens_device_cmp", 0x144DB78D8, "4080ff01",
     "cmp dil,1 device==1 gamepad else mouse"),
    ("sens_mouse_offset", 0x144DB78DC, "b8d4010000",
     "mov eax,0x1d4 mouse index offset"),
    ("sens_gamepad_offset", 0x144DB78E7, "bad8010000",
     "mov edx,0x1d8 gamepad index offset"),
    ("sens_clamp10", 0x144DB78EF, "b80a000000",
     "mov eax,10 upper clamp bound"),
    ("sens_cmp_index", 0x144DB78F4, "390432",
     "cmp dword [rdx+rsi],eax index vs 10"),
    ("sens_cmovl", 0x144DB78F7, "0f4c0432",
     "cmovl eax,[rdx+rsi] min(index,10)"),
    ("sens_clamp1", 0x144DB78FF, "413bc0",
     "cmp eax,r8d lower bound 1"),
    ("sens_cmovg", 0x144DB7902, "440f4fc0",
     "cmovg r8d,eax max(...,1)"),
    ("sens_tail_jmp", 0x144DB7915, "e9e6c4ffff",
     "jmp 0x144db3e00 lookup (tail call)"),
    # --- 0x144db3e00 TArray lookup ----------------------------------------
    ("lookup_device_cmp", 0x144DB3E00, "80fa01",
     "cmp dl,1 device select"),
    ("lookup_off_e8", 0x144DB3E03, "b8e8000000",
     "mov eax,0xe8 gamepad TArray offset"),
    ("lookup_off_d8", 0x144DB3E08, "41b9d8000000",
     "mov r9d,0xd8 mouse TArray offset"),
    ("lookup_cmovne", 0x144DB3E0E, "410f45c1",
     "cmovne eax,r9d"),
    ("lookup_index_minus1", 0x144DB3E15, "418d48ff",
     "lea ecx,[r8-1] element index"),
    ("lookup_bounds_hi", 0x144DB3E1D, "3b4808",
     "cmp ecx,dword [rax+8] Num check"),
    ("lookup_load", 0x144DB3E28, "f30f104488fc",
     "movss xmm0,[rax+rcx*4-4] element value"),
    ("lookup_fallback_one", 0x144DB3E2F, "f30f10050125b701",
     "movss xmm0,[rip+...] +1.0f fallback at 0x146926338"),
    # --- 0x144db80a0 invert getter ----------------------------------------
    ("invert_cmp", 0x144DB80A0, "80fa01",
     "cmp dl,1"),
    ("invert_jne", 0x144DB80A3, "7508",
     "jne mouse path"),
    ("invert_gamepad", 0x144DB80A5, "0fb681e9010000",
     "movzx eax, byte [rcx+0x1e9] gamepad invert"),
    ("invert_mouse", 0x144DB80AD, "0fb681e8010000",
     "movzx eax, byte [rcx+0x1e8] mouse invert"),
    # --- BCS_GameUserSettings ctor/base ctor ------------------------------
    ("gus_ctor_call_base", 0x144D0E408, "e8031fb6fd",
     "call 0x142870310 base ctor"),
    ("gus_invert_word_init0", 0x144D0E44A, "668983e8010000",
     "mov word [rbx+0x1e8],ax (ax=0 -> mouse+gamepad invert false)"),
    ("gus_mouse_index5", 0x144D0E476, "c783d401000005000000",
     "mov dword [rbx+0x1d4],5 mouse index"),
    ("gus_gamepad_index5", 0x144D0E480, "c783d801000005000000",
     "mov dword [rbx+0x1d8],5 gamepad index"),
    ("gus_1fc_1f", 0x144D0E4B8, "48c783fc0100000000803f",
     "mov qword [rbx+0x1fc],0x3f800000 (1.0f)"),
    ("base_zero_mouse_ptr", 0x142870374, "4889bbd8000000",
     "mov qword [rbx+0xd8],rdi(0) mouse TArray ptr"),
    ("base_zero_mouse_num", 0x14287037B, "4889bbe0000000",
     "mov qword [rbx+0xe0],rdi(0) mouse TArray Num/Max"),
    # --- Modifier CDO ctors ------------------------------------------------
    ("deadzone_ctor_lower", 0x1444BFEB0, "c74328cdcc4c3e",
     "mov dword [rbx+0x28],0x3e4ccccd (0.2f Lower)"),
    ("deadzone_ctor_upper", 0x1444BFEBA, "c7432c0000803f",
     "mov dword [rbx+0x2c],0x3f800000 (1.0f Upper)"),
    ("deadzone_ctor_type1", 0x1444BFEC1, "c6433001",
     "mov byte [rbx+0x30],1 (Radial)"),
    ("scalar_ctor_store_xy", 0x1444C000A, "0f114328",
     "movups [rbx+0x28],xmm0 defaults x=y=1.0"),
    ("scalar_ctor_store_z", 0x1444C0016, "f20f114338",
     "movsd [rbx+0x38],xmm0 default z=1.0"),
    ("negate_ctor_flags_xy", 0x1444BFF30, "66c743280101",
     "mov word [rbx+0x28],0x101 (bX=1,bY=1)"),
    ("negate_ctor_bz_true", 0x1444BFF39, "c6432a01",
     "mov byte [rbx+0x2a],1 (bZ=true)"),
    ("swizzle_ctor_order0", 0x1444C0150, "c6432800",
     "mov byte [rbx+0x28],0 (Order=YXZ)"),
    ("look_ctor_device0", 0x144D0EA30, "c6432800",
     "mov byte [rbx+0x28],0 (Device=Mouse)"),
    # --- FInputActionValue tag source -------------------------------------
    ("action_valuetype_read", 0x1444C128B, "410fb64840",
     "movzx ecx, byte [r8+0x40] UInputAction ValueType -> FInputActionValue tag"),
]

# (id, call_va, expected_target_va, note)
REL32_CHECKS = [
    ("look_modify_calls_get_settings", 0x144DC2B4D, 0x144DB7280,
     "LookSettings ModifyRawValue -> settings accessor"),
    ("look_modify_calls_sensitivity", 0x144DC2B79, 0x144DB78A0,
     "LookSettings ModifyRawValue -> sensitivity index/lookup"),
    ("look_modify_calls_invert", 0x144DC2BA1, 0x144DB80A0,
     "LookSettings ModifyRawValue -> invert getter"),
    ("sens_calls_singleton", 0x144DB78B7, 0x144CEC630,
     "sensitivity helper -> static class singleton"),
    ("sens_calls_ensure", 0x144DB78CC, 0x1413EE610,
     "sensitivity helper -> ensure settings object"),
    ("gus_ctor_calls_base", 0x144D0E408, 0x142870310,
     "BCS_GameUserSettings ctor -> base ctor"),
    ("deadzone_ctor_calls_super", 0x1444BFEA4, 0x1414E9BF0,
     "DeadZone ctor -> UObject base ctor"),
    ("scalar_ctor_calls_super", 0x1444BFFF4, 0x1414E9BF0,
     "Scalar ctor -> UObject base ctor"),
    ("negate_ctor_calls_super", 0x1444BFF24, 0x1414E9BF0,
     "Negate ctor -> UObject base ctor"),
    ("swizzle_ctor_calls_super", 0x1444C0144, 0x1414E9BF0,
     "SwizzleAxis ctor -> UObject base ctor"),
    ("look_ctor_calls_super", 0x144D0EA24, 0x1444C2200,
     "LookSettings ctor -> input modifier base ctor"),
    ("get_settings_calls_0x1430490d0", 0x144DB7292, 0x1430490D0,
     "settings accessor -> world/subsystem getter"),
    ("get_settings_calls_gameusersettings", 0x144DB72A1, 0x144D09080,
     "settings accessor -> BCS_GameUserSettings StaticClass"),
]

# (id, va, length, expected_hex, note)
CONSTANT_CHECKS = [
    ("const_double_plus_one", 0x146926398, 8, "000000000000f03f",
     "double +1.0 used by Negate"),
    ("const_double_minus_one", 0x14693F1E8, 8, "000000000000f0bf",
     "double -1.0 used by Negate"),
    ("const_float_plus_one", 0x146926338, 4, "0000803f",
     "float +1.0 used by LookSettings positive factor and lookup fallback"),
    ("const_float_minus_one", 0x14693DE90, 4, "000080bf",
     "float -1.0 used by LookSettings invert factor"),
    ("const_scalar_ctor_xy", 0x14862D288, 16,
     "000000000000f03f000000000000f03f",
     "double 1.0,1.0 loaded by Scalar ctor for +0x28/+0x30 (movups [rip+0x416d27e] at 0x1444c0003)"),
    ("const_scalar_ctor_z", 0x14862D298, 8, "000000000000f03f",
     "double 1.0 loaded by Scalar ctor for +0x38 (movsd [rip+0x416d282] at 0x1444c000e)"),
]

# (id, va, expected_text, note)
STRING_CHECKS = [
    ("string_looksettings_class", 0x14790D608, "BCS_InputModifier_LookSettings",
     "UTF-16 class name registered at 0x144cfdf60"),
    ("string_gameusersettings_class", 0x1479067E0, "BCS_GameUserSettings",
     "UTF-16 class name for settings owner"),
]

COOKED_REL = "analysis/input/cooked_input_assets.json"
COOKED_RAW_DUMP_SHA256 = (
    "f82946fecf35ab51642897cd6570f75ed747219c63a0fa25f69e457ad7d28ff0"
)
COOKED_EXPORTS_SHA256 = (
    "827e06decc4c0be432c49632f916515d31ea7ba35e1791992fd46cf03d031ac3"
)
COOKED_MAPPINGS_SHA256 = (
    "0cee87bed71e64ec21786e768fa48602cebbba4b7ed61ffcbbfbd23268ade50c"
)
COOKED_EXPECTED_MODIFIERS = [
    "BCS_InputModifier_LookSettings_0",
    "InputModifierDeadZone_0",
    "InputModifierDeadZone_1",
    "InputModifierNegate_1",
    "InputModifierNegate_2",
    "InputModifierNegate_3",
    "InputModifierNegate_4",
    "InputModifierScalar_0",
    "InputModifierSwizzleAxis_0",
    "InputModifierSwizzleAxis_1",
    "InputModifierSwizzleAxis_2",
    "InputModifierSwizzleAxis_3",
]

CFG_TEST_TABLE = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]


# ---------------------------------------------------------------------------
# Recovered model (stdlib only; mirrors src/gameplay/search_collection.cpp)
# ---------------------------------------------------------------------------
def f32(value: float) -> float:
    return struct.unpack("<f", struct.pack("<f", value))[0]


def ieee_div(a: float, b: float) -> float:
    if b == 0.0:
        if a == 0.0:
            return float("nan")
        return math.copysign(math.inf, a) * math.copysign(1.0, b)
    return a / b


def f32_div(a: float, b: float) -> float:
    return f32(ieee_div(a, b))


def x86_maxss(a: float, b: float) -> float:
    if math.isnan(a) or math.isnan(b):
        return b
    return a if a > b else b


def x86_minss(a: float, b: float) -> float:
    if math.isnan(a) or math.isnan(b):
        return b
    return a if a < b else b


def sign_finish(value: float, ref: float) -> float:
    if ref > 0.0:
        return value
    if ref == 0.0:
        return 0.0
    return -value


def dz_axial_component(cf: float, lower: float, inv_range: float) -> float:
    abs_cf = abs(cf)
    m = f32(abs_cf - lower)
    clamped = x86_maxss(m, 0.0)
    scale = f32(clamped * inv_range)
    scale = x86_minss(scale, 1.0)
    return sign_finish(scale, cf)


def dz_radial_scale(len_f: float, lower: float, upper: float) -> float:
    rng = f32(upper - lower)
    d = f32(len_f - lower)
    d = x86_maxss(d, 0.0)
    scale = f32_div(d, rng)
    scale = x86_minss(scale, 1.0)
    return sign_finish(scale, len_f)


def dz_unscaled_scale(len_f: float, lower: float, upper: float) -> float:
    if not (len_f >= lower):
        return 0.0
    scale = x86_minss(upper, len_f)
    return sign_finish(scale, len_f)


def dz_unscaled_scalar(cf: float, lower: float, upper: float) -> float:
    abs_cf = abs(cf)
    if not (abs_cf >= lower):
        return 0.0
    scale = x86_minss(upper, abs_cf)
    return sign_finish(scale, cf)


def normalized_dir(inp, dims):
    norm2 = inp[0] * inp[0] + inp[1] * inp[1]
    if dims == 3:
        norm2 += inp[2] * inp[2]
    if norm2 == 1.0:
        return [inp[0], inp[1], inp[2]]
    if norm2 >= 1e-8:
        inv = 1.0 / math.sqrt(norm2)
        return [inp[0] * inv, inp[1] * inv, inp[2] * inv]
    return [0.0, 0.0, 0.0]


def apply_dead_zone(lower, upper, dz_type, inp):
    x, y, z, tag = inp
    if tag == 0:
        return (x, y, z, tag)
    if dz_type == 0:
        inv_range = f32_div(1.0, f32(upper - lower))
        cfx, cfy, cfz = f32(x), f32(y), f32(z)
        return (
            float(dz_axial_component(cfx, lower, inv_range)),
            float(dz_axial_component(cfy, lower, inv_range)),
            float(dz_axial_component(cfz, lower, inv_range)),
            3,
        )
    if dz_type in (1, 2):
        radial = dz_type == 1
        if tag == 3:
            d = normalized_dir((x, y, z), 3)
            len_f = f32(math.sqrt(x * x + y * y + z * z))
            scale = dz_radial_scale(len_f, lower, upper) if radial else dz_unscaled_scale(len_f, lower, upper)
            sd = float(scale)
            return (d[0] * sd, d[1] * sd, d[2] * sd, 3)
        if tag == 2:
            d = normalized_dir((x, y, 0.0), 2)
            len_f = f32(math.sqrt(x * x + y * y))
            scale = dz_radial_scale(len_f, lower, upper) if radial else dz_unscaled_scale(len_f, lower, upper)
            sd = float(scale)
            return (d[0] * sd, d[1] * sd, 0.0, 3)
        cf = f32(x)
        if radial:
            rng = f32(upper - lower)
            af = abs(cf)
            dd = x86_maxss(f32(af - lower), 0.0)
            s = x86_minss(f32_div(dd, rng), 1.0)
            scale = sign_finish(s, cf)
        else:
            scale = dz_unscaled_scalar(cf, lower, upper)
        return (float(scale), y, z, 3)
    return (x, y, z, 3)


def apply_negate(bx, by, bz, inp):
    x, y, z, _tag = inp
    return (
        x * (-1.0 if bx else 1.0),
        y * (-1.0 if by else 1.0),
        z * (-1.0 if bz else 1.0),
        3,
    )


def apply_scalar(sx, sy, sz, inp):
    x, y, z, tag = inp
    if tag == 0:
        return (x, y, z, tag)
    return (x * sx, y * sy, z * sz, 3)


def apply_swizzle(order, inp):
    x, y, z, tag = inp
    if order == 0:
        ox, oy, oz = y, x, z
    elif order == 1:
        ox, oy, oz = z, y, x
    elif order == 2:
        ox, oy, oz = x, z, y
    elif order == 3:
        ox, oy, oz = y, z, x
    elif order == 4:
        ox, oy, oz = z, x, y
    else:
        ox, oy, oz = x, y, z
    if tag in (0, 1):
        oy = 0.0
        oz = 0.0
    elif tag == 2:
        oz = 0.0
    return (ox, oy, oz, tag)


def look_sensitivity_value(mouse_vals, pad_vals, mouse_index, pad_index, gamepad):
    vals = pad_vals if gamepad else mouse_vals
    idx = pad_index if gamepad else mouse_index
    if idx > 10:
        idx = 10
    if idx < 1:
        idx = 1
    element = idx - 1
    if element >= len(vals):
        return 1.0
    return f32(vals[element])


def apply_look_settings(available, device, mouse_vals, pad_vals, mouse_index,
                        pad_index, mouse_invert, pad_invert, inp):
    x, y, z, tag = inp
    if not available:
        return (x, y, z, tag)
    gamepad = device == 1
    sens = look_sensitivity_value(mouse_vals, pad_vals, mouse_index, pad_index, gamepad)
    invert = pad_invert if gamepad else mouse_invert
    factor = -1.0 if invert else 1.0
    ox = x * float(sens)
    y_factor = f32(f32(factor) * f32(sens))
    oy = y * float(y_factor)
    oz = z
    if tag in (0, 1):
        oy = 0.0
        oz = 0.0
    elif tag == 2:
        oz = 0.0
    return (ox, oy, oz, tag)


def normalize_look_state(spec: dict | None) -> dict:
    spec = spec or {}
    return {
        "available": bool(spec.get("available", True)),
        "mouse_values": [f32(v) for v in spec.get("mouse_values", [])],
        "gamepad_values": [f32(v) for v in spec.get("gamepad_values", [])],
        "mouse_index": int(spec.get("mouse_index", 5)),
        "gamepad_index": int(spec.get("gamepad_index", 5)),
        "mouse_invert": bool(spec.get("mouse_invert", False)),
        "gamepad_invert": bool(spec.get("gamepad_invert", False)),
    }


def run_modifier_spec(mod: dict, inp, state: dict):
    kind = mod["kind"]
    if kind == "DeadZone":
        return apply_dead_zone(
            f32(mod.get("lower", 0.2)), f32(mod.get("upper", 1.0)),
            int(mod.get("type", 1)), inp)
    if kind == "Scalar":
        return apply_scalar(mod.get("x", 1.0), mod.get("y", 1.0),
                            mod.get("z", 1.0), inp)
    if kind == "SwizzleAxis":
        return apply_swizzle(int(mod.get("order", 0)), inp)
    if kind == "Negate":
        return apply_negate(mod.get("x", True), mod.get("y", True),
                            mod.get("z", True), inp)
    if kind == "LookSettings":
        return apply_look_settings(
            state["available"], int(mod.get("device", 0)),
            state["mouse_values"], state["gamepad_values"],
            state["mouse_index"], state["gamepad_index"],
            state["mouse_invert"], state["gamepad_invert"], inp)
    raise ValueError(f"unknown modifier kind {kind!r}")


def run_chain_spec(chain: list[dict], raw, state: dict):
    val = (float(raw[0]), float(raw[1]), float(raw[2]), int(raw[3]))
    for mod in chain:
        val = run_modifier_spec(mod, val, state)
    return val


def double_bits(value: float) -> str:
    return struct.pack("<d", float(value)).hex()


def vector_matches(actual, expected: dict) -> tuple[bool, list[str]]:
    actual_bits = [double_bits(actual[0]), double_bits(actual[1]), double_bits(actual[2]),
                   int(actual[3])]
    expected_bits = [
        double_bits(expected["x"]), double_bits(expected["y"]),
        double_bits(expected["z"]), int(expected["tag"]),
    ]
    bits_consistent = expected_bits[:3] == [double_bits(expected[k]) for k in ("x", "y", "z")]
    # expected["bits"], when present, pins the exact double encodings.
    if "bits" in expected and expected["bits"] != expected_bits[:3]:
        bits_consistent = False
    ok = actual_bits == expected_bits and bits_consistent
    return ok, actual_bits


# Modifier spec shorthands for the vectors below (recovered CDO defaults).
SWIZZLE_YXZ = {"kind": "SwizzleAxis", "order": 0}
NEGATE_ALL = {"kind": "Negate", "x": True, "y": True, "z": True}
NEGATE_Y_ONLY = {"kind": "Negate", "x": False, "y": True, "z": False}
DEADZONE_DEFAULT = {"kind": "DeadZone"}
SCALAR_ONE = {"kind": "Scalar", "x": 1.0, "y": 1.0, "z": 1.0}
LOOK_MOUSE = {"kind": "LookSettings", "device": 0}
LOOK_GAMEPAD = {"kind": "LookSettings", "device": 1}

CFG_LOOK_MOUSE = {
    "available": True,
    "mouse_values": CFG_TEST_TABLE,
    "gamepad_values": CFG_TEST_TABLE,
    "mouse_index": 10,
    "gamepad_index": 3,
    "mouse_invert": True,
    "gamepad_invert": False,
}
CFG_LOOK_GAMEPAD = {
    "available": True,
    "mouse_values": CFG_TEST_TABLE,
    "gamepad_values": CFG_TEST_TABLE,
    "mouse_index": 10,
    "gamepad_index": 3,
    "mouse_invert": True,
    "gamepad_invert": False,
}

# Expected vectors were produced from the original exe functions through
# Unicorn and matched the recovered Python/C++ model bit-for-bit.
MODEL_VECTORS = [
    {
        "id": "imc_W_tag2",
        "chain": [SWIZZLE_YXZ],
        "raw": [1.0, 0.0, 0.0, 2],
        "expected": {"x": 0.0, "y": 1.0, "z": 0.0, "tag": 2,
                     "bits": ["0000000000000000", "000000000000f03f", "0000000000000000"]},
        "note": "IMC W: SwizzleAxis Order=0 YXZ maps raw (1,0) to +Y; tag 2 preserved",
    },
    {
        "id": "imc_S_tag2",
        "chain": [SWIZZLE_YXZ, NEGATE_ALL],
        "raw": [1.0, 0.0, 0.25, 2],
        "expected": {"x": -0.0, "y": -1.0, "z": -0.0, "tag": 3,
                     "bits": ["0000000000000080", "000000000000f0bf", "0000000000000080"]},
        "note": "IMC S: Swizzle YXZ masks z (tag 2) then Negate_4 all axes sets tag 3",
    },
    {
        "id": "imc_A_tag2",
        "chain": [NEGATE_ALL],
        "raw": [1.0, 0.0, 0.25, 2],
        "expected": {"x": -1.0, "y": -0.0, "z": -0.25, "tag": 3,
                     "bits": ["000000000000f0bf", "0000000000000080", "000000000000d0bf"]},
        "note": "IMC A: Negate_1 all axes, tag 3; Negate does not mask z",
    },
    {
        "id": "imc_D_tag2",
        "chain": [],
        "raw": [1.0, 0.0, 0.0, 2],
        "expected": {"x": 1.0, "y": 0.0, "z": 0.0, "tag": 2,
                     "bits": ["000000000000f03f", "0000000000000000", "0000000000000000"]},
        "note": "IMC D: no modifiers, raw Axis2D value passes through",
    },
    {
        "id": "imc_leftstick_default",
        "chain": [DEADZONE_DEFAULT, SCALAR_ONE],
        "raw": [0.5, -0.25, 0.0, 2],
        "expected": {"x": 0.4013932247544035, "y": -0.20069661237720174,
                     "z": 0.0, "tag": 3,
                     "bits": ["35fe49356db0d93f", "35fe49356db0c9bf", "0000000000000000"]},
        "note": "IMC Gamepad_Left2D: DeadZone Radial 0.2..1.0 then Scalar 1,1,1",
    },
    {
        "id": "imc_rightstick_default",
        "chain": [NEGATE_Y_ONLY, DEADZONE_DEFAULT, LOOK_GAMEPAD],
        "raw": [0.25, 0.5, 0.0, 2],
        "expected": {"x": 0.20069661237720174, "y": -0.4013932247544035,
                     "z": 0.0, "tag": 3,
                     "bits": ["35fe49356db0c93f", "35fe49356db0d9bf", "0000000000000000"]},
        "note": "IMC Gamepad_Right2D: Negate_0 Y-only, DeadZone Radial, LookSettings gamepad CDO defaults (empty arrays => 1.0f, no invert)",
    },
    {
        "id": "imc_mouse_default",
        "chain": [LOOK_MOUSE],
        "raw": [3.0, -4.0, 0.5, 2],
        "expected": {"x": 3.0, "y": -4.0, "z": 0.0, "tag": 2,
                     "bits": ["0000000000000840", "00000000000010c0", "0000000000000000"]},
        "note": "IMC Mouse2D: LookSettings_0 Mouse with CDO defaults (1.0f, no invert), tag 2 masks z",
    },
    {
        "id": "imc_E_tag0",
        "chain": [],
        "raw": [1.0, 2.0, 3.0, 0],
        "expected": {"x": 1.0, "y": 2.0, "z": 3.0, "tag": 0,
                     "bits": ["000000000000f03f", "0000000000000040", "0000000000000840"]},
        "note": "IMC E / IA_Interact: Boolean tag 0, no modifiers (raw tag 0 is IA_Interact ValueType)",
    },
    {
        "id": "look_mouse_configured_testonly",
        "chain": [LOOK_MOUSE],
        "raw": [2.0, -4.0, 6.0, 3],
        "look_settings": CFG_LOOK_MOUSE,
        "configured_test_only": True,
        "expected": {"x": 10.0, "y": 20.0, "z": 6.0, "tag": 3,
                     "bits": ["0000000000002440", "0000000000003440", "0000000000001840"]},
        "note": "NOT a recovered default table: injected 0.5..5.0 fixture, mouse index 10 => 5.0f, mouse invert true => x*5, y*5 (y negative input negated by invert)",
    },
    {
        "id": "imc_rightstick_configured_testonly",
        "chain": [NEGATE_Y_ONLY, DEADZONE_DEFAULT, LOOK_GAMEPAD],
        "raw": [0.25, 0.5, 0.0, 2],
        "look_settings": CFG_LOOK_GAMEPAD,
        "configured_test_only": True,
        "expected": {"x": 0.3010449185658026, "y": -0.6020898371316052,
                     "z": 0.0, "tag": 3,
                     "bits": ["a87ef7e75144d33f", "a87ef7e75144e3bf", "0000000000000000"]},
        "note": "NOT a recovered default table: same injected fixture, gamepad index 3 => 1.5f, no invert; x,y scaled by 1.5",
    },
    {
        "id": "look_null_settings_tag2",
        "chain": [LOOK_MOUSE],
        "raw": [1.25, -2.5, 3.75, 2],
        "look_settings": {"available": False},
        "expected": {"x": 1.25, "y": -2.5, "z": 3.75, "tag": 2,
                     "bits": ["000000000000f43f", "00000000000004c0", "0000000000000e40"]},
        "note": "null settings: 32-byte copy unchanged, NO tag masking",
    },
    {
        "id": "look_default_tag1",
        "chain": [LOOK_MOUSE],
        "raw": [1.5, -2.0, 3.0, 1],
        "expected": {"x": 1.5, "y": 0.0, "z": 0.0, "tag": 1,
                     "bits": ["000000000000f83f", "0000000000000000", "0000000000000000"]},
        "note": "LookSettings CDO defaults on Axis1D: x scaled by 1.0, tag 1 masks y and z",
    },
    {
        "id": "look_empty_index0",
        "chain": [LOOK_MOUSE],
        "raw": [1.0, 2.0, 3.0, 3],
        "look_settings": {"mouse_index": 0, "gamepad_index": 11},
        "expected": {"x": 1.0, "y": 2.0, "z": 3.0, "tag": 3,
                     "bits": ["000000000000f03f", "0000000000000040", "0000000000000840"]},
        "note": "empty CDO arrays with out-of-range index 0: clamp [1,10], missing slot => 1.0f",
    },
    {
        "id": "negate_tag0_to_3",
        "chain": [NEGATE_Y_ONLY],
        "raw": [1.0, 2.0, 3.0, 0],
        "expected": {"x": 1.0, "y": -2.0, "z": 3.0, "tag": 3,
                     "bits": ["000000000000f03f", "00000000000000c0", "0000000000000840"]},
        "note": "Negate_0 bX=false bY=true bZ=false: only y flipped, tag 0 becomes 3",
    },
    {
        "id": "scalar_tag0_copy",
        "chain": [{"kind": "Scalar", "x": 2.0, "y": 3.0, "z": 4.0}],
        "raw": [1.0, 2.0, 3.0, 0],
        "expected": {"x": 1.0, "y": 2.0, "z": 3.0, "tag": 0,
                     "bits": ["000000000000f03f", "0000000000000040", "0000000000000840"]},
        "note": "Scalar tag 0 copies 32 bytes unchanged (no scaling, tag kept)",
    },
    {
        "id": "scalar_tag2_scale",
        "chain": [{"kind": "Scalar", "x": 2.0, "y": 0.5, "z": -1.0}],
        "raw": [1.5, -4.0, 3.0, 2],
        "expected": {"x": 3.0, "y": -2.0, "z": -3.0, "tag": 3,
                     "bits": ["0000000000000840", "00000000000000c0", "00000000000008c0"]},
        "note": "Scalar non-zero tag: per-axis double multiply, out.tag forced to 3 (no tag masking)",
    },
    {
        "id": "swizzle_tag0_mask",
        "chain": [{"kind": "SwizzleAxis", "order": 1}],
        "raw": [1.0, 2.0, 3.0, 0],
        "expected": {"x": 3.0, "y": 0.0, "z": 0.0, "tag": 0,
                     "bits": ["0000000000000840", "0000000000000000", "0000000000000000"]},
        "note": "SwizzleAxis order 1 ZYX on tag 0: (z,y,x)=(3,2,1), tag 0 masks y,z",
    },
    {
        "id": "swizzle_tag2_mask",
        "chain": [{"kind": "SwizzleAxis", "order": 2}],
        "raw": [1.0, 2.0, 3.0, 2],
        "expected": {"x": 1.0, "y": 3.0, "z": 0.0, "tag": 2,
                     "bits": ["000000000000f03f", "0000000000000840", "0000000000000000"]},
        "note": "SwizzleAxis order 2 XZY on tag 2: (x,z,y)=(1,3,2), tag 2 masks z only",
    },
    {
        "id": "swizzle_order3_tag3",
        "chain": [{"kind": "SwizzleAxis", "order": 3}],
        "raw": [1.0, 2.0, 3.0, 3],
        "expected": {"x": 2.0, "y": 3.0, "z": 1.0, "tag": 3,
                     "bits": ["0000000000000040", "0000000000000840", "000000000000f03f"]},
        "note": "SwizzleAxis order 3 YZX on tag 3: all components kept",
    },
    {
        "id": "swizzle_order4_tag3",
        "chain": [{"kind": "SwizzleAxis", "order": 4}],
        "raw": [1.0, 2.0, 3.0, 3],
        "expected": {"x": 3.0, "y": 1.0, "z": 2.0, "tag": 3,
                     "bits": ["0000000000000840", "000000000000f03f", "0000000000000040"]},
        "note": "SwizzleAxis order 4 ZXY on tag 3: all components kept",
    },
    {
        "id": "swizzle_order5_identity",
        "chain": [{"kind": "SwizzleAxis", "order": 5}],
        "raw": [1.0, 2.0, 3.0, 3],
        "expected": {"x": 1.0, "y": 2.0, "z": 3.0, "tag": 3,
                     "bits": ["000000000000f03f", "0000000000000040", "0000000000000840"]},
        "note": "SwizzleAxis order >= 5: identity",
    },
    {
        "id": "deadzone_tag0_copy",
        "chain": [DEADZONE_DEFAULT],
        "raw": [1.0, 2.0, 3.0, 0],
        "expected": {"x": 1.0, "y": 2.0, "z": 3.0, "tag": 0,
                     "bits": ["000000000000f03f", "0000000000000040", "0000000000000840"]},
        "note": "DeadZone tag 0 copies 32 bytes unchanged",
    },
    {
        "id": "deadzone_tag1_radial",
        "chain": [DEADZONE_DEFAULT],
        "raw": [0.5, -0.25, 0.75, 1],
        "expected": {"x": 0.375, "y": -0.25, "z": 0.75, "tag": 3,
                     "bits": ["000000000000d83f", "000000000000d0bf", "000000000000e83f"]},
        "note": "DeadZone Radial tag 1: scalar X remap (0.5-0.2)/0.8=0.375, y/z preserved, tag 3",
    },
    {
        "id": "deadzone_tag2_radial_inside",
        "chain": [DEADZONE_DEFAULT],
        "raw": [0.3, 0.4, 0.5, 2],
        "expected": {"x": 0.22499999999999998, "y": 0.30000000000000004,
                     "z": 0.0, "tag": 3,
                     "bits": ["cccccccccccccc3f", "343333333333d33f", "0000000000000000"]},
        "note": "DeadZone Radial tag 2: 2D len 0.5, scale (0.5-0.2)/0.8=0.375, dir (0.6,0.8), z=0",
    },
    {
        "id": "deadzone_tag3_radial_unit",
        "chain": [DEADZONE_DEFAULT],
        "raw": [0.6, 0.8, 0.0, 3],
        "expected": {"x": 0.6, "y": 0.8, "z": 0.0, "tag": 3,
                     "bits": ["333333333333e33f", "9a9999999999e93f", "0000000000000000"]},
        "note": "DeadZone Radial tag 3: 3D len 1.0, scale clamped 1.0",
    },
    {
        "id": "deadzone_axial_type0",
        "chain": [{"kind": "DeadZone", "type": 0}],
        "raw": [0.5, -0.25, 1.5, 2],
        "expected": {"x": 0.375, "y": -0.0624999962747097, "z": 1.0, "tag": 3,
                     "bits": ["000000000000d83f", "000000e0ffffafbf", "000000000000f03f"]},
        "note": "DeadZone Axial type 0: per-axis float32 remap with reciprocal; z=1.5 clamps to 1.0",
    },
    {
        "id": "deadzone_unscaled_type2",
        "chain": [{"kind": "DeadZone", "type": 2}],
        "raw": [0.3, 0.4, 0.0, 2],
        "expected": {"x": 0.3, "y": 0.4, "z": 0.0, "tag": 3,
                     "bits": ["333333333333d33f", "9a9999999999d93f", "0000000000000000"]},
        "note": "DeadZone UnscaledRadial type 2: len 0.5 >= lower 0.2, scale min(1.0, len)=0.5, dir*len returns input",
    },
    {
        "id": "deadzone_type3_passthrough",
        "chain": [{"kind": "DeadZone", "type": 3}],
        "raw": [1.0, 2.0, 3.0, 2],
        "expected": {"x": 1.0, "y": 2.0, "z": 3.0, "tag": 3,
                     "bits": ["000000000000f03f", "0000000000000040", "0000000000000840"]},
        "note": "DeadZone type > 2: values unchanged, tag forced to 3",
    },
]

MODEL_COMPONENT_SUMS = [
    {
        "id": "combined_move_w_d_leftstick",
        "components": [
            {"chain": [SWIZZLE_YXZ], "raw": [1.0, 0.0, 0.0, 2]},
            {"chain": [], "raw": [1.0, 0.0, 0.0, 2]},
            {"chain": [DEADZONE_DEFAULT, SCALAR_ONE], "raw": [0.5, -0.25, 0.0, 2]},
        ],
        "expected": {"x": 1.4013932247544034, "y": 0.7993033876227983,
                     "bits": ["8d7f524d1b6cf63f", "7380adb2e493e93f"]},
        "note": "evaluate_controls IA_Move sum: W swizzled (0,1) + D (1,0) + left stick DeadZone/Scalar (0.4013932247544035,-0.20069661237720174)",
    },
    {
        "id": "combined_look_mouse_rightstick",
        "components": [
            {"chain": [LOOK_MOUSE], "raw": [3.0, -4.0, 0.5, 2]},
            {"chain": [NEGATE_Y_ONLY, DEADZONE_DEFAULT, LOOK_GAMEPAD], "raw": [0.25, 0.5, 0.0, 2]},
        ],
        "expected": {"x": 3.2006966123772016, "y": -4.401393224754403,
                     "bits": ["e39f54d3069b0940", "e39f54d3069b11c0"]},
        "note": "evaluate_controls IA_Look sum: mouse LookSettings (3,-4) + right stick chain (0.20069661237720174,-0.4013932247544035)",
    },
]

RECOVERED_FACTS = {
    "finputactionvalue_layout": {
        "size": 32,
        "x": "double @0x00",
        "y": "double @0x08",
        "z": "double @0x10",
        "tag": "uint8 ValueType @0x18: 0 Boolean, 1 Axis1D, 2 Axis2D, 3 Axis3D",
        "call": "ModifyRawValue(rcx=this, rdx=out, r8=delta(unused), r9=in)",
    },
    "imc_search_action_tags": {
        "IA_Move": 2,
        "IA_Look": 2,
        "IA_Interact": 0,
        "source": "UInputAction ValueType byte +0x40, read at 0x1444c128b",
    },
    "masking": {
        "tag_0_1": "y=0, z=0",
        "tag_2": "z=0",
        "tag_3": "keep all",
        "applies_to": "SwizzleAxis (tag preserved) and LookSettings non-null path; DeadZone/Scalar tag 0 copies unchanged; Negate never masks",
    },
    "cdo_defaults": {
        "DeadZone": {"lower": "0.2f @+0x28", "upper": "1.0f @+0x2c", "type": "1 Radial @+0x30"},
        "Scalar": {"x": "1.0 double @+0x28", "y": "1.0 double @+0x30", "z": "1.0 double @+0x38"},
        "Negate": {"bX": "true @+0x28", "bY": "true @+0x29", "bZ": "true @+0x2a"},
        "SwizzleAxis": {"order": "0 YXZ @+0x28"},
        "LookSettings": {"device": "0 Mouse @+0x28"},
    },
    "look_settings_state": {
        "owner": "BCS_GameUserSettings (ctor 0x144d0e3f0, StaticClass 0x144d09080, size 0x208)",
        "mouse_index": "int32 @+0x1d4 initialized 5",
        "gamepad_index": "int32 @+0x1d8 initialized 5",
        "mouse_invert": "uint8 @+0x1e8 initialized false",
        "gamepad_invert": "uint8 @+0x1e9 initialized false",
        "mouse_values": "TArray<float> @+0xd8 (empty at CDO)",
        "gamepad_values": "TArray<float> @+0xe8 (empty at CDO)",
        "lookup": "0x144db78a0 clamps selected index to [1,10]; 0x144db3e00 returns values[index-1] if present else +1.0f (0x146926338)",
        "cdo_result": "both arrays empty => default index 5 yields 1.0f and invert false for both devices",
    },
    "unknowns": [
        "Runtime population path (config/UI/developer settings) of the sensitivity TArrays at BCS_GameUserSettings +0xd8/+0xe8 was not recovered; the removed 10-entry table from 0x144db1f30 was wrong (that address is an unrelated keybinding class).",
        "The commit state of the gamepad TArray +0xe8 relies on zero-initialized UObject memory: the base ctor 0x142870310 explicitly zeroes +0xd8/+0xe0 (mouse TArray ptr/Num/Max) but does not write +0xe8.",
        "All evidence is static PE/cooked-data inspection plus host-side Unicorn emulation and C++ unit tests; no PS4/console execution is claimed.",
    ],
    "emulation_corroboration": (
        "During recovery, the original exe ModifyRawValue functions were emulated with Unicorn "
        "against the same Python model used here: 25,052 checks (Negate 128, Scalar 64, SwizzleAxis 128, "
        "DeadZone 24,480, LookSettings 252 including configured tables and null settings), 0 mismatches. "
        "The 30 pinned model vectors below were each reproduced bit-for-bit through the real exe functions "
        "for the exact mapping chains (28 single-chain vectors + 2 component-sum expectations from the "
        "verified chain outputs). The committed probe is static and does not run Unicorn."
    ),
}


class PEImage:
    """Minimal PE32+ section reader (no pefile/pefile dependency)."""

    def __init__(self, raw: bytes):
        self.raw = raw
        if raw[:2] != b"MZ":
            raise ValueError("not a PE (missing MZ)")
        pe_off = struct.unpack_from("<I", raw, 0x3C)[0]
        if raw[pe_off : pe_off + 4] != b"PE\0\0":
            raise ValueError("bad PE signature")
        coff = pe_off + 4
        nsec = struct.unpack_from("<H", raw, coff + 2)[0]
        opt_size = struct.unpack_from("<H", raw, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", raw, opt)[0]
        if magic != 0x20B:
            raise ValueError(f"expected PE32+ optional header, got {magic:#x}")
        self.image_base = struct.unpack_from("<Q", raw, opt + 24)[0]
        if self.image_base != IMAGE_BASE:
            raise ValueError(f"unexpected image base {self.image_base:#x}")
        self.sections = []
        sec_off = opt + opt_size
        for i in range(nsec):
            base = sec_off + i * 40
            name = raw[base : base + 8].rstrip(b"\0").decode("ascii", errors="replace")
            vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", raw, base + 8)
            self.sections.append((name, vaddr, vsize, rptr, rsize))

    def read_va(self, va: int, size: int) -> bytes:
        rva = va - self.image_base
        for _name, vaddr, vsize, rptr, rsize in self.sections:
            span = max(vsize, rsize)
            if vaddr <= rva < vaddr + span:
                off = rva - vaddr
                if off + size <= rsize:
                    return self.raw[rptr + off : rptr + off + size]
                if off + size <= span:
                    tail = self.raw[rptr + off : rptr + max(0, rsize - off)]
                    return tail + b"\0" * (size - len(tail))
        raise ValueError(f"VA {va:#x} (+{size}) outside mapped sections")


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def build_cooked_checks(root: Path) -> list[dict]:
    checks: list[dict] = []
    path = root / COOKED_REL
    if not path.is_file():
        for cid in (
            "cooked_raw_dump_sha256",
            "cooked_imc_search_identity",
            "cooked_exports_digest",
            "cooked_mappings_digest",
            "cooked_looksettings_devices",
            "cooked_negate0_flags",
            "cooked_remaining_modifiers_default",
        ):
            checks.append({
                "id": cid, "kind": "cooked_asset", "ok": False,
                "expected": "cooked manifest present", "actual": "missing",
                "note": f"{COOKED_REL} not found under {root}",
            })
        return checks
    data = json.loads(path.read_text(encoding="utf-8"))
    batch0 = data["source_batches"][0]
    raw_sha = batch0.get("raw_dump_sha256", "")
    checks.append({
        "id": "cooked_raw_dump_sha256", "kind": "cooked_asset",
        "expected": COOKED_RAW_DUMP_SHA256, "actual": raw_sha,
        "ok": raw_sha == COOKED_RAW_DUMP_SHA256,
        "note": "source_batches[0].raw_dump_sha256 of the cooked input-asset dump",
    })
    matches = [a for a in data["assets"]
               if a.get("package") == "/Game/Bacchus/Gameplay/Input/IMC_Search"]
    asset = matches[0] if len(matches) == 1 else None
    if asset is None:
        for cid in (
            "cooked_imc_search_identity",
            "cooked_exports_digest",
            "cooked_mappings_digest",
            "cooked_looksettings_devices",
            "cooked_negate0_flags",
            "cooked_remaining_modifiers_default",
        ):
            checks.append({
                "id": cid, "kind": "cooked_asset", "ok": False,
                "expected": "exactly one IMC_Search asset", "actual": f"{len(matches)} matches",
                "note": "IMC_Search lookup in cooked manifest",
            })
        return checks
    exports = asset.get("exports", [])
    identity = (
        f"asset={asset.get('package')}|class={asset.get('cooked_class')}"
        f"|primary={asset.get('primary_export_index')}|exports={len(exports)}"
    )
    expected_identity = (
        "asset=/Game/Bacchus/Gameplay/Input/IMC_Search|class=InputMappingContext"
        "|primary=2|exports=15"
    )
    checks.append({
        "id": "cooked_imc_search_identity", "kind": "cooked_asset",
        "expected": expected_identity, "actual": identity,
        "ok": identity == expected_identity,
        "note": "cooked IMC_Search asset identity and export count",
    })
    exports_norm = [
        {"index": e.get("export_index"), "name": e.get("name"),
         "class": e.get("class"), "properties": e.get("properties", [])}
        for e in exports
    ]
    exports_digest = hashlib.sha256(canonical_json(exports_norm).encode("utf-8")).hexdigest()
    checks.append({
        "id": "cooked_exports_digest", "kind": "cooked_asset",
        "expected": COOKED_EXPORTS_SHA256, "actual": exports_digest,
        "ok": exports_digest == COOKED_EXPORTS_SHA256,
        "note": "sha256 of canonical normalized 15 exports (index/name/class/properties)",
    })
    mappings = []
    imc_export = next((e for e in exports if e.get("name") == "IMC_Search"), None)
    if imc_export is not None:
        for prop in imc_export.get("properties", []):
            if prop.get("name") != "DefaultKeyMappings":
                continue
            items = prop.get("value", {}).get("Mappings", {}).get("items", [])
            for item in items:
                action_ref = item.get("Action", "")
                action_match = re.search(r"\.([^.'\"]+)'", action_ref)
                action = action_match.group(1) if action_match else action_ref
                mods = []
                for ref in item.get("Modifiers", {}).get("items", []):
                    m = re.search(r":([^']+)'", ref)
                    mods.append(m.group(1) if m else ref)
                mappings.append({
                    "action": action,
                    "key": item.get("Key", {}).get("KeyName"),
                    "modifiers": mods,
                    "triggers": item.get("Triggers", {}).get("count"),
                    "behavior": item.get("SettingBehavior"),
                })
    mappings_digest = hashlib.sha256(canonical_json(mappings).encode("utf-8")).hexdigest()
    checks.append({
        "id": "cooked_mappings_digest", "kind": "cooked_asset",
        "expected": COOKED_MAPPINGS_SHA256, "actual": mappings_digest,
        "ok": mappings_digest == COOKED_MAPPINGS_SHA256,
        "note": "sha256 of canonical 15 mapping entries (action/key/modifiers/triggers/behavior) in serialized order",
    })
    by_name = {e.get("name"): e for e in exports}
    ls0 = by_name.get("BCS_InputModifier_LookSettings_0", {}).get("properties", [])
    ls1 = by_name.get("BCS_InputModifier_LookSettings_1", {}).get("properties", [])
    ls_expected = {
        "BCS_InputModifier_LookSettings_0": [],
        "BCS_InputModifier_LookSettings_1": [{
            "name": "Device", "type": "EnumProperty",
            "value": "EBCS_LookInputDevice::Gamepad",
        }],
    }
    ls_actual = {
        "BCS_InputModifier_LookSettings_0": ls0,
        "BCS_InputModifier_LookSettings_1": ls1,
    }
    checks.append({
        "id": "cooked_looksettings_devices", "kind": "cooked_asset",
        "expected": canonical_json(ls_expected), "actual": canonical_json(ls_actual),
        "ok": ls_actual == ls_expected,
        "note": "LookSettings_0 has no props (Device Mouse default); LookSettings_1 serializes Device=Gamepad",
    })
    neg0 = by_name.get("InputModifierNegate_0", {}).get("properties", [])
    neg_expected = [
        {"name": "bX", "type": "BoolProperty", "value": False},
        {"name": "bZ", "type": "BoolProperty", "value": False},
    ]
    checks.append({
        "id": "cooked_negate0_flags", "kind": "cooked_asset",
        "expected": canonical_json(neg_expected), "actual": canonical_json(neg0),
        "ok": neg0 == neg_expected,
        "note": "Negate_0 serializes only bX=false and bZ=false; omitted bY stays CDO default true",
    })
    actual_empty = sorted(
        name for name, e in by_name.items()
        if name in COOKED_EXPECTED_MODIFIERS and not e.get("properties")
    )
    expected_empty = sorted(COOKED_EXPECTED_MODIFIERS)
    checks.append({
        "id": "cooked_remaining_modifiers_default", "kind": "cooked_asset",
        "expected": canonical_json(expected_empty), "actual": canonical_json(actual_empty),
        "ok": actual_empty == expected_empty,
        "note": "remaining 12 IMC_Search modifier exports serialize no properties (CDO defaults)",
    })
    return checks


def build_report(pe: PEImage, raw: bytes, root: Path) -> dict:
    checks: list[dict] = []

    exe_sha = hashlib.sha256(raw).hexdigest()
    exe_ok = len(raw) == EXE_SIZE and exe_sha == EXE_SHA256
    checks.append({
        "id": "exe_identity", "kind": "exe", "va": "0x0",
        "expected": f"{EXE_SIZE}:{EXE_SHA256}", "actual": f"{len(raw)}:{exe_sha}",
        "ok": exe_ok, "note": "original shipping exe size + sha256",
    })

    windows = []
    for cid, va, length, expected_sha, note in WINDOW_CHECKS:
        data = pe.read_va(va, length)
        actual_sha = hashlib.sha256(data).hexdigest()
        entry = {
            "id": cid, "kind": "window_hash", "va": hex(va), "length": length,
            "expected_sha256": expected_sha, "actual_sha256": actual_sha,
            "ok": actual_sha == expected_sha, "note": note,
        }
        checks.append(entry)
        windows.append({k: entry[k] for k in
                        ("id", "va", "length", "expected_sha256", "actual_sha256", "note")})

    for cid, va, expected_hex, note in BYTE_CHECKS:
        actual = pe.read_va(va, len(expected_hex) // 2).hex()
        checks.append({
            "id": cid, "kind": "bytes", "va": hex(va),
            "expected": expected_hex, "actual": actual,
            "ok": actual == expected_hex, "note": note,
        })

    for cid, call_va, target_va, note in REL32_CHECKS:
        raw5 = pe.read_va(call_va, 5)
        opcode = raw5[0]
        disp = struct.unpack_from("<i", raw5, 1)[0]
        actual_target = call_va + 5 + disp
        ok = opcode == 0xE8 and actual_target == target_va
        checks.append({
            "id": cid, "kind": "rel32", "va": hex(call_va),
            "expected": hex(target_va), "actual": hex(actual_target),
            "expected_opcode": "e8", "actual_opcode": f"{opcode:02x}",
            "ok": ok, "note": note,
        })

    for cid, va, length, expected_hex, note in CONSTANT_CHECKS:
        actual = pe.read_va(va, length).hex()
        checks.append({
            "id": cid, "kind": "constant", "va": hex(va), "length": length,
            "expected": expected_hex, "actual": actual,
            "ok": actual == expected_hex, "note": note,
        })

    for cid, va, expected_text, note in STRING_CHECKS:
        raw_txt = pe.read_va(va, len(expected_text) * 2)
        actual = raw_txt.decode("utf-16le", errors="replace").split("\0")[0]
        checks.append({
            "id": cid, "kind": "string", "va": hex(va),
            "expected": expected_text, "actual": actual,
            "ok": actual == expected_text, "note": note,
        })

    checks.extend(build_cooked_checks(root))

    model_vectors = []
    for vec in MODEL_VECTORS:
        state = normalize_look_state(vec.get("look_settings"))
        actual = run_chain_spec(vec["chain"], vec["raw"], state)
        ok, actual_bits = vector_matches(actual, vec["expected"])
        entry = {
            "id": f"model_{vec['id']}", "kind": "model_vector",
            "expected": vec["expected"], "actual": {
                "x": actual[0], "y": actual[1], "z": actual[2],
                "tag": int(actual[3]), "bits": actual_bits[:3],
            },
            "ok": ok, "note": vec["note"],
        }
        checks.append(entry)
        model_vectors.append({
            "id": vec["id"], "chain": vec["chain"], "raw": vec["raw"],
            "look_settings": vec.get("look_settings", {}),
            "configured_test_only": bool(vec.get("configured_test_only", False)),
            "expected": vec["expected"], "actual": entry["actual"],
            "ok": ok, "note": vec["note"],
        })

    for vec in MODEL_COMPONENT_SUMS:
        sx = 0.0
        sy = 0.0
        components_out = []
        for comp in vec["components"]:
            state = normalize_look_state(comp.get("look_settings"))
            got = run_chain_spec(comp["chain"], comp["raw"], state)
            sx += got[0]
            sy += got[1]
            components_out.append({"x": got[0], "y": got[1], "z": got[2], "tag": int(got[3])})
        expected = vec["expected"]
        actual_bits = [double_bits(sx), double_bits(sy)]
        expected_bits = [double_bits(expected["x"]), double_bits(expected["y"])]
        ok = (actual_bits == expected_bits
              and expected_bits == expected.get("bits", expected_bits))
        entry = {
            "id": f"model_{vec['id']}", "kind": "model_component_sum",
            "expected": expected, "actual": {"x": sx, "y": sy, "bits": actual_bits},
            "components": components_out, "ok": ok, "note": vec["note"],
        }
        checks.append(entry)
        model_vectors.append({
            "id": vec["id"], "components": vec["components"],
            "expected": expected, "actual": entry["actual"], "ok": ok,
            "note": vec["note"],
        })

    failed = [c["id"] for c in checks if not c["ok"]]
    passed = len(checks) - len(failed)
    doc = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "exe": {
            "size": len(raw),
            "sha256": exe_sha,
            "image_base": hex(pe.image_base),
            "label": "original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
        },
        "recovered_facts": RECOVERED_FACTS,
        "windows": windows,
        "model_vectors": model_vectors,
        "checks": checks,
        "result": {
            "pass": not failed,
            "checks_total": len(checks),
            "checks_passed": passed,
            "failed": failed,
            "by_kind": {
                kind: sum(1 for c in checks if c["kind"] == kind)
                for kind in sorted({c["kind"] for c in checks})
            },
        },
    }
    return doc


def dumps(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--root", default=str(REPO_ROOT), help="repo root")
    ap.add_argument("--emit", metavar="PATH", help="write deterministic probe JSON")
    ap.add_argument("--check", action="store_true", help="return nonzero if any check fails")
    ap.add_argument("--expect-json", metavar="PATH", help="compare generated JSON with saved file")
    ap.add_argument("--quiet", action="store_true", help="suppress success summary")
    ap.add_argument("--json", action="store_true", help="print full JSON")
    args = ap.parse_args(argv)

    path = Path(args.exe)
    if not path.is_file():
        print(f"[MISSING] original exe not found: {path}", file=sys.stderr)
        return 2
    raw = path.read_bytes()
    pe = PEImage(raw)
    root = Path(args.root).resolve()
    doc = build_report(pe, raw, root)
    text = dumps(doc)
    if args.emit:
        Path(args.emit).parent.mkdir(parents=True, exist_ok=True)
        Path(args.emit).write_text(text, encoding="utf-8", newline="\n")
    if args.expect_json:
        saved = Path(args.expect_json).read_text(encoding="utf-8")
        if saved != text:
            print(f"[FAIL] generated probe JSON differs from {args.expect_json}", file=sys.stderr)
            return 1
        print(f"[PASS] generated probe JSON matches {args.expect_json}")
    if args.json:
        print(text, end="")
    elif not args.quiet or doc["result"]["failed"]:
        r = doc["result"]
        print(f"exe size={doc['exe']['size']} sha256={doc['exe']['sha256']} image_base={doc['exe']['image_base']}")
        print(f"checks {r['checks_passed']}/{r['checks_total']} passed; failed={len(r['failed'])}")
        for cid in r["failed"][:20]:
            print(f"  FAIL {cid}")
    if args.check and not doc["result"]["pass"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
