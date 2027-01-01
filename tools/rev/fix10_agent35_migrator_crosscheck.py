#!/usr/bin/env python3
"""Deterministic cross-check runner for the fix10 (agent-35) DGRS -> BCS migrator.

Pipeline:
  1. Build (or reuse) the C++ cross-check probe
     tools/rev/fix10_agent35_migrator_crosscheck.cpp against a candidate
     dg_save static library.
  2. Generate real legacy PS4 DGRS save trees with the candidate C++ legacy
     stores (variants v2 full, v1 minimal default, empty).
  3. Run tools/save/dgrs_to_bcs_migrate.py via its real CLI on each tree
     (default v19, v3 compatibility, merged-challenge variants).
  4. Verify every BCS output with the candidate C++ dg_save codec (generic
     GVAS parse + byte-exact resave, typed loaders, INI parse + typed decode)
     and with the Python recovered codec.
  5. If a live original capture manifest (and optionally the original live
     GameUserSettings.ini) is available, compare header metadata, overlapping
     GameData property names/types, SystemData byte-exact hash and INI keys.
  6. Write one deterministic JSON evidence file (no timestamps).

Usage (from repo root, candidate branch):
  python tools/rev/fix10_agent35_migrator_crosscheck.py \
      --lib-dir ..\\work\\par13d\\build-host\\lib \
      --probe ..\\work\\fix10\\bin\\fix10_agent35_migrator_crosscheck.exe

Without --probe the runner compiles the probe (needs g++ + libdg_save.a).
Exit code 0 iff every check passed.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MIGRATOR = REPO_ROOT / "tools" / "save" / "dgrs_to_bcs_migrate.py"
PROBE_SRC = REPO_ROOT / "tools" / "rev" / "fix10_agent35_migrator_crosscheck.cpp"
EVIDENCE_DEFAULT = (REPO_ROOT / "reports" / "evidence" / "fix10" / "agent35" /
                    "migrator_crosscheck.json")
SCHEMA = "fix10-agent35-migrator-crosscheck/1"

CODEC_DIR = REPO_ROOT / "tools" / "gameplay"
if str(CODEC_DIR) not in sys.path:
    sys.path.insert(0, str(CODEC_DIR))
import bcs_save_codec as codec  # noqa: E402

_spec = importlib.util.spec_from_file_location("dgrs_to_bcs_migrate_runner", MIGRATOR)
MIG_MOD = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = MIG_MOD
_spec.loader.exec_module(MIG_MOD)

EXPECTED_INI_TYPED = {
    "BorderlessRenderResolution": [1920, 1080],
    "LookSensitivityGamepad": 1,
    "LookSensitivityMouse": 2,
    "MoveKeyPreset": "WASD",
    "SearchFieldOfView": 95,
    "SearchMoveSpeedPercent": 110,
    "SoundVolumeBGM": 70,
    "SoundVolumeMaster": 80,
    "SoundVolumeSE": 60,
    "SoundVolumeVoice": 90,
    "TextSpeedType": 2,
    "bBacchusDefaultsApplied": True,
    "bInvertLookYGamepad": False,
    "bInvertLookYMouse": True,
    "bMoveKeyPresetInitialized": True,
    "bSpecialScreenEffect": True,
}
EXPECTED_V2_LOSSES = {
    ("double_fraction_truncated", "profile.runAlcoholConsumed"),
    ("double_fraction_truncated", "profile.search.playerAlcohol"),
    ("double_fraction_truncated", "settings.lookSensitivityGamepad"),
    ("double_fraction_truncated", "settings.lookSensitivityMouse"),
    ("double_fraction_truncated", "settings.searchFieldOfView"),
    ("ini_key_not_observed", "settings.dialogueTextSpeedScale"),
    ("legacy_only_field", "profile.search.bResetGlassLocation"),
    ("legacy_only_field", "profile.search.lockDrink"),
    ("legacy_only_field", "settings.autoSelectLayoutKeys"),
    ("legacy_only_field", "settings.frameRateIndex"),
    ("legacy_only_field", "settings.keyMappings"),
    ("legacy_only_field", "settings.keySwaps"),
    ("legacy_only_field", "settings.qualityIndex"),
    ("legacy_only_field", "settings.windowModeIndex"),
    ("legacy_only_field", "system.bootFlowPlayed"),
}
EXPECTED_INI_UNKNOWN_KEYS = [
    "bUseVSync", "bUseDynamicResolution", "ResolutionSizeX", "ResolutionSizeY",
    "LastUserConfirmedResolutionSizeX", "LastUserConfirmedResolutionSizeY",
    "FullscreenMode", "LastConfirmedFullscreenMode", "PreferredFullscreenMode",
    "AudioQualityLevel", "FrameRateLimit", "LastCPUBenchmarkResult",
    "LastGPUBenchmarkResult",
]
EXPECTED_INI_RAW = {
    "AudioQualityLevel": "2",
    "DialogueTextSpeedScale": "<absent>",
    "FrameRateLimit": "60.000000",
    "FullscreenMode": "0",
    "LastCPUBenchmarkResult": "123.456789",
    "LastGPUBenchmarkResult": "-4.500000",
    "ResolutionSizeX": "1920",
    "ResolutionSizeY": "1080",
    "TextSpeedType": "EBCS_TextSpeedType_Fast",
    "bDialogueIgnoreUserTextSpeed": "<absent>",
    "bUseDynamicResolution": "False",
    "bUseVSync": "True",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_meta(path: Path) -> dict:
    data = path.read_bytes()
    return {"size": len(data), "sha256": sha256_bytes(data)}


def run_cmd(cmd: list[str], cwd: Path | None = None) -> dict:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run([str(c) for c in cmd], cwd=str(cwd) if cwd else None,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env)
    return {"rc": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}


def parse_probe_json(proc: dict) -> dict | None:
    text = proc["stdout"].strip().splitlines()
    if not text:
        return None
    try:
        return json.loads(text[-1])
    except json.JSONDecodeError:
        return None


def display_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def find_compiler() -> str | None:
    env_cxx = os.environ.get("CXX")
    candidates = [env_cxx, shutil.which("g++"), r"C:\mingw64\bin\g++.exe",
                  r"C:\msys64\mingw64\bin\g++.exe"]
    for cand in candidates:
        if cand and Path(cand).exists():
            return str(cand)
    return None


def find_lib_dir(explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit)
        return p if (p / "libdg_save.a").is_file() else None
    for cand in (
        REPO_ROOT.parent / "work" / "par13d" / "build-host" / "lib",
        REPO_ROOT / "build-host" / "lib",
        REPO_ROOT / "build" / "lib",
        REPO_ROOT / "build" / "host" / "lib",
    ):
        if (cand / "libdg_save.a").is_file():
            return cand
    return None


class Checker:
    def __init__(self) -> None:
        self.checks: dict[str, bool] = {}
        self.failures: list[dict] = []

    def check(self, name: str, cond: bool, detail: object = None) -> bool:
        cond = bool(cond)
        self.checks[name] = cond
        if not cond:
            self.failures.append({"check": name, "detail": detail})
        return cond

    def eq(self, name: str, actual: object, expected: object) -> bool:
        return self.check(name, actual == expected,
                          {"actual": actual, "expected": expected})

    @property
    def ok(self) -> bool:
        return not self.failures and bool(self.checks)

    def summary(self) -> dict:
        passed = sum(1 for v in self.checks.values() if v)
        return {"passed": passed, "failed": len(self.checks) - passed,
                "ok": self.ok}


def report_summary(report: dict | None) -> dict | None:
    if not isinstance(report, dict):
        return None
    return {
        "schema": report.get("schema"),
        "tool": report.get("tool"),
        "status": report.get("status"),
        "error": report.get("error"),
        "options": report.get("options"),
        "legacy_base": report.get("legacy_base"),
        "outputs": report.get("outputs"),
        "counts": report.get("counts"),
        "inputs": report.get("inputs"),
        "unmigrated_legacy_files": report.get("unmigrated_legacy_files"),
        "losses": report.get("losses"),
        "warnings": report.get("warnings"),
    }


def run_case(*, label: str, variant: str, probe_exe: Path,
             runs_dir: Path, migrate_args: list[str],
             compat_v3: bool, expect_success: bool = True) -> dict:
    case_dir = runs_dir / label
    legacy_dir = case_dir / "legacy"
    out_dir = case_dir / "bcs"
    report_path = case_dir / "report.json"
    case_dir.mkdir(parents=True, exist_ok=True)

    gen_proc = run_cmd([probe_exe, "gen-legacy", legacy_dir, variant])
    gen_json = parse_probe_json(gen_proc)
    legacy_files = {}
    if legacy_dir.exists():
        for p in sorted(legacy_dir.rglob("*")):
            if p.is_file():
                rel = p.relative_to(legacy_dir).as_posix()
                meta = file_meta(p)
                meta["magic_hex"] = p.read_bytes()[:4].hex()
                legacy_files[rel] = meta

    mig_cmd = [sys.executable, MIGRATOR, "--root", legacy_dir,
               "--out", out_dir, "--report", report_path, "--quiet"] + migrate_args
    mig_proc = run_cmd(mig_cmd, cwd=REPO_ROOT)
    report = None
    if report_path.is_file():
        report = json.loads(report_path.read_text(encoding="utf-8"))

    verify_proc = None
    verify_json = None
    if migrate_args is not None and mig_proc["rc"] == 0:
        verify_cmd = [probe_exe, "verify-bcs", out_dir]
        if compat_v3:
            verify_cmd.append("--compat-v3")
        verify_proc = run_cmd(verify_cmd)
        verify_json = parse_probe_json(verify_proc)

    out_files = {}
    if out_dir.exists():
        for p in sorted(out_dir.iterdir()):
            if p.is_file():
                out_files[p.name] = file_meta(p)

    return {
        "label": label,
        "legacy_variant": variant,
        "migrate_args": migrate_args,
        "compat_v3": compat_v3,
        "expect_success": expect_success,
        "gen": {
            "rc": gen_proc["rc"],
            "stderr": gen_proc["stderr"].strip(),
            "json": gen_json,
            "legacy_files": legacy_files,
        },
        "migrate": {
            "rc": mig_proc["rc"],
            "stdout": mig_proc["stdout"].strip(),
            "stderr": mig_proc["stderr"].strip(),
            "report": report,
            "report_path": display_path(report_path),
        },
        "verify": {
            "rc": verify_proc["rc"] if verify_proc else None,
            "stderr": verify_proc["stderr"].strip() if verify_proc else None,
            "json": verify_json,
        },
        "output_files": out_files,
        "_out_dir": str(out_dir),
        "_report_path": str(report_path),
    }


def strip_internal(case: dict, out_root: Path) -> dict:
    """Remove absolute paths / internal fields from the evidence copy."""
    clean = copy.deepcopy(case)
    clean.pop("_out_dir", None)
    clean.pop("_report_path", None)
    if clean["migrate"]["report"] is not None:
        clean["migrate"]["report"] = report_summary(clean["migrate"]["report"])
    if clean["gen"]["json"] is not None:
        clean["gen"]["json"].pop("root", None)
    if clean["verify"]["json"] is not None:
        clean["verify"]["json"]["root"] = "<out>"
    return clean


def check_common_gvas(chk: Checker, prefix: str, probe_file: dict, *,
                      save_version: int, class_name: str,
                      expected_props: list[list[str]] | None = None) -> None:
    chk.check(f"{prefix}.present", probe_file.get("present") is True)
    chk.check(f"{prefix}.parse_ok", probe_file.get("parse_ok") is True)
    chk.eq(f"{prefix}.class_name", probe_file.get("class_name"), class_name)
    chk.eq(f"{prefix}.file_version", probe_file.get("file_version"), 3)
    chk.eq(f"{prefix}.ue4_version", probe_file.get("ue4_version"), 522)
    chk.eq(f"{prefix}.ue5_version", probe_file.get("ue5_version"), 1018)
    chk.eq(f"{prefix}.engine", probe_file.get("engine"), "5.8.4")
    chk.eq(f"{prefix}.custom_versions", probe_file.get("custom_versions"), 83)
    chk.check(f"{prefix}.resave_byte_exact",
              probe_file.get("resave_byte_exact") is True)
    chk.check(f"{prefix}.trailer_zero", probe_file.get("trailer_zero") is True)
    chk.check(f"{prefix}.unknown_props_false",
              probe_file.get("unknown_props") is False)
    chk.eq(f"{prefix}.save_data_version",
           probe_file.get("save_data_version"), save_version)
    if expected_props is not None:
        chk.eq(f"{prefix}.props", probe_file.get("props"), expected_props)


def check_v2_v19(chk: Checker, case: dict) -> None:
    label = "v2_v19"
    gen = case["gen"]
    chk.eq(f"{label}.gen.rc", gen["rc"], 0)
    chk.check(f"{label}.gen.ok", bool(gen["json"] and gen["json"].get("ok")))
    expected_legacy = {
        "save/profile.sav", "save/challenge.sav", "save/system.sav",
        "config/settings.sav", "config/achievements.sav",
    }
    chk.eq(f"{label}.gen.legacy_files", set(gen["legacy_files"]), expected_legacy)
    for rel, meta in gen["legacy_files"].items():
        chk.eq(f"{label}.legacy.{rel}.dgrs_magic", meta["magic_hex"], "44475253")
        chk.check(f"{label}.legacy.{rel}.nonzero", meta["size"] > 48)

    mig = case["migrate"]
    chk.eq(f"{label}.migrate.rc", mig["rc"], 0)
    report = mig["report"]
    chk.check(f"{label}.migrate.report_present", isinstance(report, dict))
    if not isinstance(report, dict):
        return
    chk.eq(f"{label}.migrate.status", report.get("status"), "ok")
    chk.eq(f"{label}.migrate.options", report.get("options"),
           {"game_data_version": 19, "system_data_version": 1,
            "challenge_mode": "separate"})
    chk.eq(f"{label}.migrate.legacy_base", report.get("legacy_base"), ".")
    counts = report.get("counts", {})
    chk.eq(f"{label}.report.mappings", counts.get("mappings"), 100)
    chk.eq(f"{label}.report.losses", counts.get("losses"), 15)
    chk.eq(f"{label}.report.warnings", counts.get("warnings"), 1)
    chk.eq(f"{label}.report.unmigrated", counts.get("unmigrated_legacy_files"), 1)
    chk.eq(f"{label}.report.output_names", set(report.get("outputs", {})),
           {"GameData.sav", "ChallengeData.sav", "SystemData.sav",
            "GameUserSettings.ini"})
    for name, meta in report.get("outputs", {}).items():
        chk.eq(f"{label}.output.{name}.matches_file", case["output_files"].get(name),
               {"size": meta["size"], "sha256": meta["sha256"]})
    unmigrated = report.get("unmigrated_legacy_files", [])
    chk.eq(f"{label}.unmigrated.relpaths", [u["relpath"] for u in unmigrated],
           ["config/achievements.sav"])
    if unmigrated:
        chk.eq(f"{label}.unmigrated.sha256", unmigrated[0]["sha256"],
               gen["legacy_files"]["config/achievements.sav"]["sha256"])
    loss_pairs = {(x["code"], x["source"]) for x in report.get("losses", [])}
    chk.eq(f"{label}.report.loss_pairs", loss_pairs, EXPECTED_V2_LOSSES)
    warnings = report.get("warnings", [])
    chk.eq(f"{label}.report.warning_codes", [w.get("code") for w in warnings],
           ["original_ini_keys_left_to_defaults"])
    if warnings:
        chk.check(f"{label}.report.ini_warning_35_keys",
                  "35 keys" in warnings[0].get("detail", ""))
    chk.eq(f"{label}.report.input_schema_versions", {
        k: v.get("schema_version") for k, v in report.get("inputs", {}).items()
    }, {"profile": 2, "challenge": 1, "system": 1, "settings": 2})
    chk.eq(f"{label}.report.mapping_status",
           counts.get("mapping_status"),
           {"bcs_default": 5, "collapsed": 1, "derived": 1,
            "dropped_ini_unobserved": 2, "dropped_legacy_only": 9, "mapped": 57,
            "mapped_cross_file": 1, "mapped_engine_ini": 11,
            "mapped_hypothesis": 2, "mapped_lossy": 7,
            "mapped_struct_array": 2, "mapped_to_ini": 1,
            "mirror_reported": 1})

    ver = case["verify"]
    chk.eq(f"{label}.verify.rc", ver["rc"], 0)
    pj = ver["json"] or {}
    chk.check(f"{label}.verify.ok", pj.get("ok") is True)
    chk.eq(f"{label}.verify.compat_v3", pj.get("compat_v3"), False)
    files = pj.get("files", {})
    gd = files.get("GameData.sav", {})
    check_common_gvas(chk, f"{label}.GameData", gd, save_version=19,
                      class_name="/Script/Bacchus.BCS_SaveGame")
    chk.eq(f"{label}.GameData.typed_load", gd.get("typed_load"), "failed")
    chk.eq(f"{label}.GameData.typed_error_code", gd.get("typed_error_code"),
           "UnsupportedVersion")
    cd = files.get("ChallengeData.sav", {})
    check_common_gvas(chk, f"{label}.ChallengeData", cd, save_version=19,
                      class_name="/Script/Bacchus.BCS_SaveGame",
                      expected_props=[
                          ["SaveDataVersion", "IntProperty"],
                          ["ChallengeMaxStartedInternalLevel", "IntProperty"],
                          ["ChallengeBattleRound", "IntProperty"],
                          ["bChallengeBattleUsesLevel4", "BoolProperty"],
                          ["ChallengeBGMGameLevel", "IntProperty"],
                      ])
    chk.eq(f"{label}.ChallengeData.typed_load", cd.get("typed_load"), "failed")
    chk.eq(f"{label}.ChallengeData.typed_error_code", cd.get("typed_error_code"),
           "UnsupportedVersion")
    sd = files.get("SystemData.sav", {})
    check_common_gvas(chk, f"{label}.SystemData", sd, save_version=1,
                      class_name="/Script/Bacchus.BCS_SystemSaveGame",
                      expected_props=[["SaveDataVersion", "IntProperty"],
                                      ["CultureName", "StrProperty"]])
    chk.eq(f"{label}.SystemData.typed_load", sd.get("typed_load"), "ok")
    chk.eq(f"{label}.SystemData.typed", sd.get("typed"),
           {"SaveDataVersion": 1, "CultureName": "en"})
    chk.check(f"{label}.SystemData.typed_resave_byte_exact",
              sd.get("typed_resave_byte_exact") is True)
    chk.eq(f"{label}.SystemData.unknown_fields", sd.get("unknown_fields"), 0)

    ini = pj.get("GameUserSettings.ini", {})
    chk.check(f"{label}.INI.present", ini.get("present") is True)
    chk.check(f"{label}.INI.parse_ok", ini.get("parse_ok") is True)
    chk.eq(f"{label}.INI.bom", ini.get("bom"), False)
    chk.eq(f"{label}.INI.crlf_only", ini.get("crlf_only"), True)
    chk.eq(f"{label}.INI.reserialize_byte_exact",
           ini.get("reserialize_byte_exact"), True)
    chk.eq(f"{label}.INI.sections", ini.get("sections"), 2)
    chk.eq(f"{label}.INI.typed_load", ini.get("typed_load"), "ok")
    chk.eq(f"{label}.INI.typed", ini.get("typed"), EXPECTED_INI_TYPED)
    chk.eq(f"{label}.INI.unknown_keys", ini.get("unknown_keys"),
           EXPECTED_INI_UNKNOWN_KEYS)
    chk.eq(f"{label}.INI.raw", ini.get("raw"), EXPECTED_INI_RAW)
    chk.eq(f"{label}.INI.LastWindowTitle", ini.get("LastWindowTitle"),
           "Drunken Goddess Reflux")

    # Python codec parse of outputs agrees with the C++ probe property list
    # and byte-exact resave.
    out_dir = Path(case["_out_dir"])
    for name in ("GameData.sav", "ChallengeData.sav", "SystemData.sav"):
        data = (out_dir / name).read_bytes()
        doc = codec.parse_gvas(data, codec.ORIGINAL_TOLERANT_POLICY)
        py_props = [[p.name.text, p.type_tree.name.text] for p in doc.properties]
        chk.eq(f"{label}.{name}.py_props_match_cpp", py_props,
               files.get(name, {}).get("props"))
        chk.eq(f"{label}.{name}.py_resave_exact", codec.serialize_gvas(doc), data)
        tf = MIG_MOD.parse_bcs_typed_any_version(data)
        chk.eq(f"{label}.{name}.py_resave_typed_exact",
               MIG_MOD.serialize_typed_file(tf), data)
        chk.eq(f"{label}.{name}.py_unknown_props", tf.unknown_properties, [])


def check_v2_v3(chk: Checker, case_v19: dict, case_v3: dict) -> None:
    label = "v2_v3"
    mig = case_v3["migrate"]
    chk.eq(f"{label}.migrate.rc", mig["rc"], 0)
    report = mig["report"]
    chk.check(f"{label}.migrate.report_present", isinstance(report, dict))
    if not isinstance(report, dict):
        return
    chk.eq(f"{label}.migrate.status", report.get("status"), "ok")
    chk.eq(f"{label}.migrate.options", report.get("options"),
           {"game_data_version": 3, "system_data_version": 1,
            "challenge_mode": "separate"})
    chk.eq(f"{label}.report.mappings", report.get("counts", {}).get("mappings"), 100)
    chk.eq(f"{label}.report.losses", report.get("counts", {}).get("losses"), 15)
    chk.eq(f"{label}.report.warnings", report.get("counts", {}).get("warnings"), 1)
    # Same SystemData + INI bytes as the v19 run; GVAS v3 differs only in the
    # SaveDataVersion value.
    for name in ("SystemData.sav", "GameUserSettings.ini"):
        chk.eq(f"{label}.{name}.same_as_v19",
               report["outputs"][name], case_v19["migrate"]["report"]["outputs"][name])
    for name in ("GameData.sav", "ChallengeData.sav"):
        chk.check(f"{label}.{name}.differs_from_v19",
                  report["outputs"][name]["sha256"] !=
                  case_v19["migrate"]["report"]["outputs"][name]["sha256"])

    ver = case_v3["verify"]
    chk.eq(f"{label}.verify.rc", ver["rc"], 0)
    pj = ver["json"] or {}
    chk.check(f"{label}.verify.ok", pj.get("ok") is True)
    chk.eq(f"{label}.verify.compat_v3", pj.get("compat_v3"), True)
    files = pj.get("files", {})
    gd = files.get("GameData.sav", {})
    check_common_gvas(chk, f"{label}.GameData", gd, save_version=3,
                      class_name="/Script/Bacchus.BCS_SaveGame")
    chk.eq(f"{label}.GameData.typed_load", gd.get("typed_load"), "ok")
    chk.check(f"{label}.GameData.typed_resave_byte_exact",
              gd.get("typed_resave_byte_exact") is True)
    chk.eq(f"{label}.GameData.unknown_fields", gd.get("unknown_fields"), 0)
    expected_gd_typed = {
        "AlcoholMax": 0,
        "ChallengeBGMGameLevel": 0,
        "ChallengeBattleRound": 0,
        "ChallengeMaxStartedInternalLevel": 1,
        "ClearRoundIndex": 3,
        "Coins": 1234,
        "GameLevel": 4,
        "LastSavedTime": 639343702546640000,
        "LevelWinCount": 9,
        "OneNightCount": 5,
        "PlayerLevel": 7,
        "RunAlcoholConsumed": 12,
        "SaveDataVersion": 3,
        "SearchState": {
            "FamAlcohol": 12,
            "MaxSearchCount": 5,
            "PlayerAlcohol": 45,
            "Rabbit0": ["SpotA", "Memo1", False],
            "RabbitAssignments": 2,
            "RabbitSpotName": "SpotA",
            "RemainingSearchCount": 2,
            "Soul0": ["Bar1", "Soul1"],
            "SoulAssignments": 2,
            "bInProgress": True,
            "bRabbitFound": True,
            "bWin": False,
        },
        "SeenSkillRanksSize": 2,
        "TotalXP": 8910,
        "UnlockedDrinkCount": 4,
        "bChallengeBattleUsesLevel4": False,
    }
    chk.eq(f"{label}.GameData.typed", gd.get("typed"), expected_gd_typed)

    cd = files.get("ChallengeData.sav", {})
    check_common_gvas(chk, f"{label}.ChallengeData", cd, save_version=3,
                      class_name="/Script/Bacchus.BCS_SaveGame")
    chk.eq(f"{label}.ChallengeData.typed_load", cd.get("typed_load"), "ok")
    chk.check(f"{label}.ChallengeData.typed_resave_byte_exact",
              cd.get("typed_resave_byte_exact") is True)
    chk.eq(f"{label}.ChallengeData.unknown_fields", cd.get("unknown_fields"), 0)
    expected_cd_typed = {
        "AlcoholMax": 0,
        "ChallengeBGMGameLevel": 3,
        "ChallengeBattleRound": 2,
        "ChallengeMaxStartedInternalLevel": 5,
        "ClearRoundIndex": 0,
        "Coins": 0,
        "GameLevel": 1,
        "LastSavedTime": 0,
        "LevelWinCount": 0,
        "OneNightCount": 0,
        "PlayerLevel": 1,
        "RunAlcoholConsumed": 0,
        "SaveDataVersion": 3,
        "SearchState": {
            "FamAlcohol": 0,
            "MaxSearchCount": 0,
            "PlayerAlcohol": 0,
            "RabbitAssignments": 0,
            "RabbitSpotName": "None",
            "RemainingSearchCount": 0,
            "SoulAssignments": 0,
            "bInProgress": False,
            "bRabbitFound": False,
            "bWin": True,
        },
        "SeenSkillRanksSize": 0,
        "TotalXP": 0,
        "UnlockedDrinkCount": 0,
        "bChallengeBattleUsesLevel4": True,
    }
    chk.eq(f"{label}.ChallengeData.typed", cd.get("typed"), expected_cd_typed)

    sd = files.get("SystemData.sav", {})
    check_common_gvas(chk, f"{label}.SystemData", sd, save_version=1,
                      class_name="/Script/Bacchus.BCS_SystemSaveGame")
    chk.eq(f"{label}.SystemData.typed_load", sd.get("typed_load"), "ok")
    chk.eq(f"{label}.SystemData.typed", sd.get("typed"),
           {"SaveDataVersion": 1, "CultureName": "en"})
    chk.check(f"{label}.SystemData.typed_resave_byte_exact",
              sd.get("typed_resave_byte_exact") is True)
    ini = pj.get("GameUserSettings.ini", {})
    chk.eq(f"{label}.INI.typed_load", ini.get("typed_load"), "ok")
    chk.eq(f"{label}.INI.typed", ini.get("typed"), EXPECTED_INI_TYPED)

    # Python host codec accepts the v3 outputs directly and resaves byte-exact.
    out_dir = Path(case_v3["_out_dir"])
    for name in ("GameData.sav", "ChallengeData.sav", "SystemData.sav"):
        data = (out_dir / name).read_bytes()
        tf = codec.load_typed(data)
        chk.eq(f"{label}.{name}.py_codec_save_data_version",
               tf.values["SaveDataVersion"], 1 if name == "SystemData.sav" else 3)
        chk.eq(f"{label}.{name}.py_codec_resave_exact", codec.save_typed(tf), data)
    # Pre-fix host codec rejects the v19 output with UNSUPPORTED_VERSION.
    for name in ("GameData.sav", "ChallengeData.sav"):
        data = (Path(case_v19["_out_dir"]) / name).read_bytes()
        try:
            codec.load_typed(data)
            rejected = False
        except codec.CodecError as exc:
            rejected = exc.code == "UNSUPPORTED_VERSION"
        chk.check(f"{label}.v19_{name}_rejected_by_host_codec", rejected)


def check_merged(chk: Checker, case_merged_v19: dict, case_merged_v3: dict) -> None:
    label = "v2_merged"
    mig = case_merged_v19["migrate"]
    chk.eq(f"{label}.v19.migrate.rc", mig["rc"], 0)
    report = mig["report"]
    chk.check(f"{label}.v19.report_present", isinstance(report, dict))
    if not isinstance(report, dict):
        return
    chk.eq(f"{label}.v19.status", report.get("status"), "ok")
    chk.eq(f"{label}.v19.options", report.get("options"),
           {"game_data_version": 19, "system_data_version": 1,
            "challenge_mode": "merged"})
    chk.eq(f"{label}.v19.output_names", set(report.get("outputs", {})),
           {"GameData.sav", "SystemData.sav", "GameUserSettings.ini"})
    chk.check(f"{label}.v19.no_challenge_file",
              not (Path(case_merged_v19["_out_dir"]) / "ChallengeData.sav").exists())
    rows = {(r["scope"], r["source"], r["target"]): r["status"]
            for r in report.get("mappings", [])}
    for src, target in (
        ("challenge.maxStartedInternalLevel",
         "BCS_SaveGame.ChallengeMaxStartedInternalLevel"),
        ("challenge.battleRound", "BCS_SaveGame.ChallengeBattleRound"),
        ("challenge.battleUsesLevel4", "BCS_SaveGame.bChallengeBattleUsesLevel4"),
        ("challenge.bgmGameLevel", "BCS_SaveGame.ChallengeBGMGameLevel"),
    ):
        chk.eq(f"{label}.v19.row.{src}", rows.get(("challenge", src, target)),
               "mapped")
    chk.eq(f"{label}.v19.row.lastSavedTime",
           rows.get(("challenge", "challenge.lastSavedTime",
                     "BCS_SaveGame.LastSavedTime")), "collapsed")
    gd_py = mig_mod_typed(Path(case_merged_v19["_out_dir"]) / "GameData.sav")
    chk.eq(f"{label}.v19.GameData.py_typed.challenge", {
        "ChallengeMaxStartedInternalLevel": gd_py.values["ChallengeMaxStartedInternalLevel"],
        "ChallengeBattleRound": gd_py.values["ChallengeBattleRound"],
        "bChallengeBattleUsesLevel4": gd_py.values["bChallengeBattleUsesLevel4"],
        "ChallengeBGMGameLevel": gd_py.values["ChallengeBGMGameLevel"],
        "SaveDataVersion": gd_py.values["SaveDataVersion"],
    }, {"ChallengeMaxStartedInternalLevel": 5, "ChallengeBattleRound": 2,
        "bChallengeBattleUsesLevel4": True, "ChallengeBGMGameLevel": 3,
        "SaveDataVersion": 19})
    ver19 = case_merged_v19["verify"]
    chk.eq(f"{label}.v19.verify.rc", ver19["rc"], 0)
    pj19 = ver19["json"] or {}
    files19 = pj19.get("files", {})
    chk.check(f"{label}.v19.verify.GameData_parse",
              files19.get("GameData.sav", {}).get("parse_ok") is True)
    chk.check(f"{label}.v19.verify.GameData_resave_exact",
              files19.get("GameData.sav", {}).get("resave_byte_exact") is True)
    chk.eq(f"{label}.v19.verify.ChallengeData_present",
           files19.get("ChallengeData.sav", {}).get("present"), False)

    # v3 merged: candidate C++ typed loader decodes folded challenge fields.
    mig3 = case_merged_v3["migrate"]
    chk.eq(f"{label}.v3.migrate.rc", mig3["rc"], 0)
    ver3 = case_merged_v3["verify"]
    chk.eq(f"{label}.v3.verify.rc", ver3["rc"], 0)
    pj3 = ver3["json"] or {}
    gd3 = pj3.get("files", {}).get("GameData.sav", {})
    chk.eq(f"{label}.v3.GameData.typed_load", gd3.get("typed_load"), "ok")
    chk.check(f"{label}.v3.GameData.typed_resave_byte_exact",
              gd3.get("typed_resave_byte_exact") is True)
    typed3 = gd3.get("typed", {})
    chk.eq(f"{label}.v3.GameData.typed.challenge", {
        k: typed3.get(k) for k in (
            "ChallengeMaxStartedInternalLevel", "ChallengeBattleRound",
            "bChallengeBattleUsesLevel4", "ChallengeBGMGameLevel",
            "LastSavedTime", "SaveDataVersion")
    }, {"ChallengeMaxStartedInternalLevel": 5, "ChallengeBattleRound": 2,
        "bChallengeBattleUsesLevel4": True, "ChallengeBGMGameLevel": 3,
        "LastSavedTime": 639343702546640000, "SaveDataVersion": 3})


def mig_mod_typed(path: Path):
    return MIG_MOD.parse_bcs_typed_any_version(path.read_bytes())


def check_v1_default(chk: Checker, case: dict) -> None:
    label = "v1_default"
    gen = case["gen"]
    chk.eq(f"{label}.gen.rc", gen["rc"], 0)
    chk.eq(f"{label}.gen.legacy_files", set(gen["legacy_files"]),
           {"save/profile.sav"})
    for meta in gen["legacy_files"].values():
        chk.eq(f"{label}.profile.dgrs_magic", meta["magic_hex"], "44475253")
        chk.check(f"{label}.profile.nonzero", meta["size"] > 48)
    mig = case["migrate"]
    chk.eq(f"{label}.migrate.rc", mig["rc"], 0)
    report = mig["report"]
    chk.check(f"{label}.report_present", isinstance(report, dict))
    if not isinstance(report, dict):
        return
    chk.eq(f"{label}.status", report.get("status"), "ok")
    chk.eq(f"{label}.output_names", set(report.get("outputs", {})),
           {"GameData.sav", "SystemData.sav"})
    chk.eq(f"{label}.inputs_present", {
        k: v.get("present") for k, v in report.get("inputs", {}).items()
    }, {"profile": True, "challenge": False, "system": False, "settings": False})
    chk.eq(f"{label}.report.mappings", report.get("counts", {}).get("mappings"), 57)
    chk.eq(f"{label}.report.losses", report.get("counts", {}).get("losses"), 0)
    chk.eq(f"{label}.report.warnings", report.get("counts", {}).get("warnings"), 0)
    chk.eq(f"{label}.report.mapping_status",
           report.get("counts", {}).get("mapping_status"),
           {"bcs_default": 9, "default_floor": 2, "dropped_legacy_only": 2,
            "mapped": 38, "mapped_lossy": 3, "mapped_sentinel": 1,
            "missing_source": 2})
    out_dir = Path(case["_out_dir"])
    gd_py = mig_mod_typed(out_dir / "GameData.sav")
    chk.eq(f"{label}.GameData.SaveDataVersion", gd_py.values["SaveDataVersion"], 19)
    chk.eq(f"{label}.GameData.PlayerLevel", gd_py.values["PlayerLevel"], 1)
    chk.eq(f"{label}.GameData.GameLevel", gd_py.values["GameLevel"], 1)
    sd_py = mig_mod_typed(out_dir / "SystemData.sav")
    chk.eq(f"{label}.SystemData.SaveDataVersion", sd_py.values["SaveDataVersion"], 1)
    chk.eq(f"{label}.SystemData.CultureName", sd_py.values["CultureName"], "")

    ver = case["verify"]
    chk.eq(f"{label}.verify.rc", ver["rc"], 0)
    pj = ver["json"] or {}
    files = pj.get("files", {})
    gd = files.get("GameData.sav", {})
    check_common_gvas(chk, f"{label}.GameData", gd, save_version=19,
                      class_name="/Script/Bacchus.BCS_SaveGame")
    chk.eq(f"{label}.GameData.typed_load", gd.get("typed_load"), "failed")
    chk.eq(f"{label}.GameData.typed_error_code", gd.get("typed_error_code"),
           "UnsupportedVersion")
    chk.eq(f"{label}.ChallengeData.present",
           files.get("ChallengeData.sav", {}).get("present"), False)
    sd = files.get("SystemData.sav", {})
    check_common_gvas(chk, f"{label}.SystemData", sd, save_version=1,
                      class_name="/Script/Bacchus.BCS_SystemSaveGame")
    chk.eq(f"{label}.SystemData.typed_load", sd.get("typed_load"), "ok")
    chk.eq(f"{label}.SystemData.typed", sd.get("typed"),
           {"SaveDataVersion": 1, "CultureName": ""})
    chk.eq(f"{label}.INI.present",
           pj.get("GameUserSettings.ini", {}).get("present"), False)


def check_empty(chk: Checker, case: dict) -> None:
    label = "empty"
    chk.eq(f"{label}.gen.rc", case["gen"]["rc"], 0)
    chk.eq(f"{label}.gen.legacy_files", case["gen"]["legacy_files"], {})
    mig = case["migrate"]
    chk.eq(f"{label}.migrate.rc", mig["rc"], 2)
    report = mig["report"]
    chk.check(f"{label}.report_present", isinstance(report, dict))
    if isinstance(report, dict):
        chk.eq(f"{label}.status", report.get("status"), "error")
        chk.eq(f"{label}.error_code",
               (report.get("error") or {}).get("code"), "NO_LEGACY_INPUTS")
        chk.eq(f"{label}.outputs", report.get("outputs"), {})
    chk.eq(f"{label}.no_output_files", case["output_files"], {})


def check_live_captures(chk: Checker, manifest_path: Path | None,
                        live_ini_path: Path | None,
                        case_v19: dict) -> dict:
    info: dict = {
        "manifest": display_path(manifest_path) if manifest_path else None,
        "manifest_available": bool(manifest_path and manifest_path.is_file()),
        "live_ini": display_path(live_ini_path) if live_ini_path else None,
        "live_ini_available": bool(live_ini_path and live_ini_path.is_file()),
    }
    if not info["manifest_available"]:
        return info
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    captures = manifest.get("captures", {})
    out_dir = Path(case_v19["_out_dir"])
    gd_data = (out_dir / "GameData.sav").read_bytes()
    sd_data = (out_dir / "SystemData.sav").read_bytes()
    gd_doc = codec.parse_gvas(gd_data, codec.ORIGINAL_TOLERANT_POLICY)
    sd_doc = codec.parse_gvas(sd_data, codec.ORIGINAL_TOLERANT_POLICY)

    def header_match(live_header: dict, doc) -> dict:
        h = doc.header
        ours = {
            "class_name": h.class_name.text,
            "file_version": h.file_version,
            "ue4_version": h.ue4_version,
            "ue5_version": h.ue5_version,
            "custom_version_count": len(h.custom_versions),
            "custom_version_format": h.custom_version_format,
            "engine": f"{h.engine_major}.{h.engine_minor}.{h.engine_patch} CL {h.engine_changelist}",
            "engine_branch": h.engine_branch.text,
        }
        live = {k: live_header.get(k) for k in ours}
        return {"live": live, "ours": ours, "match": live == ours}

    live_gd = captures.get("GameData_live_run1.sav", {})
    live_sd = captures.get("SystemData_live.sav", {})
    comp_gd = header_match(live_gd.get("header", {}), gd_doc)
    comp_sd = header_match(live_sd.get("header", {}), sd_doc)
    chk.eq("live.header.GameData", comp_gd["ours"], comp_gd["live"])
    chk.eq("live.header.SystemData", comp_sd["ours"], comp_sd["live"])

    # Overlapping GameData property name/type must match the live capture.
    ours_props = {p.name.text: p.type_tree.name.text for p in gd_doc.properties}
    overlap = {}
    for lp in live_gd.get("properties", []):
        name = lp["name"]
        if name in ours_props:
            overlap[name] = {"live": lp["type"], "ours": ours_props[name]}
            chk.eq(f"live.GameData_prop.{name}", ours_props[name], lp["type"])
    chk.check("live.GameData_prop_overlap_nonempty", len(overlap) >= 4)
    live_prop_names = [p["name"] for p in live_gd.get("properties", [])]
    schema = codec.SCHEMAS_BY_CLASS[gd_doc.header.class_name.text]
    unknown_live_props = [n for n in live_prop_names if n not in schema.field_map]
    omitted_live_props = [n for n in live_prop_names if n not in ours_props]
    chk.eq("live.GameData_live_props_known_schema", unknown_live_props, [])
    chk.eq("live.GameData_live_props_omitted_default", omitted_live_props,
           ["AlcoholMax"])
    chk.eq("live.GameData_SaveDataVersion", gd_doc.properties[0].name.text,
           "SaveDataVersion")

    ours_sd_sha = sha256_bytes(sd_data)
    live_sd_sha = live_sd.get("sha256")
    chk.eq("live.SystemData.sha256", ours_sd_sha, live_sd_sha)
    sys_bytes_size = live_sd.get("bytes")
    chk.eq("live.SystemData.size", len(sd_data), sys_bytes_size)

    info["comparison"] = {
        "GameData": {
            "header": comp_gd,
            "overlap_props": overlap,
            "live_property_names": live_prop_names,
            "live_properties_unknown_to_schema": unknown_live_props,
            "live_properties_omitted_as_bcs_default": omitted_live_props,
        },
        "SystemData": {
            "header": comp_sd,
            "ours_sha256": ours_sd_sha,
            "live_sha256": live_sd_sha,
            "byte_identical": ours_sd_sha == live_sd_sha,
            "live_size": sys_bytes_size,
            "ours_size": len(sd_data),
        },
        "live_ini_manifest": manifest.get("ini"),
    }

    if info["live_ini_available"]:
        raw_live = live_ini_path.read_bytes()
        try:
            text = raw_live.decode("utf-8")
            lf_sha = sha256_bytes(text.encode("utf-8"))
        except UnicodeDecodeError:
            lf_sha = None
        def ini_key_pairs(doc: codec.IniDocument) -> list[tuple[str | None, str]]:
            pairs: list[tuple[str | None, str]] = []
            current: str | None = None
            for line in doc.lines:
                if line.kind == "section":
                    current = line.section
                elif line.kind == "key":
                    pairs.append((current, line.key))
            return pairs

        try:
            live_doc = codec.IniDocument.parse(raw_live)
            live_keys = ini_key_pairs(live_doc)
        except codec.CodecError as exc:
            live_keys = None
            info["comparison"]["live_ini_parse_error"] = str(exc)
        gen_doc = codec.IniDocument.parse((out_dir / "GameUserSettings.ini").read_bytes())
        gen_keys = ini_key_pairs(gen_doc)
        comp = {
            "provided_live_ini_sha256": sha256_bytes(raw_live),
            "provided_live_ini_lf_sha256": lf_sha,
            "provided_live_ini_bytes": len(raw_live),
            "live_manifest_crlf_sha256": manifest.get("ini", {}).get("crlf_sha256"),
            "live_manifest_lf_sha256": manifest.get("ini", {}).get("committed_blob_sha256_lf"),
        }
        if live_keys is not None:
            missing_occ = [f"[{s}].{k}" for s, k in live_keys if (s, k) not in gen_keys]
            missing_unique = []
            for item in missing_occ:
                if item not in missing_unique:
                    missing_unique.append(item)
            extra = [f"[{s}].{k}" for s, k in gen_keys if (s, k) not in live_keys]
            comp.update({
                "live_key_count": len(live_keys),
                "gen_key_count": len(gen_keys),
                "missing_occurrences": len(missing_occ),
                "missing_unique_count": len(missing_unique),
                "missing_unique_keys": missing_unique,
                "generated_keys_not_in_live": extra,
                "generated_keys_subset_of_live": not extra,
            })
            chk.eq("live.INI.live_key_count", len(live_keys), 72)
            chk.eq("live.INI.missing_occurrences", len(missing_occ), 42)
            chk.eq("live.INI.missing_unique_count", len(missing_unique), 35)
            chk.eq("live.INI.generated_keys_not_in_live", extra, [])
        info["comparison"]["INI"] = comp
    return info


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path,
                        default=REPO_ROOT.parent / "work" / "fix10" / "crosscheck")
    parser.add_argument("--probe", type=Path, default=None,
                        help="existing compiled crosscheck probe executable")
    parser.add_argument("--lib-dir", type=Path, default=None,
                        help="directory containing libdg_save.a (for compiling)")
    parser.add_argument("--evidence-out", type=Path, default=EVIDENCE_DEFAULT)
    parser.add_argument("--live-capture", type=Path, default=None)
    parser.add_argument("--live-ini", type=Path, default=None)
    args = parser.parse_args(argv)

    work_dir: Path = args.work_dir
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    runs_dir = work_dir / "runs"

    chk = Checker()
    info: dict = {
        "schema": SCHEMA,
        "tool": "tools/rev/fix10_agent35_migrator_crosscheck.py",
        "migrator": "tools/save/dgrs_to_bcs_migrate.py",
        "probe_source": "tools/rev/fix10_agent35_migrator_crosscheck.cpp",
    }

    git_proc = run_cmd(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT)
    info["repo_head"] = git_proc["stdout"].strip() if git_proc["rc"] == 0 else None

    # --- probe executable -------------------------------------------------
    compile_info: dict = {"compiled": False, "command": None,
                          "compiler_version": None, "lib_dir": None}
    if args.probe is not None:
        probe_exe = args.probe
        chk.check("probe.exists", probe_exe.is_file(), str(probe_exe))
    else:
        compiler = find_compiler()
        lib_dir = find_lib_dir(str(args.lib_dir) if args.lib_dir else None)
        chk.check("probe.compiler_found", compiler is not None)
        chk.check("probe.libdg_save_found", lib_dir is not None,
                  str(args.lib_dir) if args.lib_dir else "default search paths")
        if compiler is None or lib_dir is None:
            info["checks"] = chk.checks
            info["failures"] = chk.failures
            _write_evidence(args.evidence_out, info, chk)
            return 1
        probe_exe = work_dir / "bin" / "fix10_agent35_migrator_crosscheck.exe"
        probe_exe.parent.mkdir(parents=True, exist_ok=True)
        compile_cmd = [
            compiler, "-std=c++17", "-O1",
            "-I", str(REPO_ROOT / "src" / "save" / "include"),
            str(PROBE_SRC),
            "-L", str(lib_dir), "-ldg_save",
            "-o", str(probe_exe),
        ]
        ver_proc = run_cmd([compiler, "--version"])
        comp_proc = run_cmd(compile_cmd)
        chk.eq("probe.compile_rc", comp_proc["rc"], 0)
        if comp_proc["rc"] != 0:
            info["probe_compile_stderr"] = comp_proc["stderr"].strip()
        compile_info = {
            "compiled": True,
            "command": [str(c) for c in compile_cmd],
            "compiler_version": ver_proc["stdout"].splitlines()[0]
            if ver_proc["stdout"] else None,
            "lib_dir": display_path(lib_dir),
            "libdg_save_sha256": sha256_bytes((lib_dir / "libdg_save.a").read_bytes()),
            "probe_sha256": sha256_bytes(probe_exe.read_bytes())
            if probe_exe.is_file() else None,
        }
    if probe_exe.is_file():
        compile_info.setdefault("probe_sha256", sha256_bytes(probe_exe.read_bytes()))
        compile_info["probe"] = display_path(probe_exe)
        compile_info["probe_source_sha256"] = sha256_bytes(PROBE_SRC.read_bytes())
    info["probe"] = compile_info
    if not probe_exe.is_file():
        info["checks"] = chk.checks
        info["failures"] = chk.failures
        _write_evidence(args.evidence_out, info, chk)
        return 1

    # --- generate + migrate + verify cases --------------------------------
    cases: dict[str, dict] = {}
    cases["v2_v19"] = run_case(
        label="v2_v19", variant="v2", probe_exe=probe_exe, runs_dir=runs_dir,
        migrate_args=[], compat_v3=False)
    cases["v2_v3"] = run_case(
        label="v2_v3", variant="v2", probe_exe=probe_exe, runs_dir=runs_dir,
        migrate_args=["--game-data-version", "3"], compat_v3=True)
    cases["v2_merged_v19"] = run_case(
        label="v2_merged_v19", variant="v2", probe_exe=probe_exe, runs_dir=runs_dir,
        migrate_args=["--challenge-mode", "merged"], compat_v3=False)
    cases["v2_merged_v3"] = run_case(
        label="v2_merged_v3", variant="v2", probe_exe=probe_exe, runs_dir=runs_dir,
        migrate_args=["--game-data-version", "3", "--challenge-mode", "merged"],
        compat_v3=True)
    cases["v1_default"] = run_case(
        label="v1_default", variant="v1", probe_exe=probe_exe, runs_dir=runs_dir,
        migrate_args=[], compat_v3=False)
    cases["empty"] = run_case(
        label="empty", variant="empty", probe_exe=probe_exe, runs_dir=runs_dir,
        migrate_args=[], compat_v3=False, expect_success=False)

    check_v2_v19(chk, cases["v2_v19"])
    check_v2_v3(chk, cases["v2_v19"], cases["v2_v3"])
    check_merged(chk, cases["v2_merged_v19"], cases["v2_merged_v3"])
    check_v1_default(chk, cases["v1_default"])
    check_empty(chk, cases["empty"])

    # --- live original capture comparison ---------------------------------
    live_manifest = args.live_capture
    if live_manifest is None:
        cand = REPO_ROOT.parent / "work" / "fix10" / "live_original_captures.json"
        live_manifest = cand if cand.is_file() else None
    live_ini = args.live_ini
    if live_ini is None:
        for cand in (
            REPO_ROOT / "reports" / "evidence" / "par06" / "agent39" /
            "GameUserSettings.original_live_270902ab.ini",
            REPO_ROOT.parent / "work" / "fix10" / "original_live.ini",
        ):
            if cand.is_file():
                live_ini = cand
                break
    info["live_capture"] = check_live_captures(chk, live_manifest, live_ini,
                                               cases["v2_v19"])

    info["checks"] = chk.checks
    info["failures"] = chk.failures
    info["summary"] = chk.summary()
    info["runs"] = {label: strip_internal(case, work_dir)
                    for label, case in cases.items()}
    _write_evidence(args.evidence_out, info, chk)
    print(json.dumps(_json_safe({
        "ok": chk.ok,
        "summary": chk.summary(),
        "evidence": str(args.evidence_out),
        "failures": chk.failures[:10],
    }), indent=2))
    return 0 if chk.ok else 1


def _write_evidence(path: Path, info: dict, chk: Checker) -> None:
    info.setdefault("schema", SCHEMA)
    info.setdefault("tool", "tools/rev/fix10_agent35_migrator_crosscheck.py")
    info["checks"] = chk.checks
    info["failures"] = chk.failures
    info["summary"] = chk.summary()
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(_json_safe(_sanitize_paths(info)), indent=2,
                      sort_keys=True, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


_PATH_PLACEHOLDERS = (
    (str(REPO_ROOT.parent), "<workspace>"),
    (str(REPO_ROOT), "<repo>"),
)


def _sanitize_text(text: str) -> str:
    for prefix, placeholder in _PATH_PLACEHOLDERS:
        text = text.replace(prefix, placeholder)
        text = text.replace(prefix.replace("\\", "/"), placeholder)
    return text


def _sanitize_paths(obj: object) -> object:
    if isinstance(obj, str):
        return _sanitize_text(obj)
    if isinstance(obj, dict):
        return {_sanitize_text(str(k)): _sanitize_paths(v)
                for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_paths(v) for v in obj]
    return obj


def _json_safe(obj: object) -> object:
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (set, frozenset)):
        return sorted(_json_safe(v) for v in obj)
    if isinstance(obj, Path):
        return display_path(obj)
    return obj


if __name__ == "__main__":
    sys.exit(main())
