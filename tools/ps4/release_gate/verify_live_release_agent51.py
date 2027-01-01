#!/usr/bin/env python3
"""Independent live-release verification for the p85 wave-5 release gate (agent-51).

This tool audits the *published* GitHub release assets for the wave-5 PS4 port
(``ps4-fake-pkg-v2.0`` and ``bundle-uniform720-v2``) from locally re-downloaded
copies and, when given a PkgTool binary, re-runs OpenOrbis v0.5.4
``pkg_validate`` / ``pkg_listentries`` / ``pkg_extract`` / ``pkg_extractentry``
against the joined PKG bytes.

Fail-closed design: every expected size, SHA-256, count and metadata anchor is
explicit. Missing/malformed/mismatched inputs fail a check; exit codes are
0 = every artifact check passed AND the published PKG embeds the final p29/p28
runtime, 3 = every artifact check passed but the published PKG still embeds the
earlier p21 GNM-ON runtime (documented v2.1 repack blocker), 2 = verification
failure or usage error. No original game payload is written by this tool; the
joined PKG and extract tree live only under ``--work-dir``.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p85.live-release-verification.v1"
RESULT_SCHEMA = "dgps4.p85.live-release-verification-result.v1"

PKG_TAG = "ps4-fake-pkg-v2.0"
BUNDLE_TAG = "bundle-uniform720-v2"
TARGET_COMMIT = "744040a64907f18900d57cb252c30f858677607b"

RELEASES: dict[str, dict[str, Any]] = {
    PKG_TAG: {"id": 504042956, "asset_count": 7, "total_bytes": 2574936406, "dir": "pkg"},
    BUNDLE_TAG: {"id": 504069780, "asset_count": 102, "total_bytes": 2564463802, "dir": "bundle"},
}

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PKG_BYTES = 2574843904
PKG_SHA256 = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"
PKG_MAGIC = "7f434e54"
CHUNK_BYTES = 1992294400
MAX_PART_BYTES = 2147483648
PART_AA = ("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-aa", 1992294400,
           "56a2f7d0763aee9d23638ea67e7a0f578b08d30b49daef9b38709e74d1685a74")
PART_AB = ("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.part-ab", 582549504,
           "350c8e502de3b97ac7fa7afdcfa03963dc60fd993e03d5a49d05733a715f1aa7")

PKG_FILES = {
    "release-manifest.json": (1758, "c1408dc7a789063d19b47a0977a3c145a8404d2e8b4e8977640359aff2358203"),
    "SHA256SUMS.txt": (800, "2f583690f22cd24525cc0c0f60b66e6cd889c9dc385aaca33ddb24109196d6ab"),
    "package-report.json": (82266, "948fb418ab2d6b4c3d71688d4cf99a7bf9fa4ada912dc8185298f9799029b996"),
    "build-info.txt": (2614, "be70f050a2b2e36d831d43dc3ab23559642fb3327057abe48584dd5db5fd793c"),
    "reproduce.sh": (5064, "38c18d39a33616eb1bcb8e341b0b7341922d6253d25673aa694239a2591a5f33"),
}

ELF_BYTES = 4212768
ELF_SHA256 = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
EBOOT_BYTES = 3142016
EBOOT_SHA256 = "b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f"
FSELF_MAGIC = "4f153d1d"

BUNDLE_TOTALS = {
    "packs": 10,
    "entries": 2681,
    "entries_packed": 2596,
    "entries_loose": 85,
    "pack_bytes": 2444803422,
    "loose_bytes": 118386369,
    "total_bytes": 2563189791,
    "budget_bytes": 2684354560,
    "headroom_bytes": 121164769,
}
BUNDLE_PACKS: dict[str, tuple[int, str]] = {
    "core": (952163, "c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940"),
    "data": (3393121, "504df306c3503dcd8bc285e1636442338d4c8d1e3011cbdb39866a4f08c9ec89"),
    "fonts": (41789450, "fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e"),
    "ui": (92409984, "b4ed9ca442f781261eafcf3930ec756920da10e095184123a0d53748bce73662"),
    "audio": (5059540, "cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6"),
    "audio_bgm": (566989288, "c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378"),
    "audio_se": (59436256, "c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48"),
    "audio_voice": (358782048, "fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db"),
    "textures": (1064824576, "7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94"),
    "misc": (251166996, "a898b9b9a1f837555318dadc9edb94b3657593e9fcc5445219194b3f48d4893a"),
}
BUNDLE_META = {
    "manifest.json": (1131680, "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"),
    "bundle_lock.json": (21630, "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43"),
    "sha256_index.json": (15061, "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6"),
    "SHA256SUMS": (8165, "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8"),
    "budget_report.json": (22906, "63cbb2a7abc58c3bd3e38dbf0fad709f2145c66943a79553cb8ed73643aa5455"),
    "budget_report.md": (13139, "7613f77d9a6d2c1c4ebbf0faad2bd646ff8fffbde75172662053692aabb7c3ac"),
    "bundle_report.json": (61430, "38900fe2af66813999752c09156ec50c975768052b0d5065de7cd7d24c21c665"),
}
REFERENCE_FILE_SHA256 = "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"

# Canonical p29 device-marker emitters (origin/agent-18/p29 src/ps4_app/device_markers.cpp,
# ps4_entry.cpp, ps4_runtime_ports.cpp).  None of these exist in origin/agent-4/p21,
# the tree that produced the packaged ELF sha256 796913c1...
P21_REF_DEFAULT = "origin/agent-4/p21"
P29_REF_DEFAULT = "origin/agent-18/p29"
P28_REF_DEFAULT = "origin/agent-13/p28"
# ``--simulate-fatal`` also exists in the host headless CLI on p21, so it is only
# checked under src/ps4_app/ (the PS4 runtime entry tree).
P29_MARKER_NEEDLES = [
    "device_markers",
    "console_commands:",
    "saves: RESULT",
]
P29_RUNTIME_ONLY_NEEDLES = ["--simulate-fatal"]

HASH_RE = re.compile(r"^[0-9a-f]{64}$")
READ_BLOCK = 8 * 1024 * 1024


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path, chunk_size: int = READ_BLOCK) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(chunk_size)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_hash(value: Any) -> bool:
    return isinstance(value, str) and bool(HASH_RE.fullmatch(value))


def is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, cid: str, ok: bool, detail: str = "") -> bool:
        self.items.append({"id": cid, "ok": bool(ok), "detail": str(detail)})
        return bool(ok)

    def eq(self, cid: str, actual: Any, expected: Any, detail: str = "") -> bool:
        ok = actual == expected
        text = f"actual={actual!r} expected={expected!r}"
        if detail and not ok:
            text = f"{detail}; {text}"
        return self.add(cid, ok, text)

    def failures(self) -> list[dict[str, Any]]:
        return [item for item in self.items if not item["ok"]]

    def summary(self) -> dict[str, Any]:
        passed = sum(1 for item in self.items if item["ok"])
        return {"total": len(self.items), "passed": passed,
                "failed": len(self.items) - passed}


# ---------------------------------------------------------------------------
# Pure parsers (unit-tested / selftest)
# ---------------------------------------------------------------------------

def parse_release_api(raw: Any, expected_tag: str, expected_id: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("release metadata is not a JSON object")
    errors: list[str] = []
    if raw.get("tag_name") != expected_tag:
        errors.append(f"tag_name={raw.get('tag_name')!r} expected {expected_tag!r}")
    if raw.get("id") != expected_id:
        errors.append(f"id={raw.get('id')!r} expected {expected_id!r}")
    if raw.get("draft") is not False:
        errors.append("draft is not false")
    if raw.get("prerelease") is not True:
        errors.append("prerelease is not true")
    if raw.get("target_commitish") != TARGET_COMMIT:
        errors.append(f"target_commitish={raw.get('target_commitish')!r}")
    assets = raw.get("assets")
    if not isinstance(assets, list):
        raise ValueError("assets is not a list")
    parsed: list[dict[str, Any]] = []
    seen: set[str] = set()
    for asset in assets:
        if not isinstance(asset, dict):
            errors.append("non-dict asset")
            continue
        name = asset.get("name")
        size = asset.get("size")
        digest = asset.get("digest")
        state = asset.get("state")
        if not isinstance(name, str) or "/" in name or "\\" in name or name in ("", ".", ".."):
            errors.append(f"unsafe asset name {name!r}")
            continue
        if name in seen:
            errors.append(f"duplicate asset {name}")
            continue
        seen.add(name)
        if not is_int(size) or size <= 0:
            errors.append(f"{name}: bad size {size!r}")
            continue
        if not isinstance(digest, str) or not digest.startswith("sha256:") or not is_hash(digest[7:]):
            errors.append(f"{name}: bad digest {digest!r}")
            continue
        if state != "uploaded":
            errors.append(f"{name}: state={state!r}")
            continue
        parsed.append({"name": name, "size": size, "sha256": digest[7:], "id": asset.get("id"),
                       "browser_download_url": asset.get("browser_download_url")})
    return {
        "tag": expected_tag,
        "id": raw.get("id"),
        "published_at": raw.get("published_at"),
        "target_commitish": raw.get("target_commitish"),
        "prerelease": raw.get("prerelease"),
        "draft": raw.get("draft"),
        "asset_count": len(assets),
        "total_bytes": sum(a["size"] for a in parsed),
        "assets": parsed,
        "errors": errors,
    }


def parse_sha256sums(text: str) -> dict[str, Any]:
    """Parse ``<64hex>  <name>`` lines plus ``#`` comments (p30 format)."""
    entries: list[tuple[str, str]] = []
    errors: list[str] = []
    comments: list[str] = []
    seen: set[str] = set()
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            comments.append(line)
            continue
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](.+)", line)
        if not match:
            errors.append(f"line {lineno}: malformed {raw!r}")
            continue
        digest, name = match.group(1), match.group(2).strip()
        if name.startswith("/") or ".." in name.split("/") or "\\" in name:
            errors.append(f"line {lineno}: unsafe name {name!r}")
            continue
        if name in seen:
            errors.append(f"line {lineno}: duplicate {name}")
            continue
        seen.add(name)
        entries.append((digest, name))
    return {"entries": entries, "comments": comments, "errors": errors}


