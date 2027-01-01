"""Prove clean rebuild content-equivalence / byte-identical canonical reproduction.

Creates a scratch staging tree (hardlinks, except eboot.bin = canonical create-fself
output 38ff5b9e), a copy of out_final/pkg.gp4 with canonical volume_ts, then runs
PkgTool.Core pkg_build and checks whether it reproduces canonical PKG c1d9a22a byte-for-byte.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"C:\dgps4-a22\work\p93")
STAGE = ROOT / "build_final" / "package-work" / "stage"
STAGE_REPRO = ROOT / "build_final" / "stage_repro"
SCRATCH = ROOT / "repro_canon"
CANON_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
PKGTOOL = ROOT / "openorbis" / "OpenOrbis" / "PS4Toolchain" / "bin" / "windows" / "PkgTool.Core.exe"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    # 1. gp4 with canonical volume_ts
    gp4 = (ROOT / "out_final" / "pkg.gp4").read_bytes()
    assert b"<volume_ts>2027-01-01 00:54:22</volume_ts>" in gp4
    gp4_canon = gp4.replace(
        b"<volume_ts>2027-01-01 00:54:22</volume_ts>",
        b"<volume_ts>2027-01-01 00:27:40</volume_ts>",
    )
    can_gp4 = (ROOT / "can_a44_pkg.gp4").read_bytes()
    print("gp4_equal_canonical:", gp4_canon == can_gp4, "sha256:", hashlib.sha256(gp4_canon).hexdigest(), flush=True)

    # 2. scratch staging via hardlinks, canonical eboot.bin
    if STAGE_REPRO.exists():
        shutil.rmtree(STAGE_REPRO)
    STAGE_REPRO.mkdir(parents=True)
    nlink = ncopy = 0
    for p in STAGE.rglob("*"):
        if p.is_dir():
            continue
        rel = p.relative_to(STAGE)
        dst = STAGE_REPRO / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if rel.as_posix() == "eboot.bin":
            shutil.copyfile(ROOT / "fself_test" / "can_path" / "eboot.bin", dst)
            ncopy += 1
        else:
            os.link(p, dst)
            nlink += 1
    print(f"stage_repro: hardlinks={nlink} copies={ncopy}", flush=True)
    print("eboot sha256:", sha256(STAGE_REPRO / "eboot.bin"), flush=True)

    # 3. build
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH)
    (SCRATCH / "out").mkdir(parents=True)
    gp4_path = STAGE_REPRO / "pkg.gp4"
    gp4_path.write_bytes(gp4_canon)
    env = os.environ.copy()
    env["DOTNET_ROLL_FORWARD"] = "Major"
    env["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = "1"
    t0 = time.time()
    r = subprocess.run(
        [str(PKGTOOL), "pkg_build", str(gp4_path), str(SCRATCH / "out")],
        cwd=str(STAGE_REPRO), env=env, capture_output=True, text=True,
    )
    print(f"pkg_build rc={r.returncode} secs={time.time()-t0:.1f}", flush=True)
    print((r.stdout or "")[-600:], flush=True)
    if r.returncode != 0:
        print("STDERR", (r.stderr or "")[-800:], flush=True)
        return 1
    pkgs = list((SCRATCH / "out").glob("*.pkg"))
    if not pkgs:
        print("no pkg produced")
        return 1
    pkg = pkgs[0]
    h = sha256(pkg)
    print("REPRO_PKG:", pkg.name, pkg.stat().st_size, h, flush=True)
    print("BYTE_IDENTICAL_TO_CANONICAL:", h == CANON_PKG_SHA and pkg.stat().st_size == 2784952320, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
