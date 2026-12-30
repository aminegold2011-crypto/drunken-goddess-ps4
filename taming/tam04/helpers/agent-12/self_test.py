#!/usr/bin/env python3
"""Self-test for verify_project_config.py (agent-12 tam04 helper verifier).

Builds minimal synthetic fixtures from a prepared export (patched ProjectSettings.asset, spec-derived
scenes/manifest/plugin metas, original runtime PerformanceTestRunInfo.json), asserts:
  * baseline audit of the prepared source project: exit 0, 67 checks = 47 PASS + 20 PENDING + 0 FAIL
  * final mode on the unpatched source project: exit 1 with exactly the 20 pending checks failing
  * CRLF-normalized iOSBuild.cs fixture passes; synthetic owner-conformant final-state fixture: exit 0, 67/67 PASS
  * 27 negative mutations (each must exit 1 and report the expected check id(s))
  * optional --final-project: real prepared+overlaid project (agent-56 overlay) passes 67/67 and matches
    the owner-delivered file hashes recorded in expected_project_config.json

Stdlib only; writes only to a temporary directory.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_VERIFIER = os.path.join(HERE, "verify_project_config.py")
DEFAULT_SPEC = os.path.join(HERE, "expected_project_config.json")

PLUGIN_META_TEMPLATE = """fileFormatVersion: 2
guid: {guid}
timeCreated: 1798640795
licenseType: Free
PluginImporter:
  serializedVersion: 3
  externalObjects: {{}}
  iconMap: {{}}
  executionOrder: {{}}
  defineConstraints: []
  isPreloaded: 0
  isOverridable: 0
  isExplicitlyReferenced: 0
  validateReferences: 0
  platformData:
    Any:
      enabled: 1
      settings: {{}}
    Editor:
      enabled: 1
      settings:
        DefaultValueInitialized: true
  output:
    dllType: 0
    scriptingRuntimeVersion: 0
  userData:
  assetBundleName:
  assetBundleVariant:
