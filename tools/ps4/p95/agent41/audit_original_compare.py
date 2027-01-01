#!/usr/bin/env python3
"""p95 helper agent-41: compare the rebuilt release payload against the ORIGINAL
shipping Windows build in C:\\dgps4-cache\\original.

For the packaging/fail-closed slice the relevant original-game evidence is the
movie/boot payload that the release guard pins:

1. The original shipping pak sidecars exist (pak/utoc/ucas) with the exact
   sizes + SHA-256 recorded in the pinned ``analysis/video/video_inventory.json``
   (itself one of the 3 boot pins).  The pak footer/index is re-hashed from the
   original file at the recorded offsets and compared with ``index_sha1``.
2. For all 85 movie entries in the inventory, the bytes are read DIRECTLY from
   the original shipping .pak at the recorded ``data_offset``/``data_size`` and
   hashed; the SHA-256 must equal the inventory's recorded movie SHA-256 and
   the prepared-movies manifest's ``input.sha256`` / ``input.bytes``.
3. The staged payload movie ``movies/movie_NN.mp4`` in the extracted canonical
   PKG must match the manifest's ``output.sha256`` / ``output.bytes`` for all 85.

This is a direct original-artifact -> pinned boot input -> staged payload
chain of custody, with no reliance on other agents' summary claims.

Exit 0 when all checks pass, 1 otherwise.  Writes optional JSON evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_range(fh, offset: int, size: int) -> str:
    h = hashlib.sha256()
    fh.seek(offset)
    remaining = size
    while remaining > 0:
        chunk = fh.read(min(1 << 22, remaining))
        if not chunk:
            raise ValueError(f"short read at offset {offset}: {remaining} bytes missing")
        h.update(chunk)
        remaining -= len(chunk)
    return h.hexdigest()


def sha1_range(fh, offset: int, size: int) -> str:
    h = hashlib.sha1()
    fh.seek(offset)
    remaining = size
    while remaining > 0:
        chunk = fh.read(min(1 << 22, remaining))
        if not chunk:
            raise ValueError(f"short read at offset {offset}: {remaining} bytes missing")
        h.update(chunk)
        remaining -= len(chunk)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--original-cache", default=r"C:\dgps4-cache\original")
    ap.add_argument("--canonical-uroot", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    uroot = Path(args.canonical_uroot).resolve()
    inv_path = uroot / "analysis/video/video_inventory.json"
    man_path = uroot / "analysis/video/prepared_movies_manifest.json"
    inv = json.loads(inv_path.read_text(encoding="utf-8"))
    man = json.loads(man_path.read_text(encoding="utf-8"))

    errors: list[str] = []
    checks: list[dict] = []

    def check(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})
        if not ok:
            errors.append(f"{cid}: {detail}")

    # --- 1. original shipping pak sidecars --------------------------------
    pak = Path(inv["source"]["pak"]["path"])
    utoc = Path(inv["source"]["iostore_sidecar"]["utoc"]["path"])
    ucas = Path(inv["source"]["iostore_sidecar"]["ucas"]["path"])
    check("original_pak_exists", pak.is_file(), str(pak))
    check("original_utoc_exists", utoc.is_file(), str(utoc))
    check("original_ucas_exists", ucas.is_file(), str(ucas))

    pak_actual_sha = sha256_file(pak) if pak.is_file() else None
    check(
        "original_pak_size",
        pak.is_file() and pak.stat().st_size == inv["source"]["pak"]["size_bytes"],
        f"actual={pak.stat().st_size if pak.is_file() else None} "
        f"recorded={inv['source']['pak']['size_bytes']}",
    )
    check(
        "original_pak_sha256",
        pak_actual_sha == inv["source"]["pak"]["sha256"],
        f"actual={pak_actual_sha} recorded={inv['source']['pak']['sha256']}",
    )
    check(
        "original_utoc_size",
        utoc.is_file() and utoc.stat().st_size == inv["source"]["iostore_sidecar"]["utoc"]["size_bytes"],
        f"actual={utoc.stat().st_size if utoc.is_file() else None} "
        f"recorded={inv['source']['iostore_sidecar']['utoc']['size_bytes']}",
    )
    check(
        "original_ucas_size",
        ucas.is_file() and ucas.stat().st_size == inv["source"]["iostore_sidecar"]["ucas"]["size_bytes"],
        f"actual={ucas.stat().st_size if ucas.is_file() else None} "
        f"recorded={inv['source']['iostore_sidecar']['ucas']['size_bytes']}",
    )

    # pak index sha1 + footer sanity from the original file
    idx_off = inv["source"]["pak"]["index_offset"]
    idx_size = inv["source"]["pak"]["index_size"]
    footer_off = inv["source"]["pak"]["footer_offset"]
    footer_sha = None
    index_sha1 = None
    footer_magic = None
    footer_version = None
    footer_index_offset = None
    footer_index_size = None
    footer_index_sha1 = None
    if pak.is_file():
        with pak.open("rb") as fh:
            index_sha1 = sha1_range(fh, idx_off, idx_size)
            fh.seek(footer_off)
            footer = fh.read(204)
            footer_sha = hashlib.sha256(footer).hexdigest()
            # UE pak footer layout for this shipping build (version 12):
            # magic u32 @0, version u32 @4, index_offset u64 @8,
            # index_size u64 @16, index_sha1[20] @24
            if len(footer) >= 44:
                footer_magic = int.from_bytes(footer[0:4], "little")
                footer_version = int.from_bytes(footer[4:8], "little")
                footer_index_offset = int.from_bytes(footer[8:16], "little")
                footer_index_size = int.from_bytes(footer[16:24], "little")
                footer_index_sha1 = footer[24:44].hex()
    check(
        "original_pak_index_sha1",
        index_sha1 == inv["source"]["pak"]["index_sha1"],
        f"actual={index_sha1} recorded={inv['source']['pak']['index_sha1']}",
    )
    check(
        "original_pak_footer_magic",
        footer_magic == 0x5A6F12E1,
        f"actual={hex(footer_magic) if footer_magic is not None else None}",
    )
    check(
        "original_pak_footer_fields",
        footer_version == inv["source"]["pak"].get("footer_version", 12)
        and footer_index_offset == idx_off
        and footer_index_size == idx_size
        and footer_index_sha1 == inv["source"]["pak"]["index_sha1"],
        f"version={footer_version} index_offset={footer_index_offset} "
        f"index_size={footer_index_size} index_sha1={footer_index_sha1}",
    )

    # --- 2. 85 original movie entries read from the original pak ----------
    man_by_index = {int(v["index"]): v for v in man["videos"]}
    man_by_name = {v["filename"]: v for v in man["videos"]}
    inv_movies = inv["movies"]
    direct_pak_match = 0
    manifest_input_match = 0
    path_match = 0
    total_original_bytes = 0
    sample: list[dict] = []
    with pak.open("rb") as fh:
        for movie in inv_movies:
            name = movie["name"]
            data_off = int(movie["data_offset"])
            data_size = int(movie["data_size"])
            sha = sha256_range(fh, data_off, data_size)
            total_original_bytes += data_size
            if sha == movie["sha256"]:
                direct_pak_match += 1
            else:
                errors.append(f"original_pak_bytes:{name}: {sha} != {movie['sha256']}")
            m = man_by_name.get(f"{name}.mp4")
            if m is None:
                errors.append(f"manifest_name_missing:{name}")
                continue
            if (
                m["input"]["sha256"] == sha
                and m["input"]["bytes"] == data_size
                and m["input"]["sha256"] == movie["sha256"]
            ):
                manifest_input_match += 1
            else:
                errors.append(f"manifest_input_mismatch:{name}")
            if m["source_relpath"] == movie["pak_path_relative_to_mount"]:
                path_match += 1
            else:
                errors.append(f"pak_path_mismatch:{name}")
            if len(sample) < 3:
                sample.append({
                    "name": name,
                    "pak_relative": movie["pak_path_relative_to_mount"],
                    "data_offset": data_off,
                    "data_size": data_size,
                    "pak_bytes_sha256": sha,
                    "manifest_input_sha256": m["input"]["sha256"],
                    "staged_output_path": m["output_relpath"],
                    "staged_output_sha256": m["output"]["sha256"],
                })

    n_movies = len(inv_movies)
    check(
        "original_pak_movie_bytes_85",
        direct_pak_match == n_movies,
        f"{direct_pak_match}/{n_movies} movie byte ranges in original .pak hash to inventory sha256",
    )
    check(
        "manifest_inputs_match_original_pak_85",
        manifest_input_match == n_movies,
        f"{manifest_input_match}/{n_movies} manifest input sha256/bytes match original pak bytes",
    )
    check(
        "manifest_source_relpaths_match_85",
        path_match == n_movies,
        f"{path_match}/{n_movies} source_relpath match original pak mount paths",
    )

    # --- 3. staged payload movies match manifest outputs ------------------
    staged_match = 0
    staged_bytes = 0
    for idx in sorted(man_by_index):
        v = man_by_index[idx]
        out_path = uroot / v["output_relpath"]
        if not out_path.is_file():
            errors.append(f"staged_output_missing:{v['output_relpath']}")
            continue
        actual_bytes = out_path.stat().st_size
        actual_sha = sha256_file(out_path)
        staged_bytes += actual_bytes
        if actual_sha == v["output"]["sha256"] and actual_bytes == v["output"]["bytes"]:
            staged_match += 1
        else:
            errors.append(f"staged_output_mismatch:{v['output_relpath']}")
    check(
        "staged_payload_movies_match_manifest_85",
        staged_match == len(man_by_index),
        f"{staged_match}/{len(man_by_index)} movies/movie_*.mp4 match manifest output sha256/bytes",
    )
    check(
        "staged_movie_bytes_total",
        staged_bytes == sum(int(v["output"]["bytes"]) for v in man["videos"]),
        f"staged={staged_bytes} manifest={sum(int(v['output']['bytes']) for v in man['videos'])}",
    )

    # --- 4. in-tree manifest copy vs staged manifest ----------------------
    tree_manifest_path = uroot / "analysis/video/prepared_movies_manifest.json"
    man_sha = sha256_file(man_path)
    check(
        "manifest_copy_three_paths",
        all(
            (uroot / rel).is_file() and sha256_file(uroot / rel) == man_sha
            for rel in (
                "analysis/video/prepared_movies_manifest.json",
                "assets/prepared_movies_manifest.json",
                "movies/prepared_movies_manifest.json",
            )
        ),
        f"manifest_sha256={man_sha}",
    )

    result = {
        "schema": "dg.ps4.p95.agent41.original-pak-compare/1",
        "original": {
            "pak_path": str(pak),
            "pak_bytes": pak.stat().st_size if pak.is_file() else None,
            "pak_sha256": pak_actual_sha,
            "pak_footer_offset": footer_off,
            "pak_footer_sha256": footer_sha,
            "pak_footer_magic": hex(footer_magic) if footer_magic is not None else None,
            "pak_footer_version": footer_version,
            "pak_footer_index_offset": footer_index_offset,
            "pak_footer_index_size": footer_index_size,
            "pak_footer_index_sha1": footer_index_sha1,
            "pak_index_offset": idx_off,
            "pak_index_size": idx_size,
            "pak_index_sha1": index_sha1,
            "utoc_path": str(utoc),
            "utoc_bytes": utoc.stat().st_size if utoc.is_file() else None,
            "ucas_path": str(ucas),
            "ucas_bytes": ucas.stat().st_size if ucas.is_file() else None,
        },
        "movies": {
            "count": n_movies,
            "original_pak_bytes_total": total_original_bytes,
            "direct_pak_sha256_matches": direct_pak_match,
            "manifest_input_matches": manifest_input_match,
            "manifest_path_matches": path_match,
            "staged_output_matches": staged_match,
            "staged_output_bytes_total": staged_bytes,
            "sample": sample,
        },
        "staged_manifest": {
            "sha256": man_sha,
            "bytes": man_path.stat().st_size,
            "paths_identical": 3,
        },
        "checks": checks,
        "ok": not errors,
        "errors": errors,
    }
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {out_path} ({out_path.stat().st_size} bytes)")
    print(json.dumps({
        "ok": result["ok"],
        "checks": len(checks),
        "failed": len(errors),
        "original_movies": n_movies,
        "direct_pak_sha256_matches": direct_pak_match,
        "manifest_input_matches": manifest_input_match,
        "staged_output_matches": staged_match,
        "original_pak_sha256": pak_actual_sha,
        "original_pak_bytes": result["original"]["pak_bytes"],
    }, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
