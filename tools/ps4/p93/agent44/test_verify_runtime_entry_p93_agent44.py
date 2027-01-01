#!/usr/bin/env python3
"""Unit tests for verify_runtime_entry_p93_agent44.py (stdlib unittest)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "verify_runtime_entry_p93_agent44.py"
spec = importlib.util.spec_from_file_location("agent44_verify", SCRIPT)
V = importlib.util.module_from_spec(spec)
sys.modules["agent44_verify"] = V
spec.loader.exec_module(V)  # type: ignore[union-attr]


def _elf64(
    payload: bytes,
    *,
    e_type: int = 3,
    e_machine: int = 62,
) -> bytes:
    """Build a minimal ELF64 with one PT_LOAD segment containing payload."""
    ehsize, phentsize, phnum = 64, 56, 1
    phoff = ehsize
    seg_off = 0x1000
    hdr = bytearray(seg_off)
    hdr[0:4] = b"\x7fELF"
    hdr[4] = 2  # EI_CLASS = ELFCLASS64
    hdr[5] = 1  # EI_DATA = LSB
    struct.pack_into("<H", hdr, 16, e_type)
    struct.pack_into("<H", hdr, 18, e_machine)
    struct.pack_into("<I", hdr, 20, 1)
    struct.pack_into("<Q", hdr, 32, phoff)
    struct.pack_into("<H", hdr, 52, ehsize)
    struct.pack_into("<H", hdr, 54, phentsize)
    struct.pack_into("<H", hdr, 56, phnum)
    struct.pack_into(
        "<IIQQQQQQ",
        hdr,
        phoff,
        1,  # PT_LOAD
        5,
        seg_off,
        0,
        0,
        len(payload),
        len(payload),
        0x1000,
    )
    return bytes(hdr) + payload


def _fake_eboot(elf: bytes, extra: bytes = b"", path: bytes = b"C:/x/out/drunken_goddess.elf") -> bytes:
    """Mimic create-fself: header + path string + PT_LOAD segment bytes verbatim."""
    segs = V.parse_elf_pt_load(elf)
    body = b"".join(elf[s["offset"] : s["offset"] + s["filesz"]] for s in segs)
    return b"\x4f\x15\x3d\x1d" + b"\x00" * 60 + path + b"\x00" + body + extra


class ScanTests(unittest.TestCase):
    def test_scan_elf_clean(self) -> None:
        payload = b"\x00" * 64 + b"/app0/assets/shaders\x00DG_PS4_SHADER_DIR\x00" + b"\x00" * 64
        data = _elf64(payload)
        info = V.scan_elf_bytes(data)
        self.assertEqual(info["bytes"], len(data))
        self.assertEqual(info["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(info["e_type"], 3)
        self.assertEqual(info["e_machine"], 62)
        self.assertEqual(info["clean_shader_token_count"], 1)
        self.assertEqual(info["dg_ps4_shader_dir_env_count"], 1)
        self.assertEqual({k: v for k, v in info["host_path_tokens"].items() if v}, {})

    def test_scan_elf_host_token_detected(self) -> None:
        payload = (
            b"C:/Program Files/Git/app0/assets/shaders\x00"
            b"/app0/assets/shaders\x00DG_PS4_SHADER_DIR\x00C:\\Users\\x\x00"
        )
        info = V.scan_elf_bytes(_elf64(payload))
        self.assertEqual(info["host_path_tokens"]["C:/"], 1)
        self.assertEqual(info["host_path_tokens"]["Program Files"], 1)
        self.assertEqual(info["host_path_tokens"]["C:\\"], 1)
        self.assertEqual(info["host_path_tokens"]["\\Users\\"], 1)
        self.assertEqual(info["clean_shader_token_count"], 2)

    def test_embedded_elf_proof_full_and_tampered(self) -> None:
        payload = (b"ABCD" * 2048) + bytes(range(256)) * 32
        elf = _elf64(payload)
        eboot = _fake_eboot(elf)
        proof = V.embedded_elf_proof(eboot, elf)
        self.assertEqual(proof["matched_bytes"], len(payload))
        self.assertTrue(proof["segments"][0]["full"])
        # tamper one block inside the embedded segment
        bad = bytearray(eboot)
        bad[-4096 + 10] ^= 0xFF
        proof_bad = V.embedded_elf_proof(bytes(bad), elf)
        self.assertFalse(proof_bad["segments"][0]["full"])
        self.assertLess(proof_bad["matched_bytes"], len(payload))

    def test_scan_eboot_tokens_and_path(self) -> None:
        payload = (b"\x00" * 32 + b"/app0/assets/shaders\x00" + b"\x00" * 32) + b"Q" * 32768
        elf = _elf64(payload)
        eboot = _fake_eboot(elf)
        info = V.scan_eboot_bytes(eboot, elf)
        self.assertEqual(info["magic"], V.FSELF_MAGIC.hex())
        self.assertEqual(info["program_files_token_count"], 0)
        self.assertEqual(info["clean_shader_token_count"], 1)
        self.assertEqual(info["embedded_elf_paths"], ["C:/x/out/drunken_goddess.elf"])
        self.assertGreaterEqual(info["embedded_elf_proof"]["ratio"], 0.8)


class ManifestTests(unittest.TestCase):
    def _make_manifest(self, root: Path, n: int = 85):
        videos = []
        lines = []
        for i in range(n):
            out_bytes = 100 + i
            out_sha = f"{i:064x}"
            in_sha = f"{i + 1000:064x}"
            payload = b"x" * out_bytes
            for sub in ("movies", "assets/video"):
                p = root / sub / f"movie_{i:02d}.mp4"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(payload)
            # keep manifest consistent with the synthetic tiny files
            out_sha = hashlib.sha256(payload).hexdigest()
            act = "transcode"
            videos.append(
                {
                    "index": i,
                    "action": act,
                    "ok": True,
                    "errors": [],
                    "output_relpath": f"movies/movie_{i:02d}.mp4",
                    "input": {"sha256": in_sha},
                    "output": {
                        "bytes": out_bytes,
                        "sha256": out_sha,
                        "width": 1280,
                        "height": 720,
                    },
                }
            )
            lines.append(f"{i}\t{act}\t{in_sha}\t{out_sha}\t{out_bytes}\n")
        digest = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
        manifest = {
            "schema": "dgps4.prepared-movies.v1",
            "policy": "uniform720",
            "summary": {
                "inputs": n,
                "outputs": n,
                "passed": n,
                "failed": 0,
                "escalated": 0,
                "input_bytes": V.MANIFEST_INPUT_BYTES,
                "output_bytes": sum(100 + i for i in range(n)),
                "output_resolutions": {"1280x720": n},
                "output_video_profiles": {"High@L4.0": n},
                "pack_digest_sha256": digest,
            },
            "videos": videos,
        }
        return json.dumps(manifest).encode("utf-8"), digest

    def test_manifest_semantics_pass_with_patched_digest(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mbytes, digest = self._make_manifest(root)
            checks = V.Checks()
            ev: dict = {}
            with mock.patch.object(V, "MANIFEST_PACK_DIGEST", digest), mock.patch.object(
                V, "MANIFEST_OUTPUT_BYTES", sum(100 + i for i in range(85))
            ):
                V.verify_manifest_semantics(mbytes, root, checks, ev)
            failed = [f"{c['group']}.{c['id']}" for c in checks.failed]
            self.assertEqual(failed, [], failed)
            self.assertEqual(ev["manifest"]["movies_payload_ok"], 85)

    def test_manifest_payload_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mbytes, digest = self._make_manifest(root)
            # corrupt one extracted movie
            (root / "movies/movie_07.mp4").write_bytes(b"corrupt")
            checks = V.Checks()
            ev: dict = {}
            with mock.patch.object(V, "MANIFEST_PACK_DIGEST", digest), mock.patch.object(
                V, "MANIFEST_OUTPUT_BYTES", sum(100 + i for i in range(85))
            ):
                V.verify_manifest_semantics(mbytes, root, checks, ev)
            ids = {c["id"] for c in checks.failed}
            self.assertIn("manifest.movies_payload_match", ids)

    def test_manifest_wrong_pack_digest_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mbytes, _ = self._make_manifest(root)
            checks = V.Checks()
            ev: dict = {}
            V.verify_manifest_semantics(mbytes, root, checks, ev)
            ids = {c["id"] for c in checks.failed}
            self.assertIn("manifest.pack_digest_pinned", ids)
            self.assertIn("manifest.pack_digest_recomputed", ids)


class StagingTests(unittest.TestCase):
    def test_pkg_pass_and_forbidden_name(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
            data = V.PKG_MAGIC + b"payload" * 100
            p.write_bytes(data)
            checks = V.Checks()
            ev: dict = {}
            V.verify_pkg(p, hashlib.sha256(data).hexdigest(), len(data), checks, ev)
            self.assertEqual([c["id"] for c in checks.failed], [])
            # wrong declared sha fails
            checks2 = V.Checks()
            V.verify_pkg(p, "0" * 64, len(data), checks2, {})
            self.assertIn("pkg.sha256_declared", {c["id"] for c in checks2.failed})
            # TEST-INCOMPLETE label rejected
            bad = Path(td) / "TEST-INCOMPLETE-NOT-RELEASE-interim.pkg"
            bad.write_bytes(data)
            checks3 = V.Checks()
            V.verify_pkg(bad, None, None, checks3, {})
            self.assertIn("pkg.single_file_name", {c["id"] for c in checks3.failed})

    def test_build_info_pass_and_stale_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            eboot = root / "eboot.bin"
            eboot.write_bytes(b"\x4f\x15\x3d\x1d" + b"\x00" * 100)
            eb_sha = hashlib.sha256(eboot.read_bytes()).hexdigest()
            bi = root / "build-info.txt"
            bi.write_text(
                "\n".join(
                    [
                        "render_ps4_gnm=ON",
                        "package_mode=full",
                        f"elf_sha256={V.DEFAULT_EXPECT_ELF_SHA256}",
                        f"elf_bytes={V.DEFAULT_EXPECT_ELF_BYTES}",
                        f"eboot_sha256={eb_sha}",
                        f"eboot_bytes={eboot.stat().st_size}",
                        "packaging=ok",
                        "split_release=0",
                        "extra_file_count=321",
                        "extra_file_list_count=313",
                        f"prepared_movies_manifest_sha256={V.CANONICAL_MANIFEST_SHA256}",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            checks = V.Checks()
            ev: dict = {}
            V.verify_build_info(bi, V.DEFAULT_EXPECT_ELF_SHA256,
                                V.DEFAULT_EXPECT_ELF_BYTES, root, checks, ev)
            self.assertEqual([c["id"] for c in checks.failed], [])
            stale = root / "build-info-stale.txt"
            stale.write_text(
                bi.read_text(encoding="utf-8")
                .replace("extra_file_count=321", "extra_file_count=0")
                .replace(f"prepared_movies_manifest_sha256={V.CANONICAL_MANIFEST_SHA256}\n", ""),
                encoding="utf-8",
            )
            checks2 = V.Checks()
            V.verify_build_info(stale, V.DEFAULT_EXPECT_ELF_SHA256,
                                V.DEFAULT_EXPECT_ELF_BYTES, root, checks2, {})
            ids = {c["id"] for c in checks2.failed}
            self.assertIn("build_info.extra_file_count", ids)
            self.assertIn("build_info.prepared_movies_manifest_sha256", ids)

    def _make_report(self, eboot_sha: str) -> dict:
        val = {
            "pkg_validate": {
                "exit_code": 0, "ok_checks": 28, "fail_checks": 0,
                "ok_types": {"Hash": 25, "Limit": 1, "Signature": 2},
            },
            "pkg_extract": {
                "exit_code": 0, "checked_files": 421, "matched_files": 421,
                "mismatches": [],
            },
            "pkg_listentries": {
                "entries": 14, "has_param_sfo": True, "has_icon0_png": True,
            },
        }
        return {
            "schema": "dg.ps4-package-report/1",
            "status": "ok",
            "mode": "full",
            "dry_run": False,
            "extra_asset_file_count": 321,
            "extra_asset_total_bytes": 191388946,
            "staging": {
                "file_count": 423, "asset_file_count": 96,
                "extra_asset_file_count": 321,
                "extras": [{}] * 321, "files": [{}] * 423, "assets": [{}] * 96,
            },
            "validation": val,
            "app": {
                "elf": {
                    "sha256": V.DEFAULT_EXPECT_ELF_SHA256,
                    "bytes": V.DEFAULT_EXPECT_ELF_BYTES,
                    "magic": "7f454c46",
                },
                "eboot": {"sha256": eboot_sha, "bytes": 100, "magic": "4f153d1d"},
                "fself": "created-from-elf",
            },
            "package": {
                "name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
                "bytes": V.CANONICAL_PKG_BYTES, "sha256": "a" * 64, "magic": "7f434e54",
            },
        }

    def test_report_pass_and_stale_count_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rp = root / "package-report.json"
            rp.write_text(json.dumps(self._make_report("b" * 64)), encoding="utf-8")
            checks = V.Checks()
            ev: dict = {}
            V.verify_report(rp, V.DEFAULT_EXPECT_ELF_SHA256,
                            V.DEFAULT_EXPECT_ELF_BYTES, None, checks, ev)
            self.assertEqual([c["id"] for c in checks.failed], [])
            bad = self._make_report("b" * 64)
            bad["extra_asset_file_count"] = 318
            bad["app"]["elf"]["sha256"] = "be81fbd2" + "0" * 56
            rp.write_text(json.dumps(bad), encoding="utf-8")
            checks2 = V.Checks()
            V.verify_report(rp, V.DEFAULT_EXPECT_ELF_SHA256,
                            V.DEFAULT_EXPECT_ELF_BYTES, None, checks2, {})
            ids = {c["id"] for c in checks2.failed}
            self.assertIn("report.extra_asset_file_count", ids)
            self.assertIn("report.app.elf.sha256", ids)

    def test_stage_param_sfo_and_gp4(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            stage = Path(td)
            (stage / "sce_sys").mkdir()
            (stage / "sce_sys/param.sfo").write_bytes(
                (V.CONTENT_ID + "\x00" + V.TITLE_ID + "\x00" + V.TITLE
                 + "\x00APP_VER\x00VERSION\x001.00\x00").encode("latin1")
            )
            (stage / "pkg.gp4").write_text(
                f'<package content_id="{V.CONTENT_ID}" app_type="full" />',
                encoding="utf-8",
            )
            for i in range(422):
                (stage / f"f{i:04d}.bin").write_bytes(b"")
            checks = V.Checks()
            ev: dict = {}
            V.verify_stage(stage, checks, ev)
            self.assertEqual([c["id"] for c in checks.failed], [])
            (stage / "sce_sys/param.sfo").write_bytes(
                b"TEST-INCOMPLETE-NOT-RELEASE\x00" + V.CONTENT_ID.encode()
            )
            checks2 = V.Checks()
            V.verify_stage(stage, checks2, {})
            ids = {c["id"] for c in checks2.failed}
            self.assertIn("stage.param_sfo_no_TEST-INCOMPLETE", ids)
            self.assertIn("stage.param_sfo_has_Drunken Goddess Reflux", ids)


class ElfAndCliTests(unittest.TestCase):
    def test_verify_elf_clean_and_host_token_reject(self) -> None:
        payload = b"\x00" * 32 + b"/app0/assets/shaders\x00DG_PS4_SHADER_DIR\x00" + b"\x00" * 32
        data = _elf64(payload)
        sha = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "drunken_goddess.elf"
            p.write_bytes(data)
            checks = V.Checks()
            ev: dict = {}
            with mock.patch.dict(V.KNOWN_CANDIDATE_ELFS, {sha: (len(data), "synthetic")}):
                V.verify_elf(p, sha, len(data), checks, ev)
            self.assertEqual([c["id"] for c in checks.failed], [])
            # bad ELF with host path fails scan
            bad_payload = payload.replace(
                b"/app0/assets/shaders\x00", b"C:/Program Files/Git/app0/assets/shaders\x00"
            )
            bad = _elf64(bad_payload)
            bad_sha = hashlib.sha256(bad).hexdigest()
            p.write_bytes(bad)
            checks2 = V.Checks()
            with mock.patch.dict(V.KNOWN_CANDIDATE_ELFS, {bad_sha: (len(bad), "synthetic-bad")}):
                V.verify_elf(p, bad_sha, len(bad), checks2, {})
            ids = {c["id"] for c in checks2.failed}
            self.assertIn("elf.host_path_tokens_absent", ids)
            # host-mangled path still contains the /app0/assets/shaders substring,
            # so the token count alone is not sufficient; host-token rejection is.
            self.assertNotIn("elf.sha256", ids)
            # an ELF missing the console shader token entirely must also fail
            missing = _elf64(b"\x00" * 64 + b"no shader dir" + b"\x00" * 64)
            missing_sha = hashlib.sha256(missing).hexdigest()
            p.write_bytes(missing)
            checks3 = V.Checks()
            with mock.patch.dict(V.KNOWN_CANDIDATE_ELFS, {missing_sha: (len(missing), "synthetic-missing")}):
                V.verify_elf(p, missing_sha, len(missing), checks3, {})
            ids3 = {c["id"] for c in checks3.failed}
            self.assertIn("elf.clean_shader_token_once", ids3)

    def test_cli_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pkg = Path(td) / "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
            data = V.PKG_MAGIC + b"z" * 50
            pkg.write_bytes(data)
            sha = hashlib.sha256(data).hexdigest()
            out = Path(td) / "evidence.json"
            rc0 = V.main(["--pkg", str(pkg), "--expect-pkg-sha256", sha,
                          "--expect-pkg-bytes", str(len(data)), "--out", str(out)])
            self.assertEqual(rc0, 0)
            self.assertTrue(out.is_file())
            rc1 = V.main(["--pkg", str(pkg), "--expect-pkg-sha256", "f" * 64])
            self.assertEqual(rc1, 1)
            rc2 = V.main([])
            self.assertEqual(rc2, 2)
            rc_bad = V.main(["--pkg", str(pkg), "--expect-elf-sha256", "xyz"])
            self.assertEqual(rc_bad, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
