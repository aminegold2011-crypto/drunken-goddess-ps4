#!/usr/bin/env python3
"""Unit/regression tests for the Taming CI patch set (stdlib unittest).

Run from anywhere:
  python -m unittest discover -s taming/ci/tests -v
"""
import importlib.util
import json
import os
import plistlib
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = Path(os.environ.get("TAMING_CI_SCRIPTS", HERE.parent / "files" / "scripts" / "taming"))
WORKFLOW = HERE.parent / "files" / ".github" / "workflows" / "taming-ios.yml"


def load_module(name, filename):
    path = SCRIPTS / filename
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


APPLY = load_module("apply_taming_overlay", "apply_taming_overlay.py")
VALIDATE = load_module("validate_taming_project", "validate_taming_project.py")
VERIFY = load_module("verify_ipa", "verify_ipa.py")

EXPECTED_SCENES = VALIDATE.EXPECTED_SCENES


def make_project(root):
    """Create a minimal clean Taming-like Unity project under root."""
    root = Path(root)
    (root / "ProjectSettings").mkdir(parents=True, exist_ok=True)
    (root / "Packages").mkdir(parents=True, exist_ok=True)
    (root / "Assets" / "Editor").mkdir(parents=True, exist_ok=True)
    (root / "Assets" / "Plugins").mkdir(parents=True, exist_ok=True)
    (root / "Assets" / "Scripts" / "Assembly-CSharp").mkdir(parents=True, exist_ok=True)
    (root / "ProjectSettings" / "ProjectVersion.txt").write_text(
        "m_EditorVersion: 6000.0.85f1\n", encoding="utf-8"
    )
    (root / "Packages" / "manifest.json").write_text(
        json.dumps({"dependencies": {"com.unity.modules.ui": "1.0.0"}}), encoding="utf-8"
    )
    scenes_yaml = "".join("  - enabled: 1\n    path: %s\n" % p for p in EXPECTED_SCENES)
    (root / "ProjectSettings" / "EditorBuildSettings.asset").write_text(
        "EditorBuildSettings:\n  m_Scenes:\n" + scenes_yaml, encoding="utf-8"
    )
    for scene in EXPECTED_SCENES:
        path = root / scene
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("%YAML 1.1\n", encoding="utf-8")
        (root / (scene + ".meta")).write_text("fileFormatVersion: 2\n", encoding="utf-8")
    for i in range(20):
        (root / "Assets" / "Plugins" / ("Plugin%02d.dll" % i)).write_bytes(b"MZ")
        (root / "Assets" / "Plugins" / ("Plugin%02d.dll.meta" % i)).write_text(
            "fileFormatVersion: 2\nPluginImporter:\n  platformData:\n    Editor:\n      enabled: 1\n",
            encoding="utf-8",
        )
    for i in range(300):
        name = "Script%03d.cs" % i
        (root / "Assets" / "Scripts" / "Assembly-CSharp" / name).write_text(
            "public class Script%03d {}\n" % i, encoding="utf-8"
        )
        (root / "Assets" / "Scripts" / "Assembly-CSharp" / (name + ".meta")).write_text(
            "fileFormatVersion: 2\n", encoding="utf-8"
        )
    editor = root / "Assets" / "Editor" / "iOSBuild.cs"
    editor.write_text("public static class iOSBuild {}\n", encoding="utf-8")
    (root / "Assets" / "Editor" / "iOSBuild.cs.meta").write_text(
        "fileFormatVersion: 2\n", encoding="utf-8"
    )
    return root


def macho_slice(filetype, cputype=0x0100000C, platform=2, minos=(15, 0, 0)):
    minos_encoded = (minos[0] << 16) | (minos[1] << 8) | minos[2]
    header = struct.pack(
        "<IIIIIIII",
        0xFEEDFACF,
        cputype,
        0,
        filetype,
        1,
        24,
        0,
        0,
    )
    lc = struct.pack("<IIIIII", 0x32, 24, platform, minos_encoded, (17 << 16), 0)
    return header + lc + b"\x00" * 64


