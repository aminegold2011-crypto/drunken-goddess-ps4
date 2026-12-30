#!/usr/bin/env python3
"""Synthetic tests for tools/assets/convert_models.py (task x08).

Run from the repository root:

  python tests/assets/test_convert_models.py -v
  python -m unittest discover -s tests/assets -p "test_convert_models.py" -v

Everything here is synthetic: tiny generated PNG/GLB/material JSON fixtures in temporary
directories. No original game content is read or produced.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
if str(TOOLS_ASSETS) not in sys.path:
    sys.path.insert(0, str(TOOLS_ASSETS))

import convert_models as cm  # noqa: E402

BUILD_TOOL = TOOLS_ASSETS / "build_manifest.py"


# ---------------------------------------------------------------------------
# Synthetic fixture builders
# ---------------------------------------------------------------------------


def make_png(width: int = 2, height: int = 2, rgba: tuple[int, int, int, int] = (255, 0, 0, 255)) -> bytes:
    """Create a valid RGBA8 non-interlaced PNG with correct CRCs and scanlines."""
    raw_rows = bytearray()
    for _y in range(height):
        raw_rows.append(0)  # filter type None
        for _x in range(width):
            raw_rows.extend(rgba)
    idat = zlib.compress(bytes(raw_rows), 9)

    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", idat)
        + chunk(b"IEND", b"")
    )


def pad4(data: bytes) -> bytes:
    rem = len(data) % 4
    return data if rem == 0 else data + b"\x00" * (4 - rem)


def build_glb(
    *,
    material_name: str = "MI_TestMat",
    image_name: str = "T_Test_BaseColor",
    png: bytes | None = None,
    positions: list[tuple[float, float, float]] | None = None,
    indices: list[int] | None = None,
    external_uri: bool = False,
) -> bytes:
    """Build a minimal valid GLB (4 verts, 2 triangles, one embedded PNG material)."""
    if positions is None:
        positions = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)]
    if indices is None:
        indices = [0, 1, 2, 0, 2, 3]
    if png is None:
        png = make_png()

    nverts = len(positions)
    idx_bytes = pad4(struct.pack("<" + "H" * len(indices), *indices))
    pos_bytes = pad4(b"".join(struct.pack("<3f", *p) for p in positions))
    nrm_bytes = pad4(b"".join(struct.pack("<3f", 0.0, 0.0, 1.0) for _ in range(nverts)))
    uv_bytes = pad4(b"".join(struct.pack("<2f", 0.0, 0.0) for _ in range(nverts)))

    bin_data = bytearray()
    buffer_views = []
    accessors = []

    def add_view(data: bytes) -> int:
        while len(bin_data) % 4:
            bin_data.append(0)
        bv = {"buffer": 0, "byteOffset": len(bin_data), "byteLength": len(data)}
        bin_data.extend(data)
        buffer_views.append(bv)
        return len(buffer_views) - 1

    # accessor 0: indices
    bv_idx = add_view(idx_bytes)
    accessors.append({
        "bufferView": bv_idx, "componentType": 5123, "count": len(indices), "type": "SCALAR",
    })
    # accessor 1: POSITION (must carry min/max)
    bv_pos = add_view(pos_bytes)
    pmin = [min(p[k] for p in positions) for k in range(3)]
    pmax = [max(p[k] for p in positions) for k in range(3)]
    accessors.append({
        "bufferView": bv_pos, "componentType": 5126, "count": nverts, "type": "VEC3",
        "min": pmin, "max": pmax,
    })
    # accessor 2: NORMAL
    bv_nrm = add_view(nrm_bytes)
    accessors.append({
        "bufferView": bv_nrm, "componentType": 5126, "count": nverts, "type": "VEC3",
    })
    # accessor 3: TEXCOORD_0
    bv_uv = add_view(uv_bytes)
    accessors.append({
        "bufferView": bv_uv, "componentType": 5126, "count": nverts, "type": "VEC2",
    })

    if external_uri:
        image = {"name": image_name, "uri": "T_Test_BaseColor.png", "mimeType": "image/png"}
    else:
        while len(bin_data) % 4:
            bin_data.append(0)
        bv_img = add_view(png)
        image = {"name": image_name, "bufferView": bv_img, "mimeType": "image/png"}

    gltf = {
        "asset": {"version": "2.0", "generator": "x08-test-fixture"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "Root"}],
        "meshes": [{
            "name": "Mesh",
            "primitives": [{
                "attributes": {"POSITION": 1, "NORMAL": 2, "TEXCOORD_0": 3},
                "indices": 0,
                "material": 0,
                "mode": 4,
            }],
        }],
        "materials": [{
            "name": material_name,
            "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0},
        }],
        "textures": [{"source": 0, "sampler": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        "images": [image],
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": 0}],
    }
    # Pad BIN to a 4-byte boundary and record the exact length.
    while len(bin_data) % 4:
        bin_data.append(0)
    gltf["buffers"][0]["byteLength"] = len(bin_data)

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4:
        json_bytes += b" "
    total = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    header = struct.pack("<4sII", b"glTF", 2, total)
    json_chunk = struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
    bin_chunk = struct.pack("<I4s", len(bin_data), b"BIN\x00") + bytes(bin_data)
    return header + json_chunk + bin_chunk


def ue_bounds_from_positions(positions: list[tuple[float, float, float]]) -> dict[str, list[float]]:
    """Inverse of x08's glTF->UE mapping: glTF (x,y,z) = UE (x,z,y) * 0.01."""
    pmin = [min(p[k] for p in positions) for k in range(3)]
    pmax = [max(p[k] for p in positions) for k in range(3)]
    return {
        "min": [pmin[0] * 100.0, pmin[2] * 100.0, pmin[1] * 100.0],
        "max": [pmax[0] * 100.0, pmax[2] * 100.0, pmax[1] * 100.0],
    }


