#!/usr/bin/env python3
"""Unit/CLI tests for agent-25 tam05 reference audit and patch tools (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audit_render_refs as audit  # noqa: E402
import fix_tmp_font_guids as fixfonts  # noqa: E402
import prune_massageroom_debug_components as prune  # noqa: E402

TMP_SCRIPT_GUID = "67dfb1fdfb2b407222eda8e23ac8b724"
TMP_GUID = {k: f"{i:032x}" for i, k in enumerate(
    ["font_test", "font_other", "atlas_test", "mat_test", "shader_test", "static_atlas",
     "static_mat", "dyn_font_meta", "static_font", "white_png", "sprite_white", "foo_cs",
     "scene", "tmp_settings"], start=1)}


def png_bytes(w, h, pixel=b"\x00\x00\x00\x00", color_type=6):
    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    raw = b"".join(b"\x00" + pixel * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def write_bytes(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def rb(path):
    with open(path, "rb") as f:
        return f.read()


def rj(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_text(path, text, bom=False, eol="\n"):
    data = text.replace("\r\n", "\n").replace("\n", eol).encode("utf-8")
    if bom:
        data = b"\xef\xbb\xbf" + data
    write_bytes(path, data)


def write_meta(assets, rel, guid, extra=""):
    write_text(os.path.join(assets, rel + ".meta"),
               f"fileFormatVersion: 2\nguid: {guid}\ntimeCreated: 0\n{extra}")


def tmp_font_asset(name, font_guid, atlas_guid, mat_guid, stored_guid, mode=1,
                   glyph_count=0, char_count=0, clear=1):
    glyphs = "".join(f"  - m_Index: {i + 1}\n    m_Scale: 1\n" for i in range(glyph_count))
    chars = "".join(f"  - m_ElementType: 1\n    m_Unicode: {65 + i}\n    m_GlyphIndex: {i + 1}\n    m_Scale: 1\n"
                    for i in range(char_count))
    glyph_block = ("  m_GlyphTable: []\n" if not glyphs else "  m_GlyphTable:\n" + glyphs)
    char_block = ("  m_CharacterTable: []\n" if not chars else "  m_CharacterTable:\n" + chars)
    src = (f"{{fileID: 12800000, guid: {font_guid}, type: 3}}" if font_guid else "{fileID: 0}")
    return f"""%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!114 &11400000
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: 0}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 1, guid: {TMP_SCRIPT_GUID}, type: 3}}
  m_Name: {name}
  m_EditorClassIdentifier:
  m_FaceInfo:
    m_FaceIndex: 0
    m_PointSize: 90
  m_Material: {{fileID: 2100000, guid: {mat_guid}, type: 2}}
  m_SourceFontFileGUID: {stored_guid}
  m_CreationSettings:
    sourceFontFileName:
    sourceFontFileGUID: {stored_guid}
    faceIndex: 0
    pointSize: 90
    atlasWidth: 1024
    atlasHeight: 1024
    referencedFontAssetGUID: 
    referencedTextAssetGUID: 
  m_SourceFontFile: {src}
  m_SourceFontFilePath:
  m_AtlasPopulationMode: {mode}
  InternalDynamicOS: 0
{glyph_block}{char_block}  m_AtlasTextures:
  - {{fileID: 2800000, guid: {atlas_guid}, type: 3}}
  m_AtlasTextureIndex: 0
  m_IsMultiAtlasTexturesEnabled: 0
  m_ClearDynamicDataOnBuild: {clear}
  m_AtlasWidth: 1024
  m_AtlasHeight: 1024
  m_FallbackFontAssetTable: []
