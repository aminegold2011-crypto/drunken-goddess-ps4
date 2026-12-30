#!/usr/bin/env python3
"""Unit tests for agent-45 tam05 overlay gate tools (stdlib only).

Run:
  python -m unittest discover -s <this-dir> -p "test_agent45_overlay_gate.py" -v
Or:
  python <this-dir>/test_agent45_overlay_gate.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import fix_srp_shadergraph as srp  # noqa: E402
import ref_audit  # noqa: E402
import verify_overlay_gate as gate  # noqa: E402

GRAPH_GUID = "e498015c88d857a45b09117327015ba6"
STUB_GUID = "6fcdda86371d5994b91e1bd378aca5a5"
TEX_GUID = "11111111111111111111111111111111"
TEX_MAT_GUID = "22222222222222222222222222222222"
STUB_SHADER_NAME = "TextMeshPro/SRP/TMP_SDF-URP Lit"
FLAT_BASE = "TextMeshPro_SRP_TMP_SDF-URP Lit"
ORIG_BASE = "TMP_SDF-URP Lit"


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def write_meta(path, guid):
    write(path + ".meta", "fileFormatVersion: 2\nguid: %s\n" % guid)


def make_stub(project, rel, guid, dummy=True, shader_name=STUB_SHADER_NAME):
    path = os.path.join(project, *rel.split("/"))
    marker = "\t//DummyShaderTextExporter\n" if dummy else ""
    write(path, 'Shader "%s" {\n\tProperties {\n\t\t_Color ("Color", Color) = (1,1,1,1)\n\t}\n%s}\n' % (
        shader_name, marker))
    write_meta(path, guid)
    return path


def make_graph(project, rel, guid, path_prefix="TextMeshPro/SRP"):
    path = os.path.join(project, *rel.split("/"))
    graph = {
        "m_SGVersion": 3,
        "m_Type": "UnityEditor.ShaderGraph.GraphData",
        "m_ObjectId": "graphobject",
        "m_Path": path_prefix,
        "m_Properties": [],
    }
    write(path, json.dumps(graph, indent=2) + "\n")
    write_meta(path, guid)
    return path


def make_material(project, rel, file_id, guid, name="TestMat", tex_guid=TEX_GUID,
                  meta_guid=TEX_MAT_GUID):
    path = os.path.join(project, *rel.split("/"))
    text = (
        "%%YAML 1.1\n%%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\n"
        "Material:\n  serializedVersion: 8\n  m_Name: %s\n"
        "  m_Shader: {fileID: %s, guid: %s, type: 3}\n"
        "  m_ValidKeywords: []\n  m_InvalidKeywords: []\n"
        "  m_SavedProperties:\n    serializedVersion: 3\n    m_TexEnvs:\n"
        "      _MainTex:\n        m_Texture: {fileID: 2800000, guid: %s, type: 3}\n"
        "        m_Scale: {x: 1, y: 1}\n        m_Offset: {x: 0, y: 0}\n"
        "    m_Floats: []\n    m_Colors: []\n"
    ) % (name, file_id, guid, tex_guid)
    write(path, text)
    write_meta(path, meta_guid)
    return path


def make_base_project(root):
    write_meta(os.path.join(root, "Assets", "Tex", "tex.asset"), TEX_GUID)
    write(os.path.join(root, "Assets", "Tex", "tex.asset"), "{}\n")
    make_stub(root, "Assets/Shader/%s.shader" % FLAT_BASE, STUB_GUID)
    make_material(root, "Assets/Resources/fonts & materials/TestMat.mat",
                  4800000, STUB_GUID)


class RefAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="agent45_ref_")
        make_base_project(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_raw_project_baseline_findings(self):
        make_graph(self.tmp, "Assets/Shader/%s.shadergraph" % ORIG_BASE, GRAPH_GUID)
        report = ref_audit.audit_project(self.tmp)
        stats = report["summary"]["stats"]
        self.assertEqual(stats["metas_total"], 4)
        self.assertEqual(stats["duplicate_guids"], 0)
        self.assertEqual(stats["shaders"], 1)
        self.assertEqual(stats["dummy_shaders"], 1)
        self.assertEqual(stats["shadergraphs"], 1)
        self.assertEqual(stats["materials"], 1)
        self.assertEqual(stats["material_shader_dummy"], 1)
        self.assertEqual(stats["shadergraph_name_mismatches"], 0)
        codes = report["summary"]["error_codes"]
        self.assertEqual(codes.get("ERR_SHADER_DUMMY_STUB"), 1)
        self.assertEqual(codes.get("ERR_MATERIAL_SHADER_DUMMY"), 1)

    def test_flattened_graph_filename_warns_name_mismatch(self):
        make_graph(self.tmp, "Assets/Shader/%s.shadergraph" % FLAT_BASE, GRAPH_GUID)
        report = ref_audit.audit_project(self.tmp)
        graph = report["shadergraphs"][0]
        self.assertEqual(graph["graph_shader_name"],
                         "TextMeshPro/SRP/%s" % FLAT_BASE)
        self.assertEqual(graph["contract_shader_name"], STUB_SHADER_NAME)
        self.assertEqual(graph["suggested_graph_filename"], "%s.shadergraph" % ORIG_BASE)
        self.assertTrue(graph["shader_name_mismatch"])
        self.assertEqual(report["summary"]["warning_codes"].get(
            "WARN_SHADERGRAPH_SHADER_NAME_MISMATCH"), 1)

    def test_reconstructed_shader_with_prose_comment_is_not_dummy(self):
        path = os.path.join(self.tmp, "Assets", "Shader", "UI_Reconstructed.shader")
        write(path, '// Reconstruction; properties copied from the DummyShaderTextExporter stub.\n'
                    'Shader "UI/Test" {\n\tProperties {\n\t}\n}\n')
        write_meta(path, "77777777777777777777777777777777")
        report = ref_audit.audit_project(self.tmp)
        entry = next(s for s in report["shaders"]
                     if s["path"].endswith("UI_Reconstructed.shader"))
        self.assertFalse(entry["dummy"])
        self.assertEqual(report["summary"]["error_codes"].get("ERR_SHADER_DUMMY_STUB"), 1)

    def test_missing_script_unresolved_ref_and_duplicate_guid(self):
        write(os.path.join(self.tmp, "Assets", "Scenes", "Scene.unity"),
              "%%YAML 1.1\n--- !u!1 &100\nGameObject:\n"
              "  m_Component:\n  - component: {fileID: 200}\n"
              "  m_Script: {fileID: 11500000, guid: %s, type: 3}\n"
              "  m_Font: {fileID: 12800000, guid: %s, type: 3}\n" % (
                  "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", TEX_GUID))
        write_meta(os.path.join(self.tmp, "Assets", "Scenes", "Scene.unity"),
                   "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb")
        write_meta(os.path.join(self.tmp, "Assets", "Tex", "dup.asset"),
                   TEX_GUID)
        write(os.path.join(self.tmp, "Assets", "Tex", "dup.asset"), "{}\n")
        report = ref_audit.audit_project(self.tmp)
        codes = report["summary"]["error_codes"]
        self.assertEqual(codes.get("ERR_DUPLICATE_GUID"), 1)
        self.assertEqual(codes.get("ERR_MISSING_SCRIPT_GUID"), 1)
        self.assertEqual(codes.get("ERR_UNRESOLVED_GUID"), 1)
        self.assertEqual(report["summary"]["stats"]["unresolved_object_guids"], 1)
        self.assertEqual(codes.get("ERR_UNRESOLVED_GUID"), 1)


class SrpMigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="agent45_srp_")
        make_base_project(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_flattened_same_guid_overlay_migrates_idempotently(self):
        make_graph(self.tmp, "Assets/Shader/%s.shadergraph" % FLAT_BASE, STUB_GUID)
        plan, rewrites = srp.plan_migration(self.tmp)
        self.assertEqual(len(plan["graphs"]), 1)
        self.assertEqual(len(plan["current_duplicate_guids"]), 1)
        self.assertEqual(len(plan["deletions"]), 2)
        self.assertEqual(len(plan["material_rewrites"]), 1)
        self.assertEqual(plan["material_rewrites"][0]["new_fileID"], -6465566751694194690)
        self.assertEqual(len(plan["warnings"]), 1)
        self.assertEqual(plan["warnings"][0]["code"], "WARN_GRAPH_SHADER_NAME_MISMATCH")
        self.assertEqual(plan["remaining_duplicate_guids"], [])
        srp.apply_migration(self.tmp, plan, rewrites)
        self.assertFalse(os.path.exists(os.path.join(
            self.tmp, "Assets", "Shader", FLAT_BASE + ".shader")))
        plan2, _ = srp.plan_migration(self.tmp)
        self.assertEqual(plan2["deletions"], [])
        self.assertEqual(plan2["material_rewrites"], [])
        self.assertEqual(plan2["errors"], [])
        with open(os.path.join(self.tmp, "Assets", "Resources", "fonts & materials",
                               "TestMat.mat"), encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("{fileID: -6465566751694194690, guid: %s, type: 3}" % STUB_GUID,
                      text)

    def test_original_filename_old_guid_migrates_with_name_match(self):
        make_graph(self.tmp, "Assets/Shader/%s.shadergraph" % ORIG_BASE, GRAPH_GUID)
        plan, rewrites = srp.plan_migration(self.tmp)
        self.assertEqual(plan["warnings"], [])
        self.assertEqual(len(plan["current_duplicate_guids"]), 0)
        self.assertEqual(len(plan["deletions"]), 2)
        self.assertEqual(len(plan["material_rewrites"]), 1)
        self.assertEqual(plan["material_rewrites"][0]["old_guid"], STUB_GUID)
        self.assertEqual(plan["material_rewrites"][0]["new_guid"], GRAPH_GUID)
        srp.apply_migration(self.tmp, plan, rewrites)
        self.assertFalse(os.path.exists(os.path.join(
            self.tmp, "Assets", "Shader", FLAT_BASE + ".shader")))
        audit = ref_audit.audit_project(self.tmp)
        self.assertEqual(audit["summary"]["stats"]["dummy_shaders"], 0)
        self.assertEqual(audit["summary"]["stats"]["material_shader_dummy"], 0)
        self.assertEqual(audit["summary"]["stats"]["shadergraph_name_mismatches"], 0)
        self.assertEqual(audit["materials"][0]["shader_kind"], "shadergraph")
        self.assertTrue(audit["materials"][0]["fileid_ok"])

    def test_rebased_target_guid_overlay_detects_duplicate_and_fixes_fileid(self):
        make_graph(self.tmp, "Assets/Shader/%s.shadergraph" % ORIG_BASE, STUB_GUID)
        plan, rewrites = srp.plan_migration(self.tmp)
        self.assertEqual(len(plan["current_duplicate_guids"]), 1)
        self.assertEqual(len(plan["deletions"]), 2)
        self.assertEqual(len(plan["material_rewrites"]), 1)
        self.assertEqual(plan["material_rewrites"][0]["reason"], "graph_ref_wrong_fileid")
        self.assertEqual(plan["material_rewrites"][0]["new_guid"], STUB_GUID)
        srp.apply_migration(self.tmp, plan, rewrites)
        audit = ref_audit.audit_project(self.tmp)
        self.assertEqual(audit["summary"]["stats"]["duplicate_guids"], 0)
        self.assertEqual(audit["summary"]["stats"]["material_fileid_bad"], 0)

    def test_non_dummy_stub_refused_unless_forced(self):
        shutil.rmtree(self.tmp)
        self.tmp = tempfile.mkdtemp(prefix="agent45_dummy_")
        os.makedirs(os.path.join(self.tmp, "Assets", "Tex"))
        make_stub(self.tmp, "Assets/Shader/%s.shader" % FLAT_BASE, STUB_GUID, dummy=False)
        make_graph(self.tmp, "Assets/Shader/%s.shadergraph" % FLAT_BASE, GRAPH_GUID)
        make_material(self.tmp, "Assets/Resources/fonts & materials/TestMat.mat",
                      4800000, STUB_GUID)
        plan, _ = srp.plan_migration(self.tmp)
        self.assertEqual(plan["errors"][0]["code"], "ERR_STUB_NOT_DUMMY_REFUSING_DELETE")
        self.assertEqual(plan["deletions"], [])
        plan2, _ = srp.plan_migration(self.tmp, force=True)
        self.assertEqual(plan2["errors"], [])
        self.assertIn("WARN_FORCE_DELETING_NON_DUMMY",
                      [w["code"] for w in plan2["warnings"]])

    def test_orphan_stub_meta_removed_when_graph_has_same_guid(self):
        make_graph(self.tmp, "Assets/Shader/%s.shadergraph" % ORIG_BASE, STUB_GUID)
        stub = os.path.join(self.tmp, "Assets", "Shader", FLAT_BASE + ".shader")
        os.remove(stub)
        plan, rewrites = srp.plan_migration(self.tmp)
        self.assertIn("Assets/Shader/%s.shader.meta" % FLAT_BASE, plan["deletions"])
        self.assertIn("WARN_ORPHAN_STUB_META_DELETED",
                      [w["code"] for w in plan["warnings"]])
        self.assertEqual(len(plan["material_rewrites"]), 1)
        srp.apply_migration(self.tmp, plan, rewrites)
        self.assertFalse(os.path.exists(stub + ".meta"))
        self.assertEqual(ref_audit.audit_project(self.tmp)["summary"]["stats"]["duplicate_guids"], 0)

    def test_cli_expect_graphs(self):
        make_graph(self.tmp, "Assets/Shader/%s.shadergraph" % ORIG_BASE, GRAPH_GUID)
        self.assertEqual(srp.main(["--project", self.tmp, "--check",
                                   "--expect-graphs", "1", "--quiet"]), 1)
        self.assertEqual(srp.main(["--project", self.tmp, "--check",
                                   "--expect-graphs", "2", "--quiet"]), 1)


class OverlayGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="agent45_gate_")
        make_base_project(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _migrate(self, graph_rel, graph_guid):
        make_graph(self.tmp, graph_rel, graph_guid)
        plan, rewrites = srp.plan_migration(self.tmp)
        srp.apply_migration(self.tmp, plan, rewrites)

    def test_full_gate_passes_clean_migrated_project(self):
        self._migrate("Assets/Shader/%s.shadergraph" % ORIG_BASE, GRAPH_GUID)
        result = gate.run_gate(self.tmp, expect_graphs=1, expect_graph_materials=1)
        self.assertTrue(result["passed"], json.dumps(result["failures"], indent=1))
        self.assertEqual(result["mode"], "full")
        self.assertEqual(result["shadergraphs"][0]["guid"], GRAPH_GUID)

    def test_gate_fails_on_flattened_name_mismatch(self):
        self._migrate("Assets/Shader/%s.shadergraph" % FLAT_BASE, GRAPH_GUID)
        result = gate.run_gate(self.tmp, expect_graphs=1, expect_graph_materials=1,
                               slice_only=True)
        self.assertFalse(result["passed"])
        names = [f["check"] for f in result["failures"]]
        self.assertIn("audit.no_shadergraph_name_mismatch", names)
        self.assertIn("audit.shadergraphs_valid_and_named", names)

    def test_gate_fails_raw_project_but_slice_allows_tmp_srp_done(self):
        raw = gate.run_gate(self.tmp, expect_graphs=1, expect_graph_materials=1)
        self.assertFalse(raw["passed"])
        make_graph(self.tmp, "Assets/Shader/%s.shadergraph" % ORIG_BASE, GRAPH_GUID)
        plan, rewrites = srp.plan_migration(self.tmp)
        srp.apply_migration(self.tmp, plan, rewrites)
        # Reintroduce an unrelated dummy shader + dummy material for slice mode.
        other_guid = "33333333333333333333333333333333"
        make_stub(self.tmp, "Assets/Shader/Other.shader", other_guid, dummy=True,
                  shader_name="Other/Shader")
        tex2_guid = "44444444444444444444444444444444"
        make_material(self.tmp, "Assets/Material/Other.mat", 4800000, other_guid,
                      name="OtherMat", tex_guid=tex2_guid,
                      meta_guid="55555555555555555555555555555555")
        write_meta(os.path.join(self.tmp, "Assets", "Tex", "tex2.asset"), tex2_guid)
        write(os.path.join(self.tmp, "Assets", "Tex", "tex2.asset"), "{}\n")
        full = gate.run_gate(self.tmp, expect_graphs=1, expect_graph_materials=1)
        self.assertFalse(full["passed"])
        slice_res = gate.run_gate(self.tmp, expect_graphs=1, expect_graph_materials=1,
                                  slice_only=True)
        self.assertTrue(slice_res["passed"],
                        json.dumps(slice_res["failures"], indent=1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
