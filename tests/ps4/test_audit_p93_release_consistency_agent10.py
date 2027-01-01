#!/usr/bin/env python3
"""Unit tests for agent-10 p93 v2.1 release/documentation consistency audit.

Synthetic fixtures only (no game binaries, no network). Run with:
    python -m unittest discover -s tests/ps4 -p "test_audit_p93_release_consistency_agent10.py" -v
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "ps4" / "p93" / "agent10" / "audit_p93_release_consistency.py"
spec = importlib.util.spec_from_file_location("audit_p93_agent10", TOOL)
mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mod)

DELIVERY_URL = "https://gofile.io/d/AbCdEf12"
PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Fixture:
    def __init__(self, root: Path):
        self.root = root
        self.ev = root / "reports" / "evidence" / "p93"
        self.meta = self.ev / "release_metadata"
        self.meta.mkdir(parents=True)

    def write(self, rel: str, content: str | bytes) -> tuple[int, str]:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode("utf-8") if isinstance(content, str) else content
        p.write_bytes(data)
        return len(data), sha(data)

    def rewrite_manifest_and_sums(self, manifest_files: list[str] | None = None) -> None:
        """Recompute release-manifest.json file records + SHA256SUMS.txt after edits."""
        if manifest_files is None:
            manifest_files = ["package-report.json", "build-info.txt", "reproduce.sh"]
        files = []
        for name in manifest_files:
            b = (self.meta / name).read_bytes()
            files.append({"name": name, "bytes": len(b), "sha256": sha(b)})
        man = json.loads((self.meta / "release-manifest.json").read_text())
        man["files"] = files
        (self.meta / "release-manifest.json").write_text(json.dumps(man, indent=2, sort_keys=True) + "\n")
        lines = [
            f"# full_package={PKG_NAME} bytes={mod.FINAL_PKG_BYTES} sha256={mod.FINAL_PKG}",
            "# single-file release: ONE full .pkg, no split parts",
            f"{mod.FINAL_PKG}  {PKG_NAME}",
        ]
        for name in [*manifest_files, "release-manifest.json"]:
            b = (self.meta / name).read_bytes()
            lines.append(f"{sha(b)}  {name}")
        (self.meta / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n")

    def build_consistent(self) -> None:
        pkg_sha = mod.FINAL_PKG
        pkg_bytes = mod.FINAL_PKG_BYTES
        pkg_md5 = mod.FINAL_PKG_MD5
        elf_sha = mod.FINAL_ELF
        elf_bytes = mod.FINAL_ELF_BYTES
        extra_lines = "\n".join(
            f"# extra_file_at_build='/host/x{i}' -> 'analysis/extra/x{i}.bin'"
            for i in range(mod.EXPECTED_EXTRA_FILE_LIST_COUNT)
        )
        reproduce = "\n".join(
            [
                "#!/usr/bin/env bash",
                f"# repo_commit_at_build='{mod.FINAL_SOURCE_COMMIT}'",
                extra_lines,
                "export PS4_PACKAGE_MODE='full'",
                "export PS4_SPLIT_RELEASE='0'",
                'export PS4_PREPARED_MOVIES_MANIFEST="${PS4_PREPARED_MOVIES_MANIFEST:-C:/x/prepared_movies_manifest.uniform720.agent12-370f53cf.json}"',
                "export PS4_EXTRA_FILES='...'",
            ]
        ) + "\n"
        self.write("reports/evidence/p93/release_metadata/reproduce.sh", reproduce)
        pr_text = json.dumps({"schema": "dgps4.package-report/1", "package": {"sha256": pkg_sha, "bytes": pkg_bytes}}, indent=2) + "\n"
        _, pr_sha = self.write("reports/evidence/p93/release_metadata/package-report.json", pr_text)
        build_info = "\n".join(
            [
                "openorbis_version=v0.5.4",
                f"openorbis_sha256={mod.OPENORBIS_SHA}",
                "render_ps4_gnm=ON",
                "package_mode=full",
                "package_dry_run=0",
                "packaging=ok",
                f"elf_bytes={elf_bytes}",
                f"elf_sha256={elf_sha}",
                f"eboot_bytes={mod.FINAL_EBOOT_BYTES}",
                f"eboot_sha256={mod.FINAL_EBOOT}",
                f"oelf_bytes={mod.FINAL_OELF_BYTES}",
                f"oelf_sha256={mod.FINAL_OELF}",
                f"app_eboot_sha256={mod.FINAL_EBOOT}",
                "app_fself=created-from-elf",
                f"pkg_name={PKG_NAME}",
                f"pkg_bytes={pkg_bytes}",
                f"pkg_sha256={pkg_sha}",
                f"pkg_report_sha256={pkg_sha}",
                "split_release=0",
                "report_status=ok",
                f"extra_asset_file_count={mod.EXPECTED_EXTRAS}",
                "extra_file_count=321",
                f"extra_file_list_count={mod.EXPECTED_EXTRA_FILE_LIST_COUNT}",
                "prepared_movies_manifest=C:/x/prepared_movies_manifest.uniform720.agent12-370f53cf.json",
                f"prepared_movies_manifest_sha256={mod.UNIFORM720_MANIFEST_SHA}",
                "shader_dir=/c/dgps4-a30/work/p93_a48/shaders",
                f"bundle_manifest_sha256={mod.BUNDLE_MANIFEST_SHA}",
                "bundle_reference_label=bundle-uniform720-v2",
                "reproduce_script=reproduce.sh",
                "pkg_magic=7f434e54",
                "pkg_validate_ok_checks=28",
                "pkg_validate_fail_checks=0",
                "pkg_listentries_entries=14",
                "pkg_extract_checked_files=421",
                "pkg_extract_matched_files=421",
            ]
        ) + "\n"
        self.write("reports/evidence/p93/release_metadata/build-info.txt", build_info)
        manifest = {
            "schema": "dg.ps4-release-single/1",
            "generated_utc": "2027-01-01T00:55:25Z",
            "package": {"name": PKG_NAME, "bytes": pkg_bytes, "sha256": pkg_sha, "magic": "7f434e54"},
            "files": [],
        }
        self.write("reports/evidence/p93/release_metadata/release-manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        self.rewrite_manifest_and_sums()
        delivery = {
            "schema": mod.DELIVERY_SCHEMA,
            "name": PKG_NAME,
            "filename": PKG_NAME,
            "size": pkg_bytes,
            "bytes": pkg_bytes,
            "sha256": pkg_sha,
            "md5": pkg_md5,
            "magic": "7f434e54",
            "downloadPage": DELIVERY_URL,
            "url": DELIVERY_URL,
            "label": "ps4-fake-pkg-v2.1 final single-file",
            "single_file": True,
            "split_release": "0",
            "release_tag": mod.FINAL_TAG,
            "source_commit": mod.FINAL_SOURCE_COMMIT,
            "embedded_elf_sha256": elf_sha,
            "embedded_elf_bytes": elf_bytes,
            "embedded_eboot_sha256": mod.FINAL_EBOOT,
            "embedded_oelf_sha256": mod.FINAL_OELF,
            "prepared_movies_manifest_sha256": mod.UNIFORM720_MANIFEST_SHA,
            "shader_manifest_sha256": mod.SHADER_MANIFEST_SHA,
            "package_report_sha256": pr_sha,
            "bundle_reference_label": "bundle-uniform720-v2",
            "bundle_manifest_sha256": mod.BUNDLE_MANIFEST_SHA,
            "bundle_reference_file_sha256": mod.BUNDLE_REFERENCE_FILE_SHA,
            "openorbis_sha256": mod.OPENORBIS_SHA,
            "extra_asset_file_count": mod.EXPECTED_EXTRAS,
        }
        self.write("reports/evidence/p93/final_delivery.json", json.dumps(delivery, indent=2) + "\n")
        p30 = {
            "schema": "dg.ps4-p30-verification-result/1",
            "verdict": "PASS",
            "ok": True,
            "mode": "release",
            "errors": [],
            "counts": {"failed": 0, "passed": 160, "total": 160},
            "full_pkg": f"C:/x/{PKG_NAME}",
            "summary": {
                "package": {"name": PKG_NAME, "bytes": pkg_bytes, "sha256": pkg_sha, "magic": "7f434e54"},
                "build_info": {
                    "pkg_sha256": pkg_sha,
                    "split_release": "0",
                    "extra_asset_file_count": "321",
                    "elf_sha256": elf_sha,
                    "prepared_movies_manifest_sha256": mod.UNIFORM720_MANIFEST_SHA,
                },
            },
        }
        self.write("reports/evidence/p93/verify_p30_release_v21_artifact.json", json.dumps(p30))
        live = {
            "schema": "dgps4.p93.live-release-verification/1",
            "verdict": "PASS",
            "ok": True,
            "passed": True,
            "mode": "final",
            "filename": PKG_NAME,
            "sha256": pkg_sha,
            "bytes": pkg_bytes,
            "md5": pkg_md5,
            "magic": "7f434e54",
            "checks_failed": 0,
            "checks_passed": 64,
            "checks_total": 64,
            "observed": {"sha256": pkg_sha, "bytes": pkg_bytes, "md5": pkg_md5, "magic": "7f434e54"},
            "checks": [{"name": "x", "ok": True}],
        }
        self.write("reports/evidence/p93/live_release_verification_v21.json", json.dumps(live))
        self.write("reports/tasks/p93.md", self.report_text())

    def report_text(self) -> str:
        boot_tokens = "\n".join(f"- `{p}` {b} B `{s}`" for p, (b, s) in mod.BOOT_FILES.items())
        return f"""# p93 - PKG v2.1 final single-file release

