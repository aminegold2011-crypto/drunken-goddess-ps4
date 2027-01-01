#!/usr/bin/env python3
"""Tests for tools/assets/check_movie_pins.py (task fix09).

Run from the repository root:

    python tests/assets/test_check_movie_pins.py -v

The checker is pure Python/offline.  Most tests build a small fixture tree by
copying only the files the checker reads (canonical manifest/fragments, the 11
fragment files recorded in bundle_lock.json, bundle metadata, release-gap
artifacts and the active docs) into a temporary directory and then mutate one
pin at a time to prove the checker rejects stale/drifted values.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
if str(TOOLS_ASSETS) not in sys.path:
    sys.path.insert(0, str(TOOLS_ASSETS))

import check_movie_pins as cmp  # noqa: E402

OLD_X10_BYTES = 60170
OLD_X10_SHA256 = "7feb5f9410ec2d4902cef6bd00dc90c6f490ec56715912bfe8fc6ad6540f3f32"
OLD_X11_SHA256 = "b1655f489a84e6f487a9ac3ec8bd10e785208531e45eeff5046c1542a435d60b"
OLD_LOCK_SHA256 = "21a572d85ce42754ca03328aee855e018250392806a11a723e7b18469e4a64a5"
OLD_MANIFEST_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"


def fixture_relpaths() -> list[str]:
    rels = {
        cmp.MANIFEST_REL,
        cmp.FRAGMENT_REL,
        cmp.FRAGMENT_ALT_REL,
        cmp.SOURCE_MANIFEST_REL,
        "analysis/bundle/README.md",
        "analysis/bundle/bundle_lock.json",
        "analysis/bundle/bundle_report.json",
        "analysis/bundle/budget_report.json",
        "analysis/bundle/budget_report.md",
        "analysis/bundle/manifest.json",
        "analysis/bundle/sha256_index.json",
        "analysis/bundle/SHA256SUMS",
        "analysis/release_gaps.json",
        "docs/RELEASE_GAPS.md",
        "docs/architecture/video_runtime.md",
        "docs/ps4/asset_pipeline.md",
        "docs/ps4/bundle_build.md",
        "docs/ps4/movie_preparation.md",
        "scripts/ps4/package_full.py",
    }
    lock = json.loads((REPO_ROOT / "analysis/bundle/bundle_lock.json").read_text(encoding="utf-8"))
    rels.update(fr["fragment"] for fr in lock["fragments"])
    gaps = json.loads((REPO_ROOT / "analysis/release_gaps.json").read_text(encoding="utf-8"))
    rels.update(a["path"] for a in gaps["artifacts"])
    missing = sorted(r for r in rels if not (REPO_ROOT / r).is_file())
    if missing:
        raise AssertionError(f"fixture files missing in repo: {missing}")
    return sorted(rels)


class CheckMoviePinsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._relpaths = fixture_relpaths()
        cls._pristine = Path(tempfile.mkdtemp(prefix="fix09_pins_pristine_"))
        for rel in cls._relpaths:
            dst = cls._pristine / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / rel, dst)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls._pristine, ignore_errors=True)

    def setUp(self) -> None:
        self._tmp = Path(tempfile.mkdtemp(prefix="fix09_pins_case_"))
        self.root = self._tmp / "repo"
        shutil.copytree(self._pristine, self.root)

    def tearDown(self) -> None:
        shutil.rmtree(self._tmp, ignore_errors=True)

    # -- helpers ---------------------------------------------------------
    def _read(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8")

    def _write(self, rel: str, text: str) -> None:
        (self.root / rel).write_bytes(text.encode("utf-8"))

    def _edit_json(self, rel: str, fn) -> None:
        p = self.root / rel
        doc = json.loads(p.read_text(encoding="utf-8"))
        fn(doc)
        p.write_bytes((json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8"))

    def _assert_fails(self, *needles: str) -> list[str]:
        result = cmp.run_checks(self.root)
        self.assertFalse(result["passed"], "checker unexpectedly passed")
        errors = result["errors"]
        for needle in needles:
            self.assertTrue(
                any(needle in e for e in errors),
                f"expected error containing {needle!r}; got {errors[:8]}",
            )
        return errors

    # -- tests -----------------------------------------------------------
    def test_repo_pins_pass(self) -> None:
        result = cmp.run_checks(REPO_ROOT)
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["passed"])
        self.assertGreater(result["checks"], 5000)

    def test_fixture_copy_passes(self) -> None:
        result = cmp.run_checks(self.root)
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["passed"])

    def test_rejects_stale_x10_bundle_lock_pin(self) -> None:
        def mutate(doc):
            for fr in doc["fragments"]:
                if fr["id"] == "x10":
                    fr["bytes"] = OLD_X10_BYTES
                    fr["sha256"] = OLD_X10_SHA256
        self._edit_json("analysis/bundle/bundle_lock.json", mutate)
        self._assert_fails("bundle_lock.json x10", "stale token '60170'")

    def test_rejects_stale_x10_budget_report_pin(self) -> None:
        def mutate(doc):
            for fr in doc["fragments"]:
                if fr["id"] == "x10":
                    fr["fragment_bytes"] = OLD_X10_BYTES
                    fr["fragment_sha256"] = OLD_X10_SHA256
        self._edit_json("analysis/bundle/budget_report.json", mutate)
        self._assert_fails("budget_report.json x10", "stale token '60170'")

    def test_rejects_stale_x10_bundle_report_pin(self) -> None:
        def mutate(doc):
            for fr in doc["fragments"]:
                if fr["id"] == "x10":
                    fr["fragment_bytes"] = OLD_X10_BYTES
                    fr["fragment_sha256"] = OLD_X10_SHA256
        self._edit_json("analysis/bundle/bundle_report.json", mutate)
        self._assert_fails("bundle_report.json x10")

    def test_rejects_stale_x11_pin(self) -> None:
        def mutate(doc):
            for fr in doc["fragments"]:
                if fr["id"] == "x11":
                    fr["sha256"] = OLD_X11_SHA256
        self._edit_json("analysis/bundle/bundle_lock.json", mutate)
        self._assert_fails("bundle_lock.json x11")

    def test_rejects_stale_budget_report_md_row(self) -> None:
        p = self.root / "analysis/bundle/budget_report.md"
        text = p.read_text(encoding="utf-8")
        old_row = "| 58168 | `b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e` |"
        self.assertIn(old_row, text)
        text = text.replace(
            old_row,
            f"| {OLD_X10_BYTES} | `{OLD_X10_SHA256}` |",
        )
        self._write("analysis/bundle/budget_report.md", text)
        self._assert_fails("budget_report.md x10")

    def test_rejects_fragment_drift(self) -> None:
        p = self.root / cmp.FRAGMENT_REL
        p.write_bytes(p.read_bytes() + b"\n")
        self._assert_fails("video_fragment.json: bytes", "no longer byte-identical")

    def test_rejects_manifest_pin_drift(self) -> None:
        p = self.root / cmp.MANIFEST_REL
        p.write_bytes(p.read_bytes() + b"\r\n")
        self._assert_fails("canonical manifest: analysis/video/prepared_movies_manifest.json: bytes")

    def test_rejects_pack_digest_mutation_even_if_rehashed(self) -> None:
        # Change an internal action in the canonical manifest and re-pin its
        # row in the README only; the recomputed digest/check must still fail.
        p = self.root / cmp.MANIFEST_REL
        raw = p.read_bytes()
        mutated = raw.replace(b'"action": "transcode"', b'"action": "copy"', 1)
        self.assertNotEqual(raw, mutated)
        p.write_bytes(mutated)
        errors = self._assert_fails("canonical manifest")
        self.assertTrue(any("action != transcode" in e or "digest" in e for e in errors), errors[:8])

    def test_rejects_stale_bundle_metadata_hashes(self) -> None:
        readme = self.root / "analysis/bundle/README.md"
        text = readme.read_text(encoding="utf-8")
        new_sha = cmp.CANONICAL_SHA256_INDEX_SHA256
        self.assertIn(new_sha, text)
        readme.write_text(text.replace(new_sha, OLD_LOCK_SHA256), encoding="utf-8")
        self._assert_fails("analysis/bundle/README.md: sha256_index.json")

    def test_rejects_package_full_reference_hash(self) -> None:
        p = self.root / "scripts/ps4/package_full.py"
        text = p.read_text(encoding="utf-8")
        lock_pin = (self.root / "analysis/bundle/bundle_lock.json").read_bytes()
        import hashlib

        cur = hashlib.sha256(lock_pin).hexdigest()
        self.assertIn(cur, text)
        p.write_text(text.replace(cur, OLD_LOCK_SHA256), encoding="utf-8")
        self._assert_fails("scripts/ps4/package_full.py: REFERENCE_SHA256['bundle_lock.json']")

    def test_rejects_release_gaps_artifact_hash(self) -> None:
        def mutate(doc):
            for a in doc["artifacts"]:
                if a["path"] == "analysis/bundle/bundle_lock.json":
                    a["sha256"] = OLD_LOCK_SHA256
        self._edit_json("analysis/release_gaps.json", mutate)
        self._assert_fails("release_gaps.json artifact analysis/bundle/bundle_lock.json")

    def test_rejects_release_gaps_action_variant_mismatch(self) -> None:
        def mutate(doc):
            doc["bundle_snapshot"]["action_variant"]["raw_video_bytes"] = 376766973
            doc["bundle_snapshot"]["action_variant"]["over_budget_bytes"] = 117301867
        self._edit_json("analysis/release_gaps.json", mutate)
        self._assert_fails(
            "release_gaps.json: action_variant projected_total_bytes - budget_bytes != over_budget_bytes",
            "stale token '376766973'",
        )

    def test_rejects_stale_doc_pin(self) -> None:
        p = self.root / "docs/architecture/video_runtime.md"
        text = p.read_text(encoding="utf-8")
        self.assertIn(cmp.CANONICAL_MANIFEST_SHA256, text)
        p.write_text(text.replace(cmp.CANONICAL_MANIFEST_SHA256, OLD_MANIFEST_SHA256), encoding="utf-8")
        self._assert_fails("video_runtime.md: missing canonical text", "stale token")

    def test_cli_exit_codes_and_json(self) -> None:
        script = str(TOOLS_ASSETS / "check_movie_pins.py")
        ok = subprocess.run(
            [sys.executable, script, "--repo-root", str(self.root), "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        payload = json.loads(ok.stdout)
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["errors"], [])

        bad_root = self.root / "bad"
        shutil.copytree(self.root, bad_root)
        p = bad_root / "docs/RELEASE_GAPS.md"
        p.write_text(p.read_text(encoding="utf-8") + f"\n{OLD_X10_SHA256}\n", encoding="utf-8")
        bad = subprocess.run(
            [sys.executable, script, "--repo-root", str(bad_root)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(bad.returncode, 1)
        self.assertIn("[FAIL] check_movie_pins", bad.stdout)
        self.assertIn("stale token", bad.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