def parse_build_info(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            out.setdefault("__malformed__", line)
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def parse_pkgtool_validate(log: str) -> dict[str, Any]:
    ok_lines = [ln for ln in log.splitlines() if re.search(r"\[OK\]", ln)]
    fail_lines = [ln for ln in log.splitlines() if re.search(r"\[FAIL\]", ln)]
    lines = [ln.strip() for ln in log.splitlines() if ln.strip()]
    return {
        "ok": len(ok_lines),
        "fail": len(fail_lines),
        "last_line": lines[-1] if lines else "",
        "has_hash_25": sum(1 for ln in ok_lines if "(Hash)" in ln) == 25,
        "has_limit_1": sum(1 for ln in ok_lines if "(Limit)" in ln) == 1,
        "has_signature_2": sum(1 for ln in ok_lines if "(Signature)" in ln) == 2,
        "has_debug_rif": any("(Signature) Debug RIF Signature @ 0x29A50" in ln for ln in ok_lines),
        "has_pkg_size": any("(Limit) PKG Size @ 0x418" in ln for ln in ok_lines),
    }


def parse_pkgtool_listentries(log: str) -> dict[str, Any]:
    entries = []
    for raw in log.splitlines():
        line = raw.strip()
        if not line.startswith("0x"):
            continue
        match = re.match(r"^0x[0-9A-Fa-f]+\s+0x[0-9A-Fa-f]+\s+[0-9A-Fa-f]+\s+\d+.*?\s+(\S+)$", line)
        if match:
            entries.append(match.group(1))
    return {"count": len(entries), "names": entries,
            "has_param_sfo": "PARAM_SFO" in entries,
            "has_icon0_png": "ICON0_PNG" in entries,
            "has_digests": "DIGESTS" in entries}


def join_and_hash(parts: list[Path], out_path: Path) -> dict[str, Any]:
    digest = hashlib.sha256()
    total = 0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as out:
        for part in parts:
            with part.open("rb") as handle:
                while True:
                    block = handle.read(READ_BLOCK)
                    if not block:
                        break
                    out.write(block)
                    digest.update(block)
                    total += len(block)
    with out_path.open("rb") as handle:
        magic = handle.read(4).hex()
    return {"bytes": total, "sha256": digest.hexdigest(), "magic": magic}


def verify_bundle_manifest(manifest: Any, bundle_dir: Path, metadata: dict[str, Any]) -> dict[str, Any]:
    """Structural verification of a bundle manifest against staged release files."""
    errors: list[str] = []
    if not isinstance(manifest, dict):
        return {"ok": False, "errors": ["manifest is not a JSON object"]}
    if manifest.get("schema") != "dg.asset-manifest/1":
        errors.append(f"schema={manifest.get('schema')!r}")
    if manifest.get("build_id") != "game-bundle-v2":
        errors.append(f"build_id={manifest.get('build_id')!r}")
    packs = manifest.get("packs")
    entries = manifest.get("entries")
    if not isinstance(packs, list) or len(packs) != 10:
        errors.append(f"packs len={len(packs) if isinstance(packs, list) else None}")
        packs = packs if isinstance(packs, list) else []
    if not isinstance(entries, list) or len(entries) != 2681:
        errors.append(f"entries len={len(entries) if isinstance(entries, list) else None}")
        entries = entries if isinstance(entries, list) else []

    pack_bytes_by_id: dict[str, int] = {}
    pack_hashes: dict[str, str] = {}
    pack_ok = 0
    for pack in packs:
        if not isinstance(pack, dict):
            errors.append("non-dict pack")
            continue
        pid = pack.get("id")
        rel = pack.get("path")
        pbytes = pack.get("bytes")
        psha = pack.get("sha256")
        if not isinstance(pid, str) or pid not in BUNDLE_PACKS:
            errors.append(f"unexpected pack id {pid!r}")
            continue
        if rel != f"packs/{pid}.dgpack":
            errors.append(f"pack {pid}: path={rel!r}")
        if not is_int(pbytes) or not is_hash(psha):
            errors.append(f"pack {pid}: bad bytes/sha")
            continue
        exp_bytes, exp_sha = BUNDLE_PACKS[pid]
        if (pbytes, psha) != (exp_bytes, exp_sha):
            errors.append(f"pack {pid}: manifest bytes/sha {pbytes}/{psha[:12]} != pinned")
            continue
        staged = bundle_dir / f"{pid}.dgpack"
        if not staged.is_file():
            errors.append(f"pack {pid}: missing staged file")
            continue
        if staged.stat().st_size != pbytes or metadata.get(staged.name, {}).get("sha256") != psha:
            errors.append(f"pack {pid}: staged size/sha mismatch")
            continue
        pack_ok += 1
        pack_bytes_by_id[pid] = pbytes
        pack_hashes[pid] = psha

    pack_bytes = 0
    packed_count = 0
    loose_count = 0
    loose_bytes = 0
    loose_entries: dict[str, tuple[int, str]] = {}
    pack_overflow = 0
    bad_entries = 0
    for entry in entries:
        if not isinstance(entry, dict):
            bad_entries += 1
            continue
        storage = entry.get("storage")
        size = entry.get("size")
        sha = entry.get("sha256")
        path = entry.get("path")
        if not isinstance(path, str) or not is_int(size) or size < 0 or not is_hash(sha):
            bad_entries += 1
            continue
        if storage == "pack":
            pid = entry.get("pack")
            offset = entry.get("offset")
            if pid not in pack_bytes_by_id or not is_int(offset) or offset < 0:
                bad_entries += 1
                continue
            if offset + size > pack_bytes_by_id[pid]:
                pack_overflow += 1
            packed_count += 1
        elif storage == "loose":
            name = path.split("/")[-1]
            loose_entries[name] = (size, sha)
            loose_count += 1
            loose_bytes += size
        else:
            bad_entries += 1
    for pid, pbytes in pack_bytes_by_id.items():
        pack_bytes += pbytes

    errors.extend([] if pack_ok == 10 else [f"packs ok={pack_ok}/10"])
    errors.extend([] if pack_bytes == BUNDLE_TOTALS["pack_bytes"] else [f"pack_bytes={pack_bytes}"])
    errors.extend([] if packed_count == BUNDLE_TOTALS["entries_packed"] else [f"packed={packed_count}"])
    errors.extend([] if loose_count == BUNDLE_TOTALS["entries_loose"] else [f"loose={loose_count}"])
    errors.extend([] if loose_bytes == BUNDLE_TOTALS["loose_bytes"] else [f"loose_bytes={loose_bytes}"])
    errors.extend([] if bad_entries == 0 else [f"bad_entries={bad_entries}"])
    errors.extend([] if pack_overflow == 0 else [f"pack_overflow={pack_overflow}"])
    # every staged movie must equal a manifest loose entry (size+sha)
    movie_files = sorted(p for p in bundle_dir.iterdir() if p.name.startswith("movie_") and p.suffix == ".mp4")
    for movie in movie_files:
        meta = metadata.get(movie.name, {})
        if loose_entries.get(movie.name) != (meta.get("bytes"), meta.get("sha256")):
            errors.append(f"loose mismatch {movie.name}")
            break
    if len(movie_files) != 85:
        errors.append(f"movie files={len(movie_files)}")
    return {
        "ok": not errors,
        "errors": errors,
        "packs_verified": pack_ok,
        "pack_bytes": pack_bytes,
        "packed_entries": packed_count,
        "loose_entries": loose_count,
        "loose_bytes": loose_bytes,
        "loose_movies_verified": len(movie_files),
        "total_bytes": pack_bytes + loose_bytes,
        "budget_compliant": (pack_bytes + loose_bytes) <= BUNDLE_TOTALS["budget_bytes"],
    }


def git_capture(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def parse_psf(data: bytes) -> dict[str, Any]:
    """Parse a PS4 param.sfo (PSF) blob into field -> value/hex map."""
    import struct
    errors: list[str] = []
    if len(data) < 20 or data[:4] != b"\x00PSF":
        return {"ok": False, "errors": ["bad PSF magic"], "fields": {}, "count": 0}
    version, key_off, data_off, count = struct.unpack("<IIII", data[4:20])
    fields: dict[str, str] = {}
    if key_off >= len(data) or data_off >= len(data) or count > 64:
        return {"ok": False, "errors": ["bad PSF offsets"], "fields": {}, "count": count}
    for i in range(count):
        base = 20 + i * 16
        if base + 16 > len(data):
            errors.append("truncated index")
            break
        k_off, k_fmt, k_len, k_max, d_off = struct.unpack("<HHIII", data[base:base + 16])
        key_start = key_off + k_off
        key_end = data.find(b"\x00", key_start)
        if key_start >= len(data) or key_end < 0:
            errors.append(f"bad key offset at {i}")
            continue
        key = data[key_start:key_end].decode("utf-8", "replace")
        val_start = data_off + d_off
        if val_start + k_max > len(data):
            errors.append(f"bad data offset for {key}")
            continue
        raw = data[val_start:val_start + k_max]
        if k_fmt == 0x0204:
            fields[key] = raw.split(b"\x00", 1)[0].decode("utf-8", "replace")
        else:
            fields[key] = raw[:k_len].hex()
    return {"ok": not errors, "errors": errors, "fields": fields, "count": count,
            "version": version, "bytes": len(data), "sha256": sha256_bytes(data)}


# ---------------------------------------------------------------------------
# Main verification
# ---------------------------------------------------------------------------

def run_verification(args: argparse.Namespace) -> int:
    staging = Path(args.staging_dir).resolve()
    repo = Path(args.repo_root).resolve()
    work = Path(args.work_dir).resolve() if args.work_dir else staging / "work"
    checks = Checks()
    evidence: dict[str, Any] = {"schema": SCHEMA, "generated_utc": utc_now(), "staging_dir": str(staging)}

    # ---- API metadata + full asset re-hash --------------------------------
    releases_out: dict[str, Any] = {}
    api_assets: dict[str, dict[str, dict[str, Any]]] = {}
    for tag, spec in RELEASES.items():
        api_path = staging / "api" / f"{tag}.json"
        if not checks.add(f"api.{tag}.file", api_path.is_file(), str(api_path)):
            continue
        raw = json.loads(api_path.read_text(encoding="utf-8"))
        try:
            meta = parse_release_api(raw, tag, spec["id"])
        except Exception as exc:  # noqa: BLE001
            checks.add(f"api.{tag}.parse", False, str(exc))
            continue
        checks.add(f"api.{tag}.identity", not meta["errors"], "; ".join(meta["errors"]) or "ok")
        checks.eq(f"api.{tag}.asset_count", meta["asset_count"], spec["asset_count"])
        checks.eq(f"api.{tag}.total_bytes", meta["total_bytes"], spec["total_bytes"])
        subdir = staging / spec["dir"]
        api_assets[tag] = {a["name"]: a for a in meta["assets"]}
        asset_records: list[dict[str, Any]] = []
        missing = sorted(set(api_assets[tag]) - {p.name for p in subdir.iterdir() if p.is_file()}) if subdir.is_dir() else sorted(api_assets[tag])
        extra = sorted({p.name for p in subdir.iterdir() if p.is_file()} - set(api_assets[tag])) if subdir.is_dir() else []
        checks.add(f"download.{tag}.name_set", not missing and not extra,
                   f"missing={missing[:5]} extra={extra[:5]}")
        matched = 0
        size_bad: list[str] = []
        sha_bad: list[str] = []
        local_bytes = 0
        for name in sorted(api_assets[tag]):
            asset = api_assets[tag][name]
            path = subdir / name
            if not path.is_file():
                continue
            size = path.stat().st_size
            local_bytes += size
            digest = sha256_file(path)
            size_ok = size == asset["size"]
            sha_ok = digest == asset["sha256"]
            if not size_ok:
                size_bad.append(name)
            if not sha_ok:
                sha_bad.append(name)
            if size_ok and sha_ok:
                matched += 1
            asset_records.append({"name": name, "bytes": size, "sha256": digest,
                                  "github_digest": asset["sha256"], "match": size_ok and sha_ok})
        checks.add(f"download.{tag}.sizes", not size_bad, f"mismatches={size_bad[:5]}")
        checks.add(f"download.{tag}.sha256", not sha_bad, f"mismatches={sha_bad[:5]}")
        checks.eq(f"download.{tag}.matched", matched, spec["asset_count"])
        checks.eq(f"download.{tag}.total_bytes", local_bytes, spec["total_bytes"])
        releases_out[tag] = {k: meta[k] for k in ("tag", "id", "published_at", "target_commitish", "prerelease", "draft",
                                                  "asset_count", "total_bytes")}
        releases_out[tag]["download_verified"] = {"matched": matched, "total": spec["asset_count"],
                                                  "all_ok": matched == spec["asset_count"], "assets": asset_records}

    # ---- PKG release directory -------------------------------------------
    pkg_dir = staging / "pkg"
    pkg_out: dict[str, Any] = {}
    for name, (exp_bytes, exp_sha) in PKG_FILES.items():
        path = pkg_dir / name
        ok = path.is_file() and path.stat().st_size == exp_bytes and sha256_file(path) == exp_sha
        checks.add(f"pkg.file.{name}", ok, f"bytes={path.stat().st_size if path.is_file() else None} sha_pinned={exp_sha[:12]}")

    pkg_assets = api_assets.get(PKG_TAG, {})
    checks.eq("pkg.api_asset_names", sorted(pkg_assets), sorted(list(PKG_FILES) + [PART_AA[0], PART_AB[0]]))

    release_manifest = json.loads((pkg_dir / "release-manifest.json").read_text(encoding="utf-8"))
    checks.eq("pkg.release_manifest.schema", release_manifest.get("schema"), "dg.ps4-release-split/1")
    pkg_obj = release_manifest.get("package", {})
    checks.eq("pkg.release_manifest.package", (pkg_obj.get("name"), pkg_obj.get("bytes"), pkg_obj.get("sha256"), pkg_obj.get("magic")),
              (PKG_NAME, PKG_BYTES, PKG_SHA256, PKG_MAGIC))
    part_o = release_manifest.get("parts", [])
    checks.eq("pkg.release_manifest.parts", [(p.get("name"), p.get("bytes"), p.get("sha256")) for p in part_o],
              [(PART_AA[0], PART_AA[1], PART_AA[2]), (PART_AB[0], PART_AB[1], PART_AB[2])])
    split_o = release_manifest.get("split", {})
    checks.add("pkg.release_manifest.split",
               split_o.get("part_count") == 2 and split_o.get("chunk_bytes") == CHUNK_BYTES
               and all(part_o[i].get("bytes", 0) <= MAX_PART_BYTES for i in range(len(part_o))),
               f"part_count={split_o.get('part_count')} chunk={split_o.get('chunk_bytes')}")
    files_ok = True
    for rec in release_manifest.get("files", []):
        p = pkg_dir / rec.get("name", "")
        if not p.is_file() or p.stat().st_size != rec.get("bytes") or sha256_file(p) != rec.get("sha256"):
            files_ok = False
    checks.add("pkg.release_manifest.files", files_ok and len(release_manifest.get("files", [])) == 3,
               f"count={len(release_manifest.get('files', []))}")

    sums = parse_sha256sums((pkg_dir / "SHA256SUMS.txt").read_text(encoding="utf-8"))
    checks.add("pkg.sha256sums.parse", not sums["errors"], "; ".join(sums["errors"]) or "ok")
    # SHA256SUMS.txt cannot hash itself; it covers the 2 parts + 3 shipped files + release-manifest.json
    expected_sum_names = {PART_AA[0], PART_AB[0], *(n for n in PKG_FILES if n != "SHA256SUMS.txt")}
    checks.eq("pkg.sha256sums.coverage", sorted(n for _, n in sums["entries"]), sorted(expected_sum_names))
    sum_map = {n: d for d, n in sums["entries"]}
    sums_bad = [n for n, d in sum_map.items() if not (pkg_dir / n).is_file() or sha256_file(pkg_dir / n) != d]
    checks.add("pkg.sha256sums.hashes", not sums_bad, f"mismatches={sums_bad}")
    header_ok = any(re.search(rf"full_package={re.escape(PKG_NAME)} bytes={PKG_BYTES} sha256={PKG_SHA256}", c) for c in sums["comments"])
    checks.add("pkg.sha256sums.full_package_header", header_ok, f"comments={len(sums['comments'])}")

    report = json.loads((pkg_dir / "package-report.json").read_text(encoding="utf-8"))
    checks.eq("pkg.report.identity",
              (report.get("schema"), report.get("mode"), report.get("dry_run"), report.get("status")),
              ("dg.ps4-package-report/1", "full", False, "ok"))
    app_o = report.get("app", {})
    elf_o = app_o.get("elf", {})
    eboot_o = app_o.get("eboot", {})
    checks.eq("pkg.report.app.elf",
              (elf_o.get("bytes"), elf_o.get("sha256"), elf_o.get("magic")),
              (ELF_BYTES, ELF_SHA256, "7f454c46"))
    checks.eq("pkg.report.app.eboot",
              (eboot_o.get("bytes"), eboot_o.get("sha256"), eboot_o.get("magic"), app_o.get("fself")),
              (EBOOT_BYTES, EBOOT_SHA256, FSELF_MAGIC, "created-from-elf"))
    rpkg = report.get("package", {})
    checks.eq("pkg.report.package",
              (rpkg.get("name"), rpkg.get("bytes"), rpkg.get("sha256"), rpkg.get("magic")),
              (PKG_NAME, PKG_BYTES, PKG_SHA256, PKG_MAGIC))
    bundle_o = report.get("bundle", {})
    counts_o = bundle_o.get("counts", {})
    totals_o = bundle_o.get("totals", {})
    ref_o = bundle_o.get("reference", {})
    ref_meta = ref_o.get("reference_meta", {}) if isinstance(ref_o.get("reference_meta"), dict) else {}
    checks.add("pkg.report.bundle.counts",
               counts_o.get("packs") == 10 and counts_o.get("entries") == 2681 and counts_o.get("loose_entries") == 85
               and counts_o.get("packed_entries") == 2596 and counts_o.get("loose_hashes_verified") == 85,
               json.dumps(counts_o, sort_keys=True))
    checks.add("pkg.report.bundle.totals",
               totals_o.get("pack_bytes") == BUNDLE_TOTALS["pack_bytes"]
               and totals_o.get("loose_bytes") == BUNDLE_TOTALS["loose_bytes"]
               and totals_o.get("total_bytes") == BUNDLE_TOTALS["total_bytes"]
               and totals_o.get("budget_bytes") == BUNDLE_TOTALS["budget_bytes"]
               and totals_o.get("budget_compliant") is True
               and totals_o.get("budget_headroom") == BUNDLE_TOTALS["headroom_bytes"],
               json.dumps(totals_o, sort_keys=True))
    checks.add("pkg.report.bundle.reference",
               ref_o.get("reference_verified") is True
               and ref_o.get("reference_kind") == "versioned-reference-json"
               and ref_o.get("reference_label") == "bundle-uniform720-v2"
               and ref_o.get("allow_nonreference") is False
               and ref_meta.get("reference_file_sha256") == REFERENCE_FILE_SHA256
               and ref_meta.get("schema") == "dg.ps4-bundle-reference/1",
               f"verified={ref_o.get('reference_verified')} label={ref_o.get('reference_label')} ref_sha={ref_meta.get('reference_file_sha256')}")
    val_o = report.get("validation", {})
    pv = rpkg.get("pkg_validate", {})
    pl = rpkg.get("pkg_listentries", {})
    ex = val_o.get("pkg_extract", {})
    checks.add("pkg.report.validation.reference", val_o.get("reference_verified") is True, str(val_o.get("reference_verified")))
    checks.add("pkg.report.validation.pkg_validate",
               pv.get("exit_code") == 0 and pv.get("ok_checks") == 28 and pv.get("fail_checks") == 0
               and pv.get("ok_types") == {"Hash": 25, "Limit": 1, "Signature": 2},
               json.dumps({k: pv.get(k) for k in ("exit_code", "ok_checks", "fail_checks", "ok_types")}, sort_keys=True))
    checks.add("pkg.report.validation.listentries",
               is_int(pl.get("entries")) and pl.get("entries", 0) >= 14
               and pl.get("has_param_sfo") is True and pl.get("has_icon0_png") is True,
               json.dumps({k: pl.get(k) for k in ("entries", "has_param_sfo", "has_icon0_png")}, sort_keys=True))
    checks.add("pkg.report.validation.extract",
               ex.get("exit_code") == 0 and ex.get("checked_files") == 106 and ex.get("matched_files") == 106
               and ex.get("mismatches") == [] and ex.get("root") == "uroot",
               json.dumps({k: ex.get(k) for k in ("exit_code", "checked_files", "matched_files", "mismatches")}, sort_keys=True))
    bm_val = val_o.get("bundle_manifest", {})
    budget_val = val_o.get("budget", {})
    checks.add("pkg.report.validation.bundle_budget",
               bm_val.get("exit_code") == 0 and bm_val.get("verify_payloads") is True
               and budget_val.get("compliant") is True and budget_val.get("total_bytes") == BUNDLE_TOTALS["total_bytes"],
               f"bundle_manifest={bm_val.get('exit_code')}/{bm_val.get('verify_payloads')} budget={budget_val.get('compliant')}/{budget_val.get('total_bytes')}")
    staging_files = report.get("staging", {}).get("files", [])
    checks.eq("pkg.report.staging.count", (len(staging_files), report.get("staging", {}).get("file_count")), (108, 108))
    staging_map = {rec.get("path"): rec for rec in staging_files if isinstance(rec, dict)}
    staging_schema_ok = all(is_hash(r.get("sha256")) and is_int(r.get("bytes")) and isinstance(r.get("path"), str)
                            for r in staging_files)
    checks.add("pkg.report.staging.records", staging_schema_ok and len(staging_map) == 108, f"records={len(staging_map)}")
    anchors_ok = (
        staging_map.get("eboot.bin", {}).get("sha256") == EBOOT_SHA256
        and staging_map.get("assets/manifest.json", {}).get("sha256") == BUNDLE_META["manifest.json"][1]
        and staging_map.get("sce_sys/param.sfo", {}).get("sha256") == rpkg.get("sfo", {}).get("sha256")
        and staging_map.get("sce_sys/icon0.png", {}).get("sha256") == "594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e"
        and staging_map.get("assets/shaders/clear.frag.sb", {}).get("sha256") == "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"
        and staging_map.get("assets/prepared_movies_manifest.json", {}).get("sha256") == "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
    )
    checks.add("pkg.report.staging.anchors", anchors_ok, "eboot/manifest/param.sfo/icon0/shader/movies_manifest")

    build_info = parse_build_info((pkg_dir / "build-info.txt").read_text(encoding="utf-8"))
    bi_expect = {
        "openorbis_version": "v0.5.4",
        "openorbis_sha256": "3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526",
        "render_ps4_gnm": "ON",
        "package_mode": "full",
        "package_dry_run": "0",
        "elf_bytes": str(ELF_BYTES),
        "elf_sha256": ELF_SHA256,
        "eboot_bytes": str(EBOOT_BYTES),
        "eboot_sha256": EBOOT_SHA256,
        "pkg_name": PKG_NAME,
        "pkg_bytes": str(PKG_BYTES),
        "pkg_sha256": PKG_SHA256,
        "pkg_magic": PKG_MAGIC,
        "bundle_build_id": "game-bundle-v2",
        "bundle_manifest_sha256": BUNDLE_META["manifest.json"][1],
        "bundle_packs": "10",
        "bundle_entries": "2681",
        "bundle_loose_entries": "85",
        "bundle_pack_bytes": str(BUNDLE_TOTALS["pack_bytes"]),
        "bundle_loose_bytes": str(BUNDLE_TOTALS["loose_bytes"]),
        "bundle_total_bytes": str(BUNDLE_TOTALS["total_bytes"]),
        "bundle_budget_bytes": str(BUNDLE_TOTALS["budget_bytes"]),
        "bundle_budget_headroom": str(BUNDLE_TOTALS["headroom_bytes"]),
        "bundle_budget_compliant": "true",
        "bundle_reference_verified": "true",
        "bundle_reference_label": "bundle-uniform720-v2",
        "pkg_validate_ok_checks": "28",
        "pkg_validate_fail_checks": "0",
        "pkg_extract_checked_files": "106",
        "pkg_extract_matched_files": "106",
        "split_release": "1",
        "split_chunk_bytes": "1992294400",
    }
    bi_bad = [k for k, v in bi_expect.items() if build_info.get(k) != v]
    checks.add("pkg.build_info.keys", not bi_bad, f"mismatches={bi_bad}")
    checks.add("pkg.build_info.p21_shader_dir", "p21_runtime_out" in build_info.get("shader_dir", ""),
               build_info.get("shader_dir", ""))
    pkg_out["build_info"] = {k: build_info.get(k) for k in sorted(bi_expect)}

    reproduce_text = (pkg_dir / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    rep_needles = [
        f"repo_commit_at_build='{TARGET_COMMIT}'",
        "mode=full dry_run=0",
        "split_release=1 split_chunk_bytes=1992294400",
        f"observed.pkg_sha256={PKG_SHA256}",
        f"observed.pkg_bytes={PKG_BYTES}",
        f"observed.eboot_sha256={EBOOT_SHA256}",
        "observed.bundle_build_id=game-bundle-v2",
        "observed.bundle_reference_label=bundle-uniform720-v2",
    ]
    rep_missing = [n for n in rep_needles if n not in reproduce_text]
    checks.add("pkg.reproduce.provenance", not rep_missing, f"missing={rep_missing}")
    pkg_out["reproduce"] = {"bytes": len(reproduce_text.encode("utf-8")), "provenance_ok": not rep_missing}

    pkg_out["release_manifest"] = {
        "schema": release_manifest.get("schema"),
        "package": pkg_obj,
        "parts": part_o,
        "chunk_bytes": split_o.get("chunk_bytes"),
        "part_count": split_o.get("part_count"),
        "generated_utc": release_manifest.get("generated_utc"),
    }
    pkg_out["package_report"] = {
        "schema": report.get("schema"), "mode": report.get("mode"), "status": report.get("status"),
        "generated_utc": report.get("generated_utc"),
        "app": {"elf": {"bytes": elf_o.get("bytes"), "sha256": elf_o.get("sha256"), "magic": elf_o.get("magic")},
                "eboot": {"bytes": eboot_o.get("bytes"), "sha256": eboot_o.get("sha256"), "magic": eboot_o.get("magic")},
                "fself": app_o.get("fself")},
        "package": {"name": rpkg.get("name"), "bytes": rpkg.get("bytes"), "sha256": rpkg.get("sha256"),
                    "magic": rpkg.get("magic"), "pkg_validate": pv, "pkg_listentries": pl,
                    "sfo_sha256": rpkg.get("sfo", {}).get("sha256")},
        "bundle": {"counts": counts_o, "totals": totals_o,
                   "reference": {"reference_verified": ref_o.get("reference_verified"),
                                 "reference_kind": ref_o.get("reference_kind"),
                                 "reference_label": ref_o.get("reference_label"),
                                 "reference_file_sha256": ref_meta.get("reference_file_sha256")}},
        "validation": {"reference_verified": val_o.get("reference_verified"), "pkg_extract": ex,
                       "bundle_manifest": bm_val, "budget": budget_val},
        "staging": {"file_count": len(staging_files),
                    "asset_file_count": report.get("staging", {}).get("asset_file_count"),
                    "extra_asset_file_count": report.get("staging", {}).get("extra_asset_file_count")},
    }

    # ---- Join + hash PKG parts -------------------------------------------
    joined_dir = work / "joined"
    joined_path = joined_dir / PKG_NAME
    parts_paths = [pkg_dir / PART_AA[0], pkg_dir / PART_AB[0]]
    if all(p.is_file() for p in parts_paths):
        joined = join_and_hash(parts_paths, joined_path)
    else:
        joined = {"bytes": 0, "sha256": "", "magic": ""}
    checks.eq("join.bytes", joined["bytes"], PKG_BYTES)
    checks.eq("join.sha256", joined["sha256"], PKG_SHA256)
    checks.eq("join.magic", joined["magic"], PKG_MAGIC)
    checks.add("join.anchors",
               joined["sha256"] == pkg_obj.get("sha256") == report.get("package", {}).get("sha256")
               and build_info.get("pkg_sha256") == joined["sha256"]
               and header_ok,
               "joined == release-manifest == package-report == build-info == SHA256SUMS header")
    pkg_out["joined_pkg"] = {"path": str(joined_path), "bytes": joined["bytes"], "sha256": joined["sha256"],
                             "magic": joined["magic"], "expected_sha256": PKG_SHA256,
                             "expected_bytes": PKG_BYTES, "match": joined["sha256"] == PKG_SHA256 and joined["bytes"] == PKG_BYTES}
    pkg_out["staging_files_expected"] = len(staging_map)

    # ---- PkgTool validate / listentries / extract ------------------------
    pkgtool_out: dict[str, Any] = {"provided": bool(args.pkgtool)}
    extract_dir = work / "extract"
    entries_dir = work / "entries"
    if args.pkgtool and joined["sha256"] == PKG_SHA256:
        pkgtool = Path(args.pkgtool).resolve()
        checks.add("pkgtool.present", pkgtool.is_file(), str(pkgtool))
        pkgtool_out["path"] = str(pkgtool)
        pkgtool_out["sha256"] = sha256_file(pkgtool) if pkgtool.is_file() else None
        env = dict(os.environ)
        env.setdefault("DOTNET_ROLL_FORWARD", "Major")
        env.setdefault("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")
        logs_dir = work / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)

        def run_pt(verb_args: list[str], name: str, timeout: int = 600) -> tuple[int, str]:
            proc = subprocess.run([str(pkgtool), *verb_args], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", env=env, timeout=timeout)
            text = (proc.stdout or "") + (proc.stderr or "")
            (logs_dir / f"{name}.log").write_text(text, encoding="utf-8")
            return proc.returncode, text

        rc, text = run_pt(["pkg_validate", str(joined_path)], "pkg_validate")
        val = parse_pkgtool_validate(text)
        checks.add("pkgtool.validate.exit", rc == 0, f"exit={rc}")
        checks.add("pkgtool.validate.counts", val["ok"] == 28 and val["fail"] == 0,
                   f"ok={val['ok']} fail={val['fail']} last={val['last_line']!r}")
        checks.add("pkgtool.validate.types", val["has_hash_25"] and val["has_limit_1"] and val["has_signature_2"]
                   and val["has_debug_rif"] and val["has_pkg_size"], json.dumps(val, sort_keys=True))
        pkgtool_out["validate"] = {"exit_code": rc, **val,
                                   "log_sha256": sha256_file(logs_dir / "pkg_validate.log")}

        rc, text = run_pt(["pkg_listentries", str(joined_path)], "pkg_listentries")
        le = parse_pkgtool_listentries(text)
        checks.add("pkgtool.listentries", rc == 0 and le["count"] == 14 and le["has_param_sfo"] and le["has_icon0_png"]
                   and le["has_digests"], f"exit={rc} count={le['count']} names={le['names']}")
        pkgtool_out["listentries"] = {"exit_code": rc, **le,
                                      "log_sha256": sha256_file(logs_dir / "pkg_listentries.log")}

        if extract_dir.exists():
            shutil.rmtree(extract_dir)
        extract_dir.mkdir(parents=True, exist_ok=True)
        rc, text = run_pt(["pkg_extract", "--verbose", str(joined_path), str(extract_dir)], "pkg_extract")
        checks.add("pkgtool.extract.exit", rc == 0, f"exit={rc}")
        root = extract_dir / "uroot"
        extracted: dict[str, Path] = {}
        if root.is_dir():
            extracted = {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}
        missing: list[str] = []
        mismatches: list[str] = []
        matched = 0
        for rel, rec in staging_map.items():
            path = extracted.get(rel)
            if path is None:
                missing.append(rel)
                continue
            if path.stat().st_size != rec.get("bytes") or sha256_file(path) != rec.get("sha256"):
                mismatches.append(rel)
            else:
                matched += 1
        expected_missing = sorted(k for k, v in staging_map.items() if v.get("header_entry") is True)
        checks.eq("pkgtool.extract.missing_only_header_entries", sorted(missing), expected_missing)
        checks.eq("pkgtool.extract.matched", matched, 106)
        checks.add("pkgtool.extract.mismatches", not mismatches, f"mismatches={mismatches[:5]}")
        expected_extracted = {k for k, v in staging_map.items() if not v.get("header_entry")} | {"sce_sys/keystone"}
        checks.eq("pkgtool.extract.file_set", sorted(extracted), sorted(expected_extracted))
        eboot_path = extracted.get("eboot.bin")
        eboot_sha = sha256_file(eboot_path) if eboot_path else None
        eboot_magic = eboot_path.open("rb").read(4).hex() if eboot_path else ""
        checks.add("pkgtool.extract.eboot",
                   eboot_path is not None and eboot_path.stat().st_size == EBOOT_BYTES
                   and eboot_sha == EBOOT_SHA256 and eboot_magic == FSELF_MAGIC,
                   f"bytes={eboot_path.stat().st_size if eboot_path else None} sha={eboot_sha} magic={eboot_magic}")
        manifest_ext = extracted.get("assets/manifest.json")
        checks.add("pkgtool.extract.bundle_manifest_anchor",
                   manifest_ext is not None and sha256_file(manifest_ext) == BUNDLE_META["manifest.json"][1],
                   f"sha={sha256_file(manifest_ext) if manifest_ext else None}")

        # header entries 9 (PARAM_SFO) / 13 (ICON0_PNG) via pkg_extractentry.
        # PkgTool pkg_build re-emits the SFO as the PKG PARAM_SFO entry (1076 B,
        # adding PUBTOOLINFO/PUBTOOLVER), so entry 9 is checked semantically
        # against package-report package.sfo.fields + metadata instead of by
        # byte-equality with the staged 504-byte param.sfo.
        entries_dir.mkdir(parents=True, exist_ok=True)
        entry_out: dict[str, Any] = {}
        out_icon = entries_dir / "icon0.png"
        if out_icon.exists():
            out_icon.unlink()
        rc_i, _ = run_pt(["pkg_extractentry", str(joined_path), "13", str(out_icon)], "pkg_extractentry_13")
        icon_sha = sha256_file(out_icon) if out_icon.is_file() else None
        icon_bytes = out_icon.stat().st_size if out_icon.is_file() else None
        icon_exp = staging_map.get("sce_sys/icon0.png", {})
        icon_ok = rc_i == 0 and icon_sha == icon_exp.get("sha256") and icon_bytes == icon_exp.get("bytes")
        checks.add("pkgtool.extractentry.sce_sys/icon0.png", icon_ok,
                   f"exit={rc_i} sha={icon_sha} expected={icon_exp.get('sha256')}")
        entry_out["sce_sys/icon0.png"] = {"entry_id": 13, "name": "ICON0_PNG", "exit_code": rc_i,
                                          "bytes": icon_bytes, "sha256": icon_sha,
                                          "expected_sha256": icon_exp.get("sha256"), "match": icon_ok}

        out_sfo = entries_dir / "param.sfo"
        if out_sfo.exists():
            out_sfo.unlink()
        rc_s, _ = run_pt(["pkg_extractentry", str(joined_path), "9", str(out_sfo)], "pkg_extractentry_9")
        psf = parse_psf(out_sfo.read_bytes()) if out_sfo.is_file() else {"ok": False, "errors": ["missing"],
                                                                         "fields": {}, "count": 0, "bytes": 0, "sha256": None}
        sfo_fields = rpkg.get("sfo", {}).get("fields", {})
        meta_fields = report.get("metadata", {})
        field_bad = [k for k, v in sfo_fields.items() if psf["fields"].get(k) != v]
        import struct as _struct
        meta_expect = {
            "APP_TYPE": _struct.pack("<I", int(meta_fields.get("app_type", -1)) & 0xFFFFFFFF).hex(),
            "ATTRIBUTE": _struct.pack("<I", int(meta_fields.get("attribute", -1)) & 0xFFFFFFFF).hex(),
            "SYSTEM_VER": _struct.pack("<I", int(meta_fields.get("system_ver", -1)) & 0xFFFFFFFF).hex(),
            "DOWNLOAD_DATA_SIZE": _struct.pack("<I", int(meta_fields.get("download_data_size", -1)) & 0xFFFFFFFF).hex(),
        }
        meta_bad = [k for k, v in meta_expect.items() if psf["fields"].get(k) != v]
        tool_fields_ok = all(k in psf["fields"] and psf["fields"][k] for k in ("PUBTOOLINFO", "PUBTOOLVER"))
        sfo_ok = (rc_s == 0 and psf["ok"] and not field_bad and not meta_bad and tool_fields_ok
                  and psf["count"] == 12)
        checks.add("pkgtool.extractentry.sce_sys/param.sfo", sfo_ok,
                   f"exit={rc_s} bytes={psf.get('bytes')} count={psf.get('count')} field_bad={field_bad} meta_bad={meta_bad} tool_fields={tool_fields_ok}")
        entry_out["sce_sys/param.sfo"] = {
            "entry_id": 9, "name": "PARAM_SFO", "exit_code": rc_s, "bytes": psf.get("bytes"),
            "sha256": psf.get("sha256"), "count": psf.get("count"), "fields": psf["fields"],
            "staged_param_sfo_sha256": staging_map.get("sce_sys/param.sfo", {}).get("sha256"),
            "note": "PkgTool pkg_build re-emits the SFO (adds PUBTOOLINFO/PUBTOOLVER + padding); verified semantically vs package-report fields/metadata",
            "match": sfo_ok,
        }
        pkgtool_out["extract"] = {
            "exit_code": rc,
            "log_sha256": sha256_file(logs_dir / "pkg_extract.log"),
            "extracted_files": len(extracted),
            "staging_matched": matched,
            "staging_expected_non_header": expected_extracted.__len__() - 1,
            "missing": sorted(missing),
            "mismatches": mismatches,
            "eboot_sha256": eboot_sha,
            "eboot_bytes": eboot_path.stat().st_size if eboot_path else None,
            "keystone_sha256": sha256_file(extracted["sce_sys/keystone"]) if "sce_sys/keystone" in extracted else None,
            "entries": entry_out,
        }
    else:
        checks.add("pkgtool.provided", False, "no --pkgtool supplied or joined PKG hash mismatch; PkgTool checks not run")
    pkg_out["pkgtool"] = pkgtool_out

    # ---- Bundle release ---------------------------------------------------
    bundle_dir = staging / "bundle"
    bundle_out: dict[str, Any] = {}
    bundle_names = {p.name for p in bundle_dir.iterdir() if p.is_file()} if bundle_dir.is_dir() else set()
    expected_bundle_meta = set(BUNDLE_META)
    expected_bundle_packs = {f"{pid}.dgpack" for pid in BUNDLE_PACKS}
    expected_movies = {f"movie_{i:02d}.mp4" for i in range(85)}
    checks.eq("bundle.file_set", sorted(bundle_names),
              sorted(expected_bundle_meta | expected_bundle_packs | expected_movies))
    meta_bad = []
    metadata: dict[str, dict[str, Any]] = {}
    for name in sorted(bundle_names):
        path = bundle_dir / name
        rec = {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
        metadata[name] = rec
        if name in BUNDLE_META:
            if (rec["bytes"], rec["sha256"]) != BUNDLE_META[name]:
                meta_bad.append(name)
    checks.add("bundle.metadata.anchors", not meta_bad, f"mismatches={meta_bad}")
    checks.add("bundle.metadata.complete", expected_bundle_meta <= bundle_names,
               f"missing={sorted(expected_bundle_meta - bundle_names)}")

    bundle_sums = parse_sha256sums((bundle_dir / "SHA256SUMS").read_text(encoding="utf-8"))
    checks.add("bundle.sha256sums.parse", not bundle_sums["errors"], "; ".join(bundle_sums["errors"]) or "ok")
    sums_map = {n: d for d, n in bundle_sums["entries"]}
    expected_bundle_sum_names = ({"manifest.json"} | {f"packs/{pid}.dgpack" for pid in BUNDLE_PACKS}
                                 | {f"video/movie_{i:02d}.mp4" for i in range(85)})
    checks.eq("bundle.sha256sums.coverage", sorted(sums_map), sorted(expected_bundle_sum_names))
    sums_bad = []
    for rel, digest in sums_map.items():
        local_name = rel.split("/")[-1] if "/" in rel else rel
        rec = metadata.get(local_name)
        if not rec or rec["sha256"] != digest:
            sums_bad.append(rel)
    checks.add("bundle.sha256sums.hashes", not sums_bad, f"mismatches={sums_bad[:5]}")
    # every movie asset in the release is covered by SHA256SUMS
    movies_uncovered = sorted(n for n in expected_movies if f"video/{n}" not in sums_map)
    checks.add("bundle.sha256sums.movies_covered", not movies_uncovered, f"uncovered={movies_uncovered[:5]}")

    manifest = json.loads((bundle_dir / "manifest.json").read_text(encoding="utf-8"))
    man_res = verify_bundle_manifest(manifest, bundle_dir, metadata)
    checks.add("bundle.manifest.structural", man_res["ok"], "; ".join(man_res["errors"][:6]) or "ok")

    lock = json.loads((bundle_dir / "bundle_lock.json").read_text(encoding="utf-8"))
    lock_totals = lock.get("totals", {})
    checks.add("bundle.lock.complete",
               lock.get("schema") == "dg.game-bundle-lock/1" and lock.get("complete") is True
               and lock.get("build_id") == "game-bundle-v2"
               and lock_totals.get("entries_total") == 2681 and lock_totals.get("entries_packed") == 2596
               and lock_totals.get("entries_loose") == 85 and lock_totals.get("packs") == 10
               and lock_totals.get("pack_bytes") == BUNDLE_TOTALS["pack_bytes"]
               and lock_totals.get("loose_bytes") == BUNDLE_TOTALS["loose_bytes"]
               and lock_totals.get("total_bytes") == BUNDLE_TOTALS["total_bytes"]
               and lock_totals.get("budget_bytes") == BUNDLE_TOTALS["budget_bytes"]
               and lock_totals.get("headroom_bytes") == BUNDLE_TOTALS["headroom_bytes"]
               and lock_totals.get("budget_compliant") is True,
               json.dumps(lock_totals, sort_keys=True))
    lock_refs_ok = (lock.get("manifest", {}).get("sha256") == BUNDLE_META["manifest.json"][1]
                    and lock.get("sha256sums", {}).get("sha256") == BUNDLE_META["SHA256SUMS"][1]
                    and lock.get("sha256_index", {}).get("sha256") == BUNDLE_META["sha256_index.json"][1]
                    and len(lock.get("loose", [])) == 85 and len(lock.get("packs", [])) == 10)
    checks.add("bundle.lock.anchors", lock_refs_ok, "manifest/SHA256SUMS/sha256_index/loose/packs")

    idx = json.loads((bundle_dir / "sha256_index.json").read_text(encoding="utf-8"))
    idx_files = idx.get("files", [])
    idx_ok = (idx.get("schema") == "dg.bundle-sha256-index/1" and idx.get("algorithm") == "sha256"
              and isinstance(idx_files, list) and len(idx_files) == 96)
    idx_bad = []
    if idx_ok:
        for rec in idx_files:
            rel = rec.get("path", "")
            local_name = rel.split("/")[-1] if "/" in rel else rel
            m = metadata.get(local_name)
            if not m or m["sha256"] != rec.get("sha256") or m["bytes"] != rec.get("bytes"):
                idx_bad.append(rel)
    checks.add("bundle.sha256_index", idx_ok and not idx_bad,
               f"files={len(idx_files)} mismatches={idx_bad[:5]}")
    idx_totals = idx.get("totals", {})
    checks.add("bundle.sha256_index.totals",
               idx_totals.get("files") == 96 and idx_totals.get("bytes") == 2564321471,
               json.dumps(idx_totals, sort_keys=True))

    bundle_report = json.loads((bundle_dir / "bundle_report.json").read_text(encoding="utf-8"))
    bundle_out = {
        "asset_count": len(bundle_names),
        "total_bytes": sum(r["bytes"] for r in metadata.values()),
        "metadata": {k: metadata.get(k) for k in sorted(BUNDLE_META)},
        "sha256sums": {"entries": len(bundle_sums["entries"]), "errors": bundle_sums["errors"]},
        "manifest": {
            "schema": manifest.get("schema"), "build_id": manifest.get("build_id"),
            "game_id": manifest.get("game_id"), "asset_root": manifest.get("asset_root"),
            "manifest_bytes": metadata["manifest.json"]["bytes"],
            "manifest_sha256": metadata["manifest.json"]["sha256"],
            **{k: man_res[k] for k in ("packs_verified", "pack_bytes", "packed_entries", "loose_entries",
                                        "loose_bytes", "loose_movies_verified", "total_bytes", "budget_compliant")},
        },
        "lock": {"complete": lock.get("complete"), "build_id": lock.get("build_id"), "totals": lock_totals},
        "sha256_index": {"files": len(idx_files), "totals": idx_totals},
        "budget_report_json": metadata["budget_report.json"],
        "bundle_report_json": metadata["bundle_report.json"],
        "bundle_report_keys": sorted(bundle_report.keys()) if isinstance(bundle_report, dict) else [],
    }

    # ---- Packaged runtime provenance vs final p29/p28 runtime -------------
    git_repo = Path(args.git_repo).resolve() if args.git_repo else repo
    runtime_out: dict[str, Any] = {
        "published_elf_sha256": ELF_SHA256, "published_elf_bytes": ELF_BYTES,
        "published_eboot_sha256": EBOOT_SHA256, "published_eboot_bytes": EBOOT_BYTES,
        "packaged_build_shader_dir": build_info.get("shader_dir"),
        "p29_ref": args.p29_ref, "p21_ref": args.p21_ref, "p28_ref": args.p28_ref,
    }
    refs_ok = (git_repo / ".git").exists()
    checks.add("git.repo", refs_ok, str(git_repo))
    if refs_ok:
        observed: dict[str, Any] = {}
        for label, ref in (("p21", args.p21_ref), ("p29", args.p29_ref), ("p28", args.p28_ref)):
            res = git_capture(git_repo, ["rev-parse", "--verify", f"{ref}^{{commit}}"])
            commit = res.stdout.strip() if res.returncode == 0 else None
            g = {"ref": ref, "commit": commit}
            if commit:
                ls = git_capture(git_repo, ["ls-tree", "-r", "--name-only", commit, "src/ps4_app"])
                files = ls.stdout.splitlines() if ls.returncode == 0 else []
                g["device_markers_cpp"] = "src/ps4_app/device_markers.cpp" in files
                g["device_markers_h"] = "src/ps4_app/device_markers.h" in files
                grep_args = [x for n in P29_MARKER_NEEDLES for x in ("-e", n)]
                grep = git_capture(git_repo, ["grep", "-l", "-F", *grep_args, commit, "--", "src/"])
                hits = [ln for ln in grep.stdout.splitlines() if ln.strip()]
                g["marker_grep_files"] = len(hits)
                g["marker_grep_sample"] = hits[:6]
                rt_args = [x for n in P29_RUNTIME_ONLY_NEEDLES for x in ("-e", n)]
                grep_rt = git_capture(git_repo, ["grep", "-l", "-F", *rt_args, commit, "--", "src/ps4_app/"])
                rt_hits = [ln for ln in grep_rt.stdout.splitlines() if ln.strip()]
                g["runtime_marker_grep_files"] = len(rt_hits)
                g["runtime_marker_grep_sample"] = rt_hits[:6]
                rpt = git_capture(git_repo, ["cat-file", "-e", f"{commit}:reports/tasks/{label}.md"])
                g["report_present"] = rpt.returncode == 0
            observed[label] = g
        runtime_out["refs"] = observed
        p21 = observed["p21"]
        p29 = observed["p29"]
        p28 = observed["p28"]
        checks.add("git.p21.resolves", bool(p21.get("commit")), str(p21.get("commit")))
        checks.add("git.p29.resolves", bool(p29.get("commit")), str(p29.get("commit")))
        checks.add("git.p28.resolves", bool(p28.get("commit")), str(p28.get("commit")))
        checks.add("git.p21.no_p29_markers",
                   p21.get("device_markers_cpp") is False and p21.get("marker_grep_files") == 0
                   and p21.get("runtime_marker_grep_files") == 0,
                   f"device_markers_cpp={p21.get('device_markers_cpp')} grep_files={p21.get('marker_grep_files')} runtime_grep_files={p21.get('runtime_marker_grep_files')}")
        checks.add("git.p29.has_p29_markers",
                   p29.get("device_markers_cpp") is True and p29.get("marker_grep_files", 0) > 0
                   and p29.get("runtime_marker_grep_files", 0) > 0
                   and p29.get("report_present") is True,
                   f"device_markers_cpp={p29.get('device_markers_cpp')} grep_files={p29.get('marker_grep_files')} runtime_grep_files={p29.get('runtime_marker_grep_files')}")
        runtime_out["p28_report_present"] = bool(p28.get("report_present"))
        runtime_out["p28_status"] = "report_present" if p28.get("report_present") else "WIP_no_report"
        checks.add("git.p28.wip_no_report", p28.get("report_present") is False,
                   f"reports/tasks/p28.md present={p28.get('report_present')}")

    packaged_elf_is_p21 = ELF_SHA256 == "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
    built_from_p21_dir = "p21_runtime_out" in build_info.get("shader_dir", "")
    p29_markers_in_packaged_tree = bool(runtime_out.get("refs", {}).get("p21", {}).get("marker_grep_files", 0)) \
        if refs_ok else False
    contains_final_runtime = (not packaged_elf_is_p21) and (not built_from_p21_dir) and p29_markers_in_packaged_tree
    runtime_out.update({
        "packaged_elf_is_p21_gnm_on_elf": packaged_elf_is_p21,
        "packaged_build_uses_p21_shader_dir": built_from_p21_dir,
        "packaged_tree_has_p29_marker_emitters": p29_markers_in_packaged_tree,
        "published_pkg_contains_final_p29_p28_runtime": contains_final_runtime,
        "repack_required": not contains_final_runtime,
        "finding": (
            "Published ps4-fake-pkg-v2.0 embeds the p21 GNM-ON runtime ELF "
            f"{ELF_SHA256} (fSELF eboot {EBOOT_SHA256}); the p29 canonical device-marker "
            "emitters (origin/agent-18/p29 src/ps4_app/device_markers.*, --simulate-fatal) and "
            "the p28 runtime integration are not in that tree, so the published PKG cannot emit "
            "the 12-gate markers. A v2.1 repack with the final p29/p28 runtime ELF + 5 .sb shaders "
            "is required before the release can claim the final runtime."
            if not contains_final_runtime else "Published PKG embeds the final runtime."
        ),
    })

    # ---- Verdict ----------------------------------------------------------
    summary = checks.summary()
    artifacts_ok = summary["failed"] == 0
    if not artifacts_ok:
        status, exit_code = "ARTIFACT_VERIFICATION_FAILED", 2
    elif contains_final_runtime:
        status, exit_code = "ARTIFACTS_VERIFIED_FINAL_RUNTIME_PACKAGED", 0
    else:
        status, exit_code = "ARTIFACTS_VERIFIED_FINAL_RUNTIME_REPACK_PENDING", 3

    evidence.update({
        "result_schema": RESULT_SCHEMA,
        "accepted_args": {"staging_dir": str(staging), "work_dir": str(work), "repo_root": str(repo)},
        "releases": releases_out,
        "pkg_release": pkg_out,
        "bundle_release": bundle_out,
        "runtime_gap": runtime_out,
        "checks": {"summary": summary, "items": checks.items},
        "verdict": {
            "status": status,
            "exit_code": exit_code,
            "live_assets_verified": all(releases_out.get(t, {}).get("download_verified", {}).get("all_ok") is True for t in RELEASES),
            "pkg_release_verified": artifacts_ok,
            "bundle_release_verified": artifacts_ok,
            "published_pkg_contains_final_runtime": contains_final_runtime,
            "repack_required": not contains_final_runtime,
            "final_runtime_blocker": (
                "v2.1 repack: build p29+p28(+p21 GNM-ON) runtime ELF, re-run full-mode package "
                "with PS4_ELF/PS4_SHADER_DIR, verify, publish as new tag" if not contains_final_runtime else None),
        },
    })
    # pkg_release_verified: any failed check whose id starts with pkg./join./pkgtool./download.ps4-fake-pkg
    pkg_prefixes = ("api." + PKG_TAG, "download." + PKG_TAG, "pkg.", "join.", "pkgtool.")
    pkg_failures = [c["id"] for c in checks.failures() if c["id"].startswith(pkg_prefixes)]
    bundle_prefixes = ("api." + BUNDLE_TAG, "download." + BUNDLE_TAG, "bundle.")
    bundle_failures = [c["id"] for c in checks.failures() if c["id"].startswith(bundle_prefixes)]
    evidence["verdict"]["pkg_release_verified"] = not pkg_failures
    evidence["verdict"]["bundle_release_verified"] = not bundle_failures
    evidence["verdict"]["pkg_failed_checks"] = pkg_failures
    evidence["verdict"]["bundle_failed_checks"] = bundle_failures

    out_json = Path(args.out_json).resolve()
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"[agent51-live-release] checks={summary['total']} passed={summary['passed']} failed={summary['failed']}")
    for item in checks.failures()[:20]:
        print(f"  FAIL {item['id']}: {item['detail']}")
    print(f"[agent51-live-release] status={status} exit={exit_code} out={out_json}")
    return exit_code


# ---------------------------------------------------------------------------
# Self-test of pure parsers / synthetic negative controls
# ---------------------------------------------------------------------------

def run_selftest() -> int:
    passed = 0
    failed: list[str] = []

    def check(name: str, cond: bool) -> None:
        nonlocal passed
        if cond:
            passed += 1
        else:
            failed.append(name)

    h = "a" * 64
    s = parse_sha256sums(f"{h}  one.bin\n{h} *two.bin\n# comment\n")
    check("sums.valid", not s["errors"] and len(s["entries"]) == 2 and s["comments"] == ["# comment"])
    s_bad = parse_sha256sums("XYZ  one.bin\n")
    check("sums.malformed", bool(s_bad["errors"]))
    s_dup = parse_sha256sums(f"{h}  one.bin\n{h}  one.bin\n")
    check("sums.duplicate", any("duplicate" in e for e in s_dup["errors"]))
    s_trav = parse_sha256sums(f"{h}  ../evil\n")
    check("sums.traversal", bool(s_trav["errors"]))

    bi = parse_build_info("mode=full\nelf_sha256=" + h + "\n# c\n")
    check("buildinfo.parse", bi.get("mode") == "full" and bi.get("elf_sha256") == h)

    base_log = "\n".join(
        ["[OK]    (Limit) PKG Size @ 0x418"]
        + [f"[OK]    (Hash) X{i} @ 0x{i:X}" for i in range(25)]
        + [f"[OK]    (Signature) S{i} @ 0x{i:X}" for i in range(1)]
        + ["[OK]    (Signature) Debug RIF Signature @ 0x29A50"]
    )
    pv = parse_pkgtool_validate(base_log)
    check("pkgtool.validate.counts", pv["ok"] == 28 and pv["fail"] == 0 and pv["has_debug_rif"])
    pv_fail = parse_pkgtool_validate(base_log + "\n[FAIL]  (Hash) Bad @ 0x1")
    check("pkgtool.validate.fail", pv_fail["fail"] == 1)

    le_log = "Offset Size Flags Index Enc? Name\n" + "\n".join(
        f"0x{i:X} 0x10 40000000 {i} NAME_{i}" for i in range(13)) + "\n0x0 0x10 40000000 13 PARAM_SFO"
    le = parse_pkgtool_listentries(le_log + "\n")
    check("pkgtool.listentries.param", le["has_param_sfo"] and le["count"] == 14)

    # synthetic join: right hash passes, wrong concat fails
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        (tdp / "p1").write_bytes(b"abc")
        (tdp / "p2").write_bytes(b"def")
        j = join_and_hash([tdp / "p1", tdp / "p2"], tdp / "out.bin")
        check("join.sha", j["sha256"] == sha256_bytes(b"abcdef") and j["bytes"] == 6)
        (tdp / "p2").write_bytes(b"xyz")
        j2 = join_and_hash([tdp / "p1", tdp / "p2"], tdp / "out2.bin")
        check("join.tamper_detected", j2["sha256"] != j["sha256"])

        # manifest structural negative controls: minimal valid 10-pack/2681-entry
        # manifest is too large to synthesize here; test the failure path only.
        res = verify_bundle_manifest({"schema": "bogus"}, tdp, {})
        check("bundle.manifest.reject", res["ok"] is False and len(res["errors"]) >= 3)

    total = passed + len(failed)
    print(f"[agent51-live-release] selftest {passed}/{total} passed")
    for name in failed:
        print(f"  SELFTEST FAIL {name}")
    return 0 if not failed else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Agent-51 independent live release verification for p85")
    p.add_argument("--staging-dir", help="dir containing api/<tag>.json, pkg/ and bundle/ re-downloaded assets")
    p.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[3]), help="repo checkout (branch with git refs)")
    p.add_argument("--git-repo", help="git repo for runtime ref provenance checks (default: repo-root)")
    p.add_argument("--work-dir", help="scratch dir for joined PKG / extract tree / logs (default: <staging>/work)")
    p.add_argument("--pkgtool", help="path to OpenOrbis v0.5.4 PkgTool.Core.exe (or executable)")
    p.add_argument("--out-json", help="evidence JSON output path")
    p.add_argument("--selftest", action="store_true", help="run parser/negative-control selftest and exit")
    p.add_argument("--p21-ref", default=P21_REF_DEFAULT)
    p.add_argument("--p29-ref", default=P29_REF_DEFAULT)
    p.add_argument("--p28-ref", default=P28_REF_DEFAULT)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.selftest:
        return run_selftest()
    if not args.staging_dir:
        print("error: --staging-dir is required (or use --selftest)", file=sys.stderr)
        return 2
    if not args.out_json:
        print("error: --out-json is required", file=sys.stderr)
        return 2
    return run_verification(args)


if __name__ == "__main__":
    sys.exit(main())
