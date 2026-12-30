#!/usr/bin/env python3
"""Independent adversarial audit of the tam04 Taming Unity project overlay.

Owner: agent-56 (branch agent-56/tam04 @ 259a48c).
Auditor: agent-17 (helper, branch agent-17/help-tam04).

This script does NOT import or call the owner's build_patch.py / verify_project.py.
It re-derives every invariant from the raw prepared project, the raw export zip
and the overlay files themselves, then compares against the overlaid project.

Usage:
  audit_tam04.py --pristine <prepared-UnityProject>
                 --overlay <tam04-overlay-dir>
                 --overlaid <pristine+overlay-UnityProject>
                 [--raw-zip <inner taming-unity-export.zip>]
                 [--json-out FILE] [--md-out FILE]
"""
import argparse
import collections
import difflib
import hashlib
import json
import os
import re
import sys
import zipfile

# ----------------------------------------------------------------------------
# Constants independently pinned by the auditor (from raw export / public sources)
# ----------------------------------------------------------------------------
EXPECTED_UNITY_VERSION = "6000.0.85f1"
EXPECTED_UNITY_REVISION = "ee7790f1426a"
BUNDLE_ID = "com.warumiyo.tamingmassageparlor"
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
BUILTIN_GUIDS = {
    "0000000000000000e000000000000000",  # unity default resources
    "0000000000000000f000000000000000",  # unity_builtin_extra
}
ORPHAN_IDS = [1108, 1388, 1209, 1333, 1412]
ORPHAN_SPEC = {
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
DROPPED_RAW = [
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
]
DROPPED_ABSENT = DROPPED_RAW + [
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs.meta",
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs.meta",
]
DROPPED_CONSENT_GUID = "9787c21d59084dd58641426c3f092241"
ALLOWED_OVERLAY_EXTS = {".meta", ".asset", ".txt", ".unity", ".json"}
MISSING_MODULES = [
    "com.unity.modules.accessibility",
    "com.unity.modules.hierarchycore",
    "com.unity.modules.subsystems",
]

# ProjectSettings.asset: owner-declared 17 textual replacements (TAM04-01..15)
SETTINGS_REPLACEMENTS = [
    ("  allowedAutorotateToPortrait: 1\n", "  allowedAutorotateToPortrait: 0\n"),
    ("  allowedAutorotateToPortraitUpsideDown: 1\n", "  allowedAutorotateToPortraitUpsideDown: 0\n"),
    ("  applicationIdentifier: {}\n", "  applicationIdentifier:\n    iPhone: %s\n" % BUNDLE_ID),
    ("  buildNumber: {}\n", "  buildNumber:\n    iPhone: 1\n"),
    ("  overrideDefaultApplicationIdentifier: 0\n", "  overrideDefaultApplicationIdentifier: 1\n"),
    ("  iPhoneSdkVersion: 0\n", "  iPhoneSdkVersion: 988\n"),
    ("  iOSTargetOSVersionString:\n", "  iOSTargetOSVersionString: 15.0\n"),
    ("  uIRequiresFullScreen: 0\n", "  uIRequiresFullScreen: 1\n"),
    ("  uIStatusBarHidden: 0\n", "  uIStatusBarHidden: 1\n"),
    ("  appleEnableAutomaticSigning: 0\n", "  appleEnableAutomaticSigning: 2\n"),
    ("  m_BuildTargetGraphicsAPIs: []\n",
     "  m_BuildTargetGraphicsAPIs:\n  - m_BuildTarget: iOSSupport\n    m_APIs: 10000000\n    m_Automatic: 0\n"),
    ("  m_BuildTargetDefaultTextureCompressionFormat: []\n",
     "  m_BuildTargetDefaultTextureCompressionFormat:\n  - serializedVersion: 3\n    m_BuildTarget: iOS\n    m_Formats: 03000000\n"),
    ("  platformArchitecture: {}\n", "  platformArchitecture:\n    iPhone: 1\n"),
    ("  scriptingBackend: {}\n", "  scriptingBackend:\n    iPhone: 1\n"),
    ("  il2cppCompilerConfiguration: {}\n", "  il2cppCompilerConfiguration:\n    iPhone: 1\n"),
    ("  managedStrippingLevel: {}\n", "  managedStrippingLevel:\n    iPhone: 0\n"),
    ("  apiCompatibilityLevelPerPlatform: {}\n", "  apiCompatibilityLevelPerPlatform:\n    iPhone: 3\n"),
]

# Expected final values, cross-checked against UnityCsReference 6000.0 bindings
# and public Unity 6000.0.x ProjectSettings.asset samples.
SETTINGS_EXPECTATIONS = {
    ("top", "companyName"): "Warumiyo",
    ("top", "productName"): "The Taming Massage Parlor - Arin Demo",
    ("top", "bundleVersion"): "1.0.0",
    ("top", "overrideDefaultApplicationIdentifier"): 1,
    ("top", "iPhoneSdkVersion"): 988,            # iOSSdkVersion.DeviceSDK
    ("top", "iOSTargetOSVersionString"): "15.0",
    ("top", "targetDevice"): 2,                  # iOSTargetDevice.iPhoneAndiPad
    ("top", "defaultScreenOrientation"): 4,      # UIOrientation.AutoRotation
    ("top", "allowedAutorotateToPortrait"): 0,
    ("top", "allowedAutorotateToPortraitUpsideDown"): 0,
    ("top", "allowedAutorotateToLandscapeRight"): 1,
    ("top", "allowedAutorotateToLandscapeLeft"): 1,
    ("top", "uIRequiresFullScreen"): 1,
    ("top", "uIStatusBarHidden"): 1,
    ("top", "appleEnableAutomaticSigning"): 2,   # AutomaticallySignValueFalse
    ("top", "appleDeveloperTeamID"): "",
    ("top", "m_ActiveColorSpace"): 0,            # ColorSpace.Gamma
    ("top", "stripEngineCode"): 0,
    ("top", "allowUnsafeCode"): 1,
    ("top", "usePlayerLog"): 1,
    ("top", "activeInputHandler"): 2,            # Both
    ("top", "apiCompatibilityLevel"): 3,         # NET_Unity_4_8
    ("top", "scriptingRuntimeVersion"): 1,
    ("top", "m_ShowUnitySplashScreen"): 1,
    ("top", "m_ShowUnitySplashLogo"): 1,
    ("top", "m_SplashScreenLogoStyle"): 1,       # UnityLogoStyle.LightOnDark
    ("top", "m_BuildTargetGraphicsJobs"): [],
    ("map", "applicationIdentifier", "iPhone"): BUNDLE_ID,
    ("map", "buildNumber", "iPhone"): "1",
    ("map", "scriptingBackend", "iPhone"): 1,    # ScriptingImplementation.IL2CPP
    ("map", "platformArchitecture", "iPhone"): 1,  # ARM64 (iOSBuild GetArchitecture == 1)
    ("map", "il2cppCompilerConfiguration", "iPhone"): 1,  # Release
    ("map", "managedStrippingLevel", "iPhone"): 0,  # Disabled
    ("map", "apiCompatibilityLevelPerPlatform", "iPhone"): 3,
}


class Audit:
    def __init__(self):
        self.checks = []
        self.stats = {}

    def check(self, name, ok, detail=""):
        self.checks.append({"check": name, "ok": bool(ok), "detail": str(detail)[:2000]})
        return bool(ok)

    def eq(self, name, got, want):
        return self.check(name, got == want, "got=%r want=%r" % (got, want))

    def failed(self):
        return [c for c in self.checks if not c["ok"]]


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path):
    with open(path, encoding="utf-8", errors="strict", newline="") as handle:
        return handle.read()


def read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def pjoin(root, rel):
    return os.path.join(root, *rel.split("/"))


def walk_files(root, sub=None):
    base = root if sub is None else os.path.join(root, sub)
    out = []
    for d, _, fs in os.walk(base):
        for f in fs:
            p = os.path.join(d, f)
            out.append(os.path.relpath(p, root).replace(os.sep, "/"))
    out.sort()
    return out


def hash_guid(seed):
    digest = bytearray(hashlib.md5(seed.encode("utf-8")).digest())
    digest[0:4] = digest[0:4][::-1]
    digest[4:6] = digest[4:6][::-1]
    digest[6:8] = digest[6:8][::-1]
    return digest.hex()


