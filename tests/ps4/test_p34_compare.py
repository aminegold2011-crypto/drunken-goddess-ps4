#!/usr/bin/env python3
"""Tests for the p34 owner before/after optimization evidence tool.

Tool under test: tools/ps4/perf/p34_compare.py
Committed evidence: analysis/perf/p34_optimization.{json,md} generated from
analysis/perf/p34_runs/*.txt and *.trace.

Run from the repository root:

  python tests/ps4/test_p34_compare.py -v

Host measurements in the logs are MEASURED-HOST on the developer VM; trace
parity is CONFIRMED; all PS4 console numbers remain PENDING-HARDWARE. No
original game files are read.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_PATH = REPO_ROOT / "tools" / "ps4" / "perf" / "p34_compare.py"
RUNS_DIR = REPO_ROOT / "analysis" / "perf" / "p34_runs"
COMMITTED_JSON = REPO_ROOT / "analysis" / "perf" / "p34_optimization.json"
COMMITTED_MD = REPO_ROOT / "analysis" / "perf" / "p34_optimization.md"


def _load_tool():
    spec = importlib.util.spec_from_file_location("p34_compare", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class P34CompareParserTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = _load_tool()

    def test_parse_kv_types(self) -> None:
        parsed = self.tool.parse_kv(
            "ok=1 warnings=0 failures=0 mean_ms=1.716669 name=abc "
            "sha=deadbeef flag=false negative=-3"
        )
        self.assertEqual(parsed["ok"], 1)
        self.assertEqual(parsed["mean_ms"], 1.716669)
        self.assertEqual(parsed["negative"], -3)
        self.assertEqual(parsed["name"], "abc")
        self.assertEqual(parsed["sha"], "deadbeef")
        self.assertEqual(parsed["flag"], "false")

    def test_parse_perf_log_synthetic(self) -> None:
        text = "\n".join(
            [
                "2026-12-30T00:00:00Z [INFO ] perf: PERF_SESSION workload=runtime-session target=host backend=software width=640 height=360",
                "2026-12-30T00:00:00Z [INFO ] perf: PERF_FRAME frame=0 total_ms=1.25",
                "2026-12-30T00:00:00Z [INFO ] perf: PERF_FRAME_SUMMARY frames=1 mean_ms=1.25 min_ms=1.25 p50_ms=1.25 p95_ms=1.25 p99_ms=1.25 max_ms=1.25 fps=800.0 budget_ms=16.667 hard_cap_ms=33.333 over_budget=0 over_hard_cap=0",
                "2026-12-30T00:00:00Z [INFO ] perf: PERF_STAGE stage=render_record samples=1 mean_ms=1.20 min_ms=1.20 p50_ms=1.20 p95_ms=1.20 p99_ms=1.20 max_ms=1.20 total_ms=1.20 target_ms=4.000 cap_ms=7.000 over_target=0 over_cap=0",
                "2026-12-30T00:00:00Z [INFO ] perf: PERF_STAGE stage=audio samples=1 mean_ms=0.01 min_ms=0.01 p50_ms=0.01 p95_ms=0.01 p99_ms=0.01 max_ms=0.01 total_ms=0.01 target_ms=0.500 cap_ms=1.500 over_target=0 over_cap=0",
                "2026-12-30T00:00:00Z [INFO ] perf: PERF_MEMORY_TOTAL current_bytes=100 peak_bytes=200 category_count=3",
                "2026-12-30T00:00:00Z [INFO ] perf: PERF_LOAD_SUMMARY kind=all events=3 bytes=99 total_ms=1.5 mean_ms=0.5 p95_ms=0.9 p99_ms=1.0 max_ms=1.1 aggregate_mib_per_s=0.1 over_target=0 over_cap=0",
                "2026-12-30T00:00:00Z [INFO ] perf: PERF_BUDGET profile=base_ps4_8gb frames=1 ok=1 warnings=0 failures=0 frame_over_budget=0 frame_over_hard_cap=0 stage_over_target=0 stage_over_cap=0 draw_over_target=0 draw_over_cap=0 tex_switch_over_target=0 tex_switch_over_cap=0 mem_over_target=0 mem_over_cap=0 load_over_target=0 load_over_cap=0",
                "2026-12-30T00:00:00Z [INFO ] telemetry: MILESTONE name=startup_complete t_ms=181",
            ]
        ) + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "synthetic.txt"
            path.write_text(text, encoding="utf-8")
            parsed = self.tool.parse_perf_log(path)
        self.assertEqual(parsed["session"]["workload"], "runtime-session")
        self.assertEqual(parsed["frame_lines_observed"], 1)
        self.assertEqual(parsed["frame_summary"]["mean_ms"], 1.25)
        self.assertEqual(parsed["stages"]["render_record"]["over_target"], 0)
        self.assertEqual(parsed["stages"]["audio"]["cap_ms"], 1.5)
        self.assertEqual(parsed["memory_total"]["peak_bytes"], 200)
        self.assertEqual(parsed["loads"]["all"]["events"], 3)
        self.assertEqual(parsed["budget"]["failures"], 0)
        self.assertEqual(parsed["milestones"]["startup_complete"]["t_ms"], 181)

    def test_parse_perf_log_rejects_missing_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.txt"
            path.write_text("no perf records\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                self.tool.parse_perf_log(path)

    def test_combine_snapshots_median_and_runs(self) -> None:
        snaps = [
            {"frame_mean_ms": 0.1, "audio_stage_mean_ms": 0.2, "loads": {"all": {"p99_ms": 1.0, "events": 65}}},
            {"frame_mean_ms": 0.3, "audio_stage_mean_ms": 0.4, "loads": {"all": {"p99_ms": 3.0, "events": 65}}},
            {"frame_mean_ms": 0.2, "audio_stage_mean_ms": 0.3, "loads": {"all": {"p99_ms": 2.0, "events": 65}}},
        ]
        combined = self.tool._combine_snapshots(snaps)
        self.assertEqual(combined["runs"], 3)
        self.assertEqual(combined["frame_mean_ms"], 0.2)
        self.assertEqual(combined["audio_stage_mean_ms"], 0.3)
        self.assertEqual(combined["loads"]["all"]["p99_ms"], 2.0)
        self.assertEqual(combined["loads"]["all"]["events"], 65)
        self.assertEqual(combined["run_frame_mean_ms"], [0.1, 0.3, 0.2])


class P34CommittedEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = _load_tool()
        self.data = json.loads(COMMITTED_JSON.read_text(encoding="utf-8"))

    def test_schema_labels_and_inputs(self) -> None:
        data = self.data
        self.assertEqual(data["schema"], "dg.perf.p34_optimization/1")
        self.assertEqual(data["labels"]["host_measurements"], "MEASURED-HOST")
        self.assertEqual(data["labels"]["trace_parity"], "CONFIRMED")
        self.assertEqual(data["labels"]["ps4_console_runtime"], "PENDING-HARDWARE")
        self.assertEqual(len(data["inputs"]), 33)
        for name, info in data["inputs"].items():
            path = RUNS_DIR / name
            self.assertTrue(path.is_file(), name)
            digest, size = self.tool.sha256_file(path)
            self.assertEqual(info["sha256"], digest, name)
            self.assertEqual(info["bytes"], size, name)

    def test_before_after_improves_and_budgets_clear(self) -> None:
        runtime = self.data["runtime_session_software"]["resolutions"]
        for res in ("640x360", "1280x720", "1920x1080"):
            row = runtime[res]
            self.assertGreater(
                row["before"]["frame_mean_ms"], row["after"]["frame_mean_ms"], res
            )
            self.assertGreater(
                row["before"]["render_record_mean_ms"],
                row["after"]["render_record_mean_ms"],
                res,
            )
            self.assertEqual(row["after"]["budget_failures"], 0, res)
            self.assertEqual(row["after"]["frame_over_budget"], 0, res)
            self.assertEqual(row["after"]["frame_over_hard_cap"], 0, res)
            self.assertEqual(row["after"]["render_record_over_cap"], 0, res)
            self.assertLessEqual(row["after"]["render_record_mean_ms"], 4.0, res)
            self.assertTrue(row["delta"]["frame_mean_ms"]["speedup"] > 1.0, res)

        batch = self.data["render_2d_batch_software"]["resolutions"]
        for res in ("640x360", "1280x720", "1920x1080"):
            row = batch[res]
            self.assertGreater(row["before"]["frame_mean_ms"], row["after"]["frame_mean_ms"], res)
            self.assertEqual(row["after"]["budget_warnings"], 0, res)
            self.assertEqual(row["after"]["budget_failures"], 0, res)

    def test_trace_parity_identical(self) -> None:
        parity = self.data["trace_parity"]
        self.assertEqual(set(parity), {"640x360", "1280x720", "1920x1080"})
        for res, row in parity.items():
            self.assertTrue(row["identical"], res)
            self.assertEqual(row["before_sha256"], row["after_sha256"], res)
            self.assertEqual(
                row["bytes"],
                {"640x360": 25409, "1280x720": 25412, "1920x1080": 25415}[res],
            )

    def test_frame_pacing_headroom(self) -> None:
        pacing = self.data["frame_pacing"]["resolutions"]
        for res in ("640x360", "1280x720", "1920x1080"):
            row = pacing[res]
            self.assertTrue(row["fits_60fps_frame_budget_mean"], res)
            self.assertTrue(row["fits_60fps_frame_budget_all_frames"], res)
            self.assertTrue(row["fits_30fps_frame_cap_all_frames"], res)
            self.assertTrue(row["render_within_60fps_target_mean"], res)
            self.assertTrue(row["render_within_60fps_cap_all_frames"], res)
            self.assertTrue(row["render_within_30fps_target_mean"], res)
            self.assertTrue(row["render_within_30fps_cap_all_frames"], res)
            self.assertGreater(row["mean_headroom_60fps_ms"], 0.0)
            self.assertGreater(row["worst_frame_headroom_60fps_ms"], 0.0)

    def test_auxiliary_controls_three_runs_each(self) -> None:
        aux = self.data["auxiliary_workloads"]
        for workload in ("audio-mix", "asset-load"):
            row = aux[workload]
            self.assertEqual(row["before"]["runs"], 3)
            self.assertEqual(row["after"]["runs"], 3)
            self.assertEqual(len(row["before"]["run_frame_mean_ms"]), 3)
            self.assertEqual(len(row["after"]["run_frame_mean_ms"]), 3)
            self.assertEqual(row["after"]["budget_failures"], 0)
        load = aux["asset-load"]
        self.assertEqual(load["after"]["loads"]["all"]["events"], 65)
        self.assertEqual(load["after"]["loads"]["all"]["bytes"], 17379624)
        self.assertEqual(load["after"]["loads"]["all"]["over_target"], 0)
        self.assertEqual(load["after"]["loads"]["all"]["over_cap"], 0)

    def test_ps4_build_path_summary_embedded(self) -> None:
        ps4 = self.data["ps4_build_path_sample"]
        self.assertEqual(ps4["console_execution"], "PENDING-HARDWARE")
        self.assertTrue(ps4["ok"])
        self.assertEqual(ps4["checks_passed"], ps4["checks_total"])
        self.assertEqual(ps4["checks_total"], 7)
        self.assertEqual(
            ps4["artifacts"]["ps4_sample_elf"]["sha256"],
            "1eef87e1abc803a4e4c60e57ef478cc490ddf61b1d4ce9e47de01a0ae35604c6",
        )

    def test_regenerated_json_and_markdown_byte_identical(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            json_out = Path(tmp) / "p34_optimization.json"
            md_out = Path(tmp) / "p34_optimization.md"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(TOOL_PATH),
                    "--runs-dir",
                    str(RUNS_DIR),
                    "--json-out",
                    str(json_out),
                    "--md-out",
                    str(md_out),
                    "--quiet",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(
                json_out.read_bytes(), COMMITTED_JSON.read_bytes(),
                "analysis/perf/p34_optimization.json must equal regenerated output",
            )
            self.assertEqual(
                md_out.read_bytes(), COMMITTED_MD.read_bytes(),
                "analysis/perf/p34_optimization.md must equal regenerated output",
            )

    def test_markdown_has_no_unchecked_boxes(self) -> None:
        text = COMMITTED_MD.read_text(encoding="utf-8")
        self.assertNotIn("- [ ]", text)
        self.assertIn("PENDING-HARDWARE", text)
        self.assertIn("MEASURED-HOST", text)

    def test_missing_run_returns_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy_dir = Path(tmp) / "runs"
            shutil.copytree(RUNS_DIR, copy_dir)
            (copy_dir / "rt_final_1280x720.txt").unlink()
            proc = subprocess.run(
                [sys.executable, str(TOOL_PATH), "--runs-dir", str(copy_dir), "--quiet"],
                capture_output=True,
                text=True,
            )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("rt_final_1280x720.txt", proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
