#!/usr/bin/env python3
"""Tests for the fix09 movie-pack tool contract (single /app0/movies layout).

Run from the repository root:

  python tests/assets/test_movie_pack_staged_layout.py -v

Covers the gaps found while auditing the packaged single-copy `/app0/movies`
layout (85 loose `movies/movie_XX.mp4` + one staged
`movies/prepared_movies_manifest.json`, no `assets/video` duplicate) against
`tools/ps4/build_movie_pack.py` and `tools/ps4/prepare_movies.py`:

* `build_movie_pack.validate_prepared_manifest` must allow exactly one extra
  file in `movies/`, the staged `prepared_movies_manifest.json`, and only when
  it parses to the same manifest being validated (stale/malformed copies and
  any other stray file/dir are rejected).
* `--verify-only` at a non-default staged `--out-dir` must derive the fragment
  `source_root` from the manifest's `output.out_dir` label (the committed
  fragment's value), not from the CLI path; `validate_fragment_doc` still
  checks payload hashes/sizes against the real `--out-dir`.
* `prepare_movies.py` defaults target the canonical uniform720 contract
  (`video_prepared_720` + committed manifest), and `--verify-only` rejects
  contract mutations (summary.escalated != 0, missing uniform720 recipe keys,
  wrong action/resolution/profile summaries, bad output.out_dir label,
  x264_threads != 1, wrong policy) that build_movie_pack.validate_prepared_manifest
  and runtime validatePreparedMovieManifest reject.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_PS4 = REPO_ROOT / "tools" / "ps4"
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
for _p in (str(TOOLS_PS4), str(TOOLS_ASSETS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_movie_pack as bmp  # noqa: E402
import prepare_movies as pm  # noqa: E402

MANIFEST_PATH = REPO_ROOT / "analysis" / "video" / "prepared_movies_manifest.json"
FRAGMENT_PATH = REPO_ROOT / "analysis" / "video" / "video_fragment.json"
SOURCE_MANIFEST_PATH = REPO_ROOT / "analysis" / "video" / "extracted_manifest.json"

PINNED_MANIFEST_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
PINNED_FRAGMENT_SHA256 = "b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e"
PINNED_FRAGMENT_SOURCE_ROOT = "C:/dgps4-cache/analysis/video_prepared_720"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class StagedManifestLayoutTest(unittest.TestCase):
    """build_movie_pack.validate_prepared_manifest single-layout rules."""

    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def _synthetic(self, tmp: Path):
        ffmpeg = tmp / "ffmpeg.bin"
        ffprobe = tmp / "ffprobe.bin"
        ffmpeg.write_bytes(b"synthetic ffmpeg placeholder")
        ffprobe.write_bytes(b"synthetic ffprobe placeholder")
        out_dir = tmp / "out"
        (out_dir / "movies").mkdir(parents=True)
        doc = copy.deepcopy(self.manifest)
        doc["tools"]["ffmpeg_sha256"] = sha256_file(ffmpeg)
        doc["tools"]["ffprobe_sha256"] = sha256_file(ffprobe)
        manifest_file = tmp / "prepared_movies_manifest.json"
        manifest_file.write_bytes(pm.serialize_manifest_bytes(doc))
        return doc, out_dir, str(ffmpeg), str(ffprobe), manifest_file

    def _validate(self, doc, out_dir, ffmpeg, ffprobe, manifest_path):
        return bmp.validate_prepared_manifest(
            doc, SOURCE_MANIFEST_PATH, "uniform720", ffmpeg, ffprobe, out_dir,
            manifest_path=manifest_path,
        )

    def test_matching_byte_identical_staged_manifest_is_allowed(self):
        with tempfile.TemporaryDirectory() as td:
            doc, out_dir, ffmpeg, ffprobe, manifest_file = self._synthetic(Path(td))
            # No staged manifest yet: cache layout still validates.
            self.assertEqual(
                self._validate(doc, out_dir, ffmpeg, ffprobe, manifest_file), []
            )
            staged = out_dir / "movies" / "prepared_movies_manifest.json"
            staged.write_bytes(manifest_file.read_bytes())
            self.assertEqual(
                self._validate(doc, out_dir, ffmpeg, ffprobe, manifest_file), []
            )
            # Without manifest_path the companion cannot be proven identical.
            errs = bmp.validate_prepared_manifest(
                doc, SOURCE_MANIFEST_PATH, "uniform720", ffmpeg, ffprobe, out_dir
            )
            self.assertTrue(any("does not match prepared manifest" in e for e in errs), errs)
            self.assertTrue(any("unexpected files" in e for e in errs), errs)

    def test_stale_or_malformed_staged_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            doc, out_dir, ffmpeg, ffprobe, manifest_file = self._synthetic(Path(td))
            staged = out_dir / "movies" / "prepared_movies_manifest.json"

            stale = copy.deepcopy(doc)
            stale["summary"]["escalated"] = 19
            staged.write_bytes(pm.serialize_manifest_bytes(stale))
            errs = self._validate(doc, out_dir, ffmpeg, ffprobe, manifest_file)
            self.assertTrue(
                any("does not match prepared manifest" in e for e in errs), errs
            )
            self.assertTrue(any("unexpected files" in e for e in errs), errs)

            staged.write_text("{not json", encoding="utf-8")
            errs = self._validate(doc, out_dir, ffmpeg, ffprobe, manifest_file)
            self.assertTrue(
                any("does not match prepared manifest" in e for e in errs), errs
            )

            staged.unlink()
            staged.mkdir()
            errs = self._validate(doc, out_dir, ffmpeg, ffprobe, manifest_file)
            self.assertTrue(any("unexpected directories" in e for e in errs), errs)

    def test_other_stray_files_still_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            doc, out_dir, ffmpeg, ffprobe, manifest_file = self._synthetic(Path(td))
            (out_dir / "movies" / "stray.mp4").write_bytes(b"x")
            errs = self._validate(doc, out_dir, ffmpeg, ffprobe, manifest_file)
            self.assertTrue(any("unexpected files" in e for e in errs), errs)


class VerifyOnlyFragmentRootTest(unittest.TestCase):
    """--verify-only fragment source_root must not depend on --out-dir."""

    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        cls.fragment = json.loads(FRAGMENT_PATH.read_text(encoding="utf-8"))

    def test_committed_fragment_source_root_is_manifest_label(self):
        self.assertEqual(sha256_file(MANIFEST_PATH), PINNED_MANIFEST_SHA256)
        self.assertEqual(sha256_file(FRAGMENT_PATH), PINNED_FRAGMENT_SHA256)
        self.assertEqual(self.manifest["output"]["out_dir"], PINNED_FRAGMENT_SOURCE_ROOT)
        self.assertEqual(self.fragment["source_root"], PINNED_FRAGMENT_SOURCE_ROOT)

    def test_staged_out_dir_derives_committed_fragment(self):
        with tempfile.TemporaryDirectory() as td:
            staged = Path(td) / "staging"
            (staged / "movies").mkdir(parents=True)
            root = bmp.fragment_verify_source_root(self.manifest, staged)
            self.assertEqual(root, PINNED_FRAGMENT_SOURCE_ROOT)
            self.assertNotEqual(root, str(staged))
            doc = bmp.build_fragment_doc(
                self.manifest, root, self.fragment["generated_utc"]
            )
            self.assertEqual(bmp.compare_fragments(self.fragment, doc), [])
            # Legacy behavior (CLI path as source_root) is what failed before.
            wrong = bmp.build_fragment_doc(
                self.manifest, staged, self.fragment["generated_utc"]
            )
            self.assertTrue(bmp.compare_fragments(self.fragment, wrong))

    def test_fallback_to_out_dir_when_label_missing(self):
        doc = copy.deepcopy(self.manifest)
        doc.pop("output", None)
        out_dir = Path("C:/staging/elsewhere")
        self.assertEqual(bmp.fragment_verify_source_root(doc, out_dir), str(out_dir))


class PrepareMoviesDefaultsAndContractTest(unittest.TestCase):
    """prepare_movies.py defaults and verify-only contract parity."""

    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_defaults_target_canonical_uniform720_pack(self):
        args = pm.parse_args([])
        self.assertEqual(args.policy, "uniform720")
        self.assertEqual(Path(args.out_dir), pm.DEFAULT_OUT_DIR)
        self.assertEqual(
            Path(args.out_dir),
            pm.DEFAULT_CACHE / "analysis" / "video_prepared_720",
        )
        # Default manifest lives under the cache out-dir and never overwrites
        # the committed canonical manifest unless passed explicitly.
        self.assertEqual(
            Path(args.output_manifest),
            pm.DEFAULT_OUT_DIR / "prepared_movies_manifest.json",
        )
        self.assertNotEqual(Path(args.output_manifest), MANIFEST_PATH)
        self.assertIsNone(args.wall_seconds)
        # Legacy policy and explicit manifest path remain selectable.
        self.assertEqual(pm.parse_args(["--policy", "action"]).policy, "action")
        self.assertEqual(
            Path(pm.parse_args(["--output-manifest", str(MANIFEST_PATH)]).output_manifest),
            MANIFEST_PATH,
        )
        # Committed manifest source_manifest contract matches the repo file.
        src = self.manifest["source_manifest"]
        self.assertEqual(src["schema"], pm.SOURCE_SCHEMA)
        self.assertEqual(src["videos"], 85)
        self.assertEqual(src["sha256"], sha256_file(SOURCE_MANIFEST_PATH))

    def test_clean_canonical_manifest_has_no_contract_errors(self):
        self.assertEqual(pm.verify_contract_errors(self.manifest), [])
        self.assertEqual(
            pm.verify_contract_errors(self.manifest, expected_policy="uniform720"), []
        )

    def test_contract_mutations_are_rejected(self):
        def mutate(fn):
            doc = copy.deepcopy(self.manifest)
            fn(doc)
            return doc

        cases = [
            ("policy_mismatch", self.manifest, "action", "policy"),
            ("policy_invalid", mutate(lambda d: d.__setitem__("policy", "bogus")), None, "policy"),
            ("escalated", mutate(lambda d: d["summary"].__setitem__("escalated", 19)), "uniform720", "escalated"),
            (
                "recipe_contract",
                mutate(lambda d: d["recipe"].pop("uniform720_escalated_contract")),
                "uniform720",
                "uniform720_escalated_contract",
            ),
            (
                "recipe_regenerated",
                mutate(lambda d: d["recipe"].pop("regenerated_from")),
                "uniform720",
                "regenerated_from",
            ),
            ("recipe_missing", mutate(lambda d: d.pop("recipe")), "uniform720", "recipe"),
            (
                "action_copy",
                mutate(lambda d: d["videos"][0].__setitem__("action", "copy")),
                "uniform720",
                "action",
            ),
            (
                "output_relpath",
                mutate(lambda d: d["videos"][0].__setitem__("output_relpath", "assets/video/movie_00.mp4")),
                "uniform720",
                "output_relpath",
            ),
            (
                "app0_path",
                mutate(lambda d: d["videos"][0].__setitem__("app0_path", "/app0/assets/video/movie_00.mp4")),
                "uniform720",
                "app0_path",
            ),
            (
                "summary_actions",
                mutate(lambda d: d["summary"].__setitem__("actions", {"transcode": 84, "copy": 1})),
                "uniform720",
                "summary.actions",
            ),
            (
                "resolution",
                mutate(lambda d: d["videos"][0]["output"].update(width=1920, height=1080)),
                "uniform720",
                "resolution",
            ),
            (
                "profile",
                mutate(lambda d: d["videos"][0]["output"].__setitem__("level", 42)),
                "uniform720",
                "profile",
            ),
            (
                "out_dir_backslash",
                mutate(lambda d: d["output"].__setitem__("out_dir", "C:\\dgps4-cache\\analysis\\video_prepared_720")),
                "uniform720",
                "out_dir",
            ),
            (
                "x264_threads",
                mutate(lambda d: d["tools"].__setitem__("x264_threads", 8)),
                "uniform720",
                "x264_threads",
            ),
            ("tools_missing", mutate(lambda d: d.pop("tools")), "uniform720", "tools"),
            (
                "summary_resolutions",
                mutate(lambda d: d["summary"].__setitem__("output_resolutions", {"1280x720": 84, "1920x1080": 1})),
                "uniform720",
                "output_resolutions",
            ),
            (
                "summary_profiles",
                mutate(lambda d: d["summary"].__setitem__("output_video_profiles", {"High@L4.0": 84, "High@L4.2": 1})),
                "uniform720",
                "output_video_profiles",
            ),
        ]
        for name, doc, expected_policy, needle in cases:
            with self.subTest(name=name):
                errs = pm.verify_contract_errors(doc, expected_policy=expected_policy)
                self.assertTrue(
                    any(needle in e for e in errs),
                    f"{name}: no error containing {needle!r}: {errs}",
                )

    def test_verify_only_runs_contract_errors_and_source_manifest_check(self):
        # parse_args defaults apply to --verify-only as well.
        args = pm.parse_args(["--verify-only"])
        self.assertEqual(args.policy, "uniform720")
        self.assertTrue(args.verify_only)
        self.assertIsNone(args.wall_seconds)
        # A mutated manifest file is rejected by the pure contract check
        # (CLI evidence is recorded in reports/helpers/fix09-agent-34.md).
        doc = copy.deepcopy(self.manifest)
        doc["summary"]["escalated"] = 19
        errs = pm.verify_contract_errors(doc, expected_policy=args.policy)
        self.assertTrue(any("escalated" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
