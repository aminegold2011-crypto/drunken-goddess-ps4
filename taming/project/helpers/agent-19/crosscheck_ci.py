#!/usr/bin/env python3
"""Agent-19 tam04 cross-check of CI scripts vs exported Unity project.

Read-only cross-check of:
  * scripts/taming/prepare_project.py constants vs export zip + prepared project
  * scripts/taming/iOSBuild.cs constants + ConfigurePlayer() calls vs project
  * .github/workflows/taming-ios.yml invocation/log/Info.plist expectations
  * scripts/taming/validate_taming_project.py hardening gaps (scene GUIDs, revision)
  * optional UnityCsReference 6000.0 API surface files (--csref-dir) proving every
    PlayerSettings/EditorUserBuildSettings API used by iOSBuild.cs exists with the
    expected signature/numeric enum value.

Usage:
  crosscheck_ci.py --project DIR --ci-repo DIR --export-zip FILE
                   [--csref-dir DIR] [--json-out FILE]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile

EXPORT_PREFIX = "taming/ExportedProject/"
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
EXPECTED_VERSION = "6000.0.85f1"
EXPECTED_REVISION = "ee7790f1426a"
EXPECTED_DROP_BASES = [
    "Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs",
    "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
    "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
    "Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs",
]

IOSBUILD_SOURCE_CALLS = [
    "PlayerSettings.companyName = DefaultCompanyName;",
    "PlayerSettings.productName = productName;",
    "PlayerSettings.bundleVersion = version;",
    "PlayerSettings.SetApplicationIdentifier(NamedBuildTarget.iOS, bundleId);",
    "PlayerSettings.iOS.buildNumber = buildNumber;",
    "PlayerSettings.iOS.targetOSVersionString = targetOs;",
    "PlayerSettings.iOS.sdkVersion = iOSSdkVersion.DeviceSDK;",
    "EditorUserBuildSettings.iOSXcodeBuildConfig = XcodeBuildConfig.Release;",
    "PlayerSettings.iOS.targetDevice = iOSTargetDevice.iPhoneAndiPad;",
    "PlayerSettings.iOS.requiresFullScreen = true;",
    "PlayerSettings.statusBarHidden = true;",
    "PlayerSettings.defaultInterfaceOrientation = UIOrientation.AutoRotation;",
    "PlayerSettings.allowedAutorotateToPortrait = false;",
    "PlayerSettings.allowedAutorotateToPortraitUpsideDown = false;",
    "PlayerSettings.allowedAutorotateToLandscapeLeft = true;",
    "PlayerSettings.allowedAutorotateToLandscapeRight = true;",
    "PlayerSettings.SetScriptingBackend(NamedBuildTarget.iOS, ScriptingImplementation.IL2CPP);",
    "PlayerSettings.SetArchitecture(NamedBuildTarget.iOS, 1);",
    "PlayerSettings.SetIl2CppCompilerConfiguration(NamedBuildTarget.iOS, Il2CppCompilerConfiguration.Release);",
    "PlayerSettings.SetManagedStrippingLevel(NamedBuildTarget.iOS, ManagedStrippingLevel.Disabled);",
    "PlayerSettings.stripEngineCode = false;",
    "PlayerSettings.allowUnsafeCode = true;",
    "PlayerSettings.usePlayerLog = true;",
    "PlayerSettings.SetApiCompatibilityLevel(NamedBuildTarget.iOS, ApiCompatibilityLevel.NET_Unity_4_8);",
    "PlayerSettings.colorSpace = ColorSpace.Gamma;",
    "PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.iOS, false);",
    "PlayerSettings.SetGraphicsAPIs(BuildTarget.iOS, new[] { GraphicsDeviceType.Metal });",
    "PlayerSettings.iOS.appleEnableAutomaticSigning = false;",
    "PlayerSettings.iOS.appleDeveloperTeamID = string.Empty;",
    "PlayerSettings.SplashScreen.show = true;",
    "PlayerSettings.SplashScreen.showUnityLogo = true;",
    "PlayerSettings.SplashScreen.backgroundColor = new Color(0.13725491f, 0.12156863f, 0.1254902f, 1f);",
    "PlayerSettings.SplashScreen.unityLogoStyle = PlayerSettings.SplashScreen.UnityLogoStyle.LightOnDark;",
    "\"SetDefaultTextureCompressionFormat\"",
    "Enum.Parse(setter.GetParameters()[1].ParameterType, \"ASTC\")",
    "setter.Invoke(null, new object[] { BuildTarget.iOS, astc });",
]

# (id, file, snippet that must appear literally)
CSREF_CHECKS = [
    ("SetDefaultTextureCompressionFormat", "Editor_Mono_PlayerSettings.bindings.cs",
     "internal static extern void SetDefaultTextureCompressionFormat(BuildTarget platform, TextureCompressionFormat format);"),
    ("GetDefaultTextureCompressionFormat", "Editor_Mono_PlayerSettings.bindings.cs",
     "internal static extern TextureCompressionFormat GetDefaultTextureCompressionFormat(BuildTarget platform);"),
    ("SetArchitecture(NamedBuildTarget,int)", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static void SetArchitecture(NamedBuildTarget buildTarget, int architecture)"),
    ("GetArchitecture(NamedBuildTarget)", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static int GetArchitecture(NamedBuildTarget buildTarget)"),
    ("SetScriptingBackend(NamedBuildTarget)", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static void SetScriptingBackend(NamedBuildTarget buildTarget, ScriptingImplementation backend)"),
    ("SetIl2CppCompilerConfiguration(NamedBuildTarget)", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static void SetIl2CppCompilerConfiguration(NamedBuildTarget buildTarget, Il2CppCompilerConfiguration configuration)"),
    ("SetManagedStrippingLevel(NamedBuildTarget)", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static void SetManagedStrippingLevel(NamedBuildTarget buildTarget, ManagedStrippingLevel level)"),
    ("SetApiCompatibilityLevel(NamedBuildTarget)", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static void SetApiCompatibilityLevel(NamedBuildTarget buildTarget, ApiCompatibilityLevel value)"),
    ("SetApplicationIdentifier(NamedBuildTarget)", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static void SetApplicationIdentifier(NamedBuildTarget buildTarget, string identifier)"),
    ("GetApplicationIdentifier(NamedBuildTarget)", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static string GetApplicationIdentifier(NamedBuildTarget buildTarget)"),
    ("SetUseDefaultGraphicsAPIs", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static void SetUseDefaultGraphicsAPIs(BuildTarget platform, bool automatic)"),
    ("SetGraphicsAPIs", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static void SetGraphicsAPIs(BuildTarget platform, UnityEngine.Rendering.GraphicsDeviceType[] apis)"),
    ("GetGraphicsAPIs", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern UnityEngine.Rendering.GraphicsDeviceType[] GetGraphicsAPIs(BuildTarget platform)"),
    ("GetUseDefaultGraphicsAPIs", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern bool GetUseDefaultGraphicsAPIs(BuildTarget platform)"),
    ("statusBarHidden", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern bool statusBarHidden { get; set; }"),
    ("stripEngineCode", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern bool stripEngineCode { get; set; }"),
    ("allowUnsafeCode", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern bool allowUnsafeCode"),
    ("usePlayerLog", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern bool usePlayerLog { get; set; }"),
    ("colorSpace", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern ColorSpace colorSpace { get; set; }"),
    ("defaultInterfaceOrientation", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern UIOrientation defaultInterfaceOrientation { get; set; }"),
    ("allowedAutorotateToPortrait", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern bool allowedAutorotateToPortrait { get; set; }"),
    ("allowedAutorotateToPortraitUpsideDown", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern bool allowedAutorotateToPortraitUpsideDown { get; set; }"),
    ("allowedAutorotateToLandscapeRight", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern bool allowedAutorotateToLandscapeRight { get; set; }"),
    ("allowedAutorotateToLandscapeLeft", "Editor_Mono_PlayerSettings.bindings.cs",
     "public static extern bool allowedAutorotateToLandscapeLeft { get; set; }"),
    ("UIOrientation.AutoRotation=4", "Editor_Mono_PlayerSettings.bindings.cs",
     "AutoRotation = 4"),
    ("ScriptingImplementation.IL2CPP=1", "Editor_Mono_PlayerSettings.bindings.cs",
     "IL2CPP = 1,"),
    ("Il2CppCompilerConfiguration.Release=1", "Editor_Mono_PlayerSettings.bindings.cs",
     "Release = 1,"),
    ("ManagedStrippingLevel.Disabled=0", "Editor_Mono_PlayerSettings.bindings.cs",
     "Disabled = 0,"),
    ("ApiCompatibilityLevel.NET_Unity_4_8", "Editor_Mono_PlayerSettings.bindings.cs",
     "NET_Unity_4_8 = NET_4_6,"),
    ("ApiCompatibilityLevel.NET_4_6=3", "Editor_Mono_PlayerSettings.bindings.cs",
     "NET_4_6 = 3,"),
    ("TextureCompressionFormat.ASTC=3", "Editor_Mono_PlayerSettings.bindings.cs",
     "ASTC = 3,"),
    ("SplashScreen.backgroundColor", "PlayerSettingsSplashScreen.bindings.cs",
     "public static extern Color backgroundColor { get; set; }"),
    ("SplashScreen.show", "PlayerSettingsSplashScreen.bindings.cs",
     "public static extern bool show { get; set; }"),
    ("SplashScreen.showUnityLogo", "PlayerSettingsSplashScreen.bindings.cs",
     "public static extern bool showUnityLogo { get; set; }"),
    ("SplashScreen.unityLogoStyle", "PlayerSettingsSplashScreen.bindings.cs",
     "public static extern UnityLogoStyle unityLogoStyle { get; set; }"),
    ("UnityLogoStyle.LightOnDark=1", "PlayerSettingsSplashScreen.cs",
     "LightOnDark = 1"),
    ("iOSSdkVersion.DeviceSDK=988", "Editor_Mono_PlayerSettingsIOS.bindings.cs",
     "DeviceSDK = 988,"),
    ("iOSTargetDevice.iPhoneAndiPad=2", "Editor_Mono_PlayerSettingsIOS.bindings.cs",
     "iPhoneAndiPad = 2,"),
    ("iOS.requiresFullScreen", "Editor_Mono_PlayerSettingsIOS.bindings.cs",
     "public extern static bool requiresFullScreen"),
    ("iOS.targetOSVersionString", "Editor_Mono_PlayerSettingsIOS.bindings.cs",
     "public extern static string targetOSVersionString"),
    ("iOS.buildNumber", "Editor_Mono_PlayerSettingsIOS.bindings.cs",
     "public static string buildNumber"),
    ("iOS.sdkVersion property", "Editor_Mono_PlayerSettingsIOS.bindings.cs",
     "public static iOSSdkVersion sdkVersion"),
    ("iOS.appleEnableAutomaticSigning", "Editor_Mono_PlayerSettingsIOS.bindings.cs",
     "public static bool appleEnableAutomaticSigning"),
    ("iOS.appleDeveloperTeamID", "Editor_Mono_PlayerSettingsIOS.bindings.cs",
     "public static string appleDeveloperTeamID"),
    ("iOSAutomaticallySignValue.False=2", "Editor_Mono_PlayerSettingsIOS.bindings.cs",
     "AutomaticallySignValueFalse = 2"),
    ("AppleMobileArchitecture.ARM64=1", "Editor_Mono_PlayerSettingsIOS.bindings.cs",
     "ARM64 = 1 << 0,"),
    ("XcodeBuildConfig.Release=1", "Editor_Mono_EditorUserBuildSettings.bindings.cs",
     "Release = 1,"),
    ("EditorUserBuildSettings.iOSXcodeBuildConfig", "Editor_Mono_EditorUserBuildSettings.bindings.cs",
     "public static extern XcodeBuildConfig iOSXcodeBuildConfig"),
    ("BuildPlayerOptions.targetGroup", "Editor_Mono_BuildPipeline.bindings.cs",
     "public BuildTargetGroup targetGroup {get; set; }"),
    ("BuildPipeline.BuildPlayer(BuildPlayerOptions)", "Editor_Mono_BuildPipeline.bindings.cs",
     "public static BuildReport BuildPlayer(BuildPlayerOptions buildPlayerOptions)"),
    ("NamedBuildTarget.iOS", "NamedBuildTarget.cs",
     "public static readonly NamedBuildTarget iOS = new NamedBuildTarget(\"iPhone\");"),
    ("EditorBuildSettings.scenes", "Editor_Mono_EditorBuildSettings.bindings.cs",
     "EditorBuildSettingsScene[] scenes"),
]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def parse_expected_scenes(source):
    m = re.search(r"EXPECTED_SCENES\s*=\s*\((.*?)\)", source, re.S)
    if not m:
        return None
    return re.findall(r'"([^"]+)"', m.group(1))


def parse_drop_files(source):
    m = re.search(r"DROP_FILES\s*=\s*\{(.*?)\}", source, re.S)
    if not m:
        return None
    return re.findall(r'"([^"]+)"', m.group(1))


def find_line(path, snippet):
    if not path or not os.path.isfile(path):
        return None
    for i, line in enumerate(read_text(path).splitlines(), 1):
        if snippet in line:
            return i
    return None


def crosscheck(args):
    ci = os.path.abspath(args.ci_repo)
    project = os.path.abspath(args.project)
    zip_path = os.path.abspath(args.export_zip)
    out = {
        "schema": "taming.tam04.agent19.ci_crosscheck.v1",
        "ci_repo": ci,
        "project": project,
        "export_zip": zip_path,
        "errors": [],
        "notes": [],
        "ci_files": {},
        "prepare_project": {},
        "iosbuild": {},
        "workflow": {},
        "validate_taming_project": {},
        "csref": {},
    }
    errors = out["errors"]

    paths = {
        "prepare_project.py": os.path.join(ci, "scripts", "taming", "prepare_project.py"),
        "iOSBuild.cs": os.path.join(ci, "scripts", "taming", "iOSBuild.cs"),
        "validate_taming_project.py": os.path.join(ci, "scripts", "taming", "validate_taming_project.py"),
        "taming-ios.yml": os.path.join(ci, ".github", "workflows", "taming-ios.yml"),
        "apply_taming_overlay.py": os.path.join(ci, "scripts", "taming", "apply_taming_overlay.py"),
    }
    for name, p in paths.items():
        out["ci_files"][name] = {
            "path": p,
            "exists": os.path.isfile(p),
            "bytes": os.path.getsize(p) if os.path.isfile(p) else None,
            "sha256": sha256_file(p) if os.path.isfile(p) else None,
        }
        if not os.path.isfile(p):
            errors.append("CI file missing: " + name)
    try:
        head = os.popen('git -C "%s" rev-parse HEAD' % ci).read().strip()
        out["ci_repo_head"] = head
    except Exception:  # noqa: BLE001
        out["ci_repo_head"] = None

    prep_src = read_text(paths["prepare_project.py"])
    prep_scenes = parse_expected_scenes(prep_src) or []
    prep_drops = parse_drop_files(prep_src) or []
    m_ver = re.search(r'EXPECTED_UNITY_VERSION\s*=\s*"([^"]+)"', prep_src)
    prep_ver = m_ver.group(1) if m_ver else None
    m_target = re.search(r'EDITOR_SCRIPT_TARGET\s*=\s*"([^"]+)"', prep_src)
    editor_target = m_target.group(1) if m_target else None
    m_prefix = re.search(r'EXPORT_PREFIX\s*=\s*"([^"]+)"', prep_src)
    export_prefix = m_prefix.group(1) if m_prefix else None
    p = out["prepare_project"]
    p["expected_scenes"] = prep_scenes
    p["expected_unity_version"] = prep_ver
    p["drop_files"] = prep_drops
    p["editor_script_target"] = editor_target
    p["export_prefix"] = export_prefix
    if prep_scenes != EXPECTED_SCENES:
        errors.append("prepare_project.py EXPECTED_SCENES != expected 9-scene list")
    if prep_ver != EXPECTED_VERSION:
        errors.append("prepare_project.py EXPECTED_UNITY_VERSION != " + EXPECTED_VERSION)
    if sorted(prep_drops) != sorted(EXPECTED_DROP_BASES):
        errors.append("prepare_project.py DROP_FILES differs from expected bases: %r" % prep_drops)
    if export_prefix != EXPORT_PREFIX:
        errors.append("prepare_project.py EXPORT_PREFIX != " + EXPORT_PREFIX)

    # Export zip cross-check
    z = zipfile.ZipFile(zip_path)
    names = z.namelist()
    rel = [n[len(EXPORT_PREFIX):] for n in names if n.startswith(EXPORT_PREFIX) and not n.endswith("/")]
    rel_set = set(rel)
    out["export_zip_files_under_prefix"] = len(rel)
    if len(rel) < 1000:
        errors.append("export zip has too few files under %s: %d" % (EXPORT_PREFIX, len(rel)))
    ebs_zip = z.read(EXPORT_PREFIX + "ProjectSettings/EditorBuildSettings.asset").decode("utf-8", "replace")
    zip_scenes = re.findall(r"path: (Assets/[^\n]+\.unity)", ebs_zip)
    p["zip_build_scenes"] = zip_scenes
    if zip_scenes != prep_scenes:
        errors.append("export zip EditorBuildSettings scene list != prepare_project EXPECTED_SCENES")
    pv_zip = z.read(EXPORT_PREFIX + "ProjectSettings/ProjectVersion.txt").decode("utf-8", "replace")
    p["zip_project_version_file"] = pv_zip
    if "m_EditorVersion: " + EXPECTED_VERSION not in pv_zip:
        errors.append("export zip ProjectVersion.txt version mismatch")
    if "m_EditorVersionWithRevision" not in pv_zip:
        out["notes"].append(
            "export zip ProjectSettings/ProjectVersion.txt lacks m_EditorVersionWithRevision line "
            "(fixed by agent-19 patch)")
    drop_zip_presence = {}
    for base in EXPECTED_DROP_BASES:
        drop_zip_presence[base] = base in rel_set
    p["drop_files_present_in_export_zip"] = drop_zip_presence
    for base in EXPECTED_DROP_BASES:
        if not drop_zip_presence[base]:
            errors.append("expected duplicate export file not in zip: " + base)
    assemblyinfo_in_zip = sorted(x for x in rel if x.endswith("AssemblyInfo.cs"))
    p["assembly_info_files_in_zip"] = assemblyinfo_in_zip
    if assemblyinfo_in_zip != sorted(EXPECTED_DROP_BASES[:2]):
        errors.append("unexpected AssemblyInfo.cs set in export zip: %r" % assemblyinfo_in_zip)
    consent_in_zip = sorted(x for x in rel if "UnityConsentModule" in x)
    p["consent_files_in_zip"] = consent_in_zip
    if consent_in_zip != ["Assets/Plugins/UnityEngine.UnityConsentModule.dll",
                          "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta"]:
        errors.append("unexpected UnityConsentModule files in export zip: %r" % consent_in_zip)
    zip_dlls = sorted(x for x in rel if x.startswith("Assets/Plugins/") and "/" not in x[len("Assets/Plugins/"):] and x.endswith(".dll"))
    zip_dll_metas = sorted(x for x in rel if x.startswith("Assets/Plugins/") and "/" not in x[len("Assets/Plugins/"):] and x.endswith(".dll.meta"))
    zip_plugins_disabled = 0
    for x in zip_dll_metas:
        txt = z.read(EXPORT_PREFIX + x).decode("utf-8", "replace")
        if re.search(r"\n    Editor:\n      enabled: 0", txt.replace("\r\n", "\n")):
            zip_plugins_disabled += 1
    p["zip_plugin_dlls"] = len(zip_dlls)
    p["zip_plugin_dll_metas"] = len(zip_dll_metas)
    p["zip_plugin_metas_editor_disabled"] = zip_plugins_disabled
    if len(zip_dlls) != 25:
        errors.append("expected 25 plugin DLLs in export zip, got %d" % len(zip_dlls))
    if zip_plugins_disabled != len(zip_dll_metas):
        errors.append("not every export plugin meta is Editor-disabled: %d/%d"
                      % (zip_plugins_disabled, len(zip_dll_metas)))

    # Prepared project cross-check
    for base in EXPECTED_DROP_BASES:
        for suffix in ("", ".meta"):
            if os.path.exists(os.path.join(project, *base.split("/")) + suffix):
                errors.append("dropped file still present in prepared project: %s%s" % (base, suffix))
    proj_plugin_dlls = []
    proj_plugin_metas = []
    proj_disabled = []
    proj_enabled = []
    plugins_dir = os.path.join(project, "Assets", "Plugins")
    for name in sorted(os.listdir(plugins_dir)):
        full = os.path.join(plugins_dir, name)
        if os.path.isfile(full) and name.endswith(".dll"):
            proj_plugin_dlls.append(name)
        if os.path.isfile(full) and name.endswith(".dll.meta"):
            proj_plugin_metas.append(name)
            txt = read_text(full).replace("\r\n", "\n")
            if re.search(r"\n    Editor:\n      enabled: 0\n", txt):
                proj_disabled.append(name)
            elif re.search(r"\n    Editor:\n      enabled: 1\n", txt):
                proj_enabled.append(name)
    p["project_plugin_dlls"] = len(proj_plugin_dlls)
    p["project_plugin_metas"] = len(proj_plugin_metas)
    p["project_plugin_metas_editor_enabled"] = len(proj_enabled)
    p["project_plugin_metas_editor_disabled"] = len(proj_disabled)
    if len(proj_plugin_dlls) != 24 or len(proj_plugin_metas) != 24:
        errors.append("prepared project should have 24 plugin DLLs+metas, got %d/%d"
                      % (len(proj_plugin_dlls), len(proj_plugin_metas)))
    if proj_disabled:
        errors.append("prepared project has Editor-disabled plugin metas: %r" % proj_disabled)
    if len(proj_enabled) != len(proj_plugin_metas):
        errors.append("not every prepared plugin meta has Editor enabled: 1")
    editor_installed = os.path.join(project, *editor_target.split("/")) if editor_target else None
    p["installed_editor_script"] = editor_installed.replace(os.sep, "/") if editor_installed else None
    p["editor_script_sha256_matches_ci"] = (
        bool(editor_installed) and os.path.isfile(editor_installed)
        and sha256_file(editor_installed) == out["ci_files"]["iOSBuild.cs"]["sha256"]
    )
    if not p["editor_script_sha256_matches_ci"]:
        errors.append("installed Assets/Editor/iOSBuild.cs differs from CI scripts/taming/iOSBuild.cs")
    # Counts
    counts = {"scripts_cs": 0, "firstpass_cs": 0, "editor_cs": 0, "all_cs": 0,
              "scenes": 0, "missing_cs_meta": 0,
              "missing_cs_meta_top": {"Assets/Scripts/Assembly-CSharp/": 0,
                                      "Assets/Plugins/Assembly-CSharp-firstpass/": 0,
                                      "Assets/Editor/": 0}}
    for root, dirs, files in os.walk(os.path.join(project, "Assets")):
        for name in files:
            full = os.path.join(root, name)
            rp = os.path.relpath(full, project).replace(os.sep, "/")
            if name.endswith(".cs"):
                counts["all_cs"] += 1
                if rp.startswith("Assets/Scripts/") and not rp.startswith("Assets/Scripts/Assembly-CSharp-firstpass/"):
                    counts["scripts_cs"] += 1
                if rp.startswith("Assets/Plugins/Assembly-CSharp-firstpass/"):
                    counts["firstpass_cs"] += 1
                if rp.startswith("Assets/Editor/"):
                    counts["editor_cs"] += 1
                if not os.path.isfile(full + ".meta"):
                    counts["missing_cs_meta"] += 1
                    for prefix in counts["missing_cs_meta_top"]:
                        if rp.startswith(prefix):
                            counts["missing_cs_meta_top"][prefix] += 1
            if name.endswith(".unity"):
                counts["scenes"] += 1
    p["project_counts"] = counts
    if counts["scenes"] != 9:
        errors.append("prepared project scene count %d != 9" % counts["scenes"])
    if counts["all_cs"] != counts["scripts_cs"] + counts["firstpass_cs"] + counts["editor_cs"]:
        errors.append("unclassified .cs files present: all=%d scripts=%d firstpass=%d editor=%d"
                      % (counts["all_cs"], counts["scripts_cs"], counts["firstpass_cs"], counts["editor_cs"]))

    # iOSBuild.cs constants + source calls
    ib = read_text(paths["iOSBuild.cs"])
    ib_out = out["iosbuild"]
    for key in ("DefaultBundleId", "DefaultVersion", "DefaultBuildNumber", "DefaultTargetOs",
                "DefaultProductName", "DefaultCompanyName"):
        m = re.search(r'private const string %s\s*=\s*"([^"]*)"' % key, ib)
        ib_out[key] = m.group(1) if m else None
    m = re.search(r"private const int ExpectedSceneCount\s*=\s*(\d+)", ib)
    ib_out["ExpectedSceneCount"] = int(m.group(1)) if m else None
    expect_consts = {
        "DefaultBundleId": "com.warumiyo.tamingmassageparlor",
        "DefaultVersion": "1.0.0",
        "DefaultBuildNumber": "1",
        "DefaultTargetOs": "15.0",
        "DefaultProductName": "The Taming Massage Parlor - Arin Demo",
        "DefaultCompanyName": "Warumiyo",
        "ExpectedSceneCount": 9,
    }
    for k, v in expect_consts.items():
        if ib_out.get(k) != v:
            errors.append("iOSBuild.cs %s=%r expected %r" % (k, ib_out.get(k), v))
    call_checks = []
    for snippet in IOSBUILD_SOURCE_CALLS:
        line = find_line(paths["iOSBuild.cs"], snippet)
        call_checks.append({"snippet": snippet, "found": line is not None, "line": line})
        if line is None:
            errors.append("iOSBuild.cs missing expected call: " + snippet)
    ib_out["source_call_checks"] = call_checks
    ib_out["source_call_checks_total"] = len(call_checks)
    ib_out["source_call_checks_passed"] = sum(1 for c in call_checks if c["found"])

    # Workflow cross-check
    wf = read_text(paths["taming-ios.yml"])
    wf_out = out["workflow"]
    wf_checks = [
        ("execute PrepareProject", "-executeMethod iOSBuild.PrepareProject"),
        ("execute Build", "-executeMethod iOSBuild.Build"),
        ("IOS_TARGET_OS 15.0", 'IOS_TARGET_OS: "15.0"'),
        ("bundle id default", "default: com.warumiyo.tamingmassageparlor"),
        ("version default", "default: 1.0.0"),
        ("build number default", 'default: "1"'),
        ("log marker verify", "[iOSBuild] Verified configured iOS PlayerSettings."),
        ("log marker xcode", "[iOSBuild] Exported Xcode project:"),
        ("Info.plist landscape right", "UIInterfaceOrientationLandscapeRight"),
        ("Info.plist landscape left", "UIInterfaceOrientationLandscapeLeft"),
        ("Info.plist fullscreen", "set_bool UIRequiresFullScreen true"),
        ("Info.plist statusbar", "set_bool UIStatusBarHidden true"),
        ("Info.plist min OS check", "GOT_MIN_OS"),
        ("validate_taming_project call", "validate_taming_project.py UnityProject --json-out project-preflight.json"),
    ]
    wf_checks_out = []
    for name, snippet in wf_checks:
        line = find_line(paths["taming-ios.yml"], snippet)
        wf_checks_out.append({"check": name, "found": line is not None, "line": line})
        if line is None:
            errors.append("taming-ios.yml missing expected content: %s (%r)" % (name, snippet))
    wf_out["checks"] = wf_checks_out
    wf_out["checks_passed"] = sum(1 for c in wf_checks_out if c["found"])
    wf_out["checks_total"] = len(wf_checks_out)
    m_run = re.search(r"^\s+export_run_id:\s*\n(?:.*\n)*?\s+default:\s*\"(\d+)\"", wf, re.M)
    wf_out["default_export_run_id"] = m_run.group(1) if m_run else None
    if wf_out["default_export_run_id"] == "52746669712":
        out["notes"].append(
            "taming-ios.yml default export_run_id input is still the old Dummy-heavy run "
            "52746669712; dispatch with 52768422933 (real ILSpy-11.3 export) or update the default in CI repo")
    ib_log_markers = [
        "[iOSBuild] Verified configured iOS PlayerSettings.",
        "[iOSBuild] Exported Xcode project:",
    ]
    wf_out["iosbuild_log_markers_in_source"] = {
        mk: (mk.replace("[iOSBuild] ", "") in ib or mk in ib) for mk in ib_log_markers
    }
    wf_out["iosbuild_log_markers_in_source"]["Verified configured"] = (
        "Verified configured iOS PlayerSettings." in ib)
    wf_out["iosbuild_log_markers_in_source"]["Exported Xcode project"] = (
        "Exported Xcode project:" in ib)
    if not wf_out["iosbuild_log_markers_in_source"]["Verified configured"]:
        errors.append("iOSBuild.cs does not log the workflow's expected verification marker")
    if not wf_out["iosbuild_log_markers_in_source"]["Exported Xcode project"]:
        errors.append("iOSBuild.cs does not log the workflow's expected Xcode marker")

    # validate_taming_project.py gaps
    vt = read_text(paths["validate_taming_project.py"])
    v_out = out["validate_taming_project"]
    v_out["expected_scenes"] = parse_expected_scenes(vt)
    if v_out["expected_scenes"] != prep_scenes:
        errors.append("validate_taming_project.py EXPECTED_SCENES != prepare_project.py")
    v_out["has_scene_guid_check"] = bool(re.search(r"guid", vt))
    v_out["has_revision_line_check"] = "m_EditorVersionWithRevision" in vt
    v_out["has_exact_scene_guid_validation"] = bool(
        re.search(r"meta.*guid|guid.*meta", vt, re.I))
    gaps = []
    if not v_out["has_exact_scene_guid_validation"]:
        gaps.append(
            "validate_taming_project.py validates build-list path/file/.meta presence but not "
            "EditorBuildSettings guid == scene .meta guid (lines 109-126)")
    if not v_out["has_revision_line_check"]:
        gaps.append(
            "validate_taming_project.py checks m_EditorVersion only (lines 82-91), not "
            "m_EditorVersionWithRevision")
    v_out["hardening_gaps"] = gaps
    for g in gaps:
        out["notes"].append("hardening gap: " + g)

    # UnityCsReference API surface cross-check (optional)
    cs = out["csref"]
    if args.csref_dir:
        csdir = os.path.abspath(args.csref_dir)
        cs["dir"] = csdir
        checks = []
        for cid, fname, snippet in CSREF_CHECKS:
            fpath = os.path.join(csdir, fname)
            line = find_line(fpath, snippet)
            checks.append({
                "id": cid,
                "file": fname,
                "snippet": snippet,
                "found": line is not None,
                "line": line,
            })
            if line is None:
                errors.append("UnityCsReference check failed: %s (%s: %r)" % (cid, fname, snippet))
        cs["checks"] = checks
        cs["total"] = len(checks)
        cs["passed"] = sum(1 for c in checks if c["found"])
        cs["source"] = "UnityCsReference branch 6000.0 (raw.githubusercontent.com/Unity-Technologies/UnityCsReference/6000.0)"
    else:
        cs["skipped"] = "--csref-dir not provided"

    out["ok"] = not errors
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", required=True)
    parser.add_argument("--ci-repo", required=True)
    parser.add_argument("--export-zip", required=True)
    parser.add_argument("--csref-dir", default=None)
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)
    try:
        result = crosscheck(args)
    except Exception as exc:  # noqa: BLE001
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    if args.json_out:
        out_p = os.path.abspath(args.json_out)
        os.makedirs(os.path.dirname(out_p), exist_ok=True)
        with open(out_p, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(result, handle, indent=2, sort_keys=True)
            handle.write("\n")
    print("[agent19-crosscheck] ok=%s errors=%d notes=%d" % (
        result["ok"], len(result["errors"]), len(result["notes"])))
    pp = result["prepare_project"]
    print("[agent19-crosscheck] export=%d files, zip_dlls=%d->project=%d, metas enabled=%d/%d, editor_script_match=%s"
          % (result.get("export_zip_files_under_prefix", 0),
             pp.get("zip_plugin_dlls", 0), pp.get("project_plugin_dlls", 0),
             pp.get("project_plugin_metas_editor_enabled", 0), pp.get("project_plugin_metas", 0),
             pp.get("editor_script_sha256_matches_ci")))
    print("[agent19-crosscheck] counts=%s" % pp.get("project_counts"))
    ib = result["iosbuild"]
    print("[agent19-crosscheck] iOSBuild calls=%d/%d constants=%s"
          % (ib.get("source_call_checks_passed"), ib.get("source_call_checks_total"),
             {k: ib.get(k) for k in ("DefaultBundleId", "DefaultVersion", "DefaultTargetOs", "ExpectedSceneCount")}))
    wf = result["workflow"]
    print("[agent19-crosscheck] workflow checks=%d/%d default_export_run_id=%s"
          % (wf.get("checks_passed"), wf.get("checks_total"), wf.get("default_export_run_id")))
    cs = result["csref"]
    if "total" in cs:
        print("[agent19-crosscheck] UnityCsReference API checks=%d/%d" % (cs["passed"], cs["total"]))
    for n in result["notes"]:
        print("  NOTE: " + n)
    for e in result["errors"]:
        print("  FAIL: " + e)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
