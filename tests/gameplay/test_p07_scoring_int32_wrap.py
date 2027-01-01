#!/usr/bin/env python3
"""Agent-13 round 3: int32 overflow semantics of the recovered scoring core.

Every expected value below was produced by executing the shipping executable
(PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082)
under Unicorn with the archived par03_emu43 harness plus CRT/VCRUNTIME import
stubs; see reports/evidence/fix03/agent13_round3/.

Covered exe wrap points:
  * GetCumulativeXPTable 0x144e0a828 add edi,ecx / 0x144e0a84e dword store.
  * CalcLevelForXP 0x144e080c3 add esi,eax / 0x144e080c5 cmp dword,esi; jl.
  * GetDifficultyPreview 0x144e0acce/0x144e0acde/0x144e0acf1 sub+cmovs.
  * AddBattleXP 0x144e05691 sub/cmovs, 0x144e05697 add, 0x144e0569a cmovl.

Runs with stdlib unittest or pytest:

    python -X utf8 -m unittest tests.gameplay.test_p07_scoring_int32_wrap -v
    python -X utf8 -m pytest tests/gameplay/test_p07_scoring_int32_wrap.py -q
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_GAMEPLAY = REPO_ROOT / "tools" / "gameplay"
if str(TOOLS_GAMEPLAY) not in sys.path:
    sys.path.insert(0, str(TOOLS_GAMEPLAY))

import p07_scoring_model as model  # noqa: E402

INT_MIN = -2147483648
INT_MAX = 2147483647


def _row(xp=0, lp=0, trick=0, hand=0, alc=10):
    return {
        "XPToThisLevel": xp,
        "XPToThisLevelHard": xp,
        "AlcoholMax": alc,
        "LP": lp,
        "TrickCount": trick,
        "HandLimit": hand,
        "SoulCapacity": 0,
        "SoulVariety": 0,
    }


class CumulativeXpTableInt32WrapTests(unittest.TestCase):
    def test_prefix_sum_wraps_int32(self) -> None:
        rows = [_row(1933), _row(INT_MAX), _row(32)]
        # exe 0x144e0a828 add edi,ecx (wraps) -> [1933,-2147481716,-2147481684]
        self.assertEqual(
            model.get_cumulative_xp_table(rows, 0, None),
            [1933, -2147481716, -2147481684],
        )

    def test_int_min_prefix_sum_wraps_to_zero(self) -> None:
        rows = [_row(INT_MIN), _row(INT_MIN), _row(32)]
        # exe: INT_MIN + INT_MIN = 0 (wrap), 0 + 32 = 32
        self.assertEqual(
            model.get_cumulative_xp_table(rows, 0, None),
            [INT_MIN, 0, 32],
        )


class CalcLevelForXpInt32WrapTests(unittest.TestCase):
    def test_negative_prefix_wrap_returns_level_one(self) -> None:
        rows = [_row(INT_MIN), _row(-1)]
        # exe: acc=INT_MIN -> acc=INT_MAX after wrap; -1 < INT_MAX -> return 1
        self.assertEqual(model.calc_level_for_xp(-1, 0, rows, None), 1)

    def test_positive_prefix_wrap_returns_max_level(self) -> None:
        rows = [_row(INT_MAX), _row(1)]
        # exe: acc=INT_MAX -> acc=INT_MIN after wrap; INT_MAX < INT_MIN false -> 2
        self.assertEqual(model.calc_level_for_xp(INT_MAX, 0, rows, None), 2)


class DifficultyPreviewInt32WrapTests(unittest.TestCase):
    def _state(self):
        return model.PlayerState(
            total_xp=2000, level=1, coin=0,
            broadcast_flag=1, cached_alcohol_flag=1,
        )

    def test_lp_delta_negative_wrap_stays_zero(self) -> None:
        rows = [_row(1, lp=INT_MIN), _row(1000, lp=0)]
        self.assertEqual(
            model.get_difficulty_preview(self._state(), 0, rows, None),
            [2, 2, 2000, 0, 10, 0, 0, 0, 0, 0, 0, 0],
        )

    def test_lp_delta_positive_wrap_survives(self) -> None:
        rows = [_row(1, lp=1), _row(1000, lp=INT_MIN)]
        # exe: out[5]=row2.LP=INT_MIN, row1.LP=1; INT_MIN - 1 wraps to
        # 2147483647 (sign bit clear), so cmovs keeps INT_MAX.
        self.assertEqual(
            model.get_difficulty_preview(self._state(), 0, rows, None),
            [2, 2, 2000, 0, 10, INT_MIN, 0, 0, 0, INT_MAX, 0, 0],
        )

    def test_trick_delta_positive_wrap_survives(self) -> None:
        rows = [_row(1, trick=1), _row(1000, trick=INT_MIN)]
        self.assertEqual(
            model.get_difficulty_preview(self._state(), 0, rows, None),
            [2, 2, 2000, 0, 10, 0, INT_MIN, 0, 0, 0, INT_MAX, 0],
        )


class AddBattleXpInt32WrapTests(unittest.TestCase):
    def _run(self, rows, old_lp, old_max):
        state = model.PlayerState(
            total_xp=0, level=1, lp=old_lp, max_lp=old_max,
            broadcast_flag=1, cached_alcohol_flag=1,
        )
        result = model.add_battle_xp(state, 2000, rows, None)
        return state, result

    def test_gain_negative_wrap_is_zero(self) -> None:
        rows = [_row(1, lp=0), _row(1000, lp=1)]
        state, result = self._run(rows, old_lp=0, old_max=INT_MIN)
        # new_max - old_max = 1 - INT_MIN wraps to INT_MIN -> gain 0 -> LP 0
        self.assertEqual((state.lp, state.max_lp), (0, 1))
        self.assertTrue(result["leveled_up"])
        self.assertNotIn("lp_changed", [e[0] for e in state.events])

    def test_old_lp_plus_gain_positive_wrap_floors_zero(self) -> None:
        rows = [_row(1, lp=0), _row(1000, lp=1)]
        state, _ = self._run(rows, old_lp=INT_MAX, old_max=0)
        # gain=1; INT_MAX+1 wraps INT_MIN -> min(1,INT_MIN)=INT_MIN -> max(0)=0
        self.assertEqual((state.lp, state.max_lp), (0, 1))
        lp_events = [e for e in state.events if e[0] == "lp_changed"]
        self.assertEqual(lp_events, [("lp_changed", (INT_MAX, 0))])


if __name__ == "__main__":
    unittest.main()
