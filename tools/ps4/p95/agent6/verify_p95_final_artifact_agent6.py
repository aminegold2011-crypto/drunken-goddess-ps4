#!/usr/bin/env python3
"""p95 helper agent-6: independent crash-fix closure & provenance verifier.

Fail-closed, stdlib-only audit of the **published final v2.1 single-file PS4
PKG** (sha256 ``c1d9a22a...c5b5f755``, 2,784,952,320 B) against:

  * the user-reported PS4 crash on interim TEST-ONLY ``6c411665`` (missing
    ``/app0`` boot files + host-mangled GNM shader default path), and
  * the exact source tree the artifact was built from (``5ad3c14a`` =
    p95 ``a900566a`` + p87 ``534cdf28``) and ``ps4-fake-pkg-v2.1``.

Inputs are observed artifacts only (fresh PkgTool extracts + fresh-download
verifier JSONs + canonical / rejected ELF binaries + git objects).  Nothing
is downloaded or modified; the tool writes one deterministic JSON report and
exits 0 only when every required check passes.

Usage::

  python tools/ps4/p95/agent6/verify_p95_final_artifact_agent6.py \
      --extract-root <fresh_uroot> \
      --delivery-json <delivery_official.json> \
      --delivery-json <delivery_mirror.json> \
      --elf <elf_a1b86d9f> --bad-elf <elf_be81fbd2> \
      --git-repo <repo> \
      --bootslice-summary <bootslice/summary.json> \
      --out <crashfix_closure_agent6.json>

Exit codes: 0 = all checks PASS, 1 = at least one check FAIL, 2 = usage/IO.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p95.agent6.final-artifact-closure/1"
TOOL = "tools/ps4/p95/agent6/verify_p95_final_artifact_agent6.py"

# --- published final v2.1 single-file PKG ---------------------------------
FINAL_PKG_SHA256 = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
FINAL_PKG_BYTES = 2784952320
FINAL_PKG_MAGIC = "7f434e54"
PKG_VALIDATE_OK = 28
PKG_LISTENTRIES = 14
PKG_EXTRACT_FILES = 422
INTERIM_PKG_SHA_PREFIX = "6c411665"

# --- source tree / release anchors -----------------------------------------
ARTIFACT_SOURCE_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
RELEASE_TAG = "ps4-fake-pkg-v2.1"
OWNER_LATEST_TIP = "393df311c31d61910f020ac22d059e5ecaea4d24"

# --- crash-fix payload pins (observed on the fresh extract) ----------------
BOOT_PINS: tuple[tuple[str, int, str], ...] = (
    ("analysis/gameplay/blueprint_probe.json", 119926,
     "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"),
    ("analysis/gameplay/extracted/event_scripts/title.json", 8457,
     "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"),
    ("analysis/video/video_inventory.json", 491557,
     "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
)
SHADER_PINS: tuple[tuple[str, int, str], ...] = (
    ("assets/shaders/clear.frag.sb", 240,
     "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    ("assets/shaders/dg_2d.frag.sb", 340,
     "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    ("assets/shaders/dg_2d.vert.sb", 228,
     "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    ("assets/shaders/dg_scene3d.frag.sb", 384,
     "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    ("assets/shaders/dg_scene3d.vert.sb", 308,
     "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    ("assets/shaders/tri_static.frag.sb", 248,
     "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    ("assets/shaders/tri_static.vert.sb", 304,
     "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
)
MOVIE_MANIFEST_COPIES = (
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)
MANIFEST_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_BYTES = 292017
MANIFEST_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
STALE_MANIFEST_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
STALE_MANIFEST_BYTES = 165744
EXTRAS_TOTAL = 321
EXTRAS_PREFIX_COUNTS = {"analysis": 184, "movies": 86, "data": 43, "assets": 8}
ASSET_FILES = 96
TOTAL_FILES = 422
EBOOT_SHA256 = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_BYTES = 6904240
EBOOT_MAGIC = "4f153d1d"
CLEAN_SHADER_DIR = b"/app0/assets/shaders"
HOST_MANGLED_SHADER_DIR = b"C:/Program Files/Git/app0/assets/shaders"
CANONICAL_ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANONICAL_ELF_BYTES = 8561560
# Rejected pre-fix ELFs: be81fbd2 (interim upload 14681c9e) and d6942f9a
# (the ELF embedded in the user-reported gofile interim package 6c411665).
REJECTED_ELFS = {
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8":
        "interim upload 14681c9e ELF",
    "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35":
        "user-reported gofile interim 6c411665 ELF",
}
BOOTSLICE_TRACE_HASH = "f476557f2ade1144"
BOOTSLICE_TICKS = 2482


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, name: str, ok: bool, detail: Any) -> bool:
        self.items.append({
            "group": group,
            "name": name,
            "ok": bool(ok),
            "detail": detail,
        })
        return bool(ok)

    def eq(self, group: str, name: str, got: Any, want: Any) -> bool:
        return self.add(group, name, got == want, {"got": got, "want": want})


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_show(repo: Path, ref: str, rel: str) -> bytes | None:
    proc = subprocess.run(
        ["git", "-C", str(repo), "show", f"{ref}:{rel}"],
        capture_output=True, check=False)
    if proc.returncode != 0:
        return None
    return proc.stdout


def git_resolve(repo: Path, ref: str) -> str | None:
    proc = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--verify", f"{ref}^{{commit}}"],
        capture_output=True, check=False, text=True)
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def strip_source(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: v for k, v in obj.items() if k != "source"}
    return obj


def strip_derived_pins(rel: str, obj: Any) -> Any:
    """Normalize provenance pin fields introduced by the p95-30 pin refresh.

    The owner's post-artifact commit 393df311 refreshes extracted-index/census
    *source pins* only.  Three kinds of pin-only fields change:
      * top-level ``source`` hashes in every data/gameplay JSON;
      * ``datasets[*].sha256`` in data/gameplay/index.json (hashes of the
        refreshed files);
      * ``data.census`` / ``data.e08Index`` in data/gameplay/diagnostics.json.
    Everything else must be identical to the packaged payload.
    """
    if not isinstance(obj, dict):
        return obj
    out = {k: v for k, v in obj.items() if k != "source"}
    if rel == "data/gameplay/index.json" and isinstance(out.get("datasets"), list):
        out["datasets"] = [
            {k: v for k, v in ds.items() if k != "sha256"} if isinstance(ds, dict) else ds
            for ds in out["datasets"]
        ]
    if rel == "data/gameplay/diagnostics.json" and isinstance(out.get("data"), dict):
        data = dict(out["data"])
        data.pop("census", None)
        data.pop("e08Index", None)
        out["data"] = data
    return out


def audit_delivery(checks: Checks, paths: list[Path]) -> dict[str, Any]:
    observed = []
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        checks.add("delivery", f"{path.name}.present", True, str(path))
        checks.eq("delivery", f"{path.name}.verdict", data.get("verdict"), "DELIVERY_DOWNLOAD_PASS")
        summary = data.get("summary") or {}
        checks.eq("delivery", f"{path.name}.failed", summary.get("failed"), 0)
        checks.add("delivery", f"{path.name}.all_checks_ok",
                   summary.get("total", 0) > 0 and summary.get("passed") == summary.get("total"),
                   {"passed": summary.get("passed"), "total": summary.get("total")})
        checks.add("delivery", f"{path.name}.no_interim_content",
                   INTERIM_PKG_SHA_PREFIX not in json.dumps(data),
                   "interim sha prefix absent from report")
        by_name = {c.get("name"): c for c in data.get("checks", [])}
        ident = data.get("download") or {}
        checks.eq("delivery", f"{path.name}.sha256", ident.get("sha256"), FINAL_PKG_SHA256)
        checks.eq("delivery", f"{path.name}.bytes", ident.get("bytes"), FINAL_PKG_BYTES)
        checks.eq("delivery", f"{path.name}.magic", ident.get("magic"), FINAL_PKG_MAGIC)
        for ikey in ("sha256_matches_expected", "bytes_match_expected",
                     "pkg_magic_7f434e54", "not_a_forbidden_superseded_identity"):
            c = by_name.get(ikey) or {}
            checks.add("delivery", f"{path.name}.identity.{ikey}",
                       c.get("ok") is True, c.get("detail"))
        for key, want in (
            ("pkg_validate_ok_lines_expected", PKG_VALIDATE_OK),
            ("pkg_listentries_expected", PKG_LISTENTRIES),
            ("pkg_extract_files_expected", PKG_EXTRACT_FILES),
            ("extras_total", EXTRAS_TOTAL),
            ("boot_pins_verified_count", len(BOOT_PINS)),
            ("shaders_verified_count", len(SHADER_PINS)),
            ("movie_manifest_copies_uniform720_count", len(MOVIE_MANIFEST_COPIES)),
            ("stale_movie_manifest_copies_absent_count", 0),
        ):
            c = by_name.get(key) or {}
            ok = c.get("ok") is True
            detail_text = str(c.get("detail", ""))
            want_ok = ok and (
                detail_text.endswith(f"want={want}") or detail_text == f"got={want} want={want}")
            checks.add("delivery", f"{path.name}.{key}", want_ok, detail_text)
        c = by_name.get("movie_manifest_summary_85_0") or {}
        checks.add("delivery", f"{path.name}.movie_manifest_summary_85_0",
                   c.get("ok") is True, c.get("detail"))
        link = (data.get("source") or {}).get("url") or (data.get("source") or {}).get("page_url")
        observed.append({
            "report": path.name,
            "url": link,
            "sha256": ident.get("sha256"),
            "bytes": ident.get("bytes"),
            "md5": ident.get("md5"),
            "verdict": data.get("verdict"),
            "checks": summary,
            "elapsed_seconds": data.get("elapsed_seconds"),
        })
    if len(observed) >= 2:
        ids = {(o["sha256"], o["bytes"]) for o in observed}
        checks.add("delivery", "links_identical_bytes", len(ids) == 1,
                   sorted(str(i) for i in ids))
        checks.add("delivery", "distinct_links",
                   len({o["url"] for o in observed}) == len(observed),
                   sorted({str(o["url"]) for o in observed}))
    return {"reports": observed}


def audit_extract(checks: Checks, root: Path) -> dict[str, Any]:
    facts: dict[str, Any] = {"root": str(root)}
    files = [p for p in root.rglob("*") if p.is_file()]
    rels = sorted(p.relative_to(root).as_posix() for p in files)
    facts["total_files"] = len(files)
    checks.eq("extract", "total_files", len(files), TOTAL_FILES)

    for rel, want_bytes, want_sha in BOOT_PINS:
        p = root / rel
        ok = p.is_file()
        got_bytes = p.stat().st_size if ok else None
        got_sha = sha256_file(p) if ok else None
        checks.add("extract", f"boot_pin.{rel}",
                   ok and got_bytes == want_bytes and got_sha == want_sha,
                   {"bytes": got_bytes, "sha256": got_sha,
                    "want_bytes": want_bytes, "want_sha256": want_sha})

    manifest_hashes: dict[str, Any] = {}
    for rel in MOVIE_MANIFEST_COPIES:
        p = root / rel
        ok = p.is_file()
        h = sha256_file(p) if ok else None
        manifest_hashes[rel] = {"bytes": p.stat().st_size if ok else None, "sha256": h}
        checks.add("extract", f"movie_manifest.{rel}",
                   ok and p.stat().st_size == MANIFEST_BYTES and h == MANIFEST_SHA256,
                   manifest_hashes[rel])
    checks.add("extract", "movie_manifest_copies_identical",
               len({(v["bytes"], v["sha256"]) for v in manifest_hashes.values()}) == 1,
               manifest_hashes)
    first = root / MOVIE_MANIFEST_COPIES[0]
    if first.is_file():
        parsed = json.loads(first.read_text(encoding="utf-8"))
        summary = parsed.get("summary") or {}
        videos = parsed.get("videos") or []
        facts["manifest"] = {
            "schema": parsed.get("schema"),
            "policy": parsed.get("policy"),
            "videos": len(videos),
            "summary": summary,
        }
        checks.eq("extract", "movie_manifest_policy", parsed.get("policy"), "uniform720")
        checks.eq("extract", "movie_manifest_videos", len(videos), 85)
        checks.add("extract", "movie_manifest_summary_85_0",
                   summary.get("inputs") == 85 and summary.get("outputs") == 85
                   and summary.get("passed") == 85 and summary.get("failed") == 0
                   and summary.get("escalated") == 0,
                   {k: summary.get(k) for k in
                    ("inputs", "outputs", "passed", "failed", "escalated")})
        checks.eq("extract", "movie_manifest_pack_digest",
                  summary.get("pack_digest_sha256"), MANIFEST_PACK_DIGEST)
        checks.eq("extract", "movie_manifest_output_bytes",
                  summary.get("output_bytes"), 118386369)
        checks.eq("extract", "movie_manifest_input_bytes",
                  summary.get("input_bytes"), 484012981)

    stale_name_hits = []
    for p in files:
        if p.name != "prepared_movies_manifest.json":
            continue
        if p.stat().st_size == STALE_MANIFEST_BYTES or sha256_file(p) == STALE_MANIFEST_SHA256:
            stale_name_hits.append(p.relative_to(root).as_posix())
    checks.eq("extract", "stale_movie_manifest_copies", stale_name_hits, [])

    for rel, want_bytes, want_sha in SHADER_PINS:
        p = root / rel
        ok = p.is_file()
        got_bytes = p.stat().st_size if ok else None
        got_sha = sha256_file(p) if ok else None
        checks.add("extract", f"shader.{rel}",
                   ok and got_bytes == want_bytes and got_sha == want_sha,
                   {"bytes": got_bytes, "sha256": got_sha})
    shader_dir = root / "assets" / "shaders"
    shader_set = (sorted(p.name for p in shader_dir.iterdir() if p.is_file())
                  if shader_dir.is_dir() else [])
    checks.eq("extract", "shader_exact_file_set", shader_set,
              sorted(Path(rel).name for rel, _, _ in SHADER_PINS))

    extras_counts = {"analysis": 0, "movies": 0, "data": 0, "assets": 0}
    asset_files = 0
    for p in files:
        rel = p.relative_to(root).as_posix()
        top = rel.split("/", 1)[0]
        if top in ("analysis", "movies", "data"):
            extras_counts[top] += 1
        elif rel == "assets/prepared_movies_manifest.json" or rel.startswith("assets/shaders/"):
            extras_counts["assets"] += 1
        elif rel.startswith("assets/"):
            asset_files += 1
    facts["extras_counts"] = extras_counts
    facts["extras_total"] = sum(extras_counts.values())
    facts["asset_files"] = asset_files
    checks.eq("extract", "extras_prefix_counts", extras_counts, EXTRAS_PREFIX_COUNTS)
    checks.eq("extract", "extras_total", sum(extras_counts.values()), EXTRAS_TOTAL)
    checks.eq("extract", "asset_files", asset_files, ASSET_FILES)

    eboot = root / "eboot.bin"
    eb = eboot.read_bytes() if eboot.is_file() else b""
    eb_sha = hashlib.sha256(eb).hexdigest() if eb else None
    facts["eboot"] = {"bytes": len(eb), "sha256": eb_sha, "magic": eb[:4].hex()}
    checks.eq("extract", "eboot_sha256", eb_sha, EBOOT_SHA256)
    checks.eq("extract", "eboot_bytes", len(eb), EBOOT_BYTES)
    checks.eq("extract", "eboot_magic", eb[:4].hex(), EBOOT_MAGIC)
    clean = eb.count(b"\x00" + CLEAN_SHADER_DIR + b"\x00")
    mangled = eb.count(HOST_MANGLED_SHADER_DIR)
    cdrive = eb.count(b"C:/")
    facts["eboot"]["nul_delimited_clean_shader_dir"] = clean
    facts["eboot"]["host_mangled_shader_dir"] = mangled
    facts["eboot"]["c_drive_tokens"] = cdrive
    if cdrive:
        idx = eb.find(b"C:/")
        facts["eboot"]["c_drive_token_excerpt"] = eb[max(0, idx - 24): idx + 96].decode(
            "latin-1", "replace")
    checks.eq("extract", "eboot_clean_shader_default_nul_token", clean, 1)
    checks.eq("extract", "eboot_host_mangled_shader_default", mangled, 0)
    checks.eq("extract", "eboot_no_program_files_path", eb.count(b"Program Files"), 0)
    return facts


def audit_elf(checks: Checks, elf: Path, bad_elfs: list[Path]) -> dict[str, Any]:
    b = elf.read_bytes()
    facts: dict[str, Any] = {
        "canonical": {
            "path": str(elf),
            "bytes": len(b),
            "sha256": hashlib.sha256(b).hexdigest(),
            "magic": b[:4].hex(),
            "clean_nul_shader_dir": b.count(b"\x00" + CLEAN_SHADER_DIR + b"\x00"),
            "clean_token_offset": hex(b.find(CLEAN_SHADER_DIR)) if CLEAN_SHADER_DIR in b else None,
            "host_mangled_shader_dir": b.count(HOST_MANGLED_SHADER_DIR),
            "program_files_tokens": b.count(b"Program Files"),
            "c_drive_tokens": b.count(b"C:/"),
            "d_drive_tokens": b.count(b"D:/"),
        }
    }
    c = facts["canonical"]
    checks.eq("elf", "canonical_sha256", c["sha256"], CANONICAL_ELF_SHA256)
    checks.eq("elf", "canonical_bytes", c["bytes"], CANONICAL_ELF_BYTES)
    checks.eq("elf", "canonical_magic", c["magic"], "7f454c46")
    checks.eq("elf", "canonical_clean_shader_dir_nul_token", c["clean_nul_shader_dir"], 1)
    checks.eq("elf", "canonical_host_mangled_shader_dir", c["host_mangled_shader_dir"], 0)
    checks.eq("elf", "canonical_program_files_tokens", c["program_files_tokens"], 0)
    checks.eq("elf", "canonical_c_drive_tokens", c["c_drive_tokens"], 0)
    checks.eq("elf", "canonical_d_drive_tokens", c["d_drive_tokens"], 0)

    rejected = []
    for bad_elf in bad_elfs:
        bb = bad_elf.read_bytes()
        sha = hashlib.sha256(bb).hexdigest()
        bad = {
            "path": str(bad_elf),
            "bytes": len(bb),
            "sha256": sha,
            "known_rejected_label": REJECTED_ELFS.get(sha),
            "host_mangled_shader_dir": bb.count(HOST_MANGLED_SHADER_DIR),
            "host_mangled_offset": hex(bb.find(HOST_MANGLED_SHADER_DIR)) if HOST_MANGLED_SHADER_DIR in bb else None,
            "clean_nul_shader_dir": bb.count(b"\x00" + CLEAN_SHADER_DIR + b"\x00"),
        }
        rejected.append(bad)
        tag = sha[:8]
        checks.add("elf", f"rejected_interim_elf_{tag}_known_sha256",
                   sha in REJECTED_ELFS, {"sha256": sha, "label": bad["known_rejected_label"]})
        checks.add("elf", f"rejected_interim_elf_{tag}_has_host_mangled_shader_dir",
                   bad["host_mangled_shader_dir"] >= 1,
                   {"count": bad["host_mangled_shader_dir"], "offset": bad["host_mangled_offset"]})
        checks.eq("elf", f"rejected_interim_elf_{tag}_clean_nul_token_count",
                  bad["clean_nul_shader_dir"], 0)
    facts["rejected_interim_elfs"] = rejected
    return facts


def audit_provenance(checks: Checks, root: Path, repo: Path, source_ref: str,
                     tag: str, owner_tip: str) -> dict[str, Any]:
    facts: dict[str, Any] = {}

    src = git_resolve(repo, source_ref)
    tag_commit = git_resolve(repo, tag)
    tip = git_resolve(repo, owner_tip)
    facts["resolved"] = {"source_ref": src, "tag": tag_commit, "owner_tip": tip}
    checks.eq("provenance", "artifact_source_ref", src, ARTIFACT_SOURCE_COMMIT)
    checks.add("provenance", "release_tag_resolves", tag_commit is not None, tag_commit)
    checks.eq("provenance", "owner_tip", tip, OWNER_LATEST_TIP)

    payload_dir = root / "data" / "gameplay"
    payload_files = sorted(p for p in payload_dir.rglob("*") if p.is_file())
    facts["payload_data_gameplay_files"] = len(payload_files)
    checks.add("provenance", "payload_data_gameplay_files_present",
               len(payload_files) > 0, len(payload_files))

    for label, ref in (("artifact_source", src), ("release_tag", tag_commit)):
        matched = mismatched = missing = 0
        for p in payload_files:
            rel = p.relative_to(root).as_posix()
            blob = git_show(repo, ref, rel) if ref else None
            if blob is None:
                missing += 1
            elif blob == p.read_bytes():
                matched += 1
            else:
                mismatched += 1
        facts[f"{label}_match"] = {"ref": ref, "matched": matched,
                                   "mismatched": mismatched, "missing": missing}
        checks.add("provenance", f"{label}_payload_data_bytes_match",
                   missing == 0 and mismatched == 0
                   and len(payload_files) > 0 and matched == len(payload_files),
                   facts[f"{label}_match"])

    tip_exact = tip_source_only = tip_derived_only = tip_content_diff = tip_missing = 0
    tip_diff_files: list[str] = []
    tip_pin_files: list[str] = []
    for p in payload_files:
        rel = p.relative_to(root).as_posix()
        blob = git_show(repo, tip, rel) if tip else None
        cur = p.read_bytes()
        if blob is None:
            tip_missing += 1
            continue
        if blob == cur:
            tip_exact += 1
            continue
        try:
            a = json.loads(cur.decode("utf-8"))
            b = json.loads(blob.decode("utf-8"))
        except Exception:
            tip_content_diff += 1
            tip_diff_files.append(rel)
            continue
        if strip_source(a) == strip_source(b):
            tip_source_only += 1
            tip_pin_files.append(rel)
        elif strip_derived_pins(rel, a) == strip_derived_pins(rel, b):
            tip_derived_only += 1
            tip_pin_files.append(rel)
        else:
            tip_content_diff += 1
            tip_diff_files.append(rel)
    tip_pin_only = tip_source_only + tip_derived_only
    facts["owner_tip_vs_payload"] = {
        "ref": tip,
        "exact": tip_exact,
        "source_pin_only_diff": tip_source_only,
        "derived_hash_pin_only_diff": tip_derived_only,
        "pin_only_diff_total": tip_pin_only,
        "content_diff": tip_content_diff,
        "missing": tip_missing,
        "content_diff_files": tip_diff_files,
        "pin_diff_files": sorted(tip_pin_files),
    }
    checks.add("provenance", "owner_tip_content_unchanged_excluding_provenance_pins",
               tip_missing == 0 and tip_content_diff == 0 and tip_pin_only > 0,
               {k: facts["owner_tip_vs_payload"][k] for k in
                ("exact", "source_pin_only_diff", "derived_hash_pin_only_diff",
                 "content_diff", "missing")})
    checks.add("provenance", "owner_tip_byte_differs_from_packaged_payload",
               tip_pin_only > 0 and tip_content_diff == 0,
               {"pin_only_diff_total": tip_pin_only, "exact": tip_exact})
    return facts


def audit_bootslice(checks: Checks, path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    assets = data.get("assets") or []
    loaded = sum(1 for a in assets if a.get("loaded") is True and a.get("present") is True)
    trace = data.get("trace") or {}
    facts = {
        "ok": data.get("ok"),
        "reached_title": data.get("reached_title"),
        "final_phase": data.get("final_phase"),
        "ticks": data.get("ticks"),
        "trace_hash": trace.get("hash"),
        "trace_lines": trace.get("lines"),
        "assets_loaded": f"{loaded}/{len(assets)}",
        "error": data.get("error"),
        "logo_played": (data.get("logo") or {}).get("played"),
    }
    checks.add("bootslice", "host_boot_slice_ok",
               data.get("ok") is True and data.get("reached_title") is True, facts)
    checks.eq("bootslice", "trace_hash", trace.get("hash"), BOOTSLICE_TRACE_HASH)
    checks.eq("bootslice", "ticks", data.get("ticks"), BOOTSLICE_TICKS)
    checks.eq("bootslice", "assets_loaded", loaded, len(assets))
    checks.eq("bootslice", "error_empty", data.get("error"), "")
    return facts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="agent-6 p95 final artifact crash-fix closure verifier")
    ap.add_argument("--extract-root", required=True, help="fresh PkgTool extract uroot")
    ap.add_argument("--delivery-json", action="append", required=True,
                    help="fresh-download verifier JSON (repeat per link)")
    ap.add_argument("--elf", required=True, help="canonical ELF a1b86d9f")
    ap.add_argument("--bad-elf", action="append", required=True,
                    help="rejected interim ELF (repeat per binary: be81fbd2, d6942f9a)")
    ap.add_argument("--git-repo", required=True, help="local git repository")
    ap.add_argument("--source-ref", default=ARTIFACT_SOURCE_COMMIT)
    ap.add_argument("--tag", default=RELEASE_TAG)
    ap.add_argument("--owner-tip", default=OWNER_LATEST_TIP)
    ap.add_argument("--bootslice-summary", default=None)
    ap.add_argument("--out", default=None, help="write JSON report here")
    ap.add_argument("--json", action="store_true", help="print JSON report to stdout")
    args = ap.parse_args(argv)

    root = Path(args.extract_root)
    if not root.is_dir():
        print(f"ERROR: extract root not found: {root}", file=sys.stderr)
        return 2
    repo = Path(args.git_repo)
    if not (repo / ".git").exists() and not (repo / ".git").is_file():
        print(f"ERROR: not a git repo: {repo}", file=sys.stderr)
        return 2
    bad_paths = [Path(x) for x in args.bad_elf]
    for p in [Path(args.elf), *bad_paths, *[Path(x) for x in args.delivery_json]]:
        if not p.is_file():
            print(f"ERROR: input not found: {p}", file=sys.stderr)
            return 2

    checks = Checks()
    facts: dict[str, Any] = {}
    facts["delivery"] = audit_delivery(checks, [Path(x) for x in args.delivery_json])
    facts["extract"] = audit_extract(checks, root)
    facts["elf"] = audit_elf(checks, Path(args.elf), bad_paths)
    facts["provenance"] = audit_provenance(checks, root, repo, args.source_ref,
                                           args.tag, args.owner_tip)
    facts["bootslice"] = audit_bootslice(
        checks, Path(args.bootslice_summary) if args.bootslice_summary else None)

    passed = sum(1 for c in checks.items if c["ok"])
    failed = len(checks.items) - passed
    verdict = "PASS" if failed == 0 else "FAIL"
    report = {
        "schema": SCHEMA,
        "tool": TOOL,
        "inputs": {
            "extract_root": str(root),
            "delivery_jsons": [str(Path(x)) for x in args.delivery_json],
            "elf": str(Path(args.elf)),
            "bad_elfs": [str(p) for p in bad_paths],
            "git_repo": str(repo),
            "source_ref": args.source_ref,
            "tag": args.tag,
            "owner_tip": args.owner_tip,
            "bootslice_summary": str(args.bootslice_summary) if args.bootslice_summary else None,
        },
        "verdict": verdict,
        "summary": {"total": len(checks.items), "passed": passed, "failed": failed},
        "checks": checks.items,
        "facts": facts,
    }
    text = json.dumps(report, indent=2, sort_keys=False) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    if args.json:
        sys.stdout.write(text)
    else:
        for c in checks.items:
            if not c["ok"]:
                print(f"[FAIL] {c['group']}.{c['name']}: {c['detail']}")
        print(f"VERDICT {verdict}: {passed}/{len(checks.items)} checks passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
