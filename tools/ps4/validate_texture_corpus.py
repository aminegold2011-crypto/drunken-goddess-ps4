#!/usr/bin/env python3
"""Validate the PS4 GNM texture upload planner against the x01 corpus (task p24).

The script feeds every converted texture entry of
analysis/textures/texture_fragment.json through the real C++ planner
(src/render/ps4/ps4_gnm_texture.cpp, compiled on demand via
tools/ps4/texture_plan_cli.cpp) and checks:

  * metadata schema, format/sRGB/mip/residency/pitch consistency,
  * plan success and plan.tight_size == entry.raw_size for every entry,
  * an independent Python computation of the tight mip-chain size,
  * per-format / per-residency raw, tiled and padding bytes plus budget verdicts,
  * a deterministic sample set covering all 8 GNM formats through
    swizzle -> unswizzle round-trip with FNV-1a hashes (synthetic pattern
    payloads by default).

Optional `--payload-root DIR` verifies real converted x01 payload files
(C:\\dgps4-cache\\analysis\\textures\\runtime layout): existence, size, SHA-256
against the fragment, and swizzle/unswizzle round-trip of every payload.

Only the Python standard library and a host C++17 compiler (g++/clang++) are
required. No original game files are read or written in the default mode.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_FRAGMENT = REPO_ROOT / "analysis" / "textures" / "texture_fragment.json"
DEFAULT_OUT = REPO_ROOT / "tests" / "render" / "fixtures" / "ps4_texture_corpus_summary.json"
CLI_SRC = pathlib.Path(__file__).resolve().parent / "texture_plan_cli.cpp"
PLANNER_CPP = REPO_ROOT / "src" / "render" / "ps4" / "ps4_gnm_texture.cpp"
PLANNER_H = REPO_ROOT / "src" / "render" / "ps4" / "ps4_gnm_texture.h"

MIB = 1024 * 1024
BUDGETS = {
    "ui_target_bytes": 128 * MIB,
    "ui_cap_bytes": 192 * MIB,
    "runtime_target_bytes": 768 * MIB,
    "runtime_cap_bytes": 1024 * MIB,
    "per_entry_cap_bytes": 1024 * MIB,
    "project_budget_bytes": 2560 * MIB,
}

BLOCK_BYTES = {"bc1": 8, "bc3": 16, "bc4": 8, "bc5": 16, "bc7": 16}
UNCOMPRESSED_BPP = {"rgba8": 4, "bgra8": 4, "r8": 1}
SHIPPED_FORMATS = ("bc7", "bc3", "bc1", "bc5", "bgra8", "r8")
ALL_FORMATS = ("rgba8", "bgra8", "r8", "bc1", "bc3", "bc4", "bc5", "bc7")

# GnmDataFormat.asuint expected by the format table (see
# tests/render/test_ps4_gnm_texture.cpp test_format_table).
DATAFORMAT = {
    ("rgba8", False): 0x00FAC00A,
    ("rgba8", True): 0x00FAC90A,
    ("bgra8", False): 0x00F2E00A,
    ("bgra8", True): 0x00F2E90A,
    ("r8", False): 0x00204001,
    ("bc1", False): 0x00FAC023,
    ("bc1", True): 0x00FAC923,
    ("bc3", False): 0x00FAC025,
    ("bc3", True): 0x00FAC925,
    ("bc4", False): 0x00204026,
    ("bc5", False): 0x0022C027,
    ("bc7", False): 0x00FAC029,
    ("bc7", True): 0x00FAC929,
}


class ValidationError(RuntimeError):
    pass


def sha256_file(path: pathlib.Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


def full_mip_chain(width: int, height: int) -> int:
    return max(1, max(width, height)).bit_length()


def level_tight_size(fmt: str, width: int, height: int) -> int:
    if fmt in BLOCK_BYTES:
        return ((width + 3) // 4) * ((height + 3) // 4) * BLOCK_BYTES[fmt]
    return width * height * UNCOMPRESSED_BPP[fmt]


def expected_tight_size(fmt: str, width: int, height: int, mips: int) -> int:
    total = 0
    for level in range(mips):
        total += level_tight_size(fmt, max(1, width >> level), max(1, height >> level))
    return total


def budget_verdict(value: int, target: int, cap: int) -> str:
    if value <= target:
        return "within_target"
    if value <= cap:
        return "within_cap"
    return "over_cap"


def find_compiler(explicit: str | None) -> str:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    if os.environ.get("CXX"):
        candidates.append(os.environ["CXX"])
    candidates += ["g++", "c++", "clang++"]
    for cand in candidates:
        found = shutil.which(cand)
        if found:
            return found
        if pathlib.Path(cand).exists():
            return cand
    raise ValidationError(
        "no host C++ compiler found (tried %s); pass --cxx or set CXX" % ", ".join(candidates)
    )


def build_cli(compiler: str, work_dir: pathlib.Path) -> pathlib.Path:
    digest = hashlib.sha256()
    for path in (CLI_SRC, PLANNER_CPP, PLANNER_H):
        digest.update(path.read_bytes())
    tag = digest.hexdigest()[:16]
    suffix = ".exe" if os.name == "nt" else ""
    out = work_dir / ("texture_plan_cli_%s%s" % (tag, suffix))
    if out.exists():
        return out
    work_dir.mkdir(parents=True, exist_ok=True)
    tmp = work_dir / ("texture_plan_cli_%s.tmp%s" % (tag, suffix))
    cmd = [
        compiler,
        "-std=c++17",
        "-O2",
        "-I",
        str(REPO_ROOT / "src"),
        str(CLI_SRC),
        str(PLANNER_CPP),
        "-o",
        str(tmp),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise ValidationError(
            "failed to compile texture_plan_cli:\n  %s\nstdout:\n%s\nstderr:\n%s"
            % (" ".join(cmd), proc.stdout, proc.stderr)
        )
    tmp.replace(out)
    return out


def run_cli(cli: pathlib.Path, mode: str, lines: list[str]) -> list[list[str]]:
    proc = subprocess.run(
        [str(cli), mode],
        input=("\n".join(lines) + "\n").encode("utf-8"),
        capture_output=True,
    )
    stdout = proc.stdout.decode("utf-8", "replace")
    stderr = proc.stderr.decode("utf-8", "replace")
    rows = [ln.split("\t") for ln in stdout.splitlines() if ln]
    if len(rows) != len(lines):
        raise ValidationError(
            "texture_plan_cli %s returned %d rows for %d inputs (rc=%d)\nstdout:\n%s\nstderr:\n%s"
            % (mode, len(rows), len(lines), proc.returncode, stdout[-2000:], stderr[-2000:])
        )
    return rows


def validate_entry_metadata(entry: dict[str, Any], errors: list[str], index: int) -> None:
    def err(msg: str) -> None:
        errors.append("entry[%d] %s: %s" % (index, entry.get("path", "?"), msg))

    if entry.get("type") != "texture":
        err("type != texture")
    fmt = entry.get("format")
    meta = entry.get("meta")
    if not isinstance(meta, dict):
        err("missing meta object")
        return
    if fmt not in ALL_FORMATS:
        err("unsupported format %r" % (fmt,))
        return
    if meta.get("pixel_format") != fmt:
        err("meta.pixel_format %r != format %r" % (meta.get("pixel_format"), fmt))
    width = meta.get("width")
    height = meta.get("height")
    mips = meta.get("mip_count")
    srgb = meta.get("srgb")
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        err("invalid dimensions %r x %r" % (width, height))
        return
    if width > 16384 or height > 16384:
        err("dimensions exceed GNM 16384 limit: %dx%d" % (width, height))
    if not isinstance(mips, int) or mips < 1:
        err("invalid mip_count %r" % (mips,))
        return
    if mips > min(full_mip_chain(width, height), 16):
        err("mip_count %d exceeds full chain / GNM 16-level limit" % mips)
    if not isinstance(srgb, bool):
        err("meta.srgb is not a bool")
    if not isinstance(entry.get("raw_size"), int) or entry["raw_size"] <= 0:
        err("invalid raw_size %r" % (entry.get("raw_size"),))
    if entry.get("align") != 256:
        err("align != 256 (%r)" % (entry.get("align"),))
    if entry.get("gpu_direct") is not True:
        err("gpu_direct != true")
    if entry.get("codec") != "none":
        err("codec != none (%r)" % (entry.get("codec"),))
    sha = entry.get("sha256")
    if not isinstance(sha, str) or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
        err("invalid sha256")
    path = entry.get("path")
    if not isinstance(path, str) or not path.startswith("textures/"):
        err("invalid logical path")
    else:
        if entry.get("source") != path + ".bin":
            err("source != <path>.bin")
        if path.startswith("textures/ui/"):
            if entry.get("residency") != "preload" or entry.get("priority") != 32:
                err("UI entry must be preload/priority 32")
        else:
            if entry.get("residency") != "ondemand" or entry.get("priority") != 128:
                err("non-UI entry must be ondemand/priority 128")
    # sRGB is only meaningful for formats with an SRGB GNM dataformat.
    if srgb is True and (fmt, True) not in DATAFORMAT:
        err("format %s does not support sRGB" % fmt)
    # Tight payload size must match the documented x01 layout.
    if fmt in BLOCK_BYTES or fmt in UNCOMPRESSED_BPP:
        expected = expected_tight_size(fmt, width, height, mips)
        if entry.get("raw_size") != expected:
            err("raw_size %r != computed tight mip-chain size %d" % (entry.get("raw_size"), expected))
    # Optional pitch_bytes metadata.
    if fmt in BLOCK_BYTES:
        if "pitch_bytes" in meta:
            err("BCn entry unexpectedly has meta.pitch_bytes")
    else:
        want_pitch = width * UNCOMPRESSED_BPP[fmt]
        if meta.get("pitch_bytes") != want_pitch:
            err("meta.pitch_bytes %r != %d" % (meta.get("pitch_bytes"), want_pitch))


def summarize_plans(
    entries: list[dict[str, Any]], rows: list[list[str]], errors: list[str]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    formats: dict[str, dict[str, int]] = {}
    residency: dict[str, dict[str, int]] = {
        "ui_preload": {"entries": 0, "raw_bytes": 0, "tiled_bytes": 0, "padding_bytes": 0, "mip_levels": 0},
        "runtime_ondemand": {"entries": 0, "raw_bytes": 0, "tiled_bytes": 0, "padding_bytes": 0, "mip_levels": 0},
    }
    total_raw = 0
    total_tiled = 0
    total_padding = 0
    total_mips = 0
    total_mip0 = 0
    multi_mip = 0
    single_mip = 0
    max_mips = 0
    max_tiled = 0
    per_entry: list[dict[str, Any]] = []

    for entry, row in zip(entries, rows):
        meta = entry["meta"]
        fmt = entry["format"]
        width = meta["width"]
        height = meta["height"]
        mips = meta["mip_count"]
        srgb = meta["srgb"]
        if row[1] != "1":
            errors.append("plan failed for %s (%s %dx%d mips=%d): %s" % (entry["path"], fmt, width, height, mips, row[2] if len(row) > 2 else "?"))
            continue
        try:
            tight, tiled, padding, pitch, dataformat = (
                int(row[2]),
                int(row[3]),
                int(row[4]),
                int(row[5]),
                int(row[6]),
            )
        except (ValueError, IndexError):
            errors.append("malformed plan row for %s: %r" % (entry["path"], row))
            continue
        if tight != entry["raw_size"]:
            errors.append("%s: plan tight_size %d != raw_size %d" % (entry["path"], tight, entry["raw_size"]))
        if tiled < tight or padding != tiled - tight:
            errors.append("%s: inconsistent tiled/padding sizes %d/%d/%d" % (entry["path"], tight, tiled, padding))
        if pitch < width:
            errors.append("%s: pitch %d < width %d" % (entry["path"], pitch, width))
        want_df = DATAFORMAT.get((fmt, srgb))
        if dataformat != want_df:
            errors.append("%s: dataformat 0x%08x != expected %s" % (entry["path"], dataformat, want_df))
        fstats = formats.setdefault(
            fmt,
            {
                "entries": 0,
                "raw_bytes": 0,
                "tiled_bytes": 0,
                "padding_bytes": 0,
                "max_tiled_entry_bytes": 0,
                "mip_levels": 0,
            },
        )
        group = "ui_preload" if entry["residency"] == "preload" else "runtime_ondemand"
        for target in (fstats, residency[group]):
            target["entries"] += 1
            target["raw_bytes"] += tight
            target["tiled_bytes"] += tiled
            target["padding_bytes"] += padding
            target["mip_levels"] += mips
        fstats["max_tiled_entry_bytes"] = max(fstats["max_tiled_entry_bytes"], tiled)
        total_raw += tight
        total_tiled += tiled
        total_padding += padding
        total_mips += mips
        total_mip0 += level_tight_size(fmt, width, height)
        if mips > 1:
            multi_mip += 1
        else:
            single_mip += 1
        max_mips = max(max_mips, mips)
        max_tiled = max(max_tiled, tiled)
        per_entry.append(
            {
                "path": entry["path"],
                "format": fmt,
                "srgb": srgb,
                "width": width,
                "height": height,
                "mip_count": mips,
                "raw_size": entry["raw_size"],
                "tight_size": tight,
                "tiled_size": tiled,
                "padding_bytes": padding,
                "pitch_pixels": pitch,
                "dataformat": dataformat,
                "residency": entry["residency"],
            }
        )

    largest = max(per_entry, key=lambda e: (e["tight_size"], e["path"])) if per_entry else None
    ui = residency["ui_preload"]
    runtime = residency["runtime_ondemand"]
    budgets = {
        "limits": BUDGETS,
        "ui_raw": {"bytes": ui["raw_bytes"], "verdict": budget_verdict(ui["raw_bytes"], BUDGETS["ui_target_bytes"], BUDGETS["ui_cap_bytes"])},
        "ui_tiled": {"bytes": ui["tiled_bytes"], "verdict": budget_verdict(ui["tiled_bytes"], BUDGETS["ui_target_bytes"], BUDGETS["ui_cap_bytes"])},
        "runtime_raw": {"bytes": runtime["raw_bytes"], "verdict": budget_verdict(runtime["raw_bytes"], BUDGETS["runtime_target_bytes"], BUDGETS["runtime_cap_bytes"])},
        "runtime_tiled": {"bytes": runtime["tiled_bytes"], "verdict": budget_verdict(runtime["tiled_bytes"], BUDGETS["runtime_target_bytes"], BUDGETS["runtime_cap_bytes"])},
        "all_tiled": {"bytes": total_tiled, "verdict": budget_verdict(total_tiled, BUDGETS["runtime_target_bytes"], BUDGETS["runtime_cap_bytes"])},
        "max_entry_tiled": {"path": largest["path"] if largest else "", "bytes": max_tiled, "verdict": budget_verdict(max_tiled, BUDGETS["per_entry_cap_bytes"], BUDGETS["per_entry_cap_bytes"])},
        "project_raw": {
            "bytes": total_raw,
            "budget_bytes": BUDGETS["project_budget_bytes"],
            "percent_used_centi": (total_raw * 10000) // BUDGETS["project_budget_bytes"],
        },
    }
    totals = {
        "entries": len(entries),
        "raw_bytes": total_raw,
        "tiled_bytes": total_tiled,
        "padding_bytes": total_padding,
        "mip_levels": total_mips,
        "multi_mip_entries": multi_mip,
        "single_mip_entries": single_mip,
        "max_mip_levels": max_mips,
        "mip0_raw_bytes": total_mip0,
        "mip_chain_extra_bytes": total_raw - total_mip0,
    }
    return {
        "totals": totals,
        "formats": {k: formats[k] for k in sorted(formats)},
        "residency": residency,
        "largest_entry": largest,
        "budgets": budgets,
    }, per_entry


def select_samples(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deterministic sample set covering all 8 formats.

    For each shipped format: smallest raw_size, largest raw_size and the entry
    with the most mip levels (deduplicated by path). Plus synthetic cases for
    the two formats the shipped corpus does not use (rgba8, bc4) and an odd
    block-edge bc4 multi-mip chain.
    """
    samples: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add_corpus(entry: dict[str, Any], reason: str) -> None:
        if entry["path"] in seen:
            return
        seen.add(entry["path"])
        meta = entry["meta"]
        samples.append(
            {
                "id": "corpus:" + entry["path"],
                "source": "corpus",
                "reason": reason,
                "format": entry["format"],
                "srgb": meta["srgb"],
                "width": meta["width"],
                "height": meta["height"],
                "mip_count": meta["mip_count"],
                "expected_raw_size": entry["raw_size"],
            }
        )

    for fmt in SHIPPED_FORMATS:
        pool = [e for e in entries if e["format"] == fmt]
        pool.sort(key=lambda e: e["path"])
        if not pool:
            continue
        add_corpus(min(pool, key=lambda e: (e["raw_size"], e["path"])), "smallest")
        add_corpus(max(pool, key=lambda e: (e["raw_size"], e["path"])), "largest")
        add_corpus(max(pool, key=lambda e: (e["meta"]["mip_count"], e["path"])), "max_mips")

    synthetic = [
        ("rgba8_unorm_300x200_m1", "rgba8", False, 300, 200, 1),
        ("rgba8_srgb_256x256_m9", "rgba8", True, 256, 256, 9),
        ("bc4_unorm_13x7_m1", "bc4", False, 13, 7, 1),
        ("bc4_unorm_128x128_m8", "bc4", False, 128, 128, 8),
    ]
    for tag, fmt, srgb, width, height, mips in synthetic:
        samples.append(
            {
                "id": "synthetic:" + tag,
                "source": "synthetic",
                "reason": "format_coverage",
                "format": fmt,
                "srgb": srgb,
                "width": width,
                "height": height,
                "mip_count": mips,
                "expected_raw_size": expected_tight_size(fmt, width, height, mips),
            }
        )
    return samples


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fragment", default=str(DEFAULT_FRAGMENT))
    ap.add_argument("--out", default="", help="write deterministic JSON summary to this path")
    ap.add_argument(
        "--check",
        default="",
        help="compare the deterministic JSON summary byte-for-byte with this committed fixture",
    )
    ap.add_argument(
        "--payload-root",
        default="",
        help="optional root directory of real x01 runtime payloads (<source> paths)",
    )
    ap.add_argument("--cxx", default="", help="C++ compiler (default: CXX, g++, c++ or clang++)")
    ap.add_argument(
        "--work-dir",
        default=os.path.join(os.environ.get("TEMP", "/tmp"), "dg_p24_texture_plan"),
        help="scratch directory for the compiled planner CLI",
    )
    args = ap.parse_args()

    fragment_path = pathlib.Path(args.fragment).resolve()
    try:
        fragment_bytes = fragment_path.read_bytes()
    except OSError as exc:
        raise ValidationError("cannot read fragment %s: %s" % (fragment_path, exc))
    fragment_sha = hashlib.sha256(fragment_bytes).hexdigest()
    doc = json.loads(fragment_bytes.decode("utf-8"))
    if doc.get("schema") != "dg.asset-fragment/1":
        raise ValidationError("unexpected fragment schema %r" % (doc.get("schema"),))
    entries = doc.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ValidationError("fragment has no entries")

    errors: list[str] = []
    seen_paths: set[str] = set()
    for idx, entry in enumerate(entries):
        if entry.get("path") in seen_paths:
            errors.append("duplicate path %s" % entry.get("path"))
        seen_paths.add(entry.get("path"))
        validate_entry_metadata(entry, errors, idx)

    compiler = find_compiler(args.cxx or None)
    cli = build_cli(compiler, pathlib.Path(args.work_dir).resolve())

    batch_lines: list[str] = []
    for idx, entry in enumerate(entries):
        meta = entry["meta"]
        batch_lines.append(
            "%d\t%s\t%d\t%d\t%d\t%d"
            % (
                idx,
                entry["format"],
                1 if meta.get("srgb") else 0,
                meta.get("width", 0),
                meta.get("height", 0),
                meta.get("mip_count", 0),
            )
        )
    rows = run_cli(cli, "--batch", batch_lines)
    summary, per_entry = summarize_plans(entries, rows, errors)

    # Deterministic sample set covering all 8 formats through swizzle round-trip.
    samples = select_samples(entries)
    payload_root = pathlib.Path(args.payload_root).resolve() if args.payload_root else None
    by_path = {e["path"]: e for e in entries}
    sample_rows: list[list[str]] = []
    sample_expected: list[dict[str, Any]] = []
    payload_stats = None
    if payload_root is not None:
        # Verify every real payload, then reuse those results for corpus
        # samples and keep synthetic samples on the deterministic pattern.
        all_lines: list[str] = []
        for idx, entry in enumerate(entries):
            meta = entry["meta"]
            all_lines.append(
                "%d\t%s\t%d\t%d\t%d\t%d\t%s"
                % (
                    idx,
                    entry["format"],
                    1 if meta["srgb"] else 0,
                    meta["width"],
                    meta["height"],
                    meta["mip_count"],
                    str((payload_root / entry["source"]).resolve()),
                )
            )
        for idx, entry in enumerate(entries):
            payload_path = payload_root / entry["source"]
            if not payload_path.is_file():
                errors.append("%s: missing payload %s" % (entry["path"], payload_path))
                continue
            digest, size = sha256_file(payload_path)
            if size != entry["raw_size"]:
                errors.append("%s: payload size %d != raw_size %d" % (entry["path"], size, entry["raw_size"]))
            if digest != entry["sha256"]:
                errors.append("%s: payload sha256 mismatch" % entry["path"])
        all_rows = run_cli(cli, "--verify", all_lines)
        payload_ok = 0
        for entry, row in zip(entries, all_rows):
            if row[1] == "1" and row[4] == "1":
                payload_ok += 1
            else:
                errors.append("%s: payload verify failed (%r)" % (entry["path"], row))
        payload_stats = {
            "root_entries_checked": len(entries),
            "payloads_roundtrip_ok": payload_ok,
        }
        verify_by_index = {str(i): row for i, row in enumerate(all_rows)}
        for sample in samples:
            row = None
            if sample["source"] == "corpus":
                entry = by_path[sample["id"][len("corpus:"):]]
                idx = entries.index(entry)
                row = verify_by_index[str(idx)]
            if row is not None:
                sample_rows.append(row)
                sample_expected.append(sample)
            else:
                sample_rows.append(None)  # filled below with synthetic pattern
    else:
        sample_rows = [None] * len(samples)
        sample_expected = list(samples)

    # Run synthetic-pattern verify for samples not resolved from real payloads.
    pending = [i for i, row in enumerate(sample_rows) if row is None]
    if pending:
        lines = []
        for i in pending:
            s = samples[i]
            lines.append(
                "\t".join(
                    [
                        str(i),
                        s["format"],
                        "1" if s["srgb"] else "0",
                        str(s["width"]),
                        str(s["height"]),
                        str(s["mip_count"]),
                        "-",
                    ]
                )
            )
        rows2 = run_cli(cli, "--verify", lines)
        for i, row in zip(pending, rows2):
            sample_rows[i] = row

    sample_results: list[dict[str, Any]] = []
    for s, row in zip(samples, sample_rows):
        assert row is not None
        if row[1] != "1":
            errors.append("sample %s failed: %r" % (s["id"], row))
            continue
        tight, tiled, rt = int(row[2]), int(row[3]), row[4] == "1"
        if tight != s["expected_raw_size"]:
            errors.append("sample %s: tight %d != expected %d" % (s["id"], tight, s["expected_raw_size"]))
        if not rt:
            errors.append("sample %s: swizzle round-trip failed" % s["id"])
        sample_results.append(
            {
                "id": s["id"],
                "source": s["source"],
                "reason": s["reason"],
                "format": s["format"],
                "srgb": s["srgb"],
                "width": s["width"],
                "height": s["height"],
                "mip_count": s["mip_count"],
                "tight_size": tight,
                "tiled_size": tiled,
                "roundtrip_ok": rt,
                "tight_fnv1a64": row[5],
                "tiled_fnv1a64": row[6],
            }
        )
    sample_formats = sorted({s["format"] for s in sample_results})
    if sample_formats != sorted(ALL_FORMATS):
        errors.append("sample set does not cover all 8 formats: %r" % (sample_formats,))

    payload_section: dict[str, Any] = {
        "mode": "verified_files" if payload_root is not None else "synthetic_pattern",
        "samples_verified": len(sample_results),
        "formats_covered": sample_formats,
        "all_roundtrip_ok": all(s["roundtrip_ok"] for s in sample_results),
        "samples": sample_results,
    }
    if payload_stats is not None:
        payload_section.update(payload_stats)

    summary_doc = {
        "schema": "dg.ps4.texture_corpus_summary/1",
        "task": "p24",
        "generator": "tools/ps4/validate_texture_corpus.py",
        "fragment": {
            "path": "analysis/textures/texture_fragment.json",
            "sha256": fragment_sha,
            "schema": doc.get("schema"),
            "producer": doc.get("producer"),
            "entries": len(entries),
        },
        "planner_source": {
            "header": "src/render/ps4/ps4_gnm_texture.h",
            "source": "src/render/ps4/ps4_gnm_texture.cpp",
            "cli": "tools/ps4/texture_plan_cli.cpp",
        },
        "totals": summary["totals"],
        "formats": summary["formats"],
        "residency": summary["residency"],
        "largest_entry": summary["largest_entry"],
        "budgets": summary["budgets"],
        "payload_verification": payload_section,
    }

    # Human-readable output.
    print("fragment: %s" % fragment_path)
    print("  sha256=%s entries=%d" % (fragment_sha, len(entries)))
    print("planner CLI: %s (%s)" % (cli, compiler))
    t = summary["totals"]
    print(
        "plans: ok=%d/%d raw=%d tiled=%d padding=%d mips=%d"
        % (len(per_entry), len(entries), t["raw_bytes"], t["tiled_bytes"], t["padding_bytes"], t["mip_levels"])
    )
    for fmt in sorted(summary["formats"]):
        f = summary["formats"][fmt]
        print(
            "  %-5s entries=%-4d raw=%-11d tiled=%-11d padding=%-8d max_tiled=%d"
            % (fmt, f["entries"], f["raw_bytes"], f["tiled_bytes"], f["padding_bytes"], f["max_tiled_entry_bytes"])
        )
    for key in ("ui_preload", "runtime_ondemand"):
        r = summary["residency"][key]
        print(
            "  residency %-16s entries=%-4d raw=%-11d tiled=%-11d padding=%d"
            % (key, r["entries"], r["raw_bytes"], r["tiled_bytes"], r["padding_bytes"])
        )
    b = summary["budgets"]
    for key in ("ui_raw", "ui_tiled", "runtime_raw", "runtime_tiled", "all_tiled"):
        print("  budget %-14s %d bytes -> %s" % (key, b[key]["bytes"], b[key]["verdict"]))
    print(
        "  sample set: %d samples, formats=%s, roundtrip_ok=%s, mode=%s"
        % (
            payload_section["samples_verified"],
            ",".join(payload_section["formats_covered"]),
            payload_section["all_roundtrip_ok"],
            payload_section["mode"],
        )
    )
    if payload_stats is not None:
        print("  real payloads: %d/%d round-trip ok" % (payload_stats["payloads_roundtrip_ok"], payload_stats["root_entries_checked"]))

    text = json.dumps(summary_doc, indent=2, sort_keys=True) + "\n"
    encoded = text.encode("ascii")
    if args.out:
        out_path = pathlib.Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(encoded)
        print("wrote %s (%d bytes)" % (out_path, len(text)))
    if args.check:
        check_path = pathlib.Path(args.check)
        try:
            expected = check_path.read_bytes()
        except OSError as exc:
            errors.append("cannot read --check fixture %s: %s" % (check_path, exc))
        else:
            if expected != encoded:
                errors.append(
                    "--check fixture %s differs from generated summary (expected sha256 %s, got %s)"
                    % (
                        check_path,
                        hashlib.sha256(expected).hexdigest(),
                        hashlib.sha256(encoded).hexdigest(),
                    )
                )
            else:
                print("check: %s matches (%d bytes, sha256=%s)" % (check_path, len(encoded), hashlib.sha256(encoded).hexdigest()))

    if errors:
        for msg in errors[:50]:
            print("ERROR: " + msg, file=sys.stderr)
        if len(errors) > 50:
            print("ERROR: ... %d more" % (len(errors) - 50), file=sys.stderr)
        print("FAILED: %d errors" % len(errors), file=sys.stderr)
        return 1
    print("OK: %d corpus entries planned and %d sample textures round-tripped" % (len(entries), len(sample_results)))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ValidationError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        sys.exit(1)
