#!/usr/bin/env python3
"""Unit + CLI integration tests for verify_release_delivery_agent36.py.

Uses the committed metadata snapshot of the canonical a44 build
(analysis/release_gate/p93_agent36/snapshot_a30_a44_out) as the positive
fixture; every negative control copies it to a temp dir, applies one defect,
and asserts the tool fails closed with the expected check id.
"""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
TOOL = HERE / "verify_release_delivery_agent36.py"
SNAPSHOT = REPO / "analysis" / "release_gate" / "p93_agent36" / "snapshot_a30_a44_out"
sys.path.insert(0, str(HERE))
import verify_release_delivery_agent36 as V  # noqa: E402


def run_tool(metadata_dir: Path, *extra: str) -> tuple[int, dict]:
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "out.json"
        proc = subprocess.run(
            [sys.executable, str(TOOL), "--metadata-dir", str(metadata_dir),
             "--out-json", str(out), *extra],
            capture_output=True, text=True, timeout=120,
        )
        data = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
        return proc.returncode, data


def failed_ids(data: dict) -> set[str]:
    return {c["id"] for c in data.get("checks", []) if c["status"] == "FAIL"}


def good_delivery() -> dict:
    return {
        "schema": "dgps4.p93.final-delivery/1",
        "name": V.CANON_PKG_NAME,
        "size": V.CANON_PKG_BYTES,
        "sha256": V.CANON_PKG_SHA,
        "md5": V.CANON_PKG_MD5,
        "downloadPage": "https://gofile.io/d/shdjU7So",
        "label": "Drunken Goddess Reflux PS4 v2.1 final single-file PKG",
        "embedded_elf_sha256": V.CANON_ELF_SHA,
        "embedded_eboot_sha256": V.CANON_EBOOT_SHA,
        "prepared_movies_manifest_sha256": V.CANON_MANIFEST_SHA,
        "uploaded_utc": "2027-01-01T00:39:47Z",
        "mirrors": [
            {"downloadPage": "https://gofile.io/d/bIQhZEZ8", "size": V.CANON_PKG_BYTES,
             "sha256": V.CANON_PKG_SHA},
        ],
    }


def good_report() -> str:
    return "\n".join([
        "# p93 - PKG v2.1 repack (owner report test fixture)",
        f"Canonical PKG sha256 `{V.CANON_PKG_SHA}` bytes 2,784,952,320 from source tree {V.CANON_TREE_COMMIT}.",
        f"ELF `{V.CANON_ELF_SHA}` 8,561,560 B; eboot `{V.CANON_EBOOT_SHA}`.",
        "uniform720 prepared manifest 370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
        "Known gap: DG_VIDEO_ENABLE_OPENH264=OFF -> PS4 movie playback PENDING (catalog loads only).",
        "Console/PS4 hardware verification: PENDING (no console test yet).",
        "Supersedes v2.0 9fa31ab5.",
    ])


