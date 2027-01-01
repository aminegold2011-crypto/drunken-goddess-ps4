#!/usr/bin/env python3
"""Independent raw scan of the ORIGINAL shipping exe / launcher for boot + entry strings.

Agent-10 (par01, P01-A). Stdlib only. Reads the original Windows binaries directly
from C:\\dgps4-cache\\original and reports ASCII + UTF-16LE occurrences with file
offsets. Does NOT read any repo analysis JSON.
"""
import hashlib
import json
import os
import struct
import sys

ORIG = r"C:\dgps4-cache\original"
GAME = os.path.join(ORIG, "PUKEY_GODDESS_SHOT_TRICK")
SHIPPING = os.path.join(GAME, "Binaries", "Win64", "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
LAUNCHER = os.path.join(ORIG, "PUKEY_GODDESS_SHOT_TRICK.exe")

NEEDLES = [
    # launch switches / command-line options
    "-NoEOS", "NoEOS", "-noloadstartupmap", "-NoSplash", "NOSPLASH", "NoSplash", "nosplash",
    "-language", "-culture", "-ExecCmds", "-log", "-nullrhi", "-fullscreen", "-d3d11", "-d3d12",
    "-dx12", "-vulkan", "--", "BootstrapPackagedGame",
    # maps / entry
    "/Game/Bacchus/Maps/Boot", "Bacchus/Maps/Boot.Boot", "Boot.Boot", "Boot.umap",
    "/Engine/Maps/Entry", "Entry.umap", "GameDefaultMap", "EditorStartupMap", "TitleMap",
    "ServerDefaultMap", "GameInstanceClass", "GlobalDefaultGameMode",
    # boot classes / assets
    "BP_GameMode_Boot", "BP_PlayerController_Boot", "WB_Boot", "WB_LanguageSelect",
    "WB_Title_Logo", "WB_Title", "WB_Setting",
    "CS_Title_NewGame", "CS_Title_Continue", "CS_Title_Settings", "CS_Title_Exit",
    "BP_TitleMediaSound", "MP_Logo", "T_PRERENDER_OP_EN", "T_PRERENDER_OP_JP",
    "T_PRERENDER_OP_SC", "T_FAM_STANDBY_A_TYPEC_07",
    # save persistence
    "SaveGames", "%s.sav", ".sav", "MySaveModule", "BCS_GameUserSettings",
    "BCS_UserSettingsSubsystem", "BCS_BootNoticeWidget", "BCS_AsyncAction_FirstLanguageSelect",
    # engine preinit labels
    "FEngineLoop::PreInitPreStartupScreen", "FEngineLoop::PreInit", "FEngineLoop::Init",
    "FPlatformSplash::Show", "ProcessCommandLineOptions", "LaunchSetGameName",
    "LoadProjectFile", "InitializeNewAsyncIO", "IFileManager",
    # audio / movie / config
    "MoviePlayer", "MoviePlayerProxy", "BinkMedia", "ElectraPlayer",
    "DefaultEngine.ini", "DefaultGame.ini", "DefaultInput.ini",
    "GameUserSettings.ini", "Engine.ini",
]

# Strings that must NOT be read as directives: we only count raw bytes.


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def pe_info(path, data):
    info = {"path": path, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if data[:2] != b"MZ":
        info["error"] = "not MZ"
        return info
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        info["error"] = "no PE signature"
        return info
    machine, nsec, ts, _, _, optsize, chars = struct.unpack_from("<HHIIIHH", data, pe + 4)
    magic = struct.unpack_from("<H", data, pe + 24)[0]
    info.update({
        "pe_offset": pe,
        "machine": hex(machine),
        "sections": nsec,
        "timestamp": ts,
        "opt_header_size": optsize,
        "characteristics": hex(chars),
        "optional_magic": hex(magic),
    })
    if magic == 0x20B:  # PE32+
        ep_rva = struct.unpack_from("<I", data, pe + 24 + 16)[0]
        image_base = struct.unpack_from("<Q", data, pe + 24 + 24)[0]
        info["entry_rva"] = hex(ep_rva)
        info["image_base"] = hex(image_base)
        sec_off = pe + 24 + optsize
        secs = []
        for i in range(nsec):
            o = sec_off + i * 40
            name = data[o:o + 8].rstrip(b"\0").decode("latin-1")
            vsize, vaddr, rsize, roff = struct.unpack_from("<IIII", data, o + 8)
            secs.append({"name": name, "vaddr": hex(vaddr), "vsize": hex(vsize),
                         "raw": hex(roff), "rsize": hex(rsize)})
            if vaddr <= ep_rva < vaddr + max(vsize, rsize):
                info["entry_file_offset"] = hex(roff + (ep_rva - vaddr))
        info["pe_sections"] = secs
    return info


def find_all(data, needle: bytes, limit=64):
    out = []
    start = 0
    n = len(needle)
    while True:
        i = data.find(needle, start)
        if i < 0:
            break
        out.append(i)
        if len(out) >= limit:
            break
        start = i + 1
    return out


def scan_file(path, data):
    res = {}
    for s in NEEDLES:
        a = find_all(data, s.encode("ascii"))
        u = find_all(data, s.encode("utf-16le"))
        if a or u:
            res[s] = {
                "ascii_count": len(a),
                "ascii_offsets": [hex(x) for x in a[:8]],
                "utf16le_count": len(u),
                "utf16le_offsets": [hex(x) for x in u[:8]],
            }
    return res


def main():
    out = {}
    for label, path in (("shipping_exe", SHIPPING), ("launcher_exe", LAUNCHER)):
        with open(path, "rb") as f:
            data = f.read()
        out[label] = {
            "pe": pe_info(path, data),
            "strings": scan_file(path, data),
        }
    # launcher: UTF-16LE command line / exe name hints
    with open(LAUNCHER, "rb") as f:
        ldata = f.read()
    extra = {}
    for s in ["PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe", "Binaries\\Win64", "Binaries/Win64",
              "-NoEOS", "-NoSplash", "-language", "CreateProcessW", "GetModuleFileNameW",
              "CommandLine", "cmdline", "argv", "-dx12", "-vulkan", "steam", "Steam"]:
        a = find_all(ldata, s.encode("ascii"))
        u = find_all(ldata, s.encode("utf-16le"))
        extra[s] = {"ascii_count": len(a), "ascii_offsets": [hex(x) for x in a[:6]],
                    "utf16le_count": len(u), "utf16le_offsets": [hex(x) for x in u[:6]]}
    out["launcher_extra"] = extra
    out["original_hashes"] = {}
    for rel in [
        "PUKEY_GODDESS_SHOT_TRICK.exe",
        r"PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
        r"PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\tbb12.dll",
        r"PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\tbbmalloc.dll",
        r"PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak",
        r"PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.ucas",
        r"PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.utoc",
        "global.ucas", "global.utoc",
    ]:
        p = os.path.join(ORIG, rel)
        if os.path.exists(p):
            out["original_hashes"][rel.replace("\\", "/")] = {
                "bytes": os.path.getsize(p), "sha256": sha256_file(p)}
    out_path = sys.argv[1] if len(sys.argv) > 1 else "scan_orig_exe.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    # concise stdout summary
    for label in ("shipping_exe", "launcher_exe"):
        pe = out[label]["pe"]
        print(f"== {label}: {pe.get('size')} B sha256={pe.get('sha256')}")
        print(f"   entry_rva={pe.get('entry_rva')} entry_file_offset={pe.get('entry_file_offset')} sections={pe.get('sections')}")
        for k, v in out[label]["strings"].items():
            print(f"   {k!r}: ascii={v['ascii_count']} {v['ascii_offsets'][:3]} utf16={v['utf16le_count']} {v['utf16le_offsets'][:3]}")
    print("== launcher extra")
    for k, v in out["launcher_extra"].items():
        if v["ascii_count"] or v["utf16le_count"]:
            print(f"   {k!r}: ascii={v['ascii_count']} utf16={v['utf16le_count']} {v['utf16le_offsets'][:2]}")


if __name__ == "__main__":
    main()
