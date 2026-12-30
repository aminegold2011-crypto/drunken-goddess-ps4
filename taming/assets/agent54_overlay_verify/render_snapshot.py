#!/usr/bin/env python3
"""Read-only snapshot of a prepared Taming Unity project's rendering assets.

Used by agent-54 tam05 helper work to build a baseline manifest for the NEW
export (run 52768422933, artifact 18249570915) and to verify shader/material/
GUID overlays against it. Standard library only; never modifies the project.
"""
import hashlib
import json
import os
import re

TEXT_REF_EXTS = {
    ".unity", ".asset", ".prefab", ".mat", ".controller", ".anim",
    ".overridecontroller", ".playable", ".spriteatlas", ".lighting",
    ".rendertexture", ".physicsmaterial2d", ".mask", ".guiskin", ".fontsettings",
}
META_RE = re.compile(r"^guid:\s*([0-9a-f]{32})\s*$", re.M)
GUID_REF_RE = re.compile(r"guid:\s*([0-9a-f]{32})")
SHADER_NAME_RE = re.compile(r'^\s*Shader\s+"([^"]+)"', re.M)
INCLUDE_RE = re.compile(r'#\s*include(?:_with_pragmas)?\s+"([^"]+)"')
PROP_RE = re.compile(
    r'^\s*(?:\[[^\]]*\]\s*)*([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*"[^"]*"\s*,\s*'
    r'([A-Za-z0-9]+(?:\s*\([^)]*\))?)\s*\)'
)
PRAGMA_RE = re.compile(r"^\s*#\s*pragma\s+(multi_compile|shader_feature)\w*\s*(.*)$", re.M)
KEYWORD_TOKEN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DUMMY_MARKER_RE = re.compile(r"^\s*//\s*DummyShaderTextExporter\s*$", re.M)


def is_builtin_guid(guid):
    """Unity built-in resource GUIDs (default resources / builtin extra)."""
    return guid.startswith("0000000000000000")


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as fh:
        return fh.read()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def rel_posix(path, root):
    return os.path.relpath(path, root).replace(os.sep, "/")


def iter_files(root, subdirs=("Assets", "Packages", "ProjectSettings")):
    """Yield (rel_posix_path, abs_path) for project files we track."""
    out = []
    for sub in subdirs:
        base = os.path.join(root, sub)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames.sort()
            for name in sorted(filenames):
                p = os.path.join(dirpath, name)
                out.append((rel_posix(p, root), p))
    return out


def parse_properties(text):
    """Return ordered list of [name, normalized_type] from ShaderLab Properties{}."""
    props = []
    m = re.search(r"^\s*Properties\s*\{(.*?)^\s*\}", text, re.M | re.S)
    if not m:
        return props
    for line in m.group(1).splitlines():
        pm = PROP_RE.match(line)
        if not pm:
            continue
        name, raw_type = pm.group(1), pm.group(2).strip()
        if raw_type.startswith("Range"):
            norm = "Range"
        elif raw_type in ("Integer", "Int"):
            norm = "Int"
        else:
            norm = raw_type
        props.append([name, norm])
    return props


def parse_pragma_keywords(text):
    kws = set()
    for m in PRAGMA_RE.finditer(text):
        rest = m.group(2)
        # strip trailing comments
        rest = rest.split("//", 1)[0]
        for tok in rest.split():
            if tok.startswith("_"):
                continue
            if KEYWORD_TOKEN_RE.match(tok):
                kws.add(tok)
    return sorted(kws)


def parse_keyword_block(text, key):
    """Parse a Unity YAML string list `key: []` or `key:\\n  - A`. Returns list."""
    m = re.search(r"^\s*" + re.escape(key) + r":\s*(\[\])?\s*$", text, re.M)
    if not m:
        return None
    if m.group(1) == "[]":
        return []
    rest = text[m.end():]
    items = []
    for line in rest.splitlines():
        if not line.strip():
            continue
        lm = re.match(r"^\s*-\s*(.*?)\s*$", line)
        if not lm:
            break
        items.append(lm.group(1))
    return items


