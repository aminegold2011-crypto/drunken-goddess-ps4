#!/usr/bin/env python3
"""Independent static verifier for the tam04 Taming Unity project repair overlay.

This is an independent re-implementation (agent-15 helper) of the tam04
acceptance checks. It does not import the owner's verify_project.py or the CI
validate_taming_project.py. Besides the ProjectSettings / manifest / plugin
meta / .cs.meta / scene-wiring invariants, it checks:

  * overlay manifest.json integrity (every file bytes/sha256/action, inventory,
    issue map TAM04-01..27, baseline metadata vs the actual baseline project),
  * README inventory claims vs the manifest/overlay,
  * orphan .cs.meta files (a .cs.meta whose .cs does not exist) -- this is what
    breaks when CI prepare_project.py drops the zero-byte
    _PrivateImplementationDetails_.cs (CI main >= 4fcdb10),
  * project-vs-baseline delta equals the overlay file set (no stray edits, no
    deletions),
  * non-scene Unity YAML asset GUID references.

Usage:
  verify_tam04_independent.py --project DIR [--baseline DIR] [--overlay DIR]
                              [--json-out FILE] [--ci-rev auto|8a37e22|4fcdb10]

Exit code 0 = every check passed, 1 = at least one failure.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys
import uuid

UNITY_VERSION = "6000.0.85f1"
UNITY_REVISION = "ee7790f1426a"
BUNDLE_ID = "com.warumiyo.tamingmassageparlor"
PRODUCT_NAME = "The Taming Massage Parlor - Arin Demo"
COMPANY_NAME = "Warumiyo"
VERSION = "1.0.0"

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
EXPECTED_MODULES = frozenset((
    "com.unity.modules.accessibility",
    "com.unity.modules.ai",
    "com.unity.modules.androidjni",
    "com.unity.modules.animation",
    "com.unity.modules.assetbundle",
    "com.unity.modules.audio",
    "com.unity.modules.cloth",
    "com.unity.modules.director",
    "com.unity.modules.hierarchycore",
    "com.unity.modules.imageconversion",
    "com.unity.modules.imgui",
    "com.unity.modules.jsonserialize",
    "com.unity.modules.particlesystem",
    "com.unity.modules.physics",
    "com.unity.modules.physics2d",
    "com.unity.modules.screencapture",
    "com.unity.modules.subsystems",
    "com.unity.modules.terrain",
    "com.unity.modules.terrainphysics",
    "com.unity.modules.tilemap",
    "com.unity.modules.ui",
    "com.unity.modules.uielements",
    "com.unity.modules.umbra",
    "com.unity.modules.unityanalytics",
    "com.unity.modules.unitywebrequest",
    "com.unity.modules.unitywebrequestassetbundle",
    "com.unity.modules.unitywebrequestaudio",
    "com.unity.modules.unitywebrequesttexture",
    "com.unity.modules.unitywebrequestwww",
    "com.unity.modules.vehicles",
    "com.unity.modules.video",
    "com.unity.modules.vr",
    "com.unity.modules.wind",
    "com.unity.modules.xr",
))
ADDED_MODULES = (
    "com.unity.modules.accessibility",
    "com.unity.modules.hierarchycore",
    "com.unity.modules.subsystems",
)
ALWAYS_DROPPED = (
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs.meta",
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs.meta",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
)
ZERO_BYTE_SCRIPT = "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs"
ZERO_BYTE_META = ZERO_BYTE_SCRIPT + ".meta"
PRESERVED_GO_COMPONENTS = {
    71: ("728", "435", "1106", "1107", "1109", "1110"),
    308: ("375",),
    157: ("813", "504", "1028"),
    268: ("922", "580", "1031"),
    330: ("979", "626", "1033"),
}
ORPHAN_COMPONENTS = (1108, 1388, 1209, 1333, 1412)
SIBLING_COMPONENTS = (1106, 1107, 1109, 1110, 375, 504, 1028, 580, 1031, 626, 1033)
ORPHAN_GUIDS = (
    "dbbf95a7d8276e45c738f588a71798c2",
    "b59dea4edaf6998877c99268e575505e",
)
BUILTIN_GUIDS = {
    "0000000000000000e000000000000000",
    "0000000000000000f000000000000000",
}
TEXT_YAML_EXTS = {
    ".prefab", ".asset", ".mat", ".controller", ".anim", ".overridecontroller",
    ".playable", ".mixer", ".mask", ".physicmaterial", ".physicsmaterial2d",
    ".guiskin", ".fontsettings", ".spriteatlas", ".shadervariants", ".lighting",
    ".flare", ".brush", ".terrainlayer", ".signal", ".preset", ".rendertexture",
    ".cubemap", ".giparams", ".lightmapParams", ".vfx",
}
ISSUE_IDS = tuple("TAM04-%02d" % i for i in range(1, 28))


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def read_text(path):
    return read_bytes(path).decode("utf-8", errors="replace")


def script_guid(assembly, namespace, type_name):
    """Unity MonoScript GUID formula used by AssetRipper: Guid(md5(seed)), seed = assembly+namespace+type."""
    digest = bytearray(hashlib.md5((assembly + namespace + type_name).encode("utf-8")).digest())
    digest[0:4] = digest[0:4][::-1]
    digest[4:6] = digest[4:6][::-1]
    digest[6:8] = digest[6:8][::-1]
    return digest.hex()


def assembly_guid(name):
    """Plugin .dll.meta GUID formula: .NET Guid(md5(assemblyName))."""
    return uuid.UUID(bytes_le=hashlib.md5(name.encode("utf-8")).digest()).hex


def strip_csharp_noise(text):
    """Replace comments and string/char literals with spaces (preserve newlines)."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            j = text.find("\n", i)
            if j == -1:
                break
            i = j
        elif c == "/" and nxt == "*":
            j = text.find("*/", i + 2)
            if j == -1:
                break
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j + 2]))
            i = j + 2
        elif c == "@" and nxt == '"':
            j = i + 2
            while j < n:
                if text[j] == '"':
                    if j + 1 < n and text[j + 1] == '"':
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            out.append(" ")
            i = j
        elif c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                if text[j] == "\n":
                    break
                j += 1
            out.append(" ")
            i = j
        elif c == "'":
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == "'":
                    j += 1
                    break
                if text[j] == "\n":
                    break
                j += 1
            out.append(" ")
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def parse_cs_namespace_type(text, stem):
    """Return (namespace, type_name) for a C# file; zero-byte uses file stem as type token."""
    if not text.strip():
        return "", stem
    clean = strip_csharp_noise(text)
    ns_match = re.search(r"\bnamespace\s+([A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)*)", clean)
    namespace = re.sub(r"\s+", "", ns_match.group(1)) if ns_match else ""
    type_match = re.search(
        r"\b(?:class|struct|enum|interface|record(?:\s+(?:class|struct))?)\s+([A-Za-z_]\w*)",
        clean,
    )
    if not type_match:
        return namespace, None
    return namespace, type_match.group(1)


