#!/usr/bin/env python3
"""p95 helper agent-34: original-golden parity (p89) blocker closure audit.

Independent, fail-closed audit of the ``parity_original`` release-gate
component on a p95 final candidate tree.  It does NOT trust the p89 report or
the refreshed evidence bundle: it re-derives the parity truth from the
candidate tree with real commands and file hashes.

What is verified
----------------
1. p14 golden-parity tooling presence in the candidate tree
   (``tools/parity/{run_parity,goldens,diff,schema,replay,runner}.py`` +
   manifest) with exact SHA-256 of every tool file.
2. Golden manifest integrity: every entry's file exists under the manifest
   directory, SHA-256 / byte size / record count match, original entries pin
   the shipping UE 5.8 exe SHA-256 and carry a non-empty ``gate_reason`` when
   ``gate=false``.  Original raw-capture provenance (``capture.source_trace`` /
   ``capture.source_manifest``) is hash-checked against the committed raw
   evidence in the tree; the p89 live original capture summary (when present)
   is hash-checked against its committed artifacts.
3. Real re-run of ``tools/parity/run_parity.py validate-manifest`` and
   ``gate --require-original`` (optionally ``--host-smoke`` with a supplied
   ``--host-binary``), capturing exit codes and the gate report.
4. Real port-vs-original comparison: discovers committed port traces
   (``source=port`` headers under ``analysis/parity`` / ``analysis/playthrough``
   / ``analysis/p20``, plus ``--port-trace`` extras), re-runs the p14 ``diff``
   engine at ``exact`` and ``runtime`` profiles for every (port trace,
   original golden) pair, and re-computes semantic equivalence (state-screen
   sequence, keyboard input-key sequence, manifest screen coverage, screenshot
   record counts) independently in this tool.  With ``--run-replays`` the
   committed p89 replay specs are executed live against ``--host-binary`` and
   the fresh output is hash-compared to the committed trace and diffed too.
5. Evidence-bundle claim check: reads ``<evidence-dir>/components.json`` (and
   ``evidence_manifest.json``), locates ``parity_original``, and decides
   whether the claimed status is supported by the recomputed truth:
     * a PASS claim with no demonstrated original-vs-port parity is flagged
       ``UNSUPPORTED_PARITY_PASS`` (fake pass) -> exit 1,
     * a BLOCKED/FAIL claim when parity is not demonstrated is truthful,
     * a BLOCKED claim after parity is demonstrated is flagged stale,
     * parity evidence files that are missing/tampered or still report
       ``original: 0`` / "0 original golden" on a tree whose manifest carries
       real originals are flagged as stale evidence.
6. p85 parity blocker closure table (the two ``parity_original`` blockers):
   B1 "0 original golden traces / 0 real original-vs-port screenshot pairs;
   only synthetic fixtures pass" and B2 "p14 parity tool not merged into
   candidate tree; original game cache not present on this host".
7. Documentation claim scan: flags possible false "original parity PASS /
   demonstrated / closed" claims in release docs/reports (advisory; strict
   contradictions = "original parity" + positive token without negation).

Exit codes: 0 = audit ran and any evidence claim is supported (a truthful
BLOCKED candidate exits 0 from this auditor while reporting
``summary.expected_parity_component_status=BLOCKED``); 1 = manifest /
provenance / evidence-integrity error or unsupported evidence claim; 2 =
usage error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "dgps4.p95.parity-closure-audit.v1"
GOLDEN_SCHEMA = "dg-parity-trace-v1"
EXE_SHA256_PIN = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
P85_PARITY_BLOCKERS = [
    "0 original golden traces / 0 real original-vs-port screenshot pairs; only "
    "synthetic fixtures pass",
    "p14 parity tool not merged into candidate tree; original game cache not "
    "present on this host",
]
P14_REQUIRED_FILES = [
    "tools/parity/run_parity.py",
    "tools/parity/goldens.py",
    "tools/parity/diff.py",
    "tools/parity/schema.py",
    "tools/parity/replay.py",
    "tools/parity/runner.py",
    "tools/parity/goldens/manifest.json",
]
P89_OPTIONAL_TOOLS = [
    "tools/parity/import_original_capture.py",
    "tools/parity_audit/p89_port_compare.py",
    "tools/parity_audit/p89_live_capture_evidence.py",
]
DOC_DEFAULT_FILES = [
    "docs/ps4/release_signoff.md",
    "docs/RELEASE_GAPS.md",
    "docs/parity.md",
    "reports/tasks/p95.md",
    "reports/tasks/p85.md",
    "reports/tasks/p89.md",
]
POSITIVE_CLAIM_RE = re.compile(
    r"\b(pass|passed|passing|demonstrated|closed|complete|satisfied|met)\b",
    re.I,
)
NEGATION_RE = re.compile(
    r"\b(not|no|never|none|zero|gap|blocked|fail|failed|failing|pending|"
    r"remaining|missing|unmet|without|synthetic\s+only|only\s+synthetic|"
    r"reference[- ]only|loaded[- ]only)\b|0\s*/\s*\d|\b0\s+original|"
    r"ORIGINAL_PARITY_GAP|NOT_DEMONSTRATED",
    re.I,
)
STRICT_PARITY_SUBJECT_RE = re.compile(
    r"original[\s\-]+(?:vs[\s.\-]+port\s+)?parity|parity_original|"
    r"parity\s+(?:vs\.?|against)\s+original|original[- ]vs[- ]port\s+parity",
    re.I,
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Parse a JSONL trace.  Returns (records, errors)."""
    records: List[Dict[str, Any]] = []
    errors: List[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        return [], [f"read error: {exc}"]
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"line {lineno}: invalid JSON: {exc}")
            continue
        if not isinstance(obj, dict):
            errors.append(f"line {lineno}: record is not an object")
            continue
        records.append(obj)
    return records, errors


def is_within(base: Path, target: Path) -> bool:
    try:
        target.resolve().relative_to(base.resolve())
        return True
    except (ValueError, OSError):
        return False


def state_screens(records: Sequence[Dict[str, Any]]) -> List[str]:
    return [
        str(r["screen"])
        for r in records
        if r.get("type") == "state" and "screen" in r
    ]


def input_keys(records: Sequence[Dict[str, Any]]) -> List[str]:
    return [
        str(r.get("key", "")).upper()
        for r in records
        if r.get("type") == "input" and r.get("device") == "keyboard"
    ]


