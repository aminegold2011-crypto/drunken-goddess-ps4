#!/usr/bin/env python3
"""Tests for tools/ps4/release_gate/verify_p30_release.py (positive + fail-closed negatives)."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools" / "ps4" / "release_gate"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import verify_p30_release as vp  # noqa: E402

PKG_NAME = "IV0000-DGOD00001_00-TEST.pkg"
LABEL = "bundle-test-v2"
BUILD_ID = "game-bundle-v2-test"
BUDGET_BYTES = 2684354560


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_sums(path: Path, entries: list[tuple[str, str]], full_comment: str | None = None) -> None:
    lines: list[str] = []
    if full_comment:
        lines.append(full_comment)
    lines.append("# test fixture checksums")
    lines.extend(f"{digest}  {name}" for digest, name in entries)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


class P30Fixture:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.release_dir = root / "release"
        self.release_dir.mkdir(parents=True)
        self.reference_dir = root / "reference"
        self.reference_dir.mkdir(parents=True)
        self.pkg_path = root / PKG_NAME
        self.pkg_bytes = bytes([0x7F]) + b"CNT" + bytes((i * 37 + 11) & 0xFF for i in range(996))
        self.pkg_sha = sha(self.pkg_bytes)
        self.chunk_bytes = 300
        self.pkg_path.write_bytes(self.pkg_bytes)

        elf_bytes = b"\x7fELF" + bytes(range(64))
        eboot_bytes = b"\x4f\x15\x3d\x1d" + bytes(range(96))
        self.elf_sha = sha(elf_bytes)
        self.eboot_sha = sha(eboot_bytes)

        # --- reference metadata fixture: 2 packs, 5 entries (3 packed + 2 loose) ---
        pack1 = {"id": "core", "path": "packs/core.dgpack", "kind": "core", "bytes": 120,
                 "sha256": sha(b"pack-core")}
        pack2 = {"id": "ui", "path": "packs/ui.dgpack", "kind": "ui", "bytes": 80,
                 "sha256": sha(b"pack-ui")}
        packs = [pack1, pack2]
        loose1 = {"path": "video/a.mp4", "storage": "loose", "type": "video", "size": 30,
                  "sha256": sha(b"loose-a")}
        loose2 = {"path": "video/b.mp4", "storage": "loose", "type": "video", "size": 20,
                  "sha256": sha(b"loose-b")}
        entries = [
            {"path": "data/a", "storage": "pack", "pack": "core", "sha256": sha(b"e-a")},
            {"path": "data/b", "storage": "pack", "pack": "core", "sha256": sha(b"e-b")},
            {"path": "assets/c", "storage": "pack", "pack": "ui", "sha256": sha(b"e-c")},
            loose1,
            loose2,
        ]
        manifest = {
            "schema": vp.MANIFEST_SCHEMA,
            "manifest_version": 1,
            "game_id": "drunken-goddess-reflux",
            "build_id": BUILD_ID,
            "generated_utc": "2026-12-30T00:00:00Z",
            "generator": "test-fixture",
            "asset_root": "/app0/assets",
            "packs": packs,
            "entries": entries,
        }
        write_json(self.reference_dir / "manifest.json", manifest)
        manifest_bytes = (self.reference_dir / "manifest.json").read_bytes()
        manifest_sha = sha(manifest_bytes)

        payload: list[tuple[str, int, str]] = [("manifest.json", len(manifest_bytes), manifest_sha)]
        payload.extend((p["path"], p["bytes"], p["sha256"]) for p in packs)
        payload.extend((e["path"], e["size"], e["sha256"]) for e in (loose1, loose2))
        write_sums(self.reference_dir / "SHA256SUMS",
                   [(digest, path) for path, _size, digest in payload])

        index = {
            "schema": "dg.game-bundle-sha256-index/1",
            "algorithm": "sha256",
            "files": [{"path": path, "bytes": size, "sha256": digest} for path, size, digest in payload],
        }
        write_json(self.reference_dir / "sha256_index.json", index)

        lock_manifest = {"path": "manifest.json", "bytes": len(manifest_bytes), "sha256": manifest_sha}
        index_bytes = (self.reference_dir / "sha256_index.json").read_bytes()
        sums_bytes = (self.reference_dir / "SHA256SUMS").read_bytes()
        lock = {
            "schema": vp.LOCK_SCHEMA,
            "build_id": BUILD_ID,
            "complete": True,
            "gaps": {"missing_fragments": []},
            "manifest": {**lock_manifest, "packs": 2, "entries": 5, "loose": 2},
            "sha256_index": {"path": "sha256_index.json", "bytes": len(index_bytes),
                             "sha256": sha(index_bytes)},
            "sha256sums": {"path": "SHA256SUMS", "bytes": len(sums_bytes), "sha256": sha(sums_bytes)},
            "totals": {
                "budget_bytes": BUDGET_BYTES, "budget_compliant": True,
                "packs": 2, "entries_total": 5, "entries_packed": 3, "entries_loose": 2,
                "pack_bytes": 200, "loose_bytes": 50, "total_bytes": 250,
                "headroom_bytes": BUDGET_BYTES - 250,
            },
            "verification_passed": True,
        }
        write_json(self.reference_dir / "bundle_lock.json", lock)

        ref_files = {}
        for name in vp.REFERENCE_FILES:
            raw = (self.reference_dir / name).read_bytes()
            ref_files[name] = {"bytes": len(raw), "sha256": sha(raw)}
        reference = {
            "schema": vp.REFERENCE_SCHEMA,
            "generated_utc": "2026-12-30T00:00:00Z",
            "generator": "test-fixture",
            "label": LABEL,
            "build_id": BUILD_ID,
            "validator_line": "VALID",
            "files": ref_files,
            "counts": {"packs": 2, "entries": 5, "loose_entries": 2},
            "totals": {"pack_bytes": 200, "loose_bytes": 50, "total_bytes": 250},
            "budget_bytes": BUDGET_BYTES,
        }
        write_json(self.reference_dir / "reference.json", reference)
        self.reference_sha = sha((self.reference_dir / "reference.json").read_bytes())

        # --- package report fixture ---
        staged = [
            {"path": "assets/a.bin", "bytes": 40, "sha256": sha(b"s-a")},
            {"path": "assets/b.bin", "bytes": 60, "sha256": sha(b"s-b")},
            {"path": "assets/c.bin", "bytes": 20, "sha256": sha(b"s-c")},
            {"path": "movies/extra.bin", "bytes": 7, "sha256": sha(b"s-x")},
        ]
        stage_total = sum(rec["bytes"] for rec in staged)
        pkg_info = {
            "name": PKG_NAME,
            "bytes": len(self.pkg_bytes),
            "sha256": self.pkg_sha,
            "magic": vp.PKG_MAGIC_HEX,
        }
        pv = {"exit_code": 0, "ok_checks": 28, "fail_checks": 0, "ok_types": "test"}
        self.report = {
            "schema": vp.REPORT_SCHEMA,
            "generated_utc": "2026-12-30T00:00:00Z",
            "mode": "full",
            "dry_run": False,
            "status": "ok",
            "metadata": {"title_id": "CUSA00001", "content_id": "IV0000-DGOD00001_00"},
            "app": {
                "elf": {"path": "app.elf", "bytes": 68, "sha256": self.elf_sha,
                        "magic": vp.ELF_MAGIC_HEX},
                "oelf": {"path": "app.oelf", "bytes": 72, "sha256": sha(b"oelf"),
                         "magic": vp.ELF_MAGIC_HEX},
                "eboot": {"path": "eboot.bin", "bytes": 100, "sha256": self.eboot_sha,
                          "magic": vp.FSELF_MAGIC_HEX},
                "fself": "created-from-elf",
            },
            "bundle": {
                "mode": "full",
                "manifest": {
                    "path": "manifest.json", "bytes": len(manifest_bytes),
                    "sha256": manifest_sha, "schema": vp.MANIFEST_SCHEMA,
                    "game_id": "drunken-goddess-reflux", "build_id": BUILD_ID,
                },
                "lock": {"build_id": BUILD_ID, "complete": True, "fragment_count": 2,
                         "sha256": ref_files["bundle_lock.json"]["sha256"]},
                "counts": {"packs": 2, "entries": 5, "packed_entries": 3,
                           "loose_entries": 2, "loose_hashes_verified": 2},
                "totals": {
                    "pack_bytes": 200, "loose_bytes": 50, "total_bytes": 250,
                    "budget_bytes": BUDGET_BYTES, "budget_headroom": BUDGET_BYTES - 250,
                    "budget_compliant": True,
                },
                "reference": {
                    "is_reference_bundle": True,
                    "reference_verified": True,
                    "allow_nonreference": False,
                    "reference_dir": str(self.reference_dir),
                    "reference_kind": "versioned-reference-json",
                    "reference_label": LABEL,
                    "reference_meta": {
                        "schema": vp.REFERENCE_SCHEMA,
                        "label": LABEL,
                        "build_id": BUILD_ID,
                        "reference_file_sha256": self.reference_sha,
                        "expected_counts": {"packs": 2, "entries": 5, "loose_entries": 2},
                        "expected_totals": {"pack_bytes": 200, "loose_bytes": 50,
                                            "total_bytes": 250},
                    },
                },
                "validator": {"script": "validate_asset_manifest.py", "exit_code": 0,
                              "line": "VALID", "verify_payloads": True},
            },
            "extra_asset_file_count": 1,
            "extra_asset_total_bytes": 7,
            "staging": {
                "planned": True,
                "staging_dir": "staging",
                "assets": staged[:3],
                "asset_file_count": 3,
                "asset_total_bytes": 120,
                "extra_asset_file_count": 1,
                "extra_asset_total_bytes": 7,
                "extras": staged[3:],
                "files": staged,
                "file_count": 4,
                "total_bytes": stage_total,
                "methods": {"test": True},
            },
            "package": {
                **pkg_info,
                "pkg_validate": dict(pv),
                "pkg_listentries": {"entries": 14, "has_param_sfo": True, "has_icon0_png": True},
                "sfo": {"fields": {"TITLE_ID": "CUSA00001"}},
            },
            "validation": {
                "bundle_manifest": {"script": "validate_asset_manifest.py", "exit_code": 0,
                                    "line": "VALID", "verify_payloads": True},
                "budget": {"budget_bytes": BUDGET_BYTES, "total_bytes": 250,
                           "headroom_bytes": BUDGET_BYTES - 250, "compliant": True},
                "reference_verified": True,
                "pkg_validate": dict(pv),
                "pkg_listentries": {"entries": 14, "has_param_sfo": True, "has_icon0_png": True},
                "pkg_extract": {"exit_code": 0, "checked_files": 4, "matched_files": 4,
                                "mismatches": [], "extract_removed": True},
            },
        }
        write_json(self.release_dir / "package-report.json", self.report)
        self.report_file_sha = sha((self.release_dir / "package-report.json").read_bytes())

        build_info = {
            "openorbis_version": "v0.5.4",
            "package_mode": "full",
            "package_dry_run": "0",
            "report_status": "ok",
            "bundle_build_id": BUILD_ID,
            "bundle_manifest_sha256": manifest_sha,
            "bundle_packs": "2",
            "bundle_entries": "5",
            "bundle_loose_entries": "2",
            "bundle_total_bytes": "250",
            "bundle_reference_verified": "true",
            "bundle_reference_kind": "versioned-reference-json",
            "bundle_reference_label": LABEL,
            "pkg_name": PKG_NAME,
            "pkg_bytes": str(len(self.pkg_bytes)),
            "pkg_sha256": self.pkg_sha,
            "pkg_report_sha256": self.report_file_sha,
            "repo_commit_at_build": "0123456789abcdef0123456789abcdef01234567",
            "repo_tree_dirty": "0",
            "packaging": "ok",
            "pkg_magic": vp.PKG_MAGIC_HEX,
            "pkg_validate_ok_checks": "28",
            "pkg_validate_fail_checks": "0",
            "pkg_extract_checked_files": "4",
            "pkg_extract_matched_files": "4",
            "split_release": "1",
            "split_chunk_bytes": str(self.chunk_bytes),
            "app_fself": "created-from-elf",
            "app_eboot_sha256": self.eboot_sha,
            "elf_sha256": self.elf_sha,
            "eboot_sha256": self.eboot_sha,
        }
        (self.release_dir / "build-info.txt").write_text(
            "\n".join(f"{k}={v}" for k, v in build_info.items()) + "\n", encoding="utf-8"
        )
        reproduce = (
            "#!/usr/bin/env bash\n"
            "# Generated by test fixture\n"
            "# repo_commit_at_build='0123456789abcdef0123456789abcdef01234567'\n"
            "set -euo pipefail\n"
            "export PS4_PACKAGE_MODE='full'\n"
            "export PS4_PACKAGE_DRY_RUN='0'\n"
            "export PS4_SPLIT_RELEASE='1'\n"
            f"export PS4_SPLIT_CHUNK_BYTES='{self.chunk_bytes}'\n"
            'if [[ ! -f "$REPO_ROOT/scripts/ps4/ci/build-ps4-full-package.sh" ]]; then exit 1; fi\n'
            '"$REPO_ROOT/scripts/ps4/ci/build-ps4-full-package.sh"\n'
        )
        (self.release_dir / "reproduce.sh").write_text(reproduce, encoding="utf-8")

        # --- split manifest + parts + sums ---
        parts = []
        combined = hashlib.sha256()
        offset = 0
        idx = 0
        while offset < len(self.pkg_bytes):
            chunk = self.pkg_bytes[offset:offset + self.chunk_bytes]
            name = vp.expected_part_name(PKG_NAME, idx)
            (self.release_dir / name).write_bytes(chunk)
            parts.append({"name": name, "bytes": len(chunk), "sha256": sha(chunk)})
            combined.update(chunk)
            offset += len(chunk)
            idx += 1
        assert combined.hexdigest() == self.pkg_sha
        self.manifest = {
            "schema": vp.RELEASE_SCHEMA,
            "generated_utc": "2026-12-30T00:00:00Z",
            "package": {**pkg_info},
            "split": {
                "algorithm": "concatenate parts in listed order",
                "chunk_bytes": self.chunk_bytes,
                "part_count": len(parts),
                "part_size_limit_bytes": vp.MAX_ASSET_BYTES,
                "max_part_bytes": max(p["bytes"] for p in parts),
                "naming": f"{PKG_NAME}.part-aa .. {parts[-1]['name']}",
            },
            "parts": parts,
            "files": [],
            "join": {
                "command": "python scripts/ps4/release_split.py join --release-dir <dir> --out <path>",
                "verify_command": "python scripts/ps4/release_split.py verify --release-dir <dir>",
                "sha256sums": vp.SUMS_NAME,
            },
        }
        self.resign_release()

    def resign_release(self) -> None:
        """Refresh manifest.files + SHA256SUMS from the metadata files currently on disk."""
        names = ["package-report.json", "build-info.txt", "reproduce.sh"]
        self.manifest["files"] = []
        for name in names:
            path = self.release_dir / name
            if path.is_file():
                raw = path.read_bytes()
                self.manifest["files"].append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
        write_json(self.release_dir / "release-manifest.json", self.manifest)
        manifest_bytes = (self.release_dir / "release-manifest.json").read_bytes()
        entries: list[tuple[str, str]] = []
        for part in self.manifest["parts"]:
            entries.append((part["sha256"], part["name"]))
        for rec in self.manifest["files"]:
            entries.append((rec["sha256"], rec["name"]))
        entries.append((sha(manifest_bytes), "release-manifest.json"))
        comment = (f"# full_package={PKG_NAME} bytes={len(self.pkg_bytes)} "
                   f"sha256={self.pkg_sha}")
        write_sums(self.release_dir / "SHA256SUMS.txt", entries, full_comment=comment)

    def load_report(self) -> dict:
        return json.loads((self.release_dir / "package-report.json").read_text(encoding="utf-8"))

    def save_report(self, report: dict) -> None:
        write_json(self.release_dir / "package-report.json", report)
        self.resign_release()

    def load_manifest(self) -> dict:
        return json.loads((self.release_dir / "release-manifest.json").read_text(encoding="utf-8"))

    def save_manifest(self, manifest: dict) -> None:
        self.manifest = manifest
        write_json(self.release_dir / "release-manifest.json", manifest)
        manifest_bytes = (self.release_dir / "release-manifest.json").read_bytes()
        entries = [(p["sha256"], p["name"]) for p in manifest["parts"]]
        entries += [(f["sha256"], f["name"]) for f in manifest["files"]]
        entries.append((sha(manifest_bytes), "release-manifest.json"))
        comment = (f"# full_package={PKG_NAME} bytes={len(self.pkg_bytes)} "
                   f"sha256={self.pkg_sha}")
        write_sums(self.release_dir / "SHA256SUMS.txt", entries, full_comment=comment)

    def verify(self, **kwargs) -> dict:
        params = dict(
            expected_label=LABEL,
            expected_bundle_packs=2,
            expected_bundle_entries=5,
            expected_bundle_loose=2,
            expected_bundle_pack_bytes=200,
            expected_bundle_loose_bytes=50,
            expected_bundle_total_bytes=250,
            reference_dir=self.reference_dir,
            full_pkg=self.pkg_path,
        )
        params.update(kwargs)
        return vp.verify_release(self.release_dir, **params)

    def make_single_release(self) -> Path:
        """Build a single-file release directory (one full .pkg, no split parts)."""
        single = self.root / "release_single"
        if single.exists():
            shutil.rmtree(single)
        single.mkdir()
        for name in ("package-report.json", "build-info.txt", "reproduce.sh"):
            (single / name).write_bytes((self.release_dir / name).read_bytes())
        bi_lines = []
        for line in (single / "build-info.txt").read_text(encoding="utf-8").splitlines():
            if line.startswith("split_release="):
                line = "split_release=0"
            bi_lines.append(line)
        (single / "build-info.txt").write_text("\n".join(bi_lines) + "\n", encoding="utf-8")
        rep = (single / "reproduce.sh").read_text(encoding="utf-8")
        rep = rep.replace("export PS4_SPLIT_RELEASE='1'", "export PS4_SPLIT_RELEASE='0'")
        rep = rep.replace(
            "# Generated by test fixture\n",
            "# Generated by test fixture\n# repo_commit_at_build='0123456789abcdef0123456789abcdef01234567'\n",
        )
        (single / "reproduce.sh").write_text(rep, encoding="utf-8")
        (single / PKG_NAME).write_bytes(self.pkg_bytes)
        files = []
        for name in ("package-report.json", "build-info.txt", "reproduce.sh"):
            raw = (single / name).read_bytes()
            files.append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
        manifest = {
            "schema": vp.SINGLE_RELEASE_SCHEMA,
            "generated_utc": "2026-12-30T00:00:00Z",
            "package": {
                "name": PKG_NAME,
                "bytes": len(self.pkg_bytes),
                "sha256": self.pkg_sha,
                "magic": vp.PKG_MAGIC_HEX,
            },
            "files": files,
        }
        write_json(single / "release-manifest.json", manifest)
        self.resign_single_release(single, manifest)
        return single

    def resign_single_release(self, single: Path, manifest: dict | None = None) -> None:
        if manifest is None:
            manifest = json.loads((single / "release-manifest.json").read_text(encoding="utf-8"))
        names = ["package-report.json", "build-info.txt", "reproduce.sh"]
        manifest["files"] = []
        for name in names:
            path = single / name
            if path.is_file():
                raw = path.read_bytes()
                manifest["files"].append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
        write_json(single / "release-manifest.json", manifest)
        entries = [(self.pkg_sha, PKG_NAME)]
        entries += [(f["sha256"], f["name"]) for f in manifest["files"]]
        entries.append((sha((single / "release-manifest.json").read_bytes()), "release-manifest.json"))
        comment = (f"# full_package={PKG_NAME} bytes={len(self.pkg_bytes)} "
                   f"sha256={self.pkg_sha}")
        write_sums(single / "SHA256SUMS.txt", entries, full_comment=comment)

    def verify_single(self, single: Path, **kwargs) -> dict:
        params = dict(
            expected_label=LABEL,
            expected_bundle_packs=2,
            expected_bundle_entries=5,
            expected_bundle_loose=2,
            expected_bundle_pack_bytes=200,
            expected_bundle_loose_bytes=50,
            expected_bundle_total_bytes=250,
            reference_dir=self.reference_dir,
            full_pkg=single / PKG_NAME,
        )
        params.update(kwargs)
        return vp.verify_release(single, **params)

    def verify_ref(self, **kwargs) -> dict:
        params = dict(
            expected_label=LABEL,
            expected_bundle_packs=2,
            expected_bundle_entries=5,
            expected_bundle_loose=2,
            expected_bundle_pack_bytes=200,
            expected_bundle_loose_bytes=50,
            expected_bundle_total_bytes=250,
        )
        params.update(kwargs)
        return vp.verify_reference_only(self.reference_dir, **params)


class P30VerifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="p30-verify-test-")
        self.root = Path(self._tmp.name)
        self.fx = P30Fixture(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def assertFail(self, result: dict, needle: str | None = None) -> None:
        self.assertFalse(result["ok"], f"expected FAIL, got ok with errors={result['errors']}")
        self.assertEqual(result["verdict"], "FAIL")
        self.assertGreater(result["counts"]["failed"], 0)
        if needle:
            haystack = json.dumps(result["errors"])
            self.assertIn(needle, haystack)

    def test_positive_release_pass(self) -> None:
        result = self.fx.verify(expected_sha256=self.fx.pkg_sha, expected_bytes=len(self.fx.pkg_bytes))
        self.assertTrue(result["ok"], msg=json.dumps(result["errors"], indent=2))
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["counts"]["failed"], 0)
        self.assertGreater(result["counts"]["passed"], 80)
        summary = result["summary"]["split"]
        self.assertEqual(summary["parts"], 4)
        self.assertEqual(summary["joined_sha256"], self.fx.pkg_sha)
        self.assertEqual(summary["joined_bytes"], len(self.fx.pkg_bytes))
        self.assertEqual(summary["sums_entries"], 8)  # 4 parts + 3 files + manifest
        self.assertTrue(result["summary"]["report"]["bundle"]["reference"]["reference_verified"])
        self.assertEqual(result["summary"]["report"]["pkg_validate"]["ok_checks"], 28)
        self.assertEqual(result["summary"]["reference"]["label"], LABEL)

    def test_positive_reference_only_pass(self) -> None:
        result = self.fx.verify_ref()
        self.assertTrue(result["ok"], msg=json.dumps(result["errors"], indent=2))
        self.assertEqual(result["summary"]["reference"]["counts"],
                         {"packs": 2, "entries": 5, "loose_entries": 2})
        self.assertEqual(result["summary"]["reference"]["totals"]["total_bytes"], 250)

    def test_cli_positive_json_out(self) -> None:
        out_json = self.root / "out" / "result.json"
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            rc = vp.main([
                "--release-dir", str(self.fx.release_dir),
                "--reference-dir", str(self.fx.reference_dir),
                "--full-pkg", str(self.fx.pkg_path),
                "--expected-label", LABEL,
                "--expected-bundle-packs", "2",
                "--expected-bundle-entries", "5",
                "--expected-bundle-loose", "2",
                "--expected-bundle-pack-bytes", "200",
                "--expected-bundle-loose-bytes", "50",
                "--expected-bundle-total-bytes", "250",
                "--expected-sha256", self.fx.pkg_sha,
                "--expected-bytes", str(len(self.fx.pkg_bytes)),
                "--json-out", str(out_json),
            ])
        self.assertEqual(rc, 0, msg=stderr.getvalue())
        self.assertIn("[p30-verify] PASS", stdout.getvalue())
        self.assertTrue(out_json.is_file())
        data = json.loads(out_json.read_text(encoding="utf-8"))
        self.assertTrue(data["ok"])
        self.assertEqual(data["schema"], vp.RESULT_SCHEMA)

    def test_cli_failure_exit_one_and_missing_args_exit_two(self) -> None:
        (self.fx.release_dir / "unexpected.txt").write_text("x", encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            rc = vp.main(["--release-dir", str(self.fx.release_dir), "--expected-label", LABEL])
        self.assertEqual(rc, 1)
        self.assertIn("FAIL release.dir.contents", stderr.getvalue())
        stderr2 = io.StringIO()
        with contextlib.redirect_stderr(stderr2):
            with self.assertRaises(SystemExit) as ctx:
                vp.main([])
        self.assertEqual(ctx.exception.code, 2)

    def test_missing_release_dir_fails(self) -> None:
        result = vp.verify_release(self.root / "does-not-exist", expected_label=LABEL)
        self.assertFail(result, "release.dir.exists")

    def test_missing_manifest_fails(self) -> None:
        (self.fx.release_dir / "release-manifest.json").unlink()
        self.assertFail(self.fx.verify(), "manifest.exists")

    def test_manifest_schema_mismatch_fails(self) -> None:
        manifest = self.fx.load_manifest()
        manifest["schema"] = "dg.ps4-release-split/999"
        self.fx.save_manifest(manifest)
        self.assertFail(self.fx.verify(), "manifest.schema")

    def test_tampered_part_byte_fails(self) -> None:
        part = self.fx.release_dir / f"{PKG_NAME}.part-ab"
        data = bytearray(part.read_bytes())
        data[0] ^= 0xFF
        part.write_bytes(bytes(data))
        result = self.fx.verify()
        self.assertFail(result, "sha256")
        self.assertIn("joined.sha256", json.dumps(result["errors"]))

    def test_truncated_part_fails(self) -> None:
        part = self.fx.release_dir / f"{PKG_NAME}.part-ab"
        part.write_bytes(part.read_bytes()[:-1])
        self.assertFail(self.fx.verify(), "part-1.size")

    def test_part_over_two_gib_manifest_record_fails(self) -> None:
        manifest = self.fx.load_manifest()
        manifest["parts"][0]["bytes"] = vp.MAX_ASSET_BYTES
        self.fx.save_manifest(manifest)
        self.assertFail(self.fx.verify(), "manifest.part-0.record")

    def test_chunk_size_limit_fails(self) -> None:
        manifest = self.fx.load_manifest()
        manifest["split"]["chunk_bytes"] = vp.MAX_ASSET_BYTES
        self.fx.save_manifest(manifest)
        self.assertFail(self.fx.verify(), "manifest.split.chunk_bytes")

    def test_unexpected_file_in_release_fails(self) -> None:
        (self.fx.release_dir / "unexpected.bin").write_bytes(b"nope")
        self.assertFail(self.fx.verify(), "release.dir.contents")

    def test_missing_reproduce_fails(self) -> None:
        (self.fx.release_dir / "reproduce.sh").unlink()
        result = self.fx.verify()
        self.assertFail(result, "reproduce.exists")

    def test_tampered_metadata_file_fails_before_manifest_resign(self) -> None:
        path = self.fx.release_dir / "build-info.txt"
        path.write_text(path.read_text(encoding="utf-8").replace("packaging=ok", "packaging=bad"),
                        encoding="utf-8")
        result = self.fx.verify()
        self.assertFail(result, "sha256")

    def test_tampered_sums_digest_fails(self) -> None:
        sums = self.fx.release_dir / "SHA256SUMS.txt"
        lines = sums.read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(lines):
            if line and not line.startswith("#") and f"{PKG_NAME}.part-aa" in line:
                lines[idx] = "0" * 64 + f"  {PKG_NAME}.part-aa"
                break
        sums.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.assertFail(self.fx.verify(), "sums.hashes")

    def test_missing_sums_entry_fails(self) -> None:
        sums = self.fx.release_dir / "SHA256SUMS.txt"
        lines = [line for line in sums.read_text(encoding="utf-8").splitlines()
                 if "reproduce.sh" not in line]
        sums.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.assertFail(self.fx.verify(), "sums.coverage")

    def test_bad_sums_full_package_comment_fails(self) -> None:
        sums = self.fx.release_dir / "SHA256SUMS.txt"
        text = sums.read_text(encoding="utf-8").replace(f"sha256={self.fx.pkg_sha}", "sha256=" + "0" * 64)
        sums.write_text(text, encoding="utf-8")
        self.assertFail(self.fx.verify(), "sums.comment.full_package")

    def test_report_fixture_mode_fails(self) -> None:
        report = self.fx.load_report()
        report["mode"] = "fixture"
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "report.mode")

    def test_report_dry_run_fails(self) -> None:
        report = self.fx.load_report()
        report["dry_run"] = True
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "report.dry_run")

    def test_report_reference_not_verified_fails(self) -> None:
        report = self.fx.load_report()
        report["bundle"]["reference"]["reference_verified"] = False
        report["validation"]["reference_verified"] = False
        self.fx.save_report(report)
        result = self.fx.verify()
        self.assertFail(result, "report.bundle.reference.verified")
        self.assertIn("report.validation.reference_verified", json.dumps(result["errors"]))

    def test_report_pinned_v1_reference_kind_fails(self) -> None:
        report = self.fx.load_report()
        report["bundle"]["reference"]["reference_kind"] = "pinned-x12-v1"
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "report.bundle.reference.kind")

    def test_report_wrong_label_fails(self) -> None:
        report = self.fx.load_report()
        report["bundle"]["reference"]["reference_label"] = "real-v1-bundle-reference-test"
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "report.bundle.reference.label")

    def test_report_allow_nonreference_true_fails(self) -> None:
        report = self.fx.load_report()
        report["bundle"]["reference"]["allow_nonreference"] = True
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "allow_nonreference")

    def test_report_pkg_validate_failure_fails(self) -> None:
        report = self.fx.load_report()
        report["package"]["pkg_validate"]["fail_checks"] = 1
        report["validation"]["pkg_validate"]["fail_checks"] = 1
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "report.pkg_validate")

    def test_report_pkg_validate_too_few_ok_checks_fails(self) -> None:
        report = self.fx.load_report()
        report["package"]["pkg_validate"]["ok_checks"] = 27
        report["validation"]["pkg_validate"]["ok_checks"] = 27
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "report.pkg_validate")

    def test_report_pkg_validate_sections_differ_fails(self) -> None:
        report = self.fx.load_report()
        report["validation"]["pkg_validate"]["ok_checks"] = 29
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "report.pkg_validate.consistent")

    def test_report_extract_mismatch_fails(self) -> None:
        report = self.fx.load_report()
        report["validation"]["pkg_extract"]["matched_files"] = 3
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "report.pkg_extract")

    def test_report_budget_not_compliant_fails(self) -> None:
        report = self.fx.load_report()
        report["bundle"]["totals"]["budget_compliant"] = False
        report["validation"]["budget"]["compliant"] = False
        self.fx.save_report(report)
        result = self.fx.verify()
        self.assertFail(result, "report.bundle.totals")
        self.assertIn("report.validation.budget", json.dumps(result["errors"]))

    def test_report_missing_app_eboot_fails(self) -> None:
        report = self.fx.load_report()
        report["app"]["eboot"] = None
        report["app"]["fself"] = "would-run-create-fself"
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "report.app.eboot")

    def test_report_wrong_package_identity_fails(self) -> None:
        report = self.fx.load_report()
        report["package"]["sha256"] = "f" * 64
        self.fx.save_report(report)
        self.assertFail(self.fx.verify(), "report.package.identity")

    def test_build_info_semantic_mismatch_fails(self) -> None:
        path = self.fx.release_dir / "build-info.txt"
        text = path.read_text(encoding="utf-8").replace("package_mode=full", "package_mode=fixture")
        path.write_text(text, encoding="utf-8")
        self.fx.resign_release()
        self.assertFail(self.fx.verify(), "build_info.package_mode")

    def test_build_info_wrong_pkg_sha_fails(self) -> None:
        path = self.fx.release_dir / "build-info.txt"
        text = path.read_text(encoding="utf-8").replace(f"pkg_sha256={self.fx.pkg_sha}",
                                                       "pkg_sha256=" + "0" * 64)
        path.write_text(text, encoding="utf-8")
        self.fx.resign_release()
        self.assertFail(self.fx.verify(), "build_info.pkg_sha256")

    def test_build_info_dry_run_fails(self) -> None:
        path = self.fx.release_dir / "build-info.txt"
        text = path.read_text(encoding="utf-8").replace("package_dry_run=0", "package_dry_run=1")
        path.write_text(text, encoding="utf-8")
        self.fx.resign_release()
        self.assertFail(self.fx.verify(), "build_info.package_dry_run")

    def test_reproduce_not_full_mode_fails(self) -> None:
        path = self.fx.release_dir / "reproduce.sh"
        text = path.read_text(encoding="utf-8").replace("PS4_PACKAGE_MODE='full'",
                                                        "PS4_PACKAGE_MODE='fixture'")
        path.write_text(text, encoding="utf-8")
        self.fx.resign_release()
        self.assertFail(self.fx.verify(), "reproduce.full_mode")

    def test_reproduce_chunk_mismatch_fails(self) -> None:
        path = self.fx.release_dir / "reproduce.sh"
        text = path.read_text(encoding="utf-8").replace("PS4_SPLIT_CHUNK_BYTES='300'",
                                                        "PS4_SPLIT_CHUNK_BYTES='299'")
        path.write_text(text, encoding="utf-8")
        self.fx.resign_release()
        self.assertFail(self.fx.verify(), "reproduce.chunk_matches_manifest")

    def test_unsafe_manifest_file_name_fails_without_escape(self) -> None:
        manifest = self.fx.load_manifest()
        manifest["files"].append({"name": "../escape.txt", "bytes": 1, "sha256": "0" * 64})
        self.fx.save_manifest(manifest)
        self.assertFail(self.fx.verify(), "manifest.file-3")

    def test_full_pkg_mismatch_fails(self) -> None:
        bad = self.root / "bad-full.pkg"
        data = bytearray(self.fx.pkg_bytes)
        data[10] ^= 0xFF
        bad.write_bytes(bytes(data))
        self.assertFail(self.fx.verify(full_pkg=bad), "full_pkg.sha256")

    def test_expected_sha_and_bytes_mismatch_fails(self) -> None:
        result = self.fx.verify(expected_sha256="0" * 64, expected_bytes=999)
        self.assertFail(result, "manifest.expected.sha256")
        self.assertIn("manifest.expected.bytes", json.dumps(result["errors"]))

    def test_reference_anchor_mismatch_fails(self) -> None:
        result = self.fx.verify_ref(expected_bundle_entries=999, expected_bundle_total_bytes=999)
        self.assertFail(result, "reference.expected.entries")
        self.assertIn("reference.expected.total_bytes", json.dumps(result["errors"]))

    def test_reference_manifest_tamper_fails(self) -> None:
        path = self.fx.reference_dir / "manifest.json"
        path.write_text(path.read_text(encoding="utf-8").replace("game-bundle-v2-test", "other"),
                        encoding="utf-8")
        result = self.fx.verify_ref()
        self.assertFail(result, "reference.files.manifest.json")

    def test_reference_missing_file_fails(self) -> None:
        (self.fx.reference_dir / "SHA256SUMS").unlink()
        result = self.fx.verify_ref()
        self.assertFail(result, "reference.files.SHA256SUMS")
        self.assertIn("reference.SHA256SUMS.exists", json.dumps(result["errors"]))

    def test_reference_cross_check_report_hash_mismatch_fails(self) -> None:
        report = self.fx.load_report()
        report["bundle"]["reference"]["reference_meta"]["reference_file_sha256"] = "0" * 64
        self.fx.save_report(report)
        result = self.fx.verify()
        self.assertFail(result, "reference.cross.reference_file_sha256")

    def test_reference_only_unexpected_file_fails(self) -> None:
        (self.fx.reference_dir / "extra.txt").write_text("x", encoding="utf-8")
        self.assertFail(self.fx.verify_ref(), "reference.dir.contents")

    def test_missing_reference_dir_fails(self) -> None:
        result = vp.verify_reference_only(self.root / "nope", expected_label=LABEL)
        self.assertFail(result, "reference.dir.exists")

    def test_single_file_release_pass(self) -> None:
        single = self.fx.make_single_release()
        result = self.fx.verify_single(
            single,
            expected_sha256=self.fx.pkg_sha,
            expected_bytes=len(self.fx.pkg_bytes),
        )
        self.assertTrue(result["ok"], msg=json.dumps(result["errors"], indent=2))
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["summary"]["package"]["sha256"], self.fx.pkg_sha)
        self.assertTrue(result["summary"]["single_file"])
        self.assertEqual(result["summary"]["split"]["parts_detail"], [])
        self.assertEqual(result["summary"]["split"]["parts"], 0)
        self.assertEqual(result["summary"]["build_info"]["split_release"], "0")
        self.assertEqual(result["summary"]["reproduce"]["repo_commit"],
                         "0123456789abcdef0123456789abcdef01234567")
        self.assertTrue(result["full_pkg"])
        self.assertEqual(result["summary"]["report"]["pkg_extract"]["checked_files"], 4)

    def test_single_file_tampered_pkg_fails(self) -> None:
        single = self.fx.make_single_release()
        pkg = single / PKG_NAME
        data = bytearray(pkg.read_bytes())
        data[10] ^= 0xFF
        pkg.write_bytes(bytes(data))
        result = self.fx.verify_single(single)
        self.assertFail(result, "package.sha256")
        self.assertIn("package.sha256", {e["check"] for e in result["errors"]})

    def test_single_file_split_reproduce_fails(self) -> None:
        single = self.fx.make_single_release()
        rep_path = single / "reproduce.sh"
        rep = rep_path.read_text(encoding="utf-8").replace(
            "export PS4_SPLIT_RELEASE='0'", "export PS4_SPLIT_RELEASE='1'")
        rep_path.write_text(rep, encoding="utf-8")
        self.fx.resign_single_release(single)
        result = self.fx.verify_single(single)
        self.assertFail(result, "reproduce.split_disabled")
        self.assertIn("reproduce.split_disabled", {e["check"] for e in result["errors"]})

    def test_single_file_build_info_split_release_fails(self) -> None:
        single = self.fx.make_single_release()
        bi_path = single / "build-info.txt"
        bi = bi_path.read_text(encoding="utf-8").replace("split_release=0", "split_release=1")
        bi_path.write_text(bi, encoding="utf-8")
        self.fx.resign_single_release(single)
        result = self.fx.verify_single(single)
        self.assertFail(result, "build_info.split_release")

    def test_single_file_unexpected_file_fails(self) -> None:
        single = self.fx.make_single_release()
        (single / "extra.bin").write_bytes(b"x")
        result = self.fx.verify_single(single)
        self.assertFail(result, "release.dir.contents")

    def test_single_file_manifest_with_parts_fails(self) -> None:
        single = self.fx.make_single_release()
        manifest = json.loads((single / "release-manifest.json").read_text(encoding="utf-8"))
        manifest["parts"] = [{"name": f"{PKG_NAME}.part-aa", "bytes": 10, "sha256": "0" * 64}]
        manifest["split"] = {"part_count": 1, "chunk_bytes": 300}
        self.fx.resign_single_release(single, manifest)
        result = self.fx.verify_single(single)
        self.assertFail(result, "manifest.single.no_split_parts")

    def test_pkg_report_sha256_must_hash_report_not_pkg(self) -> None:
        path = self.fx.release_dir / "build-info.txt"
        text = path.read_text(encoding="utf-8").replace(
            f"pkg_report_sha256={self.fx.report_file_sha}",
            f"pkg_report_sha256={self.fx.pkg_sha}",
        )
        path.write_text(text, encoding="utf-8")
        self.fx.resign_release()
        self.assertFail(self.fx.verify(), "build_info.pkg_report_sha256")

    def test_build_info_dirty_tree_fails(self) -> None:
        path = self.fx.release_dir / "build-info.txt"
        text = path.read_text(encoding="utf-8").replace("repo_tree_dirty=0", "repo_tree_dirty=1")
        path.write_text(text, encoding="utf-8")
        self.fx.resign_release()
        self.assertFail(self.fx.verify(), "build_info.repo_tree_dirty")

    def test_build_info_short_repo_commit_fails(self) -> None:
        path = self.fx.release_dir / "build-info.txt"
        text = path.read_text(encoding="utf-8").replace(
            "repo_commit_at_build=0123456789abcdef0123456789abcdef01234567",
            "repo_commit_at_build=deadbeef",
        )
        path.write_text(text, encoding="utf-8")
        self.fx.resign_release()
        self.assertFail(self.fx.verify(), "build_info.repo_commit_at_build")

    def test_provenance_declared_lock_missing_in_reproduce_fails(self) -> None:
        path = self.fx.release_dir / "build-info.txt"
        text = path.read_text(encoding="utf-8") + (
            "packaging_lock=analysis/packaging/release_inputs.lock.json\n"
            f"packaging_lock_sha256={'a' * 64}\n"
            "packaging_inputs_verified=true\n"
            "packaging_input_origin_inputs=47\n"
            "render_ps4_gnm=ON\n"
            "video_enable_openh264=ON\n"
        )
        path.write_text(text, encoding="utf-8")
        self.fx.resign_release()
        result = self.fx.verify()
        self.assertFail(result, "provenance.reproduce_packaging_lock")
        self.assertFail(result, "provenance.reproduce_inputs_root")
        self.assertFail(result, "provenance.reproduce_render_gnm")
        self.assertFail(result, "provenance.reproduce_openh264")

    def test_provenance_declared_lock_exports_pass(self) -> None:
        bi = self.fx.release_dir / "build-info.txt"
        bi.write_text(
            bi.read_text(encoding="utf-8")
            + "packaging_lock=analysis/packaging/release_inputs.lock.json\n"
            + f"packaging_lock_sha256={'b' * 64}\n"
            + "packaging_inputs_verified=true\n"
            + "packaging_input_origin_inputs=47\n"
            + "render_ps4_gnm=ON\n"
            + "video_enable_openh264=ON\n",
            encoding="utf-8",
        )
        rep = self.fx.release_dir / "reproduce.sh"
        rep.write_text(
            rep.read_text(encoding="utf-8")
            + "export PS4_PACKAGING_LOCK='analysis/packaging/release_inputs.lock.json'\n"
            + ': "${PS4_INPUTS_ROOT:?Set PS4_INPUTS_ROOT}"\n'
            + "export PS4_RENDER_PS4_GNM='ON'\n"
            + "export PS4_VIDEO_ENABLE_OPENH264='ON'\n",
            encoding="utf-8",
        )
        self.fx.resign_release()
        result = self.fx.verify()
        self.assertTrue(result["ok"], msg=json.dumps(result["errors"], indent=2))

    def test_reproduce_active_host_path_fails(self) -> None:
        path = self.fx.release_dir / "reproduce.sh"
        text = path.read_text(encoding="utf-8") + "export PS4_SHADER_DIR='C:/host/build/shaders'\n"
        path.write_text(text, encoding="utf-8")
        self.fx.resign_release()
        self.assertFail(self.fx.verify(), "reproduce.no_build_host_paths")

    def test_single_file_provenance_commit_mismatch_fails(self) -> None:
        single = self.fx.make_single_release()
        rep_path = single / "reproduce.sh"
        rep = rep_path.read_text(encoding="utf-8").replace(
            "0123456789abcdef0123456789abcdef01234567", "f" * 40
        )
        rep_path.write_text(rep, encoding="utf-8")
        self.fx.resign_single_release(single)
        self.assertFail(self.fx.verify_single(single), "provenance.repo_commit_match")


if __name__ == "__main__":
    unittest.main(verbosity=2)
