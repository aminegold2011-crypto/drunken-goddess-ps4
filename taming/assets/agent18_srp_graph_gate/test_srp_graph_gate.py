#!/usr/bin/env python3
"""Synthetic-fixture unit tests for srp_graph_gate.py (stdlib unittest only, no network).

Run from anywhere:
    python -m unittest discover -s taming/assets/agent18_srp_graph_gate -p "test_*.py" -v
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import srp_graph_gate as gate  # noqa: E402


def oid(n: int) -> str:
    return "%032x" % n


GRAPH_GUID = "a1" * 16
CLASSIC_SHADER_GUID = "b2" * 16
CLASSIC_MAT_GUID = "c3" * 16
FONT_GUID = "d4" * 16
TMP_DLL_GUID = "e5" * 16
SCENE_GUID = "f6" * 16
MAT_GUID = "17" * 16
UNITY_META = "fileFormatVersion: 2\nguid: %s\n"


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_with_meta(root: Path, rel: str, text: str, guid: str, binary: bool = False):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if binary:
        p.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)
    else:
        write(p, text)
    write(root / (rel + ".meta"), UNITY_META % guid)


def make_graph_objects(
    target_type="UnityEditor.Rendering.Universal.ShaderGraph.UniversalTarget",
    subtarget_type="UnityEditor.Rendering.Universal.ShaderGraph.UniversalLitSubTarget",
    extra_props=2,
):
    props = [{
        "m_SGVersion": 0,
        "m_Type": "UnityEditor.ShaderGraph.Internal.Vector4ShaderProperty",
        "m_ObjectId": oid(4),
        "m_Name": "_Foo",
        "m_DefaultReferenceName": "Vector4_AAAA",
        "m_OverrideReferenceName": "_Foo",
        "m_Value": {"x": 1.0, "y": 1.0, "z": 0.0, "w": 0.0},
    }]
    prop_refs = [{"m_Id": oid(4)}]
    if extra_props >= 2:
        props.append({
            "m_SGVersion": 0,
            "m_Type": "UnityEditor.ShaderGraph.Internal.Vector4ShaderProperty",
            "m_ObjectId": oid(5),
            "m_Name": "_Face_ST",
            "m_DefaultReferenceName": "Vector4_BBBB",
            "m_OverrideReferenceName": "_Face_ST",
            "m_Value": {"x": 2.0, "y": 2.0, "z": 0.0, "w": 0.0},
        })
        prop_refs.append({"m_Id": oid(5)})
    graph = {
        "m_SGVersion": 3,
        "m_Type": "UnityEditor.ShaderGraph.GraphData",
        "m_ObjectId": oid(1),
        "m_ActiveTargets": [{"m_Id": oid(2)}],
        "m_Nodes": [],
        "m_Edges": [],
        "m_Properties": prop_refs,
        "m_GroupDatas": [],
        "m_StickyNoteDatas": [],
        "m_Path": "Test/SRP",
    }
    target = {
        "m_SGVersion": 1,
        "m_Type": target_type,
        "m_ObjectId": oid(2),
        "m_ActiveSubTarget": {"m_Id": oid(3)},
        "m_CustomEditorGUI": "",
    }
    subtarget = {"m_SGVersion": 1, "m_Type": subtarget_type, "m_ObjectId": oid(3)}
    return [graph, target, subtarget] + props


def graph_text(objs) -> str:
    return "\n".join(json.dumps(o, separators=(",", ":")) for o in objs) + "\n"


def make_safe_project(root: Path, graph_objs=None, extra_files=None, with_tmp=True,
                      with_runtime_prefab=False):
    objs = graph_objs if graph_objs is not None else make_graph_objects()
    write_with_meta(root, "Assets/Shader/Test.shadergraph", graph_text(objs), GRAPH_GUID)
    write_with_meta(root, "Assets/Shader/Classic.shader",
                    'Shader "Test/Classic" {\n  SubShader { Pass { } }\n}\n',
                    CLASSIC_SHADER_GUID)
    write_with_meta(root, "Assets/Resources/GraphMat.mat", """%%YAML 1.1
--- !u!21 &2100000
Material:
  m_Name: GraphMat
  m_Shader: {fileID: -6465566751694194690, guid: %s, type: 3}
  m_SavedProperties:
    serializedVersion: 3
    m_TexEnvs:
      _Foo:
        m_Texture: {fileID: 0}
""" % GRAPH_GUID, MAT_GUID)
    if with_tmp:
        write_with_meta(root, "Assets/Plugins/Unity.TextMeshPro.dll", "", TMP_DLL_GUID, binary=True)
        write_with_meta(root, "Assets/Resources/fonts/DefaultFont.asset", """%%YAML 1.1