"""


def build_project(root):
    assets = os.path.join(root, "Assets")
    os.makedirs(assets, exist_ok=True)
    # Package DLL stub + meta providing the TMP script GUID
    write_bytes(os.path.join(assets, "Plugins", "Unity.TextMeshPro.dll"), b"MZ-STUB")
    write_meta(assets, "Plugins/Unity.TextMeshPro.dll", TMP_SCRIPT_GUID)
    # Scripts: one with meta (valid m_Script target), one without meta (data script)
    write_text(os.path.join(assets, "Scripts", "Foo.cs"), "public class Foo {}\n")
    write_meta(assets, "Scripts/Foo.cs", TMP_GUID["foo_cs"])
    write_text(os.path.join(assets, "Scripts", "Data.cs"), "public class Data {}\n")
    # Fonts
    write_bytes(os.path.join(assets, "Font", "Test.ttf"), b"TTF-FAKE-" + b"0" * 64)
    write_meta(assets, "Font/Test.ttf", TMP_GUID["font_test"])
    write_bytes(os.path.join(assets, "Font", "Other.ttf"), b"TTF-OTHER-" + b"1" * 64)
    write_meta(assets, "Font/Other.ttf", TMP_GUID["font_other"])
    # Shader (real, non-dummy)
    write_text(os.path.join(assets, "Shader", "Test.shader"),
               'Shader "Test/Real"\n{\n  Properties { _MainTex ("Tex", 2D) = "white" {} }\n}\n')
    write_meta(assets, "Shader/Test.shader", TMP_GUID["shader_test"])
    # Dynamic font atlas: 1x1 transparent PNG; readable
    dyn_atlas_rel = "Resources/fonts & materials/Test SDF Atlas.png"
    write_bytes(os.path.join(assets, dyn_atlas_rel), png_bytes(1, 1, b"\x00\x00\x00\x00"))
    write_meta(assets, dyn_atlas_rel, TMP_GUID["atlas_test"],
               "TextureImporter:\n  isReadable: 1\n")
    # Static atlas: 2x2 to represent real atlas
    stat_atlas_rel = "Resources/fonts & materials/Static Atlas.png"
    write_bytes(os.path.join(assets, stat_atlas_rel), png_bytes(2, 2, b"\xff\xff\xff\xff", 6))
    write_meta(assets, stat_atlas_rel, TMP_GUID["static_atlas"], "TextureImporter:\n  isReadable: 0\n")
    # Materials
    mat_dyn_rel = "Material/Test SDF Material.mat"
    write_text(os.path.join(assets, mat_dyn_rel), f"""%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!21 &2100000
Material:
  serializedVersion: 8
  m_Name: Test SDF Material
  m_Shader: {{fileID: 4800000, guid: {TMP_GUID['shader_test']}, type: 3}}
  m_ValidKeywords: []
  m_InvalidKeywords: []
  m_SavedProperties:
    serializedVersion: 3
    m_TexEnvs:
      _MainTex:
        m_Texture: {{fileID: 2800000, guid: {TMP_GUID['atlas_test']}, type: 3}}
        m_Scale: {{x: 1, y: 1}}
""")
    write_meta(assets, mat_dyn_rel, TMP_GUID["mat_test"])
    mat_stat_rel = "Material/Static Material.mat"
    write_text(os.path.join(assets, mat_stat_rel), f"""%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!21 &2100000
Material:
  serializedVersion: 8
  m_Name: Static Material
  m_Shader: {{fileID: 4800000, guid: {TMP_GUID['shader_test']}, type: 3}}
  m_ValidKeywords: []
  m_InvalidKeywords: []
  m_SavedProperties:
    serializedVersion: 3
    m_TexEnvs:
      _MainTex:
        m_Texture: {{fileID: 2800000, guid: {TMP_GUID['static_atlas']}, type: 3}}
        m_Scale: {{x: 1, y: 1}}
