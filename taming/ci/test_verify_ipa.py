#!/usr/bin/env python3
"""Synthetic IPA test suite for taming/ci/verify_ipa.py.

Builds small in-memory IPAs (stdlib only, no game assets) covering the positive
path and ~40 negative cases: plist identity/orientations/metadata, Mach-O
architecture/filetype/platform/min-OS/truncation, IL2CPP data, scene levels,
zip hygiene, and unsigned checks.

Also runs the extracted baseline inline verifier on two fixtures to document
the gaps the hardened verifier closes (missing ~ipad orientation check and
missing plist metadata booleans).

Run: python taming/ci/test_verify_ipa.py -v
"""
from __future__ import annotations

import hashlib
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
VERIFIER = HERE / "verify_ipa.py"
BASELINE = HERE / "verify_ipa_baseline.py"
sys.path.insert(0, str(HERE))
import extract_inline_verify_ipa as extractor  # noqa: E402

BUNDLE_ID = "com.warumiyo.tamingmassageparlor"
VERSION = "1.0.0"
BUILD = "1"
MIN_OS = "15.0"
APP = "Taming.app"
APP_DIR = "Payload/" + APP

MH_MAGIC_64 = 0xFEEDFACF
CPU_ARM64 = 0x0100000C
CPU_X86_64 = 0x01000007
LC_VERSION_MIN_IPHONEOS = 0x25
LC_BUILD_VERSION = 0x32

OMIT = object()


def vpack(major, minor=0, patch=0):
    return ((major & 0xFFFF) << 16) | ((minor & 0xFF) << 8) | (patch & 0xFF)


def build_macho(cputype=CPU_ARM64, filetype=2, platform=2, minos=(15, 0, 0),
                version_min=None, include_build=True, ncmds=None,
                truncate_to=None, raw_cmds=None):
    cmds = []
    if raw_cmds is not None:
        cmds.extend(raw_cmds)
    else:
        if include_build:
            cmds.append(struct.pack(
                "<IIIIII", LC_BUILD_VERSION, 24, platform,
                vpack(*minos), vpack(26, 0, 0), 0))
        if version_min is not None:
            cmds.append(struct.pack(
                "<IIII", LC_VERSION_MIN_IPHONEOS, 16, vpack(*version_min),
                vpack(26, 0, 0)))
    blob = b"".join(cmds)
    header = struct.pack(
        "<IIIIIIII", MH_MAGIC_64, cputype, 0, filetype,
        len(cmds) if ncmds is None else ncmds, len(blob), 0, 0)
    data = header + blob
    if truncate_to is not None:
        data = data[:truncate_to]
    return data


def build_fat(slices, fat64=False):
    """Wrap 64-bit little-endian Mach-O slices in a big-endian fat header."""
    magic = 0xCAFEBABF if fat64 else 0xCAFEBABE
    entry_size = 32 if fat64 else 20
    first_off = (8 + entry_size * len(slices) + 0xFFF) & ~0xFFF
    entries = []
    body = bytearray()
    cursor = first_off
    for data in slices:
        cputype, cpusubtype = struct.unpack_from("<II", data, 4)
        pad = (-cursor) % 0x1000
        body.extend(b"\0" * pad)
        cursor += pad
        entries.append((cputype, cpusubtype, cursor, len(data)))
        body.extend(data)
        cursor += len(data)
    header = bytearray(struct.pack(">II", magic, len(slices)))
    for cputype, cpusubtype, off, size in entries:
        if fat64:
            header.extend(struct.pack(">IIQQII", cputype, cpusubtype, off, size, 12, 0))
        else:
            header.extend(struct.pack(">IIIII", cputype, cpusubtype, off, size, 12))
    header.extend(b"\0" * (first_off - len(header)))
    return bytes(header + body)


