#!/usr/bin/env python3
"""par01 / agent-5: independent original-side boot/entry input contract scan.

Reads the extracted original Windows UE5.8 shipping build cache (read-only):
  - hashes/sizes of every loose original file (counts only; no game bytes emitted)
  - PE header + import/export directory parse for launcher stub and Shipping exe
  - ASCII / UTF-16LE marker scans in the Shipping exe
  - main pak v12 full directory index parse (project Config + Movie entries)
  - IoStore utoc/ucas marker scans for Boot map / blueprints / widgets / scripts

Output is a derived JSON evidence file (hashes, offsets, counts, names).
Usage: python scan_original_contract.py --original-root C:/dgps4-cache/original --out <json>
"""
import argparse
import hashlib
import json
import os
import struct
import sys

GAME = "PUKEY_GODDESS_SHOT_TRICK"


def sha256_file(path):
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
            n += len(b)
    return h.hexdigest(), n


def read_u16(buf, off):
    return struct.unpack_from("<H", buf, off)[0]


def read_u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def read_u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


def parse_pe(path):
    with open(path, "rb") as f:
        head = f.read(0x1000)
        f.seek(0, os.SEEK_END)
        size = f.tell()
        # header portion enough for sections + data dirs
        f.seek(0)
        hdr = f.read(0x2000)
    pe_off = read_u32(hdr, 0x3C)
    sig = hdr[pe_off:pe_off + 4]
    machine = read_u16(hdr, pe_off + 4)
    nsec = read_u16(hdr, pe_off + 6)
    ts = read_u32(hdr, pe_off + 8)
    opt_size = read_u16(hdr, pe_off + 20)
    opt_off = pe_off + 24
    magic = read_u16(hdr, opt_off)
    entry_rva = read_u32(hdr, opt_off + 16)
    image_base = read_u64(hdr, opt_off + 24) if magic == 0x20B else read_u32(hdr, opt_off + 28)
    subsystem = read_u16(hdr, opt_off + 68)
    size_image = read_u32(hdr, opt_off + 56)
    num_dirs = read_u32(hdr, opt_off + (108 if magic == 0x20B else 92))
    dirs_off = opt_off + (112 if magic == 0x20B else 96)
    dirs = []
    for i in range(min(num_dirs, 16)):
        rva, sz = struct.unpack_from("<II", hdr, dirs_off + 8 * i)
        dirs.append((rva, sz))
    sec_off = opt_off + opt_size
    sections = []
    for i in range(nsec):
        o = sec_off + 40 * i
        name = hdr[o:o + 8].rstrip(b"\0").decode("latin1")
        vsize, vrva, rsize, rptr = struct.unpack_from("<IIII", hdr, o + 8)
        sections.append({"name": name, "vsize": vsize, "vaddr": vrva,
                         "raw_size": rsize, "raw_ptr": rptr})

    def rva2off(rva):
        for s in sections:
            if s["vaddr"] <= rva < s["vaddr"] + max(s["vsize"], s["raw_size"]):
                return rva - s["vaddr"] + s["raw_ptr"]
        return None

    out = {"file_size": size, "pe_offset": hex(pe_off), "signature": sig.decode("latin1"),
           "machine": hex(machine), "sections_count": nsec, "timestamp": hex(ts),
           "optional_magic": hex(magic), "entry_rva": hex(entry_rva),
           "image_base": hex(image_base), "subsystem": subsystem,
           "size_of_image": size_image, "sections": sections}
    with open(path, "rb") as f:
        raw = f.read()
    # import directory (index 1)
    imp = {"dlls": [], "descriptor_count": 0, "function_count": 0}
    if len(dirs) > 1 and dirs[1][0]:
        io = rva2off(dirs[1][0])
        if io is not None:
            p = io
            while p + 20 <= len(raw):
                ilt, ts2, fwd, name_rva, iat = struct.unpack_from("<IIIII", raw, p)
                if not (ilt or ts2 or fwd or name_rva or iat):
                    break
                no = rva2off(name_rva)
                dll = ""
                if no is not None:
                    end = raw.index(b"\0", no)
                    dll = raw[no:end].decode("latin1", "replace")
                # count thunks
                thunk_rva = ilt or iat
                funcs = 0
                to = rva2off(thunk_rva) if thunk_rva else None
                if to is not None:
                    q = to
                    while q + 8 <= len(raw):
                        v = struct.unpack_from("<Q", raw, q)[0] if magic == 0x20B else read_u32(raw, q)
                        if v == 0:
                            break
                        funcs += 1
                        q += 8 if magic == 0x20B else 4
                        if funcs > 10000:
                            break
                imp["dlls"].append({"dll": dll, "functions": funcs})
                imp["descriptor_count"] += 1
                imp["function_count"] += funcs
                p += 20
    out["imports"] = imp
    if len(dirs) > 0 and dirs[0][0]:
        eo = rva2off(dirs[0][0])
        if eo is not None:
            out["export_directory"] = {
                "rva": hex(dirs[0][0]), "size": dirs[0][1],
                "name_count": read_u32(raw, eo + 24),
                "function_count": read_u32(raw, eo + 20),
            }
    if len(dirs) > 13:
        out["delay_import_rva"] = hex(dirs[13][0])
        out["delay_import_size"] = dirs[13][1]
    return out


