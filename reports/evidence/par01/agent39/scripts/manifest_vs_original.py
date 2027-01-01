#!/usr/bin/env python3
"""agent-39 par01 P01-B: compare prepared movie manifests (canonical 370f53cf vs
interim 1df0c144) against actual uroot movie payloads and the original pak
inventory (analysis/video/video_inventory.json derived from original pak)."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b: break
            h.update(b)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canon-uroot", required=True)
    ap.add_argument("--interim-uroot", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cu, iu = Path(a.canon_uroot), Path(a.interim_uroot)
    cm = json.loads((cu / "assets/prepared_movies_manifest.json").read_text(encoding="utf-8"))
    im = json.loads((iu / "assets/prepared_movies_manifest.json").read_text(encoding="utf-8"))
    inv = json.loads((cu / "analysis/video/video_inventory.json").read_text(encoding="utf-8"))
    print("canon manifest keys:", list(cm.keys())[:20])
    print("interim manifest keys:", list(im.keys())[:20])
    res = {"canon_manifest_sha256": sha256_file(cu / "assets/prepared_movies_manifest.json"),
           "interim_manifest_sha256": sha256_file(iu / "assets/prepared_movies_manifest.json")}
    # actual movie files hash cache
    def movie_hashes(root: Path):
        out = {}
        for p in sorted((root / "movies").glob("*.mp4")):
            out[p.name] = {"size": p.stat().st_size, "sha256": sha256_file(p)}
        return out
    # only hash canonical movies; compare interim movie hashes by name via manifest inputs equality
    cmh = movie_hashes(cu)
    imh = movie_hashes(iu)
    res["canonical_movies_actual"] = {"count": len(cmh), "bytes": sum(v["size"] for v in cmh.values())}
    res["interim_movies_actual"] = {"count": len(imh), "bytes": sum(v["size"] for v in imh.values())}
    res["movies_identical_between_packages"] = cmh == imh
    # inventory from original pak: name -> sha256/data_size
    inv_by_name = {x["name"]: x for x in inv["movies"]}
    # analyze manifest entries
    for name, m, mh in (("canonical", cm, cmh), ("interim", im, imh)):
        mv = m.get("videos") or []
        out_match = out_miss = 0
        in_match = in_miss = 0
        miss_examples = []
        logo_rows = []
        fields = list(mv[0].keys()) if mv else []
        for e in mv:
            outp = e.get("output_relpath") or e.get("app0_path") or ""
            oname = Path(str(outp)).name
            out = e.get("output") or {}
            osha = out.get("sha256") or e.get("output_sha256") or ""
            osize = out.get("bytes") if out.get("bytes") is not None else e.get("output_bytes")
            actual = mh.get(oname)
            if actual and actual["sha256"] == osha and (osize is None or actual["size"] == osize):
                out_match += 1
            else:
                out_miss += 1
                if len(miss_examples) < 8: miss_examples.append({"file": oname, "manifest_action": e.get("action"), "expected_sha": str(osha)[:16], "expected_size": osize, "actual": actual})
            inp = e.get("input") or {}
            isha = inp.get("sha256") or e.get("input_sha256")
            ibytes = inp.get("bytes") or e.get("input_bytes")
            fname = e.get("filename") or ""
            rec = inv_by_name.get(Path(fname).stem if fname.endswith(".mp4") else fname)
            if rec and rec.get("sha256") == isha and rec.get("data_size") == ibytes:
                in_match += 1
            else:
                in_miss += 1
            if rec and rec.get("category") == "Logo":
                logo_rows.append({"filename": fname, "index": e.get("index"), "output_relpath": e.get("output_relpath"),
                                  "action": e.get("action"), "input_sha256": isha, "input_bytes": ibytes,
                                  "output_sha256": osha, "output_bytes": osize, "actual": actual})
        res[name] = {"entries": len(mv), "summary": m.get("summary"), "fields": fields,
                     "output_match_actual": out_match, "output_mismatch_actual": out_miss,
                     "input_match_inventory": in_match, "input_mismatch_inventory": in_miss,
                     "logo_rows": logo_rows, "examples": miss_examples}
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "canonical_movies_actual"}, indent=1)[:5000])

if __name__ == "__main__":
    main()
