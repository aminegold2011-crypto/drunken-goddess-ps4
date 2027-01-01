#!/usr/bin/env python3
"""Tests for the p16 agent-57 clean-room / placeholder / guess audit tool.

Runs with stdlib unittest or pytest:

    python -m pytest tests/gameplay/test_p16_agent57_cleanroom_audit.py -q
    python -m unittest tests/gameplay/test_p16_agent57_cleanroom_audit.py -v

Covers:
- catalog validation against the recovered p06/p07/p08 dossiers;
- committed inventory schema, summary arithmetic, uniqueness and anchor state;
- coverage of all 21 search U-items, 20 scoring U-items and H1-H10;
- generic marker sweep fully claimed/allowlisted (0 unclassified);
- synthetic fixture tests for dynamic table/hypothesis detection, anchor
  missing/moved reporting, --check / --diff / --write-inventory modes;
- conditional byte-exact current-scan check when target files still match the
  pinned baseline hashes (skips cleanly after owner/helper merges change them).
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "gameplay" / "p16_agent57_cleanroom_audit.py"
INVENTORY_PATH = REPO_ROOT / "analysis" / "gameplay" / "p16_agent57_cleanroom_inventory.json"
DOC_PATH = REPO_ROOT / "docs" / "gameplay" / "p16_agent57_cleanroom_audit.md"
SEARCH_RECOVERED = REPO_ROOT / "analysis" / "gameplay" / "search_rules_recovered.json"
SCORING_RECOVERED = REPO_ROOT / "analysis" / "gameplay" / "scoring_recovered.json"
FAM_RECOVERED = REPO_ROOT / "analysis" / "gameplay" / "fam_runtime_recovered.json"


def load_tool():
    spec = importlib.util.spec_from_file_location("p16_agent57_cleanroom_audit", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


TOOL = load_tool()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CommittedInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inventory = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
        cls.recovered = TOOL.load_recovered(REPO_ROOT)

    def test_schema_and_baseline(self):
        inv = self.inventory
        self.assertEqual(inv["schema"], TOOL.SCHEMA)
        self.assertEqual(inv["schema"], "dgps4.p16_agent57.cleanroom_audit.v1")
        self.assertEqual(inv["task"], "p16")
        self.assertEqual(inv["agent"], "agent-57")
        self.assertEqual(inv["baseline"]["commit"], TOOL.BASELINE_COMMIT)
        self.assertEqual(len(inv["baseline"]["commit"]), 40)
        self.assertEqual(inv["baseline"]["inventory_path"], TOOL.INVENTORY_REL)
        self.assertEqual(inv["scope"]["target_files"], len(TOOL.TARGETS))
        self.assertEqual(inv["scope"]["modules"], TOOL.MODULE_ORDER)

    def test_canonical_json_round_trip(self):
        raw = INVENTORY_PATH.read_text(encoding="utf-8")
        self.assertEqual(raw, TOOL.canonical_json(self.inventory))
        self.assertTrue(raw.endswith("\n"))
        self.assertNotIn("\r", raw)

    def test_summary_matches_findings(self):
        inv = self.inventory
        findings = inv["findings"]
        summary = inv["summary"]
        self.assertEqual(summary["findings"], len(findings))
        self.assertEqual(summary["curated"], sum(1 for f in findings if f["origin"] == "curated"))
        self.assertEqual(summary["unresolved_table_entries"],
                         sum(1 for f in findings if f["origin"] == "unresolved_table"))
        self.assertEqual(summary["hypothesis_entries"],
                         sum(1 for f in findings if f["origin"] == "hypothesis_table"))
        self.assertEqual(summary["anchor_missing"],
                         sum(1 for f in findings if not f["anchor_found"]))
        self.assertEqual(summary["mapped_to_recovered"],
                         sum(1 for f in findings if f["recovered_rule"]))

        def count(field):
            out = {}
            for f in findings:
                key = f[field] or "(empty)"
                out[key] = out.get(key, 0) + 1
            return dict(sorted(out.items()))

        self.assertEqual(summary["by_module"], count("module"))
        self.assertEqual(summary["by_category"], count("category"))
        self.assertEqual(summary["by_severity"], count("severity"))
        self.assertEqual(summary["by_action"], count("action"))
        self.assertEqual(summary["by_recovered_status"], count("recovered_status"))
        family = summary["by_recovered_rule_family"]
        self.assertEqual(family["p06_search"], sum(1 for f in findings if f["recovered_rule"].startswith("p06:")))
        self.assertEqual(family["p07_scoring"], sum(1 for f in findings if f["recovered_rule"].startswith("p07:")))
        self.assertEqual(family["p08_fam"], sum(1 for f in findings if f["recovered_rule"].startswith("p08:")))
        self.assertEqual(family["unmapped_session_or_ui"], sum(1 for f in findings if not f["recovered_rule"]))
        self.assertEqual(sum(family.values()), len(findings))

    def test_finding_identity_and_fields(self):
        inv = self.inventory
        ids = [f["id"] for f in inv["findings"]]
        self.assertEqual(len(ids), len(set(ids)), "duplicate finding ids")
        target_paths = {t["path"] for t in inv["targets"]}
        locations = [(f["file"], f["line"]) for f in inv["findings"]]
        self.assertEqual(len(locations), len(set(locations)), "duplicate file+line findings")
        for f in inv["findings"]:
            self.assertIn(f["file"], target_paths)
            self.assertIn(f["category"], TOOL.CATEGORIES)
            self.assertIn(f["severity"], TOOL.SEVERITIES)
            self.assertIn(f["action"], TOOL.ACTIONS)
            self.assertTrue(f["symbol"])
            self.assertTrue(f["summary"])
            self.assertTrue(f["resolution"])
            self.assertTrue(f["recovered_rule"] == "" or f["recovered_status"] != "unmapped")

    def test_all_anchors_resolve_at_baseline(self):
        inv = self.inventory
        self.assertEqual(inv["summary"]["anchor_missing"], 0)
        for f in inv["findings"]:
            self.assertTrue(f["anchor_found"], f["id"])
            self.assertIsNotNone(f["line"], f["id"])
            self.assertEqual(f["line"], f["line_hint"], f["id"])
            self.assertFalse(f["line_moved"], f["id"])
            self.assertTrue(f["line_text"], f["id"])
            self.assertIn(f["anchor"], f["line_text"] if f["origin"] == "curated" else f["line_text"] + f["anchor"])

    def test_recovered_coverage_complete(self):
        inv = self.inventory
        recovered = self.recovered
        search_u = sorted(f["id"].split("-")[-1] for f in inv["findings"]
                          if f["origin"] == "unresolved_table" and f["file"] == TOOL.SEARCH_CPP)
        scoring_u = sorted(f["id"].split("-")[-1] for f in inv["findings"]
                           if f["origin"] == "unresolved_table" and f["file"] == TOOL.SCORING_CPP)
        hyps = sorted((f["id"].split("-")[-1] for f in inv["findings"]
                       if f["origin"] == "hypothesis_table"),
                      key=lambda s: int(s[1:]))
        self.assertEqual(search_u, [f"U{i:02d}" for i in range(1, 22)])
        self.assertEqual(scoring_u, [f"U{i:02d}" for i in range(1, 21)])
        self.assertEqual(hyps, [f"H{i}" for i in range(1, 11)])
        self.assertEqual(sorted(recovered["search_rules"]), search_u)
        self.assertEqual(sorted(recovered["scoring_items"]), sorted(scoring_u + hyps))

        by_id = {f["id"]: f for f in inv["findings"]}
        self.assertEqual(by_id["SRCH-UNRES-U07"]["recovered_status"], "recovered_with_caveats")
        self.assertEqual(by_id["SRCH-UNRES-U07"]["action"], "update_stale_fact")
        self.assertEqual(by_id["SRCH-UNRES-U14"]["recovered_status"],
                         "recovered_missing_asset_resolved")
        self.assertEqual(by_id["SRCH-UNRES-U02"]["action"], "replace_with_recovered")
        self.assertEqual(by_id["SCOR-UNRES-U01"]["recovered_status"], "resolved")
        self.assertEqual(by_id["SCOR-UNRES-U18"]["recovered_status"], "resolved")
        self.assertEqual(by_id["SCOR-UNRES-U18"]["action"], "replace_with_recovered")
        self.assertEqual(by_id["SCOR-EV-NUMBER"]["recovered_status"], "resolved")
        self.assertEqual(by_id["SCOR-HYPO-H5"]["recovered_status"], "resolved")
        self.assertEqual(by_id["SCOR-HYPO-H5"]["action"], "replace_with_recovered")
        for f in inv["findings"]:
            rule = f["recovered_rule"]
            if not rule:
                continue
            _rule, status, title = TOOL.resolve_recovered(rule, recovered)
            self.assertEqual(f["recovered_status"], status, f["id"])
            self.assertEqual(f["recovered_title"], title, f["id"])

    def test_generic_sweep_fully_classified(self):
        sweep = self.inventory["generic_sweep"]
        self.assertEqual(sweep["unclassified_count"], 0)
        self.assertEqual(sweep["unclassified"], [])
        self.assertEqual(sweep["total_marker_lines"],
                         sweep["claimed_by_catalog_or_tables"] + sweep["allowlisted"])
        self.assertEqual(sum(sweep["allowlisted_by_rule"].values()), sweep["allowlisted"])
        self.assertGreater(sweep["total_marker_lines"], 0)
        self.assertIn("clean_room", {p["name"] for p in sweep["patterns"]})
        self.assertIn("fallback", {p["name"] for p in sweep["patterns"]})
        self.assertIn("reconstruction", {p["name"] for p in sweep["patterns"]})
        self.assertIn("telemetry_unresolved_identifier",
                      {a["name"] for a in sweep["allowlist"]})

    def test_migration_gaps_present(self):
        gaps = {g["id"]: g for g in self.inventory["migration_gaps"]}
        self.assertEqual(set(gaps), {
            "GAP-FAM-RPMODEL", "GAP-SEARCH-RULES", "GAP-SCORING-RULES", "GAP-RESULT-UI",
        })
        for gap in gaps.values():
            self.assertEqual(gap["status"], "open")
            self.assertTrue(gap["summary"])
            self.assertTrue(gap["action"])
            self.assertTrue(gap["handoff"])

    def test_recovered_sources_hashes_match(self):
        inv = self.inventory
        expected = {
            TOOL.RECOVERED_SEARCH: SEARCH_RECOVERED,
            TOOL.RECOVERED_SCORING: SCORING_RECOVERED,
            TOOL.RECOVERED_FAM: FAM_RECOVERED,
        }
        self.assertEqual({s["path"] for s in inv["recovered_sources"]}, set(expected))
        for src in inv["recovered_sources"]:
            path = expected[src["path"]]
            self.assertEqual(src["sha256"], sha256_file(path))
            self.assertEqual(src["bytes"], path.stat().st_size)

    def test_scan_matches_committed_inventory_when_baseline_unchanged(self):
        inv = self.inventory
        current_hashes = {
            t["path"]: sha256_file(REPO_ROOT / t["path"]) for t in inv["targets"]
        }
        baseline_hashes = {t["path"]: t["sha256"] for t in inv["targets"]}
        if current_hashes != baseline_hashes:
            self.skipTest("target files changed since baseline 0b1f537; run tool --diff to review drift")
        current = TOOL.scan(REPO_ROOT)
        self.assertEqual(TOOL.canonical_json(current), TOOL.canonical_json(inv))

    def test_doc_exists_and_mentions_inventory_hash(self):
        self.assertTrue(DOC_PATH.exists(), "audit documentation missing")
        doc = DOC_PATH.read_text(encoding="utf-8")
        self.assertIn("p16_agent57_cleanroom_inventory.json", doc)
        self.assertIn(sha256_file(INVENTORY_PATH), doc)


class CatalogValidationTests(unittest.TestCase):
    def test_catalog_validates_against_recovered(self):
        recovered = TOOL.load_recovered(REPO_ROOT)
        self.assertEqual(TOOL.validate_catalog(recovered), [])
        self.assertGreaterEqual(len(TOOL.CATALOG), 150)
        ids = [entry[0] for entry in TOOL.CATALOG]
        self.assertEqual(len(ids), len(set(ids)))

    def test_resolve_recovered_rejects_unknown_keys(self):
        recovered = TOOL.load_recovered(REPO_ROOT)
        with self.assertRaises(ValueError):
            TOOL.resolve_recovered("p06:U99", recovered)
        with self.assertRaises(ValueError):
            TOOL.resolve_recovered("p07:H99", recovered)
        with self.assertRaises(ValueError):
            TOOL.resolve_recovered("p08:open_blocker:nope", recovered)
        with self.assertRaises(ValueError):
            TOOL.resolve_recovered("p08:manifest_gap_99", recovered)
        with self.assertRaises(ValueError):
            TOOL.resolve_recovered("p09:X", recovered)
        self.assertEqual(TOOL.resolve_recovered("", recovered), ("", "unmapped", ""))
        self.assertEqual(
            TOOL.resolve_recovered("p08:rule_0010", recovered)[1],
            "resolved_disabled_placeholder",
        )
        self.assertEqual(TOOL.resolve_recovered("p08:manifest_gap_11", recovered)[1],
                         "blocked_engine_loop_default")

    def test_find_anchor_occurrence_and_missing(self):
        lines = ["alpha", "beta", "alpha", "gamma"]
        self.assertEqual(TOOL.find_anchor(lines, "alpha", 0), (1, "alpha"))
        self.assertEqual(TOOL.find_anchor(lines, "alpha", 1), (3, "alpha"))
        self.assertEqual(TOOL.find_anchor(lines, "alpha", 2), (None, None))
        self.assertEqual(TOOL.find_anchor(lines, "missing", 0), (None, None))


class SyntheticFixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="p16_agent57_fixture_"))
        for rel in (TOOL.RECOVERED_SEARCH, TOOL.RECOVERED_SCORING, TOOL.RECOVERED_FAM):
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / rel, dst)
        for _module, rel in TOOL.TARGETS:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text("// stub fixture line\n", encoding="utf-8", newline="\n")
        # Dynamic tables: one blocker search U item and one resolved scoring H item.
        (self.tmp / TOOL.SEARCH_CPP).write_text(
            '// stub fixture line\n'
            'const std::vector<UnresolvedMechanic>& unresolved_mechanics() {\n'
            '  static const std::vector<UnresolvedMechanic> table = {\n'
            '      {"U07", "IMC input modifier parameters",\n'
            '       "detail", "policy", "probe", {kRuleX}},\n'
            '      {"U16", "Unresolved Base FText placeholders",\n'
            '       "detail clean-room fallback", "policy", "probe", {kRuleY}},\n'
            '  };\n'
            '}\n',
            encoding="utf-8", newline="\n",
        )
        (self.tmp / TOOL.SCORING_CPP).write_text(
            '// stub fixture line\n'
            'const std::vector<UnresolvedMechanic>& unresolved_mechanics() {\n'
            '  static const std::vector<UnresolvedMechanic> values = {\n'
            '      {"U01", "Cumulative XP table arithmetic",\n'
            '       "native detail", "policy", "probe", {kRuleZ}},\n'
            '      {"U05", "LP column interpretation",\n'
            '       "native detail", "policy", "probe", {kRuleW}},\n'
            '  };\n'
            '}\n',
            encoding="utf-8", newline="\n",
        )
        (self.tmp / TOOL.SCORING_INC).write_text(
            'void populate_generated_hypotheses(std::vector<HypothesisRef>& out) {\n'
            '  {\n'
            '    HypothesisRef h;\n'
            '    h.id = "H1";\n'
            '    h.topic = "Cumulative XP table construction";\n'
            '    h.hypothesis = "hypothesis text";\n'
            '    out.push_back(h);\n'
            '  }\n'
            '  {\n'
            '    HypothesisRef h;\n'
            '    h.id = "H5";\n'
            '    h.topic = "LP column interpretation";\n'
            '    h.hypothesis = "hypothesis text";\n'
            '    out.push_back(h);\n'
            '  }\n'
            '}\n',
            encoding="utf-8", newline="\n",
        )
        # One catalogued anchor in the session cpp for drift tests.
        (self.tmp / TOOL.SESSION_CPP).write_text(
            '// stub fixture line\n'
            '      {"T06", "SelectGlassPlayer", "SelectGlassPlayer", StateIndex::SelectGlassPlayer",\n',
            encoding="utf-8", newline="\n",
        )

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_main(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = TOOL.main(["--root", str(self.tmp), *args])
        return code, buf.getvalue()

    def test_scan_detects_dynamic_tables_and_unclassified(self):
        inv = TOOL.scan(self.tmp)
        ids = {f["id"]: f for f in inv["findings"]}
        self.assertIn("SRCH-UNRES-U07", ids)
        self.assertEqual(ids["SRCH-UNRES-U07"]["recovered_status"], "recovered_with_caveats")
        self.assertEqual(ids["SRCH-UNRES-U07"]["action"], "update_stale_fact")
        self.assertIn("SRCH-UNRES-U16", ids)
        self.assertEqual(ids["SRCH-UNRES-U16"]["recovered_status"], "recovered")
        self.assertEqual(ids["SRCH-UNRES-U16"]["action"], "replace_with_recovered")
        self.assertIn("SCOR-UNRES-U01", ids)
        self.assertIn("SCOR-UNRES-U05", ids)
        self.assertEqual(ids["SCOR-HYPO-H1"]["recovered_status"], "resolved")
        self.assertEqual(ids["SCOR-HYPO-H1"]["action"], "replace_with_recovered")
        self.assertEqual(ids["SCOR-HYPO-H5"]["recovered_status"], "resolved")
        self.assertEqual(ids["SCOR-HYPO-H5"]["action"], "replace_with_recovered")
        self.assertTrue(ids["SESS-T06"]["anchor_found"])
        self.assertEqual(inv["summary"]["anchor_missing"], len(TOOL.CATALOG) - 1)
        # The stub search_collection.h has no catalogued lines and no generic
        # markers; the stub fixture "stub fixture line" matches the stub pattern.
        sweep = inv["generic_sweep"]
        self.assertGreater(sweep["unclassified_count"], 0)
        self.assertTrue(any(u["patterns"] == ["stub"] for u in sweep["unclassified"]))

    def test_write_check_and_diff_modes(self):
        code, out = self.run_main("--write-inventory")
        self.assertEqual(code, 0)
        self.assertIn("wrote analysis/gameplay/p16_agent57_cleanroom_inventory.json", out)
        code, out = self.run_main("--check")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("OK:"))

        # Remove the SESS-T06 anchor line, then check/diff.
        session_cpp = self.tmp / TOOL.SESSION_CPP
        session_cpp.write_text("// stub fixture line\n", encoding="utf-8", newline="\n")
        code, out = self.run_main("--check")
        self.assertEqual(code, 1)
        self.assertIn("FAIL: committed inventory differs from current scan", out)
        self.assertIn("REMOVED/RESOLVED ANCHORS: SESS-T06", out)

        code, out = self.run_main("--diff")
        self.assertEqual(code, 0)
        self.assertIn("REMOVED/RESOLVED ANCHORS: SESS-T06", out)
        self.assertIn("drift items:", out)

        code, out = self.run_main("--write-inventory")
        self.assertEqual(code, 0)
        code, _out = self.run_main("--check")
        self.assertEqual(code, 0)

    def test_check_fails_on_missing_inventory(self):
        code, out = self.run_main("--check")
        self.assertEqual(code, 1)
        self.assertIn("FAIL: committed inventory missing", out)


if __name__ == "__main__":
    unittest.main()
