#!/usr/bin/env python3
"""Tests for scripts/ps4/bundle_reference.py, package_full.py wave-5 staging
extensions (--shader-dir/--extra-file) and write_reproduce.py (task p66).

Uses only synthetic fixture bundles generated from committed fixtures under
tests/fixtures/manifest_builder/ plus temporary directories. No original game
content is read or produced.

Run from the repository root:
    python tests/ps4/test_bundle_reference.py -v
    python -m unittest tests.ps4.test_bundle_reference -v
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SCRIPTS_PS4 = REPO_ROOT / "scripts" / "ps4"
SCRIPTS_CI = SCRIPTS_PS4 / "ci"
for _p in (str(SCRIPTS_PS4), str(SCRIPTS_CI)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import bundle_reference as br  # noqa: E402
import package_full as pf  # noqa: E402
import packaging_lock as plock  # noqa: E402
import write_reproduce as wr  # noqa: E402

MAKE_FIXTURE = SCRIPTS_CI / "make_fixture_bundle.py"
BUNDLE_REFERENCE_CLI = SCRIPTS_PS4 / "bundle_reference.py"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def build_fixture_bundle(out_dir: Path, build_id: str | None = None) -> None:
    cmd = [sys.executable, str(MAKE_FIXTURE), "--out", str(out_dir), "--json"]
    if build_id:
        cmd += ["--build-id", build_id]
    proc = subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"make_fixture_bundle.py failed ({proc.returncode}):\n{proc.stdout}\n{proc.stderr}")


def manifest_stats(bundle_dir: Path) -> dict:
    manifest = json.loads((bundle_dir / "manifest.json").read_text(encoding="utf-8"))
    packs = manifest["packs"]
    entries = manifest["entries"]
    loose = [e for e in entries if e.get("storage") == "loose"]
    pack_bytes = sum(int(p["bytes"]) for p in packs)
    loose_bytes = sum(int(e["size"]) for e in loose)
    return {
        "build_id": manifest["build_id"],
        "packs": len(packs),
        "entries": len(entries),
        "loose_entries": len(loose),
        "pack_bytes": pack_bytes,
        "loose_bytes": loose_bytes,
        "total_bytes": pack_bytes + loose_bytes,
        "manifest": manifest,
    }


class BundleReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory(prefix="dgps4-bundle-reference-")
        cls.tmp = Path(cls._tmp.name)
        cls.bundle = cls.tmp / "fixture-bundle"
        build_fixture_bundle(cls.bundle)
        cls.bundle_other = cls.tmp / "fixture-bundle-other"
        build_fixture_bundle(cls.bundle_other, build_id="ps4-fixture-bundle-alt")
        cls.ref = cls.tmp / "reference-fixture"
        cls.stats = manifest_stats(cls.bundle)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def _fresh_ref(self, name: str) -> Path:
        out = self.tmp / name
        if out.exists():
            shutil.rmtree(out)
        br.create_reference(self.bundle, out, label=f"label-{name}", generated_utc="2026-12-30T00:00:00Z")
        return out

    def test_create_reference_json_and_verify(self) -> None:
        summary = br.create_reference(
            self.bundle,
            self.ref,
            label="fixture-bundle-v1",
            generated_utc="2026-12-30T00:00:00Z",
        )
        self.assertTrue(summary["created"])
        self.assertEqual(summary["schema"], "dg.ps4-bundle-reference/1")
        self.assertEqual(summary["label"], "fixture-bundle-v1")
        self.assertEqual(summary["build_id"], self.stats["build_id"])
        self.assertEqual(summary["counts"]["packs"], self.stats["packs"])
        self.assertEqual(summary["counts"]["entries"], self.stats["entries"])
        self.assertEqual(summary["counts"]["loose_entries"], self.stats["loose_entries"])
        self.assertEqual(summary["totals"]["pack_bytes"], self.stats["pack_bytes"])
        self.assertEqual(summary["totals"]["loose_bytes"], self.stats["loose_bytes"])
        self.assertEqual(summary["totals"]["total_bytes"], self.stats["total_bytes"])
        self.assertEqual(
            sorted(summary["files"]),
            ["SHA256SUMS", "bundle_lock.json", "manifest.json", "sha256_index.json"],
        )
        for name in ("manifest.json", "bundle_lock.json", "sha256_index.json", "SHA256SUMS"):
            self.assertTrue((self.ref / name).is_file())
            self.assertEqual(summary["files"][name]["bytes"], (self.ref / name).stat().st_size)
            self.assertEqual(summary["files"][name]["sha256"], sha256_file(self.ref / name))
        ref_json = json.loads((self.ref / "reference.json").read_text(encoding="utf-8"))
        self.assertEqual(ref_json["schema"], "dg.ps4-bundle-reference/1")
        self.assertEqual(ref_json["generated_utc"], "2026-12-30T00:00:00Z")
        self.assertEqual(ref_json["build_id"], self.stats["build_id"])
        self.assertNotIn(str(self.bundle), json.dumps(ref_json))

        verify = br.verify_reference(self.ref)
        self.assertEqual(verify["label"], "fixture-bundle-v1")
        self.assertEqual(verify["payload_entries_in_sums"], 1 + self.stats["packs"] + self.stats["loose_entries"])

    def test_package_full_accepts_versioned_reference(self) -> None:
        ref = self._fresh_ref("ref-versioned")
        log = self.tmp / "validator-versioned.log"
        info = pf.validate_bundle(
            self.bundle,
            mode="full",
            reference_dir=ref,
            allow_nonreference=False,
            budget_bytes=pf.BUDGET_BYTES,
            validator_log=log,
        )
        reference = info["reference"]
        self.assertTrue(reference["reference_verified"])
        self.assertEqual(reference["reference_kind"], "versioned-reference-json")
        self.assertEqual(reference["reference_label"], "label-ref-versioned")
        self.assertEqual(reference["reference_meta"]["schema"], "dg.ps4-bundle-reference/1")
        self.assertEqual(reference["reference_meta"]["build_id"], self.stats["build_id"])
        self.assertEqual(reference["expected_hashes"]["manifest.json"], sha256_file(self.bundle / "manifest.json"))
        self.assertEqual(info["counts"]["packs"], self.stats["packs"])
        self.assertEqual(info["counts"]["entries"], self.stats["entries"])
        self.assertEqual(info["counts"]["loose_entries"], self.stats["loose_entries"])
        self.assertTrue(info["totals"]["budget_compliant"])

    def test_package_full_rejects_candidate_mismatch_against_versioned_reference(self) -> None:
        ref = self._fresh_ref("ref-mismatch")
        log = self.tmp / "validator-mismatch.log"
        with self.assertRaises(pf.PackageError) as ctx:
            pf.validate_bundle(
                self.bundle_other,
                mode="full",
                reference_dir=ref,
                allow_nonreference=False,
                budget_bytes=pf.BUDGET_BYTES,
                validator_log=log,
            )
        message = str(ctx.exception)
        self.assertIn("bundle does not match reference metadata", message)
        self.assertIn("build_id", message)
        # --allow-nonreference-bundle still overrides the reference gate.
        info = pf.validate_bundle(
            self.bundle_other,
            mode="full",
            reference_dir=ref,
            allow_nonreference=True,
            budget_bytes=pf.BUDGET_BYTES,
            validator_log=log,
        )
        self.assertFalse(info["reference"]["reference_verified"])
        self.assertIsNone(info["reference"]["reference_kind"])

    def test_package_full_legacy_pinned_v1_path_unchanged(self) -> None:
        log = self.tmp / "validator-legacy.log"
        # Fixture bundle is not the legacy x12 reference bundle: rejected.
        with self.assertRaises(pf.PackageError) as ctx:
            pf.validate_bundle(
                self.bundle,
                mode="full",
                reference_dir=None,
                allow_nonreference=False,
                budget_bytes=pf.BUDGET_BYTES,
                validator_log=log,
            )
        self.assertIn("committed x12 reference metadata", str(ctx.exception))
        # Legacy analysis/bundle dir (no reference.json) uses the pinned v1 table.
        legacy_dir = REPO_ROOT / "analysis" / "bundle"
        if (legacy_dir / "manifest.json").is_file() and not (legacy_dir / "reference.json").exists():
            with self.assertRaises(pf.PackageError) as ctx2:
                pf.validate_bundle(
                    self.bundle,
                    mode="full",
                    reference_dir=legacy_dir,
                    allow_nonreference=False,
                    budget_bytes=pf.BUDGET_BYTES,
                    validator_log=log,
                )
            self.assertIn("committed x12 reference metadata", str(ctx2.exception))
        # Without reference gate (allow-nonreference) fixture bundle validates.
        info = pf.validate_bundle(
            self.bundle,
            mode="full",
            reference_dir=None,
            allow_nonreference=True,
            budget_bytes=pf.BUDGET_BYTES,
            validator_log=log,
        )
        self.assertFalse(info["reference"]["reference_verified"])
        self.assertIsNone(info["reference"]["reference_kind"])
        self.assertGreater(info["counts"]["loose_hashes_verified"], 0)

    def test_verify_reference_tamper_cases(self) -> None:
        base = self._fresh_ref("ref-tamper-base")

        # 1. Tampered copied metadata file -> reference.json hash mismatch.
        ref = self.tmp / "ref-tamper-metadata"
        if ref.exists():
            shutil.rmtree(ref)
        shutil.copytree(base, ref)
        manifest_path = ref / "manifest.json"
        original = manifest_path.read_bytes()
        manifest_path.write_bytes(original.replace(b"ps4-fixture-bundle-v1", b"ps4-fixture-bundle-vX", 1))
        with self.assertRaises(br.ReferenceError):
            br.verify_reference(ref)

        # 2. reference.json build_id inconsistent with manifest.json.
        ref = self.tmp / "ref-tamper-build-id"
        if ref.exists():
            shutil.rmtree(ref)
        shutil.copytree(base, ref)
        ref_path = ref / "reference.json"
        data = json.loads(ref_path.read_text(encoding="utf-8"))
        data["build_id"] = "other-build-id"
        ref_path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        with self.assertRaises(br.ReferenceError) as ctx:
            br.verify_reference(ref)
        self.assertIn("build_id", str(ctx.exception))

        # 3. Missing metadata file.
        ref = self.tmp / "ref-tamper-missing"
        if ref.exists():
            shutil.rmtree(ref)
        shutil.copytree(base, ref)
        (ref / "bundle_lock.json").unlink()
        with self.assertRaises(br.ReferenceError):
            br.verify_reference(ref)

        # 4. Missing reference.json (legacy dir) is not a valid versioned ref.
        ref = self.tmp / "ref-no-reference-json"
        if ref.exists():
            shutil.rmtree(ref)
        shutil.copytree(base, ref)
        (ref / "reference.json").unlink()
        with self.assertRaises(br.ReferenceError) as ctx:
            br.verify_reference(ref)
        self.assertIn("reference metadata file missing", str(ctx.exception))

        # 5. SHA256SUMS tampered + reference.json updated to match its hash ->
        #    payload set/hash consistency still fails.
        ref = self.tmp / "ref-tamper-sums"
        if ref.exists():
            shutil.rmtree(ref)
        shutil.copytree(base, ref)
        sums_path = ref / "SHA256SUMS"
        sums_text = sums_path.read_text(encoding="utf-8")
        sums_path.write_text(sums_text + "0" * 64 + "  bogus/file.bin\n", encoding="utf-8")
        ref_path = ref / "reference.json"
        data = json.loads(ref_path.read_text(encoding="utf-8"))
        data["files"]["SHA256SUMS"] = {
            "bytes": sums_path.stat().st_size,
            "sha256": sha256_file(sums_path),
        }
        ref_path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        with self.assertRaises(br.ReferenceError) as ctx:
            br.verify_reference(ref)
        self.assertIn("SHA256SUMS payload set mismatch", str(ctx.exception))

        # 6. bundle_lock.json totals tampered + reference.json updated ->
        #    lock totals consistency fails.
        ref = self.tmp / "ref-tamper-lock"
        if ref.exists():
            shutil.rmtree(ref)
        shutil.copytree(base, ref)
        lock_path = ref / "bundle_lock.json"
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        lock["totals"]["total_bytes"] = int(lock["totals"]["total_bytes"]) + 1
        lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
        ref_path = ref / "reference.json"
        data = json.loads(ref_path.read_text(encoding="utf-8"))
        data["files"]["bundle_lock.json"] = {
            "bytes": lock_path.stat().st_size,
            "sha256": sha256_file(lock_path),
        }
        ref_path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        with self.assertRaises(br.ReferenceError) as ctx:
            br.verify_reference(ref)
        self.assertIn("totals.total_bytes", str(ctx.exception))

    def test_create_reference_rejections_and_force(self) -> None:
        # out == bundle dir rejected.
        with self.assertRaises(br.ReferenceError):
            br.create_reference(self.bundle, self.bundle)
        # non-directory out rejected.
        afile = self.tmp / "not-a-dir"
        afile.write_text("x", encoding="utf-8")
        with self.assertRaises(br.ReferenceError):
            br.create_reference(self.bundle, afile)
        # non-empty out without force rejected, with force replaced.
        out = self.tmp / "ref-force"
        out.mkdir()
        (out / "stale.txt").write_text("stale", encoding="utf-8")
        with self.assertRaises(br.ReferenceError):
            br.create_reference(self.bundle, out)
        summary = br.create_reference(self.bundle, out, force=True)
        self.assertTrue(summary["created"])
        self.assertFalse((out / "stale.txt").exists())
        # missing bundle dir rejected.
        with self.assertRaises(br.ReferenceError):
            br.create_reference(self.tmp / "missing-bundle", self.tmp / "ref-missing")

        # Invalid payload: copy fixture bundle, flip a loose video byte.
        bad_bundle = self.tmp / "bad-bundle"
        if bad_bundle.exists():
            shutil.rmtree(bad_bundle)
        shutil.copytree(self.bundle, bad_bundle)
        manifest = json.loads((bad_bundle / "manifest.json").read_text(encoding="utf-8"))
        loose = [e for e in manifest["entries"] if e.get("storage") == "loose"]
        self.assertTrue(loose, "fixture bundle should contain at least one loose video")
        target = bad_bundle / loose[0]["path"]
        data = bytearray(target.read_bytes())
        data[0] ^= 0xFF
        target.write_bytes(bytes(data))
        with self.assertRaises(br.ReferenceError) as ctx:
            br.create_reference(bad_bundle, self.tmp / "ref-bad-payload")
        self.assertIn("bundle validation failed", str(ctx.exception))

    def test_reference_cli_create_and_verify(self) -> None:
        out = self.tmp / "ref-cli"
        if out.exists():
            shutil.rmtree(out)
        proc = subprocess.run(
            [
                sys.executable,
                str(BUNDLE_REFERENCE_CLI),
                "create",
                "--bundle-dir",
                str(self.bundle),
                "--out",
                str(out),
                "--label",
                "cli-label",
                "--generated-utc",
                "2026-12-30T00:00:00Z",
                "--json",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        summary = json.loads(proc.stdout)
        self.assertEqual(summary["label"], "cli-label")
        self.assertEqual(summary["schema"], "dg.ps4-bundle-reference/1")
        proc = subprocess.run(
            [
                sys.executable,
                str(BUNDLE_REFERENCE_CLI),
                "verify",
                "--reference-dir",
                str(out),
                "--json",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["label"], "cli-label")
        # verify on legacy dir without reference.json fails with exit 1.
        legacy = self.tmp / "ref-cli-missing"
        proc = subprocess.run(
            [sys.executable, str(BUNDLE_REFERENCE_CLI), "verify", "--reference-dir", str(legacy)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("error:", proc.stderr)


class PackageExtraStagingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="dgps4-package-extras-")
        self.tmp = Path(self._tmp.name)
        self.shader_dir = self.tmp / "shaders"
        self.shader_dir.mkdir()
        (self.shader_dir / "a.frag.sb").write_bytes(b"frag-shader-bytes")
        (self.shader_dir / "b.vert.sb").write_bytes(b"vertex-shader-bytes")
        (self.shader_dir / "notes.txt").write_text("ignored", encoding="utf-8")
        (self.shader_dir / "nested").mkdir()
        (self.shader_dir / "nested" / "c.sb").write_bytes(b"nested-ignored")
        self.host_manifest = self.tmp / "prepared_movies_manifest.json"
        self.host_manifest.write_text('{"schema":"dgps4.prepared-movies.v1"}\n', encoding="utf-8")
        self.host_movie = self.tmp / "movie_extra.bin"
        self.host_movie.write_bytes(b"movie-bytes")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _args(self, **kwargs) -> argparse.Namespace:
        base = {"shader_dir": str(self.shader_dir), "extra_file": None}
        base.update(kwargs)
        return argparse.Namespace(**base)

    def test_plan_and_stage_shaders_and_extras(self) -> None:
        args = self._args(
            extra_file=[
                [str(self.host_manifest), "assets/prepared_movies_manifest.json"],
                [str(self.host_movie), "movies/movie_extra.bin"],
            ]
        )
        records = pf.plan_extra_files(args)
        self.assertEqual([r["path"] for r in records], [
            "assets/shaders/a.frag.sb",
            "assets/shaders/b.vert.sb",
            "assets/prepared_movies_manifest.json",
            "movies/movie_extra.bin",
        ])
        self.assertEqual([r["kind"] for r in records], ["shader", "shader", "extra", "extra"])
        self.assertEqual(records[0]["bytes"], len(b"frag-shader-bytes"))
        self.assertEqual(records[0]["sha256"], hashlib.sha256(b"frag-shader-bytes").hexdigest())

        # Dry run does not create files, still verifies hashes.
        dummy = self.tmp / "dummy-stage"
        planned, _ = pf.stage_extra_files(dummy, records, hardlink=True, dry_run=True)
        self.assertFalse(dummy.exists())
        self.assertEqual([p["method"] for p in planned], ["planned"] * 4)

        staging = self.tmp / "stage"
        staged, methods = pf.stage_extra_files(staging, records, hardlink=False, dry_run=False)
        self.assertEqual(len(staged), 4)
        self.assertEqual(methods, {"hardlink": 0, "copy": 4})
        for rec in staged:
            target = staging / Path(*rec["path"].split("/"))
            self.assertTrue(target.is_file())
            self.assertEqual(target.stat().st_size, rec["bytes"])
            self.assertEqual(sha256_file(target), rec["sha256"])
            self.assertEqual(rec["method"], "copy")

    def test_plan_rejects_bad_shader_dir(self) -> None:
        with self.assertRaises(pf.PackageError):
            pf.plan_extra_files(self._args(shader_dir=str(self.tmp / "missing")))
        empty = self.tmp / "empty-shaders"
        empty.mkdir()
        (empty / "readme.txt").write_text("no shaders", encoding="utf-8")
        with self.assertRaises(pf.PackageError) as ctx:
            pf.plan_extra_files(self._args(shader_dir=str(empty)))
        self.assertIn("no top-level *.sb", str(ctx.exception))
        zero_dir = self.tmp / "zero-shaders"
        zero_dir.mkdir()
        (zero_dir / "zero.sb").write_bytes(b"")
        with self.assertRaises(pf.PackageError) as ctx:
            pf.plan_extra_files(self._args(shader_dir=str(zero_dir)))
        self.assertIn("empty", str(ctx.exception))

    def test_plan_rejects_bad_extra_file_paths_and_duplicates(self) -> None:
        bad_rel_paths = [
            "foo/bar.bin",
            "/assets/bar.bin",
            "assets/../escape.bin",
            "assets/a b.bin",
            "assets/",
            "assets",
            "assets/bad<name>.bin",
            "eboot.bin",
            "sce_sys/param.sfo",
        ]
        for rel in bad_rel_paths:
            with self.subTest(rel=rel):
                with self.assertRaises(pf.PackageError):
                    pf.plan_extra_files(self._args(shader_dir=None, extra_file=[[str(self.host_manifest), rel]]))
        with self.assertRaises(pf.PackageError):
            pf.plan_extra_files(self._args(shader_dir=None, extra_file=[[str(self.tmp / "missing.bin"), "assets/x.bin"]]))
        zero_host = self.tmp / "zero.bin"
        zero_host.write_bytes(b"")
        with self.assertRaises(pf.PackageError):
            pf.plan_extra_files(self._args(shader_dir=None, extra_file=[[str(zero_host), "assets/z.bin"]]))
        # Duplicate target paths (including shader collision) rejected.
        with self.assertRaises(pf.PackageError):
            pf.plan_extra_files(
                self._args(
                    extra_file=[
                        [str(self.host_manifest), "assets/dup.json"],
                        [str(self.host_movie), "assets/dup.json"],
                    ]
                )
            )
        with self.assertRaises(pf.PackageError):
            pf.plan_extra_files(
                self._args(
                    extra_file=[[str(self.host_manifest), "assets/shaders/a.frag.sb"]],
                )
            )

    def test_stage_rejects_changed_source(self) -> None:
        records = pf.plan_extra_files(self._args(shader_dir=str(self.shader_dir), extra_file=None))
        (self.shader_dir / "a.frag.sb").write_bytes(b"changed-size-shader-bytes!!")
        with self.assertRaises(pf.PackageError):
            pf.stage_extra_files(self.tmp / "stage-dry", records, hardlink=False, dry_run=True)
        with self.assertRaises(pf.PackageError):
            pf.stage_extra_files(self.tmp / "stage-real", records, hardlink=False, dry_run=False)

    def test_plan_extra_file_list_tsv_analysis_and_data_prefixes(self) -> None:
        boot_pin = self.tmp / "blueprint_probe.json"
        boot_pin.write_bytes(b'{"pin":"blueprint"}\n')
        data_file = self.tmp / "unit_table.bin"
        data_file.write_bytes(b"data-bytes")
        tsv = self.tmp / "extras.tsv"
        tsv.write_text(
            "# host<TAB>stage\n"
            "\n"
            f"{boot_pin}\tanalysis/gameplay/blueprint_probe.json\n"
            f"{data_file}\tdata/unit_table.bin\n",
            encoding="utf-8",
        )
        args = self._args(
            extra_file=[[str(self.host_manifest), "assets/prepared_movies_manifest.json"]],
            extra_file_list=str(tsv),
        )
        records = pf.plan_extra_files(args)
        self.assertEqual([r["path"] for r in records], [
            "assets/shaders/a.frag.sb",
            "assets/shaders/b.vert.sb",
            "assets/prepared_movies_manifest.json",
            "analysis/gameplay/blueprint_probe.json",
            "data/unit_table.bin",
        ])
        self.assertEqual(records[3]["sha256"], hashlib.sha256(b'{"pin":"blueprint"}\n').hexdigest())
        # Missing and malformed lists fail closed instead of being ignored.
        with self.assertRaises(pf.PackageError) as ctx:
            pf.plan_extra_files(self._args(shader_dir=None, extra_file_list=str(self.tmp / "missing.tsv")))
        self.assertIn("--extra-file-list not found", str(ctx.exception))
        bad_tsv = self.tmp / "bad.tsv"
        bad_tsv.write_text("only_one_column\n", encoding="utf-8")
        with self.assertRaises(pf.PackageError) as ctx:
            pf.plan_extra_files(self._args(shader_dir=None, extra_file_list=str(bad_tsv)))
        self.assertIn("expected HOST<TAB>STAGE_REL", str(ctx.exception))
        bad_prefix = self.tmp / "bad_prefix.tsv"
        bad_prefix.write_text(f"{self.host_manifest}\tbin/escape.json\n", encoding="utf-8")
        with self.assertRaises(pf.PackageError):
            pf.plan_extra_files(self._args(shader_dir=None, extra_file_list=str(bad_prefix)))


class WriteReproduceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="dgps4-write-reproduce-")
        self.tmp = Path(self._tmp.name)
        self.report = self.tmp / "package-report.json"
        self.report.write_text(
            json.dumps(
                {
                    "schema": "dg.ps4-package-report/1",
                    "generated_utc": "2026-12-30T00:00:00Z",
                    "status": "ok",
                    "dry_run": False,
                    "bundle": {
                        "manifest": {"build_id": "ps4-fixture-bundle-v1", "sha256": "a" * 64},
                        "counts": {"packs": 9, "entries": 18, "loose_entries": 1},
                        "totals": {"total_bytes": 17997},
                        "reference": {
                            "reference_verified": True,
                            "reference_kind": "versioned-reference-json",
                            "reference_label": "fixture-ref",
                        },
                    },
                    "app": {"fself": "created-from-elf", "eboot": {"sha256": "b" * 64}},
                    "package": {"name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg", "bytes": 1234, "sha256": "c" * 64},
                    "staging": {"extra_asset_file_count": 2, "extra_asset_total_bytes": 456},
                }
            ),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run(self, *extra: str, out_name: str = "reproduce.sh") -> Path:
        out = self.tmp / out_name
        args = wr.build_parser().parse_args(
            [
                "--out",
                str(out),
                "--repo-root",
                "/repo/root",
                "--repo-commit",
                "abc123",
                "--mode",
                "fixture",
                "--dry-run",
                "0",
                "--content-id",
                "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                "--title-id",
                "DGOD00001",
                "--title",
                "Drunken Goddess Reflux",
                "--version",
                "1.00",
                "--toolchain",
                "C:/dgps4-cache/openorbis",
                "--toolchain-version",
                "v0.5.4",
                "--toolchain-sha256",
                "3c7cd5bb",
                "--python",
                "python3",
                "--split-release",
                "1",
                "--split-chunk-bytes",
                "1992294400",
                "--build-report",
                str(self.report),
                "--generated-utc",
                "2026-12-30T01:02:03Z",
                *extra,
            ]
        )
        self.assertTrue(wr.write_reproduce(args))
        return out

    def test_fixture_script_content_and_syntax(self) -> None:
        out = self._run(
            "--shader-dir",
            "C:/shaders dir/with space",
            "--prepared-movies-manifest",
            "C:/prepared/manifest.json",
            "--extra-file",
            "C:/extra/file.bin",
            "movies/file.bin",
        )
        text = out.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("#!/usr/bin/env bash\n"))
        self.assertIn("set -euo pipefail", text)
        self.assertIn("export PS4_PACKAGE_MODE='fixture'", text)
        self.assertIn("export PS4_PACKAGE_DRY_RUN='0'", text)
        self.assertIn("export PS4_CONTENT_ID='IV0000-DGOD00001_00-DRUNKENGODDESS00'", text)
        self.assertIn("export PS4_SPLIT_RELEASE='1'", text)
        self.assertIn("export PS4_SPLIT_CHUNK_BYTES='1992294400'", text)
        # Portable default: no build-host toolchain path embedded in active lines.
        self.assertIn(
            "export OO_PS4_TOOLCHAIN=\"${OO_PS4_TOOLCHAIN:-${OPENORBIS_ROOT:-/opt/pacbrew/ps4/openorbis}}\"",
            text,
        )
        self.assertIn("export OPENORBIS_VERSION=\"${OPENORBIS_VERSION:-v0.5.4}\"", text)
        self.assertIn("export OPENORBIS_SHA256=\"${OPENORBIS_SHA256:-3c7cd5bb}\"", text)
        self.assertIn("export PS4_SHADER_DIR=\"${PS4_SHADER_DIR:-C:/shaders dir/with space}\"", text)
        self.assertIn(
            "export PS4_PREPARED_MOVIES_MANIFEST=\"${PS4_PREPARED_MOVIES_MANIFEST:-C:/prepared/manifest.json}\"",
            text,
        )
        self.assertIn("PS4_EXTRA_FILES=$'C:/extra/file.bin\\tmovies/file.bin\\n'", text)
        self.assertIn("# observed.bundle_manifest_sha256=" + "a" * 64, text)
        self.assertIn("# observed.pkg_bytes=1234", text)
        self.assertIn("# observed.bundle_reference_kind=versioned-reference-json", text)
        self.assertIn("scripts/ps4/release_split.py", text)
        self.assertIn("build-ps4-full-package.sh", text)
        self.assertNotIn("PS4_BUNDLE_DIR:?", text)
        bash = shutil.which("bash")
        if bash:
            proc = subprocess.run([bash, "-n", str(out)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_full_script_documents_required_env(self) -> None:
        # Build a full-mode invocation directly.
        out = self.tmp / "reproduce-full.sh"
        args = wr.build_parser().parse_args(
            [
                "--out",
                str(out),
                "--repo-root",
                "/repo/root",
                "--mode",
                "full",
                "--content-id",
                "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                "--title-id",
                "DGOD00001",
                "--title",
                "Drunken Goddess Reflux",
                "--version",
                "1.00",
                "--toolchain",
                "/opt/openorbis",
                "--toolchain-version",
                "v0.5.4",
                "--toolchain-sha256",
                "3c7cd5bb",
                "--bundle-dir",
                "/data/bundle_v2",
                "--reference-dir",
                "/repo/root/analysis/bundle_v2",
                "--split-release",
                "1",
                "--build-report",
                str(self.report),
            ]
        )
        wr.write_reproduce(args)
        text = out.read_text(encoding="utf-8")
        self.assertIn("export PS4_PACKAGE_MODE='full'", text)
        self.assertIn(': "${PS4_BUNDLE_DIR:?', text)
        self.assertNotIn("bundle_dir_at_build", text)
        self.assertNotIn("/data/bundle_v2", text)  # build-host input path not embedded
        self.assertIn(
            "export PS4_REFERENCE_DIR=\"${PS4_REFERENCE_DIR:-$REPO_ROOT/analysis/bundle_v2}\"", text
        )
        self.assertIn("Set PS4_BUNDLE_DIR", text)
        self.assertNotIn("PS4_OUT_DIR='", text)  # dynamic PWD default, not a frozen path
        bash = shutil.which("bash")
        if bash:
            proc = subprocess.run([bash, "-n", str(out)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_sh_default_expands_without_embedded_quotes(self) -> None:
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash not available")
        tricky = "C:/path with space/and $dollar `tick` \"quote\" 'single'"
        assignment = wr.sh_default("DG_P66_TEST_VAR", tricky)
        proc = subprocess.run(
            [bash, "-c", f"unset DG_P66_TEST_VAR; {assignment}; printf '%s' \"$DG_P66_TEST_VAR\""],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, tricky)
        proc = subprocess.run(
            [
                bash,
                "-c",
                f"export DG_P66_TEST_VAR=override; {assignment}; printf '%s' \"$DG_P66_TEST_VAR\"",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, "override")

    def test_full_script_without_reference_requires_env(self) -> None:
        out = self.tmp / "reproduce-full-noref.sh"
        args = wr.build_parser().parse_args(
            [
                "--out",
                str(out),
                "--repo-root",
                "/repo/root",
                "--mode",
                "full",
                "--content-id",
                "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                "--title-id",
                "DGOD00001",
                "--title",
                "Drunken Goddess Reflux",
                "--version",
                "1.00",
                "--toolchain",
                "/opt/openorbis",
            ]
        )
        wr.write_reproduce(args)
        text = out.read_text(encoding="utf-8")
        self.assertIn(': "${PS4_BUNDLE_DIR:?', text)
        self.assertIn(': "${PS4_REFERENCE_DIR:?', text)


class PackagingLockTests(unittest.TestCase):
    """Declared packaging-input lock (fix11): fail-closed verify + packager integration."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="dgps4-packaging-lock-")
        self.tmp = Path(self._tmp.name)
        self.repo = self.tmp / "repo"
        self.bundle = self.tmp / "bundle"
        self.inputs = self.tmp / "inputs"
        for d in (self.repo, self.bundle, self.inputs):
            d.mkdir()
        # repo-origin file staged under repo-relative path
        (self.repo / "data").mkdir()
        (self.repo / "data" / "table.bin").write_bytes(b"repo-table-bytes")
        (self.repo / "analysis" / "video").mkdir(parents=True)
        self.prepared = b'{"schema":"dgps4.prepared-movies.v1"}\n'
        (self.repo / "analysis" / "video" / "prepared_movies_manifest.json").write_bytes(self.prepared)
        (self.repo / "analysis" / "fonts" / "atlas").mkdir(parents=True)
        (self.inputs / "analysis" / "fonts" / "atlas").mkdir(parents=True)
        page = self.inputs / "analysis" / "fonts" / "atlas" / "font_atlas_000.r8"
        page.write_bytes(b"atlas-page-0")
        # committed shaders + manifest
        shader_dir = self.repo / "analysis" / "packaging" / "shaders" / "gnm"
        shader_dir.mkdir(parents=True)
        shaders = {"a.vert.sb": b"vert-sb", "b.frag.sb": b"frag-sb"}
        manifest_entries = []
        for name, data in shaders.items():
            (shader_dir / name).write_bytes(data)
            manifest_entries.append({"file": name, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)})
        (shader_dir / "shader-manifest.json").write_text(
            json.dumps({"shaders": manifest_entries}), encoding="utf-8"
        )
        # bundle-origin loose video
        (self.bundle / "video").mkdir()
        (self.bundle / "video" / "movie_00.mp4").write_bytes(b"movie-00-bytes")
        # legacy host TSV: repo file, prepared manifest copies, bundle video, external input
        tsv = self.tmp / "extras.tsv"
        tsv.write_text(
            f"{self.repo / 'data' / 'table.bin'}\tdata/table.bin\n"
            f"{self.repo / 'analysis' / 'video' / 'prepared_movies_manifest.json'}"
            "\tmovies/prepared_movies_manifest.json\n"
            f"{self.bundle / 'video' / 'movie_00.mp4'}\tmovie_00_stage.mp4\n".replace(
                "movie_00_stage.mp4", "movies/movie_00.mp4"
            )
            + f"{page}\tanalysis/fonts/atlas/font_atlas_000.r8\n",
            encoding="utf-8",
        )
        lock = plock.build_lock(
            repo_root=self.repo,
            bundle_dir=self.bundle,
            inputs_root=self.inputs,
            extras_tsv=tsv,
            label="unit-test-lock",
            generated_utc="2027-01-01T00:00:00Z",
        )
        self.lock_path = self.repo / "analysis" / "packaging" / "release_inputs.lock.json"
        plock.write_lock(lock, self.lock_path)
        self.lock = lock

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_verify_lock_ok_and_public_summary_hides_host_paths(self) -> None:
        summary = plock.verify_lock(
            self.lock_path, repo_root=self.repo, bundle_dir=self.bundle, inputs_root=self.inputs
        )
        self.assertTrue(summary["verified"])
        counts = summary["counts"]
        self.assertEqual(counts["shaders"], 2)
        self.assertEqual(counts["origin_repo"], 3)  # data/table.bin + 3 prepared copies? see below
        # extras: data/table.bin, movies/prepared..., assets/prepared..., bundle movie, font atlas
        self.assertEqual(counts["extras"], 5)
        self.assertEqual(counts["origin_bundle"], 1)
        self.assertEqual(counts["origin_inputs"], 1)
        self.assertEqual(counts["total_staged"], 7)
        # record fields
        kinds = [r["kind"] for r in summary["shader_records"]]
        self.assertEqual(kinds, ["shader", "shader"])
        stages = [r["path"] for r in summary["shader_records"] + summary["extra_records"]]
        self.assertIn("assets/shaders/a.vert.sb", stages)
        self.assertIn("assets/prepared_movies_manifest.json", stages)
        public = plock.public_summary(summary, repo_root=self.repo)
        text = json.dumps(public)
        self.assertNotIn(str(self.tmp).replace("\\", "\\\\"), text)
        self.assertEqual(public["lock_path"], "analysis/packaging/release_inputs.lock.json")
        self.assertEqual(public["lock_sha256"], hashlib.sha256(self.lock_path.read_bytes()).hexdigest())

    def test_verify_lock_fails_closed_on_tamper_and_missing_inputs_root(self) -> None:
        with self.assertRaises(plock.LockError) as ctx:
            plock.verify_lock(self.lock_path, repo_root=self.repo, bundle_dir=self.bundle)
        self.assertIn("PS4_INPUTS_ROOT", str(ctx.exception))
        # tamper an external input byte
        page = self.inputs / "analysis" / "fonts" / "atlas" / "font_atlas_000.r8"
        page.write_bytes(b"atlas-page-X")
        with self.assertRaises(plock.LockError) as ctx:
            plock.verify_lock(
                self.lock_path, repo_root=self.repo, bundle_dir=self.bundle, inputs_root=self.inputs
            )
        self.assertIn("extra[analysis/fonts/atlas/font_atlas_000.r8]", str(ctx.exception))
        page.write_bytes(b"atlas-page-0")
        # tamper a committed shader -> both file and manifest mismatch reported
        shader = self.repo / "analysis" / "packaging" / "shaders" / "gnm" / "a.vert.sb"
        shader.write_bytes(b"vert-sb-TAMPERED")
        with self.assertRaises(plock.LockError) as ctx:
            plock.verify_lock(
                self.lock_path, repo_root=self.repo, bundle_dir=self.bundle, inputs_root=self.inputs
            )
        self.assertIn("shader[a.vert.sb]", str(ctx.exception))

    def test_plan_extra_files_uses_lock_and_additive_extras_collide(self) -> None:
        args = argparse.Namespace(
            mode="full",
            bundle_dir=str(self.bundle),
            packaging_lock=str(self.lock_path),
            inputs_root=str(self.inputs),
            lock_repo_root=str(self.repo),
            shader_dir=None,
            extra_file=None,
            extra_file_list=None,
        )
        records = pf.plan_extra_files(args)
        self.assertEqual(len(records), 7)
        self.assertEqual(sum(1 for r in records if r["kind"] == "shader"), 2)
        self.assertTrue(all("origin" in r for r in records))
        summary = getattr(args, "_packaging_lock_summary")
        self.assertEqual(summary["lock_sha256"], hashlib.sha256(self.lock_path.read_bytes()).hexdigest())
        # additive extra colliding with a locked path is rejected
        args.extra_file = [[str(self.repo / "data" / "table.bin"), "data/table.bin"]]
        with self.assertRaises(pf.PackageError) as ctx:
            pf.plan_extra_files(args)
        self.assertIn("duplicate staged path", str(ctx.exception))
        # fixture mode never accepts a lock
        fixture_args = argparse.Namespace(
            mode="fixture", bundle_dir=None, packaging_lock=str(self.lock_path),
            inputs_root=None, lock_repo_root=str(self.repo),
            shader_dir=None, extra_file=None, extra_file_list=None,
        )
        with self.assertRaises(pf.PackageError):
            pf.plan_extra_files(fixture_args)

    def test_cli_verify_and_write_extra_list(self) -> None:
        out_json = self.tmp / "verify.json"
        out_tsv = self.tmp / "extras_resolved.tsv"
        proc = subprocess.run(
            [
                sys.executable, str(SCRIPTS_PS4 / "packaging_lock.py"), "verify",
                "--lock", str(self.lock_path), "--repo-root", str(self.repo),
                "--bundle-dir", str(self.bundle), "--inputs-root", str(self.inputs),
                "--out", str(out_json), "--extra-list-out", str(out_tsv),
            ],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("verified", proc.stdout)
        self.assertTrue(out_json.is_file())
        rows = [l for l in out_tsv.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(rows), 7)
        # verify with a wrong inputs root fails with rc 2 and a clear stderr
        proc = subprocess.run(
            [
                sys.executable, str(SCRIPTS_PS4 / "packaging_lock.py"), "verify",
                "--lock", str(self.lock_path), "--repo-root", str(self.repo),
                "--bundle-dir", str(self.bundle), "--inputs-root", str(self.tmp / "nope"),
            ],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("error:", proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
