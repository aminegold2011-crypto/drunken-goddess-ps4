#!/usr/bin/env python3
"""Build the agent-54 tam05 baseline manifest for the NEW Taming export.

Produces compact, reproducible JSON/TSV evidence from a prepared project:
  baseline_new_export.json   — render snapshot (no per-file hashes)
  baseline_files_sha256.json — sha256 of every tracked project file
  shader_manifest_new_export.tsv — 59 stub shaders: rel, name, guid, size, sha, props
  old_vs_new_guid_deltas.json (optional with --old-project)

Standard library only.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_snapshot import scan_project, sha256_file  # noqa: E402


def strip_hashes(snap):
    out = dict(snap)
    out.pop("file_hashes", None)
    return out


def write_json(path, obj, indent=1):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=indent, sort_keys=True)
        fh.write("\n")


def guid_deltas(old_snap, new_snap):
    old_sh = old_snap["shaders"]
    new_sh = new_snap["shaders"]
    sh_rows = []
    same_name = same_guid = same_content = 0
    for rel in sorted(old_sh):
        o = old_sh[rel]
        n = new_sh.get(rel)
        row = {
            "rel": rel,
            "old_guid": o["guid"],
            "new_guid": n["guid"] if n else None,
            "name_equal": bool(n and n["name"] == o["name"]),
            "guid_equal": bool(n and n["guid"] == o["guid"]),
            "content_sha_equal": bool(n and n["sha256"] == o["sha256"]),
        }
        same_name += row["name_equal"]
        same_guid += row["guid_equal"]
        same_content += row["content_sha_equal"]
        sh_rows.append(row)
    old_guids_by_rel = {rel: g for g, rel in old_snap["guid_map"].items()}
    new_guids_by_rel = {rel: g for g, rel in new_snap["guid_map"].items()}
    old_m = old_snap["materials"]
    new_m = new_snap["materials"]
    mat_rows = []
    mat_same_guid = mat_same_name = 0
    for rel in sorted(old_m):
        o = old_m[rel]
        n = new_m.get(rel)
        og = old_guids_by_rel.get(rel)
        ng = new_guids_by_rel.get(rel)
        same_g = bool(og and ng and og == ng)
        mat_same_guid += same_g
        if n and n["name"] == o["name"]:
            mat_same_name += 1
        mat_rows.append({
            "rel": rel,
            "name": o["name"],
            "old_guid": og,
            "new_guid": ng,
            "mat_meta_guid_equal": same_g,
        })
    old_guids = set(old_guids_by_rel.values())
    new_guids = set(new_guids_by_rel.values())
    old_shader_guids = {o["guid"] for o in old_sh.values()}
    new_shader_guids = {n["guid"] for n in new_sh.values()}
    return {
        "category": "agent54-tam05-old-vs-new-export-guid-deltas/1",
        "old_export_counts": old_snap["counts"],
        "new_export_counts": new_snap["counts"],
        "shader_summary": {
            "count": len(sh_rows),
            "same_declared_name": same_name,
            "same_meta_guid": same_guid,
            "same_stub_content_sha256": same_content,
            "old_new_shader_guid_overlap": len(old_shader_guids & new_shader_guids),
        },
        "material_summary": {
            "count": len(mat_rows),
            "same_name": mat_same_name,
            "same_meta_guid": mat_same_guid,
            "meta_guid_overlap_old_new": len(old_guids & new_guids),
            "old_unique_guids": len(old_guids),
            "new_unique_guids": len(new_guids),
        },
        "shader_rows": sh_rows,
        "material_rows": mat_rows,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--old-project")
    ap.add_argument("--label", default="new-export-run-52768422933-artifact-18249570915")
    ap.add_argument("--export-zip-sha256", default="")
    args = ap.parse_args(argv)
    os.makedirs(args.out_dir, exist_ok=True)
    snap = scan_project(args.project, hash_all_files=True)
    # guid_map not in snapshot by default; add for delta helper
    base = strip_hashes(snap)
    base["label"] = args.label
    if args.export_zip_sha256:
        base["export_zip_sha256"] = args.export_zip_sha256
    write_json(os.path.join(args.out_dir, "baseline_new_export.json"), base)
    write_json(os.path.join(args.out_dir, "baseline_files_sha256.json"),
               {"schema": "agent54-tam05-filehashes/1", "files": snap["file_hashes"]},
               indent=0)
    tsv = ["rel\tdeclared_name\tguid\tsize\tsha256\tprop_count\tprops"]
    for rel, sh in sorted(snap["shaders"].items()):
        props = ";".join("%s:%s" % (p[0], p[1]) for p in sh["properties"])
        tsv.append("\t".join([
            rel, sh["name"] or "", sh["guid"] or "", str(sh["size"]),
            sh["sha256"], str(len(sh["properties"])), props,
        ]))
    with open(os.path.join(args.out_dir, "shader_manifest_new_export.tsv"), "w",
              encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(tsv) + "\n")
    if args.old_project:
        old = scan_project(args.old_project, hash_all_files=False)
        old["guid_map"] = _guid_map(args.old_project)
        snap["guid_map"] = _guid_map(args.project)
        write_json(os.path.join(args.out_dir, "old_vs_new_guid_deltas.json"),
                   guid_deltas(old, snap))
    print("baseline written to", args.out_dir)
    print(json.dumps(base["counts"], indent=1, sort_keys=True))
    return 0


def _guid_map(project):
    import re
    out = {}
    for sub in ("Assets",):
        base = os.path.join(project, sub)
        for dirpath, _dirnames, filenames in os.walk(base):
            for name in sorted(filenames):
                if not name.endswith(".meta"):
                    continue
                p = os.path.join(dirpath, name)
                with open(p, encoding="utf-8", errors="replace") as fh:
                    m = re.search(r"^guid:\s*([0-9a-f]{32})\s*$", fh.read(), re.M)
                if m:
                    rel = os.path.relpath(p[:-5], project).replace(os.sep, "/")
                    out[m.group(1)] = rel
    return out


if __name__ == "__main__":
    raise SystemExit(main())
