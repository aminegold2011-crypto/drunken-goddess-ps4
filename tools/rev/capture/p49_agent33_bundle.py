#!/usr/bin/env python3
"""Agent-33 (HELPER p49): build a compact, text-only evidence bundle for a
seeded-save "Continue" deep-capture run of the original shipping exe.

The raw run directory (outside git) contains 960x540 PNG screenshots plus a
real trace.  This tool independently re-reads every PNG from disk, checks its
sha256 against the trace, recomputes the 4x4 block-luma signature, scores it
against the 32 p02 golden reference signatures (`refs_p02_4x4.json`) and writes
compact text artifacts:

    <bundle>/<prefix>/trace.jsonl      verbatim copy of the real trace
    <bundle>/<prefix>/env.json         verbatim copy of the run env (if present)
    <bundle>/<prefix>/ctl_steps.json   reconstructed interactive steps (p02 trace only)
    <bundle>/<prefix>/shots.sha256     sha256 of every committed-by-hash raw PNG
    <bundle>/<prefix>/summary.json     per-shot stats/scores, anchor table and
                                       compressed block sigs of anchor shots

Usage:
    python tools/rev/capture/p49_agent33_bundle.py summarize ^
        --run C:\\dgps4-a33\\work\\p49a33\\run1\\out ^
        --bundle analysis/rev/captures/p49_agent33 --prefix run1 ^
        --refs analysis/rev/captures/p49_agent33/refs_p02_4x4.json

No PNG, save file, executable or other original game content is copied into
the bundle; only hashes, integer statistics and small derived signatures.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p49_agent33_continue as cap  # noqa: E402

SCHEMA_SUMMARY = "dgps4.p49_agent33_run_summary/1"
TRACE_SCHEMAS = {"dgps4.capture_trace/1", "dgps4.p49_agent33_trace/1"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_lf(data: bytes) -> bytes:
    """Normalize CRLF to LF for committed text artifacts (repo LF policy)."""
    return data.replace(b"\r\n", b"\n")


def parse_trace(text: str) -> list[dict]:
    records = []
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except Exception as exc:  # pragma: no cover - defensive
            raise ValueError(f"trace line {i} is not valid JSON: {exc}") from exc
        if not isinstance(rec, dict) or "type" not in rec:
            raise ValueError(f"trace line {i} is not a typed trace record")
        records.append(rec)
    return records


def load_trace(path: Path) -> list[dict]:
    return parse_trace(normalize_lf(path.read_bytes()).decode("utf-8"))


def _sig_b64_zlib(sig: list[int]) -> tuple[str, str]:
    import base64
    import zlib

    raw = bytes(sig)
    return (base64.b64encode(zlib.compress(raw, 9)).decode("ascii"), sha256_bytes(raw))


def _norm_input_action(rec: dict) -> str:
    action = rec.get("action")
    if action == "mouse":
        return "click"
    return action or ""


def summarize_run(run_out: Path, refs_doc: dict) -> tuple[dict, dict]:
    """Return (summary_doc, artifacts) where artifacts maps a relative name to
    bytes for shots.sha256 / ctl_steps.json; trace/env are copied separately."""
    run_out = Path(run_out)
    refs = refs_doc["refs"]
    trace_path = run_out / "trace.jsonl"
    if not trace_path.is_file():
        raise FileNotFoundError(f"missing trace: {trace_path}")
    trace_raw = trace_path.read_bytes()
    trace_lf = normalize_lf(trace_raw)
    records = parse_trace(trace_lf.decode("utf-8"))
    schemas = sorted({r.get("schema") for r in records if r.get("schema")})
    for schema in schemas:
        if schema not in TRACE_SCHEMAS:
            raise ValueError(f"unexpected trace schema: {schema}")

    shot_recs = [r for r in records if r.get("type") == "screenshot"]
    input_recs = [r for r in records if r.get("type") == "input"]
    ctl_recs = [r for r in records if r.get("type") == "ctl_step"]
    ctl_steps = [r["step"] for r in ctl_recs if isinstance(r.get("step"), dict)]

    shots = []
    anchor_shot_sigs: dict[str, dict] = {}
    sha_lines = []
    max_bytes = 0
    total_bytes = 0
    for index, rec in enumerate(shot_recs, 1):
        rel = rec.get("file")
        if not rel:
            raise ValueError(f"screenshot record {index} has no file field")
        fpath = run_out / rel
        if not fpath.is_file():
            raise FileNotFoundError(f"missing raw screenshot: {fpath}")
        data = fpath.read_bytes()
        actual_sha = sha256_bytes(data)
        recorded_sha = rec.get("png_sha256")
        if recorded_sha and recorded_sha != actual_sha:
            raise ValueError(f"sha256 mismatch for {rel}: trace {recorded_sha} vs file {actual_sha}")
        if len(data) > cap.MAX_SHOT_BYTES:
            raise ValueError(f"{rel} exceeds {cap.MAX_SHOT_BYTES} bytes: {len(data)}")
        if rec.get("png_bytes") is not None and rec["png_bytes"] != len(data):
            raise ValueError(f"png_bytes mismatch for {rel}: {rec['png_bytes']} vs {len(data)}")
        w, h, rows = cap.decode_png_pixels(fpath)
        if (w, h) != (rec.get("width"), rec.get("height")):
            raise ValueError(f"dimension mismatch for {rel}: png {w}x{h} vs trace "
                             f"{rec.get('width')}x{rec.get('height')}")
        rgb = cap.rows_to_rgb(rows)
        sig, luma, nb = cap.rgb_sig_stats(rgb, w, h)
        top, (best_score, best_ref) = cap.nearest_refs(sig, refs, top=5)
        anchor_scores = {}
        for name in cap.ANCHOR_SPECS:
            ev = cap.anchor_eval(sig, refs, name)
            anchor_scores[name] = [ev["best_ref"], round(ev["best_score"], 6)]
        shot = {
            "index": index,
            "tag": rec.get("tag"),
            "file": rel,
            "png_sha256": actual_sha,
            "png_bytes": len(data),
            "width": w,
            "height": h,
            "luma": round(luma, 3),
            "nonblack_pct": round(nb, 3),
            "nearest": best_ref,
            "nearest_score": round(best_score, 6),
            "anchor_scores": anchor_scores,
        }
        if rec.get("t_ms") is not None:
            shot["t_ms"] = rec["t_ms"]
        if rec.get("ts_utc") is not None:
            shot["ts_utc"] = rec["ts_utc"]
        shots.append(shot)
        sha_lines.append(f"{actual_sha}  {rel}")
        max_bytes = max(max_bytes, len(data))
        total_bytes += len(data)

    # Anchor table: best shot per semantic anchor across every captured frame,
    # plus how many frames pass each anchor's threshold.
    anchors = {}
    distinct_refs = set()
    for name, (allowed, threshold) in cap.ANCHOR_SPECS.items():
        best = None
        passing = []
        for shot in shots:
            ref, score = shot["anchor_scores"][name]
            if best is None or score < best[1]:
                best = (shot, score, ref)
            if score <= threshold:
                passing.append({"file": shot["file"], "tag": shot["tag"], "score": score})
        if best is None:
            anchors[name] = {"ok": False, "error": "no screenshots in trace",
                             "threshold": threshold, "allowed_refs": allowed}
            continue
        shot, score, ref = best
        ok = bool(score <= threshold)
        if ok:
            distinct_refs.add(ref)
        anchors[name] = {
            "ok": ok,
            "threshold": threshold,
            "allowed_refs": allowed,
            "best_ref": ref,
            "best_score": round(float(score), 6),
            "shot_file": shot["file"],
            "shot_tag": shot["tag"],
            "matching_shot_count": len(passing),
            "matching_shots": passing,
        }
        # Attach the compressed 4x4 block sig for each chosen anchor frame so
        # the committed evidence can be re-scored without raw PNGs.
        if shot["file"] not in anchor_shot_sigs:
            w, h, rows = cap.decode_png_pixels(run_out / shot["file"])
            sig, _luma, _nb = cap.rgb_sig_stats(cap.rows_to_rgb(rows), w, h)
            b64, sig_sha = _sig_b64_zlib(sig)
            anchor_shot_sigs[shot["file"]] = {
                "png_sha256": shot["png_sha256"],
                "width": w,
                "height": h,
                "sig_blocks": [w // cap.BLOCK, h // cap.BLOCK],
                "sig_zlib_b64": b64,
                "sig_sha256": sig_sha,
            }

    key_events = [r for r in input_recs if _norm_input_action(r) == "key"]
    hold_events = [r for r in input_recs if _norm_input_action(r) == "hold"]
    clicks = [r for r in input_recs if _norm_input_action(r) == "click"]
    all_sendinput = all(r.get("mode") == "sendinput" for r in input_recs)
    modes = sorted({str(r.get("mode")) for r in input_recs})

    saves = [r for r in records if r.get("type") == "save_state"]
    seed_recs = [r for r in records if r.get("type") == "seed_installed"]
    windows = [r for r in records if r.get("type") in ("window_found", "window_positioned")]
    first_ts = next((r.get("ts_utc") for r in records if r.get("ts_utc")), None)
    last_ts = next((r.get("ts_utc") for r in reversed(records) if r.get("ts_utc")), None)
    duration_ms = None
    if records and records[0].get("t_ms") is not None and records[-1].get("t_ms") is not None:
        duration_ms = int(records[-1]["t_ms"]) - int(records[0]["t_ms"])

    summary = {
        "schema": SCHEMA_SUMMARY,
        "source_trace": "trace.jsonl",
        "source_trace_sha256": sha256_bytes(trace_lf),
        "source_trace_raw_sha256": sha256_bytes(trace_raw),
        "source_trace_raw_bytes": len(trace_raw),
        "source_trace_records": len(records),
        "trace_schemas": schemas,
        "first_ts_utc": first_ts,
        "last_ts_utc": last_ts,
        "duration_ms": duration_ms,
        "shot_count": len(shots),
        "input_count": len(input_recs),
        "click_count": len(clicks),
        "key_event_count": len(key_events),
        "hold_event_count": len(hold_events),
        "all_inputs_sendinput": bool(all_sendinput),
        "input_modes": modes,
        "max_shot_bytes": max_bytes,
        "total_raw_shot_bytes": total_bytes,
        "anchors": anchors,
        "anchors_ok": [n for n, a in anchors.items() if a.get("ok")],
        "anchors_failed": [n for n, a in anchors.items() if not a.get("ok")],
        "distinct_anchor_refs": sorted(distinct_refs),
        "shots": shots,
        "anchor_shot_sigs": anchor_shot_sigs,
        "window_records": len(windows),
        "seed_records": len(seed_recs),
        "save_records": len(saves),
    }
    artifacts = {
        "shots.sha256": ("\n".join(sha_lines) + ("\n" if sha_lines else "")).encode("utf-8"),
    }
    if ctl_steps:
        artifacts["ctl_steps.json"] = (json.dumps(ctl_steps, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return summary, artifacts


def cmd_summarize(args) -> int:
    run_out = Path(args.run).resolve()
    bundle_dir = Path(args.bundle).resolve() / args.prefix
    bundle_dir.mkdir(parents=True, exist_ok=True)
    refs_doc = cap.load_refs(args.refs)
    summary, artifacts = summarize_run(run_out, refs_doc)

    trace_src = run_out / "trace.jsonl"
    trace_dst = bundle_dir / "trace.jsonl"
    if trace_src.resolve() != trace_dst.resolve():
        trace_dst.write_bytes(normalize_lf(trace_src.read_bytes()))
    env_src = run_out / "env.json"
    if env_src.is_file():
        env_dst = bundle_dir / "env.json"
        if env_src.resolve() != env_dst.resolve():
            env_dst.write_bytes(normalize_lf(env_src.read_bytes()))
    for name, data in artifacts.items():
        (bundle_dir / name).write_bytes(data)
    summary_path = bundle_dir / "summary.json"
    summary_bytes = (json.dumps(summary, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    summary_path.write_bytes(summary_bytes)

    print(f"summarized {run_out}")
    print(f"  bundle: {bundle_dir}")
    print(f"  shots={summary['shot_count']} inputs={summary['input_count']} "
          f"clicks={summary['click_count']} all_sendinput={summary['all_inputs_sendinput']}")
    print(f"  anchors ok={len(summary['anchors_ok'])}/{len(summary['anchors'])} "
          f"failed={summary['anchors_failed']}")
    print(f"  distinct golden refs matched: {len(summary['distinct_anchor_refs'])}")
    for name, a in summary["anchors"].items():
        if "best_ref" in a:
            print(f"  anchor {name:20s} {'OK ' if a['ok'] else 'FAIL'} "
                  f"{a['best_ref']}:{a['best_score']:.4f} <= {a['threshold']} "
                  f"[{a['shot_tag']} matches={a['matching_shot_count']}]")
        else:
            print(f"  anchor {name:20s} FAIL {a.get('error')}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("summarize", help="summarize a raw run directory into a compact bundle")
    sp.add_argument("--run", required=True, help="raw run output directory (trace.jsonl + shots/)")
    sp.add_argument("--bundle", required=True, help="bundle root directory")
    sp.add_argument("--prefix", required=True, help="run prefix directory under bundle (run1, run2)")
    sp.add_argument("--refs", default=str(Path(cap.DEFAULT_REFS)))
    sp.set_defaults(func=cmd_summarize)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
