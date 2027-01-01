#!/usr/bin/env python3
"""Verify a uniform720 prepared_movies_manifest.json against real movie payloads.

Agent-9, p93 P93-12.

The generator embeds run-volatile fields (generated_utc, summary.wall_seconds),
so the raw manifest sha256 differs per run (observed semantically-identical:
370f53cf a12 / 1251bc9d a30 / 4d279b5e a59).  Therefore this tool is
content-based, never raw-sha pinned except optionally via --expect-raw-sha256:

  * 85 entries, indices 0..84, action=="transcode", output 1280x720,
    verify flags (probe/decode/faststart/frames/fps/duration) all true;
  * each entry's output_relpath payload exists under the package root and its
    bytes + sha256 equal the manifest output record;
  * recomputes summary.pack_digest_sha256 from the canonical recipe
    "idx\\taction\\tinput.sha256\\toutput.sha256\\toutput.bytes\\n";
  * summary output_bytes == sum of real payload bytes;
  * policy == "uniform720", passed==85 failed==0 escalated==0.

Exit 0 only on full PASS.  A stale manifest (e.g. 1df0c144 / action-policy)
fails because its outputs/sizes do not match the shipped 85 uniform720 mp4s.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

DEFAULT_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
DEFAULT_OUTPUT_BYTES = 118386369
EXPECTED_ENTRIES = 85
EXPECTED_DIMS = (1280, 720)


def verify(manifest_path: Path, payload_root: Path, *,
           expect_pack_digest: str = DEFAULT_PACK_DIGEST,
           expect_output_bytes: int = DEFAULT_OUTPUT_BYTES) -> dict:
    raw = manifest_path.read_bytes()
    man = json.loads(raw.decode("utf-8"))
    videos = man.get("videos", [])
    errs: list[str] = []
    if len(videos) != EXPECTED_ENTRIES:
        errs.append(f"videos count {len(videos)} != {EXPECTED_ENTRIES}")
    if [v.get("index") for v in videos] != list(range(len(videos))):
        errs.append("indices are not 0..N-1 in order")
    lines: list[str] = []
    tot = 0
    resolutions = set()
    profiles = set()
    found_locations: dict[str, str] = {}
    for v in videos:
        idx = v.get("index")
        rel = v.get("output_relpath", "")
        name = f"movie_{int(idx):02d}.mp4"
        # Accept package layout (movies/movie_XX.mp4, assets/video/movie_XX.mp4)
        # or a bundle_v2 root (video/movie_XX.mp4, movie_XX.mp4).
        cands = [payload_root / rel, payload_root / "movies" / name,
                 payload_root / "assets" / rel, payload_root / "assets" / "video" / name,
                 payload_root / "video" / name, payload_root / name]
        p = next((c for c in cands if c.is_file()), None)
        if p is None:
            errs.append(f"[{idx}] payload not found for {rel}")
            continue
        found_locations[name] = str(p.relative_to(payload_root))
        b = p.read_bytes()
        sha = hashlib.sha256(b).hexdigest()
        o = v.get("output", {})
        tot += len(b)
        resolutions.add((o.get("width"), o.get("height")))
        profiles.add((o.get("profile"), o.get("level")))
        if len(b) != o.get("bytes") or sha != o.get("sha256"):
            errs.append(
                f"[{idx}] payload mismatch bytes={len(b)} vs {o.get('bytes')} "
                f"sha={sha[:12]} vs {str(o.get('sha256'))[:12]}"
            )
        if (o.get("width"), o.get("height")) != EXPECTED_DIMS:
            errs.append(f"[{idx}] dims {o.get('width')}x{o.get('height')}")
        if v.get("action") != "transcode":
            errs.append(f"[{idx}] action={v.get('action')}")
        if v.get("ok") is not True:
            errs.append(f"[{idx}] ok={v.get('ok')} errors={v.get('errors')}")
        vf = v.get("verify", {})
        for k in ("probe", "decode", "faststart", "frames", "fps", "duration"):
            if vf.get(k) is not True:
                errs.append(f"[{idx}] verify.{k}={vf.get(k)}")
        inp = v.get("input", {})
        lines.append(
            f"{idx}\t{v.get('action')}\t{inp.get('sha256')}\t{o.get('sha256')}\t{o.get('bytes')}\n"
        )

    digest = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
    s = man.get("summary", {})
    if digest != s.get("pack_digest_sha256"):
        errs.append(
            f"pack_digest mismatch recomputed={digest} summary={s.get('pack_digest_sha256')}"
        )
    if digest != expect_pack_digest:
        errs.append(f"pack_digest {digest} != expected {expect_pack_digest}")
    if s.get("passed") != EXPECTED_ENTRIES or s.get("failed") != 0 or s.get("escalated") != 0:
        errs.append(
            f"summary counts {s.get('passed')}/{s.get('failed')}/{s.get('escalated')}"
        )
    if tot != s.get("output_bytes"):
        errs.append(f"summary output_bytes {s.get('output_bytes')} != payload total {tot}")
    if tot != expect_output_bytes:
        errs.append(f"payload total {tot} != expected {expect_output_bytes}")
    if man.get("policy") != "uniform720":
        errs.append(f"policy={man.get('policy')!r} != 'uniform720'")

    return {
        "manifest": str(manifest_path),
        "manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "manifest_bytes": len(raw),
        "payload_root": str(payload_root),
        "entries": len(videos),
        "payload_total_bytes": tot,
        "resolutions": sorted(f"{w}x{h}" for w, h in resolutions),
        "profiles": sorted(f"{p}@L{lv}" for p, lv in profiles),
        "pack_digest_recomputed": digest,
        "pack_digest_summary": s.get("pack_digest_sha256"),
        "generated_utc": man.get("generated_utc"),
        "summary_wall_seconds": s.get("wall_seconds"),
        "sample_locations": dict(list(found_locations.items())[:3]),
        "errors": errs,
        "verdict": "PASS" if not errs else "FAIL",
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest")
    ap.add_argument("payload_root", help="package uroot, bundle_v2 dir, or movies dir")
    ap.add_argument("--expect-pack-digest", default=DEFAULT_PACK_DIGEST)
    ap.add_argument("--expect-output-bytes", type=int, default=DEFAULT_OUTPUT_BYTES)
    ap.add_argument("--json-out")
    a = ap.parse_args(argv)
    res = verify(Path(a.manifest), Path(a.payload_root),
                 expect_pack_digest=a.expect_pack_digest,
                 expect_output_bytes=a.expect_output_bytes)
    text = json.dumps(res, indent=2)
    if a.json_out:
        Path(a.json_out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if res["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
