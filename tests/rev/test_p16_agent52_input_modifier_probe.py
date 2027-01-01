#!/usr/bin/env python3
"""Tests for the p16 agent-52 IMC_Search input-modifier (U07/C01) probe.

Run directly (stdlib only):
  python tests/rev/test_p16_agent52_input_modifier_probe.py
or:
  python -m unittest discover -s tests/rev -p 'test_p16_agent52_*.py' -v

The committed evidence JSON is always validated.  When the original shipping
executable is present locally, the probe is also re-run with --expect-json to
prove the evidence is byte-for-byte reproducible from the exe.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "tools/rev/p16_agent52_input_modifier_probe.py"
EVIDENCE = ROOT / "analysis/rev/p16_agent52_input_modifier_probe.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
EVIDENCE_SIZE = 86929
EVIDENCE_SHA256 = "b2c3d5e00f7c7a63210d62373a61109925e949f77225ad90f3c465d9f009e775"


class P16Agent52InputModifierProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    def test_schema_exe_and_all_checks_pass(self) -> None:
        e = self.evidence
        self.assertEqual(e["schema"], "dgps4.p16.agent52.input_modifiers.v1")
        self.assertEqual(e["generator"], "tools/rev/p16_agent52_input_modifier_probe.py")
        self.assertEqual(e["exe"]["size"], 151393064)
        self.assertEqual(
            e["exe"]["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(e["exe"]["image_base"], "0x140000000")
        checks = e["checks"]
        self.assertEqual(len(checks), 174)
        self.assertTrue(all(c["ok"] for c in checks))
        self.assertEqual(e["result"], {
            "pass": True,
            "checks_total": 174,
            "checks_passed": 174,
            "failed": [],
            "by_kind": {
                "bytes": 91,
                "constant": 6,
                "cooked_asset": 7,
                "exe": 1,
                "model_component_sum": 2,
                "model_vector": 28,
                "rel32": 13,
                "string": 2,
                "window_hash": 24,
            },
        })
        self.assertEqual(len(e["windows"]), 24)
        self.assertEqual(len(e["model_vectors"]), 30)

    def test_window_hashes_pin_recovered_functions(self) -> None:
        windows = {w["id"]: w for w in self.evidence["windows"]}
        expected = {
            "deadzone_ctor": ("0x1444bfe90", 0x3B,
                              "55d42c2d5ca5027e93bf1cb260be5242f81be914c7cbe9630f6f2cda1c4cfdfa"),
            "scalar_ctor": ("0x1444bffe0", 0x41,
                            "e02f8627a8461462253aa45d3eea5bf0435802a915e371bbd3fae1bf98327721"),
            "negate_ctor": ("0x1444bff10", 0x33,
                            "1574a15a694fea10aac217777dfa221db9b6ee4bca6cd11f1f1b1def4ae0f56c"),
            "swizzle_ctor": ("0x1444c0130", 0x2D,
                             "6639e85c54e1c9e335002199c8ce72a45bed9d21c21537b857cf8a52bb3c0868"),
            "look_ctor": ("0x144d0ea10", 0x2D,
                          "17dd33fcd8d92e93d3cfdd96c766515ecb105a2c5f21c25ed843e842bfbef1b2"),
            "look_registration": ("0x144cfdf60", 0xDD,
                                  "d0b2c90d985af169132ef9d09a94c027e9d3aeb793ada2f057bd5690c4ef9c80"),
            "deadzone_modify": ("0x1444cf350", 0x613,
                                "99c990782a0746cc696108ceed6115075e0d748c645148a38d0cac647bc6f963"),
            "negate_modify": ("0x1444cfa60", 0x75,
                              "90f92f8c1a6a778f60a98639f04a1d24b74f00d8b759ca514ac3fc7573a5c85f"),
            "scalar_modify": ("0x1444cfd40", 0x5A,
                              "201efbc5b56e644444062f2552b37646581f7755da6d8f51566d8df4b4816de2"),
            "swizzle_modify": ("0x1444d0830", 0x100,
                               "6b091977be3bed30f3125ebd5a58210d04f1acdd3b45ce8d2d840381d01b980a"),
            "look_modify": ("0x144dc2b30", 0xF1,
                            "da05de9004eac2a1f83704b00bcf77bdfab910ee5073f304bb4fea484397aa26"),
            "get_settings": ("0x144db7280", 0x4F,
                             "29a7f07ce458c16a5a621592837af88d538ed95743897f0474ed75c6013d81ba"),
            "look_sensitivity": ("0x144db78a0", 0x7A,
                                 "aa8f742522e569d346018038b68fb5fda104ae89c84711d052eb7a432501fbc1"),
            "look_lookup": ("0x144db3e00", 0x38,
                            "ce8836ad6faa6c58853263f21842e7a83e3188d461cb2b10578f3c3708453134"),
            "look_invert": ("0x144db80a0", 0x15,
                            "67ccc9481e98d1d05504a175e05774932cc52e85e9078e9e3ae544f44bec341e"),
            "gus_ctor": ("0x144d0e3f0", 0xE0,
                         "92520563543be2460bb56edf1ee625fda2d34446751262f9ac6294df16fc63de"),
            "gus_staticclass": ("0x144d09080", 0xE1,
                                "7ce2cd7bfd8110c4296590a2e58c9e169f7b0cbd2e5281a8f16346343a51bf78"),
            "base_ctor": ("0x142870310", 0xE9,
                          "2d55a52635d7df9ce26d89402cd9cb28cf63bced62244de33a603a46113d9ef4"),
        }
        for wid, (va, length, sha) in expected.items():
            w = windows[wid]
            self.assertEqual(w["va"], va, wid)
            self.assertEqual(w["length"], length, wid)
            self.assertEqual(w["expected_sha256"], sha, wid)
            self.assertEqual(w["actual_sha256"], sha, wid)

    def test_model_vectors_and_test_only_labels(self) -> None:
        e = self.evidence
        vectors = {v["id"]: v for v in e["model_vectors"]}
        configured = sorted(v["id"] for v in e["model_vectors"]
                            if v.get("configured_test_only"))
        self.assertEqual(configured, [
            "imc_rightstick_configured_testonly",
            "look_mouse_configured_testonly",
        ])
        sums = sorted(v["id"] for v in e["model_vectors"] if "components" in v)
        self.assertEqual(sums, [
            "combined_look_mouse_rightstick",
            "combined_move_w_d_leftstick",
        ])
        for tid in configured:
            self.assertIn("NOT a recovered default table", vectors[tid]["note"])
        # IMC chains and recovered defaults, bit-exact doubles + tag.
        ls = vectors["imc_leftstick_default"]
        self.assertEqual(ls["actual"]["bits"],
                         ["35fe49356db0d93f", "35fe49356db0c9bf", "0000000000000000"])
        self.assertEqual(ls["actual"]["tag"], 3)
        rs = vectors["imc_rightstick_default"]
        self.assertEqual(rs["actual"]["bits"],
                         ["35fe49356db0c93f", "35fe49356db0d9bf", "0000000000000000"])
        self.assertEqual(rs["actual"]["tag"], 3)
        # Negate_0 only flips Y (bX/bZ serialized false); tag forced to 3.
        neg = vectors["negate_tag0_to_3"]
        self.assertEqual(neg["actual"], {
            "x": 1.0, "y": -2.0, "z": 3.0, "tag": 3,
            "bits": ["000000000000f03f", "00000000000000c0", "0000000000000840"],
        })
        # Negate all-axes (S mapping) keeps z masked by prior SwizzleAxis.
        self.assertEqual(vectors["imc_S_tag2"]["actual"]["bits"],
                         ["0000000000000080", "000000000000f0bf", "0000000000000080"])
        self.assertEqual(vectors["imc_S_tag2"]["actual"]["tag"], 3)
        # Null settings: 32-byte copy unchanged with NO tag masking.
        nullv = vectors["look_null_settings_tag2"]
        self.assertEqual(nullv["actual"]["tag"], 2)
        self.assertEqual(nullv["actual"]["z"], 3.75)
        self.assertEqual(vectors["scalar_tag2_scale"]["actual"]["tag"], 3)
        self.assertEqual(vectors["deadzone_axial_type0"]["actual"]["bits"][1],
                         "000000e0ffffafbf")
        move = vectors["combined_move_w_d_leftstick"]
        self.assertEqual(move["actual"]["bits"],
                         ["8d7f524d1b6cf63f", "7380adb2e493e93f"])
        look = vectors["combined_look_mouse_rightstick"]
        self.assertEqual(look["actual"]["bits"],
                         ["e39f54d3069b0940", "e39f54d3069b11c0"])

    def test_cooked_and_string_checks(self) -> None:
        checks = {c["id"]: c for c in self.evidence["checks"]}
        self.assertEqual(checks["cooked_raw_dump_sha256"]["actual"],
                         "f82946fecf35ab51642897cd6570f75ed747219c63a0fa25f69e457ad7d28ff0")
        self.assertEqual(checks["cooked_exports_digest"]["actual"],
                         "827e06decc4c0be432c49632f916515d31ea7ba35e1791992fd46cf03d031ac3")
        self.assertEqual(checks["cooked_mappings_digest"]["actual"],
                         "0cee87bed71e64ec21786e768fa48602cebbba4b7ed61ffcbbfbd23268ade50c")
        self.assertEqual(checks["cooked_imc_search_identity"]["actual"],
                         "asset=/Game/Bacchus/Gameplay/Input/IMC_Search"
                         "|class=InputMappingContext|primary=2|exports=15")
        self.assertEqual(checks["string_looksettings_class"]["actual"],
                         "BCS_InputModifier_LookSettings")
        self.assertEqual(checks["string_gameusersettings_class"]["actual"],
                         "BCS_GameUserSettings")
        self.assertEqual(checks["look_modify_calls_sensitivity"]["actual"], "0x144db78a0")
        self.assertEqual(checks["look_modify_calls_invert"]["actual"], "0x144db80a0")
        self.assertEqual(checks["sens_tail_jmp"]["actual"], "e9e6c4ffff")
        self.assertEqual(checks["action_valuetype_read"]["actual"], "410fb64840")

    def test_recovered_facts_keep_unknowns_honest(self) -> None:
        facts = self.evidence["recovered_facts"]
        self.assertEqual(facts["look_settings_state"]["cdo_result"],
                         "both arrays empty => default index 5 yields 1.0f and invert false for both devices")
        self.assertIn("25,052 checks", facts["emulation_corroboration"])
        self.assertIn("0 mismatches", facts["emulation_corroboration"])
        unknowns = "\n".join(facts["unknowns"])
        self.assertIn("0x144db1f30", unknowns)
        self.assertIn("unrelated keybinding class", unknowns)
        self.assertIn("not recovered", unknowns)
        self.assertIn("no PS4/console execution is claimed", unknowns)
        self.assertEqual(facts["cdo_defaults"]["DeadZone"],
                         {"lower": "0.2f @+0x28", "upper": "1.0f @+0x2c",
                          "type": "1 Radial @+0x30"})

    def test_probe_evidence_is_reproducible(self) -> None:
        if not DEFAULT_EXE.is_file():
            self.skipTest(f"original exe not present at {DEFAULT_EXE}")
        proc = subprocess.run(
            [
                sys.executable,
                str(PROBE),
                "--expect-json",
                str(EVIDENCE),
                "--check",
                "--quiet",
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("[PASS]", proc.stdout)

    def test_evidence_sha256_matches_docs(self) -> None:
        raw = EVIDENCE.read_bytes()
        self.assertEqual(len(raw), EVIDENCE_SIZE)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), EVIDENCE_SHA256)
        doc = (ROOT / "docs/gameplay/search_rules_recovered.md").read_text(encoding="utf-8")
        self.assertIn(EVIDENCE_SHA256, doc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
