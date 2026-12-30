#!/usr/bin/env python3
"""Verify an unsigned iOS IPA produced by the Taming CI workflow.

Usage: verify_ipa.py <Taming-unsigned.ipa>

Environment (all except IPA optional, falling back to the Taming defaults):
  IPA                  path to the .ipa file (or pass as first argument)
  IOS_BUNDLE_ID        expected CFBundleIdentifier
  IOS_BUNDLE_VERSION   expected CFBundleShortVersionString
  IOS_BUILD_NUMBER     expected CFBundleVersion
  IOS_TARGET_OS        expected MinimumOSVersion (major.minor)

Exit code 0 only when every check passes. This is a standalone extraction and
hardening of the Python embedded in .github/workflows/taming-ios.yml: it also
checks the iPad orientation array and DeviceFamily metadata, supports fat
Mach-O binaries (picks the arm64 slice), and rejects unsafe/unexpected IPA
member paths. It uses only the Python standard library.
"""
import os
import plistlib
import struct
import sys
import zipfile

DEFAULT_BUNDLE_ID = "com.warumiyo.tamingmassageparlor"
DEFAULT_VERSION = "1.0.0"
DEFAULT_BUILD_NUMBER = "1"
DEFAULT_TARGET_OS = "15.0"

ARM64_CPUTYPE = 0x0100000C
MH_EXECUTE = 2
MH_DYLIB = 6
PLATFORM_IOS = 2
LC_BUILD_VERSION = 0x32
LC_VERSION_MIN_IPHONEOS = 0x25
FAT_MAGIC = 0xCAFEBABE
FAT_MAGIC_64 = 0xCAFEBABF

LANDSCAPE = {"UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"}


def _macho_slice_is_arm64(data, offset):
    """Return (slice_dict, is_fat) or None if the slice at offset is invalid."""
    if offset < 0 or offset + 32 > len(data):
        return None
    magic = struct.unpack_from("<I", data, offset)[0]
    if magic != 0xFEEDFACF:  # MH_MAGIC_64 (little-endian)
        return None
    cputype, cpusubtype, filetype, ncmds, sizeofcmds, flags, reserved = struct.unpack_from(
        "<IIIIIII", data, offset + 4
    )
    pos = offset + 32
    end = min(len(data), offset + 32 + sizeofcmds)
    platform = None
    build_minos = None
    version_min = None
    for _ in range(ncmds):
        if pos + 8 > end:
            break
        cmd, cmdsize = struct.unpack_from("<II", data, pos)
        if cmdsize < 8:
            break
        if cmd == LC_BUILD_VERSION and cmdsize >= 24 and pos + 24 <= end:
            platform, build_minos, sdk, ntools = struct.unpack_from("<IIII", data, pos + 8)
        elif cmd == LC_VERSION_MIN_IPHONEOS and cmdsize >= 16 and pos + 16 <= end:
            version_min, sdk = struct.unpack_from("<II", data, pos + 8)
        pos += cmdsize
    return {
        "cputype": cputype,
        "cpusubtype": cpusubtype,
        "filetype": filetype,
        "platform": platform,
        "minos": build_minos,
        "version_min": version_min,
    }


