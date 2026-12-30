#!/usr/bin/env python3
"""Unit + synthetic-project tests for material_audit.py and build_contract.py.

Run: python -m unittest discover -s taming/assets/agent41_material_audit -p "test_*.py" -v

Self-contained: builds a tiny fake Unity project in a temp dir (never touches a
real project or game files).
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_contract  # noqa: E402
import material_audit  # noqa: E402

SHADER_TEXT = """Shader "Demo/Test" {
\tProperties {
\t\t[NoScaleOffset] _MainTex ("Main", 2D) = "white" {}
\t\t[HDR] _Color ("Color", Color) = (1,1,1,1)
\t\t_Width ("Width", Range(0,1)) = 0.5
\t\t_Mode ("Mode", Float) = 0
\t\t_MainTex_ST ("Main ST", Vector) = (1,1,0,0)
\t}
\tSubShader {
\t\t#pragma shader_feature __ FEATURE_A
\t\t#pragma multi_compile __ FEATURE_B FEATURE_C
\t\t#pragma multi_compile_fog
\t\tPass {}
\t}
}
"""

MATERIAL_TEMPLATE = """%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!21 &2100000
Material:
  serializedVersion: 8
  m_Name: TestMat
  m_Shader: {{fileID: 4800000, guid: {shader_guid}, type: 3}}
  m_ValidKeywords:
  - FEATURE_A
  - FEATURE_B
  - NOT_A_KEYWORD
  m_InvalidKeywords: []
  m_LightmapFlags: 4
  m_CustomRenderQueue: -1
  m_SavedProperties:
    serializedVersion: 3
    m_TexEnvs:
      _MainTex:
        m_Texture: {{fileID: 2800000, guid: {tex_guid}, type: 3}}
        m_Scale: {{x: 1, y: 1}}
        m_Offset: {{x: 0, y: 0}}
      _OldTex:
        m_Texture: {{fileID: 0}}
        m_Scale: {{x: 1, y: 1}}
        m_Offset: {{x: 0, y: 0}}
    m_Ints: {{}}
    m_Floats:
      _Width: 0.25
      _StaleFloat: 1
    m_Colors:
      _Color: {{r: 1, g: 0, b: 0, a: 1}}
