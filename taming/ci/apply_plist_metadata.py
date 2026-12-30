#!/usr/bin/env python3
"""Apply and verify the Taming iOS Info.plist metadata patch (stdlib only).

Replacement for the workflow's PlistBuddy `Set`/`Add` block. PlistBuddy's
`Set :key false` relies on the existing node type/coercion when a key already
exists (for example a string "false" or an integer 1 from the Unity/AssetRipper
project template), and the old `expect_bool` check compared printed text so it
could not distinguish a boolean from a string or integer. This script sets real
plist booleans/arrays with plistlib, preserves the plist encoding (binary vs
XML), writes atomically and re-reads the file to assert exact Python types
(`type(value) is bool`).

Values written:
  ITSAppUsesNonExemptEncryption            = False
  UIStatusBarHidden                        = True
  UIViewControllerBasedStatusBarAppearance = False
  UIRequiresFullScreen                     = True
  CADisableMinimumFrameDurationOnPhone     = True
  UISupportedInterfaceOrientations         = [LandscapeLeft, LandscapeRight]
  UISupportedInterfaceOrientations~ipad    = [LandscapeLeft, LandscapeRight]

Usage:
  apply_plist_metadata.py <Info.plist>                 # patch + verify
  apply_plist_metadata.py <Info.plist> --verify-only   # verify existing only
Exit codes: 0 ok, 1 validation/IO error, 2 usage error.
"""
from __future__ import annotations

import argparse
import os
import plistlib
import sys
import tempfile

LANDSCAPE = [
    "UIInterfaceOrientationLandscapeLeft",
    "UIInterfaceOrientationLandscapeRight",
]
REQUIRED_BOOLS = {
    "ITSAppUsesNonExemptEncryption": False,
    "UIStatusBarHidden": True,
    "UIViewControllerBasedStatusBarAppearance": False,
    "UIRequiresFullScreen": True,
    "CADisableMinimumFrameDurationOnPhone": True,
}
REQUIRED_ARRAYS = {
    "UISupportedInterfaceOrientations": LANDSCAPE,
    "UISupportedInterfaceOrientations~ipad": LANDSCAPE,
}


def load_plist(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if not raw:
        raise ValueError("Info.plist is empty")
    try:
        pl = plistlib.loads(raw)
    except Exception as exc:
        raise ValueError("Info.plist is not a valid property list: %s" % exc)
    if not isinstance(pl, dict):
        raise ValueError("Info.plist root is %s, expected dict" % type(pl).__name__)
    fmt = plistlib.FMT_BINARY if raw.startswith(b"bplist00") else plistlib.FMT_XML
    return pl, fmt


def check_metadata(pl):
    problems = []
    for key, expected in REQUIRED_BOOLS.items():
        if key not in pl:
            problems.append("%s missing (expected %r)" % (key, expected))
        elif type(pl[key]) is not bool:
            problems.append("%s has type %s value %r (expected bool %r)"
                            % (key, type(pl[key]).__name__, pl[key], expected))
        elif pl[key] is not expected:
            problems.append("%s is %r, expected %r" % (key, pl[key], expected))
    for key, expected in REQUIRED_ARRAYS.items():
        if key not in pl:
            problems.append("%s missing (expected %r)" % (key, expected))
        elif not isinstance(pl[key], list) or any(not isinstance(x, str) for x in pl[key]):
            problems.append("%s has invalid value %r (expected string array %r)"
                            % (key, pl[key], expected))
        elif set(pl[key]) != set(expected) or len(pl[key]) != len(expected):
            problems.append("%s is %r, expected only %r" % (key, pl[key], expected))
    return problems


def write_atomic(path, data):
    directory = os.path.dirname(os.path.abspath(path)) or "."
    fd, tmp = tempfile.mkstemp(prefix=".Info.plist.", dir=directory)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        try:
            mode = os.stat(path).st_mode & 0o777
            os.chmod(tmp, mode)
        except OSError:
            pass
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def apply(path, verify_only=False):
    pl, fmt = load_plist(path)
    if not verify_only:
        for key, value in REQUIRED_BOOLS.items():
            pl[key] = value
        for key, value in REQUIRED_ARRAYS.items():
            pl[key] = list(value)
        data = plistlib.dumps(pl, fmt=fmt, sort_keys=False)
        write_atomic(path, data)
        # Re-read from disk and verify the persisted representation.
        pl, fmt = load_plist(path)
    problems = check_metadata(pl)
    if problems:
        for item in problems:
            print("ERROR: " + item, file=sys.stderr)
        return 1
    state = "verified" if verify_only else "patched and verified"
    print("Info.plist metadata %s (%s, %d booleans, %d orientation arrays)" % (
        state, "binary" if fmt == plistlib.FMT_BINARY else "xml",
        len(REQUIRED_BOOLS), len(REQUIRED_ARRAYS)))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("plist", help="path to iOS Info.plist")
    parser.add_argument("--verify-only", action="store_true",
                        help="do not modify; only check the metadata keys")
    args = parser.parse_args(argv)
    if not os.path.isfile(args.plist):
        print("ERROR: Info.plist not found: %s" % args.plist, file=sys.stderr)
        return 1
    try:
        return apply(args.plist, verify_only=args.verify_only)
    except (OSError, ValueError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
