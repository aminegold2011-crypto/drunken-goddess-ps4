#!/usr/bin/env python3
"""Verify committed p01 analysis/rev indexes against index_manifest.json.

Checks for every dataset in the manifest:
  * single file (split=false) or all part files (split=true) exist
  * per-part byte size and SHA-256 match the manifest
  * parts are < 5 MiB and split parts are LF-terminated JSONL lines
  * concatenating parts in manifest order reproduces logical bytes/SHA-256
  * every line parses as a JSON object
And for auxiliary JSON: exists, size + SHA-256 match.
Also validates:
  * index_manifest.json split policy (4 MiB trigger, 5 MiB max part)
  * analysis/rev/key_functions.json schema (>= 15 functions across categories)
  * no dataset part >= 5 MiB

Exit code 0 on success, 1 on any failed check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MAX_PART = 5 * 1024 * 1024
MIN_KEY_FUNCTIONS = 15

REQUIRED_KEY_CATEGORIES = {
    "entry",
    "engine_loop",
    "blueprint_dispatch",
    "event_script",
    "bar_drink_skill",
    "search_scoring_fam",
    "umg_ui",
    "save_profile",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check(name: str, ok: bool, detail: str, errors: list[str], warn_only: bool = False) -> None:
    status = "OK" if ok else ("WARN" if warn_only else "FAIL")
    print(f"[{status}] {name}: {detail}")
    if not ok and not warn_only:
        errors.append(f"{name}: {detail}")


def verify_dataset(base_dir: Path, ds: dict, errors: list[str]) -> dict:
    lname = ds["logical_name"]
    parts = ds["parts"]
    if not parts:
        check(f"dataset {lname}", False, "no parts listed", errors)
        return {}
    names = [p["path"] for p in parts]
    if ds["split"] and names != ds.get("concat_order"):
        check(f"dataset {lname} concat_order", False, "parts order differs from concat_order", errors)
    chunks = []
    part_ok = True
    line_total = 0
    for p in parts:
        path = base_dir / p["path"]
        if not path.exists():
            check(f"part {p['path']}", False, "missing", errors)
            part_ok = False
            continue
        data = path.read_bytes()
        if len(data) != p["bytes"]:
            check(f"part {p['path']} size", False, f"{len(data)} != manifest {p['bytes']}", errors)
            part_ok = False
        digest = hashlib.sha256(data).hexdigest()
        if digest != p["sha256"]:
            check(f"part {p['path']} sha256", False, f"{digest} != manifest {p['sha256']}", errors)
            part_ok = False
        if len(data) >= MAX_PART:
            check(f"part {p['path']} size limit", False, f"{len(data)} >= {MAX_PART} (5 MiB)", errors)
            part_ok = False
        if not data.endswith(b"\n"):
            check(f"part {p['path']} newline", False, "does not end at LF line boundary", errors)
            part_ok = False
        if ds["split"] and len(data) > 4 * 1024 * 1024:
            check(f"part {p['path']} split target", False, f"{len(data)} > 4 MiB target", errors, warn_only=True)
        # JSON-lines check
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            check(f"part {p['path']} utf8", False, str(exc), errors)
            part_ok = False
            continue
        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        n = 0
        for idx, line in enumerate(lines, 1):
            if not line:
                check(f"part {p['path']} blank line", False, f"line {idx}", errors)
                part_ok = False
                break
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                check(f"part {p['path']} json", False, f"line {idx}: {exc}", errors)
                part_ok = False
                break
            if not isinstance(rec, dict):
                check(f"part {p['path']} json object", False, f"line {idx}: {type(rec).__name__}", errors)
                part_ok = False
                break
            n += 1
        if n != p["lines"]:
            check(f"part {p['path']} lines", False, f"{n} != manifest {p['lines']}", errors)
            part_ok = False
        line_total += n
        chunks.append(data)
    blob = b"".join(chunks)
    total_ok = len(blob) == ds["bytes"]
    digest = hashlib.sha256(blob).hexdigest()
    hash_ok = digest == ds["sha256"]
    lines_ok = (not ds["split"]) or line_total == ds["lines"]
    check(
        f"dataset {lname}",
        part_ok and total_ok and hash_ok and lines_ok,
        f"{len(blob)} bytes, {line_total} lines, {len(parts)} part(s), split={ds['split']}, sha256={'match' if hash_ok else 'MISMATCH'}",
        errors,
    )
    return {"bytes": len(blob), "lines": line_total, "parts": len(parts)}


def verify_key_functions(path: Path, errors: list[str]) -> dict:
    if not path.exists():
        check("key_functions.json", False, "missing", errors)
        return {}
    doc = json.loads(path.read_text(encoding="utf-8"))
    funcs = doc.get("functions")
    if not isinstance(funcs, list):
        check("key_functions.json", False, "missing functions array", errors)
        return {}
    check("key_functions count", len(funcs) >= MIN_KEY_FUNCTIONS, f"{len(funcs)} >= {MIN_KEY_FUNCTIONS}", errors)
    cats = set()
    seen_addr = set()
    bad = []
    for i, f in enumerate(funcs):
        tag = f.get("id") or f.get("name") or f"#{i}"
        for req in ("id", "name", "category", "address", "confidence", "evidence"):
            if req not in f or f[req] in (None, "", []):
                bad.append(f"{tag} missing {req}")
        cat = f.get("category")
        if cat:
            cats.add(cat)
        addr = f.get("address")
        if addr:
            if not str(addr).startswith("0x"):
                bad.append(f"{tag} address not 0x-prefixed")
            if addr in seen_addr:
                bad.append(f"{tag} duplicate address {addr}")
            seen_addr.add(addr)
        conf = f.get("confidence")
        if conf not in ("confirmed", "high", "medium", "low", "inferred", "hypothesis"):
            bad.append(f"{tag} unusual confidence {conf!r}")
        ev = f.get("evidence")
        if isinstance(ev, list) and not ev:
            bad.append(f"{tag} empty evidence list")
        if not isinstance(ev, (list, dict)):
            bad.append(f"{tag} evidence should be list/dict")
    check("key_functions schema", not bad, "; ".join(bad[:12]) if bad else "all entries valid", errors)
    missing = REQUIRED_KEY_CATEGORIES - cats
    check("key_functions categories", not missing, f"present={sorted(cats)}" + (f" missing={sorted(missing)}" if missing else ""), errors)
    return {"functions": len(funcs), "categories": sorted(cats)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Verify p01 analysis/rev indexes")
    ap.add_argument("--dir", default="analysis/rev", help="analysis/rev directory (relative to repo root or absolute)")
    args = ap.parse_args(argv)
    base = Path(args.dir)
    if not base.is_absolute():
        base = REPO_ROOT / base
    errors: list[str] = []
    manifest_path = base / "index_manifest.json"
    if not manifest_path.exists():
        print(f"[FAIL] index_manifest.json missing in {base}")
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    check("manifest schema", manifest.get("schema") == "dgps4.rev.index_manifest/1", str(manifest.get("schema")), errors)
    policy = manifest.get("split_policy", {})
    check("split trigger", policy.get("trigger_bytes") == 4 * 1024 * 1024, str(policy.get("trigger_bytes")), errors)
    check("split max part", policy.get("max_part_bytes") == MAX_PART, str(policy.get("max_part_bytes")), errors)

    dataset_stats = {}
    for ds in manifest.get("datasets", []):
        dataset_stats[ds["logical_name"]] = verify_dataset(base, ds, errors)
        if not ds["split"] and ds["bytes"] > 4 * 1024 * 1024:
            check(f"dataset {ds['logical_name']} split policy", False, f"unsplit {ds['bytes']} B > 4 MiB", errors)
        if ds["split"] and ds["bytes"] <= 4 * 1024 * 1024:
            check(f"dataset {ds['logical_name']} split policy", False, "split but <= 4 MiB", errors, warn_only=True)

    for aux in manifest.get("auxiliary_json", []):
        path = base / aux["path"]
        if not path.exists():
            check(f"aux {aux['path']}", False, "missing", errors)
            continue
        data = path.read_bytes()
        ok = len(data) == aux["bytes"] and hashlib.sha256(data).hexdigest() == aux["sha256"]
        if ok:
            try:
                json.loads(data.decode("utf-8"))
            except Exception as exc:  # noqa: BLE001
                ok = False
                check(f"aux {aux['path']} json", False, str(exc), errors)
                continue
        check(f"aux {aux['path']}", ok, f"{len(data)} bytes, sha256={'match' if ok else 'MISMATCH'}", errors)

    kf = verify_key_functions(base / "key_functions.json", errors)

    # Decompiled outputs: manifest rows must point to existing files.
    dec_dir = base / "decompiled"
    dec_manifest = dec_dir / "decompile_manifest.jsonl"
    if dec_manifest.exists():
        ok_rows = 0
        fail_rows = 0
        missing = []
        for line in dec_manifest.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("ok"):
                p = dec_dir / r.get("file", "")
                if not p.exists():
                    missing.append(r.get("file"))
                else:
                    ok_rows += 1
            else:
                fail_rows += 1
        check("decompiled files", not missing, f"ok={ok_rows} failed={fail_rows} missing={len(missing)}", errors)
        check("decompiled failures", fail_rows == 0, f"{fail_rows} failed deploys", errors, warn_only=True)
    else:
        check("decompiled manifest", False, "missing analysis/rev/decompiled/decompile_manifest.jsonl", errors, warn_only=True)

    print(
        "[verify_indexes] datasets:",
        json.dumps({k: v for k, v in dataset_stats.items()}, separators=(",", ":")),
    )
    print("[verify_indexes] key_functions:", json.dumps(kf, separators=(",", ":")))
    if errors:
        print(f"[verify_indexes] FAILED with {len(errors)} error(s):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print("[verify_indexes] ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
