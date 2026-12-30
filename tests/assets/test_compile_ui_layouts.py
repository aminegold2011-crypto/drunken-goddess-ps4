#!/usr/bin/env python3
"""Integrity and determinism tests for tools/assets/compile_ui_layouts.py (task x07).

Run from the repository root:

  python tests/assets/test_compile_ui_layouts.py -v
  python -m unittest discover -s tests/assets -p "test_compile_ui_layouts.py" -v

The tests read only committed repository files: the e06 layouts under
analysis/ui/layouts/, the analysis inventories, the compiled bundle
analysis/ui/runtime/ui_layouts_bundle.json, the reference integrity report
analysis/ui/runtime/reference_integrity.json and the dg.asset-fragment/1
fragment analysis/ui/ui_fragment.json. No original game files are needed.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
if str(TOOLS_ASSETS) not in sys.path:
    sys.path.insert(0, str(TOOLS_ASSETS))

import compile_ui_layouts as cul  # noqa: E402

BUNDLE_PATH = REPO_ROOT / "analysis" / "ui" / "runtime" / "ui_layouts_bundle.json"
REPORT_PATH = REPO_ROOT / "analysis" / "ui" / "runtime" / "reference_integrity.json"
FRAGMENT_PATH = REPO_ROOT / "analysis" / "ui" / "ui_fragment.json"
BUILD_MANIFEST = TOOLS_ASSETS / "build_manifest.py"
COMPILER = TOOLS_ASSETS / "compile_ui_layouts.py"

IDPATH_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")

RESOLVED_STATUSES = ("resolved", "external_dataset")
EXPLAINED_STATUSES = ("not_converted", "runtime_owned", "engine_internal")


def _load(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class _Fixture:
    """Lazy, read-only view over the committed x07 artifacts."""

    bundle: dict | None = None
    report: dict | None = None
    fragment: dict | None = None
    index: dict | None = None
    screens_doc: dict | None = None
    loc_map: dict | None = None
    game_levels: dict | None = None
    raw_layouts: dict[str, dict] | None = None

    @classmethod
    def get_bundle(cls) -> dict:
        if cls.bundle is None:
            cls.bundle = _load(BUNDLE_PATH)
        return cls.bundle

    @classmethod
    def get_report(cls) -> dict:
        if cls.report is None:
            cls.report = _load(REPORT_PATH)
        return cls.report

    @classmethod
    def get_fragment(cls) -> dict:
        if cls.fragment is None:
            cls.fragment = _load(FRAGMENT_PATH)
        return cls.fragment

    @classmethod
    def get_index(cls) -> dict:
        if cls.index is None:
            cls.index = _load(REPO_ROOT / "analysis" / "ui" / "layouts" / "index.json")
        return cls.index

    @classmethod
    def get_screens_doc(cls) -> dict:
        if cls.screens_doc is None:
            cls.screens_doc = _load(REPO_ROOT / "analysis" / "ui" / "layouts" / "screens.json")
        return cls.screens_doc

    @classmethod
    def get_loc_map(cls) -> dict:
        if cls.loc_map is None:
            cls.loc_map = _load(REPO_ROOT / "analysis" / "text" / "localization_map.json")
        return cls.loc_map

    @classmethod
    def get_game_levels(cls) -> dict:
        if cls.game_levels is None:
            cls.game_levels = _load(REPO_ROOT / "analysis" / "gameplay" / "extracted" / "data" / "game_levels.json")
        return cls.game_levels

    @classmethod
    def get_raw_layouts(cls) -> dict[str, dict]:
        if cls.raw_layouts is None:
            layouts = {}
            for pkg in cls.get_index()["packages"]:
                rel = "analysis/ui/layouts/" + pkg["widget_output"].replace("\\", "/")
                layouts[pkg["asset_name"]] = _load(REPO_ROOT / rel)
            cls.raw_layouts = layouts
        return cls.raw_layouts


def _all_refs(node, path=""):
    """Yield (json-path, ref-dict) for every normalized object reference."""
    if isinstance(node, dict):
        if "status" in node and "class" in node and "ue_path" in node:
            yield path, node
        for key, value in node.items():
            yield from _all_refs(value, f"{path}.{key}" if path else str(key))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _all_refs(value, f"{path}[{i}]")


class CompileUiLayoutsTests(unittest.TestCase):
    maxDiff = None

    # ------------------------------------------------------------------
    # Determinism / regeneration
    # ------------------------------------------------------------------

    def test_compiler_output_is_deterministic_and_matches_committed(self):
        committed = {
            cul.BUNDLE_DEFAULT_REL: BUNDLE_PATH.read_bytes(),
            cul.REPORT_DEFAULT_REL: REPORT_PATH.read_bytes(),
            cul.FRAGMENT_DEFAULT_REL: FRAGMENT_PATH.read_bytes(),
        }
        first = cul.compile_all(REPO_ROOT)
        second = cul.compile_all(REPO_ROOT)
        for rel, data in committed.items():
            self.assertEqual(first["outputs"][rel], data, f"{rel}: committed output is stale")
            self.assertEqual(first["outputs"][rel], second["outputs"][rel], f"{rel}: non-deterministic")

    def test_cli_check_mode_passes(self):
        proc = subprocess.run(
            [sys.executable, str(COMPILER), "--check", "--quiet"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)

    def test_missing_input_raises_compile_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(cul.CompileError):
                cul.compile_all(Path(tmp))

    # ------------------------------------------------------------------
    # Top-level counts
    # ------------------------------------------------------------------

    def test_top_level_summary_and_package_totals(self):
        b = _Fixture.get_bundle()
        index = _Fixture.get_index()
        self.assertEqual(b["schema"], "dgps4.ui_runtime_bundle/1")
        self.assertEqual(b["generator"]["producer"], "x07-ui-layouts/1.0")
        s = b["summary"]
        self.assertEqual(s["packages"], 101)
        self.assertEqual(s["widgets"], 1028)
        self.assertEqual(s["widget_slots"], 928)
        self.assertEqual(s["texts"], 279)
        self.assertEqual(s["animations"], 77)
        self.assertEqual(s["screens"], 17)
        self.assertEqual(s["screens_with_packages"], 16)
        self.assertEqual(s["levels"], 5)
        self.assertEqual(s["unique_asset_refs"], 154)
        self.assertEqual(s["asset_ref_entries"], 381)
        self.assertEqual(s["reference_occurrences"], 583)
        self.assertEqual(s["unexplained_unresolved_refs"], 0)
        self.assertEqual(s["localization_keys"], 91)
        self.assertEqual(s["localization_keys_missing"], 0)
        self.assertEqual(index["counts"]["widgets"], 1028)
        self.assertEqual(index["counts"]["widget_slots"], 928)
        self.assertEqual(index["counts"]["texts"], 279)
        self.assertEqual(index["counts"]["animations"], 77)
        self.assertEqual(index["counts"]["asset_refs"], 381)

        packages = b["packages"]
        self.assertEqual(len(packages), 101)
        self.assertEqual(set(packages), {p["asset_name"] for p in index["packages"]})
        self.assertEqual(sum(p["counts"]["widgets"] for p in packages.values()), 1028)
        self.assertEqual(sum(p["counts"]["widget_slots"] for p in packages.values()), 928)
        self.assertEqual(sum(len(p["texts"]) for p in packages.values()), 279)
        self.assertEqual(sum(len(p["animations"]) for p in packages.values()), 77)
        self.assertEqual(sum(p["counts"]["asset_refs"] for p in packages.values()), 381)
        self.assertEqual(s["native_rooted_packages"], ["WB_OverkillBonus"])
        self.assertEqual(packages["WB_OverkillBonus"]["widgets"], [])
        self.assertIsNone(packages["WB_OverkillBonus"]["root_widget"])

        # Index package counts assumed at compile time must match the source layout files.
        raw = _Fixture.get_raw_layouts()
        for asset_name, doc in raw.items():
            self.assertEqual(len(doc["widgets"]), packages[asset_name]["counts"]["widgets"], asset_name)
            self.assertEqual(len(doc["texts"]), len(packages[asset_name]["texts"]), asset_name)

    def test_provenance_is_deterministic_and_relative(self):
        b = _Fixture.get_bundle()
        prov = b["provenance"]
        self.assertEqual(prov["task"], "x07")
        self.assertEqual(prov["input_count"], len(prov["inputs"]))
        self.assertGreaterEqual(prov["input_count"], 109)
        input_paths = [r["path"] for r in prov["inputs"]]
        self.assertEqual(input_paths, sorted(set(input_paths)))
        for rec in prov["inputs"]:
            self.assertFalse(Path(rec["path"]).is_absolute(), rec["path"])
            data = (REPO_ROOT / rec["path"]).read_bytes()
            self.assertEqual(rec["bytes"], len(data), rec["path"])
            self.assertEqual(rec["sha256"], _sha256_bytes(data), rec["path"])
        lines = "".join(f"{r['path']}:{r['sha256']}\n" for r in prov["inputs"])
        self.assertEqual(prov["input_digest_sha256"], _sha256_bytes(lines.encode("utf-8")))
        text = BUNDLE_PATH.read_text(encoding="utf-8")
        self.assertNotIn(str(REPO_ROOT), text)
        self.assertNotIn("generated_utc", text)

    # ------------------------------------------------------------------
    # Widget trees, slots, text bindings
    # ------------------------------------------------------------------

    def test_widget_trees_and_slots_are_consistent(self):
        b = _Fixture.get_bundle()
        raw = _Fixture.get_raw_layouts()
        total_slots = 0
        total_inline_text = 0
        total_fonts = 0
        for asset_name, pkg in b["packages"].items():
            widgets = pkg["widgets"]
            by_path = {w["path"]: w for w in widgets}
            self.assertEqual(len(by_path), len(widgets), asset_name)
            src = raw[asset_name]
            self.assertEqual([w["path"] for w in widgets], [w["path"] for w in src["widgets"]], asset_name)
            self.assertEqual(pkg["file"], src["file"], asset_name)
            self.assertEqual(pkg["package"], src["package"], asset_name)
            for node in widgets:
                self.assertEqual(node["parent"] is None, node["depth"] == 0, f"{asset_name}:{node['path']}")
                if node["parent"] is not None:
                    self.assertIn(node["parent"], by_path)
                    self.assertIn(node["path"], by_path[node["parent"]]["children"])
                    self.assertEqual(node["depth"], by_path[node["parent"]]["depth"] + 1)
                for child in node["children"]:
                    self.assertIn(child, by_path)
                    self.assertEqual(by_path[child]["parent"], node["path"])
                if node["slot"] is not None:
                    total_slots += 1
                    self.assertIn("class", node["slot"])
                    self.assertIn("order", node["slot"])
                    if node["slot"]["class"] == "CanvasPanelSlot":
                        ld = node["slot"]["layout_data"]
                        self.assertEqual(set(ld), {"anchors", "offsets", "alignment"})
                        self.assertEqual(set(ld["anchors"]["min"]), {"x", "y"})
                        self.assertEqual(set(ld["offsets"]), {"left", "top", "right", "bottom"})
                        self.assertIn("auto_size", node["slot"])
                        self.assertIn("z_order", node["slot"])
                    if "alignment" in node["slot"]["class"].lower() or node["slot"]["class"] in (
                        "OverlaySlot",
                        "HorizontalBoxSlot",
                        "VerticalBoxSlot",
                    ):
                        for key in ("horizontal_alignment", "vertical_alignment"):
                            self.assertNotIn("::", str(node["slot"].get(key, "")))
                    if node["slot"]["class"] in ("HorizontalBoxSlot", "VerticalBoxSlot"):
                        self.assertIn(node["slot"]["size"]["rule"], ("automatic", "fill"))
                self.assertNotIn("::", node["visibility"])
                self.assertIn(node["visibility"], ("Visible", "Collapsed", "Hidden", "HitTestInvisible", "SelfHitTestInvisible"))
                if "text" in node:
                    total_inline_text += 1
                    self.assertIn(node["text"]["kind"], ("string_table", "literal", "culture_invariant"))
                if "font" in node:
                    total_fonts += 1
            self.assertEqual(sum(1 for w in widgets if w["slot"] is not None), pkg["counts"]["widget_slots"], asset_name)
            self.assertEqual(pkg["counts"]["widget_slots"], src["counts"]["widget_slots"], asset_name)
            root_path = pkg["root_widget"]
            if root_path is not None:
                root = by_path[root_path]
                self.assertIsNone(root["parent"])
                self.assertEqual(root["depth"], 0)
                self.assertEqual(pkg["root_widget_class"], root["class"])
            self.assertEqual(pkg["counts"]["inline_texts"], sum(1 for w in widgets if "text" in w))
            self.assertEqual(pkg["counts"]["font_nodes"], sum(1 for w in widgets if "font" in w))
        self.assertEqual(total_slots, 928)
        self.assertEqual(total_inline_text, 150)
        self.assertEqual(total_fonts, 170)
        self.assertEqual(b["summary"]["slot_class_counts"]["OverlaySlot"], 256)
        self.assertEqual(b["summary"]["slot_class_counts"]["CanvasPanelSlot"], 192)

    def test_widget_texts_and_localization_resolution(self):
        b = _Fixture.get_bundle()
        loc_index = _Fixture.get_loc_map()["key_index"]
        loc = b["localization"]
        self.assertEqual(loc["counts"]["keys"], 91)
        self.assertEqual(loc["counts"]["keys_resolved"], 91)
        self.assertEqual(loc["counts"]["keys_missing"], 0)
        self.assertEqual(loc["missing_keys"], [])
        self.assertEqual(loc["text_keys"].keys(), set(loc_index) & set(loc["text_keys"]))
        seen_scope = {"widget": 0, "default": 0}
        seen_st = 0
        for asset_name, pkg in b["packages"].items():
            by_path = {w["path"]: w for w in pkg["widgets"]}
            for t in pkg["texts"]:
                scope = t["scope"]
                seen_scope[scope] += 1
                self.assertIn(t["kind"], ("string_table", "literal", "culture_invariant"))
                if scope == "widget":
                    self.assertIn(t["widget_path"], by_path, f"{asset_name}:{t['location']}")
                    self.assertTrue(t["property"])
                    node = by_path[t["widget_path"]]
                    if t["property"] == "Text" and "text" in node:
                        self.assertEqual(node["text"]["history_type"], t["history_type"])
                        self.assertEqual(node["text"]["kind"], t["kind"])
                else:
                    self.assertEqual(scope, "default")
                    self.assertTrue(t["cdo_class"])
                    self.assertTrue(t["property"])
                if t["kind"] == "string_table":
                    seen_st += 1
                    self.assertTrue(t["key_resolved"])
                    self.assertEqual(t["table"], loc_index[t["key"]]["table"])
                    self.assertEqual(t["namespace"], loc_index[t["key"]]["namespace"])
                    self.assertIn(t["key"], loc["text_keys"])
                elif t["kind"] == "culture_invariant":
                    self.assertIn("culture_invariant_string", t)
                else:
                    self.assertNotIn("key_resolved", t)
            self.assertEqual(pkg["counts"]["texts"], len(pkg["texts"]))
            self.assertEqual(pkg["text_counts"]["by_scope"].get("widget", 0), sum(1 for t in pkg["texts"] if t["scope"] == "widget"))
            self.assertEqual(pkg["text_counts"]["by_scope"].get("default", 0), sum(1 for t in pkg["texts"] if t["scope"] == "default"))
        self.assertEqual(seen_scope, {"widget": 224, "default": 55})
        self.assertEqual(seen_st, 142)
        self.assertEqual(loc["counts"]["occurrences"], 142)
        for key, info in loc["text_keys"].items():
            self.assertEqual(info["table"], loc_index[key]["table"])
            self.assertEqual(info["namespace"], loc_index[key]["namespace"])
            self.assertEqual(info["occurrences"], sum(
                1 for p in b["packages"].values() for t in p["texts"] if t["kind"] == "string_table" and t["key"] == key
            ))

    # ------------------------------------------------------------------
    # Reference integrity and runtime asset tables
    # ------------------------------------------------------------------

    def test_reference_integrity_summary(self):
        b = _Fixture.get_bundle()
        r = _Fixture.get_report()
        s = r["summary"]
        self.assertEqual(r["schema"], "dgps4.ui_reference_integrity/1")
        self.assertEqual(len(r["refs"]), 154)
        self.assertEqual(s["unique_refs"], 154)
        self.assertEqual(s["asset_ref_entries"], 381)
        self.assertEqual(s["reference_occurrences"], 583)
        self.assertEqual(s["status_counts"], {
            "resolved": 124,
            "external_dataset": 9,
            "not_converted": 16,
            "runtime_owned": 4,
            "engine_internal": 1,
        })
        self.assertEqual(sum(s["status_counts"].values()), 154)
        self.assertEqual(s["resolved_or_external_refs"], 133)
        self.assertEqual(s["explained_unresolved_refs"], 21)
        self.assertEqual(s["unexplained_unresolved_refs"], 0)
        self.assertEqual(s["missing_runtime_assets"], 0)
        self.assertEqual(r["unexplained"], [])
        self.assertEqual(r["missing"]["runtime_assets"], [])
        self.assertEqual(r["missing"]["localization_keys"], [])
        self.assertEqual(r["missing"]["text_bindings"], [])
        self.assertEqual(s["default_cdo_mismatches"], 0)
        self.assertEqual(s["text_bindings_bad"], 0)
        self.assertEqual(s["sounds_without_extracted_wav"], 0)
        self.assertEqual(s["localization_keys_resolved"], 91)
        self.assertEqual(s["localization_key_occurrences"], 142)
        # Bundle carries the same integrity summary and points at the report.
        self.assertEqual(b["reference_integrity"]["report_path"], "analysis/ui/runtime/reference_integrity.json")
        self.assertEqual(b["reference_integrity"]["summary"], s)

    def test_every_reference_is_resolved_or_explained(self):
        r = _Fixture.get_report()
        b = _Fixture.get_bundle()
        tables = b["assets"]
        for ref in r["refs"]:
            status = ref["status"]
            self.assertIn(status, RESOLVED_STATUSES + EXPLAINED_STATUSES, ref["ue_path"])
            if status in EXPLAINED_STATUSES:
                self.assertTrue(ref.get("reason_code"), ref["ue_path"])
                self.assertTrue(ref.get("reason"), ref["ue_path"])
                self.assertIn(ref["reason_code"], r["by_reason_code"])
            if status == "resolved":
                self.assertIn("runtime_path", ref)
                cul.validate_idpath(ref["runtime_path"])
                cls = ref["class"]
                if cls == "Texture2D":
                    self.assertIn(ref["runtime_path"], tables["textures"])
                elif cls == "Font":
                    self.assertIn(ref["runtime_path"], tables["fonts"])
                elif cls == "SoundWave":
                    self.assertIn(ref["runtime_path"], tables["sounds"])
                elif cls == "FileMediaSource":
                    self.assertIn(ref["runtime_path"], tables["videos"])
                elif cls == "WidgetBlueprintGeneratedClass":
                    self.assertIn(ref["runtime_path"], tables["widgets"])
                    asset_name = tables["widgets"][ref["runtime_path"]]["asset_name"]
                    self.assertIn(asset_name, b["packages"])
                else:
                    self.fail(f"unexpected resolved class {cls}")
            elif status == "external_dataset":
                rel = ref["dataset_path"]
                self.assertTrue(rel.startswith("analysis/gameplay/extracted/"), rel)
                self.assertTrue((REPO_ROOT / rel).is_file(), rel)
                doc = _load(REPO_ROOT / rel)
                self.assertEqual(ref["dataset_sha256"], _sha256_bytes(cul.dump_json_bytes(doc)))
                spec = cul.EXTERNAL_DATASETS[ref["name"]]
                self.assertEqual(spec[2], rel)
                self.assertEqual(spec[0], ref["class"])
                self.assertIn(ref["name"], tables["external_datasets"])
            elif ref["reason_code"] == "navigation_rules_not_serialized":
                self.assertEqual(ref["class"], "WidgetNavigation")
            elif ref["reason_code"] == "paper_sprite_not_converted":
                related = ref["related_texture_runtime_path"]
                self.assertIn(related, tables["textures"])
                self.assertEqual(tables["textures"][related]["role"], "paper_sprite_texture")
            elif ref["reason_code"] == "texture_array_not_converted":
                self.assertEqual(ref["layer_count"], len(ref["layer_texture_paths"]))
                self.assertEqual(ref["layer_count"], 4 if ref["name"] == "T2DArray_Choise_Wait" else 7)
                for p in ref["layer_texture_paths"]:
                    self.assertEqual(tables["textures"][p]["role"], "texture_array_layer")
            elif ref["reason_code"] == "engine_script_enum":
                self.assertEqual(ref["ue_path"], "/Script/UMG.ESlateVisibility")

        # All refs in the report are unique by (declared_class, ue_path).
        keys = {(ref["declared_class"], ref["ue_path"]) for ref in r["refs"]}
        self.assertEqual(len(keys), len(r["refs"]))
        self.assertEqual(sum(ref["asset_ref_entries"] for ref in r["refs"]), 381)
        self.assertEqual(sum(ref["occurrences"] for ref in r["refs"]), 583)
        self.assertEqual(r["related_runtime_assets"]["texture_array_layer_paths"], sorted(
            p for p, e in tables["textures"].items() if e["role"] == "texture_array_layer"
        ))
        self.assertEqual(len(r["related_runtime_assets"]["paper_sprite_texture_paths"]), 1)

    def test_nested_normalized_refs_are_also_resolved_or_explained(self):
        b = _Fixture.get_bundle()
        tables = b["assets"]
        status_counts: dict[str, int] = {}
        for asset_name, pkg in b["packages"].items():
            for w in pkg["widgets"]:
                containers = [w["properties"], w.get("font"), w.get("render_transform"), w.get("render_transform_pivot")]
                for container in containers:
                    for _path, ref in _all_refs(container):
                        status = ref["status"]
                        status_counts[status] = status_counts.get(status, 0) + 1
                        self.assertIn(status, RESOLVED_STATUSES + EXPLAINED_STATUSES, ref.get("ue_path"))
                        if status in EXPLAINED_STATUSES:
                            self.assertTrue(ref.get("reason_code"), ref)
                        if status == "resolved" and ref["class"] == "Font":
                            self.assertIn(ref["runtime_path"], tables["fonts"])
                            self.assertIn(ref["kind"], ("import", "object_ref", "soft_object"))
                        if status == "resolved" and ref["class"] == "Texture2D":
                            self.assertIn(ref["runtime_path"], tables["textures"])
                        if status == "runtime_owned":
                            self.assertEqual(ref["class"], "WidgetNavigation")
                            self.assertEqual(ref["reason_code"], "navigation_rules_not_serialized")
                            self.assertIn("export_index", ref)
        self.assertEqual(sum(status_counts.values()) > 400, True)
        for status in status_counts:
            self.assertIn(status, RESOLVED_STATUSES + EXPLAINED_STATUSES)

    def test_runtime_asset_tables(self):
        b = _Fixture.get_bundle()
        a = b["assets"]
        counts = b["summary"]["runtime_assets"]
        self.assertEqual(counts, {
            "textures_total": 93,
            "textures_direct": 81,
            "texture_array_layers": 11,
            "paper_sprite_textures": 1,
            "fonts_total": 5,
            "font_faces_total": 17,
            "sounds_total": 10,
            "videos_total": 4,
            "widgets_total": 23,
            "external_datasets_total": 9,
        })
        self.assertEqual(len(a["textures"]), 93)
        self.assertEqual(len(a["fonts"]), 5)
        self.assertEqual(len(a["sounds"]), 10)
        self.assertEqual(len(a["videos"]), 4)
        self.assertEqual(len(a["widgets"]), 23)
        self.assertEqual(len(a["external_datasets"]), 9)
        for table_name, table in a.items():
            for key, entry in table.items():
                if table_name != "external_datasets":
                    self.assertEqual(key, entry["runtime_path"], table_name)
                    cul.validate_idpath(key)
                    self.assertTrue(key.startswith({
                        "textures": "textures/ui/",
                        "fonts": "fonts/",
                        "sounds": "audio/se/",
                        "videos": "video/",
                        "widgets": "ui/widgets/",
                    }[table_name]), key)
        for path, tex in a["textures"].items():
            self.assertIn(tex["role"], ("direct", "texture_array_layer", "paper_sprite_texture"))
            self.assertEqual(tex["class"], "Texture2D")
            self.assertTrue(tex["sha256"])
            self.assertGreater(tex["width"], 0)
            self.assertGreater(tex["height"], 0)
            self.assertGreater(tex["converted_bytes"], 0)
            self.assertTrue(tex["source_converted_filename"].lower().endswith(".png"))
        # Fonts: composites are stacks, wrappers are faces; every face path is unique and valid.
        kinds = sorted(e["kind"] for e in a["fonts"].values())
        self.assertEqual(kinds, ["composite_stack", "composite_stack", "face_wrapper", "face_wrapper", "face_wrapper"])
        face_paths = set()
        for path, font in a["fonts"].items():
            self.assertEqual(font["face_count"], len(font["faces"]))
            for face in font["faces"]:
                face_paths.add(face["runtime_path"])
                self.assertEqual(face["runtime_path"], f"fonts/faces/{cul.snake_name(face['stem'])}")
                self.assertGreater(face["font_bytes"], 0)
                self.assertTrue(face["sha256"]["font_data"])
                self.assertTrue(face["font_file_path"].startswith("converted/"))
            if font["kind"] == "composite_stack":
                self.assertEqual(path, f"fonts/stacks/{cul.snake_name(font['stack_name'])}")
                self.assertGreaterEqual(font["face_count"], 2)
            else:
                self.assertEqual(font["face_count"], 1)
                self.assertEqual(path, font["faces"][0]["runtime_path"])
        self.assertEqual(len(face_paths), 17)
        composites = _load(REPO_ROOT / "analysis" / "fonts" / "font_inventory.json")["composite_fonts"]
        for stack_name, runtime_path in (("Font_Main", "fonts/stacks/font_main"), ("Font_Heading", "fonts/stacks/font_heading")):
            comp = next(v for v in composites.values() if v.get("composite_name") == stack_name)
            expected_stems = comp["referenced_font_tokens"]
            font = a["fonts"][runtime_path]
            self.assertEqual(font["stack_name"], stack_name)
            self.assertEqual(font["kind"], "composite_stack")
            self.assertEqual([f["stem"] for f in font["faces"]], expected_stems)
            self.assertEqual(font["face_count"], len(expected_stems))
        self.assertEqual(len(a["fonts"]["fonts/stacks/font_main"]["faces"]), 10)
        self.assertEqual(len(a["fonts"]["fonts/stacks/font_heading"]["faces"]), 6)
        for path, snd in a["sounds"].items():
            expected = "audio/se/" + cul.slug_segment(snd["name"])
            self.assertEqual(path, expected)
            self.assertEqual(snd["class"], "SoundWave")
            self.assertTrue(snd["extracted_wav_path"].startswith("SE/"))
            self.assertGreater(snd["extracted_wav_bytes"], 0)
            self.assertGreater(snd["duration_s"], 0)
        for path, vid in a["videos"].items():
            self.assertEqual(path, "video/" + cul.slug_path(vid["movie_rel"]))
            self.assertEqual(vid["sha256"], next(
                m["sha256"] for m in _load(REPO_ROOT / "analysis" / "audio" / "audio_inventory.json")["media"]["movies"]
                if m["rel_path"] == vid["movie_rel"]
            ))
            self.assertGreater(vid["size_bytes"], 0)
        # Widget class table covers every resolved widget reference and points at bundle packages.
        widget_refs = {r["runtime_path"] for r in _Fixture.get_report()["refs"]
                       if r["status"] == "resolved" and r["class"] == "WidgetBlueprintGeneratedClass"}
        self.assertEqual(widget_refs, set(a["widgets"]))
        self.assertEqual(len(widget_refs), 23)
        for path, w in a["widgets"].items():
            self.assertEqual(path, cul.compute_widget_runtime_path(w["asset_name"]))
            self.assertEqual(w["asset_name"], b["packages"][w["asset_name"]]["asset_name"])
            self.assertEqual(w["screens"], b["packages"][w["asset_name"]]["screens"]["groups"])

    # ------------------------------------------------------------------
    # Navigation and focus metadata
    # ------------------------------------------------------------------

    def test_navigation_and_focus_metadata(self):
        b = _Fixture.get_bundle()
        s = b["summary"]
        self.assertEqual(s["navigation_widgets"], 14)
        self.assertEqual(s["ui_nav_packages"], 34)
        self.assertEqual(s["ui_nav_widgets"], 145)
        self.assertEqual(s["explicit_focusable_widgets"], 10)
        self.assertEqual(s["explicit_focusable_false"], 10)
        self.assertEqual(s["inferred_focusable_widgets"], 153)
        self.assertEqual(s["focusable_widgets"], 153)
        nav_seen = 0
        explicit_seen = 0
        for asset_name, pkg in b["packages"].items():
            for w in pkg["widgets"]:
                nav = w.get("navigation")
                if nav is not None:
                    nav_seen += 1
                    self.assertTrue(nav["present"])
                    self.assertFalse(nav["rules_extracted"])
                    self.assertEqual(nav["class"], "WidgetNavigation")
                    self.assertEqual(nav["widget_navigation"], nav["widget_navigation"])
                    prop_nav = w["properties"]["Navigation"]
                    self.assertEqual(prop_nav["status"], "runtime_owned")
                    self.assertEqual(prop_nav["reason_code"], "navigation_rules_not_serialized")
                    self.assertEqual(prop_nav["kind"], "export")
                    self.assertEqual(prop_nav["name"], nav["widget_navigation"])
                    self.assertEqual(prop_nav["export_index"], nav["export_index"])
                    self.assertIsNotNone(nav["export_index"])
                focus = w.get("focus")
                self.assertIsNotNone(focus, f"{asset_name}:{w['path']} missing focus metadata")
                self.assertIn(focus["source"], ("explicit", "inferred_class", "class_default"))
                if "IsFocusable" in w["properties"]:
                    explicit_seen += 1
                    self.assertEqual(focus["source"], "explicit")
                    self.assertEqual(focus["focusable"], bool(w["properties"]["IsFocusable"]))
                    self.assertFalse(focus["focusable"])
                else:
                    self.assertNotEqual(focus["source"], "explicit")
                    native = any(h in cul.FOCUSABLE_NATIVE for h in w["class_hierarchy"])
                    self.assertEqual(focus["focusable"], focus["ui_nav"] or native)
                self.assertEqual(focus["ui_nav"], any(h.startswith("UINav") for h in w["class_hierarchy"]))
                if focus["focusable"] and not focus["ui_nav"]:
                    self.assertIn("Button", w["class_hierarchy"])
            nav_count = sum(1 for w in pkg["widgets"] if "navigation" in w)
            ui_nav_count = sum(1 for w in pkg["widgets"] if (w.get("focus") or {}).get("ui_nav"))
            self.assertEqual(pkg["counts"]["navigation_widgets"], nav_count)
            self.assertEqual(pkg["counts"]["ui_nav_widgets"], ui_nav_count)
        self.assertEqual(nav_seen, 14)
        self.assertEqual(explicit_seen, 10)
        explicit_refs = sorted(
            f"{asset_name}:{w['path']}"
            for asset_name, pkg in b["packages"].items()
            for w in pkg["widgets"]
            if (w.get("focus") or {}).get("source") == "explicit"
        )
        expected_explicit = sorted(
            f"{asset_name}:{w['path']}"
            for asset_name, doc in _Fixture.get_raw_layouts().items()
            for w in doc["widgets"]
            if "IsFocusable" in (w.get("properties") or {})
        )
        self.assertEqual(explicit_refs, expected_explicit)
        self.assertEqual(len(explicit_refs), 10)
        self.assertEqual(
            sorted({ref.split(":", 1)[0] for ref in explicit_refs}),
            ["WB_Common_SkipButton", "WB_Common_TrickCancelButton", "WB_Credits",
             "WB_GameMenu_OpenButton", "WB_Guide_Button", "WB_Setting_VolumeRow"],
        )
        # Widgets that are not explicit and not focusable still carry focus metadata.
        default_sources = sum(
            1 for p in b["packages"].values() for w in p["widgets"]
            if w["focus"]["source"] == "class_default" and not w["focus"]["focusable"] and not w["focus"]["ui_nav"]
        )
        self.assertEqual(default_sources, 1028 - 153 - 10)

    # ------------------------------------------------------------------
    # Screens and level map
    # ------------------------------------------------------------------

    def test_screen_map_matches_source(self):
        b = _Fixture.get_bundle()
        screens_doc = _Fixture.get_screens_doc()
        order = screens_doc["screen_order"]
        self.assertEqual([s["id"] for s in b["screens"]], order)
        self.assertEqual([s["order"] for s in b["screens"]], list(range(len(order))))
        raw_by_id = {s["id"]: s for s in screens_doc["screens"]}
        for s in b["screens"]:
            raw = raw_by_id.get(s["id"], {})
            self.assertEqual(s["primary_packages"], [p["asset_name"] for p in raw.get("primary_packages", [])])
            self.assertEqual(s["secondary_packages"], [p["asset_name"] for p in raw.get("secondary_packages", [])])
            self.assertEqual(s["packages"], s["primary_packages"] + s["secondary_packages"])
            self.assertEqual(s["package_count"], len(s["packages"]))
            self.assertEqual(s["empty"], s["id"] == "misc")
            for an in s["packages"]:
                pkg = b["packages"][an]
                self.assertIn(s["id"], pkg["screens"]["groups"])
                if an in s["primary_packages"]:
                    self.assertEqual(pkg["screens"]["primary"], s["id"])
                    self.assertEqual(s["id"], _Fixture.get_index()["packages"][[p["asset_name"] for p in _Fixture.get_index()["packages"]].index(an)]["screen_primary"])
                else:
                    self.assertIn(s["id"], pkg["screens"]["secondary"])
        self.assertEqual([s["id"] for s in b["screens"] if s["empty"]], ["misc"])
        self.assertEqual(b["summary"]["screens_with_packages"], 16)

    def test_level_map(self):
        b = _Fixture.get_bundle()
        gl = _Fixture.get_game_levels()
        self.assertEqual([l["name"] for l in b["levels"]], [a["name"] for a in gl["assets"]])
        self.assertEqual([l["level_index"] for l in b["levels"]], [1, 2, 3, 4, 5])
        self.assertEqual([l["level_index_source"] for l in b["levels"]],
                         ["inferred_from_asset_name", "explicit", "explicit", "explicit", "explicit"])
        self.assertEqual([l["round_count"] for l in b["levels"]], [3, 3, 3, 3, 99])
        screen_ids = {s["id"] for s in b["screens"]}
        groups = b["level_ui_screen_groups"]
        self.assertEqual(sorted(groups), ["gameplay", "shell"])
        for g in groups.values():
            self.assertTrue(set(g["screens"]) <= screen_ids)
            self.assertIn("inferred", g["basis"])
        for lvl, raw in zip(b["levels"], gl["assets"]):
            self.assertEqual(lvl["class"], raw["className"])
            self.assertEqual(lvl["round_count"], len(raw["properties"].get("Rounds") or []))
            self.assertEqual(lvl["ui_screen_groups"], ["gameplay", "shell"])
            self.assertEqual(lvl["ui_screen_groups_basis"], "inferred_no_serialized_level_screen_links")
            self.assertEqual(lvl["fam_skill_item_count"], len(raw["properties"].get("FamSkillItems") or []))
            self.assertEqual(len(lvl["fam_skill_items"]), lvl["fam_skill_item_count"])
            self.assertEqual(lvl["search_bgm"], (raw["properties"].get("SearchBGM") or {}).get("asset"))
            self.assertEqual(lvl["reroll_cost_base"], raw["properties"].get("RerollCostBase"))
            self.assertEqual(lvl["advance_condition"]["enabled"], (raw["properties"].get("AdvanceCondition") or {}).get("bEnabled"))
        self.assertEqual(b["levels"][2]["advance_condition"]["require_script_approval"], True)
        self.assertEqual(b["levels"][2]["advance_condition"]["required_level_win_count"], 3)
        self.assertEqual(b["levels"][3]["search_fam_texture"],
                         "/Game/Bacchus/Art/Character/Fam/Texture/T_FAM_STAND/T_FAM_STAND2_I_TYPEA")

    # ------------------------------------------------------------------
    # Animations and dynamic bindings
    # ------------------------------------------------------------------

    def test_animations_are_preserved(self):
        b = _Fixture.get_bundle()
        raw = _Fixture.get_raw_layouts()
        s = b["summary"]
        self.assertEqual(s["animations"], 77)
        self.assertEqual(s["animation_packages"], 33)
        self.assertEqual(s["animation_tracks"], 183)
        self.assertEqual(s["animation_sections"], 183)
        self.assertEqual(s["animation_keys"], 829)
        self.assertEqual(s["animation_bindings"], 139)
        self.assertEqual(s["animation_possessables"], 139)
        self.assertEqual(s["dynamic_binding_packages"], 9)
        self.assertEqual(s["dynamic_binding_entries"], 31)
        total_tracks = total_sections = total_keys = total_bindings = is_root = 0
        for asset_name, pkg in b["packages"].items():
            src_anims = raw[asset_name]["animations"]
            self.assertEqual(len(pkg["animations"]), len(src_anims), asset_name)
            for anim, src in zip(pkg["animations"], src_anims):
                self.assertEqual(anim["name"], src["name"])
                self.assertEqual(anim["name"] in pkg["animation_names"], True)
                self.assertEqual([p["guid"] for p in anim["possessables"]], [p["guid"] for p in src["possessables"]])
                self.assertEqual(len(anim["animation_bindings"]), len(src["animation_bindings"]))
                for ab in anim["animation_bindings"]:
                    self.assertEqual(set(ab), {"widget", "slot_widget", "guid", "is_root_widget", "dynamic_binding"})
                    self.assertIsNone(ab["slot_widget"])
                    if ab["is_root_widget"]:
                        is_root += 1
                    total_bindings += 1
                for binding, src_binding in zip(anim["bindings"], src["bindings"]):
                    self.assertEqual(binding["object_guid"], src_binding["object_guid"])
                    self.assertEqual(binding["track_count"], len(src_binding["tracks"]))
                    for track, src_track in zip(binding["tracks"], src_binding["tracks"]):
                        total_tracks += 1
                        pb = src_track["property_binding"]
                        self.assertEqual(track["property"]["name"], pb["property_name"])
                        self.assertEqual(track["property"]["path"], pb["property_path"])
                        self.assertEqual(track["section_count"], len(src_track["sections"]))
                        for section, src_sec in zip(track["sections"], src_track["sections"]):
                            total_sections += 1
                            self.assertEqual(section["range"], src_sec.get("range"))
                            self.assertEqual(set(section["easing"]), set(src_sec["easing"]))
                            for name, ease in section["easing"].items():
                                self.assertEqual(set(ease), {"name", "class"})
                                self.assertEqual(ease["name"], src_sec["easing"][name]["name"])
                            for ch_name, chans in section["channels"].items():
                                src_chans = src_sec["channels"][ch_name]
                                self.assertEqual(len(chans), len(src_chans))
                                for ch, src_ch in zip(chans, src_chans):
                                    self.assertEqual(ch["keys"], src_ch["keys"])
                                    total_keys += len(ch["keys"])
        self.assertEqual(total_tracks, 183)
        self.assertEqual(total_sections, 183)
        self.assertEqual(total_keys, 829)
        self.assertEqual(total_bindings, 139)
        self.assertEqual(is_root, 14)
        null_ranges = sum(
            1 for p in b["packages"].values() for a in p["animations"]
            for bd in a["bindings"] for t in bd["tracks"] for sec in t["sections"] if sec["range"] is None
        )
        self.assertEqual(null_ranges, 5)
        # dynamic_bindings only carry real entries (9 packages, 31 delegate bindings).
        for asset_name, pkg in b["packages"].items():
            entries = sum(len(d["bindings"]) for d in pkg["dynamic_bindings"])
            self.assertEqual(pkg["counts"]["dynamic_bindings"], entries)
            for db in pkg["dynamic_bindings"]:
                self.assertEqual(db["class"], "ComponentDelegateBinding")
                for bnd in db["bindings"]:
                    self.assertIn("array_property", bnd)
                    self.assertIsNotNone(bnd.get("function"))
        self.assertEqual(sum(len(d["bindings"]) for p in b["packages"].values() for d in p["dynamic_bindings"]), 31)

    # ------------------------------------------------------------------
    # Fragment validation via build_manifest.py
    # ------------------------------------------------------------------

    def test_fragment_validates_with_build_manifest(self):
        b = _Fixture.get_bundle()
        frag = _Fixture.get_fragment()
        bundle_bytes = BUNDLE_PATH.read_bytes()
        self.assertEqual(frag["schema"], "dg.asset-fragment/1")
        self.assertEqual(frag["producer"], "x07-ui-layouts/1.0")
        self.assertEqual(frag["source_root"], ".")
        self.assertEqual(len(frag["entries"]), 1)
        entry = frag["entries"][0]
        self.assertEqual(entry["path"], "data/ui/layouts")
        self.assertEqual(entry["type"], "data")
        self.assertEqual(entry["format"], "json")
        self.assertEqual(entry["residency"], "preload")
        self.assertEqual(entry["priority"], 32)
        self.assertEqual(entry["codec"], "auto")
        self.assertEqual(entry["meta"], {
            "dataset": "ui_layouts",
            "encoding": "utf-8",
            "schema": "dgps4.ui_runtime_bundle/1",
        })
        self.assertEqual(entry["raw_size"], len(bundle_bytes))
        self.assertEqual(entry["sha256"], _sha256_bytes(bundle_bytes))
        self.assertEqual((FRAGMENT_PATH.parent / entry["source"]).resolve(), BUNDLE_PATH.resolve())
        self.assertNotIn("generated_utc", FRAGMENT_PATH.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as tmp:
            manifest_path = Path(tmp) / "manifest.json"
            proc = subprocess.run(
                [
                    sys.executable, str(BUILD_MANIFEST),
                    "--fragment", str(FRAGMENT_PATH),
                    "--out", str(manifest_path),
                    "--verify", "--json",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout[-2000:])
            out = json.loads(proc.stdout)
            self.assertTrue(out["verified"], out)
            self.assertEqual(out["schema"], "dg.asset-manifest/1")
            self.assertEqual(out["fragment_entries"], 1)
            self.assertEqual(out["entries"], 1)
            self.assertEqual(out["duplicates_removed"], 0)
            self.assertEqual(out["loose_entries"], 0)
            self.assertEqual(len(out["packs"]), 1)
            self.assertEqual(out["packs"][0]["id"], "data")
            self.assertEqual(out["packs"][0]["kind"], "data")
            manifest = _load(manifest_path)
            m_entry = manifest["entries"][0]
            self.assertEqual(m_entry["path"], "data/ui/layouts")
            self.assertEqual(m_entry["type"], "data")
            self.assertEqual(m_entry["format"], "json")
            self.assertEqual(m_entry["residency"], "preload")
            self.assertEqual(m_entry["priority"], 32)
            self.assertEqual(m_entry["raw_size"], len(bundle_bytes))
            self.assertEqual(m_entry["sha256"], _sha256_bytes(bundle_bytes))
            self.assertEqual(m_entry["meta"]["dataset"], "ui_layouts")
            self.assertEqual(m_entry["meta"]["schema"], "dgps4.ui_runtime_bundle/1")
            self.assertEqual(b["schema"], "dgps4.ui_runtime_bundle/1")

    # ------------------------------------------------------------------
    # Schema / convention sanity
    # ------------------------------------------------------------------

    def test_schema_and_conventions_document_limitations(self):
        b = _Fixture.get_bundle()
        self.assertEqual(b["conventions"]["reference_statuses"].keys(), {
            "resolved", "external_dataset", "not_converted", "runtime_owned", "engine_internal", "missing/unresolved",
        })
        self.assertEqual(b["conventions"]["idpath"].startswith("Every runtime_path obeys"), True)
        self.assertIn("forward_compatibility", b["conventions"])
        notes = " ".join(b["provenance"]["notes"])
        for token in ("WidgetNavigation", "game_levels.json", "WB_OverkillBonus", "no timestamps"):
            self.assertIn(token, notes)
        for s in b["screens"]:
            self.assertEqual(s["totals"]["widgets"], sum(b["packages"][an]["counts"]["widgets"] for an in s["packages"]))
            self.assertEqual(s["totals"]["texts"], sum(b["packages"][an]["counts"]["texts"] for an in s["packages"]))
            self.assertEqual(s["totals"]["animations"], sum(b["packages"][an]["counts"]["animations"] for an in s["packages"]))
        # Every package runtime path is unique and valid, and widget refs resolve into the package map.
        rpaths = [p["runtime_path"] for p in b["packages"].values()]
        self.assertEqual(len(set(rpaths)), 101)
        for rp in rpaths:
            cul.validate_idpath(rp)
        for rp, w in b["assets"]["widgets"].items():
            self.assertEqual(b["packages"][w["asset_name"]]["runtime_path"], rp)


if __name__ == "__main__":
    unittest.main(verbosity=2)
