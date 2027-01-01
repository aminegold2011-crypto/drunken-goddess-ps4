#!/usr/bin/env python3
"""Reproducible extraction toolchain wrapper for the original Drunken Goddess Reflux build.

This script is stdlib-only (Python 3.10+) and supports Windows x86_64 and Linux x86_64.
It pins two open-source CLI tools, verifies their SHA-256 checksums, and drives them to:

  1. list packages/chunks in the shipped .pak and IoStore (.utoc/.ucas) containers;
  2. extract loose non-package files (pak entries + loose original-tree files);
  3. extract cooked assets (raw IoStore chunks and legacy-format packages where supported);
  4. report tool versions and checksums for tools and original containers.

All extracted output is written outside the git repository (default: C:\\dgps4-cache\\extracted\\ue5).
See tools/ue5/README.md for the full command reference and observed limitations.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

WRAPPER_VERSION = "1.0.0"
SCHEMA_VERSION = 1
GAME = "PUKEY_GODDESS_SHOT_TRICK"
REPO_ROOT = Path(__file__).resolve().parents[2]

# Container-relative paths inside the original cache root.
PAK_REL = f"{GAME}/Content/Paks/{GAME}-Windows.pak"
MAIN_UTOC_REL = f"{GAME}/Content/Paks/{GAME}-Windows.utoc"
MAIN_UCAS_REL = f"{GAME}/Content/Paks/{GAME}-Windows.ucas"
GLOBAL_UTOC_REL = f"{GAME}/Content/Paks/global.utoc"
GLOBAL_UCAS_REL = f"{GAME}/Content/Paks/global.ucas"
EXE_REL = f"{GAME}/Binaries/Win64/{GAME}-Win64-Shipping.exe"

ORIGINAL_TRACKED = (
    ("main_pak", PAK_REL),
    ("main_ucas", MAIN_UCAS_REL),
    ("main_utoc", MAIN_UTOC_REL),
    ("global_ucas", GLOBAL_UCAS_REL),
    ("global_utoc", GLOBAL_UTOC_REL),
    ("shipping_exe", EXE_REL),
)

# Pinned tool releases. SHA-256 values are from the upstream release checksums
# (v0.2.3-sha256.sum / v0.1.5-sha256.sum) and from the extracted binaries in those archives.
TOOLS = {
    "repak": {
        "version": "0.2.3",
        "tag": "v0.2.3",
        "repo": "trumank/repak",
        "license": "MIT OR Apache-2.0",
        "install_dir": "repak-v0.2.3",
        "assets": {
            "windows-x86_64": {
                "file": "repak_cli-x86_64-pc-windows-msvc.zip",
                "archive": "zip",
                "size": 2022374,
                "sha256": "6720d602144d75df477a99d5bedb6ea780997546afc335901d4937cafeaa73fa",
                "binary": "repak.exe",
                "binary_size": 4541952,
                "binary_sha256": "fcd538e5994b9bb833622d425ae346f4e0692f02d4b0025114a559f9b6286022",
                "runtime_lib_globs": ["oo2core*.dll"],
            },
            "linux-x86_64": {
                "file": "repak_cli-x86_64-unknown-linux-gnu.tar.xz",
                "archive": "tar.xz",
                "size": 1838060,
                "sha256": "933bdb8e26f34e8fd70ea50201efca39df041de58aa83b1cd6eb83da124a2046",
                "binary": "repak",
                "binary_size": 5901808,
                "binary_sha256": "fce30661c951ce56fd2507a44a1e03637e3ea06a1b7cc8035bd62c0b37dd9457",
                "runtime_lib_globs": ["*oo2core*.so*", "liboo2core*"],
            },
        },
    },
    "retoc": {
        "version": "0.1.5",
        "tag": "v0.1.5",
        "repo": "trumank/retoc",
        "license": "MIT",
        "install_dir": "retoc-v0.1.5",
        "assets": {
            "windows-x86_64": {
                "file": "retoc_cli-x86_64-pc-windows-msvc.zip",
                "archive": "zip",
                "size": 2854438,
                "sha256": "cc036b06ad3bdcf7003690b00d82719980c374e48a95bf0654f9959148d263aa",
                "binary": "retoc.exe",
                "binary_size": 7097344,
                "binary_sha256": "a145f3557ec60b163ed1b78b2f380232d2753fa30350c8013c98e171db3ae7e7",
                "runtime_lib_globs": ["oo2core*.dll"],
            },
            "linux-x86_64": {
                "file": "retoc_cli-x86_64-unknown-linux-gnu.tar.xz",
                "archive": "tar.xz",
                "size": 16457584,
                "sha256": "3c309a4aea0c6d0a5c6ee31b1d1b32768eb86ac67e3a1890d677eabe6ce26b36",
                "binary": "retoc",
                "binary_size": 96565120,
                "binary_sha256": "aa649cd8751a212ee946fa9c27f883770a9d67ca8d5f0b0c76ad856f44cf5eab",
                "runtime_lib_globs": ["*oo2core*.so*", "liboo2core*"],
            },
        },
    },
}

RETOC_VERSIONS = [
    "UE4_25", "UE4_26", "UE4_27",
    "UE5_0", "UE5_1", "UE5_2", "UE5_3", "UE5_4", "UE5_5", "UE5_6", "UE5_7",
]
CONTAINER_SUFFIXES = {".pak", ".ucas", ".utoc"}


class WrapperError(RuntimeError):
    """Expected, user-facing failure."""


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(1024 * 1024)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def fmt_count(n: int) -> str:
    return f"{n:,}"


def platform_key() -> str:
    machine = platform.machine().lower()
    if machine in ("amd64", "x86_64", "x64"):
        if sys.platform == "win32":
            return "windows-x86_64"
        if sys.platform.startswith("linux"):
            return "linux-x86_64"
    raise WrapperError(
        f"unsupported platform {sys.platform}/{platform.machine()}; "
        "pinned assets exist only for windows-x86_64 and linux-x86_64"
    )


def release_url(spec: dict, asset: dict) -> str:
    return f"https://github.com/{spec['repo']}/releases/download/{spec['tag']}/{asset['file']}"


def resolve_tools_dir(args: argparse.Namespace) -> Path:
    raw = getattr(args, "tools_dir", None) or os.environ.get("DG_UE5_TOOLS")
    if raw:
        return Path(raw).expanduser().resolve()
    if os.name == "nt" and Path("C:/dgps4-cache").is_dir():
        return Path("C:/dgps4-cache/tools/ue5")
    return (Path.home() / ".cache" / "dgps4" / "ue5-tools").resolve()


def resolve_downloads_dir(args: argparse.Namespace, tools_dir: Path) -> Path:
    raw = getattr(args, "downloads_dir", None)
    if raw:
        return Path(raw).expanduser().resolve()
    return tools_dir / "downloads"


def resolve_original_dir(args: argparse.Namespace) -> Path:
    raw = getattr(args, "original", None) or os.environ.get("DG_ORIGINAL_DIR")
    if raw:
        return Path(raw).expanduser().resolve()
    fallback = (
        Path("C:/dgps4-cache/original")
        if os.name == "nt"
        else (Path.home() / "dgps4-cache" / "original")
    )
    candidates = [fallback, REPO_ROOT.parent / "original"]
    for cand in candidates:
        if cand.is_dir():
            return cand.resolve()
    return fallback


def default_out_root() -> Path:
    env = os.environ.get("DG_UE5_EXTRACTED")
    if env:
        return Path(env).expanduser().resolve()
    if os.name == "nt" and Path("C:/dgps4-cache").is_dir():
        return Path("C:/dgps4-cache/extracted/ue5")
    return (Path.cwd() / "dgps4-extracted").resolve()


def ensure_outside_repo(path: Path, what: str = "output") -> Path:
    resolved = path.expanduser().resolve()
    if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
        raise WrapperError(
            f"refusing to write {what} inside the git repository ({resolved}); "
            "use a cache/output path outside repo/, e.g. C:\\dgps4-cache\\extracted\\ue5"
        )
    return resolved


def prepare_out_dir(path: Path, force: bool) -> Path:
    resolved = ensure_outside_repo(path, "extraction output")
    if len(resolved.parts) < 3 or resolved == Path(resolved.anchor):
        raise WrapperError(f"refusing to use unsafe output directory: {resolved}")
    if resolved.exists():
        if not resolved.is_dir():
            raise WrapperError(f"output path exists and is not a directory: {resolved}")
        if any(resolved.iterdir()):
            if not force:
                raise WrapperError(
                    f"output directory is not empty: {resolved} "
                    "(re-run with --force to replace it)"
                )
            shutil.rmtree(resolved)
            resolved.mkdir(parents=True, exist_ok=True)
    else:
        resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=2, sort_keys=True, ensure_ascii=True)
        fh.write("\n")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def tail_lines(text: str, count: int = 6) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return "\n".join(lines[-count:])


def print_tail(text: str, count: int = 4) -> None:
    tail = tail_lines(text, count)
    if tail:
        print(tail)


# --------------------------------------------------------------------------- #
# Tool management
# --------------------------------------------------------------------------- #

def tool_asset(name: str) -> dict:
    return TOOLS[name]["assets"][platform_key()]


def resolve_tool(args: argparse.Namespace, name: str, require: bool = True) -> Path:
    override = getattr(args, f"{name}_bin", None)
    if override:
        path = Path(override).expanduser().resolve()
        if require and not path.is_file():
            raise WrapperError(f"--{name}-bin does not exist: {path}")
        return path
    tools_dir = resolve_tools_dir(args)
    asset = tool_asset(name)
    path = tools_dir / TOOLS[name]["install_dir"] / asset["binary"]
    if require and not path.is_file():
        raise WrapperError(
            f"missing {name} binary at {path}; run: "
            "python tools/ue5/extract_original.py fetch-tools"
        )
    return path


def run_tool(
    exe: Path,
    args: list,
    *,
    check: bool = True,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess:
    cmd = [str(exe)] + [str(a) for a in args]
    proc = subprocess.run(
        cmd,
        cwd=str(cwd or exe.parent),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        combined = "\n".join(x for x in (proc.stdout.strip(), proc.stderr.strip()) if x)
        raise WrapperError(
            f"command failed (exit {proc.returncode}): {subprocess.list2cmdline(cmd)}\n"
            f"{tail_lines(combined, 12)}"
        )
    return proc


def _safe_join(dest: Path, rel: str) -> Path:
    rel = rel.replace("\\", "/")
    if not rel or rel.startswith("/") or (len(rel) > 1 and rel[1] == ":"):
        raise WrapperError(f"unsafe archive member path: {rel!r}")
    target = (dest / rel).resolve()
    dest_res = dest.resolve()
    if dest_res != target and dest_res not in target.parents:
        raise WrapperError(f"archive member escapes destination: {rel!r}")
    return target


def extract_archive(archive: Path, kind: str, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    if kind == "zip":
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                name = info.filename
                if not name or name.endswith("/"):
                    continue
                target = _safe_join(dest, name)
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
                if os.name != "nt":
                    os.chmod(target, 0o644)
        return
    if kind == "tar.xz":
        with tarfile.open(archive, "r:xz") as tf:
            members = tf.getmembers()
            clean_names = []
            for m in members:
                n = m.name.replace("\\", "/").strip("/")
                if n and n != ".":
                    clean_names.append(n)
            firsts = {n.split("/", 1)[0] for n in clean_names}
            strip = None
            if len(firsts) == 1:
                prefix = next(iter(firsts))
                if all(n == prefix or n.startswith(prefix + "/") for n in clean_names):
                    strip = prefix
            for m in members:
                n = m.name.replace("\\", "/").strip("/")
                if not n or n == ".":
                    continue
                if strip:
                    if n == strip:
                        continue
                    if not n.startswith(strip + "/"):
                        continue
                    n = n[len(strip) + 1:]
                if not n:
                    continue
                target = _safe_join(dest, n)
                if m.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                if not m.isfile():
                    raise WrapperError(f"unsupported archive member type: {m.name!r}")
                target.parent.mkdir(parents=True, exist_ok=True)
                src = tf.extractfile(m)
                if src is None:
                    raise WrapperError(f"cannot read archive member: {m.name!r}")
                with src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
                os.chmod(target, (m.mode & 0o777) or 0o644)
        return
    raise WrapperError(f"unsupported archive kind: {kind}")


def download_file(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    print(f"downloading {url}")
    req = urllib.request.Request(
        url, headers={"User-Agent": f"dgps4-a01-extract-tool/{WRAPPER_VERSION}"}
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp, open(part, "wb") as fh:
            shutil.copyfileobj(resp, fh, 1024 * 1024)
        part.replace(dest)
    except Exception as exc:  # urllib errors vary by platform
        if part.exists():
            part.unlink()
        raise WrapperError(f"download failed: {url}: {exc}") from exc


def fetch_tools(args: argparse.Namespace) -> dict:
    """Download, verify and extract pinned tools into the tool cache. Idempotent."""
    tools_dir = resolve_tools_dir(args)
    dl_dir = resolve_downloads_dir(args, tools_dir)
    offline = bool(getattr(args, "offline", False))
    plat = platform_key()
    tools_dir.mkdir(parents=True, exist_ok=True)
    dl_dir.mkdir(parents=True, exist_ok=True)
    installed = {}
    for name, spec in TOOLS.items():
        asset = spec["assets"][plat]
        target_dir = tools_dir / spec["install_dir"]
        binary = target_dir / asset["binary"]
        if binary.is_file() and sha256_file(binary) == asset["binary_sha256"]:
            print(f"[ok] {name} {spec['version']} already installed: {binary} (sha256 verified)")
            installed[name] = binary
            continue
        archive = dl_dir / asset["file"]
        url = release_url(spec, asset)
        if not archive.is_file():
            if offline:
                raise WrapperError(f"offline mode: missing archive {archive}")
            download_file(url, archive)
        got_archive = sha256_file(archive)
        if got_archive != asset["sha256"]:
            if offline:
                raise WrapperError(
                    f"archive checksum mismatch for {archive}: "
                    f"expected {asset['sha256']}, got {got_archive}"
                )
            print(f"[warn] archive checksum mismatch, re-downloading: {archive.name}")
            archive.unlink()
            download_file(url, archive)
            got_archive = sha256_file(archive)
            if got_archive != asset["sha256"]:
                raise WrapperError(
                    f"archive checksum mismatch for {archive}: "
                    f"expected {asset['sha256']}, got {got_archive}"
                )
        print(f"[ok] archive {archive.name} sha256={got_archive}")
        target_dir.mkdir(parents=True, exist_ok=True)
        extract_archive(archive, asset["archive"], target_dir)
        if not binary.is_file():
            raise WrapperError(f"archive {archive.name} did not contain {asset['binary']}")
        if os.name != "nt":
            os.chmod(binary, 0o755)
        got_binary = sha256_file(binary)
        if got_binary != asset["binary_sha256"]:
            raise WrapperError(
                f"extracted {name} binary checksum mismatch: "
                f"expected {asset['binary_sha256']}, got {got_binary}"
            )
        print(f"[ok] extracted {name} {spec['version']}: {binary} (sha256 verified)")
        installed[name] = binary
    return installed


def cmd_fetch_tools(args: argparse.Namespace) -> int:
    fetch_tools(args)
    return 0


# --------------------------------------------------------------------------- #
# Doctor: versions and checksums
# --------------------------------------------------------------------------- #

def cmd_doctor(args: argparse.Namespace) -> int:
    plat = platform_key()
    tools_dir = resolve_tools_dir(args)
    dl_dir = resolve_downloads_dir(args, tools_dir)
    report: dict = {
        "schema": SCHEMA_VERSION,
        "wrapper": "tools/ue5/extract_original.py",
        "wrapper_version": WRAPPER_VERSION,
        "platform": plat,
        "tools": {},
        "pins": {},
    }
    ok = True
    print(f"platform: {plat}")
    print("tools:")
    for name, spec in TOOLS.items():
        asset = spec["assets"][plat]
        override = getattr(args, f"{name}_bin", None)
        path = resolve_tool(args, name, require=False)
        source = "override" if override else "cache"
        entry: dict = {
            "version_expected": spec["version"],
            "tag": spec["tag"],
            "repo": spec["repo"],
            "license": spec["license"],
            "url": release_url(spec, asset),
            "source": source,
            "binary": asset["binary"],
            "expected_binary_sha256": asset["binary_sha256"],
            "expected_binary_size": asset["binary_size"],
            "installed": path.is_file(),
        }
        report["pins"][name] = {
            "version": spec["version"],
            "tag": spec["tag"],
            "repo": spec["repo"],
            "license": spec["license"],
            "install_dir": spec["install_dir"],
            "asset": asset["file"],
            "asset_sha256": asset["sha256"],
            "asset_size": asset["size"],
            "url": release_url(spec, asset),
            "binary": asset["binary"],
            "binary_sha256": asset["binary_sha256"],
            "binary_size": asset["binary_size"],
        }
        if path.is_file():
            version_proc = run_tool(path, ["--version"], check=False)
            version_out = (version_proc.stdout.strip() or version_proc.stderr.strip())
            bin_sha = sha256_file(path)
            bin_size = path.stat().st_size
            bin_match = bin_sha == asset["binary_sha256"] and bin_size == asset["binary_size"]
            version_ok = version_proc.returncode == 0 and spec["version"] in version_out
            entry.update({
                "version_output": version_out,
                "version_output_ok": version_ok,
                "binary_sha256": bin_sha,
                "binary_sha256_matches_pin": bin_match,
            })
            if source == "cache" and not (bin_match and version_ok):
                ok = False
            archive_path = dl_dir / asset["file"]
            archive_entry: dict = {
                "file": asset["file"],
                "expected_sha256": asset["sha256"],
                "present": archive_path.is_file(),
            }
            if archive_path.is_file():
                arch_sha = sha256_file(archive_path)
                arch_match = arch_sha == asset["sha256"]
                archive_entry.update({
                    "size": archive_path.stat().st_size,
                    "sha256": arch_sha,
                    "sha256_matches_pin": arch_match,
                })
                if not arch_match:
                    ok = False
            entry["source_archive"] = archive_entry
            runtime_libs = []
            for pattern in asset.get("runtime_lib_globs", []):
                for lib in sorted(path.parent.glob(pattern)):
                    if lib.is_file():
                        runtime_libs.append({
                            "file": lib.name,
                            "size": lib.stat().st_size,
                            "sha256": sha256_file(lib),
                            "note": "runtime-extracted by the tool; not part of upstream release archive",
                        })
            entry["runtime_libs"] = runtime_libs
            print(
                f"  {name} {spec['version']}: {path} [{source}]\n"
                f"    version: {version_out or '(none)'} (ok={version_ok})\n"
                f"    binary sha256: {bin_sha} (matches pin={bin_match})"
            )
            if archive_entry["present"]:
                print(
                    f"    archive {asset['file']}: sha256 {archive_entry['sha256']} "
                    f"(matches pin={archive_entry['sha256_matches_pin']})"
                )
            else:
                print(f"    archive {asset['file']}: not cached in downloads/")
            for lib in runtime_libs:
                print(f"    runtime lib {lib['file']}: {fmt_count(lib['size'])} bytes sha256 {lib['sha256']}")
        else:
            ok = False
            entry["error"] = "not installed"
            print(f"  {name} {spec['version']}: MISSING at {path}")
        report["tools"][name] = entry

    if not args.tools_only:
        original = resolve_original_dir(args)
        originals_entry: dict = {"files": {}}
        if not original.is_dir():
            ok = False
            originals_entry["error"] = f"original directory not found: {original}"
            print(f"originals: MISSING directory {original} (run python bin/ps4-fetch.py ensure)")
        else:
            print(f"originals (root={original}):")
            for key, rel in ORIGINAL_TRACKED:
                p = original / rel
                fe: dict = {"path": rel, "exists": p.is_file()}
                if p.is_file():
                    fe["size"] = p.stat().st_size
                    fe["sha256"] = sha256_file(p)
                    print(f"  {key}: {rel} size={fmt_count(fe['size'])} sha256={fe['sha256']}")
                else:
                    ok = False
                    fe["error"] = "missing"
                    print(f"  {key}: MISSING {rel}")
                originals_entry["files"][key] = fe
        report["originals"] = originals_entry

    if getattr(args, "json_path", None):
        out_path = Path(args.json_path).expanduser()
        write_json(out_path, report)
        print(f"wrote JSON report: {out_path}")
    return 0 if ok else 1


# --------------------------------------------------------------------------- #
# Listing / inventory
# --------------------------------------------------------------------------- #

def strip_some(value: str | None) -> str | None:
    if value and value.startswith("Some(") and value.endswith(")"):
        return value[5:-1]
    return value


def parse_repak_info(text: str) -> dict:
    raw = {}
    file_entries = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^(\d+) file entries$", line)
        if m:
            file_entries = int(m.group(1))
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            raw[k.strip().lower()] = v.strip()
    encrypted_raw = raw.get("encrypted index")
    if encrypted_raw in ("true", "false"):
        encrypted_index = encrypted_raw == "true"
    else:
        encrypted_index = encrypted_raw
    return {
        "mount_point": raw.get("mount point"),
        "version": raw.get("version"),
        "version_major": raw.get("version major"),
        "encrypted_index": encrypted_index,
        "encryption_guid": strip_some(raw.get("encrytion guid") or raw.get("encryption guid")),
        "compression": raw.get("compression"),
        "path_hash_seed": strip_some(raw.get("path hash seed")),
        "file_entries": file_entries,
    }


def parse_retoc_info(text: str) -> dict:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise WrapperError("empty `retoc info` output")
    info: dict = {"container_name": lines[0]}
    for line in lines[1:]:
        key, sep, value = line.partition(":")
        if not sep:
            continue
        key = key.strip()
        value = value.strip()
        if key in ("chunks", "packages"):
            try:
                info[key] = int(value)
            except ValueError:
                info[key] = value
        else:
            info[key] = value
    return info


def run_retoc_list(retoc: Path, utoc: Path) -> list[dict]:
    proc = run_tool(retoc, ["list", "--size", "--path", utoc])
    rows = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split(None, 4)
        if len(parts) != 5:
            raise WrapperError(f"unexpected `retoc list` line: {line!r}")
        container, chunk_id, chunk_type, size_raw, path = parts
        try:
            size = int(size_raw)
        except ValueError as exc:
            raise WrapperError(f"unexpected chunk size in `retoc list` line: {line!r}") from exc
        rows.append({
            "container": container,
            "chunk_id": chunk_id,
            "type": chunk_type,
            "size": size,
            "path": path,
        })
    return rows


def summarize_chunks(rows: list[dict]) -> dict:
    chunk_types: dict = {}
    roots: collections.Counter = collections.Counter()
    extensions: collections.Counter = collections.Counter()
    for row in rows:
        bucket = chunk_types.setdefault(row["type"], {"count": 0, "bytes": 0})
        bucket["count"] += 1
        bucket["bytes"] += row["size"]
        path = row["path"]
        if path == "-":
            roots["(no path)"] += 1
            continue
        clean = path[len("../../../"):] if path.startswith("../../../") else path
        roots[clean.split("/", 1)[0]] += 1
        ext = os.path.splitext(clean)[1].lower() or "(none)"
        extensions[ext] += 1
    return {
        "chunk_types": dict(sorted(chunk_types.items(), key=lambda kv: (-kv[1]["count"], kv[0]))),
        "path_roots": dict(sorted(roots.items(), key=lambda kv: (-kv[1], kv[0]))),
        "extensions": dict(sorted(extensions.items(), key=lambda kv: (-kv[1], kv[0]))),
        "chunks_with_path": sum(1 for r in rows if r["path"] != "-"),
        "total_chunk_bytes": sum(r["size"] for r in rows),
    }


def summarize_pak(entries: list[str]) -> dict:
    roots = collections.Counter()
    extensions = collections.Counter()
    cooked = 0
    for entry in entries:
        roots[entry.split("/", 1)[0]] += 1
        ext = os.path.splitext(entry)[1].lower() or "(none)"
        extensions[ext] += 1
        if ext in (".uasset", ".umap", ".uexp", ".ubulk"):
            cooked += 1
    return {
        "top_level_dirs": dict(sorted(roots.items(), key=lambda kv: (-kv[1], kv[0]))),
        "extensions": dict(sorted(extensions.items(), key=lambda kv: (-kv[1], kv[0]))),
        "cooked_package_entries": cooked,
    }


def require_original_files(original: Path, rels: list[str]) -> None:
    missing = [rel for rel in rels if not (original / rel).is_file()]
    if missing:
        raise WrapperError(
            f"missing original file(s) under {original}: {', '.join(missing)}; "
            "run `python bin/ps4-fetch.py ensure` or pass --original <dir>"
        )


def cmd_list(args: argparse.Namespace) -> int:
    tools_dir = resolve_tools_dir(args)
    repak = resolve_tool(args, "repak")
    retoc = resolve_tool(args, "retoc")
    original = resolve_original_dir(args)
    require_original_files(original, [PAK_REL, MAIN_UTOC_REL, GLOBAL_UTOC_REL])
    paks_dir = original / GAME / "Content" / "Paks"
    main_pak = original / PAK_REL
    main_utoc = original / MAIN_UTOC_REL
    global_utoc = original / GLOBAL_UTOC_REL

    out_dir = Path(args.out_dir).expanduser() if args.out_dir else default_out_root() / "inventory"
    out_dir = ensure_outside_repo(out_dir, "inventory listings")
    out_dir.mkdir(parents=True, exist_ok=True)

    repak_info_proc = run_tool(repak, ["info", main_pak])
    pak_info = parse_repak_info(repak_info_proc.stdout)
    repak_list_proc = run_tool(repak, ["list", main_pak])
    pak_entries = [ln for ln in repak_list_proc.stdout.splitlines() if ln.strip()]
    if pak_info.get("file_entries") is not None and pak_info["file_entries"] != len(pak_entries):
        raise WrapperError(
            f"pak entry count mismatch: repak info says {pak_info['file_entries']}, "
            f"repak list returned {len(pak_entries)}"
        )

    main_info = parse_retoc_info(run_tool(retoc, ["info", main_utoc]).stdout)
    global_info = parse_retoc_info(run_tool(retoc, ["info", global_utoc]).stdout)
    main_rows = run_retoc_list(retoc, main_utoc)
    global_rows = run_retoc_list(retoc, global_utoc)
    main_summary = summarize_chunks(main_rows)
    global_summary = summarize_chunks(global_rows)
    pak_summary = summarize_pak(pak_entries)

    write_text(out_dir / "pak_entries.txt", "".join(e + "\n" for e in pak_entries))
    for fname, rows in (
        ("iostore_main_chunks.tsv", main_rows),
        ("iostore_global_chunks.tsv", global_rows),
    ):
        lines = ["container\tchunk_id\ttype\tsize\tpath\n"]
        for row in rows:
            lines.append(
                f"{row['container']}\t{row['chunk_id']}\t{row['type']}\t{row['size']}\t{row['path']}\n"
            )
        write_text(out_dir / fname, "".join(lines))

    manifest = {
        "schema": SCHEMA_VERSION,
        "generator": "tools/ue5/extract_original.py list",
        "wrapper_version": WRAPPER_VERSION,
        "source": {
            "pak": PAK_REL,
            "main_utoc": MAIN_UTOC_REL,
            "global_utoc": GLOBAL_UTOC_REL,
        },
        "pak": {
            "info": pak_info,
            "entry_count": len(pak_entries),
            "top_level_dirs": pak_summary["top_level_dirs"],
            "extensions": pak_summary["extensions"],
            "cooked_package_entries": pak_summary["cooked_package_entries"],
        },
        "iostore": {
            "main": {
                "info": main_info,
                "chunk_count": len(main_rows),
                **main_summary,
                "sample_chunks": main_rows[:8],
            },
            "global": {
                "info": global_info,
                "chunk_count": len(global_rows),
                **global_summary,
                "sample_chunks": global_rows[:4],
            },
            "totals": {
                "listed_chunks": len(main_rows) + len(global_rows),
                "listed_chunk_bytes": main_summary["total_chunk_bytes"] + global_summary["total_chunk_bytes"],
            },
        },
        "tool_versions": {
            "repak": f"repak_cli {TOOLS['repak']['version']}",
            "retoc": f"retoc_cli {TOOLS['retoc']['version']}",
        },
    }
    manifest_path = Path(args.manifest).expanduser() if args.manifest else out_dir / "inventory.json"
    write_json(manifest_path, manifest)

    top_ext = ", ".join(f"{k}={v}" for k, v in list(pak_summary["extensions"].items())[:8])
    print(f"pak: {len(pak_entries)} entries, {pak_summary['cooked_package_entries']} cooked package files; top extensions: {top_ext}")
    print(
        f"iostore main: {len(main_rows)} chunks, {main_info.get('packages')} packages, "
        f"{fmt_count(main_summary['total_chunk_bytes'])} listed chunk bytes; "
        f"types: " + ", ".join(f"{k}={v['count']}" for k, v in main_summary["chunk_types"].items())
    )
    print(
        f"iostore global: {len(global_rows)} chunks, {global_info.get('packages')} packages; "
        f"types: " + (", ".join(f"{k}={v['count']}" for k, v in global_summary["chunk_types"].items()) or "(none)")
    )
    print(f"listings written to: {out_dir}")
    print(f"manifest written to: {manifest_path}")
    return 0


# --------------------------------------------------------------------------- #
# Extraction helpers
# --------------------------------------------------------------------------- #

def collect_manifest_rows(out_dir: Path) -> list[tuple[str, int, str]]:
    files = [p for p in out_dir.rglob("*") if p.is_file()]
    files.sort(key=lambda p: p.relative_to(out_dir).as_posix())
    rows = []
    for p in files:
        rel = p.relative_to(out_dir).as_posix()
        if rel == "manifest.tsv":
            continue
        rows.append((rel, p.stat().st_size, sha256_file(p)))
    return rows


def write_manifest_tsv(out_dir: Path, rows: list[tuple[str, int, str]]) -> Path:
    path = out_dir / "manifest.tsv"
    lines = ["path\tsize\tsha256\n"]
    for rel, size, digest in rows:
        lines.append(f"{rel}\t{size}\t{digest}\n")
    write_text(path, "".join(lines))
    return path


def group_summary(rows: list[tuple[str, int, str]]) -> dict:
    groups: dict = {}
    for rel, size, _digest in rows:
        group = rel.split("/", 1)[0] if "/" in rel else "(root)"
        b = groups.setdefault(group, {"files": 0, "bytes": 0})
        b["files"] += 1
        b["bytes"] += size
    return dict(sorted(groups.items()))


def ext_summary(rows: list[tuple[str, int, str]]) -> dict:
    counts: collections.Counter = collections.Counter()
    for rel, _size, _digest in rows:
        counts[os.path.splitext(rel)[1].lower() or "(none)"] += 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def print_manifest_summary(out_dir: Path, rows: list[tuple[str, int, str]], manifest_path: Path) -> None:
    total_bytes = sum(r[1] for r in rows)
    print(f"extracted: {len(rows)} files, {fmt_count(total_bytes)} bytes -> {out_dir}")
    for group, info in group_summary(rows).items():
        print(f"  {group}: {fmt_count(info['files'])} files, {fmt_count(info['bytes'])} bytes")
    exts = ext_summary(rows)
    print("  extensions: " + ", ".join(f"{k}={v}" for k, v in exts.items()))
    print(f"manifest: {manifest_path}")


# --------------------------------------------------------------------------- #
# extract-loose
# --------------------------------------------------------------------------- #

def cmd_extract_loose(args: argparse.Namespace) -> int:
    repak = resolve_tool(args, "repak")
    original = resolve_original_dir(args)
    require_original_files(original, [PAK_REL])
    main_pak = original / PAK_REL
    out_dir = Path(args.out).expanduser() if args.out else default_out_root() / "loose"
    out_dir = prepare_out_dir(out_dir, args.force)
    only = getattr(args, "only", None)

    if only != "tree":
        pak_out = out_dir / "pak"
        pak_out.mkdir(parents=True, exist_ok=True)
        print(f"unpacking pak -> {pak_out}")
        proc = run_tool(repak, ["unpack", "-o", pak_out, main_pak])
        print_tail(proc.stdout + "\n" + proc.stderr, 2)
    if only != "pak":
        tree_out = out_dir / "tree"
        tree_out.mkdir(parents=True, exist_ok=True)
        copied = 0
        copied_bytes = 0
        skipped_containers = 0
        skipped_hidden = 0
        all_files = sorted((p for p in original.rglob("*") if p.is_file()),
                           key=lambda p: p.relative_to(original).as_posix())
        for src in all_files:
            rel = src.relative_to(original)
            if any(part.startswith(".") for part in rel.parts):
                skipped_hidden += 1
                continue
            if src.suffix.lower() in CONTAINER_SUFFIXES:
                skipped_containers += 1
                continue
            dst = tree_out / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
            copied_bytes += src.stat().st_size
        print(
            f"copied loose original tree files: {copied} files, {fmt_count(copied_bytes)} bytes "
            f"(skipped {skipped_containers} container files, {skipped_hidden} hidden marker files)"
        )

    rows = collect_manifest_rows(out_dir)
    manifest_path = write_manifest_tsv(out_dir, rows)
    print_manifest_summary(out_dir, rows, manifest_path)
    return 0


# --------------------------------------------------------------------------- #
# extract-chunks (raw IoStore chunks via retoc unpack)
# --------------------------------------------------------------------------- #

def cmd_extract_chunks(args: argparse.Namespace) -> int:
    retoc = resolve_tool(args, "retoc")
    original = resolve_original_dir(args)
    require_original_files(original, [MAIN_UTOC_REL, GLOBAL_UTOC_REL])
    main_utoc = original / MAIN_UTOC_REL
    global_utoc = original / GLOBAL_UTOC_REL
    out_dir = Path(args.out).expanduser() if args.out else default_out_root() / "chunks"
    out_dir = prepare_out_dir(out_dir, args.force)
    only = getattr(args, "only", None)

    if only != "global":
        main_out = out_dir / "main"
        main_out.mkdir(parents=True, exist_ok=True)
        print(f"unpacking main IoStore chunks -> {main_out}")
        proc = run_tool(retoc, ["unpack", main_utoc, main_out])
        print_tail(proc.stdout + "\n" + proc.stderr, 3)
    if only != "main":
        global_out = out_dir / "global"
        global_out.mkdir(parents=True, exist_ok=True)
        print(f"unpacking global IoStore chunks -> {global_out}")
        proc = run_tool(retoc, ["unpack", global_utoc, global_out])
        print_tail(proc.stdout + "\n" + proc.stderr, 3)
        n_global = sum(1 for p in global_out.rglob("*") if p.is_file())
        if n_global == 0:
            print("note: `retoc unpack` wrote 0 files for global.utoc (its ScriptObjects chunk is not materialised; see extract-cooked output scriptobjects.bin)")

    rows = collect_manifest_rows(out_dir)
    manifest_path = write_manifest_tsv(out_dir, rows)
    print_manifest_summary(out_dir, rows, manifest_path)
    return 0


# --------------------------------------------------------------------------- #
# extract-cooked (retoc to-legacy)
# --------------------------------------------------------------------------- #

def cmd_extract_cooked(args: argparse.Namespace) -> int:
    retoc = resolve_tool(args, "retoc")
    original = resolve_original_dir(args)
    require_original_files(original, [MAIN_UTOC_REL, GLOBAL_UTOC_REL])
    paks_dir = original / GAME / "Content" / "Paks"
    out_dir = Path(args.out).expanduser() if args.out else default_out_root() / "legacy"
    dry_run = bool(getattr(args, "dry_run", False))
    if dry_run:
        out_dir = ensure_outside_repo(out_dir, "cooked output")
    else:
        out_dir = prepare_out_dir(out_dir, args.force)

    cmd = ["to-legacy", "--version", args.version]
    if not args.with_shaders:
        cmd.append("--no-shaders")
    if getattr(args, "no_script_objects", False):
        cmd.append("--no-script-objects")
    if getattr(args, "filter", None):
        cmd += ["--filter", args.filter]
    if dry_run:
        cmd.append("--dry-run")
    cmd += [paks_dir, out_dir]

    print(
        "converting Zen packages to legacy format"
        + (" (dry run)" if dry_run else "")
        + f" using retoc {TOOLS['retoc']['version']} --version {args.version}"
        + ("" if args.with_shaders else " --no-shaders")
        + f" -> {out_dir}"
    )
    proc = run_tool(retoc, cmd)
    combined = "\n".join(x for x in (proc.stdout.strip(), proc.stderr.strip()) if x)
    print_tail(combined, 4)

    if dry_run:
        print("dry run finished; no output files written")
        return 0

    rows = collect_manifest_rows(out_dir)
    manifest_path = write_manifest_tsv(out_dir, rows)
    print_manifest_summary(out_dir, rows, manifest_path)
    return 0


# --------------------------------------------------------------------------- #
# verify containers
# --------------------------------------------------------------------------- #

def cmd_verify(args: argparse.Namespace) -> int:
    retoc = resolve_tool(args, "retoc")
    original = resolve_original_dir(args)
    require_original_files(original, [MAIN_UTOC_REL, GLOBAL_UTOC_REL])
    for rel in (MAIN_UTOC_REL, GLOBAL_UTOC_REL):
        utoc = original / rel
        proc = run_tool(retoc, ["verify", utoc])
        out = proc.stdout.strip() or proc.stderr.strip() or "verified"
        print(f"{utoc.name}: {out}")
    return 0


# --------------------------------------------------------------------------- #
# all-in-one pipeline
# --------------------------------------------------------------------------- #

def cmd_all(args: argparse.Namespace) -> int:
    out_root = Path(args.out_root).expanduser() if args.out_root else default_out_root()
    out_root = ensure_outside_repo(out_root, "extraction output")
    out_root.mkdir(parents=True, exist_ok=True)

    print("=== [1/5] fetch-tools ===")
    fetch_tools(args)

    print("=== [2/5] list packages/chunks ===")
    ns = argparse.Namespace(**vars(args))
    ns.out_dir = str(out_root / "inventory")
    ns.manifest = None
    cmd_list(ns)

    print("=== [3/5] extract-loose ===")
    ns = argparse.Namespace(**vars(args))
    ns.out = str(out_root / "loose")
    ns.force = bool(args.force)
    ns.only = None
    cmd_extract_loose(ns)

    print("=== [4/5] extract-chunks ===")
    ns = argparse.Namespace(**vars(args))
    ns.out = str(out_root / "chunks")
    ns.force = bool(args.force)
    ns.only = None
    cmd_extract_chunks(ns)

    print("=== [5/5] extract-cooked ===")
    ns = argparse.Namespace(**vars(args))
    ns.out = str(out_root / "legacy")
    ns.force = bool(args.force)
    ns.filter = None
    ns.version = "UE5_7"
    ns.with_shaders = False
    ns.no_script_objects = False
    ns.dry_run = False
    cmd_extract_cooked(ns)

    print(f"all steps completed -> {out_root}")
    return 0


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="extract_original.py",
        description=(
            "Reproducible extraction wrapper for the shipped Drunken Goddess Reflux UE5 build. "
            "Tools are pinned/verified; outputs must be written outside the git repository."
        ),
    )
    parser.add_argument(
        "--original", help="original cache root (default: DG_ORIGINAL_DIR or C:\\dgps4-cache\\original)"
    )
    parser.add_argument(
        "--tools-dir", help="tool cache dir (default: DG_UE5_TOOLS or C:\\dgps4-cache\\tools\\ue5)"
    )
    parser.add_argument(
        "--downloads-dir", help="pinned archive cache dir (default: <tools-dir>/downloads)"
    )
    parser.add_argument("--repak-bin", help="override path to repak binary")
    parser.add_argument("--retoc-bin", help="override path to retoc binary")

    sub = parser.add_subparsers(dest="command", required=True, metavar="<command>")

    sp = sub.add_parser("fetch-tools", help="download, verify and install pinned repak/retoc")
    sp.add_argument("--offline", action="store_true", help="do not download; use cached archives only")
    sp.set_defaults(func=cmd_fetch_tools)

    sp = sub.add_parser("doctor", help="report tool versions/checksums and original file checksums")
    sp.add_argument("--tools-only", action="store_true", help="skip original cache hashing")
    sp.add_argument("--json", dest="json_path", help="write JSON report to this path")
    sp.set_defaults(func=cmd_doctor)

    sp = sub.add_parser("list", help="list pak entries and IoStore packages/chunks; write inventory manifest")
    sp.add_argument("--out-dir", help="directory for full listings (default: <cache>/extracted/ue5/inventory)")
    sp.add_argument("--manifest", help="write JSON summary manifest here (default: <out-dir>/inventory.json)")
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("extract-loose", help="extract loose non-package files (pak unpack + original tree copy)")
    sp.add_argument("--out", help="output directory (default: <cache>/extracted/ue5/loose)")
    sp.add_argument("--force", action="store_true", help="replace a non-empty output directory")
    sp.add_argument("--only", choices=["pak", "tree"], help="extract only one source")
    sp.set_defaults(func=cmd_extract_loose)

    sp = sub.add_parser("extract-chunks", help="extract raw IoStore chunks with retoc unpack")
    sp.add_argument("--out", help="output directory (default: <cache>/extracted/ue5/chunks)")
    sp.add_argument("--force", action="store_true", help="replace a non-empty output directory")
    sp.add_argument("--only", choices=["main", "global"], help="extract only one container")
    sp.set_defaults(func=cmd_extract_chunks)

    sp = sub.add_parser("extract-cooked", help="convert Zen packages to legacy cooked assets via retoc to-legacy")
    sp.add_argument("--out", help="output directory (default: <cache>/extracted/ue5/legacy)")
    sp.add_argument("--force", action="store_true", help="replace a non-empty output directory")
    sp.add_argument("--filter", help="only convert assets whose name contains this string")
    sp.add_argument("--version", default="UE5_7", choices=RETOC_VERSIONS,
                    help="engine version override passed to retoc (default: UE5_7, highest supported by retoc 0.1.5)")
    sp.add_argument("--with-shaders", action="store_true",
                    help="do not pass --no-shaders (known to fail on this UE5.8 build's shader hashes)")
    sp.add_argument("--no-script-objects", action="store_true", help="skip scriptobjects.bin extraction")
    sp.add_argument("--dry-run", action="store_true", help="pass --dry-run; do not write files")
    sp.set_defaults(func=cmd_extract_cooked)

    sp = sub.add_parser("verify", help="verify IoStore containers with retoc verify")
    sp.set_defaults(func=cmd_verify)

    sp = sub.add_parser("all", help="fetch-tools + list + extract-loose + extract-chunks + extract-cooked")
    sp.add_argument("--out-root", help="root dir for inventory/loose/chunks/legacy (default: <cache>/extracted/ue5)")
    sp.add_argument("--force", action="store_true", help="replace non-empty extraction output directories")
    sp.set_defaults(func=cmd_all)

    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="backslashreplace")
            except Exception:
                pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except WrapperError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
