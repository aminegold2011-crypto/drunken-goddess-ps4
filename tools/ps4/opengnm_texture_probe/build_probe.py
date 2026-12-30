#!/usr/bin/env python3
"""Rebuild the PS4 GNM texture golden fixture from pinned OpenGNM (task p24).

Pinned upstream: https://github.com/PS4-OpenGNM/opengnm
commit 4b295ca54c82c83acf308d1c646a2dfa9ae57350 (MIT, see UPSTREAM_LICENSE.txt).

The script clones the pinned checkout into a scratch directory, applies
surface_bcn_fix.patch (the BCn geometry fix documented in README.md), builds
the host OpenGNM library with gcc/ar, compiles probe.c, runs it, compares the
output SHA-256 with the committed fixture, and optionally writes --out.

Only a C compiler (gcc/clang with ar) and git are required; no Windows SDK,
Orbis SDK or PS4 hardware is used.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys

UPSTREAM_URL = "https://github.com/PS4-OpenGNM/opengnm"
PINNED_COMMIT = "4b295ca54c82c83acf308d1c646a2dfa9ae57350"
EXPECTED_SHA256 = "a9a3cf0b4427d007842a0160fdbac85381e22ddb4d0380347915d50f825eabcd"

HERE = pathlib.Path(__file__).resolve().parent
PATCH = HERE / "surface_bcn_fix.patch"
PROBE = HERE / "probe.c"

# Same host-library source list as the p24 OpenGNM host build (all files needed
# by gpuaddr + texture descriptor/calc entry points; no GPU driver calls).
LIB_SOURCES = [
    "src/drawcommandbuffer.c",
    "src/rendertarget.c",
    "src/depthrendertarget.c",
    "src/texture.c",
    "src/shader.c",
    "src/dataformat.c",
    "src/commandbuffer.c",
    "src/error.c",
    "src/helpers.c",
    "src/driver_generic.c",
    "src/platform_generic.c",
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
]


def run(cmd: list[str], cwd: pathlib.Path | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            "command failed (%d): %s\nstdout:\n%s\nstderr:\n%s"
            % (proc.returncode, " ".join(cmd), proc.stdout, proc.stderr)
        )
    return proc


def compile_one(cc: str, root: pathlib.Path, src: str, obj: pathlib.Path) -> None:
    run(
        [
            cc,
            "-std=c11",
            "-O2",
            "-I",
            str(root / "include"),
            "-I",
            str(root / "src"),
            "-c",
            str(root / src),
            "-o",
            str(obj),
        ]
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--work-dir",
        default=os.path.join(os.environ.get("TEMP", "/tmp"), "dg_p24_opengnm_probe"),
        help="scratch directory for the OpenGNM clone, patch, objects and probe binary",
    )
    ap.add_argument("--opengnm-url", default=UPSTREAM_URL, help="OpenGNM git URL or local path")
    ap.add_argument("--out", default="", help="write the generated TSV to this path")
    ap.add_argument("--cc", default=os.environ.get("CC", "gcc"))
    ap.add_argument("--ar", default=os.environ.get("AR", "ar"))
    ap.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 1))
    args = ap.parse_args()

    work = pathlib.Path(args.work_dir).resolve()
    checkout = work / "opengnm"
    build = work / "build"
    if work.exists():
        # Git pack files are read-only on Windows; clear the attribute on retry.
        def _make_writable(func, path, _exc):
            os.chmod(path, 0o700)
            func(path)

        try:
            shutil.rmtree(work, onexc=_make_writable)
        except TypeError:  # Python < 3.12
            shutil.rmtree(work, onerror=_make_writable)
    work.mkdir(parents=True)

    print("OpenGNM source: %s @ %s" % (args.opengnm_url, PINNED_COMMIT))
    run(["git", "clone", "--quiet", args.opengnm_url, str(checkout)])
    run(["git", "checkout", "--quiet", PINNED_COMMIT], cwd=checkout)
    rev = run(["git", "rev-parse", "HEAD"], cwd=checkout).stdout.strip()
    if rev != PINNED_COMMIT:
        raise RuntimeError("unexpected OpenGNM commit %s" % rev)

    run(["git", "apply", "--check", str(PATCH)], cwd=checkout)
    run(["git", "apply", str(PATCH)], cwd=checkout)
    diff = subprocess.run(
        ["git", "diff", "--stat", "--", "src/gpuaddr/surface.c"],
        cwd=checkout,
        capture_output=True,
        text=True,
    )
    print("patch applied:\n" + diff.stdout.strip())

    build.mkdir()
    objs: list[pathlib.Path] = []
    jobs = []
    for src in LIB_SOURCES:
        obj = build / (src.replace("/", "_").replace("\\", "_") + ".o")
        objs.append(obj)
        jobs.append((src, obj))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futures = [pool.submit(compile_one, args.cc, checkout, src, obj) for src, obj in jobs]
        for fut in futures:
            fut.result()
    lib = build / "libopengnm-host.a"
    run([args.ar, "rcs", str(lib)] + [str(o) for o in objs])
    print("host lib: %d objects, %d bytes" % (len(objs), lib.stat().st_size))

    probe_exe = build / ("probe.exe" if os.name == "nt" else "probe")
    run(
        [
            args.cc,
            "-std=c11",
            "-O2",
            "-I",
            str(checkout / "include"),
            "-I",
            str(checkout / "src"),
            str(PROBE),
            str(lib),
            "-o",
            str(probe_exe),
        ]
    )
    proc = run([str(probe_exe)])
    data = proc.stdout.replace("\r\n", "\n").encode("ascii")
    if b"\r" in data:
        raise RuntimeError("probe output contains CR bytes")
    digest = hashlib.sha256(data).hexdigest()
    rows = data.count(b"\n") - 1
    print("probe rows=%d bytes=%d sha256=%s" % (rows, len(data), digest))
    if args.out:
        out = pathlib.Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        print("wrote %s" % out)
    if digest != EXPECTED_SHA256:
        print(
            "MISMATCH: expected sha256 %s (fixture differs)" % EXPECTED_SHA256,
            file=sys.stderr,
        )
        return 1
    print("OK: matches committed fixture sha256 %s" % EXPECTED_SHA256)
    return 0


if __name__ == "__main__":
    sys.exit(main())
