#!/usr/bin/env python3
"""tam04 helper (agent-34): deterministic .cs.meta generation + MassageRoom.unity wiring repair.

Scope (disjoint slice agreed with tam04 owner agent-56):
  1. Generate deterministic missing .cs.meta files for every exported/prepared
     script that has none.  Supports both the legacy Dummy-heavy export (run
     52746669712: 11 missing metas, 340 .cs) and the canonical real ILSpy export
     (run 52768422933: 67 missing metas, 396 .cs), plus an explicit
     --allow-any-missing opt-in for a future re-export.
  2. Repair the 5 unrecoverable orphan MonoBehaviour components in
     Assets/Scenes/MassageRoom.unity: 2 unresolved script GUIDs (&1108, &1388)
     and 3 scriptless m_Script:{fileID: 0} components (&1209, &1333, &1412).
     They carry zero serialized fields, are referenced only by their own
     GameObject's m_Component list, and are removed cleanly (document + the one
     m_Component entry) so the scene imports with no Missing (Mono Script)
     warnings and no non-builtin unresolved GUIDs.  No behavior is invented.
  3. Full cross-check: meta/GUID uniqueness, missing .cs.meta, unresolved GUID
     scan over every YAML asset, m_Script missing/unresolved scan over all
     scenes+prefabs, 9-scene EditorBuildSettings list (GUID-randomization
     safe), and the prepare_project.py / iOSBuild.cs post-conditions that touch
     these files.

Only the Python standard library is required.  Tested with Python 3.12 on
Windows and designed to run unchanged on the macOS CI runner (POSIX paths).

Usage:
  python fix_meta_scene.py --project <UnityProject>                 # audit
  python fix_meta_scene.py --project <UnityProject> --apply         # apply + re-audit
  python fix_meta_scene.py --project <UnityProject> --check         # verify post-conditions
  python fix_meta_scene.py --project <UnityProject> --apply --json-out report.json
  python fix_meta_scene.py --project <UnityProject> --emit-manifest manifest.json
  python fix_meta_scene.py --project <UnityProject> --emit-metas metas/
  python fix_meta_scene.py --selftest                              # self-contained fixture
"""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile

SCHEMA = "taming-tam04-agent34-meta-scene-v2"
MANIFEST_SCHEMA = "taming-tam04-agent34-manifest-v2"

# Deterministic GUID derivation: md5(namespace + posix relative path), 32 lowercase hex.
GUID_NAMESPACE = "taming-tam04-csmeta-v1:"
# Fallback timeCreated if the project has no exported .cs.meta to infer it from.
DEFAULT_TIME_CREATED = 1798632873

META_TEMPLATE = (
    "fileFormatVersion: 2\n"
    "guid: {guid}\n"
    "timeCreated: {time_created}\n"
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
)

# Legacy export (run 52746669712, artifact 18239028385, Dummy-heavy AssetRipper
# + Cpp2IL): 331 Assembly-CSharp + 8 firstpass + 1 Editor = 340 .cs, 11 missing metas.
# Order: editor script, firstpass, then the 9 Assembly-CSharp scripts (alphabetical).
OLD_EXPORT_MISSING_META = (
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
)

# Canonical real ILSpy 11.3 export (run 52768422933, artifact 18249570915):
# raw export has 398 .cs and 69 .cs without .meta (66 ACS + 3 firstpass,
# including zero-byte _PrivateImplementationDetails_.cs and two AssemblyInfo.cs).
# scripts/taming/prepare_project.py at CI repo main 4fcdb10 drops 2 AssemblyInfo.cs
# and the zero-byte _PrivateImplementationDetails_.cs and installs iOSBuild.cs:
# 386 Assembly-CSharp + 9 firstpass + 1 Editor = 396 .cs, 67 missing metas =
# legacy 11 + 56 newly recovered types (55 ACS + firstpass Cpp2ILHelpers).
# (CI main 8a37e22 kept the zero-byte file: 397 .cs / 68 missing metas.)
NEW_EXPORT_MISSING_META = (
    "Assets/Editor/iOSBuild.cs",
    "Assets/Plugins/Assembly-CSharp-firstpass/Cpp2ILInjected/Cpp2ILHelpers.cs",
    "Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/DOTweenCYInstruction.cs",
    "Assets/Scripts/Assembly-CSharp/ArinTolerance.cs",
    "Assets/Scripts/Assembly-CSharp/Cpp2ILInjected/Cpp2ILHelpers.cs",
    "Assets/Scripts/Assembly-CSharp/CustomerSlot.cs",
    "Assets/Scripts/Assembly-CSharp/Dialogue.cs",
    "Assets/Scripts/Assembly-CSharp/Fetish.cs",
    "Assets/Scripts/Assembly-CSharp/LanguageManager.cs",
    "Assets/Scripts/Assembly-CSharp/LoadingType.cs",
    "Assets/Scripts/Assembly-CSharp/LockerData.cs",
    "Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerHotspotKind.cs",
    "Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerResult.cs",
    "Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerReturn.cs",
    "Assets/Scripts/Assembly-CSharp/LockerMiniGame/RoomPhase.cs",
    "Assets/Scripts/Assembly-CSharp/LockerMiniGame/SkillPathSet.cs",
    "Assets/Scripts/Assembly-CSharp/LockerType.cs",
    "Assets/Scripts/Assembly-CSharp/MapPlayerData.cs",
    "Assets/Scripts/Assembly-CSharp/MassageActionInfo.cs",
    "Assets/Scripts/Assembly-CSharp/MassagePartProgress.cs",
    "Assets/Scripts/Assembly-CSharp/PartNeglect.cs",
    "Assets/Scripts/Assembly-CSharp/PlayerData.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Controllers/EndReason.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Controllers/ExpressionRotationMode.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Controllers/GuestSpawnInfo.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/ArousalLevel.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/B2Context.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/BodyArmGroup.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/CommandCategory.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/DanaPose.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/ExpressionCategory.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/GuestActionState.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/GuestFace1State.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/GuestGender.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/GuestRoute1Status.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/GuestServiceContext.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/GuestStep.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/LangCode.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/MasturbationType.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/MenuEntry.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/ObedienceCategory.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/ObedienceTier.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/OrgasmStage.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/OutfitState.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/Reaction.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/Route1Outcome.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/SexTempo.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/SubmissionLevel.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/TimeOption.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/TouchCategory.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/TouchEffect.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/TouchPermission.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/Data/TouchPoseTable.cs",
    "Assets/Scripts/Assembly-CSharp/Reception/UI/ChoiceItem.cs",
    "Assets/Scripts/Assembly-CSharp/SleepCutAction.cs",
    "Assets/Scripts/Assembly-CSharp/SleepCutActionMode.cs",
    "Assets/Scripts/Assembly-CSharp/StatusPageBuilder.cs",
    "Assets/Scripts/Assembly-CSharp/StatusPageOptions.cs",
    "Assets/Scripts/Assembly-CSharp/StatusRow.cs",
    "Assets/Scripts/Assembly-CSharp/StatusRowStyle.cs",
    "Assets/Scripts/Assembly-CSharp/WRMY/IAchievementBackend.cs",
    "Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatEntry.cs",
    "Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatStageCast.cs",
    "Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatStageSettings.cs",
    "Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatState.cs",
    "Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChoiceRowHover.cs",
    "Assets/Scripts/Assembly-CSharp/WRMY/Lobby/XwitterPost.cs",
)

PROFILES = collections.OrderedDict([
    ("export-52746669712", {
        "key": "export-52746669712",
        "label": "legacy AssetRipper/Cpp2IL export (Dummy-heavy; not final basis)",
        "run_id": 52746669712,
        "artifact_id": 18239028385,
        "acs_scripts": 331,
        "firstpass_scripts": 8,
        "assets_cs_total": 340,
        "missing_meta": OLD_EXPORT_MISSING_META,
        "existing_cs_metas": 329,
        "time_created": 1798632873,
        "assembly_csharp_dll_bytes": 4066304,
        "assembly_csharp_dll_sha256": "7b7b0ce3398ee7c78f95e3e9378a8b1a0055ac7ebcaf106ce4d77c99bd732abf",
        "assembly_csharp_typedef_rows": 1040,
        "path_id_map_file_index": 11,
        "path_id_map_file": "globalgamemanagers.assets",
        "path_id_map_asset_count": 2606,
        "massage_before_sha256": "68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0",
        "massage_before_bytes": 875343,
        "scene_patch_file": "MassageRoom.unity.patch",
        "metas_dir": "metas-old-export",
        "manifest_file": "manifest-old-export.json",
        "export_zip_sha256": "33eb2a52cd7fe92503a73131803a1295b984d2d75b5d41b2efab88c4c51d9c13",
        "export_zip_bytes": 269133563,
    }),
    ("export-52768422933", {
        "key": "export-52768422933",
        "label": "canonical real ILSpy 11.3 export (0 Dummy; canonical tam04 basis)",
        "run_id": 52768422933,
        "artifact_id": 18249570915,
        "acs_scripts": 386,
        "firstpass_scripts": 9,
        "assets_cs_total": 396,
        "missing_meta": NEW_EXPORT_MISSING_META,
        "existing_cs_metas": 329,
        "time_created": 1798640797,
        "assembly_csharp_dll_bytes": 3724800,
        "assembly_csharp_dll_sha256": "2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d",
        "assembly_csharp_typedef_rows": None,
        "path_id_map_file_index": 18,
        "path_id_map_file": "globalgamemanagers.assets",
        "path_id_map_asset_count": 2606,
        "massage_before_sha256": "e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9",
        "massage_before_bytes": 875343,
        "scene_patch_file": "MassageRoom.new.unity.patch",
        "metas_dir": "metas",
        "manifest_file": "manifest.json",
        "export_zip_sha256": "20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30",
        "export_zip_bytes": 271248264,
    }),
])
CANONICAL_PROFILE = "export-52768422933"

