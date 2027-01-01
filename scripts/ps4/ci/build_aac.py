#!/usr/bin/env python3
"""Build the FDK-AAC v2.0.3 decoder subset for the PS4 movie audio path (fix05).

Compiles the 100 decoder C++ sources of upstream FDK-AAC v2.0.3
(``libAACdec`` + ``libMpegTPDec`` + ``libSBRdec`` + ``libSACdec`` +
``libDRCdec`` + ``libFDK`` + ``libPCMutils`` + ``libSYS`` + ``libArithCoding``)
into a deterministic static archive ``libdg_aac.a`` with only the raw-AAC
decoder API (``aacDecoder_Open`` / ``ConfigRaw`` / ``Fill`` /
``DecodeFrame``). No encoder sources, no programs.

Verified locally (fix05):
  * host (MinGW g++ 15, x86_64-w64-mingw32) and Orbis
    (``x86_64-pc-freebsd12-elf`` with the OpenOrbis v0.5.4 sysroot) compile
    all 100 sources with zero errors and no platform compat shims;
  * the Orbis archive's only undefined symbols are standard libc functions
    (malloc/free/memcpy/strlen/fopen/fread/...); no pthread or libm additions
    are required.

Usage (normally invoked through scripts/ps4/ci/build-aac.sh):
    python3 scripts/ps4/ci/build_aac.py --variant host \\
        --src /path/to/fdk-aac-2.0.3 --out-dir out/host --cxx g++
    python3 scripts/ps4/ci/build_aac.py --variant orbis \\
        --src /path/to/fdk-aac-2.0.3 --out-dir out/orbis \\
        --toolchain /path/to/OpenOrbisToolchain --cxx clang++
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

EXPECTED_VERSION = "2.0.3"
PINNED_COMMIT = "v2.0.3"

# Decoder + common support source groups (order is the deterministic archive
# member order: files are sorted by group and filename inside the group).
AAC_SOURCE_GROUPS = (
    "libAACdec",
    "libMpegTPDec",
    "libSBRdec",
    "libSACdec",
    "libDRCdec",
    "libFDK",
    "libPCMutils",
    "libSYS",
    "libArithCoding",
)

AAC_INCLUDE_DIRS = tuple(f"{group}/include" for group in AAC_SOURCE_GROUPS)


def resolve_tool(requested: str | None, candidates: tuple[str, ...]) -> str:
    if requested:
        found = shutil.which(requested) or (requested if Path(requested).is_file() else None)
        if not found:
            raise SystemExit(f"build_aac: compiler/archiver not found: {requested}")
        return requested
    for candidate in candidates:
        found = shutil.which(candidate)
        if found:
            return found
    raise SystemExit("build_aac: no suitable tool found; pass --cxx/--ar explicitly")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover_sources(src: Path) -> list[str]:
    sources: list[str] = []
    for group in AAC_SOURCE_GROUPS:
        directory = src / group / "src"
        if not directory.is_dir():
            raise SystemExit(f"build_aac: missing FDK-AAC source group: {directory}")
        for path in sorted(directory.glob("*.cpp")):
            sources.append(path.relative_to(src).as_posix())
    return sources


def verify_source(src: Path, sources: list[str]) -> str:
    if not sources:
        raise SystemExit("build_aac: no sources discovered")
    required = [
        "libAACdec/include/aacdecoder_lib.h",
        "libSYS/include/FDK_audio.h",
        "libSYS/include/machine_type.h",
        "libSYS/include/genericStds.h",
        "CMakeLists.txt",
    ]
    missing = [rel for rel in required if not (src / rel).is_file()]
    if missing:
        raise SystemExit("build_aac: missing FDK-AAC files: " + ", ".join(missing))
    cmake = (src / "CMakeLists.txt").read_text(encoding="utf-8", errors="replace")
    needle = f"project(fdk-aac VERSION {EXPECTED_VERSION})"
    if needle not in cmake:
        raise SystemExit(
            f"build_aac: {src} is not FDK-AAC {EXPECTED_VERSION}: missing '{needle}'"
        )
    for rel in ("libAACdec/src/aacdecoder_lib.cpp", "libAACdec/src/aacdecoder.cpp"):
        if rel not in sources:
            raise SystemExit(f"build_aac: missing decoder source {rel}")

    source_hash = hashlib.sha256()
    for rel in sources:
        data = (src / rel).read_bytes()
        source_hash.update(rel.encode("utf-8") + b"\0")
        source_hash.update(hashlib.sha256(data).digest())
    for rel in AAC_INCLUDE_DIRS:
        for header in sorted((src / rel).glob("*.h")):
            data = header.read_bytes()
            source_hash.update((header.relative_to(src).as_posix()).encode("utf-8") + b"\0")
            source_hash.update(hashlib.sha256(data).digest())
    return source_hash.hexdigest()


def log(message: str) -> None:
    print(f"[build_aac] {message}", flush=True)


def run(cmd: list[str], log_path: Path | None = None) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if log_path is not None:
        with open(log_path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write("$ " + " ".join(cmd) + "\n")
            if result.stdout:
                handle.write(result.stdout)
            if result.stderr:
                handle.write(result.stderr)
    if result.returncode != 0:
        raise SystemExit(
            f"build_aac: command failed ({result.returncode}): "
            + " ".join(cmd)
            + ("\n" + result.stderr.strip() if result.stderr.strip() else "")
        )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--variant", required=True, choices=("host", "orbis"))
    parser.add_argument("--src", required=True, type=Path,
                        help="Pinned FDK-AAC v2.0.3 source tree")
    parser.add_argument("--out-dir", required=True, type=Path,
                        help="Output directory for obj/, libdg_aac.a and build info")
    parser.add_argument("--toolchain", type=Path, default=None,
                        help="OpenOrbis toolchain root (required for --variant orbis)")
    parser.add_argument("--cxx", default=None,
                        help="C++ compiler (default: clang++ for orbis, c++/g++ for host)")
    parser.add_argument("--ar", default=None,
                        help="Archiver (default: llvm-ar, llvm-ar-18, or ar)")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--target", default="x86_64-pc-freebsd12-elf",
                        help="Clang target triple for --variant orbis")
    args = parser.parse_args()

    # Reproducible archives: FDK's version.cpp embeds __DATE__/__TIME__; pin
    # SOURCE_DATE_EPOCH (caller override honored) so hosts hash equal.
    os.environ.setdefault("SOURCE_DATE_EPOCH", "0")

    src = args.src.resolve()
    out_dir = args.out_dir.resolve()
    sources = discover_sources(src)
    source_hash = verify_source(src, sources)

    if args.variant == "orbis":
        if args.toolchain is None:
            raise SystemExit("build_aac: --variant orbis requires --toolchain")
        toolchain = args.toolchain.resolve()
        for required in ("include/orbis/libkernel.h", "lib/crt1.o",
                         "include/c++/v1/vector"):
            if not (toolchain / required).is_file():
                raise SystemExit(
                    f"build_aac: OpenOrbis toolchain at {toolchain} is missing {required}"
                )
        cxx = resolve_tool(args.cxx, ("clang++-18", "clang++"))
    else:
        toolchain = None
        cxx = resolve_tool(args.cxx, ("c++", "g++", "clang++"))

    ar = resolve_tool(args.ar, ("llvm-ar-18", "llvm-ar", "ar"))

    out_dir.mkdir(parents=True, exist_ok=True)
    obj_dir = out_dir / "obj"
    if obj_dir.exists():
        shutil.rmtree(obj_dir)
    obj_dir.mkdir(parents=True)

    log_path = out_dir / "aac-build.log"
    if log_path.exists():
        log_path.unlink()

    include_flags = [f"-I{src / rel}" for rel in AAC_INCLUDE_DIRS]
    base_cmd: list[str] = [cxx, *include_flags]
    if args.variant == "orbis":
        base_cmd += [
            f"--target={args.target}",
            "-std=gnu++11",
            "-O2",
            "-DNDEBUG",
            "-fPIC",
            "-funwind-tables",
            "-fno-exceptions",
            "-fno-rtti",
            "-D_GNU_SOURCE",
            "-D__PS4__",
            "-D__ORBIS__",
            "-D__OPENORBIS__",
            "-nostdinc++",
            "-isysroot", str(toolchain),
            "-isystem", str(toolchain / "include/c++/v1"),
            "-isystem", str(toolchain / "include"),
        ]
    else:
        base_cmd += [
            "-std=gnu++11",
            "-O2",
            "-DNDEBUG",
            "-fno-exceptions",
            "-fno-rtti",
        ]
    # Upstream builds with -w (their sources trigger unused-parameter style
    # warnings); keep the build log free of third-party warning noise.
    base_cmd += ["-w"]

    def compilesrc(rel: str) -> str:
        obj = obj_dir / (rel.replace("/", "__") + ".o")
        cmd = [*base_cmd, "-c", str(src / rel), "-o", str(obj)]
        result = subprocess.run(cmd, check=False, capture_output=True, text=True)
        with open(log_path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write("$ " + " ".join(cmd) + "\n")
            if result.stdout:
                handle.write(result.stdout)
            if result.stderr:
                handle.write(result.stderr)
        if result.returncode != 0:
            raise SystemExit(
                f"build_aac: compile failed for {rel} (exit {result.returncode})\n"
                + result.stderr.strip()
            )
        return str(obj)

    log(f"variant={args.variant} compiler={cxx} archiver={ar} sources={len(sources)}")
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futures = {pool.submit(compilesrc, rel): rel for rel in sources}
        for future in concurrent.futures.as_completed(futures):
            rel = futures[future]
            try:
                future.result()
            except SystemExit as exc:
                raise SystemExit(f"build_aac: {rel}: {exc}") from exc

    ordered_objects = [str(obj_dir / (rel.replace("/", "__") + ".o")) for rel in sources]
    lib = out_dir / "libdg_aac.a"
    if lib.exists():
        lib.unlink()
    # rcsD: deterministic member mtimes/order so repeated builds hash equal.
    run([ar, "rcsD", str(lib), *ordered_objects], log_path)
    if not lib.is_file() or lib.stat().st_size == 0:
        raise SystemExit(f"build_aac: archive missing or empty: {lib}")

    compiler_version = ""
    version_result = subprocess.run([cxx, "--version"], check=False,
                                    capture_output=True, text=True)
    if version_result.stdout:
        compiler_version = version_result.stdout.splitlines()[0].strip()
    ar_version_result = subprocess.run([ar, "--version"], check=False,
                                       capture_output=True, text=True)
    ar_version = ""
    if ar_version_result.stdout:
        ar_version = ar_version_result.stdout.splitlines()[0].strip()

    lib_sha = sha256_file(lib)
    lib_size = lib.stat().st_size
    info = [
        f"FDK-AAC decoder subset static library build ({args.variant})",
        "generator: scripts/ps4/ci/build_aac.py",
        "upstream: https://github.com/mstorsjo/fdk-aac",
        f"upstream_tag: {PINNED_COMMIT}",
        f"upstream_version: {EXPECTED_VERSION}",
        "license: see upstream COPYING (FDK-AAC License / Apache-2.0 compatible)",
        f"source_count: {len(sources)}",
        f"source_sha256: {source_hash}",
        f"variant: {args.variant}",
        f"compiler: {cxx} ({compiler_version})",
        f"archiver: {ar} ({ar_version})",
        f"library: {lib.name}",
        f"library_size: {lib_size}",
        f"library_sha256: {lib_sha}",
        "public_api: aacDecoder_Open/aacDecoder_ConfigRaw/aacDecoder_Fill/"
        "aacDecoder_DecodeFrame/aacDecoder_Close/aacDecoder_GetStreamInfo",
    ]
    if args.variant == "orbis":
        info += [
            f"target: {args.target}",
            f"sysroot: {toolchain}",
            "flags: -std=gnu++11 -O2 -DNDEBUG -fPIC -fno-exceptions -fno-rtti "
            "-nostdinc++ -isysroot <toolchain>",
        ]
    else:
        info += [
            f"host: {sys.platform}",
            "flags: -std=gnu++11 -O2 -DNDEBUG -fno-exceptions -fno-rtti",
        ]
    (out_dir / f"aac-{args.variant}-build-info.txt").write_text(
        "\n".join(info) + "\n", encoding="utf-8", newline="\n"
    )
    log(f"built {lib} ({lib_size} bytes, sha256={lib_sha})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
