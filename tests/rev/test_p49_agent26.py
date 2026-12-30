#!/usr/bin/env python3
"""Offline tests for the agent-26 p49 text-only capture bundle and tools.

Pure stdlib.  Run from the repo root:

    python -m unittest tests.rev.test_p49_agent26 -v

or directly:

    python tests/rev/test_p49_agent26.py
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools" / "rev" / "capture"
BUNDLE = ROOT / "analysis" / "rev" / "captures" / "p49_agent26"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import p49_agent26_verify as V  # noqa: E402


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class VerifierSelfTests(unittest.TestCase):
    def test_verifier_self_test(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = V.self_test()
        self.assertEqual(rc, 0)
        out = buf.getvalue().strip().splitlines()[-1]
        obj = json.loads(out)
        self.assertEqual(obj["self_test"], "ok")
        self.assertEqual(obj["sig_blocks"], 240 * 135)

    def test_block_sig_diff_math(self):
        w, h = 64, 36
        rgb = bytes([0, 0, 0] * (w * h))
        sig = V.block_sig(rgb, w, h)
        self.assertEqual(len(sig), (w // 4) * (h // 4))
        self.assertEqual(V.sig_diff(sig, sig), 0.0)
        bright = [min(255, v + 13) for v in sig]
        self.assertEqual(V.sig_diff(sig, bright), 1.0)
        self.assertEqual(V.sig_diff(sig, [min(255, v + 12) for v in sig]), 0.0)


@unittest.skipUnless((BUNDLE / "manifest.json").exists(), "committed bundle not present")
class CommittedBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((BUNDLE / "manifest.json").read_text(encoding="utf-8"))
        cls.res = V.verify_bundle(BUNDLE)

    def test_bundle_verifies_ok(self):
        self.assertTrue(self.res["ok"], self.res["errors"][:5])
        self.assertEqual(self.res["errors"], [])

    def test_bundle_curation_counts(self):
        self.assertGreaterEqual(self.res["curated_count"], 6)
        self.assertGreaterEqual(self.res["distinct_states"], 6)
        self.assertEqual(self.res["distinct_frame_sha256"], self.res["curated_count"])
        self.assertLessEqual(self.res["max_shot_bytes"], 1048576)

    def test_required_states_present(self):
        st = set(self.res["states"])
        for want in V.REQUIRED_STATES:
            self.assertIn(want, st)

    def test_golden_refs_32(self):
        refs = V.load_refs(BUNDLE)
        self.assertEqual(len(refs), 32)
        for name, sig in refs.items():
            self.assertEqual(len(sig), 240 * 135, name)

    def test_trace_hashes_match_manifest(self):
        trace = (BUNDLE / "trace.jsonl").read_bytes()
        self.assertEqual(hashlib.sha256(trace).hexdigest(), self.manifest["trace"]["sha256"])
        recs = [json.loads(l) for l in trace.decode("utf-8").splitlines() if l.strip()]
        self.assertEqual(len(recs), self.manifest["trace"]["records"])
        modes = {r.get("mode") for r in recs if r.get("type") == "input"}
        self.assertEqual(modes, {"sendinput"})

    def test_no_raw_png_in_bundle(self):
        bad = [p.name for p in BUNDLE.rglob("*") if p.is_file() and p.suffix.lower() in (".png", ".sav")]
        self.assertEqual(bad, [])

    def test_verification_json_matches_tools(self):
        vp = BUNDLE / "verification.json"
        self.assertTrue(vp.exists(), "run verify --write-verification")
        saved = json.loads(vp.read_text(encoding="utf-8"))
        self.assertTrue(saved.get("ok"))
        self.assertEqual(saved.get("manifest_sha256"), sha256_file(BUNDLE / "manifest.json"))
        self.assertEqual(saved.get("errors"), [])

    def _tamper_copy(self, td: str) -> Path:
        dst = Path(td) / "bundle"
        shutil.copytree(BUNDLE, dst)
        return dst

    def test_tamper_b64_shot_detected(self):
        with tempfile.TemporaryDirectory() as td:
            dst = self._tamper_copy(td)
            b64 = dst / self.manifest["shots"][0]["b64_file"]
            txt = b64.read_text(encoding="ascii")
            idx = len(txt) // 2
            repl = "A" if txt[idx] != "A" else "B"
            b64.write_text(txt[:idx] + repl + txt[idx + 1:], encoding="ascii", newline="\n")
            res = V.verify_bundle(dst)
            self.assertFalse(res["ok"])
            self.assertTrue(any(self.manifest["shots"][0]["name"] in e for e in res["errors"]), res["errors"])

    def test_tamper_raw_png_detected(self):
        with tempfile.TemporaryDirectory() as td:
            dst = self._tamper_copy(td)
            (dst / "shots" / "sneaky.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            res = V.verify_bundle(dst)
            self.assertFalse(res["ok"])
            failed = {c["check"] for c in res["checks"] if not c["ok"]}
            self.assertIn("no_raw_or_binary_assets", failed)

    def test_tamper_trace_detected(self):
        with tempfile.TemporaryDirectory() as td:
            dst = self._tamper_copy(td)
            with (dst / "trace.jsonl").open("a", encoding="utf-8") as f:
                f.write('{"type":"marker","note":"injected"}\n')
            res = V.verify_bundle(dst)
            self.assertFalse(res["ok"])
            failed = {c["check"] for c in res["checks"] if not c["ok"]}
            self.assertIn("trace_sha256", failed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
