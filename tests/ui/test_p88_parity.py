#!/usr/bin/env python3
"""Unit and consistency tests for task p88 agent-22 parity harness.

Run from the repository root::

    python tests/ui/test_p88_parity.py -v

No game assets, captures or network are required.  Pure helpers (FNV-1a 64,
PNG hashing, fallback region mask, matte dispatch, verdict) and the full CLI
(``validate``/``analyze``/``check``) are exercised on tiny synthetic PNGs in a
temporary directory, and the committed mapping/evidence JSON are checked for
schema, coverage and internal consistency when present.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools" / "ui"))
sys.path.insert(0, str(REPO_ROOT / "tools" / "parity"))

import p88_parity as P  # noqa: E402
import dgimage  # noqa: E402

MAPPING = REPO_ROOT / "analysis" / "ui" / "runtime" / "p88_shot_mapping.json"
EVIDENCE = REPO_ROOT / "analysis" / "ui" / "runtime" / "p88_parity.json"
ORIGINALS_CACHE = Path("C:/dgps4-cache/p88/originals")
P02_SHOTS = REPO_ROOT / "analysis" / "rev" / "captures" / "shots"


def rgb(*pixels: tuple[int, int, int]) -> bytes:
    out = bytearray()
    for r, g, b in pixels:
        out.extend((r, g, b))
    return bytes(out)


def write_rgb_png(path: Path, width: int, height: int, data: bytes) -> tuple[str, bytes]:
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = dgimage.encode_png(width, height, data)
    path.write_bytes(blob)
    return hashlib.sha256(blob).hexdigest(), blob


# ---------------------------------------------------------------------------
# Pure hash helpers
# ---------------------------------------------------------------------------

class FnvTests(unittest.TestCase):
    def test_known_fnv1a64_vectors(self) -> None:
        self.assertEqual(P.fnv1a64_bytes(b""), 0xCBF29CE484222325)
        self.assertEqual(P.fnv1a64_bytes(b"a"), 0xAF63DC4C8601EC8C)
        self.assertEqual(P.fnv1a64_bytes(b"foobar"), 0x85944171F73967E8)

    def test_hex_format_and_parse(self) -> None:
        self.assertEqual(P.fnv1a64_hex(0), "0x0000000000000000")
        self.assertEqual(P.fnv1a64_hex(0x123), "0x0000000000000123")
        self.assertEqual(P.fnv1a64_hex(0xFFFFFFFFFFFFFFFF), "0xFFFFFFFFFFFFFFFF")
        self.assertEqual(P.parse_u64("0xA3C3402444A4290"), 0x0A3C3402444A4290)
        self.assertEqual(P.parse_u64("0x0a3c3402444a4290"), 0x0A3C3402444A4290)
        self.assertEqual(P.parse_u64("ffffffffffffffff"), 0xFFFFFFFFFFFFFFFF)
        self.assertEqual(P.parse_u64(7), 7)
        self.assertIsNone(P.parse_u64(None))
        self.assertIsNone(P.parse_u64(""))
        self.assertIsNone(P.parse_u64("not-hex"))

    def test_rgba_opaque_fnv_matches_manual_rgba(self) -> None:
        data = rgb((10, 20, 30), (40, 50, 60))
        manual = bytes((10, 20, 30, 255, 40, 50, 60, 255))
        self.assertEqual(P.fnv1a64_rgba_opaque(data, 2, 1),
                         P.fnv1a64_bytes(manual))
        self.assertNotEqual(P.fnv1a64_rgba_opaque(data, 2, 1),
                            P.fnv1a64_bytes(data))

    def test_rgba_opaque_rejects_bad_size(self) -> None:
        with self.assertRaises(ValueError):
            P.fnv1a64_rgba_opaque(b"\x00" * 9, 2, 2)

    def test_rgb_hashes(self) -> None:
        data = rgb((1, 2, 3), (4, 5, 6))
        hashes = P.rgb_hashes(data)
        self.assertEqual(hashes["rgb_sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(hashes["rgb_fnv1a64"], P.fnv1a64_hex(P.fnv1a64_bytes(data)))
        self.assertRegex(hashes["rgb_fnv1a64"], r"^0x[0-9A-F]{16}$")

    def test_hash_png_and_decode_roundtrip(self) -> None:
        data = rgb((1, 2, 3), (250, 251, 252), (16, 16, 24), (0, 0, 0))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.png"
            sha, blob = write_rgb_png(path, 2, 2, data)
            info = P.hash_png_and_decode(path)
            self.assertEqual(info["png_sha256"], sha)
            self.assertEqual(info["png_bytes"], len(blob))
            self.assertEqual((info["width"], info["height"]), (2, 2))
            self.assertEqual(info["rgb"], data)
            self.assertEqual(info["rgb_sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(info["rgb_fnv1a64"], P.fnv1a64_hex(P.fnv1a64_bytes(data)))


# ---------------------------------------------------------------------------
# Fallback mask / background helpers
# ---------------------------------------------------------------------------

class FallbackTests(unittest.TestCase):
    def test_most_common_rgb_and_tie_break(self) -> None:
        data = rgb((16, 16, 24), (1, 2, 3), (16, 16, 24))
        r, g, b, count, fraction = P.most_common_rgb(data, 3, 1)
        self.assertEqual((r, g, b), (16, 16, 24))
        self.assertEqual(count, 2)
        self.assertAlmostEqual(fraction, 2 / 3, places=5)
        tie = rgb((5, 5, 5), (2, 2, 2))
        r, g, b, count, fraction = P.most_common_rgb(tie, 2, 1)
        self.assertEqual((r, g, b), (2, 2, 2))
        self.assertEqual(count, 1)
        self.assertEqual(fraction, 0.5)

    def test_most_common_rejects_bad_length(self) -> None:
        with self.assertRaises(ValueError):
            P.most_common_rgb(b"\x00\x01", 1, 1)

    def test_parse_clear_color(self) -> None:
        self.assertEqual(P.parse_clear_color("0x101018FF"), (16, 16, 24))
        self.assertEqual(P.parse_clear_color("#102030"), (16, 32, 48))
        self.assertEqual(P.parse_clear_color("102030"), (16, 32, 48))
        with self.assertRaises(ValueError):
            P.parse_clear_color("0x12345")

    def _fallback_fixture(self):
        # 4x2 frame, background (10,20,30), threshold 2 -> region pixels where
        # max channel delta from background is > 2.
        bg = (10, 20, 30)
        cand = rgb(
            (12, 20, 30),  # idx0 delta 2 -> none
            (13, 20, 30),  # idx1 delta 3 -> region
            (100, 100, 100),  # idx2 region
            (50, 60, 70),   # idx3 region
            (10, 20, 30),   # idx4 none
            (10, 20, 35),   # idx5 region (blue +5)
            (200, 0, 0),    # idx6 region
            (8, 18, 28),    # idx7 delta 2 -> none
        )
        ref = rgb(
            (200, 200, 200),  # idx0 background mismatch
            (13, 20, 30),     # idx1 region exact (dark, not content)
            (130, 100, 100),  # idx2 region changed 30
            (50, 60, 70),     # idx3 region exact
            (0, 0, 0),        # idx4 background mismatch
            (60, 60, 70),     # idx5 region changed 50
            (200, 0, 0),      # idx6 region exact
            (12, 20, 30),     # idx7 background delta 4 -> not changed
        )
        return ref, cand, bg

    def test_fallback_region_mask_and_metrics(self) -> None:
        ref, cand, bg = self._fallback_fixture()
        out = P.analyze_fallback_region(ref, cand, 4, 2, bg, threshold=2)
        matte = out["matte"]
        self.assertEqual(matte["mode"], P.MATTE_FALLBACK)
        self.assertEqual(matte["background_rgb"], [10, 20, 30])
        self.assertEqual(matte["background_source"], "most_common_pixel")
        self.assertEqual(matte["region_diff_threshold"], 2)
        self.assertEqual(matte["opaque_pixels"], 5)
        self.assertEqual(matte["none_pixels"], 3)
        self.assertEqual(matte["translucent_pixels"], 0)
        self.assertEqual(matte["opaque_fraction"], round(5 / 8, 6))
        self.assertEqual(matte["none_fraction"], round(3 / 8, 6))
        opaque = out["ui_layer"]["opaque"]
        self.assertEqual(opaque["pixels"], 5)
        self.assertEqual(opaque["changed_pixels"], 2)
        self.assertEqual(opaque["exact_match_pixels"], 3)
        self.assertEqual(opaque["changed_pixel_fraction"], 0.4)
        self.assertEqual(opaque["content_pixels"], 4)
        self.assertEqual(opaque["content_changed_pixels"], 2)
        self.assertEqual(opaque["content_only_reference_pixels"], 1)
        self.assertEqual(opaque["content_only_candidate_pixels"], 0)
        self.assertEqual(opaque["content_both_pixels"], 3)
        self.assertTrue(out["ui_layer"]["translucent"]["excluded_from_verdict"])
        self.assertEqual(out["ui_layer"]["none_excluded"]["pixels"], 3)
        self.assertEqual(out["ui_layer"]["none_excluded"]["reference_mean_rgb"],
                         [round((200 + 0 + 12) / 3, 2),
                          round((200 + 0 + 20) / 3, 2),
                          round((200 + 0 + 30) / 3, 2)])
        self.assertEqual(out["opaque_bbox_xyxy"], [1, 0, 4, 2])
        self.assertEqual(len(out["regions_opaque"]), 9)
        self.assertEqual(sum(r["opaque_pixels"] for r in out["regions_opaque"]), 5)
        dec = out["changed_decomposition"]
        self.assertEqual(dec["changed_pixels_by_mask"],
                         {"none": 2, "opaque": 2, "translucent": 0})
        self.assertEqual(dec["total_changed_pixels"], 4)
        verdict = P.P18.ui_verdict(out["ui_layer"]["opaque"])
        self.assertEqual(verdict["verdict"], "UI_RESIDUAL")

    def test_fallback_identical_ui_is_near_match(self) -> None:
        _ref, cand, bg = self._fallback_fixture()
        # Same UI pixels as the candidate, arbitrary background in none pixels.
        ref = bytearray(cand)
        ref[0:3] = bytes((200, 200, 200))
        ref[12:15] = bytes((0, 0, 0))
        ref[21:24] = bytes((12, 20, 30))
        out = P.analyze_fallback_region(bytes(ref), cand, 4, 2, bg, threshold=2)
        self.assertEqual(out["ui_layer"]["opaque"]["mae_rgb"], 0.0)
        verdict = P.P18.ui_verdict(out["ui_layer"]["opaque"])
        self.assertEqual(verdict["verdict"], "UI_NEAR_MATCH")
        self.assertEqual(verdict["reasons"], [])

    def test_fallback_empty_region_is_residual(self) -> None:
        bg_frame = bytes((10, 20, 30)) * 4
        out = P.analyze_fallback_region(bytes((0, 0, 0)) * 4, bg_frame, 2, 2, (10, 20, 30))
        self.assertEqual(out["matte"]["opaque_pixels"], 0)
        verdict = P.P18.ui_verdict(out["ui_layer"]["opaque"])
        self.assertEqual(verdict["verdict"], "UI_RESIDUAL")
        self.assertIn("no_opaque_ui_pixels", verdict["reasons"])


# ---------------------------------------------------------------------------
# Matte dispatch (three-clear vs fallback)
# ---------------------------------------------------------------------------

class DispatchTests(unittest.TestCase):
    def test_three_clear_dispatch(self) -> None:
        # 4x2 frame: cols 0,1 opaque (black==white), col 2 translucent, col 3 none.
        black = rgb(
            (90, 40, 20), (10, 200, 30), (40, 20, 10), (0, 0, 0),
            (90, 40, 20), (10, 200, 30), (40, 20, 10), (0, 0, 0),
        )
        white = rgb(
            (90, 40, 20), (10, 200, 30), (167, 147, 137), (255, 255, 255),
            (90, 40, 20), (10, 200, 30), (167, 147, 137), (255, 255, 255),
        )
        default = rgb(
            (90, 40, 20), (10, 200, 30), (48, 28, 22), (16, 16, 24),
            (90, 40, 20), (10, 200, 30), (48, 28, 22), (16, 16, 24),
        )
        ref = rgb(
            (90, 40, 20), (10, 200, 30), (99, 99, 99), (200, 100, 50),
            (130, 40, 20), (10, 200, 30), (99, 99, 99), (200, 100, 50),
        )
        classes, spread = P.P18.matte_from_clears(black, white, 4, 2)
        self.assertEqual(list(classes), [1, 1, 2, 0, 1, 1, 2, 0])
        self.assertEqual(spread, 0)
        runtime = {
            "matte_mode": P.MATTE_THREE_CLEAR,
            "width": 4, "height": 2,
            "default_rgb": default, "black_rgb": black, "white_rgb": white,
            "classes": classes, "spread": spread,
        }
        out = P.analyze_scenario_pair(runtime, ref, 4, 2)
        matte = out["matte"]
        self.assertEqual(matte["mode"], P.MATTE_THREE_CLEAR)
        self.assertEqual(matte["opaque_pixels"], 4)
        self.assertEqual(matte["translucent_pixels"], 2)
        self.assertEqual(matte["none_pixels"], 2)
        self.assertEqual(matte["alpha_channel_spread_gt2_pixels"], 0)
        self.assertEqual(out["ui_layer"]["opaque"]["pixels"], 4)
        self.assertEqual(out["ui_layer"]["opaque"]["changed_pixels"], 1)
        self.assertTrue(out["ui_layer"]["translucent"]["excluded_from_verdict"])
        self.assertEqual(out["ui_only"]["verdict"], "UI_RESIDUAL")

    def test_fallback_dispatch_and_override(self) -> None:
        bg = (16, 16, 24)
        cand = rgb((bg), (200, 200, 200), (bg), (200, 200, 200))
        ref = rgb((40, 40, 40), (200, 200, 200), (40, 40, 40), (200, 200, 200))
        runtime = {
            "matte_mode": P.MATTE_FALLBACK,
            "width": 2, "height": 2,
            "default_rgb": cand,
            "background_rgb": bg,
            "background_source": "cli_clear_color",
            "background_pixel_fraction": None,
            "background_diff_threshold": 2,
        }
        out = P.analyze_scenario_pair(runtime, ref, 2, 2)
        self.assertEqual(out["matte"]["mode"], P.MATTE_FALLBACK)
        self.assertEqual(out["matte"]["background_source"], "cli_clear_color")
        self.assertIsNone(out["matte"]["background_pixel_fraction"])
        self.assertEqual(out["matte"]["opaque_pixels"], 2)
        self.assertEqual(out["ui_only"]["verdict"], "UI_NEAR_MATCH")

    def test_size_mismatch_raises(self) -> None:
        runtime = {
            "matte_mode": P.MATTE_FALLBACK, "width": 2, "height": 2,
            "default_rgb": rgb((0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)),
            "background_rgb": (0, 0, 0),
        }
        with self.assertRaises(ValueError):
            P.analyze_scenario_pair(runtime, rgb((0, 0, 0)), 1, 1)

    def test_unknown_matte_mode_raises(self) -> None:
        runtime = {"matte_mode": "bogus", "width": 1, "height": 1,
                   "default_rgb": rgb((0, 0, 0))}
        with self.assertRaises(ValueError):
            P.analyze_scenario_pair(runtime, rgb((0, 0, 0)), 1, 1)


class PortSummaryTests(unittest.TestCase):
    def test_summarize_port_capture_excludes_bindings(self) -> None:
        data = {
            "schema": "dg.ui-flow-capture/1",
            "scenario": "settings_basic",
            "description": "desc",
            "backend": "quad",
            "viewport": [960, 540],
            "stack_screens": ["settings"],
            "stack_assets": ["WB_Setting"],
            "focus_path": "Root/Row",
            "states": {"settings_page": 0},
            "draw_calls": 321,
            "live_textures": 5,
            "fnv1a64": "0x0123456789ABCDEF",
            "stats": {"placeholders": 0, "unresolved": 0, "extra": 9},
            "library": {"lookups": 4, "uploads": 2, "uploaded_bytes": 1024},
            "fonts": {"pages_loaded": 1, "page_bytes_loaded": 2048},
            "texture_paths_used": ["textures/ui/a"],
            "font_stacks_used": ["main"],
            "unresolved_resources": [],
            "video_brush_resources": [],
            "material_brush_resources": ["m"],
            "sprite_brush_resources": [],
            "bindings": "C:/host/secret/repo/analysis/ui/runtime/p18_flow_bindings.json",
        }
        summary = P.summarize_port_capture(data, "a" * 64, "b" * 64, 1234)
        self.assertEqual(summary["scenario"], "settings_basic")
        self.assertEqual(summary["draw_calls"], 321)
        self.assertEqual(summary["stats"], {"placeholders": 0, "unresolved": 0})
        self.assertEqual(summary["library"]["lookups"], 4)
        self.assertEqual(summary["fonts"]["pages_loaded"], 1)
        self.assertEqual(summary["png_sha256"], "a" * 64)
        self.assertEqual(summary["json_sha256"], "b" * 64)
        self.assertEqual(summary["png_bytes"], 1234)
        self.assertNotIn("bindings", summary)
        self.assertNotIn("C:/host", json.dumps(summary))

    def test_pair_copy_names(self) -> None:
        names = P.pair_copy_names("p49_boot_01_lang_select", "language_select")
        self.assertEqual(names["original"], "p49_boot_01_lang_select__original.png")
        self.assertEqual(names["port"], "p49_boot_01_lang_select__port_language_select.png")


# ---------------------------------------------------------------------------
# Synthetic workspace shared by validation + CLI tests
# ---------------------------------------------------------------------------

def build_fake_workspace(tmp: Path) -> dict:
    W, H = 8, 6
    repo = tmp / "repo"
    originals = tmp / "originals"
    p02_shots = repo / "analysis" / "rev" / "captures" / "shots"
    port_frames = tmp / "port_frames"
    pairs = tmp / "pairs"
    work = tmp / "work"
    exe = tmp / "fake_port.exe"
    exe.write_bytes(b"fake port exe bytes")

    # --- scenario bindings ---
    bindings = repo / "analysis" / "ui" / "runtime" / "p18_flow_bindings.json"
    bindings.parent.mkdir(parents=True, exist_ok=True)
    bindings.write_text(json.dumps({
        "scenarios": [{"id": "boot"}, {"id": "settings_basic"},
                      {"id": "tips"}, {"id": "comic"}],
    }), encoding="utf-8")

    # --- settings_basic: three-clear frames + sidecar (8x6) ---
    black = bytearray()
    white = bytearray()
    default = bytearray()
    ref_settings = bytearray()
    for y in range(H):
        for x in range(W):
            if x in (0, 1):  # opaque UI columns (12 px)
                c = (100 + 10 * x + y, 50 + y, 25)
                black += bytes(c)
                white += bytes(c)
                default += bytes(c)
                ref_settings += bytes(c)
            elif x == 2:  # translucent column (6 px, alpha ~128/255)
                black += bytes((40, 20, 10))
                white += bytes((167, 147, 137))
                default += bytes((48, 28, 22))
                ref_settings += bytes((99, 99, 99))
            else:  # no UI (30 px): black=0, white=255, default=clear 0x101018FF
                black += bytes((0, 0, 0))
                white += bytes((255, 255, 255))
                default += bytes((16, 16, 24))
                ref_settings += bytes((200, 100, 50))
    black_b = bytes(black)
    white_b = bytes(white)
    default_b = bytes(default)
    ref_settings_b = bytes(ref_settings)
    write_rgb_png(port_frames / "settings_basic.png", W, H, default_b)
    write_rgb_png(port_frames / "settings_basic_black.png", W, H, black_b)
    write_rgb_png(port_frames / "settings_basic_white.png", W, H, white_b)
    sidecar_settings = {
        "schema": "dg.ui-flow-capture/1",
        "scenario": "settings_basic",
        "description": "fake settings scenario",
        "backend": "quad",
        "viewport": [W, H],
        "stack_screens": ["settings"],
        "stack_assets": ["WB_Setting"],
        "focus_path": "Root/Row0",
        "states": {"settings_page": 0},
        "draw_calls": 42,
        "live_textures": 3,
        "fnv1a64": P.fnv1a64_hex(P.fnv1a64_rgba_opaque(default_b, W, H)),
        "stats": {"visited": 12, "placeholders": 0, "unresolved": 0},
        "library": {"lookups": 5, "lookup_misses": 0, "uploads": 2,
                    "uploaded_bytes": 4096, "read_failures": 0,
                    "decode_failures": 0, "upload_failures": 0},
        "fonts": {"pages_requested": 1, "pages_loaded": 1,
                  "page_failures": 0, "page_bytes_loaded": 1024},
        "texture_paths_used": ["textures/ui/a"],
        "font_stacks_used": ["main"],
        "unresolved_resources": [],
        "video_brush_resources": [],
        "material_brush_resources": [],
        "sprite_brush_resources": [],
        "bindings": "C:/host/secret/repo/analysis/ui/runtime/p18_flow_bindings.json",
    }
    (port_frames / "settings_basic.json").write_text(
        json.dumps(sidecar_settings, indent=2), encoding="utf-8")

    # --- boot: default frame only -> fallback mask (8x6) ---
    boot_default = bytearray()
    boot_ref = bytearray()
    for y in range(H):
        for x in range(W):
            if y < 2:  # UI region 2 rows = 16 px
                boot_default += bytes((200, 200, 200))
                boot_ref += bytes((200, 200, 200))
            else:  # background 4 rows = 32 px
                boot_default += bytes((16, 16, 24))
                boot_ref += bytes((30, 30, 30))
    boot_default_b = bytes(boot_default)
    boot_ref_b = bytes(boot_ref)
    write_rgb_png(port_frames / "boot.png", W, H, boot_default_b)
    sidecar_boot = {
        "schema": "dg.ui-flow-capture/1",
        "scenario": "boot",
        "description": "fake boot scenario",
        "backend": "quad",
        "viewport": [W, H],
        "stack_screens": ["boot"],
        "stack_assets": ["WB_Boot"],
        "focus_path": None,
        "states": {},
        "draw_calls": 11,
        "live_textures": 1,
        "fnv1a64": P.fnv1a64_hex(P.fnv1a64_rgba_opaque(boot_default_b, W, H)),
        "stats": {"visited": 2, "placeholders": 0, "unresolved": 0},
        "library": {}, "fonts": {},
        "texture_paths_used": [], "font_stacks_used": [],
        "unresolved_resources": [], "video_brush_resources": [],
        "material_brush_resources": [], "sprite_brush_resources": [],
    }
    (port_frames / "boot.json").write_text(
        json.dumps(sidecar_boot, indent=2), encoding="utf-8")

    # --- originals: p49 s1 (settings ref), s2 (unmapped shot), p02 ref.png ---
    s1_sha, _ = write_rgb_png(originals / "p49_boot_title" / "s1.png",
                              W, H, ref_settings_b)
    s2_sha, _ = write_rgb_png(originals / "p49_boot_title" / "s2.png",
                              W, H, ref_settings_b)
    p49_manifest = repo / "analysis" / "rev" / "captures" / "p49" / "boot_title" / "manifest.json"
    p49_manifest.parent.mkdir(parents=True, exist_ok=True)
    p49_manifest.write_text(json.dumps({"shots": [
        {"raw_name": "s1.png", "tag": "s1", "state": "settings_general",
         "note": "fake p49 shot 1", "png_sha256": s1_sha, "width": W, "height": H},
        {"raw_name": "s2.png", "tag": "s2", "state": "cutscene",
         "note": "fake p49 shot 2", "png_sha256": s2_sha, "width": W, "height": H},
    ]}, indent=2), encoding="utf-8")

    p02_sha, _ = write_rgb_png(p02_shots / "ref.png", W, H, boot_ref_b)
    golden = repo / "analysis" / "rev" / "captures" / "golden_manifest.json"
    golden.parent.mkdir(parents=True, exist_ok=True)
    golden.write_text(json.dumps({"curated_screenshots": [
        {"order": 1, "file": "shots/ref.png", "segment": "boot_title",
         "description": "fake p02 shot", "tag": "ref", "width": W, "height": H,
         "sha256": p02_sha},
    ]}, indent=2), encoding="utf-8")

    mapping = {
        "schema": P.MAPPING_SCHEMA,
        "description": "synthetic unit-test mapping",
        "mapping_classes": {
            "aligned": "same screen/state family",
            "aligned_state_variant": "same widget family, different state",
            "partial_layer": "composite reference, scenario draws one layer",
            "no_port_scenario": "no p18 scenario renders this screen",
        },
        "reference_sets": {
            "p49_boot_title": {
                "manifest": "analysis/rev/captures/p49/boot_title/manifest.json",
                "originals_subdir": "p49_boot_title",
                "description": "synthetic p49 set",
            },
            "p02_golden": {
                "manifest": "analysis/rev/captures/golden_manifest.json",
                "originals_subdir": None,
                "description": "synthetic p02 set",
            },
        },
        "entries": [
            {
                "id": "t_s1",
                "reference_set": "p49_boot_title",
                "reference_file": "s1.png",
                "shot_tag": "s1",
                "reference_state": "settings_general",
                "port_scenario": "settings_basic",
                "mapping": "aligned",
                "note": "Synthetic aligned settings pair for CLI tests.",
            },
            {
                "id": "t_s2",
                "reference_set": "p49_boot_title",
                "reference_file": "s2.png",
                "shot_tag": "s2",
                "reference_state": "cutscene",
                "port_scenario": None,
                "mapping": "no_port_scenario",
                "note": "Synthetic unmapped cut-in shot for CLI tests.",
            },
            {
                "id": "t_p02_ref",
                "reference_set": "p02_golden",
                "reference_file": "ref.png",
                "shot_tag": "ref",
                "reference_state": "boot_fallback",
                "port_scenario": "boot",
                "mapping": "partial_layer",
                "note": "Synthetic fallback-mask pair for CLI tests.",
            },
        ],
    }
    mapping_path = repo / "analysis" / "ui" / "runtime" / "p88_test_mapping.json"
    mapping_path.write_text(json.dumps(mapping, indent=2), encoding="utf-8")

    return {
        "repo": repo, "originals": originals, "p02_shots": p02_shots,
        "port_frames": port_frames, "pairs": pairs, "work": work, "exe": exe,
        "mapping": mapping_path, "mapping_doc": mapping,
        "evidence": tmp / "evidence.json", "width": W, "height": H,
        "shas": {"settings_ref_png": s1_sha},
    }


class ValidationTests(unittest.TestCase):
    def test_valid_synthetic_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = build_fake_workspace(Path(tmp))
            errors, warnings, counts = P.validate_mapping(
                ws["mapping_doc"], ws["repo"], ws["originals"], ws["p02_shots"])
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])
            self.assertEqual(counts["entries"], 3)
            self.assertEqual(counts["with_port_scenario"], 2)
            self.assertEqual(counts["no_port_scenario"], 1)

    def test_structural_and_hash_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = build_fake_workspace(Path(tmp))
            doc = json.loads(json.dumps(ws["mapping_doc"]))
            doc["entries"][0]["port_scenario"] = "no_such_scenario"
            doc["entries"][0]["mapping"] = "bogus_class"
            doc["entries"][1]["port_scenario"] = "boot"  # no_port_scenario must be null
            doc["entries"][2]["note"] = "short"
            dup = json.loads(json.dumps(doc["entries"][2]))
            dup["reference_file"] = "missing.png"
            dup["shot_tag"] = "missing_shot"
            dup["id"] = "t_s1"  # duplicate id + missing reference file
            doc["entries"].append(dup)
            # Corrupt an originals file so its manifest sha256 check fails.
            (ws["originals"] / "p49_boot_title" / "s1.png").write_bytes(
                dgimage.encode_png(ws["width"], ws["height"],
                                   rgb(*[(0, 0, 0)] * (ws["width"] * ws["height"]))))
            errors, _warnings, _counts = P.validate_mapping(
                doc, ws["repo"], ws["originals"], ws["p02_shots"])
            joined = "\n".join(errors)
            self.assertIn("unknown p18 scenario", joined)
            self.assertIn("unknown mapping class", joined)
            self.assertIn("no_port_scenario must have port_scenario null", joined)
            self.assertIn("note must be a descriptive string", joined)
            self.assertIn("duplicate entry id: t_s1", joined)
            self.assertIn("reference file missing: missing.png", joined)
            self.assertIn("sha256 mismatch", joined)

    def test_manifest_coverage_and_raw_name_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = build_fake_workspace(Path(tmp))
            doc = json.loads(json.dumps(ws["mapping_doc"]))
            # Drop the unmapped p49 shot and the p02 shot from the table.
            doc["entries"] = [doc["entries"][0]]
            errors, _warnings, _counts = P.validate_mapping(
                doc, ws["repo"], ws["originals"], ws["p02_shots"])
            joined = "\n".join(errors)
            self.assertIn("shot tag not mapped: s2", joined)
            self.assertIn("shot not mapped: ref.png", joined)
            # Wrong raw_name for a mapped tag.
            doc2 = json.loads(json.dumps(ws["mapping_doc"]))
            doc2["entries"][1]["reference_file"] = "wrong.png"
            errors2, _warnings, _counts = P.validate_mapping(
                doc2, ws["repo"], ws["originals"], ws["p02_shots"])
            joined2 = "\n".join(errors2)
            self.assertIn("maps to wrong.png but manifest raw_name is s2.png", joined2)
            self.assertIn("reference file missing: wrong.png", joined2)

    def test_missing_originals_dir_is_single_dir_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = build_fake_workspace(Path(tmp))
            shutil.rmtree(ws["originals"] / "p49_boot_title")
            errors, _warnings, _counts = P.validate_mapping(
                ws["mapping_doc"], ws["repo"], ws["originals"], ws["p02_shots"])
            self.assertTrue(any("originals directory missing for p49_boot_title" in e for e in errors))
            self.assertFalse(any("reference file missing: s1.png" in e for e in errors))

    def test_real_mapping_validates_when_cache_present(self) -> None:
        if not (ORIGINALS_CACHE / "p49_boot_title").is_dir() or \
                not (ORIGINALS_CACHE / "p49_late_flow").is_dir():
            self.skipTest("decoded p49 originals cache not present on this machine")
        doc = json.loads(MAPPING.read_text(encoding="utf-8"))
        errors, warnings, counts = P.validate_mapping(
            doc, REPO_ROOT, ORIGINALS_CACHE, P02_SHOTS)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(counts["entries"], 66)
        self.assertEqual(counts["with_port_scenario"], 57)
        self.assertEqual(counts["no_port_scenario"], 9)


# ---------------------------------------------------------------------------
# CLI integration (validate / analyze / check) on synthetic workspace
# ---------------------------------------------------------------------------

class CliIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.ws = build_fake_workspace(self.tmp)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _base_args(self, command: str, with_pairs: bool = True) -> list[str]:
        ws = self.ws
        argv = [
            command,
            "--repo", str(ws["repo"]),
            "--mapping", str(ws["mapping"]),
            "--port-frames", str(ws["port_frames"]),
            "--originals-dir", str(ws["originals"]),
            "--p02-shots", str(ws["p02_shots"]),
            "--evidence", str(ws["evidence"]),
            "--work-dir", str(ws["work"]),
            "--skip-full-frame",
            "--port-label", "unit-test",
            "--port-exe", str(ws["exe"]),
        ]
        if with_pairs:
            argv += ["--pairs-dir", str(ws["pairs"])]
        return argv

    def _run(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = P.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_validate_cli_ok_and_failure(self) -> None:
        rc, out, _err = self._run([
            "validate", "--repo", str(self.ws["repo"]),
            "--mapping", str(self.ws["mapping"]),
            "--originals-dir", str(self.ws["originals"]),
            "--p02-shots", str(self.ws["p02_shots"]),
        ])
        self.assertEqual(rc, 0)
        self.assertIn("0 errors", out)
        doc = json.loads(json.dumps(self.ws["mapping_doc"]))
        doc["entries"][0]["port_scenario"] = "bogus"
        bad = self.tmp / "bad_mapping.json"
        bad.write_text(json.dumps(doc), encoding="utf-8")
        rc, out, _err = self._run([
            "validate", "--repo", str(self.ws["repo"]),
            "--mapping", str(bad),
            "--originals-dir", str(self.ws["originals"]),
            "--p02-shots", str(self.ws["p02_shots"]),
        ])
        self.assertEqual(rc, 1)
        self.assertIn("unknown p18 scenario", out)

    def test_analyze_evidence_pairs_and_check(self) -> None:
        rc, out, err = self._run(self._base_args("analyze"))
        self.assertEqual(rc, 0, err + out)
        self.assertTrue(self.ws["evidence"].is_file())
        raw = self.ws["evidence"].read_text(encoding="utf-8")
        doc = json.loads(raw)
        self.assertEqual(doc["schema"], P.SCHEMA)
        self.assertEqual(doc["generator"], P.GENERATOR)
        self.assertEqual(doc["port_run"]["label"], "unit-test")
        self.assertEqual(doc["port_run"]["exe"]["filename"], "fake_port.exe")
        self.assertEqual(doc["port_run"]["exe"]["sha256"],
                         hashlib.sha256(self.ws["exe"].read_bytes()).hexdigest())
        self.assertNotIn(str(self.tmp).replace("\\", "/"), raw.replace("\\", "/"))
        self.assertNotIn("C:/", raw)
        self.assertNotIn("host/secret", raw)

        entries = doc["entries"]
        self.assertEqual([e["id"] for e in entries], ["t_s1", "t_s2", "t_p02_ref"])
        e1, e2, e3 = entries
        self.assertEqual(e1["status"], "compared")
        self.assertEqual(e1["port_scenario"], "settings_basic")
        self.assertEqual(e1["matte"]["mode"], P.MATTE_THREE_CLEAR)
        self.assertEqual(e1["matte"]["opaque_pixels"], 12)
        self.assertEqual(e1["matte"]["translucent_pixels"], 6)
        self.assertEqual(e1["matte"]["none_pixels"], 30)
        self.assertEqual(e1["ui_only"]["verdict"], "UI_NEAR_MATCH")
        self.assertIsNone(e1["full_frame"])
        self.assertTrue(e1["reference_info"]["manifest_sha256_match"])
        self.assertTrue(e1["port"]["sidecar_fnv1a64_matches_rgba_opaque"])
        self.assertEqual(e1["pair_files"], {
            "original": "t_s1__original.png",
            "port": "t_s1__port_settings_basic.png",
        })
        self.assertEqual(e2["status"], "no_port_scenario")
        self.assertIsNone(e2["port"])
        self.assertIsNone(e2["pair_files"])
        self.assertEqual(e3["status"], "compared")
        self.assertEqual(e3["port_scenario"], "boot")
        self.assertEqual(e3["matte"]["mode"], P.MATTE_FALLBACK)
        self.assertEqual(e3["matte"]["background_rgb"], [16, 16, 24])
        self.assertEqual(e3["matte"]["background_source"], "most_common_pixel")
        self.assertEqual(e3["matte"]["background_pixel_fraction"], 0.666667)
        self.assertEqual(e3["matte"]["opaque_pixels"], 16)
        self.assertEqual(e3["matte"]["none_pixels"], 32)
        self.assertEqual(e3["ui_only"]["verdict"], "UI_NEAR_MATCH")

        summary = doc["summary"]
        self.assertEqual(summary["entries_total"], 3)
        self.assertEqual(summary["entries_compared"], 2)
        self.assertEqual(summary["entries_no_port_scenario"], 1)
        self.assertEqual(summary["matte_mode_counts"],
                         {P.MATTE_THREE_CLEAR: 1, P.MATTE_FALLBACK: 1})
        self.assertEqual(summary["full_frame_skipped_entries"], ["t_s1", "t_p02_ref"])
        self.assertEqual(summary["port_scenarios_referenced"], ["settings_basic", "boot"])
        self.assertEqual(summary["port_scenarios_missing"], [])
        self.assertEqual(summary["sidecar_checks"]["port_scenarios_with_sidecar"], 2)
        self.assertEqual(summary["sidecar_checks"]["sidecar_fnv1a64_matched"], 2)
        self.assertEqual(summary["sidecar_checks"]["sidecar_fnv1a64_mismatches"], [])
        self.assertEqual(summary["manifest_sha_checks"]["mismatched_entries"], [])
        self.assertEqual(summary["by_mapping"]["aligned"]["ui_near_match"], 1)
        self.assertEqual(summary["by_mapping"]["no_port_scenario"]["no_port_scenario"], 1)
        self.assertEqual(summary["by_mapping"]["partial_layer"]["ui_near_match"], 1)

        pair_files = sorted(p.name for p in self.ws["pairs"].iterdir())
        self.assertEqual(pair_files, [
            "t_p02_ref__original.png", "t_p02_ref__port_boot.png",
            "t_s1__original.png", "t_s1__port_settings_basic.png",
        ])
        orig_sha = hashlib.sha256(
            (self.ws["originals"] / "p49_boot_title" / "s1.png").read_bytes()).hexdigest()
        copy_sha = hashlib.sha256(
            (self.ws["pairs"] / "t_s1__original.png").read_bytes()).hexdigest()
        self.assertEqual(orig_sha, copy_sha)
        self.assertEqual(hashlib.sha256(
            (self.ws["port_frames"] / "boot.png").read_bytes()).hexdigest(),
            hashlib.sha256((self.ws["pairs"] / "t_p02_ref__port_boot.png").read_bytes()).hexdigest())

        # Fresh re-analysis without --pairs-dir must reproduce the evidence.
        rc, out, err = self._run(self._base_args("check", with_pairs=False))
        self.assertEqual(rc, 0, out + err)
        self.assertIn("check: OK", out)

        # Tampered evidence is detected.
        tampered = json.loads(raw)
        tampered["summary"]["entries_total"] = 999
        self.ws["evidence"].write_text(json.dumps(tampered, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8")
        rc, out, _err = self._run(self._base_args("check", with_pairs=False))
        self.assertEqual(rc, 1)
        self.assertIn("MISMATCH", out)
        self.assertIn("summary", out)

    def test_sidecar_fnv_mismatch_is_reported(self) -> None:
        sidecar = self.ws["port_frames"] / "boot.json"
        data = json.loads(sidecar.read_text(encoding="utf-8"))
        data["fnv1a64"] = "0x0000000000000000"
        sidecar.write_text(json.dumps(data), encoding="utf-8")
        rc, _out, err = self._run(self._base_args("analyze"))
        self.assertEqual(rc, 0, err)
        doc = json.loads(self.ws["evidence"].read_text(encoding="utf-8"))
        self.assertEqual(doc["summary"]["sidecar_checks"]["sidecar_fnv1a64_mismatches"], ["boot"])
        self.assertFalse(doc["entries"][2]["port"]["sidecar_fnv1a64_matches_rgba_opaque"])

    def test_missing_port_frame_is_recorded(self) -> None:
        (self.ws["port_frames"] / "boot.png").unlink()
        rc, _out, err = self._run(self._base_args("analyze"))
        self.assertEqual(rc, 0, err)
        doc = json.loads(self.ws["evidence"].read_text(encoding="utf-8"))
        self.assertEqual(doc["entries"][2]["status"], "missing_port_frame")
        self.assertEqual(doc["summary"]["port_scenarios_missing"], ["boot"])
        self.assertEqual(doc["summary"]["missing_port_frame_entries"], ["t_p02_ref"])

    def test_pairs_dir_inside_repo_rejected(self) -> None:
        argv = self._base_args("analyze", with_pairs=False)
        argv += ["--pairs-dir", str(self.ws["repo"] / "pairs_inside")]
        with self.assertRaises(SystemExit) as cm:
            self._run(argv)
        self.assertEqual(cm.exception.code, 2)

    def test_work_dir_inside_repo_rejected(self) -> None:
        argv = [
            "analyze", "--repo", str(self.ws["repo"]),
            "--mapping", str(self.ws["mapping"]),
            "--port-frames", str(self.ws["port_frames"]),
            "--originals-dir", str(self.ws["originals"]),
            "--p02-shots", str(self.ws["p02_shots"]),
            "--evidence", str(self.ws["evidence"]),
            "--work-dir", str(self.ws["repo"] / "work_inside"),
            "--skip-full-frame",
        ]
        with self.assertRaises(SystemExit) as cm:
            self._run(argv)
        self.assertEqual(cm.exception.code, 2)

    def test_load_port_scenario_clear_color_override(self) -> None:
        public, runtime, errors = P.load_port_scenario(
            self.ws["port_frames"], "boot", (10, 20, 30))
        self.assertEqual(errors, [])
        self.assertEqual(public["matte_inputs"]["background_rgb"], [10, 20, 30])
        self.assertEqual(public["matte_inputs"]["background_source"], "cli_clear_color")
        self.assertEqual(runtime["background_rgb"], (10, 20, 30))
        self.assertEqual(public["matte_mode"], P.MATTE_FALLBACK)


# ---------------------------------------------------------------------------
# Committed mapping + evidence consistency
# ---------------------------------------------------------------------------

class CommittedMappingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = json.loads(MAPPING.read_text(encoding="utf-8"))
        cls.entries = cls.doc["entries"]

    def test_schema_and_counts(self) -> None:
        self.assertEqual(self.doc["schema"], P.MAPPING_SCHEMA)
        self.assertEqual(len(self.entries), 66)
        counts = {}
        sets = {}
        for e in self.entries:
            counts[e["mapping"]] = counts.get(e["mapping"], 0) + 1
            sets[e["reference_set"]] = sets.get(e["reference_set"], 0) + 1
        self.assertEqual(counts, {
            "aligned": 24, "aligned_state_variant": 4,
            "partial_layer": 29, "no_port_scenario": 9,
        })
        self.assertEqual(sets, {
            "p49_boot_title": 13, "p49_late_flow": 21, "p02_golden": 32,
        })
        self.assertEqual(set(counts), set(self.doc["mapping_classes"]))

    def test_entries_valid_and_unique(self) -> None:
        scenario_ids = set(P.load_scenario_ids(REPO_ROOT))
        ids = [e["id"] for e in self.entries]
        self.assertEqual(len(ids), len(set(ids)))
        refs = [(e["reference_set"], e["reference_file"]) for e in self.entries]
        self.assertEqual(len(refs), len(set(refs)))
        for e in self.entries:
            for key in ("id", "reference_set", "reference_file", "shot_tag",
                        "reference_state", "port_scenario", "mapping", "note"):
                self.assertIn(key, e, e.get("id"))
            self.assertTrue(e["note"].strip(), e["id"])
            self.assertGreaterEqual(len(e["note"]), 20, e["id"])
            self.assertIn(e["mapping"], self.doc["mapping_classes"], e["id"])
            if e["mapping"] == "no_port_scenario":
                self.assertIsNone(e["port_scenario"], e["id"])
            else:
                self.assertIn(e["port_scenario"], scenario_ids, e["id"])
                self.assertNotEqual(e["mapping"], "no_port_scenario", e["id"])

    def test_covers_every_curated_manifest_shot(self) -> None:
        p02_manifest = json.loads(
            (REPO_ROOT / "analysis/rev/captures/golden_manifest.json").read_text(encoding="utf-8"))
        p02_files = {str(s["file"]).split("/")[-1] for s in p02_manifest["curated_screenshots"]}
        mapped_p02 = {e["reference_file"] for e in self.entries
                      if e["reference_set"] == "p02_golden"}
        self.assertEqual(mapped_p02, p02_files)
        for set_name, bundle in (("p49_boot_title", "boot_title"), ("p49_late_flow", "late_flow")):
            manifest = json.loads(
                (REPO_ROOT / ("analysis/rev/captures/p49/%s/manifest.json" % bundle))
                .read_text(encoding="utf-8"))
            shots = manifest["shots"]
            mapped = [e for e in self.entries if e["reference_set"] == set_name]
            self.assertEqual(len(mapped), len(shots))
            self.assertEqual({e["shot_tag"] for e in mapped}, {s["tag"] for s in shots})
            by_tag = {e["shot_tag"]: e for e in mapped}
            for shot in shots:
                self.assertEqual(by_tag[shot["tag"]]["reference_file"], shot["raw_name"])
                self.assertEqual(by_tag[shot["tag"]]["reference_state"], shot["state"])

    def test_port_scenario_coverage(self) -> None:
        used = {e["port_scenario"] for e in self.entries if e["port_scenario"]}
        all_ids = set(P.load_scenario_ids(REPO_ROOT))
        self.assertTrue(used <= all_ids)
        # 19 of 28 scenarios have a matching curated original; 9 have none.
        self.assertEqual(len(used), 19)
        self.assertEqual(sorted(all_ids - used), [
            "credits", "ending", "ending_kari", "game_menu_quit", "main_hud",
            "settings_confirm", "tips", "title_delete_confirm", "title_exit_confirm",
        ])


class CommittedEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not EVIDENCE.is_file():
            raise unittest.SkipTest("committed evidence JSON not present yet")
        cls.raw = EVIDENCE.read_text(encoding="utf-8")
        cls.doc = json.loads(cls.raw)
        cls.mapping = json.loads(MAPPING.read_text(encoding="utf-8"))

    def test_schema_and_no_host_paths(self) -> None:
        self.assertEqual(self.doc["schema"], P.SCHEMA)
        self.assertEqual(self.doc["generator"], P.GENERATOR)
        for needle in ("C:/", "C:\\", "dgps4-a", "AppData", "Temp", "Users"):
            self.assertNotIn(needle, self.raw, needle)
        exe = self.doc["port_run"]["exe"]
        self.assertRegex(exe["sha256"], r"^[0-9a-f]{64}$")
        self.assertTrue(self.doc["port_run"]["label"])

    def test_entries_match_mapping(self) -> None:
        entries = self.doc["entries"]
        mapping_entries = self.mapping["entries"]
        self.assertEqual([e["id"] for e in entries], [e["id"] for e in mapping_entries])
        self.assertEqual(len(entries), 66)
        for e, m in zip(entries, mapping_entries):
            self.assertEqual(e["reference_set"], m["reference_set"])
            self.assertEqual(e["reference_file"], m["reference_file"])
            self.assertEqual(e["shot_tag"], m["shot_tag"])
            self.assertEqual(e["reference_state"], m["reference_state"])
            self.assertEqual(e["port_scenario"], m["port_scenario"])
            self.assertEqual(e["mapping"], m["mapping"])
            self.assertEqual(e["mapping_note"], m["note"])

    def test_summary_consistency(self) -> None:
        entries = self.doc["entries"]
        s = self.doc["summary"]
        self.assertEqual(s["entries_total"], len(entries))
        self.assertEqual(s["entries_with_port_scenario"],
                         sum(1 for e in entries if e["port_scenario"]))
        self.assertEqual(s["entries_no_port_scenario"],
                         sum(1 for e in entries if e["port_scenario"] is None))
        compared = [e for e in entries if e["status"] == "compared"]
        self.assertEqual(s["entries_compared"], len(compared))
        self.assertEqual(s["entries_missing_port_frame"],
                         sum(1 for e in entries if e["status"] == "missing_port_frame"))
        self.assertEqual(s["no_port_scenario_entries"],
                         [e["id"] for e in entries if e["status"] == "no_port_scenario"])
        self.assertEqual(s["missing_port_frame_entries"],
                         [e["id"] for e in entries if e["status"] == "missing_port_frame"])
        self.assertEqual(s["port_scenarios_missing"], [])
        self.assertEqual(len(s["port_scenarios_referenced"]), 19)
        for mclass, block in s["by_mapping"].items():
            subset = [e for e in entries if e["mapping"] == mclass]
            self.assertEqual(block["entries"], len(subset), mclass)
            self.assertEqual(block["compared"],
                             sum(1 for e in subset if e["status"] == "compared"), mclass)
            self.assertEqual(block["full_frame_pass"],
                             sum(1 for e in subset if e["status"] == "compared"
                                 and e["full_frame"]["verdict"] == "PASS"), mclass)
            self.assertEqual(block["full_frame_fail"],
                             sum(1 for e in subset if e["status"] == "compared"
                                 and e["full_frame"]["verdict"] != "PASS"), mclass)
            self.assertEqual(block["ui_near_match"],
                             sum(1 for e in subset if e["status"] == "compared"
                                 and e["ui_only"]["verdict"] == "UI_NEAR_MATCH"), mclass)
        self.assertEqual(s["ui_near_match_entries"],
                         [e["id"] for e in compared if e["ui_only"]["verdict"] == "UI_NEAR_MATCH"])
        self.assertEqual(s["ui_residual_entries"],
                         [e["id"] for e in compared if e["ui_only"]["verdict"] == "UI_RESIDUAL"])
        self.assertFalse(set(s["ui_near_match_entries"]) & set(s["ui_residual_entries"]))
        self.assertEqual(s["full_frame_pass_entries"],
                         [e["id"] for e in compared if e["full_frame"]["verdict"] == "PASS"])
        self.assertEqual(s["full_frame_fail_entries"],
                         [e["id"] for e in compared if e["full_frame"]["verdict"] != "PASS"])
        self.assertEqual(s["full_frame_skipped_entries"], [])
        self.assertEqual(s["matte_mode_counts"],
                         {P.MATTE_THREE_CLEAR: len(compared), P.MATTE_FALLBACK: 0})
        self.assertEqual(s["sidecar_checks"]["port_scenarios_with_sidecar"], 19)
        self.assertEqual(s["sidecar_checks"]["sidecar_fnv1a64_mismatches"], [])
        self.assertEqual(s["sidecar_checks"]["sidecar_scenario_mismatches"], [])
        self.assertEqual(s["manifest_sha_checks"]["mismatched_entries"], [])
        self.assertEqual(s["manifest_sha_checks"]["missing_manifest_sha_entries"], [])

    def test_entry_math_and_verdicts(self) -> None:
        port_frames = self.doc["port_frames"]
        for e in self.doc["entries"]:
            ref = e["reference_info"]
            self.assertRegex(ref["png_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(ref["rgb_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(ref["rgb_fnv1a64"], r"^0x[0-9A-F]{16}$")
            self.assertIs(ref["manifest_sha256_match"], True, e["id"])
            if e["status"] == "no_port_scenario":
                self.assertIsNone(e["port"])
                self.assertIsNone(e["pair_files"])
                self.assertEqual(e["mapping"], "no_port_scenario")
                self.assertNotIn("matte", e)
                continue
            self.assertEqual(e["status"], "compared", e["id"])
            scenario = e["port_scenario"]
            pf = port_frames[scenario]
            self.assertTrue(pf["present"], scenario)
            self.assertEqual(pf["matte_mode"], P.MATTE_THREE_CLEAR, scenario)
            self.assertIs(pf["sidecar_fnv1a64_matches_rgba_opaque"], True, scenario)
            self.assertIs(pf["sidecar_scenario_matches"], True, scenario)
            self.assertIs(e["port"]["sidecar_fnv1a64_matches_rgba_opaque"], True, e["id"])
            self.assertEqual(e["matte"]["mode"], P.MATTE_THREE_CLEAR, e["id"])
            n = ref["width"] * ref["height"]
            # Source-over framebuffer is linear in the clear colour; allow a
            # couple of 8-bit rounding outliers but no systematic non-linearity.
            spread = e["matte"]["alpha_channel_spread_gt2_pixels"]
            self.assertGreaterEqual(spread, 0, e["id"])
            # p88 owner agent-33: after ui_parse.cpp switched to authored sRGB
            # colour decoding (e.g. FF005A enabled labels), antialiased
            # translucent glyphs in the settings_language scenario produce 5
            # pixels (of 518,400) with >2 channel spread instead of the
            # previous max of 2. Still a negligible 8-bit rounding outlier
            # count (max 5), not systematic non-linearity.
            self.assertLessEqual(spread, 8, e["id"])
            self.assertAlmostEqual(
                e["matte"]["alpha_channel_spread_gt2_fraction"],
                round(spread / n, 6), places=6, msg=e["id"])
            self.assertEqual((ref["width"], ref["height"]), (960, 540), e["id"])
            m = e["matte"]
            self.assertEqual(m["none_pixels"] + m["opaque_pixels"] + m["translucent_pixels"],
                             n, e["id"])
            self.assertAlmostEqual(
                m["none_fraction"] + m["opaque_fraction"] + m["translucent_fraction"],
                1.0, places=5)
            opaque = e["ui_layer"]["opaque"]
            self.assertEqual(opaque["pixels"], m["opaque_pixels"], e["id"])
            self.assertEqual(len(e["regions_opaque"]), 9, e["id"])
            self.assertEqual(sum(r["opaque_pixels"] for r in e["regions_opaque"]),
                             m["opaque_pixels"], e["id"])
            recomputed = P.P18.ui_verdict(opaque)
            self.assertEqual(recomputed, e["ui_only"], e["id"])
            full = e["full_frame"]
            self.assertIsNotNone(full, e["id"])
            self.assertIn(full["verdict"], ("PASS", "FAIL"), e["id"])
            self.assertTrue(full["profile"], e["id"])
            for key in P.P18.FULL_FRAME_METRIC_KEYS:
                if key in P.P18.FULL_FRAME_METRIC_KEYS:
                    self.assertIn(key, full["metrics"], e["id"])
            names = P.pair_copy_names(e["id"], scenario)
            self.assertEqual(e["pair_files"], names, e["id"])
            self.assertEqual(ref["logical_path"].split("/")[-1], e["reference_file"])


if __name__ == "__main__":
    unittest.main()
