#!/usr/bin/env python3
"""Integrity, coverage, schema and determinism tests for task p10 deliverables.

Run from the repository root:

  python tests/ui/test_recovered_ui_flow.py -v
  python -m unittest discover -s tests/ui -p "test_recovered_ui_flow.py" -v

Reads only committed repository files (analysis/ui/**, tests/ui/goldens/**,
schemas/ui/**, tools/ui/**). No original game files are needed.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
GEN = REPO_ROOT / "tools" / "ui" / "build_recovered_ui_flow.py"
VALIDATOR = REPO_ROOT / "tools" / "ui" / "validate_recovered_ui_flow.py"
FLOW = REPO_ROOT / "analysis" / "ui" / "recovered_ui_flow.json"
WMAP = REPO_ROOT / "analysis" / "ui" / "widget_assets_map.json"
GOLDEN = REPO_ROOT / "tests" / "ui" / "goldens" / "screen_trees.json"
R13 = REPO_ROOT / "analysis" / "ui" / "inputs" / "r13_registry.json"

EXPECTED_OUTPUTS = {
    "analysis/ui/recovered_ui_flow.json": (1039056, "ad9441479075dc23849226b34ac0243b330202e4ef3e2f700c16e2178e094e5b"),
    "analysis/ui/widget_assets_map.json": (4559658, "d0b11c2dcbc0d80ba806dc42497c4e0788941398add32701143ae5b4674a155c"),
    "tests/ui/goldens/screen_trees.json": (731634, "abe9336b317e97569414d53ea2c69a02d5866482def18fab60698408ab689dd9"),
}

_cache = {}


def _load(path: Path):
    key = str(path)
    if key not in _cache:
        with path.open("r", encoding="utf-8") as fh:
            _cache[key] = json.load(fh)
    return _cache[key]


def _flow():
    return _load(FLOW)


def _map():
    return _load(WMAP)


def _golden():
    return _load(GOLDEN)


class GeneratorAndValidatorTests(unittest.TestCase):
    def test_generator_check_is_byte_identical(self):
        proc = subprocess.run(
            [sys.executable, str(GEN), "--check"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for rel, (size, digest) in EXPECTED_OUTPUTS.items():
            self.assertIn(f"OK {rel} bytes={size} sha256={digest}", proc.stdout)

    def test_validator_passes(self):
        proc = subprocess.run(
            [sys.executable, str(VALIDATOR)],
            cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("0 error(s)", proc.stdout)
        self.assertIn("OK p10 validated", proc.stdout)

    def test_output_hashes_and_canonical_bytes(self):
        for rel, (size, digest) in EXPECTED_OUTPUTS.items():
            raw = (REPO_ROOT / rel).read_bytes()
            self.assertEqual(len(raw), size, rel)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), digest, rel)
            text = raw.decode("utf-8")
            self.assertNotIn("\r", text)
            self.assertTrue(text.endswith("\n") and not text.endswith("\n\n"))
            doc = json.loads(text)
            self.assertEqual(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n", text)
            for marker in ("C:\\", "C:/", "dgps4-a", "dgps4-cache", "\\Users\\"):
                self.assertNotIn(marker, text, f"{rel} contains {marker}")

    def test_schema_files_parse_and_declare_ids(self):
        expected = {
            "schemas/ui/recovered_ui_flow.schema.json": "dgps4.recovered_ui_flow/1",
            "schemas/ui/widget_assets_map.schema.json": "dgps4.widget_assets_map/1",
            "schemas/ui/screen_tree_golden.schema.json": "dgps4.screen_tree_golden/1",
        }
        for rel, doc_id in expected.items():
            schema = _load(REPO_ROOT / rel)
            self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
            self.assertIn(doc_id, schema["properties"]["schema"]["const"])
            self.assertTrue(schema["$id"].endswith(rel))

    def test_provenance_digest_recomputes(self):
        flow = _flow()
        prov = flow["provenance"]
        lines = "".join(f"{e['path']}:{e['sha256']}\n" for e in prov["entries"])
        self.assertEqual(hashlib.sha256(lines.encode("utf-8")).hexdigest(), prov["input_digest_sha256"])
        self.assertTrue(prov["entries"] == sorted(prov["entries"], key=lambda e: e["path"]))
        self.assertEqual(prov["input_count"], len(prov["entries"]))
        for doc in (_map(), _golden()):
            self.assertEqual(doc["provenance"]["input_digest_sha256"], prov["input_digest_sha256"])
        dir_entries = [e for e in prov["entries"] if e.get("kind") == "directory"]
        self.assertEqual(len(dir_entries), 1)
        self.assertEqual(dir_entries[0]["path"], "analysis/ui/layouts/widgets")
        self.assertEqual(dir_entries[0]["file_count"], 101)


class ScreenFlowTests(unittest.TestCase):
    def test_r13_screens_and_flows(self):
        flow = _flow()
        r13 = _load(R13)
        self.assertEqual([s["id"] for s in flow["screens"]], [s["id"] for s in r13["functional_screens"]])
        self.assertEqual(len(flow["screens"]), 18)
        self.assertEqual(len(flow["flows"]), 37)
        self.assertEqual([f["id"] for f in flow["flows"]], [f"flow_{i:02d}" for i in range(1, 38)])
        self.assertEqual(flow["summary"]["r13_screens"], 18)
        self.assertEqual(flow["summary"]["r13_flows"], 37)

    def test_r13_to_bundle_screen_mapping(self):
        flow = _flow()
        mapping = {s["id"]: s for s in flow["screens"]}
        expected = {
            "boot": ["boot"], "language_select": ["boot"], "title": ["title"], "credits": ["title"],
            "difficulty_select": ["title"], "settings": ["settings"], "settings_confirm": ["settings"],
            "main_hud": ["main_hud"], "game_menu": ["game_menu"], "game_menu_quit": ["game_menu"],
            "trick_list": ["game_menu"], "game_over": ["game_over"], "ending": ["ending"],
            "ending_kari": ["ending"], "choice": ["choice"], "choice_simple": ["choice"],
            "tips": ["tips"], "comic": ["comic"],
        }
        for sid, bundles in expected.items():
            self.assertEqual(mapping[sid]["bundle_screens"], bundles, sid)
        # WB_Choise is an auxiliary package of game_over but belongs to bundle group choice.
        self.assertEqual(mapping["game_over"]["r13_auxiliary_packages"], ["WB_Choise"])
        self.assertEqual(mapping["game_over"]["auxiliary_bundle_screens"], ["choice"])
        self.assertNotIn("WB_Choise", [p for p in mapping["game_over"]["bundled_primary_packages"]])
        self.assertIn("WB_Choise", mapping["game_over"]["packages"])

    def test_bundle_screen_groups(self):
        flow = _flow()
        groups = flow["bundle_screen_groups"]
        self.assertEqual(len(groups), 17)
        self.assertEqual([g["order"] for g in groups], list(range(17)))
        self.assertEqual([g["id"] for g in groups if g["empty"]], ["misc"])
        names = {g["id"] for g in groups}
        self.assertIn("bar_drink", names)
        self.assertIn("engine_common", names)
        self.assertEqual(len(flow["remaining_unknowns"]), 16)

    def test_resolutions_register(self):
        flow = _flow()
        res = flow["resolutions"]
        self.assertEqual(len(res["r13_unknown_items"]), 19)
        self.assertEqual(len(res["r17_resolutions"]), 4)
        self.assertEqual(res["counts"]["r13_by_status_after"], {"partial": 7, "resolved": 11, "resolved_data_only": 1})
        self.assertEqual(res["counts"]["r13_total"], 19)
        self.assertEqual(res["counts"]["r17_total"], 4)
        statuses = Counter(x["status_after"] for x in res["r13_unknown_items"])
        self.assertEqual(statuses["partial"], 7)
        for item in res["r13_unknown_items"]:
            self.assertTrue(item["evidence"], item["id"])
        ids = {u["id"] for u in flow["remaining_unknowns"]}
        self.assertIn("nav.focus_order_policy", ids)
        self.assertIn("flow.comic_skip_semantics", ids)
        self.assertIn("assets.asset_payloads_without_committed_decoder", ids)
        self.assertIn("text.tips_dataset_text_keys", ids)
        self.assertIn("screens.bundle_groups_without_r13_screen", ids)

    def test_native_evidence_bytecode_and_datasets(self):
        flow = _flow()
        self.assertEqual(flow["native_functions"]["classes_included"], 123)
        self.assertEqual(len(flow["native_functions"]["classes"]), 123)
        self.assertEqual(len(flow["native_evidence"]), 14)
        self.assertEqual(flow["umg_bytecode"]["totals"],
                         {"expressions": 4616, "functions": 451, "packages": 101, "statements": 4165})
        self.assertEqual(len(flow["umg_bytecode"]["packages"]), 101)
        self.assertEqual(len(flow["urls"]), 4)
        self.assertEqual(len(flow["datasets"]), 9)
        for ds in flow["datasets"]:
            self.assertTrue(ds["dataset_hash_matches"], ds["dataset_path"])
            self.assertEqual(ds["dataset_canonical_sha256"], ds["dataset_sha256"])
            self.assertIsNotNone(ds["extracted_index"])
        comic = flow["native_evidence"]["comic_skip"]
        self.assertIn("request_skip", comic)
        self.assertIn("BCS_ChobiComicSkipSubsystem", flow["native_evidence"]["classes"])

    def test_asset_resolution_summary(self):
        flow = _flow()
        ar = flow["asset_resolution"]
        self.assertEqual(ar["assets_total"], 279)
        self.assertEqual(sum(ar["by_status"].values()), 279)
        self.assertEqual(sum(ar["by_artifact_kind"].values()), 279)
        self.assertEqual(ar["by_status"]["resolved_widget_layout"], 101)
        self.assertEqual(ar["by_status"]["resolved_texture"], 81)
        self.assertEqual(ar["by_status"]["resolved_texture_array"], 2)
        self.assertEqual(ar["by_status"]["resolved_font"], 5)
        self.assertEqual(ar["by_status"]["resolved_sound_wave"], 33)
        self.assertEqual(ar["by_status"]["resolved_video"], 4)
        self.assertEqual(ar["by_status"]["resolved_dataset"], 9)
        gap_ids = {g["id"]: g["count"] for g in ar["gaps"]}
        self.assertEqual(gap_ids["asset_payloads_without_committed_decoder"], 21)
        self.assertEqual(gap_ids["media_player_runtime_source_binding"], 5)
        self.assertEqual(gap_ids["script_assets_kismet_only"], 6)
        self.assertEqual(gap_ids["extracted_asset_without_ui_bundle_binding"], 7)
        self.assertEqual(gap_ids["sound_cue_imports_only"], 2)


class TextResolutionTests(unittest.TestCase):
    def test_static_text_sites_all_resolved(self):
        tr = _flow()["text_resolution"]
        static = tr["static"]
        self.assertEqual(static["sites"], 279)
        self.assertEqual(static["resolved_sites"], 279)
        self.assertEqual(static["unresolved_sites"], [])
        self.assertEqual(static["by_scope"], {"default": 55, "widget": 224})
        self.assertEqual(static["by_kind"], {"culture_invariant": 11, "literal": 126, "string_table": 142})
        self.assertEqual(static["distinct_key_counts"], {"culture_invariant": 4, "literal": 111, "string_table": 91})
        self.assertEqual(static["string_table_keys_resolved"], 91)
        self.assertEqual(len(static["distinct_keys_by_kind"]["string_table"]), 91)
        self.assertEqual(len(static["distinct_keys_by_kind"]["literal"]), 111)

    def test_runtime_text_keys(self):
        tr = _flow()["text_resolution"]
        self.assertEqual(tr["runtime"], {"keys": 35, "string_table_keys": 21, "literal_keys": 14, "resolved_keys": 35})
        keys = tr["runtime_text_keys"]
        self.assertEqual(len({k["key"] for k in keys}), 35)
        sys_keys = [k for k in keys if k["kind"] == "string_table"]
        lits = [k for k in keys if k["kind"] == "literal"]
        self.assertEqual(len(sys_keys), 21)
        self.assertEqual(len(lits), 14)
        self.assertEqual(len(tr["languages"]), 15)
        for k in sys_keys:
            self.assertTrue(k["key"].startswith("SYS_"))
            self.assertTrue(k["resolved"])
            self.assertEqual(len(k["localized"]), 15)
            self.assertTrue(all(v is not None for v in k["localized"].values()))
        for k in lits:
            self.assertTrue(k["resolved"])
            self.assertTrue(k["source_string"])
            self.assertIsNone(k["localized"])
        by_key = {k["key"]: k for k in lits}
        self.assertEqual(by_key["19CA362E47597335E71542A27BE86C91"]["source_string"], "発見")
        self.assertIn("アハハハハ", by_key["D7C4F3C04187C6B2839848BE2A35306E"]["source_string"])
        self.assertEqual(by_key["976ECF63436FBECE0BE87BA4FB1E4DC1"]["source_string"], "ED:{ID}-{Name}")

    def test_text_records_in_widget_map(self):
        wmap = _map()
        nodes = [n for p in wmap["packages"] for n in p["nodes"]]
        defaults = [t for p in wmap["packages"] for t in p["default_sites"]]
        texts = [t for n in nodes for t in n["texts"]]
        self.assertEqual(len(texts), 224)
        self.assertEqual(len(defaults), 55)
        self.assertTrue(all(t["resolved"] for t in texts + defaults))
        self.assertEqual(Counter(t["kind"] for t in texts),
                         {"culture_invariant": 3, "literal": 114, "string_table": 107})
        self.assertEqual(Counter(t["kind"] for t in defaults),
                         {"culture_invariant": 8, "literal": 12, "string_table": 35})
        for t in texts:
            self.assertEqual(t["scope"], "widget")
            self.assertIsNotNone(t["widget_path"])
        for t in defaults:
            self.assertEqual(t["scope"], "default")
            self.assertIsNone(t["widget_path"])
            self.assertIn("cdo_class", t)
        for t in texts + defaults:
            if t["kind"] == "string_table":
                self.assertEqual(t["resolved_by"], "localization")
                self.assertEqual(len(t["localized"]), 15)
            elif t["kind"] == "literal":
                self.assertEqual(t["resolved_by"], "base_literal")


class WidgetAssetsMapTests(unittest.TestCase):
    def test_widget_map_coverage(self):
        wmap = _map()
        self.assertEqual(wmap["summary"]["packages"], 101)
        self.assertEqual(wmap["summary"]["nodes"], 1028)
        self.assertEqual(len(wmap["packages"]), 101)
        self.assertEqual(sum(len(p["nodes"]) for p in wmap["packages"]), 1028)
        self.assertEqual(len(wmap["site_bindings"]), 583)
        self.assertEqual(len(wmap["assets"]), 279)
        self.assertEqual(wmap["summary"]["asset_ref_records"], 381)
        self.assertEqual(wmap["summary"]["text_sites_total"], 279)
        self.assertEqual(wmap["summary"]["focusable_nodes"], 153)
        self.assertEqual(wmap["summary"]["navigation_nodes"], 14)
        self.assertEqual(wmap["summary"]["site_bindings_by_scope"],
                         {"anim": 3, "channel": 2, "default": 143, "widget": 435})
        self.assertEqual(wmap["summary"]["site_bindings_by_status"], {
            "engine_internal_enum": 5,
            "package_hash_only_no_decoder": 21,
            "partial_texture_only_no_decoder": 3,
            "resolved_dataset": 13,
            "resolved_runtime_asset": 536,
            "runtime_owned_no_static_source": 5,
        })

    def test_every_node_binding_resolves_to_site(self):
        wmap = _map()
        node_bindings = 0
        for p in wmap["packages"]:
            site_by_key = {(s["site"], s["ref_id"]): s for s in p["site_bindings"]}
            self.assertEqual(len(site_by_key), len(p["site_bindings"]))
            self.assertEqual(sum(r["site_count"] for r in p["asset_refs"]), len(p["site_bindings"]))
            for n in p["nodes"]:
                node_bindings += len(n["asset_bindings"])
                for b in n["asset_bindings"]:
                    self.assertEqual(b["scope"], "widget")
                    self.assertEqual(b["package"], p["package"])
                    self.assertEqual(b["widget_path"], n["path"])
                    self.assertIn((b["site"], b["ref_id"]), site_by_key)
                    self.assertTrue(b["site"].startswith("widget:" + n["path"] + "."))
        self.assertEqual(node_bindings, 435)

    def test_widget_package_specifics(self):
        wmap = _map()
        pkgs = {p["package"]: p for p in wmap["packages"]}
        self.assertEqual(len(pkgs["WB_OverkillBonus"]["nodes"]), 0)
        self.assertIsNone(pkgs["WB_OverkillBonus"]["root_widget"])
        comic = pkgs["WB_ComicEvent"]
        paths = {n["path"]: n for n in comic["nodes"]}
        self.assertIn("CanvasPanel_0/SkipButton", paths)
        self.assertEqual(paths["CanvasPanel_0/SkipButton"]["class"], "WB_Common_SkipButton_C")
        self.assertTrue(any(t["property"] == "SkipConfirmDialogClass" or "Skip" in t["location"] for t in comic["default_sites"]))
        self.assertEqual(pkgs["WB_Choise"]["screens"]["primary"], "choice")
        self.assertIn("WB_Setting", pkgs)
        self.assertTrue(pkgs["WB_Title"]["asset_refs"])

    def test_asset_binding_canonicalization(self):
        wmap = _map()
        for a in wmap["assets"]:
            self.assertTrue(a["package"].startswith("/"))
            self.assertNotIn(".", a["package"].rsplit("/", 1)[-1])
            for rb in a["runtime_bindings"]:
                self.assertIn(rb["collection"], ("external_datasets", "fonts", "sounds", "textures", "videos", "widgets"))
        arrays = {a["asset_name"]: a for a in wmap["assets"] if a["resolution"]["artifact_kind"] == "texture_array"}
        self.assertEqual(sorted(arrays), ["T2DArray_Choise_No", "T2DArray_Choise_Wait", "T2DArray_Choise_Yes", "T2DArray_Player_Cheer"])
        self.assertEqual(arrays["T2DArray_Choise_Wait"]["artifact"]["slices"], 4)
        self.assertEqual(arrays["T2DArray_Player_Cheer"]["artifact"]["slices"], 7)
        self.assertEqual(len(arrays["T2DArray_Choise_Wait"]["artifact"]["layers"]), 4)
        self.assertEqual(len(arrays["T2DArray_Player_Cheer"]["artifact"]["layers"]), 7)
        self.assertEqual(arrays["T2DArray_Choise_Wait"]["resolution"]["status"], "resolved_texture_array")
        self.assertEqual(arrays["T2DArray_Choise_No"]["resolution"]["status"], "extracted_no_runtime_binding")
        self.assertEqual(arrays["T2DArray_Choise_Yes"]["resolution"]["status"], "extracted_no_runtime_binding")
        widget = next(a for a in wmap["assets"] if a["asset_name"] == "WB_Title")
        self.assertEqual(widget["resolution"]["status"], "resolved_widget_layout")
        self.assertEqual(widget["artifact"]["kind"], "widget_layout")
        self.assertEqual(widget["artifact"]["parent_class"], "BCS_MenuRootWidget")
        self.assertEqual(widget["artifact"]["bundle_package_file"], "analysis/ui/runtime/packages/WB_Title.json")

    def test_gaps_are_partitioned(self):
        wmap = _map()
        gap_by_id = {g["id"]: g for g in wmap["gaps"]}
        encoded = set()
        for g in wmap["gaps"]:
            self.assertEqual(g["count"], len(g["assets"]))
            self.assertEqual(sorted(g["assets"]), g["assets"])
            self.assertEqual(sorted(g["packages"]), g["packages"])
            encoded.update(g["assets"])
        gap_assets = {a["asset_name"] for a in wmap["assets"] if a["resolution"]["gap"]}
        self.assertEqual(encoded, gap_assets)
        self.assertEqual(sum(g["count"] for g in wmap["gaps"]), len(gap_assets))
        self.assertIn("media_player_runtime_source_binding", gap_by_id)
        self.assertIn("script_assets_kismet_only", gap_by_id)


class NavigationTests(unittest.TestCase):
    def test_navigation_rules_edges_overrides(self):
        nav = _flow()["navigation"]
        self.assertEqual(len(nav["rules"]), 14)
        self.assertEqual(len(nav["explicit_edges"]), 18)
        self.assertEqual(len(nav["runtime_overrides"]), 5)
        self.assertEqual(nav["summary"]["explicit_edges_serialized"], 13)
        self.assertEqual(nav["summary"]["explicit_edges_runtime"], 5)
        self.assertEqual(nav["summary"]["rules_by_kind"], {"Custom": 4, "Explicit": 13, "Stop": 1, "Wrap": 4})
        self.assertEqual(nav["summary"]["directions_configured"], 22)
        self.assertEqual(nav["summary"]["directions_unset"], 34)
        self.assertEqual({r["package"] for r in nav["rules"]}, {"WB_MainGame_BeforeStart_V2", "WB_Setting", "WB_Title"})
        self.assertEqual(nav["directions_by_name"],
                         {"Down": {"configured": 5, "unset": 9}, "Left": {"configured": 4, "unset": 10},
                          "Right": {"configured": 5, "unset": 9}, "Up": {"configured": 8, "unset": 6}})
        self.assertEqual(sorted(nav["focus_policy"]["focus_source_counts"]),
                         ["class_default", "explicit", "inferred_class"])
        self.assertTrue(all(r["owner_widget_path"] for r in nav["rules"]))
        self.assertTrue(all(r["navigation_export_widget_path"] for r in nav["rules"]))
        for e in nav["explicit_edges"]:
            self.assertIn(e["direction"], ("Up", "Down", "Left", "Right"))
            if e["source"] == "runtime SetNavigationRuleExplicit":
                self.assertIn("bytecode_offset", e)
                self.assertTrue(e["target_expr"])
            else:
                self.assertTrue(e["target_widget"])


class GoldenTreeTests(unittest.TestCase):
    def test_golden_screens_and_packages(self):
        golden = _golden()
        self.assertEqual(golden["summary"],
                         {"bundle_screens": 17, "non_empty_bundle_screens": 16, "r13_screens": 18,
                          "packages": 101, "nodes": 1028})
        self.assertEqual(len(golden["bundle_screens"]), 17)
        self.assertEqual(len(golden["r13_screens"]), 18)
        seen = set()
        for bs in golden["bundle_screens"]:
            for gp in bs["packages"]:
                seen.add(gp["package"])
                cnt = self._count(gp["tree"])
                self.assertEqual(cnt, gp["counts"]["widgets"], gp["package"])
                if gp["counts"]["widgets"] == 0:
                    self.assertIsNone(gp["tree"])
                else:
                    self.assertIsNotNone(gp["tree"])
        self.assertEqual(seen, {p["package"] for p in _map()["packages"]})
        self.assertEqual(len(seen), 101)
        self.assertEqual([bs["order"] for bs in golden["bundle_screens"]], list(range(17)))

    def _count(self, node):
        if node is None:
            return 0
        return 1 + sum(self._count(c) for c in node["children"])

    def test_golden_maps_r13_screens(self):
        golden = _golden()
        by_id = {s["id"]: s for s in golden["r13_screens"]}
        self.assertEqual(by_id["game_over"]["bundle_screens"], ["game_over"])
        self.assertEqual(by_id["game_over"]["auxiliary_bundle_screens"], ["choice"])
        self.assertEqual(by_id["language_select"]["bundle_screens"], ["boot"])
        self.assertEqual(by_id["comic"]["bundle_screens"], ["comic"])
        for s in golden["r13_screens"]:
            self.assertTrue(s["bundle_screens"])

    def test_golden_tree_matches_widget_map_for_sample_packages(self):
        golden = _golden()
        wmap = {p["package"]: p for p in _map()["packages"]}
        gp = {p["package"]: p for bs in golden["bundle_screens"] for p in bs["packages"]}
        for pkg in ("WB_Title", "WB_Setting", "WB_ComicEvent", "WB_MainGame_BeforeStart_V2", "WB_OverkillBonus"):
            g = gp[pkg]
            m = wmap[pkg]
            self.assertEqual(g["class"], m["class"])
            self.assertEqual(g["layout_sha256"], m["layout_sha256"])
            if g["tree"] is None:
                self.assertEqual(len(m["nodes"]), 0)
                continue
            self.assertEqual(g["tree"]["path"], m["root_widget"])
            self.assertEqual(g["tree"]["class"], m["root_widget_class"])
            root = next(n for n in m["nodes"] if n["path"] == g["tree"]["path"])
            self.assertEqual(g["tree"]["class"], root["class"])
            self.assertEqual(g["tree"]["visibility"], root["visibility"])
            self.assertEqual(g["tree"]["focusable"], root["focus"]["focusable"])

    def test_golden_has_default_text_tokens(self):
        golden = _golden()
        gp = {p["package"]: p for bs in golden["bundle_screens"] for p in bs["packages"]}
        self.assertTrue(gp["WB_Choise"]["default_texts"])
        self.assertTrue(any(t.startswith("literal:") for t in gp["WB_Choise"]["default_texts"]))
        self.assertTrue(any(t.startswith("string_table:") for t in gp["WB_Title"]["default_texts"] + gp["WB_Title"]["tree"]["texts"]))


if __name__ == "__main__":
    unittest.main()
