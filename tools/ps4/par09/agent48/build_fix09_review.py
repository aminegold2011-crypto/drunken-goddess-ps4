#!/usr/bin/env python3
"""Build fix09 review evidence JSON for par09 helper agent-48.

Reads the independently executed logs and work products on this RDP and writes
a compact JSON evidence file under reports/evidence/par09/agent48/.
No original media or binaries are embedded; only hashes, counts and log tails.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
from collections import Counter
from pathlib import Path

ROOT = Path(r"C:\dgps4-a48")
WORK = ROOT / "work" / "par09"
REPO = ROOT / "repo"
WT = ROOT / "work" / "wt_fix09"
FFMPEG = r"C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe"
OUT = REPO / "reports" / "evidence" / "par09" / "agent48" / "fix09_review.json"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            h.update(c)
    return h.hexdigest()


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def head_tail(text: str, n: int = 8) -> list[str]:
    lines = [l for l in text.splitlines() if l.strip()]
    return lines[:n] + (["..."] + lines[-n:] if len(lines) > 2 * n else [])


manifest_fix = WT / "analysis" / "video" / "prepared_movies_manifest.json"
manifest_canon = WORK / "cand_manifest_370f53cf.json"
manifest_stale = WORK / "stale_manifest_main_1df0c144.json"
frag720 = WT / "analysis" / "video" / "video_fragment_uniform720.json"
fragmain = WT / "analysis" / "video" / "video_fragment.json"

fix = json.loads(manifest_fix.read_text(encoding="utf-8"))
canon = json.loads(manifest_canon.read_text(encoding="utf-8"))
regen = json.loads((WORK / "regen48" / "prepared_manifest_regen.json").read_text(encoding="utf-8"))

# --- regen comparison ---
fixv = {v["index"]: v for v in fix["videos"]}
canonv = {v["index"]: v for v in canon["videos"]}
regenv = {v["index"]: v for v in regen["videos"]}


def stream_copy_hash(path: Path, stream: str) -> str:
    p = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-map", stream,
                        "-c", "copy", "-f", "hash", "-hash", "sha256", "-"],
                       capture_output=True, text=True, timeout=120)
    return p.stdout.strip()


diffs = []
for i in range(85):
    r, c = regenv[i], canonv[i]
    if r["output"]["sha256"] != c["output"]["sha256"] or r["output"]["bytes"] != c["output"]["bytes"]:
        rp = WORK / "regen48" / "movies" / f"movie_{i:02d}.mp4"
        cp = WORK / "canon" / "movies" / f"movie_{i:02d}.mp4"
        audio_c = stream_copy_hash(cp, "0:a:0") if c["output"].get("has_audio") else ""
        audio_r = stream_copy_hash(rp, "0:a:0") if r["output"].get("has_audio") else ""
        vid_c = stream_copy_hash(cp, "0:v:0")
        vid_r = stream_copy_hash(rp, "0:v:0")
        diffs.append({
            "index": i,
            "canon_bytes": c["output"]["bytes"], "regen_bytes": r["output"]["bytes"],
            "delta_bytes": r["output"]["bytes"] - c["output"]["bytes"],
            "canon_sha256": c["output"]["sha256"], "regen_sha256": r["output"]["sha256"],
            "canon_video_stream_sha256": vid_c, "regen_video_stream_sha256": vid_r,
            "video_stream_differs": vid_c != vid_r,
            "audio_stream_identical": audio_c == audio_r,
        })

# top-level manifest diff (excluding videos/summary/recipe)
top_diffs = []
for k in sorted(set(regen) | set(canon)):
    if k in ("videos", "summary", "recipe"):
        continue
    if regen.get(k) != canon.get(k):
        top_diffs.append({"key": k, "regen": regen.get(k), "canon": canon.get(k)})
summary_diff = {}
for k in sorted(set(regen["summary"]) | set(canon["summary"])):
    if regen["summary"].get(k) != canon["summary"].get(k):
        summary_diff[k] = {"regen": regen["summary"].get(k), "canon": canon["summary"].get(k)}
recipe_diffs = sorted(k for k in set(regen.get("recipe", {})) | set(canon.get("recipe", {}))
                      if regen.get("recipe", {}).get(k) != canon.get("recipe", {}).get(k))
video_field_diffs = Counter()
for i in range(85):
    for k in set(regenv[i]) | set(canonv[i]):
        if regenv[i].get(k) != canonv[i].get(k):
            video_field_diffs[k] += 1

# --- runtime test log ---
rt = read(WORK / "fix09_rt_run.log")
rt_fail = [l for l in rt.splitlines() if l.startswith("FAIL ")]
rt_fatal = [l for l in rt.splitlines() if l.startswith("FATAL")]
rt_lines = Counter()
for l in rt_fail:
    m = re.search(r"runtime_tests\.cpp:(\d+):", l)
    if m:
        rt_lines[m.group(1)] += 1
rt_summary = [l for l in rt.splitlines() if re.match(r"^(checks=|failures=|foundation_failures=|lifecycle_failures=|fade_loop_error_failures=|renderer_failures=|audio_failures=|av_runtime_failures=|r25_|prepared_manifest_sha256=|pack_digest=|TESTS )", l)]
m = re.match(r"FAIL \(", rt)
rt_first_fail = rt_fail[:12]

# --- pytest log ---
pytest_canon = read(WORK / "fix09_pytest_canon_cache.log").strip().splitlines()
pytest_before = read(WORK / "fix09_pytest.log").strip().splitlines()

# --- command logs ---
def log_summary(path: Path, n=10):
    if not path.is_file():
        return None
    txt = read(path)
    return {"exists": True, "bytes": path.stat().st_size, "tail": head_tail(txt, n)}


out = {
    "row": "fix09 re-review (P09-A/P09-D related) by par09 helper agent-48",
    "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "candidate": {
        "branch": "origin/agent-1/fix09",
        "commit": "28aa3efddec47b59c20b23cf1b5eea4e3e058ede",
        "base_main": "46cf8cff",
        "reviewed_at_utc": "2027-01-01T04:16:22Z commit timestamp",
    },
    "host": {
        "os": "Windows Server 2022 build 20348",
        "cpu": "AMD EPYC 7763 64-Core Processor (2 cores / 4 logical processors)",
        "ffmpeg_sha256": sha(Path(FFMPEG)),
        "ffprobe_sha256": sha(Path(FFMPEG).with_name("ffprobe.exe")),
    },
    "manifest_and_fragments": {
        "fix09_manifest": {"path": str(manifest_fix), "bytes": manifest_fix.stat().st_size,
                           "sha256": sha(manifest_fix), "policy": fix.get("policy"),
                           "videos": len(fix.get("videos", [])),
                           "escalated": fix["summary"].get("escalated"),
                           "output_bytes": fix["summary"].get("output_bytes"),
                           "pack_digest_recorded": fix["summary"].get("pack_digest_sha256")},
        "canonical_manifest": {"bytes": manifest_canon.stat().st_size, "sha256": sha(manifest_canon)},
        "byte_identical_to_canonical": manifest_fix.read_bytes() == manifest_canon.read_bytes(),
        "stale_main_manifest": {"bytes": manifest_stale.stat().st_size, "sha256": sha(manifest_stale)},
        "fragments": {
            "uniform720": {"bytes": frag720.stat().st_size, "sha256": sha(frag720)},
            "video_fragment": {"bytes": fragmain.stat().st_size, "sha256": sha(fragmain)},
        },
    },
    "tests": {
        "pytest_with_canonical_cache_payloads": pytest_canon[-3:],
        "pytest_before_cache_payloads_present": pytest_before[-3:],
        "runtime_tests": {
            "build": "cmake -G Ninja -S work/wt_fix09/tests/runtime -B work/build_fix09_runtime -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ ; cmake --build ... --target dg_runtime_tests",
            "run_exe": "work/build_fix09_runtime/dg_runtime_tests.exe",
            "returncode": 1,
            "fail_lines": len(rt_fail),
            "fatal_lines": len(rt_fatal),
            "fatal_fixtures": rt_fatal,
            "fail_counts_by_line": dict(sorted(rt_lines.items(), key=lambda x: int(x[0]))),
            "first_fail_lines": rt_first_fail,
            "summary_lines": rt_summary,
            "stale_source_pins": {
                "tests/runtime/runtime_tests.cpp:77-78": "json.size()==165744 / sha 1df0c144...",
                "tests/runtime/runtime_tests.cpp:96-114": "copy 18 / remux 1 / transcode 66 / manifestBytes 165744 / sha 1df0c144 / 1280x720=66 / 1320x600=1 / 1920x1080=18 / output bytes 376766973",
                "tests/runtime/runtime_tests.cpp:119,218": "computed pack digest 0ad3fad8...",
                "tests/runtime/runtime_tests.cpp:138-146,178-181": "action-policy per-movie expectations",
                "tests/runtime/runtime_tests.cpp:1048-1052": "hardcoded manifest sha/pack digest in report output",
                "mutation fixtures": "9 compact-JSON replace patterns fail on 2-space pretty CRLF canonical manifest",
            },
        },
    },
    "build_movie_pack_verify_runs": {
        "default_cache_path_verify_only": {
            "command": "cd work/wt_fix09; python tools/ps4/build_movie_pack.py --verify-only --policy uniform720 --manifest analysis/video/prepared_movies_manifest.json --fragment analysis/video/video_fragment_uniform720.json --source-dir work/par09/orig_fresh --ffmpeg <ffmpeg 9.1> --ffprobe <ffprobe 9.1> --jobs 2",
            "setup": "canonical 85 payloads + 370f53cf manifest staged at C:/dgps4-cache/analysis/video_prepared_720 (default out_dir / fragment source_root)",
            "returncode": 0,
            "log": log_summary(WORK / "fix09_verify_default_cache.log", 8),
        },
        "canonical_staged_layout": {
            "command": "... --verify-only --out-dir work/par09/stage_layout48/uroot --manifest <canonical 370f53cf> --fragment analysis/video/video_fragment_uniform720.json ...",
            "setup": "uroot/movies contains 85 canonical mp4 + canonical prepared_movies_manifest.json (same layout as canonical PKG extract)",
            "returncode": 1,
            "error": "prepared manifest validation found 1 error(s): unexpected files in .../uroot/movies: ['prepared_movies_manifest.json']",
            "log": log_summary(WORK / "fix09_verify_staged.log", 5),
        },
        "clean_stage_without_manifest_at_custom_out_dir": {
            "command": "... --verify-only --out-dir work/par09/stage_layout48b/uroot --manifest <canonical 370f53cf> --fragment analysis/video/video_fragment_uniform720.json ...",
            "setup": "uroot/movies contains only 85 canonical mp4; manifest kept at repo path; fragment source_root is C:/dgps4-cache/analysis/video_prepared_720",
            "returncode": 1,
            "error": "existing fragment .../video_fragment_uniform720.json is stale (1 difference(s)): ERROR: existing fragment source_root differs from freshly derived value",
            "log": log_summary(WORK / "fix09_verify_cleanstage.log", 5),
        },
        "stale_manifest_negative_control": {
            "command": "... --verify-only --policy uniform720 --out-dir work/par09/stale_test48/out --manifest work/par09/stale_manifest_main_1df0c144.json --fragment work/par09/stale_fragment_main.json ...",
            "setup": "85 canonical mp4s + origin/main stale 1df0c144 manifest + main video_fragment.json",
            "returncode": 1,
            "error_summary": "prepared manifest validation found 66 error(s): policy action != uniform720; output.out_dir non-POSIX Windows path; videos[0] copy/1320x600/Main@L31; ...",
            "log": log_summary(WORK / "fix09_neg_stale.log", 8),
        },
    },
    "regen_on_agent48_host": {
        "command": "python work/wt_fix09/tools/ps4/prepare_movies.py --policy uniform720 --source-manifest work/wt_fix09/analysis/video/extracted_manifest.json --source-dir work/par09/orig_fresh --out-dir C:/dgps4-cache/analysis/video_prepared_720 --output-manifest work/par09/regen48/prepared_manifest_regen.json --generated-utc 2026-12-31T23:57:58Z --ffmpeg <9.1> --ffprobe <9.1> --jobs 6 --x264-threads 1",
        "returncode": 0,
        "summary": {
            "inputs": regen["summary"].get("inputs"), "outputs": regen["summary"].get("outputs"),
            "passed": regen["summary"].get("passed"), "escalated": regen["summary"].get("escalated"),
            "output_bytes_regen": regen["summary"].get("output_bytes"),
            "output_bytes_canonical": canon["summary"].get("output_bytes"),
            "pack_digest_regen": regen["summary"].get("pack_digest_sha256"),
            "pack_digest_canonical": canon["summary"].get("pack_digest_sha256"),
        },
        "regen_manifest": {"path": str(WORK / "regen48" / "prepared_manifest_regen.json"),
                           "bytes": (WORK / "regen48" / "prepared_manifest_regen.json").stat().st_size,
                           "sha256": sha(WORK / "regen48" / "prepared_manifest_regen.json"),
                           "generated_utc": regen.get("generated_utc"),
                           "wall_seconds_regen": regen["summary"].get("wall_seconds"),
                           "wall_seconds_canonical": canon["summary"].get("wall_seconds")},
        "payloads_identical": 85 - len(diffs),
        "payloads_differing": len(diffs),
        "differing_outputs": diffs,
        "manifest_summary_diffs": summary_diff,
        "manifest_top_level_diffs_excluding_videos_summary_recipe": top_diffs,
        "manifest_recipe_diffs": recipe_diffs,
        "manifest_video_record_field_diff_counts": dict(video_field_diffs),
        "host_determinism_probe": {
            "movie": 12,
            "command": "exact canonical ffmpeg_args from manifest video[12] on fresh original, run twice",
            "run_sha256": "b5b4b841e6150033168dc90f993bf44c858726ab19220a444ec48c7dfc9ff365",
            "runs_identical": True,
            "matches_canonical": False,
            "canonical_sha256": canonv[12]["output"]["sha256"],
            "note": "same pinned ffmpeg 9.1 binary, x264 core 165 r3223, identical SEI options; other fleet hosts (agent-25, agent-30: Intel Xeon Platinum 8573C, Server 2022 20348) report 85/85 regen identical to canonical; hypothesis: CPU/SIMD-dependent x264 output; not root-caused.",
        },
    },
}

OUT.write_text(json.dumps(out, indent=1, ensure_ascii=True) + "\n", encoding="utf-8")
print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
print("diffs:", [(d["index"], d["delta_bytes"], d["video_stream_differs"], d["audio_stream_identical"]) for d in diffs])
print("manifest summary diffs:", summary_diff)
print("video field diff counts:", dict(video_field_diffs))
print("pytest canon:", pytest_canon[-2:])