def trace_stats(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    header = next(
        (r for r in records if r.get("type") == "header"),
        records[0] if records else {},
    )
    type_counts = Counter(str(r.get("type", "")) for r in records)
    return {
        "records": len(records),
        "header_source": header.get("source"),
        "header_schema": header.get("schema"),
        "header_exe_sha256": header.get("original_exe_sha256"),
        "header_screens": list(header.get("screens") or []),
        "type_counts": dict(sorted(type_counts.items())),
        "state_screens": state_screens(records),
        "input_keys": input_keys(records),
        "screenshot_records": sum(
            1 for r in records if r.get("type") == "screenshot"
        ),
        "event_records": sum(1 for r in records if r.get("type") == "event"),
    }


# ---------------------------------------------------------------------------
# Pure evaluation helpers (unit/selftest covered)
# ---------------------------------------------------------------------------


def evaluate_claim(
    claimed_status: Optional[str], parity_demonstrated: bool
) -> Dict[str, Any]:
    """Decide whether an evidence-bundle parity_original status is supported."""
    status = (claimed_status or "").strip().upper()
    if not status:
        return {
            "supported": False,
            "code": "NO_COMPONENT_CLAIM",
            "reason": "no parity_original component present in evidence bundle",
        }
    if status == "PASS":
        if parity_demonstrated:
            return {
                "supported": True,
                "code": "CLAIM_SUPPORTED_PARITY_DEMONSTRATED",
                "reason": "PASS claim backed by demonstrated original-vs-port parity",
            }
        return {
            "supported": False,
            "code": "UNSUPPORTED_PARITY_PASS",
            "reason": (
                "parity_original= PASS is not supported: original-vs-port "
                "parity is not demonstrated on this tree"
            ),
        }
    if status in ("BLOCKED", "FAIL", "PENDING"):
        if parity_demonstrated:
            return {
                "supported": False,
                "code": "STALE_BLOCKED_CLAIM",
                "reason": (
                    f"parity_original={status} is stale: real original-vs-port "
                    "parity evidence is present in the tree"
                ),
            }
        return {
            "supported": True,
            "code": "CLAIM_SUPPORTED_TRUTHFUL_BLOCKED",
            "reason": (
                f"parity_original={status} is truthful: original-vs-port parity "
                "is not demonstrated"
            ),
        }
    return {
        "supported": False,
        "code": "UNKNOWN_COMPONENT_STATUS",
        "reason": f"unknown parity_original component status {claimed_status!r}",
    }


def compute_parity_truth(
    *,
    originals_count: int,
    original_gated: int,
    original_reference_only_ids: Sequence[str],
    exact_diffs: Sequence[Dict[str, Any]],
    runtime_diffs: Sequence[Dict[str, Any]],
    semantic_pairs: Sequence[Dict[str, Any]],
    missing_port_screens: Sequence[str],
    original_screenshots: int,
    port_screenshots: int,
    frame_pairs: int,
    frame_pairs_passed: int = 0,
) -> Dict[str, Any]:
    """Derive parity_demonstrated + blockers purely from measured results."""
    exact_total = len(exact_diffs)
    exact_passed = sum(1 for d in exact_diffs if d.get("pass") is True)
    runtime_total = len(runtime_diffs)
    runtime_passed = sum(1 for d in runtime_diffs if d.get("pass") is True)
    semantic_total = len(semantic_pairs)
    semantic_matches = sum(
        1 for s in semantic_pairs if s.get("semantic_match") is True
    )
    trace_parity = bool(
        originals_count > 0
        and original_gated == originals_count
        and exact_total > 0
        and exact_passed == exact_total
        and semantic_total > 0
        and semantic_matches == semantic_total
        and not missing_port_screens
    )
    screenshot_parity = bool(
        frame_pairs > 0
        and frame_pairs >= originals_count
        and frame_pairs_passed == frame_pairs
    )
    demonstrated = trace_parity and screenshot_parity
    blockers: List[str] = []
    if originals_count <= 0:
        blockers.append("0 original golden traces loaded in the candidate manifest")
    elif original_gated < originals_count:
        blockers.append(
            f"{originals_count - original_gated}/{originals_count} original "
            "goldens are reference-only (gate=false, loaded-only): "
            + ", ".join(original_reference_only_ids)
        )
    if exact_total == 0:
        blockers.append(
            "no port-vs-original trace diffs available (no committed port trace)"
        )
    elif exact_passed < exact_total:
        blockers.append(
            f"exact-profile port-vs-original diffs {exact_passed}/{exact_total} "
            f"pass ({exact_total - exact_passed} fail); runtime-profile "
            f"{runtime_passed}/{runtime_total} pass"
        )
    if semantic_total == 0:
        blockers.append("no semantic port-vs-original comparisons available")
    elif semantic_matches < semantic_total:
        blockers.append(
            f"semantic comparisons {semantic_matches}/{semantic_total} match"
        )
    if missing_port_screens:
        blockers.append(
            "port screens missing vs originals: "
            + ", ".join(sorted(missing_port_screens))
        )
    if original_screenshots > 0 and port_screenshots == 0:
        blockers.append(
            f"0 port trace screenshot records vs {original_screenshots} original "
            f"screenshot records; {frame_pairs} real original-vs-port frame pairs "
            f"({frame_pairs_passed}/{frame_pairs} full-frame PASS)"
        )
    elif frame_pairs < originals_count:
        blockers.append(
            f"only {frame_pairs} real original-vs-port frame pairs "
            f"({frame_pairs_passed} PASS) for {originals_count} original goldens"
        )
    if (
        frame_pairs > 0
        and frame_pairs_passed < frame_pairs
        and (original_screenshots == 0 or port_screenshots > 0)
    ):
        blockers.append(
            f"real original-vs-port frame pairs: {frame_pairs_passed}/{frame_pairs} "
            "full-frame PASS"
        )
    return {
        "trace_parity_demonstrated": trace_parity,
        "screenshot_parity_demonstrated": screenshot_parity,
        "parity_demonstrated": demonstrated,
        "exact_diffs_total": exact_total,
        "exact_diffs_passed": exact_passed,
        "runtime_diffs_total": runtime_total,
        "runtime_diffs_passed": runtime_passed,
        "semantic_total": semantic_total,
        "semantic_matches": semantic_matches,
        "frame_pairs": frame_pairs,
        "frame_pairs_passed": frame_pairs_passed,
        "blockers": blockers,
        "expected_component_status": "PASS" if demonstrated else "BLOCKED",
    }


def parity_blocker_closure(
    *,
    originals_count: int,
    provenance_ok: bool,
    p14_present: bool,
    frame_pairs: int,
    frame_pairs_passed: int = 0,
) -> Dict[str, Any]:
    """Evaluate the two p85 parity_original blockers."""
    frames_all_pass = bool(
        frame_pairs > 0 and frame_pairs_passed == frame_pairs
    )
    b1_closed = bool(originals_count > 0 and provenance_ok and frames_all_pass)
    if b1_closed:
        b1_status = "CLOSED"
    elif originals_count > 0 and provenance_ok:
        b1_status = "PARTIAL"
    else:
        b1_status = "REMAINING"
    b2_closed = bool(p14_present and originals_count > 0 and provenance_ok)
    if b2_closed:
        b2_status = "CLOSED"
    elif p14_present or originals_count > 0:
        b2_status = "PARTIAL"
    else:
        b2_status = "REMAINING"
    return {
        "B01_original_goldens_and_frame_pairs": {
            "blocker": P85_PARITY_BLOCKERS[0],
            "status": b1_status,
            "closed": b1_closed,
            "evidence": {
                "originals_count": originals_count,
                "provenance_ok": provenance_ok,
                "real_original_vs_port_frame_pairs": frame_pairs,
                "real_original_vs_port_frame_pairs_full_frame_pass": (
                    frame_pairs_passed
                ),
            },
        },
        "B02_p14_tooling_in_tree_and_original_cache": {
            "blocker": P85_PARITY_BLOCKERS[1],
            "status": b2_status,
            "closed": b2_closed,
            "evidence": {
                "p14_tooling_present": p14_present,
                "originals_in_tree_with_provenance": bool(
                    originals_count > 0 and provenance_ok
                ),
                "note": (
                    "in-tree hash-pinned original goldens/raw captures replace "
                    "the need for a host-local original cache during gate runs"
                ),
            },
        },
        "closed_count": int(b1_closed) + int(b2_closed),
        "total": 2,
    }


def scan_doc_claims(
    docs: Dict[str, str]
) -> Dict[str, Any]:
    """Scan doc texts for possible false original-parity PASS claims."""
    advisory: List[Dict[str, Any]] = []
    strict: List[Dict[str, Any]] = []
    for rel, text in sorted(docs.items()):
        for lineno, line in enumerate(text.splitlines(), start=1):
            low = line.lower()
            if "parity" not in low:
                continue
            if not POSITIVE_CLAIM_RE.search(line):
                continue
            if NEGATION_RE.search(line):
                continue
            item = {"file": rel, "line": lineno, "text": line.strip()[:300]}
            advisory.append(item)
            if STRICT_PARITY_SUBJECT_RE.search(line):
                strict.append(item)
    return {
        "files_scanned": sorted(docs),
        "possible_parity_pass_claims": advisory,
        "strict_original_parity_pass_claims": strict,
    }


# ---------------------------------------------------------------------------
# Tree verification
# ---------------------------------------------------------------------------


def verify_tooling(root: Path) -> Dict[str, Any]:
    files: Dict[str, Any] = {}
    missing: List[str] = []
    for rel in P14_REQUIRED_FILES:
        path = root / rel
        if path.is_file():
            files[rel] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}
        else:
            missing.append(rel)
            files[rel] = None
    optional: Dict[str, Any] = {}
    for rel in P89_OPTIONAL_TOOLS:
        path = root / rel
        optional[rel] = (
            {"sha256": sha256_file(path), "bytes": path.stat().st_size}
            if path.is_file()
            else None
        )
    return {
        "required": files,
        "optional": optional,
        "missing_required": missing,
        "p14_present": not missing,
    }


