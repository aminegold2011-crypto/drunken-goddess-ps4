#!/usr/bin/env python3
"""Unit tests for agent-53 p93 extracted-canonical verifier (stdlib unittest, offline)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools/ps4/release_gate/verify_p93_extract_agent53.py"

spec = importlib.util.spec_from_file_location("verify_p93_extract_agent53", TOOL_PATH)
assert spec.loader is not None
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def _synthetic_manifest_root(root: Path, n_videos: int = 85):
    """Create 3 manifest copies + both movie copies for 85 synthetic videos."""
    videos = []
    lines = []
    total_out = 0
    for idx in range(n_videos):
        content = f"synthetic movie payload {idx:02d}".encode()
        for rel in (f"movies/movie_{idx:02d}.mp4", f"assets/video/movie_{idx:02d}.mp4"):
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content)
        sha = hashlib.sha256(content).hexdigest()
        total_out += len(content)
        lines.append(f"{idx}\ttranscode\t{('in%02d' % idx).ljust(64, '0')}\t{sha}\t{len(content)}\n")
        videos.append({
            "index": idx,
            "action": "transcode",
            "input": {"sha256": ("in%02d" % idx).ljust(64, "0")},
            "output": {"sha256": sha, "bytes": len(content), "width": 1280, "height": 720},
        })
    pack_digest = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
    doc = {
        "schema": "dgps4.prepared-movies.v1",
        "policy": "uniform720",
        "summary": {
            "inputs": n_videos,
            "outputs": n_videos,
            "passed": n_videos,
            "failed": 0,
            "input_bytes": 484012981,
            "output_bytes": total_out,
            "output_resolutions": {"1280x720": n_videos},
            "pack_digest_sha256": pack_digest,
        },
        "videos": videos,
    }
    raw = (json.dumps(doc, indent=1) + "\n").encode("utf-8")
    for rel in mod.MANIFEST_COPIES:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
    return {
        "raw": raw,
        "sha": hashlib.sha256(raw).hexdigest(),
        "pack_digest": pack_digest,
        "total_out": total_out,
    }


class ExtractVerifierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="a53_p93_extract_unittest_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_token_scan_counts_nul_wrapped_shader_and_host_tokens(self):
        data = b"xxC:/host\x00yy/app0/assets/shaders\x00zz/app0/assets/shaders-not-nul"
        scan = mod.token_scan(data)
        self.assertEqual(scan["host_token_count"], 1)
        self.assertEqual(scan["shader_token_nul_count"], 1)
        self.assertEqual(scan["shader_token_any_count"], 2)

    def test_verify_manifest_semantics_and_pack_digest_recompute(self):
        meta = _synthetic_manifest_root(self.tmp)
        orig = (mod.MANIFEST_SHA, mod.MANIFEST_BYTES, mod.MANIFEST_PACK_DIGEST, mod.MANIFEST_OUTPUT_BYTES)
        try:
            mod.MANIFEST_SHA = meta["sha"]
            mod.MANIFEST_BYTES = len(meta["raw"])
            mod.MANIFEST_PACK_DIGEST = meta["pack_digest"]
            mod.MANIFEST_OUTPUT_BYTES = meta["total_out"]
            checks, blockers = [], []
            res = mod.verify_manifest(self.tmp, checks, blockers)
        finally:
            (mod.MANIFEST_SHA, mod.MANIFEST_BYTES, mod.MANIFEST_PACK_DIGEST, mod.MANIFEST_OUTPUT_BYTES) = orig
        self.assertEqual(res["videos_checked"], 170)
        self.assertEqual(res["semantic"]["problems"], [])
        self.assertEqual(blockers, [])

    def test_verify_manifest_flags_wrong_resolution_and_missing_movie(self):
        meta = _synthetic_manifest_root(self.tmp)
        # break one movie copy and one resolution in all 3 manifest copies
        (self.tmp / "movies/movie_07.mp4").write_bytes(b"corrupted")
        for rel in mod.MANIFEST_COPIES:
            p = self.tmp / rel
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["videos"][3]["output"]["width"] = 1920
            raw = json.dumps(doc, indent=1) + "\n"
            p.write_text(raw, encoding="utf-8")
            meta["raw"] = raw.encode()
        orig = (mod.MANIFEST_SHA, mod.MANIFEST_BYTES, mod.MANIFEST_PACK_DIGEST, mod.MANIFEST_OUTPUT_BYTES)
        try:
            mod.MANIFEST_SHA = hashlib.sha256(meta["raw"]).hexdigest()
            mod.MANIFEST_BYTES = len(meta["raw"])
            mod.MANIFEST_PACK_DIGEST = meta["pack_digest"]
            mod.MANIFEST_OUTPUT_BYTES = meta["total_out"]
            checks, blockers = [], []
            res = mod.verify_manifest(self.tmp, checks, blockers)
        finally:
            (mod.MANIFEST_SHA, mod.MANIFEST_BYTES, mod.MANIFEST_PACK_DIGEST, mod.MANIFEST_OUTPUT_BYTES) = orig
        problems = res["semantic"]["problems"]
        self.assertTrue(any("1280x720" in p for p in problems), problems)
        self.assertTrue(any("mismatching manifest" in p for p in problems), problems)
        self.assertTrue(blockers)

    def test_verify_bundle_packs_entries_loose_and_negative_controls(self):
        import zlib as _zlib
        root = self.tmp / "bundle"
        (root / "assets/packs").mkdir(parents=True)
        (root / "assets/video").mkdir(parents=True)
        raw_a = b"alpha-entry-payload"
        comp_b = _zlib.compress(b"beta-entry-payload" * 10)
        pack_bytes = raw_a + b"\x00" * 16 + comp_b
        pack_sha = hashlib.sha256(pack_bytes).hexdigest()
        (root / "assets/packs/core.dgpack").write_bytes(pack_bytes)
        loose = b"synthetic loose movie"
        (root / "assets/video/movie_00.mp4").write_bytes(loose)
        doc = {
            "schema": "dg.asset-manifest/1",
            "game_id": "drunken-goddess-reflux",
            "build_id": "game-bundle-v2",
            "asset_root": "/app0/assets",
            "packs": [{"id": "core", "path": "packs/core.dgpack", "bytes": len(pack_bytes), "sha256": pack_sha}],
            "entries": [
                {"path": "a", "storage": "pack", "pack": "core", "offset": 0, "size": len(raw_a), "raw_size": len(raw_a), "codec": "none", "sha256": hashlib.sha256(raw_a).hexdigest()},
                {"path": "b", "storage": "pack", "pack": "core", "offset": len(raw_a) + 16, "size": len(comp_b), "raw_size": 180, "codec": "zlib", "sha256": hashlib.sha256(b"beta-entry-payload" * 10).hexdigest()},
                {"path": "video/movie_00.mp4", "storage": "loose", "size": len(loose), "sha256": hashlib.sha256(loose).hexdigest()},
            ],
        }
        raw = (json.dumps(doc, indent=1) + "\n").encode()
        (root / "assets/manifest.json").write_bytes(raw)
        names = ("BUNDLE_MANIFEST_SHA", "BUNDLE_MANIFEST_BYTES", "BUNDLE_PACK_COUNT", "BUNDLE_PACK_BYTES",
                 "BUNDLE_ENTRY_COUNT", "BUNDLE_PACK_ENTRIES", "BUNDLE_LOOSE_ENTRIES", "BUNDLE_LOOSE_BYTES", "BUNDLE_PACK_PINS")
        orig = {n: getattr(mod, n) for n in names}
        try:
            mod.BUNDLE_MANIFEST_SHA = hashlib.sha256(raw).hexdigest()
            mod.BUNDLE_MANIFEST_BYTES = len(raw)
            mod.BUNDLE_PACK_COUNT = 1
            mod.BUNDLE_PACK_BYTES = len(pack_bytes)
            mod.BUNDLE_ENTRY_COUNT = 3
            mod.BUNDLE_PACK_ENTRIES = 2
            mod.BUNDLE_LOOSE_ENTRIES = 1
            mod.BUNDLE_LOOSE_BYTES = len(loose)
            mod.BUNDLE_PACK_PINS = {"core": ("packs/core.dgpack", len(pack_bytes), pack_sha)}
            checks, blockers = [], []
            res = mod.verify_bundle(root, checks, blockers)
            self.assertEqual(blockers, [], checks)
            self.assertEqual(res["pack_entries_verified"], 2)
            self.assertEqual(res["loose_entries_verified"], 1)
            # negative: corrupt loose file
            (root / "assets/video/movie_00.mp4").write_bytes(b"corrupted loose")
            checks, blockers = [], []
            res = mod.verify_bundle(root, checks, blockers)
            self.assertTrue(res["loose_problems"])
            self.assertTrue(blockers)
        finally:
            for n, v in orig.items():
                setattr(mod, n, v)

    def test_verify_extract_empty_root_fails_closed(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        res = mod.verify_extract(empty)
        self.assertFalse(res["ok"])
        self.assertEqual(res["verdict"], "FAIL")
        self.assertGreater(res["summary"]["failed"], 0)
        self.assertTrue(any("boot:" in b for b in res["blockers"]))


if __name__ == "__main__":
    unittest.main()
