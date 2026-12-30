#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/p95_slice_wiring_audit_agent29.py."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO_ROOT / "tools" / "ps4" / "release_gate"
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import p95_slice_wiring_audit_agent29 as m  # noqa: E402


def _p86_tree(ok: bool = True) -> m.MemoryTree:
    t = m.MemoryTree()
    t.add(
        "src/gameplay/main_game_session.cpp",
        "scoring::evaluate_victory_coin_reward(input, hooks);\n"
        if ok
        else "deps.scoring_hooks.victory_coin_reward = [](const scoring::VictoryCoinInput&) "
        "-> std::optional<int> { return 100; };\n"
        "scoring::evaluate_victory_coin_reward(input, hooks);\n",
    )
    t.add(
        "src/gameplay/scoring.h",
        "recovered scoring logic; scoring_recovered facade\n"
        if ok
        else "clean-room scoring; scoring_recovered\n",
    )
    t.add(
        "src/gameplay/scoring.cpp",
        "0x144e0a7b0 kRuleXpCumulative scoring_recovered.json\n"
        if ok
        else "clean-room scoring; kRuleXpCumulative\n",
    )
    t.add(
        "src/scoring_ui/scoring_ui.h",
        "resolve_key kChoiceDefaultUseMoneyCount\n" if ok else "resolve_key\n",
    )
    t.add("analysis/gameplay/r15_full_round_trace.txt", "trace-new\n" * 20)
    if ok:
        t.add("tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp", "x" * 2000)
        t.add("reports/tasks/p86.md", "report\n" * 200)
    for path in m.P86_SLICE_PATHS:
        if not t.exists(path):
            t.add(path, "// slice file\n")
    return t


def _ready_verdict() -> dict:
    return {
        "tree": {"head": "a" * 40, "branch": "candidate", "dirty": False},
        "verdict": {
            "status": "RELEASE_READY",
            "exit_code": 0,
            "release_ready": True,
            "blockers": [],
        },
        "components": [{"id": "host_build_tests", "status": "PASS"}],
        "console_gates": {
            "gates_pass": 12,
            "gates_pending": 0,
            "gates_fail": 0,
            "run_dir_verified": True,
            "record_complete": True,
            "record_placeholder_fields": [],
        },
    }


class P86ScoringTests(unittest.TestCase):
    def test_identical_p86_tree_is_integrated(self):
        p86 = _p86_tree(True)
        cand = m.MemoryTree()
        cand._files = dict(p86._files)
        res = m.check_p86_scoring(cand, p86, None)
        self.assertTrue(res["closed"], res)
        self.assertEqual(res["state"], "INTEGRATED")
        self.assertEqual(res["identical_count"], res["slice_path_count"])

    def test_pre_p86_tree_with_coin_hook_is_not_integrated(self):
        p86 = _p86_tree(True)
        cand = _p86_tree(False)
        res = m.check_p86_scoring(cand, p86, None)
        self.assertFalse(res["closed"])
        self.assertNotEqual(res["state"], "INTEGRATED")
        sem = {c["id"]: c["pass"] for c in res["semantic_checks"]}
        self.assertFalse(sem["p86_no_synthetic_coin_hook"])
        self.assertFalse(sem["p86_scoring_h_recovered_facade"])
        self.assertFalse(sem["p86_scoring_cpp_p07_addresses"])
        self.assertFalse(sem["p86_scoring_ui_recovered_bindings"])

    def test_missing_files_are_reported(self):
        p86 = _p86_tree(True)
        cand = m.MemoryTree()
        res = m.check_p86_scoring(cand, p86, None)
        self.assertEqual(res["state"], "NOT_INTEGRATED")
        states = {row["state"] for row in res["matrix"]}
        self.assertIn("MISSING", states)
        self.assertFalse(res["conformance_test_present"])
        self.assertFalse(res["p86_report_present"])

    def test_trace_hash_mismatch_blocks_integration(self):
        p86 = _p86_tree(True)
        cand = m.MemoryTree()
        cand._files = dict(p86._files)
        cand.add("analysis/gameplay/r15_full_round_trace.txt", "different-trace\n")
        res = m.check_p86_scoring(cand, p86, None)
        self.assertFalse(res["trace"]["matches_p86"])
        self.assertFalse(res["closed"])