def verify_manifest(
    root: Path, manifest_rel: str = "tools/parity/goldens/manifest.json"
) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "manifest_path": manifest_rel,
        "exists": False,
        "sha256": None,
        "bytes": None,
        "entries_total": 0,
        "original_entries": [],
        "synthetic_entries": [],
        "gate_entries": 0,
        "original_gated": 0,
        "original_reference_only": [],
        "errors": [],
        "ok": False,
    }
    path = root / manifest_rel
    if not path.is_file():
        out["errors"].append(f"manifest missing: {manifest_rel}")
        return out
    out["exists"] = True
    out["sha256"] = sha256_file(path)
    out["bytes"] = path.stat().st_size
    try:
        manifest = load_json(path)
    except Exception as exc:  # noqa: BLE001
        out["errors"].append(f"manifest invalid JSON: {exc}")
        return out
    if not isinstance(manifest, dict):
        out["errors"].append("manifest root is not an object")
        return out
    if manifest.get("schema") != "dg-parity-golden-index":
        out["errors"].append(
            f"unexpected manifest schema {manifest.get('schema')!r}"
        )
    entries = manifest.get("entries")
    if not isinstance(entries, list):
        out["errors"].append("manifest entries missing or not a list")
        return out
    out["entries_total"] = len(entries)
    base = path.parent
    seen_ids: set = set()
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            out["errors"].append(f"entries[{idx}] is not an object")
            continue
        eid = str(entry.get("id", f"entries[{idx}]"))
        prefix = f"entry {eid}"
        if eid in seen_ids:
            out["errors"].append(f"{prefix}: duplicate id")
        seen_ids.add(eid)
        for key in (
            "id",
            "scenario",
            "path",
            "source",
            "provenance",
            "screens",
            "sha256",
            "bytes",
            "records",
            "tolerance_profile",
            "gate",
        ):
            if key not in entry:
                out["errors"].append(f"{prefix}: missing required field {key}")
        source = entry.get("source")
        gate = entry.get("gate") is True
        if gate:
            out["gate_entries"] += 1
        info: Dict[str, Any] = {
            "id": eid,
            "source": source,
            "gate": gate,
            "gate_reason": entry.get("gate_reason"),
            "replay": entry.get("replay"),
            "path": entry.get("path"),
            "expected_sha256": entry.get("sha256"),
            "expected_bytes": entry.get("bytes"),
            "expected_records": entry.get("records"),
            "expected_screens": entry.get("screens"),
            "observed": None,
            "errors": [],
        }
        rel = entry.get("path")
        if not isinstance(rel, str):
            info["errors"].append("invalid path field")
            target = None
        else:
            target = (base / rel).resolve()
            if not is_within(base, target):
                info["errors"].append("path escapes manifest directory")
                target = None
        if target is not None:
            if not target.is_file():
                info["errors"].append(f"golden file missing: {rel}")
            else:
                raw_sha = sha256_file(target)
                size = target.stat().st_size
                records, perrors = load_jsonl(target)
                stats = trace_stats(records)
                info["observed"] = {
                    "sha256": raw_sha,
                    "bytes": size,
                    "records": len(records),
                    "parse_errors": perrors[:5],
                    "header_source": stats["header_source"],
                    "header_schema": stats["header_schema"],
                    "header_exe_sha256": stats["header_exe_sha256"],
                    "header_screens": stats["header_screens"],
                    "type_counts": stats["type_counts"],
                    "state_screens": stats["state_screens"],
                    "input_keys": stats["input_keys"],
                    "screenshot_records": stats["screenshot_records"],
                }
                if raw_sha != entry.get("sha256"):
                    info["errors"].append("sha256 mismatch")
                if size != entry.get("bytes"):
                    info["errors"].append("bytes mismatch")
                if len(records) != entry.get("records"):
                    info["errors"].append("records mismatch")
                if perrors:
                    info["errors"].append("trace parse errors")
        if source == "original":
            if not gate and not str(entry.get("gate_reason") or "").strip():
                info["errors"].append(
                    "gate=false original entry missing gate_reason"
                )
            capture = entry.get("capture")
            prov: Dict[str, Any] = {"capture": capture}
            if not isinstance(capture, dict):
                info["errors"].append("original entry missing capture metadata")
                prov["ok"] = False
            else:
                exe_sha = capture.get("exe_sha256")
                prov["exe_sha256"] = exe_sha
                if exe_sha != EXE_SHA256_PIN:
                    info["errors"].append(
                        "capture exe_sha256 does not equal pinned shipping exe"
                    )
                header_exe = (
                    info["observed"]["header_exe_sha256"]
                    if info["observed"]
                    else None
                )
                if header_exe != EXE_SHA256_PIN:
                    info["errors"].append(
                        "golden header original_exe_sha256 does not equal pin"
                    )
                if info["observed"] and info["observed"]["header_source"] != "original":
                    info["errors"].append("golden header source is not original")
                if info["observed"] and info["observed"]["header_schema"] != GOLDEN_SCHEMA:
                    info["errors"].append(
                        f"golden header schema is not {GOLDEN_SCHEMA}"
                    )
                src_trace = capture.get("source_trace")
                src_manifest = capture.get("source_manifest")
                prov["source_trace"] = src_trace
                prov["source_manifest"] = src_manifest
                trace_ok = False
                manifest_ok = False
                if isinstance(src_trace, str) and src_trace:
                    trace_file = (root / src_trace).resolve()
                    if is_within(root, trace_file) and trace_file.is_file():
                        actual_sha = sha256_file(trace_file)
                        prov["source_trace_sha256"] = actual_sha
                        trace_ok = actual_sha == capture.get("trace_sha256")
                        if not trace_ok:
                            info["errors"].append(
                                "raw capture source_trace sha256 mismatch"
                            )
                    else:
                        info["errors"].append(
                            f"raw capture source_trace missing: {src_trace}"
                        )
                else:
                    info["errors"].append("capture.source_trace missing")
                if isinstance(src_manifest, str) and src_manifest:
                    manifest_file = (root / src_manifest).resolve()
                    manifest_ok = is_within(root, manifest_file) and manifest_file.is_file()
                    if not manifest_ok:
                        info["errors"].append(
                            f"raw capture source_manifest missing: {src_manifest}"
                        )
                    else:
                        prov["source_manifest_sha256"] = sha256_file(manifest_file)
                else:
                    info["errors"].append("capture.source_manifest missing")
                prov["ok"] = bool(
                    trace_ok
                    and manifest_ok
                    and exe_sha == EXE_SHA256_PIN
                    and header_exe == EXE_SHA256_PIN
                )
            info["provenance"] = prov
            if gate:
                out["original_gated"] += 1
            else:
                out["original_reference_only"].append(eid)
            out["original_entries"].append(info)
        elif source == "synthetic":
            out["synthetic_entries"].append(info)
        else:
            info["errors"].append(f"unknown source {source!r}")
        out["errors"].extend(f"{prefix}: {e}" for e in info["errors"])
    out["ok"] = not out["errors"]
    return out


def verify_live_capture_summary(root: Path) -> Dict[str, Any]:
    rel = "analysis/parity/p89_live_original_capture_a34.json"
    path = root / rel
    out: Dict[str, Any] = {
        "path": rel,
        "present": path.is_file(),
        "ok": False,
        "errors": [],
    }
    if not path.is_file():
        return out
    try:
        data = load_json(path)
    except Exception as exc:  # noqa: BLE001
        out["errors"].append(f"invalid JSON: {exc}")
        return out
    out["sha256"] = sha256_file(path)
    out["checks_passed"] = data.get("checks_passed")
    out["checks_total"] = data.get("checks_total")
    out["ok_flag"] = data.get("ok")
    exe = data.get("exe") or {}
    out["exe_sha256"] = exe.get("sha256_pinned")
    if data.get("ok") is not True:
        out["errors"].append("live capture summary ok != true")
    if exe.get("sha256_pinned") != EXE_SHA256_PIN:
        out["errors"].append("live capture exe sha != pinned shipping exe")
    artifacts = data.get("artifacts")
    verified = 0
    if not isinstance(artifacts, dict) or not artifacts:
        out["errors"].append("artifacts missing")
    else:
        for name, meta in sorted(artifacts.items()):
            if not isinstance(meta, dict):
                out["errors"].append(f"artifact {name}: bad metadata")
                continue
            arel = meta.get("path")
            if not isinstance(arel, str):
                out["errors"].append(f"artifact {name}: missing path")
                continue
            apath = root / arel
            if not apath.is_file():
                out["errors"].append(f"artifact {name}: file missing ({arel})")
                continue
            raw_sha = sha256_file(apath)
            size = apath.stat().st_size
            lf_sha = sha256_bytes(
                apath.read_bytes().replace(b"\r\n", b"\n")
            )
            expected = meta.get("sha256")
            if raw_sha != expected and lf_sha != expected:
                out["errors"].append(f"artifact {name}: sha256 mismatch")
                continue
            if size != meta.get("bytes") and meta.get("raw_bytes") != size:
                out["errors"].append(f"artifact {name}: bytes mismatch")
                continue
            verified += 1
    out["artifacts_verified"] = verified
    out["artifacts_total"] = len(artifacts) if isinstance(artifacts, dict) else 0
    out["ok"] = not out["errors"]
    return out


def discover_port_traces(
    root: Path, extra: Sequence[str] = ()
) -> List[str]:
    found: List[Path] = []
    for rel in extra:
        p = (root / rel).resolve()
        if p.is_file() and is_within(root, p):
            found.append(p)
    for base_rel in ("analysis/parity", "analysis/playthrough", "analysis/p20"):
        base = root / base_rel
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.jsonl")):
            try:
                first = p.read_text(encoding="utf-8").splitlines()[0]
                rec = json.loads(first)
            except Exception:  # noqa: BLE001
                continue
            if not isinstance(rec, dict):
                continue
            header_like = (
                rec.get("type") == "header"
                and rec.get("schema") == GOLDEN_SCHEMA
                and str(rec.get("source", "")).lower()
                not in ("original", "synthetic")
            )
            if (
                header_like
                or rec.get("source") == "port"
                or rec.get("capture_tool") == "dg_runtime"
            ):
                found.append(p.resolve())
    rels: List[str] = []
    seen = set()
    for p in found:
        try:
            rel = p.relative_to(root.resolve()).as_posix()
        except ValueError:
            rel = p.as_posix()
        if rel not in seen:
            seen.add(rel)
            rels.append(rel)
    return sorted(rels)