MASSAGE_SCENE = "Assets/Scenes/MassageRoom.unity"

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
EXPECTED_UNITY_VERSION = "6000.0.85f1"
EXPECTED_PLUGIN_DLLS = 24

# The 5 orphan MonoBehaviour documents in MassageRoom.unity. Evidence:
#  - The legacy Assembly-CSharp.dll (sha256 7b7b0ce3..., 4066304 B, 1040 TypeDef)
#    and the canonical Assembly-CSharp.dll (sha256 2b28d301..., 3724800 B) plus
#    all 72 DLLs in taming/AuxiliaryFiles/GameAssemblies contain neither
#    MassageDebugTool nor LanguageDebugSwitcher (ASCII + UTF-16 scan).
#  - taming/AuxiliaryFiles/path_id_map.json Files[11] (legacy) / Files[18]
#    (canonical) for globalgamemanagers.assets (2606 assets) list both names as
#    MonoScript objects: MassageDebugTool PathID 1152 (index 1110),
#    LanguageDebugSwitcher PathID 1843 (index 1801).
#  - taming/export.log: "Could not read MonoBehaviour structure for
#    `MassageDebugTool` ... Reason: Script ID is invalid" and the same for
#    LanguageDebugSwitcher (in both export runs).
#  - All 5 YAML blocks contain exactly the 10 base MonoBehaviour fields and 0
#    serialized fields.
#  - Each fileID is referenced exactly once in MassageRoom.unity: its GameObject's
#    m_Component line.  FileIDs, script GUIDs and signatures are identical in
#    both exports; only non-script asset GUIDs were re-randomized.
ORPHAN_COMPONENTS = [
    {
        "file_id": 1108,
        "game_object": 71,
        "game_object_name": "ActionOrder",
        "kind": "unresolved_script_guid",
        "script_guid": "dbbf95a7d8276e45c738f588a71798c2",
        "m_script_line": "  m_Script: {fileID: 11500000, guid: dbbf95a7d8276e45c738f588a71798c2, type: 3}",
        "hypothesis_type_name": "MassageDebugTool",
        "path_id_map_path_id": 1152,
    },
    {
        "file_id": 1388,
        "game_object": 308,
        "game_object_name": "Debug",
        "kind": "unresolved_script_guid",
        "script_guid": "b59dea4edaf6998877c99268e575505e",
        "m_script_line": "  m_Script: {fileID: 11500000, guid: b59dea4edaf6998877c99268e575505e, type: 3}",
        "hypothesis_type_name": "LanguageDebugSwitcher",
        "path_id_map_path_id": 1843,
    },
    {
        "file_id": 1209,
        "game_object": 157,
        "game_object_name": "Text_Rage (1)",
        "kind": "scriptless_m_script_fileID_0",
        "script_guid": None,
        "m_script_line": "  m_Script: {fileID: 0}",
        "hypothesis_type_name": None,
        "path_id_map_path_id": None,
    },
    {
        "file_id": 1333,
        "game_object": 268,
        "game_object_name": "Text_Rage",
        "kind": "scriptless_m_script_fileID_0",
        "script_guid": None,
        "m_script_line": "  m_Script: {fileID: 0}",
        "hypothesis_type_name": None,
        "path_id_map_path_id": None,
    },
    {
        "file_id": 1412,
        "game_object": 330,
        "game_object_name": "Text_Rage (1)",
        "kind": "scriptless_m_script_fileID_0",
        "script_guid": None,
        "m_script_line": "  m_Script: {fileID: 0}",
        "hypothesis_type_name": None,
        "path_id_map_path_id": None,
    },
]

BASE_MB_FIELDS = [
    "m_ObjectHideFlags",
    "m_CorrespondingSourceObject",
    "m_PrefabInstance",
    "m_PrefabAsset",
    "m_GameObject",
    "m_Enabled",
    "m_EditorHideFlags",
    "m_Script",
    "m_Name",
    "m_EditorClassIdentifier",
]

BUILTIN_GUIDS = {
    "0000000000000000e000000000000000": "unity_builtin_extra",
    "0000000000000000f000000000000000": "unity_default_resources",
}

# Same YAML extension set used by taming/bootstrap/inventory.py (tam01 baseline = 1690 files).
YAML_EXTS = (
    ".unity", ".prefab", ".asset", ".mat", ".controller", ".anim",
    ".overrideController", ".playable", ".mixer", ".mask", ".physicMaterial",
    ".physicsMaterial2D", ".renderTexture", ".lighting", ".flare", ".guiskin",
    ".fontsettings", ".preset", ".spriteatlas", ".shadervariants",
)

RE_GUID_REF = re.compile(r"guid:\s*([0-9a-fA-F]{32})")
RE_DOC = re.compile(r"^--- !u!(\d+) &(-?\d+)( stripped)?[ \t]*\n", re.M)
RE_MB_SCRIPT = re.compile(r"^  m_Script:\s*\{([^}]*)\}\s*$", re.M)
RE_COMPONENT_ENTRY = re.compile(r"^  - component:\s*\{fileID:\s*(-?\d+)\}\s*$", re.M)
RE_GUID_META = re.compile(r"^guid:\s*([0-9a-fA-F]{32})\s*$", re.M)
RE_TIME_CREATED = re.compile(r"^timeCreated:\s*(\d+)\s*$", re.M)


class PatchError(RuntimeError):
    """Raised when the project does not match the expected baseline exactly."""


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8", errors="replace")


