#!/usr/bin/env python3
"""agent-26 (helper p49): pack a raw post-round capture run into the committed
text-only evidence bundle under analysis/rev/captures/p49_agent26/.

Raw outputs (PNG screenshots, p02 trace.jsonl, env.json) stay outside the repo
(ps4-git deliver refuses raw .png).  This tool copies only lossless text forms:

  bundle/
    manifest.json                  curated screen table + constants + trace ref
    verification.json              independent verifier report (--verify)
    trace.jsonl                    unmodified p02 interactive-agent trace
    driver_log.jsonl               driver events (JSONL)
    driver_state.json              driver state (stages + curated table)
    env.json                       p02 agent environment record
    seed_install.json              seed hashes (saves themselves not committed)
    golden_refs_p02_4x4.json       4x4 block-luma signatures of the 32 p02 golden PNGs
    shots/<NNN>_<name>.png.b64     base64 of each curated 960x540 PNG (76-col lines)
    shots/<NNN>_<name>.png.sha256  sha256 of the decoded PNG bytes

Credits: p02 harness (branch agent-6/p02) for the interactive capture agent,
golden reference frames and trace schema; agent-33/agent-51 for the 4x4
block-luma metric (diff_luma=12) and seeded-Continue route calibration.

Stdlib only (Python 3.10+).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import p49_agent26_postround as drvmod  # noqa: E402

BUNDLE_SCHEMA = "dgps4.agent26.p49_bundle/1"
MAX_SHOT_BYTES = 1048576
LINE = 76
FORBIDDEN_SUFFIXES = (
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".sav", ".exe", ".dll",
    ".pak", ".ucas", ".utoc", ".wav", ".ogg", ".mp3", ".mp4", ".zip", ".7z",
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def b64_lines(data: bytes, width: int = LINE) -> str:
    s = base64.b64encode(data).decode("ascii")
    return "\n".join(s[i:i + width] for i in range(0, len(s), width)) + "\n"


def compress_sig(sig: list[int]) -> tuple[str, str]:
    raw = bytes(max(0, min(255, v)) for v in sig)
    z = zlib.compress(raw, 9)
    return base64.b64encode(z).decode("ascii"), hashlib.sha256(raw).hexdigest()


def build_refs_file(golden_dir: Path) -> dict:
    shots_dir = golden_dir / "shots"
    if not shots_dir.is_dir():
        raise SystemExit(f"golden shots dir missing: {shots_dir}")
    files = sorted(shots_dir.glob("*.png"))
    if len(files) < 10:
        raise SystemExit(f"too few golden refs in {shots_dir}: {len(files)}")
    refs = {}
    for p in files:
        w, h, rgb = drvmod.decode_png_rgb(p)
        sig, bw, bh = drvmod.block_sig(rgb, w, h)
        sig_z, sig_sha = compress_sig(sig)
        refs[p.name] = {
            "png_sha256": sha256_file(p),
            "png_bytes": p.stat().st_size,
            "width": w,
            "height": h,
            "sig_blocks": [bw, bh],
            "sig_zlib_b64": sig_z,
            "sig_sha256": sig_sha,
        }
    return {
        "schema": "dgps4.agent26.p49_golden_refs/1",
        "source": "analysis/rev/captures/shots/*.png from origin/agent-6/p02 (32 golden 960x540 frames)",
        "method": "4x4 block mean luma RGB int(0.299R+0.587G+0.114B); score = fraction of blocks with |d|>12",
        "block": drvmod.SIG_BLOCK,
        "diff_luma": drvmod.SIG_DIFF_LUMA,
        "count": len(refs),
        "refs": refs,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="pack raw p49 agent-26 capture into text-only bundle")
    ap.add_argument("--raw", required=True, help="raw run output dir (with driver_state.json, trace.jsonl, shots/)")
    ap.add_argument("--bundle", required=True, help="bundle output dir (repo analysis/rev/captures/p49_agent26)")
    ap.add_argument("--golden-dir", required=True, help="p02 captures dir (contains shots/*.png)")
    ap.add_argument("--verify", action="store_true", help="run the independent verifier after packing")
    ap.add_argument("--task", default="p49")
    ap.add_argument("--agent", type=int, default=26)
    ap.add_argument("--exclude", action="append", default=[],
                    help="curated entry name to exclude from the bundle (repeatable)")
    args = ap.parse_args(argv)

    raw = Path(args.raw).resolve()
    bundle = Path(args.bundle).resolve()
    golden = Path(args.golden_dir).resolve()
    state_path = raw / "driver_state.json"
    if not state_path.exists():
        raise SystemExit(f"missing {state_path}")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    curated = state.get("curated", [])
    if args.exclude:
        curated = [c for c in curated if c.get("name") not in set(args.exclude)]
    if not curated:
        raise SystemExit("no curated screenshots in driver_state.json")
    trace_path = raw / "trace.jsonl"
    if not trace_path.exists():
        raise SystemExit(f"missing {trace_path}")
    trace = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    shot_recs = {r["file"]: r for r in trace if r.get("type") == "screenshot"}

    if bundle.exists():
        # only clean files this tool owns
        for sub in ("shots",):
            d = bundle / sub
            if d.exists():
                for p in d.iterdir():
                    if p.is_file() and (p.name.endswith(".png.b64") or p.name.endswith(".png.sha256")):
                        p.unlink()
    shots_dir = bundle / "shots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    manifest_shots = []
    seen_png_sha = {}
    errors = []
    for idx, c in enumerate(curated, 1):
        name = c["name"]
        raw_png = raw / c["file"]
        if not raw_png.exists():
            raise SystemExit(f"curated raw PNG missing: {raw_png}")
        png = raw_png.read_bytes()
        sha = sha256_bytes(png)
        if sha != c["sha256"]:
            raise SystemExit(f"sha mismatch for {raw_png}: state={c['sha256']} actual={sha}")
        if len(png) > MAX_SHOT_BYTES:
            raise SystemExit(f"{raw_png}: {len(png)} bytes > 1 MiB")
        w, h, rgb = drvmod.decode_png_rgb(raw_png)
        if (w, h) != (960, 540):
            raise SystemExit(f"{raw_png}: unexpected dims {w}x{h}")
        if raw_png.name not in {Path(f).name for f in shot_recs}:
            raise SystemExit(f"{raw_png.name} not present as screenshot record in trace.jsonl")
        trec = None
        for r in trace:
            if r.get("type") == "screenshot" and Path(str(r.get("file", ""))).name == raw_png.name:
                trec = r
                break
        if trec is None:
            errors.append(f"{name}: raw shot {raw_png.name} not found in trace screenshot records")
        elif trec.get("png_sha256") != sha or trec.get("width") != w or trec.get("height") != h:
            errors.append(f"{name}: trace record sha/dims mismatch for {raw_png.name}")
        if sha in seen_png_sha:
            errors.append(f"{name}: duplicate frame of {seen_png_sha[sha]}")
        seen_png_sha[sha] = name
        safe = "".join(ch if (ch.isalnum() or ch in "_-") else "_" for ch in name)[:48]
        png_name = f"{idx:02d}_{safe}.png"
        stem = png_name[:-4]
        (shots_dir / (stem + ".png.b64")).write_text(b64_lines(png), encoding="ascii", newline="\n")
        (shots_dir / (stem + ".png.sha256")).write_text(f"{sha}  {png_name}\n", encoding="ascii", newline="\n")
        rec = dict(c)
        rec.update({
            "order": idx,
            "png_name": png_name,
            "b64_file": f"shots/{stem}.png.b64",
            "sha_file": f"shots/{stem}.png.sha256",
            "b64_bytes": (shots_dir / (stem + ".png.b64")).stat().st_size,
            "raw_file": c["file"],
            "trace_png_sha256": trec.get("png_sha256") if trec else None,
            "trace_frame_sha256": trec.get("frame_sha256") if trec else None,
            "trace_tag": trec.get("tag") if trec else None,
        })
        manifest_shots.append(rec)
    if errors:
        raise SystemExit("pack errors: " + "; ".join(errors))

    # copy raw text artifacts unmodified
    for src_name, dst_name in (("trace.jsonl", "trace.jsonl"),
                               ("driver_log.jsonl", "driver_log.jsonl"),
                               ("env.json", "env.json"),
                               ("seed_install.json", "seed_install.json")):
        src = raw / src_name
        if src.exists():
            shutil.copyfile(src, bundle / dst_name)
    # driver_state.json: keep the full state, but align `curated` with the
    # bundle selection and record any excluded entries explicitly.
    bundle_state = dict(state)
    bundle_state["curated"] = curated
    if args.exclude:
        bundle_state["excluded_entries"] = sorted(set(args.exclude))
    (bundle / "driver_state.json").write_text(
        json.dumps(bundle_state, indent=2) + "\n", encoding="utf-8", newline="\n")
    if state.get("post_saves") is not None:
        (bundle / "post_saves.json").write_text(
            json.dumps(state["post_saves"], indent=2) + "\n", encoding="utf-8", newline="\n")

    refs = build_refs_file(golden)
    (bundle / "golden_refs_p02_4x4.json").write_text(
        json.dumps(refs, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")

    trace_sha = sha256_file(bundle / "trace.jsonl")
    manifest = {
        "schema": BUNDLE_SCHEMA,
        "task": args.task,
        "agent": args.agent,
        "role": "helper",
        "bundle": "analysis/rev/captures/p49_agent26",
        "summary": "Independent fresh-launch WARP capture on agent-26 of the original "
                   "exe seeded with the real post-round autosave: title (Continue lit) -> "
                   "Continue -> post-round exploration -> post-round pause -> settings "
                   "General/Sound/Language -> Drunken Deception -> Title confirm -> "
                   "title after autosave -> Continue -> exploration -> pause -> Drunken "
                   "Deception -> back -> ESC -> W holds x3 walking to the Fam Soule "
                   "exploration spot (golden 149_explore_w3). Stops before pressing E: "
                   "the E-Talk / search bar choose / result branch is agent-11's slice.",
        "constants": {
            "exe": drvmod.DEFAULT_EXE,
            "exe_sha256": drvmod.EXE_SHA256,
            "exe_bytes": 151393064,
            "game_args": "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash",
            "max_shot_bytes": MAX_SHOT_BYTES,
            "block": drvmod.SIG_BLOCK,
            "diff_luma": drvmod.SIG_DIFF_LUMA,
            "window": "UnrealWindow client area 960x540 via BitBlt in interactive console session",
            "input": "SendInput keyboard/mouse (p02 interactive capture agent)",
        },
        "seeds": {
            "source": "real post-round autosave written by the original game (agent-51 run 11:27:44Z); saves not committed",
            "GameData.sav": {"bytes": 3983, "sha256": "7dd9ed04d5e52ee05418696e34b30eaf6b0ef8d02f5b48d2319f3da3481e4853"},
            "SystemData.sav": {"bytes": 1866, "sha256": "7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0"},
        },
        "golden_refs": {
            "file": "golden_refs_p02_4x4.json",
            "sha256": sha256_file(bundle / "golden_refs_p02_4x4.json"),
            "count": refs["count"],
            "source": refs["source"],
        },
        "trace": {
            "file": "trace.jsonl",
            "schema": "dgps4.capture_trace/1",
            "sha256": trace_sha,
            "records": len(trace),
            "screenshots": sum(1 for r in trace if r.get("type") == "screenshot"),
            "inputs": sum(1 for r in trace if r.get("type") == "input"),
        },
        "driver_log": {
            "file": "driver_log.jsonl",
            "sha256": sha256_file(bundle / "driver_log.jsonl") if (bundle / "driver_log.jsonl").exists() else None,
            "events": state.get("events"),
        },
        "driver_state": {
            "file": "driver_state.json",
            "sha256": sha256_file(bundle / "driver_state.json"),
            "status": state.get("status"),
            "stages": sorted(state.get("stages", {}).keys()),
        },
        "curated_count": len(manifest_shots),
        "curated_states": len({s["state"] for s in manifest_shots}),
        "distinct_frame_sha256": len({s["sha256"] for s in manifest_shots}),
        "max_shot_bytes": max(s["bytes"] for s in manifest_shots),
        "total_png_bytes": sum(s["bytes"] for s in manifest_shots),
        "total_b64_bytes": sum(s["b64_bytes"] for s in manifest_shots),
        "shots": manifest_shots,
    }
    (bundle / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"packed": str(bundle), "shots": len(manifest_shots),
                      "total_png_bytes": manifest["total_png_bytes"],
                      "total_b64_bytes": manifest["total_b64_bytes"],
                      "manifest_sha256": sha256_file(bundle / "manifest.json")}))

    if args.verify:
        import subprocess
        r = subprocess.run([sys.executable, str(HERE / "p49_agent26_verify.py"),
                            "--bundle", str(bundle), "--write-verification"])
        return r.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
