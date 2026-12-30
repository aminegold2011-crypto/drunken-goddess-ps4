#!/usr/bin/env python3
"""Integrity and determinism tests for the p18 agent-33 animation audit.

Run from the repository root:

  python tests/ui/test_p18_agent33_animation_audit.py -v

Reads only committed repository files (analysis/ui/layouts/widgets/**,
analysis/ui/runtime/p18_agent33_animation_audit.json,
tools/ui/p18_agent33_animation_audit.py). No original game files are needed.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SCRIPT = REPO_ROOT / "tools" / "ui" / "p18_agent33_animation_audit.py"
EVIDENCE = REPO_ROOT / "analysis" / "ui" / "runtime" / "p18_agent33_animation_audit.json"


def load_module():
    spec = importlib.util.spec_from_file_location("p18_agent33_animation_audit", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class P18Agent33AnimationAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_module()
        cls.text = EVIDENCE.read_text(encoding="utf-8")
        cls.audit = json.loads(cls.text)
        cls.fresh = cls.mod.build_audit(REPO_ROOT)

    def test_evidence_file_matches_fresh_audit_and_script_check(self):
        self.assertEqual(self.mod.render(self.fresh), self.text)
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "check", "--repo", str(REPO_ROOT)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("OK:", proc.stdout)

    def test_schema_and_inventory_counts(self):
        a = self.audit
        self.assertEqual(a["schema"], "dgps4.p18.agent33.animation_audit/1")
        self.assertEqual(a["layouts"], 101)
        self.assertEqual(a["widgets"], 1028)
        self.assertEqual(a["animated_layouts"], 33)
        self.assertEqual(len(a["animated_layout_names"]), 33)
        self.assertEqual(a["animations"], 77)
        self.assertEqual(a["bindings"], 139)
        self.assertEqual(
            a["empty_animations"], [{"asset": "WB_Coin", "animation": "Out_INST"}]
        )
        self.assertEqual(
            a["track_classes"],
            {
                "MovieScene2DTransformTrack": 83,
                "MovieSceneByteTrack": 3,
                "MovieSceneFloatTrack": 97,
            },
        )
        self.assertEqual(
            a["float_properties"], {"BlurStrength": 3, "RenderOpacity": 94}
        )
        self.assertEqual(a["opacity_tracks"], 94)
        self.assertEqual(a["blur_strength_tracks_count"], 3)
        self.assertEqual(a["transform_sections"], 83)
        self.assertEqual(a["visibility_tracks_count"], 3)

    def test_scale_only_transform_sections_are_the_7_known_tracks(self):
        entries = self.audit["scale_only_transform_sections"]["entries"]
        self.assertEqual(len(entries), 7)
        keys = {(e["asset"], e["animation"], e["widget"]) for e in entries}
        self.assertEqual(
            keys,
            {
                ("WB_Common_Frame", "FadeIn_INST", "Frame"),
                ("WB_Common_Frame", "FadeOut_INST", "Frame"),
                ("WB_GameMenu", "In_INST", "WB_Common_Frame"),
                ("WB_GameMenu", "Out_INST", "Root"),
                ("WB_GameOver", "FadeIn_INST", "Frame"),
                ("WB_GameOver", "FadeOut_INST", "Frame"),
                ("WB_MainGame_SkillCard_Draw", "ChangeToCard_INST", "Image"),
            },
        )
        for e in entries:
            self.assertEqual(e["channels"], ["Scale"])
        skill = next(e for e in entries if e["asset"] == "WB_MainGame_SkillCard_Draw")
        self.assertEqual(skill["scale_x_first_last"], [1.39, 1.0])
        self.assertEqual(skill["scale_y_first_last"], [0.4, 1.0])
        self.assertEqual(skill["scale_x_keys"], 10)
        self.assertEqual(skill["interp"], ["RCIM_Constant"])
        self.assertEqual(
            self.audit["transform_channel_combos"],
            {"Scale": 7, "Translation": 32, "Translation+Rotation+Scale+Shear": 44},
        )
        self.assertEqual(
            self.audit["transform_channel_presence"],
            {"Rotation": 44, "Scale": 51, "Shear": 44, "Translation": 76},
        )

    def test_single_channel_transform_curve(self):
        self.assertEqual(
            self.audit["single_channel_transform_curves"],
            [
                {
                    "asset": "WB_MainGame_SkillCard",
                    "animation": "Error_INST",
                    "widget": "Overlay_13",
                    "class": "MovieScene2DTransformTrack",
                    "channel": "Translation",
                    "channels_in_group": 1,
                }
            ],
        )

    def test_root_userwidget_bindings_14_remapped(self):
        self.assertEqual(self.audit["root_userwidget_bindings"]["count"], 14)
        self.assertEqual(self.audit["unresolvable_track_targets"], [])
        entries = self.audit["root_userwidget_bindings"]["entries"]
        self.assertEqual(len(entries), 14)
        pairs = {(e["asset"], e["animation"], e["binding_widget_name"], e["mapped_widget"]) for e in entries}
        self.assertIn(("WB_Title", "FadeOut_INST", "WB_Title_C_67", "Root"), pairs)
        self.assertIn(("WB_AutoSaveToast", "In_INST", "WB_AutoSaveToast", "Root"), pairs)
        self.assertIn(
            ("WB_SearchLevelRoundBanner", "In_INST", "WB_SearchLevelRoundBanner", "Root"),
            pairs,
        )
        self.assertIn(("WB_Choise", "FadeOut_INST", "WB_Choise_C_3", "CanvasPanel_12"), pairs)
        self.assertIn(("WB_Coin", "In_INST", "WB_Coin_C_12", "Overlay_24"), pairs)
        # Every raw binding name differs from its mapped widget node name.
        for e in entries:
            self.assertNotEqual(e["binding_widget_name"], e["mapped_widget"])

    def test_render_opacity_on_base_zero_widgets(self):
        rz = self.audit["render_opacity_on_base_zero"]
        self.assertEqual(rz["track_count"], 12)
        self.assertEqual(rz["distinct_widgets"], 8)
        keys = {(e["asset"], e["animation"], e["widget"]) for e in rz["entries"]}
        self.assertIn(("WB_Title", "BlackIn_INST", "Black"), keys)
        self.assertIn(("WB_Boot", "Start_INST", "Fam"), keys)
        self.assertIn(("WB_Boot", "Start_INST", "Attention"), keys)
        self.assertIn(("WB_GameMenu", "Exit_INST", "ExitFade"), keys)
        self.assertIn(("WB_MainGame_RunSkill", "Start_INST", "Dark"), keys)
        self.assertIn(("WB_MainGame_RunSkill", "Start_Full_INST", "Dark"), keys)
        self.assertIn(("WB_MainGame_RunSkill", "Finish_INST", "Dark"), keys)
        self.assertIn(("WB_MainGame_RunSkill", "Finish_INST", "DarkFade"), keys)
        self.assertIn(("WB_MainGame_RunSkill", "Fade_INST", "DarkFade"), keys)
        self.assertIn(("WB_MainGame_SelectGlassGuide", "In_INST", "Overlay_Root"), keys)
        self.assertIn(("WB_MainGame_SelectGlassGuide", "Out_INST", "Overlay_Root"), keys)
        self.assertIn(("WB_MainGame_DialogueText", "WaitLoop_INST", "Image_WaitNext"), keys)
        for e in rz["entries"]:
            self.assertEqual(e["base_render_opacity"], 0.0)
            self.assertTrue(e["curves"])
            curve = e["curves"][0]
            self.assertGreaterEqual(curve["max"], 0.3)
            self.assertLessEqual(curve["max"], 1.0)

    def test_blur_strength_and_visibility_tracks(self):
        blur = self.audit["blur_strength_tracks"]
        self.assertEqual(len(blur), 3)
        self.assertTrue(all(b["asset"] == "WB_MainGame_RunSkill" for b in blur))
        self.assertTrue(all(b["widget"] == "BackgroundBlur_27" for b in blur))
        self.assertEqual(
            {b["animation"]: b["curves"][0]["values"] for b in blur},
            {
                "Start_Full_INST": [0.0, 3.5, 3.5, 0.0],
                "Start_INST": [0.0, 3.5, 3.5],
                "Finish_INST": [3.5, 0.0],
            },
        )
        vis = self.audit["visibility_tracks"]
        self.assertEqual(len(vis), 3)
        summary = {
            (v["asset"], v["animation"], v["widget"]): v["curves"][0]["values"]
            for v in vis
        }
        self.assertEqual(
            summary,
            {
                ("WB_Coin", "ShowChangeValue_INST", "Money_text_ChangeValue"): [4],
                ("WB_InteractInputButton", "FadeIn_INST", "Overlay_31"): [3],
                ("WB_InteractInputButton", "FadeOut_INST", "Overlay_31"): [4, 1],
            },
        )

    def test_shear_and_interpolation_metadata(self):
        self.assertEqual(
            self.audit["shear"],
            {
                "sections_with_shear_channel": 44,
                "nonzero_key_values": 0,
                "widgets_with_nonzero_render_transform_shear_properties": 0,
                "widgets_with_render_transform": 89,
                "renderer_support": "RenderTransformData in src/ui/runtime/ui_types.h has no shear fields; all recovered values are 0",
            },
        )
        interp = self.audit["interpolation"]
        self.assertEqual(interp["keys_total"], 829)
        self.assertEqual(
            interp["interp_modes"],
            {"RCIM_Constant": 20, "RCIM_Cubic": 783, "RCIM_Linear": 22},
        )
        self.assertEqual(interp["tangent_modes"], {"RCTM_Auto": 825})
        self.assertEqual(interp["keys_with_tangent_fields"], 23)
        self.assertEqual(
            interp["easing_refs"],
            {"ease_in:EaseInFunction": 183, "ease_out:EaseOutFunction": 183},
        )
        self.assertEqual(self.audit["tick_resolution"], {"channels": 485, "values": {"60000": 485}})
        self.assertEqual(
            self.audit["playback_range"]["bounds"], {"Inclusive->Exclusive": 77}
        )
        self.assertEqual(self.audit["playback_range"]["min_ticks"], 6001)
        self.assertEqual(self.audit["playback_range"]["max_ticks"], 330001)

    def test_deterministic_bytes(self):
        first = self.mod.render(self.mod.build_audit(REPO_ROOT))
        second = self.mod.render(self.mod.build_audit(REPO_ROOT))
        self.assertEqual(first, second)
        sha = hashlib.sha256(first.encode("utf-8")).hexdigest()
        self.assertEqual(
            sha,
            "1b3fd0c3d1fe7d02e29817863fb17e59ee3c0c7bbf038a634431d751ad55e040",
        )


if __name__ == "__main__":
    unittest.main()