def run_cmd(cmd: Sequence[str], cwd: Path, timeout: int) -> Dict[str, Any]:
    try:
        proc = subprocess.run(
            list(cmd),
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return {
            "command": " ".join(str(c) for c in cmd),
            "returncode": proc.returncode,
            "stdout": proc.stdout[-6000:],
            "stderr": proc.stderr[-4000:],
        }
    except subprocess.TimeoutExpired:
        return {
            "command": " ".join(str(c) for c in cmd),
            "returncode": None,
            "stdout": "",
            "stderr": f"timeout after {timeout}s",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "command": " ".join(str(c) for c in cmd),
            "returncode": None,
            "stdout": "",
            "stderr": f"error: {exc}",
        }


def run_gate_checks(
    root: Path,
    manifest_rel: str,
    host_binary: Optional[Path],
    timeout: int,
) -> Dict[str, Any]:
    run_parity = root / "tools/parity/run_parity.py"
    out: Dict[str, Any] = {
        "available": run_parity.is_file(),
        "validate_manifest": None,
        "gate": None,
    }
    if not out["available"]:
        out["error"] = "tools/parity/run_parity.py missing"
        return out
    with tempfile.TemporaryDirectory(prefix="p95-parity-gate-") as tmp:
        tmpdir = Path(tmp)
        val_out = tmpdir / "validate_manifest.json"
        val = run_cmd(
            [
                sys.executable,
                str(run_parity),
                "validate-manifest",
                "--manifest",
                manifest_rel,
                "--json",
                "--out",
                str(val_out),
            ],
            root,
            timeout,
        )
        val["report"] = (
            load_json(val_out)
            if val_out.is_file()
            else None
        )
        out["validate_manifest"] = val

        gate_out = tmpdir / "gate_report.json"
        cmd = [
            sys.executable,
            str(run_parity),
            "gate",
            "--manifest",
            manifest_rel,
            "--require-original",
            "--report",
            str(gate_out),
        ]
        if host_binary is not None:
            cmd += ["--host-smoke", "--host-binary", str(host_binary)]
        gate = run_cmd(cmd, root, timeout)
        gate["host_smoke_requested"] = host_binary is not None
        gate["report"] = load_json(gate_out) if gate_out.is_file() else None
        out["gate"] = gate
    return out


def compare_port_traces(
    root: Path,
    manifest_rel: str,
    manifest_info: Dict[str, Any],
    port_traces: Sequence[str],
    fresh_traces: Sequence[Dict[str, Any]],
    timeout: int,
) -> Dict[str, Any]:
    run_parity = root / "tools/parity/run_parity.py"
    out: Dict[str, Any] = {
        "diffs_run": run_parity.is_file(),
        "exact": [],
        "runtime": [],
        "semantic_pairs": [],
        "port_trace_stats": [],
        "errors": [],
        "originals_screens_union": [],
        "port_screens_union": [],
        "missing_port_screens": [],
        "original_screenshot_records": 0,
        "port_screenshot_records": 0,
        "original_records": {},
    }
    manifest_path = root / manifest_rel
    if not manifest_path.is_file():
        out["errors"].append(f"manifest missing: {manifest_rel}")
        return out
    manifest = load_json(manifest_path)
    manifest_base = manifest_path.parent
    originals = [
        e
        for e in manifest.get("entries", [])
        if isinstance(e, dict) and e.get("source") == "original"
    ]
    original_records: Dict[str, List[Dict[str, Any]]] = {}
    original_stats: Dict[str, Dict[str, Any]] = {}
    for e in originals:
        gpath = (manifest_base / e["path"]).resolve()
        recs, _ = load_jsonl(gpath)
        original_records[e["id"]] = recs
        original_stats[e["id"]] = trace_stats(recs)

    trace_entries: List[Dict[str, Any]] = []
    for rel in port_traces:
        recs, perrors = load_jsonl(root / rel)
        if perrors:
            out["errors"].append(f"{rel}: {'; '.join(perrors[:3])}")
        trace_entries.append(
            {"label": rel, "path": root / rel, "rel": rel, "kind": "committed",
             "records": recs}
        )
    for item in fresh_traces:
        trace_entries.append(item)

    for entry in trace_entries:
        stats = trace_stats(entry["records"])
        out["port_trace_stats"].append(
            {
                "label": entry["label"],
                "kind": entry["kind"],
                "sha256": sha256_file(entry["path"]),
                "bytes": entry["path"].stat().st_size,
                **stats,
            }
        )

    with tempfile.TemporaryDirectory(prefix="p95-parity-diff-") as tmp:
        tmpdir = Path(tmp)
        for entry in trace_entries:
            actual_path = entry["path"]
            try:
                actual_arg = actual_path.resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                actual_arg = str(actual_path.resolve())
            for e in originals:
                golden_arg = (
                    Path(manifest_rel).parent / e["path"]
                ).as_posix()
                for profile, sink in (
                    ("exact", out["exact"]),
                    ("runtime", out["runtime"]),
                ):
                    item = {
                        "port_trace": entry["label"],
                        "kind": entry["kind"],
                        "golden_id": e["id"],
                        "profile": profile,
                        "pass": False,
                        "returncode": None,
                        "counts": None,
                        "mismatch_kinds": {},
                        "error": None,
                    }
                    if not run_parity.is_file():
                        item["error"] = "run_parity.py missing"
                        sink.append(item)
                        continue
                    json_out = (
                        tmpdir
                        / f"{len(sink)}_{profile}_{entry['kind']}.json"
                    )
                    res = run_cmd(
                        [
                            sys.executable,
                            str(run_parity),
                            "diff",
                            "--golden",
                            golden_arg,
                            "--actual",
                            actual_arg,
                            "--profile",
                            profile,
                            "--json-out",
                            str(json_out),
                        ],
                        root,
                        timeout,
                    )
                    item["returncode"] = res["returncode"]
                    if res["returncode"] not in (0, 1) or not json_out.is_file():
                        item["error"] = (
                            f"diff rc={res['returncode']}: "
                            f"{(res['stderr'] or res['stdout'])[-300:]}"
                        )
                        sink.append(item)
                        continue
                    report = load_json(json_out)
                    item["pass"] = report.get("pass") is True
                    item["counts"] = report.get("counts")
                    kinds = Counter(
                        str(m.get("kind"))
                        for m in report.get("mismatches", [])
                        if isinstance(m, dict)
                    )
                    item["mismatch_kinds"] = dict(sorted(kinds.items()))
                    item["max_float_delta"] = report.get("max_float_delta")
                    sink.append(item)

    port_summary = {
        "screens_union": sorted(
            {s for st in out["port_trace_stats"] for s in st["state_screens"]}
        ),
        "screenshot_records": sum(
            st["screenshot_records"] for st in out["port_trace_stats"]
        ),
    }
    original_screens_union = sorted(
        {
            s
            for e in originals
            for s in (e.get("screens") or [])
        }
    )
    for entry in trace_entries:
        port_stats = trace_stats(entry["records"])
        for e in originals:
            orig_stats = original_stats[e["id"]]
            manifest_screens = set(e.get("screens") or [])
            observed_screens = set(port_stats["state_screens"]) | set(
                port_stats["header_screens"]
            )
            pair = {
                "port_trace": entry["label"],
                "kind": entry["kind"],
                "golden_id": e["id"],
                "original_state_screens": orig_stats["state_screens"],
                "port_state_screens": port_stats["state_screens"],
                "state_screen_sequence_equal": (
                    orig_stats["state_screens"] == port_stats["state_screens"]
                ),
                "original_input_keys": orig_stats["input_keys"],
                "port_input_keys": port_stats["input_keys"],
                "input_key_sequence_equal": (
                    orig_stats["input_keys"] == port_stats["input_keys"]
                ),
                "original_manifest_screens": sorted(manifest_screens),
                "port_observed_screens": sorted(observed_screens),
                "screens_covered": manifest_screens.issubset(observed_screens),
                "missing_original_screens": sorted(
                    manifest_screens - observed_screens
                ),
                "original_screenshot_records": orig_stats["screenshot_records"],
                "port_screenshot_records": port_stats["screenshot_records"],
                "screenshot_count_equal": (
                    orig_stats["screenshot_records"]
                    == port_stats["screenshot_records"]
                ),
            }
            pair["semantic_match"] = bool(
                pair["state_screen_sequence_equal"]
                and pair["input_key_sequence_equal"]
                and pair["screens_covered"]
                and pair["screenshot_count_equal"]
            )
            out["semantic_pairs"].append(pair)
    out["originals_screens_union"] = original_screens_union
    out["port_screens_union"] = port_summary["screens_union"]
    out["missing_port_screens"] = sorted(
        set(original_screens_union) - set(port_summary["screens_union"])
    )
    out["original_screenshot_records"] = sum(
        original_stats[e["id"]]["screenshot_records"] for e in originals
    )
    out["port_screenshot_records"] = port_summary["screenshot_records"]
    out["original_records"] = {
        e["id"]: original_stats[e["id"]] for e in originals
    }
    return out


def rerun_p89_replays(
    root: Path, host_binary: Path, timeout: int
) -> List[Dict[str, Any]]:
    """Execute committed p89 replay specs fresh; return trace entries."""
    run_parity = root / "tools/parity/run_parity.py"
    replays_dir = root / "analysis/parity/p89_port_replays"
    traces_dir = root / "analysis/parity/p89_port_traces"
    results: List[Dict[str, Any]] = []
    if not (run_parity.is_file() and replays_dir.is_dir()):
        return results
    tmpdir = Path(tempfile.mkdtemp(prefix="p95-parity-rerun-"))
    for spec in sorted(replays_dir.glob("*.replay.json")):
        name = spec.name[: -len(".replay.json")]
        committed = traces_dir / f"{name}.jsonl"
        out_path = tmpdir / f"{name}.jsonl"
        spec_rel = spec.resolve().relative_to(root.resolve()).as_posix()
        res = run_cmd(
            [
                sys.executable,
                str(run_parity),
                "replay",
                "--replay",
                spec_rel,
                "--out",
                str(out_path),
                "--host-binary",
                str(host_binary),
                "--force",
            ],
            root,
            timeout,
        )
        info: Dict[str, Any] = {
            "spec": spec_rel,
            "spec_sha256": sha256_file(spec),
            "returncode": res["returncode"],
            "error": None,
            "output": None,
            "committed_trace": None,
            "deterministic_against_committed": None,
        }
        if res["returncode"] != 0 or not out_path.is_file():
            info["error"] = (res["stderr"] or res["stdout"])[-500:]
            results.append({"info": info, "entry": None})
            continue
        fresh_sha = sha256_file(out_path)
        info["output"] = {
            "sha256": fresh_sha,
            "bytes": out_path.stat().st_size,
        }
        if committed.is_file():
            csha = sha256_file(committed)
            info["committed_trace"] = {
                "path": committed.resolve().relative_to(root.resolve()).as_posix(),
                "sha256": csha,
            }
            info["deterministic_against_committed"] = csha == fresh_sha
        records, perrors = load_jsonl(out_path)
        if perrors:
            info["error"] = "; ".join(perrors[:3])
        results.append(
            {
                "info": info,
                "entry": {
                    "label": f"fresh:{spec_rel}",
                    "path": out_path,
                    "rel": out_path.as_posix(),
                    "kind": "fresh",
                    "records": records,
                },
            }
        )
    return results


def inspect_evidence_bundle(
    root: Path,
    evidence_rel: str,
    manifest_info: Dict[str, Any],
    parity_truth: Dict[str, Any],
) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "evidence_dir": evidence_rel,
        "available": False,
        "component": None,
        "claim": evaluate_claim(None, parity_truth["parity_demonstrated"]),
        "stale_evidence": [],
        "evidence_errors": [],
    }
    ev_dir = root / evidence_rel
    comp_path = ev_dir / "components.json"
    if not comp_path.is_file():
        out["claim"]["reason"] = f"components.json missing under {evidence_rel}"
        return out
    out["available"] = True
    try:
        comp_doc = load_json(comp_path)
    except Exception as exc:  # noqa: BLE001
        out["evidence_errors"].append(f"components.json invalid: {exc}")
        return out
    out["components_sha256"] = sha256_file(comp_path)
    manifest_path = ev_dir / "evidence_manifest.json"
    ev_manifest: Dict[str, Any] = {}
    if manifest_path.is_file():
        try:
            ev_manifest = load_json(manifest_path)
            out["evidence_manifest_sha256"] = sha256_file(manifest_path)
        except Exception as exc:  # noqa: BLE001
            out["evidence_errors"].append(
                f"evidence_manifest.json invalid: {exc}"
            )
    files = {}
    for item in ev_manifest.get("files", []) if isinstance(ev_manifest, dict) else []:
        if isinstance(item, dict) and isinstance(item.get("path"), str):
            files[item["path"]] = item
    comp = next(
        (
            c
            for c in comp_doc.get("components", [])
            if isinstance(c, dict) and c.get("id") == "parity_original"
        ),
        None,
    )
    if comp is None:
        out["evidence_errors"].append(
            "parity_original component missing from components.json"
        )
        return out
    ev_items = comp.get("evidence")
    if not isinstance(ev_items, list):
        ev_items = comp.get("evidence_paths")
    if not isinstance(ev_items, list):
        ev_items = []
    evidence_files: List[Dict[str, Any]] = []
    for ev in ev_items:
        if isinstance(ev, str):
            rel = ev
            expected_sha = (files.get(rel) or {}).get("sha256")
        elif isinstance(ev, dict):
            rel = ev.get("path")
            expected_sha = ev.get("sha256") or (files.get(rel) or {}).get("sha256")
        else:
            continue
        if not isinstance(rel, str):
            continue
        fpath = ev_dir / rel
        info: Dict[str, Any] = {
            "path": rel,
            "exists": fpath.is_file(),
            "expected_sha256": expected_sha,
        }
        if fpath.is_file():
            actual = sha256_file(fpath)
            info["sha256"] = actual
            if expected_sha and actual != expected_sha:
                out["evidence_errors"].append(
                    f"parity evidence {rel}: sha256 mismatch vs manifest"
                )
            try:
                ev_json = load_json(fpath)
            except Exception:  # noqa: BLE001
                ev_json = None
            if isinstance(ev_json, dict):
                p14 = ev_json.get("p14_golden_trace_parity")
                if isinstance(p14, dict):
                    gm = p14.get("golden_manifest") or {}
                    sources = gm.get("sources") or {}
                    info["evidence_manifest_sources"] = sources
                    info["evidence_manifest_sha256_recorded"] = gm.get("sha256")
                    orig_count = sources.get("original")
                    if (
                        isinstance(orig_count, int)
                        and orig_count == 0
                        and manifest_info["original_entries"]
                    ):
                        out["stale_evidence"].append(
                            f"{rel}: records original golden count 0 while "
                            f"candidate manifest has {len(manifest_info['original_entries'])}"
                        )
                text = json.dumps(ev_json, ensure_ascii=True)
                if (
                    manifest_info["original_entries"]
                    and (
                        "original:0" in text.replace(" ", "")
                        or "0 original golden" in text.lower()
                    )
                ):
                    out["stale_evidence"].append(
                        f"{rel}: evidence text still says 0 original goldens"
                    )
        else:
            out["evidence_errors"].append(
                f"parity evidence file missing: {rel}"
            )
        evidence_files.append(info)
    out["component"] = {
        "status": comp.get("status"),
        "summary": comp.get("summary"),
        "blockers": comp.get("blockers"),
        "evidence_files": evidence_files,
    }
    summary_text = str(comp.get("summary") or "")
    if manifest_info["original_entries"] and (
        "original:0" in summary_text.replace(" ", "")
        or "0 original golden" in summary_text.lower()
        or "original goldens processed = 0" in summary_text.lower()
    ):
        out["stale_evidence"].append(
            "components.json parity_original summary still reports 0 original goldens"
        )
    out["claim"] = evaluate_claim(
        comp.get("status"), parity_truth["parity_demonstrated"]
    )
    out["claim"]["claimed_status"] = comp.get("status")
    return out


