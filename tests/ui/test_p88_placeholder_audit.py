#!/usr/bin/env python3
"""Tests for tools/ui/p88_placeholder_audit.py (p88 agent-42 helper slice).

All fixtures are tiny synthetic sidecars/PNGs/repo files created under
``tempfile`` temporary directories; no game assets or cache are required.
The committed evidence JSON is checked for schema/invariants when present.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "ui"))
import p88_placeholder_audit as A  # noqa: E402

EVIDENCE = REPO_ROOT / A.DEFAULT_EVIDENCE


def make_sidecar(scenario: str, bindings: str = "C:/fake/repo/analysis/ui/runtime/p18_flow_bindings.json",
                 stats_overrides: dict | None = None, **top_overrides) -> dict:
    stats = {
        "visited": 1,
        "texture_quads": 2,
        "solid_quads": 0,
        "glyph_quads": 3,
        "shadow_glyph_quads": 0,
        "text_blocks": 1,
        "default_texts_skipped": 0,
        "focus_outlines": 0,
        "placeholders": 0,
        "unresolved": 0,
        "video_brushes": 0,
        "material_brushes": 0,
        "sprite_brushes": 0,
        "sprite_quads": 0,
        "unresolved_sprite_brushes": 0,
        "upload_failures": 0,
        "texture_lookups": 2,
        "glyph_page_failures": 0,
        "glyph_quads_skipped": 0,
        "text_missing_glyphs": 0,
        "text_replacement_glyphs": 0,
        "text_missing_boxes": 0,
    }
    if stats_overrides:
        stats.update(stats_overrides)
    doc = {
        "schema": "dg.ui-flow-capture/1",
        "scenario": scenario,
        "description": "synthetic %s" % scenario,
        "bindings": bindings,
        "language": "en",
        "viewport": [960, 540],
        "stack_screens": [scenario],
        "stack_assets": [],
        "focus_path": "",
        "screens": {},
        "states": {},
        "trace": [],
        "events": [],
        "backend": "quad",
        "draw_calls": 10,
        "live_textures": 2,
        "stats": stats,
        "unresolved_resources": [],
        "video_brush_resources": [],
        "material_brush_resources": [],
        "sprite_brush_resources": [],
        "fonts": {"pages_requested": 1, "pages_loaded": 1, "page_failures": 0},
        "library": {"decode_failures": 0, "read_failures": 0, "upload_failures": 0, "lookup_misses": 0},
        "fnv1a64": "0x%016X" % (abs(hash(scenario)) & 0xFFFFFFFFFFFFFFFF),
        "last_errors": [],
    }
    doc.update(top_overrides)
    return doc


def write_frames(
    root: Path,
    scenarios: dict,
    variants=("default", "black", "white"),
    bindings: str = "C:/fake/repo/analysis/ui/runtime/p18_flow_bindings.json",
) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for scenario, mutation in scenarios.items():
        for variant in variants:
            stem = scenario if variant == "default" else "%s_%s" % (scenario, variant)
            doc = make_sidecar(scenario, bindings=bindings)
            if mutation is not None:
                mutation(scenario, variant, stem, doc)
            (root / (stem + ".json")).write_text(json.dumps(doc), encoding="utf-8")
            (root / (stem + ".png")).write_bytes(
                b"\x89PNG\r\n\x1a\n" + ("png:%s:%s" % (scenario, variant)).encode()
            )


CLEAN_RENDERER_H = """#pragma once
#include <cstdint>
struct Stats {
    uint32_t placeholder_quads = 0;     // always 0 (kept for legacy comparison)
};
"""
CLEAN_RENDERER_CPP = """#include "ui/real/real_screen_renderer.h"
void render() { Stats s; (void)s; }
"""
CLEAN_DEMO_CPP = """#include "ui/real/real_screen_renderer.h"
void aggregate(Stats* total, const Stats& s) { total->placeholder_quads += s.placeholder_quads; }
"""


def make_repo(root: Path, renderer_h: str = CLEAN_RENDERER_H,
              renderer_cpp: str = CLEAN_RENDERER_CPP,
              demo_cpp: str = CLEAN_DEMO_CPP) -> Path:
    files = {
        "src/ui/real/real_screen_renderer.h": renderer_h,
        "src/ui/real/real_screen_renderer.cpp": renderer_cpp,
        "src/ui/flow/ui_flow_runtime.cpp": "int flow() { return 0; }\n",
        "src/ui/demo/real_flow_demo.cpp": demo_cpp,
        "src/ui/bitmap_fallback_font.h": "namespace dg::ui::bitmap_font { bool has_glyph(unsigned); }\n",
        "src/ui/bitmap_fallback_font.cpp": "namespace dg::ui::bitmap_font { bool has_glyph(unsigned) { return true; } }\n",
        "src/ui/font_stack.cpp": "// legacy path only\nbool f() { return bitmap_font::has_glyph(65); }\n",
        "src/ui/glyph_atlas.cpp": "// legacy path only\nvoid g() { bitmap_font::has_glyph(65); }\n",
    }
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def run_cli(argv):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = A.main(argv)
    return code, out.getvalue(), err.getvalue()


class PlaceholderAuditFramesTest(unittest.TestCase):
    def test_clean_frames_and_repo_pass_with_deterministic_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            frames = tmp_path / "frames"
            repo = make_repo(tmp_path / "repo")
            write_frames(frames, {"title_default": None, "bar_hud": None})
            ev_path = tmp_path / "audit.json"
            code, out, _ = run_cli([
                "--frames", str(frames), "--repo", str(repo),
                "--require-triplets", "--evidence", str(ev_path),
            ])
            self.assertEqual(code, 0)
            self.assertIn("verdict: PASS", out)
            data = json.loads(ev_path.read_text(encoding="utf-8"))
            self.assertEqual(data["schema"], A.SCHEMA)
            self.assertEqual(data["frames"]["sidecar_count"], 6)
            self.assertEqual(data["frames"]["scenario_count"], 2)
            self.assertEqual(data["frames"]["triplets_complete"], 2)
            self.assertEqual(data["frames"]["viewports"], [[960, 540]])
            self.assertTrue(all(v == 0 for v in data["frames"]["zero_required_stats"].values()))
            self.assertTrue(data["source_audit"]["clean"])
            self.assertEqual(data["verdict"]["status"], "PASS")
            # No host/temp paths leak into the evidence.
            text = ev_path.read_text(encoding="utf-8")
            self.assertNotIn(str(tmp_path), text)
            self.assertNotIn(tmp_path.as_posix(), text)
            self.assertEqual(text.count("C:/fake/repo"), 0)
            # Determinism: second run produces identical bytes.
            ev_path2 = tmp_path / "audit2.json"
            code2, _, _ = run_cli([
                "--frames", str(frames), "--repo", str(repo),
                "--require-triplets", "--evidence", str(ev_path2), "--quiet",
            ])
            self.assertEqual(code2, 0)
            self.assertEqual(ev_path.read_bytes(), ev_path2.read_bytes())

    def test_bindings_host_path_is_normalised_across_machines(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            frames_a = tmp_path / "a"
            frames_b = tmp_path / "b"
            repo = make_repo(tmp_path / "repo")
            write_frames(frames_a, {"title_default": None},
                         bindings="C:/dgps4-a33/repo/analysis/ui/runtime/p18_flow_bindings.json")
            write_frames(frames_b, {"title_default": None},
                         bindings="C:/dgps4-a42/repo/analysis/ui/runtime/p18_flow_bindings.json")
            ev_a = A.build_evidence(frames_a, repo, require_triplets=True)
            ev_b = A.build_evidence(frames_b, repo, require_triplets=True)
            self.assertEqual(ev_a["frames"], ev_b["frames"])
            self.assertEqual(
                ev_a["frames"]["canonical_sidecar_manifest_sha256"],
                ev_b["frames"]["canonical_sidecar_manifest_sha256"],
            )
            # Changing real pixel bytes does change the PNG manifest hash.
            with (frames_b / "title_default.png").open("ab") as fh:
                fh.write(b"x")
            ev_b2 = A.build_evidence(frames_b, repo, require_triplets=True)
            self.assertNotEqual(
                ev_a["frames"]["png_manifest_sha256"],
                ev_b2["frames"]["png_manifest_sha256"],
            )
            self.assertEqual(
                ev_a["frames"]["canonical_sidecar_manifest_sha256"],
                ev_b2["frames"]["canonical_sidecar_manifest_sha256"],
            )

    def test_missing_glyph_residual_is_reported_and_optionally_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            frames = tmp_path / "frames"
            repo = make_repo(tmp_path / "repo")

            def mutate(scenario, variant, stem, doc):
                if scenario == "settings_basic":
                    doc["stats"]["text_missing_glyphs"] = 1
                    doc["stats"]["text_replacement_glyphs"] = 1

            write_frames(frames, {"title_default": None, "settings_basic": mutate})
            ev = A.build_evidence(frames, repo, require_triplets=True)
            self.assertEqual(ev["verdict"]["status"], "PASS_WITH_MISSING_GLYPH_RESIDUAL")
            self.assertEqual(ev["verdict"]["missing_glyph_frame_count"], 3)
            self.assertEqual(ev["verdict"]["missing_glyph_scenarios"], ["settings_basic"])
            self.assertEqual(len(ev["frames"]["missing_glyph_frames"]), 3)
            code, out, _ = run_cli([
                "--frames", str(frames), "--repo", str(repo), "--require-triplets", "--quiet",
            ])
            self.assertEqual(code, 0)

            code2, out2, _ = run_cli([
                "--frames", str(frames), "--repo", str(repo), "--require-triplets",
                "--forbid-missing-glyphs",
            ])
            self.assertEqual(code2, 1)
            self.assertIn("text_missing_glyphs", out2)
            ev2 = A.build_evidence(
                frames, repo, require_triplets=True, forbid_missing_glyphs=True
            )
            self.assertEqual(ev2["verdict"]["status"], "FAIL")

    def test_placeholder_unresolved_and_error_counters_fail(self):
        for key in ("placeholders", "unresolved", "upload_failures",
                    "glyph_page_failures", "glyph_quads_skipped",
                    "unresolved_sprite_brushes"):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                frames = tmp_path / "frames"
                repo = make_repo(tmp_path / "repo")

                def mutate(scenario, variant, stem, doc, key=key):
                    if variant == "default":
                        doc["stats"][key] = 1

                write_frames(frames, {"title_default": mutate})
                ev = A.build_evidence(frames, repo, require_triplets=True)
                self.assertEqual(ev["verdict"]["status"], "FAIL")
                self.assertTrue(any(key in v for v in ev["verdict"]["violations"]))
                code, out, _ = run_cli([
                    "--frames", str(frames), "--repo", str(repo), "--require-triplets", "--quiet",
                ])
                self.assertEqual(code, 1)

    def test_unresolved_resources_and_errors_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            frames = tmp_path / "frames"
            repo = make_repo(tmp_path / "repo")

            def mutate(scenario, variant, stem, doc):
                if variant == "default":
                    doc["unresolved_resources"] = ["textures/ui/missing"]
                    doc["last_errors"] = ["boom"]

            write_frames(frames, {"title_default": mutate})
            ev = A.build_evidence(frames, repo, require_triplets=True)
            violations = ev["verdict"]["violations"]
            self.assertTrue(any("unresolved_resources" in v for v in violations))
            self.assertTrue(any("last_errors" in v for v in violations))

    def test_missing_variants_warning_and_require_triplets(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            frames = tmp_path / "frames"
            repo = make_repo(tmp_path / "repo")
            write_frames(frames, {"title_default": None}, variants=("default",))
            ev = A.build_evidence(frames, repo, require_triplets=False)
            self.assertEqual(ev["verdict"]["status"], "PASS")
            self.assertEqual(ev["frames"]["triplets_complete"], 0)
            self.assertEqual(ev["frames"]["missing_variants"],
                             [{"scenario": "title_default", "missing": ["black", "white"]}])
            self.assertTrue(ev["verdict"]["warnings"])
            ev2 = A.build_evidence(frames, repo, require_triplets=True)
            self.assertEqual(ev2["verdict"]["status"], "FAIL")

    def test_name_viewport_and_library_mismatches_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            frames = tmp_path / "frames"
            repo = make_repo(tmp_path / "repo")
            write_frames(frames, {"title_default": None}, variants=("default",))
            doc_path = frames / "title_default.json"
            doc = json.loads(doc_path.read_text(encoding="utf-8"))
            doc["scenario"] = "other_scenario"
            doc["viewport"] = [0, 540]
            doc["library"]["upload_failures"] = 2
            doc_path.write_text(json.dumps(doc), encoding="utf-8")
            ev = A.build_evidence(frames, repo)
            violations = ev["verdict"]["violations"]
            self.assertTrue(any("does not match scenario" in v for v in violations))
            self.assertTrue(any("invalid viewport" in v for v in violations))
            self.assertTrue(any("library upload_failures" in v for v in violations))

    def test_brush_resources_are_inventoried_and_missing_png_warns(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            frames = tmp_path / "frames"
            repo = make_repo(tmp_path / "repo")

            def mutate(scenario, variant, stem, doc):
                if variant == "default":
                    doc["video_brush_resources"] = ["/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript"]
                    doc["stats"]["video_brushes"] = 1
                    doc["material_brush_resources"] = ["/Game/Bacchus/Art/UI/Boot/MI_Boot_Fam_ChromaKey.MI_Boot_Fam_ChromaKey"]
                    doc["stats"]["material_brushes"] = 1
                    doc["sprite_brush_resources"] = ["/Game/Bacchus/Art/Prop/Glass/T_GLASS.TYPE_Sprite"]
                    doc["stats"]["sprite_brushes"] = 1
                    doc["stats"]["sprite_quads"] = 1

            write_frames(frames, {"boot": mutate}, variants=("default",))
            (frames / "boot.png").unlink()
            ev = A.build_evidence(frames, repo)
            self.assertEqual(ev["verdict"]["status"], "PASS")
            self.assertEqual(ev["frames"]["brush_resources"]["video"],
                             ["/Game/Bacchus/Movie/Event/M_EventScript.M_EventScript"])
            self.assertEqual(len(ev["frames"]["brush_resources"]["material"]), 1)
            self.assertEqual(len(ev["frames"]["brush_resources"]["sprite"]), 1)
            self.assertEqual(ev["frames"]["scenarios"][0]["stats"]["video_brushes"], 1)
            self.assertTrue(any("PNG file missing" in w for w in ev["verdict"]["warnings"]))


class PlaceholderAuditSourceTest(unittest.TestCase):
    def test_clean_synthetic_repo_and_demo_aggregator_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(Path(tmp) / "repo")
            src = A.audit_source(repo)
            self.assertTrue(src["clean"], src["violations"])
            self.assertEqual(len(src["placeholder_quads_declarations"]), 1)
            self.assertEqual(src["placeholder_quads_writes"], [])
            # The demo aggregator's `total->placeholder_quads +=` is not a renderer write.
            self.assertIn("src/ui/demo/real_flow_demo.cpp", src["real_path_files_scanned"])
            legacy = {row["file"]: row for row in src["legacy_bitmap_font_files"]}
            self.assertTrue(legacy["src/ui/font_stack.cpp"]["present"])
            self.assertGreater(legacy["src/ui/font_stack.cpp"]["bitmap_fallback_refs"], 0)

    def test_legacy_reference_in_real_path_is_a_violation(self):
        cases = {
            "symbol": ('#include "ui/real/real_screen_renderer.h"\nvoid f() { bitmap_font::has_glyph(65); }\n',
                       "legacy bitmap fallback symbols"),
            "via_bitmap": ('void f() { bool via_bitmap = true; (void)via_bitmap; }\n',
                           "legacy bitmap fallback symbols"),
            "include": ('#include "ui/bitmap_fallback_font.h"\n',
                        "includes legacy font headers"),
            "fontstack_include": ('#include "ui/font_stack.h"\n',
                                  "includes legacy font headers"),
        }
        for name, (renderer_cpp, expected) in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                repo = make_repo(Path(tmp) / "repo", renderer_cpp=renderer_cpp)
                src = A.audit_source(repo)
                self.assertFalse(src["clean"])
                self.assertTrue(any(expected in v for v in src["violations"]), src["violations"])

    def test_placeholder_quads_write_in_renderer_is_a_violation(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(
                Path(tmp) / "repo",
                renderer_cpp=("void f() { Stats s; s.placeholder_quads++; }\n"),
            )
            src = A.audit_source(repo)
            self.assertFalse(src["clean"])
            self.assertEqual(len(src["placeholder_quads_writes"]), 1)
            self.assertTrue(any("placeholder_quads is written" in v for v in src["violations"]))

    def test_missing_declaration_is_a_violation(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(Path(tmp) / "repo", renderer_h="struct Stats { int x = 0; };\n")
            src = A.audit_source(repo)
            self.assertFalse(src["clean"])
            self.assertTrue(any("declaration not found" in v for v in src["violations"]))

    def test_source_audit_clean_on_real_repository(self):
        src = A.audit_source(REPO_ROOT)
        self.assertTrue(src["clean"], src["violations"])
        self.assertIn("src/ui/real/real_screen_renderer.cpp", src["real_path_files_scanned"])
        self.assertIn("src/ui/demo/real_flow_demo.cpp", src["real_path_files_scanned"])
        self.assertEqual(src["placeholder_quads_writes"], [])


class PlaceholderAuditCommittedEvidenceTest(unittest.TestCase):
    def test_committed_evidence_invariants(self):
        if not EVIDENCE.is_file():
            self.skipTest("committed evidence not present yet")
        data = json.loads(EVIDENCE.read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], A.SCHEMA)
        frames = data["frames"]
        self.assertEqual(frames["sidecar_count"], 84)
        self.assertEqual(frames["scenario_count"], 28)
        self.assertEqual(frames["triplets_complete"], 28)
        self.assertEqual(frames["missing_variants"], [])
        self.assertEqual(frames["viewports"], [[960, 540]])
        for key in A.ZERO_REQUIRED_STATS:
            self.assertEqual(frames["zero_required_stats"][key], 0, key)
        self.assertEqual(frames["unresolved_resources"], [])
        self.assertEqual(data["source_audit"]["clean"], True)
        self.assertEqual(data["source_audit"]["placeholder_quads_writes"], [])
        self.assertNotEqual(data["verdict"]["status"], "FAIL")
        self.assertTrue(data["verdict"]["real_path_placeholder_free"])
        self.assertEqual(
            data["verdict"]["missing_glyph_scenarios"], ["settings_basic", "settings_confirm"]
        )
        self.assertEqual(data["verdict"]["missing_glyph_frame_count"], 6)
        self.assertEqual(len(data["frames"]["scenarios"]), 28)
        self.assertEqual(len(data["frames"]["sidecars"]), 84)
        # Evidence must not contain host-specific paths.
        text = EVIDENCE.read_text(encoding="utf-8")
        for needle in ("C:/", "C:\\\\", "dgps4-a", "dgps4-cache", "Users"):
            self.assertNotIn(needle, text, needle)


if __name__ == "__main__":
    unittest.main()
