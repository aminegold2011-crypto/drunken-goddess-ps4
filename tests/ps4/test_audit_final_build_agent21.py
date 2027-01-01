#!/usr/bin/env python3
"""Tests + negative controls for agent-21 P93-31 final-build audit tool.

Self-contained synthetic fixture (no game binaries, no network).  Each negative
control mutates exactly one artifact property, refreshes dependent hashes, and
asserts the specific fail-closed check trips.
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO_ROOT / "tools" / "ps4" / "p93" / "agent21"
sys.path.insert(0, str(TOOL_DIR))

import audit_final_build_agent21 as tool  # noqa: E402


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


PKG_NAME = tool.PKG_NAME
BOOT_REL = "analysis/boot.json"
SHADER_REL = "assets/shaders/clear.frag.sb"
MANIFEST_REL = "assets/prepared_movies_manifest.json"
MOVIE_REL = "movies/movie_00.mp4"


def build_fixture(root: Path) -> dict:
    out = root / "out"
    stage = root / "stage"
    extract = root / "extract"
    uroot = extract / "uroot"
    for d in (out, stage, uroot):
        d.mkdir(parents=True, exist_ok=True)

    # payload bytes
    movie = b"SYNTHETIC-MP4-" + bytes(range(64))
    movie_sha = sha256_bytes(movie)
    boot = b'{"boot": true}\n'
    boot_sha = sha256_bytes(boot)
    shader = b"SYNTHETIC-SHADER-BINARY"
    shader_sha = sha256_bytes(shader)
    input_sha = "a" * 64
    source_sha = "b" * 64
    pack_digest = sha256_bytes(
        f"0\ttranscode\t{input_sha}\t{movie_sha}\t{len(movie)}\n".encode("ascii")
    )
    manifest = {
        "schema": "dgps4.prepared-movies.v1",
        "policy": "uniform720",
        "source_manifest": {"sha256": source_sha},
        "summary": {"passed": 1, "failed": 0, "output_bytes": len(movie), "outputs": 1},
        "videos": [
            {
                "index": 0,
                "action": "transcode",
                "input": {"sha256": input_sha},
                "output_relpath": MOVIE_REL,
                "output": {
                    "sha256": movie_sha,
                    "bytes": len(movie),
                    "width": 1280,
                    "height": 720,
                },
            }
        ],
    }
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    manifest_sha = sha256_bytes(manifest_bytes)
    extras_bytes = {
        BOOT_REL: boot,
        SHADER_REL: shader,
        MANIFEST_REL: manifest_bytes,
    }
    extra_total = sum(len(v) for v in extras_bytes.values())

    elf = (
        b"\x7fELF"
        + b"\x00" * 32
        + b"\x00/app0/assets/shaders\x00clear.frag.sb\x00dg_2d.vert.sb\x00dg_2d.frag.sb\x00"
    )
    elf_sha = sha256_bytes(elf)
    eboot = bytes.fromhex("4f153d1d") + b"\x00/app0/assets/shaders\x00clear.frag.sb\x00"
    eboot_sha = sha256_bytes(eboot)
    pkg = bytes.fromhex("7f434e54") + b"\x00" * 1024
    pkg_sha = sha256_bytes(pkg)
    sfo = b"0" * 100
    sfo_sha = sha256_bytes(sfo)

    # out dir
    (out / PKG_NAME).write_bytes(pkg)
    (out / "drunken_goddess.elf").write_bytes(elf)
    (out / "drunken_goddess.eboot.bin").write_bytes(eboot)
    build_log = "".join(f"pkg_validate: [OK] check {i}\n" for i in range(28))
    (out / "full-package.pkg-build.txt").write_text(build_log, encoding="utf-8")

    build_info = {
        "packaging": "ok",
        "split_release": "0",
        "content_id": tool.CONTENT_ID,
        "title_id": tool.TITLE_ID,
        "title": tool.TITLE,
        "version": tool.VERSION,
        "elf_sha256": elf_sha,
        "eboot_sha256": eboot_sha,
        "pkg_bytes": str(len(pkg)),
        "pkg_sha256": pkg_sha,
        "extra_file_count": "3",
        "extra_file_list": "extras.tsv",
        "extra_file_list_count": "3",
        "prepared_movies_manifest_sha256": manifest_sha,
        "extra_asset_file_count": "3",
    }
    (out / "build-info.txt").write_text(
        "".join(f"{k}={v}\n" for k, v in build_info.items()), encoding="utf-8"
    )

    extras_list = [
        {"path": BOOT_REL, "bytes": len(boot), "sha256": boot_sha, "kind": "extra"},
        {"path": SHADER_REL, "bytes": len(shader), "sha256": shader_sha, "kind": "shader"},
        {
            "path": MANIFEST_REL,
            "bytes": len(manifest_bytes),
            "sha256": manifest_sha,
            "kind": "extra",
        },
    ]
    assets_list = [
        {"path": MOVIE_REL, "bytes": len(movie), "sha256": movie_sha, "kind": "loose"},
    ]
    files_list = [
        {"path": "eboot.bin", "bytes": len(eboot), "sha256": eboot_sha, "kind": "app"},
        {"path": "sce_sys/param.sfo", "bytes": 100, "sha256": sfo_sha, "kind": "generated-sfo"},
        {"path": BOOT_REL, "bytes": len(boot), "sha256": boot_sha, "kind": "extra"},
        {"path": SHADER_REL, "bytes": len(shader), "sha256": shader_sha, "kind": "shader"},
        {
            "path": MANIFEST_REL,
            "bytes": len(manifest_bytes),
            "sha256": manifest_sha,
            "kind": "extra",
        },
        {"path": MOVIE_REL, "bytes": len(movie), "sha256": movie_sha, "kind": "loose"},
    ]
    report = {
        "status": "ok",
        "mode": "full",
        "dry_run": False,
        "extra_asset_file_count": 3,
        "extra_asset_total_bytes": extra_total,
        "app": {
            "elf": {"bytes": len(elf), "sha256": elf_sha},
            "eboot": {"bytes": len(eboot), "sha256": eboot_sha},
            "fself": "created-from-elf",
        },
        "package": {
            "name": PKG_NAME,
            "bytes": len(pkg),
            "sha256": pkg_sha,
            "magic": "7f434e54",
            "sfo": {
                "fields": {
                    "CONTENT_ID": tool.CONTENT_ID,
                    "TITLE_ID": tool.TITLE_ID,
                    "TITLE": tool.TITLE,
                    "VERSION": tool.VERSION,
                }
            },
        },
        "staging": {
            "file_count": 6,
            "asset_file_count": 1,
            "extra_asset_file_count": 3,
            "extra_asset_total_bytes": extra_total,
            "extras": extras_list,
            "assets": assets_list,
            "files": files_list,
        },
        "validation": {
            "pkg_validate": {
                "exit_code": 0,
                "ok_checks": 28,
                "fail_checks": 0,
                "ok_types": {"Hash": 25, "Limit": 1, "Signature": 2},
            },
            "pkg_listentries": {
                "entries": 14,
                "has_param_sfo": True,
                "has_icon0_png": True,
            },
            "pkg_extract": {
                "exit_code": 0,
                "checked_files": 4,
                "matched_files": 4,
                "mismatches": [],
            },
        },
    }
    (out / "package-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    # stage tree: 6 staged files + pkg.gp4
    for rel, data in (
        ("eboot.bin", eboot),
        ("sce_sys/param.sfo", b"0" * 100),
        (BOOT_REL, boot),
        (SHADER_REL, shader),
        (MANIFEST_REL, manifest_bytes),
        (MOVIE_REL, movie),
    ):
        fp = stage / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_bytes(data)
    (stage / "pkg.gp4").write_bytes(b"GP4DATA")

    # extract tree: 5 uroot files (4 checked + 1 extra)
    for rel, data in (
        ("eboot.bin", eboot),
        (BOOT_REL, boot),
        (SHADER_REL, shader),
        (MANIFEST_REL, manifest_bytes),
        (MOVIE_REL, movie),
    ):
        fp = uroot / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_bytes(data)

    refresh_sums(out)

    pins = {
        "OUT": out,
        "STAGE": stage,
        "EXTRACT": extract,
        "ROOT": root,
        "elf_sha": elf_sha,
        "eboot_sha": eboot_sha,
        "pkg_sha": pkg_sha,
        "manifest_sha": manifest_sha,
        "manifest_bytes": manifest_bytes,
        "boot_sha": boot_sha,
        "boot_bytes": boot,
        "shader_sha": shader_sha,
        "shader_bytes": shader,
        "movie_sha": movie_sha,
        "movie_bytes": movie,
        "extra_total": extra_total,
        "pack_digest": pack_digest,
        "source_sha": source_sha,
    }
    return pins


def refresh_sums(out: Path) -> None:
    lines = []
    for name in (
        PKG_NAME,
        "build-info.txt",
        "package-report.json",
        "drunken_goddess.elf",
        "drunken_goddess.eboot.bin",
        "full-package.pkg-build.txt",
    ):
        fp = out / name
        if fp.is_file():
            lines.append(f"{sha256_file(fp)} *{name}")
    (out / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


class FixturePatch:
    """Patch module constants to the synthetic fixture pins."""

    def __init__(self, pins: dict, **overrides):
        self.pins = pins
        self.overrides = overrides

    def __enter__(self):
        p = self.pins
        self.patcher = mock.patch.multiple(
            tool,
            EXPECTED_MANIFEST_SHA=self.overrides.get("manifest_sha", p["manifest_sha"]),
            EXPECTED_MANIFEST_BYTES=len(p["manifest_bytes"]),
            EXPECTED_MANIFEST_PACK_DIGEST=p["pack_digest"],
            EXPECTED_SOURCE_MANIFEST_SHA=p["source_sha"],
            EXPECTED_MOVIE_COUNT=1,
            EXPECTED_MOVIE_BYTES=len(p["movie_bytes"]),
            EXPECTED_STAGE_FILES=6,
            EXPECTED_STAGE_ASSETS=1,
            EXPECTED_EXTRAS=3,
            EXPECTED_EXTRA_BYTES=p["extra_total"],
            EXPECTED_EXTRACT_CHECKED=4,
            EXPECTED_EXTRACT_MATCHED=4,
            EXPECTED_EXTRA_LIST_LINES=3,
            EXPECTED_SHADER_PINS={"clear.frag.sb": (len(p["shader_bytes"]), p["shader_sha"])},
            EXPECTED_BOOT_PINS={BOOT_REL: (len(p["boot_bytes"]), p["boot_sha"])},
            MANIFEST_COPIES=(MANIFEST_REL,),
            KNOWN_BAD_ELFS=self.overrides.get("known_bad", tool.KNOWN_BAD_ELFS),
        )
        return self.patcher.__enter__()

    def __exit__(self, *exc):
        return self.patcher.__exit__(*exc)


class AuditFixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pins = build_fixture(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def run_audit(self, pins=None, **kwargs):
        pins = pins or self.pins
        with FixturePatch(pins, **{k: v for k, v in kwargs.items() if k in ("manifest_sha", "known_bad")}):
            audit_kwargs = {k: v for k, v in kwargs.items() if k not in ("manifest_sha", "known_bad")}
            return tool.run_audit(
                out_dir=pins["OUT"],
                stage_dir=pins["STAGE"],
                extract_dir=pins["EXTRACT"],
                **audit_kwargs,
            )

    def failed_ids(self, result):
        return {c["id"] for c in result["failed"]}

    def test_clean_fixture_passes(self):
        res = self.run_audit()
        self.assertEqual(res["verdict"], "PASS", res["failed"])
        self.assertEqual(res["counts"]["failed"], 0)
        self.assertGreaterEqual(res["counts"]["total"], 40)

    def test_bad_elf_host_path_rejected(self):
        out = self.pins["OUT"]
        bad_elf = (
            b"\x7fELF"
            + b"\x00" * 16
            + b"\x00C:/Program Files/Git/app0/assets/shaders\x00clear.frag.sb\x00"
            + b"dg_2d.vert.sb\x00dg_2d.frag.sb\x00"
        )
        (out / "drunken_goddess.elf").write_bytes(bad_elf)
        bad_sha = sha256_bytes(bad_elf)
        bi = (out / "build-info.txt").read_text(encoding="utf-8")
        bi = bi.replace(self.pins["elf_sha"], bad_sha)
        (out / "build-info.txt").write_text(bi, encoding="utf-8")
        rep = json.loads((out / "package-report.json").read_text(encoding="utf-8"))
        rep["app"]["elf"]["sha256"] = bad_sha
        rep["app"]["elf"]["bytes"] = len(bad_elf)
        (out / "package-report.json").write_text(json.dumps(rep), encoding="utf-8")
        refresh_sums(out)
        res = self.run_audit()
        self.assertEqual(res["verdict"], "FAIL")
        self.assertIn("out.elf.no_host_paths", self.failed_ids(res))
        # eboot in extract untouched -> must still pass eboot hygiene
        self.assertNotIn("extract.eboot.no_host_paths", self.failed_ids(res))

    def test_extracted_eboot_host_path_rejected(self):
        eb = self.pins["EXTRACT"] / "uroot" / "eboot.bin"
        eb.write_bytes(
            bytes.fromhex("4f153d1d")
            + b"\x00/path\x00C:/Program Files/Git/app0/assets/shaders\x00clear.frag.sb\x00"
        )
        res = self.run_audit()
        self.assertIn("extract.eboot.no_host_paths", self.failed_ids(res))
        self.assertIn("extract.eboot.sha_matches_out", self.failed_ids(res))

    def test_known_bad_elf_hash_rejected(self):
        res = self.run_audit(known_bad={self.pins["elf_sha"]: "synthetic bad"})
        self.assertIn("out.elf.not_known_bad", self.failed_ids(res))
        self.assertEqual(res["verdict"], "FAIL")

    def test_expected_elf_pin_mismatch(self):
        res = self.run_audit(expect_elf_sha="0" * 64)
        self.assertIn("out.elf.expected_sha", self.failed_ids(res))

    def test_split_release_rejected(self):
        out = self.pins["OUT"]
        bi = (out / "build-info.txt").read_text(encoding="utf-8").replace(
            "split_release=0", "split_release=1"
        )
        (out / "build-info.txt").write_text(bi, encoding="utf-8")
        refresh_sums(out)
        res = self.run_audit()
        self.assertIn("out.split_release_disabled", self.failed_ids(res))

    def test_packaging_failed_rejected(self):
        out = self.pins["OUT"]
        bi = (out / "build-info.txt").read_text(encoding="utf-8").replace(
            "packaging=ok", "packaging=failed(exit=1)"
        )
        (out / "build-info.txt").write_text(bi, encoding="utf-8")
        refresh_sums(out)
        res = self.run_audit()
        self.assertIn("out.build_info.packaging_ok", self.failed_ids(res))

    def test_pkg_hash_mismatch_rejected(self):
        out = self.pins["OUT"]
        bi = (out / "build-info.txt").read_text(encoding="utf-8").replace(
            self.pins["pkg_sha"], "1" * 64
        )
        (out / "build-info.txt").write_text(bi, encoding="utf-8")
        refresh_sums(out)
        res = self.run_audit()
        self.assertIn("out.pkg.sha256", self.failed_ids(res))

    def test_missing_boot_pin_rejected(self):
        (self.pins["EXTRACT"] / "uroot" / BOOT_REL).unlink()
        res = self.run_audit()
        self.assertIn(f"extract.boot_pin[{BOOT_REL}]", self.failed_ids(res))
        self.assertIn("extract.extras.pins_vs_report", self.failed_ids(res))
        self.assertIn("extract.uroot_file_count", self.failed_ids(res))

    def test_noncanonical_manifest_rejected(self):
        res = self.run_audit(manifest_sha="f" * 64)
        self.assertIn("extract.manifest.canonical_sha", self.failed_ids(res))
        self.assertEqual(res["verdict"], "FAIL")
        # build-info metadata check also fails because it pins the canonical sha
        self.assertIn("build_info.prepared_manifest_sha", self.failed_ids(res))

    def test_manifest_bad_resolution_rejected(self):
        p = self.pins
        man = json.loads(p["manifest_bytes"].decode("utf-8"))
        man["videos"][0]["output"]["width"] = 1920
        new_bytes = (json.dumps(man, indent=2) + "\n").encode("utf-8")
        new_sha = sha256_bytes(new_bytes)
        for rel in (MANIFEST_REL,):
            for base in (p["EXTRACT"] / "uroot", p["STAGE"]):
                fp = base / rel
                fp.write_bytes(new_bytes)
        rep_path = p["OUT"] / "package-report.json"
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        for item in rep["staging"]["extras"]:
            if item["path"] == MANIFEST_REL:
                item["bytes"] = len(new_bytes)
                item["sha256"] = new_sha
        for item in rep["staging"]["files"]:
            if item["path"] == MANIFEST_REL:
                item["bytes"] = len(new_bytes)
                item["sha256"] = new_sha
        rep["staging"]["extra_asset_total_bytes"] = p["extra_total"] - len(p["manifest_bytes"]) + len(new_bytes)
        rep["extra_asset_total_bytes"] = rep["staging"]["extra_asset_total_bytes"]
        rep_path.write_text(json.dumps(rep), encoding="utf-8")
        new_pins = dict(p)
        new_pins["manifest_bytes"] = new_bytes
        new_pins["manifest_sha"] = new_sha
        new_pins["extra_total"] = rep["staging"]["extra_asset_total_bytes"]
        res = self.run_audit(pins=new_pins)
        self.assertIn("extract.manifest.semantics", self.failed_ids(res))

    def test_missing_shader_rejected(self):
        (self.pins["EXTRACT"] / "uroot" / SHADER_REL).unlink()
        res = self.run_audit()
        self.assertIn("extract.shaders.file_set", self.failed_ids(res))
        self.assertIn("extract.shader[clear.frag.sb]", self.failed_ids(res))

    def test_movie_mutation_rejected(self):
        fp = self.pins["EXTRACT"] / "uroot" / MOVIE_REL
        fp.write_bytes(self.pins["movie_bytes"] + b"X")
        res = self.run_audit()
        self.assertIn("extract.movies.count_and_total", self.failed_ids(res))
        self.assertIn("extract.movies.pins_vs_manifest", self.failed_ids(res))
        self.assertIn("extract.assets.pins_vs_report", self.failed_ids(res))

    def test_missing_movie_rejected(self):
        (self.pins["EXTRACT"] / "uroot" / MOVIE_REL).unlink()
        res = self.run_audit()
        self.assertIn("extract.movies.count_and_total", self.failed_ids(res))
        self.assertIn("extract.movies.pins_vs_manifest", self.failed_ids(res))

    def test_text_host_path_leak_rejected(self):
        leak_file = self.pins["EXTRACT"] / "uroot" / BOOT_REL
        leak_file.write_text('{"path": "C:/dgps4-a30/work/p93/out"}', encoding="utf-8")
        res = self.run_audit()
        self.assertIn("extract.text_host_path_scan", self.failed_ids(res))

    def test_provenance_paths_allowed_in_text(self):
        prov = self.pins["EXTRACT"] / "uroot" / "analysis" / "provenance.json"
        prov.parent.mkdir(parents=True, exist_ok=True)
        prov.write_text('{"source": "C:\\\\dgps4-cache\\\\original\\\\Paks"}', encoding="utf-8")
        res = self.run_audit()
        # New file only affects uroot file count; host-path scan must stay clean
        self.assertNotIn("extract.text_host_path_scan", self.failed_ids(res))

    def test_build_info_extra_count_zero_is_metadata_failure(self):
        out = self.pins["OUT"]
        bi = (out / "build-info.txt").read_text(encoding="utf-8").replace(
            "extra_file_count=3", "extra_file_count=0"
        )
        (out / "build-info.txt").write_text(bi, encoding="utf-8")
        refresh_sums(out)
        res = self.run_audit()
        self.assertEqual(res["verdict"], "FAIL")
        self.assertIn("build_info.extra_file_count_total", self.failed_ids(res))
        self.assertEqual(res["counts"]["critical_failed"], 0)
        self.assertEqual(res["counts"]["metadata_failed"], 1)

    def test_missing_manifest_sha_line_is_metadata_failure(self):
        out = self.pins["OUT"]
        lines = [
            ln
            for ln in (out / "build-info.txt").read_text(encoding="utf-8").splitlines()
            if not ln.startswith("prepared_movies_manifest_sha256=")
        ]
        (out / "build-info.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        refresh_sums(out)
        res = self.run_audit()
        self.assertIn("build_info.prepared_manifest_sha", self.failed_ids(res))
        self.assertEqual(res["counts"]["critical_failed"], 0)

    def test_staging_missing_pkg_reports_fail_not_crash(self):
        (self.pins["OUT"] / PKG_NAME).unlink()
        res = self.run_audit()
        self.assertEqual(res["verdict"], "FAIL")
        self.assertIn("out.pkg.exists", self.failed_ids(res))
        self.assertIn("out.pkg.sha256", self.failed_ids(res))

    def test_pkg_validate_fail_count_rejected(self):
        out = self.pins["OUT"]
        rep_path = out / "package-report.json"
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        rep["validation"]["pkg_validate"]["fail_checks"] = 1
        rep_path.write_text(json.dumps(rep), encoding="utf-8")
        refresh_sums(out)
        res = self.run_audit()
        self.assertIn("report.pkg_validate", self.failed_ids(res))

    def test_extract_mismatch_rejected(self):
        out = self.pins["OUT"]
        rep_path = out / "package-report.json"
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        rep["validation"]["pkg_extract"]["mismatches"] = [{"path": "x"}]
        rep_path.write_text(json.dumps(rep), encoding="utf-8")
        refresh_sums(out)
        res = self.run_audit()
        self.assertIn("report.pkg_extract", self.failed_ids(res))

    def test_corrupt_staging_file_rejected(self):
        fp = self.pins["STAGE"] / "eboot.bin"
        fp.write_bytes(fp.read_bytes() + b"X")
        res = self.run_audit()
        self.assertIn("stage.content_pins", self.failed_ids(res))
        self.assertNotIn("stage.file_count", self.failed_ids(res))
        # Extract tree is independent of stage dir, so extract checks still pass.
        self.assertNotIn("extract.eboot.sha_matches_out", self.failed_ids(res))


if __name__ == "__main__":
    unittest.main()