def base_material_params() -> dict:
    return {
        "BlendMode": 1,
        "ShadingModel": 0,
        "Textures": {
            "Texture00": {"ObjectName": "Texture2D'T_Test_BaseColor'", "ObjectPath": "/Game/Test/T_Test_BaseColor.0"},
            "Texture01": {"AssetPathName": "/Game/Test/MT_Test.MT_Test", "SubPathString": ""},
            "Texture02": {"ObjectName": "Texture2D'T_Missing'", "ObjectPath": "/Game/Test/T_Missing.0"},
            "Texture03": {"ObjectName": "PhysicalMaterial'PM_Test'", "ObjectPath": "/Game/Test/PM_Test.0"},
            "Texture04": None,
        },
        "Colors": {"Tint": {"R": 1.0, "G": 0.5, "B": 0.0, "A": 1.0, "Hex": "FF8000"}},
        "Scalars": {"Roughness": 0.5, "Brightness": 2},
        "Switches": {"UseX": True, "Other": False},
        "Properties": {
            "bIncludedInBaseGame": True,
            "TwoSided": False,
            "BasePropertyOverrides": {
                "BlendMode": "EBlendMode::BLEND_Masked",
                "ShadingModel": "EMaterialShadingModel::MSM_Unlit",
                "OpacityMaskClipValue": 0.3333,
                "UsageFlags": 4194304,
            },
            "ReferencedDefaultTextures": [
                None,
                {"ObjectName": "Texture2D'T_Test_BaseColor'", "ObjectPath": "/Game/Test/T_Test_BaseColor.0"},
                {"ObjectName": "Texture2D'EngineBlack'", "ObjectPath": "/Engine/EngineResources/Black.0"},
            ],
        },
        "HasTopDiffuse": False,
        "HasTopNormals": False,
        "HasTopSpecularMasks": False,
        "HasTopEmissive": False,
        "IsTranslucent": False,
        "IsNull": False,
    }


def conversion(status: str, fmt: str | None, output: str | None, data: bytes | None) -> dict:
    return {
        "status": status,
        "format": fmt,
        "output": output,
        "bytes": len(data) if data is not None else 0,
        "sha256": hashlib.sha256(data).hexdigest() if data is not None else None,
        "error": None,
    }


