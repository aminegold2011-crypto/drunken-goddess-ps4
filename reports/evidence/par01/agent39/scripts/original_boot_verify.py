#!/usr/bin/env python3
"""agent-39 par01 P01-B: verify original boot prerequisites directly from the
original shipping artifacts (exe, pak, utoc, ucas, config) in C:\dgps4-cache\original
and compare them with the evidence recorded in analysis/gameplay/boot_sequence.json,
boot_b18_evidence.json and analysis/video/video_inventory.json."""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", default=r"C:\dgps4-cache\original")
    ap.add_argument("--src", default=r"C:\dgps4-a39\work\src_5ad3c14a")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    orig = Path(a.original)
    src = Path(a.src)
    base = orig / "PUKEY_GODDESS_SHOT_TRICK"
    seq = json.loads((src / "analysis/gameplay/boot_sequence.json").read_text(encoding="utf-8"))
    b18 = json.loads((src / "analysis/gameplay/boot_b18_evidence.json").read_text(encoding="utf-8"))
    inv = json.loads((src / "analysis/video/video_inventory.json").read_text(encoding="utf-8"))
    cfg = json.loads((src / "data/config/boot_config.json").read_text(encoding="utf-8"))
    loc = json.loads((src / "analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json").read_text(encoding="utf-8"))

    out = {"schema": "dgps4.par01.agent39.original_boot_needs/1"}

    # 1. Original artifact hashes
    arts = {}
    sa = seq["source_artifacts"]
    for key in ("executable", "main_pak", "main_utoc", "main_ucas", "global_utoc", "global_ucas"):
        rec = sa[key]
        p = orig / rec["relative_path"]
        h = sha256_file(p)
        arts[key] = {"relative_path": rec["relative_path"], "bytes": p.stat().st_size,
                     "expected_bytes": rec["bytes"], "sha256": h,
                     "expected_sha256": rec["sha256"],
                     "match": h == rec["sha256"] and p.stat().st_size == rec["bytes"]}
    out["original_artifacts"] = arts

    # 2. Original exe string offsets (185 entries)
    exe = (base / "Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe").read_bytes()
    mism = []
    encs = {}
    for i, e in enumerate(seq["exe_string_evidence"]):
        off = int(e["file_offset"], 16)
        enc = e.get("encoding", "ascii")
        encs[enc] = encs.get(enc, 0) + 1
        text = e.get("text", "")
        pat = text.encode("utf-16-le" if "utf-16" in enc.lower() else "latin1", errors="replace")
        ok = bool(pat) and exe[off:off + len(pat)] == pat
        if not ok:
            mism.append({"index": i, "offset": e["file_offset"], "encoding": enc, "text": text[:120],
                         "actual": exe[off:off + min(len(pat), 80)].decode("latin1", errors="replace")})
    out["exe_string_offsets"] = {"checked": len(seq["exe_string_evidence"]), "matched": len(seq["exe_string_evidence"]) - len(mism),
                                 "encodings": encs, "mismatched": mism[:20]}
    boot_groups = {"engine_loop_preinit", "boot_flow_classes", "boot_notice_widget", "first_language_select",
                   "boot_notice_text", "boot_logo", "save_paths", "window_and_project", "splash_movies"}
    chain = []
    for e in seq["exe_string_evidence"]:
        t = e.get("text", "")
        if e.get("group") in boot_groups or any(k in t for k in (
                "FEngineLoop::PreInitPreStartupScreen", "RHIInit", "CompileGlobalShaderMap",
                "UBCS_BootFlowSubsystem", "BCS_BootFlowSubsystem", "GetLocalizedLogoMovie",
                "OnLogoMovieFinished", "LogoMovieEN", "LogoMovieJP", "LogoMovieSC",
                "LogoMediaPlayer", "ShowFirstLanguageSelectIfNeeded", "HasPlayedBootFlow",
                "ShouldPlayBootFlow", "SYS_ATTENTION_010", "SYS_ATTENTION_020")):
            chain.append({"group": e.get("group"), "file_offset": e["file_offset"], "text": t,
                          "verified": exe[int(e["file_offset"], 16):int(e["file_offset"], 16) + len(t.encode("utf-16-le" if "utf-16" in e.get("encoding", "ascii").lower() else "latin1"))] == t.encode("utf-16-le" if "utf-16" in e.get("encoding", "ascii").lower() else "latin1")})
    out["exe_boot_chain_evidence"] = chain

    # 3. Original utoc name-table offsets (25 entries)
    utoc = (base / "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc").read_bytes()
    um = []
    for i, e in enumerate(seq["utoc_evidence"]):
        off = int(e["file_offset"], 16)
        pat = e["text"].encode("latin1")
        ok = utoc[off:off + len(pat)] == pat
        if not ok:
            um.append({"index": i, "offset": e["file_offset"], "text": e["text"], "actual": utoc[off:off + len(pat)].decode("latin1", errors="replace")})
    out["utoc_string_offsets"] = {"checked": len(seq["utoc_evidence"]), "matched": len(seq["utoc_evidence"]) - len(um),
                                  "mismatched": um[:20], "entries": seq["utoc_evidence"]}

    # 4. Required boot asset names vs utoc evidence
    required = cfg["required_assets"]
    names_in_utoc_evidence = [r for r in required if any(r in e["text"] or (r == "WB_Title" and e["text"] == "WB_Title.uasset") or
                                                          (r == "WB_Title_Logo" and e["text"] == "WB_Title_Logo.uasset") or
                                                          (r == "WB_Setting" and e["text"] == "WB_Setting.uasset") or
                                                          (r == "Boot.umap" and e["text"] == "Boot.umap")
                                                          for e in seq["utoc_evidence"])]
    out["required_assets"] = {"count": len(required), "required": required,
                              "in_utoc_name_table_evidence": names_in_utoc_evidence,
                              "missing_from_utoc_evidence": [r for r in required if r not in names_in_utoc_evidence]}

    # 5. Original logo MP4 payloads from the pak (verified bytes vs inventory + b18)
    pak = (base / "Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak").read_bytes()
    logo = []
    for m in inv["movies"]:
        if m["category"] != "Logo":
            continue
        data = pak[m["data_offset"]:m["data_offset"] + m["data_size"]]
        h = hashlib.sha256(data).hexdigest()
        b18m = b18["confirmed"]["logo_media"]["movies"].get(m["name"].split("_")[-1])
        logo.append({
            "name": m["name"], "pak_relative_path": m["pak_path_relative_to_mount"],
            "data_offset": m["data_offset"], "data_offset_hex": hex(m["data_offset"]),
            "data_size": m["data_size"], "sha256": h,
            "matches_video_inventory": h == m["sha256"] and len(data) == m["data_size"],
            "matches_boot_b18_evidence": bool(b18m) and b18m.get("sha256") == h and b18m.get("bytes") == m["data_size"],
            "video": {k: m["video"][k] for k in ("codec_name", "profile", "level_name", "width", "height", "r_frame_rate", "nb_frames", "duration_seconds")},
            "audio": {k: m["audio"][k] for k in ("codec_name", "profile", "sample_rate_hz", "channels")},
            "referenced_by": m.get("referenced_by"),
            "companion_asset": m["companion_asset"]["file"],
            "electra_player_strings": "ElectraPlayer" in json.dumps(m),
        })
    out["original_logo_movies"] = logo
    # All 85 movie payload hashes directly from original pak
    all_ok = 0
    all_bad = []
    for m in inv["movies"]:
        h = hashlib.sha256(pak[m["data_offset"]:m["data_offset"] + m["data_size"]]).hexdigest()
        if h == m["sha256"]:
            all_ok += 1
        else:
            all_bad.append(m["name"])
    out["video_inventory_vs_original_pak"] = {"checked": len(inv["movies"]), "matched": all_ok, "mismatched": all_bad,
                                              "total_bytes": inv["summary"]["total_bytes"]}

    # 6. Notice text keys from original localization extraction
    by_key = {e["key"]: e for e in loc["entries"]}
    nt = b18["confirmed"]["notice_text"]
    loc_h = by_key.get(nt["heading_key"], {}).get("texts", {})
    loc_b = by_key.get(nt["body_key"], {}).get("texts", {})
    out["notice_text"] = {
        "heading_key": nt["heading_key"], "body_key": nt["body_key"], "table": nt["table"],
        "heading_en": loc_h.get("en"), "body_en": loc_b.get("en"),
        "heading_matches_b18": loc_h.get("en") == nt["heading_en"],
        "body_matches_b18": loc_b.get("en") == nt["body_en"],
        "heading_matches_boot_config": loc_h.get("en") == cfg.get("notice_text", {}).get("heading_en"),
        "body_matches_boot_config": loc_b.get("en") == cfg.get("notice_text", {}).get("body_en"),
        "heading_language_count": len(loc_h), "body_language_count": len(loc_b),
        "boot_config_languages": len(cfg.get("notice_text", {}).get("languages", [])),
    }

    # 7. Boot flow summary from original evidence
    out["original_boot_sequence_summary"] = {
        "maps": {"game_default_map": "/Game/Bacchus/Maps/Boot.Boot", "title_map": "/Game/Bacchus/Maps/Boot.Boot"},
        "engine_chain_offsets": [
            {"label": "FEngineLoop::PreInitPreStartupScreen", "file_offset": "0x7552b00"},
            {"label": "RHIInit", "file_offset": "0x7553608"},
            {"label": "CompileGlobalShaderMap", "file_offset": "0x75537c8"},
        ],
        "boot_flow_methods": [e["text"] for e in seq["exe_string_evidence"] if e.get("group") == "boot_flow_classes"],
        "boot_notice_fields": [e["text"] for e in seq["exe_string_evidence"] if e.get("group") == "boot_notice_widget"],
        "logo_media": b18["confirmed"]["logo_media"],
        "engine_media_notes": b18["confirmed"]["engine_media_notes"],
    }
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("exe strings matched:", out["exe_string_offsets"]["matched"], "/", out["exe_string_offsets"]["checked"], "encs:", encs, "mism:", len(mism))
    print("utoc strings matched:", out["utoc_string_offsets"]["matched"], "/", out["utoc_string_offsets"]["checked"], "mism:", len(um))
    print("required assets in utoc evidence:", len(names_in_utoc_evidence), "/", len(required), "missing:", out["required_assets"]["missing_from_utoc_evidence"])
    print("artifacts match:", {k: v["match"] for k, v in arts.items()})
    print("movies verified from pak:", all_ok, "/", len(inv["movies"]))
    print("logo:", [(x["name"], x["data_size"], x["sha256"][:12], x["matches_video_inventory"], x["matches_boot_b18_evidence"], x["video"]["width"], x["video"]["height"], x["video"]["profile"], x["video"]["level_name"]) for x in logo])
    print("notice:", {k: out["notice_text"][k] for k in ("heading_key", "body_key", "heading_matches_b18", "body_matches_b18", "heading_matches_boot_config", "body_matches_boot_config", "heading_language_count", "body_language_count")})
    print("boot_flow_methods:", out["original_boot_sequence_summary"]["boot_flow_methods"])
    print("boot_notice_fields:", out["original_boot_sequence_summary"]["boot_notice_fields"])

if __name__ == "__main__":
    main()
