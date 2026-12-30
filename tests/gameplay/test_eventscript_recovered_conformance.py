#!/usr/bin/env python3
"""Unittest suite for the independent p17 EventScript VM conformance oracle.

Covers ``tools/gameplay/recovered_oracle.py`` (agent-58 helper deliverable):

  * all 481 committed p09 vectors recomputed from the recovered contract,
    decoded assets, schema, handler table and raw p54 anomaly inputs;
  * proof that metadata recomputation never reads vector expected payloads
    and that behavioral outputs are computed from inputs only;
  * CLI ``--vectors`` / ``--vectors-out`` determinism, exit codes and
    tampered-vector failure reporting;
  * bit-exact host-profile trace conformance against the recorded C++
    ``dg_eventscript_harness`` summaries for six configurations, plus
    ``--compare`` / ``--trace-in`` exact and mismatch behaviour;
  * standard-library-only independence from the p09 reference modules.

Run from the repository root:
  python -m unittest tests.gameplay.test_eventscript_recovered_conformance -v
"""
from __future__ import annotations

import ast
import contextlib
import copy
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
ORACLE_DIR = ROOT / "tools" / "gameplay"
ORACLE_PATH = ORACLE_DIR / "recovered_oracle.py"
VECTORS_PATH = ROOT / "tests" / "vectors" / "eventscript_vm_vectors.json"
sys.path.insert(0, str(ORACLE_DIR))

import recovered_oracle as oracle  # noqa: E402

with open(VECTORS_PATH, encoding="utf-8") as handle:
    VECTORS = json.load(handle)

EXPECTED_CATEGORY_TOTALS = {
    "vm_core": 39,
    "commands": 173,
    "conditions": 53,
    "serialization": 42,
    "behavioral": 48,
    "scripts": 126,
}

HOST_SUMMARY_RE = re.compile(
    r"oracle host trace: scripts=(\d+) finished=(\d+) faulted=(\d+) "
    r"events=(\d+) diagnostics=(\d+) commands=(\d+) unknown=(\d+) "
    r"records_sha256=([0-9a-f]{64}) suite_trace_hash=([0-9a-f]{16})"
)

# Recorded outputs of the C++ dg_eventscript_harness.exe (p17 owner build,
# built from src/story + tests/event_runtime harness) for the same bundle and
# CLI configurations.  The oracle must reproduce every count, timestamp-free
# summary hash and line count exactly.
GOLDEN_HOST_TRACES = {
    "iso": {
        "args": [],
        "exit": 0,
        "expected": (
            126, 126, 0, 3217, 60, 4735, 18,
            "72d40e77d7725c9f5f84f68dc603f84cdbce706e5f1267f9309211fdfe224c37",
            "9638c7a5c062f99a", 3404,
        ),
    },
    "shared": {
        "args": ["--shared-state"],
        "exit": 0,
        "expected": (
            126, 126, 0, 3137, 60, 4624, 18,
            "e2051d27ae2d42f4adc6f223aab2185c08dd26c6ccfa8e9f015422c31655276e",
            "3b719ad0f943002a", 3324,
        ),
    },
    "strict": {
        "args": ["--strict-unknown"],
        "exit": 1,
        "expected": (
            126, 116, 10, 2518, 70, 3740, 10,
            "32a9b1af447979f522aad641845e0d6834a94f5ce01fa1df8ebea685ec8b7a74",
            "dc7e03e28703f147", 2715,
        ),
    },
    "win": {
        "args": ["--script", "CS_Battle_Win"],
        "exit": 0,
        "expected": (
            1, 1, 0, 58, 0, 107, 2,
            "5ded65e0ca7662bdf7d6075790d3d1a5935cd88fdef6db854e673c985c925eba",
            "00a755ed169966a6", 60,
        ),
    },
    "opts": {
        "args": [
            "--shared-state",
            "--seed", "999",
            "--step-seconds", "0.25",
            "--default-choice", "2",
            "--max-steps", "5000",
            "--stop-on-missing-script",
            "--arg-bool", "K=true",
            "--arg-int", "N=7",
            "--arg-str", "S=abc",
        ],
        "exit": 1,
        "expected": (
            126, 125, 0, 4641, 60, 6370, 146,
            "f559052a2550a7ac7483f9473f3ae131e1248fd936047e9059d94c103836b11c",
            "9e410eb69afa5679", 4828,
        ),
    },
    "multi": {
        "args": [
            "--script", "cs_battle_win",
            "--script", "CS_Battle_Lose",
            "--strict-unknown",
        ],
        "exit": 1,
        "expected": (
            2, 1, 1, 40, 1, 71, 1,
            "a574e6e18654d0c4bb8a330e0fdeab68ff4be4fbf9e2244abaa5aa17361e0ffb",
            "395209d3e2eb8ed7", 44,
        ),
    },
}


