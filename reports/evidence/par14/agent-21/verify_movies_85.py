#!/usr/bin/env python3
"""P14-D spot re-check (agent-21): verify 85/85 original movie inputs re-extracted
from the original Windows pak payload offsets match the canonical prepared manifest
input sha256, and 85/85 canonical /app0 movie outputs match the manifest outputs.

Read-only. Prints a JSON summary and exits non-zero on any mismatch."""
import hashlib, json, os, sys

CAND = r"C:\dgps4-a21\work\par14\cand"
UROOT = r"C:\dgps4-a21\work\par14\extract_canonical\uroot"
PAK = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
OUT = r"C:\dgps4-a21\work\par14\p14d_movies_85.json"


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def main():
    pm_path = os.path.join(UROOT, "analysis", "video", "prepared_movies_manifest.json")
    em_path = os.path.join(CAND, "analysis", "video", "extracted_manifest.json")
    pm = json.load(open(pm_path, encoding="utf-8"))
    em = json.load(open(em_path, encoding="utf-8"))
    em_by_path = {v["pak_path"]: v for v in em["videos"]}
    res = {
        "prepared_manifest": {"path": pm_path, "bytes": os.path.getsize(pm_path), "sha256": sha_file(pm_path),
                              "policy": pm.get("policy"), "summary": pm.get("summary")},
        "extracted_manifest": {"path": em_path, "bytes": os.path.getsize(em_path), "sha256": sha_file(em_path)},
        "original_pak": {"path": PAK, "bytes": os.path.getsize(PAK), "sha256": sha_file(PAK)},
        "input_checked": 0, "input_mismatch": [], "output_checked": 0, "output_mismatch": [],
        "assets_video_checked": 0, "assets_video_mismatch": [],
        "total_input_bytes": 0, "total_output_bytes": 0,
    }
    with open(PAK, "rb") as pf:
        for v in pm["videos"]:
            ev = em_by_path.get(v["source_relpath"])
            if ev is None:
                res["input_mismatch"].append({"file": v["filename"], "why": "not in extracted_manifest"})
                continue
            pe = ev["pak_entry"]
            off = pe["payload_offset"]
            size = ev["bytes"]
            pf.seek(off)
            data = pf.read(size)
            h = hashlib.sha256(data).hexdigest()
            res["input_checked"] += 1
            res["total_input_bytes"] += size
            if h != v["input"]["sha256"] or size != v["input"]["bytes"] or h != ev["sha256"]:
                res["input_mismatch"].append({"file": v["filename"], "pak_sha": h, "manifest_in_sha": v["input"]["sha256"]})
            outp = os.path.join(UROOT, v["output_relpath"].replace("/", os.sep))
            if not os.path.isfile(outp):
                res["output_mismatch"].append({"file": v["output_relpath"], "why": "missing"})
            else:
                oh = sha_file(outp)
                res["output_checked"] += 1
                res["total_output_bytes"] += os.path.getsize(outp)
                if oh != v["output"]["sha256"] or os.path.getsize(outp) != v["output"]["bytes"]:
                    res["output_mismatch"].append({"file": v["output_relpath"], "sha": oh, "want": v["output"]["sha256"]})
            avp = os.path.join(UROOT, "assets", "video", os.path.basename(v["output_relpath"]))
            if os.path.isfile(avp):
                res["assets_video_checked"] += 1
                if sha_file(avp) != v["output"]["sha256"]:
                    res["assets_video_mismatch"].append({"file": os.path.basename(avp)})
    res["manifest_copies"] = {}
    for rel in ["analysis/video/prepared_movies_manifest.json", "assets/prepared_movies_manifest.json",
                "movies/prepared_movies_manifest.json"]:
        p = os.path.join(UROOT, rel.replace("/", os.sep))
        res["manifest_copies"][rel] = sha_file(p) if os.path.isfile(p) else None
    res["verdict"] = "PASS" if (res["input_checked"] == 85 and not res["input_mismatch"]
                                and res["output_checked"] == 85 and not res["output_mismatch"]
                                and res["assets_video_checked"] == 85 and not res["assets_video_mismatch"]) else "MISMATCH"
    open(OUT, "w", encoding="utf-8").write(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k not in ("input_mismatch", "output_mismatch", "assets_video_mismatch")}, indent=1))
    print("mismatches:", len(res["input_mismatch"]), len(res["output_mismatch"]), len(res["assets_video_mismatch"]))
    return 0 if res["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
