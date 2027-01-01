"""Agent-22 P93-17 independent rebuild comparison against original game data.

Checks:
  * extracted r2 PKG tree vs staging report hashes (all 422 files)
  * 3 boot pins (blueprint_probe/title.json/video_inventory) + video_inventory vs original
  * uniform720 prepared manifest input vs freshly extracted original movies (C:\\dgps4-cache\\analysis\\video)
  * prepared manifest output vs bundle_v2 and PKG-extracted assets/video + movies copies
  * independent ffprobe of 85 packaged outputs (1280x720 High@L4.0) and faststart box order
  * ELF/eboot shader token scan + embedded ELF PT_LOAD identity
"""
import hashlib
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(r"C:/dgps4-a22/work/p93")
P95 = Path(r"C:/dgps4-a22/work/p95")
STAGE = P95 / "out_merge_canon" / "stage_missing"
EXTRACT = P95 / "merge_extract" / "uroot"
OUT = P95 / "out_merge_canon"
ORIG_ROOT = Path(r"C:\dgps4-cache\analysis\video")
FFPROBE = ROOT / "ffmpeg" / "ffmpeg-9.1-essentials_build" / "bin" / "ffprobe.exe"

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": ("f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": ("f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": ("a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def faststart_boxes(p: Path):
    boxes = []
    with open(p, "rb") as f:
        pos = 0
        size_total = p.stat().st_size
        while len(boxes) < 6 and pos + 8 <= size_total:
            f.seek(pos)
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            size = int.from_bytes(hdr[:4], "big")
            typ = hdr[4:8].decode("latin1")
            if size == 1:
                size = int.from_bytes(f.read(8), "big")
            elif size == 0:
                size = size_total - pos
            boxes.append(typ)
            if size < 8:
                break
            pos += size
    return boxes


