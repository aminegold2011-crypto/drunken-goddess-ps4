#!/usr/bin/env python3
"""Build the OpenGNM static library (``libopengnm.a``) for PS4/Orbis.

Compiles the 27 Orbis C sources listed in the pinned OpenGNM Makefile
(``PS4-OpenGNM/opengnm`` @ 4b295ca5...) with the host clang targeting
``x86_64-pc-freebsd12-elf`` and the pinned OpenOrbis SDK sysroot, then archives
them with the host LLVM ``llvm-ar``.

This mirrors the recipe verified in ``reports/tasks/s06.md`` and is used by the
PS4 GNM renderer CI job (``scripts/ps4/ci/build-ps4-gnm.sh``).

Usage:
    python3 scripts/ps4/opengnm/build_opengnm_ps4.py \\
        --opengnm-dir /path/to/opengnm \\
        --toolchain /path/to/openorbis \\
        --out-dir /path/to/build-opengnm \\
        --cc clang-18 --ar llvm-ar-18 --jobs 4
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

# 27 Orbis C sources from the OpenGNM Makefile (core + orbis + gpuaddr + gcn + pm4).
OPENGNM_SRCS = (
    "src/drawcommandbuffer.c",
    "src/rendertarget.c",
    "src/depthrendertarget.c",
    "src/texture.c",
    "src/shader.c",
    "src/dataformat.c",
    "src/commandbuffer.c",
    "src/error.c",
    "src/helpers.c",
    "src/driver_orbis.c",
    "src/platform_orbis.c",
    "src/gpuaddr/surface.c",
    "src/gpuaddr/tilemodes.c",
    "src/gpuaddr/tiler.c",
    "src/gpuaddr/decompress.c",
    "src/gpuaddr/surfgen.c",
    "src/gpuaddr/error.c",
    "src/gcn/analyzer.c",
    "src/gcn/assembler.c",
    "src/gcn/decoder.c",
    "src/gcn/error.c",
    "src/gcn/format.c",
    "src/gcn/types.c",
    "src/pm4/format.c",
    "src/pm4/decoder.c",
    "src/pm4/error.c",
    "src/pm4/types.c",
)

PINNED_OPENGNM_COMMIT = "4b295ca54c82c83acf308d1c646a2dfa9ae57350"


def log(message: str) -> None:
    print(f"[build_opengnm_ps4] {message}", flush=True)


def run(cmd, cwd=None):
    result = subprocess.run([str(part) for part in cmd], cwd=str(cwd) if cwd else None,
                            check=False, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(
            f"build_opengnm_ps4: command failed ({result.returncode}): "
            + " ".join(str(p) for p in cmd)
            + ("\n" + result.stderr.strip() if result.stderr.strip() else "")
        )
    return result


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_tool(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    candidate = Path(name)
    if candidate.is_file():
        return str(candidate)
    raise SystemExit(f"build_opengnm_ps4: tool not found: {name}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--opengnm-dir", required=True, type=Path,
                        help="Pinned OpenGNM source checkout (contains include/ and src/)")
    parser.add_argument("--toolchain", required=True, type=Path,
                        help="Extracted OpenOrbis toolchain root (contains include/ and lib/)")
    parser.add_argument("--out-dir", required=True, type=Path,
                        help="Output directory for objects, libopengnm.a and build info")
    parser.add_argument("--cc", default=None,
                        help="Host clang executable (default: clang-18 if present, else clang)")
    parser.add_argument("--ar", default=None,
                        help="Host archiver (default: llvm-ar-18 if present, else llvm-ar)")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--target", default="x86_64-pc-freebsd12-elf")
    args = parser.parse_args()

    opengnm = args.opengnm_dir.resolve()
    toolchain = args.toolchain.resolve()
    out_dir = args.out_dir.resolve()
    if not (opengnm / "include" / "gnmdriver.h").is_file():
        raise SystemExit(f"build_opengnm_ps4: missing {opengnm}/include/gnmdriver.h")
    for required in ("include/orbis/libkernel.h", "lib/crt1.o", "link.x"):
        if not (toolchain / required).is_file():
            raise SystemExit(f"build_opengnm_ps4: OpenOrbis toolchain missing {required}")

    cc_default = "clang-18" if shutil.which("clang-18") else "clang"
    ar_default = "llvm-ar-18" if shutil.which("llvm-ar-18") else "llvm-ar"
    cc = resolve_tool(args.cc or cc_default)
    ar = resolve_tool(args.ar or ar_default)

    out_dir.mkdir(parents=True, exist_ok=True)
    obj_dir = out_dir / "obj"
    obj_dir.mkdir(parents=True, exist_ok=True)

    missing = [src for src in OPENGNM_SRCS if not (opengnm / src).is_file()]
    if missing:
        raise SystemExit("build_opengnm_ps4: missing OpenGNM sources: " + ", ".join(missing))

    base_cmd = [
        cc,
        f"--target={args.target}",
        "-std=c11",
        "-O2",
        "-fPIC",
        "-DOPENGNM_ORBIS",
        f"-I{opengnm / 'include'}",
        f"-I{opengnm / 'src'}",
        "-isysroot", str(toolchain),
        "-isystem", str(toolchain / "include"),
    ]

    def obj_path(src: str) -> Path:
        # Preserve the source directory so same-named files (four error.c
        # files exist in OpenGNM) never overwrite each other.
        return obj_dir / (src + ".o")

    def compile_one(src: str) -> str:
        obj = obj_path(src)
        obj.parent.mkdir(parents=True, exist_ok=True)
        cmd = base_cmd + ["-Wno-error", "-c", str(opengnm / src), "-o", str(obj)]
        run(cmd)
        return str(obj)

    log(f"compiling {len(OPENGNM_SRCS)} OpenGNM Orbis sources with {cc} (-j{args.jobs})")
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futures = {pool.submit(compile_one, src): src for src in OPENGNM_SRCS}
        for future in concurrent.futures.as_completed(futures):
            src = futures[future]
            try:
                future.result()
            except SystemExit as exc:
                raise SystemExit(f"build_opengnm_ps4: compile failed for {src}\n{exc}") from exc
    # Deterministic archive member order (same order as OPENGNM_SRCS).
    ordered_objects = [str(obj_path(src)) for src in OPENGNM_SRCS]

    lib = out_dir / "libopengnm.a"
    if lib.exists():
        lib.unlink()
    run([ar, "rcsD", str(lib), *ordered_objects])
    if not lib.is_file() or lib.stat().st_size == 0:
        raise SystemExit(f"build_opengnm_ps4: archive missing or empty: {lib}")
    digest = sha256_file(lib)
    size = lib.stat().st_size

    info = [
        "OpenGNM Orbis static library build (scripts/ps4/opengnm/build_opengnm_ps4.py)",
        f"opengnm_commit: {PINNED_OPENGNM_COMMIT}",
        f"source_count: {len(OPENGNM_SRCS)}",
        f"target: {args.target}",
        f"compiler: {cc}",
        f"archiver: {ar}",
        f"library: {lib.name}",
        f"size: {size}",
        f"sha256: {digest}",
    ]
    (out_dir / "opengnm-ps4-build-info.txt").write_text(
        "\n".join(info) + "\n", encoding="utf-8", newline="\n"
    )
    log(f"built {lib} ({size} bytes, sha256={digest})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
