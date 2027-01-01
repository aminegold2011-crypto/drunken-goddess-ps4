#!/usr/bin/env python3
"""Unit tests for tools/ps4/p93/agent30/verify_published_v21_agent30.py.

Synthetic, tiny fixtures only; no game content and no 2.7 GB PKG is read.
Covers the parsers, the publishing-metadata cross-checks (positive + tampered
negative), the eboot/ELF token scanners (clean vs mangled shader path) and the
interim-vs-final staging delta detector.

Run from the repository root:
    python tests/ps4/test_verify_published_v21_agent30.py -v
    python -m unittest tests.ps4.test_verify_published_v21_agent30 -v
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL_DIR = REPO_ROOT / "tools" / "ps4" / "p93" / "agent30"
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import verify_published_v21_agent30 as vp  # noqa: E402


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _make_release_dir(root: Path) -> Path:
    """Tiny synthetic release metadata dir that satisfies verify_metadata()."""
    root.mkdir(parents=True, exist_ok=True)
    build_info = "\n".join(
        [
            f"pkg_name={vp.PKG_NAME}",
            f"pkg_bytes={vp.PKG_BYTES}",
            f"pkg_sha256={vp.PKG_SHA256}",
            f"elf_sha256={vp.ELF_SHA256}",
            f"elf_bytes={vp.ELF_BYTES}",
            f"eboot_sha256={vp.EBOOT_SHA256}",
            f"eboot_bytes={vp.EBOOT_BYTES}",
            "extra_file_count=321",
            f"prepared_movies_manifest_sha256={vp.MANIFEST_SHA256}",
            "split_release=0",
            "package_mode=full",
            "package_dry_run=0",
            "packaging=ok",
            "pkg_validate_ok_checks=28",
            "pkg_validate_fail_checks=0",
            "pkg_extract_checked_files=421",
            "pkg_extract_matched_files=421",
            "pkg_listentries_entries=14",
            "render_ps4_gnm=ON",
        ]
    ) + "\n"
    reproduce = "\n".join(
        [
            "#!/usr/bin/env bash",
            "repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'",
            "# split_release=0",
            "# mode=full dry_run=0",
            "# prepared_movies_manifest.uniform720.agent12-370f53cf.json",
            f"# observed.pkg_sha256={vp.PKG_SHA256}",
            f"# observed.eboot_sha256={vp.EBOOT_SHA256}",
            "# observed.extra_asset_file_count=321",
            "# observed.bundle_manifest_sha256=e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
        ]
    ) + "\n"
    report = json.dumps(
        {
            "package": {"sha256": vp.PKG_SHA256, "bytes": vp.PKG_BYTES},
            "staging": {"file_count": 423, "extra_asset_file_count": 321,
                        "asset_file_count": 96},
        }
    ) + "\n"
    files = {
        "build-info.txt": build_info.encode(),
        "reproduce.sh": reproduce.encode(),
        "package-report.json": report.encode(),
    }
    manifest = {
        "schema": "dg.ps4-release-single/1",
        "package": {"bytes": vp.PKG_BYTES, "magic": "7f434e54",
                    "name": vp.PKG_NAME, "sha256": vp.PKG_SHA256},
        "files": [
            {"name": n, "bytes": len(b), "sha256": _sha(b)}
            for n, b in sorted(files.items())
        ],
    }
    files["release-manifest.json"] = (json.dumps(manifest) + "\n").encode()
    sums = [f"{_sha(b)}  {n}" for n, b in sorted(files.items())]
    sums.append(f"{vp.PKG_SHA256}  {vp.PKG_NAME}")
    files["SHA256SUMS.txt"] = ("\n".join(sums) + "\n").encode()
    for n, b in files.items():
        (root / n).write_bytes(b)
    return root


class ParserTests(unittest.TestCase):
    def test_parse_sha256sums_ignores_comments(self) -> None:
        text = "# header\n" + "a" * 64 + "  x.bin\n" + "b" * 64 + " *y.bin\nbad line\n"
        parsed = vp.parse_sha256sums(text)
        self.assertEqual(parsed, {"x.bin": "a" * 64, "y.bin": "b" * 64})

    def test_parse_kv_ignores_comments(self) -> None:
        self.assertEqual(vp.parse_kv("# c=1\na = 2\n\nb=3\n"), {"a": "2", "b": "3"})


class TokenScanTests(unittest.TestCase):
    def test_scan_eboot_flags_mangled_git_shader_path(self) -> None:
        clean = b"\x00/app0/assets/shaders\x00C:/dgps4-a30/elf"
        mangled = b"C:/Program Files/Git/app0/assets/shaders"
        c = vp.scan_eboot(clean)
        self.assertEqual(c["nul_wrapped_app0_shaders"], 1)
        self.assertEqual(c["host_git_shader_path"], 0)
        self.assertEqual(c["program_files"], 0)
        self.assertEqual(c["c_drive_colon"], 1)
        m = vp.scan_eboot(mangled)
        self.assertEqual(m["host_git_shader_path"], 1)
        self.assertEqual(m["program_files"], 1)
        self.assertEqual(m["nul_wrapped_app0_shaders"], 0)

    def test_scan_elf_counts_host_tokens(self) -> None:
        clean = b"\x00/app0/assets/shaders\x00"
        s = vp.scan_elf(clean)
        self.assertEqual(s["c_drive_colon"], 0)
        self.assertEqual(s["program_files"], 0)
        self.assertEqual(s["any_app0_shaders"], 1)
        bad = vp.scan_elf(b"C:/Program Files/Git/app0/assets/shaders\x00C:\\x\x00\\Users\\a")
        self.assertEqual(bad["program_files"], 1)
        self.assertEqual(bad["c_drive_colon"], 1)
        self.assertEqual(bad["c_drive_backslash"], 1)
        self.assertEqual(bad["users_dir"], 1)


class MetadataTests(unittest.TestCase):
    def test_synthetic_release_metadata_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _make_release_dir(Path(td))
            ck = vp.Checks()
            vp.verify_metadata(ck, Path(td) / vp.PKG_NAME, d)
            summary = ck.summary()
            self.assertEqual(summary["failed"], 0, [c for c in ck.items if c["status"] == "FAIL"])
            self.assertGreaterEqual(summary["passed"], 14)

    def test_tampered_build_info_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _make_release_dir(Path(td))
            p = d / "build-info.txt"
            p.write_bytes(p.read_bytes().replace(b"extra_file_count=321", b"extra_file_count=318"))
            ck = vp.Checks()
            vp.verify_metadata(ck, Path(td) / vp.PKG_NAME, d)
            failed = {c["id"] for c in ck.items if c["status"] == "FAIL"}
            # build-info fields and SHA256SUMS entry must both catch the tamper
            self.assertIn("build_info.fields", failed)
            self.assertIn("sums.entries_match", failed)

    def test_tampered_reproduce_commit_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = _make_release_dir(Path(td))
            p = d / "reproduce.sh"
            p.write_bytes(p.read_bytes().replace(b"5ad3c14af199", b"000000000000"))
            ck = vp.Checks()
            vp.verify_metadata(ck, Path(td) / vp.PKG_NAME, d)
            failed = {c["id"] for c in ck.items if c["status"] == "FAIL"}
            self.assertIn("reproduce.checks", failed)
            self.assertIn("sums.entries_match", failed)


def _staging_report(pkg_sha: str, pkg_bytes: int, files: dict[str, tuple[int, str]],
                    file_count: int, extras: int) -> dict:
    return {
        "package": {"sha256": pkg_sha, "bytes": pkg_bytes},
        "staging": {
            "file_count": file_count,
            "extra_asset_file_count": extras,
            "files": [{"path": p, "bytes": b, "sha256": h} for p, (b, h) in files.items()],
        },
    }


class InterimDeltaTests(unittest.TestCase):
    def _fixtures(self, td: Path) -> tuple[dict, dict, dict, dict]:
        # use the real pin sizes/hashes (the delta check compares them exactly)
        pins = {p: (v[0], v[1]) for p, v in vp.BOOT_PINS.items()}
        manifests = {p: (165744, "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab")
                     for p in vp.MANIFEST_COPIES}
        interim_files = dict(manifests)
        interim_files["eboot.bin"] = (
            6372928, "7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f")
        final_files = dict(pins)
        for p in vp.MANIFEST_COPIES:
            final_files[p] = (vp.MANIFEST_BYTES, vp.MANIFEST_SHA256)
        final_files["eboot.bin"] = (vp.EBOOT_BYTES, vp.EBOOT_SHA256)
        interim = _staging_report(vp.INTERIM_SHA256, 2783248384, interim_files, 420, 318)
        final = _staging_report(vp.PKG_SHA256, vp.PKG_BYTES, final_files, 423, 321)
        return interim, final, pins, manifests

    def test_exact_interim_to_final_delta_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            interim, final, _pins, _m = self._fixtures(Path(td))
            ip = Path(td) / "interim-report.json"
            ip.write_text(json.dumps(interim), encoding="utf-8")
            ck = vp.Checks()
            delta = vp.verify_interim_delta(ck, ip, final)
            self.assertEqual(ck.summary()["failed"], 0,
                             [c for c in ck.items if c["status"] == "FAIL"])
            self.assertEqual(sorted(delta["only_final"]), sorted(vp.BOOT_PINS))
            self.assertEqual(delta["only_interim"], [])

    def test_extra_final_file_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            interim, final, _pins, _m = self._fixtures(Path(td))
            final["staging"]["files"].append({"path": "extra/unexpected.txt", "bytes": 1,
                                              "sha256": "0" * 64})
            ip = Path(td) / "interim-report.json"
            ip.write_text(json.dumps(interim), encoding="utf-8")
            ck = vp.Checks()
            vp.verify_interim_delta(ck, ip, final)
            failed = {c["id"] for c in ck.items if c["status"] == "FAIL"}
            self.assertIn("delta.only_final_three_boot_pins", failed)

    def test_changed_manifest_not_detected_is_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            interim, final, _pins, _m = self._fixtures(Path(td))
            # final still carries the stale interim manifest (bytes + hash) -> the
            # "changed" set is only eboot.bin and must be flagged
            for f in final["staging"]["files"]:
                if f["path"] in vp.MANIFEST_COPIES:
                    f["bytes"] = 165744
                    f["sha256"] = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
            ip = Path(td) / "interim-report.json"
            ip.write_text(json.dumps(interim), encoding="utf-8")
            ck = vp.Checks()
            vp.verify_interim_delta(ck, ip, final)
            failed = {c["id"] for c in ck.items if c["status"] == "FAIL"}
            self.assertIn("delta.changed_exactly", failed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
