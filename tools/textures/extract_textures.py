#!/usr/bin/env python3
"""Reproducible texture extraction pipeline for Drunken Goddess Reflux (PS4 port, task e01).

Mounts the original Windows UE5 IoStore containers with the C# TextureExtractor
(tools/textures/TextureExtractor), decodes every cooked UTexture asset to PNG under
C:\\dgps4-cache\\analysis\\textures (never committed), and writes a deterministic
texture_inventory.json that is synced into repo/analysis/textures/.

Usage (from the repo root):
    python tools/textures/extract_textures.py                  # full extraction + sync inventory
    python tools/textures/extract_textures.py --limit 8 --out C:\\temp\\tex-smoke
    python tools/textures/extract_textures.py --verify-only    # verify files vs inventory

Requirements:
    * .NET 10 SDK (dotnet on PATH)
    * Python 3.10+ (stdlib only)
    * Original game cache populated by bin/ps4-fetch.py ensure (C:\\dgps4-cache\\original)
    * oodle-data-shared.dll from OodleUE: downloaded automatically into
      C:\\dgps4-cache\\tools\\oodle and verified by SHA-256 when missing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

OODLE_RELEASE = "2026-06-04-1357"
OODLE_ZIP_URL = (
    f"https://github.com/WorkingRobot/OodleUE/releases/download/{OODLE_RELEASE}/clang-cl-x64-release.zip"
)
OODLE_ZIP_ENTRY = "bin/oodle-data-shared.dll"
OODLE_ZIP_SHA256 = "37f816a3e8f5a65a11f6defc8c28c0508287602767741ba4803c6a21a62a877b"
OODLE_DLL_SHA256 = "cba19529d0a3b5ec9c630e95652af01e123ae29a34a8a5f7507f5bcf23d9e82b"

PROJECT_NAME = "PUKEY_GODDESS_SHOT_TRICK"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
CSPROJ = SCRIPT_DIR / "TextureExtractor" / "TextureExtractor.csproj"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_oodle(dll_path: Path, refresh: bool = False) -> None:
    """Ensure a verified oodle-data-shared.dll exists at dll_path."""
    if dll_path.exists() and not refresh:
        actual = sha256_file(dll_path)
        if actual == OODLE_DLL_SHA256:
            print(f"[deps] Oodle OK: {dll_path} (sha256 {actual})")
            return
        raise RuntimeError(
            f"Existing Oodle DLL has unexpected SHA-256 {actual} (expected {OODLE_DLL_SHA256}): {dll_path}. "
            "Re-run with --refresh-oodle to download a verified copy."
        )

    print(f"[deps] Downloading {OODLE_ZIP_URL}")
    dll_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dgps4-oodle-") as tmp:
        zip_path = Path(tmp) / "clang-cl-x64-release.zip"
        request = urllib.request.Request(OODLE_ZIP_URL, headers={"User-Agent": "dgps4-texture-pipeline/1.0"})
        with urllib.request.urlopen(request, timeout=180) as response, zip_path.open("wb") as out:
            shutil.copyfileobj(response, out)
        zip_sha = sha256_file(zip_path)
        print(f"[deps] Downloaded {zip_path.stat().st_size} bytes; zip sha256 {zip_sha}")
        if zip_sha != OODLE_ZIP_SHA256:
            raise RuntimeError(f"Downloaded Oodle zip SHA-256 mismatch: {zip_sha} != {OODLE_ZIP_SHA256}")
        with zipfile.ZipFile(zip_path) as archive:
            names = archive.namelist()
            entry = OODLE_ZIP_ENTRY if OODLE_ZIP_ENTRY in names else next(
                (n for n in names if n.replace("\\", "/").endswith("oodle-data-shared.dll")), None
            )
            if entry is None:
                raise RuntimeError(f"oodle-data-shared.dll not found in archive members: {names}")
            data = archive.read(entry)
        actual = sha256_bytes(data)
        if actual != OODLE_DLL_SHA256:
            raise RuntimeError(f"Downloaded Oodle DLL SHA-256 mismatch: {actual} != {OODLE_DLL_SHA256}")
        tmp_target = dll_path.with_suffix(".dll.tmp")
        tmp_target.write_bytes(data)
        tmp_target.replace(dll_path)
    print(f"[deps] Oodle ready: {dll_path} (sha256 {OODLE_DLL_SHA256})")


def build_extractor(config: str) -> None:
    """Build the C# extractor (incremental restore/build)."""
    if shutil.which("dotnet") is None:
        raise RuntimeError("dotnet SDK not found on PATH (requires .NET 10 SDK)")
    cmd = ["dotnet", "build", str(CSPROJ), "-c", config, "--nologo", "-v", "minimal"]
    print("[build] " + " ".join(cmd))
    subprocess.run(cmd, check=True)


