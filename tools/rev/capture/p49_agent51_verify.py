#!/usr/bin/env python3
"""Agent-51 (helper p49): self-contained verifier for the text-only p49 bundle.

Usage::

    python tools/rev/capture/p49_agent51_verify.py --bundle analysis/rev/captures/agent51

Reads only files inside the bundle (no network, no game, no p02 branch) and
checks that every ``shots/*.png.b64`` decodes to a valid 960x540 PNG that
- matches its ``.png.sha256`` sidecar and manifest sha256/bytes/dims,
- matches the p02 ``trace.jsonl`` screenshot record at the manifest trace_seq
  (png_sha256, png_bytes, width, height, file),
- is <= 1 MiB, distinct, and that the trace itself matches its manifest sha256.
Exit code 0 on success, 1 on any failed check.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
import sys
from pathlib import Path


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def png_dims(blob: bytes) -> tuple[int, int]:
    if len(blob) < 24 or blob[:8] != b"\x89PNG\r\n\x1a\n" or blob[12:16] != b"IHDR":
        raise ValueError("not a PNG")
    w, h = struct.unpack(">II", blob[16:24])
    return int(w), int(h)


def verify(bundle: Path) -> dict:
    problems: list[str] = []
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            problems.append(f"{name}: {detail}")

    manifest_path = bundle / "golden_manifest.json"
    trace_path = bundle / "trace.jsonl"
    if not manifest_path.exists() or not trace_path.exists():
        return {"ok": False, "problems": ["missing golden_manifest.json or trace.jsonl"], "checks": []}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    trace_blob = trace_path.read_bytes()
    recs = [json.loads(line) for line in trace_blob.decode("utf-8").splitlines() if line.strip()]
    by_seq = {r.get("seq"): r for r in recs}

    check("trace_sha256", sha256_bytes(trace_blob) == manifest.get("trace", {}).get("sha256"),
          f"actual={sha256_bytes(trace_blob)} manifest={manifest.get('trace', {}).get('sha256')}")
    check("trace_record_count", len(recs) == manifest.get("trace", {}).get("record_count"),
          f"actual={len(recs)} manifest={manifest.get('trace', {}).get('record_count')}")
    check("trace_seq_contiguous", [r.get("seq") for r in recs] == list(range(1, len(recs) + 1)),
          f"records={len(recs)}")

    entries = manifest.get("curated_screenshots", [])
    check("curated_count_ge_6", len(entries) >= 6, f"count={len(entries)}")
    states = {e.get("state") for e in entries}
    check("distinct_states_ge_6", len(states) >= 6, f"distinct_states={len(states)}")

    raw_pngs = sorted(str(p.relative_to(bundle)) for p in bundle.rglob("*.png"))
    check("no_raw_png_files", not raw_pngs, f"found={raw_pngs[:4]}")

    seen_sha: set[str] = set()
    seen_b64: set[str] = set()
    max_bytes = 0
    total_decoded = 0
    for e in entries:
        tag = f"order={e.get('order')} stage={e.get('stage')}"
        rel = e.get("file", "")
        p = bundle / rel
        if not p.exists():
            problems.append(f"{tag}: missing {rel}")
            continue
        if p.suffix != ".b64":
            problems.append(f"{tag}: not a .b64 text file: {rel}")
            continue
        text = p.read_text(encoding="ascii")
        try:
            blob = base64.b64decode("".join(text.split()), validate=True)
        except Exception as ex:
            problems.append(f"{tag}: base64 decode failed: {ex}")
            continue
        sha = sha256_bytes(blob)
        size = len(blob)
        max_bytes = max(max_bytes, size)
        total_decoded += size
        if sha != e.get("sha256"):
            problems.append(f"{tag}: decoded sha {sha} != manifest {e.get('sha256')}")
        if size != e.get("bytes"):
            problems.append(f"{tag}: decoded bytes {size} != manifest {e.get('bytes')}")
        if sha256_bytes(p.read_bytes()) != e.get("b64_sha256"):
            problems.append(f"{tag}: b64 file sha mismatch")
        if size > 1048576:
            problems.append(f"{tag}: exceeds 1 MiB ({size})")
        side = bundle / "shots" / (e.get("png_name", "") + ".sha256")
        if not side.exists():
            problems.append(f"{tag}: missing sidecar {side.name}")
        elif side.read_text(encoding="ascii").split()[0] != sha:
            problems.append(f"{tag}: sidecar sha mismatch")
        try:
            dims = png_dims(blob)
        except Exception as ex:
            problems.append(f"{tag}: decoded PNG invalid: {ex}")
            dims = None
        if dims != (e.get("width"), e.get("height")):
            problems.append(f"{tag}: dims {dims} != manifest {(e.get('width'), e.get('height'))}")
        if dims != (960, 540):
            problems.append(f"{tag}: dims {dims} != 960x540")
        rec = by_seq.get(e.get("trace_seq"))
        if rec is None or rec.get("type") != "screenshot":
            problems.append(f"{tag}: no screenshot trace record at seq {e.get('trace_seq')}")
        else:
            if rec.get("png_sha256") != sha:
                problems.append(f"{tag}: trace png_sha256 mismatch")
            if rec.get("png_bytes") != size:
                problems.append(f"{tag}: trace png_bytes mismatch")
            if [rec.get("width"), rec.get("height")] != [e.get("width"), e.get("height")]:
                problems.append(f"{tag}: trace dims mismatch")
            if Path(str(rec.get("file", ""))).name != e.get("png_name"):
                problems.append(f"{tag}: trace file name {rec.get('file')} != {e.get('png_name')}")
            if rec.get("frame_sha256") != e.get("frame_sha256"):
                problems.append(f"{tag}: trace frame_sha256 mismatch")
        if sha in seen_sha:
            problems.append(f"{tag}: duplicate png sha256")
        seen_sha.add(sha)
        if e.get("b64_sha256") in seen_b64:
            problems.append(f"{tag}: duplicate b64 sha256")
        seen_b64.add(e.get("b64_sha256"))
        if e.get("golden_reference_tag"):
            score = e.get("golden_reference_score_measured")
            if not isinstance(score, (int, float)) or score > 0.20:
                problems.append(f"{tag}: golden reference score invalid {score}")

    check("all_entries_verified", not any("order=" in p for p in problems),
          f"entries={len(entries)} max_decoded_bytes={max_bytes} total_decoded_bytes={total_decoded}")

    state_path = bundle / "driver_state.json"
    if state_path.exists():
        st = json.loads(state_path.read_text(encoding="utf-8"))
        check("driver_state_has_stages", len(st.get("stages", {})) >= len(entries),
              f"state_stages={len(st.get('stages', {}))}")
    else:
        problems.append("missing driver_state.json")

    source_path = bundle / "golden_manifest_p02_source.json"
    if source_path.exists():
        src = json.loads(source_path.read_text(encoding="utf-8"))
        check("p02_source_sha256",
              sha256_bytes(source_path.read_bytes()) ==
              manifest.get("driver", {}).get("golden_manifest_sha256"),
              f"sha={sha256_bytes(source_path.read_bytes())}")
        check("p02_source_has_32_refs", len(src.get("curated_screenshots", [])) == 32,
              f"refs={len(src.get('curated_screenshots', []))}")
    else:
        problems.append("missing golden_manifest_p02_source.json")

    return {"ok": not problems, "problems": problems, "checks": checks,
            "summary": {"curated": len(entries), "distinct_states": len(states),
                        "total_decoded_bytes": total_decoded, "max_decoded_bytes": max_bytes}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="verify agent-51 p49 text-only capture bundle")
    ap.add_argument("--bundle", required=True)
    a = ap.parse_args(argv)
    res = verify(Path(a.bundle).resolve())
    print(json.dumps(res, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
