#!/usr/bin/env python3
"""Unit tests for agent-1 p93 release/documentation consistency audit.

Synthetic fixtures only (no game binaries, no network). Run with:
    python -m unittest discover -s tests/ps4 -p "test_audit_p93_release_consistency_agent1.py" -v
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "ps4" / "p93" / "agent1" / "audit_p93_release_consistency.py"
spec = importlib.util.spec_from_file_location("audit_p93_agent1", TOOL)
mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mod)

ELF_SHA = "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8"
ELF_BYTES = 8424520
PKG_SHA = "1" * 64
PKG_BYTES = 2783641600
DELIVERY_URL = "https://gofile.io/d/AbCdEf12"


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

    def build_consistent(self) -> None:
        build_info = "\n".join(
            [
                "openorbis_version=v0.5.4",
                f"openorbis_sha256={mod.OPENORBIS_SHA}",
                "render_ps4_gnm=ON",
                "package_mode=full",
                "package_dry_run=0",
                "packaging=ok",
                f"elf_bytes={ELF_BYTES}",
                f"elf_sha256={ELF_SHA}",
                "app_fself=created-from-elf",
                "pkg_name=IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
                f"pkg_bytes={PKG_BYTES}",
                f"pkg_sha256={PKG_SHA}",
                "split_release=0",
                "report_status=ok",
                "extra_asset_file_count=321",
                "extra_file_count=321",
                "prepared_movies_manifest=C:/x/prepared_movies_manifest.uniform720.json",
                f"prepared_movies_manifest_sha256={mod.UNIFORM720_MANIFEST_SHA}",
                "shader_dir=C:/x/shaders",
                f"bundle_manifest_sha256={mod.BUNDLE_MANIFEST_SHA}",
                "bundle_reference_label=bundle-uniform720-v2",
                "reproduce_script=reproduce.sh",
                "pkg_magic=7f434e54",
                "pkg_validate_ok_checks=28",
                "pkg_validate_fail_checks=0",
                "pkg_extract_checked_files=418",
                "pkg_extract_matched_files=418",
            ]
        ) + "\n"
        bi_bytes, bi_sha = self.write("reports/evidence/p93/release_metadata/build-info.txt", build_info)
        manifest = {
            "schema": "dg.ps4-release-single/1",
            "package": {"name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg", "bytes": PKG_BYTES, "sha256": PKG_SHA, "magic": "7f434e54"},
            "files": [{"name": "build-info.txt", "bytes": bi_bytes, "sha256": bi_sha}],
            "parts": [],
        }
        man_bytes, man_sha = self.write("reports/evidence/p93/release_metadata/release-manifest.json", json.dumps(manifest, indent=2) + "\n")
        sums = f"{bi_sha}  build-info.txt\n{man_sha}  release-manifest.json\n"
        self.write("reports/evidence/p93/release_metadata/SHA256SUMS.txt", sums)
        reproduce = "\n".join(
            [
                "#!/usr/bin/env bash",
                "# repo_commit_at_build='0123456789abcdef0123456789abcdef01234567'",
                "# extra_file_at_build='/host/a' -> 'analysis/gameplay/blueprint_probe.json'",
                "export PS4_PACKAGE_MODE='full'",
                "export PS4_SPLIT_RELEASE='0'",
                "export PS4_PREPARED_MOVIES_MANIFEST=\"${PS4_PREPARED_MOVIES_MANIFEST:-C:/x/prepared_movies_manifest.uniform720.json}\"",
                "export PS4_EXTRA_FILES='...'",
            ]
        ) + "\n"
        self.write("reports/evidence/p93/release_metadata/reproduce.sh", reproduce)
        delivery = {
            "schema": mod.DELIVERY_SCHEMA,
            "name": "IV0000-DGOD00001_00-DRUNKENGODDESS00-v2.1.pkg",
            "size": PKG_BYTES,
            "sha256": PKG_SHA,
            "md5": "a" * 32,
            "downloadPage": DELIVERY_URL,
            "label": "ps4-fake-pkg-v2.1 single-file delivery",
            "prepared_movies_manifest_sha256": mod.UNIFORM720_MANIFEST_SHA,
        }
        self.write("reports/evidence/p93/final_delivery.json", json.dumps(delivery, indent=2) + "\n")
        p30 = {
            "schema": "dg.ps4-p30-verification-result/1",
            "verdict": "PASS",
            "ok": True,
            "mode": "release",
            "errors": [],
            "counts": {"failed": 0, "passed": 161, "total": 161},
            "full_pkg": "C:/x/IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
            "summary": {
                "package": {"name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg", "bytes": PKG_BYTES, "sha256": PKG_SHA, "magic": "7f434e54"},
                "build_info": {"pkg_sha256": PKG_SHA, "split_release": "0", "extra_asset_file_count": "321", "elf_sha256": ELF_SHA},
            },
        }
        self.write("reports/evidence/p93/verify_p30_release_v21_artifact.json", json.dumps(p30))
        live = {
            "schema": "dgps4.p93.live-release-v21-verification/1",
            "verdict": "PASS",
            "ok": True,
            "exit_code": 0,
            "name": "IV0000-DGOD00001_00-DRUNKENGODDESS00-v2.1.pkg",
            "label": "ps4-fake-pkg-v2.1 single-file delivery",
            "package": {"sha256": PKG_SHA, "bytes": PKG_BYTES},
            "checks": [{"name": "x", "ok": True}],
        }
        self.write("reports/evidence/p93/verify_live_release_v21_final.json", json.dumps(live))
        report = self.report_text()
        self.write("reports/tasks/p93.md", report)

    def report_text(self) -> str:
        boot_tokens = "\n".join(f"- `{p}` {b} B `{s}`" for p, (b, s) in mod.BOOT_FILES.items())
        return f"""# p93 - PKG v2.1 final single-file release

