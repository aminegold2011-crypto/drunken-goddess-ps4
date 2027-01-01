#!/usr/bin/env python3
"""Original screenshot / golden capture harness integration for task p88.

This tool ties the committed real original-game screenshot evidence to the
host real-asset UI runtime and to the parity harness (``tools/ui/p88_parity.py``)
so the p88 original-vs-port comparison can be reproduced end to end from the
repository plus an out-of-repo asset cache, with no manual decode/rename steps:

1. ``verify``  - verify the committed original screenshot evidence in memory:
   decode every p49 ``.png.b64`` shot from
   ``analysis/rev/captures/p49/{boot_title,late_flow}`` and check its
   ``.sha256`` sidecar, ``b64`` size/hash, decoded PNG size/hash, IHDR
   dimensions (960x540) and manifest ``exe_sha256`` against the shipping UE 5.8
   executable; verify every curated p02 golden PNG under
   ``analysis/rev/captures/shots`` against ``golden_manifest.json``; then
   cross-check that every mapping entry in
   ``analysis/ui/runtime/p88_shot_mapping.json`` resolves to exactly one
   verified shot and to a known p18 flow scenario.
2. ``prepare`` - run ``verify`` and materialize the decoded p49 originals into
   an out-of-repo directory (``<originals>/p49_boot_title/*.png`` and
   ``<originals>/p49_late_flow/*.png``) expected by ``p88_parity.py``.  The
   p02 shots stay in place under ``analysis/rev/captures/shots``.  Existing
   decoded files are compared byte-for-byte (never trusted blindly) and only
   rewritten on ``--force``.  The committed mapping is then validated with
   ``p88_parity.validate_mapping`` against the materialized originals.
3. ``render``  - run the host UI flow demo (``dg_ui_real_flow_demo.exe``) for
   every p18 scenario with the default clear colour plus black/white clear
   frames (3-clear matte inputs) into an out-of-repo frames directory, checking
   the demo's ``--list-scenarios`` against the committed p18 flow bindings and
   recording sidecar FNV-1a 64 hashes for each frame.
4. ``run``     - the full pipeline: ``prepare`` + ``render`` +
   ``p88_parity.py analyze`` + deterministic harness report JSON (no host
   paths) describing the verified originals, the rendered frame set and the
   resulting parity summary.

All PNGs (decoded originals, rendered port frames, parity pair copies and
imgdiff work reports) stay in cache/work directories outside the repository.
Only the deterministic small JSON report (``analysis/ui/runtime/
p88_capture_harness.json``) and the parity evidence JSON are committed.

Examples (run from the repository root on Windows)::

    # 1. Verify the committed originals + mapping without any asset cache:
    python tools/ui/p88_capture_harness.py verify

    # 2. Decode/verify the originals into the out-of-repo cache:
    python tools/ui/p88_capture_harness.py prepare ^
        --originals-dir C:/dgps4-cache/p88/originals

    # 3. Full end-to-end capture + parity run (build first):
    python tools/ui/p88_capture_harness.py run ^
        --demo build/host/bin/dg_ui_real_flow_demo.exe ^
        --pack-dir C:/dgps4-cache/bundle ^
        --pages-dir C:/dgps4-cache/analysis/fonts/atlas ^
        --frames-dir C:/dgps4-cache/p88/port_frames_final ^
        --originals-dir C:/dgps4-cache/p88/originals ^
        --pairs-dir C:/dgps4-cache/p88/parity_pairs_final ^
        --work-dir C:/dgps4-cache/p88/imgdiff_work_final ^
        --port-label my-label ^
        --report analysis/ui/runtime/p88_capture_harness.json
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(SCRIPT_DIR))
import p88_parity as PARITY  # noqa: E402

SCHEMA_VERIFY = "dgps4.p88_capture_originals/1"
SCHEMA_HARNESS = "dgps4.p88_capture_harness/1"
GENERATOR = "tools/ui/p88_capture_harness.py"

EXPECTED_SHIPPING_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
P49_BUNDLE_SCHEMA = "dgps4.p49_bundle/1"
P02_MANIFEST_SCHEMA = "dgps4.golden_manifest/1"

DEFAULT_MAPPING = PARITY.DEFAULT_MAPPING
DEFAULT_ORIGINALS_DIR = PARITY.DEFAULT_ORIGINALS_DIR
DEFAULT_P02_SHOTS = PARITY.DEFAULT_P02_SHOTS
DEFAULT_EVIDENCE = PARITY.DEFAULT_EVIDENCE
DEFAULT_REPORT = "analysis/ui/runtime/p88_capture_harness.json"
SCENARIO_BINDINGS = PARITY.SCENARIO_BINDINGS
FRAME_W = PARITY.FRAME_W
FRAME_H = PARITY.FRAME_H

CLEAR_DEFAULT = "0x101018FF"
CLEAR_BLACK = "0x000000FF"
CLEAR_WHITE = "0xFFFFFFFF"
CLEAR_VARIANTS: Tuple[Tuple[str, str, str, bool], ...] = (
    ("default", "", CLEAR_DEFAULT, True),
    ("black", "_black", CLEAR_BLACK, False),
    ("white", "_white", CLEAR_WHITE, False),
)
DEFAULT_JOBS = 4
DEMO_TIMEOUT_SECONDS = 300

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_DEMO_FNV_RE = re.compile(r"fnv1a64=(0x[0-9A-Fa-f]{16})")
_DEMO_CALLS_RE = re.compile(r"draw_calls=(\d+)")
_DEMO_MISSING_GLYPHS_RE = re.compile(r"text_missing_glyphs=(\d+)")


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def png_dimensions(data: bytes) -> Tuple[int, int]:
    """Return ``(width, height)`` from a PNG IHDR chunk; raise ValueError."""
    if len(data) < 33 or data[:8] != PNG_SIGNATURE:
        raise ValueError("missing PNG signature")
    if data[12:16] != b"IHDR":
        raise ValueError("first PNG chunk is not IHDR")
    width, height = struct.unpack(">II", data[16:24])
    if width <= 0 or height <= 0:
        raise ValueError("non-positive PNG dimensions %dx%d" % (width, height))
    return int(width), int(height)


def parse_sha256_sidecar(text: str) -> Tuple[str, str]:
    """Parse ``<sha256>  <filename>`` (sha256sum text format).

    Returns ``(sha256_hex, filename)``; raises ``ValueError`` on malformed
    content or a non-hex digest.
    """
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) != 1:
        raise ValueError("expected exactly one line, got %d" % len(lines))
    line = lines[0].strip()
    parts = line.split(None, 1)
    if len(parts) != 2:
        raise ValueError("expected '<sha256>  <filename>'")
    digest, name = parts[0].strip(), parts[1].strip()
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("malformed sha256 digest %r" % digest)
    name = name.lstrip("*")
    if not name or "/" in name or "\\" in name:
        raise ValueError("unexpected filename in sidecar: %r" % name)
    return digest, name


def _safe_relative(rel: Any) -> Optional[str]:
    """Return a normalized POSIX relative path, or None if unsafe/empty."""
    if not isinstance(rel, str) or not rel.strip():
        return None
    text = rel.replace("\\", "/")
    if text.startswith("/") or re.match(r"^[A-Za-z]:", text):
        return None
    parts = [p for p in text.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        return None
    return "/".join(parts)


def parse_demo_stdout(stdout: str) -> Dict[str, Any]:
    """Extract the deterministic ``sink``/resource counters from demo stdout."""
    fnv = _DEMO_FNV_RE.search(stdout or "")
    calls = _DEMO_CALLS_RE.search(stdout or "")
    missing = _DEMO_MISSING_GLYPHS_RE.search(stdout or "")
    out: Dict[str, Any] = {"fnv1a64": None, "draw_calls": None, "text_missing_glyphs": None}
    if fnv:
        out["fnv1a64"] = "0x" + fnv.group(1)[2:].upper()
    if calls:
        out["draw_calls"] = int(calls.group(1))
    if missing:
        out["text_missing_glyphs"] = int(missing.group(1))
    return out


def _resolve_under_repo(repo: Path, value: Optional[str], default: str) -> Path:
    text = default if value is None else value
    p = Path(text)
    if not p.is_absolute():
        p = repo / p
    return p.resolve()


def _rel_posix(path: Path, repo: Path) -> Optional[str]:
    try:
        return path.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return None


def write_json_deterministic(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=1, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------
# Original screenshot verification
# ---------------------------------------------------------------------------

def verify_p49_bundle(
    set_name: str,
    bundle_dir: Path,
    bundle_rel: str,
    manifest_rel: str,
    expected_exe_sha256: str,
) -> Tuple[Dict[str, Any], Dict[str, bytes], List[str]]:
    """Verify one p49 compact bundle and decode its PNG shots in memory."""
    errors: List[str] = []
    decoded: Dict[str, bytes] = {}
    shots_out: List[Dict[str, Any]] = []
    manifest_path = bundle_dir / "manifest.json"
    report: Dict[str, Any] = {
        "kind": "p49_bundle",
        "bundle": bundle_rel,
        "manifest": manifest_rel,
        "manifest_sha256": None,
        "exe_sha256": None,
        "exe_sha256_matches_shipping": False,
        "shots": shots_out,
        "shot_count": 0,
        "total_png_bytes": 0,
    }
    try:
        manifest_raw = manifest_path.read_bytes()
        manifest = json.loads(manifest_raw.decode("utf-8"))
    except (OSError, ValueError) as exc:
        errors.append("%s: cannot read manifest %s: %s" % (set_name, manifest_rel, exc))
        return report, decoded, errors
    report["manifest_sha256"] = sha256_bytes(manifest_raw)
    if not isinstance(manifest, dict):
        errors.append("%s: manifest is not a JSON object" % set_name)
        return report, decoded, errors
    if manifest.get("schema") != P49_BUNDLE_SCHEMA:
        errors.append("%s: manifest schema %r != %r" % (set_name, manifest.get("schema"), P49_BUNDLE_SCHEMA))
    exe_sha = manifest.get("exe_sha256")
    report["exe_sha256"] = exe_sha
    matches = exe_sha == expected_exe_sha256
    report["exe_sha256_matches_shipping"] = matches
    if not matches:
        errors.append("%s: exe_sha256 %r is not the shipping exe %s" % (set_name, exe_sha, expected_exe_sha256))

    shots = manifest.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("%s: manifest has no shots list" % set_name)
        return report, decoded, errors

    seen_tags = set()
    seen_names = set()
    total_bytes = 0
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            errors.append("%s: shot #%d is not an object" % (set_name, index))
            continue
        tag = str(shot.get("tag", ""))
        raw_name = str(shot.get("raw_name", ""))
        prefix = "%s/%s" % (set_name, tag or "#%d" % index)
        if not tag or not raw_name:
            errors.append("%s: missing tag or raw_name" % prefix)
            continue
        if tag in seen_tags:
            errors.append("%s: duplicate shot tag" % prefix)
        seen_tags.add(tag)
        if raw_name in seen_names:
            errors.append("%s: duplicate raw_name %s" % (prefix, raw_name))
        seen_names.add(raw_name)
        if "/" in raw_name or "\\" in raw_name or raw_name in (".", ".."):
            errors.append("%s: unsafe raw_name %r" % (prefix, raw_name))
            continue
        b64_rel = _safe_relative(shot.get("b64_file"))
        sha_rel = _safe_relative(shot.get("sha256_file"))
        if b64_rel is None or sha_rel is None:
            errors.append("%s: missing or unsafe b64_file/sha256_file" % prefix)
            continue
        shot_errors_before = len(errors)

        b64_path = bundle_dir / b64_rel
        try:
            b64_bytes = b64_path.read_bytes()
        except OSError as exc:
            errors.append("%s: cannot read %s: %s" % (prefix, b64_rel, exc))
            continue
        if shot.get("b64_bytes") != len(b64_bytes):
            errors.append("%s: b64 byte size %d != manifest %r" % (prefix, len(b64_bytes), shot.get("b64_bytes")))
        b64_sha = sha256_bytes(b64_bytes)
        if b64_sha != shot.get("b64_sha256"):
            errors.append("%s: b64 sha256 mismatch (file=%s manifest=%s)" % (prefix, b64_sha[:16], str(shot.get("b64_sha256"))[:16]))
        try:
            png_bytes = base64.b64decode(b64_bytes.decode("ascii").strip(), validate=True)
        except (UnicodeDecodeError, ValueError) as exc:
            errors.append("%s: base64 decode failed: %s" % (prefix, exc))
            continue
        if len(png_bytes) != shot.get("png_bytes"):
            errors.append("%s: png byte size %d != manifest %r" % (prefix, len(png_bytes), shot.get("png_bytes")))
        png_sha = sha256_bytes(png_bytes)
        if png_sha != shot.get("png_sha256"):
            errors.append("%s: png sha256 mismatch (decoded=%s manifest=%s)" % (prefix, png_sha[:16], str(shot.get("png_sha256"))[:16]))
        try:
            dims = png_dimensions(png_bytes)
        except ValueError as exc:
            errors.append("%s: decoded PNG invalid: %s" % (prefix, exc))
            continue
        if dims != (shot.get("width"), shot.get("height")):
            errors.append("%s: PNG dimensions %dx%d != manifest %rx%r" % (prefix, dims[0], dims[1], shot.get("width"), shot.get("height")))
        if dims != (FRAME_W, FRAME_H):
            errors.append("%s: PNG dimensions %dx%d are not the %dx%d parity frame size" % (prefix, dims[0], dims[1], FRAME_W, FRAME_H))

        sha_path = bundle_dir / sha_rel
        try:
            sidecar_text = sha_path.read_text(encoding="utf-8")
        except OSError as exc:
            errors.append("%s: cannot read sidecar %s: %s" % (prefix, sha_rel, exc))
            sidecar_text = None
        if sidecar_text is not None:
            try:
                sidecar_sha, sidecar_name = parse_sha256_sidecar(sidecar_text)
            except ValueError as exc:
                errors.append("%s: malformed sha256 sidecar: %s" % (prefix, exc))
            else:
                if sidecar_sha != png_sha:
                    errors.append("%s: sidecar sha256 %s != decoded PNG %s" % (prefix, sidecar_sha[:16], png_sha[:16]))
                if sidecar_name != raw_name:
                    errors.append("%s: sidecar filename %r != raw_name %r" % (prefix, sidecar_name, raw_name))

        if len(errors) != shot_errors_before:
            continue
        decoded[raw_name] = png_bytes
        total_bytes += len(png_bytes)
        shots_out.append({
            "reference_file": raw_name,
            "shot_tag": tag,
            "png_sha256": png_sha,
            "png_bytes": len(png_bytes),
            "width": dims[0],
            "height": dims[1],
            "source": bundle_rel + "/" + b64_rel,
        })

    report["shot_count"] = len(shots_out)
    report["total_png_bytes"] = total_bytes
    report["shots"] = shots_out
    return report, decoded, errors


def verify_p02_set(
    set_name: str,
    set_spec: Dict[str, Any],
    repo: Path,
    shots_dir: Path,
    expected_exe_sha256: str,
) -> Tuple[Dict[str, Any], List[str]]:
    """Verify the committed p02 curated golden screenshots against their manifest."""
    errors: List[str] = []
    shots_out: List[Dict[str, Any]] = []
    manifest_rel = str(set_spec.get("manifest", ""))
    manifest_path = repo / manifest_rel
    report: Dict[str, Any] = {
        "kind": "p02_shots",
        "shots_dir": set_spec.get("originals_subdir"),
        "manifest": manifest_rel,
        "manifest_sha256": None,
        "exe_sha256": None,
        "exe_sha256_matches_shipping": False,
        "shots": shots_out,
        "shot_count": 0,
        "total_png_bytes": 0,
    }
    try:
        manifest_raw = manifest_path.read_bytes()
        manifest = json.loads(manifest_raw.decode("utf-8"))
    except (OSError, ValueError) as exc:
        errors.append("%s: cannot read manifest %s: %s" % (set_name, manifest_rel, exc))
        return report, errors
    report["manifest_sha256"] = sha256_bytes(manifest_raw)
    if not isinstance(manifest, dict):
        errors.append("%s: manifest is not a JSON object" % set_name)
        return report, errors
    if manifest.get("schema") != P02_MANIFEST_SCHEMA:
        errors.append("%s: manifest schema %r != %r" % (set_name, manifest.get("schema"), P02_MANIFEST_SCHEMA))
    session = manifest.get("session") if isinstance(manifest.get("session"), dict) else {}
    exe_sha = session.get("exe_sha256")
    report["exe_sha256"] = exe_sha
    matches = exe_sha == expected_exe_sha256
    report["exe_sha256_matches_shipping"] = matches
    if not matches:
        errors.append("%s: session.exe_sha256 %r is not the shipping exe %s" % (set_name, exe_sha, expected_exe_sha256))

    curated = manifest.get("curated_screenshots")
    if not isinstance(curated, list) or not curated:
        errors.append("%s: manifest has no curated_screenshots list" % set_name)
        return report, errors

    seen_names = set()
    total_bytes = 0
    for index, item in enumerate(curated):
        if not isinstance(item, dict):
            errors.append("%s: curated shot #%d is not an object" % (set_name, index))
            continue
        rel = _safe_relative(item.get("file"))
        if rel is None:
            errors.append("%s: curated shot #%d has unsafe file %r" % (set_name, index, item.get("file")))
            continue
        fname = rel.split("/")[-1]
        # Mapping shot_tag for p02_golden is the PNG file stem (e.g.
        # "001_probe_01"); the manifest "tag" field is the shorter capture tag
        # ("probe_01"), kept in "manifest_tag" for reference.
        stem = fname[:-4] if fname.lower().endswith(".png") else fname
        prefix = "%s/%s" % (set_name, stem)
        if fname in seen_names:
            errors.append("%s: duplicate curated file %s" % (prefix, fname))
        seen_names.add(fname)
        shot_path = shots_dir / fname
        try:
            data = shot_path.read_bytes()
        except OSError as exc:
            errors.append("%s: cannot read %s: %s" % (prefix, fname, exc))
            continue
        shot_errors_before = len(errors)
        if item.get("sha256") != sha256_bytes(data):
            errors.append("%s: sha256 mismatch (file=%s manifest=%s)" % (prefix, sha256_bytes(data)[:16], str(item.get("sha256"))[:16]))
        if item.get("bytes") != len(data):
            errors.append("%s: byte size %d != manifest %r" % (prefix, len(data), item.get("bytes")))
        try:
            dims = png_dimensions(data)
        except ValueError as exc:
            errors.append("%s: invalid PNG: %s" % (prefix, exc))
            continue
        if dims != (item.get("width"), item.get("height")):
            errors.append("%s: dimensions %dx%d != manifest %rx%r" % (prefix, dims[0], dims[1], item.get("width"), item.get("height")))
        if dims != (FRAME_W, FRAME_H):
            errors.append("%s: dimensions %dx%d are not the %dx%d parity frame size" % (prefix, dims[0], dims[1], FRAME_W, FRAME_H))
        if len(errors) != shot_errors_before:
            continue
        total_bytes += len(data)
        shots_out.append({
            "reference_file": fname,
            "shot_tag": stem,
            "manifest_tag": str(item.get("tag", "")),
            "png_sha256": sha256_bytes(data),
            "png_bytes": len(data),
            "width": dims[0],
            "height": dims[1],
            "source": str(set_spec.get("originals_subdir") or DEFAULT_P02_SHOTS).replace("\\", "/") + "/" + fname,
        })

    report["shot_count"] = len(shots_out)
    report["total_png_bytes"] = total_bytes
    report["shots"] = shots_out
    return report, errors


def cross_check_mapping(
    mapping: Dict[str, Any],
    verified_sets: Dict[str, Dict[str, Any]],
    scenario_ids: Sequence[str],
) -> Tuple[List[str], Dict[str, int]]:
    """Cross-check mapping entries against verified reference-set shots."""
    errors: List[str] = []
    entries = mapping.get("entries") if isinstance(mapping.get("entries"), list) else []
    classes = mapping.get("mapping_classes") if isinstance(mapping.get("mapping_classes"), dict) else {}
    sid_set = set(scenario_ids)

    by_tag: Dict[str, Dict[str, str]] = {}
    for set_name, set_report in verified_sets.items():
        table: Dict[str, str] = {}
        for shot in set_report.get("shots", []):
            table[str(shot["shot_tag"])] = str(shot["reference_file"])
        by_tag[set_name] = table

    seen_ids = set()
    seen_refs = set()
    covered: Dict[str, set] = {name: set() for name in verified_sets}
    with_scenario = 0
    no_scenario = 0
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append("mapping entry #%d is not an object" % idx)
            continue
        eid = str(entry.get("id", "#%d" % idx))
        if eid in seen_ids:
            errors.append("mapping: duplicate entry id %s" % eid)
        seen_ids.add(eid)
        set_name = entry.get("reference_set")
        if set_name not in verified_sets:
            errors.append("%s: unknown reference_set %r" % (eid, set_name))
            continue
        ref_file = str(entry.get("reference_file", ""))
        tag = str(entry.get("shot_tag", ""))
        expected = by_tag[set_name].get(tag)
        if expected is None:
            errors.append("%s: shot_tag %r not found in verified set %s" % (eid, tag, set_name))
        elif expected != ref_file:
            errors.append("%s: reference_file %r != manifest shot %r" % (eid, ref_file, expected))
        ref_key = (set_name, ref_file)
        if ref_key in seen_refs:
            errors.append("%s: duplicate reference %s/%s" % (eid, set_name, ref_file))
        seen_refs.add(ref_key)
        covered.setdefault(set_name, set()).add(ref_file)

        mapping_class = entry.get("mapping")
        if mapping_class not in classes:
            errors.append("%s: unknown mapping class %r" % (eid, mapping_class))
        scenario = entry.get("port_scenario")
        if scenario is None:
            no_scenario += 1
            if mapping_class != "no_port_scenario":
                errors.append("%s: null port_scenario requires mapping no_port_scenario" % eid)
        else:
            with_scenario += 1
            if mapping_class == "no_port_scenario":
                errors.append("%s: no_port_scenario mapping must have null port_scenario" % eid)
            if not isinstance(scenario, str) or scenario not in sid_set:
                errors.append("%s: unknown p18 scenario %r" % (eid, scenario))
        if not str(entry.get("note", "")).strip():
            errors.append("%s: empty note" % eid)

    for set_name, set_report in verified_sets.items():
        names = {str(s["reference_file"]) for s in set_report.get("shots", [])}
        missing = sorted(names - covered.get(set_name, set()))
        for name in missing:
            errors.append("mapping: %s shot not mapped: %s" % (set_name, name))
    return errors, {
        "entries": len(entries),
        "with_port_scenario": with_scenario,
        "no_port_scenario": no_scenario,
        "mapped_references": len(seen_refs),
    }


def verify_originals(
    repo: Path,
    mapping_rel: str = DEFAULT_MAPPING,
    p02_shots_dir: Optional[Path] = None,
    expected_exe_sha256: str = EXPECTED_SHIPPING_EXE_SHA256,
) -> Tuple[Dict[str, Any], Dict[str, Dict[str, bytes]], List[str]]:
    """Verify all committed original screenshots referenced by the mapping.

    Returns ``(report, decoded_p49_by_set, errors)``; ``decoded_p49_by_set``
    maps reference-set name -> {raw_name: png_bytes} for p49 bundles only.
    """
    errors: List[str] = []
    decoded_sets: Dict[str, Dict[str, bytes]] = {}
    mapping_path = _resolve_under_repo(repo, mapping_rel, DEFAULT_MAPPING)
    report: Dict[str, Any] = {
        "schema": SCHEMA_VERIFY,
        "generator": GENERATOR,
        "expected_shipping_exe_sha256": expected_exe_sha256,
        "mapping": {"path": mapping_rel, "sha256": None},
        "reference_sets": {},
        "totals": {},
        "errors": errors,
        "ok": False,
    }
    try:
        mapping_raw = mapping_path.read_bytes()
        mapping = json.loads(mapping_raw.decode("utf-8"))
    except (OSError, ValueError) as exc:
        errors.append("cannot read mapping %s: %s" % (mapping_rel, exc))
        return report, decoded_sets, errors
    report["mapping"]["sha256"] = sha256_bytes(mapping_raw)
    if not isinstance(mapping, dict):
        errors.append("mapping root is not a JSON object")
        return report, decoded_sets, errors
    if mapping.get("schema") != PARITY.MAPPING_SCHEMA:
        errors.append("mapping schema %r != %r" % (mapping.get("schema"), PARITY.MAPPING_SCHEMA))
    refsets = mapping.get("reference_sets")
    if not isinstance(refsets, dict) or not refsets:
        errors.append("mapping reference_sets missing or empty")
        return report, decoded_sets, errors

    shots_dir = p02_shots_dir if p02_shots_dir is not None else (repo / DEFAULT_P02_SHOTS)
    verified_sets: Dict[str, Dict[str, Any]] = {}
    for set_name in sorted(refsets):
        refset = refsets[set_name]
        if not isinstance(refset, dict):
            errors.append("reference set %s is not an object" % set_name)
            continue
        manifest_rel = str(refset.get("manifest", ""))
        if refset.get("bundle"):
            bundle_rel = str(refset["bundle"]).replace("\\", "/")
            bundle_dir = repo / bundle_rel
            set_report, decoded, set_errors = verify_p49_bundle(
                set_name, bundle_dir, bundle_rel, manifest_rel, expected_exe_sha256)
            errors.extend(set_errors)
            decoded_sets[set_name] = decoded
        else:
            set_report, set_errors = verify_p02_set(
                set_name, refset, repo, shots_dir, expected_exe_sha256)
            errors.extend(set_errors)
        set_report["originals_subdir"] = refset.get("originals_subdir")
        verified_sets[set_name] = set_report
        report["reference_sets"][set_name] = set_report

    try:
        scenario_ids = PARITY.load_scenario_ids(repo)
    except (OSError, ValueError, KeyError) as exc:
        errors.append("cannot load scenario bindings %s: %s" % (SCENARIO_BINDINGS, exc))
        scenario_ids = []
    mapping_errors, mapping_counts = cross_check_mapping(mapping, verified_sets, scenario_ids)
    errors.extend(mapping_errors)

    total_shots = sum(int(s.get("shot_count", 0)) for s in verified_sets.values())
    total_bytes = sum(int(s.get("total_png_bytes", 0)) for s in verified_sets.values())
    mapped_refs = mapping_counts.get("mapped_references", 0)
    report["totals"] = {
        "reference_sets": len(verified_sets),
        "shots": total_shots,
        "total_png_bytes": total_bytes,
        "shots_verified_against_manifest": total_shots if not errors else sum(
            len(s.get("shots", [])) for s in verified_sets.values()),
        "mapping_entries": mapping_counts.get("entries", 0),
        "mapping_entries_with_port_scenario": mapping_counts.get("with_port_scenario", 0),
        "mapping_entries_no_port_scenario": mapping_counts.get("no_port_scenario", 0),
        "mapping_references_resolved": mapped_refs,
        "mapping_unmapped_shots": max(0, total_shots - mapped_refs),
    }
    report["ok"] = not errors
    return report, decoded_sets, errors


# ---------------------------------------------------------------------------
# Materialize originals (prepare)
# ---------------------------------------------------------------------------

def materialize_p49_originals(
    decoded_sets: Dict[str, Dict[str, bytes]],
    reference_sets: Dict[str, Dict[str, Any]],
    originals_dir: Path,
    force: bool = False,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Write decoded p49 PNGs under ``originals_dir/<originals_subdir>/``."""
    errors: List[str] = []
    stats: List[Dict[str, Any]] = []
    for set_name in sorted(decoded_sets):
        refset = reference_sets.get(set_name, {})
        subdir = refset.get("originals_subdir") if isinstance(refset, dict) else None
        if not subdir:
            errors.append("%s: reference set has no originals_subdir" % set_name)
            continue
        target_dir = originals_dir / str(subdir)
        target_dir.mkdir(parents=True, exist_ok=True)
        counts = {"set": set_name, "subdir": str(subdir), "written": 0,
                  "already_present": 0, "overwritten": 0, "conflicts": 0}
        for raw_name in sorted(decoded_sets[set_name]):
            data = decoded_sets[set_name][raw_name]
            target = target_dir / raw_name
            if target.is_file():
                existing = target.read_bytes()
                if existing == data:
                    counts["already_present"] += 1
                    continue
                if not force:
                    counts["conflicts"] += 1
                    errors.append(
                        "%s/%s: existing decoded file differs from verified manifest "
                        "(pass --force to overwrite)" % (subdir, raw_name))
                    continue
                target.write_bytes(data)
                counts["overwritten"] += 1
            else:
                target.write_bytes(data)
                counts["written"] += 1
        stats.append(counts)
    return stats, errors