def macho_fat(slices):
    """slices: list of (cputype, bytes). Returns big-endian fat Mach-O."""
    header_size = 8 + 20 * len(slices)
    offset = 0x1000
    entries = []
    payload = bytearray()
    current = offset
    for cputype, data in slices:
        entries.append(struct.pack(">IIIII", cputype, 0, current, len(data), 12))
        payload.extend(b"\x00" * (current - header_size - len(payload)))
        payload.extend(data)
        current += len(data)
    header = struct.pack(">II", 0xCAFEBABE, len(slices)) + b"".join(entries)
    return header + bytes(payload)


def make_ipa(path, overrides=None, omit=(), signed=False, fat=False, plist_fmt=plistlib.FMT_XML):
    overrides = dict(overrides or {})
    info = {
        "CFBundleIdentifier": "com.warumiyo.tamingmassageparlor",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "1",
        "MinimumOSVersion": "15.0",
        "CFBundleExecutable": "Taming",
        "UISupportedInterfaceOrientations": [
            "UIInterfaceOrientationLandscapeLeft",
            "UIInterfaceOrientationLandscapeRight",
        ],
        "UISupportedInterfaceOrientations~ipad": [
            "UIInterfaceOrientationLandscapeLeft",
            "UIInterfaceOrientationLandscapeRight",
        ],
        "UIDeviceFamily": [1, 2],
        "CFBundleSupportedPlatforms": ["iPhoneOS"],
        "ITSAppUsesNonExemptEncryption": False,
        "UIStatusBarHidden": True,
        "UIViewControllerBasedStatusBarAppearance": False,
        "UIRequiresFullScreen": True,
        "CADisableMinimumFrameDurationOnPhone": True,
    }
    info.update(overrides)
    for key in omit:
        info.pop(key, None)
    exe = macho_slice(2)
    if fat:
        exe = macho_fat([(0x01000007, macho_slice(2, cputype=0x01000007)), (0x0100000C, exe)])
    fw = macho_slice(6)
    app = "Payload/Taming.app"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for d in (
            "Payload/",
            app + "/",
            app + "/Frameworks/",
            app + "/Frameworks/UnityFramework.framework/",
            app + "/Data/",
            app + "/Data/Managed/",
            app + "/Data/Managed/Metadata/",
        ):
            zf.writestr(d, b"")
        zf.writestr(app + "/Info.plist", plistlib.dumps(info, fmt=plist_fmt))
        zf.writestr(app + "/Taming", exe)
        zf.writestr(app + "/Frameworks/UnityFramework.framework/UnityFramework", fw)
        zf.writestr(app + "/Data/Managed/Metadata/global-metadata.dat", b"metadata")
        zf.writestr(app + "/Data/globalgamemanagers", b"gamemanagers")
        zf.writestr(app + "/Data/level0", b"scene0")
        if signed:
            zf.writestr(app + "/_CodeSignature/CodeResources", b"<plist/>")


class PrepareProjectTests(unittest.TestCase):
    def test_selftest_passes_on_current_platform(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "prepare_project.py"), "--selftest"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("selftest OK", proc.stdout)

    def test_selftest_exercises_crlf_meta(self):
        text = (SCRIPTS / "prepare_project.py").read_text(encoding="utf-8")
        self.assertIn("TestCrlf.dll.meta", text)
        self.assertIn("rel_posix", text)


class OverlayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="taming-overlay-test-")
        self.root = Path(self.tmp.name)
        self.project = make_project(self.root / "UnityProject")
        self.overlay = self.root / "taming-overrides"
        (self.overlay / "Assets" / "Scripts" / "Assembly-CSharp").mkdir(parents=True)
        (self.overlay / "ProjectSettings").mkdir(parents=True)
        (self.overlay / "README.md").write_text("docs\n", encoding="utf-8")
        (self.overlay / "Assets" / "Scripts" / "Assembly-CSharp" / "Script000.cs").write_text(
            "public class Script000 { public int RealBody() { return 42; } }\n", encoding="utf-8"
        )
        (self.overlay / "Assets" / "Scripts" / "Assembly-CSharp" / "NewScript.cs").write_text(
            "public class NewScript {}\n", encoding="utf-8"
        )
        (self.overlay / "ProjectSettings" / "OverlayMarker.txt").write_text("ok\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_apply_overlay_replaces_adds_and_writes_manifest(self):
        manifest = self.root / "overlay-manifest.json"
        res = APPLY.apply_overlay(self.overlay, self.project, manifest=str(manifest))
        self.assertEqual(res["files"], 3)
        self.assertEqual(res["total_bytes"], sum(i["bytes"] for i in res["applied"]))
        paths = {i["path"]: i for i in res["applied"]}
        self.assertEqual(paths["Assets/Scripts/Assembly-CSharp/Script000.cs"]["action"], "replace")
        self.assertEqual(paths["Assets/Scripts/Assembly-CSharp/NewScript.cs"]["action"], "add")
        self.assertEqual(paths["ProjectSettings/OverlayMarker.txt"]["action"], "add")
        self.assertIn("return 42", (self.project / "Assets/Scripts/Assembly-CSharp/Script000.cs").read_text())
        self.assertTrue((self.project / "Assets/Scripts/Assembly-CSharp/NewScript.cs").is_file())
        self.assertEqual(json.loads(manifest.read_text())["files"], 3)

    def test_dry_run_does_not_modify_target(self):
        res = APPLY.apply_overlay(self.overlay, self.project, dry_run=True)
        self.assertEqual(res["files"], 3)
        self.assertTrue(res["dry_run"])
        self.assertNotIn("return 42", (self.project / "Assets/Scripts/Assembly-CSharp/Script000.cs").read_text())
        self.assertFalse((self.project / "Assets/Scripts/Assembly-CSharp/NewScript.cs").exists())

    def test_rejects_empty_overlay(self):
        empty = self.root / "empty-overlay"
        empty.mkdir()
        with self.assertRaises(APPLY.OverlayError):
            APPLY.apply_overlay(empty, self.project)

    def test_rejects_unknown_root_entry(self):
        (self.overlay / "evil.txt").write_text("x", encoding="utf-8")
        with self.assertRaises(APPLY.OverlayError):
            APPLY.apply_overlay(self.overlay, self.project)

    def test_rejects_binary_extension(self):
        (self.overlay / "Assets" / "Bad.dll").write_bytes(b"MZ")
        with self.assertRaises(APPLY.OverlayError):
            APPLY.apply_overlay(self.overlay, self.project)

    def test_rejects_nul_text_file(self):
        (self.overlay / "Assets" / "Bad.txt").write_bytes(b"abc\x00def")
        with self.assertRaises(APPLY.OverlayError):
            APPLY.apply_overlay(self.overlay, self.project)

    def test_rejects_symlink(self):
        target = self.overlay / "Assets" / "Linked.txt"
        try:
            os.symlink(self.overlay / "README.md", target)
        except (OSError, NotImplementedError) as exc:
            self.skipTest("symlink not available: %s" % exc)
        with self.assertRaises(APPLY.OverlayError):
            APPLY.apply_overlay(self.overlay, self.project)


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="taming-preflight-test-")
        self.project = make_project(Path(self.tmp.name) / "UnityProject")

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_fixture_passes(self):
        report = VALIDATE.validate_project(self.project)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["warnings"], [])
        counts = report["counts"]
        self.assertEqual(counts["scripts_cs"], 300)
        self.assertEqual(counts["plugin_dlls"], 20)
        self.assertEqual(counts["hard_marker_files"], 0)
        self.assertEqual(len(counts["scenes"]), 9)

    def test_detects_il_recovery_marker(self):
        bad = self.project / "Assets/Scripts/Assembly-CSharp/Bad.cs"
        bad.write_text("class Bad {\n  void obj = /*Error near IL_0055: Stack underflow*/;\n}\n", encoding="utf-8")
        bad.with_name("Bad.cs.meta").write_text("fileFormatVersion: 2\n", encoding="utf-8")
        report = VALIDATE.validate_project(self.project)
        self.assertEqual(len(report["errors"]), 1)
        self.assertIn("Bad.cs", report["errors"][0])
        self.assertEqual(report["counts"]["hard_marker_files"], 1)

    def test_detects_editor_disabled_plugin_meta(self):
        meta = self.project / "Assets/Plugins/Plugin00.dll.meta"
        meta.write_text(
            "fileFormatVersion: 2\nPluginImporter:\n  platformData:\n    Editor:\n      enabled: 0\n",
            encoding="utf-8",
        )
        report = VALIDATE.validate_project(self.project)
        self.assertTrue(any("Editor-disabled" in e for e in report["errors"]), report["errors"])

    def test_detects_missing_scene(self):
        (self.project / EXPECTED_SCENES[0]).unlink()
        report = VALIDATE.validate_project(self.project)
        self.assertTrue(any("build scene missing" in e for e in report["errors"]), report["errors"])

    def test_dummy_stub_and_shader_are_warnings(self):
        stub = self.project / "Assets/Scripts/Assembly-CSharp/Stub.cs"
        stub.write_text("// Dummy class\npublic class Stub {}\n", encoding="utf-8")
        stub.with_name("Stub.cs.meta").write_text("fileFormatVersion: 2\n", encoding="utf-8")
        shader = self.project / "Assets/Test.shader"
        shader.write_text("Shader \"Test\" {\n//DummyShaderTextExporter\n}\n", encoding="utf-8")
        report = VALIDATE.validate_project(self.project)
        self.assertEqual(report["errors"], [])
        self.assertTrue(any("Dummy class" in w for w in report["warnings"]))
        self.assertTrue(any("DummyShaderTextExporter" in w for w in report["warnings"]))
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "validate_taming_project.py"), str(self.project), "--strict"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 1)


class VerifyIpaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="taming-ipa-test-")
        self.root = Path(self.tmp.name)
        self.expected = {
            "bundle_id": "com.warumiyo.tamingmassageparlor",
            "version": "1.0.0",
            "build_number": "1",
            "min_os": (15, 0),
        }

    def tearDown(self):
        self.tmp.cleanup()

    def verify(self, **kwargs):
        ipa = self.root / "Taming-unsigned.ipa"
        make_ipa(ipa, **kwargs)
        return VERIFY.verify_ipa(str(ipa), expected=self.expected, log=lambda _msg: None)

    def test_valid_xml_ipa_passes(self):
        self.assertEqual(self.verify(), [])

    def test_valid_binary_plist_passes(self):
        self.assertEqual(self.verify(plist_fmt=plistlib.FMT_BINARY), [])

    def test_fat_macho_with_arm64_slice_passes(self):
        self.assertEqual(self.verify(fat=True), [])

    def test_missing_ipad_orientations_fails(self):
        fails = self.verify(omit=["UISupportedInterfaceOrientations~ipad"])
        self.assertTrue(any("iPad orientations" in f for f in fails), fails)

    def test_portrait_orientation_fails(self):
        fails = self.verify(overrides={"UISupportedInterfaceOrientations": ["UIInterfaceOrientationPortrait"]})
        self.assertTrue(any("iPhone orientations" in f for f in fails), fails)

    def test_wrong_bundle_id_fails(self):
        fails = self.verify(overrides={"CFBundleIdentifier": "com.wrong.app"})
        self.assertTrue(any("CFBundleIdentifier" in f for f in fails), fails)

    def test_missing_metadata_key_fails(self):
        fails = self.verify(omit=["ITSAppUsesNonExemptEncryption"])
        self.assertTrue(any("ITSAppUsesNonExemptEncryption" in f for f in fails), fails)

    def test_missing_device_family_fails(self):
        fails = self.verify(omit=["UIDeviceFamily"])
        self.assertTrue(any("UIDeviceFamily" in f for f in fails), fails)

    def test_missing_supported_platforms_fails(self):
        fails = self.verify(omit=["CFBundleSupportedPlatforms"])
        self.assertTrue(any("CFBundleSupportedPlatforms" in f for f in fails), fails)

    def test_missing_executable_fails(self):
        fails = self.verify(omit=["CFBundleExecutable"])
        self.assertTrue(any("CFBundleExecutable" in f for f in fails), fails)

    def test_signed_ipa_fails(self):
        fails = self.verify(signed=True)
        self.assertTrue(any("_CodeSignature" in f for f in fails), fails)

    def test_wrong_min_os_fails(self):
        fails = self.verify(overrides={"MinimumOSVersion": "14.0"})
        self.assertTrue(any("MinimumOSVersion" in f for f in fails), fails)

    def test_non_arm64_executable_fails(self):
        ipa = self.root / "wrong-arch.ipa"
        with zipfile.ZipFile(ipa, "w") as zf:
            # Build a mostly-valid IPA then replace the executable with thin x86_64.
            tmp = self.root / "base.ipa"
            make_ipa(tmp)
            with zipfile.ZipFile(tmp) as src:
                for item in src.infolist():
                    data = src.read(item.filename)
                    if item.filename == "Payload/Taming.app/Taming":
                        data = macho_slice(2, cputype=0x01000007)
                    zf.writestr(item, data)
        fails = VERIFY.verify_ipa(str(ipa), expected=self.expected, log=lambda _msg: None)
        self.assertTrue(any("not Mach-O arm64" in f for f in fails), fails)

    def test_unexpected_root_member_fails(self):
        ipa = self.root / "extra.ipa"
        make_ipa(ipa)
        with zipfile.ZipFile(ipa, "a") as zf:
            zf.writestr("Other/file.txt", b"x")
        fails = VERIFY.verify_ipa(str(ipa), expected=self.expected, log=lambda _msg: None)
        self.assertTrue(any("unexpected/unsafe member" in f for f in fails), fails)

    def test_cli_exit_codes(self):
        ipa = self.root / "cli.ipa"
        make_ipa(ipa)
        env = dict(os.environ)
        env.update(
            IOS_BUNDLE_ID="com.warumiyo.tamingmassageparlor",
            IOS_BUNDLE_VERSION="1.0.0",
            IOS_BUILD_NUMBER="1",
            IOS_TARGET_OS="15.0",
        )
        ok = subprocess.run([sys.executable, str(SCRIPTS / "verify_ipa.py"), str(ipa)], capture_output=True, text=True, env=env)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("RESULT: OK", ok.stdout)
        bad = self.root / "bad-cli.ipa"
        make_ipa(bad, omit=["UISupportedInterfaceOrientations~ipad"])
        fail = subprocess.run([sys.executable, str(SCRIPTS / "verify_ipa.py"), str(bad)], capture_output=True, text=True, env=env)
        self.assertEqual(fail.returncode, 1)
        self.assertIn("RESULT: FAILED", fail.stdout)


