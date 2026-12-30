#!/usr/bin/env python3
"""Unit tests for the agent-58 p49 independent acceptance-evidence ledger.

Stdlib-only and hermetic: synthetic PNG/trace/manifest fixtures exercise the
EOL-digest reconciliation, the a21 filename-based trace join (manifest
``trace_seq`` is a shot index, not a trace record seq), strict handling of
uncommitted metadata-only stages, and the strict a33 summary audit.
"""
from __future__ import annotations

import base64
import hashlib
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL_DIR = HERE.parent.parent / "tools" / "rev" / "capture"
sys.path.insert(0, str(TOOL_DIR))

import p49_agent58_ledger as L  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class DictTree:
    """In-memory tree matching the GitTree/LocalTree read()/list() interface."""

    kind = "memory"

    def __init__(self, files: dict[str, bytes]):
        self.files = dict(files)

    def commit(self):
        return None

    def read(self, path: str) -> bytes:
        try:
            return self.files[path]
        except KeyError as ex:
            raise FileNotFoundError(path) from ex

    def list(self, root: str = "") -> list[str]:
        root = "" if root == "." else root.rstrip("/")
        return sorted(p for p in self.files if not root or p == root or p.startswith(root + "/"))


def solid_png(w: int, h: int, rgb: tuple[int, int, int]) -> bytes:
    return L.encode_png_rgb(bytes(rgb) * (w * h), w, h, level=1)


def b64_wrapped(blob: bytes) -> bytes:
    s = base64.b64encode(blob).decode("ascii")
    return ("\n".join(s[i:i + 76] for i in range(0, len(s), 76)) + "\n").encode("ascii")


class TestDigestReconciliation(unittest.TestCase):
    def test_exact_committed_digest(self):
        blob = b'{"a": 1}\n{"b": 2}\n'
        problems, events = [], []
        L.reconcile_text_digest(problems, events, "trace.jsonl", blob, sha(blob), len(blob))
        self.assertEqual(problems, [])
        self.assertEqual(events, [])

    def test_crlf_working_tree_digest_is_reconciled_with_warning_event(self):
        lf = b'{"a": 1}\n{"b": 2}\n'
        crlf = lf.replace(b"\n", b"\r\n")
        problems, events = [], []
        L.reconcile_text_digest(problems, events, "trace.jsonl", lf, sha(crlf), len(crlf))
        self.assertEqual(problems, [])
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["sha_form"], "crlf_working_tree")
        self.assertEqual(events[0]["bytes_form"], "crlf_working_tree")
        self.assertIn("EOL reconciliation", L.eol_warning(events))

    def test_mixed_hash_crlf_bytes_lf(self):
        lf = b"one\ntwo\nthree\n"
        crlf = lf.replace(b"\n", b"\r\n")
        problems, events = [], []
        # Mirrors agent-51: b64_sha256 hashed CRLF bytes on disk, b64_bytes
        # recorded the LF string length before Windows text-mode write.
        L.reconcile_text_digest(problems, events, "shot.png.b64 text", lf, sha(crlf), len(lf))
        self.assertEqual(problems, [])
        self.assertEqual(events[0]["sha_form"], "crlf_working_tree")
        self.assertEqual(events[0]["bytes_form"], "committed")

    def test_tampered_digest_is_a_hard_problem(self):
        lf = b"one\ntwo\n"
        crlf = lf.replace(b"\n", b"\r\n")
        problems, events = [], []
        L.reconcile_text_digest(problems, events, "trace.jsonl", lf, "0" * 64, len(crlf))
        self.assertEqual(len(problems), 1)
        self.assertIn("no LF/CRLF reconciliation", problems[0])
        self.assertEqual(events, [])

    def test_wrong_byte_count_is_a_hard_problem(self):
        lf = b"one\ntwo\n"
        problems, events = [], []
        L.reconcile_text_digest(problems, events, "trace.jsonl", lf, sha(lf), 999)
        self.assertEqual(len(problems), 1)
        self.assertIn("no LF/CRLF form matches", problems[0])


