#!/usr/bin/env python3
"""Compile and exercise the p16 agent-38 C++ host hook (tools/parity/p16_agent38_host*).

The base tree has no recovered search/Fam/scoring runtime modules, so the
compiled host reports all three scenarios ``unavailable`` (exit 3 on emit) -
never a fabricated port trace.  When the recovered scoring runtime
(``src/gameplay/scoring_recovered.{h,cpp}``) is present in the tree, the
conditional test compiles the real binding and runs the scoring scenario
through the parity runner.

Compilation tests skip cleanly when no C++17 compiler is on PATH.
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.parity import p16_agent38_runner as p16_runner  # noqa: E402
from tools.parity import schema as parity_schema  # noqa: E402

HOST_SRC = REPO_ROOT / "tools" / "parity" / "p16_agent38_host.cpp"
HOST_HOOK = REPO_ROOT / "tools" / "parity" / "p16_agent38_host_hook.h"
SCENARIOS = [
    "p16_agent38_fam_flow",
    "p16_agent38_scoring_flow",
    "p16_agent38_search_flow",
]

WRITER_SELFTEST_SRC = r'''
#include "p16_agent38_host_hook.h"

#include <iostream>
#include <map>
#include <string>

int main(int argc, char** argv) {
  using namespace dg::parity::p16_agent38;
  if (argc < 2) return 2;
  HeaderOptions header;
  header.scenario = "p16_agent38_writer_selftest";
  header.screens = {"search", "result"};
  header.tick_rate = 60;
  header.provenance = "port-p16-agent38-writer-selftest";
  header.session = "p16_agent38_writer_selftest";
  header.capture_tool = "p16_agent38_writer_selftest";
  if (argc >= 3 && std::string(argv[2]) == "invalid") {
    try {
      TraceWriter bad(header);
      bad.event("bad name!", {});
    } catch (const TraceError& exc) {
      std::cerr << exc.what() << "\n";
      return 3;
    }
    return 0;
  }
  TraceWriter writer(header);
  writer.state("search", "enter", {{"raw", "selftest"}, {"stack_depth", 1}});
  writer.advance_tick();
  writer.rng("search.lcg", 2506959427ULL, 32);
  writer.event("writer.rng", {{"seed", 305419896LL}, {"unit", 0.5}});
  writer.score("xp.total", 29LL, 29LL, "battle_xp");
  writer.advance_tick();
  writer.state("search", "exit");
  writer.state("result", "enter", {{"from", "search"}});
  std::map<std::string, Scalar> counters;
  counters["steps"] = writer.steps();
  writer.finish("ok", "result", counters);
  TraceWriter::write_text_file_atomic(argv[1], writer.text());
  return 0;
}
'''


def find_compiler() -> Optional[str]:
    for name in ("g++", "clang++", "c++"):
        found = shutil.which(name)
        if found:
            return found
    return None


def call_runner(args: list) -> tuple:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = p16_runner.main([str(a) for a in args])
    return rc, out.getvalue(), err.getvalue()


def compile_cpp(
    compiler: str,
    sources: list,
    *,
    include_dirs: list,
    output: Path,
    cwd: Path,
) -> subprocess.CompletedProcess:
    argv = [compiler, "-std=c++17", "-O2", "-Wall", "-Wextra"]
    for include_dir in include_dirs:
        argv.append(f"-I{include_dir}")
    argv.extend(str(source) for source in sources)
    argv.extend(["-o", str(output)])
    return subprocess.run(
        argv,
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
        check=False,
    )


@unittest.skipUnless(find_compiler(), "no C++17 compiler on PATH")
class HostHookCompileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.compiler = find_compiler()
        assert cls.compiler is not None
        cls._tmp = tempfile.TemporaryDirectory(prefix="p16-a38-host-")
        cls.tmp_dir = Path(cls._tmp.name)
        cls.host_exe = cls.tmp_dir / (
            "p16_agent38_host.exe" if sys.platform == "win32" else "p16_agent38_host"
        )
        cls.compile_proc = compile_cpp(
            cls.compiler,
            [HOST_SRC],
            include_dirs=[REPO_ROOT / "tools" / "parity"],
            output=cls.host_exe,
            cwd=REPO_ROOT,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def setUp(self) -> None:
        self.assertEqual(
            self.compile_proc.returncode,
            0,
            "p16_agent38_host.cpp failed to compile:\n" + self.compile_proc.stderr,
        )
        self.assertTrue(self.host_exe.is_file())

    def run_host(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [str(self.host_exe), *args],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )

    def test_contract_version_and_scenario_list(self) -> None:
        version = self.run_host("--p16-contract-version")
        self.assertEqual(version.returncode, 0)
        self.assertEqual(version.stdout.strip(), "1")
        listed = self.run_host("--p16-list-scenarios")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        lines = [line for line in listed.stdout.splitlines() if line.strip()]
        self.assertEqual(len(lines), 3)
        parsed = [line.split("\t") for line in lines]
        self.assertEqual([parts[0] for parts in parsed], SCENARIOS)
        self.assertTrue(all(parts[1] == "unavailable" for parts in parsed))
        details = {parts[0]: parts[2] for parts in parsed}
        self.assertIn("scoring_recovered.h", details["p16_agent38_scoring_flow"])
        self.assertIn("agent-1/help-p16", details["p16_agent38_search_flow"])
        self.assertIn("agent-15/help-p16", details["p16_agent38_fam_flow"])

    def test_cli_usage_and_unavailable_exit_codes(self) -> None:
        help_proc = self.run_host("--help")
        self.assertEqual(help_proc.returncode, 0)
        self.assertIn("--p16-contract-version", help_proc.stdout)
        usage_proc = self.run_host()
        self.assertEqual(usage_proc.returncode, 2)
        self.assertIn("--p16-emit", usage_proc.stderr)
        unknown_flag = self.run_host("--definitely-not-a-flag")
        self.assertEqual(unknown_flag.returncode, 2)
        missing_out = self.run_host("--p16-emit", "p16_agent38_scoring_flow")
        self.assertEqual(missing_out.returncode, 2)
        unknown_scenario = self.run_host(
            "--p16-emit", "no_such_scenario", "--out", str(self.tmp_dir / "u.jsonl")
        )
        self.assertEqual(unknown_scenario.returncode, 2)
        self.assertIn("unknown scenario", unknown_scenario.stderr)
        out_path = self.tmp_dir / "not_emitted.jsonl"
        unavailable = self.run_host(
            "--p16-emit", "p16_agent38_scoring_flow", "--out", str(out_path)
        )
        self.assertEqual(unavailable.returncode, 3)
        self.assertIn("UNAVAILABLE scenario=p16_agent38_scoring_flow", unavailable.stderr)
        self.assertFalse(out_path.exists())

    def test_runner_probe_and_blocked_with_compiled_host(self) -> None:
        probe_rc, probe_out, probe_err = call_runner(
            ["probe", "--host-binary", str(self.host_exe), "--json"]
        )
        self.assertEqual(probe_rc, 0, probe_err)
        probe = json.loads(probe_out)
        self.assertTrue(probe["pass"])
        self.assertEqual(probe["contract_version"], "1")
        self.assertEqual(probe["host"]["kind"], "binary")
        self.assertEqual(
            [item["scenario"] for item in probe["scenarios"]], SCENARIOS
        )
        self.assertTrue(all(not item["available"] for item in probe["scenarios"]))
        self.assertNotIn(str(self.host_exe), probe_out)

        rc, out, _err = call_runner(
            [
                "run",
                "--scenario",
                "p16_agent38_scoring_flow",
                "--host-binary",
                str(self.host_exe),
                "--json",
            ]
        )
        self.assertEqual(rc, 3)
        result = json.loads(out)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["reason"], "host_scenario_unavailable")
        self.assertIn("scoring_recovered.h", result["message"])
        self.assertFalse(result["pass"])
        self.assertIsNone(result["diff"])

        rc_all, out_all, _ = call_runner(
            ["run-all", "--host-binary", str(self.host_exe), "--json"]
        )
        self.assertEqual(rc_all, 3)
        report = json.loads(out_all)
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(
            report["counts"], {"passed": 0, "failed": 0, "blocked": 3}
        )

    def test_trace_writer_selftest_emits_valid_port_trace(self) -> None:
        src = self.tmp_dir / "writer_selftest.cpp"
        src.write_bytes(WRITER_SELFTEST_SRC.encode("utf-8"))
        exe = self.tmp_dir / (
            "writer_selftest.exe" if sys.platform == "win32" else "writer_selftest"
        )
        proc = compile_cpp(
            self.compiler,
            [src],
            include_dirs=[REPO_ROOT / "tools" / "parity"],
            output=exe,
            cwd=REPO_ROOT,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out_path = self.tmp_dir / "writer_selftest.jsonl"
        run = subprocess.run(
            [str(exe), str(out_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        raw = out_path.read_bytes()
        self.assertNotIn(b"\r", raw)
        records = parity_schema.parse_trace_text(
            raw.decode("utf-8"), origin="writer_selftest"
        )
        self.assertEqual(
            [record["type"] for record in records],
            ["header", "state", "rng", "event", "score", "state", "state", "summary"],
        )
        self.assertEqual(records[0]["source"], "port")
        self.assertEqual(records[0]["scenario"], "p16_agent38_writer_selftest")
        self.assertEqual(records[2]["stream"], "search.lcg")
        self.assertEqual(records[2]["value"], 2506959427)
        self.assertEqual(records[2]["bits"], 32)
        self.assertEqual(records[4]["target"], "xp.total")
        self.assertEqual(records[4]["delta"], 29)
        self.assertEqual(records[6]["from"], "search")
        summary = records[-1]
        self.assertEqual(summary["counters"]["rng_draws"], 1)
        self.assertEqual(summary["counters"]["body_records"], 6)
        self.assertEqual(summary["counters"]["steps"], 2)

        invalid = subprocess.run(
            [str(exe), str(self.tmp_dir / "unused.jsonl"), "invalid"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(invalid.returncode, 3)
        self.assertIn("invalid event name", invalid.stderr)

    def _runtime_sources(self) -> list:
        """All recovered runtime implementation sources present in the tree.

        p16_agent38_host.cpp binds every runtime header that is on the include
        path, so once scoring/Fam/search are merged the translation unit needs
        every present implementation (plus the JSON reader) to link.
        """
        candidates = [
            REPO_ROOT / "src" / "gameplay" / "scoring_recovered.cpp",
            REPO_ROOT / "src" / "gameplay" / "fam_skill_runtime.cpp",
            REPO_ROOT / "src" / "gameplay" / "search_collection.cpp",
            REPO_ROOT / "src" / "gameplay" / "data" / "json.cpp",
        ]
        return [path for path in candidates if path.is_file()]

    def test_scoring_binding_when_recovered_runtime_is_merged(self) -> None:
        header = REPO_ROOT / "src" / "gameplay" / "scoring_recovered.h"
        impl = REPO_ROOT / "src" / "gameplay" / "scoring_recovered.cpp"
        json_impl = REPO_ROOT / "src" / "gameplay" / "data" / "json.cpp"
        if not (header.is_file() and impl.is_file() and json_impl.is_file()):
            self.skipTest(
                "recovered scoring runtime not merged in this tree "
                "(agent-36/help-p16 @ c09d52a); binding compile is evidenced in "
                "reports/helpers/p16-agent-38.md"
            )
        exe = self.tmp_dir / (
            "p16_agent38_host_scoring.exe"
            if sys.platform == "win32"
            else "p16_agent38_host_scoring"
        )
        proc = compile_cpp(
            self.compiler,
            [HOST_SRC, *self._runtime_sources()],
            include_dirs=[REPO_ROOT / "tools" / "parity", REPO_ROOT / "src"],
            output=exe,
            cwd=REPO_ROOT,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        listed = subprocess.run(
            [str(exe), "--p16-list-scenarios"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(listed.returncode, 0, listed.stderr)
        by_scenario = {
            parts[0]: parts[1]
            for parts in (line.split("\t") for line in listed.stdout.splitlines() if line.strip())
        }
        self.assertEqual(by_scenario["p16_agent38_scoring_flow"], "available")
        rc, out, err = call_runner(
            [
                "run",
                "--scenario",
                "p16_agent38_scoring_flow",
                "--host-binary",
                str(exe),
                "--json",
            ]
        )
        self.assertEqual(rc, 0, err)
        result = json.loads(out)
        self.assertTrue(result["pass"])
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["actual"]["source"], "port")
        self.assertEqual(result["golden"]["source"], "synthetic")
        self.assertEqual(result["diff"]["counts"]["mismatches"], 0)
        self.assertEqual(result["diff"]["counts"]["compared_record_pairs"], 168)

    def test_fam_binding_when_recovered_runtime_is_merged(self) -> None:
        header = REPO_ROOT / "src" / "gameplay" / "fam_skill_runtime.h"
        impl = REPO_ROOT / "src" / "gameplay" / "fam_skill_runtime.cpp"
        if not (header.is_file() and impl.is_file()):
            self.skipTest(
                "recovered Fam runtime not merged in this tree "
                "(agent-15/help-p16 @ 2a0b3a4); binding compile is evidenced in "
                "reports/helpers/p16-agent-38.md"
            )
        exe = self.tmp_dir / (
            "p16_agent38_host_fam.exe"
            if sys.platform == "win32"
            else "p16_agent38_host_fam"
        )
        proc = compile_cpp(
            self.compiler,
            [HOST_SRC, *self._runtime_sources()],
            include_dirs=[REPO_ROOT / "tools" / "parity", REPO_ROOT / "src"],
            output=exe,
            cwd=REPO_ROOT,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        listed = subprocess.run(
            [str(exe), "--p16-list-scenarios"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(listed.returncode, 0, listed.stderr)
        by_scenario = {
            parts[0]: parts[1]
            for parts in (line.split("\t") for line in listed.stdout.splitlines() if line.strip())
        }
        self.assertEqual(by_scenario["p16_agent38_fam_flow"], "available")
        rc, out, err = call_runner(
            [
                "run",
                "--scenario",
                "p16_agent38_fam_flow",
                "--host-binary",
                str(exe),
                "--json",
            ]
        )
        self.assertEqual(rc, 0, err)
        result = json.loads(out)
        self.assertTrue(result["pass"])
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["actual"]["source"], "port")
        self.assertEqual(result["golden"]["source"], "synthetic")
        self.assertEqual(result["diff"]["counts"]["mismatches"], 0)
        self.assertEqual(result["diff"]["counts"]["compared_record_pairs"], 76)

    def test_search_binding_when_recovered_runtime_is_merged(self) -> None:
        header = REPO_ROOT / "src" / "gameplay" / "search_collection.h"
        impl = REPO_ROOT / "src" / "gameplay" / "search_collection.cpp"
        json_impl = REPO_ROOT / "src" / "gameplay" / "data" / "json.cpp"
        if not (header.is_file() and impl.is_file() and json_impl.is_file()):
            self.skipTest(
                "recovered search runtime not merged in this tree "
                "(agent-1/help-p16 @ b8cf9bf)"
            )
        header_text = header.read_text(encoding="utf-8", errors="replace")
        if "native_acquire_soul" not in header_text or "NativeLcg32" not in header_text:
            self.skipTest(
                "search_collection.h present but lacks the recovered native API "
                "(agent-1/help-p16 @ b8cf9bf)"
            )
        exe = self.tmp_dir / (
            "p16_agent38_host_search.exe"
            if sys.platform == "win32"
            else "p16_agent38_host_search"
        )
        proc = compile_cpp(
            self.compiler,
            [HOST_SRC, *self._runtime_sources()],
            include_dirs=[REPO_ROOT / "tools" / "parity", REPO_ROOT / "src"],
            output=exe,
            cwd=REPO_ROOT,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        listed = subprocess.run(
            [str(exe), "--p16-list-scenarios"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(listed.returncode, 0, listed.stderr)
        by_scenario = {
            parts[0]: parts[1]
            for parts in (line.split("\t") for line in listed.stdout.splitlines() if line.strip())
        }
        self.assertEqual(by_scenario["p16_agent38_search_flow"], "available")
        rc, out, err = call_runner(
            [
                "run",
                "--scenario",
                "p16_agent38_search_flow",
                "--host-binary",
                str(exe),
                "--json",
            ]
        )
        self.assertEqual(rc, 0, err)
        result = json.loads(out)
        self.assertTrue(result["pass"])
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["actual"]["source"], "port")
        self.assertEqual(result["golden"]["source"], "synthetic")
        self.assertEqual(result["diff"]["counts"]["mismatches"], 0)
        self.assertEqual(result["diff"]["counts"]["compared_record_pairs"], 76)


if __name__ == "__main__":
    unittest.main()
