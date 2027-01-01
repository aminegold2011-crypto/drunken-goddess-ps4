#!/usr/bin/env python3
"""Unit tests for agent-53 p93 crash-fix closure auditor (stdlib unittest, offline)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools/ps4/release_gate/audit_p93_crash_closure_agent53.py"

spec = importlib.util.spec_from_file_location("audit_p93_crash_closure_agent53", TOOL_PATH)
assert spec.loader is not None
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def _synthetic_boot():
    boot = {}
    for rel in mod.BOOT_FILES:
        content = ("synthetic boot payload " + rel).encode()
        boot[rel] = {
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
            "_content": content,
        }
    return boot


def _synthetic_cfg(boot):
    return {
        "boot_files": {k: {"sha256": v["sha256"], "bytes": v["bytes"]} for k, v in boot.items()},
        "interim_sha": mod.INTERIM_SHA,
        "final_elf_sha": mod.FINAL_ELF_SHA,
        "shader_manifest_sha": mod.SHADER_MANIFEST_SHA,
        "old_interim_elf_sha": mod.OLD_INTERIM_ELF_SHA,
        "old_p21_elf_sha": mod.OLD_P21_ELF_SHA,
        "bad_elf_shas": mod.BAD_ELF_SHAS,
        "superseded_elfs": mod.SUPERSEDED_ELFS,
        "known_old_pkgs": mod.KNOWN_OLD_PKGS,
        "stale_pkg_prefixes": mod.STALE_PKG_PREFIXES,
        "canonical_pkg_sha": mod.CANONICAL_PKG_SHA,
        "canonical_pkg_bytes": mod.CANONICAL_PKG_BYTES,
        "volatile_raw_pin": mod.VOLATILE_RAW_PIN,
        "uniform720": mod.UNIFORM720_SEMANTIC,
    }


FINAL_SHA = mod.CANONICAL_PKG_SHA
GOOD_REPORT = (
    "# p93\n## Summary\ninterim 6c411665 3 boot files blueprint_probe.json title.json "
    "video_inventory.json AssetMissing Boot.umap\n## Findings\nstale 1df0c144 "
    "prepared_movies_manifest old d6942f9a\n## Changes\n## Verification\n## Handoff\n"
).replace("d6942f9a", mod.OLD_INTERIM_ELF_SHA[:8])


def _good_evidence():
    return {
        "ok": True,
        "verdict": "PASS",
        "package": {
            "sha256": FINAL_SHA,
            "bytes": mod.CANONICAL_PKG_BYTES,
            "name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
        },
        "elf": {"sha256": mod.FINAL_ELF_SHA, "bytes": mod.FINAL_ELF_BYTES},
        "shaders": {"manifest_sha256": mod.SHADER_MANIFEST_SHA},
        "staging": {"extra_files": 321},
        "uniform720": {
            "policy": "uniform720",
            "entries": 85,
            "resolution": "1280x720",
            "output_bytes": 118386369,
            "bytes": 292017,
            "pack_digest": "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
        },
        "text": (
            f"final ELF {mod.FINAL_ELF_SHA} {mod.CANONICAL_ELF_BYTES} bytes 321 extras "
            f"PKG {mod.CANONICAL_PKG_SHA} tree {mod.CANONICAL_TREE_COMMIT} "
            f"{mod.SHADER_MANIFEST_SHA} 118386369 292017 1280x720 a670e088"
        ),
    }


def _release_fixture():
    return {
        "releases": [
            {
                "tag_name": "ps4-fake-pkg-v2.1",
                "name": "ps4-fake-pkg-v2.1",
                "html_url": "https://example.invalid/release",
                "assets": [
                    {
                        "name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
                        "size": mod.CANONICAL_PKG_BYTES,
                        "digest": "sha256:" + FINAL_SHA,
                    }
                ],
            }
        ],
        "tags": [{"name": "ps4-fake-pkg-v2.1"}],
    }


def _write_tree(root: Path, boot, *, boot_ok=True, evidence=None, report=GOOD_REPORT):
    (root / "reports/evidence/p93").mkdir(parents=True, exist_ok=True)
    (root / "reports/tasks").mkdir(parents=True, exist_ok=True)
    for rel, exp in boot.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(exp["_content"] if boot_ok else b"wrong-content")
    if evidence is not None:
        (root / "reports/evidence/p93/final_delivery.json").write_text(
            json.dumps(evidence, indent=1), encoding="utf-8"
        )
    if report is not None:
        (root / "reports/tasks/p93.md").write_text(report, encoding="utf-8")


class P93CrashClosureAuditorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="a53_p93_unittest_"))
        self.boot = _synthetic_boot()
        self.cfg = _synthetic_cfg(self.boot)
        self.fx = self.tmp / "releases.json"
        self.fx.write_text(json.dumps(_release_fixture()), encoding="utf-8")
        self.empty_fx = self.tmp / "releases_empty.json"
        self.empty_fx.write_text(
            json.dumps({"releases": [{"tag_name": "ps4-fake-pkg-v2.0", "assets": []}], "tags": []}),
            encoding="utf-8",
        )

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_production_boot_pins_match_repo_tree(self):
        for rel, exp in mod.BOOT_FILES.items():
            p = REPO_ROOT / rel
            self.assertTrue(p.is_file(), rel)
            sha = hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertEqual(sha, exp["sha256"], rel)
            self.assertEqual(p.stat().st_size, exp["bytes"], rel)

    def test_complete_fixture_verified(self):
        root = self.tmp / "pos"
        _write_tree(root, self.boot, evidence=_good_evidence())
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_CLOSURE_VERIFIED", res["blockers"])
        self.assertEqual(res["exit_code"], 0)

    def test_package_report_gp4_sha_not_treated_as_pkg_sha(self):
        root = self.tmp / "gp4"
        ev = _good_evidence()
        del ev["package"]
        _write_tree(root, self.boot, evidence=ev)
        rdir = root / "reports/evidence/p93/release_metadata"
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "package-report.json").write_text(
            json.dumps({
                "schema": "dg.ps4-package-report/1",
                "status": "ok",
                "package": {
                    "sha256": FINAL_SHA,
                    "bytes": mod.CANONICAL_PKG_BYTES,
                    "gp4": {"sha256": "de" * 32, "bytes": 53818},
                    "name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
                },
                "app": {"elf": {"sha256": mod.FINAL_ELF_SHA, "bytes": mod.FINAL_ELF_BYTES}},
            }),
            encoding="utf-8",
        )
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_CLOSURE_VERIFIED", res["blockers"])
        self.assertEqual(res["final_evidence"]["declared_final_pkg"]["sha256"], FINAL_SHA)

    def test_external_release_body_declaring_sha_passes_and_missing_sha_pending(self):
        def fx(body_sha: bool):
            return {
                "releases": [{
                    "tag_name": "ps4-fake-pkg-v2.1",
                    "name": "v2.1",
                    "html_url": "https://example.invalid/release",
                    "prerelease": True,
                    "body": ("Single file " + (FINAL_SHA if body_sha else "ffff" * 16) + "\nhttps://gofile.io/d/example"),
                    "assets": [{"name": "package-report.json", "size": 123, "digest": None}],
                }],
                "tags": [{"name": "ps4-fake-pkg-v2.1"}],
            }
        good_fx = self.tmp / "external_ok.json"
        good_fx.write_text(json.dumps(fx(True)), encoding="utf-8")
        root = self.tmp / "extok"
        _write_tree(root, self.boot, evidence=_good_evidence())
        res = mod.run_audit(root, live_github=True, github_fixture=str(good_fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_CLOSURE_VERIFIED", res["blockers"])
        chk = next(c for c in res["checks"] if c["id"] == "github_v21_single_file_pkg_asset")
        self.assertEqual(chk["status"], "PASS")
        self.assertIn("hosted externally", chk["detail"])
        bad_fx = self.tmp / "external_bad.json"
        bad_fx.write_text(json.dumps(fx(False)), encoding="utf-8")
        root2 = self.tmp / "extbad"
        _write_tree(root2, self.boot, evidence=_good_evidence())
        res2 = mod.run_audit(root2, live_github=True, github_fixture=str(bad_fx), config=self.cfg)
        self.assertEqual(res2["verdict"], "CRASH_FIX_CLOSURE_PENDING")
        self.assertTrue(any("github_v21_single_file_pkg_asset" in b for b in res2["blockers"]))

    def test_interim_sha_as_final_detected(self):
        ev = _good_evidence()
        ev["package"]["sha256"] = mod.INTERIM_SHA
        root = self.tmp / "interim"
        _write_tree(root, self.boot, evidence=ev)
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_EVIDENCE_INCONSISTENT")
        self.assertEqual(res["exit_code"], 1)

    def test_old_split_candidate_as_final_detected(self):
        ev = _good_evidence()
        ev["package"]["sha256"] = mod.OLD_AGENT51_SPLIT_PKG_SHA
        root = self.tmp / "old"
        _write_tree(root, self.boot, evidence=ev)
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_EVIDENCE_INCONSISTENT")
        self.assertEqual(res["exit_code"], 1)

    def test_wrong_boot_file_not_verified(self):
        root = self.tmp / "boot"
        _write_tree(root, self.boot, boot_ok=False, evidence=_good_evidence())
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertNotEqual(res["verdict"], "CRASH_FIX_CLOSURE_VERIFIED")
        self.assertEqual(res["exit_code"], 2)
        self.assertTrue(any("boot-required" in b for b in res["blockers"]))

    def test_missing_final_evidence_and_no_v21_pending(self):
        root = self.tmp / "pending"
        _write_tree(root, self.boot, evidence=None, report=GOOD_REPORT)
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.empty_fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_CLOSURE_PENDING")
        self.assertEqual(res["exit_code"], 2)

    def test_split_only_v21_release_detected(self):
        split_fx = self.tmp / "split.json"
        split_fx.write_text(
            json.dumps(
                {
                    "releases": [
                        {
                            "tag_name": "ps4-fake-pkg-v2.1",
                            "assets": [{"name": "X.pkg.part-aa", "size": 1, "digest": None}],
                        }
                    ],
                    "tags": [],
                }
            ),
            encoding="utf-8",
        )
        root = self.tmp / "split"
        _write_tree(root, self.boot, evidence=_good_evidence())
        res = mod.run_audit(root, live_github=True, github_fixture=str(split_fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_EVIDENCE_INCONSISTENT")

    def test_bad_local_pkg_magic_detected(self):
        lp = self.tmp / "bad.pkg"
        lp.write_bytes(b"NOTPKG")
        root = self.tmp / "localpkg"
        _write_tree(root, self.boot, evidence=_good_evidence())
        res = mod.run_audit(root, pkg=str(lp), live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_EVIDENCE_INCONSISTENT")

    def test_volatile_pin_hard_equality_warned(self):
        root = self.tmp / "pin"
        _write_tree(root, self.boot, evidence=_good_evidence())
        (root / "tools/ps4").mkdir(parents=True, exist_ok=True)
        (root / "tools/ps4/bad_verifier.py").write_text(
            f'EXPECTED = "{mod.VOLATILE_RAW_PIN}"\nif manifest_sha == "{mod.VOLATILE_RAW_PIN}":\n    pass\n',
            encoding="utf-8",
        )
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_CLOSURE_VERIFIED")
        self.assertTrue(any("run-volatile raw pin" in w for w in res["warnings"]))

    def test_failing_final_evidence_detected(self):
        root = self.tmp / "bad_ev"
        _write_tree(root, self.boot, evidence=_good_evidence())
        (root / "reports/evidence/p93/final_verify.json").write_text(
            json.dumps({"ok": False, "verdict": "FAIL"}), encoding="utf-8"
        )
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_EVIDENCE_INCONSISTENT")

    def test_test_incomplete_label_detected(self):
        ev = _good_evidence()
        ev["package"]["label"] = "TEST-INCOMPLETE-NOT-RELEASE"
        root = self.tmp / "label"
        _write_tree(root, self.boot, evidence=ev)
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_EVIDENCE_INCONSISTENT")

    def test_superseded_bad_elf_as_final_detected(self):
        ev = _good_evidence()
        ev["elf"]["sha256"] = mod.OLD_BAD_ELF_SHA
        root = self.tmp / "badelf"
        _write_tree(root, self.boot, evidence=ev)
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_EVIDENCE_INCONSISTENT", res["blockers"])
        self.assertEqual(res["exit_code"], 1)
        self.assertTrue(any("unshippable" in b for b in res["blockers"]))

    def test_canonical_elf_a1b86d9f_declared_passes_elf_check(self):
        self.assertEqual(mod.FINAL_ELF_SHA, mod.CANONICAL_ELF_SHA)
        self.assertEqual(mod.FINAL_ELF_BYTES, 8561560)
        ev = _good_evidence()
        self.assertEqual(ev["elf"]["sha256"], mod.CANONICAL_ELF_SHA)
        root = self.tmp / "goodelf"
        _write_tree(root, self.boot, evidence=ev)
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_CLOSURE_VERIFIED", res["blockers"])
        ids = {c["id"]: c["status"] for c in res["checks"]}
        self.assertEqual(ids.get("final_elf_canonical_tree_provenance"), "PASS")
        self.assertEqual(ids.get("declared_pkg_is_canonical_candidate"), "PASS")
        self.assertEqual(ids.get("local_pkg_is_canonical_candidate"), None)

    def test_stale_ef7_elf_f5f288ed_rejected(self):
        ev = _good_evidence()
        ev["elf"]["sha256"] = mod.STALE_TREE_ELF_SHA
        root = self.tmp / "staleelf"
        _write_tree(root, self.boot, evidence=ev)
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_EVIDENCE_INCONSISTENT")
        self.assertTrue(any("superseded/unshippable" in b for b in res["blockers"]), res["blockers"])

    def test_p95_tip_elf_950c7ed0_rejected(self):
        ev = _good_evidence()
        ev["elf"]["sha256"] = mod.P95_TIP_ELF_SHA
        root = self.tmp / "p95tip"
        _write_tree(root, self.boot, evidence=ev)
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_EVIDENCE_INCONSISTENT")
        self.assertTrue(any("superseded/unshippable" in b for b in res["blockers"]), res["blockers"])

    def test_a50_bad_elf_pkg_14681c9e_as_final_rejected(self):
        ev = _good_evidence()
        bad = "14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82"
        ev["package"]["sha256"] = bad
        root = self.tmp / "a50"
        _write_tree(root, self.boot, evidence=ev)
        res = mod.run_audit(root, live_github=True, github_fixture=str(self.fx), config=self.cfg)
        self.assertEqual(res["verdict"], "CRASH_FIX_EVIDENCE_INCONSISTENT")
        self.assertTrue(any("stale/superseded" in b or "stale" in b for b in res["blockers"]), res["blockers"])

    def test_stale_pkg_prefixes_classified(self):
        for pref in ("14681c9e", "85696293", "6a334b32"):
            self.assertIsNotNone(mod.stale_pkg_reason(pref + "0" * 56, mod.KNOWN_OLD_PKGS))
        self.assertIsNotNone(mod.stale_pkg_reason(mod.OLD_AGENT51_SPLIT_PKG_SHA, mod.KNOWN_OLD_PKGS))
        self.assertIsNone(mod.stale_pkg_reason(mod.CANONICAL_PKG_SHA, mod.KNOWN_OLD_PKGS))


if __name__ == "__main__":
    unittest.main()
