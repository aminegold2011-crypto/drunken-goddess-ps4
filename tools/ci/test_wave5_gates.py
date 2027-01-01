#!/usr/bin/env python3
"""Unit and integration tests for tools/ci/wave5_gates.py.

Run with:
    python tools/ci/test_wave5_gates.py -v
    python -m unittest tools.ci.test_wave5_gates -v

Standard library only (PyYAML workflow-policy tests skip when yaml is absent).
"""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS_CI = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_CI.parents[1]
if str(TOOLS_CI) not in sys.path:
    sys.path.insert(0, str(TOOLS_CI))

import wave5_gates as wg  # noqa: E402

PIN_CHECKOUT = "11d5960a326750d5838078e36cf38b85af677262"  # v4.4.0
PIN_UPLOAD = "ea165f8d65b6e75b540449e92b4886f43607fa02"  # v4.6.2


def _write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _ledger(ledger_id: str = "demo", claims=None, schema: str = wg.EVIDENCE_SCHEMA_ID) -> dict:
    if claims is None:
        claims = [
            {
                "id": "C1",
                "statement": "confirmed mechanic with exe address",
                "confidence": "confirmed",
                "sources": [{"type": "address", "value": "0x14448eb60"}],
                "verification": {"command": "python tools/rev/check.py", "sha256": "a" * 64},
            }
        ]
    return {"schema": schema, "ledger_id": ledger_id, "claims": claims}


VALID_REPORT = """# p37 - demo task

## Summary
Demo report.

## Findings
- Confirmed handler at 0x14448eb60. [ev:demo#C1]

## Verification
```
python tools/ci/wave5_gates.py run
WAVE5-CI: PASS
```
"""


class LedgerBasicTests(unittest.TestCase):
    def test_valid_ledger(self):
        problems, count = wg._validate_ledger_basic(_ledger(), "analysis/evidence/a.evidence.json")
        self.assertEqual(problems, [])
        self.assertEqual(count, 1)

    def test_invalid_schema_and_id(self):
        data = _ledger(schema="wrong")
        data["ledger_id"] = "  "
        problems, _ = wg._validate_ledger_basic(data, "x.json")
        self.assertTrue(any("schema" in p for p in problems))
        self.assertTrue(any("ledger_id" in p for p in problems))

    def test_claims_required(self):
        problems, count = wg._validate_ledger_basic({"schema": wg.EVIDENCE_SCHEMA_ID, "ledger_id": "x", "claims": []}, "x.json")
        self.assertEqual(count, 0)
        self.assertTrue(any("claims" in p for p in problems))

    def test_claim_fields_and_duplicates(self):
        claims = [
            {
                "id": "C1",
                "statement": "a",
                "confidence": "guess",
                "sources": [{"type": "rumour"}],
                "verification": {"command": ""},
            },
            {
                "id": "C1",
                "statement": "",
                "confidence": "unresolved",
                "sources": [],
                "verification": "nope",
            },
        ]
        problems, count = wg._validate_ledger_basic(_ledger(claims=claims), "x.json")
        self.assertEqual(count, 2)
        joined = "\n".join(problems)
        for needle in (
            "duplicate claim id",
            "invalid confidence",
            "invalid type",
            "verification.command",
            "sha256",
            "requires next_probe",
        ):
            self.assertIn(needle, joined)

    def test_hypothesis_with_next_probe_ok(self):
        claims = [
            {
                "id": "H1",
                "statement": "hypothesis",
                "confidence": "hypothesis",
                "sources": [{"type": "runtime_trace", "value": "trace.jsonl"}],
                "verification": {"command": "true", "source_sha256": "b" * 64},
                "next_probe": "decompile handler 0x140000000",
            }
        ]
        problems, _ = wg._validate_ledger_basic(_ledger(claims=claims), "x.json")
        self.assertEqual(problems, [])


