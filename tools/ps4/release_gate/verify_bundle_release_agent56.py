#!/usr/bin/env python3
"""Independent payload-level verification of the published bundle-uniform720-v2 release (agent-56, p85).

This tool verifies the *live* GitHub release assets for ``bundle-uniform720-v2``
beyond a plain file-level hash list:

1. Fetches/captures the GitHub release metadata JSON (``--release-json``) and
   checks tag, target commit, asset count (102), total bytes (2,564,463,802),
   uniqueness, upload state, per-asset SHA-256 digest and download URL.
2. Re-hashes every downloaded asset in ``--flat-dir`` and compares size+sha256
   against the GitHub-reported digest.
3. Verifies the flat release naming maps 1:1 onto the canonical bundle layout
   (``packs/*.dgpack``, ``video/movie_NN.mp4``, metadata at root) and that the
   mapped set equals what the committed ``analysis/bundle_v2`` reference covers
   (96 SHA256SUMS entries + 3 reference-only metadata files + 3 budget/report
   files = 102 assets).
4. Verifies the p30 reference tree anchors: pinned ``reference.json`` and
   ``SHA256SUMS`` hashes, manifest counts/totals (2681 entries, 2596 packed +
   85 loose, 10 packs, 2,563,189,791 payload bytes), config entries, x13 font
   atlas manifest hash + 47 atlas pages, and the metadata hashes listed in
   ``reference.json`` / ``bundle_lock.json`` / ``sha256_index.json``.
5. Optionally assembles the canonical bundle directory (hardlinks, no payload
   copies) and runs the real ``tools/ps4/validate_asset_manifest.py
   --verify-payloads`` (schema + semantic + pack/loose hashes + per-entry zlib
   inflation and entry SHA-256) plus ``scripts/ps4/bundle_reference.py verify``
   from the p30 reference tree.

Fail-closed: any missing/malformed/mismatched asset, anchor or tool failure
produces verdict FAIL with exit code 2. Exit 0 = every check passed.

This tool never downloads by itself; download assets with the release JSON
first (e.g. the companion evidence notes list the invocation). It writes no
original game payload into git; only the compact JSON evidence is committed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.p85.bundle-release-verification.v1"

BUNDLE_TAG = "bundle-uniform720-v2"
RELEASE_ID = 504069780
TARGET_COMMIT = "744040a64907f18900d57cb252c30f858677607b"
EXPECTED_ASSET_COUNT = 102
EXPECTED_ASSET_BYTES = 2564463802
EXPECTED_PAYLOAD_BYTES = 2563189791
EXPECTED_PACK_BYTES = 2444803422
EXPECTED_LOOSE_BYTES = 118386369
EXPECTED_ENTRIES = 2681
EXPECTED_PACKED = 2596
EXPECTED_LOOSE = 85
EXPECTED_PACKS = 10
EXPECTED_BUDGET_BYTES = 2684354560

# Pinned metadata file anchors (bytes, sha256) measured on origin/agent-4/p30 @ 75e5882.
PINNED_FILES = {
    "reference.json": (1259, "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"),
    "manifest.json": (1131680, "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"),
    "SHA256SUMS": (8165, "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8"),
    "bundle_lock.json": (21630, "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43"),
    "sha256_index.json": (15061, "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6"),
    "budget_report.json": (22906, "63cbb2a7abc58c3bd3e38dbf0fad709f2145c66943a79553cb8ed73643aa5455"),
    "budget_report.md": (13139, "7613f77d9a6d2c1c4ebbf0faad2bd646ff8fffbde75172662053692aabb7c3ac"),
    "bundle_report.json": (61430, "38900fe2af66813999752c09156ec50c975768052b0d5065de7cd7d24c21c665"),
}
FONT_ATLAS_MANIFEST_SHA = "85f200d7a74f738e80521fa01b5c737e90313b645600d1e8cbf8f94a0a818a7f"
FONT_ATLAS_PAGES = 47
CONFIG_ENTRIES = (
    "data/config/audio_cues",
    "data/config/boot_config",
    "data/config/input_map",
    "data/config/replay_version",
    "data/config/save_schema",
)
REFERENCE_METADATA = ("SHA256SUMS", "bundle_lock.json", "manifest.json", "sha256_index.json")
EXTRA_METADATA = ("budget_report.json", "budget_report.md", "bundle_report.json")
MOVIE_RE = re.compile(r"^movie_\d{2}\.mp4$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def map_flat_name(name: str) -> str | None:
    """Map a flat release asset name to the canonical bundle layout path."""
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        return None
    if name.endswith(".dgpack"):
        return "packs/" + name
    if MOVIE_RE.match(name):
        return "video/" + name
    if name in PINNED_FILES or name in EXTRA_METADATA:
        return name
    return None


def parse_sums(text: str) -> tuple[dict[str, str], list[str]]:
    entries: dict[str, str] = {}
    errors: list[str] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2 or not HEX64_RE.match(parts[0]) or not parts[1].startswith(("packs/", "video/", "manifest.json")):
            errors.append(f"SHA256SUMS line {lineno}: malformed: {raw!r}")
            continue
        digest, rel = parts
        if rel in entries:
            errors.append(f"SHA256SUMS line {lineno}: duplicate path {rel}")
            continue
        entries[rel] = digest
    return entries, errors


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, cid: str, ok: bool, detail: str, **extra) -> bool:
        item = {"id": cid, "status": "PASS" if ok else "FAIL", "detail": detail}
        if extra:
            item["data"] = extra
        self.items.append(item)
        return ok

    @property
    def failed(self) -> list[dict]:
        return [c for c in self.items if c["status"] != "PASS"]


def verify_release_json(release: dict, checks: Checks) -> list[dict]:
    allowed = {
        "id": RELEASE_ID,
        "tag_name": BUNDLE_TAG,
        "target_commitish": TARGET_COMMIT,
        "draft": False,
        "prerelease": True,
        "asset_count": EXPECTED_ASSET_COUNT,
        "asset_bytes": EXPECTED_ASSET_BYTES,
    }
    observed = {
        "id": release.get("id"),
        "tag_name": release.get("tag_name"),
        "target_commitish": release.get("target_commitish"),
        "draft": release.get("draft"),
        "prerelease": release.get("prerelease"),
        "asset_count": len(release.get("assets") or []),
        "asset_bytes": sum(int(a.get("size", -1)) for a in (release.get("assets") or [])),
    }
    bad = {k: (observed[k], v) for k, v in allowed.items() if observed[k] != v}
    checks.add(
        "release_metadata",
        not bad,
        "tag=%s target=%s id=%s assets=%d bytes=%d prerelease=%s"
        % (observed["tag_name"], observed["target_commitish"], observed["id"],
           observed["asset_count"], observed["asset_bytes"], observed["prerelease"]),
        mismatches=bad,
    )
    assets = release.get("assets") or []
    names = [a.get("name") for a in assets]
    checks.add(
        "asset_names_unique",
        len(names) == len(set(names)) and all(isinstance(n, str) for n in names),
        f"{len(names)} asset names, {len(set(names))} unique",
    )
    malformed = []
    for a in assets:
        name = a.get("name", "")
        digest = a.get("digest") or ""
        url = a.get("browser_download_url") or ""
        if not (isinstance(a.get("size"), int) and a["size"] > 0):
            malformed.append(f"{name}: bad size")
        if not digest.startswith("sha256:") or not HEX64_RE.match(digest[7:]):
            malformed.append(f"{name}: bad digest {digest!r}")
        if a.get("state") != "uploaded":
            malformed.append(f"{name}: state {a.get('state')!r}")
        if not url.endswith(f"/releases/download/{BUNDLE_TAG}/{name}") or "/" in name:
            malformed.append(f"{name}: unexpected url {url!r}")
    checks.add(
        "release_asset_schema",
        not malformed,
        f"{len(assets)} assets checked for size/digest/state/url; {len(malformed)} malformed",
        problems=malformed[:20],
    )
    return sorted(assets, key=lambda a: a.get("name", ""))


def verify_flat_assets(flat_dir: Path, assets: list[dict], checks: Checks) -> list[dict]:
    rows: list[dict] = []
    missing = []
    bad_size = []
    bad_hash = []
    bad_map = []
    for a in assets:
        name = a["name"]
        mapped = map_flat_name(name)
        if mapped is None:
            bad_map.append(name)
            continue
        p = flat_dir / name
        api_sha = (a.get("digest") or "")[7:]
        api_size = int(a["size"])
        if not p.is_file():
            missing.append(name)
            continue
        size = p.stat().st_size
        digest = sha256_file(p)
        if size != api_size:
            bad_size.append(f"{name}: {size} != {api_size}")
        if digest != api_sha:
            bad_hash.append(f"{name}: {digest} != {api_sha}")
        rows.append({"name": name, "mapped_path": mapped, "bytes": size, "sha256": digest})
    rows.sort(key=lambda r: r["name"])
    checks.add(
        "flat_assets_present",
        len(rows) == EXPECTED_ASSET_COUNT and not missing and not bad_map,
        f"{len(rows)}/{EXPECTED_ASSET_COUNT} flat assets present; missing={len(missing)} unmapped={len(bad_map)}",
        missing=missing[:20], unmapped=bad_map[:20],
    )
    checks.add(
        "flat_assets_size_vs_github",
        not bad_size,
        f"{len(rows)} sizes compared to GitHub API; {len(bad_size)} mismatches",
        mismatches=bad_size[:20],
    )
    checks.add(
        "flat_assets_sha256_vs_github",
        not bad_hash,
        f"{len(rows)} SHA-256 recomputed and compared to GitHub API digests; {len(bad_hash)} mismatches",
        mismatches=bad_hash[:20],
    )
    return rows


def verify_reference_tree(ref_tree: Path, flat_dir: Path, rows: list[dict], checks: Checks) -> dict:
    ref_dir = ref_tree / "analysis" / "bundle_v2"
    out: dict = {"ref_dir": str(ref_dir)}
    raw: dict[str, bytes] = {}
    for name in ("reference.json", "SHA256SUMS", "manifest.json", "bundle_lock.json", "sha256_index.json"):
        p = ref_dir / name
        if not p.is_file():
            checks.add(f"reference_file_{name}", False, f"missing {p}")
            continue
        data = p.read_bytes()
        raw[name] = data
        exp_bytes, exp_sha = PINNED_FILES[name]
        actual_sha = hashlib.sha256(data).hexdigest()
        checks.add(
            f"reference_file_{name}",
            len(data) == exp_bytes and actual_sha == exp_sha,
            f"{name} bytes={len(data)} sha256={actual_sha}",
        )
    if len(raw) < 5:
        return out

    by_path = {r["mapped_path"]: r for r in rows}
    # 1) SHA256SUMS
    sums_text = raw["SHA256SUMS"].decode("utf-8")
    sums, sum_errors = parse_sums(sums_text)
    expected_sum_lines = 1 + EXPECTED_PACKS + EXPECTED_LOOSE
    sums_mismatch = []
    missing_sums_files = []
    for rel, digest in sorted(sums.items()):
        row = by_path.get(rel)
        if row is None:
            missing_sums_files.append(rel)
        elif row["sha256"] != digest:
            sums_mismatch.append(f"{rel}: {row['sha256']} != {digest}")
    checks.add(
        "sha256sums_format",
        not sum_errors and len(sums) == expected_sum_lines,
        f"{len(sums)} SHA256SUMS entries parsed (expected {expected_sum_lines}); {len(sum_errors)} format errors",
        errors=sum_errors[:10],
    )
    checks.add(
        "sha256sums_match_downloaded",
        not missing_sums_files and not sums_mismatch,
        f"{len(sums)}/{expected_sum_lines} SHA256SUMS entries matched downloaded assets" if not (missing_sums_files or sums_mismatch)
        else f"missing={len(missing_sums_files)} mismatch={len(sums_mismatch)}",
        missing=missing_sums_files[:10], mismatches=sums_mismatch[:10],
    )

    # 2) reference.json
    reference = json.loads(raw["reference.json"].decode("utf-8"))
    ref_files = reference.get("files", {})
    ref_errors = []
    if reference.get("schema") != "dg.ps4-bundle-reference/1":
        ref_errors.append("schema")
    if reference.get("label") != BUNDLE_TAG or reference.get("build_id") != "game-bundle-v2":
        ref_errors.append("label/build_id")
    counts = reference.get("counts", {})
    totals = reference.get("totals", {})
    if counts != {"entries": EXPECTED_ENTRIES, "loose_entries": EXPECTED_LOOSE, "packs": EXPECTED_PACKS}:
        ref_errors.append(f"counts={counts}")
    if totals != {"loose_bytes": EXPECTED_LOOSE_BYTES, "pack_bytes": EXPECTED_PACK_BYTES, "total_bytes": EXPECTED_PAYLOAD_BYTES}:
        ref_errors.append(f"totals={totals}")
    if set(ref_files) != set(REFERENCE_METADATA):
        ref_errors.append(f"files keys={sorted(ref_files)}")
    for name, meta in sorted(ref_files.items()):
        row = by_path.get(name)
        if row is None or row["bytes"] != meta.get("bytes") or row["sha256"] != meta.get("sha256"):
            ref_errors.append(f"file mismatch {name}")
    checks.add(
        "reference_json_anchors",
        not ref_errors,
        "reference.json label/build_id/counts/totals/files anchors verified" if not ref_errors else f"{len(ref_errors)} errors: {ref_errors[:5]}",
    )

    # 3) extra metadata pins (not in reference.json)
    extra_errors = []
    for name in EXTRA_METADATA:
        exp_bytes, exp_sha = PINNED_FILES[name]
        row = by_path.get(name)
        if row is None or row["bytes"] != exp_bytes or row["sha256"] != exp_sha:
            extra_errors.append(name)
    checks.add(
        "extra_metadata_pins",
        not extra_errors,
        "budget_report.json/md and bundle_report.json match pinned bytes+sha256" if not extra_errors else f"mismatch: {extra_errors}",
    )

    # 4) full mapping coverage: release assets == SHA256SUMS union reference metadata union extra metadata
    expected_paths = set(sums) | set(REFERENCE_METADATA) | set(EXTRA_METADATA)
    actual_paths = set(by_path)
    checks.add(
        "release_path_set_complete",
        expected_paths == actual_paths and len(actual_paths) == EXPECTED_ASSET_COUNT,
        f"expected={len(expected_paths)} actual={len(actual_paths)} assets",
        missing=sorted(expected_paths - actual_paths)[:10],
        extra=sorted(actual_paths - expected_paths)[:10],
    )

    # 5) manifest claims
    manifest = json.loads(raw["manifest.json"].decode("utf-8"))
    entries = manifest.get("entries", [])
    packs = manifest.get("packs", [])
    errors: list[str] = []
    if manifest.get("schema") != "dg.asset-manifest/1":
        errors.append("schema")
    if manifest.get("build_id") != "game-bundle-v2":
        errors.append("build_id")
    if len(entries) != EXPECTED_ENTRIES:
        errors.append(f"entries={len(entries)}")
    if len(packs) != EXPECTED_PACKS:
        errors.append(f"packs={len(packs)}")
    paths = [e.get("path") for e in entries]
    if len(set(paths)) != len(paths):
        errors.append("duplicate entry paths")
    packed = [e for e in entries if e.get("storage") == "pack"]
    loose = [e for e in entries if e.get("storage") == "loose"]
    if len(packed) != EXPECTED_PACKED or len(loose) != EXPECTED_LOOSE:
        errors.append(f"packed={len(packed)} loose={len(loose)}")
    pack_bytes = sum(int(p.get("bytes", 0)) for p in packs)
    loose_bytes = sum(int(e.get("size", 0)) for e in loose)
    if pack_bytes != EXPECTED_PACK_BYTES or loose_bytes != EXPECTED_LOOSE_BYTES:
        errors.append(f"pack_bytes={pack_bytes} loose_bytes={loose_bytes}")
    if pack_bytes + loose_bytes != EXPECTED_PAYLOAD_BYTES:
        errors.append("total bytes")
    pack_ids = {p.get("id"): p for p in packs}
    for p in packs:
        rel = p.get("path")
        row = by_path.get(rel)
        if row is None or row["bytes"] != p.get("bytes") or row["sha256"] != p.get("sha256"):
            errors.append(f"pack {p.get('id')} mismatch")
        if sums.get(rel) != p.get("sha256"):
            errors.append(f"pack {p.get('id')} sums mismatch")
    for e in packed:
        if e.get("pack") not in pack_ids:
            errors.append(f"entry {e.get('path')} unknown pack")
            break
    loose_video_names = sorted(e.get("path", "").rsplit("/", 1)[-1] for e in loose)
    expected_videos = [f"movie_{i:02d}.mp4" for i in range(EXPECTED_LOOSE)]
    if loose_video_names != expected_videos:
        errors.append("loose video set != movie_00..84")
    for e in loose:
        rel = e.get("path")
        row = by_path.get(rel)
        if row is None or row["bytes"] != e.get("size") or row["sha256"] != e.get("sha256"):
            errors.append(f"loose {rel} mismatch")
            break
    checks.add(
        "manifest_claims",
        not errors,
        f"entries={len(entries)} packed={len(packed)} loose={len(loose)} packs={len(packs)} pack_bytes={pack_bytes} loose_bytes={loose_bytes} total={pack_bytes + loose_bytes}" if not errors
        else f"{len(errors)} manifest errors: {errors[:5]}",
        errors=errors[:20],
    )

    # 6) font atlas + config entries (wave-5 bundle v2 delta claims)
    by_entry_path = {e.get("path"): e for e in entries}
    delta_errors = []
    fa_manifest = by_entry_path.get("data/ui/font_atlas")
    if not fa_manifest or fa_manifest.get("sha256") != FONT_ATLAS_MANIFEST_SHA:
        delta_errors.append("data/ui/font_atlas manifest sha mismatch")
    fa_pages = sorted(p for p in by_entry_path if p.startswith("textures/ui/font_atlas/font_atlas_"))
    if len(fa_pages) != FONT_ATLAS_PAGES:
        delta_errors.append(f"font_atlas pages={len(fa_pages)}")
    for cfg in CONFIG_ENTRIES:
        if cfg not in by_entry_path:
            delta_errors.append(f"missing {cfg}")
    checks.add(
        "window5_delta_claims",
        not delta_errors,
        f"font_atlas manifest sha ok, {len(fa_pages)} atlas pages, {len(CONFIG_ENTRIES)} config entries present"
        if not delta_errors else "; ".join(delta_errors),
    )

    # 7) bundle_lock.json claims
    lock = json.loads(raw["bundle_lock.json"].decode("utf-8"))
    lock_errors = []
    if lock.get("schema") != "dg.game-bundle-lock/1" or lock.get("build_id") != "game-bundle-v2":
        lock_errors.append("schema/build_id")
    if lock.get("complete") is not True:
        lock_errors.append("complete")
    gaps = lock.get("gaps", {})
    if gaps.get("missing_fragments") or gaps.get("missing_payloads") or gaps.get("budget_overage_bytes", 0) != 0:
        lock_errors.append(f"gaps={gaps}")
    lt = lock.get("totals", {})
    for k, v in (("pack_bytes", EXPECTED_PACK_BYTES), ("loose_bytes", EXPECTED_LOOSE_BYTES),
                 ("total_bytes", EXPECTED_PAYLOAD_BYTES), ("entries_total", EXPECTED_ENTRIES),
                 ("entries_packed", EXPECTED_PACKED), ("entries_loose", EXPECTED_LOOSE),
                 ("packs", EXPECTED_PACKS), ("budget_compliant", True)):
        if lt.get(k) != v:
            lock_errors.append(f"totals.{k}={lt.get(k)}")
    if lock.get("manifest", {}).get("sha256") != PINNED_FILES["manifest.json"][1]:
        lock_errors.append("lock.manifest sha")
    if lock.get("sha256sums", {}).get("sha256") != PINNED_FILES["SHA256SUMS"][1]:
        lock_errors.append("lock.sha256sums sha")
    if lock.get("sha256_index", {}).get("sha256") != PINNED_FILES["sha256_index.json"][1]:
        lock_errors.append("lock.sha256_index sha")
    checks.add(
        "bundle_lock_claims",
        not lock_errors,
        "bundle_lock.json schema/complete/gaps/totals/manifest/sums/index anchors verified" if not lock_errors else "; ".join(lock_errors[:5]),
    )

    # 8) sha256_index.json claims
    idx = json.loads(raw["sha256_index.json"].decode("utf-8"))
    idx_errors = []
    if idx.get("schema") != "dg.bundle-sha256-index/1" or idx.get("algorithm") != "sha256":
        idx_errors.append("schema/algorithm")
    idx_files = idx.get("files", [])
    if len(idx_files) != expected_sum_lines:
        idx_errors.append(f"files={len(idx_files)}")
    idx_map = {f.get("path"): (f.get("bytes"), f.get("sha256")) for f in idx_files}
    if set(idx_map) != set(sums):
        idx_errors.append("path set != SHA256SUMS")
    for rel, digest in sums.items():
        if idx_map.get(rel, (None, None))[1] != digest:
            idx_errors.append(f"digest mismatch {rel}")
            break
    idx_total_bytes = EXPECTED_PAYLOAD_BYTES + PINNED_FILES["manifest.json"][0]
    if idx.get("totals", {}).get("files") != expected_sum_lines or idx.get("totals", {}).get("bytes") != idx_total_bytes:
        idx_errors.append(f"totals={idx.get('totals')}")
    checks.add(
        "sha256_index_claims",
        not idx_errors,
        f"sha256_index.json {expected_sum_lines} files, totals bytes={idx_total_bytes}" if not idx_errors else "; ".join(idx_errors[:5]),
    )

    # 9) bundle_report.json claims (self-hash excluded, 101 artifacts); it is a release asset, not in analysis/bundle_v2
    report_path = flat_dir / "bundle_report.json"
    if not report_path.is_file():
        checks.add("bundle_report_claims", False, "missing bundle_report.json in flat release dir")
        return out
    report = json.loads(report_path.read_text(encoding="utf-8"))
    rep_errors = []
    if report.get("schema") != "dg.game-bundle-report/1" or report.get("build_id") != "game-bundle-v2":
        rep_errors.append("schema/build_id")
    if report.get("verification_passed") is not True or report.get("complete") is not True:
        rep_errors.append("verification_passed/complete")
    art = report.get("artifacts", [])
    art_map = {a.get("path"): (a.get("bytes"), a.get("sha256")) for a in art}
    expected_report_artifacts = EXPECTED_ASSET_COUNT - 1
    if len(art_map) != expected_report_artifacts or set(art_map) | {"bundle_report.json"} != set(by_path):
        rep_errors.append(f"artifacts cover {len(art_map)} paths (expected {expected_report_artifacts})")
    for rel, (bs, sha) in art_map.items():
        row = by_path.get(rel)
        if row is None or (row["bytes"], row["sha256"]) != (bs, sha):
            rep_errors.append(f"artifact mismatch {rel}")
            break
    rt = report.get("totals", {})
    for k, v in (("total_bytes", EXPECTED_PAYLOAD_BYTES), ("pack_bytes", EXPECTED_PACK_BYTES),
                 ("loose_bytes", EXPECTED_LOOSE_BYTES), ("entries_total", EXPECTED_ENTRIES),
                 ("entries_packed", EXPECTED_PACKED), ("entries_loose", EXPECTED_LOOSE),
                 ("packs", EXPECTED_PACKS), ("budget_compliant", True),
                 ("all_packs_within_2gib", True), ("headroom_bytes", EXPECTED_BUDGET_BYTES - EXPECTED_PAYLOAD_BYTES)):
        if rt.get(k) != v:
            rep_errors.append(f"totals.{k}={rt.get(k)}")
    ver = report.get("verification", {})
    if ver.get("build_manifest", {}).get("passed") is not True:
        rep_errors.append("verification.build_manifest")
    if ver.get("determinism", {}).get("identical") is not True:
        rep_errors.append("verification.determinism")
    if ver.get("cpp_probe", {}).get("status") != "PASS":
        rep_errors.append("verification.cpp_probe")
    checks.add(
        "bundle_report_claims",
        not rep_errors,
        "bundle_report.json 101 artifact hashes + totals + verification flags verified" if not rep_errors else "; ".join(rep_errors[:5]),
    )

    out.update({
        "manifest_entries": len(entries),
        "manifest_packed": len(packed),
        "manifest_loose": len(loose),
        "manifest_packs": len(packs),
        "manifest_pack_bytes": pack_bytes,
        "manifest_loose_bytes": loose_bytes,
        "manifest_total_bytes": pack_bytes + loose_bytes,
        "font_atlas_pages": len(fa_pages),
        "sha256sums_entries": len(sums),
    })
    return out


def assemble_bundle(flat_dir: Path, bundle_dir: Path, rows: list[dict], checks: Checks) -> bool:
    bundle_dir.mkdir(parents=True, exist_ok=True)
    (bundle_dir / "packs").mkdir(exist_ok=True)
    (bundle_dir / "video").mkdir(exist_ok=True)
    errors = []
    linked = 0
    for r in rows:
        src = flat_dir / r["name"]
        dst = bundle_dir / r["mapped_path"]
        try:
            if dst.exists():
                dst.unlink()
            try:
                os.link(src, dst)
            except OSError:
                shutil.copyfile(src, dst)
            if dst.stat().st_size != r["bytes"]:
                errors.append(f"{r['mapped_path']}: assembled size mismatch")
            linked += 1
        except OSError as exc:
            errors.append(f"{r['mapped_path']}: {exc}")
    ok = checks.add(
        "bundle_layout_assembled",
        not errors and linked == EXPECTED_ASSET_COUNT,
        f"{linked}/{EXPECTED_ASSET_COUNT} assets materialized at {bundle_dir.name}/ (hardlinks when possible)",
        errors=errors[:10],
    )
    return ok


def _sanitize(text: str, replacements: list[tuple[str, str]]) -> str:
    for old, new in replacements:
        if old:
            text = text.replace(old, new)
            text = text.replace(old.replace("\\", "/"), new)
    return text


def run_tool(cmd: list[str], cwd: Path | None, checks: Checks, cid: str, require_substr: str,
             sanitize: list[tuple[str, str]] | None = None) -> str:
    try:
        proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=1800)
    except (OSError, subprocess.TimeoutExpired) as exc:
        checks.add(cid, False, f"failed to run: {exc}")
        return ""
    out = _sanitize((proc.stdout or "").strip(), sanitize or [])
    err = _sanitize((proc.stderr or "").strip(), sanitize or [])
    ok = proc.returncode == 0 and require_substr in (out + "\n" + err)
    last = (out.splitlines() or [""])[-1][:500]
    checks.add(
        cid,
        ok,
        f"exit={proc.returncode} output={last}",
        stdout_tail=out.splitlines()[-5:],
        stderr_tail=err.splitlines()[-5:],
    )
    return out


def verify_bundle_release(flat_dir: Path, release_json: Path, ref_tree: Path, bundle_dir: Path | None,
                          json_out: Path | None) -> int:
    checks = Checks()
    release = json.loads(release_json.read_text(encoding="utf-8-sig"))
    assets = verify_release_json(release, checks)
    rows = verify_flat_assets(flat_dir, assets, checks)
    reference_info = verify_reference_tree(ref_tree, flat_dir, rows, checks)
    sanitize = [
        (str(bundle_dir) if bundle_dir is not None else "", "<bundle_dir>"),
        (str(ref_tree), "<reference_tree>"),
        (str(flat_dir), "<flat_dir>"),
    ]

    payload_ok = False
    if bundle_dir is not None and rows:
        if assemble_bundle(flat_dir, bundle_dir, rows, checks):
            manifest_path = bundle_dir / "manifest.json"
            validator = ref_tree / "tools" / "ps4" / "validate_asset_manifest.py"
            if not validator.is_file():
                checks.add("payload_validation", False, f"missing validator {validator}")
            else:
                out = run_tool([sys.executable, str(validator), str(manifest_path), "--root", str(bundle_dir),
                                "--verify-payloads"], ref_tree, checks, "payload_validation", "payloads=verified",
                               sanitize=sanitize)
                payload_ok = "payloads=verified" in out
            ref_tool = ref_tree / "scripts" / "ps4" / "bundle_reference.py"
            if not ref_tool.is_file():
                checks.add("bundle_reference_tool", False, f"missing {ref_tool}")
            else:
                run_tool([sys.executable, str(ref_tool), "verify", "--reference-dir",
                          str(ref_tree / "analysis" / "bundle_v2")], ref_tree, checks, "bundle_reference_tool",
                         "verify OK", sanitize=sanitize)
    else:
        checks.add("payload_validation", False, "no --bundle-dir supplied; payload-level verification not run")

    failed = checks.failed
    result = {
        "schema": SCHEMA,
        "release": {
            "id": release.get("id"),
            "tag_name": release.get("tag_name"),
            "target_commitish": release.get("target_commitish"),
            "prerelease": release.get("prerelease"),
            "created_at": release.get("created_at"),
            "published_at": release.get("published_at"),
            "asset_count": len(assets),
            "asset_bytes": sum(int(a["size"]) for a in assets),
        },
        "reference_tree": {
            "reference_json_sha256": PINNED_FILES["reference.json"][1],
            "sha256sums_sha256": PINNED_FILES["SHA256SUMS"][1],
            "manifest_sha256": PINNED_FILES["manifest.json"][1],
            **{k: v for k, v in reference_info.items() if k != "ref_dir"},
        },
        "assets": rows,
        "checks": checks.items,
        "summary": {
            "checks_total": len(checks.items),
            "checks_passed": len(checks.items) - len(failed),
            "checks_failed": len(failed),
            "assets_verified": len(rows),
            "assets_bytes": sum(r["bytes"] for r in rows),
            "payload_bytes": EXPECTED_PAYLOAD_BYTES,
            "payload_entries": EXPECTED_ENTRIES,
            "payloads_verified_by_validator": payload_ok,
            "verdict": "PASS" if not failed else "FAIL",
        },
        "verdict": {
            "status": "PASS" if not failed else "FAIL",
            "exit_code": 0 if not failed else 2,
            "blockers": [f"{c['id']}: {c['detail']}" for c in failed],
        },
        "notes": [
            "bundle-uniform720-v2 is an asset-only prerelease (no ELF/PKG); runtime provenance is covered by PKG verification.",
            "Payload-level validation requires the p30 reference tree tools (validate_asset_manifest.py --verify-payloads, bundle_reference.py verify).",
        ],
    }
    text = json.dumps(result, indent=2, sort_keys=False) + "\n"
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(text, encoding="utf-8")
    print(f"[bundle-release-verify] verdict={result['verdict']['status']} checks={len(checks.items) - len(failed)}/{len(checks.items)} assets={len(rows)}/{EXPECTED_ASSET_COUNT} payloads_verified={payload_ok}")
    for c in failed:
        print(f"FAIL {c['id']}: {c['detail']}")
    return 0 if not failed else 2


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--flat-dir", required=True, type=Path, help="directory with the 102 downloaded flat release assets")
    ap.add_argument("--release-json", required=True, type=Path, help="GitHub release API JSON saved by the operator")
    ap.add_argument("--reference-tree", required=True, type=Path, help="checkout of agent-4/p30 (or later main) with analysis/bundle_v2 + tools")
    ap.add_argument("--bundle-dir", type=Path, default=None, help="optional target dir to materialize canonical bundle layout and run payload validation")
    ap.add_argument("--json-out", type=Path, default=None, help="write deterministic JSON evidence to this path")
    args = ap.parse_args(argv)
    if not args.flat_dir.is_dir():
        print(f"error: --flat-dir not found: {args.flat_dir}", file=sys.stderr)
        return 2
    if not args.release_json.is_file():
        print(f"error: --release-json not found: {args.release_json}", file=sys.stderr)
        return 2
    if not (args.reference_tree / "analysis" / "bundle_v2").is_dir():
        print(f"error: --reference-tree lacks analysis/bundle_v2: {args.reference_tree}", file=sys.stderr)
        return 2
    return verify_bundle_release(args.flat_dir, args.release_json, args.reference_tree, args.bundle_dir, args.json_out)


if __name__ == "__main__":
    sys.exit(main())
