"""Unit tests for tools/parity/fix12_final_pin_audit.py."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "parity" / "fix12_final_pin_audit.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("fix12_final_pin_audit", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


AUDIT = _load_tool()

HASH = "0123456789abcdef"
SEED_HASH = "fedcba9876543210"
A21_SHA = "a" * 64
A21_RECORDS = 5


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _r15_text() -> str:
    return (
        "scenario=full_round\n"
        "1|1|map_enter|MapEntry|options=From=NewGame?\n"
        "2|2|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?\n"
        "ticks=2\n"
        "states=MapEntry,GameOver\n"
        f"hash={HASH}\n"
    )


def _make_fixture(root: Path) -> dict:
    r15_bytes = _r15_text().encode("utf-8")
    _write(root / "analysis/gameplay/r15_full_round_trace.txt", _r15_text())
    r15_sha = hashlib.sha256(r15_bytes).hexdigest()

    p20_lines = [
        {"type": "header", "schema": "dg-parity-trace-v1", "source": "port"},
        {"type": "event", "name": "x", "tick": 1},
        {
            "type": "summary",
            "result": "ok",
            "tick": 9,
            "final_screen": "load",
            "counters": {
                "records": 3,
                "body_records": 1,
                "session_entries": 2,
                "session_ticks": 2,
                "session_trace_hash": HASH,
            },
        },
    ]
    p20_bytes = "".join(json.dumps(x, sort_keys=True) + "\n" for x in p20_lines).encode("utf-8")
    (root / "analysis/parity").mkdir(parents=True, exist_ok=True)
    (root / "analysis/parity/p20_full_playthrough.trace.jsonl").write_bytes(p20_bytes)
    p20_sha = hashlib.sha256(p20_bytes).hexdigest()

    golden = {
        "schema": "dg-p20-trace-golden-v1",
        "label": "p20.full_playthrough",
        "scenario": "p20.full_playthrough",
        "source": "port",
        "tick_rate": 60,
        "tool_version": "p20-trace-tool-v1",
        "records": 3,
        "trace_bytes": len(p20_bytes),
        "trace_sha256": p20_sha,
        "record_counts": {"event": 1, "header": 1, "summary": 1},
        "covered_screens": [],
        "header_screens": [],
        "required_screens": [],
    }
    _write(root / "analysis/parity/p20_trace_golden.json", json.dumps(golden, indent=1) + "\n")

    a21 = {
        "schema": "p20-agent21-reference-flow-evidence-v1",
        "oracle_all_passed": True,
        "oracle_check_count": 1,
        "oracle_checks": {"bar_round.completed": True},
        "trace": {
            "sha256": A21_SHA,
            "records": A21_RECORDS,
            "bytes": 100,
            "deterministic": True,
            "runs": [
                {"index": 1, "sha256": A21_SHA, "records": A21_RECORDS, "bytes": 100},
                {"index": 2, "sha256": A21_SHA, "records": A21_RECORDS, "bytes": 100},
            ],
        },
        "stages": {
            "bar_round": {
                "entries": 2,
                "ticks": 2,
                "visited_states": 2,
                "trace_hash": HASH,
            }
        },
    }
    _write(
        root / "analysis/parity/p20_agent21_reference_flow_evidence.json",
        json.dumps(a21, indent=1) + "\n",
    )

    _write(
        root / "tests/gameplay/test_main_game_session_scenario.cpp",
        f"""\
    DG_CHECK_EQ(first.trace.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(second.trace.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(first.ticks, 2ULL);
    DG_CHECK_EQ(second.ticks, 2ULL);
    DG_CHECK_EQ(first.trace_hash, std::string("{HASH}"));
    const std::string last_line =
        "2|2|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?";
    DG_CHECK_EQ(other_seed.ticks, 2ULL);
    DG_CHECK_EQ(other_seed.trace.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(other_seed.trace_hash, std::string("{SEED_HASH}"));
""",
    )
    _write(
        root / "tests/gameplay/test_story_script_runner.cpp",
        f"""\
    DG_CHECK_EQ(with_runner.ticks, 2ULL);
    DG_CHECK_EQ(with_runner.trace.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(with_runner.trace_hash, std::string("{HASH}"));
""",
    )
    _write(
        root / "tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp",
        f"""\
    CHECK_EQ(round.ticks, std::uint64_t(2));
    CHECK_EQ(round.trace.size(), std::size_t(2));
    CHECK_STR(round.trace_hash, std::string("{HASH}"));
    CHECK_STR(status.gameplay_trace_hash, std::string("{HASH}"));
""",
    )
    _write(
        root / "tests/ps4_app/test_runtime_engine.cpp",
        f"""\
    CHECK_EQ(status.gameplay_round_ticks, std::uint64_t(2));
    CHECK_STR(status.gameplay_trace_hash, std::string("{HASH}"));
""",
    )
    _write(
        root / "tests/ps4_app/test_runtime_real_flow.cpp",
        """\
    CHECK(round.ticks == 2);
    CHECK(round.trace.size() == 2);
""",
    )
    _write(
        root / "tests/playthrough/test_playthrough.cpp",
        """\
    CHECK_EQ(counters->get_number("session_entries", 0), 2.0);
""",
    )
    _write(
        root / "tests/playthrough/CMakeLists.txt",
        'PASS_REGULAR_EXPRESSION "ok=1 records=3 body_records=1 .* final_screen=load"\n',
    )
    _write(
        root / "tools/parity/p20_agent47_scoring_flow_audit.py",
        f'''"""Synthetic audit tool fixture."""
P86_SESSION_TRACE_HASH = "{HASH}"
P86_SESSION_ENTRIES = 2
P86_SESSION_TICKS = 2
P86_SEED12345_HASH = "{SEED_HASH}"
P86_SEED12345_ENTRIES = 2
''',
    )
    _write(
        root / "tests/parity/test_p20_agent47_scoring_flow_audit.py",
        f"""\
    summary = {{"session_entries": 2, "session_ticks": 2,
               "session_trace_hash": "{HASH}"}}
""",
    )
    _write(
        root / "tests/parity/test_p20_agent21_reference_flow.py",
        f"""\
    metrics["bar_round"] == {{
        "entries": 2,
        "ticks": 2,
        "visited_states": 2,
        "trace_hash": "{HASH}",
    }}
    self.assertEqual(metrics["driver_stage_events"]["bar_round_steps"], 2)
""",
    )
    _write(
        root / "tools/parity/p20_agent21_reference_flow/run_reference_flow.py",
        f"""\
    o.check(
        "bar_round.completed",
        bar_done[0]["data"].get("entries") == 2
        and bar_done[0]["data"].get("ticks") == 2
        and bar_done[0]["data"].get("trace_hash") == "{HASH}",
    )
    o.check("bar_round.step_events", len(bar_steps) == 2, f"steps={{len(bar_steps)}}")
""",
    )
    _write(
        root / "docs/gameplay/session_controller.md",
        f"`2` trace entries, `2` ticks, hash `{HASH}`, other seed `{SEED_HASH}`, "
        f"SHA-256 `{r15_sha}`.\n",
    )
    _write(
        root / "docs/parity_playthrough.md",
        f"r15 hash `{HASH}`, seed `{SEED_HASH}`; p20 sha `{p20_sha}` ({p20_sha[:8]}), "
        f"records=3 bytes={len(p20_bytes)}; agent-21 {A21_RECORDS} records sha {A21_SHA[:8]}...\n",
    )
    return {"r15_sha": r15_sha, "p20_sha": p20_sha}


def _failing(result: dict) -> set[str]:
    return {c["id"] for c in result["checks"] if not c["ok"] and not c["skipped"]}


class Fix12FinalPinAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.expected = _make_fixture(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_fixture_passes_in_skip_run_mode(self) -> None:
        result = AUDIT.audit_repo(self.root, skip_run=True)
        self.assertTrue(result["pass"], [c for c in result["checks"] if not c["ok"] and not c["skipped"]])
        self.assertEqual(result["summary"]["fail"], 0)
        self.assertEqual(result["summary"]["skip"], 7)
        self.assertEqual(result["ground_truth"]["r15"]["entries"], 2)
        self.assertEqual(result["ground_truth"]["r15"]["hash"], HASH)
        self.assertEqual(result["ground_truth"]["r15"]["seed12345"]["hash"], SEED_HASH)
        self.assertEqual(result["ground_truth"]["p20"]["records"], 3)
        self.assertEqual(result["ground_truth"]["p20"]["sha256"], self.expected["p20_sha"])
        self.assertEqual(result["ground_truth"]["a21_reference_flow"]["records"], A21_RECORDS)

    def test_cli_skip_run_json(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(TOOL_PATH), "--repo-root", str(self.root), "--skip-run", "--json"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = json.loads(proc.stdout)
        self.assertEqual(doc["schema"], "dg-fix12-pin-audit-v1")
        self.assertEqual(doc["mode"], "skip-run")
        self.assertTrue(doc["pass"])

    def test_stale_tool_hash_fails_pin_and_stale_scan(self) -> None:
        path = self.root / "tools/parity/p20_agent47_scoring_flow_audit.py"
        _write(
            path,
            path.read_text(encoding="utf-8").replace(
                f'P86_SESSION_TRACE_HASH = "{HASH}"',
                'P86_SESSION_TRACE_HASH = "3a80607ffc002bcb"',
            ),
        )
        result = AUDIT.audit_repo(self.root, skip_run=True)
        failing = _failing(result)
        self.assertIn("pin.tool.p20_agent47.hash", failing)
        self.assertIn("stale.active_pins", failing)

    def test_stale_seed_hash_in_main_scenario_fails(self) -> None:
        path = self.root / "tests/gameplay/test_main_game_session_scenario.cpp"
        _write(
            path,
            path.read_text(encoding="utf-8").replace(
                f'std::string("{SEED_HASH}")', 'std::string("0d71289b94f44938")'
            ),
        )
        result = AUDIT.audit_repo(self.root, skip_run=True)
        failing = _failing(result)
        self.assertIn("pin.cpp.main_scenario.seed_hash", failing)
        self.assertIn("stale.active_pins", failing)

    def test_stale_entries_in_playthrough_cmake_fails(self) -> None:
        path = self.root / "tests/playthrough/CMakeLists.txt"
        _write(path, path.read_text(encoding="utf-8").replace("records=3", "records=748"))
        result = AUDIT.audit_repo(self.root, skip_run=True)
        self.assertIn("pin.cmake.playthrough_cli.regex", _failing(result))

    def test_comment_and_doc_historical_mentions_are_not_failures(self) -> None:
        cpp = self.root / "tests/ps4_app/test_runtime_engine.cpp"
        _write(cpp, cpp.read_text(encoding="utf-8") + "\n// historical 571eb369dfbe3c52 / 576 entries\n")
        doc = self.root / "docs/parity_playthrough.md"
        _write(doc, doc.read_text(encoding="utf-8") + "\nHistorical note: 571eb369dfbe3c52 (old).\n")
        result = AUDIT.audit_repo(self.root, skip_run=True)
        self.assertTrue(result["pass"], [c for c in result["checks"] if not c["ok"] and not c["skipped"]])
        narrative = next(c["detail"] for c in result["checks"] if c["id"] == "stale.narrative_mentions")
        self.assertIn("571eb369dfbe3c52", narrative)

    def test_active_historical_hash_in_test_fails(self) -> None:
        path = self.root / "tests/ps4_app/test_runtime_engine.cpp"
        _write(
            path,
            path.read_text(encoding="utf-8")
            + '\nconst char* old_pin = "571eb369dfbe3c52";\n',
        )
        result = AUDIT.audit_repo(self.root, skip_run=True)
        self.assertIn("stale.active_pins", _failing(result))

    def test_golden_mismatch_fails(self) -> None:
        path = self.root / "analysis/parity/p20_trace_golden.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["trace_sha256"] = "0" * 64
        _write(path, json.dumps(doc, indent=1) + "\n")
        result = AUDIT.audit_repo(self.root, skip_run=True)
        failing = _failing(result)
        self.assertIn("golden.trace_sha256", failing)

    def test_golden_records_mismatch_fails(self) -> None:
        path = self.root / "analysis/parity/p20_trace_golden.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["records"] = 748
        _write(path, json.dumps(doc, indent=1) + "\n")
        result = AUDIT.audit_repo(self.root, skip_run=True)
        self.assertIn("golden.records", _failing(result))

    def test_committed_r15_bad_sequence_fails(self) -> None:
        path = self.root / "analysis/gameplay/r15_full_round_trace.txt"
        _write(path, path.read_text(encoding="utf-8").replace("2|2|transition", "5|2|transition"))
        result = AUDIT.audit_repo(self.root, skip_run=True)
        self.assertIn("r15.committed.parse", _failing(result))

    def test_a21_evidence_stale_bar_round_fails(self) -> None:
        path = self.root / "analysis/parity/p20_agent21_reference_flow_evidence.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["stages"]["bar_round"]["trace_hash"] = "571eb369dfbe3c52"
        _write(path, json.dumps(doc, indent=1) + "\n")
        result = AUDIT.audit_repo(self.root, skip_run=True)
        failing = _failing(result)
        self.assertIn("a21.evidence.bar_round", failing)
        # The test-file pins are checked against the committed r15 ground truth,
        # so corrupting only the evidence JSON must not flag the test pins.
        self.assertNotIn("pin.test.p20_agent21.bar_round", failing)

    def test_docs_missing_current_hash_fails(self) -> None:
        path = self.root / "docs/gameplay/session_controller.md"
        _write(path, path.read_text(encoding="utf-8").replace(HASH, "571eb369dfbe3c52"))
        result = AUDIT.audit_repo(self.root, skip_run=True)
        self.assertIn("pin.docs.session_controller.tokens", _failing(result))

    def test_parse_p20_cli(self) -> None:
        line = (
            "ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256="
            + "b" * 64
        )
        got = AUDIT.parse_p20_cli("noise\n" + line + "\n")
        self.assertEqual(
            got,
            {
                "ok": 1,
                "records": 769,
                "body_records": 767,
                "final_tick": 2795,
                "final_screen": "load",
                "sha256": "b" * 64,
            },
        )

    def test_parse_r15_text_detects_sequence_gap(self) -> None:
        parsed = AUDIT.parse_r15_text(_r15_text().replace("2|2|transition", "3|2|transition"))
        self.assertFalse(parsed["sequence_ok"])
        self.assertEqual(parsed["entries"], 2)
        self.assertEqual(parsed["ticks"], 2)
        self.assertEqual(parsed["hash"], HASH)

    def test_missing_binaries_in_run_mode_fails(self) -> None:
        result = AUDIT.audit_repo(
            self.root, bin_dir=self.root / "no_such_bin", skip_run=False
        )
        failing = _failing(result)
        self.assertIn("runs.binaries", failing)
        self.assertFalse(result["pass"])


if __name__ == "__main__":
    unittest.main()
