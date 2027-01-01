#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for tools/gameplay/p15_agent56_acceptance_gate.py (p15 helper agent-56).

Standard-library only, deterministic, offline. Run from the repository root:

  python tests/gameplay/test_p15_agent56_acceptance_gate.py -v
  python -m unittest discover -s tests/gameplay -p "test_p15_agent56_acceptance_gate.py" -v

The tests cover:
  * C++ comment/literal-aware parsing helpers (state/transition initializer tables)
  * p05 status token conformance for all four recovered status classes
  * typed DA_SkillItemV2 rank-map semantics (p04 U15/U22/U05)
  * RuleHooks / units parsing assumptions
  * a synthetic "owner-fixed" repository fixture proving the full gate can PASS
    (the fixture lives in a temporary directory; repository files are never edited)
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
GATE_PATH = REPO_ROOT / "tools" / "gameplay" / "p15_agent56_acceptance_gate.py"

_spec = importlib.util.spec_from_file_location("p15_agent56_acceptance_gate", GATE_PATH)
gate = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(gate)


def cpp_quote(text: str) -> str:
    out = (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return '"' + out + '"'


class CppParsingTests(unittest.TestCase):
    def test_strip_comments_preserves_literals_and_line_count(self):
        src = (
            '// leading comment\n'
            'const char* a = "not // a comment /* still literal */";\n'
            '/* block\n'
            '   comment */\n'
            'int x = 1; // trailing\n'
        )
        clean = gate.strip_cpp_comments(src)
        self.assertEqual(clean.count("\n"), src.count("\n"))
        self.assertIn('"not // a comment /* still literal */"', clean)
        self.assertNotIn("leading comment", clean)
        self.assertNotIn("block", clean)
        self.assertNotIn("trailing", clean)
        self.assertIn("int x = 1;", clean)

    def test_split_top_level_handles_nested_braces_quotes_and_escapes(self):
        row = (
            'StateIndex::Start, "a, b", "x\\"y", '
            'true, false, {}, {"T.1", "T.2"}, -99, "tail"'
        )
        fields = gate.split_top_level(row)
        self.assertEqual(len(fields), 9)
        self.assertEqual(fields[0], "StateIndex::Start")
        self.assertEqual(gate.unescape_cpp_string(fields[1]), "a, b")
        self.assertEqual(gate.unescape_cpp_string(fields[2]), 'x"y')
        self.assertEqual(fields[5], "{}")
        self.assertEqual(fields[6], '{"T.1", "T.2"}')
        self.assertEqual(fields[8], '"tail"')

    def test_extract_brace_rows_and_trailing_comma(self):
        src = (
            "static const std::array<StateSpec, kStateCount> table = {{\n"
            "    {A, \"x{y}\", 1},\n"
            "    {B, \"z\", 2},\n"
            "    }};\n"
        )
        rows = gate.extract_brace_rows(
            src,
            r"static\s+const\s+std::array\s*<\s*StateSpec\s*,\s*kStateCount\s*>\s*table\s*=\s*\{\{",
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(gate.split_top_level(rows[0][0])[1], '"x{y}"')
        self.assertEqual(gate.split_top_level(rows[1][0])[2], "2")

    def test_parse_state_and_transition_rows_synthetic(self):
        state_row = (
            'StateIndex::Start, "Start", "GA_Start.uasset", "/Game/GA_Start.GA_Start_C", '
            '"ゲーム開始:", "GA_Next_C", StateIndex::PlayDrinkToBoard, 0, '
            'GamePhase::MainGameEntry, StatusCheckPhase::None, false, false, false, '
            '"-1", 3, {"T.One", "T.Two"}, -99, "evidence"'
        )
        state_src = (
            "static const std::array<StateSpec, kStateCount> table = {{\n"
            "        {" + state_row + "},\n"
            "    }};\n"
        )
        states = gate.parse_state_rows(state_src)
        self.assertEqual(len(states), 1)
        st = states[0]
        self.assertEqual(st["id"], "Start")
        self.assertEqual(st["state_name_ja"], "ゲーム開始:")
        self.assertEqual(st["reroll_cost"], 3)
        self.assertEqual(gate.parse_owned_tags(st["owned_tags_raw"]), ["T.One", "T.Two"])
        self.assertEqual(st["ending_id"], -99)

        trans_row = (
            '"T01", "Start", "PlayDrinkToBoard", StateIndex::Start, '
            "StateIndex::PlayDrinkToBoard, TransitionConfidence::Confirmed, "
            '"trigger", "condition", "evidence", ""'
        )
        trans_src = (
            "static const std::array<TransitionSpec, 42> table = {{\n"
            "        {" + trans_row + "},\n"
            "    }};\n"
        )
        trans = gate.parse_transition_rows(trans_src)
        self.assertEqual(len(trans), 1)
        tr = trans[0]
        self.assertEqual(tr["id"], "T01")
        self.assertEqual(tr["confidence"], "Confirmed")
        self.assertEqual(tr["hook"], "")

    def test_parse_rows_rejects_wrong_field_count(self):
        src = (
            "static const std::array<TransitionSpec, 42> table = {{\n"
            '        {"T01", "a", "b"},\n'
            "    }};\n"
        )
        with self.assertRaises(gate.GateParseError):
            gate.parse_transition_rows(src)


class StatusConformanceTests(unittest.TestCase):
    def test_confirmed(self):
        self.assertTrue(gate.status_conforms("confirmed", "Confirmed", ""))
        self.assertFalse(
            gate.status_conforms("confirmed", "ConfirmedCallHypothesizedCondition", "")
        )
        self.assertFalse(gate.status_conforms("confirmed", "Hypothesized", ""))

    def test_partial_guard(self):
        self.assertTrue(
            gate.status_conforms("confirmed_call_partial_guard", "ConfirmedCallPartialGuard", "")
        )
        self.assertTrue(
            gate.status_conforms(
                "confirmed_call_partial_guard",
                "ConfirmedCallHypothesizedCondition",
                "gate predicate partial guard unresolved",
            )
        )
        self.assertFalse(
            gate.status_conforms(
                "confirmed_call_partial_guard", "ConfirmedCallHypothesizedCondition", "no qualifier"
            )
        )
        self.assertFalse(gate.status_conforms("confirmed_call_partial_guard", "Confirmed", ""))

    def test_blocked_reclassified(self):
        self.assertTrue(gate.status_conforms("blocked_reclassified", "BlockedReclassified", ""))
        self.assertTrue(
            gate.status_conforms(
                "blocked_reclassified",
                "Hypothesized",
                "reclassified B-T29-BLUEPRINT-ENDING-TRIGGER",
            )
        )
        self.assertTrue(
            gate.status_conforms("blocked_reclassified", "Confirmed", "blocked reclassified")
        )
        self.assertFalse(gate.status_conforms("blocked_reclassified", "Confirmed", "plain"))

    def test_confirmed_dev_path(self):
        self.assertTrue(gate.status_conforms("confirmed_dev_path", "ConfirmedDevPath", ""))
        self.assertTrue(
            gate.status_conforms(
                "confirmed_dev_path", "Hypothesized", "status confirmed_dev_path (Two key)"
            )
        )
        self.assertFalse(gate.status_conforms("confirmed_dev_path", "Hypothesized", "plain"))

    def test_unknown_status_raises(self):
        with self.assertRaises(ValueError):
            gate.status_conforms("mystery", "Confirmed", "")


class PolicyStructTests(unittest.TestCase):
    def test_parse_session_policy_fields_and_scan_refs(self):
        header = (
            "struct SessionPolicies {\n"
            "    // comment mentions should_launch_cheer\n"
            "    std::function<bool(const SessionContext&)> should_launch_cheer;\n"
            "    std::function<void(SessionContext&, dg::core::StateMachine&)> start_game_phase;\n"
            "    std::function<void(SessionContext&, StateIndex)> on_state_entered;\n"
            "};\n"
        )
        fields = gate.parse_session_policy_fields(gate.strip_cpp_comments(header))
        self.assertEqual(fields, ["should_launch_cheer", "start_game_phase", "on_state_entered"])
        cpp = (
            "if (policies.should_launch_cheer(ctx)) {}\n"
            "// policies.start_game_phase ignored in comment\n"
            "if (ctx.policies.start_game_phase) {}\n"
            "policies.on_state_entered(ctx, StateIndex::Start);\n"
        )
        refs = gate.scan_policy_refs(
            gate.strip_cpp_comments(cpp), ["should_launch_cheer", "start_game_phase"]
        )
        self.assertEqual(refs["should_launch_cheer"], [1])
        self.assertEqual(refs["start_game_phase"], [3])


class TypedDataSemanticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blueprints = json.loads(
            (REPO_ROOT / "analysis/gameplay/bar_rules_blueprints.json").read_text(
                encoding="utf-8"
            )
        )

    def exp(self, effect_name, props, rank=0):
        return gate.expected_typed_effect(effect_name, props, self.blueprints, rank)

    def test_typed_effect_semantics(self):
        self.assertEqual(self.exp("CheckGlassAlcohol", {}), (0, 0))
        self.assertEqual(self.exp("CheckGlassAlcohol", {"RandomAdditionlalChance": 30}), (30, 0))
        self.assertEqual(self.exp("SelectGlassTwice", {}), (0, 0))
        self.assertEqual(self.exp("ReduceAlcoholResultRandom", {"RandomPercent": 25}), (25, 0))
        self.assertEqual(self.exp("AddAlcoholToPlayer", {"Value": -8}), (-8, 0))
        self.assertEqual(self.exp("AddAlcoholMax", {"Value": -3}), (-3, 0))
        self.assertEqual(self.exp("SelectGlassTwiceFam", {"RandomPercent": 100}), (100, 0))
        self.assertEqual(self.exp("RemoveGlass", {}), (0, 0))
        self.assertEqual(self.exp("GiveDeltaAlcohol", {}), (1, 0))
        self.assertEqual(
            self.exp("MultiplyAlcohol", {}), (2, 0), "CDO default Multiply=2"
        )
        self.assertEqual(self.exp("MultiplyAlcohol", {"Multiply": 5}), (5, 0))
        self.assertEqual(
            self.exp("ChangeDrinkCoinFlip", {}), (100, 0), "CDO default RotateSpeedPercent=100"
        )
        self.assertEqual(self.exp("ChangeDrinkCoinFlip", {"RotateSpeedPercent": 25}), (25, 0))

    def test_add_draw_card_and_clear_cards(self):
        add = {
            "RandomPercent": 50,
            "Additional Skill Item Data Assets": {
                "count": 1,
                "items": ["DA_SkillItemV2_0001.DA_SkillItemV2_0001"],
            },
        }
        self.assertEqual(self.exp("AddDrawCard", add), (50, 1))
        clear0 = {}
        self.assertEqual(self.exp("ClearCards", clear0), (0, 0))
        clear2 = {
            "ReplacementSkillItems": {
                "count": 2,
                "items": [
                    "DA_SkillItemV2_0001.DA_SkillItemV2_0001",
                    "DA_SkillItemV2_0001.DA_SkillItemV2_0001",
                ],
            }
        }
        self.assertEqual(self.exp("ClearCards", clear2), (2, 0))
        bad = {"ReplacementSkillItems": {"count": 2, "items": ["one"]}}
        with self.assertRaises(gate.GateParseError):
            self.exp("ClearCards", bad)

    def test_add_draw_card_by_alcohol_typed_ref_mapping(self):
        for tier in range(1, 5):
            ref = f"DA_SkillItemV2_{100 + tier:04d}.DA_SkillItemV2_{100 + tier:04d}"
            props = {"Additional Skill Item Data Asset": ref}
            self.assertEqual(
                self.exp("AddDrawCardByAlcohol", props, rank=tier - 1), (-tier, 0)
            )
        for bad_ref in ["DA_SkillItemV2_0001", "DA_SkillItemV2_0105", "NoRef"]:
            with self.assertRaises(gate.GateParseError):
                self.exp("AddDrawCardByAlcohol", {"Additional Skill Item Data Asset": bad_ref})

    def test_collect_typed_effect_refs_ignores_metadata(self):
        entry = {
            "asset_path": "/Game/DA_SkillItemV2_0009.uasset",
            "asset_file": "DA_SkillItemV2_0009.uasset",
            "ranks": [
                {
                    "rank": 0,
                    "effects": [
                        {
                            "class": "BP_SkillEffect_ClearCards_C",
                            "properties": {
                                "ReplacementSkillItems": {
                                    "count": 1,
                                    "items": ["DA_SkillItemV2_0001.DA_SkillItemV2_0001"],
                                }
                            },
                        }
                    ],
                }
            ],
        }
        self.assertEqual(gate.collect_typed_effect_refs(entry), {1})

    def test_parse_inc_skill_blocks_synthetic(self):
        inc = (
            "// ---- Skill items (1) ----\n"
            "  catalog.skill_items.clear();\n"
            "  {\n"
            "    SkillItemDef s;\n"
            "    s.skill_id = 42;\n"
            "    s.kind = SkillKind::Active;\n"
            "    s.enabled = true;\n"
            "    s.referenced_skill_items = {101, 102};\n"
            "    {\n"
            "      SkillRankDef r;\n"
            "      r.rank = 0;\n"
            "      {\n"
            "        SkillEffectRef e;\n"
            "        e.effect = EffectClass::AddDrawCard;\n"
            '        e.class_name = "BP_SkillEffect_AddDrawCard_C";\n'
            "        e.param = 50;\n"
            "        e.param2 = 1;\n"
            "        e.has_param = true;\n"
            "        r.effects.push_back(e);\n"
            "      }\n"
            "      s.ranks.push_back(r);\n"
            "    }\n"
            "    catalog.skill_items.push_back(s);\n"
            "  }\n"
            "// ---- Fam rules (0) ----\n"
        )
        blocks, _ = gate.parse_inc_skill_blocks(inc)
        self.assertEqual(len(blocks), 1)
        b = blocks[0]
        self.assertEqual(b["skill_id"], 42)
        self.assertEqual(b["kind"], "Active")
        self.assertTrue(b["enabled"])
        self.assertEqual(b["referenced_skill_items"], [101, 102])
        self.assertEqual(
            b["ranks"],
            [
                {
                    "rank": 0,
                    "effects": [
                        {
                            "effect": "AddDrawCard",
                            "class_name": "BP_SkillEffect_AddDrawCard_C",
                            "param": 50,
                            "param2": 1,
                            "has_param": True,
                        }
                    ],
                }
            ],
        )


class FixedFixtureGateTests(unittest.TestCase):
    """Apply the owner-side fixes to a temporary copy and assert the gate PASSes."""

    COPY_FILES = [
        "analysis/gameplay/bar_state_machine_recovered.json",
        "analysis/gameplay/bar_rules_blueprints.json",
        "tools/gameplay/bar_rules_units.json",
        "src/gameplay/bar_rules.h",
        "src/gameplay/bar_rules.cpp",
        "src/gameplay/bar_rules_data.inc",
        "src/gameplay/main_game_session.h",
        "src/gameplay/main_game_session.cpp",
    ]

    @staticmethod
    def _patch_header(text: str) -> str:
        lines = text.splitlines(keepends=True)
        out = []
        for line in lines:
            stripped = line.strip()
            m = re.match(r"^std::function<.*>\s+(\w+)\s*;$", stripped)
            if m and m.group(1) in gate.REMOVED_POLICIES:
                continue
            out.append(line)
        return "".join(out)

    @staticmethod
    def _patch_cpp(text: str) -> str:
        # Replace removed policy object member accesses with a legacy symbol so the
        # static scan no longer sees `policies.<removed>` (fixture is not compiled).
        for name in gate.REMOVED_POLICIES:
            text = re.sub(r"\bpolicies\." + re.escape(name) + r"\b", "legacy_policies." + name, text)
        # T24 SearchModeService::start(false, false).
        text = re.sub(
            r"start\s*\(\s*true\s*,\s*false\s*\)", "start(false, false)", text
        )
        # Rebuild transition_specs() with p05 status tokens and recovered guard tokens.
        m = re.search(
            r"(static\s+const\s+std::array\s*<\s*TransitionSpec\s*,\s*"
            r"(?:42|kTransitionCount)\s*>\s*table\s*=\s*\{\{)(.*?)(\n\s*\}\};)",
            text,
            re.S,
        )
        assert m is not None, "transition table not found in fixture cpp"
        parsed = gate.parse_transition_rows(gate.strip_cpp_comments(text))
        status_tokens = {
            "T12": "TransitionConfidence::ConfirmedCallPartialGuard",
            "T29": "TransitionConfidence::BlockedReclassified",
            "G13": "TransitionConfidence::ConfirmedDevPath",
        }
        rows_src = []
        for row in parsed:
            rid = row["id"]
            confidence = status_tokens.get(rid, "TransitionConfidence::Confirmed")
            if rid in gate.RECLASSIFIED_ROW_TOKENS:
                evidence = row["evidence"] + " " + " ".join(gate.RECLASSIFIED_ROW_TOKENS[rid])
            else:
                evidence = row["evidence"]
            hook = row["hook"]
            if any(name in hook for name in gate.REMOVED_POLICIES):
                hook = ""
            fields = [
                cpp_quote(row["id"]),
                cpp_quote(row["from"]),
                cpp_quote(row["to"]),
                row["from_state"],
                row["to_state"],
                confidence,
                cpp_quote(row["trigger"]),
                cpp_quote(row["condition"]),
                cpp_quote(evidence),
                cpp_quote(hook),
            ]
            rows_src.append("        {" + ", ".join(fields) + "},")
        rebuilt = m.group(1) + "\n" + "\n".join(rows_src) + m.group(3)
        return text[: m.start()] + rebuilt + text[m.end() :]

    @staticmethod
    def _patch_inc(text: str) -> str:
        fixes = [
            (4, "MultiplyAlcohol", 2),
            (8, "ChangeDrinkCoinFlip", 100),
            (9, "ClearCards", 0),
        ]
        block_re = re.compile(
            r"\n  \{\n    SkillItemDef s;.*?\n    catalog\.skill_items\.push_back\(s\);\n  \}",
            re.S,
        )

        def replace_block(block_match: re.Match) -> str:
            block = block_match.group(0)
            sid_m = re.search(r"s\.skill_id = (\d+);", block)
            if not sid_m or "s.kind = SkillKind::Active;" not in block:
                # Skip the three empty legacy DA_SkillItem_0006..0008 blocks.
                return block
            sid = int(sid_m.group(1))
            for fix_sid, enum_name, new_param in fixes:
                if sid != fix_sid:
                    continue
                pattern = re.compile(
                    r"(e\.effect = EffectClass::"
                    + re.escape(enum_name)
                    + r";.*?e\.param = )-?\d+(;)",
                    re.S,
                )
                block, count = pattern.subn(r"\g<1>" + str(new_param) + r"\g<2>", block, count=1)
                assert count == 1, f"fixture patch failed for skill {sid} {enum_name}"
            return block

        return block_re.sub(replace_block, text)

    @staticmethod
    def _patch_bar_cpp(text: str) -> str:
        return text.replace(gate.STALE_RESET_VA, gate.RECOVERED_RESET_VA)

    def test_full_gate_passes_on_owner_fixed_fixture(self):
        with tempfile.TemporaryDirectory(prefix="p15_agent56_gate_") as tmp:
            root = Path(tmp)
            for rel_path in self.COPY_FILES:
                dest = root / rel_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(REPO_ROOT / rel_path, dest)

            # Copy embedded bar_rules_data.inc source-hash inputs so that check passes.
            inc_text = (root / "src/gameplay/bar_rules_data.inc").read_text(encoding="utf-8")
            for _digest, rel_path in re.findall(r"//\s+([0-9a-f]{64})\s{2}(\S+)", inc_text):
                src = REPO_ROOT / rel_path
                self.assertTrue(src.is_file(), f"missing source listed in inc header: {rel_path}")
                dest = root / rel_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)

            session_h = root / "src/gameplay/main_game_session.h"
            session_h.write_bytes(
                self._patch_header(session_h.read_text(encoding="utf-8")).encode("utf-8")
            )
            session_cpp = root / "src/gameplay/main_game_session.cpp"
            session_cpp.write_bytes(
                self._patch_cpp(session_cpp.read_text(encoding="utf-8")).encode("utf-8")
            )
            inc_path = root / "src/gameplay/bar_rules_data.inc"
            inc_path.write_bytes(
                self._patch_inc(inc_path.read_text(encoding="utf-8")).encode("utf-8")
            )
            bar_cpp = root / "src/gameplay/bar_rules.cpp"
            bar_cpp.write_bytes(
                self._patch_bar_cpp(bar_cpp.read_text(encoding="utf-8")).encode("utf-8")
            )

            report = gate.run_gate(root)
            # JSON-serializable report (used by --json / CI consumers).
            json.dumps(report, ensure_ascii=False)
            summary = report["summary"]
            self.assertEqual(
                summary["failed"],
                0,
                "fixture should pass; failures: "
                + json.dumps(report["failures"], ensure_ascii=False, indent=2),
            )
            self.assertEqual(summary["result"], "PASS")
            self.assertEqual(summary["checks"], 14)
            self.assertEqual(summary["passed"], 14)
            self.assertEqual(summary["p05_failed"], 0)
            self.assertEqual(summary["p04_failed"], 0)
            self.assertEqual(summary["advisories"], 4)
            by_id = {c["id"]: c for c in report["checks"]}
            self.assertEqual(by_id["p05-transition-status"]["status"], "PASS")
            self.assertEqual(by_id["p05-t24-searchmode-start-args"]["status"], "PASS")
            self.assertEqual(by_id["p04-typed-rank-data"]["status"], "PASS")
            self.assertEqual(by_id["p04-stale-reset-address"]["status"], "PASS")

    def test_repo_baseline_p04_cross_checks_are_clean(self):
        # These four checks are independent of the owner's pending p05/typed-data work
        # and should stay clean on the p15 helper base (and after owner fixes).
        report = gate.run_gate(REPO_ROOT)
        by_id = {c["id"]: c for c in report["checks"]}
        for check_id in (
            "p05-baseline-json",
            "p04-inc-source-hashes",
            "p04-units-crosscheck",
            "p04-rulehooks-invariants",
        ):
            self.assertEqual(
                by_id[check_id]["status"],
                "PASS",
                check_id + ": " + json.dumps(by_id[check_id]["failures"], ensure_ascii=False),
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