""")
    write_meta(assets, mat_stat_rel, TMP_GUID["static_mat"])
    # Dynamic TMP font asset (stale stored GUID, BOM + CRLF to test preservation)
    dyn_font_rel = "Resources/fonts & materials/Test SDF.asset"
    write_text(os.path.join(assets, dyn_font_rel),
               tmp_font_asset("Test SDF", TMP_GUID["font_test"], TMP_GUID["atlas_test"],
                              TMP_GUID["mat_test"], "9" * 32, mode=1, glyph_count=0, char_count=0, clear=1),
               bom=True, eol="\r\n")
    write_meta(assets, dyn_font_rel, TMP_GUID["dyn_font_meta"])
    # Static TMP font asset (legacy upstream stored guid; must be skipped by patcher)
    stat_font_rel = "Resources/fonts & materials/Static SDF.asset"
    write_text(os.path.join(assets, stat_font_rel),
               tmp_font_asset("Static SDF", None, TMP_GUID["static_atlas"], TMP_GUID["static_mat"],
                              "e3265ab4bf004d28a9537516768c1c75", mode=0, glyph_count=1,
                              char_count=1, clear=0))
    write_meta(assets, stat_font_rel, TMP_GUID["static_font"])
    # White1px sprite
    white_rel = "Texture2D/White1px.png"
    write_bytes(os.path.join(assets, white_rel), png_bytes(1, 1, b"\xff\xff\xff", 2))
    write_meta(assets, white_rel, TMP_GUID["white_png"])
    write_text(os.path.join(assets, "Sprite", "White1px.asset"), f"""%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!213 &21300000
Sprite:
  m_Name: White1px
  m_RD:
    texture: {{fileID: 2800000, guid: {TMP_GUID['white_png']}, type: 3}}
""")
    write_meta(assets, "Sprite/White1px.asset", TMP_GUID["sprite_white"])
    # TMP Settings (minimal)
    write_text(os.path.join(assets, "Resources", "TMP Settings.asset"), f"""%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!114 &11400000
MonoBehaviour:
  m_Script: {{fileID: 1, guid: {TMP_SCRIPT_GUID}, type: 3}}
  m_defaultFontAsset: {{fileID: 11400000, guid: {TMP_GUID['static_font']}, type: 2}}
""")
    write_meta(assets, "Resources/TMP Settings.asset", TMP_GUID["tmp_settings"])
    # Scene: GO &1 with valid Foo MB &3 + unresolved script MB &4; GO &5 (name Bad) has &6 and &4; GO &7 scriptless MB &8
    scene_rel = "Scenes/Test.unity"
    write_text(os.path.join(assets, scene_rel), f"""%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!1 &1
GameObject:
  m_Component:
  - component: {{fileID: 2}}
  - component: {{fileID: 3}}
  m_Name: Root
--- !u!4 &2
Transform:
  m_GameObject: {{fileID: 1}}
--- !u!114 &3
MonoBehaviour:
  m_GameObject: {{fileID: 1}}
  m_Script: {{fileID: 11500000, guid: {TMP_GUID['foo_cs']}, type: 3}}
  m_Name: Foo
--- !u!1 &5
GameObject:
  m_Component:
  - component: {{fileID: 6}}
  - component: {{fileID: 4}}
  m_Name: WithMissing
--- !u!4 &6
Transform:
  m_GameObject: {{fileID: 5}}
--- !u!114 &4
MonoBehaviour:
  m_GameObject: {{fileID: 5}}
  m_Script: {{fileID: 11500000, guid: deadbeefdeadbeefdeadbeefdeadbeef, type: 3}}
  m_Name:
--- !u!1 &7
GameObject:
  m_Component:
  - component: {{fileID: 8}}
  m_Name: Scriptless
--- !u!114 &8
MonoBehaviour:
  m_GameObject: {{fileID: 7}}
  m_Script: {{fileID: 0}}
  m_Name:
--- !u!104 &9
RenderSettings:
  m_LightingDataAsset: {{fileID: 20201, guid: 0000000000000000f000000000000000, type: 0}}
  m_LightingSettings: {{fileID: 0}}
  m_Font: {{fileID: 12800000, guid: {TMP_GUID['font_test']}, type: 3}}
