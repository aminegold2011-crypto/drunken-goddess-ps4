#!/usr/bin/env python3
"""Independent fail-closed staging/payload auditor for Drunken Goddess PS4 p93 (agent-24).

Audits a corrected 321-extra runtime staging tree (``--staged-root``) or the tree
extracted from a final single-file PS4 PKG (``--extract-root``) against the
pinned contract in ``contract_default.json``:

* exact 321-extra path set (no missing/unexpected files, prefix counts);
* per-file bytes/sha256 for every extra (3 boot pins, 85 loose movies, 7 shader
  binaries, 230 fixed runtime files) plus the three dynamic uniform720 manifest
  copies;
* 3 identical uniform720 ``prepared_movies_manifest.json`` copies: schema,
  policy, source manifest, summary invariants, 85 per-video entries, recomputed
  ``pack_digest_sha256``, total output bytes 118,386,369, and explicit rejection
  of the stale action-policy manifest (sha 1df0c144..., output 376,766,973 B);
* 85 loose ``movies/movie_XX.mp4`` + 85 bundle ``assets/video/movie_XX.mp4``
  payloads: bytes, sha256 and ISO-BMFF ``tkhd`` video dimensions 1280x720;
* 7 GNM ``.sb`` shaders: bytes/sha256 pins + ``validate_sb.validate_shader``
  parse/target/base + regenerated manifest digest ``8cfd506e...``;
* assets core: ``assets/manifest.json`` (bytes/sha + 10-pack/2681-entry
  semantics) and all 10 ``assets/packs/*.dgpack`` payload pins;
* core app files present/non-empty (staged: 6; extracted: 4 + optional
  generated ``sce_sys/keystone``).

Stdlib only. Exit codes: 0 PASS, 1 FAIL, 2 input/contract error.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import os
import re
import struct
import sys
import time
from pathlib import Path

SCHEMA = "dgps4.p93.agent24.staging-payload-audit/1"
CONTRACT_SCHEMA = "dgps4.p93.agent24.staging-payload-contract/2"
HERE = Path(__file__).resolve().parent
DEFAULT_CONTRACT = HERE / "contract_default.json"
DEFAULT_VALIDATE_SB = HERE.parents[3] / "scripts" / "ps4" / "opengnm" / "validate_sb.py"
HASH_CHUNK = 4 * 1024 * 1024
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class InputError(Exception):
    """Bad CLI input / environment (exit code 2)."""


class ContractError(Exception):
    """Invalid contract file (exit code 2)."""


def utcnow() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hash_path(path: Path) -> tuple[int, str]:
    h = hashlib.sha256()
    total = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(HASH_CHUNK)
            if not chunk:
                break
            h.update(chunk)
            total += len(chunk)
    return total, h.hexdigest()


def _is_hex64(value) -> bool:
    return isinstance(value, str) and bool(HEX64.match(value))


def _safe_rel(value: str) -> bool:
    if not isinstance(value, str) or not value:
        return False
    if value.startswith("/") or value.startswith("\\") or ":" in value:
        return False
    parts = value.replace("\\", "/").split("/")
    return all(p not in ("", ".", "..") for p in parts)


# --------------------------------------------------------------------------
# Contract validation
# --------------------------------------------------------------------------

def validate_contract(c: dict) -> None:
    def need(cond: bool, msg: str) -> None:
        if not cond:
            raise ContractError(msg)

    need(isinstance(c, dict), "contract must be a JSON object")
    need(c.get("schema") == CONTRACT_SCHEMA, f"unexpected contract schema: {c.get('schema')!r}")

    ex = c.get("extras")
    need(isinstance(ex, dict), "missing extras section")
    files = ex.get("files")
    need(isinstance(files, list) and files, "extras.files must be a non-empty list")
    need(ex.get("count") == len(files), "extras.count != len(extras.files)")
    paths = [f.get("path") for f in files]
    need(all(_safe_rel(p) for p in paths), "invalid extras path")
    need(len(set(paths)) == len(paths), "duplicate extras path")
    need(sorted(paths) == paths, "extras.files must be sorted by path")
    extras_map = {}
    for f in files:
        need(isinstance(f.get("bytes"), int) and f["bytes"] >= 0, f"bad bytes for {f.get('path')}")
        dyn = bool(f.get("dynamic_manifest_copy"))
        if dyn:
            need(f.get("sha256") is None, f"dynamic manifest copy must have null sha256: {f['path']}")
        else:
            need(_is_hex64(f.get("sha256")), f"bad sha256 for {f['path']}")
        extras_map[f["path"]] = f
    need(ex.get("total_bytes") == sum(f["bytes"] for f in files), "extras.total_bytes != sum(files.bytes)")
    need(ex.get("prefix_counts") == dict(sorted(collections.Counter(p.split("/")[0] for p in paths).items())),
         "extras.prefix_counts mismatch")

    mm = c.get("movie_manifest")
    need(isinstance(mm, dict), "missing movie_manifest section")
    copies = mm.get("copies")
    need(isinstance(copies, list) and copies and all(_safe_rel(p) for p in copies), "bad movie_manifest.copies")
    need(len(set(copies)) == len(copies), "duplicate movie_manifest copy path")
    for p in copies:
        need(p in extras_map, f"manifest copy not in extras: {p}")
        need(extras_map[p].get("dynamic_manifest_copy") is True, f"manifest copy not dynamic: {p}")
        need(extras_map[p]["bytes"] == mm.get("expected_bytes"), f"manifest copy bytes mismatch contract: {p}")
    need(isinstance(mm.get("schema"), str) and isinstance(mm.get("policy"), str), "bad manifest schema/policy")
    need(isinstance(mm.get("required_top_level_keys"), list), "bad manifest required_top_level_keys")
    need(isinstance(mm.get("expected_bytes"), int), "bad manifest expected_bytes")
    need(isinstance(mm.get("movie_count"), int) and mm["movie_count"] > 0, "bad manifest movie_count")
    need(isinstance(mm.get("dims"), list) and len(mm["dims"]) == 2, "bad manifest dims")
    need(isinstance(mm.get("output_bytes"), int) and mm["output_bytes"] > 0, "bad manifest output_bytes")
    need(_is_hex64(mm.get("pack_digest_sha256")), "bad pack_digest_sha256")
    need(isinstance(mm.get("summary_expected"), dict) and mm["summary_expected"], "bad summary_expected")
    need(isinstance(mm.get("source_manifest"), dict), "bad source_manifest")
    need(isinstance(mm.get("output_expected"), dict) and mm["output_expected"], "bad output_expected")
    need(isinstance(mm.get("verify_keys_true"), list), "bad verify_keys_true")
    stale = mm.get("stale_action")
    need(isinstance(stale, dict) and _is_hex64(stale.get("sha256")), "bad stale_action")

    mv = c.get("movies")
    need(isinstance(mv, dict), "missing movies section")
    pins = mv.get("pins")
    need(isinstance(pins, list) and len(pins) == mm["movie_count"] == mv.get("count"), "movies.pins count mismatch")
    need(mv.get("total_bytes") == sum(p["bytes"] for p in pins), "movies.total_bytes mismatch")
    need(all(isinstance(p.get("index"), int) and p["index"] == i for i, p in enumerate(pins)),
         "movies.pins indices must be 0..N-1 in order")
    need(all(p.get("name") == f"movie_{p['index']:02d}.mp4" for p in pins), "bad movie pin name")
    need(all(isinstance(p.get("bytes"), int) and _is_hex64(p.get("sha256")) for p in pins), "bad movie pin")
    need(all(mv.get(field) for field in ("loose_dir", "bundle_dir")), "bad movie dirs")
    for p in pins:
        loose = f"{mv['loose_dir']}/{p['name']}"
        need(loose in extras_map, f"loose movie not in extras: {loose}")
        ef = extras_map[loose]
        need(ef["bytes"] == p["bytes"] and ef["sha256"] == p["sha256"], f"extras pin != movie pin: {loose}")

    sh = c.get("shaders")
    need(isinstance(sh, dict), "missing shaders section")
    sp = sh.get("pins")
    need(isinstance(sp, list) and sp, "bad shaders.pins")
    need(_is_hex64(sh.get("manifest_sha256")), "bad shader manifest sha")
    need(isinstance(sh.get("manifest_target"), str) and isinstance(sh.get("manifest_gnm_target_mode"), int),
         "bad shader manifest target")
    names = [p.get("name") for p in sp]
    need(len(set(names)) == len(names), "duplicate shader name")
    for p in sp:
        need(_safe_rel(p.get("path")), "bad shader path")
        need(p["path"] == f"{sh['dir']}/{p['name']}", f"shader path/name mismatch: {p.get('path')}")
        need(isinstance(p.get("bytes"), int) and _is_hex64(p.get("sha256")), f"bad shader pin: {p.get('name')}")
        need(p["path"] in extras_map, f"shader not in extras: {p['path']}")
        ef = extras_map[p["path"]]
        need(ef["bytes"] == p["bytes"] and ef["sha256"] == p["sha256"], f"extras pin != shader pin: {p['path']}")

    cf = c.get("core_files")
    need(isinstance(cf, dict), "missing core_files section")
    for key in ("staging_app", "extract_required", "extract_allowed_generated"):
        need(isinstance(cf.get(key), list) and all(_safe_rel(p) for p in cf[key]), f"bad core_files.{key}")
    need(len(set(cf["staging_app"])) == len(cf["staging_app"]), "duplicate staging_app path")
    need(len(set(cf["extract_required"])) == len(cf["extract_required"]), "duplicate extract_required path")
    need(len(set(cf["extract_allowed_generated"])) == len(cf["extract_allowed_generated"]),
         "duplicate extract_allowed_generated path")
    need(not (set(cf["extract_allowed_generated"]) & set(cf["extract_required"])), "generated overlaps required")
    staging_gen = cf.get("staging_allowed_generated", [])
    need(isinstance(staging_gen, list) and all(_safe_rel(p) for p in staging_gen),
         "bad core_files.staging_allowed_generated")
    need(len(set(staging_gen)) == len(staging_gen), "duplicate staging_allowed_generated path")
    need(not (set(staging_gen) & set(cf["staging_app"])), "staging generated overlaps staging_app")
    am = cf.get("asset_manifest")
    need(isinstance(am, dict) and _safe_rel(am.get("path")), "bad asset_manifest")
    need(isinstance(am.get("bytes"), int) and _is_hex64(am.get("sha256")), "bad asset_manifest pin")
    packs = cf.get("packs")
    need(isinstance(packs, list) and packs, "bad core_files.packs")
    need(len({p.get("id") for p in packs}) == len(packs), "duplicate pack id")
    need(len({p.get("path") for p in packs}) == len(packs), "duplicate pack path")
    for p in packs:
        need(_safe_rel(p.get("path")) and isinstance(p.get("bytes"), int) and _is_hex64(p.get("sha256")),
             f"bad pack pin: {p.get('id')}")
    need(cf.get("packs_total_bytes") == sum(p["bytes"] for p in packs), "packs_total_bytes mismatch")
    need(cf.get("assets_total_bytes") == sum(p["bytes"] for p in packs) + mv["total_bytes"] + am["bytes"],
         "assets_total_bytes mismatch")

    # Cross-section disjointness
    extras_set = set(paths)
    asset_core = {am["path"]} | {p["path"] for p in packs} | {
        f"{mv['bundle_dir']}/{p['name']}" for p in pins
    }
    need(not (extras_set & asset_core), "extras overlap asset core paths")
    need(not (extras_set & set(cf["staging_app"])), "extras overlap staging app paths")
    need(not (asset_core & set(cf["staging_app"])), "asset core overlaps staging app paths")
    need(set(cf["extract_required"]) <= set(cf["staging_app"]), "extract_required not subset of staging_app")


def load_contract(path: Path) -> dict:
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise InputError(f"cannot read contract {path}: {exc}") from exc
    try:
        contract = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ContractError(f"invalid contract JSON {path}: {exc}") from exc
    validate_contract(contract)
    contract["_contract_path"] = str(path)
    contract["_contract_sha256"] = sha256_bytes(data)
    return contract


def load_validator(path: Path):
    if not path.is_file():
        raise InputError(f"validate_sb.py not found: {path}")
    spec = importlib.util.spec_from_file_location("agent24_validate_sb", str(path))
    if spec is None or spec.loader is None:
        raise InputError(f"cannot load validator module: {path}")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:  # noqa: BLE001
        raise InputError(f"failed loading validator {path}: {exc}") from exc
    for attr in ("validate_shader", "ValidationError", "REQUIRED_SHADERS", "STAGE_BY_SUFFIX"):
        if not hasattr(mod, attr):
            raise InputError(f"validator {path} missing required symbol {attr}")
    return mod


# --------------------------------------------------------------------------
# Filesystem inventory
# --------------------------------------------------------------------------

def walk_tree(root: Path):
    files: dict[str, Path] = {}
    symlinks: list[str] = []
    nonregular: list[str] = []

    def is_link_or_junction(p: Path) -> bool:
        try:
            if p.is_symlink():
                return True
            is_junction = getattr(p, "is_junction", None)
            if callable(is_junction) and is_junction():
                return True
        except OSError:
            return True
        return False

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        filenames.sort()
        base = Path(dirpath)
        for d in list(dirnames):
            p = base / d
            if is_link_or_junction(p):
                symlinks.append(p.relative_to(root).as_posix())
                dirnames.remove(d)
        for f in filenames:
            p = base / f
            rel = p.relative_to(root).as_posix()
            if is_link_or_junction(p):
                symlinks.append(rel)
                continue
            if p.is_file():
                files[rel] = p
            else:
                nonregular.append(rel)
    return files, symlinks, nonregular


# --------------------------------------------------------------------------
# ISO-BMFF movie dimension parser
# --------------------------------------------------------------------------

def iter_boxes(data: bytes, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        size = struct.unpack_from(">I", data, pos)[0]
        btype = data[pos + 4:pos + 8]
        header = 8
        if size == 1:
            if pos + 16 > end:
                raise ValueError(f"truncated largesize box {btype!r} at {pos}")
            size = struct.unpack_from(">Q", data, pos + 8)[0]
            header = 16
        elif size == 0:
            size = end - pos
        if size < header or pos + size > end:
            raise ValueError(f"invalid box {btype!r} size={size} at {pos} (end={end})")
        yield btype, pos + header, pos + size
        pos += size
    if pos != end:
        raise ValueError(f"trailing {end - pos} byte(s) at offset {pos}")


def parse_video_dims(data: bytes) -> tuple[int, int]:
    moov = None
    for btype, pstart, pend in iter_boxes(data, 0, len(data)):
        if btype == b"moov":
            moov = (pstart, pend)
            break
    if moov is None:
        raise ValueError("no top-level moov box")
    dims_found: list[tuple[int, int]] = []
    for btype, tstart, tend in iter_boxes(data, moov[0], moov[1]):
        if btype != b"trak":
            continue
        tkhd_payload = None
        handler = None
        for ctype, cstart, cend in iter_boxes(data, tstart, tend):
            if ctype == b"tkhd":
                tkhd_payload = data[cstart:cend]
            elif ctype == b"mdia":
                for mtype, mstart, mend in iter_boxes(data, cstart, cend):
                    if mtype == b"hdlr" and mend - mstart >= 12:
                        handler = data[mstart + 8:mstart + 12]
        if handler == b"vide":
            if tkhd_payload is None:
                raise ValueError("video trak has no tkhd")
            if len(tkhd_payload) < 84:
                raise ValueError(f"tkhd too short ({len(tkhd_payload)} bytes)")
            wf = struct.unpack_from(">I", tkhd_payload, len(tkhd_payload) - 8)[0]
            hf = struct.unpack_from(">I", tkhd_payload, len(tkhd_payload) - 4)[0]
            if (wf & 0xFFFF) or (hf & 0xFFFF):
                raise ValueError(f"fractional tkhd dims {wf / 65536}x{hf / 65536}")
            dims_found.append((wf >> 16, hf >> 16))
    if not dims_found:
        raise ValueError("no video trak (hdlr vide) with tkhd")
    if len(set(dims_found)) != 1:
        raise ValueError(f"conflicting video trak dims: {dims_found}")
    return dims_found[0]


# --------------------------------------------------------------------------
# Audit
# --------------------------------------------------------------------------

def audit_tree(root: Path, mode: str, contract: dict, validate_sb_path: Path,
               expect_manifest_sha: str | None = None) -> dict:
    if mode not in ("staged", "extract"):
        raise InputError(f"invalid mode {mode!r}")
    if not root.is_dir():
        raise InputError(f"audit root is not a directory: {root}")
    validate_contract(contract)
    validator = load_validator(validate_sb_path)

    started = time.monotonic()
    checks: list[dict] = []
    diffs: dict[str, object] = {}

    def add(cid: str, ok: bool, detail: str, diff=None) -> bool:
        item = {"id": cid, "ok": bool(ok), "detail": detail}
        checks.append(item)
        if diff is not None:
            diffs[cid] = diff
        return ok

    extras_files_list = contract["extras"]["files"]
    extras_map = {f["path"]: f for f in extras_files_list}
    cf = contract["core_files"]
    am = cf["asset_manifest"]
    pack_list = cf["packs"]
    pack_map = {p["path"]: p for p in pack_list}
    mv = contract["movies"]
    movie_pins = mv["pins"]
    mm = contract["movie_manifest"]
    sh = contract["shaders"]
    outer_stale = mm["stale_action"]

    extras_set = set(extras_map)
    asset_core_set = {am["path"]} | set(pack_map) | {
        f"{mv['bundle_dir']}/{p['name']}" for p in movie_pins
    }
    core_required = list(cf["staging_app"] if mode == "staged" else cf["extract_required"])
    core_generated = (list(cf.get("staging_allowed_generated", [])) if mode == "staged"
                      else list(cf["extract_allowed_generated"]))
    expected_required = extras_set | asset_core_set | set(core_required)
    expected_allowed = expected_required | set(core_generated)

    files, symlinks, nonregular = walk_tree(root)
    present = set(files)

    # ---- 1. Inventory -----------------------------------------------------
    missing = sorted(expected_required - present)
    unexpected = sorted(present - expected_allowed)
    generated_present = sorted(present & set(core_generated))
    total_expected = len(expected_required) + len(generated_present)

    add("inventory.symlinks", not symlinks,
        f"symlinks/junctions={len(symlinks)} (must be 0)", symlinks if symlinks else None)
    add("inventory.nonregular", not nonregular,
        f"non-regular files={len(nonregular)} (must be 0)", nonregular if nonregular else None)
    add("inventory.missing", not missing,
        f"missing expected files={len(missing)} (expected {len(expected_required)})",
        missing if missing else None)
    add("inventory.unexpected", not unexpected,
        f"unexpected files={len(unexpected)} (allowed={len(expected_allowed)})",
        unexpected if unexpected else None)
    total_ok = len(files) == total_expected
    add("inventory.total_files", total_ok,
        f"total files={len(files)} expected={total_expected} "
        f"(required={len(expected_required)} + allowed_generated_present={len(generated_present)})",
        None if total_ok else {"actual": len(files), "expected": total_expected,
                               "required": len(expected_required), "generated_present": generated_present})

    present_extras = sorted(present & extras_set)
    missing_extras = sorted(extras_set - present)
    actual_prefix = dict(sorted(collections.Counter(p.split("/")[0] for p in present_extras).items()))
    extras_inv_ok = (not missing_extras) and len(present_extras) == contract["extras"]["count"] and \
                    actual_prefix == contract["extras"]["prefix_counts"]
    add("extras.inventory", extras_inv_ok,
        f"extras present={len(present_extras)}/{contract['extras']['count']} "
        f"prefix_counts={actual_prefix}",
        None if extras_inv_ok else {"missing_extras": missing_extras,
                                    "actual_prefix_counts": actual_prefix,
                                    "expected_prefix_counts": contract["extras"]["prefix_counts"]})

    present_asset_core = sorted(present & asset_core_set)
    asset_core_ok = len(present_asset_core) == len(asset_core_set)
    add("inventory.asset_core", asset_core_ok,
        f"asset core files present={len(present_asset_core)}/{len(asset_core_set)} "
        f"(1 manifest + {len(pack_list)} packs + {len(movie_pins)} bundle videos)",
        None if asset_core_ok else {"missing": sorted(asset_core_set - present)})

    missing_core = [p for p in core_required if p not in present]
    add("core.required_present", not missing_core,
        f"core app files present={len(core_required) - len(missing_core)}/{len(core_required)} "
        f"mode={mode}" + (f" allowed_generated_present={generated_present}" if mode == "extract" else ""),
        None if not missing_core else {"missing": missing_core})

    # ---- caches -----------------------------------------------------------
    info_cache: dict[str, dict] = {}

    def hash_rel(rel: str) -> tuple[int, str]:
        if rel in info_cache:
            info = info_cache[rel]
            return info["bytes"], info["sha256"]
        size, sha = hash_path(files[rel])
        info_cache[rel] = {"bytes": size, "sha256": sha}
        return size, sha

    def analyze_movie(rel: str) -> dict:
        if rel in info_cache and "dims" in info_cache[rel]:
            return info_cache[rel]
        data = files[rel].read_bytes()
        sha = sha256_bytes(data)
        dims = None
        dims_error = None
        try:
            dims = list(parse_video_dims(data))
        except Exception as exc:  # noqa: BLE001
            dims_error = str(exc)
        info = {"bytes": len(data), "sha256": sha, "dims": dims, "dims_error": dims_error}
        info_cache[rel] = info
        return info

    # ---- 2. Uniform720 manifest (3 copies) --------------------------------
    copies = list(mm["copies"])
    copy_info: dict[str, dict] = {}
    raw_copies: dict[str, bytes] = {}
    for rel in copies:
        if rel not in files:
            copy_info[rel] = {"exists": False}
            continue
        raw = files[rel].read_bytes()
        raw_copies[rel] = raw
        copy_info[rel] = {"exists": True, "bytes": len(raw), "sha256": sha256_bytes(raw)}
        info_cache.setdefault(rel, {"bytes": len(raw), "sha256": copy_info[rel]["sha256"]})
    present_copies = [r for r in copies if copy_info[r]["exists"]]
    copies_present = len(present_copies) == len(copies)
    add("manifest.copies_present", copies_present,
        f"manifest copies present={len(present_copies)}/{len(copies)}",
        None if copies_present else copy_info)

    distinct = {(ci["bytes"], ci["sha256"]) for ci in copy_info.values() if ci["exists"]}
    copies_identical = copies_present and len(distinct) == 1
    add("manifest.copies_identical", copies_identical,
        f"distinct (bytes,sha256) among {len(copies)} copies={len(distinct)}",
        None if copies_identical else copy_info)

    primary_rel = present_copies[0] if present_copies else None
    manifest_obj = None
    manifest_parse_error = None
    if primary_rel is not None:
        try:
            manifest_obj = json.loads(raw_copies[primary_rel].decode("utf-8"))
            if not isinstance(manifest_obj, dict):
                manifest_parse_error = "top-level JSON value is not an object"
                manifest_obj = None
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            manifest_parse_error = str(exc)
    else:
        manifest_parse_error = "no manifest copy present"

    actual_manifest_sha = copy_info[primary_rel]["sha256"] if primary_rel else None
    actual_manifest_bytes = copy_info[primary_rel]["bytes"] if primary_rel else None
    stale_hits = [r for r in copies if copy_info[r].get("sha256") == outer_stale["sha256"]]
    if actual_manifest_sha:
        if actual_manifest_sha == outer_stale["sha256"]:
            classification = "stale-action-policy"
        elif actual_manifest_sha == mm.get("upstream_a48_run_sha256"):
            classification = "upstream-a48-run"
        else:
            known = mm.get("known_regenerated_sha256") or {}
            classification = "known-regenerated" if any(
                actual_manifest_sha.startswith(k[:8]) for k in known
            ) else "unknown-regenerated"
    else:
        classification = "missing"

    stale_flags = []
    if stale_hits:
        stale_flags.append(f"copy sha256 == stale action-policy sha ({outer_stale['sha256']})")
    if manifest_obj is not None:
        if manifest_obj.get("policy") == outer_stale.get("policy"):
            stale_flags.append(f"policy == {outer_stale.get('policy')!r} (stale action policy)")
        sm = manifest_obj.get("summary") if isinstance(manifest_obj.get("summary"), dict) else {}
        if sm.get("output_bytes") == outer_stale.get("output_bytes"):
            stale_flags.append(f"summary.output_bytes == stale {outer_stale.get('output_bytes')}")
    stale_ok = not stale_flags
    add("manifest.not_stale_action", stale_ok,
        "uniform720 semantics / stale action-policy rejection" if stale_ok else "; ".join(stale_flags),
        None if stale_ok else {"stale_hits": stale_hits, "flags": stale_flags,
                               "actual_sha256": actual_manifest_sha})

    # schema / required keys / policy
    schema_key_mismatches: list[dict] = []
    if manifest_obj is None:
        schema_key_mismatches.append({"field": "<parse>", "expected": "valid JSON object",
                                      "actual": manifest_parse_error})
    else:
        for key in mm["required_top_level_keys"]:
            if key not in manifest_obj:
                schema_key_mismatches.append({"field": key, "expected": "present", "actual": "<missing>"})
        for key, expected in (("schema", mm["schema"]), ("policy", mm["policy"])):
            actual = manifest_obj.get(key)
            if actual != expected:
                schema_key_mismatches.append({"field": key, "expected": expected, "actual": actual})
        if not isinstance(manifest_obj.get("task"), str) or not manifest_obj.get("task"):
            schema_key_mismatches.append({"field": "task", "expected": "non-empty string",
                                          "actual": manifest_obj.get("task")})
    schema_ok = not schema_key_mismatches
    add("manifest.schema_policy", schema_ok,
        "schema/policy/required keys ok" if schema_ok else f"manifest schema/policy mismatches={len(schema_key_mismatches)}",
        None if schema_ok else schema_key_mismatches)

    # source manifest
    src_mismatches: list[dict] = []
    if manifest_obj is not None:
        actual_src = manifest_obj.get("source_manifest")
        if not isinstance(actual_src, dict):
            src_mismatches.append({"field": "source_manifest", "expected": mm["source_manifest"],
                                   "actual": actual_src})
        else:
            for key, expected in mm["source_manifest"].items():
                if actual_src.get(key) != expected:
                    src_mismatches.append({"field": f"source_manifest.{key}", "expected": expected,
                                           "actual": actual_src.get(key)})
    else:
        src_mismatches.append({"field": "source_manifest", "expected": mm["source_manifest"],
                               "actual": manifest_parse_error})
    add("manifest.source_manifest", not src_mismatches,
        "source_manifest pins match" if not src_mismatches else f"source_manifest mismatches={len(src_mismatches)}",
        None if not src_mismatches else src_mismatches)

    # summary
    summary_mismatches: list[dict] = []
    summary_obj = {}
    if manifest_obj is not None:
        summary_obj = manifest_obj.get("summary") if isinstance(manifest_obj.get("summary"), dict) else {}
        if not summary_obj:
            summary_mismatches.append({"field": "summary", "expected": "object", "actual": summary_obj})
        else:
            for key, expected in mm["summary_expected"].items():
                actual = summary_obj.get(key, "<missing>")
                if actual != expected:
                    summary_mismatches.append({"field": f"summary.{key}", "expected": expected, "actual": actual})
    else:
        summary_mismatches.append({"field": "summary", "expected": mm["summary_expected"],
                                   "actual": manifest_parse_error})
    add("manifest.summary", not summary_mismatches,
        "summary invariants match" if not summary_mismatches else f"summary mismatches={len(summary_mismatches)}",
        None if not summary_mismatches else summary_mismatches)

    # videos entries
    video_field_mismatches: list[dict] = []
    videos_list = None
    total_video_output_bytes = 0
    if manifest_obj is not None:
        videos_list = manifest_obj.get("videos")
        if not isinstance(videos_list, list):
            video_field_mismatches.append({"index": None, "field": "videos", "expected": "list",
                                           "actual": type(videos_list).__name__})
            videos_list = None
        elif len(videos_list) != len(movie_pins):
            video_field_mismatches.append({"index": None, "field": "len(videos)",
                                           "expected": len(movie_pins), "actual": len(videos_list)})
    else:
        video_field_mismatches.append({"index": None, "field": "videos", "expected": "85 entries",
                                       "actual": manifest_parse_error})

    out_exp = mm.get("output_expected", {})
    verify_keys = mm.get("verify_keys_true", [])
    ew, eh = mm["dims"]
    if videos_list is not None:
        for i, pin in enumerate(movie_pins):
            if i >= len(videos_list):
                video_field_mismatches.append({"index": i, "field": "entry", "expected": "entry",
                                               "actual": "<missing>"})
                continue
            entry = videos_list[i]
            if not isinstance(entry, dict):
                video_field_mismatches.append({"index": i, "field": "entry", "expected": "object",
                                               "actual": type(entry).__name__})
                continue

            def vchk(field: str, expected, actual) -> None:
                if actual != expected:
                    video_field_mismatches.append({"index": i, "field": field,
                                                   "expected": expected, "actual": actual})

            vchk("index", i, entry.get("index"))
            rel_out = f"{mv['loose_dir']}/{pin['name']}"
            vchk("output_relpath", rel_out, entry.get("output_relpath"))
            vchk("action", "transcode", entry.get("action"))
            vchk("ok", True, entry.get("ok"))
            vchk("errors", [], entry.get("errors"))
            inp = entry.get("input") if isinstance(entry.get("input"), dict) else {}
            in_sha = inp.get("sha256")
            if not _is_hex64(in_sha):
                video_field_mismatches.append({"index": i, "field": "input.sha256",
                                               "expected": "64-hex", "actual": in_sha})
            if not isinstance(inp.get("bytes"), int) or inp.get("bytes", 0) <= 0:
                video_field_mismatches.append({"index": i, "field": "input.bytes",
                                               "expected": ">0 int", "actual": inp.get("bytes")})
            out = entry.get("output") if isinstance(entry.get("output"), dict) else {}
            vchk("output.bytes", pin["bytes"], out.get("bytes"))
            vchk("output.sha256", pin["sha256"], out.get("sha256"))
            vchk("output.width", ew, out.get("width"))
            vchk("output.height", eh, out.get("height"))
            for key, expected in out_exp.items():
                vchk(f"output.{key}", expected, out.get(key))
            if isinstance(out.get("bytes"), int):
                total_video_output_bytes += out.get("bytes")
            ver = entry.get("verify") if isinstance(entry.get("verify"), dict) else {}
            for key in verify_keys:
                vchk(f"verify.{key}", True, ver.get(key))
            vchk("verify.errors", [], ver.get("errors"))
            vchk("verify.decode_errors", [], ver.get("decode_errors"))

    videos_sem_ok = not video_field_mismatches
    add("manifest.videos_semantics", videos_sem_ok,
        f"video entries audited={len(movie_pins)} field mismatches={len(video_field_mismatches)}",
        None if videos_sem_ok else video_field_mismatches)

    # pack digest recomputation
    recomputed_digest = None
    digest_error = None
    if videos_list is not None and len(videos_list) == len(movie_pins):
        lines = []
        valid_for_digest = True
        for i, entry in enumerate(videos_list):
            try:
                idx = entry["index"]
                action = entry["action"]
                in_sha = entry["input"]["sha256"]
                out_sha = entry["output"]["sha256"]
                out_bytes = entry["output"]["bytes"]
                if not (isinstance(idx, int) and isinstance(action, str) and _is_hex64(in_sha) and
                        _is_hex64(out_sha) and isinstance(out_bytes, int)):
                    valid_for_digest = False
                    digest_error = f"invalid digest field types at index {i}"
                    break
                lines.append(f"{idx}\t{action}\t{in_sha}\t{out_sha}\t{out_bytes}\n")
            except (KeyError, TypeError) as exc:
                valid_for_digest = False
                digest_error = f"missing digest field at index {i}: {exc}"
                break
        if valid_for_digest:
            recomputed_digest = sha256_bytes("".join(lines).encode("ascii"))
    elif videos_list is not None:
        digest_error = f"videos length {len(videos_list)} != {len(movie_pins)}"
    else:
        digest_error = "videos unavailable"

    summary_digest = summary_obj.get("pack_digest_sha256")
    digest_ok = (recomputed_digest is not None and recomputed_digest == summary_digest and
                 recomputed_digest == mm["pack_digest_sha256"])
    digest_diff = {
        "expected_contract": mm["pack_digest_sha256"],
        "summary_pack_digest_sha256": summary_digest,
        "recomputed_sha256": recomputed_digest,
        "error": digest_error,
    }
    add("manifest.pack_digest", digest_ok,
        f"recomputed pack_digest={recomputed_digest} expected={mm['pack_digest_sha256']}"
        + (f" ({digest_error})" if digest_error else ""),
        None if digest_ok else digest_diff)

    outputs_total_ok = (videos_list is not None and len(videos_list) == len(movie_pins) and
                        total_video_output_bytes == mm["output_bytes"] ==
                        summary_obj.get("output_bytes"))
    add("manifest.payload_bytes", outputs_total_ok,
        f"sum(video output bytes)={total_video_output_bytes} expected={mm['output_bytes']} "
        f"summary.output_bytes={summary_obj.get('output_bytes')}",
        None if outputs_total_ok else {"sum_video_output_bytes": total_video_output_bytes,
                                       "expected_contract": mm["output_bytes"],
                                       "summary_output_bytes": summary_obj.get("output_bytes")})

    if expect_manifest_sha:
        exp_ok = actual_manifest_sha == expect_manifest_sha.lower()
        add("manifest.expect_sha", exp_ok,
            f"actual manifest sha256={actual_manifest_sha} expected={expect_manifest_sha.lower()}",
            None if exp_ok else {"actual": actual_manifest_sha, "expected": expect_manifest_sha.lower()})
    if manifest_obj is None:
        add("manifest.parsed", False, f"manifest parse failed: {manifest_parse_error}",
            {"error": manifest_parse_error})
    else:
        add("manifest.parsed", True,
            f"primary={primary_rel} bytes={actual_manifest_bytes} sha256={actual_manifest_sha} "
            f"classification={classification}")

    # ---- 3. Extras per-file payload pins -----------------------------------
    extras_mismatches: list[dict] = []
    extras_actual_total = 0
    for ef in extras_files_list:
        rel = ef["path"]
        if rel not in files:
            continue
        if rel.startswith(f"{mv['loose_dir']}/") and rel.endswith(".mp4"):
            info = analyze_movie(rel)
        else:
            b, s = hash_rel(rel)
            info = {"bytes": b, "sha256": s}
        extras_actual_total += info["bytes"]
        reasons = []
        if info["bytes"] != ef["bytes"]:
            reasons.append(f"bytes expected={ef['bytes']} actual={info['bytes']}")
        if ef.get("dynamic_manifest_copy"):
            exp_sha = actual_manifest_sha
        else:
            exp_sha = ef["sha256"]
        if exp_sha is not None and info["sha256"] != exp_sha:
            reasons.append(f"sha256 expected={exp_sha} actual={info['sha256']}")
        if reasons:
            extras_mismatches.append({
                "path": rel,
                "expected": {"bytes": ef["bytes"], "sha256": exp_sha},
                "actual": {"bytes": info["bytes"], "sha256": info["sha256"]},
                "reasons": reasons,
            })
    extras_ok = (not extras_mismatches) and len(present_extras) == contract["extras"]["count"]
    add("extras.payloads", extras_ok,
        f"extras payload pins matched={len(present_extras) - len(extras_mismatches)}/{contract['extras']['count']} "
        f"mismatches={len(extras_mismatches)}",
        None if extras_ok else extras_mismatches)

    extras_total_ok = extras_actual_total == contract["extras"]["total_bytes"] and \
                      len(present_extras) == contract["extras"]["count"]
    add("extras.total_bytes", extras_total_ok,
        f"extras actual bytes={extras_actual_total} expected={contract['extras']['total_bytes']}",
        None if extras_total_ok else {"actual": extras_actual_total,
                                      "expected": contract["extras"]["total_bytes"],
                                      "present_extras": len(present_extras)})

    # ---- 4. Three boot files (explicit) ------------------------------------
    boot_results = []
    for bf in contract["boot_files"]:
        rel = bf["path"]
        res = {"path": rel, "expected": {"bytes": bf["bytes"], "sha256": bf["sha256"]},
               "actual": None, "ok": False}
        if rel in files:
            b, s = hash_rel(rel)
            res["actual"] = {"bytes": b, "sha256": s}
            res["ok"] = (b == bf["bytes"] and s == bf["sha256"])
            if not res["ok"]:
                res["reasons"] = []
                if b != bf["bytes"]:
                    res["reasons"].append(f"bytes expected={bf['bytes']} actual={b}")
                if s != bf["sha256"]:
                    res["reasons"].append(f"sha256 expected={bf['sha256']} actual={s}")
        else:
            res["reasons"] = ["missing"]
        boot_results.append(res)
    boot_ok_count = sum(1 for r in boot_results if r["ok"])
    add("extras.boot_files", boot_ok_count == len(boot_results) and len(boot_results) == 3,
        f"boot files matching pins={boot_ok_count}/{len(boot_results)}",
        None if boot_ok_count == len(boot_results) else boot_results)

    # ---- 5. Movies (85 loose + 85 bundle) ----------------------------------
    movie_mismatches: list[dict] = []
    loose_ok = 0
    bundle_ok = 0
    loose_total = 0
    bundle_total = 0
    for pin in movie_pins:
        idx = pin["index"]
        for section, directory in (("loose", mv["loose_dir"]), ("bundle", mv["bundle_dir"])):
            rel = f"{directory}/{pin['name']}"
            if rel not in files:
                movie_mismatches.append({
                    "index": idx, "section": section, "path": rel, "reasons": ["missing"],
                    "expected": {"bytes": pin["bytes"], "sha256": pin["sha256"],
                                 "dims": [ew, eh]},
                    "actual": None,
                })
                continue
            info = analyze_movie(rel)
            reasons = []
            if info["bytes"] != pin["bytes"]:
                reasons.append(f"bytes expected={pin['bytes']} actual={info['bytes']}")
            if info["sha256"] != pin["sha256"]:
                reasons.append(f"sha256 expected={pin['sha256']} actual={info['sha256']}")
            if info["dims_error"]:
                reasons.append(f"dims_unparseable: {info['dims_error']}")
            elif info["dims"] != [ew, eh]:
                reasons.append(f"dims expected={ew}x{eh} actual={info['dims'][0]}x{info['dims'][1]}")
            if section == "loose":
                loose_total += info["bytes"]
            else:
                bundle_total += info["bytes"]
            if reasons:
                movie_mismatches.append({
                    "index": idx, "section": section, "path": rel, "reasons": reasons,
                    "expected": {"bytes": pin["bytes"], "sha256": pin["sha256"], "dims": [ew, eh]},
                    "actual": {"bytes": info["bytes"], "sha256": info["sha256"],
                               "dims": info["dims"], "dims_error": info["dims_error"]},
                })
            else:
                if section == "loose":
                    loose_ok += 1
                else:
                    bundle_ok += 1

    loose_by_idx = {m["index"] for m in movie_mismatches if m["section"] == "loose"}
    bundle_by_idx = {m["index"] for m in movie_mismatches if m["section"] == "bundle"}
    add("movies.loose_payloads", loose_ok == len(movie_pins) and loose_total == mv["total_bytes"],
        f"loose movies ok={loose_ok}/{len(movie_pins)} bytes={loose_total} expected_bytes={mv['total_bytes']}",
        None if not loose_by_idx else [m for m in movie_mismatches if m["section"] == "loose"])
    add("movies.bundle_payloads", bundle_ok == len(movie_pins) and bundle_total == mv["total_bytes"],
        f"bundle movies ok={bundle_ok}/{len(movie_pins)} bytes={bundle_total} expected_bytes={mv['total_bytes']}",
        None if not bundle_by_idx else [m for m in movie_mismatches if m["section"] == "bundle"])
    all_movies_ok = not movie_mismatches
    add("movies.total_bytes", loose_total == mv["total_bytes"] and bundle_total == mv["total_bytes"] and all_movies_ok,
        f"loose+bundle actual={loose_total + bundle_total} expected={2 * mv['total_bytes']}",
        None if all_movies_ok else {"loose_bytes": loose_total, "bundle_bytes": bundle_total,
                                    "expected_each": mv["total_bytes"]})
    if movie_mismatches:
        diffs["movies.mismatches"] = movie_mismatches

    # ---- 6. Shaders (7 files + regenerated manifest digest) ----------------
    shader_results = []
    shader_entries = []
    shader_validate_errors = []
    for pin in sorted(sh["pins"], key=lambda p: p["name"]):
        rel = pin["path"]
        res = {"name": pin["name"], "path": rel,
               "expected": {"bytes": pin["bytes"], "sha256": pin["sha256"]},
               "actual": None, "ok": False}
        if rel not in files:
            res["reasons"] = ["missing"]
            shader_validate_errors.append(f"{pin['name']}: missing")
            shader_results.append(res)
            continue
        b, s = hash_rel(rel)
        res["actual"] = {"bytes": b, "sha256": s}
        reasons = []
        if b != pin["bytes"]:
            reasons.append(f"bytes expected={pin['bytes']} actual={b}")
        if s != pin["sha256"]:
            reasons.append(f"sha256 expected={pin['sha256']} actual={s}")
        res["reasons"] = reasons
        name = pin["name"]
        if name in validator.REQUIRED_SHADERS:
            expected_type = validator.REQUIRED_SHADERS[name]
        else:
            suffix = next((suf for suf in validator.STAGE_BY_SUFFIX if name.endswith(suf)), None)
            expected_type = validator.STAGE_BY_SUFFIX[suffix] if suffix else None
        if expected_type is None:
            shader_validate_errors.append(f"{name}: no stage type mapping")
        else:
            try:
                entry = validator.validate_shader(files[rel], expected_type,
                                                  sh["manifest_gnm_target_mode"])
                shader_entries.append(entry)
                res["validate_ok"] = True
            except Exception as exc:  # noqa: BLE001
                res["validate_ok"] = False
                shader_validate_errors.append(f"{name}: {exc}")
        res["ok"] = (not reasons) and res.get("validate_ok") is True
        shader_results.append(res)

    shader_files_ok = all(not r["reasons"] for r in shader_results) and len(shader_results) == len(sh["pins"])
    add("shaders.files", shader_files_ok,
        f"shader files matching pins={sum(1 for r in shader_results if not r['reasons'])}/{len(sh['pins'])}",
        None if shader_files_ok else shader_results)
    shader_validate_ok = not shader_validate_errors and len(shader_entries) == len(sh["pins"])
    add("shaders.validate_sb", shader_validate_ok,
        f"validate_sb parsed={len(shader_entries)}/{len(sh['pins'])} errors={len(shader_validate_errors)}",
        None if shader_validate_ok else {"errors": shader_validate_errors})

    shader_manifest_info: dict[str, object] = {
        "expected_contract_sha256": sh["manifest_sha256"],
        "expected_contract_lf_sha256": sh.get("manifest_lf_sha256"),
        "target": sh["manifest_target"],
        "gnm_target_mode": sh["manifest_gnm_target_mode"],
        "entries": len(shader_entries),
    }
    if len(shader_entries) == len(sh["pins"]):
        manifest_obj_sh = {
            "schema": 1,
            "target": sh["manifest_target"],
            "gnm_target_mode": sh["manifest_gnm_target_mode"],
            "shaders": sorted(shader_entries, key=lambda e: e["file"]),
        }
        manifest_text = json.dumps(manifest_obj_sh, indent=2) + "\n"
        lf_bytes = manifest_text.encode("utf-8")
        crlf_bytes = lf_bytes.replace(b"\n", b"\r\n")
        lf_sha = sha256_bytes(lf_bytes)
        crlf_sha = sha256_bytes(crlf_bytes)
        matched_variant = None
        if sh["manifest_sha256"] == crlf_sha:
            matched_variant = "CRLF"
        elif sh["manifest_sha256"] == lf_sha:
            matched_variant = "LF"
        lf_expected = sh.get("manifest_lf_sha256")
        lf_ok = (lf_expected is None) or (lf_sha == lf_expected)
        shader_manifest_ok = matched_variant is not None and lf_ok
        shader_manifest_info.update({
            "lf_sha256": lf_sha, "lf_bytes": len(lf_bytes),
            "crlf_sha256": crlf_sha, "crlf_bytes": len(crlf_bytes),
            "matched_variant": matched_variant, "lf_expected_ok": lf_ok,
        })
        add("shaders.manifest", shader_manifest_ok,
            f"regenerated manifest lf_sha={lf_sha} crlf_sha={crlf_sha} "
            f"expected={sh['manifest_sha256']} matched={matched_variant}",
            None if shader_manifest_ok else shader_manifest_info)
    else:
        shader_manifest_info["error"] = "shader validation incomplete"
        add("shaders.manifest", False,
            "cannot regenerate shader manifest: validation incomplete",
            shader_manifest_info)

    # ---- 7. Core assets: assets/manifest.json + 10 packs -------------------
    am_rel = am["path"]
    am_info = {"path": am_rel, "expected": {"bytes": am["bytes"], "sha256": am["sha256"]}}
    am_sem_mismatches: list[dict] = []
    if am_rel in files:
        b, s = hash_rel(am_rel)
        am_info["actual"] = {"bytes": b, "sha256": s}
        if b != am["bytes"] or s != am["sha256"]:
            am_info["reasons"] = [f"bytes expected={am['bytes']} actual={b}",
                                  f"sha256 expected={am['sha256']} actual={s}"]
        else:
            am_info["reasons"] = []
        try:
            am_obj = json.loads(files[am_rel].read_bytes().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            am_obj = None
            am_sem_mismatches.append({"field": "<parse>", "expected": "JSON object", "actual": str(exc)})
        if am_obj is not None:
            if not isinstance(am_obj, dict):
                am_sem_mismatches.append({"field": "<top>", "expected": "object",
                                          "actual": type(am_obj).__name__})
            else:
                for key in ("schema", "manifest_version", "game_id", "build_id", "asset_root"):
                    if am_obj.get(key) != am[key]:
                        am_sem_mismatches.append({"field": key, "expected": am[key],
                                                  "actual": am_obj.get(key)})
                actual_packs = am_obj.get("packs")
                if not isinstance(actual_packs, list):
                    am_sem_mismatches.append({"field": "packs", "expected": "list",
                                              "actual": type(actual_packs).__name__})
                else:
                    if len(actual_packs) != am.get("packs_count"):
                        am_sem_mismatches.append({"field": "len(packs)", "expected": am.get("packs_count"),
                                                  "actual": len(actual_packs)})
                    by_id = {p.get("id"): p for p in actual_packs if isinstance(p, dict)}
                    for p in pack_list:
                        ap = by_id.get(p["id"])
                        if ap is None:
                            am_sem_mismatches.append({"field": f"packs[{p['id']}]", "expected": "present",
                                                      "actual": "<missing>"})
                            continue
                        expected_path = p["path"]
                        rel_in_manifest = expected_path[len("assets/"):] if expected_path.startswith("assets/") else expected_path
                        for key, expected in (("path", rel_in_manifest), ("bytes", p["bytes"]),
                                              ("sha256", p["sha256"])):
                            if ap.get(key) != expected:
                                am_sem_mismatches.append({"field": f"packs[{p['id']}].{key}",
                                                          "expected": expected, "actual": ap.get(key)})
                    extra_ids = sorted(set(by_id) - {p["id"] for p in pack_list})
                    if extra_ids:
                        am_sem_mismatches.append({"field": "packs.extra_ids", "expected": [],
                                                  "actual": extra_ids})
                entries = am_obj.get("entries")
                if not isinstance(entries, list) or len(entries) != am.get("entries_count"):
                    am_sem_mismatches.append({
                        "field": "len(entries)", "expected": am.get("entries_count"),
                        "actual": len(entries) if isinstance(entries, list) else type(entries).__name__,
                    })
    else:
        am_info["reasons"] = ["missing"]
        am_info["actual"] = None
        am_sem_mismatches.append({"field": am_rel, "expected": "present", "actual": "missing"})
    am_file_ok = not am_info.get("reasons")
    add("assets.manifest_file", am_file_ok,
        f"assets/manifest.json bytes={am_info.get('actual', {}).get('bytes') if am_info.get('actual') else None} "
        f"sha256={am_info.get('actual', {}).get('sha256') if am_info.get('actual') else None} "
        f"expected={am['sha256']}",
        None if am_file_ok else am_info)
    add("assets.manifest_semantics", not am_sem_mismatches,
        f"asset manifest packs/entries semantic mismatches={len(am_sem_mismatches)}",
        None if not am_sem_mismatches else am_sem_mismatches)

    pack_results = []
    packs_actual_total = 0
    packs_ok_count = 0
    for p in pack_list:
        rel = p["path"]
        res = {"id": p["id"], "path": rel, "expected": {"bytes": p["bytes"], "sha256": p["sha256"]},
               "actual": None, "ok": False}
        if rel in files:
            b, s = hash_rel(rel)
            packs_actual_total += b
            res["actual"] = {"bytes": b, "sha256": s}
            res["ok"] = (b == p["bytes"] and s == p["sha256"])
            if not res["ok"]:
                res["reasons"] = [f"bytes expected={p['bytes']} actual={b}",
                                  f"sha256 expected={p['sha256']} actual={s}"]
            else:
                packs_ok_count += 1
        else:
            res["reasons"] = ["missing"]
        pack_results.append(res)
    packs_ok = packs_ok_count == len(pack_list) and packs_actual_total == cf["packs_total_bytes"]
    add("assets.packs", packs_ok,
        f"packs matching pins={packs_ok_count}/{len(pack_list)} bytes={packs_actual_total} "
        f"expected_bytes={cf['packs_total_bytes']}",
        None if packs_ok else pack_results)

    asset_manifest_bytes_actual = am_info.get("actual", {}).get("bytes") if am_info.get("actual") else 0
    assets_actual_total = (asset_manifest_bytes_actual or 0) + packs_actual_total + bundle_total
    assets_total_ok = assets_actual_total == cf["assets_total_bytes"] and packs_ok and bundle_ok == len(movie_pins)
    add("assets.total_bytes", assets_total_ok,
        f"asset core bytes(manifest+packs+bundle videos)={assets_actual_total} "
        f"expected={cf['assets_total_bytes']}",
        None if assets_total_ok else {"manifest_bytes": asset_manifest_bytes_actual,
                                      "packs_bytes": packs_actual_total,
                                      "bundle_video_bytes": bundle_total,
                                      "expected": cf["assets_total_bytes"]})

    # ---- 8. Core app files non-empty ---------------------------------------
    core_results = []
    core_nonempty_ok = True
    for rel in core_required:
        res = {"path": rel, "present": rel in files, "bytes": None, "sha256": None}
        if rel in files:
            b, s = hash_rel(rel)
            res["bytes"] = b
            res["sha256"] = s
            if b <= 0:
                res["reason"] = "empty"
                core_nonempty_ok = False
        else:
            core_nonempty_ok = False
            res["reason"] = "missing"
        core_results.append(res)
    add("core.files_nonempty", core_nonempty_ok,
        f"core required files non-empty={sum(1 for r in core_results if r['bytes'])}/{len(core_results)}",
        None if core_nonempty_ok else core_results)
    diffs["core.files_info"] = core_results

    # ---- Final report ------------------------------------------------------
    elapsed = round(time.monotonic() - started, 3)
    passed_count = sum(1 for chk in checks if chk["ok"])
    passed = passed_count == len(checks)
    report = {
        "schema": SCHEMA,
        "generated_utc": utcnow(),
        "tool": "tools/ps4/p93/agent24/audit_staging_payload_agent24.py",
        "mode": mode,
        "root": str(root),
        "contract": {
            "path": contract.get("_contract_path"),
            "sha256": contract.get("_contract_sha256"),
            "schema": contract.get("schema"),
        },
        "validator": str(validate_sb_path),
        "pass": passed,
        "summary": {
            "checks_total": len(checks),
            "checks_passed": passed_count,
            "checks_failed": len(checks) - passed_count,
            "files_total": len(files),
            "expected_required_files": len(expected_required),
            "generated_allowed_present": generated_present,
            "extras_present": len(present_extras),
            "extras_expected": contract["extras"]["count"],
            "extras_total_bytes": extras_actual_total,
            "extras_expected_bytes": contract["extras"]["total_bytes"],
            "asset_core_present": len(present_asset_core),
            "asset_core_expected": len(asset_core_set),
            "assets_total_bytes": assets_actual_total,
            "assets_expected_bytes": cf["assets_total_bytes"],
            "movies_loose_ok": loose_ok,
            "movies_bundle_ok": bundle_ok,
            "movies_expected": len(movie_pins),
            "movie_bytes_loose": loose_total,
            "movie_bytes_bundle": bundle_total,
            "boot_files_ok": boot_ok_count,
            "manifest_sha256": actual_manifest_sha,
            "manifest_bytes": actual_manifest_bytes,
            "manifest_copies_identical": copies_identical,
            "manifest_classification": classification,
            "shader_manifest_info": shader_manifest_info,
            "assets_manifest_sha256": am_info.get("actual", {}).get("sha256") if am_info.get("actual") else None,
            "packs_ok": packs_ok_count,
            "packs_expected": len(pack_list),
            "elapsed_seconds": elapsed,
        },
        "checks": checks,
        "diffs": diffs,
    }
    return report


def format_report(report: dict) -> str:
    lines = []
    status = "PASS" if report["pass"] else "FAIL"
    s = report["summary"]
    lines.append(f"{status}: {report['mode']} tree {report['root']}")
    lines.append(
        f"checks={s['checks_passed']}/{s['checks_total']} files={s['files_total']} "
        f"extras={s['extras_present']}/{s['extras_expected']} "
        f"movies_loose={s['movies_loose_ok']}/{s['movies_expected']} "
        f"movies_bundle={s['movies_bundle_ok']}/{s['movies_expected']} "
        f"boot={s['boot_files_ok']}/3 manifest_sha={s['manifest_sha256']} "
        f"manifest_bytes={s['manifest_bytes']} manifest_class={s['manifest_classification']}"
    )
    for chk in report["checks"]:
        mark = "PASS" if chk["ok"] else "FAIL"
        lines.append(f"  [{mark}] {chk['id']}: {chk['detail']}")
        if not chk["ok"] and chk["id"] in report["diffs"]:
            diff_text = json.dumps(report["diffs"][chk["id"]], sort_keys=True)
            if len(diff_text) > 4000:
                diff_text = diff_text[:4000] + f"... <truncated {len(diff_text) - 4000} chars; full diff in --out JSON>"
            lines.append(f"      diff: {diff_text}")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Independent fail-closed staging/payload auditor (p93 agent-24)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--staged-root", help="Corrected staging root (423 files: 321 extras + 96 assets + 6 app)")
    group.add_argument("--extract-root", help="Final single-file PKG extracted uroot (321 extras + 96 assets + 4 app + optional keystone)")
    parser.add_argument("--contract", default=str(DEFAULT_CONTRACT), help="Contract JSON (default: bundled contract_default.json)")
    parser.add_argument("--validate-sb", default=str(DEFAULT_VALIDATE_SB), help="Path to scripts/ps4/opengnm/validate_sb.py")
    parser.add_argument("--expect-manifest-sha", default=None,
                        help="Optional: additionally require the staged uniform720 manifest sha256 to equal this value")
    parser.add_argument("--out", default=None, help="Write the full JSON audit report to this path")
    parser.add_argument("--quiet", action="store_true", help="Only print FAIL lines / summary, not PASS lines")
    args = parser.parse_args(argv)

    root = Path(args.staged_root or args.extract_root).resolve()
    mode = "staged" if args.staged_root else "extract"
    contract_path = Path(args.contract).resolve()
    validate_sb_path = Path(args.validate_sb).resolve()
    try:
        contract = load_contract(contract_path)
        if args.expect_manifest_sha and not _is_hex64(args.expect_manifest_sha.lower()):
            raise InputError("--expect-manifest-sha must be a 64-hex sha256")
        report = audit_tree(root, mode, contract, validate_sb_path,
                            expect_manifest_sha=args.expect_manifest_sha)
    except InputError as exc:
        print(f"INPUT_ERROR: {exc}", file=sys.stderr)
        return 2
    except ContractError as exc:
        print(f"CONTRACT_ERROR: {exc}", file=sys.stderr)
        return 2

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")

    if args.quiet:
        print(f"{'PASS' if report['pass'] else 'FAIL'}: {report['mode']} tree {report['root']} "
              f"({report['summary']['checks_passed']}/{report['summary']['checks_total']} checks)")
        for chk in report["checks"]:
            if not chk["ok"]:
                print(f"  [FAIL] {chk['id']}: {chk['detail']}")
    else:
        print(format_report(report))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