class EntryWiringTests(unittest.TestCase):
    def _base(self) -> m.MemoryTree:
        t = m.MemoryTree()
        for p in m.RUNTIME_FILES:
            t.add(p, "// runtime file\n")
        return t

    def test_auto_flow_detected(self):
        t = self._base()
        t.add(
            "src/ps4_app/ps4_entry.cpp",
            '#include "ps4_app/runtime_engine.h"\n'
            "class RecoveredFlowDriver {};\n"
            "void f(){ RuntimeEngine e; RecoveredFlowDriver flow(e); flow.advance(); }\n",
        )
        res = m.analyze_ps4_entry(t)
        self.assertEqual(res["entry_markers"]["flow_mode"], "AUTO_FLOW")
        self.assertTrue(res["entry_markers"]["unconditional_auto_advance"])
        self.assertFalse(res["p29_preserved"])

    def test_input_driven_flow_detected(self):
        t = self._base()
        t.add(
            "src/ps4_app/ps4_entry.cpp",
            '#include "ps4_app/runtime_engine.h"\n#include "ps4_app/runtime_entry_flow.h"\n'
            "void f(){ RuntimeEngine e; dispatchEntryFlowInput(e, *input_state, &exit_requested, &err); }\n",
        )
        t.add(
            "src/ps4_app/runtime_entry_flow.h",
            "bool dispatchEntryFlowInput(RuntimeEngine&, const FrameState&, bool*, std::string*);\n",
        )
        t.add(
            "src/ps4_app/runtime_entry_flow.cpp",
            "bool justPressed(){ return input.action(a).just_pressed; }\n"
            "selectEntryFlowCommand(); dispatchEntryFlowInput();\n" + "\n".join(m.FLOW_STATES),
        )
        res = m.analyze_ps4_entry(t)
        self.assertEqual(res["entry_markers"]["flow_mode"], "INPUT_DRIVEN")
        self.assertTrue(all(res["entry_flow_states"].values()))

    def test_unwired_entry(self):
        t = self._base()
        t.add("src/ps4_app/ps4_entry.cpp", "int main(){ return 0; }\n")
        res = m.analyze_ps4_entry(t)
        self.assertEqual(res["entry_markers"]["flow_mode"], "UNWIRED")

    def test_p29_preserved_requires_all_markers(self):
        t = self._base()
        for p in m.P29_FILES:
            t.add(p, "// p29 file\n")
        t.add(
            "src/ps4_app/ps4_entry.cpp",
            '#include "ps4_app/runtime_engine.h"\n#include "ps4_app/device_markers.h"\n'
            "void f(){ run_console_commands_check_cli(); simulate_fatal(); kSimulatedFatalMessage; }\n",
        )
        t.add(
            "src/ps4_app/ps4_runtime_ports.h",
            "struct Ps4RuntimeConfig { std::function<void()> frame_step; void stepFrame(double); };\n",
        )
        res = m.analyze_ps4_entry(t)
        self.assertTrue(res["p29_preserved"], res["entry_markers"])
        t.add("src/ps4_app/ps4_entry.cpp", "int main(){}\n")
        self.assertFalse(m.analyze_ps4_entry(t)["p29_preserved"])


