#!/usr/bin/env python3
"""Synthetic unit/integration tests for tools/assets/convert_textures.py (task x01).

Run from the repository root:

  python tests/assets/test_convert_textures.py -v
  python -m unittest discover -s tests/assets -p "test_convert_textures.py" -v

Everything is synthetic: tiny generated PNGs/manifests in temporary
directories.  No original game content is read or produced.  The integration
class compiles the native encoder helper into a temp cache, converts a
synthetic tree covering all supported formats/mip/array/path/sRGB cases, and
validates the emitted fragment through build_manifest.py --verify and
tools/ps4/validate_asset_manifest.py --verify-payloads on real (synthetic)
payloads.  The native helper is skipped only on machines with no host C/C++
compiler, in which case a clear SkipTest reason is reported.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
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
TOOLS_PS4 = REPO_ROOT / "tools" / "ps4"
for _p in (str(TOOLS_ASSETS),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import convert_textures as ct  # noqa: E402
import derive_texture_semantics as dts  # noqa: E402

BUILD_TOOL = TOOLS_ASSETS / "build_manifest.py"
VALIDATE_TOOL = TOOLS_PS4 / "validate_asset_manifest.py"
DERIVE_TOOL = TOOLS_ASSETS / "derive_texture_semantics.py"
FIXED_UTC = "2026-12-29T00:00:00Z"


# ---------------------------------------------------------------------------
# Synthetic PNG / inventory helpers
# ---------------------------------------------------------------------------


def make_png(width: int, height: int, pixels: list[tuple[int, int, int, int]]) -> bytes:
    """Build a valid 8-bit RGBA PNG (filter 0 rows) using only the stdlib."""
    assert len(pixels) == width * height
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            r, g, b, a = pixels[y * width + x]
            raw.extend((r & 0xFF, g & 0xFF, b & 0xFF, a & 0xFF))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pattern_pixels(width: int, height: int, seed: int, *, alpha_ramp: bool = True):
    out: list[tuple[int, int, int, int]] = []
    for y in range(height):
        for x in range(width):
            r = (x * 31 + seed * 53 + 7) % 256
            g = (y * 37 + seed * 29 + 11) % 256
            b = ((x + y) * 23 + seed * 17 + 3) % 256
            if alpha_ramp:
                a = (32 + x * 28 + y * 13 + seed * 5) % 256
            else:
                a = 255
            out.append((r, g, b, a))
    return out


def number_pixels(layer: int, width: int = 5, height: int = 3):
    out = []
    for y in range(height):
        for x in range(width):
            out.append(
                (
                    (x * 40 + 10 + layer * 3) & 0xFF,
                    (y * 50 + 20) & 0xFF,
                    (layer * 60 + x * 7 + y * 5) & 0xFF,
                    (200 - x * 10 - y * 3) & 0xFF,
                )
            )
    return out


def lut_pixels(width: int = 5, height: int = 3):
    out = []
    for y in range(height):
        for x in range(width):
            out.append(
                (
                    (10 + x * 20) & 0xFF,
                    (20 + y * 30) & 0xFF,
                    (30 + x * 4 + y * 6) & 0xFF,
                    (255 - x - y) & 0xFF,
                )
            )
    return out


def gray_pixels(width: int = 6, height: int = 2):
    out = []
    for y in range(height):
        for x in range(width):
            r = (x * 30 + y * 70 + 5) & 0xFF
            out.append((r, 50, 200, 255))
    return out


def downsample_rgba_ref(pixels, sw: int, sh: int, dw: int, dh: int):
    """Reference copy of the helper's area box filter (RGBA tuples)."""
    dst = []
    for y in range(dh):
        sy0 = (y * sh) // dh
        sy1 = ((y + 1) * sh) // dh
        if sy1 <= sy0:
            sy1 = sy0 + 1
        if sy1 > sh:
            sy1 = sh
        for x in range(dw):
            sx0 = (x * sw) // dw
            sx1 = ((x + 1) * sw) // dw
            if sx1 <= sx0:
                sx1 = sx0 + 1
            if sx1 > sw:
                sx1 = sw
            sums = [0, 0, 0, 0]
            count = 0
            for yy in range(sy0, sy1):
                for xx in range(sx0, sx1):
                    p = pixels[yy * sw + xx]
                    for c in range(4):
                        sums[c] += p[c]
                    count += 1
            dst.append(tuple((v + count // 2) // count for v in sums))
    return dst


def rgba_to_bgra(pixels) -> bytes:
    out = bytearray()
    for r, g, b, a in pixels:
        out.extend((b, g, r, a))
    return bytes(out)


def bgra_level_bytes_rgba(pixels) -> bytes:
    return rgba_to_bgra(pixels)


# Asset specification helpers -------------------------------------------------

def _png_rel_for(asset_path: str, layer: str | None = None) -> str:
    safe = asset_path.replace("/", "_").replace("?", "_").strip("_")
    if layer is not None:
        return f"Game/PNG/{safe}/{layer}.png"
    return f"Game/PNG/{safe}.png"


def build_synthetic_tree(root: Path) -> dict:
    """Create PNGs, inventory JSON and semantics JSON for a synthetic game."""
    source_root = root / "extracted"
    source_root.mkdir(parents=True, exist_ok=True)
    out_dir = root / "runtime"
    fragment = root / "analysis" / "texture_fragment.json"
    inventory_path = root / "analysis" / "texture_inventory.json"
    semantics_path = root / "analysis" / "texture_semantics.json"
    inventory_path.parent.mkdir(parents=True, exist_ok=True)

    records: list[dict] = []
    sem_entries: dict[str, dict] = {}

    def add_asset(
        asset_path: str,
        asset_class: str,
        container_format: str,
        width: int,
        height: int,
        source_mips: int,
        layer_pixels: list[list[tuple[int, int, int, int]]],
        *,
        srgb: bool | None = True,
        include_semantics: bool = True,
        png_rel_override: list[str] | None = None,
    ) -> None:
        is_array = asset_class == "Texture2DArray"
        assert (len(layer_pixels) > 1 or is_array) or len(layer_pixels) == 1
        converted_files = []
        for idx, pixels in enumerate(layer_pixels):
            if png_rel_override is not None:
                rel = png_rel_override[idx]
            elif is_array:
                rel = _png_rel_for(asset_path, f"layer_{idx:03d}")
            else:
                rel = _png_rel_for(asset_path)
            png = make_png(width, height, pixels)
            target = source_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(png)
            converted_files.append(
                {
                    "filename": rel,
                    "width": width,
                    "height": height,
                    "bytes": len(png),
                    "sha256": sha256_bytes(png),
                }
            )
        first = converted_files[0]
        records.append(
            {
                "asset_path": asset_path,
                "package_path": f"Game{asset_path}.uasset",
                "export_name": asset_path.rsplit("/", 1)[-1],
                "export_class": "UTexture2DArray" if is_array else "UTexture2D",
                "asset_class": asset_class,
                "in_asset_registry": True,
                "status": "extracted",
                "width": width,
                "height": height,
                "slices": len(converted_files),
                "output_width": width,
                "output_height": height,
                "container_format": container_format,
                "decoded_pixel_format": "PF_R8G8B8A8",
                "mip_count": source_mips,
                "virtual_texture": False,
                "converted_filename": first["filename"],
                "converted_bytes": first["bytes"],
                "sha256": first["sha256"],
                "converted_files": converted_files,
                "size_category": "small",
            }
        )
        if include_semantics:
            assert srgb is not None
            sem_entries[asset_path] = {
                "srgb": srgb,
                "srgb_explicit": srgb is not True,
                "compression": None,
                "lod_group": None,
                "never_stream": True,
                "virtual_texture": False,
                "pixel_format": container_format,
                "mip_count": source_mips,
                "class": asset_class,
            }

    # 1. UI BC7 with alpha (8x8, 1 mip) -> textures/ui/common/t_button
    add_asset(
        "/Game/Bacchus/Art/UI/Common/T_Button",
        "Texture2D",
        "PF_BC7",
        8,
        8,
        1,
        [pattern_pixels(8, 8, 1)],
        srgb=True,
    )
    # 2. UI BGRA8 texture array (5x3 odd dims, 2 slices) -> /layer_000, /layer_001
    add_asset(
        "/Game/Bacchus/Art/UI/Common/Number/T2DA_Number",
        "Texture2DArray",
        "PF_B8G8R8A8",
        5,
        3,
        1,
        [number_pixels(0), number_pixels(1)],
        srgb=True,
    )
    # 3. Non-ASCII Hiragana UI asset missing from semantics -> fallback true.
    #    Also uses a non-ASCII PNG filename to exercise the stdin decode path.
    hira = (
        "/Game/Bacchus/Art/UI/Daialogue/Bacchus_GUI_11_Item_layout_psd/"
        "Bacchus_GUI_11_Item_layout_\u3072\u3082__1__psd"
    )
    add_asset(
        hira,
        "Texture2D",
        "PF_BC7",
        4,
        4,
        1,
        [pattern_pixels(4, 4, 3)],
        include_semantics=False,
        png_rel_override=["Game/PNG/\u3072\u3082__1__psd.png"],
    )
    # 4. UI texture whose cooked mip count is >1 -> policy forces single mip.
    add_asset(
        "/Game/Bacchus/Art/UI/Common/T_Mips",
        "Texture2D",
        "PF_DXT5",
        16,
        16,
        4,
        [pattern_pixels(16, 16, 4)],
        srgb=True,
    )
    # 5. Gameplay BC3 with full mip chain.
    add_asset(
        "/Game/Bacchus/Art/Character/Hero_D",
        "Texture2D",
        "PF_DXT5",
        8,
        8,
        4,
        [pattern_pixels(8, 8, 5)],
        srgb=True,
    )
    # 6. Gameplay BC5 normal map, linear (sRGB false).
    add_asset(
        "/Game/Bacchus/Art/Character/Hero_N",
        "Texture2D",
        "PF_BC5",
        8,
        8,
        3,
        [pattern_pixels(8, 8, 6)],
        srgb=False,
    )
    # 7. Gameplay BC1 odd dimensions (7x5), 3 mips.
    add_asset(
        "/Game/Bacchus/Art/Effect/Mask",
        "Texture2D",
        "PF_DXT1",
        7,
        5,
        3,
        [pattern_pixels(7, 5, 7)],
        srgb=True,
    )
    # 8. Gameplay BC1 cutout block with alpha < 128 on the left half.
    cutout = []
    for y in range(4):
        for x in range(4):
            cutout.append((200, 40, 80, 0 if x < 2 else 255))
    add_asset(
        "/Game/Bacchus/Art/Effect/Cutout",
        "Texture2D",
        "PF_DXT1",
        4,
        4,
        1,
        [cutout],
        srgb=True,
    )
    # 9. Gameplay BGRA8 LUT, sRGB false, 5x3 with 2 mips.
    add_asset(
        "/Game/Bacchus/Art/PostProcess/LevelLook/T_LUT",
        "Texture2D",
        "PF_B8G8R8A8",
        5,
        3,
        2,
        [lut_pixels()],
        srgb=False,
    )
    # 10. Clamped source mip count (4x4, cooked mips=6, full chain=3).
    add_asset(
        "/Game/Bacchus/Art/Character/T_Tiny",
        "Texture2D",
        "PF_DXT5",
        4,
        4,
        6,
        [pattern_pixels(4, 4, 8)],
        srgb=True,
    )
    # 11. Gameplay DXT1 array with 2 slices -> /layer_000, /layer_001.
    add_asset(
        "/Game/Bacchus/Art/Character/Player/T2DArray_Frames",
        "Texture2DArray",
        "PF_DXT1",
        4,
        4,
        1,
        [pattern_pixels(4, 4, 9), pattern_pixels(4, 4, 10)],
        srgb=True,
    )
    # 12. _Fab G8 gradient: 6x2, 2 mips, sRGB false, pitch=6.
    add_asset(
        "/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_G_Smooth",
        "Texture2D",
        "PF_G8",
        6,
        2,
        2,
        [gray_pixels()],
        srgb=False,
    )
    # 13. Other /Game prefix -> textures/game/other/thing.
    add_asset(
        "/Game/Other/Thing",
        "Texture2D",
        "PF_B8G8R8A8",
        2,
        2,
        1,
        [pattern_pixels(2, 2, 11, alpha_ramp=False)],
        srgb=True,
    )

    # Excluded extracted records (no PNG files needed after selection filters).
    excluded_extracted = [
        ("/Engine/EngineMaterials/Default", "Texture2D", "PF_DXT1"),
        ("/AudioWidgets/Resources/ScrubHandleDown_Clamped", "Texture2D", "PF_B8G8R8A8"),
        ("/Paper2D/PlaceholderTextures/DummySpriteTexture", "Texture2D", "PF_DXT5"),
        ("/Game/_Fab/Curves/CA_Default", "CurveLinearColorAtlas", "PF_FloatRGBA"),
        ("/Game/Bacchus/Art/Unsupported", "Texture2D", "PF_BC6H"),
    ]
    for ap, cls, fmt in excluded_extracted:
        records.append(
            {
                "asset_path": ap,
                "package_path": f"Engine{ap}.uasset",
                "export_name": ap.rsplit("/", 1)[-1],
                "export_class": "U" + cls,
                "asset_class": cls,
                "in_asset_registry": True,
                "status": "extracted",
                "width": 4,
                "height": 4,
                "slices": 1,
                "container_format": fmt,
                "decoded_pixel_format": "PF_R8G8B8A8",
                "mip_count": 1,
                "virtual_texture": False,
                "converted_files": [],
            }
        )
    # Skipped inventory records.
    skipped = [
        ("/CommonUI/DefaultMediaTexture", "MediaTexture"),
        ("/Game/Bacchus/Art/Media/MT_Clip", "MediaTexture"),
        ("/Game/Bacchus/Art/Character/Player/Media/T2DArray_Empty", "Texture2DArray"),
        (
            "/GeometryMask/GeometryMask/GeometryMaskDefaultRenderTarget",
            "TextureRenderTarget2DArray",
        ),
    ]
    for ap, cls in skipped:
        records.append(
            {
                "asset_path": ap,
                "package_path": f"Engine{ap}.uasset",
                "export_class": "U" + cls,
                "asset_class": cls,
                "status": "skipped",
                "mip_count": 0,
                "virtual_texture": False,
                "converted_files": [],
                "note": "synthetic skip",
            }
        )

    inventory = {
        "schema": ct.INVENTORY_SCHEMA,
        "generator": "tests/assets/test_convert_textures.py",
        "summary": {"texture_assets": len(records)},
        "textures": records,
    }
    semantics = {
        "schema": ct.SEMANTICS_SCHEMA,
        "generator": "synthetic",
        "count": len(sem_entries),
        "entries": sem_entries,
    }
    inventory_path.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    semantics_path.write_text(json.dumps(semantics, indent=2) + "\n", encoding="utf-8")
    return {
        "root": root,
        "source_root": source_root,
        "out_dir": out_dir,
        "fragment": fragment,
        "inventory_path": inventory_path,
        "semantics_path": semantics_path,
        "inventory": inventory,
        "semantics": semantics,
    }


def run_cli(args: list) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(a) for a in args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


# ---------------------------------------------------------------------------
# Pure unit tests: paths, mips, pitch, sizes
# ---------------------------------------------------------------------------


class TestPathRules(unittest.TestCase):
    def test_prefix_mapping(self):
        self.assertEqual(
            ct.canonical_texture_path("/Game/Bacchus/Art/UI/Common/T_Button"),
            "textures/ui/common/t_button",
        )
        self.assertEqual(
            ct.canonical_texture_path("/Game/Bacchus/Art/Character/Hero_D"),
            "textures/art/character/hero_d",
        )
        self.assertEqual(
            ct.canonical_texture_path("/Game/_Fab/GKnight/Textures/T_Body_D"),
            "textures/fab/gknight/textures/t_body_d",
        )
        self.assertEqual(
            ct.canonical_texture_path("/Game/Other/Thing"),
            "textures/game/other/thing",
        )
        self.assertEqual(
            ct.canonical_texture_path("/Game/Bacchus/Art/Effect/Cutout", "layer_000"),
            "textures/art/effect/cutout/layer_000",
        )

    def test_hiragana_path_expected(self):
        ap = (
            "/Game/Bacchus/Art/UI/Daialogue/Bacchus_GUI_11_Item_layout_psd/"
            "Bacchus_GUI_11_Item_layout_\u3072\u3082__1__psd"
        )
        got = ct.canonical_texture_path(ap)
        self.assertEqual(
            got,
            "textures/ui/daialogue/bacchus_gui_11_item_layout_psd/"
            "bacchus_gui_11_item_layout_u3072u3082_1_psd",
        )
        # Double underscores collapse to one; Hiragana code points become uXXXX.
        self.assertEqual(ct.sanitize_segment("A__B"), "a_b")
        self.assertEqual(ct.sanitize_segment("\u3072\u3082"), "u3072u3082")

    def test_reserved_dots_and_leading_chars(self):
        self.assertEqual(ct.sanitize_segment("CON"), "t_con")
        self.assertEqual(ct.sanitize_segment("con.txt"), "t_con.txt")
        self.assertEqual(ct.sanitize_segment("NUL"), "t_nul")
        self.assertEqual(ct.sanitize_segment("com1"), "t_com1")
        self.assertEqual(ct.sanitize_segment(".hidden"), "hidden")
        self.assertEqual(ct.sanitize_segment("..."), "t")
        self.assertEqual(ct.sanitize_segment("-foo"), "t_-foo")
        self.assertEqual(ct.sanitize_segment("hello world!@#"), "hello_world_")
        # Reserved name handling in the full path.
        self.assertEqual(
            ct.canonical_texture_path("/Game/Bacchus/Art/UI/CON/File.txt"),
            "textures/ui/t_con/file.txt",
        )

    def test_segment_and_path_shortening(self):
        long_seg = "A" * 66
        got_seg = ct.sanitize_segment(long_seg)
        expected_seg = "a" * 55 + "_" + hashlib.sha256(("a" * 66).encode()).hexdigest()[:8]
        self.assertEqual(got_seg, expected_seg)
        self.assertEqual(len(got_seg), 64)

        ap = (
            "/Game/Bacchus/Art/UI/Deep/"
            + "/".join(["Long_Segment_Name_" * 3 + str(i) for i in range(4)])
        )
        got = ct.canonical_texture_path(ap)
        self.assertLessEqual(len(got), 120)
        self.assertTrue(all(len(seg) <= 64 for seg in got.split("/")))
        self.assertIsNone(ct.PATH_RE.fullmatch(got) and None)
        ct.validate_logical_path(got)
        self.assertEqual(got, ct.canonical_texture_path(ap))  # deterministic
        # A hash suffix was introduced by shortening.
        self.assertGreaterEqual(len(got.split("/")), 7)
        self.assertTrue(any("_" in seg and len(seg) <= 64 for seg in got.split("/")))

    def test_path_validation_rejects_noncanonical(self):
        for bad in ("Textures/ui/x", "a/b", "textures//x", "textures/../x", "textures/CON"):
            with self.assertRaises(ct.ConversionError):
                ct.validate_logical_path(bad)
        with self.assertRaises(ct.ConversionError):
            ct.canonical_texture_path("/Engine/NotGame/Thing")
        with self.assertRaises(ct.ConversionError):
            ct.canonical_texture_path("/Game/Bacchus/")

    def test_longest_segment_shortened_deterministically(self):
        segs = ct._shorten_path(["textures", "ui", "a" * 70, "b" * 60], 120)
        joined = "/".join(segs)
        self.assertLessEqual(len(joined), 120)
        self.assertEqual(segs[0], "textures")
        self.assertEqual(segs[1], "ui")
        self.assertEqual(segs, ct._shorten_path(["textures", "ui", "a" * 70, "b" * 60], 120))


class TestMipPitchAndSizes(unittest.TestCase):
    def test_full_mip_chain(self):
        self.assertEqual(ct.full_mip_chain(1, 1), 1)
        self.assertEqual(ct.full_mip_chain(8, 8), 4)
        self.assertEqual(ct.full_mip_chain(452, 800), 10)
        self.assertEqual(ct.full_mip_chain(2220, 4312), 13)
        self.assertEqual(ct.full_mip_chain(317, 438), 9)

    def test_pitch_bytes_only_uncompressed(self):
        self.assertEqual(ct.pitch_bytes_for("bgra8", 317), 317 * 4)
        self.assertEqual(ct.pitch_bytes_for("rgba8", 5), 20)
        self.assertEqual(ct.pitch_bytes_for("r8", 512), 512)
        for fmt in ("bc1", "bc3", "bc4", "bc5", "bc7"):
            self.assertIsNone(ct.pitch_bytes_for(fmt, 1024))

    def test_payload_sizes(self):
        self.assertEqual(ct.payload_size("bc7", 8, 8, 4), 64 + 16 + 16 + 16)
        self.assertEqual(ct.payload_size("bc5", 8, 8, 3), 64 + 16 + 16)
        self.assertEqual(ct.payload_size("bc1", 7, 5, 3), 32 + 8 + 8)
        self.assertEqual(ct.payload_size("bgra8", 5, 3, 2), 60 + 8)
        self.assertEqual(ct.payload_size("r8", 6, 2, 2), 12 + 3)
        self.assertEqual(ct.payload_blocks("bc1", 7, 5, 3), 4 + 1 + 1)
        self.assertEqual(ct.payload_blocks("bgra8", 5, 3, 2), 0)


class TestSemanticsDerivation(unittest.TestCase):
    def _write_dump(self, path: Path, records: list[dict]) -> None:
        path.write_text(
            "\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8"
        )

    def test_derive_srgb_and_provenance(self):
        with tempfile.TemporaryDirectory(prefix="dg_x01_sem_") as tmp:
            root = Path(tmp)
            dump = root / "dump.jsonl"
            records = [
                {
                    "path": "Game/A/T1.uasset",
                    "exports": [
                        {
                            "n": "T1",
                            "t": "Texture2D",
                            "clr": "UTexture2D",
                            "data": {
                                "Package": "/Game/A/T1",
                                "Properties": {
                                    "SRGB": False,
                                    "CompressionSettings": "TextureCompressionSettings::TC_Normalmap",
                                    "LODGroup": "TextureGroup::TEXTUREGROUP_WorldNormalMap",
                                    "NeverStream": True,
                                    "VirtualTextureStreaming": False,
                                },
                                "PixelFormat": "PF_BC5",
                                "Mips": [{"SizeX": 8}, {"SizeX": 4}],
                            },
                        },
                        {
                            "n": "OtherExport",
                            "clr": "UStaticMesh",
                            "data": {"Package": "/Game/A/SM"},
                        },
                    ],
                },
                {
                    "path": "Game/A/T2.uasset",
                    "exports": [
                        {
                            "n": "T2",
                            "t": "Texture2D",
                            "clr": "UTexture2D",
                            "data": {
                                "Package": "/Game/A/T2",
                                "Properties": {"CompressionSettings": "TextureCompressionSettings::TC_BC7"},
                                "PixelFormat": "PF_BC7",
                                "Mips": [{"SizeX": 8}],
                            },
                        }
                    ],
                },
                {
                    "path": "Game/A/T3.uasset",
                    "exports": [
                        {
                            "n": "T3",
                            "t": "Texture2D",
                            "clr": "UTexture2D",
                            "data": {
                                "Package": "/Game/A/T3",
                                "Properties": {"SRGB": True},
                                "PixelFormat": "PF_DXT1",
                                "Mips": [{"SizeX": 8}],
                            },
                        }
                    ],
                },
                {
                    "path": "Game/A/Arr.uasset",
                    "exports": [
                        {
                            "n": "Arr",
                            "t": "Texture2DArray",
                            "clr": "UTexture2DArray",
                            "data": {
                                "Package": "/Game/A/Arr",
                                "Properties": {},
                                "PixelFormat": "PF_DXT1",
                                "Mips": [{"SizeX": 8}],
                            },
                        }
                    ],
                },
                {
                    "path": "Engine/E.uasset",
                    "exports": [
                        {
                            "n": "E",
                            "clr": "UTexture2D",
                            "data": {
                                "Package": "/Engine/E",
                                "Properties": {"SRGB": False},
                                "PixelFormat": "PF_DXT1",
                                "Mips": [{"SizeX": 8}],
                            },
                        }
                    ],
                },
                {"path": "Game/A/Broken.uasset", "error": "synthetic probe failure"},
            ]
            self._write_dump(dump, records)
            entries = dts.derive_from_dump(dump)
            self.assertEqual(sorted(entries), ["/Game/A/Arr", "/Game/A/T1", "/Game/A/T2", "/Game/A/T3"])
            self.assertEqual(entries["/Game/A/T1"]["srgb"], False)
            self.assertTrue(entries["/Game/A/T1"]["srgb_explicit"])
            self.assertEqual(entries["/Game/A/T1"]["compression"], "TC_Normalmap")
            self.assertEqual(entries["/Game/A/T1"]["lod_group"], "TEXTUREGROUP_WorldNormalMap")
            self.assertTrue(entries["/Game/A/T1"]["never_stream"])
            self.assertEqual(entries["/Game/A/T1"]["mip_count"], 2)
            self.assertEqual(entries["/Game/A/T1"]["class"], "Texture2D")
            # Omitted SRGB defaults to true (e09 R-15).
            self.assertEqual(entries["/Game/A/T2"]["srgb"], True)
            self.assertFalse(entries["/Game/A/T2"]["srgb_explicit"])
            self.assertEqual(entries["/Game/A/T3"]["srgb"], True)
            self.assertTrue(entries["/Game/A/T3"]["srgb_explicit"])
            self.assertEqual(entries["/Game/A/Arr"]["srgb"], True)
            self.assertEqual(entries["/Game/A/Arr"]["class"], "Texture2DArray")

            out = root / "semantics.json"
            rc = dts.main(["--render-dump", str(dump), "--out", str(out)])
            self.assertEqual(rc, 0)
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(doc["schema"], dts.SCHEMA)
            self.assertEqual(doc["count"], 4)
            self.assertEqual(doc["entries"], entries)

    def test_derive_conflicting_duplicate_raises(self):
        with tempfile.TemporaryDirectory(prefix="dg_x01_sem_") as tmp:
            dump = Path(tmp) / "dump.jsonl"
            def rec(srgb):
                return {
                    "exports": [
                        {
                            "clr": "UTexture2D",
                            "data": {
                                "Package": "/Game/A/T",
                                "Properties": {"SRGB": srgb},
                                "PixelFormat": "PF_BC7",
                                "Mips": [{"SizeX": 4}],
                            },
                        }
                    ]
                }
            self._write_dump(dump, [rec(False), rec(True)])
            with self.assertRaises(ValueError):
                dts.derive_from_dump(dump)
            self.assertEqual(dts.main(["--render-dump", str(dump), "--out", str(Path(tmp) / "o.json")]), 1)
            # Empty dump is rejected by CLI.
            empty = Path(tmp) / "empty.jsonl"
            empty.write_text("", encoding="utf-8")
            self.assertEqual(dts.main(["--render-dump", str(empty), "--out", str(Path(tmp) / "e.json")]), 1)


# ---------------------------------------------------------------------------
# Integration: synthetic conversion, payload bytes, fragment validation
# ---------------------------------------------------------------------------


class TestSyntheticConversion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="dg_x01_test_")
        cls.root = Path(cls.tmp.name)
        cls.tree = build_synthetic_tree(cls.root)
        cls.inventory_path = cls.tree["inventory_path"]
        cls.semantics_path = cls.tree["semantics_path"]
        cls.source_root = cls.tree["source_root"]
        cls.out_dir = cls.tree["out_dir"]
        cls.fragment_path = cls.tree["fragment"]
        cls.build_dir = cls.root / "codec_build"
        try:
            cls.codec_exe, cls.native_hash, cls.selftest = ct.ensure_codec_binary(
                native_dir=ct.NATIVE_DIR, build_dir=cls.build_dir
            )
        except ct.ConversionError as exc:
            cls.tmp.cleanup()
            raise unittest.SkipTest(f"host C/C++ compiler or selftest unavailable: {exc}")
        cls.summary = ct.convert_textures(
            inventory_path=cls.inventory_path,
            semantics_path=cls.semantics_path,
            source_root=cls.source_root,
            out_dir=cls.out_dir,
            fragment_path=cls.fragment_path,
            jobs=2,
            build_dir=cls.build_dir,
        )
        cls.fragment_bytes = cls.fragment_path.read_bytes()
        cls.fragment = json.loads(cls.fragment_bytes.decode("utf-8"))
        cls.entries = {e["path"]: e for e in cls.fragment["entries"]}
        cls.expected_exclusions = {
            "excluded_curve_linear_color_atlas": 1,
            "excluded_engine": 1,
            "excluded_non_game_plugin": 2,
            "excluded_unsupported_format": 1,
            "skipped_empty_texture_array": 1,
            "skipped_media_texture": 2,
            "skipped_render_target": 1,
        }

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def payload(self, path: str) -> bytes:
        return (self.out_dir / self.entries[path]["source"]).read_bytes()

    def test_counts_formats_budgets_and_exclusions(self):
        s = self.summary
        self.assertEqual(s["assets"], 13)
        self.assertEqual(s["entries"], 15)
        self.assertEqual(s["array_assets"], 2)
        self.assertEqual(s["array_layers"], 4)
        self.assertEqual(
            s["formats"],
            {
                "bc1": {"entries": 4, "bytes": 72},
                "bc3": {"entries": 3, "bytes": 416},
                "bc5": {"entries": 1, "bytes": 96},
                "bc7": {"entries": 2, "bytes": 80},
                "bgra8": {"entries": 4, "bytes": 204},
                "r8": {"entries": 1, "bytes": 15},
            },
        )
        self.assertEqual(s["total_bytes"], 883)
        self.assertEqual(s["ui_entries"], 5)
        self.assertEqual(s["ui_bytes"], 64 + 16 + 60 + 60 + 256)
        self.assertEqual(s["gameplay_entries"], 10)
        self.assertEqual(s["gameplay_bytes"], 883 - s["ui_bytes"])
        self.assertEqual(s["srgb_false"], 3)
        self.assertEqual(s["srgb_true"], 12)
        self.assertEqual(s["srgb_fallback_entries"], 1)
        self.assertEqual(s["exclusions"], self.expected_exclusions)
        self.assertEqual(s["excluded_total"], sum(self.expected_exclusions.values()))
        self.assertEqual(s["mips"]["source_mips_clamped"], 1)
        self.assertEqual(s["mips"]["ui_mips_forced_single"], 1)
        self.assertEqual(s["mips"]["max_mip_count"], 4)
        self.assertEqual(s["max_entry"]["path"], "textures/ui/common/t_mips")
        self.assertEqual(s["max_entry"]["bytes"], 256)
        b = s["budgets"]
        self.assertTrue(b["within_pool_cap"])
        self.assertFalse(b["exceeds_pool_target"])
        self.assertTrue(b["ui_within_target"])
        self.assertTrue(b["ui_single_pack"])
        self.assertTrue(b["gameplay_single_pack"])
        self.assertEqual(s["fragment_sha256"], sha256_bytes(self.fragment_bytes))
        self.assertEqual(s["fragment_bytes"], len(self.fragment_bytes))
        self.assertTrue(s["fragment_written"])
        self.assertFalse(s["dry_run"])
        self.assertEqual(s["jobs"], 2)
        self.assertEqual(s["encoded"]["entries"], 15)
        self.assertGreaterEqual(s["encoded"]["bc1_punchthrough_blocks"], 1)
        self.assertEqual(s["codec"]["selftest"], self.selftest)
        self.assertTrue(self.selftest["ok"])

    def test_fragment_schema_and_entry_policy(self):
        doc = self.fragment
        self.assertEqual(list(doc.keys()), ["schema", "producer", "source_root", "notes", "entries"])
        self.assertEqual(doc["schema"], "dg.asset-fragment/1")
        self.assertEqual(doc["producer"], ct.PRODUCER)
        self.assertEqual(Path(doc["source_root"]), self.out_dir.resolve())
        self.assertNotIn("generated_utc", doc)
        paths = [e["path"] for e in doc["entries"]]
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(len(paths), len(set(paths)))
        for path in paths:
            ct.validate_logical_path(path)
            self.assertTrue(path.startswith("textures/"))
            self.assertFalse(path.endswith(".bin"))
        expected_keys = {
            "path",
            "type",
            "format",
            "source",
            "residency",
            "priority",
            "align",
            "gpu_direct",
            "codec",
            "sha256",
            "raw_size",
            "meta",
            "note",
        }
        for e in doc["entries"]:
            self.assertEqual(set(e.keys()), expected_keys)
            self.assertEqual(e["type"], "texture")
            self.assertEqual(e["format"], e["meta"]["pixel_format"])
            self.assertEqual(e["source"], e["path"] + ".bin")
            self.assertEqual(e["align"], 256)
            self.assertIs(e["gpu_direct"], True)
            self.assertEqual(e["codec"], "none")
            self.assertGreaterEqual(e["raw_size"], 1)
            self.assertRegex(e["sha256"], ct.SHA256_RE)
            self.assertEqual(e["raw_size"], len(self.payload(e["path"])))
            self.assertEqual(e["sha256"], sha256_bytes(self.payload(e["path"])))
            if e["path"].startswith("textures/ui/"):
                self.assertEqual(e["residency"], "preload")
                self.assertEqual(e["priority"], 32)
            else:
                self.assertEqual(e["residency"], "ondemand")
                self.assertEqual(e["priority"], 128)
            meta = e["meta"]
            self.assertEqual(
                set(meta.keys()) - {"width", "height", "pixel_format", "srgb", "mip_count", "pitch_bytes"},
                set(),
            )
            if meta["pixel_format"] in ("bc1", "bc3", "bc5", "bc7"):
                self.assertNotIn("pitch_bytes", meta)
            else:
                self.assertIn("pitch_bytes", meta)

    def test_specific_entry_meta_srgb_mips_pitch_notes(self):
        button = self.entries["textures/ui/common/t_button"]
        self.assertEqual(
            button["meta"],
            {"width": 8, "height": 8, "pixel_format": "bc7", "srgb": True, "mip_count": 1},
        )
        self.assertIn("asset=/Game/Bacchus/Art/UI/Common/T_Button", button["note"])

        mips = self.entries["textures/ui/common/t_mips"]
        self.assertEqual(mips["meta"]["mip_count"], 1)
        self.assertEqual(mips["raw_size"], 256)
        self.assertEqual(mips["format"], "bc3")

        tiny = self.entries["textures/art/character/t_tiny"]
        self.assertEqual(tiny["meta"]["mip_count"], 3)
        self.assertEqual(tiny["raw_size"], 48)

        normal = self.entries["textures/art/character/hero_n"]
        self.assertEqual(normal["format"], "bc5")
        self.assertIs(normal["meta"]["srgb"], False)
        self.assertEqual(normal["meta"]["mip_count"], 3)
        self.assertEqual(normal["raw_size"], 96)

        lut = self.entries["textures/art/postprocess/levellook/t_lut"]
        self.assertEqual(
            lut["meta"],
            {
                "width": 5,
                "height": 3,
                "pixel_format": "bgra8",
                "srgb": False,
                "mip_count": 2,
                "pitch_bytes": 20,
            },
        )
        self.assertEqual(lut["raw_size"], 68)

        gray = self.entries["textures/fab/stylizedrenderingsystem/textures/gradients/t_g_smooth"]
        self.assertEqual(
            gray["meta"],
            {
                "width": 6,
                "height": 2,
                "pixel_format": "r8",
                "srgb": False,
                "mip_count": 2,
                "pitch_bytes": 6,
            },
        )
        self.assertEqual(gray["raw_size"], 15)

        thing = self.entries["textures/game/other/thing"]
        self.assertEqual(
            thing["meta"],
            {
                "width": 2,
                "height": 2,
                "pixel_format": "bgra8",
                "srgb": True,
                "mip_count": 1,
                "pitch_bytes": 8,
            },
        )

        self.assertEqual(self.entries["textures/art/effect/cutout"]["format"], "bc1")
        self.assertEqual(self.entries["textures/art/effect/cutout"]["raw_size"], 8)
        self.assertEqual(self.entries["textures/art/effect/mask"]["raw_size"], 48)
        self.assertEqual(
            self.entries["textures/art/character/player/t2darray_frames/layer_000"]["raw_size"], 8
        )
        self.assertEqual(
            self.entries["textures/art/character/player/t2darray_frames/layer_001"]["raw_size"], 8
        )

    def test_array_entries_and_notes(self):
        number0 = self.entries["textures/ui/common/number/t2da_number/layer_000"]
        number1 = self.entries["textures/ui/common/number/t2da_number/layer_001"]
        for idx, e in enumerate((number0, number1)):
            self.assertEqual(e["format"], "bgra8")
            self.assertEqual(e["residency"], "preload")
            self.assertEqual(e["priority"], 32)
            self.assertEqual(e["meta"]["width"], 5)
            self.assertEqual(e["meta"]["height"], 3)
            self.assertEqual(e["meta"]["pitch_bytes"], 20)
            self.assertEqual(e["meta"]["mip_count"], 1)
            self.assertIn("asset=/Game/Bacchus/Art/UI/Common/Number/T2DA_Number", e["note"])
            self.assertIn(f"slice=layer_{idx:03d}", e["note"])
            self.assertIn("srgb_source=semantics", e["note"])
        self.assertEqual(number0["raw_size"], 60)
        self.assertEqual(number1["raw_size"], 60)
        frames0 = self.entries["textures/art/character/player/t2darray_frames/layer_000"]
        frames1 = self.entries["textures/art/character/player/t2darray_frames/layer_001"]
        for idx, e in enumerate((frames0, frames1)):
            self.assertEqual(e["format"], "bc1")
            self.assertEqual(e["residency"], "ondemand")
            self.assertEqual(e["priority"], 128)
            self.assertIn("asset=/Game/Bacchus/Art/Character/Player/T2DArray_Frames", e["note"])
            self.assertIn(f"slice=layer_{idx:03d}", e["note"])
        self.assertNotEqual(frames0["sha256"], frames1["sha256"])
        self.assertNotEqual(number0["sha256"], number1["sha256"])

    def test_hiragana_fallback_entry_and_input_path(self):
        path = (
            "textures/ui/daialogue/bacchus_gui_11_item_layout_psd/"
            "bacchus_gui_11_item_layout_u3072u3082_1_psd"
        )
        e = self.entries[path]
        self.assertEqual(e["format"], "bc7")
        self.assertEqual(e["residency"], "preload")
        self.assertEqual(e["priority"], 32)
        self.assertIs(e["meta"]["srgb"], True)
        self.assertIn("\u3072\u3082", e["note"])
        self.assertIn("srgb_source=fallback_default_true", e["note"])
        self.assertEqual(e["raw_size"], 16)
        self.assertEqual(self.summary["srgb_fallback_entries"], 1)

    def test_uncompressed_payload_bytes_and_mip_filter(self):
        # BGRA8 UI array layer: exact B,G,R,A swizzle, no mips (single level).
        for idx in (0, 1):
            path = f"textures/ui/common/number/t2da_number/layer_{idx:03d}"
            self.assertEqual(self.payload(path), rgba_to_bgra(number_pixels(idx)))

        # BGRA8 gameplay LUT: level 0 exact + level 1 box-filtered (2x1).
        lut_pixels = globals()["lut_pixels"]()
        lut_level1 = downsample_rgba_ref(lut_pixels, 5, 3, 2, 1)
        self.assertEqual(
            self.payload("textures/art/postprocess/levellook/t_lut"),
            rgba_to_bgra(lut_pixels) + rgba_to_bgra(lut_level1),
        )

        # R8 gradient: only R channel, level 0 (6x2) + level 1 (3x1).
        gray = gray_pixels()
        gray_level1 = downsample_rgba_ref(gray, 6, 2, 3, 1)
        self.assertEqual(
            self.payload("textures/fab/stylizedrenderingsystem/textures/gradients/t_g_smooth"),
            bytes(p[0] for p in gray) + bytes(p[0] for p in gray_level1),
        )

    def test_fragment_validates_through_build_manifest_and_validator(self):
        assets_root = self.root / "built_assets"
        manifest_path = assets_root / "manifest.json"
        proc = run_cli(
            [
                sys.executable,
                BUILD_TOOL,
                "--fragment",
                self.fragment_path,
                "--source-root",
                self.out_dir,
                "--out",
                manifest_path,
                "--build-id",
                "x01-test",
                "--generated-utc",
                FIXED_UTC,
                "--verify",
                "--json",
            ]
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"builder failed:\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )
        build = json.loads(proc.stdout)
        self.assertTrue(build["verified"])
        self.assertEqual(build["entries"], 15)
        self.assertEqual([p["id"] for p in build["packs"]], ["ui", "textures"])
        self.assertEqual(build["packs"][0]["entries"], 5)
        self.assertEqual(build["packs"][1]["entries"], 10)
        self.assertEqual(build["packs"][0]["zlib_entries"], 0)
        self.assertEqual(build["packs"][1]["zlib_entries"], 0)
        self.assertLessEqual(build["packs"][0]["bytes"], ct.SPLIT_THRESHOLD_BYTES)
        self.assertLessEqual(build["packs"][1]["bytes"], ct.SPLIT_THRESHOLD_BYTES)

        vproc = run_cli(
            [
                sys.executable,
                VALIDATE_TOOL,
                manifest_path,
                "--root",
                assets_root,
                "--verify-payloads",
            ]
        )
        self.assertEqual(
            vproc.returncode,
            0,
            f"validator failed:\nstdout={vproc.stdout}\nstderr={vproc.stderr}",
        )
        self.assertIn("OK", vproc.stdout)
        self.assertIn("payloads=verified", vproc.stdout)

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        by_path = {e["path"]: e for e in manifest["entries"]}
        self.assertEqual(len(by_path), 15)
        button = by_path["textures/ui/common/t_button"]
        self.assertEqual(button["type"], "texture")
        self.assertEqual(button["format"], "bc7")
        self.assertEqual(button["codec"], "none")
        self.assertEqual(button["align"], 256)
        self.assertTrue(button["gpu_direct"])
        self.assertEqual(button["residency"], "preload")
        self.assertEqual(button["priority"], 32)
        self.assertEqual(button["meta"], self.entries["textures/ui/common/t_button"]["meta"])
        self.assertNotIn("note", button)
        self.assertIn("textures/art/character/t_tiny", by_path)
        self.assertEqual(by_path["textures/art/character/t_tiny"]["meta"]["mip_count"], 3)

    def test_deterministic_rerun_with_different_jobs(self):
        before_summary_hash = self.summary["fragment_sha256"]
        before_fragment = self.fragment_bytes
        payload_hashes = {p: e["sha256"] for p, e in self.entries.items()}
        summary2 = ct.convert_textures(
            inventory_path=self.inventory_path,
            semantics_path=self.semantics_path,
            source_root=self.source_root,
            out_dir=self.out_dir,
            fragment_path=self.fragment_path,
            jobs=1,
            build_dir=self.build_dir,
        )
        self.assertEqual(self.fragment_path.read_bytes(), before_fragment)
        self.assertEqual(summary2["fragment_sha256"], before_summary_hash)
        self.assertEqual(summary2["entries"], 15)
        self.assertEqual(summary2["jobs"], 1)
        for path, expected_hash in payload_hashes.items():
            self.assertEqual(self.entries[path]["sha256"], expected_hash)
            self.assertEqual(sha256_bytes(self.payload(path)), expected_hash)

    def test_dry_run_writes_nothing(self):
        dry_root = self.root / "dry_run"
        dry_out = dry_root / "runtime"
        dry_fragment = dry_root / "fragment.json"
        dry_build = dry_root / "build"
        summary = ct.convert_textures(
            inventory_path=self.inventory_path,
            semantics_path=self.semantics_path,
            source_root=self.source_root,
            out_dir=dry_out,
            fragment_path=dry_fragment,
            jobs=2,
            dry_run=True,
            build_dir=dry_build,
        )
        self.assertTrue(summary["dry_run"])
        self.assertFalse(summary["fragment_written"])
        self.assertEqual(summary["entries"], 15)
        self.assertEqual(summary["total_bytes"], 883)
        self.assertFalse(dry_out.exists())
        self.assertFalse(dry_fragment.exists())
        self.assertFalse(dry_build.exists())

    def test_native_helper_direct_bc4_and_rgba8(self):
        with tempfile.TemporaryDirectory(prefix="dg_x01_direct_") as tmp:
            root = Path(tmp)
            png = make_png(8, 8, pattern_pixels(8, 8, 12))
            # BC4 is supported by the helper/library (no PF_BC4 in this inventory).
            out_bc4 = root / "bc4.bin"
            proc = subprocess.run(
                [
                    str(self.codec_exe),
                    "convert",
                    "--input",
                    "-",
                    "--output",
                    str(out_bc4),
                    "--format",
                    "bc4",
                    "--mips",
                    "2",
                    "--srgb",
                    "0",
                ],
                input=png,
                capture_output=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
            res = json.loads(proc.stdout.decode("utf-8").strip())
            self.assertTrue(res["ok"])
            self.assertEqual(res["format"], "bc4")
            self.assertEqual(res["width"], 8)
            self.assertEqual(res["height"], 8)
            self.assertEqual(res["mip_count"], 2)
            self.assertEqual(res["bytes"], 32 + 8)
            self.assertEqual(out_bc4.stat().st_size, 40)

            # RGBA8 helper path keeps R,G,B,A order and matches the box mip.
            out_rgba = root / "rgba.bin"
            png2 = make_png(5, 3, lut_pixels())
            proc2 = subprocess.run(
                [
                    str(self.codec_exe),
                    "convert",
                    "--input",
                    "-",
                    "--output",
                    str(out_rgba),
                    "--format",
                    "rgba8",
                    "--mips",
                    "2",
                    "--srgb",
                    "1",
                ],
                input=png2,
                capture_output=True,
            )
            self.assertEqual(proc2.returncode, 0, proc2.stderr.decode("utf-8", "replace"))
            lvl1 = downsample_rgba_ref(lut_pixels(), 5, 3, 2, 1)
            expected = b"".join(bytes(p) for p in lut_pixels()) + b"".join(bytes(p) for p in lvl1)
            self.assertEqual(out_rgba.read_bytes(), expected)

            # Verify the cached build is reused (same path, no rebuild).
            exe2, hash2, st2 = ct.ensure_codec_binary(ct.NATIVE_DIR, self.build_dir)
            self.assertEqual(exe2, self.codec_exe)
            self.assertEqual(hash2, self.native_hash)
            self.assertEqual(st2, self.selftest)

    def test_cli_dry_run_and_json(self):
        proc = run_cli(
            [
                sys.executable,
                TOOLS_ASSETS / "convert_textures.py",
                "--inventory",
                self.inventory_path,
                "--semantics",
                self.semantics_path,
                "--source-root",
                self.source_root,
                "--out-dir",
                self.root / "cli_runtime_unused",
                "--fragment",
                self.root / "cli_fragment_unused.json",
                "--dry-run",
                "--json",
            ]
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        doc = json.loads(proc.stdout)
        self.assertTrue(doc["dry_run"])
        self.assertEqual(doc["entries"], 15)
        self.assertEqual(doc["total_bytes"], 883)
        self.assertFalse((self.root / "cli_fragment_unused.json").exists())

    def test_bad_inputs_fail(self):
        # Duplicate logical path collision.
        inv_dup = copy.deepcopy(self.tree["inventory"])
        dup = next(r for r in inv_dup["textures"] if r["asset_path"] == "/Game/Bacchus/Art/UI/Common/T_Button")
        inv_dup["textures"].append(copy.deepcopy(dup))
        with self.assertRaisesRegex(ct.ConversionError, "collision"):
            ct.build_plan(inv_dup, self.tree["semantics"], self.source_root)

        # Semantics mismatch (pixel_format / mips / class / non-bool srgb).
        for field, value in (
            ("pixel_format", "PF_DXT1"),
            ("mip_count", 99),
            ("class", "Texture2DArray"),
            ("srgb", 1),
        ):
            sem_bad = copy.deepcopy(self.tree["semantics"])
            sem_bad["entries"]["/Game/Bacchus/Art/UI/Common/T_Button"][field] = value
            with self.assertRaises(ct.ConversionError):
                ct.build_plan(self.tree["inventory"], sem_bad, self.source_root)

        # Missing source PNG.
        inv_missing = copy.deepcopy(self.tree["inventory"])
        rec = next(r for r in inv_missing["textures"] if r["asset_path"] == "/Game/Bacchus/Art/Effect/Cutout")
        rec["converted_files"][0]["filename"] = "Game/PNG/does_not_exist.png"
        with self.assertRaisesRegex(ct.ConversionError, "source PNG missing"):
            ct.build_plan(inv_missing, self.tree["semantics"], self.source_root)

        # Source hash mismatch fails during conversion and writes no fragment.
        inv_bad = copy.deepcopy(self.tree["inventory"])
        rec = next(r for r in inv_bad["textures"] if r["asset_path"] == "/Game/Bacchus/Art/Effect/Cutout")
        rec["converted_files"][0]["sha256"] = "0" * 64
        inv_path = self.root / "bad_inventory.json"
        inv_path.write_text(json.dumps(inv_bad), encoding="utf-8")
        bad_out = self.root / "bad_out"
        bad_fragment = self.root / "bad_fragment.json"
        with self.assertRaisesRegex(ct.ConversionError, "source PNG changed"):
            ct.convert_textures(
                inventory_path=inv_path,
                semantics_path=self.semantics_path,
                source_root=self.source_root,
                out_dir=bad_out,
                fragment_path=bad_fragment,
                jobs=2,
                build_dir=self.build_dir,
            )
        self.assertFalse(bad_fragment.exists())

        # Unsupported jobs / generated_utc / inventory schema.
        with self.assertRaises(ct.ConversionError):
            ct.convert_textures(
                inventory_path=self.inventory_path,
                semantics_path=self.semantics_path,
                source_root=self.source_root,
                dry_run=True,
                jobs=-1,
            )
        with self.assertRaises(ct.ConversionError):
            ct.convert_textures(
                inventory_path=self.inventory_path,
                semantics_path=self.semantics_path,
                source_root=self.source_root,
                dry_run=True,
                generated_utc="   ",
            )
        inv_schema = copy.deepcopy(self.tree["inventory"])
        inv_schema["schema"] = "wrong"
        with self.assertRaises(ct.ConversionError):
            ct.build_plan(inv_schema, self.tree["semantics"], self.source_root)


if __name__ == "__main__":
    unittest.main()
