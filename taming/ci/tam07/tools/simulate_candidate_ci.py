#!/usr/bin/env python3
"""Local simulation of the pre-Unity Taming iOS CI steps (tam07).

Runs the same sequence as the `taming-ios.yml` overlay/preflight steps against
a real AssetRipper export artifact, without Unity:

  1. prepare_project.py <export.zip> <project>
  2. apply_taming_overlay.py <overlay> <project> --manifest overlay-manifest.json
  3. verify_overlay.py (tam05 static verification, 15 checks)
  4. validate_taming_project.py <project> --json-out project-preflight.json

The overlay can be supplied as an already-assembled directory (`--overlay-dir`)
or assembled from the tam02/tam04/tam05 deliverables (`--tam02-overrides`,
`--tam04-project`, `--tam05-assets`): tam02/tam04 files are filtered for known
run-52770793666 defects, `apply_tam05.py --apply` is run on a staging copy of
the prepared project, and every file created/replaced by tam05 is added to the
overlay while the 6 removed stub files go into `overlay/deletions.json`.

Environment requirements: Python 3.9+ standard library, no Unity editor.
The export zip and tam05 overlay files are read-only inputs outside this repo.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

EXPECTED_BLOCKER_FILES = {
    "Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs",
    "Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs",
    "Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs",
}
EXCLUDE_TAM02 = {
    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs",
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
}
EXCLUDE_TAM04 = {
    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta",
    "Assets/Scenes/MassageRoom.unity",
}


def run(cmd, cwd=None, timeout=1800):
    started = time.time()
    proc = subprocess.run(
        [str(c) for c in cmd],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return {
        "cmd": [str(c) for c in cmd],
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "seconds": round(time.time() - started, 2),
    }


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def tree_digest(root):
    entries = []
    total = 0
    for base, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(base, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            size = os.path.getsize(path)
            total += size
            entries.append("%s\0%s\0%d\n" % (rel, sha256_file(path), size))
    payload = "".join(entries).encode("utf-8")
    return {
        "files": len(entries),
        "total_bytes": total,
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def load_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path, payload):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")


def copy_tree_filtered(src_root, overlay_root, allowed_tops, excluded, stats):
    for top in allowed_tops:
        top_dir = os.path.join(src_root, top)
        if not os.path.isdir(top_dir):
            continue
        for base, dirs, files in os.walk(top_dir):
            dirs.sort()
            for name in sorted(files):
                src = os.path.join(base, name)
                rel = os.path.relpath(src, src_root).replace(os.sep, "/")
                if rel in excluded:
                    stats["excluded_paths"].append(rel)
                    continue
                dst = os.path.join(overlay_root, *rel.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
                stats["copied"].append(rel)


def build_overlay_from_sources(args, raw_project, work_dir):
    overlay = os.path.join(work_dir, "overlay-prebuilt")
    os.makedirs(overlay, exist_ok=True)
    tam02 = {
        "root": os.path.abspath(args.tam02_overrides),
        "allowed": ["Assets"],
        "excluded": EXCLUDE_TAM02,
        "copied": [],
        "excluded_paths": [],
    }
    tam04 = {
        "root": os.path.abspath(args.tam04_project),
        "allowed": ["Assets", "Packages", "ProjectSettings"],
        "excluded": EXCLUDE_TAM04,
        "copied": [],
        "excluded_paths": [],
    }
    copy_tree_filtered(tam02["root"], overlay, tam02["allowed"], tam02["excluded"], tam02)
    copy_tree_filtered(tam04["root"], overlay, tam04["allowed"], tam04["excluded"], tam04)
    overlap = sorted(set(tam02["copied"]) & set(tam04["copied"]))
    if overlap:
        raise RuntimeError("tam02/tam04 overlay overlap: %s" % overlap)

    stage = os.path.join(work_dir, "stage")
    shutil.copytree(raw_project, stage)
    apply_stage = run([
        sys.executable, os.path.join(args.scripts_dir, "apply_taming_overlay.py"),
        overlay, stage, "--manifest", os.path.join(work_dir, "stage-overlay-manifest.json"),
    ])
    if apply_stage["returncode"] != 0:
        raise RuntimeError("stage overlay apply failed:\n%s\n%s" % (apply_stage["stdout"], apply_stage["stderr"]))
    stage_manifest = load_json(os.path.join(work_dir, "stage-overlay-manifest.json"))
    pre_state = {}
    for base, dirs, files in os.walk(stage):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(base, name)
            rel = os.path.relpath(path, stage).replace(os.sep, "/")
            pre_state[rel] = sha256_file(path)

    tam05_assets = os.path.abspath(args.tam05_assets)
    tam05_apply_json = os.path.join(work_dir, "tam05-apply.json")
    tam05 = run([
        sys.executable, os.path.join(tam05_assets, "apply_tam05.py"),
        "--project", stage,
        "--overlay-dir", os.path.join(tam05_assets, "overlay"),
        "--manifest", os.path.join(tam05_assets, "tam05_manifest.json"),
        "--apply", "--json-out", tam05_apply_json,
    ], cwd=work_dir)
    if tam05["returncode"] != 0:
        raise RuntimeError("tam05 apply failed:\n%s\n%s" % (tam05["stdout"], tam05["stderr"]))
    tam05_info = load_json(tam05_apply_json)
    if not tam05_info.get("applied") or tam05_info.get("conflicts"):
        raise RuntimeError("tam05 apply reported applied=%r conflicts=%r" % (
            tam05_info.get("applied"), tam05_info.get("conflicts")))

    # Everything tam05 created or changed (relative to the post-copy-overlay
    # state) goes into the pre-baked overlay.
    post_state = {}
    for base, dirs, files in os.walk(stage):
        dirs.sort()
        for name in sorted(files):
            stage_path = os.path.join(base, name)
            rel = os.path.relpath(stage_path, stage).replace(os.sep, "/")
            post_state[rel] = sha256_file(stage_path)
    changed_by_tam05 = sorted(rel for rel in post_state if rel in pre_state and post_state[rel] != pre_state[rel])
    new_by_tam05 = sorted(rel for rel in post_state if rel not in pre_state)
    removed = sorted(rel for rel in pre_state if rel not in post_state)
    for rel in new_by_tam05 + changed_by_tam05:
        stage_path = os.path.join(stage, *rel.split("/"))
        dst = os.path.join(overlay, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(stage_path, dst)
    tam05_manifest = load_json(os.path.join(tam05_assets, "tam05_manifest.json"))
    tam05_removed = sorted(item["target"] for item in tam05_manifest.get("removed_files", []))
    if removed != tam05_removed:
        raise RuntimeError("removed files mismatch: project=%s manifest=%s" % (removed, tam05_removed))
    overlay_paths = []
    for base, dirs, files in os.walk(overlay):
        dirs.sort()
        for name in files:
            overlay_paths.append(os.path.relpath(os.path.join(base, name), overlay).replace(os.sep, "/"))
    overlap_del = sorted(set(overlay_paths) & set(removed))
    if overlap_del:
        raise RuntimeError("overlay files also removed by tam05: %s" % overlap_del)
    # Keep a simple list format for compatibility; apply_taming_overlay.py accepts both.
    write_json(os.path.join(overlay, "deletions.json"), {"delete": removed})
    summary = {
        "tam02": {"copied": len(tam02["copied"]), "excluded": tam02["excluded_paths"]},
        "tam04": {"copied": len(tam04["copied"]), "excluded": tam04["excluded_paths"]},
        "stage_overlay_files": stage_manifest["files"],
        "tam05_planned": tam05_info.get("planned"),
        "tam05_result": tam05_info.get("result"),
        "tam05_changed_files": len(changed_by_tam05),
        "tam05_new_files": len(new_by_tam05),
        "tam05_removed_files": removed,
        "overlay": tree_digest(overlay),
    }
    return overlay, summary


def summarize_preflight(report, returncode):
    counts = report.get("counts", {})
    markers = counts.get("hard_markers", {})
    marker_files = sorted(markers.keys()) if isinstance(markers, dict) else []
    errors = report.get("errors", [])
    warnings = report.get("warnings", [])
    known_blocker = (
        returncode == 1
        and set(marker_files) == EXPECTED_BLOCKER_FILES
        and len(errors) == 1
        and str(errors[0]).startswith("4 C# file(s) contain unrecovered IL markers")
    )
    return {
        "returncode": returncode,
        "status": "PASS" if returncode == 0 else ("BLOCKED_KNOWN_4_IL_MARKERS" if known_blocker else "FAILED_UNEXPECTED"),
        "known_blocker": known_blocker,
        "counts": {
            "scripts_cs": counts.get("scripts_cs"),
            "firstpass_cs": counts.get("firstpass_cs"),
            "all_cs": counts.get("all_cs"),
            "hard_marker_files": counts.get("hard_marker_files", len(marker_files)),
            "hard_marker_occurrences": counts.get("hard_marker_occurrences"),
            "dummy_class_cs": counts.get("dummy_class_cs"),
            "zero_byte_cs": counts.get("zero_byte_cs"),
            "missing_cs_meta": len(counts.get("missing_cs_meta", [])),
            "dummy_shaders": counts.get("dummy_shaders"),
        },
        "hard_marker_files": marker_files,
        "hard_markers": markers,
        "errors": errors,
        "warnings": warnings,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--scripts-dir", required=True, help="MDRG scripts/taming directory containing candidate apply_taming_overlay.py")
    parser.add_argument("--export-zip", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--tam05-assets", required=True, help="tam05 assets dir (apply_tam05.py, verify_overlay.py, overlay/, tam05_manifest.json)")
    parser.add_argument("--overlay-dir", default=None, help="pre-assembled overlay dir (skips building from tam02/tam04/tam05)")
    parser.add_argument("--tam02-overrides", default=None, help="tam02 taming/overrides dir for building the overlay")
    parser.add_argument("--tam04-project", default=None, help="tam04 taming/project dir for building the overlay")
    parser.add_argument("--require-preflight-pass", action="store_true", help="fail unless validate_taming_project.py exits 0")
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)

    work_dir = os.path.abspath(args.work_dir)
    if os.path.isdir(work_dir):
        shutil.rmtree(work_dir)
    os.makedirs(work_dir)
    summary = {"schema": "tam07-ci-sim/1", "work_dir": work_dir, "steps": {}}

    raw_project = os.path.join(work_dir, "raw")
    prepare = run([
        sys.executable, os.path.join(args.scripts_dir, "prepare_project.py"),
        args.export_zip, raw_project,
    ], cwd=work_dir)
    summary["steps"]["prepare"] = {
        "returncode": prepare["returncode"],
        "seconds": prepare["seconds"],
        "tail": prepare["stdout"].strip().splitlines()[-2:],
        "stderr": prepare["stderr"].strip()[-1000:],
    }
    if prepare["returncode"] != 0:
        summary["ok"] = False
        summary["error"] = "prepare_project failed"
        write_json(args.json_out or os.path.join(work_dir, "sim-summary.json"), summary)
        print(json.dumps(summary, indent=2))
        return 1

    if args.overlay_dir:
        overlay = os.path.abspath(args.overlay_dir)
        if not os.path.isdir(overlay):
            raise SystemExit("overlay dir not found: " + overlay)
        summary["steps"]["overlay_source"] = {"mode": "prebuilt", "dir": overlay, "tree": tree_digest(overlay)}
    else:
        if not (args.tam02_overrides and args.tam04_project):
            raise SystemExit("provide --overlay-dir or both --tam02-overrides and --tam04-project")
        overlay, build_summary = build_overlay_from_sources(args, raw_project, work_dir)
        summary["steps"]["overlay_build"] = build_summary
        summary["steps"]["overlay_source"] = {"mode": "built_from_sources", "dir": overlay, "tree": build_summary["overlay"]}

    final_project = os.path.join(work_dir, "final")
    shutil.copytree(raw_project, final_project)
    apply1 = run([
        sys.executable, os.path.join(args.scripts_dir, "apply_taming_overlay.py"),
        overlay, final_project, "--manifest", os.path.join(work_dir, "overlay-manifest.json"),
    ], cwd=work_dir)
    manifest_path = os.path.join(work_dir, "overlay-manifest.json")
    apply1_info = load_json(manifest_path) if os.path.isfile(manifest_path) else {}
    summary["steps"]["apply_overlay"] = {
        "returncode": apply1["returncode"],
        "seconds": apply1["seconds"],
        "tail": apply1["stdout"].strip().splitlines()[-3:],
        "stderr": apply1["stderr"].strip()[-1000:],
        "files": apply1_info.get("files"),
        "total_bytes": apply1_info.get("total_bytes"),
        "deletions_requested": apply1_info.get("deletions_requested"),
        "deleted": apply1_info.get("deleted"),
        "already_missing": apply1_info.get("already_missing"),
        "deleted_paths": [d["path"] for d in apply1_info.get("deletions", []) if d.get("action") == "delete"],
    }
    apply2 = run([
        sys.executable, os.path.join(args.scripts_dir, "apply_taming_overlay.py"),
        overlay, final_project, "--manifest", os.path.join(work_dir, "overlay-manifest-second.json"),
    ], cwd=work_dir)
    apply2_path = os.path.join(work_dir, "overlay-manifest-second.json")
    apply2_info = load_json(apply2_path) if os.path.isfile(apply2_path) else {}
    summary["steps"]["apply_overlay_second"] = {
        "returncode": apply2["returncode"],
        "deleted": apply2_info.get("deleted"),
        "already_missing": apply2_info.get("already_missing"),
    }

    tam05_assets = os.path.abspath(args.tam05_assets)
    verify_path = os.path.join(work_dir, "verify-overlay.json")
    verify = run([
        sys.executable, os.path.join(tam05_assets, "verify_overlay.py"),
        "--project", final_project,
        "--overlay-dir", os.path.join(tam05_assets, "overlay"),
        "--manifest", os.path.join(tam05_assets, "tam05_manifest.json"),
        "--json-out", verify_path,
    ], cwd=work_dir)
    verify_info = load_json(verify_path) if os.path.isfile(verify_path) else {}
    checks = verify_info.get("checks", [])
    summary["steps"]["verify_overlay"] = {
        "returncode": verify["returncode"],
        "seconds": verify["seconds"],
        "ok": verify_info.get("ok"),
        "passed_checks": sum(1 for c in checks if c.get("ok")),
        "total_checks": len(checks),
        "failed_checks": [c.get("name") for c in checks if not c.get("ok")],
        "guid_mode": verify_info.get("guid_mode"),
        "counts": verify_info.get("counts"),
        "tail": verify["stdout"].strip().splitlines()[-1:],
    }

    preflight_path = os.path.join(work_dir, "project-preflight.json")
    preflight = run([
        sys.executable, os.path.join(args.scripts_dir, "validate_taming_project.py"),
        final_project, "--json-out", preflight_path,
    ], cwd=work_dir)
    preflight_info = load_json(preflight_path) if os.path.isfile(preflight_path) else {}
    pf = summarize_preflight(preflight_info, preflight["returncode"])
    summary["steps"]["preflight"] = pf

    checks_ok = (
        apply1["returncode"] == 0
        and apply2["returncode"] == 0
        and summary["steps"]["apply_overlay"]["deleted"] == apply1_info.get("deletions_requested")
        and (apply1_info.get("deletions_requested") or 0) > 0
        and summary["steps"]["apply_overlay_second"]["deleted"] == 0
        and verify["returncode"] == 0
        and verify_info.get("ok") is True
        and len(checks) > 0
        and all(c.get("ok") for c in checks)
    )
    preflight_ok = pf["returncode"] == 0 or (pf["known_blocker"] and not args.require_preflight_pass)
    summary["ok"] = bool(checks_ok and preflight_ok)
    summary["preflight_gate"] = "PASS" if pf["returncode"] == 0 else (
        "KNOWN_BLOCKER_4_IL_MARKER_FILES" if pf["known_blocker"] else "FAILED_UNEXPECTED"
    )
    out_path = args.json_out or os.path.join(work_dir, "sim-summary.json")
    write_json(out_path, summary)
    print("apply: rc=%s files=%s deletions=%s deleted=%s already_missing=%s" % (
        apply1["returncode"], summary["steps"]["apply_overlay"]["files"],
        summary["steps"]["apply_overlay"]["deletions_requested"],
        summary["steps"]["apply_overlay"]["deleted"],
        summary["steps"]["apply_overlay"]["already_missing"]))
    print("apply(second): deleted=%s already_missing=%s" % (
        summary["steps"]["apply_overlay_second"]["deleted"],
        summary["steps"]["apply_overlay_second"]["already_missing"]))
    print("verify_overlay: ok=%s checks=%s/%s guid_mode=%s" % (
        verify_info.get("ok"), summary["steps"]["verify_overlay"]["passed_checks"],
        summary["steps"]["verify_overlay"]["total_checks"], verify_info.get("guid_mode")))
    print("preflight: gate=%s hard_marker_files=%s errors=%s" % (
        summary["preflight_gate"], pf["counts"]["hard_marker_files"], pf["errors"]))
    print("SIMULATION: %s (%s)" % ("PASS" if summary["ok"] else "FAIL", out_path))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