class VerdictTruthTests(unittest.TestCase):
    def test_truthful_blocked(self):
        doc = {
            "verdict": {"status": "BLOCKED", "exit_code": 2, "release_ready": False, "blockers": ["x"]},
            "components": [{"id": "no_placeholder", "status": "FAIL"}],
            "console_gates": {"gates_pass": 0, "gates_pending": 12, "gates_fail": 0, "run_dir_verified": False},
        }
        c = m.classify_verdict(doc)
        self.assertTrue(c["truthful"])
        self.assertEqual(c["classification"], "TRUTHFUL_BLOCKED")
        self.assertFalse(c["release_ready_valid"])

    def test_fake_release_ready_rejected(self):
        doc = _ready_verdict()
        doc["console_gates"]["gates_pass"] = 0
        doc["console_gates"]["gates_pending"] = 12
        doc["console_gates"]["run_dir_verified"] = False
        c = m.classify_verdict(doc)
        self.assertFalse(c["truthful"])
        self.assertEqual(c["classification"], "FALSE_RELEASE_READY")
        self.assertGreaterEqual(len(c["truth_errors"]), 2)

    def test_valid_release_ready_accepted(self):
        c = m.classify_verdict(_ready_verdict())
        self.assertTrue(c["truthful"])
        self.assertTrue(c["release_ready_valid"])

    def test_release_ready_flag_on_blocked_rejected(self):
        doc = {
            "verdict": {"status": "BLOCKED", "exit_code": 2, "release_ready": True, "blockers": []},
            "components": [],
            "console_gates": {},
        }
        c = m.classify_verdict(doc)
        self.assertFalse(c["truthful"])
        self.assertEqual(c["classification"], "FALSE_RELEASE_READY")

    def test_zero_exit_with_blocked_inconsistent(self):
        doc = {"verdict": {"status": "BLOCKED", "exit_code": 0, "release_ready": False, "blockers": []}}
        c = m.classify_verdict(doc)
        self.assertEqual(c["classification"], "INCONSISTENT")

    def test_false_release_claim_scan(self):
        doc = m.MemoryTree(
            {
                "README.md": "Release ready: true\nnot release ready: false\nStatus: BLOCKED\n",
                "docs/project_status.md": "status: RELEASE_READY\nStatus: BLOCKED, not RELEASE_READY\n",
            }
        )
        hits = m.scan_false_release_claims(doc)
        self.assertEqual(len(hits), 2)
        ok = m.MemoryTree({"README.md": "Status: BLOCKED; not RELEASE_READY; never signed off for release.\n"})
        self.assertEqual(m.scan_false_release_claims(ok), [])


class GateBundleTests(unittest.TestCase):
    def test_stale_head_and_missing_p94_flagged(self):
        cand = m.MemoryTree(
            {
                "analysis/release_gate/final_verdict.json": json.dumps(
                    {
                        "tree": {"head": "b" * 40},
                        "verdict": {
                            "status": "BLOCKED",
                            "exit_code": 2,
                            "release_ready": False,
                            "blockers": ["x"],
                        },
                        "components": [{"id": "p28_runtime", "status": "BLOCKED"}],
                        "console_gates": {"gates_pass": 0, "gates_pending": 12, "gates_fail": 0},
                    }
                ),
                "README.md": "Status: BLOCKED\n",
            },
            commit="a" * 40,
        )
        res = m.check_gate_bundle(cand, "a" * 40)
        self.assertFalse(res["fresh_tree_head"])
        self.assertFalse(res["p94_report_present"])
        self.assertFalse(res["bundle_clean_for_signoff"])
        self.assertTrue(res["committed_verdict"]["truthful"])
        self.assertTrue(res["issues"])

    def test_missing_verdict(self):
        cand = m.MemoryTree({}, commit="a" * 40)
        res = m.check_gate_bundle(cand, "a" * 40)
        self.assertEqual(res["committed_verdict"]["classification"], "MISSING_VERDICT")
        self.assertFalse(res["bundle_clean_for_signoff"])