def scan_docs(root: Path) -> Dict[str, Any]:
    docs: Dict[str, str] = {}
    for rel in DOC_DEFAULT_FILES:
        p = root / rel
        if p.is_file():
            try:
                docs[rel] = p.read_text(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                continue
    result = scan_doc_claims(docs)
    result["present_files"] = sorted(docs)
    result["missing_files"] = [r for r in DOC_DEFAULT_FILES if r not in docs]
    return result


def parse_p88_parity_evidence(data: Any) -> Optional[Dict[str, Any]]:
    """Parse a p88_parity.json style document.

    Returns compared entries / full-frame PASS counts; None if not recognised.
    """
    if not isinstance(data, dict):
        return None
    entries = data.get("entries")
    if not isinstance(entries, list):
        return None
    compared = 0
    passed = 0
    verdicts: Counter = Counter()
    for item in entries:
        if not isinstance(item, dict):
            continue
        full = item.get("full_frame")
        if not isinstance(full, dict):
            continue
        verdict = str(full.get("verdict") or "").upper()
        if not verdict:
            continue
        compared += 1
        verdicts[verdict] += 1
        if verdict == "PASS":
            passed += 1
    if compared == 0:
        return None
    return {
        "entries_total": len(entries),
        "compared": compared,
        "full_frame_pass": passed,
        "verdict_counts": dict(sorted(verdicts.items())),
    }


def find_original_frame_pair_evidence(root: Path) -> Dict[str, Any]:
    """Look for explicit real original-vs-port frame-pair evidence files."""
    found: List[Dict[str, Any]] = []
    pairs = 0
    passed = 0
    verdict_counts: Dict[str, int] = {}

    p88 = root / "analysis/ui/runtime/p88_parity.json"
    if p88.is_file():
        try:
            info = parse_p88_parity_evidence(load_json(p88))
        except Exception:  # noqa: BLE001
            info = None
        if info is not None:
            pairs = max(pairs, int(info["compared"]))
            passed = max(passed, int(info["full_frame_pass"]))
            verdict_counts = dict(info["verdict_counts"])
            found.append(
                {
                    "path": "analysis/ui/runtime/p88_parity.json",
                    "sha256": sha256_file(p88),
                    "kind": "p88_parity",
                    **info,
                }
            )

    candidates = [
        "analysis/parity/original_frame_pairs.json",
        "analysis/parity/p95_original_frame_pairs.json",
        "analysis/ui/runtime/p88_original_vs_port_pairs.json",
    ]
    for rel in candidates:
        p = root / rel
        if not p.is_file():
            continue
        try:
            data = load_json(p)
        except Exception:  # noqa: BLE001
            continue
        count = None
        count_passed = None
        if isinstance(data, dict):
            for key in (
                "real_frame_pairs",
                "original_vs_port_pairs",
                "frame_pairs",
                "pairs_total",
            ):
                val = data.get(key)
                if isinstance(val, int):
                    count = val
                    break
                if isinstance(val, list):
                    count = len(val)
                    break
            for key in (
                "real_frame_pairs_passed",
                "frame_pairs_passed",
                "pairs_passed",
            ):
                val = data.get(key)
                if isinstance(val, int):
                    count_passed = val
                    break
                if isinstance(val, list):
                    count_passed = len(val)
                    break
        if count is None:
            continue
        if count_passed is None:
            count_passed = 0
        pairs = max(pairs, count)
        passed = max(passed, min(count_passed, count))
        found.append(
            {
                "path": rel,
                "sha256": sha256_file(p),
                "kind": "frame_pairs",
                "pairs": count,
                "full_frame_pass": count_passed,
            }
        )
    return {
        "found": found,
        "frame_pairs": pairs,
        "frame_pairs_passed": passed,
        "verdict_counts": verdict_counts,
    }


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def audit(
    root: Path,
    *,
    manifest_rel: str = "tools/parity/goldens/manifest.json",
    evidence_dir: str = "analysis/release_gate/final",
    host_binary: Optional[Path] = None,
    port_traces: Sequence[str] = (),
    run_replays: bool = False,
    timeout: int = 600,
) -> Dict[str, Any]:
    root = root.resolve()
    result: Dict[str, Any] = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "root": str(root),
        "tree": {},
        "tooling": None,
        "manifest": None,
        "live_capture_evidence": None,
        "gate": None,
        "comparison": None,
        "fresh_replays": None,
        "frame_pair_evidence": None,
        "parity_truth": None,
        "blocker_closure": None,
        "evidence_bundle": None,
        "docs": None,
        "summary": {},
    }
    head = run_cmd(["git", "rev-parse", "HEAD"], root, 30)
    branch = run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"], root, 30)
    status = run_cmd(["git", "status", "--porcelain"], root, 30)
    result["tree"] = {
        "head": (head["stdout"] or "").strip() or None,
        "branch": (branch["stdout"] or "").strip() or None,
        "dirty": bool((status["stdout"] or "").strip()),
        "git_error": head["stderr"] if head["returncode"] != 0 else "",
    }

    tooling = verify_tooling(root)
    result["tooling"] = tooling
    manifest = verify_manifest(root, manifest_rel)
    result["manifest"] = manifest
    live_capture = verify_live_capture_summary(root)
    result["live_capture_evidence"] = live_capture

    result["gate"] = run_gate_checks(root, manifest_rel, host_binary, timeout)

    discovered = discover_port_traces(root, port_traces)
    fresh_entries: List[Dict[str, Any]] = []
    fresh_replay_results: List[Dict[str, Any]] = []
    if run_replays and host_binary is not None and host_binary.is_file():
        replay_results = rerun_p89_replays(root, host_binary, timeout)
        for item in replay_results:
            fresh_replay_results.append(item["info"])
            if item["entry"] is not None:
                fresh_entries.append(item["entry"])
    result["fresh_replays"] = {
        "requested": run_replays,
        "host_binary": str(host_binary) if host_binary else None,
        "results": fresh_replay_results,
    }
    comparison = compare_port_traces(
        root, manifest_rel, manifest, discovered, fresh_entries, timeout
    )
    comparison["committed_port_traces"] = discovered
    comparison["reexecuted_fresh_traces"] = [
        e["label"] for e in fresh_entries
    ]
    result["comparison"] = comparison
    for entry in fresh_entries:
        shutil.rmtree(Path(entry["path"]).parent, ignore_errors=True)

    frame_evidence = find_original_frame_pair_evidence(root)
    result["frame_pair_evidence"] = frame_evidence

    orig_entries = manifest["original_entries"]
    orig_prov_ok = bool(orig_entries) and all(
        (e.get("provenance") or {}).get("ok") is True for e in orig_entries
    )
    truth = compute_parity_truth(
        originals_count=len(orig_entries),
        original_gated=manifest["original_gated"],
        original_reference_only_ids=manifest["original_reference_only"],
        exact_diffs=comparison["exact"],
        runtime_diffs=comparison["runtime"],
        semantic_pairs=comparison["semantic_pairs"],
        missing_port_screens=comparison["missing_port_screens"],
        original_screenshots=comparison["original_screenshot_records"],
        port_screenshots=comparison["port_screenshot_records"],
        frame_pairs=frame_evidence["frame_pairs"],
        frame_pairs_passed=frame_evidence["frame_pairs_passed"],
    )
    truth["originals_count"] = len(orig_entries)
    truth["original_records"] = sum(
        int((e.get("observed") or {}).get("records") or 0)
        for e in orig_entries
    )
    truth["original_screenshot_records"] = comparison[
        "original_screenshot_records"
    ]
    truth["port_screenshot_records"] = comparison["port_screenshot_records"]
    truth["port_traces_evaluated"] = [
        st["label"] for st in comparison["port_trace_stats"]
    ]
    truth["original_screens_union"] = comparison["originals_screens_union"]
    truth["port_screens_union"] = comparison["port_screens_union"]
    truth["missing_port_screens"] = comparison["missing_port_screens"]
    result["parity_truth"] = truth

    result["blocker_closure"] = parity_blocker_closure(
        originals_count=len(orig_entries),
        provenance_ok=orig_prov_ok,
        p14_present=tooling["p14_present"],
        frame_pairs=frame_evidence["frame_pairs"],
        frame_pairs_passed=frame_evidence["frame_pairs_passed"],
    )

    evidence = inspect_evidence_bundle(root, evidence_dir, manifest, truth)
    result["evidence_bundle"] = evidence
    result["docs"] = scan_docs(root)

    manifest_integrity_ok = bool(manifest["ok"])
    manifest_missing = not manifest["exists"]
    manifest_tampered = (not manifest_missing) and (not manifest_integrity_ok)
    claim_supported = evidence["claim"].get("supported")
    claim_checked = bool(evidence["available"] and evidence["component"])
    live_capture_bad = bool(live_capture["present"] and not live_capture["ok"])
    evidence_bad = bool(evidence["evidence_errors"])
    audit_ok = not (manifest_tampered or evidence_bad or live_capture_bad)
    if audit_ok and claim_checked and claim_supported is False:
        exit_code = 1
    elif not audit_ok:
        exit_code = 1
    else:
        exit_code = 0
    if truth["parity_demonstrated"]:
        overall = "PARITY_DEMONSTRATED"
    elif len(orig_entries) > 0 and tooling["p14_present"]:
        overall = "PARITY_CORPUS_PRESENT_PORT_PARITY_NOT_DEMONSTRATED"
    else:
        overall = "PARITY_NOT_STARTED"
    result["summary"] = {
        "overall": overall,
        "audit_ok": audit_ok,
        "exit_code": exit_code,
        "manifest_ok": manifest_integrity_ok,
        "p14_present": tooling["p14_present"],
        "originals_count": len(orig_entries),
        "original_records": truth["original_records"],
        "original_gated": manifest["original_gated"],
        "original_reference_only": manifest["original_reference_only"],
        "original_provenance_ok": orig_prov_ok,
        "manifest_sha256": manifest["sha256"],
        "port_traces_evaluated": len(comparison["port_trace_stats"]),
        "exact_diffs_passed": truth["exact_diffs_passed"],
        "exact_diffs_total": truth["exact_diffs_total"],
        "runtime_diffs_passed": truth["runtime_diffs_passed"],
        "runtime_diffs_total": truth["runtime_diffs_total"],
        "semantic_matches": truth["semantic_matches"],
        "semantic_total": truth["semantic_total"],
        "missing_port_screens": comparison["missing_port_screens"],
        "port_screenshot_records": comparison["port_screenshot_records"],
        "original_screenshot_records": comparison["original_screenshot_records"],
        "real_frame_pairs": frame_evidence["frame_pairs"],
        "real_frame_pairs_passed": frame_evidence["frame_pairs_passed"],
        "frame_pair_verdicts": frame_evidence["verdict_counts"],
        "parity_demonstrated": truth["parity_demonstrated"],
        "expected_parity_component_status": truth["expected_component_status"],
        "parity_blockers": truth["blockers"],
        "parity_blockers_closed": result["blocker_closure"]["closed_count"],
        "parity_blockers_total": 2,
        "evidence_claim_checked": claim_checked,
        "evidence_claim_supported": claim_supported,
        "evidence_claim_code": evidence["claim"].get("code"),
        "evidence_claim_reason": evidence["claim"].get("reason"),
        "claimed_parity_status": (
            evidence["component"]["status"] if evidence["component"] else None
        ),
        "stale_evidence": evidence["stale_evidence"],
        "evidence_errors": evidence["evidence_errors"],
        "strict_original_parity_pass_claims": len(
            result["docs"]["strict_original_parity_pass_claims"]
        ),
        "possible_parity_pass_claims": len(
            result["docs"]["possible_parity_pass_claims"]
        ),
        "committed_trace_count": len(discovered),
        "fresh_trace_count": len(fresh_entries),
        "gate_rc": (
            result["gate"]["gate"]["returncode"]
            if result["gate"].get("gate")
            else None
        ),
        "gate_status": _gate_status_text(result["gate"].get("gate")),
        "gate_entries_passed": _gate_report_field(
            result["gate"].get("gate"), "gate_entries_passed"
        ),
        "gate_entries_failed": _gate_report_field(
            result["gate"].get("gate"), "gate_entries_failed"
        ),
        "gate_loaded_only": _gate_report_field(
            result["gate"].get("gate"), "loaded_only"
        ),
        "host_smoke_status": _host_smoke_text(result["gate"].get("gate")),
    }
    return result


