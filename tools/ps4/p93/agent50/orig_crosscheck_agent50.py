#!/usr/bin/env python3
"""agent-50 p93: cross-check packaged runtime metadata (official c1d9a22a boot pins)
against the original Windows game cache on agent-14.

Reads the three packaged boot-pin JSONs (blueprint_probe.json f65d1295,
title.json f393fbe3, video_inventory.json a706f8b9) plus the shipped uniform720
prepared_movies_manifest.json (370f53cf) and checks provenance against the
original cooked files under C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK.
No original game payload is copied or committed; only counts/hashes.
"""
from __future__ import annotations

import hashlib
import json
import mmap
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load(name: str):
    with open(os.path.join(HERE, name), "r", encoding="utf-8") as f:
        return json.load(f)


def find_bytes(buf: bytes, needle: bytes) -> int:
    i = buf.find(needle)
    return i


def main() -> int:
    root = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK"
    paths = {
        "exe": os.path.join(root, "Binaries", "Win64", "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"),
        "pak": os.path.join(root, "Content", "Paks", "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"),
        "utoc": os.path.join(root, "Content", "Paks", "PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"),
        "ucas": os.path.join(root, "Content", "Paks", "PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"),
    }
    out = {
        "schema": "dgps4.p93.agent50.original-crosscheck/1",
        "original_root": root,
        "original_files": {},
        "inputs": {},
    }
    for k, p in paths.items():
        out["original_files"][k] = {
            "path": p,
            "exists": os.path.isfile(p),
            "bytes": os.path.getsize(p) if os.path.isfile(p) else None,
            "sha256": sha256_file(p) if os.path.isfile(p) else None,
        }

    bp = load("blueprint_probe.json")
    title = load("title.json")
    vi = load("video_inventory.json")
    pm = load("prepared_movies_manifest.json")
    out["inputs"] = {
        "blueprint_probe": {"bytes": os.path.getsize(os.path.join(HERE, "blueprint_probe.json")),
                            "sha256": sha256_file(os.path.join(HERE, "blueprint_probe.json")),
                            "packages_scanned": bp.get("packages_scanned"), "packages_ok": bp.get("packages_ok"),
                            "blueprint_classes": bp.get("blueprint_classes"), "entries": len(bp.get("entries", []))},
        "title": {"bytes": os.path.getsize(os.path.join(HERE, "title.json")),
                  "sha256": sha256_file(os.path.join(HERE, "title.json")),
                  "assetCount": title.get("assetCount"), "assets": [a.get("name") for a in title.get("assets", [])]},
        "video_inventory": {"bytes": os.path.getsize(os.path.join(HERE, "video_inventory.json")),
                            "sha256": sha256_file(os.path.join(HERE, "video_inventory.json")),
                            "movie_count": len(vi.get("movies", [])),
                            "summary_movie_count": vi.get("summary", {}).get("movie_count")},
        "prepared_movies_manifest": {"bytes": os.path.getsize(os.path.join(HERE, "prepared_movies_manifest.json")),
                                     "sha256": sha256_file(os.path.join(HERE, "prepared_movies_manifest.json")),
                                     "videos": len(pm.get("videos", []))},
    }

    # Original file identity vs what the packaged inventory records.
    src_pak = (vi.get("source") or {}).get("pak") or {}
    out["pak_identity_match"] = {
        "recorded_size": src_pak.get("size_bytes"),
        "original_size": out["original_files"]["pak"]["bytes"],
        "recorded_sha256": src_pak.get("sha256"),
        "original_sha256": out["original_files"]["pak"]["sha256"],
        "size_match": src_pak.get("size_bytes") == out["original_files"]["pak"]["bytes"],
        "sha256_match": src_pak.get("sha256") == out["original_files"]["pak"]["sha256"],
    }

    # Blueprint names in original IoStore toc. The original .utoc stores bare
    # object names (no /Game/ prefix), e.g. "WB_Boot" + ".uasset"; check the
    # bare object basename and also record that full /Game/ package paths are
    # not stored verbatim in the utoc.
    utoc_path = paths["utoc"]
    with open(utoc_path, "rb") as f:
        utoc = f.read()
    entries = bp.get("entries", [])
    pkg_hits = 0
    asset_hits = 0
    bare_hits = 0
    bare_asset_hits = 0
    misses = []
    for e in entries:
        pkg = str(e.get("package", "")).encode("utf-8", "replace")
        asset = str(e.get("asset", "")).encode("utf-8", "replace")
        bare = str(e.get("package", "")).rsplit("/", 1)[-1].encode("utf-8", "replace")
        hp = bool(pkg) and utoc.find(pkg) >= 0
        ha = bool(asset) and utoc.find(asset) >= 0
        hb = bool(bare) and utoc.find(bare) >= 0
        hba = bool(bare) and utoc.find(bare + b".uasset") >= 0
        pkg_hits += int(hp)
        asset_hits += int(ha)
        bare_hits += int(hb)
        bare_asset_hits += int(hba)
        if not hb:
            misses.append({"asset": e.get("asset"), "package": e.get("package")})
    out["blueprint_probe_vs_original_utoc"] = {
        "entries": len(entries),
        "utoc_format_note": "original .utoc stores bare object names (no /Game/ prefix); full package/asset path strings are not stored verbatim",
        "full_package_path_hits_in_utoc": pkg_hits,
        "full_asset_path_hits_in_utoc": asset_hits,
        "bare_object_name_hits_in_utoc": bare_hits,
        "bare_object_name_plus_uasset_hits_in_utoc": bare_asset_hits,
        "entries_hit": len(entries) - len(misses),
        "misses_sample": misses[:10],
    }

    # Title event-script class names in original utoc/ucas.
    title_names = []
    for a in title.get("assets", []):
        if isinstance(a, dict):
            n = a.get("name") or a.get("package") or ""
        else:
            n = str(a)
        title_names.append(n)
    with open(paths["ucas"], "rb") as f:
        ucas_mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            tn = []
            for n in title_names:
                nb = n.encode("utf-8")
                tn.append({"name": n, "in_utoc": utoc.find(nb) >= 0,
                           "in_ucas": ucas_mm.find(nb) >= 0})
        finally:
            ucas_mm.close()
    out["title_assets_vs_original"] = {
        "assets": tn,
        "found_in_utoc": sum(1 for x in tn if x["in_utoc"]),
        "found_in_ucas": sum(1 for x in tn if x["in_ucas"]),
        "total": len(tn),
    }

    # Movie payload names in the original .ucas (the .pak index is compressed;
    # the original .pak identity is verified separately by size+sha256).
    pak = paths["pak"]
    with open(pak, "rb") as f:
        f.seek(int(src_pak.get("index_offset") or 0))
        pak_index = f.read(int(src_pak.get("index_size") or 0))
    movies = vi.get("movies", [])
    mrel = 0
    mnorm = 0
    logo = []
    movie_misses = []
    with open(paths["ucas"], "rb") as f:
        ucas_mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            for m in movies:
                rel = str(m.get("relative_path", ""))
                hr = ucas_mm.find(rel.encode("utf-8")) >= 0
                hn = ucas_mm.find(("Bacchus/Movie/" + rel).encode("utf-8")) >= 0
                mrel += int(hr)
                mnorm += int(hn)
                if m.get("category") == "Logo" or "Logo/" in rel:
                    logo.append({"name": m.get("name"), "relative_path": rel, "in_ucas": hr and hn,
                                 "sha256": m.get("sha256"), "data_size": m.get("data_size")})
                if not (hr and hn):
                    movie_misses.append(rel)
            ucas_paths = sorted(set(x.decode("ascii", "replace")
                                    for x in re.findall(rb"Bacchus/Movie/[A-Za-z0-9_/]+\.mp4", ucas_mm[:])))
        finally:
            ucas_mm.close()
    inv_paths = sorted("Bacchus/Movie/" + str(m.get("relative_path", "")) for m in movies)
    out["movies_vs_original_ucas"] = {
        "movies": len(movies),
        "relative_path_hits_in_ucas": mrel,
        "bacchus_movie_path_hits_in_ucas": mnorm,
        "ucas_bacchus_mp4_path_count": len(ucas_paths),
        "inventory_paths_equal_ucas_path_set": inv_paths == ucas_paths,
        "pak_index_raw_mp4_hits": pak_index.count(b".mp4"),
        "pak_index_note": "original .pak directory index is compressed/oodle; no raw ASCII paths (pak identity proven by sha256/size)",
        "misses_sample": movie_misses[:10],
        "logo_movies": logo,
    }

    # Prepared manifest vs video inventory: 85/85 mapping + identical original input sha256.
    inv_by_rel = {str(m.get("pak_path_relative_to_mount")): m for m in movies}
    matched_rel = 0
    matched_sha = 0
    out_sha = 0
    for v in pm.get("videos", []):
        srel = str(v.get("source_relpath"))
        m = inv_by_rel.get(srel)
        if m is not None:
            matched_rel += 1
            if v.get("input", {}).get("sha256") == m.get("sha256"):
                matched_sha += 1
        if v.get("output", {}).get("sha256"):
            out_sha += 1
    out["prepared_manifest_vs_video_inventory"] = {
        "prepared_videos": len(pm.get("videos", [])),
        "source_relpath_matched_to_inventory": matched_rel,
        "input_sha256_matched_to_original_inventory": matched_sha,
        "output_sha256_present": out_sha,
        "input_bytes": pm.get("summary", {}).get("input_bytes"),
        "output_bytes": pm.get("summary", {}).get("output_bytes"),
        "output_resolutions": pm.get("summary", {}).get("output_resolutions"),
        "policy": pm.get("policy"),
    }

    # Notice text presence in original files (UTF-8 / UTF-16LE) - honest count only.
    heading = "A Request from Hell's Bar"
    notice = {}
    for enc in ("utf-8", "utf-16-le"):
        nb = heading.encode(enc)
        notice[enc] = {
            "in_utoc": utoc.find(nb) >= 0,
            "in_ucas": False,
        }
    with open(paths["ucas"], "rb") as f:
        ucas_mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            for enc in ("utf-8", "utf-16-le"):
                notice[enc]["in_ucas"] = ucas_mm.find(heading.encode(enc)) >= 0
        finally:
            ucas_mm.close()
    out["notice_heading_in_original"] = notice

    print(json.dumps(out, indent=2))
    with open(os.path.join(HERE, "original_crosscheck_agent50.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