def prepare_originals(
    repo: Path,
    mapping_rel: str,
    originals_dir: Path,
    p02_shots_dir: Optional[Path],
    force: bool = False,
) -> Tuple[Dict[str, Any], List[str]]:
    """Verify originals, materialize p49 PNGs and validate the mapping."""
    verification, decoded_sets, errors = verify_originals(repo, mapping_rel, p02_shots_dir)
    errors = list(errors)
    shots_dir = p02_shots_dir if p02_shots_dir is not None else (repo / DEFAULT_P02_SHOTS)
    if errors:
        return verification, errors

    mapping_path = _resolve_under_repo(repo, mapping_rel, DEFAULT_MAPPING)
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    stats, mat_errors = materialize_p49_originals(
        decoded_sets, mapping.get("reference_sets", {}), originals_dir, force)
    errors.extend(mat_errors)

    mapping_validation: Dict[str, Any] = {
        "entries": 0, "with_port_scenario": 0, "no_port_scenario": 0,
        "errors": [], "warnings": [],
    }
    if not errors:
        scenario_ids = PARITY.load_scenario_ids(repo)
        val_errors, val_warnings, counts = PARITY.validate_mapping(
            mapping, repo, originals_dir, shots_dir, scenario_ids)
        mapping_validation = {
            "entries": counts.get("entries", 0),
            "with_port_scenario": counts.get("with_port_scenario", 0),
            "no_port_scenario": counts.get("no_port_scenario", 0),
            "errors": list(val_errors),
            "warnings": list(val_warnings),
        }
        for err in val_errors:
            errors.append("validate_mapping: " + err)

    report = dict(verification)
    report["materialized"] = {
        "subdirs": [s["subdir"] for s in stats],
        "files": sum(s["written"] + s["already_present"] + s["overwritten"] for s in stats),
        "decoded_png_bytes": sum(len(d) for files in decoded_sets.values() for d in files.values()),
    }
    report["mapping_validation"] = mapping_validation
    report["errors"] = errors
    report["ok"] = not errors
    return report, errors