def default_plist(**overrides):
    orient = ["UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"]
    pl = {
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": BUILD,
        "MinimumOSVersion": MIN_OS,
        "CFBundleExecutable": "Taming",
        "CFBundleSupportedPlatforms": ["iPhoneOS"],
        "UIDeviceFamily": [1, 2],
        "UISupportedInterfaceOrientations": list(orient),
        "UISupportedInterfaceOrientations~ipad": list(orient),
        "ITSAppUsesNonExemptEncryption": False,
        "UIStatusBarHidden": True,
        "UIViewControllerBasedStatusBarAppearance": False,
        "UIRequiresFullScreen": True,
        "CADisableMinimumFrameDurationOnPhone": True,
    }
    for key, value in overrides.items():
        if value is OMIT:
            pl.pop(key, None)
        else:
            pl[key] = value
    return pl


def build_ipa(path, plist=None, plist_format=plistlib.FMT_BINARY,
              exe=None, framework=None, levels=9, omit=(), extra=(),
              plist_name="Info.plist", include_plist=True,
              skip_dirs=(), omit_levels=()):
    plist = default_plist() if plist is None else plist
    exe = build_macho(filetype=2) if exe is None else exe
    framework = build_macho(filetype=6) if framework is None else framework
    files = []

    def add(name, data, skip_omit=True):
        if not skip_omit or name not in omit:
            files.append((name, data))

    if include_plist:
        add(APP_DIR + "/" + plist_name,
            plistlib.dumps(plist, fmt=plist_format, sort_keys=False))
    add(APP_DIR + "/Taming", exe)
    if "framework" not in skip_dirs:
        add(APP_DIR + "/Frameworks/UnityFramework.framework/UnityFramework", framework)
    if "metadata" not in skip_dirs:
        add(APP_DIR + "/Data/Managed/Metadata/global-metadata.dat", b"metadata-v31")
    if "ggm" not in skip_dirs:
        add(APP_DIR + "/Data/globalgamemanagers", b"ggm-bytes")
    if "levels" not in skip_dirs:
        for i in range(levels):
            if i not in omit_levels:
                add(APP_DIR + "/Data/level%d" % i, b"scene-level-bytes")
    for name, data in extra:
        add(name, data, skip_omit=False)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files:
            if "\\" in name:
                # ZipInfo.__init__ replaces os.sep on Windows; write a
                # deliberately backslash-named entry for the hygiene test.
                zi = zipfile.ZipInfo()
                zi.filename = name
                zf.writestr(zi, data)
            else:
                zf.writestr(name, data)
    return path


def clean_env(extra=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("IOS_") and k != "IPA"}
    if extra:
        env.update(extra)
    return env


