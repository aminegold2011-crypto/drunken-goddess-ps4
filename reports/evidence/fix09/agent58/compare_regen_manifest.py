#!/usr/bin/env python3
"""Compare a fresh prepare_movies.py regen manifest against the committed
canonical 370f53cf manifest and emit a compact diff summary (no media bytes)."""
import hashlib
import json
import sys
from pathlib import Path

canon_path = Path(sys.argv[1])
regen_path = Path(sys.argv[2])
out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else None

canon_raw = canon_path.read_bytes()
regen_raw = regen_path.read_bytes()
canon = json.loads(canon_raw.decode("utf-8"))
regen = json.loads(regen_raw.decode("utf-8"))

def sha(b):
    return hashlib.sha256(b).hexdigest()

diffs = []
for i, (a, b) in enumerate(zip(canon["videos"], regen["videos"])):
    entry = {"index": i, "filename": a["filename"],
             "input_sha_match": a["input"]["sha256"] == b["input"]["sha256"],
             "input_bytes_match": a["input"]["bytes"] == b["input"]["bytes"],
             "output_sha_match": a["output"]["sha256"] == b["output"]["sha256"],
             "output_bytes_match": a["output"]["bytes"] == b["output"]["bytes"],
             "canonical_output_sha256": a["output"]["sha256"],
             "canonical_output_bytes": a["output"]["bytes"],
             "regen_output_sha256": b["output"]["sha256"],
             "regen_output_bytes": b["output"]["bytes"]}
    missing = [k for k in ("e04_action", "action", "verify", "ffmpeg_args")
               if a.get(k) != b.get(k)]
    entry["field_differences_non_hash"] = missing
    if not (entry["output_sha_match"] and entry["output_bytes_match"]) or missing:
        diffs.append(entry)

other_top = {}
for k in sorted(set(canon) | set(regen)):
    if k == "videos":
        continue
    if canon.get(k) != regen.get(k):
        other_top[k] = {"canonical": canon.get(k), "regen": regen.get(k)}

result = {
    "canonical": {"path": str(canon_path), "bytes": len(canon_raw),
                  "sha256": sha(canon_raw),
                  "generated_utc": canon.get("generated_utc"),
                  "wall_seconds": canon.get("summary", {}).get("wall_seconds"),
                  "out_dir": canon.get("output", {}).get("out_dir"),
                  "pack_digest_sha256":
                      canon.get("summary", {}).get("pack_digest_sha256"),
                  "output_bytes": canon.get("summary", {}).get("output_bytes")},
    "regen": {"path": str(regen_path), "bytes": len(regen_raw),
              "sha256": sha(regen_raw),
              "generated_utc": regen.get("generated_utc"),
              "wall_seconds": regen.get("summary", {}).get("wall_seconds"),
              "out_dir": regen.get("output", {}).get("out_dir"),
              "pack_digest_sha256":
                  regen.get("summary", {}).get("pack_digest_sha256"),
              "output_bytes": regen.get("summary", {}).get("output_bytes")},
    "videos_total": len(canon["videos"]),
    "videos_identical_output": len(canon["videos"]) - len(diffs),
    "videos_different_output": len(diffs),
    "different_indices": [d["index"] for d in diffs],
    "different_videos": diffs,
    "top_level_fields_differing": other_top,
}
text = json.dumps(result, indent=2) + "\n"
if out_path:
    out_path.write_text(text, encoding="utf-8")
print(text[:3000])
print("...written", out_path, len(text), "bytes" if out_path else "")
