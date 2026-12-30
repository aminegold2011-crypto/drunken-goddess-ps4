#!/usr/bin/env python3
"""Offline tests for the p49 agent-13 helper slice.

Covers (no original exe, no raw PNGs, no seed saves required):
  * driver + bundle-tool self-tests;
  * driver/bundle anchor-spec parity (thresholds, allowed golden refs);
  * the committed text-only evidence bundle under
    analysis/rev/captures/p49_agent13: manifest/LF/UTF-8 hygiene, every
    screenshot <= 1 MiB in the trace metadata, >= 60 real shots, input audit
    (sendinput only), 17/17 anchors recomputed offline from the embedded 4x4
    block-luma signatures against refs_p02_4x4.json, post-round autosave growth;
  * tamper rejection: a flipped byte in trace.jsonl / anchors.json /
    summary.json / refs must fail the independent verifier.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DRIVER = ROOT / "tools" / "rev" / "capture" / "p49_agent13_continue.py"
BUNDLE_TOOL = ROOT / "tools" / "rev" / "capture" / "p49_agent13_bundle.py"
BUNDLE = ROOT / "analysis" / "rev" / "captures" / "p49_agent13"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestP49Agent13(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.drv = load_module("p49_agent13_continue", DRIVER)
        cls.bnd = load_module("p49_agent13_bundle", BUNDLE_TOOL)

    def test_tool_self_tests_pass(self):
        for tool in (DRIVER, BUNDLE_TOOL):
            r = subprocess.run([sys.executable, str(tool), "--self-test"],
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, f"{tool.name}: {r.stdout}\n{r.stderr}")
            self.assertIn("self-test ok", r.stdout)

    def test_anchor_specs_in_sync(self):
        self.assertEqual(self.drv.ANCHOR_SPECS, self.bnd.ANCHOR_SPECS)
        self.assertEqual(len(self.drv.REQUIRED_ANCHORS), 17)
        # Threshold calibration documented in both tools.
        self.assertEqual(self.drv.ANCHOR_SPECS["post_round_explore"][1], 0.25)
        self.assertEqual(self.drv.ANCHOR_SPECS["final_explore"][1], 0.25)

    def test_bundle_exists_and_verifies_offline(self):
        self.assertTrue((BUNDLE / "manifest.json").is_file(), "bundle not published")
        rep = self.bnd.verify_bundle(BUNDLE)
        self.assertTrue(rep["ok"], rep["problems"][:10])
        self.assertEqual(len(rep["runs"]), 1)
        run = rep["runs"][0]
        self.assertEqual(run["status"], "ok", run)
        self.assertTrue(run["full_run_ok"], run)
        self.assertTrue(run["post_round_autosave"], run)
        self.assertGreaterEqual(run["shot_count"], 60)
        self.assertEqual(run["anchors_missing"], [])
        self.assertEqual(len(run["anchors_ok"]), 17)
        self.assertEqual(run["anchors_recomputed_offline"], 17)

    def test_bundle_hygiene_and_shots(self):
        man = json.loads((BUNDLE / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(man["schema"], "dgps4.p49_agent13_bundle/1")
        total = 0
        for f in man["files"]:
            p = BUNDLE / f["path"]
            data = p.read_bytes()
            total += len(data)
            self.assertNotIn(b"\r\n", data, f["path"])
            data.decode("utf-8", errors="strict")
            self.assertNotIn(p.suffix.lower(), self.bnd.FORBIDDEN_SUFFIXES, f["path"])
        self.assertEqual(total, man["total_bytes"])
        self.assertLess(total, 4 * 1024 * 1024, "bundle should stay compact (<4 MiB)")
        summary = json.loads((BUNDLE / "run1" / "summary.json").read_text(encoding="utf-8"))
        self.assertLessEqual(summary["max_shot_bytes"], 1048576)
        self.assertEqual(list(summary["input_modes"].keys()), ["sendinput"])
        self.assertGreater(summary["save_growth"]["game_post"], 2190)
        self.assertNotEqual(summary["save_growth"]["game_post_sha256"],
                            self.drv.EXPECTED_SEED_GAME_SHA256)
        # Brief-screen coverage is reported honestly (no covered flag without ok anchors).
        for c in summary["coverage"]:
            if c["covered"]:
                self.assertTrue(c["evidence"])
                for e in c["evidence"]:
                    self.assertTrue(e["ok"], c["screen"])
        covered = {c["screen"] for c in summary["coverage"] if c["covered"]}
        for need in ("boot_to_title", "bar_round_drink", "result_screen",
                     "pause_settings", "search_branch"):
            self.assertIn(need, covered)

    def test_tamper_rejected(self):
        if not (BUNDLE / "manifest.json").is_file():
            self.skipTest("bundle not published yet")
        for rel in ("run1/trace.jsonl", "run1/anchors.json", "run1/summary.json",
                    "refs_p02_4x4.json"):
            with tempfile.TemporaryDirectory() as td:
                dst = Path(td) / "b"
                shutil.copytree(BUNDLE, dst)
                target = dst / rel
                if rel == "run1/summary.json":
                    # Change a field the manifest pins; manifest mismatch must fail.
                    txt = target.read_text(encoding="utf-8").replace('"shot_count":', '"shot_count_":', 1)
                    target.write_text(txt, encoding="utf-8", newline="\n")
                else:
                    raw = bytearray(target.read_bytes())
                    raw[len(raw) // 2] ^= 0x01
                    target.write_bytes(bytes(raw))
                rep = self.bnd.verify_bundle(dst)
                self.assertFalse(rep["ok"], f"tamper in {rel} was accepted")

    def test_recompute_anchor_scores_from_text_only(self):
        """Recompute all 17 anchor results from embedded sigs + refs only."""
        anchors = json.loads((BUNDLE / "run1" / "anchors.json").read_text(encoding="utf-8"))
        refs_doc = json.loads((BUNDLE / "refs_p02_4x4.json").read_text(encoding="utf-8"))
        refs = self.bnd.load_refs(BUNDLE / "refs_p02_4x4.json")[1]
        self.assertEqual(anchors["specs"],
                         {k: {"allowed": v[0], "threshold": v[1]}
                          for k, v in self.bnd.ANCHOR_SPECS.items()})
        for anc, ev in anchors["anchors"].items():
            self.assertTrue(ev["ok"], anc)
            raw_sig = self.bnd.zlib.decompress(self.bnd.base64.b64decode(ev["sig_zlib_b64"]))
            re_ev = self.bnd.anchor_eval(list(raw_sig), refs, anc)
            self.assertEqual(re_ev["ok"], ev["ok"], anc)
            self.assertEqual(re_ev["best_ref"], ev["best_ref"], anc)
            self.assertAlmostEqual(re_ev["best_score"], ev["best_score"], places=6)
            self.assertIn(ev["best_ref"], refs_doc["refs"], anc)


if __name__ == "__main__":
    unittest.main()
