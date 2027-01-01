#!/usr/bin/env python3
"""Build fresh, independent evidence JSON comparing the final package inputs
against the original Windows game cache (C:\\dgps4-cache\\original).

Outputs to work/p93/evidence_out/:
  original_comparison.json
  uniform720_verification.json
  elf_review.json
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(r"C:\dgps4-a14")
P93 = ROOT / "work" / "p93"
OUT = P93 / "evidence_out"
OUT.mkdir(parents=True, exist_ok=True)

ORIG = Path(r"C:\dgps4-cache\original")
EXE = ORIG / "PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
PAK = ORIG / "PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
VDF = ORIG / "PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput/ps4_controller.vdf"

SRC_FINAL = P93 / "src_final"
FINAL_TREE = P93 / "final_build3/package-work/extract/uroot"
if not FINAL_TREE.is_dir():
    FINAL_TREE = P93 / "final_build/package-work/extract/uroot"


def sha256_file(p, buf=1 << 20):
    h = hashlib.sha256()
    n = 0
    with open(p, "rb") as f:
        while True:
            b = f.read(buf)
            if not b:
                break
            h.update(b)
            n += len(b)
    return h.hexdigest(), n


def parse_vdf_action_sets(text):
    # PS4 controller mapping: "actions" { "<SetName>" { ... } ... }
    lines = text.splitlines()
    sets = []
    depth = 0
    actions_depth = None
    for ln in lines:
        s = ln.strip()
        if actions_depth is None:
            if re.match(r'^"actions"(\s*\{)?$', s):
                actions_depth = depth
                depth += s.count("{") - s.count("}")
                continue
            depth += s.count("{") - s.count("}")
            continue
        if depth == actions_depth + 1:
            m = re.match(r'^"([^"]+)"\s*(\{)?$', s)
            if m:
                sets.append(m.group(1))
        depth += s.count("{") - s.count("}")
        if depth <= actions_depth:
            break
    return sets


def original_comparison():
    res = {"original_root": str(ORIG)}
    exe_sha, exe_len = sha256_file(EXE)
    pak_sha, pak_len = sha256_file(PAK)
    res["original_exe"] = {"path": str(EXE), "bytes": exe_len, "sha256": exe_sha}
    res["original_pak"] = {"path": str(PAK), "bytes": pak_len, "sha256": pak_sha}

    # Pull the packaged analysis boot pins (from the extracted final tree when
    # available, else the repository sources) and compare to the original cache.
    tree = FINAL_TREE if FINAL_TREE.is_dir() else SRC_FINAL
    pins = {}
    for rel in [
        "analysis/gameplay/blueprint_probe.json",
        "analysis/gameplay/extracted/event_scripts/title.json",
        "analysis/video/video_inventory.json",
    ]:
        p = tree / rel
        if p.is_file():
            h, n = sha256_file(p)
            pins[rel] = {"bytes": n, "sha256": h}
    res["boot_pins_in_final_tree"] = pins

    # video_inventory is derived from the original pak: check the recorded pak
    # sha matches the freshly hashed original pak.
    vi_path = tree / "analysis/video/video_inventory.json"
    vi_ok = None
    if vi_path.is_file():
        vi = json.loads(vi_path.read_text(encoding="utf-8"))
        src_pak = vi.get("source", {}).get("pak", {})
        vi_ok = {
            "recorded_pak_sha256": src_pak.get("sha256"),
            "recorded_pak_size": src_pak.get("size_bytes"),
            "original_pak_sha256": pak_sha,
            "original_pak_size": pak_len,
            "match": (src_pak.get("sha256") == pak_sha and src_pak.get("size_bytes") == pak_len),
        }
    res["video_inventory_vs_original_pak"] = vi_ok

    # Requested controller config: original ps4_controller.vdf action sets vs
    # data/config/input_map.json action set names.
    vdf_text = VDF.read_text(encoding="utf-8", errors="replace")
    vdf_sets = parse_vdf_action_sets(vdf_text)
    im = json.loads((SRC_FINAL / "data/config/input_map.json").read_text(encoding="utf-8"))
    im_sets = [s.get("name") or s.get("id") for s in im.get("action_sets", [])]
    res["input_map_vs_original_ps4_vdf"] = {
        "original_vdf": str(VDF),
        "original_vdf_action_sets": vdf_sets,
        "data_input_map_action_sets": im_sets,
        "match": sorted(vdf_sets) == sorted([s for s in im_sets if s]),
    }

    # blueprint_probe.json schema + counters (original pak scan evidence).
    bp_path = tree / "analysis/gameplay/blueprint_probe.json"
    if bp_path.is_file():
        bp = json.loads(bp_path.read_text(encoding="utf-8"))
        res["blueprint_probe"] = {
            "schema": bp.get("schema"),
            "paks_dir": bp.get("paks_dir"),
            "packages_scanned": bp.get("packages_scanned"),
            "packages_ok": bp.get("packages_ok"),
            "packages_failed": bp.get("packages_failed"),
            "blueprint_classes": bp.get("blueprint_classes"),
            "widget_classes": bp.get("widget_classes"),
            "non_widget_classes": bp.get("non_widget_classes"),
            "entries": len(bp.get("entries", [])) if isinstance(bp.get("entries"), list) else bp.get("entry_count"),
        }
    tj_path = tree / "analysis/gameplay/extracted/event_scripts/title.json"
    if tj_path.is_file():
        tj = json.loads(tj_path.read_text(encoding="utf-8"))
        res["title_asset"] = {
            "keys": sorted(tj.keys())[:20],
            "category": tj.get("category"),
            "assetCount": tj.get("assetCount"),
            "asset_paths": [a.get("path") or a.get("package") or a.get("name") for a in tj.get("assets", [])][:6]
            if isinstance(tj.get("assets"), list)
            else None,
        }

    # font atlas manifest summary in final tree (if present)
    fa_path = tree / "analysis/fonts/font_atlas_manifest.json"
    if fa_path.is_file():
        fa = json.loads(fa_path.read_text(encoding="utf-8"))
        res["font_atlas_manifest"] = {
            "schema": fa.get("schema"),
            "sha256": sha256_file(fa_path)[0],
            "bytes": fa_path.stat().st_size,
            "pages": len(fa.get("pages", [])) if isinstance(fa.get("pages"), list) else fa.get("page_count"),
            "summary": fa.get("summary"),
        }
    return res


def uniform720_verification():
    man_path = P93 / "uniform720/prepared_movies_manifest.uniform720.json"
    man = json.loads(man_path.read_text(encoding="utf-8"))
    vids = man["videos"]
    em = json.loads((SRC_FINAL / "analysis/video/extracted_manifest.json").read_text(encoding="utf-8"))
    vi = json.loads((SRC_FINAL / "analysis/video/video_inventory.json").read_text(encoding="utf-8"))
    em_by_name = {v["filename"]: v for v in em["videos"]}
    vi_by_name = {m["name"] + ".mp4": m for m in vi["movies"]}

    bad_input = []
    out_match = []
    bundle_dir = P93 / "bundle_uniform720"
    bundle_ok = 0
    bundle_bad = []
    total_out_bytes = 0
    resolutions = {}
    profiles = {}
    for v in vids:
        fn = v["filename"]
        e = em_by_name.get(fn)
        if e is None or e.get("sha256") != v["input"]["sha256"] or e.get("bytes") != v["input"]["bytes"]:
            bad_input.append(fn)
        o = v["output"]
        total_out_bytes += o["bytes"]
        resolutions[f"{o['width']}x{o['height']}"] = resolutions.get(f"{o['width']}x{o['height']}", 0) + 1
        profiles[f"{o['profile']}@{o['level'] / 10:.1f}"] = profiles.get(f"{o['profile']}@{o['level'] / 10:.1f}", 0) + 1
        outp = bundle_dir / "video" / os.path.basename(v["output_relpath"])
        if outp.is_file():
            h, n = sha256_file(outp)
            if h == o["sha256"] and n == o["bytes"]:
                bundle_ok += 1
            else:
                bundle_bad.append({"file": outp.name, "sha": h, "bytes": n})
        else:
            bundle_bad.append({"file": outp.name, "missing": True})
    # video_inventory vs extracted_manifest
    inv_mismatch = []
    for fn, e in em_by_name.items():
        m = vi_by_name.get(fn)
        if m is None or m.get("sha256") != e.get("sha256") or m.get("data_size") != e.get("bytes"):
            inv_mismatch.append(fn)
    res = {
        "manifest_path": str(man_path),
        "manifest_sha256": sha256_file(man_path)[0],
        "manifest_bytes": man_path.stat().st_size,
        "schema": man.get("schema"),
        "policy": man.get("policy"),
        "videos": len(vids),
        "summary": man.get("summary"),
        "input_vs_extracted_manifest": {"checked": len(vids), "bad": bad_input, "ok": not bad_input},
        "video_inventory_vs_extracted_manifest": {
            "checked": len(em_by_name),
            "mismatches": inv_mismatch,
            "unique_sha_sets_equal": sorted(x["sha256"] for x in em["videos"]) == sorted(m["sha256"] for m in vi["movies"]),
        },
        "bundle_outputs_vs_manifest": {
            "checked": len(vids),
            "ok": bundle_ok,
            "bad": bundle_bad[:10],
            "total_output_bytes": total_out_bytes,
        },
        "resolutions": resolutions,
        "profiles": profiles,
    }
    # bundle manifest reference identity
    try:
        bm = json.loads((P93 / "ref_bundle_v2/analysis/bundle_v2/manifest.json").read_text(encoding="utf-8"))
        ref = json.loads((P93 / "ref_bundle_v2/analysis/bundle_v2/reference.json").read_text(encoding="utf-8"))
        res["bundle_v2"] = {
            "build_id": bm.get("build_id"),
            "packs": len(bm.get("packs", [])),
            "entries": len(bm.get("entries", [])),
            "label": ref.get("reference_label"),
            "manifest_sha256": sha256_file(P93 / "ref_bundle_v2/analysis/bundle_v2/manifest.json")[0],
        }
    except Exception as exc:  # noqa: BLE001
        res["bundle_v2_error"] = repr(exc)
    return res


def elf_review():
    cands = {
        "f5f288ed_ef7_p28fixed": P93 / "fixed_elf_input/f5f288ed.elf",
        "p95_a900566a_clean": P93 / "elf_p95_build/out/drunken_goddess.elf",
        "p95_p87_5ad3c14a_clean": P93 / "elf_p87_build/out/drunken_goddess.elf",
        "be81fbd2_ef7_pre_fix": P93 / "elf_build/out/drunken_goddess.elf",
    }
    out = {}
    for name, p in cands.items():
        if not p.is_file():
            out[name] = {"missing": True}
            continue
        b = p.read_bytes()
        h = hashlib.sha256(b).hexdigest()
        strs = [m.group().decode("latin1") for m in re.finditer(rb"[ -~]{4,200}", b)]
        c_str = [s for s in strs if "C:/" in s or "C:\\" in s]
        app0 = [s for s in strs if "app0" in s]
        out[name] = {
            "sha256": h,
            "bytes": len(b),
            "host_c_drive_strings": sorted(set(c_str))[:10],
            "host_c_drive_string_count": len(c_str),
            "app0_shader_dir_tokens": [s for s in sorted(set(app0)) if "shaders" in s],
            "has_clear_frag_sb": b"clear.frag.sb" in b,
            "has_dg_2d_vert_sb": b"dg_2d.vert.sb" in b,
            "has_dg_2d_frag_sb": b"dg_2d.frag.sb" in b,
            "has_tri_static": b"tri_static" in b,
            "has_dg_scene3d": b"dg_scene3d" in b,
            "boot_pin_strings": {
                "blueprint_probe.json": b"blueprint_probe.json" in b,
                "title.json": b"title.json" in b,
                "video_inventory.json": b"video_inventory.json" in b,
                "prepared_movies_manifest_count": b.count(b"prepared_movies_manifest"),
                "boot_config.json": b"boot_config.json" in b,
                "input_map.json": b"input_map.json" in b,
            },
        }
    return out


def main():
    oc = original_comparison()
    (OUT / "original_comparison.json").write_text(json.dumps(oc, indent=2), encoding="utf-8")
    uv = uniform720_verification()
    (OUT / "uniform720_verification.json").write_text(json.dumps(uv, indent=2), encoding="utf-8")
    er = elf_review()
    (OUT / "elf_review.json").write_text(json.dumps(er, indent=2), encoding="utf-8")
    print("wrote", OUT)
    print("orig exe", oc["original_exe"]["sha256"][:16], oc["original_exe"]["bytes"])
    print("orig pak", oc["original_pak"]["sha256"][:16], oc["original_pak"]["bytes"])
    print("vi pak match", oc["video_inventory_vs_original_pak"]["match"])
    print("vdf sets", oc["input_map_vs_original_ps4_vdf"]["original_vdf_action_sets"], oc["input_map_vs_original_ps4_vdf"]["data_input_map_action_sets"], oc["input_map_vs_original_ps4_vdf"]["match"])
    print("u720", uv["manifest_sha256"][:16], uv["manifest_bytes"], "videos", uv["videos"], "input ok", uv["input_vs_extracted_manifest"]["ok"], "bundle", uv["bundle_outputs_vs_manifest"]["ok"], "/", uv["bundle_outputs_vs_manifest"]["checked"], "bytes", uv["bundle_outputs_vs_manifest"]["total_output_bytes"])
    for k, v in er.items():
        print("elf", k, v.get("sha256", "")[:16], v.get("bytes"), "hostCd", v.get("host_c_drive_string_count"), "shaderDir", v.get("app0_shader_dir_tokens"))


if __name__ == "__main__":
    sys.exit(main())
