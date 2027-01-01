#!/usr/bin/env python3
"""p95 helper (agent-33): semantic verifier for the uniform720 prepared-movies manifest.

The raw sha256 of `prepared_movies_manifest.json` is run-volatile because the
generator embeds `generated_utc` and `summary.wall_seconds` inside the hashed
JSON.  This verifier checks the stable semantic content instead:

  * schema `dgps4.prepared-movies.v1`, policy `uniform720`, 85 video entries
  * 85/85 passed, 0 failed, 0 escalated, all entries ok
  * output resolution 1280x720 and profile High@L4.0 for all 85
  * output_bytes == 118,386,369 and input_bytes == 484,012,981
  * recomputed pack_digest == a670e088... (per summary.pack_digest_recipe)
  * optional raw sha256 pin (if supplied) is reported but not required

Usage:
  python tools/ps4/p95/agent33/verify_uniform720_manifest.py <manifest.json>
      [--expect-raw-sha256 <hex>] [--json-out <out.json>]

Exit codes: 0 all semantic checks pass; 1 check failed; 2 IO/usage error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.prepared-movies.v1"
POLICY = "uniform720"
ENTRIES = 85
OUTPUT_BYTES = 118386369
INPUT_BYTES = 484012981
PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
RESOLUTION = "1280x720"
PROFILE = "High@L4.0"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _ok_entry(e: dict) -> bool:
    if e.get("ok") is False:
        return False
    if e.get("errors"):
        return False
    out = e.get("output") or {}
    if out.get("ok") is False or out.get("errors"):
        return False
    return True


def verify(data: dict) -> dict:
    s = data.get("summary") or {}
    vids = data.get("videos") or []
    checks: list[dict] = []

    def check(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    check("schema", data.get("schema") == SCHEMA, str(data.get("schema")))
    check("policy", data.get("policy") == POLICY, str(data.get("policy")))
    check("entries_85", len(vids) == ENTRIES and s.get("inputs") == ENTRIES
          and s.get("outputs") == ENTRIES, f"videos={len(vids)} {s.get('inputs')}/{s.get('outputs')}")
    check("passed_85_failed_0_escalated_0",
          s.get("passed") == ENTRIES and s.get("failed") == 0 and s.get("escalated") == 0,
          f"passed={s.get('passed')} failed={s.get('failed')} escalated={s.get('escalated')}")
    res = s.get("output_resolutions") or {}
    prof = s.get("output_video_profiles") or {}
    check("resolution_1280x720_all", res == {RESOLUTION: ENTRIES}, json.dumps(res))
    check("profile_high_l40_all", prof == {PROFILE: ENTRIES}, json.dumps(prof))
    check("output_bytes", s.get("output_bytes") == OUTPUT_BYTES, str(s.get("output_bytes")))
    check("input_bytes", s.get("input_bytes") == INPUT_BYTES, str(s.get("input_bytes")))

    lines = []
    in_sum = out_sum = 0
    per_entry_ok = len(vids) == ENTRIES
    for i, e in enumerate(vids):
        inp = e.get("input") or {}
        out = e.get("output") or {}
        ob = out.get("bytes")
        in_sum += int(inp.get("bytes") or 0)
        out_sum += int(ob or 0)
        if not _ok_entry(e) or e.get("index") != i:
            per_entry_ok = False
        lines.append(
            f"{e.get('index')}\t{e.get('action')}\t{inp.get('sha256')}\t"
            f"{out.get('sha256')}\t{ob}\n")
    digest = hashlib.sha256("".join(lines).encode("ascii")).hexdigest()
    check("entries_all_ok_indexed", per_entry_ok, f"n={len(vids)}")
    check("entry_byte_sums", in_sum == INPUT_BYTES and out_sum == OUTPUT_BYTES,
          f"in={in_sum} out={out_sum}")
    check("pack_digest_recomputed", digest == PACK_DIGEST, digest)
    check("pack_digest_declared",
          s.get("pack_digest_sha256") == PACK_DIGEST, str(s.get("pack_digest_sha256")))
    return {
        "schema": "dgps4.p95.uniform720-manifest-verify.v1",
        "generated_utc": utc_now(),
        "checks": checks,
        "passed": sum(1 for c in checks if c["ok"]),
        "total": len(checks),
        "ok": all(c["ok"] for c in checks),
        "pack_digest_recomputed": digest,
        "generated_utc_in_manifest": data.get("generated_utc"),
        "wall_seconds_in_manifest": s.get("wall_seconds"),
        "note": "raw manifest sha256 varies with generated_utc/wall_seconds; semantic "
                "content + pack_digest are the stable release pins",
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("manifest")
    ap.add_argument("--expect-raw-sha256", default="")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args(argv)
    path = Path(args.manifest)
    if not path.is_file():
        print(f"ERROR: manifest not found: {path}", file=sys.stderr)
        return 2
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: manifest unreadable: {exc}", file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print("ERROR: manifest is not a JSON object", file=sys.stderr)
        return 2
    res = verify(data)
    res["manifest"] = {"path": str(path), "bytes": path.stat().st_size,
                       "sha256": sha256_file(path)}
    if args.expect_raw_sha256:
        res["raw_sha256_expected"] = args.expect_raw_sha256.lower()
        res["raw_sha256_matches_expected"] = (
            res["manifest"]["sha256"] == args.expect_raw_sha256.lower())
        res["note"] += ("; raw sha256 pin matched" if res["raw_sha256_matches_expected"]
                        else "; raw sha256 differs from legacy pin (expected: run-volatile)")
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8", newline="\n")
    for c in res["checks"]:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']}: {c['detail']}")
    print(f"uniform720 manifest: {'PASS' if res['ok'] else 'FAIL'} "
          f"{res['passed']}/{res['total']} checks bytes={res['manifest']['bytes']} "
          f"sha256={res['manifest']['sha256']}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