class EvidenceGateTests(unittest.TestCase):
    def test_fallback_passes_with_ledger_and_report(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "analysis/evidence/demo.evidence.json", json.dumps(_ledger(), indent=2) + "\n")
            _write(root, "reports/tasks/p37.md", VALID_REPORT)
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("ledgers=1", res.detail)
            self.assertIn("reports=1", res.detail)
            self.assertIn("claims=1", res.detail)

    def test_fallback_ignores_non_wave5_reports(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "reports/tasks/p12.md", "# p12\n\n## Summary\nlegacy\n")
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("reports=0", res.detail)

    def test_fallback_checks_helper_reports(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bad = "# p70-agent-5 helper\n\n## Summary\nno verification here\n"
            _write(root, "reports/helpers/p70-agent-5.md", bad)
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("Verification" in p for p in res.problems))

    def test_fallback_rejects_bad_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "analysis/evidence/bad.evidence.json", "{not json\n")
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("invalid JSON" in p for p in res.problems))

    def test_fallback_rejects_schema_tagged_json_in_evidence_dir(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            data = _ledger()
            data["claims"][0]["confidence"] = "nonsense"
            _write(root, "analysis/evidence/tagged.json", json.dumps(data))
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("confidence" in p for p in res.problems))

    def test_fallback_report_without_evidence_markers_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = (
                "# p40 - x\n\n## Summary\nDid things.\n\n## Verification\n"
                "Looks good to me, everything works.\n"
            )
            _write(root, "reports/tasks/p40.md", report)
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("no concrete evidence" in p for p in res.problems))

    def test_fallback_report_with_explicit_blocker_passes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            report = (
                "# p41 - x\n\n## Summary\nBlocked.\n\n## Verification\n"
                "Not run: blocker, no PS4 console available.\n"
            )
            _write(root, "reports/tasks/p41.md", report)
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)

    def test_fallback_unresolved_citation_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "reports/tasks/p37.md", VALID_REPORT)
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("unknown ledger" in p for p in res.problems))

    def test_fallback_shorthand_citation_needs_directive(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "analysis/evidence/demo.evidence.json", json.dumps(_ledger()))
            report = (
                "<!-- evidence-ledger: analysis/evidence/demo.evidence.json -->\n"
                "# p37 - x\n\n## Summary\nx [ev:C1]\n\n## Verification\nRan: PASS (0x14448eb60)\n"
            )
            _write(root, "reports/tasks/p37.md", report)
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            report2 = report.replace("demo.evidence.json", "missing.evidence.json")
            _write(root, "reports/tasks/p37.md", report2)
            res2 = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res2.status, "FAIL")
            self.assertTrue(any("not found" in p for p in res2.problems))

    def test_delegates_to_p76_validator_when_present(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            stub = (
                "import json, sys\n"
                "args = sys.argv[1:]\n"
                "out = args[args.index('--json-out') + 1]\n"
                "payload = {'schema': 'dgps4.evidence-check.v1', 'status': 'pass',\n"
                "           'summary': {'ledgers': 2, 'claims': 5, 'errors': 0,\n"
                "                       'warnings': 1, 'reports_scanned': 7}}\n"
                "open(out, 'w', encoding='utf-8').write(json.dumps(payload))\n"
                "print('EVIDENCE-VALIDATOR: PASS ledgers=2 claims=5 errors=0 warnings=1')\n"
                "sys.exit(0)\n"
            )
            _write(root, wg.EVIDENCE_VALIDATOR_REL, stub)
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("ledgers=2", res.detail)
            self.assertIn("claims=5", res.detail)
            self.assertIn("reports=7", res.detail)

    def test_delegates_to_p76_validator_failure(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            stub = (
                "import json, sys\n"
                "args = sys.argv[1:]\n"
                "out = args[args.index('--json-out') + 1]\n"
                "payload = {'schema': 'dgps4.evidence-check.v1', 'status': 'fail',\n"
                "           'summary': {'ledgers': 1, 'claims': 1, 'errors': 1,\n"
                "                       'warnings': 0, 'reports_scanned': 0}}\n"
                "open(out, 'w', encoding='utf-8').write(json.dumps(payload))\n"
                "print('EVIDENCE-VALIDATOR: FAIL ledgers=1 claims=1 errors=1 warnings=0')\n"
                "print('[ERROR] bad.md:1: x')\n"
                "sys.exit(1)\n"
            )
            _write(root, wg.EVIDENCE_VALIDATOR_REL, stub)
            res = wg.gate_evidence(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertIn("exited 1", res.detail)
            self.assertTrue(any("bad.md" in p for p in res.problems))


class PlaceholderGateTests(unittest.TestCase):
    def test_skip_when_absent(self):
        with tempfile.TemporaryDirectory() as td:
            res = wg.gate_placeholder_scan(wg.GateContext(Path(td)))
            self.assertEqual(res.status, "SKIP")
            self.assertIn("not present", res.detail)

    def test_runs_candidate_with_gate_flag(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            scanner = (
                "import json, sys\n"
                "args = sys.argv[1:]\n"
                "if '--gate' in args:\n"
                "    print('PLACEHOLDER-SCAN: PASS hits=0 baseline=0')\n"
                "    sys.exit(0)\n"
                "print('unexpected args', args)\n"
                "sys.exit(1)\n"
            )
            _write(root, "tools/qa/scan_placeholders.py", scanner)
            res = wg.gate_placeholder_scan(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("PLACEHOLDER-SCAN: PASS", res.detail)

    def test_failure_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            scanner = "import sys\nprint('PLACEHOLDER-SCAN: FAIL hits=3')\nsys.exit(1)\n"
            _write(root, "tools/qa/scan_placeholders.py", scanner)
            res = wg.gate_placeholder_scan(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertIn("exited 1", res.detail)
            self.assertTrue(any("hits=3" in p for p in res.problems))

    def test_retries_without_args_when_gate_flag_unrecognised(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            scanner = (
                "import sys\n"
                "args = sys.argv[1:]\n"
                "if args:\n"
                "    print('error: unrecognized arguments: ' + ' '.join(args))\n"
                "    sys.exit(2)\n"
                "print('SCAN OK')\n"
                "sys.exit(0)\n"
            )
            _write(root, "tools/qa/placeholder_gate.py", scanner)
            res = wg.gate_placeholder_scan(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)

    def test_env_override_path(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "custom/scan.py", "print('custom ok')\n")
            with mock.patch.dict("os.environ", {wg.PLACEHOLDER_SCANNER_ENV: "custom/scan.py"}):
                res = wg.gate_placeholder_scan(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("custom/scan.py", res.detail)

    def test_glob_discovers_nonstandard_tool_path(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "tools/qa/placeholder_gate.py", "print('GLOB SCAN: PASS')\n")
            res = wg.gate_placeholder_scan(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("tools/qa/placeholder_gate.py", res.detail)
            self.assertIn("GLOB SCAN: PASS", res.detail)

    def test_glob_ignores_unit_tests(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "tools/qa/test_placeholder_scan.py", "raise SystemExit(1)\n")
            res = wg.gate_placeholder_scan(wg.GateContext(root))
            self.assertEqual(res.status, "SKIP")

    def test_p77_scanner_uses_documented_gate_args_and_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            scanner = (
                "import sys\n"
                "args = sys.argv[1:]\n"
                "expected = ['--gate', '--strict-stale', '--baseline', 'analysis/placeholder_scan.json']\n"
                "if args != expected:\n"
                "    print('unexpected args: ' + ' '.join(args))\n"
                "    sys.exit(2)\n"
                "print('PLACEHOLDER-SCAN: PASS new=0 stale=0 baseline=716')\n"
                "sys.exit(0)\n"
            )
            _write(root, wg.P77_SCANNER_REL, scanner)
            _write(root, wg.P77_BASELINE_REL, '{"schema": "dgps4.placeholder-baseline.v1"}\n')
            res = wg.gate_placeholder_scan(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("PLACEHOLDER-SCAN: PASS", res.detail)
            self.assertIn("stale=0", res.detail)

    def test_p77_scanner_without_baseline_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            scanner = "print('SHOULD NOT RUN')\n"
            _write(root, wg.P77_SCANNER_REL, scanner)
            res = wg.gate_placeholder_scan(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertIn("baseline", res.detail)
            self.assertTrue(any("analysis/placeholder_scan.json" in p for p in res.problems))

    def test_p77_scanner_gate_failure(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            scanner = (
                "import sys\n"
                "print('PLACEHOLDER-SCAN: FAIL new=2 stale=1')\n"
                "print('  src/ui/fake.cpp:14: new finding')\n"
                "sys.exit(1)\n"
            )
            _write(root, wg.P77_SCANNER_REL, scanner)
            _write(root, wg.P77_BASELINE_REL, "{}\n")
            res = wg.gate_placeholder_scan(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertIn("exited 1", res.detail)
            self.assertTrue(any("new=2" in p for p in res.problems))

    def test_env_args_override(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            scanner = (
                "import sys\n"
                "args = sys.argv[1:]\n"
                "if args == ['check', '--root', '.']:\n"
                "    print('CUSTOM CHECK: PASS')\n"
                "    sys.exit(0)\n"
                "print('unexpected args: ' + ' '.join(args))\n"
                "sys.exit(2)\n"
            )
            _write(root, "tools/qa/placeholder_gate.py", scanner)
            env = {
                wg.PLACEHOLDER_SCANNER_ENV: "tools/qa/placeholder_gate.py",
                wg.PLACEHOLDER_SCANNER_ARGS_ENV: "check --root .",
            }
            with mock.patch.dict("os.environ", env):
                res = wg.gate_placeholder_scan(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("CUSTOM CHECK: PASS", res.detail)


class DeterministicProbesTests(unittest.TestCase):
    def test_skip_when_none_present(self):
        with tempfile.TemporaryDirectory() as td:
            res = wg.gate_deterministic_probes(wg.GateContext(Path(td)))
            self.assertEqual(res.status, "SKIP")

    def test_runs_present_probes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "tools/parity/run_parity.py", "print('PARITY GATE PASS entries: 6')\n")
            res = wg.gate_deterministic_probes(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("p14-parity-gate", res.detail)
            self.assertIn("PARITY GATE PASS", res.detail)

    def test_probe_failure_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "tools/parity/run_parity.py", "import sys\nprint('boom')\nsys.exit(3)\n")
            _write(root, "tools/rev/check_bar_rules_vectors.py", "print('159/159 PASS')\n")
            res = wg.gate_deterministic_probes(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertIn("p14-parity-gate", res.detail)
            self.assertTrue(any("exited 3" in p for p in res.problems))

    def test_real_repo_hygiene_for_probe_registry(self):
        rels = [entry[1] for entry in wg.DETERMINISTIC_PROBES]
        self.assertEqual(len(rels), len(set(rels)))
        for rel in rels:
            self.assertTrue(rel.endswith(".py"), rel)


class HostModulesGateTests(unittest.TestCase):
    def _fixture(self, root: Path) -> None:
        module_count = 20
        names = ["core", "boot"] + [f"m{i:02d}" for i in range(1, module_count - 1)]
        root_cmake = ["cmake_minimum_required(VERSION 3.16)", "project(fixture)"]
        for name in names[2:]:
            root_cmake.append(f"add_subdirectory(src/{name})")
            root_cmake.append(f"add_subdirectory(tests/{name})")
        _write(root, "CMakeLists.txt", "\n".join(root_cmake) + "\n")
        for name in names[2:]:
            _write(root, f"src/{name}/CMakeLists.txt", "add_library(x INTERFACE)\n")
            _write(root, f"tests/{name}/CMakeLists.txt", "add_test(NAME t COMMAND true)\n")
        required = {name: tuple(f"{name}.case{i}" for i in range(5)) for name in names}
        inventory = (
            "REQUIRED_MODULE_TESTS = " + repr(required) + "\n"
            "REQUIRED_CTEST_TESTS = tuple(n for v in REQUIRED_MODULE_TESTS.values() for n in v)\n"
        )
        _write(root, "tools/ci/host_test_inventory.py", inventory)

    def test_passes_when_all_modules_wired(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            res = wg.gate_host_modules(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("src modules wired=18/18", res.detail)
            self.assertIn("tests modules wired=18/18", res.detail)
            self.assertIn("inventory=20 modules/100 tests", res.detail)

    def test_detects_unwired_test_module(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            cm = (root / "CMakeLists.txt").read_text(encoding="utf-8")
            cm = cm.replace("add_subdirectory(tests/m03)\n", "")
            (root / "CMakeLists.txt").write_text(cm, encoding="utf-8")
            res = wg.gate_host_modules(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("tests/m03" in p for p in res.problems))

    def test_detects_nested_unreachable_module(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            _write(root, "src/orphan/CMakeLists.txt", "add_library(o INTERFACE)\n")
            res = wg.gate_host_modules(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("src/orphan" in p for p in res.problems))

    def test_follows_transitive_and_variable_add_subdirectory(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            cm = (root / "CMakeLists.txt").read_text(encoding="utf-8")
            cm = cm.replace("add_subdirectory(tests/m03)\n", "")
            cm = cm.replace(
                "add_subdirectory(src/m03)",
                'add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/src/m03")',
            )
            (root / "CMakeLists.txt").write_text(cm, encoding="utf-8")
            sub = (root / "src/m03/CMakeLists.txt").read_text(encoding="utf-8")
            sub += 'add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/../../tests/m03")\n'
            (root / "src/m03/CMakeLists.txt").write_text(sub, encoding="utf-8")
            res = wg.gate_host_modules(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)

    def test_missing_inventory_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            (root / "tools/ci/host_test_inventory.py").unlink()
            res = wg.gate_host_modules(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("host_test_inventory.py" in p for p in res.problems))


class ArtifactBudgetGateTests(unittest.TestCase):
    def test_passes_small_tree(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "analysis/evidence/demo.evidence.json", json.dumps(_ledger()) + "\n")
            _write(root, "analysis/other.json", "{}\n")
            res = wg.gate_artifact_budget(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("wave5 artifacts: 1 files", res.detail)

    def test_wave5_file_over_budget_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p = root / "analysis/rev/big.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"{" + b" " * (wg.WAVE5_ARTIFACT_MAX_BYTES + 1) + b"}")
            res = wg.gate_artifact_budget(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("exceeds wave-5 artifact per-file budget" in p for p in res.problems))

    def test_crlf_and_bad_json_and_suffix(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p = root / "analysis/qa/scan.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b'{"a": 1}\r\n')
            _write(root, "analysis/qa/broken.json", "{oops\n")
            _write(root, "analysis/qa/blob.bin", "abc\n")
            res = wg.gate_artifact_budget(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            joined = "\n".join(res.problems)
            self.assertIn("CR byte", joined)
            self.assertIn("invalid JSON", joined)
            self.assertIn("unsupported wave-5 artifact suffix", joined)

    def test_file_count_budget(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "analysis/a.json", "{}\n")
            _write(root, "analysis/b.json", "{}\n")
            _write(root, "analysis/c.json", "{}\n")
            with mock.patch.object(wg, "ANALYSIS_MAX_FILES", 2):
                res = wg.gate_artifact_budget(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("exceeding budget 2" in p for p in res.problems))

    def test_total_bytes_budget(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write(root, "analysis/a.json", "{}\n")
            with mock.patch.object(wg, "ANALYSIS_MAX_TOTAL_BYTES", 1):
                res = wg.gate_artifact_budget(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("exceeding budget" in p for p in res.problems))


def _workflow_validate() -> str:
    return f"""name: validate-repo
on:
  push:
    branches:
      - main
  pull_request:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  validate:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@{PIN_CHECKOUT} # v4.4.0
        with:
          persist-credentials: false
  wave5-gates:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@{PIN_CHECKOUT} # v4.4.0
      - run: |
          python tools/ci/wave5_gates.py run --profile full
      - uses: actions/upload-artifact@{PIN_UPLOAD} # v4.6.2
"""


def _workflow_build_host() -> str:
    return f"""name: build-host
on:
  push:
    branches:
      - main
  pull_request:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  linux-gcc:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@{PIN_CHECKOUT} # v4.4.0
      - run: python3 tools/ci/wave5_gates.py run --profile host
  windows-msvc:
    runs-on: windows-latest
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@{PIN_CHECKOUT} # v4.4.0
      - run: python tools/ci/wave5_gates.py run --profile host
"""


def _workflow_other() -> str:
    return """name: other
on:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  job:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - run: echo ok
"""


@unittest.skipIf(wg._load_yaml() is None, "PyYAML not installed")
class WorkflowPolicyGateTests(unittest.TestCase):
    def _fixture(self, root: Path) -> None:
        _write(root, ".github/workflows/validate-repo.yml", _workflow_validate())
        _write(root, ".github/workflows/build-host.yml", _workflow_build_host())
        _write(root, ".github/workflows/other.yml", _workflow_other())

    def test_passes_valid_fixture(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            res = wg.gate_workflow_policy(wg.GateContext(root))
            self.assertEqual(res.status, "PASS", res.problems)
            self.assertIn("3 workflow file(s) parsed", res.detail)

    def test_skip_without_yaml(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(wg, "_load_yaml", return_value=None):
                res = wg.gate_workflow_policy(wg.GateContext(Path(td)))
            self.assertEqual(res.status, "SKIP")

    def test_missing_timeout_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            _write(
                root,
                ".github/workflows/other.yml",
                _workflow_other().replace("    timeout-minutes: 5\n", ""),
            )
            res = wg.gate_workflow_policy(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("timeout-minutes" in p for p in res.problems))

    def test_unpinned_action_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            _write(
                root,
                ".github/workflows/build-host.yml",
                _workflow_build_host().replace(f"@{PIN_CHECKOUT}", "@v4"),
            )
            res = wg.gate_workflow_policy(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("not the reviewed pin" in p for p in res.problems))

    def test_unknown_action_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            _write(
                root,
                ".github/workflows/validate-repo.yml",
                _workflow_validate()
                + f"      - uses: evil/action@{'c' * 40}\n",
            )
            res = wg.gate_workflow_policy(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("allowlist" in p for p in res.problems))

    def test_secret_reference_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            _write(
                root,
                ".github/workflows/build-host.yml",
                _workflow_build_host().replace("python3 tools", "python3 ${{ secrets.TOKEN }} tools"),
            )
            res = wg.gate_workflow_policy(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("secrets." in p for p in res.problems))

    def test_write_permissions_fail(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            text = _workflow_validate().replace("permissions:\n  contents: read", "permissions:\n  contents: write")
            _write(root, ".github/workflows/validate-repo.yml", text)
            res = wg.gate_workflow_policy(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("permissions" in p for p in res.problems))

    def test_missing_wave5_job_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            _write(
                root,
                ".github/workflows/validate-repo.yml",
                _workflow_validate().replace("wave5-gates:", "other-job:"),
            )
            res = wg.gate_workflow_policy(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("wave5-gates job" in p for p in res.problems))

    def test_missing_build_host_gate_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            _write(
                root,
                ".github/workflows/build-host.yml",
                _workflow_build_host().replace("--profile host", "--profile rev"),
            )
            res = wg.gate_workflow_policy(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("build-host.yml" in p for p in res.problems))

    def test_invalid_yaml_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            _write(root, ".github/workflows/broken.yml", "name: [unclosed\n")
            res = wg.gate_workflow_policy(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("YAML parse error" in p for p in res.problems))

    def test_pull_request_target_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._fixture(root)
            _write(
                root,
                ".github/workflows/other.yml",
                _workflow_other().replace("workflow_dispatch:", "workflow_dispatch:\n  pull_request_target:"),
            )
            res = wg.gate_workflow_policy(wg.GateContext(root))
            self.assertEqual(res.status, "FAIL")
            self.assertTrue(any("pull_request_target" in p for p in res.problems))

    def test_real_repo_workflows_pass_policy(self):
        res = wg.gate_workflow_policy(wg.GateContext(REPO_ROOT))
        self.assertEqual(res.status, "PASS", res.problems)


class RunnerAndCliTests(unittest.TestCase):
    def _minimal_repo(self, root: Path) -> None:
        # A tiny tree where full-profile gates pass or skip cleanly.
        _write(root, "CMakeLists.txt", "add_subdirectory(src/a)\nadd_subdirectory(tests/a)\n")
        _write(root, "src/a/CMakeLists.txt", "add_library(a INTERFACE)\n")
        _write(root, "tests/a/CMakeLists.txt", "add_test(NAME t COMMAND true)\n")
        names = ["core", "boot"] + [f"m{i:02d}" for i in range(1, 19)]
        required = {name: tuple(f"{name}.c{i}" for i in range(5)) for name in names}
        # inventory needs real module dirs for 18 synthetic modules; add them
        root_cmake = ["add_subdirectory(src/a)", "add_subdirectory(tests/a)"]
        for name in names[2:]:
            root_cmake.append(f"add_subdirectory(src/{name})")
            root_cmake.append(f"add_subdirectory(tests/{name})")
            _write(root, f"src/{name}/CMakeLists.txt", "add_library(x INTERFACE)\n")
            _write(root, f"tests/{name}/CMakeLists.txt", "add_test(NAME t COMMAND true)\n")
        _write(root, "CMakeLists.txt", "\n".join(root_cmake) + "\n")
        _write(
            root,
            "tools/ci/host_test_inventory.py",
            "REQUIRED_MODULE_TESTS = " + repr(required) + "\n"
            "REQUIRED_CTEST_TESTS = tuple(n for v in REQUIRED_MODULE_TESTS.values() for n in v)\n",
        )
        _write(root, "analysis/evidence/demo.evidence.json", json.dumps(_ledger()) + "\n")
        _write(root, "reports/tasks/p37.md", VALID_REPORT)
        _write(root, ".github/workflows/validate-repo.yml", _workflow_validate())
        _write(root, ".github/workflows/build-host.yml", _workflow_build_host())
        _write(root, ".github/workflows/other.yml", _workflow_other())

    def test_profile_selection_and_json_summary(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._minimal_repo(root)
            json_out = root / "out" / "w5.json"
            summary_out = root / "summary.md"
            results, payload = wg.run_gates(root, list(wg.PROFILES["host"]), profile="host")
            self.assertEqual([r.id for r in results], ["host-modules", "artifact-budget"])
            self.assertEqual(payload["schema"], wg.SCHEMA)
            self.assertEqual(payload["status"], "pass")
            self.assertEqual(payload["summary"]["total"], 2)
            # CLI run with --profile full and exhausted optional gates: no failures.
            proc = subprocess.run(
                [
                    sys.executable,
                    str(TOOLS_CI / "wave5_gates.py"),
                    "run",
                    "--root",
                    str(root),
                    "--profile",
                    "full",
                    "--json-out",
                    str(json_out),
                    "--summary-out",
                    str(summary_out),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout)
            data = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(data["schema"], wg.SCHEMA)
            self.assertEqual(data["profile"], "full")
            self.assertGreaterEqual(data["summary"]["passed"], 2)
            self.assertEqual(data["summary"]["failed"], 0)
            md = summary_out.read_text(encoding="utf-8")
            self.assertIn("### Wave-5 CI gates", md)
            self.assertIn("**WAVE5-CI: PASS**", md)
            self.assertIn("| `evidence` | PASS |", md)

    def test_json_output_is_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._minimal_repo(root)
            a = root / "a.json"
            b = root / "b.json"
            for out in (a, b):
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(TOOLS_CI / "wave5_gates.py"),
                        "run",
                        "--root",
                        str(root),
                        "--gate",
                        "host-modules",
                        "--gate",
                        "artifact-budget",
                        "--json-out",
                        str(out),
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_cli_failure_exit_code_and_problems(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._minimal_repo(root)
            _write(root, "tools/qa/scan_placeholders.py", "import sys\nprint('FAIL')\nsys.exit(1)\n")
            out = root / "w5.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(TOOLS_CI / "wave5_gates.py"),
                    "run",
                    "--root",
                    str(root),
                    "--gate",
                    "placeholder-scan",
                    "--json-out",
                    str(out),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout)
            self.assertIn("WAVE5-CI: FAIL", proc.stdout)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["status"], "fail")
            self.assertEqual(data["summary"]["failed"], 1)
            self.assertIn("problems", data["gates"][0])

    def test_cli_unknown_gate_and_missing_root(self):
        proc = subprocess.run(
            [sys.executable, str(TOOLS_CI / "wave5_gates.py"), "run", "--gate", "nope"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 2)
        proc2 = subprocess.run(
            [
                sys.executable,
                str(TOOLS_CI / "wave5_gates.py"),
                "run",
                "--root",
                str(Path(tempfile.gettempdir()) / "definitely-missing-wave5-root"),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc2.returncode, 2)

    def test_list_json(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = wg.main(["list", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["schema"], "dgps4.wave5-gates-list.v1")
        ids = [g["id"] for g in data["gates"]]
        self.assertEqual(ids, list(wg.GATE_ORDER))
        for entry in data["gates"]:
            self.assertTrue(entry["profiles"])

    def test_gate_exception_becomes_fail(self):
        with tempfile.TemporaryDirectory() as td:
            def boom(ctx):
                raise RuntimeError("synthetic")

            with mock.patch.dict(wg.GATES, {"evidence": boom}):
                results, payload = wg.run_gates(Path(td), ["evidence"], profile="custom")
            self.assertEqual(results[0].status, "FAIL")
            self.assertIn("RuntimeError", results[0].detail)
            self.assertEqual(payload["status"], "fail")

    def test_selftest_cli(self):
        proc = subprocess.run(
            [sys.executable, str(TOOLS_CI / "wave5_gates.py"), "selftest"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("WAVE5-GATES-SELFTEST", proc.stdout)

    def test_real_repo_full_profile_passes(self):
        results, payload = wg.run_gates(REPO_ROOT, list(wg.PROFILES["full"]), profile="full")
        failed = [(r.id, r.detail, r.problems) for r in results if r.status == "FAIL"]
        self.assertEqual(failed, [])
        self.assertGreaterEqual(payload["summary"]["passed"], 2)
        statuses = {r.id: r.status for r in results}
        for gid in ("evidence", "host-modules", "artifact-budget"):
            self.assertEqual(statuses[gid], "PASS", statuses)


if __name__ == "__main__":
    unittest.main(verbosity=2)
