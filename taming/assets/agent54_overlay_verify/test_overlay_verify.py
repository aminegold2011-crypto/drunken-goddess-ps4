#!/usr/bin/env python3
"""Unit tests for agent-54 tam05 render snapshot + overlay verifier (stdlib only)."""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import render_snapshot as rs  # noqa: E402
import verify_overlay as vo  # noqa: E402

DUMMY_SHADER = """Shader "Test/Dummy" {
\tProperties {
\t\t[HDR] _Color ("Color", Color) = (1,1,1,1)
\t\t_MainTex ("Tex", 2D) = "white" {}
\t\t_Gloss ("Gloss", Range(0,1)) = 0.5
\t}
\t//DummyShaderTextExporter
\tSubShader { Pass { HLSLPROGRAM
\tENDHLSL } }
}
"""
REAL_SHADER = """Shader "Test/Dummy" {
\tProperties {
\t\t[HDR] _Color ("Color", Color) = (1,1,1,1)
\t\t_MainTex ("Tex", 2D) = "white" {}
\t\t_Gloss ("Gloss", Range(0,1)) = 0.5
\t\t_Extra ("Extra", Float) = 1
\t}
\tSubShader {
\t\tTags { "RenderType"="Opaque" }
\t\tPass { HLSLPROGRAM
\t\t#include "Test.hlsl"
\t\tENDHLSL }
\t}
}
"""
GRAPH_JSON = json.dumps({"m_SGVersion": 3, "m_Type": "UnityEditor.ShaderGraph.GraphData", "m_ObjectId": "abc"})
GRAPH_MULTI = (json.dumps({"m_SGVersion": 3, "m_Type": "UnityEditor.ShaderGraph.GraphData",
                           "m_ObjectId": "abc", "m_Name": "TestGraph"})
               + "\n\n"
               + json.dumps({"m_SGVersion": 0, "m_Type": "UnityEditor.ShaderGraph.PropertyNode",
                             "m_ObjectId": "def"}))