--- !u!114 &11400000
MonoBehaviour:
  m_Name: DefaultFont
  m_Material: {fileID: 2100000, guid: %s, type: 2}
""" % CLASSIC_MAT_GUID, FONT_GUID)
        write_with_meta(root, "Assets/Resources/fonts/DefaultFontMat.mat", """%%YAML 1.1
--- !u!21 &2100000
Material:
  m_Name: DefaultFontMat
  m_Shader: {fileID: 4800000, guid: %s, type: 3}
""" % CLASSIC_SHADER_GUID, CLASSIC_MAT_GUID)
        write_with_meta(root, "Assets/Resources/TMP Settings.asset", """%%YAML 1.1
--- !u!114 &11400000
MonoBehaviour:
  m_Name: TMP Settings
  m_defaultFontAsset: {fileID: 11400000, guid: %s, type: 2}
  m_defaultSpriteAsset: {fileID: 0}
""" % FONT_GUID, "9a" * 16)
    else:
        # still avoid TMP-settings missing check for tests that only inspect other slices
        write_with_meta(root, "Assets/Plugins/Unity.TextMeshPro.dll", "", TMP_DLL_GUID, binary=True)

    write_with_meta(root, "Assets/Scenes/Main.unity",
                    "%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!1 &1\nGameObject:\n  m_Name: Main\n",
                    SCENE_GUID)
    write(root / "ProjectSettings/EditorBuildSettings.asset", """%%YAML 1.1
%%TAG !u! tag:unity3d.com,2011:
--- !u!1045 &1
EditorBuildSettings:
  m_Scenes:
  - enabled: 1
    path: Assets/Scenes/Main.unity
    guid: %s
""" % SCENE_GUID)
    write(root / "Packages/manifest.json", json.dumps({"dependencies": {}}))
    write_with_meta(root, "Assets/Scripts/Loader.cs",
                    "using UnityEngine;\nclass Loader { object f(string path) { return Resources.Load<Sprite>(path); } }\n",
                    "ab" * 16)
    if with_runtime_prefab:
        write_with_meta(root, "Assets/Prefabs/UseMat.prefab", """%%YAML 1.1
--- !u!1 &100
GameObject:
  m_Name: UseMat
--- !u!23 &200
MeshRenderer:
  m_Materials:
  - {fileID: 2100000, guid: %s, type: 2}