class IPAWorkspace(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="taming-ipa-test-"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

    def ipa(self, name="test.ipa", **kwargs):
        return build_ipa(self.tmp / name, **kwargs)

    def run_verifier(self, ipa, *args, env_extra=None, env_mode=False,
                     script=None, timeout=60):
        cmd = [sys.executable, str(script or VERIFIER)]
        if not env_mode:
            cmd += ["--ipa", str(ipa), "--bundle-id", BUNDLE_ID,
                    "--version", VERSION, "--build-number", BUILD,
                    "--min-os", MIN_OS]
        cmd += list(args)
        env = clean_env(env_extra)
        return subprocess.run(cmd, capture_output=True, text=True, env=env,
                              timeout=timeout)

    def assert_ok(self, res):
        self.assertEqual(res.returncode, 0,
                         "expected OK, got rc=%d\nSTDOUT:\n%s\nSTDERR:\n%s"
                         % (res.returncode, res.stdout, res.stderr))
        self.assertIn("[verify-ipa] RESULT: OK", res.stdout)

    def assert_fail(self, res, needle):
        self.assertEqual(res.returncode, 1,
                         "expected verification failure rc=1, got rc=%d\nSTDOUT:\n%s\nSTDERR:\n%s"
                         % (res.returncode, res.stdout, res.stderr))
        self.assertIn("[verify-ipa] RESULT: FAILED", res.stdout)
        self.assertIn(needle, res.stdout)


class PositiveTests(IPAWorkspace):
    def test_valid_binary_plist_passes_cli(self):
        self.assert_ok(self.run_verifier(self.ipa()))

    def test_valid_xml_plist_passes_cli(self):
        self.assert_ok(self.run_verifier(self.ipa(plist_format=plistlib.FMT_XML)))

    def test_positional_ipa_with_env_identity_passes(self):
        ipa = self.ipa()
        env = clean_env({
            "IOS_BUNDLE_ID": BUNDLE_ID, "IOS_BUNDLE_VERSION": VERSION,
            "IOS_BUILD_NUMBER": BUILD, "IOS_TARGET_OS": MIN_OS,
            "IOS_EXPECT_SCENE_LEVELS": "9",
        })
        res = subprocess.run([sys.executable, str(VERIFIER), str(ipa)],
                             capture_output=True, text=True, env=env, timeout=60)
        self.assert_ok(res)

    def test_fat_binary_with_arm64_slice_passes(self):
        fat_exe = build_fat([build_macho(cputype=CPU_X86_64),
                             build_macho(cputype=CPU_ARM64, filetype=2)])
        fat_fw = build_fat([build_macho(cputype=CPU_X86_64, filetype=6),
                            build_macho(cputype=CPU_ARM64, filetype=6)])
        report = self.tmp / "fat-report.json"
        res = self.run_verifier(self.ipa(exe=fat_exe, framework=fat_fw),
                                "--report", str(report))
        self.assert_ok(res)
        self.assertIn("fat Mach-O, selected arm64 slice", res.stdout)
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertTrue(data["executable"]["fat"])
        self.assertEqual(len(data["executable"]["fat_slices"]), 2)
        self.assertTrue(data["unity_framework"]["fat"])

    def test_fat64_binary_with_arm64_slice_passes(self):
        fat_exe = build_fat([build_macho(cputype=CPU_X86_64),
                             build_macho(cputype=CPU_ARM64)], fat64=True)
        self.assert_ok(self.run_verifier(self.ipa(exe=fat_exe)))

    def test_valid_env_contract_matches_workflow(self):
        ipa = self.ipa()
        res = self.run_verifier(ipa, env_mode=True, env_extra={
            "IPA": str(ipa), "IOS_BUNDLE_ID": BUNDLE_ID,
            "IOS_BUNDLE_VERSION": VERSION, "IOS_BUILD_NUMBER": BUILD,
            "IOS_TARGET_OS": MIN_OS, "IOS_EXPECT_SCENE_LEVELS": "9",
        })
        self.assert_ok(res)
        self.assertIn("scene level files: level0", res.stdout)
        self.assertIn("entries=", res.stdout)
        self.assertIn("app executable: arm64 iOS minos=(15, 0, 0)", res.stdout)
        self.assertIn("UnityFramework: arm64 iOS dylib", res.stdout)

    def test_expect_scenes_9_passes(self):
        self.assert_ok(self.run_verifier(self.ipa(), "--expect-scenes", "9"))

    def test_minos_three_component_plist_and_exe_accepted(self):
        ipa = self.ipa(plist=default_plist(MinimumOSVersion="15.0.0"),
                       exe=build_macho(minos=(15, 0, 0)))
        self.assert_ok(self.run_verifier(ipa))

    def test_legacy_lc_version_min_iphoneos_accepted(self):
        ipa = self.ipa(exe=build_macho(version_min=(15, 0, 0), include_build=False),
                       framework=build_macho(filetype=6, version_min=(15, 0, 0),
                                             include_build=False))
        res = self.run_verifier(ipa)
        self.assert_ok(res)
        self.assertIn("UnityFramework: legacy LC_VERSION_MIN_IPHONEOS", res.stdout)

    def test_uifilesharing_absent_and_true_both_pass(self):
        self.assert_ok(self.run_verifier(self.ipa("absent.ipa")))
        self.assert_ok(self.run_verifier(self.ipa("true.ipa", plist=default_plist(UIFileSharingEnabled=True))))

    def test_report_json_written(self):
        report = self.tmp / "report.json"
        res = self.run_verifier(self.ipa(), "--expect-scenes", "9",
                                "--report", str(report))
        self.assert_ok(res)
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertTrue(data["ok"])
        self.assertEqual(data["app"], APP)
        self.assertEqual(data["scene_levels"], list(range(9)))
        self.assertEqual(data["failures"], [])
        self.assertEqual(len(data["sha256"]), 64)

    def test_no_plist_metadata_flag_allows_stripped_plist(self):
        pl = default_plist(ITSAppUsesNonExemptEncryption=OMIT,
                           UIRequiresFullScreen=OMIT,
                           CADisableMinimumFrameDurationOnPhone=OMIT)
        ipa = self.ipa(plist=pl)
        res = self.run_verifier(ipa, "--no-require-plist-metadata")
        self.assert_ok(res)
        res2 = self.run_verifier(ipa)
        self.assert_fail(res2, "ITSAppUsesNonExemptEncryption")


class PlistNegativeTests(IPAWorkspace):
    def test_wrong_bundle_id(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            CFBundleIdentifier="com.warumiyo.other"))),
            "CFBundleIdentifier")

    def test_wrong_short_version(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            CFBundleShortVersionString="1.0.1"))),
            "CFBundleShortVersionString")

    def test_wrong_build_number(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            CFBundleVersion="2"))),
            "CFBundleVersion")

    def test_minos_plist_mismatch(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            MinimumOSVersion="14.0"))),
            "MinimumOSVersion")

    def test_minos_plist_missing(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            MinimumOSVersion=OMIT))),
            "MinimumOSVersion missing or invalid")

    def test_iphone_portrait_orientation_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            UISupportedInterfaceOrientations=[
                "UIInterfaceOrientationLandscapeLeft",
                "UIInterfaceOrientationLandscapeRight",
                "UIInterfaceOrientationPortrait"]))),
            "iPhone orientations")

    def test_ipad_orientation_key_missing_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            **{"UISupportedInterfaceOrientations~ipad": OMIT}))),
            "UISupportedInterfaceOrientations~ipad")

    def test_ipad_portrait_orientation_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            **{"UISupportedInterfaceOrientations~ipad": [
                "UIInterfaceOrientationLandscapeLeft",
                "UIInterfaceOrientationLandscapeRight",
                "UIInterfaceOrientationPortraitUpsideDown"]}))),
            "UISupportedInterfaceOrientations~ipad")

    def test_uifilesharing_false_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            UIFileSharingEnabled=False))),
            "UIFileSharingEnabled")

    def test_uid_device_family_missing_ipad_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            UIDeviceFamily=[1]))),
            "UIDeviceFamily")

    def test_uid_device_family_extra_family_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            UIDeviceFamily=[1, 2, 3]))),
            "UIDeviceFamily")

    def test_supported_platforms_wrong_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            CFBundleSupportedPlatforms=["iPhoneSimulator"]))),
            "CFBundleSupportedPlatforms")

    def test_supported_platforms_extra_entry_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            CFBundleSupportedPlatforms=["iPhoneOS", "iPhoneSimulator"]))),
            "CFBundleSupportedPlatforms")

    def test_metadata_bool_missing_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            UIRequiresFullScreen=OMIT))),
            "UIRequiresFullScreen")

    def test_metadata_bool_wrong_value_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            ITSAppUsesNonExemptEncryption=True))),
            "ITSAppUsesNonExemptEncryption")

    def test_metadata_bool_integer_one_fails_type_check(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            UIStatusBarHidden=1))),
            "UIStatusBarHidden is 1, expected True")

    def test_metadata_bool_integer_zero_fails_type_check(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            ITSAppUsesNonExemptEncryption=0))),
            "ITSAppUsesNonExemptEncryption is 0, expected False")

    def test_metadata_bool_string_instead_of_bool_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            UIStatusBarHidden="true"))),
            "UIStatusBarHidden")

    def test_invalid_plist_fails_cleanly(self):
        ipa = self.ipa(include_plist=False)
        with zipfile.ZipFile(ipa, "a") as zf:
            zf.writestr(APP_DIR + "/Info.plist", b"not a plist at all")
        res = self.run_verifier(ipa)
        self.assert_fail(res, "Info.plist is not a valid property list")
        self.assertNotIn("Traceback", res.stderr + res.stdout)

    def test_missing_plist_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(include_plist=False)),
                         "Info.plist missing")

    def test_invalid_executable_name_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(plist=default_plist(
            CFBundleExecutable="../Taming"))),
            "invalid CFBundleExecutable")

    def test_missing_executable_fails(self):
        ipa = self.ipa(omit=(APP_DIR + "/Taming",))
        self.assert_fail(self.run_verifier(ipa), "app executable missing")


