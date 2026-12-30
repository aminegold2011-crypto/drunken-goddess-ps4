#!/usr/bin/env python3
"""Deterministic host smoke for task p27 (PS4 input, save and persistence).

Covers the p27 deliverables end to end on a host build without original game
files or a PS4 console:

  * input: validates the committed DS4 mapping artifact
    (analysis/input/ps4_mapping.json) structurally, optionally regenerates it
    byte-exactly with ``tools/input/ps4_mapping.py --check`` when the original
    Steam Input VDF cache is present, and runs the real host CTest suites for
    the scePad/PS4 input pipeline and the replay-on-console adapter;
  * save: runs the real DGRS save/persistence suites (round-trip, backup
    rotation, corrupt quarantine, newer-schema refusal) and the PS4 path tests
    compiled with DG_PLATFORM_PS4=1 (``/data/DrunkenGoddessReflux`` layout);
  * window: runs the PS4 Window backend fallback tests compiled with
    DG_PLATFORM_PS4=1 / DG_PLATFORM_PS4_SDK=0;
  * optional PS4 cross-build evidence: when the PS4 ELF and libdg_platform.a
    exist, records their SHA-256 and verifies import/marker strings (libkernel
    file I/O, scePad, sceVideoOut/UserService window backend).

The JSON document written by ``--out`` is the committed smoke artifact
(``analysis/ps4/p27_input_save_smoke.json``).  Console-only checks are listed
under ``console_pending`` and are never reported as passing here.

Usage:
  python tools/ps4/p27_input_save_smoke.py --build-dir build/host \
      --out analysis/ps4/p27_input_save_smoke.json

Exit status: 0 when every executed check passes, 1 on any failure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent

SCHEMA = "dg-p27-input-save-smoke-v1"

# (ctest name, group, what the suite proves)
HOST_SUITES: Tuple[Tuple[str, str, str], ...] = (
    (
        "dg_input_tests",
        "input",
        "DS4 -> d07 mapping and scePad/UserService integration against fake SCE",
    ),
    (
        "dg_replay_runtime_input_tests",
        "input",
        "ReplayRuntimeInput validated replay playback through InputManager",
    ),
    (
        "dg_ps4_app_tests",
        "runtime",
        "PS4 runtime lifecycle facade and rollback",
    ),
    (
        "dg_ps4_paths_tests",
        "save",
        "PS4 path roots compiled with DG_PLATFORM_PS4=1 (no /save/save level)",
    ),
    (
        "dg_save_tests",
        "save",
        "DGRS save codec/store round-trip, corruption recovery, newer refusal",
    ),
    (
        "dg_save_tests_ps4sim",
        "save",
        "Same save suite compiled for the PS4 path-selection branch",
    ),
    (
        "dg_persistence_tests",
        "save",
        "PersistenceService typed saves, quarantine, newer-schema preservation",
    ),
    (
        "dg_ps4_window_fallback_tests",
        "window",
        "PS4 Window fallback state machine and native handle contract",
    ),
)

EXPECTED_ACTIONS: Dict[str, Dict[str, str]] = {
    "GameControls": {
        "Camera": "CameraStick",
        "Up": "Up",
        "Down": "Down",
        "Left": "Left",
        "Right": "Right",
        "Interact": "Confirm",
        "Back": "Cancel",
        "Menu": "Menu",
        "TabLeft": "TabLeft",
        "TabRight": "TabRight",
    },
    "SearchControls": {
        "Move": "MoveStick",
        "Search_Camera": "CameraStick",
        "Search_Up": "Up",
        "Search_Down": "Down",
        "Search_Left": "Left",
        "Search_Right": "Right",
        "Search_Interact": "Confirm",
        "Search_Back": "Cancel",
        "Search_Menu": "Menu",
        "Search_TabLeft": "TabLeft",
        "Search_TabRight": "TabRight",
    },
}

# OpenOrbis v0.5.4 button masks (include/orbis/_types/pad.h) and the neutral
# d07 mapping they land on (src/input/ps4_pad_hook.hpp).
EXPECTED_BUTTON_CONTROLS: Dict[str, Tuple[str, str, str]] = {
    "button_a": ("ORBIS_PAD_BUTTON_CROSS", "0x00004000", "PadButton::ButtonA"),
    "button_b": ("ORBIS_PAD_BUTTON_CIRCLE", "0x00002000", "PadButton::ButtonB"),
    "dpad_north": ("ORBIS_PAD_BUTTON_UP", "0x00000010", "PadButton::DpadNorth"),
    "dpad_south": ("ORBIS_PAD_BUTTON_DOWN", "0x00000040", "PadButton::DpadSouth"),
    "dpad_east": ("ORBIS_PAD_BUTTON_RIGHT", "0x00000020", "PadButton::DpadEast"),
    "dpad_west": ("ORBIS_PAD_BUTTON_LEFT", "0x00000080", "PadButton::DpadWest"),
    "left_bumper": ("ORBIS_PAD_BUTTON_L1", "0x00000400", "PadButton::LeftBumper"),
    "right_bumper": ("ORBIS_PAD_BUTTON_R1", "0x00000800", "PadButton::RightBumper"),
    "button_escape": (
        "ORBIS_PAD_BUTTON_OPTIONS",
        "0x00000008",
        "PadButton::ButtonEscape",
    ),
}

PLATFORM_ARCHIVE_MARKERS = (
    "createNativeWindowBackend",
    "dg-window-flips",
    "sceVideoOutOpen",
    "sceVideoOutGetResolutionStatus",
    "sceVideoOutAddFlipEvent",
    "sceVideoOutClose",
    "sceUserServiceGetForegroundUser",
    "sceUserServiceGetEvent",
    "sceKernelCreateEqueue",
    "sceKernelDeleteEqueue",
)

ELF_NEEDED_LIBRARIES = (
    "libkernel.so",
    "libScePad.so",
    "libSceAudioOut.so",
    "libSceUserService.so",
    "libSceVideoOut.so",
    "libSceGnmDriver.so",
)

ELF_IMPORT_MARKERS = (
    # plain scePad DS4 path
    "scePadInit",
    "scePadOpen",
    "scePadReadState",
    "scePadRead",
    "scePadGetControllerInformation",
    "scePadClose",
    "sceUserServiceInitialize",
    "sceUserServiceGetInitialUser",
    "sceUserServiceGetForegroundUser",
    "sceUserServiceTerminate",
    # save_io.cpp Orbis libkernel branch
    "sceKernelOpen",
    "sceKernelFstat",
    "sceKernelPread",
    "sceKernelWrite",
    "sceKernelFsync",
    "sceKernelClose",
    "sceKernelRename",
    "sceKernelUnlink",
    "sceKernelStat",
    "sceKernelMkdir",
)

CONSOLE_PENDING: Tuple[Dict[str, str], ...] = (
    {
        "id": "P27-CON-01",
        "area": "input",
        "check": "Press every DS4 control on hardware and confirm luac/action mapping, "
        "deadzones and hold/repeat match analysis/input/ps4_mapping.json",
    },
    {
        "id": "P27-CON-02",
        "area": "input",
        "check": "Run the ELF with --replay <file.dgrp> on console and confirm replay "
        "frames end the run (exitRequested) and a mismatched replay aborts startup",
    },
    {
        "id": "P27-CON-03",
        "area": "save",
        "check": "Confirm /data/DrunkenGoddessReflux is writable on a GoldHEN console "
        "and save/load/corrupt-recovery/newer-refusal behave through libkernel",
    },
    {
        "id": "P27-CON-04",
        "area": "save",
        "check": "Confirm --save-root override and legacy /data/drunken-goddess-reflux "
        "migration lookup on console mounts",
    },
    {
        "id": "P27-CON-05",
        "area": "window",
        "check": "Construct a SDK-backed Window on console: sceVideoOutOpen, "
        "GetResolutionStatus, equeue flip event, UserService login/logout events",
    },
    {
        "id": "P27-CON-06",
        "area": "window",
        "check": "PS-button/system-UI quit and suspend: OpenOrbis v0.5.4 SystemService.h "
        "only exposes void placeholders; needs a real system-service API or "
        "termination hook on console",
    },
    {
        "id": "P27-CON-07",
        "area": "recovery",
        "check": "Re-run p11 (native-exe input mapping), p12/p73 (UE GVAS/MySaveModule "
        "format) and p65 PS4 smoke once those branches land; current envelope is "
        "clean-room DGRS and mapping is VDF-derived",
    },
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_command(
    cmd: Sequence[str],
    cwd: Path,
    *,
    env: Optional[Dict[str, str]] = None,
    timeout: int = 600,
) -> Tuple[int, str]:
    full_env = os.environ.copy()
    full_env.setdefault("PYTHONIOENCODING", "utf-8")
    if env:
        full_env.update(env)
    try:
        proc = subprocess.run(
            [str(part) for part in cmd],
            cwd=str(cwd),
            env=full_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout or ""
    except FileNotFoundError as exc:
        return 127, f"command not found: {cmd[0]} ({exc})\n"


def parse_test_summary(output: str) -> Dict[str, Any]:
    """Extract the first recognizable suite summary line and its counts."""
    result: Dict[str, Any] = {"summary": "", "counts": {}}
    patterns: Tuple[Tuple[re.Pattern[str], str], ...] = (
        (
            re.compile(
                r"Tests:\s*(\d+),\s*Checks:\s*(\d+),\s*Failed tests:\s*(\d+),"
                r"\s*Failed checks:\s*(\d+)"
            ),
            "save_store",
        ),
        (
            re.compile(
                r"tests=(\d+)\s+failed=(\d+)\s+checks=(\d+)\s+assertion_failures=(\d+)"
            ),
            "input",
        ),
        (
            re.compile(r"Summary:\s*(\d+)/(\d+)\s+tests passed,\s*(\d+)\s+failed checks"),
            "persistence",
        ),
        (
            re.compile(r"checks=(\d+)\s+failures=(\d+)"),
            "checks_failures",
        ),
    )
    for line in output.splitlines():
        stripped = line.strip()
        for regex, kind in patterns:
            match = regex.search(stripped)
            if not match:
                continue
            result["summary"] = stripped
            if kind == "save_store":
                tests, checks, failed_tests, failed_checks = match.groups()
                result["counts"] = {
                    "tests": int(tests),
                    "checks": int(checks),
                    "failed_tests": int(failed_tests),
                    "failed_checks": int(failed_checks),
                }
            elif kind == "input":
                tests, failed, checks, assertion_failures = match.groups()
                result["counts"] = {
                    "tests": int(tests),
                    "checks": int(checks),
                    "failed_tests": int(failed),
                    "failed_checks": int(assertion_failures),
                }
            elif kind == "persistence":
                passed, total, failed_checks = match.groups()
                result["counts"] = {
                    "tests_passed": int(passed),
                    "tests": int(total),
                    "failed_tests": int(total) - int(passed),
                    "failed_checks": int(failed_checks),
                }
            else:
                checks, failures = match.groups()
                result["counts"] = {
                    "checks": int(checks),
                    "failed_checks": int(failures),
                }
            return result
    return result


def run_host_suites(build_dir: Path, repo_root: Path) -> Dict[str, Any]:
    suites: List[Dict[str, Any]] = []
    all_ok = True
    for name, group, description in HOST_SUITES:
        ctest = ["ctest", "--test-dir", str(build_dir), "-R", f"^{re.escape(name)}$", "-V"]
        rc, output = run_command(ctest, repo_root)
        passed = rc == 0 and re.search(rf"\b{re.escape(name)}\b.*Passed", output) is not None
        parsed = parse_test_summary(output)
        entry: Dict[str, Any] = {
            "name": name,
            "group": group,
            "description": description,
            "status": "PASS" if passed else "FAIL",
            "ctest_exit": rc,
            "summary": parsed["summary"],
            "counts": parsed["counts"],
        }
        if not passed:
            all_ok = False
            tail = "\n".join(output.splitlines()[-25:])
            entry["output_tail"] = tail
        suites.append(entry)
    return {"status": "PASS" if all_ok else "FAIL", "suites": suites}


def check_mapping_structure(mapping: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], bool]:
    checks: List[Dict[str, Any]] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(condition), "detail": detail})

    check("schema", mapping.get("schema") == "dg-ps4-input-mapping-v1",
          str(mapping.get("schema")))

    sets = mapping.get("action_sets", [])
    actual_sets = {entry.get("name"): entry for entry in sets if isinstance(entry, dict)}
    check("action_set_names", set(actual_sets) == set(EXPECTED_ACTIONS),
          ",".join(sorted(actual_sets)))
    for set_name, expected_actions in EXPECTED_ACTIONS.items():
        entry = actual_sets.get(set_name, {})
        actual_actions = {
            action.get("name"): action.get("logical_action")
            for action in entry.get("actions", [])
            if isinstance(action, dict)
        }
        check(f"{set_name}.action_count", len(actual_actions) == len(expected_actions),
              f"{len(actual_actions)} actions")
        check(f"{set_name}.logical_actions", actual_actions == expected_actions,
              "mismatch: " + ",".join(
                  f"{key}:{actual_actions.get(key)}!={value}"
                  for key, value in expected_actions.items()
                  if actual_actions.get(key) != value
              ))

    coverage = mapping.get("coverage", {})
    check("coverage.action_sets", coverage.get("action_set_count") == 2,
          str(coverage.get("action_set_count")))
    check("coverage.actions_total", coverage.get("vdf_actions_total") == 21,
          str(coverage.get("vdf_actions_total")))
    check("coverage.actions_uncovered", coverage.get("vdf_actions_uncovered") == [],
          str(coverage.get("vdf_actions_uncovered")))
    check("coverage.bindings_total", coverage.get("vdf_bindings_total") == 25,
          str(coverage.get("vdf_bindings_total")))
    check("coverage.bindings_mapped", coverage.get("vdf_bindings_mapped_to_ds4") == 25,
          str(coverage.get("vdf_bindings_mapped_to_ds4")))
    check("coverage.bindings_unmapped",
          coverage.get("vdf_bindings_without_ds4_mapping") == [],
          str(coverage.get("vdf_bindings_without_ds4_mapping")))

    mapped = mapping.get("ds4_controls", {}).get("mapped_controls", [])
    by_source = {
        entry.get("vdf_source"): entry for entry in mapped if isinstance(entry, dict)
    }
    check("ds4_controls.count", len(by_source) == 11, f"{len(by_source)} controls")
    for source, (constant, mask, pad_button) in EXPECTED_BUTTON_CONTROLS.items():
        entry = by_source.get(source, {})
        actual = (
            entry.get("openorbis_constant"),
            entry.get("openorbis_mask_hex"),
            entry.get("neutral_pad_button"),
        )
        check(f"control.{source}", actual == (constant, mask, pad_button),
              f"actual={actual}")

    for stick in ("left_stick", "right_stick"):
        entry = by_source.get(stick, {})
        check(f"control.{stick}", entry.get("kind") == "stick" and
              bool(entry.get("used_by")), str(entry.get("kind")))

    sticks = mapping.get("input_processing", {}).get("sticks", {})
    check("deadzone.inner", sticks.get("inner_deadzone") == 0.2,
          str(sticks.get("inner_deadzone")))
    check("deadzone.outer", sticks.get("outer_deadzone") == 0.95,
          str(sticks.get("outer_deadzone")))
    defaults = mapping.get("hold_repeat", {}).get("defaults", {})
    check("repeat.delay", defaults.get("repeat_delay_frames") == 12,
          str(defaults.get("repeat_delay_frames")))
    check("repeat.interval", defaults.get("repeat_interval_frames") == 4,
          str(defaults.get("repeat_interval_frames")))

    passed = all(item["ok"] for item in checks)
    return checks, passed


def find_original_cache(explicit: Optional[str]) -> Optional[Path]:
    candidates: List[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get("DG_ORIGINAL_CACHE")
    if env:
        candidates.append(Path(env))
    candidates.extend(
        [
            Path(r"C:\dgps4-cache\original"),
            REPO_ROOT.parent / "dgps4-cache" / "original",
        ]
    )
    for candidate in candidates:
        vdf = (candidate / "PUKEY_GODDESS_SHOT_TRICK" / "Config" / "SteamInput"
               / "game_actions_4150720.vdf")
        if vdf.is_file():
            return candidate
    return None


def run_mapping_smoke(repo_root: Path, cache_arg: Optional[str]) -> Dict[str, Any]:
    artifact = repo_root / "analysis" / "input" / "ps4_mapping.json"
    result: Dict[str, Any] = {
        "artifact": "analysis/input/ps4_mapping.json",
        "sha256": sha256_file(artifact) if artifact.is_file() else "",
    }
    mapping: Dict[str, Any] = {}
    parse_error = ""
    if artifact.is_file():
        try:
            mapping = json.loads(artifact.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            parse_error = str(exc)
    else:
        parse_error = "artifact missing"

    if parse_error:
        result["status"] = "FAIL"
        result["checks"] = []
        result["detail"] = parse_error
        result["cache_regeneration"] = {"status": "SKIP", "detail": parse_error}
        return result

    checks, passed = check_mapping_structure(mapping)
    result["checks"] = checks
    result["status"] = "PASS" if passed else "FAIL"

    cache = find_original_cache(cache_arg)
    if cache is None:
        result["cache_regeneration"] = {
            "status": "SKIP",
            "detail": "original SteamInput VDF cache not present; structural checks only",
        }
    else:
        script = repo_root / "tools" / "input" / "ps4_mapping.py"
        rc, output = run_command(
            [sys.executable, str(script), "--check", "--cache", str(cache)],
            repo_root,
            env={"PYTHONIOENCODING": "utf-8"},
        )
        regen: Dict[str, Any] = {
            "status": "PASS" if rc == 0 else "FAIL",
            "command": "python tools/input/ps4_mapping.py --check --cache <original-cache>",
            "exit": rc,
            "detail": "\n".join(output.splitlines()[-5:]),
        }
        if rc != 0:
            passed = False
            result["status"] = "FAIL"
            regen["output_tail"] = "\n".join(output.splitlines()[-25:])
        result["cache_regeneration"] = regen
    return result


def file_markers(path: Path, markers: Sequence[str]) -> Dict[str, bool]:
    data = path.read_bytes()
    return {marker: marker.encode("ascii") in data for marker in markers}


def find_ps4_artifact(repo_root: Path, relative: Path) -> Optional[Path]:
    """Locate a PS4 cross-build artifact in repo/build/ps4 or sibling build/ps4."""
    for base in (repo_root / "build" / "ps4", repo_root.parent / "build" / "ps4"):
        candidate = base / relative
        if candidate.is_file():
            return candidate
    return None


def collect_ps4_evidence(
    ps4_elf: Optional[Path], platform_archive: Optional[Path]
) -> Dict[str, Any]:
    evidence: Dict[str, Any] = {
        "status": "SKIP",
        "detail": "PS4 cross-build artifacts not present",
    }
    if ps4_elf is not None and ps4_elf.is_file():
        needed = file_markers(ps4_elf, ELF_NEEDED_LIBRARIES)
        imports = file_markers(ps4_elf, ELF_IMPORT_MARKERS)
        ok = all(needed.values()) and all(imports.values())
        evidence = {
            "status": "PASS" if ok else "FAIL",
            "elf": ps4_elf.name,
            "bytes": ps4_elf.stat().st_size,
            "sha256": sha256_file(ps4_elf),
            "needed_libraries": needed,
            "import_markers": imports,
            "window_backend_linked_in_elf": (
                "createNativeWindowBackend".encode("ascii") in ps4_elf.read_bytes()
            ),
        }
    if platform_archive is not None and platform_archive.is_file():
        markers = file_markers(platform_archive, PLATFORM_ARCHIVE_MARKERS)
        archive_ok = all(markers.values())
        evidence["platform_archive"] = {
            "status": "PASS" if archive_ok else "FAIL",
            "bytes": platform_archive.stat().st_size,
            "sha256": sha256_file(platform_archive),
            "window_backend_markers": markers,
        }
        if evidence["status"] == "SKIP":
            evidence["status"] = "PASS" if archive_ok else "FAIL"
        elif not archive_ok:
            evidence["status"] = "FAIL"
    return evidence


def build_report(args: argparse.Namespace) -> Dict[str, Any]:
    repo_root = Path(args.repo_root).resolve()
    build_dir = Path(args.build_dir).resolve()
    mapping = run_mapping_smoke(repo_root, args.cache)
    host = run_host_suites(build_dir, repo_root)

    if args.ps4_elf:
        ps4_elf: Optional[Path] = Path(args.ps4_elf).resolve()
    else:
        ps4_elf = find_ps4_artifact(
            repo_root, Path("bin") / "drunken_goddess"
        )
    if args.platform_archive:
        platform_archive: Optional[Path] = Path(args.platform_archive).resolve()
    else:
        platform_archive = find_ps4_artifact(
            repo_root, Path("lib") / "libdg_platform.a"
        )
    ps4 = collect_ps4_evidence(
        ps4_elf if ps4_elf.is_file() else None,
        platform_archive if platform_archive.is_file() else None,
    )

    overall = "PASS"
    if mapping["status"] != "PASS" or host["status"] != "PASS" or ps4["status"] == "FAIL":
        overall = "FAIL"

    return {
        "schema": SCHEMA,
        "task": "p27",
        "status": overall,
        "host": {
            "platform": platform.system(),
            "python": platform.python_version(),
            "build_dir": os.path.relpath(build_dir, repo_root).replace(os.sep, "/")
            if build_dir.is_relative_to(repo_root)
            else str(build_dir),
            "suites": host["suites"],
            "status": host["status"],
        },
        "input_mapping": mapping,
        "save_paths": {
            "ps4_root": "/data/DrunkenGoddessReflux",
            "ps4_legacy_root": "/data/drunken-goddess-reflux",
            "layout": [
                "<root>/save/profile.sav",
                "<root>/save/challenge.sav",
                "<root>/save/system.sav",
                "<root>/save/slots/slot_<0..15>.sav",
                "<root>/config/settings.sav",
                "<root>/config/achievements.sav",
                "<root>/config/benchmark_in_progress.txt",
            ],
            "cli_override": "--save-root PATH",
            "covered_by": [
                "dg_ps4_paths_tests",
                "dg_save_tests_ps4sim",
                "dg_persistence_tests",
            ],
        },
        "ps4_cross_build": ps4,
        "console_pending": [dict(item) for item in CONSOLE_PENDING],
    }


def print_summary(report: Dict[str, Any]) -> None:
    print(f"p27 input/save smoke: {report['status']}")
    mapping = report["input_mapping"]
    bad_checks = [entry["name"] for entry in mapping.get("checks", []) if not entry["ok"]]
    print(
        f"  input mapping: {mapping['status']} "
        f"({len(mapping.get('checks', []))} structural checks, "
        f"{len(bad_checks)} failed), cache_regeneration="
        f"{mapping.get('cache_regeneration', {}).get('status')}"
    )
    for suite in report["host"]["suites"]:
        summary = suite.get("summary") or "(no summary line)"
        print(f"  {suite['name']}: {suite['status']} — {summary}")
    ps4 = report["ps4_cross_build"]
    print(f"  ps4 cross-build evidence: {ps4['status']}")
    print(f"  console-pending checks: {len(report['console_pending'])}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=str(REPO_ROOT))
    parser.add_argument("--build-dir", default=str(REPO_ROOT / "build" / "host"))
    parser.add_argument("--cache", default=None,
                        help="original game cache containing SteamInput VDFs")
    parser.add_argument("--ps4-elf", default=None)
    parser.add_argument("--platform-archive", default=None)
    parser.add_argument("--out", default=None,
                        help="write the JSON smoke artifact to this path")
    args = parser.parse_args(argv)

    report = build_report(args)
    print_summary(report)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"wrote {out_path}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