def main():
    res = {}
    # ---- 1. extracted tree vs staging report ----
    report = json.loads((OUT / "package-report.json").read_text(encoding="utf-8"))
    staged = {e["path"]: (e["sha256"], e["bytes"]) for e in report["staging"]["files"]}
    ext_files = sorted(p for p in EXTRACT.rglob("*") if p.is_file())
    ext_ok = 0
    ext_bad = []
    ext_not_in_stage = []
    ext_total_bytes = 0
    for p in ext_files:
        rel = p.relative_to(EXTRACT).as_posix()
        h = sha(p)
        sz = p.stat().st_size
        ext_total_bytes += sz
        if rel in staged:
            if staged[rel] == (h, sz):
                ext_ok += 1
            else:
                ext_bad.append({"path": rel, "got": [h, sz], "want": list(staged[rel])})
        else:
            ext_not_in_stage.append({"path": rel, "sha256": h, "bytes": sz})
    res["extract_vs_staging"] = {
        "extract_files": len(ext_files),
        "extract_total_bytes": ext_total_bytes,
        "matched_staged": ext_ok,
        "mismatched": ext_bad,
        "not_in_staging": ext_not_in_stage,
        "staging_files": len(staged),
    }

    # ---- 2. boot pins ----
    boot = {}
    for rel, (want_sha, want_sz) in BOOT_PINS.items():
        p = EXTRACT / rel
        h = sha(p)
        sz = p.stat().st_size
        boot[rel] = {"exists": True, "sha256": h, "bytes": sz, "matches_pin": (h == want_sha and sz == want_sz)}
    res["boot_pins"] = boot

    # video_inventory vs original
    inv = json.loads((EXTRACT / "analysis/video/video_inventory.json").read_text(encoding="utf-8"))
    inv_movies = inv["movies"]
    orig = json.loads((ROOT / "orig_extracted_manifest_fresh.json").read_text(encoding="utf-8"))
    orig_by_pak = {v["pak_path"]: v for v in orig["videos"]}
    inv_cmp = {"inventory_movies": len(inv_movies), "fresh_original": len(orig_by_pak), "matched": 0, "mismatches": []}
    for m in inv_movies:
        pak_rel = m.get("pak_path_relative_to_mount") or m.get("relative_path")
        # normalize: fresh manifest pak_path is PUKEY_GODDESS_SHOT_TRICK/Content/...
        o = orig_by_pak.get(pak_rel)
        if o is None:
            # try matching by filename
            cands = [v for v in orig_by_pak.values() if v["filename"] == m["name"]]
            o = cands[0] if len(cands) == 1 else None
        if o and o["sha256"] == m["sha256"] and o["bytes"] == m.get("data_size", o["bytes"]):
            inv_cmp["matched"] += 1
        else:
            inv_cmp["mismatches"].append({"name": m["name"], "inv_sha": m.get("sha256"), "orig_sha": o["sha256"] if o else None})
    inv_cmp["total_bytes"] = sum(m.get("data_size", 0) for m in inv_movies)
    inv_cmp["fresh_total_bytes"] = sum(v["bytes"] for v in orig_by_pak.values())
    res["video_inventory_vs_original"] = inv_cmp

    # ---- 3. prepared manifest vs fresh original / bundle / extract ----
    prep = json.loads((ROOT / "prepared_movies_manifest.uniform720.json").read_text(encoding="utf-8"))
    pv = prep["videos"]
    orig_by_rel = {v["pak_path"]: v for v in orig["videos"]}
    vm = {
        "prepared_videos": len(pv),
        "orig_fresh_files_hashed": 0,
        "orig_matches_manifest_input": 0,
        "bundle_matches_manifest_output": 0,
        "extract_assets_video_matches": 0,
        "extract_movies_matches": 0,
        "ffprobe_checked": 0,
        "ffprobe_1280x720_high_l40": 0,
        "ffprobe_fail": [],
        "faststart_ok": 0,
        "orig_resolution_counts": Counter(),
        "orig_profile_level_counts": Counter(),
        "mismatches": [],
        "input_bytes": 0,
        "output_bytes": 0,
    }
    ffprobe_cache = {}
    for v in pv:
        idx = v["index"]
        src_rel = v["source_relpath"]
        inp = v["input"]
        outp = v["output"]
        vm["input_bytes"] += inp["bytes"]
        vm["output_bytes"] += outp["bytes"]
        vm["orig_resolution_counts"][f'{inp["width"]}x{inp["height"]}'] += 1
        vm["orig_profile_level_counts"][f'{inp["profile"]}@L{inp["level"]}'] += 1
        # fresh original file
        op = ORIG_ROOT / src_rel
        if op.is_file():
            oh = sha(op)
            osz = op.stat().st_size
            vm["orig_fresh_files_hashed"] += 1
            oent = orig_by_rel.get(src_rel)
            if oh == inp["sha256"] and osz == inp["bytes"] and oent and oent["sha256"] == oh and oent["bytes"] == osz:
                vm["orig_matches_manifest_input"] += 1
            else:
                vm["mismatches"].append({"index": idx, "kind": "input", "src": src_rel})
        else:
            vm["mismatches"].append({"index": idx, "kind": "input_missing", "src": src_rel})
        # bundle output
        out_name = Path(v["output_relpath"]).name
        bp = ROOT / "bundle_v2" / "video" / out_name
        if bp.is_file():
            bh = sha(bp)
            if bh == outp["sha256"] and bp.stat().st_size == outp["bytes"]:
                vm["bundle_matches_manifest_output"] += 1
            else:
                vm["mismatches"].append({"index": idx, "kind": "bundle_output", "file": out_name})
        else:
            vm["mismatches"].append({"index": idx, "kind": "bundle_missing", "file": out_name})
        # extract assets/video/movie_XX.mp4 and movies/movie_XX.mp4
        xa = EXTRACT / "assets" / "video" / out_name
        xm = EXTRACT / "movies" / out_name
        if xa.is_file() and sha(xa) == outp["sha256"] and xa.stat().st_size == outp["bytes"]:
            vm["extract_assets_video_matches"] += 1
        else:
            vm["mismatches"].append({"index": idx, "kind": "extract_assets_video", "file": out_name})
        if xm.is_file() and sha(xm) == outp["sha256"] and xm.stat().st_size == outp["bytes"]:
            vm["extract_movies_matches"] += 1
        else:
            vm["mismatches"].append({"index": idx, "kind": "extract_movies", "file": out_name})
        # faststart
        boxes = faststart_boxes(xa)
        if boxes[:2] == ["ftyp", "moov"] and "mdat" in boxes:
            vm["faststart_ok"] += 1
        # ffprobe
        r = subprocess.run(
            [str(FFPROBE), "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=codec_name,profile,level,width,height,pix_fmt", "-of", "json", str(xa)],
            capture_output=True, text=True, timeout=60)
        vm["ffprobe_checked"] += 1
        try:
            st = json.loads(r.stdout)["streams"][0]
            if (st.get("codec_name") == "h264" and st.get("profile") == "High" and int(st.get("level", 0)) == 40
                    and st.get("width") == 1280 and st.get("height") == 720 and st.get("pix_fmt") == "yuv420p"):
                vm["ffprobe_1280x720_high_l40"] += 1
            else:
                vm["ffprobe_fail"].append({"index": idx, "stream": st})
        except Exception as e:  # noqa: BLE001
            vm["ffprobe_fail"].append({"index": idx, "err": str(e), "stderr": r.stderr[:200]})
    vm["orig_resolution_counts"] = dict(vm["orig_resolution_counts"])
    vm["orig_profile_level_counts"] = dict(vm["orig_profile_level_counts"])
    res["movies"] = vm

    # ---- 4. ELF / eboot token scan ----
    elf = (OUT / "drunken_goddess.elf").read_bytes()
    eboot = (OUT / "drunken_goddess.eboot.bin").read_bytes()
    def scan(buf: bytes, name: str):
        tok = b"/app0/assets/shaders"
        occ = []
        start = 0
        while True:
            i = buf.find(tok, start)
            if i < 0:
                break
            left = buf[i - 1] if i > 0 else 0
            right = buf[i + len(tok)] if i + len(tok) < len(buf) else 0
            occ.append({"offset": hex(i), "nul_left": left == 0, "nul_right": right == 0})
            start = i + 1
        return {
            "name": name,
            "bytes": len(buf),
            "sha256": hashlib.sha256(buf).hexdigest(),
            "app0_shader_tokens": len(occ),
            "app0_shader_occurrences": occ,
            "host_program_files": buf.count(b"Program Files"),
            "host_c_git_program": buf.count(b"C:/Program Files/Git"),
            "c_slash_colon_occurrences": buf.count(b"C:/"),
            "mangled_git_app0": buf.count(b"Git/app0/assets/shaders"),
        }
    res["elf_scan"] = scan(elf, "drunken_goddess.elf")
    res["eboot_scan"] = scan(eboot, "drunken_goddess.eboot.bin")
    # embedded ELF segments present in eboot
    seg1 = elf[0x4000:0x638000]
    seg2 = elf[0x638000:0x638000 + 0x24000]
    res["eboot_elf_embed"] = {
        "primary_load_seg_0x634000_present": seg1 in eboot,
        "secondary_load_seg_0x24000_present": seg2 in eboot,
        "embedded_elf_header_at_0x120_ident": eboot[0x120:0x124] == b"\x7fELF",
    }

    out_json = P95 / "original_compare_merge.json"
    out_json.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
    # concise PASS summary
    ok = (len(ext_bad) == 0 and all(b["matches_pin"] for b in boot.values())
          and inv_cmp["matched"] == 85 and vm["orig_matches_manifest_input"] == 85
          and vm["bundle_matches_manifest_output"] == 85 and vm["extract_assets_video_matches"] == 85
          and vm["extract_movies_matches"] == 85 and vm["ffprobe_1280x720_high_l40"] == 85
          and vm["faststart_ok"] == 85 and len(vm["mismatches"]) == 0
          and res["elf_scan"]["host_program_files"] == 0 and res["eboot_scan"]["host_program_files"] == 0
          and res["elf_scan"]["app0_shader_tokens"] == 1 and res["eboot_scan"]["app0_shader_tokens"] == 1)
    print("A22_ORIGINAL_COMPARE:", "PASS" if ok else "CHECK")


if __name__ == "__main__":
    main()

