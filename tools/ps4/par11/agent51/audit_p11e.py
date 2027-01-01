#!/usr/bin/env python3
"""Independent P11-E asset-family sample audit (agent-51 helper for par11).

Compares the ORIGINAL game cache (C:/dgps4-cache/original) against the current
canonical port candidate extract (uroot: assets bundle + staged package files)
and reference trees (p95tip, p93, src5ad3) for the P11-E families:
packs/manifest payload integrity, fonts, UI, gameplay/data/config/localization,
audio, movies, textures/models/flipbooks, shaders, staged package layout, and
bundle-lock pins.

Read-only except a fresh carve of the original movie payloads into --carve-dir
(C:/dgps4-cache/analysis/video). Writes evidence JSON to --out. No original
binaries or media are copied into the repo.
"""
import argparse
import hashlib
import importlib.util
import json
import mmap
import os
import re
import struct
import sys
import time
import unicodedata
import zlib
from collections import Counter, defaultdict
from pathlib import Path

SCHEMA = "dgps4.par11.agent51.p11e/1"


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path, bufsize=4 * 1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(bufsize)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def rel_posix(base, path):
    return os.path.relpath(str(path), str(base)).replace("\\", "/")


def deep_diff(a, b, path="", out=None):
    """Recursive JSON diff; a = package, b = tree. Leaf-level entries only."""
    if out is None:
        out = []
    if type(a) != type(b):
        out.append({"path": path, "kind": "type",
                    "pkg": type(a).__name__, "tree": type(b).__name__})
        return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append({"path": path + "/" + str(k), "kind": "added_in_tree",
                            "tree": repr(b[k])[:120]})
            elif k not in b:
                out.append({"path": path + "/" + str(k), "kind": "only_in_package",
                            "pkg": repr(a[k])[:120]})
            else:
                deep_diff(a[k], b[k], path + "/" + str(k), out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append({"path": path, "kind": "len", "pkg": len(a), "tree": len(b)})
        for i in range(min(len(a), len(b))):
            deep_diff(a[i], b[i], "%s[%d]" % (path, i), out)
        for i in range(len(b), len(a)):
            out.append({"path": "%s[%d]" % (path, i), "kind": "extra_in_package",
                        "pkg": repr(a[i])[:120]})
        for i in range(len(a), len(b)):
            out.append({"path": "%s[%d]" % (path, i), "kind": "extra_in_tree",
                        "tree": repr(b[i])[:120]})
    elif a != b:
        out.append({"path": path, "kind": "value",
                    "pkg": repr(a)[:120], "tree": repr(b)[:120]})
    return out


def walk_files(root):
    out = []
    for dp, dn, fn in os.walk(str(root)):
        dn.sort()
        for f in sorted(fn):
            out.append(Path(dp) / f)
    return out


def bundle_entry_raw(uroot, man, entry):
    """Read and decompress one bundle entry payload from uroot/assets/packs."""
    pack = next(p for p in man["packs"] if p["id"] == entry["pack"])
    pp = Path(uroot) / "assets" / pack["path"]
    with open(pp, "rb") as f:
        f.seek(entry["offset"])
        data = f.read(entry["size"])
    if entry["codec"] == "zlib":
        data = zlib.decompress(data)
    elif entry["codec"] != "none":
        raise ValueError("unsupported codec %r" % entry["codec"])
    return data


def grep_lines(path, patterns, max_hits=40, context=0):
    if not os.path.exists(path):
        return {"path": str(path), "exists": False, "lines": []}
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.read().splitlines()
    hits = []
    seen = set()
    for i, line in enumerate(lines):
        if any(p in line for p in patterns):
            lo = max(0, i - context)
            hi = min(len(lines), i + context + 1)
            for j in range(lo, hi):
                if j not in seen:
                    seen.add(j)
                    hits.append({"line": j + 1, "text": lines[j][:220]})
    hits.sort(key=lambda x: x["line"])
    hits = hits[:max_hits]
    return {"path": str(path), "exists": True, "lines": hits}


# ---------------------------------------------------------------------------
# Original cache + source pins
# ---------------------------------------------------------------------------
def section_original(args):
    orig = Path(args.original)
    key_files = [
        "PUKEY_GODDESS_SHOT_TRICK.exe",
        "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.ucas",
        "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/global.utoc",
        "Engine/Config/StagedBuild_PUKEY_GODDESS_SHOT_TRICK.ini",
    ]
    files = walk_files(orig)
    out = {
        "root": str(orig).replace("\\", "/"),
        "file_count": len(files),
        "total_bytes": sum(p.stat().st_size for p in files),
        "key_files": {},
    }
    for rel in key_files:
        p = orig / rel
        if p.exists():
            out["key_files"][rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
        else:
            out["key_files"][rel] = {"missing": True}
    return out


# ---------------------------------------------------------------------------
# Packs + manifest payload hashes (2,596 packed + 85 loose)
# ---------------------------------------------------------------------------
def section_packs(uroot, man):
    uroot = Path(uroot)
    assets = uroot / "assets"
    t0 = time.time()
    packs_out = []
    pack_sha_by_rel = {}
    pack_bytes_sum = 0
    for p in man["packs"]:
        pp = assets / p["path"]
        exists = pp.exists()
        size = pp.stat().st_size if exists else None
        sha = sha256_file(pp) if exists else None
        pack_sha_by_rel["assets/" + p["path"]] = {"bytes": size, "sha256": sha}
        if exists:
            pack_bytes_sum += size
        packs_out.append({
            "id": p["id"], "path": p["path"], "exists": exists,
            "bytes": size, "expected_bytes": p["bytes"],
            "sha256": sha, "expected_sha256": p["sha256"],
            "ok": bool(exists and size == p["bytes"] and sha == p["sha256"]),
        })

    entries = man["entries"]
    by_path = {}
    dup_paths = []
    for e in entries:
        if e["path"] in by_path:
            dup_paths.append(e["path"])
        by_path[e["path"]] = e

    failures = []
    magic_fail = []
    json_data_ok = 0
    json_data_fail = []
    font_magic = Counter()
    glb_magic_ok = 0
    glb_magic_fail = []
    align_mismatch = []
    raw_bytes_sum = 0
    stored_bytes_sum = 0
    packed_verified = 0
    packed_entries = [e for e in entries if e["storage"] == "pack"]
    loose_entries = [e for e in entries if e["storage"] == "loose"]
    by_pack = defaultdict(list)
    for e in packed_entries:
        by_pack[e["pack"]].append(e)

    # Layout sanity per pack: overlap/gaps/alignment/trailing.
    layout = {}
    for p in man["packs"]:
        pid = p["id"]
        es = sorted(by_pack.get(pid, []), key=lambda x: x["offset"])
        if not es:
            layout[pid] = {"entries": 0}
            continue
        overlap = 0
        gaps = 0
        pos = 0
        for e in es:
            if e["offset"] < pos:
                overlap += 1
            elif e["offset"] > pos:
                gaps += e["offset"] - pos
            pos = max(pos, e["offset"] + e["size"])
        trailing = p["bytes"] - pos
        layout[pid] = {
            "entries": len(es), "first_offset": es[0]["offset"],
            "end_offset": pos, "gaps_bytes": gaps, "trailing_bytes": trailing,
            "overlap_count": overlap,
            "min_offset": es[0]["offset"],
        }

    # Verify every packed entry payload.
    for pack in man["packs"]:
        pid = pack["id"]
        pp = assets / pack["path"]
        es = by_pack.get(pid, [])
        if not pp.exists():
            failures.append({"pack": pid, "error": "pack missing"})
            continue
        with open(pp, "rb") as f:
            mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
            try:
                for e in es:
                    raw_bytes_sum += e.get("raw_size", 0)
                    stored_bytes_sum += e["size"]
                    try:
                        payload = mm[e["offset"]:e["offset"] + e["size"]]
                        if len(payload) != e["size"]:
                            failures.append({"path": e["path"], "error": "short read"})
                            continue
                        if e["codec"] == "none":
                            raw = payload
                        elif e["codec"] == "zlib":
                            raw = zlib.decompress(payload)
                        else:
                            failures.append({"path": e["path"], "error": "codec " + str(e["codec"])})
                            continue
                        if len(raw) != e["raw_size"]:
                            failures.append({"path": e["path"], "error": "raw_size %d != %d" % (len(raw), e["raw_size"])})
                            continue
                        sha = hashlib.sha256(raw).hexdigest()
                        if sha != e["sha256"]:
                            failures.append({"path": e["path"], "error": "sha256 mismatch",
                                             "actual": sha, "expected": e["sha256"]})
                            continue
                        al = e.get("align")
                        if al and e["offset"] % al != 0:
                            align_mismatch.append({"path": e["path"], "offset": e["offset"], "align": al})
                        packed_verified += 1
                        t = e["type"]
                        fmt = e.get("format")
                        if t == "font":
                            m = raw[:4]
                            if m == b"\x00\x01\x00\x00":
                                font_magic["truetype_00010000"] += 1
                            elif m == b"OTTO":
                                font_magic["opentype_OTTO"] += 1
                            elif m == b"ttcf":
                                font_magic["ttc_ttcf"] += 1
                            else:
                                font_magic["other_" + m.hex()] += 1
                        elif t == "raw" and fmt == "glb":
                            magic, ver, length = struct.unpack("<4sII", raw[:12])
                            if magic == b"glTF" and ver == 2 and length == len(raw):
                                glb_magic_ok += 1
                            else:
                                glb_magic_fail.append({"path": e["path"], "magic": magic.decode("ascii", "replace"),
                                                       "version": ver, "declared": length, "size": len(raw)})
                        elif t == "data" and fmt == "json":
                            try:
                                json.loads(raw.decode("utf-8"))
                                json_data_ok += 1
                            except Exception as ex:
                                json_data_fail.append({"path": e["path"], "error": str(ex)[:120]})
                    except Exception as ex:
                        failures.append({"path": e["path"], "error": repr(ex)[:160]})
            finally:
                mm.close()

    # Verify loose entries (resolve under assets/<path>) + duplicate copies.
    loose_ok = 0
    loose_fail = []
    loose_out = []
    video_dup_ok = 0
    video_dup_fail = []
    for e in loose_entries:
        rel = e["path"]
        p = assets / rel
        if not p.exists():
            loose_fail.append({"path": rel, "error": "missing assets/" + rel})
            continue
        size = p.stat().st_size
        sha = sha256_file(p)
        if size != e["size"] or sha != e["sha256"]:
            loose_fail.append({"path": rel, "error": "size/sha mismatch", "size": size,
                               "sha256": sha, "expected": e["sha256"]})
            continue
        loose_ok += 1
        loose_out.append({"path": rel, "bytes": size, "sha256": sha})
        # duplicate under movies/ (same filename)
        mp = uroot / "movies" / os.path.basename(rel)
        if mp.exists():
            msz = mp.stat().st_size
            msh = sha256_file(mp)
            if msz == size and msh == sha:
                video_dup_ok += 1
            else:
                video_dup_fail.append({"assets": "assets/" + rel, "movies": "movies/" + os.path.basename(rel),
                                       "sha256": msh})
        else:
            video_dup_fail.append({"assets": "assets/" + rel, "movies": "movies/" + os.path.basename(rel),
                                   "error": "missing duplicate"})

    type_counts = Counter(e["type"] for e in entries)
    format_by_type = {}
    for t in sorted(type_counts):
        format_by_type[t] = dict(Counter(e.get("format") for e in entries if e["type"] == t))
    entries_out = []
    for e in entries:
        entries_out.append({k: e.get(k) for k in (
            "path", "type", "format", "storage", "pack", "offset", "size",
            "raw_size", "codec", "align", "residency", "priority", "sha256", "meta", "deps")
            if k in e})
    return {
        "elapsed_s": round(time.time() - t0, 2),
        "packs": packs_out,
        "all_packs_ok": all(x["ok"] for x in packs_out),
        "pack_count": len(man["packs"]),
        "pack_bytes_sum": pack_bytes_sum,
        "entry_count": len(entries),
        "unique_paths": len(by_path),
        "duplicate_entry_paths": dup_paths,
        "type_counts": dict(type_counts),
        "format_by_type": format_by_type,
        "storage_counts": dict(Counter(e["storage"] for e in entries)),
        "codec_counts": dict(Counter(e["codec"] for e in entries)),
        "entries_by_pack": dict(Counter(e.get("pack") for e in packed_entries)),
        "zlib_by_pack": dict(Counter(e.get("pack") for e in packed_entries if e["codec"] == "zlib")),
        "layout": layout,
        "packed_verified": packed_verified,
        "packed_expected": len(packed_entries),
        "packed_failures": failures[:80],
        "packed_failure_count": len(failures),
        "payload_raw_bytes_sum": raw_bytes_sum,
        "payload_stored_bytes_sum": stored_bytes_sum,
        "loose_verified": loose_ok,
        "loose_expected": len(loose_entries),
        "loose_failures": loose_fail[:40],
        "loose_entries": loose_out,
        "video_duplicate_movies_ok": video_dup_ok,
        "video_duplicate_movies_fail": video_dup_fail[:20],
        "alignment_mismatch_count": len(align_mismatch),
        "alignment_mismatch_sample": align_mismatch[:20],
        "magic_checks": {
            "font_magic": dict(font_magic),
            "glb_magic_ok": glb_magic_ok, "glb_magic_fail": glb_magic_fail[:20],
            "json_data_ok": json_data_ok, "json_data_fail": json_data_fail[:20],
        },
        "entries": entries_out,
        "pack_sha_by_rel": pack_sha_by_rel,
    }


# ---------------------------------------------------------------------------
# Staged tree inventory + p95/p93 comparison of staged dirs
# ---------------------------------------------------------------------------
def section_staged(args, man, pack_sha_by_rel, packs_sec):
    uroot = Path(args.uroot)
    t0 = time.time()
    hashes = {}
    staged_by_sha = defaultdict(list)
    for p in walk_files(uroot):
        rel = rel_posix(uroot, p)
        if rel in pack_sha_by_rel:
            sz = p.stat().st_size
            sh = pack_sha_by_rel[rel]["sha256"]
        else:
            sz = p.stat().st_size
            sh = sha256_file(p)
        hashes[rel] = {"bytes": sz, "sha256": sh}
        staged_by_sha[sh].append(rel)

    # Top-level / second-level grouping.
    group = Counter()
    group_bytes = Counter()
    for rel, info in hashes.items():
        parts = rel.split("/")
        key = "/".join(parts[:2]) if parts[0] in ("analysis", "assets", "sce_module", "sce_sys") else parts[0]
        group[key] += 1
        group_bytes[key] += info["bytes"]

    # Map bundle entries to staged copies by exact sha256.
    entries = man["entries"]
    by_type = defaultdict(lambda: {"total": 0, "with_stage_copy": 0, "without": []})
    staged_matches = {}
    for e in entries:
        t = e["type"]
        by_type[t]["total"] += 1
        copies = staged_by_sha.get(e["sha256"], [])
        if copies:
            by_type[t]["with_stage_copy"] += 1
            staged_matches[e["path"]] = copies
        else:
            if len(by_type[t]["without"]) < 200:
                by_type[t]["without"].append(e["path"])

    expected_stage = {
        "data/localization/strings": "data/localization/localization.json",
        "data/story/scripts": "analysis/gameplay/story_bundle.json",
        "data/ui/font_atlas": "analysis/fonts/font_atlas_manifest.json",
    }
    explicit = {}
    for e in entries:
        path = e["path"]
        if path.startswith("gameplay/"):
            expected_stage[path] = "data/gameplay/" + path[len("gameplay/"):] + ".json"
        elif path.startswith("data/config/"):
            expected_stage[path] = "data/config/" + path[len("data/config/"):] + ".json"
    for bpath, greeting in expected_stage.items():
        e = next((x for x in entries if x["path"] == bpath), None)
        if e is None:
            explicit[bpath] = {"entry": False}
            continue
        sp = uroot / greeting
        ok = sp.exists() and sp.stat().st_size == e["raw_size"] and sha256_file(sp) == e["sha256"]
        explicit[bpath] = {"staged_path": greeting, "exists": sp.exists(), "ok": bool(ok),
                           "bundle_sha256": e["sha256"],
                           "staged_sha256": sha256_file(sp) if sp.exists() else None}

    # Find staged copy for bundle data entries whose canonical mapping isn't fixed.
    for e in entries:
        if e["type"] == "data" and e["path"] not in explicit:
            copies = staged_by_sha.get(e["sha256"], [])
            explicit[e["path"]] = {"staged_path": copies[0] if len(copies) == 1 else copies,
                                   "exists": bool(copies), "ok": bool(copies)}

    # Extra staged files that are not byte-copies of any bundle raw payload.
    all_bundle_shas = {e["sha256"] for e in entries}
    not_bundle_copy = sorted(rel for rel, info in hashes.items() if info["sha256"] not in all_bundle_shas)
    not_bundle_group = Counter()
    not_bundle_bytes = Counter()
    for rel in not_bundle_copy:
        parts = rel.split("/")
        key = "/".join(parts[:2]) if parts[0] in ("analysis", "assets", "movies", "sce_module", "sce_sys") else parts[0]
        not_bundle_group[key] += 1
        not_bundle_bytes[key] += hashes[rel]["bytes"]

    # Compare staged data/, analysis/fonts, analysis/ui, analysis/gameplay, movies with p95/p93.
    def tree_compare(name, root):
        root = Path(root)
        if not root.exists():
            return {"root": str(root), "exists": False}
        res = {}
        for sub in ["data", "analysis/fonts", "analysis/ui", "analysis/gameplay", "movies"]:
            our = {rel[len(sub) + 1:]: (rel, info) for rel, info in hashes.items() if rel.startswith(sub + "/")}
            if sub == "movies":
                # exclude prepared manifest duplicates from mp4 comparison? keep all
                pass
            base = root / sub
            theirs = {}
            for p in walk_files(base):
                rel = rel_posix(base, p)
                theirs[rel] = p
            shared = sorted(set(our) & set(theirs))
            equal = []
            differ = []
            for rel in shared:
                sp = theirs[rel]
                if sp.stat().st_size == our[rel][1]["bytes"] and sha256_file(sp) == our[rel][1]["sha256"]:
                    equal.append(rel)
                else:
                    differ.append({"path": sub + "/" + rel, "pkg_bytes": our[rel][1]["bytes"],
                                   "pkg_sha256": our[rel][1]["sha256"], "tree_bytes": sp.stat().st_size,
                                   "tree_sha256": sha256_file(sp)})
            only_pkg = sorted(set(our) - set(theirs))
            only_tree = sorted(set(theirs) - set(our))
            res[sub] = {
                "pkg_count": len(our), "tree_count": len(theirs),
                "shared": len(shared), "equal": len(equal),
                "differ_count": len(differ), "differ": differ[:60],
                "only_pkg_count": len(only_pkg), "only_pkg_sample": only_pkg[:30],
                "only_tree_count": len(only_tree), "only_tree_sample": only_tree[:40],
            }
        return res

    p95_cmp = tree_compare("p95tip", args.p95)
    p93_cmp = tree_compare("p93", args.p93)
    return {
        "elapsed_s": round(time.time() - t0, 2),
        "file_count": len(hashes),
        "total_bytes": sum(x["bytes"] for x in hashes.values()),
        "group_counts": dict(sorted(group.items())),
        "group_bytes": dict(sorted(group_bytes.items())),
        "staged_hashes": hashes,
        "bundle_entries_by_type_staged": {k: {"total": v["total"], "with_stage_copy": v["with_stage_copy"],
                                               "without_sample": v["without"][:25],
                                               "without_count": v["total"] - v["with_stage_copy"]}
                                          for k, v in by_type.items()},
        "bundle_data_explicit_mapping": explicit,
        "not_bundle_copy_count": len(not_bundle_copy),
        "not_bundle_copy_group_counts": dict(sorted(not_bundle_group.items())),
        "not_bundle_copy_group_bytes": dict(sorted(not_bundle_bytes.items())),
        "not_bundle_copy_samples": not_bundle_copy[:120],
        "p95tip_compare": p95_cmp,
        "p93_compare": p93_cmp,
        "prepared_manifest_paths": sorted(rel for rel in hashes if rel.endswith("prepared_movies_manifest.json")),
    }


# ---------------------------------------------------------------------------
# Movies: fresh original carve + prepared outputs
# ---------------------------------------------------------------------------
def normalize_mp4_committed(r):
    return {
        "faststart": r["faststart"],
        "top_level_boxes": [b["type"] for b in r["top_level_boxes"]],
        "brand": r["brand"],
        "movie_duration_seconds": r.get("movie_duration_seconds"),
        "tracks": r["tracks"],
    }


def section_movies(args, man, packs_sec):
    uroot = Path(args.uroot)
    orig = Path(args.original)
    p95 = Path(args.p95)
    extract_py = Path(args.repo) / "tools" / "video" / "extract_videos.py"
    spec = importlib.util.spec_from_file_location("dg_extract_videos", str(extract_py))
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)

    pak_path = orig / "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    ucas_path = orig / "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"
    ext_manifest_path = p95 / "analysis/video/extracted_manifest.json"
    ext = load_json(ext_manifest_path)
    ext_sha = sha256_file(ext_manifest_path)
    ext_by_path = {v["pak_path"]: v for v in ext["videos"]}
    carve_dir = Path(args.carve_dir)
    t0 = time.time()
    fresh = {}
    fresh_list = []
    fresh_mismatch = []
    probe_subset_mismatch = []
    if not pak_path.exists():
        return {"error": "original pak missing", "pak": str(pak_path)}
    with ev.PakV12Reader(pak_path) as pak:
        video_entries = pak.video_files()
        for dname, fname, loc in video_entries:
            rel = dname + fname
            entry = pak.read_encoded_entry(loc)
            payload = pak.read_payload(entry)
            dest = carve_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(payload)
            if dest.stat().st_size != len(payload):
                fresh_mismatch.append({"pak_path": rel, "error": "write size mismatch"})
            sha = hashlib.sha256(payload).hexdigest()
            mp4 = ev.parse_mp4_boxes(payload)
            rec = {
                "pak_path": rel, "filename": fname, "bytes": len(payload), "sha256": sha,
                "sha1": hashlib.sha1(payload).hexdigest(),
                "mp4": normalize_mp4_committed(mp4),
                "faststart": mp4["faststart"],
                "video_track": next((t for t in mp4["tracks"] if t.get("handler") == "vide"), None),
                "audio_track": next((t for t in mp4["tracks"] if t.get("handler") == "soun"), None),
            }
            fresh[rel] = rec
            fresh_list.append(rec)
            em = ext_by_path.get(rel)
            if em is None:
                fresh_mismatch.append({"pak_path": rel, "error": "not in committed extracted_manifest"})
                continue
            if em["bytes"] != len(payload) or em["sha256"] != sha:
                fresh_mismatch.append({"pak_path": rel, "error": "bytes/sha differs from committed extracted_manifest"})
            if em.get("pak_entry", {}).get("stored_sha1") not in (None, rec["sha1"]):
                fresh_mismatch.append({"pak_path": rel, "error": "stored sha1 differs"})
            if em["mp4"] != rec["mp4"]:
                fresh_mismatch.append({"pak_path": rel, "error": "fresh pure-python mp4 parse differs from committed mp4 block"})
            pr = em.get("probe") or {}
            pv = (pr.get("video") or [None])[0]
            if pv:
                vt = rec["video_track"] or {}
                sub = {
                    "codec": vt.get("codec_name"), "width": vt.get("width"), "height": vt.get("height"),
                    "profile": vt.get("profile"), "level": vt.get("level_idc"),
                    "avg_frame_rate": vt.get("avg_frame_rate"),
                }
                want = {
                    "codec": pv.get("codec"), "width": pv.get("width"), "height": pv.get("height"),
                    "profile": pv.get("profile"), "level": pv.get("level"),
                    "avg_frame_rate": pv.get("avg_frame_rate"),
                }
                if sub != want:
                    probe_subset_mismatch.append({"pak_path": rel, "fresh": sub, "probe": want})
            else:
                probe_subset_mismatch.append({"pak_path": rel, "error": "committed probe missing video"})
    # Fresh summary
    res_c = Counter()
    prof_c = Counter()
    fps_c = Counter()
    audio_n = 0
    for rel, rec in fresh.items():
        vt = rec["video_track"] or {}
        res_c["%dx%d" % (vt.get("width"), vt.get("height"))] += 1
        lv = vt.get("level_idc") or 0
        prof_c["%s@L%d.%d" % (vt.get("profile"), lv // 10, lv % 10)] += 1
        fps_c[str(vt.get("avg_frame_rate"))] += 1
        if rec["audio_track"]:
            audio_n += 1
    src_pak = ext.get("source", {}).get("pak", {})
    src_ucas = ext.get("source", {}).get("ucas")
    ucas_sha = sha256_file(ucas_path) if ucas_path.exists() else None
    source_checks = {
        "pak_bytes": pak_path.stat().st_size, "pak_sha256": sha256_file(pak_path),
        "extracted_manifest_source_pak_sha256": src_pak.get("sha256"),
        "extracted_manifest_source_pak_bytes": src_pak.get("bytes"),
        "ucas_bytes": ucas_path.stat().st_size if ucas_path.exists() else None,
        "ucas_sha256": ucas_sha,
        "extracted_manifest_source_ucas_sha256": (src_ucas or {}).get("sha256"),
        "extracted_manifest_sha256": ext_sha,
        "extracted_manifest_file_count": len(ext["videos"]),
        "fresh_file_count": len(fresh),
        "fresh_total_bytes": sum(r["bytes"] for r in fresh.values()),
        "fresh_resolutions": dict(res_c),
        "fresh_profiles": dict(prof_c),
        "fresh_fps": dict(fps_c),
        "fresh_audio_tracks": audio_n,
        "fresh_video_only": len(fresh) - audio_n,
        "committed_summary_resolutions": ext["summary"]["resolutions"],
        "committed_summary_h264_profile_level": ext["summary"]["h264_profile_level"],
        "committed_summary_video_codecs": ext["summary"]["video_codecs"],
        "committed_summary_frame_rates": ext["summary"]["frame_rates"],
        "committed_summary_audio_tracks": ext["summary"]["audio_tracks"],
        "committed_summary_file_count": ext["summary"]["file_count"],
        "committed_summary_total_bytes": ext["summary"]["total_bytes"],
        "pak_video_entry_count": len(video_entries),
        "pak_total_entries": pak.num_entries,
        "pak_version": pak.version,
        "pak_source_matches": bool(pak_path.stat().st_size == src_pak.get("bytes") and
                                   sha256_file(pak_path) == src_pak.get("sha256")),
        "ucas_source_matches": bool(ucas_sha == (src_ucas or {}).get("sha256")),
        "references_committed": ext.get("references"),
        "fresh_manifest_mismatch_count": len(fresh_mismatch),
        "fresh_manifest_mismatches": fresh_mismatch[:30],
        "probe_subset_mismatch_count": len(probe_subset_mismatch),
        "probe_subset_mismatches": probe_subset_mismatch[:20],
    }

    # Prepared manifest checks.
    pm_path = uroot / "assets/prepared_movies_manifest.json"
    pm = load_json(pm_path)
    pm_sha = sha256_file(pm_path)
    copies = {}
    for p in walk_files(uroot):
        if p.name == "prepared_movies_manifest.json":
            rel = rel_posix(uroot, p)
            copies[rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    p95_pm = p95 / "analysis/video/prepared_movies_manifest.json"
    p93_pm = Path(args.p93) / "analysis/video/prepared_movies_manifest.json"
    tree_pm = {}
    for tag, pp in [("p95tip", p95_pm), ("p93", p93_pm)]:
        tree_pm[tag] = {"exists": pp.exists(), "bytes": pp.stat().st_size if pp.exists() else None,
                        "sha256": sha256_file(pp) if pp.exists() else None}

    pm_videos = pm["videos"]
    pm_index_ok = 0
    pm_mismatch = []
    out_parse_mismatch = []
    dup_fail = []
    fresh_input_ok = 0
    outputs_checked = 0
    output_total_bytes = 0
    for i, v in enumerate(pm_videos):
        if v.get("index") != i:
            pm_mismatch.append({"index": i, "error": "index field mismatch"})
            continue
        src_rel = v["source_relpath"]
        fresh_in = fresh.get(src_rel)
        if fresh_in is None:
            pm_mismatch.append({"index": i, "error": "source not carved: " + src_rel})
            continue
        if fresh_in["bytes"] != v["input"]["bytes"] or fresh_in["sha256"] != v["input"]["sha256"]:
            pm_mismatch.append({"index": i, "error": "input bytes/sha differs from fresh original carve"})
        else:
            fresh_input_ok += 1
        vt = fresh_in["video_track"] or {}
        checks = [
            ("width", vt.get("width"), v["input"].get("width")),
            ("height", vt.get("height"), v["input"].get("height")),
            ("video_codec", vt.get("codec_name"), v["input"].get("video_codec")),
            ("profile", vt.get("profile"), v["input"].get("profile")),
            ("level", vt.get("level_idc"), v["input"].get("level")),
            ("fps", vt.get("avg_frame_rate"), v["input"].get("fps")),
            ("nb_frames", vt.get("sample_count"), v["input"].get("nb_frames")),
        ]
        for fld, got, want in checks:
            if got != want:
                pm_mismatch.append({"index": i, "field": "input." + fld, "fresh": got, "manifest": want})
        at = fresh_in["audio_track"] or {}
        if bool(at) != bool(v["input"].get("has_audio")):
            pm_mismatch.append({"index": i, "field": "input.has_audio", "fresh": bool(at),
                                "manifest": v["input"].get("has_audio")})
        out_rel = v["output_relpath"]
        expected_out = "movies/movie_%02d.mp4" % i
        if out_rel != expected_out or v.get("app0_path") != "/app0/" + expected_out:
            pm_mismatch.append({"index": i, "error": "unexpected output_relpath/app0_path",
                                "output_relpath": out_rel, "app0_path": v.get("app0_path")})
        outp = uroot / out_rel
        if not outp.exists():
            pm_mismatch.append({"index": i, "error": "missing output " + out_rel})
            continue
        out_bytes = outp.read_bytes()
        out_sha = hashlib.sha256(out_bytes).hexdigest()
        output_total_bytes += len(out_bytes)
        outputs_checked += 1
        o = v["output"]
        if len(out_bytes) != o["bytes"] or out_sha != o["sha256"]:
            pm_mismatch.append({"index": i, "error": "output bytes/sha mismatch"})
        # parse output
        omp4 = ev.parse_mp4_boxes(out_bytes)
        ov = next((t for t in omp4["tracks"] if t.get("handler") == "vide"), {})
        if {
            "faststart": omp4["faststart"],
            "width": ov.get("width"), "height": ov.get("height"),
            "codec": ov.get("codec_name"), "profile": ov.get("profile"),
            "level": ov.get("level_idc"), "fps": ov.get("avg_frame_rate"),
            "nb_frames": ov.get("sample_count"),
        } != {
            "faststart": bool(o.get("faststart")), "width": o.get("width"), "height": o.get("height"),
            "codec": o.get("video_codec"), "profile": o.get("profile"),
            "level": o.get("level"), "fps": o.get("fps"), "nb_frames": o.get("nb_frames"),
        }:
            out_parse_mismatch.append({"index": i, "output": o, "fresh_parse": {
                "faststart": omp4["faststart"], "width": ov.get("width"), "height": ov.get("height"),
                "codec": ov.get("codec_name"), "profile": ov.get("profile"),
                "level": ov.get("level_idc"), "fps": ov.get("avg_frame_rate"),
                "nb_frames": ov.get("sample_count")}})
        oat = next((t for t in omp4["tracks"] if t.get("handler") == "soun"), None)
        if bool(oat) != bool(o.get("has_audio")):
            out_parse_mismatch.append({"index": i, "field": "has_audio",
                                       "fresh": bool(oat), "manifest": o.get("has_audio")})
        otb = [b["type"] for b in omp4["top_level_boxes"]]
        if otb != o.get("top_level_boxes"):
            out_parse_mismatch.append({"index": i, "field": "top_level_boxes",
                                       "fresh": otb, "manifest": o.get("top_level_boxes")})
        # duplicate under assets/video
        dp = uroot / "assets" / "video" / os.path.basename(out_rel)
        if dp.exists() and sha256_file(dp) == out_sha and dp.stat().st_size == len(out_bytes):
            pass
        else:
            dup_fail.append({"output": out_rel, "dup": "assets/video/" + os.path.basename(out_rel)})
        # loose manifest entry match
        me = next((e for e in man["entries"] if e["path"] == "video/" + os.path.basename(out_rel)), None)
        if me is None or me["sha256"] != out_sha or me["size"] != len(out_bytes):
            pm_mismatch.append({"index": i, "error": "loose manifest entry mismatch"})
        else:
            pm_index_ok += 1

    # pack digest recipe
    lines = []
    for v in pm_videos:
        lines.append("%d\t%s\t%s\t%s\t%d\n" % (v["index"], v["action"], v["input"]["sha256"],
                                              v["output"]["sha256"], v["output"]["bytes"]))
    digest = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
    summary = pm["summary"]
    summary_checks = {
        "inputs": summary["inputs"] == len(pm_videos) == 85,
        "outputs": summary["outputs"] == outputs_checked == 85,
        "passed": summary["passed"] == 85, "failed": summary["failed"] == 0,
        "input_bytes": summary["input_bytes"] == source_checks["fresh_total_bytes"] == 484012981,
        "output_bytes": summary["output_bytes"] == output_total_bytes == 118386369,
        "input_audio_tracks": summary["input_audio_tracks"] == audio_n == 84,
        "output_resolutions": summary["output_resolutions"] == {"1280x720": 85},
        "output_video_profiles": summary["output_video_profiles"] == {"High@L4.0": 85},
        "pack_digest": summary["pack_digest_sha256"] == digest == "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
        "source_manifest_sha": pm["source_manifest"]["sha256"] == ext_sha == "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b",
        "source_manifest_videos": pm["source_manifest"]["videos"] == 85,
    }
    return {
        "elapsed_s": round(time.time() - t0, 2),
        "carve_dir": str(carve_dir).replace("\\", "/"),
        "source_checks": source_checks,
        "fresh_videos": fresh_list,
        "prepared_manifest": {
            "path": "assets/prepared_movies_manifest.json",
            "bytes": pm_path.stat().st_size, "sha256": pm_sha,
            "policy": pm.get("policy"), "schema": pm.get("schema"),
            "summary": summary,
            "pack_digest_recomputed": digest,
            "summary_checks": summary_checks,
            "copies_in_uroot": copies,
            "copies_in_trees": tree_pm,
            "videos": len(pm_videos),
            "fresh_input_matches": fresh_input_ok,
            "outputs_checked": outputs_checked,
            "output_total_bytes": output_total_bytes,
            "loose_manifest_matches": pm_index_ok,
            "mismatches": pm_mismatch[:50],
            "mismatch_count": len(pm_mismatch),
            "output_parse_mismatch_count": len(out_parse_mismatch),
            "output_parse_mismatches": out_parse_mismatch[:20],
            "duplicate_fail_count": len(dup_fail),
            "duplicate_fail": dup_fail[:20],
        },
    }


# ---------------------------------------------------------------------------
# Audio: original metadata vs manifest/fragment/catalog/cue manifest/config
# ---------------------------------------------------------------------------
def section_audio(args, man, uroot):
    uroot = Path(uroot)
    p95 = Path(args.p95)
    p93 = Path(args.p93)
    audio_entries = [e for e in man["entries"] if e["type"] == "audio"]
    man_by_path = {e["path"]: e for e in audio_entries}
    am = load_json(uroot / "data/gameplay/audio_metadata.json")
    cues = am["data"]["cues"]
    orig = {}
    dup_orig = []
    audio_cat_counts = Counter()
    mapping_unresolved = []
    for c in cues:
        asset = c.get("asset", "")
        audio_cat_counts[c.get("audioCategory")] += 1
        if "/Audio/" not in asset:
            mapping_unresolved.append(asset)
            continue
        rel = asset.split("/Audio/", 1)[1]
        key = "audio/" + rel.lower()
        if key in orig:
            dup_orig.append(key)
        orig[key] = c
    # Normalize the 4 UE subfolder assets: original asset path .../Audio/SE/Footstep/Footstep_X
    # maps to bundle path audio/se/footstep_x (subfolder flattened in the bundle registry).
    normalized_keys = []
    resolved_orig = {}
    for key, c in orig.items():
        if key in man_by_path:
            resolved_orig[key] = c
            continue
        parts = key.split("/")
        alt = "/".join(parts[:2] + [parts[-1]]) if len(parts) >= 4 else key
        if alt in man_by_path and alt not in resolved_orig:
            resolved_orig[alt] = c
            normalized_keys.append({"original_key": key, "bundle_key": alt,
                                    "original_asset": c.get("asset")})
        else:
            resolved_orig[key] = c
    orig = resolved_orig
    cat_map = {"BGM": "bgm", "SE": "se", "ME": "me", "Voice": "voice"}
    matched = 0
    missing_in_manifest = sorted(set(orig) - set(man_by_path))
    extra_in_manifest = sorted(set(man_by_path) - set(orig))
    mm_counts = Counter()
    mm_samples = defaultdict(list)
    for key, c in orig.items():
        e = man_by_path.get(key)
        if e is None:
            continue
        matched += 1
        pr = c["properties"]
        meta = e.get("meta", {})
        # Half-up rounding matches the converter: ms = floor(durationSeconds*1000 + 0.5),
        # pcm bytes = round-half-up(totalSamples float) * channels * 2.
        dur_ms = int(float(pr.get("durationSeconds") or 0) * 1000 + 0.5)
        pcm_bytes = int(float(pr.get("totalSamples") or 0) + 0.5) * int(pr.get("channels") or 0) * 2
        checks = [
            ("sample_rate", meta.get("sample_rate"), pr.get("sampleRate")),
            ("channels", meta.get("channels"), pr.get("channels")),
            ("duration_ms", meta.get("duration_ms"), dur_ms),
            ("loop", bool(meta.get("loop")), bool(pr.get("looping"))),
            ("sample_format", meta.get("sample_format"), "s16le"),
            ("format", e.get("format"), "pcm_s16le"),
            ("raw_size_pcm", e.get("raw_size"), pcm_bytes),
            ("category", key.split("/")[1], cat_map.get(c.get("audioCategory"), str(c.get("audioCategory")).lower())),
        ]
        for fld, got, want in checks:
            if got != want:
                mm_counts[fld] += 1
                if len(mm_samples[fld]) < 12:
                    mm_samples[fld].append({"path": key, "manifest": got, "original": want})

    # Fragment comparison
    frag_path = p95 / "analysis/audio/audio_fragment.json"
    frag = load_json(frag_path)
    frag_sha = sha256_file(frag_path)
    frag_by_path = {e["path"]: e for e in frag["entries"]}
    frag_mm = Counter()
    frag_samples = defaultdict(list)
    frag_fields = ["type", "format", "residency", "priority", "chunk_size", "codec", "sha256", "raw_size", "meta"]
    for key, e in man_by_path.items():
        fe = frag_by_path.get(key)
        if fe is None:
            frag_mm["missing"] += 1
            if len(frag_samples["missing"]) < 12:
                frag_samples["missing"].append(key)
            continue
        for f in frag_fields:
            if e.get(f) != fe.get(f):
                frag_mm[f] += 1
                if len(frag_samples[f]) < 12:
                    frag_samples[f].append({"path": key, "manifest": e.get(f), "fragment": fe.get(f)})
    frag_only = sorted(set(frag_by_path) - set(man_by_path))

    # Catalog comparison: catalog asset_id preserves original cue casing; registry_path is the
    # lowercase bundle path. Compare by registry_path (strip audio/) and check asset_id == path case-insensitively.
    cat_path = uroot / "data/audio/audio_catalog.json"
    cat = load_json(cat_path)
    cat_by_id = {}
    for ce in cat["entries"]:
        rp = ce.get("registry_path") or ""
        cid = rp[len("audio/"):] if rp.startswith("audio/") else rp
        cat_by_id[cid] = ce
    cat_case_variant_ids = sorted(ce["asset_id"] for ce in cat["entries"]
                                  if (ce.get("registry_path") or "").startswith("audio/") and
                                  ce["asset_id"] != ce["registry_path"][len("audio/"):])
    man_by_id = {p[len("audio/"):]: e for p, e in man_by_path.items()}
    cat_mm = Counter()
    cat_samples = defaultdict(list)
    for aid, e in man_by_id.items():
        ce = cat_by_id.get(aid)
        if ce is None:
            cat_mm["missing"] += 1
            if len(cat_samples["missing"]) < 12:
                cat_samples["missing"].append(aid)
            continue
        for fld, got, want in [
            ("asset_id_casefold", (ce.get("asset_id") or "").lower(), aid),
            ("registry_path", ce.get("registry_path"), e["path"]),
            ("category", ce.get("category"), e["path"].split("/")[1]),
            ("residency", ce.get("residency"), e.get("residency")),
            ("format", ce.get("format"), e.get("format")),
            ("codec", ce.get("codec"), e.get("codec")),
            ("raw_size", ce.get("raw_size"), e.get("raw_size")),
            ("sha256", ce.get("sha256"), e.get("sha256")),
            ("priority", ce.get("priority"), e.get("priority")),
            ("loop", bool(ce.get("loop")), bool(e.get("meta", {}).get("loop"))),
            ("meta", ce.get("meta"), e.get("meta")),
        ]:
            if got != want:
                cat_mm[fld] += 1
                if len(cat_samples[fld]) < 12:
                    cat_samples[fld].append({"asset_id": aid, "catalog": got, "manifest": want})
    cat_meta_loop_mm = sum(1 for e in cat["entries"] if bool(e.get("loop")) != bool(e.get("meta", {}).get("loop")))
    cat_loop_true = sum(1 for e in cat["entries"] if e.get("loop"))
    cat_sources = cat.get("sources", {})
    cue_manifest_path = uroot / "data/audio/audio_cue_manifest.json"
    cue_manifest = load_json(cue_manifest_path)
    cue_manifest_sha = sha256_file(cue_manifest_path)
    cat_source_checks = {
        "audio_fragment_path": (cat_sources.get("audio_fragment") or {}).get("path"),
        "audio_fragment_declared_sha256": (cat_sources.get("audio_fragment") or {}).get("sha256"),
        "audio_fragment_actual_p95_sha256": frag_sha,
        "audio_fragment_match": (cat_sources.get("audio_fragment") or {}).get("sha256") == frag_sha,
        "audio_fragment_declared_entries": (cat_sources.get("audio_fragment") or {}).get("entries"),
        "cue_manifest_declared_sha256": (cat_sources.get("cue_manifest") or {}).get("sha256"),
        "cue_manifest_actual_sha256": cue_manifest_sha,
        "cue_manifest_match": (cat_sources.get("cue_manifest") or {}).get("sha256") == cue_manifest_sha,
        "cue_manifest_declared_assets": (cat_sources.get("cue_manifest") or {}).get("assets"),
    }

    # Cue manifest flags vs manifest loop. cue_manifest asset keys preserve original cue casing
    # (e.g. se/ExpGauge_Loop, se/BATTLE_TRICK_PUKEYKISS_000); bundle paths are lowercase.
    # Normalize keys by lowercasing and stripping any audio/ prefix.
    cma = cue_manifest.get("assets", {})
    cma_norm = {}
    for k, v in cma.items():
        nk = k.lower()
        if nk.startswith("audio/"):
            nk = nk[len("audio/"):]
        cma_norm[nk] = v
    cma_case_variants = sorted(k for k in cma if k != k.lower())
    cma_missing_keys = sorted(set(man_by_id) - set(cma_norm))
    cma_extra_keys = sorted(set(cma_norm) - set(man_by_id))
    cma_loop_flags = sorted(k for k, v in cma_norm.items() if "loop" in (v.get("flags") or []))
    cma_loop_case_variants = sorted(k for k, v in cma.items()
                                    if "loop" in (v.get("flags") or []) and k != k.lower())
    cma_nonloop_flags = sorted(k for k, v in cma_norm.items() if any(f != "loop" for f in (v.get("flags") or [])))
    manifest_loops = sorted(k for k, e in man_by_id.items() if e.get("meta", {}).get("loop"))
    loop_missing_flags = sorted(set(manifest_loops) - set(cma_loop_flags))
    loop_extra_flags = sorted(set(cma_loop_flags) - set(manifest_loops))
    cue_refs = {}
    cues_obj = cue_manifest.get("cues", {})
    cues_lower = {k: json.dumps(v).lower() for k, v in cues_obj.items()}
    for aid in loop_missing_flags + loop_extra_flags:
        cue_refs[aid] = sorted(k for k, blob in cues_lower.items() if aid.lower() in blob)
    cue_src_counts = Counter(v.get("src") for v in cues_obj.values())
    cue_cat_counts = Counter(v.get("cat") for v in cues_obj.values())

    # Config audio_cues.json flags vs manifest loop (same original-case keys; normalize to lowercase).
    cfg_path = uroot / "data/config/audio_cues.json"
    cfg = load_json(cfg_path)
    cfg_raw = cfg.get("assets", {})
    cfg_assets = {}
    for k, v in cfg_raw.items():
        nk = k.lower()
        if nk.startswith("audio/"):
            nk = nk[len("audio/"):]
        cfg_assets[nk] = v
    cfg_case_variants = sorted(k for k in cfg_raw if k != k.lower())
    cfg_loop_flags = sorted(k for k, v in cfg_assets.items() if "loop" in (v.get("flags") or []))
    cfg_loop_missing = sorted(set(manifest_loops) - set(cfg_loop_flags))
    cfg_loop_extra = sorted(set(cfg_loop_flags) - set(manifest_loops))
    cfg_keys = sorted(set(cfg_assets) - set(man_by_id)) + ["extra:" + k for k in sorted(set(man_by_id) - set(cfg_assets))]

    # Independent mutation proof: flip exactly the 4 missing loop flags in the fragment text
    # (indent=2 serialization round-trips the committed fragment byte-for-byte) and compare
    # the resulting bytes/hash to lock x02's declaration.
    mutation = {"performed": False}
    try:
        raw_txt = frag_path.read_bytes()
        parsed = json.loads(raw_txt)
        roundtrip = (json.dumps(parsed, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        mutated = 0
        for e in parsed["entries"]:
            aid = e["path"][len("audio/"):]
            if aid in set(loop_missing_flags):
                if e.get("meta", {}).get("loop") is False:
                    e["meta"]["loop"] = True
                    mutated += 1
        mut_bytes = (json.dumps(parsed, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        mut_sha = sha256_bytes(mut_bytes)
        lock_x02 = next((f for f in load_json(p95 / "analysis/bundle_v2/bundle_lock.json").get("fragments", [])
                         if f.get("id") == "x02"), {})
        mutation = {
            "performed": True, "roundtrip_exact": roundtrip == raw_txt,
            "mutated_entries": mutated,
            "mutated_bytes": len(mut_bytes), "mutated_sha256": mut_sha,
            "lock_x02_bytes": lock_x02.get("bytes"), "lock_x02_sha256": lock_x02.get("sha256"),
            "matches_lock_x02": bool(len(mut_bytes) == lock_x02.get("bytes") and mut_sha == lock_x02.get("sha256")),
        }
    except Exception as ex:
        mutation = {"performed": False, "error": repr(ex)[:200]}

    # Loop flags in trees
    trees_audio = {}
    for tag, root in [("p95tip", p95), ("p93", p93)]:
        root = Path(root)
        rec = {}
        for rel in ["data/audio/audio_catalog.json", "data/audio/audio_cue_manifest.json",
                    "data/config/audio_cues.json", "analysis/audio/audio_fragment.json"]:
            pp = root / rel
            if not pp.exists():
                rec[rel] = {"exists": False}
                continue
            j = load_json(pp)
            r = {"exists": True, "bytes": pp.stat().st_size, "sha256": sha256_file(pp)}
            if rel.endswith("audio_catalog.json"):
                r["loop_true"] = sum(1 for e in j["entries"] if e.get("loop"))
            elif rel.endswith("audio_cue_manifest.json"):
                r["loop_flags"] = sum(1 for v in j["assets"].values() if "loop" in (v.get("flags") or []))
            elif rel.endswith("audio_cues.json"):
                r["loop_flags"] = sum(1 for v in j["assets"].values() if "loop" in (v.get("flags") or []))
            else:
                r["loop_true"] = sum(1 for e in j["entries"] if e.get("meta", {}).get("loop"))
            rec[rel] = r
        trees_audio[tag] = rec

    # Runtime source evidence (candidate tree p95tip)
    runtime = {
        "runtime_engine_cpp": grep_lines(str(p95 / "src/ps4_app/runtime_engine.cpp"),
                                         ["audio_cue_manifest", "cue_manifest.loadFromFile", "enable_audio"]),
        "cue_manifest_cpp": grep_lines(str(p95 / "src/audio/src/cue_manifest.cpp"),
                                       ["defaultLoop", '"loop"', "flags"], max_hits=30),
        "cue_controller_cpp": grep_lines(str(p95 / "src/audio/src/cue_controller.cpp"),
                                         ["defaultLoop", "LoopMode::Auto", "resolveLoop"], max_hits=30),
        "audio_catalog_cpp": grep_lines(str(p95 / "src/audio/src/audio_catalog.cpp"),
                                        ["defaultLoop", "e->loop"], max_hits=20),
        "audio_cmake": grep_lines(str(p95 / "src/audio/CMakeLists.txt"),
                                  ["DG_AUDIO_CATALOG_PATH", "DG_AUDIO_CUE_MANIFEST_PATH"], max_hits=20),
        "bundle_v2_plan_audio_loop_patches": {},
        "pipeline_loop_lines": {},
    }
    bvp = p95 / "tools/assets/bundle_v2_plan.py"
    if bvp.exists():
        lines = bvp.read_text(encoding="utf-8", errors="ignore").splitlines()
        idx = next((i for i, l in enumerate(lines) if "AUDIO_LOOP_PATCHES" in l), None)
        if idx is not None:
            block = [{"line": j + 1, "text": lines[j][:220]}
                     for j in range(max(0, idx - 2), min(len(lines), idx + 28))]
            runtime["bundle_v2_plan_audio_loop_patches"] = {
                "path": str(bvp), "exists": True, "lines": block}
        else:
            runtime["bundle_v2_plan_audio_loop_patches"] = {"path": str(bvp), "exists": True, "lines": []}
    for rel in ["tools/audio/build_cue_manifest.py", "tools/assets/convert_audio.py",
                "tools/assets/compile_config_data.py"]:
        runtime["pipeline_loop_lines"][rel] = grep_lines(str(p95 / rel),
                                                         ["loop", "looping", "flags"], max_hits=22)
    runtime_files = {}
    for rel in ["src/ps4_app/runtime_engine.cpp", "src/audio/src/cue_manifest.cpp",
                "src/audio/src/cue_controller.cpp", "src/audio/src/audio_catalog.cpp",
                "src/audio/CMakeLists.txt", "tools/assets/bundle_v2_plan.py",
                "tools/audio/build_cue_manifest.py", "tools/assets/convert_audio.py",
                "tools/assets/compile_config_data.py"]:
        pp = p95 / rel
        runtime_files[rel] = {"exists": pp.exists(),
                              "sha256": sha256_file(pp) if pp.exists() else None,
                              "bytes": pp.stat().st_size if pp.exists() else None}

    return {
        "audio_metadata": {
            "cues": len(cues),
            "asset_categories": dict(audio_cat_counts),
            "mapped_keys": len(orig),
            "duplicate_keys": dup_orig,
            "mapping_unresolved": mapping_unresolved[:20],
            "normalized_keys": normalized_keys,
            "normalized_key_count": len(normalized_keys),
            "matching_rule": "asset split '/Audio/' -> lowercase 'audio/<rel>'; 4 footstep assets in SE/Footstep/ subfolder normalize to audio/se/footstep_*; ms half-up; pcm bytes = round_half_up(totalSamples)*channels*2",
            "manifest_audio_entries": len(audio_entries),
            "matched_to_manifest": matched,
            "missing_in_manifest": missing_in_manifest[:20],
            "extra_in_manifest": extra_in_manifest[:20],
            "mismatch_counts": dict(mm_counts),
            "mismatch_samples": {k: v for k, v in mm_samples.items()},
            "original_looping_true": sum(1 for c in cues if c["properties"].get("looping")),
            "original_looping_false": sum(1 for c in cues if not c["properties"].get("looping")),
            "manifest_loop_true": sum(1 for e in audio_entries if e.get("meta", {}).get("loop")),
        },
        "fragment": {
            "path": str(frag_path), "bytes": frag_path.stat().st_size, "sha256": frag_sha,
            "entries": len(frag["entries"]),
            "loop_true": sum(1 for e in frag["entries"] if e.get("meta", {}).get("loop")),
            "mismatch_counts": dict(frag_mm),
            "mismatch_samples": {k: v for k, v in frag_samples.items()},
            "extra_paths": frag_only[:20],
        },
        "catalog": {
            "bytes": cat_path.stat().st_size, "sha256": sha256_file(cat_path),
            "entries": len(cat["entries"]), "loop_true": cat_loop_true,
            "loop_vs_meta_loop_mismatch_count": cat_meta_loop_mm,
            "keyed_by": "registry_path minus 'audio/' prefix (lowercase bundle path)",
            "case_variant_asset_ids": len(cat_case_variant_ids),
            "case_variant_asset_ids_sample": cat_case_variant_ids[:10],
            "mismatch_counts": dict(cat_mm),
            "mismatch_samples": {k: v for k, v in cat_samples.items()},
            "sources": cat_sources,
            "source_checks": cat_source_checks,
        },
        "cue_manifest": {
            "bytes": cue_manifest_path.stat().st_size, "sha256": cue_manifest_sha,
            "assets": len(cma), "raw_key_count": len(cma),
            "key_normalization": "asset keys lowercased; cue_manifest preserves original cue casing (e.g. se/ExpGauge_Loop); bundle audio paths are lowercase",
            "case_variant_keys_count": len(cma_case_variants),
            "case_variant_keys_sample": cma_case_variants[:10],
            "loop_flag_case_variants": cma_loop_case_variants,
            "missing_keys": cma_missing_keys[:20],
            "extra_keys": cma_extra_keys[:20],
            "loop_flags": len(cma_loop_flags),
            "nonloop_flag_assets": cma_nonloop_flags[:20],
            "manifest_loop_true": len(manifest_loops),
            "missing_loop_flags": loop_missing_flags,
            "extra_loop_flags": loop_extra_flags,
            "loop_missing_cue_refs": cue_refs,
            "cues_total": len(cues_obj),
            "cues_by_src": dict(cue_src_counts),
            "cues_by_cat": dict(cue_cat_counts),
            "summary": {k: cue_manifest.get("summary", {}).get(k) for k in (
                "waves", "playable_assets", "b12_assets", "total_cues", "sc_cues", "cs_cues")},
        },
        "config_audio_cues": {
            "path": "data/config/audio_cues.json",
            "bytes": cfg_path.stat().st_size, "sha256": sha256_file(cfg_path),
            "assets": len(cfg_assets), "raw_key_count": len(cfg_raw),
            "case_variant_keys_count": len(cfg_case_variants),
            "case_variant_keys_sample": cfg_case_variants[:10],
            "key_normalization": "asset keys lowercased (original cue casing preserved)",
            "keys_normalized_equal": set(cfg_assets) == set(man_by_id),
            "loop_flags": len(cfg_loop_flags),
            "loop_missing": cfg_loop_missing, "loop_extra": cfg_loop_extra,
            "key_set_diffs": cfg_keys[:20],
            "missing_loop_cue_refs": cue_refs,
            "generator": cfg.get("generator"),
        },
        "fragment_loop_mutation": mutation,
        "trees_audio": trees_audio,
        "runtime_evidence": runtime,
        "runtime_files": runtime_files,
    }


# ---------------------------------------------------------------------------
# Fonts: fragment, inventory, manifest, atlas pages, atlas manifest/coverage
# ---------------------------------------------------------------------------
def section_fonts(args, man, uroot, staged_sec):
    uroot = Path(uroot)
    p95 = Path(args.p95)
    font_entries = {e["path"]: e for e in man["entries"] if e["type"] == "font"}
    frag_path = p95 / "analysis/fonts/font_fragment.json"
    frag = load_json(frag_path)
    frag_by_path = {e["path"]: e for e in frag["entries"]}
    fields = ["type", "format", "raw_size", "sha256", "residency", "priority", "meta"]
    frag_mm = []
    for path, e in font_entries.items():
        fe = frag_by_path.get(path)
        if fe is None:
            frag_mm.append({"path": path, "error": "missing in fragment"})
            continue
        for f in fields:
            if e.get(f) != fe.get(f):
                frag_mm.append({"path": path, "field": f, "manifest": e.get(f), "fragment": fe.get(f)})
    frag_extra = sorted(set(frag_by_path) - set(font_entries))

    inv = load_json(uroot / "analysis/fonts/font_inventory.json")
    inv_summary = inv.get("summary", {})
    inv_fonts = inv.get("fonts", [])
    inv_by_file = {}
    for f in inv_fonts:
        inv_by_file[f.get("font_file_path")] = f
    inv_by_name = defaultdict(list)
    for f in inv_fonts:
        inv_by_name[f.get("file_name")].append(f)
    inv_match = 0
    inv_mismatch = []
    used_inv = set()
    for path, fe in frag_by_path.items():
        src = fe.get("source")
        f = inv_by_file.get(src)
        if f is None:
            inv_mismatch.append({"path": path, "source": src, "error": "source not matched by font_file_path"})
            continue
        used_inv.add(f.get("id"))
        inv_match += 1
        got_sha = fe.get("sha256")
        want_sha = (f.get("sha256") or {}).get("font_data")
        if fe.get("raw_size") != f.get("font_bytes") or got_sha != want_sha:
            inv_mismatch.append({"path": path, "frag_raw_size": fe.get("raw_size"),
                                 "inv_font_bytes": f.get("font_bytes"),
                                 "frag_sha": got_sha, "inv_font_data_sha": want_sha})
    excluded = [{"file_name": f.get("file_name"), "type": f.get("type"),
                 "source": f.get("source"), "font_bytes": f.get("font_bytes"),
                 "sha256": (f.get("sha256") or {}).get("font_data")}
                for f in inv_fonts if f.get("id") not in used_inv]

    # Atlas manifest (staged copy = bundle data/ui/font_atlas raw payload)
    atlas_manifest_path = uroot / "analysis/fonts/font_atlas_manifest.json"
    atlas_manifest = load_json(atlas_manifest_path)
    atlas_manifest_sha = sha256_file(atlas_manifest_path)
    bundle_atlas_entry = next(e for e in man["entries"] if e["path"] == "data/ui/font_atlas")
    pages = atlas_manifest.get("pages", [])
    pages_by_path = {p["path"]: p for p in pages}
    atlas_frag_path = p95 / "analysis/fonts/font_atlas_fragment.json"
    atlas_frag = load_json(atlas_frag_path)
    af_by_path = {e["path"]: e for e in atlas_frag["entries"]}
    page_checks = []
    pages_ok = 0
    page_bytes_sum = 0
    for pg in pages:
        rel = "analysis/fonts/atlas/" + pg["file"]
        pp = uroot / rel
        exists = pp.exists()
        sz = pp.stat().st_size if exists else None
        sh = sha256_file(pp) if exists else None
        fe = af_by_path.get(pg["path"])
        ok = bool(exists and sz == pg["bytes"] == 1048576 and sh == pg["sha256"] and
                  fe is not None and fe.get("sha256") == pg["sha256"] and
                  fe.get("raw_size") == pg["bytes"] and fe.get("format") == pg["pixel_format"])
        if ok:
            pages_ok += 1
            page_bytes_sum += sz
        else:
            page_checks.append({"path": pg["path"], "file": rel, "ok": ok, "exists": exists,
                                "size": sz, "sha256": sh, "manifest_sha": pg.get("sha256")})
    page_files = sorted(os.listdir(uroot / "analysis/fonts/atlas"))
    expected_page_files = sorted(pg["file"] for pg in pages)
    atlas_frag_data = [e for e in atlas_frag["entries"] if e.get("type") != "texture"]
    atlas_frag_tex = [e for e in atlas_frag["entries"] if e.get("type") == "texture"]

    faces = atlas_manifest.get("faces", {})
    glyphs = 0
    kern = 0
    size_records = 0
    cps = set()
    for fname, f in faces.items():
        kern += len(f.get("kerning", []) or [])
        for sname, s in (f.get("sizes") or {}).items():
            size_records += 1
            for g in s.get("glyphs", []):
                glyphs += 1
                if isinstance(g, (list, tuple)) and g:
                    cps.add(g[0])
                elif isinstance(g, dict) and "codepoint" in g:
                    cps.add(g["codepoint"])
    computed_summary = {
        "faces_selected": len(faces) + len(atlas_manifest.get("unbaked_faces", {})),
        "faces_baked": len(faces), "faces_unbaked": len(atlas_manifest.get("unbaked_faces", {})),
        "size_records": size_records, "glyph_records": glyphs, "kerning_pairs": kern,
        "pages": len(pages), "total_page_bytes": sum(p.get("bytes", 0) for p in pages),
        "distinct_codepoints": len(cps),
    }
    declared_summary = atlas_manifest.get("summary", {})
    summary_match = all(declared_summary.get(k) == v for k, v in computed_summary.items()
                        if k in declared_summary)
    cov_path = uroot / "analysis/fonts/font_atlas_coverage.json"
    cov = load_json(cov_path)
    cov_summary = cov.get("summary", cov)
    coverage_checks = {k: cov_summary.get(k) for k in (
        "all_ok", "faces_selected", "faces_baked", "faces_unbaked", "pages", "page_bytes",
        "glyph_records", "kerning_pairs", "size_records", "required_resolutions", "resolved",
        "languages", "baked_glyph_misses", "single_baked_misses", "unexplained_misses",
        "page_size", "pixel_format", "padding", "atlas_mib", "manifest_bytes", "fragment_bytes")}

    fm_path = uroot / "data/ui/font_manifest.json"
    fm = load_json(fm_path)
    fm_faces = fm.get("faces", {})
    fm_face_paths = sorted(v.get("asset_path") for v in fm_faces.values())
    frag_paths_sorted = sorted(font_entries)
    atlas_face_names = sorted(faces)
    atlas_unbaked_names = sorted(atlas_manifest.get("unbaked_faces", {}))
    fm_keys_sorted = sorted(fm_faces)
    fm_validation = fm.get("validation", {})
    excluded_summary = fm.get("excluded", {})

    return {
        "manifest_fonts": len(font_entries),
        "fragment": {"path": str(frag_path), "bytes": frag_path.stat().st_size,
                     "sha256": sha256_file(frag_path), "entries": len(frag["entries"]),
                     "mismatches": frag_mm[:30], "mismatch_count": len(frag_mm),
                     "extra_paths": frag_extra[:20]},
        "inventory": {
            "path": "analysis/fonts/font_inventory.json",
            "bytes": (uroot / "analysis/fonts/font_inventory.json").stat().st_size,
            "sha256": sha256_file(uroot / "analysis/fonts/font_inventory.json"),
            "summary": inv_summary,
            "matched_fragment_sources": inv_match,
            "mismatches": inv_mismatch[:20], "mismatch_count": len(inv_mismatch),
            "excluded_count": len(excluded),
            "excluded": excluded,
        },
        "font_manifest": {
            "sha256": sha256_file(fm_path), "bytes": fm_path.stat().st_size,
            "schema": fm.get("schema"), "faces": len(fm_faces),
            "face_asset_paths_match_fragment": fm_face_paths == frag_paths_sorted,
            "face_ids_sorted": fm_keys_sorted,
            "atlas_face_names_sorted": atlas_face_names,
            "atlas_unbaked_names": atlas_unbaked_names,
            "faces_ids_equal_atlas_baked_plus_unbaked": sorted(fm_keys_sorted) == sorted(atlas_face_names + atlas_unbaked_names),
            "wrappers": len(fm.get("wrappers", {})),
            "languages": len(fm.get("languages", [])),
            "validation": fm_validation,
            "excluded_summary": excluded_summary,
            "subsetting": fm.get("subsetting"),
        },
        "atlas_manifest": {
            "path": "analysis/fonts/font_atlas_manifest.json",
            "bytes": atlas_manifest_path.stat().st_size, "sha256": atlas_manifest_sha,
            "bundle_entry_sha256": bundle_atlas_entry["sha256"],
            "bundle_entry_raw_size": bundle_atlas_entry["raw_size"],
            "bundle_entry_matches": (atlas_manifest_sha == bundle_atlas_entry["sha256"] and
                                     atlas_manifest_path.stat().st_size == bundle_atlas_entry["raw_size"]),
            "schema": atlas_manifest.get("schema"),
            "pages": len(pages), "page_bytes": sum(p.get("bytes", 0) for p in pages),
            "pages_ok": pages_ok, "page_bytes_verified": page_bytes_sum,
            "page_mismatches": page_checks[:20],
            "page_files_count": len(page_files),
            "page_files_match_manifest": page_files == expected_page_files,
            "computed_summary": computed_summary,
            "declared_summary": declared_summary,
            "summary_match": summary_match,
            "unbaked_faces": atlas_manifest.get("unbaked_faces"),
            "faces": {k: {"sizes": len(v.get("sizes") or {}), "kerning": len(v.get("kerning", []) or []),
                          "glyphs": sum(len(s.get("glyphs", [])) for s in (v.get("sizes") or {}).values())}
                      for k, v in faces.items()},
        },
        "atlas_fragment": {
            "path": str(atlas_frag_path), "bytes": atlas_frag_path.stat().st_size,
            "sha256": sha256_file(atlas_frag_path), "entries": len(atlas_frag["entries"]),
            "texture_entries": len(atlas_frag_tex), "non_texture_entries": atlas_frag_data,
            "texture_paths_match_pages": sorted(e["path"] for e in atlas_frag_tex) == sorted(pages_by_path),
        },
        "coverage": {
            "path": "analysis/fonts/font_atlas_coverage.json",
            "sha256": sha256_file(cov_path), "bytes": cov_path.stat().st_size,
            "checks": coverage_checks,
        },
        "staged_data_ui": {rel: staged_sec["staged_hashes"].get(rel)
                           for rel in ["data/ui/font_manifest.json", "data/ui/font_cmap_ranges.json"]},
    }


# ---------------------------------------------------------------------------
# UI: staged layouts/widgets, runtime bundle, references
# ---------------------------------------------------------------------------
def section_ui(args, man, uroot, staged_sec):
    uroot = Path(uroot)
    p95 = Path(args.p95)
    layout_root = uroot / "analysis/ui/layouts"
    index = load_json(layout_root / "index.json")
    screens = load_json(layout_root / "screens.json")
    pkg_entries = index.get("packages", [])
    pkg_files = sorted(str(p) for p in walk_files(layout_root / "widgets"))
    actual_widget_rels = sorted(rel_posix(layout_root, p) for p in pkg_files)
    mapped_outputs = []
    missing_widgets = []
    invalid_widgets = []
    for pe in pkg_entries:
        wo = pe.get("widget_output")
        mapped_outputs.append(wo)
        wp = layout_root / wo
        if not wp.exists():
            missing_widgets.append(wo)
            continue
        try:
            load_json(wp)
        except Exception as ex:
            invalid_widgets.append({"file": wo, "error": str(ex)[:100]})
    extra_widget_files = sorted(set(actual_widget_rels) - set(mapped_outputs))
    missing_widget_files = sorted(set(mapped_outputs) - set(actual_widget_rels))

    # Bundle payload
    entry = next(e for e in man["entries"] if e["path"] == "data/ui/layouts")
    raw = bundle_entry_raw(uroot, man, entry)
    b_sha = sha256_bytes(raw)
    bundle = json.loads(raw.decode("utf-8"))
    p95_bundle = p95 / "analysis/ui/runtime/ui_layouts_bundle.json"
    p95_bundle_sha = sha256_file(p95_bundle) if p95_bundle.exists() else None
    pkg_names = sorted(pe.get("asset_name") for pe in pkg_entries)
    bundle_pkg_names = sorted(bundle.get("packages", {}).keys())
    bundle_screen_ids = [s.get("id") for s in bundle.get("screens", [])]
    screen_order = index.get("screen_order")
    ref_summary = bundle.get("reference_integrity", {}).get("summary", {})
    b_summary = bundle.get("summary", {})
    b_loc = bundle.get("localization", {})

    # Resolve bundle asset references against manifest / staged trees.
    man_texture_paths = {e["path"] for e in man["entries"] if e["type"] == "texture"}
    man_audio_paths = {e["path"] for e in man["entries"] if e["type"] == "audio"}
    man_video_paths = {e["path"] for e in man["entries"] if e["type"] == "video"}
    man_font_paths = {e["path"] for e in man["entries"] if e["type"] == "font"}

    def resolve_refs(coll, allowed, normalize=lambda x: x):
        resolved = 0
        unresolved = []
        for k, v in coll.items():
            rp = v.get("runtime_path") if isinstance(v, dict) and v.get("runtime_path") else k
            cand = normalize(rp)
            if cand in allowed:
                resolved += 1
            else:
                unresolved.append({"key": k, "runtime_path": rp})
        return {"total": len(coll), "resolved": resolved, "unresolved_count": len(unresolved),
                "unresolved_sample": unresolved[:15]}

    assets = bundle.get("assets", {})
    ui_refs = {
        "textures": resolve_refs(assets.get("textures", {}), man_texture_paths),
        "sounds": resolve_refs(assets.get("sounds", {}), man_audio_paths),
        "videos": resolve_refs(assets.get("videos", {}), man_video_paths),
        "fonts": resolve_refs(assets.get("fonts", {}), man_font_paths,
                              lambda x: x.replace("fonts/faces/", "fonts/")),
    }
    # external datasets: build-time analysis inputs referenced by dataset_path/dataset_sha256.
    ext_ds = []
    p93 = Path(args.p93)
    repo_root = Path(args.repo)
    for k, v in (assets.get("external_datasets") or {}).items():
        dp = v.get("dataset_path")
        want = v.get("dataset_sha256")
        rec = {"key": k, "dataset_path": dp, "dataset_sha256": want}
        for tag, root in (("p95", p95), ("p93", p93), ("repo", repo_root), ("staged", uroot)):
            pp = root / dp if isinstance(dp, str) else None
            rec[tag + "_exists"] = bool(pp and pp.exists())
            rec[tag + "_sha_match"] = bool(pp and pp.exists() and sha256_file(pp) == want)
        ext_ds.append(rec)
    ext_sha_matches_any = sum(1 for r in ext_ds
                              if any(r.get(t + "_sha_match") for t in ("p95", "p93", "repo", "staged")))
    ref_report_path = p95 / "analysis/ui/runtime/reference_integrity.json"
    ref_report = load_json(ref_report_path) if ref_report_path.exists() else {}
    ref_rep_summary = ref_report.get("summary", {}) if isinstance(ref_report, dict) else {}
    # widgets
    widget_stems = {Path(rel).stem.lower(): rel for rel in mapped_outputs}
    w_res = 0
    w_unres = []
    for k, v in (assets.get("widgets") or {}).items():
        rp = v.get("runtime_path") if isinstance(v, dict) else None
        stem = os.path.basename(rp).lower() if rp else k.split("/")[-1].lower()
        stem = stem[:-5] if stem.endswith(".json") else stem
        if stem in widget_stems:
            w_res += 1
        else:
            w_unres.append({"key": k, "runtime_path": rp})
    ui_refs["widgets"] = {"total": len(assets.get("widgets") or {}), "resolved": w_res,
                         "unresolved_count": len(w_unres), "unresolved_sample": w_unres[:15]}

    # Runtime texture index: maps every layout texture reference to its bundle pack path.
    uti_path = uroot / "analysis/ui/runtime/ui_texture_index.json"
    uti = load_json(uti_path)
    uti_by = uti.get("by_runtime_path", {})
    uti_entries = uti.get("entries", {})
    uti_resolved = 0
    uti_bad = []
    for rp, key in uti_by.items():
        ent = uti_entries.get(key, {})
        pp = ent.get("pack_path")
        if pp in man_texture_paths:
            uti_resolved += 1
        else:
            uti_bad.append({"runtime_path": rp, "entry": key, "pack_path": pp})
    ui_texture_index = {
        "path": "analysis/ui/runtime/ui_texture_index.json",
        "sha256": sha256_file(uti_path), "bytes": uti_path.stat().st_size,
        "summary": uti.get("summary"),
        "by_runtime_path": len(uti_by), "entries": len(uti_entries),
        "resolved_to_manifest": uti_resolved, "unresolved_count": len(uti_bad),
        "unresolved": uti_bad[:15],
        "covers_bundle_textures": set(uti_by) == set(assets.get("textures", {})),
    }

    # Bundle localization keys resolve to localization.json entries.
    loc = load_json(uroot / "data/localization/localization.json")
    loc_keys = set(loc.get("entries", {}))
    loc_suffix = {k.rsplit(".", 1)[-1] for k in loc_keys}
    b_keys = set(bundle.get("localization", {}).get("text_keys", {}))
    unresolved_loc_keys = sorted(k for k in b_keys if k not in loc_keys and k not in loc_suffix)

    inv = load_json(uroot / "analysis/ui/widget_inventory.json")
    inv_summary = inv.get("summary") if isinstance(inv, dict) else None
    inv_widgets = inv.get("widgets") if isinstance(inv, dict) else None
    runtime_dir = uroot / "analysis/ui/runtime"
    runtime_files = {rel_posix(uroot, p): {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
                     for p in walk_files(runtime_dir)}
    return {
        "staged_file_count": sum(1 for rel in staged_sec["staged_hashes"] if rel.startswith("analysis/ui/")),
        "index": {
            "schema": index.get("schema"), "counts": index.get("counts"),
            "packages": len(pkg_entries), "failed": len(index.get("failed", [])),
            "skipped_non_widget": len(index.get("skipped_non_widget", [])),
            "screen_order": screen_order, "screens": len(index.get("screens", [])),
            "actual_widget_json_files": len(actual_widget_rels),
            "missing_widget_files": missing_widget_files[:20],
            "extra_widget_files": extra_widget_files[:20],
            "invalid_widgets": invalid_widgets[:20],
            "all_package_widgets_parse": len(invalid_widgets) == 0 and len(missing_widgets) == 0,
        },
        "screens": {
            "schema": screens.get("schema"), "counts": screens.get("counts"),
            "screen_order": screens.get("screen_order"),
            "items": [{"id": s.get("id"), "screen_order": s.get("screen_order"),
                       "package_count": s.get("package_count")} for s in screens.get("screens", [])],
        },
        "bundle": {
            "entry_path": "data/ui/layouts", "stored_size": entry["size"],
            "raw_size": entry["raw_size"], "stored_sha256": entry["sha256"],
            "raw_sha256": b_sha, "raw_size_actual": len(raw),
            "entry_hash_ok": b_sha == entry["sha256"] and len(raw) == entry["raw_size"],
            "staged_copy_in_uroot": any(rel.startswith("analysis/ui/runtime/ui_layouts_bundle")
                                        for rel in staged_sec["staged_hashes"]),
            "p95_reference_path": "analysis/ui/runtime/ui_layouts_bundle.json",
            "p95_reference_sha256": p95_bundle_sha,
            "p95_reference_matches_bundle_raw": b_sha == p95_bundle_sha,
            "schema": bundle.get("schema"),
            "packages": len(bundle.get("packages", {})),
            "package_names_match_index": pkg_names == bundle_pkg_names,
            "screens": len(bundle.get("screens", [])),
            "screen_ids": bundle_screen_ids,
            "screens_match_screen_order": bundle_screen_ids == screen_order,
            "summary": b_summary,
            "reference_integrity": ref_summary,
            "localization_counts": b_loc.get("counts"),
            "localization_languages": b_loc.get("languages"),
            "localization_keys": len(b_keys),
            "localization_unresolved_keys": unresolved_loc_keys,
            "asset_refs": ui_refs,
            "ui_texture_index": ui_texture_index,
            "external_datasets": ext_ds,
            "external_datasets_count": len(ext_ds),
            "external_datasets_sha_ok": ext_sha_matches_any,
            "external_datasets_staged_ok": sum(1 for x in ext_ds if x.get("staged_exists")),
            "reference_integrity_report": {
                "path": "analysis/ui/runtime/reference_integrity.json",
                "sha256": sha256_file(ref_report_path) if ref_report_path.exists() else None,
                "bytes": ref_report_path.stat().st_size if ref_report_path.exists() else None,
                "bundle_artifact": ref_report.get("bundle_artifact") if isinstance(ref_report, dict) else None,
                "bundle_artifact_sha_matches": bool(isinstance(ref_report, dict) and
                                                    (ref_report.get("bundle_artifact") or {}).get("sha256") == b_sha and
                                                    (ref_report.get("bundle_artifact") or {}).get("bytes") == len(raw)),
                "missing_runtime_assets": ref_rep_summary.get("missing_runtime_assets"),
                "unexplained_unresolved_refs": ref_rep_summary.get("unexplained_unresolved_refs"),
                "external_dataset_refs": ref_rep_summary.get("external_dataset_refs"),
                "runtime_owned_refs": ref_rep_summary.get("runtime_owned_refs"),
                "not_converted_refs": ref_rep_summary.get("not_converted_refs"),
                "engine_internal_refs": ref_rep_summary.get("engine_internal_refs"),
                "resolved_refs": ref_rep_summary.get("resolved_refs"),
                "status_counts": ref_rep_summary.get("status_counts"),
                "missing_lists_sizes": {k: len(v) for k, v in (ref_report.get("missing") or {}).items()},
                "unexplained_count": len(ref_report.get("unexplained") or []),
            },
            "levels": len(bundle.get("levels", [])),
        },
        "widget_inventory": {
            "path": "analysis/ui/widget_inventory.json",
            "bytes": (uroot / "analysis/ui/widget_inventory.json").stat().st_size,
            "sha256": sha256_file(uroot / "analysis/ui/widget_inventory.json"),
            "keys": sorted(inv.keys()) if isinstance(inv, dict) else None,
            "summary": inv_summary,
            "widgets_container": type(inv_widgets).__name__,
            "widgets_count": len(inv_widgets) if isinstance(inv_widgets, (dict, list)) else None,
        },
        "runtime_files": runtime_files,
    }


# ---------------------------------------------------------------------------
# Localization + config data
# ---------------------------------------------------------------------------
def section_loc_config(args, man, uroot):
    uroot = Path(uroot)
    p95 = Path(args.p95)
    loc_path = uroot / "data/localization/localization.json"
    loc = load_json(loc_path)
    loc_sha = sha256_file(loc_path)
    entries = loc.get("entries", {})
    langs = loc.get("languages", [])
    values = 0
    empty = 0
    nonempty = 0
    missing_lang_values = 0
    extra_lang_values = 0
    nfc_viol = 0
    newline_values = 0
    newline_occ = 0
    chars = 0
    for k, row in entries.items():
        for lg in langs:
            if lg not in row:
                missing_lang_values += 1
                continue
            v = row[lg]
            values += 1
            chars += len(v)
            if v == "":
                empty += 1
            else:
                nonempty += 1
            if "\n" in v:
                newline_values += 1
                newline_occ += v.count("\n")
            if unicodedata.normalize("NFC", v) != v:
                nfc_viol += 1
        for lg in row:
            if lg not in langs:
                extra_lang_values += 1
    fallback = loc.get("fallback", {})
    fallback_ok = all(k in langs for k in fallback) and all(
        isinstance(v, list) and all(x in langs for x in v) for v in fallback.values())
    loc_index = load_json(uroot / "data/localization/index.json")
    art = loc_index.get("artifact", {})
    totals = loc_index.get("totals", {})
    cov = loc_index.get("coverage", {})
    validation = loc_index.get("validation", {})
    loc_index_checks = {
        "artifact_path": art.get("path") == "data/localization/localization.json",
        "artifact_bytes": art.get("bytes") == loc_path.stat().st_size,
        "artifact_sha256": art.get("sha256") == loc_sha,
        "artifact_keys": art.get("keys") == len(entries),
        "artifact_languages": art.get("languages") == len(langs),
        "artifact_values": art.get("values") == values,
        "totals_keys": totals.get("keys") == len(entries),
        "totals_values": totals.get("values") == values,
        "totals_non_empty": totals.get("non_empty_values") == nonempty,
        "totals_empty": totals.get("empty_values") == empty,
        "totals_languages": totals.get("languages") == len(langs),
        "totals_characters": totals.get("characters") == chars,
        "coverage_complete": cov.get("complete") is True,
        "validation_flags": {k: v for k, v in validation.items() if isinstance(v, bool)},
        "validation_all_bool_true": all(v is True for v in validation.values() if isinstance(v, bool)),
    }
    loc_bundle = next(e for e in man["entries"] if e["path"] == "data/localization/strings")

    # Config index + 5 config datasets
    cfg_idx_path = uroot / "data/config/index.json"
    cfg_idx = load_json(cfg_idx_path)
    datasets = cfg_idx.get("datasets", [])
    ds_checks = []
    for ds in datasets:
        name = ds.get("dataset")
        pfile = ds.get("payload_file")
        pp = uroot / pfile if isinstance(pfile, str) else None
        be = next((e for e in man["entries"] if e["path"] == ds.get("asset_path")), None)
        schema_rel = ds.get("schema_file")
        schema_p95 = p95 / schema_rel if isinstance(schema_rel, str) else None
        rec = {
            "dataset": name, "asset_path": ds.get("asset_path"),
            "payload_file": pfile, "exists": bool(pp and pp.exists()),
            "bytes": pp.stat().st_size if pp and pp.exists() else None,
            "sha256": sha256_file(pp) if pp and pp.exists() else None,
            "declared_bytes": ds.get("bytes"), "declared_sha256": ds.get("sha256"),
            "bundle_entry_present": be is not None,
            "bundle_sha256": be.get("sha256") if be else None,
            "bundle_raw_size": be.get("raw_size") if be else None,
            "schema_file": schema_rel,
            "schema_exists_p95": bool(schema_p95 and schema_p95.exists()),
        }
        rec["ok"] = bool(rec["exists"] and rec["bytes"] == rec["declared_bytes"] and
                         rec["sha256"] == rec["declared_sha256"] and be is not None and
                         be.get("sha256") == rec["sha256"] and be.get("raw_size") == rec["bytes"])
        ds_checks.append(rec)
    config_files = {}
    for rel in sorted(r for r in os.listdir(uroot / "data/config")):
        p = uroot / "data/config" / rel
        if p.is_file():
            config_files["data/config/" + rel] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    return {
        "localization": {
            "path": "data/localization/localization.json",
            "bytes": loc_path.stat().st_size, "sha256": loc_sha,
            "schema": loc.get("format"), "version": loc.get("version"),
            "default_language": loc.get("default_language"),
            "languages": langs, "language_count": len(langs),
            "entries": len(entries), "values": values, "empty": empty, "nonempty": nonempty,
            "missing_lang_values": missing_lang_values, "extra_lang_values": extra_lang_values,
            "nfc_violations": nfc_viol, "newline_values": newline_values,
            "newline_occurrences": newline_occ, "characters": chars,
            "fallback_keys": sorted(fallback), "fallback_ok": fallback_ok,
            "bundle_entry_sha256": loc_bundle["sha256"],
            "bundle_entry_raw_size": loc_bundle["raw_size"],
            "bundle_entry_matches_staged": loc_bundle["sha256"] == loc_sha and loc_bundle["raw_size"] == loc_path.stat().st_size,
            "index_checks": loc_index_checks,
            "index_bytes": (uroot / "data/localization/index.json").stat().st_size,
            "index_sha256": sha256_file(uroot / "data/localization/index.json"),
        },
        "config": {
            "index_sha256": sha256_file(cfg_idx_path),
            "index_bytes": cfg_idx_path.stat().st_size,
            "schema": cfg_idx.get("schema"),
            "dataset_count": len(datasets),
            "datasets": ds_checks,
            "all_datasets_ok": all(d["ok"] for d in ds_checks),
            "config_files": config_files,
            "extra_config_files_not_in_bundle": sorted(
                rel for rel in config_files
                if rel not in {"data/config/" + n + ".json" for n in ("boot_config", "save_schema", "input_map", "audio_cues", "replay_version")}),
        },
    }


# ---------------------------------------------------------------------------
# Gameplay data + p93/p95 comparison
# ---------------------------------------------------------------------------
def section_gameplay(args, man, uroot):
    uroot = Path(uroot)
    p95 = Path(args.p95)
    p93 = Path(args.p93)
    gp_dir = uroot / "data/gameplay"
    files = sorted(p for p in gp_dir.iterdir() if p.is_file())
    entries = {e["path"]: e for e in man["entries"] if e["path"].startswith("gameplay/")}
    file_map = {}
    mismatch = []
    for p in files:
        sz = p.stat().st_size
        sh = sha256_file(p)
        if p.name == "index.json":
            # Generated staged dataset index; not a bundle payload entry.
            file_map[p.name] = {"bytes": sz, "sha256": sh, "bundle_entry": None,
                                "bundle_match": None, "staged_only": "generated dataset index"}
            continue
        name = p.stem
        epath = "gameplay/" + name
        e = entries.get(epath)
        if e is None:
            mismatch.append({"file": p.name, "error": "no bundle entry"})
        elif e["sha256"] != sh or e["raw_size"] != sz:
            mismatch.append({"file": p.name, "bundle_sha": e["sha256"], "file_sha": sh,
                             "bundle_raw_size": e["raw_size"], "file_size": sz})
        file_map[p.name] = {"bytes": sz, "sha256": sh, "bundle_entry": epath if e else None,
                            "bundle_match": bool(e and e["sha256"] == sh and e["raw_size"] == sz)}
    entry_names = sorted(k[len("gameplay/"):] for k in entries)
    file_names = sorted(p.stem for p in files if p.name != "index.json")
    missing_bundle_entries = sorted(set(entry_names) - set(file_names))
    extra_files = sorted(set(file_names) - set(entry_names))

    # index.json internal dataset pins
    idx = load_json(gp_dir / "index.json")
    ds = idx.get("datasets", [])
    idx_entries = {}
    idx_mismatch = []
    for d in ds:
        name = d.get("name") or d.get("dataset") or d.get("path") or d.get("file")
        # discover dataset filename patterns; index entries documented below
        idx_entries[name] = d
    # Resolve each index dataset against staged files by declared sha256/size when possible.
    stage_by_sha = {v["sha256"]: k for k, v in file_map.items()}
    idx_resolved = 0
    idx_unresolved = []
    for d in ds:
        sh = d.get("sha256")
        if sh in stage_by_sha:
            idx_resolved += 1
        else:
            idx_unresolved.append({k: d.get(k) for k in ("name", "dataset", "path", "file", "sha256")
                                   if k in d})

    # Exact package vs p93 and semantic provenance diff vs p95.
    cmp_trees = {}
    allowed_re = re.compile(r"^/datasets\[\d+\]/sha256$")
    allowed_exact = {"/source/censusSha256", "/source/extractedIndexSha256",
                     "/data/census/bytes", "/data/census/sha256",
                     "/data/e08Index/extractedIndexSha256"}
    for tag, root in [("p93", Path(p93)), ("p95tip", Path(p95))]:
        tree_dir = root / "data/gameplay"
        tfiles = sorted(p.name for p in tree_dir.iterdir() if p.is_file()) if tree_dir.exists() else []
        shared = sorted(set(file_map) & set(tfiles))
        byte_identical = 0
        byte_differ = 0
        semantic_differ_files = 0
        allowed_paths = Counter()
        allowed_total = 0
        non_allowed_total = 0
        non_allowed_samples = []
        details = []
        for name in shared:
            p = gp_dir / name
            tp = tree_dir / name
            if p.read_bytes() == tp.read_bytes():
                byte_identical += 1
                continue
            byte_differ += 1
            try:
                diffs = deep_diff(load_json(p), load_json(tp))
            except Exception as ex:
                non_allowed_total += 1
                non_allowed_samples.append({"file": name, "error": str(ex)[:100]})
                continue
            if not diffs:
                continue
            semantic_differ_files += 1
            allowed = 0
            non_allowed = []
            for d in diffs:
                dp = d["path"]
                if dp in allowed_exact or allowed_re.match(dp):
                    allowed += 1
                    allowed_paths[re.sub(r"\[\d+\]", "[*]", dp)] += 1
                else:
                    non_allowed.append(d)
            allowed_total += allowed
            non_allowed_total += len(non_allowed)
            if non_allowed:
                non_allowed_samples.append({"file": name, "leaf_diffs": len(diffs),
                                            "allowed": allowed, "non_allowed": non_allowed[:8]})
            details.append({"file": name, "leaf_diffs": len(diffs),
                            "allowed_provenance_or_derived": allowed,
                            "non_allowed": len(non_allowed)})
        cmp_trees[tag] = {
            "tree_files": len(tfiles),
            "shared": len(shared),
            "byte_identical": byte_identical,
            "byte_differ": byte_differ,
            "semantic_differ_files": semantic_differ_files,
            "allowed_diff_path_counts": dict(allowed_paths),
            "allowed_diff_total": allowed_total,
            "non_allowed_diff_count": non_allowed_total,
            "non_allowed_samples": non_allowed_samples[:10],
            "differing_detail": details[:30] if tag == "p95tip" else None,
            "only_in_pkg": sorted(set(file_names) - set(tfiles)),
            "only_in_tree": sorted(set(tfiles) - set(file_names))[:30],
        }

    analysis_gp = uroot / "analysis/gameplay"
    analysis_files = sorted(rel_posix(uroot, p) for p in walk_files(analysis_gp)) if analysis_gp.exists() else []
    return {
        "staged_gameplay_files": len(files),
        "staged_gameplay_bytes": sum(v["bytes"] for v in file_map.values()),
        "bundle_gameplay_entries": len(entries),
        "bundle_names": entry_names,
        "bundle_file_mismatches": mismatch,
        "missing_bundle_entries": missing_bundle_entries,
        "extra_staged_files": extra_files,
        "all_bundle_to_staged_match": (len(mismatch) == 0 and not missing_bundle_entries
                                       and not extra_files
                                       and len(file_names) == len(entries) == 25
                                       and idx_resolved == len(ds) == 25),
        "index_file": {
            "path": "data/gameplay/index.json",
            "bytes": (gp_dir / "index.json").stat().st_size if (gp_dir / "index.json").exists() else None,
            "sha256": sha256_file(gp_dir / "index.json") if (gp_dir / "index.json").exists() else None,
            "datasets": len(ds), "resolved_by_sha": idx_resolved,
            "unresolved": idx_unresolved[:10],
            "note": "generated staged dataset index; not a bundle manifest entry (bundle has 25 gameplay data entries)",
        },
        "files": file_map,
        "index_datasets": len(ds),
        "index_datasets_resolved_by_sha": idx_resolved,
        "index_datasets_unresolved": idx_unresolved[:20],
        "index_dataset_keys_sample": sorted(ds[0].keys()) if ds else [],
        "tree_compare": cmp_trees,
        "staged_analysis_gameplay_files": len(analysis_files),
        "staged_analysis_gameplay_list": analysis_files,
    }


# ---------------------------------------------------------------------------
# Textures / models / flipbooks fragments vs manifest + raw_size formulas
# ---------------------------------------------------------------------------
def section_tmf(args, man, uroot):
    uroot = Path(uroot)
    p95 = Path(args.p95)
    tol = 8

    def comp_frag(frag, man_by_path):
        mm = []
        fc = Counter()
        matched = 0
        fields = ["type", "format", "residency", "priority", "align", "gpu_direct",
                  "codec", "sha256", "raw_size", "meta", "deps"]
        for fe in frag["entries"]:
            path = fe["path"]
            e = man_by_path.get(path)
            if e is None:
                fc["missing_in_manifest"] += 1
                if len(mm) < 40:
                    mm.append({"path": path, "error": "not in manifest"})
                continue
            matched += 1
            for f in fields:
                if f not in fe:
                    continue
                if f == "codec" and fe.get("codec") == "auto":
                    continue
                if f == "deps" and "deps" not in e:
                    continue
                if fe.get(f) != e.get(f):
                    fc[f] += 1
                    if len(mm) < 40:
                        mm.append({"path": path, "field": f, "fragment": fe.get(f),
                                   "manifest": e.get(f)})
        return matched, mm, dict(fc)

    tfrag_path = p95 / "analysis/textures/texture_fragment.json"
    tfrag = load_json(tfrag_path)
    man_tex = {e["path"]: e for e in man["entries"] if e["type"] == "texture"}
    t_matched, t_mm, t_fc = comp_frag(tfrag, man_tex)
    tex_frag_paths = {e["path"] for e in tfrag["entries"]}
    tex_remaining = sorted(set(man_tex) - tex_frag_paths)

    ffrag_path = p95 / "analysis/flipbooks/flipbook_fragment.json"
    ffrag = load_json(ffrag_path)
    ftex_entries = [e for e in ffrag["entries"] if e["type"] == "texture"]
    f_matched, f_mm, f_fc = comp_frag({**ffrag, "entries": ftex_entries}, man_tex)
    flip_tex_paths = {e["path"] for e in ffrag["entries"] if e["type"] == "texture"}
    flip_data_paths = {e["path"] for e in ffrag["entries"] if e["type"] == "data"}
    man_data_anim = {e["path"]: e for e in man["entries"] if e["type"] == "data" and e["path"].startswith("data/anim/")}
    man_tex_anim = {p: e for p, e in man_tex.items()
                    if p.startswith("textures/anim/") or p.startswith("textures/ui/anim/")}
    # compare data/anim entries separately (same comp helper requires manifest map values)
    anim_data_entries = [e for e in ffrag["entries"] if e["type"] == "data"]
    anim_data_mm = []
    for fe in anim_data_entries:
        e = man_data_anim.get(fe["path"])
        if e is None:
            anim_data_mm.append({"path": fe["path"], "error": "data/anim entry missing in manifest"})
            continue
        for f in ["type", "format", "raw_size", "sha256", "codec", "priority", "residency", "meta"]:
            if f not in fe or (f == "codec" and fe.get("codec") == "auto"):
                continue
            if fe.get(f) != e.get(f):
                anim_data_mm.append({"path": fe["path"], "field": f, "fragment": fe.get(f), "manifest": e.get(f)})

    afrag = load_json(p95 / "analysis/fonts/font_atlas_fragment.json")
    afrag_tex = {e["path"] for e in afrag["entries"] if e["type"] == "texture"}
    at_matched, at_mm, at_fc = comp_frag({**afrag, "entries": [e for e in afrag["entries"] if e["type"] == "texture"]}, man_tex)
    at_data_mm = []
    for fe in afrag["entries"]:
        if fe["type"] == "data":
            e = next((x for x in man["entries"] if x["path"] == fe["path"]), None)
            if e is None:
                at_data_mm.append({"path": fe["path"], "error": "missing manifest entry"})
            else:
                for f in ["type", "format", "raw_size", "sha256", "codec", "priority", "residency", "meta"]:
                    if f not in fe or (f == "codec" and fe.get("codec") == "auto"):
                        continue
                    if fe.get(f) != e.get(f):
                        at_data_mm.append({"path": fe["path"], "field": f, "fragment": fe.get(f), "manifest": e.get(f)})
    partition_ok = (tex_frag_paths | flip_tex_paths | afrag_tex) == set(man_tex) and \
                   len(tex_frag_paths & flip_tex_paths) == 0 and \
                   len(tex_frag_paths & afrag_tex) == 0 and len(flip_tex_paths & afrag_tex) == 0

    mfrag_path = p95 / "analysis/models/model_fragment.json"
    mfrag = load_json(mfrag_path)
    m_data_man = {e["path"]: e for e in man["entries"] if e["type"] == "data" and e["path"].startswith("data/models/")}
    m_raw_man = {e["path"]: e for e in man["entries"] if e["type"] == "raw"}
    m_matched, m_mm, m_fc = comp_frag(mfrag, {**m_data_man, **m_raw_man})
    mf_paths = {e["path"] for e in mfrag["entries"]}
    m_data_paths = {e["path"] for e in mfrag["entries"] if e["type"] == "data"}
    m_raw_paths = {e["path"] for e in mfrag["entries"] if e["type"] == "raw"}

    # Raw size formula checks for texture entries.
    bpp = {"bc1": None, "bc3": None, "bc4": None, "bc5": None, "bc7": None,
           "r8": 1, "rg8": 2, "rgba8": 4, "bgra8": 4, "rgba16f": 8, "r16f": 2}
    block_bytes = {"bc1": 8, "bc3": 16, "bc4": 8, "bc5": 16, "bc7": 16}
    fmt_counts = Counter(e.get("format") for e in man_tex.values())
    formula_ok = 0
    formula_bad = []
    formula_unknown = Counter()
    formula_checked = 0
    for path, e in man_tex.items():
        meta = e.get("meta") or {}
        w, h = meta.get("width"), meta.get("height")
        fmt = e.get("format")
        if not w or not h:
            formula_unknown[("no_dims", str(fmt))] += 1
            continue
        mips = int(meta.get("mip_count") or 1)
        pitch = meta.get("pitch_bytes")
        if fmt in block_bytes:
            # Full mip chain, block-aligned per level down to 1x1.
            exp = sum(((max(1, w >> i) + 3) // 4) * ((max(1, h >> i) + 3) // 4) * block_bytes[fmt]
                      for i in range(mips))
        elif fmt in bpp and bpp[fmt] is not None:
            # Full mip chain; with pitch_bytes each 1D/2D level row shifts with the mip.
            if pitch:
                exp = sum(max(1, pitch >> i) * max(1, h >> i) for i in range(mips))
            else:
                exp = sum(max(1, w >> i) * max(1, h >> i) * bpp[fmt] for i in range(mips))
        else:
            formula_unknown[str(fmt)] += 1
            continue
        formula_checked += 1
        if exp == e.get("raw_size"):
            formula_ok += 1
        elif len(formula_bad) < 30:
            formula_bad.append({"path": path, "format": fmt, "w": w, "h": h,
                                "mip_count": mips, "pitch_bytes": pitch,
                                "expected": exp, "raw_size": e.get("raw_size")})

    # Model catalog JSON from bundle payload.
    cat_entry = next((e for e in man["entries"] if e["path"] == "data/models/catalog"), None)
    model_catalog = {}
    if cat_entry is not None:
        raw = bundle_entry_raw(uroot, man, cat_entry)
        mj = json.loads(raw.decode("utf-8"))
        model_catalog["entry_sha256"] = cat_entry["sha256"]
        model_catalog["raw_size"] = len(raw)
        model_catalog["top_keys"] = sorted(mj.keys()) if isinstance(mj, dict) else None
        if isinstance(mj, dict):
            for k, v in mj.items():
                if isinstance(v, (dict, list)):
                    model_catalog[k + "_count"] = len(v)
        raw_glb_names = {p.split("/")[-1] for p in m_raw_paths}
        blob = raw.decode("utf-8", "ignore")
        model_catalog["raw_glb_reference_hits"] = sum(1 for n in raw_glb_names if n in blob)

    tinv_path = p95 / "analysis/textures/texture_inventory.json"
    tinv = load_json(tinv_path) if tinv_path.exists() else {}
    return {
        "textures": {
            "manifest_texture_entries": len(man_tex),
            "formats": dict(fmt_counts),
            "fragment_entries": len(tfrag["entries"]),
            "fragment_sha256": sha256_file(tfrag_path),
            "fragment_bytes": tfrag_path.stat().st_size,
            "fragment_match_count": t_matched,
            "fragment_mismatches": t_mm[:30],
            "fragment_field_mismatch_counts": t_fc,
            "remaining_manifest_textures": len(tex_remaining),
            "remaining_all_in_flipbook_or_atlas": set(tex_remaining) == (flip_tex_paths | afrag_tex),
            "partition_ok": partition_ok,
            "raw_size_formula": {"rule": "full mip chain: block formats sum ceil(w>>i/4)*ceil(h>>i/4)*block_bytes for i in 0..mip_count-1; uncompressed with pitch_bytes sum max(1,pitch>>i)*max(1,h>>i)",
                                 "checked": formula_checked, "ok": formula_ok,
                                 "bad_count": formula_checked - formula_ok,
                                 "bad_sample": formula_bad, "unknown": dict(formula_unknown)},
            "inventory_summary": tinv.get("summary") if isinstance(tinv, dict) else None,
        },
        "flipbooks": {
            "fragment_path": str(ffrag_path), "fragment_sha256": sha256_file(ffrag_path),
            "fragment_bytes": ffrag_path.stat().st_size,
            "entries": len(ffrag["entries"]),
            "types": dict(Counter(e["type"] for e in ffrag["entries"])),
            "manifest_data_anim_entries": len(man_data_anim),
            "manifest_textures_anim_entries": len(man_tex_anim),
            "texture_fragment_match_count": f_matched,
            "texture_fragment_mismatches": f_mm[:20],
            "texture_fragment_field_mismatch_counts": f_fc,
            "data_fragment_entries": len(anim_data_entries),
            "data_mismatches": anim_data_mm[:20],
            "data_paths_equal": flip_data_paths == set(man_data_anim),
            "texture_paths_equal": flip_tex_paths == set(man_tex_anim),
            "notes": ffrag.get("notes"),
        },
        "atlas_fragment": {
            "entries": len(afrag["entries"]), "texture_match_count": at_matched,
            "texture_mismatches": at_mm[:20], "texture_field_mismatch_counts": at_fc,
            "data_mismatches": at_data_mm[:20],
        },
        "models": {
            "fragment_path": str(mfrag_path), "fragment_sha256": sha256_file(mfrag_path),
            "fragment_bytes": mfrag_path.stat().st_size,
            "entries": len(mfrag["entries"]),
            "types": dict(Counter(e["type"] for e in mfrag["entries"])),
            "manifest_data_model_entries": len(m_data_man),
            "manifest_raw_entries": len(m_raw_man),
            "matched": m_matched, "mismatches": m_mm[:30],
            "field_mismatch_counts": m_fc,
            "data_paths_equal": m_data_paths == set(m_data_man),
            "raw_paths_equal": m_raw_paths == set(m_raw_man),
            "catalog": model_catalog,
            "notes": mfrag.get("notes"),
        },
    }


# ---------------------------------------------------------------------------
# Shaders: 7 loose .sb blobs + p92 shader manifest pins
# ---------------------------------------------------------------------------
def section_shaders(args, man, uroot):
    uroot = Path(uroot)
    p95 = Path(args.p95)
    sdir = uroot / "assets/shaders"
    files = sorted(p for p in sdir.iterdir() if p.is_file()) if sdir.exists() else []
    sm_path = p95 / "reports/evidence/p92/shader-manifest.json"
    sm = load_json(sm_path)
    sm_bytes = sm_path.read_bytes()
    lf_sha = sha256_bytes(sm_bytes)
    crlf_bytes = sm_bytes.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    crlf_sha = sha256_bytes(crlf_bytes)
    listed = {s["file"]: s for s in sm.get("shaders", [])}
    records = []
    mismatches = []
    actually = {}
    for p in files:
        b = p.read_bytes()
        sha = sha256_bytes(b)
        words = struct.unpack("<IIII", b[:16]) if len(b) >= 16 else None
        rec = {"file": p.name, "bytes": len(b), "sha256": sha,
               "header16_hex": b[:16].hex(),
               "header_words_le": list(words) if words else None,
               "in_manifest": p.name in listed,
               "manifest_size_matches": p.name in listed and listed[p.name]["size"] == len(b),
               "manifest_sha_matches": p.name in listed and listed[p.name]["sha256"] == sha,
               "stage_suffix": p.name.rsplit(".", 2)[-2] if p.name.count(".") >= 2 else None}
        records.append(rec)
        actually[p.name] = rec
        if not (rec["in_manifest"] and rec["manifest_size_matches"] and rec["manifest_sha_matches"]):
            mismatches.append(p.name)
    missing = sorted(set(listed) - set(actually))
    entry_paths = {e["path"].lower() for e in man["entries"]}
    in_bundle_manifest = sorted(f for f in actually if ("shaders/" + f).lower() in entry_paths or f.lower() in entry_paths)
    refs = []
    for dp, dn, fn in os.walk(p95):
        if ".git" in dn:
            dn.remove(".git")
        for f in fn:
            if f.endswith((".json", ".txt", ".md", ".py", ".cpp", ".h", ".hpp")):
                pp = Path(dp) / f
                try:
                    s = pp.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                if "8cfd506e" in s or "456d857f" in s:
                    for ln, line in enumerate(s.splitlines(), 1):
                        if "8cfd506e" in line or "456d857f" in line:
                            refs.append({"path": rel_posix(p95, pp), "line": ln, "text": line.strip()[:200]})
                            if len(refs) >= 25:
                                break
            if len(refs) >= 25:
                break
        if len(refs) >= 25:
            break
    build_info = p95 / "reports/evidence/p92/build-info.txt"
    return {
        "shader_dir": "assets/shaders",
        "files": records,
        "file_count": len(files),
        "manifest": {
            "path": "reports/evidence/p92/shader-manifest.json",
            "bytes": len(sm_bytes), "sha256_lf_actual": lf_sha,
            "crlf_count_in_actual": sm_bytes.count(b"\r\n"), "lf_count_in_actual": sm_bytes.count(b"\n"),
            "sha256_crlf_normalized": crlf_sha,
            "keys": sorted(sm.keys()), "schema": sm.get("schema"),
            "count": len(listed), "missing_files": missing,
            "file_mismatches": mismatches,
            "pins_8cfd506e_matches_crlf_sha": crlf_sha.startswith("8cfd506e"),
            "pins_456d857f_matches_lf_sha": lf_sha.startswith("456d857f"),
        },
        "in_bundle_manifest_entries": in_bundle_manifest,
        "pin_references_in_p95": refs,
        "build_info": build_info.read_text(encoding="utf-8", errors="ignore") if build_info.exists() else None,
    }


# ---------------------------------------------------------------------------
# Bundle lock v2 cross-check (and v1 note)
# ---------------------------------------------------------------------------
def section_bundle_lock(args, man, uroot, packs_sec, staged_sec):
    uroot = Path(uroot)
    p95 = Path(args.p95)
    p93 = Path(args.p93)
    s5 = Path(args.src5ad3)
    lock_path = p95 / "analysis/bundle_v2/bundle_lock.json"
    lock = load_json(lock_path)
    lock_sha = sha256_file(lock_path)
    manifest_path = uroot / "assets/manifest.json"
    man_bytes = manifest_path.stat().st_size
    man_sha = sha256_file(manifest_path)
    manifest_chk = {
        "declared": lock.get("manifest"),
        "actual_bytes": man_bytes, "actual_sha256": man_sha,
        "ok": bool(lock.get("manifest", {}).get("bytes") == man_bytes and
                   lock.get("manifest", {}).get("sha256") == man_sha and
                   lock.get("manifest", {}).get("entries") == len(man["entries"]) and
                   lock.get("manifest", {}).get("loose") == 85 and lock.get("manifest", {}).get("packs") == 10),
    }
    aux = {}
    for key in ["sha256_index", "sha256sums"]:
        d = lock.get(key, {})
        pp = p95 / "analysis/bundle_v2" / d.get("path", "")
        aux[key] = {"declared": d, "p95_exists": pp.exists(),
                    "p95_bytes": pp.stat().st_size if pp.exists() else None,
                    "p95_sha256": sha256_file(pp) if pp.exists() else None,
                    "ok": bool(pp.exists() and pp.stat().st_size == d.get("bytes") and
                               sha256_file(pp) == d.get("sha256"))}
    packs_cmp = []
    man_packs = {p["id"]: p for p in man["packs"]}
    ebp = Counter(e["pack"] for e in man["entries"] if e["storage"] == "pack")
    zbp = Counter(e["pack"] for e in man["entries"] if e["storage"] == "pack" and e["codec"] == "zlib")
    for lp in lock.get("packs", []):
        pid = lp.get("id")
        mp = man_packs.get(pid, {})
        rec = {"id": pid, "path": lp.get("path"),
               "lock_bytes": lp.get("bytes"), "manifest_bytes": mp.get("bytes"),
               "lock_sha256": lp.get("sha256"), "manifest_sha256": mp.get("sha256"),
               "lock_entries": lp.get("entries"), "manifest_entries": ebp.get(pid),
               "lock_stored_entries": lp.get("stored_entries"), "lock_zlib_entries": lp.get("zlib_entries"),
               "manifest_zlib_entries": zbp.get(pid, 0)}
        rec["ok"] = bool(rec["path"] == mp.get("path") and rec["lock_bytes"] == mp.get("bytes") and
                         rec["lock_sha256"] == mp.get("sha256") and rec["lock_entries"] == rec["manifest_entries"] and
                         rec["lock_stored_entries"] + rec["lock_zlib_entries"] == rec["manifest_entries"] and
                         rec["lock_zlib_entries"] == rec["manifest_zlib_entries"])
        packs_cmp.append(rec)
    loose_cmp = []
    man_loose = {e["path"]: e for e in man["entries"] if e["storage"] == "loose"}
    lock_loose = {e["path"]: e for e in lock.get("loose", [])}
    for path in sorted(set(man_loose) | set(lock_loose)):
        a = man_loose.get(path)
        b = lock_loose.get(path)
        loose_cmp.append({"path": path,
                          "ok": bool(a and b and a["size"] == b.get("bytes") and a["sha256"] == b.get("sha256"))})
    loose_bad = [x for x in loose_cmp if not x["ok"]]

    def file_info(root, rel):
        pp = Path(root) / rel
        if pp.exists():
            return {"exists": True, "bytes": pp.stat().st_size, "sha256": sha256_file(pp)}
        return {"exists": False}

    frag_cmp = []
    for lf in lock.get("fragments", []):
        rel = lf.get("fragment")
        p95i = file_info(p95, rel)
        p93i = file_info(p93, rel)
        s5i = file_info(s5, rel)
        uroot_i = file_info(uroot, rel)
        match_p95 = p95i.get("exists") and p95i["bytes"] == lf.get("bytes") and p95i["sha256"] == lf.get("sha256")
        match_p93 = p93i.get("exists") and p93i["bytes"] == lf.get("bytes") and p93i["sha256"] == lf.get("sha256")
        match_s5 = s5i.get("exists") and s5i["bytes"] == lf.get("bytes") and s5i["sha256"] == lf.get("sha256")
        match_uroot = uroot_i.get("exists") and uroot_i["bytes"] == lf.get("bytes") and uroot_i["sha256"] == lf.get("sha256")
        frag_cmp.append({
            "id": lf.get("id"), "name": lf.get("name"), "fragment": rel,
            "lock_bytes": lf.get("bytes"), "lock_sha256": lf.get("sha256"),
            "entries_in_fragment": lf.get("entries_in_fragment"),
            "entries_included": lf.get("entries_included"),
            "p95": p95i, "p93": p93i, "src5ad3": s5i, "uroot": uroot_i,
            "match_p95": match_p95, "match_p93": match_p93, "match_src5ad3": match_s5,
            "match_uroot": match_uroot,
        })
    frag_bad_p95 = [x for x in frag_cmp if not x["match_p95"]]
    totals = lock.get("totals", {})
    computed_totals = {
        "entries_total": len(man["entries"]),
        "entries_packed": sum(1 for e in man["entries"] if e["storage"] == "pack"),
        "entries_loose": sum(1 for e in man["entries"] if e["storage"] == "loose"),
        "pack_bytes": sum(p["bytes"] for p in man["packs"]),
        "loose_bytes": sum(e["size"] for e in man["entries"] if e["storage"] == "loose"),
    }
    computed_totals["total_bytes"] = computed_totals["pack_bytes"] + computed_totals["loose_bytes"]
    totals_cmp = {k: {"lock": totals.get(k), "actual": v, "ok": totals.get(k) == v}
                  for k, v in computed_totals.items()}
    # v1 lock summary only
    v1_path = p95 / "analysis/bundle/bundle_lock.json"
    v1 = {}
    if v1_path.exists():
        j1 = load_json(v1_path)
        v1 = {"path": str(v1_path), "sha256": sha256_file(v1_path), "build_id": j1.get("build_id"),
              "entries_total": j1.get("totals", {}).get("entries_total"),
              "entries_packed": j1.get("totals", {}).get("entries_packed"),
              "note": "legacy game-bundle-v1 lock; not the current v2 manifest"}
    return {
        "lock_path": str(lock_path), "lock_sha256": lock_sha,
        "schema": lock.get("schema"), "build_id": lock.get("build_id"),
        "manifest": manifest_chk,
        "aux_files": aux,
        "packs": packs_cmp, "packs_all_ok": all(x["ok"] for x in packs_cmp),
        "loose_ok_count": len(loose_cmp) - len(loose_bad), "loose_bad": loose_bad[:20],
        "fragments": frag_cmp,
        "fragments_mismatch_p95_count": len(frag_bad_p95),
        "fragments_mismatch_p95_ids": [x["id"] + ":" + x["name"] for x in frag_bad_p95],
        "totals": totals_cmp,
        "totals_all_ok": all(x["ok"] for x in totals_cmp.values()),
        "gaps": lock.get("gaps"),
        "v1_lock": v1,
    }


# ---------------------------------------------------------------------------
# Full fragment-chain coverage (all 12 lock fragments over 2,681 bundle entries)
# ---------------------------------------------------------------------------
FRAG_COMPARE_FIELDS = ["type", "format", "sha256", "raw_size", "meta", "residency",
                       "priority", "codec", "align", "gpu_direct", "storage", "deps"]


def section_fragments(args, man, uroot):
    uroot = Path(uroot)
    p95 = Path(args.p95)
    lock = load_json(p95 / "analysis/bundle_v2/bundle_lock.json")
    man_by_path = {e["path"]: e for e in man["entries"]}
    rows = []
    union_paths = []
    union_dup = defaultdict(list)
    for lf in lock.get("fragments", []):
        rel = lf["fragment"]
        fp = p95 / rel
        row = {"id": lf["id"], "name": lf["name"], "fragment": rel}
        if not fp.exists():
            row["error"] = "fragment file missing in p95 tree"
            rows.append(row)
            continue
        raw = fp.read_bytes()
        row["fragment_file"] = {"bytes": len(raw), "sha256": sha256_bytes(raw)}
        row["lock_declared"] = {"bytes": lf.get("bytes"), "sha256": lf.get("sha256"),
                                "entries_in_fragment": lf.get("entries_in_fragment")}
        row["fragment_file_matches_lock"] = bool(len(raw) == lf.get("bytes") and
                                                 sha256_bytes(raw) == lf.get("sha256"))
        frag = json.loads(raw.decode("utf-8"))
        entries = frag.get("entries", [])
        row["entries"] = len(entries)
        row["entries_match_lock"] = len(entries) == lf.get("entries_in_fragment")
        row["producer"] = frag.get("producer")
        present = Counter()
        for e in entries:
            for f in FRAG_COMPARE_FIELDS:
                if f in e:
                    present[f] += 1
        row["fields_present_counts"] = dict(present)
        row["fields_missing_vs_full"] = {f: len(entries) - present.get(f, 0)
                                         for f in ("type", "format", "sha256", "raw_size")
                                         if present.get(f, 0) != len(entries)}
        matched = 0
        missing = []
        field_mm = Counter()
        mm_samples = []
        for e in entries:
            path = e["path"]
            union_paths.append(path)
            union_dup[path].append(lf["id"])
            me = man_by_path.get(path)
            if me is None:
                missing.append(path)
                continue
            matched += 1
            for f in FRAG_COMPARE_FIELDS:
                if f not in e:
                    continue
                if f == "codec" and e.get("codec") == "auto":
                    continue
                if f == "deps" and "deps" not in me:
                    continue
                if e.get(f) != me.get(f):
                    field_mm[f] += 1
                    if len(mm_samples) < 15:
                        mm_samples.append({"path": path, "field": f, "fragment": e.get(f),
                                           "manifest": me.get(f)})
        row["matched_in_manifest"] = matched
        row["missing_in_manifest"] = missing[:20]
        row["missing_count"] = len(missing)
        row["field_mismatch_counts"] = dict(field_mm)
        row["field_mismatch_samples"] = mm_samples
        row["field_mismatch_total"] = sum(field_mm.values())
        rows.append(row)

    dup_paths = {p: ids for p, ids in union_dup.items() if len(ids) > 1}
    missing_from_union = sorted(set(man_by_path) - set(union_dup))
    extra_in_union = sorted(set(union_dup) - set(man_by_path))
    # x06 story fragment carries no sha256/raw_size: verify bundle story entries against staged story bundle.
    story_bundle_path = uroot / "analysis/gameplay/story_bundle.json"
    story_index_path = uroot / "analysis/gameplay/story_index.json"
    story_scripts = man_by_path.get("data/story/scripts")
    story_index = man_by_path.get("data/story/index")
    story_frag = next((r for r in lock.get("fragments", []) if r.get("id") == "x06"), None)
    story_frag_entries = {}
    if story_frag and (p95 / story_frag["fragment"]).exists():
        sf = load_json(p95 / story_frag["fragment"])
        story_frag_entries = {e["path"]: sorted(e.keys()) for e in sf.get("entries", [])}
    story_check = {
        "fragment_id": "x06",
        "fragment_entries_fields": story_frag_entries,
        "scripts_entry": {k: story_scripts.get(k) for k in ("type", "format", "raw_size", "sha256", "codec")}
        if story_scripts else None,
        "staged_story_bundle": {"bytes": story_bundle_path.stat().st_size,
                                "sha256": sha256_file(story_bundle_path)} if story_bundle_path.exists() else None,
        "scripts_match_staged": bool(story_scripts and story_bundle_path.exists() and
                                     story_scripts.get("sha256") == sha256_file(story_bundle_path) and
                                     story_scripts.get("raw_size") == story_bundle_path.stat().st_size),
        "index_entry": {k: story_index.get(k) for k in ("type", "format", "raw_size", "sha256", "codec")}
        if story_index else None,
        "staged_story_index_exists": story_index_path.exists(),
        "index_match_staged": bool(story_index and story_index_path.exists() and
                                   story_index.get("sha256") == sha256_file(story_index_path) and
                                   story_index.get("raw_size") == story_index_path.stat().st_size),
        "note": "x06 fragment entries contain path/type/format/source/residency/priority/meta only (no sha256/raw_size); "
                "bundle data/story/scripts verified against staged story_bundle.json; data/story/index has no staged copy",
    }
    return {
        "fragments": rows,
        "fragment_count": len(rows),
        "union_paths": len(union_dup),
        "union_duplicate_paths": dup_paths,
        "manifest_entries": len(man_by_path),
        "missing_from_union_count": len(missing_from_union),
        "missing_from_union": missing_from_union[:30],
        "extra_in_union_count": len(extra_in_union),
        "extra_in_union": extra_in_union[:30],
        "coverage_exact": not missing_from_union and not extra_in_union and not dup_paths,
        "fragment_file_mismatch_ids": [r["id"] for r in rows if r.get("fragment_file") and
                                       not r.get("fragment_file_matches_lock")],
        "total_field_mismatch_count": sum(r.get("field_mismatch_total", 0) for r in rows),
        "entries_without_sha256": sum(r.get("entries", 0) - r.get("fields_present_counts", {}).get("sha256", 0)
                                      for r in rows if r.get("fields_present_counts")),
        "story_check": story_check,
    }


# ---------------------------------------------------------------------------
# Tree pins (p95 / p93 / 5ad3 / repo branch) + gameplay fragment comparison
# ---------------------------------------------------------------------------
PINNED_REL = [
    "analysis/bundle_v2/bundle_lock.json",
    "analysis/bundle_v2/manifest.json",
    "analysis/bundle/manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "analysis/video/extracted_manifest.json",
    "analysis/video/video_fragment_uniform720.json",
    "analysis/audio/audio_fragment.json",
    "analysis/fonts/font_fragment.json",
    "analysis/fonts/font_atlas_fragment.json",
    "analysis/textures/texture_fragment.json",
    "analysis/models/model_fragment.json",
    "analysis/flipbooks/flipbook_fragment.json",
    "analysis/gameplay/gameplay_fragment.json",
    "analysis/gameplay/story_fragment.json",
    "analysis/ui/ui_fragment.json",
    "analysis/config/config_fragment.json",
    "analysis/localization/localization_fragment.json",
]


def git_head(path):
    import subprocess
    try:
        r = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=20)
        if r.returncode == 0:
            return r.stdout.strip()
    except Exception:
        pass
    return None


def section_pins(args, man):
    p95 = Path(args.p95)
    p93 = Path(args.p93)
    s5 = Path(args.src5ad3)
    repo = Path(args.repo)
    out = {"trees": {}}
    for tag, root in [("p95tip", p95), ("p93", p93), ("src5ad3", s5), ("repo_branch", repo)]:
        files = {}
        for rel in PINNED_REL:
            pp = root / rel
            if pp.exists():
                files[rel] = {"bytes": pp.stat().st_size, "sha256": sha256_file(pp)}
            else:
                files[rel] = {"exists": False}
        out["trees"][tag] = {"root": str(root), "git_head": git_head(root), "files": files}

    bundle_gp = {e["path"]: e["sha256"] for e in man["entries"] if e["path"].startswith("gameplay/")}
    gp_cmp = {}
    for tag, root in [("p95tip", p95), ("p93", p93), ("src5ad3", s5)]:
        fp = root / "analysis/gameplay/gameplay_fragment.json"
        if not fp.exists():
            gp_cmp[tag] = {"exists": False}
            continue
        frag = load_json(fp)
        by_path = {e["path"]: e for e in frag["entries"]}
        sha_match = sum(1 for p, s in bundle_gp.items() if by_path.get(p, {}).get("sha256") == s)
        mism = sorted(p for p, s in bundle_gp.items() if by_path.get(p, {}).get("sha256") != s)
        # Do the fragment's sha256 values match the tree's own data/gameplay files?
        tree_match = 0
        tree_n = 0
        for p, e in by_path.items():
            if not p.startswith("gameplay/"):
                continue
            tf = root / "data/gameplay" / (p[len("gameplay/"):] + ".json")
            if not tf.exists():
                continue
            tree_n += 1
            if e.get("sha256") == sha256_file(tf):
                tree_match += 1
        gp_cmp[tag] = {
            "exists": True, "fragment_sha256": sha256_file(fp),
            "fragment_bytes": fp.stat().st_size,
            "entries": len(frag["entries"]),
            "paths_equal_bundle_gameplay": set(by_path) == set(bundle_gp),
            "sha_matches_bundle": sha_match, "sha_mismatches_bundle": len(mism),
            "mismatch_paths": mism[:25],
            "sha_matches_own_tree": tree_match, "own_tree_compared": tree_n,
        }
    out["gameplay_fragment_vs_bundle"] = gp_cmp

    audio_fp = p95 / "analysis/audio/audio_fragment.json"
    af = load_json(audio_fp)
    out["audio_fragment_loop_true"] = {
        "p95tip": sum(1 for e in af["entries"] if e.get("meta", {}).get("loop"))}
    for tag, root in [("p93", p93), ("src5ad3", s5)]:
        pp = root / "analysis/audio/audio_fragment.json"
        if pp.exists():
            j = load_json(pp)
            out["audio_fragment_loop_true"][tag] = sum(1 for e in j["entries"] if e.get("meta", {}).get("loop"))
        else:
            out["audio_fragment_loop_true"][tag] = None
    return out


# ---------------------------------------------------------------------------
# Owner p11e evidence digest for cross-check
# ---------------------------------------------------------------------------
def section_owner(args):
    if not args.owner_p11e or not os.path.exists(args.owner_p11e):
        return {"provided": False}
    j = load_json(args.owner_p11e)
    sec = j.get("sections", {})
    frags = []
    for r in sec.get("bundle_fragments", {}).get("rows", []):
        frags.append({"id": r.get("id"), "name": r.get("name"),
                      "declared_sha256": r.get("declared_sha256"),
                      "actual_sha256": r.get("actual_sha256"),
                      "declared_bytes": r.get("declared_bytes"),
                      "actual_bytes": r.get("actual_bytes"),
                      "fragment_file_matches_lock": r.get("fragment_file_matches_lock"),
                      "entry_mismatch_count": (r.get("entry_check") or {}).get("mismatch_count")})
    return {
        "provided": True,
        "path": str(args.owner_p11e), "schema": j.get("schema"),
        "generated_utc": j.get("generated_utc"),
        "verdicts": j.get("verdicts"), "findings": j.get("findings"),
        "fragments": frags,
        "lock_fragment_mismatch_ids": sec.get("bundle_fragments", {}).get("lock", {}).get(
            "fragments_file_hash_mismatches"),
        "owner_audio": {
            "bundle_entries": sec.get("audio", {}).get("bundle_audio_entries"),
            "fragment_vs_bundle": sec.get("audio", {}).get("fragment_vs_bundle", {}).get("mismatch_count"),
            "mismatch_paths": [m.get("path") for m in
                               (sec.get("audio", {}).get("fragment_vs_bundle", {}).get("mismatches") or [])],
        },
        "owner_movies": {
            "prepared_manifest_sha256": (sec.get("movies", {}).get("prepared_manifest") or {}).get("sha256"),
            "originals_checked": (sec.get("movies", {}).get("originals") or {}).get("checked"),
            "originals_total_bytes": (sec.get("movies", {}).get("originals") or {}).get("total_bytes_recomputed"),
            "outputs_checked": (sec.get("movies", {}).get("outputs") or {}).get("checked"),
            "pack_digest": (sec.get("movies", {}).get("prepared_manifest") or {}).get("recomputed_pack_digest"),
        },
        "owner_fonts": {"font_fragment_entries": sec.get("fonts", {}).get("font_fragment_entries")},
        "owner_ui": {"widget_inventory_widgets": (sec.get("ui", {}).get("widget_inventory") or {}).get("widgets")},
        "owner_data_gameplay": {"staged_data_files": (sec.get("data_gameplay", {}).get("staged_data") or {}).get("files")},
        "owner_shaders": [r.get("file") for r in (sec.get("shaders", {}).get("rows") or [])],
    }


# ---------------------------------------------------------------------------
# Verdicts + owner cross-check + entry point
# ---------------------------------------------------------------------------
def build_verdicts(sec):
    v = {}
    n = {}
    s = sec["packs"]
    v["packs_manifest_payloads"] = "PASS" if (
        s["all_packs_ok"] and s["packed_failure_count"] == 0 and
        s["packed_verified"] == s["packed_expected"] == 2596 and
        s["loose_verified"] == s["loose_expected"] == 85 and not s["loose_failures"] and
        s["video_duplicate_movies_ok"] == 85 and not s["video_duplicate_movies_fail"] and
        s["alignment_mismatch_count"] == 0 and
        not s["magic_checks"]["glb_magic_fail"] and not s["magic_checks"]["json_data_fail"]
    ) else "MISMATCH"
    n["packs_manifest_payloads"] = (
        "10/10 packs size+sha ok; %d/%d packed payloads + %d/%d loose payloads re-hashed; "
        "%d glb magic, %d json data parsed; %d video copies under movies/ identical" % (
            s["packed_verified"], s["packed_expected"], s["loose_verified"], s["loose_expected"],
            s["magic_checks"]["glb_magic_ok"], s["magic_checks"]["json_data_ok"],
            s["video_duplicate_movies_ok"]))

    m = sec["movies"]
    pm = m["prepared_manifest"]
    sc = m["source_checks"]
    copies_ok = (len(pm["copies_in_uroot"]) == 3 and
                 all(c["sha256"] == pm["sha256"] for c in pm["copies_in_uroot"].values()))
    v["movies"] = "PASS" if (
        sc["fresh_manifest_mismatch_count"] == 0 and sc["probe_subset_mismatch_count"] == 0 and
        sc["pak_source_matches"] and sc["ucas_source_matches"] and
        sc["fresh_file_count"] == sc["committed_summary_file_count"] == 85 and
        sc["fresh_total_bytes"] == 484012981 and
        pm["mismatch_count"] == 0 and pm["output_parse_mismatch_count"] == 0 and
        pm["duplicate_fail_count"] == 0 and all(pm["summary_checks"].values()) and
        pm["fresh_input_matches"] == 85 and pm["outputs_checked"] == 85 and
        pm["loose_manifest_matches"] == 85 and copies_ok
    ) else "MISMATCH"
    n["movies"] = (
        "85 originals freshly carved from original pak (%d B; original resolutions %s) match extracted_manifest and "
        "prepared inputs 85/85; 85 prepared outputs (%d B) match manifest sha/bytes and parse as 1280x720 H.264 "
        "High@L4.0 faststart with matching frame counts/audio presence; pack_digest %s; 3/3 in-package manifest "
        "copies %s; policy note: 1280x720 is a declared uniform720 transcode; in-tree p95/p93 manifest copies are "
        "stale %s (%s B)" % (
            sc["fresh_total_bytes"], sc["fresh_resolutions"], pm["output_total_bytes"],
            pm["pack_digest_recomputed"][:16], pm["sha256"][:16],
            (pm["copies_in_trees"].get("p95tip") or {}).get("sha256", "n/a")[:16],
            (pm["copies_in_trees"].get("p95tip") or {}).get("bytes")))

    f = sec["fonts"]
    v["fonts"] = "PASS" if (
        f["fragment"]["mismatch_count"] == 0 and not f["fragment"]["extra_paths"] and
        f["inventory"]["mismatch_count"] == 0 and
        f["atlas_manifest"]["pages_ok"] == f["atlas_manifest"]["pages"] == 47 and
        f["atlas_manifest"]["page_files_match_manifest"] and f["atlas_manifest"]["summary_match"] and
        f["atlas_manifest"]["bundle_entry_matches"] and
        f["coverage"]["checks"].get("all_ok") is True and
        f["font_manifest"]["faces"] == 17 and f["font_manifest"]["face_asset_paths_match_fragment"] and
        f["atlas_fragment"]["texture_paths_match_pages"]
    ) else "MISMATCH"
    cov = f["coverage"]["checks"]
    n["fonts"] = (
        "17/17 bundle fonts match font_fragment and original font_inventory sha/font_bytes; 47/47 atlas pages "
        "1,048,576 B each (%d B total) match atlas manifest + atlas_fragment; %d baked / %d unbaked faces; "
        "coverage %d/%d required resolutions, %d glyph records, %d kerning pairs, 0 unexplained misses" % (
            f["atlas_manifest"]["page_bytes_verified"], cov.get("faces_baked", -1),
            cov.get("faces_unbaked", -1), cov.get("resolved", -1), cov.get("required_resolutions", -1),
            cov.get("glyph_records", -1), cov.get("kerning_pairs", -1)))

    u = sec["ui"]
    b = u["bundle"]
    rr = b["reference_integrity_report"]
    v["ui"] = "PASS" if (
        u["index"]["all_package_widgets_parse"] and u["index"]["packages"] == 101 and
        u["index"]["actual_widget_json_files"] == 101 and
        b["entry_hash_ok"] and b["p95_reference_matches_bundle_raw"] and
        b["package_names_match_index"] and b["screens_match_screen_order"] and
        not b["localization_unresolved_keys"] and
        b["ui_texture_index"]["resolved_to_manifest"] == 93 and
        b["ui_texture_index"]["covers_bundle_textures"] and
        rr["missing_runtime_assets"] == 0 and rr["unexplained_unresolved_refs"] == 0 and
        rr["bundle_artifact_sha_matches"] and
        rr["external_dataset_refs"] == b["external_datasets_count"] and
        b["asset_refs"]["sounds"]["resolved"] == 10 and b["asset_refs"]["widgets"]["resolved"] == 23
    ) else "MISMATCH"
    n["ui"] = (
        "101 layout packages == 101 widget JSON files (all parse) == 101 widgets in inventory; 17 screens; "
        "bundle data/ui/layouts raw %d B %s matches manifest, p95 runtime bundle and ui_fragment; 91 localization "
        "text keys all resolve; 93/93 layout texture refs resolved via ui_texture_index pack_path; sounds 10/10, "
        "widgets 23/23; bundle reference_integrity reports 0 missing runtime assets, 0 unexplained (resolved 124, "
        "external_dataset 9, not_converted 16, runtime_owned 4, engine_internal 1); observed provenance note: the "
        "9 external_dataset sha pins (build-time analysis/gameplay/extracted/* inputs) match %d/9 current "
        "p95/p93/repo copies and are not shipped in the package; 2/5 bundle font refs are composite stacks "
        "absent from the manifest; 4 video refs are runtime_owned" % (
            b["raw_size"], b["raw_sha256"][:16], b["external_datasets_sha_ok"]))

    lc = sec["loc_config"]
    L = lc["localization"]
    C = lc["config"]
    idx_ok = all(L["index_checks"].get(k) is True for k in (
        "artifact_path", "artifact_bytes", "artifact_sha256", "artifact_keys", "artifact_languages",
        "artifact_values", "totals_keys", "totals_values", "totals_non_empty", "totals_empty",
        "totals_languages", "totals_characters", "coverage_complete", "validation_all_bool_true"))
    v["localization_config"] = "PASS" if (
        L["entries"] == 1447 and L["values"] == 21705 and L["empty"] == 0 and
        L["missing_lang_values"] == 0 and L["extra_lang_values"] == 0 and L["nfc_violations"] == 0 and
        L["fallback_ok"] and L["bundle_entry_matches_staged"] and idx_ok and
        C["all_datasets_ok"] and C["dataset_count"] == 5 and C["index_sha256"] == C["config_files"]["data/config/index.json"]["sha256"]
    ) else "MISMATCH"
    n["localization_config"] = (
        "localization dg-loc v1: 15 languages, 1,447 keys, 21,705 nonempty values, 0 empty/missing/NFC issues; "
        "bundle strings == staged localization.json %s; config 5/5 datasets match index pins and bundle entries" % L["sha256"][:16])

    g = sec["gameplay"]
    g93 = g["tree_compare"]["p93"]
    g95 = g["tree_compare"]["p95tip"]
    v["gameplay_data"] = "PASS" if (
        g["all_bundle_to_staged_match"] and g["staged_gameplay_files"] == 26 and
        g["bundle_gameplay_entries"] == 25 and g["index_datasets"] == 25 and
        g93["byte_differ"] == 0 and g95["non_allowed_diff_count"] == 0 and g95["byte_differ"] == 25
    ) else "MISMATCH"
    n["gameplay_data"] = (
        "25/25 bundle gameplay entries match staged data/gameplay/*.json (%d files incl. generated index.json, "
        "index 25/25 datasets resolved by sha); data/gameplay 26 files byte-identical to p93 (%d/%d, differ %d); "
        "vs p95 25 of 26 files differ only in provenance/derived pins (%s; allowed %d, non-allowed %d); p95 "
        "gameplay_fragment sha matches bundle 1/25 (its own tree 25/25; p93/5ad3 25/25)" % (
            g["staged_gameplay_files"], g93["byte_identical"], g93["shared"], g93["byte_differ"],
            g95["allowed_diff_path_counts"], g95["allowed_diff_total"], g95["non_allowed_diff_count"]))

    t = sec["tmf"]
    v["textures_models_flipbooks"] = "PASS" if (
        t["textures"]["partition_ok"] and t["textures"]["raw_size_formula"]["bad_count"] == 0 and
        sum(t["textures"]["raw_size_formula"]["unknown"].values()) == 0 and
        not any(t["textures"]["fragment_field_mismatch_counts"].values()) and
        not any(t["flipbooks"]["texture_fragment_field_mismatch_counts"].values()) and
        not t["flipbooks"]["data_mismatches"] and t["flipbooks"]["data_paths_equal"] and
        t["flipbooks"]["texture_paths_equal"] and
        not any(t["atlas_fragment"]["texture_field_mismatch_counts"].values()) and
        not t["atlas_fragment"]["data_mismatches"] and
        not any(t["models"]["field_mismatch_counts"].values()) and
        t["models"]["data_paths_equal"] and t["models"]["raw_paths_equal"] and
        t["models"]["matched"] == 354
    ) else "MISMATCH"
    n["textures_models_flipbooks"] = (
        "1,225 bundle textures = 1,101 texture_fragment + 77 flipbook (64 textures/anim + 13 textures/ui/anim) + "
        "47 font atlas (exact partition); full mip-chain raw_size formula checked %d/%d; models 354/354 (265 data "
        "+ 89 raw glb magic/len ok); flipbooks 152/152 (77 texture + 75 data/anim); all fragment fields match "
        "bundle" % (
            t["textures"]["raw_size_formula"]["ok"], t["textures"]["raw_size_formula"]["checked"]))

    sh = sec["shaders"]
    v["shaders"] = "PASS" if (
        sh["file_count"] == 7 and not sh["manifest"]["missing_files"] and
        not sh["manifest"]["file_mismatches"] and
        all(r["manifest_size_matches"] and r["manifest_sha_matches"] for r in sh["files"]) and
        sh["manifest"]["pins_8cfd506e_matches_crlf_sha"] and
        sh["manifest"]["pins_456d857f_matches_lf_sha"]
    ) else "MISMATCH"
    n["shaders"] = (
        "7/7 assets/shaders/*.sb match p92 shader-manifest sizes/sha (LF manifest %s); declared pin %s is CRLF "
        "variant of the same manifest; shaders are not listed in bundle manifest" % (
            sh["manifest"]["sha256_lf_actual"][:16], "8cfd506e"))

    a = sec["audio"]
    am = a["audio_metadata"]
    payload_mm = {k: val for k, val in a["fragment"]["mismatch_counts"].items() if k != "meta"}
    cat_payload_mm = {k: val for k, val in a["catalog"]["mismatch_counts"].items()
                      if k not in ("meta", "loop")}
    audio_payload_ok = (
        am["cues"] == am["mapped_keys"] == am["matched_to_manifest"] == am["manifest_audio_entries"] == 890 and
        not am["missing_in_manifest"] and not am["extra_in_manifest"] and not am["mismatch_counts"] and
        am["original_looping_true"] == am["manifest_loop_true"] == 37 and
        not payload_mm and not cat_payload_mm and
        a["catalog"]["entries"] == a["cue_manifest"]["assets"] == 890 and
        a["cue_manifest"]["loop_flags"] == a["config_audio_cues"]["loop_flags"] == 33 and
        a["fragment"]["loop_true"] == a["catalog"]["loop_true"] == 33 and
        not a["cue_manifest"]["missing_keys"] and not a["cue_manifest"]["extra_keys"] and
        a["config_audio_cues"]["keys_normalized_equal"] and
        len(a["cue_manifest"]["missing_loop_flags"]) == 4 and
        a["cue_manifest"]["missing_loop_flags"] == a["config_audio_cues"]["loop_missing"]
    )
    if audio_payload_ok:
        v["audio"] = "MISMATCH"
        n["audio"] = (
            "payload/sha/metadata match 890/890 (audio_metadata 890 mapped; 4 footsteps normalized "
            "SE/Footstep/Footstep_* -> audio/se/footstep_*; rounding half-up ms/samples); original audio_metadata "
            "has 37 looping cues and bundle manifest meta.loop has the same 37, but fragment/catalog/"
            "cue_manifest/config ship 33 loop flags; after case-normalizing original-case cue keys (e.g. "
            "se/ExpGauge_Loop, se/SoulAura_Loop) the 4 missing flags are %s; mutation proof: flipping those 4 "
            "flags in fragment reproduces lock x02 %s/%d B exactly (%s)" % (
                a["cue_manifest"]["missing_loop_flags"],
                str((a["fragment_loop_mutation"] or {}).get("mutated_sha256"))[:16],
                (a["fragment_loop_mutation"] or {}).get("mutated_bytes", -1),
                (a["fragment_loop_mutation"] or {}).get("matches_lock_x02")))
    else:
        v["audio"] = "MISMATCH" if (not audio_payload_ok or am["mismatch_counts"] or payload_mm
                                    or cat_payload_mm) else "PASS"
        n["audio"] = "audio metadata mismatch counts: %s; fragment %s; catalog %s; cue missing %s extra %s" % (
            am["mismatch_counts"], a["fragment"]["mismatch_counts"], a["catalog"]["mismatch_counts"],
            a["cue_manifest"]["missing_keys"], a["cue_manifest"]["extra_keys"])

    bl = sec["bundle_lock"]
    v["bundle_lock"] = "MISMATCH" if bl["fragments_mismatch_p95_count"] else "PASS"
    n["bundle_lock"] = (
        "manifest sha/size/entries match lock; 10/10 packs, 85/85 loose, totals ok; fragment file hash mismatches "
        "in p95 tree: %s (x02 lock %s/%d B vs actual %s/%d B; x05 lock %s vs p95 %s, matches p93/5ad3 %s)" % (
            bl["fragments_mismatch_p95_ids"],
            str(next((x["lock_sha256"] for x in bl["fragments"] if x["id"] == "x02"), ""))[:16],
            next((x["lock_bytes"] for x in bl["fragments"] if x["id"] == "x02"), -1),
            str(next(((x.get("p95") or {}).get("sha256") for x in bl["fragments"] if x["id"] == "x02"), ""))[:16],
            next(((x.get("p95") or {}).get("bytes") or -1) for x in bl["fragments"] if x["id"] == "x02"),
            str(next((x["lock_sha256"] for x in bl["fragments"] if x["id"] == "x05"), ""))[:16],
            str(next(((x.get("p95") or {}).get("sha256") for x in bl["fragments"] if x["id"] == "x05"), ""))[:16],
            str(next(((x.get("p93") or {}).get("sha256") for x in bl["fragments"] if x["id"] == "x05"), ""))[:16]))

    fr = sec["fragments"]
    v["fragment_chain"] = "PASS" if (
        fr["coverage_exact"] and fr["total_field_mismatch_count"] == 0 and fr["union_paths"] == 2681
    ) else "MISMATCH"
    mm_by_frag = {r["id"]: r.get("field_mismatch_counts", {}) for r in fr["fragments"]
                  if r.get("field_mismatch_counts")}
    n["fragment_chain"] = (
        "12 lock fragments cover 2,681/2,681 bundle entries exactly (0 missing, 0 extra, 0 duplicate); field "
        "mismatches %d confined to %s (x02 meta.loop 4 + x05 sha256 24; x01/x03/x04/x07-x11 and x06's metadata "
        "fields agree); lock file-hash mismatches in p95 tree: %s; x06 story fragment (2 entries) has no "
        "sha256/raw_size field: bundle data/story/scripts matches staged story_bundle.json (%s), data/story/index "
        "has no staged copy (%s)" % (
            fr["total_field_mismatch_count"], mm_by_frag, fr["fragment_file_mismatch_ids"],
            fr["story_check"].get("scripts_match_staged"), fr["story_check"].get("index_match_staged")))

    st = sec["staged"]
    p95c = st["p95tip_compare"]
    p93c = st["p93_compare"]
    v["staged_tree"] = "PASS" if (
        st["file_count"] == 422 and st["total_bytes"] == 2762823233 and
        p93c["data"]["differ_count"] == 0 and p95c["data"]["differ_count"] == 25 and
        p95c["analysis/fonts"]["differ_count"] == 0 and
        p95c["analysis/ui"]["differ_count"] == 0 and
        p95c["analysis/gameplay"]["differ_count"] == 0
    ) else "MISMATCH"
    n["staged_tree"] = (
        "uroot 422 files / %d B; staged data 43 files match p93 (shared %d, differ %d) and differ from p95 in %d "
        "provenance-only gameplay files; analysis/fonts %d files, analysis/ui %d, analysis/gameplay %d, movies %d; "
        "prepared manifest copies: %s" % (
            st["total_bytes"], p93c["data"]["shared"], p93c["data"]["differ_count"],
            p95c["data"]["differ_count"], p95c["analysis/fonts"]["pkg_count"],
            p95c["analysis/ui"]["pkg_count"], p95c["analysis/gameplay"]["pkg_count"],
            p95c["movies"]["pkg_count"], st["prepared_manifest_paths"]))
    return v, n


def build_cross_check(sec):
    o = sec["owner"]
    if not o.get("provided"):
        return {"owner_evidence_provided": False}
    c = {"owner_evidence_provided": True, "owner_schema": o.get("schema"),
         "owner_verdicts": o.get("verdicts")}
    mine_bad = [f["id"] for f in sec["bundle_lock"]["fragments"] if not f["match_p95"]]
    oraw = o.get("lock_fragment_mismatch_ids") or []
    obad = [d.get("id") if isinstance(d, dict) else str(d) for d in oraw]
    c["bundle_lock_mismatch_ids"] = {"agent51": mine_bad, "owner": obad,
                                     "owner_missed": sorted(set(mine_bad) - set(obad))}
    for fid in ("x02", "x05"):
        row = next((f for f in sec["bundle_lock"]["fragments"] if f["id"] == fid), None)
        if row:
            c[fid] = {"lock_sha256": row["lock_sha256"], "lock_bytes": row["lock_bytes"],
                      "p95_sha256": (row.get("p95") or {}).get("sha256"),
                      "p95_bytes": (row.get("p95") or {}).get("bytes"),
                      "p93_sha256": (row.get("p93") or {}).get("sha256"),
                      "src5ad3_sha256": (row.get("src5ad3") or {}).get("sha256"),
                      "match_p95": row["match_p95"], "match_p93": row["match_p93"]}
    c["audio"] = {
        "agent51_original_looping_true": sec["audio"]["audio_metadata"]["original_looping_true"],
        "agent51_manifest_loop_true": sec["audio"]["audio_metadata"]["manifest_loop_true"],
        "agent51_fragment_loop_true": sec["audio"]["fragment"]["loop_true"],
        "agent51_catalog_loop_true": sec["audio"]["catalog"]["loop_true"],
        "agent51_cue_manifest_loop_flags": sec["audio"]["cue_manifest"]["loop_flags"],
        "agent51_config_loop_flags": sec["audio"]["config_audio_cues"]["loop_flags"],
        "agent51_missing_loop_flags": sec["audio"]["cue_manifest"]["missing_loop_flags"],
        "owner_mismatch_count": o["owner_audio"]["fragment_vs_bundle"],
        "owner_mismatch_paths": o["owner_audio"]["mismatch_paths"],
        "missing_flags_agree": sorted(o["owner_audio"]["mismatch_paths"]) == sorted(
            "audio/" + x for x in sec["audio"]["cue_manifest"]["missing_loop_flags"]),
        "mutation_reproduces_x02": (sec["audio"]["fragment_loop_mutation"] or {}).get("matches_lock_x02"),
    }
    pm = sec["movies"]["prepared_manifest"]
    sc = sec["movies"]["source_checks"]
    c["movies"] = {
        "agent51_prepared_manifest_sha256": pm["sha256"],
        "owner_prepared_manifest_sha256": o["owner_movies"]["prepared_manifest_sha256"],
        "agent51_originals_bytes": sc["fresh_total_bytes"],
        "owner_originals_bytes": o["owner_movies"]["originals_total_bytes"],
        "agent51_outputs_bytes": pm["output_total_bytes"],
        "agent51_pack_digest": pm["pack_digest_recomputed"],
        "owner_pack_digest": o["owner_movies"]["pack_digest"],
        "agent51_originals_checked": sc["fresh_file_count"],
        "agent51_outputs_checked": pm["outputs_checked"],
    }
    c["fonts"] = {"agent51_font_fragment_entries": sec["fonts"]["fragment"]["entries"],
                  "owner_font_fragment_entries": o["owner_fonts"]["font_fragment_entries"]}
    c["ui"] = {"agent51_widgets": sec["ui"]["index"]["packages"],
               "owner_widgets": o["owner_ui"]["widget_inventory_widgets"]}
    c["shaders"] = {"agent51_files": [r["file"] for r in sec["shaders"]["files"]],
                    "owner_files": o["owner_shaders"]}
    gp = sec["pins"]["gameplay_fragment_vs_bundle"]
    c["gameplay_p95_fragment"] = {
        "p95_sha_matches_bundle": (gp.get("p95tip") or {}).get("sha_matches_bundle"),
        "p93_sha_matches_bundle": (gp.get("p93") or {}).get("sha_matches_bundle"),
        "src5ad3_sha_matches_bundle": (gp.get("src5ad3") or {}).get("sha_matches_bundle"),
        "owner_claim": "p95 gameplay fragment has 1/25 match vs bundled 5ad3/package data",
    }
    fr = sec["fragments"]
    c["fragment_claim_correction"] = {
        "owner_claim": "path/type/format/sha256/raw_size match for 2,681/2,681",
        "agent51_fields_checked": "fields present in each fragment (codec 'auto' skipped; x06 story fragment has no sha256/raw_size)",
        "agent51_entries_without_sha256": fr["entries_without_sha256"],
        "agent51_entries_without_sha256_fragment_ids": [
            r["id"] for r in fr["fragments"] if r.get("fields_present_counts") and
            r["fields_present_counts"].get("sha256", 0) != r.get("entries")],
        "agent51_field_mismatch_count": fr["total_field_mismatch_count"],
        "story_scripts_match_staged": fr["story_check"].get("scripts_match_staged"),
        "story_index_staged_exists": fr["story_check"].get("staged_story_index_exists"),
    }
    c["owner_corrections"] = [
        {"item": "bundle lock fragments",
         "owner": "only x02 flagged as lock fragment hash mismatch",
         "agent51": "x02 AND x05 mismatch in p95tip; x05 lock d1ce65b0/9607 B equals p93 and src5ad3 fragments "
                    "(25/25 bundle gameplay shas), while p95tip fragment 75ca8457/9607 B has 24/25 sha256 fields "
                    "regenerated from p95tip's provenance-churned gameplay JSONs",
         "status": "new finding missed by owner"},
        {"item": "fragment chain field comparison",
         "owner": "path/type/format/sha256/raw_size match for 2,681/2,681",
         "agent51": "coverage is 2,681/2,681 exact, but x06 story fragment (2 entries) carries no sha256/raw_size "
                    "fields; x05 sha256 differs on 24/25 entries; x02 meta.loop differs on 4; total field "
                    "mismatches 28, all confined to x02/x05",
         "status": "correction"},
        {"item": "audio loop flags",
         "owner": "4 SE meta.loop mismatches; x02 lock reproduced exactly by flipping 4 flags",
         "agent51": "confirmed: original audio_metadata and bundle manifest have 37 loops; fragment, catalog, "
                    "cue_manifest and config audio_cues have 33 flags; 2 of the 33 are original-case keys "
                    "(se/ExpGauge_Loop, se/SoulAura_Loop) that normalize to manifest loops; the 4 missing are "
                    "eve_end09_se_noise, footstep_outside, t_prerender_painful, texttype_soul; flipping the 4 "
                    "in the fragment reproduces lock x02 002a1f52/509100 B byte-exactly",
         "status": "confirmed with root cause detail"},
    ]
    return c


def main(argv=None):
    ap = argparse.ArgumentParser(description="Independent P11-E asset-family audit (agent-51 helper)")
    ap.add_argument("--uroot", required=True, help="extracted package root (contains assets/, data/, analysis/, movies/)")
    ap.add_argument("--original", default=r"C:\dgps4-cache\original", help="original game cache root")
    ap.add_argument("--p95", required=True, help="p95 tip tree (a520f1f1)")
    ap.add_argument("--p93", required=True, help="p93 tree (d8d0a25f)")
    ap.add_argument("--src5ad3", required=True, help="build commit tree (5ad3c14a)")
    ap.add_argument("--repo", required=True, help="repo clone (branch agent-51/help-par11)")
    ap.add_argument("--carve-dir", default=r"C:\dgps4-cache\analysis\video", help="fresh original movie carve output dir")
    ap.add_argument("--owner-p11e", default="", help="optional owner p11e.json for cross-check")
    ap.add_argument("--out", required=True, help="evidence JSON output path")
    args = ap.parse_args(argv)
    t0 = time.time()
    man_path = Path(args.uroot) / "assets/manifest.json"
    man = load_json(man_path)
    print("[p11e] manifest %s %d B sha256=%s entries=%d" % (
        man_path, man_path.stat().st_size, sha256_file(man_path), len(man["entries"])), flush=True)

    sec = {}

    def step(name, fn, *a):
        t = time.time()
        print("[p11e] %s ..." % name, flush=True)
        r = fn(*a)
        r["_elapsed_s"] = round(time.time() - t, 2)
        print("[p11e] %s done %.1fs" % (name, time.time() - t), flush=True)
        return r

    sec["original"] = step("original", section_original, args)
    sec["packs"] = step("packs", section_packs, args.uroot, man)
    sec["staged"] = step("staged", section_staged, args, man, sec["packs"].pop("pack_sha_by_rel"), sec["packs"])
    sec["packs"].pop("entries", None)
    sec["movies"] = step("movies", section_movies, args, man, sec["packs"])
    sec["audio"] = step("audio", section_audio, args, man, args.uroot)
    sec["fonts"] = step("fonts", section_fonts, args, man, args.uroot, sec["staged"])
    sec["ui"] = step("ui", section_ui, args, man, args.uroot, sec["staged"])
    sec["loc_config"] = step("loc_config", section_loc_config, args, man, args.uroot)
    sec["gameplay"] = step("gameplay", section_gameplay, args, man, args.uroot)
    sec["tmf"] = step("tmf", section_tmf, args, man, args.uroot)
    sec["shaders"] = step("shaders", section_shaders, args, man, args.uroot)
    sec["bundle_lock"] = step("bundle_lock", section_bundle_lock, args, man, args.uroot, sec["packs"], sec["staged"])
    sec["fragments"] = step("fragments", section_fragments, args, man, args.uroot)
    sec["pins"] = step("pins", section_pins, args, man)
    sec["owner"] = section_owner(args)

    verdicts, notes = build_verdicts(sec)
    cross = build_cross_check(sec)

    # Trim fresh video records to essentials for the committed evidence file.
    for rec in sec["movies"].get("fresh_videos", []):
        rec.pop("mp4", None)

    summary = {
        "manifest": {"path": "assets/manifest.json", "bytes": man_path.stat().st_size,
                     "sha256": sha256_file(man_path), "entries": len(man["entries"]),
                     "packs": len(man["packs"])},
        "original_cache": sec["original"]["key_files"],
        "packs": {"all_ok": sec["packs"]["all_packs_ok"],
                  "packed_verified": sec["packs"]["packed_verified"],
                  "loose_verified": sec["packs"]["loose_verified"],
                  "total_bytes_verified": sec["packs"]["payload_raw_bytes_sum"]},
        "staged": {"files": sec["staged"]["file_count"], "bytes": sec["staged"]["total_bytes"]},
        "movies": {"originals": sec["movies"]["source_checks"]["fresh_file_count"],
                   "original_bytes": sec["movies"]["source_checks"]["fresh_total_bytes"],
                   "outputs": sec["movies"]["prepared_manifest"]["outputs_checked"],
                   "output_bytes": sec["movies"]["prepared_manifest"]["output_total_bytes"],
                   "prepared_manifest_sha256": sec["movies"]["prepared_manifest"]["sha256"],
                   "pack_digest": sec["movies"]["prepared_manifest"]["pack_digest_recomputed"]},
        "audio": {"original_looping_true": sec["audio"]["audio_metadata"]["original_looping_true"],
                  "manifest_loop_true": sec["audio"]["audio_metadata"]["manifest_loop_true"],
                  "fragment_loop_true": sec["audio"]["fragment"]["loop_true"],
                  "catalog_loop_true": sec["audio"]["catalog"]["loop_true"],
                  "cue_manifest_loop_flags": sec["audio"]["cue_manifest"]["loop_flags"],
                  "config_loop_flags": sec["audio"]["config_audio_cues"]["loop_flags"],
                  "missing_loop_flags": sec["audio"]["cue_manifest"]["missing_loop_flags"],
                  "mutation_matches_x02": (sec["audio"]["fragment_loop_mutation"] or {}).get("matches_lock_x02")},
        "fonts": {"fragment_entries": sec["fonts"]["fragment"]["entries"],
                  "atlas_pages_ok": sec["fonts"]["atlas_manifest"]["pages_ok"],
                  "atlas_page_bytes": sec["fonts"]["atlas_manifest"]["page_bytes_verified"]},
        "ui": {"packages": sec["ui"]["index"]["packages"],
               "widget_files": sec["ui"]["index"]["actual_widget_json_files"],
               "screens": sec["ui"]["bundle"]["screens"],
               "bundle_raw_sha256": sec["ui"]["bundle"]["raw_sha256"]},
        "localization": {"entries": sec["loc_config"]["localization"]["entries"],
                         "languages": sec["loc_config"]["localization"]["language_count"],
                         "sha256": sec["loc_config"]["localization"]["sha256"]},
        "gameplay": {"staged_files": sec["gameplay"]["staged_gameplay_files"],
                     "bundle_entries": sec["gameplay"]["bundle_gameplay_entries"],
                     "p95_byte_differ": sec["gameplay"]["tree_compare"]["p95tip"]["byte_differ"],
                     "p95_non_allowed_diffs": sec["gameplay"]["tree_compare"]["p95tip"]["non_allowed_diff_count"]},
        "textures": {"bundle_texture_entries": sec["tmf"]["textures"]["manifest_texture_entries"],
                     "texture_fragment_entries": sec["tmf"]["textures"]["fragment_entries"],
                     "raw_size_formula_ok": sec["tmf"]["textures"]["raw_size_formula"]["ok"],
                     "raw_size_formula_checked": sec["tmf"]["textures"]["raw_size_formula"]["checked"]},
        "models": {"fragment_entries": sec["tmf"]["models"]["entries"],
                   "matched": sec["tmf"]["models"]["matched"]},
        "flipbooks": {"fragment_entries": sec["tmf"]["flipbooks"]["entries"]},
        "shaders": {"files": sec["shaders"]["file_count"],
                    "manifest_lf_sha256": sec["shaders"]["manifest"]["sha256_lf_actual"],
                    "manifest_crlf_sha256": sec["shaders"]["manifest"]["sha256_crlf_normalized"]},
        "bundle_lock": {"fragments_mismatch_ids": sec["bundle_lock"]["fragments_mismatch_p95_ids"],
                        "manifest_ok": sec["bundle_lock"]["manifest"]["ok"],
                        "packs_all_ok": sec["bundle_lock"]["packs_all_ok"],
                        "totals_all_ok": sec["bundle_lock"]["totals_all_ok"]},
        "fragments": {"union_paths": sec["fragments"]["union_paths"],
                      "coverage_exact": sec["fragments"]["coverage_exact"],
                      "field_mismatch_count": sec["fragments"]["total_field_mismatch_count"],
                      "entries_without_sha256": sec["fragments"]["entries_without_sha256"]},
    }

    evidence = {
        "schema": SCHEMA,
        "task": "par11",
        "row": "P11-E",
        "title": "Independent asset-family sample audit (agent-51 helper)",
        "agent": 51,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "inputs": {
            "uroot": str(Path(args.uroot).resolve()),
            "original": str(Path(args.original).resolve()),
            "p95": str(Path(args.p95).resolve()),
            "p93": str(Path(args.p93).resolve()),
            "src5ad3": str(Path(args.src5ad3).resolve()),
            "repo": str(Path(args.repo).resolve()),
            "carve_dir": str(Path(args.carve_dir).resolve()),
            "owner_p11e": str(args.owner_p11e) if args.owner_p11e else None,
        },
        "verdicts": verdicts,
        "verdict_notes": notes,
        "cross_check_owner": cross,
        "summary": summary,
        "sections": sec,
        "elapsed_seconds": round(time.time() - t0, 2),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(evidence, fh, indent=1, ensure_ascii=False, sort_keys=False)
        fh.write("\n")
    print("[p11e] wrote %s (%d B) in %.1fs" % (out_path, out_path.stat().st_size, time.time() - t0), flush=True)
    for k in sorted(verdicts):
        print("[p11e] verdict %-28s %s" % (k, verdicts[k]), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
