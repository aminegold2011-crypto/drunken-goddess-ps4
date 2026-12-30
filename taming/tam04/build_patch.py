#!/usr/bin/env python3
"""Build the tam04 Unity project configuration overlay from a prepared project.

Usage:
  build_patch.py <prepared-UnityProject-dir> <overlay-out-dir>

The input is a UnityProject produced by scripts/taming/prepare_project.py from
the tam03/tam06 run 52768422933 export (artifact 18249570915). The output is a
copy-only overlay (Assets/, Packages/, ProjectSettings/ plus README.md and
manifest.json at the root) accepted by scripts/taming/apply_taming_overlay.py.

The script is deterministic and refuses to run against an unexpected baseline
so an export rerun with re-randomized GUIDs cannot be silently corrupted.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import sys

EXPECTED_UNITY_VERSION = "6000.0.85f1"
EXPECTED_REVISION = "ee7790f1426a"
BUNDLE_ID = "com.warumiyo.tamingmassageparlor"
BASELINE_PROJECT_SETTINGS_SHA256 = "852973792a943c8438ad7b7939518031926ff435fad0b83bbc0f7f4f0506ce4e"
BASELINE_MASSAGE_ROOM_SHA256 = "e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9"
EXPECTED_BASE_DOCS = 1506
MISSING_MODULES = (
    "com.unity.modules.accessibility",
    "com.unity.modules.hierarchycore",
    "com.unity.modules.subsystems",
)
EXPECTED_SCENES = (
    "Assets/Scenes/OpeningTitle.unity",
    "Assets/Scenes/StartMenu.unity",
    "Assets/Scenes/Opening.unity",
    "Assets/Scenes/Lobby.unity",
    "Assets/Scenes/MassageRoom.unity",
    "Assets/Scenes/Reception.unity",
    "Assets/Scenes/DateSkip.unity",
    "Assets/LockerMiniGame/Scenes/LockerMiniGame.unity",
    "Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity",
)
EXPECTED_REL_SCENES = (
    "Assets/Scenes/OpeningTitle.unity",
    "Assets/Scenes/StartMenu.unity",
    "Assets/Scenes/Opening.unity",
    "Assets/Scenes/Lobby.unity",
    "Assets/Scenes/MassageRoom.unity",
    "Assets/Scenes/Reception.unity",
    "Assets/Scenes/DateSkip.unity",
    "Assets/LockerMiniGame/Scenes/LockerMiniGame.unity",
    "Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity",
)
# Orphan MonoBehaviours in MassageRoom.unity (run 52768422933):
#   1108 -> guid dbbf95a7d8276e45c738f588a71798c2 (Assembly-CSharp / MassageDebugTool)
#   1388 -> guid b59dea4edaf6998877c99268e575505e (Assembly-CSharp / LanguageDebugSwitcher)
#   1209/1333/1412 -> m_Script: {fileID: 0} on Text_Rage GameObjects.
ORPHAN_COMPONENTS = {
    1108: ("guid", "dbbf95a7d8276e45c738f588a71798c2", 71),
    1388: ("guid", "b59dea4edaf6998877c99268e575505e", 308),
    1209: ("fileid0", "{fileID: 0}", 157),
    1333: ("fileid0", "{fileID: 0}", 268),
    1412: ("fileid0", "{fileID: 0}", 330),
}
BASE_MB_KEYS = {
    "m_ObjectHideFlags", "m_CorrespondingSourceObject", "m_PrefabInstance",
    "m_PrefabAsset", "m_GameObject", "m_Enabled", "m_EditorHideFlags",
    "m_Script", "m_Name", "m_EditorClassIdentifier",
}
FORBIDDEN_PACKAGES = (
    "com.unity.ugui", "com.unity.inputsystem", "com.unity.textmeshpro",
    "com.unity.render-pipelines.universal", "com.unity.render-pipelines.core",
    "com.unity.render-pipelines.universal-config", "com.unity.shadergraph",
    "com.unity.2d.animation", "com.unity.2d.common", "com.unity.2d.spriteshape",
    "com.unity.2d.pixel-perfect", "com.unity.2d.psdimporter", "com.unity.2d.sprite",
    "com.unity.2d.aseprite", "com.unity.2d.tilemap", "com.unity.2d.tilemap.extras",
    "com.unity.burst", "com.unity.collections", "com.unity.mathematics",
    "com.unity.feature.2d", "com.unity.rendering.light-transport",
    "com.esotericsoftware.spine.spine-csharp", "com.esotericsoftware.spine.spine-unity",
)
PROJECT_SETTINGS_REPLACEMENTS = [
    ("  allowedAutorotateToPortrait: 1\n", "  allowedAutorotateToPortrait: 0\n"),
    ("  allowedAutorotateToPortraitUpsideDown: 1\n", "  allowedAutorotateToPortraitUpsideDown: 0\n"),
    ("  applicationIdentifier: {}\n",
     "  applicationIdentifier:\n    iPhone: %s\n" % BUNDLE_ID),
    ("  buildNumber: {}\n", "  buildNumber:\n    iPhone: 1\n"),
    ("  overrideDefaultApplicationIdentifier: 0\n", "  overrideDefaultApplicationIdentifier: 1\n"),
    ("  iPhoneSdkVersion: 0\n", "  iPhoneSdkVersion: 988\n"),
    ("  iOSTargetOSVersionString:\n", "  iOSTargetOSVersionString: 15.0\n"),
    ("  uIRequiresFullScreen: 0\n", "  uIRequiresFullScreen: 1\n"),
    ("  uIStatusBarHidden: 0\n", "  uIStatusBarHidden: 1\n"),
    ("  appleEnableAutomaticSigning: 0\n", "  appleEnableAutomaticSigning: 2\n"),
    ("  m_BuildTargetGraphicsAPIs: []\n",
     "  m_BuildTargetGraphicsAPIs:\n"
     "  - m_BuildTarget: iOSSupport\n"
     "    m_APIs: 10000000\n"
     "    m_Automatic: 0\n"),
    ("  m_BuildTargetDefaultTextureCompressionFormat: []\n",
     "  m_BuildTargetDefaultTextureCompressionFormat:\n"
     "  - serializedVersion: 3\n"
     "    m_BuildTarget: iOS\n"
     "    m_Formats: 03000000\n"),
    ("  platformArchitecture: {}\n", "  platformArchitecture:\n    iPhone: 1\n"),
    ("  scriptingBackend: {}\n", "  scriptingBackend:\n    iPhone: 1\n"),
    ("  il2cppCompilerConfiguration: {}\n", "  il2cppCompilerConfiguration:\n    iPhone: 1\n"),
    ("  managedStrippingLevel: {}\n", "  managedStrippingLevel:\n    iPhone: 0\n"),
    ("  apiCompatibilityLevelPerPlatform: {}\n",
     "  apiCompatibilityLevelPerPlatform:\n    iPhone: 3\n"),
]


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    with open(path, "rb") as handle:
        return sha256_bytes(handle.read())


def read_text(path):
    with open(path, encoding="utf-8", errors="strict", newline="") as handle:
        return handle.read()


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def hash_guid(seed):
    """Unity/AssetRipper style GUID: .NET Guid(md5(seed)) byte order, lowercase hex."""
    digest = bytearray(hashlib.md5(seed.encode("utf-8")).digest())
    digest[0:4] = digest[0:4][::-1]
    digest[4:6] = digest[4:6][::-1]
    digest[6:8] = digest[6:8][::-1]
    return digest.hex()


def script_guid(assembly, namespace, type_name):
    return hash_guid(assembly + namespace + type_name)


def find_meta_guid(text):
    m = re.search(r"^guid: ([0-9a-f]{32})\r?$", text, re.M)
    if not m:
        raise RuntimeError("meta has no guid")
    return m.group(1)


def classify_assembly(rel):
    if rel.startswith("Assets/Plugins/Assembly-CSharp-firstpass/"):
        return "Assembly-CSharp-firstpass"
    if rel.startswith("Assets/Editor/"):
        return "Assembly-CSharp-Editor"
    return "Assembly-CSharp"


def parse_script_type(text, stem):
    ns = re.findall(r"(?m)^\s*namespace\s+([\w\.]+)", text)
    types = re.findall(
        r"(?m)^\s*(?:public\s+|internal\s+|private\s+)?"
        r"(?:sealed\s+|abstract\s+|static\s+|partial\s+|unsafe\s+)*"
        r"(?:class|struct|enum|interface)\s+(\w+)",
        text,
    )
    if not types:
        if text.strip():
            raise RuntimeError("no type found in non-empty script: " + stem)
        return (ns[0] if ns else ""), stem
    return (ns[0] if ns else ""), types[0]


def find_missing_script_metas(project):
    assets = os.path.join(project, "Assets")
    missing = []
    existing_guids = {}
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(".meta"):
                continue
            path = os.path.join(root, name)
            text = read_text(path)
            m = re.search(r"^guid: ([0-9a-f]{32})\r?$", text, re.M)
            if m:
                existing_guids[m.group(1)] = os.path.relpath(path, project).replace(os.sep, "/")
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(".cs"):
                continue
            path = os.path.join(root, name)
            if os.path.exists(path + ".meta"):
                continue
            rel = os.path.relpath(path, project).replace(os.sep, "/")
            text = read_text(path)
            stem = os.path.splitext(name)[0]
            namespace, type_name = parse_script_type(text, stem)
            assembly = classify_assembly(rel)
            guid = script_guid(assembly, namespace, type_name)
            missing.append({
                "rel": rel,
                "assembly": assembly,
                "namespace": namespace,
                "type": type_name,
                "guid": guid,
                "source_suffix": path[len(project):].replace(os.sep, "/").lstrip("/"),
            })
    return missing, existing_guids


def verify_existing_script_metas(project):
    """Every existing .cs.meta must match the deterministic script GUID formula."""
    mismatches = []
    checked = 0
    for root, dirs, files in os.walk(os.path.join(project, "Assets")):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(".cs"):
                continue
            path = os.path.join(root, name)
            meta_path = path + ".meta"
            if not os.path.exists(meta_path):
                continue
            rel = os.path.relpath(path, project).replace(os.sep, "/")
            text = read_text(path)
            namespace, type_name = parse_script_type(text, os.path.splitext(name)[0])
            expected = script_guid(classify_assembly(rel), namespace, type_name)
            actual = find_meta_guid(read_text(meta_path))
            checked += 1
            if actual != expected:
                mismatches.append((rel, actual, expected))
    if mismatches:
        raise RuntimeError("existing .cs.meta GUID formula mismatches: %r" % mismatches[:5])
    return checked


def make_script_meta(guid, time_created):
    return (
        "fileFormatVersion: 2\n"
        "guid: %s\n"
        "timeCreated: %d\n"
        "licenseType: Free\n"
        "MonoImporter:\n"
        "  serializedVersion: 2\n"
        "  externalObjects: {}\n"
        "  defaultReferences: []\n"
        "  executionOrder: 0\n"
        "  icon: {fileID: 0}\n"
        "  userData:\n"
        "  assetBundleName:\n"
        "  assetBundleVariant:\n"
    ) % (guid, time_created)


def project_settings_script_time_created(project):
    counts = collections.Counter()
    for root, dirs, files in os.walk(os.path.join(project, "Assets")):
        for name in files:
            if not name.endswith(".cs.meta"):
                continue
            m = re.search(r"^timeCreated: (\d+)\r?$", read_text(os.path.join(root, name)), re.M)
            if m:
                counts[int(m.group(1))] += 1
    if not counts:
        raise RuntimeError("no existing .cs.meta timeCreated values")
    value, count = counts.most_common(1)[0]
    if count != sum(counts.values()):
        raise RuntimeError("existing .cs.meta timeCreated values not uniform: %r" % counts)
    return value


def patch_project_settings(project):
    path = os.path.join(project, "ProjectSettings", "ProjectSettings.asset")
    raw = open(path, "rb").read()
    if sha256_bytes(raw) != BASELINE_PROJECT_SETTINGS_SHA256:
        raise RuntimeError(
            "ProjectSettings.asset baseline sha256 mismatch: %s != %s"
            % (sha256_bytes(raw), BASELINE_PROJECT_SETTINGS_SHA256))
    text = raw.decode("utf-8")
    if "\r" in text:
        raise RuntimeError("ProjectSettings.asset has unexpected CR line endings")
    for old, new in PROJECT_SETTINGS_REPLACEMENTS:
        count = text.count(old)
        if count != 1:
            raise RuntimeError("ProjectSettings replacement expected 1 match, got %d: %r" % (count, old))
        text = text.replace(old, new, 1)
    if "PLACEHOLDER" in text:
        raise RuntimeError("internal placeholder leaked into ProjectSettings.asset")
    return text


def patch_project_version(project):
    path = os.path.join(project, "ProjectSettings", "ProjectVersion.txt")
    text = read_text(path)
    expected_prefix = "m_EditorVersion: %s\n" % EXPECTED_UNITY_VERSION
    if text.strip() == "m_EditorVersion: %s" % EXPECTED_UNITY_VERSION:
        text = expected_prefix + "m_EditorVersionWithRevision: %s (%s)\n" % (
            EXPECTED_UNITY_VERSION, EXPECTED_REVISION)
    elif text != expected_prefix + "m_EditorVersionWithRevision: %s (%s)\n" % (
            EXPECTED_UNITY_VERSION, EXPECTED_REVISION):
        raise RuntimeError("unexpected ProjectVersion.txt: %r" % text)
    return text


def patch_manifest(project):
    path = os.path.join(project, "Packages", "manifest.json")
    raw = read_text(path)
    obj = json.loads(raw)
    rendered = json.dumps(obj, indent=2, sort_keys=True)
    if rendered != raw.rstrip("\n"):
        raise RuntimeError("manifest.json formatting differs from sorted 2-space JSON dump")
    deps = obj.get("dependencies")
    if not isinstance(deps, dict) or len(deps) != 31:
        raise RuntimeError("unexpected baseline manifest dependencies: %d" % (len(deps) if isinstance(deps, dict) else -1))
    existing = sorted(deps)
    for name in FORBIDDEN_PACKAGES:
        if name in deps:
            raise RuntimeError("baseline manifest unexpectedly contains colliding package " + name)
    for name in MISSING_MODULES:
        if name in deps:
            raise RuntimeError("module already present in baseline manifest: " + name)
        deps[name] = "1.0.0"
    for name in sorted(deps):
        if not name.startswith("com.unity.modules.") or deps[name] != "1.0.0":
            raise RuntimeError("unexpected non-module dependency in tam04 manifest: " + name)
    return json.dumps(obj, indent=2, sort_keys=True)


def patch_plugin_metas(project):
    plugins = os.path.join(project, "Assets", "Plugins")
    dlls = sorted(n for n in os.listdir(plugins) if n.endswith(".dll") and os.path.isfile(os.path.join(plugins, n)))
    if len(dlls) != 24:
        raise RuntimeError("expected 24 plugin DLLs, found %d" % len(dlls))
    metas = {}
    for dll in dlls:
        meta_name = dll + ".meta"
        path = os.path.join(plugins, meta_name)
        if not os.path.isfile(path):
            raise RuntimeError("missing plugin meta for " + dll)
        text = read_text(path)
        guid = find_meta_guid(text)
        expected_guid = hash_guid(dll[:-4])
        if guid != expected_guid:
            raise RuntimeError("plugin GUID formula mismatch for %s: %s != %s" % (dll, guid, expected_guid))
        any_m = re.search(r"    Any:\n      enabled: (\d)\n", text)
        editor_m = re.search(r"    Editor:\n      enabled: (\d)\n", text)
        if not any_m or any_m.group(1) != "1":
            raise RuntimeError("plugin Any platform not enabled for " + dll)
        if not editor_m:
            raise RuntimeError("plugin has no Editor platform entry: " + dll)
        if editor_m.group(1) == "0":
            patched, n = re.subn(
                r"(\r?\n    Editor:\r?\n      enabled: )0(\r?\n)", r"\g<1>1\g<2>", text, count=1)
            if n != 1:
                raise RuntimeError("failed to patch Editor flag for " + dll)
            text = patched
        elif editor_m.group(1) != "1":
            raise RuntimeError("unexpected Editor flag for " + dll)
        if re.search(r"enabled: 0\b", text):
            raise RuntimeError("remaining disabled platform flag in " + meta_name)
        metas[meta_name] = text
    return metas


def patch_massage_room_scene(project):
    path = os.path.join(project, "Assets", "Scenes", "MassageRoom.unity")
    raw = open(path, "rb").read()
    if sha256_bytes(raw) != BASELINE_MASSAGE_ROOM_SHA256:
        raise RuntimeError(
            "MassageRoom.unity baseline sha256 mismatch: %s != %s"
            % (sha256_bytes(raw), BASELINE_MASSAGE_ROOM_SHA256))
    text = raw.decode("utf-8")
    if "\r" in text:
        raise RuntimeError("MassageRoom.unity has unexpected CR line endings")
    matches = list(re.finditer(r"(?m)^--- !u!(\d+) &(\d+)\n", text))
    if len(matches) != EXPECTED_BASE_DOCS:
        raise RuntimeError("expected %d scene docs, found %d" % (EXPECTED_BASE_DOCS, len(matches)))
    header = text[:matches[0].start()]
    docs = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        docs.append((int(match.group(1)), int(match.group(2)), text[match.start():end]))
    by_id = {doc_id: (class_id, block) for class_id, doc_id, block in docs}
    # Validate the five orphan MonoBehaviours before dropping them.
    for comp_id, (kind, token, go_id) in ORPHAN_COMPONENTS.items():
        if comp_id not in by_id:
            raise RuntimeError("expected orphan component doc missing: %d" % comp_id)
        class_id, block = by_id[comp_id]
        if class_id != 114:
            raise RuntimeError("orphan doc %d is not MonoBehaviour: class %d" % (comp_id, class_id))
        if ("m_Script: {fileID: 11500000, guid: %s, type: 3}" % token) not in block and (
                "m_Script: %s" % token) not in block:
            raise RuntimeError("orphan doc %d does not carry expected script token" % comp_id)
        if "m_GameObject: {fileID: %d}" % go_id not in block:
            raise RuntimeError("orphan doc %d GameObject mismatch" % comp_id)
        keys = set(re.findall(r"(?m)^  (\w+):", block))
        extra = keys - BASE_MB_KEYS
        if extra:
            raise RuntimeError("orphan doc %d has serialized fields: %r" % (comp_id, sorted(extra)))
    removed_ids = set(ORPHAN_COMPONENTS)
    patched_docs = []
    for class_id, doc_id, block in docs:
        if doc_id in removed_ids:
            continue
        if class_id == 1:
            for comp_id in removed_ids:
                line = "  - component: {fileID: %d}\n" % comp_id
                if line in block:
                    if block.count(line) != 1:
                        raise RuntimeError("duplicate component entry for %d" % comp_id)
                    block = block.replace(line, "", 1)
                    go_id = ORPHAN_COMPONENTS[comp_id][2]
                    if doc_id != go_id:
                        raise RuntimeError("component %d removed from unexpected GO %d" % (comp_id, doc_id))
        patched_docs.append((class_id, doc_id, block))
    new_text = header + "".join(block for _, _, block in patched_docs)
    if len(patched_docs) != EXPECTED_BASE_DOCS - len(removed_ids):
        raise RuntimeError("doc count after prune is %d" % len(patched_docs))
    for comp_id in removed_ids:
        if ("&%d\n" % comp_id) in new_text or ("{fileID: %d}" % comp_id) in new_text:
            raise RuntimeError("orphan component %d still referenced after patch" % comp_id)
    for token in ("dbbf95a7d8276e45c738f588a71798c2",
                  "b59dea4edaf6998877c99268e575505e",
                  "m_Script: {fileID: 0}"):
        if token in new_text:
            raise RuntimeError("scene still contains %r" % token)
    return new_text


def verify_scene_build_list(project):
    settings = read_text(os.path.join(project, "ProjectSettings", "EditorBuildSettings.asset"))
    paths = tuple(p.strip() for p in re.findall(r"path: (Assets/[^\r\n]+\.unity)", settings))
    if paths != EXPECTED_SCENES:
        raise RuntimeError("EditorBuildSettings scene list mismatch: %r" % (paths,))
    guid_lines = re.findall(r"guid: ([0-9a-f]{32})", settings)
    if len(guid_lines) != len(EXPECTED_SCENES):
        raise RuntimeError("EditorBuildSettings guid count mismatch")
    for scene, expected_guid in zip(EXPECTED_SCENES, guid_lines):
        meta_path = os.path.join(project, *scene.split("/")) + ".meta"
        if not os.path.isfile(meta_path):
            raise RuntimeError("scene meta missing: " + scene)
        actual = find_meta_guid(read_text(meta_path))
        if actual != expected_guid:
            raise RuntimeError("EditorBuildSettings guid mismatch for %s: %s != %s" % (scene, expected_guid, actual))
    for rel in EXPECTED_SCENES:
        if not os.path.isfile(os.path.join(project, *rel.split("/"))):
            raise RuntimeError("scene file missing: " + rel)
    return list(zip(EXPECTED_SCENES, guid_lines))


def build(project, out_dir):
    project = os.path.abspath(project)
    out_dir = os.path.abspath(out_dir)
    # Validate baseline version.
    version = read_text(os.path.join(project, "ProjectSettings", "ProjectVersion.txt"))
    if not version.startswith("m_EditorVersion: %s\n" % EXPECTED_UNITY_VERSION):
        raise RuntimeError("unexpected Unity version in project")
    if not os.path.isfile(os.path.join(project, "Assets", "Editor", "iOSBuild.cs")):
        raise RuntimeError("project is not prepared (Assets/Editor/iOSBuild.cs missing)")
    dropped_must_be_absent = (
        "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
        "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs.meta",
        "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
        "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs.meta",
        "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
        "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
    )
    for rel in dropped_must_be_absent:
        if os.path.exists(os.path.join(project, *rel.split("/"))):
            raise RuntimeError("prepared project still contains dropped file: " + rel)

    scene_guids = verify_scene_build_list(project)
    existing_meta_count = verify_existing_script_metas(project)
    missing_metas, existing_guids = find_missing_script_metas(project)
    if not missing_metas:
        raise RuntimeError("no missing .cs.meta files found")
    computed = [m["guid"] for m in missing_metas]
    if len(set(computed)) != len(computed):
        raise RuntimeError("duplicate computed script GUIDs")
    collisions = [m for m in missing_metas if m["guid"] in existing_guids]
    if collisions:
        raise RuntimeError("computed script GUID collides with existing meta: %r" % collisions[:3])
    time_created = project_settings_script_time_created(project)

    settings_text = patch_project_settings(project)
    version_text = patch_project_version(project)
    manifest_text = patch_manifest(project)
    plugin_metas = patch_plugin_metas(project)
    scene_text = patch_massage_room_scene(project)

    # Prepare output overlay tree.
    os.makedirs(out_dir, exist_ok=True)
    for sub in ("Assets", "Packages", "ProjectSettings"):
        target = os.path.join(out_dir, sub)
        if os.path.isdir(target):
            shutil.rmtree(target)
    files = []

    def add(rel, text, action, reason, issue_ids):
        data = text.encode("utf-8")
        write_text(os.path.join(out_dir, *rel.split("/")), text)
        files.append({
            "path": rel,
            "action": action,
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "reason": reason,
            "issue_ids": issue_ids,
        })

    add("ProjectSettings/ProjectSettings.asset", settings_text, "replace",
        "Unity 6000.0.85f1 iOS PlayerSettings repaired to match recovered game identity and iOSBuild.cs VerifyConfiguredPlayer",
        ["TAM04-01", "TAM04-02", "TAM04-03", "TAM04-04", "TAM04-05", "TAM04-06",
         "TAM04-07", "TAM04-08", "TAM04-09", "TAM04-10", "TAM04-11", "TAM04-12",
         "TAM04-13", "TAM04-14", "TAM04-15", "TAM04-25"])
    add("ProjectSettings/ProjectVersion.txt", version_text, "replace",
        "Add m_EditorVersionWithRevision for Unity 6000.0.85f1 (ee7790f1426a)",
        ["TAM04-16"])
    add("Packages/manifest.json", manifest_text, "replace",
        "Add three original built-in modules omitted from export manifest; keep plugin-DLL architecture (no colliding UPM packages)",
        ["TAM04-17", "TAM04-18", "TAM04-26"])
    for meta_name in sorted(plugin_metas):
        add("Assets/Plugins/" + meta_name, plugin_metas[meta_name], "replace",
            "Pin plugin .dll.meta with platform Any enabled: 1 and Editor enabled: 1",
            ["TAM04-22"])
    for item in sorted(missing_metas, key=lambda m: m["rel"]):
        rel_meta = item["rel"] + ".meta"
        meta_text = make_script_meta(item["guid"], time_created)
        add(rel_meta, meta_text, "add",
            "Deterministic MonoImporter meta (%s %s%s)" % (
                item["assembly"], item["namespace"], item["type"]),
            ["TAM04-19"])
    add("Assets/Scenes/MassageRoom.unity", scene_text, "replace",
        "Prune 2 unresolved-script orphan MonoBehaviours (1108/1388) and 3 scriptless MonoBehaviours (1209/1333/1412) plus their component entries",
        ["TAM04-20", "TAM04-21"])

    files.sort(key=lambda f: f["path"])
    issues = make_issues(scene_guids, existing_meta_count, len(missing_metas), len(plugin_metas), scene_text)
    root_manifest = {
        "schema": "taming-tam04-project-overlay-v1",
        "task": "tam04",
        "owner": "agent-56",
        "branch": "agent-56/tam04",
        "baseline": {
            "export_artifact": "taming-unity-export id 18249570915 (workflow run 52768422933)",
            "export_artifact_outer_zip_bytes": 271248264,
            "export_artifact_outer_zip_sha256": "20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30",
            "inner_export_zip_bytes": 268010617,
            "inner_export_zip_sha256": "b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02",
            "prepared_with": "scripts/taming/prepare_project.py @ CI repo main 8a37e22",
            "prepare_output": "extracted=7194 dropped=4 plugin_metas_patched=24 library_preserved=False",
            "unity_version": EXPECTED_UNITY_VERSION,
            "unity_revision": EXPECTED_REVISION,
            "project_settings_source_sha256": BASELINE_PROJECT_SETTINGS_SHA256,
            "massage_room_source_sha256": BASELINE_MASSAGE_ROOM_SHA256,
            "massage_room_source_bytes": 875343,
            "massage_room_source_docs": 1506,
            "massage_room_patched_sha256": sha256_bytes(scene_text.encode("utf-8")),
            "massage_room_patched_bytes": len(scene_text.encode("utf-8")),
            "massage_room_patched_docs": 1501,
            "scene_build_list": [{"path": p, "guid": g} for p, g in scene_guids],
            "existing_script_metas_formula_verified": existing_meta_count,
            "scripts_total": 397,
            "missing_cs_meta_before": len(missing_metas),
            "missing_cs_meta_after": 0,
        },
        "overlay_contract": {
            "layout": "Assets/, Packages/, ProjectSettings/ mirrored over prepared UnityProject; README.md and manifest.json at the overlay root are ignored by apply_taming_overlay.py",
            "applies_after": "scripts/taming/prepare_project.py (which drops duplicate AssemblyInfo/UnityConsentModule files and installs iOSBuild.cs)",
            "copy_to_ci_repo": "copy Assets/, Packages/, ProjectSettings/ from this overlay into the CI repo taming-overrides/ directory",
            "apply_command": "python3 scripts/taming/apply_taming_overlay.py taming-overrides UnityProject --manifest overlay-manifest.json",
            "validator_command": "python3 scripts/taming/validate_taming_project.py UnityProject --json-out project-preflight.json",
            "verify_command": "python3 taming/tam04/verify_project.py UnityProject --overlay taming/project --json-out tam04-verify.json",
        },
        "files": files,
        "file_count": len(files),
        "total_bytes": sum(f["bytes"] for f in files),
        "issues": issues,
        "prepared_only_handling": [
            {
                "issue_id": "TAM04-23",
                "paths": list(dropped_must_be_absent),
                "raw_export_present": [
                    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
                    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
                    "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
                    "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
                ],
                "raw_export_absent": [
                    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs.meta",
                    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs.meta",
                ],
                "dropped_count": 4,
                "handling": "scripts/taming/prepare_project.py DROP_FILES removed the 4 existing files (AssemblyInfo.cs in both assemblies, UnityEngine.UnityConsentModule.dll + .meta) before overlay application; the AssemblyInfo .meta paths were never in the export. apply_taming_overlay.py cannot delete files and validate_taming_project.py hard-fails if any of the 6 potential paths exist.",
            },
            {
                "issue_id": "TAM04-24",
                "paths": ["ProjectSettings/EditorBuildSettings.asset"],
                "handling": "Verified 9 scenes in exact order with GUIDs matching Assets/**.unity.meta; not overwritten by the overlay because scene GUIDs are re-randomized on each export run and the prepared file is already correct for the same export.",
            },
        ],
        "manifest_policy": {
            "kept": "34 built-in com.unity.modules.* entries (31 from export manifest + accessibility, hierarchycore, subsystems from original PerformanceTestRunInfo.json Dependencies)",
            "not_added": list(FORBIDDEN_PACKAGES),
            "reason": "Assets/Plugins ships 24 managed plugin DLLs supplying these runtime assemblies and 3339 scene m_Script references use their DLL GUIDs/fileIDs; adding matching UPM packages would duplicate assembly names and the copy-only overlay cannot delete DLLs (validate_taming_project.py also requires >=20 plugin DLLs). DOTween and Spine are asset/plugin assemblies, not UPM packages.",
        },
        "upstream_out_of_scope": [
            "6 C# files with IL recovery hard markers (tam02)",
            "1 zero-byte compiler-generated _PrivateImplementationDetails_.cs (meta added; content owned upstream)",
            "59 DummyShaderTextExporter shaders (tam05)",
        ],
    }
    manifest_out = os.path.join(out_dir, "manifest.json")
    write_text(manifest_out, json.dumps(root_manifest, indent=2, sort_keys=True) + "\n")
    print("build_patch OK: files=%d bytes=%d missing_meta=%d plugin_metas=%d existing_meta_verified=%d scene_sha256=%s" % (
        len(files), root_manifest["total_bytes"], len(missing_metas), len(plugin_metas),
        existing_meta_count, root_manifest["baseline"]["massage_room_patched_sha256"]))
    print("manifest: %s (%d bytes, sha256 %s)" % (
        manifest_out, os.path.getsize(manifest_out), sha256_file(manifest_out)))
    return root_manifest


def make_issues(scene_guids, existing_meta_count, missing_meta_count, plugin_meta_count, scene_text):
    pf = "ProjectSettings/ProjectSettings.asset"
    return [
        {"id": "TAM04-01", "file": pf, "issue": "Portrait and portrait-upside-down autorotation allowed in landscape-only game",
         "before": "allowedAutorotateToPortrait: 1; allowedAutorotateToPortraitUpsideDown: 1",
         "after": "allowedAutorotateToPortrait: 0; allowedAutorotateToPortraitUpsideDown: 0 (landscapeLeft/Right stay 1; defaultScreenOrientation: 4 AutoRotation already correct)",
         "status": "fixed"},
        {"id": "TAM04-02", "file": pf, "issue": "iOS application identifier missing and default override disabled",
         "before": "applicationIdentifier: {}; overrideDefaultApplicationIdentifier: 0",
         "after": "applicationIdentifier: iPhone: com.warumiyo.tamingmassageparlor; overrideDefaultApplicationIdentifier: 1",
         "status": "fixed"},
        {"id": "TAM04-03", "file": pf, "issue": "iOS build number missing",
         "before": "buildNumber: {}", "after": "buildNumber: iPhone: 1", "status": "fixed"},
        {"id": "TAM04-04", "file": pf, "issue": "iOS SDK version unset",
         "before": "iPhoneSdkVersion: 0", "after": "iPhoneSdkVersion: 988 (iOSSdkVersion.DeviceSDK)", "status": "fixed"},
        {"id": "TAM04-05", "file": pf, "issue": "Minimum iOS version missing",
         "before": "iOSTargetOSVersionString: (empty)", "after": "iOSTargetOSVersionString: 15.0", "status": "fixed"},
        {"id": "TAM04-06", "file": pf, "issue": "Full-screen requirement disabled",
         "before": "uIRequiresFullScreen: 0", "after": "uIRequiresFullScreen: 1", "status": "fixed"},
        {"id": "TAM04-07", "file": pf, "issue": "Status bar not hidden",
         "before": "uIStatusBarHidden: 0", "after": "uIStatusBarHidden: 1", "status": "fixed"},
        {"id": "TAM04-08", "file": pf, "issue": "Automatic signing left at NotSet (EditorPrefs-dependent)",
         "before": "appleEnableAutomaticSigning: 0 (AutomaticallySignValueNotSet)",
         "after": "appleEnableAutomaticSigning: 2 (AutomaticallySignValueFalse)", "status": "fixed"},
        {"id": "TAM04-09", "file": pf, "issue": "iOS scripting backend unset (Mono default risk)",
         "before": "scriptingBackend: {}", "after": "scriptingBackend: iPhone: 1 (ScriptingImplementation.IL2CPP)", "status": "fixed"},
        {"id": "TAM04-10", "file": pf, "issue": "iOS architecture unset",
         "before": "platformArchitecture: {}", "after": "platformArchitecture: iPhone: 1 (ARM64)", "status": "fixed"},
        {"id": "TAM04-11", "file": pf, "issue": "IL2CPP compiler configuration unset",
         "before": "il2cppCompilerConfiguration: {}", "after": "il2cppCompilerConfiguration: iPhone: 1 (Release)", "status": "fixed"},
        {"id": "TAM04-12", "file": pf, "issue": "Managed stripping level unset",
         "before": "managedStrippingLevel: {}", "after": "managedStrippingLevel: iPhone: 0 (Disabled)", "status": "fixed"},
        {"id": "TAM04-13", "file": pf, "issue": "Per-platform API compatibility level unset",
         "before": "apiCompatibilityLevelPerPlatform: {} (top-level apiCompatibilityLevel: 3)",
         "after": "apiCompatibilityLevelPerPlatform: iPhone: 3 (NET_Unity_4_8 = NET_4_6 = 3)", "status": "fixed"},
        {"id": "TAM04-14", "file": pf, "issue": "No explicit iOS graphics API list",
         "before": "m_BuildTargetGraphicsAPIs: []",
         "after": "m_BuildTargetGraphicsAPIs: - m_BuildTarget: iOSSupport; m_APIs: 10000000 (GraphicsDeviceType.Metal=16 LE int32); m_Automatic: 0",
         "status": "fixed"},
        {"id": "TAM04-15", "file": pf, "issue": "No explicit iOS texture compression format",
         "before": "m_BuildTargetDefaultTextureCompressionFormat: []",
         "after": "m_BuildTargetDefaultTextureCompressionFormat: - serializedVersion: 3; m_BuildTarget: iOS; m_Formats: 03000000 (ASTC=3 LE int32)",
         "status": "fixed"},
        {"id": "TAM04-16", "file": "ProjectSettings/ProjectVersion.txt", "issue": "ProjectVersion.txt missing editor revision line",
         "before": "m_EditorVersion: 6000.0.85f1",
         "after": "m_EditorVersion: 6000.0.85f1 + m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)",
         "status": "fixed"},
        {"id": "TAM04-17", "file": "Packages/manifest.json", "issue": "Three built-in modules present in original PerformanceTestRunInfo Dependencies missing from export manifest",
         "before": "31 com.unity.modules.* entries (accessibility, hierarchycore, subsystems absent)",
         "after": "34 com.unity.modules.* entries (added com.unity.modules.accessibility, com.unity.modules.hierarchycore, com.unity.modules.subsystems at 1.0.0)",
         "status": "fixed"},
        {"id": "TAM04-18", "file": "Packages/manifest.json", "issue": "Missing non-module UPM/TMP/DOTween/Spine/URP/2D entries",
         "before": "No non-module dependencies in export manifest; runtime assemblies shipped as DLLs in Assets/Plugins",
         "after": "Not added: duplicate assembly names with the 24 plugin DLLs (e.g. UnityEngine.UI.dll vs com.unity.ugui, Unity.TextMeshPro.dll vs TMP, Unity.InputSystem.dll vs inputsystem, URP/Core DLLs vs SRP 17.0.4); copy-only overlay cannot delete DLLs and validator requires >=20 plugin DLLs; DOTween/Spine are asset/plugin assemblies",
         "status": "documented"},
        {"id": "TAM04-19", "file": "Assets/**/*.cs.meta", "issue": "Missing .cs.meta files for recovered scripts",
         "before": "%d missing .cs.meta (65 Assembly-CSharp + 2 Assembly-CSharp-firstpass + 1 Assembly-CSharp-Editor)" % missing_meta_count,
         "after": "%d deterministic MonoImporter .cs.meta files added (GUID = .NET Guid(md5(assembly+namespace+type))); %d existing .cs.meta verified with same formula and zero GUID collisions" % (missing_meta_count, existing_meta_count),
         "status": "fixed"},
        {"id": "TAM04-20", "file": "Assets/Scenes/MassageRoom.unity", "issue": "Two unresolved script GUIDs in MassageRoom.unity",
         "before": "component 1108 (GO 71 ActionOrder) MBScript guid dbbf95a7d8276e45c738f588a71798c2 = Assembly-CSharp MassageDebugTool; component 1388 (GO 308 Debug) MBScript guid b59dea4edaf6998877c99268e575505e = Assembly-CSharp LanguageDebugSwitcher; both scripts absent from recovered sources and DLLs; zero serialized fields",
         "after": "Orphan MonoBehaviour docs 1108 and 1388 and their m_Component entries removed; GameObjects 71 and 308 and all other components preserved; no stub scripts invented",
         "status": "fixed"},
        {"id": "TAM04-21", "file": "Assets/Scenes/MassageRoom.unity", "issue": "Three scriptless MonoBehaviours with m_Script {fileID: 0}",
         "before": "components 1209 (GO 157 Text_Rage (1)), 1333 (GO 268 Text_Rage), 1412 (GO 330 Text_Rage (1)) had m_Script: {fileID: 0} and zero serialized fields",
         "after": "Scriptless MB docs and m_Component entries removed; TMPUGUI components 1028/1031/1033 and Text_Rage GameObjects preserved; scene now 1501 docs",
         "status": "fixed"},
        {"id": "TAM04-22", "file": "Assets/Plugins/*.dll.meta", "issue": "AssetRipper exports plugin DLL metas player-only by default",
         "before": "Exported plugin metas had Editor enabled: 0 (prepare_project.py patches them at extraction)",
         "after": "%d plugin .dll.meta files pinned in overlay with Any enabled: 1 and Editor enabled: 1 (GUIDs verified = Guid(md5(assemblyName)))" % plugin_meta_count,
         "status": "fixed"},
        {"id": "TAM04-23", "file": "Assets/Plugins + Assets/Scripts", "issue": "Duplicate AssemblyInfo and bundled UnityConsentModule DLL",
         "before": "Raw export (398 .cs, 69 missing .cs.meta) has Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs, Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs (no .meta files exported), and Assets/Plugins/UnityEngine.UnityConsentModule.dll (+.meta)",
         "after": "prepare_project.py DROP_FILES removed all 4 files in prepared project (397 .cs, 68 missing .cs.meta); verified absent; validate_taming_project.py hard-fails if any of the 6 potential paths exist",
         "status": "fixed-by-prepare"},
        {"id": "TAM04-24", "file": "ProjectSettings/EditorBuildSettings.asset", "issue": "Scene build list must contain the 9 game scenes in order with matching GUIDs",
         "before": "9 scenes listed in order; GUIDs re-randomized by the new export",
         "after": "Verified 9/9 paths in exact order and 9/9 GUIDs equal each .unity.meta guid; no overlay overwrite needed",
         "status": "verified"},
        {"id": "TAM04-25", "file": pf, "issue": "Identity/appearance values already matching original Windows build",
         "before": "companyName Warumiyo; productName The Taming Massage Parlor - Arin Demo; bundleVersion 1.0.0; m_ActiveColorSpace 0 (Gamma); activeInputHandler 2; targetDevice 2 (iPhoneAndiPad); defaultScreenOrientation 4; stripEngineCode 0; allowUnsafeCode 1; usePlayerLog 1; m_ShowUnitySplashScreen 1; m_ShowUnitySplashLogo 1; m_SplashScreenLogoStyle 1 (LightOnDark); splash background (0.13725491,0.12156863,0.1254902,1)",
         "after": "Unchanged; verified equal to iOSBuild.cs VerifyConfiguredPlayer expectations",
         "status": "verified"},
        {"id": "TAM04-26", "file": "Packages/manifest.json", "issue": "Package policy for TMP/InputSystem/DOTween/Spine/URP/2D modules",
         "before": "Original deployment included UPM packages; export provides 24 plugin DLLs and 3339 scene m_Script refs to 7 plugin DLL GUIDs",
         "after": "Keep plugin DLLs (Editor=1); manifest lists only 34 built-in modules; colliding UPM packages intentionally excluded and documented",
         "status": "documented"},
        {"id": "TAM04-27", "file": "Assets/**/*.cs + *.shader", "issue": "Upstream IL recovery markers, empty compiler-generated file and dummy shaders",
         "before": "6 C# files with hard markers, 1 zero-byte _PrivateImplementationDetails_.cs, 59/59 dummy shaders",
         "after": "Out of tam04 scope (tam02/tam05); meta added for zero-byte file; will remain as preflight warnings/failures until upstream slices land",
         "status": "upstream"},
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("project")
    parser.add_argument("out")
    args = parser.parse_args(argv)
    try:
        build(args.project, args.out)
    except Exception as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
