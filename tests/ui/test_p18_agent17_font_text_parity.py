#!/usr/bin/env python3
"""Tests for tools/ui/p18_agent17_font_text_parity.py (p18 helper, agent-17).

Run from the repository root:

    python tests/ui/test_p18_agent17_font_text_parity.py -v

The pure unit tests use tiny synthetic manifests and need no cache. The
integration tests read the committed font/text/layout artifacts and run
automatically. Tests that need on-disk pipeline replay outputs are skipped
unless the corresponding cache/env inputs are supplied:

    DGPS4_P18_REPLAY_DIR=C:\\dgps4-cache\\replay
    DGPS4_P18_GOLDEN_EVIDENCE=C:\\dgps4-cache\\work\\p18ref\\analysis\\ui\\runtime\\p22_capture_evidence.json
    DGPS4_P18_FRESH_EVIDENCE=C:\\dgps4-cache\\replay\\p22_capture_evidence_a17.json
    DGPS4_P18_CAPTURES_DIR=C:\\dgps4-cache\\replay\\captures

No game payloads are written into the repository.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_UI = REPO_ROOT / "tools" / "ui"
if str(TOOLS_UI) not in sys.path:
    sys.path.insert(0, str(TOOLS_UI))

import p18_agent17_font_text_parity as parity  # noqa: E402

ATLAS_DIR = REPO_ROOT / "analysis" / "fonts"
PAGES_CANDIDATES = (
    Path(r"C:\dgps4-cache\analysis\fonts\atlas"),
    ATLAS_DIR / "atlas",
)


def _find_pages_dir() -> Path | None:
    for candidate in PAGES_CANDIDATES:
        if candidate.is_dir() and len(list(candidate.glob("font_atlas_*.r8"))) == 47:
            return candidate
    return None


def _make_manifest() -> tuple[dict, dict, dict]:
    """Tiny synthetic manifest / font_manifest / corpus covering both roles."""
    ascii_cps = list(range(32, 127))
    main_cps = sorted(set(ascii_cps) | {0x4E2D, 0x6587, 0x753B})
    glyphs = [[cp, i + 1, -1, 0, 0, 0, 0, 600, 0, 0, 0] for i, cp in enumerate(main_cps)]
    manifest = {
        "page_width": 16,
        "page_height": 16,
        "page_count": 1,
        "pixel_format": "r8",
        "tiers": {"main_q4": [16], "heading_q4": [16]},
        "unbaked_faces": {},
        "faces": {
            "f_main": {
                "stem": "FMain",
                "source_sha256": "0" * 64,
                "replacement_codepoint": 63,
                "roles": ["main", "heading"],
                "kerning": [],
                "sizes": {
                    "16": {
                        "line": [120, -20, 0, 140],
                        "glyphs": glyphs,
                        "missing": [0, 0, 0, 4, 4, 400, 0, 0, 0],
                    }
                },
            },
            "f_single": {
                "stem": "FSingle",
                "source_sha256": "1" * 64,
                "replacement_codepoint": 63,
                "roles": ["single"],
                "kerning": [],
                "sizes": {
                    "16": {
                        "line": [120, -20, 0, 140],
                        "glyphs": [[ord("x"), 1, -1, 0, 0, 0, 0, 500, 0, 0, 0]],
                        "missing": [0, 0, 0, 4, 4, 400, 0, 0, 0],
                    }
                },
            },
            "f_prompt": {
                "stem": "FPrompt",
                "source_sha256": "2" * 64,
                "replacement_codepoint": 63,
                "roles": ["single"],
                "kerning": [],
                "sizes": {
                    "16": {
                        "line": [120, -20, 0, 140],
                        "glyphs": [
                            [ord("x"), 1, -1, 0, 0, 0, 0, 500, 0, 0, 0],
                            [ord("y"), 2, -1, 0, 0, 0, 0, 500, 0, 0, 0],
                        ],
                        "missing": [0, 0, 0, 4, 4, 400, 0, 0, 0],
                    }
                },
            },
        },
    }
    font_manifest = {
        "languages": [{"id": "en", "table_code": "en", "stack_key": "en"}],
        "stacks": {
            "main": {"en": [{"face": "f_main"}]},
            "heading": {"en": [{"face": "f_main"}]},
        },
        "roles": {
            "main": {"kind": "composite", "default_face": "f_main", "faces": ["f_main"]},
            "heading": {"kind": "composite", "default_face": "f_main", "faces": ["f_main"]},
            "accent": {"kind": "single_face", "default_face": "f_single"},
            "prompt": {"kind": "single_face", "default_face": "f_prompt"},
        },
        "wrappers": {"FSingle_Font": "f_single", "FPrompt_Font": "f_prompt"},
    }
    corpus = {
        "languages": {"en": [0x4E2D]},
        "smoke": {"en": [0x6587]},
        "ui": {
            "composite_codepoints": [0x753B],
            "single": {
                "full_cmap_faces": ["f_prompt"],
                "sizes_q4": {"f_single": [16], "f_prompt": [16]},
                "codepoints": {"f_single": [ord("x")]},
            },
        },
    }
    return manifest, font_manifest, corpus


class UnitTests(unittest.TestCase):
    def test_px_to_q4_rounds_half_up(self) -> None:
        self.assertEqual(parity.px_to_q4(16.0), 64)
        self.assertEqual(parity.px_to_q4(16.125), 65)
        self.assertEqual(parity.px_to_q4(27.0), 108)
        self.assertEqual(parity.px_to_q4(0.375), 2)

    def test_literal_string_from_text_priority(self) -> None:
        self.assertEqual(
            parity.literal_string_from_text(
                {"localized_string": "A", "source_string": "B", "text": "C"}
            ),
            "A",
        )
        self.assertEqual(
            parity.literal_string_from_text({"localized_string": "", "source_string": "B"}),
            "B",
        )
        self.assertEqual(parity.literal_string_from_text({"text": "C"}), "C")
        self.assertEqual(parity.literal_string_from_text(None), "")
        self.assertEqual(parity.literal_string_from_text({"text": 5}), "")

    def test_printable_cps_filters_controls_and_keeps_unicode(self) -> None:
        cps = parity.printable_cps(" A\n\u00e9\u4e2d\x7f")
        self.assertEqual(cps, {32, 65, 233, 0x4E2D})

    def test_glyph_records_valid_and_sorted(self) -> None:
        manifest, _fm, _corpus = _make_manifest()
        stats, rects, face_pages, problems = parity.validate_glyph_records(manifest)
        self.assertEqual(problems, [])
        self.assertEqual(stats["baked_faces"], 3)
        self.assertEqual(stats["size_records"], 3)
        self.assertEqual(stats["glyph_records"], 98 + 1 + 2)
        self.assertEqual(stats["nonempty_glyphs"], 0)
        self.assertEqual(stats["empty_glyphs"], 101)
        self.assertEqual(stats["missing_boxes"], 3)
        self.assertEqual(face_pages["f_main"], {0})
        self.assertEqual(len(rects[0]), 3)

    def test_glyph_records_detect_bad_page_and_order(self) -> None:
        manifest, _fm, _corpus = _make_manifest()
        glyphs = manifest["faces"]["f_main"]["sizes"]["16"]["glyphs"]
        glyphs[0][2] = 7
        glyphs[1][0] = glyphs[2][0]
        _stats, _rects, _pages, problems = parity.validate_glyph_records(manifest)
        self.assertTrue(any("bad page index" in p for p in problems))
        self.assertTrue(any("not strictly sorted" in p for p in problems))

    def test_glyph_records_detect_placed_rect_outside_page(self) -> None:
        manifest, _fm, _corpus = _make_manifest()
        glyph = manifest["faces"]["f_main"]["sizes"]["16"]["glyphs"][0]
        glyph[2] = 0
        glyph[3] = 15
        glyph[4] = 15
        glyph[5] = 4
        glyph[6] = 1
        _stats, _rects, _pages, problems = parity.validate_glyph_records(manifest)
        self.assertTrue(any("rect outside page" in p for p in problems))

    def test_packing_and_ink(self) -> None:
        manifest = {
            "page_width": 8,
            "page_height": 8,
            "page_count": 1,
            "pixel_format": "r8",
        }
        page = bytearray(64)
        page[1 * 8 + 1] = 255
        rects = {0: [(0, 0, 2, 2, "a"), (1, 1, 2, 2, "b")]}
        stats, problems = parity.check_packing_and_ink(manifest, rects, [bytes(page)])
        self.assertEqual(stats["overlaps"], 1)
        self.assertTrue(any("overlapping rect" in p for p in problems))

        empty = bytes(64)
        stats2, problems2 = parity.check_packing_and_ink(
            manifest, {0: [(0, 0, 2, 2, "blank")]}, [empty]
        )
        self.assertEqual(stats2["zero_ink"], 1)
        self.assertTrue(any("zero-ink rect" in p for p in problems2))

        stats3, problems3 = parity.check_packing_and_ink(manifest, {0: [(0, 0, 2, 2, "a")]}, [bytes(page)])
        self.assertEqual(stats3["overlaps"], 0)
        self.assertEqual(stats3["zero_ink"], 0)
        self.assertEqual(problems3, [])

    def test_recompute_coverage_all_resolved(self) -> None:
        manifest, font_manifest, corpus = _make_manifest()
        recomp = parity.recompute_coverage(manifest, font_manifest, corpus)
        self.assertEqual(recomp["unresolved"], [])
        self.assertEqual(recomp["required_resolutions"], recomp["resolved"])
        self.assertEqual(recomp["required_resolutions"], 98 * 2)
        en = recomp["languages"][0]
        self.assertEqual(en["id"], "en")
        self.assertTrue(en["main"]["ok"] and en["heading"]["ok"])
        self.assertEqual(en["main"]["faces_used"], ["f_main"])
        self.assertEqual(en["heading"]["faces_used"], ["f_main"])
        self.assertEqual(en["main"]["required"], 98)
        self.assertEqual(en["codepoints"]["localization"], 1)
        self.assertEqual(en["codepoints"]["smoke"], 1)
        self.assertEqual(en["codepoints"]["ui_composite"], 1)
        self.assertEqual(en["codepoints"]["ascii"], 95)
        self.assertEqual(
            set(recomp["single_expected"]), {"f_single", "f_prompt"}
        )
        self.assertTrue(all(v["ok"] for v in recomp["single_expected"].values()))
        self.assertEqual(recomp["single_expected"]["f_prompt"]["required_codepoints"], 2)
        self.assertEqual(recomp["single_expected"]["f_single"]["atlas_pages"], [0])
        self.assertIn("f_main|main", recomp["face_role_cps"])
        self.assertEqual(en["working_set"]["composite_pages"], 1)

    def test_recompute_coverage_reports_missing_glyph(self) -> None:
        manifest, font_manifest, corpus = _make_manifest()
        glyphs = manifest["faces"]["f_main"]["sizes"]["16"]["glyphs"]
        manifest["faces"]["f_main"]["sizes"]["16"]["glyphs"] = [
            g for g in glyphs if g[0] != 0x4E2D
        ]
        corpus["languages"]["en"] = [0x4E2D, 0x4E00]
        recomp = parity.recompute_coverage(manifest, font_manifest, corpus)
        # Missing codepoints are reported once per role (main and heading).
        missing_cps = sorted(u["codepoint"] for u in recomp["unresolved"])
        self.assertEqual(missing_cps, [0x4E00, 0x4E00, 0x4E2D, 0x4E2D])
        en = recomp["languages"][0]
        self.assertEqual(en["main"]["missing_from_stacks"], [0x4E00, 0x4E2D])
        self.assertFalse(en["main"]["ok"])
        self.assertEqual(recomp["required_resolutions"] - recomp["resolved"], 4)

    def test_recompute_ui_literals_single_and_composite(self) -> None:
        _manifest, font_manifest, _corpus = _make_manifest()
        doc = {
            "widgets": [
                {
                    "path": "Root/A",
                    "text": {"history_type": "StringTableEntry", "key": "K1", "text": ""},
                    "font": {"FontObject": {"name": "Font_Main"}, "Size": 16.0},
                },
                {
                    "path": "Root/B",
                    "text": {"history_type": "Base", "text": "Hi"},
                    "font": {"FontObject": {"name": "FSingle_Font"}, "Size": 16.0},
                },
                {
                    "path": "Root/C",
                    "text": {"history_type": "Base", "text": "Yo"},
                    "font": {"FontObject": {"name": "Font_Heading"}, "Size": 16.0},
                },
            ],
            "texts": [
                {
                    "location": "widget:Root/A.Text",
                    "history_type": "StringTableEntry",
                    "key": "K1",
                    "text": "",
                },
                {
                    "location": "widget:Unknown.Text",
                    "history_type": "None",
                    "text": "Q",
                },
            ],
        }
        result = parity.recompute_ui_literals([("layouts/x.json", doc)], font_manifest)
        self.assertEqual(result["stats"]["layout_files"], 1)
        self.assertEqual(result["stats"]["widgets"], 3)
        self.assertEqual(result["stats"]["widgets_with_literal"], 2)
        self.assertEqual(result["stats"]["texts_rows"], 2)
        self.assertEqual(result["stats"]["texts_rows_with_literal"], 1)
        self.assertEqual(result["stats"]["texts_rows_unmapped_literal"], 1)
        self.assertEqual(result["composite_codepoints"], sorted(map(ord, "YoQ")))
        self.assertEqual(
            result["single"]["literal_codepoints"]["f_single"], [ord("H"), ord("i")]
        )
        self.assertEqual(result["single"]["sizes_q4"]["f_single"], [64])
        self.assertEqual(result["size_histogram_q4"]["composite_heading"], {"64": 1})
        self.assertEqual(result["size_histogram_q4"]["composite_main"], {})
        self.assertEqual(result["single"]["full_cmap_faces"], ["f_prompt"])

    def test_compare_capture_evidence_identity_and_diffs(self) -> None:
        golden = {
            "generator": "tools/ui/p22_capture_evidence.py",
            "inputs": {"bundle": "C:/one"},
            "summary": {"captures": 1},
            "captures": [{"name": "f", "fnv1a64": "0x1", "stats": {"glyph_quads": 2}}],
            "p02_parity": [{"name": "p", "verdict": "FAIL", "pair_line": "a vs b"}],
            "quad_vs_d04": [{"name": "q", "verdict": "PASS", "metrics": {"max_abs_diff": 1}}],
        }
        fresh = json.loads(json.dumps(golden))
        fresh["inputs"]["bundle"] = "D:/two"
        diff = parity.compare_capture_evidence(fresh, golden)
        self.assertEqual(diff["capture_diffs"], [])
        self.assertEqual(diff["p02_diffs"], [])
        self.assertEqual(diff["quad_diffs"], [])
        self.assertFalse(diff["summary_diff"])
        self.assertIn("bundle", diff["input_diffs"])

        fresh["captures"][0]["fnv1a64"] = "0x2"
        fresh["p02_parity"][0]["pair_line"] = "changed"
        fresh["quad_vs_d04"][0]["metrics"]["max_abs_diff"] = 9
        diff2 = parity.compare_capture_evidence(fresh, golden)
        self.assertEqual(len(diff2["capture_diffs"]), 1)
        self.assertIn("f.fnv1a64", diff2["capture_diffs"][0])
        # pair_line is intentionally ignored.
        self.assertEqual(diff2["p02_diffs"], [])
        self.assertEqual(len(diff2["quad_diffs"]), 1)


class RepoIntegrationTests(unittest.TestCase):
    def test_text_command_on_committed_repo(self) -> None:
        result = parity.cmd_text(REPO_ROOT, ATLAS_DIR, Path("."))
        self.assertTrue(result["summary"]["all_ok"], result["checks"])
        self.assertEqual(result["summary"]["checks_total"], 5)
        by_id = {c["id"]: c for c in result["checks"]}
        self.assertTrue(by_id["text.corpus_recompute"]["ok"])
        self.assertIn("composite_cps=201", by_id["text.corpus_recompute"]["detail"])
        self.assertIn(
            "localization strings checked=21705 missing=0",
            by_id["text.glyph_resolution"]["detail"],
        )

    def test_atlas_command_when_pages_available(self) -> None:
        pages_dir = _find_pages_dir()
        if pages_dir is None:
            self.skipTest("font atlas R8 page cache not available")
        result = parity.cmd_atlas(REPO_ROOT, ATLAS_DIR, pages_dir)
        self.assertTrue(result["summary"]["all_ok"], result["checks"])
        self.assertEqual(result["summary"]["checks_total"], 8)
        by_id = {c["id"]: c for c in result["checks"]}
        self.assertIn("overlaps=0", by_id["atlas.packing_and_ink"]["detail"])
        self.assertIn("resolved 16064/16064", by_id["atlas.coverage_recompute"]["detail"])

    def test_cli_output_is_deterministic_for_text(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            outs = [Path(td) / "a.json", Path(td) / "b.json"]
            for out in outs:
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(TOOLS_UI / "p18_agent17_font_text_parity.py"),
                        "text",
                        "--repo",
                        str(REPO_ROOT),
                        "--atlas-dir",
                        str(ATLAS_DIR),
                        "--out",
                        str(out),
                        "--quiet",
                        "--strict",
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
            a = outs[0].read_bytes()
            b = outs[1].read_bytes()
            self.assertEqual(a, b)
            self.assertNotIn(b"C:", a)
            data = json.loads(a.decode("utf-8"))
            self.assertEqual(data["schema"], parity.SCHEMA)
            self.assertTrue(data["summary"]["all_ok"])

    def test_captures_command_when_evidence_supplied(self) -> None:
        golden = os.environ.get("DGPS4_P18_GOLDEN_EVIDENCE")
        fresh = os.environ.get("DGPS4_P18_FRESH_EVIDENCE")
        if not golden or not fresh:
            self.skipTest("set DGPS4_P18_GOLDEN_EVIDENCE and DGPS4_P18_FRESH_EVIDENCE")
        caps = os.environ.get("DGPS4_P18_CAPTURES_DIR")
        result = parity.cmd_captures(
            REPO_ROOT,
            Path(golden),
            Path(fresh),
            Path(caps) if caps else None,
        )
        # Reuse the checked-in font manifest implicitly via repo path.
        self.assertTrue(result["summary"]["all_ok"], result["checks"])
        self.assertEqual(result["summary"]["checks_total"], 6)
        by_id = {c["id"]: c for c in result["checks"]}
        self.assertIn("captures.quad_vs_d04_pass", by_id)
        self.assertIn("pairs=3 pass=3", by_id["captures.quad_vs_d04_pass"]["detail"])

    def test_replay_command_when_replay_dir_supplied(self) -> None:
        replay = os.environ.get("DGPS4_P18_REPLAY_DIR")
        if not replay:
            self.skipTest("set DGPS4_P18_REPLAY_DIR to a fresh pipeline replay output dir")
        result = parity.cmd_replay(REPO_ROOT, Path(replay), None)
        self.assertTrue(result["summary"]["all_ok"], result["checks"])
        self.assertGreaterEqual(result["summary"]["checks_total"], 18)


if __name__ == "__main__":
    unittest.main()
