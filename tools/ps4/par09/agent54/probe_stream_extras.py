#!/usr/bin/env python3
"""Supplementary P09-B stream descriptor probe (agent-54, par09).

Compares codec tags, color tags, SAR/DAR, field order and audio stream
descriptors between fresh original movies and port payloads (canonical PKG
extract or regen). Expected uniform720 recipe differences are classified
separately from unexpected stream-descriptor differences.

Usage:
  python probe_stream_extras.py --original-dir DIR --fresh-manifest JSON \
      --port-dir DIR --shipped-manifest JSON --ffprobe ffprobe.exe \
      --json-out stream_extras.json
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor

VF = ["codec_name", "codec_tag_string", "profile", "level", "pix_fmt", "color_space",
      "color_range", "color_transfer", "color_primaries", "sample_aspect_ratio",
      "display_aspect_ratio", "field_order"]
AF = ["codec_name", "codec_tag_string", "profile", "sample_rate", "channels",
      "channel_layout", "bit_rate"]
EXPECTED_VIDEO_DIFF = {"profile", "level"}  # uniform720 -> High@L4.0, 1280x720
EXPECTED_AUDIO_DIFF = {"bit_rate"}          # uniform720 -> AAC 128k target


def probe(ffprobe: str, path: str) -> dict:
    import subprocess
    r = subprocess.run([ffprobe, "-v", "error", "-print_format", "json", "-show_streams",
                        "-show_format", path], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe rc={r.returncode}: {r.stderr[-200:]}")
    d = json.loads(r.stdout)
    v = [s for s in d["streams"] if s["codec_type"] == "video"]
    a = [s for s in d["streams"] if s["codec_type"] == "audio"]
    return {
        "video": {k: v[0].get(k) for k in VF} if v else None,
        "audio": {k: a[0].get(k) for k in AF} if a else None,
        "stream_count": len(d["streams"]),
        "video_streams": len(v),
        "audio_streams": len(a),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--original-dir", required=True)
    ap.add_argument("--fresh-manifest", required=True)
    ap.add_argument("--port-dir", required=True, help="root containing movies/movie_XX.mp4")
    ap.add_argument("--shipped-manifest", required=True)
    ap.add_argument("--ffprobe", required=True)
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    fresh = json.load(open(args.fresh_manifest, encoding="utf-8"))
    ship = json.load(open(args.shipped_manifest, encoding="utf-8"))
    fmap = {v["index"]: v for v in fresh["videos"]}
    smap = {v["index"]: v for v in ship["videos"]}

    jobs = []
    for idx in range(85):
        jobs.append(("orig", idx, os.path.join(args.original_dir, fmap[idx]["pak_path"])))
        jobs.append(("port", idx, os.path.join(args.port_dir, smap[idx]["output_relpath"])))

    res = {"orig": {}, "port": {}}
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for (kind, idx, _), out in zip(jobs, ex.map(lambda j: probe(args.ffprobe, j[2]), jobs)):
            res[kind][idx] = out

    diffs = []
    unexpected = []
    for idx in range(85):
        o, p = res["orig"][idx], res["port"][idx]
        if o["stream_count"] != p["stream_count"] or o["video_streams"] != p["video_streams"] \
                or o["audio_streams"] != p["audio_streams"]:
            unexpected.append({"index": idx, "kind": "stream_count", "orig": o["stream_count"], "port": p["stream_count"]})
        if o["video"] != p["video"]:
            fields = [k for k in VF if o["video"].get(k) != p["video"].get(k)]
            diffs.append({"index": idx, "kind": "video", "fields": fields,
                          "orig": {k: o["video"].get(k) for k in fields},
                          "port": {k: p["video"].get(k) for k in fields}})
            if set(fields) - EXPECTED_VIDEO_DIFF:
                unexpected.append({"index": idx, "kind": "video", "fields": fields,
                                   "orig": {k: o["video"].get(k) for k in fields},
                                   "port": {k: p["video"].get(k) for k in fields}})
        if (o["audio"] is None) != (p["audio"] is None):
            unexpected.append({"index": idx, "kind": "audio_presence"})
        elif o["audio"] is not None and o["audio"] != p["audio"]:
            fields = [k for k in AF if o["audio"].get(k) != p["audio"].get(k)]
            diffs.append({"index": idx, "kind": "audio", "fields": fields,
                          "orig": {k: o["audio"].get(k) for k in fields},
                          "port": {k: p["audio"].get(k) for k in fields}})
            if set(fields) - EXPECTED_AUDIO_DIFF:
                unexpected.append({"index": idx, "kind": "audio", "fields": fields,
                                   "orig": {k: o["audio"].get(k) for k in fields},
                                   "port": {k: p["audio"].get(k) for k in fields}})

    # distributions of descriptors that must be preserved
    def dist(kind, sk, fields):
        out = {}
        for idx in range(85):
            st = res[kind][idx].get(sk)
            key = "none" if st is None else json.dumps({k: st.get(k) for k in fields}, sort_keys=True)
            out[key] = out.get(key, 0) + 1
        return out

    summary = {
        "movies": 85,
        "expected_recipe_diff_video_movies": sum(1 for d in diffs if d["kind"] == "video"),
        "expected_recipe_diff_audio_movies": sum(1 for d in diffs if d["kind"] == "audio"),
        "video_diff_fields_histogram": {},
        "audio_diff_fields_histogram": {},
        "unexpected_stream_diff_count": len(unexpected),
        "unexpected_stream_diffs": unexpected[:20],
        "preserved_video_descriptor_distributions": {
            "orig": dist("orig", "video", [k for k in VF if k not in EXPECTED_VIDEO_DIFF]),
            "port": dist("port", "video", [k for k in VF if k not in EXPECTED_VIDEO_DIFF]),
        },
        "preserved_audio_descriptor_distributions": {
            "orig": dist("orig", "audio", [k for k in AF if k not in EXPECTED_AUDIO_DIFF]),
            "port": dist("port", "audio", [k for k in AF if k not in EXPECTED_AUDIO_DIFF]),
        },
    }
    for d in diffs:
        key = f"{d['kind']}:{','.join(d['fields'])}"
        h = summary["video_diff_fields_histogram"] if d["kind"] == "video" else summary["audio_diff_fields_histogram"]
        h[key] = h.get(key, 0) + 1
    out = {"schema": "dgps4.par09.p09b.agent54.stream_extras.v1",
           "summary": summary, "diffs": diffs}
    os.makedirs(os.path.dirname(args.json_out) or ".", exist_ok=True)
    open(args.json_out, "w", encoding="utf-8").write(json.dumps(out, indent=1) + "\n")
    print(json.dumps(summary, indent=1))
    return 0 if not unexpected else 2


if __name__ == "__main__":
    raise SystemExit(main())
