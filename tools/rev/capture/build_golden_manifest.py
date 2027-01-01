#!/usr/bin/env python3
"""Build the committed golden-capture bundle for task p02 from a raw capture run.

Inputs:
  --raw DIR       raw capture directory produced by dg_capture_agent.py /
                  dg_capture_interactive.py (contains trace.jsonl, env.json, shots/)
  --curation FILE curation table (tools/rev/capture/golden_curation.json)
  --out DIR       destination (analysis/rev/captures)

The script never invents data: every manifest field is either read from the raw
trace record, measured from the PNG bytes (size / dimensions / SHA-256), or the
human-written description from the curation table. It fails loudly if a curated
screenshot does not match its trace record.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import sys
from pathlib import Path

SCHEMA_MANIFEST = "dgps4.golden_manifest/1"
PNG_SIG = b"\x89PNG\r\n\x1a\n"


def png_dims(path: Path) -> tuple[int, int]:
    with path.open("rb") as f:
        head = f.read(24)
    if len(head) < 24 or head[:8] != PNG_SIG or head[12:16] != b"IHDR":
        raise ValueError(f"not a PNG: {path}")
    w, h = struct.unpack(">II", head[16:24])
    return int(w), int(h)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    recs = []
    with path.open("r", encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                recs.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"{path}:{ln}: bad JSON: {e}") from e
    return recs


def compact_input(r: dict) -> dict:
    keys = ("seq", "ts_utc", "t_ms", "action", "key", "vk", "scan", "hold_ms", "x", "y",
            "button", "mode", "wait_ms", "steps", "count")
    return {k: r[k] for k in keys if k in r}


def main(argv=None) -> int:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Build p02 golden capture bundle")
    ap.add_argument("--raw", required=True, help="raw capture dir (trace.jsonl, env.json, shots/)")
    ap.add_argument("--curation", default=str(here / "golden_curation.json"))
    ap.add_argument("--out", required=True, help="output dir (analysis/rev/captures)")
    a = ap.parse_args(argv)

    raw = Path(a.raw)
    out = Path(a.out)
    cur = json.loads(Path(a.curation).read_text(encoding="utf-8"))
    trace_path = raw / "trace.jsonl"
    env_path = raw / "env.json"
    raw_shots = raw / "shots"
    if not trace_path.exists():
        print(f"missing {trace_path}", file=sys.stderr)
        return 2

    recs = load_jsonl(trace_path)
    shot_recs: dict[str, dict] = {}
    marker_recs: dict[str, dict] = {}
    counts: dict[str, int] = {}
    for r in recs:
        t = r.get("type", "?")
        counts[t] = counts.get(t, 0) + 1
        if t == "screenshot":
            shot_recs[r["file"]] = r
        elif t == "marker":
            marker_recs[str(r.get("label") or r.get("tag") or "")] = r

    shots_out = out / "shots"
    shots_out.mkdir(parents=True, exist_ok=True)
    (out / "trace.jsonl").write_bytes(trace_path.read_bytes())
    if env_path.exists():
        (out / "env.json").write_bytes(env_path.read_bytes())

    manifest_entries = []
    total_bytes = 0
    problems = []
    for order, ent in enumerate(cur["entries"], 1):
        rel = ent["file"]
        src = raw / rel
        if not src.exists():
            problems.append(f"missing curated shot {src}")
            continue
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        blob = dst.read_bytes()
        size = len(blob)
        total_bytes += size
        sha = hashlib.sha256(blob).hexdigest()
        w, h = png_dims(dst)
        rec = shot_recs.get(rel)
        if rec is None:
            problems.append(f"{rel}: no screenshot record in trace")
            continue
        if rec.get("png_sha256") != sha:
            problems.append(f"{rel}: sha256 mismatch copy={sha} trace={rec.get('png_sha256')}")
        if rec.get("png_bytes") != size:
            problems.append(f"{rel}: bytes mismatch copy={size} trace={rec.get('png_bytes')}")
        if [w, h] != [rec.get("width"), rec.get("height")]:
            problems.append(f"{rel}: dims mismatch png={w}x{h} trace={rec.get('width')}x{rec.get('height')}")
        if size > 1048576:
            problems.append(f"{rel}: {size} bytes exceeds 1 MiB")
        manifest_entries.append({
            "order": order,
            "file": rel,
            "segment": ent["segment"],
            "description": ent["description"],
            "tag": rec.get("tag"),
            "trace_seq": rec.get("seq"),
            "ts_utc": rec.get("ts_utc"),
            "t_ms": rec.get("t_ms"),
            "width": w,
            "height": h,
            "bytes": size,
            "sha256": sha,
            "frame_sha256": rec.get("frame_sha256"),
            "stats": rec.get("stats"),
        })

    if problems:
        for p in problems:
            print("ERROR " + p, file=sys.stderr)
        return 1

    # Inputs that produced each curated screenshot: all `input` records after the
    # previous curated screenshot record and up to and including this one.
    seq_index = {r.get("seq"): i for i, r in enumerate(recs)}
    prev_idx = -1
    for me in manifest_entries:
        idx = seq_index[me["trace_seq"]]
        inputs = [compact_input(r) for r in recs[prev_idx + 1: idx + 1] if r.get("type") == "input"]
        me["inputs_since_previous_curated"] = {
            "count": len(inputs),
            "records": inputs,
        }
        prev_idx = idx

    segments = []
    for seg in cur["segments"]:
        files = [e["file"] for e in manifest_entries if e["segment"] == seg["id"]]
        segments.append({"id": seg["id"], "title": seg["title"], "capture_count": len(files), "files": files})

    env = {}
    if env_path.exists():
        env = json.loads(env_path.read_text(encoding="utf-8"))

    manifest = {
        "schema": SCHEMA_MANIFEST,
        "task": "p02",
        "trace_schema": cur["session"]["trace_schema"],
        "session": cur["session"],
        "trace": {
            "file": "trace.jsonl",
            "sha256": sha256_file(out / "trace.jsonl"),
            "bytes": (out / "trace.jsonl").stat().st_size,
            "record_count": len(recs),
            "record_type_counts": dict(sorted(counts.items())),
            "first_ts_utc": recs[0].get("ts_utc") if recs else None,
            "last_ts_utc": recs[-1].get("ts_utc") if recs else None,
        },
        "env_file": "env.json" if env_path.exists() else None,
        "env": env,
        "segments": segments,
        "curated_screenshots": manifest_entries,
        "curated_total_bytes": total_bytes,
        "curation_source": Path(a.curation).name,
        "raw_shot_count": cur["session"]["raw_shots"],
        "curated_shot_count": len(manifest_entries),
        "not_committed_note": cur["session"]["not_committed_note"],
    }
    (out / "golden_manifest.json").write_text(
        json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"curated={len(manifest_entries)} bytes={total_bytes} trace_records={len(recs)} segments={len(segments)}")
    print(f"manifest={(out / 'golden_manifest.json').stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
