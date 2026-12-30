"""Tests for p06 agent-35 helper probe (U18 InteractObject/Reward/Rabbit/Conditions).

Runs the deterministic probe against the original shipping exe and checks the
raw-PE anchors, vtable slot bindings, and Unicorn-emulated function vectors.
The original exe is never committed; set DG_P06_EXE or DG_ORIGINAL_EXE to
override the default cache path. If the exe is absent the tests are skipped
(the committed evidence JSON still exists at
analysis/rev/p06_agent35_interact_objects.json).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROBE = REPO / "tools" / "rev" / "p06_agent35_interact_probe.py"
COMMITTED_JSON = REPO / "analysis" / "rev" / "p06_agent35_interact_objects.json"
DEFAULT_EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"


def _exe_path() -> str:
    return os.environ.get("DG_P06_EXE") or os.environ.get("DG_ORIGINAL_EXE") or DEFAULT_EXE


class P06Agent35InteractObjectsTest(unittest.TestCase):
    payload: dict

    @classmethod
    def setUpClass(cls):
        exe = _exe_path()
        if not os.path.isfile(exe):
            raise unittest.SkipTest(f"original exe not available at {exe}")
        cls._tmp = tempfile.TemporaryDirectory(prefix="p06_agent35_")
        out = Path(cls._tmp.name) / "probe.json"
        proc = subprocess.run(
            [sys.executable, str(PROBE), "--exe", exe, "--check", "--quiet", "--json", str(out)],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=600,
        )
        if proc.returncode != 0:
            raise AssertionError(
                f"probe failed rc={proc.returncode}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
            )
        cls.payload = json.loads(out.read_text(encoding="utf-8"))
        cls.stdout = proc.stdout

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "_tmp"):
            cls._tmp.cleanup()

    def _vector(self, name_substring: str) -> dict:
        matches = [v for v in self.payload["vectors"] if name_substring in v["name"]]
        self.assertEqual(len(matches), 1, f"expected unique vector for {name_substring!r}, got {[m['name'] for m in matches]}")
        return matches[0]

    def test_summary_all_pass(self):
        s = self.payload["summary"]
        self.assertTrue(s["all_ok"], s)
        self.assertEqual(s["anchors_pass"], s["anchors_total"])
        self.assertEqual(s["vtable_checks_pass"], s["vtable_checks_total"])
        self.assertEqual(s["pattern_checks_pass"], s["pattern_checks_total"])
        self.assertEqual(s["vectors_pass"], s["vectors_total"])
        self.assertEqual(s["anchors_total"], 37)
        self.assertEqual(s["vtable_checks_total"], 37)
        self.assertEqual(s["pattern_checks_total"], 16)
        self.assertGreaterEqual(s["vectors_total"], 100)
        self.assertIn("RESULT: PASS", self.stdout)

    def test_exe_identity(self):
        exe = self.payload["exe"]
        self.assertEqual(
            exe["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertTrue(exe["sha256_matches_expected"])
        self.assertEqual(exe["image_base"], 0x140000000)

    def test_all_vectors_ok(self):
        bad = [v for v in self.payload["vectors"] if not v["ok"]]
        self.assertEqual(bad, [])

    def test_vtable_overrides(self):
        by_name = {v["name"]: v for v in self.payload["vtable_checks"]}
        self.assertTrue(by_name["Reward override slots vs IO base"]["ok"])
        self.assertEqual(by_name["Reward override slots vs IO base"]["observed"], [0, 112, 159])
        self.assertTrue(by_name["Rabbit override slots vs IO base"]["ok"])
        self.assertEqual(
            by_name["Rabbit override slots vs IO base"]["observed"],
            [0, 21, 111, 112, 159, 231, 233, 234, 235],
        )
        self.assertEqual(by_name["IO vtable slot count (C++ slots before native lookup table)"]["observed"], 236)
        self.assertEqual(by_name["Cond base eval (false)"]["observed"], 0x144480680)
        self.assertEqual(by_name["Cond _OR eval"]["observed"], 0x144DCA8D0)
        self.assertEqual(by_name["RewardEffect_AddCoin exec"]["observed"], 0x144DCC790)
        self.assertEqual(by_name["RewardEffect_ReduceFamLimit exec"]["observed"], 0x144DCCA10)

    def test_condition_vectors(self):
        self.assertEqual(self._vector("cond.DrinkNotUnlocked: unlocked id 3")["observed"], 0)
        self.assertEqual(self._vector("cond.DrinkNotUnlocked: locked id 9")["observed"], 1)
        self.assertEqual(self._vector("cond.DrinkNotUnlocked: drink id 0")["observed"], 1)
        self.assertEqual(self._vector("cond.EndingAchieved: ending 12 in [3,12,20]")["observed"], 1)
        self.assertEqual(self._vector("cond.EndingAchieved: ending 99 absent")["observed"], 0)
        self.assertEqual(self._vector("cond.EndingAchieved: fallback container")["observed"], 1)
        self.assertEqual(self._vector("cond.EndingAchieved: fallback ignored")["observed"], 0)
        self.assertEqual(self._vector("cond.HasSkillItem: empty item list")["observed"], 1)
        self.assertEqual(self._vector("cond.HasSkillItem: [5,9] vs owned [5,6]")["observed"], 0)
        self.assertEqual(self._vector("cond.OR: [F,T,T] => true")["observed"], 1)
        self.assertEqual(self._vector("cond.OR: [F,T,T] short-circuits")["observed"], [0, 1])
        self.assertEqual(self._vector("cond.OR: [null,T] skips null")["observed"], [1])

    def test_effect_vectors(self):
        self.assertEqual(self._vector("AddCoin: 100 + 50")["observed"], 150)
        self.assertEqual(self._vector("AddCoin: 0x7fffffff + 50 clamps")["observed"], 0x7FFFFFFF)
        self.assertEqual(self._vector("AddCoin: -2147483640 - 100 clamps")["observed"], -2147483648)
        self.assertEqual(self._vector("AddCoin: missing world+0x228 holder skips")["observed"], [None, 1])
        self.assertEqual(self._vector("AddPlayerLimit: forwards +0x60 dword 300")["observed"], [1, 300])
        self.assertEqual(self._vector("AddInitialActiveTrickCount: forwards +0x60 dword 2")["observed"], [1, 2])
        self.assertEqual(self._vector("UnlockDrink: null +0x60 skips")["observed"], 0)
        obs = self._vector("ReduceFamLimit: 7 -> negated edx=-7")["observed"]
        self.assertEqual(obs[0], 1)
        self.assertEqual(obs[2], (-7) & 0xFFFFFFFF)
        self.assertNotEqual(obs[1], 0)
        self.assertEqual(self._vector("ReduceFamLimit: missing owner target")["observed"], 0)

    def test_reward_fade_vectors(self):
        self.assertEqual(self._vector("Reward.slot159 inactive: base tick called")["observed"], [1, 0, 0, 0])
        self.assertEqual(self._vector("Reward.slot159 active mid: elapsed")["observed"], 0.5)
        self.assertEqual(self._vector("Reward.slot159 active mid: fade curve")["observed"], 0.5)
        self.assertEqual(self._vector("Reward.slot159 finish flag 2: progress clamped")["observed"], 1.0)
        self.assertEqual(self._vector("Reward.slot159 finish flag 2: component visibility")["observed"][0][1:], [0, 1])
        self.assertEqual(self._vector("Reward.slot159 finish flag 1: reset called")["observed"], [1, 0])
        self.assertEqual(self._vector("Reward.slot159 invalid component: cancels")["observed"], [0, 0, 0])
        self.assertEqual(self._vector("Reward.slot112 active: slot145 called")["observed"], [[True, 0]])
        self.assertEqual(self._vector("Reward.slot112 inactive: skips reset")["observed"], [0, []])

    def test_io_predicates_and_input_scan(self):
        self.assertEqual(self._vector("IO.CanAcceptInteractInput: no world")["observed"], 1)
        self.assertEqual(self._vector("IO.CanAcceptInteractInput: controller in local set + predicate true")["observed"], 0)
        self.assertEqual(self._vector("IO.CanAcceptInteractInput: controller in local set + predicate false")["observed"], 1)
        self.assertEqual(self._vector("IO.CanAcceptInteractInput: predicate not queried")["observed"], 0)
        self.assertEqual(self._vector("IO.slot235: byte 0x13 not in")["observed"], [None, True])
        self.assertEqual(self._vector("IO.slot235: byte 0x11 in whitelist")["observed"], [0x144DC8FD5, False])
        self.assertEqual(self._vector("IO.slot235: empty array")["observed"], [None, True])

    def test_rabbit_vectors(self):
        self.assertEqual(self._vector("Rabbit live-record: matching live")["observed"], 1)
        self.assertEqual(self._vector("Rabbit live-record: already consumed")["observed"], 0)
        self.assertEqual(self._vector("Rabbit live-record: scanned past consumed")["observed"], 1)
        self.assertEqual(self._vector("Rabbit.slot233 guard: +0x495==1")["observed"], [1, 0, 2, 0x144DCB8BE])
        self.assertEqual(self._vector("Rabbit.slot233: consumed live-record")["observed"], [0, 0, 0x144DCB8BE])
        self.assertEqual(self._vector("Rabbit.slot233 success: stops after base Interacted")["observed"][0:2], [1, 1])
        self.assertEqual(self._vector("Rabbit.slot233 success: stops after base Interacted")["observed"][2], [[True, 0]])
        self.assertEqual(self._vector("Rabbit.slot233 success: timer skipped")["observed"], 0)
        self.assertEqual(self._vector("Rabbit.slot234 enable: base called with bool 1")["observed"], [1])
        self.assertEqual(self._vector("Rabbit.slot234 enable: visibility slot105")["observed"], [0])
        self.assertEqual(self._vector("Rabbit.slot234 enable: clears word +0x495")["observed"], 0)
        self.assertEqual(self._vector("Rabbit.slot234 disable: +0x495 guard NOT cleared")["observed"], 1)
        self.assertEqual(self._vector("Rabbit.slot235: appends +0x420")["observed"][1:], [1, True])
        self.assertEqual(self._vector("Rabbit.slot231 StartFocus: base StartFocus")["observed"], [1, [[True, True, 1.0]]])

    def test_committed_evidence_json_matches(self):
        self.assertTrue(COMMITTED_JSON.is_file())
        committed = json.loads(COMMITTED_JSON.read_text(encoding="utf-8"))
        self.assertTrue(committed["summary"]["all_ok"])
        self.assertEqual(committed["summary"]["vectors_total"], self.payload["summary"]["vectors_total"])
        self.assertEqual(
            [v["name"] for v in committed["vectors"]],
            [v["name"] for v in self.payload["vectors"]],
        )


if __name__ == "__main__":
    unittest.main()
