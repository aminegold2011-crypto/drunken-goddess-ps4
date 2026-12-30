#!/usr/bin/env python3
"""Tests for the p45 agent-34 engine-level UGameUserSettings evidence slice.

Run from the repository root:

  python tests/rev/test_p45_agent34_engine_settings.py -v
  python -m unittest discover -s tests/rev -p "test_p45_agent34*.py" -v

The committed `analysis/rev/p45_agent34_engine_settings.json` is checked for
schema, count and control-flow facts, and `policy_vectors.json` is exercised
through a small test-oracle model of the bootstrap and path rules recovered in
`docs/rev/p45_agent34_engine_settings.md`. These vectors verify the recovered
rules; they are not port code.

If the original shipping executable is present at the default cache path (or
`P45_AGENT34_EXE`), the probe CLI is also re-run with `--check --ini` against
the committed capture fixture. On machines without the original exe that test
is skipped; the evidence and vector checks still run.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
VECTORS_DIR = HERE / "p45_agent34_vectors"
VECTOR_FILE = VECTORS_DIR / "policy_vectors.json"
CAPTURE_FILE = VECTORS_DIR / "GameUserSettings.capture.ini"
EVIDENCE_FILE = REPO_ROOT / "analysis" / "rev" / "p45_agent34_engine_settings.json"
PROBE_SCRIPT = REPO_ROOT / "tools" / "rev" / "p45_agent34_probe.py"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)

EXPECTED_CAPTURE_CANONICAL_BYTES = 1932
EXPECTED_CAPTURE_CANONICAL_SHA256 = (
    "f438d2f362ed80b8a241dd9f55c06b0f3bc50960372c22af940ad368450cdda7"
)
EXPECTED_CAPTURE_LF_BYTES = 1860
EXPECTED_CAPTURE_LF_SHA256 = (
    "cbb62c6ead01f116e5deb1d68853fff12c0e9b6c3f147e8ac7bae24274fb8eee"
)
MISSING = object()
_WTOI_RE = re.compile(r"^\s*([+-]?[0-9]+)")


# ---------------------------------------------------------------------------
# Test-oracle model of the recovered engine bootstrap/path control flow
# ---------------------------------------------------------------------------
def _wtoi(text: str) -> int:
    match = _WTOI_RE.match(text)
    return int(match.group(1)) if match else 0


def _lookup(config: dict, section: str, key: str):
    section_values = config.get(section)
    if section_values is None:
        return MISSING
    return section_values.get(key, MISSING)


def _get_string(config: dict, section: str, key: str, default: str):
    raw = _lookup(config, section, key)
    if raw is MISSING:
        return False, default
    return True, raw


def _get_int(config: dict, section: str, key: str, default):
    raw = _lookup(config, section, key)
    if raw is MISSING:
        return False, default
    return True, _wtoi(raw)


def _get_bool(config: dict, section: str, key: str, default: bool):
    raw = _lookup(config, section, key)
    if raw is MISSING:
        return False, default
    if raw == "True":
        return True, True
    if raw == "False":
        return True, False
    raise ValueError(f"unexpected bool literal in vector: {raw!r}")


def run_bootstrap_oracle(vector: dict, constants: dict) -> dict:
    engine = vector["engine_config"]
    game = vector["game_config"]
    engine_section = constants["engine_section"]
    class_key = constants["class_name_key"]
    default_class = constants["default_class_name"]

    class_found, class_value = _get_string(
        engine, engine_section, class_key, default_class
    )
    class_lookup = {
        "section": engine_section,
        "key": class_key,
        "default": default_class,
        "found": class_found,
        "value": class_value,
    }
    # The bootstrap selects the resolved string when non-empty, else the empty
    # wide literal at 0x146922a20.
    section = class_value if class_value else ""

    version_found, version_value = _get_int(
        game, section, constants["version_key"], 0
    )
    version_lookup = {
        "section": section,
        "key": constants["version_key"],
        "default": 0,
        "found": version_found,
        "value": version_value,
    }
    gate_passed = bool(version_found and version_value == constants["version_value_required"])

    result = {
        "resolved_class_name": class_value,
        "section": section,
        "class_name_lookup": class_lookup,
        "version_lookup": version_lookup,
        "gate_passed": gate_passed,
        "reads": [],
        "values": None,
    }
    if not gate_passed:
        return result

    defaults = constants["defaults"]
    reads = []
    values = {}
    for spec in constants["default_reads_order"]:
        key = spec["key"]
        getter = spec["getter"]
        default = defaults[key]
        if getter == "String":
            found, value = _get_string(game, section, key, default)
        elif getter == "Int":
            found, value = _get_int(game, section, key, default)
        elif getter == "Bool":
            found, value = _get_bool(game, section, key, default)
        else:
            raise AssertionError(f"unknown getter {getter}")
        reads.append({"key": key, "getter": getter, "found": found, "value": value})
        values[key] = value

    raw_fullscreen = values["FullscreenMode"]
    if raw_fullscreen == 0:
        normalized_fullscreen = 0
    elif raw_fullscreen == 1:
        normalized_fullscreen = 1
    else:
        normalized_fullscreen = 2

    b_use_desktop = values["bUseDesktopResolution"]
    res_x = values["ResolutionSizeX"]
    res_y = values["ResolutionSizeY"]
    desktop_fallback = bool(
        b_use_desktop and res_x == 0 and res_y == 0 and normalized_fullscreen != 2
    )
    effective_resolution = (
        "display_enumeration" if desktop_fallback else [res_x, res_y]
    )

    result["reads"] = reads
    result["values"] = {
        "bUseDesktopResolution": b_use_desktop,
        "FullscreenMode_raw": raw_fullscreen,
        "FullscreenMode_normalized": normalized_fullscreen,
        "ResolutionSizeX": res_x,
        "ResolutionSizeY": res_y,
        "DisplayID": values["DisplayID"],
        "DisplayIndex": values["DisplayIndex"],
        "bUseHDRDisplayOutput": values["bUseHDRDisplayOutput"],
        "desktop_fallback": desktop_fallback,
        "effective_resolution": effective_resolution,
    }
    return result


def sanitize_saveddir_suffix(raw_suffix, whitelist: str) -> str:
    if raw_suffix is None:
        return ""
    return "".join(ch for ch in raw_suffix if ch in whitelist)


def project_saved_dir(base: str, raw_suffix, whitelist: str) -> str:
    suffix = sanitize_saveddir_suffix(raw_suffix, whitelist)
    middle = "_" + suffix if suffix else ""
    return base + "Saved" + middle + "/"


def config_dir(base: str, raw_suffix, whitelist: str) -> str:
    return project_saved_dir(base, raw_suffix, whitelist) + "Config/"


def ini_path(base: str, raw_suffix, whitelist: str, constants: dict) -> str:
    return (
        config_dir(base, raw_suffix, whitelist)
        + constants["platform_dir"]
        + "/"
        + constants["config_filename"]
        + constants["ini_extension"]
    )


class PolicyVectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vectors = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        cls.constants = cls.vectors["constants"]

    def test_bootstrap_vectors_match_oracle(self):
        cases = self.vectors["bootstrap_vectors"]
        self.assertGreaterEqual(len(cases), 12)
        for vector in cases:
            with self.subTest(vector=vector["id"]):
                actual = run_bootstrap_oracle(vector, self.constants)
                self.assertEqual(vector["expected"], actual)

    def test_path_vectors_match_oracle(self):
        cases = self.vectors["path_vectors"]
        self.assertGreaterEqual(len(cases), 8)
        whitelist = self.constants["whitelist"]
        self.assertEqual(
            whitelist, "_0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        )
        for vector in cases:
            with self.subTest(vector=vector["id"]):
                base = vector["base"]
                raw = vector["raw_suffix"]
                self.assertEqual(
                    vector["expected_sanitized_suffix"],
                    sanitize_saveddir_suffix(raw, whitelist),
                )
                self.assertEqual(
                    vector["expected_saved_dir"],
                    project_saved_dir(base, raw, whitelist),
                )
                self.assertEqual(
                    vector["expected_config_dir"],
                    config_dir(base, raw, whitelist),
                )
                self.assertEqual(
                    vector["expected_ini_path"],
                    ini_path(base, raw, whitelist, self.constants),
                )

    def test_vector_coverage_requirements(self):
        bootstrap = {v["id"]: v for v in self.vectors["bootstrap_vectors"]}
        # The oracle must cover the four Version gate branches and all
        # desktop-fallback predicate inputs, plus fullscreen normalisation.
        self.assertTrue(bootstrap["default_section_pass_v5"]["expected"]["gate_passed"])
        self.assertEqual(
            bootstrap["class_override_selects_bcs_section"]["expected"]["section"],
            "/Script/Bacchus.BCS_GameUserSettings",
        )
        for skip_id in (
            "version_missing_skips_remaining_reads",
            "version_4_skips_remaining_reads",
            "version_6_skips_remaining_reads",
        ):
            self.assertFalse(bootstrap[skip_id]["expected"]["gate_passed"])
            self.assertEqual(bootstrap[skip_id]["expected"]["reads"], [])
        self.assertTrue(
            bootstrap["desktop_fallback_true_zero_zero_fullscreen0"]["expected"][
                "values"
            ]["desktop_fallback"]
        )
        self.assertFalse(
            bootstrap["windowed_mode_2_suppresses_desktop_fallback"]["expected"][
                "values"
            ]["desktop_fallback"]
        )
        self.assertEqual(
            bootstrap["fullscreen_3_normalizes_to_2_and_suppresses_fallback"][
                "expected"
            ]["values"]["FullscreenMode_normalized"],
            2,
        )
        self.assertEqual(
            bootstrap["fullscreen_missing_defaults_to_1_and_triggers_fallback"][
                "expected"
            ]["values"]["FullscreenMode_normalized"],
            1,
        )


class CaptureFixtureTests(unittest.TestCase):
    def test_capture_fixture_digests(self):
        raw = CAPTURE_FILE.read_bytes()
        self.assertEqual(len(raw), EXPECTED_CAPTURE_LF_BYTES)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), EXPECTED_CAPTURE_LF_SHA256)
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(raw.count(b"\r\n"), 0)
        self.assertEqual(raw.count(b"\n"), 72)

        canonical = raw.replace(b"\n", b"\r\n")
        self.assertEqual(len(canonical), EXPECTED_CAPTURE_CANONICAL_BYTES)
        self.assertEqual(
            hashlib.sha256(canonical).hexdigest(),
            EXPECTED_CAPTURE_CANONICAL_SHA256,
        )
        self.assertEqual(canonical.count(b"\r\n"), 72)
        self.assertNotIn(b"\n\n", canonical)

    def test_capture_fixture_sections_and_gate_line(self):
        canonical = CAPTURE_FILE.read_bytes().replace(b"\n", b"\r\n")
        lines = canonical.decode("utf-8").split("\r\n")
        self.assertEqual(lines[-1], "")
        self.assertEqual(
            lines[0], ";METADATA=(Diff=true, UseCommands=true)"
        )
        sections = [line[1:-1] for line in lines if line.startswith("[") and line.endswith("]")]
        self.assertEqual(
            sections,
            [
                "ScalabilityGroups",
                "/Script/Bacchus.BCS_GameUserSettings",
                "/Script/Engine.GameUserSettings",
                "/Script/Bacchus.BCS_UserSettingsSubsystem",
            ],
        )
        self.assertEqual(lines[45], "Version=5")  # 1-based line 46
        self.assertEqual(lines[66], "[/Script/Engine.GameUserSettings]")
        self.assertNotIn("[/Script/Engine.Engine]", lines)
        self.assertNotIn("GameUserSettingsClassName", canonical.decode("utf-8"))


class EvidenceJsonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev = json.loads(EVIDENCE_FILE.read_text(encoding="utf-8"))

    def test_schema_and_check_status(self):
        ev = self.ev
        self.assertEqual(ev["schema"], "p45_agent34_engine_settings_v1")
        self.assertEqual(ev["agent"], "agent-34")
        self.assertEqual(ev["task"], "p45")
        self.assertEqual(ev["role"], "helper")
        self.assertEqual(
            ev["exe"]["sha256"],
            "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        )
        self.assertEqual(ev["exe"]["size"], 151393064)
        self.assertEqual(ev["exe"]["image_base"], "0x140000000")
        checks = ev["checks"]
        self.assertEqual(checks["status"], "pass")
        self.assertEqual(checks["failed"], 0)
        self.assertGreaterEqual(checks["total"], 204)
        self.assertEqual(checks["passed"], checks["total"])
        for group in ("exe", "anchors", "vtable", "thunks", "functions", "flow"):
            self.assertIn(group, checks["by_group"])
            self.assertEqual(
                checks["by_group"][group]["passed"],
                checks["by_group"][group]["total"],
            )

    def test_anchor_encodings(self):
        anchors = self.ev["anchors"]
        self.assertEqual(len(anchors), 34)
        expected = {
            "Engine_ini_name": ("ansi", "Engine"),
            "GameUserSettings_ini_name": ("ansi", "GameUserSettings"),
            "ini_ext": ("ansi", ".ini"),
            "Windows_platform_dir": ("ansi", "Windows"),
            "slash_join": ("utf16le", "/"),
            "slash_path": ("utf16le", "/"),
            "ConfigDir_suffix": ("utf16le", "Config/"),
            "Saved_dir": ("utf16le", "Saved"),
            "class_name_key": ("utf16le", "GameUserSettingsClassName"),
            "version_key": ("utf16le", "Version"),
            "FindBranch_tag": ("utf16le", "FindBranch"),
            "GetString_tag": ("utf16le", "GetString"),
            "empty_wide": ("empty_wide", ""),
        }
        for name, (encoding, text) in expected.items():
            self.assertEqual(anchors[name]["encoding"], encoding, name)
            self.assertEqual(anchors[name]["text"], text, name)

    def test_vtables_and_thunks(self):
        vt = self.ev["vtable"]
        parent = vt["parent"]["slots"]
        self.assertEqual(vt["parent"]["va"], "0x146f10d60")
        self.assertEqual(parent["0x2d8"]["va"], "0x1428a1f90")
        self.assertEqual(parent["0x2e0"]["va"], "0x142890ae0")
        self.assertEqual(parent["0x2e8"]["va"], "0x14289afd0")
        self.assertEqual(parent["0x318"]["va"], "0x14289c640")
        self.assertEqual(parent["0x348"]["va"], "0x14288e8a0")
        self.assertEqual(parent["0x350"]["va"], "0x1428a1d50")
        bcs = vt["bcs"]
        self.assertEqual(bcs["va"], "0x147906290")
        self.assertEqual(
            bcs["derived_from_slot_pointers"],
            ["0x147906290"],
        )
        self.assertEqual(bcs["slots"]["0x2e0"]["va"], "0x142890ae0")
        self.assertEqual(bcs["slots"]["0x318"]["va"], "0x14289c640")
        self.assertEqual(bcs["slots"]["0x348"]["va"], "0x14288e8a0")
        self.assertEqual(bcs["slots"]["0x2d8"]["va"], "0x144db8e50")
        self.assertEqual(bcs["slots"]["0x2e8"]["va"], "0x144d19b70")
        self.assertIn(
            "0x1428a1f90",
            bcs["wrappers"]["validate_wrapper_0x144db8e50"]["direct_calls"],
        )
        self.assertIn(
            "0x14289afd0",
            bcs["wrappers"]["save_wrapper_0x144d19b70"]["direct_calls"],
        )

        thunks = self.ev["reflection_thunks"]
        self.assertEqual(thunks["entry_count"], 92)
        self.assertEqual(len(thunks["all_entries"]), 92)
        core = thunks["core"]
        self.assertEqual(len(core), 15)
        self.assertEqual(core["LoadSettings"]["table_index"], 56)
        self.assertEqual(core["LoadSettings"]["thunk"], "0x1425d71c0")
        self.assertEqual(core["LoadSettings"]["vtable_slot"], "0x2e0")
        self.assertEqual(core["SaveSettings"]["thunk"], "0x1425d7250")
        self.assertEqual(core["SaveSettings"]["vtable_slot"], "0x2e8")
        self.assertEqual(core["ValidateSettings"]["thunk"], "0x14263d370")
        self.assertEqual(core["ValidateSettings"]["vtable_slot"], "0x2d8")
        self.assertEqual(core["SetToDefaults"]["thunk"], "0x1425de050")
        self.assertEqual(core["SetToDefaults"]["vtable_slot"], "0x318")

    def test_function_and_gate_evidence(self):
        ev = self.ev
        funcs = ev["functions"]
        self.assertEqual(len(funcs), 14)
        load = funcs["LoadSettings"]
        self.assertEqual(load["va"], "0x142890ae0")
        self.assertEqual(load["instruction_count"], 237)
        self.assertIn("0x1412c9030", load["direct_calls"])
        self.assertIn("0x14288fbd0", load["direct_calls"])
        self.assertIn(
            "GameUserSettings_wide_section",
            funcs["config_setup_0x14288fbd0"]["anchor_refs"],
        )

        gate_func = funcs["static_bootstrap"]
        self.assertEqual(gate_func["va"], "0x142895750")
        self.assertEqual(gate_func["instruction_count"], 278)
        for anchor in (
            "engine_section",
            "default_class",
            "class_name_key",
            "version_key",
            "bUseDesktopResolution_key",
            "FullscreenMode_key",
            "ResolutionSizeX_key",
            "ResolutionSizeY_key",
            "DisplayID_key",
            "DisplayIndex_key",
            "bUseHDRDisplayOutput_key",
            "cvar_r_HDR_EnableHDROutput",
            "empty_wide",
        ):
            self.assertIn(anchor, gate_func["anchor_refs"])
        self.assertIn("0x14288fbd0", gate_func["direct_calls"])
        self.assertIn("0x141287620", gate_func["direct_calls"])
        self.assertIn("0x141285720", gate_func["direct_calls"])
        self.assertIn("0x141284ab0", gate_func["direct_calls"])

        flow = ev["flow"]
        self.assertTrue(all(x["ok"] for x in flow["raw_snippets"]))
        self.assertTrue(all(x["ok"] for x in flow["instruction_assertions"]))
        self.assertTrue(all(x["ok"] for x in flow["startup_filename_init"]))
        self.assertTrue(all(x["ok"] for x in flow["static_bootstrap_config_file_args"]))
        self.assertEqual(
            flow["static_bootstrap_direct_e8_callers"], ["0x144469513"]
        )
        gate_labels = [x["label"] for x in flow["raw_snippets"]]
        self.assertIn(
            "static_bootstrap Version found && Version==5 gate", gate_labels
        )
        self.assertIn(
            "static_bootstrap FullscreenMode normalize 0/1/other->2", gate_labels
        )
        self.assertIn(
            "static_bootstrap desktop-resolution fallback condition", gate_labels
        )

    def test_capture_evidence_matches_fixture(self):
        capture = self.ev["capture"]
        self.assertEqual(capture["canonical_crlf"]["bytes"], 1932)
        self.assertEqual(
            capture["canonical_crlf"]["sha256"], EXPECTED_CAPTURE_CANONICAL_SHA256
        )
        self.assertFalse(capture["raw"]["bom"])
        self.assertEqual(
            capture["section_order"],
            [
                "ScalabilityGroups",
                "/Script/Bacchus.BCS_GameUserSettings",
                "/Script/Engine.GameUserSettings",
                "/Script/Bacchus.BCS_UserSettingsSubsystem",
            ],
        )
        self.assertEqual(
            capture["section_key_counts"]["/Script/Bacchus.BCS_GameUserSettings"],
            49,
        )
        self.assertEqual(capture["version_hits"][0]["line"], 46)
        self.assertTrue(all(item["ok"] for item in capture["checks"]))


class ProbeCliTests(unittest.TestCase):
    def test_probe_check_with_live_capture(self):
        exe = Path(os.environ.get("P45_AGENT34_EXE", str(DEFAULT_EXE)))
        if not exe.exists():
            self.skipTest(f"shipping exe not present at {exe}")
        cmd = [
            sys.executable,
            str(PROBE_SCRIPT),
            "--check",
            "--no-write",
            "--ini",
            str(CAPTURE_FILE),
        ]
        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)
        self.assertIn("status=pass", proc.stdout)
        self.assertIn("anchors=34", proc.stdout)
        self.assertIn("thunk_table=92", proc.stdout)
        self.assertRegex(proc.stdout, r"checks=(\d+)/\1")
        self.assertIn(
            "canonical_sha256=" + EXPECTED_CAPTURE_CANONICAL_SHA256, proc.stdout
        )


if __name__ == "__main__":
    unittest.main()
