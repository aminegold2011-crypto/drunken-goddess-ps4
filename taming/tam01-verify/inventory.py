#!/usr/bin/env python3
"""Independent Taming Unity export inventory + blocker verifier (agent-45, tam01 helper).

This is an independent implementation (does not import or write taming/bootstrap
or taming/tam01).  It reads the prepared UnityProject, the inner export zip
(served straight from the outer artifact), the export log, the pinned public CI
repo checkout and the RoslynCheck summaries, then emits one deterministic JSON
document (no host paths, no timestamps) used as an evidence baseline and check.

Usage (generate baseline):
  python taming/tam01-verify/inventory.py \
      --project C:\\taming-verify-a45\\UnityProject \
      --inner-export-zip C:\\taming-verify-a45\\export\\taming-unity-export.zip \
      --scripts-zip C:\\taming-verify-a45\\scripts\\taming-scripts.zip \
      --export-log C:\\taming-verify-a45\\export\\export.log \
      --ci-repo C:\\taming-verify-a45\\ci-repo \
      --roslyn-dir taming/tam01-verify/evidence \
      --out taming/tam01-verify/baseline_inventory.json

Verify (rebuilds in memory and compares with baseline, exit 1 on drift):
  python taming/tam01-verify/inventory.py <same args> --check

Unit tests (synthetic fixtures, no game data):
  python -m unittest discover -s taming/tam01-verify -p "test_*.py" -v
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

SCHEMA = "taming-tam01-verify-a45/v1"
HERE = Path(__file__).resolve().parent
DEFAULT_BASELINE = HERE / "baseline_inventory.json"

EXPECTED_UNITY_VERSION = "6000.0.85f1"
BUILTIN_GUIDS = {
    "0000000000000000e000000000000000",
    "0000000000000000f000000000000000",
}
DROPPED_FILES = [
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
]
EXPECTED_SCENES = [
    "Assets/Scenes/OpeningTitle.unity",
    "Assets/Scenes/StartMenu.unity",
    "Assets/Scenes/Opening.unity",
    "Assets/Scenes/Lobby.unity",
    "Assets/Scenes/MassageRoom.unity",
    "Assets/Scenes/Reception.unity",
    "Assets/Scenes/DateSkip.unity",
    "Assets/LockerMiniGame/Scenes/LockerMiniGame.unity",
    "Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity",
]
EXPECTED_MISSING_CS_META = [
    "Assets/Editor/iOSBuild.cs",
    "Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenCYInstruction.cs",
    "Assets/Scripts/Assembly-CSharp/ArinTolerance.cs",
    "Assets/Scripts/Assembly-CSharp/CustomerSlot.cs",
    "Assets/Scripts/Assembly-CSharp/Dialogue.cs",
    "Assets/Scripts/Assembly-CSharp/LoadingType.cs",
    "Assets/Scripts/Assembly-CSharp/LockerData.cs",
    "Assets/Scripts/Assembly-CSharp/LockerType.cs",
    "Assets/Scripts/Assembly-CSharp/MassagePartProgress.cs",
    "Assets/Scripts/Assembly-CSharp/PartNeglect.cs",
    "Assets/Scripts/Assembly-CSharp/PlayerData.cs",
]

# Marker definitions (documented; exact regexes so numbers are reproducible).
MARKER_REGEXES = [
    ("il_comment", re.compile(r"//IL_[0-9A-Fa-f]+:")),
    ("expected_but_got", re.compile(r"//IL_[0-9A-Fa-f]+:\s*Expected\b")),
    ("unknown_result_type", re.compile(r"Unknown result type")),
    ("error_near_il", re.compile(r"/\*Error near IL_[0-9A-Fa-f]+:")),
    ("stack_underflow", re.compile(r"Stack underflow")),
    ("void_local_stack_underflow", re.compile(
        r"^[ \t]*void\s+\w+\s*=\s*/\*Error near IL_[0-9A-Fa-f]+: Stack underflow\*/;[ \t]*$", re.M)),
    ("method_not_found", re.compile(r"Method not found @")),
    ("unmanaged_memory_load", re.compile(r"Unmanaged memory load")),
    ("unsafe_modifier", re.compile(r"\bunsafe\b")),
    ("ldftn", re.compile(r"ldftn")),
    ("bogus_ctor_002Ector", re.compile(r"_002Ector")),
]
IL_MARKER_KEYS = {
    "il_comment", "expected_but_got", "unknown_result_type", "error_near_il",
    "stack_underflow", "method_not_found", "unmanaged_memory_load", "ldftn",
    "bogus_ctor_002Ector", "unsafe_modifier",
}
YAML_EXTS = {
    ".unity", ".prefab", ".mat", ".asset", ".controller", ".anim",
    ".overrideController", ".mask", ".playable", ".physicsMaterial2D", ".preset",
    ".spriteatlas", ".shadervariants", ".lighting", ".renderTexture", ".flare",
    ".fontsettings", ".guiskin", ".cubemap", ".mixer",
}
PACKAGE_KEYWORDS = [
    "UnityEngine.UI",
    "TMPro",
    "UnityEngine.InputSystem",
    "UnityEngine.Rendering.Universal",
    "UnityEngine.U2D.Animation",
    "UnityEngine.U2D",
    "DG.Tweening",
    "Spine",
    "UnityEngine.EventSystems",
    "UnityEngine.Video",
    "UnityEngine.Audio",
    "UnityEngine.Burst",
    "Unity.Collections",
    "Unity.Mathematics",
]


# ---------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def rel_posix(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def tree_digest(root: Path, exclude_top=("Library",)) -> dict:
    root = root.resolve()
    entries = []
    total = 0
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        if rel_dir == ".":
            dirnames[:] = [d for d in dirnames if d not in exclude_top]
        dirnames.sort()
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            if p.is_symlink():
                continue
            rel = p.relative_to(root).as_posix()
            size = p.stat().st_size
            entries.append((rel, size, sha256_file(p)))
            total += size
    h = hashlib.sha256()
    for rel, size, digest in entries:
        h.update(f"{rel}\0{size}\0{digest}\n".encode("utf-8"))
    return {"files": len(entries), "bytes": total, "sha256": h.hexdigest()}


def count_markers(text: str) -> dict:
    out = {}
    for key, rx in MARKER_REGEXES:
        n = len(rx.findall(text))
        if n:
            out[key] = n
    return out


def classify_script_text(text: str, markers: dict | None = None) -> str:
    markers = count_markers(text) if markers is None else markers
    if "Dummy class." in text:
        return "dummy_stub"
    if text.strip() == "":
        return "empty_decompile_failed"
    if markers.get("error_near_il") or markers.get("stack_underflow"):
        return "syntax_invalid_il"
    if any(k in markers for k in IL_MARKER_KEYS):
        return "il_damaged_semantic"
    return "clean_or_semantic_risk"


def parse_meta_guid(text: str) -> str | None:
    m = re.search(r"^guid:\s*([0-9a-fA-F]{32})\s*$", text, re.M)
    return m.group(1).lower() if m else None


def parse_script_dir(script_dir: Path) -> list[dict]:
    rows = []
    if not script_dir.is_dir():
        return rows
    for p in sorted(script_dir.rglob("*.cs"), key=lambda x: x.as_posix()):
        raw = p.read_bytes()
        text = raw.decode("utf-8", "replace")
        markers = count_markers(text)
        rows.append({
            "file": rel_posix(p, script_dir),
            "bytes": len(raw),
            "lines": 0 if raw == b"" else text.count("\n") + (0 if text.endswith("\n") else 1),
            "sha256": sha256_bytes(raw),
            "category": classify_script_text(text, markers),
            "markers": markers,
        })
    return rows


def summarize_script_rows(rows: list[dict]) -> dict:
    cats = collections.Counter(r["category"] for r in rows)
    marker_files = collections.defaultdict(list)
    marker_totals = collections.Counter()
    for r in rows:
        for k, n in r["markers"].items():
            marker_files[k].append(r["file"])
            marker_totals[k] += n
    def files_in(*cats_):
        return sorted(r["file"] for r in rows if r["category"] in cats_)
    return {
        "total": len(rows),
        "total_bytes": sum(r["bytes"] for r in rows),
        "category_counts": dict(sorted(cats.items())),
        "category_bytes": {
            c: sum(r["bytes"] for r in rows if r["category"] == c)
            for c in sorted(cats)
        },
        "files_by_category": {
            c: files_in(c) for c in sorted(cats)
        },
        "dummy_stub_files": files_in("dummy_stub"),
        "empty_decompile_failed_files": files_in("empty_decompile_failed"),
        "syntax_invalid_il_files": files_in("syntax_invalid_il"),
        "il_damaged_semantic_files": files_in("il_damaged_semantic"),
        "clean_or_semantic_risk_files": files_in("clean_or_semantic_risk"),
        "il_warning_files": files_in(
            "syntax_invalid_il", "il_damaged_semantic"
        ),
        "marker_totals": dict(sorted(marker_totals.items())),
        "marker_file_counts": {k: len(v) for k, v in sorted(marker_files.items())},
        "files": rows,
    }


# ---------------------------------------------------------------------------
# Unity YAML document helpers (scenes/prefabs)
# ---------------------------------------------------------------------------
DOC_HEADER_RE = re.compile(r"^--- !u!(\d+) &(-?\d+)(?: stripped)?\s*$")


def split_unity_docs(text: str) -> list[dict]:
    lines = text.splitlines()
    headers = []
    for i, line in enumerate(lines):
        m = DOC_HEADER_RE.match(line)
        if m:
            headers.append((i, m.group(1), m.group(2)))
    docs = []
    for idx, (start, cls, fid) in enumerate(headers):
        end = headers[idx + 1][0] if idx + 1 < len(headers) else len(lines)
        body = "\n".join(lines[start:end])
        docs.append({
            "class_id": cls,
            "file_id": fid,
            "start_line": start + 1,  # 1-based
            "end_line": end,          # 1-based
            "body": body,
        })
    return docs


def doc_game_object_id(doc: dict) -> str | None:
    m = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", doc["body"])
    return m.group(1) if m else None


def doc_name(doc: dict) -> str | None:
    m = re.search(r"^  m_Name: (.*)$", doc["body"], re.M)
    return m.group(1).strip() if m else None


def scan_script_refs_in_yaml(path: Path) -> dict:
    text = read_text(path)
    docs = split_unity_docs(text)
    names = {}
    for d in docs:
        if d["class_id"] == "1":
            names[d["file_id"]] = doc_name(d)
    missing, unresolved = [], []
    mono = 0
    for d in docs:
        if d["class_id"] != "114":
            continue
        mono += 1
        m = re.search(r"m_Script: \{fileID: (-?\d+)(?:, guid: ([0-9a-fA-F]{32}), type: (\d+))?\}", d["body"])
        if not m:
            continue
        fid = m.group(1)
        guid = (m.group(2) or "").lower()
        go_id = doc_game_object_id(d)
        if fid == "0":
            missing.append({
                "component_fileID": d["file_id"],
                "game_object_fileID": go_id,
                "game_object_name": names.get(go_id) if go_id else None,
            })
        elif guid and guid not in BUILTIN_GUIDS:
            unresolved.append({
                "component_fileID": d["file_id"],
                "game_object_fileID": go_id,
                "game_object_name": names.get(go_id) if go_id else None,
                "script_guid": guid,
            })
    return {
        "docs": len(docs),
        "mono_behaviours": mono,
        "missing_script_refs": missing,
        "candidate_script_refs": unresolved,  # resolved against meta map by caller
    }


# ---------------------------------------------------------------------------
# sections
# ---------------------------------------------------------------------------
def scripts_section(project: Path, roslyn: dict | None) -> dict:
    ac_rows = parse_script_dir(project / "Assets" / "Scripts" / "Assembly-CSharp")
    fp_rows = parse_script_dir(project / "Assets" / "Plugins" / "Assembly-CSharp-firstpass")
    ac = summarize_script_rows(ac_rows)
    fp = summarize_script_rows(fp_rows)
    # Cross-check against Roslyn per-file error lists when available.
    if roslyn:
        ac_err_files = roslyn["assembly_csharp"].get("per_file", {})
        fp_err_files = roslyn["assembly_csharp_firstpass"].get("per_file", {})
        syn_ids = {"CS1525", "CS1547"}
        ac_syn = sorted(f for f, row in ac_err_files.items()
                        if any(k in row.get("by_id", {}) for k in syn_ids))
        fp_syn = sorted(f for f, row in fp_err_files.items()
                        if any(k in row.get("by_id", {}) for k in syn_ids))
        ac["roslyn_syntax_error_files"] = ac_syn
        fp["roslyn_syntax_error_files"] = fp_syn
        ac["roslyn_syntax_matches_markers"] = ac_syn == ac["syntax_invalid_il_files"]
        fp["roslyn_syntax_matches_markers"] = fp_syn == fp["syntax_invalid_il_files"]
        for row in ac["files"]:
            r = ac_err_files.get(row["file"])
            row["roslyn_errors"] = r.get("errors", 0) if r else 0
            row["roslyn_by_id"] = r.get("by_id", {}) if r else {}
        for row in fp["files"]:
            r = fp_err_files.get(row["file"])
            row["roslyn_errors"] = r.get("errors", 0) if r else 0
            row["roslyn_by_id"] = r.get("by_id", {}) if r else {}
    editor_cs = project / "Assets" / "Editor" / "iOSBuild.cs"
    return {
        "assembly_csharp": ac,
        "assembly_csharp_firstpass": fp,
        "editor_iOSBuild": {
            "exists": editor_cs.is_file(),
            "bytes": editor_cs.stat().st_size if editor_cs.is_file() else None,
            "sha256": sha256_file(editor_cs) if editor_cs.is_file() else None,
            "lf_sha256": sha256_bytes(editor_cs.read_bytes().replace(b"\r\n", b"\n")) if editor_cs.is_file() else None,
            "has_crlf": (b"\r\n" in editor_cs.read_bytes()) if editor_cs.is_file() else None,
        },
    }


def missing_meta_section(project: Path) -> dict:
    assets = project / "Assets"
    metas = sorted(rel_posix(p, project) for p in assets.rglob("*.meta"))
    asset_files = sorted(
        rel_posix(p, project) for p in assets.rglob("*")
        if p.is_file() and p.suffix != ".meta"
    )
    missing_meta = [rel for rel in asset_files if not (project / (rel + ".meta")).is_file()]
    cs_missing = [rel for rel in missing_meta if rel.endswith(".cs")]
    return {
        "assets_files_total": len(asset_files) + len(metas),
        "assets_non_meta_files": len(asset_files),
        "meta_files": len(metas),
        "assets_without_meta": missing_meta,
        "cs_without_meta": cs_missing,
        "cs_without_meta_matches_expected_11": cs_missing == EXPECTED_MISSING_CS_META,
    }


def scripts_artifact_section(project: Path | None, scripts_zip: Path | None) -> dict | None:
    if scripts_zip is None or not scripts_zip.is_file():
        return None
    with zipfile.ZipFile(scripts_zip) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        out = {
            "zip_sha256": sha256_file(scripts_zip),
            "zip_bytes": scripts_zip.stat().st_size,
            "entries_files": len(names),
            "top_level": sorted({n.split("/")[0] for n in names}),
            "cs_files": sum(1 for n in names if n.endswith(".cs")),
            "meta_files": sum(1 for n in names if n.endswith(".meta")),
        }
        if project is None:
            return out
        identical, changed, absent = [], [], []
        for n in sorted(names):
            p = project / n
            if not p.is_file():
                absent.append(n)
                continue
            raw = zf.read(n)
            proj = p.read_bytes()
            if raw == proj:
                identical.append(n)
            else:
                changed.append({
                    "file": n,
                    "artifact_bytes": len(raw),
                    "project_bytes": len(proj),
                    "artifact_sha256": sha256_bytes(raw),
                    "project_sha256": sha256_bytes(proj),
                    "artifact_has_crlf": b"\r\n" in raw,
                    "project_has_crlf": b"\r\n" in proj,
                })
        project_files = []
        for dirpath, dirnames, filenames in os.walk(project):
            rel_dir = os.path.relpath(dirpath, project)
            if rel_dir == ".":
                dirnames[:] = [d for d in dirnames if d != "Library"]
            dirnames.sort()
            for fn in sorted(filenames):
                project_files.append(rel_posix(Path(dirpath) / fn, project))
        name_set = set(names)
        not_in_artifact = [rel for rel in project_files if rel not in name_set]
        out.update({
            "vs_project_identical": len(identical),
            "vs_project_changed": changed,
            "vs_project_absent": absent,
            "project_files_not_in_artifact": len(not_in_artifact),
        })
    return out


def guids_section(project: Path, inner_zip: Path | None) -> dict:
    assets = project / "Assets"
    meta_map: dict[str, str] = {}
    dup: dict[str, list[str]] = {}
    meta_count = 0
    for p in sorted(assets.rglob("*.meta")):
        meta_count += 1
        guid = parse_meta_guid(read_text(p))
        if guid:
            dup.setdefault(guid, []).append(rel_posix(p, project))
            meta_map.setdefault(guid, rel_posix(p, project)[:-5])
    duplicate_guids = {g: v for g, v in dup.items() if len(v) > 1}
    ref_re = re.compile(r"guid:\s*([0-9a-fA-F]{32})")
    total_refs = 0
    resolved_refs = 0
    builtin_counts = collections.Counter()
    unresolved = []
    files_scanned = 0
    for p in sorted(assets.rglob("*")):
        if not p.is_file() or p.suffix not in YAML_EXTS:
            continue
        files_scanned += 1
        rel = rel_posix(p, project)
        text = read_text(p)
        lines = text.splitlines()
        docs = None
        if p.suffix in (".unity", ".prefab"):
            docs = split_unity_docs(text)
            names = {d["file_id"]: doc_name(d) for d in docs if d["class_id"] == "1"}
        for i, line in enumerate(lines, 1):
            for m in ref_re.finditer(line):
                g = m.group(1).lower()
                total_refs += 1
                if g in BUILTIN_GUIDS:
                    builtin_counts[g] += 1
                elif g in meta_map:
                    resolved_refs += 1
                else:
                    ctx = None
                    if docs:
                        for d in docs:
                            if d["start_line"] <= i <= d["end_line"]:
                                go = doc_game_object_id(d)
                                ctx = {
                                    "doc_file_id": d["file_id"],
                                    "doc_class": d["class_id"],
                                    "game_object_fileID": go,
                                    "game_object_name": names.get(go) if go else None,
                                }
                                break
                    unresolved.append({"file": rel, "line": i, "guid": g, "context": ctx})
    raw_meta_count = None
    raw_meta_with_guid = None
    if inner_zip is not None and inner_zip.is_file():
        with zipfile.ZipFile(inner_zip) as zf:
            raw_metas = [n for n in zf.namelist()
                         if n.startswith("taming/ExportedProject/") and n.endswith(".meta")]
            raw_meta_count = len(raw_metas)
            raw_meta_with_guid = sum(
                1 for n in raw_metas
                if re.search(rb"^guid:\s*[0-9a-fA-F]{32}", zf.read(n), re.M)
            )
    return {
        "meta_files_under_assets": meta_count,
        "unique_guids": len(meta_map),
        "duplicate_guid_count": len(duplicate_guids),
        "duplicate_guids": duplicate_guids,
        "raw_zip_meta_count": raw_meta_count,
        "raw_zip_meta_with_guid": raw_meta_with_guid,
        "yaml_files_scanned": files_scanned,
        "guid_refs_total": total_refs,
        "guid_refs_resolved": resolved_refs,
        "builtin_refs": dict(sorted(builtin_counts.items())),
        "builtin_refs_total": sum(builtin_counts.values()),
        "unresolved_non_builtin": unresolved,
        "unresolved_non_builtin_count": len(unresolved),
        "unresolved_non_builtin_guids": sorted({u["guid"] for u in unresolved}),
    }


def scenes_section(project: Path, meta_map: dict[str, str]) -> dict:
    ebs = project / "ProjectSettings" / "EditorBuildSettings.asset"
    listed = []
    if ebs.is_file():
        text = read_text(ebs)
        entry_re = re.compile(
            r"-\s+enabled:\s*(\d)\s*\n\s+path:\s*(Assets/[^\n]+?\.unity)\s*\n\s+guid:\s*([0-9a-fA-F]{32})"
        )
        for m in entry_re.finditer(text):
            listed.append({
                "enabled": int(m.group(1)),
                "path": m.group(2).strip(),
                "guid": m.group(3).lower(),
            })
    build = []
    for idx, ent in enumerate(listed):
        p = project / ent["path"]
        meta = project / (ent["path"] + ".meta")
        row = {
            "build_index": idx,
            "path": ent["path"],
            "enabled": ent["enabled"],
            "exists": p.is_file(),
            "meta_present": meta.is_file(),
            "meta_guid_matches": bool(meta.is_file() and parse_meta_guid(read_text(meta)) == ent["guid"]),
        }
        if p.is_file():
            raw = p.read_bytes()
            text = raw.decode("utf-8", "replace")
            refs = scan_script_refs_in_yaml(p)
            unresolved = [r for r in refs["candidate_script_refs"] if r["script_guid"] not in meta_map]
            row.update({
                "bytes": len(raw),
                "lines": text.count("\n") + (0 if text.endswith("\n") or text == "" else 1),
                "sha256": sha256_bytes(raw),
                "docs": refs["docs"],
                "mono_behaviours": refs["mono_behaviours"],
                "missing_script_refs": refs["missing_script_refs"],
                "unresolved_script_refs": unresolved,
            })
        build.append(row)
    all_scenes = sorted(rel_posix(p, project) for p in (project / "Assets").rglob("*.unity"))
    listed_paths = [e["path"] for e in listed]
    prefabs = []
    for p in sorted((project / "Assets").rglob("*.prefab")):
        refs = scan_script_refs_in_yaml(p)
        unresolved = [r for r in refs["candidate_script_refs"] if r["script_guid"] not in meta_map]
        if refs["missing_script_refs"] or unresolved:
            prefabs.append({
                "path": rel_posix(p, project),
                "missing_script_refs": refs["missing_script_refs"],
                "unresolved_script_refs": unresolved,
            })
    return {
        "editor_build_settings_present": ebs.is_file(),
        "build_scene_count": len(listed),
        "build_scenes": build,
        "all_scene_files": all_scenes,
        "unlisted_scene_files": sorted(set(all_scenes) - set(listed_paths)),
        "missing_scene_files": sorted(set(listed_paths) - set(all_scenes)),
        "build_scenes_match_expected_9": listed_paths == EXPECTED_SCENES,
        "prefab_count": sum(1 for _ in (project / "Assets").rglob("*.prefab")),
        "prefabs_with_script_ref_issues": prefabs,
        "prefab_missing_script_refs_total": sum(len(x["missing_script_refs"]) for x in prefabs),
        "prefab_unresolved_script_refs_total": sum(len(x["unresolved_script_refs"]) for x in prefabs),
    }


def shaders_section(project: Path, meta_map: dict[str, str]) -> dict:
    shaders = []
    shader_paths = sorted((project / "Assets").rglob("*.shader"))
    for p in shader_paths:
        raw = p.read_bytes()
        text = raw.decode("utf-8", "replace")
        meta = p.with_name(p.name + ".meta")
        guid = parse_meta_guid(read_text(meta)) if meta.is_file() else None
        shaders.append({
            "path": rel_posix(p, project),
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
            "meta_present": meta.is_file(),
            "guid": guid,
            "dummy_stub": "//DummyShaderTextExporter" in text,
        })
    materials = sorted((project / "Assets").rglob("*.mat"))
    used = collections.Counter()
    mat_unresolved = []
    for p in materials:
        text = read_text(p)
        m = re.search(r"m_Shader:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-fA-F]{32}),\s*type:\s*(\d+)\}", text)
        if not m:
            mat_unresolved.append({"material": rel_posix(p, project), "reason": "no m_Shader ref"})
            continue
        guid = m.group(2).lower()
        if guid in meta_map:
            used[meta_map[guid]] += 1
        elif guid in BUILTIN_GUIDS:
            used["builtin:" + guid] += 1
        else:
            mat_unresolved.append({"material": rel_posix(p, project), "shader_guid": guid})
    used_project = {k: v for k, v in used.items() if not k.startswith("builtin:")}
    unused = sorted(s["path"] for s in shaders if s["path"] not in used_project)
    return {
        "shader_count": len(shaders),
        "shader_with_meta": sum(1 for s in shaders if s["meta_present"]),
        "dummy_stub_count": sum(1 for s in shaders if s["dummy_stub"]),
        "non_dummy_files": [s["path"] for s in shaders if not s["dummy_stub"]],
        "materials_total": len(materials),
        "materials_unresolved_shader": mat_unresolved,
        "distinct_shaders_referenced_by_materials": len(used_project),
        "shaders_unreferenced_by_materials": unused,
        "material_counts_by_shader": dict(sorted(used.items())),
        "shaders": shaders,
    }


def _meta_flags(text: str) -> dict:
    def last(pattern):
        ms = re.findall(pattern, text)
        return ms[-1] if ms else None
    plat_block = ""
    m = re.search(r"platformData:\n(.*?)\n  output:", text, re.S)
    if m:
        plat_block = m.group(1)
    platforms = dict(re.findall(r"^    (\w+):\n      enabled: (\d)", plat_block, re.M))
    editor = re.search(r"\n    Editor:\n      enabled: (\d)", plat_block)
    return {
        "any_enabled": platforms.get("Any"),
        "editor_enabled": editor.group(1) if editor else None,
        "platforms": platforms,
        "defineConstraints": last(r"defineConstraints:\s*(.*)"),
        "isPreloaded": last(r"isPreloaded:\s*(\d)"),
        "isExplicitlyReferenced": last(r"isExplicitlyReferenced:\s*(\d)"),
        "validateReferences": last(r"validateReferences:\s*(\d)"),
        "scriptingRuntimeVersion": last(r"scriptingRuntimeVersion:\s*(\d)"),
    }


def plugins_section(project: Path, inner_zip: Path | None) -> dict:
    plugins_dir = project / "Assets" / "Plugins"
    dlls = sorted(plugins_dir.rglob("*.dll"), key=lambda p: rel_posix(p, project))
    dll_rows = []
    raw_editor_zero = 0
    raw_meta_checked = 0
    zf = zipfile.ZipFile(inner_zip) if inner_zip is not None and inner_zip.is_file() else None
    try:
        for p in dlls:
            rel = rel_posix(p, project)
            meta = p.with_name(p.name + ".meta")
            flags = _meta_flags(read_text(meta)) if meta.is_file() else {}
            raw_meta_editor = None
            if zf is not None:
                raw_name = "taming/ExportedProject/" + rel + ".meta"
                try:
                    raw_text = zf.read(raw_name).decode("utf-8", "replace")
                    raw_meta_checked += 1
                    m = re.search(r"\n    Editor:\n      enabled: (\d)", raw_text)
                    raw_meta_editor = m.group(1) if m else None
                    if raw_meta_editor == "0":
                        raw_editor_zero += 1
                except KeyError:
                    raw_meta_editor = None
            dll_rows.append({
                "file": rel,
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
                "meta_present": meta.is_file(),
                "meta_raw_editor_enabled": raw_meta_editor,
                **flags,
            })
        game_assemblies = []
        if zf is not None:
            prefix = "taming/AuxiliaryFiles/GameAssemblies/"
            for name in sorted(zf.namelist()):
                if name.startswith(prefix) and name.endswith(".dll") and "/" not in name[len(prefix):]:
                    data = zf.read(name)
                    game_assemblies.append({
                        "name": name[len(prefix):],
                        "bytes": len(data),
                        "sha256": sha256_bytes(data),
                    })
    finally:
        if zf is not None:
            zf.close()
    plugin_by_name = {Path(r["file"]).name: r for r in dll_rows}
    ga_by_name = {r["name"]: r for r in game_assemblies}
    matching = sorted(set(plugin_by_name) & set(ga_by_name))
    identical = sorted(n for n in matching if plugin_by_name[n]["sha256"] == ga_by_name[n]["sha256"])
    dropped = {rel: (project / rel).exists() for rel in DROPPED_FILES}
    return {
        "plugin_dll_count": len(dll_rows),
        "plugin_dll_bytes": sum(r["bytes"] for r in dll_rows),
        "plugin_meta_count": sum(1 for r in dll_rows if r["meta_present"]),
        "editor_enabled_count": sum(1 for r in dll_rows if r["editor_enabled"] == "1"),
        "editor_disabled_files": [r["file"] for r in dll_rows if r["editor_enabled"] != "1"],
        "any_enabled_count": sum(1 for r in dll_rows if r["any_enabled"] == "1"),
        "raw_plugin_metas_checked": raw_meta_checked,
        "raw_plugin_metas_editor_enabled_0": raw_editor_zero,
        "define_constraints_nonempty": [r["file"] for r in dll_rows if r["defineConstraints"] not in ("[]", "", None)],
        "explicitly_referenced_count": sum(1 for r in dll_rows if r["isExplicitlyReferenced"] == "1"),
        "preloaded_count": sum(1 for r in dll_rows if r["isPreloaded"] == "1"),
        "dropped_files_present": dropped,
        "game_assemblies_count": len(game_assemblies),
        "game_assemblies_bytes": sum(r["bytes"] for r in game_assemblies),
        "game_assemblies": game_assemblies,
        "plugin_dlls_in_game_assemblies": len(matching),
        "plugin_dlls_byte_identical_in_game_assemblies": len(identical),
        "plugin_dlls_not_byte_identical": sorted(set(matching) - set(identical)),
        "dlls": dll_rows,
    }


def packages_section(project: Path, meta_map: dict[str, str], plugins: dict) -> dict:
    manifest = project / "Packages" / "manifest.json"
    deps = []
    if manifest.is_file():
        obj = json.loads(read_text(manifest))
        deps = sorted(obj.get("dependencies", {}).keys())
    usings = collections.Counter()
    using_files = collections.defaultdict(set)
    keyword_occ = collections.Counter()
    keyword_files = collections.defaultdict(set)
    cs_count = 0
    for p in sorted((project / "Assets").rglob("*.cs")):
        cs_count += 1
        rel = rel_posix(p, project)
        text = read_text(p)
        for m in re.finditer(r"^\s*using\s+([A-Za-z0-9_.]+)\s*;", text, re.M):
            usings[m.group(1)] += 1
            using_files[m.group(1)].add(rel)
        for kw in PACKAGE_KEYWORDS:
            n = text.count(kw)
            if n:
                keyword_occ[kw] += n
                keyword_files[kw].add(rel)
    settings = project / "ProjectSettings" / "GraphicsSettings.asset"
    gs_text = read_text(settings) if settings.is_file() else ""
    m = re.search(r"m_CustomRenderPipeline:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-fA-F]{32}),\s*type:\s*(\d+)\}", gs_text)
    rp_guid = m.group(2).lower() if m else None
    rp_asset = meta_map.get(rp_guid) if rp_guid else None
    gmap = re.search(r"m_RenderPipelineGlobalSettingsMap:\s*(.*)", gs_text)
    external_dlls = sorted(Path(r["file"]).name for r in plugins["dlls"])
    shaders = sorted(rel_posix(p, project) for p in (project / "Assets").rglob("*.shader"))
    inferred = [
        {"package": "com.unity.ugui", "confidence": "high",
         "evidence": "20 scripts mention UnityEngine.UI; UnityEngine.UI.dll plugin; TextMeshPro shaders/materials"},
        {"package": "com.unity.textmeshpro", "confidence": "high",
         "evidence": "32 scripts mention TMPro (29 under Assets/Scripts/Assembly-CSharp/TMPro + LobbyUIManager + firstpass); Unity.TextMeshPro.dll plugin; TextMeshPro shaders"},
        {"package": "com.unity.inputsystem", "confidence": "high",
         "evidence": "Unity.InputSystem.dll + Unity.InputSystem.ForUI.dll plugins; ProjectSettings activeInputHandler=2 (Both)"},
        {"package": "com.unity.render-pipelines.universal", "confidence": "high",
         "evidence": "GraphicsSettings.m_CustomRenderPipeline guid resolves to " + str(rp_asset) + "; UniversalRP.asset; URP runtime DLLs; UniversalRenderPipelineGlobalSettings.asset"},
        {"package": "com.unity.render-pipelines.core", "confidence": "high",
         "evidence": "Unity.RenderPipelines.Core.Runtime(.Shared).dll plugins; Hidden/CoreSRP/CoreCopy.shader and other core shaders"},
        {"package": "com.unity.burst", "confidence": "high",
         "evidence": "Unity.Burst.dll + Unity.Burst.Unsafe.dll plugins"},
        {"package": "com.unity.collections", "confidence": "high",
         "evidence": "Unity.Collections.dll + Unity.Collections.LowLevel.ILSupport.dll plugins"},
        {"package": "com.unity.mathematics", "confidence": "high",
         "evidence": "Unity.Mathematics.dll plugin"},
        {"package": "com.unity.2d.animation", "confidence": "high",
         "evidence": "Unity.2D.Animation.Runtime.dll plugin"},
        {"package": "com.unity.2d.spriteshape", "confidence": "high",
         "evidence": "Unity.2D.SpriteShape.Runtime.dll plugin"},
        {"package": "com.unity.2d.common", "confidence": "medium",
         "evidence": "Unity.2D.Common.Runtime.dll plugin (dependency of 2D packages)"},
    ]
    return {
        "manifest_present": manifest.is_file(),
        "manifest_dependencies": deps,
        "manifest_dependency_count": len(deps),
        "manifest_only_builtin_modules": all(d.startswith("com.unity.modules.") for d in deps),
        "packages_lock_present": (project / "Packages" / "packages-lock.json").is_file(),
        "cs_files_scanned": cs_count,
        "using_namespaces": dict(sorted(usings.items(), key=lambda kv: (-kv[1], kv[0]))),
        "using_file_counts": {k: len(v) for k, v in sorted(using_files.items())},
        "keyword_occurrences": {k: keyword_occ.get(k, 0) for k in PACKAGE_KEYWORDS},
        "keyword_file_counts": {k: len(keyword_files.get(k, ())) for k in PACKAGE_KEYWORDS},
        "external_plugin_dlls": external_dlls,
        "graphics_custom_render_pipeline": {
            "guid": rp_guid,
            "resolved_asset": rp_asset,
            "raw": m.group(0) if m else None,
            "global_settings_map_raw": gmap.group(1) if gmap else None,
        },
        "shader_count": len(shaders),
        "inferred_missing_packages": inferred,
        "inferred_missing_package_count": len(inferred),
    }


def settings_section(project: Path, meta_map: dict[str, str]) -> dict:
    ps_path = project / "ProjectSettings" / "ProjectSettings.asset"
    ps = read_text(ps_path) if ps_path.is_file() else ""
    def one(key):
        m = re.search(r"^\s*" + re.escape(key) + r":\s*(.*?)\s*$", ps, re.M)
        return m.group(1) if m else None
    keys = [
        "companyName", "productName", "bundleVersion", "applicationIdentifier",
        "activeInputHandler", "m_ActiveColorSpace", "apiCompatibilityLevel",
        "scriptingBackend", "apiCompatibilityLevelPerPlatform",
        "defaultInterfaceOrientation", "useOnDemandResources",
        "scriptingDefineSymbols",
    ]
    pv_path = project / "ProjectSettings" / "ProjectVersion.txt"
    pv = read_text(pv_path) if pv_path.is_file() else ""
    m_ver = re.search(r"m_EditorVersion:\s*(\S+)", pv)
    m_rev = re.search(r"m_EditorVersionWithRevision:\s*(.*)", pv)
    return {
        "project_version_txt": {
            "m_EditorVersion": m_ver.group(1) if m_ver else None,
            "m_EditorVersionWithRevision": m_rev.group(1).strip() if m_rev else None,
        },
        "project_settings": {k: one(k) for k in keys},
        "present_keys": {
            k: bool(re.search(r"^\s*" + re.escape(k) + r":", ps, re.M)) for k in keys
        },
        "universalrp_asset_meta_guid": next(
            (g for g, path in meta_map.items() if path == "Assets/MonoBehaviour/UniversalRP.asset"), None
        ),
    }


def export_log_section(path: Path | None) -> dict | None:
    if path is None or not path.is_file():
        return None
    text = read_text(path)
    decompile_failures = []
    for m in re.finditer(r"Error decompiling @([0-9A-Fa-f]+) ([^\s)]+)", text):
        item = {"method_token": m.group(1), "method": m.group(2)}
        if item not in decompile_failures:
            decompile_failures.append(item)
    mono_failures = []
    for m in re.finditer(r"Could not read MonoBehaviour structure for `([^`]+)`\. Reason: (.*)", text):
        mono_failures.append({"type": m.group(1), "reason": m.group(2).strip()})
    return {
        "decompile_failures": decompile_failures,
        "monobehaviour_read_failures": mono_failures,
        "decompile_failure_count": len(decompile_failures),
        "monobehaviour_read_failure_count": len(mono_failures),
    }


def ci_repo_section(ci_repo: Path | None) -> dict | None:
    if ci_repo is None or not (ci_repo / ".git").exists():
        return None
    import subprocess
    head = subprocess.run(["git", "-C", str(ci_repo), "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=False).stdout.strip()
    files = {}
    for rel in ["scripts/taming/prepare_project.py", "scripts/taming/iOSBuild.cs",
                "scripts/taming/apply_assetripper_overrides.py",
                ".github/workflows/taming-ios.yml", ".github/workflows/taming-decompile.yml"]:
        p = ci_repo / rel
        if p.is_file():
            raw = p.read_bytes()
            lf = raw.replace(b"\r\n", b"\n")
            files[rel] = {
                "bytes": len(raw),
                "sha256_checkout": sha256_bytes(raw),
                "sha256_lf": sha256_bytes(lf),
                "checkout_crlf": b"\r\n" in raw,
            }
    return {"head": head, "files": files}


def roslyn_section(roslyn_dir: Path | None) -> dict | None:
    if roslyn_dir is None or not roslyn_dir.is_dir():
        return None
    mapping = {
        "assembly_csharp": "roslyn_assembly_csharp.json",
        "assembly_csharp_firstpass": "roslyn_assembly_csharp_firstpass.json",
        "assembly_csharp_editor": "roslyn_assembly_csharp_editor.json",
    }
    keep = [
        "label", "files", "refs", "excluded_refs", "defines", "lang_version",
        "emit_success", "errors_total", "error_files", "by_id", "by_id_samples",
        "per_file", "warnings_total", "warnings_by_id", "detail_messages",
    ]
    out = {}
    for key, fn in mapping.items():
        p = roslyn_dir / fn
        if not p.is_file():
            out[key] = None
            continue
        obj = json.loads(read_text(p))
        out[key] = {k: obj.get(k) for k in keep if k in obj}
    ac = out.get("assembly_csharp")
    if ac:
        msgs = (ac.get("detail_messages") or {}).get("CS0246") or []
        missing = collections.Counter()
        for m in msgs:
            mm = re.search(r"name '([^']+)'", m.get("message", ""))
            missing[mm.group(1) if mm else m.get("message", "")[:60]] += 1
        ac["cs0246_missing_types"] = dict(sorted(missing.items(), key=lambda kv: (-kv[1], kv[0])))
    return out


def build_blockers(scripts, firstpass, guids, scenes, shaders, packages, plugins, meta, export_log, settings) -> list[dict]:
    ac = scripts["assembly_csharp"]
    massage = next((s for s in scenes["build_scenes"] if s["path"] == "Assets/Scenes/MassageRoom.unity"), None)
    syntax_rows = [r for r in ac["files"] if r["category"] == "syntax_invalid_il"]
    semantic_rows = [r for r in ac["files"] if r["category"] == "il_damaged_semantic"]
    blockers = [
        {
            "id": "B1", "priority": "P0", "handoff": ["tam02", "tam03"],
            "title": "Assembly-CSharp syntax-invalid IL stack-underflow files",
            "count": len(syntax_rows), "files": [r["file"] for r in syntax_rows],
            "detail": {
                "error_near_il_markers": ac["marker_totals"].get("error_near_il", 0),
                "stack_underflow_markers": ac["marker_totals"].get("stack_underflow", 0),
                "void_local_stack_underflow": ac["marker_totals"].get("void_local_stack_underflow", 0),
                "other_stack_underflow_assignments": (
                    ac["marker_totals"].get("error_near_il", 0)
                    - ac["marker_totals"].get("void_local_stack_underflow", 0)
                ),
                "roslyn_errors": sum(r["roslyn_errors"] for r in syntax_rows),
                "roslyn_by_id": {
                    k: sum(r["roslyn_by_id"].get(k, 0) for r in syntax_rows)
                    for k in ("CS1525", "CS1547")
                },
            },
        },
        {
            "id": "B2", "priority": "P0", "handoff": ["tam02", "tam03"],
            "title": "Assembly-CSharp parse-valid but IL-damaged semantic files",
            "count": len(semantic_rows), "files": [r["file"] for r in semantic_rows],
            "detail": {
                "roslyn_errors": sum(r["roslyn_errors"] for r in semantic_rows),
                "markers_per_file": {r["file"]: r["markers"] for r in semantic_rows},
            },
        },
        {
            "id": "B3", "priority": "P0", "handoff": ["tam03", "tam02"],
            "title": "Assembly-CSharp empty files (decompiler failures)",
            "count": len(ac["empty_decompile_failed_files"]),
            "files": ac["empty_decompile_failed_files"],
            "detail": {"export_log_decompile_failures": (export_log or {}).get("decompile_failures", [])},
        },
        {
            "id": "B4", "priority": "P0", "handoff": ["tam03", "tam02"],
            "title": "Assembly-CSharp AssetRipper Dummy-class stubs (no game logic)",
            "count": len(ac["dummy_stub_files"]), "files": ac["dummy_stub_files"],
            "detail": {"bytes": ac["category_bytes"].get("dummy_stub", 0)},
        },
        {
            "id": "B5", "priority": "P0", "handoff": ["tam02"],
            "title": "Assembly-CSharp syntax-clean real scripts (semantic review risk)",
            "count": len(ac["clean_or_semantic_risk_files"]),
            "files": ac["clean_or_semantic_risk_files"],
            "detail": {"roslyn_errors": sum(r["roslyn_errors"] for r in ac["files"] if r["category"] == "clean_or_semantic_risk")},
        },
        {
            "id": "B6", "priority": "P0", "handoff": ["tam02", "tam03"],
            "title": "Assembly-CSharp-firstpass DOTween modules: IL-damaged decompiled sources",
            "count": firstpass["total"], "files": [r["file"] for r in firstpass["files"]],
            "detail": {
                "syntax_invalid_files": firstpass["syntax_invalid_il_files"],
                "roslyn_errors": sum(r["roslyn_errors"] for r in firstpass["files"]),
                "markers_per_file": {r["file"]: r["markers"] for r in firstpass["files"]},
            },
        },
        {
            "id": "B7", "priority": "P0", "handoff": ["tam05"],
            "title": "All shaders are DummyShaderTextExporter stubs",
            "count": shaders["shader_count"],
            "files": [s["path"] for s in shaders["shaders"]],
            "detail": {
                "dummy_stub_count": shaders["dummy_stub_count"],
                "referenced_by_materials": shaders["distinct_shaders_referenced_by_materials"],
                "materials_total": shaders["materials_total"],
                "unreferenced_count": len(shaders["shaders_unreferenced_by_materials"]),
            },
        },
        {
            "id": "B8", "priority": "P0", "handoff": ["tam04", "tam05"],
            "title": "MassageRoom.unity unresolved MonoBehaviour script GUIDs",
            "count": guids["unresolved_non_builtin_count"],
            "files": ["Assets/Scenes/MassageRoom.unity"],
            "detail": {
                "refs": guids["unresolved_non_builtin"],
                "export_log_monobehaviour_read_failures": (export_log or {}).get("monobehaviour_read_failures", []),
            },
        },
        {
            "id": "B9", "priority": "P1", "handoff": ["tam04"],
            "title": "MassageRoom.unity MonoBehaviours with m_Script fileID 0",
            "count": len(massage.get("missing_script_refs", [])) if massage else 0,
            "files": ["Assets/Scenes/MassageRoom.unity"],
            "detail": {"refs": massage.get("missing_script_refs", []) if massage else []},
        },
        {
            "id": "B10", "priority": "P1", "handoff": ["tam04"],
            "title": "Assets missing .cs.meta",
            "count": len(meta["cs_without_meta"]), "files": meta["cs_without_meta"],
            "detail": {
                "raw_export_missing_10": [f for f in meta["cs_without_meta"] if f != "Assets/Editor/iOSBuild.cs"],
                "bootstrap_installed": ["Assets/Editor/iOSBuild.cs"],
            },
        },
        {
            "id": "B11", "priority": "P1", "handoff": ["tam04", "tam06"],
            "title": "Packages/manifest.json only builtin modules; external packages missing",
            "count": len(packages["manifest_dependencies"]),
            "files": ["Packages/manifest.json"],
            "detail": {
                "manifest_dependencies": packages["manifest_dependencies"],
                "packages_lock_present": packages["packages_lock_present"],
                "inferred_missing_packages": packages["inferred_missing_packages"],
            },
        },
        {
            "id": "B12", "priority": "P1", "handoff": ["tam04", "tam06"],
            "title": "Plugin import settings (24 DLLs; Editor enabled only after prepare patch)",
            "count": plugins["plugin_dll_count"],
            "files": [r["file"] for r in plugins["dlls"]],
            "detail": {
                "plugin_dll_bytes": plugins["plugin_dll_bytes"],
                "raw_plugin_metas_editor_enabled_0": plugins["raw_plugin_metas_editor_enabled_0"],
                "editor_enabled_after_prepare": plugins["editor_enabled_count"],
                "any_enabled_count": plugins["any_enabled_count"],
                "define_constraints_nonempty": plugins["define_constraints_nonempty"],
                "game_assemblies_count": plugins["game_assemblies_count"],
                "plugin_dlls_byte_identical_in_game_assemblies": plugins["plugin_dlls_byte_identical_in_game_assemblies"],
            },
        },
        {
            "id": "B13", "priority": "P1", "handoff": ["tam04", "tam06"],
            "title": "ProjectSettings build identity/input/RP map gaps",
            "count": 0, "files": ["ProjectSettings/ProjectSettings.asset", "ProjectSettings/GraphicsSettings.asset"],
            "detail": {
                "project_settings": settings["project_settings"],
                "present_keys": settings["present_keys"],
                "universalrp_asset_meta_guid": settings["universalrp_asset_meta_guid"],
                "render_pipeline_global_settings_map_raw": packages["graphics_custom_render_pipeline"]["global_settings_map_raw"],
            },
        },
        {
            "id": "B14", "priority": "P2", "handoff": ["tam03", "tam05"],
            "title": "Export-tool failures recorded in export.log",
            "count": ((export_log or {}).get("decompile_failure_count", 0)
                      + (export_log or {}).get("monobehaviour_read_failure_count", 0)),
            "files": ["export.log"],
            "detail": export_log,
        },
    ]
    return blockers


def build_inventory(args) -> dict:
    project = Path(args.project).resolve()
    inner_zip = Path(args.inner_export_zip).resolve() if args.inner_export_zip else None
    scripts_zip = Path(args.scripts_zip).resolve() if args.scripts_zip else None
    export_log_path = Path(args.export_log).resolve() if args.export_log else None
    ci_repo = Path(args.ci_repo).resolve() if args.ci_repo else None
    roslyn_dir = Path(args.roslyn_dir).resolve() if args.roslyn_dir else (HERE / "evidence")

    roslyn = roslyn_section(roslyn_dir)
    meta = missing_meta_section(project)
    # meta_map for guid resolution
    meta_map = {}
    for p in sorted((project / "Assets").rglob("*.meta")):
        guid = parse_meta_guid(read_text(p))
        if guid:
            meta_map.setdefault(guid, rel_posix(p, project)[:-5])
    scripts = scripts_section(project, roslyn)
    guids = guids_section(project, inner_zip)
    scenes = scenes_section(project, meta_map)
    shaders = shaders_section(project, meta_map)
    plugins = plugins_section(project, inner_zip)
    packages = packages_section(project, meta_map, plugins)
    settings = settings_section(project, meta_map)
    export_log = export_log_section(export_log_path)
    ci = ci_repo_section(ci_repo)
    blockers = build_blockers(scripts, scripts["assembly_csharp_firstpass"], guids,
                              scenes, shaders, packages, plugins, meta, export_log, settings)
    inv = {
        "schema": SCHEMA,
        "tool": "taming/tam01-verify/inventory.py",
        "inputs": {
            "inner_export_zip": {
                "sha256": sha256_file(inner_zip) if inner_zip and inner_zip.is_file() else None,
                "bytes": inner_zip.stat().st_size if inner_zip and inner_zip.is_file() else None,
                "entries": len(zipfile.ZipFile(inner_zip).namelist()) if inner_zip and inner_zip.is_file() else None,
            },
            "scripts_zip": scripts_artifact_section(project, scripts_zip),
            "ci_repo": ci,
        },
        "tree": tree_digest(project),
        "meta": meta,
        "scripts": scripts,
        "shaders": shaders,
        "guids": guids,
        "scenes": scenes,
        "plugins": plugins,
        "packages": packages,
        "settings": settings,
        "export_log": export_log,
        "roslyn": roslyn,
        "blockers": blockers,
        "summary": {
            "unity_version": settings["project_version_txt"]["m_EditorVersion"],
            "assets_files_total": meta["assets_files_total"],
            "assets_non_meta_files": meta["assets_non_meta_files"],
            "meta_files": meta["meta_files"],
            "unique_guids": guids["unique_guids"],
            "duplicate_guid_count": guids["duplicate_guid_count"],
            "assets_without_meta": len(meta["assets_without_meta"]),
            "cs_without_meta": len(meta["cs_without_meta"]),
            "acs_scripts_total": scripts["assembly_csharp"]["total"],
            "acs_dummy_stub": len(scripts["assembly_csharp"]["dummy_stub_files"]),
            "acs_empty_decompile_failed": len(scripts["assembly_csharp"]["empty_decompile_failed_files"]),
            "acs_syntax_invalid_il": len(scripts["assembly_csharp"]["syntax_invalid_il_files"]),
            "acs_il_damaged_semantic": len(scripts["assembly_csharp"]["il_damaged_semantic_files"]),
            "acs_clean_or_semantic_risk": len(scripts["assembly_csharp"]["clean_or_semantic_risk_files"]),
            "firstpass_total": scripts["assembly_csharp_firstpass"]["total"],
            "firstpass_il_warning_files": len(scripts["assembly_csharp_firstpass"]["il_warning_files"]),
            "firstpass_syntax_invalid_il": len(scripts["assembly_csharp_firstpass"]["syntax_invalid_il_files"]),
            "shader_total": shaders["shader_count"],
            "shader_dummy_stub": shaders["dummy_stub_count"],
            "material_total": shaders["materials_total"],
            "material_unresolved_shader": len(shaders["materials_unresolved_shader"]),
            "build_scene_count": scenes["build_scene_count"],
            "scene_missing_script_refs": sum(len(s.get("missing_script_refs", [])) for s in scenes["build_scenes"]),
            "scene_unresolved_script_refs": sum(len(s.get("unresolved_script_refs", [])) for s in scenes["build_scenes"]),
            "plugin_dll_count": plugins["plugin_dll_count"],
            "plugin_editor_enabled": plugins["editor_enabled_count"],
            "game_assemblies_count": plugins["game_assemblies_count"],
            "manifest_dependency_count": packages["manifest_dependency_count"],
            "inferred_missing_package_count": packages["inferred_missing_package_count"],
            "roslyn_ac_errors": (roslyn or {}).get("assembly_csharp", {}).get("errors_total") if roslyn and roslyn.get("assembly_csharp") else None,
            "roslyn_ac_error_files": (roslyn or {}).get("assembly_csharp", {}).get("error_files") if roslyn and roslyn.get("assembly_csharp") else None,
            "roslyn_fp_errors": (roslyn or {}).get("assembly_csharp_firstpass", {}).get("errors_total") if roslyn and roslyn.get("assembly_csharp_firstpass") else None,
            "roslyn_editor_errors": (roslyn or {}).get("assembly_csharp_editor", {}).get("errors_total") if roslyn and roslyn.get("assembly_csharp_editor") else None,
        },
    }
    return inv


# ---------------------------------------------------------------------------
# baseline check
# ---------------------------------------------------------------------------
def diff_json(a, b, path="", limit=40, out=None):
    if out is None:
        out = []
    if len(out) >= limit:
        return out
    if type(a) is not type(b):
        out.append(f"{path}: type {type(a).__name__} != {type(b).__name__}")
        return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            p = f"{path}.{k}" if path else k
            if k not in a:
                out.append(f"{p}: missing in generated")
            elif k not in b:
                out.append(f"{p}: extra in generated")
            else:
                diff_json(a[k], b[k], p, limit, out)
            if len(out) >= limit:
                break
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f"{path}: list len {len(a)} != {len(b)}")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                diff_json(x, y, f"{path}[{i}]", limit, out)
                if len(out) >= limit:
                    break
    elif a != b:
        out.append(f"{path}: {a!r} != {b!r}")
    return out


def print_summary(inv: dict, baseline_path: Path | None = None) -> None:
    s = inv["summary"]
    ac = inv["scripts"]["assembly_csharp"]
    print("== tam01-verify-a45 inventory summary ==")
    print(f"unity_version                 {s['unity_version']}")
    print(f"tree                          files={inv['tree']['files']} bytes={inv['tree']['bytes']} sha256={inv['tree']['sha256']}")
    print(f"assets_files/non-meta/meta    {s['assets_files_total']} / {s['assets_non_meta_files']} / {s['meta_files']}")
    print(f"unique_guids                  {s['unique_guids']} (duplicates={s['duplicate_guid_count']})")
    print(f"assets_without_meta           {s['assets_without_meta']} (cs={s['cs_without_meta']})")
    print(f"Assembly-CSharp               total={s['acs_scripts_total']} dummy={s['acs_dummy_stub']} empty={s['acs_empty_decompile_failed']} "
          f"syntax_invalid_il={s['acs_syntax_invalid_il']} il_damaged_semantic={s['acs_il_damaged_semantic']} clean={s['acs_clean_or_semantic_risk']}")
    print(f"  markers                     {ac['marker_totals']}")
    print(f"Assembly-CSharp-firstpass     total={s['firstpass_total']} il_warn={s['firstpass_il_warning_files']} syntax_invalid_il={s['firstpass_syntax_invalid_il']}")
    print(f"shaders                       {s['shader_total']} dummy_stub={s['shader_dummy_stub']} materials={s['material_total']} unresolved={s['material_unresolved_shader']}")
    print(f"guids yaml                    scanned={inv['guids']['yaml_files_scanned']} refs={inv['guids']['guid_refs_total']} resolved={inv['guids']['guid_refs_resolved']} "
          f"builtin={inv['guids']['builtin_refs_total']} unresolved_non_builtin={inv['guids']['unresolved_non_builtin_count']}")
    print(f"scenes                        build={s['build_scene_count']} missing_script={s['scene_missing_script_refs']} unresolved_script={s['scene_unresolved_script_refs']}")
    print(f"plugins                       dlls={s['plugin_dll_count']} editor_enabled={s['plugin_editor_enabled']} "
          f"gameassemblies={s['game_assemblies_count']} identical={inv['plugins']['plugin_dlls_byte_identical_in_game_assemblies']}")
    print(f"packages                      manifest_deps={s['manifest_dependency_count']} inferred_missing={s['inferred_missing_package_count']}")
    sz = (inv.get("inputs") or {}).get("scripts_zip")
    if sz and "vs_project_identical" in sz:
        print(f"scripts artifact            entries={sz['entries_files']} identical={sz['vs_project_identical']} "
              f"changed={len(sz['vs_project_changed'])} absent={len(sz['vs_project_absent'])} "
              f"project_only={sz['project_files_not_in_artifact']}")
    if inv.get("roslyn"):
        for key in ("assembly_csharp", "assembly_csharp_firstpass", "assembly_csharp_editor"):
            r = inv["roslyn"].get(key)
            if r:
                print(f"roslyn {key:26s} files={r['files']} errors={r['errors_total']} error_files={r['error_files']} "
                      f"warnings={r['warnings_total']} emit_success={r['emit_success']}")
    if baseline_path is not None:
        print(f"baseline                      {baseline_path.name}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True, help="prepared UnityProject root")
    ap.add_argument("--inner-export-zip", default=None, help="inner taming-unity-export.zip (has taming/ExportedProject + AuxiliaryFiles/GameAssemblies)")
    ap.add_argument("--scripts-zip", default=None, help="inner taming-scripts.zip")
    ap.add_argument("--export-log", default=None, help="export.log from the outer export artifact")
    ap.add_argument("--ci-repo", default=None, help="public CI repo checkout at pinned commit")
    ap.add_argument("--roslyn-dir", default=None, help="directory with roslyn_assembly_csharp*.json summaries (default: <script dir>/evidence)")
    ap.add_argument("--out", default=None, help="write generated inventory JSON to this path")
    ap.add_argument("--check", action="store_true", help="compare generated inventory with baseline_inventory.json; exit 1 on drift")
    ap.add_argument("--baseline", default=str(DEFAULT_BASELINE), help="baseline JSON for --check")
    args = ap.parse_args(argv)

    if not Path(args.project).is_dir():
        print(f"ERROR: project directory not found: {args.project}", file=sys.stderr)
        return 2
    inv = build_inventory(args)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(inv, indent=1, sort_keys=False) + "\n", encoding="utf-8", newline="\n")
    baseline_path = Path(args.baseline) if args.check else None
    print_summary(inv, baseline_path)
    if args.check:
        if not baseline_path.is_file():
            print(f"ERROR: baseline missing: {baseline_path}", file=sys.stderr)
            return 2
        base = json.loads(read_text(baseline_path))
        if base == inv:
            print(f"CHECK OK: inventory matches baseline ({baseline_path.name})")
            return 0
        diffs = diff_json(inv, base)
        print(f"CHECK FAILED: {len(diffs)}+ differences vs {baseline_path.name}", file=sys.stderr)
        for d in diffs:
            print("  DRIFT " + d, file=sys.stderr)
        return 1
    if not args.out:
        print("(no --out given; inventory not written)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
