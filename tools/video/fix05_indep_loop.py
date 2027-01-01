#!/usr/bin/env python3
"""Run the independent FDK parity probe across all extracted original movies."""
import json
import subprocess
import sys
from pathlib import Path

root = Path(r"C:\dgps4-a47\work\fix05\original_movies")
exe = Path(r"C:\dgps4-a47\work\fix05\aac\aac_parity.exe")
outdir = Path(r"C:\dgps4-a47\work\fix05\indep")
(outdir / "pcm").mkdir(parents=True, exist_ok=True)

movies = sorted(root.rglob("*.mp4"))
rows = []
for i, f in enumerate(movies):
    rel = f.relative_to(root).as_posix()
    pcm = outdir / "pcm" / f"{i}.pcm"
    p = subprocess.run([str(exe), str(f), str(pcm), "--no-limiter"],
                       capture_output=True, text=True, timeout=300)
    line = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "{}"
    try:
        res = json.loads(line)
    except Exception:
        res = {"parse_error": line[:200], "stderr": p.stderr[-200:], "rc": p.returncode}
    rows.append({"index": i, "rel": rel, "pcm": pcm.name if pcm.exists() else None,
                 "result": res})

with open(outdir / "indep.jsonl", "w", encoding="utf-8") as fh:
    for r in rows:
        fh.write(json.dumps(r) + "\n")
print("count", len(rows))
print("audio present", sum(1 for r in rows if r["result"].get("audioPresent")),
      "ok", sum(1 for r in rows if r["result"].get("ok")))
print("samples total", sum(r["result"].get("samples", 0) for r in rows),
      "pcm frames", sum(r["result"].get("pcmFramesPerCh", 0) for r in rows),
      "flushFrames", sum(r["result"].get("flushFrames", 0) for r in rows))
print("decodeErrors", sum(r["result"].get("decodeErrors", 0) for r in rows),
      "fillErrors", sum(r["result"].get("fillErrors", 0) for r in rows),
      "leftover", sum(r["result"].get("leftoverBytes", 0) for r in rows))
for r in rows[:3]:
    print(r["rel"], r["result"])
