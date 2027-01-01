#!/usr/bin/env python3
"""Read-only P93-08 audit of an extracted PS4 payload (uroot) against the 321 inventory.

Usage: python audit_extract_agent3.py <uroot> <runtime_inputs_321.json> <out.json>
Stdlib only. Never writes outside <out.json>.
"""
import hashlib
import json
import sys
from pathlib import Path


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    root = Path(sys.argv[1])
    inv_path = Path(sys.argv[2])
    out_path = Path(sys.argv[3])
    inv = json.load(open(inv_path, "r", encoding="utf-8"))
    files = inv["files"]
    known_manifest = {
        "1251bc9d2c718f0ff4e4684568d8d506799031661c1c7e9576852391f98925e9",
        "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    }
    problems = []
    missing, bad_bytes, bad_sha = [], [], []
    matched = 0
    prepared = []
    for f in files:
        p = root / f["path"]
        if not p.is_file():
            missing.append(f["path"])
            continue
        sz = p.stat().st_size
        if sz != f["bytes"]:
            bad_bytes.append({"path": f["path"], "got": sz, "want": f["bytes"]})
            continue
        h = sha256_file(p)
        if f["class"] == "prepared_manifest":
            prepared.append({"path": f["path"], "sha256": h, "bytes": sz, "known_uniform720": h in known_manifest})
            if h not in known_manifest:
                bad_sha.append({"path": f["path"], "got": h, "want": "known uniform720 manifest"})
                continue
        elif h != f["sha256"]:
            bad_sha.append({"path": f["path"], "got": h, "want": f["sha256"]})
            continue
        matched += 1
    prepared_shas = sorted({p["sha256"] for p in prepared})
    prepared_ok = len(prepared) == 3 and len(prepared_shas) == 1 and prepared_shas[0] in known_manifest
    if not prepared_ok:
        problems.append("3 prepared manifest copies missing/not identical/not known uniform720")

    # assets: manifest + 10 packs + 85 loose videos
    assets_root = root / "assets"
    manifest_p = assets_root / "manifest.json"
    asset_info = {"manifest_present": manifest_p.is_file()}
    if manifest_p.is_file():
        msha = sha256_file(manifest_p)
        mbytes = manifest_p.stat().st_size
        asset_info["manifest_sha256"] = msha
        asset_info["manifest_bytes"] = mbytes
        if msha != "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953" or mbytes != 1131680:
            problems.append("assets/manifest.json sha/bytes != e74af7a2 pin")
        mf = json.load(open(manifest_p, "r", encoding="utf-8"))
        packs_bad, loose_bad = [], []
        for pk in mf.get("packs", []):
            pp = assets_root / pk["path"]
            if not pp.is_file() or pp.stat().st_size != pk["bytes"] or sha256_file(pp) != pk["sha256"]:
                packs_bad.append(pk["id"])
        loose = [e for e in mf.get("entries", []) if e.get("storage") == "loose"]
        for e in loose:
            lp = assets_root / e["path"]
            if not lp.is_file() or lp.stat().st_size != e["raw_size"] or sha256_file(lp) != e["sha256"]:
                loose_bad.append(e["path"])
        asset_info.update({
            "packs_checked": len(mf.get("packs", [])),
            "packs_bad": packs_bad,
            "loose_checked": len(loose),
            "loose_bad": loose_bad[:5],
        })
        if packs_bad or loose_bad or len(mf.get("packs", [])) != 10 or len(loose) != 85:
            problems.append("asset manifest packs/loose verification failed")
    else:
        problems.append("assets/manifest.json missing")

    # top-level extras / counts
    all_files = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
    total_bytes = sum((root / r).stat().st_size for r in all_files)
    eboot = root / "eboot.bin"
    eboot_info = {"present": eboot.is_file()}
    if eboot.is_file():
        eboot_info.update({"bytes": eboot.stat().st_size, "sha256": sha256_file(eboot)})
        if eboot_info["sha256"] != "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70":
            problems.append("eboot.bin sha != 38ff5b9e pin")
    movie_paths = [f["path"] for f in files if f["class"] == "movie"]
    loose_video_paths = ["assets/video/" + Path(m).name for m in movie_paths]
    movies_in_payload = {
        "movies_extras_present": sum(1 for m in movie_paths if (root / m).is_file()),
        "assets_video_loose_present": sum(1 for m in loose_video_paths if (root / m).is_file()),
    }
    if len(missing) or bad_bytes or bad_sha:
        problems.append(f"extras mismatch: missing={len(missing)} bad_bytes={len(bad_bytes)} bad_sha={len(bad_sha)}")

    result = {
        "schema": "dgps4.p93.agent3.extract_payload_audit/1",
        "root": str(root),
        "inventory_sha256": sha256_file(inv_path),
        "inventory_files": len(files),
        "inventory_total_bytes": sum(f["bytes"] for f in files),
        "extras_matched": matched,
        "missing": missing[:10],
        "missing_count": len(missing),
        "bad_bytes": bad_bytes[:10],
        "bad_sha": bad_sha[:10],
        "prepared_manifest_copies": prepared,
        "prepared_manifests_identical": prepared_ok,
        "asset_info": asset_info,
        "eboot": eboot_info,
        "movies_in_payload": movies_in_payload,
        "extract_file_count": len(all_files),
        "extract_total_bytes": total_bytes,
        "extract_top_level_sample": [p for p in all_files if "/" not in p],
        "passed": not problems,
        "problems": problems,
    }
    json.dump(result, open(out_path, "w", encoding="utf-8"), indent=1)
    print(json.dumps({k: result[k] for k in (
        "extras_matched", "inventory_files", "missing_count", "prepared_manifests_identical",
        "asset_info", "eboot", "movies_in_payload", "extract_file_count", "extract_total_bytes",
        "passed", "problems")}, indent=1))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