def _run_cli(args):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(ORACLE_PATH), *args],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        timeout=180,
    )


class VectorOracleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vector_oracle = oracle.VectorOracle()

    def test_all_481_committed_vectors_recomputed_and_pass(self):
        report = oracle.validate_vectors(self.vector_oracle)
        self.assertTrue(report["ok"], report["failures"][:3])
        self.assertEqual(report["schema"], "dgps4.recovered_oracle_vectors/1")
        self.assertEqual(report["total"], 481)
        self.assertEqual(report["passed"], 481)
        self.assertEqual(report["failed"], 0)
        self.assertEqual(report["failures"], [])
        self.assertEqual(report["source_checks"]["total"], 21)
        self.assertEqual(report["source_checks"]["passed"], 21)
        self.assertEqual(report["source_checks"]["failed"], 0)
        self.assertEqual(report["source_checks"]["failures"], [])
        got_categories = {
            name: entry["total"]
            for name, entry in report["categories"].items()
        }
        self.assertEqual(got_categories, EXPECTED_CATEGORY_TOTALS)
        for name, entry in report["categories"].items():
            self.assertEqual(entry["passed"], EXPECTED_CATEGORY_TOTALS[name], name)
            self.assertEqual(entry["failed"], 0, name)

    def test_metadata_recomputation_ignores_vector_file_contents(self):
        empty_oracle = oracle.VectorOracle(vectors={})
        self.assertEqual(
            empty_oracle._vm_core_vectors_actual(),
            self.vector_oracle._vm_core_vectors_actual(),
        )
        self.assertEqual(
            empty_oracle._command_vectors_actual(),
            self.vector_oracle._command_vectors_actual(),
        )
        self.assertEqual(
            empty_oracle._condition_vectors_actual(),
            self.vector_oracle._condition_vectors_actual(),
        )
        self.assertEqual(
            empty_oracle._serialization_vectors_actual(),
            self.vector_oracle._serialization_vectors_actual(),
        )
        self.assertEqual(
            empty_oracle._script_vectors_actual(),
            self.vector_oracle._script_vectors_actual(),
        )

    def test_behavioral_outputs_ignore_expected_payloads(self):
        corrupted = copy.deepcopy(VECTORS)
        self.assertTrue(corrupted["behavioral_vectors"])
        for vector in corrupted["behavioral_vectors"]:
            vector["expected"] = {"tampered": True}
        corrupted_oracle = oracle.VectorOracle(vectors=corrupted)
        self.assertEqual(
            corrupted_oracle._behavioral_vectors_actual(),
            self.vector_oracle._behavioral_vectors_actual(),
        )

    def test_tampered_metadata_vector_reports_exact_diff(self):
        corrupted = copy.deepcopy(VECTORS)
        target = next(
            vector
            for vector in corrupted["opcode_vectors"]["commands"]
            if vector["id"] == "command:CBS_Command_Comment"
        )
        target["opcode"] = "tampered-opcode"
        report = oracle.validate_vectors(oracle.VectorOracle(vectors=corrupted))
        self.assertFalse(report["ok"])
        self.assertEqual(report["failed"], 1)
        self.assertEqual(report["passed"], 480)
        self.assertEqual(len(report["failures"]), 1)
        failure = report["failures"][0]
        self.assertEqual(failure["category"], "commands")
        self.assertEqual(failure["id"], "command:CBS_Command_Comment")
        self.assertTrue(
            any(
                diff["path"] == "$.opcode"
                and diff["expected"] == "tampered-opcode"
                and diff["actual"] == "CBS_Command_Comment"
                for diff in failure["diff"]
            ),
            failure["diff"],
        )

    def test_tampered_behavioral_vector_reports_exact_diff(self):
        corrupted = copy.deepcopy(VECTORS)
        target = next(
            vector
            for vector in corrupted["behavioral_vectors"]
            if vector["id"] == "vm.slot84_false_runs_post_exec"
        )
        target["expected"]["post_exec_called"] = False
        report = oracle.validate_vectors(oracle.VectorOracle(vectors=corrupted))
        self.assertFalse(report["ok"])
        self.assertEqual(report["failed"], 1)
        failure = report["failures"][0]
        self.assertEqual(failure["category"], "behavioral")
        self.assertEqual(failure["id"], "vm.slot84_false_runs_post_exec")
        self.assertIn(
            {
                "path": "$.post_exec_called",
                "expected": False,
                "actual": True,
            },
            failure["diff"],
        )

    def test_cli_vector_mode_fails_with_detail_on_tampered_file(self):
        corrupted = copy.deepcopy(VECTORS)
        target = next(
            vector
            for vector in corrupted["serialization_vectors"]
            if vector["id"] == "default:Weight_omitted_475_uses_ctor_1.0"
        )
        target["default"] = -12345.0
        with tempfile.TemporaryDirectory() as tmp:
            tampered_path = Path(tmp) / "tampered_vectors.json"
            tampered_path.write_text(
                json.dumps(corrupted, ensure_ascii=False), encoding="utf-8"
            )
            stdout = io.StringIO()
            stderr = io.StringIO()
            with mock.patch.object(oracle, "VECTORS_PATH", tampered_path):
                with contextlib.redirect_stdout(stdout):
                    with contextlib.redirect_stderr(stderr):
                        code = oracle.main(["--vectors"])
            self.assertEqual(code, 1, stderr.getvalue())
            report = json.loads(stdout.getvalue())
            self.assertFalse(report["ok"])
            self.assertEqual(report["failed"], 1)
            self.assertEqual(report["failures"][0]["category"], "serialization")
            self.assertEqual(
                report["failures"][0]["id"],
                "default:Weight_omitted_475_uses_ctor_1.0",
            )