def classify_assembly(rel):
    if rel.startswith("Assets/Plugins/Assembly-CSharp-firstpass/"):
        return "Assembly-CSharp-firstpass"
    if rel.startswith("Assets/Editor/"):
        return "Assembly-CSharp-Editor"
    return "Assembly-CSharp"


def walk_files(base, suffixes=None):
    out = []
    for root, dirs, files in os.walk(base):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(root, name)
            if suffixes is None or name.lower().endswith(suffixes):
                out.append(path)
    return out


def relpath_posix(path, start):
    return os.path.relpath(path, start).replace(os.sep, "/")


def parse_project_settings(text):
    fields = {}
    current = None
    for line in text.split("\n"):
        m = re.match(r"^  ([A-Za-z_]\w*):(?:\s*(.*))?$", line)
        if m and not line.startswith("   "):
            current = m.group(1)
            fields[current] = {"first": (m.group(2) or "").strip(), "lines": []}
            continue
        if current is not None:
            fields[current]["lines"].append(line)
    return fields


def ps_scalar(fields, key):
    entry = fields.get(key)
    if entry is None:
        return None
    if entry["first"]:
        return entry["first"]
    for line in entry["lines"]:
        stripped = line.strip()
        if stripped:
            return stripped
    return ""


def ps_block(fields, key):
    entry = fields.get(key)
    if entry is None:
        return ""
    parts = []
    if entry["first"]:
        parts.append("  " + key + ": " + entry["first"])
    for line in entry["lines"]:
        if line.startswith("  ") or line.startswith("    "):
            parts.append(line)
    return "\n".join(parts).rstrip("\n")


def ps_map_entry(fields, key, child):
    entry = fields.get(key)
    if entry is None:
        return None
    for line in entry["lines"]:
        m = re.match(r"^    " + re.escape(child) + r":\s*(.*)$", line)
        if m:
            return m.group(1).strip()
    return None


def parse_scene_docs(text):
    matches = list(re.finditer(r"(?m)^--- !u!(\d+) &(-?\d+)(?: stripped)?\n", text))
    docs = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        docs.append((int(m.group(1)), int(m.group(2)), text[m.start():end]))
    header = text[:matches[0].start()] if matches else text
    return header, docs


