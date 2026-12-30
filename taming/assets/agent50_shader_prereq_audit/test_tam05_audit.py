#!/usr/bin/env python3
"""Unit tests for agent-50 tam05 audit scripts (synthetic projects, stdlib only).

Run:
  python -m unittest test_tam05_audit -v
  (from this directory, or `python test_tam05_audit.py`)
"""
from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import spine_chain_audit as spine  # noqa: E402
import tam05_shader_audit as audit  # noqa: E402

SHADERGRAPH_IMPORTER_GUID = "625f186215c104763be7675aa2d941aa"


def write(root: Path, rel: str, text: str | bytes):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        p.write_bytes(text)
    else:
        p.write_text(text, encoding="utf-8", newline="\n")
    return p


def meta(guid: str, importer: str = "ShaderImporter", extra: str = "") -> str:
    return (
        "fileFormatVersion: 2\n"
        f"guid: {guid}\n"
        f"{importer}:\n"
        "  externalObjects: {}\n"
        "  userData:\n"
        "  assetBundleName:\n"
        "  assetBundleVariant:\n"
        f"{extra}"
    )


def graph_meta(guid: str, script_guid: str = SHADERGRAPH_IMPORTER_GUID) -> str:
    return (
        "fileFormatVersion: 2\n"
        f"guid: {guid}\n"
        "ScriptedImporter:\n"
        "  internalIDToNameTable: []\n"
        "  externalObjects: {}\n"
        "  serializedVersion: 2\n"
        "  userData:\n"
        "  assetBundleName:\n"
        "  assetBundleVariant:\n"
        f"  script: {{fileID: 11500000, guid: {script_guid}, type: 3}}\n"
    )


def make_shader(name: str, extra_pragmas: str = "", body_include: str = "", extra_props: str = "") -> str:
    return f'''Shader "{name}"
{{
  Properties
  {{
    _Color ("Color", Color) = (1,1,1,1)
{extra_props}  }}
  SubShader
  {{
    Tags {{ "RenderPipeline" = "UniversalPipeline" }}
    Pass
    {{
      Name "Forward"
      CGPROGRAM
      #pragma vertex vert
      #pragma fragment frag
      #pragma target 4.5
{extra_pragmas}      ENDCG
    }}
  }}
  Fallback "Hidden/Universal Render Pipeline/FallbackError"
}}
'''


def make_stub(name: str) -> str:
    return f'''Shader "{name}" {{
Properties {{
_Color ("Color", Color) = (1,1,1,1)
}}
SubShader {{
Pass {{
}}
}}
}}
//DummyShaderTextExporter
'''


def make_mat(shader_guid: str, valid_kw=None, invalid_kw=None) -> str:
    valid_lines = "".join(f"  - {k}\n" for k in (valid_kw or []))
    invalid_lines = "".join(f"  - {k}\n" for k in (invalid_kw or []))
    return (
        "%YAML 1.1\n"
        "%TAG !u! tag:unity3d.com,2011:\n"
        "--- !u!21 &2100000\n"
        "Material:\n"
        "  m_Name: TestMat\n"
        "  m_Shader: {fileID: 4800000, guid: " + shader_guid + ", type: 3}\n"
        "  m_ValidKeywords:" + ("\n" + valid_lines if valid_kw else " []\n") +
        "  m_InvalidKeywords:" + ("\n" + invalid_lines if invalid_kw else " []\n") +
        "  m_Floats:\n    _Foo: 1\n"
        "  m_Colors:\n    _Color: {r: 1, g: 1, b: 1, a: 1}\n"
        "  m_TexEnvs:\n"
        "  - _MainTex:\n"
        "      m_Texture: {fileID: 0}\n"
    )


def make_graph_json(graph_path: str, target_type: str) -> str:
    g1 = {"m_SGVersion": 3, "m_Type": "UnityEditor.ShaderGraph.GraphData", "m_ObjectId": "g1",
          "m_Path": graph_path}
    g2 = {"m_SGVersion": 0, "m_Type": target_type, "m_ObjectId": "t1"}
    return json.dumps(g1) + "\n" + json.dumps(g2) + "\n"


class TestStubMarker(unittest.TestCase):
    def test_marker_line_only(self):
        self.assertTrue(audit.has_dummy_stub_marker('Shader "X" {}\n//DummyShaderTextExporter\n'))
        self.assertTrue(audit.has_dummy_stub_marker('  //  DummyShaderTextExporter  '))
        self.assertFalse(audit.has_dummy_stub_marker(
            '// reconstructed by agent from a DummyShaderTextExporter stub\nShader "X" {}'))
        self.assertFalse(audit.has_dummy_stub_marker('Shader "X" { /* DummyShaderTextExporter */ }'))


