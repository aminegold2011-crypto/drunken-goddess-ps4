#!/usr/bin/env python3
"""Tests for the p16 agent-38 host-hook parity runner (fixture host contract).

A tiny Python fixture host implements the documented ``--p16-*`` process
contract and emits controlled ``source: "port"`` traces derived from the
committed synthetic reference traces, so the runner can be tested end-to-end
without any recovered C++ runtime compiled in.  The fixture never touches the
committed corpus.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.parity import goldens as parity_goldens  # noqa: E402
from tools.parity import p16_agent38_runner as p16_runner  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402

PARITY_DIR = REPO_ROOT / "tools" / "parity"
MANIFEST = PARITY_DIR / "p16_agent38_manifest.json"
GOLDEN_DIR = PARITY_DIR / "p16_agent38_goldens"
SCENARIOS = [
    "p16_agent38_fam_flow",
    "p16_agent38_scoring_flow",
    "p16_agent38_search_flow",
]

FIXTURE_HOST = r'''import json
import os
import sys
import time
from pathlib import Path


def arg_value(flag):
    if flag not in sys.argv:
        return None
    index = sys.argv.index(flag)
    return sys.argv[index + 1] if index + 1 < len(sys.argv) else None


def dump(rows):
    return "".join(
        json.dumps(row, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        + "\n"
        for row in rows
    )


mode = os.environ.get("P16_FIXTURE_MODE", "port_rewrite")

if "--help" in sys.argv or "-h" in sys.argv:
    print("fixture host for p16_agent38_runner tests")
    sys.exit(0)

if "--p16-contract-version" in sys.argv:
    sys.stdout.write(os.environ.get("P16_FIXTURE_VERSION", "1") + "\n")
    sys.exit(0)

if "--p16-list-scenarios" in sys.argv:
    list_mode = os.environ.get("P16_FIXTURE_LIST_MODE", "ok")
    if list_mode == "error":
        sys.stderr.write("fixture list failed\n")
        sys.exit(1)
    if list_mode == "malformed":
        print("p16_agent38_scoring_flow\tmaybe\tbad")
        sys.exit(0)
    if list_mode == "missing":
        print("p16_agent38_other_flow\tavailable\tother")
        sys.exit(0)
    for scenario in (
        "p16_agent38_search_flow",
        "p16_agent38_scoring_flow",
        "p16_agent38_fam_flow",
    ):
        unavailable = (
            list_mode == "scoring_unavailable"
            and scenario == "p16_agent38_scoring_flow"
        )
        if unavailable:
            print(scenario + "\tunavailable\tfixture understanding unavailable")
        else:
            print(scenario + "\tavailable\tfixture binding")
    sys.exit(0)

if "--p16-emit" in sys.argv:
    scenario = arg_value("--p16-emit")
    out_path = arg_value("--out")
    if os.environ.get("DG_PARITY") != "1":
        sys.stderr.write("DG_PARITY=1 not set\n")
        sys.exit(9)
    if mode == "emit_unavailable":
        sys.stderr.write("UNAVAILABLE scenario=" + str(scenario) + ": fixture binding missing\n")
        sys.exit(3)
    if mode == "emit_error":
        sys.stderr.write("fixture runtime exploded\n")
        sys.exit(1)
    if mode == "emit_no_output":
        sys.exit(0)
    if mode == "emit_timeout":
        time.sleep(4)
        sys.exit(0)
    golden_path = Path(os.environ["P16_FIXTURE_GOLDEN"]) / (str(scenario) + ".jsonl")
    rows = [
        json.loads(line)
        for line in golden_path.read_bytes().decode("utf-8").splitlines()
    ]
    if mode in ("port_rewrite", "port_numeric", "mismatch", "header_mismatch"):
        rows[0]["source"] = "port"
        rows[0]["provenance"] = "port-fixture-" + str(scenario)
        rows[0]["capture_tool"] = "p16_agent38_fixture_host"
    if mode == "port_numeric":
        mutated = False
        for row in rows:
            if row.get("type") == "event" and isinstance(row.get("data"), dict):
                for key in sorted(row["data"]):
                    value = row["data"][key]
                    if isinstance(value, float):
                        row["data"][key] = value + 1e-7
                        mutated = True
                        break
            if mutated:
                break
        if not mutated:
            sys.stderr.write("no float field to perturb\n")
            sys.exit(7)
    elif mode == "mismatch":
        mutated = False
        for row in rows:
            if row.get("type") == "event" and isinstance(row.get("data"), dict) and row["data"]:
                key = sorted(row["data"])[0]
                value = row["data"][key]
                if isinstance(value, bool):
                    row["data"][key] = not value
                elif isinstance(value, (int, float)):
                    row["data"][key] = value + 1
                else:
                    row["data"][key] = str(value) + "_tampered"
                mutated = True
                break
        if not mutated:
            sys.stderr.write("no event field to tamper\n")
            sys.exit(7)
    elif mode == "header_mismatch":
        rows[0]["scenario"] = "p16_agent38_other_scenario"
    elif mode not in ("port_rewrite", "synthetic_source", "invalid_trace", "invalid_utf8"):
        sys.stderr.write("unknown fixture mode " + str(mode) + "\n")
        sys.exit(2)

    if mode == "invalid_trace":
        Path(out_path).write_bytes(b"not json\n")
        sys.exit(0)
    if mode == "invalid_utf8":
        Path(out_path).write_bytes(b"\xff\xfe\n")
        sys.exit(0)
    if mode == "synthetic_source":
        out_bytes = golden_path.read_bytes()
    else:
        out_bytes = dump(rows).encode("utf-8")
    Path(out_path).write_bytes(out_bytes)
    sys.exit(0)

sys.stderr.write("unknown fixture invocation: " + " ".join(sys.argv[1:]) + "\n")
sys.exit(2)
'''


def call_runner(args: list) -> tuple:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = p16_runner.main([str(a) for a in args])
    return rc, out.getvalue(), err.getvalue()


def fixture_command(script: Path) -> str:
    exe = sys.executable.replace("\\", "/")
    path = str(script).replace("\\", "/")
    return f'"{exe}" "{path}"'


class RunnerFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="p16-a38-fixture-")
        cls.tmp_dir = Path(cls._tmp.name)
        cls.script = cls.tmp_dir / "fixture_host.py"
        cls.script.write_bytes(FIXTURE_HOST.encode("utf-8"))
        cls.host_cmd = fixture_command(cls.script)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    @contextlib.contextmanager
    def fixture_env(self, mode: str = "port_rewrite", **extra: str):
        values = {
            "P16_FIXTURE_GOLDEN": str(GOLDEN_DIR),
            "P16_FIXTURE_MODE": mode,
        }
        values.update(extra)
        with mock.patch.dict(os.environ, values):
            yield

    def test_list_json_reports_separate_manifest(self) -> None:
        rc, out, err = call_runner(["list", "--json"])
        self.assertEqual(rc, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["schema"], "dg-parity-p16-agent38-list-v1")
        self.assertEqual(payload["manifest"], "tools/parity/p16_agent38_manifest.json")
        self.assertEqual(
            payload["manifest_sha256"],
            hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        )
        self.assertEqual(
            [item["scenario"] for item in payload["scenarios"]], SCENARIOS
        )
        for item in payload["scenarios"]:
            self.assertEqual(item["source"], "synthetic")
            self.assertTrue(item["replay"].endswith(".replay.json"))

    def test_list_text_and_manifest_gaps_stay_documented(self) -> None:
        rc, out, _err = call_runner(["list"])
        self.assertEqual(rc, 0)
        self.assertIn("p16 agent-38 scenarios", out)
        for scenario in SCENARIOS:
            self.assertIn(scenario, out)

    def test_probe_json_contract_fixture(self) -> None:
        with self.fixture_env():
            rc, out, err = call_runner(
                ["probe", "--host-command", self.host_cmd, "--json"]
            )
        self.assertEqual(rc, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["schema"], "dg-parity-p16-agent38-probe-v1")
        self.assertTrue(payload["pass"])
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["contract_version"], "1")
        self.assertEqual(
            [item["scenario"] for item in payload["scenarios"]], SCENARIOS
        )
        self.assertTrue(all(item["available"] for item in payload["scenarios"]))
        self.assertEqual(payload["host"]["kind"], "command")

    def test_run_all_fixture_port_traces_pass(self) -> None:
        with self.fixture_env():
            rc, out, err = call_runner(
                ["run-all", "--host-command", self.host_cmd, "--json"]
            )
        self.assertEqual(rc, 0, err)
        report = json.loads(out)
        self.assertEqual(report["schema"], "dg-parity-p16-agent38-run-all-v1")
        self.assertTrue(report["pass"])
        self.assertEqual(report["status"], "passed")
        self.assertEqual(
            report["counts"], {"passed": 3, "failed": 0, "blocked": 0}
        )
        self.assertEqual([r["scenario"] for r in report["results"]], SCENARIOS)
        for result in report["results"]:
            self.assertTrue(result["pass"])
            self.assertEqual(result["status"], "passed")
            self.assertEqual(result["profile"], "exact")
            self.assertIsNone(result["reason"])
            self.assertEqual(result["golden"]["source"], "synthetic")
            self.assertEqual(result["actual"]["source"], "port")
            self.assertTrue(result["diff"]["pass"])
            self.assertEqual(result["diff"]["counts"]["mismatches"], 0)
            self.assertEqual(result["host"]["emit_exit_code"], 0)
            self.assertEqual(
                result["diff"]["counts"]["compared_record_pairs"],
                result["golden"]["records"] - 1,
            )

    def test_run_all_reports_blocked_when_one_scenario_unavailable(self) -> None:
        with self.fixture_env(P16_FIXTURE_LIST_MODE="scoring_unavailable"):
            rc, out, err = call_runner(
                ["run-all", "--host-command", self.host_cmd, "--json"]
            )
        self.assertEqual(rc, 3, err)
        report = json.loads(out)
        self.assertEqual(report["status"], "blocked")
        self.assertFalse(report["pass"])
        self.assertEqual(
            report["counts"], {"passed": 2, "failed": 0, "blocked": 1}
        )
        blocked = [r for r in report["results"] if r["status"] == "blocked"]
        self.assertEqual([r["scenario"] for r in blocked], ["p16_agent38_scoring_flow"])
        self.assertEqual(blocked[0]["reason"], "host_scenario_unavailable")
        self.assertIn("unavailable", blocked[0]["message"])
        self.assertIsNone(blocked[0]["diff"])

    def test_emit_exit_3_is_blocked_not_failed(self) -> None:
        with self.fixture_env("emit_unavailable"):
            rc, out, err = call_runner(
                [
                    "run",
                    "--scenario",
                    "p16_agent38_scoring_flow",
                    "--host-command",
                    self.host_cmd,
                    "--json",
                ]
            )
        self.assertEqual(rc, 3, err)
        result = json.loads(out)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["reason"], "host_unavailable")
        self.assertEqual(result["host"]["emit_exit_code"], 3)
        self.assertIn("fixture binding missing", result["message"])
        self.assertFalse(result["pass"])

    def test_synthetic_source_is_rejected_for_host_trace(self) -> None:
        with self.fixture_env("synthetic_source"):
            rc, out, err = call_runner(
                [
                    "run",
                    "--scenario",
                    "p16_agent38_scoring_flow",
                    "--host-command",
                    self.host_cmd,
                    "--json",
                ]
            )
        self.assertEqual(rc, 1, err)
        result = json.loads(out)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["reason"], "port_source_required")
        self.assertEqual(result["actual"]["source"], "synthetic")
        self.assertIn("'port'", result["message"])
        self.assertIsNone(result["diff"])

    def test_mismatch_fails_and_diff_is_capped(self) -> None:
        with self.fixture_env("mismatch"):
            rc, out, err = call_runner(
                [
                    "run",
                    "--scenario",
                    "p16_agent38_scoring_flow",
                    "--host-command",
                    self.host_cmd,
                    "--json",
                ]
            )
        self.assertEqual(rc, 1, err)
        result = json.loads(out)
        self.assertFalse(result["pass"])
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["reason"], "diff_mismatch")
        diff = result["diff"]
        self.assertFalse(diff["pass"])
        self.assertGreaterEqual(diff["counts"]["mismatches"], 1)
        self.assertEqual(diff["mismatches_total"], diff["counts"]["mismatches"])
        self.assertLessEqual(
            len(diff["mismatches"]), p16_runner.MAX_MISMATCHES_REPORTED
        )

    def test_header_mismatch_reason(self) -> None:
        with self.fixture_env("header_mismatch"):
            rc, out, err = call_runner(
                [
                    "run",
                    "--scenario",
                    "p16_agent38_scoring_flow",
                    "--host-command",
                    self.host_cmd,
                    "--json",
                ]
            )
        self.assertEqual(rc, 1, err)
        result = json.loads(out)
        self.assertEqual(result["reason"], "header_mismatch")
        self.assertEqual(result["diff"]["counts"]["mismatches"], 1)
        self.assertEqual(result["diff"]["mismatches"][0]["kind"], "header_mismatch")

    def test_numeric_profile_override_accepts_small_float_delta(self) -> None:
        args = [
            "run",
            "--scenario",
            "p16_agent38_fam_flow",
            "--host-command",
            self.host_cmd,
            "--json",
        ]
        with self.fixture_env("port_numeric"):
            rc_exact, out_exact, _ = call_runner(args)
            rc_numeric, out_numeric, err_numeric = call_runner(
                args + ["--profile", "numeric"]
            )
        self.assertEqual(rc_exact, 1)
        exact = json.loads(out_exact)
        self.assertEqual(exact["profile"], "exact")
        self.assertEqual(exact["reason"], "diff_mismatch")
        self.assertEqual(rc_numeric, 0, err_numeric)
        numeric = json.loads(out_numeric)
        self.assertTrue(numeric["pass"])
        self.assertEqual(numeric["profile"], "numeric")
        self.assertEqual(numeric["policy"]["float_abs"], 1e-6)
        self.assertGreater(numeric["diff"]["max_float_delta"], 0.0)

    def test_invalid_trace_and_invalid_utf8_fail(self) -> None:
        for mode in ("invalid_trace", "invalid_utf8"):
            with self.subTest(mode=mode), self.fixture_env(mode):
                rc, out, _err = call_runner(
                    [
                        "run",
                        "--scenario",
                        "p16_agent38_search_flow",
                        "--host-command",
                        self.host_cmd,
                        "--json",
                    ]
                )
                self.assertEqual(rc, 1)
                result = json.loads(out)
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["reason"], "invalid_trace")

    def test_missing_output_and_emit_error_and_timeout(self) -> None:
        with self.fixture_env("emit_no_output"):
            rc, out, _ = call_runner(
                ["run", "--scenario", "p16_agent38_search_flow",
                 "--host-command", self.host_cmd, "--json"]
            )
        self.assertEqual(rc, 1)
        result = json.loads(out)
        self.assertEqual(result["reason"], "missing_output")

        with self.fixture_env("emit_error"):
            rc, out, _ = call_runner(
                ["run", "--scenario", "p16_agent38_search_flow",
                 "--host-command", self.host_cmd, "--json"]
            )
        self.assertEqual(rc, 1)
        result = json.loads(out)
        self.assertEqual(result["reason"], "host_error")
        self.assertEqual(result["host"]["emit_exit_code"], 1)
        self.assertIn("fixture runtime exploded", result["message"])

        with self.fixture_env("emit_timeout"):
            rc, out, _ = call_runner(
                ["run", "--scenario", "p16_agent38_search_flow",
                 "--host-command", self.host_cmd, "--timeout", "1.5", "--json"]
            )
        self.assertEqual(rc, 1)
        result = json.loads(out)
        self.assertEqual(result["reason"], "host_timeout")
        self.assertTrue(result["host"]["timed_out"])

    def test_missing_binary_is_blocked(self) -> None:
        rc, out, err = call_runner(
            [
                "run",
                "--scenario",
                "p16_agent38_scoring_flow",
                "--host-binary",
                str(self.tmp_dir / "does_not_exist.exe"),
                "--json",
            ]
        )
        self.assertEqual(rc, 3, err)
        result = json.loads(out)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["reason"], "host_binary_missing")
        self.assertIn("does_not_exist.exe", result["message"])
        self.assertNotIn(str(self.tmp_dir), out)

    def test_contract_version_mismatch_is_blocked(self) -> None:
        with self.fixture_env(P16_FIXTURE_VERSION="2"):
            rc, out, _ = call_runner(
                ["run", "--scenario", "p16_agent38_search_flow",
                 "--host-command", self.host_cmd, "--json"]
            )
            probe_rc, probe_out, _ = call_runner(
                ["probe", "--host-command", self.host_cmd, "--json"]
            )
        self.assertEqual(rc, 3)
        result = json.loads(out)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["reason"], "host_contract_unsupported")
        self.assertIn("expected contract version '1'", result["message"])
        self.assertEqual(probe_rc, 3)
        probe = json.loads(probe_out)
        self.assertFalse(probe["pass"])
        self.assertEqual(probe["reason"], "host_contract_unsupported")

    def test_list_failures_map_to_reasons(self) -> None:
        with self.fixture_env(P16_FIXTURE_LIST_MODE="error"):
            rc, out, _ = call_runner(
                ["run", "--scenario", "p16_agent38_search_flow",
                 "--host-command", self.host_cmd, "--json"]
            )
            probe_rc, _probe_out, _ = call_runner(
                ["probe", "--host-command", self.host_cmd, "--json"]
            )
        self.assertEqual(rc, 1)
        self.assertEqual(json.loads(out)["reason"], "host_list_failed")
        self.assertEqual(probe_rc, 1)

        with self.fixture_env(P16_FIXTURE_LIST_MODE="malformed"):
            rc, out, _ = call_runner(
                ["run", "--scenario", "p16_agent38_search_flow",
                 "--host-command", self.host_cmd, "--json"]
            )
        self.assertEqual(rc, 1)
        self.assertEqual(json.loads(out)["reason"], "host_list_malformed")

        with self.fixture_env(P16_FIXTURE_LIST_MODE="missing"):
            rc, out, _ = call_runner(
                ["run", "--scenario", "p16_agent38_search_flow",
                 "--host-command", self.host_cmd, "--json"]
            )
        self.assertEqual(rc, 3)
        result = json.loads(out)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["reason"], "host_scenario_not_listed")

    def test_out_json_out_and_human_output(self) -> None:
        out_dir = self.tmp_dir / "kept"
        report_path = self.tmp_dir / "report.json"
        trace_path = out_dir / "scoring_port.jsonl"
        with self.fixture_env():
            rc, out, err = call_runner(
                [
                    "run",
                    "--scenario",
                    "p16_agent38_scoring_flow",
                    "--host-command",
                    self.host_cmd,
                    "--out",
                    trace_path,
                    "--json-out",
                    report_path,
                    "--json",
                ]
            )
            rc_human, human, err_human = call_runner(
                [
                    "run",
                    "--scenario",
                    "p16_agent38_scoring_flow",
                    "--host-command",
                    self.host_cmd,
                ]
            )
        self.assertEqual(rc, 0, err)
        self.assertEqual(rc_human, 0, err_human)
        report = json.loads(out)
        self.assertEqual(json.loads(report_path.read_text(encoding="utf-8")), report)
        self.assertEqual(report["actual"]["out"], "scoring_port.jsonl")
        self.assertNotIn(str(self.tmp_dir), out)
        records = parity_schema.parse_trace_file(trace_path)
        self.assertEqual(records[0]["source"], "port")
        self.assertEqual(len(records), 169)
        self.assertIn("PARITY P16 PASSED scenario=p16_agent38_scoring_flow", human)
        self.assertIn("mismatches=0", human)

    def test_run_json_report_is_deterministic(self) -> None:
        args = [
            "run",
            "--scenario",
            "p16_agent38_fam_flow",
            "--host-command",
            self.host_cmd,
            "--json",
        ]
        with self.fixture_env():
            rc1, out1, _ = call_runner(args)
            rc2, out2, _ = call_runner(args)
        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)
        self.assertEqual(out1, out2)
        self.assertNotIn(str(self.tmp_dir), out1)

    def test_usage_errors_return_exit_2(self) -> None:
        with self.fixture_env():
            rc_unknown, _out, err = call_runner(
                ["run", "--scenario", "nope", "--host-command", self.host_cmd]
            )
            rc_profile, _out2, err2 = call_runner(
                ["run", "--scenario", "p16_agent38_fam_flow",
                 "--host-command", self.host_cmd, "--profile", "bogus"]
            )
            rc_both, _out3, _err3 = call_runner(
                [
                    "run",
                    "--scenario",
                    "p16_agent38_fam_flow",
                    "--host-command",
                    self.host_cmd,
                    "--host-binary",
                    "host.exe",
                ]
            )
            rc_none, _out4, _err4 = call_runner(
                ["run", "--scenario", "p16_agent38_fam_flow"]
            )
        self.assertEqual(rc_unknown, 2)
        self.assertIn("USAGE ERROR", err)
        self.assertEqual(rc_profile, 2)
        self.assertIn("USAGE ERROR", err2)
        self.assertEqual(rc_both, 2)
        self.assertEqual(rc_none, 2)

    def test_runner_goldens_manifest_matches_main_manifest_is_separate(self) -> None:
        manifest = parity_goldens.load_manifest(MANIFEST)
        self.assertEqual(len(manifest["entries"]), 3)
        main_manifest = PARITY_DIR / "goldens" / "manifest.json"
        if main_manifest.is_file():
            self.assertNotEqual(
                hashlib.sha256(main_manifest.read_bytes()).hexdigest(),
                hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
            )
            self.assertNotIn("p16_agent38", main_manifest.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
