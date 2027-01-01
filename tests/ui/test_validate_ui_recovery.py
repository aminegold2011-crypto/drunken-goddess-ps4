"""Unit tests for tools/ui/validate_ui_recovery.py (task p10).

Run with:
  python -m unittest discover -s tests/ui -p "test_*.py"

The synthetic fixtures are mutated copies of the committed p10 deliverables in a
temporary directory; the real files in the repository are never modified.
"""
from __future__ import annotations

import contextlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TOOLS_UI = REPO / "tools" / "ui"
if str(TOOLS_UI) not in sys.path:
    sys.path.insert(0, str(TOOLS_UI))
import validate_ui_recovery as V  # noqa: E402

COPY_FILES = (
    "analysis/ui/recovered_ui_flow.json",
    "analysis/ui/widget_assets_map.json",
    "analysis/ui/inputs/resolution_register.json",
    "tests/ui/goldens/screen_trees.json",
    "schemas/ui/recovered_ui_flow.schema.json",
    "schemas/ui/widget_assets_map.schema.json",
    "schemas/ui/screen_tree_golden.schema.json",
    "docs/ui/recovered_ui_flow.md",
)


class ValidateUiRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="p10-validate-test-")
        cls.root = Path(cls._tmp.name)
        for rel in COPY_FILES:
            dst = cls.root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / rel, dst)
        shutil.copytree(REPO / "analysis/ui/layouts", cls.root / "analysis/ui/layouts")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    # -- helpers ---------------------------------------------------------
    def statuses(self) -> dict[str, tuple[bool, str]]:
        return {cid: (ok, msg) for ok, cid, msg in V.run_structural_checks(self.root)}

    def assert_check(self, checks, cid: str, expected_ok: bool) -> None:
        result = {c[1]: (c[0], c[2]) for c in checks}
        self.assertIn(cid, result)
        self.assertEqual(result[cid][0], expected_ok, f"{cid}: {result[cid][1]}")

    @contextlib.contextmanager
    def mutated_bytes(self, rel: str):
        path = self.root / rel
        original = path.read_bytes()
        try:
            yield path
        finally:
            path.write_bytes(original)

    def mutate_json(self, rel: str, fn):
        with self.mutated_bytes(rel) as path:
            data = json.loads(path.read_text(encoding="utf-8"))
            fn(data)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            return V.run_structural_checks(self.root)

    # -- baseline --------------------------------------------------------
    def test_committed_outputs_pass_all_structural_checks(self) -> None:
        checks = V.run_structural_checks(self.root)
        failed = [(cid, msg) for ok, cid, msg in checks if not ok]
        self.assertEqual(failed, [])
        self.assertEqual(len(checks), 31)
        self.assertTrue(all(ok for ok, _cid, _msg in checks))

    def test_cli_main_returns_zero_without_subprocess(self) -> None:
        import io
        from contextlib import redirect_stdout

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = V.main(["--root", str(self.root), "--no-subprocess"])
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("SELFTEST 31/31 checks passed", out)
        self.assertNotIn("FAIL ", out)

    # -- schema mutations ------------------------------------------------
    def test_schema_violation_detected_in_flow(self) -> None:
        checks = self.mutate_json(
            "analysis/ui/recovered_ui_flow.json",
            lambda d: d.__setitem__("schema", 123),
        )
        self.assert_check(checks, "schema-flow", False)
        self.assert_check(checks, "schema-id-flow", False)

    def test_schema_violation_detected_in_map(self) -> None:
        checks = self.mutate_json(
            "analysis/ui/widget_assets_map.json",
            lambda d: d.__setitem__("schema", 123),
        )
        self.assert_check(checks, "schema-map", False)
        self.assert_check(checks, "schema-id-map", False)

    def test_map_wrong_summary_type_detected(self) -> None:
        checks = self.mutate_json(
            "analysis/ui/widget_assets_map.json",
            lambda d: d["summary"].__setitem__("packages", "101"),
        )
        self.assert_check(checks, "schema-map", False)
        self.assert_check(checks, "packages-101", False)

    def test_schema_validator_rejects_non_object(self) -> None:
        schema = V.load_json(self.root, V.SCHEMA_FLOW_REL)
        ok, detail = V.validate_schema([], schema)
        self.assertFalse(ok)
        self.assertIn("schema error", detail)

    # -- package / tree mutations ---------------------------------------
    def test_dropping_a_node_fails_node_and_tree_checks(self) -> None:
        def drop(d):
            targets = [p for p in d["packages"] if len(p["nodes"]) > 1]
            self.assertTrue(targets)
            targets[0]["nodes"].pop()

        checks = self.mutate_json("analysis/ui/widget_assets_map.json", drop)
        self.assert_check(checks, "nodes-1028", False)
        self.assert_check(checks, "node-trees-consistent", False)

    def test_layout_digest_mismatch_detected(self) -> None:
        wmap = V.load_json(self.root, V.MAP_REL)
        pkg = next(p for p in wmap["packages"] if p["package"] == "WB_Boot")
        layout = self.root / pkg["layout_file"]
        self.assertTrue(layout.is_file())
        original = layout.read_bytes()
        try:
            layout.write_bytes(original + b"\n")
            checks = V.run_structural_checks(self.root)
            self.assert_check(checks, "layout-sha256", False)
        finally:
            layout.write_bytes(original)

    def test_duplicate_screen_id_detected(self) -> None:
        def dup(d):
            d["screens"][1]["id"] = d["screens"][0]["id"]

        checks = self.mutate_json("analysis/ui/recovered_ui_flow.json", dup)
        self.assert_check(checks, "screens-18", False)

    # -- resolution / r17 mutations -------------------------------------
    def test_r13_partial_without_probe_fails_register_check(self) -> None:
        def strip(d):
            item = next(x for x in d["r13_unknown_items"] if x["status_after"] == "partial")
            item["next_probe"] = ""

        checks = self.mutate_json("analysis/ui/inputs/resolution_register.json", strip)
        self.assert_check(checks, "resolutions-register", False)

    def test_r13_register_not_mirrored_in_flow_fails(self) -> None:
        checks = self.mutate_json(
            "analysis/ui/inputs/resolution_register.json",
            lambda d: d["r13_unknown_items"][0].__setitem__("resolution", "changed"),
        )
        self.assert_check(checks, "resolutions-register", False)

    def test_r17_placeholder_resolved_status_required(self) -> None:
        def downgrade(d):
            d["r17_resolutions"][0]["status_after"] = "partial"

        checks = self.mutate_json("analysis/ui/inputs/resolution_register.json", downgrade)
        self.assert_check(checks, "resolutions-register", False)

    def test_remaining_unknown_requires_next_probe(self) -> None:
        def blank(d):
            d["remaining_unknowns"][0]["next_probe"] = ""

        checks = self.mutate_json("analysis/ui/recovered_ui_flow.json", blank)
        self.assert_check(checks, "remaining-unknowns", False)

    # -- text / navigation / assets -------------------------------------
    def test_unresolved_runtime_text_key_detected(self) -> None:
        def unresolve(d):
            d["text_resolution"]["runtime_text_keys"][0]["resolved"] = False

        checks = self.mutate_json("analysis/ui/recovered_ui_flow.json", unresolve)
        self.assert_check(checks, "text-resolution", False)

    def test_navigation_rule_without_target_detected(self) -> None:
        def strip_target(d):
            for r in d["navigation"]["rules"]:
                for v in (r.get("directions_configured") or {}).values():
                    if v.get("rule") == "Explicit":
                        v["target_widget"] = None
                        return
            self.fail("no Explicit rule found")

        checks = self.mutate_json("analysis/ui/recovered_ui_flow.json", strip_target)
        self.assert_check(checks, "navigation-rules", False)

    def test_unresolved_asset_without_gap_detected(self) -> None:
        def strip_gap(d):
            for a in d["assets"]:
                if a["resolution"]["status"] == "package_hash_only_no_decoder":
                    a["resolution"]["gap"] = ""
                    return
            self.fail("no unresolved asset found")

        checks = self.mutate_json("analysis/ui/widget_assets_map.json", strip_gap)
        self.assert_check(checks, "widget-asset-map", True)  # still schema-valid, gaps checked separately
        self.assert_check(checks, "asset-gaps", False)

    def test_asset_status_summary_mismatch_detected(self) -> None:
        checks = self.mutate_json(
            "analysis/ui/widget_assets_map.json",
            lambda d: d["summary"]["assets_by_status"].__setitem__("resolved_texture", 999),
        )
        self.assert_check(checks, "widget-asset-map", False)

    def test_gap_without_remaining_unknown_detected(self) -> None:
        def drop_unknown(d):
            d["remaining_unknowns"] = [
                u for u in d["remaining_unknowns"]
                if u["id"] != "assets.asset_payloads_without_committed_decoder"
            ]

        checks = self.mutate_json("analysis/ui/recovered_ui_flow.json", drop_unknown)
        self.assert_check(checks, "remaining-unknowns", False)
        self.assert_check(checks, "asset-gaps", False)

    # -- host paths and doc ---------------------------------------------
    def test_absolute_host_path_detected_in_output(self) -> None:
        def inject(d):
            d["evidence_probe"] = r"loaded from C:\dgps4-a12\secret\path"

        checks = self.mutate_json("tests/ui/goldens/screen_trees.json", inject)
        # Adding an unknown field is schema-valid when additionalProperties is allowed,
        # but the host-path scan must still fail.
        self.assert_check(checks, "no-absolute-host-paths", False)

    def test_https_url_not_flagged_as_host_path(self) -> None:
        checks = V.run_structural_checks(self.root)
        self.assert_check(checks, "no-absolute-host-paths", True)

    def test_missing_doc_heading_detected(self) -> None:
        with self.mutated_bytes("docs/ui/recovered_ui_flow.md") as path:
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace("## Navigation rules\n", ""), encoding="utf-8", newline="\n")
            checks = V.run_structural_checks(self.root)
            self.assert_check(checks, "doc-complete", False)

    def test_doc_todo_placeholder_detected(self) -> None:
        with self.mutated_bytes("docs/ui/recovered_ui_flow.md") as path:
            text = path.read_text(encoding="utf-8")
            path.write_text(text + "\nTODO\n", encoding="utf-8", newline="\n")
            checks = V.run_structural_checks(self.root)
            self.assert_check(checks, "doc-complete", False)

    def test_missing_file_reported(self) -> None:
        path = self.root / "docs/ui/recovered_ui_flow.md"
        original = path.read_bytes()
        try:
            path.unlink()
            checks = V.run_structural_checks(self.root)
            self.assertEqual(len(checks), 1)
            self.assert_check(checks, "files-exist", False)
        finally:
            path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