class TestIncludes(unittest.TestCase):
    def test_strip_comments_and_strings(self):
        src = 'A // #include "x.hlsl"\nB /* #include "y.hlsl" */ C\nD "not // comment"\n'
        stripped = audit.strip_shader_comments_and_strings(src)
        self.assertNotIn("x.hlsl", stripped)
        self.assertNotIn("y.hlsl", stripped)
        self.assertIn("A", stripped)
        self.assertIn("B", stripped)
        self.assertIn("D", stripped)
        self.assertEqual(src.count("\n"), stripped.count("\n"))

    def test_scan_include_directives_comments_and_guards(self):
        text = '''
// #include "commented_line.hlsl"
/* #include "commented_block.hlsl" */
#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
#if defined(SHADER_API_GAMECORE)
#include "Packages/com.unity.render-pipelines.gamecore/ShaderLibrary/API/GameCore.hlsl"
#elif defined(SHADER_API_PS5)
#include "Packages/com.unity.render-pipelines.ps5/ShaderLibrary/API/PSSL.hlsl"
#elif defined(SHADER_API_METAL)
#include "Packages/com.unity.render-pipelines.core/ShaderLibrary/API/Metal.hlsl"
#endif
#if defined(SHADER_API_PS4) || defined(SHADER_API_PS5)
#include "Packages/com.unity.render-pipelines.ps4/ShaderLibrary/API/PSSL.hlsl"
#endif
#ifdef HAVE_VFX_MODIFICATION
#include "Packages/com.unity.visualeffectgraph/Shaders/VFXMatricesOverride.hlsl"
#endif
#if defined(SHADER_API_METAL) && defined(HAVE_VFX_MODIFICATION)
#include "Packages/com.unity.visualeffectgraph/Shaders/VFXMatricesOverride.hlsl"
#endif
#if (defined(SHADER_API_XBOXONE))
#include "Packages/com.unity.render-pipelines.xboxone/ShaderLibrary/API/XBoxOne.hlsl"
#endif
'''
        items = audit.scan_include_directives(text)
        by_path = {}
        for it in items:
            by_path.setdefault(it["path"], []).append(it)
        self.assertNotIn("commented_line.hlsl", by_path)
        self.assertNotIn("commented_block.hlsl", by_path)
        self.assertFalse(by_path["Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"][0]["inactive_for_ios_metal"])
        self.assertTrue(by_path["Packages/com.unity.render-pipelines.gamecore/ShaderLibrary/API/GameCore.hlsl"][0]["inactive_for_ios_metal"])
        self.assertTrue(by_path["Packages/com.unity.render-pipelines.ps5/ShaderLibrary/API/PSSL.hlsl"][0]["inactive_for_ios_metal"])
        self.assertFalse(by_path["Packages/com.unity.render-pipelines.core/ShaderLibrary/API/Metal.hlsl"][0]["inactive_for_ios_metal"])
        self.assertTrue(by_path["Packages/com.unity.render-pipelines.ps4/ShaderLibrary/API/PSSL.hlsl"][0]["inactive_for_ios_metal"])
        vfx = by_path["Packages/com.unity.visualeffectgraph/Shaders/VFXMatricesOverride.hlsl"]
        self.assertEqual(len(vfx), 2)
        self.assertTrue(all(x["inactive_for_ios_metal"] for x in vfx))
        self.assertTrue(by_path["Packages/com.unity.render-pipelines.xboxone/ShaderLibrary/API/XBoxOne.hlsl"][0]["inactive_for_ios_metal"])
        # line numbers preserved
        self.assertEqual(by_path["Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"][0]["line"], 4)


class TestShaderParsing(unittest.TestCase):
    def test_parse_shader_text_and_pragmas(self):
        text = make_shader("Test/Custom", extra_pragmas='      #pragma exclude_renderers gles\n      #pragma require msaatex\n',
                           extra_props='    [Toggle] _Flag ("Flag", Float) = 0\n')
        e = audit.parse_shader_text(text, "Assets/Shader/Test_Custom.shader", "a" * 32)
        self.assertEqual(e["shader_name"], "Test/Custom")
        self.assertEqual(e["format"], "shaderlab")
        self.assertFalse(e["stub"])
        self.assertEqual(e["brace_balance"], 0)
        self.assertGreaterEqual(e["subshader_count"], 1)
        self.assertEqual(set(e["properties"]), {"_Color", "_Flag"})
        self.assertEqual([p["text"] for p in e["pragmas"] if p["text"].startswith("target")], ["target 4.5"])
        self.assertEqual(e["fallbacks"], ["Hidden/Universal Render Pipeline/FallbackError"])
        p = audit.pragma_summary([e])
        self.assertEqual(p["target_counts"], {"4.5": 1})
        self.assertTrue(any("exclude_renderers gles" in x["pragma"] for x in p["renderer_pragmas"]))
        self.assertTrue(any("require msaatex" in x["pragma"] for x in p["require_pragmas"]))
        self.assertEqual(p["metal_problems"], [])

    def test_metal_renderer_exclusion_flagged(self):
        text = make_shader("Test/Bad", extra_pragmas='      #pragma exclude_renderers gles metal\n')
        e = audit.parse_shader_text(text, "Assets/Shader/Bad.shader")
        p = audit.pragma_summary([e])
        self.assertTrue(p["metal_problems"])
        self.assertEqual(p["target_counts"], {"4.5": 1})

    def test_json_masquerade_detection(self):
        g = make_graph_json("Test/Path", "UnityEditor.Rendering.Universal.UniversalTarget")
        e = audit.parse_shader_text(g, "Assets/Shader/Bad.shader")
        self.assertEqual(e["format"], "shaderlab_json_masquerade")
        self.assertTrue(e["looks_like_json"])

    def test_graph_parsing(self):
        g = audit.parse_graph(make_graph_json("TextMeshPro/SRP", "UnityEditor.Rendering.Universal.UniversalTarget"))
        self.assertTrue(g["valid"])
        self.assertTrue(g["has_graph_data"])
        self.assertEqual(g["graph_path"], "TextMeshPro/SRP")
        self.assertEqual(g["packages_required"], ["com.unity.render-pipelines.universal", "com.unity.shadergraph"])
        hd = audit.parse_graph(make_graph_json("TextMeshPro/SRP", "UnityEditor.Rendering.HighDefinition.HDLitSubTarget"))
        self.assertIn("com.unity.render-pipelines.high-definition", hd["packages_required"])
        self.assertIn("UnityEditor.Rendering.HighDefinition.HDLitSubTarget", hd["targets"])
        self.assertFalse(audit.parse_graph("{not json").get("valid"))


