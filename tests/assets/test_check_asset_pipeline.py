#!/usr/bin/env python3
"""Unit tests for tools/assets/check_asset_pipeline.py metadata validation.

Run from the repository root:

  python tests/assets/test_check_asset_pipeline.py -v

Everything here is synthetic and runs offline; the end-to-end determinism and
C++ reader checks are exercised by tools/assets/check_asset_pipeline.py itself.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
if str(TOOLS_ASSETS) not in sys.path:
    sys.path.insert(0, str(TOOLS_ASSETS))

import check_asset_pipeline as gate  # noqa: E402

FIXTURE_FRAGMENTS = REPO_ROOT / "tests" / "fixtures" / "manifest_builder" / "fragments"
AUDIO_FRAGMENT = FIXTURE_FRAGMENTS / "audio.json"


class GateMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = json.loads(gate.SCHEMA_PATH.read_text(encoding="utf-8"))
        cls.audio = json.loads(AUDIO_FRAGMENT.read_text(encoding="utf-8"))

    def mutate(self, mutate_fn):
        doc = copy.deepcopy(self.audio)
        mutate_fn(doc)
        return gate._validate_fragment_metadata(doc, "audio.json", self.schema)

    def test_committed_metadata_gate_passes(self):
        result = gate.check_committed_metadata(self.schema)
        self.assertEqual(result.status, "PASS", result.logs)
        self.assertIn("fragment(s)", result.detail)

    def test_committed_fragments_each_valid(self):
        for path in sorted(FIXTURE_FRAGMENTS.glob("*.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            errors, count = gate._validate_fragment_metadata(doc, path.name, self.schema)
            self.assertEqual(errors, [], path.name)
            self.assertGreater(count, 0)

    def test_rejects_bad_meta(self):
        errors, _ = self.mutate(lambda d: d["entries"][0]["meta"].update({"sample_rate": 5}))
        self.assertTrue(any("meta.sample_rate" in e for e in errors), errors)

    def test_rejects_bad_path_and_unknown_field(self):
        errors, _ = self.mutate(lambda d: d["entries"][0].update({"path": "Audio/SE/Click"}))
        self.assertTrue(any("not canonical" in e for e in errors), errors)
        errors, _ = self.mutate(lambda d: d["entries"][0].update({"pixels": 1}))
        self.assertTrue(any("unknown entry field" in e for e in errors), errors)

    def test_rejects_loose_non_video(self):
        errors, _ = self.mutate(lambda d: d["entries"][0].update({"storage": "loose"}))
        self.assertTrue(any("only allowed for type 'video'" in e for e in errors), errors)

    def test_rejects_stream_without_chunk_size_and_zlib(self):
        errors, _ = self.mutate(lambda d: d["entries"][1].pop("chunk_size", None))
        self.assertTrue(any("requires chunk_size" in e for e in errors), errors)
        errors, _ = self.mutate(lambda d: d["entries"][1].update({"codec": "zlib"}))
        self.assertTrue(any("requires codec=none" in e for e in errors), errors)

    def test_rejects_zlib_resident_and_gpu_direct_non_texture(self):
        errors, _ = self.mutate(
            lambda d: d["entries"][0].update({"codec": "zlib", "residency": "resident"})
        )
        self.assertTrue(any("codec=zlib is not allowed" in e for e in errors), errors)
        errors, _ = self.mutate(lambda d: d["entries"][0].update({"gpu_direct": True}))
        self.assertTrue(any("gpu_direct is only allowed" in e for e in errors), errors)

    def test_dependency_self_reference_rejected(self):
        errors, _ = self.mutate(
            lambda d: d["entries"][0].update({"deps": ["audio/se/click"]})
        )
        self.assertTrue(any("is on itself" in e for e in errors), errors)

    def test_duplicate_exact_allowed_conflict_rejected(self):
        errors, _ = self.mutate(
            lambda d: d["entries"].append(copy.deepcopy(d["entries"][0]))
        )
        self.assertEqual(errors, [])

        def conflict(doc):
            doc["entries"].append(dict(copy.deepcopy(doc["entries"][0]), priority=7))

        errors, _ = self.mutate(conflict)
        self.assertTrue(any("conflicting duplicate" in e for e in errors), errors)

        def conflict_sha(doc):
            doc["entries"].append(
                dict(copy.deepcopy(doc["entries"][0]), sha256="0" * 64)
            )

        errors, _ = self.mutate(conflict_sha)
        self.assertTrue(any("conflicting duplicate" in e for e in errors), errors)

    def test_metadata_gate_rejects_bad_and_malformed(self):
        with tempfile.TemporaryDirectory(prefix="dg-gate-meta-") as tmp:
            root = Path(tmp)
            frag_dir = root / "fragments"
            frag_dir.mkdir()
            (frag_dir / "ok.json").write_text(
                json.dumps(self.audio), encoding="utf-8"
            )
            doc = copy.deepcopy(self.audio)
            doc["entries"][0]["meta"]["sample_rate"] = 5
            (frag_dir / "bad.json").write_text(json.dumps(doc), encoding="utf-8")
            (frag_dir / "broken_fragment.json").write_text("{not json", encoding="utf-8")
            (frag_dir / "wrong_fragment.json").write_text(
                json.dumps({"schema": "something-else"}), encoding="utf-8"
            )
            result = gate.check_committed_metadata(self.schema, [root])
            self.assertEqual(result.status, "FAIL")
            joined = "\n".join(result.logs)
            self.assertIn("bad.json", joined)
            self.assertIn("broken_fragment.json", joined)
            self.assertIn("wrong_fragment.json", joined)
            self.assertIn("meta.sample_rate", joined)

            clean = Path(tmp) / "clean"
            clean.mkdir()
            (clean / "ok.json").write_text(json.dumps(self.audio), encoding="utf-8")
            ok_result = gate.check_committed_metadata(self.schema, [clean])
            self.assertEqual(ok_result.status, "PASS", ok_result.logs)
            self.assertIn("1 fragment(s)", ok_result.detail)
            self.assertIn("3 entries", ok_result.detail)

    def test_generated_fixtures_validate_and_cover_types(self):
        with tempfile.TemporaryDirectory(prefix="dg-gate-test-") as tmp:
            root = Path(tmp)
            fragments = gate._write_generated_fixtures(root)
            self.assertEqual(len(fragments), 7)
            entries = 0
            types = set()
            for path in fragments:
                doc = json.loads(path.read_text(encoding="utf-8"))
                errors, count = gate._validate_fragment_metadata(doc, path.name, self.schema)
                self.assertEqual(errors, [], path.name)
                entries += count
                types.update(e["type"] for e in doc["entries"])
            self.assertEqual(entries, 15)
            self.assertEqual(types, set(gate.bm.VALID_TYPES))
            payloads = list((root / "payloads").iterdir())
            self.assertEqual(len(payloads), 15)
            self.assertTrue(all(p.stat().st_size > 0 for p in payloads))

    def test_expected_min_align_policy(self):
        self.assertEqual(gate._expected_min_align("texture", "ondemand", True, 16), 256)
        self.assertEqual(gate._expected_min_align("audio", "stream", False, 16), 4096)
        self.assertEqual(gate._expected_min_align("font", "preload", False, 16), 16)
        self.assertEqual(gate._expected_min_align("video", "ondemand", False, 16), 4096)
        self.assertEqual(gate._expected_min_align("data", "ondemand", False, 64), 64)

    def test_dependency_cycle_detection(self):
        errors = gate._check_dependency_cycles({"a": ["b"], "b": ["a"]})
        self.assertTrue(any("dependency cycle" in e for e in errors), errors)
        self.assertEqual(gate._check_dependency_cycles({"a": ["b"], "b": []}), [])

    def test_x_compiler_selftest_discovery(self):
        scripts = gate._discover_x_compiler_selftests()
        rels = {p.relative_to(REPO_ROOT).as_posix() for p in scripts}
        for expected in (
            "tests/assets/test_convert_audio.py",
            "tests/assets/test_convert_flipbooks.py",
            "tests/assets/test_convert_models.py",
        ):
            if (REPO_ROOT / expected).is_file():
                self.assertIn(expected, rels)
        for path in scripts:
            self.assertTrue(path.is_file(), path)
            self.assertNotIn("__pycache__", path.parts)


if __name__ == "__main__":
    unittest.main()