def write_text(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp-agent34"
    with open(tmp, "wb") as f:
        f.write(text.encode("utf-8"))
    os.replace(tmp, path)


def rel_posix(path, root):
    return os.path.relpath(path, root).replace(os.sep, "/")


def derive_guid(relpath):
    return hashlib.md5((GUID_NAMESPACE + relpath).encode("utf-8")).hexdigest()


def meta_text(guid, time_created):
    return META_TEMPLATE.replace("{guid}", guid).replace("{time_created}", str(time_created))


def modal_time_created(project):
    """Most common timeCreated across existing .cs.meta files (export-specific)."""
    counts = collections.Counter()
    assets = os.path.join(project, "Assets")
    if os.path.isdir(assets):
        for root, dirs, files in os.walk(assets):
            dirs.sort()
            for name in sorted(files):
                if not name.endswith(".cs.meta"):
                    continue
                text = read_text(os.path.join(root, name))[:2048]
                m = RE_TIME_CREATED.search(text)
                if m:
                    counts[int(m.group(1))] += 1
    if not counts:
        return DEFAULT_TIME_CREATED
    # Deterministic tie-break: highest count, then smallest timestamp.
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def expected_metas(project, targets, time_created=None):
    if time_created is None:
        time_created = modal_time_created(project)
    out = []
    for rel in targets:
        guid = derive_guid(rel)
        text = meta_text(guid, time_created)
        out.append({
            "target": rel,
            "guid": guid,
            "time_created": time_created,
            "bytes": len(text.encode("utf-8")),
            "sha256": sha256_bytes(text.encode("utf-8")),
            "content": text,
        })
    return out


def detect_profile(total_cs, acs_scripts, missing_set):
    for key, prof in PROFILES.items():
        if acs_scripts == prof["acs_scripts"] and total_cs == prof["assets_cs_total"]:
            return key
    return None


def split_docs(text):
    """Split a Unity YAML file into (header, [doc dicts]) preserving exact bytes."""
    matches = list(RE_DOC.finditer(text))
    if not matches:
        return text, []
    header = text[:matches[0].start()]
    docs = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        docs.append({
            "class_id": m.group(1),
            "file_id": int(m.group(2)),
            "stripped": bool(m.group(3)),
            "start": start,
            "end": end,
            "text": text[start:end],
        })
    return header, docs


def build_guid_map(project):
    assets = os.path.join(project, "Assets")
    guid_to_asset = {}
    duplicates = collections.defaultdict(list)
    orphan_metas = []
    meta_count = 0
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(".meta"):
                continue
            meta_count += 1
            path = os.path.join(root, name)
            target = path[:-5]
            rel_target = rel_posix(target, project)
            if not os.path.exists(target):
                orphan_metas.append(rel_posix(path, project))
            head = read_text(path)[:2048]
            m = RE_GUID_META.search(head)
            if not m:
                continue
            guid = m.group(1).lower()
            if guid in guid_to_asset:
                duplicates[guid].append(rel_target)
            else:
                guid_to_asset[guid] = rel_target
                duplicates[guid].append(rel_target)
    dupes = {g: sorted(v) for g, v in sorted(duplicates.items()) if len(v) > 1}
    return {
        "meta_count": meta_count,
        "guid_to_asset": guid_to_asset,
        "duplicate_guids": dupes,
        "orphan_metas": sorted(orphan_metas),
    }


def scan_yaml_guids(project, guid_map):
    assets = os.path.join(project, "Assets")
    scanned = 0
    builtin = collections.Counter()
    non_builtin = collections.Counter()
    examples = []
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(YAML_EXTS):
                continue
            path = os.path.join(root, name)
            raw = read_text(path)
            scanned += 1
            for g in RE_GUID_REF.findall(raw):
                g = g.lower()
                if g in guid_map:
                    continue
                if g in BUILTIN_GUIDS:
                    builtin[g] += 1
                else:
                    non_builtin[g] += 1
                    if len(examples) < 100:
                        examples.append({"file": rel_posix(path, project), "guid": g})
    return {
        "yaml_files_scanned": scanned,
        "unresolved_builtin": dict(sorted(builtin.items())),
        "unresolved_builtin_total": sum(builtin.values()),
        "unresolved_non_builtin": dict(sorted(non_builtin.items())),
        "unresolved_non_builtin_total": sum(non_builtin.values()),
        "unresolved_non_builtin_examples": examples,
    }


def scan_script_refs(project, guid_map):
    """Scan every .unity/.prefab MonoBehaviour m_Script ref."""
    assets = os.path.join(project, "Assets")
    missing = []
    unresolved = []
    scenes_scanned = 0
    prefabs_scanned = 0
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if not (name.endswith(".unity") or name.endswith(".prefab")):
                continue
            path = os.path.join(root, name)
            rel = rel_posix(path, project)
            if name.endswith(".unity"):
                scenes_scanned += 1
            else:
                prefabs_scanned += 1
            raw = read_text(path)
            _header, docs = split_docs(raw)
            by_id = {d["file_id"]: d for d in docs}

            def go_name(go_fid):
                go = by_id.get(go_fid)
                if not go:
                    return None
                m = re.search(r"m_Name:\s*(.*)", go["text"])
                return m.group(1).strip() if m else None

            for d in docs:
                if d["class_id"] != "114":
                    continue
                sm = RE_MB_SCRIPT.search(d["text"])
                ref_text = sm.group(1) if sm else ""
                fm = re.search(r"fileID:\s*(-?\d+)", ref_text)
                gm = re.search(r"guid:\s*([0-9a-fA-F]{32})", ref_text)
                file_id = fm.group(1) if fm else None
                guid = gm.group(1).lower() if gm else None
                gom = re.search(r"m_GameObject:\s*\{fileID:\s*(-?\d+)\}", d["text"])
                go_fid = int(gom.group(1)) if gom else None
                row = {
                    "file": rel,
                    "m_script_file_id": file_id,
                    "guid": guid,
                    "mono_behaviour_file_id": d["file_id"],
                    "game_object_file_id": go_fid,
                    "game_object_name": go_name(go_fid),
                }
                if guid is None or file_id == "0":
                    missing.append(row)
                elif guid not in guid_map and guid not in BUILTIN_GUIDS:
                    unresolved.append(row)
    missing.sort(key=lambda r: (r["file"], int(r["mono_behaviour_file_id"])))
    unresolved.sort(key=lambda r: (r["file"], int(r["mono_behaviour_file_id"])))
    return {
        "scenes_scanned": scenes_scanned,
        "prefabs_scanned": prefabs_scanned,
        "missing_script_refs": missing,
        "missing_script_refs_total": len(missing),
        "unresolved_script_refs": unresolved,
        "unresolved_script_refs_total": len(unresolved),
    }


def parse_build_settings(project):
    path = os.path.join(project, "ProjectSettings", "EditorBuildSettings.asset")
    raw = read_text(path)
    scenes = []
    tail = raw.split("m_Scenes:")[-1]
    for block in re.split(r"\n\s*-\s+", tail)[1:]:
        pm = re.search(r"path:\s*(Assets/[^\n]+\.unity)", block)
        gm = re.search(r"guid:\s*([0-9a-fA-F]{32})", block)
        em = re.search(r"enabled:\s*(\d)", block)
        if pm:
            scenes.append({
                "path": pm.group(1).strip(),
                "guid": gm.group(1).lower() if gm else None,
                "enabled": int(em.group(1)) if em else None,
            })
    return scenes


def check_orphan_doc(doc, oc):
    """Return (ok, reasons, serialized_field_count) for a candidate orphan doc."""
    reasons = []
    if doc["class_id"] != "114":
        reasons.append("class_id %s != 114" % doc["class_id"])
    lines = doc["text"].splitlines()
    if len(lines) < 2 or lines[0] != "--- !u!114 &%d" % oc["file_id"]:
        reasons.append("unexpected header %r" % (lines[0] if lines else ""))
    if len(lines) < 2 or lines[1] != "MonoBehaviour:":
        reasons.append("missing MonoBehaviour: line")
    fields = []
    for line in lines[2:]:
        if line.startswith("  "):
            fields.append(line[2:].split(":", 1)[0])
    if fields != BASE_MB_FIELDS:
        reasons.append("fields differ from base MonoBehaviour fields: %r" % (fields,))
    serialized_fields = max(0, len(fields) - len(BASE_MB_FIELDS))
    if oc["m_script_line"] not in lines:
        reasons.append("m_Script line mismatch")
    if "  m_GameObject: {fileID: %d}" % oc["game_object"] not in lines:
        reasons.append("m_GameObject mismatch")
    if "  m_Name:" not in lines:
        reasons.append("m_Name not empty")
    if "  m_EditorClassIdentifier:" not in lines:
        reasons.append("m_EditorClassIdentifier not empty")
    return (not reasons), reasons, serialized_fields


def analyze_massage_scene(project, guid_map):
    path = os.path.join(project, MASSAGE_SCENE)
    if not os.path.isfile(path):
        return {"exists": False}
    raw_bytes = open(path, "rb").read()
    text = raw_bytes.decode("utf-8", errors="replace")
    header, docs = split_docs(text)
    by_id = {d["file_id"]: d for d in docs}
    go_docs = [d for d in docs if d["class_id"] == "1"]
    mb_docs = [d for d in docs if d["class_id"] == "114"]

    # Dangling reference checks.
    dangling_component_refs = []
    component_ref_total = 0
    for d in go_docs:
        for m in RE_COMPONENT_ENTRY.finditer(d["text"]):
            component_ref_total += 1
            cid = int(m.group(1))
            if cid not in by_id:
                dangling_component_refs.append({"go_file_id": d["file_id"], "component_file_id": cid})
    dangling_gameobject_refs = []
    for d in docs:
        if d["class_id"] == "114":
            gm = re.search(r"m_GameObject:\s*\{fileID:\s*(-?\d+)\}", d["text"])
            if gm and int(gm.group(1)) not in by_id:
                dangling_gameobject_refs.append({"mb_file_id": d["file_id"], "go_file_id": int(gm.group(1))})

    orphans = []
    for oc in ORPHAN_COMPONENTS:
        fid = oc["file_id"]
        doc = by_id.get(fid)
        go_doc = by_id.get(oc["game_object"])
        go_has_entry = bool(go_doc and ("  - component: {fileID: %d}\n" % fid) in go_doc["text"])
        go_name = None
        if go_doc:
            nm = re.search(r"m_Name:\s*(.*)", go_doc["text"])
            go_name = nm.group(1).strip() if nm else None
        occurrences = {
            "doc_header": len(re.findall(r"^--- !u!\d+ &%d\b" % fid, text, re.M)),
            "component_entries": len(re.findall(r"\{fileID:\s*%d\}" % fid, text)),
            "fileID_tokens": len(re.findall(r"fileID:\s*%d\b" % fid, text)),
        }
        present = doc is not None or go_has_entry
        row = {
            "file_id": fid,
            "game_object": oc["game_object"],
            "game_object_name_expected": oc["game_object_name"],
            "game_object_name_actual": go_name,
            "kind": oc["kind"],
            "script_guid": oc["script_guid"],
            "hypothesis_type_name": oc["hypothesis_type_name"],
            "path_id_map_path_id": oc["path_id_map_path_id"],
            "present": present,
            "doc_present": doc is not None,
            "go_component_entry_present": go_has_entry,
            "occurrences_before_or_in_file": occurrences,
        }
        if doc is not None:
            ok, reasons, serialized = check_orphan_doc(doc, oc)
            row["doc_signature_ok"] = ok
            row["doc_signature_reasons"] = reasons
            row["serialized_field_count"] = serialized
            row["doc_sha256"] = sha256_bytes(doc["text"].encode("utf-8"))
            row["doc_lines"] = len(doc["text"].splitlines())
            if go_name != oc["game_object_name"]:
                row["doc_signature_ok"] = False
                row["doc_signature_reasons"].append("GO name %r != %r" % (go_name, oc["game_object_name"]))
            if occurrences["fileID_tokens"] != 1 or occurrences["component_entries"] != 1 or occurrences["doc_header"] != 1:
                row["doc_signature_ok"] = False
                row["doc_signature_reasons"].append("unexpected references to fileID in scene: %r" % occurrences)
            state = "present" if (go_has_entry and row["doc_signature_ok"]) else "drift"
        else:
            state = "removed" if not go_has_entry else "partial_dangling_component_entry"
        if doc is None and go_has_entry:
            state = "partial_dangling_component_entry"
        if doc is not None and not go_has_entry:
            state = "drift"
        row["state"] = state
        orphans.append(row)

    return {
        "exists": True,
        "path": MASSAGE_SCENE,
        "bytes": len(raw_bytes),
        "sha256": sha256_bytes(raw_bytes),
        "docs": len(docs),
        "game_objects": len(go_docs),
        "mono_behaviours": len(mb_docs),
        "component_refs_total": component_ref_total,
        "dangling_component_refs": dangling_component_refs,
        "dangling_gameobject_refs": dangling_gameobject_refs,
        "orphan_components": orphans,
        "orphans_present": sorted(o["file_id"] for o in orphans if o["present"]),
        "orphans_removed": sorted(o["file_id"] for o in orphans if o["state"] == "removed"),
        "orphans_drifted": sorted(o["file_id"] for o in orphans if o["state"] == "drift" or o["state"] == "partial_dangling_component_entry"),
    }


def count_acs_scripts(project):
    acs_dir = os.path.join(project, "Assets", "Scripts", "Assembly-CSharp")
    if not os.path.isdir(acs_dir):
        return 0
    return sum(1 for _dp, _dn, fn in os.walk(acs_dir) for f in fn if f.endswith(".cs"))


def analyze_ci_contract(project, guid_map, build_scenes, profile):
    assets = os.path.join(project, "Assets")
    editor_script = os.path.join(assets, "Editor", "iOSBuild.cs")
    acs_scripts = count_acs_scripts(project)
    plugins_dir = os.path.join(assets, "Plugins")
    plugin_dlls = 0
    plugin_metas_editor_enabled = 0
    plugin_metas_editor_disabled = 0
    if os.path.isdir(plugins_dir):
        for name in sorted(os.listdir(plugins_dir)):
            if name.endswith(".dll"):
                plugin_dlls += 1
            elif name.endswith(".dll.meta"):
                t = read_text(os.path.join(plugins_dir, name))
                if re.search(r"\n    Editor:\n      enabled: 1\n", t):
                    plugin_metas_editor_enabled += 1
                if re.search(r"\n    Editor:\n      enabled: 0\n", t):
                    plugin_metas_editor_disabled += 1
    version_path = os.path.join(project, "ProjectSettings", "ProjectVersion.txt")
    version = None
    if os.path.isfile(version_path):
        m = re.search(r"m_EditorVersion:\s*(\S+)", read_text(version_path))
        version = m.group(1) if m else None
    scene_guid_ok = []
    for s in build_scenes:
        guid = (guid_map.get(s["guid"]) if s["guid"] else None)
        scene_guid_ok.append({
            "path": s["path"],
            "guid": s["guid"],
            "enabled": s["enabled"],
            "file_exists": os.path.isfile(os.path.join(project, *s["path"].split("/"))),
            "meta_exists": os.path.isfile(os.path.join(project, *s["path"].split("/")) + ".meta"),
            "guid_resolves_to_scene": guid == s["path"],
        })
    # DROP_FILES in prepare_project.py plus DROPPED_FILES in
    # validate_taming_project.py (CI repo main 4fcdb10), each with its .meta.
    drop_paths = [
        "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
        "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
        "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
        "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs.meta",
        "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
        "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs.meta",
        "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs",
        "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta",
    ]
    drop_state = {rel: os.path.exists(os.path.join(project, *rel.split("/"))) for rel in drop_paths}
    expected_acs = profile["acs_scripts"] if profile else None
    return {
        "unity_version": version,
        "unity_version_matches": version == EXPECTED_UNITY_VERSION,
        "editor_script_present": os.path.isfile(editor_script),
        "editor_script_sha256": sha256_file(editor_script) if os.path.isfile(editor_script) else None,
        "editor_script_meta_present": os.path.isfile(editor_script + ".meta"),
        "assembly_csharp_scripts": acs_scripts,
        "expected_assembly_csharp_scripts": expected_acs,
        "assembly_csharp_scripts_match_profile": (acs_scripts == expected_acs) if expected_acs is not None else None,
        "plugin_dlls": plugin_dlls,
        "plugin_dlls_matches_24": plugin_dlls == EXPECTED_PLUGIN_DLLS,
        "plugin_metas_editor_enabled": plugin_metas_editor_enabled,
        "plugin_metas_editor_disabled": plugin_metas_editor_disabled,
        "dropped_files_present": drop_state,
        "dropped_files_all_absent": not any(drop_state.values()),
        "build_scene_count": len(build_scenes),
        "build_scene_paths_match": tuple(s["path"] for s in build_scenes) == EXPECTED_SCENES,
        "build_scenes_all_enabled": all(s["enabled"] == 1 for s in build_scenes) and len(build_scenes) == len(EXPECTED_SCENES),
        "build_scenes": scene_guid_ok,
    }


def audit(project, allow_any_missing=False):
    if not os.path.isdir(project):
        raise PatchError("project directory not found: %s" % project)
    assets = os.path.join(project, "Assets")
    if not os.path.isdir(assets):
        raise PatchError("Assets/ directory not found under: %s" % project)
    gm = build_guid_map(project)
    guid_map = gm["guid_to_asset"]

    cs_files = []
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if name.endswith(".cs"):
                cs_files.append(os.path.join(root, name))
    cs_files.sort()
    missing_cs_meta = []
    missing_non_cs_meta = []
    for path in cs_files:
        if not os.path.isfile(path + ".meta"):
            missing_cs_meta.append(rel_posix(path, project))
    # Any non-.cs file without .meta (directories are not counted by tam01 baseline).
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if name.endswith(".meta"):
                continue
            path = os.path.join(root, name)
            if not os.path.isfile(path + ".meta") and not name.endswith(".cs"):
                missing_non_cs_meta.append(rel_posix(path, project))
    missing_cs_meta.sort()
    missing_non_cs_meta.sort()

    acs_scripts = count_acs_scripts(project)
    profile_key = detect_profile(len(cs_files), acs_scripts, set(missing_cs_meta))
    profile = PROFILES[profile_key] if profile_key else None
    time_created = modal_time_created(project)
    if profile is not None:
        expected_targets = list(profile["missing_meta"])
    else:
        # Explicit --allow-any-missing mode: generate/check only what is missing.
        expected_targets = sorted(missing_cs_meta)
    unexpected_missing = sorted(set(missing_cs_meta) - set(expected_targets))

    em = {m["target"]: m for m in expected_metas(project, expected_targets, time_created)}
    expected_meta_state = []
    for rel in expected_targets:
        target = os.path.join(project, *rel.split("/"))
        meta = target + ".meta"
        exp = em[rel]
        state = {
            "target": rel,
            "target_exists": os.path.isfile(target),
            "meta_exists": os.path.isfile(meta),
            "expected_guid": exp["guid"],
            "expected_sha256": exp["sha256"],
            "actual_sha256": None,
            "matches_expected": False,
        }
        if os.path.isfile(meta):
            actual = sha256_file(meta)
            state["actual_sha256"] = actual
            state["matches_expected"] = actual == exp["sha256"]
        expected_meta_state.append(state)

    yaml_scan = scan_yaml_guids(project, guid_map)
    script_refs = scan_script_refs(project, guid_map)
    massage = analyze_massage_scene(project, guid_map)
    build_scenes = parse_build_settings(project)
    ci = analyze_ci_contract(project, guid_map, build_scenes, profile)

    all_guids = set(guid_map.keys())
    derived_collisions = []
    for m in expected_metas(project, expected_targets, time_created):
        owner = guid_map.get(m["guid"])
        if owner is not None and owner != m["target"]:
            derived_collisions.append({"guid": m["guid"], "target": m["target"], "existing_owner": owner})

    failures = []
    if profile is None:
        if missing_cs_meta and not allow_any_missing:
            failures.append(
                "unrecognized export profile (acs=%d, total_cs=%d, missing_cs_meta=%d); "
                "pass --allow-any-missing to generate deterministic path-derived metas"
                % (acs_scripts, len(cs_files), len(missing_cs_meta)))
        elif not missing_cs_meta and not allow_any_missing:
            failures.append(
                "unrecognized export profile (acs=%d, total_cs=%d); pass --allow-any-missing to accept"
                % (acs_scripts, len(cs_files)))
    if gm["duplicate_guids"]:
        failures.append("duplicate GUIDs: %d" % len(gm["duplicate_guids"]))
    if gm["orphan_metas"]:
        failures.append("orphan metas: %d" % len(gm["orphan_metas"]))
    if missing_non_cs_meta:
        failures.append("non-.cs assets without .meta: %d" % len(missing_non_cs_meta))
    if missing_cs_meta:
        failures.append("missing .cs.meta: %d" % len(missing_cs_meta))
    if unexpected_missing:
        failures.append("unexpected .cs files missing .meta: %r" % unexpected_missing)
    missing_expected = [st["target"] for st in expected_meta_state if not st["meta_exists"]]
    mismatched_expected = [st["target"] for st in expected_meta_state
                           if st["meta_exists"] and not st["matches_expected"]]
    if missing_expected:
        failures.append("expected metas missing: %d (expected %d for profile %s)" % (
            len(missing_expected), len(expected_targets), profile_key or "unknown"))
    if mismatched_expected:
        failures.append("expected metas content mismatch: %r" % mismatched_expected[:10])
    for st in expected_meta_state:
        if st["meta_exists"] and not st["target_exists"]:
            failures.append("expected meta exists without target asset: %s" % st["target"])
    if derived_collisions:
        failures.append("derived GUID collisions: %d" % len(derived_collisions))
    if yaml_scan["unresolved_non_builtin_total"]:
        failures.append("unresolved non-builtin YAML GUIDs: %d" % yaml_scan["unresolved_non_builtin_total"])
    if script_refs["missing_script_refs_total"]:
        failures.append("missing m_Script refs: %d" % script_refs["missing_script_refs_total"])
    if script_refs["unresolved_script_refs_total"]:
        failures.append("unresolved m_Script refs: %d" % script_refs["unresolved_script_refs_total"])
    if not massage.get("exists"):
        failures.append("MassageRoom.unity missing")
    else:
        if massage["orphans_drifted"]:
            failures.append("orphan components in unexpected state: %r" % massage["orphans_drifted"])
        if massage["orphans_present"]:
            failures.append("orphan components still present: %r" % massage["orphans_present"])
        if massage["dangling_component_refs"]:
            failures.append("dangling component refs in MassageRoom: %d" % len(massage["dangling_component_refs"]))
        if massage["dangling_gameobject_refs"]:
            failures.append("dangling m_GameObject refs in MassageRoom: %d" % len(massage["dangling_gameobject_refs"]))
    if not ci["unity_version_matches"]:
        failures.append("Unity version %r != %s" % (ci["unity_version"], EXPECTED_UNITY_VERSION))
    if not ci["editor_script_present"]:
        failures.append("Assets/Editor/iOSBuild.cs missing (run prepare_project.py first)")
    if profile is not None and not ci["assembly_csharp_scripts_match_profile"]:
        failures.append("Assembly-CSharp script count %d != %d for profile %s" % (
            acs_scripts, profile["acs_scripts"], profile_key))
    if profile is None and acs_scripts < 300:
        failures.append("Assembly-CSharp script count %d < 300" % acs_scripts)
    if not ci["plugin_dlls_matches_24"]:
        failures.append("Assets/Plugins DLL count %d != %d" % (ci["plugin_dlls"], EXPECTED_PLUGIN_DLLS))
    if ci["plugin_metas_editor_disabled"]:
        failures.append("plugin metas with Editor disabled: %d" % ci["plugin_metas_editor_disabled"])
    if not ci["dropped_files_all_absent"]:
        failures.append("dropped files still present: %r" % [k for k, v in ci["dropped_files_present"].items() if v])
    if not ci["build_scene_paths_match"]:
        failures.append("EditorBuildSettings scene list/order mismatch")
    if not ci["build_scenes_all_enabled"]:
        failures.append("EditorBuildSettings not all 9 scenes enabled/valid")
    for s in ci["build_scenes"]:
        if not (s["file_exists"] and s["meta_exists"] and s["guid_resolves_to_scene"]):
            failures.append("scene file/meta/guid problem: %s" % s["path"])
    if missing_cs_meta and not unexpected_missing and profile is not None:
        outside = sorted(set(missing_cs_meta) - set(profile["missing_meta"]))
        if outside:
            failures.append("unexpected missing .cs.meta: %r" % outside)

    return {
        "schema": SCHEMA,
        "project": project.replace("\\", "/"),
        "profile": {
            "key": profile_key,
            "run_id": profile["run_id"] if profile else None,
            "artifact_id": profile["artifact_id"] if profile else None,
            "label": profile["label"] if profile else None,
            "expected_missing_cs_meta_total": len(profile["missing_meta"]) if profile else None,
            "expected_acs_scripts": profile["acs_scripts"] if profile else None,
            "expected_assets_cs_total": profile["assets_cs_total"] if profile else None,
        } if profile else None,
        "recognized_profile": profile_key is not None,
        "allow_any_missing": bool(allow_any_missing),
        "time_created": time_created,
        "assets_cs_total": len(cs_files),
        "assets_meta_total": gm["meta_count"],
        "unique_guids": len(guid_map),
        "duplicate_guids": gm["duplicate_guids"],
        "orphan_metas": gm["orphan_metas"],
        "missing_cs_meta": missing_cs_meta,
        "missing_cs_meta_total": len(missing_cs_meta),
        "missing_non_cs_meta": missing_non_cs_meta,
        "unexpected_missing_cs_meta": unexpected_missing,
        "expected_meta_patch_count": len(expected_targets),
        "expected_meta_patch": expected_meta_state,
        "derived_guid_collisions": derived_collisions,
        "guid_scan": yaml_scan,
        "script_refs": script_refs,
        "massage_room": massage,
        "ci_contract": ci,
        "failures": failures,
        "ok": not failures,
    }


def _validate_orphan_for_removal(by_id, oc, raw_text):
    fid = oc["file_id"]
    doc = by_id.get(fid)
    go = by_id.get(oc["game_object"])
    if doc is None:
        # Already removed: must have no trace.
        if ("  - component: {fileID: %d}\n" % fid) in raw_text or re.search(r"^--- !u!\d+ &%d\b" % fid, raw_text, re.M) \
                or re.search(r"\{fileID:\s*%d\}" % fid, raw_text):
            raise PatchError("component &%d doc absent but references remain" % fid)
        return False
    ok, reasons, _serialized = check_orphan_doc(doc, oc)
    if not ok:
        raise PatchError("component &%d block does not match expected orphan signature: %s" % (fid, "; ".join(reasons)))
    if go is None or go["class_id"] != "1":
        raise PatchError("GameObject &%d for orphan &%d not found" % (oc["game_object"], fid))
    nm = re.search(r"m_Name:\s*(.*)", go["text"])
    go_name = nm.group(1).strip() if nm else None
    if go_name != oc["game_object_name"]:
        raise PatchError("GameObject &%d name %r != expected %r" % (oc["game_object"], go_name, oc["game_object_name"]))
    entry = "  - component: {fileID: %d}\n" % fid
    if go["text"].count(entry) != 1:
        raise PatchError("GameObject &%d m_Component entry for &%d count != 1" % (oc["game_object"], fid))
    if len(re.findall(r"\{fileID:\s*%d\}" % fid, raw_text)) != 1:
        raise PatchError("component &%d referenced outside its GameObject m_Component list" % fid)
    return True


def patch_massage_scene(project):
    path = os.path.join(project, *MASSAGE_SCENE.split("/"))
    if not os.path.isfile(path):
        raise PatchError("scene not found: %s" % path)
    raw_bytes = open(path, "rb").read()
    text = raw_bytes.decode("utf-8")
    header, docs = split_docs(text)
    by_id = {d["file_id"]: d for d in docs}
    to_remove = []
    for oc in ORPHAN_COMPONENTS:
        if _validate_orphan_for_removal(by_id, oc, text):
            to_remove.append(oc)
    if not to_remove:
        return {
            "changed": False,
            "removed_components": [],
            "before_sha256": sha256_bytes(raw_bytes),
            "after_sha256": sha256_bytes(raw_bytes),
            "before_bytes": len(raw_bytes),
            "after_bytes": len(raw_bytes),
            "before_docs": len(docs),
            "after_docs": len(docs),
        }
    remove_ids = {oc["file_id"] for oc in to_remove}
    out = [header]
    changed_go = set()
    for d in docs:
        if d["file_id"] in remove_ids:
            continue
        body = d["text"]
        if d["class_id"] == "1":
            for oc in to_remove:
                if oc["game_object"] == d["file_id"]:
                    entry = "  - component: {fileID: %d}\n" % oc["file_id"]
                    if body.count(entry) != 1:
                        raise PatchError("internal: GO &%d entry count changed" % d["file_id"])
                    body = body.replace(entry, "")
                    changed_go.add(d["file_id"])
        out.append(body)
    new_text = "".join(out)
    for oc in to_remove:
        fid = oc["file_id"]
        if re.search(r"^--- !u!\d+ &%d\b" % fid, new_text, re.M):
            raise PatchError("post-condition: doc &%d still present" % fid)
        if re.search(r"\{fileID:\s*%d\}" % fid, new_text) or re.search(r"fileID:\s*%d\b" % fid, new_text):
            raise PatchError("post-condition: reference to &%d still present" % fid)
    if len(changed_go) != len({oc["game_object"] for oc in to_remove}):
        raise PatchError("internal: not all owning GameObjects were updated")
    new_bytes = new_text.encode("utf-8")
    tmp = path + ".tmp-agent34"
    with open(tmp, "wb") as f:
        f.write(new_bytes)
    os.replace(tmp, path)
    return {
        "changed": True,
        "removed_components": [
            {
                "file_id": oc["file_id"],
                "game_object": oc["game_object"],
                "game_object_name": oc["game_object_name"],
                "kind": oc["kind"],
                "script_guid": oc["script_guid"],
                "doc_sha256": sha256_bytes(by_id[oc["file_id"]]["text"].encode("utf-8")),
                "m_Component_entry_removed": "  - component: {fileID: %d}" % oc["file_id"],
            }
            for oc in to_remove
        ],
        "before_sha256": sha256_bytes(raw_bytes),
        "after_sha256": sha256_bytes(new_bytes),
        "before_bytes": len(raw_bytes),
        "after_bytes": len(new_bytes),
        "before_docs": len(docs),
        "after_docs": len(docs) - len(to_remove),
    }


def apply_patch(project, allow_any_missing=False):
    before = audit(project, allow_any_missing=allow_any_missing)
    profile_key = before["profile"]["key"] if before["profile"] else None
    profile = PROFILES[profile_key] if profile_key else None
    missing = before["missing_cs_meta"]
    missing_set = set(missing)
    if profile is not None:
        unexpected = sorted(missing_set - set(profile["missing_meta"]))
        if unexpected:
            raise PatchError("unexpected .cs files missing .meta (refusing to guess GUIDs): %r" % unexpected)
        targets = list(profile["missing_meta"])
    else:
        if missing and not allow_any_missing:
            raise PatchError(
                "unknown export profile (acs=%d, cs=%d, missing=%d); refusing to guess GUIDs without --allow-any-missing"
                % (before["ci_contract"]["assembly_csharp_scripts"], before["assets_cs_total"], len(missing)))
        targets = sorted(missing_set)

    time_created = before["time_created"]
    em = {m["target"]: m for m in expected_metas(project, targets, time_created)}
    # Ensure targets exist and any existing meta matches deterministic content.
    for rel in targets:
        target = os.path.join(project, *rel.split("/"))
        meta = target + ".meta"
        if not os.path.isfile(target):
            raise PatchError("expected target asset missing: %s" % rel)
        if os.path.isfile(meta):
            actual = read_text(meta)
            if actual != em[rel]["content"]:
                raise PatchError("existing meta differs from deterministic content: %s" % rel)
    # Refuse if derived GUIDs collide with any existing GUID owned by another asset.
    guid_map = build_guid_map(project)["guid_to_asset"]
    for rel in targets:
        guid = em[rel]["guid"]
        owner = guid_map.get(guid)
        if owner is not None and owner != rel:
            raise PatchError("derived GUID %s for %s already owned by %s" % (guid, rel, owner))
    written = []
    for rel in targets:
        target = os.path.join(project, *rel.split("/"))
        meta = target + ".meta"
        if not os.path.isfile(meta):
            write_text(meta, em[rel]["content"])
            written.append({"target": rel, "guid": em[rel]["guid"], "sha256": em[rel]["sha256"]})
    scene_result = patch_massage_scene(project)
    after = audit(project, allow_any_missing=(allow_any_missing or profile_key is None))
    return {
        "schema": SCHEMA,
        "mode": "apply",
        "profile": before["profile"],
        "time_created": time_created,
        "metas_written": written,
        "metas_written_count": len(written),
        "scene_patch": scene_result,
        "before_summary": {
            "missing_cs_meta_total": before["missing_cs_meta_total"],
            "unresolved_non_builtin_total": before["guid_scan"]["unresolved_non_builtin_total"],
            "missing_script_refs_total": before["script_refs"]["missing_script_refs_total"],
            "unresolved_script_refs_total": before["script_refs"]["unresolved_script_refs_total"],
            "massage_room_docs": before["massage_room"].get("docs"),
            "massage_room_mono_behaviours": before["massage_room"].get("mono_behaviours"),
            "massage_room_sha256": before["massage_room"].get("sha256"),
            "massage_room_orphans_present": before["massage_room"].get("orphans_present"),
            "failures": before["failures"],
        },
        "after_summary": {
            "missing_cs_meta_total": after["missing_cs_meta_total"],
            "assets_cs_total": after["assets_cs_total"],
            "assets_meta_total": after["assets_meta_total"],
            "unique_guids": after["unique_guids"],
            "duplicate_guids": len(after["duplicate_guids"]),
            "orphan_metas": len(after["orphan_metas"]),
            "unresolved_non_builtin_total": after["guid_scan"]["unresolved_non_builtin_total"],
            "unresolved_builtin_total": after["guid_scan"]["unresolved_builtin_total"],
            "yaml_files_scanned": after["guid_scan"]["yaml_files_scanned"],
            "missing_script_refs_total": after["script_refs"]["missing_script_refs_total"],
            "unresolved_script_refs_total": after["script_refs"]["unresolved_script_refs_total"],
            "massage_room_docs": after["massage_room"].get("docs"),
            "massage_room_mono_behaviours": after["massage_room"].get("mono_behaviours"),
            "massage_room_sha256": after["massage_room"].get("sha256"),
            "massage_room_orphans_removed": after["massage_room"].get("orphans_removed"),
            "massage_room_orphans_present": after["massage_room"].get("orphans_present"),
            "massage_room_dangling_component_refs": len(after["massage_room"].get("dangling_component_refs", [])),
            "massage_room_dangling_gameobject_refs": len(after["massage_room"].get("dangling_gameobject_refs", [])),
            "build_scene_count": after["ci_contract"]["build_scene_count"],
            "build_scenes_all_enabled": after["ci_contract"]["build_scenes_all_enabled"],
            "ok": after["ok"],
            "failures": after["failures"],
        },
        "audit_after": after,
    }


def simulate_scene_patch(project, profile):
    """Run the scene patch on a temp copy to record exact after hash without touching project."""
    scene_path = os.path.join(project, *MASSAGE_SCENE.split("/"))
    tmpd = tempfile.mkdtemp(prefix="tam04-manifest-")
    try:
        fake = os.path.join(tmpd, "UnityProject")
        os.makedirs(os.path.join(fake, "Assets", "Scenes"))
        os.makedirs(os.path.join(fake, "ProjectSettings"))
        shutil.copyfile(os.path.join(project, "ProjectSettings", "EditorBuildSettings.asset"),
                        os.path.join(fake, "ProjectSettings", "EditorBuildSettings.asset"))
        shutil.copyfile(scene_path, os.path.join(fake, *MASSAGE_SCENE.split("/")))
        res = patch_massage_scene(fake)
        return res
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


def emit_manifest(project, path):
    """Write a deterministic manifest for the detected export profile."""
    a = audit(project)
    if not a["recognized_profile"]:
        raise PatchError("emit-manifest requires a recognized export profile (acs=%d, cs=%d)" % (
            a["ci_contract"]["assembly_csharp_scripts"], a["assets_cs_total"]))
    profile_key = a["profile"]["key"]
    profile = PROFILES[profile_key]
    time_created = a["time_created"]
    targets = list(profile["missing_meta"])
    metas = expected_metas(project, targets, time_created)
    m = analyze_massage_scene(project, build_guid_map(project)["guid_to_asset"])
    res = simulate_scene_patch(project, profile)
    scene_before_sha = a["massage_room"].get("sha256")
    scene_after_sha = res["after_sha256"]
    after_docs = res.get("after_docs")
    after_bytes = res.get("after_bytes")
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "profile": {
            "key": profile_key,
            "run_id": profile["run_id"],
            "artifact_id": profile["artifact_id"],
            "label": profile["label"],
            "is_canonical": profile_key == CANONICAL_PROFILE,
            "acs_scripts": profile["acs_scripts"],
            "firstpass_scripts": profile["firstpass_scripts"],
            "assets_cs_total": profile["assets_cs_total"],
            "missing_cs_meta_total": len(targets),
            "existing_cs_metas": profile["existing_cs_metas"],
            "time_created": time_created,
            "export_zip_sha256": profile["export_zip_sha256"],
            "export_zip_bytes": profile["export_zip_bytes"],
            "assembly_csharp_dll_bytes": profile["assembly_csharp_dll_bytes"],
            "assembly_csharp_dll_sha256": profile["assembly_csharp_dll_sha256"],
            "path_id_map_file_index": profile["path_id_map_file_index"],
            "path_id_map_file": profile["path_id_map_file"],
            "path_id_map_asset_count": profile["path_id_map_asset_count"],
        },
        "baseline": {
            "note": "Values captured against the prepared UnityProject produced by scripts/taming/prepare_project.py (CI repo main 4fcdb10, taming-ios/decompile pipeline) from export artifact %d (run %d). For run 52768422933 the raw export has 398 .cs / 69 missing .cs.meta; prepare_project.py@4fcdb10 drops 2 AssemblyInfo.cs and zero-byte _PrivateImplementationDetails_.cs plus installs iOSBuild.cs -> 396 .cs / 67 missing metas (CI 8a37e22 kept the zero-byte file -> 397 .cs / 68 missing, and owner overlay 259a48c still carries that extra .cs.meta). Re-run the script audit on any newer export; GUIDs are path-derived (md5 namespace + path) and timeCreated is the modal value of existing .cs.meta files, so the same paths always produce byte-identical metas. --apply refuses unexpected missing .cs.meta files unless --allow-any-missing is passed." % (
                profile["artifact_id"], profile["run_id"]),
            "scene_before_sha256": scene_before_sha,
            "scene_before_bytes": a["massage_room"].get("bytes"),
            "scene_after_sha256": scene_after_sha,
            "scene_after_bytes": after_bytes,
            "scene_before_docs": m.get("docs"),
            "scene_after_docs": after_docs,
            "scene_before_mono_behaviours": a["massage_room"].get("mono_behaviours"),
        },
        "integration": {
            "order": "after scripts/taming/prepare_project.py (installs Assets/Editor/iOSBuild.cs, drops AssemblyInfo.cs/UnityConsentModule/_PrivateImplementationDetails_.cs) and before Unity batch import / iOSBuild.cs build",
            "idempotent": True,
            "composes_with_tam05_scene_prune": "MassageRoom.unity prune of &1108/&1388 in taming/assets/overlay no-ops after this patch; this patch skips already-absent orphan docs (verifying no refs remain) and still removes &1209/&1333/&1412",
            "iosbuild_cs_meta_note": "Assets/Editor/iOSBuild.cs is only installed by prepare_project.py on every run (install_editor_script overwrites it), so its .meta must be (re)applied after prepare_project.py; this script does so on --apply.",
            "scene_patch_file": profile["scene_patch_file"],
        },
        "evidence": {
            "assembly_csharp_dll_sha256": profile["assembly_csharp_dll_sha256"],
            "assembly_csharp_dll_bytes": profile["assembly_csharp_dll_bytes"],
            "assembly_csharp_typedef_rows": profile["assembly_csharp_typedef_rows"],
            "game_assemblies_scanned": 72,
            "debug_type_names_absent_from_all_game_assemblies": ["MassageDebugTool", "LanguageDebugSwitcher"],
            "path_id_map": {
                "file": "taming/AuxiliaryFiles/globalgamemanagers.assets via path_id_map.json Files[%d] (%d assets)" % (
                    profile["path_id_map_file_index"], profile["path_id_map_asset_count"]),
                "MassageDebugTool": {"type": "MonoScript", "path_id": 1152, "index": 1110},
                "LanguageDebugSwitcher": {"type": "MonoScript", "path_id": 1843, "index": 1801},
            },
            "export_log_errors": [
                "Could not read MonoBehaviour structure for `MassageDebugTool`. Reason: Script ID is invalid",
                "Could not read MonoBehaviour structure for `LanguageDebugSwitcher`. Reason: Script ID is invalid",
            ],
            "guid_to_name_mapping_confidence": "confirmed: export.log names, GUIDs, and path_id_map entries; hypothesis only for pairing which GUID is which name (both GUIDs removed regardless)",
            "existing_cs_meta_shape": "%d exported .cs.meta: fileFormatVersion 2, timeCreated %d, licenseType Free, MonoImporter serializedVersion 2, executionOrder 0 (LangManager.cs.meta is the sole -100 exception, pre-existing and untouched), LF, trailing newline" % (
                profile["existing_cs_metas"], time_created),
        },
        "guid_derivation": {
            "algorithm": "md5((namespace + posix_relative_path).encode('utf-8')).hexdigest()",
            "namespace": GUID_NAMESPACE,
            "time_created": time_created,
            "time_created_source": "modal timeCreated of existing .cs.meta files in the prepared project",
            "format_source": "byte-shape identical to the exported .cs.meta files (MonoImporter serializedVersion 2, licenseType Free, executionOrder 0, LF, trailing newline)",
        },
        "meta_patch": {
            "count": len(metas),
            "files": [
                {
                    "target": x["target"],
                    "guid": x["guid"],
                    "bytes": x["bytes"],
                    "sha256": x["sha256"],
                }
                for x in metas
            ],
        },
        "scene_patch": {
            "target": MASSAGE_SCENE,
            "before": {
                "bytes": a["massage_room"].get("bytes"),
                "sha256": scene_before_sha,
                "docs": m.get("docs"),
                "mono_behaviours": a["massage_room"].get("mono_behaviours"),
            },
            "after": {
                "bytes": after_bytes,
                "sha256": scene_after_sha,
                "docs": after_docs,
            },
            "removed_components": [
                {
                    "file_id": oc["file_id"],
                    "game_object": oc["game_object"],
                    "game_object_name": oc["game_object_name"],
                    "kind": oc["kind"],
                    "script_guid": oc["script_guid"],
                    "hypothesis_type_name": oc["hypothesis_type_name"],
                    "path_id_map_path_id": oc["path_id_map_path_id"],
                    "m_script_line": oc["m_script_line"],
                    "serialized_field_count": 0,
                    "m_Component_entry_removed": "  - component: {fileID: %d}" % oc["file_id"],
                    "rationale": "unrecoverable orphan MonoBehaviour with zero serialized fields and no other references; removed to eliminate Missing (Mono Script) / unresolved GUID; no behavior invented",
                }
                for oc in ORPHAN_COMPONENTS
            ],
        },
    }
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=2, sort_keys=False)
        f.write("\n")
    return manifest


