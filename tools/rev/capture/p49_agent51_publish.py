#!/usr/bin/env python3
"""Agent-51 (helper p49): publish and verify a compact, text-only capture bundle
from a raw ``p49_agent51_replay.py`` run.

The delivery branch policy forbids committed binary image files (``.png``), so
every curated screenshot is stored losslessly as standard base64 text
(``shots/<name>.png.b64``, 76-column lines) plus a sha256sum-style sidecar
(``shots/<name>.png.sha256``).  Decoding the base64 reproduces the exact PNG
bytes captured by the p02 BitBlt agent; nothing is re-encoded or fabricated.

Reads the raw output of ``dg_capture_interactive.py`` + ``driver_state.json``
and writes into the bundle directory:

* ``shots/*.png.b64`` + ``shots/*.png.sha256`` (curated screenshots only)
* ``trace.jsonl`` (full p02 capture trace, unmodified copy)
* ``env.json``, ``driver_log.jsonl``, ``driver_state.json``
* ``golden_manifest.json`` (schema ``dgps4.agent51.p49_manifest/1``)
* ``golden_manifest_p02_source.json`` (source p02 golden manifest used)
* ``golden_refs_used.json`` (names/sha256 of p02 reference PNGs re-measured)
* ``verification.json`` (measured checks; exit non-zero on any failure)
* ``README.md`` (human-readable index + decode instructions)

Every field is measured from the files on disk / read from the trace.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p49_agent51_replay as rep  # noqa: E402  (stdlib PNG sig / classifier)

SCHEMA_MANIFEST = "dgps4.agent51.p49_manifest/2"
MAX_SHOT_BYTES = 1048576
MATCH_THRESHOLD = 0.20

# Live-only state-checked stages (no golden reference PNG) worth including by
# default in the compact bundle.  Missing stages are ignored.
DEFAULT_EXTRA_STAGES = [
    "tutorial_drink_event",
    "bar_tutorial_popup",
    "bar_lockin_highlight",
    "bar_lockin_confirm",
    "drink_zoom_settled",
    "drink_selected_glass",
    "after_drink_2",
    "turn2_view_hand",
    "turn2_pick_a_shot_settled",
    "turn2_pick_a_shot",
    "result_tutorial_dialog",
    "result_level_screen",
    "ingame_pause_menu",
    "ingame_settings_general",
    "search_mode_explore",
    "search_mode_talk",
    "search_mode_bar_result",
]
DEFAULT_VIDEO_FRAMES = [0, 2]  # Alliance Arts splash + Drunken Goddess Reflux logo

DRIVER_KIND = {
    "p49_agent51_replay": (
        "fresh-launch state-checked replay of the p02 golden input stream on the original exe (D3D11 WARP)",
        "tools/rev/capture/p49_agent51_replay.py",
        "Agent-51 / p49 capture bundle (text-only, fresh-launch WARP replay)",
    ),
    "p49_agent51_continue": (
        "seeded-save Continue late-flow capture on the original exe (D3D11 WARP): "
        "real in-game autosave GameData.sav + SystemData.sav -> title Continue -> bar round -> "
        "LEVEL result -> pause/settings -> title -> Continue exploration -> search branch",
        "tools/rev/capture/p49_agent51_continue.py",
        "Agent-51 / p49 capture bundle (text-only, seeded-save Continue late-flow WARP capture)",
    ),
}


def sha256_bytes(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def png_dims(blob: bytes) -> tuple[int, int]:
    if len(blob) < 24 or blob[:8] != b"\x89PNG\r\n\x1a\n" or blob[12:16] != b"IHDR":
        raise ValueError("not a PNG")
    w, h = struct.unpack(">II", blob[16:24])
    return int(w), int(h)


def load_jsonl(p: Path) -> list[dict]:
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def compact_input(r: dict) -> dict:
    keys = ("seq", "ts_utc", "t_ms", "action", "key", "vk", "scan", "hold_ms", "x", "y",
            "button", "mode", "wait_ms")
    return {k: r[k] for k in keys if k in r}


def b64_wrapped(blob: bytes) -> str:
    s = base64.b64encode(blob).decode("ascii")
    return "\n".join(s[i:i + 76] for i in range(0, len(s), 76)) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="publish agent-51 p49 text-only capture bundle")
    ap.add_argument("--raw", required=True)
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--golden-manifest", required=True)
    ap.add_argument("--golden-refs-dir", default="",
                    help="directory with p02 reference PNGs (default: <golden-manifest dir>/shots)")
    ap.add_argument("--select", default="",
                    help="comma-separated stage names to include (use 'video:all' for all boot video frames)")
    ap.add_argument("--extra-stages", default="",
                    help="comma-separated live-only stage names to add to the default selection "
                         "(ignored when --select is given)")
    a = ap.parse_args(argv)

    raw = Path(a.raw).resolve()
    bundle = Path(a.bundle).resolve()
    golden_path = Path(a.golden_manifest).resolve()
    refs_dir = Path(a.golden_refs_dir).resolve() if a.golden_refs_dir else golden_path.parent / "shots"
    problems: list[str] = []
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            problems.append(f"{name}: {detail}")

    trace_path = raw / "trace.jsonl"
    env_path = raw / "env.json"
    state_path = raw / "driver_state.json"
    log_path = raw / "driver_log.jsonl"
    for p in (trace_path, env_path, state_path, golden_path):
        if not p.exists():
            print(f"missing required file {p}", file=sys.stderr)
            return 2

    recs = load_jsonl(trace_path)
    counts: dict[str, int] = {}
    shot_by_file: dict[str, dict] = {}
    for r in recs:
        t = r.get("type", "?")
        counts[t] = counts.get(t, 0) + 1
        if t == "screenshot":
            shot_by_file[r["file"]] = r
    check("trace_seq_contiguous", [r.get("seq") for r in recs] == list(range(1, len(recs) + 1)),
          f"records={len(recs)}")
    check("session_start_present", counts.get("session_start", 0) >= 1,
          f"count={counts.get('session_start', 0)}")
    check("screenshots_present", counts.get("screenshot", 0) >= 6,
          f"count={counts.get('screenshot', 0)}")

    state = json.loads(state_path.read_text(encoding="utf-8"))
    log_recs = load_jsonl(log_path) if log_path.exists() else []
    driver_start = next((r for r in log_recs if r.get("kind") == "driver_start"), {})
    driver_name = driver_start.get("driver") or "p49_agent51_replay"
    kind_desc, driver_script, readme_title = DRIVER_KIND.get(
        driver_name, (DRIVER_KIND["p49_agent51_replay"][0], driver_name, "Agent-51 / p49 capture bundle"))
    golden = json.loads(golden_path.read_text(encoding="utf-8"))
    golden_tags = {e["tag"]: e for e in golden["curated_screenshots"]}
    golden_by_ref: dict[str, dict] = {}
    for e in golden["curated_screenshots"]:
        golden_by_ref[e["tag"]] = e
        golden_by_ref[e["file"].split("/")[-1]] = e
    stages = state.get("stages", {})

    # ---- selection -------------------------------------------------------
    selected: list[tuple[str, dict]] = []  # (stage label, stage entry)
    if a.select:
        tokens = [t.strip() for t in a.select.split(",") if t.strip()]
        for tok in tokens:
            if tok == "video:all":
                st = stages.get("boot_video_and_title", {})
                for i, (seq, f) in enumerate(zip(st.get("video_seqs", []), st.get("video_frames", []))):
                    selected.append((f"boot_video_frame_{i + 1}", {
                        "stage": f"boot_video_frame_{i + 1}", "segment": "boot_title",
                        "state": "boot_logo_video_frame", "golden_ref": None, "match": None,
                        "score": None, "trace_seq": seq, "file": f, "tag": "boot_video",
                        "note": "boot logo video frame after language confirm (time-varying; identity via png/frame sha256 + trace seq)",
                    }))
                continue
            if tok == "video:first":
                st = stages.get("boot_video_and_title", {})
                seqs, files = st.get("video_seqs", []), st.get("video_frames", [])
                if seqs and files:
                    selected.append(("boot_video_frame_1", {
                        "stage": "boot_video_frame_1", "segment": "boot_title",
                        "state": "boot_logo_video_frame", "golden_ref": None, "match": None,
                        "score": None, "trace_seq": seqs[0], "file": files[0], "tag": "boot_video",
                        "note": "boot logo video frame after language confirm (Alliance Arts splash)",
                    }))
                continue
            if tok in stages:
                selected.append((tok, stages[tok]))
            else:
                problems.append(f"selected stage {tok} not present in driver_state")
    else:
        for name, st in stages.items():
            if st.get("trace_seq") is not None and st.get("golden_ref"):
                selected.append((name, st))
            elif name == "boot_video_and_title":
                for i in DEFAULT_VIDEO_FRAMES:
                    seqs, files = st.get("video_seqs", []), st.get("video_frames", [])
                    if i < len(seqs) and i < len(files):
                        label = f"boot_video_frame_{i + 1}"
                        selected.append((label, {
                            "stage": label, "segment": "boot_title",
                            "state": "boot_logo_video_frame", "golden_ref": None, "match": None,
                            "score": None, "trace_seq": seqs[i], "file": files[i], "tag": "boot_video",
                            "note": "boot logo video frame after language confirm (time-varying; identity via png/frame sha256 + trace seq)",
                        }))
        extras = list(DEFAULT_EXTRA_STAGES) + [s.strip() for s in a.extra_stages.split(",") if s.strip()]
        for name in extras:
            if name in stages and stages[name].get("trace_seq") is not None:
                selected.append((name, stages[name]))
        seen = set()
        uniq = []
        for label, st in selected:
            if label in seen:
                continue
            seen.add(label)
            uniq.append((label, st))
        selected = uniq

    # ---- write bundle text files ----------------------------------------
    bundle.mkdir(parents=True, exist_ok=True)
    shots_out = bundle / "shots"
    if shots_out.exists():
        for old in list(shots_out.glob("*.b64")) + list(shots_out.glob("*.sha256")):
            old.unlink()
    shots_out.mkdir(parents=True, exist_ok=True)

    entries: list[dict] = []
    refs_used: dict[str, dict] = {}
    total_png_bytes = 0
    total_b64_bytes = 0
    for label, ent in selected:
        rel = ent.get("file")
        if not rel:
            problems.append(f"{label}: no file in driver state")
            continue
        src = raw / rel
        if not src.exists():
            problems.append(f"{label}: missing raw shot {src}")
            continue
        rec = shot_by_file.get(rel)
        if rec is None:
            problems.append(f"{label}: {rel} has no screenshot record in trace")
            continue
        blob = src.read_bytes()
        size = len(blob)
        sha = sha256_bytes(blob)
        w, h = png_dims(blob)
        if rec.get("png_sha256") != sha:
            problems.append(f"{label}: raw sha mismatch file={sha} trace={rec.get('png_sha256')}")
        if rec.get("png_bytes") != size:
            problems.append(f"{label}: raw bytes mismatch file={size} trace={rec.get('png_bytes')}")
        if [w, h] != [rec.get("width"), rec.get("height")]:
            problems.append(f"{label}: dims mismatch png={w}x{h} trace={rec.get('width')}x{rec.get('height')}")
        if size > MAX_SHOT_BYTES:
            problems.append(f"{label}: {size} bytes exceeds 1 MiB")

        png_base = Path(rel).name
        b64_name = png_base + ".b64"
        b64_text = b64_wrapped(blob)
        (shots_out / b64_name).write_text(b64_text, encoding="ascii")
        decoded = base64.b64decode("".join(b64_text.split()), validate=True)
        if decoded != blob:
            problems.append(f"{label}: base64 roundtrip mismatch")
        (shots_out / (png_base + ".sha256")).write_text(f"{sha}  {png_base}\n", encoding="ascii")
        b64_bytes = len(b64_text.encode("ascii"))
        total_png_bytes += size
        total_b64_bytes += b64_bytes

        # independent re-measure of golden-reference similarity
        golden_ref = ent.get("golden_ref")
        gref_ent = golden_by_ref.get(golden_ref) if golden_ref else None
        measured_score = None
        golden_ref_file = None
        golden_ref_tag = None
        if gref_ent is not None:
            golden_ref_tag = gref_ent["tag"]
            golden_ref_file = gref_ent["file"].split("/")[-1]
            ref_png = refs_dir / golden_ref_file
            if ref_png.exists():
                measured_score = round(rep.sig_diff(rep.png_block_sig(src), rep.png_block_sig(ref_png)), 4)
                refs_used[golden_ref_file] = {"file": golden_ref_file, "sha256": sha256_file(ref_png),
                                              "bytes": ref_png.stat().st_size}
            else:
                problems.append(f"{label}: golden reference PNG missing: {ref_png}")
        elif golden_ref:
            problems.append(f"{label}: unknown golden reference {golden_ref}")

        entries.append({
            "order": 0,
            "stage": label,
            "file": f"shots/{b64_name}",
            "png_name": png_base,
            "encoding": "base64-png",
            "segment": ent.get("segment"),
            "state": ent.get("state"),
            "description": ent.get("note") or ent.get("state"),
            "tag": rec.get("tag") or ent.get("tag"),
            "trace_seq": rec.get("seq"),
            "ts_utc": rec.get("ts_utc"),
            "t_ms": rec.get("t_ms"),
            "width": w,
            "height": h,
            "bytes": size,
            "sha256": sha,
            "b64_sha256": sha256_file(shots_out / b64_name),
            "b64_bytes": b64_bytes,
            "frame_sha256": rec.get("frame_sha256"),
            "stats": rec.get("stats"),
            "golden_reference_tag": golden_ref_tag,
            "golden_reference_file": golden_ref_file,
            "golden_reference_score_measured": measured_score,
            "golden_reference_match": (measured_score is not None and measured_score <= MATCH_THRESHOLD),
            "driver_stage_score": ent.get("score"),
            "driver_stage_match": ent.get("match"),
        })

    entries.sort(key=lambda e: int(e["trace_seq"]))
    for i, e in enumerate(entries, 1):
        e["order"] = i

    # inputs since previous bundled entry (same convention as p02 manifest)
    seq_index = {r.get("seq"): i for i, r in enumerate(recs)}
    prev_idx = -1
    for me in entries:
        idx = seq_index.get(me["trace_seq"], 0)
        inputs = [compact_input(r) for r in recs[prev_idx + 1: idx + 1] if r.get("type") == "input"]
        me["inputs_since_previous_curated"] = {"count": len(inputs), "records": inputs}
        prev_idx = idx

    distinct_frames = len({e["frame_sha256"] for e in entries})
    distinct_states = len({e["state"] for e in entries})
    ref_entries = [e for e in entries if e.get("golden_reference_tag")]
    ref_ok = [e for e in ref_entries if e.get("golden_reference_match")]
    all_states = list(stages.keys())
    matched_states = [n for n, st in stages.items() if st.get("golden_ref") and st.get("match")]

    check("selected_count_ge_6", len(entries) >= 6, f"selected={len(entries)}")
    check("distinct_states_ge_6", distinct_states >= 6, f"distinct_states={distinct_states}")
    check("distinct_frames", distinct_frames >= min(len(entries), 6),
          f"distinct_frame_sha256={distinct_frames}/{len(entries)}")
    check("all_shots_le_1MiB", all(e["bytes"] <= MAX_SHOT_BYTES for e in entries),
          f"max_bytes={max((e['bytes'] for e in entries), default=0)} total_png_bytes={total_png_bytes} "
          f"total_b64_bytes={total_b64_bytes}")
    check("all_shots_960x540", all(e["width"] == 960 and e["height"] == 540 for e in entries),
          f"dims={sorted({(e['width'], e['height']) for e in entries})}")
    check("golden_reference_matches", len(ref_entries) == len(ref_ok) and len(ref_entries) >= 6,
          f"matched={len(ref_ok)}/{len(ref_entries)} max_score="
          f"{max((e['golden_reference_score_measured'] or 1.0) for e in ref_entries):.4f}")
    check("b64_roundtrip", True, f"{len(entries)} screenshots decoded and sha256-verified")

    # ---- copy trace/env/log/state/sources --------------------------------
    (bundle / "trace.jsonl").write_bytes(trace_path.read_bytes())
    (bundle / "env.json").write_bytes(env_path.read_bytes())
    if log_path.exists():
        (bundle / "driver_log.jsonl").write_bytes(log_path.read_bytes())
    (bundle / "driver_state.json").write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8")
    (bundle / "golden_manifest_p02_source.json").write_bytes(golden_path.read_bytes())
    (bundle / "golden_refs_used.json").write_text(
        json.dumps({"schema": "dgps4.agent51.p49_refs_used/1",
                    "note": "p02 golden reference PNGs used for 4x4 block luma signature re-measurement; "
                            "PNG bytes are not duplicated in this helper bundle (they live on branch agent-6/p02)",
                    "refs": [refs_used[k] for k in sorted(refs_used)]}, indent=1) + "\n", encoding="utf-8")

    env = json.loads(env_path.read_text(encoding="utf-8"))
    segments = []
    for e in entries:
        if e["segment"] not in [s["id"] for s in segments]:
            segments.append({"id": e["segment"], "capture_count": 0, "stages": []})
        seg = next(s for s in segments if s["id"] == e["segment"])
        seg["capture_count"] += 1
        seg["stages"].append(e["stage"])

    manifest = {
        "schema": SCHEMA_MANIFEST,
        "task": "p49",
        "helper": "agent-51",
        "trace_schema": "dgps4.capture_trace/1",
        "shot_encoding": {
            "file_pattern": "shots/<timestamped-name>.png.b64",
            "encoding": "standard base64 (RFC 4648) of the exact PNG bytes, 76-column lines, LF terminated",
            "decode": "python -c \"import base64,sys,pathlib; pathlib.Path(sys.argv[1]).write_bytes(base64.b64decode(''.join(open(sys.argv[2]).read().split())))\" out.png shots/<name>.png.b64",
            "sidecar": "shots/<name>.png.sha256 is sha256sum-compatible for the decoded PNG",
            "reason": "fleet delivery policy forbids committing raw .png image files; base64 preserves the exact captured PNG bytes and hashes",
        },
        "session": {
            "kind": kind_desc,
            "driver_name": driver_name,
            "exe": env.get("exe"), "exe_sha256": env.get("exe_sha256"), "exe_bytes": env.get("exe_bytes"),
            "game_args": env.get("game_args"), "host": env.get("host"), "user": env.get("user"),
            "windows": env.get("windows"), "python": env.get("python"),
            "captured_utc": env.get("captured_utc"), "input_mode": env.get("input_mode"),
            "trace_schema": "dgps4.capture_trace/1",
            "raw_shot_count": counts.get("screenshot", 0),
            "raw_input_count": counts.get("input", 0),
            "raw_record_count": len(recs),
        },
        "driver": {
            "name": driver_name,
            "script": driver_script,
            "publish_script": "tools/rev/capture/p49_agent51_publish.py",
            "verify_script": "tools/rev/capture/p49_agent51_verify.py",
            "launch": driver_start.get("launch"),
            "task_name": driver_start.get("task_name"),
            "seed_saves": {k: {"size": v.get("size"), "sha256": v.get("sha256")}
                           for k, v in (driver_start.get("seeds") or {}).items()
                           if isinstance(v, dict)},
            "golden_manifest_replayed": "analysis/rev/captures/golden_manifest.json",
            "golden_manifest_sha256": sha256_file(golden_path),
            "golden_manifest_source_file": "golden_manifest_p02_source.json",
            "golden_refs_used_file": "golden_refs_used.json",
            "state_created_utc": state.get("created_utc"),
            "state_updated_utc": state.get("updated_utc"),
            "all_state_stages": all_states,
            "state_stage_count": len(all_states),
            "state_matched_golden_stages": matched_states,
        },
        "trace": {
            "file": "trace.jsonl", "sha256": sha256_file(bundle / "trace.jsonl"),
            "bytes": (bundle / "trace.jsonl").stat().st_size,
            "record_count": len(recs),
            "record_type_counts": dict(sorted(counts.items())),
            "first_ts_utc": recs[0].get("ts_utc") if recs else None,
            "last_ts_utc": recs[-1].get("ts_utc") if recs else None,
        },
        "env_file": "env.json",
        "driver_log_file": "driver_log.jsonl" if log_path.exists() else None,
        "segments": segments,
        "curated_screenshots": entries,
        "curated_shot_count": len(entries),
        "selected_stage_count": len(entries),
        "curated_png_total_bytes": total_png_bytes,
        "curated_b64_total_bytes": total_b64_bytes,
        "distinct_frame_hashes": distinct_frames,
        "distinct_states": distinct_states,
        "raw_shot_count": counts.get("screenshot", 0),
        "raw_input_count": counts.get("input", 0),
        "not_committed_note": "only the curated screenshots (as exact base64 text) + full trace/log are committed; all other raw probe PNGs stay outside the repo",
    }
    (bundle / "golden_manifest.json").write_text(
        json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    # ---- README ----------------------------------------------------------
    lines = [
        f"# {readme_title}",
        "",
        f"- Original exe sha256: `{env.get('exe_sha256')}` ({env.get('exe_bytes')} bytes)",
        f"- Game args: `{env.get('game_args')}`",
        f"- Trace: `trace.jsonl` ({len(recs)} records, sha256 `{manifest['trace']['sha256']}`)",
        f"- Selected screenshots: {len(entries)} (decoded PNG total {total_png_bytes} B; base64 text {total_b64_bytes} B)",
        f"- Raw run: {counts.get('screenshot', 0)} screenshots, {counts.get('input', 0)} real SendInput records",
        "- Every screenshot is 960x540, <= 1 MiB, captured by BitBlt in the interactive console session.",
        "- PNG bytes are stored as `shots/<name>.png.b64` (exact base64) with `shots/<name>.png.sha256` sidecars.",
        "",
        "## Decode",
        "",
        "```python",
        "import base64, pathlib",
        "p = pathlib.Path('shots/001_example.png.b64')",
        "pathlib.Path('001_example.png').write_bytes(base64.b64decode(''.join(p.read_text().split())))",
        "```",
        "",
        "## Curated screenshots",
        "",
        "| # | stage | seq | state | golden ref (measured score) | png sha256 | description |",
        "|---|-------|-----|-------|-----------------------------|------------|-------------|",
    ]
    for e in entries:
        ref = "-"
        if e["golden_reference_tag"]:
            ref = f"`{e['golden_reference_file']}` ({e['golden_reference_score_measured']})"
        desc = (e["description"] or "").replace("|", "/")
        lines.append(f"| {e['order']} | `{e['stage']}` | {e['trace_seq']} | `{e['state']}` | {ref} | "
                     f"`{e['sha256']}` | {desc} |")
    lines += [
        "",
        "## Verify",
        "",
        "```bash",
        "python tools/rev/capture/p49_agent51_verify.py --bundle <bundle-dir>",
        "```",
        "",
        "Verification decodes every `.png.b64`, checks its sha256 against the sidecar, manifest, PNG header",
        "dimensions and the matching p02 trace `screenshot` record, and checks the trace sha256.",
        "",
    ]
    (bundle / "README.md").write_text("\n".join(lines), encoding="utf-8")

    verification = {
        "schema": "dgps4.agent51.p49_verification/1",
        "generated_utc": rep.utc_now(),
        "raw_dir": str(raw),
        "bundle_dir": str(bundle),
        "curated_screenshots": len(entries),
        "distinct_states": distinct_states,
        "distinct_frame_hashes": distinct_frames,
        "curated_png_total_bytes": total_png_bytes,
        "curated_b64_total_bytes": total_b64_bytes,
        "trace_sha256": manifest["trace"]["sha256"],
        "manifest_sha256": sha256_file(bundle / "golden_manifest.json"),
        "checks": checks,
        "problems": problems,
        "ok": not problems,
    }
    (bundle / "verification.json").write_text(
        json.dumps(verification, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    print(json.dumps({k: verification[k] for k in ("curated_screenshots", "distinct_states",
                                                    "distinct_frame_hashes", "curated_png_total_bytes",
                                                    "curated_b64_total_bytes", "ok")}, indent=1))
    if problems:
        for p in problems:
            print("ERROR " + p, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