"""


def read_text(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return f.read()


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def sub_once(text, old, new):
    count = text.count(old)
    if count != 1:
        raise AssertionError("fixture patch expected exactly 1 occurrence of %r, got %d" % (old[:80], count))
    return text.replace(old, new)


def patched_project_settings(source_text):
    text = source_text.replace("\r\n", "\n").replace("\r", "\n")
    edits = [
        ("  iPhoneSdkVersion: 0\n", "  iPhoneSdkVersion: 988\n"),
        ("  iOSTargetOSVersionString:\n", "  iOSTargetOSVersionString: 15.0\n"),
        ("  uIRequiresFullScreen: 0\n", "  uIRequiresFullScreen: 1\n"),
        ("  uIStatusBarHidden: 0\n", "  uIStatusBarHidden: 1\n"),
        ("  allowedAutorotateToPortrait: 1\n", "  allowedAutorotateToPortrait: 0\n"),
        ("  allowedAutorotateToPortraitUpsideDown: 1\n", "  allowedAutorotateToPortraitUpsideDown: 0\n"),
        ("  applicationIdentifier: {}\n",
         "  applicationIdentifier:\n    iPhone: com.warumiyo.tamingmassageparlor\n"),
        ("  buildNumber: {}\n", "  buildNumber:\n    iPhone: 1\n"),
        ("  appleEnableAutomaticSigning: 0\n", "  appleEnableAutomaticSigning: 2\n"),
        ("  overrideDefaultApplicationIdentifier: 0\n", "  overrideDefaultApplicationIdentifier: 1\n"),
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
        ("  apiCompatibilityLevelPerPlatform: {}\n", "  apiCompatibilityLevelPerPlatform:\n    iPhone: 3\n"),
    ]
    for old, new in edits:
        text = sub_once(text, old, new)
    return text


def build_fixture(source_project, spec, dst):
    os.makedirs(dst, exist_ok=True)
    src_ps = read_text(os.path.join(source_project, "ProjectSettings", "ProjectSettings.asset"))
    write_text(os.path.join(dst, "ProjectSettings", "ProjectSettings.asset"), patched_project_settings(src_ps))

    pv = spec["project_version"]
    write_text(
        os.path.join(dst, "ProjectSettings", "ProjectVersion.txt"),
        pv["expected_version_line"] + "\n" + pv["expected_revision_line"] + "\n",
    )

    bs = spec["build_scenes"]
    lines = [
        "%YAML 1.1",
        "%TAG !u! tag:unity3d.com,2011:",
        "--- !u!1045 &1",
        "EditorBuildSettings:",
        "  serializedVersion: 2",
        "  m_ObjectHideFlags: 0",
        "  m_Scenes:",
    ]
    for s in bs["expected"]:
        lines += ["  - enabled: 1", "    path: " + s["path"], "    guid: " + s["guid"]]
    lines += ["  m_configObjects: {}", "  m_UseUCBPForAssetBundles: 0", ""]
    write_text(os.path.join(dst, "ProjectSettings", "EditorBuildSettings.asset"), "\n".join(lines))

    for s in bs["expected"]:
        scene_path = os.path.join(dst, *s["path"].split("/"))
        write_text(scene_path, "%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!29 &1\nOcclusionCullingSettings:\n  serializedVersion: 2\n")
        write_text(scene_path + ".meta", "fileFormatVersion: 2\nguid: %s\nDefaultImporter:\n  userData:\n" % s["guid"])

    # pinned iOSBuild.cs hook + original runtime dependency list
    for rel in (spec["editor_script"]["path"], spec["manifest"]["runtime_dependency_source"]):
        src = os.path.join(source_project, *rel.split("/"))
        dstf = os.path.join(dst, *rel.split("/"))
        os.makedirs(os.path.dirname(dstf), exist_ok=True)
        shutil.copyfile(src, dstf)

    ms = spec["manifest"]
    deps = {m: ms["module_version"] for m in ms["expected_modules"]}
    write_text(os.path.join(dst, "Packages", "manifest.json"), json.dumps({"dependencies": deps}, indent=2) + "\n")

    pdir = os.path.join(dst, *ms["plugin_dir"].split("/"))
    os.makedirs(pdir, exist_ok=True)
    for dll in ms["plugin_dlls"]:
        with open(os.path.join(pdir, dll), "wb") as f:
            f.write(b"fixture-placeholder-for-verifier-inventory\n")
        write_text(os.path.join(pdir, dll + ".meta"), PLUGIN_META_TEMPLATE.format(guid=ms["plugin_dll_guids"][dll]))


def run_verifier(verifier, project, mode, json_path):
    cmd = [sys.executable, verifier, "--project", project, "--mode", mode, "--json", json_path]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if not os.path.isfile(json_path):
        raise AssertionError("verifier did not write JSON report (rc=%d)\nstdout=%s\nstderr=%s" % (proc.returncode, proc.stdout, proc.stderr))
    report = json.loads(read_text(json_path))
    return proc.returncode, report


def failed_ids(report):
    return {c["id"] for c in report["checks"] if c["status"] == "FAIL"}


def pending_ids(report):
    return [c["id"] for c in report["checks"] if c["status"] == "PENDING"]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Self-test for tam04 helper verifier")
    ap.add_argument("--project", required=True, help="prepared baseline Unity project for export run 52768422933 (artifact 18249570915)")
    ap.add_argument("--final-project", default=None, help="optional prepared+overlaid final project to verify in final mode")
    ap.add_argument("--verifier", default=DEFAULT_VERIFIER)
    ap.add_argument("--spec", default=DEFAULT_SPEC)
    args = ap.parse_args(argv)

    spec = json.loads(read_text(args.spec))
    tmp_root = tempfile.mkdtemp(prefix="tam04-a12-selftest-")
    results = []
    try:
        def check(name, cond, detail=""):
            results.append((name, bool(cond), detail))
            print("[%s] %s%s" % ("PASS" if cond else "FAIL", name, (" - " + detail) if detail and not cond else ""))

        # 1. baseline audit on the prepared source project
        base_json = os.path.join(tmp_root, "baseline.json")
        rc, base_report = run_verifier(args.verifier, args.project, "baseline", base_json)
        s = base_report["summary"]
        pids = pending_ids(base_report)
        check("baseline.source.rc0", rc == 0, "rc=%d" % rc)
        check("baseline.source.summary", s == {"pass": 47, "fail": 0, "pending": 20, "checks": 67, "info": 4}, "summary=%s" % s)
        check("baseline.source.pending_unique", len(pids) == 20 and len(set(pids)) == 20, "pending=%d unique=%d" % (len(pids), len(set(pids))))

        # 2. final mode on the unpatched source must fail with exactly the pending checks
        src_final_json = os.path.join(tmp_root, "source_final.json")
        rc, src_final_report = run_verifier(args.verifier, args.project, "final", src_final_json)
        got = failed_ids(src_final_report)
        check("source.final.rc1", rc == 1, "rc=%d" % rc)
        check("source.final.failed_equals_pending", got == set(pids), "failed=%d expected=%d missing=%s extra=%s" % (
            len(got), len(pids), sorted(set(pids) - got), sorted(got - set(pids))))

        # 3. synthetic compliant final fixture
        def case(name, mutator=None):
            d = os.path.join(tmp_root, name)
            build_fixture(args.project, spec, d)
            if mutator:
                mutator(d)
            return run_verifier(args.verifier, d, "final", os.path.join(tmp_root, name + ".json"))

        rc, report = case("final_ok")
        s = report["summary"]
        check("final.fixture.rc0", rc == 0, "rc=%d failed=%s" % (rc, sorted(failed_ids(report))))
        check("final.fixture.all_pass", s["fail"] == 0 and s["pending"] == 0 and s["pass"] == 67 and s["checks"] == 67, "summary=%s" % s)
        check("final.fixture.check_count", s["checks"] == 67, "checks=%d" % s["checks"])

        # 3b. CRLF checkout of Assets/Editor/iOSBuild.cs (Windows git core.autocrlf=true) must still pass
        def mut_iosbuild_crlf(d):
            p = os.path.join(d, *spec["editor_script"]["path"].split("/"))
            with open(p, "rb") as f:
                raw = f.read()
            raw = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n").replace(b"\n", b"\r\n")
            with open(p, "wb") as f:
                f.write(raw)
        rc, report = case("final_iosbuild_crlf", mut_iosbuild_crlf)
        s = report["summary"]
        check("pos.iosbuild_crlf_accepted", rc == 0 and s["fail"] == 0 and s["pending"] == 0 and s["pass"] == 67, "rc=%d summary=%s" % (rc, s))

        # 4. negative mutations (each must fail, exit 1, with the expected check id(s))
        def mut_edit(rel, old, new):
            def _m(d):
                p = os.path.join(d, *rel.split("/"))
                write_text(p, sub_once(read_text(p).replace("\r\n", "\n"), old, new))
            return _m

        def mut_manifest_edit(fn):
            def _m(d):
                p = os.path.join(d, "Packages", "manifest.json")
                doc = json.loads(read_text(p))
                fn(doc["dependencies"])
                write_text(p, json.dumps(doc, indent=2) + "\n")
            return _m

        def mut_manifest_raw(old, new):
            def _m(d):
                p = os.path.join(d, "Packages", "manifest.json")
                write_text(p, sub_once(read_text(p).replace("\r\n", "\n"), old, new))
            return _m

        def mut_break_manifest(d):
            write_text(os.path.join(d, "Packages", "manifest.json"), "{ not valid json")

        def mut_plugin_meta(dll, old, new):
            def _m(d):
                p = os.path.join(d, *spec["manifest"]["plugin_dir"].split("/"), dll + ".meta")
                write_text(p, sub_once(read_text(p).replace("\r\n", "\n"), old, new))
            return _m

        def mut_extra_dll(d):
            pdir = os.path.join(d, *spec["manifest"]["plugin_dir"].split("/"))
            with open(os.path.join(pdir, "Unity.Custom.dll"), "wb") as f:
                f.write(b"extra")
            write_text(os.path.join(pdir, "Unity.Custom.dll.meta"), PLUGIN_META_TEMPLATE.format(guid="0123456789abcdef0123456789abcdef"))

        def mut_missing_dll(d):
            pdir = os.path.join(d, *spec["manifest"]["plugin_dir"].split("/"))
            os.remove(os.path.join(pdir, "spine-unity.dll"))

        def mut_duplicate_meta_guid(d):
            guid = spec["manifest"]["plugin_dll_guids"]["DOTween.dll"]
            write_text(os.path.join(d, "Assets", "Extra.txt.meta"), "fileFormatVersion: 2\nguid: %s\nDefaultImporter:\n  userData:\n" % guid)

        def mut_unresolved_plugin_ref(d):
            guid = spec["manifest"]["plugin_dll_guids"]["DOTween.dll"]
            write_text(os.path.join(d, "Assets", "TestRef.prefab"),
                       "--- !u!114 &1\nMonoBehaviour:\n  m_Script: {fileID: 11500000, guid: %s, type: 3}\n" % guid)
            pdir = os.path.join(d, *spec["manifest"]["plugin_dir"].split("/"))
            os.remove(os.path.join(pdir, "DOTween.dll.meta"))

        def mut_runtime_info_drop_module(d):
            p = os.path.join(d, "Assets", "Resources", "PerformanceTestRunInfo.json")
            doc = json.loads(read_text(p))
            doc["Dependencies"] = [x for x in doc["Dependencies"] if not x.startswith("com.unity.modules.accessibility@")]
            write_text(p, json.dumps(doc, indent=2) + "\n")

        def mut_orphan_meta(d):
            write_text(os.path.join(d, "Assets", "OrphanScript.cs.meta"),
                       "fileFormatVersion: 2\nguid: 0123456789abcdef0123456789abcdef\nMonoImporter:\n  userData:\n")

        negatives = [
            ("neg.iosbuild_tampered", mut_edit("Assets/Editor/iOSBuild.cs", "public static class iOSBuild", "public static class iOSBuild "), ["editor_script.sha256"]),
            ("neg.low_sdk", mut_edit("ProjectSettings/ProjectSettings.asset", "  iPhoneSdkVersion: 988\n", "  iPhoneSdkVersion: 0\n"), ["PS.iPhoneSdkVersion"]),
            ("neg.noncanonical_ios_key", mut_edit("ProjectSettings/ProjectSettings.asset", "    iPhone: com.warumiyo.tamingmassageparlor\n", "    iOS: com.warumiyo.tamingmassageparlor\n"), ["PS.applicationIdentifier.iPhone"]),
            ("neg.signing_zero", mut_edit("ProjectSettings/ProjectSettings.asset", "  appleEnableAutomaticSigning: 2\n", "  appleEnableAutomaticSigning: 0\n"), ["PS.appleEnableAutomaticSigning"]),
            ("neg.override_bundle_default", mut_edit("ProjectSettings/ProjectSettings.asset", "  overrideDefaultApplicationIdentifier: 1\n", "  overrideDefaultApplicationIdentifier: 0\n"), ["PS.overrideDefaultApplicationIdentifier"]),
            ("neg.il2cpp_debug_zero", mut_edit("ProjectSettings/ProjectSettings.asset", "  il2cppCompilerConfiguration:\n    iPhone: 1\n", "  il2cppCompilerConfiguration:\n    iPhone: 0\n"), ["PS.il2cppCompilerConfiguration.iPhone"]),
            ("neg.graphics_api_auto", mut_edit("ProjectSettings/ProjectSettings.asset", "    m_APIs: 10000000\n    m_Automatic: 0\n", "    m_APIs: 10000000\n    m_Automatic: 1\n"), ["PS.m_BuildTargetGraphicsAPIs.iOSSupport"]),
            ("neg.texture_format", mut_edit("ProjectSettings/ProjectSettings.asset", "    m_Formats: 03000000\n", "    m_Formats: 01000000\n"), ["PS.m_BuildTargetDefaultTextureCompressionFormat.iOS"]),
            ("neg.legacy_key", mut_edit("ProjectSettings/ProjectSettings.asset", "  defaultScreenOrientation: 4\n", "  defaultScreenOrientation: 4\n  defaultInterfaceOrientation: 4\n"), ["PS.forbidden.defaultInterfaceOrientation"]),
            ("neg.no_revision", mut_edit("ProjectSettings/ProjectVersion.txt", "\nm_EditorVersionWithRevision: 6000.0.85f1 (ee7790f1426a)", ""), ["project_version.revision"]),
            ("neg.bad_scene_guid", mut_edit("Assets/Scenes/OpeningTitle.unity.meta", "guid: 81866990987eef34983fafeec4bb09c9", "guid: 00000000000000000000000000000000"), ["build_scenes.guid.OpeningTitle"]),
            ("neg.missing_module", mut_manifest_edit(lambda deps: deps.pop("com.unity.modules.accessibility")), ["manifest.module_inventory_exact", "manifest.runtime_module_set_crosscheck"]),
            ("neg.module_wrong_version", mut_manifest_edit(lambda deps: deps.__setitem__("com.unity.modules.accessibility", "1.0.1")), ["manifest.module_inventory_exact", "manifest.runtime_module_set_crosscheck"]),
            ("neg.non_module_package", mut_manifest_edit(lambda deps: deps.__setitem__("com.unity.ugui", "2.0.0")), ["manifest.no_non_module_dependencies", "manifest.no_duplicate_package_assemblies"]),
            ("neg.forbidden_textmeshpro", mut_manifest_edit(lambda deps: deps.__setitem__("com.unity.textmeshpro", "3.2.0-pre.15")), ["manifest.no_non_module_dependencies"]),
            ("neg.floating_pin", mut_manifest_edit(lambda deps: deps.__setitem__("com.example.unpinned", "*")), ["manifest.version_pins_exact", "manifest.no_non_module_dependencies"]),
            ("neg.file_pin", mut_manifest_edit(lambda deps: deps.__setitem__("com.unity.modules.video", "file:../video")), ["manifest.version_pins_exact", "manifest.module_inventory_exact"]),
            ("neg.plugin_editor_disabled", mut_plugin_meta("DOTween.dll", "    Editor:\n      enabled: 1\n", "    Editor:\n      enabled: 0\n"), ["manifest.plugin_meta_importer_enabled"]),
            ("neg.plugin_wrong_guid", mut_plugin_meta("DOTween.dll", "guid: 9684ab7ac98f2cc8be57bb5146ddf8ea\n", "guid: 00000000000000000000000000000000\n"), ["manifest.plugin_metas_expected_guids", "manifest.plugin_meta_guid_formula"]),
            ("neg.extra_plugin_dll", mut_extra_dll, ["manifest.plugin_inventory_exact"]),
            ("neg.missing_plugin_dll", mut_missing_dll, ["manifest.plugin_inventory_exact", "manifest.plugin_metas_expected_guids"]),
            ("neg.duplicate_meta_guid", mut_duplicate_meta_guid, ["manifest.assets_meta_guids_unique"]),
            ("neg.unresolved_plugin_ref", mut_unresolved_plugin_ref, ["manifest.plugin_guid_references_resolve", "manifest.plugin_metas_expected_guids"]),
            ("neg.runtime_info_drop_module", mut_runtime_info_drop_module, ["manifest.runtime_module_set_crosscheck"]),
            ("neg.malformed_manifest", mut_break_manifest, ["manifest.file"]),
            ("neg.duplicate_json_keys", mut_manifest_raw('    "com.unity.modules.video": "1.0.0"', '    "com.unity.modules.video": "1.0.0",\n    "com.unity.modules.video": "1.0.0"'), ["manifest.no_duplicate_keys"]),
            ("neg.orphan_meta", mut_orphan_meta, ["manifest.meta_targets_exist"]),
        ]
        for name, mutator, expect_ids in negatives:
            rc, report = case(name, mutator)
            got = failed_ids(report)
            missing = [i for i in expect_ids if i not in got]
            check(name, rc == 1 and not missing, "rc=%d missing=%s failed=%s" % (rc, missing, sorted(got)))

        # 5. optional real prepared+overlaid final project
        if args.final_project:
            fin_json = os.path.join(tmp_root, "final_project.json")
            rc, report = run_verifier(args.verifier, args.final_project, "final", fin_json)
            s = report["summary"]
            info = next((i for i in report["info"] if i["id"] == "info.owner_delivered_overlay"), {})
            data = info.get("data", {})
            check("final.project.rc0", rc == 0, "rc=%d failed=%s" % (rc, sorted(failed_ids(report))))
            check("final.project.all_pass", s["fail"] == 0 and s["pending"] == 0 and s["pass"] == 67 and s["checks"] == 67, "summary=%s" % s)
            check("final.project.owner_hashes", data.get("all_match") is True and data.get("hash_matches") == data.get("hash_total") == 6, "owner overlay info=%s" % data)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    failed = [r for r in results if not r[1]]
    print("selftest: %d/%d subtests passed" % (len(results) - len(failed), len(results)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
