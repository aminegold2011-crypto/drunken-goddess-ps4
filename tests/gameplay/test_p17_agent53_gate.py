#!/usr/bin/env python3
"""Unit tests for tools/gameplay/p17_agent53_gate.py (agent-53 helper slice).

Run from the repo root:

    python tests/gameplay/test_p17_agent53_gate.py
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GATE_PATH = REPO / "tools" / "gameplay" / "p17_agent53_gate.py"
if str(GATE_PATH.parent) not in sys.path:
    sys.path.insert(0, str(GATE_PATH.parent))

import p17_agent53_gate as gate  # noqa: E402


def _line(obj: dict) -> bytes:
    return (json.dumps(obj, separators=(",", ":"), sort_keys=True) +
            "\n").encode("utf-8")


def build_trace(scripts=("S1", "S2"), bp_payload=None, unknown=None,
                events_per_script=3, finish=True, diag_message=None,
                missing_targets=None):
    """Build a synthetic but schema/hash-consistent p70 JSONL trace."""
    body = []
    summaries = []
    kind_totals = {}
    cat_totals = {}
    unknown_totals = {}
    total_commands = 0
    total_events = 0
    total_diags = 0
    finished_count = 0
    all_missing = []
    for script in scripts:
        s_lines = []
        events = []
        s_unknown = {}
        s_missing = list(missing_targets or [])
        s_commands = 0
        s_diags = 0
        seq = 1
        ev = {
            "type": "event", "script": script, "sequence": seq,
            "kind": "script_started", "command_class": "",
            "command_name": "", "export_index": -1, "category": "lifecycle",
            "payload": {"root_export_index": 1},
        }
        events.append(ev)
        seq += 1
        if diag_message is not None and script == scripts[0]:
            dlines = []
            dlines.append(_line({
                "type": "diagnostic", "script": script, "index": 0,
                "message": diag_message,
            }))
            s_lines.extend(dlines)
            body.extend(dlines)
            s_diags += 1
            total_diags += 1
        while len(events) < events_per_script - 1:
            cls = "CBS_Command_Log"
            payload = {"message": "x"}
            kind = "log"
            category = "control"
            if bp_payload is not None:
                cls = "BP_ChobiCommand_HideCoinUI_C"
                payload = bp_payload
                kind = "bp_command"
                category = "soil"
            elif unknown is not None:
                cls = unknown
                payload = {"unknown_reason": "generic"}
                kind = "command"
                category = "unknown"
                s_unknown[cls] = s_unknown.get(cls, 0) + 1
            events.append({
                "type": "event", "script": script, "sequence": seq,
                "kind": kind, "command_class": cls,
                "command_name": cls + "_0", "export_index": 4 + seq,
                "category": category, "payload": payload,
            })
            s_commands += 1
            seq += 1
        events.append({
            "type": "event", "script": script, "sequence": seq,
            "kind": "script_finished", "command_class": "",
            "command_name": "", "export_index": -1,
            "category": "lifecycle", "payload": {},
        })
        kinds = {}
        cats = {}
        for ev in events:
            kinds[ev["kind"]] = kinds.get(ev["kind"], 0) + 1
            cats[ev["category"]] = cats.get(ev["category"], 0) + 1
            raw = _line(ev)
            s_lines.append(raw)
            body.append(raw)
        for k, v in kinds.items():
            kind_totals[k] = kind_totals.get(k, 0) + v
        for k, v in cats.items():
            cat_totals[k] = cat_totals.get(k, 0) + v
        for k, v in s_unknown.items():
            unknown_totals[k] = unknown_totals.get(k, 0) + v
        all_missing.extend(s_missing)
        total_commands += s_commands
        total_events += len(events)
        if finish:
            finished_count += 1
        summary = {
            "type": "script_summary", "script": script,
            "category": "Test", "status": "Finished" if finish else "Faulted",
            "finished": bool(finish), "faulted": not finish,
            "first_error": "" if finish else "boom",
            "events": len(events), "diagnostics": s_diags,
            "event_kinds": kinds, "route_categories": cats,
            "commands_executed": s_commands,
            "conditions_handled": 0, "conditions_unhandled": 0,
            "unknown_commands": sum(s_unknown.values()),
            "unknown_classes": s_unknown, "missing_targets": s_missing,
            "steps": 1, "timer_steps": 0, "advances": 0, "choices": 0,
            "externals": 0,
            "trace_hash": gate.fnv1a64_lines(s_lines),
        }
        summaries.append(summary)
        body.append(_line(summary))
    records_sha = hashlib.sha256(b"".join(body)).hexdigest()
    ev_diag_lines = []
    for raw in body:
        obj = json.loads(raw.decode("utf-8"))
        if obj.get("type") in ("event", "diagnostic"):
            ev_diag_lines.append(raw)
    suite = {
        "type": "suite_summary", "schema": gate.TRACE_SCHEMA,
        "records_sha256": records_sha,
        "suite_trace_hash": gate.fnv1a64_lines(ev_diag_lines),
        "scripts": len(summaries), "finished": finished_count,
        "faulted": len(summaries) - finished_count,
        "events": total_events, "diagnostics": total_diags,
        "commands_executed": total_commands,
        "unknown_commands": sum(unknown_totals.values()),
        "conditions_handled": 0, "conditions_unhandled": 0,
        "event_kinds": kind_totals, "route_categories": cat_totals,
        "unknown_classes": unknown_totals, "missing_targets": all_missing,
        "isolated": True, "strict_unknown_commands": False,
        "stop_on_missing_script": False,
        "ok": bool(finish),
        "error": "" if finish else "faulted",
        "auto_advance": True, "auto_resume_external": True,
        "bundle_sha256": "0" * 64, "default_choice": 0,
        "max_call_depth": 64, "max_choices_per_script": 10000,
        "max_commands_per_step": 100000, "max_steps": 100000,
        "step_seconds": 0.05, "vm_seed": 0,
    }
    data = b"".join(body) + _line(suite)
    return data


class TraceValidationTests(unittest.TestCase):
    def test_valid_synthetic_trace_passes(self):
        data = build_trace()
        result = gate.validate_trace_jsonl(
            data, expected_scripts=2, expect_isolated=True,
            expect_strict=False, require_zero_unknown=True,
            require_all_finished=True)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["policy_errors"], [])
        self.assertEqual(result["metrics"]["finished"], 2)
        self.assertEqual(result["metrics"]["events"], 6)

    def test_tampered_records_sha256_detected(self):
        data = build_trace()
        lines = data.splitlines(keepends=True)
        suite = json.loads(lines[-1])
        suite["records_sha256"] = "0" * 64
        lines[-1] = _line(suite)
        result = gate.validate_trace_jsonl(b"".join(lines), expected_scripts=2)
        self.assertTrue(any("records_sha256 mismatch" in e
                            for e in result["errors"]))

    def test_tampered_suite_trace_hash_detected(self):
        data = build_trace()
        lines = data.splitlines(keepends=True)
        suite = json.loads(lines[-1])
        suite["suite_trace_hash"] = "deadbeefdeadbeef"
        lines[-1] = _line(suite)
        result = gate.validate_trace_jsonl(b"".join(lines), expected_scripts=2)
        self.assertTrue(any("suite_trace_hash mismatch" in e
                            for e in result["errors"]))

    def test_tampered_per_script_trace_hash_detected(self):
        data = build_trace()
        lines = data.splitlines(keepends=True)
        for idx, raw in enumerate(lines):
            obj = json.loads(raw)
            if obj.get("type") == "script_summary" and \
                    obj.get("script") == "S1":
                obj["trace_hash"] = "0000000000000000"
                lines[idx] = _line(obj)
        result = gate.validate_trace_jsonl(b"".join(lines), expected_scripts=2)
        self.assertTrue(any("S1: trace_hash" in e
                            for e in result["errors"]))

    def test_bp_generic_payload_rejected(self):
        data = build_trace(bp_payload={
            "schema_mapped": False, "unknown_reason": "no schema"})
        result = gate.validate_trace_jsonl(data, expected_scripts=2)
        self.assertGreater(result["metrics"]["bp_bad_payload_count"], 0)
        self.assertTrue(any("BP command events" in e
                            for e in result["policy_errors"]))

    def test_bp_typed_payload_accepted(self):
        data = build_trace(bp_payload={
            "program": "HideCoinUI", "steps": 2, "schema_mapped": True})
        result = gate.validate_trace_jsonl(data, expected_scripts=2)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["metrics"]["bp_bad_payload_count"], 0)
        self.assertEqual(
            result["metrics"]["bp_event_counts"],
            {"BP_ChobiCommand_HideCoinUI_C": 2})

    def test_unknown_class_fails_zero_unknown_policy(self):
        data = build_trace(unknown="BP_ChobiCommand_HideCoinUI_C")
        result = gate.validate_trace_jsonl(
            data, expected_scripts=2, require_zero_unknown=True)
        self.assertTrue(any("unknown" in e for e in result["policy_errors"]))

    def test_faulted_script_fails_all_finished_policy(self):
        data = build_trace(finish=False)
        result = gate.validate_trace_jsonl(
            data, expected_scripts=2, require_all_finished=True)
        self.assertTrue(result["policy_errors"])
        self.assertEqual(result["metrics"]["faulted"], 2)

    def test_forbidden_diagnostic_rejected(self):
        data = build_trace(
            diag_message="condition BCS_ChobiCondition_X: unknown condition "
                         "class")
        result = gate.validate_trace_jsonl(data, expected_scripts=2)
        self.assertEqual(result["errors"], [])
        self.assertTrue(any("forbidden diagnostics" in e
                            for e in result["policy_errors"]))
        clean = build_trace(
            diag_message="condition CBS_Condition_ArgBool: ArgBool key not "
                         "set: IsFirst")
        result = gate.validate_trace_jsonl(clean, expected_scripts=2)
        self.assertEqual(result["errors"], [])
        self.assertFalse(any("forbidden diagnostics" in e
                             for e in result["policy_errors"]))

    def test_missing_target_policy(self):
        allowed = build_trace(
            missing_targets=[gate.MISSING_RUN_SCRIPT_TARGET])
        result = gate.validate_trace_jsonl(allowed, expected_scripts=2)
        self.assertEqual(result["errors"], [])
        self.assertFalse(any("unexpected missing target" in e
                             for e in result["policy_errors"]))
        unexpected = build_trace(
            missing_targets=["/Game/Bacchus/EventScript/Other/CS_Foo"])
        result = gate.validate_trace_jsonl(unexpected, expected_scripts=2)
        self.assertEqual(result["errors"], [])
        self.assertTrue(any("unexpected missing target" in e
                            for e in result["policy_errors"]))

    def test_hash_algorithm_self_consistent(self):
        self.assertEqual(gate.fnv1a64_lines([]), f"{1469598103934665603:016x}")
        self.assertEqual(gate.fnv1a64_lines([b"a"]),
                         f"{(1469598103934665603 ^ 97) * 1099511628211 & 0xffffffffffffffff:016x}")


class SourceScanTests(unittest.TestCase):
    def test_scan_strips_comments_and_extracts_literals(self):
        src = r'''
        // "CommentedOut"
        /* "BlockComment" */
        const char* a = "Literal";
        const char* b = R"raw(Raw "Literal")raw";
        char c = '"';
        '''
        masked, literals = gate.scan_cpp(src)
        self.assertNotIn("BlockComment", masked)
        self.assertNotIn("CommentedOut", literals)
        self.assertIn("Literal", literals)
        self.assertIn('Raw "Literal"', literals)
        self.assertIn("const char* a", masked)  # code outside strings stays
        self.assertNotIn("Literal", masked)

    def test_find_function_body_brace_matching(self):
        src = (
            "ScriptVm::Flow ScriptVm::handle_wait_seconds(const Export& e) {\n"
            "  if (x) { /* } */ const char* s = \"}\"; }\n"
            "  int wait = read(\"Seconds\");\n"
            "  return Flow::Continue;\n"
            "}\n"
        )
        masked, _ = gate.scan_cpp(src)
        body = gate.find_function_body(
            src, masked,
            r"ScriptVm::Flow\s+ScriptVm::handle_wait_seconds\s*\(")
        self.assertIsNotNone(body)
        self.assertIn("Seconds", body["literals"])

    def test_audit_class_coverage_full_and_short(self):
        commands = {"BCS_ChobiCommand_FadeOut": {}, "CBS_Command_Wait": {},
                    "BP_ChobiCommand_HideCoinUI_C": {}}
        conditions = {
            "BCS_ChobiCondition_AfterRetry": {},
            "BCS_ChobiCondition_BarDrinkUsed": {},
            "CBS_Condition_ArgBool": {},
        }
        literals = ["CBS_Command_Wait", "BCS_ChobiCommand_FadeOut",
                    "BP_ChobiCommand_HideCoinUI_C",
                    "BCS_ChobiCondition_AfterRetry", "BarDrinkUsed",
                    "CBS_Condition_ArgBool"]
        out = gate.audit_class_coverage(literals, commands, conditions)
        self.assertEqual(out["missing_commands"], [])
        self.assertEqual(out["missing_conditions"], [])
        self.assertEqual(out["conditions_full_matches"], 2)
        self.assertEqual(out["conditions_short_matches"], 1)
        self.assertEqual(out["conditions_present"], 3)

    def test_audit_class_coverage_reports_missing_comment_only_names(self):
        src = '// "BCS_ChobiCommand_Missing"\nconst char* x = "CBS_Command_Wait";\n'
        _, literals = gate.scan_cpp(src)
        out = gate.audit_class_coverage(
            literals, {"CBS_Command_Wait": {}, "BCS_ChobiCommand_Missing": {}},
            {"CBS_Condition_ArgBool": {}})
        self.assertEqual(out["missing_commands"], ["BCS_ChobiCommand_Missing"])
        self.assertEqual(out["missing_conditions"], ["CBS_Condition_ArgBool"])

    def _records(self, files):
        records = []
        for rel, text in files.items():
            masked, literals = gate.scan_cpp(text)
            records.append({"rel": rel, "text": text, "masked": masked,
                            "literals": literals})
        return records

    def test_audit_wait_sources_seconds_only(self):
        good = self._records({
            "src/story/src/vm.cpp": (
                "ScriptVm::Flow ScriptVm::handle_wait_seconds(const Export& e)"
                " {\n"
                "  double s = read(\"Seconds\");\n"
                "}\n"),
        })
        self.assertTrue(gate.audit_wait_sources(good)["ok"])
        bad = self._records({
            "src/story/src/vm.cpp": (
                "ScriptVm::Flow ScriptVm::handle_wait_seconds(const Export& e)"
                " {\n"
                "  double s = read(\"Seconds\");\n"
                "  if (!s) s = read(\"MaxWaitSeconds\");\n"
                "}\n"),
        })
        result = gate.audit_wait_sources(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any("MaxWaitSeconds" in e for e in result["errors"]))

    def test_audit_wait_sources_execute_wait_module(self):
        records = self._records({
            "src/story/src/vm.cpp": (
                "ScriptVm::Flow ScriptVm::handle_wait_seconds(const Export& e)"
                " {\n"
                "  recovered::execute_wait(e);\n"
                "}\n"),
            "src/story/src/recovered_core_handlers.cpp": (
                "WaitExecution execute_wait(const Export& e) {\n"
                "  double s = read(\"Seconds\");\n"
                "}\n"),
        })
        result = gate.audit_wait_sources(records)
        self.assertTrue(result["ok"], result["errors"])
        self.assertTrue(result["execute_wait_clean"])

    def test_audit_bp_sources_requires_module_and_dispatch_precedence(self):
        classes = gate.BP_CLASSES
        module = (
            "static const char* kClasses[] = {\n" +
            "".join(f'  "{c}",\n' for c in classes) +
            "};\nconst BpProgram* find_bp_program(const std::string& n) "
            "{ return nullptr; }\n"
        )
        good = self._records({
            "src/story/src/recovered_bp.cpp": module,
            "src/story/src/vm.cpp": (
                "if (find_bp_program(cls)) { execute_bp_program(e); }\n"
                "auto* h = find_command_handler(cls);\n"),
        })
        result = gate.audit_bp_sources(good)
        self.assertTrue(result["ok"], result["errors"])
        self.assertLess(result["bp_call_offset"], result["table_call_offset"])

        wrong_order = self._records({
            "src/story/src/recovered_bp.cpp": module,
            "src/story/src/vm.cpp": (
                "auto* h = find_command_handler(cls);\n"
                "if (find_bp_program(cls)) { execute_bp_program(e); }\n"),
        })
        result = gate.audit_bp_sources(wrong_order)
        self.assertFalse(result["ok"])
        self.assertTrue(any("before BP" in e for e in result["errors"]))

        no_bp = self._records({
            "src/story/src/vm.cpp": "auto* h = find_command_handler(cls);\n",
        })
        self.assertFalse(gate.audit_bp_sources(no_bp)["ok"])

    def test_audit_run_script_literals(self):
        lits = "".join(f'const char* s{i} = "{lit}";\n'
                       for i, lit in enumerate(
                           gate.RUN_SCRIPT_DIAGNOSTIC_LITERALS))
        records = self._records({"src/story/src/vm.cpp": lits})
        result = gate.audit_run_script_literals(records)
        self.assertTrue(result["ok"], result["missing"])
        legacy = self._records({
            "src/story/src/vm.cpp":
                'const char* s = "RunScript target not found: x";\n'})
        self.assertFalse(gate.audit_run_script_literals(legacy)["ok"])
        self.assertEqual(
            gate.audit_run_script_literals(legacy)["legacy_literal_count"], 1)

    def test_parse_test_summary(self):
        out = ("[==========] 23 test(s) run.\n"
               "[  PASSED  ] 23 test(s).\n"
               "[==========] 23 test(s) run, 0 failed\n")
        self.assertEqual(gate.parse_test_summary(out),
                         {"tests": 23, "failed": 0})
        self.assertEqual(
            gate.parse_test_summary("[==========] 19 test(s) run, 2 failed"),
            {"tests": 19, "failed": 2})
        self.assertIsNone(gate.parse_test_summary("no summary"))


class CliTests(unittest.TestCase):
    def test_missing_repo_returns_2(self):
        proc = subprocess.run(
            [sys.executable, str(GATE_PATH), "--repo",
             str(Path(tempfile.gettempdir()) / "does-not-exist-p17-gate"),
             "--skip-harness"],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 2)

    def test_missing_explicit_harness_returns_2(self):
        proc = subprocess.run(
            [sys.executable, str(GATE_PATH), "--repo", str(REPO),
             "--harness", str(Path(tempfile.gettempdir()) / "nope.exe")],
            capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 2)

    def test_static_failure_report_schema(self):
        with tempfile.TemporaryDirectory(prefix="p17_gate_test_") as tmp:
            tmp_repo = Path(tmp) / "repo"
            tmp_repo.mkdir()
            report = Path(tmp) / "report.json"
            proc = subprocess.run(
                [sys.executable, str(GATE_PATH), "--repo", str(tmp_repo),
                 "--skip-harness", "--json", str(report)],
                capture_output=True, text=True, timeout=120)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            payload = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema"], gate.GATE_SCHEMA)
            self.assertEqual(payload["summary"]["exit_code"], 1)
            statuses = {c["id"]: c["status"] for c in payload["checks"]}
            self.assertEqual(statuses["p09.contract_shape"], "FAIL")
            self.assertEqual(statuses["source.command_classes"], "FAIL")
            self.assertIn("RESULT:", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
