#!/usr/bin/env python3
"""Agent-10 par01 P01-A: compare canonical /app0 uroot inventory against the
pinned candidate source worktree (D:\\p01a_a10\\cand @ 2c594d42), and cross-check
original-derived boot facts against both."""
import hashlib
import json
import os
import re
import sys

UROOT = r"D:\p01a_a10\uroot"
CAND = r"D:\p01a_a10\cand"
ORIG_LOOSE = r"D:\p01a_a10\work\orig_loose"
OUT = sys.argv[1] if len(sys.argv) > 1 else r"D:\p01a_a10\work\uroot_vs_repo.json"


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def walk(base):
    out = []
    for r, _, fs in os.walk(base):
        for f in fs:
            out.append(os.path.relpath(os.path.join(r, f), base).replace("\\", "/"))
    return sorted(out)


def main():
    ev = {}
    ufiles = walk(UROOT)
    groups = {}
    for rel in ufiles:
        if rel == "eboot.bin" or rel.startswith("sce_module/") or rel.startswith("sce_sys/"):
            groups.setdefault("platform", []).append(rel)
            continue
        # candidate analog paths
        analogs = []
        if rel == "movies/prepared_movies_manifest.json":
            analogs += ["analysis/video/prepared_movies_manifest.json", "movies/prepared_movies_manifest.json"]
        elif rel == "assets/prepared_movies_manifest.json":
            analogs += ["analysis/video/prepared_movies_manifest.json"]
        elif rel.startswith("assets/video/"):
            analogs += ["movies/" + os.path.basename(rel)]
        elif rel.startswith("movies/movie_"):
            analogs += [rel]
        else:
            analogs += [rel]
        up = os.path.join(UROOT, rel)
        uh = sha256(up)
        us = os.path.getsize(up)
        found = None
        for a in analogs:
            cp = os.path.join(CAND, a.replace("/", os.sep))
            if os.path.exists(cp):
                ch = sha256(cp)
                found = {"repo_path": a, "match": ch == uh, "repo_sha256": ch,
                         "repo_bytes": os.path.getsize(cp)}
                if ch == uh:
                    break
        if found is None:
            status = "missing_in_repo"
        elif found["match"]:
            status = "identical"
        else:
            status = "differs"
        groups.setdefault(status, []).append({"uroot": rel, "uroot_bytes": us, "uroot_sha256": uh, **(found or {})})
    ev["summary"] = {k: len(v) for k, v in groups.items()}
    ev["details"] = {k: v for k, v in groups.items() if k != "identical"}
    # runtime-relevant differing/missing only (exclude movies payload + huge textures)
    ev["differs_runtime_relevant"] = [
        x for x in groups.get("differs", [])
        if not x["uroot"].startswith(("movies/movie_", "assets/video/"))
        and not x["uroot"].startswith(("data/localization/", "data/text/"))
    ]
    ev["missing_in_repo_sample"] = [x["uroot"] for x in groups.get("missing_in_repo", [])][:60]

    # original pak mp4 names vs prepared manifest filenames
    pak_list = open(r"D:\p01a_a10\work\pak_list.txt", encoding="utf-8", errors="replace").read().splitlines()
    orig_mp4 = sorted(os.path.basename(l.strip()) for l in pak_list if l.strip().lower().endswith(".mp4"))
    mm = json.load(open(os.path.join(UROOT, "movies", "prepared_movies_manifest.json"), encoding="utf-8"))
    prep_names = sorted(v.get("filename", "") for v in mm.get("videos", []))
    ev["movie_name_sets"] = {
        "original_pak_mp4_count": len(orig_mp4),
        "prepared_count": len(prep_names),
        "equal": orig_mp4 == prep_names,
        "only_original": sorted(set(orig_mp4) - set(prep_names)),
        "only_prepared": sorted(set(prep_names) - set(orig_mp4)),
    }
    # canonical logo entries input sha vs original extracted sha
    orig_hashes = {}
    for f in os.listdir(ORIG_LOOSE):
        if f.endswith(".mp4"):
            orig_hashes[f] = {"bytes": os.path.getsize(os.path.join(ORIG_LOOSE, f)),
                              "sha256": sha256(os.path.join(ORIG_LOOSE, f))}
    ev["original_loose_mp4"] = orig_hashes
    logos = {}
    for v in mm.get("videos", []):
        if any(k in v.get("filename", "") for k in ("T_PRERENDER_OP", "T_FAM_STANDBY_A_TYPEC_07")):
            inp = v.get("input", {})
            out = v.get("output", {})
            logos[v["filename"]] = {
                "index": v.get("index"),
                "action": v.get("action"),
                "original_extracted_bytes": orig_hashes.get(v["filename"], {}).get("bytes"),
                "original_extracted_sha256": orig_hashes.get(v["filename"], {}).get("sha256"),
                "manifest_input_bytes": inp.get("bytes"),
                "manifest_input_sha256": inp.get("sha256"),
                "input_hash_matches_original": inp.get("sha256") == orig_hashes.get(v["filename"], {}).get("sha256"),
                "input_res": [inp.get("width"), inp.get("height")],
                "output_res": [out.get("width"), out.get("height")],
                "output_bytes": out.get("bytes"),
                "output_sha256": out.get("sha256"),
                "output_duration": out.get("duration"),
                "input_duration": inp.get("duration"),
                "output_has_audio": out.get("has_audio"),
            }
    ev["logo_movies"] = logos

    # boot required asset names in original utoc package list with sizes
    utoc_lines = open(r"D:\p01a_a10\work\utoc_list.txt", encoding="utf-8", errors="replace").read().splitlines()
    want = ["Boot.umap", "BP_GameMode_Boot", "BP_PlayerController_Boot", "WB_Boot",
            "WB_LanguageSelect", "WB_Title", "WB_Title_Logo", "WB_Setting",
            "CS_Title_NewGame", "CS_Title_Continue", "CS_Title_Settings", "CS_Title_Exit",
            "MP_Logo", "BP_TitleMediaSound", "T_PRERENDER_OP_EN", "T_PRERENDER_OP_JP",
            "T_PRERENDER_OP_SC", "T_FAM_STANDBY_A_TYPEC_07", "Entry.umap"]
    found = {}
    for w in want:
        hits = []
        for l in utoc_lines:
            if re.search(r"/" + re.escape(w) + r"\.(uasset|umap)\s*$", l):
                parts = l.split()
                # format: <container> <id> <type> <size> <path>
                size = None
                for i, p in enumerate(parts):
                    if p in ("ExportBundleData", "ContainerHeader") and i + 1 < len(parts):
                        try:
                            size = int(parts[i + 1])
                        except ValueError:
                            pass
                path = parts[-1] if parts else l
                hits.append({"size": size, "utoc_chunk_id": parts[1] if len(parts) > 1 else None,
                             "path": path})
        found[w] = hits
    ev["original_utoc_boot_assets"] = found

    # original config lines
    def config_lines(fn, pattern):
        p = os.path.join(ORIG_LOOSE, fn)
        out = []
        for i, line in enumerate(open(p, encoding="utf-8-sig", errors="replace").read().splitlines(), 1):
            if re.search(pattern, line, re.I):
                out.append({"line": i, "text": line.strip()[:220]})
        return out
    ev["original_config"] = {
        "DefaultEngine.ini_sha256": sha256(os.path.join(ORIG_LOOSE, "DefaultEngine.ini")),
        "DefaultEngine.ini_bytes": os.path.getsize(os.path.join(ORIG_LOOSE, "DefaultEngine.ini")),
        "map_settings": config_lines("DefaultEngine.ini", r"GameDefaultMap|EditorStartupMap|ServerDefaultMap|GameInstanceClass|GlobalDefaultGameMode|GameUserSettingsClassName|SaveGameSystemModule"),
        "DefaultGame.ini_sha256": sha256(os.path.join(ORIG_LOOSE, "DefaultGame.ini")),
        "DefaultGame.ini_bytes": os.path.getsize(os.path.join(ORIG_LOOSE, "DefaultGame.ini")),
        "title_map": config_lines("DefaultGame.ini", r"^\s*TitleMap=|MainGameMap=|MapsToCook|SupportedLanguages"),
        "resolution": config_lines("DefaultEngine.ini", r"Resolution|Fullscreen|Windowed|bUseBorderless|GameUserSettings|PreferredGraphicsAdapter"),
    }
    # compare original supported language codes to port boot_config languages
    dg = open(os.path.join(ORIG_LOOSE, "DefaultGame.ini"), encoding="utf-8-sig", errors="replace").read()
    orig_codes = re.findall(r'CultureName="([^"]+)"', dg)
    port_bc = json.load(open(os.path.join(UROOT, "data/config/boot_config.json"), encoding="utf-8"))
    port_codes = [l["code"] for l in port_bc.get("languages", [])]
    ev["languages"] = {"original": orig_codes, "port_boot_config": port_codes,
                       "set_equal": sorted(orig_codes) == sorted(port_codes)}

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(ev, f, indent=1)
    print("summary:", ev["summary"])
    print("runtime-relevant differs:", [x["uroot"] for x in ev["differs_runtime_relevant"]])
    print("missing_in_repo sample:", ev["missing_in_repo_sample"][:25])
    print("movies name sets:", ev["movie_name_sets"])
    print("logo movies:")
    for k, v in ev["logo_movies"].items():
        print(" ", k, v["index"], v["action"], "orig_sha_match=", v["input_hash_matches_original"], v["input_res"], "->", v["output_res"], v["output_bytes"])
    print("utoc assets:")
    for k, v in ev["original_utoc_boot_assets"].items():
        print(" ", k, [(x["size"], x["utoc_chunk_id"]) for x in v])
    print("config map settings:", ev["original_config"]["map_settings"])
    print("title map lines:", [x for x in ev["original_config"]["title_map"] if "SupportedLanguages" not in x["text"]][:8])
    print("resolution lines:", ev["original_config"]["resolution"][:12])
    print("languages equal:", ev["languages"]["set_equal"], len(ev["languages"]["original"]), len(ev["languages"]["port_boot_config"]))


if __name__ == "__main__":
    main()