""" % MAT_GUID, "cd" * 16)
    for rel, text, guid in (extra_files or []):
        write_with_meta(root, rel, text, guid)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="srp_gate_test_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_multi_json_parser_bom_and_error(self):
        objects, err = gate.parse_shadergraph_stream("\ufeff\n {\"a\":1}{\"b\":2}\n")
        self.assertIsNone(err)
        self.assertEqual(objects, [{"a": 1}, {"b": 2}])
        _, err2 = gate.parse_shadergraph_stream("")
        self.assertIsNotNone(err2)
        _, err3 = gate.parse_shadergraph_stream('{"a":1} {"broken"')
        self.assertIsNotNone(err3)

    def test_safe_fixture_end_to_end_and_cli_strict_zero(self):
        make_safe_project(self.tmp)
        report = gate.run_audit(self.tmp, label="safe_fixture")
        self.assertEqual(report["verdict"], "RUNTIME_SAFE_TO_DEFER")
        self.assertTrue(report["summary"]["defer_safe"])
        self.assertEqual(report["summary"]["check_counts"]["FAIL"], 0)
        self.assertEqual(len(report["graphs"]), 1)
        g = report["graphs"][0]
        self.assertEqual(g["guid"], GRAPH_GUID)
        self.assertEqual(g["structural"]["errors"], [])
        self.assertEqual(g["counts"]["properties"], 2)
        self.assertEqual(g["targets"][0]["pipeline"], "urp")
        self.assertEqual(g["provenance"]["generated_shader_name"], "Test/SRP/Test")
        self.assertFalse(g["runtime"]["reachable"])
        # missing declared prop is defaulted -> benign
        m = report["runtime"]["material_audit"]["Assets/Resources/GraphMat.mat"]
        self.assertTrue(m["fileID_ok"])
        self.assertEqual(m["missing_declared_properties"], ["_Face_ST"])
        self.assertTrue(m["all_missing_declared_properties_have_graph_defaults"])
        self.assertEqual(m["missing_declared_property_defaults"]["_Face_ST"]["default"],
                         {"x": 2.0, "y": 2.0, "z": 0.0, "w": 0.0})
        self.assertIn("MATERIAL_PROPERTY_DEFAULTS", {c["id"]: c["status"] for c in report["checks"]})
        self.assertEqual({c["id"]: c["status"] for c in report["checks"]}["MATERIAL_PROPERTY_DEFAULTS"],
                         "PASS")
        self.assertEqual(report["runtime"]["tmp_settings"]["default_font_shader"],
                         "Assets/Shader/Classic.shader")
        self.assertFalse(report["runtime"]["tmp_settings"]["default_font_shader_is_shadergraph"])
        self.assertEqual(report["runtime"]["script_loads"]["dynamic_types"], {"Sprite": 1})
        self.assertEqual(report["packages"]["plugin_dll_count"], 1)
        self.assertIn("Unity.TextMeshPro", report["packages"]["plugin_dlls"])
        # CLI --strict must exit 0 and write JSON
        out = self.tmp / "out.json"
        rc = gate.main(["--project", str(self.tmp), "--json", str(out), "--quiet", "--strict"])
        self.assertEqual(rc, 0)
        self.assertTrue(out.is_file())
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["verdict"],
                         "RUNTIME_SAFE_TO_DEFER")

    def test_runtime_reachability_from_prefab_fails(self):
        make_safe_project(self.tmp, with_runtime_prefab=True)
        report = gate.run_audit(self.tmp)
        self.assertEqual(report["verdict"], "RUNTIME_IMPACT")
        g = report["graphs"][0]
        self.assertTrue(g["runtime"]["reachable"])
        self.assertTrue(any(p["root"] == "Assets/Prefabs/UseMat.prefab"
                            and p["root_kind"] == "prefab"
                            for p in g["runtime"]["reachability_paths"]))
        fail_ids = {c["id"] for c in report["checks"] if c["status"] == "FAIL"}
        self.assertIn("RUNTIME_REACHABLE_Test", fail_ids)
        out = self.tmp / "strict_out.json"
        self.assertEqual(gate.main(["--project", str(self.tmp), "--json", str(out),
                                    "--quiet", "--strict"]), 1)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["verdict"], "RUNTIME_IMPACT")

    def test_structural_errors_detected(self):
        objs = make_graph_objects()
        # remove target object so m_ActiveTargets reference dangles; add duplicate object id in another copy
        bad = [objs[0], objs[1], objs[3]]
        make_safe_project(self.tmp, graph_objs=bad, with_tmp=True)
        report = gate.run_audit(self.tmp)
        self.assertEqual(report["verdict"], "GRAPH_STRUCTURAL_FAIL")
        g = report["graphs"][0]
        self.assertTrue(g["structural"]["errors"])
        self.assertTrue(any("missing" in e.lower() or "subtarget" in e.lower()
                            for e in g["structural"]["errors"]))
        fail_ids = {c["id"] for c in report["checks"] if c["status"] == "FAIL"}
        self.assertTrue(any(i.startswith("GRAPH_STRUCTURE_") for i in fail_ids))

    def test_bad_edge_slot_and_duplicate_ids(self):
        objs = make_graph_objects()
        graph = objs[0]
        graph["m_Edges"] = [{
            "m_OutputSlot": {"m_Node": {"m_Id": oid(4)}, "m_SlotId": 0},
            "m_InputSlot": {"m_Node": {"m_Id": oid(2)}, "m_SlotId": 1},
        }]
        # duplicate the subtarget id under another type name
        dup = dict(objs[2])
        dup["m_Type"] = "UnityEditor.ShaderGraph.DuplicateMarker"
        objs2 = objs + [dup]
        root = self.tmp / "p"
        make_safe_project(root, graph_objs=objs2)
        report = gate.run_audit(root)
        errs = report["graphs"][0]["structural"]["errors"]
        self.assertTrue(any(e.startswith("GRAPH_DUPLICATE_OBJECT_IDS") for e in errs))
        self.assertTrue(any(e.startswith("NODE_SLOT_OBJECT_MISSING") or e.startswith("EDGE_SLOT_INT_MISSING")
                            for e in errs))
        self.assertEqual(report["verdict"], "GRAPH_STRUCTURAL_FAIL")

    def test_dummy_stub_vs_comment_mention(self):
        extra = [
            ("Assets/Shader/Stub.shader",
             'Shader "S" {\n\tProperties { _MainTex ("t", 2D) = "white" {}\n\t}\n'
             '\t//DummyShaderTextExporter\n\tSubShader { Pass { } }\n}\n', "21" * 16),
            ("Assets/Shader/Reconstructed.shader",
             '// reconstruction; property block from the DummyShaderTextExporter stub\n'
             'Shader "R" {\n  SubShader { Pass { } }\n}\n', "22" * 16),
        ]
        make_safe_project(self.tmp, extra_files=extra)
        report = gate.run_audit(self.tmp)
        check = {c["id"]: c for c in report["checks"]}["DUMMY_SHADER_STUBS"]
        self.assertEqual(check["status"], "WARN")
        self.assertEqual(report["summary"]["dummy_shader_stub_count"], 1)
        self.assertEqual(report["summary"]["dummy_shader_reconstruction_mentions"],
                         ["Assets/Shader/Reconstructed.shader"])

    def test_script_dynamic_load_types_and_unproven(self):
        make_safe_project(self.tmp)
        # replace loader with an ambiguous untyped Resources.Load(path)
        write_with_meta(self.tmp, "Assets/Scripts/Loader.cs",
                        "using UnityEngine;\nclass Loader { object f(string path) { return Resources.Load(path); } }\n",
                        "ab" * 16)
        report = gate.run_audit(self.tmp)
        self.assertEqual(report["verdict"], "RUNTIME_DEFER_UNPROVEN")
        check = {c["id"]: c for c in report["checks"]}["RUNTIME_SCRIPT_DYNAMIC_LOADS"]
        self.assertEqual(check["status"], "WARN")
        self.assertEqual(report["runtime"]["script_loads"]["dynamic_types"], {"unspecified": 1})

    def test_shader_find_match_is_runtime_impact(self):
        make_safe_project(self.tmp)
        write_with_meta(self.tmp, "Assets/Scripts/Loader.cs",
                        'using UnityEngine;\nclass Loader { Shader f() { return Shader.Find("Test/SRP/Test"); } }\n',
                        "ab" * 16)
        report = gate.run_audit(self.tmp)
        self.assertEqual(report["verdict"], "RUNTIME_IMPACT")
        g = report["graphs"][0]
        self.assertEqual(len(g["runtime"]["script_shader_find_matches"]), 1)
        fail_ids = {c["id"] for c in report["checks"] if c["status"] == "FAIL"}
        self.assertIn("RUNTIME_SHADER_FIND_Test", fail_ids)

    def test_missing_declared_property_without_default_warns(self):
        objs = make_graph_objects()
        for o in objs:
            if o.get("m_ObjectId") == oid(5):
                o.pop("m_Value", None)
        make_safe_project(self.tmp, graph_objs=objs)
        report = gate.run_audit(self.tmp)
        check = {c["id"]: c for c in report["checks"]}["MATERIAL_PROPERTY_DEFAULTS"]
        self.assertEqual(check["status"], "WARN")
        m = report["runtime"]["material_audit"]["Assets/Resources/GraphMat.mat"]
        self.assertFalse(m["all_missing_declared_properties_have_graph_defaults"])

    def test_embedded_guid_classification(self):
        idx = {"guid_to_rel": {"33" * 16: "Assets/Example.asset"}}
        raw = ('{"m_GUID":"%s"}{"m_GUID":"%s"}{"m_GUID":"%s"}{"m_GUID":"%s"}{"m_GUID":"%s"}'
               % ("0000000000000000e000000000000000", "8f586378b4e144a9851e7b34d9b748ee",
                  "dda5bcb0d1e9515498f6e4e038bbefe6", "33" * 16, "44" * 16))
        counts = gate.extract_embedded_guids(raw)
        self.assertEqual(len(counts), 5)
        self.assertEqual(gate.classify_embedded_guid("0000000000000000e000000000000000", idx)["class"],
                         "builtin_extra")
        self.assertEqual(gate.classify_embedded_guid("8f586378b4e144a9851e7b34d9b748ee", idx)["class"],
                         "upstream_tmp_reference")
        self.assertEqual(gate.classify_embedded_guid("dda5bcb0d1e9515498f6e4e038bbefe6", idx)["class"],
                         "upstream_embedded_unresolved")
        self.assertEqual(gate.classify_embedded_guid("33" * 16, idx)["class"], "project_resolved")
        self.assertEqual(gate.classify_embedded_guid("44" * 16, idx)["class"], "unresolved_unknown")

    def test_upstream_ess_index(self):
        ess = self.tmp / "ess"
        d = ess / "0123456789abcdef0123456789abcdef"
        d.mkdir(parents=True)
        (d / "pathname").write_text("Assets/TextMesh Pro/Shaders/SDFFunctions.hlsl\n", encoding="utf-8")
        (d / "asset").write_text("float4 main() { return 0; }\n", encoding="utf-8")
        idx = gate.build_upstream_ess_index(ess)
        self.assertIn("Assets/TextMesh Pro/Shaders/SDFFunctions.hlsl", idx)
        self.assertTrue(idx["Assets/TextMesh Pro/Shaders/SDFFunctions.hlsl"].is_file())


if __name__ == "__main__":
    unittest.main()