## Summary

Final `ps4-fake-pkg-v2.1` single full `.pkg` (ONE file, not split parts) supersedes `ps4-fake-pkg-v2.0`
(PKG `{mod.V20_PKG}`). Hosted at {DELIVERY_URL}.

- PKG: {PKG_BYTES:,} B sha256 `{PKG_SHA}`
- Embedded ELF: {ELF_BYTES:,} B sha256 `{ELF_SHA}`
- Shader manifest: `{mod.SHADER_MANIFEST_SHA}`
- 321 runtime extras, uniform720 prepared_movies_manifest (85/85), 3 boot files:

{boot_tokens}

## Findings

- v2.0 superseded; single-file delivery on gofile (not a GitHub release asset, >2 GiB).
- Stale action-policy manifest 1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab is replaced.
- Console/hardware remain PENDING-HARDWARE; no hardware PASS claimed.

## Changes

- Committed delivery metadata, p30 verifier output, live verifier output.

## Verification

```bash
python tools/ps4/release_gate/verify_p30_release.py --release-dir <dir> --full-pkg <pkg> --json-out out.json
python tools/ps4/release_gate/verify_live_release_agent51.py --live ...
```

- PkgTool pkg_validate 28 OK / 0 FAIL; extract matched.
- Live re-download verifier PASS on sha256 `{PKG_SHA}`.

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