def _gate_report_field(gate: Optional[Dict[str, Any]], key: str) -> Any:
    if not gate:
        return None
    report = gate.get("report")
    if not isinstance(report, dict):
        return None
    return report.get(key)


def _gate_status_text(gate: Optional[Dict[str, Any]]) -> Optional[str]:
    if not gate:
        return "not_run"
    report = gate.get("report")
    if not isinstance(report, dict):
        return f"rc={gate.get('returncode')} (no report)"
    return "PASS" if report.get("pass") is True else "FAIL"


def _host_smoke_text(gate: Optional[Dict[str, Any]]) -> Optional[str]:
    if not gate:
        return "not_run"
    report = gate.get("report")
    if not isinstance(report, dict):
        return "unknown"
    smoke = report.get("host_smoke")
    if not isinstance(smoke, dict):
        return "not_requested"
    if smoke.get("pass") is True:
        return f"PASS records={smoke.get('records')} sha256={smoke.get('sha256')}"
    return f"FAIL {smoke.get('error') or 'unknown error'}"


def render_markdown(result: Dict[str, Any]) -> str:
    s = result["summary"]
    lines = [
        "# p95 parity_original closure audit (agent-34)",
        "",
        f"- generated_utc: `{result['generated_utc']}`",
        f"- tree: `{result['tree'].get('head')}` dirty={result['tree'].get('dirty')}",
        f"- manifest sha256: `{s.get('manifest_sha256')}`",
        f"- overall: **{s['overall']}** (audit exit {s['exit_code']})",
        f"- parity_demonstrated: `{s['parity_demonstrated']}`; expected "
        f"parity_original component: **{s['expected_parity_component_status']}**",
        f"- evidence claim: "
        f"{s.get('claimed_parity_status')} -> "
        f"`{s.get('evidence_claim_code')}` (supported={s.get('evidence_claim_supported')})",
        "",
        "## Blocker closure (p85 parity_original blockers)",
        "",
        "| blocker | status | closed | evidence |",
        "| --- | --- | --- | --- |",
    ]
    for key, item in result["blocker_closure"].items():
        if not isinstance(item, dict) or "blocker" not in item:
            continue
        lines.append(
            f"| {key}: {item['blocker']} | {item['status']} | {item['closed']} | "
            f"{json.dumps(item['evidence'], sort_keys=True)} |"
        )
    lines += [
        "",
        "## Measured parity truth",
        "",
        f"- original goldens: {s['originals_count']} entries / "
        f"{s['original_records']} records; gated={s['original_gated']}; "
        f"reference-only={s['original_reference_only']}",
        f"- original provenance ok: {s['original_provenance_ok']}",
        f"- port traces: {s['port_traces_evaluated']} "
        f"({s['committed_trace_count']} committed + {s['fresh_trace_count']} "
        f"freshly re-executed); exact diffs "
        f"{s['exact_diffs_passed']}/{s['exact_diffs_total']} pass; runtime diffs "
        f"{s['runtime_diffs_passed']}/{s['runtime_diffs_total']} pass; semantic "
        f"{s['semantic_matches']}/{s['semantic_total']}",
        f"- screenshots: port trace records {s['port_screenshot_records']} vs "
        f"original {s['original_screenshot_records']}; real port-vs-original "
        f"frame pairs {s['real_frame_pairs']} "
        f"({s['real_frame_pairs_passed']} full-frame PASS; verdicts "
        f"{s['frame_pair_verdicts']})",
        f"- missing port screens: {s['missing_port_screens']}",
        f"- p14 gate rerun: rc={s['gate_rc']} status={s['gate_status']} "
        f"entries_passed={s['gate_entries_passed']} "
        f"entries_failed={s['gate_entries_failed']} "
        f"loaded_only={s['gate_loaded_only']} "
        f"host_smoke={s['host_smoke_status']}",
        "",
        "## Parity blockers (expected component BLOCKED)",
        "",
    ]
    for b in s["parity_blockers"]:
        lines.append(f"- {b}")
    if s["stale_evidence"]:
        lines += ["", "## Stale parity evidence", ""]
        for b in s["stale_evidence"]:
            lines.append(f"- {b}")
    if s["evidence_errors"]:
        lines += ["", "## Evidence errors", ""]
        for b in s["evidence_errors"]:
            lines.append(f"- {b}")
    docs = result["docs"]
    lines += [
        "",
        "## Documentation parity-claim scan",
        "",
        f"- scanned: {', '.join(docs['present_files']) or '(none)'}",
        f"- strict false original-parity PASS claims: "
        f"{len(docs['strict_original_parity_pass_claims'])}; possible: "
        f"{len(docs['possible_parity_pass_claims'])}",
    ]
    for item in docs["strict_original_parity_pass_claims"][:15]:
        lines.append(
            f"- {item['file']}:{item['line']}: {item['text']}"
        )
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------


