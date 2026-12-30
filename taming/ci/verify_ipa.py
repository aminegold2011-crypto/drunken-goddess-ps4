#!/usr/bin/env python3
"""Verify an unsigned Taming Massage Parlor iOS IPA (stdlib only).

Extracted from the inline heredoc in `.github/workflows/taming-ios.yml`
(`Verify unsigned IPA package` step) and hardened so it can be run both:

  * in CI with the workflow's environment contract:
      IPA, IOS_BUNDLE_ID, IOS_BUNDLE_VERSION, IOS_BUILD_NUMBER, IOS_TARGET_OS
      (optional IOS_EXPECT_SCENE_LEVELS)
  * locally with CLI flags / `--report report.json`.

Checks performed:
  - zip structure: single Payload/<Name>.app, no zip-slip/absolute/backslash
    paths, no encrypted entries;
  - Info.plist: bundle id, short version, build number, MinimumOSVersion,
    UIFileSharingEnabled, landscape-only UISupportedInterfaceOrientations AND
    UISupportedInterfaceOrientations~ipad, UIDeviceFamily [1, 2],
    CFBundleSupportedPlatforms [iPhoneOS], and the metadata booleans written by
    the workflow's plist step (ITSAppUsesNonExemptEncryption=false,
    UIStatusBarHidden=true, UIViewControllerBasedStatusBarAppearance=false,
    UIRequiresFullScreen=true, CADisableMinimumFrameDurationOnPhone=true);
  - main executable: thin little-endian 64-bit Mach-O or fat Mach-O with an
    arm64 slice, MH_EXECUTE, iOS platform, minos == target OS (major.minor);
  - UnityFramework.framework/UnityFramework: arm64, MH_DYLIB, iOS platform;
  - IL2CPP payload: Data/Managed/Metadata/global-metadata.dat (non-empty);
  - Data/globalgamemanagers or Data/globalgamemanagers.assets (non-empty);
  - scene level files Data/levelN (non-empty), count >= --expect-scenes
    (default IOS_EXPECT_SCENE_LEVELS or 1; Taming builds pass 9);
  - unsigned: no _CodeSignature directory and no embedded.mobileprovision.

Exit codes: 0 all checks pass, 1 verification failed, 2 usage/config error.
Log lines keep the workflow's `[verify-ipa]` prefix and final `RESULT:` line.
The module also exposes owner-script-compatible `expected_settings()` and
`verify_ipa(path, expected=..., log=...)` helpers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import plistlib
import re
import struct
import sys
import zipfile

MH_MAGIC_64 = 0xFEEDFACF
FAT_MAGIC = 0xCAFEBABE
FAT_MAGIC_64 = 0xCAFEBABF
CPU_TYPE_ARM64 = 0x0100000C
MH_EXECUTE = 2
MH_DYLIB = 6
LC_VERSION_MIN_IPHONEOS = 0x25
LC_BUILD_VERSION = 0x32
PLATFORM_IOS = 2
MAX_NCMDS = 100000
MAX_FAT_SLICES = 32

LANDSCAPE_ONLY = {
    "UIInterfaceOrientationLandscapeLeft",
    "UIInterfaceOrientationLandscapeRight",
}
REQUIRED_BOOLS = {
    "ITSAppUsesNonExemptEncryption": False,
    "UIStatusBarHidden": True,
    "UIViewControllerBasedStatusBarAppearance": False,
    "UIRequiresFullScreen": True,
    "CADisableMinimumFrameDurationOnPhone": True,
}


class VerifyError(RuntimeError):
    """Configuration/usage problem (exit 2), not an IPA check failure."""


class MachOError(ValueError):
    """Malformed or unsupported Mach-O file."""


_LOG_SINK = None


def log(msg):
    if _LOG_SINK is not None:
        _LOG_SINK("[verify-ipa] " + msg)
        return
    print("[verify-ipa] " + msg, flush=True)


def parse_min_os(text, what="target OS"):
    parts = str(text).strip().split(".")
    try:
        nums = [int(p) for p in parts if p != ""]
    except ValueError:
        raise VerifyError("invalid %s %r" % (what, text))
    if not nums:
        raise VerifyError("invalid %s %r" % (what, text))
    while len(nums) < 2:
        nums.append(0)
    return (nums[0], nums[1])


def pack_version(major, minor=0, patch=0):
    return ((major & 0xFFFF) << 16) | ((minor & 0xFF) << 8) | (patch & 0xFF)


def unpack_version(v):
    return ((v >> 16) & 0xFFFF, (v >> 8) & 0xFF, v & 0xFF)


def _parse_thin_macho(data, offset, slice_end):
    """Parse one 64-bit little-endian Mach-O slice bounded by [offset, slice_end)."""
    if offset < 0 or slice_end > len(data) or slice_end - offset < 32:
        raise MachOError("file too small for mach_header_64 (%d bytes)" % max(0, slice_end - offset))
    magic = struct.unpack_from("<I", data, offset)[0]
    if magic != MH_MAGIC_64:
        raise MachOError("not a thin little-endian 64-bit Mach-O (magic=0x%08x)" % magic)
    (cputype, cpusubtype, filetype, ncmds, sizeofcmds,
     flags, _reserved) = struct.unpack_from("<IIIIIII", data, offset + 4)
    if ncmds > MAX_NCMDS:
        raise MachOError("unreasonable ncmds=%d" % ncmds)
    end = offset + 32 + sizeofcmds
    if end > slice_end:
        raise MachOError("sizeofcmds=%d extends past end of slice (%d bytes available)" % (
            sizeofcmds, max(0, slice_end - offset - 32)))
    pos = offset + 32
    platform = None
    build_minos = None
    version_min = None
    for index in range(ncmds):
        if pos + 8 > end:
            raise MachOError("load command %d header truncated at offset %d" % (index, pos - offset))
        cmd, cmdsize = struct.unpack_from("<II", data, pos)
        if cmdsize < 8:
            raise MachOError("load command %d has invalid cmdsize=%d" % (index, cmdsize))
        if pos + cmdsize > end:
            raise MachOError("load command %d (0x%x) overruns sizeofcmds" % (index, cmd))
        if cmd == LC_BUILD_VERSION:
            if cmdsize < 24:
                raise MachOError("LC_BUILD_VERSION cmdsize=%d < 24" % cmdsize)
            platform, build_minos, _sdk, ntools = struct.unpack_from("<IIII", data, pos + 8)
            if 24 + ntools * 8 > cmdsize:
                raise MachOError("LC_BUILD_VERSION ntools=%d overruns cmdsize" % ntools)
        elif cmd == LC_VERSION_MIN_IPHONEOS:
            if cmdsize < 16:
                raise MachOError("LC_VERSION_MIN_IPHONEOS cmdsize=%d < 16" % cmdsize)
            version_min, _sdk = struct.unpack_from("<II", data, pos + 8)
        pos += cmdsize
    return {
        "cputype": cputype,
        "cpusubtype": cpusubtype,
        "filetype": filetype,
        "ncmds": ncmds,
        "sizeofcmds": sizeofcmds,
        "platform": platform,
        "minos": build_minos,
        "version_min": version_min,
        "fat": False,
        "fat_slices": [],
    }


def macho_info(data):
    """Parse a thin 64-bit Mach-O or select the arm64 slice from a fat Mach-O.

    For a fat binary with an arm64 slice, that slice is parsed and validated.
    For a fat binary without arm64, the first parseable slice is returned so the
    caller can report the actual cputype (and reject it)."""
    if len(data) < 8:
        raise MachOError("file too small for a Mach-O header (%d bytes)" % len(data))
    be_magic = struct.unpack_from(">I", data, 0)[0]
    if be_magic in (FAT_MAGIC, FAT_MAGIC_64):
        is64 = be_magic == FAT_MAGIC_64
        nfat = struct.unpack_from(">I", data, 4)[0]
        if nfat < 1 or nfat > MAX_FAT_SLICES:
            raise MachOError("invalid fat nfat_arch=%d" % nfat)
        entry_size = 32 if is64 else 20
        table_end = 8 + nfat * entry_size
        if table_end > len(data):
            raise MachOError("fat arch table (%d bytes) extends past end of file (%d bytes)" % (
                table_end, len(data)))
        slices = []
        for i in range(nfat):
            off = 8 + i * entry_size
            cputype = struct.unpack_from(">I", data, off)[0]
            if is64:
                slice_off, slice_size = struct.unpack_from(">QQ", data, off + 8)
            else:
                slice_off, slice_size = struct.unpack_from(">II", data, off + 8)
            if slice_size < 32 or slice_off + slice_size > len(data):
                raise MachOError(
                    "fat slice %d (cputype=0x%x) out of bounds: offset=%d size=%d file=%d" % (
                        i, cputype, slice_off, slice_size, len(data)))
            slices.append({"cputype": cputype, "offset": slice_off, "size": slice_size})
        arm64 = [s for s in slices if s["cputype"] == CPU_TYPE_ARM64]
        errors = []
        for sl in (arm64 if arm64 else slices):
            try:
                info = _parse_thin_macho(data, sl["offset"], sl["offset"] + sl["size"])
            except MachOError as exc:
                if arm64:
                    raise MachOError("fat arm64 slice is invalid: %s" % exc)
                errors.append(str(exc))
                continue
            info["fat"] = True
            info["fat_slices"] = [
                {"cputype": s["cputype"], "offset": s["offset"], "size": s["size"]}
                for s in slices
            ]
            return info
        raise MachOError("fat Mach-O has no parseable slice: %s" % ("; ".join(errors) or "none"))
    return _parse_thin_macho(data, 0, len(data))


def validate_zip_entries(infos, fail):
    bad = False
    seen = set()
    for info in infos:
        name = info.filename
        if not name:
            fail("zip contains an entry with an empty name")
            bad = True
            continue
        if name in seen:
            fail("zip contains duplicate entry name: %s" % name)
            bad = True
        seen.add(name)
        if info.flag_bits & 0x1:
            fail("zip entry is encrypted: %s" % name)
            bad = True
        if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
            fail("zip entry has an absolute path: %s" % name)
            bad = True
        if "\\" in name:
            fail("zip entry contains a backslash: %s" % name)
            bad = True
        parts = name.rstrip("/").split("/")
        if any(part in ("..", "") for part in parts):
            fail("zip entry has an unsafe path segment: %s" % name)
            bad = True
        if name != "Payload" and not name.startswith("Payload/"):
            fail("unexpected/unsafe member path (outside Payload/): %s" % name)
            bad = True
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            fail("zip entry is a symlink: %s" % name)
            bad = True
    return not bad


def verify(ipa, want_id, want_ver, want_build, want_min_os,
           expect_scenes=1, require_plist_metadata=True):
    """Return (ok, failures, summary_dict). Logs detail lines as it goes."""
    fails = []

    def fail(msg):
        fails.append(msg)
        log("FAIL: " + msg)

    def check(cond, msg):
        if not cond:
            fail(msg)
        return cond

    summary = {
        "ipa": ipa,
        "expected": {
            "bundle_id": want_id,
            "version": want_ver,
            "build_number": want_build,
            "min_os": list(want_min_os),
            "expect_scenes": expect_scenes,
            "require_plist_metadata": require_plist_metadata,
        },
        "failures": fails,
    }
    if not os.path.isfile(ipa):
        fail("IPA not found: %s" % ipa)
        return False, fails, summary
    size = os.path.getsize(ipa)
    summary["size_bytes"] = size
    h = hashlib.sha256()
    with open(ipa, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    summary["sha256"] = h.hexdigest()
    log("ipa=%s size=%d sha256=%s" % (ipa, size, summary["sha256"]))
    if size == 0:
        fail("IPA is empty (0 bytes)")
        return False, fails, summary

    try:
        zf = zipfile.ZipFile(ipa)
    except (zipfile.BadZipFile, OSError) as exc:
        fail("IPA is not a readable zip archive: %s" % exc)
        return False, fails, summary
    with zf:
        try:
            infos = zf.infolist()
        except Exception as exc:  # pragma: no cover - defensive
            fail("cannot list zip entries: %s" % exc)
            return False, fails, summary
        if not validate_zip_entries(infos, fail):
            return False, fails, summary
        names = [i.filename for i in infos]
        nameset = set(names)
        summary["entries"] = len(names)

        # Exactly one top-level Payload/<something>.app bundle.
        apps = sorted({
            n.split("/")[1]
            for n in names
            if n.startswith("Payload/") and n.count("/") >= 1
            and n.split("/")[1].endswith(".app")
        })
        if len(apps) != 1:
            fail("expected exactly one Payload/*.app, found %r" % (apps,))
            return False, fails, summary
        app_name = apps[0]
        app_dir = "Payload/" + app_name
        summary["app"] = app_name
        plist_path = app_dir + "/Info.plist"
        if plist_path not in nameset:
            fail("Info.plist missing at %s" % plist_path)
            return False, fails, summary
        try:
            plist_bytes = zf.read(plist_path)
            if not plist_bytes:
                raise ValueError("empty file")
            pl = plistlib.loads(plist_bytes)
            if not isinstance(pl, dict):
                raise ValueError("root object is %s, expected dict" % type(pl).__name__)
        except Exception as exc:
            fail("Info.plist is not a valid property list: %s" % exc)
            return False, fails, summary

        got_id = pl.get("CFBundleIdentifier")
        got_ver = pl.get("CFBundleShortVersionString")
        got_build = pl.get("CFBundleVersion")
        got_min_os = pl.get("MinimumOSVersion")
        summary["plist"] = {
            "CFBundleIdentifier": got_id,
            "CFBundleShortVersionString": got_ver,
            "CFBundleVersion": got_build,
            "MinimumOSVersion": got_min_os,
            "CFBundleExecutable": pl.get("CFBundleExecutable"),
            "UISupportedInterfaceOrientations": pl.get("UISupportedInterfaceOrientations"),
            "UISupportedInterfaceOrientations~ipad": pl.get("UISupportedInterfaceOrientations~ipad"),
            "UIDeviceFamily": pl.get("UIDeviceFamily"),
            "CFBundleSupportedPlatforms": pl.get("CFBundleSupportedPlatforms"),
            "metadata": {k: pl.get(k, "<missing>") for k in REQUIRED_BOOLS},
        }
        log("app=%s id=%s version=%s build=%s minOS=%s" % (
            app_name, got_id, got_ver, got_build, got_min_os))

        check(got_id == want_id, "CFBundleIdentifier %r != %r" % (got_id, want_id))
        check(got_ver == want_ver, "CFBundleShortVersionString %r != %r" % (got_ver, want_ver))
        check(str(got_build) == want_build, "CFBundleVersion %r != %r" % (got_build, want_build))
        try:
            plist_min_os = parse_min_os(got_min_os, "Info.plist MinimumOSVersion")
        except VerifyError:
            plist_min_os = None
            fail("MinimumOSVersion missing or invalid: %r" % (got_min_os,))
        if plist_min_os is not None:
            check(plist_min_os == tuple(want_min_os[:2]),
                  "MinimumOSVersion %r != %r" % (got_min_os, "%d.%d" % tuple(want_min_os[:2])))
        check(pl.get("UIFileSharingEnabled") in (True, None),
              "unexpected UIFileSharingEnabled=%r" % (pl.get("UIFileSharingEnabled"),))

        iphone_orients = pl.get("UISupportedInterfaceOrientations")
        check(isinstance(iphone_orients, list) and set(iphone_orients) == LANDSCAPE_ONLY,
              "iPhone orientations unexpected/missing (UISupportedInterfaceOrientations): %r" % (iphone_orients,))
        ipad_orients = pl.get("UISupportedInterfaceOrientations~ipad")
        check(isinstance(ipad_orients, list) and set(ipad_orients) == LANDSCAPE_ONLY,
              "iPad orientations unexpected/missing (UISupportedInterfaceOrientations~ipad): %r" % (ipad_orients,))

        families = pl.get("UIDeviceFamily")
        check(isinstance(families, list)
              and len(families) == 2
              and all(type(x) is int for x in families)
              and sorted(families) == [1, 2],
              "UIDeviceFamily %r does not target iPhone+iPad (1,2)" % (families,))
        platforms = pl.get("CFBundleSupportedPlatforms")
        check(isinstance(platforms, list) and platforms == ["iPhoneOS"],
              "CFBundleSupportedPlatforms %r != ['iPhoneOS']" % (platforms,))

        if require_plist_metadata:
            for key, expected in REQUIRED_BOOLS.items():
                got = pl.get(key, "<missing>")
                check(got is expected, "%s is %r, expected %r" % (key, got, expected))

        exec_name = pl.get("CFBundleExecutable")
        check(isinstance(exec_name, str) and exec_name.strip() != "" and "/" not in exec_name,
              "invalid CFBundleExecutable %r" % (exec_name,))
        exe_path = app_dir + "/" + (exec_name if isinstance(exec_name, str) else "")
        if not check(exe_path in nameset, "app executable missing in IPA: " + exe_path):
            exe_data = None
        else:
            try:
                exe_data = zf.read(exe_path)
            except Exception as exc:
                fail("cannot read app executable: %s" % exc)
                exe_data = None
        if exe_data is not None:
            summary["executable"] = {"path": exe_path, "size": len(exe_data)}
            if not check(len(exe_data) > 0, "app executable is empty"):
                pass
            else:
                try:
                    info = macho_info(exe_data)
                except MachOError as exc:
                    fail("app executable Mach-O invalid: %s" % exc)
                    info = None
                if info is not None:
                    summary["executable"].update({
                        "cputype": info["cputype"], "filetype": info["filetype"],
                        "platform": info["platform"], "fat": info["fat"],
                        "fat_slices": info["fat_slices"],
                        "minos": list(unpack_version(info["minos"])) if info["minos"] is not None else None,
                        "version_min": list(unpack_version(info["version_min"])) if info["version_min"] is not None else None,
                    })
                    if info["fat"]:
                        log("app executable: fat Mach-O, selected arm64 slice")
                    check(info["cputype"] == CPU_TYPE_ARM64,
                          "app executable is not Mach-O arm64 (cputype=0x%x)" % info["cputype"])
                    check(info["filetype"] == MH_EXECUTE,
                          "app executable filetype %r != MH_EXECUTE(2)" % (info["filetype"],))
                    mv = info["minos"] if info["minos"] is not None else info["version_min"]
                    if info["minos"] is not None:
                        check(info["platform"] == PLATFORM_IOS,
                              "app executable platform %r != iOS(2)" % (info["platform"],))
                    elif info["version_min"] is None:
                        fail("app executable has neither LC_BUILD_VERSION nor LC_VERSION_MIN_IPHONEOS")
                    if mv is None:
                        fail("app executable has no minimum OS load command")
                    else:
                        exe_min_os = unpack_version(mv)
                        check(exe_min_os[:2] == tuple(want_min_os[:2]),
                              "app executable minos %r != %r" % (exe_min_os, tuple(want_min_os[:2])))
                        summary["executable"]["min_os"] = list(exe_min_os)
                        log("app executable: arm64 iOS minos=%r" % (exe_min_os,))

        fw_path = app_dir + "/Frameworks/UnityFramework.framework/UnityFramework"
        if not check(fw_path in nameset, "UnityFramework.framework/UnityFramework missing: " + fw_path):
            pass
        else:
            try:
                fw_data = zf.read(fw_path)
            except Exception as exc:
                fail("cannot read UnityFramework: %s" % exc)
                fw_data = None
            if fw_data is not None:
                summary["unity_framework"] = {"path": fw_path, "size": len(fw_data)}
                if not check(len(fw_data) > 0, "UnityFramework binary is empty"):
                    pass
                else:
                    try:
                        fwinfo = macho_info(fw_data)
                    except MachOError as exc:
                        fail("UnityFramework Mach-O invalid: %s" % exc)
                        fwinfo = None
                    if fwinfo is not None:
                        summary["unity_framework"].update({
                            "cputype": fwinfo["cputype"], "filetype": fwinfo["filetype"],
                            "platform": fwinfo["platform"], "fat": fwinfo["fat"],
                            "fat_slices": fwinfo["fat_slices"],
                        })
                        check(fwinfo["cputype"] == CPU_TYPE_ARM64,
                              "UnityFramework is not Mach-O arm64 (cputype=0x%x)" % fwinfo["cputype"])
                        check(fwinfo["filetype"] == MH_DYLIB,
                              "UnityFramework filetype %r != MH_DYLIB(6)" % (fwinfo["filetype"],))
                        if fwinfo["minos"] is not None:
                            check(fwinfo["platform"] == PLATFORM_IOS,
                                  "UnityFramework platform %r != iOS(2)" % (fwinfo["platform"],))
                        elif fwinfo["version_min"] is None:
                            fail("UnityFramework has neither LC_BUILD_VERSION nor LC_VERSION_MIN_IPHONEOS")
                        else:
                            log("UnityFramework: legacy LC_VERSION_MIN_IPHONEOS")
                        log("UnityFramework: arm64 iOS dylib")

        gmd = app_dir + "/Data/Managed/Metadata/global-metadata.dat"
        if gmd in nameset:
            check(zf.getinfo(gmd).file_size > 0, "IL2CPP global-metadata.dat is empty")
        else:
            fail("IL2CPP global-metadata.dat missing: " + gmd)

        ggm_names = [app_dir + "/Data/globalgamemanagers",
                     app_dir + "/Data/globalgamemanagers.assets"]
        ggm_present = [n for n in ggm_names if n in nameset]
        if not ggm_present:
            fail("Data/globalgamemanagers and Data/globalgamemanagers.assets are both missing")
        elif not any(zf.getinfo(n).file_size > 0 for n in ggm_present):
            fail("Data/globalgamemanagers file is empty")

        level_re = re.compile(r"^" + re.escape(app_dir) + r"/Data/level(\d+)$")
        levels = {}
        for info in infos:
            m = level_re.match(info.filename)
            if m and info.file_size > 0:
                levels[int(m.group(1))] = info.file_size
        summary["scene_levels"] = sorted(levels)
        check(len(levels) >= expect_scenes,
              "expected >= %d non-empty scene level files (Data/levelN), found %d: %r" % (
                  expect_scenes, len(levels), sorted(levels)))
        log("scene level files: %s" % (
            ", ".join("level%d" % i for i in sorted(levels)) or "(none)"))

        bad_sig = [n for n in names if "_CodeSignature" in n.split("/")]
        check(not bad_sig, "IPA contains _CodeSignature entries (%d)" % len(bad_sig))
        bad_prov = [n for n in names if n.endswith("embedded.mobileprovision")]
        check(not bad_prov, "IPA contains embedded.mobileprovision entries (%d)" % len(bad_prov))
        log("entries=%d, unsigned=%s" % (len(names), "no" if (bad_sig or bad_prov) else "yes"))

    ok = not fails
    summary["ok"] = ok
    return ok, fails, summary


def expected_settings(env=None):
    """Owner-compatible helper: build expected settings dict from environment."""
    env = os.environ if env is None else env
    return {
        "bundle_id": env.get("IOS_BUNDLE_ID") or "com.warumiyo.tamingmassageparlor",
        "version": env.get("IOS_BUNDLE_VERSION") or "1.0.0",
        "build_number": str(env.get("IOS_BUILD_NUMBER") or "1"),
        "min_os": parse_min_os(env.get("IOS_TARGET_OS") or "15.0"),
    }


def verify_ipa(ipa_path, expected=None, log=None):
    """Compatibility wrapper matching tam06's owner script API.

    Returns the list of failure strings (empty means pass). `log`, if given, is
    called with each '[verify-ipa] ...' detail line instead of printing.
    """
    global _LOG_SINK
    expected = expected or expected_settings()
    want_min_os = parse_min_os("%d.%d" % tuple(expected["min_os"][:2]))
    saved = _LOG_SINK
    _LOG_SINK = log
    try:
        _ok, fails, _summary = verify(
            ipa_path, expected["bundle_id"], expected["version"],
            str(expected["build_number"]), want_min_os,
            expect_scenes=int(os.environ.get("IOS_EXPECT_SCENE_LEVELS", "1")),
            require_plist_metadata=True)
    finally:
        _LOG_SINK = saved
    return fails


def build_parser():
    p = argparse.ArgumentParser(
        description="Verify an unsigned Taming Massage Parlor iOS IPA.")
    p.add_argument("ipa_pos", nargs="?", default="", metavar="IPA",
                   help="path to IPA (alternative to --ipa; default: $IPA)")
    p.add_argument("--ipa", default=os.environ.get("IPA", ""),
                   help="path to IPA (default: $IPA)")
    p.add_argument("--bundle-id", default=os.environ.get("IOS_BUNDLE_ID", ""),
                   help="expected CFBundleIdentifier (default: $IOS_BUNDLE_ID)")
    p.add_argument("--version", default=os.environ.get("IOS_BUNDLE_VERSION", ""),
                   help="expected CFBundleShortVersionString (default: $IOS_BUNDLE_VERSION)")
    p.add_argument("--build-number", default=os.environ.get("IOS_BUILD_NUMBER", ""),
                   help="expected CFBundleVersion (default: $IOS_BUILD_NUMBER)")
    p.add_argument("--min-os", default=os.environ.get("IOS_TARGET_OS", "15.0"),
                   help="expected minimum iOS version (default: $IOS_TARGET_OS or 15.0)")
    p.add_argument("--expect-scenes",
                   default=os.environ.get("IOS_EXPECT_SCENE_LEVELS", "1"),
                   help="minimum number of non-empty Data/levelN entries to require "
                        "(default: $IOS_EXPECT_SCENE_LEVELS or 1; Taming builds: 9)")
    p.add_argument("--no-require-plist-metadata", action="store_true",
                   help="do not enforce the workflow plist metadata booleans "
                        "(diagnostic mode only)")
    p.add_argument("--report", default="",
                   help="write a JSON verification report to this path")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    ipa = args.ipa or args.ipa_pos
    try:
        if not ipa:
            raise VerifyError("IPA path is required via positional IPA, --ipa or $IPA")
        for name, value in (("--bundle-id", args.bundle_id), ("--version", args.version),
                            ("--build-number", args.build_number)):
            if not value:
                raise VerifyError("%s is required via CLI or environment" % name)
        want_min_os = parse_min_os(args.min_os, "target OS")
        try:
            expect_scenes = int(args.expect_scenes)
        except ValueError:
            raise VerifyError("invalid --expect-scenes/IOS_EXPECT_SCENE_LEVELS %r" % (args.expect_scenes,))
        if expect_scenes < 1:
            raise VerifyError("--expect-scenes must be >= 1")
    except VerifyError as exc:
        print("[verify-ipa] ERROR: " + str(exc), file=sys.stderr)
        return 2

    ok, fails, summary = verify(
        ipa, args.bundle_id, args.version, str(args.build_number), want_min_os,
        expect_scenes=expect_scenes,
        require_plist_metadata=not args.no_require_plist_metadata)
    if args.report:
        try:
            with open(args.report, "w", encoding="utf-8") as fh:
                json.dump(summary, fh, indent=2, sort_keys=True)
                fh.write("\n")
            log("report written: %s" % args.report)
        except OSError as exc:
            log("WARNING: could not write report %s: %s" % (args.report, exc))
    if not ok:
        print("[verify-ipa] RESULT: FAILED (%d failures)" % len(fails), flush=True)
        for item in fails:
            print("  - " + item, flush=True)
        return 1
    print("[verify-ipa] RESULT: OK", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
