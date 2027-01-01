#!/usr/bin/env python3
"""par13 P13-D: original-vs-shipped movie parity check.

Reads the prepared_movies_manifest.json from an extracted PKG (or repo copy),
cross-checks every manifest input against the original-game video inventory
(analysis/video/video_inventory.json, derived from the original shipping pak),
re-hashes every shipped output movie file, and recomputes the manifest
pack_digest using tools/ps4/prepare_movies.py.

Usage:
  python tools/ps4/par13/check_video_parity.py --extract-root <extract/uroot> \
      [--repo-root <repo>] [--json-out out.json]
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract-root", required=True)
    ap.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[3]))
    ap.add_argument("--json-out")
    args = ap.parse_args()

    repo = Path(args.repo_root)
    uroot = Path(args.extract_root)
    prep = load_module("prepare_movies", repo / "tools" / "ps4" / "prepare_movies.py")
    man = json.loads((uroot / "movies" / "prepared_movies_manifest.json").read_text(encoding="utf-8"))
    inv = json.loads((uroot / "analysis" / "video" / "video_inventory.json").read_text(encoding="utf-8"))
    digest = prep.compute_pack_digest(man["videos"])
    s = man["summary"]
    by_name = {m["name"]: m for m in inv["movies"]}
    in_ok = 0
    in_bad = []
    for rec in man["videos"]:
        name = rec["filename"]
        invm = by_name.get(name) or by_name.get(Path(name).stem)
        if invm and invm.get("sha256") == rec["input"].get("sha256") and invm.get("data_size") == rec["input"].get("bytes"):
            in_ok += 1
        else:
            in_bad.append({"filename": name, "inventory_sha256": (invm or {}).get("sha256"),
                           "manifest_input_sha256": rec["input"].get("sha256"),
                           "inventory_bytes": (invm or {}).get("data_size"),
                           "manifest_input_bytes": rec["input"].get("bytes")})
    out_ok = 0
    out_bad = []
    for rec in man["videos"]:
        outp = rec.get("output") or {}
        p = uroot / rec["output_relpath"]
        if not p.is_file():
            out_bad.append({"relpath": rec["output_relpath"], "error": "missing"})
            continue
        b = p.read_bytes()
        h = hashlib.sha256(b).hexdigest()
        if h == outp.get("sha256") and len(b) == outp.get("bytes"):
            out_ok += 1
        else:
            out_bad.append({"relpath": rec["output_relpath"], "bytes": len(b),
                            "expected_bytes": outp.get("bytes"), "sha256": h,
                            "expected_sha256": outp.get("sha256")})
    # duplicate layout check: /app0/movies vs /app0/assets/video
    dup = {}
    for rel_root in ["movies", "assets/video"]:
        d = uroot / rel_root
        files = sorted(p.name for p in d.glob("*.mp4")) if d.is_dir() else []
        total = sum((d / f).stat().st_size for f in files) if files else 0
        dup[rel_root] = {"mp4_count": len(files), "mp4_bytes": total}
    res = {
        "schema": "dgps4.par13.video-parity/1",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "extract_root": str(uroot.resolve()),
        "manifest_policy": man.get("policy"),
        "manifest_summary": {
            "inputs": s.get("inputs"), "outputs": s.get("outputs"),
            "passed": s.get("passed"), "failed": s.get("failed"),
            "input_bytes": s.get("input_bytes"), "output_bytes": s.get("output_bytes"),
            "pack_digest_declared": s.get("pack_digest_sha256"),
            "pack_digest_recomputed": digest,
            "pack_digest_match": digest == s.get("pack_digest_sha256"),
        },
        "inventory_summary": {
            "movie_count": inv["summary"].get("movie_count"),
            "total_bytes": inv["summary"].get("total_bytes"),
            "source_pak_sha256": (inv.get("source") or {}).get("pak", {}).get("sha256"),
            "source_pak_size": (inv.get("source") or {}).get("pak", {}).get("size"),
        },
        "inputs_vs_original_inventory": {"matched": in_ok, "mismatched": len(in_bad), "details": in_bad[:5]},
        "outputs_vs_shipped_files": {"matched": out_ok, "mismatched": len(out_bad), "details": out_bad[:5]},
        "shipped_layouts": dup,
    }
    ok = (in_ok == len(man["videos"]) and out_ok == len(man["videos"]) and
          digest == s.get("pack_digest_sha256") and len(man["videos"]) == 85)
    res["verdict"] = "PASS" if ok else "MISMATCH"
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(f"[par13-video-parity] {res['verdict']} policy={man.get('policy')} inputs_vs_inventory={in_ok}/{len(man['videos'])} "
          f"outputs_vs_shipped={out_ok}/{len(man['videos'])} pack_digest_match={digest == s.get('pack_digest_sha256')} "
          f"layout={json.dumps(dup)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
