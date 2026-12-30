#!/usr/bin/env python3
"""p07 helper (agent-27) deterministic verifier for U13 / B3 / U20.

Scope:
  U13  WB_MainGame_Board_Score count-up PlayRate algebra + native getters
       (BCS_MainGameRuleDataAsset::GetAlcoholUpdateEffectDuration, UMG
       UWidgetAnimation::GetEndTime / GetStartTime).
  B3   BCS_ChobiCommand_ShowGrowthScreenLeftOnly vtable/flow/retry-text
       resolution and event-script usages.
  U20  WB_GameOver_Gauge static Kismet flow / audio order audit (static only;
       live runtime audio order remains owned by the runtime-capture slice).

Stdlib only. Original executable bytes are read from C:\\dgps4-cache\\original
but are never copied or committed. If --skip-exe is given (or the executable is
missing) the PE checks are skipped and only repo-data checks + pure models run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

SCHEMA = "dgps4.p07_agent27_verify/1"
VECTORS_SCHEMA = "dgps4.p07_agent27_vectors/1"
PROBE_VERSION = "1.1.0"

DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EXPECTED_EXE_SIZE = 151393064
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_IMAGE_BASE = 0x140000000
STATE_PROBE_REF_SHA256 = "d6908c8d8b87a99ed33a0b785c214bdea15ae6f79874543a70da7cbfbe4132a2"
STATE_PROBE_REF_COMMAND = (
    r".\tools\gameplay\state_probe\bin\Release\net10.0\StateProbe.exe "
    r"--out %TEMP%\p07_a27_verify_assets.json --assets "
    r"\"Bacchus/Art/UI/MainGame/Board/WB_MainGame_Board_Score.uasset;"
    r"Bacchus/Art/UI/GameOver/WB_GameOver_Gauge.uasset;"
    r"Bacchus/Art/UI/GameOver/WB_GameOver.uasset\""
)

# ---------------------------------------------------------------------------
# Float32 / SSE-faithful model (U13)
# ---------------------------------------------------------------------------


def f32(x: float) -> float:
    """Round a Python double to IEEE-754 binary32 (round-to-nearest-even)."""
    if math.isnan(x):
        return math.nan
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)


def f32_bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", f32(x)))[0]


def i32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x >= 0x80000000 else x


def sse_minss(a: float, b: float) -> float:
    """Intel MINSS dst, src: NaN or equal -> src; dst < src -> dst else src."""
    if math.isnan(a) or math.isnan(b):
        return b
    return a if a < b else b


def sse_maxss(a: float, b: float) -> float:
    """Intel MAXSS dst, src: NaN or equal -> src; dst > src -> dst else src."""
    if math.isnan(a) or math.isnan(b):
        return b
    return a if a > b else b


def sse_divss(a: float, b: float) -> float:
    """Single-precision DIVSS including 0/0 -> NaN and x/0 -> +/-Inf."""
    if b == 0.0:
        if a == 0.0:
            return math.nan
        return math.copysign(math.inf, a)
    return f32(a / b)


def get_end_time(end_value: int = 30001, tick_num: int = 60000, tick_den: int = 1) -> float:
    """UMG UWidgetAnimation::GetEndTime, exec thunk VA 0x143d50e00.

    ms = [widget+0x68]; end = (int32)([ms+0x1c8] >> 32) == [ms+0x1cc];
    N = low32([ms+0x1d0]); D = high32([ms+0x1d0]);
    result = (float)((double)((int64)end * (int64)D) / (double)N).

    The shipping thunk uses ``movsxd`` + 64-bit ``imul`` for end*D, then
    ``cvtsi2sd`` / ``cvtdq2pd`` / ``divsd`` / ``cvtpd2ps``.  Keep the product
    in Python int (no 32-bit wrap) to mirror the 64-bit multiply.
    """
    num = int(i32(end_value)) * int(i32(tick_den))
    den = i32(tick_num)
    if den == 0:
        if num == 0:
            return math.nan
        return math.copysign(math.inf, num)
    return f32(float(num) / float(den))


def get_start_time(start_value: int = 0, tick_num: int = 60000, tick_den: int = 1) -> float:
    """UMG UWidgetAnimation::GetStartTime, exec thunk VA 0x143d51ce0.

    Identical to GetEndTime except the bound value is high32([ms+0x1c0]).
    """
    return get_end_time(start_value, tick_num, tick_den)


def alcohol_update_effect_duration(
    count: int,
    duration_min: float = 0.5,
    duration_max: float = 1.0,
    range_min: int = 1,
    range_max: int = 5,
) -> float:
    """BCS_MainGameRuleDataAsset::GetAlcoholUpdateEffectDuration impl 0x144de95d0.

    xmm0 = (float)(count - range_min) / (float)(range_max - range_min) [DIVSS]
    xmm0 = minss(xmm0, 1.0f)          ; NaN -> 1.0f (src)
    xmm0 = maxss(xmm0, 0.0f)          ; NaN -> 0.0f (src)
    xmm0 = xmm0 * (duration_max - duration_min) + duration_min [MULSS/ADDSS]

    Defaults from the native CDO: duration_min=0.5f, duration_max=1.0f,
    range_min=1 (+0x1fc), range_max=5 (+0x200). Therefore (0/0) rejects to
    1.0f via MINSS and yields duration_max (not NaN), and x/0 yields 1.0f for
    positive numerator, 0.0f for negative numerator.
    """
    dmin = f32(duration_min)
    dmax = f32(duration_max)
    num = i32(i32(count) - i32(range_min))
    den = i32(i32(range_max) - i32(range_min))
    q = sse_divss(f32(float(num)), f32(float(den)))
    x = sse_minss(q, f32(1.0))
    x = sse_maxss(x, f32(0.0))
    diff = f32(dmax - dmin)
    return f32(f32(x * diff) + dmin)


def count_up_play_rate(
    count_up_length: int,
    end_time_f32: float,
    duration_f32: float,
) -> dict:
    """WB_MainGame_Board_Score Kismet @747..@1588, then @2568 float cast.

    Taken only if (endTime > 0.0) AND (CountUpLength > 0) AND (duration > 0.0)
    (@826/@864/@1038 combined at @1076/@1114); otherwise CountUpPlayRate=1.0.
    Double algebra order: ((double)duration / (double)CountUpLength) /
    (double)endTime, then 1.0 / that; finally double->float for PlaybackSpeed.
    """
    end_f = f32(end_time_f32)
    dur_f = f32(duration_f32)
    computed = (end_f > 0.0) and (count_up_length > 0) and (dur_f > 0.0)
    if not computed:
        rate_d = 1.0
        rate_f = f32(1.0)
        branch = "fallback_1.0"
    else:
        a = dur_f / float(count_up_length)
        b = a / end_f
        rate_d = 1.0 / b
        rate_f = f32(rate_d)
        branch = "computed"
    per_step = (end_f / rate_f) if rate_f != 0.0 else None
    return {
        "branch": branch,
        "count_up_called": count_up_length > 0,
        "play_rate_double": rate_d,
        "playback_speed_float32": rate_f,
        "playback_speed_bits": f32_bits(rate_f),
        "per_step_seconds_at_playback_speed": per_step,
        "total_seconds_for_count_steps": (
            per_step * count_up_length if per_step is not None else None
        ),
    }


def resolve_retry_button_text(
    b_hide_retry_button: bool, override_text: str, fallback_text: str
) -> dict:
    """BCS_GrowthScreenWidget::ResolveRetryButtonText helper 0x144e65ec0.

    Read order:
      1. [widget+0x340] (bHideRetryButton) != 0 -> static empty FText 0x1488121d0
      2. FText [widget+0x330] empty (0x141205d30 checks string array count <= 1)
         -> fallback argument
      3. otherwise -> [widget+0x330] (RetryButtonTextOverride)
    """
    if b_hide_retry_button:
        return {
            "source": "static_empty_ftext",
            "text": "",
            "static_ftext_va": "0x1488121d0",
        }
    if override_text == "":
        return {"source": "fallback_argument", "text": fallback_text}
    return {"source": "override_widget_0x330", "text": override_text}


def build_b3_resolver_vectors() -> list:
    scenarios = [
        {
            "label": "ShowGrowthScreen (parent), non-empty command RetryText",
            "command_class": "BCS_ChobiCommand_ShowGrowthScreen",
            "b_hide_retry_button_after_command": False,
            "override_text_after_command": "SYS_05BTN_END_020",
            "fallback_text": "SYS_05BTN_TTL_000",
        },
        {
            "label": "ShowGrowthScreen (parent), empty command RetryText",
            "command_class": "BCS_ChobiCommand_ShowGrowthScreen",
            "b_hide_retry_button_after_command": False,
            "override_text_after_command": "",
            "fallback_text": "SYS_05BTN_TTL_000",
        },
        {
            "label": "ShowGrowthScreenLeftOnly, command RetryText ignored/overwritten",
            "command_class": "BCS_ChobiCommand_ShowGrowthScreenLeftOnly",
            "b_hide_retry_button_after_command": True,
            "override_text_after_command": "",
            "fallback_text": "SYS_05BTN_TTL_000",
        },
    ]
    out = []
    for s in scenarios:
        res = resolve_retry_button_text(
            s["b_hide_retry_button_after_command"],
            s["override_text_after_command"],
            s["fallback_text"],
        )
        out.append({**s, "resolved": res})
    return out


def build_u13_vectors() -> dict:
    end_time = get_end_time(30001, 60000, 1)
    start_time = get_start_time(0, 60000, 1)
    shipped = []
    for c in (0, 1, 2, 3, 4, 5, 6, 10, 35, 100):
        duration = alcohol_update_effect_duration(c)
        rate = count_up_play_rate(c, end_time, duration)
        shipped.append(
            {
                "count_up_length": c,
                "duration_float32": duration,
                "duration_bits": f32_bits(duration),
                **rate,
            }
        )
    edge = []
    cases = [
        ("0/0 range degenerate, count=5", 5, 0.5, 1.0, 5, 5),
        ("positive/0 range degenerate, count=6", 6, 0.5, 1.0, 5, 5),
        ("negative/0 range degenerate, count=4", 4, 0.5, 1.0, 5, 5),
        ("below range_min count=-7", -7, 0.5, 1.0, 1, 5),
        ("at range_min count=1", 1, 0.5, 1.0, 1, 5),
        ("at range_max count=5", 5, 0.5, 1.0, 1, 5),
        ("above range_max count=1000", 1000, 0.5, 1.0, 1, 5),
    ]
    for label, c, dmin, dmax, rmin, rmax in cases:
        edge.append(
            {
                "label": label,
                "count": c,
                "duration_min": dmin,
                "duration_max": dmax,
                "range_min": rmin,
                "range_max": rmax,
                "duration_float32": alcohol_update_effect_duration(
                    c, dmin, dmax, rmin, rmax
                ),
            }
        )
    fallback_cases = [
        {
            "label": "count_up_length=0",
            "count_up_length": 0,
            **count_up_play_rate(0, end_time, 1.0),
        },
        {
            "label": "count_up_length=-1 (not reachable from Abs except INT_MIN)",
            "count_up_length": -1,
            **count_up_play_rate(-1, end_time, 1.0),
        },
        {
            "label": "end_time=0",
            "count_up_length": 3,
            **count_up_play_rate(3, 0.0, 0.75),
        },
        {
            "label": "duration=0",
            "count_up_length": 3,
            **count_up_play_rate(3, end_time, 0.0),
        },
    ]
    return {
        "schema": VECTORS_SCHEMA,
        "task": "p07",
        "agent": 27,
        "scope": ["U13", "B3", "U20"],
        "exe": {
            "size": EXPECTED_EXE_SIZE,
            "sha256": EXPECTED_EXE_SHA256,
            "image_base": hex(EXPECTED_IMAGE_BASE),
        },
        "u13": {
            "get_end_time": {
                "formula": "float32((double)(end_value * tick_den) / (double)tick_num)",
                "animation": "Change_INST (display_label Change)",
                "playback_range_end_ticks": 30001,
                "tick_resolution": {"numerator": 60000, "denominator": 1},
                "display_rate": {"numerator": 20, "denominator": 1},
                "result_float32": end_time,
                "result_bits_hex": hex(f32_bits(end_time)),
                "result_decimal_repr": repr(end_time),
            },
            "get_start_time": {
                "playback_range_start_ticks": 0,
                "result_float32": start_time,
                "result_bits_hex": hex(f32_bits(start_time)),
            },
            "alcohol_update_effect_duration": {
                "formula": (
                    "lerp(duration_min, duration_max, "
                    "clamp((count - range_min) / (range_max - range_min), 0, 1)) "
                    "in binary32 with MINSS/MAXSS NaN->src semantics; "
                    "shipped defaults duration_min=0.5f, duration_max=1.0f, "
                    "range_min=1, range_max=5"
                ),
                "defaults": {
                    "duration_min_f32": 0.5,
                    "duration_max_f32": 1.0,
                    "range_min": 1,
                    "range_max": 5,
                },
            },
            "count_up_play_rate": {
                "formula": (
                    "1.0 / (((double)duration_float32 / (double)CountUpLength) "
                    "/ (double)endTime_float32) when endTime>0 and "
                    "CountUpLength>0 and duration>0, else 1.0; then "
                    "double->float32 for PlaybackSpeed"
                ),
                "equivalent": "CountUpLength * endTime / duration",
                "shipped_vectors": shipped,
                "fallback_vectors": fallback_cases,
                "sse_edge_vectors": edge,
            },
        },
        "b3": {
            "retry_button_text_resolver_vectors": build_b3_resolver_vectors(),
            "wb_gameover_choise": {
                "Text_Left_key": "SYS_05BTN_END_000",
                "Text_Right_fallback_key": "SYS_05BTN_TTL_000",
                "UseMoney_set": False,
                "bytecode_offset": 3095,
            },
        },
        "u20_static_order": {
            "status": "STATIC_ONLY_RUNTIME_PENDING",
            "normal_finish_tick_order": [
                "OnFinishUpdate multicast",
                "K2_ClearAndInvalidateTimerHandle",
                "StopManagedSEOfOwner(ProgressBar) [stops ExpGauge_Loop]",
                "PlayManagedSE(ExpGauge_Stop)",
            ],
            "normal_level_up_order": [
                "OnLevelUp multicast",
                "PlayAnimation(LevelUp, speed=0.5)",
                "PlayManagedSE(LevelUp)",
                "PlayManagedSE(LevelCountUp)",
            ],
            "skip_to_end_static_order_when_level_changed": [
                "SkipStartLevel = CurrentLevel",
                "CurrentXP = GetTotalXP()",
                "CurrentLevel = GetPlayerLevel()",
                "Update Next XP / Update Text",
                "if SkipStartLevel != CurrentLevel: OnLevelUp(SkipStartLevel, CurrentLevel)",
                "PlayAnimation(LevelUp, speed=0.5)",
                "PlayManagedSE(LevelUp)",
                "PlayManagedSE(LevelCountUp)",
                "(no ClearTimer, no StopManagedSEOfOwner, no OnFinishUpdate broadcast)",
                "next ~0.05s Update tick: finish branch -> OnFinishUpdate, ClearTimer, StopManagedSEOfOwner(ProgressBar), PlayManagedSE(ExpGauge_Stop)",
            ],
        },
    }


# ---------------------------------------------------------------------------
# PE reader (stdlib only)
# ---------------------------------------------------------------------------


class PEImage:
    def __init__(self, path: Path):
        self.path = path
        self.raw = path.read_bytes()
        self.size = len(self.raw)
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        if self.raw[:2] != b"MZ":
            raise ValueError("missing MZ header")
        pe_off = self._u32(0x3C)
        if self.raw[pe_off : pe_off + 4] != b"PE\0\0":
            raise ValueError("missing PE signature")
        self.machine = self._u16(pe_off + 4)
        self.number_of_sections = self._u16(pe_off + 6)
        self.timestamp = self._u32(pe_off + 8)
        opt_size = self._u16(pe_off + 20)
        opt = pe_off + 24
        self.magic = self._u16(opt)
        if self.magic != 0x20B:
            raise ValueError("expected PE32+ optional header")
        self.image_base = self._u64(opt + 0x18)
        self.size_of_image = self._u32(opt + 0x38)
        self.checksum = self._u32(opt + 0x40)
        sec_off = opt + opt_size
        self.sections = []
        for i in range(self.number_of_sections):
            off = sec_off + i * 40
            name = self.raw[off : off + 8].rstrip(b"\0").decode("ascii", "replace")
            vsize = self._u32(off + 8)
            va = self._u32(off + 12)
            rawsize = self._u32(off + 16)
            rawptr = self._u32(off + 20)
            self.sections.append(
                {
                    "name": name,
                    "va": self.image_base + va,
                    "raw": rawptr,
                    "raw_size": rawsize,
                    "virtual_size": vsize,
                }
            )

    def _u16(self, off: int) -> int:
        return struct.unpack_from("<H", self.raw, off)[0]

    def _u32(self, off: int) -> int:
        return struct.unpack_from("<I", self.raw, off)[0]

    def _u64(self, off: int) -> int:
        return struct.unpack_from("<Q", self.raw, off)[0]

    def va_to_off(self, va: int):
        for sec in self.sections:
            start = sec["va"]
            span = max(sec["raw_size"], sec["virtual_size"])
            if start <= va < start + span:
                off = sec["raw"] + (va - start)
                if 0 <= off < len(self.raw):
                    return off
        return None

    def read(self, va: int, n: int) -> bytes:
        off = self.va_to_off(va)
        if off is None:
            raise ValueError(f"VA {va:#x} is not mapped")
        return self.raw[off : off + n]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def cstr(self, va: int, maxlen: int = 160) -> str:
        b = self.read(va, maxlen)
        return b.split(b"\0", 1)[0].decode("ascii", "replace")


# ---------------------------------------------------------------------------
# Static anchor / descriptor specs
# ---------------------------------------------------------------------------

ANCHORS = [
    {
        "label": "BCS_MainGameRuleDataAsset::GetAlcoholUpdateEffectDuration impl",
        "va": 0x144DE95D0,
        "expected_hex": "448b81fc010000412bd08b8100020000f30f1099b8010000412bc0f30f1091bc010000660f6ec2f30f5cd30f5bc0660f6ec80f5bc9f30f5ec10f57c9f30f5d0524cdb301f30f5fc1f30f59c2f30f58c3c3",
        "note": "full 81-byte body: reads +0x1fc range_min, +0x200 range_max, +0x1b8/+0x1bc duration min/max; CVTDQ2PS, DIVSS, MINSS(1.0f), MAXSS(0.0f), MULSS, ADDSS; ret",
    },
    {
        "label": "GetAlcoholUpdateEffectDuration MINSS constant 1.0f",
        "va": 0x146926338,
        "expected_hex": "0000803f",
        "note": "RIP-relative operand of MINSS at 0x144de960c (0x144de9614 + 0x1b3cd24)",
    },
    {
        "label": "GetAlcoholUpdateEffectDuration exec thunk",
        "va": 0x144D1E290,
        "expected_hex": "48895c240848896c24184889742420574883ec2033ff498bf0897c2438488bda",
        "note": "UFunction record 0x147915170 q8 exec thunk",
    },
    {
        "label": "BCS_MainGameRuleDataAsset ctor",
        "va": 0x144DE7FF0,
        "expected_hex": "488bc4488958104889701848897820554154415541564157488da838fcffff48",
        "note": "CDO default immediates verified separately",
    },
    {
        "label": "MainGameRule ctor r14d=5 immediate",
        "va": 0x144DE810B,
        "expected_hex": "41be05000000",
        "note": "r14d=5 later stored to +0x200 and +0x204",
    },
    {
        "label": "MainGameRule ctor +0x1b8=0x3f000000 (0.5f)",
        "va": 0x144DE822C,
        "expected_hex": "c787b80100000000003f",
        "note": "AlcoholUpdateEffectDuration min = 0.5f",
    },
    {
        "label": "MainGameRule ctor +0x1bc=0x3f800000 (1.0f)",
        "va": 0x144DE8236,
        "expected_hex": "c787bc0100000000803f",
        "note": "AlcoholUpdateEffectDuration max = 1.0f",
    },
    {
        "label": "MainGameRule ctor +0x200=r14d",
        "va": 0x144DE8278,
        "expected_hex": "4489b700020000",
        "note": "range_max at +0x200 = 5",
    },
    {
        "label": "MainGameRule ctor ebx=1 immediate",
        "va": 0x144DE828D,
        "expected_hex": "bb01000000",
        "note": "ebx=1 later stored to +0x1fc",
    },
    {
        "label": "MainGameRule ctor +0x1fc=ebx",
        "va": 0x144DE82AB,
        "expected_hex": "899ffc010000",
        "note": "range_min at +0x1fc = 1",
    },
    {
        "label": "UMG GetEndTime exec thunk",
        "va": 0x143D50E00,
        "expected_hex": "488b42204533c94885c0c744240c000000000f57d24d8bd0410f95c14c03c84c894a20488b41684c8b80d0010000488b88c8010000498bd048c1e920894c2408488b44240848c1ea204889442408f30f1044240c0f5ac04863c24863c9480fafc8660f6ecaf30fe6c9f20f59c8f2480f2ad1f20f58d166410f6ec8f30fe6c9f20f5ed1660f5ac2f3410f1102c3",
        "note": "full 141-byte thunk: ms=[widget+0x68]; end=(int32)([ms+0x1c8]>>32); N=low32([ms+0x1d0]); D=high32([ms+0x1d0]); movsxd/imul end*D; cvtsi2sd/addsd/cvtdq2pd/divsd/cvtpd2ps -> float32",
    },
    {
        "label": "UMG GetStartTime exec thunk",
        "va": 0x143D51CE0,
        "expected_hex": "488b42204533c94885c0c744240c000000000f57d24d8bd0410f95c14c03c84c894a20488b41684c8b80d0010000488b88c0010000498bd048c1e920894c2408488b44240848c1ea204889442408f30f1044240c0f5ac04863c24863c9480fafc8660f6ecaf30fe6c9f20f59c8f2480f2ad1f20f58d166410f6ec8f30fe6c9f20f5ed1660f5ac2f3410f1102c3",
        "note": "full 141-byte thunk identical to GetEndTime but reads [ms+0x1c0] high32 (PlaybackRange start)",
    },
    {
        "label": "BCS_ChobiCommand_ShowGrowthScreen ctor",
        "va": 0x144D86E30,
        "expected_hex": "40534883ec20488bd9e8f2f4fcff488d054334b002488d8b98000000488903e8",
        "note": "vtable 0x14788a288; constructs FText at +0x98",
    },
    {
        "label": "BCS_ChobiCommand_ShowGrowthScreenLeftOnly ctor",
        "va": 0x144D87290,
        "expected_hex": "40534883ec20488bd9e892fbffff488d052333b002488903488bc34883c4205b",
        "note": "vtable 0x14788a5c8; calls parent ctor 0x144d86e30",
    },
    {
        "label": "BCS_ChobiCommand_ShowGrowthScreen exec",
        "va": 0x144D86F30,
        "expected_hex": "405355574883ec70488bd933ede85effffff33c94088abb1000000e84072f6ff",
        "note": "prologue; resolves WB_GameOver widget and checks BCS_GrowthScreenWidget class",
    },
    {
        "label": "ShowGrowthScreen exec flag writes and vfunc call site",
        "va": 0x144D870EB,
        "expected_hex": "33d24889bba8000000488bcfe854ee0d00488d9398000000488bcfe855ee0d00488b03488bd7488bcbff90e80200000f",
        "note": "ActiveWidget(+0xa8)=widget; 0x144e65f50(widget,0) -> bLevelUpOnly=0; 0x144e65f60(widget,&this+0x98) -> RetryButtonTextOverride=RetryText; call [vtable+0x2e8]",
    },
    {
        "label": "ShowGrowthScreen vfunc slot +0x2e8 (parent, no-op)",
        "va": 0x144479830,
        "expected_hex": "c20000cc",
        "note": "ret 0; parent vtable 0x14788a288+0x2e8",
    },
    {
        "label": "ShowGrowthScreenLeftOnly vfunc slot +0x2e8",
        "va": 0x144D872C0,
        "expected_hex": "40534883ec20488bdae8b28b47fc488bd0488bcbe887ec0d00c68340030000014883c4205bc3",
        "note": "assigns empty FText into widget+0x330 then sets byte widget+0x340=1",
    },
    {
        "label": "FText assign helper (widget+0x330 / +0x338)",
        "va": 0x144E65F60,
        "expected_hex": "48895c24104889742418574883ec20488bd9488bfa488b0a488bb33003000048",
        "note": "called by ShowGrowthScreen parent with command RetryText, then overwritten by LeftOnly vfunc",
    },
    {
        "label": "IsLevelUpOnly setter helper (widget+0x328)",
        "va": 0x144E65F50,
        "expected_hex": "889128030000c3cc",
        "note": "ShowGrowthScreen exec passes dl=0",
    },
    {
        "label": "BCS_GrowthScreenWidget::IsLevelUpOnly exec thunk",
        "va": 0x144D23AA0,
        "expected_hex": "488b42204533c94885c0410f95c14c03c84c894a20",
        "note": "reads byte [rcx+0x328]",
    },
    {
        "label": "RetryButtonText resolver helper",
        "va": 0x144E65EC0,
        "expected_hex": "48895c24084889742410574883ec2080b94003000000498bf0488bda7422e89d9f39fc48c70300000000488bf8488b0848890b4885c97435488b11ff5208eb2d488db930030000488bcfe821fe39fc84c048c70300000000480f45fe488b0f48890b4885c97406488b01ff50088b4708488b742438894308488bc3488b5c24304883c4205fc3",
        "note": "full 134-byte helper: cmp byte [widget+0x340],0 -> jne static empty FText (0x1411ffe80); else 0x141205d30([widget+0x330]) empty -> cmovne fallback; copies FText + flags",
    },
    {
        "label": "BCS_GrowthScreenWidget::ResolveRetryButtonText exec thunk",
        "va": 0x144D274E0,
        "expected_hex": "48895c240848896c24184889742420574883ec40488be9498bf0488d4c242048",
        "note": "only caller of 0x144e65ec0 (at 0x144d27570), copies FText to output",
    },
    {
        "label": "FText empty check",
        "va": 0x141205D30,
        "expected_hex": "40534883ec20488bd9e8a2730000488b0b488b01ff5028837808010f9ec04883c4205b",
        "note": "returns true when string array count <= 1",
    },
    {
        "label": "TLS-guarded function-local static empty FText getter",
        "va": 0x1411FFE80,
        "expected_hex": "4883ec288b0d6634970765488b042558000000ba2c130000488b04c88b040239",
        "note": "returns &static FText at 0x1488121d0 (310 callers; FTextData vtable 0x146942860)",
    },
    {
        "label": "BCS_GrowthScreenWidget::SetupChallengeGameOver exec thunk",
        "va": 0x144D29D10,
        "expected_hex": "40534883ec20488b42204533c94885c0498bd8410f95c14c03c84c894a20e89d",
        "note": "calls helper 0x144e65fd0 which sets widget byte +0x341 (separate flag, not bHideRetryButton)",
    },
    {
        "label": "BCS_GrowthScreenWidget::GetRetryOpenLevelOptions exec thunk",
        "va": 0x144D208E0,
        "expected_hex": "48895c2408574883ec304c8b4a2033c04d85c9498bf80f95c04903c148894220",
        "note": "WB_GameOver On Retry passes returned options to OpenLevelBySoftObjectPtr",
    },
    {
        "label": "BCS_GrowthScreenWidget::NotifyGrowthFinished exec thunk",
        "va": 0x144D24C40,
        "expected_hex": "488b42204533c04885c0410f95c04c03c04c894220e926121400cccccccccccc",
        "note": "called by WB_GameOver when IsLevelUpOnly() true after OnFinishUpdate delay",
    },
    {
        "label": "BCS_ChobiCommand_ShowGrowthScreen ctor thunk",
        "va": 0x144CE18D0,
        "expected_hex": "488b094885c90f8554550a00",
        "note": "mov rcx,[rcx]; test rcx,rcx; jne 0x144d86e30 (parent ctor)",
    },
    {
        "label": "BCS_ChobiCommand_ShowGrowthScreenLeftOnly ctor thunk",
        "va": 0x144CE18E0,
        "expected_hex": "488b094885c90f85a4590a00",
        "note": "mov rcx,[rcx]; test rcx,rcx; jne 0x144d87290 (LeftOnly ctor)",
    },
    {
        "label": "BCS_ChobiCommand_ShowGrowthScreen registration wrapper",
        "va": 0x144CE1200,
        "expected_hex": "4c8bdc4883ec7884c90f85a3000000488b05faafe1034885c00f85b900000048",
        "note": "class registration call at slot 0x148afc210; record 0x147889dd8",
    },
    {
        "label": "BCS_ChobiCommand_ShowGrowthScreenLeftOnly registration wrapper",
        "va": 0x144CE17A0,
        "expected_hex": "4c8bdc4883ec7884c90f85a3000000488b055aa1e1034885c00f85b900000048",
        "note": "class registration call at slot 0x148afb910; record 0x147882330",
    },
    {
        "label": "BCS_MainGameRuleDataAsset registration wrapper",
        "va": 0x144D040B0,
        "expected_hex": "4c8bdc4883ec7884c90f85a700000048",
        "note": "class registration call at slot 0x148afded8; record 0x1478e99c8",
    },
]

REGISTRATION_RECORDS = [
    {
        "label": "BCS_ChobiCommand_ShowGrowthScreen registration record",
        "record_va": 0x147889DD8,
        "expected_q0_wrapper": 0x144CE1200,
        "expected_q1_name_ptr": 0x147889E00,
        "expected_name": "UBCS_ChobiCommand_ShowGrowthScreen",
        "expected_q2_slot": 0x148AFC210,
    },
    {
        "label": "BCS_ChobiCommand_ShowGrowthScreenLeftOnly registration record",
        "record_va": 0x147882330,
        "expected_q0_wrapper": 0x144CE17A0,
        "expected_q1_name_ptr": 0x147882350,
        "expected_name": "UBCS_ChobiCommand_ShowGrowthScreenLeftOnly",
        "expected_q2_slot": 0x148AFB910,
    },
    {
        "label": "BCS_MainGameRuleDataAsset registration record",
        "record_va": 0x1478E99C8,
        "expected_q0_wrapper": 0x144D040B0,
        "expected_q1_name_ptr": 0x1478E9A40,
        "expected_name": "UBCS_MainGameRuleDataAsset",
        "expected_q2_slot": 0x148AFDED8,
    },
]

UFUNCTION_RECORDS = [
    {
        "label": "BCS_MainGameRuleDataAsset::GetAlcoholUpdateEffectDuration UFunction record",
        "record_va": 0x147915170,
        "expected_name_ptr": 0x1478E5500,
        "expected_name": "GetAlcoholUpdateEffectDuration",
        "expected_exec_thunk": 0x144D1E290,
    },
]

UFUNCTION_TABLE_ENTRIES = [
    {
        "label": "UWidgetAnimation::GetEndTime",
        "slot_va": 0x14737C520,
        "expected_name_ptr": 0x14736A498,
        "expected_name": "GetEndTime",
        "expected_thunk": 0x143D50E00,
    },
    {
        "label": "UWidgetAnimation::GetStartTime",
        "slot_va": 0x14737C530,
        "expected_name_ptr": 0x14736A6E8,
        "expected_name": "GetStartTime",
        "expected_thunk": 0x143D51CE0,
    },
]

PROPERTY_BLOCKS = [
    {
        "label": "BCS_MainGameRuleDataAsset.AlcoholUpdateEffectDuration",
        "block_va": 0x1478E68D0,
        "name_va": 0x1478E83C8,
        "expected_name": "AlcoholUpdateEffectDuration",
        "expected_q30": 0x1B80001,
        "expected_offset": 0x1B8,
        "kind": "offset",
    },
    {
        "label": "BCS_MainGameRuleDataAsset.AlcoholUpdateEffectChangeAmountRange",
        "block_va": 0x1478E6C70,
        "name_va": 0x1478E8568,
        "expected_name": "AlcoholUpdateEffectChangeAmountRange",
        "expected_q30": 0x1FC0001,
        "expected_offset": 0x1FC,
        "kind": "offset",
    },
    {
        "label": "UMG MovieScene.PlaybackRange",
        "block_va": 0x1473EAC50,
        "name_va": 0x1473EB0D8,
        "expected_name": "PlaybackRange",
        "expected_q30": 0x1C00001,
        "expected_offset": 0x1C0,
        "kind": "offset",
        "note": "lower bound value at ms+0x1c4, upper bound at ms+0x1cc (layout JSON: 0 / 30001)",
    },
    {
        "label": "UMG MovieScene.TickResolution",
        "block_va": 0x1473EAC90,
        "name_va": 0x1473CC918,
        "expected_name": "TickResolution",
        "expected_q30": 0x1D00001,
        "expected_offset": 0x1D0,
        "kind": "offset",
        "note": "low32=numerator(60000), high32=denominator(1); GetEndTime reads both halves",
    },
    {
        "label": "UMG MovieScene.DisplayRate",
        "block_va": 0x1473EACD0,
        "name_va": 0x1473EB0E8,
        "expected_name": "DisplayRate",
        "expected_q30": 0x1D80001,
        "expected_offset": 0x1D8,
        "kind": "offset",
    },
    {
        "label": "BCS_GrowthScreenWidget.RetryButtonTextOverride",
        "block_va": 0x1478DC330,
        "name_va": 0x1478DCBA8,
        "expected_name": "RetryButtonTextOverride",
        "expected_q30": 0x3300001,
        "expected_offset": 0x330,
        "kind": "offset",
    },
    {
        "label": "BCS_GrowthScreenWidget.bLevelUpOnly",
        "block_va": 0x1478DC2B0,
        "name_va": 0x1478DCB70,
        "expected_name": "bLevelUpOnly",
        "expected_q30": 0x3B000010001,
        "expected_offset": None,
        "kind": "bool_undecoded",
    },
    {
        "label": "BCS_GrowthScreenWidget.bHideRetryButton",
        "block_va": 0x1478DC3B0,
        "name_va": 0x1478DCC60,
        "expected_name": "bHideRetryButton",
        "expected_q30": 0x3B000010001,
        "expected_offset": None,
        "kind": "bool_undecoded",
    },
]

VTABLE_SPEC = {
    "parent_vtable_va": 0x14788A288,
    "left_vtable_va": 0x14788A5C8,
    "slot_offset": 0x2E8,
    "expected_parent_slot": 0x144479830,
    "expected_left_slot": 0x144D872C0,
    "compare_qwords_below": 0x2E8 // 8,
}

LAYOUT_REL = "analysis/ui/layouts/widgets/Bacchus/Art/UI/MainGame/Board/WB_MainGame_Board_Score.json"
SCORING_REL = "analysis/gameplay/scoring.json"
SCHEMA_REL = "analysis/gameplay/event_command_schema.json"
SCRIPTS_REL = "analysis/gameplay/event_scripts_decoded.json"

EXPECTED_BOARD_ANIMATIONS = {
    "Change_INST": {
        "display_label": "Change",
        "playback_range": {
            "start_frame": 0,
            "end_frame": 30001,
            "start_bound": "Inclusive",
            "end_bound": "Exclusive",
        },
        "display_rate": {"numerator": 20, "denominator": 1},
        "tick_resolution": {"numerator": 60000, "denominator": 1},
        "tracks": [
            ("TextBlock_Score", "RenderOpacity", "MovieSceneFloatTrack"),
            ("TextBlock_Score", "RenderTransform", "MovieScene2DTransformTrack"),
        ],
    },
    "Change_OLD_INST": {
        "display_label": "Change_OLD",
        "playback_range": {
            "start_frame": 0,
            "end_frame": 30001,
            "start_bound": "Inclusive",
            "end_bound": "Exclusive",
        },
        "display_rate": {"numerator": 20, "denominator": 1},
        "tick_resolution": {"numerator": 60000, "denominator": 1},
        "tracks": [("TextBlock_Score", "RenderOpacity", "MovieSceneFloatTrack")],
    },
}

EXPECTED_SHOW_GROWTH_SCREEN = {
    "/Game/Bacchus/EventScript/Event/EVENT_100/CS_EVENT_100_00",
    "/Game/Bacchus/EventScript/Event/EVENT_END02/CS_EVENT_END02_00",
    "/Game/Bacchus/EventScript/Event/EVENT_END03/CS_EVENT_END03_00",
    "/Game/Bacchus/EventScript/Event/EVENT_END05/CS_EVENT_END05_00",
    "/Game/Bacchus/EventScript/Event/EVENT_END06/CS_EVENT_END06_00",
    "/Game/Bacchus/EventScript/Event/EVENT_END07/CS_EVENT_END07_01",
    "/Game/Bacchus/EventScript/Event/EVENT_END08/CS_EVENT_END08_00",
    "/Game/Bacchus/EventScript/Event/EVENT_END09/CS_EVENT_END09_00",
}
EXPECTED_SHOW_GROWTH_SCREEN_LEFT_ONLY = {
    "/Game/Bacchus/EventScript/Event/EVENT_CHALLENGE_100/CS_EVENT_CHALLENGE_100_00",
    "/Game/Bacchus/EventScript/Event/EVENT_END10/CS_EVENT_END10_00",
}


def file_meta(repo: Path, rel: str) -> dict:
    path = repo / rel
    data = path.read_bytes()
    return {
        "path": rel,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


# ---------------------------------------------------------------------------
# Repo artifact checks (work without the original executable)
# ---------------------------------------------------------------------------


def verify_repo_artifacts(repo: Path, failures: list) -> dict:
    out = {"sources": {}, "layouts": {}, "scoring": {}, "event_scripts": {}}
    board_path = repo / LAYOUT_REL
    board = json.loads(board_path.read_text(encoding="utf-8"))
    out["sources"]["board_layout"] = file_meta(repo, LAYOUT_REL)
    anims = {}
    for anim in board.get("animations", []):
        name = anim.get("name")
        if name not in EXPECTED_BOARD_ANIMATIONS:
            continue
        tick_res = set()
        tracks = []
        for binding in anim.get("bindings", []):
            widget = binding.get("widget_name")
            for tr in binding.get("tracks", []):
                tracks.append(
                    (
                        widget,
                        (tr.get("property_binding") or {}).get("property_name"),
                        tr.get("class"),
                    )
                )
                for sec in tr.get("sections", []):
                    for curves in (sec.get("channels") or {}).values():
                        for curve in curves:
                            tr_val = curve.get("tick_resolution")
                            if tr_val:
                                tick_res.add(
                                    (tr_val.get("numerator"), tr_val.get("denominator"))
                                )
        got = {
            "display_label": anim.get("display_label"),
            "playback_range": anim.get("playback_range"),
            "display_rate": anim.get("display_rate"),
            "tick_resolution": (
                {"numerator": next(iter(tick_res))[0], "denominator": next(iter(tick_res))[1]}
                if len(tick_res) == 1
                else None
            ),
            "tracks": tracks,
        }
        anims[name] = got
        exp = EXPECTED_BOARD_ANIMATIONS[name]
        for key in ("display_label", "playback_range", "display_rate", "tick_resolution"):
            if got[key] != exp[key]:
                failures.append(
                    f"layout {name}.{key}: got {got[key]!r}, expected {exp[key]!r}"
                )
        if sorted(got["tracks"]) != sorted(exp["tracks"]):
            failures.append(
                f"layout {name}.tracks: got {got['tracks']!r}, expected {exp['tracks']!r}"
            )
    if set(anims) != set(EXPECTED_BOARD_ANIMATIONS):
        failures.append(
            f"layout animations: got {sorted(anims)}, expected {sorted(EXPECTED_BOARD_ANIMATIONS)}"
        )
    out["layouts"]["WB_MainGame_Board_Score"] = anims

    scoring_path = repo / SCORING_REL
    scoring = json.loads(scoring_path.read_text(encoding="utf-8"))
    out["sources"]["scoring_json"] = file_meta(repo, SCORING_REL)
    unserialized = scoring.get("confirmed", {}).get("rule_data_asset", {}).get(
        "unserialized_unknown", []
    )
    groups = scoring.get("confirmed", {}).get("rule_data_asset", {}).get(
        "relevant_unserialized_groups", {}
    )
    for prop in (
        "AlcoholUpdateEffectDuration",
        "AlcoholUpdateEffectChangeAmountRange",
    ):
        if prop not in unserialized:
            failures.append(f"scoring.json missing unserialized property {prop}")
    fam_group = groups.get("fam_rule_gauge", [])
    expected_group = [
        "FamRuleGaugeMax",
        "AlcoholUpdateEffectDuration",
        "AlcoholUpdateEffectChangeAmountRange",
    ]
    if fam_group != expected_group:
        failures.append(
            f"scoring.json fam_rule_gauge group {fam_group!r} != {expected_group!r}"
        )
    out["scoring"] = {
        "unserialized_property_count": len(unserialized),
        "both_duration_properties_unserialized": all(
            p in unserialized
            for p in ("AlcoholUpdateEffectDuration", "AlcoholUpdateEffectChangeAmountRange")
        ),
        "fam_rule_gauge_group": fam_group,
        "note": "shipped DA_MainGameRule serializes neither duration property; native CDO defaults apply",
    }

    schema_path = repo / SCHEMA_REL
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    out["sources"]["event_command_schema"] = file_meta(repo, SCHEMA_REL)
    classes = schema.get("classes", {})
    parent = classes.get("BCS_ChobiCommand_ShowGrowthScreen", {})
    left = classes.get("BCS_ChobiCommand_ShowGrowthScreenLeftOnly", {})
    exp_schema = {
        "parent_super_type": "BCS_ChobiCommand",
        "parent_own_property_count": 2,
        "parent_total_property_count": 5,
        "left_super_type": "BCS_ChobiCommand_ShowGrowthScreen",
        "left_own_property_count": 0,
        "left_total_property_count": 5,
    }
    got_schema = {
        "parent_super_type": parent.get("super_type"),
        "parent_own_property_count": parent.get("own_property_count"),
        "parent_total_property_count": parent.get("total_property_count"),
        "left_super_type": left.get("super_type"),
        "left_own_property_count": left.get("own_property_count"),
        "left_total_property_count": left.get("total_property_count"),
    }
    for key, exp_val in exp_schema.items():
        if got_schema[key] != exp_val:
            failures.append(f"event schema {key}: got {got_schema[key]!r}, expected {exp_val!r}")
    left_props = [p.get("name") for p in left.get("properties", [])]
    if left_props != [
        "RetryText",
        "ActiveWidget",
        "RequiredContextClass",
        "ActiveInstance",
        "TimerWorld",
    ]:
        failures.append(f"LeftOnly properties unexpected: {left_props!r}")
    out["event_scripts"]["schema_classes"] = {
        **got_schema,
        "left_properties": left_props,
    }

    scripts_path = repo / SCRIPTS_REL
    scripts = json.loads(scripts_path.read_text(encoding="utf-8"))
    out["sources"]["event_scripts_decoded"] = file_meta(repo, SCRIPTS_REL)
    usages = []
    for asset in scripts.get("assets", []):
        for exp in asset.get("exports", []):
            cls = exp.get("class_name") or ""
            if "ShowGrowthScreen" not in cls:
                continue
            props = {p.get("name"): p.get("value") for p in exp.get("properties", [])}
            retry = props.get("RetryText")
            key = retry.get("key") if isinstance(retry, dict) else None
            usages.append(
                {
                    "asset_path": asset.get("asset_path"),
                    "export_index": exp.get("export_index"),
                    "class_name": cls,
                    "top_level_order": exp.get("top_level_order"),
                    "retry_text_key": key,
                    "retry_text_table": retry.get("table_id") if isinstance(retry, dict) else None,
                }
            )
    parent_usages = [u for u in usages if u["class_name"] == "BCS_ChobiCommand_ShowGrowthScreen"]
    left_usages = [
        u for u in usages if u["class_name"] == "BCS_ChobiCommand_ShowGrowthScreenLeftOnly"
    ]
    if {u["asset_path"] for u in parent_usages} != EXPECTED_SHOW_GROWTH_SCREEN:
        failures.append(
            f"ShowGrowthScreen usage set unexpected: {sorted(u['asset_path'] for u in parent_usages)}"
        )
    if {u["asset_path"] for u in left_usages} != EXPECTED_SHOW_GROWTH_SCREEN_LEFT_ONLY:
        failures.append(
            f"ShowGrowthScreenLeftOnly usage set unexpected: {sorted(u['asset_path'] for u in left_usages)}"
        )
    for u in parent_usages:
        if u["retry_text_key"] != "SYS_05BTN_END_020":
            failures.append(f"ShowGrowthScreen retry key unexpected: {u}")
        if u["retry_text_table"] != "DA_LocalizeTextData_UI":
            failures.append(f"ShowGrowthScreen retry table unexpected: {u}")
    for u in left_usages:
        if u["retry_text_key"] is not None:
            failures.append(f"LeftOnly unexpectedly serialized RetryText: {u}")
    out["event_scripts"]["usages"] = usages
    out["event_scripts"]["parent_count"] = len(parent_usages)
    out["event_scripts"]["left_only_count"] = len(left_usages)
    return out


# ---------------------------------------------------------------------------
# PE checks (require original exe)
# ---------------------------------------------------------------------------


def verify_exe(pe: PEImage, failures: list) -> dict:
    exe = {
        "path": str(pe.path),
        "size": pe.size,
        "sha256": pe.sha256,
        "image_base": hex(pe.image_base),
        "machine": hex(pe.machine),
        "timestamp": pe.timestamp,
        "number_of_sections": pe.number_of_sections,
        "size_of_image": pe.size_of_image,
        "checksum": hex(pe.checksum),
        "sections": pe.sections,
    }
    if pe.size != EXPECTED_EXE_SIZE:
        failures.append(f"exe size {pe.size} != {EXPECTED_EXE_SIZE}")
    if pe.sha256 != EXPECTED_EXE_SHA256:
        failures.append(f"exe sha256 {pe.sha256} != {EXPECTED_EXE_SHA256}")
    if pe.image_base != EXPECTED_IMAGE_BASE:
        failures.append(f"exe image_base {pe.image_base:#x} != {EXPECTED_IMAGE_BASE:#x}")

    anchors = []
    for spec in ANCHORS:
        data = pe.read(spec["va"], len(bytes.fromhex(spec["expected_hex"])))
        ok = data.hex() == spec["expected_hex"]
        if not ok:
            failures.append(
                f"anchor {spec['label']} @ {spec['va']:#x}: bytes {data.hex()} != {spec['expected_hex']}"
            )
        window = pe.read(spec["va"], max(len(data), 32))
        anchors.append(
            {
                "label": spec["label"],
                "va": hex(spec["va"]),
                "expected_prefix_hex": spec["expected_hex"],
                "observed_prefix_hex": data.hex(),
                "window32_sha256": hashlib.sha256(window).hexdigest(),
                "note": spec["note"],
                "ok": ok,
            }
        )

    blocks = []
    for spec in PROPERTY_BLOCKS:
        name = pe.cstr(spec["name_va"])
        q30 = pe.u64(spec["block_va"] + 0x30)
        decoded = ((q30 >> 16) & 0xFFFF) if spec["kind"] == "offset" else None
        ok = name == spec["expected_name"] and q30 == spec["expected_q30"]
        if spec["kind"] == "offset" and decoded != spec["expected_offset"]:
            ok = False
        if not ok:
            failures.append(
                f"property block {spec['label']}: name={name!r} q30={q30:#x} decoded={decoded} "
                f"expected name={spec['expected_name']!r} q30={spec['expected_q30']:#x} off={spec['expected_offset']}"
            )
        blocks.append(
            {
                "label": spec["label"],
                "block_va": hex(spec["block_va"]),
                "name_va": hex(spec["name_va"]),
                "name": name,
                "q30_hex": hex(q30),
                "decoded_offset": (hex(decoded) if decoded is not None else None),
                "kind": spec["kind"],
                "note": spec.get("note"),
                "ok": ok,
            }
        )

    parent_slot = pe.u64(VTABLE_SPEC["parent_vtable_va"] + VTABLE_SPEC["slot_offset"])
    left_slot = pe.u64(VTABLE_SPEC["left_vtable_va"] + VTABLE_SPEC["slot_offset"])
    differing_below = []
    for idx in range(VTABLE_SPEC["compare_qwords_below"]):
        off = idx * 8
        a = pe.u64(VTABLE_SPEC["parent_vtable_va"] + off)
        b = pe.u64(VTABLE_SPEC["left_vtable_va"] + off)
        if a != b:
            differing_below.append(hex(off))
    vtable_ok = (
        parent_slot == VTABLE_SPEC["expected_parent_slot"]
        and left_slot == VTABLE_SPEC["expected_left_slot"]
        and not differing_below
    )
    if not vtable_ok:
        failures.append(
            f"vtable diff failed: parent+0x2e8={parent_slot:#x} left+0x2e8={left_slot:#x} "
            f"differing_below={differing_below}"
        )

    # c7 87 <disp32> <imm32>: 2-byte opcode/modrm + 4-byte disp -> immediate at +6.
    records = []
    for spec in REGISTRATION_RECORDS:
        q0 = pe.u64(spec["record_va"])
        q1 = pe.u64(spec["record_va"] + 8)
        q2 = pe.u64(spec["record_va"] + 0x10)
        name_ok = True
        try:
            wname = pe.read(q1, 160).decode("utf-16-le", "replace").split("\0", 1)[0]
        except Exception:
            wname = ""
            name_ok = False
        ok = (
            q0 == spec["expected_q0_wrapper"]
            and q1 == spec["expected_q1_name_ptr"]
            and q2 == spec["expected_q2_slot"]
            and name_ok
            and wname == spec["expected_name"]
        )
        if not ok:
            failures.append(
                f"registration record {spec['label']}: q0={q0:#x} q1={q1:#x} q2={q2:#x} name={wname!r}"
            )
        records.append(
            {
                "label": spec["label"],
                "record_va": hex(spec["record_va"]),
                "q0_wrapper_va": hex(q0),
                "q1_name_ptr": hex(q1),
                "q1_name_utf16": wname,
                "q2_slot_va": hex(q2),
                "ok": ok,
            }
        )

    ufunctions = []
    for spec in UFUNCTION_RECORDS:
        name_ptr = pe.u64(spec["record_va"])
        thunk = pe.u64(spec["record_va"] + 8)
        name = pe.cstr(name_ptr) if name_ptr else ""
        ok = (
            name_ptr == spec["expected_name_ptr"]
            and name == spec["expected_name"]
            and thunk == spec["expected_exec_thunk"]
        )
        if not ok:
            failures.append(
                f"UFunction record {spec['label']}: name_ptr={name_ptr:#x} name={name!r} "
                f"thunk={thunk:#x}"
            )
        ufunctions.append(
            {
                "label": spec["label"],
                "record_va": hex(spec["record_va"]),
                "name_ptr": hex(name_ptr),
                "name": name,
                "exec_thunk_va": hex(thunk),
                "ok": ok,
            }
        )

    ufunction_tables = []
    for spec in UFUNCTION_TABLE_ENTRIES:
        name_ptr = pe.u64(spec["slot_va"])
        thunk = pe.u64(spec["slot_va"] + 8)
        name = pe.cstr(name_ptr) if name_ptr else ""
        ok = (
            name_ptr == spec["expected_name_ptr"]
            and name == spec["expected_name"]
            and thunk == spec["expected_thunk"]
        )
        if not ok:
            failures.append(
                f"UFunction table {spec['label']}: slot={spec['slot_va']:#x} "
                f"name_ptr={name_ptr:#x} name={name!r} thunk={thunk:#x}"
            )
        ufunction_tables.append(
            {
                "label": spec["label"],
                "slot_va": hex(spec["slot_va"]),
                "name_ptr": hex(name_ptr),
                "name": name,
                "exec_thunk_va": hex(thunk),
                "ok": ok,
            }
        )

    cdo_float_duration = struct.unpack("<f", pe.read(0x144DE822C + 6, 4))[0]
    cdo_immediates = {
        "AlcoholUpdateEffectDuration_min_float32": cdo_float_duration,
        "AlcoholUpdateEffectDuration_max_float32": struct.unpack(
            "<f", pe.read(0x144DE8236 + 6, 4)
        )[0],
        "AlcoholUpdateEffectChangeAmountRange_min_i32": struct.unpack(
            "<i", pe.read(0x144DE828D + 1, 4)
        )[0],
        "AlcoholUpdateEffectChangeAmountRange_max_i32": struct.unpack(
            "<i", pe.read(0x144DE810B + 2, 4)
        )[0],
    }
    if (
        cdo_immediates["AlcoholUpdateEffectDuration_min_float32"] != 0.5
        or cdo_immediates["AlcoholUpdateEffectDuration_max_float32"] != 1.0
        or cdo_immediates["AlcoholUpdateEffectChangeAmountRange_min_i32"] != 1
        or cdo_immediates["AlcoholUpdateEffectChangeAmountRange_max_i32"] != 5
    ):
        failures.append(f"CDO immediates unexpected: {cdo_immediates}")

    end_time = get_end_time(30001, 60000, 1)
    start_time = get_start_time(0, 60000, 1)
    if f32_bits(end_time) != 0x3F000118:
        failures.append(f"GetEndTime model bits {f32_bits(end_time):#x} != 0x3f000118")

    return {
        **exe,
        "anchors": anchors,
        "registration_records": records,
        "ufunction_records": ufunctions,
        "ufunction_table_entries": ufunction_tables,
        "property_blocks": blocks,
        "vtable_diff": {
            "parent_vtable_va": hex(VTABLE_SPEC["parent_vtable_va"]),
            "left_vtable_va": hex(VTABLE_SPEC["left_vtable_va"]),
            "slot_offset": hex(VTABLE_SPEC["slot_offset"]),
            "parent_slot_va": hex(parent_slot),
            "left_slot_va": hex(left_slot),
            "differing_qwords_below_slot": differing_below,
            "compared_qwords": VTABLE_SPEC["compare_qwords_below"],
            "ok": vtable_ok,
        },
        "cdo_immediates": cdo_immediates,
        "u13_native_model": {
            "get_end_time_float32": end_time,
            "get_end_time_bits_hex": hex(f32_bits(end_time)),
            "get_start_time_float32": start_time,
            "get_start_time_bits_hex": hex(f32_bits(start_time)),
            "formula": (
                "GetEndTime: ms=[widget+0x68]; end=(int32)([ms+0x1c8]>>32); "
                "N=low32([ms+0x1d0]); D=high32([ms+0x1d0]); "
                "return (float)((double)((int64)end*D)/(double)N)"
            ),
            "key_observations": [
                "PlaybackRange upper bound is read from ms+0x1cc (30001), not DisplayRate",
                "TickResolution denominator multiplies ticks; numerator divides, so 30001/60000 = 0.5000167 s",
                "BCS_GrowthScreenWidget::ResolveRetryButtonText exec 0x144d274e0 calls 0x144e65ec0 once at 0x144d27570",
                "0x1411ffe80 returns address of static FText 0x1488121d0 (default empty FText)",
            ],
        },
        "b3_native": {
            "parent_vtable_va": hex(0x14788A288),
            "left_only_vtable_va": hex(0x14788A5C8),
            "parent_vfunc_2e8_va": hex(parent_slot),
            "left_only_vfunc_2e8_va": hex(left_slot),
            "left_only_vfunc_effect": (
                "assign empty FText to widget+0x330 (RetryButtonTextOverride) "
                "then set byte widget+0x340 (bHideRetryButton)=1"
            ),
            "parent_exec_widget_flags": {
                "bLevelUpOnly_set_to": False,
                "via_helper_va": hex(0x144E65F50),
                "RetryButtonTextOverride_from_command_RetryText_via": hex(0x144E65F60),
                "vfunc_call_site": hex(0x144D87114),
            },
            "resolver": {
                "helper_va": hex(0x144E65EC0),
                "exec_thunk_va": hex(0x144D274E0),
                "rules": [
                    "if widget+0x340 != 0 -> static empty FText (0x1488121d0)",
                    "else if FText at widget+0x330 is empty (0x141205d30) -> fallback argument",
                    "else -> FText at widget+0x330 (RetryButtonTextOverride)",
                ],
                "wb_gameover_call": (
                    "WB_GameOver Show Choise UI calls ResolveRetryButtonText("
                    "MakeLiteralText(SYS_05BTN_TTL_000)) -> Text_Right"
                ),
            },
        },
    }


# ---------------------------------------------------------------------------
# Optional StateProbe Kismet excerpt verification (U13/B3/U20 static flow)
# ---------------------------------------------------------------------------

KISMET_EXPECTATIONS = {
    "Board": (
        "WB_MainGame_Board_Score.uasset",
        "ExecuteUbergraph_WB_MainGame_Board_Score",
        [
            (747, ["GetEndTime", "Change"]),
            (797, ["ConversionType={value__:4}", "GetEndTime_ReturnValue"]),
            (826, ["Greater_DoubleDouble", "EX_DoubleConst(Value=0)"]),
            (864, ["Greater_IntInt", "CountUp Length"]),
            (928, ["GetAlcoholUpdateEffectDuration", "CountUp Length"]),
            (1009, ["ConversionType={value__:4}", "GetAlcoholUpdateEffectDuration_ReturnValue"]),
            (1038, ["Greater_DoubleDouble"]),
            (1076, ["BooleanAND"]),
            (1114, ["BooleanAND"]),
            (1152, ["JumpIfNot", "CodeOffset=1588"]),
            (1166, ["Conv_IntToDouble", "CountUp Length"]),
            (1203, ["GetEndTime"]),
            (1283, ["GetAlcoholUpdateEffectDuration", "CountUp Length"]),
            (1364, ["ConversionType={value__:4}", "GetAlcoholUpdateEffectDuration_ReturnValue"]),
            (1393, ["Divide_DoubleDouble"]),
            (1439, ["ConversionType={value__:4}", "GetEndTime_ReturnValue"]),
            (1468, ["Divide_DoubleDouble"]),
            (1514, ["EX_DoubleConst(Value=1)", "Divide_DoubleDouble"]),
            (1560, ["CountUp PlayRate"]),
            (1588, ["EX_DoubleConst(Value=1)", "CountUp PlayRate"]),
            (1680, ["Greater_IntInt", "CountUp Length"]),
            (1714, ["JumpIfNot"]),
            (1728, ["EX_IntConst(Value=1)", "CountUp Count"]),
            (1751, ["VirtualFunctionName=CountUp"]),
            (2568, ["ConversionType={value__:3}", "CountUp PlayRate"]),
            (2597, ["NewPlayAnimationProxyObject", "Change"]),
        ],
    ),
    "Gauge": (
        "WB_GameOver_Gauge.uasset",
        "ExecuteUbergraph_WB_GameOver_Gauge",
        [
            (271, ["BindDelegate", "FunctionName=Update"]),
            (294, ["K2_SetTimerDelegate", "EX_FloatConst(Value=0.05)"]),
            (378, ["PlayManagedSE", "ExpGauge_Loop", "ExpGaugeLoop", "ProgressBar"]),
            (552, ["InRange_IntInt", "Current Level"]),
            (597, ["GetTotalXP"]),
            (647, ["NotEqual_IntInt", "Current XP"]),
            (685, ["InRange_IntInt", "NotEqual_IntInt", "BooleanAND"]),
            (838, ["VirtualFunctionName=Update Text"]),
            (899, ["CallMulticastDelegate", "OnFinishUpdate"]),
            (918, ["K2_ClearAndInvalidateTimerHandle"]),
            (968, ["StopManagedSEOfOwner", "ProgressBar"]),
            (1044, ["PlayManagedSE", "ExpGauge_Stop"]),
            (1120, ["PopExecutionFlow"]),
            (1121, ["EqualEqual_IntInt", "Current XP", "Need Total XP List"]),
            (1319, ["Add_IntInt", "Current Level", "EX_IntConst(Value=1)"]),
            (1486, ["CallMulticastDelegate", "OnLevelUp"]),
            (1523, ["PlayAnimation", "LevelUp", "EX_FloatConst(Value=0.5)"]),
            (1608, ["PlayManagedSE", "LevelUp"]),
            (1714, ["PlayManagedSE", "LevelCountUp"]),
            (3508, ["PlayManagedSE", "LevelCountUp"]),
            (3615, ["PlayManagedSE", "LevelUp"]),
            (3869, ["PopExecutionFlowIfNot"]),
            (3879, ["CallMulticastDelegate", "OnLevelUp"]),
            (3916, ["PlayAnimation", "LevelUp", "EX_FloatConst(Value=0.5)"]),
            (4088, ["SkipStartLevel", "Current Level"]),
            (4006, ["GetTotalXP"]),
            (4056, ["GetTotalXP", "Current XP"]),
            (3726, ["GetPlayerLevel"]),
            (3776, ["GetPlayerLevel", "Current Level"]),
        ],
    ),
    "GameOver": (
        "WB_GameOver.uasset",
        "ExecuteUbergraph_WB_GameOver",
        [
            (15, ["Delay", "EX_FloatConst(Value=0.2)"]),
            (70, ["Show Choise UI"]),
            (85, ["Temp_int_Loop_Counter_Variable_1"]),
            (846, ["Start Update"]),
            (905, ["AddMulticastDelegate", "OnFinishUpdate"]),
            (969, ["AddMulticastDelegate", "OnLevelUp"]),
            (1040, ["AsyncSaveData"]),
            (1114, ["SetSkipAvailable"]),
            (2771, ["WidgetBlueprintLibrary:Create", "WB_Choise"]),
            (2824, ["SYS_05BTN_END_000", "DA_LocalizeTextData_UI"]),
            (2895, ["SetTextPropertyByName", "Text_Left"]),
            (2936, ["MakeLiteralText", "SYS_05BTN_TTL_000"]),
            (3017, ["ResolveRetryButtonText", "MakeLiteralText_ReturnValue"]),
            (3054, ["SetTextPropertyByName", "Text_Right"]),
            (3095, ["SetBoolPropertyByName", "UseMoney", "EX_False"]),
            (3170, ["OnPressedLeftFast"]),
            (3234, ["OnPressedRightFast"]),
            (4367, ["SetSkipAvailable"]),
            (4400, ["Delay", "EX_SkipOffsetConst(Value=1650)"]),
            (1650, ["IsLevelUpOnly"]),
            (1684, ["NotifyGrowthFinished"]),
            (1695, ["Show Choise UI"]),
            (1710, ["Fade Out", "WB Choise"]),
            (1746, ["Delay", "EX_FloatConst(Value=0.6)", "EX_SkipOffsetConst(Value=1594)"]),
            (4276, ["Fade Out", "WB Choise"]),
            (4312, ["Delay", "EX_FloatConst(Value=0.6)", "EX_SkipOffsetConst(Value=1222)"]),
            (4460, ["SkipGrowth"]),
        ],
    ),
}

FUNCTION_ENTRY_EXPECTATIONS = {
    "Gauge": (
        "WB_GameOver_Gauge.uasset",
        {
            "Construct": 15,
            "Init": 182,
            "Start Update": 271,
            "Update": 463,
            "SkipToEnd": 4088,
            "Update Next XP": 1816,
            "Update Text": 2139,
        },
    ),
    "GameOver": (
        "WB_GameOver.uasset",
        {
            "Construct": 2338,
            "On Finish Update": 4367,
            "On LevelUp": 4455,
            "On Title": 4116,
            "On Retry": 3956,
            "Show Choise UI": 2771,
        },
    ),
}

SKIP_GROWTH_EXPECTATION = {
    "WB_GameOver.uasset": {
        "SkipGrowth": ["SkipToEnd", "SetSkipAvailable"],
    }
}


def verify_state_probe(state_path: Path, failures: list) -> dict:
    raw = state_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    doc = json.loads(raw.decode("utf-8"))
    assets = doc.get("assets", [])
    loaded = [a for a in assets if "error" not in a]
    result = {
        "provided": True,
        "sha256": sha,
        "bytes": len(raw),
        "schema": doc.get("schema"),
        "assets_requested": len(assets),
        "assets_loaded": len(loaded),
        "asset_errors": [a.get("error") for a in assets if "error" in a],
        "asset_summary": [],
        "kismet_checks": {},
        "function_entry_checks": {},
        "skip_growth_checks": {},
    }
    if len(loaded) != len(assets) or not loaded:
        failures.append(f"state_probe load errors: {result['asset_errors']}")
    by_file = {}
    for asset in loaded:
        f = asset.get("file", "")
        by_file[f] = asset
        exports = asset.get("exports", [])
        funcs = [e for e in exports if e.get("kind") == "function" or e.get("kismet")]
        result["asset_summary"].append(
            {
                "file": f,
                "export_count": len(exports),
                "function_count": len(funcs),
                "exports": len(exports),
            }
        )
    for group, (suffix, func_name, expectations) in KISMET_EXPECTATIONS.items():
        match = next((a for f, a in by_file.items() if f.endswith(suffix)), None)
        checks = []
        if match is None:
            failures.append(f"state_probe missing asset {suffix}")
            result["kismet_checks"][group] = {"ok": False, "error": "asset missing"}
            continue
        func = next(
            (e for e in match.get("exports", []) if e.get("name") == func_name), None
        )
        if func is None:
            failures.append(f"state_probe missing function {func_name}")
            result["kismet_checks"][group] = {"ok": False, "error": "function missing"}
            continue
        offset_map = {}
        for line in func.get("kismet", []):
            at = line.find("@")
            if at < 0:
                continue
            digits = ""
            for ch in line[at + 1 :]:
                if ch.isdigit():
                    digits += ch
                else:
                    break
            if digits:
                offset_map[int(digits)] = line
        ok_all = True
        for off, tokens in expectations:
            line = offset_map.get(off)
            if line is None:
                ok = False
                excerpt = "<missing offset>"
            else:
                ok = all(tok in line for tok in tokens)
                excerpt = line[:260]
            if not ok:
                ok_all = False
                failures.append(
                    f"kismet {group}@{off}: tokens {tokens!r} not all present in {line!r}"
                )
            checks.append({"offset": off, "tokens": tokens, "ok": ok, "excerpt": excerpt})
        result["kismet_checks"][group] = {
            "function": func_name,
            "statement_count": len(func.get("kismet", [])),
            "checks_total": len(checks),
            "checks_passed": sum(1 for c in checks if c["ok"]),
            "ok": ok_all,
            "checks": checks,
        }
    for group, (suffix, entries) in FUNCTION_ENTRY_EXPECTATIONS.items():
        match = next((a for f, a in by_file.items() if f.endswith(suffix)), None)
        if match is None:
            failures.append(f"state_probe missing asset {suffix}")
            continue
        checks = []
        for fname, off in entries.items():
            func = next(
                (e for e in match.get("exports", []) if e.get("name") == fname), None
            )
            if func is None:
                checks.append({"function": fname, "expected_uroffset": off, "ok": False})
                failures.append(f"state_probe missing function {fname} in {suffix}")
                continue
            joined = "\n".join(func.get("kismet", []))
            ok = f"EX_IntConst(Value={off})" in joined
            if not ok:
                failures.append(f"function {fname} does not reference ubergraph offset {off}")
            checks.append({"function": fname, "expected_uroffset": off, "ok": ok})
        result["function_entry_checks"][group] = checks
    for suffix, funcs in SKIP_GROWTH_EXPECTATION.items():
        match = next((a for f, a in by_file.items() if f.endswith(suffix)), None)
        if match is None:
            continue
        for fname, tokens in funcs.items():
            func = next(
                (e for e in match.get("exports", []) if e.get("name") == fname), None
            )
            if func is None:
                failures.append(f"state_probe missing function {fname}")
                continue
            joined = "\n".join(func.get("kismet", []))
            ok = all(tok in joined for tok in tokens)
            if not ok:
                failures.append(f"SkipGrowth function missing tokens {tokens}")
            result["skip_growth_checks"][fname] = {
                "tokens": tokens,
                "ok": ok,
                "excerpt": joined[:360],
            }
    return result


# ---------------------------------------------------------------------------
# Static U13 / B3 / U20 summaries
# ---------------------------------------------------------------------------


def build_u13_static() -> dict:
    return {
        "source": "StateProbe ExecuteUbergraph_WB_MainGame_Board_Score @747..@2597",
        "formula": (
            "CountUpLength = Abs(AlcoholCurrent - AlcoholPrevious); "
            "endTime = float32(GetEndTime(Change)) = float32(30001 / 60000); "
            "duration = GetAlcoholUpdateEffectDuration(CountUpLength); "
            "if endTime>0 AND CountUpLength>0 AND duration>0: "
            "CountUpPlayRate = 1.0 / (((double)duration / (double)CountUpLength) / (double)endTime) "
            "else 1.0; PlaybackSpeed = float32(CountUpPlayRate)"
        ),
        "kismet_offsets": {
            "count_up_length": "@610/@637/@683/@720",
            "condition": "@747 GetEndTime, @797/@826 endTime>0, @864 CountUpLength>0, @928 duration, @1009/@1038 duration>0, @1076/@1114 AND, @1152 JumpIfNot->1588",
            "computed_algebra": "@1166..@1560 (double divisions, @1514 1.0/..., @1560 store)",
            "fallback": "@1588 CountUpPlayRate=1.0",
            "count_up_guard": "@1680 CountUpLength>0, @1728 CountUpCount=1, @1751 call CountUp",
            "count_up_loop": "@1766..@2878 (step +/-1, sound cue, SetIntParameter Index, ShakeBoard, TextBlock_Score, @2568 double->float cast, @2597 NewPlayAnimationProxyObject)",
        },
        "get_end_time_reads": {
            "native_thunk_va": "0x143d50e00",
            "start_time_thunk_va": "0x143d51ce0",
            "playback_range_upper_divisor": "TickResolution numerator (60000) against denominator (1)",
            "note": "DisplayRate 20/1 is NOT used by GetEndTime; TickResolution is 60000/1.",
        },
    }


def build_b3_static(usages: list) -> dict:
    return {
        "classes": {
            "parent": {
                "name": "BCS_ChobiCommand_ShowGrowthScreen",
                "registration_wrapper_va": "0x144ce1200",
                "class_record_va": "0x147889dd8",
                "class_slot_va": "0x148afc210",
                "ctor_thunk_va": "0x144ce18d0",
                "ctor_va": "0x144d86e30",
                "exec_va": "0x144d86f30",
                "vtable_va": "0x14788a288",
                "vfunc_2e8_va": "0x144479830",
                "vfunc_2e8": "ret 0 (no-op)",
                "fields": "FText RetryText +0x98; ActiveWidget +0xa8; bytes +0xb0/+0xb1",
            },
            "left_only": {
                "name": "BCS_ChobiCommand_ShowGrowthScreenLeftOnly",
                "registration_wrapper_va": "0x144ce17a0",
                "class_record_va": "0x147882330",
                "class_slot_va": "0x148afb910",
                "ctor_thunk_va": "0x144ce18e0",
                "ctor_va": "0x144d87290",
                "vtable_va": "0x14788a5c8",
                "vfunc_2e8_va": "0x144d872c0",
                "vfunc_2e8": (
                    "assigns empty FText (TLS static 0x1488121d0) into widget+0x330 "
                    "via 0x144e65f60, then sets byte [widget+0x340]=1"
                ),
                "extra_fields": "none (own_property_count=0; ctor = parent ctor 0x144d86e30 + vtable swap)",
                "class_size": "0xb8",
            },
        },
        "flow": {
            "ShowGrowthScreen_exec": [
                "resolve WB_GameOver widget (reject unless BCS_GrowthScreenWidget)",
                "store ActiveWidget = widget (+0xa8)",
                "0x144e65f50(widget, 0) -> bLevelUpOnly (+0x328) = false",
                "0x144e65f60(widget, &this+0x98) -> RetryButtonTextOverride (+0x330) = command RetryText, flags (+0x338)",
                "call vfunc [vtable+0x2e8](this, widget) -> LeftOnly overrides +0x330 with empty FText and sets +0x340=1",
                "add/display widget, call 0x144d61bc0(widget, FName ShowGrowthScreen), restore busy flag; cancel path returns true",
            ],
            "retry_text_resolution": [
                "ResolveRetryButtonText exec 0x144d274e0 -> helper 0x144e65ec0(widget, out, fallback)",
                "if [widget+0x340] != 0 (bHideRetryButton): return static empty FText 0x1488121d0",
                "else if FText [widget+0x330] empty (0x141205d30): return fallback argument",
                "else: return FText [widget+0x330]",
                "WB_GameOver Show Choise UI passes fallback MakeLiteralText(SYS_05BTN_TTL_000) and sets Text_Right",
            ],
            "net_effect": (
                "ShowGrowthScreenLeftOnly leaves Text_Right empty (hides retry label) even though "
                "WB_GameOver passes SYS_05BTN_TTL_000 fallback; normal ShowGrowthScreen uses "
                "RetryText override (SYS_05BTN_END_020 in EVENT_100/END02..END09) or fallback if empty."
            ),
            "wb_gameover_incidental": (
                "Show Choise UI @3095 sets UseMoney=false (bytecode EX_False); "
                "WB_Choise CDO default UseMoney=true is overridden here."
            ),
        },
        "event_script_usages": usages,
        "usage_counts": {
            "ShowGrowthScreen": sum(
                1 for u in usages if u["class_name"] == "BCS_ChobiCommand_ShowGrowthScreen"
            ),
            "ShowGrowthScreenLeftOnly": sum(
                1
                for u in usages
                if u["class_name"] == "BCS_ChobiCommand_ShowGrowthScreenLeftOnly"
            ),
        },
    }


def build_u20_static() -> dict:
    return {
        "status": "STATIC_ONLY_RUNTIME_PENDING",
        "source": (
            "StateProbe ExecuteUbergraph_WB_GameOver_Gauge + ExecuteUbergraph_WB_GameOver "
            "(sha256 d6908c8d8b87a99ed33a0b785c214bdea15ae6f79874543a70da7cbfbe4132a2), "
            "layout WB_GameOver_Gauge.json / WB_GameOver.json"
        ),
        "gauge_entries": {
            "Construct": 15,
            "Init": 182,
            "Start Update": 271,
            "Update": 463,
            "Update Next XP": 1816,
            "Update Text": 2139,
            "SkipToEnd": 4088,
        },
        "start_update_audio_timer": [
            "@271 BindDelegate(Update)",
            "@294 K2_SetTimerDelegate(Update, 0.05, looping=true)",
            "@348 get BCS_AudioSubsystem",
            "@378 PlayManagedSE(ExpGauge_Loop, Name=ExpGaugeLoop, Owner=ProgressBar, Vol=1, ..., false)",
        ],
        "tick_update_true_branch": [
            "condition = InRange(CurrentLevel, 0, len(NeedTotalXPList)) AND (CurrentXP != GetTotalXP())",
            "@737 CurrentXP += 1; @838 Update Text; then @1121 level-up check",
        ],
        "tick_update_false_finish_branch": [
            "guarded once (HasBeenInitd/IsClosed) @899 CallMulticastDelegate OnFinishUpdate",
            "@918 K2_ClearAndInvalidateTimerHandle",
            "@968 StopManagedSEOfOwner(ProgressBar)",
            "@1044 PlayManagedSE(ExpGauge_Stop, Name=None, Owner=NoObject, Vol=1, ..., false)",
            "@1120 PopExecutionFlow -> returns from Update; does NOT fall through to @1121 level-up check",
        ],
        "level_up_branch": [
            "@1121 CurrentXP == NeedTotalXPList[CurrentLevel] AND @1259 InRange(CurrentLevel, 0, MaxPlayerLevel)",
            "@1319 CurrentLevel += 1; @1415 Update Next XP; @1429 Update Text",
            "@1486 OnLevelUp(CurrentLevel-1, CurrentLevel) multicast",
            "@1523 PlayAnimation(LevelUp, start=0, loops=1, mode=0, speed=0.5)",
            "@1608 PlayManagedSE(LevelUp, Vol=1, ...)",
            "@1714 PlayManagedSE(LevelCountUp, Vol=1, ...)",
        ],
        "skip_to_end": [
            "@4088 SkipStartLevel = CurrentLevel",
            "@3976..@4056 CurrentXP = GetTotalXP()",
            "@3696..@3776 CurrentLevel = GetPlayerLevel()",
            "@3803 Update Next XP; @3817 Update Text",
            "@3831 compare SkipStartLevel vs CurrentLevel; @3869 PopExecutionFlowIfNot returns early when equal",
            "when different, execution order: @3879 OnLevelUp(SkipStartLevel, CurrentLevel) -> @3916 PlayAnimation(LevelUp, speed=0.5) -> @3971 Jump @3585 -> @3615 PlayManagedSE(LevelUp) -> @3691 Jump @3478 -> @3508 PlayManagedSE(LevelCountUp) -> @3584 PopExecutionFlow",
            "if levels equal: @3869 PopExecutionFlow returns without animation or level-up sounds",
            "SkipToEnd does NOT clear the 0.05s timer, does NOT stop ExpGauge_Loop, does NOT broadcast OnFinishUpdate",
            "next timer tick sees CurrentXP == GetTotalXP -> finish branch: OnFinishUpdate broadcast, clear timer, StopManagedSEOfOwner(ProgressBar), PlayManagedSE(ExpGauge_Stop)",
            "static overlap: LevelUp (2.21875 s) and LevelCountUp (1.53125 s) start immediately; ExpGauge_Stop starts on next ~0.05 s tick while they sound",
        ],
        "wb_gameover_flow": [
            "Construct @2338: SetSkipAvailable(false); if challenge: hide VerticalBox_67/SkipButton, Delay(0.2)->@70 Show Choise UI; else Init(@2471), optional FadeIn proxy 1.0, Delay(0.2)->@85 status-up loop, AddBattleXP(@760), Start Update(@846), bind OnFinishUpdate(@905) and OnLevelUp(@969), AsyncSaveData(@1040), ResetSkip(@1082), SetSkipAvailable(true)(@1114)",
            "OnFinishUpdate @4367: SetSkipAvailable(false); Delay(0.2) Linkage=1650; then @1650 IsLevelUpOnly? @1684 NotifyGrowthFinished : @1695 Show Choise UI",
            "Show Choise UI @2771: create WB_Choise; Text_Left=SYS_05BTN_END_000; Text_Right=ResolveRetryButtonText(SYS_05BTN_TTL_000); UseMoney=false; bind OnPressedLeftFast->On Title, OnPressedRightFast->On Retry; AddToPlayerScreen(0)",
            "SkipGrowth function: WB_GameOver_Gauge.SkipToEnd(); SkipButton.SetSkipAvailable(false)",
            "SkipButton OnSkipRequested @4460 calls SkipGrowth",
        ],
        "audio_order_normal_finish": [
            "finish tick: OnFinishUpdate broadcast -> WB_GameOver sets skip unavailable and schedules 0.2s latent check",
            "same tick after broadcast: ClearTimer -> StopManagedSEOfOwner(ProgressBar) stops ExpGauge_Loop -> PlayManagedSE(ExpGauge_Stop)",
            "level-up case ends with PlayAnimation(LevelUp, 0.5), then PlayManagedSE(LevelUp), then PlayManagedSE(LevelCountUp)",
            "note: LevelUp sound is issued BEFORE LevelCountUp, both with no owner; durations overlap 2.21875s vs 1.53125s",
        ],
        "discrepancies_vs_docs_gameplay_scoring_md": [
            "scoring_recovered.md line 333 (U20 summary) says skip path '@3478 plays LevelCountUp then LevelUp'; actual bytecode execution order is PlayManagedSE(LevelUp) @3615 -> Jump @3691 to @3478 -> PlayManagedSE(LevelCountUp) @3508, i.e. LevelUp then LevelCountUp (same order as the normal level-up branch)",
            "scoring.md line 86 says finish path 'then reaches the same level-up check'; bytecode @833 Push(1121)/@852 Pop serves the tick-true branch, while the finish branch @853 Push(873)..@1044 ends with @1120 PopExecutionFlow (returns from Update), so the finish tick does NOT fall through to @1121",
            "scoring.md line 109 says Show Choise UI sets UseMoney=true; bytecode @3095 SetBoolPropertyByName UseMoney EX_False, i.e. UseMoney=false (scoring_recovered.md line 341 already has UseMoney=false)",
            "scoring.md line 90 describes SkipToEnd playing LevelUp/LevelCountUp 'before returning' unconditionally; @3831 compares SkipStartLevel vs CurrentLevel and @3869 PopExecutionFlowIfNot returns early when equal (no OnLevelUp/animation/SEs)",
            "scoring.md lines 85-88 do not mention that SkipToEnd leaves the 0.05s Update timer and ExpGauge_Loop running; the next Update tick takes the finish branch and runs StopManagedSEOfOwner(ProgressBar)+PlayManagedSE(ExpGauge_Stop) while LevelUp/LevelCountUp may still be sounding",
            "scoring_recovered.md U20 row still lists B_AUDIO_ORDER; static bytecode order is proven by this artifact, only live mixer/output timing remains runtime-PENDING (agent-24 slice)",
        ],
        "runtime_blocker": (
            "Live mixer/audio event ordering, whether the next timer tick after SkipToEnd is observed before "
            "SkipButton stops, and actual overlap/priority on PS4/Orbis remain runtime-PENDING (agent-24 live capture slice)."
        ),
    }


def verify_models(failures: list) -> dict:
    end_time = get_end_time(30001, 60000, 1)
    expected_end = 0.5000166893005371
    if end_time != expected_end or f32_bits(end_time) != 0x3F000118:
        failures.append(f"get_end_time model mismatch: {end_time!r} / {f32_bits(end_time):#x}")
    expected_shipped = {
        0: (0.5, "fallback_1.0", 1.0, 0x3F800000),
        1: (0.5, "computed", 1.0000333786010742, 0x3F800118),
        2: (0.625, "computed", 1.6000534296035767, 0x3FCCCE8D),
        3: (0.75, "computed", 2.0000667572021484, 0x40000118),
        4: (0.875, "computed", 2.2857906818389893, 0x40124A65),
        5: (1.0, "computed", 2.5000834465026855, 0x4020015E),
        6: (1.0, "computed", 3.0001001358032227, 0x404001A4),
        10: (1.0, "computed", 5.000166893005371, 0x40A0015E),
        35: (1.0, "computed", 17.50058364868164, 0x418C0132),
        100: (1.0, "computed", 50.001670837402344, 0x424801B6),
    }
    for c, (exp_dur, exp_branch, exp_rate_f, exp_bits) in expected_shipped.items():
        dur = alcohol_update_effect_duration(c)
        rate = count_up_play_rate(c, end_time, dur)
        if (
            dur != exp_dur
            or rate["branch"] != exp_branch
            or rate["playback_speed_float32"] != exp_rate_f
            or rate["playback_speed_bits"] != exp_bits
        ):
            failures.append(
                f"shipped vector c={c}: got dur={dur!r} branch={rate['branch']} "
                f"speed={rate['playback_speed_float32']!r} bits={rate['playback_speed_bits']:#x}"
            )
    # SSE edge vectors
    edge_expected = [
        (5, 0.5, 1.0, 5, 5, 1.0),  # 0/0 -> MINSS -> 1.0 -> dur_max
        (6, 0.5, 1.0, 5, 5, 1.0),  # +inf -> MINSS -> 1.0
        (4, 0.5, 1.0, 5, 5, 0.5),  # -inf -> MINSS -inf -> MAXSS 0.0 -> dur_min
    ]
    for c, dmin, dmax, rmin, rmax, exp in edge_expected:
        got = alcohol_update_effect_duration(c, dmin, dmax, rmin, rmax)
        if got != exp:
            failures.append(
                f"SSE edge c={c} range=[{rmin},{rmax}]: got {got!r}, expected {exp!r}"
            )
    fallback = count_up_play_rate(0, end_time, 1.0)
    if fallback["playback_speed_float32"] != 1.0 or fallback["count_up_called"]:
        failures.append(f"fallback c=0 unexpected: {fallback}")
    # Total playback time must equal duration for computed vectors (within float32 rounding)
    for c in (1, 2, 3, 4, 5, 35, 100):
        dur = alcohol_update_effect_duration(c)
        rate = count_up_play_rate(c, end_time, dur)
        total = rate["total_seconds_for_count_steps"]
        if total is None or abs(total - dur) > 1e-6 * max(1.0, dur):
            failures.append(f"total playback c={c}: {total} != duration {dur}")
    # B3 retry resolver truth table
    b3_expected = [
        (False, "SYS_05BTN_END_020", "SYS_05BTN_TTL_000", "override_widget_0x330", "SYS_05BTN_END_020"),
        (False, "", "SYS_05BTN_TTL_000", "fallback_argument", "SYS_05BTN_TTL_000"),
        (True, "", "SYS_05BTN_TTL_000", "static_empty_ftext", ""),
        (True, "SYS_05BTN_END_020", "SYS_05BTN_TTL_000", "static_empty_ftext", ""),
    ]
    for hide, override, fallback, exp_source, exp_text in b3_expected:
        got = resolve_retry_button_text(hide, override, fallback)
        if got["source"] != exp_source or got["text"] != exp_text:
            failures.append(
                f"B3 resolver hide={hide} override={override!r}: got {got}, "
                f"expected source={exp_source} text={exp_text!r}"
            )
    return {
        "end_time_bits_hex": hex(f32_bits(end_time)),
        "shipped_vector_count": len(expected_shipped),
        "sse_edge_checks": len(edge_expected),
        "b3_resolver_checks": len(b3_expected),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", default=str(DEFAULT_EXE))
    parser.add_argument("--skip-exe", action="store_true")
    parser.add_argument(
        "--repo",
        default=str(Path(__file__).resolve().parents[2]),
        help="repo root (contains analysis/ and docs/)",
    )
    parser.add_argument("--state-json", default=None)
    parser.add_argument("--emit-verify", default=None)
    parser.add_argument("--emit-vectors", default=None)
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve()
    failures: list[str] = []

    repo_checks = verify_repo_artifacts(repo, failures)
    model_checks = verify_models(failures)
    vectors = build_u13_vectors()

    exe_path = Path(args.exe)
    exe_info = None
    exe_checks_performed = False
    if not args.skip_exe and exe_path.exists():
        try:
            pe = PEImage(exe_path)
            exe_info = verify_exe(pe, failures)
            exe_checks_performed = True
        except Exception as exc:  # pragma: no cover - defensive
            failures.append(f"exe verification raised: {exc!r}")
    elif not args.skip_exe:
        failures.append(f"exe not found at {exe_path}")

    state_info = {
        "provided": False,
        "reference_sha256": STATE_PROBE_REF_SHA256,
        "reference_command": STATE_PROBE_REF_COMMAND,
        "note": "pass --state-json <state_probe output> to verify Kismet offsets live",
    }
    if args.state_json:
        try:
            state_info = verify_state_probe(Path(args.state_json), failures)
            state_info["reference_command"] = STATE_PROBE_REF_COMMAND
        except Exception as exc:
            failures.append(f"state-json verification raised: {exc!r}")

    b3_static = build_b3_static(repo_checks["event_scripts"]["usages"])

    verify_doc = {
        "schema": SCHEMA,
        "task": "p07",
        "agent": 27,
        "probe_version": PROBE_VERSION,
        "scope": ["U13", "B3", "U20"],
        "all_checks_passed": not failures,
        "failures": failures,
        "checks": {
            "exe_checks_performed": exe_checks_performed,
            "repo_artifacts": repo_checks,
            "models": model_checks,
            "exe": exe_info,
            "state_probe": state_info,
        },
        "u13": {
            "static": build_u13_static(),
            "vectors": vectors["u13"],
        },
        "b3": b3_static,
        "u20": build_u20_static(),
        "notes": [
            "Owner deliverables live on branch agent-25/p07 (not merged to main when this artifact was generated); this helper artifact is self-contained on origin/main.",
            "U13 (B_BOARD_DURATION) and B_SHOW_GROWTH_LEFT are fully resolved statically here; U20 static bytecode order is resolved while live audio mixing stays runtime-PENDING.",
        ],
        "blockers": [
            "U20 live audio/mixer ordering (normal finish LevelUp/LevelCountUp overlap with ExpGauge_Stop; SkipToEnd overlap) is runtime-PENDING; static bytecode order only is proven here (agent-24 owns live capture).",
            "FBoolProperty offset encoding in property descriptor blocks (+0x30 qword 0x3b000010001) is not decoded; bLevelUpOnly (+0x328) and bHideRetryButton (+0x340) offsets are proven from code reads/writes, not metadata.",
            "Whether the next 0.05s timer tick after SkipToEnd always runs before SkipButton becomes unavailable / app teardown is runtime-PENDING.",
        ],
    }

    print(f"[p07-agent27] all_checks_passed={not failures} failures={len(failures)}")
    print(
        f"[p07-agent27] exe_checked={exe_checks_performed} "
        f"state_checked={state_info.get('provided', False)}"
    )
    print(
        f"[p07-agent27] U13 GetEndTime(Change)={get_end_time(30001, 60000, 1)!r} "
        f"(bits {f32_bits(get_end_time(30001, 60000, 1)):#x})"
    )
    print(
        "[p07-agent27] U13 vectors: "
        + ", ".join(
            f"c={v['count_up_length']}:dur={v['duration_float32']}:speed={v['playback_speed_float32']}"
            for v in vectors["u13"]["count_up_play_rate"]["shipped_vectors"][:6]
        )
    )
    print(
        f"[p07-agent27] B3 usages parent={b3_static['usage_counts']['ShowGrowthScreen']} "
        f"left_only={b3_static['usage_counts']['ShowGrowthScreenLeftOnly']}"
    )
    if failures:
        for f in failures:
            print(f"[p07-agent27] FAIL {f}")
    if args.emit_verify:
        out = Path(args.emit_verify)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(verify_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"[p07-agent27] wrote {out} ({out.stat().st_size} bytes)")
    if args.emit_vectors:
        out = Path(args.emit_vectors)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(vectors, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"[p07-agent27] wrote {out} ({out.stat().st_size} bytes)")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