def scan_markers(raw, markers):
    res = {}
    for m in markers:
        a = m.encode("ascii")
        u = m.encode("utf-16-le")
        aoff = raw.find(a)
        uoff = raw.find(u)
        ac = raw.count(a)
        uc = raw.count(u)
        res[m] = {"ascii": ac, "ascii_first_file_offset": hex(aoff) if aoff >= 0 else None,
                  "utf16le": uc, "utf16le_first_file_offset": hex(uoff) if uoff >= 0 else None}
    return res


def parse_pak_directory_index(pak_path):
    with open(pak_path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        footer_len = 204 if size > 204 else size
        f.seek(size - footer_len)
        footer = f.read(footer_len)
        magic = struct.unpack_from("<I", footer, 0)[0]
        version = struct.unpack_from("<I", footer, 4)[0]
        index_offset, index_size = struct.unpack_from("<QQ", footer, 8)
        f.seek(index_offset)
        primary = f.read(index_size)
    # Primary index (pak v12 / UE5 FPakFile::BuildIndex layout):
    #   FString mount point; i32 numEntries; u64 PathHashSeed;
    #   i32 bReaderHasPathHashIndex; i64 offset; i64 size; 20-byte hash;
    #   i32 bReaderHasFullDirectoryIndex; i64 offset; i64 size; 20-byte hash;
    #   i32 encoded_pak_entries_size; ... encoded entries ...
    # Path-hash and full-directory indexes follow the primary index region.
    info = {"file_size": size, "footer_magic": hex(magic), "footer_version": version,
            "index_offset": index_offset, "index_size": index_size}
    pos = 0
    mlen = read_u32(primary, pos)
    pos += 4
    mount = primary[pos:pos + mlen].rstrip(b"\0").decode("utf-8", "replace")
    pos += mlen
    num_entries = read_u32(primary, pos)
    pos += 4
    seed = read_u64(primary, pos)
    pos += 8
    has_ph = read_u32(primary, pos)
    pos += 4
    ph_off, ph_sz = struct.unpack_from("<qq", primary, pos)
    pos += 16
    ph_hash = primary[pos:pos + 20].hex()
    pos += 20
    has_dir = read_u32(primary, pos)
    pos += 4
    dir_off, dir_sz = struct.unpack_from("<qq", primary, pos)
    pos += 16
    dir_hash = primary[pos:pos + 20].hex()
    pos += 20
    enc_entries_size = read_u32(primary, pos)
    info.update({"mount_point": mount, "primary_num_entries": num_entries,
                 "path_hash_seed": hex(seed), "has_path_hash_index": has_ph,
                 "path_hash_index_offset": ph_off, "path_hash_index_size": ph_sz,
                 "path_hash_index_hash": ph_hash,
                 "has_full_directory_index": has_dir,
                 "directory_index_offset": dir_off,
                 "directory_index_size": dir_sz,
                 "directory_index_hash": dir_hash,
                 "encoded_pak_entries_size": enc_entries_size,
                 "primary_index_end": index_offset + index_size,
                 "index_regions_contiguous": (index_offset + index_size == ph_off and
                                              ph_off + ph_sz == dir_off)})
    # Parse the full directory index at its absolute offset.
    with open(pak_path, "rb") as f:
        f.seek(dir_off)
        data = f.read(dir_sz)
    pos = 0
    dir_count = read_u32(data, pos)
    pos += 4
    dirs = []
    file_count = 0
    total_encoded = 0
    parse_ok = True
    try:
        for _ in range(dir_count):
            dlen = read_u32(data, pos)
            pos += 4
            dname = data[pos:pos + dlen].rstrip(b"\0").decode("utf-8", "replace")
            pos += dlen
            fcount = read_u32(data, pos)
            pos += 4
            files = []
            for _ in range(fcount):
                nlen = read_u32(data, pos)
                pos += 4
                fname = data[pos:pos + nlen].rstrip(b"\0").decode("utf-8", "replace")
                pos += nlen
                enc = read_u32(data, pos)
                pos += 4
                files.append((fname, enc))
                total_encoded += 1
            dirs.append((dname, files))
            file_count += fcount
    except Exception as exc:  # malformed guess
        parse_ok = False
        info["parse_error"] = str(exc)
    info["directory_count"] = dir_count
    info["parsed_file_count"] = file_count
    info["directory_index_bytes_consumed"] = pos
    info["directory_index_bytes_declared"] = dir_sz
    info["directory_index_parse_ok"] = parse_ok and pos == dir_sz
    interesting = {}
    all_names = []
    for dname, files in dirs:
        for fname, enc in files:
            full = dname.rstrip("/") + "/" + fname
            all_names.append(full)
            if any(tok in full for tok in (
                    "T_PRERENDER_OP_EN", "T_PRERENDER_OP_JP", "T_PRERENDER_OP_SC",
                    "T_PRERENDER_TITLE", "Movie/Logo/", "Movie/Event/",
                    "Config/DefaultEngine.ini", "Config/DefaultGame.ini",
                    "Config/DefaultInput.ini", "Config/DefaultScalability.ini",
                    "Config/DefaultGameplayTags.ini", "Config/DefaultUINavSettings.ini",
                    "Splash", "StartupMovies")):
                interesting[full] = enc
    info["interesting_entries"] = interesting
    info["movie_entries"] = sorted(n for n in all_names if "/Movie/" in ("/" + n) or n.startswith("Movie/") or "/Movie/" in n)
    info["config_ini_names"] = sorted(n for n in all_names if n.endswith(".ini") and ("PUKEY_GODDESS_SHOT_TRICK/Config/" in n or n.startswith(GAME + "/Config/")))
    info["total_names"] = len(all_names)
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--original-root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    root = a.original_root
    out = {"schema": "dgps4.par01.agent5.original-input-contract/1",
           "source": "local original-ue5-core cache (not committed)",
           "original_root": root}
    # --- loose file inventory (relative path -> size, sha256 for key files) ---
    files = []
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, root).replace("\\", "/")
            files.append((rel, full, os.path.getsize(full)))
    files.sort()
    out["loose_inventory"] = {
        "file_count": len(files),
        "total_bytes": sum(s for _, _, s in files),
        "top_level_counts": {},
    }
    for rel, _, _ in files:
        top = rel.split("/")[0]
        out["loose_inventory"]["top_level_counts"][top] = out["loose_inventory"]["top_level_counts"].get(top, 0) + 1
    key_rel = [
        GAME + ".exe",
        GAME + "/Binaries/Win64/" + GAME + "-Win64-Shipping.exe",
        GAME + "/Content/Paks/" + GAME + "-Windows.pak",
        GAME + "/Content/Paks/" + GAME + "-Windows.ucas",
        GAME + "/Content/Paks/" + GAME + "-Windows.utoc",
        GAME + "/Content/Paks/global.ucas",
        GAME + "/Content/Paks/global.utoc",
        "Engine/Config/StagedBuild_" + GAME + ".ini",
        "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings/steam_appid.txt",
        "Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings/supported_languages.txt",
    ]
    key = {}
    for rel in key_rel:
        full = os.path.join(root, *rel.split("/"))
        if os.path.exists(full):
            sha, n = sha256_file(full)
            key[rel] = {"bytes": n, "sha256": sha}
            if rel.endswith("StagedBuild_" + GAME + ".ini") or rel.endswith("steam_appid.txt"):
                b = open(full, "rb").read()
                key[rel]["content_hex"] = b.hex()
                key[rel]["content_ascii"] = "".join(chr(c) if 32 <= c < 127 else "." for c in b)
        else:
            key[rel] = None
    out["key_files"] = key
    # SteamInput vdf inventory (hash + bytes)
    vdf_dir = os.path.join(root, GAME, "Config", "SteamInput")
    if os.path.isdir(vdf_dir):
        out["steam_input_vdfs"] = {f: {"bytes": os.path.getsize(os.path.join(vdf_dir, f)),
                                       "sha256": sha256_file(os.path.join(vdf_dir, f))[0]}
                                   for f in sorted(os.listdir(vdf_dir))}
    # --- PE headers ---
    out["pe"] = {
        "launcher": parse_pe(os.path.join(root, GAME + ".exe")),
        "shipping": parse_pe(os.path.join(root, GAME, "Binaries", "Win64", GAME + "-Win64-Shipping.exe")),
    }
    # --- marker scans on shipping exe + launcher ---
    ship_path = os.path.join(root, GAME, "Binaries", "Win64", GAME + "-Win64-Shipping.exe")
    raw = open(ship_path, "rb").read()
    ship_markers = [
        "GameDefaultMap", "EditorStartupMap", "/Game/Bacchus/Maps/Boot.Boot",
        "Boot.umap", "T_PRERENDER_OP_EN", "T_PRERENDER_OP_JP", "T_PRERENDER_OP_SC",
        "T_PRERENDER_TITLE", "Movie/Logo/", "SaveGames/", "MySaveModule",
        "BCS_BootFlowSubsystem", "BCS_BootNoticeWidget", "HasPlayedBootFlow",
        "ShouldPlayBootFlow", "SkipBootFlow", "NeedsFirstLanguageSelect",
        "UBCS_AsyncAction_FirstLanguageSelect", "BCS_LanguageSelectWidget",
        "BCS_UserSettingsSubsystem", "BCS_SystemSaveGame", "BCS_GameUserSettings",
        "LogoMovieEN", "LogoMovieJP", "LogoMovieSC", " -NoEOS", "-NOSPLASH",
        "-language", "T_PRERENDER_TITLE.mp4", "Movie/Event/T_PRERENDER_TITLE.mp4",
    ]
    out["shipping_marker_scan"] = scan_markers(raw, ship_markers)
    out["shipping_ascii_utf16_string_count_estimate"] = None
    launcher_raw = open(os.path.join(root, GAME + ".exe"), "rb").read()
    launcher_markers = [
        GAME + "\\Binaries\\Win64\\" + GAME + "-Win64-Shipping.exe",
        "GameInputRedist.msi", "vc_redist.x64.exe", "CreateProcessW",
    ]
    out["launcher_marker_scan"] = scan_markers(launcher_raw, launcher_markers)
    # --- pak directory index ---
    pak_path = os.path.join(root, GAME, "Content/Paks", GAME + "-Windows.pak")
    out["main_pak"] = parse_pak_directory_index(pak_path)
    # --- IoStore utoc/ucas marker scans ---
    def file_scan(rel, markers):
        p = os.path.join(root, *rel.split("/"))
        data = open(p, "rb").read()
        r = {}
        for m in markers:
            b = m.encode("ascii")
            c = data.count(b)
            o = data.find(b)
            r[m] = {"utf8_count": c, "first_offset": hex(o) if o >= 0 else None}
        return {"file": rel, "bytes": len(data), "markers": r}
    boot_markers = [
        "Boot.umap", "BP_GameMode_Boot", "BP_PlayerController_Boot", "WB_Boot",
        "WB_LanguageSelect", "WB_Title", "WB_Title_Logo", "WB_Setting",
        "CS_Title_NewGame", "CS_Title_Continue", "CS_Title_Settings", "CS_Title_Exit",
        "MP_Logo", "T_PRERENDER_OP_EN", "T_PRERENDER_TITLE", "DA_ComicMovie_Title",
        "window_title", "BacchusBoot", "LogoMovieEN", "FirstLanguageSelect",
    ]
    out["main_utoc_scan"] = file_scan(GAME + "/Content/Paks/" + GAME + "-Windows.utoc", boot_markers)
    out["main_ucas_scan"] = file_scan(GAME + "/Content/Paks/" + GAME + "-Windows.ucas", boot_markers)
    script_markers = [
        "BCS_BootFlowSubsystem", "BCS_BootNoticeWidget", "BCS_AsyncAction_FirstLanguageSelect",
        "BCS_LanguageSelectWidget", "BCS_UserSettingsSubsystem", "BCS_SystemSaveGame",
        "BCS_GameUserSettings", "HasPlayedBootFlow", "SkipBootFlow",
        "NeedsFirstLanguageSelect", "SaveCurrentLanguageIfNotSaved", "DeleteSavedLanguage",
        "ShouldPlayBootFlow", "SaveGames/",
    ]
    out["global_ucas_scan"] = file_scan(GAME + "/Content/Paks/global.ucas", script_markers)
    out["global_utoc_scan"] = file_scan(GAME + "/Content/Paks/global.utoc", script_markers)
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1)
    print("loose files:", out["loose_inventory"]["file_count"], "bytes:", out["loose_inventory"]["total_bytes"])
    print("launcher:", out["pe"]["launcher"]["machine"], "entry", out["pe"]["launcher"]["entry_rva"],
          "import dlls:", out["pe"]["launcher"]["imports"]["descriptor_count"])
    print("shipping:", out["pe"]["shipping"]["machine"], "entry", out["pe"]["shipping"]["entry_rva"],
          "import dlls:", out["pe"]["shipping"]["imports"]["descriptor_count"],
          "funcs:", out["pe"]["shipping"]["imports"]["function_count"])
    print("pak dir parse ok:", out["main_pak"]["directory_index_parse_ok"],
          "dirs:", out["main_pak"]["directory_count"], "files:", out["main_pak"]["parsed_file_count"],
          "interesting:", len(out["main_pak"]["interesting_entries"]),
          "movie entries:", len(out["main_pak"]["movie_entries"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
