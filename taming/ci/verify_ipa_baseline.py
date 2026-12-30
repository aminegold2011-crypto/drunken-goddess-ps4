import os, plistlib, struct, sys, zipfile

try:
    sys.stdout.reconfigure(errors="backslashreplace")
except Exception:
    pass
IPA = os.environ["IPA"]
WANT_ID = os.environ["IOS_BUNDLE_ID"]
WANT_VER = os.environ["IOS_BUNDLE_VERSION"]
WANT_BUILD = str(os.environ["IOS_BUILD_NUMBER"])
WANT_MIN_OS = tuple(int(x) for x in os.environ.get("IOS_TARGET_OS", "15.0").split("."))
FAILS = []

def log(msg):
    print("[verify-ipa] " + msg, flush=True)

def fail(msg):
    FAILS.append(msg)
    print("[verify-ipa] FAIL: " + msg, flush=True)

def check(cond, msg):
    if not cond:
        fail(msg)
    return cond

def macho_info(data):
    if len(data) < 32:
        return None
    magic = struct.unpack("<I", data[:4])[0]
    if magic != 0xFEEDFACF:  # MH_MAGIC_64 (little-endian)
        return None
    cputype, cpusubtype, filetype, ncmds, sizeofcmds, flags, reserved = struct.unpack("<IIIIIII", data[4:32])
    pos = 32
    platform = None
    build_minos = None
    version_min = None
    for _ in range(ncmds):
        if pos + 8 > len(data):
            break
        cmd, cmdsize = struct.unpack("<II", data[pos:pos + 8])
        if cmdsize < 8:
            break
        if cmd == 0x32 and cmdsize >= 24:  # LC_BUILD_VERSION
            platform, build_minos, sdk, ntools = struct.unpack("<IIII", data[pos + 8:pos + 24])
        elif cmd == 0x25 and cmdsize >= 16:  # LC_VERSION_MIN_IPHONEOS
            version_min, sdk = struct.unpack("<II", data[pos + 8:pos + 16])
        pos += cmdsize
    return {"cputype": cputype, "filetype": filetype, "platform": platform,
            "minos": build_minos, "version_min": version_min}

def unpack_version(v):
    return ((v >> 16) & 0xFFFF, (v >> 8) & 0xFF, v & 0xFF)

with zipfile.ZipFile(IPA) as zf:
    names = zf.namelist()
    nameset = set(names)
    apps = sorted({n.split("/")[1] for n in names if n.startswith("Payload/") and n.count("/") >= 2 and n.split("/")[1].endswith(".app")})
    if len(apps) != 1:
        fail("expected exactly one Payload/*.app, found %r" % (apps,))
        print("RESULT: FAILED")
        sys.exit(1)
    app = "Payload/" + apps[0]
    infos = [n for n in names if n in (app + "/Info.plist", app.rstrip("/") + "/Info.plist")]
    if not infos:
        # Unity archives may nest the app one level deeper
        cands = [n for n in names if n.endswith("/Info.plist") and n.startswith("Payload/") and n.count("/") <= 3]
        if not cands:
            fail("no Info.plist under Payload")
            sys.exit(1)
        infos = [cands[0]]
    plist_path = infos[0]
    app_dir = os.path.dirname(plist_path)
    app_name = os.path.basename(app_dir)
    pl = plistlib.loads(zf.read(plist_path))
    log("app=%s id=%s version=%s build=%s minOS=%s" % (app_name, pl.get("CFBundleIdentifier"), pl.get("CFBundleShortVersionString"), pl.get("CFBundleVersion"), pl.get("MinimumOSVersion")))
    check(pl.get("CFBundleIdentifier") == WANT_ID, "CFBundleIdentifier %r != %r" % (pl.get("CFBundleIdentifier"), WANT_ID))
    check(pl.get("CFBundleShortVersionString") == WANT_VER, "CFBundleShortVersionString %r != %r" % (pl.get("CFBundleShortVersionString"), WANT_VER))
    check(str(pl.get("CFBundleVersion")) == WANT_BUILD, "CFBundleVersion %r != %r" % (pl.get("CFBundleVersion"), WANT_BUILD))
    min_os = str(pl.get("MinimumOSVersion", ""))
    check(tuple(int(x) for x in min_os.split("."))[:2] == WANT_MIN_OS, "MinimumOSVersion %r != %r" % (min_os, WANT_MIN_OS))
    check(pl.get("UIFileSharingEnabled") in (True, None), "unexpected UIFileSharingEnabled")
    orients = set(pl.get("UISupportedInterfaceOrientations", []))
    check(orients == {"UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"}, "unexpected orientations %r" % (orients,))
    exec_name = pl.get("CFBundleExecutable", "")
    exe_path = app_dir + "/" + exec_name
    check(exe_path in nameset, "app executable missing in IPA: " + exe_path)
    if exe_path in nameset:
        info = macho_info(zf.read(exe_path))
        check(info is not None and info["cputype"] == 0x0100000C, "app executable is not Mach-O arm64: %r" % (info,))
        if info:
            check(info["filetype"] == 2, "app executable filetype %r != MH_EXECUTE(2)" % (info["filetype"],))
            check(info["platform"] == 2, "app executable platform %r != iOS(2)" % (info["platform"],))
            mv = info["minos"] if info["minos"] is not None else info["version_min"]
            check(mv is not None and unpack_version(mv)[:2] == WANT_MIN_OS, "app executable minos %r != %r" % (mv, WANT_MIN_OS))
            log("app executable: arm64 iOS minos=%r" % (unpack_version(mv),))
    fw = app_dir + "/Frameworks/UnityFramework.framework/UnityFramework"
    check(fw in nameset, "UnityFramework.framework/UnityFramework missing: " + fw)
    if fw in nameset:
        fwinfo = macho_info(zf.read(fw))
        check(fwinfo is not None and fwinfo["cputype"] == 0x0100000C, "UnityFramework is not Mach-O arm64: %r" % (fwinfo,))
        if fwinfo:
            check(fwinfo["filetype"] == 6, "UnityFramework filetype %r != MH_DYLIB(6)" % (fwinfo["filetype"],))
            check(fwinfo["platform"] == 2, "UnityFramework platform %r != iOS(2)" % (fwinfo["platform"],))
            log("UnityFramework: arm64 iOS dylib")
    check(app_dir + "/Data/Managed/Metadata/global-metadata.dat" in nameset, "IL2CPP global-metadata.dat missing")
    check(app_dir + "/Data/globalgamemanagers" in nameset or app_dir + "/Data/globalgamemanagers.assets" in nameset, "Data/globalgamemanagers missing")
    levels = [n for n in names if n.startswith(app_dir + "/Data/level") and zf.getinfo(n).file_size > 0]
    check(len(levels) >= 1, "no scene level* file in IPA")
    log("scene level files: %s" % ", ".join(sorted(os.path.basename(n) for n in levels)))
    check(not any("_CodeSignature/" in n for n in names), "IPA contains _CodeSignature")
    check(not any(n.endswith("embedded.mobileprovision") for n in names), "IPA contains embedded.mobileprovision")
    log("entries=%d, unsigned=yes" % len(names))
if FAILS:
    print("[verify-ipa] RESULT: FAILED (%d failures)" % len(FAILS), flush=True)
    for item in FAILS:
        print("  - " + item, flush=True)
    sys.exit(1)
print("[verify-ipa] RESULT: OK", flush=True)