# ---------------------------------------------------------------------------
# Demo rendering
# ---------------------------------------------------------------------------

def discover_demo_scenarios(exe: Path, repo: Path) -> List[str]:
    cmd = [str(exe), "--repo", str(repo), "--list-scenarios"]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=DEMO_TIMEOUT_SECONDS)
    if result.returncode != 0:
        raise RuntimeError("demo --list-scenarios failed (%d): %s" % (
            result.returncode, (result.stderr or result.stdout).strip()[-500:]))
    ids: List[str] = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        ids.append(line.split("\t", 1)[0].strip())
    return ids


def build_demo_command(
    exe: Path,
    repo: Path,
    pack_dir: Path,
    pages_dir: Path,
    scenario: str,
    clear_rgba: str,
    out_png: Path,
    out_json: Optional[Path] = None,
    width: int = FRAME_W,
    height: int = FRAME_H,
    backend: str = "quad",
) -> List[str]:
    cmd = [
        str(exe),
        "--scenario", scenario,
        "--repo", str(repo),
        "--pack-dir", str(pack_dir),
        "--pages-dir", str(pages_dir),
        "--width", str(width),
        "--height", str(height),
        "--backend", backend,
        "--clear", clear_rgba,
        "--out", str(out_png),
    ]
    if out_json is not None:
        cmd.extend(["--json", str(out_json)])
    return cmd


