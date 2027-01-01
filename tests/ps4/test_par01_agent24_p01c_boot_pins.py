#!/usr/bin/env python3
"""Unit + negative-control tests for par01 P01-C agent-24 boot-pin/staging auditor.

Run directly:  python tests/ps4/test_par01_agent24_p01c_boot_pins.py
or via pytest/unittest discovery.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "ps4" / "par01" / "agent24" / "audit_p01c_boot_pins_staging.py"
P93_TOOL = REPO_ROOT / "tools" / "ps4" / "p93" / "agent24" / "audit_staging_payload_agent24.py"
CONTRACT = REPO_ROOT / "tools" / "ps4" / "p93" / "agent24" / "contract_default.json"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


MOD = _load_module("audit_p01c_tested", TOOL_PATH)


class ProbeRecordTests(unittest.TestCase):
    def test_find_probe_record_handles_map_and_blueprint_paths(self):
        entries = [
            {"asset": "Bacchus/Maps/Boot.umap", "generated_class": "Boot_C"},
            {"asset": "Bacchus/Gameplay/System/BP_GameMode_Boot.uasset", "generated_class": "BP_GameMode_Boot_C"},
            {"asset": "Other/BP_GameMode_Boot_Fake.uasset", "generated_class": "Fake_C"},
            {"asset": "Other/BP_PlayerController_Boot.uasset", "generated_class": "BP_PlayerController_Boot_C"},
        ]
        self.assertEqual(MOD.find_probe_record(entries, "Boot.umap")["generated_class"], "Boot_C")
        self.assertEqual(
            MOD.find_probe_record(entries, "BP_GameMode_Boot")["generated_class"], "BP_GameMode_Boot_C"
        )
        self.assertEqual(
            MOD.find_probe_record(entries, "BP_PlayerController_Boot")["generated_class"],
            "BP_PlayerController_Boot_C",
        )
        self.assertIsNone(MOD.find_probe_record(entries, "BP_Missing"))

    def test_probe_record_valid_requires_nonempty_fields_and_exports(self):
        good = {"generated_class": "X_C", "kind": "blueprint", "parent": "Actor", "export_count": 3}
        self.assertTrue(MOD.probe_record_valid(good))
        for key, val in (
            ("generated_class", ""),
            ("kind", "  "),
            ("parent", None),
            ("export_count", 0),
            ("export_count", True),
            ("export_count", "3"),
        ):
            bad = dict(good)
            bad[key] = val
            self.assertFalse(MOD.probe_record_valid(bad), f"{key}={val!r}")
        self.assertFalse(MOD.probe_record_valid(None))


class KvParseTests(unittest.TestCase):
    def test_parse_kv_stdout(self):
        text = "ok=true\nreached_title=true\nerror=\nnote=a=b\n\n"
        self.assertEqual(
            MOD.parse_kv_stdout(text),
            {"ok": "true", "reached_title": "true", "error": "", "note": "a=b"},
        )


class DetectorTests(unittest.TestCase):
    def _make_tree(self, root: Path, extras: dict[str, bytes], manifests: dict[str, bytes]):
        for rel, data in extras.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        for rel, data in manifests.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="par01_p01c_test_"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.good_manifest = b'{"policy":"uniform720","videos":[]}\n'
        self.stale_manifest = b'{"policy":"action","videos":[]}\n'
        self.extras = {
            "data/x.json": b'{"x":1}\n',
            "analysis/boot/widget.json": b'{"w":2}\n',
            "movies/movie_00.mp4": b"fake-mp4",
        }
        self.contract = {
            "extras": {
                "files": [
                    {"path": rel, "bytes": len(data), "sha256": sha(data)}
                    for rel, data in self.extras.items()
                ],
                "count": len(self.extras),
                "total_bytes": sum(len(d) for d in self.extras.values()),
            },
            "movie_manifest": {
                "copies": ["m/a.json", "m/b.json", "m/c.json"],
                "stale_action": {"sha256": sha(self.stale_manifest)},
            },
        }

    def _manifests(self, data: bytes):
        return {"m/a.json": data, "m/b.json": data, "m/c.json": data}

    def test_clean_tree_not_detected(self):
        tree = self.tmp / "clean"
        self._make_tree(tree, self.extras, self._manifests(self.good_manifest))
        res = MOD.lightweight_detector(tree, self.contract, self.stale_manifest)
        self.assertFalse(res["detected"], res["findings"])
        self.assertEqual(res["extras_checked"], 3)

    def test_missing_boot_extra_detected(self):
        tree = self.tmp / "missing_boot"
        self._make_tree(tree, self.extras, self._manifests(self.good_manifest))
        (tree / "data/x.json").unlink()
        res = MOD.lightweight_detector(tree, self.contract, self.stale_manifest)
        self.assertTrue(res["detected"])
        self.assertIn("missing_extras:1", res["findings"])
        self.assertEqual(res["missing"], ["data/x.json"])

    def test_tampered_extra_detected(self):
        tree = self.tmp / "tampered"
        self._make_tree(tree, self.extras, self._manifests(self.good_manifest))
        (tree / "movies/movie_00.mp4").write_bytes(b"FAKE-MP4")
        res = MOD.lightweight_detector(tree, self.contract, self.stale_manifest)
        self.assertTrue(res["detected"])
        self.assertTrue(any(f.startswith("mismatched_extras:") for f in res["findings"]))

    def test_manifest_missing_or_divergent_detected(self):
        tree = self.tmp / "missing_manifest"
        self._make_tree(tree, self.extras, self._manifests(self.good_manifest))
        (tree / "m/c.json").unlink()
        res = MOD.lightweight_detector(tree, self.contract, self.stale_manifest)
        self.assertTrue(res["detected"])
        self.assertIn("manifest_missing", res["findings"])

        tree2 = self.tmp / "differing_manifest"
        self._make_tree(tree2, self.extras, self._manifests(self.good_manifest))
        (tree2 / "m/b.json").write_bytes(self.good_manifest + b" ")
        res2 = MOD.lightweight_detector(tree2, self.contract, self.stale_manifest)
        self.assertTrue(res2["detected"])
        self.assertIn("manifest_copies_differ", res2["findings"])

    def test_stale_action_manifest_detected(self):
        tree = self.tmp / "stale"
        self._make_tree(tree, self.extras, self._manifests(self.stale_manifest))
        res = MOD.lightweight_detector(tree, self.contract, self.stale_manifest)
        self.assertTrue(res["detected"])
        self.assertIn("stale_manifest_1df0c144", res["findings"])


class ContractPinsTests(unittest.TestCase):
    def test_contract_boot_pins_and_staging_constants(self):
        c = json.loads(CONTRACT.read_text(encoding="utf-8"))
        pins = {b["path"]: (b["bytes"], b["sha256"]) for b in c["boot_files"]}
        self.assertEqual(len(pins), 3)
        expected = {
            "analysis/gameplay/blueprint_probe.json": (
                119926,
                "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
            ),
            "analysis/gameplay/extracted/event_scripts/title.json": (
                8457,
                "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
            ),
            "analysis/video/video_inventory.json": (
                491557,
                "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
            ),
        }
        self.assertEqual(pins, expected)
        self.assertEqual(c["extras"]["count"], 321)
        self.assertEqual(c["extras"]["total_bytes"], 191388946)
        self.assertEqual(
            c["extras"]["prefix_counts"],
            {"analysis": 184, "assets": 8, "data": 43, "movies": 86},
        )

    def test_help_and_dependencies_exist(self):
        self.assertTrue(P93_TOOL.is_file())
        proc = subprocess.run(
            [sys.executable, str(TOOL_PATH), "--help"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for flag in ("--tree", "--original-root", "--regen-bp", "--regen-extracted",
                     "--regen-video-json", "--stale-manifest", "--boot-slice"):
            self.assertIn(flag, proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
