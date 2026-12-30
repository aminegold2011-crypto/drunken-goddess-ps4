#!/usr/bin/env python3
"""Validate a p02 golden capture bundle or raw capture directory.

Checks:
  1. every non-empty line of trace.jsonl validates against
     schemas/rev/capture_trace.schema.json (jsonschema, draft 2020-12);
  2. seq is contiguous 1..N and types are non-decreasing only where expected
     (no ordering constraints beyond seq);
  3. env.json validates against $defs.env when present;
  4. every screenshot record's committed file (if present) matches png_sha256,
     png_bytes, width, height and is <= 1 MiB;
  5. when golden_manifest.json exists: every curated entry matches its file on
     disk, its trace screenshot record, and the manifest's recorded hashes.

Usage:
  python tools/rev/capture/validate_capture.py analysis/rev/captures
Exit code 0 on success, 1 on any violation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

SCHEMA_REL = Path("schemas/rev/capture_trace.schema.json")


def find_repo_root(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / SCHEMA_REL).exists():
            return p
    raise SystemExit(f"cannot find {SCHEMA_REL} above {start}")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def png_dims(p: Path) -> tuple[int, int]:
    head = p.open("rb").read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise ValueError(f"not a PNG: {p}")
    return struct.unpack(">II", head[16:24])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("capture_dir")
    a = ap.parse_args(argv)

    root = find_repo_root(Path(__file__).resolve().parent)
    cap = Path(a.capture_dir).resolve()
    try:
        from jsonschema import Draft202012Validator
    except Exception as e:  # pragma: no cover
        print(f"jsonschema is required: {e}", file=sys.stderr)
        return 2
    schema = json.loads((root / SCHEMA_REL).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    env_validator = Draft202012Validator({**schema["$defs"]["env"], "$defs": schema["$defs"]})

    errors: list[str] = []
    trace = cap / "trace.jsonl"
    recs = []
    for ln, line in enumerate(trace.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as e:
            errors.append(f"trace.jsonl:{ln}: bad JSON: {e}")
            continue
        recs.append(rec)
        for err in validator.iter_errors(rec):
            errors.append(f"trace.jsonl:{ln}: {list(err.absolute_path)}: {err.message}")

    seqs = [r.get("seq") for r in recs]
    if seqs != list(range(1, len(recs) + 1)):
        errors.append(f"trace seq not contiguous 1..{len(recs)}")

    env_path = cap / "env.json"
    if env_path.exists():
        for err in env_validator.iter_errors(json.loads(env_path.read_text(encoding="utf-8"))):
            errors.append(f"env.json: {list(err.absolute_path)}: {err.message}")

    present = 0
    for r in recs:
        if r.get("type") != "screenshot":
            continue
        f = cap / r["file"]
        if not f.exists():
            continue
        present += 1
        blob = f.read_bytes()
        sha = hashlib.sha256(blob).hexdigest()
        w, h = png_dims(f)
        if len(blob) != r["png_bytes"]:
            errors.append(f"{r['file']}: bytes {len(blob)} != trace {r['png_bytes']}")
        if sha != r["png_sha256"]:
            errors.append(f"{r['file']}: sha256 mismatch")
        if [w, h] != [r["width"], r["height"]]:
            errors.append(f"{r['file']}: dims {w}x{h} != trace {r['width']}x{r['height']}")
        if len(blob) > 1048576:
            errors.append(f"{r['file']}: exceeds 1 MiB")

    curated = 0
    man_path = cap / "golden_manifest.json"
    if man_path.exists():
        man = json.loads(man_path.read_text(encoding="utf-8"))
        by_file = {r["file"]: r for r in recs if r.get("type") == "screenshot"}
        for ent in man.get("curated_screenshots", []):
            curated += 1
            f = cap / ent["file"]
            if not f.exists():
                errors.append(f"manifest {ent['file']}: missing file")
                continue
            blob = f.read_bytes()
            sha = hashlib.sha256(blob).hexdigest()
            w, h = png_dims(f)
            if sha != ent["sha256"] or len(blob) != ent["bytes"] or [w, h] != [ent["width"], ent["height"]]:
                errors.append(f"manifest {ent['file']}: hash/size/dims mismatch")
            rec = by_file.get(ent["file"])
            if rec is None:
                errors.append(f"manifest {ent['file']}: no trace screenshot record")
            elif rec["seq"] != ent["trace_seq"] or rec["png_sha256"] != sha:
                errors.append(f"manifest {ent['file']}: trace seq/hash mismatch")
            if len(blob) > 1048576:
                errors.append(f"manifest {ent['file']}: exceeds 1 MiB")
        if curated != len(man.get("curated_screenshots", [])):
            errors.append("manifest curated count mismatch")
        if man.get("segments") is None:
            errors.append("manifest missing segments")

    print(f"records={len(recs)} screenshots_present={present} curated={curated} errors={len(errors)}")
    for e in errors[:40]:
        print("ERROR " + e, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