def macho_info(data):
    """Parse a thin arm64 Mach-O or select the arm64 slice of a fat binary.

    Returns a slice dict for arm64, or a dict with cputype/filetype/platform
    fields parsed from the first slice when no arm64 slice exists (so callers
    can report the actual architecture). Returns None when no Mach-O is found.
    """
    if len(data) < 32:
        return None
    magic = struct.unpack_from("<I", data, 0)[0]
    if magic == 0xFEEDFACF:
        return _macho_slice_is_arm64(data, 0)
    # Fat headers are always big-endian; read the first four bytes as BE too.
    be_magic = struct.unpack_from(">I", data, 0)[0]
    if be_magic in (FAT_MAGIC, FAT_MAGIC_64):
        is64 = be_magic == FAT_MAGIC_64
        nfat = struct.unpack_from(">I", data, 4)[0]
        if nfat <= 0 or nfat > 32:
            return None
        entry_size = 32 if is64 else 20
        slices = []
        for i in range(nfat):
            off = 8 + i * entry_size
            if off + entry_size > len(data):
                break
            cputype = struct.unpack_from(">I", data, off)[0]
            if is64:
                slice_off = struct.unpack_from(">Q", data, off + 8)[0]
                slice_size = struct.unpack_from(">Q", data, off + 16)[0]
            else:
                slice_off = struct.unpack_from(">I", data, off + 8)[0]
                slice_size = struct.unpack_from(">I", data, off + 12)[0]
            slices.append((cputype, slice_off, slice_size))
        for cputype, slice_off, slice_size in slices:
            if cputype == ARM64_CPUTYPE and slice_off + slice_size <= len(data):
                info = _macho_slice_is_arm64(data, slice_off)
                if info is not None:
                    return info
        # No arm64 slice: report the first parseable slice to aid diagnostics.
        for _cputype, slice_off, slice_size in slices:
            info = _macho_slice_is_arm64(data, slice_off)
            if info is not None:
                return info
    return None


def unpack_version(v):
    return ((v >> 16) & 0xFFFF, (v >> 8) & 0xFF, v & 0xFF)


def parse_expected_version(text):
    parts = []
    for piece in str(text).split("."):
        if not piece.isdigit():
            raise ValueError("invalid version component in %r" % text)
        parts.append(int(piece))
    if len(parts) < 2:
        parts.append(0)
    return tuple(parts[:2])


def expected_settings(env=None):
    env = os.environ if env is None else env
    return {
        "bundle_id": env.get("IOS_BUNDLE_ID") or DEFAULT_BUNDLE_ID,
        "version": env.get("IOS_BUNDLE_VERSION") or DEFAULT_VERSION,
        "build_number": str(env.get("IOS_BUILD_NUMBER") or DEFAULT_BUILD_NUMBER),
        "min_os": parse_expected_version(env.get("IOS_TARGET_OS") or DEFAULT_TARGET_OS),
    }