"""


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ParserTests(unittest.TestCase):
    def test_properties_and_keywords(self):
        props = build_contract.parse_properties_block(SHADER_TEXT)
        self.assertEqual(
            props,
            {
                "_MainTex": "2D",
                "_Color": "Color",
                "_Width": "Range(0,1)",
                "_Mode": "Float",
                "_MainTex_ST": "Vector",
            },
        )
        self.assertEqual(
            build_contract.parse_declared_keywords(SHADER_TEXT),
            ["FEATURE_A", "FEATURE_B", "FEATURE_C", "FOG_EXP", "FOG_EXP2", "FOG_LINEAR"],
        )

    def test_shadergraph_keywords(self):
        graph = json.dumps(
            {
                "m_Type": "UnityEditor.ShaderGraph.GraphData",
                "m_Path": "Demo",
                "m_Keywords": [],
            }
        )
        prop = json.dumps(
            {
                "m_Type": "UnityEditor.ShaderGraph.Internal.Vector1ShaderProperty",
                "m_OverrideReferenceName": "_Width",
            }
        )
        ctor = json.dumps({"m_Type": "UnityEditor.ShaderGraph.PropertyNode"})
        parsed = build_contract.parse_shadergraph("\n".join([graph, prop, ctor]))
        self.assertEqual(parsed["keywords"], [])
        self.assertEqual(parsed["props"], {"_Width": {"type": "Vector1ShaderProperty", "category": "float"}})

    def test_keyword_list_parse_and_rewrite_bom_crlf(self):
        material = MATERIAL_TEMPLATE.format(shader_guid="a" * 32, tex_guid="b" * 32)
        self.assertEqual(material_audit.parse_keyword_list(material, "m_ValidKeywords"), ["FEATURE_A", "FEATURE_B", "NOT_A_KEYWORD"])
        self.assertEqual(material_audit.parse_keyword_list(material, "m_InvalidKeywords"), [])
        crlf = "\ufeff" + material.replace("\n", "\r\n")
        rewritten = material_audit.rewrite_keyword_lists(
            crlf.replace("\r\n", "\n"),
            ["FEATURE_A"],
            ["NOT_A_KEYWORD", "FEATURE_B"],
        )
        self.assertIn("  m_InvalidKeywords:\n  - NOT_A_KEYWORD\n  - FEATURE_B\n", rewritten)
        self.assertEqual(
            material_audit.parse_keyword_list(rewritten, "m_ValidKeywords"), ["FEATURE_A"]
        )
        self.assertEqual(
            material_audit.parse_keyword_list(rewritten, "m_InvalidKeywords"),
            ["NOT_A_KEYWORD", "FEATURE_B"],
        )


class SyntheticProjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        shader_dir = os.path.join(root, "Assets", "Shader")
        os.makedirs(shader_dir)
        with open(os.path.join(shader_dir, "Demo_Test.shader"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(SHADER_TEXT)
        with open(os.path.join(shader_dir, "Demo_Test.shader.meta"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("fileFormatVersion: 2\nguid: %s\n" % ("a" * 32))
        os.makedirs(os.path.join(root, "Assets", "Textures"))
        with open(os.path.join(root, "Assets", "Textures", "white.png"), "wb") as fh:
            fh.write(b"\x89PNG\r\n\x1a\n")
        with open(os.path.join(root, "Assets", "Textures", "white.png.meta"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("fileFormatVersion: 2\nguid: %s\n" % ("b" * 32))
        os.makedirs(os.path.join(root, "Assets", "Material"))
        material = MATERIAL_TEMPLATE.format(shader_guid="a" * 32, tex_guid="b" * 32)
        self.mat_path = os.path.join(root, "Assets", "Material", "TestMat.mat")
        with open(self.mat_path, "wb") as fh:
            fh.write(b"\xef\xbb\xbf" + material.replace("\n", "\r\n").encode("utf-8"))
        self.root = root
        self.contract_path = os.path.join(root, "contract.json")
        contract = {
            "schema": "test-contract/1",
            "shaders": {
                "Demo/Test": {
                    "category": "test",
                    "source_id": "test",
                    "source_sha256": None,
                    "declared_keywords": ["FEATURE_A", "FEATURE_B", "FEATURE_C"],
                    "properties": {
                        "_MainTex": {"type": "2D", "category": "tex"},
                        "_Color": {"type": "Color", "category": "color"},
                        "_Width": {"type": "Range(0,1)", "category": "float"},
                        "_Mode": {"type": "Float", "category": "float"},
                        "_MainTex_ST": {"type": "Vector", "category": "vector"},
                    },
                    "stub_only_properties": [],
                    "reference_only_properties": [],
                }
            },
        }
        with open(self.contract_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(contract, fh)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        cmd = [sys.executable, os.path.join(HERE, "material_audit.py"), "--project", self.root, "--contract", self.contract_path, *args]
        return subprocess.run(cmd, capture_output=True, text=True)

    def test_check_apply_idempotent(self):
        with open(self.mat_path, "rb") as fh:
            before = fh.read()
        self.assertTrue(before.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"\r\n", before)

        res = self.run_cli("--check")
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("kw_changes=1", res.stdout)
        self.assertIn("stale_mats=1 stale_props=2", res.stdout)
        self.assertIn("tex_refs=1/1", res.stdout)
        self.assertIn("type_mismatch=0", res.stdout)

        res = self.run_cli("--apply")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("APPLIED files=1", res.stdout)
        with open(self.mat_path, "rb") as fh:
            after = fh.read()
        self.assertTrue(after.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"\r\n", after)
        self.assertNotIn(b"\n", after.replace(b"\r\n", b""))
        text = after.decode("utf-8-sig")
        self.assertEqual(
            material_audit.parse_keyword_list(text, "m_ValidKeywords"), ["FEATURE_A", "FEATURE_B"]
        )
        self.assertEqual(
            material_audit.parse_keyword_list(text, "m_InvalidKeywords"), ["NOT_A_KEYWORD"]
        )
        # Only the two keyword blocks changed; saved properties are byte-identical.
        before_saved = before.decode("utf-8-sig").split("m_SavedProperties:", 1)[1]
        after_saved = text.split("m_SavedProperties:", 1)[1]
        self.assertEqual(before_saved, after_saved)

        res = self.run_cli("--apply")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("APPLIED files=0", res.stdout)
        with open(self.mat_path, "rb") as fh:
            self.assertEqual(fh.read(), after)
        res = self.run_cli("--check")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_error_exit(self):
        os.remove(os.path.join(self.root, "Assets", "Textures", "white.png"))
        res = self.run_cli("--check", "--out", os.path.join(self.root, "ev.json"))
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("missing_tex_files=1", res.stdout)
        with open(os.path.join(self.root, "ev.json"), encoding="utf-8") as fh:
            ev = json.load(fh)
        self.assertEqual(ev["summary"]["error_issues"], 1)
        self.assertEqual(ev["schema"], "agent41-tam05-material-audit/1")


if __name__ == "__main__":
    unittest.main()