def emit_metas(out_dir, project, allow_any_missing=False):
    """Write deterministic .cs.meta files under out_dir mirroring target paths."""
    a = audit(project, allow_any_missing=allow_any_missing)
    profile_key = a["profile"]["key"] if a["profile"] else None
    if profile_key:
        targets = list(PROFILES[profile_key]["missing_meta"])
    else:
        if a["missing_cs_meta"] and not allow_any_missing:
            raise PatchError("unknown export profile; pass --allow-any-missing to emit metas for all missing scripts")
        targets = sorted(a["missing_cs_meta"])
    out_dir = os.path.abspath(out_dir)
    written = []
    for m in expected_metas(project, targets, a["time_created"]):
        dest = os.path.join(out_dir, *m["target"].split("/")) + ".meta"
        write_text(dest, m["content"])
        written.append({"target": m["target"], "path": dest.replace("\\", "/"), "guid": m["guid"], "sha256": m["sha256"]})
    return written


# --------------------------------------------------------------------------- selftest


def _selftest_fixture(root, profile_key, fixture_time_created=1700000000):
    profile = PROFILES[profile_key]

    def w(rel, text):
        p = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(text.encode("utf-8"))

    def wb(rel, data):
        p = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)

    w("ProjectSettings/ProjectVersion.txt", "m_EditorVersion: %s\n" % EXPECTED_UNITY_VERSION)
    w("Packages/manifest.json", "{\n  \"dependencies\": {}\n}\n")

    def fake_guid(rel):
        return hashlib.md5(("fixture:" + rel).encode("utf-8")).hexdigest()

    def fmeta(rel):
        return meta_text(fake_guid(rel), fixture_time_created)

    missing = list(profile["missing_meta"])
    missing_set = set(missing)
    missing_acs = [p for p in missing if p.startswith("Assets/Scripts/Assembly-CSharp/")]
    missing_fp = [p for p in missing if p.startswith("Assets/Plugins/Assembly-CSharp-firstpass/")]

    # 9 scenes and build settings
    scene_blocks = []
    for rel in EXPECTED_SCENES:
        g = fake_guid(rel)
        w(rel, "--- !u!1 &1\nGameObject:\n  m_Component:\n  - component: {fileID: 2}\n  m_Name: Root\n  m_IsActive: 1\n--- !u!4 &2\nTransform:\n  m_GameObject: {fileID: 1}\n")
        w(rel + ".meta", meta_text(g, fixture_time_created))
        scene_blocks.append("  - enabled: 1\n    path: %s\n    guid: %s\n" % (rel, g))
    w("ProjectSettings/EditorBuildSettings.asset", "EditorBuildSettings:\n  m_Scenes:\n" + "".join(scene_blocks))

    # Assembly-CSharp: (acs - missing_acs) synthetic scripts with metas + missing_acs without meta.
    n_present_acs = profile["acs_scripts"] - len(missing_acs)
    for i in range(n_present_acs):
        rel = "Assets/Scripts/Assembly-CSharp/S%04d.cs" % i
        w(rel, "// fixture script %d\n" % i)
        w(rel + ".meta", fmeta(rel))
    for rel in missing_acs:
        w(rel, "// fixture missing-meta script\n")

    # firstpass: (firstpass_scripts - missing_fp) synthetic with metas + missing_fp without meta.
    n_present_fp = profile["firstpass_scripts"] - len(missing_fp)
    fp_dir = "Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/"
    for i in range(n_present_fp):
        rel = fp_dir + "F%02d.cs" % i
        w(rel, "// fixture firstpass\n")
        w(rel + ".meta", fmeta(rel))
    for rel in missing_fp:
        w(rel, "// fixture firstpass missing-meta\n")

    # Editor script
    assert "Assets/Editor/iOSBuild.cs" in missing_set
    w("Assets/Editor/iOSBuild.cs", "// fixture editor script\n")

    # 24 plugin DLLs + metas with Editor enabled
    for i in range(EXPECTED_PLUGIN_DLLS):
        rel = "Assets/Plugins/P%02d.dll" % i
        w(rel, "MZ-fixture-%d" % i)
        g = fake_guid(rel)
        w(rel + ".meta", "fileFormatVersion: 2\nguid: %s\nPluginImporter:\n  platformData:\n    Any:\n      enabled: 1\n    Editor:\n      enabled: 1\n" % g)

    # MassageRoom fixture with the 5 orphan components plus valid siblings.
    def mb_full(fid, go, guid, extra=""):
        return ("--- !u!114 &%d\nMonoBehaviour:\n"
                "  m_ObjectHideFlags: 0\n"
                "  m_CorrespondingSourceObject: {fileID: 0}\n"
                "  m_PrefabInstance: {fileID: 0}\n"
                "  m_PrefabAsset: {fileID: 0}\n"
                "  m_GameObject: {fileID: %d}\n"
                "  m_Enabled: 1\n"
                "  m_EditorHideFlags: 0\n"
                "  m_Script: {fileID: 11500000, guid: %s, type: 3}\n"
                "  m_Name:\n"
                "  m_EditorClassIdentifier:\n%s") % (fid, go, guid, extra)

    def go(fid, name, comps):
        lines = ["--- !u!1 &%d" % fid, "GameObject:", "  m_ObjectHideFlags: 0", "  m_Component:"]
        lines += ["  - component: {fileID: %d}" % c for c in comps]
        lines += ["  m_Name: %s" % name, "  m_IsActive: 1"]
        return "\n".join(lines) + "\n"

    def tr(fid, gofid):
        return "--- !u!4 &%d\nTransform:\n  m_ObjectHideFlags: 0\n  m_GameObject: {fileID: %d}\n  m_Children: []\n  m_Father: {fileID: 0}\n" % (fid, gofid)

    resolved_guid = fake_guid("Assets/MonoBehaviour/Resolved.asset")
    w("Assets/MonoBehaviour/Resolved.asset", "%YAML 1.1\n--- !u!114 &11400000\nMonoBehaviour:\n  m_Name: Resolved\n")
    w("Assets/MonoBehaviour/Resolved.asset.meta", meta_text(resolved_guid, fixture_time_created))

    def orphan_block(oc):
        return ("--- !u!114 &%d\nMonoBehaviour:\n"
                "  m_ObjectHideFlags: 0\n"
                "  m_CorrespondingSourceObject: {fileID: 0}\n"
                "  m_PrefabInstance: {fileID: 0}\n"
                "  m_PrefabAsset: {fileID: 0}\n"
                "  m_GameObject: {fileID: %d}\n"
                "  m_Enabled: 1\n"
                "  m_EditorHideFlags: 0\n"
                "%s\n"
                "  m_Name:\n"
                "  m_EditorClassIdentifier:\n") % (oc["file_id"], oc["game_object"], oc["m_script_line"])

    scene_text = "".join([
        go(71, "ActionOrder", [728, 1107, 1108]),
        go(308, "Debug", [375, 1388]),
        go(157, "Text_Rage (1)", [813, 1028, 1209]),
        go(268, "Text_Rage", [922, 1031, 1333]),
        go(330, "Text_Rage (1)", [979, 1033, 1412]),
        tr(728, 71), tr(375, 308), tr(813, 157), tr(922, 268), tr(979, 330),
        mb_full(1107, 71, resolved_guid, "  someField: 42\n"),
        orphan_block(ORPHAN_COMPONENTS[0]),
        orphan_block(ORPHAN_COMPONENTS[1]),
        orphan_block(ORPHAN_COMPONENTS[2]),
        orphan_block(ORPHAN_COMPONENTS[3]),
        orphan_block(ORPHAN_COMPONENTS[4]),
        mb_full(1028, 157, resolved_guid), mb_full(1031, 268, resolved_guid), mb_full(1033, 330, resolved_guid),
    ])
    w(MASSAGE_SCENE, scene_text)
    g = fake_guid(MASSAGE_SCENE)
    w(MASSAGE_SCENE + ".meta", meta_text(g, fixture_time_created))


