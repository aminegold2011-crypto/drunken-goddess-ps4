#!/usr/bin/env python3
"""Unit tests for the p34 helper resolution/frame-pacing/buffer-budget model.

Tool under test: tools/ps4/perf/p34_resolution_budget.py
Committed evidence checked: analysis/perf/p34_agent34_resolution_budget.{json,md},
analysis/perf/p34_agent34_frame_samples.json,
analysis/perf/p34_agent34_resolution_samples.json.

Run from the repository root:

  python tests/ps4/test_p34_resolution_budget.py -v

All inputs are committed derived manifests/log samples. No original game files
are read. Console (PS4 hardware) numbers remain PENDING-HARDWARE; these tests
only validate arithmetic, documentation constants, host measurements and
determinism of the model.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_PATH = REPO_ROOT / "tools" / "ps4" / "perf" / "p34_resolution_budget.py"
PERF_DIR = TOOL_PATH.parent
if str(PERF_DIR) not in sys.path:
    sys.path.insert(0, str(PERF_DIR))


def _load_tool():
    spec = importlib.util.spec_from_file_location("p34_resolution_budget", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules["p34_resolution_budget"] = module
    spec.loader.exec_module(module)
    return module


p34 = _load_tool()
MIB = 1024 * 1024


class BudgetProfileTests(unittest.TestCase):
    def test_base_ps4_profile_constants_match_footprint_model(self) -> None:
        footprint = p34.load_json(REPO_ROOT / "analysis" / "perf" / "memory_footprint_model.json")
        profile = p34.build_budget_profile(footprint)
        totals = profile["totals"]
        self.assertEqual(totals["video_active_target_bytes"], 1768 * MIB)
        self.assertEqual(totals["video_active_cap_bytes"], 2496 * MIB)
        self.assertEqual(totals["no_video_target_bytes"], 1672 * MIB)
        self.assertEqual(totals["no_video_cap_bytes"], 2368 * MIB)
        self.assertTrue(profile["footprint_model_totals_match"])
        self.assertEqual(profile["footprint_model_mismatches"], [])
        self.assertEqual(profile["categories"]["render_targets"]["target_bytes"], 40 * MIB)
        self.assertEqual(profile["categories"]["render_targets"]["cap_bytes"], 64 * MIB)
        self.assertEqual(profile["categories"]["audio"]["target_bytes"], 48 * MIB)
        self.assertEqual(profile["categories"]["audio"]["cap_bytes"], 64 * MIB)
        self.assertEqual(profile["categories"]["video"]["target_bytes"], 96 * MIB)
        self.assertEqual(profile["categories"]["video"]["cap_bytes"], 128 * MIB)
        self.assertEqual(profile["categories"]["textures"]["target_bytes"], 768 * MIB)
        self.assertEqual(profile["categories"]["textures"]["cap_bytes"], 1024 * MIB)


class ResolutionTargetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = p34.build_budget_profile(None)
        self.r720 = p34.build_resolution_profile(1280, 720, "720p", self.profile)
        self.r1080 = p34.build_resolution_profile(1920, 1080, "1080p", self.profile)

    def test_frame_sizes(self) -> None:
        self.assertEqual(self.r720["rgba8_frame_bytes"], 3_686_400)
        self.assertEqual(self.r720["nv12_frame_bytes"], 1_382_400)
        self.assertEqual(self.r1080["rgba8_frame_bytes"], 8_294_400)
        self.assertEqual(self.r1080["nv12_frame_bytes"], 3_110_400)
        self.assertEqual(self.r720["depth24s8_frame_bytes"], 3_686_400)

    def test_1080p_base_layout_is_just_under_target(self) -> None:
        base = self.r1080["layouts"]["three_scanout_ui_depth"]
        self.assertEqual(base["bytes"], 5 * 8_294_400)  # 3 scanout + UI/compose + depth
        self.assertEqual(base["bytes"], 41_472_000)
        self.assertFalse(base["over_target"])
        self.assertFalse(base["over_cap"])
        self.assertEqual(base["headroom_to_target_bytes"], 40 * MIB - 41_472_000)
        self.assertEqual(base["headroom_to_target_bytes"], 471_040)
        self.assertEqual(base["mib"], 39.550781)

    def test_1080p_scene_rt_over_target_but_under_cap(self) -> None:
        scene = self.r1080["layouts"]["three_scanout_ui_depth_scene_rt"]
        self.assertEqual(scene["bytes"], 49_766_400)
        self.assertTrue(scene["over_target"])
        self.assertFalse(scene["over_cap"])
        self.assertEqual(-scene["headroom_to_target_bytes"], 7_823_360)
        self.assertEqual(scene["headroom_to_cap_bytes"], 64 * MIB - 49_766_400)
        self.assertEqual(scene["headroom_to_cap_bytes"], 17_342_464)

    def test_720p_layouts_fit_target(self) -> None:
        base = self.r720["layouts"]["three_scanout_ui_depth"]
        scene = self.r720["layouts"]["three_scanout_ui_depth_scene_rt"]
        self.assertEqual(base["bytes"], 18_432_000)
        self.assertEqual(scene["bytes"], 22_118_400)
        self.assertFalse(base["over_target"])
        self.assertFalse(scene["over_target"])
        self.assertEqual(base["headroom_to_target_bytes"], 40 * MIB - 18_432_000)
        self.assertEqual(scene["headroom_to_target_bytes"], 40 * MIB - 22_118_400)


class AudioModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = p34.build_budget_profile(None)
        self.audio = p34.build_audio_model(self.profile, None, None)

    def test_recommended_ring_and_latency(self) -> None:
        rec = self.audio["recommended"]
        self.assertEqual(rec["block_frames"], 1024)
        self.assertEqual(rec["ring_depth"], 4)
        self.assertEqual(rec["ring_bytes"], 16_384)
        self.assertAlmostEqual(rec["latency_ms"], 1000.0 * 1024 * 4 / 48_000, places=5)
        self.assertEqual(rec["latency_ms"], 85.333333)
        self.assertEqual(rec["jitter_tolerance_ms"], 64.0)

    def test_low_latency_alternative(self) -> None:
        low = self.audio["low_latency_alternative"]
        self.assertEqual(low["block_frames"], 512)
        self.assertEqual(low["ring_bytes"], 8_192)
        self.assertEqual(low["latency_ms"], 42.666667)

    def test_subbudgets_and_cap_gap(self) -> None:
        audio = self.audio
        self.assertEqual(audio["subbudget_sum_target_bytes"], 44 * MIB)
        self.assertEqual(audio["subbudget_sum_cap_bytes"], 64 * MIB)
        rec = audio["recommended"]
        self.assertEqual(audio["subbudget_plus_ring_target_bytes"], 44 * MIB + 16_384)
        self.assertEqual(audio["subbudget_plus_ring_cap_bytes"], 64 * MIB + 16_384)
        self.assertLessEqual(audio["subbudget_plus_ring_target_bytes"], 48 * MIB)
        # 32+24+8 MiB sub-budget caps already equal the 64 MiB category cap.
        self.assertGreater(audio["subbudget_plus_ring_cap_bytes"], audio["category_cap_bytes"])
        self.assertEqual(audio["headroom_after_ring_target_bytes"], 48 * MIB - 44 * MIB - 16_384)

    def test_streaming_ring_capacity(self) -> None:
        sr = self.audio["streaming_ring_capacity"]
        self.assertEqual(sr["ring_target_bytes"], 16 * MIB)
        self.assertEqual(sr["pcm_equivalent_seconds_at_target"], 87.381333)
        # 160 kbps: 64 KiB read covers 3.2768 s.
        self.assertAlmostEqual(sr["seconds_per_64kib_read"]["160kbps"], 3.2768, places=6)
        self.assertAlmostEqual(sr["reads_per_second_4_streams"]["160kbps"], 1.220703125, places=6)


class VideoModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = p34.build_budget_profile(None)
        self.movies = p34.load_json(REPO_ROOT / "analysis" / "video" / "prepared_movies_manifest.json")
        self.video = p34.build_video_model(self.profile, self.movies)

    def test_decode_ring_slots(self) -> None:
        rows = {(r["resolution"], r["slots"]): r for r in self.video["ring_table"]}
        self.assertEqual(rows[("720p", 12)]["ring_bytes"], 16_588_800)
        self.assertEqual(rows[("1080p", 12)]["ring_bytes"], 37_324_800)
        self.assertEqual(rows[("1080p", 16)]["ring_bytes"], 49_766_400)
        twelve = rows[("1080p", 12)]
        self.assertFalse(twelve["over_target"])
        self.assertEqual(twelve["headroom_to_target_bytes"], 96 * MIB - 37_324_800)
        self.assertEqual(self.video["per_resolution"]["1080p"]["max_slots_within_target"], 32)
        self.assertEqual(self.video["per_resolution"]["1080p"]["max_slots_within_cap"], 43)
        self.assertEqual(self.video["per_resolution"]["720p"]["max_slots_within_target"], 72)

    def test_prepared_movie_totals_and_stream_rate(self) -> None:
        pm = self.video["prepared_movies"]
        self.assertTrue(pm["manifest_summary_matches"])
        self.assertEqual(pm["videos"], 85)
        # Wave-5 uniform720 prepared manifest (370f53cf): all 85 movies at
        # 1280x720 (118,386,369 B total).
        self.assertEqual(pm["total_output_bytes"], 118_386_369)
        self.assertEqual(pm["output_resolution_counts"], {"1280x720": 85})
        self.assertLess(pm["hdd_read_model"]["max_movie_share_of_hdd_target_pct"], 20.0)
        self.assertLess(pm["buffer_ahead_at_max_bitrate"]["buffer_4s_bytes"], 16 * MIB)


class TextureModelTests(unittest.TestCase):
    def test_texture_pool_and_staging_slots(self) -> None:
        profile = p34.build_budget_profile(None)
        footprint = p34.load_json(REPO_ROOT / "analysis" / "perf" / "memory_footprint_model.json")
        tex = p34.build_texture_model(profile, footprint)
        self.assertEqual(tex["texture_pool_target_bytes"], 768 * MIB)
        self.assertEqual(tex["texture_pool_cap_bytes"], 1024 * MIB)
        self.assertEqual(tex["single_2048x2048_bc7_bytes"], 4 * MIB)
        self.assertEqual(tex["single_2048x2048_bc7_with_mips_bytes"], 5_578_424)
        self.assertEqual(tex["upload_slots_in_64mib_staging_ring"], 12)
        self.assertEqual(tex["upload_slots_in_128mib_staging_ring"], 24)
        self.assertEqual(tex["upload_slots_docs_8mib_64mib_ring"], 8)
        self.assertEqual(tex["upload_slots_docs_8mib_128mib_ring"], 16)
        ft = tex["footprint_textures"]
        self.assertEqual(ft["all_textures_packed_bytes"], 1_138_178_129)
        self.assertEqual(ft["forced_preload_bytes"], 120_628_544)
        self.assertTrue(ft["needs_streaming"])
        self.assertGreater(ft["likely_resident_pct_at_target"], 60.0)
        self.assertLess(ft["likely_resident_pct_at_target"], 80.0)
        self.assertLess(ft["likely_resident_pct_at_cap"], 100.0)


class FrameBudgetTests(unittest.TestCase):
    def test_60fps_and_30fps_budgets(self) -> None:
        budgets = p34.build_frame_budgets()
        self.assertEqual(
            set(budgets),
            {"1280x720@60", "1280x720@30", "1920x1080@60", "1920x1080@30"},
        )
        b60 = budgets["1280x720@60"]
        self.assertEqual(b60["period_ms"], 16.666667)
        self.assertEqual(b60["stages_ms"]["update"], {"target": 4.0, "cap": 7.0, "budgeted": True})
        self.assertEqual(b60["stages_ms"]["render_record"]["target"], 4.0)
        self.assertEqual(b60["stages_ms"]["render_record"]["cap"], 7.0)
        self.assertEqual(b60["stages_ms"]["audio"]["target"], 0.5)
        self.assertEqual(b60["stages_ms"]["audio"]["cap"], 1.5)
        self.assertEqual(b60["stages_ms"]["streaming"]["target"], 1.0)
        self.assertEqual(b60["stages_ms"]["streaming"]["cap"], 3.0)
        self.assertEqual(b60["main_thread_cap_ms"], 14.0)
        self.assertEqual(b60["margin_target_ms"], 4.0)

        b30 = budgets["1920x1080@30"]
        self.assertEqual(b30["period_ms"], 33.333333)
        self.assertEqual(b30["stages_ms"]["update"]["cap"], 12.0)
        self.assertEqual(b30["stages_ms"]["render_record"]["cap"], 12.0)
        self.assertEqual(b30["stages_ms"]["audio"]["cap"], 1.5)
        self.assertEqual(b30["stages_ms"]["streaming"]["cap"], 3.0)
        self.assertEqual(b30["main_thread_cap_ms"], 24.0)
        self.assertEqual(b30["margin_target_ms"], 4.0)


class VsyncSimulationTests(unittest.TestCase):
    def test_single_period_hits_every_vsync(self) -> None:
        period = 1000.0 / 60.0
        sim = p34.simulate_vsync([10.0] * 10, period)
        self.assertEqual(sim["missed_vsyncs"], 0)
        self.assertEqual(sim["dropped_frames"], 0)
        self.assertEqual(sim["interval_histogram"], {"1T": 10})
        self.assertEqual(sim["presented_frames_per_second"], 60.0)
        self.assertEqual(sim["present_interval_ms"]["max"], 16.666667)

    def test_exact_period_work_still_hits_next_vsync(self) -> None:
        period = 1000.0 / 60.0
        sim = p34.simulate_vsync([period] * 6, period)
        self.assertEqual(sim["missed_vsyncs"], 0)
        self.assertEqual(sim["interval_histogram"], {"1T": 6})

    def test_just_over_period_misses_one_vsync(self) -> None:
        period = 1000.0 / 60.0
        sim = p34.simulate_vsync([20.0] * 10, period)
        self.assertEqual(sim["missed_vsyncs"], 10)
        self.assertEqual(sim["interval_histogram"], {"2T": 10})
        self.assertEqual(sim["presented_frames_per_second"], 30.0)
        self.assertEqual(sim["present_interval_ms"]["mean"], 33.333333)

    def test_three_and_four_period_frames(self) -> None:
        period = 1000.0 / 60.0
        sim3 = p34.simulate_vsync([40.0] * 10, period)
        self.assertEqual(sim3["missed_vsyncs"], 20)
        self.assertEqual(sim3["interval_histogram"], {"3T": 10})
        self.assertEqual(sim3["presented_frames_per_second"], 20.0)
        sim4 = p34.simulate_vsync([60.0] * 10, period)
        self.assertEqual(sim4["missed_vsyncs"], 30)
        self.assertEqual(sim4["interval_histogram"], {"4T+": 10})
        self.assertEqual(sim4["presented_frames_per_second"], 15.0)

    def test_mixed_series_excludes_first_frame_latency(self) -> None:
        period = 1000.0 / 60.0
        sim = p34.simulate_vsync([10.0, 20.0, 10.0], period)
        self.assertEqual(sim["frames"], 3)
        self.assertEqual(sim["missed_vsyncs"], 1)
        self.assertEqual(sim["interval_histogram"], {"1T": 2, "2T": 1})
        # Intervals [1T, 2T, 1T]; paced span uses intervals[1:] = 3T => 2 frames/50 ms = 40 fps.
        self.assertAlmostEqual(sim["presented_frames_per_second"], 40.0, places=5)

    def test_empty_input(self) -> None:
        sim = p34.simulate_vsync([], 1000.0 / 60.0)
        self.assertEqual(sim["frames"], 0)
        self.assertEqual(sim["missed_vsyncs"], 0)
        self.assertEqual(sim["presented_frames_per_second"], 0.0)


class EvidenceAndEndToEndTests(unittest.TestCase):
    def test_committed_frame_samples(self) -> None:
        data = p34.load_json(REPO_ROOT / "analysis" / "perf" / "p34_agent34_frame_samples.json")
        self.assertEqual(data["schema"], p34.FRAME_SAMPLES_SCHEMA)
        self.assertEqual(set(data["workloads"]), {"runtime-session_null", "runtime-session_software"})
        for name, runs in data["workloads"].items():
            self.assertEqual(len(runs), 3, name)
            self.assertEqual([r["run"] for r in runs], [1, 2, 3], name)
            for run in runs:
                self.assertEqual(len(run["frames"]), 120, name)
                self.assertEqual(len(run["log_sha256"]), 64)
        self.assertEqual(len(data["sources"]), 6)

    def test_committed_resolution_samples(self) -> None:
        data = p34.load_json(REPO_ROOT / "analysis" / "perf" / "p34_agent34_resolution_samples.json")
        self.assertEqual(data["schema"], p34.RESOLUTION_SAMPLES_SCHEMA)
        self.assertEqual(len(data["runs"]), 6)
        self.assertEqual(len(data["sources"]), 6)
        expected = {"720p": (1280, 720), "1080p": (1920, 1080)}
        seen: dict[str, int] = {}
        for run in data["runs"]:
            label = run["resolution"]
            seen[label] = seen.get(label, 0) + 1
            self.assertEqual((run["width"], run["height"]), expected[label])
            self.assertEqual(len(run["total_ms"]), 120)
            self.assertEqual(len(run["render_ms"]), 120)
            self.assertEqual(len(run["log_sha256"]), 64)
            self.assertEqual(run["render_targets_memory"]["current_bytes"], run["width"] * run["height"] * 4)
        self.assertEqual(seen, {"720p": 3, "1080p": 3})

    def test_end_to_end_analysis_deterministic(self) -> None:
        args = p34.build_parser().parse_args(["--base-dir", str(REPO_ROOT)])
        first, md_first = p34.run_analysis(args)
        second, md_second = p34.run_analysis(args)
        self.assertEqual(first, second)
        self.assertEqual(md_first, md_second)
        summary = first["summary"]
        self.assertTrue(summary["ok"], [c for c in first["checks"] if not c["ok"]])
        self.assertEqual(summary["checks_total"], 28)
        self.assertEqual(summary["checks_passed"], 28)
        self.assertEqual(summary["console_numbers"], "PENDING-HARDWARE")
        self.assertEqual(summary["resolution_validation"], "measured")
        self.assertEqual(first["pacing"]["status"], "modeled")
        self.assertEqual(set(first["pacing"]["targets"]), set(p34.build_frame_budgets()))

        rv = first["resolution_validation"]["by_resolution"]
        self.assertEqual(set(rv), {"720p", "1080p"})
        self.assertEqual(rv["720p"]["frames_over_budget"], 360)
        self.assertEqual(rv["720p"]["frames_over_hard_cap"], 0)
        self.assertEqual(rv["1080p"]["frames_over_budget"], 360)
        self.assertEqual(rv["1080p"]["frames_over_hard_cap"], 360)
        for label, row in rv.items():
            self.assertEqual(row["runs"], 3)
            self.assertEqual(row["frames_total"], 360)
            self.assertTrue(row["render_targets_current_equals_single_rgba8"])
            comparison = row["linear_projection_comparison"]
            self.assertIsNotNone(comparison)
            self.assertGreater(comparison["projection_overestimate_pct"], 0.0)
            self.assertLess(comparison["projection_overestimate_pct"], 30.0)
        # 720p holds 30 fps in the measured baseline; 1080p does not.
        sim720_30 = rv["720p"]["pacing"]["30fps"]["measured_vsync_sim"]["aggregate"]
        sim1080_30 = rv["1080p"]["pacing"]["30fps"]["measured_vsync_sim"]["aggregate"]
        self.assertEqual(sim720_30["missed_vsyncs"]["median"], 0.0)
        self.assertGreater(sim1080_30["missed_vsyncs"]["median"], 0.0)
        self.assertIn("PENDING-HARDWARE", md_first)
        self.assertIn("## Host 720p/1080p resolution validation", md_first)
        self.assertIn("## Texture streaming pool", md_first)

    def test_cli_writes_evidence_identical_to_committed(self) -> None:
        committed_json = REPO_ROOT / "analysis" / "perf" / "p34_agent34_resolution_budget.json"
        committed_md = REPO_ROOT / "analysis" / "perf" / "p34_agent34_resolution_budget.md"
        with tempfile.TemporaryDirectory() as tmp:
            json_out = Path(tmp) / "budget.json"
            md_out = Path(tmp) / "budget.md"
            rc = p34.main(
                [
                    "--base-dir",
                    str(REPO_ROOT),
                    "--json-out",
                    str(json_out),
                    "--md-out",
                    str(md_out),
                    "--quiet",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertEqual(json_out.read_bytes(), committed_json.read_bytes())
            self.assertEqual(md_out.read_bytes(), committed_md.read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
