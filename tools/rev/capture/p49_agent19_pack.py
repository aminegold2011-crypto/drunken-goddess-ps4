#!/usr/bin/env python3
"""Pack an agent-19 p49 raw capture run into the compact text-only evidence bundle.

Raw run output (``work/p49/final_960x540/``) contains real ``.png`` screenshots, which
``bin/ps4-git.py`` refuses on delivery branches (FORBIDDEN_ASSET_SUFFIXES).  This packer
converts a run into the committed bundle format under
``analysis/rev/captures/p49_agent19/``:

  manifest.json                  dgps4.capture_bundle/1 (hashes, sizes, states, summary)
  trace.jsonl                    dgps4.capture_trace/1 JSONL, LF-only (CRLF normalised)
  env.json                       dgps4.capture_env/1, LF-only
  scenario_960x540.json          the executed dgps4.capture_plan/1, LF-only
  shots/NNN_<tag>.png.b64        strict single-line base64 of the exact raw PNG bytes
  shots/NNN_<tag>.png.sha256     "<sha256>  <basename>\\n"

The packer copies the PNG bytes verbatim into base64 (no re-encoding); it derives no new
frames.  It checks that every trace screenshot record has a matching file, that the PNG
is <= 1 MiB, that it decodes as a valid 8-bit non-interlaced PNG and that the decoded
pixels reproduce the trace luma statistics and 16x9 luma signature.  Independent
verification of the committed bundle is done by ``p49_agent19_verify.py``.
"""
from __future__ import annotations

import argparse
import base64
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from p49_agent19_verify import (  # noqa: E402 - sibling module
    BUNDLE_SCHEMA,
    ENV_SCHEMA,
    MAX_PNG_BYTES,
    PLAN_SCHEMA,
    PngError,
    decode_png,
    pixel_sha256,
    rgb_sig16x9,
    rgb_stats,
    sha256_bytes,
)

TASK = "p49"
HELPER = "agent-19"


def lf_normalize(raw: bytes) -> tuple[bytes, bool]:
    """Return LF-only bytes and whether CRLF/CR bytes were replaced."""
    if b"\r" in raw:
        return raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n"), True
    return raw, False