## Summary

Final `{mod.FINAL_TAG}` single full `.pkg` (ONE file, not split parts) supersedes `ps4-fake-pkg-v2.0`
(PKG `{mod.V20_PKG}`). Hosted at {DELIVERY_URL}.

- PKG: {mod.FINAL_PKG_BYTES:,} B sha256 `{mod.FINAL_PKG}`
- Embedded ELF: {mod.FINAL_ELF_BYTES:,} B sha256 `{mod.FINAL_ELF}`
- Shader manifest: `{mod.SHADER_MANIFEST_SHA}`
- uniform720 prepared-movies manifest: `{mod.UNIFORM720_MANIFEST_SHA}`
- 321 runtime extras, uniform720 prepared_movies_manifest (85/85), 3 boot files:

{boot_tokens}

## Findings

- v2.0 superseded; single-file delivery on gofile (not a GitHub release asset, >2 GiB).
- Stale action-policy manifest 1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab is replaced.
- Console/hardware remain PENDING-HARDWARE; no console run has been performed.

## Changes

- Committed delivery metadata, p30 verifier output, live verifier output.

## Verification

```bash
python tools/ps4/release_gate/verify_p30_release.py --release-dir <dir> --full-pkg <pkg> --json-out out.json
python tools/ps4/release_gate/verify_live_release_agent51.py --live ...
```

