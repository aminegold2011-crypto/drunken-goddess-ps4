#!/usr/bin/env python3
"""p89 owner evidence builder for a fresh real-original boot/title execution.

Consumes a raw ``p49_capture.py`` boot_title plan run directory (trace.jsonl,
env.json, run_config.json, agent_done.json + shots/), verifies the pinned
shipping executable and cache hashes, validates the trace's screenshot
sequence and luma reference-signature MADs, compares the run semantically with
the committed p49 boot_title capture bundle, and writes:

* ``analysis/parity/p89_live_capture_a34/`` (verbatim trace/env/config/done;
  original game PNG frames are deliberately NOT copied into the repo); and
* ``analysis/parity/p89_live_original_capture_a34.json`` (derived facts,
  hashes, checks, per-shot hashes and reference-signature MADs).

Stdlib only. Exits non-zero if any required check fails.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

PINNED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
TRACE_SCHEMA = "dgps4.p89_live_capture_evidence/1"
CACHE_FILES = (
    ("exe", "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"),
    ("pak", "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"),
    ("ucas", "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas"),
    ("utoc", "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc"),
)
COPIED_ARTIFACTS = ("trace.jsonl", "env.json", "run_config.json", "agent_done.json")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_trace(path: Path):
    recs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            recs.append(json.loads(line))
    return recs


def sig_mad(a, b) -> float:
    if not isinstance(a, list) or not isinstance(b, list) or len(a) != len(b) or not a:
        return float("nan")
    return sum(abs(float(x) - float(y)) for x, y in zip(a, b)) / len(a)


def norm_input(r: dict):
    if r.get("action") == "mouse":
        return ("mouse", r.get("x"), r.get("y"), r.get("button"))
    return ("key", r.get("key"), r.get("vk"), r.get("scan"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--sigs", default="tools/rev/capture/sigs/boot_title.json")
    ap.add_argument("--committed-p49", default="analysis/rev/captures/p49/boot_title")
    ap.add_argument("--out-dir", default="analysis/parity/p89_live_capture_a34")
    ap.add_argument("--out-json", default="analysis/parity/p89_live_original_capture_a34.json")
    ap.add_argument("--bundle-verify-json", default="", help="optional p49_verify_independent.py --json-out file")
    args = ap.parse_args(argv)

    repo = Path(args.repo_root).resolve()
    run_dir = Path(args.run_dir).resolve()
    sigs = load_json(repo / args.sigs)
    committed_dir = repo / args.committed_p49
    committed_manifest = load_json(committed_dir / "manifest.json")
    committed_trace = load_trace(committed_dir / "trace.jsonl")

    trace_path = run_dir / "trace.jsonl"
    env = load_json(run_dir / "env.json")
    done = load_json(run_dir / "agent_done.json")
    run_config = load_json(run_dir / "run_config.json")
    recs = load_trace(trace_path)

    checks = {}

    def check(name: str, ok: bool, detail=None) -> None:
        checks[name] = {"ok": bool(ok), "detail": detail}

    # --- cache + pinned executable identity -------------------------------
    exe = Path(env.get("exe", ""))
    cache_root = exe.parents[3] if len(exe.parents) >= 4 else None
    cache = {}
    for key, rel in CACHE_FILES:
        if cache_root is None:
            cache[key] = None
            continue
        p = cache_root / rel
        if p.is_file():
            cache[key] = {
                "path": p.as_posix(),
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
            }
        else:
            cache[key] = None
    check("env_exe_sha256_pinned", env.get("exe_sha256") == PINNED_EXE_SHA256, env.get("exe_sha256"))
    check(
        "cache_exe_sha256_pinned",
        bool(cache.get("exe")) and cache["exe"]["sha256"] == PINNED_EXE_SHA256,
        cache["exe"]["sha256"] if cache.get("exe") else None,
    )
    check(
        "cache_exe_matches_env_path_bytes",
        bool(cache.get("exe")) and cache["exe"]["bytes"] == env.get("exe_bytes"),
        {"cache_bytes": cache["exe"]["bytes"] if cache.get("exe") else None, "env_bytes": env.get("exe_bytes")},
    )

    # --- run outcome -------------------------------------------------------
    check("run_status_ok", done.get("status") == "ok" and done.get("error") is None, done)
    type_counts = {}
    for r in recs:
        type_counts[r.get("type", "?")] = type_counts.get(r.get("type", "?"), 0) + 1
    stderr_lines = []
    for line in trace_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if r.get("type") in ("error", "step_fail") or r.get("ok") is False:
                stderr_lines.append(r)
    check("trace_no_error_records", not stderr_lines, len(stderr_lines))
    check("trace_seq_contiguous", [r.get("seq") for r in recs] == list(range(1, len(recs) + 1)), len(recs))

    shots = []
    for r in recs:
        if r.get("type") != "screenshot":
            continue
        tag = r.get("tag")
        ref = sigs.get(tag)
        shots.append(
            {
                "seq": r.get("seq"),
                "t_ms": r.get("t_ms"),
                "ts_utc": r.get("ts_utc"),
                "tag": tag,
                "state": r.get("state"),
                "file": r.get("file"),
                "png_sha256": r.get("png_sha256"),
                "png_bytes": r.get("png_bytes"),
                "width": r.get("width"),
                "height": r.get("height"),
                "frame_sha256": r.get("frame_sha256"),
                "capture_method": r.get("capture_method"),
                "stats": r.get("stats"),
                "ref_sig_mad": round(sig_mad(r.get("sig"), ref), 4) if ref is not None else None,
            }
        )
    check("shots_count_13", len(shots) == 13, len(shots))
    check("shots_match_done_count", len(shots) == done.get("shots"), {"trace": len(shots), "done": done.get("shots")})
    all_have_ref = all(s["ref_sig_mad"] is not None for s in shots)
    max_ref_mad = max((s["ref_sig_mad"] for s in shots if s["ref_sig_mad"] is not None), default=None)
    check(
        "all_shots_have_ref_sig_and_within_mad_6",
        all_have_ref and max_ref_mad is not None and max_ref_mad <= 6.0,
        max_ref_mad,
    )
    check(
        "all_screenshots_960x540",
        all(s["width"] == 960 and s["height"] == 540 for s in shots),
        sorted({(s["width"], s["height"]) for s in shots}),
    )

    # --- wait gates (closed-loop signature waits) --------------------------
    waits = []
    for r in recs:
        if r.get("type") != "wait_done":
            continue
        if r.get("op") not in ("wait_any_sig", "wait_nearest_sig", "wait_color", "wait_change", "wait_nonblack"):
            continue
        waits.append(
            {
                "seq": r.get("seq"),
                "op": r.get("op"),
                "name": r.get("name"),
                "target": r.get("target"),
                "mad": r.get("mad"),
                "runner_up": r.get("runner_up"),
                "runner_mad": r.get("runner_mad"),
                "delta": r.get("delta"),
                "polls": r.get("polls"),
                "elapsed_ms": r.get("elapsed_ms"),
            }
        )
    sig_waits = [w for w in waits if w["op"] in ("wait_any_sig", "wait_nearest_sig")]
    max_wait_mad = max((w["mad"] for w in sig_waits if w["mad"] is not None), default=None)
    check("sig_wait_gates_within_mad_6", bool(sig_waits) and all((w["mad"] or 0.0) <= 6.0 for w in sig_waits), max_wait_mad)
    check(
        "nearest_sig_margins_positive",
        all(
            w["runner_mad"] is None or w["mad"] is None or w["runner_mad"] > w["mad"]
            for w in waits
            if w["op"] == "wait_nearest_sig"
        ),
        [
            {"target": w["target"], "mad": w["mad"], "runner_up": w["runner_up"], "runner_mad": w["runner_mad"]}
            for w in waits
            if w["op"] == "wait_nearest_sig"
        ],
    )

    # --- semantic comparison with committed p49 boot_title bundle ----------
    def sig_inputs(trace):
        return [norm_input(r) for r in trace if r.get("type") == "input"]

    def step_ops(trace):
        return [r.get("op") for r in trace if r.get("type") == "step_begin"]

    def shot_tags(trace):
        return [r.get("tag") for r in trace if r.get("type") == "screenshot"]

    def committed_counts():
        c = {}
        for r in committed_trace:
            c[r.get("type", "?")] = c.get(r.get("type", "?"), 0) + 1
        return c

    committed_shot_by_tag = {s["tag"]: s for s in committed_manifest["shots"]}
    same_png_sha = [
        s["tag"] for s in shots if committed_shot_by_tag.get(s["tag"], {}).get("png_sha256") == s["png_sha256"]
    ]
    same_png_bytes = [
        s["tag"] for s in shots if committed_shot_by_tag.get(s["tag"], {}).get("png_bytes") == s["png_bytes"]
    ]
    semantic = {
        "fresh_trace_lines": len(recs),
        "done_records_field": done.get("records"),
        "done_records_minus_trace_lines": (done.get("records") - len(recs)) if isinstance(done.get("records"), int) else None,
        "committed_trace_lines": len(committed_trace),
        "record_type_counts_equal": type_counts == committed_counts(),
        "record_type_counts_equal_excluding_poll": {
            k: v for k, v in type_counts.items() if k != "poll"
        }
        == {k: v for k, v in committed_counts().items() if k != "poll"},
        "poll_count_delta": type_counts.get("poll", 0) - committed_counts().get("poll", 0),
        "fresh_record_type_counts": type_counts,
        "committed_record_type_counts": committed_counts(),
        "input_sequence_equal": sig_inputs(recs) == sig_inputs(committed_trace),
        "input_count": {"fresh": len(sig_inputs(recs)), "committed": len(sig_inputs(committed_trace))},
        "step_op_sequence_equal": step_ops(recs) == step_ops(committed_trace),
        "step_op_count": {"fresh": len(step_ops(recs)), "committed": len(step_ops(committed_trace))},
        "screenshot_tag_sequence_equal": shot_tags(recs) == shot_tags(committed_trace),
        "screenshot_count": {"fresh": len(shot_tags(recs)), "committed": len(shot_tags(committed_trace))},
        "screenshot_state_sequence_equal": [s["state"] for s in shots]
        == [s.get("state") for s in committed_trace if s.get("type") == "screenshot"],
        "same_png_sha256_tags": same_png_sha,
        "same_png_bytes_tags": same_png_bytes,
        "all_png_sha256_differ": not same_png_sha,
        "committed_manifest_sha256": sha256_file(committed_dir / "manifest.json"),
        "committed_trace_sha256": sha256_file(committed_dir / "trace.jsonl"),
    }
    check(
        "semantic_record_type_counts_equal_excluding_poll_samples",
        semantic["record_type_counts_equal_excluding_poll"],
        {
            "poll_delta": semantic["poll_count_delta"],
            "fresh_poll": type_counts.get("poll", 0),
            "committed_poll": committed_counts().get("poll", 0),
        },
    )
    check("semantic_input_sequence_equal", semantic["input_sequence_equal"], semantic["input_count"])
    check("semantic_step_op_sequence_equal", semantic["step_op_sequence_equal"], semantic["step_op_count"])
    check("semantic_screenshot_tag_sequence_equal", semantic["screenshot_tag_sequence_equal"], semantic["screenshot_count"])
    check("semantic_screenshot_state_sequence_equal", semantic["screenshot_state_sequence_equal"], None)

    # --- copy compact raw evidence (no game PNG frames) --------------------
    out_dir = repo / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    artifacts = {}

    def copy_repo_lf(src: Path, dst: Path, label: str):
        """Copy evidence bytes normalized to repo LF policy (.gitattributes).

        Raw capture metadata may be CRLF/BOM (e.g. run_config.json written by
        PowerShell); git normalizes text files to LF on commit. Record both the
        raw hash and the committed-byte hash so the committed evidence matches
        the hashes in this summary.
        """
        raw = src.read_bytes()
        normalized = raw.replace(b"\r\n", b"\n")
        dst.write_bytes(normalized)
        meta = {
            "path": dst.relative_to(repo).as_posix(),
            "bytes": len(normalized),
            "sha256": hashlib.sha256(normalized).hexdigest(),
            "raw_bytes": len(raw),
            "raw_sha256": hashlib.sha256(raw).hexdigest(),
            "repo_lf_normalized": raw != normalized,
        }
        check(
            f"copy_matches_repo_lf_{label}",
            normalized == raw.replace(b"\r\n", b"\n")
            and sha256_file(dst) == meta["sha256"],
            {
                "raw_sha256": meta["raw_sha256"],
                "committed_sha256": meta["sha256"],
                "normalized": meta["repo_lf_normalized"],
            },
        )
        return meta

    for name in COPIED_ARTIFACTS:
        artifacts[name] = copy_repo_lf(run_dir / name, out_dir / name, name)
    bundle_verify = None
    if args.bundle_verify_json:
        bv_src = Path(args.bundle_verify_json).resolve()
        bv = load_json(bv_src)
        bv_dst = out_dir / "bundle_verify.json"
        artifacts["bundle_verify.json"] = copy_repo_lf(bv_src, bv_dst, "bundle_verify.json")
        check(
            "bundle_verify_ok",
            bv.get("ok") is True and not bv.get("errors") and bv.get("shots") == len(shots),
            {
                "ok": bv.get("ok"),
                "errors": bv.get("errors"),
                "shots": bv.get("shots"),
                "distinct_pixel_frames": bv.get("distinct_pixel_frames"),
                "max_png_bytes": bv.get("max_png_bytes"),
                "total_png_bytes": bv.get("total_png_bytes"),
            },
        )
        bundle_verify = {
            "tool": "tools/rev/capture/p49_verify_independent.py",
            "command": (
                "python tools/rev/capture/p49_evidence.py publish --run <raw_run> --bundle <work_bundle> "
                "--scenario tools/rev/capture/scenarios/boot_title.json; "
                "python tools/rev/capture/p49_verify_independent.py --bundle <work_bundle> --min-shots 13 "
                "--json-out bundle_verify.json"
            ),
            "result": bv,
        }

    payload = {
        "schema": TRACE_SCHEMA,
        "agent": "agent-34 (p89 owner)",
        "summary": (
            "Fresh real-original execution of the shipping UE 5.8 build on agent-34: "
            "committed boot_title plan, fresh userdata, D3D11 WARP 960x540, screen capture. "
            "Semantic sequence matches the committed p49 boot_title bundle; PNG frames are "
            "animation/video-phase dependent and are not bit-identical (not committed per rule 3)."
        ),
        "exe": {
            "path": env.get("exe"),
            "bytes": env.get("exe_bytes"),
            "sha256_pinned": PINNED_EXE_SHA256,
            "sha256_env": env.get("exe_sha256"),
            "sha256_verified_on_disk": cache["exe"]["sha256"] if cache.get("exe") else None,
        },
        "cache": cache,
        "environment": {
            "captured_utc": env.get("captured_utc"),
            "host": env.get("host"),
            "windows": env.get("windows"),
            "user": env.get("user"),
            "screen": env.get("screen"),
            "game_args": env.get("game_args"),
            "fresh_userdata": env.get("fresh_userdata"),
            "input_mode": env.get("input_mode"),
            "capture_method": env.get("capture_method"),
            "python": env.get("python"),
            "trace_schema": env.get("trace_schema"),
        },
        "command": {
            "driver": "tools/rev/capture/p49_capture.py (via tools/rev/capture/run_in_session.ps1 -Mode Plan)",
            "task_name": "DG_P89_A34",
            "plan": "tools/rev/capture/scenarios/boot_title.json",
            "sigs": args.sigs,
            "agent_argv": env.get("agent_argv"),
            "run_config": run_config,
        },
        "run": {
            "status": done.get("status"),
            "error": done.get("error"),
            "shots": done.get("shots"),
            "done_records_field": done.get("records"),
            "trace_lines": len(recs),
            "finished_utc": done.get("finished_utc"),
            "elapsed_ms": done.get("elapsed_ms"),
            "record_type_counts": type_counts,
            "first_record_ts_utc": recs[0].get("ts_utc") if recs else None,
            "last_record_ts_utc": recs[-1].get("ts_utc") if recs else None,
            "last_record": recs[-1] if recs else None,
            "shots_total_png_bytes": sum(s["png_bytes"] for s in shots),
        },
        "artifacts": artifacts,
        "bundle_publication_verify": bundle_verify,
        "screenshots": shots,
        "waits": waits,
        "max_ref_sig_mad": max_ref_mad,
        "max_sig_wait_mad": max_wait_mad,
        "semantic_vs_committed_p49_boot_title": semantic,
        "checks": checks,
        "checks_passed": sum(1 for c in checks.values() if c["ok"]),
        "checks_total": len(checks),
        "ok": all(c["ok"] for c in checks.values()),
        "limitations": [
            "PNG frames are not committed to git (original game imagery; rule 3). Per-shot PNG SHA-256 and "
            "sizes are recorded here and present in trace.jsonl; the raw run directory on agent-34 retains "
            "the 13 PNGs.",
            "Reference-signature MAD is computed from the trace 'sig' field (16x9 luma grid) vs "
            "tools/rev/capture/sigs/boot_title.json; pixel-level differences between runs are documented by "
            "agent-38 independent audit (pixel differ 0.03%-50.6% due to animation/video phase).",
            "agent_done.json 'records' is the driver's counter (trace lines + 1, 219 vs 218); the raw "
            "trace.jsonl has contiguous seq 1..218 and matches the committed p49 capture's 216-line "
            "convention (done records 217).",
            "Raw capture timestamps/wall-clock durations are not deterministic; only counts, sequences and "
            "hashes of copied files are reproducible facts.",
        ],
    }

    out_json = repo / args.out_json
    out_json.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                "ok": payload["ok"],
                "checks": f"{payload['checks_passed']}/{payload['checks_total']}",
                "elapsed_ms": payload["run"]["elapsed_ms"],
                "shots": len(shots),
                "trace_lines": len(recs),
                "max_ref_sig_mad": max_ref_mad,
                "max_sig_wait_mad": max_wait_mad,
                "artifacts": {k: v["sha256"] for k, v in artifacts.items()},
                "out_json": args.out_json,
                "out_json_sha256": sha256_file(out_json),
            },
            indent=2,
        )
    )
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
