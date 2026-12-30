#!/usr/bin/env python3
"""Agent-33 (HELPER p49): deterministic manifest for the committed text-only
evidence bundle under analysis/rev/captures/p49_agent33.

Scans every file in the bundle (except manifest.json itself and Python cache
files), records its byte length and sha256, derives a compact per-run summary
from each <prefix>/summary.json, and writes <bundle>/manifest.json with LF line
endings.  The output is deterministic: re-running on an unchanged bundle gives
byte-identical JSON, which tests/rev/test_p49_agent33_evidence.py enforces.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p49_agent33_continue as cap  # noqa: E402

SCHEMA_MANIFEST = "dgps4.p49_agent33_manifest/1"
DEFAULT_BUNDLE = Path(__file__).resolve().parents[3] / "analysis" / "rev" / "captures" / "p49_agent33"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _bundle_files(bundle: Path) -> list[Path]:
    out = []
    for p in sorted(bundle.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(bundle).as_posix()
        if rel == "manifest.json":
            continue
        if "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        out.append(p)
    return sorted(out, key=lambda p: p.relative_to(bundle).as_posix())


def _run_entry(bundle: Path, prefix: str, summary_path: Path) -> dict:
    s = json.loads(summary_path.read_text(encoding="utf-8"))
    anchors = []
    for name, a in s.get("anchors", {}).items():
        anchors.append({
            "anchor": name,
            "ok": bool(a.get("ok")),
            "best_ref": a.get("best_ref"),
            "best_score": a.get("best_score"),
            "threshold": a.get("threshold"),
            "shot_file": a.get("shot_file"),
            "shot_tag": a.get("shot_tag"),
            "matching_shot_count": a.get("matching_shot_count"),
        })
    return {
        "prefix": prefix,
        "summary_file": f"{prefix}/summary.json",
        "summary_schema": s.get("schema"),
        "trace_file": f"{prefix}/trace.jsonl",
        "trace_sha256": s.get("source_trace_sha256"),
        "trace_records": s.get("source_trace_records"),
        "duration_ms": s.get("duration_ms"),
        "shot_count": s.get("shot_count"),
        "input_count": s.get("input_count"),
        "click_count": s.get("click_count"),
        "key_event_count": s.get("key_event_count"),
        "hold_event_count": s.get("hold_event_count"),
        "all_inputs_sendinput": s.get("all_inputs_sendinput"),
        "max_shot_bytes": s.get("max_shot_bytes"),
        "max_allowed_shot_bytes": cap.MAX_SHOT_BYTES,
        "anchors_ok_count": len(s.get("anchors_ok", [])),
        "anchors_total": len(s.get("anchors", {})),
        "anchors_ok": s.get("anchors_ok", []),
        "anchors_failed": s.get("anchors_failed", []),
        "distinct_anchor_refs": s.get("distinct_anchor_refs", []),
        "anchors": anchors,
    }


def build_manifest(bundle: Path) -> dict:
    bundle = Path(bundle)
    files = []
    for p in _bundle_files(bundle):
        data = p.read_bytes()
        files.append({
            "path": p.relative_to(bundle).as_posix(),
            "bytes": len(data),
            "sha256": sha256_bytes(data),
        })
    runs = []
    for p in sorted(bundle.iterdir()):
        if p.is_dir() and (p / "summary.json").is_file():
            runs.append(_run_entry(bundle, p.name, p / "summary.json"))
    refs_rel = "refs_p02_4x4.json"
    refs_path = bundle / refs_rel
    refs_doc = json.loads(refs_path.read_text(encoding="utf-8"))
    refs_entry = {
        "path": refs_rel,
        "schema": refs_doc.get("schema"),
        "count": len(refs_doc.get("refs", {})),
        "block": refs_doc.get("block"),
        "diff_luma": refs_doc.get("diff_luma"),
        "sha256": sha256_bytes(refs_path.read_bytes()),
    }
    return {
        "schema": SCHEMA_MANIFEST,
        "task": "p49",
        "agent": 33,
        "role": "helper",
        "bundle": "analysis/rev/captures/p49_agent33",
        "source_commits": {
            "refs_origin": "origin/agent-6/p02",
            "p02_notes": "golden frames curated in p02 (analysis/rev/captures/shots/*.png); raw PNGs are NOT in this bundle",
        },
        "constants": {
            "exe_sha256": cap.EXPECTED_EXE_SHA256,
            "exe_bytes": 151393064,
            "seed_game_sha256": cap.EXPECTED_SEED_GAME_SHA256,
            "seed_game_bytes": 2190,
            "seed_system_sha256": cap.EXPECTED_SEED_SYSTEM_SHA256,
            "seed_system_bytes": 1866,
            "game_args": cap.DEFAULT_ARGS,
            "max_shot_bytes": cap.MAX_SHOT_BYTES,
        },
        "refs": refs_entry,
        "runs": runs,
        "file_count": len(files),
        "total_bytes": sum(f["bytes"] for f in files),
        "files": files,
    }


def render_manifest(doc: dict) -> bytes:
    return (json.dumps(doc, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bundle", default=str(DEFAULT_BUNDLE))
    ap.add_argument("--check", action="store_true",
                    help="verify manifest.json matches a fresh scan (do not write)")
    args = ap.parse_args(argv)
    bundle = Path(args.bundle).resolve()
    doc = build_manifest(bundle)
    payload = render_manifest(doc)
    out = bundle / "manifest.json"
    if args.check:
        if not out.is_file() or out.read_bytes() != payload:
            print(f"manifest out of date: {out}", file=sys.stderr)
            return 1
        print(f"manifest OK: {doc['file_count']} files, {doc['total_bytes']} bytes, "
              f"{len(doc['runs'])} runs")
        return 0
    out.write_bytes(payload)
    print(f"wrote {out}: {doc['file_count']} files, {doc['total_bytes']} bytes, "
          f"{len(doc['runs'])} runs, sha256 {sha256_bytes(payload)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
