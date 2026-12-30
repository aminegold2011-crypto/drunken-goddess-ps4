#!/usr/bin/env python3
"""Build and run the e05 model probe (inventory + extraction) for the original UE5.8 build.

The probe reads the original game cache in C:\\dgps4-cache\\original (never modified),
writes derived outputs to C:\\dgps4-cache\\analysis\\models (not git) and writes the
committed inventory JSON to analysis/models/model_inventory.json.

The C# project is copied to a temp build directory and built there so the repository
never receives bin/obj outputs or native DLLs.

Examples:
  python tools/e05_models/run_e05_models.py --mode all
  python tools/e05_models/run_e05_models.py --mode inventory
  python tools/e05_models/run_e05_models.py --mode all --sample 3
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

CUE4PARSE_VERSION = "1.2.2.202612"
OODLE_ZIP_NAME = "clang-cl-x64-release.zip"
OODLE_ZIP_URL = "https://github.com/WorkingRobot/OodleUE/releases/download/2026-06-04-1357/" + OODLE_ZIP_NAME
OODLE_ZIP_SHA256 = "37f816a3e8f5a65a11f6defc8c28c0508287602767741ba4803c6a21a62a877b"
OODLE_DLL_SHA256 = "cba19529d0a3b5ec9c630e95652af01e123ae29a34a8a5f7507f5bcf23d9e82b"
DEFAULT_ORIGINAL = r"C:\dgps4-cache\original"
DEFAULT_CACHE_OUT = r"C:\dgps4-cache\analysis\models"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url, dest):
    print("[e05] downloading %s" % url)
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "dgps4-e05-models"})
    part = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=120) as r, open(part, "wb") as f:
        shutil.copyfileobj(r, f, 1024 * 1024)
    part.replace(dest)


def ensure_oodle(build_dir, explicit):
    if explicit:
        p = Path(explicit).resolve()
        if not p.is_file():
            raise SystemExit("[e05] --oodle-dll not found: %s" % p)
        got = sha256_file(p)
        if got != OODLE_DLL_SHA256:
            raise SystemExit("[e05] --oodle-dll sha256 mismatch: %s (expected %s)" % (got, OODLE_DLL_SHA256))
        print("[e05] using oodle dll %s sha256=%s" % (p, got))
        return p
    odir = build_dir / "oodle-2.9.16"
    dll = odir / "oodle-data-shared.dll"
    if dll.is_file() and sha256_file(dll) == OODLE_DLL_SHA256:
        return dll
    zp = odir / OODLE_ZIP_NAME
    if not (zp.is_file() and sha256_file(zp) == OODLE_ZIP_SHA256):
        download(OODLE_ZIP_URL, zp)
        got = sha256_file(zp)
        if got != OODLE_ZIP_SHA256:
            raise SystemExit("[e05] oodle zip sha256 mismatch: %s (expected %s)" % (got, OODLE_ZIP_SHA256))
    odir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zp) as z:
        data = z.read("bin/oodle-data-shared.dll")
    dll.write_bytes(data)
    got = sha256_file(dll)
    if got != OODLE_DLL_SHA256:
        raise SystemExit("[e05] extracted oodle dll sha256 mismatch: %s" % got)
    print("[e05] oodle dll ready: %s sha256=%s" % (dll, got))
    return dll


def main():
    repo_root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description="e05 model probe: inventory and extract UE5.8 non-texture 3D assets")
    ap.add_argument("--original", default=DEFAULT_ORIGINAL, help="original game cache directory")
    ap.add_argument("--cache-out", default=DEFAULT_CACHE_OUT, help="derived output directory (outside git)")
    ap.add_argument("--inventory", default=str(repo_root / "analysis" / "models" / "model_inventory.json"),
                    help="inventory JSON output path")
    ap.add_argument("--manifest", default=None, help="extraction manifest path (default: <cache-out>/extraction_manifest.json)")
    ap.add_argument("--build-dir", default=None, help="temp build directory (default: <temp>/dgps4-e05-models)")
    ap.add_argument("--mode", choices=["all", "inventory"], default="all",
                    help="all = inventory + extraction; inventory = metadata only (merges existing manifest if present)")
    ap.add_argument("--oodle-dll", default=None, help="existing oodle-data-shared.dll (verified against pinned sha256)")
    ap.add_argument("--paks", default=None, help="override Paks directory")
    ap.add_argument("--exe", default=None, help="override shipping executable used for usmap generation")
    ap.add_argument("--regenerate-usmap", action="store_true", help="regenerate usmap even if cached")
    ap.add_argument("--sample", type=int, default=0, help="smoke mode: only convert the first N assets per kind (0 = all)")
    args = ap.parse_args()

    original = Path(args.original).resolve()
    paks = Path(args.paks).resolve() if args.paks else original / "PUKEY_GODDESS_SHOT_TRICK" / "Content" / "Paks"
    exe = Path(args.exe).resolve() if args.exe else original / "PUKEY_GODDESS_SHOT_TRICK" / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    cache_out = Path(args.cache_out).resolve()
    inventory = Path(args.inventory).resolve()
    manifest = Path(args.manifest).resolve() if args.manifest else cache_out / "extraction_manifest.json"
    build_dir = Path(args.build_dir).resolve() if args.build_dir else Path(tempfile.gettempdir()) / "dgps4-e05-models"

    if not paks.is_dir():
        raise SystemExit("[e05] paks directory not found: %s (run bin\\ps4-fetch.py ensure first)" % paks)
    if not exe.is_file():
        raise SystemExit("[e05] shipping executable not found: %s" % exe)
    if not (paks / "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc").is_file():
        raise SystemExit("[e05] missing IoStore .utoc in %s" % paks)
    build_dir.mkdir(parents=True, exist_ok=True)
    cache_out.mkdir(parents=True, exist_ok=True)
    inventory.parent.mkdir(parents=True, exist_ok=True)

    print("[e05] tool: CUE4Parse/%s net10.0 EGame.GAME_UE5_8" % CUE4PARSE_VERSION)
    print("[e05] paks: %s" % paks)
    print("[e05] cache-out: %s" % cache_out)
    print("[e05] inventory: %s" % inventory)
    print("[e05] build-dir: %s" % build_dir)

    oodle = ensure_oodle(build_dir, args.oodle_dll)
    usmap = build_dir / "game.usmap"
    gen_usmap = args.regenerate_usmap or not usmap.is_file()

    # Mirror C# sources to the temp build directory and build there.
    src_dir = Path(__file__).resolve().parent / "src"
    proj_dir = build_dir / "src"
    bin_dir = build_dir / "bin"
    if proj_dir.exists():
        shutil.rmtree(proj_dir)
    shutil.copytree(src_dir, proj_dir)
    print("[e05] building probe in %s" % build_dir)
    build_cmd = ["dotnet", "build", str(proj_dir / "ModelProbe.csproj"), "-c", "Release", "-o", str(bin_dir),
                 "--nologo", "-v", "minimal", "-p:NuGetAudit=false"]
    b = subprocess.run(build_cmd, cwd=str(build_dir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if b.returncode != 0:
        sys.stdout.write(b.stdout)
        raise SystemExit("[e05] dotnet build failed (%d)" % b.returncode)
    for line in b.stdout.splitlines():
        if "warning" in line.lower() or "error" in line.lower():
            print("[e05] build: " + line)
    print("[e05] build ok")

    run_cmd = ["dotnet", str(bin_dir / "ModelProbe.dll"),
               "--paks", str(paks), "--exe", str(exe), "--usmap", str(usmap), "--oodle", str(oodle),
               "--out", str(cache_out), "--inventory", str(inventory), "--manifest", str(manifest),
               "--mode", args.mode]
    if gen_usmap:
        run_cmd.append("--generate-usmap")
    if args.sample > 0:
        run_cmd += ["--sample", str(args.sample)]
    # cwd=build_dir so ZlibHelper extracts zlib-ng2.dll into the temp dir, never into the repo.
    proc = subprocess.run(run_cmd, cwd=str(build_dir))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
