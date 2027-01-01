#!/usr/bin/env python3
"""Independent p16 result-screen / scoring-UI verification oracle (agent-4 helper).

Pure-stdlib reimplementation of the recovered p07 result-UI slice used to
cross-check ``dg_scoring_ui`` (and its additive recovered composition module):

* H8/U09 ``CalcDrinkDeckBonus`` + display mapping + ``MakeSignedNumberText`` (U18)
* H9/U10 ``GetExcessAlcohol`` / ``IsFamOverkill`` and the native
  ``BCS_OverkillBonusWidget`` composition + slide/fade state machine
* U12 ``WB_Coin`` step/tick algebra + static metadata
* U13 ``BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration`` 0x144de95d0
  and ``WB_MainGame_Board_Score`` CountUpPlayRate double algebra (UMG L637-L1588)
* U16 ``ResolveRetryButtonText`` / level-up byte / retry options / growth
  helpers and H4 four-descriptor level-param table
* WB_GameOver -> WB_Choise recovered result-flow contract (UseMoney=false)

This module is deliberately independent from ``tools/gameplay/p07_scoring_model.py``.
The unittest suite compares this oracle against the committed p07 vectors and
against the recovered evidence/layouts, so a mistake in either model is caught.

Usage::

    python tools/gameplay/p16_agent4_result_ui_oracle.py --emit-vectors
    python tools/gameplay/p16_agent4_result_ui_oracle.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "analysis" / "gameplay" / "p16_agent4_result_ui_vectors.json"
RECOVERED_JSON_PATH = REPO_ROOT / "analysis" / "gameplay" / "scoring_recovered.json"
P07_VECTORS_PATH = REPO_ROOT / "analysis" / "gameplay" / "scoring_vectors.json"

INT_MIN = -2147483648
INT_MAX = 2147483647

# ---------------------------------------------------------------------------
# Numeric helpers (x86/SSE semantics recovered in p07)
# ---------------------------------------------------------------------------


def f32(x: float) -> float:
    """Round to IEEE-754 binary32."""
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def s32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x & 0x80000000 else x


def s64(x: int) -> int:
    x &= 0xFFFFFFFFFFFFFFFF
    return x - 0x10000000000000000 if x & 0x8000000000000000 else x


def _finite_nonneg_f32_or_one(x: float) -> float:
    v = f32(x)
    if not math.isfinite(v) or v < 0.0:
        return 1.0
    return v


def _floor_clamp_i32(x: float) -> int:
    if math.isnan(x):
        return 0
    if x <= 0.0:
        return 0
    if x >= float(INT_MAX):
        return INT_MAX
    return int(math.floor(x))


def _trunc_i32_double(x: float) -> int:
    """cvttsd2si: truncate toward zero; out of range yields INT_MIN."""
    if math.isnan(x) or x >= 2147483648.0 or x <= -2147483649.0:
        return INT_MIN
    return int(math.trunc(x))


def _clamp01(v: float) -> float:
    if v < 0.0:
        return 0.0
    if v > 1.0:
        return 1.0
    return v


def _minss(a: float, b: float) -> float:
    """x86 MINSS dst, src: NaN in either operand yields src."""
    if math.isnan(a) or math.isnan(b):
        return b
    return a if a < b else b


def _maxss(a: float, b: float) -> float:
    """x86 MAXSS dst, src: NaN in either operand yields src."""
    if math.isnan(a) or math.isnan(b):
        return b
    return a if a > b else b


def _divss(a: float, b: float) -> float:
    """IEEE-754 binary32 DIVSS without Python ZeroDivisionError."""
    a = f32(a)
    b = f32(b)
    if math.isnan(a) or math.isnan(b):
        return float("nan")
    if b == 0.0:
        if a == 0.0:
            return float("nan")
        return math.copysign(float("inf"), a) * math.copysign(1.0, b)
    if math.isinf(a):
        return math.copysign(float("inf"), a) * math.copysign(1.0, b)
    return f32(a / b)


# ---------------------------------------------------------------------------
# Recovered static contracts
# ---------------------------------------------------------------------------

OVERKILL_NATIVE_CHILDREN = [
    "OverkillRoot",
    "OverkillBand",
    "OverkillBackground",
    "OverkillText",
]

OVERKILL_CONSTRUCTOR_CONTRACT = {
    "class": "BCS_OverkillBonusWidget",
    "vtable_va": "0x147917ac0",
    "ctor_va": "0x144d0f480",
    "onpaint_va": "0x144e75a80",
    "tick_va": "0x144e76130",
    "show_start_va": "0x144e762c0",
    "hide_va": "0x144e76320",
    "set_text_va": "0x144e76380",
    "show_exec_va": "0x144d8a290",
    "hide_exec_va": "0x144d8a200",
    "native_children": OVERKILL_NATIVE_CHILDREN,
    "native_tree_built_only_when_root_null": True,
    "extracted_widget_tree_empty_by_design": True,
    "defaults": {
        # Native fields are float32; keep the numeric value f32-rounded and the
        # raw immediate bits alongside so cross-checks compare exact values.
        "SlideInDuration": f32(0.15),
        "SlideInDuration_offset": "0x470",
        "SlideInDuration_bits": "0x3e19999a",
        "SlideInOffsetX": -120.0,
        "SlideInOffsetX_offset": "0x474",
        "SlideInOffsetX_bits": "0xc2f00000",
        "FadeOutDuration": f32(0.2),
        "FadeOutDuration_offset": "0x478",
        "FadeOutDuration_bits": "0x3e4ccccd",
        "BandPosition": [24.0, 200.0],
        "BandPosition_offset": "0x450",
        "BandSize": [300.0, 40.0],
        "BandSize_offset": "0x460",
        "BonusText_offset": "0x480",
        "elapsed_offset": "0x488",
        "saved_opacity_offset": "0x48c",
        "saved_translation_offset": "0x490",
        "state_word_offset": "0x4a0",
        "state_word_initial": 0,
    },
    "cdo_overrides": {
        "BandPosition": [36.0, 290.0],
        "BandSize": [430.0, 34.0],
        "BandBrush.ImageSize": [430.0, 34.0],
        "BandBrush.ResourceObject": "Bacchus_GUI_01_DaialogueBASE-02_Fam_Obi",
        "TextFont.FontObject": "Font_Heading",
        "TextFont.Size": 20.0,
        "text_key": "SYS_05BTN_ING_070",
    },
}

LEVEL_PARAM_DESCRIPTORS: List[Dict[str, Any]] = [
    {
        "row_offset": 0x10,
        "field": "AlcoholMax",
        "key": "SYS_05BTN_MNU_020",
        "key_va": 0x14793CA50,
        "fallback": "酔い度上限",
        "fallback_va": 0x14793CA40,
    },
    {
        "row_offset": 0x14,
        "field": "TrickCount",
        "key": "SYS_05BTN_MNU_022",
        "key_va": 0x14793CA90,
        "fallback": "初期トリック使用可能数",
        "fallback_va": 0x14793CA78,
    },
    {
        "row_offset": 0x18,
        "field": "HandLimit",
        "key": "SYS_05BTN_MNU_023",
        "key_va": 0x14793CAC8,
        "fallback": "手札上限",
        "fallback_va": 0x14793CAB8,
    },
    {
        "row_offset": 0x1C,
        "field": "LP",
        "key": "SYS_05BTN_MNU_021",
        "key_va": 0x14793CB08,
        "fallback": "残機（ロウソクの数）",
        # exe descriptor table @0x14793c9e0 entry 4 (qword @0x14793ca28) = 0x14793caf0
        "fallback_va": 0x14793CAF0,
    },
]

GAME_OVER_CHOICE_CONTRACT = {
    "source": "WB_GameOver K2 bytecode @2771-@3095",
    "widget": "WB_Choise",
    "use_money": False,
    "title_key": "SYS_05BTN_END_000",
    "retry_key": "SYS_05BTN_TTL_000",
    "retry_text": "ResolveRetryButtonText(SYS_05BTN_TTL_000)",
    "callbacks": {"OnPressedLeftFast": "Title", "OnPressedRightFast": "Retry"},
    "coin_gating": "GetCoin() < UseMoneyCount disables; no deduction",
    "add_battle_xp": "WB_GameOver calls AddBattleXP(GetRunAlcoholConsumed()) @710",
    "is_level_up_only": "notify growth is skipped",
}

DECK_DISPLAY_CONTRACT = {
    "labels": [
        "SYS_05BTN_ING_010",
        "SYS_05BTN_ING_011",
        "SYS_05BTN_ING_012",
        "SYS_05BTN_ING_013",
    ],
    "base_score": "TextBlock_Basic = OutSumAlcohol",
    "house_special": "TextBlock_Special = OutSpecialDrinkCount * 5",
    "type_bonus": {"0": "0", "1": "0", "2": "x 1.5", "3": "x 2"},
    "type_bonus_other": "0",
    "coin_bonus": "TextBlock_CoinBonus = MakeSignedNumberText(OutBonusResult)",
    "coin_bonus_cdo_placeholder": "+28",
    "coin_bonus_row_visible_when_configured": True,
    "open_info_panel_se": "always",
    "challenge_bonus_se": "only when OutSameAlcoholCount == 3",
}

WB_COIN_RUNTIME_METADATA = {
    "step": "max(1, (abs(Goal - Current) + 24) / 25) integer division",
    "tick": "clamp(Goal, Current - Step, Current + Step)",
    "timer_seconds": 0.02,
    "is_lose": "Current > Goal",
    "gain_label": "Format '+{value}' FName 0BB4363546FB9AD37A0EE494BCE17DB3",
    "se": ["GainCoins", "LoseCoins"],
    "end_animation": "(0,1,1) PingPong 2.0",
    "end_animation_note": "static bytecode only; visual intent unverified live",
}

BOARD_PLAY_RATE_CONTRACT = {
    "formula": "1.0 / ((double(Duration) / double(CountUpLength)) / double(EndTime))",
    "guard": "double(EndTime) > 0 && CountUpLength > 0 && double(Duration) > 0",
    "fallback": 1.0,
    "duration_source": "GetAlcoholUpdateEffectDuration(CountUpLength) 0x144de95d0",
    "duration_defaults": {
        "interval_min": 0.5,
        "interval_max": 1.0,
        "min_count": 1,
        "max_count": 5,
    },
    "duration_formula": "addss(mulss(maxss(minss(divss(float(diff), float(range)), 1.0f), 0.0f), subss(max_interval, min_interval)), min_interval)",
    "count_up_length_source": "Abs_Int(AlcoholCurrent - AlcoholPrevious)",
    "end_time_source": "Change->WidgetAnimation.GetEndTime()",
    "layout_animations": ["Change_INST", "Change_OLD_INST"],
    "layout_binding": "TextBlock_Score",
    "layout_playback_range_frames": [0, 30001],
    "layout_display_rate": "20/1",
}

RESULT_FLOW_CONTRACT = {
    "CS_Battle_Win": {
        "exec_order": [26, 53, 54, 60],
        "commands": ["AddCoinBattleWin", "HideCoinUI", "HideOverkillBonus", "ShowLevelUp"],
    },
    "CS_Battle_Draw": {
        "exec_order": [26, 30],
        "commands": ["AddCoinBattleWin", "HideCoinUI"],
    },
    "CS_Battle_Lose": {"exec_order": [], "commands": []},
    "CS_EVENT_010_00": {
        "exec_order": [8, 20, 21, 41, 44],
        "commands": [
            "AddCoinBattleWin",
            "HideCoinUI",
            "HideOverkillBonus",
            "HideCoinUI",
            "ShowLevelUp",
        ],
    },
    "CS_EVENT_110_00": {
        "exec_order": [39, 40],
        "commands": ["ShowOverkillBonus(Text=SYS_05BTN_ING_070)", "AddCoinBattleWin"],
    },
    "CS_EVENT_100_00": {
        "exec_order": [40],
        "commands": ["ShowGrowthScreen(RetryText=SYS_05BTN_END_020)"],
    },
    "CS_EVENT_CHALLENGE_100_00": {"exec_order": [74], "commands": ["ShowGrowthScreenLeftOnly"]},
    "CS_EVENT_END10_00": {"exec_order": [105], "commands": ["ShowGrowthScreenLeftOnly"]},
    # Exact p07 RESULT_FLOW.event_scripts label grouping six END scripts
    # (actual event_scripts_decoded.json entries are the six separate
    # CS_EVENT_END03_00 / END05_00 / END06_00 / END07_01 / END08_00 / END09_00).
    "CS_EVENT_END03_00/END05_00/END06_00/END07_01/END08_00/END09_00": {
        "commands": ["ShowGrowthScreen(RetryText=SYS_05BTN_END_020)"],
    },
}


# ---------------------------------------------------------------------------
# H9 / U10: Overkill predicate + native widget state machine
# ---------------------------------------------------------------------------


def get_excess_alcohol(fam: Optional[Dict[str, int]]) -> int:
    if fam is None:
        return 0
    diff = s32(s32(int(fam["alcohol"])) - s32(int(fam["alcohol_max"])))
    return diff if diff > 0 else 0


def _rule_margin(rule: Optional[Dict[str, Any]]) -> int:
    if rule is None:
        return 10
    if "0xec" in rule:
        raw = int(rule["0xec"])
    elif "overkill_margin" in rule:
        raw = int(rule["overkill_margin"])
    else:
        raw = 10
    return max(1, s32(raw))


def is_fam_overkill(
    fam: Optional[Dict[str, int]],
    player_status: Optional[Dict[str, Any]],
    rule: Optional[Dict[str, Any]],
) -> bool:
    if fam is None or player_status is None:
        return False
    excess = get_excess_alcohol(fam)
    margin = _rule_margin(rule)
    return excess >= margin and (int(player_status["byte_0x120"]) & 0xFF) == 0


class OverkillWidget:
    """Pure model of BCS_OverkillBonusWidget (ctor 0x144d0f480, tick 0x144e76130)."""

    def __init__(
        self,
        slide_duration: float = 0.15,
        slide_offset_x: float = -120.0,
        fade_duration: float = 0.2,
        has_widget_text: bool = False,
    ) -> None:
        self.slide_duration = f32(slide_duration)
        self.slide_offset_x = f32(slide_offset_x)
        self.fade_duration = f32(fade_duration)
        self.has_widget_text = bool(has_widget_text)
        self.bonus_text: Optional[str] = None
        self.state_word = 0
        self.elapsed = 0.0
        self.opacity = 0.0
        self.x = 0.0
        self.y = 0.0
        self.saved_opacity = 0.0
        self.saved_x = 0.0
        self.saved_y = 0.0
        self.removed = False

    @property
    def slide_active(self) -> bool:
        return bool(self.state_word & 0xFF)

    @property
    def fade_active(self) -> bool:
        return bool((self.state_word >> 8) & 0xFF)

    def show_start(self) -> None:
        self.state_word = 0x0001
        self.elapsed = 0.0
        self.opacity = 0.0
        self.x = self.slide_offset_x
        self.y = 0.0
        self.removed = False

    def hide(self) -> None:
        # 0x144e76320: word=0x100, elapsed=0, savedOpacity=GetRenderOpacity(),
        # savedTranslation=GetRenderTransform() (two doubles). 0x144e76354
        # `comiss xmm1(0.0), [rbx+0x478]; jb return` jumps on CF=1, which is
        # true both for fade>0 AND for unordered NaN; removal (vtable+0x2c0)
        # and fade-byte clear happen only when fade <= 0.0 (ordered), so a NaN
        # fadeDuration retains the fade state.
        self.state_word = 0x0100
        self.elapsed = 0.0
        self.saved_opacity = self.opacity
        self.saved_x = self.x
        self.saved_y = self.y
        if self.fade_duration <= 0.0:
            self.removed = True
            self.state_word = 0

    def tick(self, dt: float) -> None:
        """Overkill_Tick 0x144e76130, exact SSE order from disassembly.

        Slide branch (0x144e76229): elapsed=addss(dt,elapsed);
        alpha=minss(divss(elapsed,slideDuration),1.0) then maxss(alpha,0.0)
        (duration<=0 or NaN -> alpha=1.0); opacity=alpha;
        x=(double)(offset - offset*alpha) [subss of offset*alpha];
        translation=(x,0.0); if alpha>=1.0 clear slide byte.

        Fade branch (0x144e76158): elapsed=addss(dt,elapsed);
        alpha=clamp01(divss(elapsed,fadeDuration));
        opacity=subss(savedOpacity, savedOpacity*alpha);
        translation interpolated in DOUBLE precision:
        x=((double)offset - savedX)*alpha + savedX;
        y=savedY - savedY*alpha;
        if alpha>=1.0 clear fade byte and remove from parent.
        """
        dt = f32(dt)
        if self.slide_active:
            # 0x144e76229 addss xmm7, [rbx+0x488]; movss [rbx+0x488], xmm7
            self.elapsed = f32(dt + self.elapsed)
            dur = self.slide_duration
            if dur > 0.0:  # comiss dur, 0.0; jbe -> alpha=1.0
                alpha = _minss(_divss(self.elapsed, dur), 1.0)
                alpha = _maxss(alpha, 0.0)
            else:
                alpha = 1.0
            self.opacity = alpha
            # 0x144e7627a: xmm0 = offset; mulss xmm0, alpha; subss offset, xmm0
            x32 = f32(self.slide_offset_x - f32(self.slide_offset_x * alpha))
            self.x = float(x32)
            self.y = 0.0
            if alpha >= 1.0:  # comiss alpha, 1.0; jb skip
                self.state_word &= ~0x00FF
        elif self.fade_active:
            # 0x144e76165 addss xmm7, [rbx+0x488]; movss [rbx+0x488], xmm7
            self.elapsed = f32(dt + self.elapsed)
            # 0x144e7617b divss xmm7, [rbx+0x478]; minss 1.0; maxss 0.0
            alpha = _minss(_divss(self.elapsed, self.fade_duration), 1.0)
            alpha = _maxss(alpha, 0.0)
            # 0x144e76197 mulss(savedOpacity, alpha); subss savedOpacity, product
            self.opacity = f32(self.saved_opacity - f32(self.saved_opacity * alpha))
            a_d = float(alpha)  # cvtss2sd xmm2, xmm7
            # 0x144e761a7..0x144e761dd (all double precision, SSE2)
            self.x = ((float(self.slide_offset_x) - self.saved_x) * a_d) + self.saved_x
            self.y = self.saved_y - (self.saved_y * a_d)
            if alpha >= 1.0:  # comiss xmm7, 1.0; jb skip
                self.state_word &= ~0xFF00
                self.removed = True

    def set_text(self, text: str) -> bool:
        if not self.has_widget_text:
            return False
        self.bonus_text = text
        return True

    def as_dict(self) -> Dict[str, Any]:
        return {
            "slide_active": self.slide_active,
            "fade_active": self.fade_active,
            "state_word": self.state_word,
            "elapsed": self.elapsed,
            "opacity": self.opacity,
            "translation_x": self.x,
            "translation_y": self.y,
            "removed": self.removed,
            "saved_opacity": self.saved_opacity,
            "saved_x": self.saved_x,
            "saved_y": self.saved_y,
        }


def run_overkill_sequence(inputs: Dict[str, Any]) -> Dict[str, Any]:
    defaults = inputs.get("defaults") or {}
    widget = OverkillWidget(
        slide_duration=float(defaults.get("slide_duration", 0.15)),
        slide_offset_x=float(defaults.get("slide_offset_x", -120.0)),
        fade_duration=float(defaults.get("fade_duration", 0.2)),
        has_widget_text=bool(inputs.get("has_bonus_text", False)),
    )
    if widget.has_widget_text and "bonus_text" in inputs:
        widget.bonus_text = inputs.get("bonus_text")
    steps: List[Dict[str, Any]] = []
    for op in inputs["ops"]:
        name = op[0]
        if name == "show_start":
            widget.show_start()
            steps.append({"op": "show_start", "state": widget.as_dict()})
        elif name == "hide":
            widget.hide()
            steps.append({"op": "hide", "state": widget.as_dict()})
        elif name == "tick":
            dt = float(op[1])
            widget.tick(dt)
            steps.append({"op": "tick", "dt": dt, "state": widget.as_dict()})
        elif name == "set_text":
            text = op[1]
            ok = widget.set_text(text)
            steps.append(
                {
                    "op": "set_text",
                    "text": text,
                    "return": ok,
                    "bonus_text": widget.bonus_text,
                }
            )
        else:
            raise ValueError(f"unknown overkill op {name!r}")
    return {"steps": steps, "final": widget.as_dict()}


def plan_show_overkill_bonus(widget_exists: bool, fade_active: bool) -> Dict[str, bool]:
    if not widget_exists:
        return {
            "create_widget": True,
            "call_show": True,
            "restart_slide": True,
            "set_text": True,
        }
    if fade_active:
        return {
            "create_widget": False,
            "call_show": False,
            "restart_slide": True,
            "set_text": True,
        }
    return {
        "create_widget": False,
        "call_show": False,
        "restart_slide": False,
        "set_text": True,
    }


# ---------------------------------------------------------------------------
# H8 / U09 / U18: DrinkDeckBonus + MakeSignedNumberText
# ---------------------------------------------------------------------------


def calc_drink_deck_bonus(
    components: Sequence[Optional[Dict[str, Any]]],
    mult_a: float = 1.0,
    mult_b: float = 1.0,
) -> Dict[str, int]:
    total = 0
    special = 0
    counts: Dict[int, int] = {}
    for comp in components:
        if comp is None:
            continue
        alc = s32(int(comp["alcohol"]))
        total = s32(total + alc)
        if int(comp.get("is_special", 0)) != 0:
            special += 1
        counts[alc] = counts.get(alc, 0) + 1
    same = max(counts.values()) if counts else 0
    base = s32(total + 5 * special)
    if same == 2:
        scaled = _trunc_i32_double(float(base) * 1.5)
    elif same == 3:
        scaled = s32(base + base)
    else:
        scaled = base
    bonus = scaled if scaled > 0 else 0
    if bonus > 0:
        a = _finite_nonneg_f32_or_one(mult_a)
        b = _finite_nonneg_f32_or_one(mult_b)
        bonus = _floor_clamp_i32((float(bonus) * float(a)) * float(b))
    return {
        "sum_alcohol": total,
        "special_count": special,
        "same_alcohol_count": same,
        "bonus": bonus,
    }


def make_signed_number_text(value: int, leading_space: bool) -> str:
    """Sign + optional space + FText::AsNumber(abs64(value)) with grouping.

    Agent-45 resolved B_SIGNED_ASNUMBER from the shipping exe: the null
    Options path at 0x1411f23c0 uses FNumberFormattingOptions::Default
    (UseGrouping=1, initialised by 0x1411b7960 -> 0x1411e52f0), and
    0x1411cc9f0/0x1411ccb50 insert the en/invariant group separator ',' every
    3 digits (e.g. 1234 -> "+1,234", INT_MIN -> "-2,147,483,648").
    """
    value = int(value)
    sign = "-" if value < 0 else "+"
    prefix = " " if leading_space else ""
    abs64 = -value if value < 0 else value
    raw = str(abs64)
    grouped = []
    for index, ch in enumerate(raw):
        if index and (len(raw) - index) % 3 == 0:
            grouped.append(",")
        grouped.append(ch)
    return f"{sign}{prefix}{''.join(grouped)}"


def deck_bonus_display(result: Dict[str, int]) -> Dict[str, Any]:
    same = int(result["same_alcohol_count"])
    type_bonus = {0: "0", 1: "0", 2: "x 1.5", 3: "x 2"}.get(same, "0")
    return {
        "base_score_text": str(int(result["sum_alcohol"])),
        "house_special_text": str(int(result["special_count"]) * 5),
        "type_bonus_text": type_bonus,
        "coin_bonus_text": make_signed_number_text(int(result["bonus"]), False),
        "coin_bonus_row_visible": True,
        "open_info_panel_se": True,
        "challenge_bonus_se": same == 3,
    }


# ---------------------------------------------------------------------------
# U12 / U13: WB_Coin + Board play rate
# ---------------------------------------------------------------------------


def wb_coin_step(current: int, goal: int) -> int:
    diff = abs(s32(int(goal)) - s32(int(current)))
    return max(1, (diff + 24) // 25)


def wb_coin_tick(current: int, goal: int) -> int:
    current = int(current)
    goal = int(goal)
    step = wb_coin_step(current, goal)
    lo = current - step
    hi = current + step
    return max(lo, min(hi, goal))


def wb_coin_tick_sequence(current: int, goal: int, steps: int) -> Dict[str, Any]:
    start = int(current)
    goal = int(goal)
    trace: List[int] = []
    for _ in range(int(steps)):
        current = wb_coin_tick(current, goal)
        trace.append(current)
        if current == goal:
            break
    return {
        "trace": trace,
        "final": current,
        "reached": current == goal,
        "step_from_start": wb_coin_step(start, goal),
    }


def wb_coin_is_lose(current: int, goal: int) -> bool:
    return int(current) > int(goal)


def _f64_div(a: float, b: float) -> float:
    """IEEE-754 binary64 DIVSD without Python ZeroDivisionError."""
    a = float(a)
    b = float(b)
    if b == 0.0:
        if a == 0.0 or math.isnan(a):
            return float("nan")
        return math.copysign(float("inf"), a) * math.copysign(1.0, b)
    return a / b


def _number_or_special(value: Any) -> float:
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("nan", "+nan", "-nan"):
            return float("nan")
        if text in ("inf", "+inf", "infinity", "+infinity"):
            return float("inf")
        if text in ("-inf", "-infinity"):
            return float("-inf")
    return float(value)


def alcohol_update_effect_duration(
    count_up_length: int,
    interval_min: float = 0.5,
    interval_max: float = 1.0,
    min_count: int = 1,
    max_count: int = 5,
) -> float:
    """BCS_MainGameRuleDataAsset.GetAlcoholUpdateEffectDuration 0x144de95d0.

    Exact SSE order: diff=s32(count-min); range=s32(max-min);
    span=subss(max_interval,min_interval);
    t=minss(divss(float(diff),float(range)),1.0f) (NaN->1.0f);
    t=maxss(t,0.0f); return addss(mulss(t,span),min_interval).
    """
    diff = s32(int(count_up_length) - int(min_count))
    rng = s32(int(max_count) - int(min_count))
    lo = f32(interval_min)
    hi = f32(interval_max)
    span = f32(hi - lo)
    t = _divss(f32(float(diff)), f32(float(rng)))
    t = _minss(t, 1.0)
    t = _maxss(t, 0.0)
    return f32(f32(t * span) + lo)


def board_count_up_play_rate(
    count_up_length: int, end_time: float, duration: float
) -> float:
    """WB_MainGame_Board_Score.ExecuteUbergraph CountUpPlayRate (UMG L637-L1588).

    Inputs are int32 CountUpLength and float32 EndTime/Duration. Guard in double
    (EndTime > 0 && CountUpLength > 0 && Duration > 0); any false/NaN edge takes
    the L1588 fallback 1.0. True branch is exact double arithmetic:
    1.0 / ((double(duration) / double(length)) / double(end_time)).
    """
    length = s32(int(count_up_length))
    end = f32(_number_or_special(end_time))
    dur = f32(_number_or_special(duration))
    if not (float(end) > 0.0) or length <= 0 or not (float(dur) > 0.0):
        return 1.0
    return _f64_div(1.0, _f64_div(_f64_div(float(dur), float(length)), float(end)))


# ---------------------------------------------------------------------------
# U16: Growth-screen helpers
# ---------------------------------------------------------------------------


def resolve_retry_button_text(
    hide_retry_button: bool, override_text: Optional[str], default_text: str
) -> str:
    if hide_retry_button:
        return ""
    if override_text:
        return override_text
    return default_text


def is_level_up_only(flag_byte_0x328: int) -> bool:
    return bool(int(flag_byte_0x328) & 0xFF)


def set_level_up_only(flag_byte_0x328: int, value: bool) -> int:
    return (int(flag_byte_0x328) & ~0xFF) | (1 if value else 0)


def challenge_check(
    subsystem_present: bool, challenge_flag_3f0: int, demo_build: bool = False
) -> bool:
    if demo_build or not subsystem_present:
        return False
    return (int(challenge_flag_3f0) & 0xFF) == 1


def get_retry_open_level_options(
    has_gi: bool = True,
    has_subsystem: bool = True,
    challenge_flag_3f0: int = 0,
    continue_flag_1b7: int = 0,
    flag_1d4: int = 0,
    flag_1b5: int = 0,
    demo_build: bool = False,
) -> str:
    if not has_gi or not has_subsystem:
        return "From=NewGame?"
    if challenge_check(has_subsystem, challenge_flag_3f0, demo_build):
        return ""
    if int(continue_flag_1b7) & 0xFF:
        return "From=Continue?"
    if (int(flag_1d4) & 0xFF) or (int(flag_1b5) & 0xFF):
        return ""
    return "From=NewGame?"


def setup_challenge_game_over(
    has_gi: bool = True,
    has_subsystem: bool = True,
    challenge_flag_3f0: int = 0,
    post_action_returns: bool = False,
    demo_build: bool = False,
    flag_0x341: bool = False,
) -> Dict[str, Any]:
    flag = bool(flag_0x341)
    if not has_gi or not has_subsystem:
        return {"flag_after": flag, "return": False, "post_action_invoked": False}
    if not challenge_check(has_subsystem, challenge_flag_3f0, demo_build):
        return {"flag_after": flag, "return": False, "post_action_invoked": False}
    flag = True
    return {
        "flag_after": flag,
        "return": True,
        "post_action_invoked": bool(post_action_returns),
    }


def notify_growth_finished(
    already_notified: bool, delegates: Sequence[Any]
) -> Dict[str, Any]:
    if already_notified:
        return {
            "notified": True,
            "invoked": [],
            "delegate_cleared": False,
            "array_cleared": False,
        }
    return {
        "notified": True,
        "invoked": [d for d in delegates if d is not None],
        "delegate_cleared": True,
        "array_cleared": True,
    }


def apply_game_over_growth(conds: Sequence[bool]) -> Dict[str, Any]:
    c = [bool(x) for x in conds]
    while len(c) < 5:
        c.append(False)
    if all(c[:5]):
        path = "copy_0x100_from_1c8_plus_0x280_to_3d8_plus_0x280"
    elif c[4]:
        path = "reset_zero_0x100_at_3d8_plus_0x280"
    else:
        path = "no_widget"
    return {
        "path": path,
        "sets_0x41c": True,
        "status_0x2c": 128,
        "status_0x30": -1,
    }


# ---------------------------------------------------------------------------
# H4 / U04: Four-descriptor level params
# ---------------------------------------------------------------------------


def _param_element(desc: Dict[str, Any], old_value: int, new_value: int) -> Dict[str, Any]:
    return {
        "field": desc["field"],
        "row_offset": desc["row_offset"],
        "parameter_name": desc["fallback"],
        "parameter_name_va": desc["fallback_va"],
        "display_key": desc["key"],
        "display_key_va": desc["key_va"],
        "display_fallback": desc["fallback"],
        "old_value": old_value,
        "new_value": new_value,
    }


def make_level_params_from_row(row: Dict[str, int]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for desc in LEVEL_PARAM_DESCRIPTORS:
        value = int(row[desc["field"]])
        out.append(_param_element(desc, value, value))
    return out


def make_level_up_param_diff(
    old_row: Dict[str, int], new_row: Dict[str, int]
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for desc in LEVEL_PARAM_DESCRIPTORS:
        old_value = int(old_row[desc["field"]])
        new_value = int(new_row[desc["field"]])
        if old_value != new_value:
            out.append(_param_element(desc, old_value, new_value))
    return out


# ---------------------------------------------------------------------------
# Vector definitions (fresh agent-4 cases + edge cases)
# ---------------------------------------------------------------------------


def _v(
    case_id: str, units: Sequence[str], runner: str, inputs: Dict[str, Any]
) -> Dict[str, Any]:
    return {
        "id": case_id,
        "units": list(units),
        "runner": runner,
        "inputs": inputs,
    }


def build_cases() -> List[Dict[str, Any]]:
    cases: List[Dict[str, Any]] = []
    add = cases.append

    add(_v("P16A4_H9_001_overkill_constructor_contract", ["H9", "U10"],
           "overkill_constructor_contract", {}))
    add(_v("P16A4_H9_002_overkill_sequence_slide_complete", ["H9", "U10"],
           "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.075], ["tick", 0.075]]}))
    add(_v("P16A4_H9_003_overkill_sequence_overshoot_clamped", ["H9", "U10"],
           "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 1.0]]}))
    add(_v("P16A4_H9_004_overkill_sequence_fade_mid", ["H9", "U10"],
           "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.2], ["hide"], ["tick", 0.1]]}))
    add(_v("P16A4_H9_005_overkill_sequence_fade_complete", ["H9", "U10"],
           "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.2], ["hide"], ["tick", 0.25]]}))
    add(_v("P16A4_H9_006_overkill_sequence_hide_mid_slide", ["H9", "U10"],
           "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.05], ["hide"], ["tick", 0.05],
                    ["tick", 0.15]]}))
    add(_v("P16A4_H9_007_overkill_sequence_show_restarts_fade", ["H9", "U10"],
           "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.2], ["hide"], ["show_start"],
                    ["tick", 0.075]]}))
    add(_v("P16A4_H9_008_overkill_sequence_zero_slide_duration", ["H9", "U10"],
           "overkill_widget_sequence",
           {"defaults": {"slide_duration": 0.0},
            "ops": [["show_start"], ["tick", 0.016]]}))
    add(_v("P16A4_H9_009_overkill_sequence_zero_fade_duration", ["H9", "U10"],
           "overkill_widget_sequence",
           {"defaults": {"fade_duration": 0.0},
            "ops": [["show_start"], ["tick", 0.2], ["hide"]]}))
    add(_v("P16A4_H9_010_overkill_sequence_both_zero_durations", ["H9", "U10"],
           "overkill_widget_sequence",
           {"defaults": {"slide_duration": 0.0, "fade_duration": 0.0},
            "ops": [["show_start"], ["tick", 0.016], ["hide"]]}))
    add(_v("P16A4_H9_011_overkill_sequence_set_text_no_widget_text", ["H9", "U10"],
           "overkill_widget_sequence",
           {"has_bonus_text": False, "ops": [["set_text", "+28"]]}))
    add(_v("P16A4_H9_012_overkill_sequence_set_text_with_widget_text", ["H9", "U10"],
           "overkill_widget_sequence",
           {"has_bonus_text": True, "ops": [["set_text", "+28"]]}))
    add(_v("P16A4_H9_013_overkill_sequence_hide_before_show_default_fade", ["H9", "U10"],
           "overkill_widget_sequence", {"ops": [["hide"]]}))
    add(_v("P16A4_H9_014_overkill_sequence_negative_dt_clamps_alpha", ["H9", "U10"],
           "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", -0.05], ["tick", 0.2]]}))
    add(_v("P16A4_H9_015_overkill_sequence_nan_fade_duration", ["H9", "U10"],
           "overkill_widget_sequence",
           {"defaults": {"fade_duration": "nan"},
            "ops": [["show_start"], ["tick", 0.2], ["hide"], ["tick", 0.1]]}))
    add(_v("P16A4_H9_016_overkill_sequence_nan_slide_duration", ["H9", "U10"],
           "overkill_widget_sequence",
           {"defaults": {"slide_duration": "nan"},
            "ops": [["show_start"], ["tick", 0.1]]}))
    add(_v("P16A4_H9_017_overkill_sequence_slide_0_1_sse_x", ["H9", "U10"],
           "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.1]]}))
    add(_v("P16A4_H9_018_overkill_sequence_fade_non_dyadic_zero_saved", ["H9", "U10"],
           "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.2], ["hide"], ["tick", 0.07]]}))
    add(_v("P16A4_H9_019_overkill_sequence_fade_non_dyadic_from_slide", ["H9", "U10"],
           "overkill_widget_sequence",
           {"ops": [["show_start"], ["tick", 0.05], ["hide"], ["tick", 0.07]]}))

    for wid, fade in [(False, False), (False, True), (True, True), (True, False)]:
        add(_v(f"P16A4_H9_1{int(wid)}{int(fade)}_overkill_plan_exists{int(wid)}_fade{int(fade)}",
               ["H9", "U10"], "plan_show_overkill_bonus",
               {"widget_exists": wid, "fade_active": fade}))

    add(_v("P16A4_H9_201_excess_positive", ["H9", "U10"], "get_excess_alcohol",
           {"fam": {"alcohol": 50, "alcohol_max": 30}}))
    add(_v("P16A4_H9_202_excess_equal", ["H9", "U10"], "get_excess_alcohol",
           {"fam": {"alcohol": 30, "alcohol_max": 30}}))
    add(_v("P16A4_H9_203_excess_negative", ["H9", "U10"], "get_excess_alcohol",
           {"fam": {"alcohol": 10, "alcohol_max": 30}}))
    add(_v("P16A4_H9_204_excess_null", ["H9", "U10"], "get_excess_alcohol",
           {"fam": None}))
    add(_v("P16A4_H9_205_excess_s32_wrap", ["H9", "U10"], "get_excess_alcohol",
           {"fam": {"alcohol": 2147483647, "alcohol_max": -1}}))

    overkill_cases = [
        ("001_below_default", {"fam": {"alcohol": 49, "alcohol_max": 40},
                               "player_status": {"byte_0x120": 0}}, {}),
        ("002_equal_default", {"fam": {"alcohol": 50, "alcohol_max": 40},
                               "player_status": {"byte_0x120": 0}}, {}),
        ("003_above_default", {"fam": {"alcohol": 51, "alcohol_max": 40},
                               "player_status": {"byte_0x120": 0}}, {}),
        ("004_status_byte_nonzero", {"fam": {"alcohol": 60, "alcohol_max": 40},
                                     "player_status": {"byte_0x120": 1}}, {}),
        ("005_fam_null", {"fam": None, "player_status": {"byte_0x120": 0}}, {}),
        ("006_status_null", {"fam": {"alcohol": 60, "alcohol_max": 40},
                             "player_status": None}, {}),
        ("007_margin_zero_clamped_one", {"fam": {"alcohol": 41, "alcohol_max": 40},
                                         "player_status": {"byte_0x120": 0},
                                         "rule": {"0xec": 0}}, {}),
        ("008_margin_negative_clamped_one", {"fam": {"alcohol": 41, "alcohol_max": 40},
                                             "player_status": {"byte_0x120": 0},
                                             "rule": {"0xec": -5}}, {}),
        ("009_margin_20_exact", {"fam": {"alcohol": 60, "alcohol_max": 40},
                                 "player_status": {"byte_0x120": 0},
                                 "rule": {"0xec": 20}}, {}),
        ("010_margin_20_below", {"fam": {"alcohol": 59, "alcohol_max": 40},
                                 "player_status": {"byte_0x120": 0},
                                 "rule": {"0xec": 20}}, {}),
        ("011_status_byte_high_bits", {"fam": {"alcohol": 60, "alcohol_max": 40},
                                       "player_status": {"byte_0x120": 257}}, {}),
    ]
    for suffix, inputs, _ in overkill_cases:
        add(_v(f"P16A4_H9_3{suffix}_overkill", ["H9", "U10"], "is_fam_overkill", inputs))

    deck_cases = [
        ("001_empty", {"components": []}),
        ("002_single_plain", {"components": [{"alcohol": 7}]}),
        ("003_single_special", {"components": [{"alcohol": 7, "is_special": 1}]}),
        ("004_pair_3s", {"components": [{"alcohol": 3}, {"alcohol": 3}]}),
        ("005_triple_3s", {"components": [{"alcohol": 3}, {"alcohol": 3}, {"alcohol": 3}]}),
        ("006_quad_3s", {"components": [{"alcohol": 3}] * 4}),
        ("007_pair_3s_plus_1", {"components": [{"alcohol": 3}, {"alcohol": 3}, {"alcohol": 1}]}),
        ("008_special_pair_3s", {"components": [{"alcohol": 3, "is_special": 1},
                                                {"alcohol": 3, "is_special": 2}]}),
        ("009_special_mix", {"components": [{"alcohol": 5, "is_special": 1},
                                            {"alcohol": 5},
                                            {"alcohol": 9, "is_special": 1}]}),
        ("010_negative_base_zero", {"components": [{"alcohol": -5}]}),
        ("011_multipliers_1_5_2", {"components": [{"alcohol": 3}, {"alcohol": 3}],
                                   "mult_a": 1.5, "mult_b": 2.0}),
        ("012_multiplier_negative_fallback", {"components": [{"alcohol": 3}, {"alcohol": 3}],
                                              "mult_a": -1.0, "mult_b": 2.0}),
        ("013_ignores_none", {"components": [None, {"alcohol": 4}, None]}),
        ("014_two_pairs_plus_triple", {"components": [{"alcohol": 2}, {"alcohol": 2},
                                                      {"alcohol": 5}, {"alcohol": 5},
                                                      {"alcohol": 5}]}),
        ("015_triple_special_negative_base", {"components": [{"alcohol": -2, "is_special": 1},
                                                             {"alcohol": -2, "is_special": 1},
                                                             {"alcohol": -2}]}),
        ("016_fractional_multiplier_floor", {"components": [{"alcohol": 3}, {"alcohol": 3}],
                                             "mult_a": 0.9999, "mult_b": 1.0}),
        ("017_zero_multiplier", {"components": [{"alcohol": 4}], "mult_a": 0.0}),
        ("018_huge_multiplier_clamp", {"components": [{"alcohol": 4}],
                                       "mult_a": 1.0e30, "mult_b": 1.0}),
        ("019_single_special_is_special_2", {"components": [{"alcohol": 6, "is_special": 2}]}),
    ]
    for suffix, inputs in deck_cases:
        add(_v(f"P16A4_H8_{suffix}_deck_bonus", ["H8", "U09"],
               "calc_drink_deck_bonus", inputs))

    signed_cases = [
        ("001_zero", 0, False),
        ("002_zero_space", 0, True),
        ("003_pos1", 1, False),
        ("004_pos28", 28, False),
        ("005_pos28_space", 28, True),
        ("006_neg1", -1, False),
        ("007_neg28", -28, False),
        ("008_neg28_space", -28, True),
        ("009_intmin", INT_MIN, False),
        ("010_intmax_space", INT_MAX, True),
        ("011_pos1234_identity", 1234, False),
        ("012_neg1234_space_identity", -1234, True),
    ]
    for suffix, value, leading in signed_cases:
        add(_v(f"P16A4_U18_{suffix}_signed_text", ["U18"], "make_signed_number_text",
               {"value": value, "leading_space": leading}))

    coin_steps = [
        ("001_same", 10, 10), ("002_diff1", 10, 11), ("003_diff25", 0, 25),
        ("004_diff26", 0, 26), ("005_diff50", 0, 50), ("006_diff51", 0, 51),
        ("007_neg_current", -5, -30), ("008_goal_negative", 2, -3),
    ]
    for suffix, cur, goal in coin_steps:
        add(_v(f"P16A4_U12_{suffix}_coin_step", ["U12"], "wb_coin_step",
               {"current": cur, "goal": goal}))
    coin_seqs = [
        ("101_up_10_60", 10, 60, 40),
        ("102_down_60_10", 60, 10, 40),
        ("103_small_0_3", 0, 3, 10),
        ("104_same", 5, 5, 3),
        ("105_negative_2_to_neg3", 2, -3, 10),
        ("106_large_0_250", 0, 250, 10),
    ]
    for suffix, cur, goal, steps in coin_seqs:
        add(_v(f"P16A4_U12_{suffix}_coin_tick_sequence", ["U12"],
               "wb_coin_tick_sequence",
               {"current": cur, "goal": goal, "steps": steps}))
    for suffix, cur, goal in [("001_gain", 10, 60), ("002_lose", 60, 10),
                              ("003_equal", 10, 10)]:
        add(_v(f"P16A4_U12_{suffix}_coin_is_lose", ["U12"], "wb_coin_is_lose",
               {"current": cur, "goal": goal}))
    add(_v("P16A4_U12_201_coin_runtime_metadata", ["U12"], "wb_coin_runtime_metadata", {}))

    board_cases = [
        ("001_positive", 10, 0.5, 2.5),
        ("002_zero_length", 0, 0.5, 2.0),
        ("003_zero_duration_fallback", 5, 1.0, 0.0),
        ("004_negative_duration_fallback", 5, 1.0, -1.0),
        ("005_simple_ratio", 3, 0.2, 0.3),
        ("006_zero_end_time_fallback", 10, 0.0, 2.5),
        ("007_negative_length_fallback", -3, 0.5, 1.0),
    ]
    for suffix, length, end, dur in board_cases:
        add(_v(f"P16A4_U13_{suffix}_board_rate", ["U13"], "board_count_up_play_rate",
               {"count_up_length": length, "end_time": end, "duration": dur}))
    duration_cases = [
        ("001_len0", {"count_up_length": 0}),
        ("002_len1", {"count_up_length": 1}),
        ("003_len2", {"count_up_length": 2}),
        ("004_len3", {"count_up_length": 3}),
        ("005_len5", {"count_up_length": 5}),
        ("006_len6", {"count_up_length": 6}),
        ("007_negative_count", {"count_up_length": -5}),
        ("008_custom_interval_range", {"count_up_length": 7, "interval_min": 0.2,
                                       "interval_max": 0.6, "min_count": 3,
                                       "max_count": 11}),
        ("009_non_dyadic", {"count_up_length": 3, "interval_min": 0.1,
                            "interval_max": 0.7}),
        ("010_zero_range_nan_high", {"count_up_length": 5, "min_count": 5,
                                     "max_count": 5}),
        ("011_zero_range_neg_low", {"count_up_length": 2, "min_count": 5,
                                    "max_count": 5}),
        ("012_int32_wrap", {"count_up_length": 0, "min_count": -2147483648,
                            "max_count": 2147483647}),
    ]
    for suffix, inputs in duration_cases:
        add(_v(f"P16A4_U13_2{suffix}_duration", ["U13"],
               "alcohol_update_effect_duration", inputs))
    add(_v("P16A4_U13_101_board_play_rate_contract", ["U13"], "board_play_rate_contract", {}))

    retry_cases = [
        ("001_hide_true", True, "Custom", "Default"),
        ("002_override", False, "Custom", "Default"),
        ("003_empty_override", False, "", "Default"),
        ("004_null_override", False, None, "Default"),
        ("005_default_empty", False, "", ""),
        ("006_hide_beats_override", True, "Custom", ""),
    ]
    for suffix, hide, override, default in retry_cases:
        add(_v(f"P16A4_U16_{suffix}_retry_text", ["U16"], "resolve_retry_button_text",
               {"hide_retry_button": hide, "override_text": override,
                "default_text": default}))
    for suffix, flag in [("001_zero", 0), ("002_one", 1), ("003_high_byte_only", 256),
                         ("004_low_byte_set", 257), ("005_mixed", 0x1234)]:
        add(_v(f"P16A4_U16_1{suffix}_is_level_up_only", ["U16"], "is_level_up_only",
               {"flag_byte_0x328": flag}))
    for suffix, flag, value in [("001_set_true", 0, True), ("002_set_false_preserve", 0x1234, False),
                                ("003_set_true_preserve", 0x12FF, True),
                                ("004_set_false_low_only", 1, False)]:
        add(_v(f"P16A4_U16_2{suffix}_set_level_up_only", ["U16"], "set_level_up_only",
               {"flag_byte_0x328": flag, "value": value}))
    for suffix, present, flag, demo in [
        ("001_true", True, 1, False), ("002_zero", True, 0, False),
        ("003_two", True, 2, False), ("004_demo", True, 1, True),
        ("005_no_subsystem", False, 1, False),
    ]:
        add(_v(f"P16A4_U16_3{suffix}_challenge_check", ["U16"], "challenge_check",
               {"subsystem_present": present, "challenge_flag_3f0": flag,
                "demo_build": demo}))
    option_cases = [
        ("001_default", {}),
        ("002_no_gi", {"has_gi": False}),
        ("003_no_subsystem", {"has_subsystem": False}),
        ("004_challenge", {"challenge_flag_3f0": 1}),
        ("005_challenge_beats_continue", {"challenge_flag_3f0": 1, "continue_flag_1b7": 1}),
        ("006_demo_challenge_ignored", {"challenge_flag_3f0": 1, "demo_build": True}),
        ("007_continue", {"continue_flag_1b7": 1}),
        ("008_continue_beats_1d4", {"continue_flag_1b7": 1, "flag_1d4": 1}),
        ("009_1d4", {"flag_1d4": 1}),
        ("010_1b5", {"flag_1b5": 1}),
    ]
    for suffix, inputs in option_cases:
        add(_v(f"P16A4_U16_4{suffix}_retry_options", ["U16"],
               "get_retry_open_level_options", inputs))
    setup_cases = [
        ("001_no_gi", {"has_gi": False}, {}),
        ("002_not_challenge", {"challenge_flag_3f0": 0, "flag_0x341": True}, {}),
        ("003_challenge_post_false", {"challenge_flag_3f0": 1, "post_action": False}, {}),
        ("004_challenge_post_true", {"challenge_flag_3f0": 1, "post_action": True}, {}),
        ("005_demo", {"challenge_flag_3f0": 1, "demo_build": True}, {}),
    ]
    for suffix, inputs, _ in setup_cases:
        add(_v(f"P16A4_U16_5{suffix}_setup_challenge", ["U16"],
               "setup_challenge_game_over", inputs))
    add(_v("P16A4_U16_601_notify_first", ["U16"], "notify_growth_finished",
           {"already_notified": False, "delegates": ["d1", None, "d2"]}))
    add(_v("P16A4_U16_602_notify_already", ["U16"], "notify_growth_finished",
           {"already_notified": True, "delegates": ["d1", "d2"]}))
    growth_cases = [
        ("701_all_true", [True, True, True, True, True]),
        ("702_reset", [False, True, True, True, True]),
        ("703_no_widget", [True, True, True, True, False]),
        ("704_empty", []),
    ]
    for suffix, conds in growth_cases:
        add(_v(f"P16A4_U16_{suffix}_apply_growth", ["U16"], "apply_game_over_growth",
               {"conds": conds}))

    add(_v("P16A4_H4_001_level_descriptors", ["H4", "U04"], "level_descriptors", {}))
    row1 = {"AlcoholMax": 15, "TrickCount": 0, "HandLimit": 2, "LP": 0}
    row2 = {"AlcoholMax": 16, "TrickCount": 0, "HandLimit": 3, "LP": 0}
    row3 = {"AlcoholMax": 17, "TrickCount": 0, "HandLimit": 3, "LP": 1}
    row6 = {"AlcoholMax": 20, "TrickCount": 1, "HandLimit": 4, "LP": 1}
    add(_v("P16A4_H4_002_params_row1", ["H4", "U04"], "make_level_params_from_row",
           {"row": row1}))
    add(_v("P16A4_H4_003_params_row6", ["H4", "U04"], "make_level_params_from_row",
           {"row": row6}))
    add(_v("P16A4_H4_004_diff_1_to_3", ["H4", "U04"], "make_level_up_param_diff",
           {"old_row": row1, "new_row": row3}))
    add(_v("P16A4_H4_005_diff_1_to_6", ["H4", "U04"], "make_level_up_param_diff",
           {"old_row": row1, "new_row": row6}))
    add(_v("P16A4_H4_006_diff_1_to_2", ["H4", "U04"], "make_level_up_param_diff",
           {"old_row": row1, "new_row": row2}))
    add(_v("P16A4_H4_007_diff_conditional", ["H4", "U04"], "make_level_up_param_diff",
           {"old_row": {"AlcoholMax": 15, "TrickCount": 0, "HandLimit": 2, "LP": 0},
            "new_row": {"AlcoholMax": 15, "TrickCount": 1, "HandLimit": 2, "LP": 3}}))

    add(_v("P16A4_U16_801_game_over_choice_contract", ["U16"], "game_over_choice_contract", {}))
    add(_v("P16A4_H8_201_deck_display_contract", ["H8", "U09"], "deck_bonus_display_contract", {}))
    add(_v("P16A4_U16_802_result_flow_contract", ["U16"], "result_flow_contract", {}))
    return cases


def evaluate_case(case: Dict[str, Any]) -> Any:
    runner = case["runner"]
    inp = case["inputs"]
    if runner == "overkill_constructor_contract":
        return OVERKILL_CONSTRUCTOR_CONTRACT
    if runner == "overkill_widget_sequence":
        return run_overkill_sequence(inp)
    if runner == "plan_show_overkill_bonus":
        return plan_show_overkill_bonus(bool(inp["widget_exists"]),
                                        bool(inp["fade_active"]))
    if runner == "get_excess_alcohol":
        return get_excess_alcohol(inp.get("fam"))
    if runner == "is_fam_overkill":
        return is_fam_overkill(inp.get("fam"), inp.get("player_status"), inp.get("rule"))
    if runner == "calc_drink_deck_bonus":
        return calc_drink_deck_bonus(
            inp.get("components") or [],
            float(inp.get("mult_a", 1.0)),
            float(inp.get("mult_b", 1.0)),
        )
    if runner == "make_signed_number_text":
        return make_signed_number_text(int(inp["value"]), bool(inp["leading_space"]))
    if runner == "wb_coin_step":
        return wb_coin_step(int(inp["current"]), int(inp["goal"]))
    if runner == "wb_coin_tick_sequence":
        return wb_coin_tick_sequence(int(inp["current"]), int(inp["goal"]),
                                     int(inp["steps"]))
    if runner == "wb_coin_is_lose":
        return wb_coin_is_lose(int(inp["current"]), int(inp["goal"]))
    if runner == "wb_coin_runtime_metadata":
        return WB_COIN_RUNTIME_METADATA
    if runner == "board_count_up_play_rate":
        return board_count_up_play_rate(
            int(inp["count_up_length"]),
            _number_or_special(inp["end_time"]),
            _number_or_special(inp["duration"]),
        )
    if runner == "alcohol_update_effect_duration":
        return alcohol_update_effect_duration(
            int(inp["count_up_length"]),
            _number_or_special(inp.get("interval_min", 0.5)),
            _number_or_special(inp.get("interval_max", 1.0)),
            int(inp.get("min_count", 1)),
            int(inp.get("max_count", 5)),
        )
    if runner == "board_play_rate_contract":
        return BOARD_PLAY_RATE_CONTRACT
    if runner == "resolve_retry_button_text":
        return resolve_retry_button_text(
            bool(inp["hide_retry_button"]),
            inp.get("override_text"),
            inp["default_text"],
        )
    if runner == "is_level_up_only":
        return is_level_up_only(int(inp["flag_byte_0x328"]))
    if runner == "set_level_up_only":
        return set_level_up_only(int(inp["flag_byte_0x328"]), bool(inp["value"]))
    if runner == "challenge_check":
        return challenge_check(
            bool(inp["subsystem_present"]),
            int(inp["challenge_flag_3f0"]),
            bool(inp.get("demo_build", False)),
        )
    if runner == "get_retry_open_level_options":
        return get_retry_open_level_options(
            has_gi=bool(inp.get("has_gi", True)),
            has_subsystem=bool(inp.get("has_subsystem", True)),
            challenge_flag_3f0=int(inp.get("challenge_flag_3f0", 0)),
            continue_flag_1b7=int(inp.get("continue_flag_1b7", 0)),
            flag_1d4=int(inp.get("flag_1d4", 0)),
            flag_1b5=int(inp.get("flag_1b5", 0)),
            demo_build=bool(inp.get("demo_build", False)),
        )
    if runner == "setup_challenge_game_over":
        mode = inp.get("post_action")
        return setup_challenge_game_over(
            has_gi=bool(inp.get("has_gi", True)),
            has_subsystem=bool(inp.get("has_subsystem", True)),
            challenge_flag_3f0=int(inp.get("challenge_flag_3f0", 0)),
            post_action_returns=bool(mode) if mode is not None
            else bool(inp.get("post_action_returns", False)),
            demo_build=bool(inp.get("demo_build", False)),
            flag_0x341=bool(inp.get("flag_0x341", False)),
        )
    if runner == "notify_growth_finished":
        return notify_growth_finished(bool(inp["already_notified"]),
                                      inp.get("delegates") or [])
    if runner == "apply_game_over_growth":
        return apply_game_over_growth([bool(x) for x in inp["conds"]])
    if runner == "level_descriptors":
        return {
            "descriptors": LEVEL_PARAM_DESCRIPTORS,
            "row1_params": make_level_params_from_row(
                {"AlcoholMax": 15, "TrickCount": 0, "HandLimit": 2, "LP": 0}
            ),
            "row1_to_row3_diff": make_level_up_param_diff(
                {"AlcoholMax": 15, "TrickCount": 0, "HandLimit": 2, "LP": 0},
                {"AlcoholMax": 17, "TrickCount": 0, "HandLimit": 3, "LP": 1},
            ),
        }
    if runner == "make_level_params_from_row":
        return make_level_params_from_row(inp["row"])
    if runner == "make_level_up_param_diff":
        return make_level_up_param_diff(inp["old_row"], inp["new_row"])
    if runner == "game_over_choice_contract":
        return GAME_OVER_CHOICE_CONTRACT
    if runner == "deck_bonus_display_contract":
        return DECK_DISPLAY_CONTRACT
    if runner == "result_flow_contract":
        return RESULT_FLOW_CONTRACT
    raise KeyError(f"unknown runner {runner!r}")


def canonical(obj: Any) -> Any:
    return json.loads(json.dumps(obj, ensure_ascii=False, sort_keys=True))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_vectors_doc(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    cases = build_cases()
    ids = [c["id"] for c in cases]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate p16_agent4 vector ids")
    vectors = []
    by_unit: Dict[str, int] = {}
    by_runner: Dict[str, int] = {}
    for case in cases:
        entry = {
            "id": case["id"],
            "units": list(case["units"]),
            "runner": case["runner"],
            "inputs": canonical(case["inputs"]),
            "expected": canonical(evaluate_case(case)),
        }
        vectors.append(entry)
        for unit in case["units"]:
            by_unit[unit] = by_unit.get(unit, 0) + 1
        by_runner[case["runner"]] = by_runner.get(case["runner"], 0) + 1
    doc = {
        "schema": "dgps4.p16_agent4.result-ui-vectors.v1",
        "task": "p16",
        "agent": "agent-4",
        "generated_by": "tools/gameplay/p16_agent4_result_ui_oracle.py --emit-vectors",
        "oracle": "tools/gameplay/p16_agent4_result_ui_oracle.py",
        "oracle_sha256": sha256_file(Path(__file__).resolve()),
        "recovered_source_sha256": {
            "analysis/gameplay/scoring_recovered.json": sha256_file(
                repo_root / "analysis/gameplay/scoring_recovered.json"
            ),
            "analysis/gameplay/scoring_vectors.json": sha256_file(
                repo_root / "analysis/gameplay/scoring_vectors.json"
            ),
        },
        "blockers": [
            "B_OVERKILL_RUNTIME",
            "B_COIN_END_SEMANTIC",
            "B_RETRY_OPTION_BYTES",
        ],
        "summary": {
            "total": len(vectors),
            "by_unit": dict(sorted(by_unit.items())),
            "by_runner": dict(sorted(by_runner.items())),
        },
        "vectors": vectors,
    }
    return canonical(doc)


def render_vectors_doc(doc: Dict[str, Any]) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def emit_vectors(repo_root: Path = REPO_ROOT) -> int:
    doc = build_vectors_doc(repo_root)
    text = render_vectors_doc(doc)
    out = repo_root / "analysis" / "gameplay" / "p16_agent4_result_ui_vectors.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    print(
        f"WROTE {out.relative_to(repo_root)} vectors={doc['summary']['total']} "
        f"bytes={len(text.encode('utf-8'))}"
    )
    return 0


def check_vectors(repo_root: Path = REPO_ROOT) -> List[str]:
    errors: List[str] = []
    path = repo_root / "analysis" / "gameplay" / "p16_agent4_result_ui_vectors.json"
    if not path.exists():
        return [f"missing {path.relative_to(repo_root)}"]
    stored = json.loads(path.read_text(encoding="utf-8"))
    fresh = build_vectors_doc(repo_root)
    if stored != fresh:
        errors.append("committed p16_agent4_result_ui_vectors.json differs from oracle output")
    for key in ("schema", "task", "agent", "oracle_sha256"):
        if stored.get(key) != fresh.get(key):
            errors.append(
                f"metadata {key} mismatch: stored={stored.get(key)!r} fresh={fresh.get(key)!r}"
            )
    return errors


P07_CROSSCHECK_RUNNERS = {
    "get_excess_alcohol",
    "is_fam_overkill",
    "calc_drink_deck_bonus",
    "make_signed_number_text",
    "wb_coin_step",
    "wb_coin_tick_sequence",
    "board_count_up_play_rate",
    "alcohol_update_effect_duration",
    "overkill_widget_sequence",
    "plan_show_overkill_bonus",
    "resolve_retry_button_text",
    "is_level_up_only",
    "set_level_up_only",
    "challenge_check",
    "get_retry_open_level_options",
    "setup_challenge_game_over",
    "notify_growth_finished",
    "apply_game_over_growth",
    "make_level_params_from_row",
    "make_level_up_param_diff",
    "level_descriptors",
}

# Known p07 committed-vector deviations from the shipping exe.
#
# History: agent-4 originally froze 9 deviations here (1 float32 ULP in
# BCS_OverkillBonusWidget::Tick x order + 8 LP fallback VA copies of the
# 0x14793cae0 typo).  Owner agent-60 fixed both defects in p07_scoring_model.py,
# scoring_recovered.cpp, scoring_recovered_data.inc and the regenerated p07
# vectors (413 vectors incl. H9_U10_115..119 non-dyadic/negative-duration
# cases), so the oracle and committed p07 vectors now agree exactly.
P07_KNOWN_DEVIATIONS = []

# Backwards-compatible alias for the float-only subset.
P07_KNOWN_FLOAT_DEVIATIONS = [d for d in P07_KNOWN_DEVIATIONS if d["kind"] == "float"]


def _f32_ulp_distance(a: float, b: float) -> Optional[int]:
    try:
        ia = struct.unpack("<I", struct.pack("<f", float(a)))[0]
        ib = struct.unpack("<I", struct.pack("<f", float(b)))[0]
    except (OverflowError, struct.error):
        return None
    # map sign-magnitude to ordered integer for correct distance across zero
    def ordered(bits: int) -> int:
        return bits if bits < 0x80000000 else 0x80000000 - bits

    return abs(ordered(ia) - ordered(ib))


def _diff_json(actual: Any, expected: Any, path: str = "") -> List[Dict[str, Any]]:
    """Structural diff; numeric equality uses Python == (so -0.0 == 0.0)."""
    out: List[Dict[str, Any]] = []
    if isinstance(actual, bool) or isinstance(expected, bool):
        if type(actual) is not type(expected) or actual != expected:
            out.append({"path": path or "/", "oracle": actual, "p07": expected, "kind": "bool"})
        return out
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        if actual != expected:
            ulp = (
                _f32_ulp_distance(float(actual), float(expected))
                if isinstance(actual, float) or isinstance(expected, float)
                else None
            )
            out.append(
                {
                    "path": path or "/",
                    "oracle": actual,
                    "p07": expected,
                    "kind": "float" if ulp is not None else "number",
                    "ulp_f32": ulp,
                }
            )
        return out
    if isinstance(actual, dict) and isinstance(expected, dict):
        for key in sorted(set(actual) | set(expected)):
            child = f"{path}/{key}"
            if key not in actual or key not in expected:
                out.append(
                    {
                        "path": child,
                        "oracle": actual.get(key, "<missing>"),
                        "p07": expected.get(key, "<missing>"),
                        "kind": "missing",
                    }
                )
            else:
                out.extend(_diff_json(actual[key], expected[key], child))
        return out
    if isinstance(actual, list) and isinstance(expected, list):
        if len(actual) != len(expected):
            out.append(
                {"path": path or "/", "oracle": len(actual), "p07": len(expected), "kind": "length"}
            )
        for idx, (a, b) in enumerate(zip(actual, expected)):
            out.extend(_diff_json(a, b, f"{path}[{idx}]"))
        return out
    if type(actual) is not type(expected) or actual != expected:
        out.append({"path": path or "/", "oracle": actual, "p07": expected, "kind": "value"})
    return out


def crosscheck_p07(repo_root: Path = REPO_ROOT) -> Dict[str, Any]:
    """Compare this oracle against committed p07 vectors for overlapping runners.

    Returns a structured report. ``diffs`` lists every numeric/structural
    mismatch; ``known`` is the subset matching P07_KNOWN_FLOAT_DEVIATIONS
    exactly; ``unexpected`` is everything else.
    """
    result: Dict[str, Any] = {
        "checked": 0,
        "diffs": [],
        "known": [],
        "unexpected": [],
        "errors": [],
    }
    if not P07_VECTORS_PATH.exists():
        result["errors"].append(f"missing {P07_VECTORS_PATH.relative_to(repo_root)}")
        return result
    table_path = repo_root / "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json"
    rows: Dict[str, Dict[str, int]] = {}
    if table_path.exists():
        rows = json.loads(table_path.read_text(encoding="utf-8")).get("rows", {})
    p07 = json.loads(P07_VECTORS_PATH.read_text(encoding="utf-8"))
    known_by_key = {(d["vector"], d["path"]): d for d in P07_KNOWN_DEVIATIONS}
    for vec in p07.get("vectors", []):
        runner = vec.get("runner")
        if runner not in P07_CROSSCHECK_RUNNERS:
            continue
        inputs = vec.get("inputs") or {}
        try:
            if runner == "make_level_params_from_row":
                row = inputs["row"] if "row" in inputs else rows[str(inputs["row_index"])]
                got = make_level_params_from_row(row)
            elif runner == "make_level_up_param_diff":
                old = (
                    inputs["old_row"]
                    if isinstance(inputs["old_row"], dict)
                    else rows[str(inputs["old_row"])]
                )
                new = (
                    inputs["new_row"]
                    if isinstance(inputs["new_row"], dict)
                    else rows[str(inputs["new_row"])]
                )
                got = make_level_up_param_diff(old, new)
            elif runner == "level_descriptors":
                got = evaluate_case({"runner": "level_descriptors", "inputs": {}})
            else:
                got = evaluate_case({"runner": runner, "inputs": inputs})
        except Exception as exc:  # pragma: no cover - diagnostic path
            result["errors"].append(f"{vec.get('id')}: oracle raised {type(exc).__name__}: {exc}")
            continue
        result["checked"] += 1
        for diff in _diff_json(canonical(got), vec.get("expected")):
            diff["vector"] = vec.get("id")
            result["diffs"].append(diff)
    for diff in result["diffs"]:
        key = (diff["vector"], diff["path"])
        known = known_by_key.get(key)
        matches = bool(
            known
            and diff.get("kind") == known["kind"]
            and diff.get("oracle") == known["oracle"]
            and diff.get("p07") == known["p07"]
        )
        if matches and known["kind"] == "float":
            matches = diff.get("ulp_f32") == known["ulp_f32"]
        if matches:
            result["known"].append(diff)
        else:
            result["unexpected"].append(diff)
    return result


def _crosscheck_p07(repo_root: Path) -> List[str]:
    """Compare this oracle with p07's committed vectors for overlapping runners."""
    errors: List[str] = []
    report = crosscheck_p07(repo_root)
    errors.extend(report["errors"])
    if report["checked"] == 0 and not errors:
        errors.append("no p07 vectors crosschecked")
    for diff in report["unexpected"]:
        errors.append(
            f"{diff['vector']}: oracle mismatch at {diff['path']} "
            f"oracle={diff['oracle']!r} p07={diff['p07']!r} kind={diff['kind']}"
        )
    print(
        f"crosschecked {report['checked']} p07 vectors against agent-4 oracle "
        f"(differences={len(report['diffs'])}, known={len(report['known'])}, "
        f"unexpected={len(report['unexpected'])})"
    )
    for diff in report["known"]:
        extra = f" ulp_f32={diff['ulp_f32']}" if diff.get("ulp_f32") is not None else ""
        print(
            f"  known deviation {diff['vector']} {diff['path']}: "
            f"oracle={diff['oracle']!r} p07={diff['p07']!r}{extra}"
        )
    return errors


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit-vectors", action="store_true",
                        help="regenerate analysis/gameplay/p16_agent4_result_ui_vectors.json")
    parser.add_argument("--check", action="store_true",
                        help="verify committed vectors and crosscheck p07 vectors")
    args = parser.parse_args(argv)
    if args.emit_vectors:
        return emit_vectors()
    if args.check:
        errors = check_vectors()
        errors.extend(_crosscheck_p07(REPO_ROOT))
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        print("p16_agent4 oracle check OK")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
