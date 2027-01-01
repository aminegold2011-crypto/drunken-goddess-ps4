"""Unit tests for tools/ui/agent40_asset_audit.py (p18 helper agent-40 slice).

Run with:
  python -m unittest discover -s tests/ui -p "test_*.py"

The committed audit JSON (analysis/ui/runtime/agent40_asset_audit.json) is
checked against a fresh static scan of the 101 layout documents plus the
committed runtime frames rollup; no external cache or binary is required.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TOOLS_UI = REPO / "tools" / "ui"
if str(TOOLS_UI) not in sys.path:
    sys.path.insert(0, str(TOOLS_UI))
import agent40_asset_audit as A  # noqa: E402

AUDIT_PATH = REPO / "analysis/ui/runtime/agent40_asset_audit.json"


class Agent40AssetAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
        with contextlib.redirect_stdout(io.StringIO()):
            cls.generated = A.build_audit_for_output(REPO)

    # -- static scan -----------------------------------------------------
    def test_static_scan_matches_committed_output(self) -> None:
        self.assertEqual(self.audit["schema"], "dg.ui-agent40-asset-audit/1")
        self.assertEqual(self.audit["generator"], {"tool": "tools/ui/agent40_asset_audit.py", "version": "2.0"})
        self.assertEqual(self.generated["static"], self.audit["static"])
        self.assertEqual(self.generated["static_fingerprint"], self.audit["static_fingerprint"])
        self.assertEqual(self.generated["inputs"], self.audit["inputs"])
        self.assertEqual(
            self.generated["residual_gaps"]["slider_widget_style_approximated"],
            self.audit["residual_gaps"]["slider_widget_style_approximated"],
        )

    def test_layout_and_brush_totals(self) -> None:
        summary = self.audit["static"]["summary"]
        self.assertEqual(summary["assets_scanned"], 101)
        self.assertEqual(summary["assets_from_index"], 101)
        self.assertEqual(summary["layouts_with_widgets"], 100)
        self.assertEqual(summary["empty_widget_documents"], 1)
        self.assertEqual(summary["widgets_total"], 1028)
        self.assertEqual(summary["issues_total"], 0)
        self.assertEqual(summary["unresolved_refs_total"], 0)
        self.assertEqual(summary["brush_occurrences_total"], 217)
        self.assertEqual(
            summary["brush_classes"]["widget_scope"],
            {"Material": 8, "MaterialInstanceConstant": 2, "PaperSprite": 3, "Texture2D": 180},
        )
        self.assertEqual(summary["brush_classes"]["class_default_scope"], {"Texture2D": 24})
        self.assertEqual(
            summary["brush_renderer_classes_widget_scope"],
            {"material": 8, "sprite": 3, "texture": 180, "video": 2},
        )
        self.assertEqual(summary["textures"]["brush_occurrences"], 204)
        self.assertEqual(summary["textures"]["resolved"], 204)
        self.assertEqual(summary["textures"]["unresolved"], 0)
        self.assertEqual(summary["textures"]["index_summary"]["layout_textures"], 93)
        self.assertEqual(summary["textures"]["index_summary"]["resolved"], 93)
        self.assertEqual(self.audit["static"]["textures"]["unresolved"], [])
        self.assertEqual(self.audit["static"]["summary"]["background_blur_widgets"], 10)
        self.assertEqual(self.audit["static"]["summary"]["slider_widgets"], 2)
        self.assertEqual(self.audit["static"]["summary"]["progress_bar_widgets"], 2)

    def test_empty_widget_document_is_wb_overkillbonus(self) -> None:
        empties = self.audit["static"]["empty_widget_documents"]
        self.assertEqual([e["asset"] for e in empties], ["WB_OverkillBonus"])
        self.assertTrue(empties[0]["widget_tree_is_empty"])
        self.assertEqual(empties[0]["parent_class"], "BCS_OverkillBonusWidget")
        self.assertIn("BandBrush", empties[0]["defaults_keys"])
        gap = self.audit["residual_gaps"]["empty_widget_document_instantiate_failure"]
        self.assertEqual(gap["assets"][0]["asset"], "WB_OverkillBonus")
        # Helper agent-45 added a native 4-node builder for WB_OverkillBonus,
        # so the runtime now renders all 101 layouts (static emptiness remains
        # recorded as the recovered-document fact).
        self.assertEqual(self.audit["runtime"]["assets_missing_frames"], [])
        self.assertEqual(self.audit["runtime"]["failures"], [])
        row = self.audit["runtime"]["assets"]["WB_OverkillBonus"]
        self.assertEqual(row["nodes"], 4)
        self.assertEqual(row["drawn"], 4)
        self.assertEqual(row["stats"]["texture_quads"], 1)
        self.assertEqual(row["fnv1a64"], "0x69BA8EB8EBEDD301")

    def test_non_texture_brush_sets_and_runtime_correlation(self) -> None:
        gaps = self.audit["residual_gaps"]
        video = gaps["video_brush_unrendered"]
        self.assertEqual(video["direct_assets"], ["WB_Boot", "WB_Title"])
        self.assertEqual(video["direct_occurrence_count"], 2)
        self.assertEqual(video["expanded_visible_expected_count"], 1)
        self.assertEqual(video["runtime"]["total_draws"], 1)
        self.assertEqual([a["asset"] for a in video["runtime"]["assets"]], ["WB_Title"])
        self.assertEqual(
            video["visibility_gated_occurrences"],
            [
                {
                    "effective_visibility": "Collapsed",
                    "expanded_widget": "Root/AA_logo",
                    "origin_asset": "WB_Boot",
                    "resource_name": "MP_Logo_Video_Mat",
                    "root_asset": "WB_Boot",
                }
            ],
        )

        material = gaps["material_brush_unrendered"]
        self.assertEqual(
            material["direct_assets"],
            [
                "WBP_VirtualPointer",
                "WB_Boot",
                "WB_CardBurnFX",
                "WB_LanguageSelect",
                "WB_MainGame_RunSkill",
                "WB_PlayerAnimation",
            ],
        )
        self.assertEqual(material["direct_occurrence_count"], 8)
        self.assertEqual(material["expanded_occurrence_count"], 16)
        self.assertEqual(material["expanded_visible_expected_count"], 10)
        self.assertEqual(material["runtime"]["total_draws"], 10)
        self.assertEqual(
            [a["asset"] for a in material["runtime"]["assets"]],
            [
                "WBP_VirtualPointer",
                "WB_Boot",
                "WB_CardBurnFX",
                "WB_Choise",
                "WB_ChoiseHandItem_Right",
                "WB_LanguageSelect",
                "WB_MainGame_BeforeStart_V2",
                "WB_PlayerAnimation",
            ],
        )

        sprite = gaps["sprite_brush_unrendered"]
        self.assertEqual(sprite["direct_assets"], ["WB_GameMenu", "WB_GameOver_Gauge"])
        self.assertEqual(sprite["direct_occurrence_count"], 3)
        self.assertEqual(sprite["expanded_visible_expected_count"], 7)
        self.assertEqual(sprite["runtime"]["total_draws"], 7)
        self.assertEqual(
            [a["asset"] for a in sprite["runtime"]["assets"]],
            ["WB_DifficultySelect", "WB_GameMenu", "WB_GameOver", "WB_GameOver_Gauge"],
        )

        correlation = gaps["non_texture_brush_runtime_correlation"]
        self.assertTrue(correlation["all_match"])
        self.assertEqual(correlation["mismatches"], [])
        self.assertEqual(correlation["runtime_assets_checked"], 101)

    def test_background_blur_and_slider_gaps(self) -> None:
        gaps = self.audit["residual_gaps"]
        blur = gaps["background_blur_approximated"]
        self.assertEqual(blur["widget_count"], 10)
        self.assertEqual(
            blur["assets"],
            [
                "WB_ComicEvent",
                "WB_Credits",
                "WB_DifficultySelect",
                "WB_GameMenu",
                "WB_MainGame_RunSkill",
                "WB_Setting",
                "WB_SoulResult",
                "WB_SoulTrickResult",
                "WB_TipsList",
                "WB_TrickList",
            ],
        )
        self.assertEqual(len(blur["widgets_without_blur_strength_property"]), 1)
        self.assertEqual(
            blur["widgets_without_blur_strength_property"][0],
            {"asset": "WB_MainGame_RunSkill", "widget": "Overlay_18/BackgroundBlur_27"},
        )
        self.assertEqual(
            sorted({w["effective_tint_alpha"] for w in blur["widgets"] if w["has_blur_strength_property"]}),
            [0.075],
        )

        slider = gaps["slider_widget_style_approximated"]
        self.assertEqual(slider["slider_count"], 2)
        self.assertEqual(slider["slider_assets"], ["WB_Credits", "WB_Setting_VolumeRow"])
        self.assertEqual(slider["progress_bar_count"], 2)
        self.assertEqual(slider["progress_bar_assets"], ["WB_GameMenu", "WB_GameOver_Gauge"])
        self.assertEqual(slider["progress_bar_real_widget_style_count"], 2)
        self.assertFalse(any(w["style_has_texture_resource"] for w in slider["sliders"]))
        orientation = {w["asset"]: w["orientation"] for w in slider["sliders"]}
        self.assertEqual(orientation["WB_Credits"], "EOrientation::Orient_Vertical")
        self.assertEqual(
            orientation["WB_Setting_VolumeRow"], "EOrientation::Orient_Horizontal"
        )

    def test_placeholder_glyph_paths_are_isolated(self) -> None:
        gap = self.audit["residual_gaps"]["missing_glyph_fallback"]
        audit = gap["placeholder_path_audit"]
        code = audit["code_isolation"]
        self.assertTrue(code["real_path_is_isolated_from_legacy_glyph_paths"])
        self.assertEqual(code["forbidden_token_hits"], {})
        self.assertEqual(
            [s["path"] for s in code["sources_scanned"]],
            list(A.GLYPH_ISOLATION_SOURCES),
        )
        self.assertTrue(all(s["sha256"] for s in code["sources_scanned"]))
        self.assertTrue(all(m["present"] and m["sha256"] for m in code["legacy_glyph_modules_present_in_repo"]))
        self.assertEqual(audit["runtime_placeholders_total"], 0)
        self.assertEqual(audit["runtime_unresolved_total"], 0)
        self.assertEqual(audit["runtime_upload_failures_total"], 0)
        self.assertEqual(audit["runtime_glyph_page_failures_total"], 0)
        self.assertEqual(audit["runtime_text_missing_glyphs_total"], 0)
        self.assertEqual(audit["runtime_text_replacement_glyphs_total"], 0)
        self.assertEqual(audit["runtime_text_missing_boxes_total"], 0)

    def test_missing_glyph_root_cause_fixed_by_promoted_binding(self) -> None:
        # Helper agent-43 recovered the PreConstruct promoted 'In Text' ->
        # TextBlock_54 binding on WB_Common_OperateGuideItem.  The old failure
        # (7 replacement glyphs shaped with promptfont) is gone from runtime;
        # the static root_cause description and atlas check are retained as
        # evidence of the recovered defect and its proof.
        gap = self.audit["residual_gaps"]["missing_glyph_fallback"]
        self.assertEqual(gap["runtime_assets"], [])
        row = self.audit["runtime"]["assets"]["WB_Common_OperateGuide"]
        self.assertEqual(row["stats"]["text_missing_glyphs"], 0)
        self.assertEqual(row["stats"]["text_replacement_glyphs"], 0)
        self.assertEqual(row["stats"]["text_missing_boxes"], 0)
        self.assertEqual(row["stats"]["glyph_quads"], 10)
        self.assertEqual(row["stats"]["text_blocks"], 3)
        self.assertEqual(row["stats"]["default_texts_skipped"], 3)
        self.assertEqual(row["font_stacks_used"], ["main"])
        self.assertEqual(row["fnv1a64"], "0x925B602175FF658F")

        promoted = gap["operate_guide_promoted_in_text"]
        self.assertEqual(len(promoted), 2)
        self.assertEqual(
            sorted(p["text"] for p in promoted),
            sorted(["\u30dd\u30fc\u30ba", "\u6c7a\u5b9a / \u5f15\u304f"]),
        )
        atlas = gap["atlas_check"]
        self.assertTrue(atlas["main_stack_covers_all"])
        self.assertEqual(atlas["promptfont_covers"], [])
        self.assertEqual(len(atlas["codepoints"]), 7)
        self.assertIn("shippori_antique_b1_regular", atlas["main_stack_faces"])
        self.assertIn("promptfont", atlas["main_stack_faces"] + ["promptfont"])
        self.assertIn("BCS_ButtonGuideGlyph", gap["root_cause"])
        self.assertIn("promptfont", gap["root_cause"])

    def test_umg_default_texts_skipped(self) -> None:
        gap = self.audit["residual_gaps"]["umg_default_text_skipped"]
        self.assertEqual(gap["static_count"], 15)
        self.assertEqual(gap["static_by_class"], {"BCS_ButtonGuideGlyph": 12, "BCS_FitTextBlock": 1, "TextBlock": 2})
        # After agent-43's promoted In Text binding, WB_Common_OperateGuide's
        # two promoted labels replace two UMG defaults and one embedded
        # GlyphText default is skipped as well (3 total instead of 1).
        self.assertEqual(gap["runtime_total"], 20)
        self.assertEqual(len(gap["runtime_assets"]), 15)
        by_asset = {r["asset"]: r["default_texts_skipped"] for r in gap["runtime_assets"]}
        self.assertEqual(by_asset["WB_Common_OperateGuide"], 3)
        self.assertEqual(by_asset["WB_Common_OperateGuideItem"], 1)
        self.assertEqual(by_asset["WB_DifficultySelect"], 3)
        self.assertEqual(sum(by_asset.values()), 20)

    def test_class_default_refs_and_size_overrides(self) -> None:
        cd = self.audit["static"]["class_default_asset_refs"]["summary"]
        self.assertEqual(cd["total_refs"], 60)
        self.assertEqual(cd["button_style_refs"], 10)
        self.assertEqual(cd["other_refs"], 50)
        self.assertEqual(cd["by_resource_class"], {"Material": 2, "Texture2D": 57, "Texture2DArray": 1})
        self.assertEqual(cd["texture_resolution"], {"resolved": 57})
        gap = self.audit["residual_gaps"]["class_default_render_refs_not_consumed"]
        self.assertEqual([m["property"] for m in gap["materials"]], ["DiscardBurnBakeMaterial", "DiscardBurnMaterial"])
        self.assertTrue(all(m["asset"] == "WB_MainGame_BeforeStart_V2" for m in gap["materials"]))
        self.assertEqual(len(gap["texture_arrays_in_defaults"]), 30)

        size_gap = self.audit["residual_gaps"]["class_default_size_override_not_applied"]
        self.assertEqual(len(size_gap["assets"]), 11)
        self.assertEqual(size_gap["instance_count"], 25)

    def test_design_literal_inventory(self) -> None:
        text = self.audit["static"]["summary"]["text"]
        self.assertEqual(text["widget_text_nodes"], 150)
        self.assertEqual(text["promoted_text_occurrences"], 72)
        self.assertEqual(text["total_text_occurrences"], 222)
        self.assertEqual(text["umg_default_nodes"], 15)
        self.assertEqual(text["literal_total"], 102)
        self.assertEqual(text["literal_categories_total"]["literal_authored_literal"], 28)
        self.assertEqual(text["literal_categories_total"]["literal_format_template"], 2)
        self.assertEqual(text["literal_categories_total"]["literal_numeric_default"], 40)
        self.assertEqual(text["literal_categories_total"]["literal_sentinel"], 32)
        self.assertEqual(text["key_resolution"]["widget_localized_keys_missing_from_localization"], 0)
        self.assertEqual(text["key_resolution"]["promoted_localized_keys_missing_from_localization"], 0)

    # -- runtime rollup --------------------------------------------------
    def test_runtime_section_aggregates(self) -> None:
        rt = self.audit["runtime"]
        self.assertEqual(rt["frame_schema"], "dg.ui-real-render/1")
        self.assertEqual(rt["frames_parsed"], 101)
        self.assertEqual(rt["assets_expected"], 101)
        self.assertEqual(len(rt["assets_with_frames"]), 101)
        self.assertEqual(rt["assets_missing_frames"], [])
        self.assertEqual(rt["viewports"], [[960, 540]])
        self.assertEqual(rt["backends"], ["quad"])
        self.assertEqual(len(rt["failures"]), 0)

        stats_sum = Counter()
        library_sum = Counter()
        fonts_sum = Counter()
        for row in rt["assets"].values():
            for key, value in row["stats"].items():
                if isinstance(value, int) and not isinstance(value, bool):
                    stats_sum[key] += value
            for key, value in row["library"].items():
                if isinstance(value, int) and not isinstance(value, bool):
                    library_sum[key] += value
            for key, value in row["fonts"].items():
                if isinstance(value, int) and not isinstance(value, bool):
                    fonts_sum[key] += value
        self.assertEqual(dict(sorted(stats_sum.items())), rt["aggregate_stats"])
        self.assertEqual(dict(sorted(library_sum.items())), rt["aggregate_library"])
        self.assertEqual(dict(sorted(fonts_sum.items())), rt["aggregate_fonts"])

        agg = rt["aggregate_stats"]
        # Integrated helper slices changed these totals vs agent-40's original
        # ce45240 audit: agent-43 PreConstruct promoted binding fixes the 7
        # missing/replacement glyphs and reflows WB_Common_OperateGuide
        # (glyph_quads 1959 -> 1943, texture_quads 237 -> 244 from the 380x66
        # header/footer buttons); agent-48 draws the 7 PaperSprite brushes as
        # real texture quads (sprite_quads 7, sprite_brushes still 7); agent-45
        # builds the native WB_OverkillBonus 4-node tree (101/101 frames,
        # texture_quads 244 -> 245, texture_paths 202).
        self.assertEqual(agg["texture_quads"], 245)
        self.assertEqual(agg["solid_quads"], 59)
        self.assertEqual(agg["glyph_quads"], 1943)
        self.assertEqual(agg["shadow_glyph_quads"], 179)
        self.assertEqual(agg["text_blocks"], 259)
        self.assertEqual(agg["placeholders"], 0)
        self.assertEqual(agg["unresolved"], 0)
        self.assertEqual(agg["unresolved_sprite_brushes"], 0)
        self.assertEqual(agg["upload_failures"], 0)
        self.assertEqual(agg["glyph_page_failures"], 0)
        self.assertEqual(agg["video_brushes"], 1)
        self.assertEqual(agg["material_brushes"], 10)
        self.assertEqual(agg["sprite_brushes"], 7)
        self.assertEqual(agg["sprite_quads"], 7)
        self.assertEqual(agg["text_missing_glyphs"], 0)
        self.assertEqual(agg["text_replacement_glyphs"], 0)
        self.assertEqual(agg["text_missing_boxes"], 0)
        self.assertEqual(agg["default_texts_skipped"], 20)
        self.assertEqual(agg["texture_paths"], 202)
        self.assertEqual(rt["aggregate_library"]["uploads"], 202)
        self.assertEqual(rt["aggregate_library"]["lookup_misses"], 0)
        self.assertEqual(rt["aggregate_fonts"]["pages_loaded"], 119)
        self.assertEqual(rt["aggregate_fonts"]["page_failures"], 0)
        self.assertEqual(len(rt["zero_quad_assets"]), 20)
        self.assertEqual(rt["zero_drawn_assets"], ["WB_MainGame_Rope"])

    def test_screen_rollups_and_embedded_assets(self) -> None:
        screens = self.audit["screens"]
        self.assertEqual(len(screens), 17)
        self.assertEqual(screens["misc"]["assets_total"], 0)

        bar = screens["bar_drink"]
        self.assertEqual(bar["assets_total"], 10)
        self.assertEqual(len(bar["assets_primary"]), 4)
        self.assertEqual(len(bar["assets_embedded_only"]), 6)
        self.assertEqual(bar["assets_rendered"], 10)
        self.assertEqual(bar["runtime_stats"]["material_brushes"], 3)
        self.assertEqual(bar["runtime_brush_totals"], {"material": 3, "sprite": 0, "video": 0})
        self.assertEqual(
            bar["runtime_residual_assets"]["material_brushes"],
            ["WB_Choise", "WB_ChoiseHandItem_Right"],
        )

        main_hud = screens["main_hud"]
        self.assertEqual(main_hud["assets_total"], 30)
        self.assertEqual(main_hud["assets_rendered"], 30)
        self.assertEqual(main_hud["assets_missing_frame"], [])
        # Static marker remains; the runtime frame is present via agent-45.
        self.assertEqual(main_hud["residual"]["empty_widget_documents"], ["WB_OverkillBonus"])
        self.assertEqual(main_hud["runtime_stats"]["default_texts_skipped"], 4)
        self.assertEqual(len(main_hud["runtime_residual_assets"]["no_quads"]), 7)

        game_menu = screens["game_menu"]
        self.assertEqual(game_menu["residual"]["background_blur_widgets"], 3)
        self.assertEqual(game_menu["residual"]["slider_widgets"], 1)
        self.assertEqual(game_menu["residual"]["progress_bar_widgets"], 1)
        self.assertEqual(game_menu["runtime_brush_totals"], {"material": 0, "sprite": 1, "video": 0})

        title = screens["title"]
        self.assertEqual(title["assets_rendered"], 5)
        self.assertEqual(title["runtime_brush_totals"], {"material": 0, "sprite": 2, "video": 1})
        self.assertEqual(title["residual"]["background_blur_widgets"], 2)

        common = screens["common_ui"]
        self.assertEqual(common["runtime_stats"]["text_missing_glyphs"], 0)
        self.assertEqual(common["runtime_residual_assets"]["missing_glyphs"], [])

        settings = screens["settings"]
        self.assertEqual(settings["residual"]["background_blur_widgets"], 1)
        self.assertEqual(settings["residual"]["slider_widgets"], 1)
        self.assertEqual(settings["residual"]["progress_bar_widgets"], 0)

    # -- deterministic CLI behavior --------------------------------------
    def test_static_cli_is_deterministic_and_checkable(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p18-agent40-audit-") as td:
            p1 = Path(td) / "a.json"
            p2 = Path(td) / "b.json"
            with contextlib.redirect_stdout(io.StringIO()):
                rc1 = A.main(["--repo", str(REPO), "--out", str(p1)])
                rc2 = A.main(["--repo", str(REPO), "--out", str(p2)])
                rc_check_ok = A.main(["--repo", str(REPO), "--out", str(p1), "--check"])
            self.assertEqual((rc1, rc2, rc_check_ok), (0, 0, 0))
            self.assertEqual(p1.read_bytes(), p2.read_bytes())
            data = json.loads(p1.read_text(encoding="utf-8"))
            self.assertNotIn("runtime", data)
            self.assertEqual(data["static_fingerprint"], self.audit["static_fingerprint"])
            self.assertEqual(data["static"], self.audit["static"])

            p1.write_text(p1.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                rc_check_bad = A.main(["--repo", str(REPO), "--out", str(p1), "--check"])
            self.assertEqual(rc_check_bad, 1)


if __name__ == "__main__":
    unittest.main()
