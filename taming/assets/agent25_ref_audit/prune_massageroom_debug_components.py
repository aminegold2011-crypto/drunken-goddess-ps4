#!/usr/bin/env python3
"""Prune the two stripped, zero-field debug MonoBehaviours from MassageRoom.unity.

Context (agent-25, tam05 slice D1; independently verified):
  C:/taming/scripts/export.log (lines 146-147) reports:
    Import : Could not read MonoBehaviour structure for `MassageDebugTool`. Reason: Script ID is invalid
    Import : Could not read MonoBehaviour structure for `LanguageDebugSwitcher`. Reason: Script ID is invalid
  MassageRoom.unity contains exactly two unresolved script references:
    * !u!114 &1108 on GameObject &71 "ActionOrder", m_Script guid dbbf95a7d8276e45c738f588a71798c2 (type 3)
    * !u!114 &1388 on GameObject &308 "Debug",      m_Script guid b59dea4edaf6998877c99268e575505e (type 3)
  Neither class exists in the exported Assembly-CSharp(.dll) or Assets/Scripts, and
  both MonoBehaviour blocks contain zero serialized fields beyond the standard
  header. This tool removes ONLY those two MonoBehaviour documents and their two
  matching `m_Component` list entries from the GameObjects. It keeps the
  GameObjects (and their Transforms/other components) to avoid altering
  hierarchy order, sibling indices or any fileID anchors.

Safety properties:
  * Pre-validates both targets before touching anything: exact script GUID,
    fileID 11500000, expected GO fileID/name, zero extra serialized fields,
    script GUID absent from project .meta GUIDs, only reference to the component
    fileID is the GO m_Component entry.
  * Line-oriented deletion only; BOM, existing line endings and all other bytes
    are preserved. No YAML re-serialization.
  * Idempotent: detects "already_pruned" and writes nothing. Fails on a
    partially-pruned scene instead of guessing.
  * --verify exits 0 only if the scene is already pruned and clean.

Usage:
  python prune_massageroom_debug_components.py --project C:/taming/UnityProject            # dry-run
  python prune_massageroom_debug_components.py --project C:/taming/UnityProject --apply
  python prune_massageroom_debug_components.py --project C:/taming/UnityProject --verify
  python prune_massageroom_debug_components.py --project ... --json plan.json

Exit codes: 0 success / verify clean; 1 validation error or --verify pending;
2 bad arguments/project.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

SCHEMA = "taming-tam05-agent25-massageroom-prune-v1"
EXPECTED_SCENE_REL = "Scenes/MassageRoom.unity"

TARGETS = [
    {"class_name": "MassageDebugTool", "component": 1108,
     "guid": "dbbf95a7d8276e45c738f588a71798c2", "go": 71, "go_name": "ActionOrder"},
    {"class_name": "LanguageDebugSwitcher", "component": 1388,
     "guid": "b59dea4edaf6998877c99268e575505e", "go": 308, "go_name": "Debug"},
]
MOMO_BASE_FIELDS = {
    "m_ObjectHideFlags", "m_CorrespondingSourceObject", "m_PrefabInstance",
    "m_PrefabAsset", "m_GameObject", "m_Enabled", "m_EditorHideFlags",
    "m_Script", "m_Name", "m_EditorClassIdentifier",
}
DOC_HEAD_RE = re.compile(r"^--- !u!(\d+) &(-?\d+)(?: stripped)?[ \t]*$")
META_GUID_RE = re.compile(r"^guid:[ \t]*([0-9a-f]{32})[ \t]*\r?$", re.M)
FIELD_RE = re.compile(r"^  ([A-Za-z_][A-Za-z0-9_]*):")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def split_eol(line: str):
    body = line.rstrip("\r\n")
    return body, line[len(body):]


def decode_preserve(raw: bytes):
    bom = b""
    if raw.startswith(b"\xef\xbb\xbf"):
        bom = b"\xef\xbb\xbf"
        raw = raw[3:]
    return bom, raw.decode("utf-8")


def parse_docs(lines):
    starts = []
    for i, line in enumerate(lines):
        b, _ = split_eol(line)
        m = DOC_HEAD_RE.match(b)
        if m:
            starts.append((i, int(m.group(1)), int(m.group(2))))
    docs = []
    for k, (s, cls, fid) in enumerate(starts):
        e = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        docs.append({"start": s, "end": e, "class": cls, "fileID": fid})
    return docs


def load_guid_map(assets: str):
    guids = {}
    for dp, dn, fn in os.walk(assets):
        dn.sort()
        for f in sorted(fn):
            if not f.endswith(".meta"):
                continue
            p = os.path.join(dp, f)
            with open(p, "rb") as fh:
                text = fh.read().decode("utf-8-sig", errors="replace")
            m = META_GUID_RE.search(text)
            if m:
                rel = os.path.relpath(p[:-5], assets).replace("\\", "/")
                guids.setdefault(m.group(1), rel)
    return guids


def ref_lines_for_id(lines, fid, skip_ranges):
    """Return (line_index, body) for every `{fileID: <fid>}` outside skip_ranges."""
    pat = re.compile(r"\{fileID:[ \t]*" + str(fid) + r"\}")
    out = []
    for i, line in enumerate(lines):
        if any(a <= i < b for a, b in skip_ranges):
            continue
        if pat.search(line):
            out.append((i, split_eol(line)[0]))
    return out


def inspect_scene(project: str, scene_path: str):
    assets = os.path.join(project, "Assets")
    with open(scene_path, "rb") as f:
        raw = f.read()
    bom, text = decode_preserve(raw)
    lines = text.splitlines(keepends=True)
    docs = parse_docs(lines)
    errors = []
    if not lines or split_eol(lines[0])[0] != "%YAML 1.1":
        errors.append("scene does not start with %YAML 1.1")
    # duplicate doc fileIDs?
    seen_fid = {}
    for d in docs:
        if d["fileID"] in seen_fid:
            errors.append(f"duplicate fileID &{d['fileID']} in scene docs")
        seen_fid[d["fileID"]] = d
    guid_map = load_guid_map(assets) if os.path.isdir(assets) else {}

    target_reports = []
    delete_ranges = []
    delete_component_lines = []
    present_count = 0

    for t in TARGETS:
        tr = {
            "class_name": t["class_name"], "component_fileID": t["component"],
            "script_guid": t["guid"], "go_fileID": t["go"], "go_name": t["go_name"],
        }
        # script guid must be absent from project .meta map
        if t["guid"] in guid_map:
            errors.append(f"{t['class_name']}: script guid {t['guid']} now resolves to {guid_map[t['guid']]}; refusing to prune")
        comp_docs = [d for d in docs if d["class"] == 114 and d["fileID"] == t["component"]]
        if len(comp_docs) > 1:
            errors.append(f"{t['class_name']}: multiple docs &{t['component']}")
        comp = comp_docs[0] if comp_docs else None
        tr["present"] = comp is not None
        # also check raw m_Script occurrences of guid anywhere
        script_guid_lines = [i for i, l in enumerate(lines) if t["guid"] in l]
        if comp is None:
            if script_guid_lines:
                errors.append(f"{t['class_name']}: component doc &{t['component']} missing but script guid still referenced at lines {[i+1 for i in script_guid_lines]}")
            # ensure no dangling {fileID: comp}
            leftovers = ref_lines_for_id(lines, t["component"], [])
            if leftovers:
                errors.append(f"{t['class_name']}: component doc missing but fileID {t['component']} referenced at lines {[i+1 for i,_ in leftovers]}")
            target_reports.append(tr)
            continue
        present_count += 1
        block = [split_eol(l)[0] for l in lines[comp["start"]:comp["end"]]]
        tr["doc_start_line"] = comp["start"] + 1
        tr["doc_end_line"] = comp["end"]
        if len(block) < 2 or block[1] != "MonoBehaviour:":
            errors.append(f"{t['class_name']}: doc &{t['component']} is not a MonoBehaviour")
        fields = []
        for b in block[1:]:
            fm = FIELD_RE.match(b)
            if fm:
                fields.append(fm.group(1))
        extra = [f for f in fields if f not in MOMO_BASE_FIELDS]
        tr["extra_fields"] = extra
        if extra:
            errors.append(f"{t['class_name']}: doc &{t['component']} has serialized fields {extra}; refusing zero-field prune")
        script_re = re.compile(
            r"^  m_Script:[ \t]*\{fileID:[ \t]*11500000,[ \t]*guid:[ \t]*" + t["guid"] + r",[ \t]*type:[ \t]*3\}[ \t]*$")
        sm = [b for b in block if b.startswith("  m_Script:")]
        tr["script_line_ok"] = bool(len(sm) == 1 and script_re.match(sm[0]))
        if not tr["script_line_ok"]:
            errors.append(f"{t['class_name']}: m_Script line does not match expected 11500000/type 3/guid {t['guid']}")
        gm = [b for b in block if b.startswith("  m_GameObject:")]
        go_re = re.compile(r"^  m_GameObject:[ \t]*\{fileID:[ \t]*" + str(t["go"]) + r"\}[ \t]*$")
        if not (len(gm) == 1 and go_re.match(gm[0])):
            errors.append(f"{t['class_name']}: m_GameObject does not reference GO &{t['go']}")
        # extra m_Script guid occurrences must all be inside this doc
        bad_guid_lines = [i + 1 for i in script_guid_lines if not (comp["start"] <= i < comp["end"])]
        if bad_guid_lines:
            errors.append(f"{t['class_name']}: script guid referenced outside doc &{t['component']} at lines {bad_guid_lines}")

        # GO doc
        go_docs = [d for d in docs if d["class"] == 1 and d["fileID"] == t["go"]]
        if len(go_docs) != 1:
            errors.append(f"{t['class_name']}: expected exactly 1 GameObject doc &{t['go']}, found {len(go_docs)}")
            target_reports.append(tr)
            continue
        go = go_docs[0]
        go_block = [split_eol(l)[0] for l in lines[go["start"]:go["end"]]]
        name_lines = [b for b in go_block if b.startswith("  m_Name:")]
        if len(name_lines) != 1 or name_lines[0] != f"  m_Name: {t['go_name']}":
            errors.append(f"{t['class_name']}: GO &{t['go']} m_Name is not {t['go_name']!r}")
        comp_entry_re = re.compile(r"^  - component:[ \t]*\{fileID:[ \t]*" + str(t["component"]) + r"\}[ \t]*$")
        comp_entry_idx = [i for i in range(go["start"], go["end"])
                           if comp_entry_re.match(split_eol(lines[i])[0])]
        if len(comp_entry_idx) != 1:
            errors.append(f"{t['class_name']}: GO &{t['go']} has {len(comp_entry_idx)} m_Component entries for &{t['component']}, expected 1")
        else:
            tr["go_component_line"] = comp_entry_idx[0] + 1
            delete_component_lines.append(comp_entry_idx[0])
        # all fileID refs to comp outside doc must be exactly that GO component entry
        refs = ref_lines_for_id(lines, t["component"], [(comp["start"], comp["end"])])
        if len(refs) != 1 or not comp_entry_re.match(refs[0][1]):
            errors.append(f"{t['class_name']}: expected exactly 1 external reference to &{t['component']} (GO component entry), found {[(i+1,b) for i,b in refs]}")
        delete_ranges.append((comp["start"], comp["end"]))
        target_reports.append(tr)

    if present_count == 0:
        state = "already_pruned"
    elif present_count == len(TARGETS):
        state = "needs_prune"
    else:
        state = "partial"
        errors.append("scene contains only one of the two target debug components; refusing partial prune")

    new_raw = None
    removed = []
    if state == "needs_prune" and not errors:
        del_set = set(delete_component_lines)
        for a, b in delete_ranges:
            for i in range(a, b):
                if i in del_set:
                    errors.append(f"internal: line {i+1} scheduled twice for deletion")
                del_set.add(i)
        # keep any preamble before first doc untouched
        new_lines = [l for i, l in enumerate(lines) if i not in del_set]
        removed = [split_eol(lines[i])[0] for i in sorted(del_set)]
        new_text = "".join(new_lines)
        new_raw = bom + new_text.encode("utf-8")
        # post-condition validation
        new_docs = parse_docs(new_text.splitlines(keepends=True))
        if len(new_docs) != len(docs) - len(TARGETS):
            errors.append(f"post-check: expected {len(docs) - len(TARGETS)} docs, got {len(new_docs)}")
        for t in TARGETS:
            if any(d["class"] == 114 and d["fileID"] == t["component"] for d in new_docs):
                errors.append(f"post-check: doc &{t['component']} still present")
            if t["guid"] in new_text:
                errors.append(f"post-check: script guid {t['guid']} still present")
            if re.search(r"\{fileID:[ \t]*" + str(t["component"]) + r"\}", new_text):
                errors.append(f"post-check: fileID {t['component']} still referenced")
        # byte-exact check: removing the same sorted ranges from old gives new_text
        reconstructed = "".join(l for i, l in enumerate(lines) if i not in del_set)
        if reconstructed != new_text:
            errors.append("post-check: reconstructed text mismatch")
        # verify GO docs still exist with expected names
        for t in TARGETS:
            gd = [d for d in new_docs if d["class"] == 1 and d["fileID"] == t["go"]]
            if len(gd) != 1:
                errors.append(f"post-check: GO &{t['go']} missing after prune")

    return {
        "schema": SCHEMA,
        "scene": os.path.relpath(scene_path, project).replace("\\", "/") if scene_path.startswith(project) else scene_path,
        "scene_sha256_before": sha256_bytes(raw),
        "scene_sha256_after": sha256_bytes(new_raw) if new_raw is not None else sha256_bytes(raw),
        "state": state,
        "targets": target_reports,
        "removed_doc_count": len(delete_ranges) if state == "needs_prune" else 0,
        "removed_component_ref_count": len(delete_component_lines) if state == "needs_prune" else 0,
        "removed_line_count": len(removed),
        "removed_lines": removed,
        "errors": errors,
        "_new_raw": new_raw,
        "_bom": bom,
    }


def public_result(res):
    out = {k: v for k, v in res.items() if not k.startswith("_")}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=r"C:\taming\UnityProject", help="Unity project root containing Assets/")
    ap.add_argument("--scene", help="Scene path override (default: <project>/Assets/Scenes/MassageRoom.unity)")
    ap.add_argument("--apply", action="store_true", help="Write pruned scene (default dry-run)")
    ap.add_argument("--verify", action="store_true", help="Verify scene is already pruned and clean")
    ap.add_argument("--expected-sha256", help="Require this sha256 before pruning (ignored when already pruned)")
    ap.add_argument("--json", dest="json_out", help="Write JSON result to this path")
    ap.add_argument("--quiet", action="store_true", help="Suppress summary line")
    args = ap.parse_args(argv)
    if args.apply and args.verify:
        print("ERROR: --apply and --verify are mutually exclusive", file=sys.stderr)
        return 2
    if not os.path.isdir(args.project):
        print(f"ERROR: project not found: {args.project}", file=sys.stderr)
        return 2
    scene_path = args.scene or os.path.join(args.project, "Assets", *EXPECTED_SCENE_REL.split("/"))
    if not os.path.isfile(scene_path):
        print(f"ERROR: scene not found: {scene_path}", file=sys.stderr)
        return 2
    res = inspect_scene(args.project, scene_path)
    if args.expected_sha256 and res["state"] == "needs_prune":
        want = args.expected_sha256.lower()
        if res["scene_sha256_before"] != want:
            res["errors"].append(
                f"expected scene sha256 {want}, got {res['scene_sha256_before']}")

    if args.verify:
        rc = 0 if (res["state"] == "already_pruned" and not res["errors"]) else 1
    elif res["errors"]:
        rc = 1
    elif args.apply and res["state"] == "needs_prune":
        dst = scene_path
        tmp = dst + ".agent25_tmp"
        with open(tmp, "wb") as f:
            f.write(res["_new_raw"])
        os.replace(tmp, dst)
        check = inspect_scene(args.project, dst)
        if check["state"] != "already_pruned" or check["errors"]:
            res["errors"].append("post-write verification failed: " + "; ".join(check["errors"]))
            rc = 1
        elif check["scene_sha256_before"] != res["scene_sha256_after"]:
            res["errors"].append("post-write sha256 mismatch")
            rc = 1
        else:
            rc = 0
    else:
        rc = 0

    if not args.quiet:
        print(f"state={res['state']} before_sha256={res['scene_sha256_before']} "
              f"after_sha256={res['scene_sha256_after']} removed_docs={res['removed_doc_count']} "
              f"removed_component_refs={res['removed_component_ref_count']} "
              f"removed_lines={res['removed_line_count']} errors={len(res['errors'])}")
        for e in res["errors"]:
            print(f"ERROR: {e}", file=sys.stderr)
        if not args.verify and res["state"] == "needs_prune" and not res["errors"]:
            for line in res["removed_lines"]:
                print(f"- {line}")
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(public_result(res), indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