class MachONegativeTests(IPAWorkspace):
    def test_minos_exe_mismatch(self):
        ipa = self.ipa(exe=build_macho(minos=(14, 0, 0)))
        self.assert_fail(self.run_verifier(ipa), "app executable minos")

    def test_x86_64_executable_fails(self):
        ipa = self.ipa(exe=build_macho(cputype=CPU_X86_64))
        self.assert_fail(self.run_verifier(ipa), "not Mach-O arm64")

    def test_dylib_filetype_for_executable_fails(self):
        ipa = self.ipa(exe=build_macho(filetype=6))
        self.assert_fail(self.run_verifier(ipa), "filetype")

    def test_macos_platform_fails(self):
        ipa = self.ipa(exe=build_macho(platform=1))
        self.assert_fail(self.run_verifier(ipa), "platform")

    def test_no_platform_command_fails(self):
        ipa = self.ipa(exe=build_macho(include_build=False, version_min=None))
        self.assert_fail(self.run_verifier(ipa), "neither LC_BUILD_VERSION")

    def test_fat_binary_without_arm64_fails(self):
        fat = build_fat([build_macho(cputype=CPU_X86_64)])
        ipa = self.ipa(exe=fat)
        self.assert_fail(self.run_verifier(ipa), "not Mach-O arm64")

    def test_truncated_fat_slice_fails_cleanly(self):
        fat = build_fat([build_macho(cputype=CPU_ARM64)])
        ipa = self.ipa(exe=fat[:-16])
        res = self.run_verifier(ipa)
        self.assert_fail(res, "Mach-O invalid")
        self.assertNotIn("Traceback", res.stderr)

    def test_invalid_fat_header_magic_fails_cleanly(self):
        fat = struct.pack(">II", 0xCAFEBABE, 1) + b"\0" * 64
        ipa = self.ipa(exe=fat)
        res = self.run_verifier(ipa)
        self.assert_fail(res, "Mach-O invalid")
        self.assertNotIn("Traceback", res.stderr)

    def test_truncated_header_fails_cleanly(self):
        ipa = self.ipa(exe=build_macho(truncate_to=20))
        res = self.run_verifier(ipa)
        self.assert_fail(res, "Mach-O invalid")
        self.assertNotIn("Traceback", res.stderr)

    def test_truncated_commands_fails_cleanly(self):
        ipa = self.ipa(exe=build_macho(truncate_to=40))
        self.assert_fail(self.run_verifier(ipa), "Mach-O invalid")

    def test_sizeofcmds_truncated_after_valid_command_fails(self):
        # A valid LC_BUILD_VERSION followed by a declared-but-missing command:
        # a lenient parser that stops at EOF would accept this malformed binary.
        lc = struct.pack("<IIIIII", LC_BUILD_VERSION, 24, 2,
                         vpack(15, 0, 0), vpack(26, 0, 0), 0)
        header = struct.pack("<IIIIIIII", MH_MAGIC_64, CPU_ARM64, 0, 2,
                             2, 48, 0, 0)
        ipa = self.ipa(exe=header + lc)
        self.assert_fail(self.run_verifier(ipa), "sizeofcmds=48 extends past end")

    def test_cmdsize_too_small_fails_cleanly(self):
        bad_cmd = struct.pack("<II", LC_BUILD_VERSION, 4)
        ipa = self.ipa(exe=build_macho(raw_cmds=[bad_cmd]))
        self.assert_fail(self.run_verifier(ipa), "invalid cmdsize")

    def test_cmd_overruns_sizeofcmds_fails_cleanly(self):
        bad_cmd = struct.pack("<II", LC_BUILD_VERSION, 64) + b"\0" * 56
        header = struct.pack("<IIIIIIII", MH_MAGIC_64, CPU_ARM64, 0, 2, 1, 16, 0, 0)
        ipa = self.ipa(exe=header + bad_cmd)
        self.assert_fail(self.run_verifier(ipa), "overruns sizeofcmds")

    def test_build_version_ntools_overrun_fails_cleanly(self):
        bad_cmd = struct.pack("<IIIIII", LC_BUILD_VERSION, 24, 2, vpack(15, 0, 0),
                              vpack(26, 0, 0), 5)
        ipa = self.ipa(exe=build_macho(raw_cmds=[bad_cmd]))
        self.assert_fail(self.run_verifier(ipa), "ntools")

    def test_huge_ncmds_rejected(self):
        header = struct.pack("<IIIIIIII", MH_MAGIC_64, CPU_ARM64, 0, 2, 0x7FFFFFFF, 0, 0, 0)
        ipa = self.ipa(exe=header)
        self.assert_fail(self.run_verifier(ipa), "unreasonable ncmds")

    def test_unityframework_missing_fails(self):
        ipa = self.ipa(skip_dirs=("framework",))
        self.assert_fail(self.run_verifier(ipa), "UnityFramework.framework/UnityFramework missing")

    def test_unityframework_wrong_filetype_fails(self):
        ipa = self.ipa(framework=build_macho(filetype=2))
        self.assert_fail(self.run_verifier(ipa), "UnityFramework filetype")

    def test_unityframework_wrong_arch_fails(self):
        ipa = self.ipa(framework=build_macho(filetype=6, cputype=CPU_X86_64))
        self.assert_fail(self.run_verifier(ipa), "UnityFramework is not Mach-O arm64")

    def test_unityframework_macos_platform_fails(self):
        ipa = self.ipa(framework=build_macho(filetype=6, platform=1))
        self.assert_fail(self.run_verifier(ipa), "UnityFramework platform")


