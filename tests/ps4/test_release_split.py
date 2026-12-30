#!/usr/bin/env python3
"""Unit tests for scripts/ps4/release_split.py (task p66).

Everything here is synthetic: a tiny fake PKG in a temporary directory split
with a small chunk size to exercise multi-part splitting, verification,
joining, checksum coverage and negative/tamper cases. No original game content
is read or produced.

Run from the repository root:
    python -m unittest tests.ps4.test_release_split -v
    python tests/ps4/test_release_split.py -v
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SCRIPTS_PS4 = REPO_ROOT / "scripts" / "ps4"
if str(SCRIPTS_PS4) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_PS4))

import release_split as rs  # noqa: E402

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"


def fake_pkg_bytes(size: int = 1000, seed: int = 3) -> bytes:
    out = bytearray(b"\x7fCNT")
    x = (0x13579BDF + seed * 0x9E3779B9) & 0xFFFFFFFF
    while len(out) < size:
        x = (1664525 * x + 1013904223) & 0xFFFFFFFF
        out.append((x >> 16) & 0xFF)
    return bytes(out[:size])


def make_metadata(tmp: Path, pkg_bytes: bytes) -> dict:
    pkg_path = tmp / PKG_NAME
    pkg_path.write_bytes(pkg_bytes)
    digest = hashlib.sha256(pkg_bytes).hexdigest()
    report = {
        "schema": "dg.ps4-package-report/1",
        "generated_utc": "2026-12-30T00:00:00Z",
        "mode": "fixture",
        "dry_run": False,
        "status": "ok",
        "package": {
            "name": PKG_NAME,
            "bytes": len(pkg_bytes),
            "sha256": digest,
            "magic": "7f434e54",
        },
    }
    report_path = tmp / "package-report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    build_info = tmp / "build-info.txt"
    build_info.write_text(
        "\n".join(
            [
                "openorbis_version=v0.5.4",
                f"pkg_name={PKG_NAME}",
                f"pkg_bytes={len(pkg_bytes)}",
                f"pkg_sha256={digest}",
                "packaging=ok",
                "",
            ]
        ),
        encoding="utf-8",
    )
    reproduce = tmp / "reproduce.sh"
    reproduce.write_text("#!/usr/bin/env bash\necho reproduce\n", encoding="utf-8")
    return {
        "pkg_path": pkg_path,
        "pkg_bytes": pkg_bytes,
        "pkg_sha": digest,
        "report_path": report_path,
        "build_info_path": build_info,
        "reproduce_path": reproduce,
        "report": report,
    }


class PartNamingTests(unittest.TestCase):
    def test_part_suffix_sequence(self) -> None:
        self.assertEqual(rs.part_suffix(0), "aa")
        self.assertEqual(rs.part_suffix(1), "ab")
        self.assertEqual(rs.part_suffix(25), "az")
        self.assertEqual(rs.part_suffix(26), "ba")
        self.assertEqual(rs.part_suffix(51), "bz")
        self.assertEqual(rs.part_suffix(675), "zz")
        self.assertEqual(rs.part_suffix(676), "aaa")
        self.assertEqual(rs.part_suffix(27), "bb")

    def test_part_name(self) -> None:
        self.assertEqual(rs.part_name(PKG_NAME, 0), f"{PKG_NAME}.part-aa")
        self.assertEqual(rs.part_name(PKG_NAME, 1), f"{PKG_NAME}.part-ab")

    def test_default_chunk_and_limit(self) -> None:
        self.assertEqual(rs.DEFAULT_CHUNK_BYTES, 1900 * 1024 * 1024)
        self.assertEqual(rs.DEFAULT_CHUNK_BYTES, 1_992_294_400)
        self.assertLess(rs.DEFAULT_CHUNK_BYTES, rs.MAX_ASSET_BYTES)
        self.assertEqual(rs.MAX_ASSET_BYTES, 2 * 1024 * 1024 * 1024)

    def test_validate_chunk_size(self) -> None:
        self.assertEqual(rs.validate_chunk_size(1), 1)
        self.assertEqual(rs.validate_chunk_size(rs.MAX_ASSET_BYTES - 1), rs.MAX_ASSET_BYTES - 1)
        for bad in (0, -1, rs.MAX_ASSET_BYTES, rs.MAX_ASSET_BYTES + 1, True, "100"):
            with self.subTest(bad=bad):
                with self.assertRaises(rs.ReleaseError):
                    rs.validate_chunk_size(bad)  # type: ignore[arg-type]


class ReleaseSplitRoundtripTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="dgps4-release-split-")
        self.tmp = Path(self._tmp.name)
        self.meta = make_metadata(self.tmp, fake_pkg_bytes(1000))
        self.pkg_dir = self.tmp / "pkg"
        self.pkg_dir.mkdir()
        self.src_pkg = self.pkg_dir / PKG_NAME
        self.src_pkg.write_bytes(self.meta["pkg_bytes"])
        self.release_dir = self.tmp / "release"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _split(self, **kwargs):
        params = dict(
            pkg_path=self.src_pkg,
            out_dir=self.release_dir,
            chunk_bytes=300,
            report_path=self.meta["report_path"],
            build_info_path=self.meta["build_info_path"],
            reproduce_path=self.meta["reproduce_path"],
        )
        params.update(kwargs)
        return rs.split_release(**params)

    def test_split_verify_join_roundtrip(self) -> None:
        summary = self._split(generated_utc="2026-12-30T01:02:03Z")
        self.assertEqual(summary["parts"], 4)
        self.assertEqual(summary["chunk_bytes"], 300)
        self.assertEqual(summary["total_bytes"], 1000)
        self.assertEqual(summary["joined_sha256"], self.meta["pkg_sha"])
        self.assertEqual(summary["files_verified"], ["build-info.txt", "package-report.json", "reproduce.sh"])
        self.assertEqual(summary["sums_entries"], 8)  # 4 parts + 3 files + manifest

        manifest = json.loads((self.release_dir / "release-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "dg.ps4-release-split/1")
        self.assertEqual(manifest["generated_utc"], "2026-12-30T01:02:03Z")
        self.assertEqual(manifest["package"]["name"], PKG_NAME)
        self.assertEqual(manifest["package"]["bytes"], 1000)
        self.assertEqual(manifest["package"]["sha256"], self.meta["pkg_sha"])
        self.assertEqual(manifest["split"]["part_count"], 4)
        self.assertEqual(manifest["split"]["max_part_bytes"], 300)
        self.assertEqual([p["name"] for p in manifest["parts"]], [f"{PKG_NAME}.part-aa", f"{PKG_NAME}.part-ab", f"{PKG_NAME}.part-ac", f"{PKG_NAME}.part-ad"])
        self.assertEqual([p["bytes"] for p in manifest["parts"]], [300, 300, 300, 100])
        joined = b"".join((self.release_dir / p["name"]).read_bytes() for p in manifest["parts"])
        self.assertEqual(joined, self.meta["pkg_bytes"])

        # Every part strictly below 2 GiB (and <= chunk).
        for part in manifest["parts"]:
            self.assertLessEqual(part["bytes"], 300)
            self.assertLess(part["bytes"], rs.MAX_ASSET_BYTES)

        # verify passes, both without and with the full-pkg comparison.
        verify = rs.verify_release(self.release_dir)
        self.assertEqual(verify["joined_sha256"], self.meta["pkg_sha"])
        verify_full = rs.verify_release(self.release_dir, self.src_pkg)
        self.assertEqual(verify_full["full_pkg_verified"], str(self.src_pkg))

        # SHA256SUMS covers every shipped file + release-manifest.json and parses cleanly.
        sums = {}
        for line in (self.release_dir / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            digest, name = line.split(None, 1)
            sums[name.strip()] = digest
        self.assertIn("release-manifest.json", sums)
        self.assertIn(f"{PKG_NAME}.part-aa", sums)
        self.assertIn("build-info.txt", sums)
        self.assertIn(self.meta["pkg_sha"], (self.release_dir / "SHA256SUMS.txt").read_text(encoding="utf-8"))
        for name, digest in sums.items():
            self.assertEqual(rs.sha256_file(self.release_dir / name), digest)

        # join produces byte-identical PKG outside the release directory.
        out_pkg = self.tmp / "joined" / PKG_NAME
        joined_summary = rs.join_release(self.release_dir, out_pkg)
        self.assertEqual(joined_summary["joined_bytes"], 1000)
        self.assertEqual(joined_summary["joined_sha256"], self.meta["pkg_sha"])
        self.assertEqual(out_pkg.read_bytes(), self.meta["pkg_bytes"])
        with self.assertRaises(rs.ReleaseError):
            rs.join_release(self.release_dir, out_pkg)
        rs.join_release(self.release_dir, out_pkg, force=True)
        self.assertEqual(out_pkg.read_bytes(), self.meta["pkg_bytes"])

    def test_split_without_metadata(self) -> None:
        summary = self._split(
            report_path=None, build_info_path=None, reproduce_path=None
        )
        self.assertEqual(summary["files_verified"], [])
        self.assertEqual(summary["sums_entries"], 5)
        self.assertTrue((self.release_dir / "SHA256SUMS.txt").is_file())
        self.assertEqual(rs.verify_release(self.release_dir)["joined_sha256"], self.meta["pkg_sha"])

    def test_exact_multiple_chunk_count(self) -> None:
        data = fake_pkg_bytes(600, seed=9)
        pkg = self.pkg_dir / PKG_NAME
        pkg.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        out = self.tmp / "release-exact"
        # The metadata files describe the 1000-byte PKG, so omit them here and
        # test splitting the 600-byte PKG without report/build-info coupling.
        summary = rs.split_release(pkg_path=pkg, out_dir=out, chunk_bytes=300)
        self.assertEqual(summary["parts"], 2)
        self.assertEqual(summary["joined_sha256"], digest)
        manifest = json.loads((out / "release-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual([p["bytes"] for p in manifest["parts"]], [300, 300])

    def test_cli_split_verify_join(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = rs.main(
                [
                    "split",
                    "--pkg",
                    str(self.src_pkg),
                    "--out",
                    str(self.release_dir),
                    "--chunk-size",
                    "300",
                    "--report",
                    str(self.meta["report_path"]),
                    "--build-info",
                    str(self.meta["build_info_path"]),
                    "--generated-utc",
                    "2026-12-30T00:00:00Z",
                ]
            )
        self.assertEqual(rc, 0, err.getvalue())
        self.assertIn("split OK", out.getvalue())
        out = io.StringIO()
        with redirect_stdout(out):
            rc = rs.main(["verify", "--release-dir", str(self.release_dir), "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out.getvalue())["joined_sha256"], self.meta["pkg_sha"])
        joined = self.tmp / "cli-joined.pkg"
        with redirect_stdout(io.StringIO()):
            rc = rs.main(["join", "--release-dir", str(self.release_dir), "--out", str(joined)])
        self.assertEqual(rc, 0)
        self.assertEqual(joined.read_bytes(), self.meta["pkg_bytes"])

        # CLI reports failure with exit code 1 on missing release dir.
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            rc = rs.main(["verify", "--release-dir", str(self.tmp / "nope")])
        self.assertEqual(rc, 1)
        self.assertIn("error:", err.getvalue())

    def test_split_rejects_output_same_as_pkg_dir(self) -> None:
        with self.assertRaises(rs.ReleaseError):
            self._split(out_dir=self.pkg_dir)

    def test_split_rejects_existing_nonempty_without_force(self) -> None:
        self._split()
        with self.assertRaises(rs.ReleaseError):
            self._split()
        summary = self._split(force=True)
        self.assertEqual(summary["parts"], 4)

    def test_split_rejects_bad_pkg_magic_and_empty(self) -> None:
        bad = self.pkg_dir / PKG_NAME
        bad.write_bytes(b"NOPE" + b"\x00" * 100)
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.split_release(pkg_path=bad, out_dir=self.release_dir, chunk_bytes=300)
        self.assertIn("magic", str(ctx.exception))
        bad.write_bytes(b"")
        with self.assertRaises(rs.ReleaseError):
            rs.split_release(pkg_path=bad, out_dir=self.release_dir, chunk_bytes=300)

    def test_split_rejects_chunk_size_2gib(self) -> None:
        with self.assertRaises(rs.ReleaseError):
            self._split(chunk_bytes=rs.MAX_ASSET_BYTES)
        with self.assertRaises(rs.ReleaseError):
            self._split(chunk_bytes=0)

    def test_split_rejects_bad_report_and_build_info(self) -> None:
        cases = []
        for mutate, needle in (
            (lambda r: r.update({"dry_run": True}), "dry-run"),
            (lambda r: r.update({"status": "failed"}), "status"),
            (lambda r: r.update({"schema": "other/1"}), "schema"),
            (lambda r: r["package"].update({"bytes": 999}), "bytes"),
            (lambda r: r["package"].update({"sha256": "0" * 64}), "sha256"),
            (lambda r: r["package"].update({"name": "other.pkg"}), "name"),
            (lambda r: r["package"].update({"magic": "00000000"}), "magic"),
        ):
            cases.append((mutate, needle))
        for index, (mutate, needle) in enumerate(cases):
            report = json.loads(json.dumps(self.meta["report"]))
            mutate(report)
            path = self.tmp / f"bad-report-{index}.json"
            path.write_text(json.dumps(report), encoding="utf-8")
            with self.subTest(index=index, needle=needle):
                with self.assertRaises(rs.ReleaseError) as ctx:
                    self._split(report_path=path)
                self.assertIn(needle, str(ctx.exception))

        bad_build_info = self.tmp / "bad-build-info.txt"
        bad_build_info.write_text("pkg_name=other.pkg\npackaging=ok\n", encoding="utf-8")
        with self.assertRaises(rs.ReleaseError):
            self._split(build_info_path=bad_build_info)
        missing_reproduce = self.tmp / "missing-reproduce.sh"
        with self.assertRaises(rs.ReleaseError):
            self._split(reproduce_path=missing_reproduce)

    def test_verify_detects_tampering(self) -> None:
        self._split()

        def reset() -> None:
            if self.release_dir.exists():
                self._split(force=True)

        # 1. Tampered part payload -> part sha mismatch.
        reset()
        part = self.release_dir / f"{PKG_NAME}.part-ab"
        original = part.read_bytes()
        part.write_bytes(bytes([original[0] ^ 0xFF]) + original[1:])
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.verify_release(self.release_dir)
        self.assertIn("sha256", str(ctx.exception))

        # 2. Truncated part -> size mismatch.
        reset()
        part = self.release_dir / f"{PKG_NAME}.part-ab"
        part.write_bytes(part.read_bytes()[:-1])
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.verify_release(self.release_dir)
        self.assertIn("size", str(ctx.exception))

        # 3. Missing part.
        reset()
        (self.release_dir / f"{PKG_NAME}.part-ac").unlink()
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.verify_release(self.release_dir)
        self.assertIn("missing", str(ctx.exception))

        # 4. Unexpected file in release dir.
        reset()
        (self.release_dir / "stray.bin").write_bytes(b"x")
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.verify_release(self.release_dir)
        self.assertIn("unexpected", str(ctx.exception))
        (self.release_dir / "stray.bin").unlink()

        # 5. Unexpected subdirectory.
        reset()
        (self.release_dir / "extra-dir").mkdir()
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.verify_release(self.release_dir)
        self.assertIn("subdirectories", str(ctx.exception))
        (self.release_dir / "extra-dir").rmdir()

        # 6. Tampered metadata file -> file sha mismatch / report consistency error.
        reset()
        build_info = self.release_dir / "build-info.txt"
        before_size = build_info.stat().st_size
        text = build_info.read_text(encoding="utf-8")
        build_info.write_text(text.replace("v0.5.4", "v9.9.9", 1), encoding="utf-8")
        self.assertEqual(build_info.stat().st_size, before_size)
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.verify_release(self.release_dir)
        self.assertIn("sha256", str(ctx.exception))

        # 7. Tampered SHA256SUMS entry.
        reset()
        sums = self.release_dir / "SHA256SUMS.txt"
        lines = sums.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if line and not line.startswith("#") and f"{PKG_NAME}.part-aa" in line:
                lines[i] = "0" * 64 + "  " + f"{PKG_NAME}.part-aa"
                break
        sums.write_text("\n".join(lines) + "\n", encoding="utf-8")
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.verify_release(self.release_dir)
        self.assertIn("SHA256SUMS", str(ctx.exception))

        # 8. Manifest with part larger than declared chunk (and >= 2 GiB) rejected.
        reset()
        manifest_path = self.release_dir / "release-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["split"]["chunk_bytes"] = rs.MAX_ASSET_BYTES + 1
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.verify_release(self.release_dir)
        self.assertIn("chunk size", str(ctx.exception))
        reset()
        manifest_path = self.release_dir / "release-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["parts"][0]["bytes"] = 301
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.verify_release(self.release_dir)
        self.assertIn("exceeds chunk", str(ctx.exception))

    def test_verify_detects_tampered_metadata_consistency(self) -> None:
        # Replace release-manifest + SHA256SUMS with self-consistent hashes for
        # a tampered report file so only report-vs-manifest validation catches it.
        self._split()
        report_path = self.release_dir / "package-report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        report["package"]["sha256"] = "f" * 64
        report_path.write_text(json.dumps(report), encoding="utf-8")
        new_digest = rs.sha256_file(report_path)
        manifest_path = self.release_dir / "release-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for rec in manifest["files"]:
            if rec["name"] == "package-report.json":
                rec["bytes"] = report_path.stat().st_size
                rec["sha256"] = new_digest
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        new_manifest_digest = rs.sha256_file(manifest_path)
        sums_lines = [
            f"{p['sha256']}  {p['name']}" for p in manifest["parts"]
        ] + [
            f"{f['sha256']}  {f['name']}" for f in manifest["files"]
        ] + [f"{new_manifest_digest}  release-manifest.json"]
        (self.release_dir / "SHA256SUMS.txt").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")
        with self.assertRaises(rs.ReleaseError) as ctx:
            rs.verify_release(self.release_dir)
        self.assertIn("package report does not describe", str(ctx.exception))

    def test_join_rejects_output_inside_release_dir(self) -> None:
        self._split()
        with self.assertRaises(rs.ReleaseError):
            rs.join_release(self.release_dir, self.release_dir / "joined.pkg")
        self.assertFalse((self.release_dir / "joined.pkg").exists())

    def test_verify_full_pkg_mismatch(self) -> None:
        self._split()
        other = self.tmp / "other.pkg"
        other.write_bytes(b"\x7fCNT" + b"\x00" * 996)
        with self.assertRaises(rs.ReleaseError):
            rs.verify_release(self.release_dir, other)


if __name__ == "__main__":
    unittest.main(verbosity=2)