def run_demo_command(cmd: List[str], timeout: int = DEMO_TIMEOUT_SECONDS) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout)


def frame_paths(out_dir: Path, scenario: str, suffix: str) -> Tuple[Path, Optional[Path]]:
    png = out_dir / ("%s%s.png" % (scenario, suffix))
    if suffix == "":
        return png, out_dir / (scenario + ".json")
    return png, None


def render_scenario_frames(
    exe: Path,
    repo: Path,
    pack_dir: Path,
    pages_dir: Path,
    out_dir: Path,
    scenarios: Sequence[str],
    width: int = FRAME_W,
    height: int = FRAME_H,
    backend: str = "quad",
    jobs: int = DEFAULT_JOBS,
    variants: Sequence[Tuple[str, str, str, bool]] = CLEAR_VARIANTS,
    runner: Callable[[List[str]], subprocess.CompletedProcess] = run_demo_command,
) -> Tuple[List[Dict[str, Any]], int, List[str]]:
    """Render every scenario with every clear variant; return results/errors."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tasks: List[Tuple[str, str, str, str, bool, Path, Optional[Path]]] = []
    for scenario in scenarios:
        for name, suffix, clear_rgba, want_json in variants:
            png, json_path = frame_paths(out_dir, scenario, suffix)
            tasks.append((scenario, name, suffix, clear_rgba, want_json, png, json_path))

    def run_task(task: Tuple[str, str, str, str, bool, Path, Optional[Path]]) -> Dict[str, Any]:
        scenario, name, suffix, clear_rgba, want_json, png, json_path = task
        cmd = build_demo_command(
            exe, repo, pack_dir, pages_dir, scenario, clear_rgba, png,
            json_path if want_json else None, width, height, backend)
        local_errors: List[str] = []
        try:
            result = runner(cmd)
        except Exception as exc:  # subprocess timeout/OSError
            return {"scenario": scenario, "variant": name, "suffix": suffix,
                    "errors": ["%s/%s: demo invocation failed: %s" % (scenario, name, exc)],
                    "fnv1a64": None, "draw_calls": None, "text_missing_glyphs": None,
                    "sidecar_scenario": None, "sidecar_viewport": None}
        if result.returncode != 0:
            tail = ((result.stderr or "") + "\n" + (result.stdout or "")).strip()[-600:]
            local_errors.append("%s/%s: demo exit %d: %s" % (scenario, name, result.returncode, tail))
        parsed = parse_demo_stdout(result.stdout or "")
        sidecar_scenario = None
        sidecar_viewport = None
        sidecar_fnv = None
        if not png.is_file():
            if not local_errors:
                local_errors.append("%s/%s: demo did not write %s" % (scenario, name, png.name))
        if want_json:
            if json_path is None or not json_path.is_file():
                local_errors.append("%s/%s: demo did not write sidecar %s" % (
                    scenario, name, json_path.name if json_path else "<none>"))
            else:
                try:
                    sidecar = json.loads(json_path.read_text(encoding="utf-8"))
                except (OSError, ValueError) as exc:
                    local_errors.append("%s/%s: sidecar unreadable: %s" % (scenario, name, exc))
                    sidecar = {}
                sidecar_scenario = sidecar.get("scenario")
                sidecar_viewport = sidecar.get("viewport")
                sidecar_fnv = sidecar.get("fnv1a64")
                if sidecar_scenario != scenario:
                    local_errors.append("%s/%s: sidecar scenario %r != %r" % (
                        scenario, name, sidecar_scenario, scenario))
                if sidecar_viewport != [width, height]:
                    local_errors.append("%s/%s: sidecar viewport %r != [%d, %d]" % (
                        scenario, name, sidecar_viewport, width, height))
                if parsed["fnv1a64"] and sidecar_fnv and \
                        PARITY.parse_u64(sidecar_fnv) != PARITY.parse_u64(parsed["fnv1a64"]):
                    local_errors.append("%s/%s: stdout fnv %s != sidecar fnv %s" % (
                        scenario, name, parsed["fnv1a64"], sidecar_fnv))
        return {
            "scenario": scenario, "variant": name, "suffix": suffix,
            "errors": local_errors,
            "fnv1a64": parsed["fnv1a64"],
            "draw_calls": parsed["draw_calls"],
            "text_missing_glyphs": parsed["text_missing_glyphs"],
            "sidecar_scenario": sidecar_scenario,
            "sidecar_viewport": sidecar_viewport,
            "sidecar_fnv1a64": sidecar_fnv,
        }

    if jobs <= 1:
        outcomes = [run_task(t) for t in tasks]
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            outcomes = list(pool.map(run_task, tasks))

    errors: List[str] = []
    by_scenario: Dict[str, Dict[str, Any]] = {s: {"scenario": s} for s in scenarios}
    for outcome in outcomes:
        errors.extend(outcome["errors"])
        by_scenario[outcome["scenario"]][outcome["variant"] + "_fnv1a64"] = outcome["fnv1a64"]
        if outcome["variant"] == "default":
            by_scenario[outcome["scenario"]]["text_missing_glyphs"] = outcome["text_missing_glyphs"]
            by_scenario[outcome["scenario"]]["draw_calls"] = outcome["draw_calls"]
    results = [by_scenario[s] for s in scenarios]
    frames_expected = len(scenarios) * len(variants)
    return results, frames_expected, errors


def build_render_report(
    exe: Path,
    repo: Path,
    scenarios: Sequence[str],
    results: Sequence[Dict[str, Any]],
    width: int = FRAME_W,
    height: int = FRAME_H,
    backend: str = "quad",
    variants: Sequence[Tuple[str, str, str, bool]] = CLEAR_VARIANTS,
) -> Dict[str, Any]:
    bindings_path = repo / SCENARIO_BINDINGS
    return {
        "demo": {
            "filename": exe.name,
            "sha256": sha256_file(exe),
            "bytes": exe.stat().st_size,
        },
        "bindings": {
            "path": SCENARIO_BINDINGS,
            "sha256": sha256_file(bindings_path),
        },
        "viewport": [width, height],
        "backend": backend,
        "clears": {
            "default": next(v[2] for v in variants if v[0] == "default"),
            "black": next(v[2] for v in variants if v[0] == "black"),
            "white": next(v[2] for v in variants if v[0] == "white"),
        },
        "clear_variants": [
            {
                "name": name,
                "png_suffix": suffix,
                "clear_rgba": clear_rgba,
                "writes_sidecar": want_json,
            }
            for name, suffix, clear_rgba, want_json in variants
        ],
        "scenarios_total": len(scenarios),
        "frames_expected": len(scenarios) * len(variants),
        "failures": [],
        "scenarios": list(results),
    }


# ---------------------------------------------------------------------------
# Parity analyze invocation
# ---------------------------------------------------------------------------

def build_parity_command(
    repo: Path,
    originals_dir: Path,
    frames_dir: Path,
    evidence_path: Path,
    exe: Path,
    label: str,
    p02_shots: Optional[str] = None,
    mapping_rel: str = DEFAULT_MAPPING,
    pairs_dir: Optional[Path] = None,
    work_dir: Optional[Path] = None,
    skip_full_frame: bool = False,
) -> List[str]:
    evidence_rel = _rel_posix(evidence_path, repo)
    cmd = [
        sys.executable, str(repo / "tools" / "ui" / "p88_parity.py"), "analyze",
        "--repo", str(repo),
        "--mapping", mapping_rel,
        "--originals-dir", str(originals_dir),
        "--port-frames", str(frames_dir),
        "--evidence", evidence_rel if evidence_rel is not None else str(evidence_path),
        "--port-exe", str(exe),
        "--port-label", label,
    ]
    if p02_shots:
        cmd.extend(["--p02-shots", p02_shots])
    if pairs_dir is not None:
        cmd.extend(["--pairs-dir", str(pairs_dir)])
    if work_dir is not None:
        cmd.extend(["--work-dir", str(work_dir)])
    if skip_full_frame:
        cmd.append("--skip-full-frame")
    return cmd


def run_parity_analyze(cmd: List[str]) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                            errors="replace")
    if result.returncode != 0:
        raise RuntimeError("p88_parity analyze failed (%d):\nstdout:\n%s\nstderr:\n%s" % (
            result.returncode, (result.stdout or "")[-2000:], (result.stderr or "")[-2000:]))
    return result.stdout or ""


def summarize_parity(evidence: Dict[str, Any]) -> Dict[str, Any]:
    summary = evidence.get("summary", {}) if isinstance(evidence, dict) else {}
    return {
        "entries_total": summary.get("entries_total"),
        "entries_with_port_scenario": summary.get("entries_with_port_scenario"),
        "entries_no_port_scenario": summary.get("entries_no_port_scenario"),
        "entries_compared": summary.get("entries_compared"),
        "entries_missing_port_frame": summary.get("entries_missing_port_frame"),
        "ui_near_match_entries": summary.get("ui_near_match_entries", []),
        "ui_residual_count": len(summary.get("ui_residual_entries", [])),
        "full_frame_pass_entries": summary.get("full_frame_pass_entries", []),
        "full_frame_fail_count": len(summary.get("full_frame_fail_entries", [])),
        "matte_mode_counts": summary.get("matte_mode_counts", {}),
        "port_scenarios_referenced": summary.get("port_scenarios_referenced", []),
        "port_scenarios_rendered_in_dir": summary.get("port_scenarios_rendered_in_dir", []),
        "manifest_sha_mismatches": summary.get("manifest_sha_checks", {}).get("mismatched_entries", []),
        "sidecar_fnv1a64_mismatches": summary.get("sidecar_checks", {}).get("sidecar_fnv1a64_mismatches", []),
    }


def build_harness_report(
    originals_report: Dict[str, Any],
    render_report: Dict[str, Any],
    evidence: Dict[str, Any],
    evidence_bytes: bytes,
    evidence_label: str,
    mapping_rel: str,
) -> Dict[str, Any]:
    parity = summarize_parity(evidence)
    errors: List[str] = []
    if not originals_report.get("ok"):
        errors.append("originals verification failed: %d error(s)" % len(originals_report.get("errors", [])))
    if render_report.get("failures"):
        errors.append("render failures: %d" % len(render_report["failures"]))
    if parity["entries_missing_port_frame"]:
        errors.append("parity evidence has missing port frames")
    if parity["manifest_sha_mismatches"]:
        errors.append("parity evidence has manifest sha mismatches")
    if parity["sidecar_fnv1a64_mismatches"]:
        errors.append("parity evidence has sidecar fnv mismatches")
    return {
        "schema": SCHEMA_HARNESS,
        "generator": GENERATOR,
        "mapping": {
            "path": mapping_rel,
            "sha256": originals_report.get("mapping", {}).get("sha256"),
        },
        "originals": originals_report,
        "render": render_report,
        "parity": {
            "evidence": evidence_label,
            "evidence_sha256": sha256_bytes(evidence_bytes),
            "evidence_schema": evidence.get("schema"),
            "port_run": evidence.get("port_run", {}),
            **parity,
        },
        "errors": errors,
        "ok": not errors,
    }


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def run_pipeline(
    repo: Path,
    demo: Path,
    pack_dir: Path,
    pages_dir: Path,
    frames_dir: Path,
    originals_dir: Path,
    p02_shots_dir: Optional[Path] = None,
    pairs_dir: Optional[Path] = None,
    work_dir: Optional[Path] = None,
    evidence_path: Optional[Path] = None,
    report_path: Optional[Path] = None,
    port_label: Optional[str] = None,
    mapping_rel: str = DEFAULT_MAPPING,
    scenarios: Optional[Sequence[str]] = None,
    width: int = FRAME_W,
    height: int = FRAME_H,
    backend: str = "quad",
    jobs: int = DEFAULT_JOBS,
    force_originals: bool = False,
    skip_full_frame: bool = False,
    log: Callable[[str], None] = print,
) -> Tuple[Dict[str, Any], List[str]]:
    """Run prepare -> render -> parity analyze -> report."""
    errors: List[str] = []
    repo = repo.resolve()
    demo = demo.resolve()
    frames_dir = frames_dir.resolve()
    originals_dir = originals_dir.resolve()
    evidence_path = (evidence_path or (repo / DEFAULT_EVIDENCE)).resolve()
    shots_dir = p02_shots_dir.resolve() if p02_shots_dir is not None else (repo / DEFAULT_P02_SHOTS)

    if not demo.is_file():
        return {}, ["demo executable not found: %s" % demo]
    for label, path in (("--frames-dir", frames_dir), ("--originals-dir", originals_dir)):
        if PARITY._inside(path, repo):
            errors.append("%s must be outside the repository (decoded/rendered PNGs are never committed): %s" % (label, path))
    if errors:
        return {}, errors

    log("[1/3] verifying committed originals and decoding p49 bundles")
    originals_report, errors = prepare_originals(
        repo, mapping_rel, originals_dir, shots_dir, force=force_originals)
    if errors:
        return {"originals": originals_report}, errors
    log("      %d shots verified (%d PNG bytes), mapping validated (%d entries)" % (
        originals_report["totals"]["shots"], originals_report["totals"]["total_png_bytes"],
        originals_report["totals"]["mapping_entries"]))

    log("[2/3] rendering host UI frames (default + black + white clears)")
    demo_ids = discover_demo_scenarios(demo, repo)
    binding_ids = PARITY.load_scenario_ids(repo)
    if set(demo_ids) != set(binding_ids):
        errors.append("demo --list-scenarios does not match %s (missing=%s extra=%s)" % (
            SCENARIO_BINDINGS, sorted(set(binding_ids) - set(demo_ids)),
            sorted(set(demo_ids) - set(binding_ids))))
        return {"originals": originals_report}, errors
    selected = list(scenarios) if scenarios else list(binding_ids)
    unknown = [s for s in selected if s not in set(demo_ids)]
    if unknown:
        return {"originals": originals_report}, ["unknown scenarios: %s" % ", ".join(unknown)]
    results, frames_expected, render_errors = render_scenario_frames(
        demo, repo, pack_dir.resolve(), pages_dir.resolve(), frames_dir,
        selected, width=width, height=height, backend=backend, jobs=jobs)
    if render_errors:
        return {"originals": originals_report}, render_errors
    render_report = build_render_report(
        demo, repo, selected, results, width=width, height=height, backend=backend)
    log("      rendered %d frames (%d scenarios x 3 clears) -> %s" % (
        frames_expected, len(selected), frames_dir.name))

    log("[3/3] running parity analysis")
    label = port_label or ("p88-capture-harness-" + sha256_file(demo)[:12])
    cmd = build_parity_command(
        repo=repo, originals_dir=originals_dir, frames_dir=frames_dir,
        evidence_path=evidence_path, exe=demo, label=label,
        p02_shots=p02_shots_dir.as_posix() if p02_shots_dir is not None else None,
        mapping_rel=mapping_rel, pairs_dir=pairs_dir.resolve() if pairs_dir else None,
        work_dir=work_dir.resolve() if work_dir else None,
        skip_full_frame=skip_full_frame)
    try:
        run_parity_analyze(cmd)
    except RuntimeError as exc:
        return {"originals": originals_report, "render": render_report}, [str(exc)]
    if not evidence_path.is_file():
        return {"originals": originals_report, "render": render_report}, [
            "parity evidence was not written: %s" % evidence_path.name]
    evidence_bytes = evidence_path.read_bytes()
    evidence = json.loads(evidence_bytes.decode("utf-8"))
    evidence_label = _rel_posix(evidence_path, repo)
    if evidence_label is None:
        evidence_label = evidence_path.name
    report = build_harness_report(
        originals_report, render_report, evidence, evidence_bytes, evidence_label, mapping_rel)
    errors.extend(report["errors"])
    if report_path is not None:
        write_json_deterministic(report_path.resolve(), report)
        log("wrote harness report %s (%d bytes)" % (report_path, report_path.resolve().stat().st_size))
    parity = report["parity"]
    log("parity: %s compared, %s UI_NEAR_MATCH, %s UI_RESIDUAL, %s full-frame PASS, %s FAIL" % (
        parity["entries_compared"], len(parity["ui_near_match_entries"]),
        parity["ui_residual_count"], len(parity["full_frame_pass_entries"]),
        parity["full_frame_fail_count"]))
    return report, errors


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _add_repo_arg(p: argparse.ArgumentParser) -> None:
    p.add_argument("--repo", default=str(REPO_ROOT), help="repository root (default: %(default)s)")
    p.add_argument("--mapping", default=DEFAULT_MAPPING,
                   help="mapping table JSON, repo-relative (default: %(default)s)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    vp = sub.add_parser("verify", help="verify committed original screenshots + mapping in memory")
    _add_repo_arg(vp)
    vp.add_argument("--p02-shots", default=None,
                    help="p02 shots directory (default: <repo>/%s)" % DEFAULT_P02_SHOTS)
    vp.add_argument("--json-out", default=None, help="optional JSON report output path")

    pp = sub.add_parser("prepare", help="verify + decode p49 originals into the out-of-repo cache")
    _add_repo_arg(pp)
    pp.add_argument("--p02-shots", default=None,
                    help="p02 shots directory (default: <repo>/%s)" % DEFAULT_P02_SHOTS)
    pp.add_argument("--originals-dir", default=DEFAULT_ORIGINALS_DIR,
                    help="out-of-repo directory for decoded p49 originals (default: %(default)s)")
    pp.add_argument("--report", default=None, help="optional JSON report output path")
    pp.add_argument("--force", action="store_true",
                    help="overwrite decoded files whose bytes differ from the manifest")

    rp = sub.add_parser("render", help="render the host UI frame set (default/black/white clears)")
    _add_repo_arg(rp)
    rp.add_argument("--demo", required=True, help="path to dg_ui_real_flow_demo executable")
    rp.add_argument("--pack-dir", default="C:/dgps4-cache/bundle", help="dgpack bundle directory")
    rp.add_argument("--pages-dir", default="C:/dgps4-cache/analysis/fonts/atlas",
                    help="font atlas pages directory")
    rp.add_argument("--frames-dir", required=True, help="out-of-repo output directory for rendered PNGs")
    rp.add_argument("--scenarios", default="all",
                    help="'all' (default) or comma-separated p18 scenario ids")
    rp.add_argument("--jobs", type=int, default=DEFAULT_JOBS, help="parallel demo processes")
    rp.add_argument("--json-out", default=None, help="optional deterministic render report JSON")

    up = sub.add_parser("run", help="full pipeline: prepare + render + parity analyze + report")
    _add_repo_arg(up)
    up.add_argument("--demo", required=True, help="path to dg_ui_real_flow_demo executable")
    up.add_argument("--pack-dir", default="C:/dgps4-cache/bundle", help="dgpack bundle directory")
    up.add_argument("--pages-dir", default="C:/dgps4-cache/analysis/fonts/atlas",
                    help="font atlas pages directory")
    up.add_argument("--frames-dir", required=True, help="out-of-repo directory for rendered PNGs")
    up.add_argument("--originals-dir", default=DEFAULT_ORIGINALS_DIR,
                    help="out-of-repo directory for decoded p49 originals (default: %(default)s)")
    up.add_argument("--p02-shots", default=None,
                    help="p02 shots directory (default: <repo>/%s)" % DEFAULT_P02_SHOTS)
    up.add_argument("--pairs-dir", default=None, help="optional out-of-repo original+port pair copies dir")
    up.add_argument("--work-dir", default=None, help="optional out-of-repo imgdiff work dir")
    up.add_argument("--evidence", default=DEFAULT_EVIDENCE,
                    help="parity evidence JSON output (default: %(default)s)")
    up.add_argument("--report", default=DEFAULT_REPORT,
                    help="deterministic harness report JSON output (default: %(default)s)")
    up.add_argument("--port-label", default=None, help="provenance label recorded in parity evidence")
    up.add_argument("--scenarios", default="all",
                    help="'all' (default) or comma-separated p18 scenario ids")
    up.add_argument("--jobs", type=int, default=DEFAULT_JOBS, help="parallel demo processes")
    up.add_argument("--force-originals", action="store_true",
                    help="overwrite conflicting decoded originals")
    up.add_argument("--skip-full-frame", action="store_true",
                    help="skip imgdiff full-frame comparisons (debug/tests only)")
    return parser


def _parse_scenarios(text: str) -> Optional[List[str]]:
    if text.strip().lower() == "all":
        return None
    items = [s.strip() for s in text.split(",") if s.strip()]
    if not items:
        raise ValueError("--scenarios must be 'all' or a comma-separated list")
    return items


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    mapping_rel = args.mapping

    if args.command == "verify":
        shots_dir = Path(args.p02_shots).resolve() if args.p02_shots else None
        report, _decoded, errors = verify_originals(repo, mapping_rel, shots_dir)
        for err in errors:
            print("[error]", err)
        totals = report.get("totals", {})
        print("verify: %d reference sets, %d shots, %d bytes, mapping %d entries (%d mapped, %d no_port_scenario), %d errors" % (
            totals.get("reference_sets", 0), totals.get("shots", 0), totals.get("total_png_bytes", 0),
            totals.get("mapping_entries", 0), totals.get("mapping_entries_with_port_scenario", 0),
            totals.get("mapping_entries_no_port_scenario", 0), len(errors)))
        if args.json_out:
            write_json_deterministic(Path(args.json_out).resolve(), report)
            print("wrote", args.json_out)
        return 1 if errors else 0

    if args.command == "prepare":
        originals_dir = Path(args.originals_dir).resolve()
        if PARITY._inside(originals_dir, repo):
            print("[error] --originals-dir must be outside the repository: %s" % originals_dir)
            return 2
        shots_dir = Path(args.p02_shots).resolve() if args.p02_shots else None
        report, errors = prepare_originals(repo, mapping_rel, originals_dir, shots_dir, force=args.force)
        for err in errors:
            print("[error]", err)
        totals = report.get("totals", {})
        mv = report.get("mapping_validation", {})
        print("prepare: %d shots verified (%d PNG bytes); decoded into %s; validate_mapping entries=%d errors=%d warnings=%d" % (
            totals.get("shots", 0), totals.get("total_png_bytes", 0), args.originals_dir,
            mv.get("entries", 0), len(mv.get("errors", [])), len(mv.get("warnings", []))))
        if args.report:
            write_json_deterministic(Path(args.report).resolve(), report)
            print("wrote", args.report)
        return 1 if errors else 0

    if args.command == "render":
        demo = Path(args.demo).resolve()
        if not demo.is_file():
            print("[error] demo executable not found: %s" % demo)
            return 2
        frames_dir = Path(args.frames_dir).resolve()
        if PARITY._inside(frames_dir, repo):
            print("[error] --frames-dir must be outside the repository: %s" % frames_dir)
            return 2
        try:
            selected = _parse_scenarios(args.scenarios)
            demo_ids = discover_demo_scenarios(demo, repo)
        except (ValueError, RuntimeError) as exc:
            print("[error]", exc)
            return 2
        if set(demo_ids) != set(PARITY.load_scenario_ids(repo)):
            print("[error] demo --list-scenarios does not match %s" % SCENARIO_BINDINGS)
            return 2
        scenario_list = selected if selected is not None else demo_ids
        unknown = [s for s in scenario_list if s not in set(demo_ids)]
        if unknown:
            print("[error] unknown scenarios:", ", ".join(unknown))
            return 2
        results, frames_expected, errors = render_scenario_frames(
            demo, repo, Path(args.pack_dir).resolve(), Path(args.pages_dir).resolve(),
            frames_dir, scenario_list, jobs=max(1, args.jobs))
        for err in errors:
            print("[error]", err)
        print("render: %d scenarios, %d frames expected, rendered -> %s, %d errors" % (
            len(scenario_list), frames_expected, args.frames_dir, len(errors)))
        if args.json_out:
            report = build_render_report(demo, repo, scenario_list, results)
            write_json_deterministic(Path(args.json_out).resolve(), report)
            print("wrote", args.json_out)
        return 1 if errors else 0

    if args.command == "run":
        try:
            scenarios = _parse_scenarios(args.scenarios)
        except ValueError as exc:
            parser.error(str(exc))
            return 2
        evidence_path = _resolve_under_repo(repo, args.evidence, DEFAULT_EVIDENCE)
        report_path = _resolve_under_repo(repo, args.report, DEFAULT_REPORT)
        shots_dir = Path(args.p02_shots).resolve() if args.p02_shots else None
        report, errors = run_pipeline(
            repo=repo,
            demo=Path(args.demo),
            pack_dir=Path(args.pack_dir),
            pages_dir=Path(args.pages_dir),
            frames_dir=Path(args.frames_dir),
            originals_dir=Path(args.originals_dir),
            p02_shots_dir=shots_dir,
            pairs_dir=Path(args.pairs_dir) if args.pairs_dir else None,
            work_dir=Path(args.work_dir) if args.work_dir else None,
            evidence_path=evidence_path,
            report_path=report_path,
            port_label=args.port_label,
            mapping_rel=mapping_rel,
            scenarios=scenarios,
            jobs=max(1, args.jobs),
            force_originals=args.force_originals,
            skip_full_frame=args.skip_full_frame,
        )
        for err in errors:
            print("[error]", err)
        return 1 if errors else 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