class DataAndUnsignedTests(IPAWorkspace):
    def test_missing_global_metadata_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(skip_dirs=("metadata",))),
                         "global-metadata.dat missing")

    def test_empty_global_metadata_fails(self):
        gmd = APP_DIR + "/Data/Managed/Metadata/global-metadata.dat"
        ipa = self.ipa(omit=(gmd,), extra=[(gmd, b"")])
        self.assert_fail(self.run_verifier(ipa), "global-metadata.dat is empty")

    def test_missing_globalgamemanagers_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(skip_dirs=("ggm",))),
                         "globalgamemanagers")

    def test_no_levels_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(levels=0)), "scene level files")

    def test_zero_size_level_ignored(self):
        ipa = self.ipa(omit_levels=(3,),
                       extra=[(APP_DIR + "/Data/level3", b"")])
        res = self.run_verifier(ipa, "--expect-scenes", "9")
        self.assert_fail(res, "found 8")

    def test_duplicate_zip_entry_fails(self):
        ipa = self.ipa(extra=[(APP_DIR + "/Data/level0", b"duplicate")])
        self.assert_fail(self.run_verifier(ipa), "duplicate entry name")

    def test_expect_scenes_9_with_only_8_levels_fails(self):
        self.assert_fail(self.run_verifier(self.ipa(levels=8), "--expect-scenes", "9"),
                         "found 8")

    def test_codesignature_present_fails(self):
        ipa = self.ipa(extra=[(APP_DIR + "/_CodeSignature/CodeResources", b"<plist/>")])
        self.assert_fail(self.run_verifier(ipa), "_CodeSignature")

    def test_embedded_mobileprovision_fails(self):
        ipa = self.ipa(extra=[(APP_DIR + "/embedded.mobileprovision", b"fake")])
        self.assert_fail(self.run_verifier(ipa), "embedded.mobileprovision")

    def test_two_app_bundles_fail(self):
        ipa = self.ipa(extra=[("Payload/Other.app/Info.plist", b"x")])
        self.assert_fail(self.run_verifier(ipa), "expected exactly one Payload/*.app")

    def test_no_payload_app_fails(self):
        ipa = self.tmp / "noapp.ipa"
        with zipfile.ZipFile(ipa, "w") as zf:
            zf.writestr("Payload/readme.txt", b"x")
        self.assert_fail(self.run_verifier(ipa), "expected exactly one Payload/*.app")

    def test_entry_outside_payload_fails(self):
        ipa = self.ipa(extra=[("Other/readme.txt", b"x")])
        self.assert_fail(self.run_verifier(ipa), "outside Payload/")

    def test_symlink_entry_fails(self):
        ipa = self.ipa()
        with zipfile.ZipFile(ipa, "a") as zf:
            zi = zipfile.ZipInfo(APP_DIR + "/Data/link")
            zi.create_system = 3
            zi.external_attr = (0o120777 << 16)
            zf.writestr(zi, b"/etc/passwd")
        self.assert_fail(self.run_verifier(ipa), "symlink")

    def test_zip_slip_entry_fails(self):
        ipa = self.ipa(extra=[("Payload/Taming.app/../../evil.txt", b"x")])
        self.assert_fail(self.run_verifier(ipa), "unsafe path segment")

    def test_absolute_path_entry_fails(self):
        ipa = self.ipa(extra=[("/etc/evil", b"x")])
        self.assert_fail(self.run_verifier(ipa), "absolute path")

    def test_windows_backslash_traversal_entry_fails(self):
        # Python's zipfile normalizes '\' to '/' when reading (and writing), so
        # a raw Windows traversal name 'Payload\..\evil' surfaces as
        # 'Payload/../evil' and must be rejected by the segment check.
        ipa = self.ipa(extra=[("Payload/xxx/bsx", b"x")])
        raw = ipa.read_bytes()
        raw = raw.replace(b"Payload/xxx/bsx", b"Payload\\..\\evil")
        ipa.write_bytes(raw)
        res = self.run_verifier(ipa)
        self.assert_fail(res, "unsafe path segment")

    def test_not_a_zip_fails_cleanly(self):
        bad = self.tmp / "notzip.ipa"
        bad.write_bytes(b"this is not a zip file")
        res = self.run_verifier(bad)
        self.assert_fail(res, "not a readable zip archive")
        self.assertNotIn("Traceback", res.stderr)

    def test_missing_ipa_fails_cleanly(self):
        self.assert_fail(self.run_verifier(self.tmp / "absent.ipa"), "IPA not found")

    def test_usage_error_without_ipa_exits_2(self):
        res = subprocess.run([sys.executable, str(VERIFIER)],
                             capture_output=True, text=True, env=clean_env())
        self.assertEqual(res.returncode, 2)
        self.assertIn("ERROR:", res.stderr)

    def test_usage_error_bad_expect_scenes_exits_2(self):
        res = self.run_verifier(self.ipa(), "--expect-scenes", "abc")
        self.assertEqual(res.returncode, 2)


