#!/usr/bin/env python3
"""Independent provenance + artifact verifier for the p93 PKG v2.1 release.

Helper slice (agent-16 on p93): re-download the published ``ps4-fake-pkg-v2.1``
GitHub release assets from the GitHub API, verify their API digests, join the
split parts, validate the shipped metadata against the final p92 runtime ELF
(hash/size) and the pinned p28 GNM shader manifest, and (optionally) delegate
the full artifact-mode verification to the p30 verifier
(``tools/ps4/release_gate/verify_p30_release.py``).

Fail-closed: every check is explicit; missing or mismatched inputs fail.
Exit codes: 0 = all checks passed, 2 = verification failed, 1 = usage/IO error.
Stdlib only (no third-party packages).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "dg.ps4-p93-v21-provenance/1"
DEFAULT_TAG = "ps4-fake-pkg-v2.1"
DEFAULT_REFERENCE_LABEL = "bundle-uniform720-v2"
PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PKG_MAGIC = "7f434e54"
ELF_MAGIC = "7f454c46"
FSELF_MAGIC = "4f153d1d"
CHUNK_BYTES = 1992294400
OLD_P21_ELF_SHA256 = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
METADATA_FILES = (
    "build-info.txt",
    "package-report.json",
    "release-manifest.json",
    "reproduce.sh",
    "SHA256SUMS.txt",
)
EXPECTED_EXTRAS_COUNT = 8
EXPECTED_SHADER_COUNT = 7
EXPECTED_PREPARED_PATH = "assets/prepared_movies_manifest.json"
BUNDLE_EXPECTED = {
    "packs": 10,
    "entries": 2681,
    "loose_entries": 85,
    "pack_bytes": 2444803422,
    "loose_bytes": 118386369,
    "total_bytes": 2563189791,
}
HASH_RE = re.compile(r"^[0-9a-f]{64}$")


class VerifyError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_hash(value: Any) -> bool:
    return isinstance(value, str) and bool(HASH_RE.match(value.lower()))


def check(checks: list[dict], name: str, ok: bool, detail: str = "") -> bool:
    checks.append({"name": name, "ok": bool(ok), "detail": detail})
    return bool(ok)


def parse_sha256sums(text: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
        if not m:
            raise VerifyError(f"malformed SHA256SUMS line: {raw!r}")
        name = m.group(2).strip()
        if name in entries:
            raise VerifyError(f"duplicate SHA256SUMS entry: {name}")
        entries[name] = m.group(1).lower()
    return entries


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def asset_names_expected() -> set[str]:
    return {
        f"{PKG_NAME}.part-aa",
        f"{PKG_NAME}.part-ab",
        *METADATA_FILES,
    }


def _github_request(url: str, token: str, accept: str) -> urllib.request.Request:
    headers = {"Accept": accept, "User-Agent": "agent16-p93-provenance"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def fetch_release(slug: str, tag: str, token: str) -> dict:
    url = f"https://api.github.com/repos/{slug}/releases/tags/{tag}"
    req = _github_request(url, token, "application/vnd.github+json")
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise VerifyError(f"GitHub release lookup failed for {tag}: HTTP {exc.code}") from exc
    except Exception as exc:  # noqa: BLE001
        raise VerifyError(f"GitHub release lookup failed for {tag}: {exc}") from exc


def download_asset(asset: dict, dest: Path, token: str) -> str:
    want = asset.get("size")
    digest = asset.get("digest") or ""
    if not isinstance(want, int) or want <= 0:
        raise VerifyError(f"asset {asset.get('name')!r} has invalid size {want!r}")
    if not digest.startswith("sha256:"):
        raise VerifyError(f"asset {asset.get('name')!r} has no sha256 digest in API")
    want_sha = digest.split(":", 1)[1].lower()
    if not HASH_RE.match(want_sha):
        raise VerifyError(f"asset {asset.get('name')!r} has malformed digest {digest!r}")
    if dest.is_file() and dest.stat().st_size == want and sha256_file(dest) == want_sha:
        return "cached"
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = asset.get("url") or asset.get("browser_download_url")
    part = dest.with_name(dest.name + ".part")
    last_error: str | None = None
    for _attempt in range(3):
        try:
            h = hashlib.sha256()
            got = 0
            req = _github_request(str(url), token, "application/octet-stream")
            with urllib.request.urlopen(req, timeout=300) as resp, part.open("wb") as fh:
                while True:
                    block = resp.read(4 * 1024 * 1024)
                    if not block:
                        break
                    fh.write(block)
                    h.update(block)
                    got += len(block)
            if got != want:
                raise VerifyError(f"size {got} != expected {want}")
            if h.hexdigest() != want_sha:
                raise VerifyError(f"sha256 {h.hexdigest()} != API digest {want_sha}")
            os.replace(part, dest)
            return "downloaded"
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)
            try:
                if part.exists():
                    part.unlink()
            except OSError:
                pass
    raise VerifyError(f"download failed for {asset.get('name')!r}: {last_error}")


def join_parts(release_dir: Path, manifest: dict, joined_path: Path) -> tuple[int, str, str]:
    parts = manifest.get("parts")
    if not isinstance(parts, list) or not parts:
        raise VerifyError("release-manifest parts missing")
    joined_path.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    total = 0
    with joined_path.open("wb") as out:
        for rec in parts:
            name = rec.get("name")
            if not isinstance(name, str) or "/" in name or "\\" in name:
                raise VerifyError(f"bad part name {name!r}")
            p = release_dir / name
            if not p.is_file():
                raise VerifyError(f"missing part {name}")
            with p.open("rb") as fh:
                for block in iter(lambda: fh.read(8 * 1024 * 1024), b""):
                    out.write(block)
                    h.update(block)
                    total += len(block)
    with joined_path.open("rb") as fh:
        magic = fh.read(4).hex()
    return total, h.hexdigest(), magic


def verify_release_metadata(
    release_dir: Path,
    joined_path: Path,
    *,
    expected_elf_sha256: str,
    expected_elf_bytes: int,
    expected_label: str = DEFAULT_REFERENCE_LABEL,
    shader_manifest_path: Path | None = None,
    prepared_manifest_path: Path | None = None,
    require_render_gnm_on: bool = False,
    expected_pkg_bytes: int | None = None,
    expected_pkg_sha256: str | None = None,
) -> tuple[list[dict], dict]:
    """Verify shipped v2.1 release metadata against the joined PKG and final ELF."""
    checks: list[dict] = []
    summary: dict[str, Any] = {
        "release_dir": str(release_dir),
        "joined_pkg_path": str(joined_path),
        "joined_pkg": {},
        "expected_elf_sha256": expected_elf_sha256.lower(),
        "expected_elf_bytes": expected_elf_bytes,
    }
    for name in ("release-manifest.json", "package-report.json", "build-info.txt", "SHA256SUMS.txt"):
        check(checks, f"files.{name}.exists", (release_dir / name).is_file(), str(release_dir / name))
    if any(not c["ok"] for c in checks):
        return checks, summary
    if not joined_path.is_file():
        check(checks, "joined_pkg.exists", False, str(joined_path))
        return checks, summary

    try:
        manifest = json.loads((release_dir / "release-manifest.json").read_text(encoding="utf-8"))
        report = json.loads((release_dir / "package-report.json").read_text(encoding="utf-8"))
        build_info = parse_kv((release_dir / "build-info.txt").read_text(encoding="utf-8", errors="replace"))
        sums = parse_sha256sums((release_dir / "SHA256SUMS.txt").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        check(checks, "metadata.parse", False, str(exc))
        return checks, summary

    joined_bytes = joined_path.stat().st_size
    joined_sha = sha256_file(joined_path)
    with joined_path.open("rb") as fh:
        joined_magic = fh.read(4).hex()
    summary["joined_pkg"].update(
        {"bytes": joined_bytes, "sha256": joined_sha, "magic": joined_magic}
    )
    check(checks, "joined_pkg.magic", joined_magic == PKG_MAGIC, f"magic={joined_magic}")
    if expected_pkg_sha256 is not None:
        check(
            checks,
            "joined_pkg.expected_sha256",
            joined_sha == expected_pkg_sha256.lower(),
            f"got {joined_sha}, expected {expected_pkg_sha256.lower()}",
        )
    if expected_pkg_bytes is not None:
        check(
            checks,
            "joined_pkg.expected_bytes",
            joined_bytes == expected_pkg_bytes,
            f"got {joined_bytes}, expected {expected_pkg_bytes}",
        )

    # release-manifest.json
    check(checks, "manifest.schema", manifest.get("schema") == "dg.ps4-release-split/1", str(manifest.get("schema")))
    m_pkg = manifest.get("package") if isinstance(manifest.get("package"), dict) else {}
    check(
        checks,
        "manifest.package.identity",
        m_pkg.get("name") == PKG_NAME
        and m_pkg.get("bytes") == joined_bytes
        and m_pkg.get("sha256") == joined_sha
        and m_pkg.get("magic") == PKG_MAGIC,
        f"manifest package={ {k: m_pkg.get(k) for k in ('name', 'bytes', 'sha256', 'magic')} }",
    )
    split = manifest.get("split") if isinstance(manifest.get("split"), dict) else {}
    check(checks, "manifest.split.chunk_bytes", split.get("chunk_bytes") == CHUNK_BYTES, str(split.get("chunk_bytes")))
    max_part = split.get("max_part_bytes")
    check(checks, "manifest.split.max_part_lt_2gib", isinstance(max_part, int) and max_part < 2 * 1024**3, str(max_part))
    parts = manifest.get("parts") if isinstance(manifest.get("parts"), list) else []
    part_ok = isinstance(split.get("part_count"), int) and split.get("part_count") == len(parts) and len(parts) == 2
    part_sizes = []
    for rec in parts:
        if not isinstance(rec, dict):
            part_ok = False
            continue
        p = release_dir / str(rec.get("name", ""))
        actual = p.stat().st_size if p.is_file() else -1
        actual_sha = sha256_file(p) if p.is_file() else ""
        part_sizes.append({"name": rec.get("name"), "bytes": actual, "sha256": actual_sha})
        if actual != rec.get("bytes") or actual_sha != rec.get("sha256"):
            part_ok = False
    check(checks, "manifest.parts.match_files", part_ok, str(part_sizes))
    check(checks, "manifest.parts.size_sum", sum(x["bytes"] for x in part_sizes) == joined_bytes, f"joined={joined_bytes}")
    part_names = [rec.get("name") for rec in parts if isinstance(rec, dict)]
    check(
        checks,
        "manifest.parts.names",
        part_names == [f"{PKG_NAME}.part-aa", f"{PKG_NAME}.part-ab"],
        str(part_names),
    )

    # SHA256SUMS.txt covers every shipped file + release-manifest.json.
    expected_sums = (set(part_names) | set(METADATA_FILES) | {"release-manifest.json"}) - {"SHA256SUMS.txt"}
    check(
        checks,
        "sums.coverage",
        set(sums) == expected_sums,
        f"missing={sorted(expected_sums - set(sums))} extra={sorted(set(sums) - expected_sums)}",
    )
    bad_sums = []
    for name, want in sums.items():
        p = release_dir / name
        if not p.is_file() or sha256_file(p) != want:
            bad_sums.append(name)
    check(checks, "sums.hashes", not bad_sums, f"mismatches={bad_sums}")

    # package-report.json
    check(checks, "report.schema", report.get("schema") == "dg.ps4-package-report/1", str(report.get("schema")))
    check(checks, "report.mode", report.get("mode") == "full", str(report.get("mode")))
    check(checks, "report.dry_run_false", report.get("dry_run") is False, str(report.get("dry_run")))
    check(checks, "report.status_ok", report.get("status") == "ok", str(report.get("status")))
    app = report.get("app") if isinstance(report.get("app"), dict) else {}
    elf = app.get("elf") if isinstance(app.get("elf"), dict) else {}
    eboot = app.get("eboot") if isinstance(app.get("eboot"), dict) else {}
    want_elf_sha = expected_elf_sha256.lower()
    check(checks, "report.app.elf_sha256.final", elf.get("sha256") == want_elf_sha, f"got {elf.get('sha256')}, expected {want_elf_sha}")
    check(checks, "report.app.elf_bytes.final", elf.get("bytes") == expected_elf_bytes, f"got {elf.get('bytes')}, expected {expected_elf_bytes}")
    check(checks, "report.app.elf_not_old_p21", elf.get("sha256") != OLD_P21_ELF_SHA256, f"elf={elf.get('sha256')}")
    check(checks, "report.app.elf_magic", elf.get("magic") == ELF_MAGIC, str(elf.get("magic")))
    check(
        checks,
        "report.app.eboot",
        eboot.get("magic") == FSELF_MAGIC and is_hash(eboot.get("sha256")) and isinstance(eboot.get("bytes"), int) and eboot.get("bytes", 0) > 0,
        f"eboot={ {k: eboot.get(k) for k in ('bytes', 'sha256', 'magic')} }",
    )
    check(checks, "report.app.fself", app.get("fself") == "created-from-elf", str(app.get("fself")))
    rpkg = report.get("package") if isinstance(report.get("package"), dict) else {}
    check(
        checks,
        "report.package.identity",
        rpkg.get("name") == PKG_NAME
        and rpkg.get("bytes") == joined_bytes
        and rpkg.get("sha256") == joined_sha
        and rpkg.get("magic") == PKG_MAGIC,
        f"report package={ {k: rpkg.get(k) for k in ('name', 'bytes', 'sha256', 'magic')} }",
    )
    val = report.get("validation") if isinstance(report.get("validation"), dict) else {}
    extract = val.get("pkg_extract") if isinstance(val.get("pkg_extract"), dict) else {}
    pkg_validate = {}
    if isinstance(rpkg.get("pkg_validate"), dict):
        pkg_validate = rpkg["pkg_validate"]
    if not pkg_validate and isinstance(val.get("pkg_validate"), dict):
        pkg_validate = val["pkg_validate"]
    check(
        checks,
        "report.pkg_validate",
        pkg_validate.get("exit_code") == 0
        and pkg_validate.get("fail_checks") == 0
        and isinstance(pkg_validate.get("ok_checks"), int)
        and pkg_validate.get("ok_checks") >= 28,
        f"pkg_validate={ {k: pkg_validate.get(k) for k in ('exit_code', 'ok_checks', 'fail_checks')} }",
    )
    staging = report.get("staging") if isinstance(report.get("staging"), dict) else {}
    staged_files = staging.get("files") if isinstance(staging.get("files"), list) else []
    inner_paths = [
        f.get("path")
        for f in staged_files
        if isinstance(f, dict) and f.get("path") not in ("sce_sys/param.sfo", "sce_sys/icon0.png")
    ]
    check(
        checks,
        "report.pkg_extract",
        extract.get("exit_code") == 0
        and extract.get("matched_files") == extract.get("checked_files")
        and extract.get("checked_files") == len(inner_paths)
        and extract.get("mismatches") in ([], None)
        and isinstance(extract.get("checked_files"), int)
        and extract.get("checked_files") >= 108,
        f"extract={ {k: extract.get(k) for k in ('exit_code', 'checked_files', 'matched_files')} } inner_staged={len(inner_paths)}",
    )

    # Extras: 7 pinned GNM shaders + prepared movies manifest.
    extras = staging.get("extras") if isinstance(staging.get("extras"), list) else []
    extras_by_path = {
        e.get("path"): e for e in extras if isinstance(e, dict) and isinstance(e.get("path"), str)
    }
    shader_extras = {k: v for k, v in extras_by_path.items() if k.startswith("assets/shaders/")}
    shader_extra_count = len(shader_extras)
    extra_bytes = sum(e.get("bytes", 0) for e in extras if isinstance(e, dict) and isinstance(e.get("bytes"), int))
    check(
        checks,
        "report.extras.count",
        staging.get("extra_asset_file_count") == EXPECTED_EXTRAS_COUNT
        and report.get("extra_asset_file_count") == EXPECTED_EXTRAS_COUNT
        and len(extras) == EXPECTED_EXTRAS_COUNT
        and shader_extra_count == EXPECTED_SHADER_COUNT
        and EXPECTED_PREPARED_PATH in extras_by_path,
        f"extras={len(extras)} staging_count={staging.get('extra_asset_file_count')!r} "
        f"top_count={report.get('extra_asset_file_count')!r} shaders={shader_extra_count}",
    )
    check(
        checks,
        "report.extras.accounting",
        all(is_hash(e.get("sha256")) and isinstance(e.get("bytes"), int) for e in extras if isinstance(e, dict))
        and staging.get("extra_asset_total_bytes") == extra_bytes
        and report.get("extra_asset_total_bytes") == extra_bytes,
        f"sum={extra_bytes} staging_total={staging.get('extra_asset_total_bytes')!r} top_total={report.get('extra_asset_total_bytes')!r}",
    )
    summary["extras"] = [
        {"path": k, "bytes": v.get("bytes"), "sha256": v.get("sha256")}
        for k, v in sorted(extras_by_path.items())
    ]

    if shader_manifest_path is not None:
        try:
            sm = json.loads(shader_manifest_path.read_text(encoding="utf-8"))
            shaders = sm.get("shaders") if isinstance(sm.get("shaders"), list) else []
            sm_ok = sm.get("schema") == 1 and len(shaders) == EXPECTED_SHADER_COUNT
            expected_names = set()
            mismatch = []
            for s in shaders:
                if not isinstance(s, dict):
                    sm_ok = False
                    continue
                fname = s.get("file")
                expected_names.add(fname)
                rec = shader_extras.get(f"assets/shaders/{fname}")
                if (
                    rec is None
                    or rec.get("sha256") != s.get("sha256")
                    or rec.get("bytes") != s.get("size")
                ):
                    mismatch.append(fname)
            sm_ok = sm_ok and not mismatch and expected_names == {k.split("/")[-1] for k in shader_extras}
            check(
                checks,
                "shader_manifest.pins_extras",
                sm_ok,
                f"manifest={shader_manifest_path} shaders={len(shaders)} mismatch={mismatch}",
            )
            summary["shader_manifest"] = {
                "path": str(shader_manifest_path),
                "sha256": sha256_file(shader_manifest_path),
                "shader_count": len(shaders),
            }
        except Exception as exc:  # noqa: BLE001
            check(checks, "shader_manifest.pins_extras", False, str(exc))

    if prepared_manifest_path is not None:
        rec = extras_by_path.get(EXPECTED_PREPARED_PATH) or {}
        try:
            actual = sha256_file(prepared_manifest_path)
        except OSError as exc:
            actual = f"error: {exc}"
        check(
            checks,
            "prepared_manifest.hash_matches_extra",
            rec.get("sha256") == actual and rec.get("bytes") == prepared_manifest_path.stat().st_size,
            f"extra={rec.get('sha256')} local={actual}",
        )

    # Bundle v2 reference invariants.
    bundle = report.get("bundle") if isinstance(report.get("bundle"), dict) else {}
    ref = bundle.get("reference") if isinstance(bundle.get("reference"), dict) else {}
    counts = bundle.get("counts") if isinstance(bundle.get("counts"), dict) else {}
    totals = bundle.get("totals") if isinstance(bundle.get("totals"), dict) else {}
    bm = bundle.get("manifest") if isinstance(bundle.get("manifest"), dict) else {}
    lock = bundle.get("lock") if isinstance(bundle.get("lock"), dict) else {}
    check(
        checks,
        "report.bundle.reference",
        ref.get("reference_verified") is True
        and ref.get("reference_kind") == "versioned-reference-json"
        and ref.get("reference_label") == expected_label
        and ref.get("allow_nonreference") is False,
        f"ref=verified:{ref.get('reference_verified')} label:{ref.get('reference_label')} kind:{ref.get('reference_kind')}",
    )
    check(
        checks,
        "report.bundle.counts_totals",
        counts.get("packs") == BUNDLE_EXPECTED["packs"]
        and counts.get("entries") == BUNDLE_EXPECTED["entries"]
        and counts.get("loose_entries") == BUNDLE_EXPECTED["loose_entries"]
        and totals.get("pack_bytes") == BUNDLE_EXPECTED["pack_bytes"]
        and totals.get("loose_bytes") == BUNDLE_EXPECTED["loose_bytes"]
        and totals.get("total_bytes") == BUNDLE_EXPECTED["total_bytes"],
        f"counts={counts} totals={ {k: totals.get(k) for k in ('pack_bytes', 'loose_bytes', 'total_bytes')} }",
    )
    check(
        checks,
        "report.bundle.manifest_lock",
        bm.get("sha256") == "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
        and bm.get("bytes") == 1131680
        and bm.get("build_id") == "game-bundle-v2"
        and lock.get("complete") is True,
        f"manifest_sha={bm.get('sha256')} lock_complete={lock.get('complete')}",
    )

    # build-info.txt
    check(checks, "build_info.elf_sha256.final", build_info.get("elf_sha256") == want_elf_sha, f"got {build_info.get('elf_sha256')}")
    check(checks, "build_info.elf_bytes.final", build_info.get("elf_bytes") == str(expected_elf_bytes), str(build_info.get("elf_bytes")))
    check(checks, "build_info.elf_not_old_p21", build_info.get("elf_sha256") != OLD_P21_ELF_SHA256, str(build_info.get("elf_sha256")))
    check(checks, "build_info.pkg_sha256", build_info.get("pkg_sha256") == joined_sha, f"got {build_info.get('pkg_sha256')}")
    check(checks, "build_info.pkg_bytes", build_info.get("pkg_bytes") == str(joined_bytes), str(build_info.get("pkg_bytes")))
    check(checks, "build_info.eboot_sha256", build_info.get("eboot_sha256") == eboot.get("sha256"), f"got {build_info.get('eboot_sha256')}")
    check(checks, "build_info.eboot_bytes", build_info.get("eboot_bytes") == str(eboot.get("bytes")), str(build_info.get("eboot_bytes")))
    check(
        checks,
        "build_info.mode_split",
        build_info.get("packaging") == "ok"
        and build_info.get("package_mode") == "full"
        and build_info.get("package_dry_run") in ("0", "false", "False")
        and build_info.get("split_release") == "1"
        and build_info.get("split_chunk_bytes") == str(CHUNK_BYTES),
        f"packaging={build_info.get('packaging')} mode={build_info.get('package_mode')} "
        f"split={build_info.get('split_release')} chunk={build_info.get('split_chunk_bytes')}",
    )
    check(
        checks,
        "build_info.bundle_reference",
        build_info.get("bundle_reference_verified") == "true"
        and build_info.get("bundle_reference_label") == expected_label,
        f"verified={build_info.get('bundle_reference_verified')} label={build_info.get('bundle_reference_label')}",
    )
    gnm_value = build_info.get("render_ps4_gnm")
    summary["render_ps4_gnm"] = gnm_value
    if require_render_gnm_on:
        check(checks, "build_info.render_ps4_gnm_on", gnm_value == "ON", f"got {gnm_value!r}")
    check(
        checks,
        "build_info.pkg_extract_count",
        build_info.get("pkg_extract_checked_files") == str(extract.get("checked_files"))
        and build_info.get("pkg_extract_matched_files") == str(extract.get("matched_files")),
        f"checked={build_info.get('pkg_extract_checked_files')} matched={build_info.get('pkg_extract_matched_files')}",
    )

    summary["pkg"] = {
        "name": PKG_NAME,
        "bytes": joined_bytes,
        "sha256": joined_sha,
        "magic": joined_magic,
    }
    summary["elf"] = {"sha256": want_elf_sha, "bytes": expected_elf_bytes}
    summary["eboot"] = {"sha256": eboot.get("sha256"), "bytes": eboot.get("bytes")}
    summary["manifest_parts"] = part_sizes
    return checks, summary


def run_p30_verifier(
    verifier: Path,
    *,
    release_dir: Path,
    joined_path: Path,
    reference_dir: Path,
    json_out: Path,
) -> dict:
    if not verifier.is_file():
        return {"ok": False, "error": f"verifier not found: {verifier}"}
    json_out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        str(verifier),
        "--release-dir",
        str(release_dir),
        "--full-pkg",
        str(joined_path),
        "--expected-sha256",
        sha256_file(joined_path),
        "--expected-bytes",
        str(joined_path.stat().st_size),
        "--reference-dir",
        str(reference_dir),
        "--json-out",
        str(json_out),
    ]
    proc = subprocess.run(cmd, cwd=str(verifier.parent), capture_output=True, text=True, timeout=1800)
    summary: dict[str, Any] = {"exit_code": proc.returncode, "cmd": cmd}
    if proc.returncode != 0:
        summary["ok"] = False
        summary["stdout_tail"] = proc.stdout[-2000:]
        summary["stderr_tail"] = proc.stderr[-2000:]
        return summary
    try:
        result = json.loads(json_out.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        summary["ok"] = False
        summary["error"] = f"cannot parse verifier JSON: {exc}"
        return summary
    summary["ok"] = result.get("verdict") == "PASS" and result.get("ok") is True
    summary["verdict"] = result.get("verdict")
    summary["counts"] = result.get("counts")
    summary["failed"] = [c for c in result.get("checks", []) if isinstance(c, dict) and not c.get("ok")][:20]
    summary["errors"] = result.get("errors")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tag", default=DEFAULT_TAG)
    parser.add_argument("--slug", default=os.environ.get("DG_PROJECT_REPO", "aminegold2011-crypto/drunken-goddess-ps4"))
    parser.add_argument("--expected-elf-sha256", required=True)
    parser.add_argument("--expected-elf-bytes", required=True, type=int)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--release-dir", default=None, help="if set, use already-downloaded release assets here (skip GitHub fetch)")
    parser.add_argument("--expected-label", default=DEFAULT_REFERENCE_LABEL)
    parser.add_argument("--shader-manifest", default=None)
    parser.add_argument("--prepared-manifest", default=None)
    parser.add_argument("--p30-verifier", default=None)
    parser.add_argument("--reference-dir", default="analysis/bundle_v2")
    parser.add_argument("--require-render-gnm-on", action="store_true")
    parser.add_argument("--expected-pkg-sha256", default=None)
    parser.add_argument("--expected-pkg-bytes", type=int, default=None)
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)

    if not is_hash(args.expected_elf_sha256):
        print("error: --expected-elf-sha256 must be a sha256 hex digest", file=sys.stderr)
        return 1
    work = Path(args.work_dir).resolve()
    work.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "tool": "tools/ps4/p93/agent16/verify_v21_provenance.py",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tag": args.tag,
    }
    try:
        if args.release_dir:
            release_dir = Path(args.release_dir).resolve()
            result["release_source"] = {"local_dir": str(release_dir)}
            check(checks, "release.dir.exists", release_dir.is_dir(), str(release_dir))
        else:
            token = os.environ.get("PROJECT_TOKEN", "") or os.environ.get("GITHUB_TOKEN", "")
            release = fetch_release(args.slug, args.tag, token)
            result["release_api"] = {
                "id": release.get("id"),
                "tag_name": release.get("tag_name"),
                "target_commitish": release.get("target_commitish"),
                "draft": release.get("draft"),
                "prerelease": release.get("prerelease"),
                "published_at": release.get("published_at"),
                "html_url": release.get("html_url"),
                "asset_count": len(release.get("assets") or []),
            }
            assets = {
                a.get("name"): a for a in (release.get("assets") or []) if isinstance(a, dict)
            }
            expected_names = asset_names_expected()
            check(
                checks,
                "api.tag",
                release.get("tag_name") == args.tag and not release.get("draft"),
                f"tag={release.get('tag_name')} draft={release.get('draft')}",
            )
            check(
                checks,
                "api.assets.names",
                set(assets) == expected_names,
                f"missing={sorted(expected_names - set(assets))} extra={sorted(set(assets) - expected_names)}",
            )
            release_dir = work / "release"
            release_dir.mkdir(parents=True, exist_ok=True)
            download_log = {}
            if set(assets) == expected_names:
                for name in sorted(expected_names):
                    try:
                        download_log[name] = download_asset(assets[name], release_dir / name, token)
                    except VerifyError as exc:
                        download_log[name] = f"ERROR: {exc}"
                        check(checks, f"asset.download.{name}", False, str(exc))
                downloaded_ok = all(not str(v).startswith("ERROR") for v in download_log.values())
                check(checks, "asset.downloads", downloaded_ok, json.dumps(download_log, sort_keys=True))
            result["release_source"] = {"github": release.get("html_url"), "downloads": download_log}
        if not all(c["ok"] for c in checks if not c["name"].startswith("metadata")):
            result["checks"] = checks
            result["verdict"] = "FAIL"
            result["exit_code"] = 2
            _emit(result, args.json_out)
            return 2

        manifest = json.loads((release_dir / "release-manifest.json").read_text(encoding="utf-8"))
        joined_dir = work / "joined"
        joined_path = joined_dir / PKG_NAME
        j_bytes, j_sha, j_magic = join_parts(release_dir, manifest, joined_path)
        result["join"] = {"bytes": j_bytes, "sha256": j_sha, "magic": j_magic, "path": str(joined_path)}
        check(
            checks,
            "join.matches_manifest",
            j_bytes == (manifest.get("package") or {}).get("bytes")
            and j_sha == (manifest.get("package") or {}).get("sha256")
            and j_magic == PKG_MAGIC,
            f"bytes={j_bytes} sha256={j_sha} magic={j_magic}",
        )

        meta_checks, summary = verify_release_metadata(
            release_dir,
            joined_path,
            expected_elf_sha256=args.expected_elf_sha256,
            expected_elf_bytes=args.expected_elf_bytes,
            expected_label=args.expected_label,
            shader_manifest_path=Path(args.shader_manifest).resolve() if args.shader_manifest else None,
            prepared_manifest_path=Path(args.prepared_manifest).resolve() if args.prepared_manifest else None,
            require_render_gnm_on=args.require_render_gnm_on,
            expected_pkg_bytes=args.expected_pkg_bytes,
            expected_pkg_sha256=args.expected_pkg_sha256,
        )
        checks.extend(meta_checks)
        result["summary"] = summary

        if args.p30_verifier:
            ref_dir = Path(args.reference_dir)
            if not ref_dir.is_absolute():
                ref_dir = (Path.cwd() / ref_dir).resolve()
            p30_summary = run_p30_verifier(
                Path(args.p30_verifier).resolve(),
                release_dir=release_dir,
                joined_path=joined_path,
                reference_dir=ref_dir,
                json_out=work / "p30_verify_result.json",
            )
            result["p30_verifier"] = p30_summary
            check(
                checks,
                "p30_verifier.artifact_mode",
                bool(p30_summary.get("ok")),
                f"verdict={p30_summary.get('verdict')} counts={p30_summary.get('counts')} exit={p30_summary.get('exit_code')}",
            )
        result["checks"] = checks
        failed = [c for c in checks if not c["ok"]]
        result["counts"] = {
            "checks_total": len(checks),
            "checks_passed": len(checks) - len(failed),
            "checks_failed": len(failed),
        }
        result["verdict"] = "PASS" if not failed else "FAIL"
        result["exit_code"] = 0 if not failed else 2
        _emit(result, args.json_out)
        return 0 if not failed else 2
    except (VerifyError, OSError, ValueError, KeyError) as exc:
        check(checks, "fatal", False, f"{type(exc).__name__}: {exc}")
        result["checks"] = checks
        result["verdict"] = "FAIL"
        result["exit_code"] = 2
        _emit(result, args.json_out)
        return 2


def _emit(result: dict, json_out: str | None) -> None:
    if json_out:
        p = Path(json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"[p93-provenance] {result.get('verdict')} checks={result.get('counts', {}).get('checks_passed', 0)}/"
        f"{result.get('counts', {}).get('checks_total', 0)} failed={result.get('counts', {}).get('checks_failed', 0)}"
    )
    for c in result.get("checks", []):
        if not c.get("ok"):
            print(f"[p93-provenance] FAIL {c.get('name')}: {c.get('detail')}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
