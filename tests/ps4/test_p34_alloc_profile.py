#!/usr/bin/env python3
"""Tests for tools/ps4/perf/p34_alloc_profile.py (p34 helper, agent-47).

Tool under test: tools/ps4/perf/p34_alloc_profile.py
Probe source:    src/perf/p34_alloc_probe_main.cpp

Run from the repository root:

  python tests/ps4/test_p34_alloc_profile.py -v

All synthetic numbers in these tests are test fixtures; real host evidence is
committed under analysis/perf/p34_agent47_alloc_profile.{json,md}. PS4 console
metrics remain PENDING-HARDWARE. No original game files are read.
"""

from __future__ import annotations

import argparse
import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_PATH = REPO_ROOT / "tools" / "ps4" / "perf" / "p34_alloc_profile.py"
PROBE_SOURCE = REPO_ROOT / "src" / "perf" / "p34_alloc_probe_main.cpp"
COMMITTED_JSON = REPO_ROOT / "analysis" / "perf" / "p34_agent47_alloc_profile.json"
COMMITTED_MD = REPO_ROOT / "analysis" / "perf" / "p34_agent47_alloc_profile.md"


def _load_tool():
    spec = importlib.util.spec_from_file_location("p34_alloc_profile", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _point(ticks: int, alloc_count: int, alloc_bytes: int, **extra) -> dict:
    point = {
        "ticks": ticks,
        "probe_rc": 0,
        "probe_exit_code": 0,
        "probe_report_ok": True,
        "alloc_count": alloc_count,
        "alloc_bytes": alloc_bytes,
        "free_count": alloc_count - 10,
        "free_bytes": alloc_bytes,
        "live_bytes_at_exit": 0,
        "peak_live_bytes": 1000,
        "site_slots_used": 20,
        "site_overflow": 0,
        "alloc_counts_deterministic": True,
        "alloc_count_runs": [alloc_count],
        "alloc_bytes_runs": [alloc_bytes],
        "peak_live_runs": [1000],
        "elapsed_us_runs": [123],
        "elapsed_us_median": 123,
        "rss_bytes_runs": [4096],
        "rss_bytes_median": 4096,
        "rss_peak_bytes_runs": [8192],
        "rss_peak_bytes_median": 8192,
        "runtime_summary": {"ticks_run": str(ticks)},
        "runtime_stdout_sha256": "a" * 64,
        "runtime_stderr_sha256": "b" * 64,
        "top_sites": [],
    }
    point.update(extra)
    return point


def _synthetic_result(tool) -> dict:
    ticks = [60, 120, 240, 480]
    base_points = [
        _point(t, 1000 + 95 * t, 5000 + 17000 * t, peak_live_bytes=10_000_000)
        for t in ticks
    ]
    new_points = [
        _point(t, 6000, 90_000, peak_live_bytes=9_500_000) for t in ticks
    ]
    variants = {
        "base": {
            "null": {
                "ticks": base_points,
                "marginal": tool.compute_marginal(base_points),
            }
        },
        "new": {
            "null": {
                "ticks": new_points,
                "marginal": tool.compute_marginal(new_points),
            }
        },
    }
    comparison = tool.build_comparison(variants, ["null"])
    parity_cases = [
        {
            "backend": "null",
            "ticks": t,
            "base": {
                "rc": 0,
                "stdout_sha256": "1" * 64,
                "stderr_sha256": "0" * 64,
                "trace_sha256": "2" * 64,
                "trace_bytes": 100,
                "golden_sha256": "3" * 64,
                "golden_bytes": 50,
                "framebuffer_sha256": None,
                "framebuffer_bytes": None,
                "runtime_summary": {},
            },
            "new": {
                "rc": 0,
                "stdout_sha256": "1" * 64,
                "stderr_sha256": "0" * 64,
                "trace_sha256": "2" * 64,
                "trace_bytes": 100,
                "golden_sha256": "3" * 64,
                "golden_bytes": 50,
                "framebuffer_sha256": None,
                "framebuffer_bytes": None,
                "runtime_summary": {},
            },
            "equal": {
                "stdout_sha256": True,
                "trace_sha256": True,
                "golden_sha256": True,
                "framebuffer_sha256": True,
            },
            "all_equal": True,
        }
        for t in ticks
    ]
    result = {
        "schema": tool.SCHEMA,
        "generated_by": "tools/ps4/perf/p34_alloc_profile.py",
        "labels": dict(tool.LABELS),
        "config": {
            "ticks": ticks,
            "backends": ["null"],
            "width": 640,
            "height": 360,
            "repeats": 1,
            "top_sites": 12,
            "script": None,
            "runtime_cwd": ".",
            "binaries": {
                "base": {
                    "bin_dir": "../base",
                    "probe": "dg_perf_alloc_probe.exe",
                    "probe_sha256": "4" * 64,
                    "runtime": "dg_runtime.exe",
                    "runtime_sha256": "5" * 64,
                },
                "new": {
                    "bin_dir": "../new",
                    "probe": "dg_perf_alloc_probe.exe",
                    "probe_sha256": "6" * 64,
                    "runtime": "dg_runtime.exe",
                    "runtime_sha256": "7" * 64,
                },
            },
            "probe_schema": tool.PROBE_SCHEMA,
        },
        "variants": variants,
        "comparison": comparison,
        "parity": {
            "all_equal": all(c["all_equal"] for c in parity_cases),
            "cases": parity_cases,
        },
    }
    result["checks"] = tool.evaluate_checks(result)
    result["checks_passed"] = all(c["passed"] for c in result["checks"])
    return result


class P34AllocProfilePureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = _load_tool()

    def test_parse_int_list_sorts_dedupes_and_validates(self) -> None:
        self.assertEqual(self.tool.parse_int_list("480, 60, 120, 240, 60"), [60, 120, 240, 480])
        with self.assertRaises(argparse.ArgumentTypeError):
            self.tool.parse_int_list("abc")
        with self.assertRaises(argparse.ArgumentTypeError):
            self.tool.parse_int_list("0")
        with self.assertRaises(argparse.ArgumentTypeError):
            self.tool.parse_int_list("")

    def test_parse_runtime_summary(self) -> None:
        summary = self.tool.parse_runtime_summary(
            "noise\n"
            "dg_runtime: ticks_run=120 final_state=boot_notice final_stack=boot_notice "
            "score=0 trace_sha256=deadbeef golden=written\n"
        )
        self.assertEqual(summary["ticks_run"], "120")
        self.assertEqual(summary["final_state"], "boot_notice")
        self.assertEqual(summary["trace_sha256"], "deadbeef")
        self.assertEqual(summary["golden"], "written")

    def test_compute_marginal_linear_series(self) -> None:
        points = [
            {"ticks": 480, "alloc_count": 1000 + 95 * 480, "alloc_bytes": 5000 + 17000 * 480},
            {"ticks": 60, "alloc_count": 1000 + 95 * 60, "alloc_bytes": 5000 + 17000 * 60},
            {"ticks": 120, "alloc_count": 1000 + 95 * 120, "alloc_bytes": 5000 + 17000 * 120},
        ]
        marginal = self.tool.compute_marginal(points)
        self.assertEqual(len(marginal["pairs"]), 2)
        for pair in marginal["pairs"]:
            self.assertAlmostEqual(pair["allocs_per_tick"], 95.0)
            self.assertAlmostEqual(pair["bytes_per_tick"], 17000.0)
        self.assertEqual(marginal["overall"]["from_ticks"], 60)
        self.assertEqual(marginal["overall"]["to_ticks"], 480)
        self.assertEqual(marginal["overall"]["alloc_count_delta"], 95 * 420)
        self.assertEqual(marginal["overall"]["alloc_bytes_delta"], 17000 * 420)
        with self.assertRaises(ValueError):
            self.tool.compute_marginal(points[:1])

    def test_combine_probe_runs_deterministic_and_median(self) -> None:
        def raw(elapsed: int, rss_peak: int) -> dict:
            return {
                "rc": 0,
                "stdout": "dg_runtime: ticks_run=60 final_state=boot_notice trace_sha256=abc\n",
                "stderr": "",
                "report": {
                    "schema": self.tool.PROBE_SCHEMA,
                    "exit_code": 0,
                    "ticks": 60,
                    "elapsed_us": elapsed,
                    "alloc_count": 500,
                    "alloc_bytes": 9000,
                    "free_count": 490,
                    "free_bytes": 9000,
                    "live_bytes_at_exit": 0,
                    "peak_live_bytes": 1000,
                    "rss_bytes": 4000,
                    "rss_peak_bytes": rss_peak,
                    "site_slots_used": 3,
                    "site_overflow": 0,
                    "top_sites": [{"rva": 16, "count": 2, "bytes": 32}],
                },
            }

        combined = self.tool.combine_probe_runs(
            [raw(100, 8000), raw(300, 9000), raw(200, 8500)], 60
        )
        self.assertTrue(combined["alloc_counts_deterministic"])
        self.assertEqual(combined["alloc_count"], 500)
        self.assertEqual(combined["elapsed_us_median"], 200)
        self.assertEqual(combined["rss_peak_bytes_median"], 8500)
        self.assertEqual(combined["runtime_summary"]["ticks_run"], "60")
        self.assertEqual(combined["top_sites"][0]["rva"], 16)

    def test_combine_probe_runs_flags_nondeterminism_and_rejects_bad_runs(self) -> None:
        def raw(count: int, rc: int = 0, exit_code: int = 0, schema: str | None = None) -> dict:
            return {
                "rc": rc,
                "stdout": "",
                "stderr": "boom",
                "report": {
                    "schema": schema or self.tool.PROBE_SCHEMA,
                    "exit_code": exit_code,
                    "ticks": 60,
                    "elapsed_us": 5,
                    "alloc_count": count,
                    "alloc_bytes": 100,
                    "free_count": count,
                    "free_bytes": 100,
                    "live_bytes_at_exit": 0,
                    "peak_live_bytes": 100,
                    "rss_bytes": 100,
                    "rss_peak_bytes": 100,
                    "site_slots_used": 1,
                    "site_overflow": 0,
                    "top_sites": [],
                },
            }

        combined = self.tool.combine_probe_runs([raw(10), raw(11)], 60)
        self.assertFalse(combined["alloc_counts_deterministic"])
        self.assertEqual(combined["alloc_count_runs"], [10, 11])
        with self.assertRaises(RuntimeError):
            self.tool.combine_probe_runs([raw(10, rc=2)], 60)
        with self.assertRaises(RuntimeError):
            self.tool.combine_probe_runs([raw(10, schema="other/9")], 60)
        with self.assertRaises(RuntimeError):
            self.tool.combine_probe_runs([raw(10, exit_code=3)], 60)

    def test_synthetic_result_passes_checks_and_comparison(self) -> None:
        result = _synthetic_result(self.tool)
        self.assertTrue(result["checks_passed"])
        names = {c["name"] for c in result["checks"]}
        self.assertIn("parity_all_equal", names)
        self.assertIn("new_marginal_not_higher", names)
        self.assertIn("live_bytes_at_exit_zero", names)
        comp = result["comparison"]["null"]
        self.assertAlmostEqual(comp["marginal"]["base"]["allocs_per_tick"], 95.0)
        self.assertAlmostEqual(comp["marginal"]["new"]["allocs_per_tick"], 0.0)
        self.assertEqual(comp["marginal"]["allocs_per_tick_delta"], -95.0)
        self.assertEqual(comp["marginal"]["allocs_per_tick_reduction_pct"], 100.0)
        self.assertEqual(comp["totals_at_max_ticks"]["alloc_count"]["base"], 1000 + 95 * 480)
        self.assertEqual(comp["totals_at_max_ticks"]["alloc_count"]["new"], 6000)
        self.assertEqual(comp["totals_at_max_ticks"]["peak_live_bytes"]["delta"], -500_000)

    def test_checks_detect_parity_mismatch_regression_and_live_bytes(self) -> None:
        result = _synthetic_result(self.tool)
        result["parity"]["all_equal"] = False
        result["parity"]["cases"][0]["all_equal"] = False
        result["parity"]["cases"][0]["equal"]["trace_sha256"] = False
        new_section = result["variants"]["new"]["null"]
        new_section["ticks"] = [
            _point(t, 100_000 + 100 * t, 900_000 + 20_000 * t) for t in (60, 120, 240, 480)
        ]
        new_section["marginal"] = self.tool.compute_marginal(new_section["ticks"])
        new_section["ticks"][0]["live_bytes_at_exit"] = 128
        result["comparison"] = self.tool.build_comparison(result["variants"], ["null"])
        checks = {c["name"]: c for c in self.tool.evaluate_checks(result)}
        self.assertFalse(checks["parity_all_equal"]["passed"])
        self.assertFalse(checks["new_marginal_not_higher"]["passed"])
        self.assertFalse(checks["new_total_allocs_and_bytes_not_higher"]["passed"])
        self.assertFalse(checks["live_bytes_at_exit_zero"]["passed"])

    def test_render_markdown_has_required_sections_and_labels(self) -> None:
        markdown = self.tool.render_markdown(_synthetic_result(self.tool))
        for heading in (
            "## Configuration",
            "## Measured allocation counters (MEASURED-HOST)",
            "## Marginal per-tick cost",
            "## Before/after comparison",
            "## Deterministic output parity (CONFIRMED)",
            "## Checks",
        ):
            self.assertIn(heading, markdown)
        self.assertIn("PENDING-HARDWARE", markdown)
        self.assertIn("MEASURED-HOST", markdown)
        self.assertIn("95.000", markdown)
        self.assertIn("Checks passed: **PASS**", markdown)

    def test_cli_rejects_unsupported_backend_and_missing_inputs(self) -> None:
        parser = self.tool.build_parser()
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                parser.parse_args(["--new-bin-dir", "y"])
            with self.assertRaises(SystemExit):
                parser.parse_args(["--base-bin-dir", "x"])
            with self.assertRaises(SystemExit):
                parser.parse_args(["--base-bin-dir", "x", "--new-bin-dir", "y", "--build-dir", "z"])

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as ctx:
                self.tool.main(
                    ["--base-bin-dir", "missing-a", "--new-bin-dir", "missing-b", "--backends", "metal"]
                )
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("unsupported backend", stderr.getvalue())

    def test_main_writes_json_and_markdown_outputs(self) -> None:
        result = _synthetic_result(self.tool)
        with tempfile.TemporaryDirectory() as td:
            json_out = Path(td) / "out.json"
            md_out = Path(td) / "out.md"
            stdout, stderr = io.StringIO(), io.StringIO()
            with mock.patch.object(self.tool, "run_profile", return_value=result) as mock_run:
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    rc = self.tool.main(
                        [
                            "--base-bin-dir",
                            "base",
                            "--new-bin-dir",
                            "new",
                            "--json-out",
                            str(json_out),
                            "--md-out",
                            str(md_out),
                            "--quiet",
                        ]
                    )
            self.assertEqual(rc, 0)
            self.assertTrue(mock_run.called)
            self.assertTrue(json_out.is_file())
            self.assertTrue(md_out.is_file())
            loaded = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(loaded["schema"], self.tool.SCHEMA)
            self.assertEqual(loaded["checks_passed"], True)
            self.assertIn("## Checks", md_out.read_text(encoding="utf-8"))
            self.assertEqual(stderr.getvalue(), "")

    def test_run_profile_orchestrates_probe_and_parity(self) -> None:
        ticks = [60, 120]

        def fake_probe_once(probe, report_path, label, top_n, runtime_args, cwd):
            tick_count = int(runtime_args[runtime_args.index("--ticks") + 1])
            backend = runtime_args[runtime_args.index("--backend") + 1]
            variant = label.split("_", 1)[0]
            base = variant == "base"
            alloc_count = (1000 + 95 * tick_count) if base else 6000
            alloc_bytes = (5000 + 17000 * tick_count) if base else 90_000
            return {
                "rc": 0,
                "stdout": f"dg_runtime: ticks_run={tick_count} final_state=boot_notice\n",
                "stderr": "",
                "report": {
                    "schema": self.tool.PROBE_SCHEMA,
                    "exit_code": 0,
                    "ticks": tick_count,
                    "elapsed_us": 10,
                    "alloc_count": alloc_count,
                    "alloc_bytes": alloc_bytes,
                    "free_count": alloc_count - 1,
                    "free_bytes": alloc_bytes,
                    "live_bytes_at_exit": 0,
                    "peak_live_bytes": 1000,
                    "rss_bytes": 4096,
                    "rss_peak_bytes": 8192,
                    "site_slots_used": 3,
                    "site_overflow": 0,
                    "top_sites": [{"rva": 16, "count": 1, "bytes": 8}],
                },
            }

        def fake_parity_once(runtime, out_dir, backend, tick_count, width, height, script, cwd):
            return {
                "rc": 0,
                "stdout_sha256": "1" * 64,
                "stderr_sha256": "0" * 64,
                "trace_sha256": "2" * 64,
                "trace_bytes": 100,
                "golden_sha256": "3" * 64,
                "golden_bytes": 50,
                "framebuffer_sha256": None,
                "framebuffer_bytes": None,
                "runtime_summary": {"ticks_run": str(tick_count)},
            }

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base_dir = root / "base"
            new_dir = root / "new"
            for directory in (base_dir, new_dir):
                directory.mkdir()
                for name in ("dg_perf_alloc_probe.exe", "dg_runtime.exe"):
                    (directory / name).write_bytes(b"fixture-" + name.encode())
            with mock.patch.object(self.tool, "find_exe", side_effect=lambda d, s: d / f"{s}.exe"), \
                mock.patch.object(self.tool, "run_probe_once", side_effect=fake_probe_once) as probe_mock, \
                mock.patch.object(self.tool, "run_parity_once", side_effect=fake_parity_once) as parity_mock:
                result = self.tool.run_profile(
                    base_bin_dir=base_dir,
                    new_bin_dir=new_dir,
                    ticks=ticks,
                    backends=["null"],
                    width=640,
                    height=360,
                    repeats=2,
                    top_n=4,
                    script=None,
                    work_dir=root / "work",
                    cwd=REPO_ROOT,
                )
        # 2 variants x 2 ticks x 2 repeats probe runs; 2 variants x 2 ticks parity runs.
        self.assertEqual(probe_mock.call_count, 8)
        self.assertEqual(parity_mock.call_count, 4)
        self.assertTrue(result["checks_passed"])
        self.assertEqual(len(result["parity"]["cases"]), 2)
        self.assertTrue(result["parity"]["all_equal"])
        self.assertAlmostEqual(
            result["variants"]["base"]["null"]["marginal"]["overall"]["allocs_per_tick"],
            95.0,
        )
        self.assertAlmostEqual(
            result["variants"]["new"]["null"]["marginal"]["overall"]["allocs_per_tick"],
            0.0,
        )


class P34AllocProbeSourceTests(unittest.TestCase):
    def test_probe_source_contract_markers_present(self) -> None:
        self.assertTrue(PROBE_SOURCE.is_file(), "probe source missing")
        text = PROBE_SOURCE.read_text(encoding="utf-8")
        for marker in (
            "dg.perf.p34_alloc_probe/1",
            "--alloc-report",
            "--alloc-label",
            "--alloc-top",
            "operator new",
            "operator delete",
            "GetProcessMemoryInfo",
            "dg::app::run_runtime_app",
        ):
            self.assertIn(marker, text)

    @unittest.skipUnless(COMMITTED_JSON.is_file(), "no real host evidence committed yet")
    def test_committed_evidence_schema_and_checks(self) -> None:
        tool = _load_tool()
        data = json.loads(COMMITTED_JSON.read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], tool.SCHEMA)
        self.assertTrue(data["checks_passed"], "committed evidence checks failed")
        self.assertEqual(data["config"]["ticks"], [60, 120, 240, 480])
        self.assertEqual(data["config"]["backends"], ["null", "software"])
        self.assertTrue(data["parity"]["all_equal"])
        for backend in data["config"]["backends"]:
            comp = data["comparison"][backend]
            self.assertEqual(comp["marginal"]["base"]["allocs_per_tick"] > 0, True)
            self.assertLessEqual(
                comp["marginal"]["new"]["allocs_per_tick"],
                comp["marginal"]["base"]["allocs_per_tick"],
            )
        if COMMITTED_MD.is_file():
            md = COMMITTED_MD.read_text(encoding="utf-8")
            self.assertIn("PENDING-HARDWARE", md)
            self.assertIn("## Deterministic output parity (CONFIRMED)", md)
            self.assertIn("Checks passed: **PASS**", md)


if __name__ == "__main__":
    unittest.main()
