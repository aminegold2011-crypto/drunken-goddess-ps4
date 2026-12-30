#!/usr/bin/env python3
"""Independent tam04 CI-integration + reference-integrity audit (helper agent-30).

This tool is a read-only auditor for the tam04 Unity project repair overlay
(`taming/project/` on branch `agent-56/tam04`).  It never modifies the overlay,
the DG repository or the CI repository.  Everything is materialised inside
`--workdir`.

What it checks:
  1. Overlay manifest integrity: path set == manifest set, bytes/sha256/action,
     copy-only text contract (allowed top-level dirs, forbidden extensions,
     NUL bytes, symlinks).
  2. Fresh end-to-end pipeline on two CI revisions:
       * declared baseline revision (default: 8a37e22)
       * current CI HEAD (default: the checked-out ci-repo HEAD, e.g. 4fcdb10)
     For each revision:
       prepare_project.py -> apply_taming_overlay.py -> validate_taming_project.py
       -> owner taming/tam04/verify_project.py
     and full-project reference integrity (meta GUIDs, YAML GUID references,
     scene m_Script resolution, local fileID resolution, EditorBuildSettings)
     for both the prepared baseline and the overlaid tree, plus a line diff of
     MassageRoom.unity.
  3. CI workflow audit of `.github/workflows/taming-ios.yml`: default
     EXPORT_RUN_ID / overlay_revision / OVERLAY_DIR / Library cache key versus
     the export run the overlay was built for, and whether `taming-overrides/`
     currently contains any overlay files.
  4. Simulation of the minimal current-CI compatibility delta: copy the overlay
     without any `.meta` whose base file is absent from the current prepared
     baseline (the 4fcdb10 `_PrivateImplementationDetails_.cs` drop), apply it
     to a fresh current-baseline copy, and re-run validate + owner verify.

Output: deterministic JSON evidence (`--json-out`) plus a short stdout summary.
Exit code 0 means the audit completed (findings are data, not a crash).
"""

import argparse
import collections
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile

SCHEMA = "taming.tam04.agent30.integration_audit/1"

BUILTIN_GUIDS = {
    "0000000000000000e000000000000000",  # Unity default resources
    "0000000000000000f000000000000000",  # Unity builtin extra
}
YAML_GUID_EXTS = {
    ".unity", ".prefab", ".asset", ".mat", ".controller", ".anim",
    ".overrideController", ".mask", ".physicMaterial", ".renderTexture",
    ".flare", ".cubemap", ".mixer", ".playable", ".signal", ".brush",
    ".spriteatlas", ".shadervariants", ".lighting", ".terrainlayer",
    ".guiskin", ".fontsettings",
}
LOCAL_REF_EXTS = {".unity", ".prefab", ".asset", ".mat", ".controller", ".anim"}
FORBIDDEN_EXTENSIONS = {
    ".dll", ".exe", ".so", ".dylib", ".a", ".lib", ".pdb", ".zip", ".ipa",
    ".7z", ".gz", ".tar", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tga",
    ".psd", ".exr", ".mp3", ".wav", ".ogg", ".wem", ".bnk", ".mp4", ".mov",
    ".webm", ".ttf", ".otf", ".woff", ".woff2", ".fbx", ".obj", ".blend",
    ".pak", ".ucas", ".utoc", ".aseprite",
}
ALLOWED_TOP = ("Assets", "Packages", "ProjectSettings")
IGNORED_ROOT_FILES = {"README.md", "manifest.json"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def run(cmd, cwd=None, timeout=900):
    proc = subprocess.run(
        [str(x) for x in cmd],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return {
        "cmd": [os.path.basename(str(cmd[0]))] + [str(x) for x in cmd[1:]],
        "rc": proc.returncode,
        "stdout_tail": proc.stdout.strip().splitlines()[-12:],
        "stderr_tail": proc.stderr.strip().splitlines()[-12:],
    }


def git_text(repo, args):
    proc = subprocess.run(
        ["git", "-C", str(repo)] + list(args),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), proc.stderr.strip()))
    return proc.stdout.strip()


