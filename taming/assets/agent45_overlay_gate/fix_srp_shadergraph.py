#!/usr/bin/env python3
"""Post-overlay TMP SRP ShaderGraph migration for the Taming Unity project.

The AssetRipper export writes the 3 TextMeshPro SRP shaders as
`Assets/Shader/TextMeshPro_SRP_*.shader` DummyShaderTextExporter stubs (ShaderLab
text, imported with fileID 4800000).  The real upstream assets are ShaderGraph
files (`*.shadergraph`, recovered from the game bundles at original names
`TMP_SDF-URP Lit.shadergraph`, `TMP_SDF-HDRP LIT.shadergraph`,
`TMP_SDF-HDRP UNLIT.shadergraph`).  A material referencing a `.shadergraph` must
use the ShaderGraph main-object fileID `-6465566751694194690` instead of
4800000.

The CI overlay (`scripts/taming/apply_taming_overlay.py`) only copies/adds
files and cannot delete.  Applying an overlay that adds the `.shadergraph` +
`.shadergraph.meta` assets on top of a fresh export therefore leaves the stub
`.shader` + `.shader.meta` behind:

  * old export (run 52746669712): if the overlay reuses the exported stub GUID
    for the graph meta, both `X.shader.meta` and `X.shadergraph.meta` declare
    the same GUID -> duplicate GUID conflict.
  * new export (run 52768422933): exported stub GUIDs were re-randomized, so a
    graph meta copied from the old export has a different GUID; materials that
    still point at the stub GUID stay bound to the dummy stub, and dummy stubs
    remain in the project.

This script performs the export-independent migration in place (or dry-run):

  1. Locate the stub `.shader` for each `.shadergraph` either as the same
     basename sibling (`X.shadergraph` / `X.shader`, the flattened AssetRipper
     naming) or by matching the generated ShaderGraph shader name
     (`m_Path + "/" + graph filename`) against the stub's `Shader "..."` header
     (original TMP names such as `TMP_SDF-URP Lit.shadergraph`).  Delete the
     DummyShaderTextExporter stub + its `.meta` (refuses non-dummy files unless
     `--force`).
  2. Rewrite every material `m_Shader` that references either the deleted stub
     GUID or the graph GUID so it becomes
     `{fileID: -6465566751694194690, guid: <graph guid>, type: 3}`.
  3. Report graph shader-name contract mismatches (flattened graph filenames
     produce `TextMeshPro/SRP/TextMeshPro_SRP_...` instead of the recovered stub
     name `TextMeshPro/SRP/TMP_SDF-...`), current/post-migration duplicate GUIDs
     and leftover references to a deleted stub GUID elsewhere.

Usage:
  fix_srp_shadergraph.py --project <UnityProject> [--check | --apply]
                         [--json out.json] [--expect-graphs N]
                         [--force] [--quiet]

Exit codes: 0 = clean (--check) / applied (--apply); 1 = changes needed
(--check), validation failure, or --expect-graphs mismatch; 2 = usage / fatal
input error.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

SCHEMA = "taming-tam05-agent45-srp-migration/1"
SHADERGRAPH_FID = -6465566751694194690
SHADER_FID = 4800000
META_GUID_RE = re.compile(r"^guid:\s*([0-9a-f]{32})\s*$", re.M)
MAT_SHADER_RE = re.compile(
    r"^([ \t]*m_Shader:[ \t]*)\{fileID:\s*(-?\d+)(?:,\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(-?\d+))?\s*\}",
    re.M,
)
SHADER_NAME_RE = re.compile(r'^[ \t]*Shader[ \t]+"([^"]+)"', re.M)
# Exact stub marker line; reconstructed shaders may mention the exporter in prose.
DUMMY_MARKER_RE = re.compile(r"^[ \t]*//DummyShaderTextExporter[ \t]*\r?$", re.M)
SCAN_EXTENSIONS = (".mat", ".unity", ".prefab", ".asset", ".shadervariants",
                   ".renderTexture", ".flare", ".guiskin", ".fontsettings")


class MigrationError(RuntimeError):
    pass


def rel_posix(path: str, root: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def read_guid(meta_path: str):
    with open(meta_path, "rb") as handle:
        raw = handle.read()
    m = META_GUID_RE.search(raw.decode("utf-8", errors="replace"))
    return m.group(1) if m else None


def read_text_file(path: str):
    with open(path, "rb") as handle:
        raw = handle.read()
    if b"\x00" in raw[:4096]:
        return None
    return raw


def parse_shader_name(path: str):
    raw = read_text_file(path)
    if raw is None:
        return None
    m = SHADER_NAME_RE.search(raw.decode("utf-8", errors="replace"))
    return m.group(1) if m else None


def parse_graph_generated_name(graph_path: str):
    """Return (generated_shader_name, graph_path_or_error).

    ShaderGraphImporter builds the primary shader name as
    `GraphData.m_Path + "/" + Path.GetFileNameWithoutExtension(assetPath)`
    (Generator.cs in com.unity.shadergraph).
    """
    raw = read_text_file(graph_path)
    if raw is None:
        return None, "binary or unreadable shadergraph"
    text = raw.decode("utf-8", errors="replace").lstrip("\ufeff \t\r\n")
    try:
        graph_data, _end = json.JSONDecoder().raw_decode(text)
    except ValueError as exc:
        return None, "invalid GraphData JSON: %s" % exc
    if not isinstance(graph_data, dict) or graph_data.get("m_Type") != "UnityEditor.ShaderGraph.GraphData":
        return None, "first JSON document is not GraphData"
    path = graph_data.get("m_Path")
    if not isinstance(path, str):
        return None, "GraphData m_Path missing"
    base = os.path.splitext(os.path.basename(graph_path))[0]
    generated = path.rstrip("/") + "/" + base if path.strip("/") else base
    return generated, None


def scan_meta_entries(project: str):
    """Return sorted list of (asset_rel, guid) pairs for live .meta files."""
    entries = []
    for top in ("Assets", "Packages"):
        base = os.path.join(project, top)
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            dirs.sort()
            for name in sorted(files):
                if not name.endswith(".meta"):
                    continue
                path = os.path.join(root, name)
                if not os.path.exists(path[:-5]):
                    continue
                guid = read_guid(path)
                if not guid:
                    continue
                entries.append((rel_posix(path[:-5], project), guid))
    entries.sort()
    return entries


def duplicate_guid_groups(meta_entries, excluded_assets=()):
    excluded = set(excluded_assets)
    by_guid = collections.defaultdict(list)
    for rel, guid in meta_entries:
        if rel in excluded:
            continue
        by_guid[guid].append(rel)
    out = []
    for guid, rels in sorted(by_guid.items()):
        rels = sorted(set(rels))
        if len(rels) > 1:
            out.append({"guid": guid, "assets": rels})
    return out


def scan_shaders(project: str):
    shaders = []
    assets = os.path.join(project, "Assets")
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(".shader"):
                continue
            path = os.path.join(root, name)
            raw = read_text_file(path)
            text = raw.decode("utf-8", errors="replace") if raw is not None else ""
            shaders.append({
                "rel": rel_posix(path, project),
                "path": path,
                "shader_name": parse_shader_name(path),
                "dummy": bool(DUMMY_MARKER_RE.search(text)),
            })
    shaders.sort(key=lambda item: item["rel"])
    return shaders


def plan_migration(project: str, force: bool = False):
    project = os.path.abspath(project)
    assets = os.path.join(project, "Assets")
    if not os.path.isdir(assets):
        raise MigrationError("Assets directory missing: " + project)
    meta_entries = scan_meta_entries(project)
    all_shaders = scan_shaders(project)
    shader_by_name = collections.defaultdict(list)
    shader_by_rel = {}
    for item in all_shaders:
        shader_by_rel[item["rel"]] = item
        if item["shader_name"]:
            shader_by_name[item["shader_name"]].append(item)

    graph_files = []
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if name.endswith(".shadergraph"):
                graph_files.append(os.path.join(root, name))
    graph_files.sort()

    plan = {
        "schema": SCHEMA,
        "project": project,
        "graphs": [],
        "deletions": [],
        "material_rewrites": [],
        "errors": [],
        "warnings": [],
        "current_duplicate_guids": duplicate_guid_groups(meta_entries),
        "leftover_stub_refs": [],
        "remaining_duplicate_guids": [],
    }

    graphs_by_guid = {}
    deleted_guids = {}
    assigned_stubs = {}
    for graph_path in graph_files:
        meta_path = graph_path + ".meta"
        graph_rel = rel_posix(graph_path, project)
        graph_guid = read_guid(meta_path) if os.path.isfile(meta_path) else None
        base = graph_path[:-len(".shadergraph")]
        sibling_stub = base + ".shader"
        generated_name, graph_error = parse_graph_generated_name(graph_path)
        entry = {
            "shadergraph": graph_rel,
            "graph_guid": graph_guid,
            "generated_shader_name": generated_name,
            "stub_shader": None,
            "stub_shader_name": None,
            "stub_guid": None,
            "shader_name_matches_stub": None,
        }
        plan["graphs"].append(entry)
        if graph_error:
            plan["errors"].append({
                "code": "ERR_GRAPH_INVALID_SHADERGRAPH",
                "path": graph_rel,
                "detail": graph_error,
            })
        if graph_guid is None:
            plan["errors"].append({
                "code": "ERR_GRAPH_META_MISSING_OR_NO_GUID",
                "path": graph_rel,
            })
            continue
        if graph_guid in graphs_by_guid:
            plan["errors"].append({
                "code": "ERR_GRAPH_GUID_DUPLICATE",
                "path": graph_rel, "guid": graph_guid,
                "other": graphs_by_guid[graph_guid],
            })
        graphs_by_guid[graph_guid] = graph_rel

        # Locate the AssetRipper stub:
        #   (a) same-basename sibling .shader; or
        #   (b) any .shader whose Shader "..." header equals the graph's
        #       generated name (original TMP filename, flattened stub filename).
        stub = None
        if os.path.isfile(sibling_stub):
            stub = shader_by_rel.get(rel_posix(sibling_stub, project))
        if stub is None and generated_name:
            candidates = [
                s for s in shader_by_name.get(generated_name, [])
                if s["rel"] not in assigned_stubs
            ]
            dummy_candidates = [s for s in candidates if s["dummy"]]
            if len(dummy_candidates) == 1:
                stub = dummy_candidates[0]
            elif len(candidates) == 1:
                stub = candidates[0]
            elif len(candidates) > 1:
                plan["errors"].append({
                    "code": "ERR_MULTIPLE_STUB_CANDIDATES",
                    "path": graph_rel,
                    "shader_name": generated_name,
                    "candidates": sorted(s["rel"] for s in candidates),
                })

        sibling_meta = sibling_stub + ".meta"
        if stub is None and os.path.isfile(sibling_meta):
            # Orphan meta next to the graph path (stub .shader already gone).
            stub_rel_guess = rel_posix(sibling_stub, project)
            stub_guid = read_guid(sibling_meta)
            entry["stub_shader"] = stub_rel_guess
            entry["stub_guid"] = stub_guid
            plan["deletions"].append(stub_rel_guess + ".meta")
            if stub_guid:
                deleted_guids[stub_guid] = graph_guid
            plan["warnings"].append({
                "code": "WARN_ORPHAN_STUB_META_DELETED",
                "path": stub_rel_guess + ".meta",
                "guid": stub_guid,
            })
            continue

        if stub is not None:
            stub_rel = stub["rel"]
            stub_path = stub["path"]
            stub_meta = stub_path + ".meta"
            entry["stub_shader"] = stub_rel
            entry["stub_shader_name"] = stub["shader_name"]
            entry["shader_name_matches_stub"] = bool(
                generated_name and stub["shader_name"] == generated_name)
            if stub_rel in assigned_stubs:
                plan["errors"].append({
                    "code": "ERR_STUB_SHARED_BY_GRAPHS",
                    "path": graph_rel,
                    "stub": stub_rel,
                    "other_graph": assigned_stubs[stub_rel],
                })
            assigned_stubs[stub_rel] = graph_rel
            stub_guid = read_guid(stub_meta) if os.path.isfile(stub_meta) else None
            entry["stub_guid"] = stub_guid
            if not entry["shader_name_matches_stub"]:
                plan["warnings"].append({
                    "code": "WARN_GRAPH_SHADER_NAME_MISMATCH",
                    "path": graph_rel,
                    "generated_shader_name": generated_name,
                    "stub_shader_name": stub["shader_name"],
                    "note": "ShaderGraphImporter names the shader m_Path + '/' + graph filename; "
                            "rename the graph to the recovered original filename so the generated "
                            "shader name equals the exported stub Shader name",
                })
            if not stub["dummy"]:
                if not force:
                    plan["errors"].append({
                        "code": "ERR_STUB_NOT_DUMMY_REFUSING_DELETE",
                        "path": stub_rel,
                    })
                else:
                    plan["warnings"].append({
                        "code": "WARN_FORCE_DELETING_NON_DUMMY",
                        "path": stub_rel,
                    })
                    plan["deletions"].append(stub_rel)
                    if os.path.isfile(stub_meta):
                        plan["deletions"].append(stub_rel + ".meta")
            else:
                plan["deletions"].append(stub_rel)
                if os.path.isfile(stub_meta):
                    plan["deletions"].append(stub_rel + ".meta")
            if stub_guid:
                deleted_guids[stub_guid] = graph_guid

    # Also catch an orphan .shader.meta elsewhere (its .shader was already
    # removed, e.g. by an earlier owner applier) whose GUID equals a graph GUID.
    # It is inert for Unity, but deleting it keeps the tree and duplicate-GUID
    # audit unambiguous.
    planned_deletions = set(plan["deletions"])
    for top in ("Assets", "Packages"):
        base = os.path.join(project, top)
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            dirs.sort()
            for name in sorted(files):
                if not name.endswith(".shader.meta"):
                    continue
                meta_path = os.path.join(root, name)
                if os.path.exists(meta_path[:-5]):
                    continue
                rel_meta = rel_posix(meta_path, project)
                if rel_meta in planned_deletions:
                    continue
                guid = read_guid(meta_path)
                if guid in graphs_by_guid:
                    plan["deletions"].append(rel_meta)
                    planned_deletions.add(rel_meta)
                    plan["warnings"].append({
                        "code": "WARN_ORPHAN_STUB_META_DELETED",
                        "path": rel_meta,
                        "guid": guid,
                    })

    # Scan materials for m_Shader references to graph GUIDs or deleted stub GUIDs.
    rewrite_by_file = {}
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(".mat"):
                continue
            path = os.path.join(root, name)
            raw = read_text_file(path)
            if raw is None:
                continue
            text = raw.decode("utf-8", errors="replace")
            mm = MAT_SHADER_RE.search(text)
            if not mm:
                continue
            fid, guid = int(mm.group(2)), mm.group(3)
            target_guid = None
            reason = None
            if guid in graphs_by_guid and fid != SHADERGRAPH_FID:
                target_guid = guid
                reason = "graph_ref_wrong_fileid"
            elif guid in deleted_guids and deleted_guids[guid] != guid:
                target_guid = deleted_guids[guid]
                reason = "stub_guid_to_graph_guid"
            elif guid in deleted_guids and deleted_guids[guid] == guid and fid != SHADERGRAPH_FID:
                target_guid = guid
                reason = "same_guid_wrong_fileid"
            if target_guid is not None:
                new_ref = "{fileID: %d, guid: %s, type: 3}" % (
                    SHADERGRAPH_FID, target_guid)
                new_text = (text[:mm.start()]
                            + mm.group(1) + new_ref
                            + text[mm.end():])
                plan["material_rewrites"].append({
                    "path": rel_posix(path, project),
                    "reason": reason,
                    "old_fileID": fid,
                    "old_guid": guid,
                    "new_fileID": SHADERGRAPH_FID,
                    "new_guid": target_guid,
                })
                rewrite_by_file[path] = (raw, new_text)

    # Simulate post-migration GUID table (deleted stub assets removed).
    plan["remaining_duplicate_guids"] = duplicate_guid_groups(
        meta_entries, excluded_assets=plan["deletions"])

    # Leftover references to deleted stub GUID in YAML assets.  For materials
    # rewritten above, inspect the post-rewrite text so an unrelated extra
    # reference to the old stub GUID in the same material is still reported.
    ref_re = re.compile(r"\b([0-9a-f]{32})\b")
    if deleted_guids:
        for root, dirs, files in os.walk(assets):
            dirs.sort()
            for name in sorted(files):
                if not name.lower().endswith(SCAN_EXTENSIONS):
                    continue
                path = os.path.join(root, name)
                rel = rel_posix(path, project)
                if path in rewrite_by_file:
                    text = rewrite_by_file[path][1]
                else:
                    raw = read_text_file(path)
                    if raw is None:
                        continue
                    text = raw.decode("utf-8", errors="replace")
                for stub_guid, graph_guid in deleted_guids.items():
                    if stub_guid == graph_guid:
                        continue
                    for m in ref_re.finditer(text):
                        if m.group(1) == stub_guid:
                            line_no = text.count("\n", 0, m.start()) + 1
                            plan["leftover_stub_refs"].append({
                                "path": rel, "line": line_no,
                                "stub_guid": stub_guid, "graph_guid": graph_guid,
                            })
                            break

    return plan, rewrite_by_file


def apply_migration(project: str, plan: dict, rewrite_by_file: dict):
    for rel in plan["deletions"]:
        path = os.path.join(os.path.abspath(project), *rel.split("/"))
        if os.path.exists(path):
            os.remove(path)
    for path, (old_raw, new_text) in rewrite_by_file.items():
        new_raw = new_text.encode("utf-8")
        if old_raw.startswith(b"\xef\xbb\xbf") and not new_raw.startswith(b"\xef\xbb\xbf"):
            new_raw = b"\xef\xbb\xbf" + new_raw
        tmp = path + ".srp-tmp"
        with open(tmp, "wb") as handle:
            handle.write(new_raw)
        with open(tmp, "rb") as handle:
            check = handle.read()
        if check != new_raw:
            os.remove(tmp)
            raise MigrationError("post-write verification failed: " + path)
        os.replace(tmp, path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true",
                      help="report what would change; exit 1 if action needed")
    mode.add_argument("--apply", action="store_true",
                      help="perform deletions and material rewrites")
    parser.add_argument("--json", default=None)
    parser.add_argument("--expect-graphs", type=int, default=None,
                        help="fail unless the project contains exactly N .shadergraph assets")
    parser.add_argument("--force", action="store_true",
                        help="allow deleting a matching .shader that is not a dummy stub")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    if not args.check and not args.apply:
        args.check = True
    try:
        plan, rewrite_by_file = plan_migration(args.project, force=args.force)
    except MigrationError as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2
    if args.expect_graphs is not None and len(plan["graphs"]) != args.expect_graphs:
        plan["errors"].append({
            "code": "ERR_GRAPH_COUNT_MISMATCH",
            "expected": args.expect_graphs,
            "actual": len(plan["graphs"]),
        })
    changes = len(plan["deletions"]) + len(plan["material_rewrites"])
    plan["mode"] = "apply" if args.apply else "check"
    plan["changes_planned"] = changes
    if args.apply and not plan["errors"]:
        try:
            apply_migration(args.project, plan, rewrite_by_file)
            plan["applied"] = changes
        except (MigrationError, OSError) as exc:
            plan["errors"].append({"code": "ERR_APPLY_FAILED", "detail": str(exc)})
            plan["applied"] = 0

    if not args.quiet:
        print("graphs=%d deletions=%d material_rewrites=%d errors=%d warnings=%d current_duplicate_guids=%d leftover_stub_refs=%d remaining_duplicate_guids=%d" % (
            len(plan["graphs"]), len(plan["deletions"]),
            len(plan["material_rewrites"]), len(plan["errors"]),
            len(plan["warnings"]), len(plan["current_duplicate_guids"]),
            len(plan["leftover_stub_refs"]),
            len(plan["remaining_duplicate_guids"])))
        for g in plan["graphs"]:
            print("  graph %s guid=%s generated_name=%s stub=%s stub_guid=%s name_matches=%s" % (
                g["shadergraph"], g["graph_guid"], g.get("generated_shader_name"),
                g["stub_shader"], g["stub_guid"], g.get("shader_name_matches_stub")))
        for d in plan["deletions"]:
            print("  delete %s" % d)
        for m in plan["material_rewrites"]:
            print("  rewrite %s (%s): fileID %s/%s -> %s/%s" % (
                m["path"], m["reason"], m["old_fileID"], m["old_guid"],
                m["new_fileID"], m["new_guid"]))
        for e in plan["errors"]:
            print("  ERROR %s %s %s" % (e["code"], e.get("path", ""), e.get("detail", "")))
        for w in plan["warnings"]:
            print("  WARN %s %s" % (w["code"], w.get("path", "")))
        for e in plan["current_duplicate_guids"][:20]:
            print("  current duplicate guid %s: %s" % (e["guid"], e["assets"]))
        for e in plan["leftover_stub_refs"][:20]:
            print("  leftover stub ref %s:%d -> %s" % (
                e["path"], e["line"], e["stub_guid"]))
        for e in plan["remaining_duplicate_guids"]:
            print("  duplicate guid %s: %s" % (e["guid"], e["assets"]))

    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(plan, handle, indent=2, sort_keys=True)
            handle.write("\n")

    if plan["errors"]:
        return 1
    if args.check and (changes or plan["remaining_duplicate_guids"]
                       or plan["leftover_stub_refs"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
