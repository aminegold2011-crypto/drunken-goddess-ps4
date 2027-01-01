"""agent-20 p93 helper: independent original-vs-port comparison (host).

Reads ONLY the original shipped UE5 build in C:\\dgps4-cache\\original and the
independently rebuilt successor release/extract, and checks:

  1. original exe sha256 + 10 U10 byte anchors (offset/hex from source comment
     0x144e08212 converted to file offset; same anchors captured by agent-19)
  2. original containers (pak/ucas/utoc) sha256/sizes
  3. all 85 movie payloads read directly from the original .pak at the
     data_offset/data_size recorded in video_inventory.json: sha256 must equal
     the committed/released video_inventory entry (and the prepared manifest
     input entry)
  4. prepared_movies_manifest outputs (sha256/bytes) vs rebuilt extract
     movies/movie_XX.mp4 and assets/video/movie_XX.mp4
  5. 3 boot pins in rebuilt extract vs pinned sha256/size
  6. successor ELF/eboot presence for token scan (performed by elf_token_scan.py)
"""
from __future__ import annotations
import hashlib, json, os, sys
from pathlib import Path

ORIG = Path(r"C:\dgps4-cache\original")
GAME = ORIG / "PUKEY_GODDESS_SHOT_TRICK"
EXE = GAME / "Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
PAK = GAME / "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
UCAS = GAME / "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"
UTOC = GAME / "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"
TREE = Path(r"C:\dgps4-a20\work\succ\tree")
UROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"D:\dg30_p95_successor\build\package-work\extract\uroot")
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(r"C:\dgps4-a20\work\succ\orig_compare_local.json")