class AuditP93Agent1Tests(unittest.TestCase):
    def test_consistent_final_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            res = f.run("--require-final")
            self.assertEqual(res["verdict"], "PASS", res["failures"])
            self.assertEqual(res["_rc"], 0)
            ids = {c["id"]: c for c in res["checks"]}
            self.assertTrue(ids["p30.verdict_pass"]["ok"])
            self.assertTrue(ids["live.verdict_pass"]["ok"])
            self.assertTrue(ids["claims.report_hashes_traceable"]["ok"])

    def test_missing_report_pending_and_require_final(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            res = f.run()
            self.assertEqual(res["verdict"], "PENDING_FINAL")
            self.assertEqual(res["_rc"], 5)
            res2 = f.run("--require-final")
            self.assertEqual(res2["verdict"], "FAIL")
            self.assertEqual(res2["_rc"], 1)

    def test_split_parts_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            man = json.loads((f.meta / "release-manifest.json").read_text())
            man["schema"] = "dg.ps4-release-split/1"
            man["parts"] = [
                {"name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa", "bytes": 1, "sha256": "c" * 64}
            ]
            (f.meta / "release-manifest.json").write_text(json.dumps(man))
            # also make build-info claim split_release=1
            bi = (f.meta / "build-info.txt").read_text().replace("split_release=0", "split_release=1")
            (f.meta / "build-info.txt").write_text(bi)
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"]: c for c in res["failures"]}
            self.assertIn("release_manifest.single_file", ids)
            self.assertIn("build_info.single_file", ids)

    def test_test_incomplete_label_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            dj = json.loads((f.ev / "final_delivery.json").read_text())
            dj["name"] = "TEST-INCOMPLETE-NOT-RELEASE-interim.pkg"
            dj["label"] = "TEST-INCOMPLETE-NOT-RELEASE"
            (f.ev / "final_delivery.json").write_text(json.dumps(dj))
            res = f.run()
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
            bi = bi.replace(PKG_SHA, mod.V20_PKG).replace(ELF_SHA, mod.V20_ELF)
            (f.meta / "build-info.txt").write_text(bi)
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("delivery.not_stale_pkg", ids)
            self.assertIn("build_info.elf_final", ids)
            self.assertIn("build_info.elf_not_rejected", ids)

    def test_old_staging_count_and_stale_manifest_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            dj = json.loads((f.ev / "final_delivery.json").read_text())
            dj["prepared_movies_manifest_sha256"] = mod.STALE_ACTION_MOVIES_MANIFEST
            (f.ev / "final_delivery.json").write_text(json.dumps(dj))
            bi = (f.meta / "build-info.txt").read_text().replace("extra_asset_file_count=321", "extra_asset_file_count=318")
            (f.meta / "build-info.txt").write_text(bi)
            res = f.run()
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
            res = f.run()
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
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("report.boot_files_pinned", ids)
            self.assertIn("report.extras_321_present", ids)

    def test_p30_and_live_for_wrong_sha_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            for name in ("verify_p30_release_v21_artifact.json", "verify_live_release_v21_final.json"):
                p = f.ev / name
                j = json.loads(p.read_text())
                s = json.dumps(j).replace(PKG_SHA, "9" * 64)
                p.write_text(s)
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("p30.final_result_present", ids)
            self.assertIn("live.final_result_present", ids)

    def test_github_delivery_url_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            dj = json.loads((f.ev / "final_delivery.json").read_text())
            dj["downloadPage"] = "https://github.com/aminegold2011-crypto/drunken-goddess-ps4/releases/download/ps4-fake-pkg-v2.1/x.pkg"
            (f.ev / "final_delivery.json").write_text(json.dumps(dj))
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            self.assertIn("delivery.url_external", {c["id"] for c in res["failures"]})

    def test_local_pkg_hash_check(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            # Build fixture whose PKG identity is the hash of a small synthetic file.
            data = b"\x7fCNT" + b"0" * 60
            pkg = Path(td) / "full.pkg"
            pkg.write_bytes(data)
            f.build_consistent()
            psha, pbytes = sha(data), len(data)
            for rel in ("reports/evidence/p93/final_delivery.json", "reports/evidence/p93/verify_p30_release_v21_artifact.json", "reports/evidence/p93/verify_live_release_v21_final.json", "reports/evidence/p93/release_metadata/build-info.txt"):
                p = f.root / rel
                t = p.read_text().replace(PKG_SHA, psha).replace(str(PKG_BYTES), str(pbytes))
                p.write_text(t)
            rep = (f.root / "reports/tasks/p93.md").read_text().replace(PKG_SHA, psha).replace(f"{PKG_BYTES:,}", f"{pbytes:,}")
            (f.root / "reports/tasks/p93.md").write_text(rep)
            # recompute metadata hashes after editing build-info
            bi_bytes = (f.meta / "build-info.txt").read_bytes()
            man = json.loads((f.meta / "release-manifest.json").read_text())
            man["files"] = [{"name": "build-info.txt", "bytes": len(bi_bytes), "sha256": sha(bi_bytes)}]
            (f.meta / "release-manifest.json").write_text(json.dumps(man))
            man_bytes = (f.meta / "release-manifest.json").read_bytes()
            (f.meta / "SHA256SUMS.txt").write_text(f"{sha(bi_bytes)}  build-info.txt\n{sha(man_bytes)}  release-manifest.json\n")
            res = f.run("--pkg", str(pkg))
            self.assertEqual(res["verdict"], "PASS", res["failures"])
            # now tamper
            bad = Path(td) / "tampered.pkg"
            bad.write_bytes(data + b"x")
            res2 = f.run("--pkg", str(bad))
            self.assertEqual(res2["verdict"], "FAIL")
            ids = {c["id"] for c in res2["failures"]}
            self.assertIn("pkg.sha256_matches_delivery", ids)
            self.assertIn("pkg.bytes_matches_delivery", ids)

    def test_metadata_sha_mismatch_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            (f.meta / "build-info.txt").write_text((f.meta / "build-info.txt").read_text() + "tampered=1\n")
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("release_manifest.file_hashes_match", ids)
            self.assertIn("sha256sums.match_committed_files", ids)

    def test_stale_reproduce_action_manifest_and_split_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            rep = (f.meta / "reproduce.sh").read_text()
            rep = rep.replace("export PS4_SPLIT_RELEASE='0'", "export PS4_SPLIT_RELEASE='1'")
            rep = rep.replace(
                "PS4_PREPARED_MOVIES_MANIFEST:-C:/x/prepared_movies_manifest.uniform720.json",
                "PS4_PREPARED_MOVIES_MANIFEST:-C:/dgps4-a51/repo/analysis/video/prepared_movies_manifest.json",
            )
            rep = rep.replace("export PS4_EXTRA_FILES='...'\n", "").replace("# extra_file_at_build='/host/a' -> 'analysis/gameplay/blueprint_probe.json'\n", "")
            (f.meta / "reproduce.sh").write_text(rep)
            # keep metadata hashes consistent so only the reproduce checks fire
            bi_bytes = (f.meta / "build-info.txt").read_bytes()
            rep_bytes = (f.meta / "reproduce.sh").read_bytes()
            man = json.loads((f.meta / "release-manifest.json").read_text())
            man["files"] = [
                {"name": "build-info.txt", "bytes": len(bi_bytes), "sha256": sha(bi_bytes)},
                {"name": "reproduce.sh", "bytes": len(rep_bytes), "sha256": sha(rep_bytes)},
            ]
            (f.meta / "release-manifest.json").write_text(json.dumps(man))
            man_bytes = (f.meta / "release-manifest.json").read_bytes()
            (f.meta / "SHA256SUMS.txt").write_text(
                f"{sha(bi_bytes)}  build-info.txt\n{sha(rep_bytes)}  reproduce.sh\n{sha(man_bytes)}  release-manifest.json\n"
            )
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            ids = {c["id"] for c in res["failures"]}
            self.assertIn("reproduce.single_file", ids)
            self.assertIn("reproduce.prepared_manifest_uniform720", ids)
            self.assertIn("reproduce.extras_recorded", ids)

    def test_build_info_stale_manifest_path_and_extra_count_mismatch_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.build_consistent()
            bi = (f.meta / "build-info.txt").read_text()
            bi = bi.replace(
                "prepared_movies_manifest=C:/x/prepared_movies_manifest.uniform720.json",
                "prepared_movies_manifest=C:/dgps4-a51/repo/analysis/video/prepared_movies_manifest.json",
            ).replace("extra_file_count=321", "extra_file_count=0")
            (f.meta / "build-info.txt").write_text(bi)
            bi_bytes = (f.meta / "build-info.txt").read_bytes()
            man = json.loads((f.meta / "release-manifest.json").read_text())
            man["files"] = [{"name": "build-info.txt", "bytes": len(bi_bytes), "sha256": sha(bi_bytes)}]
            (f.meta / "release-manifest.json").write_text(json.dumps(man))
            man_bytes = (f.meta / "release-manifest.json").read_bytes()
            (f.meta / "SHA256SUMS.txt").write_text(f"{sha(bi_bytes)}  build-info.txt\n{sha(man_bytes)}  release-manifest.json\n")
            res = f.run()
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
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            self.assertIn("build_info.prepared_manifest_uniform720", {c["id"] for c in res["failures"]})

    def test_stale_committed_evidence_without_delivery_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(Path(td))
            f.write(
                "reports/evidence/p93/release_metadata/build-info.txt",
                "split_release=1\npkg_sha256=" + mod.STALE_PKGS.copy().popitem()[0] + "\n",
            )
            res = f.run()
            self.assertEqual(res["verdict"], "FAIL")
            self.assertIn("final.not_published_stale_evidence", {c["id"] for c in res["failures"]})


if __name__ == "__main__":
    unittest.main()
