#!/usr/bin/env python3
"""Deterministic read-only audit of Taming Massage Parlor rendering asset links.

Scope (agent-25, tam05 slice D1):
  * GUID / .meta referential integrity across every Unity YAML asset
  * material -> shader / texture links + DummyShaderTextExporter stub detection
  * TextMeshPro font assets (dynamic vs static, atlas state, stored font GUIDs),
    TMP Settings, TMP sprite assets and their materials/atlases
  * font (.ttf/.otf) link inventory
  * placeholder (<= 1x1 px) PNG scan and reference classification
  * missing script GUIDs and scriptless MonoBehaviour docs in scenes/prefabs
Spine atlas/skeleton semantics are audited separately by agent-50 (slice D2);
this tool still reports unresolved GUIDs in Spine assets as part of the global scan.

Usage:
  python audit_render_refs.py --project C:/taming/UnityProject
  python audit_render_refs.py --project C:/taming/UnityProject --json out.json
  python audit_render_refs.py --project C:/taming/UnityProject --strict

Exit codes: 0 = audit completed (issues are data); with --strict: 0 only when
`issues_summary.errors == 0` (warnings allowed), 1 otherwise, 2 bad arguments.
No network, no writes except the optional --json report. Pure stdlib.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
import zlib
from collections import defaultdict

SCHEMA = "taming-tam05-agent25-render-audit-v3"
BUILTIN_GUIDS = {
    "0000000000000000e000000000000000": "builtin:unity_default_resources",
    "0000000000000000f000000000000000": "builtin:unity_builtin_extra",
    "0000000000000000d000000000000000": "builtin:unity_editor_resources",
}
TMP_FONT_SCRIPT_NAMES = {"Unity.TextMeshPro.dll"}
TEXT_EXTS = {
    ".mat", ".asset", ".prefab", ".unity", ".anim", ".controller",
    ".overrideController", ".mixer", ".playable", ".spriteatlas",
    ".terrainlayer", ".physicMaterial", ".renderTexture", ".fontsettings",
    ".guiskin", ".flare", ".cubemap", ".lighting", ".signal", ".preset",
    ".mask", ".brush", ".giparams", ".wlt", ".shadergraph", ".shadersubgraph",
    ".shadervariants", ".vfx",
}
TEX_EXTS = {".png", ".jpg", ".jpeg", ".tga", ".psd", ".exr", ".tif", ".tiff", ".bmp", ".gif"}
FONT_EXTS = {".ttf", ".otf"}
GUID_RE = re.compile(r"^guid:[ \t]*([0-9a-f]{32})[ \t]*$", re.M)
REF_RE = re.compile(
    r"\{fileID:[ \t]*(-?\d+)(?:,[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+))?\}"
)
FIELD_PREFIX_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*):[ \t]*$")
DOC_RE = re.compile(r"^--- !u!(\d+) &(-?\d+)(?: stripped)?[ \t]*$")
TMP_SCRIPT_GUID = "67dfb1fdfb2b407222eda8e23ac8b724"

MOMO_BASE_FIELDS = [
    "m_ObjectHideFlags", "m_CorrespondingSourceObject", "m_PrefabInstance",
    "m_PrefabAsset", "m_GameObject", "m_Enabled", "m_EditorHideFlags",
    "m_Script", "m_Name", "m_EditorClassIdentifier",
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: str) -> str:
    with open(path, "rb") as f:
        raw = f.read()
    return raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def png_info(path: str):
    with open(path, "rb") as f:
        head = f.read(33)
    size = os.path.getsize(path)
    if len(head) < 26 or head[:8] != b"\x89PNG\r\n\x1a\n":
        return {"bytes": size, "width": None, "height": None, "valid_png": False}
    w, h = struct.unpack(">II", head[16:24])
    return {
        "bytes": size,
        "width": w,
        "height": h,
        "bit_depth": head[24],
        "color_type": head[25],
        "valid_png": True,
    }


def png_pixel_info(path: str, info: dict):
    """Decode a 1x1 8-bit PNG pixel (unfiltered/filter 0 only) for classification."""
    if not info.get("valid_png") or info.get("width") != 1 or info.get("height") != 1:
        return None
    with open(path, "rb") as f:
        b = f.read()
    pos = 8
    idat = b""
    ihdr = None
    try:
        while pos + 8 <= len(b):
            ln = struct.unpack(">I", b[pos:pos + 4])[0]
            typ = b[pos + 4:pos + 8]
            dat = b[pos + 8:pos + 8 + ln]
            pos += 12 + ln
            if typ == b"IHDR":
                ihdr = struct.unpack(">IIBBBBB", dat)
            elif typ == b"IDAT":
                idat += dat
        if ihdr is None or idat == b"":
            return None
        raw = zlib.decompress(idat)
    except Exception:
        return None
    out = {
        "bit_depth": ihdr[2],
        "color_type": ihdr[3],
        "filter": raw[0] if raw else None,
        "pixel_hex": raw[1:].hex(),
    }
    px = raw[1:] if raw else b""
    if ihdr[2] == 8 and raw and raw[0] == 0:
        if ihdr[3] == 2 and len(px) >= 3:  # RGB
            out["rgb"] = list(px[:3])
            out["alpha"] = 255
            out["opaque_white"] = px[:3] == b"\xff\xff\xff"
        elif ihdr[3] == 6 and len(px) >= 4:  # RGBA
            out["rgb"] = list(px[:3])
            out["alpha"] = px[3]
            out["opaque_white"] = px[:4] == b"\xff\xff\xff\xff"
        elif ihdr[3] == 0 and len(px) >= 1:  # gray
            out["rgb"] = [px[0]] * 3
            out["alpha"] = 255
            out["opaque_white"] = px[0] == 255
    return out


def is_binary_text(raw: bytes) -> bool:
    return b"\x00" in raw[:4096]


def parse_refs(text: str):
    """Yield inline {fileID, guid, type} references with line/field/doc context."""
    docs = []  # (start_line_idx, class_id, file_id)
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = DOC_RE.match(line)
        if m:
            docs.append((i, int(m.group(1)), int(m.group(2))))
    doc_starts = [d[0] for d in docs]

    def doc_for_idx(idx):
        lo, hi = 0, len(docs) - 1
        res = None
        while lo <= hi:
            mid = (lo + hi) // 2
            if doc_starts[mid] <= idx:
                res = docs[mid]
                lo = mid + 1
            else:
                hi = mid - 1
        return res

    out = []
    for i, line in enumerate(lines):
        for m in REF_RE.finditer(line):
            guid = m.group(2)
            if not guid:
                continue
            prefix = line[: m.start()]
            fm = FIELD_PREFIX_RE.search(prefix)
            field = fm.group(1) if fm else ""
            d = doc_for_idx(i)
            out.append({
                "line": i + 1,
                "field": field,
                "fileID": int(m.group(1)),
                "guid": guid,
                "type": int(m.group(3)) if m.group(3) else None,
                "doc_class": d[1] if d else None,
                "doc_fileID": d[2] if d else None,
            })
    return out, docs, lines


def top_level_fields(lines, start, end):
    """Return top-level (2-space indent) keys of a doc block lines[start:end]."""
    keys = []
    for line in lines[start + 1:end]:
        m = re.match(r"^  ([A-Za-z_][A-Za-z0-9_]*):", line)
        if m:
            keys.append(m.group(1))
    return keys


def block_between(text: str, key: str, next_keys=None):
    """Extract a YAML block value for `  key:` up to the next 2-space key."""
    m = re.search(r"^  " + re.escape(key) + r":[ \t]*(.*)$", text, re.M)
    if not m:
        return None
    if m.group(1).strip():
        return m.group(1).strip()
    rest = text[m.end():]
    lines = rest.splitlines()
    if lines and lines[0] == "":
        lines = lines[1:]
    out = []
    for line in lines:
        if line.startswith("---") or re.match(r"^  [A-Za-z_]", line):
            break
        out.append(line)
    return "\n".join(out)


def parse_keyword_list(text: str, key: str):
    m = re.search(r"^  " + re.escape(key) + r":[ \t]*(\[\])?[ \t]*$", text, re.M)
    if not m:
        return None
    if m.group(1):
        return []
    out = []
    rest = text[m.end():]
    lines = rest.splitlines()
    if lines and lines[0] == "":
        lines = lines[1:]
    for line in lines:
        if line.startswith("  - "):
            out.append(line[4:].strip())
        elif line.strip() == "":
            continue
        else:
            break
    return out


def scan_project(project_root: str):
    assets = os.path.join(project_root, "Assets")
    if not os.path.isdir(assets):
        raise SystemExit(f"ERROR: Assets directory not found under {project_root}")

    files = []
    for dp, dn, fn in os.walk(assets):
        dn.sort()
        for f in sorted(fn):
            files.append(os.path.relpath(os.path.join(dp, f), assets).replace("\\", "/"))
    files.sort()

    asset_files = [f for f in files if not f.endswith(".meta") and not f.endswith(".meta.meta")]
    meta_files = [f for f in files if f.endswith(".meta") and not f.endswith(".meta.meta")]
    asset_set = set(asset_files)

    guids = {}          # guid -> relpath (asset)
    duplicate_guids = defaultdict(list)
    meta_errors = []
    folder_metas = []
    folder_guids = {}
    for mf in meta_files:
        asset_rel = mf[:-5]
        meta_path = os.path.join(assets, mf)
        text = read_text(meta_path)
        m = GUID_RE.search(text)
        if not m:
            meta_errors.append({"meta": mf, "error": "missing_guid"})
            continue
        g = m.group(1)
        if asset_rel in asset_set:
            if g in guids or g in folder_guids:
                duplicate_guids[g] = [guids.get(g) or folder_guids.get(g), asset_rel]
            else:
                guids[g] = asset_rel
        elif os.path.isdir(os.path.join(assets, asset_rel)):
            folder_metas.append(mf)
            if g in folder_guids or g in guids:
                duplicate_guids[g] = [guids.get(g) or folder_guids.get(g), asset_rel]
            else:
                folder_guids[g] = asset_rel
        else:
            meta_errors.append({"meta": mf, "error": "orphan_meta", "guid": g, "expected_asset": asset_rel})

    missing_meta = sorted(a for a in asset_files if a + ".meta" not in meta_files)
    assets_with_meta = sorted(a for a in asset_files if a + ".meta" in meta_files)
    guid_by_path = {p: g for g, p in guids.items()}
    meta_text_by_asset = {}
    for a in assets_with_meta:
        meta_text_by_asset[a] = read_text(os.path.join(assets, a + ".meta"))

    # PNG metadata
    pngs = {}
    for a in asset_files:
        if os.path.splitext(a)[1].lower() == ".png":
            pngs[a] = png_info(os.path.join(assets, a))

    # Shaders
    shaders = {}
    for a in asset_files:
        if a.lower().endswith(".shader"):
            text = read_text(os.path.join(assets, a))
            nm = re.search(r'^[ \t]*Shader[ \t]+"([^"]+)"', text, re.M)
            g = next((x for x, p in guids.items() if p == a), None)
            shaders[a] = {
                "guid": g,
                "name": nm.group(1) if nm else None,
                "dummy_shader_text_exporter": "DummyShaderTextExporter" in text,
                "bytes": os.path.getsize(os.path.join(assets, a)),
                "sha256": sha256_file(os.path.join(assets, a)),
            }
    shader_by_guid = {v["guid"]: (k, v) for k, v in shaders.items() if v["guid"]}

    # Global reference scan (Unity YAML/text assets only)
    refs_by_guid = defaultdict(set)     # guid -> files referencing it
    unresolved = defaultdict(list)      # guid -> ref records
    file_ref_counts = {}
    doc_monobehaviours = []             # parsed MonoBehaviour docs in scenes/prefabs
    render_ref_fields = defaultdict(list)  # field -> classified refs (scene render/font refs)
    yaml_files_scan = []
    ref_total = 0
    render_field_re = re.compile(r"^[ \t]*(m_LightingDataAsset|m_LightingSettings|m_Font):[ \t]*(\{[^}]*\}|[^ \t\r\n]*)[ \t]*$", re.M)
    for a in asset_files:
        ext = os.path.splitext(a)[1].lower()
        if ext not in TEXT_EXTS and ext not in (".shader", ".shadergraph", ".shadersubgraph"):
            continue
        path = os.path.join(assets, a)
        with open(path, "rb") as f:
            raw = f.read()
        if is_binary_text(raw):
            continue
        text = raw.decode("utf-8-sig", errors="replace")
        if "guid:" not in text and "m_Script" not in text and "m_SpriteCharacterTable" not in text:
            continue
        yaml_files_scan.append(a)
        if ext in (".unity", ".prefab", ".asset"):
            for rm in render_field_re.finditer(text):
                field, rawval = rm.group(1), rm.group(2).strip()
                fn = text.count("\n", 0, rm.start()) + 1
                if rawval in ("", "[]"):
                    continue
                if rawval == "{fileID: 0}":
                    entry = {"file": a, "line": fn, "status": "null_reference", "fileID": 0}
                else:
                    fm = re.match(r"\{fileID:[ \t]*(-?\d+)(?:,[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+))?\}", rawval)
                    if not fm:
                        entry = {"file": a, "line": fn, "status": "unparsed", "raw": rawval}
                    else:
                        fid, guid, typ = int(fm.group(1)), fm.group(2), fm.group(3)
                        entry = {"file": a, "line": fn, "fileID": fid, "guid": guid,
                                 "type": int(typ) if typ else None}
                        if guid is None:
                            entry["status"] = "null_reference" if fid == 0 else "local_reference"
                        elif guid in BUILTIN_GUIDS:
                            entry["status"] = "builtin"
                            entry["builtin"] = BUILTIN_GUIDS[guid]
                        elif guid in guids:
                            tgt = guids[guid]
                            entry["status"] = "resolved"
                            entry["target"] = tgt
                            entry["target_kind"] = "font" if os.path.splitext(tgt)[1].lower() in FONT_EXTS else os.path.splitext(tgt)[1].lower().lstrip(".")
                        else:
                            entry["status"] = "unresolved"
                render_ref_fields[field].append(entry)
        refs, docs, lines = parse_refs(text)
        file_ref_counts[a] = len(refs)
        for r in refs:
            ref_total += 1
            refs_by_guid[r["guid"]].add(a)
            if r["guid"] in guids or r["guid"] in BUILTIN_GUIDS:
                continue
            if r["guid"] == "0" * 32:
                continue
            unresolved[r["guid"]].append({
                "file": a, "line": r["line"], "field": r["field"],
                "fileID": r["fileID"], "type": r["type"],
                "doc_class": r["doc_class"], "doc_fileID": r["doc_fileID"],
            })
        if ext in (".unity", ".prefab"):
            docs_idx = {d[2]: (d[0], d[1], d[2]) for d in docs}
            doc_bounds = []
            for k, (start, cls, fid) in enumerate(docs):
                end = docs[k + 1][0] if k + 1 < len(docs) else len(lines)
                doc_bounds.append((start, end, cls, fid))
            for start, end, cls, fid in doc_bounds:
                if cls != 114:
                    continue
                block = "\n".join(lines[start:end])
                if "MonoBehaviour:" not in block:
                    continue
                sm = re.search(r"^  m_Script:[ \t]*\{([^}]*)\}", block, re.M)
                go = re.search(r"^  m_GameObject:[ \t]*\{fileID:[ \t]*(-?\d+)\}", block, re.M)
                go_id = int(go.group(1)) if go else None
                go_name = None
                rel_go = None
                go_class = None
                if go_id is not None and go_id in docs_idx:
                    gs, gc, gf = docs_idx[go_id]
                    go_class = gc
                    ge = gs
                    # find GO doc end
                    for s2, e2, c2, f2 in doc_bounds:
                        if s2 == gs:
                            ge = e2
                            break
                    gblock = "\n".join(lines[gs:ge])
                    gnm = re.search(r"^  m_Name:[ \t]*(.*)$", gblock, re.M)
                    go_name = gnm.group(1).strip() if gnm else None
                    rel_go = gf
                    comp_re = re.compile(r"^[ \t]*-[ \t]*component:[ \t]*\{fileID:[ \t]*" + str(fid) + r"\}", re.M)
                    go_has_comp = bool(comp_re.search(gblock))
                else:
                    go_has_comp = False
                keys = top_level_fields(lines, start, end)
                extra_fields = [k for k in keys if k not in MOMO_BASE_FIELDS]
                sm_guid = None
                sm_fileid = None
                if sm:
                    fm = re.search(r"fileID:[ \t]*(-?\d+)", sm.group(1))
                    gm = re.search(r"guid:[ \t]*([0-9a-f]{32})", sm.group(1))
                    sm_fileid = int(fm.group(1)) if fm else None
                    sm_guid = gm.group(1) if gm else None
                doc_monobehaviours.append({
                    "file": a, "line": start + 1, "component_fileID": fid,
                    "go_fileID": go_id, "go_name": go_name, "go_class_id": go_class,
                    "go_has_component_ref": go_has_comp,
                    "script_guid": sm_guid, "script_fileID": sm_fileid,
                    "extra_field_count": len(extra_fields),
                    "extra_fields": extra_fields,
                })

    # Missing script classification
    missing_scripts = []
    scriptless = []
    for mb in doc_monobehaviours:
        if mb["script_guid"] is None and (mb["script_fileID"] in (0, None)):
            scriptless.append(mb)
        elif mb["script_guid"] is not None and mb["script_guid"] not in guids:
            if mb["script_guid"] in BUILTIN_GUIDS:
                continue
            mb = dict(mb)
            mb["missing_guid"] = mb["script_guid"]
            missing_scripts.append(mb)

    # Materials
    materials = []
    for a in asset_files:
        if not a.lower().endswith(".mat"):
            continue
        text = read_text(os.path.join(assets, a))
        nm = re.search(r"^  m_Name:[ \t]*(.*)$", text, re.M)
        sh = re.search(r"^  m_Shader:[ \t]*\{fileID:[ \t]*(-?\d+),[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+)\}", text, re.M)
        sh_guid = sh.group(2) if sh else None
        sh_info = None
        if sh_guid in guids:
            target = guids[sh_guid]
            if target in shaders:
                si = shaders[target]
                sh_info = {
                    "path": target, "name": si["name"],
                    "dummy_shader_text_exporter": si["dummy_shader_text_exporter"],
                }
        tex_section = ""
        tm = re.search(r"^    m_TexEnvs:[ \t]*$", text, re.M)
        if tm:
            rest = text[tm.end():]
            for line in rest.splitlines()[1:]:
                if re.match(r"^    \S", line):
                    break
                tex_section += line + "\n"
        tex_refs = []
        cur_prop = None
        for line in tex_section.splitlines():
            pm = re.match(r"^      (\w+):[ \t]*$", line)
            if pm:
                cur_prop = pm.group(1)
            tm2 = re.search(r"m_Texture:[ \t]*\{fileID:[ \t]*(-?\d+)(?:,[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+))?", line)
            if tm2 and tm2.group(2):
                g = tm2.group(2)
                target = guids.get(g)
                if target is None:
                    status = "builtin" if g in BUILTIN_GUIDS else "unresolved"
                elif os.path.splitext(target)[1].lower() in TEX_EXTS:
                    pi = pngs.get(target) if target.lower().endswith(".png") else None
                    if pi and not pi["valid_png"]:
                        status = "invalid_png"
                    elif pi and (pi["width"] <= 1 and pi["height"] <= 1):
                        status = "placeholder_1x1"
                    else:
                        status = "resolved_texture"
                else:
                    status = "resolved_other"
                tex_refs.append({"property": cur_prop, "guid": g, "target": target,
                                 "status": status, "fileID": int(tm2.group(1))})
        valid_kw = parse_keyword_list(text, "m_ValidKeywords") or []
        invalid_kw = parse_keyword_list(text, "m_InvalidKeywords") or []
        materials.append({
            "path": a,
            "guid": next((x for x, p in guids.items() if p == a), None),
            "sha256": sha256_file(os.path.join(assets, a)),
            "name": nm.group(1).strip() if nm else None,
            "shader_guid": sh_guid,
            "shader": sh_info,
            "shader_ref_fileID": int(sh.group(1)) if sh else None,
            "shader_ref_type": int(sh.group(3)) if sh else None,
            "valid_keywords": valid_kw,
            "invalid_keywords": invalid_kw,
            "texture_refs": tex_refs,
            "unresolved_texture_refs": [t for t in tex_refs if t["status"] == "unresolved"],
            "placeholder_texture_refs": [t for t in tex_refs if t["status"] == "placeholder_1x1"],
        })

    # TMP font assets / sprite assets / settings
    tmp_fonts = []
    tmp_sprites = []
    tmp_settings = None
    for a in asset_files:
        if not a.lower().endswith(".asset"):
            continue
        text = read_text(os.path.join(assets, a))
        is_font = ("m_AtlasPopulationMode:" in text and "m_FaceInfo:" in text
                   and "m_GlyphTable:" in text)
        is_sprite = ("m_SpriteCharacterTable:" in text and "spriteSheet:" in text
                     and "m_AtlasPopulationMode:" not in text)
        is_settings = "m_defaultFontAsset:" in text
        if is_settings:
            refs, _, _ = parse_refs(text)
            fields = {}
            for r in refs:
                fields[r["field"]] = {"guid": r["guid"], "target": guids.get(r["guid"]),
                                      "resolved": r["guid"] in guids or r["guid"] in BUILTIN_GUIDS}
            tmp_settings = {
                "path": a,
                "sha256": sha256_file(os.path.join(assets, a)),
                "refs": fields,
                "all_resolved": all(v["resolved"] for v in fields.values()),
            }
        if is_font:
            g = next((x for x, p in guids.items() if p == a), None)
            nm = re.search(r"^  m_Name:[ \t]*(.*)$", text, re.M)
            pop = re.search(r"^  m_AtlasPopulationMode:[ \t]*(\d+)", text, re.M)
            pop_mode = int(pop.group(1)) if pop else None
            clr = re.search(r"^  m_ClearDynamicDataOnBuild:[ \t]*(\d+)", text, re.M)
            aw = re.search(r"^  m_AtlasWidth:[ \t]*(\d+)", text, re.M)
            ah = re.search(r"^  m_AtlasHeight:[ \t]*(\d+)", text, re.M)
            caw = re.search(r"^[ \t]+atlasWidth:[ \t]*(\d+)", text, re.M)
            cah = re.search(r"^[ \t]+atlasHeight:[ \t]*(\d+)", text, re.M)
            glyph_block = block_between(text, "m_GlyphTable", []) or ""
            char_block = block_between(text, "m_CharacterTable", []) or ""
            glyph_count = len(re.findall(r"^  -[ \t]+m_Index:", glyph_block, re.M))
            char_count = len(re.findall(r"^  -[ \t]+m_ElementType:", char_block, re.M))
            # atlases
            atlases = []
            am = re.search(r"^  m_AtlasTextures:[ \t]*$", text, re.M)
            if am:
                for line in text[am.end():].splitlines()[1:]:
                    lm = re.match(r"^  -[ \t]*\{fileID:[ \t]*(-?\d+),[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+)\}", line)
                    if lm:
                        tg = lm.group(2)
                        tp = guids.get(tg)
                        info = pngs.get(tp) if tp else None
                        readable = None
                        if tp and tp in meta_text_by_asset:
                            rm = re.search(r"^[ \t]+isReadable:[ \t]*(\d+)", meta_text_by_asset[tp], re.M)
                            readable = int(rm.group(1)) if rm else None
                        atlases.append({
                            "guid": tg, "target": tp,
                            "fileID": int(lm.group(1)), "type": int(lm.group(3)),
                            "resolved": tp is not None,
                            "png": info,
                            "placeholder_1x1": bool(info and info["width"] is not None
                                                    and info["width"] <= 1 and info["height"] <= 1),
                            "isReadable": readable,
                        })
                    elif not line.startswith("  -"):
                        break
            # material
            mat = None
            mm = re.search(r"^  m_Material:[ \t]*\{fileID:[ \t]*(-?\d+),[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+)\}", text, re.M)
            if mm:
                mp = guids.get(mm.group(2))
                mat = {"guid": mm.group(2), "target": mp, "resolved": mp is not None}
            # source font
            sf = re.search(r"^  m_SourceFontFile:[ \t]*\{fileID:[ \t]*(-?\d+),[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+)\}", text, re.M)
            sf_ref = None
            if sf:
                sgp = guids.get(sf.group(2))
                sf_ref = {"fileID": int(sf.group(1)), "guid": sf.group(2), "type": int(sf.group(3)),
                          "target": sgp, "resolved": sgp is not None and sgp.lower().endswith(tuple(FONT_EXTS)),
                          "target_bytes": os.path.getsize(os.path.join(assets, sgp)) if sgp and os.path.exists(os.path.join(assets, sgp)) else None}
            stored = re.search(r"^  m_SourceFontFileGUID:[ \t]*(\S*)", text, re.M)
            stored_guid = stored.group(1) if stored else ""
            cstored = re.search(r"^[ \t]+sourceFontFileGUID:[ \t]*(\S*)", text, re.M)
            creation_stored = cstored.group(1) if cstored else ""
            ref_font = re.search(r"^[ \t]+referencedFontAssetGUID:[ \t]*(\S*)", text, re.M)
            referenced_font_guid = ref_font.group(1) if ref_font else ""
            fb = re.search(r"^  m_FallbackFontAssetTable:[ \t]*$", text, re.M)
            fallbacks = []
            if fb:
                for line in text[fb.end():].splitlines()[1:]:
                    lm = re.match(r"^  -[ \t]*\{fileID:[ \t]*(-?\d+),[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+)\}", line)
                    if lm:
                        fallbacks.append({"guid": lm.group(2), "target": guids.get(lm.group(2)),
                                          "resolved": lm.group(2) in guids})
                    elif not line.startswith("  -"):
                        break
            issues = []
            if pop_mode == 0:
                if glyph_count == 0 or char_count == 0:
                    issues.append("ERR_STATIC_FONT_NO_GLYPHS")
                if any(at["placeholder_1x1"] for at in atlases):
                    issues.append("ERR_STATIC_FONT_PLACEHOLDER_ATLAS")
            elif pop_mode == 1:
                if not sf_ref or not sf_ref["resolved"] or sf_ref["fileID"] == 0:
                    issues.append("ERR_DYNAMIC_FONT_MISSING_SOURCE_FONT")
                if any(at["placeholder_1x1"] for at in atlases):
                    if (clr and int(clr.group(1)) == 1) and glyph_count == 0 and char_count == 0:
                        issues.append("INFO_DYNAMIC_ATLAS_CLEARED_ON_BUILD")
                    else:
                        issues.append("WARN_DYNAMIC_ATLAS_PLACEHOLDER_NOT_CLEARED")
                    if any(at["isReadable"] != 1 for at in atlases if at["placeholder_1x1"]):
                        issues.append("ERR_DYNAMIC_FONT_ATLAS_NOT_READABLE")
            if sf_ref and sf_ref["resolved"]:
                if stored_guid != sf_ref["guid"]:
                    issues.append("WARN_TMP_SOURCE_FONT_GUID_MISMATCH")
                if creation_stored != sf_ref["guid"]:
                    issues.append("WARN_TMP_CREATION_SOURCE_FONT_GUID_MISMATCH")
            if referenced_font_guid and referenced_font_guid not in guids:
                issues.append("INFO_TMP_CREATION_REFERENCED_FONT_GUID_STALE")
            if not mat or not mat["resolved"]:
                issues.append("ERR_TMP_FONT_MATERIAL_UNRESOLVED")
            if not atlases or any(not at["resolved"] for at in atlases):
                issues.append("ERR_TMP_FONT_ATLAS_UNRESOLVED")
            if any(not f["resolved"] for f in fallbacks):
                issues.append("ERR_TMP_FONT_FALLBACK_UNRESOLVED")
            tmp_fonts.append({
                "path": a, "guid": g, "sha256": sha256_file(os.path.join(assets, a)),
                "name": nm.group(1).strip() if nm else None,
                "atlas_population_mode": pop_mode,
                "mode_name": {0: "Static", 1: "Dynamic", 2: "DynamicOS"}.get(pop_mode, str(pop_mode)),
                "clear_dynamic_data_on_build": int(clr.group(1)) if clr else None,
                "atlas_width": int(aw.group(1)) if aw else None,
                "atlas_height": int(ah.group(1)) if ah else None,
                "creation_atlas_width": int(caw.group(1)) if caw else None,
                "creation_atlas_height": int(cah.group(1)) if cah else None,
                "glyph_count": glyph_count,
                "character_count": char_count,
                "atlases": atlases,
                "material": mat,
                "source_font_ref": sf_ref,
                "stored_source_font_guid": stored_guid,
                "creation_source_font_guid": creation_stored,
                "stored_source_font_guid_matches_ref": bool(sf_ref and sf_ref["resolved"] and stored_guid == sf_ref["guid"]),
                "creation_source_font_guid_matches_ref": bool(sf_ref and sf_ref["resolved"] and creation_stored == sf_ref["guid"]),
                "referenced_font_asset_guid": referenced_font_guid,
                "referenced_font_asset_guid_resolves": referenced_font_guid in guids if referenced_font_guid else None,
                "fallbacks": fallbacks,
                "issues": sorted(set(issues)),
            })
        if is_sprite:
            g = next((x for x, p in guids.items() if p == a), None)
            nm = re.search(r"^  m_Name:[ \t]*(.*)$", text, re.M)
            mm = re.search(r"^  m_Material:[ \t]*\{fileID:[ \t]*(-?\d+),[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+)\}", text, re.M)
            sm = re.search(r"^  spriteSheet:[ \t]*\{fileID:[ \t]*(-?\d+),[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+)\}", text, re.M)
            mat_target = guids.get(mm.group(2)) if mm else None
            sheet_target = guids.get(sm.group(2)) if sm else None
            sc_block = block_between(text, "m_SpriteCharacterTable", []) or ""
            sg_block = block_between(text, "m_SpriteGlyphTable", []) or block_between(text, "m_GlyphTable", []) or ""
            sprite_chars = len(re.findall(r"^  -[ \t]+m_ElementType:", sc_block, re.M))
            sprite_glyphs = len(re.findall(r"^  -[ \t]+m_Index:", sg_block, re.M))
            issues = []
            if not mat_target:
                issues.append("ERR_TMP_SPRITE_MATERIAL_UNRESOLVED")
            if not sheet_target:
                issues.append("ERR_TMP_SPRITE_SHEET_UNRESOLVED")
            elif sheet_target in pngs and pngs[sheet_target]["width"] is not None and pngs[sheet_target]["height"] is not None and pngs[sheet_target]["width"] <= 1 and pngs[sheet_target]["height"] <= 1:
                issues.append("ERR_TMP_SPRITE_SHEET_PLACEHOLDER")
            tmp_sprites.append({
                "path": a, "guid": g, "sha256": sha256_file(os.path.join(assets, a)),
                "name": nm.group(1).strip() if nm else None,
                "material": {"guid": mm.group(2) if mm else None, "target": mat_target, "resolved": mat_target is not None},
                "sprite_sheet": {"guid": sm.group(2) if sm else None, "target": sheet_target,
                                 "resolved": sheet_target is not None,
                                 "png": pngs.get(sheet_target) if sheet_target else None},
                "sprite_character_count": sprite_chars,
                "sprite_glyph_count": sprite_glyphs,
                "issues": sorted(set(issues)),
            })

    # Placeholder PNG scan with reference classification
    def find_sprite_referrers(ref_files, png_guid):
        found = []
        for rf in ref_files:
            if not rf.lower().endswith(".asset"):
                continue
            t = read_text(os.path.join(assets, rf))
            if "--- !u!213 &" not in t:
                continue
            # check that the texture guid is inside a Sprite doc block
            blocks = re.split(r"(?m)^(?=--- !u!)", t)
            for b in blocks:
                if b.startswith("--- !u!213 &") and png_guid in b:
                    found.append(rf)
                    break
        return found

    placeholder_pngs = []
    for a, info in sorted(pngs.items()):
        if info["width"] is not None and info["width"] <= 1 and info["height"] is not None and info["height"] <= 1:
            g = next((x for x, p in guids.items() if p == a), None)
            refs = sorted(refs_by_guid.get(g, [])) if g else []
            used_by = []
            for f in tmp_fonts:
                if any(at["target"] == a for at in f["atlases"]):
                    used_by.append({"kind": "TMP_FontAsset", "path": f["path"],
                                    "dynamic_cleared_on_build": "INFO_DYNAMIC_ATLAS_CLEARED_ON_BUILD" in f["issues"],
                                    "issues": f["issues"]})
            sprite_refs = find_sprite_referrers(refs, g) if g else []
            pixel = png_pixel_info(os.path.join(assets, a), info)
            if used_by and all(u["dynamic_cleared_on_build"] for u in used_by):
                classification = "TMP_dynamic_font_cleared_atlas"
            elif used_by:
                classification = "TMP_FONT_ATLAS_NOT_CLEARED"
            elif sprite_refs and pixel and pixel.get("opaque_white"):
                classification = "intentional_1x1_opaque_white_sprite"
            elif sprite_refs:
                classification = "intentional_1x1_sprite"
            else:
                classification = "PLACEHOLDER_UNCLASSIFIED"
            placeholder_pngs.append({
                "path": a, "guid": g, "bytes": info["bytes"],
                "width": info["width"], "height": info["height"],
                "sha256": sha256_file(os.path.join(assets, a)),
                "pixel": pixel,
                "referenced_by": refs, "sprite_referrers": sprite_refs,
                "used_by_tmp_fonts": used_by,
                "classification": classification,
            })
    placeholder_class = {p["path"]: p["classification"] for p in placeholder_pngs}

    # Fonts
    fonts = []
    for a in asset_files:
        if os.path.splitext(a)[1].lower() in FONT_EXTS:
            g = next((x for x, p in guids.items() if p == a), None)
            fonts.append({
                "path": a, "guid": g, "bytes": os.path.getsize(os.path.join(assets, a)),
                "sha256": sha256_file(os.path.join(assets, a)),
                "referenced_by": sorted(refs_by_guid.get(g, [])) if g else [],
                "used_as_tmp_source": sorted([f["path"] for f in tmp_fonts
                                             if f["source_font_ref"] and f["source_font_ref"]["guid"] == g]),
            })

    # Issue summary
    issues = defaultdict(list)
    for g, locs in unresolved.items():
        issues["ERR_UNRESOLVED_GUID"].append({"guid": g, "occurrences": len(locs), "locations": locs})
    for g, paths in duplicate_guids.items():
        issues["ERR_DUPLICATE_GUID"].append({"guid": g, "paths": paths})
    for e in meta_errors:
        issues["ERR_" + e["error"].upper()].append(e)
    missing_meta_cs = [m for m in missing_meta if m.lower().endswith(".cs")]
    missing_meta_other = [m for m in missing_meta if not m.lower().endswith(".cs")]
    for m in missing_meta_cs:
        issues["INFO_SOURCE_SCRIPT_WITHOUT_META"].append({"asset": m})
    for m in missing_meta_other:
        issues["ERR_MISSING_META"].append({"asset": m})
    for s in shaders.values():
        if s["dummy_shader_text_exporter"]:
            issues["ERR_SHADER_DUMMY_STUB"].append({"path": next(k for k, v in shaders.items() if v is s),
                                                    "name": s["name"], "guid": s["guid"]})
    for m in materials:
        if not m["shader"]:
            issues["ERR_MATERIAL_SHADER_UNRESOLVED"].append({"path": m["path"], "shader_guid": m["shader_guid"]})
        elif m["shader"]["dummy_shader_text_exporter"]:
            issues["ERR_MATERIAL_SHADER_DUMMY_STUB"].append({"path": m["path"], "shader": m["shader"]["path"]})
        for t in m["unresolved_texture_refs"]:
            issues["ERR_MATERIAL_TEXTURE_UNRESOLVED"].append({"path": m["path"], "property": t["property"], "guid": t["guid"]})
        for t in m["placeholder_texture_refs"]:
            if placeholder_class.get(t["target"]) == "TMP_dynamic_font_cleared_atlas":
                issues["INFO_MATERIAL_REF_DYNAMIC_CLEARED_TMP_ATLAS"].append(
                    {"path": m["path"], "property": t["property"], "target": t["target"]})
            else:
                issues["ERR_MATERIAL_TEXTURE_PLACEHOLDER"].append(
                    {"path": m["path"], "property": t["property"], "target": t["target"]})
    for f in tmp_fonts:
        for code in f["issues"]:
            if code.startswith(("ERR_", "WARN_", "INFO_")):
                issues[code].append({"path": f["path"], "name": f["name"]})
    for s in tmp_sprites:
        for code in s["issues"]:
            issues[code].append({"path": s["path"], "name": s["name"]})
    for p in placeholder_pngs:
        if p["classification"] == "PLACEHOLDER_UNCLASSIFIED":
            issues["WARN_PLACEHOLDER_PNG_UNCLASSIFIED"].append({"path": p["path"], "guid": p["guid"]})
        elif p["classification"] == "TMP_FONT_ATLAS_NOT_CLEARED":
            issues["ERR_PLACEHOLDER_TMP_ATLAS_NOT_CLEARED"].append({"path": p["path"], "guid": p["guid"]})
    for m in missing_scripts:
        issues["ERR_MISSING_SCRIPT_GUID"].append(m)
    for m in scriptless:
        issues["WARN_SCRIPTLESS_MONOBEHAVIOUR"].append(m)
    if tmp_settings and not tmp_settings["all_resolved"]:
        issues["ERR_TMP_SETTINGS_UNRESOLVED"].append(tmp_settings["path"])

    # Render/font field references (m_LightingDataAsset / m_LightingSettings / m_Font)
    render_field_summary = {}
    for field in sorted(render_ref_fields):
        entries = render_ref_fields[field]
        by_status = defaultdict(int)
        by_target = defaultdict(int)
        for e in entries:
            by_status[e["status"]] += 1
            if e["status"] == "builtin":
                by_target[f"builtin:{e.get('builtin')}:fileID={e.get('fileID')}"] += 1
            elif e["status"] == "resolved":
                by_target[f"{e.get('target_kind')}:{e.get('target')}"] += 1
            elif e["status"] == "unresolved":
                by_target[f"unresolved:{e.get('guid')}"] += 1
                issues["ERR_UNRESOLVED_RENDER_REF"].append({"field": field, **e})
            elif e["status"] in ("unparsed", "local_reference"):
                issues["WARN_UNPARSED_OR_LOCAL_RENDER_REF"].append({"field": field, **e})
        render_field_summary[field] = {
            "total": len(entries),
            "by_status": dict(sorted(by_status.items())),
            "by_target": dict(sorted(by_target.items())),
            "unresolved": [e for e in entries if e["status"] == "unresolved"],
        }

    errors = sum(len(v) for k, v in issues.items() if k.startswith("ERR_"))
    warnings = sum(len(v) for k, v in issues.items() if k.startswith("WARN_"))
    infos = sum(len(v) for k, v in issues.items() if k.startswith("INFO_"))

    result = {
        "schema": SCHEMA,
        "summary": {
            "assets_total": len(asset_files),
            "metas_total": len(meta_files),
            "meta_guids_unique": len(guids),
            "folder_metas": len(folder_metas),
            "duplicate_guid_count": len(duplicate_guids),
            "orphan_or_bad_meta_count": len(meta_errors),
            "missing_meta_count": len(missing_meta),
            "missing_meta_cs_scripts": len(missing_meta_cs),
            "missing_meta_other": len(missing_meta_other),
            "text_assets_scanned": len(yaml_files_scan),
            "external_guid_ref_total": ref_total,
            "unresolved_guid_unique": len(unresolved),
            "unresolved_guid_occurrences": sum(len(v) for v in unresolved.values()),
            "materials_total": len(materials),
            "materials_shader_resolved": sum(1 for m in materials if m["shader"]),
            "materials_shader_dummy_stub": sum(1 for m in materials if m["shader"] and m["shader"]["dummy_shader_text_exporter"]),
            "materials_texture_refs_total": sum(len(m["texture_refs"]) for m in materials),
            "materials_texture_refs_unresolved": sum(len(m["unresolved_texture_refs"]) for m in materials),
            "materials_texture_refs_placeholder": sum(len(m["placeholder_texture_refs"]) for m in materials),
            "materials_texture_refs_cleared_tmp_atlas": sum(
                1 for m in materials for t in m["placeholder_texture_refs"]
                if placeholder_class.get(t["target"]) == "TMP_dynamic_font_cleared_atlas"),
            "shaders_total": len(shaders),
            "shaders_dummy_stub": sum(1 for s in shaders.values() if s["dummy_shader_text_exporter"]),
            "shaders_real": sum(1 for s in shaders.values() if not s["dummy_shader_text_exporter"]),
            "tmp_font_assets_total": len(tmp_fonts),
            "tmp_font_assets_static": sum(1 for f in tmp_fonts if f["atlas_population_mode"] == 0),
            "tmp_font_assets_dynamic": sum(1 for f in tmp_fonts if f["atlas_population_mode"] == 1),
            "tmp_font_assets_dynamic_cleared_1x1": sum(1 for f in tmp_fonts if "INFO_DYNAMIC_ATLAS_CLEARED_ON_BUILD" in f["issues"]),
            "tmp_font_assets_dynamic_source_ref_resolved": sum(
                1 for f in tmp_fonts if f["atlas_population_mode"] == 1 and f["source_font_ref"] and f["source_font_ref"]["resolved"]),
            "tmp_font_assets_source_guid_mismatch": sum(1 for f in tmp_fonts if "WARN_TMP_SOURCE_FONT_GUID_MISMATCH" in f["issues"]),
            "tmp_font_assets_creation_guid_mismatch": sum(1 for f in tmp_fonts if "WARN_TMP_CREATION_SOURCE_FONT_GUID_MISMATCH" in f["issues"]),
            "tmp_font_assets_static_with_glyphs": sum(
                1 for f in tmp_fonts if f["atlas_population_mode"] == 0 and f["glyph_count"] > 0 and f["character_count"] > 0),
            "tmp_font_assets_creation_referenced_guid_stale": sum(
                1 for f in tmp_fonts if "INFO_TMP_CREATION_REFERENCED_FONT_GUID_STALE" in f["issues"]),
            "tmp_sprite_assets_total": len(tmp_sprites),
            "tmp_sprite_assets_with_entries": sum(
                1 for s in tmp_sprites if s["sprite_character_count"] > 0 and s["sprite_glyph_count"] > 0),
            "tmp_settings_resolved": bool(tmp_settings and tmp_settings["all_resolved"]),
            "fonts_total": len(fonts),
            "png_total": len(pngs),
            "placeholder_1x1_png_total": len(placeholder_pngs),
            "placeholder_1x1_classified_tmp_cleared": sum(
                1 for p in placeholder_pngs if p["classification"] == "TMP_dynamic_font_cleared_atlas"),
            "placeholder_1x1_classified_intentional_sprite": sum(
                1 for p in placeholder_pngs if p["classification"].startswith("intentional_1x1")),
            "placeholder_1x1_unclassified": sum(
                1 for p in placeholder_pngs if p["classification"] == "PLACEHOLDER_UNCLASSIFIED"),
            "missing_script_guid_docs": len(missing_scripts),
            "scriptless_monobehaviour_docs": len(scriptless),
            "monobehaviour_docs_scanned": len(doc_monobehaviours),
            "render_ref_fields": {k: v["by_status"] for k, v in render_field_summary.items()},
            "issues_summary": {"errors": errors, "warnings": warnings, "infos": infos},
        },
        "issues": {k: v for k, v in sorted(issues.items())},
        "render_ref_fields": render_field_summary,
        "shader_meta_guids": {k: v["guid"] for k, v in sorted(shaders.items())},
        "materials": materials,
        "shaders": {k: v for k, v in sorted(shaders.items())},
        "tmp_font_assets": sorted(tmp_fonts, key=lambda x: x["path"]),
        "tmp_sprite_assets": sorted(tmp_sprites, key=lambda x: x["path"]),
        "tmp_settings": tmp_settings,
        "fonts": sorted(fonts, key=lambda x: x["path"]),
        "placeholder_pngs": sorted(placeholder_pngs, key=lambda x: x["path"]),
        "missing_scripts": sorted(missing_scripts, key=lambda x: (x["file"], x["component_fileID"])),
        "scriptless_monobehaviours": sorted(scriptless, key=lambda x: (x["file"], x["component_fileID"])),
        "unresolved_guid_locations": {k: v for k, v in sorted(unresolved.items())},
    }
    return result


DETAIL_ISSUE_CODES = {
    "ERR_UNRESOLVED_GUID",
    "ERR_MISSING_SCRIPT_GUID",
    "ERR_UNRESOLVED_RENDER_REF",
    "WARN_SCRIPTLESS_MONOBEHAVIOUR",
    "WARN_UNPARSED_OR_LOCAL_RENDER_REF",
    "ERR_TMP_SETTINGS_UNRESOLVED",
    "ERR_DUPLICATE_GUID",
    "ERR_MISSING_GUID",
    "ERR_ORPHAN_META",
    "ERR_MISSING_META",
}


def compact_report(r):
    """Deterministic compact JSON evidence (no bulk shader/material arrays)."""
    issues = {}
    for code, items in r["issues"].items():
        if code in DETAIL_ISSUE_CODES:
            issues[code] = {"count": len(items), "items": items}
        else:
            samples = []
            for it in items[:12]:
                samples.append({k: it[k] for k in ("path", "name", "asset", "guid", "target", "shader", "property")
                                if k in it})
            issues[code] = {"count": len(items), "samples": samples}
    tf = []
    for f in r["tmp_font_assets"]:
        tf.append({
            "path": f["path"], "guid": f["guid"], "name": f["name"],
            "mode": f["mode_name"], "atlas_population_mode": f["atlas_population_mode"],
            "clear_dynamic_data_on_build": f["clear_dynamic_data_on_build"],
            "glyph_count": f["glyph_count"], "character_count": f["character_count"],
            "atlas_width": f["atlas_width"], "atlas_height": f["atlas_height"],
            "atlases": [{"guid": a["guid"], "target": a["target"], "resolved": a["resolved"],
                         "placeholder_1x1": a["placeholder_1x1"], "isReadable": a["isReadable"],
                         "png": a["png"]} for a in f["atlases"]],
            "material": f["material"],
            "source_font_ref": f["source_font_ref"],
            "stored_source_font_guid": f["stored_source_font_guid"],
            "creation_source_font_guid": f["creation_source_font_guid"],
            "stored_matches_ref": f["stored_source_font_guid_matches_ref"],
            "creation_matches_ref": f["creation_source_font_guid_matches_ref"],
            "referenced_font_asset_guid": f["referenced_font_asset_guid"],
            "referenced_font_asset_guid_resolves": f["referenced_font_asset_guid_resolves"],
            "fallbacks": f["fallbacks"], "issues": f["issues"],
        })
    return {
        "schema": r["schema"],
        "summary": r["summary"],
        "issues": issues,
        "render_ref_fields": r["render_ref_fields"],
        "tmp_settings": r["tmp_settings"],
        "tmp_font_assets": tf,
        "tmp_sprite_assets": r["tmp_sprite_assets"],
        "fonts": r["fonts"],
        "placeholder_pngs": r["placeholder_pngs"],
        "missing_scripts": r["missing_scripts"],
        "scriptless_monobehaviours": r["scriptless_monobehaviours"],
        "unresolved_guid_locations": r["unresolved_guid_locations"],
        "shader_stub_names": sorted(v["name"] for v in r["shaders"].values()
                                    if v["dummy_shader_text_exporter"]),
    }


def print_summary(r):
    s = r["summary"]
    print(f"schema: {r['schema']}")
    print(f"assets={s['assets_total']} metas={s['metas_total']} unique_guids={s['meta_guids_unique']} "
          f"dup_guid={s['duplicate_guid_count']} orphan_meta={s['orphan_or_bad_meta_count']} "
          f"missing_meta={s['missing_meta_count']} (cs_scripts={s['missing_meta_cs_scripts']} other={s['missing_meta_other']})")
    print(f"guid_refs={s['external_guid_ref_total']} unresolved_unique={s['unresolved_guid_unique']} "
          f"unresolved_occurrences={s['unresolved_guid_occurrences']}")
    for g, locs in r["unresolved_guid_locations"].items():
        print(f"  unresolved {g}: {len(locs)} occurrence(s)")
        for loc in locs[:8]:
            print(f"    {loc['file']}:{loc['line']} field={loc['field']} fileID={loc['fileID']} doc={loc['doc_class']}&{loc['doc_fileID']}")
    print(f"shaders={s['shaders_total']} dummy={s['shaders_dummy_stub']} real={s['shaders_real']}")
    print(f"materials={s['materials_total']} shader_resolved={s['materials_shader_resolved']} "
          f"shader_dummy={s['materials_shader_dummy_stub']} tex_refs={s['materials_texture_refs_total']} "
          f"tex_unresolved={s['materials_texture_refs_unresolved']} tex_placeholder={s['materials_texture_refs_placeholder']} "
          f"(cleared_tmp_atlas={s['materials_texture_refs_cleared_tmp_atlas']})")
    print(f"TMP fonts={s['tmp_font_assets_total']} static={s['tmp_font_assets_static']} dynamic={s['tmp_font_assets_dynamic']} "
          f"cleared_1x1={s['tmp_font_assets_dynamic_cleared_1x1']} static_with_glyphs={s['tmp_font_assets_static_with_glyphs']} "
          f"dynamic_source_resolved={s['tmp_font_assets_dynamic_source_ref_resolved']} "
          f"source_guid_mismatch={s['tmp_font_assets_source_guid_mismatch']} "
          f"creation_guid_mismatch={s['tmp_font_assets_creation_guid_mismatch']}")
    print(f"TMP sprites={s['tmp_sprite_assets_total']} with_entries={s['tmp_sprite_assets_with_entries']} "
          f"settings_resolved={s['tmp_settings_resolved']} fonts={s['fonts_total']} png={s['png_total']} "
          f"placeholder_1x1={s['placeholder_1x1_png_total']} "
          f"(tmp_cleared={s['placeholder_1x1_classified_tmp_cleared']} "
          f"intentional_sprite={s['placeholder_1x1_classified_intentional_sprite']} "
          f"unclassified={s['placeholder_1x1_unclassified']})")
    for field, summ in sorted(r["render_ref_fields"].items()):
        print(f"render ref field {field}: total={summ['total']} {summ['by_status']}")
    print(f"missing_script_guid_docs={s['missing_script_guid_docs']} scriptless_mb_docs={s['scriptless_monobehaviour_docs']}")
    print(f"issues: errors={s['issues_summary']['errors']} warnings={s['issues_summary']['warnings']} infos={s['issues_summary']['infos']}")
    for code, items in r["issues"].items():
        print(f"  [{code}] {len(items)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=r"C:\taming\UnityProject", help="Unity project root containing Assets/")
    ap.add_argument("--json", dest="json_out", help="Write full deterministic JSON report to this path")
    ap.add_argument("--summary-json", dest="summary_out", help="Write compact deterministic evidence JSON to this path")
    ap.add_argument("--strict", action="store_true", help="Exit 1 when errors > 0")
    ap.add_argument("--quiet", action="store_true", help="Do not print summary")
    args = ap.parse_args(argv)
    if not os.path.isdir(args.project):
        print(f"ERROR: project not found: {args.project}", file=sys.stderr)
        return 2
    result = scan_project(args.project)
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        data = json.dumps(result, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(data)
    if args.summary_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.summary_out)), exist_ok=True)
        data = json.dumps(compact_report(result), indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        with open(args.summary_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(data)
    if not args.quiet:
        print_summary(result)
    if args.strict and result["summary"]["issues_summary"]["errors"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