def run_extractor(config: str, extractor_args: list[str]) -> int:
    cmd = [
        "dotnet",
        "run",
        "--project",
        str(CSPROJ),
        "-c",
        config,
        "--no-build",
        "--no-launch-profile",
        "--",
        *extractor_args,
    ]
    print("[run] " + " ".join(cmd))
    completed = subprocess.run(cmd)
    return completed.returncode


def verify_inventory(inventory_path: Path, out_dir: Path) -> int:
    """Verify inventory self-consistency plus every PNG file hash, size and IHDR dimensions."""
    if not inventory_path.exists():
        print(f"VERIFY FAIL: inventory not found: {inventory_path}", file=sys.stderr)
        return 1

    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    textures = inventory.get("textures", [])
    summary = inventory.get("summary", {})

    if inventory.get("schema") != "dgps4.textures.inventory.v1":
        errors.append(f"unexpected schema: {inventory.get('schema')!r}")

    status_counts = Counter(entry.get("status") for entry in textures)
    expected_counts = {
        "texture_assets": len(textures),
        "extracted": status_counts.get("extracted", 0),
        "skipped": status_counts.get("skipped", 0),
        "failed": status_counts.get("failed", 0),
    }
    for key, expected in expected_counts.items():
        if summary.get(key) != expected:
            errors.append(f"summary.{key}={summary.get(key)} != computed {expected}")

    by_asset_class: Counter[str] = Counter()
    by_root: Counter[str] = Counter()
    by_container_format: Counter[str] = Counter()
    by_decoded_pixel_format: Counter[str] = Counter()
    by_size_category: Counter[str] = Counter()
    files_total = 0
    bytes_total = 0
    referenced_files: set[str] = set()

    for entry in textures:
        asset_path = entry.get("asset_path", "")
        asset_class = entry.get("asset_class", "")
        if asset_class:
            by_asset_class[asset_class] += 1
        parts = [p for p in asset_path.split("/") if p]
        if parts:
            by_root[parts[0]] += 1

        status = entry.get("status")
        converted = entry.get("converted_files") or []
        if status != "extracted":
            if converted:
                errors.append(f"{asset_path}: non-extracted entry has converted_files")
            if status == "failed" and not entry.get("error"):
                errors.append(f"{asset_path}: failed entry has no error message")
            continue

        if not converted:
            errors.append(f"{asset_path}: extracted entry has no converted_files")
            continue
        if entry.get("size_category"):
            by_size_category[entry["size_category"]] += 1
        else:
            errors.append(f"{asset_path}: extracted entry has no size_category")
        if entry.get("container_format"):
            by_container_format[entry["container_format"]] += 1
        if entry.get("decoded_pixel_format"):
            by_decoded_pixel_format[entry["decoded_pixel_format"]] += 1

        first = converted[0]
        if entry.get("converted_filename") != first.get("filename"):
            errors.append(f"{asset_path}: converted_filename != converted_files[0].filename")
        if entry.get("sha256") != first.get("sha256"):
            errors.append(f"{asset_path}: sha256 != converted_files[0].sha256")
        if entry.get("converted_bytes") != first.get("bytes"):
            errors.append(f"{asset_path}: converted_bytes != converted_files[0].bytes")

        for item in converted:
            rel = item.get("filename", "")
            referenced_files.add(rel)
            files_total += 1
            bytes_total += int(item.get("bytes", 0))
            path = out_dir / Path(rel)
            if not path.is_file():
                errors.append(f"{rel}: missing output file")
                continue
            data = path.read_bytes()
            if len(data) != item.get("bytes"):
                errors.append(f"{rel}: size {len(data)} != inventory {item.get('bytes')}")
            actual_hash = sha256_bytes(data)
            if actual_hash != item.get("sha256"):
                errors.append(f"{rel}: sha256 {actual_hash} != inventory {item.get('sha256')}")
            if len(data) < 33 or data[:8] != PNG_SIGNATURE or data[12:16] != b"IHDR":
                errors.append(f"{rel}: not a valid PNG signature/IHDR header")
                continue
            width, height = struct.unpack(">II", data[16:24])
            if (width, height) != (item.get("width"), item.get("height")):
                errors.append(
                    f"{rel}: IHDR {width}x{height} != inventory {item.get('width')}x{item.get('height')}"
                )
            if data[-8:-4] != b"IEND":
                errors.append(f"{rel}: missing PNG IEND chunk")
            # Every extracted entry has non-zero logical dimensions.
            if entry.get("width") is None or entry.get("height") is None:
                errors.append(f"{asset_path}: missing logical width/height")

    if summary.get("output_files") != files_total:
        errors.append(f"summary.output_files={summary.get('output_files')} != computed {files_total}")
    if summary.get("output_bytes") != bytes_total:
        errors.append(f"summary.output_bytes={summary.get('output_bytes')} != computed {bytes_total}")

    for key, computed in (
        ("by_asset_class", by_asset_class),
        ("by_root", by_root),
        ("by_container_format", by_container_format),
        ("by_decoded_pixel_format", by_decoded_pixel_format),
        ("by_size_category", by_size_category),
    ):
        actual = summary.get(key, {})
        wanted = dict(sorted(computed.items()))
        if actual != wanted:
            errors.append(f"summary.{key} mismatch: inventory={actual} computed={wanted}")

    # Full runs must have a 1:1 mapping between inventory files and PNG files on disk.
    if not summary.get("partial", False):
        disk_pngs = {p.relative_to(out_dir).as_posix() for p in out_dir.rglob("*.png")}
        extra_on_disk = sorted(disk_pngs - referenced_files)
        missing_on_disk = sorted(referenced_files - disk_pngs)
        if extra_on_disk:
            errors.append(f"{len(extra_on_disk)} PNG files on disk are not in the inventory (first: {extra_on_disk[0]})")
        if missing_on_disk:
            errors.append(f"{len(missing_on_disk)} inventory files missing on disk (first: {missing_on_disk[0]})")

    if errors:
        print(f"VERIFY FAIL: {len(errors)} problem(s)", file=sys.stderr)
        for problem in errors[:30]:
            print("  - " + problem, file=sys.stderr)
        return 1

    print(
        f"VERIFY OK: inventory={inventory_path} out={out_dir} "
        f"textures={len(textures)} extracted={expected_counts['extracted']} "
        f"skipped={expected_counts['skipped']} failed={expected_counts['failed']} "
        f"png_files={files_total} bytes={bytes_total}"
    )
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    default_cache = Path(os.environ.get("DG_CACHE_ROOT", r"C:\dgps4-cache"))
    parser = argparse.ArgumentParser(
        description="Extract Drunken Goddess Reflux UE5 IoStore textures to PNG (task e01).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--cache-root", type=Path, default=default_cache, help="cache root (original/, tools/, analysis/)")
    parser.add_argument("--paks", type=Path, help="directory with .utoc/.ucas/.pak (default: <cache>/original/<project>/Content/Paks)")
    parser.add_argument("--exe", type=Path, help="shipping executable for usmap generation (default: under <cache>/original)")
    parser.add_argument("--oodle-dll", type=Path, help="oodle-data-shared.dll path (default: <cache>/tools/oodle/oodle-data-shared.dll)")
    parser.add_argument("--usmap", type=Path, help="CUE4Parse usmap cache (default: <cache>/tools/usmap/game.usmap)")
    parser.add_argument("--out", type=Path, help="output directory for PNG files (default: <cache>/analysis/textures)")
    parser.add_argument("--inventory", type=Path, help="inventory JSON path (default: <out>/texture_inventory.json)")
    parser.add_argument(
        "--repo-inventory",
        type=Path,
        default=REPO_ROOT / "analysis" / "textures" / "texture_inventory.json",
        help="committed inventory location synced after a full run",
    )
    parser.add_argument("--project", default=PROJECT_NAME, help="Unreal project folder name")
    parser.add_argument("--limit", type=int, help="extract only N matching texture exports (partial run)")
    parser.add_argument("--filter", help="only extract assets whose path contains this text (partial run)")
    parser.add_argument("--keep", action="store_true", help="do not clean <out> before a full run")
    parser.add_argument("--no-sync-inventory", action="store_true", help="do not copy full inventory to repo")
    parser.add_argument("--force-sync", action="store_true", help="copy even a partial inventory to repo")
    parser.add_argument("--refresh-usmap", action="store_true", help="delete cached usmap so the extractor regenerates it")
    parser.add_argument("--refresh-oodle", action="store_true", help="re-download the Oodle DLL even if present")
    parser.add_argument("--config", default="Release", choices=["Release", "Debug"], help="dotnet build configuration")
    parser.add_argument("--ensure-deps", action="store_true", help="ensure Oodle DLL + build extractor, then exit")
    parser.add_argument("--verify-only", action="store_true", help="verify an existing inventory + PNG files and exit")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    cache_root: Path = args.cache_root
    project_root = cache_root / "original" / PROJECT_NAME
    paks = args.paks or (project_root / "Content" / "Paks")
    exe = args.exe or (project_root / "Binaries" / "Win64" / f"{PROJECT_NAME}-Win64-Shipping.exe")
    oodle_dll = args.oodle_dll or (cache_root / "tools" / "oodle" / "oodle-data-shared.dll")
    usmap = args.usmap or (cache_root / "tools" / "usmap" / "game.usmap")
    out_dir = args.out or (cache_root / "analysis" / "textures")

    if args.verify_only:
        inventory = args.inventory
        if inventory is None:
            candidate = out_dir / "texture_inventory.json"
            inventory = candidate if candidate.exists() else args.repo_inventory
        return verify_inventory(inventory, out_dir)

    partial = bool(args.limit is not None or args.filter)
    inventory = args.inventory or (
        out_dir / ("texture_inventory.partial.json" if partial else "texture_inventory.json")
    )

    try:
        ensure_oodle(oodle_dll, refresh=args.refresh_oodle)
        build_extractor(args.config)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.ensure_deps:
        print("[deps] Oodle DLL and TextureExtractor build are ready.")
        return 0

    if not paks.is_dir():
        print(f"ERROR: Paks directory not found: {paks} (run bin/ps4-fetch.py ensure first)", file=sys.stderr)
        return 1
    if not usmap.exists() and not exe.is_file():
        print(f"ERROR: usmap missing and shipping executable not found: {exe}", file=sys.stderr)
        return 1
    if args.refresh_usmap and usmap.exists():
        usmap.unlink()
        print(f"[pipeline] removed cached usmap: {usmap}")

    extractor_args = [
        "--paks", str(paks),
        "--out", str(out_dir),
        "--oodle", str(oodle_dll),
        "--usmap", str(usmap),
        "--exe", str(exe),
        "--inventory", str(inventory),
        "--project", args.project,
    ]
    if args.limit is not None:
        extractor_args += ["--limit", str(args.limit)]
    if args.filter:
        extractor_args += ["--filter", args.filter]
    if not partial and not args.keep:
        extractor_args.append("--clean")

    print(f"[pipeline] paks={paks}")
    print(f"[pipeline] out={out_dir} inventory={inventory} partial={partial}")
    exit_code = run_extractor(args.config, extractor_args)
    if exit_code != 0:
        print(f"ERROR: TextureExtractor exited with code {exit_code}", file=sys.stderr)
        return exit_code

    if not inventory.is_file():
        print(f"ERROR: extractor did not write inventory: {inventory}", file=sys.stderr)
        return 1
    inv = json.loads(inventory.read_text(encoding="utf-8"))
    summary = inv.get("summary", {})
    print(
        "[pipeline] summary: "
        f"textures={summary.get('texture_assets')} extracted={summary.get('extracted')} "
        f"skipped={summary.get('skipped')} failed={summary.get('failed')} "
        f"output_files={summary.get('output_files')} output_bytes={summary.get('output_bytes')}"
    )
    print("[pipeline] by_container_format=" + json.dumps(summary.get("by_container_format", {})))
    print("[pipeline] by_size_category=" + json.dumps(summary.get("by_size_category", {})))

    if not partial or args.force_sync:
        args.repo_inventory.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(inventory, args.repo_inventory)
        print(f"[pipeline] synced inventory -> {args.repo_inventory}")
    elif not args.no_sync_inventory:
        print("[pipeline] partial run: repo inventory not modified (use --force-sync to override)")

    verify_code = verify_inventory(inventory, out_dir)
    return verify_code


if __name__ == "__main__":
    sys.exit(main())
