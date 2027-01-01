#!/usr/bin/env python3
"""p95 helper (agent-19): compare a fresh real-original boot_title capture run
against the committed p49 raw capture bundle and curated parity golden.

Consumes a raw ``p49_capture.py`` / ``run_in_session.ps1`` boot_title plan run
directory (``trace.jsonl``, ``agent_done.json``, ``shots/*.png``) produced from
the pinned shipping executable, and reports:

  * executable SHA-256 pin check (must equal PINNED_EXE_SHA256);
  * record-type counts and input / screenshot-tag sequence equality against the
    committed raw bundle (``analysis/rev/captures/p49/boot_title``);
  * per-screenshot PNG SHA-256/bytes, reference luma-signature MAD against
    ``tools/rev/capture/sigs/boot_title.json``, and optional pixel MAE /
    changed-pixel fractions versus the committed raw PNGs (Pillow only);
  * coverage of the 13 golden screenshot ids in
    ``tools/parity/goldens/originals/p49/p49.boot_title.jsonl``.

Fresh original PNGs are NEVER copied into the repository. Exit code 0 only
when the exe pin, 13-shot coverage, sequence equality and per-shot PNG hashes
all verify. Byte-identical PNGs across runs are NOT required (animation/video
phase differs); pixel metrics are informational.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

PINNED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
SCHEMA = "dgps4.p95.agent19.fresh_original_compare.v1"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def norm_input(rec: dict):
    if rec.get("action") == "mouse":
        return ["mouse", rec.get("x"), rec.get("y"), rec.get("button"), rec.get("state")]
    return ["key", rec.get("key"), rec.get("vk"), rec.get("scan"), rec.get("action")]


def sig_mad(a, b):
    if not isinstance(a, list) or not isinstance(b, list) or len(a) != len(b) or not a:
        return None
    return round(sum(abs(float(x) - float(y)) for x, y in zip(a, b)) / len(a), 4)


def compare(run_dir: Path, repo: Path, pixel: bool = True) -> tuple[dict, list[str]]:
    errors: list[str] = []
    raw = repo / "analysis/rev/captures/p49/boot_title"
    golden_path = repo / "tools/parity/goldens/originals/p49/p49.boot_title.jsonl"
    sigs_path = repo / "tools/rev/capture/sigs/boot_title.json"

    for p in (run_dir / "trace.jsonl", raw / "trace.jsonl", raw / "manifest.json", golden_path, sigs_path):
        if not p.is_file():
            errors.append(f"missing required file: {p}")
    if errors:
        return {"schema": SCHEMA, "ok": False, "errors": errors}, errors

    recs = load_jsonl(run_dir / "trace.jsonl")
    committed = load_jsonl(raw / "trace.jsonl")
    golden = load_jsonl(golden_path)
    golden_shots = [r for r in golden if r.get("type") == "screenshot"]
    raw_manifest = load_json(raw / "manifest.json")
    ref_sigs = load_json(sigs_path)
    done_path = run_dir / "agent_done.json"
    done = load_json(done_path) if done_path.is_file() else None

    fresh_shots = [r for r in recs if r.get("type") == "screenshot"]
    committed_shots = [r for r in committed if r.get("type") == "screenshot"]
    fresh_inputs = [norm_input(r) for r in recs if r.get("type") == "input"]
    committed_inputs = [norm_input(r) for r in committed if r.get("type") == "input"]
    fresh_types = dict(sorted(Counter(r.get("type") for r in recs).items()))
    committed_types = dict(sorted(Counter(r.get("type") for r in committed).items()))
    types_equal_ex_poll = (
        {k: v for k, v in fresh_types.items() if k != "poll"}
        == {k: v for k, v in committed_types.items() if k != "poll"}
    )

    session_start = next((r for r in recs if r.get("type") == "session_start"), {})
    exe_sha = session_start.get("exe_sha256")
    fresh_tags = [s.get("tag") for s in fresh_shots]
    committed_tags = [s.get("tag") for s in committed_shots]
    golden_ids = [g.get("id") for g in golden_shots]

    raw_shots = {s["tag"]: s for s in raw_manifest.get("shots", [])}
    fresh_by_tag = {s.get("tag"): s for s in fresh_shots}

    pil = None
    if pixel:
        try:
            from PIL import Image  # type: ignore

            pil = Image
        except Exception:  # pragma: no cover - optional dependency
            pil = None

    per_shot = []
    for g in golden_shots:
        tag = g.get("id")
        entry = {
            "tag": tag,
            "golden_sha256": g.get("sha256"),
            "golden_id_present_in_fresh": tag in fresh_by_tag,
        }
        rs = raw_shots.get(tag)
        rb = None
        if rs is not None:
            b64_path = raw / rs["b64_file"]
            rb = base64.b64decode(b64_path.read_text(encoding="utf-8"))
            entry["committed_png_sha256"] = rs.get("png_sha256")
            entry["committed_png_bytes"] = rs.get("png_bytes")
            entry["committed_png_sha256_matches_manifest"] = sha256_bytes(rb) == rs.get("png_sha256")
        fs = fresh_by_tag.get(tag)
        if fs is not None:
            fp = run_dir / fs["file"]
            if not fp.is_file():
                errors.append(f"fresh screenshot file missing: {fp}")
                per_shot.append(entry)
                continue
            fb = fp.read_bytes()
            entry["fresh_png_sha256"] = sha256_bytes(fb)
            entry["fresh_png_bytes"] = len(fb)
            entry["fresh_png_sha256_matches_trace"] = sha256_bytes(fb) == fs.get("png_sha256")
            entry["fresh_dims"] = [fs.get("width"), fs.get("height")]
            entry["fresh_sha256_matches_golden"] = sha256_bytes(fb) == g.get("sha256")
            entry["fresh_sig_mad_vs_reference"] = sig_mad(fs.get("sig"), ref_sigs.get(tag))
            if rb is not None:
                entry["exact_bytes_match_committed"] = fb == rb
                if pil is not None:
                    try:
                        a = pil.open(io.BytesIO(fb)).convert("RGB")
                        b = pil.open(io.BytesIO(rb)).convert("RGB")
                        entry["dims"] = list(a.size)
                        if a.size == b.size:
                            pa = list(a.getdata())
                            pb = list(b.getdata())
                            n = len(pa)
                            mae = sum(
                                abs(x[0] - y[0]) + abs(x[1] - y[1]) + abs(x[2] - y[2])
                                for x, y in zip(pa, pb)
                            ) / (3.0 * n)
                            chg8 = sum(
                                1 for x, y in zip(pa, pb)
                                if max(abs(x[0] - y[0]), abs(x[1] - y[1]), abs(x[2] - y[2])) > 8
                            )
                            chg2 = sum(
                                1 for x, y in zip(pa, pb)
                                if max(abs(x[0] - y[0]), abs(x[1] - y[1]), abs(x[2] - y[2])) > 2
                            )
                            entry["pixel_mae_0_255"] = round(mae, 4)
                            entry["changed_pixel_frac_gt8"] = round(chg8 / n, 5)
                            entry["changed_pixel_frac_gt2"] = round(chg2 / n, 5)
                    except Exception as exc:  # pragma: no cover - corrupt PNG
                        entry["pixel_compare_error"] = str(exc)
        per_shot.append(entry)

    mae_vals = [c["pixel_mae_0_255"] for c in per_shot if "pixel_mae_0_255" in c]
    fresh_mad_vals = [c["fresh_sig_mad_vs_reference"] for c in per_shot if c.get("fresh_sig_mad_vs_reference") is not None]

    checks = {
        "exe_sha256_pinned": exe_sha == PINNED_EXE_SHA256,
        "fresh_13_golden_ids_present": all(tag in fresh_by_tag for tag in golden_ids) and len(fresh_shots) == len(golden_shots),
        "fresh_shot_count_equals_golden": len(fresh_shots) == len(golden_shots) == len(committed_shots),
        "screenshot_tag_sequence_equal": fresh_tags == committed_tags,
        "input_sequence_equal": fresh_inputs == committed_inputs,
        "record_type_counts_equal_excluding_poll": types_equal_ex_poll,
        "all_fresh_png_sha256_match_trace": all(c.get("fresh_png_sha256_matches_trace") for c in per_shot),
        "all_committed_png_sha256_match_manifest": all(c.get("committed_png_sha256_matches_manifest") for c in per_shot),
        "all_fresh_dims_960x540": all(c.get("fresh_dims") == [960, 540] for c in per_shot),
    }
    ok = all(checks.values()) and not errors
    result = {
        "schema": SCHEMA,
        "generated_by": "tools/ps4/release_gate/p95_fresh_original_compare_agent19.py",
        "ok": ok,
        "run_dir": run_dir.name,
        "run_done_status": (done or {}).get("status") if isinstance(done, dict) else None,
        "run_done_shots": (done or {}).get("shots") if isinstance(done, dict) else None,
        "run_done_elapsed_ms": (done or {}).get("elapsed_ms") if isinstance(done, dict) else None,
        "exe_sha256_fresh": exe_sha,
        "pinned_exe_sha256": PINNED_EXE_SHA256,
        "fresh_trace_lines": len(recs),
        "fresh_record_type_counts": fresh_types,
        "committed_trace_lines": len(committed),
        "committed_record_type_counts": committed_types,
        "record_type_counts_equal": fresh_types == committed_types,
        "fresh_screenshot_count": len(fresh_shots),
        "committed_screenshot_count": len(committed_shots),
        "golden_screenshot_count": len(golden_shots),
        "fresh_input_count": len(fresh_inputs),
        "committed_input_count": len(committed_inputs),
        "fresh_input_sequence": fresh_inputs,
        "committed_input_sequence_equal": fresh_inputs == committed_inputs,
        "fresh_screenshot_tag_sequence": fresh_tags,
        "committed_screenshot_tag_sequence": committed_tags,
        "screenshot_tag_sequence_equal": fresh_tags == committed_tags,
        "input_mouse_count": sum(1 for i in fresh_inputs if i[0] == "mouse"),
        "input_key_count": sum(1 for i in fresh_inputs if i[0] == "key"),
        "checks": checks,
        "errors": errors,
        "pixel_compare_available": pil is not None and pixel,
        "per_shot": per_shot,
        "summary": {
            "all_13_golden_ids_present_in_fresh": checks["fresh_13_golden_ids_present"],
            "exact_png_sha256_match_committed": sum(1 for c in per_shot if c.get("exact_bytes_match_committed")),
            "fresh_png_sha256_equals_golden_sha256": sum(1 for c in per_shot if c.get("fresh_sha256_matches_golden")),
            "mean_pixel_mae_across_shots": round(sum(mae_vals) / len(mae_vals), 4) if mae_vals else None,
            "max_pixel_mae_across_shots": round(max(mae_vals), 4) if mae_vals else None,
            "shots_with_mae_lt_5": sum(1 for v in mae_vals if v < 5.0),
            "mean_fresh_sig_mad_vs_reference": round(sum(fresh_mad_vals) / len(fresh_mad_vals), 4) if fresh_mad_vals else None,
            "max_fresh_sig_mad_vs_reference": round(max(fresh_mad_vals), 4) if fresh_mad_vals else None,
        },
        "notes": [
            "Raw original PNG frames stay out-of-repo (fleet rule 3); only derived hashes/metrics are emitted.",
            "PNG byte equality across two fresh original runs is not expected (animation/video phase); semantic sequence equality + pinned exe + per-shot hash integrity are the validity checks.",
            "Committed raw bundle PNG SHA-256 differs from the curated golden p49 screenshot sha256: the golden records re-encoded/processed frames from the same capture, not the raw PNG bytes.",
        ],
    }
    return result, errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Compare a fresh real-original boot_title capture run against committed p49 references.")
    ap.add_argument("--run-dir", required=True, help="raw p49_capture boot_title run directory (trace.jsonl + shots/)")
    ap.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[3]), help="candidate repository root")
    ap.add_argument("--out", required=True, help="output JSON path")
    ap.add_argument("--no-pixel", action="store_true", help="skip Pillow pixel metrics")
    args = ap.parse_args(argv)
    result, errors = compare(Path(args.run_dir), Path(args.repo_root), pixel=not args.no_pixel)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    s = result.get("summary", {})
    print(json.dumps({"ok": result.get("ok"), "checks": result.get("checks"), "summary": s, "errors": errors}, indent=1))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
