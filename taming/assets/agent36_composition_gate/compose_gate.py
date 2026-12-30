#!/usr/bin/env python3
"""Composition-aware static gate for the tam04 + tam05 overlays.

Task tam05 (Taming Massage Parlor, Unity 6000.0.85f1) and task tam04 (project
repair overlay) both touch the prepared Unity project.  This gate checks the
*composed* project (tam04 overlay + tam05 applier, either order) for the
cross-overlay invariants that neither owner verifier checks on its own:

  * the zero-byte ``_PrivateImplementationDetails_.cs`` and its ``.meta`` are
    absent (CI prepare_project.py >= 4fcdb10 drops the script; an orphan meta
    left by the 96-file tam04 overlay is a hard CI error)
  * MassageRoom.unity is the tam04 5-orphan prune (components 1108, 1388, 1209,
    1333, 1412 gone, zero unresolved/scriptless MonoBehaviours), not the tam05
    2-orphan prune
  * the three TMP SRP ShaderGraphs use their original stems so Unity's
    ShaderGraphImporter generates ``TextMeshPro/SRP/<stem>`` (the tam05
    overlay stores flattened ``TextMeshPro_SRP_<stem>`` names, which make the
    generated shader name repeat the path)
  * no exact ``//DummyShaderTextExporter`` marker line remains (the two
    reconstructed UI shaders mention the exporter in a prose comment only; CI
    validate_taming_project.py flags that substring as a warning, reported
    here as ``CI_DUMMY_SUBSTRING_FALSE_POSITIVE``)
  * tam05 shader/material inventory is intact: 56 .shader + 3 .shadergraph,
    6 materials bound to the graphs with fileID -6465566751694194690, all
    material shader refs resolve with the right fileID contract
  * tam04 settings survive composition: Unity 6000.0.85f1 (ee7790f1426a),
    34 built-in modules, 24 plugin DLL metas with Any/Editor enabled, every
    ``.cs`` has a ``.cs.meta``, no duplicate or orphan ``.meta`` GUIDs
  * tam04 and tam05 overlay target sets are disjoint (when manifests are given)
  * optionally: full-tree SHA-256 digest matches an expected digest and two
    independently composed trees (tam04->tam05 vs tam05->tam04) are identical

Two profiles:
  composed   (default) real new-export expectations (run 52768422933, prepared
             with CI prepare_project.py@4fcdb10, tam04 95-file overlay + tam05)
  structural only structural invariants; used by the synthetic fixture tests

Exit codes: 0 = PASS, 1 = FAIL, 2 = usage/input error.
No Unity editor, no network, stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SCHEMA = 1
TOOL = "agent36_compose_gate"

DROPPED_FILES = (
    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs",
    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta",
)
SCENE_REL = "Assets/Scenes/MassageRoom.unity"
PRUNED_DOC_IDS = ("1108", "1388", "1209", "1333", "1412")
EXPECTED_GRAPH_STEMS = (
    "TMP_SDF-HDRP LIT",
    "TMP_SDF-HDRP UNLIT",
    "TMP_SDF-URP Lit",
)
SRP_GRAPH_FILEID = "-6465566751694194690"
SHADER_FILEID = "4800000"

COMPOSED_EXPECT = {
    "unity_version": "6000.0.85f1",
    "unity_revision": "ee7790f1426a",
    "manifest_dependencies": 34,
    "plugin_dlls": 24,
    "all_cs": 396,
    "shaders": 56,
    "shadergraphs": 3,
    "graph_bound_materials": 6,
    "scene_sha256": "21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c",
    "scene_normalized_sha256": "94b2556c261cdf524d3f16cbac814d8f78208732ca3571c9bed6400f2232ec3e",
    "scene_bytes": 873642,
    "scene_docs": 1501,
}

DOC_HEADER_RE = re.compile(rb"(?m)^--- !u!(\d+) &(-?\d+)(?: stripped)?\r?$")
META_GUID_RE = re.compile(r"(?m)^guid: ([0-9a-f]{32})\s*$")
SCRIPT_REF_RE = re.compile(
    r"m_Script: \{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: (\d+)\}"
)
SCRIPT_NULL_RE = re.compile(r"m_Script: \{fileID: 0\}")
MAT_SHADER_RE = re.compile(
    r"m_Shader: \{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: (\d+)\}"
)
EXACT_DUMMY_MARKER_RE = re.compile(r"(?m)^[ \t]*//DummyShaderTextExporter[ \t]*\r?$")
GRAPH_META_RE = re.compile(r"(?m)^guid: ([0-9a-f]{32})\s*$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalized_scene_sha256(text: str) -> str:
    """Hash scene text ignoring random GUID values and CRLF/LF differences."""
    t = re.sub(r"\b[0-9a-f]{32}\b", "<GUID>", text)
    t = t.replace("\r\n", "\n")
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def tree_snapshot(root: Path) -> dict:
    """Return {rel_posix: (size, sha256)} for every file under root."""
    out = {}
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            p = Path(dirpath) / name
            rel = p.relative_to(root).as_posix()
            out[rel] = (p.stat().st_size, sha256_file(p))
    return out


def tree_digest_from_snapshot(snap: dict) -> str:
    h = hashlib.sha256()
    for rel in sorted(snap):
        size, digest = snap[rel]
        h.update(f"{rel} {size} {digest}\n".encode("utf-8"))
    return h.hexdigest()


def tree_digest(root: Path) -> dict:
    snap = tree_snapshot(root)
    return {
        "files": len(snap),
        "bytes": sum(v[0] for v in snap.values()),
        "digest": tree_digest_from_snapshot(snap),
    }


def iter_rel(root: Path, suffix: str, subdirs=("Assets",)):
    for sub in subdirs:
        base = root / sub
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*" + suffix)):
            if p.is_file():
                yield p, p.relative_to(root).as_posix()


def parse_meta_guids(root: Path):
    """Return (guid -> [rel paths], duplicates, orphans)."""
    by_guid = {}
    duplicates = {}
    orphans = []
    for meta in sorted(root.rglob("*.meta")):
        if not meta.is_file():
            continue
        rel = meta.relative_to(root).as_posix()
        sibling = meta.with_name(meta.name[:-len(".meta")])
        if not sibling.exists():
            orphans.append(rel)
        try:
            text = meta.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = META_GUID_RE.search(text)
        if m:
            by_guid.setdefault(m.group(1), []).append(rel)
    for guid, paths in by_guid.items():
        if len(paths) > 1:
            duplicates[guid] = paths
    return by_guid, duplicates, orphans


def parse_concatenated_json(text: str):
    """ShaderGraph files are concatenated JSON documents."""
    dec = json.JSONDecoder()
    objs = []
    idx = 0
    n = len(text)
    while True:
        while idx < n and text[idx].isspace():
            idx += 1
        if idx >= n:
            break
        try:
            obj, end = dec.raw_decode(text, idx)
        except json.JSONDecodeError:
            break
        objs.append(obj)
        idx = end
    return objs


def graph_shader_name_contract(graph_data, graph_path: str):
    """Return (generated_name, contract_name, suggested_stem, mismatch)."""
    if not isinstance(graph_data, dict):
        return None, None, None, False
    path = graph_data.get("m_Path")
    if not isinstance(path, str):
        return None, None, None, False
    stem = os.path.splitext(os.path.basename(graph_path))[0]
    stripped = path.strip("/")
    generated = (stripped + "/" + stem) if stripped else stem
    contract = None
    suggested = None
    mismatch = False
    if stripped:
        flattened_prefix = stripped.replace("/", "_") + "_"
        if stem.startswith(flattened_prefix) and len(stem) > len(flattened_prefix):
            original_stem = stem[len(flattened_prefix):]
            contract = stripped + "/" + original_stem
            suggested = original_stem
            mismatch = contract != generated
    return generated, contract, suggested, mismatch


def parse_scene_docs(text: str):
    """Return {fileID: (class_id, doc_text)} for every YAML document."""
    docs = {}
    matches = list(re.finditer(r"(?m)^--- !u!(\d+) &(-?\d+)(?: stripped)?\r?$", text))
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        docs[m.group(2)] = (m.group(1), text[start:end])
    return docs


class Gate:
    def __init__(self, project: Path, profile: str):
        self.project = Path(project)
        self.profile = profile
        self.checks = []
        self.warnings = []
        self.stats = {}
        self._meta = None
        self._snapshot = None

    # -- helpers -----------------------------------------------------------
    def add(self, check_id: str, ok: bool, details=None):
        self.checks.append({"id": check_id, "ok": bool(ok), "details": details or {}})

    def meta(self):
        if self._meta is None:
            self._meta = parse_meta_guids(self.project)
        return self._meta

    def snapshot(self):
        if self._snapshot is None:
            self._snapshot = tree_snapshot(self.project)
        return self._snapshot

    # -- checks ------------------------------------------------------------
    def check_dropped_files(self):
        present = [rel for rel in DROPPED_FILES if (self.project / rel).exists()]
        self.add(
            "files.dropped_absent",
            not present,
            {"must_be_absent": list(DROPPED_FILES), "present": present},
        )

    def check_overlay_disjoint(self, tam04_manifest, tam05_manifest, require):
        if not tam04_manifest or not tam05_manifest:
            ok = not require
            self.add(
                "overlay.targets_disjoint",
                ok,
                {"status": "skipped", "reason": "manifests not provided", "required": require},
            )
            return
        m4 = json.loads(Path(tam04_manifest).read_text(encoding="utf-8"))
        m5 = json.loads(Path(tam05_manifest).read_text(encoding="utf-8"))
        f4 = {f["path"] for f in m4.get("files", [])}
        f5 = {f["target"] for f in m5.get("files", [])}
        r5 = {f["target"] for f in m5.get("removed_files", [])}
        overlap_files = sorted(f4 & f5)
        overlap_removed = sorted(f4 & r5)
        ok = bool(f4) and bool(f5) and not overlap_files and not overlap_removed
        self.add(
            "overlay.targets_disjoint",
            ok,
            {
                "tam04_files": len(f4),
                "tam05_files": len(f5),
                "tam05_removed": len(r5),
                "overlap_files": overlap_files,
                "overlap_with_tam05_removals": overlap_removed,
            },
        )

    def check_scene(self):
        scene = self.project / SCENE_REL
        if not scene.is_file():
            self.add("scene.tam04_orphans_pruned", False, {"error": "scene missing"})
            self.add("scene.no_unresolved_monobehaviours", False, {"error": "scene missing"})
            if self.profile == "composed":
                self.add("scene.composed_canonical", False, {"error": "scene missing"})
            return
        raw = scene.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        docs = parse_scene_docs(text)
        present_pruned = [fid for fid in PRUNED_DOC_IDS if fid in docs]
        self.add(
            "scene.tam04_orphans_pruned",
            not present_pruned,
            {"pruned_ids": list(PRUNED_DOC_IDS), "still_present": present_pruned,
             "docs": len(docs)},
        )
        by_guid, _, _ = self.meta()
        scriptless = []
        unresolved = []
        mb_count = 0
        for fid, (cls, doc) in docs.items():
            if cls != "114":
                continue
            mb_count += 1
            if SCRIPT_NULL_RE.search(doc):
                scriptless.append(fid)
                continue
            m = SCRIPT_REF_RE.search(doc)
            if not m:
                scriptless.append(fid)
                continue
            guid = m.group(2)
            if guid not in by_guid:
                unresolved.append({"doc": fid, "guid": guid})
        self.stats["scene"] = {
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "normalized_sha256": normalized_scene_sha256(text),
            "docs": len(docs),
            "monobehaviours": mb_count,
            "scriptless": scriptless,
            "unresolved_script_guids": unresolved,
        }
        self.add(
            "scene.no_unresolved_monobehaviours",
            not scriptless and not unresolved,
            {"monobehaviours": mb_count, "scriptless": scriptless[:10],
             "scriptless_count": len(scriptless),
             "unresolved_script_guids": unresolved[:10],
             "unresolved_count": len(unresolved)},
        )
        if self.profile == "composed":
            exp = COMPOSED_EXPECT
            exact = (
                self.stats["scene"]["sha256"] == exp["scene_sha256"]
                and len(raw) == exp["scene_bytes"]
                and len(docs) == exp["scene_docs"]
            )
            normalized = (
                self.stats["scene"]["normalized_sha256"] == exp["scene_normalized_sha256"]
                and not present_pruned
                and not scriptless
                and not unresolved
            )
            self.add(
                "scene.composed_canonical",
                exact or normalized,
                {
                    "sha256": self.stats["scene"]["sha256"],
                    "normalized_sha256": self.stats["scene"]["normalized_sha256"],
                    "bytes": len(raw),
                    "docs": len(docs),
                    "matches_expected_sha256": exact,
                    "matches_expected_normalized_sha256": normalized,
                    "expected_sha256": exp["scene_sha256"],
                    "expected_normalized_sha256": exp["scene_normalized_sha256"],
                },
            )

    def check_shadergraphs(self):
        graphs = list(iter_rel(self.project, ".shadergraph"))
        by_guid, _, _ = self.meta()
        found_stems = []
        mismatches = []
        missing_meta = []
        graph_guids = []
        for path, rel in graphs:
            stem = path.name[: -len(".shadergraph")]
            found_stems.append(stem)
            try:
                objs = parse_concatenated_json(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                objs = []
            graph_data = None
            for obj in objs:
                if isinstance(obj, dict) and obj.get("m_Type") == "UnityEditor.ShaderGraph.GraphData":
                    graph_data = obj
                    break
            generated, contract, suggested, mismatch = graph_shader_name_contract(graph_data, str(path))
            meta_path = path.with_name(path.name + ".meta")
            meta_guid = None
            if meta_path.is_file():
                mm = GRAPH_META_RE.search(meta_path.read_text(encoding="utf-8", errors="replace"))
                if mm:
                    meta_guid = mm.group(1)
                    graph_guids.append(meta_guid)
            else:
                missing_meta.append(rel)
            if mismatch or contract is None and stem not in EXPECTED_GRAPH_STEMS:
                mismatches.append(
                    {
                        "graph": rel,
                        "m_Path": graph_data.get("m_Path") if isinstance(graph_data, dict) else None,
                        "generated_shader_name": generated,
                        "recovered_contract_name": contract,
                        "suggested_stem": suggested,
                    }
                )
        # Any flattened-named graph is a mismatch even if it is not one of the
        # three TMP graphs (defensive: catches partial renames).
        expected_set = set(EXPECTED_GRAPH_STEMS)
        missing_expected = sorted(expected_set - set(found_stems))
        flattened = []
        for path, rel in graphs:
            stem = path.name[: -len(".shadergraph")]
            if stem not in expected_set and stem.startswith("TextMeshPro_SRP_"):
                flattened.append(rel)
        ok = (
            len(graphs) == (COMPOSED_EXPECT["shadergraphs"] if self.profile == "composed" else 3)
            and not missing_expected
            and not mismatches
            and not flattened
            and not missing_meta
        )
        self.add(
            "shadergraph.canonical_names",
            ok,
            {
                "graphs": [rel for _, rel in graphs],
                "stems": sorted(found_stems),
                "missing_expected_stems": missing_expected,
                "flattened_graphs": flattened,
                "name_mismatches": mismatches,
                "missing_meta": missing_meta,
                "graph_guids": graph_guids,
            },
        )
        self.stats["shadergraphs"] = {
            "count": len(graphs),
            "stems": sorted(found_stems),
            "graph_guids": graph_guids,
        }

    def check_shader_inventory_and_markers(self):
        shaders = list(iter_rel(self.project, ".shader"))
        exact_hits = []
        substring_hits = []
        for path, rel in shaders:
            text = path.read_text(encoding="utf-8", errors="replace")
            if EXACT_DUMMY_MARKER_RE.search(text):
                exact_hits.append(rel)
            if "DummyShaderTextExporter" in text:
                for i, line in enumerate(text.splitlines(), 1):
                    if "DummyShaderTextExporter" in line:
                        substring_hits.append({"file": rel, "line": i, "text": line.strip()[:160]})
        expected_shaders = COMPOSED_EXPECT["shaders"] if self.profile == "composed" else None
        ok = not exact_hits and (expected_shaders is None or len(shaders) == expected_shaders)
        self.add(
            "shaders.no_dummy_markers",
            ok,
            {
                "shader_files": len(shaders),
                "expected_shader_files": expected_shaders,
                "exact_marker_hits": exact_hits,
                "substring_mentions": substring_hits,
            },
        )
        if substring_hits:
            self.warnings.append(
                {
                    "code": "CI_DUMMY_SUBSTRING_FALSE_POSITIVE",
                    "message": (
                        "validate_taming_project.py counts .shader files containing the "
                        "substring 'DummyShaderTextExporter' as dummy stubs; these are "
                        "prose comments only (0 exact marker lines)."
                    ),
                    "files": sorted({h["file"] for h in substring_hits}),
                }
            )
        self.stats["shaders"] = {
            "shader_files": len(shaders),
            "exact_marker_files": exact_hits,
            "substring_mention_files": sorted({h["file"] for h in substring_hits}),
        }

    def check_materials(self):
        by_guid, _, _ = self.meta()
        problems = []
        graph_mats = []
        total = 0
        for path, rel in iter_rel(self.project, ".mat"):
            total += 1
            text = path.read_text(encoding="utf-8", errors="replace")
            refs = MAT_SHADER_RE.findall(text)
            if not refs:
                problems.append({"material": rel, "problem": "no m_Shader reference"})
                continue
            for file_id, guid, _type in refs:
                paths = by_guid.get(guid, [])
                if not paths:
                    problems.append({"material": rel, "problem": "unresolved shader guid", "guid": guid})
                    continue
                target = paths[0]
                if target.endswith(".shadergraph.meta"):
                    if file_id != SRP_GRAPH_FILEID:
                        problems.append(
                            {"material": rel, "problem": "shadergraph fileID", "fileID": file_id,
                             "target": target}
                        )
                    else:
                        graph_mats.append(rel)
                elif target.endswith(".shader.meta"):
                    if file_id != SHADER_FILEID:
                        problems.append(
                            {"material": rel, "problem": "shader fileID", "fileID": file_id,
                             "target": target}
                        )
                else:
                    problems.append(
                        {"material": rel, "problem": "m_Shader guid is not a shader",
                         "target": target}
                    )
        expected_graph_mats = (
            COMPOSED_EXPECT["graph_bound_materials"] if self.profile == "composed" else None
        )
        ok = not problems and (expected_graph_mats is None or len(graph_mats) == expected_graph_mats)
        self.add(
            "materials.shader_contract",
            ok,
            {
                "materials": total,
                "graph_bound_materials": len(graph_mats),
                "expected_graph_bound_materials": expected_graph_mats,
                "graph_bound_files": sorted(set(graph_mats)),
                "problems": problems[:20],
                "problem_count": len(problems),
            },
        )
        self.stats["materials"] = {"total": total, "graph_bound": len(graph_mats)}

    def check_metas(self):
        _, duplicates, orphans = self.meta()
        self.add(
            "metas.unique_and_no_orphans",
            not duplicates and not orphans,
            {"duplicate_guids": {k: v for k, v in list(duplicates.items())[:10]},
             "duplicate_count": len(duplicates),
             "orphan_metas": orphans[:20], "orphan_count": len(orphans)},
        )

    def check_cs_metas(self):
        cs = list(iter_rel(self.project, ".cs"))
        missing = [rel for path, rel in cs if not path.with_name(path.name + ".meta").is_file()]
        expected_cs = COMPOSED_EXPECT["all_cs"] if self.profile == "composed" else None
        ok = not missing and (expected_cs is None or len(cs) == expected_cs)
        self.add(
            "scripts.cs_meta_complete",
            ok,
            {"cs_files": len(cs), "expected_cs_files": expected_cs,
             "missing_meta": missing[:20], "missing_meta_count": len(missing)},
        )
        self.stats["scripts"] = {"cs_files": len(cs), "missing_cs_meta": len(missing)}

    def check_tam04_settings(self):
        problems = []
        version_text = ""
        pv = self.project / "ProjectSettings" / "ProjectVersion.txt"
        if pv.is_file():
            version_text = pv.read_text(encoding="utf-8", errors="replace")
        exp_v = COMPOSED_EXPECT["unity_version"]
        exp_r = COMPOSED_EXPECT["unity_revision"]
        if exp_v not in version_text or exp_r not in version_text:
            problems.append({"problem": "ProjectVersion mismatch", "text": version_text.strip()[:120]})
        deps = None
        manifest = self.project / "Packages" / "manifest.json"
        if manifest.is_file():
            try:
                deps = len(json.loads(manifest.read_text(encoding="utf-8")).get("dependencies", {}))
            except (OSError, ValueError) as exc:
                problems.append({"problem": "manifest parse error", "error": str(exc)})
        else:
            problems.append({"problem": "Packages/manifest.json missing"})
        if deps is not None:
            if self.profile == "composed":
                if deps != COMPOSED_EXPECT["manifest_dependencies"]:
                    problems.append({"problem": "manifest dependency count", "dependencies": deps})
            elif deps < 1:
                problems.append({"problem": "manifest has no dependencies"})
        plugins_dir = self.project / "Assets" / "Plugins"
        dlls = sorted(plugins_dir.glob("*.dll")) if plugins_dir.is_dir() else []
        disabled = []
        for dll in dlls:
            meta = dll.with_name(dll.name + ".meta")
            if not meta.is_file():
                disabled.append({"dll": dll.name, "problem": "missing .dll.meta"})
                continue
            text = meta.read_text(encoding="utf-8", errors="replace")
            if not re.search(r"(?m)^    Any:\r?\n      enabled: 1\r?$", text):
                disabled.append({"dll": dll.name, "problem": "Any not enabled"})
            if not re.search(r"(?m)^    Editor:\r?\n      enabled: 1\r?$", text):
                disabled.append({"dll": dll.name, "problem": "Editor not enabled"})
        if self.profile == "composed" and len(dlls) != COMPOSED_EXPECT["plugin_dlls"]:
            problems.append({"problem": "plugin dll count", "dlls": len(dlls),
                             "expected": COMPOSED_EXPECT["plugin_dlls"]})
        if self.profile == "structural" and dlls and not any(
            (p.with_name(p.name + ".meta")).is_file() for p in dlls
        ):
            problems.append({"problem": "plugin dll metas missing"})
        ok = not problems and not disabled
        self.add(
            "tam04.settings",
            ok,
            {"unity_version_ok": exp_v in version_text and exp_r in version_text,
             "manifest_dependencies": deps, "plugin_dlls": len(dlls),
             "plugin_meta_problems": disabled[:20],
             "problems": problems},
        )
        self.stats["tam04_settings"] = {
            "manifest_dependencies": deps,
            "plugin_dlls": len(dlls),
            "plugin_meta_problems": len(disabled),
        }

    def check_tree(self, expected_digest, compare_project):
        snap = self.snapshot()
        digest = tree_digest_from_snapshot(snap)
        info = {
            "files": len(snap),
            "bytes": sum(v[0] for v in snap.values()),
            "digest": digest,
        }
        self.stats["tree"] = info
        if expected_digest:
            self.add(
                "tree.expected_digest",
                digest == expected_digest,
                {"digest": digest, "expected_digest": expected_digest,
                 "files": info["files"], "bytes": info["bytes"]},
            )
        if compare_project:
            other = Path(compare_project)
            other_info = tree_digest(other)
            self.add(
                "composition.order_independent",
                other_info["digest"] == digest,
                {"project": str(self.project), "project_tree": info,
                 "compare_project": str(other), "compare_tree": other_info},
            )

    # -- run ---------------------------------------------------------------
    def run(self, args):
        if not self.project.is_dir():
            raise SystemExit(f"project directory not found: {self.project}")
        self.check_dropped_files()
        self.check_overlay_disjoint(args.tam04_manifest, args.tam05_manifest, args.require_manifests)
        self.check_scene()
        self.check_shadergraphs()
        self.check_shader_inventory_and_markers()
        self.check_materials()
        self.check_metas()
        self.check_cs_metas()
        self.check_tam04_settings()
        self.check_tree(args.expected_digest, args.compare_project)
        failures = [c for c in self.checks if not c["ok"]]
        return {
            "schema": SCHEMA,
            "tool": TOOL,
            "profile": self.profile,
            "project": str(self.project),
            "ok": not failures,
            "checks": self.checks,
            "failures": failures,
            "warnings": self.warnings,
            "stats": self.stats,
            "expected": COMPOSED_EXPECT if self.profile == "composed" else {},
        }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True, help="composed Unity project directory")
    ap.add_argument("--profile", choices=("composed", "structural"), default="composed")
    ap.add_argument("--tam04-manifest", help="tam04 project manifest.json")
    ap.add_argument("--tam05-manifest", help="tam05 tam05_manifest.json")
    ap.add_argument("--require-manifests", action="store_true",
                    help="fail overlay.targets_disjoint when manifests are not supplied")
    ap.add_argument("--expected-digest", help="expected full-tree SHA-256 digest")
    ap.add_argument("--compare-project", help="second composition (other apply order) to compare")
    ap.add_argument("--json-out", help="write JSON report here")
    args = ap.parse_args(argv)

    if not Path(args.project).is_dir():
        print(f"ERROR: project directory not found: {args.project}", file=sys.stderr)
        return 2
    if args.compare_project and not Path(args.compare_project).is_dir():
        print(f"ERROR: compare project not found: {args.compare_project}", file=sys.stderr)
        return 2
    try:
        result = Gate(Path(args.project), args.profile).run(args)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    tree = result["stats"].get("tree", {})
    status = "PASS" if result["ok"] else "FAIL"
    print(
        f"COMPOSE GATE {status} [{result['profile']}] {result['project']}\n"
        f"checks={len(result['checks'])} failed={len(result['failures'])} "
        f"files={tree.get('files')} bytes={tree.get('bytes')} digest={tree.get('digest')}"
    )
    for failure in result["failures"]:
        detail = json.dumps(failure["details"], ensure_ascii=False)
        print(f"  FAIL {failure['id']}: {detail[:400]}")
    for warning in result["warnings"]:
        print(f"  WARN {warning['code']}: {warning['message']}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
