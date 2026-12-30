#!/usr/bin/env python3
"""Unit tests for the p85 final-docs truth auditor (helper agent-54)."""

from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL_PATH = os.path.join(HERE, "final_docs_truth_agent54.py")


def _load_tool():
    spec = importlib.util.spec_from_file_location("final_docs_truth_agent54", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = _load_tool()


def _write(path, text):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


class StaleRuleTests(unittest.TestCase):
    def test_every_rule_matches_documented_stale_pattern(self):
        samples = {
            "S01-no-v2-release": "There is no v2 release yet.",
            "S02-not-published": "Wave-5 final release: **NOT PUBLISHED**",
            "S03-final-task-claimed": "p30 remains claimed on the board.",
            "S04-stale-counts": "74 board-done wave-5 tasks are branch-only.",
            "S05-stale-snapshot-1352z": "Snapshot: 2026-12-30T13:52Z, origin/main at b4cdd43c.",
            "S06-no-pushed-branch": "No pushed owner branch exists.",
            "S07-p28-pre-push": "p28 claimed, progress 10; no pushed branch.",
            "S08-stale-main-claim": "It has 139 task reports and zero reports/tasks/p*.md.",
        }
        rule_ids = {r["id"] for r in tool.STALE_RULES}
        self.assertEqual(rule_ids, set(samples))
        for rule in tool.STALE_RULES:
            with self.subTest(rule=rule["id"]):
                self.assertIsNotNone(
                    rule["regex"].search(samples[rule["id"]]),
                    "rule %s did not match its sample" % rule["id"],
                )

    def test_clean_phrases_do_not_trigger_rules(self):
        clean_lines = (
            "owner branch agent-2/p85 @ f32138b4 (done).",
            "82 of 85 wave-5 p tasks done; 3 in progress (p16, p20, p28).",
            "p28 WIP branch agent-13/p28 @ 20ad5406 pushed, no report.",
            "Published v2 prereleases ps4-fake-pkg-v2.0 and bundle-uniform720-v2.",
            "All 12 hardware gates 0 PASS / 12 PENDING / 0 FAIL.",
            "Final verdict BLOCKED (exit 2), 15 blockers.",
        )
        for line in clean_lines:
            for rule in tool.STALE_RULES:
                self.assertIsNone(
                    rule["regex"].search(line),
                    "clean line %r unexpectedly matched %s" % (line, rule["id"]),
                )


class InvariantTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="final_docs_truth_test_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _clean_tree(self, name="tree"):
        root = os.path.join(self.tmp, name)
        os.makedirs(root, exist_ok=True)
        tool._write_fixture_tree(root)
        return root

    def test_fixture_tree_is_clean_and_all_invariants_pass(self):
        root = self._clean_tree()
        result = tool.audit_tree(root, label="clean")
        self.assertEqual(result["stale_findings_count"], 0)
        self.assertTrue(result["invariants_passed"])
        self.assertTrue(result["clean"])
        inv = {i["id"]: i for i in result["invariants"]}
        self.assertTrue(inv["I1-docs-present"]["passed"])
        self.assertTrue(inv["I2-core-doc-required-facts"]["passed"])
        self.assertTrue(inv["I3-addendum-required-facts"]["passed"])
        self.assertTrue(inv["I4-signoff-12-gates-pending"]["passed"])
        self.assertTrue(inv["I5-final-verdict-consistency"]["passed"])

    def test_missing_addendum_and_signoff_rows_fail(self):
        root = self._clean_tree()
        os.remove(os.path.join(root, tool.ADDENDUM_DOC))
        p = os.path.join(root, "docs/ps4/release_signoff.md")
        with open(p, "r", encoding="utf-8") as fh:
            txt = fh.read()
        txt = txt.replace("| 12 | gate_12 | PENDING |", "| 12 | gate_12 | PASS |", 1)
        _write(p, txt)
        result = tool.audit_tree(root, label="bad")
        inv = {i["id"]: i for i in result["invariants"]}
        self.assertFalse(inv["I1-docs-present"]["passed"])
        self.assertFalse(inv["I3-addendum-required-facts"]["passed"])
        self.assertFalse(inv["I4-signoff-12-gates-pending"]["passed"])
        self.assertFalse(result["clean"])

    def test_signoff_parser_only_reads_numbered_rows(self):
        p = os.path.join(self._clean_tree(), "docs/ps4/release_signoff.md")
        with open(p, "r", encoding="utf-8") as fh:
            rows = tool.parse_signoff_table(fh.read())
        self.assertEqual([r["number"] for r in rows], list(range(1, 13)))
        self.assertEqual({r["status"] for r in rows}, {"PENDING"})

    def test_verdict_crosscheck(self):
        root = self._clean_tree()
        good = {
            "verdict": {
                "status": "BLOCKED",
                "exit_code": 2,
                "release_ready": False,
                "host_checks_passed": False,
                "blockers": ["b%d" % i for i in range(15)],
            },
            "components": (
                [{"id": "p%d" % i, "status": "PASS"} for i in range(8)]
                + [{"id": "b%d" % i, "status": "BLOCKED"} for i in range(5)]
                + [{"id": "f0", "status": "FAIL"}]
            ),
            "console_gates": {
                "gates_pass": 0,
                "gates_pending": 12,
                "gates_fail": 0,
                "rows": [{"gate": "g%d" % i, "status": "PENDING"} for i in range(12)],
            },
        }
        vdir = os.path.join(root, "analysis/release_gate")
        vpath = os.path.join(vdir, "final_verdict.json")
        tool.write_json(vpath, good)
        result = tool.audit_tree(root, label="good", require_verdict=True)
        self.assertTrue(result["invariants_passed"])
        self.assertTrue(result["final_verdict_crosscheck"]["matches_pinned_facts"])
        self.assertEqual(result["final_verdict_crosscheck"]["components"], {"PASS": 8, "BLOCKED": 5, "FAIL": 1})

        bad = copy.deepcopy(good)
        bad["verdict"]["exit_code"] = 0
        bad["console_gates"]["gates_pass"] = 1
        tool.write_json(vpath, bad)
        result = tool.audit_tree(root, label="bad", require_verdict=True)
        inv = {i["id"]: i for i in result["invariants"]}
        self.assertFalse(inv["I5-final-verdict-consistency"]["passed"])
        self.assertFalse(result["final_verdict_crosscheck"]["matches_pinned_facts"])

    def test_report_marks_baseline_expected_unclean_and_is_deterministic(self):
        clean = self._clean_tree("clean")
        stale = self._clean_tree("stale")
        with open(os.path.join(stale, "README.md"), "a", encoding="utf-8", newline="\n") as fh:
            fh.write("\nThere is no v2 release yet.\n")
        report1, failed1 = tool.build_report(
            ["clean=" + clean, "baseline=" + stale],
            expect_unclean={"baseline"},
        )
        report2, failed2 = tool.build_report(
            ["clean=" + clean, "baseline=" + stale],
            expect_unclean={"baseline"},
        )
        self.assertFalse(failed1)
        self.assertFalse(failed2)
        self.assertEqual(json.dumps(report1, sort_keys=True), json.dumps(report2, sort_keys=True))
        self.assertTrue(report1["trees"]["clean"]["clean"])
        self.assertFalse(report1["trees"]["baseline"]["clean"])
        self.assertTrue(report1["trees"]["baseline"]["expected_unclean"])
        self.assertEqual(report1["summary"]["clean_trees"], ["clean"])
        self.assertEqual(report1["summary"]["unexpected_failures"], [])

    def test_cli_exit_codes(self):
        clean = self._clean_tree("clean")
        stale = self._clean_tree("stale")
        with open(os.path.join(stale, "README.md"), "a", encoding="utf-8", newline="\n") as fh:
            fh.write("\nThere is no v2 release yet.\n")
        out = os.path.join(self.tmp, "audit.json")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = tool.main(
                [
                    "--tree",
                    "clean=" + clean,
                    "--tree",
                    "baseline=" + stale,
                    "--expect-unclean",
                    "baseline",
                    "--json-out",
                    out,
                    "--quiet",
                ]
            )
        self.assertEqual(rc, 0)
        with open(out, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(data["schema"], tool.SCHEMA)
        self.assertTrue(data["summary"]["all_ok"])
        self.assertIn("baseline", data["trees"])
        self.assertEqual(data["trees"]["baseline"]["stale_findings_count"], 1)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = tool.main(["--tree", "clean=" + clean, "--tree", "baseline=" + stale])
        self.assertEqual(rc, 1)
        self.assertIn("SUMMARY trees=2 clean=1 unclean=1", buf.getvalue())

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = tool.main(["--tree", "missing=" + os.path.join(self.tmp, "nope")])
        self.assertEqual(rc, 2)

    def test_self_test_runner_passes(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok, checks = tool.run_self_test()
        self.assertTrue(ok)
        self.assertGreaterEqual(len(checks), 10)
        self.assertIn("SELFTEST SUMMARY", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
