#!/usr/bin/env python3
"""Build and run the localization/text runtime test suite on the host.

Steps (each failure makes the script exit non-zero):
  1. Configure, build and run the C++ unit tests (tests/text + src/text) with
     each available compiler (g++ / clang++ by default) through CMake + CTest.
  2. Run the Python unit tests (test_loc_import.py, test_loc_compile.py).
  3. Import tests/text/fixtures/extracted_sample.json with loc_import.py and
     byte-compare the generated tables with the checked-in fixtures.
  4. Compile the synthetic fixture with loc_compile.py and byte-compare both
     generated tables/manifests, then run --verify.
  5. Verify the committed real extracted subset manifest/output and reproduce
     its committed font glyph coverage report from data/ui/font_cmap_ranges.json.

Everything is written under a temporary build root (or --build-root), so the
repository working tree is never modified. Fixture data is synthetic; step 5
checks the small committed derived subset from the original Windows build.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TESTS_TEXT = REPO_ROOT / "tests" / "text"
FIXTURES = TESTS_TEXT / "fixtures"


def log(message: str) -> None:
    print(message, flush=True)


def run(cmd, cwd=None, env=None, capture=False):
    log("$ " + " ".join(str(c) for c in cmd))
    if capture:
        return subprocess.run(
            [str(c) for c in cmd],
            cwd=str(cwd) if cwd else None,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    return subprocess.run([str(c) for c in cmd], cwd=str(cwd) if cwd else None, env=env)


def detect_compilers(explicit):
    if explicit:
        found = []
        for name in explicit:
            path = shutil.which(name)
            if path is None:
                log(f"ERROR: requested compiler not found on PATH: {name}")
                return None
            found.append((name, path))
        return found
    candidates = [
        ("g++", shutil.which("g++")),
        ("clang++", shutil.which("clang++")),
    ]
    return [(name, path) for name, path in candidates if path]


def run_cxx_tests(build_root: Path, compilers) -> bool:
    ok = True
    for name, compiler in compilers:
        safe_name = name.replace("+", "p")
        build_dir = build_root / f"cxx-{safe_name}"
        configure = ["cmake", "-S", str(TESTS_TEXT), "-B", str(build_dir)]
        if shutil.which("ninja"):
            configure += ["-G", "Ninja"]
        configure += ["-DCMAKE_BUILD_TYPE=Debug", f"-DCMAKE_CXX_COMPILER={compiler}"]
        if run(configure).returncode != 0:
            log(f"[FAIL] cxx/{name}: configure failed")
            ok = False
            continue
        if run(["cmake", "--build", build_dir]).returncode != 0:
            log(f"[FAIL] cxx/{name}: build failed")
            ok = False
            continue
        ctest = run(["ctest", "--test-dir", build_dir, "--output-on-failure"])
        exe_name = "test_text.exe" if os.name == "nt" else "test_text"
        exe = build_dir / exe_name
        if not exe.exists():
            # Multi-config generators place binaries in a config subfolder.
            matches = list(build_dir.rglob(exe_name))
            exe = matches[0] if matches else exe
        direct = None
        if exe.exists():
            direct = run([exe], capture=True)
            for line in (direct.stdout or "").splitlines():
                log("  " + line)
        if ctest.returncode != 0 or direct is None or direct.returncode != 0:
            log(f"[FAIL] cxx/{name}")
            ok = False
        else:
            log(f"[PASS] cxx/{name} (ctest + direct run)")
    return ok


def run_python_tests() -> bool:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            str(TESTS_TEXT),
            "-p",
            "test_*.py",
            "-v",
        ],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    for line in (proc.stdout or "").splitlines():
        log("  " + line)
    if proc.returncode != 0:
        log("[FAIL] python/unit")
        return False
    log("[PASS] python/unit")
    return True


def run_import_fixture_parity(build_root: Path) -> bool:
    out_dir = build_root / "import-parity"
    out_dir.mkdir(parents=True, exist_ok=True)
    json_out = out_dir / "sample.loc.json"
    csv_out = out_dir / "sample.loc.csv"
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "tools" / "text" / "loc_import.py"),
            str(FIXTURES / "extracted_sample.json"),
            "--json-out",
            str(json_out),
            "--csv-out",
            str(csv_out),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    for line in (proc.stdout or "").splitlines():
        log("  " + line)
    if proc.returncode != 0:
        log("[FAIL] import-fixture-parity: importer failed")
        return False
    ok = True
    for generated, checked_in in [
        (json_out, FIXTURES / "sample.loc.json"),
        (csv_out, FIXTURES / "sample.loc.csv"),
    ]:
        if generated.read_bytes() != checked_in.read_bytes():
            log(f"[FAIL] import-fixture-parity: {generated.name} differs from {checked_in}")
            ok = False
        else:
            log(f"  {checked_in.name}: byte-identical ({checked_in.stat().st_size} bytes)")
    log("[PASS] import-fixture-parity" if ok else "[FAIL] import-fixture-parity")
    return ok


def run_captured(cmd):
    proc = subprocess.run(
        [str(c) for c in cmd],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    for line in (proc.stdout or "").splitlines():
        log("  " + line)
    return proc


def run_compile_parity(build_root: Path) -> bool:
    out_dir = build_root / "compile-parity"
    out_dir.mkdir(parents=True, exist_ok=True)
    compact_out = out_dir / "sample.loc.compact.json"
    canonical_out = out_dir / "sample.loc.json"
    manifest_out = out_dir / "sample.manifest.json"
    proc = run_captured(
        [
            sys.executable,
            REPO_ROOT / "tools" / "text" / "loc_compile.py",
            FIXTURES / "extracted_sample.json",
            "--compact-out",
            compact_out,
            "--canonical-out",
            canonical_out,
            "--manifest-out",
            manifest_out,
        ]
    )
    if proc.returncode != 0:
        log("[FAIL] compile-fixture-parity: compiler failed")
        return False
    ok = True
    for generated, checked_in in [
        (canonical_out, FIXTURES / "sample.loc.json"),
        (compact_out, FIXTURES / "sample.loc.compact.json"),
    ]:
        if generated.read_bytes() != checked_in.read_bytes():
            log(f"[FAIL] compile-fixture-parity: {generated.name} differs from {checked_in}")
            ok = False
        else:
            log(f"  {checked_in.name}: byte-identical ({checked_in.stat().st_size} bytes)")
    verify = run_captured(
        [
            sys.executable,
            REPO_ROOT / "tools" / "text" / "loc_compile.py",
            "--verify",
            "--compact-out",
            compact_out,
            "--manifest-out",
            manifest_out,
        ]
    )
    if verify.returncode != 0:
        log("[FAIL] compile-fixture-parity: --verify failed")
        ok = False
    log("[PASS] compile-fixture-parity" if ok else "[FAIL] compile-fixture-parity")
    return ok


def run_real_subset_checks(build_root: Path) -> bool:
    data_text = REPO_ROOT / "data" / "text"
    compact_path = data_text / "localization_extract_subset.compact.json"
    manifest_path = data_text / "localization_extract_subset.manifest.json"
    coverage_path = data_text / "localization_extract_subset.coverage.json"
    ok = True
    verify = run_captured(
        [
            sys.executable,
            REPO_ROOT / "tools" / "text" / "loc_compile.py",
            "--verify",
            "--compact-out",
            compact_path,
            "--manifest-out",
            manifest_path,
        ]
    )
    if verify.returncode != 0:
        log("[FAIL] real-subset: manifest verification failed")
        ok = False
    out_dir = build_root / "real-subset"
    out_dir.mkdir(parents=True, exist_ok=True)
    regenerated = out_dir / "coverage.json"
    coverage = run_captured(
        [
            sys.executable,
            REPO_ROOT / "tools" / "text" / "loc_coverage.py",
            "--font-manifest",
            REPO_ROOT / "data" / "ui" / "font_manifest.json",
            "--cmap-manifest",
            REPO_ROOT / "data" / "ui" / "font_cmap_ranges.json",
            "--table",
            compact_path,
            "--report-out",
            regenerated,
        ]
    )
    if coverage.returncode != 0:
        log("[FAIL] real-subset: coverage check reported missing glyphs or errors")
        ok = False
    elif regenerated.read_bytes() != coverage_path.read_bytes():
        log("[FAIL] real-subset: regenerated coverage report differs from committed report")
        ok = False
    else:
        log(
            f"  {coverage_path.name}: byte-identical "
            f"({coverage_path.stat().st_size} bytes)"
        )
    log("[PASS] real-subset" if ok else "[FAIL] real-subset")
    return ok


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--build-root",
        default=None,
        help="directory for CMake build trees and generated fixtures "
        "(default: a fresh temporary directory)",
    )
    parser.add_argument(
        "--compiler",
        action="append",
        default=[],
        help="C++ compiler to test (repeatable; default: g++ and clang++ if on PATH)",
    )
    parser.add_argument("--skip-cxx", action="store_true", help="skip C++ build/tests")
    parser.add_argument("--skip-python", action="store_true", help="skip Python tests")
    args = parser.parse_args(argv)

    temp_ctx = None
    if args.build_root:
        build_root = Path(args.build_root).resolve()
        build_root.mkdir(parents=True, exist_ok=True)
    else:
        temp_ctx = tempfile.TemporaryDirectory(prefix="dg_text_tests_")
        build_root = Path(temp_ctx.name)

    log(f"repo: {REPO_ROOT}")
    log(f"build root: {build_root}")
    results = []

    try:
        if not args.skip_cxx:
            compilers = detect_compilers(args.compiler)
            if not compilers:
                log("ERROR: no C++ compiler found (g++ / clang++)")
                results.append(("cxx", False))
            else:
                log("compilers: " + ", ".join(f"{n} ({p})" for n, p in compilers))
                results.append(("cxx", run_cxx_tests(build_root, compilers)))
        if not args.skip_python:
            results.append(("python", run_python_tests()))
            results.append(("import-parity", run_import_fixture_parity(build_root)))
            results.append(("compile-parity", run_compile_parity(build_root)))
            results.append(("real-subset", run_real_subset_checks(build_root)))
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()

    log("")
    failed = [name for name, ok in results if not ok]
    for name, ok in results:
        log(f"{'PASS' if ok else 'FAIL'} {name}")
    if failed:
        log(f"RESULT: FAIL ({len(failed)} step(s): {', '.join(failed)})")
        return 1
    log(f"RESULT: PASS ({len(results)} step(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
