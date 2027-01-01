"""Tests for the single /app0/movies layout in scripts/ps4/package_full.py.

Run from the repository root:

  python tests/ps4/test_package_full_movies.py -v

Covers:
  * canonical uniform720 prepared manifest (370f53cf...) cross-checked
    against 85 loose bundle movie entries staged once at movies/movie_XX.mp4
    (no assets/video duplicate, one movies/prepared_movies_manifest.json);
  * negative manifest/bundle mismatch cases (sha, bytes, escalated, relpath,
    missing entry, unsafe loose video path);
  * fixture bundle generation -> loose ``video/intro.mp4`` staged as
    ``movies/intro.mp4`` and no prepared manifest staged in fixture mode;
  * verify_pkg_extract exact-set checks for uroot/assets and uroot/movies
    (rejecting duplicate assets/video copies).
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SCRIPTS_PS4 = str(REPO_ROOT / "scripts" / "ps4")
if SCRIPTS_PS4 not in sys.path:
    sys.path.insert(0, SCRIPTS_PS4)

import package_full as pf  # noqa: E402

MANIFEST_PATH = REPO_ROOT / "analysis" / "video" / "prepared_movies_manifest.json"
PINNED_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
PINNED_MANIFEST_BYTES = 292017
PINNED_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
PINNED_TOTAL_OUTPUT_BYTES = 118386369


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_bundle_info(manifest: dict) -> dict:
    """Synthetic bundle info mirroring the canonical 85-movie bundle layout."""
    return {
        "manifest": {
            "bytes": PINNED_MANIFEST_BYTES,
            "sha256": PINNED_MANIFEST_SHA,
        },
        "packs": [
            {
                "id": "p0",
                "path": "packs/p0.dgpack",
                "bytes": 100,
                "sha256": "m" * 64,
            },
            {
                "id": "p1",
                "path": "packs/p1.dgpack",
                "bytes": 20,
                "sha256": "p" * 64,
            },
        ],
        "loose": [
            {
                "path": f"video/movie_{rec['index']:02d}.mp4",
                "bytes": rec["output"]["bytes"],
                "sha256": rec["output"]["sha256"],
            }
            for rec in manifest["videos"]
        ],
    }


class CanonicalSingleLayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        cls.tmp = Path(tempfile.mkdtemp(prefix="dg_pkg_full_movies_"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cls.bundle_dir = cls.tmp / "bundle"
        cls.bundle_dir.mkdir(parents=True, exist_ok=True)

    def test_canonical_bundle_stages_single_movies_layout(self) -> None:
        records = pf.plan_assets(
            self.bundle_dir,
            canonical_bundle_info(self.manifest),
            prepared_manifest_path=MANIFEST_PATH,
        )
        stage_rels = [r["stage_rel"] for r in records]
        self.assertEqual(len(records), 89)
        self.assertEqual(
            stage_rels[:3],
            [
                "assets/manifest.json",
                "assets/packs/p0.dgpack",
                "assets/packs/p1.dgpack",
            ],
        )
        movie_rels = [r for r in stage_rels if r.startswith("movies/")]
        self.assertEqual(len(movie_rels), 86)
        self.assertEqual(movie_rels[:2], ["movies/movie_00.mp4", "movies/movie_01.mp4"])
        self.assertEqual(
            movie_rels[-2:],
            ["movies/movie_84.mp4", "movies/prepared_movies_manifest.json"],
        )
        self.assertFalse(any("assets/video/" in rel for rel in stage_rels))
        movie_records = [
            r for r in records if r["kind"] == "loose" and r["stage_rel"].startswith("movies/")
        ]
        self.assertEqual(len(movie_records), 85)
        for i, rec in enumerate(movie_records):
            self.assertEqual(rec["stage_rel"], f"movies/movie_{i:02d}.mp4")
            self.assertEqual(rec["rel"], f"video/movie_{i:02d}.mp4")
            out = self.manifest["videos"][i]["output"]
            self.assertEqual(rec["bytes"], out["bytes"])
            self.assertEqual(rec["sha256"], out["sha256"])
        self.assertEqual(
            sum(r["bytes"] for r in movie_records), PINNED_TOTAL_OUTPUT_BYTES
        )
        prepared = [r for r in records if r["kind"] == "prepared-movies-manifest"]
        self.assertEqual(len(prepared), 1)
        pm = prepared[0]
        self.assertEqual(pm["stage_rel"], "movies/prepared_movies_manifest.json")
        self.assertEqual(pm["bytes"], PINNED_MANIFEST_BYTES)
        self.assertEqual(pm["sha256"], PINNED_MANIFEST_SHA)
        self.assertEqual(pm["prepared"]["policy"], "uniform720")
        self.assertEqual(pm["prepared"]["pack_digest_sha256"], PINNED_PACK_DIGEST)
        self.assertEqual(pm["prepared"]["video_count"], 85)
        self.assertEqual(pm["prepared"]["total_output_bytes"], PINNED_TOTAL_OUTPUT_BYTES)
        asset_records = [r for r in records if r["stage_rel"].startswith("assets/")]
        self.assertEqual(len(asset_records), 3)

    def test_plan_assets_without_manifest_keeps_movies_only(self) -> None:
        records = pf.plan_assets(self.bundle_dir, canonical_bundle_info(self.manifest))
        self.assertEqual(len(records), 88)
        self.assertFalse(
            any(r["kind"] == "prepared-movies-manifest" for r in records)
        )
        self.assertFalse(any("assets/video/" in r["stage_rel"] for r in records))
        self.assertEqual(
            sum(r["bytes"] for r in records if r["stage_rel"].startswith("movies/")),
            PINNED_TOTAL_OUTPUT_BYTES,
        )

    def test_plan_rejects_manifest_mismatches(self) -> None:
        info = canonical_bundle_info(self.manifest)
        tmp = self.tmp

        def run_with(doc, bundle_info=None, needle="", raw_bytes=None):
            mpath = tmp / "manifest_bad.json"
            if raw_bytes is not None:
                mpath.write_bytes(raw_bytes)
            else:
                mpath.write_text(json.dumps(doc), encoding="utf-8")
            ctx = self.assertRaises(pf.PackageError)
            with ctx:
                pf.plan_assets(
                    self.bundle_dir,
                    bundle_info if bundle_info is not None else info,
                    prepared_manifest_path=mpath,
                )
            self.assertIn(needle, str(ctx.exception))

        bad = copy.deepcopy(self.manifest)
        bad["videos"][68]["output"]["sha256"] = "0" * 64
        run_with(bad, needle="videos[68] sha256")

        bad = copy.deepcopy(self.manifest)
        bad["videos"][70]["output"]["bytes"] -= 1
        run_with(bad, needle="videos[70] bytes")

        bad = copy.deepcopy(self.manifest)
        bad["summary"]["escalated"] = 19
        run_with(bad, needle="escalated")

        bad = copy.deepcopy(self.manifest)
        bad["summary"]["pack_digest_sha256"] = "f" * 64
        run_with(bad, needle="pack_digest_sha256")

        bad = copy.deepcopy(self.manifest)
        bad["videos"][0]["output_relpath"] = "assets/video/movie_00.mp4"
        run_with(bad, needle="output_relpath")

        bad = copy.deepcopy(self.manifest)
        bad["videos"][0]["app0_path"] = "/app0/assets/video/movie_00.mp4"
        run_with(bad, needle="app0_path")

        bad = copy.deepcopy(self.manifest)
        bad["videos"].pop()
        run_with(bad, needle="summary.outputs 85 != 84")

        bad = copy.deepcopy(self.manifest)
        bad["policy"] = "bogus"
        run_with(bad, needle="policy")

        run_with(None, raw_bytes=b"{not json", needle="cannot parse")

        short_info = copy.deepcopy(info)
        short_info["loose"] = [
            l for l in short_info["loose"] if l["path"] != "video/movie_84.mp4"
        ]
        with self.assertRaises(pf.PackageError) as ctx:
            pf.plan_assets(
                self.bundle_dir, short_info, prepared_manifest_path=MANIFEST_PATH
            )
        self.assertIn("describes 85 movies", str(ctx.exception))

        with self.assertRaises(pf.PackageError) as ctx:
            pf.loose_stage_rel("video/nested/movie_00.mp4")
        self.assertIn("unsupported loose video path", str(ctx.exception))
        with self.assertRaises(pf.PackageError) as ctx:
            pf.loose_stage_rel("video/prepared_movies_manifest.json")
        self.assertIn("collides", str(ctx.exception))

        no_movies = copy.deepcopy(info)
        no_movies["loose"] = []
        with self.assertRaises(pf.PackageError) as ctx:
            pf.plan_assets(
                self.bundle_dir, no_movies, prepared_manifest_path=MANIFEST_PATH
            )
        self.assertIn("no loose video entries", str(ctx.exception))

    def test_stage_assets_single_layout_and_manifest_tamper(self) -> None:
        data = {
            "assets/manifest.json": b'{"schema":"dg.asset-manifest/1"}',
            "assets/packs/p0.dgpack": b"PK0",
            "movies/movie_00.mp4": b"MOVIE0",
            "movies/prepared_movies_manifest.json": b'{"schema":"x"}',
        }
        records = []
        for rel, payload in data.items():
            src = self.tmp / "src" / Path(*rel.split("/"))
            src.parent.mkdir(parents=True, exist_ok=True)
            src.write_bytes(payload)
            records.append(
                {
                    "rel": rel,
                    "stage_rel": rel,
                    "kind": (
                        "prepared-movies-manifest"
                        if rel.endswith(".json") and rel.startswith("movies/")
                        else "loose"
                    ),
                    "bytes": len(payload),
                    "sha256": sha256_bytes(payload),
                    "source": src,
                }
            )
        staging = self.tmp / "stage_ok"
        staged, methods = pf.stage_assets(
            staging, records, hardlink=False, dry_run=False
        )
        self.assertEqual(methods, {"hardlink": 0, "copy": 4})
        self.assertEqual([r["path"] for r in staged], list(data.keys()))
        for rel, payload in data.items():
            self.assertEqual((staging / rel).read_bytes(), payload)

        staging_dry = self.tmp / "stage_dry"
        planned, methods = pf.stage_assets(
            staging_dry, records, hardlink=False, dry_run=True
        )
        self.assertEqual(methods, {"hardlink": 0, "copy": 0})
        self.assertEqual({r["method"] for r in planned}, {"planned"})
        self.assertFalse(staging_dry.exists())

        bad = copy.deepcopy(records)
        manifest_src = bad[-1]["source"]
        manifest_src.write_bytes(b'{"schema":"changed"}')
        with self.assertRaises(pf.PackageError) as ctx:
            pf.stage_assets(self.tmp / "stage_bad", bad, hardlink=False, dry_run=True)
        self.assertIn("changed on disk", str(ctx.exception))


class FixtureBundleLayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="dg_pkg_fixture_"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cls.bundle_dir = cls.tmp / "fixture-bundle"
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "ps4" / "ci" / "make_fixture_bundle.py"),
                "--out",
                str(cls.bundle_dir),
                "--json",
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
        if proc.returncode != 0:
            raise AssertionError(f"fixture bundle failed: {proc.stderr}")
        cls.bundle_info = pf.validate_bundle(
            cls.bundle_dir,
            mode="fixture",
            reference_dir=None,
            allow_nonreference=False,
            budget_bytes=pf.BUDGET_BYTES,
            validator_script=pf.MANIFEST_VALIDATOR,
            schema_path=pf.SCHEMA_PATH,
            validator_log=cls.tmp / "manifest-validator.log",
        )

    def test_fixture_video_maps_to_movies_single_copy(self) -> None:
        info = self.bundle_info
        self.assertEqual(info["counts"]["loose_entries"], 1)
        records = pf.plan_assets(self.bundle_dir, info)
        loose = [r for r in records if r["kind"] == "loose"]
        self.assertEqual(len(loose), 1)
        r = loose[0]
        self.assertEqual(r["rel"], "video/intro.mp4")
        self.assertEqual(r["stage_rel"], "movies/intro.mp4")
        self.assertFalse(any(r["stage_rel"].startswith("assets/video/") for r in records))
        self.assertFalse(
            any(r["kind"] == "prepared-movies-manifest" for r in records)
        )
        staging = self.tmp / "fixture-stage"
        staged, _ = pf.stage_assets(staging, records, hardlink=False, dry_run=False)
        self.assertTrue((staging / "movies" / "intro.mp4").is_file())
        self.assertFalse((staging / "assets" / "video").exists())
        self.assertEqual(
            (staging / "movies" / "intro.mp4").read_bytes(),
            (self.bundle_dir / "video" / "intro.mp4").read_bytes(),
        )
        self.assertIn("assets/manifest.json", [r["path"] for r in staged])

    def test_fixture_build_report_single_layout_counts(self) -> None:
        records = pf.plan_assets(self.bundle_dir, self.bundle_info)
        staging = self.tmp / "fixture-stage-report"
        staged, methods = pf.stage_assets(
            staging, records, hardlink=False, dry_run=False
        )
        args = types.SimpleNamespace(
            _toolchain_root=Path(self.tmp / "toolchain"),
            _toolchain_bindir=Path(self.tmp / "toolchain" / "bin"),
            _staging_dir=staging,
        )
        meta = {
            "title_id": "DGOD00001",
            "content_id": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
            "title": "Drunken Goddess Reflux",
            "version": "1.00",
            "category": "gd",
            "app_type": "1",
            "attribute": "0",
            "system_ver": "0",
            "download_data_size": "0",
        }
        report = pf.build_report(
            args=args,
            meta=meta,
            mode="fixture",
            dry_run=False,
            status="ok",
            generated_utc="2026-01-01T00:00:00Z",
            bundle_info=self.bundle_info,
            app_info={"elf": None, "eboot": None, "fself": "provided-eboot"},
            asset_records=staged,
            staged_files=staged,
            stage_methods=methods,
            package_info=None,
            extract_info=None,
            fixture_summary=None,
        )
        st = report["staging"]
        self.assertEqual(st["assets_video_duplicate_count"], 0)
        self.assertIsNone(st["prepared_movies_manifest"])
        self.assertEqual(st["movie_file_count"], 1)
        self.assertEqual(
            st["movie_total_bytes"],
            (self.bundle_dir / "video" / "intro.mp4").stat().st_size,
        )
        asset_rels = [r for r in st["assets"] if r["path"].startswith("assets/")]
        self.assertEqual(st["asset_file_count"], len(asset_rels))
        self.assertEqual(
            st["asset_total_bytes"], sum(r["bytes"] for r in st["assets"])
        )
        self.assertEqual(
            st["records_total"], st["asset_file_count"] + st["movie_file_count"]
        )


class VerifyPkgExtractMoviesTest(unittest.TestCase):
    def _make_tree(self, root: Path, files: dict[str, bytes]) -> list[dict]:
        records = []
        for rel, payload in files.items():
            p = root / Path(*rel.split("/"))
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(payload)
            records.append(
                {
                    "path": rel,
                    "kind": "loose",
                    "bytes": len(payload),
                    "sha256": sha256_bytes(payload),
                }
            )
        return records

    def test_verify_pkg_extract_single_layout_checks(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="dg_pkg_extract_"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        stage = tmp / "stage"
        files = {
            "assets/manifest.json": b'{"schema":"dg.asset-manifest/1"}',
            "assets/packs/p0.dgpack": b"PK0",
            "movies/movie_00.mp4": b"MOVIE0",
            "movies/movie_01.mp4": b"MOVIE1",
            "movies/prepared_movies_manifest.json": b'{"schema":"x"}',
        }
        records = self._make_tree(stage, files)
        orig_run_logged = pf.run_logged
        state = {"duplicate": False}

        def fake_run_logged(cmd, cwd, env, log_path=None, echo=True):
            extract_dir = Path(cmd[-1])
            uroot = extract_dir / "uroot"
            shutil.copytree(stage, uroot)
            if state["duplicate"]:
                dup = uroot / "assets" / "video" / "movie_00.mp4"
                dup.parent.mkdir(parents=True, exist_ok=True)
                dup.write_bytes(b"MOVIE0")
            if log_path is not None:
                log_path.write_text("fake pkg_extract\n", encoding="utf-8")
            return (0, "fake pkg_extract")

        pf.run_logged = fake_run_logged
        try:
            tools = types.SimpleNamespace(pkgtool=tmp / "pkgtool")
            out_dir = tmp / "out"
            out_dir.mkdir()
            pkg = tmp / "fake.pkg"
            pkg.write_bytes(b"PKG")
            result = pf.verify_pkg_extract(
                pkg,
                tmp / "extract",
                records,
                tools=tools,
                env={},
                out_dir=out_dir,
                keep_extract=True,
            )
            self.assertEqual(result["checked_files"], 5)
            self.assertEqual(result["matched_files"], 5)
            self.assertEqual(result["mismatches"], [])

            state["duplicate"] = True
            with self.assertRaises(pf.PackageError) as ctx:
                pf.verify_pkg_extract(
                    pkg,
                    tmp / "extract2",
                    records,
                    tools=tools,
                    env={},
                    out_dir=out_dir,
                    keep_extract=True,
                )
            self.assertIn("unexpected extracted assets", str(ctx.exception))
            self.assertIn("assets/video/movie_00.mp4", str(ctx.exception))
        finally:
            pf.run_logged = orig_run_logged


if __name__ == "__main__":
    unittest.main(verbosity=2)
