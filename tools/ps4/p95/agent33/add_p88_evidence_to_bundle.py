#!/usr/bin/env python3
"""p95 helper (agent-33): add the p88 UI parity audit to a final gate evidence bundle.

The agent-4 refresh generator does not consume the p88 original-vs-port UI parity
evidence (analysis/ui/runtime/p88_parity.json + capture harness report).  This
helper copies the p88 audit JSON/Markdown into an existing, already-hash-anchored
evidence bundle, adds the files to both hash anchors (components.json
`evidence_files` and evidence_manifest.json `files` + `file_count`), and appends
the audit JSON to the `parity_original` component evidence list.  It does NOT
change any component status or blocker list: the gate verdict stays fail-closed.

Usage:
    python tools/ps4/p95/agent33/add_p88_evidence_to_bundle.py \
        --bundle-dir <evidence dir> --audit-json <audit.json> [--audit-md <audit.md>]

Exit codes: 0 success; 2 invalid bundle/inputs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

COMPONENTS_SCHEMA = "dgps4.p85.release-gate-components.v1"
MANIFEST_SCHEMA = "dgps4.p85.evidence-manifest.v1"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a JSON object")
    return data


def write_json(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8", newline="\n")


def upsert_file(entries: list, rel: str, size: int, sha: str) -> None:
    for e in entries:
        if isinstance(e, dict) and e.get("path") == rel:
            e["bytes"] = size
            e["sha256"] = sha
            return
    entries.append({"path": rel, "bytes": size, "sha256": sha})


def augment(bundle_dir: Path, audit_paths: list[Path], component_id: str) -> dict:
    comp_path = bundle_dir / "components.json"
    man_path = bundle_dir / "evidence_manifest.json"
    if not comp_path.is_file() or not man_path.is_file():
        raise ValueError("bundle must contain components.json and evidence_manifest.json")
    comp = load_json(comp_path)
    man = load_json(man_path)
    if comp.get("schema") != COMPONENTS_SCHEMA:
        raise ValueError(f"unexpected components schema: {comp.get('schema')}")
    if man.get("schema") != MANIFEST_SCHEMA:
        raise ValueError(f"unexpected manifest schema: {man.get('schema')}")
    if not isinstance(comp.get("components"), list) or not isinstance(man.get("files"), list):
        raise ValueError("components/components.json or files/manifest missing")

    added = []
    for src in audit_paths:
        if not src.is_file():
            raise ValueError(f"audit file missing: {src}")
        dst = bundle_dir / src.name
        if src.resolve() != dst.resolve():
            shutil.copyfile(src, dst)
        rel = dst.name
        size = dst.stat().st_size
        sha = sha256_file(dst)
        upsert_file(man["files"], rel, size, sha)
        ev_files = comp.get("evidence_files")
        if isinstance(ev_files, list):
            upsert_file(ev_files, rel, size, sha)
        added.append({"path": rel, "bytes": size, "sha256": sha})

    man["files"].sort(key=lambda e: e.get("path", "") if isinstance(e, dict) else str(e))
    man["file_count"] = len(man["files"])
    if isinstance(comp.get("evidence_files"), list):
        comp["evidence_files"].sort(
            key=lambda e: e.get("path", "") if isinstance(e, dict) else str(e))

    comp_target = None
    for c in comp["components"]:
        if isinstance(c, dict) and c.get("id") == component_id:
            comp_target = c
            break
    if comp_target is None:
        raise ValueError(f"component not found: {component_id}")
    ev = comp_target.get("evidence")
    if not isinstance(ev, list):
        ev = []
        comp_target["evidence"] = ev
    json_added = [a for a in added if a["path"].endswith(".json")]
    for a in json_added:
        present = False
        for e in ev:
            if isinstance(e, str) and e == a["path"]:
                present = True
            elif isinstance(e, dict) and e.get("path") == a["path"]:
                e["sha256"] = a["sha256"]
                present = True
        if not present:
            ev.append({"path": a["path"], "sha256": a["sha256"]})

    write_json(comp_path, comp)
    # components.json itself may be hash-anchored by evidence_manifest.json;
    # refresh that entry after the component update so the manifest verifies.
    comp_sha = sha256_file(comp_path)
    comp_size = comp_path.stat().st_size
    for e in man["files"]:
        if isinstance(e, dict) and e.get("path") == "components.json":
            e["bytes"] = comp_size
            e["sha256"] = comp_sha
    man["files"].sort(key=lambda e: e.get("path", "") if isinstance(e, dict) else str(e))
    man["file_count"] = len(man["files"])
    write_json(man_path, man)
    return {"bundle_dir": str(bundle_dir), "component": component_id, "added": added,
            "manifest_file_count": man["file_count"],
            "components_json_sha256": comp_sha}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bundle-dir", required=True)
    ap.add_argument("--audit-json", required=True)
    ap.add_argument("--audit-md", default="")
    ap.add_argument("--component", default="parity_original")
    args = ap.parse_args(argv)
    bundle_dir = Path(args.bundle_dir).resolve()
    if not bundle_dir.is_dir():
        print(f"ERROR: bundle dir not found: {bundle_dir}", file=sys.stderr)
        return 2
    paths = [Path(args.audit_json).resolve()]
    if args.audit_md:
        paths.append(Path(args.audit_md).resolve())
    try:
        res = augment(bundle_dir, paths, args.component)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
