#!/usr/bin/env python3
"""fix05 agent-8 helper: decode all 85 ORIGINAL movies with the p95 OpenH264
hook (patched for ctts/B-frame presentation order) and compare the first and
last decoded YUV420p frames byte-for-byte with FFmpeg libavcodec.

Inputs:
  --manifest  original movie extraction manifest (tools/video/extract_video.py
              output with videos[].index/filename/extracted_path)
  --probe     decode_probe built from tools/video/fix05_agent8_decode_probe.cpp
  --ffmpeg    ffmpeg executable used as the independent reference decoder
  --work-dir  scratch directory for raw YUV frames and results JSON

The script never copies original media into the repository; only hashes and
frame counts are recorded in results.json.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import subprocess
import sys
import time


def run_one(v: dict, probe: str, ffmpeg: str, tmp: str) -> dict:
    idx = v["index"]
    path = v["extracted_path"]
    tag = f"m{idx}"
    res = {
        "index": idx,
        "filename": v["filename"],
        "bytes": v.get("bytes"),
        "sha256": v.get("sha256"),
    }
    try:
        p = subprocess.run(
            [probe, "yuv420p", tmp, tag, "0,last", path],
            capture_output=True, text=True, timeout=1800,
        )
        out = p.stdout
        res["probe_exit"] = p.returncode
        m = re.search(r"open_ok=(\d+)", out)
        res["open_ok"] = bool(m and m.group(1) == "1")
        if not res["open_ok"]:
            e = re.search(r"error=(.*)", out)
            res["error"] = e.group(1).strip() if e else "unknown"
            return res
        info: dict = {}
        for key in ("width", "height", "fps", "frameCount", "frameBytes"):
            mm = re.search(key + r"=([^\s]+)", out)
            if mm:
                info[key] = float(mm.group(1)) if key == "fps" else int(mm.group(1))
        res["info"] = info
        frames: dict = {}
        for mm in re.finditer(
            r"frame=(\d+) ok=(\d+)(?: bytes=(\d+) file=([^\s]+))?(?: error=(.*))?",
            out,
        ):
            frames[int(mm.group(1))] = {
                "ok": mm.group(2) == "1",
                "bytes": int(mm.group(3)) if mm.group(3) else None,
                "file": mm.group(4),
                "error": mm.group(5),
            }
        res["frames"] = frames
        last = info.get("frameCount", 0) - 1
        size = info.get("frameBytes", 0)
        hook = {}
        for fi in (0, last):
            fr = frames.get(fi, {})
            if fr.get("ok") and fr.get("file"):
                data = open(fr["file"], "rb").read()
                hook[fi] = {
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "bytes": len(data),
                }
                os.remove(fr["file"])
            else:
                hook[fi] = {"error": fr.get("error", "missing frame result")}
        res["hook"] = hook
        sel = f"select=eq(n\\,0)+eq(n\\,{last})"
        fp = subprocess.run(
            [ffmpeg, "-v", "error", "-i", path, "-vf", sel, "-fps_mode",
             "passthrough", "-f", "rawvideo", "-pix_fmt", "yuv420p", "pipe:1"],
            capture_output=True, timeout=1800,
        )
        res["ffmpeg_exit"] = fp.returncode
        if fp.returncode != 0:
            res["ffmpeg_error"] = fp.stderr.decode("utf-8", "replace")[:400]
            return res
        data = fp.stdout
        res["ffmpeg_bytes"] = len(data)
        if size and len(data) >= 2 * size:
            compare = {}
            for n, fi in enumerate((0, last)):
                chunk = data[n * size:(n + 1) * size]
                ref = hashlib.sha256(chunk).hexdigest()
                h = hook.get(fi, {})
                compare[str(fi)] = {
                    "ffmpeg_sha256": ref,
                    "match": h.get("sha256") == ref,
                }
            res["compare"] = compare
        else:
            res["compare_error"] = (
                f"unexpected ffmpeg bytes {len(data)} expected {2 * size}"
            )
    except Exception as exc:  # noqa: BLE001
        res["exception"] = repr(exc)
    return res


def main() -> int:
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--probe", required=True)
    ap.add_argument("--ffmpeg", default=os.environ.get("DG_FFMPEG", "ffmpeg"))
    ap.add_argument("--work-dir", default=os.path.join(root, "work", "fix05_agent8_all85"))
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    tmp = os.path.join(args.work_dir, "frames")
    os.makedirs(tmp, exist_ok=True)
    manifest = json.load(open(args.manifest, encoding="utf-8"))
    videos = manifest["videos"]

    start = time.time()
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(run_one, v, args.probe, args.ffmpeg, tmp): v["index"] for v in videos}
        for fut in concurrent.futures.as_completed(futs):
            r = fut.result()
            results.append(r)
            ok = r.get("open_ok") and all(
                c.get("match") for c in r.get("compare", {}).values()
            ) and len(r.get("compare", {})) == 2
            print(
                f"[{len(results):2d}/{len(videos)}] m{r['index']:02d} {r['filename']}: "
                f"{'OK' if ok else 'FAIL'} info={r.get('info')} "
                f"err={r.get('error') or r.get('exception') or r.get('compare_error') or ''}",
                flush=True,
            )
    results.sort(key=lambda r: r["index"])
    summary = {
        "probe": args.probe,
        "ffmpeg": args.ffmpeg,
        "workers": args.workers,
        "elapsed_seconds": round(time.time() - start, 1),
        "movies": len(results),
        "open_ok": sum(1 for r in results if r.get("open_ok")),
        "open_failed": [r["index"] for r in results if not r.get("open_ok")],
        "frame0_matches": sum(
            1 for r in results if r.get("compare", {}).get("0", {}).get("match")
        ),
        "last_matches": sum(
            1
            for r in results
            if r.get("compare", {})
            .get(str(r.get("info", {}).get("frameCount", 0) - 1), {})
            .get("match")
        ),
        "mismatches": [
            r["index"]
            for r in results
            if r.get("open_ok")
            and not all(c.get("match") for c in r.get("compare", {}).values())
        ],
        "results": results,
    }
    out_path = os.path.join(args.work_dir, "results.json")
    json.dump(summary, open(out_path, "w", encoding="utf-8"), indent=1)
    print("SUMMARY", json.dumps({k: v for k, v in summary.items() if k != "results"}))
    return 0 if (summary["open_ok"] == len(results) and not summary["mismatches"]) else 1


if __name__ == "__main__":
    sys.exit(main())