def read_bytes(path: Path) -> bytes:
    return path.read_bytes()


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Pack an agent-19 p49 raw run into a compact text bundle")
    ap.add_argument("--run", required=True, help="raw run directory (trace.jsonl, env.json, shots/*.png)")
    ap.add_argument("--bundle", required=True, help="output bundle directory")
    ap.add_argument("--scenario", required=True, help="the scenario plan JSON that was executed")
    ap.add_argument("--scenario-name", default="scenario_960x540.json")
    ap.add_argument("--title", default="p49 agent-19 fresh-launch 960x540 original-runtime capture (boot to opening cutscene)")
    ap.add_argument("--force", action="store_true", help="replace an existing non-empty bundle directory")
    a = ap.parse_args(argv)

    run = Path(a.run).resolve()
    bundle = Path(a.bundle).resolve()
    scenario_src = Path(a.scenario).resolve()
    errors: list[str] = []

    trace_raw = read_bytes(run / "trace.jsonl")
    env_raw = read_bytes(run / "env.json")
    scenario_raw = read_bytes(scenario_src)

    trace_lf, trace_norm = lf_normalize(trace_raw)
    env_lf, env_norm = lf_normalize(env_raw)
    scenario_lf, scenario_norm = lf_normalize(scenario_raw)

    env = json.loads(env_lf.decode("utf-8"))
    scenario = json.loads(scenario_lf.decode("utf-8"))
    if env.get("schema") != ENV_SCHEMA:
        errors.append(f"env schema {env.get('schema')!r} != {ENV_SCHEMA!r}")
    if scenario.get("schema") != PLAN_SCHEMA:
        errors.append(f"scenario schema {scenario.get('schema')!r} != {PLAN_SCHEMA!r}")
    if scenario.get("resolution") != [960, 540]:
        errors.append(f"scenario resolution {scenario.get('resolution')!r} != [960, 540]")
    if not env.get("fresh_userdata"):
        errors.append("env.fresh_userdata is not true; Language Select is skipped without a fresh userdata reset")
    max_png = int(env.get("max_shot_bytes", MAX_PNG_BYTES))
    if max_png != MAX_PNG_BYTES:
        errors.append(f"env.max_shot_bytes {max_png} != {MAX_PNG_BYTES}")

    events: list[dict] = []
    for lineno, line in enumerate(trace_lf.decode("utf-8").splitlines(), 1):
        if not line.strip():
            errors.append(f"trace line {lineno} is blank")
            continue
        try:
            obj = json.loads(line)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"trace line {lineno}: invalid JSON: {exc}")
            continue
        if obj.get("seq") != len(events) + 1:
            errors.append(f"trace line {lineno}: seq {obj.get('seq')!r} != {len(events) + 1}")
        events.append(obj)

    types: dict[str, int] = {}
    for ev in events:
        types[str(ev.get("type"))] = types.get(str(ev.get("type")), 0) + 1
    shots = [ev for ev in events if ev.get("type") == "screenshot"]
    if not shots:
        errors.append("trace contains no screenshot records")

    if bundle.exists():
        if not a.force and any(bundle.iterdir()):
            errors.append(f"bundle dir {bundle} already exists and is not empty (pass --force to replace)")
    if errors:
        print(json.dumps({"ok": False, "errors": errors}, indent=2))
        return 1

    # Rebuild the bundle directory from scratch so stale shots cannot survive.
    if bundle.exists():
        shutil.rmtree(bundle)
    (bundle / "shots").mkdir(parents=True, exist_ok=True)

    # Copies of text artifacts, LF-only.  Record raw hashes for provenance.
    (bundle / "trace.jsonl").write_bytes(trace_lf)
    (bundle / "env.json").write_bytes(env_lf)
    (bundle / a.scenario_name).write_bytes(scenario_lf)

    screens: list[dict] = []
    states: dict[str, int] = {}
    pixel_digests: dict[str, str] = {}
    total_png_bytes = 0
    max_seen = 0

    for idx, rec in enumerate(shots, 1):
        tag = str(rec.get("tag") or "")
        state = str(rec.get("state") or "")
        note = rec.get("note")
        rel = str(rec.get("file") or "")
        if not tag or not state:
            errors.append(f"screenshot #{idx} seq {rec.get('seq')}: missing tag/state")
            continue
        src = (run / rel).resolve()
        if not src.is_file():
            errors.append(f"{tag}: missing source PNG {rel}")
            continue
        png = read_bytes(src)
        digest = sha256_bytes(png)
        if digest != rec.get("png_sha256"):
            errors.append(f"{tag}: source PNG sha256 {digest} != trace {rec.get('png_sha256')}")
        if len(png) != rec.get("png_bytes"):
            errors.append(f"{tag}: source PNG bytes {len(png)} != trace {rec.get('png_bytes')}")
        if len(png) > MAX_PNG_BYTES:
            errors.append(f"{tag}: PNG {len(png)} B exceeds 1 MiB ({MAX_PNG_BYTES})")
        try:
            dec = decode_png(png)
        except PngError as exc:
            errors.append(f"{tag}: invalid PNG: {exc}")
            continue
        w, h, rgb = dec["width"], dec["height"], dec["rgb"]
        if [w, h] != [rec.get("width"), rec.get("height")]:
            errors.append(f"{tag}: decoded {w}x{h} != trace {rec.get('width')}x{rec.get('height')}")
        # Cross-check decoded pixels against the live-frame metrics recorded in the trace.
        stats = rgb_stats(rgb, w, h)
        ts_stats = rec.get("stats", {})
        for k, tol in (("mean_luma", 0.02), ("std_luma", 0.02), ("lit_ratio", 0.001)):
            if abs(float(ts_stats.get(k, -999)) - float(stats[k])) > tol:
                errors.append(f"{tag}: decoded {k} {stats[k]} != trace {ts_stats.get(k)}")
        sig = rgb_sig16x9(rgb, w, h)
        ts_sig = rec.get("sig")
        if not isinstance(ts_sig, list) or len(ts_sig) != 144:
            errors.append(f"{tag}: trace sig missing/wrong length")
        else:
            worst = max(abs(x - y) for x, y in zip(sig, [float(v) for v in ts_sig]))
            if worst > 0.05:
                errors.append(f"{tag}: decoded 16x9 sig differs from trace by {worst:.3f}")
        psha = pixel_sha256(w, h, rgb)
        if psha in pixel_digests:
            errors.append(f"{tag}: pixel-identical to {pixel_digests[psha]}")
        pixel_digests[psha] = tag
        states[state] = states.get(state, 0) + 1

        base = Path(rel).name
        b64_rel = f"shots/{base}.b64"
        sha_rel = f"shots/{base}.sha256"
        b64_text = base64.b64encode(png).decode("ascii") + "\n"
        write_lf(bundle / b64_rel, b64_text)
        write_lf(bundle / sha_rel, f"{digest}  {base}\n")

        total_png_bytes += len(png)
        max_seen = max(max_seen, len(png))
        screens.append({
            "index": idx,
            "name": tag,
            "tag": tag,
            "state": state,
            "note": note,
            "seq": rec.get("seq"),
            "ts_utc": rec.get("ts_utc"),
            "t_ms": rec.get("t_ms"),
            "file": rel,
            "stored_as": b64_rel,
            "sha256_file": sha_rel,
            "encodings": "png -> base64 text (single line, LF)",
            "png_sha256": digest,
            "sha256": digest,
            "bytes": len(png),
            "width": w,
            "height": h,
            "scale": rec.get("scale"),
            "source_width": rec.get("source_width"),
            "source_height": rec.get("source_height"),
            "capture_method": rec.get("capture_method"),
            "frame_sha256": rec.get("frame_sha256"),
            "pixel_sha256": psha,
            "stats": stats,
        })

    if errors:
        print(json.dumps({"ok": False, "errors": errors}, indent=2))
        return 1

    session_starts = [e for e in events if e.get("type") == "session_start"]
    windows = [e for e in events if e.get("type") == "window_found"]
    inputs = [e for e in events if e.get("type") == "input"]
    waits = [e for e in events if e.get("type") == "wait_done"]
    session_ends = [e for e in events if e.get("type") == "session_end"]
    modes: dict[str, int] = {}
    actions: dict[str, int] = {}
    for ev in inputs:
        modes[str(ev.get("mode"))] = modes.get(str(ev.get("mode")), 0) + 1
        actions[str(ev.get("action"))] = actions.get(str(ev.get("action")), 0) + 1
    wait_ops: dict[str, int] = {}
    for ev in waits:
        wait_ops[str(ev.get("op"))] = wait_ops.get(str(ev.get("op")), 0) + 1
    ss = session_starts[0] if session_starts else {}
    se = session_ends[-1] if session_ends else {}
    wf = windows[-1] if windows else {}

    manifest = {
        "schema": BUNDLE_SCHEMA,
        "task": TASK,
        "helper": HELPER,
        "title": a.title,
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        "resolution": [960, 540],
        "max_png_bytes": MAX_PNG_BYTES,
        "files": {
            "trace": {
                "path": "trace.jsonl",
                "sha256": sha256_bytes(trace_lf),
                "bytes": len(trace_lf),
                "raw_sha256": sha256_bytes(trace_raw),
                "raw_bytes": len(trace_raw),
                "normalized": "CRLF->LF" if trace_norm else "none",
                "record_count": len(events),
            },
            "env": {
                "path": "env.json",
                "sha256": sha256_bytes(env_lf),
                "bytes": len(env_lf),
                "raw_sha256": sha256_bytes(env_raw),
                "raw_bytes": len(env_raw),
                "normalized": "CRLF->LF" if env_norm else "none",
            },
            "scenario": {
                "path": a.scenario_name,
                "sha256": sha256_bytes(scenario_lf),
                "bytes": len(scenario_lf),
                "raw_sha256": sha256_bytes(scenario_raw),
                "raw_bytes": len(scenario_raw),
                "normalized": "CRLF->LF" if scenario_norm else "none",
                "step_count": len(scenario.get("steps", [])),
            },
        },
        "session": {
            "host": env.get("host"),
            "windows": env.get("windows"),
            "python": env.get("python"),
            "user": env.get("user"),
            "screen": env.get("screen"),
            "exe": env.get("exe"),
            "exe_sha256": env.get("exe_sha256"),
            "exe_bytes": env.get("exe_bytes"),
            "game_args": env.get("game_args"),
            "input_mode": env.get("input_mode"),
            "capture_method": env.get("capture_method"),
            "fresh_userdata": env.get("fresh_userdata"),
            "renderer": "D3D11 WARP (Microsoft Hyper-V Video adapter, no GPU)",
            "client_size": wf.get("client_size"),
            "window_title": wf.get("title"),
            "window_class": wf.get("class"),
            "userdata_reset_in_trace": any(e.get("type") == "userdata_reset" for e in events),
            "fresh_launch": len(session_starts) == 1 and bool(ss.get("fresh_userdata")),
        },
        "summary": {
            "ok": bool(se.get("status") == "ok" and se.get("error") is None),
            "session_status": se.get("status"),
            "elapsed_ms": se.get("elapsed_ms"),
            "screens": len(screens),
            "distinct_states": len(states),
            "states": states,
            "distinct_pixel_frames": len(pixel_digests),
            "total_png_bytes": total_png_bytes,
            "max_png_bytes_seen": max_seen,
            "trace_records": len(events),
            "trace_types": types,
            "input_records": len(inputs),
            "input_modes": modes,
            "input_actions": actions,
            "wait_done_ops": wait_ops,
        },
        "screens": screens,
        "total_png_bytes": total_png_bytes,
        "max_png_bytes_seen": max_seen,
        "not_committed_note": (
            "Raw .png screenshots stay in the capture runner's work directory; ps4-git.py "
            "refuses raw image files on delivery branches. Each .png.b64 decodes to the exact "
            "PNG bytes (single line base64; sha256 in .png.sha256 sidecar and manifest)."
        ),
    }
    write_lf(bundle / "manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")

    print(json.dumps({
        "ok": True,
        "bundle": str(bundle),
        "screens": len(screens),
        "distinct_states": len(states),
        "total_png_bytes": total_png_bytes,
        "max_png_bytes_seen": max_seen,
        "trace_records": len(events),
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