- PkgTool pkg_validate 28 OK / 0 FAIL; extract matched.
- Live re-download verifier PASS on sha256 `{mod.FINAL_PKG}`.

## Handoff / Next steps

- Remaining blockers: console hardware PENDING; independent helper verification recorded.
""" + ("\n" + "filler line for size\n" * 20)

    def run(self, *extra: str) -> dict:
        out = self.root / "out.json"
        argv = ["--repo-root", str(self.root), "--json-out", str(out), "--quiet", *extra]
        rc = mod.main(argv)
        res = json.loads(out.read_text(encoding="utf-8"))
        res["_rc"] = rc
        return res


class AuditP93Agent10Tests(unittest.TestCase):
    def test_consistent_final_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "PASS", res["failures"])
            self.assertEqual(res["_rc"], 0)
            self.assertEqual(res["schema"], "dgps4.p93.agent10-release-consistency/2")
            self.assertEqual(res["counts"]["warnings"], 0)
            ids = {c["id"]: c for c in res["checks"]}
            self.assertTrue(ids["p30.verdict_pass"]["ok"])
            self.assertTrue(ids["live.verdict_pass"]["ok"])
            self.assertTrue(ids["claims.report_hashes_traceable"]["ok"])
            self.assertTrue(ids["release_manifest.schema_single"]["ok"])
            self.assertTrue(ids["release_manifest.package_final"]["ok"])
            self.assertTrue(ids["sha256sums.header_final_pkg"]["ok"])
            self.assertTrue(ids["sha256sums.final_pkg_entry"]["ok"])
            self.assertTrue(ids["delivery.final_identity"]["ok"])
            self.assertTrue(ids["build_info.pkg_report_sha256_is_pkg_sha"]["ok"])
            self.assertTrue(ids["reproduce.extra_file_records"]["ok"])

    def test_missing_report_pending_and_require_final(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            res = f.run()
            self.assertEqual(res["verdict"], "PENDING_FINAL")
            self.assertEqual(res["_rc"], 5)
            res2 = f.run("--require-final")
            self.assertEqual(res2["verdict"], "FAIL")
            self.assertEqual(res2["_rc"], 1)

    def test_split_parts_and_split_schema_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            man = json.loads((f.meta / "release-manifest.json").read_text())
            man["schema"] = "dg.ps4-release-split/1"
            man["parts"] = [
                {"name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa", "bytes": 1, "sha256": "c" * 64}
            ]
            (f.meta / "release-manifest.json").write_text(json.dumps(man))
            bi = (f.meta / "build-info.txt").read_text().replace("split_release=0", "split_release=1")
            (f.meta / "build-info.txt").write_text(bi)
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("release_manifest.single_file", ids)
            self.assertIn("release_manifest.schema_single", ids)
            self.assertIn("build_info.single_file", ids)

    def test_unknown_manifest_schema_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            man = json.loads((f.meta / "release-manifest.json").read_text())
            man["schema"] = "dg.other-release/1"
            (f.meta / "release-manifest.json").write_text(json.dumps(man))
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            self.assertIn("release_manifest.schema_single", {c["id"] for c in res["failures"]})

    def test_test_incomplete_label_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            dj = json.loads((f.ev / "final_delivery.json").read_text())
            dj["name"] = "TEST-INCOMPLETE-NOT-RELEASE-interim.pkg"
            dj["label"] = "TEST-INCOMPLETE-NOT-RELEASE"
            (f.ev / "final_delivery.json").write_text(json.dumps(dj))
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            self.assertIn("delivery.no_test_label", {c["id"] for c in res["failures"]})

    def test_stale_v20_pkg_and_rejected_elf_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            dj = json.loads((f.ev / "final_delivery.json").read_text())
            dj["sha256"] = mod.V20_PKG
            (f.ev / "final_delivery.json").write_text(json.dumps(dj))
            bi = (f.meta / "build-info.txt").read_text()
            bi = bi.replace(mod.FINAL_PKG, mod.V20_PKG).replace(mod.FINAL_ELF, mod.V20_ELF)
            (f.meta / "build-info.txt").write_text(bi)
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("delivery.not_stale_pkg", ids)
            self.assertIn("delivery.final_identity", ids)
            self.assertIn("build_info.elf_final", ids)
            self.assertIn("build_info.elf_not_rejected", ids)

    def test_reason_helpers_full_and_prefix(self) -> None:
        self.assertIsNotNone(mod.stale_pkg_reason(mod.V20_PKG))
        self.assertIsNotNone(mod.stale_pkg_reason("85696293" + "0" * 56))
        self.assertIsNotNone(mod.stale_pkg_reason("515bfc8f" + "0" * 56))
        self.assertIsNotNone(mod.stale_pkg_reason("14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82"))
        self.assertIsNone(mod.stale_pkg_reason(mod.FINAL_PKG))
        self.assertIsNone(mod.stale_pkg_reason("1" * 64))
        self.assertIsNotNone(mod.rejected_elf_reason("be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"))
        self.assertIsNotNone(mod.rejected_elf_reason("277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478"))
        self.assertIsNotNone(mod.rejected_elf_reason("f5f288ed" + "0" * 56))
        self.assertIsNotNone(mod.rejected_elf_reason("8a3b199b" + "0" * 56))
        self.assertIsNotNone(mod.rejected_elf_reason("9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3"))
        self.assertIsNone(mod.rejected_elf_reason(mod.FINAL_ELF))
        self.assertTrue(mod.is_hash(mod.FINAL_PKG))
        self.assertTrue(mod.is_hash(mod.FINAL_ELF))

    def test_prefix_stale_pkg_in_delivery_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            dj = json.loads((f.ev / "final_delivery.json").read_text())
            dj["sha256"] = "85696293" + "0" * 56
            (f.ev / "final_delivery.json").write_text(json.dumps(dj))
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"]: c for c in res["failures"]}
            self.assertIn("delivery.not_stale_pkg", ids)
            self.assertIn("85696293", ids["delivery.not_stale_pkg"]["detail"])

    def test_old_staging_count_and_stale_manifest_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            dj = json.loads((f.ev / "final_delivery.json").read_text())
            dj["prepared_movies_manifest_sha256"] = mod.STALE_ACTION_MOVIES_MANIFEST
            (f.ev / "final_delivery.json").write_text(json.dumps(dj))
            bi = (f.meta / "build-info.txt").read_text().replace("extra_asset_file_count=321", "extra_asset_file_count=318")
            (f.meta / "build-info.txt").write_text(bi)
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("build_info.extras_321", ids)
            self.assertIn("build_info.prepared_manifest_not_stale", ids)

    def test_unknown_hash_in_report_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            rep = (f.root / "reports/tasks/p93.md").read_text() + "\nInvented hash " + "e" * 64 + "\n"
            (f.root / "reports/tasks/p93.md").write_text(rep)
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"]: c for c in res["failures"]}
            self.assertIn("claims.report_hashes_traceable", ids)
            self.assertIn("e" * 64, ids["claims.report_hashes_traceable"]["detail"])

    def test_report_missing_boot_pins_or_321_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            rep = (f.root / "reports/tasks/p93.md").read_text()
            rep = rep.replace(mod.BOOT_FILES["analysis/video/video_inventory.json"][1], "0" * 64)
            rep = rep.replace("321 runtime extras", "runtime extras")
            (f.root / "reports/tasks/p93.md").write_text(rep)
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("report.boot_files_pinned", ids)
            self.assertIn("report.extras_321_present", ids)

    def test_p30_and_live_for_wrong_sha_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            for name in ("verify_p30_release_v21_artifact.json", "live_release_verification_v21.json"):
                p = f.ev / name
                j = json.loads(p.read_text())
                s = json.dumps(j).replace(mod.FINAL_PKG, "9" * 64)
                p.write_text(s)
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("p30.final_result_present", ids)
            self.assertIn("live.final_result_present", ids)

    def test_live_counts_and_observed_checked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            p = f.ev / "live_release_verification_v21.json"
            j = json.loads(p.read_text())
            j["checks_failed"] = 1
            j["observed"]["md5"] = "f" * 32
            p.write_text(json.dumps(j))
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("live.checks_failed_zero", ids)
            self.assertIn("live.observed_matches_delivery", ids)

    def test_p30_counts_all_passed_checked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            p = f.ev / "verify_p30_release_v21_artifact.json"
            j = json.loads(p.read_text())
            j["counts"] = {"failed": 0, "passed": 159, "total": 160}
            p.write_text(json.dumps(j))
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            self.assertIn("p30.counts_all_passed", {c["id"] for c in res["failures"]})

    def test_github_delivery_url_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            dj = json.loads((f.ev / "final_delivery.json").read_text())
            dj["downloadPage"] = "https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/download/ps4-fake-pkg-v2.1/x.pkg"
            (f.ev / "final_delivery.json").write_text(json.dumps(dj))
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            self.assertIn("delivery.url_external", {c["id"] for c in res["failures"]})

    def test_local_pkg_hash_check(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            data = b"\x7fCNT" + b"0" * 60
            pkg = Path(td) / "full.pkg"
            pkg.write_bytes(data)
            h, head, md5 = mod.sha256_file(pkg)
            self.assertEqual(h, sha(data))
            self.assertEqual(head[:4].hex(), "7f434e54")
            self.assertEqual(md5, hashlib.md5(data).hexdigest())
            # Positive path with synthetic identity (module pins patched temporarily).
            saved = (mod.FINAL_PKG, mod.FINAL_PKG_BYTES, mod.FINAL_PKG_MD5)
            try:
                mod.FINAL_PKG, mod.FINAL_PKG_BYTES, mod.FINAL_PKG_MD5 = h, len(data), md5
                f = Fixture(Path(td) / "repo")
                f.build_consistent()
                res = f.run("--require-final", "--pkg", str(pkg))
                self.assertEqual(res["verdict"], "PASS", res["failures"])
                ids = {c["id"]: c for c in res["checks"]}
                self.assertTrue(ids["pkg.sha256_matches_final"]["ok"])
                self.assertTrue(ids["pkg.md5_matches_final"]["ok"])
                bad = Path(td) / "tampered.pkg"
                bad.write_bytes(data + b"x")
                res2 = f.run("--pkg", str(bad))
                self.assertEqual(res2["verdict"], "FAIL")
                ids2 = {c["id"] for c in res2["failures"]}
                self.assertIn("pkg.sha256_matches_delivery", ids2)
                self.assertIn("pkg.bytes_matches_delivery", ids2)
                self.assertIn("pkg.md5_matches_final", ids2)
            finally:
                mod.FINAL_PKG, mod.FINAL_PKG_BYTES, mod.FINAL_PKG_MD5 = saved
            # Unpatched: synthetic file must fail against the real published identity pin.
            f2 = Fixture(Path(td) / "repo2")
            f2.build_consistent()
            res3 = f2.run("--require-final", "--pkg", str(pkg))
            self.assertEqual(res3["verdict"], "FAIL")
            ids3 = {c["id"] for c in res3["failures"]}
            self.assertIn("pkg.sha256_matches_final", ids3)
            self.assertIn("pkg.md5_matches_final", ids3)
            self.assertTrue({c["id"]: c for c in res3["checks"]}["pkg.magic"]["ok"])

    def test_metadata_sha_mismatch_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            (f.meta / "build-info.txt").write_text((f.meta / "build-info.txt").read_text() + "tampered=1\n")
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("release_manifest.file_hashes_match", ids)
            self.assertIn("sha256sums.match_committed_files", ids)

    def test_metadata_missing_file_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            (f.meta / "package-report.json").unlink()
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("release_manifest.file_hashes_match", ids)
            self.assertIn("sha256sums.match_committed_files", ids)
            self.assertIn("delivery.package_report_sha_matches", ids)

    def test_sha256sums_header_and_pkg_line_required(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            sums = (f.meta / "SHA256SUMS.txt").read_text()
            lines = sums.splitlines()
            header_bad = "\n".join(
                ln.replace(mod.FINAL_PKG, "8" * 64) if ln.startswith("# full_package=") else ln for ln in lines
            )
            (f.meta / "SHA256SUMS.txt").write_text(header_bad + "\n")
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("sha256sums.header_final_pkg", ids)
            # drop the pkg line entirely
            no_pkg = "\n".join(ln for ln in lines if not ln.startswith(mod.FINAL_PKG + "  " + PKG_NAME))
            (f.meta / "SHA256SUMS.txt").write_text(no_pkg + "\n")
            res2 = f.run("--require-final")
            self.assertEqual(res2["verdict"], "FAIL")
            self.assertIn("sha256sums.final_pkg_entry", {c["id"] for c in res2["failures"]})

    def test_stale_reproduce_action_manifest_and_split_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            rep = (f.meta / "reproduce.sh").read_text()
            rep = rep.replace("export PS4_SPLIT_RELEASE='0'", "export PS4_SPLIT_RELEASE='1'")
            rep = rep.replace(
                "prepared_movies_manifest.uniform720.agent12-370f53cf.json",
                "analysis/video/prepared_movies_manifest.json",
            )
            rep = rep.replace("export PS4_EXTRA_FILES='...'\n", "").replace("# extra_file_at_build=", "# removed_extra=")
            (f.meta / "reproduce.sh").write_text(rep)
            f.rewrite_manifest_and_sums()
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("reproduce.single_file", ids)
            self.assertIn("reproduce.prepared_manifest_uniform720", ids)
            self.assertIn("reproduce.extras_recorded", ids)
            self.assertIn("reproduce.extra_file_records", ids)

    def test_reproduce_superseded_a48_manifest_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            rep = (f.meta / "reproduce.sh").read_text().replace(
                "prepared_movies_manifest.uniform720.agent12-370f53cf.json",
                "prepared_movies_manifest.uniform720.agent12-4525faa9.json",
            )
            (f.meta / "reproduce.sh").write_text(rep)
            f.rewrite_manifest_and_sums()
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            self.assertIn("reproduce.prepared_manifest_uniform720", {c["id"] for c in res["failures"]})

    def test_reproduce_extra_records_mismatch_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            rep = (f.meta / "reproduce.sh").read_text()
            lines = rep.splitlines()
            for i, ln in enumerate(lines):
                if ln.startswith("# extra_file_at_build="):
                    lines.pop(i)
                    break
            (f.meta / "reproduce.sh").write_text("\n".join(lines) + "\n")
            f.rewrite_manifest_and_sums()
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("reproduce.extra_file_records", ids)
            self.assertNotIn("release_manifest.file_hashes_match", ids)
            self.assertNotIn("sha256sums.match_committed_files", ids)

    def test_build_info_stale_manifest_path_and_extra_count_mismatch_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            bi = (f.meta / "build-info.txt").read_text()
            bi = bi.replace(
                "prepared_movies_manifest=C:/x/prepared_movies_manifest.uniform720.agent12-370f53cf.json",
                "prepared_movies_manifest=C:/dgps4-a51/repo/analysis/video/prepared_movies_manifest.json",
            ).replace("extra_file_count=321", "extra_file_count=0")
            (f.meta / "build-info.txt").write_text(bi)
            f.rewrite_manifest_and_sums()
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("build_info.prepared_manifest_path_not_stale", ids)
            self.assertIn("build_info.extra_file_count_consistent", ids)

    def test_other_uniform720_manifest_pin_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            dj = json.loads((f.ev / "final_delivery.json").read_text())
            dj["prepared_movies_manifest_sha256"] = "b" * 64
            (f.ev / "final_delivery.json").write_text(json.dumps(dj))
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            self.assertIn("build_info.prepared_manifest_uniform720", {c["id"] for c in res["failures"]})

    def test_delivery_identity_pins_checked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            dj = json.loads((f.ev / "final_delivery.json").read_text())
            dj["md5"] = "a" * 32
            dj["embedded_elf_sha256"] = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
            dj["source_commit"] = "0" * 40
            (f.ev / "final_delivery.json").write_text(json.dumps(dj))
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("delivery.md5_final", ids)
            self.assertIn("delivery.embedded_elf_final", ids)
            self.assertIn("delivery.source_commit_final", ids)
            self.assertIn("reproduce.source_commit_matches_delivery", ids)

    def test_stale_committed_evidence_without_delivery_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.write(
                "reports/evidence/p93/release_metadata/build-info.txt",
                "split_release=1\npkg_sha256=" + mod.V20_PKG + "\n",
            )
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            self.assertIn("final.not_published_stale_evidence", {c["id"] for c in res["failures"]})


if __name__ == "__main__":
    unittest.main()