def strip_cs_noise(text):
    """Remove comments and string/char literals, preserving token boundaries."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
            continue
        if c == "@" and i + 1 < n and text[i + 1] == '"':
            i += 2
            while i < n:
                if text[i] == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append('""')
            continue
        if c in ('"', "'"):
            quote = c
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == quote:
                    i += 1
                    break
                i += 1
            out.append('""' if quote == '"' else "''")
            continue
        out.append(c)
        i += 1
    return "".join(out)


TYPE_RE = re.compile(r"\b(?:class|struct|enum|interface|record)\s+([A-Za-z_]\w*)")
NS_RE = re.compile(r"\bnamespace\s+([\w\.]+)")


def parse_script_identity(text, stem):
    stripped = strip_cs_noise(text)
    nss = NS_RE.findall(stripped)
    types = TYPE_RE.findall(stripped)
    ns = nss[0] if nss else ""
    if types:
        ty = types[0]
    elif text.strip():
        ty = None
    else:
        ty = stem
    return ns, ty, len(set(nss)), len(types)


def classify_assembly(rel):
    if rel.startswith("Assets/Plugins/Assembly-CSharp-firstpass/"):
        return "Assembly-CSharp-firstpass"
    if rel.startswith("Assets/Editor/"):
        return "Assembly-CSharp-Editor"
    return "Assembly-CSharp"


def block(text, key):
    """Extract a 2-space top-level key block (scalar or nested children)."""
    m = re.search(r"(?m)^  " + re.escape(key) + r":(?:[ \t]*.*)?\n?", text)
    if not m:
        return None
    out = [m.group(0).rstrip("\n")]
    pos = m.end()
    while pos < len(text):
        nl = text.find("\n", pos)
        line = text[pos:] if nl == -1 else text[pos:nl]
        if line.startswith("  - ") or line.startswith("    ") or line.startswith("      "):
            out.append(line)
            pos = len(text) if nl == -1 else nl + 1
        else:
            break
    return "\n".join(out)


def split_docs(text):
    matches = list(re.finditer(r"(?m)^--- !u!(\d+) &(\d+)\n", text))
    header = text[:matches[0].start()] if matches else text
    docs = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        docs.append((int(m.group(1)), int(m.group(2)), text[m.start():end]))
    return header, docs


def structural_yaml_check(text):
    """Minimal Unity YAML sanity check: LF only, no tabs, indentation sane,
    unique keys per mapping block, list items aligned. Returns (ok, errors)."""
    errors = []
    if "\r" in text:
        errors.append("CR characters present")
    if text and not text.endswith("\n"):
        errors.append("missing trailing newline")
    if "\t" in text:
        errors.append("tab characters present")
    stack = []  # (indent, context, keys-set)
    for lineno, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        if line.startswith("%") or line.startswith("---"):
            continue
        lead = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        is_item = stripped.startswith("- ") or stripped == "-"
        # pop stacks deeper than current indent
        while stack and stack[-1][0] > lead:
            stack.pop()
        if is_item:
            # sequence item belongs to sequence at lead; create map context for inline key
            content = stripped[2:].strip()
            if ":" in content and not content.startswith("{"):
                while stack and stack[-1][0] == lead and stack[-1][1] == "map":
                    stack.pop()
                stack.append((lead + 2, "map", set()))
                key = content.split(":", 1)[0].strip()
                stack[-1][2].add(key)
            else:
                if not stack or stack[-1][0] != lead or stack[-1][1] != "seq":
                    while stack and stack[-1][0] >= lead and stack[-1][1] == "map":
                        stack.pop()
                    if not stack or stack[-1][0] != lead:
                        stack.append((lead, "seq", set()))
            continue
        if ":" not in stripped:
            errors.append("line %d not key/value or list item: %r" % (lineno, line[:80]))
            continue
        key = stripped.split(":", 1)[0].strip()
        if not re.match(r"^[A-Za-z_\[][\w \-\./\[\]]*$", key):
            # values like "- {fileID: ...}" already handled; plain scalars can contain ': '
            # only treat as mapping if the line matches mapping syntax at this indent
            errors.append("line %d suspicious key %r" % (lineno, key))
            continue
        if stack and stack[-1][0] == lead and stack[-1][1] == "map":
            ctx = stack[-1][2]
            if key in ctx:
                errors.append("line %d duplicate key %r in same mapping" % (lineno, key))
            ctx.add(key)
        else:
            while stack and stack[-1][0] >= lead:
                stack.pop()
            if stack and stack[-1][1] == "seq" and stack[-1][0] == lead:
                pass
            stack.append((lead, "map", {key}))
    return (len(errors) == 0), errors


def yaml_structure_types(text):
    """Parse the Unity PlayerSettings mapping with PyYAML if available.
    Strips Unity % directives / !u! tags; returns dict or None."""
    try:
        import yaml
    except Exception:
        return None
    lines = []
    for line in text.split("\n"):
        if line.startswith("%"):
            continue
        if line.startswith("--- !u!"):
            lines.append("---")
            continue
        lines.append(line)
    try:
        return yaml.safe_load("\n".join(lines))
    except Exception as exc:
        return {"__error__": str(exc)}


def flatten(obj, prefix=()):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, prefix + (k,)))
    elif isinstance(obj, list):
        if not obj:
            out[prefix] = []
        else:
            for i, v in enumerate(obj):
                out.update(flatten(v, prefix + (i,)))
    else:
        out[prefix] = obj
    return out


def audit(a, pristine, overlay, overlaid, raw_zip):
    # ------------------------------------------------------------------
    # 0. Paths / baseline pins
    # ------------------------------------------------------------------
    for label, p in (("pristine", pristine), ("overlay", overlay), ("overlaid", overlaid)):
        a.check("paths.%s_exists" % label, os.path.isdir(p), p)
    if a.failed():
        return

    owner_manifest_path = os.path.join(overlay, "manifest.json")
    owner_manifest = json.loads(read_text(owner_manifest_path))
    a.eq("manifest_owner.schema", owner_manifest.get("schema"), "taming-tam04-project-overlay-v1")
    a.eq("manifest_owner.task", owner_manifest.get("task"), "tam04")
    a.eq("manifest_owner.owner", owner_manifest.get("owner"), "agent-56")
    a.eq("manifest_owner.branch", owner_manifest.get("branch"), "agent-56/tam04")
    a.eq("manifest_owner.file_count", owner_manifest.get("file_count"), len(owner_manifest.get("files", [])))
    a.eq("manifest_owner.total_bytes", owner_manifest.get("total_bytes"),
         sum(f["bytes"] for f in owner_manifest.get("files", [])))

    # Pinned baseline hashes (independent read of pristine)
    pins = {
        "ProjectSettings/ProjectSettings.asset": "852973792a943c8438ad7b7939518031926ff435fad0b83bbc0f7f4f0506ce4e",
        "Assets/Scenes/MassageRoom.unity": "e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9",
    }
    for rel, want in pins.items():
        got = sha256_file(pjoin(pristine, rel))
        a.eq("pristine.sha256." + rel, got, want)
    ov_base = owner_manifest["baseline"]
    a.eq("owner_manifest.baseline.project_settings_sha",
         ov_base.get("project_settings_source_sha256"), pins["ProjectSettings/ProjectSettings.asset"])
    a.eq("owner_manifest.baseline.massage_room_sha",
         ov_base.get("massage_room_source_sha256"), pins["Assets/Scenes/MassageRoom.unity"])

    pristine_files = walk_files(pristine)
    overlaid_files = walk_files(overlaid)
    a.stats["pristine_files"] = len(pristine_files)
    a.stats["overlaid_files"] = len(overlaid_files)

    # ------------------------------------------------------------------
    # 1. Raw export zip audit
    # ------------------------------------------------------------------
    raw_names = set()
    if raw_zip and os.path.isfile(raw_zip):
        raw_sha = sha256_file(raw_zip)
        a.eq("raw.zip_sha256", raw_sha,
             "b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02")
        a.eq("raw.zip_bytes", os.path.getsize(raw_zip), 268010617)
        prefix = "taming/ExportedProject/"
        with zipfile.ZipFile(raw_zip) as z:
            znames = z.namelist()
            raw_rel = sorted(n[len(prefix):] for n in znames
                             if n.startswith(prefix) and not n.endswith("/"))
            raw_names = set(raw_rel)
            a.eq("raw.file_count", len(raw_rel), 7194)
            a.stats["raw_files"] = len(raw_rel)
            a.stats["raw_roots"] = dict(collections.Counter(r.split("/")[0] for r in raw_rel))
            for rel in DROPPED_RAW:
                a.check("raw.dropped_present." + rel, rel in raw_names)
            a.eq("raw.dropped_count", sum(1 for r in DROPPED_RAW if r in raw_names), 4)
            # Raw cs/meta accounting
            raw_cs = [r for r in raw_rel if r.endswith(".cs")]
            raw_cs_meta = [r for r in raw_rel if r.endswith(".cs.meta")]
            raw_meta = [r for r in raw_rel if r.endswith(".meta")]
            raw_missing_cs_meta = sorted(r for r in raw_cs if r + ".meta" not in raw_names)
            a.eq("raw.cs_count", len(raw_cs), 398)  # 397 prepared - injected iOSBuild.cs + 2 dropped AssemblyInfo
            a.eq("raw.cs_meta_count", len(raw_cs_meta), 329)
            a.eq("raw.meta_count", len(raw_meta), 3553)
            a.eq("raw.missing_cs_meta_count", len(raw_missing_cs_meta), 69)
            a.eq("raw.assemblyinfo_have_no_meta",
                 sum(1 for r in raw_missing_cs_meta if "/Properties/AssemblyInfo.cs" in r), 2)
            a.eq("raw.plugin_metas_editor_disabled",
                 sum(1 for r in raw_meta if r.startswith("Assets/Plugins/") and r.endswith(".dll.meta")
                     and re.search(rb"\n    Editor:\n      enabled: 0\n", z.read(prefix + r))), 25)
            # UnityConsent GUID references and AssemblyInfo strings anywhere in raw text files
            consent_refs = []
            asmver_refs = []
            consent_text = []
            for r in raw_rel:
                if not r.endswith((".unity", ".prefab", ".asset", ".mat", ".cs", ".json", ".controller",
                                   ".anim", ".overrideController", ".playable", ".txt", ".yaml", ".yml")):
                    continue
                data = z.read(prefix + r)
                if DROPPED_CONSENT_GUID.encode() in data:
                    consent_refs.append(r)
                if r.endswith(".cs"):
                    t = data.decode("utf-8", "replace")
                    if "AssemblyVersion" in t:
                        asmver_refs.append(r)
                    if "UnityConsent" in t:
                        consent_text.append(r)
            a.eq("raw.consent_guid_referenced", consent_refs, [])
            a.eq("raw.consent_text_referenced", consent_text, [])
            a.eq("raw.assembly_version_only_in_dropped", asmver_refs, sorted(
                ["Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
                 "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs"]))
            # Raw ProjectVersion / EditorBuildSettings
            raw_pv = z.read(prefix + "ProjectSettings/ProjectVersion.txt").decode("utf-8")
            a.eq("raw.project_version", raw_pv, "m_EditorVersion: 6000.0.85f1\n")
            raw_ebs = z.read(prefix + "ProjectSettings/EditorBuildSettings.asset")
            a.check("raw.editor_build_settings_equals_overlaid",
                    raw_ebs == read_bytes(pjoin(overlaid, "ProjectSettings/EditorBuildSettings.asset")))
            # prepared dir == (raw minus 4 dropped files) plus injected Assets/Editor/iOSBuild.cs
            expected_prepared = (raw_names - set(DROPPED_RAW)) | {"Assets/Editor/iOSBuild.cs"}
            a.eq("prepared.file_set_equals_raw_minus_dropped_plus_iosbuild",
                 set(pristine_files), expected_prepared)
            a.eq("prepared.only_injected_file", sorted(set(pristine_files) - raw_names),
                 ["Assets/Editor/iOSBuild.cs"])
            a.eq("raw.prepare_dropped_count", len(raw_names - set(pristine_files)), 4)
            a.stats["iosbuild_sha256"] = sha256_file(pjoin(pristine, "Assets/Editor/iOSBuild.cs"))
            a.stats["iosbuild_bytes"] = os.path.getsize(pjoin(pristine, "Assets/Editor/iOSBuild.cs"))
            # dropped files really absent
            for rel in DROPPED_ABSENT:
                a.check("prepared.absent." + rel, rel not in set(pristine_files))
                a.check("overlaid.absent." + rel, rel not in set(overlaid_files))

    # ------------------------------------------------------------------
    # 2. Overlay manifest integrity, content policy, idempotency
    # ------------------------------------------------------------------
    overlay_tree = sorted(
        rel for top in ("Assets", "Packages", "ProjectSettings")
        for rel in walk_files(overlay, top)
    )
    overlay_root_entries = sorted(os.listdir(overlay))
    a.stats["overlay_root_entries"] = overlay_root_entries
    mfiles = owner_manifest["files"]
    mpaths = [f["path"] for f in mfiles]
    a.eq("overlay.manifest_paths_unique", len(set(mpaths)), len(mpaths))
    a.eq("overlay.manifest_paths_sorted", mpaths, sorted(mpaths))
    a.eq("overlay.tree_equals_manifest_paths", overlay_tree, sorted(mpaths))
    a.eq("overlay.file_count", len(mfiles), 96)
    a.eq("overlay.total_bytes", sum(f["bytes"] for f in mfiles), 927819)
    action_counts = collections.Counter(f["action"] for f in mfiles)
    a.eq("overlay.actions_add_count", action_counts["add"], 68)
    a.eq("overlay.actions_replace_count", action_counts["replace"], 28)
    bad = []
    disallowed = []
    identical_replace = []
    missing_in_overlaid = []
    for f in mfiles:
        rel = f["path"]
        src = pjoin(overlay, rel)
        data = read_bytes(src)
        if len(data) != f["bytes"] or sha256_bytes(data) != f["sha256"]:
            bad.append(rel)
        if os.path.splitext(rel)[1].lower() not in ALLOWED_OVERLAY_EXTS:
            disallowed.append(rel)
        if b"\x00" in data[:8192]:
            disallowed.append(rel + ":NUL")
        dst = pjoin(overlaid, rel)
        if not os.path.isfile(dst) or read_bytes(dst) != data:
            missing_in_overlaid.append(rel)
        if f["action"] == "add":
            if os.path.exists(pjoin(pristine, rel)):
                bad.append(rel + ":add-already-in-pristine")
        elif f["action"] == "replace":
            if not os.path.isfile(pjoin(pristine, rel)):
                bad.append(rel + ":replace-missing-in-pristine")
            elif read_bytes(pjoin(pristine, rel)) == data:
                identical_replace.append(rel)
        else:
            bad.append(rel + ":bad-action")
    a.eq("overlay.entry_bytes_sha_match", bad, [])
    a.eq("overlay.no_binary_or_disallowed_ext", disallowed, [])
    a.eq("overlay.entries_match_overlaid_project", missing_in_overlaid, [])
    a.stats["overlay_replace_identical_to_pristine"] = sorted(identical_replace)

    # Every pristine file not in overlay must be byte-identical in overlaid
    # (proves overlay did not rely on any other transformation).
    by_path = {f["path"]: f for f in mfiles}
    unexpected_diff = []
    for rel in pristine_files:
        if rel in by_path:
            continue
        if rel not in set(overlaid_files):
            unexpected_diff.append((rel, "missing"))
            continue
        if read_bytes(pjoin(pristine, rel)) != read_bytes(pjoin(overlaid, rel)):
            unexpected_diff.append((rel, "modified"))
    a.eq("overlay.only_manifest_paths_differ_from_pristine", unexpected_diff[:10], [])
    added_paths = {f["path"] for f in mfiles if f["action"] == "add"}
    a.eq("overlaid.file_set_equals_pristine_plus_added",
         set(overlaid_files), set(pristine_files) | added_paths)
    a.eq("overlaid.file_count_delta", len(overlaid_files) - len(pristine_files), 68)

    # Idempotency: overlay bytes identical when overlaid again on overlaid copy.
    idem_bad = [rel for rel in overlay_tree
                if read_bytes(pjoin(overlaid, rel)) != read_bytes(pjoin(overlay, rel))]
    a.eq("overlay.idempotent_reapply", idem_bad, [])

    # ------------------------------------------------------------------
    # 3. Scripts and .cs.meta (independent parser + GUID formula)
    # ------------------------------------------------------------------
    cs_files = [r for r in overlaid_files if r.endswith(".cs")]
    a.eq("scripts.total_cs", len(cs_files), 397)
    split = collections.Counter(classify_assembly(r) for r in cs_files)
    a.stats["cs_split"] = dict(sorted(split.items()))
    a.eq("scripts.split", dict(sorted(split.items())),
         {"Assembly-CSharp": 387, "Assembly-CSharp-Editor": 1, "Assembly-CSharp-firstpass": 9})
    missing_meta = []
    wrong_guid = []
    weird_script = []
    ns_multi = []
    meta_shapes = collections.Counter()
    time_values = collections.Counter()
    existing_count = 0
    new_count = 0
    zero_byte = None
    for rel in cs_files:
        text = read_text(pjoin(overlaid, rel))
        meta_path = pjoin(overlaid, rel + ".meta")
        if not os.path.isfile(meta_path):
            missing_meta.append(rel)
            continue
        meta = read_text(meta_path)
        m = re.search(r"^guid: ([0-9a-f]{32})$", meta, re.M)
        tc = re.search(r"^timeCreated: (\d+)$", meta, re.M)
        time_values[tc.group(1) if tc else None] += 1
        stem = os.path.splitext(os.path.basename(rel))[0]
        ns, ty, nss, ntypes = parse_script_identity(text, stem)
        if nss > 1:
            ns_multi.append(rel)
        if ty is None:
            weird_script.append(rel)
            continue
        expected = hash_guid(classify_assembly(rel) + ns + ty)
        if not m or m.group(1) != expected:
            wrong_guid.append((rel, m.group(1) if m else None, expected))
        if not text.strip():
            zero_byte = rel
        # canonical shape
        norm = re.sub(r"^guid: [0-9a-f]{32}$", "guid: X", meta, flags=re.M)
        norm = re.sub(r"^timeCreated: \d+$", "timeCreated: T", norm, flags=re.M)
        meta_shapes[norm] += 1
        if os.path.isfile(pjoin(pristine, rel + ".meta")):
            existing_count += 1
        else:
            new_count += 1
    a.eq("scripts.no_missing_cs_meta", missing_meta, [])
    a.eq("scripts.guid_formula_mismatch", wrong_guid, [])
    a.eq("scripts.unparseable_nonempty", weird_script, [])
    a.eq("scripts.single_namespace_all", ns_multi, [])
    a.eq("scripts.existing_meta_count", existing_count, 329)
    a.eq("scripts.new_meta_count", new_count, 68)
    a.check("scripts.zero_byte_script_has_meta", zero_byte is not None and
            os.path.isfile(pjoin(overlaid, zero_byte + ".meta")), zero_byte)
    a.stats["cs_meta_time_created"] = dict(time_values)
    a.eq("scripts.meta_time_created_uniform", dict(time_values), {"1798640797": 397})
    a.stats["cs_meta_shape_count"] = len(meta_shapes)
    canonical_ok = all(("\r" not in shape and "MonoImporter:\n  serializedVersion: 2\n" in shape and
                        shape.startswith("fileFormatVersion: 2\n") and
                        "  executionOrder: " in shape and shape.endswith("  assetBundleVariant:\n"))
                       for shape in meta_shapes)
    a.check("scripts.meta_shapes_canonical", canonical_ok, "distinct=%d" % len(meta_shapes))
    a.stats["cs_meta_shapes"] = [
        {"count": c, "executionOrder": re.search(r"executionOrder: (-?\d+)", s).group(1)}
        for s, c in meta_shapes.most_common()]
    # New meta files all use executionOrder 0 (existing canonical 328/329; 1 has -100).
    new_exec = collections.Counter()
    for rel in cs_files:
        if not os.path.isfile(pjoin(pristine, rel + ".meta")):
            meta = read_text(pjoin(overlaid, rel + ".meta"))
            m = re.search(r"executionOrder: (-?\d+)", meta)
            new_exec[m.group(1) if m else None] += 1
    a.eq("scripts.new_meta_execution_order", dict(new_exec), {"0": 68})

    # All meta files GUID uniqueness
    meta_files = [r for r in overlaid_files if r.endswith(".meta")]
    guid_map = collections.defaultdict(list)
    meta_without_guid = []
    for rel in meta_files:
        text = read_text(pjoin(overlaid, rel))
        m = re.search(r"^guid: ([0-9a-f]{32})$", text, re.M)
        if m:
            guid_map[m.group(1)].append(rel)
        else:
            meta_without_guid.append(rel)
    dups = {g: v for g, v in guid_map.items() if len(v) > 1}
    a.eq("metas.total_meta_files", len(meta_files), 3620)
    a.eq("metas.meta_without_guid", meta_without_guid, [])
    a.eq("metas.distinct_guid_count", len(guid_map), 3620)
    a.eq("metas.duplicate_guids", dups, {})
    a.stats["meta_count_pristine"] = sum(1 for r in pristine_files if r.endswith(".meta"))
    a.eq("metas.pristine_meta_count", a.stats["meta_count_pristine"], 3552)

    # ------------------------------------------------------------------
    # 4. Plugin DLLs and .dll.meta
    # ------------------------------------------------------------------
    plugins_dir = pjoin(overlaid, "Assets/Plugins")
    dll_names = sorted(n for n in os.listdir(plugins_dir)
                       if n.endswith(".dll") and os.path.isfile(os.path.join(plugins_dir, n)))
    a.eq("plugins.dll_count", len(dll_names), 24)
    dll_guids = {}
    plugin_bad_guid = []
    plugin_bad_flags = []
    plugin_enabled_counts = collections.Counter()
    for dll in dll_names:
        mp = os.path.join(plugins_dir, dll + ".meta")
        text = read_text(mp) if os.path.isfile(mp) else ""
        m = re.search(r"^guid: ([0-9a-f]{32})$", text, re.M)
        expected = hash_guid(dll[:-4])
        if not m or m.group(1) != expected:
            plugin_bad_guid.append((dll, m.group(1) if m else None, expected))
        if m:
            dll_guids[dll] = m.group(1)
        am = re.search(r"^    Any:\n      enabled: (\d)$", text, re.M)
        em = re.search(r"^    Editor:\n      enabled: (\d)$", text, re.M)
        if not am or am.group(1) != "1" or not em or em.group(1) != "1":
            plugin_bad_flags.append((dll, am.group(1) if am else None, em.group(1) if em else None))
        plugin_enabled_counts["enabled_1"] += len(re.findall(r"^      enabled: 1$", text, re.M))
        plugin_enabled_counts["enabled_0"] += len(re.findall(r"^      enabled: 0$", text, re.M))
        # no platform flags other than Any/Editor disabled
        platforms = re.findall(r"^    ([A-Za-z0-9_]+):\n      enabled: (\d)$", text, re.M)
        if any(p not in ("Any", "Editor") for p, _ in platforms):
            plugin_bad_flags.append((dll, "extra-platform", platforms))
    a.eq("plugins.guid_formula_mismatch", plugin_bad_guid, [])
    a.eq("plugins.any_editor_enabled_mismatch", plugin_bad_flags, [])
    a.eq("plugins.enabled_flags", dict(plugin_enabled_counts), {"enabled_1": 48, "enabled_0": 0})
    a.stats["plugin_dll_guids"] = dll_guids
    a.stats["plugin_dll_bytes"] = {
        dll: os.path.getsize(os.path.join(plugins_dir, dll)) for dll in dll_names}
    a.stats["plugin_dll_total_bytes"] = sum(a.stats["plugin_dll_bytes"].values())
    # overlay plugin metas vs pristine metas (prepare_project already patched them)
    same_as_pristine = sum(
        1 for dll in dll_names
        if read_bytes(os.path.join(plugins_dir, dll + ".meta")) ==
        read_bytes(pjoin(pristine, "Assets/Plugins/" + dll + ".meta")))
    a.eq("plugins.metas_identical_to_prepared", same_as_pristine, 24)
    # DLL binaries themselves unchanged
    dll_changed = [dll for dll in dll_names
                   if read_bytes(os.path.join(plugins_dir, dll)) !=
                   read_bytes(pjoin(pristine, "Assets/Plugins/" + dll))]
    a.eq("plugins.dll_bytes_unchanged", dll_changed, [])

    # Check other Assets/Plugins subdirectories: any other DLLs/asmdefs?
    all_dlls = [r for r in overlaid_files if r.endswith(".dll")]
    a.eq("plugins.total_dlls_in_assets", len(all_dlls), 24)
    asmdefs = [r for r in overlaid_files if r.endswith(".asmdef")]
    a.eq("plugins.no_asmdef", asmdefs, [])

    # ------------------------------------------------------------------
    # 5. MassageRoom.unity prune (independent reconstruction)
    # ------------------------------------------------------------------
    base_scene = read_text(pjoin(pristine, "Assets/Scenes/MassageRoom.unity"))
    new_scene = read_text(pjoin(overlaid, "Assets/Scenes/MassageRoom.unity"))
    a.eq("massage.sha256_patched", sha256_bytes(new_scene.encode("utf-8")),
         "21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c")
    a.eq("massage.bytes_patched", len(new_scene.encode("utf-8")), 873642)
    a.eq("massage.overlay_scene_equals_overlaid",
         read_bytes(pjoin(overlay, "Assets/Scenes/MassageRoom.unity")) == new_scene.encode("utf-8"), True)
    hb, base_docs = split_docs(base_scene)
    hn, new_docs = split_docs(new_scene)
    a.eq("massage.base_doc_count", len(base_docs), 1506)
    a.eq("massage.patched_doc_count", len(new_docs), 1501)
    a.eq("massage.header_identical", hb, hn)
    bmap = {doc_id: (cls, blk) for cls, doc_id, blk in base_docs}
    nmap = {doc_id: (cls, blk) for cls, doc_id, blk in new_docs}
    removed = sorted(set(bmap) - set(nmap))
    added = sorted(set(nmap) - set(bmap))
    a.eq("massage.removed_ids", removed, sorted(ORPHAN_IDS))
    a.eq("massage.added_ids", added, [])
    for comp_id in ORPHAN_IDS:
        cls, blk = bmap[comp_id]
        kind, token, go_id = ORPHAN_SPEC[comp_id]
        a.eq("massage.orphan_%d_class114" % comp_id, cls, 114)
        if kind == "guid":
            token_ok = ("m_Script: {fileID: 11500000, guid: %s, type: 3}" % token) in blk
        else:
            token_ok = "m_Script: {fileID: 0}" in blk
        a.check("massage.orphan_%d_script_token" % comp_id, token_ok, token)
        a.check("massage.orphan_%d_go_%d" % (comp_id, go_id),
                ("m_GameObject: {fileID: %d}\n" % go_id) in blk)
        keys = set(re.findall(r"(?m)^  (\w+):", blk))
        a.eq("massage.orphan_%d_keys_base_only" % comp_id, sorted(keys - BASE_MB_KEYS), [])
        # occurrences of {fileID: comp_id} in baseline = only its GO component line
        occ = re.findall(r"\{fileID: %d\}" % comp_id, base_scene)
        a.eq("massage.orphan_%d_ref_occurrences" % comp_id, len(occ), 1)
        a.check("massage.orphan_%d_ref_only_in_go" % comp_id,
                ("  - component: {fileID: %d}\n" % comp_id) in bmap[go_id][1])
    # Exact reconstruction: remove 5 doc blocks and 5 GO component lines.
    matches = list(re.finditer(r"(?m)^--- !u!(\d+) &(\d+)\n", base_scene))
    rebuilt_parts = [base_scene[:matches[0].start()]]
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(base_scene)
        doc_id = int(m.group(2))
        if doc_id in ORPHAN_IDS:
            continue
        blk = base_scene[m.start():end]
        if int(m.group(1)) == 1:
            for comp_id in ORPHAN_IDS:
                line = "  - component: {fileID: %d}\n" % comp_id
                if line in blk:
                    blk = blk.replace(line, "", 1)
        rebuilt_parts.append(blk)
    rebuilt = "".join(rebuilt_parts)
    a.check("massage.exact_reconstruction_from_pristine", rebuilt == new_scene,
            "rebuilt_sha=%s" % sha256_bytes(rebuilt.encode("utf-8")))
    # Changed blocks = exactly 5 GOs (component line removed)
    changed_docs = sorted(doc_id for doc_id in set(bmap) & set(nmap) if bmap[doc_id] != nmap[doc_id])
    a.eq("massage.changed_existing_docs", changed_docs, [71, 157, 268, 308, 330])
    for go_id in (71, 157, 268, 308, 330):
        old_blk = bmap[go_id][1]
        new_blk = nmap[go_id][1]
        removed_lines = [l for l in old_blk.split("\n") if l not in new_blk.split("\n")]
        a.eq("massage.go_%d_removed_one_component_line" % go_id, len(removed_lines), 1)
        a.check("massage.go_%d_removed_line_is_orphan" % go_id,
                any(("fileID: %d}" % cid) in removed_lines[0] for cid in ORPHAN_IDS))
        comps = [int(x) for x in re.findall(r"(?m)^  - component: \{fileID: (\d+)\}$", new_blk)]
        a.check("massage.go_%d_sibling_components_exist" % go_id,
                all(c in nmap for c in comps), comps)
        a.stats.setdefault("preserved_go_components", {})[str(go_id)] = [
            {"id": c, "class": nmap[c][0]} for c in comps]
    # No leftover tokens
    for token in ("dbbf95a7d8276e45c738f588a71798c2", "b59dea4edaf6998877c99268e575505e",
                  "m_Script: {fileID: 0}"):
        a.eq("massage.token_absent." + token[:12], token in new_scene, False)
    # Universe of local fileIDs must resolve in patched scene
    new_ids = set(nmap)
    dangling_massage = []
    for m in re.finditer(r"(?m)^.*\{fileID: (\d+)\}.*$", new_scene):
        line = m.group(0)
        if "guid:" in line:
            continue
        fid = int(m.group(1))
        if fid > 0 and fid not in new_ids:
            dangling_massage.append(fid)
    a.eq("massage.no_dangling_local_fileids", sorted(set(dangling_massage)), [])

    # ------------------------------------------------------------------
    # 6. All 9 scenes: build list, refs, m_Script breakdown
    # ------------------------------------------------------------------
    ebs = read_text(pjoin(overlaid, "ProjectSettings/EditorBuildSettings.asset"))
    a.check("scenes.editor_build_settings_unchanged",
            read_bytes(pjoin(pristine, "ProjectSettings/EditorBuildSettings.asset")) ==
            read_bytes(pjoin(overlaid, "ProjectSettings/EditorBuildSettings.asset")))
    entries = re.findall(
        r"(?m)^  - enabled: (\d)\n    path: (Assets/[^\n]+\.unity)\n    guid: ([0-9a-f]{32})$", ebs)
    a.eq("scenes.build_list_paths", [e[1] for e in entries], EXPECTED_SCENES)
    a.eq("scenes.build_list_all_enabled", [e[0] for e in entries], ["1"] * 9)
    for enabled, rel, guid in entries:
        meta = read_text(pjoin(overlaid, rel + ".meta"))
        m = re.search(r"^guid: ([0-9a-f]{32})$", meta, re.M)
        a.eq("scenes.build_list_guid." + rel, m.group(1) if m else None, guid)
    # other 8 scenes unchanged by overlay
    changed_scenes = [rel for rel in EXPECTED_SCENES
                      if read_bytes(pjoin(pristine, rel)) != read_bytes(pjoin(overlaid, rel))]
    a.eq("scenes.only_massage_room_changed", changed_scenes, ["Assets/Scenes/MassageRoom.unity"])
    all_unresolved = {}
    all_dangling = {}
    all_ms0 = {}
    script_refs = collections.Counter()
    script_ref_fileids = collections.defaultdict(set)
    scene_stats = {}
    for rel in EXPECTED_SCENES:
        text = read_text(pjoin(overlaid, rel))
        _, docs = split_docs(text)
        ids = {doc_id for _, doc_id, _ in docs}
        # local refs without guid
        dangling = sorted({
            int(m.group(1)) for m in re.finditer(r"\{fileID: (\d+)\}", text)
            if int(m.group(1)) > 0 and int(m.group(1)) not in ids
        })
        # remove external refs: check whether bare {fileID: N} only pattern? Unity local refs
        # appear as "{fileID: N}" without ", guid:"; regex above matches prefix of external too.
        # Recompute precisely: bare refs without guid or type suffix.
        bare = sorted({
            int(m.group(1)) for m in re.finditer(r"\{fileID: (\d+)\}", text)
            if int(m.group(1)) > 0 and int(m.group(1)) not in ids
        })
        # Filter: a bare match is external only if the full token has ", guid:" after it.
        dangling = []
        for m in re.finditer(r"\{fileID: (\d+)\}", text):
            fid = int(m.group(1))
            tail = text[m.end():m.end() + 30]
            if tail.startswith(", guid:"):
                continue
            if fid > 0 and fid not in ids:
                dangling.append(fid)
        dangling = sorted(set(dangling))
        if dangling:
            all_dangling[rel] = dangling
        guids = set(re.findall(r"guid: ([0-9a-f]{32})", text))
        unresolved = sorted(g for g in guids if g not in guid_map and g not in BUILTIN_GUIDS)
        if unresolved:
            all_unresolved[rel] = unresolved
        ms = re.findall(r"m_Script: \{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: (\d+)\}", text)
        ms0 = len(re.findall(r"m_Script: \{fileID: 0\}", text))
        if ms0:
            all_ms0[rel] = ms0
        ms_all_lines = len(re.findall(r"m_Script:", text))
        if ms_all_lines != len(ms) + ms0:
            all_ms0[rel + ":unparsed_m_Script_lines"] = ms_all_lines - len(ms) - ms0
        for fid, guid, typ in ms:
            script_refs[guid] += 1
            script_ref_fileids[guid].add((int(fid), int(typ)))
        # Every class-114 doc must carry a parseable m_Script reference.
        mb_docs = [blk for cls, _, blk in docs if cls == 114]
        bad_mb = [blk[:120] for blk in mb_docs
                  if not re.search(r"m_Script: \{fileID: -?\d+, guid: [0-9a-f]{32}, type: \d+\}", blk)]
        scene_stats[rel] = {
            "bytes": len(text.encode("utf-8")),
            "docs": len(docs),
            "m_Script_refs": len(ms),
            "monobehaviours": len(mb_docs),
            "bad_mb": len(bad_mb),
            "fileid0": ms0,
            "unresolved_guids": unresolved,
            "dangling_local_fileids": dangling,
        }
    a.stats["scenes"] = scene_stats
    a.eq("scenes.no_unresolved_guids", all_unresolved, {})
    a.eq("scenes.no_dangling_local_fileids", all_dangling, {})
    a.eq("scenes.no_scriptless_monobehaviours", all_ms0, {})
    total_refs = sum(script_refs.values())
    a.stats["script_refs_total"] = total_refs
    breakdown = {"cs": 0, "dll": 0, "missing": 0, "other": 0}
    by_target = []
    dll_targets = 0
    cs_targets = 0
    for guid, count in sorted(script_refs.items(), key=lambda kv: (-kv[1], kv[0])):
        target = guid_map.get(guid, [])
        t = target[0] if target else None
        if t is None:
            breakdown["missing"] += count
        elif t.endswith(".cs.meta"):
            breakdown["cs"] += count
            cs_targets += 1
            if any(fid != 11500000 for fid, _ in script_ref_fileids[guid]):
                breakdown["cs_unexpected_fileid"] = breakdown.get("cs_unexpected_fileid", 0) + 1
        elif t.endswith(".dll.meta"):
            breakdown["dll"] += count
            dll_targets += 1
        else:
            breakdown["other"] += count
        by_target.append({
            "guid": guid, "count": count, "target": t,
            "fileids": sorted([list(x) for x in script_ref_fileids[guid]])[:12],
            "fileid_count": len(script_ref_fileids[guid]),
        })
    a.stats["script_refs_breakdown"] = breakdown
    a.stats["scene_dll_target_count"] = dll_targets
    a.stats["scene_cs_target_count"] = cs_targets
    a.eq("scenes.script_refs_no_missing_target", breakdown["missing"], 0)
    a.eq("scenes.script_refs_no_other_target", breakdown["other"], 0)
    a.eq("scenes.script_refs_no_scriptless_mb", all_ms0, {})
    a.eq("scenes.all_monobehaviours_parseable", sum(s["bad_mb"] for s in scene_stats.values()), 0)
    a.eq("scenes.script_refs_total_actual", total_refs, 2682)
    a.eq("scenes.script_refs_cs_actual", breakdown["cs"], 504)
    a.eq("scenes.script_refs_dll_actual", breakdown["dll"], 2178)
    a.stats["script_refs_by_target"] = by_target
    # Independent count across scenes + prefabs + assets (context for owner README claim of 3339)
    extra_counts = {}
    for ext, label in ((".unity", "scenes"), (".prefab", "prefabs"), (".asset", "assets")):
        tot, dllc, csc = 0, 0, 0
        dll_guids = set()
        for d, _, fs in os.walk(os.path.join(overlaid, "Assets")):
            for f in fs:
                if not f.endswith(ext):
                    continue
                t = read_text(os.path.join(d, f))
                for fid, g, ty in re.findall(
                        r"m_Script: \{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: (\d+)\}", t):
                    tot += 1
                    tgt = (guid_map.get(g) or [""])[0]
                    if tgt.endswith(".dll.meta"):
                        dllc += 1
                        dll_guids.add(tgt)
                    elif tgt.endswith(".cs.meta"):
                        csc += 1
        extra_counts[label] = {"total": tot, "dll": dllc, "cs": csc, "dll_targets": len(dll_guids)}
    a.stats["m_script_refs_by_extension"] = extra_counts

    # ------------------------------------------------------------------
    # 7. ProjectSettings.asset reconstruction, structure, semantics
    # ------------------------------------------------------------------
    base_ps = read_text(pjoin(pristine, "ProjectSettings/ProjectSettings.asset"))
    new_ps = read_text(pjoin(overlaid, "ProjectSettings/ProjectSettings.asset"))
    a.eq("settings.sha256_patched", sha256_bytes(new_ps.encode("utf-8")),
         "6e780f85f24885454945b13e9a7acd4db6cd043e0fdaec5f5e8b4140ae8e4eca")
    a.eq("settings.bytes_patched", len(new_ps.encode("utf-8")), 20117)
    a.eq("settings.bytes_baseline", len(base_ps.encode("utf-8")), 19866)
    a.check("settings.overlay_settings_equals_overlaid",
            read_bytes(pjoin(overlay, "ProjectSettings/ProjectSettings.asset")) == new_ps.encode("utf-8"))
    rebuilt_ps = base_ps
    repl_bad = []
    for old, new in SETTINGS_REPLACEMENTS:
        cnt = rebuilt_ps.count(old)
        if cnt != 1:
            repl_bad.append((old, cnt))
        rebuilt_ps = rebuilt_ps.replace(old, new, 1)
    a.eq("settings.each_replacement_matches_once", repl_bad, [])
    a.eq("settings.reconstructed_from_17_replacements", rebuilt_ps, new_ps)
    a.eq("settings.replacement_count", len(SETTINGS_REPLACEMENTS), 17)
    # Minimal diff line count
    sm = difflib.SequenceMatcher(None, base_ps.splitlines(), new_ps.splitlines())
    added = removed = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        removed += i2 - i1
        added += j2 - j1
    a.stats["settings_diff_line_counts"] = {"+": added, "-": removed}
    a.stats["settings_diff_blocks"] = sum(1 for op in sm.get_opcodes() if op[0] != "equal")
    # Structural YAML sanity
    ok_b, err_b = structural_yaml_check(base_ps)
    ok_n, err_n = structural_yaml_check(new_ps)
    a.check("settings.baseline_structural_yaml", ok_b, err_b[:5])
    a.check("settings.patched_structural_yaml", ok_n, err_n[:5])
    base_data = yaml_structure_types(base_ps)
    new_data = yaml_structure_types(new_ps)
    if isinstance(base_data, dict) and "__error__" not in base_data and \
            isinstance(new_data, dict) and "__error__" not in new_data:
        a.check("settings.pyyaml_parse_ok", True, "PyYAML parsed both")
        fb = flatten(base_data)
        fn = flatten(new_data)
        # top-level PlayerSettings mapping
        changed_paths = []
        all_keys = set(fb) | set(fn)
        for k in sorted(all_keys, key=lambda x: tuple(str(y) for y in x)):
            if fb.get(k, "<absent>") != fn.get(k, "<absent>"):
                changed_paths.append((k, fb.get(k, "<absent>"), fn.get(k, "<absent>")))
        a.stats["settings_yaml_changed_paths"] = [
            {"path": list(k), "before": b, "after": c} for k, b, c in changed_paths]
        a.check("settings.pyyaml_changed_path_count", len(changed_paths) <= 25,
                "changed=%d" % len(changed_paths))
        # Semantic expectations (PyYAML coerces some Unity unquoted scalars: 15.0 -> float,
        # 1 -> int, empty -> None, 03000000 -> octal int; raw block checks below validate lexical form)
        ps_root = new_data.get("PlayerSettings", {})
        for spec, want in SETTINGS_EXPECTATIONS.items():
            if spec[0] == "top":
                got = ps_root.get(spec[1], "<absent>")
            else:
                sub = ps_root.get(spec[1], "<absent>")
                got = sub.get(spec[2], "<absent>") if isinstance(sub, dict) else "<absent>"
            ok = got == want
            if not ok and isinstance(want, str) and got is not None and not isinstance(got, (dict, list)):
                ok = str(got) == want
            if not ok and want == "" and got is None:
                ok = True
            a.eq("settings.value.%s" % ".".join(spec[1:]), ok, True)
        # graphics/tex arrays: lexical tokens must match exactly (Unity serializes hex byte blobs)
        raw_gfx = (block(new_ps, "m_BuildTargetGraphicsAPIs") or "")
        raw_tex = (block(new_ps, "m_BuildTargetDefaultTextureCompressionFormat") or "")
        a.check("settings.raw_gfx_iOSSupport", re.search(
            r"(?m)^  - m_BuildTarget: iOSSupport\n    m_APIs: 10000000\n    m_Automatic: 0$", raw_gfx) is not None,
            raw_gfx)
        a.check("settings.raw_tex_iOS_ASTC", re.search(
            r"(?m)^  - serializedVersion: 3\n    m_BuildTarget: iOS\n    m_Formats: 03000000$", raw_tex) is not None,
            raw_tex)
        a.eq("settings.m_BuildTargetGraphicsAPIs_len", len(ps_root.get("m_BuildTargetGraphicsAPIs") or []), 1)
        a.eq("settings.m_BuildTargetGraphicsAPIs_target",
             (ps_root.get("m_BuildTargetGraphicsAPIs") or [{}])[0].get("m_BuildTarget"), "iOSSupport")
        a.eq("settings.m_BuildTargetGraphicsAPIs_auto",
             (ps_root.get("m_BuildTargetGraphicsAPIs") or [{}])[0].get("m_Automatic"), 0)
        a.eq("settings.m_BuildTargetDefaultTextureCompressionFormat_len",
             len(ps_root.get("m_BuildTargetDefaultTextureCompressionFormat") or []), 1)
        tex0 = (ps_root.get("m_BuildTargetDefaultTextureCompressionFormat") or [{}])[0]
        a.eq("settings.m_BuildTargetDefaultTextureCompressionFormat_target", tex0.get("m_BuildTarget"), "iOS")
        a.eq("settings.m_BuildTargetDefaultTextureCompressionFormat_sv", tex0.get("serializedVersion"), 3)
        a.eq("settings.splash_background_color", ps_root.get("m_SplashScreenBackgroundColor"),
             {"r": 0.13725491, "g": 0.12156863, "b": 0.1254902, "a": 1})
        a.eq("settings.no_iOSXcodeBuildConfig_key", "iOSXcodeBuildConfig" in ps_root, False)
        a.eq("settings.no_graphicsJobs_key", "graphicsJobs" in ps_root, False)
    else:
        a.stats["settings_pyyaml"] = "PyYAML not available" if base_data is None else base_data
        # fallback regex scalar checks
        for key, want in [("iPhoneSdkVersion", "988"), ("appleEnableAutomaticSigning", "2"),
                          ("overrideDefaultApplicationIdentifier", "1"), ("uIRequiresFullScreen", "1")]:
            blk = block(new_ps, key) or ""
            a.eq("settings.scalar." + key, blk.strip().split(": ", 1)[-1], want)
    # Explicit scalar checks independent of PyYAML
    def scalar(text, key):
        blk = block(text, key)
        if blk is None:
            return None
        m = re.match(re.escape("  " + key + ":") + r" ?(.*)$", blk.split("\n", 1)[0])
        return m.group(1).strip() if m else None
    for key, want in [
        ("companyName", "Warumiyo"), ("productName", "The Taming Massage Parlor - Arin Demo"),
        ("bundleVersion", "1.0.0"), ("iPhoneSdkVersion", "988"),
        ("iOSTargetOSVersionString", "15.0"), ("targetDevice", "2"),
        ("defaultScreenOrientation", "4"), ("uIRequiresFullScreen", "1"),
        ("uIStatusBarHidden", "1"), ("appleEnableAutomaticSigning", "2"),
        ("m_ActiveColorSpace", "0"), ("stripEngineCode", "0"), ("allowUnsafeCode", "1"),
        ("usePlayerLog", "1"), ("activeInputHandler", "2"), ("apiCompatibilityLevel", "3"),
        ("scriptingRuntimeVersion", "1"), ("m_ShowUnitySplashScreen", "1"),
        ("m_ShowUnitySplashLogo", "1"), ("m_SplashScreenLogoStyle", "1"),
        ("overrideDefaultApplicationIdentifier", "1"), ("allowedAutorotateToPortrait", "0"),
        ("allowedAutorotateToPortraitUpsideDown", "0"),
        ("allowedAutorotateToLandscapeRight", "1"), ("allowedAutorotateToLandscapeLeft", "1"),
        ("appleDeveloperTeamID", ""),
    ]:
        a.eq("settings.scalar." + key, scalar(new_ps, key), want)
    # Baseline value evidence for changed keys
    a.stats["settings_baseline_values"] = {
        k: scalar(base_ps, k) for k in (
            "allowedAutorotateToPortrait", "allowedAutorotateToPortraitUpsideDown",
            "overrideDefaultApplicationIdentifier", "iPhoneSdkVersion", "iOSTargetOSVersionString",
            "uIRequiresFullScreen", "uIStatusBarHidden", "appleEnableAutomaticSigning",
            "m_BuildTargetGraphicsAPIs", "m_BuildTargetDefaultTextureCompressionFormat")}
    # ProjectVersion.txt
    pv = read_text(pjoin(overlaid, "ProjectSettings/ProjectVersion.txt"))
    a.eq("project_version.lines", pv.split("\n"),
         ["m_EditorVersion: 6000.0.85f1",
          "m_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)", ""])
    a.eq("project_version.overlay_equals_overlaid",
         read_bytes(pjoin(overlay, "ProjectSettings/ProjectVersion.txt")) == pv.encode("utf-8"), True)

    # ------------------------------------------------------------------
    # 8. Packages/manifest.json and original dependencies
    # ------------------------------------------------------------------
    base_mf = read_text(pjoin(pristine, "Packages/manifest.json"))
    new_mf = read_text(pjoin(overlaid, "Packages/manifest.json"))
    base_obj = json.loads(base_mf)
    new_obj = json.loads(new_mf)
    a.eq("manifest.baseline_dep_count", len(base_obj["dependencies"]), 31)
    a.eq("manifest.patched_dep_count", len(new_obj["dependencies"]), 34)
    a.eq("manifest.top_keys", list(new_obj.keys()), ["dependencies"])
    a.eq("manifest.added_modules", sorted(set(new_obj["dependencies"]) - set(base_obj["dependencies"])),
         sorted(MISSING_MODULES))
    a.eq("manifest.removed_modules", sorted(set(base_obj["dependencies"]) - set(new_obj["dependencies"])), [])
    a.eq("manifest.added_versions", {k: new_obj["dependencies"][k] for k in MISSING_MODULES},
         {k: "1.0.0" for k in MISSING_MODULES})
    a.check("manifest.only_com_unity_modules",
            all(k.startswith("com.unity.modules.") for k in new_obj["dependencies"]))
    a.check("manifest.all_1_0_0", all(v == "1.0.0" for v in new_obj["dependencies"].values()))
    a.eq("manifest.canonical_json", new_mf.rstrip("\n"),
         json.dumps(new_obj, indent=2, sort_keys=True))
    a.eq("manifest.sha256_patched", sha256_bytes(new_mf.encode("utf-8")),
         "64e079e1c60bba69b2fa253275818e18abdb1a55e9e494bfd31e08815f8dc822")
    # PerformanceTestRunInfo.json original dependency list
    ptri_path = pjoin(overlaid, "Assets/Resources/PerformanceTestRunInfo.json")
    ptri = json.loads(read_text(ptri_path))
    deps = ptri["Dependencies"]
    orig_mods = {d.split("@")[0]: d.split("@")[1] for d in deps if d.startswith("com.unity.modules.")}
    orig_nonmods = sorted(d for d in deps if not d.startswith("com.unity.modules."))
    a.eq("ptri.original_dep_count", len(deps), 67)
    a.eq("ptri.original_modules_count", len(orig_mods), 34)
    a.eq("ptri.original_nonmodule_count", len(orig_nonmods), 33)
    a.eq("ptri.original_modules_all_1_0_0", sorted(set(orig_mods.values())), ["1.0.0"])
    a.eq("manifest.matches_original_modules",
         new_obj["dependencies"], {k: "1.0.0" for k in orig_mods})
    a.eq("ptri.editor_version", ptri["Editor"]["Version"], "6000.0.85f1")
    a.eq("ptri.editor_changeset", ptri["Editor"]["Changeset"], "ee7790f1426a")
    a.eq("ptri.player_scripting_backend", ptri["Player"]["ScriptingBackend"], "IL2CPP")
    a.stats["original_nonmodule_deps"] = orig_nonmods
    a.eq("manifest.ptri_unchanged_by_overlay",
         read_bytes(ptri_path) == read_bytes(pjoin(pristine, "Assets/Resources/PerformanceTestRunInfo.json")), True)

    # Source-level package usage (compile surface vs runtime)
    using_counter = collections.Counter()
    cs_ref_plugin = collections.Counter()
    for rel in cs_files:
        text = read_text(pjoin(overlaid, rel))
        for ns in ("UnityEngine.UI", "TMPro", "UnityEngine.InputSystem", "UnityEngine.Rendering",
                   "UnityEngine.Rendering.Universal", "DG.Tweening", "Spine", "Unity.Collections",
                   "Unity.Burst", "Unity.Mathematics", "UnityEngine.EventSystems"):
            if re.search(r"(?m)^\s*using\s+" + re.escape(ns) + r"\b", text):
                using_counter[ns] += 1
    a.stats["cs_using_counts"] = dict(using_counter.most_common())
    # shader-ish assets
    shaders = [r for r in overlaid_files if r.endswith(".shader")]
    graphs = [r for r in overlaid_files if r.endswith((".shadergraph", ".shadersubgraph"))]
    a.eq("assets.shader_count", len(shaders), 59)
    a.eq("assets.shadergraph_count", len(graphs), 0)
    dummy_shaders = 0
    pkg_includes = []
    for rel in shaders:
        t = read_text(pjoin(overlaid, rel))
        if "DummyShaderTextExporter" in t or "DUMMY" in t or "Dummy" in t:
            dummy_shaders += 1
        for m in re.finditer(r"#include\s+\"Packages/([^\"]+)\"", t):
            pkg_includes.append((rel, m.group(1)))
    a.stats["dummy_shaders"] = dummy_shaders
    a.stats["shader_package_includes"] = pkg_includes[:20]
    a.eq("assets.shader_package_includes_count", len(pkg_includes), 0)

    # Validation markers (read-only re-implementation: hard markers / zero-byte / dummy shaders)
    marker_re = re.compile(r"/\*Error|\bError near IL_|\bStack underflow\b|\bvoid \w+\s*=")
    marker_files = []
    for rel in cs_files:
        t = read_text(pjoin(overlaid, rel))
        n = len(marker_re.findall(t))
        if n:
            marker_files.append((rel, n))
    a.stats["hard_marker_files"] = marker_files
    a.eq("upstream.hard_marker_files_count", len(marker_files), 6)
    a.eq("upstream.hard_marker_occurrences", sum(n for _, n in marker_files), 18)
    a.eq("upstream.dummy_shaders_count", dummy_shaders, 59)
    a.eq("upstream.massage_room_unresolved_guid_scripts",
         "dbbf95a7d8276e45c738f588a71798c2" in new_scene or
         "b59dea4edaf6998877c99268e575505e" in new_scene, False)

    # Dropped absent in overlaid
    present_dropped = [rel for rel in DROPPED_ABSENT if rel in set(overlaid_files)]
    a.eq("prepare.dropped_absent_in_overlaid", present_dropped, [])

    # ------------------------------------------------------------------
    # 9. Overlay governance: filenames, paths, text only
    # ------------------------------------------------------------------
    top_dirs = sorted(d for d in os.listdir(overlay) if os.path.isdir(os.path.join(overlay, d)))
    a.eq("overlay.top_dirs", top_dirs, ["Assets", "Packages", "ProjectSettings"])
    root_files = sorted(f for f in os.listdir(overlay) if os.path.isfile(os.path.join(overlay, f)))
    a.eq("overlay.root_files", root_files, ["README.md", "manifest.json"])
    non_utf8 = []
    for rel in overlay_tree:
        try:
            read_text(pjoin(overlay, rel))
        except Exception:
            non_utf8.append(rel)
    a.eq("overlay.all_text_utf8", non_utf8, [])


def render_markdown(result, args):
    lines = []
    lines.append("# tam04 independent audit (agent-17 helper)")
    lines.append("")
    lines.append("- overall: **%s** (%d checks, %d failures)" % (
        "PASS" if result["ok"] else "FAIL", len(result["checks"]), len(result["failures"])))
    lines.append("- pristine: `%s`" % args.pristine)
    lines.append("- overlay: `%s`" % args.overlay)
    lines.append("- overlaid: `%s`" % args.overlaid)
    if args.raw_zip:
        lines.append("- raw zip: `%s`" % args.raw_zip)
    lines.append("")
    if result["failures"]:
        lines.append("## Failures")
        for f in result["failures"]:
            lines.append("- **%s**: %s" % (f["check"], f["detail"]))
        lines.append("")
    lines.append("## Selected stats")
    lines.append("```json")
    lines.append(json.dumps(result["stats"], indent=1, sort_keys=True))
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--pristine", required=True)
    p.add_argument("--overlay", required=True)
    p.add_argument("--overlaid", required=True)
    p.add_argument("--raw-zip", default=None)
    p.add_argument("--json-out", default=None)
    p.add_argument("--md-out", default=None)
    args = p.parse_args(argv)
    a = Audit()
    try:
        audit(a, os.path.abspath(args.pristine), os.path.abspath(args.overlay),
              os.path.abspath(args.overlaid), os.path.abspath(args.raw_zip) if args.raw_zip else None)
    except Exception as exc:
        import traceback
        a.check("audit.exception", False, traceback.format_exc())
    result = {
        "ok": not a.failed(),
        "checks_total": len(a.checks),
        "failures": a.failed(),
        "stats": a.stats,
        "checks": a.checks,
    }
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(result, indent=2, sort_keys=True, default=str) + "\n")
    if args.md_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.md_out)), exist_ok=True)
        with open(args.md_out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(render_markdown(result, args) + "\n")
    for f in result["failures"]:
        print("FAIL: %s :: %s" % (f["check"], f["detail"]))
    print("audit_tam04: %s (%d checks, %d failures)" % (
        "PASS" if result["ok"] else "FAIL", len(a.checks), len(result["failures"])))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
