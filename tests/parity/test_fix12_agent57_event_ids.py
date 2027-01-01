#!/usr/bin/env python3
"""Tests for tools/parity/fix12_agent57_event_id_audit.py (stdlib unittest).

Run from the repo root:
  python tests/parity/test_fix12_agent57_event_ids.py -v

Pins the agent-57 cross-branch defect fix: F3/F4 (a13) allocated
kCoinFlipPressed = 1022 and F5 (a18) allocated kGameOverSkipGrowth = 1022;
the merged tree renumbers kCoinFlipPressed to 1023 and this audit fails
closed on duplicate/unnamed/aliased session EventType allocations.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "parity" / "fix12_agent57_event_id_audit.py"
HEADER = REPO / "src" / "gameplay" / "main_game_session.h"
CPP = REPO / "src" / "gameplay" / "main_game_session.cpp"

sys.path.insert(0, str(REPO / "tools" / "parity"))
import fix12_agent57_event_id_audit as audit_mod  # noqa: E402


def synthetic(pairs, cases=None, extra_case=""):
    """Build minimal header/cpp text mirroring the real declarations/switch."""
    header = "\n".join(
        "inline constexpr dg::core::EventType %s = %d;" % (n, v) for n, v in pairs
    )
    if cases is None:
        cases = [(n, n.replace("k", "")) for n, _ in pairs]
    body = "\n".join(
        '    case session_events::%s: return "%s";' % (n, tag) for n, tag in cases
    )
    cpp = (
        "std::string_view event_type_name(dg::core::EventType type) {\n"
        "    switch (type) {\n"
        + body
        + "\n"
        + extra_case
        + '\n    default: return "Unknown";\n    }\n}\n'
    )
    return header, cpp


def base_pairs():
    return [
        ("kShuffleStart", 1000),
        ("kShuffleEnd", 1001),
        ("kReroll", 1021),
        ("kGameOverSkipGrowth", 1022),
        ("kCoinFlipPressed", 1023),
    ]


class TestRealTree(unittest.TestCase):
    def test_repo_tree_passes(self):
        result = audit_mod.audit(
            HEADER.read_text(encoding="utf-8"), CPP.read_text(encoding="utf-8")
        )
        self.assertEqual(result["verdict"], "PASS", result["checks"])
        self.assertEqual(result["summary"]["failed"], 0)
        names = {c["name"]: c["value"] for c in result["constants"]}
        self.assertEqual(names["kCoinFlipPressed"], 1023)
        self.assertEqual(names["kReroll"], 1021)
        # F5's kGameOverSkipGrowth (1022) is not on this branch yet; if a merge
        # adds it, it must never share the coin-flip ID.
        if "kGameOverSkipGrowth" in names:
            self.assertEqual(names["kGameOverSkipGrowth"], 1022)
            self.assertNotEqual(names["kGameOverSkipGrowth"],
                                names["kCoinFlipPressed"])
        tags = {c["name"]: c["tag"] for c in result["cases"]}
        self.assertEqual(tags["kCoinFlipPressed"], "BustPlayer.CoinFlip.Pressed")

    def test_cli_passes(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL), "--json"],
            cwd=str(REPO), capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["verdict"], "PASS")
        self.assertIn("event_ids_unique", [c["name"] for c in data["checks"]])


class TestDetector(unittest.TestCase):
    def test_collision_1022_detected(self):
        pairs = [
            (n, 1022 if n == "kCoinFlipPressed" else v) for n, v in base_pairs()
        ]
        # synthetic() derives unique tags from names, so only the ID checks fail.
        header, cpp = synthetic(pairs)
        result = audit_mod.audit(header, cpp)
        self.assertEqual(result["verdict"], "FAIL")
        failed = {c["name"]: c["detail"] for c in result["checks"] if not c["ok"]}
        self.assertIn("event_ids_unique", failed)
        self.assertIn("1022=kGameOverSkipGrowth,kCoinFlipPressed",
                      failed["event_ids_unique"])
        self.assertIn("pinned_ids", failed)
        self.assertIn("coin_flip_not_aliasing_1022", failed)

    def test_missing_case_detected(self):
        pairs = base_pairs()
        header, cpp = synthetic(pairs, cases=[("kShuffleStart", "Shuffle.Start")])
        result = audit_mod.audit(header, cpp)
        failed = {c["name"] for c in result["checks"] if not c["ok"]}
        self.assertIn("every_constant_named", failed)

    def test_undeclared_case_detected(self):
        header, cpp = synthetic(
            base_pairs(),
            extra_case='    case session_events::kGhost: return "Ghost";',
        )
        result = audit_mod.audit(header, cpp)
        failed = {c["name"]: c["detail"] for c in result["checks"] if not c["ok"]}
        self.assertIn("every_case_declared", failed)
        self.assertIn("kGhost", failed["every_case_declared"])

    def test_duplicate_trace_tag_detected(self):
        pairs = [("kShuffleStart", 1000), ("kShuffleEnd", 1001)]
        header, cpp = synthetic(pairs, cases=[
            ("kShuffleStart", "Same.Tag"), ("kShuffleEnd", "Same.Tag"),
        ])
        result = audit_mod.audit(header, cpp)
        failed = {c["name"] for c in result["checks"] if not c["ok"]}
        self.assertIn("trace_tags_unique", failed)

    def test_renumbered_coin_passes_synthetic(self):
        header, cpp = synthetic(base_pairs())
        result = audit_mod.audit(header, cpp)
        self.assertEqual(result["verdict"], "PASS", result["checks"])

    def test_header_only_change_on_real_files_collides(self):
        # Re-apply the original bug on a scratch copy of the real header and
        # prove the audit catches it without touching the working tree.
        with tempfile.TemporaryDirectory() as td:
            h = Path(td) / "main_game_session.h"
            c = Path(td) / "main_game_session.cpp"
            text = HEADER.read_text(encoding="utf-8")
            self.assertIn("kCoinFlipPressed = 1023;", text)
            h.write_text(
                text.replace("kCoinFlipPressed = 1023;",
                             "kCoinFlipPressed = 1022;"),
                encoding="utf-8",
            )
            c.write_text(CPP.read_text(encoding="utf-8"), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(TOOL), "--header", str(h), "--cpp", str(c)],
                cwd=str(REPO), capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout)
            self.assertIn("FAIL pinned_ids", proc.stdout)
            self.assertIn("FAIL coin_flip_not_aliasing_1022", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
