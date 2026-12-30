#!/usr/bin/env python3
"""Offline unit tests for the p57 3D content inventory builder/validator/doc.

Run from the repository root:

  python tests/assets/test_build_scene3d_inventory.py -v

These tests do not need the original game files or the derived models cache:
they import the builder module directly, exercise its deterministic output
compaction, validate the committed ``analysis/models/scene3d_inventory.json``
against the committed cross-check inputs (with the models cache deliberately
pointed at a missing path so no machine-specific cache is required), and check
that the generated Markdown document is byte-identical to the committed one.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_RENDERING = REPO_ROOT / "tools" / "rendering"
if str(TOOLS_RENDERING) not in sys.path:
    sys.path.insert(0, str(TOOLS_RENDERING))

import build_scene3d_inventory as bsi  # noqa: E402

INVENTORY_PATH = REPO_ROOT / "analysis" / "models" / "scene3d_inventory.json"
DOC_PATH = REPO_ROOT / "docs" / "rendering" / "scene3d_inventory.md"
DOC_GENERATOR = TOOLS_RENDERING / "build_scene3d_inventory_doc.py"
MISSING_CACHE = REPO_ROOT / "tests" / "_no_such_models_cache_"
MISSING_P79 = REPO_ROOT / "tests" / "_no_such_material_gnm_map.json"
MISSING_RAW = REPO_ROOT / "tests" / "_no_such_render_dump.jsonl"


def load_doc_generator():
    spec = importlib.util.spec_from_file_location("build_scene3d_inventory_doc", DOC_GENERATOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CompactionTests(unittest.TestCase):
    def test_shrink_drops_null_and_empty_mapping_entries(self):
        src = {
            "keep": 1,
            "null_value": None,
            "empty_list": [],
            "empty_dict": {},
            "nested": {"a": None, "b": [], "c": {}, "d": "x"},
            "list_keeps_positions": [None, {"x": None, "y": 2.5}, [], {}],
        }
        out = bsi.shrink_for_output(src)
        self.assertEqual(
            out,
            {
                "keep": 1,
                "nested": {"d": "x"},
                "list_keeps_positions": [None, {"y": 2.5}, [], {}],
            },
        )
        self.assertEqual(list(out["list_keeps_positions"]), [None, {"y": 2.5}, [], {}])

    def test_shrink_turns_integral_floats_into_ints(self):
        out = bsi.shrink_for_output({"zero": 0.0, "one": 1.0, "neg": -3.0, "frac": 2.25, "big": 1.5e20})
        self.assertIs(type(out["zero"]), int)
        self.assertEqual(out["zero"], 0)
        self.assertIs(type(out["one"]), int)
        self.assertEqual(out["one"], 1)
        self.assertEqual(out["neg"], -3)
        self.assertIs(type(out["neg"]), int)
        self.assertEqual(out["frac"], 2.25)
        self.assertIs(type(out["frac"]), float)
        # Very large floats are left untouched to avoid precision surprises.
        self.assertIs(type(out["big"]), float)

    def test_dump_compact_is_sorted_and_compact(self):
        text = bsi.dump_compact({"b": 1.0, "a": {"z": None, "y": [2.0, 1.5]}})
        self.assertEqual(text, '{"a":{"y":[2,1.5]},"b":1}')


class HelperTests(unittest.TestCase):
    def test_sorted_counts(self):
        self.assertEqual(bsi.sorted_counts(["b", "a", "b"]), {"a": 1, "b": 2})

    def test_parse_ref_class_and_inner(self):
        self.assertEqual(bsi.parse_ref("StaticMesh'/Game/Bacchus/SM_Glass.SM_Glass'"), ("StaticMesh", "/Game/Bacchus/SM_Glass.SM_Glass"))
        self.assertEqual(bsi.parse_ref("Boot_C_2"), (None, "Boot_C_2"))
        self.assertEqual(bsi.parse_ref(None), (None, None))
        self.assertEqual(bsi.parse_ref(123), (None, None))


class CommittedInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))

    def test_inventory_file_is_under_repo_audit_limit(self):
        size = INVENTORY_PATH.stat().st_size
        self.assertLess(size, 5 * 1024 * 1024, f"inventory {size} bytes exceeds the 5 MiB repo audit limit")

    def test_schema_and_top_level_sections(self):
        d = self.data
        self.assertEqual(d["schema"], "dgps4.scene3d_inventory.v1")
        self.assertEqual(d["generator"], "tools/rendering/build_scene3d_inventory.py")
        for key in ("summary", "provenance", "gaps", "skeletons_animations", "materials", "meshes",
                    "flipbooks", "sprites", "textures", "movies", "cutins", "cameras", "scene"):
            self.assertIn(key, d)

    def test_validator_passes_without_models_cache(self):
        errors, warnings, stats = bsi.validate_inventory(
            self.data,
            out_path=INVENTORY_PATH,
            raw_dump=MISSING_RAW,
            models_cache=MISSING_CACHE,
            p79_map=MISSING_P79,
            repo_root=REPO_ROOT,
        )
        self.assertEqual(errors, [])
        self.assertTrue(any("models cache not present" in w for w in warnings), warnings)
        self.assertEqual(stats["meshes"], 89)
        self.assertEqual(stats["materials"], 305)
        self.assertEqual(stats["flipbooks"], 74)
        self.assertEqual(stats["sprites"], 527)
        self.assertEqual(stats["movies"], 85)
        self.assertEqual(stats["maps"], 22)
        self.assertEqual(stats["actors"], 514)
        self.assertEqual(stats["components"], 836)
        self.assertEqual(stats["gaps"], 16)
        self.assertIsNone(stats.get("payload_files_reverified"))

    def test_validator_catches_injected_corruption(self):
        bad = copy.deepcopy(self.data)
        bad["summary"]["counts"]["meshes"] = 88
        errors, _, _ = bsi.validate_inventory(bad, repo_root=REPO_ROOT, models_cache=MISSING_CACHE,
                                              raw_dump=MISSING_RAW, p79_map=MISSING_P79)
        self.assertTrue(any("mesh count" in e or "meshes" in e for e in errors), errors)

        bad2 = copy.deepcopy(self.data)
        bad2["gaps"][0]["detail"] = ""
        errors2, _, _ = bsi.validate_inventory(bad2, repo_root=REPO_ROOT, models_cache=MISSING_CACHE,
                                               raw_dump=MISSING_RAW, p79_map=MISSING_P79)
        self.assertTrue(any("gap missing detail" in e for e in errors2), errors2)

    def test_skeletal_audit_export_index_is_consistent(self):
        audit = self.data["skeletons_animations"]
        self.assertEqual(audit["export_index_format"], ["package", "name", "origin"])
        counts = audit["class_counts"]
        for cls, rows in audit["export_index"].items():
            self.assertIn(cls, counts)
            for row in rows:
                self.assertEqual(len(row), 3, (cls, row))
                self.assertIn(row[2], ("g", "e"), (cls, row))
            game = sum(1 for r in rows if r[2] == "g")
            engine = sum(1 for r in rows if r[2] == "e")
            self.assertEqual(counts[cls]["game_exports"], game, cls)
            self.assertEqual(counts[cls]["engine_exports"], engine, cls)
        for cls in ("SkeletalMesh", "Skeleton", "AnimSequence", "AnimMontage", "AnimBlueprint", "PhysicsAsset"):
            self.assertEqual(counts[cls]["game_exports"], 0, cls)
        self.assertEqual(audit["summary"]["glb_skins_total"], 0)
        self.assertEqual(audit["summary"]["glb_animations_total"], 0)
        self.assertFalse(audit["summary"]["glb_has_joints_or_weights_attribute"])

    def test_gaps_and_chobi_test_placeholder_are_explicit(self):
        gaps = self.data["gaps"]
        self.assertGreaterEqual(len(gaps), 10)
        self.assertEqual(len({g["id"] for g in gaps}), len(gaps))
        for g in gaps:
            for field in ("id", "area", "classification", "detail", "next_probe", "evidence"):
                self.assertTrue(g.get(field) is not None, (g.get("id"), field))
        by_id = {g["id"]: g for g in gaps}
        gap = by_id["chobi_asset_table_test_placeholder_unresolved"]
        self.assertEqual(gap["classification"], "confirmed_gap")
        chobi = self.data["cutins"]["chobi_asset_table"]["entries"]
        unresolved = [e for e in chobi if not (e.get("target") or {}).get("resolved")]
        self.assertEqual(len(chobi), 9)
        self.assertEqual(len(unresolved), 1)
        self.assertEqual(unresolved[0]["key"], "Bacchus.Chobi.Asset.Image.Test")
        self.assertEqual(unresolved[0]["asset_path"], "/Game/Bacchus/Art/Comic/Test/T_Comic_Test_00")

    def test_scene_summary_matches_per_map_totals(self):
        scene = self.data["scene"]
        maps = scene["items"]
        ss = scene["summary"]
        self.assertEqual(len(maps), 22)
        self.assertEqual(sum(m["summary"]["actors"] for m in maps), ss["actors_total"])
        self.assertEqual(sum(m["summary"]["components"] for m in maps), ss["components_total"])
        for m in maps:
            comps = sum(len(a.get("components") or []) for a in m.get("actors") or [])
            self.assertEqual(comps, m["summary"]["components"], m["name"])

    def test_doc_matches_generator_output(self):
        doc_mod = load_doc_generator()
        generated = doc_mod.generate(self.data).encode("utf-8")
        committed = DOC_PATH.read_bytes()
        self.assertEqual(generated, committed)
        text = committed.decode("utf-8")
        for heading in ("## 1. Overview", "## 3. Meshes", "## 4. Materials", "## 6. Flipbooks",
                        "## 9. Cut-ins", "## 11. Scene composition", "## 12. Gaps, caveats and blockers"):
            self.assertIn(heading, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
