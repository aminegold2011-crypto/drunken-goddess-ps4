#!/usr/bin/env python3
"""p93 helper agent-58: fail-closed /app0 runtime staging gap audit.

Purpose
-------
The interim TEST-ONLY FPKG (agent-30, 2,783,248,384 B, sha256 6c411665...) and
any v2.1 rebuild stage /app0/runtime inputs (analysis/, data/, movies/,
assets/) as PKG extra files.  Independent helper findings (a13/a20/a17/a48)
identified two classes of runtime staging gaps in the 318-extra interim shape:

1. Three files hard-required by the final RuntimeEngine boot flow are absent
   from the staged tree:
     analysis/gameplay/blueprint_probe.json            (119,926 B f65d1295...)
     analysis/gameplay/extracted/event_scripts/title.json (8,457 B f393fbe3...)
     analysis/video/video_inventory.json               (491,557 B a706f8b9...)
2. The staged prepared_movies_manifest.json (all three copies, sha256
   1df0c144...) is the action-policy manifest (output_bytes 376,766,973) while
   the staged movies/*.mp4 payloads are the bundle-v2 uniform720 clips
   (118,386,369 B, all 1280x720).  19 of 85 manifest entries disagree with the
   staged payload (indices 0,2-13,51,68-70,83,84).

This tool independently recomputes both facts from an extracted PKG tree and
is fail-closed in two modes:

* ``--expect-gaps interim`` (default): PASS (exit 0) only when the observed
  gaps are *exactly* the documented interim baseline (3 missing boot files,
  19 manifest/payload mismatches at the known indices, three manifest copies
  sha256 1df0c144..., all 85 staged movies 1280x720).  Any additional or
  missing gap fails.
* ``--expect-gaps none``: PASS (exit 0) only when all three boot files are
  staged with exact bytes/sha256, the manifest copies are identical, and every
  manifest entry matches its staged payload bytes/sha256/dimensions.  Used to
  audit the final v2.1 runtime-complete staging (321-extra shape).

The audit is evidence-only: it never modifies the extract tree.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.agent58-staging-gaps/1"
DEFAULT_EXPECT = "interim"

#: Boot-required /app0 inputs missing from the 318-extra interim staging.
#: Pinned from the repository blobs (identical on origin/main, origin/agent-23/p91
#: and origin/agent-51/p93; verified with sha256sum over ``git show <ref>:<path>``).
BOOT_FILE_PINS: tuple[tuple[str, int, str], ...] = (
    (
        "analysis/gameplay/blueprint_probe.json",
        119926,
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    ),
    (
        "analysis/gameplay/extracted/event_scripts/title.json",
        8457,
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    ),
    (
        "analysis/video/video_inventory.json",
        491557,
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    ),
)

MANIFEST_RELPATHS: tuple[str, ...] = (
    "movies/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
)

INTERIM_MANIFEST_SHA256 = (
    "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
)
INTERIM_MANIFEST_BYTES = 165744
INTERIM_MANIFEST_OUTPUT_BYTES = 376766973
INTERIM_ACTUAL_MOVIE_BYTES = 118386369
INTERIM_MISMATCH_INDICES: tuple[int, ...] = (
    0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 51, 68, 69, 70, 83, 84,
)
UNIFORM_DIMS: tuple[int, int] = (1280, 720)


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, name: str, ok: bool, detail: str = "") -> bool:
        self.items.append(
            {"group": group, "name": name, "ok": bool(ok), "detail": str(detail)}
        )
        return bool(ok)

    def eq(self, group: str, name: str, got: Any, want: Any, detail: str = "") -> bool:
        ok = got == want
        return self.add(group, name, ok, detail or f"got={got!r} want={want!r}")

    def failures(self) -> list[dict[str, Any]]:
        return [item for item in self.items if not item["ok"]]

    def groups(self) -> dict[str, dict[str, int]]:
        out: dict[str, dict[str, int]] = {}
        for item in self.items:
            g = out.setdefault(item["group"], {"passed": 0, "failed": 0, "total": 0})
            g["total"] += 1
            if item["ok"]:
                g["passed"] += 1
            else:
                g["failed"] += 1
        return out


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def find_exact_box(data: bytes, target: bytes) -> tuple[int, int] | None:
    """Return (payload_start, box_end) for the first top-level box named target."""
    i = 0
    end = len(data)
    while i + 8 <= end:
        size, typ = struct.unpack(">I4s", data[i : i + 8])
        hdr = 8
        if size == 1:
            if i + 16 > end:
                return None
            size = struct.unpack(">Q", data[i + 8 : i + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - i
        if size < hdr or i + size > end:
            return None
        if typ == target:
            return i + hdr, i + size
        i += size
    return None


def iter_boxes(data: bytes, start: int, end: int):
    i = start
    while i + 8 <= end:
        size, typ = struct.unpack(">I4s", data[i : i + 8])
        hdr = 8
        if size == 1:
            if i + 16 > end:
                return
            size = struct.unpack(">Q", data[i + 8 : i + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - i
        if size < hdr or i + size > end:
            return
        yield typ, i + hdr, i + size
        i += size


def mp4_tkhd_dimensions(data: bytes) -> tuple[float, float] | None:
    """Parse the first trak tkhd width/height (16.16 fixed point)."""
    moov = find_exact_box(data, b"moov")
    if moov is None:
        return None
    for typ, s, e in iter_boxes(data, moov[0], moov[1]):
        if typ != b"trak":
            continue
        for t2, s2, e2 in iter_boxes(data, s, e):
            if t2 == b"tkhd" and e2 - s2 >= 84:
                w, h = struct.unpack(">II", data[e2 - 8 : e2])
                return w / 65536.0, h / 65536.0
    return None


def expected_boot_files() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for relpath, size, sha in BOOT_FILE_PINS:
        if len(sha) != 64:
            raise ValueError(f"bad pinned sha for {relpath}")
        out.append({"relpath": relpath, "bytes": size, "sha256": sha})
    return out


def audit_boot_files(checks: Checks, extract_root: Path, expect: str) -> dict[str, Any]:
    boot = expected_boot_files()
    observed: list[dict[str, Any]] = []
    missing: list[str] = []
    wrong: list[str] = []
    for item in boot:
        rel = item["relpath"]
        path = extract_root / rel
        present = path.is_file()
        rec: dict[str, Any] = {
            "relpath": rel,
            "expected_bytes": item["bytes"],
            "expected_sha256": item["sha256"],
            "present": present,
        }
        if present:
            actual_bytes = path.stat().st_size
            actual_sha = sha256_file(path)
            rec["actual_bytes"] = actual_bytes
            rec["actual_sha256"] = actual_sha
            ok = actual_bytes == item["bytes"] and actual_sha == item["sha256"]
            rec["match"] = ok
            checks.add("boot_files", f"boot.{rel}.sha_bytes", ok,
                       f"bytes={actual_bytes} sha256={actual_sha}")
            if not ok:
                wrong.append(rel)
        else:
            rec["match"] = False
            missing.append(rel)
            if expect == "interim":
                checks.add("boot_files", f"boot.{rel}.interim_missing", True,
                           "documented interim gap (absent)")
            else:
                checks.add("boot_files", f"boot.{rel}.present", False, "missing")
        observed.append(rec)

    if expect == "interim":
        # The documented interim gap is that all three are missing.  If a file
        # appears, the baseline changed and the check must be revisited.
        checks.eq("boot_files", "boot.missing_set", sorted(missing),
                  sorted(x["relpath"] for x in boot))
        checks.eq("boot_files", "boot.wrong_set", wrong, [])
    else:
        checks.eq("boot_files", "boot.missing_set", missing, [])
        checks.eq("boot_files", "boot.wrong_set", wrong, [])
    return {
        "expected": boot,
        "observed": observed,
        "missing": missing,
        "wrong": wrong,
    }


def audit_manifest_copies(checks: Checks, extract_root: Path,
                          expect: str) -> dict[str, Any]:
    copies: list[dict[str, Any]] = []
    hashes: dict[str, str] = {}
    sizes: dict[str, int] = {}
    for rel in MANIFEST_RELPATHS:
        path = extract_root / rel
        present = path.is_file()
        rec: dict[str, Any] = {"relpath": rel, "present": present}
        if present:
            sha = sha256_file(path)
            size = path.stat().st_size
            rec["sha256"] = sha
            rec["bytes"] = size
            hashes[rel] = sha
            sizes[rel] = size
            checks.add("manifest_copies", f"manifest.{rel}.present", True,
                       f"{size} B {sha}")
        else:
            checks.add("manifest_copies", f"manifest.{rel}.present", False, "missing")
        copies.append(rec)

    unique_hashes = sorted(set(hashes.values()))
    checks.add("manifest_copies", "manifest.copies_identical",
               len(hashes) == len(MANIFEST_RELPATHS) and len(unique_hashes) == 1,
               f"unique_hashes={unique_hashes}")
    if expect == "interim":
        for rel, sha in hashes.items():
            checks.eq("manifest_copies", f"manifest.{rel}.interim_sha", sha,
                      INTERIM_MANIFEST_SHA256)
        for rel, size in sizes.items():
            checks.eq("manifest_copies", f"manifest.{rel}.interim_bytes", size,
                      INTERIM_MANIFEST_BYTES)
    return {"copies": copies, "unique_hashes": unique_hashes}


def audit_movies(checks: Checks, extract_root: Path, expect: str) -> dict[str, Any]:
    manifest_path = extract_root / MANIFEST_RELPATHS[0]
    out: dict[str, Any] = {
        "manifest_present": manifest_path.is_file(),
        "manifest_output_bytes": None,
        "actual_movie_bytes": 0,
        "entry_count": 0,
        "mismatch_indices": [],
        "missing_indices": [],
        "dims_histogram": {},
        "non_uniform_dims_indices": [],
        "mismatches": [],
    }
    if not manifest_path.is_file():
        checks.add("movies", "movies.manifest_present", False, "missing")
        return out
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        checks.add("movies", "movies.manifest_parse", False, str(exc))
        return out
    checks.add("movies", "movies.manifest_parse", True, "")
    videos = manifest.get("videos")
    if not isinstance(videos, list) or not videos:
        checks.add("movies", "movies.manifest_videos", False, "missing/empty videos")
        return out
    checks.add("movies", "movies.manifest_videos", True, f"{len(videos)} entries")
    out["entry_count"] = len(videos)

    summary = manifest.get("summary") if isinstance(manifest.get("summary"), dict) else {}
    manifest_output_bytes = summary.get("output_bytes")
    out["manifest_output_bytes"] = manifest_output_bytes

    mismatches: list[dict[str, Any]] = []
    mismatch_indices: list[int] = []
    missing_indices: list[int] = []
    dims_hist: dict[str, int] = {}
    non_uniform: list[int] = []
    actual_total = 0

    for pos, entry in enumerate(videos):
        idx = entry.get("index", pos)
        rel = entry.get("output_relpath")
        claimed = entry.get("output") if isinstance(entry.get("output"), dict) else {}
        checks.add("movies", f"movies.entry_{idx}.shape",
                   isinstance(rel, str) and isinstance(idx, int) and
                   isinstance(claimed.get("bytes"), int) and
                   isinstance(claimed.get("sha256"), str),
                   f"relpath={rel!r}")
        if not isinstance(rel, str) or not isinstance(idx, int):
            missing_indices.append(pos)
            mismatch_indices.append(pos)
            continue
        path = extract_root / rel
        if not path.is_file():
            missing_indices.append(idx)
            mismatch_indices.append(idx)
            mismatches.append({"index": idx, "relpath": rel, "reason": "missing"})
            checks.add("movies", f"movies.entry_{idx}.present", False, "missing")
            continue
        size = path.stat().st_size
        actual_total += size
        sha = sha256_file(path)
        dims = mp4_tkhd_dimensions(path.read_bytes())
        dim_key = "unknown" if dims is None else f"{int(round(dims[0]))}x{int(round(dims[1]))}"
        dims_hist[dim_key] = dims_hist.get(dim_key, 0) + 1
        if dims is None or (int(round(dims[0])), int(round(dims[1]))) != UNIFORM_DIMS:
            non_uniform.append(idx)
        bytes_ok = size == claimed.get("bytes")
        sha_ok = sha == claimed.get("sha256")
        dims_ok = dims is not None and (
            int(round(dims[0])) == claimed.get("width") and
            int(round(dims[1])) == claimed.get("height")
        )
        if not (bytes_ok and sha_ok and dims_ok):
            mismatch_indices.append(idx)
            mismatches.append({
                "index": idx,
                "relpath": rel,
                "filename": entry.get("filename"),
                "action": entry.get("action"),
                "claimed_bytes": claimed.get("bytes"),
                "actual_bytes": size,
                "claimed_sha256": claimed.get("sha256"),
                "actual_sha256": sha,
                "claimed_dims": [claimed.get("width"), claimed.get("height")],
                "actual_dims": list(dims) if dims else None,
                "manifest_sha_ok": sha_ok,
                "manifest_bytes_ok": bytes_ok,
                "manifest_dims_ok": dims_ok,
            })

    out.update({
        "actual_movie_bytes": actual_total,
        "mismatch_indices": mismatch_indices,
        "missing_indices": missing_indices,
        "dims_histogram": dims_hist,
        "non_uniform_dims_indices": non_uniform,
        "mismatches": mismatches,
    })

    checks.eq("movies", "movies.entry_count", len(videos), 85)
    checks.eq("movies", "movies.missing_indices", missing_indices, [])
    checks.eq("movies", "movies.all_staged_uniform720",
              non_uniform, [])
    checks.eq("movies", "movies.dims_histogram_uniform_only",
              sorted(dims_hist.keys()), [f"{UNIFORM_DIMS[0]}x{UNIFORM_DIMS[1]}"])
    if expect == "interim":
        checks.eq("movies", "movies.interim_manifest_output_bytes",
                  manifest_output_bytes, INTERIM_MANIFEST_OUTPUT_BYTES)
        checks.eq("movies", "movies.interim_actual_movie_bytes",
                  actual_total, INTERIM_ACTUAL_MOVIE_BYTES)
        checks.eq("movies", "movies.interim_mismatch_indices",
                  sorted(mismatch_indices), list(INTERIM_MISMATCH_INDICES))
        checks.add("movies", "movies.interim_mismatch_count",
                   len(mismatch_indices) == len(INTERIM_MISMATCH_INDICES),
                   f"count={len(mismatch_indices)}")
    else:
        checks.eq("movies", "movies.final_mismatch_indices", mismatch_indices, [])
        checks.add("movies", "movies.final_manifest_output_bytes",
                   manifest_output_bytes == actual_total,
                   f"manifest={manifest_output_bytes} actual={actual_total}")
    return out


def cmd_audit(args: argparse.Namespace) -> int:
    extract_root = Path(args.extract_root).resolve()
    checks = Checks()
    generated = utc_now()
    expect = args.expect_gaps
    root_ok = extract_root.is_dir()
    checks.add("inputs", "inputs.extract_root", root_ok, str(extract_root))
    if not root_ok:
        return finish(args, checks, generated, expect, extract_root, {}, {})

    boot = audit_boot_files(checks, extract_root, expect)
    manifests = audit_manifest_copies(checks, extract_root, expect)
    movies = audit_movies(checks, extract_root, expect)
    return finish(args, checks, generated, expect, extract_root, boot,
                  {"manifests": manifests, "movies": movies})


def finish(args: argparse.Namespace, checks: Checks, generated: str, expect: str,
           extract_root: Path, boot: dict[str, Any],
           details: dict[str, Any]) -> int:
    failures = checks.failures()
    passed = len(checks.items) - len(failures)
    exit_code = 0 if (checks.items and not failures) else 1
    if exit_code == 0:
        verdict = (
            "INTERIM_STAGING_GAPS_CONFIRMED"
            if expect == "interim"
            else "STAGING_COMPLETE_NO_GAPS"
        )
    else:
        verdict = "STAGING_GAP_AUDIT_FAIL"
    result = {
        "schema": SCHEMA,
        "tool": "tools/ps4/release_gate/audit_interim_staging_gaps_agent58.py",
        "generated_utc": generated,
        "extract_root": str(extract_root),
        "expect_gaps": expect,
        "verdict": verdict,
        "exit_code": exit_code,
        "summary": {
            "passed": passed,
            "failed": len(failures),
            "total": len(checks.items),
            "groups": checks.groups(),
        },
        "gaps": {
            "missing_boot_files": boot.get("missing", []),
            "wrong_boot_files": boot.get("wrong", []),
            "movies": {
                "entry_count": details.get("movies", {}).get("entry_count"),
                "mismatch_indices": details.get("movies", {}).get("mismatch_indices"),
                "manifest_output_bytes":
                    details.get("movies", {}).get("manifest_output_bytes"),
                "actual_movie_bytes":
                    details.get("movies", {}).get("actual_movie_bytes"),
                "dims_histogram": details.get("movies", {}).get("dims_histogram"),
            },
            "manifest_copies": {
                "copies": details.get("manifests", {}).get("copies"),
                "unique_hashes":
                    details.get("manifests", {}).get("unique_hashes"),
            },
        },
        "details": details,
        "checks": checks.items,
        "failures": failures,
    }
    text = json.dumps(result, indent=2, sort_keys=False)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    print(
        f"[agent58-gaps] {verdict} mode={expect} checks={passed}/{len(checks.items)} "
        f"failed={len(failures)} missing_boot={len(boot.get('missing', []))} "
        f"movie_mismatches={len(details.get('movies', {}).get('mismatch_indices', []))}"
    )
    if args.verbose:
        for item in failures[:40]:
            print(f"  FAIL {item['group']}.{item['name']}: {item['detail']}")
    return exit_code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit /app0 runtime staging gaps in an extracted p93 PKG tree "
                    "(interim baseline or final zero-gap mode)."
    )
    parser.add_argument("--extract-root", required=True,
                        help="extracted PKG uroot/ directory")
    parser.add_argument("--expect-gaps", choices=("interim", "none"),
                        default=DEFAULT_EXPECT,
                        help="interim: exact documented 3-file + 19-movie gaps; "
                             "none: final runtime-complete staging")
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--verbose", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return cmd_audit(args)


if __name__ == "__main__":
    sys.exit(main())
