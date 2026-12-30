"""Offline tests for agent-53 p49 capture tools + committed text evidence bundle.

No original game files, PNGs or golden refs are required: every committed shot is
stored as base64 text and verified by SHA-256 against manifest.json + trace.jsonl.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAP = ROOT / "tools" / "rev" / "capture"
BUNDLE = ROOT / "analysis" / "rev" / "captures" / "p49_agent53"
PLAN = CAP / "p49_agent53_plan.py"
PKG = CAP / "p49_agent53_package.py"
CURATION = CAP / "p49_agent53_curation.json"
LAUNCH = CAP / "p49_agent53_launch.ps1"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class P49Agent53ToolsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pkg = load_module("p49_agent53_package", PKG)
        cls.manifest = json.loads((BUNDLE / "manifest.json").read_text(encoding="utf-8"))
        cls.trace = [json.loads(l) for l in (BUNDLE / "trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    def test_plan_runner_self_test(self):
        r = subprocess.run([sys.executable, str(PLAN), "--self-test"], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SELFTEST PASS p49_agent53_plan.py", r.stdout)

    def test_package_self_test(self):
        r = subprocess.run([sys.executable, str(PKG), "--self-test"], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SELFTEST PASS p49_agent53_package.py", r.stdout)

    def test_committed_bundle_verifies(self):
        errs = self.pkg.verify_bundle(BUNDLE)
        self.assertEqual(errs, [], errs)

    def test_manifest_header(self):
        m = self.manifest
        self.assertEqual(m["schema"], "p49_agent53.bundle/1")
        self.assertEqual(m["task"], "p49")
        self.assertEqual(m["agent"], 53)
        self.assertEqual(m["role"], "helper")
        self.assertEqual(len(m["curated"]), 34)
        self.assertEqual(len(m["all_shots"]), 215)
        exe = m["run"]["env"]
        self.assertEqual(exe["exe_sha256"], "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082")
        self.assertEqual(exe["exe_bytes"], 151393064)
        self.assertEqual(exe["game_args"], "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash")
        self.assertLessEqual(m["run"]["shots_max_bytes"], 1048576)

    def test_curated_shots_decode_exactly_and_cover_required_screens(self):
        m = self.manifest
        cats = set()
        for c in m["curated"]:
            raw = base64.b64decode((BUNDLE / c["file"]).read_bytes())
            self.assertEqual(len(raw), c["bytes"])
            self.assertLessEqual(len(raw), 1048576)
            self.assertEqual(sha256(raw), c["sha256"])
            self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertEqual((c["width"], c["height"]), (960, 540))
            sidecar = (BUNDLE / c["sha256_file"]).read_text(encoding="utf-8")
            self.assertEqual(sidecar, f"{c['sha256']}  {c['name']}.png\n")
            cats.add(c["category"])
        for needed in ("boot", "first_run", "title", "menu", "new_game", "cutscene",
                       "fam", "bar", "result", "pause", "continue", "deck", "explore", "search"):
            self.assertIn(needed, cats)
        self.assertEqual(len({c["name"] for c in m["curated"]}), 34)
        self.assertEqual(len({c["source_shot"] for c in m["curated"]}), 34)

    def test_curation_file_matches_manifest(self):
        raw = CURATION.read_bytes()
        self.assertEqual(sha256(raw), self.manifest["selection"]["sha256"])
        entries = json.loads(raw.decode("utf-8"))["entries"]
        self.assertEqual([e["name"] for e in entries], [c["name"] for c in self.manifest["curated"]])
        self.assertEqual([e["source"] for e in entries], [c["source_shot"] for c in self.manifest["curated"]])

    def test_trace_is_real_and_pins_all_shots(self):
        m = self.manifest
        tb = (BUNDLE / "trace.jsonl").read_bytes()
        self.assertNotIn(b"\r", tb)
        self.assertEqual(sha256(tb), m["run"]["source_trace"]["lf_sha256"])
        self.assertEqual(len(tb), m["run"]["source_trace"]["lf_bytes"])
        recs = self.trace
        self.assertEqual(len(recs), 1487)
        types = Counter(r["type"] for r in recs)
        self.assertEqual(dict(types), m["run"]["source_trace"]["record_types"])
        self.assertEqual(types["screenshot"], 215)
        self.assertEqual(types["input"], 158)
        self.assertEqual(types["ctl_step"], 375)
        shots = {s["shot"]: s for s in m["all_shots"]}
        seen = set()
        for r in recs:
            if r["type"] == "screenshot":
                name = Path(r["file"]).name
                self.assertEqual(r["png_sha256"], shots[name]["sha256"])
                self.assertEqual(r["png_bytes"], shots[name]["bytes"])
                seen.add(name)
            if r["type"] == "input":
                self.assertIn(r.get("mode"), ("sendinput", "postmessage", "both", "auto"))
        self.assertEqual(seen, set(shots))
        self.assertEqual(recs[0]["ts_utc"], "2026-12-30T10:36:36.481Z")
        self.assertEqual(recs[-1]["ts_utc"], "2026-12-30T12:07:16.080Z")
        self.assertEqual(recs[-1]["type"], "process_terminated")
        self.assertEqual(recs[0]["exe_sha256"], m["run"]["env"]["exe_sha256"])

    def test_plan_log_and_plans_are_pinned(self):
        m = self.manifest
        pl = (BUNDLE / "plan_log.jsonl").read_bytes()
        self.assertNotIn(b"\r", pl)
        self.assertEqual(sha256(pl), m["run"]["plan_log"]["lf_sha256"])
        recs = [json.loads(l) for l in pl.decode("utf-8").splitlines() if l.strip()]
        self.assertEqual(len(recs), m["run"]["plan_log"]["records"])
        plans = json.loads((BUNDLE / "plans.json").read_text(encoding="utf-8"))
        self.assertEqual(plans["count"], 46)
        self.assertEqual(plans["steps_total"], 263)
        self.assertEqual(m["run"]["plans"], {"count": 46, "steps_total": 263})
        self.assertEqual([p["order"] for p in plans["plans"]], list(range(1, 47)))
        self.assertTrue(all(isinstance(p["steps"], list) and p["steps"] for p in plans["plans"]))

    def test_bundle_is_text_only_and_digests_match(self):
        forbidden = self.pkg.FORBIDDEN_SUFFIXES
        allowed = {".json", ".jsonl", ".b64", ".sha256", ".md", ".txt"}
        for p in BUNDLE.rglob("*"):
            if p.is_file():
                self.assertNotIn(p.suffix.lower(), forbidden, str(p))
                self.assertIn(p.suffix.lower(), allowed, str(p))
        m = self.manifest
        for rel, info in m["files"].items():
            data = (BUNDLE / rel).read_bytes()
            self.assertEqual(len(data), info["bytes"], rel)
            self.assertEqual(sha256(data), info["sha256"], rel)

    def test_missing_source_rejected_by_packager(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_text(json.dumps({"entries": [{"name": "x", "source": "nope.png"}]}), encoding="utf-8")
            with tempfile.TemporaryDirectory() as out:
                (Path(out) / "shots").mkdir()
                (Path(out) / "shots" / "001_a.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
                with self.assertRaises(ValueError):
                    self.pkg.package_bundle(out, Path(td) / "b", bad)

    def test_launcher_checks_exe_hash_and_p02_harness(self):
        txt = LAUNCH.read_text(encoding="utf-8")
        self.assertIn("9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082", txt)
        self.assertIn("-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash", txt)
        self.assertIn("run_in_session.ps1", txt)
        self.assertIn("dg_capture_interactive.py", txt)
        self.assertIn("CheckOnly", txt)


if __name__ == "__main__":
    unittest.main()