class BaseCase(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.md = Path(self._td.name) / "meta"
        shutil.copytree(SNAPSHOT, self.md)

    def tearDown(self) -> None:
        self._td.cleanup()

    def mutate_json(self, name: str, fn) -> None:
        p = self.md / name
        obj = json.loads(p.read_text(encoding="utf-8"))
        fn(obj)
        p.write_text(json.dumps(obj, indent=1), encoding="utf-8")

    def mutate_text(self, name: str, fn) -> None:
        p = self.md / name
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8")


class PositiveTests(BaseCase):
    def test_snapshot_passes(self) -> None:
        rc, data = run_tool(self.md)
        self.assertEqual(rc, 0, data.get("checks"))
        self.assertEqual(data["verdict"], "PASS")
        self.assertEqual(data["counts"]["FAIL"], 0)
        # 321 extras structural facts captured
        self.assertEqual(data["facts"]["reproduce_extra_file_lines"], 313)
        self.assertEqual(data["facts"]["sha256sums_entries"], 17)
        self.assertGreaterEqual(data["counts"]["PASS"], 140)

    def test_delivery_good(self) -> None:
        dj = self.md.parent / "delivery.json"
        dj.write_text(json.dumps(good_delivery(), indent=1), encoding="utf-8")
        rc, data = run_tool(self.md, "--mode", "delivery", "--delivery-json", str(dj))
        self.assertEqual(rc, 0, data.get("checks"))
        self.assertEqual(data["verdict"], "PASS")

    def test_report_good(self) -> None:
        rp = self.md.parent / "p93.md"
        rp.write_text(good_report(), encoding="utf-8")
        rc, data = run_tool(self.md, "--report", str(rp))
        self.assertEqual(rc, 0, data.get("checks"))

    def test_report_audit_ignores_absent_elf_files(self) -> None:
        rc, data = run_tool(self.md)
        self.assertNotIn("elf_scan", data["facts"])
        self.assertNotIn("eboot_scan", data["facts"])
        self.assertEqual(rc, 0)


class ReportMutations(BaseCase):
    def _report_fail(self, text: str, expect_id: str) -> None:
        rp = self.md.parent / "p93.md"
        rp.write_text(text, encoding="utf-8")
        rc, data = run_tool(self.md, "--report", str(rp))
        self.assertEqual(rc, 1, expect_id)
        self.assertIn(expect_id, failed_ids(data))

    def test_missing_pkg_sha(self) -> None:
        self._report_fail(good_report().replace(V.CANON_PKG_SHA, "0" * 64), "report_claims.pkg_sha")

    def test_missing_elf_sha(self) -> None:
        self._report_fail(good_report().replace(V.CANON_ELF_SHA, "1" * 64), "report_claims.elf_sha")

    def test_missing_manifest(self) -> None:
        self._report_fail(good_report().replace("370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f", "x"),
                          "report_claims.manifest_sha")

    def test_missing_tree_commit(self) -> None:
        self._report_fail(good_report().replace(V.CANON_TREE_COMMIT, "f" * 40),
                          "report_claims.tree_commit")

    def test_bad_artifact_cited(self) -> None:
        self._report_fail(good_report() + "\nbad 14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82",
                          "report_claims.no_bad_artifact")

    def test_missing_openh264_gap(self) -> None:
        t = good_report().replace("DG_VIDEO_ENABLE_OPENH264=OFF -> PS4 movie playback PENDING (catalog loads only).", "")
        self._report_fail(t, "report_claims.openh264_gap_documented")

    def test_missing_console_pending(self) -> None:
        t = good_report().replace("Console/PS4 hardware verification: PENDING (no console test yet).", "")
        self._report_fail(t, "report_claims.console_pending_documented")

    def test_unchecked_box(self) -> None:
        self._report_fail(good_report() + "\n- [ ] console test", "report_claims.no_unchecked_boxes")


class DeliveryMutations(BaseCase):
    def _delivery(self, obj: dict, extra: tuple[str, ...] = ()) -> tuple[int, dict]:
        dj = self.md.parent / "delivery.json"
        dj.write_text(json.dumps(obj, indent=1), encoding="utf-8")
        return run_tool(self.md, "--mode", "delivery", "--delivery-json", str(dj), *extra)

    def _expect_fail(self, mutate, expect_id: str) -> None:
        d = good_delivery()
        mutate(d)
        rc, data = self._delivery(d)
        self.assertEqual(rc, 1, expect_id)
        self.assertIn(expect_id, failed_ids(data))

    def test_label_test_incomplete(self) -> None:
        self._expect_fail(lambda d: d.update({"label": "TEST-INCOMPLETE-NOT-RELEASE-interim"}),
                          "delivery.label_clean")

    def test_split_filename(self) -> None:
        self._expect_fail(lambda d: d.update({"name": V.CANON_PKG_NAME + ".part-aa"}),
                          "delivery.single_pkg_file")

    def test_v20_sha(self) -> None:
        self._expect_fail(lambda d: d.update({"sha256": "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"}),
                          "delivery.sha256")

    def test_wrong_bytes(self) -> None:
        self._expect_fail(lambda d: d.update({"size": 2784821248}), "delivery.bytes")

    def test_wrong_md5(self) -> None:
        self._expect_fail(lambda d: d.update({"md5": "0" * 32}), "delivery.md5")

    def test_forbidden_gofile_link(self) -> None:
        self._expect_fail(lambda d: d.update({"downloadPage": "https://gofile.io/d/3riUYlij"}),
                          "delivery.download_page_allowed")

    def test_interim_gofile_link(self) -> None:
        self._expect_fail(lambda d: d.update({"downloadPage": "https://gofile.io/d/izfkEH6A"}),
                          "delivery.no_forbidden_links")

    def test_bad_elf(self) -> None:
        self._expect_fail(lambda d: d.update({"embedded_elf_sha256": "be81fbd2" + "0" * 56}),
                          "delivery.embedded_elf_sha256")

    def test_stale_manifest(self) -> None:
        self._expect_fail(
            lambda d: d.update({"prepared_movies_manifest_sha256": "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"}),
            "delivery.prepared_manifest_sha256")

    def test_mirror_mismatch(self) -> None:
        self._expect_fail(lambda d: d["mirrors"][0].update({"sha256": "a" * 64}),
                          "delivery.mirrors_consistent")

    def test_missing_delivery_json_pending(self) -> None:
        rc, data = run_tool(self.md, "--mode", "delivery")
        self.assertEqual(rc, 5)
        self.assertEqual(data["verdict"], "PENDING")
        self.assertIn("delivery.json.provided", {c["id"] for c in data["checks"] if c["status"] == "PENDING"})

    def test_final_mode_pending(self) -> None:
        rc, data = run_tool(self.md, "--mode", "final")
        self.assertEqual(rc, 5)
        self.assertEqual(data["verdict"], "PENDING_FINAL")


class MetadataMutations(BaseCase):
    def _expect_fail(self, expect_id: str, *extra: str) -> dict:
        rc, data = run_tool(self.md, *extra)
        self.assertEqual(rc, 1, expect_id)
        self.assertIn(expect_id, failed_ids(data))
        return data

    def test_report_pkg_v20(self) -> None:
        self.mutate_json("package-report.json", lambda r: r["package"].update(
            {"sha256": "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"}))
        data = self._expect_fail("report.pkg.sha256")
        self.assertIn("report.pkg.not_forbidden", failed_ids(data))

    def test_report_elf_bad(self) -> None:
        self.mutate_json("package-report.json", lambda r: r["app"]["elf"].update(
            {"sha256": "be81fbd2" + "1" * 56}))
        data = self._expect_fail("report.elf.sha256")
        self.assertIn("report.elf.not_forbidden", failed_ids(data))

    def test_report_status(self) -> None:
        self.mutate_json("package-report.json", lambda r: r.update({"status": "failed"}))
        self._expect_fail("report.status_ok")

    def test_report_dry_run(self) -> None:
        self.mutate_json("package-report.json", lambda r: r.update({"dry_run": True}))
        self._expect_fail("report.dry_run_false")

    def test_report_mode_fixture(self) -> None:
        self.mutate_json("package-report.json", lambda r: r.update({"mode": "fixture"}))
        self._expect_fail("report.mode_full")

    def test_report_extra_count(self) -> None:
        self.mutate_json("package-report.json", lambda r: r["staging"].update({"extra_asset_file_count": 318}))
        self._expect_fail("report.staging.extra_count")

    def test_report_extras_list(self) -> None:
        self.mutate_json("package-report.json", lambda r: r["staging"]["extras"].pop())
        self._expect_fail("report.extras.length")

    def test_report_missing_boot_pin(self) -> None:
        def drop(r):
            r["staging"]["extras"] = [e for e in r["staging"]["extras"]
                                      if e["path"] != "analysis/gameplay/blueprint_probe.json"]
        self.mutate_json("package-report.json", drop)
        self._expect_fail("report.boot_pin.analysis/gameplay/blueprint_probe.json")

    def test_report_shader_hash(self) -> None:
        def bad(r):
            for e in r["staging"]["extras"]:
                if e["path"] == "assets/shaders/clear.frag.sb":
                    e["sha256"] = "0" * 64
        self.mutate_json("package-report.json", bad)
        self._expect_fail("report.shader.clear.frag.sb")

    def test_report_stale_manifest(self) -> None:
        def stale(r):
            for e in r["staging"]["extras"]:
                if "prepared_movies_manifest" in e["path"]:
                    e["sha256"] = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
        self.mutate_json("package-report.json", stale)
        data = self._expect_fail("report.manifest_copy.assets/prepared_movies_manifest.json")
        self.assertIn("report.stale_manifest_absent", failed_ids(data))

    def test_report_validate_fail(self) -> None:
        self.mutate_json("package-report.json", lambda r: r["package"]["pkg_validate"].update({"fail_checks": 1}))
        self._expect_fail("report.pkg_validate.fail0")

    def test_report_extract_mismatch(self) -> None:
        self.mutate_json("package-report.json", lambda r: r["validation"]["pkg_extract"].update({"matched_files": 420}))
        self._expect_fail("report.pkg_extract.matched421")

    def test_report_sfo(self) -> None:
        self.mutate_json("package-report.json", lambda r: r["package"]["sfo"]["fields"].update({"CONTENT_ID": "X"}))
        self._expect_fail("report.sfo.fields")

    def test_report_reference_false(self) -> None:
        self.mutate_json("package-report.json", lambda r: r["bundle"]["reference"].update({"reference_verified": False}))
        self._expect_fail("report.bundle.reference_verified")

    def test_build_info_split(self) -> None:
        self.mutate_text("build-info.txt", lambda t: t.replace("split_release=0", "split_release=1"))
        data = self._expect_fail("build_info.split_release")
        self.assertIn("file.build_info.sha256", failed_ids(data))

    def test_build_info_elf(self) -> None:
        self.mutate_text("build-info.txt", lambda t: t.replace(
            V.CANON_ELF_SHA, "d6942f9a" + "0" * 56))
        self._expect_fail("build_info.elf_sha256")

    def test_build_info_extras(self) -> None:
        self.mutate_text("build-info.txt", lambda t: t.replace("extra_file_count=321", "extra_file_count=318"))
        self._expect_fail("build_info.extra_file_count")

    def test_build_info_stale_manifest(self) -> None:
        self.mutate_text("build-info.txt", lambda t: t.replace(V.CANON_MANIFEST_SHA, "1df0c144" + "0" * 56))
        self._expect_fail("build_info.prepared_movies_manifest_sha256")

    def test_reproduce_commit_unknown(self) -> None:
        self.mutate_text("reproduce.sh", lambda t: t.replace(V.CANON_TREE_COMMIT, "unknown"))
        data = self._expect_fail("reproduce.commit_canonical")
        self.assertIn("reproduce.commit_not_unknown", failed_ids(data))

    def test_reproduce_split(self) -> None:
        self.mutate_text("reproduce.sh", lambda t: t.replace("export PS4_SPLIT_RELEASE='0'",
                                                             "export PS4_SPLIT_RELEASE='1'"))
        self._expect_fail("reproduce.split_disabled")

    def test_reproduce_extra_lines_removed(self) -> None:
        self.mutate_text("reproduce.sh", lambda t: "\n".join(
            ln for ln in t.splitlines() if not ln.startswith("# extra_file_at_build=")))
        data = self._expect_fail("reproduce.extra_file_lines_313")
        self.assertIn("reproduce.extra_lines_match_staging", failed_ids(data))

    def test_reproduce_stale_manifest_default(self) -> None:
        self.mutate_text("reproduce.sh", lambda t: t.replace(
            "C:/dgps4-a30/work/p93/final_inputs/prepared_movies_manifest.uniform720.agent12-370f53cf.json",
            "C:/dgps4-a30/repo/analysis/video/prepared_movies_manifest.json"))
        self._expect_fail("reproduce.prepared_manifest_uniform720")

    def test_sums_pkg_v20(self) -> None:
        self.mutate_text("SHA256SUMS.txt", lambda t: t.replace(
            V.CANON_PKG_SHA, "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866", 1))
        self._expect_fail("sums.pin." + V.CANON_PKG_NAME)

    def test_sums_missing_entry(self) -> None:
        self.mutate_text("SHA256SUMS.txt", lambda t: "\n".join(
            ln for ln in t.splitlines() if not ln.endswith(" *build-info.txt")))
        self._expect_fail("sums.requires.build-info.txt")

    def test_sums_malformed(self) -> None:
        self.mutate_text("SHA256SUMS.txt", lambda t: t + "\nnot-a-hash *broken.bin\n")
        self._expect_fail("sums.format_ok")

    def test_sums_mismatch_present_file(self) -> None:
        self.mutate_text("SHA256SUMS.txt", lambda t: t.replace(V.CANON_BUILD_INFO_SHA, "a" * 64))
        data = self._expect_fail("sums.listed_files_match")
        self.assertIn("sums.pin.build-info.txt", failed_ids(data))

    def test_pkg_bytes_wrong(self) -> None:
        fake = self.md.parent / "fake.pkg"
        fake.write_bytes(b"\x7fC\x4eT" + b"\x00" * 60)
        rc, data = run_tool(self.md, "--pkg", str(fake))
        self.assertEqual(rc, 1)
        self.assertIn("pkg.bytes", failed_ids(data))
        self.assertIn("pkg.sha256", failed_ids(data))


class ReleaseAuditTests(unittest.TestCase):
    def _audit(self, code: int, obj) -> tuple[V.Checker, set[str], set[str]]:
        c = V.Checker()
        with mock.patch.object(V, "http_get_json", return_value=(code, obj, "")):
            V.audit_github_release(c, V.CANON_REPO, V.CANON_RELEASE_TAG)
        failed = {x["id"] for x in c.checks if x["status"] == "FAIL"}
        pending = {x["id"] for x in c.checks if x["status"] == "PENDING"}
        return c, failed, pending

    @staticmethod
    def _good_release() -> dict:
        return {
            "id": 1, "tag_name": V.CANON_RELEASE_TAG, "draft": False, "prerelease": False,
            "published_at": "2027-01-01T01:00:00Z", "target_commitish": "main",
            "html_url": "https://example.invalid/rel",
            "body": (
                f"Single-file PKG v2.1 sha256 {V.CANON_PKG_SHA} (2,784,952,320 B), "
                f"ELF {V.CANON_ELF_SHA}. Download: https://gofile.io/d/shdjU7So\n"
                "Supersedes v2.0. Known gap: OPENH264=OFF, movie decode PENDING; "
                "console/PS4 hardware verification PENDING."
            ),
            "assets": [
                {"name": "build-info.txt", "size": V.CANON_BUILD_INFO_BYTES, "digest": None},
                {"name": "package-report.json", "size": V.CANON_REPORT_BYTES, "digest": None},
                {"name": "reproduce.sh", "size": V.CANON_REPRODUCE_BYTES, "digest": None},
            ],
        }

    def test_release_404_pending(self) -> None:
        _, failed, pending = self._audit(404, None)
        self.assertFalse(failed)
        self.assertIn("github.release_published", pending)

    def test_release_good(self) -> None:
        c, failed, pending = self._audit(200, self._good_release())
        self.assertFalse(failed)
        self.assertFalse(pending)
        self.assertIn("github.pkg_asset_absent_ok", {x["id"] for x in c.checks})

    def test_release_draft_fail(self) -> None:
        r = self._good_release()
        r["draft"] = True
        _, failed, _ = self._audit(200, r)
        self.assertIn("github.not_draft", failed)

    def test_release_split_part(self) -> None:
        r = self._good_release()
        r["assets"].append({"name": V.CANON_PKG_NAME + ".part-aa", "size": 1992294400, "digest": None})
        _, failed, _ = self._audit(200, r)
        self.assertIn("github.no_split_parts", failed)

    def test_release_bad_body_hash(self) -> None:
        r = self._good_release()
        r["body"] += "\nsee also 14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82"
        _, failed, _ = self._audit(200, r)
        self.assertIn("github.body_no_withdrawn_hashes", failed)

    def test_release_missing_gaps(self) -> None:
        r = self._good_release()
        r["body"] = f"PKG {V.CANON_PKG_SHA} ELF {V.CANON_ELF_SHA} only"
        _, failed, _ = self._audit(200, r)
        self.assertIn("github.body_documents_gaps", failed)

    def test_release_pkg_asset_bad_digest(self) -> None:
        r = self._good_release()
        r["assets"].append({"name": V.CANON_PKG_NAME, "size": V.CANON_PKG_BYTES,
                            "digest": "sha256:" + "0" * 64})
        _, failed, _ = self._audit(200, r)
        self.assertIn(f"github.pkg_asset.{V.CANON_PKG_NAME}.digest", failed)

    def test_release_metadata_asset_wrong_size(self) -> None:
        r = self._good_release()
        r["assets"][0]["size"] = 123
        _, failed, _ = self._audit(200, r)
        self.assertIn("github.asset_size.build-info.txt", failed)


class TokenScanTests(unittest.TestCase):
    def test_clean_elf_token(self) -> None:
        data = b"\x7fELF" + b"\x00/app0/assets/shaders\x00" + b"\x00" * 16
        scan = V.scan_elf_bytes(data)
        self.assertEqual(scan["shader_token_nul_wrapped"], 1)
        self.assertEqual(scan["shader_token_total"], 1)
        self.assertTrue(all(v == 0 for v in scan["host_tokens"].values()))

    def test_mangled_elf_is_caught(self) -> None:
        data = b"\x7fELF" + b"C:/Program Files/Git/app0/assets/shaders\x00"
        scan = V.scan_elf_bytes(data)
        self.assertEqual(scan["host_tokens"]["C:/"], 1)
        self.assertEqual(scan["host_tokens"]["Program Files"], 1)
        # substring trap: total still 1, but not NUL wrapped
        self.assertEqual(scan["shader_token_total"], 1)
        self.assertEqual(scan["shader_token_nul_wrapped"], 0)

    def test_eboot_scan(self) -> None:
        data = b"\x4f\x15\x3d\x1d" + b"\x00/app0/assets/shaders\x00C:/work/elf"
        scan = V.scan_eboot_bytes(data)
        self.assertEqual(scan["magic"], "4f153d1d")
        self.assertEqual(scan["program_files"], 0)
        self.assertEqual(scan["shader_token_nul_wrapped"], 1)
        self.assertEqual(scan["c_drive_total"], 1)

    def test_forbidden_prefixes(self) -> None:
        for pref in ("9fa31ab5", "6c411665", "50899a05", "14681c9e", "be81fbd2", "d6942f9a"):
            self.assertIsNotNone(V.forbidden_reason(pref + "0" * 56), pref)
        self.assertIsNone(V.forbidden_reason(V.CANON_PKG_SHA))


if __name__ == "__main__":
    unittest.main(verbosity=2)