""")
    write_meta(assets, scene_rel, TMP_GUID["scene"])
    return assets


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="agent25_audit_test_")
        self.assets = build_project(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_audit_classifies_links_and_placeholders(self):
        r = audit.scan_project(self.tmp)
        s = r["summary"]
        self.assertEqual(s["assets_total"], 16)
        self.assertEqual(s["duplicate_guid_count"], 0)
        self.assertEqual(s["orphan_or_bad_meta_count"], 0)
        self.assertEqual(s["missing_meta_count"], 1)
        self.assertEqual(s["missing_meta_cs_scripts"], 1)
        self.assertEqual(s["missing_meta_other"], 0)
        # unresolved only the deadbeef script guid
        self.assertEqual(list(r["unresolved_guid_locations"]), ["deadbeefdeadbeefdeadbeefdeadbeef"])
        self.assertEqual(s["missing_script_guid_docs"], 1)
        self.assertEqual(r["missing_scripts"][0]["component_fileID"], 4)
        self.assertEqual(r["missing_scripts"][0]["go_fileID"], 5)
        self.assertEqual(r["missing_scripts"][0]["go_name"], "WithMissing")
        self.assertTrue(r["missing_scripts"][0]["go_has_component_ref"])
        self.assertEqual([m["component_fileID"] for m in r["scriptless_monobehaviours"]], [8])
        # TMP fonts
        self.assertEqual(s["tmp_font_assets_total"], 2)
        self.assertEqual(s["tmp_font_assets_dynamic"], 1)
        self.assertEqual(s["tmp_font_assets_static"], 1)
        self.assertEqual(s["tmp_font_assets_static_with_glyphs"], 1)
        self.assertEqual(s["tmp_font_assets_dynamic_cleared_1x1"], 1)
        self.assertEqual(s["tmp_font_assets_source_guid_mismatch"], 1)
        self.assertEqual(s["tmp_font_assets_creation_guid_mismatch"], 1)
        dyn = [f for f in r["tmp_font_assets"] if f["atlas_population_mode"] == 1][0]
        self.assertEqual(dyn["glyph_count"], 0)
        self.assertEqual(dyn["character_count"], 0)
        self.assertTrue(dyn["atlases"][0]["placeholder_1x1"])
        self.assertEqual(dyn["atlases"][0]["isReadable"], 1)
        self.assertIn("INFO_DYNAMIC_ATLAS_CLEARED_ON_BUILD", dyn["issues"])
        self.assertIn("WARN_TMP_SOURCE_FONT_GUID_MISMATCH", dyn["issues"])
        self.assertNotIn("ERR_DYNAMIC_FONT_ATLAS_NOT_READABLE", dyn["issues"])
        stat = [f for f in r["tmp_font_assets"] if f["atlas_population_mode"] == 0][0]
        self.assertEqual((stat["glyph_count"], stat["character_count"]), (1, 1))
        self.assertNotIn("ERR_STATIC_FONT_NO_GLYPHS", stat["issues"])
        # Placeholders
        self.assertEqual(s["placeholder_1x1_png_total"], 2)
        cls = {p["path"]: p["classification"] for p in r["placeholder_pngs"]}
        self.assertEqual(cls["Resources/fonts & materials/Test SDF Atlas.png"],
                         "TMP_dynamic_font_cleared_atlas")
        self.assertEqual(cls["Texture2D/White1px.png"],
                         "intentional_1x1_opaque_white_sprite")
        # material placeholder ref counted as INFO, not ERR
        self.assertNotIn("ERR_MATERIAL_TEXTURE_PLACEHOLDER", r["issues"])
        self.assertEqual(len(r["issues"]["INFO_MATERIAL_REF_DYNAMIC_CLEARED_TMP_ATLAS"]), 1)
        self.assertEqual(s["materials_texture_refs_cleared_tmp_atlas"], 1)
        # render fields
        mf = r["render_ref_fields"]["m_Font"]
        self.assertEqual(mf["by_status"], {"resolved": 1})
        ld = r["render_ref_fields"]["m_LightingDataAsset"]
        self.assertEqual(ld["by_status"], {"builtin": 1})
        self.assertEqual(ld["by_target"], {"builtin:builtin:unity_builtin_extra:fileID=20201": 1})
        self.assertEqual(
            audit.BUILTIN_GUIDS["0000000000000000e000000000000000"],
            "builtin:unity_default_resources",
        )
        self.assertEqual(
            audit.BUILTIN_GUIDS["0000000000000000f000000000000000"],
            "builtin:unity_builtin_extra",
        )
        ls = r["render_ref_fields"]["m_LightingSettings"]
        self.assertEqual(ls["by_status"], {"null_reference": 1})
        # baseline issues
        self.assertEqual(len(r["issues"]["ERR_MISSING_SCRIPT_GUID"]), 1)
        self.assertNotIn("ERR_MISSING_META", r["issues"])
        self.assertEqual(len(r["issues"]["INFO_SOURCE_SCRIPT_WITHOUT_META"]), 1)

    def test_cli_strict_and_compact_summary(self):
        out = os.path.join(self.tmp, "summary.json")
        p = subprocess.run([sys.executable, os.path.join(HERE, "audit_render_refs.py"),
                            "--project", self.tmp, "--summary-json", out, "--strict", "--quiet"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)  # unresolved script guid -> error
        data = rj(out)
        self.assertEqual(data["schema"], audit.SCHEMA)
        self.assertEqual(data["summary"]["missing_script_guid_docs"], 1)
        self.assertEqual(data["issues"]["ERR_MISSING_SCRIPT_GUID"]["count"], 1)

    def test_tmp_font_guid_fix_dry_run_apply_idempotent(self):
        dyn_rel = "Resources/fonts & materials/Test SDF.asset"
        stat_rel = "Resources/fonts & materials/Static SDF.asset"
        dyn_path = os.path.join(self.assets, dyn_rel)
        stat_path = os.path.join(self.assets, stat_rel)
        old_dyn = rb(dyn_path)
        old_stat = rb(stat_path)
        # check mode detects pending change
        res, rc, _ = fixfonts.run(self.tmp, apply=False, check=True)
        self.assertEqual(rc, 1)
        self.assertEqual(res["summary"]["dynamic_tmp_fonts"], 1)
        self.assertEqual(res["summary"]["pending_changes"], 1)
        self.assertEqual(res["summary"]["already_consistent"], 0)
        self.assertEqual(res["summary"]["skipped_static_or_other"], 1)
        self.assertEqual(rb(dyn_path), old_dyn)
        # apply
        res, rc, _ = fixfonts.run(self.tmp, apply=True, check=False)
        self.assertEqual(rc, 0)
        new_dyn = rb(dyn_path)
        self.assertNotEqual(new_dyn, old_dyn)
        self.assertTrue(new_dyn.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(new_dyn.count(b"\r\n"), old_dyn.count(b"\r\n"))
        old_lines = old_dyn.splitlines(keepends=True)
        new_lines = new_dyn.splitlines(keepends=True)
        diffs = [(o, n) for o, n in zip(old_lines, new_lines) if o != n]
        self.assertEqual(len(diffs), 2)
        for o, n in diffs:
            self.assertIn(b"9" * 32, o)
            self.assertIn(TMP_GUID["font_test"].encode(), n)
            self.assertEqual(o.replace(b"9" * 32, TMP_GUID["font_test"].encode()), n)
        self.assertEqual(rb(stat_path), old_stat)
        # second apply/idempotent + check clean
        res2, rc2, _ = fixfonts.run(self.tmp, apply=True, check=False)
        self.assertEqual(rc2, 0)
        self.assertEqual(res2["summary"]["pending_changes"], 0)
        self.assertEqual(res2["summary"]["already_consistent"], 1)
        _, rc3, _ = fixfonts.run(self.tmp, apply=False, check=True)
        self.assertEqual(rc3, 0)
        # JSON public result contains no binary
        pub = fixfonts.public_result(res)
        self.assertNotIn("_new_raw", pub["files"][0])

    def test_tmp_font_guid_fix_refuses_unresolved_source(self):
        dyn_path = os.path.join(self.assets, "Resources/fonts & materials/Test SDF.asset")
        raw = rb(dyn_path)
        raw2 = raw.replace(TMP_GUID["font_test"].encode(), b"f" * 32)
        write_bytes(dyn_path, raw2)
        res, rc, _ = fixfonts.run(self.tmp, apply=True, check=False)
        self.assertEqual(rc, 1)
        self.assertEqual(res["summary"]["errors"], 1)
        self.assertEqual(rb(dyn_path), raw2)


def massage_scene(extra_field=False, include_1388=True):
    mb1108_extra = "  debugField: 1\n" if extra_field else ""
    mb1388 = f"""--- !u!114 &1388
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: 308}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: b59dea4edaf6998877c99268e575505e, type: 3}}
  m_Name:
  m_EditorClassIdentifier:
""" if include_1388 else ""
    comp1388 = "  - component: {fileID: 1388}\n" if include_1388 else ""
    return f"""%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!1 &71
GameObject:
  serializedVersion: 6
  m_Component:
  - component: {{fileID: 728}}
  - component: {{fileID: 1109}}
  - component: {{fileID: 1108}}
  m_Layer: 5
  m_Name: ActionOrder
  m_IsActive: 1
--- !u!224 &728
RectTransform:
  m_GameObject: {{fileID: 71}}
--- !u!114 &1109
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_GameObject: {{fileID: 71}}
  m_Script: {{fileID: 11500000, guid: 43cacd27fb9ab3bc8d4bb2ef25431e8d, type: 3}}
  m_Name:
--- !u!114 &1108
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: 71}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: dbbf95a7d8276e45c738f588a71798c2, type: 3}}
  m_Name:
  m_EditorClassIdentifier:
{mb1108_extra}--- !u!1 &308
GameObject:
  serializedVersion: 6
  m_Component:
  - component: {{fileID: 375}}
{comp1388}  m_Layer: 0
  m_Name: Debug
  m_IsActive: 1
--- !u!4 &375
Transform:
  m_GameObject: {{fileID: 308}}
{mb1388}--- !u!114 &1389
MonoBehaviour:
  m_GameObject: {{fileID: 310}}
  m_Script: {{fileID: 11500000, guid: 6443aa436fd8b7da9457e5fac8c862e0, type: 3}}