class BlockerClosureTests(unittest.TestCase):
    def _fixtures(self):
        p86 = {"closed": False, "state": "NOT_INTEGRATED"}
        entry = {
            "runtime_files": {k: True for k in m.RUNTIME_FILES},
            "runtime_files_present": True,
            "p29_files": {k: True for k in m.P29_FILES},
            "router_files": {k: False for k in m.INPUT_ROUTER_FILES},
            "gnm_scene3d_files": {k: False for k in m.GNM_SCENE3D_FILES},
            "p28_modules": {"RuntimeStateTelemetry": True, "bcs_runtime": True, "scene3d": False, "bcs_save": True},
            "entry_markers": {
                "runtime_engine_wired": True,
                "flow_mode": "AUTO_FLOW",
            },
            "p29_entry_markers": {},
            "frame_step_hook": {},
            "p29_preserved": True,
            "reports": {"p28": False, "p91": True, "p92": False},
            "p92_elf_anchor_hits": [],
            "warnings": [],
        }
        bundle = {
            "committed_verdict": {
                "component_statuses": {
                    "release_artifacts": "BLOCKED",
                    "parity_original": "BLOCKED",
                    "no_placeholder": "FAIL",
                    "p28_runtime": "BLOCKED",
                    "p30_release": "BLOCKED",
                    "docs_claims": "BLOCKED",
                },
                "console_gates": {"gates_pass": 0, "gates_pending": 12, "gates_fail": 0, "run_dir_verified": False},
            },
            "p94_report_present": False,
            "false_release_claims": [],
        }
        return p86, entry, bundle

    def test_fifteen_rows_and_expected_statuses(self):
        cand = m.MemoryTree()
        p86, entry, bundle = self._fixtures()
        rows = m.build_blocker_closure(cand, p86, entry, bundle, None)
        self.assertEqual([r["id"] for r in rows], [f"B{i:02d}" for i in range(1, 16)])
        statuses = {r["id"]: r["status"] for r in rows}
        self.assertEqual(statuses["B07"], "CLOSED")
        self.assertEqual(statuses["B08"], "PARTIAL")
        self.assertEqual(statuses["B09"], "CLOSED")
        self.assertEqual(statuses["B02"], "REMAINING")
        self.assertEqual(statuses["B05"], "REMAINING")
        valid = {"CLOSED", "PARTIAL", "REMAINING"}
        self.assertTrue(all(r["status"] in valid for r in rows))

    def test_live_fresh_gate_closes_component_blockers_only_on_pass(self):
        cand = m.MemoryTree(commit="c" * 40)
        p86, entry, bundle = self._fixtures()
        live = {
            "gates": {
                "release_gate": {
                    "rc": 2,
                    "tree": {"head": "c" * 40},
                    "parsed": {
                        "component_statuses": {
                            "release_artifacts": "PASS",
                            "parity_original": "BLOCKED",
                            "no_placeholder": "FAIL",
                            "p28_runtime": "PASS",
                            "p30_release": "PASS",
                            "docs_claims": "PASS",
                        },
                        "console_gates": {
                            "gates_pass": 0, "gates_pending": 12, "gates_fail": 0, "run_dir_verified": False
                        },
                    },
                }
            }
        }
        rows = {r["id"]: r for r in m.build_blocker_closure(cand, p86, entry, bundle, live)}
        self.assertEqual(rows["B01"]["status"], "CLOSED")
        self.assertEqual(rows["B03"]["status"], "REMAINING")
        self.assertEqual(rows["B02"]["status"], "REMAINING")
        # console gates not all PASS so docs B12 stays REMAINING
        self.assertEqual(rows["B12"]["status"], "REMAINING")


class OverallAndRenderTests(unittest.TestCase):
    def test_overall_blocked_without_live_gate(self):
        p86 = {"closed": False, "state": "NOT_INTEGRATED"}
        entry = {
            "entry_markers": {"flow_mode": "AUTO_FLOW"},
            "p29_preserved": False,
            "runtime_files_present": False,
        }
        bundle = {
            "committed_verdict": {"release_ready_valid": False},
            "fresh_tree_head": False,
            "stale_p85_bundle": True,
            "false_release_claims": [{"path": "README.md"}],
        }
        closure = [{"id": f"B{i:02d}", "status": "REMAINING"} for i in range(1, 16)]
        overall = m.compute_overall("a" * 40, p86, entry, bundle, closure, None)
        self.assertEqual(overall["recommendation"], "BLOCKED")
        self.assertFalse(overall["release_ready"])
        self.assertEqual(overall["blockers_closed"], 0)
        self.assertGreater(len(overall["reasons"]), 5)

    def test_live_strict_scan_failure_blocks_even_with_gate_rc_zero(self):
        p86 = {"closed": True, "state": "INTEGRATED"}
        entry = {
            "entry_markers": {"flow_mode": "INPUT_DRIVEN"},
            "p29_preserved": True,
            "runtime_files_present": True,
        }
        bundle = {
            "committed_verdict": {"release_ready_valid": True},
            "fresh_tree_head": True,
            "stale_p85_bundle": False,
            "false_release_claims": [],
        }
        closure = [{"id": f"B{i:02d}", "status": "CLOSED"} for i in range(1, 16)]
        live = {
            "gates": {
                "release_gate": {
                    "rc": 0,
                    "tree": {"head": "a" * 40},
                    "parsed": {"release_ready_valid": True, "classification": "RELEASE_READY_VALID"},
                },
                "no_placeholder": {
                    "rc": 1,
                    "summary": {"blockers": 3, "warnings": 1, "findings": 4, "files_scanned": 10},
                },
                "release_truth_gate": {"rc": 3},
            }
        }
        overall = m.compute_overall("a" * 40, p86, entry, bundle, closure, live)
        self.assertEqual(overall["recommendation"], "BLOCKED")
        self.assertTrue(any("strict placeholder scan" in r for r in overall["reasons"]))


