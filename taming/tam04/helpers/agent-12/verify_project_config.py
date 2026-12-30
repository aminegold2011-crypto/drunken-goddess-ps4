#!/usr/bin/env python3
"""Independent, read-only verifier for the Taming (tam04) ProjectSettings/iOS + manifest
expectations (helper slice, agent-12).

Aligned with the delivered owner overlay policy (agent-56/tam04 259a48ce) and prepared export
run 52768422933 (artifact 18249570915):

  * ProjectSettings/ProjectVersion.txt: 6000.0.85f1 + changeset ee7790f1426a
  * Assets/Editor/iOSBuild.cs equals the pinned CI build hook (git blob sha256 7c5367b4...;
    raw or CRLF->LF normalized, so a Windows core.autocrlf=true checkout still passes)
  * ProjectSettings/EditorBuildSettings.asset: 9 enabled scenes, exported order/paths,
    GUID == scene .meta GUID, exactly 9 .unity files on disk
  * ProjectSettings/ProjectSettings.asset: identity + every iOS PlayerSettings value written by
    iOSBuild.cs (Unity 6 serializedVersion 28 representation, including the 'iPhone' map keys,
    overrideDefaultApplicationIdentifier: 1, no legacy defaultInterfaceOrientation key)
  * Packages/manifest.json: exact 34 built-in com.unity.modules.* at 1.0.0 (same set as the
    original runtime PerformanceTestRunInfo.json Dependencies), zero non-module packages
    (builtin_modules_only_keep_plugins policy: 24 plugin DLLs retained), exact version pins
  * Assets/Plugins: exact 24 plugin DLL inventory, metas keep exported GUIDs and match the
    .NET Guid(md5(assemblyName)) formula, PluginImporter serializedVersion 3 with Any/Editor
    enabled 1, all Assets/**/*.meta GUIDs unique, every YAML reference to a plugin DLL GUID
    resolves to a valid enabled plugin, every Assets/**/*.meta has an existing target (no orphan
    metas, which also flags prepare_project.py@4fcdb10 drift on the PIMPL .cs.meta)

Modes:
  final     every expectation must pass (exit 0) or the verifier reports FAIL (exit 1).
  baseline  expected pre-patch gaps become PENDING (exit 0); structural problems / drift are
            always FAIL (exit 1).

This script only reads <project>; it never writes to it. Stdlib only.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys
import uuid

REPORT_SCHEMA = "taming-tam04-verify-report-v2"
SPEC_SCHEMA = "taming-tam04-project-config-expectations-v2"
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(-[0-9A-Za-z.-]+)?$")
GUID_RE = re.compile(r"^[0-9a-f]{32}$")
TOP_KEY_RE = re.compile(r"^  ([A-Za-z_][A-Za-z0-9_]*):(.*)$")

HASH_FILES = [
    "ProjectSettings/ProjectSettings.asset",
    "ProjectSettings/ProjectVersion.txt",
    "ProjectSettings/EditorBuildSettings.asset",
    "Packages/manifest.json",
    "Assets/Editor/iOSBuild.cs",
    "Assets/Scenes/MassageRoom.unity",
    "Assets/Resources/PerformanceTestRunInfo.json",
]


def read_text(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return f.read()


def unquote(s):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        inner = s[1:-1]
        if s[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner
    return s


def parse_unity_yaml_section(text, root_key):
    """Return (keys, error). keys maps top-level (2-space) keys to {'inline', 'lines', 'line'}."""
    lines = text.splitlines()
    root_idx = None
    for i, line in enumerate(lines):
        if line.rstrip() == root_key + ":":
            root_idx = i
            break
    if root_idx is None:
        return None, "root key '%s:' not found" % root_key
    keys = {}
    cur = None
    for i in range(root_idx + 1, len(lines)):
        line = lines[i]
        if not line.strip():
            continue
        if not line.startswith(" "):
            break
        m = TOP_KEY_RE.match(line)
        if m:
            cur = {"inline": m.group(2).strip(), "lines": [], "line": i + 1}
            keys[m.group(1)] = cur
            continue
        if cur is not None and (line.startswith("    ") or line.startswith("  - ")):
            cur["lines"].append(line)
    return keys, None


def parse_map_block(entry):
    inline = entry["inline"]
    if inline == "{}":
        return {}, None
    if inline.startswith("{") and inline.endswith("}"):
        inner = inline[1:-1].strip()
        res = {}
        if inner:
            for part in inner.split(","):
                if ":" not in part:
                    return None, "malformed inline map: %r" % inline
                k, v = part.split(":", 1)
                k = unquote(k)
                if k in res:
                    return None, "duplicate key %r in inline map" % k
                res[k] = unquote(v)
        return res, None
    if inline != "":
        return None, "expected map block or '{}', got scalar %r" % inline
    res = {}
    for line in entry["lines"]:
        m = re.match(r"^\s{4,}([^:\s][^:]*):\s*(.*)$", line)
        if not m:
            return None, "unrecognized map line: %r" % line.strip()
        k = unquote(m.group(1))
        if k in res:
            return None, "duplicate map key %r" % k
        res[k] = unquote(m.group(2))
    return res, None


def parse_struct_list_block(entry):
    inline = entry["inline"]
    if inline == "[]":
        return [], None
    if inline != "":
        return None, "expected list block or '[]', got scalar %r" % inline
    items = []
    cur = None
    for line in entry["lines"]:
        m = re.match(r"^\s*-\s+([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", line)
        if m:
            cur = {m.group(1): unquote(m.group(2))}
            items.append(cur)
            continue
        m = re.match(r"^\s+([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$", line)
        if m and cur is not None:
            cur[m.group(1)] = unquote(m.group(2))
            continue
        return None, "unrecognized list line: %r" % line.strip()
    return items, None


def parse_flow_color(s):
    s = s.strip()
    if not (s.startswith("{") and s.endswith("}")):
        return None
    inner = s[1:-1].strip()
    res = {}
    for part in inner.split(","):
        if ":" not in part:
            return None
        k, v = part.split(":", 1)
        k = k.strip()
        try:
            res[k] = float(v.strip())
        except ValueError:
            return None
    return res


def load_json_no_dups(text):
    dups = []

    def hook(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                dups.append(k)
            d[k] = v
        return d

    return json.loads(text, object_pairs_hook=hook), dups


def semver_tuple(v):
    if not isinstance(v, str):
        return None
    m = SEMVER_RE.match(v)
    if not m:
        return None
    nums = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    suffix = m.group(4) or ""
    if not suffix:
        return (nums, 1, "")
    return (nums, 0, suffix[1:])


def fmt(v):
    if v is None:
        return "None"
    if isinstance(v, str):
        return v
    try:
        return json.dumps(v, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        return str(v)


def normalize_field(raw, mode):
    if raw is None:
        return None
    if mode == "int":
        try:
            return int(unquote(str(raw)))
        except (TypeError, ValueError):
            return "non-int:%r" % (raw,)
    if mode == "hex_bytes":
        s = unquote(str(raw)).strip().lower()
        if s.endswith("i"):
            s = s[:-1]
        return s
    return unquote(str(raw))


def guid_from_assembly_name(stem):
    """Unity-style GUID from .NET Guid(md5(utf8(assemblyName))): byte-swapped first 3 fields."""
    raw = hashlib.md5(stem.encode("utf-8")).digest()
    return uuid.UUID(bytes_le=raw).hex


def parse_plugin_meta(text):
    res = {
        "has_plugin_importer": "PluginImporter:" in text,
        "guid": None,
        "serialized_version": None,
        "Any": None,
        "Editor": None,
    }
    m = re.search(r"^guid: ([0-9a-f]{32})\s*$", text, re.M)
    if m:
        res["guid"] = m.group(1)
    m = re.search(r"^  serializedVersion: (\d+)\s*$", text, re.M)
    if m:
        res["serialized_version"] = int(m.group(1))
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line in ("    Any:", "    Editor:"):
            key = line.strip()[:-1]
            for nxt in lines[i + 1:i + 4]:
                mm = re.match(r"^      enabled: (\d+)\s*$", nxt)
                if mm:
                    res[key] = int(mm.group(1))
                    break
    return res


class Verifier:
    def __init__(self, project, spec, mode):
        self.project = os.path.abspath(project)
        self.spec = spec
        self.mode = mode
        self.checks = []
        self.info = []
        self.file_hashes = {}
        self.dlls = None
        self.metas = None
        self.manifest_parse_error = None

    # -- helpers -----------------------------------------------------------------
    def path(self, rel):
        return os.path.join(self.project, *rel.replace("\\", "/").split("/"))

    def rel(self, abspath):
        return os.path.relpath(abspath, self.project).replace("\\", "/")

    def hash_file(self, rel):
        p = self.path(rel)
        if not os.path.isfile(p):
            return None
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    def hash_file_lf(self, rel):
        """sha256 after CRLF/CR -> LF normalization (for text files checked out by git on Windows)."""
        p = self.path(rel)
        if not os.path.isfile(p):
            return None
        try:
            with open(p, "rb") as f:
                data = f.read()
        except OSError:
            return None
        return hashlib.sha256(data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()

    def record(self, cid, section, ok, expected, actual, source, detail=None, structural=False):
        if ok:
            status = "PASS"
        elif structural or self.mode == "final":
            status = "FAIL"
        else:
            status = "PENDING"
        item = {
            "id": cid,
            "section": section,
            "status": status,
            "expected": expected,
            "actual": actual,
            "source": source,
        }
        if detail is not None:
            item["detail"] = detail
        self.checks.append(item)
        return ok

    def add_info(self, iid, message, data=None):
        item = {"id": iid, "message": message}
        if data is not None:
            item["data"] = data
        self.info.append(item)

    # -- project version ---------------------------------------------------------
    def check_project_version(self):
        sec = "project_version"
        pv = self.spec["project_version"]
        path = self.path(pv["file"])
        if not os.path.isfile(path):
            self.record("project_version.file", sec, False, pv["file"], "missing", pv["source"], structural=True)
            self.record("project_version.editor_version", sec, False, pv["expected_version_line"], "missing", pv["source"], structural=True)
            self.record("project_version.revision", sec, False, pv["expected_revision_line"], "missing", pv["source"], structural=True)
            return
        lines = [l.strip() for l in read_text(path).splitlines() if l.strip()]
        actual_version = None
        for l in lines:
            if l.startswith("m_EditorVersion:"):
                actual_version = l.split(":", 1)[1].strip()
        self.record(
            "project_version.editor_version", sec,
            actual_version == pv["editor_version"],
            pv["expected_version_line"],
            ("m_EditorVersion: " + actual_version) if actual_version is not None else None,
            pv["source"],
            structural=True,
        )
        rev_line = next((l for l in lines if l.startswith("m_EditorVersionWithRevision:")), None)
        self.record(
            "project_version.revision", sec,
            rev_line == pv["expected_revision_line"],
            pv["expected_revision_line"],
            rev_line,
            pv["source"],
            detail=None if rev_line == pv["expected_revision_line"] else "second ProjectVersion.txt line is required to pin the 6000.0.85f1 (ee7790f1426a) editor changeset",
        )

    # -- Editor/iOSBuild.cs hook --------------------------------------------------
    def check_editor_script(self):
        sec = "editor_script"
        es = self.spec["editor_script"]
        p = self.path(es["path"])
        actual = self.hash_file(es["path"])
        if actual is None:
            self.record("editor_script.sha256", sec, False, "sha256 " + es["sha256"], "file missing", es["source"], structural=True)
            return
        # The pinned sha256 is the canonical LF git blob (15,870 B). On Windows a
        # git checkout with core.autocrlf=true rewrites the same blob to CRLF
        # (16,238 B), and prepare_project.py copies it byte-for-byte; both are
        # the same CI script, so compare after CRLF/CR -> LF normalization too.
        normalized_actual = None
        raw_bytes = None
        try:
            with open(p, "rb") as f:
                raw_bytes = f.read()
            normalized_actual = hashlib.sha256(
                raw_bytes.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            ).hexdigest()
        except OSError:
            normalized_actual = None
        ok = actual == es["sha256"] or normalized_actual == es["sha256"]
        if ok and actual == es["sha256"]:
            detail = None
            shown = actual
        elif ok:
            detail = ("matched pinned CI sha256 after CRLF->LF normalization: raw sha256 %s / %d B "
                      "(Windows git core.autocrlf=true checkout of the LF git blob); lf-normalized sha256 %s"
                      % (actual, len(raw_bytes or b""), normalized_actual))
            shown = "%s (lf_normalized=%s)" % (actual, normalized_actual)
        else:
            detail = ("Assets/Editor/iOSBuild.cs differs from pinned CI scripts/taming/iOSBuild.cs@8a37e22 "
                      "(raw and LF-normalized sha256 both differ)")
            shown = actual
        self.record(
            "editor_script.sha256", sec,
            ok,
            "sha256 " + es["sha256"],
            shown,
            es["source"],
            detail=detail,
            structural=True,
        )

    # -- EditorBuildSettings scenes ----------------------------------------------
    def check_build_scenes(self):
        sec = "build_scenes"
        bs = self.spec["build_scenes"]
        expected = bs["expected"]
        path = self.path(bs["file"])
        if not os.path.isfile(path):
            self.record("build_scenes.parse", sec, False, bs["file"], "missing", bs["source"], structural=True)
            self._build_scene_failures(sec, bs, "EditorBuildSettings.asset missing")
            return
        keys, err = parse_unity_yaml_section(read_text(path), "EditorBuildSettings")
        if keys is None:
            self.record("build_scenes.parse", sec, False, "EditorBuildSettings YAML", err, bs["source"], structural=True)
            self._build_scene_failures(sec, bs, "EditorBuildSettings parse error: %s" % err)
            return
        entry = keys.get("m_Scenes")
        if entry is None:
            self.record("build_scenes.parse", sec, False, "m_Scenes list", "key missing", bs["source"], structural=True)
            self._build_scene_failures(sec, bs, "m_Scenes missing")
            return
        items, err = parse_struct_list_block(entry)
        if items is None:
            self.record("build_scenes.parse", sec, False, "m_Scenes list", err, bs["source"], structural=True)
            self._build_scene_failures(sec, bs, "m_Scenes parse error: %s" % err)
            return

        enabled_entries = [it for it in items if it.get("enabled") == "1"]
        ok = len(items) == bs["expected_count"] and len(enabled_entries) == bs["expected_count"]
        self.record(
            "build_scenes.count_enabled", sec, ok,
            "%d scenes, all enabled" % bs["expected_count"],
            "%d scenes, %d enabled" % (len(items), len(enabled_entries)),
            bs["source"],
            detail={"disabled_or_odd": [it for it in items if it.get("enabled") != "1"]} if not ok else None,
            structural=True,
        )

        actual_paths = [it.get("path") for it in items]
        expected_paths = [s["path"] for s in expected]
        self.record(
            "build_scenes.order_and_paths", sec,
            actual_paths == expected_paths,
            expected_paths,
            actual_paths,
            bs["source"],
            detail=None if actual_paths == expected_paths else "build list must keep the exported 9-scene order (scene 0 = OpeningTitle)",
            structural=True,
        )

        by_path = {}
        for it in items:
            p = it.get("path")
            if p in by_path:
                by_path[p] = "__DUPLICATE__"
            else:
                by_path[p] = it.get("guid")

        for s in expected:
            name = os.path.splitext(os.path.basename(s["path"]))[0]
            settings_guid = by_path.get(s["path"])
            meta_path = self.path(s["path"] + ".meta")
            meta_guid = None
            if os.path.isfile(meta_path):
                mm = re.search(r"^guid: ([0-9a-f]{32})", read_text(meta_path), re.M)
                meta_guid = mm.group(1) if mm else None
            ok = settings_guid == s["guid"] and meta_guid == s["guid"]
            self.record(
                "build_scenes.guid.%s" % name, sec, ok,
                "%s guid=%s" % (s["path"], s["guid"]),
                "EditorBuildSettings=%s, .meta=%s" % (settings_guid, meta_guid),
                bs["source"],
                detail=None if ok else "scene GUID in EditorBuildSettings.asset must match the scene .meta GUID (run 52768422933; GUIDs are re-randomized per export run)",
                structural=True,
            )

        missing_files = [s["path"] for s in expected if not os.path.isfile(self.path(s["path"]))]
        self.record(
            "build_scenes.files_exist", sec, not missing_files,
            "all %d scene files exist on disk" % len(expected),
            ("missing=%s" % fmt(missing_files)) if missing_files else "all present",
            "iOSBuild.cs L145-176 ValidateBuildScenes: every enabled scene must be imported and exist under the project root",
            detail={"missing_files": missing_files} if missing_files else None,
            structural=True,
        )

        disk_scenes = []
        assets_dir = self.path("Assets")
        if os.path.isdir(assets_dir):
            for dp, _dn, fn in os.walk(assets_dir):
                for name in fn:
                    if name.lower().endswith(".unity"):
                        disk_scenes.append(self.rel(os.path.join(dp, name)))
        disk_scenes.sort()
        expected_set = sorted(expected_paths)
        ok = disk_scenes == expected_set
        self.record(
            "build_scenes.disk_inventory", sec, ok,
            "%d bundled .unity files matching the 9-scene build list" % bs["expected_disk_scene_count"],
            "%d .unity files on disk" % len(disk_scenes),
            "prepared export has exactly 9 scenes; iOSBuild.cs L38 ExpectedSceneCount = 9",
            detail={"disk_scenes": disk_scenes, "only_on_disk": sorted(set(disk_scenes) - set(expected_set)), "only_in_build_list": sorted(set(expected_set) - set(disk_scenes))} if not ok else None,
            structural=True,
        )

    def _build_scene_failures(self, sec, bs, why):
        for cid in ("build_scenes.count_enabled", "build_scenes.order_and_paths"):
            self.record(cid, sec, False, cid.split(".")[-1], why, bs["source"], structural=True)
        for s in bs["expected"]:
            name = os.path.splitext(os.path.basename(s["path"]))[0]
            self.record("build_scenes.guid.%s" % name, sec, False, s["path"] + " guid=" + s["guid"], why, bs["source"], structural=True)
        self.record("build_scenes.files_exist", sec, False, "all %d scene files exist on disk" % len(bs["expected"]), why, bs["source"], structural=True)
        self.record("build_scenes.disk_inventory", sec, False, "9 bundled .unity files", why, bs["source"], structural=True)

    # -- ProjectSettings.asset ----------------------------------------------------
    def check_player_settings(self):
        sec = "player_settings"
        ps = self.spec["player_settings"]
        path = self.path(ps["file"])
        if not os.path.isfile(path):
            self.record("PS.parse", sec, False, ps["file"], "missing", "prepare_project.py installs exported ProjectSettings.asset", structural=True)
            self._player_failures(sec, ps, "ProjectSettings.asset missing")
            return None
        keys, err = parse_unity_yaml_section(read_text(path), ps["root_key"])
        if keys is None:
            self.record("PS.parse", sec, False, ps["root_key"] + " YAML", err, "exported ProjectSettings.asset", structural=True)
            self._player_failures(sec, ps, "ProjectSettings.asset parse error: %s" % err)
            return None

        for item in ps["scalars"]:
            cid = "PS." + item["id"]
            entry = keys.get(item["key"])
            detail = None
            if entry is None:
                actual = None
                ok = False
                detail = "key missing from PlayerSettings"
            else:
                raw = entry["inline"]
                if item["type"] == "int":
                    try:
                        actual = int(unquote(raw))
                        ok = actual == item["expected"]
                    except (TypeError, ValueError):
                        actual = raw
                        ok = False
                else:
                    if raw == "" and entry["lines"]:
                        actual = " | ".join(l.strip() for l in entry["lines"])
                    else:
                        actual = unquote(raw)
                    accepted = item.get("accepted", [item["expected"]])
                    ok = actual in accepted
                if not ok:
                    note = item.get("note") or item.get("source")
                    detail = note if note else None
            self.record(cid, sec, ok, item["expected"], actual, item["source"], detail=detail)

        col = ps["color"]
        entry = keys.get(col["key"])
        expected_col = col["expected"]
        if entry is None:
            ok = False
            actual = None
            detail = "key missing from PlayerSettings"
        else:
            parsed = parse_flow_color(entry["inline"])
            if parsed is None:
                ok = False
                actual = entry["inline"]
                detail = "expected flow mapping {r: ..., g: ..., b: ..., a: ...}"
            else:
                actual = parsed
                ok = all(k in parsed and abs(parsed[k] - float(v)) <= col["tolerance"] for k, v in expected_col.items())
                detail = None if ok else "channel value differs beyond tolerance %g" % col["tolerance"]
        self.record("PS." + col["id"], sec, ok, expected_col, actual, col["source"], detail=detail, structural=True)

        for pm in ps["platform_maps"]:
            cid = "PS." + pm["id"]
            entry = keys.get(pm["key"])
            detail = None
            if entry is None:
                ok = False
                actual = None
                detail = "key missing from PlayerSettings"
            else:
                mapping, err = parse_map_block(entry)
                if mapping is None:
                    ok = False
                    actual = entry["inline"] or "unparsed block"
                    detail = err
                else:
                    platform = pm["platform"]
                    if platform in mapping:
                        raw = mapping[platform]
                        if pm["type"] == "int":
                            try:
                                actual = int(raw)
                                ok = actual == pm["expected"]
                            except (TypeError, ValueError):
                                actual = raw
                                ok = False
                        else:
                            actual = raw
                            ok = actual == pm["expected"]
                    else:
                        alt = [k for k in pm.get("noncanonical_platforms", []) if k in mapping]
                        if alt:
                            actual = {alt[0]: mapping[alt[0]]}
                            ok = False
                            detail = "found noncanonical platform key %r; Unity serializes this iOS map under key %r" % (alt[0], platform)
                        else:
                            actual = mapping if mapping else {}
                            ok = False
                            detail = "platform key %r missing" % platform
            self.record(cid, sec, ok, {pm["platform"]: pm["expected"]}, actual, pm["source"], detail=detail)

        for fk in ps["forbidden_keys"]:
            entry = keys.get(fk["key"])
            ok = entry is None
            self.record(
                "PS.forbidden." + fk["id"], sec, ok,
                "key absent",
                "absent" if ok else "present at line %d" % entry["line"],
                fk["source"],
                detail=fk["reason"] if not ok else None,
                structural=True,
            )

        for sl in ps["struct_lists"]:
            cid = "PS." + sl["id"]
            entry = keys.get(sl["key"])
            expected_display = {ex["field"]: ex["value"] for ex in sl["expect"]}
            expected_display["m_BuildTarget"] = sl["build_target"]
            detail = None
            if entry is None:
                ok = False
                actual = None
                detail = "key missing from PlayerSettings"
            else:
                items, err = parse_struct_list_block(entry)
                if items is None:
                    ok = False
                    actual = entry["inline"] or "unparsed block"
                    detail = err
                else:
                    matches = [it for it in items if it.get("m_BuildTarget") == sl["build_target"]]
                    if len(matches) == 0:
                        ok = False
                        actual = "no entry for m_BuildTarget: %s" % sl["build_target"]
                        detail = {"entries_present": items}
                    elif len(matches) > 1:
                        ok = False
                        actual = matches
                        detail = "duplicate entries for m_BuildTarget: %s" % sl["build_target"]
                    else:
                        it = matches[0]
                        mismatches = []
                        for ex in sl["expect"]:
                            got = normalize_field(it.get(ex["field"]), ex["normalize"])
                            if got != ex["value"]:
                                mismatches.append({"field": ex["field"], "expected": ex["value"], "actual": it.get(ex["field"]), "normalized": got})
                        ok = not mismatches
                        actual = it
                        if mismatches:
                            detail = {"mismatches": mismatches}
            self.record(cid, sec, ok, expected_display, actual, sl["source"], detail=detail)
        return keys

    def _player_failures(self, sec, ps, why):
        for item in ps["scalars"]:
            self.record("PS." + item["id"], sec, False, item["expected"], why, item["source"])
        col = ps["color"]
        self.record("PS." + col["id"], sec, False, col["expected"], why, col["source"], structural=True)
        for fk in ps["forbidden_keys"]:
            self.record("PS.forbidden." + fk["id"], sec, False, "key absent", why, fk["source"], structural=True)
        for pm in ps["platform_maps"]:
            self.record("PS." + pm["id"], sec, False, {pm["platform"]: pm["expected"]}, why, pm["source"])
        for sl in ps["struct_lists"]:
            self.record("PS." + sl["id"], sec, False, sl["build_target"], why, sl["source"])

    # -- Packages/manifest.json + plugin tree ------------------------------------
    def check_manifest(self, ps_keys):
        sec = "manifest"
        ms = self.spec["manifest"]
        path = self.path(ms["file"])
        deps = None
        dups = None
        self.manifest_parse_error = None
        if not os.path.isfile(path):
            self.manifest_parse_error = "missing"
            self.record("manifest.file", sec, False, ms["file"], "missing", "Unity package manifest required", structural=True)
        else:
            try:
                doc, dups = load_json_no_dups(read_text(path))
            except Exception as exc:  # noqa: BLE001 - report exact parse failure
                self.manifest_parse_error = "parse error: %s" % exc
                self.record("manifest.file", sec, False, "valid JSON", "parse error: %s" % exc, "Unity package manifest must be valid JSON", structural=True)
                dups = None
            else:
                if not isinstance(doc, dict) or not isinstance(doc.get("dependencies"), dict):
                    self.manifest_parse_error = "schema: expected object with dependencies map"
                    self.record("manifest.file", sec, False, "object with dependencies map", type(doc).__name__, "Unity package manifest schema", structural=True)
                else:
                    deps = doc["dependencies"]
                    self.record("manifest.file", sec, True, "valid JSON object with dependencies map", "%d dependencies" % len(deps), "Unity package manifest schema")

        if self.manifest_parse_error and self.manifest_parse_error != "missing":
            self.record("manifest.no_duplicate_keys", sec, False, "no duplicate JSON keys", "manifest unparseable: %s" % self.manifest_parse_error, "invalid duplicate dependency keys would silently override pins", structural=True)
        elif self.manifest_parse_error == "missing":
            self.record("manifest.no_duplicate_keys", sec, False, "no duplicate JSON keys", "manifest missing", "invalid duplicate dependency keys would silently override pins", structural=True)
        else:
            self.record(
                "manifest.no_duplicate_keys", sec, not dups,
                "no duplicate JSON keys",
                "none" if not dups else dups,
                "invalid duplicate dependency keys would silently override pins",
                structural=True,
            )

        # scan plugin directory first (independent of manifest parse)
        pdir = self.path(ms["plugin_dir"])
        dlls = None
        metas = None
        if os.path.isdir(pdir):
            dlls = []
            metas = []
            for name in os.listdir(pdir):
                full = os.path.join(pdir, name)
                if not os.path.isfile(full):
                    continue
                if name.lower().endswith(".dll"):
                    dlls.append(name)
                elif name.lower().endswith(".dll.meta"):
                    metas.append(name)
            dlls.sort()
            metas.sort()
        self.dlls = dlls
        self.metas = metas

        def dep_check(cid, ok, expected, actual, source, detail=None, structural=True):
            if deps is None:
                self.record(cid, sec, False, expected, "manifest dependencies unavailable (%s)" % (self.manifest_parse_error or "unparsed"), source, detail={"parse_error": self.manifest_parse_error} if self.manifest_parse_error else None, structural=True)
            else:
                self.record(cid, sec, ok, expected, actual, source, detail=detail, structural=structural)

        # 1. module inventory exact (34 modules at 1.0.0, no extra modules)
        expected_modules = ms["expected_modules"]
        modver = ms["module_version"]
        if deps is not None:
            mods = {k: v for k, v in deps.items() if k.startswith("com.unity.modules.")}
            missing = [m for m in expected_modules if m not in mods]
            extra = sorted(m for m in mods if m not in expected_modules)
            wrong = [{"module": m, "actual": mods[m], "expected": modver} for m in expected_modules if m in mods and mods[m] != modver]
            ok_mod = not missing and not extra and not wrong
            actual_mod = "%d module deps: %d/%d expected at %s, missing=%d, extra=%d, wrong_version=%d" % (
                len(mods), len(expected_modules) - len(missing) - len(wrong), len(expected_modules), modver, len(missing), len(extra), len(wrong))
            det_mod = {"missing": missing, "extra": extra, "wrong_version": wrong, "added_by_owner_patch": ms["added_modules"]} if not ok_mod else None
        else:
            ok_mod, actual_mod, det_mod = False, None, None
        dep_check(
            "manifest.module_inventory_exact", ok_mod,
            "%d built-in com.unity.modules.* at %s (exact original runtime module set)" % (len(expected_modules), modver),
            actual_mod,
            "owner overlay TAM04-17: manifest repaired to the exact original PerformanceTestRunInfo.json module set (31 baseline + %s)" % ", ".join(ms["added_modules"]),
            detail=det_mod, structural=False,
        )

        # 2. module set cross-check against original runtime PerformanceTestRunInfo.json
        rt_rel = ms["runtime_dependency_source"]
        rt_path = self.path(rt_rel)
        rt_error = None
        runtime_mod_map = None
        runtime_non_modules = []
        if not os.path.isfile(rt_path):
            rt_error = "%s missing" % rt_rel
        else:
            try:
                rt_doc = json.loads(read_text(rt_path))
                rt_deps = rt_doc["Dependencies"]
                runtime_mod_map = {}
                for entry in rt_deps:
                    if not isinstance(entry, str) or "@" not in entry:
                        raise ValueError("unexpected Dependencies entry %r" % (entry,))
                    name, ver = entry.rsplit("@", 1)
                    if name.startswith("com.unity.modules."):
                        runtime_mod_map[name] = ver
                    else:
                        runtime_non_modules.append(name)
            except Exception as exc:  # noqa: BLE001
                rt_error = "%s parse error: %s" % (rt_rel, exc)
        if deps is None:
            self.record("manifest.runtime_module_set_crosscheck", sec, False, "manifest modules == runtime Dependencies modules", "manifest dependencies unavailable", "original runtime %s" % rt_rel, structural=True)
        elif rt_error:
            self.record("manifest.runtime_module_set_crosscheck", sec, False, "manifest modules == runtime Dependencies modules", rt_error, "original runtime %s" % rt_rel, structural=True)
        else:
            manifest_mod_map = {k: v for k, v in deps.items() if k.startswith("com.unity.modules.")}
            missing_rt = [m for m in sorted(runtime_mod_map) if m not in manifest_mod_map]
            extra_rt = [m for m in sorted(manifest_mod_map) if m not in runtime_mod_map]
            wrong_rt = [{"module": m, "manifest": manifest_mod_map[m], "runtime": runtime_mod_map[m]} for m in sorted(runtime_mod_map) if m in manifest_mod_map and manifest_mod_map[m] != runtime_mod_map[m]]
            ok_rt = not missing_rt and not extra_rt and not wrong_rt
            self.record(
                "manifest.runtime_module_set_crosscheck", sec, ok_rt,
                "manifest module names+versions == %d modules listed by original runtime %s" % (len(runtime_mod_map), rt_rel),
                "manifest has %d/%d runtime modules (missing=%d, extra=%d, version_mismatch=%d); runtime also lists %d non-module packages (documented evidence only under keep-plugins policy)" % (
                    len(runtime_mod_map) - len(missing_rt) - len(wrong_rt), len(runtime_mod_map), len(missing_rt), len(extra_rt), len(wrong_rt), len(runtime_non_modules)),
                "original game runtime Assets/Resources/PerformanceTestRunInfo.json Dependencies (67 entries = 34 modules + 33 non-module packages)",
                detail={"missing": missing_rt, "extra": extra_rt, "wrong_version": wrong_rt, "runtime_non_module_count": len(runtime_non_modules)} if not ok_rt else {"runtime_non_module_count": len(runtime_non_modules)},
            )

        # 3. no non-module dependencies (builtin_modules_only_keep_plugins policy)
        if deps is not None:
            non_mods = sorted(k for k in deps if not k.startswith("com.unity.modules."))
            documented = set(ms["owner_documented_not_added_packages"])
            ok_nm = not non_mods
            actual_nm = "%d dependencies: %d built-in modules, %d non-module" % (len(deps), len(deps) - len(non_mods), len(non_mods))
            det_nm = {"listed_non_module": [{"package": p, "value": deps[p], "in_original_runtime": p in documented} for p in non_mods]} if non_mods else None
        else:
            ok_nm, actual_nm, det_nm = False, None, None
        dep_check(
            "manifest.no_non_module_dependencies", ok_nm,
            "0 non-module dependencies (policy builtin_modules_only_keep_plugins: keep 24 plugin DLLs, do not add colliding UPM packages)",
            actual_nm,
            ms["policy"]["summary"] + " Source: " + ms["policy"]["source"],
            detail=det_nm,
        )

        # 4. exact version pins only
        if deps is not None:
            bad_pins = [{"package": k, "value": v} for k, v in sorted(deps.items()) if not isinstance(v, str) or not SEMVER_RE.match(v)]
            ok_pins = not bad_pins
            actual_pins = "%d dependencies, %d non-exact" % (len(deps), len(bad_pins))
            det_pins = {"invalid": bad_pins} if bad_pins else None
        else:
            ok_pins, actual_pins, det_pins = False, None, None
        dep_check(
            "manifest.version_pins_exact", ok_pins,
            "all dependency values are exact x.y.z semver pins",
            actual_pins,
            "reproducible pin set for CI Unity 6000.0.85f1 import; no file:, git, http, path or floating ranges",
            detail=det_pins,
        )

        # 5. dynamic guard: no retained plugin DLL duplicates an assembly of a listed UPM package
        if deps is not None and dlls is not None:
            conflicts = []
            for pkg, asms in sorted(ms["package_assembly_map"].items()):
                if pkg in deps:
                    for asm in asms:
                        if asm + ".dll" in dlls:
                            conflicts.append("%s.dll (provided by %s package) still in %s" % (asm, pkg, ms["plugin_dir"]))
            ok_dup = not conflicts
            actual_dup = "no conflicts" if not conflicts else "%d assembly conflicts" % len(conflicts)
            det_dup = {"conflicts": conflicts} if conflicts else None
        else:
            ok_dup, actual_dup, det_dup = False, None, None
        dep_check(
            "manifest.no_duplicate_package_assemblies", ok_dup,
            "no Assets/Plugins DLL duplicates an assembly provided by a listed non-module package",
            actual_dup,
            "package_assembly_map derived from registry tarball asmdef names + plugin DLL inventory (prebuilt DLLs incl. Unity.Burst.Unsafe); guards a future switch to UPM packages",
            detail=det_dup,
        )

        # 6. plugin inventory exact 24
        expected_dlls = sorted(ms["plugin_dlls"])
        if dlls is None:
            ok_inv = False
            actual_inv = "plugin directory missing: %s" % ms["plugin_dir"]
            det_inv = None
        else:
            extra_d = sorted(set(dlls) - set(expected_dlls))
            missing_d = sorted(set(expected_dlls) - set(dlls))
            ok_inv = not extra_d and not missing_d and len(dlls) == len(expected_dlls)
            actual_inv = "%d plugin DLLs in %s: missing=%d, extra=%d" % (len(dlls), ms["plugin_dir"], len(missing_d), len(extra_d))
            det_inv = {"missing": missing_d, "extra": extra_d, "present": dlls} if not ok_inv else None
        self.record(
            "manifest.plugin_inventory_exact", sec, ok_inv,
            "%d retained plugin DLLs: %s" % (len(expected_dlls), ", ".join(expected_dlls)),
            actual_inv,
            "owner overlay policy keeps 24 exported plugin DLLs (DOTween, Spine, System.Runtime.CompilerServices.Unsafe, __Generated + 19 Unity package runtime assemblies); prepare_project.py already dropped UnityEngine.UnityConsentModule.dll",
            detail=det_inv, structural=True,
        )

        # parse remaining plugin metas once
        parsed_metas = {}
        if dlls is not None:
            for dll in expected_dlls:
                mp = os.path.join(pdir, dll + ".meta")
                if os.path.isfile(mp):
                    parsed_metas[dll] = parse_plugin_meta(read_text(mp))

        # 7. plugin metas keep exported GUIDs + PluginImporter
        guid_expected = ms["plugin_dll_guids"]
        problems_guid = []
        for dll in expected_dlls:
            pm = parsed_metas.get(dll)
            if dll not in (dlls or []):
                problems_guid.append("%s: dll missing" % dll)
            elif pm is None:
                problems_guid.append("%s: .dll.meta missing" % dll)
            else:
                if pm["guid"] != guid_expected.get(dll):
                    problems_guid.append("%s: guid %s != expected %s" % (dll, pm["guid"], guid_expected.get(dll)))
                if not pm["has_plugin_importer"]:
                    problems_guid.append("%s: meta lacks PluginImporter:" % dll)
        self.record(
            "manifest.plugin_metas_expected_guids", sec, not problems_guid,
            "all %d plugin DLLs present with .dll.meta carrying the exported GUIDs (stable across export runs)" % len(expected_dlls),
            "all %d plugin metas match expected GUIDs" % len(expected_dlls) if not problems_guid else "%d problems" % len(problems_guid),
            "exported Assets/Plugins/*.dll.meta GUIDs (run 52768422933); owner overlay pins 24 metas (TAM04-22) and scenes reference these GUIDs",
            detail={"problems": problems_guid} if problems_guid else None, structural=True,
        )

        # 8. plugin GUID formula: .NET Guid(md5(assemblyName))
        problems_formula = []
        for dll in expected_dlls:
            pm = parsed_metas.get(dll)
            computed = guid_from_assembly_name(dll[:-4])
            if pm is None or pm["guid"] != computed:
                problems_formula.append({"dll": dll, "meta_guid": pm["guid"] if pm else None, "formula_guid": computed})
        self.record(
            "manifest.plugin_meta_guid_formula", sec, not problems_formula,
            "all %d plugin meta GUIDs == lowercase hex .NET Guid(md5(utf8(assemblyName)))" % len(expected_dlls),
            "%d/%d plugin meta GUIDs match formula" % (len(expected_dlls) - len(problems_formula), len(expected_dlls)),
            ms["plugin_guid_formula"],
            detail={"mismatches": problems_formula} if problems_formula else None, structural=True,
        )

        # 9. PluginImporter flags: serializedVersion 3, Any enabled 1, Editor enabled 1
        imp = ms["plugin_importer"]
        problems_imp = []
        for dll in expected_dlls:
            pm = parsed_metas.get(dll)
            if pm is None:
                problems_imp.append("%s: meta missing" % dll)
                continue
            if pm["serialized_version"] != imp["serialized_version"] or pm["Any"] != imp["Any"] or pm["Editor"] != imp["Editor"] or not pm["has_plugin_importer"]:
                problems_imp.append("%s: PluginImporter=%s serializedVersion=%s Any.enabled=%s Editor.enabled=%s" % (
                    dll, pm["has_plugin_importer"], pm["serialized_version"], pm["Any"], pm["Editor"]))
        self.record(
            "manifest.plugin_meta_importer_enabled", sec, not problems_imp,
            "all %d plugin metas: PluginImporter serializedVersion %d, Any.enabled %d, Editor.enabled %d" % (
                len(expected_dlls), imp["serialized_version"], imp["Any"], imp["Editor"]),
            "all %d metas enabled for Any+Editor" % len(expected_dlls) if not problems_imp else "%d problems" % len(problems_imp),
            "owner overlay TAM04-22 pins plugin metas Any=1 Editor=1; prepare_project.py patches the same fields on the prepared baseline; Editor-disabled plugin metas are rejected by CI validate_taming_project.py",
            detail={"problems": problems_imp} if problems_imp else None, structural=True,
        )

        # 10. all Assets/**/*.meta GUIDs unique (and every .meta has a guid)
        assets_dir = self.path("Assets")
        meta_count = 0
        guid_count = 0
        no_guid = []
        guid_owner = {}
        dup_guids = []
        if os.path.isdir(assets_dir):
            for dp, _dn, fn in os.walk(assets_dir):
                for name in fn:
                    if not name.endswith(".meta"):
                        continue
                    meta_count += 1
                    p = os.path.join(dp, name)
                    try:
                        head = open(p, "r", encoding="utf-8-sig", errors="replace").read(1024)
                    except OSError:
                        no_guid.append(self.rel(p))
                        continue
                    mm = re.search(r"^guid: ([0-9a-f]{32})", head, re.M)
                    if not mm:
                        no_guid.append(self.rel(p))
                        continue
                    guid_count += 1
                    g = mm.group(1)
                    if g in guid_owner:
                        dup_guids.append({"guid": g, "first": guid_owner[g], "second": self.rel(p)})
                    else:
                        guid_owner[g] = self.rel(p)
        ok_meta = not no_guid and not dup_guids
        self.record(
            "manifest.assets_meta_guids_unique", sec, ok_meta,
            "every Assets/**/*.meta has a unique 32-hex guid",
            "%d .meta files, %d guids, %d missing guid, %d duplicate GUIDs" % (meta_count, guid_count, len(no_guid), len(dup_guids)),
            "baseline prepared run 52768422933 has 3552 metas with unique GUIDs; owner overlay adds 68 .cs.meta -> 3620 metas, 0 collisions (TAM04-19)",
            detail={"meta_files_without_guid": no_guid[:20], "duplicate_guid_count": len(dup_guids), "duplicate_guids": dup_guids[:20]} if not ok_meta else None,
            structural=True,
        )

        # 11. every YAML reference to a plugin DLL GUID resolves to a present, enabled plugin
        guid_to_dll = {g: d for d, g in guid_expected.items()}
        exts = set(ms["reference_scan_extensions"])
        total_refs = 0
        ref_files = 0
        refs_per_dll = collections.Counter()
        problems_refs = []
        unresolved_by_guid = collections.Counter()
        pat = re.compile(rb"guid: (" + b"|".join(sorted(g.encode("ascii") for g in guid_to_dll)) + rb")")
        if os.path.isdir(assets_dir):
            for dp, _dn, fn in os.walk(assets_dir):
                for name in fn:
                    if os.path.splitext(name)[1] not in exts:
                        continue
                    p = os.path.join(dp, name)
                    try:
                        with open(p, "rb") as f:
                            data = f.read()
                    except OSError:
                        continue
                    if b"guid: " not in data:
                        continue
                    n = 0
                    for mm in pat.finditer(data):
                        g = mm.group(1).decode("ascii")
                        dll = guid_to_dll[g]
                        refs_per_dll[dll] += 1
                        n += 1
                        pm = parsed_metas.get(dll)
                        if dll not in (dlls or []) or pm is None or pm["guid"] != g or pm["Any"] != imp["Any"] or pm["Editor"] != imp["Editor"]:
                            unresolved_by_guid[g] += 1
                    if n:
                        total_refs += n
                        ref_files += 1
        for g, cnt in sorted(unresolved_by_guid.items()):
            problems_refs.append({"guid": g, "dll": guid_to_dll[g], "references": cnt, "reason": "plugin DLL/meta missing or not enabled Any+Editor"})
        ok_refs = not problems_refs
        self.record(
            "manifest.plugin_guid_references_resolve", sec, ok_refs,
            "every guid reference in scene/prefab/asset YAML to a plugin DLL GUID resolves to a present plugin DLL whose meta keeps that GUID with Any+Editor enabled",
            "%d references in %d YAML files across %d plugin assemblies: %s" % (
                total_refs, ref_files, len(refs_per_dll), "all resolve" if ok_refs else "%d unresolved GUIDs" % len(problems_refs)),
            "baseline prepared run 52768422933: %d refs in %d files (2178 in 9 scenes); owner overlay keeps all 24 plugin DLLs/metas, so all references stay resolvable" % (
                ms.get("expected_plugin_guid_reference_count"), ms.get("expected_plugin_guid_reference_files")),
            detail={
                "per_assembly": {d: refs_per_dll[d] for d in sorted(refs_per_dll)},
                "scan_extensions": sorted(exts),
                "expected_baseline_counts": {
                    "references": ms.get("expected_plugin_guid_reference_count"),
                    "files": ms.get("expected_plugin_guid_reference_files"),
                },
                "unresolved": problems_refs,
            },
            structural=True,
        )

        # 12. every Assets/**/*.meta has an existing asset/folder target (no orphan metas)
        orphan_metas = []
        if os.path.isdir(assets_dir):
            for dp, _dn, fn in os.walk(assets_dir):
                for name in fn:
                    if not name.endswith(".meta"):
                        continue
                    target = os.path.join(dp, name[:-5])
                    if not os.path.exists(target):
                        orphan_metas.append(self.rel(os.path.join(dp, name)))
        orphan_metas.sort()
        self.record(
            "manifest.meta_targets_exist", sec, not orphan_metas,
            "every Assets/**/*.meta has an existing asset or folder target (no orphan metas)",
            "0 orphan .meta files" if not orphan_metas else "%d orphan .meta files: %s" % (
                len(orphan_metas), ", ".join(orphan_metas[:10])),
            "tam04 brief (missing .cs.meta / dropped duplicate files); also detects CI drift where prepare_project.py@4fcdb10 drops zero-byte Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs while owner overlay 259a48c still adds its .meta",
            detail={"orphan_count": len(orphan_metas), "orphan_metas": orphan_metas[:50]} if orphan_metas else None,
            structural=True,
        )

    # -- info --------------------------------------------------------------------
    def add_infos(self):
        ms = self.spec["manifest"]
        self.add_info(
            "info.manifest_policy",
            ms["policy"]["summary"],
            {
                "policy_id": ms["policy"]["id"],
                "expected_modules": ms["expected_modules"],
                "added_modules_vs_baseline": ms["added_modules"],
                "runtime_non_module_dependencies_not_added": ms["owner_documented_not_added_packages"],
                "plugin_dlls_retained": ms["plugin_dlls"],
                "source": ms["policy"]["source"],
            },
        )
        pe = self.spec["policy_evidence"]
        self.add_info(
            "info.alternative_upm_package_evidence",
            pe["note"],
            {
                "original_runtime_dependency_total": pe["original_runtime_dependency_total"],
                "original_runtime_module_count": pe["original_runtime_module_count"],
                "original_runtime_non_module_count": pe["original_runtime_non_module_count"],
                "registry_served_2026_12_30": pe["alternative_upm_package_evidence_2026_12_30"]["registry_served"],
                "editor_bundled_plan_not_on_public_registry": pe["alternative_upm_package_evidence_2026_12_30"]["editor_bundled_plan_not_on_public_registry"],
                "active_in_delivered_overlay": False,
            },
        )
        owner = self.spec["unity"]
        expected_hashes = owner.get("owner_delivered_sha256", {})
        mismatches = []
        normalized_matches = []
        matches = 0
        for rel, want in sorted(expected_hashes.items()):
            got = self.file_hashes.get(rel)
            if got == want:
                matches += 1
                continue
            norm = self.hash_file_lf(rel)
            if norm == want:
                matches += 1
                normalized_matches.append({
                    "path": rel,
                    "raw_sha256": got,
                    "lf_normalized_sha256": norm,
                    "note": "matched owner-delivered hash after CRLF->LF normalization (Windows git core.autocrlf=true checkout of the LF blob)",
                })
            else:
                mismatches.append({"path": rel, "expected": want, "actual": got, "lf_normalized": norm})
        self.add_info(
            "info.owner_delivered_overlay",
            "Owner-delivered overlay agent-56/tam04 @ %s (%d files, %d bytes) final-state hash comparison on prepared export run %s: %d/%d recorded final file hashes match (a baseline project naturally differs on replaced files)." % (
                owner["owner_overlay_commit"][:8], owner["owner_overlay_files"], owner["owner_overlay_bytes"], owner["export_run"], matches, len(expected_hashes)),
            {
                "branch": owner["owner_overlay_branch"],
                "commit": owner["owner_overlay_commit"],
                "branch_tip_checked": owner.get("owner_branch_tip_checked"),
                "files": owner["owner_overlay_files"],
                "bytes": owner["owner_overlay_bytes"],
                "export_run": owner["export_run"],
                "export_artifact": owner["export_artifact"],
                "hash_matches": matches,
                "hash_total": len(expected_hashes),
                "normalized_matches": normalized_matches,
                "hash_mismatches": mismatches,
                "all_match": not mismatches,
            },
        )
        self.add_info(
            "info.no_unity_editor_on_verifier_host",
            "This verifier is static/read-only on a Windows host without a Unity 6000.0.85f1 editor: YAML/JSON expectations are derived from UnityCsReference, public 6000.0.85f1 samples and iOSBuild.cs@CI 8a37e22. A real macOS/Unity batchmode import + iOS build (taming-ios workflow) remains the acceptance gate.",
        )

    # -- run/report ---------------------------------------------------------------
    def run(self):
        for rel in HASH_FILES:
            self.file_hashes[rel] = self.hash_file(rel)
        self.check_project_version()
        self.check_editor_script()
        self.check_build_scenes()
        ps_keys = self.check_player_settings()
        self.check_manifest(ps_keys)
        self.add_infos()

        counts = {"PASS": 0, "FAIL": 0, "PENDING": 0}
        for c in self.checks:
            counts[c["status"]] += 1
        exit_code = 1 if counts["FAIL"] > 0 else 0
        summary = {
            "pass": counts["PASS"],
            "fail": counts["FAIL"],
            "pending": counts["PENDING"],
            "checks": len(self.checks),
            "info": len(self.info),
        }
        report = {
            "schema": REPORT_SCHEMA,
            "task": self.spec["task"],
            "verifier": self.spec["verifier"],
            "mode": self.mode,
            "project": self.project,
            "spec_schema": self.spec["schema"],
            "unity_version": self.spec["unity"]["version"],
            "export_run": self.spec["unity"]["export_run"],
            "summary": summary,
            "exit_code": exit_code,
            "file_sha256": self.file_hashes,
            "checks": self.checks,
            "info": self.info,
        }
        return report


def print_report(report, verbose):
    print("tam04 project config verifier (agent-12) mode=%s unity=%s export_run=%s" % (
        report["mode"], report["unity_version"], report["export_run"]))
    print("project: %s" % report["project"])
    s = report["summary"]
    print("checks: %d  PASS %d  FAIL %d  PENDING %d  INFO %d" % (s["checks"], s["pass"], s["fail"], s["pending"], s["info"]))
    for c in report["checks"]:
        if c["status"] == "PASS" and not verbose:
            continue
        line = "[%s] %s: expected=%s actual=%s" % (c["status"], c["id"], fmt(c["expected"]), fmt(c["actual"]))
        if c["status"] != "PASS" and c.get("detail") is not None:
            line += " detail=%s" % fmt(c["detail"])
        print(line)
        if c["status"] != "PASS" and verbose:
            print("    source: %s" % c["source"])
    if report["exit_code"] == 0:
        if s["pending"]:
            print("RESULT: PASS (baseline audit: %d expectations pending for owner patch, %d already satisfied)" % (s["pending"], s["pass"]))
        else:
            print("RESULT: PASS (%d/%d checks)" % (s["pass"], s["checks"]))
    else:
        print("RESULT: FAIL (%d failed checks)" % s["fail"])


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Read-only verifier for Taming tam04 ProjectSettings/iOS + manifest expectations")
    ap.add_argument("--project", required=True, help="path to a prepared Unity project (baseline) or prepared+overlaid project (final)")
    ap.add_argument("--mode", choices=("final", "baseline"), default="final", help="final: all expectations must pass; baseline: unmet expectations are PENDING (default: final)")
    ap.add_argument("--spec", default=os.path.join(here, "expected_project_config.json"), help="expectation spec JSON (default: expected_project_config.json next to this script)")
    ap.add_argument("--json", dest="json_out", default=None, help="write full JSON report to this path")
    ap.add_argument("--verbose", action="store_true", help="print PASS lines and failure sources")
    args = ap.parse_args(argv)

    try:
        spec = json.loads(read_text(args.spec))
    except Exception as exc:  # noqa: BLE001
        print("ERROR: cannot load spec %s: %s" % (args.spec, exc), file=sys.stderr)
        return 2
    if not isinstance(spec, dict) or spec.get("schema") != SPEC_SCHEMA:
        print("ERROR: unsupported spec schema in %s" % args.spec, file=sys.stderr)
        return 2
    if not os.path.isdir(args.project):
        print("ERROR: project directory not found: %s" % args.project, file=sys.stderr)
        return 2

    v = Verifier(args.project, spec, args.mode)
    try:
        report = v.run()
    except Exception as exc:  # noqa: BLE001
        print("ERROR: verifier crashed: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 2

    print_report(report, args.verbose)
    if args.json_out:
        out_dir = os.path.dirname(os.path.abspath(args.json_out))
        if out_dir and not os.path.isdir(out_dir):
            os.makedirs(out_dir, exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
            f.write("\n")
        print("JSON report: %s" % os.path.abspath(args.json_out))
    return report["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
