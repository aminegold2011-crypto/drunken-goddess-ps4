#!/usr/bin/env python3
"""Synthetic tests for tools/assets/convert_flipbooks.py (x09).

Run from the repository root:

  python tests/assets/test_convert_flipbooks.py -v
  python -m unittest discover -s tests/assets -p "test_convert_flipbooks.py" -v

Everything is synthetic: tiny generated WebPs, inventories and payloads in a
temporary directory. No original game content is read or produced. Pillow with
WebP support is required for the WebP decode/encode tests (the pure layout and
timing tests run with the standard library only).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
if str(TOOLS_ASSETS) not in sys.path:
    sys.path.insert(0, str(TOOLS_ASSETS))

import convert_flipbooks as cf  # noqa: E402

try:
    from PIL import Image
except Exception:  # pragma: no cover - exercised only where Pillow is absent
    Image = None

CONVERT_TOOL = TOOLS_ASSETS / "convert_flipbooks.py"
BUILD_TOOL = TOOLS_ASSETS / "build_manifest.py"
HAS_PILLOW = Image is not None

CONTENT_PREFIX = "flipbooks/TestProj/Content/Bacchus"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _frame(color_rects, size=(64, 48)):
    """Build a synthetic RGBA frame with opaque rectangle outlines.

    Outlines (rather than solid rectangles) keep transparent pixels inside the
    frame's alpha bounding box. Pillow/libwebp otherwise drops the VP8X alpha
    flag for fully tight, alpha-free animation frames.
    """
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    for (x, y, w, h, rgba) in color_rects:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if xx in (x, x + w - 1) or yy in (y, y + h - 1):
                    im.putpixel((xx, yy), rgba)
    return im


def _save_anim_webp(path: Path, frames, durations):
    path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        path,
        format="WEBP",
        save_all=True,
        append_images=frames[1:],
        duration=list(durations),
        loop=0,
        lossless=True,
    )


def _save_still_webp(path: Path, frame):
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.save(path, format="WEBP", lossless=True)


def _inventory_entry(name: str, rel: str, fps, frames, sprites, keyframes,
                     asset_path: str, default_material=None):
    return {
        "name": name,
        "assetPath": asset_path,
        "fps": fps,
        "frames": frames,
        "durationSeconds": frames / fps,
        "keyFrameCount": len(keyframes),
        "keyFrames": [{"sprite": s, "frameRun": 1} for s in keyframes],
        "spriteCount": len(set(keyframes)),
        "sprites": sorted(set(keyframes)),
        "defaultMaterial": default_material,
        "conversion": {
            "status": "converted",
            "format": "animated-webp",
            "output": rel,
            "bytes": None,
            "sha256": None,
        },
    }


def build_synthetic_workspace(root: Path, *, durations_override=None,
                              frame_count_override=None, duplicate_sprites=None):
    """Create inventory + WebPs under root; return (inventory_path, models_cache)."""
    models = root / "models"
    flip_root = models / "flipbooks" / "TestProj" / "Content" / "Bacchus"

    # Animated Fam flipbook: 4 playback frames, 3 unique sprites (frame 2 repeats sprite B).
    fam_name = "PF_TEST_FAM_A"
    fam_rel = f"{CONTENT_PREFIX}/Art/Character/Fam/Animation/{fam_name}.webp"
    fam_path = models / fam_rel
    a = _frame([(4, 4, 10, 10, (255, 0, 0, 255))])
    b = _frame([(20, 6, 16, 12, (0, 255, 0, 255))])
    c = _frame([(36, 2, 8, 20, (0, 0, 255, 255))])
    # NOTE: Pillow's animated-WebP muxer merges *consecutive* identical frames
    # (summing their durations), so the repeated sprite is placed non-consecutively
    # to keep four ANMF frames while still exercising frame de-duplication.
    fam_frames = [a, b, c, b]
    fam_durs = cf.expected_frame_durations(4, 24, 1)
    if durations_override is not None:
        fam_durs = durations_override
    fam_sprites = ["S_A", "S_B", "S_C"]
    fam_kf = ["S_A", "S_B", "S_C", "S_B"]
    if duplicate_sprites == "same_sprite_diff_pixels":
        d = _frame([(50, 30, 8, 8, (9, 9, 9, 255))])
        fam_frames = [a, b, c, d]
    elif duplicate_sprites == "diff_sprites_same_pixels":
        fam_frames = [a, b, c, b]
        fam_kf = ["S_A", "S_B", "S_C", "S_D"]
        fam_sprites = ["S_A", "S_B", "S_C", "S_D"]
    _save_anim_webp(fam_path, fam_frames, fam_durs)

    # UI menu flipbook: 3 unique frames @ 12 fps.
    menu_name = "PF_TEST_MENU"
    menu_rel = f"{CONTENT_PREFIX}/Art/Character/Ghost/Animation_Menu/{menu_name}.webp"
    menu_path = models / menu_rel
    m0 = _frame([(2, 2, 6, 6, (10, 20, 30, 255))])
    m1 = _frame([(4, 4, 6, 6, (40, 50, 60, 255))])
    m2 = _frame([(6, 6, 6, 6, (70, 80, 90, 255))])
    menu_frames = [m0, m1, m2]
    menu_kf = ["M_0", "M_1", "M_2"]
    menu_sprites = ["M_0", "M_1", "M_2"]
    if frame_count_override is not None:
        # Save fewer WebP frames than the inventory claims.
        _save_anim_webp(menu_path, menu_frames[:frame_count_override],
                        cf.expected_frame_durations(frame_count_override, 12, 1))
    else:
        _save_anim_webp(menu_path, menu_frames, cf.expected_frame_durations(3, 12, 1))

    # Still single-frame EVENT_010 flipbook @ 24 fps (VP8L, no ANMF).
    ev_name = "PF_TEST_EVENT_00"
    ev_rel = f"{CONTENT_PREFIX}/EventScript/Event/EVENT_010/{ev_name}.webp"
    ev_path = models / ev_rel
    ev_frame = _frame([(8, 8, 12, 12, (5, 6, 7, 255))])
    _save_still_webp(ev_path, ev_frame)

    # Front/back pair bound to a synthetic FamAnimationDataAsset (looping=True).
    front_name = "PF_TEST_PAIR_FRONT"
    back_name = "PF_TEST_PAIR_BACK"
    front_rel = f"{CONTENT_PREFIX}/Art/Character/Fam/Animation/{front_name}.webp"
    back_rel = f"{CONTENT_PREFIX}/Art/Character/Fam/Animation/{back_name}.webp"
    f0 = _frame([(3, 3, 8, 8, (100, 0, 0, 255))])
    f1 = _frame([(3, 3, 8, 8, (120, 0, 0, 255))])
    b0 = _frame([(12, 12, 8, 8, (0, 100, 0, 255))])
    b1 = _frame([(12, 12, 8, 8, (0, 120, 0, 255))])
    _save_anim_webp(front_path := models / front_rel, [f0, f1], cf.expected_frame_durations(2, 15, 1))
    _save_anim_webp(back_path := models / back_rel, [b0, b1], cf.expected_frame_durations(2, 15, 1))
    assert front_path.is_file() and back_path.is_file()

    entries = [
        _inventory_entry(
            fam_name, fam_rel, 24.0, 4, fam_sprites, fam_kf,
            f"/Game/Bacchus/Art/Character/Fam/Animation/{fam_name}",
            "BaseM_SpriteMaterial_DisableDepthTest",
        ),
        _inventory_entry(
            menu_name, menu_rel, 12.0, 3, menu_sprites, menu_kf,
            f"/Game/Bacchus/Art/Character/Ghost/Animation_Menu/{menu_name}",
            None,
        ),
        _inventory_entry(
            ev_name, ev_rel, 24.0, 1, ["E_0"], ["E_0"],
            f"/Game/Bacchus/EventScript/Event/EVENT_010/{ev_name}",
            None,
        ),
        _inventory_entry(
            front_name, front_rel, 15.0, 2, ["F_0", "F_1"], ["F_0", "F_1"],
            f"/Game/Bacchus/Art/Character/Fam/Animation/{front_name}",
            None,
        ),
        _inventory_entry(
            back_name, back_rel, 15.0, 2, ["B_0", "B_1"], ["B_0", "B_1"],
            f"/Game/Bacchus/Art/Character/Fam/Animation/{back_name}",
            "MI_SpriteMaterialMask",
        ),
    ]
    for e in entries:
        p = models / e["conversion"]["output"]
        e["conversion"]["bytes"] = p.stat().st_size
        e["conversion"]["sha256"] = _sha(p.read_bytes())

    inv = {
        "schema": "dgps4.model_inventory.v1",
        "assets": {
            "paperFlipbooks": entries,
            "famAnimationDataAssets": [
                {
                    "kind": "flipbookPair",
                    "name": "DA_Test_Pair",
                    "assetPath": "/Game/Bacchus/Data/DA_Test_Pair",
                    "data": {
                        "looping": True,
                        "keepLoaded": True,
                        "flipbookFront": f"/Game/Bacchus/Art/Character/Fam/Animation/{front_name}.{front_name}",
                        "flipbookBack": f"/Game/Bacchus/Art/Character/Fam/Animation/{back_name}.{back_name}",
                    },
                }
            ],
        },
    }
    inv_path = root / "model_inventory.json"
    inv_path.write_text(json.dumps(inv), encoding="utf-8")
    return inv_path, models


def run_cli(args, cwd=REPO_ROOT):
    return subprocess.run(
        [sys.executable, *[str(a) for a in args]],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=180,
    )


class PureHelperTests(unittest.TestCase):
    """Standard-library-only checks for scheduling, layout and canonical paths."""

    def test_expected_frame_durations_known_fps(self):
        cases = {
            (24, 1): [42, 41, 42, 42],
            (15, 1): [67, 66, 67, 67],
            (12, 1): [83, 84, 83, 83],
            (60, 1): [17, 16, 17, 17],
        }
        for (num, den), expected in cases.items():
            self.assertEqual(cf.expected_frame_durations(len(expected), num, den), expected)
            self.assertEqual(sum(expected), cf.duration_ms_for(len(expected), num, den))
        # 24 fps over 20 frames: 13x42ms + 7x41ms = 833ms; 15 fps over 20 = 1333ms.
        d24 = cf.expected_frame_durations(20, 24, 1)
        self.assertEqual((sum(d24), d24.count(42), d24.count(41)), (833, 13, 7))
        d15 = cf.expected_frame_durations(20, 15, 1)
        self.assertEqual((sum(d15), d15.count(67), d15.count(66)), (1333, 13, 7))
        # 40 fps single frame rounds half up to 25ms; 60 fps rounds 16.67 -> 17.
        self.assertEqual(cf.expected_frame_durations(1, 40, 1), [25])
        self.assertEqual(cf.expected_frame_durations(1, 60, 1), [17])
        # 42-frame trick clip @24 fps = exactly 1750ms.
        d42 = cf.expected_frame_durations(42, 24, 1)
        self.assertEqual(len(d42), 42)
        self.assertEqual(sum(d42), 1750)

    def test_expected_frame_durations_matches_cumulative_half_up(self):
        for fps_num, fps_den, n in [(24, 1, 37), (15, 1, 33), (12, 1, 6), (40, 1, 18), (60, 1, 18)]:
            durations = cf.expected_frame_durations(n, fps_num, fps_den)
            self.assertEqual(len(durations), n)
            total = 0
            for i, d in enumerate(durations):
                total += d
                self.assertEqual(total, int(((i + 1) * 1000.0 * fps_den / fps_num) + 0.5))
                self.assertGreaterEqual(d, 1000 // fps_num)

    def test_plan_pages_single_and_multi_page_limits(self):
        # 24x24 cells, default limits: 4x4 grid = 16 cells fits 16 frames on one page.
        pages = cf.plan_pages(16, 24, 24)
        self.assertEqual(len(pages), 1)
        self.assertEqual((pages[0]["columns"], pages[0]["rows"], pages[0]["count"]), (4, 4, 16))
        # Small limits force deterministic pagination with full coverage and no limit violation.
        for count, cw, ch, max_dim, max_pix in [
            (35, 1000, 993, 8192, 4096 * 4096),
            (17, 40, 30, 128, 128 * 128),
            (9, 32, 32, 96, 96 * 96),
            (5, 100, 100, 100, 100 * 100),
            (20, 64, 16, 128, 128 * 128),
        ]:
            pages = cf.plan_pages(count, cw, ch, max_dim=max_dim, max_pixels=max_pix)
            self.assertEqual(sum(p["count"] for p in pages), count)
            self.assertGreaterEqual(len(pages), 1)
            for p in pages:
                used_rows = (p["count"] + p["columns"] - 1) // p["columns"]
                self.assertLessEqual(p["rows"], used_rows)
                self.assertLessEqual(p["columns"] * cw, max_dim)
                self.assertLessEqual(p["rows"] * ch, max_dim)
                self.assertLessEqual(p["columns"] * p["rows"] * cw * ch, max_pix)
                self.assertGreaterEqual(p["columns"], 1)
                self.assertGreaterEqual(p["count"], 1)

    def test_plan_pages_rejects_oversize_cell(self):
        with self.assertRaises(cf.FlipbookError):
            cf.plan_pages(1, 20000, 10)
        with self.assertRaises(cf.FlipbookError):
            cf.plan_pages(0, 10, 10)

    def test_canonical_slug_and_paths(self):
        self.assertEqual(cf.slug_for("PF_FAM_CHEERS_A_TYPEA"), "pf_fam_cheers_a_typea")
        self.assertRegex(cf.slug_for("PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE"), r"^[a-z0-9][a-z0-9._-]*$")
        self.assertLessEqual(len(cf.slug_for("PF_FAM_PUKE_A_02_BACK_Event_010_00")), 64)
        self.assertEqual(cf.logical_texture_path("x", "ui", 0), "textures/ui/anim/x/p0")
        self.assertEqual(cf.logical_texture_path("x", "fam", 2), "textures/anim/x/p2")
        self.assertEqual(cf.logical_data_path("x"), "data/anim/x")
        self.assertEqual(cf.payload_rel_path("textures/ui/anim/x/p0"), "payload/textures/ui/anim/x/p0.raw")
        self.assertEqual(cf.payload_rel_data_path("data/anim/x"), "payload/data/anim/x.json")
        with self.assertRaises(cf.FlipbookError):
            cf.slug_for("Bad Slug!")
        with self.assertRaises(cf.FlipbookError):
            cf.slug_for("CON")

    def test_group_category_classification(self):
        self.assertEqual(
            cf.derive_group_category(
                "/Game/Bacchus/Art/Character/Ghost/Animation_Menu/PF_GHOST_A_Menu", "PF_GHOST_A_Menu"),
            ("ui", "ghost_menu"),
        )
        self.assertEqual(
            cf.derive_group_category(
                "/Game/Bacchus/EventScript/Event/EVENT_010/PF_FAM_PUKE_A_02_BACK_Event_010_00",
                "PF_FAM_PUKE_A_02_BACK_Event_010_00"),
            ("fam", "fam_event_010"),
        )
        self.assertEqual(
            cf.derive_group_category(
                "/Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/PF_FAM_TRICK_TYPE-BOTTLE",
                "PF_FAM_TRICK_TYPE-BOTTLE"),
            ("fam", "fam_trick"),
        )
        self.assertEqual(
            cf.derive_group_category(
                "/Game/Bacchus/Art/Character/Fam/Animation/FP_FAM_RESULT_A_TYPEA_01_BACK",
                "FP_FAM_RESULT_A_TYPEA_01_BACK"),
            ("fam", "fam_character"),
        )

    def test_loop_policy(self):
        self.assertEqual(cf.loop_policy("PF_FIRE_A_TYPEA_LOOP", "fam", "effect_fire", []), (True, "default_policy"))
        self.assertEqual(cf.loop_policy("PF_TEST_MENU", "ui", "ghost_menu", []), (True, "default_policy"))
        self.assertEqual(cf.loop_policy("PF_GHOST_A", "fam", "ghost", []), (True, "default_policy"))
        self.assertEqual(cf.loop_policy("PF_FAM_CHEERS_A_TYPEA", "fam", "fam_character", []), (False, "default_policy"))
        binding = [{"looping": False, "asset_name": "DA", "asset_path": "/DA", "side": "front",
                    "keep_loaded": False}]
        self.assertEqual(cf.loop_policy("PF_FAM_CHEERS_A_TYPEA", "fam", "fam_character", binding),
                         (False, "fam_animation_data_asset"))
        binding[0]["looping"] = True
        self.assertEqual(cf.loop_policy("PF_X", "fam", "fam_character", binding),
                         (True, "fam_animation_data_asset"))

    def test_render_hints(self):
        self.assertEqual(cf.render_hints("BaseM_SpriteMaterial_DisableDepthTest"),
                         {"overlay": True, "depth_test": False, "alpha_test": False})
        self.assertEqual(cf.render_hints("MI_SpriteMaterialMask"),
                         {"overlay": False, "depth_test": True, "alpha_test": True})
        self.assertEqual(cf.render_hints(None), {"overlay": False, "depth_test": True, "alpha_test": False})


@unittest.skipUnless(HAS_PILLOW, "Pillow with WebP support is required for synthetic WebP tests")
class SyntheticConversionTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="dg_x09_test_")
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _run_convert(self, ws, *extra):
        inv_path, models = ws
        out = self.tmp / "cache_flipbooks"
        manifest = self.tmp / "manifest.json"
        fragment = self.tmp / "fragment.json"
        res = run_cli([
            CONVERT_TOOL,
            "--inventory", inv_path,
            "--models-cache", models,
            "--out", out,
            "--manifest-out", manifest,
            "--fragment-out", fragment,
            *extra,
        ])
        return res, out, manifest, fragment

    def test_full_synthetic_convert_verify_and_manifest_build(self):
        ws = build_synthetic_workspace(self.tmp / "ws")
        res, out, manifest_path, fragment_path = self._run_convert(ws)
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertIn("flipbooks=5/5", res.stdout)
        self.assertIn("playback_frames=12", res.stdout)  # 4 + 3 + 1 + 2 + 2
        self.assertIn("unique_frames=11", res.stdout)    # 3 + 3 + 1 + 2 + 2

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], cf.SCHEMA_MANIFEST)
        self.assertEqual(manifest["generator"], cf.GENERATOR)
        summary = manifest["summary"]
        self.assertEqual(summary["flipbooks"], 5)
        self.assertEqual(summary["playback_frames"], 12)
        self.assertEqual(summary["unique_frames"], 11)
        self.assertEqual(summary["atlas_pages"], 5)
        self.assertEqual(summary["groups"], {"fam": 4, "ui": 1})
        self.assertEqual(summary["categories"],
                         {"fam_character": 3, "fam_event_010": 1, "ghost_menu": 1})
        self.assertEqual(summary["fam_bound_flipbooks"], 2)
        self.assertEqual(summary["loop_source_histogram"],
                         {"default_policy": 3, "fam_animation_data_asset": 2})
        self.assertEqual(summary["default_material_histogram"],
                         {"BaseM_SpriteMaterial_DisableDepthTest": 1, "MI_SpriteMaterialMask": 1, "null": 3})
        self.assertEqual(manifest["source_inventory"]["path"], "analysis/models/model_inventory.json")
        self.assertEqual(manifest["source_inventory"]["sha256"],
                         _sha((self.tmp / "ws" / "model_inventory.json").read_bytes()))

        by_id = {d["id"]: d for d in manifest["flipbooks"]}
        fam = by_id["pf_test_fam_a"]
        self.assertEqual(fam["schema"], "dg.anim-flipbook/1")
        self.assertEqual(fam["group"], "fam")
        self.assertEqual(fam["category"], "fam_character")
        self.assertEqual(fam["fps"], {"num": 24, "den": 1})
        self.assertEqual(fam["frame_count"], 4)
        self.assertEqual(fam["duration_ms"], 167)
        self.assertEqual(fam["duration_seconds"], {"num": 1, "den": 6})
        self.assertEqual(fam["canvas"], {"width": 64, "height": 48})
        self.assertEqual(fam["content_rect"], {"x": 4, "y": 2, "width": 40, "height": 20})
        self.assertEqual(fam["source"]["container"], "webp-vp8x-anim")
        self.assertEqual(fam["source"]["frame_durations_ms"], [42, 41, 42, 42])
        self.assertEqual(fam["source"]["duration_source"], "webp-anmf")
        self.assertFalse(fam["loop"])
        self.assertEqual(fam["loop_source"], "default_policy")
        self.assertEqual(fam["render_hints"], {"overlay": True, "depth_test": False, "alpha_test": False})
        # Frames 1 and 2 decode to identical pixels (sprite S_B) -> 3 unique slots, 4 keyframes.
        self.assertEqual(len(fam["frames"]), 3)
        self.assertEqual(len(fam["keyframes"]), 4)
        self.assertEqual([k["slot"] for k in fam["keyframes"]], [0, 1, 2, 1])
        self.assertEqual([s["sprite"] for s in fam["frames"]], ["S_A", "S_B", "S_C"])
        self.assertEqual(fam["keyframes"][1]["pixel_sha256"], fam["keyframes"][3]["pixel_sha256"])
        self.assertEqual(fam["frames"][1]["canvas_sha256"], fam["keyframes"][1]["pixel_sha256"])
        self.assertEqual(fam["keyframes"][1]["slot"], fam["frames"][1]["slot"])
        self.assertEqual(fam["atlas"]["page_count"], 1)
        page = fam["atlas"]["pages"][0]
        self.assertEqual(page["path"], "textures/anim/pf_test_fam_a/p0")
        self.assertEqual((page["width"], page["height"]), (40, 60))  # 1 column x 3 rows of 40x20 cells
        self.assertEqual((page["columns"], page["rows"], page["slots"]), (1, 3, 3))
        self.assertEqual(page["bytes"], 40 * 60 * 4)
        self.assertEqual(page["codec"], "zlib")

        # Atlas payload round-trip: extract slot cells from raw RGBA and check crop hashes.
        raw_path = out / "payload" / "textures" / "anim" / "pf_test_fam_a" / "p0.raw"
        raw = raw_path.read_bytes()
        self.assertEqual(_sha(raw), page["sha256"])
        for slot in fam["frames"]:
            rect = slot["rect"]
            cell = b"".join(
                raw[((rect["y"] + y) * page["width"] + rect["x"]) * 4:
                    ((rect["y"] + y) * page["width"] + rect["x"] + rect["width"]) * 4]
                for y in range(rect["height"])
            )
            self.assertEqual(_sha(cell), slot["pixel_sha256"])

        # UI flipbook lives under textures/ui/anim; still EVENT_010 uses fps-derived timing.
        menu = by_id["pf_test_menu"]
        self.assertEqual(menu["group"], "ui")
        self.assertEqual(menu["category"], "ghost_menu")
        self.assertTrue(menu["loop"])
        self.assertEqual(menu["source"]["frame_durations_ms"], [83, 84, 83])
        self.assertEqual(menu["atlas"]["pages"][0]["path"], "textures/ui/anim/pf_test_menu/p0")
        ev = by_id["pf_test_event_00"]
        self.assertEqual(ev["source"]["container"], "webp-vp8l-still")
        self.assertEqual(ev["source"]["frame_durations_ms"], [])
        self.assertEqual(ev["source"]["duration_source"], "fps-derived")
        self.assertEqual(ev["source"]["duration_ms"], 42)
        self.assertEqual(ev["duration_ms"], 42)
        self.assertEqual(ev["category"], "fam_event_010")

        # Bound front/back pair inherits DA looping + keepLoaded, front/back side recorded.
        pair_ids = [d["id"] for d in manifest["flipbooks"] if d["fam_bindings"]]
        self.assertEqual(sorted(pair_ids), ["pf_test_pair_back", "pf_test_pair_front"])
        front = by_id["pf_test_pair_front"]
        self.assertEqual(front["fam_bindings"][0]["asset_name"], "DA_Test_Pair")
        self.assertEqual(front["fam_bindings"][0]["side"], "front")
        self.assertTrue(front["fam_bindings"][0]["looping"])
        self.assertTrue(front["fam_bindings"][0]["keep_loaded"])
        self.assertTrue(front["loop"])
        self.assertEqual(front["loop_source"], "fam_animation_data_asset")

        # Fragment structure.
        fragment = json.loads(fragment_path.read_text(encoding="utf-8"))
        self.assertEqual(fragment["schema"], "dg.asset-fragment/1")
        self.assertEqual(fragment["producer"], cf.PRODUCER)
        entries = {e["path"]: e for e in fragment["entries"]}
        self.assertEqual(len(entries), 1 + 5 + 5)  # index + pages + descriptors
        self.assertEqual(entries["data/anim/index"]["type"], "data")
        self.assertEqual(entries["data/anim/index"]["residency"], "preload")
        self.assertEqual(entries["data/anim/index"]["meta"],
                         {"dataset": "anim_flipbook_index", "encoding": "utf-8", "schema": cf.SCHEMA_INDEX})
        tex = entries["textures/anim/pf_test_fam_a/p0"]
        self.assertEqual(tex["type"], "texture")
        self.assertEqual(tex["format"], "rgba8")
        self.assertEqual(tex["residency"], "ondemand")
        self.assertEqual(tex["align"], 256)
        self.assertTrue(tex["gpu_direct"])
        self.assertEqual(tex["meta"], {
            "width": 40, "height": 60, "pixel_format": "rgba8",
            "srgb": True, "mip_count": 1, "pitch_bytes": 160,
        })
        desc_entry = entries["data/anim/pf_test_fam_a"]
        self.assertEqual(desc_entry["deps"], ["textures/anim/pf_test_fam_a/p0"])
        self.assertEqual(desc_entry["meta"],
                         {"dataset": "anim_flipbooks", "encoding": "utf-8", "schema": cf.SCHEMA_DESCRIPTOR})
        for e in fragment["entries"]:
            self.assertRegex(e["path"], r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
            self.assertLessEqual(len(e["path"]), 120)
            self.assertFalse(e["path"].startswith("/"))
            self.assertTrue((out / e["source"]).is_file())

        # --verify passes end-to-end against freshly decoded WebP frames.
        ver = run_cli([
            CONVERT_TOOL, "--inventory", ws[0], "--models-cache", ws[1],
            "--out", out, "--manifest-out", manifest_path, "--fragment-out", fragment_path,
            "--verify",
        ])
        self.assertEqual(ver.returncode, 0, ver.stderr + ver.stdout)
        self.assertIn("VERIFY OK: flipbooks=5 playback_frames=12 unique_frames=11", ver.stdout)

        # The fragment builds and verifies through the canonical manifest packer.
        build_dir = self.tmp / "build"
        build_dir.mkdir()
        built = run_cli([
            BUILD_TOOL,
            "--fragment", fragment_path,
            "--source-root", out,
            "--out", build_dir / "manifest.json",
            "--assets-root", build_dir,
            "--build-id", "x09-synthetic",
            "--generated-utc", "2026-01-01T00:00:00Z",
            "--verify",
        ])
        self.assertEqual(built.returncode, 0, built.stderr + built.stdout)
        built_manifest = json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(built_manifest["schema"], "dg.asset-manifest/1")
        self.assertEqual(len(built_manifest["entries"]), 11)
        paths = {e["path"] for e in built_manifest["entries"]}
        self.assertEqual(paths, set(entries))
        # Data entries zlib-compress in auto mode; textures keep the explicit converter codec.
        by_path = {e["path"]: e for e in built_manifest["entries"]}
        self.assertEqual(by_path["data/anim/index"]["codec"], "zlib")
        self.assertEqual(by_path["data/anim/pf_test_fam_a"]["codec"], "zlib")
        self.assertEqual(by_path["textures/anim/pf_test_fam_a/p0"]["codec"], "zlib")
        self.assertEqual(by_path["textures/ui/anim/pf_test_menu/p0"]["codec"], "zlib")

    def test_duration_mismatch_is_rejected(self):
        ws = build_synthetic_workspace(self.tmp / "ws", durations_override=[40, 40, 40, 40])
        res, _, _, _ = self._run_convert(ws)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("do not match fps", res.stderr)

    def test_frame_count_mismatch_is_rejected(self):
        ws = build_synthetic_workspace(self.tmp / "ws", frame_count_override=2)
        res, _, _, _ = self._run_convert(ws)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("frame count", res.stderr)

    def test_same_sprite_with_different_pixels_is_rejected(self):
        ws = build_synthetic_workspace(self.tmp / "ws", duplicate_sprites="same_sprite_diff_pixels")
        res, _, _, _ = self._run_convert(ws)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("different pixels", res.stderr)

    def test_different_sprites_with_identical_pixels_are_rejected(self):
        ws = build_synthetic_workspace(self.tmp / "ws", duplicate_sprites="diff_sprites_same_pixels")
        res, _, _, _ = self._run_convert(ws)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("identical pixels", res.stderr)

    def test_filter_partial_conversion_does_not_delete_cache_and_verifies(self):
        ws = build_synthetic_workspace(self.tmp / "ws")
        res, out, manifest_path, fragment_path = self._run_convert(
            ws, "--filter", "PF_TEST_MENU",
            "--manifest-out", self.tmp / "m2.json",
            "--fragment-out", self.tmp / "f2.json",
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertIn("flipbooks=1/5", res.stdout)
        m = json.loads((self.tmp / "m2.json").read_text(encoding="utf-8"))
        self.assertEqual([d["id"] for d in m["flipbooks"]], ["pf_test_menu"])
        self.assertEqual(len(m["flipbooks"][0]["atlas"]["pages"]), 1)

    def test_verify_detects_payload_tampering(self):
        ws = build_synthetic_workspace(self.tmp / "ws")
        res, out, manifest_path, fragment_path = self._run_convert(ws)
        self.assertEqual(res.returncode, 0, res.stderr)
        payload = out / "payload" / "textures" / "anim" / "pf_test_fam_a" / "p0.raw"
        data = bytearray(payload.read_bytes())
        data[0] ^= 0xFF
        payload.write_bytes(bytes(data))
        ver = run_cli([
            CONVERT_TOOL, "--inventory", ws[0], "--models-cache", ws[1],
            "--out", out, "--manifest-out", manifest_path, "--fragment-out", fragment_path,
            "--verify",
        ])
        self.assertNotEqual(ver.returncode, 0)
        self.assertIn("sha256 mismatch", ver.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
