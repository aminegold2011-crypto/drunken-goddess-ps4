#!/usr/bin/env python3
"""Offline unit tests for agent-35 UI shader apply/verify/compare scripts.

No Unity editor and no 400 MB export copy needed: each test builds a minimal
synthetic project tree (stub shaders + metas + materials) in a temp directory.
Run from this folder:

    python test_agent35_ui_shaders.py -v

Covers:
  * check -> apply -> second apply idempotence (only the two .shader files change,
    .meta files untouched);
  * verify --mode stub / applied / any at CLI level;
  * conflict paths: tampered stub Properties, tampered deliverable Properties,
    material/shader GUID mismatch, unexpected non-stub target, missing .meta;
  * compare_with_owner semantic extraction for HeartSaturation and Multiply.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import apply_ui_shaders as A  # noqa: E402
import compare_with_owner as C  # noqa: E402

GUID_HEART_SHADER = "11111111111111111111111111111111"
GUID_MULT_SHADER = "22222222222222222222222222222222"
GUID_HEART_MAT = "33333333333333333333333333333333"
GUID_MULT_MAT = "44444444444444444444444444444444"


def make_stub(name: str, props_text: str) -> str:
    return (
        '//DummyShaderTextExporter\n'
        'Shader "%s"\n'
        '{\n'
        '    Properties\n'
        '    {%s    }\n'
        '    SubShader\n'
        '    {\n'
        '        Tags { "RenderType"="Opaque" "Queue"="Geometry" }\n'
        '        LOD 200\n'
        '        Pass\n'
        '        {\n'
        '            CGPROGRAM\n'
        '            #pragma vertex vert\n'
        '            #pragma fragment frag\n'
        '            sampler2D _MainTex;\n'
        '            fixed4 _Color;\n'
        '            ENDCG\n'
        '        }\n'
        '    }\n'
        '}\n' % (name, props_text)
    )


def material_text(name: str, shader_guid: str, with_saturation: bool) -> str:
    floats = (
        "      _ColorMask: 15\n"
        "      _EnableExternalAlpha: 0\n"
        + ("      _Saturation: 0\n" if with_saturation else "")
        + "      _Stencil: 0\n"
        "      _StencilComp: 8\n"
        "      _StencilOp: 0\n"
        "      _StencilReadMask: 255\n"
        "      _StencilWriteMask: 255\n"
    )
    return (
        "%%YAML 1.1\n"
        "%%TAG !u! tag:unity3d.com,2011:\n"
        "--- !u!21 &2100000\n"
        "Material:\n"
        "  serializedVersion: 8\n"
        "  m_Name: %s\n"
        "  m_Shader: {fileID: 4800000, guid: %s, type: 3}\n"
        "  m_SavedProperties:\n"
        "    serializedVersion: 3\n"
        "    m_TexEnvs:\n"
        "      _MainTex:\n"
        "        m_Texture: {fileID: 0}\n"
        "    m_Floats:\n"
        "%s"
        "    m_Colors:\n"
        "      _Color: {r: 1, g: 1, b: 1, a: 1}\n"
        % (name, shader_guid, floats)
    )


def meta_text(guid: str) -> str:
    return "fileFormatVersion: 2\nguid: %s\n" % guid


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_project(root: Path) -> None:
    write(root / "Assets/Shader/UI_HeartSaturation.shader",
          make_stub("UI/HeartSaturation", A.CANONICAL_PROPERTIES_TEXT["UI/HeartSaturation"]))
    write(root / "Assets/Shader/UI_HeartSaturation.shader.meta", meta_text(GUID_HEART_SHADER))
    write(root / "Assets/Shader/UI_Multiply.shader",
          make_stub("UI/Multiply", A.CANONICAL_PROPERTIES_TEXT["UI/Multiply"]))
    write(root / "Assets/Shader/UI_Multiply.shader.meta", meta_text(GUID_MULT_SHADER))
    write(root / "Assets/Material/HeartObedience_Mat.mat",
          material_text("HeartObedience_Mat", GUID_HEART_SHADER, True))
    write(root / "Assets/Material/HeartObedience_Mat.mat.meta", meta_text(GUID_HEART_MAT))
    write(root / "Assets/Material/MultiplyMaterial.mat",
          material_text("MultiplyMaterial", GUID_MULT_SHADER, False))
    write(root / "Assets/Material/MultiplyMaterial.mat.meta", meta_text(GUID_MULT_MAT))


class BaseFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="a35_ui_test_"))
        self.proj = self.tmp / "proj"
        build_project(self.proj)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class ApplyTests(BaseFixture):
    def test_check_apply_idempotent(self):
        meta_before = {
            p: (self.proj / p).read_bytes()
            for p in ("Assets/Shader/UI_HeartSaturation.shader.meta",
                      "Assets/Shader/UI_Multiply.shader.meta")
        }
        r0 = A.run(self.proj, HERE, False)
        self.assertTrue(r0["ok"], r0)
        self.assertEqual(r0["written"], 0)
        self.assertEqual([t["status"] for t in r0["targets"]], ["stub", "stub"])

        r1 = A.run(self.proj, HERE, True)
        self.assertTrue(r1["ok"], r1)
        self.assertEqual(r1["written"], 2)
        self.assertEqual(r1["unchanged"], 2)
        self.assertEqual([t["status"] for t in r1["targets"]], ["already_applied", "already_applied"])
        for src, dst in (("UI_HeartSaturation.shader", "Assets/Shader/UI_HeartSaturation.shader"),
                         ("UI_Multiply.shader", "Assets/Shader/UI_Multiply.shader")):
            self.assertEqual((HERE / src).read_bytes(), (self.proj / dst).read_bytes())

        r2 = A.run(self.proj, HERE, True)
        self.assertTrue(r2["ok"])
        self.assertEqual(r2["written"], 0)
        self.assertEqual(r2["unchanged"], 2)
        for p, data in meta_before.items():
            self.assertEqual((self.proj / p).read_bytes(), data, "meta must stay untouched: %s" % p)

    def test_verify_cli_modes(self):
        v = subprocess.run([sys.executable, str(HERE / "verify_ui_shaders.py"),
                            "--project", str(self.proj), "--mode", "stub"],
                           capture_output=True, text=True)
        self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
        self.assertTrue(A.run(self.proj, HERE, True)["ok"])
        out_json = self.tmp / "verify_applied.json"
        v = subprocess.run([sys.executable, str(HERE / "verify_ui_shaders.py"),
                            "--project", str(self.proj), "--mode", "applied",
                            "--json-out", str(out_json)],
                           capture_output=True, text=True)
        self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
        data = json.loads(out_json.read_text(encoding="utf-8"))
        self.assertTrue(data["ok"])
        self.assertEqual(data["summary"]["FAIL"], 0)
        self.assertEqual(data["summary"]["PASS"], 6)  # 2 state + props + 2 semantics + material_values
        # stub mode must now fail
        v = subprocess.run([sys.executable, str(HERE / "verify_ui_shaders.py"),
                            "--project", str(self.proj), "--mode", "stub"],
                           capture_output=True, text=True)
        self.assertEqual(v.returncode, 1)

    def test_conflict_tampered_stub_properties(self):
        p = self.proj / "Assets/Shader/UI_HeartSaturation.shader"
        t = p.read_text(encoding="utf-8").replace(
            '_Saturation ("Saturation", Range(0, 1)) = 1',
            '_Saturation ("Saturation", Range(0, 1)) = 0')
        p.write_text(t, encoding="utf-8")
        before = p.read_bytes()
        r = A.run(self.proj, HERE, True)
        self.assertFalse(r["ok"])
        self.assertEqual(r["written"], 0)
        self.assertEqual(p.read_bytes(), before)
        heart = r["targets"][0]
        self.assertEqual(heart["status"], "conflict")
        self.assertTrue(any("Properties block differs" in x for x in heart["reasons"]), heart["reasons"])

    def test_conflict_unexpected_body(self):
        p = self.proj / "Assets/Shader/UI_Multiply.shader"
        p.write_text('Shader "UI/Multiply"\n{\n    SubShader { Pass { } }\n}\n', encoding="utf-8")
        r = A.run(self.proj, HERE, True)
        self.assertFalse(r["ok"])
        self.assertEqual(r["written"], 0)
        self.assertEqual(r["targets"][1]["status"], "conflict")
        self.assertTrue(any("not a DummyShaderTextExporter stub" in x
                            for x in r["targets"][1]["reasons"]), r["targets"][1]["reasons"])

    def test_conflict_material_guid_mismatch(self):
        mp = self.proj / "Assets/Material/HeartObedience_Mat.mat"
        mp.write_text(mp.read_text(encoding="utf-8").replace(GUID_HEART_SHADER, "f" * 32), encoding="utf-8")
        r = A.run(self.proj, HERE, True)
        self.assertFalse(r["ok"])
        self.assertEqual(r["written"], 0)
        self.assertTrue(any("m_Shader guid" in x for x in r["targets"][0]["reasons"]))

    def test_conflict_missing_meta(self):
        (self.proj / "Assets/Shader/UI_Multiply.shader.meta").unlink()
        r = A.run(self.proj, HERE, True)
        self.assertFalse(r["ok"])
        self.assertEqual(r["written"], 0)
        self.assertTrue(any("meta guid" in x for x in r["targets"][1]["reasons"]))

    def test_conflict_tampered_deliverable_source(self):
        src = self.tmp / "src"
        src.mkdir()
        shutil.copy(HERE / "UI_HeartSaturation.shader", src / "UI_HeartSaturation.shader")
        shutil.copy(HERE / "UI_Multiply.shader", src / "UI_Multiply.shader")
        hp = src / "UI_HeartSaturation.shader"
        hp.write_text(hp.read_text(encoding="utf-8").replace(
            '_Saturation ("Saturation", Range(0, 1)) = 1',
            '_Saturation ("Saturation", Range(0, 2)) = 1'), encoding="utf-8")
        r = A.run(self.proj, src, True)
        self.assertFalse(r["ok"])
        self.assertEqual(r["written"], 0)
        self.assertTrue(any("deliverable Properties block does not match" in x
                            for x in r["targets"][0]["reasons"]), r["targets"][0]["reasons"])
        # target still stub
        self.assertTrue(A.is_dummy_stub((self.proj / "Assets/Shader/UI_HeartSaturation.shader")
                                        .read_text(encoding="utf-8")))


class CompareTests(unittest.TestCase):
    def test_compare_heart_against_synthetic_owner_proxy(self):
        mine = (HERE / "UI_HeartSaturation.shader").read_text(encoding="utf-8")
        owner = mine.replace("Blend One OneMinusSrcAlpha", "Blend SrcAlpha OneMinusSrcAlpha")
        owner = owner.replace(
            "                // Premultiplied output for Blend One OneMinusSrcAlpha (Unity 6 UI/Default).\n"
            "                color.rgb *= color.a;\n", "")
        owner = owner.replace("half3(0.299, 0.587, 0.114)", "half3(0.2126, 0.7152, 0.0722)")
        self.assertNotEqual(mine, owner)
        res = C.compare_shader("UI/HeartSaturation", mine, owner)
        self.assertTrue(res["properties_match"])
        self.assertEqual(res["mine"]["luma_weights"], [0.299, 0.587, 0.114])
        self.assertEqual(res["owner"]["luma_weights"], [0.2126, 0.7152, 0.0722])
        self.assertEqual(res["mine"]["clip_rect_mode"], res["owner"]["clip_rect_mode"])
        joined = " | ".join(res["differences"])
        self.assertIn("luma weights differ", joined)
        self.assertIn("blend differs", joined)
        self.assertEqual(res["mine"]["luma_delta_vs_owner"]["abs_delta_255"], 12.641)

    def test_compare_multiply_against_synthetic_owner_proxy(self):
        mine = (HERE / "UI_Multiply.shader").read_text(encoding="utf-8")
        old = ("                half clipMask = UnityGet2DClipping(IN.worldPosition.xy, _ClipRect);\n"
               "                // Multiplicative identity for Blend DstColor Zero: dst * 1 = dst.\n"
               "                color = lerp(half4(1, 1, 1, 1), color, clipMask);\n")
        new = "                color.a *= UnityGet2DClipping(IN.worldPosition.xy, _ClipRect);\n"
        self.assertIn(old, mine)
        owner = mine.replace(old, new)
        res = C.compare_shader("UI/Multiply", mine, owner)
        self.assertTrue(res["properties_match"])
        self.assertEqual(res["mine"]["blend"], "Blend DstColor Zero")
        self.assertEqual(res["owner"]["blend"], "Blend DstColor Zero")
        self.assertEqual(res["mine"]["clip_rect_mode"],
                         "full_colour_lerp_to_identity (color = lerp(half4(1,1,1,1), color, clipMask))")
        self.assertEqual(res["owner"]["clip_rect_mode"], "alpha_only (color.a *= UnityGet2DClipping)")
        joined = " | ".join(res["differences"])
        self.assertIn("clip-rect handling differs", joined)
        self.assertIn("Under Blend DstColor Zero", joined)

    def test_properties_contract_identical_to_exported_stub(self):
        for name, fn in (("UI/HeartSaturation", "UI_HeartSaturation.shader"),
                         ("UI/Multiply", "UI_Multiply.shader")):
            text = (HERE / fn).read_text(encoding="utf-8")
            self.assertEqual(A.parse_properties(text), A.canonical_properties(name))
            self.assertFalse(A.is_dummy_stub(text))
            self.assertEqual(A.find_top_level_shader_name(text), name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
