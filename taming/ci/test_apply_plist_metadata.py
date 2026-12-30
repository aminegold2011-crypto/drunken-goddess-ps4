#!/usr/bin/env python3
"""Tests for taming/ci/apply_plist_metadata.py (synthetic plists only)."""
from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "apply_plist_metadata.py"
sys.path.insert(0, str(HERE))
import apply_plist_metadata as apm  # noqa: E402


def base_plist(**extra):
    pl = {
        "CFBundleIdentifier": "$(PRODUCT_BUNDLE_IDENTIFIER)",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "1",
        "CFBundleExecutable": "$(EXECUTABLE_NAME)",
        "LSRequiresIPhoneOS": True,
        "UISupportedInterfaceOrientations": [
            "UIInterfaceOrientationPortrait",
            "UIInterfaceOrientationLandscapeLeft",
            "UIInterfaceOrientationLandscapeRight",
        ],
        "UIFileSharingEnabled": False,
        "CustomUnrelated": {"nested": [1, 2, 3]},
    }
    pl.update(extra)
    return pl


class PlistMetadataTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="taming-plist-test-"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))

    def write(self, name, pl, fmt=plistlib.FMT_XML):
        p = self.tmp / name
        p.write_bytes(plistlib.dumps(pl, fmt=fmt, sort_keys=False))
        return p

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT)] + [str(a) for a in args],
                              capture_output=True, text=True, timeout=60)

    def test_patch_xml_adds_typed_metadata(self):
        p = self.write("Info.plist", base_plist())
        res = self.run_cli(p)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        raw = p.read_bytes()
        self.assertTrue(raw.startswith(b"<?xml"), "XML format must be preserved")
        pl = plistlib.loads(raw)
        for k, v in apm.REQUIRED_BOOLS.items():
            self.assertIs(type(pl[k]), bool, k)
            self.assertIs(pl[k], v, k)
        for k in apm.REQUIRED_ARRAYS:
            self.assertCountEqual(pl[k], apm.LANDSCAPE)
        self.assertEqual(pl["UIFileSharingEnabled"], False)
        self.assertEqual(pl["CustomUnrelated"], {"nested": [1, 2, 3]})
        self.assertEqual(pl["CFBundleIdentifier"], "$(PRODUCT_BUNDLE_IDENTIFIER)")

    def test_patch_binary_plist_preserves_binary_format(self):
        p = self.write("Info.plist", base_plist(), fmt=plistlib.FMT_BINARY)
        self.assertTrue(p.read_bytes().startswith(b"bplist00"))
        res = self.run_cli(p)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertTrue(p.read_bytes().startswith(b"bplist00"))
        self.assertIn("binary", res.stdout)
        pl = plistlib.loads(p.read_bytes())
        self.assertIs(pl["UIRequiresFullScreen"], True)

    def test_patch_replaces_wrong_types_and_strings(self):
        pl = base_plist(
            ITSAppUsesNonExemptEncryption="NO",
            UIStatusBarHidden=1,
            UIViewControllerBasedStatusBarAppearance="false",
            UIRequiresFullScreen="true",
            CADisableMinimumFrameDurationOnPhone=0,
            **{"UISupportedInterfaceOrientations~ipad": ["UIInterfaceOrientationPortrait"]},
        )
        p = self.write("Info.plist", pl, fmt=plistlib.FMT_BINARY)
        res = self.run_cli(p)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        out = plistlib.loads(p.read_bytes())
        self.assertIs(out["ITSAppUsesNonExemptEncryption"], False)
        self.assertIs(out["UIStatusBarHidden"], True)
        self.assertIs(out["UIViewControllerBasedStatusBarAppearance"], False)
        self.assertIs(out["UIRequiresFullScreen"], True)
        self.assertIs(out["CADisableMinimumFrameDurationOnPhone"], True)
        self.assertCountEqual(out["UISupportedInterfaceOrientations~ipad"], apm.LANDSCAPE)

    def test_verify_only_fails_before_patch(self):
        p = self.write("Info.plist", base_plist())
        res = self.run_cli(p, "--verify-only")
        self.assertEqual(res.returncode, 1)
        self.assertIn("ITSAppUsesNonExemptEncryption missing", res.stderr)
        self.assertIn("UISupportedInterfaceOrientations~ipad missing", res.stderr)
        # verify-only must not modify the file
        self.assertNotIn("ITSAppUsesNonExemptEncryption", plistlib.loads(p.read_bytes()))

    def test_verify_only_passes_after_patch(self):
        p = self.write("Info.plist", base_plist())
        self.assertEqual(self.run_cli(p).returncode, 0)
        res = self.run_cli(p, "--verify-only")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("verified", res.stdout)

    def test_verify_only_rejects_string_boolean(self):
        pl = base_plist(**apm.REQUIRED_BOOLS)
        pl["UIRequiresFullScreen"] = "true"
        for k, v in apm.REQUIRED_ARRAYS.items():
            pl[k] = list(v)
        p = self.write("Info.plist", pl)
        res = self.run_cli(p, "--verify-only")
        self.assertEqual(res.returncode, 1)
        self.assertIn("UIRequiresFullScreen has type str", res.stderr)

    def test_verify_only_rejects_portrait_in_either_orientation_list(self):
        pl = base_plist(**apm.REQUIRED_BOOLS)
        pl["UISupportedInterfaceOrientations"] = list(apm.LANDSCAPE)
        pl["UISupportedInterfaceOrientations~ipad"] = list(apm.LANDSCAPE) + [
            "UIInterfaceOrientationPortrait"]
        p = self.write("Info.plist", pl)
        res = self.run_cli(p, "--verify-only")
        self.assertEqual(res.returncode, 1)
        self.assertIn("UISupportedInterfaceOrientations~ipad", res.stderr)

    def test_missing_file_fails_cleanly(self):
        res = self.run_cli(self.tmp / "absent.plist")
        self.assertEqual(res.returncode, 1)
        self.assertIn("Info.plist not found", res.stderr)
        self.assertNotIn("Traceback", res.stderr)

    def test_invalid_plist_fails_cleanly(self):
        p = self.tmp / "bad.plist"
        p.write_bytes(b"not a plist")
        res = self.run_cli(p)
        self.assertEqual(res.returncode, 1)
        self.assertIn("not a valid property list", res.stderr)
        self.assertNotIn("Traceback", res.stderr)

    def test_empty_plist_fails_cleanly(self):
        p = self.tmp / "empty.plist"
        p.write_bytes(b"")
        res = self.run_cli(p)
        self.assertEqual(res.returncode, 1)
        self.assertIn("empty", res.stderr)

    def test_no_temp_files_left_behind(self):
        p = self.write("Info.plist", base_plist())
        self.assertEqual(self.run_cli(p).returncode, 0)
        leftovers = [n for n in os.listdir(self.tmp) if n.startswith(".Info.plist.")]
        self.assertEqual(leftovers, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