def verify_ipa(ipa_path, expected=None, log=print):
    """Verify ipa_path and return a list of failure strings (empty = pass)."""
    expected = expected or expected_settings()
    want_id = expected["bundle_id"]
    want_ver = expected["version"]
    want_build = str(expected["build_number"])
    want_min_os = tuple(expected["min_os"])
    fails = []

    def fail(msg):
        fails.append(msg)
        log("[verify-ipa] FAIL: " + msg)

    def check(cond, msg):
        if not cond:
            fail(msg)
        return cond

    try:
        zf = zipfile.ZipFile(ipa_path)
    except Exception as exc:
        fail("cannot open IPA as zip: %s" % exc)
        return fails

    with zf:
        names = zf.namelist()
        nameset = set(names)
        bad = []
        for n in names:
            norm = n.replace("\\", "/")
            if norm.startswith("/") or norm.startswith("../") or "/../" in norm or norm == "..":
                bad.append(n)
            elif not (norm == "Payload" or norm.startswith("Payload/")):
                bad.append(n)
            elif n != norm:
                bad.append(n)
        check(not bad, "IPA contains unexpected/unsafe member paths: %r" % (bad[:5],))
        check(len(names) > 0, "IPA zip is empty")
        apps = sorted(
            {
                n.split("/")[1]
                for n in names
                if n.startswith("Payload/") and n.count("/") >= 2 and n.split("/")[1].endswith(".app")
            }
        )
        if len(apps) != 1:
            fail("expected exactly one Payload/*.app, found %r" % (apps,))
            return fails
        app = "Payload/" + apps[0]
        infos = [n for n in names if n == app + "/Info.plist" or n == app.rstrip("/") + "/Info.plist"]
        if not infos:
            cands = [
                n
                for n in names
                if n.endswith("/Info.plist") and n.startswith("Payload/") and n.count("/") <= 3
            ]
            if not cands:
                fail("no Info.plist under Payload")
                return fails
            infos = [cands[0]]
        plist_path = infos[0]
        app_dir = os.path.dirname(plist_path)
        app_name = os.path.basename(app_dir)
        try:
            pl = plistlib.loads(zf.read(plist_path))
        except Exception as exc:
            fail("Info.plist is not a valid property list: %s" % exc)
            return fails
        if not isinstance(pl, dict):
            fail("Info.plist root is not a dictionary")
            return fails
        log(
            "app=%s id=%s version=%s build=%s minOS=%s"
            % (
                app_name,
                pl.get("CFBundleIdentifier"),
                pl.get("CFBundleShortVersionString"),
                pl.get("CFBundleVersion"),
                pl.get("MinimumOSVersion"),
            )
        )
        check(pl.get("CFBundleIdentifier") == want_id, "CFBundleIdentifier %r != %r" % (pl.get("CFBundleIdentifier"), want_id))
        check(
            pl.get("CFBundleShortVersionString") == want_ver,
            "CFBundleShortVersionString %r != %r" % (pl.get("CFBundleShortVersionString"), want_ver),
        )
        check(str(pl.get("CFBundleVersion")) == want_build, "CFBundleVersion %r != %r" % (pl.get("CFBundleVersion"), want_build))
        min_os = str(pl.get("MinimumOSVersion", ""))
        try:
            got_min_os = parse_expected_version(min_os)
        except ValueError:
            got_min_os = None
        check(got_min_os == want_min_os, "MinimumOSVersion %r != %r" % (min_os, want_min_os))
        check(pl.get("UIFileSharingEnabled") in (True, None), "unexpected UIFileSharingEnabled")
        for key, label in (
            ("UISupportedInterfaceOrientations", "iPhone"),
            ("UISupportedInterfaceOrientations~ipad", "iPad"),
        ):
            orients = pl.get(key)
            if not isinstance(orients, list):
                fail("%s orientations missing or not an array (%s)" % (label, key))
                continue
            check(
                set(orients) == LANDSCAPE,
                "unexpected %s orientations (%s) %r" % (label, key, set(orients)),
            )
        # Unity 6000 iOS builds with targetDevice=iPhoneAndiPad produce
        # UIDeviceFamily [1, 2]; Xcode stamps CFBundleSupportedPlatforms.
        device_family = pl.get("UIDeviceFamily")
        if not isinstance(device_family, (list, tuple)):
            fail("UIDeviceFamily missing or not an array (%r)" % (device_family,))
        else:
            check(
                sorted(str(x) for x in device_family) == ["1", "2"],
                "UIDeviceFamily %r != [1, 2]" % (device_family,),
            )
        platforms = pl.get("CFBundleSupportedPlatforms")
        if not isinstance(platforms, (list, tuple)):
            fail("CFBundleSupportedPlatforms missing or not an array (%r)" % (platforms,))
        else:
            check(platforms == ["iPhoneOS"], "CFBundleSupportedPlatforms %r != ['iPhoneOS']" % (platforms,))
        # Workflow Info.plist metadata assertions (present in the archived app).
        for key, want in (
            ("ITSAppUsesNonExemptEncryption", False),
            ("UIStatusBarHidden", True),
            ("UIViewControllerBasedStatusBarAppearance", False),
            ("UIRequiresFullScreen", True),
            ("CADisableMinimumFrameDurationOnPhone", True),
        ):
            check(key in pl, "Info.plist metadata key missing: " + key)
            check(pl.get(key) == want, "Info.plist %s=%r, expected %r" % (key, pl.get(key), want))

        exec_name = pl.get("CFBundleExecutable")
        if not isinstance(exec_name, str) or not exec_name or "/" in exec_name or "\\" in exec_name:
            fail("CFBundleExecutable missing or invalid: %r" % (exec_name,))
            exe_path = None
        else:
            exe_path = app_dir + "/" + exec_name
            check(exe_path in nameset, "app executable missing in IPA: " + exe_path)
        if exe_path and exe_path in nameset:
            info = macho_info(zf.read(exe_path))
            check(info is not None and info["cputype"] == ARM64_CPUTYPE, "app executable is not Mach-O arm64: %r" % (info,))
            if info:
                check(info["filetype"] == MH_EXECUTE, "app executable filetype %r != MH_EXECUTE(2)" % (info["filetype"],))
                check(info["platform"] == PLATFORM_IOS, "app executable platform %r != iOS(2)" % (info["platform"],))
                mv = info["minos"] if info["minos"] is not None else info["version_min"]
                check(
                    mv is not None and unpack_version(mv)[:2] == want_min_os,
                    "app executable minos %r != %r" % (mv, want_min_os),
                )
                if mv is not None:
                    log("app executable: arm64 iOS minos=%r" % (unpack_version(mv),))
        fw = app_dir + "/Frameworks/UnityFramework.framework/UnityFramework"
        check(fw in nameset, "UnityFramework.framework/UnityFramework missing: " + fw)
        if fw in nameset:
            fwinfo = macho_info(zf.read(fw))
            check(fwinfo is not None and fwinfo["cputype"] == ARM64_CPUTYPE, "UnityFramework is not Mach-O arm64: %r" % (fwinfo,))
            if fwinfo:
                check(fwinfo["filetype"] == MH_DYLIB, "UnityFramework filetype %r != MH_DYLIB(6)" % (fwinfo["filetype"],))
                check(fwinfo["platform"] == PLATFORM_IOS, "UnityFramework platform %r != iOS(2)" % (fwinfo["platform"],))
                log("UnityFramework: arm64 iOS dylib")
        check(
            app_dir + "/Data/Managed/Metadata/global-metadata.dat" in nameset,
            "IL2CPP global-metadata.dat missing",
        )
        check(
            app_dir + "/Data/globalgamemanagers" in nameset or app_dir + "/Data/globalgamemanagers.assets" in nameset,
            "Data/globalgamemanagers missing",
        )
        levels = [
            n
            for n in names
            if n.startswith(app_dir + "/Data/level") and not n.endswith("/") and zf.getinfo(n).file_size > 0
        ]
        check(len(levels) >= 1, "no scene level* file in IPA")
        if levels:
            log("scene level files: %s" % ", ".join(sorted(os.path.basename(n) for n in levels)))
        has_signature = any("_CodeSignature/" in n for n in names) or any(
            n.endswith("embedded.mobileprovision") for n in names
        )
        check(not any("_CodeSignature/" in n for n in names), "IPA contains _CodeSignature")
        check(not any(n.endswith("embedded.mobileprovision") for n in names), "IPA contains embedded.mobileprovision")
        log("entries=%d, unsigned=%s" % (len(names), "no" if has_signature else "yes"))
    return fails


def main(argv=None):
    argv = sys.argv if argv is None else argv
    ipa = None
    if len(argv) == 2:
        ipa = argv[1]
    elif len(argv) == 1:
        ipa = os.environ.get("IPA")
    if not ipa:
        print("usage: verify_ipa.py <Taming-unsigned.ipa> (or set IPA)", file=sys.stderr)
        return 2
    try:
        sys.stdout.reconfigure(errors="backslashreplace")
    except Exception:
        pass
    fails = verify_ipa(ipa)
    if fails:
        print("[verify-ipa] RESULT: FAILED (%d failures)" % len(fails), flush=True)
        for item in fails:
            print("  - " + item, flush=True)
        return 1
    print("[verify-ipa] RESULT: OK", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
