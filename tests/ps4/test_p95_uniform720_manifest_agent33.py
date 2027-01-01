"""Unit tests for agent-33 p95 helper uniform720 prepared-movies manifest verifier."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "ps4" / "p95" / "agent33" / "verify_uniform720_manifest.py"


def load_module():
    spec = importlib.util.spec_from_file_location("p95_uniform720_a33", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["p95_uniform720_a33"] = mod
    spec.loader.exec_module(mod)
    return mod


mod = load_module()


def synthetic_manifest(**overrides):
    videos = []
    for i in range(mod.ENTRIES):
        videos.append({
            "index": i, "action": "transcode", "ok": True, "errors": [],
            "input": {"sha256": f"{i:064x}", "bytes": 1},
            "output": {"sha256": f"{i + 1000:064x}", "bytes": 2},
        })
    data = {
        "schema": mod.SCHEMA,
        "policy": mod.POLICY,
        "summary": {
            "inputs": 85, "outputs": 85, "passed": 85, "failed": 0, "escalated": 0,
            "output_resolutions": {"1280x720": 85},
            "output_video_profiles": {"High@L4.0": 85},
            "output_bytes": mod.OUTPUT_BYTES, "input_bytes": mod.INPUT_BYTES,
            "pack_digest_sha256": mod.PACK_DIGEST,
        },
        "videos": videos,
    }
    data.update(overrides)
    return data


class Uniform720ManifestTests(unittest.TestCase):
    def test_synthetic_manifest_fails_only_byte_and_digest_checks(self):
        res = mod.verify(synthetic_manifest())
        failed = {c["id"] for c in res["checks"] if not c["ok"]}
        self.assertIn("entry_byte_sums", failed)
        self.assertIn("pack_digest_recomputed", failed)
        self.assertIn("schema", {c["id"] for c in res["checks"] if c["ok"]})
        self.assertFalse(res["ok"])

    def test_wrong_policy_fails(self):
        res = mod.verify(synthetic_manifest(policy="action_policy"))
        self.assertIn("policy", {c["id"] for c in res["checks"] if not c["ok"]})

    def test_main_writes_json_and_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mf = root / "m.json"
            mf.write_text(json.dumps(synthetic_manifest()), encoding="utf-8")
            out = root / "out.json"
            rc = mod.main([str(mf), "--expect-raw-sha256", "0" * 64,
                           "--json-out", str(out)])
            self.assertEqual(rc, 1)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertIn("raw_sha256_matches_expected", data)
            self.assertFalse(data["raw_sha256_matches_expected"])
            self.assertEqual(data["manifest"]["bytes"], mf.stat().st_size)

    def test_missing_file_returns_2(self):
        with tempfile.TemporaryDirectory() as td:
            rc = mod.main([str(Path(td) / "absent.json")])
            self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