class TestMetaIndex(unittest.TestCase):
    def test_duplicate_and_orphan(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write(root, "Assets/a.shader", make_shader("Test/A"))
            write(root, "Assets/a.shader.meta", meta("a" * 32))
            write(root, "Assets/b.shader", make_shader("Test/B"))
            write(root, "Assets/b.shader.meta", meta("a" * 32))  # duplicate GUID
            write(root, "Assets/orphan.shader.meta", meta("b" * 32))  # orphan
            idx = audit.build_meta_index(root)
            self.assertEqual(len(idx["dup_guids"]), 1)
            self.assertEqual(idx["dup_guids"][0]["guid"], "a" * 32)
            self.assertEqual(idx["orphan_metas"], ["Assets/orphan.shader.meta"])
            self.assertEqual(idx["guid_to_rel"]["a" * 32], "Assets/a.shader")


class TestIncludeClosure(unittest.TestCase):
    def _project(self, root: Path, with_a=True, with_b=True, inactive_gc=True):
        write(root, "Assets/Shader/A.shader", make_shader("Test/A", body_include=""))
        # seed shader includes package A and local include
        sh = root / "Assets/Shader/A.shader"
        sh.write_text(
            sh.read_text(encoding="utf-8").replace(
                '      #pragma target 4.5\n',
                '      #pragma target 4.5\n'
                '      #include "Packages/com.example.pkg/ShaderLibrary/A.hlsl"\n'
                '      #include "../CGIncludes/Local.hlsl"\n'),
            encoding="utf-8")
        write(root, "Assets/CGIncludes/Local.hlsl",
              '#include "Packages/com.example.pkg/ShaderLibrary/B.hlsl"\n')
        if with_a:
            body = '#include "Packages/com.example.pkg/ShaderLibrary/B.hlsl"\n'
            if inactive_gc:
                body += ('#if defined(SHADER_API_GAMECORE)\n'
                         '#include "Packages/com.unity.render-pipelines.gamecore/ShaderLibrary/API/GameCore.hlsl"\n'
                         '#endif\n')
            write(root, "Packages/com.example.pkg/ShaderLibrary/A.hlsl", body)
            write(root, "Packages/com.example.pkg/package.json", '{"name":"com.example.pkg","version":"1.0.0"}')
        if with_b:
            write(root, "Packages/com.example.pkg/ShaderLibrary/B.hlsl", "// leaf\n")
            write(root, "Packages/com.example.pkg/package.json", '{"name":"com.example.pkg","version":"1.0.0"}')

    def test_embedded_package_and_inactive_guard(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._project(root)
            closure = audit.resolve_include_closure(root, ["Assets/Shader/A.shader"])
            self.assertEqual(closure["unresolved_unique"], [])
            pt = closure["package_totals"]
            self.assertEqual(pt["com.example.pkg"]["count"], 3)  # A direct, Local->B, A->B (unique key per from)
            self.assertEqual(pt["com.example.pkg"]["unresolved_includes"], 0)
            self.assertEqual(pt["com.example.pkg"]["package_file_count"], 2)
            self.assertTrue(pt["com.example.pkg"]["embedded_dir"])
            pr = closure["per_root"]["Assets/Shader/A.shader"]
            self.assertEqual(pr["package_files"], [
                "Packages/com.example.pkg/ShaderLibrary/A.hlsl",
                "Packages/com.example.pkg/ShaderLibrary/B.hlsl",
            ])
            # inactive gamecore branch not visited and not reported unresolved
            self.assertEqual(pr["inactive_includes"][0]["include"],
                             "Packages/com.unity.render-pipelines.gamecore/ShaderLibrary/API/GameCore.hlsl")
            self.assertNotIn("com.unity.render-pipelines.gamecore", pt)

    def test_missing_file_inside_embedded_dir_is_unresolved(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._project(root, with_b=True)
            (root / "Packages/com.example.pkg/ShaderLibrary/B.hlsl").unlink()
            closure = audit.resolve_include_closure(root, ["Assets/Shader/A.shader"])
            un = closure["unresolved_unique"]
            # B.hlsl is included from two files (Local.hlsl and A.hlsl) -> two (from, include) records
            self.assertEqual(len(un), 2)
            self.assertTrue(all(u["include"] == "Packages/com.example.pkg/ShaderLibrary/B.hlsl" for u in un))
            self.assertEqual({u["from"] for u in un},
                             {"Assets/CGIncludes/Local.hlsl", "Packages/com.example.pkg/ShaderLibrary/A.hlsl"})
            self.assertTrue(all("embedded package directory exists but include file is missing" in u.get("reason", "")
                                for u in un))
            self.assertEqual(closure["package_totals"]["com.example.pkg"]["unresolved_includes"], 2)

    def test_manifest_declared_unverified_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._project(root, with_a=False, with_b=False)
            write(root, "Packages/manifest.json", json.dumps({
                "dependencies": {"com.example.pkg": "1.0.0", "com.unity.modules.physics": "1.0.0"}}))
            closure = audit.resolve_include_closure(root, ["Assets/Shader/A.shader"])
            self.assertEqual(closure["unresolved_unique"], [])
            pt = closure["package_totals"]["com.example.pkg"]
            self.assertTrue(pt["declared_in_manifest"])
            self.assertEqual(pt["manifest_version"], "1.0.0")
            self.assertTrue(pt["resolved"])
            self.assertEqual(pt["package_file_count"], 0)


class TestOverlay(unittest.TestCase):
    def _custom_project(self, root: Path, shader_text: str, mat_extra=None, extra_shader=False):
        write(root, "Assets/Shader/Test_Custom.shader", shader_text)
        write(root, "Assets/Shader/Test_Custom.shader.meta", meta("1" * 32))
        write(root, "Assets/Mats/TestMat.mat", make_mat("1" * 32, **(mat_extra or {})))
        write(root, "Assets/Mats/TestMat.mat.meta", meta("2" * 32, "NativeFormatImporter"))
        if extra_shader:
            write(root, "Assets/Shader/Extra.shader", make_shader("Test/Extra"))
            write(root, "Assets/Shader/Extra.shader.meta", meta("1" * 32))
        write(root, "Packages/manifest.json", json.dumps({"dependencies": {}}))

    def test_overlay_custom_pass(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "base"
            cand = Path(td) / "cand"
            self._custom_project(base, make_stub("Test/Custom"))
            self._custom_project(cand, make_shader("Test/Custom"))
            res, status = audit.verify_overlay(base, cand, None, False)
            self.assertEqual(status, "PASS")
            s = res["summary"]
            self.assertEqual(s["structural_error_count"], 0)
            self.assertEqual(s["unresolved_local_includes"], 0)
            self.assertEqual(s["unresolved_package_includes"], 0)
            self.assertEqual(s["missing_packages"], 0)
            self.assertEqual(s["candidate_logical_total"], 1)
            self.assertEqual(s["candidate_logical_shaderlab"], 1)
            self.assertEqual(s["candidate_stub_count"], 0)
            self.assertEqual(s["candidate_materials"], 1)
            self.assertEqual(s["candidate_materials_resolved_non_stub"], 1)
            self.assertEqual(s["status_detail"], {"structural": "PASS", "compile_prereqs": "PASS"})
            rec = res["logical_shaders"][0]
            self.assertTrue(rec["checks"]["guid_preserved"])
            self.assertTrue(rec["checks"]["shader_name_matches"])
            self.assertEqual(rec["provenance"]["category"], "custom")

    def test_overlay_stub_left_fails(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "base"
            cand = Path(td) / "cand"
            self._custom_project(base, make_stub("Test/Custom"))
            self._custom_project(cand, make_stub("Test/Custom"))
            res, status = audit.verify_overlay(base, cand, None, False)
            self.assertEqual(status, "FAIL")
            self.assertTrue(any("DummyShaderTextExporter stub marker still present" in e
                                for e in res["structural_errors"]))

    def test_overlay_duplicate_guid_and_orphan_meta_fail(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "base"
            cand = Path(td) / "cand"
            self._custom_project(base, make_stub("Test/Custom"))
            self._custom_project(cand, make_shader("Test/Custom"), extra_shader=True)
            write(cand, "Assets/orphan.shader.meta", meta("9" * 32))
            res, status = audit.verify_overlay(base, cand, None, False)
            self.assertEqual(status, "FAIL")
            self.assertTrue(any("duplicate meta GUID" in e for e in res["structural_errors"]))
            self.assertTrue(any("orphan .meta" in e for e in res["structural_errors"]))

    def test_overlay_material_keyword_fix(self):
        gap = "Assets/Resources/fonts & materials/LiberationSans SDF - Metalic Green.mat"
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "base"
            cand = Path(td) / "cand"
            self._custom_project(base, make_stub("Test/Custom"))
            self._custom_project(cand, make_shader("Test/Custom"))
            write(base, gap, make_mat("1" * 32, invalid_kw=["OUTLINE_ON"]))
            write(cand, gap, make_mat("1" * 32, valid_kw=["BEVEL_ON"], invalid_kw=["OUTLINE_ON"]))
            res, status = audit.verify_overlay(base, cand, None, True)
            self.assertEqual(status, "PASS")
            self.assertTrue(res["summary"]["material_keyword_fix_present"])
            kw = res["materials"]["keyword_fix"]
            self.assertTrue(kw["exists"])
            self.assertTrue(kw["fix_present"])
            # now without fix -> structural error
            write(cand, gap, make_mat("1" * 32, valid_kw=["OUTLINE_ON"], invalid_kw=[]))
            res2, status2 = audit.verify_overlay(base, cand, None, True)
            self.assertEqual(status2, "FAIL")
            self.assertFalse(res2["summary"]["material_keyword_fix_present"])
            self.assertTrue(any("OUTLINE_ON keyword fix missing" in e for e in res2["structural_errors"]))

    def test_overlay_unresolved_local_include_and_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "base"
            cand = Path(td) / "cand"
            self._custom_project(base, make_stub("Test/Custom"))
            txt = make_shader("Test/Custom").replace(
                "      #pragma target 4.5\n",
                '      #pragma target 4.5\n      #include "Missing.hlsl"\n').replace(
                '  Fallback "Hidden/Universal Render Pipeline/FallbackError"\n', '')
            txt = txt.replace("  }\n}\n", '  }\n  Fallback "Missing/Fallback"\n}\n', 1)
            self._custom_project(cand, txt)
            res, status = audit.verify_overlay(base, cand, None, False)
            self.assertEqual(status, "FAIL")
            self.assertEqual(res["summary"]["unresolved_local_includes"], 1)
            self.assertEqual(res["summary"]["fallback_unresolved_count"], 1)
            self.assertTrue(any("unresolved local shader include" in e for e in res["structural_errors"]))
            self.assertTrue(any("unresolved Fallback shader name" in e for e in res["structural_errors"]))

    def _graph_pair(self, graph_rel="Assets/Shader/TMP_SDF-URP Lit.shadergraph",
                    script_guid=SHADERGRAPH_IMPORTER_GUID, graph_path="TextMeshPro/SRP",
                    target="UnityEditor.Rendering.Universal.UniversalTarget"):
        td = tempfile.TemporaryDirectory()
        base = Path(td.name) / "base"
        cand = Path(td.name) / "cand"
        for root, is_cand in ((base, False), (cand, True)):
            if not is_cand:
                write(root, "Assets/Shader/TMP_SDF-URP Lit.shader", make_stub("TextMeshPro/SRP/TMP_SDF-URP Lit"))
                write(root, "Assets/Shader/TMP_SDF-URP Lit.shader.meta", meta("3" * 32))
            else:
                write(root, graph_rel, make_graph_json(graph_path, target))
                write(root, graph_rel + ".meta", graph_meta("3" * 32, script_guid))
            write(root, "Assets/Mats/SRP.mat", make_mat("3" * 32))
            write(root, "Packages/manifest.json", json.dumps({"dependencies": {}}))
        return td, base, cand

    def test_overlay_shadergraph_name_contract_ok(self):
        td, base, cand = self._graph_pair()
        with td:
            res, status = audit.verify_overlay(base, cand, None, False)
            self.assertEqual(status, "STRUCTURAL_PASS_PREREQ_BLOCKED")
            s = res["summary"]
            self.assertEqual(s["structural_error_count"], 0)
            self.assertEqual(s["graph_name_contract_mismatches"], 0)
            self.assertEqual(s["candidate_logical_shadergraph"], 1)
            self.assertEqual(s["candidate_materials_resolved_non_stub"], 1)
            self.assertEqual(s["missing_packages"], 2)
            self.assertIn("com.unity.shadergraph", res["package_prereqs"]["issues"][0] + res["package_prereqs"]["issues"][1])
            rec = res["logical_shaders"][0]
            self.assertEqual(rec["graph_generated_shader_name"], "TextMeshPro/SRP/TMP_SDF-URP Lit")
            self.assertTrue(rec["checks"]["graph_generated_name_matches_stub"])
            self.assertTrue(rec["checks"]["shadergraph_meta_importer"])
            self.assertEqual(rec["provenance"]["category"], "tmp_srp_graph")
            # exit code 2 with --check semantics: structural pass, prereqs blocked
            self.assertEqual(s["status_detail"], {"structural": "PASS", "compile_prereqs": "BLOCKED"})

    def test_overlay_shadergraph_flattened_name_is_warning(self):
        td, base, cand = self._graph_pair(
            graph_rel="Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shadergraph")
        with td:
            res, status = audit.verify_overlay(base, cand, None, False)
            self.assertEqual(status, "STRUCTURAL_PASS_PREREQ_BLOCKED")
            self.assertEqual(res["summary"]["graph_name_contract_mismatches"], 1)
            rec = res["logical_shaders"][0]
            self.assertEqual(rec["graph_generated_shader_name"],
                             "TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-URP Lit")
            self.assertFalse(rec["checks"]["graph_generated_name_matches_stub"])
            self.assertTrue(any("graph filename must match original TMP graph name" in w for w in res["warnings"]))

    def test_overlay_shadergraph_bad_meta_importer_fails(self):
        td, base, cand = self._graph_pair(script_guid="f" * 32)
        with td:
            res, status = audit.verify_overlay(base, cand, None, False)
            self.assertEqual(status, "FAIL")
            self.assertTrue(any("shadergraph .meta must use ScriptedImporter" in e
                                for e in res["structural_errors"]))

    def test_overlay_graph_json_in_shader_file_fails(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "base"
            cand = Path(td) / "cand"
            write(base, "Assets/Shader/Test_Custom.shader", make_stub("Test/Custom"))
            write(base, "Assets/Shader/Test_Custom.shader.meta", meta("1" * 32))
            write(cand, "Assets/Shader/Test_Custom.shader", make_graph_json("Test", "UnityEditor.ShaderGraph.GraphData"))
            write(cand, "Assets/Shader/Test_Custom.shader.meta", meta("1" * 32))
            write(cand, "Packages/manifest.json", json.dumps({"dependencies": {}}))
            res, status = audit.verify_overlay(base, cand, None, False)
            self.assertEqual(status, "FAIL")
            self.assertTrue(any("ShaderGraph JSON placed in a .shader file" in e
                                for e in res["structural_errors"]))


class TestPrereq(unittest.TestCase):
    def _project(self, root: Path, embedded=True):
        write(root, "ProjectSettings/ProjectVersion.txt", "m_EditorVersion: 6000.0.85f1\n")
        txt = make_shader("Test/Custom", extra_pragmas='      #pragma exclude_renderers gles3 glcore\n',
                           body_include="").replace(
            "      #pragma target 4.5\n",
            '      #pragma target 4.5\n      #include "Packages/com.example.pkg/ShaderLibrary/A.hlsl"\n')
        write(root, "Assets/Shader/Test_Custom.shader", txt)
        write(root, "Assets/Shader/Test_Custom.shader.meta", meta("1" * 32))
        write(root, "Packages/manifest.json", json.dumps({"dependencies": {}}))
        if embedded:
            write(root, "Packages/com.example.pkg/package.json", '{"name":"com.example.pkg","version":"1.0.0"}')
            write(root, "Packages/com.example.pkg/ShaderLibrary/A.hlsl",
                  '#if defined(SHADER_API_GAMECORE)\n'
                  '#include "Packages/com.unity.render-pipelines.gamecore/ShaderLibrary/API/GameCore.hlsl"\n'
                  '#endif\n')

    def test_prereq_blocked_missing_package_then_pass_when_embedded(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._project(root, embedded=False)
            res, status = audit.audit_prereqs(root, None)
            self.assertEqual(status, "BLOCKED")
            self.assertIn("com.example.pkg", res["summary"]["missing_packages"])
            self.assertEqual(res["summary"]["project_unresolved_includes"], 1)
            self.assertEqual(res["summary"]["project_stub_count"], 0)
            self.assertTrue(any("required UPM package" in b for b in res["blockers"]))
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._project(root, embedded=True)
            res, status = audit.audit_prereqs(root, None)
            self.assertEqual(status, "PASS", msg=str(res["blockers"]))
            self.assertEqual(res["summary"]["blocker_count"], 0)
            self.assertEqual(res["summary"]["project_unresolved_includes"], 0)
            self.assertEqual(res["summary"]["missing_packages"], [])
            # inactive gamecore include must not be reported unresolved
            self.assertEqual(res["project_include_closure"]["unresolved_unique"], [])
            pts = res["project_include_closure"]["package_totals"]
            self.assertEqual(pts["com.example.pkg"]["unresolved_includes"], 0)

    def test_prereq_wrong_editor_version_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._project(root, embedded=True)
            write(root, "ProjectSettings/ProjectVersion.txt", "m_EditorVersion: 2022.3.10f1\n")
            res, status = audit.audit_prereqs(root, None)
            self.assertEqual(status, "BLOCKED")
            self.assertTrue(any("editor version" in b for b in res["blockers"]))


def png_header(width: int, height: int) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + struct.pack(">II", width, height)


class TestSpineParsing(unittest.TestCase):
    def test_parse_atlas_text(self):
        text = (
            "spineboy.png\n"
            "size: 256,128\n"
            "filter: Linear,Linear\n"
            "pma: true\n"
            "regionA\n"
            "bounds: 10, 20, 30, 40\n"
            "regionB\n"
            "bounds: 0,0,5,5\n"
            "rotate: 90\n"
        )
        parsed = spine.parse_atlas_text(text)
        self.assertEqual(parsed["errors"], [])
        self.assertEqual(len(parsed["pages"]), 1)
        page = parsed["pages"][0]
        self.assertEqual(page["name"], "spineboy.png")
        self.assertEqual(page["size"], [256, 128])
        self.assertEqual(page["pma"], "true")
        self.assertEqual(len(page["regions"]), 2)
        self.assertEqual(page["regions"][0]["bounds"], [10, 20, 30, 40])
        self.assertEqual(page["regions"][1]["rotate"], "90")

    def test_parse_atlas_errors(self):
        parsed = spine.parse_atlas_text("page.png\nregionA\nbounds: 1,2,3,4\n")
        self.assertTrue(any("has no size" in e for e in parsed["errors"]))
        parsed2 = spine.parse_atlas_text("page.png\nsize: 10,10\nregionA\n")
        self.assertTrue(any("has no bounds" in e for e in parsed2["errors"]))

    def test_parse_png_size_and_meta(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            png = write(root, "T.png", png_header(2048, 265))
            self.assertEqual(spine.parse_png_size(png), (2048, 265))
            bad = write(root, "bad.png", b"not a png at all, definitely not")
            self.assertIsNone(spine.parse_png_size(bad))
            m = write(root, "T.png.meta",
                      "fileFormatVersion: 2\nguid: " + "a" * 32 + "\nTextureImporter:\n"
                      "  maxTextureSize: 2048\n  enableMipMap: 0\n  wrapU: 0\n  wrapV: 1\n")
            meta_parsed = spine.parse_png_meta(m)
            self.assertEqual(meta_parsed["maxTextureSize"], 2048)
            self.assertEqual(meta_parsed["maxTextureSizes"], [2048])
            self.assertEqual(meta_parsed["wrap"], [0, 1])
            self.assertEqual(meta_parsed["enableMipMap"], 0)

    def test_parse_skeleton_json(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            idx = {"rel_to_guid": {"Assets/S.json": "b" * 32}}
            p = write(root, "Assets/S.json", json.dumps({
                "skeleton": {"spine": "4.2.43", "hash": "h", "images": "./"},
                "bones": [{"name": "root"}],
                "slots": [],
                "skins": [{"name": "default"}],
                "animations": {"idle": {}},
                "events": [],
            }))
            info, issues = spine.parse_skeleton_json(p, "Assets/S.json", idx)
            self.assertEqual(issues, [])
            self.assertTrue(info["valid"])
            self.assertEqual(info["spine_version"], "4.2.43")
            self.assertEqual(info["counts"]["bones"], 1)
            self.assertEqual(info["counts"]["skins"], 1)
            self.assertEqual(info["counts"]["animations"], 1)
            self.assertEqual(info["skin_names"], ["default"])
            bad = write(root, "Assets/Bad.json", json.dumps({
                "skeleton": {"spine": "3.8.0"}, "bones": []}))
            info2, issues2 = spine.parse_skeleton_json(bad, "Assets/Bad.json", idx)
            self.assertTrue(any("!= 4.2.x" in i for i in issues2))
            self.assertTrue(any("zero bones" in i for i in issues2))


class TestSpineChainFixture(unittest.TestCase):
    """Minimal synthetic Spine chain: shader -> material -> atlas -> png -> skeleton."""

    G_SKEL = "10000000000000000000000000000001"
    G_ATLAS = "10000000000000000000000000000002"
    G_ATLAS_TXT = "10000000000000000000000000000003"
    G_JSON = "10000000000000000000000000000004"
    G_PNG = "10000000000000000000000000000005"
    G_MAT = "10000000000000000000000000000006"
    G_SHADER = "10000000000000000000000000000007"
    G_SCRIPT = "10000000000000000000000000000008"

    def _build(self, root: Path, mat_shader_guid=None, png_present=True, stub_shader=False):
        mat_shader_guid = mat_shader_guid or self.G_SHADER
        shader_text = (
            make_shader("Spine/Skeleton", extra_pragmas="      #pragma target 3.0\n")
            if not stub_shader else make_stub("Spine/Skeleton")
        )
        write(root, "Assets/Shader/Spine_Skeleton.shader", shader_text)
        write(root, "Assets/Shader/Spine_Skeleton.shader.meta", meta(self.G_SHADER, "ShaderImporter"))
        if mat_shader_guid != self.G_SHADER:
            # extra non-spine shader referenced by broken material
            write(root, "Assets/Shader/Other.shader", make_shader("Other/Unlit"))
            write(root, "Assets/Shader/Other.shader.meta", meta(mat_shader_guid, "ShaderImporter"))
        write(root, "Assets/Texture2D/spineboy.png", png_header(256, 128) if png_present else b"broken")
        write(root, "Assets/Texture2D/spineboy.png.meta",
              "fileFormatVersion: 2\nguid: " + self.G_PNG + "\nTextureImporter:\n"
              "  maxTextureSize: 2048\n  enableMipMap: 0\n  wrapU: 1\n  wrapV: 1\n")
        write(root, "Assets/Material/spineboy_Material.mat",
              "%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\nMaterial:\n"
              "  m_Shader: {fileID: 4800000, guid: " + mat_shader_guid + ", type: 3}\n"
              "  m_InvalidKeywords: []\n"
              "  m_TexEnvs:\n  - _MainTex:\n"
              "      m_Texture: {fileID: 2800000, guid: " + self.G_PNG + ", type: 3}\n")
        write(root, "Assets/Material/spineboy_Material.mat.meta", meta(self.G_MAT, "NativeFormatImporter"))
        write(root, "Assets/TextAsset/spineboy.atlas.txt",
              "spineboy.png\nsize: 256,128\nfilter: Linear,Linear\npma: true\nregionA\nbounds: 10,20,30,40\n")
        write(root, "Assets/TextAsset/spineboy.atlas.txt.meta", meta(self.G_ATLAS_TXT, "TextScriptImporter"))
        write(root, "Assets/TextAsset/spineboy.json", json.dumps({
            "skeleton": {"spine": "4.2.43", "hash": "h", "images": "./"},
            "bones": [{"name": "root"}], "slots": [], "skins": [{"name": "default"}],
            "animations": {"idle": {}}, "events": []}))
        write(root, "Assets/TextAsset/spineboy.json.meta", meta(self.G_JSON, "TextScriptImporter"))
        write(root, "Assets/MonoBehaviour/spineboy_Atlas.asset",
              "%YAML 1.1\n--- !u!114 &11400000\nMonoBehaviour:\n"
              "  m_Script: {fileID: 11500000, guid: " + self.G_SCRIPT + ", type: 3}\n"
              "  atlasFile: {fileID: 4900000, guid: " + self.G_ATLAS_TXT + ", type: 3}\n"
              "  materials:\n  - {fileID: 2100000, guid: " + self.G_MAT + ", type: 2}\n")
        write(root, "Assets/MonoBehaviour/spineboy_Atlas.asset.meta", meta(self.G_ATLAS, "NativeFormatImporter"))
        write(root, "Assets/MonoBehaviour/spineboy_SkeletonData.asset",
              "%YAML 1.1\n--- !u!114 &11400000\nMonoBehaviour:\n"
              "  m_Script: {fileID: 11500000, guid: " + self.G_SCRIPT + ", type: 3}\n"
              "  atlasAssets:\n  - {fileID: 11400000, guid: " + self.G_ATLAS + ", type: 2}\n"
              "  skeletonJSON: {fileID: 4900000, guid: " + self.G_JSON + ", type: 3}\n"
              "  blendModeMaterials:\n    requiresBlendModeMaterials: 0\n")
        write(root, "Assets/MonoBehaviour/spineboy_SkeletonData.asset.meta", meta(self.G_SKEL, "NativeFormatImporter"))
        write(root, "Assets/Plugins/spine-unity.dll.meta", meta(self.G_SCRIPT, "PluginImporter"))
        write(root, "Assets/Plugins/spine-unity.dll", b"MZ-placeholder-not-a-real-dll")
        write(root, "Assets/Scenes/Test.unity",
              "%YAML 1.1\n--- !u!1 &1\nGameObject:\n  m_Name: Holder\n"
              "  skeletonDataAsset: {fileID: 11400000, guid: " + self.G_SKEL + ", type: 2}\n")

    def test_spine_chain_pass(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build(root)
            res, status = spine.audit_spine_chain(root, None)
            self.assertEqual(status, "PASS", msg=str(res["chain_errors"]))
            s = res["summary"]
            self.assertEqual(s["spine_shaders_total"], 1)
            self.assertEqual(s["spine_shaders_non_stub"], 1)
            self.assertEqual(s["skeleton_data_assets"], 1)
            self.assertEqual(s["atlas_assets"], 1)
            self.assertEqual(s["atlas_pages"], 1)
            self.assertEqual(s["atlas_regions"], 1)
            self.assertEqual(s["spine_materials_total"], 1)
            self.assertEqual(s["spine_materials_bound_to_atlas"], 1)
            self.assertEqual(s["chain_error_count"], 0)
            self.assertEqual(s["shader_blocker_count"], 0)
            self.assertEqual(s["scene_skeletonDataAsset_field_refs"], 1)
            sdata = res["skeleton_data_assets"][0]
            self.assertEqual(sdata["skeleton"]["spine_version"], "4.2.43")
            self.assertEqual(sdata["blend_mode_materials"]["requires"], 0)

    def test_spine_chain_stub_shader_blocks_shader_but_chain_passes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build(root, stub_shader=True)
            res, status = spine.audit_spine_chain(root, None)
            self.assertEqual(status, "CHAIN_PASS_SHADER_BLOCKED")
            self.assertEqual(res["summary"]["chain_error_count"], 0)
            self.assertTrue(any("DummyShaderTextExporter stub" in b for b in res["shader_blockers"]))

    def test_spine_chain_missing_png_is_chain_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build(root, png_present=False)
            (root / "Assets/Texture2D/spineboy.png").unlink()
            res, status = spine.audit_spine_chain(root, None)
            self.assertEqual(status, "FAIL")
            self.assertTrue(any("atlas page PNG 'spineboy.png' not found" in e for e in res["chain_errors"]))

    def test_spine_chain_non_spine_material_is_chain_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build(root, mat_shader_guid="20000000000000000000000000000009")
            res, status = spine.audit_spine_chain(root, None)
            self.assertEqual(status, "FAIL")
            self.assertTrue(any("is not a Spine shader" in e for e in res["chain_errors"]))

    def test_spine_chain_duplicate_texture_bytes_is_only_warning(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build(root)
            # duplicate PNG asset with same bytes; material binds the duplicate
            write(root, "Assets/Texture2D/spineboy_0.png", png_header(256, 128))
            g_dup = "1000000000000000000000000000000a"
            write(root, "Assets/Texture2D/spineboy_0.png.meta",
                  "fileFormatVersion: 2\nguid: " + g_dup + "\nTextureImporter:\n  maxTextureSize: 2048\n"
                  "  enableMipMap: 0\n  wrapU: 1\n  wrapV: 1\n")
            m = root / "Assets/Material/spineboy_Material.mat"
            m.write_text(m.read_text(encoding="utf-8").replace(self.G_PNG, g_dup), encoding="utf-8")
            res, status = spine.audit_spine_chain(root, None)
            self.assertEqual(status, "PASS", msg=str(res["chain_errors"]))
            self.assertTrue(any("byte-identical duplicate" in w for w in res["warnings"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
