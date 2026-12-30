#!/usr/bin/env python3
"""Build and run the d07 input library tests deterministically.

Steps:
  1. `tools/input/test_extract_manifest.py` via unittest.
  2. If the original cache is present, verify committed manifest outputs are
     current with `extract_steaminput_manifest.py --check` (skips otherwise).
     If both original and extracted caches are present, also verify
     `analysis/input/input_map.json` with `extract_input_map.py --check`.
  3. Compile `src/input/*.cpp` + `tests/input/*.cpp` with strict warnings and
     run the C++ test binary.

Usage:
  python tools/input/run_tests.py [--compiler g++] [--cache PATH] [--extracted PATH]
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
SRC_DIR = REPO_ROOT / "src" / "input"
TEST_DIR = REPO_ROOT / "tests" / "input"

CPP_SOURCES = [
    "actions.cpp",
    "deadzone.cpp",
    "input_manager.cpp",
    "mappings.cpp",
    # ps4_input.cpp, ps4_user_service_sce.cpp and ps4_runtime_input_sce.cpp
    # include <orbis/Pad.h> / <orbis/UserService.h>; host runs resolve them
    # against tests/input/fake_orbis and link fake_sce_pad.cpp /
    # fake_sce_user_service.cpp.
    "ps4_input.cpp",
    "ps4_input_core.cpp",
    "ps4_input_integration.cpp",
    "ps4_pad_hook.cpp",
    "ps4_runtime_input_sce.cpp",
    "ps4_user_service.cpp",
    "ps4_user_service_sce.cpp",
    "raw_input.cpp",
    "scripted_backend.cpp",
    "uinav_repeat.cpp",
]
TEST_SOURCES = [
    "fake_sce_pad.cpp",
    "fake_sce_user_service.cpp",
    "test_deadzone.cpp",
    "test_gamepad.cpp",
    "test_keyboard.cpp",
    "test_main.cpp",
    "test_manifest.cpp",
    "test_ps4_hook.cpp",
    "test_ps4_input.cpp",
    "test_ps4_integration.cpp",
    "test_scripted.cpp",
    "test_uinav_repeat.cpp",
]


def run(cmd: list[str], cwd: Path | None = None) -> int:
    print("+", " ".join(str(c) for c in cmd), flush=True)
    proc = subprocess.run([str(c) for c in cmd], cwd=str(cwd or REPO_ROOT))
    return proc.returncode


def find_cache(arg: str | None) -> Path | None:
    candidates: list[Path] = []
    if arg:
        candidates.append(Path(arg))
    env = os.environ.get("DG_ORIGINAL_CACHE")
    if env:
        candidates.append(Path(env))
    candidates.extend(
        [
            Path(r"C:\dgps4-cache\original"),
            REPO_ROOT.parent / "dgps4-cache" / "original",
        ]
    )
    for root in candidates:
        for sub in (
            root / "PUKEY_GODDESS_SHOT_TRICK" / "Config" / "SteamInput",
            root / "Config" / "SteamInput",
            root,
        ):
            if (sub / "game_actions_4150720.vdf").is_file():
                return sub
    return None


def find_extracted(arg: str | None) -> Path | None:
    candidates: list[Path] = []
    if arg:
        candidates.append(Path(arg))
    env = os.environ.get("DG_EXTRACTED_CACHE")
    if env:
        candidates.append(Path(env))
    candidates.extend(
        [
            Path(r"C:\dgps4-cache\extracted\ue5"),
            REPO_ROOT.parent / "dgps4-cache" / "extracted" / "ue5",
        ]
    )
    for root in candidates:
        if (root / "loose" / "pak").is_dir() and (root / "legacy").is_dir():
            return root
    return None


def find_compiler(preferred: str | None) -> str | None:
    names = [preferred] if preferred else ["g++", "clang++", "c++"]
    for name in names:
        if not name:
            continue
        found = shutil.which(name)
        if found:
            return found
    return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--compiler", default=None, help="C++ compiler executable (default: auto g++/clang++/c++)")
    parser.add_argument("--cache", default=None, help="original cache root (default: env DG_ORIGINAL_CACHE or C:\\dgps4-cache\\original)")
    parser.add_argument("--extracted", default=None, help="extracted UE5 cache root with loose/pak and legacy (default: env DG_EXTRACTED_CACHE or C:\\dgps4-cache\\extracted\\ue5)")
    parser.add_argument("--skip-python", action="store_true", help="skip Python manifest tests/check")
    args = parser.parse_args(argv)

    failures = 0

    if not args.skip_python:
        print("== Python manifest extractor tests ==")
        rc = run([sys.executable, "-m", "unittest", "discover", "-s", "tools/input", "-p", "test_*.py", "-v"])
        if rc != 0:
            failures += 1

        cache = find_cache(args.cache)
        if cache is not None:
            print("== Manifest cache check ==")
            rc = run(
                [
                    sys.executable,
                    "tools/input/extract_steaminput_manifest.py",
                    "--steaminput-dir",
                    str(cache),
                    "--check",
                ]
            )
            if rc != 0:
                failures += 1
        else:
            print("== Manifest cache check skipped (original cache not found) ==")

        extracted = find_extracted(getattr(args, "extracted", None))
        if cache is not None and extracted is not None:
            print("== Input map cache check ==")
            rc = run(
                [
                    sys.executable,
                    "tools/input/extract_input_map.py",
                    "--cache",
                    str(cache),
                    "--extracted",
                    str(extracted),
                    "--check",
                ]
            )
            if rc != 0:
                failures += 1
        else:
            print("== Input map cache check skipped (original/extracted cache not found) ==")

    print("== C++ input library tests ==")
    compiler = find_compiler(args.compiler)
    if compiler is None:
        print("ERROR: no C++ compiler found (tried g++, clang++, c++)", file=sys.stderr)
        return 2

    out_dir = REPO_ROOT / "out" / "input-tests"
    out_dir.mkdir(parents=True, exist_ok=True)
    exe = out_dir / ("input_tests.exe" if os.name == "nt" else "input_tests")

    cmd = [
        compiler,
        "-std=c++17",
        "-Wall",
        "-Wextra",
        "-Wpedantic",
        "-Werror",
        "-Isrc",
        "-I" + str(TEST_DIR / "fake_orbis"),
    ]
    cmd.extend(str(SRC_DIR / name) for name in CPP_SOURCES)
    cmd.extend(str(TEST_DIR / name) for name in TEST_SOURCES)
    cmd.extend(["-o", str(exe)])
    rc = run(cmd)
    if rc != 0:
        print("ERROR: C++ build failed", file=sys.stderr)
        return 1

    rc = run([str(exe)])
    if rc != 0:
        failures += 1

    print("== RESULT ==", "PASS" if failures == 0 else f"FAIL ({failures} step(s))")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