class ExtractionAndBaselineTests(IPAWorkspace):
    MINI_WORKFLOW = (
        "jobs:\n"
        "  build:\n"
        "    steps:\n"
        "      - name: Verify unsigned IPA package\n"
        "        run: |\n"
        "          set -euo pipefail\n"
        "          python3 - <<'PY' 2>&1 | tee verify-ipa.log\n"
        "          import sys\n"
        "          print('hello')\n"
        "          sys.exit(0)\n"
        "          PY\n"
        "      - name: Next step\n"
        "        run: echo done\n"
    )

    def test_extract_inline_mini_fixture(self):
        code = extractor.extract(self.MINI_WORKFLOW)
        self.assertEqual(code, "import sys\nprint('hello')\nsys.exit(0)\n")

    def test_extract_inline_current_public_workflow(self):
        candidates = [
            Path(os.environ.get("TAMING_CI_REPO", "")) / ".github/workflows/taming-ios.yml",
            Path("C:/taming/ci-repo/.github/workflows/taming-ios.yml"),
        ]
        wf = next((p for p in candidates if p.is_file()), None)
        if wf is None:
            self.skipTest("public CI repo workflow not available locally")
        code = extractor.extract(wf.read_text(encoding="utf-8"))
        sha = hashlib.sha256(code.encode("utf-8")).hexdigest()
        self.assertEqual(code.splitlines()[0], "import os, plistlib, struct, sys, zipfile")
        self.assertEqual(len(code.splitlines()), 118)
        self.assertEqual(sha, "e8ab03df6355f08ec8b7b6942bd972d8afca39fdf24a4b503e8f66f8d1e5a1b1")
        self.assertTrue(BASELINE.is_file())
        self.assertEqual(BASELINE.read_text(encoding="utf-8"), code)

    def test_previous_workflow_gap_ipad_orientation_not_checked_by_baseline(self):
        if not BASELINE.is_file():
            self.skipTest("baseline verifier not present")
        pl = default_plist(**{"UISupportedInterfaceOrientations~ipad": [
            "UIInterfaceOrientationPortrait"]})
        ipa = self.ipa(plist=pl)
        env = {
            "IPA": str(ipa), "IOS_BUNDLE_ID": BUNDLE_ID,
            "IOS_BUNDLE_VERSION": VERSION, "IOS_BUILD_NUMBER": BUILD,
            "IOS_TARGET_OS": MIN_OS,
        }
        res_base = subprocess.run([sys.executable, str(BASELINE)],
                                  capture_output=True, text=True, env=clean_env(env))
        self.assertEqual(res_base.returncode, 0,
                         "baseline was expected to miss iPad orientation: " + res_base.stdout)
        res_new = self.run_verifier(ipa)
        self.assert_fail(res_new, "UISupportedInterfaceOrientations~ipad")

    def test_previous_workflow_gap_metadata_not_checked_by_baseline(self):
        if not BASELINE.is_file():
            self.skipTest("baseline verifier not present")
        pl = default_plist(ITSAppUsesNonExemptEncryption=OMIT,
                           UIRequiresFullScreen=OMIT)
        ipa = self.ipa(plist=pl)
        env = {
            "IPA": str(ipa), "IOS_BUNDLE_ID": BUNDLE_ID,
            "IOS_BUNDLE_VERSION": VERSION, "IOS_BUILD_NUMBER": BUILD,
            "IOS_TARGET_OS": MIN_OS,
        }
        res_base = subprocess.run([sys.executable, str(BASELINE)],
                                  capture_output=True, text=True, env=clean_env(env))
        self.assertEqual(res_base.returncode, 0,
                         "baseline was expected to miss plist metadata: " + res_base.stdout)
        res_new = self.run_verifier(ipa)
        self.assert_fail(res_new, "ITSAppUsesNonExemptEncryption")

    def test_baseline_passes_valid_fixture(self):
        if not BASELINE.is_file():
            self.skipTest("baseline verifier not present")
        ipa = self.ipa()
        env = {
            "IPA": str(ipa), "IOS_BUNDLE_ID": BUNDLE_ID,
            "IOS_BUNDLE_VERSION": VERSION, "IOS_BUILD_NUMBER": BUILD,
            "IOS_TARGET_OS": MIN_OS,
        }
        res = subprocess.run([sys.executable, str(BASELINE)],
                             capture_output=True, text=True, env=clean_env(env))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("[verify-ipa] RESULT: OK", res.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
