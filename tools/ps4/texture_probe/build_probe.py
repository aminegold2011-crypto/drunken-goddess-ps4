#!/usr/bin/env python3
"""Build the patched-OpenGNM native texture probe DLL (task p62).

Steps:
  1. verify the pinned OpenGNM checkout (commit
     ``4b295ca54c82c83acf308d1c646a2dfa9ae57350``);
  2. copy the source/include trees into a scratch work directory so the pinned
     checkout is never modified;
  3. apply the five documented BCn geometry fixes with ``apply_gnm_fix.py``;
  4. compile ``gnm_texture_probe.c`` + the OpenGNM host-generic sources with
     MinGW-w64 GCC into ``gnm_texture_probe.dll``;
  5. run a small ctypes self-test against the generated DLL.

No OpenGNM source or binary is committed; the DLL is a host-only test oracle
used to generate/check the committed golden vectors and to exercise real-payload
tile/detile round-trips.  Console/hardware validation is still pending.

Example (Windows, MinGW-w64 GCC 14.2.0 at C:\\mingw64\\bin\\gcc.exe):

  python tools/ps4/texture_probe/build_probe.py \
      --opengnm C:\\dgps4-cache\\tools\\opengnm \
      --out-dir C:\\Users\\RDP\\AppData\\Local\\Temp\\opencode\\gnm_build
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apply_gnm_fix  # noqa: E402

OPEN_GNM_PIN = "4b295ca54c82c83acf308d1c646a2dfa9ae57350"
SOURCES = [
    "src/texture.c",
    "src/dataformat.c",
    "src/error.c",
    "src/platform_generic.c",
    "src/gpuaddr/surface.c",
    "src/gpuaddr/tilemodes.c",
    "src/gpuaddr/tiler.c",
    "src/gpuaddr/error.c",
    "src/gpuaddr/decompress.c",
    "src/gpuaddr/surfgen.c",
]
COPY_DIRS = ["include", "src"]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        while True:
            b = fh.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def find_gcc(explicit: str | None) -> str:
    cands = []
    if explicit:
        cands.append(explicit)
    cands += [
        r"C:\mingw64\bin\gcc.exe",
        "gcc",
        "x86_64-w64-mingw32-gcc",
    ]
    for c in cands:
        found = shutil.which(c) if not Path(c).is_file() else c
        if found and Path(found).is_file():
            return found
    raise SystemExit("MinGW-w64 gcc not found; pass --gcc")


def check_pin(opengnm: Path, allow_unpinned: bool) -> str:
    surface = opengnm / "src" / "gpuaddr" / "surface.c"
    if not surface.is_file():
        raise SystemExit("not an OpenGNM source tree: %s" % opengnm)
    sha = hashlib.sha256(
        surface.read_bytes().decode("utf-8").replace("\r\n", "\n").encode("utf-8")).hexdigest()
    if sha == apply_gnm_fix.PATCHED_SURFACE_SHA256:
        raise SystemExit(
            "%s already has the p62 patch applied; pass the clean pinned checkout" % opengnm)
    if sha != apply_gnm_fix.PINNED_SURFACE_SHA256:
        raise SystemExit(
            "surface.c LF-normalised sha256 %s != pinned %s (OpenGNM pin %s)"
            % (sha, apply_gnm_fix.PINNED_SURFACE_SHA256, OPEN_GNM_PIN))
    rev = None
    if (opengnm / ".git").exists():
        try:
            rev = subprocess.check_output(
                ["git", "-C", str(opengnm), "rev-parse", "HEAD"],
                text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            rev = None
    if rev is not None and rev != OPEN_GNM_PIN and not allow_unpinned:
        raise SystemExit(
            "OpenGNM checkout is at %s, expected pinned %s (pass --allow-unpinned to override)"
            % (rev, OPEN_GNM_PIN))
    return "git=%s surface_sha256=%s" % (rev or "unknown", sha)


def build(opengnm: Path, out_dir: Path, gcc: str, allow_unpinned: bool) -> Path:
    pin_info = check_pin(opengnm, allow_unpinned)
    print("OpenGNM:", pin_info)
    work = out_dir / "gnm_patched"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    for d in COPY_DIRS:
        shutil.copytree(opengnm / d, work / d,
                        ignore=shutil.ignore_patterns("__pycache__", "*.o"))
    state = apply_gnm_fix.apply_patch(work)
    print("patch:", state)
    probe_c = work / "gnm_texture_probe.c"
    shutil.copyfile(HERE / "gnm_texture_probe.c", probe_c)
    dll_out = out_dir / "gnm_texture_probe.dll"
    if dll_out.exists():
        dll_out.unlink()
    cmd = [
        gcc, "--version",
    ]
    ver = subprocess.check_output(cmd, text=True).splitlines()[0]
    print("compiler:", ver)
    args = [
        gcc, "-shared", "-O2",
        "-I%s" % (work / "include"),
        "-I%s" % (work / "include" / "gnm"),
        "-I%s" % (work / "include" / "pm4"),
        "-I%s" % (work / "src"),
        "-I%s" % (work / "src" / "gpuaddr"),
        str(probe_c),
    ] + [str(work / s) for s in SOURCES] + ["-o", str(dll_out)]
    print("compile:", " ".join(args))
    subprocess.check_call(args)
    print("built:", dll_out, "bytes=%d" % dll_out.stat().st_size,
          "sha256=%s" % sha256_file(dll_out))
    return dll_out


class _ProbeMip(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint32) for n in (
        "ok err tilemode sitilemode pitch height depth surfacesize "
        "basealign pitchalign heightalign blockwidth blockheight "
        "arraymode banks bankwidth bankheight macroaspect tilesplit "
        "pipecfg swizzle").split()] + [
        ("offset", ctypes.c_uint64), ("size_off", ctypes.c_uint64)]


class _ProbeTexture(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint32) for n in (
        "ok err_rc calc_rc format_asuint surfacefmt chantype chanx chany "
        "chanz chanw bitsperfrag bytesperelem blockw blockh width height "
        "depth mips numslices numfrags tilingindex pitch pow2pad type "
        "baselevel lastlevel").split()] + [
        ("size", ctypes.c_uint64), ("align", ctypes.c_uint32),
        ("desc", ctypes.c_uint32 * 8), ("mip", _ProbeMip * 16)]


def self_test(dll_path: Path) -> None:
    dll = ctypes.CDLL(str(dll_path))
    dll.gnm_probe_texture2.argtypes = [
        ctypes.c_char_p, ctypes.c_int, ctypes.c_uint32, ctypes.c_uint32,
        ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32,
        ctypes.POINTER(_ProbeTexture)]
    dll.gnm_probe_texture2.restype = ctypes.c_int
    out = _ProbeTexture()
    rc = dll.gnm_probe_texture2(b"bc7", 1, 940, 164, 1, 13, 0, 0, ctypes.byref(out))
    assert rc == 0 and out.ok == 1, "bc7 probe failed rc=%d" % rc
    assert out.format_asuint == 0x00FAC929, hex(out.format_asuint)
    assert out.size == 184320 and out.pitch == 960 and out.mip[0].surfacesize == 184320, (
        out.size, out.pitch, out.mip[0].surfacesize)
    assert [out.desc[i] for i in range(8)] == [
        0x00100000, 0x26900000, 0x7028C3AB, 0x94D00FAC,
        0x0077E000, 0x00002000, 0, 0], [hex(x) for x in out.desc]
    # BC3 500x500 THIN_2D 1 mip: macro-tiled 512x512 -> 262144 B, align 65536
    out2 = _ProbeTexture()
    rc = dll.gnm_probe_texture2(b"bc3", 1, 500, 500, 1, 14, 0, 0, ctypes.byref(out2))
    assert rc == 0 and out2.size == 262144 and out2.align == 65536 and out2.pitch == 512, (
        rc, out2.size, out2.align, out2.pitch)
    print("self-test: OK (bc7 940x164 tm13 size=184320 desc[0..3]=%08x %08x %08x %08x; "
          "bc3 500x500 tm14 size=262144 align=65536)" % tuple(out.desc[:4]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    default_src = os.environ.get("OPENGNM_DIR", r"C:\dgps4-cache\tools\opengnm")
    ap.add_argument("--opengnm", default=default_src, help="pinned OpenGNM checkout")
    ap.add_argument("--out-dir", default=str(Path(__file__).resolve().parents[3] / "build" / "texture_probe"))
    ap.add_argument("--gcc", default=None, help="MinGW-w64 gcc path")
    ap.add_argument("--allow-unpinned", action="store_true",
                    help="allow a surface.c that has the pinned hash even if git HEAD differs")
    ap.add_argument("--no-self-test", action="store_true")
    args = ap.parse_args(argv)
    gcc = find_gcc(args.gcc)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    dll = build(Path(args.opengnm), out_dir, gcc, args.allow_unpinned)
    if not args.no_self_test:
        self_test(dll)
    return 0


if __name__ == "__main__":
    sys.exit(main())