class Audit:
    def __init__(self, project, baseline=None, overlay=None, ci_rev="auto"):
        self.project = os.path.abspath(project)
        self.baseline = os.path.abspath(baseline) if baseline else None
        self.overlay = os.path.abspath(overlay) if overlay else None
        self.ci_rev = ci_rev
        self.checks = []
        self.failures = []
        self.stats = {}
        self.notes = []

    def check(self, name, condition, detail=""):
        ok = bool(condition)
        self.checks.append({"check": name, "ok": ok, "detail": str(detail)[:1000]})
        if not ok:
            self.failures.append(name + (": " + str(detail)[:500] if detail != "" else ""))
        return ok

    def path(self, rel, root=None):
        base = self.project if root is None else root
        return os.path.join(base, *rel.split("/"))

    def exists(self, rel, root=None):
        return os.path.exists(self.path(rel, root))

    def read(self, rel, root=None):
        return read_text(self.path(rel, root))

    # ------------------------------------------------------------------ run
    def run(self):
        self.check_project_version()
        self.check_project_settings()
        self.check_iosbuild_contract()
        self.check_manifest()
        self.check_plugins()
        self.collect_metas()
        self.check_scripts_and_metas()
        self.check_scenes()
        self.check_nonscene_yaml()
        self.check_dropped()
        self.check_overlay_and_delta()
        self.stats["check_count"] = len(self.checks)
        self.stats["failure_count"] = len(self.failures)
        return not self.failures

    # ---------------------------------------------------------------- basics
    def check_project_version(self):
        rel = "ProjectSettings/ProjectVersion.txt"
        if not self.exists(rel):
            self.check("projectVersion.exists", False, rel)
            return
        raw = self.read(rel)
        self.check("projectVersion.no_cr", "\r" not in raw)
        lines = [line for line in raw.replace("\r\n", "\n").split("\n") if line]
        expected = [
            "m_EditorVersion: " + UNITY_VERSION,
            "m_EditorVersionWithRevision: %s (%s)" % (UNITY_VERSION, UNITY_REVISION),
        ]
        self.check("projectVersion.exact_lines", lines == expected, repr(lines))
        self.stats["project_version_lines"] = lines

    def check_project_settings(self):
        rel = "ProjectSettings/ProjectSettings.asset"
        if not self.exists(rel):
            self.check("settings.exists", False, rel)
            return
        raw = self.read(rel)
        self.stats["project_settings_sha256"] = sha256_bytes(raw.encode("utf-8"))
        self.stats["project_settings_bytes"] = len(raw.encode("utf-8"))
        self.check("settings.no_cr", "\r" not in raw)
        fields = parse_project_settings(raw)
        expected_scalars = {
            "companyName": COMPANY_NAME,
            "productName": PRODUCT_NAME,
            "bundleVersion": VERSION,
            "overrideDefaultApplicationIdentifier": "1",
            "iPhoneSdkVersion": "988",
            "iOSTargetOSVersionString": "15.0",
            "targetDevice": "2",
            "defaultScreenOrientation": "4",
            "allowedAutorotateToPortrait": "0",
            "allowedAutorotateToPortraitUpsideDown": "0",
            "allowedAutorotateToLandscapeRight": "1",
            "allowedAutorotateToLandscapeLeft": "1",
            "uIRequiresFullScreen": "1",
            "uIStatusBarHidden": "1",
            "appleEnableAutomaticSigning": "2",
            "appleDeveloperTeamID": "",
            "m_ActiveColorSpace": "0",
            "scriptingRuntimeVersion": "1",
            "stripEngineCode": "0",
            "allowUnsafeCode": "1",
            "usePlayerLog": "1",
            "activeInputHandler": "2",
            "apiCompatibilityLevel": "3",
            "m_ShowUnitySplashScreen": "1",
            "m_ShowUnitySplashLogo": "1",
            "m_SplashScreenLogoStyle": "1",
            "m_SplashScreenBackgroundColor": "{r: 0.13725491, g: 0.12156863, b: 0.1254902, a: 1}",
        }
        for key, want in sorted(expected_scalars.items()):
            got = ps_scalar(fields, key)
            self.check("settings." + key, got == want, "got %r want %r" % (got, want))
        expected_maps = {
            ("applicationIdentifier", "iPhone"): BUNDLE_ID,
            ("buildNumber", "iPhone"): "1",
            ("scriptingBackend", "iPhone"): "1",
            ("platformArchitecture", "iPhone"): "1",
            ("il2cppCompilerConfiguration", "iPhone"): "1",
            ("managedStrippingLevel", "iPhone"): "0",
            ("apiCompatibilityLevelPerPlatform", "iPhone"): "3",
        }
        for (key, child), want in sorted(expected_maps.items()):
            got = ps_map_entry(fields, key, child)
            self.check("settings.%s.%s" % (key, child), got == want, "got %r want %r" % (got, want))
        gfx = ps_block(fields, "m_BuildTargetGraphicsAPIs")
        self.check(
            "settings.BuildTargetGraphicsAPIs.iOSSupport_Metal",
            re.search(r"(?m)^  - m_BuildTarget: iOSSupport\n    m_APIs: 10000000\n    m_Automatic: 0$", gfx) is not None,
            gfx.replace("\n", " | "),
        )
        tex = ps_block(fields, "m_BuildTargetDefaultTextureCompressionFormat")
        self.check(
            "settings.BuildTargetDefaultTextureCompressionFormat.iOS_ASTC",
            re.search(r"(?m)^  - serializedVersion: 3\n    m_BuildTarget: iOS\n    m_Formats: 03000000$", tex) is not None,
            tex.replace("\n", " | "),
        )
        self.check(
            "settings.no_unpatched_placeholders",
            "  applicationIdentifier: {}\n" not in raw
            and "  buildNumber: {}\n" not in raw
            and "  scriptingBackend: {}\n" not in raw
            and "  platformArchitecture: {}\n" not in raw
            and "  il2cppCompilerConfiguration: {}\n" not in raw
            and "  managedStrippingLevel: {}\n" not in raw
            and "  apiCompatibilityLevelPerPlatform: {}\n" not in raw
            and "  m_BuildTargetGraphicsAPIs: []\n" not in raw
            and "  m_BuildTargetDefaultTextureCompressionFormat: []\n" not in raw,
        )

    def check_iosbuild_contract(self):
        rel = "Assets/Editor/iOSBuild.cs"
        if not self.exists(rel):
            self.check("iosBuild.exists", False, rel)
            return
        src = self.read(rel)
        self.stats["iosbuild_sha256"] = sha256_bytes(src.encode("utf-8"))
        constants = {
            "DefaultBundleId": BUNDLE_ID,
            "DefaultVersion": VERSION,
            "DefaultBuildNumber": "1",
            "DefaultTargetOs": "15.0",
            "DefaultProductName": PRODUCT_NAME,
            "DefaultCompanyName": COMPANY_NAME,
        }
        for name, want in sorted(constants.items()):
            m = re.search(r"const\s+string\s+" + name + r"\s*=\s*\"([^\"]*)\"", src)
            self.check("iosBuild.const." + name, m is not None and m.group(1) == want,
                       "got %r want %r" % (m.group(1) if m else None, want))
        literals = (
            "iOSSdkVersion.DeviceSDK",
            "iOSTargetDevice.iPhoneAndiPad",
            "ScriptingImplementation.IL2CPP",
            "Il2CppCompilerConfiguration.Release",
            "ManagedStrippingLevel.Disabled",
            "ApiCompatibilityLevel.NET_Unity_4_8",
            "ColorSpace.Gamma",
            "GraphicsDeviceType.Metal",
            "UnityLogoStyle.LightOnDark",
            "XcodeBuildConfig.Release",
            "ValidateBuildScenes",
            "ExpectedSceneCount = 9",
            "PlayerSettings.iOS.appleEnableAutomaticSigning = false",
            "PlayerSettings.SetArchitecture(NamedBuildTarget.iOS, 1)",
            "PlayerSettings.SetGraphicsAPIs(BuildTarget.iOS, new[] { GraphicsDeviceType.Metal })",
        )
        missing = [lit for lit in literals if lit not in src]
        self.check("iosBuild.contract_literals", not missing, repr(missing))

    def check_manifest(self):
        rel = "Packages/manifest.json"
        if not self.exists(rel):
            self.check("manifest.exists", False, rel)
            return
        raw = self.read(rel)
        self.stats["manifest_sha256"] = sha256_bytes(raw.encode("utf-8"))
        try:
            obj = json.loads(raw)
        except Exception as exc:
            self.check("manifest.valid_json", False, str(exc))
            return
        self.check("manifest.valid_json", True)
        self.check("manifest.top_level_keys", list(obj.keys()) == ["dependencies"], repr(list(obj.keys())))
        deps = obj.get("dependencies", {})
        self.check("manifest.dependencies_dict", isinstance(deps, dict), type(deps).__name__)
        if not isinstance(deps, dict):
            return
        self.stats["manifest_dependency_count"] = len(deps)
        self.check("manifest.exact_module_set", set(deps) == EXPECTED_MODULES,
                   "missing=%r extra=%r" % (sorted(EXPECTED_MODULES - set(deps)), sorted(set(deps) - EXPECTED_MODULES)))
        non_modules = sorted(k for k in deps if not k.startswith("com.unity.modules."))
        self.check("manifest.no_non_module_packages", not non_modules, repr(non_modules))
        bad_versions = sorted(k for k, v in deps.items() if v != "1.0.0")
        self.check("manifest.versions_1_0_0", not bad_versions, repr(bad_versions))
        canonical = json.dumps(obj, indent=2, sort_keys=True)
        self.check("manifest.canonical_json", raw.rstrip("\n") == canonical)
        self.check("packages_lock.absent_or_ok", not self.exists("Packages/packages-lock.json"))
        if self.baseline:
            base_manifest = json.loads(self.read("Packages/manifest.json", root=self.baseline))
            base_deps = base_manifest.get("dependencies", {})
            self.stats["baseline_manifest_dependency_count"] = len(base_deps)
            added = sorted(set(deps) - set(base_deps))
            removed = sorted(set(base_deps) - set(deps))
            self.check("manifest.baseline_diff_exact_added_modules", added == sorted(ADDED_MODULES),
                       "added=%r" % (added,))
            self.check("manifest.baseline_diff_no_removed", not removed, "removed=%r" % (removed,))
            changed = sorted(k for k in set(deps) & set(base_deps) if deps[k] != base_deps[k])
            self.check("manifest.baseline_diff_no_version_changes", not changed, repr(changed))

    def check_plugins(self):
        plugins = self.path("Assets/Plugins")
        if not os.path.isdir(plugins):
            self.check("plugins.dir_exists", False, plugins)
            return
        dlls = []
        metas = []
        for root, dirs, files in os.walk(plugins):
            dirs.sort()
            for name in sorted(files):
                p = os.path.join(root, name)
                rel = relpath_posix(p, self.project)
                if name.lower().endswith(".dll"):
                    dlls.append((rel, p))
                elif name.lower().endswith(".dll.meta"):
                    metas.append((rel, p))
        self.stats["plugin_dll_count"] = len(dlls)
        self.stats["plugin_meta_count"] = len(metas)
        self.check("plugins.dll_count_24", len(dlls) == 24, len(dlls))
        self.check("plugins.meta_count_24", len(metas) == 24, len(metas))
        dll_names = {rel: os.path.basename(rel)[:-4] for rel, _p in dlls}
        bad_guid = []
        disabled_editor = []
        any_disabled = []
        missing_meta = []
        meta_guids = {}
        for rel, p in dlls:
            mp = p + ".meta"
            if not os.path.isfile(mp):
                missing_meta.append(rel)
                continue
            text = read_text(mp)
            m = re.search(r"(?m)^guid: ([0-9a-f]{32})$", text)
            want = assembly_guid(dll_names[rel])
            if not m or m.group(1) != want:
                bad_guid.append((rel, m.group(1) if m else None, want))
            if m:
                meta_guids[m.group(1)] = rel
            if re.search(r"\r?\n    Editor:\r?\n      enabled: 0\r?\n", text):
                disabled_editor.append(rel)
            em = re.search(r"\r?\n    Editor:\r?\n      enabled: (\d)\r?\n", text)
            if not em or em.group(1) != "1":
                disabled_editor.append(rel)
            am = re.search(r"\r?\n    Any:\r?\n      enabled: (\d)\r?\n", text)
            if not am or am.group(1) != "1":
                any_disabled.append(rel)
            self.check("plugins.no_cr." + os.path.basename(rel), "\r" not in text) if "\r" in text else None
        self.check("plugins.all_dlls_have_meta", not missing_meta, repr(missing_meta))
        self.check("plugins.guid_formula_md5_assembly", not bad_guid, repr(bad_guid[:5]))
        self.check("plugins.editor_enabled", not disabled_editor, repr(disabled_editor[:8]))
        self.check("plugins.any_enabled", not any_disabled, repr(any_disabled[:8]))
        meta_rels = {rel for rel, _p in metas}
        expected_meta_rels = {rel + ".meta" for rel, _p in dlls}
        self.check("plugins.no_orphan_dll_meta", meta_rels == expected_meta_rels,
                   "orphan=%r missing=%r" % (sorted(meta_rels - expected_meta_rels), sorted(expected_meta_rels - meta_rels)))
        self.stats["plugin_dll_names"] = sorted(os.path.basename(r) for r in dll_names)
        if self.baseline:
            same = sum(
                1 for rel, p in metas
                if os.path.isfile(self.path(rel, self.baseline)) and read_bytes(p) == read_bytes(self.path(rel, self.baseline))
            )
            self.stats["plugin_metas_byte_identical_to_baseline"] = same
            self.notes.append("plugin .dll.meta byte-identical to prepared baseline: %d/24" % same)

    def collect_metas(self):
        self.meta_guids = collections.defaultdict(list)
        self.all_metas = 0
        for path in walk_files(self.path("Assets"), (".meta",)):
            text = read_text(path)
            m = re.search(r"(?m)^guid: ([0-9a-f]{32})\r?$", text)
            if m:
                rel = relpath_posix(path, self.project)
                self.meta_guids[m.group(1)].append(rel)
                self.all_metas += 1
        self.stats["meta_files_with_guid"] = self.all_metas
        self.stats["distinct_meta_guids"] = len(self.meta_guids)
        dups = {g: rels for g, rels in self.meta_guids.items() if len(rels) > 1}
        self.check("metas.no_duplicate_guid", not dups,
                   repr([(g, rels[:3]) for g, rels in list(dups.items())[:5]]))

    def check_scripts_and_metas(self):
        cs_paths = walk_files(self.path("Assets"), (".cs",))
        cs_rels = sorted(relpath_posix(p, self.project) for p in cs_paths)
        self.stats["cs_files"] = len(cs_rels)
        cs_set = set(cs_rels)
        meta_cs_rels = sorted(
            relpath_posix(p, self.project)[:-5]
            for p in walk_files(self.path("Assets"), (".cs.meta",))
        )
        meta_cs_set = set(meta_cs_rels)
        missing = sorted(rel for rel in cs_rels if rel not in meta_cs_set)
        # orphan .cs.meta = meta without .cs (e.g. _PrivateImplementationDetails_.cs.meta on CI >= 4fcdb10)
        orphan_metas = sorted(rel for rel in meta_cs_rels if rel not in cs_set)
        self.stats["cs_meta_count"] = len(meta_cs_rels)
        self.stats["missing_cs_meta"] = missing
        self.stats["orphan_cs_meta"] = orphan_metas
        self.check("scripts.all_cs_have_meta", not missing, repr(missing[:10]))
        self.check("scripts.no_orphan_cs_meta", not orphan_metas, repr(orphan_metas[:10]))

        wrong = []
        shape_bad = []
        time_created = collections.Counter()
        zero_byte = []
        for rel in cs_rels:
            if rel not in cs_set:
                continue
            source = read_text(self.path(rel))
            meta_path = self.path(rel + ".meta")
            if not os.path.isfile(meta_path):
                continue
            meta_text = read_text(meta_path)
            m = re.search(r"(?m)^guid: ([0-9a-f]{32})$", meta_text)
            if not m:
                wrong.append((rel, "meta has no LF guid line"))
                continue
            namespace, type_name = parse_cs_namespace_type(source, os.path.splitext(os.path.basename(rel))[0])
            if type_name is None:
                wrong.append((rel, "non-empty script without type declaration"))
                continue
            want = script_guid(classify_assembly(rel), namespace, type_name)
            if m.group(1) != want:
                wrong.append((rel, "guid %s != expected %s" % (m.group(1), want)))
            if not source.strip():
                zero_byte.append(rel)
            tc = re.search(r"(?m)^timeCreated: (\d+)$", meta_text)
            if tc:
                time_created[int(tc.group(1))] += 1
            if ("fileFormatVersion: 2\n" not in meta_text
                    or "\nMonoImporter:\n  serializedVersion: 2\n" not in meta_text
                    or re.search(r"\n  executionOrder: -?\d+\n", meta_text) is None
                    or "\n  icon: {fileID: 0}\n" not in meta_text
                    or "\n  assetBundleVariant:\n" not in meta_text
                    or "\r" in meta_text):
                shape_bad.append(rel)
        self.stats["zero_byte_cs"] = zero_byte
        self.stats["cs_meta_time_created"] = sorted(time_created)
        self.check("scripts.meta_guid_formula_assembly_namespace_type", not wrong, repr(wrong[:8]))
        self.check("scripts.meta_format_uniform", not shape_bad, repr(shape_bad[:8]))
        self.check("scripts.meta_timeCreated_uniform", len(time_created) <= 1, repr(time_created.most_common(4)))
        self.check("scripts.zero_byte_meta_consistent",
                   all(os.path.isfile(self.path(rel + ".meta")) for rel in zero_byte),
                   repr(zero_byte))

        # Assembly split.
        split = collections.Counter(classify_assembly(rel) for rel in cs_rels)
        self.stats["cs_split"] = dict(split)
        self.stats["cs_meta_wrong_count"] = len(wrong)

        # Cross-check every pre-existing baseline .cs.meta formula (proves the formula on 329 metas).
        if self.baseline:
            base_checked = 0
            base_bad = []
            for base_cs in walk_files(self.path("Assets", self.baseline), (".cs",)):
                rel = relpath_posix(base_cs, self.baseline)
                meta_path = self.path(rel + ".meta", self.baseline)
                if not os.path.isfile(meta_path):
                    continue
                meta_text = read_text(meta_path)
                m = re.search(r"(?m)^guid: ([0-9a-f]{32})\r?$", meta_text)
                if not m:
                    continue
                src = read_text(base_cs)
                ns, tn = parse_cs_namespace_type(src, os.path.splitext(os.path.basename(rel))[0])
                if tn is None:
                    base_bad.append((rel, "no-type"))
                    continue
                want = script_guid(classify_assembly(rel), ns, tn)
                if m.group(1) != want:
                    base_bad.append((rel, m.group(1), want))
                base_checked += 1
            self.stats["baseline_existing_cs_meta_formula_checked"] = base_checked
            self.check("scripts.baseline_existing_meta_formula_329", base_checked == 329 and not base_bad,
                       "checked=%d bad=%r" % (base_checked, base_bad[:5]))
            base_missing = []
            for base_cs in walk_files(self.path("Assets", self.baseline), (".cs",)):
                rel = relpath_posix(base_cs, self.baseline)
                if not os.path.isfile(self.path(rel + ".meta", self.baseline)):
                    base_missing.append(rel)
            self.stats["baseline_missing_cs_meta"] = sorted(base_missing)
            # Baseline computed breakdown for manifest TAM04-19 consistency checks.
            bsplit = collections.Counter(classify_assembly(r) for r in base_missing)
            self.stats["baseline_missing_cs_meta_split"] = dict(bsplit)

    def check_scenes(self):
        ebs_rel = "ProjectSettings/EditorBuildSettings.asset"
        if not self.exists(ebs_rel):
            self.check("buildList.exists", False, ebs_rel)
            return
        ebs_text = self.read(ebs_rel)
        self.stats["editor_build_settings_sha256"] = sha256_bytes(ebs_text.encode("utf-8"))
        entries = re.findall(
            r"(?m)^  - enabled: (\d)\n    path: (Assets/[^\n]+\.unity)\n    guid: ([0-9a-f]{32})$",
            ebs_text,
        )
        paths = tuple(e[1] for e in entries)
        self.check("buildList.exact_paths_order", paths == EXPECTED_SCENES, repr(paths))
        self.check("buildList.all_enabled", bool(entries) and all(e[0] == "1" for e in entries),
                   repr([e[0] for e in entries]))
        for enabled, rel, guid in entries:
            if not self.exists(rel):
                self.check("buildList.scene_exists." + rel, False)
                continue
            meta_path = self.path(rel + ".meta")
            if not os.path.isfile(meta_path):
                self.check("buildList.scene_meta_exists." + rel, False)
                continue
            m = re.search(r"(?m)^guid: ([0-9a-f]{32})\r?$", read_text(meta_path))
            self.check("buildList.guid_matches_meta." + rel, m is not None and m.group(1) == guid,
                       "%r vs %s" % (m.group(1) if m else None, guid))
        unity_files = sorted(relpath_posix(p, self.project) for p in walk_files(self.path("Assets"), (".unity",)))
        self.stats["unity_scene_files"] = len(unity_files)
        self.check("buildList.all_unity_files_listed", set(unity_files) == set(EXPECTED_SCENES),
                   "unlisted=%r missing=%r" % (sorted(set(unity_files) - set(EXPECTED_SCENES)),
                                               sorted(set(EXPECTED_SCENES) - set(unity_files))))

        available = set(self.meta_guids) | BUILTIN_GUIDS
        scene_stats = {}
        all_unresolved = {}
        all_scriptless = {}
        all_dangling = {}
        all_dup_docs = {}
        all_bad_mscript = {}
        for rel in EXPECTED_SCENES:
            path = self.path(rel)
            if not os.path.isfile(path):
                continue
            text = read_text(path)
            _header, docs = parse_scene_docs(text)
            ids = [d[1] for d in docs]
            counts = collections.Counter(ids)
            dups = sorted(i for i, n in counts.items() if n > 1)
            if dups:
                all_dup_docs[rel] = dups
            doc_ids = set(ids)
            local_refs = {int(x) for x in re.findall(r"\{fileID: (\d+)\}", text)}
            dangling = sorted(r for r in local_refs if r > 0 and r not in doc_ids)
            if dangling:
                all_dangling[rel] = dangling
            guids = set(re.findall(r"guid: ([0-9a-f]{32})", text))
            unresolved = sorted(g for g in guids if g not in available)
            if unresolved:
                all_unresolved[rel] = unresolved
            scriptless = text.count("m_Script: {fileID: 0}")
            if scriptless:
                all_scriptless[rel] = scriptless
            bad_mscript = []
            for m in re.finditer(r"(?m)^  m_Script: (\{[^\n]+\})$", text):
                ref = m.group(1)
                if re.fullmatch(r"\{fileID: 0\}", ref):
                    continue  # counted as scriptless above
                if re.fullmatch(r"\{fileID: \d+\}", ref):
                    if int(re.search(r"\d+", ref).group(0)) not in doc_ids:
                        bad_mscript.append(ref)
                    continue
                gm = re.fullmatch(r"\{fileID: -?\d+, guid: ([0-9a-f]{32}), type: \d+\}", ref)
                if not gm or gm.group(1) not in available:
                    bad_mscript.append(ref)
            if bad_mscript:
                all_bad_mscript[rel] = bad_mscript[:5]
            scene_stats[rel] = {
                "bytes": len(text.encode("utf-8")),
                "sha256": sha256_bytes(text.encode("utf-8")),
                "docs": len(docs),
                "m_Script_lines": len(re.findall(r"(?m)^  m_Script:", text)),
                "unresolved_guids": unresolved,
                "scriptless_mb": scriptless,
                "dangling_local_fileids": dangling,
                "duplicate_doc_ids": dups,
                "bad_mscript_refs": bad_mscript[:5],
            }
        self.stats["scenes"] = scene_stats
        self.check("scenes.no_duplicate_doc_ids", not all_dup_docs, repr(all_dup_docs))
        self.check("scenes.no_unresolved_guids", not all_unresolved, repr(all_unresolved))
        self.check("scenes.no_scriptless_monobehaviours", not all_scriptless, repr(all_scriptless))
        self.check("scenes.no_dangling_local_fileids", not all_dangling, repr(all_dangling))
        self.check("scenes.all_mscript_refs_resolve", not all_bad_mscript, repr(all_bad_mscript))

        rel = "Assets/Scenes/MassageRoom.unity"
        if not self.exists(rel):
            self.check("massageRoom.exists", False)
            return
        text = self.read(rel)
        _header, docs = parse_scene_docs(text)
        blocks = {doc_id: (cls, blk) for cls, doc_id, blk in docs}
        self.stats["massage_room_sha256"] = sha256_bytes(text.encode("utf-8"))
        self.stats["massage_room_bytes"] = len(text.encode("utf-8"))
        self.stats["massage_room_docs"] = len(docs)
        self.check("massageRoom.doc_count_1501", len(docs) == 1501, len(docs))
        for comp in ORPHAN_COMPONENTS:
            self.check("massageRoom.orphan_doc_absent.%d" % comp, comp not in blocks)
            self.check("massageRoom.orphan_ref_absent.%d" % comp, ("{fileID: %d}" % comp) not in text)
        for guid in ORPHAN_GUIDS:
            self.check("massageRoom.orphan_guid_absent." + guid, guid not in text)
        for go_id, comps in sorted(PRESERVED_GO_COMPONENTS.items()):
            if go_id not in blocks:
                self.check("massageRoom.go_%d_present" % go_id, False)
                continue
            cls, blk = blocks[go_id]
            got = tuple(re.findall(r"(?m)^  - component: \{fileID: (\d+)\}$", blk))
            self.check("massageRoom.go_%d_components" % go_id, cls == 1 and got == comps,
                       "class=%s comps=%r" % (cls, got))
        for comp in SIBLING_COMPONENTS:
            self.check("massageRoom.sibling_component_%d_present" % comp, comp in blocks)

    def check_nonscene_yaml(self):
        available = set(self.meta_guids) | BUILTIN_GUIDS
        scanned = 0
        unresolved = {}
        scriptless = {}
        for path in walk_files(self.path("Assets")):
            if path.endswith(".meta") or path.endswith(".unity"):
                continue
            ext = os.path.splitext(path)[1].lower()
            if ext in (".cs", ".shader", ".shadergraph", ".hlsl", ".cginc", ".compute",
                       ".json", ".txt", ".md", ".xml", ".csv", ".bytes", ".asmdef", ".asmref",
                       ".dll", ".pdb", ".exe", ".ttf", ".otf", ".png", ".jpg", ".jpeg", ".tga",
                       ".psd", ".wav", ".ogg", ".mp3", ".mp4", ".mov", ".fbx", ".obj", ".bin"):
                continue
            try:
                with open(path, "rb") as handle:
                    head = handle.read(64)
            except OSError:
                continue
            if not (head.startswith(b"%YAML") or head.startswith(b"--- !u!") or ext in TEXT_YAML_EXTS):
                continue
            text = read_text(path)
            scanned += 1
            rel = relpath_posix(path, self.project)
            guids = set(re.findall(r"guid: ([0-9a-f]{32})", text))
            bad = sorted(g for g in guids if g not in available)
            if bad:
                unresolved[rel] = bad
            ms0 = text.count("m_Script: {fileID: 0}")
            if ms0:
                scriptless[rel] = ms0
        self.stats["nonscene_yaml_scanned"] = scanned
        self.check("nonsceneYaml.no_unresolved_guids", not unresolved,
                   repr(list(unresolved.items())[:5]))
        self.notes.append("non-scene YAML assets scanned=%d unresolved=%d scriptless=%d"
                          % (scanned, len(unresolved), len(scriptless)))
        self.stats["nonscene_yaml_unresolved"] = len(unresolved)
        self.stats["nonscene_yaml_scriptless"] = len(scriptless)

    def check_dropped(self):
        present = [rel for rel in ALWAYS_DROPPED if self.exists(rel)]
        self.check("prepare.duplicate_files_absent", not present, repr(present))
        if self.baseline:
            zero_present_baseline = self.exists(ZERO_BYTE_SCRIPT, root=self.baseline)
            self.stats["baseline_zero_byte_script_present"] = zero_present_baseline
            if zero_present_baseline:
                self.check("ciBaseline.zero_byte_script_kept_with_meta",
                           self.exists(ZERO_BYTE_SCRIPT) and os.path.isfile(self.path(ZERO_BYTE_META)))
                self.stats["ci_baseline_rev"] = "8a37e22_or_pre_4fcdb10"
            else:
                # CI >= 4fcdb10 drops both files in prepare_project.py; overlay must not re-add the .meta.
                self.check("ciBaseline.dropped_zero_byte_script_and_meta_absent",
                           not self.exists(ZERO_BYTE_SCRIPT) and not self.exists(ZERO_BYTE_META),
                           "cs=%s meta=%s" % (self.exists(ZERO_BYTE_SCRIPT), self.exists(ZERO_BYTE_META)))
                self.stats["ci_baseline_rev"] = "4fcdb10_or_later"

    # ------------------------------------------------- overlay + delta
    def snapshot_tree(self, root):
        snap = {}
        for top in ("Assets", "Packages", "ProjectSettings"):
            base = os.path.join(root, top)
            if not os.path.isdir(base):
                continue
            for path in walk_files(base):
                snap[relpath_posix(path, root)] = (os.path.getsize(path), sha256_bytes(read_bytes(path)))
        return snap

    def check_overlay_and_delta(self):
        project_snap = self.snapshot_tree(self.project)
        self.stats["project_tree_files"] = len(project_snap)
        self.stats["project_tree_bytes"] = sum(v[0] for v in project_snap.values())
        self.stats["project_tree_digest"] = sha256_bytes(
            json.dumps(project_snap, sort_keys=True).encode("utf-8"))
        base_snap = None
        if self.baseline:
            base_snap = self.snapshot_tree(self.baseline)
            self.stats["baseline_tree_files"] = len(base_snap)
            self.stats["baseline_tree_bytes"] = sum(v[0] for v in base_snap.values())
            added = sorted(set(project_snap) - set(base_snap))
            removed = sorted(set(base_snap) - set(project_snap))
            changed = sorted(k for k in set(project_snap) & set(base_snap) if project_snap[k] != base_snap[k])
            self.stats["delta_added"] = len(added)
            self.stats["delta_changed"] = len(changed)
            self.stats["delta_removed"] = len(removed)
            self.stats["delta_added_sample"] = added[:8]
            self.stats["delta_changed_sample"] = changed[:8]
            self.stats["delta_removed_sample"] = removed[:8]
            self.check("delta.no_deletions_vs_baseline", not removed, repr(removed[:8]))
            if self.overlay:
                pass  # exact delta check against manifest below
            else:
                self.notes.append("baseline delta: added=%d changed=%d removed=%d"
                                  % (len(added), len(changed), len(removed)))
        if not self.overlay:
            return
        manifest_path = os.path.join(self.overlay, "manifest.json")
        if not os.path.isfile(manifest_path):
            self.check("overlay.manifest_exists", False, manifest_path)
            return
        manifest_raw = read_text(manifest_path)
        self.stats["overlay_manifest_sha256"] = sha256_bytes(manifest_raw.encode("utf-8"))
        try:
            manifest = json.loads(manifest_raw)
        except Exception as exc:
            self.check("overlay.manifest_valid_json", False, str(exc))
            return
        self.check("overlay.manifest_valid_json", True)
        files = manifest.get("files", [])
        self.stats["overlay_manifest_file_count"] = len(files)
        self.check("overlay.manifest_file_count_field", manifest.get("file_count") == len(files),
                   "%r vs %d" % (manifest.get("file_count"), len(files)))
        total_bytes = sum(f.get("bytes", -1) for f in files)
        self.check("overlay.manifest_total_bytes_field", manifest.get("total_bytes") == total_bytes,
                   "%r vs %d" % (manifest.get("total_bytes"), total_bytes))
        paths = [f.get("path", "") for f in files]
        self.check("overlay.manifest_paths_unique", len(paths) == len(set(paths)))
        self.check("overlay.manifest_paths_sorted", paths == sorted(paths))
        self.check("overlay.manifest_schema", manifest.get("schema") == "taming-tam04-project-overlay-v1",
                   repr(manifest.get("schema")))
        issues = manifest.get("issues", [])
        issue_ids = [i.get("id") for i in issues]
        self.check("overlay.manifest_issue_ids_TAM04_01_27",
                   sorted(issue_ids) == list(ISSUE_IDS), repr(issue_ids))
        bad_files = []
        bad_copy = []
        bad_action = []
        overlay_set = set()
        for entry in files:
            rel = entry.get("path", "")
            overlay_set.add(rel)
            src = os.path.join(self.overlay, *rel.split("/"))
            if not os.path.isfile(src):
                bad_files.append((rel, "missing in overlay"))
                continue
            data = read_bytes(src)
            if len(data) != entry.get("bytes") or sha256_bytes(data) != entry.get("sha256"):
                bad_files.append((rel, "bytes/sha mismatch"))
            dst = self.path(rel)
            if not os.path.isfile(dst):
                bad_copy.append((rel, "missing in project"))
            elif read_bytes(dst) != data:
                bad_copy.append((rel, "project bytes differ"))
            if base_snap is not None:
                exists_base = rel in base_snap
                want_action = "replace" if exists_base else "add"
                if entry.get("action") != want_action:
                    bad_action.append((rel, entry.get("action"), want_action))
            if not entry.get("issue_ids") or any(i not in ISSUE_IDS for i in entry.get("issue_ids", [])):
                bad_files.append((rel, "bad issue_ids"))
        actual_overlay_files = set()
        for top in ("Assets", "Packages", "ProjectSettings"):
            top_path = os.path.join(self.overlay, top)
            if os.path.isdir(top_path):
                for path in walk_files(top_path):
                    actual_overlay_files.add(relpath_posix(path, self.overlay))
        self.check("overlay.all_manifest_files_present_and_hashed", not bad_files, repr(bad_files[:6]))
        self.check("overlay.manifest_matches_actual_overlay_files",
                   actual_overlay_files == overlay_set,
                   "extra=%r missing=%r" % (sorted(actual_overlay_files - overlay_set)[:5],
                                            sorted(overlay_set - actual_overlay_files)[:5]))
        self.check("overlay.all_files_copied_identical_to_project", not bad_copy, repr(bad_copy[:6]))
        if base_snap is not None:
            self.check("overlay.actions_match_baseline_presence", not bad_action, repr(bad_action[:6]))
            delta = {k for k in set(project_snap) | set(base_snap)
                     if project_snap.get(k) != base_snap.get(k)}
            delta_no_bytes = sorted(delta - overlay_set)
            self.check("delta.project_delta_equals_overlay_set", not delta_no_bytes,
                       "unexpected=%r" % (delta_no_bytes[:10],))
            unchanged_overlay = sorted(
                rel for rel in overlay_set
                if rel in project_snap and rel in base_snap and project_snap[rel] == base_snap[rel]
            )
            self.stats["overlay_files_byte_identical_to_baseline"] = len(unchanged_overlay)
            self.stats["overlay_files_byte_identical_sample"] = unchanged_overlay[:6]
            self.notes.append("overlay files byte-identical to baseline (replace no-op after prepare): %d/%d"
                              % (len(unchanged_overlay), len(overlay_set)))
        actions = collections.Counter(f.get("action") for f in files)
        self.stats["overlay_actions"] = dict(actions)
        self.stats["overlay_actual_bytes"] = sum(os.path.getsize(os.path.join(self.overlay, *rel.split("/")))
                                                for rel in overlay_set if os.path.isfile(os.path.join(self.overlay, *rel.split("/"))))
        self.stats["overlay_actual_file_count"] = len(actual_overlay_files)
        # Orphan overlay .cs.meta: meta in overlay whose .cs is not in project.
        orphan_overlay = sorted(
            rel for rel in overlay_set
            if rel.endswith(".cs.meta") and not os.path.isfile(self.path(rel[:-5]))
        )
        self.stats["overlay_orphan_cs_meta"] = orphan_overlay
        self.check("overlay.no_orphan_cs_meta_target", not orphan_overlay, repr(orphan_overlay))
        # Baseline metadata in manifest vs actual baseline/project.
        if base_snap is not None:
            mb = manifest.get("baseline", {})
            ps_base = self.path("ProjectSettings/ProjectSettings.asset", self.baseline)
            ps_proj = self.path("ProjectSettings/ProjectSettings.asset")
            mr_base = self.path("Assets/Scenes/MassageRoom.unity", self.baseline)
            mr_proj = self.path("Assets/Scenes/MassageRoom.unity")
            actual_base_files = len(base_snap)
            if os.path.isfile(ps_base):
                self.check("overlay.manifest_baseline.project_settings_source_sha256",
                           mb.get("project_settings_source_sha256") == sha256_bytes(read_bytes(ps_base)),
                           mb.get("project_settings_source_sha256"))
            if os.path.isfile(mr_base):
                self.check("overlay.manifest_baseline.massage_room_source_sha256",
                           mb.get("massage_room_source_sha256") == sha256_bytes(read_bytes(mr_base)),
                           mb.get("massage_room_source_sha256"))
                self.check("overlay.manifest_baseline.massage_room_source_bytes",
                           mb.get("massage_room_source_bytes") == os.path.getsize(mr_base))
            if os.path.isfile(mr_proj):
                self.check("overlay.manifest_baseline.massage_room_patched_sha256",
                           mb.get("massage_room_patched_sha256") == sha256_bytes(read_bytes(mr_proj)),
                           mb.get("massage_room_patched_sha256"))
                self.check("overlay.manifest_baseline.massage_room_patched_bytes",
                           mb.get("massage_room_patched_bytes") == os.path.getsize(mr_proj))
            self.check("overlay.manifest_baseline.scripts_total",
                       mb.get("scripts_total") == self.stats.get("baseline_cs_count", mb.get("scripts_total")),
                       "manifest=%r actual=%r" % (mb.get("scripts_total"), self._count_cs(self.baseline)))
            self.check("overlay.manifest_baseline.missing_cs_meta_before",
                       mb.get("missing_cs_meta_before") == self._count_missing_meta(self.baseline),
                       "manifest=%r actual=%r" % (mb.get("missing_cs_meta_before"), self._count_missing_meta(self.baseline)))
            self.check("overlay.manifest_baseline.missing_cs_meta_after",
                       mb.get("missing_cs_meta_after") == self._count_missing_meta(self.project),
                       "manifest=%r actual=%r" % (mb.get("missing_cs_meta_after"), self._count_missing_meta(self.project)))
            zero_base = os.path.isfile(self.path(ZERO_BYTE_SCRIPT, self.baseline))
            expected_dropped = 4 if zero_base else 5
            dropped_m = re.search(r"dropped=(\d+)", mb.get("prepare_output", ""))
            self.check("overlay.manifest_baseline.prepare_output_dropped_count",
                       dropped_m is not None and int(dropped_m.group(1)) == expected_dropped,
                       "manifest=%r expected dropped=%d" % (mb.get("prepare_output"), expected_dropped))
            expected_rev = "8a37e22" if zero_base else "4fcdb10"
            pw = mb.get("prepared_with", "")
            other_rev = "4fcdb10" if zero_base else "8a37e22"
            self.check("overlay.manifest_baseline.prepared_with_current_ci_rev",
                       expected_rev in pw and other_rev not in pw,
                       "manifest=%r expected CI rev ~ %s" % (pw, expected_rev))
            # TAM04-19 issue text breakdown vs actual baseline missing split.
            base_missing = self.stats.get("baseline_missing_cs_meta", [])
            split = collections.Counter(classify_assembly(r) for r in base_missing)
            tam19 = next((i for i in issues if i.get("id") == "TAM04-19"), {})
            before_text = tam19.get("before", "")
            bm = re.search(
                r"(\d+)\s+missing\s+\.cs\.meta\s*\((\d+)\s+Assembly-CSharp\s*\+\s*(\d+)\s+Assembly-CSharp-firstpass\s*\+\s*(\d+)\s+Assembly-CSharp-Editor\)",
                before_text,
            )
            if bm:
                got_tuple = tuple(int(x) for x in bm.groups())
                want_tuple = (len(base_missing), split.get("Assembly-CSharp", 0),
                              split.get("Assembly-CSharp-firstpass", 0), split.get("Assembly-CSharp-Editor", 0))
                self.check("overlay.manifest_TAM04_19_before_count_matches_baseline",
                           got_tuple == want_tuple, "manifest=%r actual=%r" % (got_tuple, want_tuple))
                after_text = tam19.get("after", "")
                am = re.match(r"(\d+)\s+deterministic", after_text)
                self.check("overlay.manifest_TAM04_19_after_count_matches",
                           am is not None and int(am.group(1)) == len(base_missing),
                           "manifest=%r actual additions=%d" % (after_text[:60], len(base_missing)))
            # Stale zero-byte mention in manifest 'upstream_out_of_scope' when baseline dropped it.
            if not zero_base:
                joined = json.dumps(manifest)
                self.check("overlay.manifest_no_stale_zero_byte_claim",
                           "1 zero-byte" not in joined and "meta added" not in joined,
                           "manifest still claims a zero-byte script/meta was handled")
        # README inventory claims.
        readme_path = os.path.join(self.overlay, "README.md")
        if os.path.isfile(readme_path):
            readme = read_text(readme_path)
            self.stats["overlay_readme_sha256"] = sha256_bytes(readme.encode("utf-8"))
            m = re.search(r"(\d+)\s+overlay files,\s*([\d,]+)\s+bytes total\s*\((\d+)\s+replacements?\s*\+\s*(\d+)\s+additions?\)", readme)
            if m:
                got = (int(m.group(1)), int(m.group(2).replace(",", "")), int(m.group(3)), int(m.group(4)))
                want = (len(files), total_bytes, actions.get("replace", 0), actions.get("add", 0))
                self.check("overlay.readme_inventory_matches_manifest", got == want,
                           "readme=%r manifest=%r" % (got, want))
            else:
                self.notes.append("README inventory sentence not parsed (format changed)")
            table = dict()
            for tm in re.finditer(r"^\|\s*`([^`]+)`\s*\|\s*(\d+)\s*\|\s*(add|replace|verified|documented)\s*\|", readme, re.M):
                table[tm.group(1)] = (int(tm.group(2)), tm.group(3))
            if "Assets/**/*.cs.meta" in table:
                cs_add = sum(1 for f in files if f.get("path", "").endswith(".cs.meta") and f.get("action") == "add")
                # README table counts only the Assets/**/*.cs.meta row, not AssemblyInfo row etc.
                self.check("overlay.readme_cs_meta_row_count",
                           table["Assets/**/*.cs.meta"][0] == cs_add,
                           "readme=%r actual_cs_meta_adds=%d" % (table["Assets/**/*.cs.meta"], cs_add))
            if "Assets/Plugins/*.dll.meta (24 plugin DLLs)" in table:
                self.check("overlay.readme_plugin_meta_row_count",
                           table["Assets/Plugins/*.dll.meta (24 plugin DLLs)"][0] == 24)
            if base_snap is not None and not self.stats.get("baseline_zero_byte_script_present", True):
                self.check("overlay.readme_no_stale_zero_byte_claim",
                           "zero-byte `_PrivateImplementationDetails_.cs`" not in readme
                           and "397/397" not in readme,
                           "README still describes 8a37e22 zero-byte script baseline")

    def _count_cs(self, root):
        return sum(1 for _ in walk_files(os.path.join(root, "Assets"), (".cs",)))

    def _count_missing_meta(self, root):
        count = 0
        for path in walk_files(os.path.join(root, "Assets"), (".cs",)):
            if not os.path.isfile(path + ".meta"):
                count += 1
        return count


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", required=True)
    parser.add_argument("--baseline", default=None)
    parser.add_argument("--overlay", default=None)
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--ci-rev", default="auto")
    args = parser.parse_args(argv)
    audit = Audit(args.project, args.baseline, args.overlay, args.ci_rev)
    audit.stats["baseline_cs_count"] = audit._count_cs(args.baseline) if args.baseline else None
    ok = audit.run()
    result = {
        "tool": "verify_tam04_independent.py",
        "agent": "agent-15",
        "ok": ok,
        "project": audit.project,
        "baseline": audit.baseline,
        "overlay": audit.overlay,
        "stats": audit.stats,
        "checks": audit.checks,
        "failures": audit.failures,
        "notes": audit.notes,
    }
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    for failure in audit.failures:
        print("FAIL: " + failure)
    for note in audit.notes:
        print("NOTE: " + note)
    print("independent tam04 audit: %s (%d checks, %d failures, cs=%s plugin_dlls=%s scenes=%s)" % (
        "PASS" if ok else "FAIL", len(audit.checks), len(audit.failures),
        audit.stats.get("cs_files"), audit.stats.get("plugin_dll_count"), len(audit.stats.get("scenes", {}))))
    print("stats: missing_cs_meta=%d orphan_cs_meta=%d meta_files=%d overlay_files=%s overlay_bytes=%s massage_sha256=%s" % (
        len(audit.stats.get("missing_cs_meta", [])), len(audit.stats.get("orphan_cs_meta", [])),
        audit.stats.get("meta_files_with_guid", -1), audit.stats.get("overlay_actual_file_count", "n/a"),
        audit.stats.get("overlay_actual_bytes", "n/a"), audit.stats.get("massage_room_sha256", "?")))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