class GitTreeTests(unittest.TestCase):
    def test_git_tree_reads_refs_and_diff(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            def git(*args):
                subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)
            git("init", "-q")
            git("config", "user.email", "t@example.com")
            git("config", "user.name", "t")
            (repo / "a.txt").write_text("base\n", encoding="utf-8")
            (repo / "keep.txt").write_text("keep\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-q", "-m", "base")
            base = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
            (repo / "a.txt").write_text("changed\n", encoding="utf-8")
            (repo / "b.txt").write_text("new\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-q", "-m", "head")
            t = m.GitTree(repo, "HEAD")
            self.assertEqual(t.read_text("a.txt"), "changed\n")
            self.assertEqual(t.read_text("missing.txt"), None)
            self.assertEqual(t.diff_names(base, "HEAD"), ["a.txt", "b.txt"])
            self.assertTrue(t.exists("b.txt"))
            self.assertEqual(t.grep_paths("new"), ["b.txt"])
            self.assertEqual(t.commit(), subprocess.run(
                ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True
            ).stdout.strip())

    def test_integration_matrix_smoke(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            def git(*args):
                subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)
            git("init", "-q")
            git("config", "user.email", "t@example.com")
            git("config", "user.name", "t")
            entry = (
                '#include "ps4_app/runtime_engine.h"\n#include "ps4_app/device_markers.h"\n'
                'void f(){ RuntimeEngine e; dispatchEntryFlowInput(e, *in, &x, &err);'
                ' run_console_commands_check_cli(); simulate_fatal(); kSimulatedFatalMessage; }\n'
            )
            (repo / "src" / "ps4_app").mkdir(parents=True)
            (repo / "src" / "ps4_app" / "ps4_entry.cpp").write_text(entry, encoding="utf-8")
            (repo / "src" / "ps4_app" / "device_markers.cpp").write_text("//\n", encoding="utf-8")
            (repo / "src" / "ps4_app" / "runtime_entry_flow.h").write_text(
                "bool dispatchEntryFlowInput(RuntimeEngine&, const FrameState&, bool*, std::string*);\n",
                encoding="utf-8",
            )
            (repo / "src" / "ps4_app" / "runtime_entry_flow.cpp").write_text(
                "bool justPressed(){ return a.just_pressed; }\nselectEntryFlowCommand(); "
                "dispatchEntryFlowInput();\n" + "\n".join(m.FLOW_STATES) + "\n",
                encoding="utf-8",
            )
            git("add", ".")
            git("commit", "-q", "-m", "slice")
            rows = m.integration_matrix(str(repo), ["HEAD"])
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["flow_mode"], "INPUT_DRIVEN")
            self.assertTrue(rows[0]["device_markers_present"])

    def test_integration_matrix_missing_ref_reports_error(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True, capture_output=True)
            rows = m.integration_matrix(str(repo), ["no-such-ref"])
            self.assertEqual(len(rows), 1)
            self.assertIn("error", rows[0])


class CliTests(unittest.TestCase):
    def test_selftest_exit_zero(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL_DIR / "p95_slice_wiring_audit_agent29.py"), "--selftest"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("SELFTEST PASS", proc.stdout)

    def test_help_exit_zero(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL_DIR / "p95_slice_wiring_audit_agent29.py"), "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
