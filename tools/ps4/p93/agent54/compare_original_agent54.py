#!/usr/bin/env python3
"""Original-game comparison for the P93 canonical movie set (agent-54, P93-19).

Proves, from the ORIGINAL Windows shipping build bytes in the local cache
(``C:\\dgps4-cache\\original``), that the 85 movies in the canonical PS4
``prepared_movies_manifest.json`` are byte-for-byte the original game's
``Content/Bacchus/Movie/**.mp4`` payloads stored in the original .pak, and that
the original game container pins match the repo's analysis evidence
(``analysis/video/*.json``, ``analysis/audio/audio_inventory.json``,
``analysis/gameplay/b20_token_evidence.json``).

It reads each of the 85 payloads directly out of the original
``PUKEY_GODDESS_SHOT_TRICK-Windows.pak`` (uncompressed, unencrypted entries at
the offsets recorded by the original pak parser in
``analysis/video/extracted_manifest.json``), validates each 53-byte inline
pak data header (plain method, size, stored SHA-1), and verifies the payload's
SHA-1 against that stored SHA-1 and SHA-256 against the manifest's ``input``
fields.

Run:
  python compare_original_agent54.py \
      --original-root "C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK" \
      --repo "C:\\dgps4-a54\\repo" \
      --manifest "<extracted>/uroot/movies/prepared_movies_manifest.json" \
      --json "<out>/original_game_comparison.json"
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import pathlib
import struct
import sys

SCHEMA = "dgps4.p93.agent54.original-game-comparison/v1"
TASK = "p93"
AGENT = 54

# Pins observed from the local original cache on 2027-01-01 and cross-checked
# against the repo's analysis evidence files (see audit_pins()).
ORIGINAL_PINS = {
    "Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe": {
        "bytes": 151393064,
        "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
    },
    "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak": {
        "bytes": 592471391,
        "sha256": "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb",
    },
    "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas": {
        "bytes": 390163568,
        "sha256": "03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b",
    },
    "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc": {
        "bytes": 849459,
        "sha256": "6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0",
    },
    "Content/Paks/global.ucas": {
        "bytes": 3485872,
        "sha256": "40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412",
    },
    "Content/Paks/global.utoc": {
        "bytes": 842,
        "sha256": "df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada",
    },
}
ORIGINAL_PACKAGE = "PUKEY_GODDESS_SHOT_TRICK"
ORIGINAL_MOVIE_PREFIX = ORIGINAL_PACKAGE + "/Content/Bacchus/Movie/"
MOVIE_COUNT = 85
ORIGINAL_MOVIE_TOTAL_BYTES = 484012981
CANONICAL_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
REPO_VIDEO_MANIFEST_SHA = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
REPO_VIDEO_INVENTORY_SHA = "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"
EXPECTED_CATEGORIES = {"Event": 14, "Fam": 54, "Logo": 3, "Player": 14}


def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, group: str, name: str, ok: bool, detail: str) -> None:
        self.items.append({"group": group, "name": name, "ok": bool(ok),
                           "detail": detail})

    def failed(self) -> list[dict]:
        return [c for c in self.items if not c["ok"]]


def audit_original_files(checks: Checks, root: pathlib.Path) -> dict:
    out = {}
    for rel, pin in ORIGINAL_PINS.items():
        p = root / rel
        if not p.is_file():
            checks.add("original", f"original.file.{rel}", False, f"miss {p}")
            continue
        size = p.stat().st_size
        sha = sha256_file(p)
        out[rel] = {"bytes": size, "sha256": sha}
        checks.add("original", f"original.file.{rel}",
                   size == pin["bytes"] and sha == pin["sha256"],
                   f"bytes={size} (want {pin['bytes']}) sha={sha} (want {pin['sha256']})")
    return out


def audit_repo_pins(checks: Checks, repo: pathlib.Path) -> dict:
    out = {}
    inv_p = repo / "analysis" / "video" / "video_inventory.json"
    ex_p = repo / "analysis" / "video" / "extracted_manifest.json"
    au_p = repo / "analysis" / "audio" / "audio_inventory.json"
    b20_p = repo / "analysis" / "gameplay" / "b20_token_evidence.json"
    inv = json.loads(inv_p.read_text(encoding="utf-8"))
    ex = json.loads(ex_p.read_text(encoding="utf-8"))
    au = json.loads(au_p.read_text(encoding="utf-8"))
    b20 = json.loads(b20_p.read_text(encoding="utf-8"))
    out["sha256"] = {
        "video_inventory": sha256_file(inv_p),
        "extracted_manifest": sha256_file(ex_p),
        "audio_inventory": sha256_file(au_p),
        "b20_token_evidence": sha256_file(b20_p),
    }
    checks.add("repo_pins", "repo.video_inventory.sha_pinned",
               out["sha256"]["video_inventory"] == REPO_VIDEO_INVENTORY_SHA,
               out["sha256"]["video_inventory"])
    checks.add("repo_pins", "repo.extracted_manifest.sha_pinned",
               out["sha256"]["extracted_manifest"] == REPO_VIDEO_MANIFEST_SHA,
               out["sha256"]["extracted_manifest"])
    pak = inv["source"]["pak"]
    checks.add("repo_pins", "repo.video_inventory.pak_pin",
               pak["sha256"] == ORIGINAL_PINS["Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"]["sha256"]
               and pak["size_bytes"] == ORIGINAL_PINS["Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"]["bytes"],
               f"{pak['size_bytes']} {pak['sha256']}")
    cex = au["source"]["containers"]
    checks.add("repo_pins", "repo.audio_inventory.containers_pin",
               cex["main_pak"]["sha256"] == ORIGINAL_PINS["Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"]["sha256"]
               and cex["main_ucas"]["sha256"] == ORIGINAL_PINS["Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"]["sha256"]
               and cex["main_utoc"]["sha256"] == ORIGINAL_PINS["Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"]["sha256"]
               and cex["global_ucas"]["sha256"] == ORIGINAL_PINS["Content/Paks/global.ucas"]["sha256"]
               and cex["global_utoc"]["sha256"] == ORIGINAL_PINS["Content/Paks/global.utoc"]["sha256"],
               "main/global pak+ucas+utoc hashes match pinned original files")
    b20_exe = (b20.get("original_artifacts") or {}).get("exe_sha256")
    checks.add("repo_pins", "repo.b20_token_evidence.exe_pin",
               b20_exe == ORIGINAL_PINS["Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"]["sha256"],
               f"b20 original_artifacts.exe_sha256={b20_exe}")
    checks.add("repo_pins", "repo.extracted_manifest.ucas_pin",
               ex["source"]["ucas"]["sha256"] == ORIGINAL_PINS["Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"]["sha256"]
               and ex["source"]["ucas"]["bytes"] == ORIGINAL_PINS["Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"]["bytes"],
               f"{ex['source']['ucas']}")
    return out


def audit_manifest_vs_original(checks: Checks, manifest_path: pathlib.Path,
                               inv: dict, ex: dict, original_pak: pathlib.Path) -> dict:
    mbytes = manifest_path.read_bytes()
    msha = hashlib.sha256(mbytes).hexdigest()
    checks.add("manifest", "manifest.sha_canonical_370f53cf", msha == CANONICAL_MANIFEST_SHA,
               f"sha={msha} bytes={len(mbytes)} path={manifest_path}")
    m = json.loads(mbytes.decode("utf-8"))
    videos = m.get("videos") or []
    checks.add("manifest", "manifest.85_videos", len(videos) == MOVIE_COUNT,
               f"videos={len(videos)}")
    src = m.get("source_manifest") or {}
    checks.add("manifest", "manifest.source_manifest_pin",
               str(src.get("sha256", "")).startswith(REPO_VIDEO_MANIFEST_SHA[:8])
               and src.get("videos") == MOVIE_COUNT,
               f"source_manifest={src.get('sha256')} videos={src.get('videos')}")

    # Original inventory completeness
    su = inv["summary"]
    checks.add("original_inventory", "inventory.85_movies_in_pak",
               su["movie_count"] == MOVIE_COUNT and su["all_mp4_entries_in_pak"] is True
               and su["video_extensions_found"] == {".mp4": MOVIE_COUNT},
               f"count={su['movie_count']} all_mp4={su['all_mp4_entries_in_pak']} "
               f"ext={su['video_extensions_found']}")
    checks.add("original_inventory", "inventory.total_bytes_484012981",
               su["total_bytes"] == ORIGINAL_MOVIE_TOTAL_BYTES,
               f"total_bytes={su['total_bytes']}")
    checks.add("original_inventory", "inventory.categories",
               {k: v["movie_count"] for k, v in su["by_category"].items()} == EXPECTED_CATEGORIES,
               f"by_category={ {k: v['movie_count'] for k, v in su['by_category'].items()} }")

    # Sets by pak path
    inv_by_path = {mp["pak_path"]: mp for mp in inv["movies"]} if "pak_path" in inv["movies"][0] else {}
    if not inv_by_path:
        # derive pak path from relative_path + mount point
        for mp in inv["movies"]:
            inv_by_path[ORIGINAL_MOVIE_PREFIX + mp["relative_path"]] = mp
    ex_by_path = {v["pak_path"]: v for v in ex["videos"]}
    man_by_path = {v.get("source_relpath"): v for v in videos}
    checks.add("manifest", "manifest.source_set_equals_original_pak_movies",
               set(man_by_path) == set(inv_by_path) == set(ex_by_path)
               and len(man_by_path) == MOVIE_COUNT,
               f"manifest={len(man_by_path)} inventory={len(inv_by_path)} "
               f"extracted={len(ex_by_path)} missing={sorted(set(inv_by_path) - set(man_by_path))[:3]} "
               f"extra={sorted(set(man_by_path) - set(inv_by_path))[:3]}")
    checks.add("manifest", "manifest.all_under_original_movie_prefix",
               all(p.startswith(ORIGINAL_MOVIE_PREFIX) for p in man_by_path),
               f"prefix={ORIGINAL_MOVIE_PREFIX}")

    # Input identity vs the original extracted manifest
    mism_input = []
    mism_cat = []
    for v in videos:
        sp = v.get("source_relpath")
        e = ex_by_path.get(sp)
        if e is None:
            mism_input.append((v.get("index"), sp, "missing_in_extracted_manifest"))
            continue
        inp = v.get("input") or {}
        if inp.get("bytes") != e["bytes"] or inp.get("sha256") != e["sha256"]:
            mism_input.append((v.get("index"), sp, e["bytes"], inp.get("bytes"),
                               e["sha256"], inp.get("sha256")))
        inv_m = inv_by_path.get(sp) or {}
        inv_rel = inv_m.get("relative_path") or ""
        inv_filename = inv_rel.rsplit("/", 1)[-1]
        inv_name = inv_m.get("name")
        if (inv_m.get("category") != v.get("category")
                or inv_filename != v.get("filename")
                or inv_name != str(v.get("filename", "")).rsplit(".", 1)[0]):
            mism_cat.append((v.get("index"), sp, inv_m.get("category"), v.get("category"),
                             inv_filename, v.get("filename")))
        if v.get("output_relpath") != f"movies/movie_{v.get('index'):02d}.mp4":
            mism_cat.append((v.get("index"), "output_relpath", v.get("output_relpath")))
    checks.add("manifest", "manifest.input_bytes_sha_match_original_extracted_manifest",
               not mism_input, f"mismatches={mism_input[:3]}")
    checks.add("manifest", "manifest.filename_category_match_original_inventory",
               not mism_cat, f"mismatches={mism_cat[:3]}")

    # Direct payload verification from the original .pak bytes.
    # Each entry is preceded by a 53-byte data header:
    #   8x 0x00 | u64 size | u64 uncompressed_size | u32 method(0) | sha1[20] | 5x 0x00
    # The payload starts at data_header_offset + 53.  We validate the inline
    # header itself (size/plain method/stored SHA-1) and hash the payload bytes.
    payload_bad = []
    verified = 0
    headers_verified = 0
    verified_bytes = 0
    per_category = {}
    with original_pak.open("rb") as fh:
        pak_size = original_pak.stat().st_size
        for v in videos:
            sp = v.get("source_relpath")
            e = ex_by_path.get(sp)
            inp = v.get("input") or {}
            if e is None:
                payload_bad.append((v.get("index"), sp, "no_extracted_entry"))
                continue
            pe = e.get("pak_entry") or {}
            if pe.get("compression") != "none":
                payload_bad.append((v.get("index"), sp, "compression", pe.get("compression")))
                continue
            hoff = pe.get("data_header_offset")
            off, size = pe.get("payload_offset"), pe.get("payload_size")
            if not all(isinstance(x, int) for x in (hoff, off, size)) \
                    or hoff < 0 or size <= 0 or off != hoff + 53 or off + size > pak_size:
                payload_bad.append((v.get("index"), sp, "bad_range", hoff, off, size))
                continue
            fh.seek(hoff)
            hdr = fh.read(53)
            if len(hdr) != 53:
                payload_bad.append((v.get("index"), sp, "short_header", len(hdr)))
                continue
            h_size, h_usize, h_method = struct.unpack_from("<QQI", hdr, 8)
            h_sha1 = hdr[28:48].hex()
            header_ok = (hdr[:8] == b"\x00" * 8 and hdr[48:53] == b"\x00" * 5
                         and h_method == 0 and h_size == size and h_usize == size
                         and h_sha1 == pe.get("stored_sha1"))
            if not header_ok:
                payload_bad.append((v.get("index"), sp, "header_mismatch",
                                    h_size, h_usize, h_method, h_sha1,
                                    pe.get("stored_sha1")))
                continue
            headers_verified += 1
            fh.seek(off)
            data = fh.read(size)
            if len(data) != size:
                payload_bad.append((v.get("index"), sp, "short_read", len(data), size))
                continue
            got_sha1 = hashlib.sha1(data).hexdigest()
            got_sha256 = hashlib.sha256(data).hexdigest()
            ok = (size == e["bytes"] == inp.get("bytes")
                  and got_sha1 == h_sha1
                  and got_sha256 == e["sha256"] == inp.get("sha256"))
            if not ok:
                payload_bad.append((v.get("index"), sp, "hash_mismatch",
                                    size, got_sha1, h_sha1,
                                    got_sha256, inp.get("sha256")))
                continue
            verified += 1
            verified_bytes += size
            cat = v.get("category")
            per_category[cat] = per_category.get(cat, 0) + 1
    checks.add("original_pak", "pak.inline_data_headers_85_verified",
               headers_verified == MOVIE_COUNT,
               f"headers_verified={headers_verified}/{MOVIE_COUNT}")
    checks.add("original_pak", "pak.payloads_85_of_85_verified_from_original_pak",
               verified == MOVIE_COUNT and not payload_bad,
               f"verified={verified}/{MOVIE_COUNT} bad={payload_bad[:3]}")
    checks.add("original_pak", "pak.payload_bytes_total_484012981",
               verified_bytes == ORIGINAL_MOVIE_TOTAL_BYTES,
               f"verified_bytes={verified_bytes} want={ORIGINAL_MOVIE_TOTAL_BYTES}")
    checks.add("original_pak", "pak.payload_categories",
               per_category == EXPECTED_CATEGORIES, f"per_category={per_category}")
    out = {
        "manifest_path": str(manifest_path),
        "manifest_sha256": msha,
        "manifest_bytes": len(mbytes),
        "videos": len(videos),
        "verified_inline_data_headers": headers_verified,
        "verified_payloads": verified,
        "verified_payload_bytes": verified_bytes,
        "per_category": per_category,
        "mismatches": {"input": mism_input[:5], "category": mism_cat[:5],
                       "payload": payload_bad[:5]},
    }
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--original-root", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--json", help="write JSON evidence here")
    args = ap.parse_args(argv)
    checks = Checks()
    root = pathlib.Path(args.original_root)
    repo = pathlib.Path(args.repo)
    manifest = pathlib.Path(args.manifest)
    original_files = audit_original_files(checks, root)
    repo_pins = audit_repo_pins(checks, repo)
    inv = json.loads((repo / "analysis" / "video" / "video_inventory.json").read_text(encoding="utf-8"))
    ex = json.loads((repo / "analysis" / "video" / "extracted_manifest.json").read_text(encoding="utf-8"))
    pak = root / "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    manifest_info = audit_manifest_vs_original(checks, manifest, inv, ex, pak)
    failed = checks.failed()
    evidence = {
        "schema": SCHEMA, "task": TASK, "agent": AGENT,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "original_root": str(root),
        "original_files": original_files,
        "repo_pins": repo_pins,
        "manifest_comparison": manifest_info,
        "checks": checks.items,
        "failed_checks": failed,
        "summary": {
            "passed": len(checks.items) - len(failed), "failed": len(failed),
            "verdict": "PASS" if not failed else "FAIL",
        },
    }
    if args.json:
        out = pathlib.Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"agent-54 P93-19 original-game comparison: {evidence['summary']['verdict']} "
          f"({evidence['summary']['passed']} pass, {evidence['summary']['failed']} fail)")
    for c in failed:
        print(f"  FAIL[{c['name']}]: {c['detail']}")
    print(f"  verified {manifest_info['verified_payloads']}/{manifest_info['videos']} original pak "
          f"payloads, {manifest_info['verified_payload_bytes']} bytes, categories="
          f"{manifest_info['per_category']}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
