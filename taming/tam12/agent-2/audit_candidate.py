#!/usr/bin/env python3
"""Audit the tam12 wave-2 MDRG candidate tree and optionally an applied project.

Checks (all mandatory for ok=true):
  * candidate payload files exist, have no forbidden binary extension / NUL bytes;
  * manifest.json records exactly match payload bytes/sha256/action vs pristine;
  * deletions.json matches manifest.deletions and no deleted path is also supplied;
  * workflow taming-ios.yml defaults (export_run_id, overlay_revision) match the
    manifest and expose the mode/export_run_id/overlay_revision inputs;
  * candidate scripts/taming/apply_taming_overlay.py is deletions.json-aware;
  * the effective applied tree (pristine + overlay - deletions) has zero hard
    preflight markers in .cs files and zero DummyShaderTextExporter tokens in
    shader files;
  * the 4 tam12 marker-file overrides are present and labelled PARTIAL;
  * with --applied DIR: every applied payload hash matches, hard markers = 0,
    and (with --preflight-json from validate_taming_project.py) the validator
    reports 0 errors, 0 hard_marker_files, 0 dummy_shaders and 0 warnings.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

TOP_DIRS = ("Assets", "Packages", "ProjectSettings")
FORBIDDEN_EXTENSIONS = {
    ".dll", ".exe", ".so", ".dylib", ".a", ".lib", ".pdb", ".zip", ".ipa",
    ".7z", ".gz", ".tar", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tga",
    ".psd", ".exr", ".mp3", ".wav", ".ogg", ".wem", ".bnk", ".mp4", ".mov",
    ".webm", ".ttf", ".otf", ".woff", ".woff2", ".fbx", ".obj", ".blend",
    ".pak", ".ucas", ".utoc", ".aseprite",
}
HARD = re.compile(r"/\*Error\b|Error near IL_|Stack underflow|^\s*void\s+\w+\s*=", re.MULTILINE)
MARKER_TOKENS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
MARKER_FILES = (
    "Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs",
    "Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs",
    "Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs",
)
TARGETS = (
    ".github/workflows/taming-ios.yml",
    "scripts/taming/apply_taming_overlay.py",
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def workflow_default(text, name):
    m = re.search(
        r"(?m)^[ \t]{4,8}%s:[ \t]*\n(?:[ \t]+.*\n){0,10}?[ \t]+default:[ \t]*\"?([^\"\n]+)\"?[ \t]*$"
        % re.escape(name), text)
    return m.group(1).strip() if m else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--pristine", required=True)
    ap.add_argument("--applied", default=None, help="optional applied UnityProject dir")
    ap.add_argument("--preflight-json", default=None, help="optional validate_taming_project.py JSON")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    cand = Path(args.candidate).resolve()
    pristine = Path(args.pristine).resolve()
    overlay = cand / "taming-overrides"
    problems = []
    checks = {}

    manifest_path = overlay / "manifest.json"
    deletion_path = overlay / "deletions.json"
    if not manifest_path.is_file() or not deletion_path.is_file():
        raise SystemExit("candidate missing manifest.json or deletions.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    deletions_doc = json.loads(deletion_path.read_text(encoding="utf-8"))
    deletions = sorted(deletions_doc["delete"] if isinstance(deletions_doc, dict) else deletions_doc)
    records = {r["path"]: r for r in manifest["files"]}
    if len(records) != len(manifest["files"]):
        problems.append("duplicate paths in manifest.files")

    # 1. Disk payload vs manifest.
    disk_payload = {}
    for top in TOP_DIRS:
        root_dir = overlay / top
        if not root_dir.is_dir():
            continue
        for p in sorted(root_dir.rglob("*")):
            if p.is_file():
                rel = p.relative_to(overlay).as_posix()
                disk_payload[rel] = p
    missing = sorted(set(records) - set(disk_payload))
    extra = sorted(set(disk_payload) - set(records))
    if missing:
        problems.append("manifest files missing on disk: %s" % missing[:10])
    if extra:
        problems.append("payload files missing from manifest: %s" % extra[:10])
    hash_mismatch, action_mismatch, forbidden, nul = [], [], [], []
    bytes_total = 0
    for rel in sorted(set(records) & set(disk_payload)):
        p = disk_payload[rel]
        data = p.read_bytes()
        bytes_total += len(data)
        rec = records[rel]
        if len(data) != rec["bytes"] or hashlib.sha256(data).hexdigest() != rec["sha256"]:
            hash_mismatch.append(rel)
        expected_action = "replace" if (pristine / rel).exists() else "add"
        if rec["action"] != expected_action:
            action_mismatch.append(rel)
        if any(rel.lower().endswith(ext) for ext in FORBIDDEN_EXTENSIONS):
            forbidden.append(rel)
        if b"\x00" in data:
            nul.append(rel)
    if hash_mismatch:
        problems.append("hash/size mismatch: %s" % hash_mismatch[:10])
    if action_mismatch:
        problems.append("action mismatch vs pristine: %s" % action_mismatch[:10])
    if forbidden:
        problems.append("forbidden extensions: %s" % forbidden[:10])
    if nul:
        problems.append("NUL bytes in payload: %s" % nul[:10])
    checks["payload"] = {
        "files": len(disk_payload),
        "bytes": bytes_total,
        "manifest_files": len(records),
        "missing": len(missing),
        "extra": len(extra),
        "hash_mismatch": len(hash_mismatch),
        "action_mismatch": len(action_mismatch),
        "forbidden": len(forbidden),
        "nul": len(nul),
    }

    # 2. Deletions.
    del_manifest = sorted(manifest.get("deletions", []))
    if del_manifest != deletions:
        problems.append("deletions.json != manifest.deletions")
    del_overlap = sorted(set(deletions) & set(disk_payload))
    if del_overlap:
        problems.append("deleted paths also supplied: %s" % del_overlap[:10])
    del_missing_pristine = sorted(d for d in deletions if not (pristine / d).exists())
    checks["deletions"] = {
        "count": len(deletions),
        "matches_manifest": del_manifest == deletions,
        "supplied_overlap": len(del_overlap),
        "not_in_pristine": del_missing_pristine,
    }

    # 3. Workflow + applier.
    wf_path = cand / ".github/workflows/taming-ios.yml"
    applier_path = cand / "scripts/taming/apply_taming_overlay.py"
    wf_text = wf_path.read_text(encoding="utf-8") if wf_path.is_file() else ""
    applier_text = applier_path.read_text(encoding="utf-8") if applier_path.is_file() else ""
    wf_export = workflow_default(wf_text, "export_run_id")
    wf_rev = workflow_default(wf_text, "overlay_revision")
    wf_mode = workflow_default(wf_text, "mode")
    has_inputs = all(re.search(r"(?m)^[ \t]{4,8}%s:[ \t]*$" % n, wf_text) for n in ("mode", "export_run_id", "overlay_revision"))
    env_export = (re.search(r"EXPORT_RUN_ID:\s*\$\{\{\s*inputs\.export_run_id\s*\|\|\s*'([^']+)'", wf_text) or [None, None])[1]
    env_rev = (re.search(r"OVERLAY_REVISION:\s*\$\{\{\s*inputs\.overlay_revision\s*\|\|\s*'([^']+)'", wf_text) or [None, None])[1]
    if not wf_path.is_file() or not applier_path.is_file():
        problems.append("missing workflow or apply_taming_overlay.py")
    if str(manifest["export_run_id"]) != wf_export or str(manifest["export_run_id"]) != env_export:
        problems.append("workflow export_run_id default/env mismatch: %r/%r vs manifest %r" % (
            wf_export, env_export, manifest["export_run_id"]))
    if str(manifest["overlay_revision"]) != wf_rev or str(manifest["overlay_revision"]) != env_rev:
        problems.append("workflow overlay_revision default/env mismatch: %r/%r vs manifest %r" % (
            wf_rev, env_rev, manifest["overlay_revision"]))
    if wf_mode != "compile":
        problems.append("workflow mode default is not compile: %r" % wf_mode)
    if not has_inputs:
        problems.append("workflow missing mode/export_run_id/overlay_revision inputs")
    if "deletions.json" not in applier_text or "DELETIONS_FILENAME" not in applier_text:
        problems.append("candidate apply_taming_overlay.py is not deletions.json-aware")
    checks["workflow"] = {
        "export_run_id": wf_export, "env_export_run_id": env_export,
        "overlay_revision": wf_rev, "env_overlay_revision": env_rev,
        "mode": wf_mode, "has_dispatch_inputs": bool(has_inputs),
        "applier_deletions_aware": ("deletions.json" in applier_text and "DELETIONS_FILENAME" in applier_text),
        "workflow_sha256": sha256_file(wf_path) if wf_path.is_file() else None,
        "applier_sha256": sha256_file(applier_path) if applier_path.is_file() else None,
    }

    # 4. Marker files + labels.
    labels = manifest.get("labels", {})
    marker_present = {r: (r in records) for r in MARKER_FILES}
    marker_partial_labelled = {r: ("PARTIAL" in labels.get(r, "") or "UNRECOVERED" in labels.get(r, "")) for r in MARKER_FILES}
    if not all(marker_present.values()):
        problems.append("not all 4 marker files overridden: %s" % marker_present)
    if not all(marker_partial_labelled.values()):
        problems.append("marker files missing PARTIAL/UNRECOVERED labels: %s" % marker_partial_labelled)
    checks["marker_files"] = {
        "present": marker_present,
        "partial_labelled": marker_partial_labelled,
        "remaining_markers": {
            r: sum(disk_payload[r].read_text(encoding="utf-8").count(t) for t in MARKER_TOKENS)
            for r in MARKER_FILES if r in disk_payload
        },
    }

    # 5. Simulated effective tree hard-marker / shader-token scan.
    eff_cs = {}
    for p in pristine.rglob("*.cs"):
        rel = p.relative_to(pristine).as_posix()
        if rel.startswith("Assets/") or rel.startswith("Packages/") or rel.startswith("ProjectSettings/"):
            if rel not in deletions:
                eff_cs[rel] = p
    for rel, p in disk_payload.items():
        if rel.endswith(".cs"):
            eff_cs[rel] = p
        elif rel in eff_cs:
            del eff_cs[rel]
    hard_hits = {}
    marker_totals = 0
    for rel, p in eff_cs.items():
        text = p.read_text(encoding="utf-8", errors="replace")
        hits = HARD.findall(text)
        if hits:
            hard_hits[rel] = len(hits)
        marker_totals += sum(text.count(t) for t in MARKER_TOKENS)
    if hard_hits:
        problems.append("effective tree hard markers remain: %s" % hard_hits)
    shader_token_hits = {}
    eff_shaders = set()
    for base in (pristine,):
        for p in base.rglob("*.shader"):
            rel = p.relative_to(base).as_posix()
            if rel not in deletions:
                eff_shaders.add(rel)
    for rel in list(eff_shaders):
        if rel in disk_payload:
            eff_shaders.discard(rel)
    for rel, p in disk_payload.items():
        if rel.endswith(".shader"):
            eff_shaders.add(rel)
    for rel in sorted(eff_shaders):
        p = disk_payload.get(rel) or (pristine / rel)
        if "DummyShaderTextExporter" in p.read_text(encoding="utf-8", errors="replace"):
            shader_token_hits[rel] = True
    if shader_token_hits:
        problems.append("DummyShaderTextExporter token remains in shaders: %s" % sorted(shader_token_hits))
    checks["effective_tree"] = {
        "cs_files": len(eff_cs),
        "hard_marker_files": len(hard_hits),
        "hard_markers": hard_hits,
        "decompiler_marker_tokens_total": marker_totals,
        "shader_files": len(eff_shaders),
        "dummy_shader_token_files": sorted(shader_token_hits),
    }

    # 6. Optional applied project dir + preflight JSON.
    applied_info = None
    if args.applied:
        applied = Path(args.applied).resolve()
        app_hard = {}
        for p in (applied / "Assets").rglob("*.cs"):
            text = p.read_text(encoding="utf-8", errors="replace")
            n = len(HARD.findall(text))
            if n:
                app_hard[p.relative_to(applied).as_posix()] = n
        app_dummy = []
        for p in (applied / "Assets").rglob("*.shader"):
            if "DummyShaderTextExporter" in p.read_text(encoding="utf-8", errors="replace"):
                app_dummy.append(p.relative_to(applied).as_posix())
        app_mismatch = []
        app_missing = []
        for rel, p in disk_payload.items():
            dst = applied / rel
            if not dst.is_file():
                app_missing.append(rel)
            elif sha256_file(dst) != sha256_file(p):
                app_mismatch.append(rel)
        deletions_still_present = [d for d in deletions if (applied / d).exists()]
        if app_hard:
            problems.append("applied project hard markers: %s" % app_hard)
        if app_dummy:
            problems.append("applied project dummy shader tokens: %s" % app_dummy)
        if app_missing or app_mismatch:
            problems.append("applied project payload mismatch/missing: %s %s" % (app_missing[:5], app_mismatch[:5]))
        if deletions_still_present:
            problems.append("applied project still has deleted paths: %s" % deletions_still_present)
        applied_info = {
            "dir": str(applied),
            "hard_marker_files": len(app_hard),
            "hard_markers": app_hard,
            "dummy_shader_token_files": app_dummy,
            "payload_missing": len(app_missing),
            "payload_mismatch": len(app_mismatch),
            "deletions_still_present": deletions_still_present,
        }
        checks["applied"] = applied_info

    preflight = None
    if args.preflight_json:
        pj = json.loads(Path(args.preflight_json).read_text(encoding="utf-8"))
        counts = pj.get("counts", {})
        preflight = {
            "counts": counts,
            "errors": pj.get("errors", []),
            "warnings": pj.get("warnings", []),
        }
        if counts.get("hard_marker_files") != 0 or counts.get("hard_marker_occurrences") != 0:
            problems.append("preflight hard markers remain: %s" % counts)
        if counts.get("dummy_shaders") != 0:
            problems.append("preflight dummy_shaders != 0: %s" % counts.get("dummy_shaders"))
        if preflight["errors"]:
            problems.append("preflight errors: %s" % preflight["errors"])
        if preflight["warnings"]:
            problems.append("preflight warnings: %s" % preflight["warnings"])
        checks["preflight"] = preflight

    doc = {
        "schema": "tam12-wave2-audit/1",
        "candidate": str(cand),
        "pristine": str(pristine),
        "overlay_revision": manifest.get("overlay_revision"),
        "export_run_id": manifest.get("export_run_id"),
        "summary": manifest.get("summary"),
        "checks": checks,
        "problems": problems,
        "ok": not problems,
    }
    text = json.dumps(doc, indent=2) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8", newline="\n")
    print(text)
    print("audit_candidate: %s problems=%d" % ("OK" if not problems else "FAILED", len(problems)))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