class PatchAssetTests(unittest.TestCase):
    def test_iosbuild_uses_project_relative_scene_check_and_verification(self):
        text = (SCRIPTS / "iOSBuild.cs").read_text(encoding="utf-8")
        self.assertNotIn("if (!File.Exists(scene))", text)
        self.assertIn("AssetDatabase.LoadAssetAtPath<SceneAsset>(scene)", text)
        self.assertIn("VerifyConfiguredPlayer(", text)
        self.assertIn("NamedBuildTarget.iOS", text)

    def test_workflow_yaml_and_expected_steps(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        steps = doc["jobs"]["build"]["steps"]
        by_id = {s.get("id"): s for s in steps if s.get("id")}
        self.assertIn("overlay", by_id)
        self.assertIn("apply_taming_overlay.py", by_id["overlay"]["run"])
        self.assertIn("validate_taming_project.py", by_id["overlay"]["run"])
        self.assertIn("verify_ipa.py", by_id["verify-ipa"]["run"])
        self.assertNotIn("python3 - <<'PY'", by_id["verify-ipa"]["run"])
        unity_import = by_id["unity-import"]["run"]
        self.assertIn("[iOSBuild] Verified configured iOS PlayerSettings.", unity_import)
        self.assertIn("error CS", unity_import)
        archive = next(s for s in steps if s.get("name") == "Archive unsigned app")
        self.assertIn("ENABLE_USER_SCRIPT_SANDBOXING=NO", archive["run"])
        cache = next(s for s in steps if s.get("id") == "library-cache")
        self.assertIn("OVERLAY_REVISION", cache["with"]["key"])
        inputs = doc[True]["workflow_dispatch"]["inputs"] if True in doc else doc["on"]["workflow_dispatch"]["inputs"]
        self.assertIn("overlay_revision", inputs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
