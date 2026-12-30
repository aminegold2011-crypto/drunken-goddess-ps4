#!/usr/bin/env python3
"""Compile-check the PS4 OpenGNM / OpenOrbis cookbook snippets.

The snippets are standalone translation units that #include the pinned
OpenGNM headers (for GNM/GPA APIs) and the pinned OpenOrbis v0.5.4 sysroot
(for libkernel/VideoOut/AudioOut/Pad/SaveData/UserService).  This script only
syntax/compile-checks them for the PS4 ELF target; it does not link (each
snippet is a set of exported helper functions, not an executable).

Pins (see docs/ps4/ps4_api_cookbook.md):
  * OpenGNM commit 4b295ca54c82c83acf308d1c646a2dfa9ae57350
  * OpenOrbis toolchain v0.5.4 (toolchain-llvm-18.tar.gz,
    sha256 3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526)

Usage:
  python tools/ps4/cookbook/compile_check.py \
      --opengnm C:/dgps4-cache/third_party/opengnm-4b295ca... \
      --openorbis C:/dgps4-cache/third_party/openorbis-v0.5.4

The defaults match the fleet cache layout under C:/dgps4-cache/third_party so
the script can be run without arguments on a fleet RDP host.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

OPENGNM_DIR_NAME = "opengnm-4b295ca54c82c83acf308d1c646a2dfa9ae57350"
OPENORBIS_DIR_NAME = "openorbis-v0.5.4"
DEFAULT_CACHE = Path(r"C:\dgps4-cache\third_party")
LLVM_WINDOWS_BIN = Path(r"C:\Program Files\LLVM\bin")


def find_tool(name: str, explicit: str | None) -> str:
    if explicit:
        return explicit
    candidates = []
    if os.name == "nt":
        candidates.append(LLVM_WINDOWS_BIN / f"{name}.exe")
    candidates.append(Path(name))
    for candidate in candidates:
        if len(str(candidate)) > len(name) and Path(candidate).is_file():
            return str(candidate)
        found = shutil.which(str(candidate))
        if found:
            return found
    raise SystemExit(f"compile_check: cannot find {name}; pass --cxx/--cc or add LLVM bin to PATH")


def main() -> int:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE,
                        help="directory holding the extracted pinned checkouts")
    parser.add_argument("--opengnm", type=Path, default=None)
    parser.add_argument("--openorbis", type=Path, default=None)
    parser.add_argument("--cxx", default=None, help="clang++ executable")
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--only", action="append", default=None,
                        help="compile only the named .cpp file (repeatable)")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    opengnm = args.opengnm or (args.cache / OPENGNM_DIR_NAME)
    openorbis = args.openorbis or (args.cache / OPENORBIS_DIR_NAME)
    missing = [str(p) for p in (opengnm / "include" / "gnm.h",
                                openorbis / "include" / "orbis" / "libkernel.h") if not p.is_file()]
    if missing:
        raise SystemExit("compile_check: missing pinned inputs:\n  " + "\n  ".join(missing))

    cxx = find_tool("clang++", args.cxx)
    temp_root = Path(os.environ.get("TEMP") or os.environ.get("TMPDIR") or "/tmp")
    out_dir = args.out_dir or (temp_root / "dgps4-cookbook-build")
    out_dir.mkdir(parents=True, exist_ok=True)

    sources = sorted(here.glob("*.cpp"))
    if args.only:
        wanted = set(args.only)
        sources = [s for s in sources if s.name in wanted or s.stem in wanted]
    if not sources:
        raise SystemExit("compile_check: no .cpp files selected")

    version = subprocess.run([cxx, "--version"], capture_output=True, text=True, check=False)
    print(f"compiler: {cxx}")
    print((version.stdout or version.stderr).splitlines()[0].strip())
    print(f"opengnm:  {opengnm}")
    print(f"openorbis:{openorbis}")

    base = [
        cxx,
        "--target=x86_64-pc-freebsd12-elf",
        "-std=c++17",
        "-O1",
        "-fPIC",
        "-funwind-tables",
        "-D_GNU_SOURCE",
        "-D__PS4__",
        "-D__ORBIS__",
        "-D__OPENORBIS__",
        "-DOPENGNM_ORBIS",
        f"-I{opengnm / 'include'}",
        f"-I{opengnm / 'src'}",
        "-isysroot", str(openorbis),
        "-isystem", str(openorbis / "include"),
        "-isystem", str(openorbis / "include" / "c++" / "v1"),
        "-Wall",
        "-Wextra",
        "-Werror",
        # OpenGNM public headers use `{0}` aggregate initialisers; silence only
        # that third-party-header warning so the snippets can compile with -Werror.
        "-Wno-missing-field-initializers",
    ]

    failures = 0
    for src in sources:
        obj = out_dir / (src.stem + ".o")
        cmd = base + ["-c", str(src), "-o", str(obj)]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode == 0:
            print(f"PASS {src.name} -> {obj.name} ({obj.stat().st_size} bytes)")
        else:
            failures += 1
            print(f"FAIL {src.name} (exit {proc.returncode})")
            sys.stdout.write(proc.stdout)
            sys.stderr.write(proc.stderr)
        if args.verbose:
            print("  " + " ".join(cmd))
    print(f"compile_check: {len(sources) - failures}/{len(sources)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
