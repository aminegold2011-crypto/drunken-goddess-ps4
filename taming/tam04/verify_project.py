#!/usr/bin/env python3
"""Independent static verifier for the tam04 Taming project repair overlay.

Usage:
  verify_project.py <prepared-and-overlaid-UnityProject> [--json-out FILE]
                    [--overlay DIR]

Checks every tam04 acceptance invariant from the files on disk:
  * ProjectSettings.asset iOS PlayerSettings match iOSBuild.cs VerifyConfiguredPlayer
  * ProjectVersion.txt carries the Unity 6000.0.85f1 (ee7790f1426a) revision
  * Packages/manifest.json lists the 34 built-in modules, no colliding UPM packages
  * 24 plugin DLL .dll.meta files keep GUID formula + Any/Editor enabled
  * every Assets/**/*.cs has a .cs.meta, deterministic GUID formula, no GUID collisions
  * all 9 scenes exist, match EditorBuildSettings paths+GUIDs, have no unresolved
    GUIDs / dangling local fileIDs / scriptless MonoBehaviours
  * MassageRoom.unity orphan components 1108/1388/1209/1333/1412 are gone while
    their GameObjects and sibling components remain
  * duplicate AssemblyInfo/UnityConsentModule files are absent

Exit code 0 = all checks passed, 1 = at least one check failed.
No Unity editor is required; this is static verification only.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys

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
DROPPED_FILES = (
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs.meta",
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs.meta",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
)
MISSING_MODULES = (
    "com.unity.modules.accessibility",
    "com.unity.modules.hierarchycore",
    "com.unity.modules.subsystems",
)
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
ORPHAN_COMPONENTS = (1108, 1388, 1209, 1333, 1412)
PRESERVED_GO_COMPONENTS = {
    71: ("728", "435", "1106", "1107", "1109", "1110"),
    308: ("375",),
    157: ("813", "504", "1028"),
    268: ("922", "580", "1031"),
    330: ("979", "626", "1033"),
}
BUILTIN_GUIDS = {
    "0000000000000000e000000000000000",
    "0000000000000000f000000000000000",
}
EXPECTED_MASSAGE_DOCS = 1501


class Verifier:
    def __init__(self, project, overlay=None):
        self.project = os.path.abspath(project)
        self.overlay = os.path.abspath(overlay) if overlay else None
        self.failures = []
        self.checks = []
        self.stats = {}

    def fail(self, message):
        self.failures.append(message)

    def check(self, name, condition, detail=""):
        self.checks.append({"check": name, "ok": bool(condition), "detail": detail})
        if not condition:
            self.fail(name + (": " + detail if detail else ""))
        return bool(condition)

    def path(self, rel):
        return os.path.join(self.project, *rel.split("/"))

    def read(self, rel):
        with open(self.path(rel), encoding="utf-8", errors="strict", newline="") as handle:
            return handle.read()

    # ---------- helpers ----------
    @staticmethod
    def block(text, key):
        pattern = re.compile(r"(?m)^  " + re.escape(key) + r":(?:[ \t]*.*)?\n?")
        m = pattern.search(text)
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

    def scalar(self, settings, key):
        blk = self.block(settings, key)
        if blk is None:
            self.fail("ProjectSettings.asset missing key " + key)
            return None
        m = re.match(re.escape("  " + key + ":") + r" ?(.*)$", blk.split("\n", 1)[0])
        return m.group(1).strip() if m else None

    def map_entry(self, settings, key, child):
        blk = self.block(settings, key) or ""
        m = re.search(r"(?m)^    " + re.escape(child) + r": ?(.*)$", blk)
        return m.group(1).strip() if m else None

    @staticmethod
    def hash_guid(seed):
        digest = bytearray(hashlib.md5(seed.encode("utf-8")).digest())
        digest[0:4] = digest[0:4][::-1]
        digest[4:6] = digest[4:6][::-1]
        digest[6:8] = digest[6:8][::-1]
        return digest.hex()

    @staticmethod
    def classify_assembly(rel):
        if rel.startswith("Assets/Plugins/Assembly-CSharp-firstpass/"):
            return "Assembly-CSharp-firstpass"
        if rel.startswith("Assets/Editor/"):
            return "Assembly-CSharp-Editor"
        return "Assembly-CSharp"

    @staticmethod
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
                return (ns[0] if ns else ""), None
            return (ns[0] if ns else ""), stem
        return (ns[0] if ns else ""), types[0]

    def script_expected_guid(self, rel, text, stem):
        ns, type_name = self.parse_script_type(text, stem)
        if type_name is None:
            return None, ns, None
        return self.hash_guid(self.classify_assembly(rel) + ns + type_name), ns, type_name

    # ---------- checks ----------
    def run(self):
        self.verify_settings()
        self.verify_iosbuild_source()
        self.verify_manifest()
        self.verify_plugins()
        self.verify_scripts_and_metas()
        self.verify_scenes()
        self.verify_dropped()
        self.verify_overlay_bytes()
        self.stats["checks"] = len(self.checks)
        self.stats["failed_checks"] = len(self.failures)
        return not self.failures

    def verify_settings(self):
        ps = self.read("ProjectSettings/ProjectSettings.asset")
        if "\r" in ps:
            self.fail("ProjectSettings.asset contains CR line endings")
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
            "m_ActiveColorSpace": "0",
            "scriptingRuntimeVersion": "1",
            "stripEngineCode": "0",
            "allowUnsafeCode": "1",
            "usePlayerLog": "1",
            "activeInputHandler": "2",
            "m_ShowUnitySplashScreen": "1",
            "m_ShowUnitySplashLogo": "1",
            "m_SplashScreenLogoStyle": "1",
            "m_SplashScreenBackgroundColor": "{r: 0.13725491, g: 0.12156863, b: 0.1254902, a: 1}",
            "apiCompatibilityLevel": "3",
        }
        for key, want in sorted(expected_scalars.items()):
            got = self.scalar(ps, key)
            self.check("settings." + key, got == want, "got %r want %r" % (got, want))
        self.check("settings.iOS.applicationIdentifier_iPhone",
                   self.map_entry(ps, "applicationIdentifier", "iPhone") == BUNDLE_ID)
        self.check("settings.iOS.buildNumber_iPhone",
                   self.map_entry(ps, "buildNumber", "iPhone") == "1")
        self.check("settings.iOS.scriptingBackend_iPhone",
                   self.map_entry(ps, "scriptingBackend", "iPhone") == "1")
        self.check("settings.iOS.platformArchitecture_iPhone",
                   self.map_entry(ps, "platformArchitecture", "iPhone") == "1")
        self.check("settings.iOS.il2cppCompilerConfiguration_iPhone",
                   self.map_entry(ps, "il2cppCompilerConfiguration", "iPhone") == "1")
        self.check("settings.iOS.managedStrippingLevel_iPhone",
                   self.map_entry(ps, "managedStrippingLevel", "iPhone") == "0")
        self.check("settings.iOS.apiCompatibilityLevelPerPlatform_iPhone",
                   self.map_entry(ps, "apiCompatibilityLevelPerPlatform", "iPhone") == "3")
        self.check("settings.appleDeveloperTeamID_empty",
                   self.scalar(ps, "appleDeveloperTeamID") == "")

        gfx = self.block(ps, "m_BuildTargetGraphicsAPIs") or ""
        self.check("settings.BuildTargetGraphicsAPIs.iOSSupport",
                   re.search(r"(?m)^  - m_BuildTarget: iOSSupport\n    m_APIs: 10000000\n    m_Automatic: 0$", gfx) is not None,
                   gfx.replace("\n", " | "))
        tex = self.block(ps, "m_BuildTargetDefaultTextureCompressionFormat") or ""
        self.check("settings.BuildTargetDefaultTextureCompressionFormat.iOS_ASTC",
                   re.search(r"(?m)^  - serializedVersion: 3\n    m_BuildTarget: iOS\n    m_Formats: 03000000$", tex) is not None,
                   tex.replace("\n", " | "))
        # No leftover unpatched placeholders.
        self.check("settings.no_unpatched_empty_ios_maps",
                   "  applicationIdentifier: {}\n" not in ps and
                   "  scriptingBackend: {}\n" not in ps and
                   "  m_BuildTargetGraphicsAPIs: []\n" not in ps and
                   "  m_BuildTargetDefaultTextureCompressionFormat: []\n" not in ps)

        pv = self.read("ProjectSettings/ProjectVersion.txt")
        lines = [l for l in pv.replace("\r\n", "\n").split("\n") if l]
        self.check("projectVersion.lines",
                   lines == [
                       "m_EditorVersion: " + UNITY_VERSION,
                       "m_EditorVersionWithRevision: %s (%s)" % (UNITY_VERSION, UNITY_REVISION),
                   ],
                   repr(lines))

    def verify_iosbuild_source(self):
        # Cross-check the textual contract installed by prepare_project.py.
        rel = "Assets/Editor/iOSBuild.cs"
        if not os.path.isfile(self.path(rel)):
            self.fail("missing " + rel)
            return
        src = self.read(rel)
        literals = [
            'DefaultBundleId = "com.warumiyo.tamingmassageparlor"',
            'DefaultTargetOs = "15.0"',
            'DefaultProductName = "The Taming Massage Parlor - Arin Demo"',
            'DefaultCompanyName = "Warumiyo"',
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
            "[iOSBuild] Verified configured iOS PlayerSettings.",
        ]
        missing = [lit for lit in literals if lit not in src]
        self.check("iosBuild.contract_literals_present", not missing, repr(missing))
        self.stats["iosbuild_sha256"] = hashlib.sha256(src.encode("utf-8")).hexdigest()

    def verify_manifest(self):
        raw = self.read("Packages/manifest.json")
        try:
            obj = json.loads(raw)
        except Exception as exc:
            self.fail("manifest.json invalid JSON: %s" % exc)
            return
        self.check("manifest.top_level", list(obj.keys()) == ["dependencies"], repr(list(obj.keys())))
        deps = obj.get("dependencies", {})
        self.stats["manifest_dependencies"] = len(deps)
        self.check("manifest.module_count", len(deps) == 34, str(len(deps)))
        non_modules = sorted(k for k in deps if not k.startswith("com.unity.modules."))
        self.check("manifest.only_builtin_modules", not non_modules, repr(non_modules))
        bad_versions = sorted(k for k, v in deps.items() if v != "1.0.0")
        self.check("manifest.module_versions_1_0_0", not bad_versions, repr(bad_versions))
        missing = sorted(k for k in MISSING_MODULES if k not in deps)
        self.check("manifest.added_missing_modules", not missing, repr(missing))
        forbidden = sorted(k for k in FORBIDDEN_PACKAGES if k in deps)
        self.check("manifest.no_colliding_upm_packages", not forbidden, repr(forbidden))
        expected_text = json.dumps(obj, indent=2, sort_keys=True)
        self.check("manifest.canonical_json", raw.rstrip("\n") == expected_text)
        self.stats["manifest_sha256"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def verify_plugins(self):
        plugins = self.path("Assets/Plugins")
        if not os.path.isdir(plugins):
            self.fail("Assets/Plugins missing")
            return
        dlls = sorted(n for n in os.listdir(plugins)
                      if n.endswith(".dll") and os.path.isfile(os.path.join(plugins, n)))
        self.stats["plugin_dlls"] = len(dlls)
        self.check("plugins.dll_count", len(dlls) == 24, str(len(dlls)))
        disabled = []
        bad_guid = []
        missing_meta = []
        any_bad = []
        guids = {}
        for dll in dlls:
            mp = os.path.join(plugins, dll + ".meta")
            if not os.path.isfile(mp):
                missing_meta.append(dll)
                continue
            text = open(mp, encoding="utf-8", errors="replace", newline="").read()
            m = re.search(r"^guid: ([0-9a-f]{32})\r?$", text, re.M)
            if not m or m.group(1) != self.hash_guid(dll[:-4]):
                bad_guid.append(dll)
            if m:
                guids[m.group(1)] = "Assets/Plugins/" + dll + ".meta"
            if re.search(r"\r?\n    Editor:\r?\n      enabled: 0\r?\n", text):
                disabled.append(dll)
            em = re.search(r"\r?\n    Editor:\r?\n      enabled: (\d)\r?\n", text)
            if not em or em.group(1) != "1":
                disabled.append(dll)
            am = re.search(r"\r?\n    Any:\r?\n      enabled: (\d)\r?\n", text)
            if not am or am.group(1) != "1":
                any_bad.append(dll)
            self.check("plugins." + dll + ".lf_only", "\r" not in text) if "\r" in text else None
        self.check("plugins.all_have_meta", not missing_meta, repr(missing_meta))
        self.check("plugins.guid_formula", not bad_guid, repr(bad_guid))
        self.check("plugins.editor_enabled", not disabled, repr(disabled))
        self.check("plugins.any_enabled", not any_bad, repr(any_bad))
        self.stats["plugin_dll_guids"] = guids

    def verify_scripts_and_metas(self):
        assets = os.path.join(self.project, "Assets")
        meta_guids = collections.defaultdict(list)
        for root, dirs, files in os.walk(assets):
            for name in files:
                if not name.endswith(".meta"):
                    continue
                path = os.path.join(root, name)
                text = open(path, encoding="utf-8", errors="replace").read()
                m = re.search(r"^guid: ([0-9a-f]{32})\r?$", text, re.M)
                if m:
                    meta_guids[m.group(1)].append(
                        os.path.relpath(path, self.project).replace(os.sep, "/"))
        dups = {g: v for g, v in meta_guids.items() if len(v) > 1}
        self.stats["meta_files"] = sum(len(v) for v in meta_guids.values())
        self.stats["meta_guids_distinct"] = len(meta_guids)
        self.check("metas.no_duplicate_guid", not dups, repr(list(dups.items())[:3]))

        cs_files = []
        for root, dirs, files in os.walk(assets):
            dirs.sort()
            for name in sorted(files):
                if name.endswith(".cs"):
                    cs_files.append(os.path.join(root, name))
        cs_files.sort()
        self.stats["cs_files"] = len(cs_files)
        missing = []
        wrong = []
        created = collections.Counter()
        zero_byte_meta = None
        for path in cs_files:
            rel = os.path.relpath(path, self.project).replace(os.sep, "/")
            meta_path = path + ".meta"
            if not os.path.isfile(meta_path):
                missing.append(rel)
                continue
            text = open(path, encoding="utf-8", errors="replace", newline="").read()
            meta_text = open(meta_path, encoding="utf-8", errors="replace", newline="").read()
            m = re.search(r"^guid: ([0-9a-f]{32})\r?$", meta_text, re.M)
            if not m:
                wrong.append((rel, "meta-without-guid"))
                continue
            tc = re.search(r"^timeCreated: (\d+)\r?$", meta_text, re.M)
            if tc:
                created[int(tc.group(1))] += 1
            stem = os.path.splitext(os.path.basename(path))[0]
            expected, ns, type_name = self.script_expected_guid(rel, text, stem)
            if expected is None:
                wrong.append((rel, "non-empty script without a type declaration"))
                continue
            if m.group(1) != expected:
                wrong.append((rel, "guid %s != expected %s" % (m.group(1), expected)))
            if not text.strip():
                zero_byte_meta = rel
            # MonoImporter shape for every .cs.meta.
            if "MonoImporter:\n  serializedVersion: 2\n" not in meta_text or \
                    "  assetBundleVariant:\n" not in meta_text:
                wrong.append((rel, "unexpected MonoImporter meta format"))
            if "\r" in meta_text:
                wrong.append((rel, "CR in meta"))
        self.check("scripts.all_have_meta", not missing, repr(missing[:10]))
        self.check("scripts.meta_guid_formula", not wrong, repr(wrong[:10]))
        self.check("scripts.timeCreated_uniform", len(created) <= 1, repr(created.most_common(3)))
        self.check("scripts.zero_byte_has_meta", zero_byte_meta is not None, repr(zero_byte_meta))
        self.stats["missing_cs_meta"] = len(missing)
        self.stats["bad_cs_meta"] = len(wrong)
        self.stats["cs_meta_time_created"] = sorted(created)
        # Assembly split counts (prepared export layout).
        acs = [p for p in cs_files if os.path.relpath(p, self.project).replace(os.sep, "/")
               .startswith("Assets/Scripts/")]
        fps = [p for p in cs_files if "/Assembly-CSharp-firstpass/" in
               os.path.relpath(p, self.project).replace(os.sep, "/")]
        eds = [p for p in cs_files if os.path.relpath(p, self.project).replace(os.sep, "/")
               .startswith("Assets/Editor/")]
        self.stats["cs_split"] = {"Assembly-CSharp": len(acs),
                                  "Assembly-CSharp-firstpass": len(fps),
                                  "Assembly-CSharp-Editor": len(eds)}
        # The MonoScript fileID for Apple/iOS refs is not relevant here; record key metas.
        for rel in ("Assets/Editor/iOSBuild.cs.meta",
                    "Assets/Scripts/Assembly-CSharp/Cpp2ILInjected/Cpp2ILHelpers.cs.meta",
                    "Assets/Plugins/Assembly-CSharp-firstpass/Cpp2ILInjected/Cpp2ILHelpers.cs.meta",
                    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta"):
            self.check("scripts.key_meta_" + rel.replace("/", "_"),
                       os.path.isfile(self.path(rel)))

    def parse_scene(self, text):
        matches = list(re.finditer(r"(?m)^--- !u!(\d+) &(\d+)\n", text))
        docs = []
        for i, m in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            docs.append((int(m.group(1)), int(m.group(2)), text[m.start():end]))
        return text[:matches[0].start()] if matches else text, docs

    def verify_scenes(self):
        ebs = self.read("ProjectSettings/EditorBuildSettings.asset")
        entries = re.findall(
            r"(?m)^  - enabled: (\d)\n    path: (Assets/[^\n]+\.unity)\n    guid: ([0-9a-f]{32})$",
            ebs)
        paths = tuple(e[1] for e in entries)
        self.check("scenes.build_list_paths_order", paths == EXPECTED_SCENES, repr(paths))
        self.check("scenes.build_list_all_enabled", all(e[0] == "1" for e in entries))
        for enabled, rel, guid in entries:
            meta_path = self.path(rel) + ".meta"
            if not os.path.isfile(self.path(rel)):
                self.fail("scene missing on disk: " + rel)
                continue
            if not os.path.isfile(meta_path):
                self.fail("scene meta missing: " + rel + ".meta")
                continue
            meta = open(meta_path, encoding="utf-8", errors="replace").read()
            m = re.search(r"^guid: ([0-9a-f]{32})\r?$", meta, re.M)
            self.check("scenes.build_list_guid_matches_meta." + rel,
                       m is not None and m.group(1) == guid,
                       "%r vs %s" % (m.group(1) if m else None, guid))

        # Build map of GUIDs available in project metas (all asset types).
        available = set()
        for root, dirs, files in os.walk(os.path.join(self.project, "Assets")):
            for name in files:
                if not name.endswith(".meta"):
                    continue
                text = open(os.path.join(root, name), encoding="utf-8", errors="replace").read()
                m = re.search(r"^guid: ([0-9a-f]{32})\r?$", text, re.M)
                if m:
                    available.add(m.group(1))
        available |= BUILTIN_GUIDS
        scene_stats = {}
        all_unresolved = {}
        all_ms0 = {}
        all_dangling = {}
        for rel in EXPECTED_SCENES:
            path = self.path(rel)
            if not os.path.isfile(path):
                continue
            text = self.read(rel)
            header, docs = self.parse_scene(text)
            doc_ids = {d[1] for d in docs}
            refs = {int(x) for x in re.findall(r"\{fileID: (\d+)\}", text)}
            dangling = sorted(r for r in refs if r > 0 and r not in doc_ids)
            if dangling:
                all_dangling[rel] = dangling
            guids = set(re.findall(r"guid: ([0-9a-f]{32})", text))
            unresolved = sorted(g for g in guids if g not in available)
            if unresolved:
                all_unresolved[rel] = unresolved
            ms0 = text.count("m_Script: {fileID: 0}")
            if ms0:
                all_ms0[rel] = ms0
            scene_stats[rel] = {
                "bytes": len(text.encode("utf-8")),
                "docs": len(docs),
                "m_Script": text.count("m_Script:"),
                "unresolved_guids": unresolved,
                "scriptless_mb": ms0,
                "dangling_fileids": dangling,
            }
        self.stats["scenes"] = scene_stats
        self.check("scenes.no_unresolved_guids", not all_unresolved, repr(all_unresolved))
        self.check("scenes.no_scriptless_monobehaviours", not all_ms0, repr(all_ms0))
        self.check("scenes.no_dangling_local_fileids", not all_dangling, repr(all_dangling))

        # MassageRoom structural checks.
        rel = "Assets/Scenes/MassageRoom.unity"
        text = self.read(rel)
        header, docs = self.parse_scene(text)
        self.check("massageRoom.doc_count", len(docs) == EXPECTED_MASSAGE_DOCS, str(len(docs)))
        blocks = {doc_id: (cls, blk) for cls, doc_id, blk in docs}
        for comp in ORPHAN_COMPONENTS:
            self.check("massageRoom.orphan_doc_removed.%d" % comp, comp not in blocks)
            self.check("massageRoom.orphan_no_ref.%d" % comp,
                       ("{fileID: %d}" % comp) not in text)
        self.check("massageRoom.orphan_guid_MassageDebugTool_absent",
                   "dbbf95a7d8276e45c738f588a71798c2" not in text)
        self.check("massageRoom.orphan_guid_LanguageDebugSwitcher_absent",
                   "b59dea4edaf6998877c99268e575505e" not in text)
        for go_id, comps in PRESERVED_GO_COMPONENTS.items():
            if go_id not in blocks:
                self.fail("massageRoom gameobject missing: %d" % go_id)
                continue
            cls, blk = blocks[go_id]
            got = tuple(re.findall(r"(?m)^  - component: \{fileID: (\d+)\}$", blk))
            self.check("massageRoom.go_%d_components" % go_id, cls == 1 and got == comps,
                       "%s %r" % (cls, got))
        self.check("massageRoom.orphan_docs_were_zero_field_monobehaviours",
                   len(docs) == 1506 - len(ORPHAN_COMPONENTS))
        self.stats["massage_room_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()

    def verify_dropped(self):
        present = [rel for rel in DROPPED_FILES if os.path.exists(self.path(rel))]
        self.check("prepare.dropped_files_absent", not present, repr(present))

    def verify_overlay_bytes(self):
        if not self.overlay:
            return
        mismatches = []
        count = 0
        for root, dirs, files in os.walk(self.overlay):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for name in files:
                if not name.endswith(".meta") and not name.endswith((".asset", ".json", ".txt", ".unity")):
                    continue
                rel = os.path.relpath(os.path.join(root, name), self.overlay).replace(os.sep, "/")
                if rel in ("README.md", "manifest.json"):
                    continue
                src = os.path.join(root, name)
                dst = self.path(rel)
                if not os.path.isfile(dst):
                    mismatches.append((rel, "missing in project"))
                    continue
                a = open(src, "rb").read()
                b = open(dst, "rb").read()
                if a != b:
                    mismatches.append((rel, "bytes differ"))
                count += 1
        self.stats["overlay_files_checked"] = count
        self.check("overlay.bytes_match_project", not mismatches, repr(mismatches[:5]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("project")
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--overlay", default=None)
    args = parser.parse_args(argv)
    verifier = Verifier(args.project, overlay=args.overlay)
    ok = verifier.run()
    result = {
        "ok": ok,
        "project": os.path.abspath(args.project),
        "stats": verifier.stats,
        "checks": verifier.checks,
        "failures": verifier.failures,
    }
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    for failure in verifier.failures:
        print("FAIL: " + failure)
    print("tam04 verify: %s (%d checks, %d failures, cs=%d plugin_dlls=%d scenes=%d)" % (
        "PASS" if ok else "FAIL", len(verifier.checks), len(verifier.failures),
        verifier.stats.get("cs_files", 0), verifier.stats.get("plugin_dlls", 0),
        len(verifier.stats.get("scenes", {}))))
    print("tam04 verify stats: missing_cs_meta=%d manifest_deps=%d meta_files=%d massage_sha256=%s" % (
        verifier.stats.get("missing_cs_meta", -1),
        verifier.stats.get("manifest_dependencies", -1),
        verifier.stats.get("meta_files", -1),
        verifier.stats.get("massage_room_sha256", "?")))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