def _run_selftest_profile(profile_key, fixture_time_created):
    profile = PROFILES[profile_key]
    n_missing = len(profile["missing_meta"])
    tmp = tempfile.mkdtemp(prefix="tam04-agent34-selftest-%s-" % profile_key)
    try:
        proj = os.path.join(tmp, "UnityProject")
        _selftest_fixture(proj, profile_key, fixture_time_created=fixture_time_created)
        a0 = audit(proj)
        assert a0["recognized_profile"] and a0["profile"]["key"] == profile_key, a0["profile"]
        assert a0["time_created"] == fixture_time_created, a0["time_created"]
        assert a0["missing_cs_meta_total"] == n_missing, a0["missing_cs_meta_total"]
        assert a0["guid_scan"]["unresolved_non_builtin_total"] == 2, a0["guid_scan"]
        assert a0["script_refs"]["missing_script_refs_total"] == 3, a0["script_refs"]
        assert a0["script_refs"]["unresolved_script_refs_total"] == 2, a0["script_refs"]
        assert a0["massage_room"]["orphans_present"] == [1108, 1209, 1333, 1388, 1412], a0["massage_room"]["orphans_present"]
        assert not a0["ok"], "audit should fail before apply"
        r1 = apply_patch(proj)
        assert len(r1["metas_written"]) == n_missing, r1["metas_written"]
        assert len(r1["scene_patch"]["removed_components"]) == 5, r1["scene_patch"]
        assert r1["after_summary"]["ok"], r1["after_summary"]["failures"]
        a1 = audit(proj)
        assert a1["ok"], a1["failures"]
        assert a1["missing_cs_meta_total"] == 0
        assert a1["guid_scan"]["unresolved_non_builtin_total"] == 0
        assert a1["script_refs"]["missing_script_refs_total"] == 0
        assert a1["script_refs"]["unresolved_script_refs_total"] == 0
        assert a1["massage_room"]["orphans_removed"] == [1108, 1209, 1333, 1388, 1412]
        assert a1["massage_room"]["dangling_component_refs"] == []
        assert a1["massage_room"]["dangling_gameobject_refs"] == []
        assert a1["assets_cs_total"] == profile["assets_cs_total"], a1["assets_cs_total"]
        # Fixture metas: 329 existing .cs.meta + 9 scene metas + 1 resolved asset + 24 plugin DLL metas + new metas.
        assert a1["assets_meta_total"] == 363 + n_missing, a1["assets_meta_total"]
        # Generated meta uses fixture modal timeCreated, not hardcoded defaults.
        meta_path = os.path.join(proj, *profile["missing_meta"][0].split("/")) + ".meta"
        assert ("timeCreated: %d\n" % fixture_time_created) in read_text(meta_path)
        # Idempotency
        r2 = apply_patch(proj)
        assert r2["metas_written_count"] == 0
        assert r2["scene_patch"]["changed"] is False
        assert r2["scene_patch"]["before_sha256"] == r2["scene_patch"]["after_sha256"]
        assert r2["after_summary"]["ok"], r2["after_summary"]["failures"]
        # Corruption detection: wrong GUID in a generated meta must fail check.
        good = open(meta_path, encoding="utf-8").read()
        open(meta_path, "w", encoding="utf-8", newline="\n").write(good.replace(derive_guid(profile["missing_meta"][0]), "f" * 32))
        a2 = audit(proj)
        assert not a2["ok"], "corrupted meta should fail audit"
        open(meta_path, "w", encoding="utf-8", newline="\n").write(good)
        assert audit(proj)["ok"]
        # Unexpected extra missing .cs.meta must be refused by --apply.
        extra_rel = "Assets/Scripts/Assembly-CSharp/S0000.cs"
        os.remove(os.path.join(proj, *extra_rel.split("/")) + ".meta")
        a3 = audit(proj)
        assert not a3["ok"] and a3["unexpected_missing_cs_meta"] == [extra_rel], a3["unexpected_missing_cs_meta"]
        try:
            apply_patch(proj)
            raise AssertionError("apply_patch should refuse unexpected missing .cs.meta")
        except PatchError:
            pass
        return n_missing
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def selftest():
    for profile_key in PROFILES:
        n = _run_selftest_profile(profile_key, fixture_time_created=1700000000)
        print("selftest OK [%s]: %d deterministic metas written, 5 orphan components removed, "
              "0 unresolved GUID / 0 missing m_Script, idempotent re-apply, corruption + unexpected-missing detected"
              % (profile_key, n))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", help="prepared UnityProject directory (output of prepare_project.py)")
    ap.add_argument("--apply", action="store_true", help="apply missing .cs.meta + MassageRoom scene patch")
    ap.add_argument("--check", action="store_true", help="verify post-conditions; exit 1 on any failure")
    ap.add_argument("--allow-any-missing", action="store_true",
                    help="allow an unknown export profile; generate deterministic path-derived metas for every missing .cs")
    ap.add_argument("--json-out", help="write JSON audit/apply report to this path")
    ap.add_argument("--emit-manifest", help="write deterministic manifest JSON for the detected export profile")
    ap.add_argument("--emit-metas", help="write literal .cs.meta files for the detected profile under this directory (target paths mirrored)")
    ap.add_argument("--selftest", action="store_true", help="run self-contained fixture selftest for both export profiles")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        try:
            selftest()
            return 0
        except AssertionError as exc:
            print("selftest FAILED: %s" % exc, file=sys.stderr)
            return 1
    if not args.project:
        ap.error("--project is required unless --selftest is used")
    project = os.path.abspath(args.project)

    try:
        if args.emit_metas:
            written = emit_metas(args.emit_metas, project, allow_any_missing=args.allow_any_missing)
            if not args.quiet:
                print("metas emitted: %s (%d files)" % (args.emit_metas, len(written)))
            return 0
        if args.emit_manifest:
            manifest = emit_manifest(project, args.emit_manifest)
            if not args.quiet:
                print("manifest written: %s (%s: %d metas, %d removed components)" % (
                    args.emit_manifest, manifest["profile"]["key"], manifest["meta_patch"]["count"],
                    len(manifest["scene_patch"]["removed_components"])))
            return 0
        if args.apply:
            result = apply_patch(project, allow_any_missing=args.allow_any_missing)
            if args.json_out:
                with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
                    json.dump(result, f, indent=2)
                    f.write("\n")
            if not args.quiet:
                pkey = result["profile"]["key"] if result["profile"] else "unknown"
                print("apply [%s]: metas_written=%d scene_changed=%s removed_components=%r" % (
                    pkey, result["metas_written_count"], result["scene_patch"]["changed"],
                    [c["file_id"] for c in result["scene_patch"]["removed_components"]]))
                print("before: missing_meta=%d unresolved_guid=%d missing_m_script=%d docs=%s MBs=%s" % (
                    result["before_summary"]["missing_cs_meta_total"],
                    result["before_summary"]["unresolved_non_builtin_total"],
                    result["before_summary"]["missing_script_refs_total"],
                    result["before_summary"]["massage_room_docs"],
                    result["before_summary"]["massage_room_mono_behaviours"]))
                print("after:  missing_meta=%d unresolved_guid=%d missing_m_script=%d docs=%s MBs=%s ok=%s" % (
                    result["after_summary"]["missing_cs_meta_total"],
                    result["after_summary"]["unresolved_non_builtin_total"],
                    result["after_summary"]["missing_script_refs_total"],
                    result["after_summary"]["massage_room_docs"],
                    result["after_summary"]["massage_room_mono_behaviours"],
                    result["after_summary"]["ok"]))
                if result["after_summary"]["failures"]:
                    print("after failures: %r" % result["after_summary"]["failures"])
            return 0 if result["after_summary"]["ok"] else 1
        report = audit(project, allow_any_missing=args.allow_any_missing)
        if args.json_out:
            with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
                json.dump(report, f, indent=2)
                f.write("\n")
        if not args.quiet:
            pkey = report["profile"]["key"] if report["profile"] else "unknown"
            print("audit: %s profile=%s ok=%s failures=%d" % (project, pkey, report["ok"], len(report["failures"])))
            print("  assets_cs=%d assets_meta=%d unique_guids=%d dup_guids=%d orphan_metas=%d" % (
                report["assets_cs_total"], report["assets_meta_total"], report["unique_guids"],
                len(report["duplicate_guids"]), len(report["orphan_metas"])))
            shown = report["missing_cs_meta"][:6]
            print("  missing_cs_meta=%d %r%s" % (
                report["missing_cs_meta_total"], shown, (" ..." if report["missing_cs_meta_total"] > len(shown) else "")))
            print("  yaml_scanned=%d unresolved_non_builtin=%d builtin_placeholder=%d" % (
                report["guid_scan"]["yaml_files_scanned"],
                report["guid_scan"]["unresolved_non_builtin_total"],
                report["guid_scan"]["unresolved_builtin_total"]))
            print("  missing_m_script=%d unresolved_m_script=%d" % (
                report["script_refs"]["missing_script_refs_total"],
                report["script_refs"]["unresolved_script_refs_total"]))
            mr = report["massage_room"]
            print("  MassageRoom: docs=%s MBs=%s sha256=%s orphans_present=%r orphans_removed=%r" % (
                mr.get("docs"), mr.get("mono_behaviours"), mr.get("sha256"),
                mr.get("orphans_present"), mr.get("orphans_removed")))
            for f in report["failures"]:
                print("  FAILURE: " + f)
        if args.check:
            return 0 if report["ok"] else 1
        return 0
    except PatchError as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
