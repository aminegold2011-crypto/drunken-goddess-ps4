#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/verify_bundle_release_agent56.py (p85 agent-56).

Uses tiny synthetic fixtures that satisfy the verifier's checks by monkeypatching
the pinned anchors/expectations in-process; the real 2.5 GB bundle anchors are
covered by the committed evidence JSON produced from the live release.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

MOD_PATH = Path(__file__).resolve().parents[2] / "tools" / "ps4" / "release_gate" / "verify_bundle_release_agent56.py"

spec = importlib.util.spec_from_file_location("verify_bundle_release_agent56", MOD_PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

ORIG_GLOBALS = {
    name: getattr(mod, name)
    for name in (
        "BUNDLE_TAG", "RELEASE_ID", "TARGET_COMMIT", "EXPECTED_ASSET_COUNT", "EXPECTED_ASSET_BYTES",
        "EXPECTED_PAYLOAD_BYTES", "EXPECTED_PACK_BYTES", "EXPECTED_LOOSE_BYTES", "EXPECTED_ENTRIES",
        "EXPECTED_PACKED", "EXPECTED_LOOSE", "EXPECTED_PACKS", "EXPECTED_BUDGET_BYTES",
        "PINNED_FILES", "FONT_ATLAS_MANIFEST_SHA", "FONT_ATLAS_PAGES", "CONFIG_ENTRIES",
        "REFERENCE_METADATA", "EXTRA_METADATA",
    )
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


VALIDATOR_OK = """import sys
args = sys.argv[1:]
print("OK %s: schema=dg.asset-manifest/1 packs=1 entries=4 pack_bytes=16 validator=builtin-only root_checked=%s payloads=verified" % (args[0], args[args.index("--root") + 1]))
"""
VALIDATOR_FAIL = """import sys
print("FAIL payload validation: missing payloads=...")
sys.exit(1)
"""
REF_TOOL = """import sys
print("[bundle-reference] verify OK: label=bundle-test build_id=game-bundle-v2 packs=1 entries=4 loose=1 total_bytes=22")
"""


class Fixture:
    def __init__(self, root: Path):
        self.root = root
        self.flat = root / "flat"
        self.ref_tree = root / "ref_tree"
        self.bundle = root / "bundle"
        self.flat.mkdir()
        (self.ref_tree / "analysis" / "bundle_v2").mkdir(parents=True)
        (self.ref_tree / "tools" / "ps4").mkdir(parents=True)
        (self.ref_tree / "scripts" / "ps4").mkdir(parents=True)
        self.tag = "bundle-test"
        self.release_id = 777
        self.target = "f" * 40
        self.font_sha = "ab" * 32
        self.pack_data = b"PACK-PAYLOAD-000"
        self.video_data = b"VIDEO-DATA-000000"
        self._build()

    def _write(self, path: Path, data: bytes) -> dict:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return {"bytes": len(data), "sha256": sha(data)}

    def _build(self, override_report=None):
        pack_meta = self._write(self.flat / "core.dgpack", self.pack_data)
        video_meta = self._write(self.flat / "movie_00.mp4", self.video_data)
        entries = [
            {"path": "data/config/boot_config", "storage": "pack", "pack": "core", "size": 10, "sha256": sha(b"configdata")},
            {"path": "data/ui/font_atlas", "storage": "pack", "pack": "core", "size": 5, "sha256": self.font_sha},
            {"path": "textures/ui/font_atlas/font_atlas_000", "storage": "pack", "pack": "core", "size": 5, "sha256": sha(b"page0")},
            {"path": "video/movie_00.mp4", "storage": "loose", "size": len(self.video_data), "sha256": sha(self.video_data)},
        ]
        manifest_obj = {
            "schema": "dg.asset-manifest/1",
            "build_id": "game-bundle-v2",
            "packs": [{"id": "core", "path": "packs/core.dgpack", "bytes": len(self.pack_data), "sha256": sha(self.pack_data)}],
            "entries": entries,
        }
        manifest_bytes = (json.dumps(manifest_obj, indent=2, sort_keys=True) + "\n").encode()
        manifest_meta = self._write(self.ref_tree / "analysis" / "bundle_v2" / "manifest.json", manifest_bytes)
        self._write(self.flat / "manifest.json", manifest_bytes)
        sums_lines = [
            f"{manifest_meta['sha256']}  manifest.json",
            f"{pack_meta['sha256']}  packs/core.dgpack",
            f"{video_meta['sha256']}  video/movie_00.mp4",
        ]
        sums_bytes = ("\n".join(sums_lines) + "\n").encode()
        sums_meta = self._write(self.ref_tree / "analysis" / "bundle_v2" / "SHA256SUMS", sums_bytes)
        self._write(self.flat / "SHA256SUMS", sums_bytes)
        index_obj = {
            "schema": "dg.bundle-sha256-index/1",
            "algorithm": "sha256",
            "files": [
                {"path": "manifest.json", **manifest_meta},
                {"path": "packs/core.dgpack", **pack_meta},
                {"path": "video/movie_00.mp4", **video_meta},
            ],
            "totals": {"files": 3, "bytes": manifest_meta["bytes"] + pack_meta["bytes"] + video_meta["bytes"]},
        }
        index_bytes = (json.dumps(index_obj, indent=2, sort_keys=True) + "\n").encode()
        index_meta = self._write(self.ref_tree / "analysis" / "bundle_v2" / "sha256_index.json", index_bytes)
        self._write(self.flat / "sha256_index.json", index_bytes)
        totals = {
            "budget_bytes": 1000, "budget_compliant": True, "entries_loose": 1, "entries_packed": 3,
            "entries_total": 4, "pack_bytes": len(self.pack_data), "packs": 1,
            "loose_bytes": len(self.video_data), "total_bytes": len(self.pack_data) + len(self.video_data),
        }
        lock_obj = {
            "schema": "dg.game-bundle-lock/1",
            "build_id": "game-bundle-v2",
            "complete": True,
            "gaps": {"budget_overage_bytes": 0, "missing_fragments": [], "missing_payloads": {}},
            "totals": totals,
            "manifest": {"path": "manifest.json", **manifest_meta},
            "sha256sums": {"path": "SHA256SUMS", **sums_meta},
            "sha256_index": {"path": "sha256_index.json", **index_meta},
        }
        lock_bytes = (json.dumps(lock_obj, indent=2, sort_keys=True) + "\n").encode()
        lock_meta = self._write(self.ref_tree / "analysis" / "bundle_v2" / "bundle_lock.json", lock_bytes)
        self._write(self.flat / "bundle_lock.json", lock_bytes)
        budget_json = self._write(self.flat / "budget_report.json", b'{"ok": true}\n')
        budget_md = self._write(self.flat / "budget_report.md", b"budget report\n")
        ref_obj = {
            "schema": "dg.ps4-bundle-reference/1",
            "label": self.tag,
            "build_id": "game-bundle-v2",
            "counts": {"entries": 4, "loose_entries": 1, "packs": 1},
            "totals": {"loose_bytes": len(self.video_data), "pack_bytes": len(self.pack_data),
                       "total_bytes": len(self.pack_data) + len(self.video_data)},
            "files": {
                "SHA256SUMS": sums_meta, "bundle_lock.json": lock_meta,
                "manifest.json": manifest_meta, "sha256_index.json": index_meta,
            },
        }
        ref_bytes = (json.dumps(ref_obj, indent=2, sort_keys=True) + "\n").encode()
        ref_meta = self._write(self.ref_tree / "analysis" / "bundle_v2" / "reference.json", ref_bytes)
        flat_map = {
            "manifest.json": manifest_meta, "SHA256SUMS": sums_meta, "bundle_lock.json": lock_meta,
            "sha256_index.json": index_meta, "budget_report.json": budget_json, "budget_report.md": budget_md,
        }
        mapped_payloads = {
            "packs/core.dgpack": pack_meta, "video/movie_00.mp4": video_meta,
        }
        all_mapped = {**flat_map, **mapped_payloads}
        report_obj = {
            "schema": "dg.game-bundle-report/1",
            "build_id": "game-bundle-v2",
            "complete": True,
            "verification_passed": True,
            "artifacts": [{"path": p, **meta} for p, meta in sorted(all_mapped.items())],
            "totals": {**totals, "all_packs_within_2gib": True, "headroom_bytes": 1000 - totals["total_bytes"]},
            "verification": {
                "build_manifest": {"passed": True},
                "determinism": {"identical": True},
                "cpp_probe": {"status": "PASS"},
            },
        }
        if override_report is not None:
            report_obj = override_report(report_obj)
        report_bytes = (json.dumps(report_obj, indent=2, sort_keys=True) + "\n").encode()
        report_meta = self._write(self.flat / "bundle_report.json", report_bytes)
        flat_map["bundle_report.json"] = report_meta

        flat_assets = {
            "core.dgpack": pack_meta, "movie_00.mp4": video_meta,
            "manifest.json": manifest_meta, "SHA256SUMS": sums_meta, "bundle_lock.json": lock_meta,
            "sha256_index.json": index_meta, "budget_report.json": budget_json,
            "budget_report.md": budget_md, "bundle_report.json": report_meta,
        }
        assets = []
        for name, meta in sorted(flat_assets.items()):
            assets.append({
                "name": name, "size": meta["bytes"], "digest": "sha256:" + meta["sha256"],
                "state": "uploaded",
                "browser_download_url": f"https://github.com/o/r/releases/download/{self.tag}/{name}",
            })
        total_asset_bytes = sum(a["size"] for a in assets)
        release = {
            "id": self.release_id, "tag_name": self.tag, "target_commitish": self.target,
            "draft": False, "prerelease": True, "created_at": "2026-12-30T14:07:27Z",
            "published_at": "2026-12-30T14:44:14Z", "assets": assets,
        }
        self.release_path = self.root / "release.json"
        self.release_path.write_text(json.dumps(release, indent=2), encoding="utf-8")
        pins = {
            "reference.json": (ref_meta["bytes"], ref_meta["sha256"]),
            "manifest.json": (manifest_meta["bytes"], manifest_meta["sha256"]),
            "SHA256SUMS": (sums_meta["bytes"], sums_meta["sha256"]),
            "bundle_lock.json": (lock_meta["bytes"], lock_meta["sha256"]),
            "sha256_index.json": (index_meta["bytes"], index_meta["sha256"]),
            "budget_report.json": (budget_json["bytes"], budget_json["sha256"]),
            "budget_report.md": (budget_md["bytes"], budget_md["sha256"]),
            "bundle_report.json": (report_meta["bytes"], report_meta["sha256"]),
        }
        self.patched = {
            "BUNDLE_TAG": self.tag,
            "RELEASE_ID": self.release_id,
            "TARGET_COMMIT": self.target,
            "EXPECTED_ASSET_COUNT": len(assets),
            "EXPECTED_ASSET_BYTES": total_asset_bytes,
            "EXPECTED_PAYLOAD_BYTES": totals["total_bytes"],
            "EXPECTED_PACK_BYTES": totals["pack_bytes"],
            "EXPECTED_LOOSE_BYTES": totals["loose_bytes"],
            "EXPECTED_ENTRIES": 4,
            "EXPECTED_PACKED": 3,
            "EXPECTED_LOOSE": 1,
            "EXPECTED_PACKS": 1,
            "EXPECTED_BUDGET_BYTES": 1000,
            "PINNED_FILES": pins,
            "FONT_ATLAS_MANIFEST_SHA": self.font_sha,
            "FONT_ATLAS_PAGES": 1,
            "CONFIG_ENTRIES": ("data/config/boot_config",),
            "REFERENCE_METADATA": ("SHA256SUMS", "bundle_lock.json", "manifest.json", "sha256_index.json"),
            "EXTRA_METADATA": ("budget_report.json", "budget_report.md", "bundle_report.json"),
        }
        validator = VALIDATOR_OK
        ref_tool = REF_TOOL
        (self.ref_tree / "tools" / "ps4" / "validate_asset_manifest.py").write_text(validator, encoding="utf-8")
        (self.ref_tree / "scripts" / "ps4" / "bundle_reference.py").write_text(ref_tool, encoding="utf-8")

    def patch(self):
        for k, v in self.patched.items():
            setattr(mod, k, v)

    def run(self, with_bundle=True, json_out=None):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = mod.verify_bundle_release(
                self.flat, self.release_path, self.ref_tree,
                self.bundle if with_bundle else None, json_out,
            )
        return rc, out.getvalue()


class VerifyBundleReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="agent56_vbr_"))
        self.fx = Fixture(self.tmp)
        self.fx.patch()

    def tearDown(self):
        for k, v in ORIG_GLOBALS.items():
            setattr(mod, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _result(self, json_out=None):
        rc, out = self.fx.run(json_out=json_out)
        self.assertIn("[bundle-release-verify]", out)
        return rc, out

    def test_happy_path_and_determinism(self):
        out1 = self.tmp / "r1.json"
        out2 = self.tmp / "r2.json"
        rc1, _ = self._result(out1)
        self.assertEqual(rc1, 0)
        data = json.loads(out1.read_text(encoding="utf-8"))
        self.assertEqual(data["verdict"]["status"], "PASS")
        self.assertEqual(data["summary"]["checks_total"], 24)
        self.assertEqual(data["summary"]["checks_failed"], 0)
        self.assertEqual(data["summary"]["assets_verified"], 9)
        self.assertTrue(data["summary"]["payloads_verified_by_validator"])
        self.assertEqual(data["verdict"]["blockers"], [])
        self.assertTrue((self.fx.bundle / "packs" / "core.dgpack").is_file())
        self.assertTrue((self.fx.bundle / "video" / "movie_00.mp4").is_file())
        self.assertTrue((self.fx.bundle / "manifest.json").is_file())
        self.assertNotIn(str(self.tmp), json.dumps(data))
        # Second run (on existing assembled dir) produces byte-identical evidence.
        rc2, _ = self._result(out2)
        self.assertEqual(rc2, 0)
        self.assertEqual(out1.read_bytes(), out2.read_bytes())

    def test_tampered_flat_asset_detected(self):
        p = self.fx.flat / "core.dgpack"
        b = bytearray(p.read_bytes())
        b[0] ^= 0xFF
        p.write_bytes(bytes(b))
        out = self.tmp / "r.json"
        rc, _ = self._result(out)
        self.assertEqual(rc, 2)
        data = json.loads(out.read_text(encoding="utf-8"))
        failed = {c["id"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("flat_assets_sha256_vs_github", failed)
        self.assertIn("sha256sums_match_downloaded", failed)
        self.assertEqual(data["verdict"]["status"], "FAIL")

    def test_tampered_release_digest_detected(self):
        rel = json.loads(self.fx.release_path.read_text(encoding="utf-8"))
        for a in rel["assets"]:
            if a["name"] == "movie_00.mp4":
                a["digest"] = "sha256:" + "0" * 64
        self.fx.release_path.write_text(json.dumps(rel), encoding="utf-8")
        out = self.tmp / "tam.json"
        rc, _ = self._result(out)
        self.assertEqual(rc, 2)
        data = json.loads(out.read_text(encoding="utf-8"))
        failed = {c["id"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("flat_assets_sha256_vs_github", failed)

    def test_missing_asset_detected(self):
        (self.fx.flat / "budget_report.md").unlink()
        out = self.tmp / "missing.json"
        rc, _ = self._result(out)
        self.assertEqual(rc, 2)
        data = json.loads(out.read_text(encoding="utf-8"))
        failed = {c["id"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("flat_assets_present", failed)
        self.assertIn("extra_metadata_pins", failed)

    def test_tampered_reference_sums_detected(self):
        p = self.fx.ref_tree / "analysis" / "bundle_v2" / "SHA256SUMS"
        txt = p.read_text(encoding="utf-8")
        lines = txt.splitlines()
        lines[1] = "0" * 64 + "  packs/core.dgpack"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        out = self.tmp / "sums.json"
        rc, _ = self._result(out)
        self.assertEqual(rc, 2)
        data = json.loads(out.read_text(encoding="utf-8"))
        failed = {c["id"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("reference_file_SHA256SUMS", failed)
        self.assertIn("sha256sums_match_downloaded", failed)

    def test_tampered_manifest_detected(self):
        p = self.fx.ref_tree / "analysis" / "bundle_v2" / "manifest.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        m["entries"] = m["entries"][:3]
        p.write_text(json.dumps(m, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        out = self.tmp / "manifest.json"
        rc, _ = self._result(out)
        self.assertEqual(rc, 2)
        data = json.loads(out.read_text(encoding="utf-8"))
        failed = {c["id"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("reference_file_manifest.json", failed)
        self.assertIn("manifest_claims", failed)

    def test_validator_failure_detected(self):
        (self.fx.ref_tree / "tools" / "ps4" / "validate_asset_manifest.py").write_text(VALIDATOR_FAIL, encoding="utf-8")
        out = self.tmp / "valfail.json"
        rc, _ = self._result(out)
        self.assertEqual(rc, 2)
        data = json.loads(out.read_text(encoding="utf-8"))
        failed = {c["id"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("payload_validation", failed)
        self.assertFalse(data["summary"]["payloads_verified_by_validator"])

    def test_unmapped_release_asset_detected(self):
        rel = json.loads(self.fx.release_path.read_text(encoding="utf-8"))
        rogue = b"rogue"
        (self.fx.flat / "rogue.bin").write_bytes(rogue)
        rel["assets"].append({
            "name": "rogue.bin", "size": len(rogue), "digest": "sha256:" + sha(rogue),
            "state": "uploaded",
            "browser_download_url": f"https://github.com/o/r/releases/download/{self.fx.tag}/rogue.bin",
        })
        self.fx.release_path.write_text(json.dumps(rel), encoding="utf-8")
        out = self.tmp / "rogue.json"
        rc, _ = self._result(out)
        self.assertEqual(rc, 2)
        data = json.loads(out.read_text(encoding="utf-8"))
        failed = {c["id"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("flat_assets_present", failed)
        self.assertIn("release_metadata", failed)

    def test_stale_metadata_pin_detected_even_if_release_json_updated(self):
        p = self.fx.flat / "budget_report.md"
        data = b"tampered budget report\n"
        p.write_bytes(data)
        rel = json.loads(self.fx.release_path.read_text(encoding="utf-8"))
        for a in rel["assets"]:
            if a["name"] == "budget_report.md":
                a["size"] = len(data)
                a["digest"] = "sha256:" + sha(data)
        self.fx.release_path.write_text(json.dumps(rel), encoding="utf-8")
        out = self.tmp / "pin.json"
        rc, _ = self._result(out)
        self.assertEqual(rc, 2)
        res = json.loads(out.read_text(encoding="utf-8"))
        failed = {c["id"] for c in res["checks"] if c["status"] == "FAIL"}
        self.assertIn("extra_metadata_pins", failed)

    def test_cli_rejects_missing_inputs(self):
        rc = mod.main(["--flat-dir", str(self.tmp / "nope"), "--release-json", str(self.fx.release_path),
                       "--reference-tree", str(self.fx.ref_tree)])
        self.assertEqual(rc, 2)
        rc = mod.main(["--flat-dir", str(self.fx.flat), "--release-json", str(self.tmp / "nope.json"),
                       "--reference-tree", str(self.fx.ref_tree)])
        self.assertEqual(rc, 2)
        rc = mod.main(["--flat-dir", str(self.fx.flat), "--release-json", str(self.fx.release_path),
                       "--reference-tree", str(self.tmp)])
        self.assertEqual(rc, 2)

    def test_no_bundle_dir_fails_payload_validation(self):
        out = self.tmp / "nobundle.json"
        out_io = io.StringIO()
        with redirect_stdout(out_io):
            rc = mod.verify_bundle_release(self.fx.flat, self.fx.release_path, self.fx.ref_tree, None, out)
        self.assertEqual(rc, 2)
        data = json.loads(out.read_text(encoding="utf-8"))
        failed = {c["id"] for c in data["checks"] if c["status"] == "FAIL"}
        self.assertIn("payload_validation", failed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
