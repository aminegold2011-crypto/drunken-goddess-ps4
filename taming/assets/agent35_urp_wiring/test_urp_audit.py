#!/usr/bin/env python3
"""Offline unit tests for agent-35 audit_urp_wiring.py on a synthetic project.

Run from this folder:

    python test_urp_audit.py -v

The fixture uses the same YAML field names/shapes as the exported project
(UniversalRP.asset, Renderer2D.asset, PostProcessData.asset, DefaultVolumeProfile,
header-only UniversalRenderPipelineGlobalSettings.asset, GraphicsSettings map)
but tiny PNG headers and dummy plugin DLLs, so no Unity editor / 400 MB export is
needed.  It verifies the audit detects the known export defects and flips the
corresponding checks to PASS when the expected repairs/overlay are present.
"""
from __future__ import annotations

import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_urp_wiring as A  # noqa: E402

G = lambda n: ("%02x" % n) * 16  # noqa: E731  32-hex GUID, unique per n

G_URP = G(1)
G_URP2D = G(2)
G_CORE = G(3)
G_URPASSET = G(4)
G_R2D = G(5)
G_PP = G(6)
G_DVP = G(7)
G_GS = G(8)
G_COMP = G(9)
G_BN64 = G(10)
G_BAYER = G(11)
G_SHADERS = {f: G(20 + i) for i, f in enumerate(A.POSTPROCESS_SHADER_FIELDS)}
G_DEBUG = {"debugReplacementPS": G(40), "hdrDebugViewPS": G(41)}
G_TEX = [G(50 + i) for i in range(44)]