class TestPngAndSignature(unittest.TestCase):
    def test_png_filters_and_crc(self):
        w, h = 16, 12
        rgb = bytes((x * 31 + y * 17) % 256 for y in range(h) for x in range(w) for _ in range(3))
        for ft in range(5):
            blob = L.encode_png_rgb(rgb, w, h, level=6, filter_type=ft)
            dw, dh, got = L.decode_png_rgb(blob)
            self.assertEqual((dw, dh), (w, h))
            self.assertEqual(got, rgb)
        bad = bytearray(L.encode_png_rgb(rgb, w, h))
        bad[-5] ^= 0xFF
        with self.assertRaises(ValueError):
            L.decode_png_rgb(bytes(bad))

    def test_block_luma_signature_and_b4_diff(self):
        w = h = 8
        rgb = bytearray(w * h * 3)
        for y in range(4):
            for x in range(4):
                o = (y * w + x) * 3
                rgb[o:o + 3] = b"\x10\x20\x30"
        for y in range(h):
            for x in range(4, 8):
                o = (y * w + x) * 3
                rgb[o:o + 3] = b"\xff\xff\xff"
        sig = L.block_luma_sig(bytes(rgb), w, h)
        self.assertEqual(sig, [29, 255, 0, 255])
        self.assertEqual(L.b4_diff(sig, sig), 0.0)
        self.assertEqual(L.b4_diff(sig, [255, 0, 255, 0]), 1.0)
        # A delta of exactly 12 is NOT counted; 13 is.
        base = [100] * 32400
        at12 = [112] * 32400
        at13 = [113] * 32400
        self.assertEqual(L.b4_diff(base, at12), 0.0)
        self.assertEqual(L.b4_diff(base, at13), 1.0)

    def test_sampled_frame_stats_integer_truncated_luma(self):
        rgb = bytes([100, 150, 200]) * (L.WIDTH * L.HEIGHT)
        st = L.sampled_frame_stats(rgb, step=2)
        # (77*100 + 150*150 + 29*200) >> 8 == 36000 >> 8 == 140
        self.assertEqual(st["samples"], (L.WIDTH // 2) * (L.HEIGHT // 2))
        self.assertAlmostEqual(st["mean_luma"], 140.0, places=9)
        self.assertEqual(st["lit_ratio"], 1.0)
        # a different channel mix must follow the integer formula, not floats
        rgb2 = bytes([200, 100, 150]) * (L.WIDTH * L.HEIGHT)
        st2 = L.sampled_frame_stats(rgb2, step=2)
        expected = (77 * 200 + 150 * 100 + 29 * 150) >> 8
        self.assertAlmostEqual(st2["mean_luma"], float(expected), places=9)

    def test_pillow_luma_stats_full_frame_rounded_fixed_point(self):
        # Pillow Image.convert("L"): (19595*R + 38470*G + 7471*B + 0x8000) >> 16,
        # full frame, nonblack = L > 12, mean rounded to 3 decimals / ratio to 4.
        rgb = bytes([100, 150, 200, 0, 0, 0, 12, 12, 12, 255, 255, 255])
        st = L.pillow_luma_stats(rgb)
        # L values: 141, 0, 12 (not > 12), 255 -> mean 102.0, ratio 2/4
        self.assertEqual(st, {"mean_luma": 102.0, "nonblack_ratio": 0.5,
                              "nonblack_threshold": 12})
        # rounding tails are rounded, not truncated
        st2 = L.pillow_luma_stats(bytes([1, 0, 0, 0, 0, 0]))
        l0 = (19595 + 0x8000) >> 16  # 0 -> 0.299 rounds to 0
        self.assertEqual(st2["mean_luma"], round(l0 / 2, 3))
        self.assertEqual(st2["nonblack_ratio"], 0.0)


class TestClassification(unittest.TestCase):
    def test_language_confirm_hover_is_not_bar_drink(self):
        cats, aspects = L.classify_row("02_lang_select_confirm_hover", "lang_select_hover", None, None, "fresh")
        self.assertIn("language_select", cats)
        self.assertNotIn("bar_round", cats)
        self.assertNotIn("drink", aspects)

    def test_scope_splits_title_and_ingame_settings(self):
        cats, _ = L.classify_row("title_settings_general", None, None, None, "fresh")
        self.assertEqual(cats, ["newgame_menu_nav"])
        cats, _ = L.classify_row("ingame_settings_general", None, None, None, "continue")
        self.assertEqual(cats, ["pause_settings"])
        # an explicit in-game settings name is the pause overlay even when the
        # bundle itself is a fresh launch (agent-17 stage naming)
        cats, _ = L.classify_row("ingame_settings", None, None, None, "fresh")
        self.assertEqual(cats, ["pause_settings"])

    def test_search_bar_drink_fam_result_is_search_not_result_screen(self):
        cats, aspects = L.classify_row("search_bar_drink_fam_result", None, None, None, "continue")
        self.assertEqual(cats, ["search_branch"])
        self.assertEqual(aspects, [])

    def test_to_title_confirm_is_pause_not_title(self):
        cats, _ = L.classify_row("to_title_confirm", None, "to_title_dlg", "137_to_title_dlg_b.png", "continue")
        self.assertIn("pause_settings", cats)
        self.assertNotIn("boot_title", cats)

    def test_deception_cards_do_not_claim_skill(self):
        cats, aspects = L.classify_row("deception_cards", None, None, "144_deception_click_b.png", "continue")
        self.assertIn("pause_settings", cats)
        self.assertNotIn("skill", aspects)

    def test_bar_choose_is_search_branch_not_bar_round(self):
        cats, aspects = L.classify_row("bar_choose", None, None, "162_search_bar_choose5.png", "continue")
        self.assertIn("search_branch", cats)
        self.assertNotIn("bar_round", cats)
        self.assertNotIn("drink", aspects)

    def test_exploration_and_continue_load_map_to_search_branch(self):
        for name in ("post_round_explore", "explore_w2", "continue_load3"):
            cats, _ = L.classify_row(name, None, None, None, "continue")
            self.assertIn("search_branch", cats, name)

    def test_skill_pick_a_shot_aspect(self):
        cats, aspects = L.classify_row("turn2_pick_a_shot", None, "turn2_pick_shot", None, "fresh")
        self.assertIn("bar_round", cats)
        self.assertIn("skill", cats and aspects)

    def test_postround_pause_is_pause_not_search(self):
        cats, _ = L.classify_row("postround_pause", "post_round_pause_menu", None, "127_ingame_pause4.png", "continue")
        self.assertIn("pause_settings", cats)
        self.assertNotIn("search_branch", cats)

    def test_explore_after_settings_is_search_not_pause(self):
        cats, _ = L.classify_row("explore_after_settings", "explore_after_settings", None, None, "continue")
        self.assertIn("search_branch", cats)
        self.assertNotIn("pause_settings", cats)

    def test_fam_intro_walk_is_not_bar_round_fam(self):
        cats, aspects = L.classify_row("fam_intro_walk", "fam_soule_intro_dialogue_bar", None, "030_walk_03.png", "fresh")
        self.assertNotIn("bar_round", cats)
        self.assertNotIn("fam", aspects)

    def test_fam_rule_suggest_is_bar_round_fam(self):
        cats, aspects = L.classify_row("turn3_fam_rule_suggest", "bar_round_turn3", None, None, "fresh")
        self.assertIn("bar_round", cats)
        self.assertIn("fam", aspects)


class TestA21AdapterFixture(unittest.TestCase):
    def _build(self):
        png = solid_png(960, 540, (10, 20, 30))
        w, h, rgb = L.decode_png_rgb(png)
        sig = L.block_luma_sig(rgb, w, h)
        refs = {"ref.png": {"sig": sig, "png_sha256": "f" * 64, "png_bytes": 1}}
        root = "analysis/rev/captures/p49_verify_agent21"
        frame1 = "1" * 64
        frame2 = "2" * 64
        sha2 = "a" * 64
        recs = [
            {"schema": "dgps4.capture_trace/1", "seq": 1, "ts_utc": "2026-12-30T00:00:00.000Z",
             "type": "session_start", "exe_sha256": L.EXPECTED_EXE_SHA256,
             "game_args": "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash"},
            {"schema": "dgps4.capture_trace/1", "seq": 2, "ts_utc": "2026-12-30T00:00:01.000Z",
             "type": "input", "mode": "sendinput", "action": "click"},
            {"schema": "dgps4.capture_trace/1", "seq": 3, "ts_utc": "2026-12-30T00:00:02.000Z",
             "type": "screenshot", "file": "shots/001_stage_a.png", "png_sha256": sha(png),
             "png_bytes": len(png), "width": 960, "height": 540, "frame_sha256": frame1},
            {"schema": "dgps4.capture_trace/1", "seq": 4, "ts_utc": "2026-12-30T00:00:03.000Z",
             "type": "screenshot", "file": "shots/002_stage_b.png", "png_sha256": sha2,
             "png_bytes": 12345, "width": 960, "height": 540, "frame_sha256": frame2},
        ]
        trace_lf = ("\n".join(json.dumps(r, separators=(",", ":")) for r in recs) + "\n").encode("utf-8")
        trace_crlf = trace_lf.replace(b"\n", b"\r\n")
        from collections import Counter
        types = dict(sorted(Counter(r["type"] for r in recs).items()))
        manifest = {
            "schema": "dgps4.agent21.p49_verify/1",
            "session": {"host": "test", "exe_sha256": L.EXPECTED_EXE_SHA256,
                        "game_args": "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash",
                        "captured_utc": "2026-12-30T00:00:00Z"},
            "trace": {"file": "trace.jsonl", "sha256": sha(trace_crlf), "bytes": len(trace_crlf),
                      "record_count": len(recs), "record_type_counts": types, "input_count": 1},
            "counts": {"stages_curated": 2, "stages_matched": 2},
            "coverage": {"covered_categories": 0, "total_categories": 8},
            "stages": [
                {"stage": "stage_a", "segment": "boot_title", "state": "title", "file": "shots/001_stage_a.png",
                 "trace_seq": 1, "width": 960, "height": 540, "bytes": len(png), "sha256": sha(png),
                 "frame_sha256": frame1, "golden_ref": "ref.png", "driver_match": True, "driver_score": 0.0},
                {"stage": "stage_b_metadata", "segment": "boot_title", "state": "title", "file": "shots/002_stage_b.png",
                 "trace_seq": 2, "width": 960, "height": 540, "bytes": 12345, "sha256": sha2,
                 "frame_sha256": frame2, "golden_ref": "ref.png", "driver_match": True, "driver_score": 0.0},
            ],
            "b64_shots": [
                {"stage": "stage_a", "source_file": "shots/001_stage_a.png",
                 "b64_file": "shots_b64/01_stage_a.png.b64", "png_sha256": sha(png),
                 "png_bytes": len(png), "png_width": 960, "png_height": 540},
            ],
        }
        files = {
            f"{root}/manifest.json": (json.dumps(manifest, indent=1) + "\n").encode("utf-8"),
            f"{root}/trace.jsonl": trace_lf,
            f"{root}/shots_b64/01_stage_a.png.b64": b64_wrapped(png),
            f"{root}/shots_b64/01_stage_a.png.sha256": f"{sha(png)}  001_stage_a.png\n".encode("ascii"),
        }
        return DictTree(files), root, refs

    def test_filename_join_eol_reconcile_and_strict_metadata(self):
        tree, root, refs = self._build()
        res = L.audit_a21(tree, root, "fixture_a21", "fresh", refs)
        self.assertEqual(res["problems"], [])
        self.assertEqual(len(res["eol_reconciliation"]), 1)
        self.assertTrue(any("EOL reconciliation" in w for w in res["warnings"]))
        self.assertEqual(len(res["rows"]), 2)
        row_a, row_b = res["rows"]
        self.assertEqual(row_a["evidence_level"], "pixel")
        self.assertTrue(row_a["golden_backed"])
        self.assertTrue(row_a["trace_ok"])
        self.assertEqual(row_a["trace_seq"], 3)  # real trace record seq, not manifest shot index 1
        self.assertEqual(row_b["evidence_level"], "metadata")
        self.assertFalse(row_b["decoded"])
        self.assertFalse(row_b["golden_backed"])
        self.assertIsNone(row_b["reference_for_backing"])
        self.assertEqual(row_b["declared_golden_ref"], "ref.png")
        self.assertEqual(row_b["manifest_shot_index"], 2)
        self.assertEqual(row_b["trace_seq"], 4)
        warn = "\n".join(res["warnings"])
        self.assertIn("stages_matched=2", warn)
        self.assertIn("only 1 of 2", warn)
        self.assertIn("stage_b_metadata", warn)


class TestA33AdapterFixture(unittest.TestCase):
    def test_uncommitted_signature_rows_are_not_golden_backed(self):
        root = "analysis/rev/captures/p49_agent33"
        trace_recs = [
            {"schema": "dgps4.capture_trace/1", "seq": 1, "ts_utc": "2026-12-30T00:00:00.000Z",
             "type": "session_start", "exe_sha256": L.EXPECTED_EXE_SHA256,
             "game_args": "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash"},
            {"schema": "dgps4.capture_trace/1", "seq": 2, "ts_utc": "2026-12-30T00:00:01.000Z",
             "type": "input", "mode": "sendinput", "action": "click"},
        ]
        trace = ("\n".join(json.dumps(r, separators=(",", ":")) for r in trace_recs) + "\n").encode("utf-8")
        shot_sha = "c" * 64
        shot = {
            "index": 1, "tag": "probe_t65", "file": "shots/001_probe_t65.png",
            "png_sha256": shot_sha, "png_bytes": 31130, "width": 960, "height": 540,
            "luma": 7.4, "nonblack_pct": 5.0, "nearest": "ref.png", "nearest_score": 0.0,
            "anchor_scores": {},
        }
        summary = {
            "schema": "dgps4.p49_agent33_run_summary/1",
            "source_trace": "trace.jsonl", "source_trace_sha256": sha(trace),
            "source_trace_records": len(trace_recs), "shot_count": 1, "input_count": 1,
            "click_count": 1, "key_event_count": 0, "hold_event_count": 0,
            "all_inputs_sendinput": True, "max_shot_bytes": 31130, "total_raw_shot_bytes": 31130,
            "anchors": {}, "anchors_ok": [], "anchors_failed": [],
            "distinct_anchor_refs": [], "shots": [shot], "anchor_shot_sigs": {},
        }
        files = {
            f"{root}/run1/summary.json": (json.dumps(summary, indent=1) + "\n").encode("utf-8"),
            f"{root}/run1/trace.jsonl": trace,
            f"{root}/run1/shots.sha256": f"{shot_sha}  shots/001_probe_t65.png\n".encode("ascii"),
        }
        refs = {"ref.png": {"sig": [0] * 32400, "png_sha256": "f" * 64, "png_bytes": 1}}
        res = L.audit_a33(DictTree(files), root, "fixture_a33", "continue", refs)
        self.assertEqual(res["problems"], [])
        self.assertEqual(len(res["rows"]), 1)
        row = res["rows"][0]
        self.assertEqual(row["evidence_level"], "summary")
        self.assertFalse(row["golden_backed"])
        self.assertIsNone(row["reference_for_backing"])
        self.assertEqual(row["summary_nearest"], "ref.png")
        self.assertEqual(row["summary_nearest_score"], 0.0)


def make_refs_doc(n: int = 32) -> tuple[bytes, dict[str, dict]]:
    """Synthetic 32-ref golden dataset compatible with load_refs()."""
    blocks = L.SIG_BLOCKS
    refs_doc: dict[str, dict] = {}
    refs: dict[str, dict] = {}
    for i in range(n):
        name = f"ref{i:02d}.png"
        val = i * 8
        raw = bytes([val]) * (blocks[0] * blocks[1])
        refs_doc[name] = {
            "sig_blocks": list(blocks),
            "sig_zlib_b64": base64.b64encode(L.zlib.compress(raw)).decode("ascii"),
            "sig_sha256": sha(raw),
            "sha256": "e" * 64,
            "bytes": 1000 + i,
        }
        refs[name] = {"sig": [val] * (blocks[0] * blocks[1]), "png_sha256": "e" * 64, "png_bytes": 1000 + i}
    doc = {"block": L.BLOCK, "diff_luma": L.DIFF_LUMA, "refs": refs_doc}
    blob = (json.dumps(doc, sort_keys=True) + "\n").encode("utf-8")
    return blob, refs


class TestA26AdapterFixture(unittest.TestCase):
    def _build(self):
        refs_blob, refs = make_refs_doc()
        root = "analysis/rev/captures/p49_agent26"
        png1 = solid_png(960, 540, (0, 0, 0))
        png2 = solid_png(960, 540, (255, 255, 255))
        frame1, frame2 = "1" * 64, "2" * 64
        recs = [
            {"schema": "dgps4.capture_trace/1", "seq": 1, "ts_utc": "2026-12-30T11:46:17.125Z",
             "type": "session_start", "exe_sha256": L.EXPECTED_EXE_SHA256,
             "game_args": "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash"},
            {"schema": "dgps4.capture_trace/1", "seq": 2, "ts_utc": "2026-12-30T11:46:18.125Z",
             "type": "input", "mode": "sendinput", "action": "mouse"},
            {"schema": "dgps4.capture_trace/1", "seq": 3, "ts_utc": "2026-12-30T11:46:19.125Z",
             "type": "screenshot", "tag": "boot_wait_1", "file": "shots/001_title_continue_raw.png",
             "png_sha256": sha(png1), "png_bytes": len(png1), "width": 960, "height": 540,
             "frame_sha256": frame1},
            {"schema": "dgps4.capture_trace/1", "seq": 4, "ts_utc": "2026-12-30T11:46:20.125Z",
             "type": "screenshot", "tag": "settings_wait", "file": "shots/021_settings_raw.png",
             "png_sha256": sha(png2), "png_bytes": len(png2), "width": 960, "height": 540,
             "frame_sha256": frame2},
        ]
        trace_lf = ("\n".join(json.dumps(r, separators=(",", ":")) for r in recs) + "\n").encode("utf-8")
        trace_crlf = trace_lf.replace(b"\n", b"\r\n")
        driver_log = (json.dumps({"kind": "driver_start", "ts_utc": "2026-12-30T11:46:16.000Z"}, separators=(",", ":")) + "\n" +
                      json.dumps({"kind": "driver_end", "status": "ok"}, separators=(",", ":")) + "\n").encode("utf-8")
        driver_state = (json.dumps({"schema": "x", "status": "ok",
                                    "stages": {"boot_title": {}, "pause_settings": {}}}) + "\n").encode("utf-8")
        b64_1 = b64_wrapped(png1)
        b64_2 = b64_wrapped(png2)
        shots = [
            {
                "name": "title_continue", "segment": "boot_title", "state": "title_main_menu_continue_lit",
                "description": "title", "tag": "boot_wait_1", "file": "shots/001_title_continue_raw.png",
                "sha256": sha(png1), "bytes": len(png1), "width": 960, "height": 540,
                "stats": {"mean_luma": 0.0, "std_luma": 0.0, "lit_ratio": 0.0},
                "nearest": "ref00.png", "nearest_score": 0.0, "grid_mad": 0.0,
                "golden_reference": "ref00.png", "match": True, "top5": [],
                "order": 1, "png_name": "01_title_continue.png",
                "b64_file": "shots/01_title_continue.png.b64",
                "sha_file": "shots/01_title_continue.png.sha256",
                "b64_bytes": len(b64_1), "raw_file": "shots/001_title_continue_raw.png",
                "trace_png_sha256": sha(png1), "trace_frame_sha256": frame1, "trace_tag": "boot_wait_1",
            },
            {
                "name": "settings_general", "segment": "pause_settings", "state": "ingame_settings_general",
                "description": "settings", "tag": "settings_wait", "file": "shots/021_settings_raw.png",
                "sha256": sha(png2), "bytes": len(png2), "width": 960, "height": 540,
                "stats": {"mean_luma": 255.0, "std_luma": 0.0, "lit_ratio": 1.0},
                "nearest": "ref31.png", "nearest_score": 0.0, "grid_mad": 0.0,
                "golden_reference": None, "match": None, "top5": [],
                "order": 2, "png_name": "02_settings_general.png",
                "b64_file": "shots/02_settings_general.png.b64",
                "sha_file": "shots/02_settings_general.png.sha256",
                "b64_bytes": len(b64_2), "raw_file": "shots/021_settings_raw.png",
                "trace_png_sha256": sha(png2), "trace_frame_sha256": frame2, "trace_tag": "settings_wait",
            },
        ]
        manifest = {
            "schema": "dgps4.agent26.p49_bundle/1",
            "constants": {"exe_sha256": L.EXPECTED_EXE_SHA256, "exe_bytes": 151393064,
                          "game_args": "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash"},
            "golden_refs": {"file": "golden_refs_p02_4x4.json", "sha256": sha(refs_blob), "count": 32},
            "trace": {"file": "trace.jsonl", "sha256": sha(trace_crlf), "records": len(recs),
                      "screenshots": 2, "inputs": 1},
            "driver_log": {"file": "driver_log.jsonl", "sha256": sha(driver_log), "events": 1},
            "driver_state": {"file": "driver_state.json", "sha256": sha(driver_state),
                             "status": "ok", "stages": ["boot_title", "pause_settings"]},
            "curated_count": 2, "curated_states": 2, "distinct_frame_sha256": 2,
            "max_shot_bytes": len(png2), "total_png_bytes": len(png1) + len(png2),
            "total_b64_bytes": len(b64_1) + len(b64_2), "shots": shots,
        }
        env = {
            "schema": "dgps4.capture_env/1", "captured_utc": "2026-12-30T11:46:16.902Z",
            "host": "fixture", "exe_sha256": L.EXPECTED_EXE_SHA256, "exe_bytes": 151393064,
            "game_args": "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash",
        }
        files = {
            f"{root}/manifest.json": (json.dumps(manifest, indent=1) + "\n").encode("utf-8"),
            f"{root}/env.json": (json.dumps(env, indent=1) + "\n").encode("utf-8"),
            f"{root}/trace.jsonl": trace_lf,
            f"{root}/driver_log.jsonl": driver_log,
            f"{root}/driver_state.json": driver_state,
            f"{root}/golden_refs_p02_4x4.json": refs_blob,
            f"{root}/shots/01_title_continue.png.b64": b64_1,
            f"{root}/shots/01_title_continue.png.sha256": f"{sha(png1)}  01_title_continue.png\n".encode("ascii"),
            f"{root}/shots/02_settings_general.png.b64": b64_2,
            f"{root}/shots/02_settings_general.png.sha256": f"{sha(png2)}  02_settings_general.png\n".encode("ascii"),
        }
        return DictTree(files), root, refs

    def test_a26_audit_reconciles_eol_joins_trace_and_flags_driver_end(self):
        tree, root, refs = self._build()
        res = L.audit_a26(tree, root, "fixture_a26", "continue", refs)
        self.assertEqual(res["problems"], [])
        self.assertEqual(len(res["rows"]), 2)
        self.assertTrue(all(r["decoded"] and r["trace_ok"] for r in res["rows"]))
        self.assertTrue(all(r["evidence_level"] == "pixel" for r in res["rows"]))
        row1, row2 = res["rows"]
        self.assertTrue(row1["golden_backed"])
        self.assertEqual(row1["backing_basis"], "declared_golden")
        self.assertEqual(row1["trace_seq"], 3)  # real trace seq, not shot ordinal
        self.assertTrue(row2["golden_backed"])
        self.assertEqual(row2["backing_basis"], "nearest_golden")
        self.assertEqual(row2["reference_for_backing"], "ref31.png")
        self.assertEqual(row2["trace_seq"], 4)
        warnings = "\n".join(res["warnings"])
        self.assertIn("EOL reconciliation", warnings)
        self.assertEqual(len(res["eol_reconciliation"]), 1)  # trace only; driver_log exact LF hash? see below
        self.assertIn("driver_log.events=1", warnings)
        self.assertIn("driver_end", warnings)
        self.assertFalse(any("declared mean_luma" in w for w in res["warnings"]))


def owner37_fixture(sig_override: list[float] | None = None):
    """Minimal synthetic dgps4.p49_bundle/1 tree (one 960x540 solid shot)."""
    refs_blob, refs = make_refs_doc()
    root = "analysis/rev/captures/p49/boot_title"
    rgb = bytes((20, 40, 60)) * (L.WIDTH * L.HEIGHT)
    png = L.encode_png_rgb(rgb, L.WIDTH, L.HEIGHT, level=1)
    b64 = b64_wrapped(png)
    args = ("-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 "
            "-AllowSoftwareRendering -nosplash")
    sig = sig_override if sig_override is not None else [36.0] * 144
    stats = {"mean_luma": 36.0, "std_luma": 0.0, "lit_ratio": 1.0, "sample_step": 2}
    raw = "01_lang_select.png"
    recs = [
        {"schema": "dgps4.capture_trace/1", "seq": 1, "ts_utc": "2026-12-30T11:00:00.000Z",
         "type": "session_start", "exe_sha256": L.EXPECTED_EXE_SHA256, "game_args": args},
        {"schema": "dgps4.capture_trace/1", "seq": 2, "ts_utc": "2026-12-30T11:00:01.000Z",
         "type": "input", "action": "key", "mode": "sendinput"},
        {"schema": "dgps4.capture_trace/1", "seq": 3, "ts_utc": "2026-12-30T11:00:02.000Z",
         "type": "screenshot", "tag": "01_lang_select", "file": "shots/" + raw,
         "png_sha256": sha(png), "png_bytes": len(png), "width": 960, "height": 540,
         "frame_sha256": "f" * 64, "stats": stats, "sig": sig},
    ]
    trace_blob = ("\n".join(json.dumps(r, separators=(",", ":")) for r in recs) + "\n").encode("utf-8")
    env_blob = (json.dumps({
        "schema": "dgps4.capture_env/1", "captured_utc": "2026-12-30T11:00:00.000Z",
        "host": "fixture", "exe_sha256": L.EXPECTED_EXE_SHA256, "game_args": args,
    }, sort_keys=True) + "\n").encode("utf-8")
    scenario_blob = (json.dumps({"schema": "dgps4.capture_plan/1", "name": "fixture"},
                                sort_keys=True) + "\n").encode("utf-8")
    shot = {
        "tag": "01_lang_select", "state": "lang_select", "note": "fixture",
        "raw_name": raw, "b64_file": "shots/01_lang_select.png.b64",
        "sha256_file": "shots/01_lang_select.png.sha256",
        "png_bytes": len(png), "png_sha256": sha(png),
        "b64_bytes": len(b64), "b64_sha256": sha(b64),
        "width": 960, "height": 540, "scale": 1.0, "source_width": 960, "source_height": 540,
        "frame_sha256": "f" * 64, "pixel_sha256": sha(rgb), "stats": stats, "sig": sig,
        "trace_seq": 3, "capture_method": "screen",
    }
    manifest = {
        "schema": "dgps4.p49_bundle/1", "kind": "plan", "name": "fixture",
        "description": "fixture", "producer": "test", "capture_driver": "test",
        "exe_sha256": L.EXPECTED_EXE_SHA256, "exe_bytes": 151393064, "game_args": args,
        "fresh_userdata": True, "userdata_seed": None, "screen": [1024, 768],
        "host": "fixture", "user": "runner",
        "trace": {"file": "trace.jsonl", "bytes": len(trace_blob), "sha256": sha(trace_blob),
                  "records": 3, "screenshots_in_trace": 1},
        "env": {"file": "env.json", "bytes": len(env_blob), "sha256": sha(env_blob)},
        "scenario": {"file": "scenario.json", "bytes": len(scenario_blob), "sha256": sha(scenario_blob)},
        "provenance": None,
        "run_result": {"status": "ok", "error": None, "shots": 1, "records": 3},
        "shot_count": 1, "omitted_shot_count": 0,
        "total_png_bytes": len(png), "max_png_bytes": len(png),
        "shots": [shot], "labels": {"01_lang_select": "lang_select"},
    }
    files = {
        f"{root}/manifest.json": (json.dumps(manifest, indent=1) + "\n").encode("utf-8"),
        f"{root}/env.json": env_blob,
        f"{root}/scenario.json": scenario_blob,
        f"{root}/trace.jsonl": trace_blob,
        f"{root}/shots/01_lang_select.png.b64": b64,
        f"{root}/shots/01_lang_select.png.sha256": f"{sha(png)}  {raw}\n".encode("ascii"),
    }
    return DictTree(files), root, refs


class TestOwner37Adapter(unittest.TestCase):
    def test_grid16x9_signature(self):
        rgb = bytes((20, 40, 60)) * (L.WIDTH * L.HEIGHT)
        grid = L.grid16x9_sig(rgb)
        self.assertEqual(len(grid), 144)
        self.assertEqual(grid, [36.0] * 144)

    def test_owner_fixture_verifies_pixel_hash_stats_grid_and_trace(self):
        tree, root, refs = owner37_fixture()
        res = L.audit_owner37(tree, root, "owner_fixture", "fresh", refs)
        self.assertEqual(res["problems"], [])
        self.assertEqual(res["warnings"], [])
        self.assertEqual(len(res["rows"]), 1)
        row = res["rows"][0]
        self.assertTrue(row["decoded"] and row["trace_ok"])
        self.assertEqual(row["evidence_level"], "pixel")
        self.assertTrue(row["golden_backed"])
        self.assertEqual(row["backing_basis"], "nearest_golden")
        self.assertEqual(row["nearest_b4"], 0.0)
        self.assertTrue(row["pixel_sha256_verified"])
        self.assertTrue(row["grid16x9_verified"])
        self.assertIn("language_select", row["categories"])
        self.assertEqual(row["trace_seq"], 3)
        self.assertEqual(res["counts"]["grid16x9_verified"], 1)

    def test_owner_fixture_tampered_grid_sig_is_rejected(self):
        bad = [12.0] + [36.0] * 143
        tree, root, refs = owner37_fixture(sig_override=bad)
        res = L.audit_owner37(tree, root, "owner_fixture", "fresh", refs)
        self.assertTrue(any("16x9 grid sig mismatches" in p for p in res["problems"]),
                        res["problems"])
        self.assertFalse(res["rows"][0]["grid16x9_verified"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
