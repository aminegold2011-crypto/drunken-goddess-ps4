#!/usr/bin/env python3
"""Tests for the p45 agent-44 BCS_GameUserSettings RE artifacts.

Covers:
  * probe reference-model selftest vectors (21 groups / 151 cases);
  * committed analysis JSON schema and content consistency;
  * deterministic byte-for-byte regeneration from the probe module;
  * pinned-exe verification of table entries, call sites, anchors, constants
    and strings when the original Shipping executable is available locally.

Run from the repository root:
    python -m unittest tests/rev/test_p45_agent44_bcs_settings.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE_PATH = ROOT / "tools" / "rev" / "p45_agent44_probe.py"
ANALYSIS_PATH = ROOT / "analysis" / "rev" / "p45_agent44_bcs_settings.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

EXPECTED_TABLE_NAMES = [
    "AdvanceTextReveal",
    "AdvanceTextRevealCount",
    "GetBacchusUserSettings",
    "GetBorderlessRenderResolution",
    "GetFrameRateIndex",
    "GetLookSensitivity",
    "GetLookSensitivityScale",
    "GetMoveKeyPreset",
    "GetMoveKeyPresetIndex",
    "GetQualityIndex",
    "GetSearchFieldOfView",
    "GetSearchMoveSpeedPercent",
    "GetTextRevealIntervalSeconds",
    "GetTextSpeedParam",
    "GetWindowModeIndex",
    "IsLookYInverted",
    "IsSpecialScreenEffectEnabled",
    "RunQualityBenchmark",
    "SetBorderlessRenderResolution",
    "SetFrameRateIndex",
    "SetLookSensitivity",
    "SetLookSensitivityAll",
    "SetLookYInverted",
    "SetLookYInvertedAll",
    "SetMoveKeyPreset",
    "SetMoveKeyPresetByIndex",
    "SetQualityIndex",
    "SetSearchFieldOfView",
    "SetSearchMoveSpeedPercent",
    "SetSpecialScreenEffectEnabled",
    "SetWindowModeIndex",
]

EXPECTED_MODEL_KEYS = [
    "frame_rate_get",
    "frame_rate_set",
    "window_mode_get",
    "window_mode_set_arg",
    "look_sensitivity",
    "quality_index",
    "snap_grid",
    "text_speed_param",
    "text_reveal_step",
    "text_reveal_interval",
    "resolution_percent",
    "scaled_res_pair",
    "resolution_scale",
    "benchmark_multiplier",
    "quality_level_index",
    "benchmark_candidate_pick",
    "preset",
]

EXPECTED_VECTOR_GROUPS = [
    "frame_rate_get",
    "frame_rate_set",
    "window_mode_get",
    "window_mode_set_arg",
    "look_sensitivity",
    "look_sensitivity_set",
    "look_sensitivity_scale",
    "quality_index",
    "snap_grid",
    "text_speed_param",
    "text_reveal_step",
    "text_reveal_interval",
    "resolution_percent",
    "scaled_res_pair",
    "resolution_scale",
    "benchmark_multiplier",
    "quality_level_index",
    "benchmark_candidate_pick",
    "preset",
    "preset_set",
    "clamp_and_min",
]


def _load_probe():
    spec = importlib.util.spec_from_file_location("p45_agent44_probe", PROBE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PROBE = _load_probe()
COMMITTED_BYTES = ANALYSIS_PATH.read_bytes()
COMMITTED = json.loads(COMMITTED_BYTES.decode("utf-8"))


class ProbeSelftestTests(unittest.TestCase):
    def test_vector_groups_and_case_count(self):
        vec = PROBE.build_vectors()
        self.assertEqual(list(vec.keys()), EXPECTED_VECTOR_GROUPS)
        self.assertEqual(len(vec), 21)
        list_cases = sum(len(v) for v in vec.values() if isinstance(v, list))
        self.assertEqual(list_cases, 151)
        self.assertGreaterEqual(list_cases, 150)

    def test_quality_min_is_eleven_ints(self):
        self.assertEqual(PROBE.quality_min_eleven([3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 7]), 1)
        self.assertEqual(PROBE.quality_min_eleven([9, 8, 7, 6, 5, 4, 3, 2, 1, 0, 11]), 0)
        with self.assertRaises(AssertionError):
            PROBE.quality_min_eleven([1, 2, 3])

    def test_pinned_hand_derived_examples(self):
        self.assertEqual(PROBE.frame_rate_set(0), (0, 30.0))
        self.assertEqual(PROBE.frame_rate_set(1), (1, 60.0))
        self.assertEqual(PROBE.frame_rate_set(2), (1, 0.0))
        self.assertEqual(PROBE.frame_rate_set(3), (1, 60.0))
        self.assertEqual(PROBE.frame_rate_set(-1), (1, 60.0))
        self.assertEqual(PROBE.window_mode_get(0), 1)
        self.assertEqual(PROBE.window_mode_get(2), 0)
        self.assertEqual(PROBE.window_mode_set_arg(0), 2)
        self.assertEqual(PROBE.window_mode_set_arg(1), 0)
        self.assertEqual(PROBE.window_mode_set_arg(9), 1)
        self.assertEqual(PROBE.preset_resolve(0, []), 0)
        self.assertEqual(PROBE.preset_resolve(999, [111, 222]), 111)
        self.assertEqual(PROBE.preset_resolve(222, [111, 222]), 222)


class AnalysisJsonTests(unittest.TestCase):
    def test_schema_and_source_binary(self):
        j = COMMITTED
        self.assertEqual(j["schema"], "dgps4.p45_agent44.bcs_settings.v1")
        self.assertEqual(j["task"], "p45")
        self.assertEqual(j["agent"], "agent-44")
        self.assertEqual(j["table_va"], "0x1479065f0")
        self.assertEqual(j["table_count"], 31)
        self.assertEqual(
            j["source_binary"],
            {
                "name": "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
                "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
                "size": 151393064,
                "image_base": "0x140000000",
            },
        )
        self.assertIn("excludes SaveSettings 0x144d19b70", j["scope"])

    def test_table_entries(self):
        table = COMMITTED["table"]
        self.assertEqual(len(table), 31)
        self.assertEqual([e["index"] for e in table], list(range(31)))
        self.assertEqual([e["name"] for e in table], EXPECTED_TABLE_NAMES)
        required = {"index", "name", "thunk", "core", "call_site", "params", "returns", "summary"}
        for i, entry in enumerate(table):
            self.assertTrue(required.issubset(entry.keys()))
            self.assertEqual(entry["thunk"], hex(PROBE.TABLE[i]["thunk"]))
            if entry["name"] in ("IsSpecialScreenEffectEnabled", "SetSpecialScreenEffectEnabled"):
                self.assertIsNone(entry["core"])
                self.assertIsNone(entry["call_site"])
            else:
                self.assertTrue(entry["core"].startswith("0x"))
                self.assertTrue(entry["call_site"].startswith("0x"))
        # 29 direct thunk->core calls, 2 inline implementations
        self.assertEqual(sum(1 for e in table if e["core"]), 29)

    def test_helpers_fields_constants_and_anchors(self):
        self.assertGreaterEqual(len(COMMITTED["helpers"]), 20)
        helper_vas = [h["va"] for h in COMMITTED["helpers"]]
        self.assertEqual(len(helper_vas), len(set(helper_vas)))
        for va in (
            "0x144cec630", "0x1413ee610", "0x144db3da0", "0x144db3e00",
            "0x1428838a0", "0x14289b550", "0x1428832a0", "0x142d7fff0",
            "0x144db3aa0", "0x144db7b40", "0x144db73f0", "0x144db40f0",
            "0x144db3b50", "0x144db3440", "0x144db3710", "0x144db34b0",
            "0x144db6970", "0x144db1bc0",
        ):
            self.assertIn(va, helper_vas)

        self_fields = {f["offset"]: f for f in COMMITTED["self_fields"]}
        self.assertEqual(self_fields["0x124"]["name"], "benchmarkRawScore")
        self.assertEqual(self_fields["0x34..0x5c"]["type"], "int32[11]")
        self.assertEqual(len(COMMITTED["self_fields"]), len({f["offset"] for f in COMMITTED["self_fields"]}))
        self.assertEqual(len(COMMITTED["config_fields"]), len({f["offset"] for f in COMMITTED["config_fields"]}))
        self.assertEqual(len(COMMITTED["constants"]), 13)
        self.assertEqual(len(COMMITTED["string_anchors"]), 4)
        self.assertEqual(len(COMMITTED["anchors"]), 117)
        self.assertEqual(sum(a["insns"] for a in COMMITTED["anchors"]), 803)
        self.assertEqual(sum(len(a["bytes"]) // 2 for a in COMMITTED["anchors"]), 2870)
        self.assertEqual(COMMITTED["anchors"], PROBE.ANCHORS)

    def test_models_and_vectors(self):
        self.assertEqual(list(COMMITTED["models"].keys()), EXPECTED_MODEL_KEYS)
        self.assertIn("min(11 ints", COMMITTED["models"]["quality_index"])
        self.assertEqual(list(COMMITTED["vectors"].keys()), EXPECTED_VECTOR_GROUPS)
        self.assertEqual(COMMITTED["vectors"], json.loads(json.dumps(PROBE.build_vectors())))

    def test_embedded_verification(self):
        v = COMMITTED["verification"]
        self.assertIsNotNone(v)
        self.assertTrue(v["ok"])
        self.assertEqual(v["errors"], [])
        self.assertEqual(v["sha256"], PROBE.EXE_SHA256)
        self.assertEqual(v["size"], PROBE.EXE_SIZE)
        self.assertEqual(v["table_entries_verified"], 31)
        self.assertEqual(v["table_entries_expected"], 31)
        self.assertEqual(v["post_table_class_string"], "BCS_GameUserSettings")
        self.assertEqual(v["call_sites_verified"], 29)
        self.assertEqual(v["call_sites_expected"], 29)
        self.assertEqual(v["anchors_verified"], 117)
        self.assertEqual(v["anchors_expected"], 117)
        self.assertEqual(v["constants_verified"], 13)
        self.assertEqual(v["constants_expected"], 13)
        self.assertEqual(v["strings_verified"], 4)
        self.assertEqual(v["strings_expected"], 4)
        self.assertEqual(len(v["table"]), 31)
        for live, committed in zip(v["table"], COMMITTED["table"]):
            for key in ("index", "name", "thunk", "core", "call_site"):
                self.assertEqual(live[key], committed[key])
            self.assertTrue(live["name_ptr"].startswith("0x"))


class DeterminismTests(unittest.TestCase):
    def test_byte_for_byte_regeneration(self):
        regenerated = json.dumps(PROBE.build_analysis(COMMITTED["verification"]), indent=1) + "\n"
        self.assertEqual(
            hashlib.sha256(regenerated.encode("utf-8")).hexdigest(),
            hashlib.sha256(COMMITTED_BYTES).hexdigest(),
        )
        self.assertEqual(regenerated.encode("utf-8"), COMMITTED_BYTES)


def _pinned_exe_status():
    exe = Path(os.environ.get("DGPS4_ORIGINAL_EXE", str(DEFAULT_EXE)))
    if not exe.is_file():
        return None, f"pinned original exe not present at {exe}"
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    if digest != PROBE.EXE_SHA256:
        return None, f"exe sha256 mismatch: {digest}"
    return exe, None


PINNED_EXE, PINNED_SKIP = _pinned_exe_status()


class PinnedExeTests(unittest.TestCase):
    @unittest.skipIf(PINNED_EXE is None, PINNED_SKIP or "pinned exe unavailable")
    def test_verify_exe_matches_committed_verification(self):
        res = PROBE.verify_exe(PINNED_EXE)
        self.assertTrue(res["ok"], res["errors"])
        self.assertEqual(res["table_entries_verified"], 31)
        self.assertEqual(res["call_sites_verified"], 29)
        self.assertEqual(res["anchors_verified"], 117)
        self.assertEqual(res["constants_verified"], 13)
        self.assertEqual(res["strings_verified"], 4)
        live = {k: v for k, v in res.items() if k != "exe"}
        committed = {k: v for k, v in COMMITTED["verification"].items() if k != "exe"}
        self.assertEqual(live, committed)

    @unittest.skipIf(PINNED_EXE is None, PINNED_SKIP or "pinned exe unavailable")
    def test_write_analysis_regeneration_matches(self):
        verification = PROBE.verify_exe(PINNED_EXE)
        data = PROBE.build_analysis(verification)
        text = json.dumps(data, indent=1) + "\n"
        self.assertEqual(text.encode("utf-8"), COMMITTED_BYTES)


if __name__ == "__main__":
    unittest.main(verbosity=2)