def write(path: Path, text: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")


def meta(path: Path, guid: str) -> None:
    write(Path(str(path) + ".meta"), "fileFormatVersion: 2\nguid: %s\n" % guid)


def png_header(w: int, h: int) -> bytes:
    # Only the signature + IHDR chunk header is needed by audit_urp_wiring.png_size.
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x06\x00\x00\x00"


def stub_shader(name: str) -> str:
    return ('//DummyShaderTextExporter\nShader "%s"\n{\n    Properties { }\n'
            '    SubShader { Pass { } }\n}\n' % name)


def body_shader(name: str) -> str:
    return 'Shader "%s"\n{\n    Properties { }\n    SubShader { Pass { } }\n}\n' % name


def build_fixture(root: Path, *, fixed: bool = False) -> None:
    A_ = root / "Assets"
    # --- plugin DLL markers + metas ---
    for rel, guid in (
        ("Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll", G_URP),
        ("Assets/Plugins/Unity.RenderPipelines.Universal.2D.Runtime.dll", G_URP2D),
        ("Assets/Plugins/Unity.RenderPipelines.Core.Runtime.dll", G_CORE),
    ):
        write(root / rel, b"MZ")
        meta(root / rel, guid)

    # --- textures ---
    def tex(name: str, guid: str, w: int, h: int) -> None:
        p = A_ / "Texture2D" / name
        write(p, png_header(w, h))
        meta(p, guid)

    tex("BN64.png", G_BN64, 64, 64)
    tex("Bayer.png", G_BAYER, 4, 4)
    for i, guid in enumerate(G_TEX):
        if i == 0:
            tex("T%02d.png" % i, guid, 16, 16)
        elif i == 32:
            tex("T%02d.png" % i, guid, 512, 512)
        elif i == 42:
            tex("T%02d.png" % i, guid, 160, 560)
        elif i == 43:
            tex("T%02d.png" % i, guid, 64, 16)
        else:
            tex("T%02d.png" % i, guid, 32, 32)

    # --- shaders (stubs in baseline) ---
    for field, guid in G_SHADERS.items():
        p = A_ / "Shader" / ("Hidden_Test_%s.shader" % field)
        write(p, stub_shader("Hidden/Test/" + field))
        meta(p, guid)
    for field, guid in G_DEBUG.items():
        p = A_ / "Shader" / ("Hidden_Test_R2D_%s.shader" % field)
        write(p, stub_shader("Hidden/Test/R2D/" + field))
        meta(p, guid)

    # --- URP asset ---
    urp = """%%YAML 1.1
%%TAG !u! tag:unity3d.com,2011:
--- !u!114 &11400000
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_Script: {fileID: -549186028, guid: %s, type: 3}
  m_Name: UniversalRP
  k_AssetVersion: 12
  k_AssetPreviousVersion: 12
  m_RendererType: 1
  m_RendererDataList:
  - {fileID: 11400000, guid: %s, type: 2}
  m_DefaultRendererIndex: 0
  m_VolumeProfile: {fileID: 0}
  m_Textures:
    blueNoise64LTex: {fileID: 2800000, guid: %s, type: 3}
    bayerMatrixTex: {fileID: 2800000, guid: %s, type: 3}
""" % (G_URP, G_R2D, G_BN64, G_BAYER)
    p = A_ / "MonoBehaviour/UniversalRP.asset"
    write(p, urp)
    meta(p, G_URPASSET)

    # --- Renderer2D ---
    r2d = """%%YAML 1.1
%%TAG !u! tag:unity3d.com,2011:
--- !u!114 &11400000
MonoBehaviour:
  m_Script: {fileID: 1561790554, guid: %s, type: 3}
  m_Name: Renderer2D
  debugShaders:
    debugReplacementPS: {fileID: 4800000, guid: %s, type: 3}
    hdrDebugViewPS: {fileID: 4800000, guid: %s, type: 3}
  probeVolumeResources:
    probeVolumeDebugShader: {fileID: 0}
    probeVolumeFragmentationDebugShader: {fileID: 0}
    probeVolumeOffsetDebugShader: {fileID: 0}
    probeVolumeSamplingDebugShader: {fileID: 0}
    probeSamplingDebugMesh: {fileID: 0}
    probeSamplingDebugTexture: {fileID: 0}
    probeVolumeBlendStatesCS: {fileID: 0}
  m_RendererFeatures: []
  m_RendererFeatureMap:
  m_UseNativeRenderPass: 0
  m_PostProcessData: {fileID: 11400000, guid: %s, type: 2}
""" % (G_URP2D, G_DEBUG["debugReplacementPS"], G_DEBUG["hdrDebugViewPS"], G_PP)
    p = A_ / "MonoBehaviour/Renderer2D.asset"
    write(p, r2d)
    meta(p, G_R2D)

    # --- PostProcessData ---
    lines = ["%%YAML 1.1", "%%TAG !u! tag:unity3d.com,2011:",
             "--- !u!114 &11400000", "MonoBehaviour:",
             "  m_Script: {fileID: 304953222, guid: %s, type: 3}" % G_URP,
             "  m_Name: PostProcessData", "  shaders:"]
    for field in A.POSTPROCESS_SHADER_FIELDS:
        lines.append("    %s: {fileID: 4800000, guid: %s, type: 3}"
                     % (field, G_SHADERS[field]))
    lines += ["    m_ShaderResourcesVersion: 0", "  textures:", "    blueNoise16LTex:"]
    for guid in G_TEX[0:32]:
        lines.append("    - {fileID: 2800000, guid: %s, type: 3}" % guid)
    lines.append("    filmGrainTex:")
    for guid in G_TEX[32:42]:
        lines.append("    - {fileID: 2800000, guid: %s, type: 3}" % guid)
    lines.append("    smaaAreaTex: {fileID: 2800000, guid: %s, type: 3}" % G_TEX[42])
    lines.append("    smaaSearchTex: {fileID: 2800000, guid: %s, type: 3}" % G_TEX[43])
    lines.append("    m_TexturesResourcesVersion: 0")
    p = A_ / "MonoBehaviour/PostProcessData.asset"
    write(p, "\n".join(lines) + "\n")
    meta(p, G_PP)

    # --- DefaultVolumeProfile + one component asset ---
    dvp = """%%YAML 1.1
%%TAG !u! tag:unity3d.com,2011:
--- !u!114 &11400000
MonoBehaviour:
  m_Script: {fileID: 250344640, guid: %s, type: 3}
  m_Name: DefaultVolumeProfile
  components:
  - {fileID: 11400000, guid: %s, type: 2}
""" % (G_CORE, G_COMP)
    p = A_ / "MonoBehaviour/DefaultVolumeProfile.asset"
    write(p, dvp)
    meta(p, G_DVP)
    comp = """%%YAML 1.1
--- !u!114 &11400000
MonoBehaviour:
  m_Script: {fileID: 640956576, guid: %s, type: 3}
  m_Name: Tonemapping
""" % G_URP
    p = A_ / "MonoBehaviour/Tonemapping.asset"
    write(p, comp)
    meta(p, G_COMP)
    if fixed:
        write(A_ / "Scenes/Test.unity",
              "%%YAML 1.1\n--- !u!114 &1\nMonoBehaviour:\n  m_Name: Ref\n  profile: {fileID: 11400000, guid: %s, type: 2}\n" % G_DVP)

    # --- URP GlobalSettings ---
    gs = """%%YAML 1.1
%%TAG !u! tag:unity3d.com,2011:
--- !u!114 &11400000
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {fileID: 474283971, guid: %s, type: 3}
  m_Name: UniversalRenderPipelineGlobalSettings
  m_EditorClassIdentifier:
""" % G_URP
    if fixed:
        gs += """  m_Settings:
    m_SettingsList:
      m_List:
      - rid: 1
  m_AssetVersion: 8
  m_RenderingLayerNames:
  - Default
  m_ValidRenderingLayers: 0
  m_ObsoleteDefaultVolumeProfile: {fileID: 0}
  apvScenesData:
"""
    p = A_ / "MonoBehaviour/UniversalRenderPipelineGlobalSettings.asset"
    write(p, gs)
    meta(p, G_GS)

    # --- ProjectSettings ---
    write(root / "ProjectSettings/ProjectSettings.asset",
          "%%YAML 1.1\n--- !u!129 &1\nPlayerSettings:\n  productName: Test\n  m_ActiveColorSpace: 0\n")
    map_block = "{}"
    if fixed:
        map_block = ("\n    UnityEngine.Rendering.Universal.UniversalRenderPipeline: "
                     "{fileID: 11400000, guid: %s, type: 2}" % G_GS)
    write(root / "ProjectSettings/GraphicsSettings.asset",
          "%%YAML 1.1\n--- !u!30 &1\nGraphicsSettings:\n  serializedVersion: 16\n"
          "  m_CustomRenderPipeline: {fileID: 11400000, guid: %s, type: 2}\n"
          "  m_RenderPipelineGlobalSettingsMap: %s\n"
          "  m_LightsUseLinearIntensity: 0\n" % (G_URPASSET, map_block))
    write(root / "ProjectSettings/QualitySettings.asset",
          "%%YAML 1.1\n--- !u!47 &1\nQualitySettings:\n  serializedVersion: 5\n"
          "  m_CurrentQuality: 1\n  m_QualitySettings:\n"
          "  - serializedVersion: 4\n    name: Low\n    customRenderPipeline: {fileID: 0}\n"
          "  - serializedVersion: 4\n    name: High\n    customRenderPipeline: {fileID: 0}\n")


def check_map(res):
    return {c["id"]: c for c in res["checks"]}


class UrpAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="a35_urp_test_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self, name="proj", fixed=False):
        p = self.tmp / name
        build_fixture(p, fixed=fixed)
        return p

    def make_overlay(self, name="overlay", skip=()):
        d = self.tmp / name
        d.mkdir(parents=True, exist_ok=True)
        for field in A.POSTPROCESS_SHADER_FIELDS:
            if field in skip:
                continue
            write(d / ("Hidden_Test_%s.shader" % field), body_shader("Hidden/Test/" + field))
        for field in G_DEBUG:
            if ("renderer2d:" + field) in skip:
                continue
            write(d / ("Hidden_Test_R2D_%s.shader" % field), body_shader("Hidden/Test/R2D/" + field))
        return d

    def test_broken_fixture_flags_expected_defects(self):
        res = A.audit(self.build(), None)
        c = check_map(res)
        self.assertEqual(set(res["failed_checks"]),
                         {"global_settings_registered", "postprocess_shader_refs",
                          "global_settings_asset_complete"})
        self.assertEqual(set(res["warned_checks"]),
                         {"urp_renderer_type_metadata", "default_volume_profile_referenced"})
        for cid in ("files_present", "graphics_custom_render_pipeline", "quality_levels",
                    "urp_asset_wiring", "renderer2d_wiring",
                    "postprocess_texture_and_version_wiring",
                    "default_volume_profile_components"):
            self.assertEqual(c[cid]["status"], "PASS", cid)
        self.assertEqual(c["postprocess_shader_refs"]["detail"]["stub_in_baseline"], 16)
        self.assertEqual(c["postprocess_shader_refs"]["detail"]["renderer2d_debug_uncovered"],
                         ["debugReplacementPS", "hdrDebugViewPS"])
        self.assertEqual(c["default_volume_profile_components"]["detail"]["component_count"], 1)
        self.assertEqual(c["postprocess_texture_and_version_wiring"]["detail"]["key_textures"]
                         ["smaaAreaTex"]["png_size"], [160, 560])
        self.assertEqual(c["postprocess_texture_and_version_wiring"]["detail"]["key_textures"]
                         ["blueNoise16LTex[0]"]["png_size"], [16, 16])
        self.assertEqual(c["urp_asset_wiring"]["detail"]["textures"]["blueNoise64LTex"]["png_size"],
                         [64, 64])
        self.assertEqual(c["global_settings_asset_complete"]["detail"]["expected_fields_missing"],
                         A.GLOBAL_SETTINGS_EXPECTED_FIELDS)

    def test_overlay_coverage(self):
        proj = self.build()
        res = A.audit(proj, self.make_overlay(skip=("uberPostPS",)))
        c = check_map(res)
        self.assertEqual(c["postprocess_shader_refs"]["status"], "FAIL")
        self.assertEqual(c["postprocess_shader_refs"]["detail"]["uncovered_by_overlay"], ["uberPostPS"])
        res2 = A.audit(proj, self.make_overlay(name="overlay_full"))
        c2 = check_map(res2)
        self.assertEqual(c2["postprocess_shader_refs"]["status"], "PASS")
        self.assertEqual(c2["postprocess_shader_refs"]["detail"]["uncovered_by_overlay"], [])
        self.assertEqual(c2["postprocess_shader_refs"]["detail"]["renderer2d_debug_uncovered"], [])

    def test_fixed_fixture_passes_global_settings_checks(self):
        proj = self.build(fixed=True)
        res = A.audit(proj, self.make_overlay())
        c = check_map(res)
        self.assertEqual(c["global_settings_registered"]["status"], "PASS")
        self.assertEqual(c["global_settings_registered"]["detail"]["resolved_entry"]["path"],
                         "Assets/MonoBehaviour/UniversalRenderPipelineGlobalSettings.asset")
        self.assertEqual(c["global_settings_asset_complete"]["status"], "PASS")
        self.assertEqual(c["default_volume_profile_referenced"]["status"], "PASS")
        self.assertEqual(c["default_volume_profile_referenced"]["detail"]["referencing_assets"],
                         ["Assets/Scenes/Test.unity"])
        self.assertEqual(res["failed_checks"], [])
        # the remaining two warnings are metadata/report-only, not wiring failures
        self.assertEqual(set(res["warned_checks"]), {"urp_renderer_type_metadata"})

    def test_cli_strict_and_json(self):
        proj = self.build()
        out = self.tmp / "out.json"
        v = subprocess.run([sys.executable, str(HERE / "audit_urp_wiring.py"),
                            "--project", str(proj), "--json-out", str(out)],
                           capture_output=True, text=True)
        self.assertEqual(v.returncode, 0, v.stdout + v.stderr)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["summary"]["FAIL"], 3)
        self.assertIn("PENDING", data["unity_import_status"])
        v2 = subprocess.run([sys.executable, str(HERE / "audit_urp_wiring.py"),
                             "--project", str(proj), "--strict"],
                            capture_output=True, text=True)
        self.assertEqual(v2.returncode, 1)
        proj_fixed = self.build(name="fixed", fixed=True)
        v3 = subprocess.run([sys.executable, str(HERE / "audit_urp_wiring.py"),
                             "--project", str(proj_fixed),
                             "--overlay-shaders-dir", str(self.make_overlay())],
                            capture_output=True, text=True)
        self.assertEqual(v3.returncode, 0, v3.stdout + v3.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