EXE_SHA = "9C657B7870BDF0CB08D55B69C1507CF6ADCF12938B225BD1109D7616CC5AA082"
ANCHORS = [
    (81819519, "4863da", "U10 win_plus_one_bits / win_sum loop entry (VA 0x144e08212 -> off)"),
    (81819666, "8b8774020000", "mov eax,[rdi+0x274]"),
    (81819672, "ffc0", "inc eax"),
    (81819674, "83f801", "cmp eax,1"),
    (81819677, "7cd1", "jl loop"),
    (81819691, "486396a8000000", "movsxd rdx,[rsi+0xa8]"),
    (81819702, "4863c8", "movsxd rcx,eax"),
    (81819705, "4803cb", "add rcx,rbx"),
    (81819708, "483bca", "cmp rcx,rdx"),
    (81819711, "7faf", "jg skip"),
]
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": ("f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": ("f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": ("a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(8 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main() -> int:
    res: dict = {"schema": "dg.agent20-original-compare/1",
                 "scope": "host-only; original shipped UE5 build vs independently rebuilt successor extract"}
    # 1. original exe
    exe = EXE.read_bytes()
    exe_sha = hashlib.sha256(exe).hexdigest()
    anchors = []
    for off, want, desc in ANCHORS:
        got = exe[off:off + len(bytes.fromhex(want))].hex()
        anchors.append({"offset": off, "expected": want, "actual": got,
                        "ok": got == want, "desc": desc})
    res["original_exe"] = {
        "path": str(EXE), "bytes": len(exe), "sha256": exe_sha,
        "sha256_matches_known": exe_sha.upper() == EXE_SHA,
        "u10_anchors": anchors, "u10_anchors_ok": all(a["ok"] for a in anchors),
    }
    # 2. containers
    res["original_containers"] = {}
    for p in (PAK, UCAS, UTOC):
        res["original_containers"][p.name] = {"bytes": p.stat().st_size, "sha256": sha_file(p)}
    # 3. video inventory vs original .pak payloads
    inv_path = TREE / "analysis/video/video_inventory.json"
    inv = json.loads(inv_path.read_text(encoding="utf-8"))
    orig_by_rel: dict[str, dict] = {}
    orig_by_name: dict[str, dict] = {}
    with open(PAK, "rb") as f:
        for m in inv["movies"]:
            f.seek(m["data_offset"])
            data = f.read(m["data_size"])
            h = hashlib.sha256(data).hexdigest()
            rec = {
                "sha256": h, "bytes": len(data),
                "inventory_sha256": m["sha256"], "matches_inventory": h == m["sha256"],
                "matches_size": len(data) == m["data_size"],
                "name": m["name"], "relative_path": m["relative_path"],
            }
            orig_by_rel[m["relative_path"]] = rec
            orig_by_name[os.path.basename(m["pak_path_relative_to_mount"])] = rec
    inv_ok = sum(1 for v in orig_by_rel.values() if v["matches_inventory"] and v["matches_size"])
    res["video_inventory_vs_original_pak"] = {
        "inventory": str(inv_path), "inventory_sha256": sha_file(inv_path),
        "inventory_bytes": inv_path.stat().st_size,
        "movies": len(orig_by_rel), "matched": inv_ok,
        "mismatched": [k for k, v in orig_by_rel.items() if not (v["matches_inventory"] and v["matches_size"])],
        "total_bytes": sum(v["bytes"] for v in orig_by_rel.values()),
    }
    # 4. prepared manifest inputs/outputs
    prep_path = TREE / "analysis/video/prepared_movies_manifest.json"
    prep = json.loads(prep_path.read_text(encoding="utf-8"))
    in_ok = 0
    in_bad = []
    out_ok = out_bad = 0
    out_bad_list = []
    extracted_files = 0
    for v in prep["videos"]:
        srel = v["source_relpath"].split("Content/", 1)[-1]
        o = orig_by_name.get(os.path.basename(v["source_relpath"]))
        if o and o["sha256"] == v["input"]["sha256"] and o["bytes"] == v["input"]["bytes"]:
            in_ok += 1
        else:
            in_bad.append({"index": v["index"], "src": srel,
                           "orig": o["sha256"] if o else None,
                           "manifest": v["input"]["sha256"]})
        if UROOT.is_dir():
            for rel in ("movies/" + os.path.basename(v["output_relpath"]),
                        "assets/video/" + os.path.basename(v["output_relpath"])):
                p = UROOT / rel
                extracted_files += 1
                if p.is_file() and p.stat().st_size == v["output"]["bytes"] and sha_file(p) == v["output"]["sha256"]:
                    out_ok += 1
                else:
                    out_bad += 1
                    if len(out_bad_list) < 5:
                        out_bad_list.append(rel)
    res["prepared_movies_manifest_vs_original"] = {
        "manifest": str(prep_path), "manifest_sha256": sha_file(prep_path),
        "manifest_bytes": prep_path.stat().st_size,
        "videos": len(prep["videos"]),
        "inputs_matching_original_pak_payload": in_ok,
        "input_mismatches": in_bad,
        "extract_dir": str(UROOT),
        "extract_movie_files_checked": extracted_files,
        "extract_movie_files_matching_manifest_output": out_ok,
        "extract_movie_files_bad": out_bad,
        "extract_movie_bad_sample": out_bad_list,
        "input_bytes_sum": sum(v["input"]["bytes"] for v in prep["videos"]),
        "output_bytes_sum": sum(v["output"]["bytes"] for v in prep["videos"]),
    }
    # 5. boot pins in extract
    pins = {}
    for rel, (want_sha, want_sz) in BOOT_PINS.items():
        p = UROOT / rel
        if p.is_file():
            h, sz = sha_file(p), p.stat().st_size
            pins[rel] = {"present": True, "sha256": h, "bytes": sz,
                         "matches_pin": h == want_sha and sz == want_sz}
        else:
            pins[rel] = {"present": False, "matches_pin": False}
    res["boot_pins_in_extract"] = pins
    res["all_ok"] = bool(
        res["original_exe"]["sha256_matches_known"]
        and res["original_exe"]["u10_anchors_ok"]
        and len(orig_by_rel) == 85 and inv_ok == 85
        and in_ok == 85 and not in_bad
        and (not UROOT.is_dir() or (out_ok == 170 and out_bad == 0))
        and all(p["matches_pin"] for p in pins.values())
    )
    OUT.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "original_exe_sha": exe_sha,
        "u10_anchors_ok": res["original_exe"]["u10_anchors_ok"],
        "video_inventory_vs_original_pak": {k: res["video_inventory_vs_original_pak"][k]
                                            for k in ("movies", "matched", "total_bytes")},
        "manifest_inputs_matched": in_ok,
        "extract_movie_files_matching": out_ok, "extract_movie_files_bad": out_bad,
        "boot_pins_ok": all(p["matches_pin"] for p in pins.values()),
        "all_ok": res["all_ok"],
    }, indent=2))
    return 0 if res["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