"""


class MassageRoomPruneTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="agent25_prune_test_")
        self.assets = os.path.join(self.tmp, "Assets")
        os.makedirs(os.path.join(self.assets, "Scenes"), exist_ok=True)
        # Valid script meta for the unrelated script guid used in scene
        write_text(os.path.join(self.assets, "Scripts", "Other.cs"), "public class Other {}\n")
        write_meta(self.assets, "Scripts/Other.cs", "43cacd27fb9ab3bc8d4bb2ef25431e8d")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_scene(self, text, bom=False, eol="\n"):
        scene = os.path.join(self.assets, "Scenes", "MassageRoom.unity")
        write_text(scene, text, bom=bom, eol=eol)
        return scene

    def test_dry_run_apply_idempotent_verify(self):
        scene = self.write_scene(massage_scene())
        before = rb(scene)
        res = prune.inspect_scene(self.tmp, scene)
        self.assertEqual(res["state"], "needs_prune")
        self.assertEqual(res["errors"], [])
        self.assertEqual(res["removed_doc_count"], 2)
        self.assertEqual(res["removed_component_ref_count"], 2)
        self.assertEqual(res["removed_line_count"], 26)
        self.assertEqual(res["scene_sha256_before"], hashlib.sha256(before).hexdigest())
        # verify mode fails before prune
        rc = prune.main(["--project", self.tmp, "--verify", "--quiet"])
        self.assertEqual(rc, 1)
        # dry-run via CLI does not write
        plan_json = os.path.join(self.tmp, "plan.json")
        rc = prune.main(["--project", self.tmp, "--json", plan_json, "--quiet"])
        self.assertEqual(rc, 0)
        self.assertEqual(rb(scene), before)
        plan = rj(plan_json)
        self.assertEqual(plan["state"], "needs_prune")
        self.assertEqual(plan["removed_line_count"], 26)
        # apply
        rc = prune.main(["--project", self.tmp, "--apply", "--quiet"])
        self.assertEqual(rc, 0)
        after = rb(scene)
        self.assertNotEqual(after, before)
        text = after.decode("utf-8")
        self.assertNotIn("dbbf95a7d8276e45c738f588a71798c2", text)
        self.assertNotIn("b59dea4edaf6998877c99268e575505e", text)
        self.assertNotIn("&1108", text)
        self.assertNotIn("&1388", text)
        self.assertIn("m_Name: ActionOrder", text)
        self.assertIn("m_Name: Debug", text)
        self.assertIn("&1109", text)
        self.assertIn("&1389", text)
        self.assertTrue(after.endswith(b"\n"))
        # second apply no-op / verify clean
        res2 = prune.inspect_scene(self.tmp, scene)
        self.assertEqual(res2["state"], "already_pruned")
        self.assertEqual(res2["errors"], [])
        rc2 = prune.main(["--project", self.tmp, "--apply", "--quiet"])
        self.assertEqual(rc2, 0)
        self.assertEqual(rb(scene), after)
        rc3 = prune.main(["--project", self.tmp, "--verify", "--quiet"])
        self.assertEqual(rc3, 0)

    def test_preserves_bom_and_crlf(self):
        scene = self.write_scene(massage_scene(), bom=True, eol="\r\n")
        before = rb(scene)
        res = prune.inspect_scene(self.tmp, scene)
        self.assertEqual(res["state"], "needs_prune")
        self.assertEqual(res["errors"], [])
        rc = prune.main(["--project", self.tmp, "--apply", "--quiet"])
        self.assertEqual(rc, 0)
        after = rb(scene)
        self.assertTrue(after.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(after.count(b"\r\n"), before.count(b"\r\n") - 26)
        self.assertEqual(after.count(b"\n"), before.count(b"\n") - 26)
        self.assertEqual(prune.inspect_scene(self.tmp, scene)["state"], "already_pruned")

    def test_refuses_extra_serialized_field(self):
        scene = self.write_scene(massage_scene(extra_field=True))
        before = rb(scene)
        res = prune.inspect_scene(self.tmp, scene)
        self.assertEqual(res["state"], "needs_prune")
        self.assertTrue(any("serialized fields" in e for e in res["errors"]))
        rc = prune.main(["--project", self.tmp, "--apply", "--quiet"])
        self.assertEqual(rc, 1)
        self.assertEqual(rb(scene), before)

    def test_refuses_partial_and_resolved_script_guid(self):
        scene = self.write_scene(massage_scene(include_1388=False))
        res = prune.inspect_scene(self.tmp, scene)
        self.assertEqual(res["state"], "partial")
        self.assertEqual(prune.main(["--project", self.tmp, "--apply", "--quiet"]), 1)
        # resolved script guid -> refuse
        self.write_scene(massage_scene())
        write_text(os.path.join(self.assets, "Scripts", "Debug.cs"), "public class MassageDebugTool {}\n")
        write_meta(self.assets, "Scripts/Debug.cs", "dbbf95a7d8276e45c738f588a71798c2")
        res2 = prune.inspect_scene(self.tmp, scene)
        self.assertEqual(res2["state"], "needs_prune")
        self.assertTrue(any("now resolves" in e for e in res2["errors"]))
        self.assertEqual(prune.main(["--project", self.tmp, "--apply", "--quiet"]), 1)

    def test_expected_sha256_gate(self):
        scene = self.write_scene(massage_scene())
        before = rb(scene)
        good = hashlib.sha256(before).hexdigest()
        self.assertEqual(prune.main(["--project", self.tmp, "--apply", "--quiet",
                                     "--expected-sha256", "0" * 64]), 1)
        self.assertEqual(rb(scene), before)
        self.assertEqual(prune.main(["--project", self.tmp, "--apply", "--quiet",
                                     "--expected-sha256", good]), 0)
        self.assertEqual(prune.inspect_scene(self.tmp, scene)["state"], "already_pruned")


if __name__ == "__main__":
    unittest.main()