def git_archive_extract(repo, ref, paths, dest):
    proc = subprocess.run(
        ["git", "-C", str(repo), "archive", "--format=tar", ref] + list(paths),
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError("git archive %s failed: %s" % (ref, proc.stderr.decode("utf-8", "replace")))
    os.makedirs(dest, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(proc.stdout), mode="r:") as tf:
        tf.extractall(dest, filter="data")


def link_or_copy(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def clone_project(src, dst):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst, copy_function=link_or_copy)


def walk_assets(project):
    """Return (all files, non-meta files, metas, dirs) as posix relative paths."""
    assets = os.path.join(project, "Assets")
    files, dirs = [], []
    for root, dnames, fnames in os.walk(assets):
        dnames.sort()
        for name in sorted(fnames):
            files.append(os.path.relpath(os.path.join(root, name), project).replace(os.sep, "/"))
        for name in sorted(dnames):
            dirs.append(os.path.relpath(os.path.join(root, name), project).replace(os.sep, "/"))
    metas = [f for f in files if f.endswith(".meta")]
    nonmeta = [f for f in files if not f.endswith(".meta")]
    return files, nonmeta, metas, dirs


def meta_guid_map(project, metas):
    out = {}
    dup = []
    for rel in metas:
        path = os.path.join(project, *rel.split("/"))
        text = open(path, encoding="utf-8", errors="replace").read()
        m = re.search(r"^guid:\s*([0-9a-fA-F]{32})\s*$", text, re.M)
        if not m:
            continue
        g = m.group(1).lower()
        if g in out:
            dup.append(g)
        out[g] = rel
    return out, sorted(set(dup))


def scan_reference_integrity(project):
    files, nonmeta, metas, dirs = walk_assets(project)
    meta_bases = {f[:-5] for f in metas}
    missing = [f for f in nonmeta if f not in meta_bases]
    nonmeta_set = set(nonmeta)
    dir_set = set(dirs)
    orphan_metas = [m for m in metas if m[:-5] not in nonmeta_set and m[:-5] not in dir_set]
    guid_map, dup_guids = meta_guid_map(project, metas)

    yaml_files_with_refs = 0
    guid_refs_total = 0
    guid_refs = collections.Counter()
    unresolved = collections.Counter()
    unresolved_examples = collections.defaultdict(list)
    mscript = collections.Counter()
    mscript_unresolved = []
    local_files = 0
    local_anchors = 0
    local_refs = 0
    dangling_local = collections.Counter()
    dangling_examples = collections.defaultdict(list)

    for rel in nonmeta:
        ext = os.path.splitext(rel)[1].lower()
        if ext not in YAML_GUID_EXTS:
            continue
        path = os.path.join(project, *rel.split("/"))
        text = open(path, encoding="utf-8", errors="replace").read()
        if "guid:" in text:
            yaml_files_with_refs += 1
            for m in re.finditer(r"guid:\s*([0-9a-fA-F]{32})", text):
                g = m.group(1).lower()
                guid_refs[g] += 1
                guid_refs_total += 1
                if g not in guid_map and g not in BUILTIN_GUIDS:
                    unresolved[g] += 1
                    if len(unresolved_examples[g]) < 5:
                        unresolved_examples[g].append(rel)
        if ext == ".unity":
            for m in re.finditer(
                    r"m_Script:\s*\{fileID:\s*(-?\d+)(?:,\s*guid:\s*([0-9a-fA-F]{32}))?(?:,\s*type:\s*\d+)?\}",
                    text):
                fid, g = m.group(1), (m.group(2) or "").lower()
                if g in guid_map:
                    target = guid_map[g]
                    if target.endswith(".dll.meta"):
                        mscript["dll"] += 1
                    elif target.endswith(".cs.meta"):
                        mscript["cs"] += 1
                    else:
                        mscript["other_meta"] += 1
                elif g in BUILTIN_GUIDS:
                    mscript["builtin"] += 1
                elif fid == "0" and not g:
                    mscript["fileID0"] += 1
                    mscript_unresolved.append({"file": rel, "fileID": fid, "guid": g})
                else:
                    mscript["unresolved"] += 1
                    mscript_unresolved.append({"file": rel, "fileID": fid, "guid": g})
        if ext in LOCAL_REF_EXTS and "--- !u!" in text:
            local_files += 1
            anchors = set(re.findall(r"(?m)^--- !u!\d+ &(-?\d+)", text))
            local_anchors += len(anchors)
            for m in re.finditer(r"\{fileID:\s*(-?\d+)([^}]*)\}", text):
                fid, rest = m.group(1), m.group(2)
                if "guid:" in rest or fid == "0":
                    continue
                local_refs += 1
                if fid not in anchors:
                    dangling_local[rel] += 1
                    if len(dangling_examples[rel]) < 3:
                        line_no = text.count("\n", 0, m.start()) + 1
                        dangling_examples[rel].append({
                            "line": line_no,
                            "fileID": fid,
                            "text": text.splitlines()[line_no - 1].strip()[:140],
                        })

    # EditorBuildSettings: paths, enabled flags, guid == scene .meta guid.
    ebs_path = os.path.join(project, "ProjectSettings", "EditorBuildSettings.asset")
    ebs_text = open(ebs_path, encoding="utf-8", errors="replace").read()
    ebs_entries = re.findall(
        r"(?m)^  - enabled: (\d+)\n    path: (Assets/[^\n]+\.unity)\n    guid: ([0-9a-f]{32})$",
        ebs_text)
    ebs_scenes = []
    for enabled, path, guid in ebs_entries:
        metapath = os.path.join(project, *(path + ".meta").split("/"))
        meta_guid = None
        if os.path.isfile(metapath):
            mm = re.search(r"^guid:\s*([0-9a-f]{32})\s*$",
                           open(metapath, encoding="utf-8", errors="replace").read(), re.M)
            meta_guid = mm.group(1) if mm else None
        ebs_scenes.append({
            "path": path,
            "enabled": enabled,
            "guid": guid,
            "meta_guid": meta_guid,
            "guid_matches_meta": guid == meta_guid,
        })

    return {
        "files_under_assets": len(files),
        "metas": len(metas),
        "nonmeta_files": len(nonmeta),
        "dirs": len(dirs),
        "dir_metas": sum(1 for d in dirs if d + ".meta" in meta_bases),
        "missing_meta_total": len(missing),
        "missing_meta_by_ext": dict(collections.Counter(
            os.path.splitext(f)[1] or "(none)" for f in missing)),
        "missing_meta_examples": missing[:10],
        "orphan_metas": orphan_metas,
        "meta_guids_distinct": len(guid_map),
        "duplicate_meta_guids": dup_guids,
        "yaml_files_with_guid_refs": yaml_files_with_refs,
        "guid_refs_total": guid_refs_total,
        "guid_refs_distinct": len(guid_refs),
        "non_builtin_unresolved_guids": {
            g: {"refs": n, "examples": unresolved_examples[g]}
            for g, n in sorted(unresolved.items())
        },
        "scene_m_script": dict(mscript),
        "scene_m_script_unresolved": mscript_unresolved,
        "local_ref_files": local_files,
        "local_ref_anchors": local_anchors,
        "local_refs_total": local_refs,
        "dangling_local_fileids": {
            f: {"refs": n, "examples": dangling_examples[f]}
            for f, n in sorted(dangling_local.items())
        },
        "editor_build_settings": {
            "scene_count": len(ebs_scenes),
            "all_enabled": all(e["enabled"] == "1" for e in ebs_scenes),
            "all_guid_match_meta": all(e["guid_matches_meta"] for e in ebs_scenes),
            "paths": [e["path"] for e in ebs_scenes],
            "entries": ebs_scenes,
        },
    }


def expected_scenes_from_prepare(prepare_py):
    text = open(prepare_py, encoding="utf-8", errors="replace").read()
    m = re.search(r"EXPECTED_SCENES\s*=\s*\((.*?)\)", text, re.S)
    if not m:
        return []
    return re.findall(r'"([^"]+)"', m.group(1))


def massage_room_diff(base_project, overlaid_project):
    rel = "Assets/Scenes/MassageRoom.unity"
    base_path = os.path.join(base_project, *rel.split("/"))
    ov_path = os.path.join(overlaid_project, *rel.split("/"))
    base_lines = open(base_path, encoding="utf-8", errors="replace").read().splitlines()
    ov_lines = open(ov_path, encoding="utf-8", errors="replace").read().splitlines()
    sm = difflib.SequenceMatcher(None, base_lines, ov_lines, autojunk=False)
    removed_lines, added_lines = [], []
    opcodes = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        opcodes.append({"tag": tag, "base_lines": [i1 + 1, i2], "overlay_lines": [j1 + 1, j2],
                        "removed": i2 - i1, "added": j2 - j1})
        removed_lines.extend(base_lines[i1:i2])
        added_lines.extend(ov_lines[j1:j2])
    removed_docs = [int(m.group(1)) for ln in removed_lines
                    for m in [re.match(r"^--- !u!114 &(\d+)$", ln)] if m]
    removed_component_refs = [int(m.group(1)) for ln in removed_lines
                              for m in [re.match(r"^  - component: \{fileID: (\d+)\}$", ln)] if m]
    added_nonempty = [ln for ln in added_lines if ln.strip()]
    return {
        "baseline_bytes": os.path.getsize(base_path),
        "overlay_bytes": os.path.getsize(ov_path),
        "baseline_sha256": sha256_file(base_path),
        "overlay_sha256": sha256_file(ov_path),
        "baseline_lines": len(base_lines),
        "overlay_lines": len(ov_lines),
        "baseline_docs": sum(1 for ln in base_lines if ln.startswith("--- !u!")),
        "overlay_docs": sum(1 for ln in ov_lines if ln.startswith("--- !u!")),
        "removed_lines": len(removed_lines),
        "added_lines": len(added_lines),
        "removed_doc_ids": sorted(removed_docs),
        "removed_component_ref_ids": sorted(removed_component_refs),
        "added_nonempty_lines": added_nonempty[:20],
        "only_deletions": len(added_lines) == 0,
        "opcodes": opcodes,
    }


def audit_overlay(overlay_dir, manifest_path, baseline_project):
    issues = []
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    entries = manifest.get("files", [])
    by_path = {}
    for e in entries:
        if e.get("path") in by_path:
            issues.append("duplicate manifest path: %s" % e.get("path"))
        by_path[e.get("path")] = e

    actual = []
    top_entries = sorted(os.listdir(overlay_dir))
    for top in top_entries:
        full = os.path.join(overlay_dir, top)
        if os.path.islink(full):
            issues.append("symlink at overlay top-level: %s" % top)
        if top in IGNORED_ROOT_FILES and os.path.isfile(full):
            continue
        if top not in ALLOWED_TOP:
            issues.append("unexpected top-level overlay entry: %s" % top)
            continue
        if not os.path.isdir(full):
            issues.append("top-level overlay entry is not a directory: %s" % top)
            continue
        for root, dirs, files in os.walk(full):
            for name in sorted(dirs):
                p = os.path.join(root, name)
                if os.path.islink(p):
                    issues.append("symlink inside overlay: %s" % os.path.relpath(p, overlay_dir))
            for name in sorted(files):
                p = os.path.join(root, name)
                if os.path.islink(p):
                    issues.append("symlink inside overlay: %s" % os.path.relpath(p, overlay_dir))
                actual.append(os.path.relpath(p, overlay_dir).replace(os.sep, "/"))

    actual_set = set(actual)
    if actual_set != set(by_path):
        issues.append("manifest path set != actual overlay files (missing=%s extra=%s)" % (
            sorted(set(by_path) - actual_set)[:10], sorted(actual_set - set(by_path))[:10]))

    base_assets = set()
    for root, dirs, files in os.walk(baseline_project):
        dirs.sort()
        for name in sorted(files):
            base_assets.add(os.path.relpath(os.path.join(root, name), baseline_project).replace(os.sep, "/"))
    bad_hash, bad_bytes, action_mismatch = [], [], []
    total_bytes = 0
    for rel in sorted(actual_set & set(by_path)):
        p = os.path.join(overlay_dir, *rel.split("/"))
        data = open(p, "rb").read()
        total_bytes += len(data)
        e = by_path[rel]
        if len(data) != e.get("bytes"):
            bad_bytes.append({"path": rel, "actual": len(data), "manifest": e.get("bytes")})
        if sha256_bytes(data) != e.get("sha256"):
            bad_hash.append(rel)
        ext = os.path.splitext(rel)[1].lower()
        if ext in FORBIDDEN_EXTENSIONS:
            issues.append("forbidden binary extension in overlay: %s" % rel)
        if b"\x00" in data[:8192]:
            issues.append("NUL bytes in overlay file: %s" % rel)
        exists_in_base = rel in base_assets
        want_replace = e.get("action") == "replace"
        if exists_in_base != want_replace:
            action_mismatch.append({
                "path": rel, "manifest_action": e.get("action"),
                "exists_in_prepared_baseline": exists_in_base,
            })
    if bad_hash:
        issues.append("sha256 mismatches: %s" % bad_hash[:10])
    if bad_bytes:
        issues.append("byte count mismatches: %s" % bad_bytes[:10])
    if action_mismatch:
        issues.append("action mismatches vs prepared baseline: %s" % action_mismatch[:10])

    return {
        "manifest_schema": manifest.get("schema"),
        "manifest_sha256": sha256_file(manifest_path),
        "manifest_file_count": manifest.get("file_count"),
        "manifest_total_bytes": manifest.get("total_bytes"),
        "actual_content_files": len(actual),
        "actual_total_bytes": total_bytes,
        "actions_manifest": dict(collections.Counter(e.get("action") for e in entries)),
        "actions_actual_vs_baseline": {
            "add": sum(1 for rel in actual_set if rel not in base_assets),
            "replace": sum(1 for rel in actual_set if rel in base_assets),
        },
        "manifest_matches_files": actual_set == set(by_path),
        "sha256_mismatches": bad_hash,
        "bytes_mismatches": bad_bytes,
        "action_mismatches": action_mismatch,
        "integrity_issues": issues,
        "issues_count": len(issues),
    }


def summarize_preflight(preflight_json):
    if not os.path.isfile(preflight_json):
        return {"parsed": False}
    data = json.load(open(preflight_json, encoding="utf-8"))
    counts = data.get("counts", {})
    keep = {}
    for key in ("all_cs", "scripts_cs", "firstpass_cs", "plugin_dlls", "plugin_metas",
                "missing_cs_meta", "manifest_dependencies", "hard_marker_files",
                "hard_marker_occurrences", "dummy_shaders", "dummy_class_cs", "zero_byte_cs",
                "unity_version"):
        if key in counts:
            val = counts[key]
            if key == "missing_cs_meta" and isinstance(val, list):
                val = len(val)
            if key == "hard_markers" and isinstance(val, dict):
                val = len(val)
            keep[key] = val
    return {
        "parsed": True,
        "counts": keep,
        "error_count": len(data.get("errors", [])),
        "warning_count": len(data.get("warnings", [])),
        "errors": data.get("errors", []),
        "warnings": data.get("warnings", []),
    }


def run_preflight(ci_dir, project, json_out):
    script = os.path.join(ci_dir, "scripts", "taming", "validate_taming_project.py")
    res = run([sys.executable, script, project, "--json-out", json_out], cwd=ci_dir)
    res["summary"] = summarize_preflight(json_out)
    return res


def run_owner_verify(owner_tools, project, overlay, json_out):
    script = os.path.join(owner_tools, "verify_project.py")
    res = run([sys.executable, script, project, "--overlay", overlay, "--json-out", json_out])
    summary = {"parsed": False}
    if os.path.isfile(json_out):
        data = json.load(open(json_out, encoding="utf-8"))
        stats = data.get("stats", {})
        summary = {
            "parsed": True,
            "ok": data.get("ok"),
            "failed_checks": stats.get("failed_checks"),
            "checks": stats.get("checks"),
            "cs_files": stats.get("cs_files"),
            "meta_files": stats.get("meta_files"),
            "missing_cs_meta": stats.get("missing_cs_meta"),
            "overlay_files_checked": stats.get("overlay_files_checked"),
            "massage_room_sha256": stats.get("massage_room_sha256"),
            "failures": data.get("failures", []),
        }
    res["summary"] = summary
    return res


def workflow_audit(ci_repo, owner_manifest):
    wf_rel = ".github/workflows/taming-ios.yml"
    wf_path = os.path.join(ci_repo, *wf_rel.split("/"))
    text = open(wf_path, encoding="utf-8", errors="replace").read()
    lines = text.splitlines()

    def input_default(name):
        for i, line in enumerate(lines):
            if re.match(r"^\s{6}%s:\s*$" % re.escape(name), line):
                for j in range(i + 1, min(i + 8, len(lines))):
                    m = re.match(r"^\s+default:\s*\"?([^\"\n]+)\"?\s*$", lines[j])
                    if m:
                        return m.group(1).strip(), j + 1
        return None, None

    def env_fallback(name):
        pat = re.compile(r"^\s+%s:\s*\$\{\{\s*inputs\.\w+\s*\|\|\s*'([^']+)'\s*\}\}\s*$" % re.escape(name))
        for i, line in enumerate(lines):
            m = pat.match(line)
            if m:
                return m.group(1), i + 1
        return None, None

    exp_input, exp_input_line = input_default("export_run_id")
    exp_env, exp_env_line = env_fallback("EXPORT_RUN_ID")
    rev_input, rev_input_line = input_default("overlay_revision")
    rev_env, rev_env_line = env_fallback("OVERLAY_REVISION")
    overlay_dir = None
    overlay_dir_line = None
    for i, line in enumerate(lines):
        m = re.match(r'^\s+OVERLAY_DIR:\s*"([^"]+)"\s*$', line)
        if m:
            overlay_dir, overlay_dir_line = m.group(1), i + 1
            break
    cache_key = None
    cache_key_line = None
    for i, line in enumerate(lines):
        if "key: Library-Taming-iOS" in line:
            cache_key, cache_key_line = line.strip(), i + 1
            break
    apply_step = "apply_taming_overlay.py" in text and "validate_taming_project.py" in text
    artifact_download = {
        "artifact_name_present": "name: taming-unity-export" in text,
        "run_id_expr": "${{ env.EXPORT_RUN_ID }}" in text,
        "prepare_path": "artifacts/taming-unity-export/taming-unity-export.zip" in text,
    }

    baseline = owner_manifest.get("baseline", {})
    baseline_text = str(baseline.get("export_artifact", ""))
    m_run = re.search(r"run\s+(\d+)", baseline_text)
    m_art = re.search(r"id\s+(\d+)", baseline_text)
    overlay_baseline_run = m_run.group(1) if m_run else None
    overlay_baseline_artifact = m_art.group(1) if m_art else None

    overlay_dir_abs = os.path.join(ci_repo, overlay_dir) if overlay_dir else None
    ci_overlay_files = []
    ci_overlay_content_files = []
    if overlay_dir_abs and os.path.isdir(overlay_dir_abs):
        for root, dirs, files in os.walk(overlay_dir_abs):
            for name in sorted(files):
                rel = os.path.relpath(os.path.join(root, name), overlay_dir_abs).replace(os.sep, "/")
                ci_overlay_files.append(rel)
                if rel not in IGNORED_ROOT_FILES:
                    ci_overlay_content_files.append(rel)

    return {
        "workflow_path": wf_rel,
        "workflow_sha256": sha256_file(wf_path),
        "inputs_export_run_id_default": exp_input,
        "inputs_export_run_id_default_line": exp_input_line,
        "env_export_run_id_fallback": exp_env,
        "env_export_run_id_fallback_line": exp_env_line,
        "inputs_overlay_revision_default": rev_input,
        "inputs_overlay_revision_default_line": rev_input_line,
        "env_overlay_revision_fallback": rev_env,
        "env_overlay_revision_fallback_line": rev_env_line,
        "overlay_dir": overlay_dir,
        "overlay_dir_line": overlay_dir_line,
        "library_cache_key": cache_key,
        "library_cache_key_line": cache_key_line,
        "has_apply_and_validate_steps": apply_step,
        "artifact_download": artifact_download,
        "overlay_baseline_run_id": overlay_baseline_run,
        "overlay_baseline_artifact_id": overlay_baseline_artifact,
        "workflow_default_matches_overlay_baseline_run": (
            overlay_baseline_run is not None
            and exp_input == overlay_baseline_run
            and exp_env == overlay_baseline_run
        ),
        "ci_overlay_dir_exists": bool(overlay_dir_abs and os.path.isdir(overlay_dir_abs)),
        "ci_overlay_files": ci_overlay_files,
        "ci_overlay_content_file_count": len(ci_overlay_content_files),
        "ci_overlay_populated": len(ci_overlay_content_files) > 0,
        "overlay_revision_default": rev_input,
        "overlay_revision_bumped_for_tam04": bool(rev_input and str(rev_input) != "1"),
    }


def copy_overlay_without(overlay_dir, dst_dir, exclude_paths):
    if os.path.exists(dst_dir):
        shutil.rmtree(dst_dir)
    exclude = set(exclude_paths)
    copied = []
    for root, dirs, files in os.walk(overlay_dir):
        dirs.sort()
        for name in sorted(files):
            src = os.path.join(root, name)
            rel = os.path.relpath(src, overlay_dir).replace(os.sep, "/")
            if rel in exclude:
                continue
            out = os.path.join(dst_dir, *rel.split("/"))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copy2(src, out)
            copied.append(rel)
    content = [r for r in copied if r not in IGNORED_ROOT_FILES]
    total_bytes = sum(os.path.getsize(os.path.join(dst_dir, *r.split("/"))) for r in content)
    return {
        "files_total_including_root": len(copied),
        "content_files": len(content),
        "content_bytes": total_bytes,
        "excluded": sorted(exclude),
        "content_sha256_manifest": sha256_bytes(
            ("\n".join("%s %s" % (r, sha256_file(os.path.join(dst_dir, *r.split("/"))))
                       for r in sorted(content)) + "\n").encode("utf-8")),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ci-repo", required=True, help="CI repo checkout (current main)")
    parser.add_argument("--export-zip", required=True,
                        help="new-export inner zip containing taming/ExportedProject/")
    parser.add_argument("--dg-repo", required=True, help="DG repo clone containing owner ref")
    parser.add_argument("--owner-ref", default="origin/agent-56/tam04")
    parser.add_argument("--ci-declared-ref", default="8a37e22")
    parser.add_argument("--workdir", required=True)
    parser.add_argument("--json-out", required=True)
    parser.add_argument("--skip-simulation", action="store_true")
    args = parser.parse_args(argv)

    ci_repo = os.path.abspath(args.ci_repo)
    dg_repo = os.path.abspath(args.dg_repo)
    workdir = os.path.abspath(args.workdir)
    os.makedirs(workdir, exist_ok=True)

    ci_head_commit = git_text(ci_repo, ["rev-parse", "HEAD"])
    ci_declared_commit = git_text(ci_repo, ["rev-parse", args.ci_declared_ref])
    owner_commit = git_text(dg_repo, ["rev-parse", args.owner_ref])
    export_zip = os.path.abspath(args.export_zip)
    export_zip_sha = sha256_file(export_zip)

    # Extract owner overlay + verifier and the declared CI revision into workdir.
    owner_dir = os.path.join(workdir, "owner")
    git_archive_extract(dg_repo, args.owner_ref, ["taming/project", "taming/tam04"], owner_dir)
    overlay_dir = os.path.join(owner_dir, "taming", "project")
    owner_tools = os.path.join(owner_dir, "taming", "tam04")
    manifest_path = os.path.join(overlay_dir, "manifest.json")
    owner_manifest = json.load(open(manifest_path, encoding="utf-8"))

    ci_declared_dir = os.path.join(workdir, "ci-declared-" + args.ci_declared_ref)
    git_archive_extract(ci_repo, args.ci_declared_ref,
                        ["scripts/taming", ".github/workflows"], ci_declared_dir)

    refs = [
        ("declared_" + args.ci_declared_ref, ci_declared_dir, ci_declared_commit),
    ]
    if ci_head_commit != ci_declared_commit:
        refs.append(("current_" + ci_head_commit[:8], ci_repo, ci_head_commit))

    ref_results = {}
    overlay_audit = None
    for label, ci_dir, commit in refs:
        short = commit[:8]
        proj = os.path.join(workdir, "proj-" + label)
        prepare_res = run([sys.executable,
                           os.path.join(ci_dir, "scripts", "taming", "prepare_project.py"),
                           export_zip, proj], cwd=ci_dir)
        if prepare_res["rc"] != 0:
            raise SystemExit("prepare_project failed on %s: %s" % (label, prepare_res))
        if overlay_audit is None:
            # Action add/replace is relative to the declared baseline.
            overlay_audit = audit_overlay(overlay_dir, manifest_path, proj)
        expected_scenes = expected_scenes_from_prepare(
            os.path.join(ci_dir, "scripts", "taming", "prepare_project.py"))
        baseline_integrity = scan_reference_integrity(proj)

        ov_proj = proj + "-ov"
        clone_project(proj, ov_proj)
        overlay_manifest_out = os.path.join(workdir, "overlay-applied-%s.json" % label)
        apply_res = run([sys.executable,
                         os.path.join(ci_dir, "scripts", "taming", "apply_taming_overlay.py"),
                         overlay_dir, ov_proj, "--manifest", overlay_manifest_out], cwd=ci_dir)
        applied_manifest = {}
        if os.path.isfile(overlay_manifest_out):
            am = json.load(open(overlay_manifest_out, encoding="utf-8"))
            applied_manifest = {
                "files": am.get("files"),
                "total_bytes": am.get("total_bytes"),
                "actions": dict(collections.Counter(x.get("action") for x in am.get("applied", []))),
                "manifest_sha256": sha256_file(overlay_manifest_out),
            }
        preflight_res = run_preflight(ci_dir, ov_proj,
                                      os.path.join(workdir, "preflight-%s.json" % label))
        verify_res = run_owner_verify(owner_tools, ov_proj, overlay_dir,
                                      os.path.join(workdir, "verify-%s.json" % label))
        overlay_integrity = scan_reference_integrity(ov_proj)
        if expected_scenes:
            overlay_integrity["editor_build_settings"]["expected_paths"] = expected_scenes
            overlay_integrity["editor_build_settings"]["order_matches_expected"] = (
                overlay_integrity["editor_build_settings"]["paths"] == expected_scenes)
        mroom_diff = massage_room_diff(proj, ov_proj)

        ref_results[label] = {
            "ci_dir": ci_dir,
            "ci_commit": commit,
            "prepare": prepare_res,
            "overlay_apply": apply_res,
            "applied_manifest_summary": applied_manifest,
            "preflight": preflight_res,
            "owner_verify": verify_res,
            "reference_integrity_baseline": baseline_integrity,
            "reference_integrity_overlaid": overlay_integrity,
            "massage_room_diff": mroom_diff,
        }

    wf = workflow_audit(ci_repo, owner_manifest)

    # Simulation: drop overlay .meta files whose base file does not exist in the
    # current prepared baseline (the CI-main _PrivateImplementationDetails_ drop).
    simulation = {"ran": False}
    current_label = None
    for label in ref_results:
        if label.startswith("current_"):
            current_label = label
    if current_label and not args.skip_simulation:
        cur = ref_results[current_label]
        cur_proj = os.path.join(workdir, "proj-" + current_label)
        _, cur_nonmeta, _, _ = walk_assets(cur_proj)
        cur_files = set(cur_nonmeta)
        overlay_files = []
        for root, dirs, files in os.walk(overlay_dir):
            for name in sorted(files):
                rel = os.path.relpath(os.path.join(root, name), overlay_dir).replace(os.sep, "/")
                if rel not in IGNORED_ROOT_FILES:
                    overlay_files.append(rel)
        orphan_candidates = [rel for rel in overlay_files
                             if rel.endswith(".meta") and rel[:-5] not in cur_files]
        fix_overlay = os.path.join(workdir, "overlay-current-ci-fix")
        copy_info = copy_overlay_without(overlay_dir, fix_overlay, orphan_candidates)
        fix_proj = cur_proj + "-fix"
        clone_project(cur_proj, fix_proj)
        fix_manifest_out = os.path.join(workdir, "overlay-applied-%s-fix.json" % current_label)
        fix_apply = run([sys.executable,
                         os.path.join(ci_repo, "scripts", "taming", "apply_taming_overlay.py"),
                         fix_overlay, fix_proj, "--manifest", fix_manifest_out], cwd=ci_repo)
        fix_preflight = run_preflight(ci_repo, fix_proj,
                                      os.path.join(workdir, "preflight-%s-fix.json" % current_label))
        fix_verify = run_owner_verify(owner_tools, fix_proj, fix_overlay,
                                      os.path.join(workdir, "verify-%s-fix.json" % current_label))
        fix_integrity = scan_reference_integrity(fix_proj)
        simulation = {
            "ran": True,
            "orphan_candidates": orphan_candidates,
            "overlay_copy": copy_info,
            "apply": fix_apply,
            "preflight": fix_preflight,
            "owner_verify": fix_verify,
            "reference_integrity": fix_integrity,
        }

    # Assemble findings from the measured facts.
    findings = []
    declared_label = "declared_" + args.ci_declared_ref
    declared = ref_results[declared_label]
    if overlay_audit["issues_count"]:
        findings.append({
            "id": "F-OVERLAY-INTEGRITY",
            "severity": "high",
            "title": "Overlay manifest/contract integrity issues",
            "evidence": overlay_audit["integrity_issues"],
        })
    if not declared["owner_verify"]["summary"].get("ok"):
        findings.append({
            "id": "F-DECLARED-VERIFY",
            "severity": "high",
            "title": "Owner verifier fails on declared CI baseline",
            "evidence": declared["owner_verify"]["summary"].get("failures"),
        })
    if current_label:
        cur = ref_results[current_label]
        cur_orphans = cur["reference_integrity_overlaid"]["orphan_metas"]
        if cur_orphans or cur["preflight"]["summary"].get("error_count", 0) > \
                declared["preflight"]["summary"].get("error_count", 0):
            findings.append({
                "id": "F-CURRENT-CI-ORPHAN-META",
                "severity": "high",
                "title": "Owner overlay adds orphan meta(s) on current CI main (%s)" % cur["ci_commit"][:8],
                "evidence": {
                    "orphan_metas_after_overlay": cur_orphans,
                    "declared_preflight_errors": declared["preflight"]["summary"].get("error_count"),
                    "current_preflight_errors": cur["preflight"]["summary"].get("error_count"),
                    "declared_preflight_warnings": declared["preflight"]["summary"].get("warning_count"),
                    "current_preflight_warnings": cur["preflight"]["summary"].get("warning_count"),
                    "current_preflight_error_messages": cur["preflight"]["summary"].get("errors"),
                    "owner_verify_failures_current": cur["owner_verify"]["summary"].get("failures"),
                    "simulated_fix_preflight": simulation.get("preflight", {}).get("summary"),
                    "simulated_fix_owner_verify_failures": simulation.get("owner_verify", {}).get("summary", {}).get("failures"),
                },
                "required_action": (
                    "Drop %s from taming/project (95 files, 927,541 B), regenerate manifest/README, "
                    "and make taming/tam04/verify_project.py accept the 4fcdb10 prepared baseline "
                    "(386 .cs, zero_byte=0, no _PrivateImplementationDetails_ .cs.meta); or pin CI "
                    "back to %s." % (cur_orphans, args.ci_declared_ref)
                ),
            })
        if not wf["workflow_default_matches_overlay_baseline_run"]:
            findings.append({
                "id": "F-CI-WORKFLOW-RUN-PIN",
                "severity": "high",
                "title": "CI taming-ios.yml default export run is not the export run the overlay was built for",
                "evidence": {
                    "workflow_input_default": wf["inputs_export_run_id_default"],
                    "workflow_env_fallback": wf["env_export_run_id_fallback"],
                    "overlay_baseline_run": wf["overlay_baseline_run_id"],
                    "overlay_baseline_artifact": wf["overlay_baseline_artifact_id"],
                    "lines": {
                        "input": wf["inputs_export_run_id_default_line"],
                        "env": wf["env_export_run_id_fallback_line"],
                    },
                },
                "required_action": (
                    "Update taming-ios.yml export_run_id default/fallback to %s before landing the "
                    "tam04 overlay; the overlay's MassageRoom.unity/68 .cs.meta set targets the new "
                    "real-script export, not the old Dummy-heavy run." % wf["overlay_baseline_run_id"]
                ),
            })
        if not wf["ci_overlay_populated"]:
            findings.append({
                "id": "F-CI-OVERLAY-NOT-LANDED",
                "severity": "medium",
                "title": "CI taming-overrides/ contains no overlay files yet",
                "evidence": {
                    "overlay_dir": wf["overlay_dir"],
                    "ci_overlay_files": wf["ci_overlay_files"],
                    "overlay_revision_default": wf["overlay_revision_default"],
                },
                "required_action": (
                    "Copy taming/project/{Assets,Packages,ProjectSettings} into CI taming-overrides/ "
                    "and bump overlay_revision default/fallback from %r to 2 when landing tam04."
                    % wf["overlay_revision_default"]
                ),
            })

    out = {
        "schema": SCHEMA,
        "task": "tam04",
        "agent": 30,
        "inputs": {
            "ci_repo_head": ci_head_commit,
            "ci_declared_ref": args.ci_declared_ref,
            "ci_declared_commit": ci_declared_commit,
            "owner_ref": args.owner_ref,
            "owner_commit": owner_commit,
            "export_zip_sha256": export_zip_sha,
            "export_zip_bytes": os.path.getsize(export_zip),
            "python": sys.version.split()[0],
        },
        "overlay": overlay_audit,
        "ci_refs": ref_results,
        "workflow_audit": wf,
        "current_ci_orphan_fix_simulation": simulation,
        "findings": findings,
        "summary": {
            "overlay_manifest_ok": overlay_audit["manifest_matches_files"]
            and not overlay_audit["sha256_mismatches"]
            and not overlay_audit["bytes_mismatches"]
            and not overlay_audit["action_mismatches"],
            "declared_ci_owner_verify_pass": bool(declared["owner_verify"]["summary"].get("ok")),
            "declared_ci_preflight_errors": declared["preflight"]["summary"].get("error_count"),
            "declared_ci_preflight_warnings": declared["preflight"]["summary"].get("warning_count"),
            "current_ci_owner_verify_pass": (
                bool(ref_results[current_label]["owner_verify"]["summary"].get("ok"))
                if current_label else None),
            "current_ci_preflight_errors": (
                ref_results[current_label]["preflight"]["summary"].get("error_count")
                if current_label else None),
            "current_ci_preflight_warnings": (
                ref_results[current_label]["preflight"]["summary"].get("warning_count")
                if current_label else None),
            "workflow_default_matches_overlay_baseline_run": wf[
                "workflow_default_matches_overlay_baseline_run"],
            "ci_overlay_populated": wf["ci_overlay_populated"],
            "findings_count": len(findings),
            "reference_integrity_after_overlay": {
                label: {
                    "non_builtin_unresolved_guids": ref_results[label][
                        "reference_integrity_overlaid"]["non_builtin_unresolved_guids"],
                    "scene_m_script": ref_results[label][
                        "reference_integrity_overlaid"]["scene_m_script"],
                    "orphan_metas": ref_results[label][
                        "reference_integrity_overlaid"]["orphan_metas"],
                    "missing_meta_total": ref_results[label][
                        "reference_integrity_overlaid"]["missing_meta_total"],
                    "dangling_local_fileids": ref_results[label][
                        "reference_integrity_overlaid"]["dangling_local_fileids"],
                    "editor_build_settings_ok": (
                        ref_results[label]["reference_integrity_overlaid"]["editor_build_settings"][
                            "all_enabled"]
                        and ref_results[label]["reference_integrity_overlaid"]["editor_build_settings"][
                            "all_guid_match_meta"]
                        and ref_results[label]["reference_integrity_overlaid"]["editor_build_settings"].get(
                            "order_matches_expected", True)),
                } for label in ref_results
            },
        },
    }

    os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
    with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(out, handle, indent=1, sort_keys=True)
        handle.write("\n")

    print("tam04 integration audit: schema=%s owner=%s ci_head=%s declared=%s" % (
        SCHEMA, owner_commit[:8], ci_head_commit[:8], ci_declared_commit[:8]))
    print("overlay: files=%d bytes=%d manifest_ok=%s issues=%d" % (
        overlay_audit["actual_content_files"], overlay_audit["actual_total_bytes"],
        out["summary"]["overlay_manifest_ok"], overlay_audit["issues_count"]))
    for label, res in ref_results.items():
        s = res["preflight"]["summary"]
        v = res["owner_verify"]["summary"]
        ri = res["reference_integrity_overlaid"]
        print("%s (%s): preflight errors=%s warnings=%s owner_verify_ok=%s failures=%s "
              "orphan_metas=%s unresolved_guids=%d scene_mscript=%s dangling=%d" % (
                  label, res["ci_commit"][:8], s.get("error_count"), s.get("warning_count"),
                  v.get("ok"), v.get("failures"), ri["orphan_metas"],
                  len(ri["non_builtin_unresolved_guids"]), ri["scene_m_script"],
                  sum(x["refs"] for x in ri["dangling_local_fileids"].values())))
    print("workflow: export_run_id input=%s env=%s overlay_baseline_run=%s match=%s "
          "overlay_revision=%s overlay_populated=%s" % (
              wf["inputs_export_run_id_default"], wf["env_export_run_id_fallback"],
              wf["overlay_baseline_run_id"],
              wf["workflow_default_matches_overlay_baseline_run"],
              wf["overlay_revision_default"], wf["ci_overlay_populated"]))
    if simulation.get("ran"):
        print("simulation (current CI orphan-meta drop): excluded=%s preflight errors=%s warnings=%s "
              "owner_verify_failures=%s" % (
                  simulation["orphan_candidates"],
                  simulation["preflight"]["summary"].get("error_count"),
                  simulation["preflight"]["summary"].get("warning_count"),
                  simulation["owner_verify"]["summary"].get("failures")))
    print("findings: %d" % len(findings))
    for f in findings:
        print(" - [%s] %s: %s" % (f["severity"], f["id"], f["title"]))
    print("evidence: %s" % args.json_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