class FixtureCache:
    """Builds a self-contained synthetic e05 cache + inventories in a temp dir."""

    def __init__(self, root: Path):
        self.root = root
        self.cache = root / "cache"
        self.cache.mkdir()
        self.inventory_path = root / "model_inventory.json"
        self.texture_inventory_path = root / "texture_inventory.json"
        self.out_root = root / "runtime"
        self.fragment_path = root / "model_fragment.json"
        self.summary_path = root / "summary.json"
        self.png = make_png()
        self.glb_alpha = build_glb(material_name="MI_TestMat", image_name="T_Test_BaseColor", png=self.png)
        self.glb_beta = build_glb(material_name="WorldGridMaterial", image_name="T_Test_BaseColor", png=self.png)
        self.glb_null = build_glb(material_name="lambert1", image_name="T_Test_BaseColor", png=self.png)
        self.mat_params = base_material_params()
        self.mat_params_2 = {
            **base_material_params(),
            "BlendMode": 2,
            "IsTranslucent": True,
            "Textures": {},
            "Properties": {"bIncludedInBaseGame": True},
        }
        self.mat_raw_1 = json.dumps(self.mat_params, indent=2).encode("utf-8")
        self.mat_raw_2 = json.dumps(self.mat_params_2, indent=2).encode("utf-8")

        mesh_specs = [
            ("SM_Alpha", "MI_TestMat", "MaterialInstanceConstant", "/Game/Test/MI_TestMat", self.glb_alpha,
             [{"slot": "Mat0", "material": "MI_TestMat", "class": "MaterialInstanceConstant", "package": "/Game/Test/MI_TestMat"}]),
            ("SM_Beta", "WorldGridMaterial", "Material", "/Engine/EngineMaterials/WorldGridMaterial", self.glb_beta,
             [{"slot": "Mat0", "material": "WorldGridMaterial", "class": "Material", "package": "/Engine/EngineMaterials/WorldGridMaterial"}]),
            ("SM_Null", None, None, None, self.glb_null,
             [{"slot": "lambert1", "material": None, "class": None, "package": None}]),
        ]
        positions = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)]
        bounds = ue_bounds_from_positions(positions)

        manifest_meshes = []
        inv_meshes = []
        for name, _mat, _cls, _pkg, glb, slots in mesh_specs:
            rel = f"meshes/gltf/Game/Content/Test/{name}.glb"
            p = self.cache / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(glb)
            conv = conversion("converted", "gltf2", rel, glb)
            inv_meshes.append({
                "path": f"Game/Content/Test/{name}.uasset",
                "assetPath": f"/Game/Test/{name}",
                "name": name,
                "class": "StaticMesh",
                "triangles": 2,
                "vertices": 4,
                "rawLods": 1,
                "lodTriangles": [2],
                "nanite": False,
                "bounds": bounds,
                "materials": slots,
                "conversion": conv,
            })
            manifest_meshes.append({"path": f"Game/Content/Test/{name}.uasset", "conversion": conv})

        mat_specs = [
            ("MI_TestMat", "MaterialInstanceConstant", "/Game/Test/MI_TestMat", self.mat_params, self.mat_raw_1),
            ("M_TestMat", "Material", "/Game/Test/M_TestMat", self.mat_params_2, self.mat_raw_2),
        ]
        manifest_materials = []
        inv_materials = []
        for name, cls, asset_path, params, raw in mat_specs:
            rel = f"materials/Game/Content/Test/{name}.json"
            p = self.cache / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(raw)
            conv = conversion("converted", "material-params-json", rel, raw)
            inv_materials.append({
                "path": f"Game/Content/Test/{name}.uasset",
                "assetPath": asset_path,
                "name": name,
                "class": cls,
                "params": params,
                "conversion": conv,
            })
            manifest_materials.append({"path": f"Game/Content/Test/{name}.uasset", "conversion": conv})
        inv_materials.append({
            "path": "Game/Content/Test/MF_TestFunc.uasset",
            "assetPath": "/Game/Test/MF_TestFunc",
            "name": "MF_TestFunc",
            "class": "MaterialFunction",
            "params": None,
            "conversion": conversion("not_applicable", None, None, None),
        })
        manifest_materials.append({
            "path": "Game/Content/Test/MF_TestFunc.uasset",
            "conversion": conversion("not_applicable", None, None, None),
        })

        manifest = {
            "schema": "dgps4.model_extraction_manifest.v1",
            "generator": {"tool": "test-fixture"},
            "assets": {
                "staticMeshes": manifest_meshes,
                "paperFlipbooks": [],
                "materials": manifest_materials,
            },
            "samples": [],
        }
        (self.cache / "extraction_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        inventory = {
            "schema": "dgps4.model_inventory.v1",
            "generator": "x08-test-fixture",
            "summary": {},
            "assets": {
                "staticMeshes": inv_meshes,
                "paperFlipbooks": [],
                "paperSprites": [],
                "materials": inv_materials,
                "famAnimationDataAssets": [],
            },
        }
        self.inventory_path.write_text(json.dumps(inventory, indent=2), encoding="utf-8")

        tex_inventory = {
            "schema": "dgps4.textures.inventory.v1",
            "summary": {"extracted": 1, "skipped": 1},
            "textures": [
                {
                    "asset_path": "/Game/Test/T_Test_BaseColor",
                    "export_name": "T_Test_BaseColor",
                    "status": "extracted",
                    "asset_class": "Texture2D",
                    "export_class": "UTexture2D",
                    "width": 2,
                    "height": 2,
                    "container_format": "png",
                    "decoded_pixel_format": "rgba8",
                    "mip_count": 1,
                    "converted_filename": "T_Test_BaseColor.png",
                    "converted_bytes": len(self.png),
                    "size_category": "small",
                },
                {
                    "asset_path": "/Game/Test/MT_Test",
                    "export_name": "MT_Test",
                    "status": "skipped",
                    "asset_class": "MediaTexture",
                    "export_class": "UMediaTexture",
                },
            ],
        }
        self.texture_inventory_path.write_text(json.dumps(tex_inventory, indent=2), encoding="utf-8")

    def convert(self, **kwargs):
        return cm.convert(
            cache_root=self.cache,
            inventory_path=self.inventory_path,
            texture_inventory_path=self.texture_inventory_path,
            out_root=self.out_root,
            fragment_path=self.fragment_path,
            source_root=kwargs.pop("source_root", "runtime-cache"),
            **kwargs,
        )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class GlbValidationTests(unittest.TestCase):
    def test_valid_glb_summary(self):
        png = make_png()
        data = build_glb(png=png)
        info = cm.parse_glb_bytes(data, "valid.glb")
        self.assertEqual(info["triangle_count"], 2)
        self.assertEqual(info["position_count"], 4)
        self.assertEqual(info["primitive_count"], 1)
        self.assertEqual(info["indexed_primitive_count"], 1)
        self.assertEqual(info["material_names"], ["MI_TestMat"])
        self.assertEqual(info["image_count"], 1)
        self.assertEqual(info["images"][0]["width"], 2)
        self.assertEqual(info["images"][0]["height"], 2)
        self.assertEqual(info["images"][0]["sha256"], hashlib.sha256(png).hexdigest())
        self.assertEqual(info["bounds"]["min"], [0.0, 0.0, 0.0])
        self.assertEqual(info["bounds"]["max"], [1.0, 1.0, 0.0])
        self.assertEqual(info["material_texture_refs"], 1)

    def _bad(self, data: bytes):
        with self.assertRaises(cm.GlbValidationError) as ctx:
            cm.parse_glb_bytes(data, "bad.glb")
        return str(ctx.exception)

    def test_rejects_bad_framing(self):
        good = build_glb()
        self.assertIn("magic", self._bad(b"XXXX" + good[4:]))
        self.assertIn("version", self._bad(good[:4] + struct.pack("<I", 3) + good[8:]))
        self.assertIn("file size", self._bad(good[:-4]))
        self.assertIn("too small", self._bad(b"glTF"))

    def test_rejects_external_image_uri(self):
        msg = self._bad(build_glb(external_uri=True))
        self.assertIn("external/data uri", msg)

    def test_rejects_bad_png_crc(self):
        good = build_glb()
        idx = good.index(b"IDAT")
        bad = bytearray(good)
        bad[idx + 5] ^= 0xFF  # flip IDAT payload byte, keep chunk framing
        msg = self._bad(bytes(bad))
        self.assertIn("PNG CRC mismatch", msg)

    def test_rejects_index_out_of_range(self):
        msg = self._bad(build_glb(indices=[0, 1, 2, 0, 2, 99]))
        self.assertIn("index range", msg)

    def test_rejects_non_finite_position(self):
        positions = [(0.0, 0.0, 0.0), (float("nan"), 0.0, 0.0), (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)]
        # JSON can't carry NaN unless allow_nan; build valid GLB then patch BIN float to NaN.
        good = bytearray(build_glb())
        # Find first POSITION float sequence (0.0,0.0,0.0)(1.0,0.0,0.0) in BIN.
        needle = struct.pack("<6f", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        pos = good.index(needle)
        patched = bytearray(good)
        struct.pack_into("<f", patched, pos + 12, float("nan"))
        msg = self._bad(bytes(patched))
        self.assertIn("non-finite POSITION", msg)

    def test_rejects_truncated_or_extra_chunks(self):
        good = build_glb()
        # Corrupt JSON chunk length to exceed file bounds.
        bad = bytearray(good)
        struct.pack_into("<I", bad, 12, len(good))
        self.assertIn("exceeds GLB length", self._bad(bytes(bad)))
        # Append a third chunk and update header length.
        extra = b"XXXX" + b"\x00" * 4
        bad2 = bytearray(good + extra)
        struct.pack_into("<I", bad2, 8, len(bad2))
        self.assertTrue("unexpected extra GLB chunk" in self._bad(bytes(bad2)) or "exceeds GLB length" in self._bad(bytes(bad2)))


class HelperTests(unittest.TestCase):
    def test_slugify_rules(self):
        used: set[str] = set()
        self.assertEqual(cm.slugify("SM_Alpha", used), "sm_alpha")
        second = cm.slugify("SM_Alpha", used)
        digest = hashlib.sha256(b"SM_Alpha").hexdigest()[:8]
        self.assertEqual(second, f"sm_alpha-{digest}")
        used2: set[str] = set()
        a = cm.slugify("Weird Name!!/Foo", used2)
        b = cm.slugify("Weird Name!!/Foo", used2)
        self.assertNotEqual(a, b)
        for s in (a, b):
            self.assertEqual(cm.path_problem(f"data/models/materials/{s}"), None)
        long = cm.slugify("X" * 120, set())
        self.assertLessEqual(len(long), 64)
        self.assertEqual(long[0].isalnum(), True)
        for reserved in ("CON", "nul", "Com1", "LPT9"):
            slug = cm.slugify(reserved, set())
            self.assertNotIn(slug.split(".", 1)[0], cm.RESERVED_DOS_NAMES, reserved)
            self.assertIsNone(cm.path_problem(f"models/static/{slug}"))

    def test_path_problem(self):
        self.assertIsNone(cm.path_problem("models/static/foo"))
        self.assertIsNotNone(cm.path_problem("Models/Static/Foo"))
        self.assertIsNotNone(cm.path_problem("ab"))
        self.assertIsNotNone(cm.path_problem("models/static/foo."))
        self.assertIsNotNone(cm.path_problem("models/static/con"))
        self.assertIsNotNone(cm.path_problem("models//foo"))

    def test_normalize_asset_path_and_object_name(self):
        self.assertEqual(cm.normalize_asset_path("/Game/A/Foo.0"), "/Game/A/Foo")
        self.assertEqual(cm.normalize_asset_path("/Game/A/Foo.Bar.0"), "/Game/A/Foo")
        self.assertEqual(cm.normalize_asset_path("/Game/A/Foo"), "/Game/A/Foo")
        self.assertEqual(cm.parse_object_name("Texture2D'T_Foo'"), ("Texture2D", "T_Foo"))
        self.assertEqual(cm.parse_object_name("NoQuotes"), (None, "NoQuotes"))


class ConverterTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="dg_x08_test_")
        self.root = Path(self._tmp.name)
        self.fx = FixtureCache(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_valid_conversion_end_to_end(self):
        summary = self.fx.convert()
        self.assertTrue(summary["ok"])
        self.assertEqual(summary["meshes"]["count"], 3)
        self.assertEqual(summary["meshes"]["triangles"], 6)
        self.assertEqual(summary["meshes"]["primitives"], 3)
        self.assertEqual(summary["meshes"]["indexed_primitives"], 3)
        self.assertEqual(summary["meshes"]["embedded_images"], 3)
        self.assertEqual(summary["meshes"]["unique_embedded_images"], 1)
        self.assertEqual(summary["meshes"]["game_material_bindings"], 1)
        self.assertEqual(summary["meshes"]["engine_default_bindings"], 1)
        self.assertEqual(summary["meshes"]["null_slot_bindings"], 1)
        self.assertEqual(summary["meshes"]["inventory_slots"], 3)
        self.assertEqual(summary["meshes"]["bounds_match_inventory_raw_lod"], 3)
        self.assertEqual(summary["meshes"]["unique_referenced_game_materials"], 1)

        self.assertEqual(summary["materials"]["materials"], 2)
        self.assertEqual(summary["materials"]["asset_classes"], {"Material": 1, "MaterialInstanceConstant": 1})
        self.assertEqual(summary["materials"]["blend_modes"], {"masked": 1, "translucent": 1})
        self.assertEqual(summary["materials"]["shading_models"], {"unlit": 2})
        self.assertEqual(summary["materials"]["runtime"]["d04_blend_modes"], {"alpha": 1, "unsupported": 1})
        self.assertEqual(summary["materials"]["runtime"]["requires_alpha_test"], 1)
        self.assertEqual(summary["materials"]["runtime"]["requires_additive_blend"], 0)
        self.assertEqual(summary["materials"]["runtime"]["d04_shading_supported"], 2)
        self.assertEqual(summary["materials"]["material_functions_not_applicable"], 1)

        tr = summary["materials"]["texture_references"]
        self.assertEqual(tr["slot_references"], 5)  # MI_TestMat has 5 slots; M_TestMat has 0
        self.assertEqual(tr["default_texture_references"], 3)  # all entries in ReferencedDefaultTextures
        self.assertEqual(tr["total_references"], 8)
        self.assertEqual(tr["resolved_inventory"], 3)  # T_Test_BaseColor (slot+default), MT_Test (slot)
        self.assertEqual(tr["extracted"], 2)
        self.assertEqual(tr["skipped"], 1)
        self.assertEqual(tr["missing_from_inventory"], 2)  # T_Missing slot + EngineBlack default
        self.assertEqual(tr["non_texture_references"], 1)   # PM_Test
        self.assertEqual(tr["null_references"], 2)          # Texture04 slot + default[0]
        self.assertEqual(tr["object_references"], 5)        # 3 slots + 2 defaults
        self.assertEqual(tr["soft_object_path_references"], 1)  # Texture01 soft path
        self.assertEqual(tr["unique_inventory_assets"], 2)
        self.assertEqual(tr["unique_extracted_assets"], 1)
        self.assertEqual(tr["unique_skipped_assets"], 1)
        self.assertEqual(tr["unique_missing_assets"], 2)  # T_Missing + /Engine/EngineResources/Black
        self.assertEqual(tr["unique_texture_assets"], 4)

        self.assertEqual(summary["embedded_images"], {"resolved": 3, "unresolved": 0, "ambiguous": 0, "dimension_mismatch": 0})

        self.assertEqual(summary["entries"]["total"], 7)  # 3 meshes + 2 materials + index + catalog
        self.assertEqual(summary["entries"]["raw"], 3)
        self.assertEqual(summary["entries"]["data"], 4)
        self.assertEqual(summary["entries"]["mesh_payload_bytes"], sum(len(x) for x in (self.fx.glb_alpha, self.fx.glb_beta, self.fx.glb_null)))

        # Raw GLB payloads are byte-identical to cache outputs.
        for name, glb in (("sm_alpha", self.fx.glb_alpha), ("sm_beta", self.fx.glb_beta), ("sm_null", self.fx.glb_null)):
            out = self.fx.out_root / "models" / "static" / f"{name}.glb"
            self.assertEqual(out.read_bytes(), glb)
            self.assertEqual(hashlib.sha256(out.read_bytes()).hexdigest(), hashlib.sha256(glb).hexdigest())

        # Material payload normalization.
        mat_path = self.fx.out_root / "data" / "models" / "materials" / "mi_testmat.json"
        mat_bytes = mat_path.read_bytes()
        self.assertTrue(mat_bytes.endswith(b"\n"))
        self.assertEqual(mat_bytes, cm.canonical_json_bytes(json.loads(mat_bytes.decode("utf-8"))))
        mat = json.loads(mat_bytes.decode("utf-8"))
        self.assertEqual(mat["schema"], cm.MATERIAL_SCHEMA)
        self.assertEqual(mat["name"], "MI_TestMat")
        self.assertEqual(mat["canonical_path"], "data/models/materials/mi_testmat")
        self.assertEqual(mat["blend_mode"], {"code": 1, "name": "masked", "ue_name": "BLEND_Masked"})
        self.assertEqual(mat["shading_model"], {"code": 0, "name": "unlit", "ue_name": "MSM_Unlit"})
        self.assertFalse(mat["flags"]["is_translucent"])
        self.assertEqual(mat["scalars"], {"Brightness": 2.0, "Roughness": 0.5})
        self.assertEqual(mat["switches"], {"Other": False, "UseX": True})
        self.assertEqual(mat["colors"]["Tint"], {"a": 1.0, "b": 0.0, "g": 0.5, "hex": "FF8000", "r": 1.0})
        t0 = mat["textures"]["Texture00"]
        self.assertEqual(t0["reference_format"], "object_ref")
        self.assertEqual(t0["resolution"], "inventory")
        self.assertEqual(t0["asset_path"], "/Game/Test/T_Test_BaseColor")
        self.assertEqual(t0["object_name"], "Texture2D'T_Test_BaseColor'")
        self.assertEqual(t0["object_path"], "/Game/Test/T_Test_BaseColor.0")
        self.assertEqual(t0["inventory"]["status"], "extracted")
        self.assertEqual(t0["class"], "Texture2D")
        self.assertEqual(t0["name"], "T_Test_BaseColor")
        t1 = mat["textures"]["Texture01"]
        self.assertEqual(t1["reference_format"], "soft_object_path")
        self.assertEqual(t1["resolution"], "inventory")
        self.assertEqual(t1["inventory"]["status"], "skipped")
        self.assertEqual(t1["asset_path"], "/Game/Test/MT_Test")
        self.assertEqual(t1["class"], "MediaTexture")
        self.assertEqual(t1["name"], "MT_Test")
        self.assertEqual(t1["object_name"], "/Game/Test/MT_Test.MT_Test")
        self.assertEqual(mat["textures"]["Texture02"]["resolution"], "missing")
        self.assertEqual(mat["textures"]["Texture03"]["resolution"], "non_texture")
        t4 = mat["textures"]["Texture04"]
        self.assertEqual(t4["reference_format"], "null")
        self.assertEqual(t4["resolution"], "null")
        self.assertIsNone(t4["asset_path"])
        self.assertIsNone(t4["inventory"])
        d0 = mat["referenced_default_textures"][0]
        self.assertEqual(d0["reference_format"], "null")
        self.assertEqual(d0["resolution"], "null")
        self.assertEqual(mat["referenced_default_textures"][1]["resolution"], "inventory")
        self.assertEqual(mat["referenced_default_textures"][2]["resolution"], "missing")
        self.assertEqual(mat["property_summary"]["base_property_overrides"], {
            "blend_mode": "BLEND_Masked", "shading_model": "MSM_Unlit",
            "opacity_mask_clip_value": 0.3333, "usage_flags": 4194304,
        })
        self.assertEqual(mat["property_summary"]["two_sided"], False)
        self.assertFalse(mat["runtime"]["d04_blend_mode_available"])
        self.assertTrue(mat["runtime"]["requires_alpha_test"])
        self.assertFalse(mat["runtime"]["mesh_renderable_now"])

        # Material index.
        index_bytes = (self.fx.out_root / "data" / "models" / "materials" / "index.json").read_bytes()
        index = json.loads(index_bytes.decode("utf-8"))
        self.assertEqual(index["schema"], cm.MATERIAL_INDEX_SCHEMA)
        self.assertEqual(index["by_name"], {
            "M_TestMat": "data/models/materials/m_testmat",
            "MI_TestMat": "data/models/materials/mi_testmat",
        })
        self.assertEqual(index["by_asset_path"]["/Game/Test/MI_TestMat"], "data/models/materials/mi_testmat")
        self.assertEqual(index["summary"]["materials"], 2)

        # Catalog.
        catalog = json.loads((self.fx.out_root / "data" / "models" / "catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(catalog["schema"], cm.CATALOG_SCHEMA)
        self.assertFalse(catalog["runtime_scope"]["models_renderable_now"])
        self.assertFalse(catalog["runtime_scope"]["materials_renderable_now"])
        self.assertEqual([m["name"] for m in catalog["meshes"]], ["SM_Alpha", "SM_Beta", "SM_Null"])
        alpha, beta, null = catalog["meshes"]
        self.assertEqual(alpha["deps"], ["data/models/materials/mi_testmat"])
        self.assertEqual(alpha["materials"][0]["resolution"], "game_material")
        self.assertEqual(alpha["materials"][0]["entry_path"], "data/models/materials/mi_testmat")
        self.assertEqual(alpha["bounds"]["max"], [1.0, 1.0, 0.0])
        self.assertEqual(alpha["inventory_bounds_ue_cm"], ue_bounds_from_positions(positions=[(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)]))
        self.assertTrue(alpha["bounds_match_inventory_raw_lod"])
        self.assertEqual(beta["materials"][0]["resolution"], "engine_default")
        self.assertEqual(beta["deps"], [])
        self.assertEqual(null["materials"][0]["resolution"], "null_slot")
        self.assertEqual(null["slots"][0]["resolution"], "null_slot")
        self.assertEqual(null["deps"], [])

        # Fragment structure.
        frag = json.loads(self.fx.fragment_path.read_text(encoding="utf-8"))
        self.assertEqual(frag["schema"], "dg.asset-fragment/1")
        self.assertEqual(frag["producer"], cm.PRODUCER)
        self.assertEqual(frag["source_root"], "runtime-cache")
        paths = [e["path"] for e in frag["entries"]]
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(len(paths), len(set(paths)))
        for e in frag["entries"]:
            self.assertIsNone(cm.path_problem(e["path"]), e["path"])
        by_path = {e["path"]: e for e in frag["entries"]}
        self.assertEqual(by_path["models/static/sm_alpha"]["type"], "raw")
        self.assertEqual(by_path["models/static/sm_alpha"]["format"], "glb")
        self.assertEqual(by_path["models/static/sm_alpha"]["meta"], {"category": "model_glb"})
        self.assertEqual(by_path["models/static/sm_alpha"]["deps"], ["data/models/materials/mi_testmat"])
        self.assertEqual(by_path["data/models/materials/mi_testmat"]["type"], "data")
        self.assertEqual(by_path["data/models/materials/mi_testmat"]["meta"], {
            "dataset": "model_material", "encoding": "utf-8", "schema": cm.MATERIAL_SCHEMA,
        })
        self.assertEqual(by_path["data/models/catalog"]["residency"], "preload")
        self.assertEqual(by_path["data/models/materials/index"]["residency"], "preload")

        # The real acceptance gate: fragment validates and packs with --verify.
        manifest_out = self.root / "manifest.json"
        proc = subprocess.run(
            [sys.executable, str(BUILD_TOOL), "--fragment", str(self.fx.fragment_path),
             "--source-root", str(self.fx.out_root),
             "--out", str(manifest_out), "--verify", "--json"],
            cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(proc.returncode, 0, f"build_manifest failed:\nstdout={proc.stdout}\nstderr={proc.stderr}")
        manifest = json.loads(manifest_out.read_text(encoding="utf-8"))
        entry_paths = {e["path"] for e in manifest["entries"]}
        for p in paths:
            self.assertIn(p, entry_paths)
        self.assertTrue(manifest_out.is_file())

    def test_second_run_is_byte_deterministic_and_prunes_stale(self):
        first = self.fx.convert()
        frag1 = self.fx.fragment_path.read_bytes()
        payload1 = {
            str(p.relative_to(self.fx.out_root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(self.fx.out_root.rglob("*")) if p.is_file()
        }
        # Drop stale artifacts owned by the converter and rerun.
        stale_glb = self.fx.out_root / "models" / "static" / "stale.glb"
        stale_json = self.fx.out_root / "data" / "models" / "materials" / "stale.json"
        stale_glb.write_bytes(b"stale")
        stale_json.write_text("{}", encoding="utf-8")
        second = self.fx.convert()
        self.assertEqual(self.fx.fragment_path.read_bytes(), frag1)
        payload2 = {
            str(p.relative_to(self.fx.out_root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(self.fx.out_root.rglob("*")) if p.is_file()
        }
        self.assertEqual(payload1, payload2)
        self.assertFalse(stale_glb.exists())
        self.assertFalse(stale_json.exists())
        self.assertEqual(first["fragment_sha256"], second["fragment_sha256"])
        self.assertEqual(first["payloads"], second["payloads"])

    def test_tampered_glb_fails_manifest_hash_check(self):
        glb_path = self.fx.cache / "meshes" / "gltf" / "Game" / "Content" / "Test" / "SM_Alpha.glb"
        data = bytearray(glb_path.read_bytes())
        data[-1] ^= 0x01
        glb_path.write_bytes(bytes(data))
        with self.assertRaises(cm.ConversionError) as ctx:
            self.fx.convert()
        self.assertIn("sha256 mismatch", str(ctx.exception))

    def test_inventory_params_mismatch_fails(self):
        inv = json.loads(self.fx.inventory_path.read_text(encoding="utf-8"))
        for m in inv["assets"]["materials"]:
            if m["name"] == "MI_TestMat":
                m["params"]["Scalars"]["Roughness"] = 0.9
        self.fx.inventory_path.write_text(json.dumps(inv, indent=2), encoding="utf-8")
        with self.assertRaises(cm.ConversionError) as ctx:
            self.fx.convert()
        self.assertIn("cache params JSON differs", str(ctx.exception))

    def test_missing_manifest_entry_fails(self):
        manifest_path = self.fx.cache / "extraction_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["assets"]["staticMeshes"] = manifest["assets"]["staticMeshes"][:-1]
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        with self.assertRaises(cm.ConversionError) as ctx:
            self.fx.convert()
        self.assertIn("missing from extraction manifest", str(ctx.exception))

    def test_cli_main_success(self):
        out_json = self.root / "cli_summary.json"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cm.main([
                "--cache-root", str(self.fx.cache),
                "--inventory", str(self.fx.inventory_path),
                "--texture-inventory", str(self.fx.texture_inventory_path),
                "--out-root", str(self.fx.out_root),
                "--fragment", str(self.fx.fragment_path),
                "--source-root", "runtime-cache",
                "--summary", str(out_json),
                "--json",
            ])
        self.assertIn('"count": 3', buf.getvalue())
        self.assertEqual(rc, 0)
        summary = json.loads(out_json.read_text(encoding="utf-8"))
        self.assertEqual(summary["meshes"]["count"], 3)
        self.assertEqual(summary["entries"]["total"], 7)


class MaterialNormalizationTests(unittest.TestCase):
    def setUp(self):
        self.tex = cm.TextureInventory({
            "schema": "dgps4.textures.inventory.v1",
            "textures": [{
                "asset_path": "/Game/Test/T_Test_BaseColor",
                "export_name": "T_Test_BaseColor",
                "status": "extracted",
                "asset_class": "Texture2D",
                "export_class": "UTexture2D",
                "width": 2, "height": 2,
            }],
        }, "0" * 64)
        self.entry = {
            "name": "MI_TestMat",
            "assetPath": "/Game/Test/MI_TestMat",
            "path": "Game/Content/Test/MI_TestMat.uasset",
            "class": "MaterialInstanceConstant",
        }

    def test_unknown_enums_and_required_keys(self):
        params = base_material_params()
        params["BlendMode"] = 9
        params["ShadingModel"] = 7
        params["IsNull"] = True
        out = cm.normalize_material(self.entry, params, "data/models/materials/mi_testmat", self.tex)
        self.assertEqual(out["blend_mode"], {"code": 9, "name": "unknown_9", "ue_name": "EBlendMode::9"})
        self.assertEqual(out["shading_model"], {"code": 7, "name": "unknown_7", "ue_name": "EMaterialShadingModel::7"})
        self.assertFalse(out["runtime"]["d04_blend_mode_available"])
        self.assertIsNone(out["runtime"]["d04_blend_equivalent"])
        self.assertFalse(out["runtime"]["d04_shading_supported"])
        self.assertTrue(out["flags"]["is_null"])

        bad = base_material_params()
        del bad["Textures"]
        with self.assertRaises(cm.ConversionError) as ctx:
            cm.normalize_material(self.entry, bad, "data/models/materials/mi_testmat", self.tex)
        self.assertIn("missing parameter key", str(ctx.exception))

    def test_type_validation(self):
        bad = base_material_params()
        bad["BlendMode"] = True
        with self.assertRaises(cm.ConversionError):
            cm.normalize_material(self.entry, bad, "data/models/materials/mi_testmat", self.tex)

        bad = base_material_params()
        bad["Scalars"]["Bad"] = "x"
        with self.assertRaises(cm.ConversionError):
            cm.normalize_material(self.entry, bad, "data/models/materials/mi_testmat", self.tex)

        bad = base_material_params()
        bad["Scalars"]["BadInf"] = float("inf")
        with self.assertRaises(cm.ConversionError):
            cm.normalize_material(self.entry, bad, "data/models/materials/mi_testmat", self.tex)

        bad = base_material_params()
        bad["Switches"]["X"] = 1
        with self.assertRaises(cm.ConversionError):
            cm.normalize_material(self.entry, bad, "data/models/materials/mi_testmat", self.tex)

        bad = base_material_params()
        bad["Textures"]["Bad"] = {"ObjectName": "Texture2D'T_Test_BaseColor'"}
        with self.assertRaises(cm.ConversionError):
            cm.normalize_material(self.entry, bad, "data/models/materials/mi_testmat", self.tex)

        bad = base_material_params()
        bad["Colors"]["Tint"].pop("G")
        with self.assertRaises(cm.ConversionError):
            cm.normalize_material(self.entry, bad, "data/models/materials/mi_testmat", self.tex)

        bad = base_material_params()
        bad["Properties"]["ReferencedDefaultTextures"] = {"not": "a list"}
        with self.assertRaises(cm.ConversionError):
            cm.normalize_material(self.entry, bad, "data/models/materials/mi_testmat", self.tex)

    def test_deterministic_key_order_and_floats(self):
        params = base_material_params()
        out1 = cm.normalize_material(self.entry, params, "data/models/materials/mi_testmat", self.tex)
        out2 = cm.normalize_material(self.entry, copy.deepcopy(params), "data/models/materials/mi_testmat", self.tex)
        b1 = cm.canonical_json_bytes(out1)
        b2 = cm.canonical_json_bytes(out2)
        self.assertEqual(b1, b2)
        self.assertIn(b'"blend_mode":{', b1)
        self.assertLess(b1.index(b'"blend_mode"'), b1.index(b'"canonical_path"'))
        self.assertEqual(out1["scalars"]["Roughness"], 0.5)
        self.assertIsInstance(out1["scalars"]["Brightness"], float)


if __name__ == "__main__":
    unittest.main()