class CliVectorModeTests(unittest.TestCase):
    def test_vectors_cli_is_deterministic_and_standalone(self):
        first = _run_cli(["--vectors"])
        second = _run_cli(["--vectors"])
        self.assertEqual(first.returncode, 0, first.stderr.decode("utf-8", "replace"))
        self.assertEqual(second.returncode, 0)
        self.assertEqual(first.stdout, second.stdout)
        report = json.loads(first.stdout.decode("utf-8"))
        self.assertTrue(report["ok"])
        self.assertEqual(report["total"], 481)
        self.assertEqual(report["passed"], 481)
        self.assertEqual(report["failed"], 0)
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "vectors_report.json"
            missing_bundle = Path(tmp) / "does_not_exist_bundle.json"
            third = _run_cli(
                [
                    "--vectors",
                    "--vectors-out", str(out_path),
                    "--bundle", str(missing_bundle),
                ]
            )
            self.assertEqual(third.returncode, 0, third.stderr.decode("utf-8", "replace"))
            self.assertEqual(third.stdout, first.stdout)
            stdout_text = first.stdout.decode("utf-8").replace("\r\n", "\n")
            self.assertEqual(
                out_path.read_text(encoding="utf-8"), stdout_text
            )

    def test_argument_errors_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "out.json"
            cases = [
                ["--vectors-out", str(out_path)],
                ["--vectors", "--seed", "not-a-number"],
                ["--vectors", "--step-seconds", "nope"],
                ["--vectors", "--arg-int", "K=abc"],
                ["--vectors", "--unknown-flag"],
            ]
            for args in cases:
                with self.subTest(args=args):
                    result = _run_cli(args)
                    self.assertEqual(
                        result.returncode,
                        2,
                        result.stderr.decode("utf-8", "replace"),
                    )
                    if "--vectors-out" in args:
                        self.assertFalse(out_path.exists())