MAT_TMPL = """%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!21 &2100000
Material:
  serializedVersion: 8
  m_Name: {name}
  m_Shader: {{fileID: {fid}, guid: {guid}, type: 3}}
  m_ValidKeywords: {valid}
  m_InvalidKeywords: {invalid}
  m_SavedProperties:
    serializedVersion: 3
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def make_project(root, real=False, graph=False, mat_fid=4800000):
    write(os.path.join(root, "Assets/Shader/T_Dummy.shader"), REAL_SHADER if real else DUMMY_SHADER)
    if graph:
        write(os.path.join(root, "Assets/Shader/T_Dummy.shadergraph"), GRAPH_JSON)
        os.remove(os.path.join(root, "Assets/Shader/T_Dummy.shader"))
        write(os.path.join(root, "Assets/Shader/T_Dummy.shadergraph.meta"),
              "fileFormatVersion: 2\nguid: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n")
    else:
        write(os.path.join(root, "Assets/Shader/T_Dummy.shader.meta"),
              "fileFormatVersion: 2\nguid: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n")
    if real:
        write(os.path.join(root, "Assets/Shader/Test.hlsl"), "float4 _Color;\n")
    write(os.path.join(root, "Assets/Material/M.mat"), MAT_TMPL.format(
        name="M", fid=mat_fid, guid="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", valid="[GLOW_ON]",
        invalid="[]"))
    write(os.path.join(root, "Assets/Material/M.mat.meta"),
          "fileFormatVersion: 2\nguid: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\n")
    write(os.path.join(root, "Packages/manifest.json"), '{"dependencies": {}}')


class SnapshotTests(unittest.TestCase):
    def test_parse_properties_and_keywords(self):
        props = rs.parse_properties(REAL_SHADER)
        self.assertEqual(props, [["_Color", "Color"], ["_MainTex", "2D"],
                                 ["_Gloss", "Range"], ["_Extra", "Float"]])
        self.assertEqual(rs.parse_pragma_keywords(
            "#pragma multi_compile _ _ALPHATEST_ON\n#pragma shader_feature_local GLOW_ON\n"), ["GLOW_ON"])
        kw = rs.parse_keyword_block("  m_ValidKeywords:\n  - A\n  - B\n  m_InvalidKeywords: []\n",
                                    "m_ValidKeywords")
        self.assertEqual(kw, ["A", "B"])
        self.assertEqual(rs.parse_keyword_block("  m_InvalidKeywords: []\n", "m_InvalidKeywords"), [])

    def test_dummy_marker_requires_marker_line(self):
        tmp = tempfile.mkdtemp(prefix="a54dummy-")
        try:
            prose = ('// Reconstruction; original lost by the DummyShaderTextExporter stub.\n'
                     + REAL_SHADER)
            write(os.path.join(tmp, "Assets/Shader/P.shader"), prose)
            write(os.path.join(tmp, "Assets/Shader/D.shader"), DUMMY_SHADER)
            snap = rs.scan_project(tmp)
            self.assertFalse(snap["shaders"]["Assets/Shader/P.shader"]["dummy"])
            self.assertTrue(snap["shaders"]["Assets/Shader/D.shader"]["dummy"])
            self.assertEqual(snap["counts"]["dummy_shaders"], 1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_shadergraph_multijson(self):
        tmp = tempfile.mkdtemp(prefix="a54sg-")
        try:
            write(os.path.join(tmp, "Assets/Shader/G.shadergraph"), GRAPH_MULTI)
            write(os.path.join(tmp, "Assets/Shader/Bad.shadergraph"), GRAPH_JSON + "\n{broken")
            snap = rs.scan_project(tmp)
            g = snap["shadergraphs"]["Assets/Shader/G.shadergraph"]
            self.assertTrue(g["json_valid"])
            self.assertEqual(g["json_objects"], 2)
            self.assertEqual(g["graph_data_objects"], 1)
            self.assertEqual(g["graph_name"], "TestGraph")
            bad = snap["shadergraphs"]["Assets/Shader/Bad.shadergraph"]
            self.assertFalse(bad["json_valid"])
            self.assertIsNotNone(bad["parse_error"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_property_categories_are_lossy_compatible(self):
        self.assertEqual(vo.prop_category("Vector"), vo.prop_category("vector"))
        self.assertEqual(vo.prop_category("Vector"), vo.prop_category("Color"))
        self.assertEqual(vo.prop_category("Float"), vo.prop_category("Int"))
        self.assertEqual(vo.prop_category("Float"), vo.prop_category("Range(0,1)"))
        self.assertNotEqual(vo.prop_category("2D"), vo.prop_category("Float"))
        self.assertNotEqual(vo.prop_category("Vector"), vo.prop_category("2D"))

    def test_scan_dummy_baseline(self):
        tmp = tempfile.mkdtemp(prefix="a54base-")
        try:
            make_project(tmp, real=False)
            snap = rs.scan_project(tmp)
            self.assertEqual(snap["counts"]["dummy_shaders"], 1)
            self.assertEqual(snap["counts"]["materials"], 1)
            self.assertEqual(snap["materials"]["Assets/Material/M.mat"]["shader_guid"],
                             "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
            self.assertEqual(snap["counts"]["duplicate_guids"], 0)
            sh = snap["shaders"]["Assets/Shader/T_Dummy.shader"]
            self.assertEqual(sh["name"], "Test/Dummy")
            self.assertEqual(len(sh["properties"]), 3)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class VerifyTests(unittest.TestCase):
    def _run(self, graph=False, real=True, mat_fid=None, extra_check=None):
        base = tempfile.mkdtemp(prefix="a54b-")
        patched = tempfile.mkdtemp(prefix="a54p-")
        try:
            make_project(base, real=False)
            bsnap = rs.scan_project(base)
            files = bsnap.pop("file_hashes")
            if mat_fid is None:
                mat_fid = vo.SHADERGRAPH_FILEID if graph else vo.SHADER_FILEID
            make_project(patched, real=real, graph=graph, mat_fid=mat_fid)
            if extra_check:
                extra_check(patched)
            psnap = rs.scan_project(patched)
            rep = vo.verify(bsnap, files, psnap, patched)
            return rep
        finally:
            shutil.rmtree(base, ignore_errors=True)
            shutil.rmtree(patched, ignore_errors=True)

    def test_clean_repaired_shader_passes(self):
        rep = self._run()
        self.assertEqual(rep["exit_code"], 0, json.dumps(rep, indent=1)[:2000])
        by_id = {c["id"]: c for c in rep["checks"]}
        self.assertEqual(by_id["shaders_replaced"]["status"], "PASS")
        self.assertEqual(by_id["properties_superset"]["status"], "PASS")
        self.assertEqual(by_id["materials_resolve"]["status"], "PASS")
        self.assertEqual(by_id["unexpected_changes"]["status"], "PASS")

    def test_dummy_left_fails(self):
        rep = self._run(real=False)
        by_id = {c["id"]: c for c in rep["checks"]}
        self.assertEqual(by_id["shaders_replaced"]["status"], "FAIL")
        self.assertEqual(rep["exit_code"], 1)

    def test_missing_property_fails(self):
        def drop(patched):
            p = os.path.join(patched, "Assets/Shader/T_Dummy.shader")
            with open(p, encoding="utf-8") as fh:
                t = fh.read().replace('_Gloss ("Gloss", Range(0,1)) = 0.5\n', "")
            write(p, t)
        rep = self._run(extra_check=drop)
        by_id = {c["id"]: c for c in rep["checks"]}
        self.assertEqual(by_id["properties_superset"]["status"], "FAIL")

    def test_unexpected_material_change_fails(self):
        def tamper(patched):
            p = os.path.join(patched, "Assets/Material/M.mat")
            with open(p, encoding="utf-8") as fh:
                t = fh.read().replace("GLOW_ON", "OTHER_ON")
            write(p, t)
        rep = self._run(extra_check=tamper)
        by_id = {c["id"]: c for c in rep["checks"]}
        self.assertEqual(by_id["material_changes_limited"]["status"], "FAIL")

    def test_shadergraph_conversion_needs_graph_fileid(self):
        rep = self._run(graph=True, mat_fid=vo.SHADER_FILEID)
        by_id = {c["id"]: c for c in rep["checks"]}
        self.assertEqual(by_id["materials_resolve"]["status"], "FAIL")
        rep_ok = self._run(graph=True, mat_fid=vo.SHADERGRAPH_FILEID)
        by_id = {c["id"]: c for c in rep_ok["checks"]}
        self.assertEqual(by_id["materials_resolve"]["status"], "PASS")
        self.assertEqual(by_id["no_leftover_stub_beside_graph"]["status"], "PASS")

    def test_builtin_include_not_unresolved(self):
        base = tempfile.mkdtemp(prefix="a54ib-")
        patched = tempfile.mkdtemp(prefix="a54ip-")
        try:
            make_project(base, real=False)
            bsnap = rs.scan_project(base)
            files = bsnap.pop("file_hashes")
            make_project(patched, real=True)
            p = os.path.join(patched, "Assets/Shader/T_Dummy.shader")
            with open(p, encoding="utf-8") as fh:
                t = fh.read().replace('#include "Test.hlsl"',
                                      '#include "UnityCG.cginc"\n\t\t#include "Test.hlsl"')
            write(p, t)
            psnap = rs.scan_project(patched)
            rep = vo.verify(bsnap, files, psnap, patched)
            by_id = {c["id"]: c for c in rep["checks"]}
            self.assertEqual(by_id["includes_local"]["status"], "PASS")
            self.assertEqual(by_id["includes_local"]["detail"]["builtin_directives"], 1)
            self.assertEqual(by_id["includes_local"]["detail"]["relative_total"], 1)
        finally:
            shutil.rmtree(base, ignore_errors=True)
            shutil.rmtree(patched, ignore_errors=True)

    def test_old_guid_leak_detected(self):
        base = tempfile.mkdtemp(prefix="a54b-")
        patched = tempfile.mkdtemp(prefix="a54p-")
        try:
            make_project(base, real=False)
            bsnap = rs.scan_project(base)
            files = bsnap.pop("file_hashes")
            make_project(patched, real=True)
            psnap = rs.scan_project(patched)
            rep = vo.verify(bsnap, files, psnap, patched, old_leak_guids={"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"})
            by_id = {c["id"]: c for c in rep["checks"]}
            self.assertEqual(by_id["old_guid_leak"]["status"], "FAIL")
        finally:
            shutil.rmtree(base, ignore_errors=True)
            shutil.rmtree(patched, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
