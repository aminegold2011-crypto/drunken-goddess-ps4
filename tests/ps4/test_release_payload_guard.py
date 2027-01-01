#!/usr/bin/env python3
"""Tests for the p95 fail-closed release payload-shape guard and the
package_full.py --extra-file-list / analysis+data staging fix.

Run from the repository root:
    python tests/ps4/test_release_payload_guard.py -v
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SCRIPTS_PS4 = REPO_ROOT / "scripts" / "ps4"
SCRIPTS_CI = SCRIPTS_PS4 / "ci"
for _p in (str(SCRIPTS_PS4), str(SCRIPTS_CI)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import package_full as pf  # noqa: E402
import verify_release_payload as guard  # noqa: E402

GUARD_SCRIPT = SCRIPTS_CI / "verify_release_payload.py"


def valid_report() -> dict:
    extras: list[dict] = []
    for path, sha in guard.REQUIRED_BOOT_PINS.items():
        extras.append({"path": path, "sha256": sha, "bytes": 1, "kind": "extra"})
    for path in guard.REQUIRED_MANIFEST_PATHS:
        extras.append(
            {
                "path": path,
                "sha256": guard.REQUIRED_MANIFEST_SHA256,
                "bytes": 292017,
                "kind": "extra",
            }
        )
    for path, sha in guard.REQUIRED_SHADERS.items():
        extras.append({"path": path, "sha256": sha, "bytes": 240, "kind": "shader"})
    index = 0
    while len(extras) < guard.DEFAULT_MIN_EXTRAS:
        extras.append(
            {
                "path": f"analysis/pad/entry_{index:03d}.bin",
                "sha256": "0" * 64,
                "bytes": 1,
                "kind": "extra",
            }
        )
        index += 1
    return {
        "schema": guard.REPORT_SCHEMA,
        "mode": "full",
        "dry_run": False,
        "staging": {
            "extra_asset_file_count": len(extras),
            "extra_asset_total_bytes": 191388946,
            "extras": extras,
        },
    }


class ReleasePayloadGuardTests(unittest.TestCase):
    def test_valid_report_passes(self) -> None:
        result = guard.audit_report(valid_report())
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["summary"]["required_boot_pins"], 3)
        self.assertEqual(result["summary"]["required_shaders"], 7)

    def test_missing_boot_pin_fails(self) -> None:
        report = valid_report()
        report["staging"]["extras"] = [
            e for e in report["staging"]["extras"]
            if e["path"] != "analysis/video/video_inventory.json"
        ]
        report["staging"]["extra_asset_file_count"] = len(report["staging"]["extras"])
        result = guard.audit_report(report)
        self.assertFalse(result["ok"])
        self.assertTrue(any("boot_pin:analysis/video/video_inventory.json" in e for e in result["errors"]))

    def test_tampered_boot_pin_fails(self) -> None:
        report = valid_report()
        for entry in report["staging"]["extras"]:
            if entry["path"] == "analysis/gameplay/blueprint_probe.json":
                entry["sha256"] = "f" * 64
        result = guard.audit_report(report)
        self.assertFalse(result["ok"])

    def test_stale_movies_manifest_fails(self) -> None:
        report = valid_report()
        for entry in report["staging"]["extras"]:
            if entry["path"] == "assets/prepared_movies_manifest.json":
                entry["sha256"] = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
        result = guard.audit_report(report)
        self.assertFalse(result["ok"])
        self.assertTrue(any("manifest:assets/prepared_movies_manifest.json" in e for e in result["errors"]))

    def test_missing_shader_fails(self) -> None:
        report = valid_report()
        report["staging"]["extras"] = [
            e for e in report["staging"]["extras"]
            if e["path"] != "assets/shaders/clear.frag.sb"
        ]
        report["staging"]["extra_asset_file_count"] = len(report["staging"]["extras"])
        result = guard.audit_report(report)
        self.assertFalse(result["ok"])

    def test_too_few_extras_fails(self) -> None:
        report = valid_report()
        report["staging"]["extras"] = report["staging"]["extras"][:320]
        report["staging"]["extra_asset_file_count"] = 320
        result = guard.audit_report(report)
        self.assertFalse(result["ok"])
        self.assertTrue(any("extras_min_count" in e for e in result["errors"]))

    def test_count_mismatch_fails(self) -> None:
        report = valid_report()
        report["staging"]["extra_asset_file_count"] = 999
        result = guard.audit_report(report)
        self.assertFalse(result["ok"])

    def test_dry_run_or_fixture_fails(self) -> None:
        for key, value in (("dry_run", True), ("mode", "fixture")):
            report = valid_report()
            report[key] = value
            self.assertFalse(guard.audit_report(report)["ok"], key)

    def test_cli_on_temp_report(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / "good.json"
            good.write_text(json.dumps(valid_report()), encoding="utf-8")
            rc0 = subprocess.run(
                [sys.executable, str(GUARD_SCRIPT), "--report", str(good)],
                capture_output=True, text=True,
            )
            self.assertEqual(rc0.returncode, 0, rc0.stdout + rc0.stderr)
            bad_report = valid_report()
            bad_report["staging"]["extra_asset_file_count"] = 0
            bad_report["staging"]["extras"] = []
            bad = Path(td) / "bad.json"
            bad.write_text(json.dumps(bad_report), encoding="utf-8")
            rc1 = subprocess.run(
                [sys.executable, str(GUARD_SCRIPT), "--report", str(bad)],
                capture_output=True, text=True,
            )
            self.assertEqual(rc1.returncode, 1)
            missing = subprocess.run(
                [sys.executable, str(GUARD_SCRIPT), "--report", str(Path(td) / "nope.json")],
                capture_output=True, text=True,
            )
            self.assertEqual(missing.returncode, 1)


class PackageFullExtraListTests(unittest.TestCase):
    def test_parser_accepts_extra_file_list(self) -> None:
        args = pf.build_parser().parse_args(
            ["--mode", "full", "--out", "out", "--extra-file-list", "extras.tsv"]
        )
        self.assertEqual(args.extra_file_list, "extras.tsv")

    def test_extra_stage_prefixes_allow_analysis_and_data(self) -> None:
        for rel in (
            "analysis/gameplay/blueprint_probe.json",
            "analysis/fonts/atlas/font_atlas_000.r8",
            "data/gameplay/config.json",
            "assets/prepared_movies_manifest.json",
            "movies/movie_00.mp4",
        ):
            self.assertEqual(pf._validate_extra_stage_path(rel, what="--extra-file"), rel)

    def test_extra_file_list_plans_tsv_entries(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            host_a = root / "blueprint_probe.json"
            host_b = root / "config.json"
            host_a.write_bytes(b'{"blueprint":true}\n')
            host_b.write_bytes(b'{"config":1}\n')
            tsv = root / "extras.tsv"
            tsv.write_text(
                "# comment line\n"
                f"{host_a.as_posix()}\tanalysis/gameplay/blueprint_probe.json\n"
                f"{host_b.as_posix()}\tdata/gameplay/config.json\n",
                encoding="utf-8",
            )
            args = pf.build_parser().parse_args(
                [
                    "--mode", "full",
                    "--out", str(root / "out"),
                    "--extra-file-list", str(tsv),
                ]
            )
            records = pf.plan_extra_files(args)
            by_path = {r["path"]: r for r in records}
            self.assertEqual(
                sorted(by_path),
                ["analysis/gameplay/blueprint_probe.json", "data/gameplay/config.json"],
            )
            self.assertEqual(
                by_path["analysis/gameplay/blueprint_probe.json"]["sha256"],
                hashlib.sha256(host_a.read_bytes()).hexdigest(),
            )
            self.assertEqual(
                by_path["data/gameplay/config.json"]["sha256"],
                hashlib.sha256(host_b.read_bytes()).hexdigest(),
            )


if __name__ == "__main__":
    unittest.main()