class HostTraceConformanceTests(unittest.TestCase):
    def test_six_recorded_cpp_harness_traces_match_summaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, spec in GOLDEN_HOST_TRACES.items():
                with self.subTest(config=name):
                    trace_path = Path(tmp) / ("trace_%s.jsonl" % name)
                    result = _run_cli(
                        [*spec["args"], "--host-trace", str(trace_path)]
                    )
                    self.assertEqual(
                        result.returncode,
                        spec["exit"],
                        result.stderr.decode("utf-8", "replace"),
                    )
                    stdout = result.stdout.decode("utf-8")
                    match = HOST_SUMMARY_RE.search(stdout)
                    self.assertIsNotNone(match, stdout)
                    observed = tuple(
                        int(value) if value.isdigit() else value
                        for value in match.groups()
                    ) + (len(trace_path.read_bytes().splitlines()),)
                    self.assertEqual(observed, spec["expected"])

    def test_compare_exact_trace_and_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            reference = Path(tmp) / "reference.jsonl"
            generated = _run_cli(
                ["--script", "CS_Battle_Win", "--host-trace", str(reference)]
            )
            self.assertEqual(generated.returncode, 0)
            self.assertEqual(len(reference.read_bytes().splitlines()), 60)

            exact = _run_cli(
                ["--trace-in", str(reference), "--compare", str(reference)]
            )
            self.assertEqual(exact.returncode, 0, exact.stderr.decode("utf-8"))
            exact_doc = json.loads(exact.stdout.decode("utf-8"))
            self.assertTrue(exact_doc["exact_match"])
            self.assertIsNone(exact_doc["first_diff"])
            self.assertEqual(exact_doc["line_count_reference"], 60)
            self.assertEqual(exact_doc["line_count_candidate"], 60)

            generated_compare = _run_cli(
                [
                    "--script", "CS_Battle_Win",
                    "--compare", str(reference),
                ]
            )
            self.assertEqual(generated_compare.returncode, 0)
            text = generated_compare.stdout.decode("utf-8")
            payload = json.loads(text[text.index("{"):])
            self.assertTrue(payload["exact_match"])
            self.assertIsNone(payload["first_diff"])

            lines = reference.read_text(encoding="utf-8").splitlines()
            self.assertGreaterEqual(len(lines), 2)
            tampered_line = lines[1]
            if tampered_line.endswith("}"):
                tampered_line = tampered_line[:-1] + ',"tampered":true}'
            else:
                tampered_line += " "
            lines[1] = tampered_line
            mutated = Path(tmp) / "mutated.jsonl"
            mutated.write_text("\n".join(lines) + "\n", encoding="utf-8")
            mismatch = _run_cli(
                ["--trace-in", str(reference), "--compare", str(mutated)]
            )
            self.assertEqual(mismatch.returncode, 1)
            mismatch_doc = json.loads(mismatch.stdout.decode("utf-8"))
            self.assertFalse(mismatch_doc["exact_match"])
            self.assertIsNotNone(mismatch_doc["first_diff"])


class IndependenceTests(unittest.TestCase):
    def test_oracle_imports_only_standard_library(self):
        tree = ast.parse(ORACLE_PATH.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".", 1)[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imported.add(node.module.split(".", 1)[0])
        allowed = {
            "__future__",
            "argparse",
            "collections",
            "hashlib",
            "json",
            "math",
            "pathlib",
            "re",
            "struct",
            "sys",
            "typing",
        }
        self.assertTrue(
            imported <= allowed,
            "unexpected imports: %s" % sorted(imported - allowed),
        )
        forbidden = {
            "eventscript_vm_reference",
            "vm_recovered_core",
            "vm_recovered_vectors",
            "verify_eventscript_vm_recovered",
        }
        self.assertFalse(imported & forbidden)

    def test_oracle_does_not_load_reference_modules_at_runtime(self):
        code = (
            "import sys; "
            "sys.path.insert(0, %r); "
            "import recovered_oracle; "
            "names = ['eventscript_vm_reference', 'vm_recovered_core', "
            "'vm_recovered_vectors', 'verify_eventscript_vm_recovered']; "
            "loaded = [n for n in names if n in sys.modules]; "
            "print(','.join(loaded))"
        ) % str(ORACLE_DIR)
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(ROOT),
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
        self.assertEqual(result.stdout.decode("utf-8").strip(), "")


if __name__ == "__main__":
    unittest.main()