def parse_shader_asset(path, rel, guid):
    text = read_text(path)
    # A DummyShaderTextExporter stub carries the exact marker comment line.
    # Prose comments in reconstructed shaders that merely mention the exporter
    # name must not be classified as stubs (59/59 pristine stubs match exactly).
    dummy = bool(DUMMY_MARKER_RE.search(text))
    nm = SHADER_NAME_RE.search(text)
    return {
        "rel": rel,
        "guid": guid,
        "kind": "shader",
        "sha256": sha256_file(path),
        "size": os.path.getsize(path),
        "name": nm.group(1) if nm else None,
        "dummy": dummy,
        "properties": parse_properties(text),
        "includes": sorted(set(INCLUDE_RE.findall(text))),
        "pragma_keywords": parse_pragma_keywords(text),
    }


def parse_shadergraph_asset(path, rel, guid):
    """Parse a Unity ShaderGraph file.

    `.shadergraph` assets use Unity's MultiJson layout: a sequence of top-level
    JSON objects (first a GraphData object, then nodes/slots) separated by
    whitespace, not a single JSON document. Validity = every byte consumes as a
    sequence of JSON objects and exactly one GraphData object is present.
    """
    text = read_text(path)
    info = {
        "rel": rel,
        "guid": guid,
        "kind": "shadergraph",
        "sha256": sha256_file(path),
        "size": os.path.getsize(path),
        "json_valid": False,
        "json_objects": 0,
        "graph_data_objects": 0,
        "graph_name": None,
        "parse_error": None,
        "keys": [],
    }
    dec = json.JSONDecoder()
    i, n, graph_data = 0, 0, 0
    try:
        while i < len(text):
            while i < len(text) and text[i] in " \t\r\n\ufeff":
                i += 1
            if i >= len(text):
                break
            obj, j = dec.raw_decode(text, i)
            n += 1
            if isinstance(obj, dict):
                mtype = obj.get("m_Type")
                if mtype == "UnityEditor.ShaderGraph.GraphData":
                    graph_data += 1
                    if info["graph_name"] is None:
                        info["graph_name"] = obj.get("m_Name") or obj.get("m_Path")
                    if not info["keys"]:
                        info["keys"] = sorted(obj.keys())
            i = j
        info["json_objects"] = n
        info["graph_data_objects"] = graph_data
        info["json_valid"] = n > 0 and graph_data == 1
    except Exception as exc:  # noqa: BLE001
        info["parse_error"] = "%s: %s" % (type(exc).__name__, exc)
    return info


def parse_material(path, rel):
    text = read_text(path)
    nm = re.search(r"^\s*m_Name:\s*(.*?)\s*$", text, re.M)
    sm = re.search(
        r"m_Shader:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}", text
    )
    sm_any = re.search(r"m_Shader:\s*\{([^}]*)\}", text)
    shader_fileid = int(sm.group(1)) if sm else None
    shader_guid = sm.group(2) if sm else None
    shader_type = int(sm.group(3)) if sm else None
    if not sm and sm_any:
        fm = re.search(r"fileID:\s*(-?\d+)", sm_any.group(1))
        gm = re.search(r"guid:\s*([0-9a-f]{32})", sm_any.group(1))
        if fm:
            shader_fileid = int(fm.group(1))
        if gm:
            shader_guid = gm.group(1)
    return {
        "rel": rel,
        "name": nm.group(1) if nm else None,
        "shader_fileid": shader_fileid,
        "shader_guid": shader_guid,
        "shader_type": shader_type,
        "valid_keywords": parse_keyword_block(text, "m_ValidKeywords"),
        "invalid_keywords": parse_keyword_block(text, "m_InvalidKeywords"),
        "sha256": sha256_file(path),
        "size": os.path.getsize(path),
    }