def _write_trace(path: Path, records: Sequence[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(
        json.dumps(r, sort_keys=True, ensure_ascii=True) for r in records
    ) + "\n"
    path.write_bytes(text.encode("utf-8"))


def run_selftest() -> int:
    checks: List[Tuple[str, bool]] = []

    def check(name: str, cond: bool) -> None:
        checks.append((name, bool(cond)))

    check(
        "sha256 known vector",
        sha256_bytes(b"abc")
        == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
    )
    with tempfile.TemporaryDirectory(prefix="p95-parity-selftest-") as tmp:
        root = Path(tmp)
        gdir = root / "tools/parity/goldens"
        golden_rel = "originals/p49/p49.boot_title.jsonl"
        header = {
            "type": "header",
            "schema": GOLDEN_SCHEMA,
            "source": "original",
            "original_exe_sha256": EXE_SHA256_PIN,
            "screens": ["boot", "title"],
        }
        recs = [
            header,
            {"type": "state", "screen": "boot", "tick": 1},
            {"type": "input", "device": "keyboard", "key": "Enter", "tick": 2},
            {"type": "state", "screen": "title", "tick": 3},
        ]
        golden_file = gdir / golden_rel
        _write_trace(golden_file, recs)
        (root / "raw").mkdir(parents=True)
        (root / "raw/trace.jsonl").write_bytes(golden_file.read_bytes())
        (root / "raw/manifest.json").write_text("{}\n", encoding="utf-8")
        gsha = sha256_file(golden_file)
        gsize = golden_file.stat().st_size
        manifest = {
            "schema": "dg-parity-golden-index",
            "version": 1,
            "entries": [
                {
                    "id": "p49.boot_title",
                    "scenario": "p49_boot_title",
                    "path": golden_rel,
                    "source": "original",
                    "provenance": "selftest",
                    "screens": ["boot", "title"],
                    "sha256": gsha,
                    "bytes": gsize,
                    "records": len(recs),
                    "tolerance_profile": "exact",
                    "gate": False,
                    "gate_reason": "reference-only selftest",
                    "capture": {
                        "exe_sha256": EXE_SHA256_PIN,
                        "source_trace": "raw/trace.jsonl",
                        "trace_sha256": gsha,
                        "source_manifest": "raw/manifest.json",
                    },
                }
            ],
        }
        man_path = gdir / "manifest.json"
        man_path.parent.mkdir(parents=True, exist_ok=True)
        man_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        vm = verify_manifest(root)
        check("verify_manifest valid ok", vm["ok"] is True)
        check(
            "verify_manifest original counted",
            len(vm["original_entries"]) == 1 and vm["original_gated"] == 0,
        )
        check(
            "verify_manifest provenance ok",
            (vm["original_entries"][0].get("provenance") or {}).get("ok") is True,
        )
        # tamper file bytes -> sha mismatch
        with golden_file.open("ab") as fh:
            fh.write(b"\n")
        vm2 = verify_manifest(root)
        check(
            "verify_manifest detects sha/bytes mismatch",
            vm2["ok"] is False
            and any("sha256 mismatch" in e for e in vm2["errors"]),
        )
        # restore and tamper record count only
        _write_trace(golden_file, recs[:-1])
        man_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        vm3 = verify_manifest(root)
        check(
            "verify_manifest detects records mismatch",
            vm3["ok"] is False
            and any("records mismatch" in e for e in vm3["errors"]),
        )

    c1 = evaluate_claim("BLOCKED", False)
    check("claim BLOCKED+no parity supported", c1["supported"] is True)
    c2 = evaluate_claim("PASS", False)
    check(
        "claim PASS+no parity unsupported",
        c2["supported"] is False and c2["code"] == "UNSUPPORTED_PARITY_PASS",
    )
    c3 = evaluate_claim("PASS", True)
    check("claim PASS+parity supported", c3["supported"] is True)
    c4 = evaluate_claim("BLOCKED", True)
    check(
        "claim BLOCKED+parity stale",
        c4["supported"] is False and c4["code"] == "STALE_BLOCKED_CLAIM",
    )

    t0 = compute_parity_truth(
        originals_count=0,
        original_gated=0,
        original_reference_only_ids=[],
        exact_diffs=[],
        runtime_diffs=[],
        semantic_pairs=[],
        missing_port_screens=[],
        original_screenshots=0,
        port_screenshots=0,
        frame_pairs=0,
    )
    check(
        "truth zero originals -> BLOCKED",
        t0["parity_demonstrated"] is False
        and t0["expected_component_status"] == "BLOCKED",
    )
    t1 = compute_parity_truth(
        originals_count=3,
        original_gated=0,
        original_reference_only_ids=["p02.full_flow"],
        exact_diffs=[{"pass": False}] * 6,
        runtime_diffs=[{"pass": False}] * 6,
        semantic_pairs=[{"semantic_match": False}] * 6,
        missing_port_screens=["search"],
        original_screenshots=66,
        port_screenshots=0,
        frame_pairs=0,
    )
    check(
        "truth reference-only originals + failing diffs -> BLOCKED",
        t1["parity_demonstrated"] is False
        and t1["expected_component_status"] == "BLOCKED"
        and any("reference-only" in b for b in t1["blockers"]),
    )
    t2 = compute_parity_truth(
        originals_count=1,
        original_gated=1,
        original_reference_only_ids=[],
        exact_diffs=[{"pass": True}],
        runtime_diffs=[{"pass": True}],
        semantic_pairs=[{"semantic_match": True}],
        missing_port_screens=[],
        original_screenshots=13,
        port_screenshots=13,
        frame_pairs=1,
        frame_pairs_passed=1,
    )
    check(
        "truth gated original + passing diffs + frame pair -> PASS",
        t2["parity_demonstrated"] is True
        and t2["expected_component_status"] == "PASS",
    )
    t3 = compute_parity_truth(
        originals_count=1,
        original_gated=1,
        original_reference_only_ids=[],
        exact_diffs=[{"pass": True}],
        runtime_diffs=[{"pass": True}],
        semantic_pairs=[{"semantic_match": True}],
        missing_port_screens=[],
        original_screenshots=13,
        port_screenshots=13,
        frame_pairs=66,
        frame_pairs_passed=0,
    )
    check(
        "truth real frame pairs all FAIL -> BLOCKED",
        t3["parity_demonstrated"] is False
        and t3["expected_component_status"] == "BLOCKED"
        and any("frame pairs" in b and "PASS" in b for b in t3["blockers"]),
    )
    p88 = parse_p88_parity_evidence(
        {
            "entries": [
                {"full_frame": {"verdict": "FAIL"}},
                {"full_frame": {"verdict": "PASS"}},
                {"full_frame": {"verdict": "FAIL"}},
            ]
        }
    )
    check(
        "parse p88 parity evidence counts verdicts",
        p88 is not None
        and p88["compared"] == 3
        and p88["full_frame_pass"] == 1
        and p88["verdict_counts"] == {"FAIL": 2, "PASS": 1},
    )

    b0 = parity_blocker_closure(
        originals_count=0, provenance_ok=False, p14_present=False, frame_pairs=0
    )
    check(
        "closure zero tree REMAINING/0",
        b0["closed_count"] == 0
        and b0["B01_original_goldens_and_frame_pairs"]["status"] == "REMAINING"
        and b0["B02_p14_tooling_in_tree_and_original_cache"]["status"] == "REMAINING",
    )
    bp = parity_blocker_closure(
        originals_count=3, provenance_ok=True, p14_present=True, frame_pairs=0
    )
    check(
        "closure corpus but no frame pairs -> B01 PARTIAL B02 CLOSED",
        bp["B01_original_goldens_and_frame_pairs"]["status"] == "PARTIAL"
        and bp["B02_p14_tooling_in_tree_and_original_cache"]["status"] == "CLOSED"
        and bp["closed_count"] == 1,
    )
    bf = parity_blocker_closure(
        originals_count=3,
        provenance_ok=True,
        p14_present=True,
        frame_pairs=3,
        frame_pairs_passed=3,
    )
    check("closure full -> 2/2 CLOSED", bf["closed_count"] == 2)
    bff = parity_blocker_closure(
        originals_count=3,
        provenance_ok=True,
        p14_present=True,
        frame_pairs=66,
        frame_pairs_passed=0,
    )
    check(
        "closure 66 frame pairs all failing -> B01 PARTIAL",
        bff["B01_original_goldens_and_frame_pairs"]["status"] == "PARTIAL"
        and bff["closed_count"] == 1,
    )

    scan = scan_doc_claims(
        {
            "a.md": "release signoff: original parity PASS demonstrated\n",
            "b.md": "original parity NOT demonstrated (0/6); ORIGINAL_PARITY_GAP\n",
        }
    )
    check(
        "doc scan flags strict false PASS claim",
        len(scan["strict_original_parity_pass_claims"]) == 1
        and scan["strict_original_parity_pass_claims"][0]["file"] == "a.md",
    )
    check(
        "doc scan ignores negated truthful line",
        all(x["file"] != "b.md" for x in scan["possible_parity_pass_claims"]),
    )

    passed = sum(1 for _, ok in checks if ok)
    for name, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    print(f"SELFTEST {passed}/{len(checks)} checks passed")
    return 0 if passed == len(checks) else 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="candidate repo root")
    ap.add_argument(
        "--manifest",
        default="tools/parity/goldens/manifest.json",
        help="golden manifest path relative to root",
    )
    ap.add_argument(
        "--evidence-dir",
        default="analysis/release_gate/final",
        help="release-gate evidence dir relative to root",
    )
    ap.add_argument(
        "--host-binary",
        default=None,
        help="path to built dg_runtime(.exe) for host-smoke / --run-replays",
    )
    ap.add_argument(
        "--port-trace",
        action="append",
        default=[],
        help="extra port trace path relative to root (repeatable)",
    )
    ap.add_argument(
        "--run-replays",
        action="store_true",
        help="re-execute committed p89 replay specs live with --host-binary",
    )
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return run_selftest()

    root = Path(args.root)
    if not root.is_dir():
        print(f"ERROR: root not found: {root}", file=sys.stderr)
        return 2
    host_binary = Path(args.host_binary).resolve() if args.host_binary else None
    if args.run_replays and (host_binary is None or not host_binary.is_file()):
        print(
            "ERROR: --run-replays requires an existing --host-binary",
            file=sys.stderr,
        )
        return 2
    result = audit(
        root,
        manifest_rel=args.manifest,
        evidence_dir=args.evidence_dir,
        host_binary=host_binary,
        port_traces=args.port_trace,
        run_replays=args.run_replays,
        timeout=args.timeout,
    )
    text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(text.encode("utf-8"))
    md = render_markdown(result)
    if args.md_out:
        mdp = Path(args.md_out)
        mdp.parent.mkdir(parents=True, exist_ok=True)
        mdp.write_bytes((md + "\n").encode("utf-8"))
    s = result["summary"]
    print(
        "PARITY_AUDIT "
        f"overall={s['overall']} exit={s['exit_code']} "
        f"originals={s['originals_count']} records={s['original_records']} "
        f"gated={s['original_gated']} exact={s['exact_diffs_passed']}/{s['exact_diffs_total']} "
        f"runtime={s['runtime_diffs_passed']}/{s['runtime_diffs_total']} "
        f"semantic={s['semantic_matches']}/{s['semantic_total']} "
        f"port_shots={s['port_screenshot_records']} frame_pairs={s['real_frame_pairs']} "
        f"expected={s['expected_parity_component_status']} "
        f"claim={s['evidence_claim_code']} supported={s['evidence_claim_supported']} "
        f"blockers_closed={s['parity_blockers_closed']}/{s['parity_blockers_total']}"
    )
    if args.json_out is None and args.md_out is None:
        print(text)
    return int(s["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
