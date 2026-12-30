"""Tests for agent-50 p45-o2 deliverable (static decode of BCS/base GameUserSettings)."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROBE = REPO / "tools" / "rev" / "p45_agent50_probe.py"
DECODE = REPO / "analysis" / "rev" / "p45_agent50_savesettings_decode.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class DecodeJsonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(DECODE.read_text(encoding="utf-8"))
        cls.probe = _load_module(PROBE, "p45_agent50_probe_tested")

    def test_schema_and_identity(self):
        d = self.doc
        self.assertEqual(d["schema"], "p45_agent50_savesettings_decode_v1")
        self.assertEqual(d["task"], "p45")
        self.assertEqual(d["agent"], "agent-50")
        self.assertEqual(d["slice"], "p45-o2")
        self.assertEqual(d["exe"]["size"], 151393064)
        self.assertEqual(
            d["exe"]["sha256"].lower(),
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(d["exe"]["image_base"], "0x140000000")

    def test_functions_match_probe_table(self):
        expected = [f"0x{va:x}" for va, _, _, _ in self.probe.FUNCTION_TABLE]
        got = [f["va"] for f in self.doc["functions"]]
        self.assertEqual(got, expected)
        self.assertEqual(len(got), len(set(got)))
        for entry in self.doc["functions"]:
            self.assertGreater(entry["size"], 0)
            self.assertTrue(entry["role"])
            self.assertIn("confidence", entry)

    def test_key_functions_present_with_pseudocode(self):
        by_va = {f["va"]: f for f in self.doc["functions"]}
        required = [
            "0x144d19b70",  # BCS SaveSettings override
            "0x144d18570",  # BCS +0x2a0
            "0x144db6f80",  # BCS +0x2a8
            "0x144db8e50",  # BCS ValidateSettings
            "0x144db75b0",  # BCS +0x358
            "0x14289afd0",  # base SaveSettings
            "0x142890ae0",  # base LoadSettings
            "0x1428a1f90",  # base ValidateSettings
            "0x142875ca0",  # base +0x2a0
            "0x1428751a0",  # base +0x2a8
            "0x14288e8a0",  # Version==5 predicate
            "0x1428a1d50",  # set Version=5
        ]
        for va in required:
            self.assertIn(va, by_va)
            self.assertTrue(by_va[va].get("pseudocode"), f"no pseudocode for {va}")

    def test_vtables(self):
        vt = self.doc["vtables"]
        self.assertEqual(vt["base"]["va"], "0x146f10d60")
        self.assertEqual(vt["bcs"]["va"], "0x147906290")
        self.assertEqual(vt["base"]["slots"]["+0x2a0"], "0x142875ca0")
        self.assertEqual(vt["base"]["slots"]["+0x2a8"], "0x1428751a0")
        self.assertEqual(vt["base"]["slots"]["+0x2d8"], "0x1428a1f90")
        self.assertEqual(vt["base"]["slots"]["+0x2e0"], "0x142890ae0")
        self.assertEqual(vt["base"]["slots"]["+0x2e8"], "0x14289afd0")
        self.assertEqual(vt["base"]["slots"]["+0x358"], "0x142883420")
        self.assertEqual(vt["bcs"]["overrides_and_inherited"]["+0x2a0"], "0x144d18570")
        self.assertEqual(vt["bcs"]["overrides_and_inherited"]["+0x2a8"], "0x144db6f80")
        self.assertEqual(vt["bcs"]["overrides_and_inherited"]["+0x2d8"], "0x144db8e50")
        self.assertEqual(vt["bcs"]["overrides_and_inherited"]["+0x2e8"], "0x144d19b70")
        self.assertEqual(vt["bcs"]["overrides_and_inherited"]["+0x358"], "0x144db75b0")
        self.assertEqual(vt["bcs"]["overrides_and_inherited"]["+0x2e0"], "0x142890ae0")

    def test_key_order_against_probe_constants(self):
        cap = self.doc["key_order"]["capture"]
        self.assertEqual(cap["size"], 1932)
        self.assertEqual(
            cap["sha256"].lower(),
            "f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7",
        )
        self.assertEqual(cap["bcs_keys"], self.probe.BCS_KEYS)
        self.assertEqual(cap["inherited_engine_keys"], self.probe.ENGINE_KEYS)
        self.assertEqual(cap["scalability_keys"], self.probe.SCALABILITY_KEYS)
        self.assertEqual(len(cap["bcs_keys"]), 16)
        self.assertEqual(len(cap["inherited_engine_keys"]), 33)
        self.assertEqual(len(cap["scalability_keys"]), 12)
        self.assertEqual(cap["version_position_index_in_bcs_section"], 29)
        combined = cap["bcs_keys"] + cap["inherited_engine_keys"]
        self.assertEqual(combined[29], "Version")
        self.assertEqual(cap["sections"], self.probe.SECTION_ORDER)

    def test_anchor_counts_match_probe(self):
        a = self.doc["anchors"]
        self.assertEqual(len(a["bytes"]), len(self.probe.ANCHORS))
        self.assertEqual(len(a["rel32_targets"]), len(self.probe.REL32_TARGETS))
        self.assertEqual(len(a["rip_relative_ea"]), len(self.probe.RIP_EAS))
        self.assertEqual(len(a["strings"]), len(self.probe.STRINGS))
        self.assertEqual(len(a["constants"]), len(self.probe.CONSTANTS))
        self.assertEqual(len(a["iat"]), len(self.probe.EXPECTED_IAT))
        self.assertEqual(len(a["bytes"]), 224)

    def test_unresolved_and_auxiliary(self):
        ids = [u["id"] for u in self.doc["unresolved"]]
        self.assertEqual(ids, [f"p45-o2-u{i}" for i in range(1, 8)])
        for u in self.doc["unresolved"]:
            self.assertTrue(u["item"])
            self.assertTrue(u["next_probe"])
        aux = {x["va"] for x in self.doc["auxiliary_functions"]}
        self.assertTrue({"0x142d90c00", "0x14289bd50", "0x14288fbd0"} <= aux)
        self.assertEqual(len(self.doc["runtime_bss_globals"]), 9)


class ProbeCliTests(unittest.TestCase):
    def test_probe_script_exists_and_is_stdlib_only(self):
        self.assertTrue(PROBE.is_file())
        self.assertGreater(PROBE.stat().st_size, 30000)
        # Should run with -S (no site packages needed) and emit JSON.
        proc = subprocess.run(
            [sys.executable, "-S", str(PROBE), "check", "--exe",
             os.environ.get("P45_AGENT50_EXE", str(DEFAULT_EXE)), "--json"],
            capture_output=True, text=True, timeout=180,
        )
        if not DEFAULT_EXE.is_file() and "P45_AGENT50_EXE" not in os.environ:
            self.skipTest("pinned original exe not present on this host")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data.get("ok"), data)
        self.assertEqual(data.get("failures"), [])
        self.assertEqual(data["passed_checks"], data["total_checks"])
        self.assertEqual(data["total_checks"], 14)
        self.assertEqual(data["exe_sha256"].lower(),
                         "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082")
        self.assertIn("0x1468f22a0", data["iat_resolved"])
        self.assertEqual(data["iat_resolved"]["0x1468f22a0"], "USER32.dll!MapVirtualKeyExW")

    def test_optional_canonical_ini_cross_check(self):
        ini = os.environ.get("P45_AGENT12_CAPTURE")
        if not ini:
            self.skipTest("set P45_AGENT12_CAPTURE to a copy of agent-12 canonical INI to run")
        if not DEFAULT_EXE.is_file():
            self.skipTest("pinned original exe not present on this host")
        proc = subprocess.run(
            [sys.executable, "-S", str(PROBE), "check", "--exe", str(DEFAULT_EXE),
             "--ini", ini, "--json"],
            capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data.get("ok"), data)
        self.assertGreaterEqual(data["total_checks"], 24)
        self.assertEqual(data["passed_checks"], data["total_checks"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
