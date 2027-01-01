#!/usr/bin/env python3
"""Build and run the persistence layer (src/save) host unit tests.

Deterministic cross-platform runner:
  1. Configures src/save with CMake into build/save-host (Ninja if available,
     otherwise CMake's default generator) and builds dg_save plus the four
     test binaries (dg_save_tests, dg_save_tests_ps4sim, dg_save_bcs_tests,
     dg_save_bcs_tests_ps4sim).
  2. Runs ctest --output-on-failure and, when the test binary paths are known,
     runs each test binary directly so the per-test [PASS] lines and totals
     are shown for both the host and PS4-simulation builds.

Usage:
  python tools/save/run_host_tests.py [--build-dir DIR] [--clean]
                                      [--cxx PATH] [--generator NAME]
                                      [--config Release|Debug]
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str], cwd: Path | None = None) -> int:
    printable = " ".join(str(c) for c in cmd)
    print(f"+ {printable}")
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None)
    return proc.returncode


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    source_dir = repo_root / "src" / "save"
    if not (source_dir / "CMakeLists.txt").is_file():
        print(f"error: missing {source_dir / 'CMakeLists.txt'}", file=sys.stderr)
        return 2

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--build-dir",
        default=str(repo_root / "build" / "save-host"),
        help="CMake build directory (default: <repo>/build/save-host)",
    )
    parser.add_argument("--clean", action="store_true", help="delete the build dir first")
    parser.add_argument("--cxx", default="", help="C++ compiler path/name (optional)")
    parser.add_argument("--generator", default="", help="CMake generator (optional)")
    parser.add_argument(
        "--config", default="Debug", choices=["Debug", "Release"], help="build type"
    )
    args = parser.parse_args()

    cmake = shutil.which("cmake")
    if not cmake:
        print("error: cmake not found on PATH", file=sys.stderr)
        return 2
    ctest = shutil.which("ctest")
    if not ctest:
        print("error: ctest not found on PATH", file=sys.stderr)
        return 2

    build_dir = Path(args.build_dir).resolve()
    if args.clean and build_dir.exists():
        shutil.rmtree(build_dir)

    generator = args.generator
    if not generator:
        ninja = shutil.which("ninja")
        if ninja:
            generator = "Ninja"

    configure = [
        cmake,
        "-S",
        str(source_dir),
        "-B",
        str(build_dir),
        f"-DCMAKE_BUILD_TYPE={args.config}",
        "-DDG_SAVE_BUILD_TESTS=ON",
    ]
    if generator:
        configure += ["-G", generator]
    if args.cxx:
        configure.append(f"-DCMAKE_CXX_COMPILER={args.cxx}")

    rc = run(configure)
    if rc != 0:
        return rc

    rc = run([cmake, "--build", str(build_dir), "--config", args.config])
    if rc != 0:
        return rc

    rc = run(
        [ctest, "--test-dir", str(build_dir), "-C", args.config, "--output-on-failure"]
    )
    if rc != 0:
        return rc

    suffix = ".exe" if os.name == "nt" else ""
    test_targets = [
        "dg_save_tests",
        "dg_save_tests_ps4sim",
        "dg_save_bcs_tests",
        "dg_save_bcs_tests_ps4sim",
    ]
    missing = []
    for target in test_targets:
        exe_name = target + suffix
        candidates = [
            build_dir / exe_name,
            build_dir / args.config / exe_name,
            build_dir / "bin" / exe_name,
        ]
        test_exe = next((p for p in candidates if p.is_file()), None)
        if test_exe is None:
            missing.append(target)
            continue
        print(f"===== {target} =====")
        rc = run([str(test_exe)])
        if rc != 0:
            return rc
    if missing:
        print(
            "error: built test executable(s) not found: " + ", ".join(missing),
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