def scan_project(project, hash_all_files=True):
    """Build a deterministic snapshot dict for a prepared Unity project."""
    project = os.path.abspath(project)
    assets = os.path.join(project, "Assets")
    files = iter_files(project)
    file_hashes = {}
    meta_guids = {}       # rel asset -> guid
    guid_to_rel = {}      # guid -> rel asset
    duplicate_guids = []
    metas_present = set()
    for rel, abs_path in files:
        if hash_all_files:
            file_hashes[rel] = sha256_file(abs_path)
        if rel.endswith(".meta"):
            metas_present.add(rel[:-5])
            text = read_text(abs_path)
            m = META_RE.search(text)
            if not m:
                continue
            guid = m.group(1)
            asset_rel = rel[:-5]
            meta_guids[asset_rel] = guid
            if guid in guid_to_rel:
                duplicate_guids.append([guid, guid_to_rel[guid], asset_rel])
            else:
                guid_to_rel[guid] = asset_rel
    asset_rels = [rel for rel, _ in files if not rel.endswith(".meta")]
    assets_asset_rels = [r for r in asset_rels if r.startswith("Assets/")]
    metas_missing = [r for r in assets_asset_rels if r not in metas_present]
    orphan_metas = [r for r in metas_present if r not in set(assets_asset_rels)]

    shaders = {}
    shadergraphs = {}
    materials = {}
    tmp_fonts = []
    unresolved_refs = []
    ref_files_scanned = 0
    shader_ref_files = {}  # shader_guid -> set(rel)
    # first pass: shaders/materials/fonts
    for rel, abs_path in files:
        low = rel.lower()
        if low.startswith("assets/shader/") and low.endswith(".shader"):
            shaders[rel] = parse_shader_asset(abs_path, rel, meta_guids.get(rel))
        elif low.endswith(".shadergraph"):
            shadergraphs[rel] = parse_shadergraph_asset(abs_path, rel, meta_guids.get(rel))
        elif low.endswith(".mat"):
            materials[rel] = parse_material(abs_path, rel)
    # second pass: guid refs in yaml assets, TMP fonts
    shader_guids = {v["guid"]: k for k, v in shaders.items() if v.get("guid")}
    shadergraph_guids = {v["guid"]: k for k, v in shadergraphs.items() if v.get("guid")}
    for rel, abs_path in files:
        ext = os.path.splitext(rel)[1].lower()
        if ext not in TEXT_REF_EXTS:
            continue
        ref_files_scanned += 1
        try:
            text = read_text(abs_path)
        except OSError:
            continue
        if ext == ".asset" and ("m_SourceFontFileGUID" in text or "m_AtlasPopulationMode" in text):
            mode_m = re.search(r"m_AtlasPopulationMode:\s*(\d+)", text)
            if mode_m:
                ref_m = re.search(
                    r"m_SourceFontFile:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32})", text
                )
                stored_m = re.search(r"^\s*m_SourceFontFileGUID:\s*([0-9a-f]{32})", text, re.M)
                creation_m = re.search(
                    r"^\s*sourceFontFileGUID:\s*([0-9a-f]{32})", text, re.M
                )
                ref_guid = ref_m.group(2) if ref_m else None
                stored = stored_m.group(1) if stored_m else None
                creation = creation_m.group(1) if creation_m else None
                tmp_fonts.append({
                    "rel": rel,
                    "mode": int(mode_m.group(1)),
                    "ref_guid": ref_guid,
                    "stored_guid": stored,
                    "creation_guid": creation,
                    "mismatch": bool(stored and ref_guid and stored != ref_guid),
                    "creation_mismatch": bool(creation and ref_guid and creation != ref_guid),
                    "sha256": sha256_file(abs_path),
                })
        refs = GUID_REF_RE.findall(text)
        if not refs:
            continue
        unique = set(refs)
        for g in unique:
            if is_builtin_guid(g):
                continue
            if g in guid_to_rel:
                if g in shader_guids or g in shadergraph_guids:
                    shader_ref_files.setdefault(g, set()).add(rel)
                continue
            unresolved_refs.append({
                "file": rel,
                "guid": g,
                "occurrences": len(re.findall(r"guid:\s*" + g, text)),
            })
    tmp_fonts.sort(key=lambda x: x["rel"])
    unresolved_refs.sort(key=lambda x: (x["file"], x["guid"]))
    shader_ref_files = {g: sorted(v) for g, v in sorted(shader_ref_files.items())}

    # MassageRoom scene diagnostics
    mr_rel = "Assets/Scenes/MassageRoom.unity"
    mr_path = os.path.join(project, *mr_rel.split("/"))
    massageroom = {"present": os.path.isfile(mr_path)}
    if massageroom["present"]:
        text = read_text(mr_path)
        massageroom["sha256"] = sha256_file(mr_path)
        massageroom["size"] = os.path.getsize(mr_path)
        docs = re.findall(r"(?ms)^--- !u!(\d+) &(\d+)\n(.*?)(?=^--- !u!|\Z)", text)
        unresolved_script_docs = []
        scriptless_docs = []
        for class_id, file_id, body in docs:
            if class_id != "114":
                continue
            sm = re.search(
                r"m_Script:\s*\{fileID:\s*(-?\d+)(?:,\s*guid:\s*([0-9a-f]{32}))?", body
            )
            gm = re.search(r"m_GameObject:\s*\{fileID:\s*(-?\d+)\}", body)
            if not sm:
                continue
            fid = int(sm.group(1))
            guid = sm.group(2)
            if fid == 0 and not guid:
                scriptless_docs.append({"doc": int(file_id), "game_object": int(gm.group(1)) if gm else None})
            elif guid and guid not in guid_to_rel and not is_builtin_guid(guid):
                unresolved_script_docs.append({
                    "doc": int(file_id),
                    "game_object": int(gm.group(1)) if gm else None,
                    "guid": guid,
                })
        massageroom["unresolved_script_docs"] = unresolved_script_docs
        massageroom["scriptless_docs"] = scriptless_docs

    # Shader.Find literals in scripts
    shader_find = {}
    for rel, abs_path in files:
        if rel.endswith(".cs"):
            text = read_text(abs_path)
            for m in re.finditer(r'Shader\.Find\s*\(\s*"([^"]+)"', text):
                shader_find.setdefault(m.group(1), []).append(rel)
    shader_find = {k: sorted(v) for k, v in sorted(shader_find.items())}

    low_missing = [r for r in metas_missing if r.lower().endswith(".cs")]
    other_missing = [r for r in metas_missing if not r.lower().endswith(".cs")]

    return {
        "schema": "agent54-tam05-render-snapshot/1",
        "project": project,
        "counts": {
            "tracked_files": len(files),
            "assets": len(asset_rels),
            "metas": len(meta_guids),
            "duplicate_guids": len(duplicate_guids),
            "metas_missing": len(metas_missing),
            "metas_missing_cs": len(low_missing),
            "metas_missing_other": len(other_missing),
            "orphan_metas": len(orphan_metas),
            "shader_files": len(shaders),
            "shadergraph_files": len(shadergraphs),
            "dummy_shaders": sum(1 for v in shaders.values() if v["dummy"]),
            "materials": len(materials),
            "tmp_font_assets": len(tmp_fonts),
            "tmp_dynamic_fonts": sum(1 for f in tmp_fonts if f["mode"] == 1),
            "tmp_dynamic_mismatch": sum(1 for f in tmp_fonts if f["mode"] == 1 and f["mismatch"]),
            "ref_files_scanned": ref_files_scanned,
            "unresolved_guid_refs": len(unresolved_refs),
            "unresolved_unique_guids": len({r["guid"] for r in unresolved_refs}),
        },
        "duplicate_guids": duplicate_guids,
        "metas_missing_cs": low_missing,
        "metas_missing_other": other_missing,
        "orphan_metas": orphan_metas,
        "shaders": shaders,
        "shadergraphs": shadergraphs,
        "materials": materials,
        "shader_ref_files": shader_ref_files,
        "tmp_fonts": tmp_fonts,
        "massageroom": massageroom,
        "unresolved_refs": unresolved_refs,
        "shader_find_literals": shader_find,
        "file_hashes": file_hashes if hash_all_files else {},
    }


def logical_shader_map(snapshot):
    """Map logical shader identity -> entry.

    A prepared pristine export has one `.shader` per logical shader keyed by
    relative path. After an overlay, 3 TMP SRP stubs may become `.shadergraph`
    files; callers match by meta GUID and/or path stem. Here we only return
    the pristine view keyed by rel path.
    """
    return dict(snapshot.get("shaders", {}))


def diff_file_hashes(base, other):
    b = base.get("file_hashes", {})
    o = other.get("file_hashes", {})
    added = sorted(set(o) - set(b))
    removed = sorted(set(b) - set(o))
    modified = sorted(k for k in set(b) & set(o) if b[k] != o[k])
    return {"added": added, "removed": removed, "modified": modified}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Snapshot render assets of a Taming Unity project")
    ap.add_argument("--project", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--summary-only", action="store_true", help="omit file_hashes")
    args = ap.parse_args(argv)
    snap = scan_project(args.project, hash_all_files=not args.summary_only)
    with open(args.json, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(snap, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(json.dumps(snap["counts"], indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
