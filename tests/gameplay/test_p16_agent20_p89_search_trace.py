#!/usr/bin/env python3
"""Tests for the p16 agent-20 p89 original search trace evidence tool/fixture.

Runs with stdlib unittest or pytest:

    python -m unittest tests/gameplay/test_p16_agent20_p89_search_trace.py -v
    python -m pytest tests/gameplay/test_p16_agent20_p89_search_trace.py -q

Covers:
- committed fixture schema, provenance pins and canonical JSON text;
- both original p89 captures (p02.full_flow, p49.late_flow) source sha256 /
  byte / record-count pins;
- search-window record structure, monotonic ticks, screenshots, inputs/events;
- derived dg-parity-trace-v1 slices re-validated with tools/parity/schema.py
  and pinned slice hashes;
- cooked localization line pins cross-checked against visible p89 text;
- deterministic re-extraction from p89 originals when available (skipped when
  the p89 golden files are not present locally, which is the normal CI state).
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "gameplay" / "p16_agent20_p89_search_trace.py"
FIXTURE_PATH = REPO_ROOT / "analysis" / "gameplay" / "p16_agent20_p89_search_trace.json"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.parity import schema as parity_schema  # noqa: E402

FIXTURE_SHA256 = "bd776dbeab1d4fe978495a2ff87744200ea091db5c6175d47f7b816b339f674f"
P02_DERIVED_SHA256 = "8e305a5706f5278bb786bab0b7a34ebb23ad383495908bf82271aabd175f85f9"
P49_DERIVED_SHA256 = "271249250c49a37b68a383a8fcc65402de1fb900dc327a4dad487e0fa36b5e1a"

P02_SOURCE_SHA256 = "703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5"
P49_SOURCE_SHA256 = "48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745"

EXPECTED_SHOTS = {
    "p02.full_flow": [
        "explore_w3",
        "search_talk_d1",
        "search_talk_c4",
        "search_bar_choose5",
    ],
    "p49.late_flow": [
        "search_talk_menu",
        "search_talk_options",
        "search_talk_c1",
        "search_challenge",
    ],
}


def load_tool():
    spec = importlib.util.spec_from_file_location(
        "p16_agent20_p89_search_trace", TOOL_PATH
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


TOOL = load_tool()


def canonical(value) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


class P89SearchTraceFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = FIXTURE_PATH.read_text(encoding="utf-8")
        cls.fixture = json.loads(cls.raw)

    def test_committed_fixture_canonical_and_pinned(self):
        self.assertEqual(self.raw, canonical(self.fixture))
        self.assertEqual(
            hashlib.sha256(self.raw.encode("utf-8")).hexdigest(), FIXTURE_SHA256
        )
        self.assertNotIn("\r", self.raw)

    def test_schema_provenance_and_exe(self):
        fx = self.fixture
        self.assertEqual(fx["schema"], TOOL.SCHEMA)
        self.assertEqual(fx["task"], "p16")
        self.assertEqual(fx["agent"], 20)
        self.assertEqual(fx["role"], "helper")
        self.assertEqual(fx["original_exe"]["sha256"], TOOL.ORIGINAL_EXE_SHA256)
        self.assertEqual(fx["original_exe"]["bytes"], TOOL.ORIGINAL_EXE_BYTES)
        self.assertIn("origin/agent-34/p89", fx["provenance"])
        self.assertEqual(len(fx["limitations"]), 4)
        self.assertTrue(any("no search-rule event log" in s for s in fx["limitations"]))

    def test_source_golden_pins(self):
        captures = self.fixture["captures"]
        self.assertEqual(sorted(captures), ["p02.full_flow", "p49.late_flow"])
        p02 = captures["p02.full_flow"]["source"]
        p49 = captures["p49.late_flow"]["source"]
        self.assertEqual(p02["sha256"], P02_SOURCE_SHA256)
        self.assertEqual(p49["sha256"], P49_SOURCE_SHA256)
        self.assertEqual((p02["bytes"], p02["records"]), (27434, 178))
        self.assertEqual((p49["bytes"], p49["records"]), (17896, 106))
        self.assertEqual(p02["path"], "tools/parity/goldens/originals/p02/p02.full_flow.jsonl")
        self.assertEqual(p49["path"], "tools/parity/goldens/originals/p49/p49.late_flow.jsonl")
        self.assertEqual(p02["original_exe_sha256"], TOOL.ORIGINAL_EXE_SHA256)
        self.assertEqual(p49["original_exe_sha256"], TOOL.ORIGINAL_EXE_SHA256)
        for src in (p02, p49):
            self.assertEqual(sum(src["record_type_counts"].values()), src["records"])
            self.assertIn("search", src["screens"])
            self.assertEqual(src["tick_rate"], 1000)
            self.assertTrue(src["provenance"].startswith("original-"))
            self.assertIn("transcription", src["provenance"])
            self.assertTrue(src["capture_tool"])

    def test_search_windows_and_ticks(self):
        for cid, capture in self.fixture["captures"].items():
            self.assertEqual(len(capture["windows"]), 1, cid)
            window = capture["windows"][0]
            records = window["records"]
            self.assertEqual(records[0]["type"], "state", cid)
            self.assertEqual(records[0]["screen"], "search", cid)
            self.assertEqual(window["entry_state"], records[0])
            self.assertIsNotNone(window["prev_state"])
            self.assertLess(window["prev_state_index"], window["entry_index"])
            if window["exit_state_index"] is not None:
                self.assertGreater(window["exit_state_index"], window["entry_index"])
                rel = window["exit_state_index"] - window["entry_index"]
                self.assertEqual(window["exit_state"], records[rel])
            ticks = [r["tick"] for r in records]
            self.assertEqual(ticks, sorted(ticks), cid)
            self.assertEqual(window["summary"], TOOL.summarize_records(records))
            self.assertEqual(window["summary"]["first_tick"], ticks[0])
            self.assertEqual(window["summary"]["last_tick"], ticks[-1])

    def test_p02_search_window_contents(self):
        window = self.fixture["captures"]["p02.full_flow"]["windows"][0]
        self.assertEqual(window["entry_index"], 162)
        self.assertIsNone(window["exit_state_index"])
        self.assertEqual(window["entry_state"]["from"], "menu")
        self.assertEqual(window["entry_state"]["raw"], "explore_w3")
        self.assertEqual(window["entry_state"]["tick"], 3350537)
        self.assertEqual(
            [s["id"] for s in window["records"] if s["type"] == "screenshot"],
            EXPECTED_SHOTS["p02.full_flow"],
        )
        self.assertEqual(window["summary"]["state_count"], 1)
        self.assertEqual(window["summary"]["screenshot_count"], 4)
        self.assertEqual(window["summary"]["input_count"], 1)
        self.assertEqual(window["summary"]["event_count"], 9)
        self.assertEqual(window["summary"]["record_count"], 15)
        inputs = [r for r in window["records"] if r["type"] == "input"]
        self.assertEqual([(r["device"], r["key"], r["state"], r["tick"]) for r in inputs],
                         [("keyboard", "E", "press", 3379012)])
        mouse = [r for r in window["records"]
                 if r["type"] == "event" and r["name"] == "capture.mouse"]
        self.assertEqual(len(mouse), 9)
        self.assertEqual(
            [(r["data"]["x"], r["data"]["y"]) for r in mouse[:4]],
            [(480, 300)] * 4,
        )
        self.assertEqual(
            [(r["data"]["x"], r["data"]["y"]) for r in mouse[4:]],
            [(479, 476), (479, 380), (479, 476), (479, 476), (479, 476)],
        )
        self.assertEqual(window["records"][-1]["id"], "search_bar_choose5")
        self.assertEqual(window["records"][-1]["tick"], 3532767)

    def test_p49_search_window_contents(self):
        window = self.fixture["captures"]["p49.late_flow"]["windows"][0]
        self.assertEqual(window["entry_index"], 16)
        self.assertEqual(window["exit_state_index"], 22)
        self.assertEqual(window["entry_state"]["from"], "bar_round")
        self.assertEqual(window["entry_state"]["raw"], "talk_dialogue_bottom")
        self.assertEqual(window["entry_state"]["tick"], 433476)
        exit_state = window["exit_state"]
        self.assertEqual(exit_state["from"], "search")
        self.assertEqual(exit_state["screen"], "bar_round")
        self.assertEqual(exit_state["raw"], "challenge_intro_table")
        self.assertEqual(exit_state["tick"], 575528)
        self.assertEqual(
            [s["id"] for s in window["records"] if s["type"] == "screenshot"],
            EXPECTED_SHOTS["p49.late_flow"],
        )
        self.assertEqual(window["summary"]["state_count"], 2)
        self.assertEqual(window["summary"]["screenshot_count"], 4)
        self.assertEqual(window["summary"]["input_count"], 0)
        self.assertEqual(window["summary"]["event_count"], 2)
        self.assertEqual(window["summary"]["record_count"], 8)
        # Pre-entry E press and post-exit click/challenge_start screenshot.
        pre = window["pre_entry_records"]
        self.assertTrue(any(
            r["type"] == "input" and r["key"] == "E" and r["tick"] == 421543
            for r in pre
        ))
        follow = window["exit_followthrough_records"]
        self.assertEqual(follow[-1]["type"], "screenshot")
        self.assertEqual(follow[-1]["id"], "challenge_start")
        self.assertEqual(follow[-1]["tick"], 709629)

    def test_derived_traces_validate_and_match_pins(self):
        expected = {
            "p02.full_flow": P02_DERIVED_SHA256,
            "p49.late_flow": P49_DERIVED_SHA256,
        }
        for cid, capture in self.fixture["captures"].items():
            window = capture["windows"][0]
            source = dict(capture["source"])
            source["relpath"] = source["path"]
            derived = TOOL.build_derived_trace(cid, window, source)
            self.assertEqual(parity_schema.validate_trace(derived), [], cid)
            self.assertEqual(derived[0]["schema"], "dg-parity-trace-v1")
            self.assertEqual(derived[0]["source"], "original")
            self.assertEqual(derived[0]["scenario"], cid.replace(".", "_") + "_search_window")
            self.assertEqual(derived[-1]["type"], "summary")
            self.assertEqual(derived[-1]["final_screen"], window["exit_state"]["screen"]
                             if window["exit_state"] else "search")
            sha = parity_schema.trace_sha256(derived)
            self.assertEqual(sha, expected[cid])
            pinned = window["derived_trace"]
            self.assertEqual(pinned["sha256"], sha)
            self.assertEqual(pinned["record_count"], len(derived))
            self.assertEqual(pinned["screens"], derived[0]["screens"])
            self.assertEqual(pinned["scenario"], derived[0]["scenario"])
            # Re-parse round trip validates the serialized form too.
            reparsed = [json.loads(line) for line in
                        "".join(json.dumps(r) + "\n" for r in derived).splitlines()]
            self.assertEqual(parity_schema.validate_trace(reparsed), [])
            self.assertEqual(parity_schema.trace_sha256(reparsed), sha)

    def test_localization_pins_and_visible_text(self):
        loc = self.fixture["localization"]
        self.assertEqual(len(loc["pins"]), 3)
        self.assertEqual(sorted(loc["pins"]), sorted(p["path"] for p in TOOL.LOCALIZATION_PINS))
        obs = loc["observations"]
        self.assertEqual(
            obs["p49_talk_line"]["en"], "Bottoms up."
        )
        self.assertEqual(obs["p49_talk_line"]["observed_prefix"], "Bottom")
        self.assertEqual(
            obs["p49_choice_menu"]["en"],
            ["Challenge Femme", "Continue Exploring", "One Drink, One Chat"],
        )
        self.assertEqual(obs["p49_choice_menu"]["keys"], [
            "SYS_05BTN_CHO_000", "SYS_05BTN_CHO_010", "SYS_05BTN_CHO_020",
        ])
        self.assertTrue(obs["p02_talk_line"]["en"].startswith("Hurry, let's do it."))
        self.assertEqual(obs["p02_bar_drink_result"]["en"], "That's the stuff!")
        # The live localization tables still match the pinned bytes/hashes and
        # produce exactly the fixture's localization section.
        self.assertEqual(TOOL.load_localization(REPO_ROOT), loc)

    def test_observations_are_labelled_and_grounded(self):
        obs = self.fixture["observations"]
        self.assertEqual([o["id"] for o in obs], [o["id"] for o in TOOL.OBSERVATIONS])
        self.assertEqual(len(obs), 4)
        for item in obs:
            self.assertEqual(item["level"], "ui-transition")
            self.assertIn("confirmed original WARP capture", item["confidence"])
            self.assertTrue(item["recovered_rule_links"])
            self.assertIn(item["capture"], self.fixture["captures"])
            capture = self.fixture["captures"][item["capture"]]
            ticks = [r["tick"] for r in capture["windows"][0]["records"]]
            self.assertIn(item["tick"], ticks)

    def test_internal_validator_and_tamper_detection(self):
        self.assertEqual(
            TOOL.validate_fixture_internal(REPO_ROOT, self.fixture), []
        )
        tampered = copy.deepcopy(self.fixture)
        tampered["captures"]["p02.full_flow"]["windows"][0]["derived_trace"]["sha256"] = "0" * 64
        errors = TOOL.validate_fixture_internal(REPO_ROOT, tampered)
        self.assertTrue(any("derived trace sha256 mismatch" in e for e in errors))
        tampered2 = copy.deepcopy(self.fixture)
        tampered2["observations"][0]["statement"] += " tampered"
        errors2 = TOOL.validate_fixture_internal(REPO_ROOT, tampered2)
        self.assertIn("observations mismatch", errors2)
        tampered3 = copy.deepcopy(self.fixture)
        tampered3["captures"]["p49.late_flow"]["windows"][0]["records"][1]["tick"] = 1
        errors3 = TOOL.validate_fixture_internal(REPO_ROOT, tampered3)
        self.assertTrue(any("non-monotonic ticks" in e for e in errors3))


class P89SearchTraceCliTests(unittest.TestCase):
    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = TOOL.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_check_pass_and_json(self):
        code, out, err = self.run_main(["--check"])
        self.assertEqual(code, 0, err)
        self.assertIn("PASS:", out)
        self.assertIn("captures=2 windows=2", out)
        self.assertIn("fixture_sha256=" + FIXTURE_SHA256, out)
        code, out, err = self.run_main(["--check", "--json"])
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["captures"], 2)
        self.assertEqual(payload["windows"], 2)
        self.assertEqual(payload["derived_traces"], 2)
        self.assertEqual(payload["localization_pins"], 3)
        self.assertEqual(payload["localization_observations"], 4)
        self.assertEqual(payload["observations"], 4)
        self.assertEqual(payload["fixture_sha256"], FIXTURE_SHA256)
        # The tool auto-detects committed p89 original goldens when present
        # (merged p89 slice); without them --check must not claim regeneration.
        default_goldens = REPO_ROOT / "tools" / "parity" / "goldens" / "originals"
        has_default_goldens = (default_goldens / "p02" / "p02.full_flow.jsonl").is_file() and (
            default_goldens / "p49" / "p49.late_flow.jsonl"
        ).is_file()
        self.assertEqual(payload["source_regenerated"], has_default_goldens)

    def test_emit_requires_goldens(self):
        # Exercise the no-goldens error path on a root that has no committed
        # p89 originals, independent of whether the p89 slice is merged.
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = self.run_main(["--emit", "--root", tmp])
        self.assertEqual(code, 1)
        self.assertIn("--emit requires --goldens", err)

    def test_check_fails_when_goldens_missing_dir(self):
        code, out, err = self.run_main(["--check", "--goldens", str(REPO_ROOT / "__no_such_p89__")])
        self.assertEqual(code, 1)
        self.assertIn("source extraction failed", err)

    def test_reextract_from_p89_goldens_if_available(self):
        candidates = []
        env = os.environ.get("P16_P89_GOLDENS")
        if env:
            candidates.append(Path(env))
        candidates.append(REPO_ROOT / "tools" / "parity" / "goldens" / "originals")
        goldens = next(
            (p for p in candidates if (p / "p02" / "p02.full_flow.jsonl").is_file()
             and (p / "p49" / "p49.late_flow.jsonl").is_file()),
            None,
        )
        if goldens is None:
            self.skipTest("p89 original goldens not present locally")
        rebuilt = TOOL.build_fixture(REPO_ROOT, goldens)
        self.assertEqual(TOOL.canonical_json_text(rebuilt), FIXTURE_PATH.read_text(encoding="utf-8"))
        code, out, err = self.run_main(["--check", "--goldens", str(goldens)])
        self.assertEqual(code, 0, err)
        self.assertIn("source_regenerated=yes", out)
        self.assertIn("fixture_sha256=" + FIXTURE_SHA256, out)


if __name__ == "__main__":
    unittest.main()
