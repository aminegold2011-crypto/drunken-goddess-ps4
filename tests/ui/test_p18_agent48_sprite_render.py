#!/usr/bin/env python3
"""Tests for task p18/agent-48 real PaperSprite brush rendering evidence.

Run from the repository root::

    python tests/ui/test_p18_agent48_sprite_render.py -v

The pure tests need no game assets: they exercise the `_Sprite` stripping rule,
the committed index/asset-map cross-check, the evidence JSON invariants and the
PNG diff helper on synthetic PNGs.  The full `check` subcommand is also run
when a built `dg_ui_real_demo` binary and the converted bundle/font atlas are
present on the machine, and skipped otherwise.
"""
from __future__ import annotations

import io
import json
import struct
import sys
import tempfile
import unittest
import zlib
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools" / "ui"))

import p18_agent48_sprite_render as S  # noqa: E402

EVIDENCE = REPO_ROOT / S.EVIDENCE_REL


def make_png(width: int, height: int, rgba_rows: list[bytes]) -> bytes:
    """Encodes an 8-bit RGBA non-interlaced PNG with filter type 0 rows."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw = b"".join(b"\x00" + row for row in rgba_rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


class SpriteRuleTests(unittest.TestCase):
    def test_strip_sprite_suffix(self) -> None:
        self.assertEqual(S.sprite_texture_key("T_GLASS_A_TYPEA_LOOP_0001_Sprite"),
                         "t_glass_a_typea_loop_0001")
        self.assertEqual(S.sprite_texture_key("T_X_Sprite"), "t_x")
        self.assertEqual(S.sprite_texture_key("t_x_sprite"), "t_x")
        self.assertEqual(S.sprite_texture_key("T_X_sprite"), "t_x")

    def test_non_sprite_names_do_not_resolve(self) -> None:
        for name in ("T_GLASS_A_TYPEA_LOOP_0001", "_Sprite", "T_Sprites",
                     "T_X_Sprite_Extra", "", "   "):
            self.assertIsNone(S.sprite_texture_key(name), name)

    def test_link_matches_committed_index_and_asset_map(self) -> None:
        link = S.describe_sprite_link(REPO_ROOT)
        self.assertEqual(link["resource_class"], "PaperSprite")
        self.assertEqual(link["artifact_kind"], "paper_sprite")
        self.assertEqual(link["stripped_key"], S.SPRITE_KEY)
        self.assertEqual(link["index_entry_key"], S.SPRITE_KEY)
        self.assertEqual(link["linked_texture_name"], S.SPRITE_ASSET)
        self.assertEqual(link["linked_runtime_path"], S.GLASS_RUNTIME_PATH)
        self.assertEqual(link["linked_pack_path"], S.GLASS_PACK_PATH)
        self.assertEqual(link["linked_pack"], "textures")
        self.assertEqual(link["linked_format"], "bc3")
        self.assertEqual((link["linked_width"], link["linked_height"]), (1200, 1200))
        self.assertEqual(link["linked_stored_size"], 1440000)
        self.assertEqual(link["resolved_by"], "ui_art_to_art")
        self.assertEqual(sorted(link["layout_sites"]), sorted(S.SPRITE_SITES))
        self.assertEqual(len(link["index_sha256"]), 64)
        self.assertEqual(len(link["asset_map_sha256"]), 64)

    def test_selftest_passes(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = S.main(["selftest", "--repo", str(REPO_ROOT)])
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertIn("SELFTEST OK", buf.getvalue())


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not EVIDENCE.exists():
            raise unittest.SkipTest(f"missing evidence: {EVIDENCE}")
        cls.evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        cls.frames = {f["key"]: f for f in cls.evidence["frames"]}

    def test_schema_and_frame_keys(self) -> None:
        self.assertEqual(self.evidence["schema"], S.SCHEMA)
        self.assertEqual(sorted(self.frames), sorted(f["key"] for f in S.FRAMES))
        self.assertEqual(len(self.evidence["frames"]), len(S.FRAMES))

    def test_sprite_link_matches_index(self) -> None:
        self.assertEqual(self.evidence["sprite_link"],
                         S.describe_sprite_link(REPO_ROOT))

    def test_invariants_true(self) -> None:
        for name, value in self.evidence["invariants"].items():
            if isinstance(value, bool):
                self.assertTrue(value, name)
        self.assertEqual(self.evidence["invariants"]["frames_total"], 7)
        self.assertEqual(self.evidence["invariants"]["frames_with_sprites"], 3)
        self.assertEqual(self.evidence["invariants"]["sprite_quads_total"], 5)

    def test_every_frame_check_is_true_and_boolean(self) -> None:
        for key, frame in self.frames.items():
            self.assertTrue(frame["checks"], key)
            for name, value in frame["checks"].items():
                self.assertIs(value, True, f"{key}.{name}")
            self.assertRegex(frame["fnv1a64"], r"^0x[0-9A-F]{16}$")
            self.assertEqual(len(frame["png_sha256"]), 64)

    def test_expected_sprite_quads_and_glass_texture_usage(self) -> None:
        expected = {f["key"]: f["sprite_quads"] for f in S.FRAMES}
        for key, frame in self.frames.items():
            self.assertEqual(frame["stats"]["sprite_quads"], expected[key], key)
            self.assertEqual(frame["stats"]["sprite_brushes"], expected[key], key)
            self.assertEqual(frame["stats"]["unresolved_sprite_brushes"], 0, key)
            self.assertEqual(frame["stats"]["unresolved"], 0, key)
            self.assertEqual(frame["stats"]["placeholders"], 0, key)
            self.assertEqual(frame["glass_texture_used"], expected[key] > 0, key)
            if expected[key] > 0:
                self.assertIn(S.GLASS_RUNTIME_PATH, frame["texture_paths"], key)
            else:
                self.assertNotIn(S.GLASS_RUNTIME_PATH, frame["texture_paths"], key)

    def test_known_frame_hashes(self) -> None:
        self.assertEqual(self.frames["game_menu"]["fnv1a64"], "0x22E2400989336CE0")
        self.assertEqual(self.frames["game_over"]["fnv1a64"], "0xB5087CD0DCF0DE16")
        self.assertEqual(self.frames["game_over_gauge"]["fnv1a64"], "0xF9F13B764A97FFA0")
        self.assertEqual(self.frames["boot"]["fnv1a64"], "0x070013A00B8B5937")
        # game_menu: +1 glass sprite quad over the 18 texture-only quads.
        self.assertEqual(self.frames["game_menu"]["stats"]["texture_quads"], 19)
        self.assertEqual(self.frames["game_menu"]["stats"]["texture_paths"], 14)
        # game_over: +2 glass sprite quads over the 4 texture-only quads.
        self.assertEqual(self.frames["game_over"]["stats"]["texture_quads"], 6)
        self.assertEqual(self.frames["game_over"]["stats"]["texture_paths"], 5)

    def test_before_after_changes_are_localized_to_sprite_icons(self) -> None:
        diffs = {d["key"]: d for d in self.evidence.get("before_after", [])}
        self.assertEqual(sorted(diffs), ["boot", "game_menu", "game_over"])
        gm = diffs["game_menu"]
        self.assertEqual(gm["changed_pixels"], 5935)
        self.assertEqual(gm["changed_bbox"], [264, 357, 335, 458])
        self.assertEqual(gm["changed_y_ranges"], [[357, 458]])
        self.assertEqual(gm["before_fnv1a64"], "0x4573EC3C5D6158B9")
        self.assertEqual(gm["after_fnv1a64"], "0x22E2400989336CE0")
        self.assertEqual(gm["before_stats"]["texture_quads"], 18)
        self.assertEqual(gm["before_stats"]["texture_paths"], 13)
        go = diffs["game_over"]
        self.assertEqual(go["changed_pixels"], 4797)
        self.assertEqual(go["changed_bbox"], [929, 320, 990, 417])
        self.assertEqual(go["before_fnv1a64"], "0x042751822D44E5AC")
        self.assertEqual(go["after_fnv1a64"], "0xB5087CD0DCF0DE16")
        self.assertEqual(go["before_stats"]["texture_quads"], 4)
        boot = diffs["boot"]
        self.assertEqual(boot["changed_pixels"], 0)
        self.assertIsNone(boot["changed_bbox"])
        self.assertEqual(boot["before_fnv1a64"], boot["after_fnv1a64"])


class PngDiffTests(unittest.TestCase):
    def test_read_png_and_diff_on_synthetic_frames(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p18_a48_png_") as tmp:
            base = Path(tmp)
            row0 = bytes([10, 20, 30, 255, 40, 50, 60, 255])
            row1 = bytes([70, 80, 90, 255, 100, 110, 120, 255])
            before = base / "before.png"
            after = base / "after.png"
            before.write_bytes(make_png(2, 2, [row0, row1]))
            w, h, channels, pixels = S.read_png(before)
            self.assertEqual((w, h, channels), (2, 2, 4))
            self.assertEqual(pixels, row0 + row1)
            self.assertEqual(S.diff_png(before, before)["changed_pixels"], 0)
            modified = bytes([1, 2, 3, 255]) + row0[4:]
            after.write_bytes(make_png(2, 2, [modified, row1]))
            result = S.diff_png(before, after)
            self.assertEqual(result["changed_pixels"], 1)
            self.assertEqual(result["changed_bbox"], [0, 0, 0, 0])
            self.assertEqual(result["changed_y_ranges"], [[0, 0]])
            self.assertEqual(result["changed_rows"], 1)


class LiveCheckTests(unittest.TestCase):
    def test_demo_check_matches_committed_evidence_when_available(self) -> None:
        demo = REPO_ROOT / "build" / "bin" / "dg_ui_real_demo.exe"
        if not demo.exists():
            demo = Path("C:/dgps4-a48/build/bin/dg_ui_real_demo.exe")
        bundle = Path("C:/dgps4-cache/bundle/packs/ui.dgpack")
        atlas = Path("C:/dgps4-cache/analysis/fonts/atlas/font_atlas_000.r8")
        if not (demo.exists() and bundle.exists() and atlas.exists()):
            self.skipTest("built dg_ui_real_demo and/or converted bundle/font atlas absent")
        with tempfile.TemporaryDirectory(prefix="p18_a48_check_") as tmp:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = S.main([
                    "check", "--repo", str(REPO_ROOT), "--demo", str(demo),
                    "--frames-dir", tmp,
                ])
            self.assertEqual(rc, 0, buf.getvalue())
            self.assertIn("CHECK OK: 7 frames", buf.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
