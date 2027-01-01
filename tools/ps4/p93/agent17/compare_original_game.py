#!/usr/bin/env python3
"""agent-17 p93: compare the shipped v2.1 boot pins and uniform720 movie manifest
against the ORIGINAL game content (agent-22's sha256/size table of the 85 original
.mp4 files extracted from the shipping UE 5.8 pak).

Checks (fail-closed):
  * original movie table: 85 files, 484,012,981 bytes total
  * 3 boot-pin files in the repo are byte-identical to the release pins
    (analysis/gameplay/blueprint_probe.json f65d1295...,
     analysis/gameplay/extracted/event_scripts/title.json f393fbe3...,
     analysis/video/video_inventory.json a706f8b9...)
  * blueprint_probe boot assets (Boot/BP_GameMode_Boot/BP_PlayerController_Boot)
  * title.json: 4 CBS_ScriptAsset title scripts + CS_Title_NewGame structure
  * video_inventory.json: all 85 records match the original extracted mp4s
  * uniform720 manifest (--uniform720-manifest, the file shipped in the PKG):
      - sha256/size pin (370f53cf, 292,017 B), policy=uniform720, 85 ok/transcode
      - every input matches the original mp4 (bytes + sha256)
      - outputs: 1280x720 High@L4.0 yuv420p faststart no-ctts, frames/fps/duration
        preserved, audio channels/rate preserved (or absent when input silent)
      - summary: 85/85 passed, output_bytes 118,386,369, 1280x720 x85, High@L4.0 x85
      - pack_digest recomputed over sorted "index\\taction\\tinput_sha\\toutput_sha\\tbytes\\n"
  * boot_config.json logo_movies (EN/JP/SC) map to manifest outputs whose inputs
    match the original logos and whose boot_media bytes/sha256 match the original

Stdlib only. Exit 0 PASS, 2 FAIL, 1 usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "dgps4.p93.agent17-original-compare/1"
PIN_UNIFORM = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
PINS = {
    "analysis/gameplay/blueprint_probe.json":
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "analysis/gameplay/extracted/event_scripts/title.json":
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    "analysis/video/video_inventory.json":
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_originals(path: Path):
    orig = {}
    text = path.read_text(encoding="utf-8-sig")
    for line in text.splitlines():
        if not line.strip() or "|" not in line:
            continue
        rel, size, sha = line.strip().split("|")
        orig[rel.replace("\\", "/")] = (int(size), sha.lower())
    return orig


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", required=True, help="repo checkout holding the analysis pins")
    ap.add_argument("--original-hashes", required=True,
                    help="original movie hash table (rel|bytes|sha256, agent-22)")
    ap.add_argument("--uniform720-manifest", required=True,
                    help="shipped uniform720 prepared_movies_manifest.json (e.g. from the extracted PKG)")
    ap.add_argument("--boot-config", required=True, help="data/config/boot_config.json (extracted)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    root = Path(args.repo_root).resolve()
    try:
        orig = load_originals(Path(args.original_hashes))
        manifest_path = Path(args.uniform720_manifest)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        boot_config = json.loads(Path(args.boot_config).read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError) as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 1

    ev: dict = {"schema": SCHEMA, "checks": [], "bad": []}

    def check(name: str, ok: bool, detail):
        ev["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            ev["bad"].append({"name": name, "detail": detail})

    ev["original_movies"] = {"files": len(orig), "bytes": sum(v[0] for v in orig.values())}
    check("original.count_85", len(orig) == 85, len(orig))
    check("original.bytes_484012981", sum(v[0] for v in orig.values()) == 484012981,
          sum(v[0] for v in orig.values()))

    # ---- boot pins ---------------------------------------------------------
    pin_bytes = {}
    for rel, want in PINS.items():
        p = root / rel
        if not p.is_file():
            check(f"pin.{rel}.exists", False, str(p))
            continue
        b = p.read_bytes()
        pin_bytes[rel] = b
        got = hashlib.sha256(b).hexdigest()
        check(f"pin.{Path(rel).name}.sha256", got == want,
              {"bytes": len(b), "sha256": got, "expected": want})

    bp_rel = "analysis/gameplay/blueprint_probe.json"
    if bp_rel in pin_bytes:
        bp = json.loads(pin_bytes[bp_rel].decode("utf-8"))
        want_bp = {
            "Boot.umap": ("Boot_C", "LevelScriptActor"),
            "BP_GameMode_Boot": ("BP_GameMode_Boot_C", "BCS_GameModeBase"),
            "BP_PlayerController_Boot": ("BP_PlayerController_Boot_C", "BCS_PlayerController"),
        }
        for asset, (gclass, parent) in want_bp.items():
            hits = [e for e in bp.get("entries", [])
                    if e.get("asset", "").endswith(asset + ".uasset")
                    or e.get("asset", "").endswith(asset)]
            if hits:
                e = hits[0]
                check(f"blueprint.{asset}",
                      e.get("generated_class") == gclass and e.get("parent") == parent,
                      {k: e.get(k) for k in ("asset", "package", "generated_class", "parent",
                                             "export_count", "function_count", "script_expressions")})
            else:
                check(f"blueprint.{asset}", False, "not found in entries")
        ev["blueprint_probe"] = {
            "packages_scanned": bp.get("packages_scanned"),
            "packages_ok": bp.get("packages_ok"),
            "entries": len(bp.get("entries", [])),
        }

    ti_rel = "analysis/gameplay/extracted/event_scripts/title.json"
    if ti_rel in pin_bytes:
        title = json.loads(pin_bytes[ti_rel].decode("utf-8"))
        tnames = sorted(a["name"] for a in title["assets"])
        check("title.assets_4",
              tnames == ["CS_Title_Continue", "CS_Title_Exit", "CS_Title_NewGame", "CS_Title_Settings"],
              tnames)
        check("title.class_CBS_ScriptAsset",
              all(a["className"] == "CBS_ScriptAsset" for a in title["assets"]),
              [a["className"] for a in title["assets"]])
        ng = [a for a in title["assets"] if a["name"] == "CS_Title_NewGame"][0]
        check("title.NewGame.objects_2",
              len(ng["objects"]) == 2 and ng["properties"]["Commands"] ==
              [{"$ref": "#/objects/1"}, {"$ref": "#/objects/0"}], len(ng["objects"]))
        ev["title"] = {a["name"]: {"asset": a["asset"], "className": a["className"],
                                   "exportIndex": a["exportIndex"],
                                   "objects": len(a.get("objects", {}))} for a in title["assets"]}

    vi_rel = "analysis/video/video_inventory.json"
    if vi_rel in pin_bytes:
        vi = json.loads(pin_bytes[vi_rel].decode("utf-8"))
        inv_ok = 0
        inv_bad = []
        for e in vi["movies"]:
            key = "Bacchus/Movie/" + e["relative_path"]
            if key not in orig:
                inv_bad.append([e["name"], "not in originals"])
                continue
            sz, sha = orig[key]
            if (e["data_size"] == sz and e["sha256"] == sha
                    and e["pak_path_relative_to_mount"].endswith(key)
                    and e["encrypted"] is False and e["compression"] == "none"):
                inv_ok += 1
            else:
                inv_bad.append([e["name"], e["data_size"], sz, e["sha256"][:12], sha[:12]])
        check("inventory.records_vs_originals_85", inv_ok == 85 and not inv_bad,
              {"matched": inv_ok, "bad": inv_bad[:5]})
        check("inventory.summary_total_bytes", vi["summary"]["total_bytes"] == 484012981,
              vi["summary"]["total_bytes"])
        check("inventory.movie_count", vi["summary"]["movie_count"] == 85,
              vi["summary"]["movie_count"])
        ev["video_inventory"] = {
            "summary": {k: vi["summary"].get(k) for k in
                        ("movie_count", "total_bytes", "total_duration_seconds", "total_video_frames")},
            "matched_originals": inv_ok,
        }

    # ---- shipped uniform720 manifest vs originals --------------------------
    msha = sha256_file(manifest_path)
    mbytes = manifest_path.stat().st_size
    check("uniform720.file_sha_370f53cf", msha == PIN_UNIFORM and mbytes == 292017,
          {"bytes": mbytes, "sha256": msha, "expected": PIN_UNIFORM})
    check("uniform720.policy", manifest.get("policy") == "uniform720", manifest.get("policy"))
    videos = manifest.get("videos") or []
    in_ok = out_ok = 0
    bad = []
    dims_in = Counter()
    for v in videos:
        sr = v["source_relpath"].replace("PUKEY_GODDESS_SHOT_TRICK/Content/", "")
        if sr in orig and orig[sr] == (v["input"]["bytes"], v["input"]["sha256"]):
            in_ok += 1
        else:
            bad.append([v["index"], "input", sr])
        dims_in[(v["input"]["width"], v["input"]["height"])] += 1
        o = v["output"]
        inp = v["input"]
        conds = [
            v.get("ok") is True, v.get("action") == "transcode", v.get("errors") == [],
            o["width"] == 1280 and o["height"] == 720, o["profile"] == "High",
            o["level"] == 40, o["pix_fmt"] == "yuv420p", o["faststart"] is True,
            o["has_ctts"] is False, o["nb_frames"] == inp["nb_frames"],
            o["fps"] == inp["fps"], abs(o["duration"] - inp["duration"]) < 0.001,
        ]
        if inp.get("has_audio"):
            conds += [o["has_audio"] is True,
                      o.get("audio_channels") == inp.get("audio_channels"),
                      o.get("audio_sample_rate") == inp.get("audio_sample_rate")]
        else:
            conds += [o["has_audio"] is False]
        if all(conds):
            out_ok += 1
        else:
            bad.append([v["index"], "output", conds])
    check("uniform720.inputs_vs_originals_85", in_ok == 85 and len(videos) == 85,
          {"matched": in_ok, "videos": len(videos), "bad": bad[:5]})
    check("uniform720.outputs_transcode_invariants_85", out_ok == 85,
          {"matched": out_ok, "bad": bad[:5]})
    s = manifest.get("summary") or {}
    check("uniform720.summary",
          s.get("inputs") == 85 and s.get("outputs") == 85 and s.get("passed") == 85
          and s.get("failed") == 0 and s.get("output_bytes") == 118386369
          and s.get("output_resolutions") == {"1280x720": 85}
          and s.get("output_video_profiles") == {"High@L4.0": 85},
          {k: s.get(k) for k in ("inputs", "outputs", "passed", "failed", "output_bytes",
                                 "output_resolutions", "output_video_profiles")})
    lines = []
    for v in sorted(videos, key=lambda r: r["index"]):
        lines.append("%d\t%s\t%s\t%s\t%d\n" % (
            v["index"], v["action"], v["input"]["sha256"], v["output"]["sha256"],
            v["output"]["bytes"]))
    recomputed = hashlib.sha256("".join(lines).encode()).hexdigest()
    check("uniform720.pack_digest",
          recomputed == s.get("pack_digest_sha256") == PACK_DIGEST, recomputed)
    ev["uniform720"] = {
        "manifest_sha256": msha, "bytes": mbytes,
        "input_resolutions": {f"{w}x{h}": n for (w, h), n in sorted(dims_in.items())},
        "output_resolutions": s.get("output_resolutions"),
        "output_bytes": s.get("output_bytes"),
        "pack_digest": recomputed,
        "inputs_matched_originals": in_ok,
        "outputs_ok": out_ok,
    }

    # ---- boot_config logos -> manifest -> original -------------------------
    by_name = {v["source_relpath"].split("/")[-1]: v for v in videos}
    logos = {}
    boot_media = ((boot_config.get("logo_media") or {}).get("movies") or {})
    for var, fn in {"EN": "T_PRERENDER_OP_EN.mp4", "JP": "T_PRERENDER_OP_JP.mp4",
                    "SC": "T_PRERENDER_OP_SC.mp4"}.items():
        rec = by_name.get(fn)
        bm = boot_media.get(var) or {}
        orec = orig.get("Bacchus/Movie/Logo/" + fn)
        logos[var] = {
            "boot_uri": (boot_config.get("logo_movies") or {}).get(var),
            "filename": fn,
            "boot_config_media": {"bytes": bm.get("bytes"), "sha256": bm.get("sha256")},
            "manifest_index": rec["index"] if rec else None,
            "output_bytes": rec["output"]["bytes"] if rec else None,
            "output_sha256": rec["output"]["sha256"] if rec else None,
            "original_bytes": orec[0] if orec else None,
            "original_sha256": orec[1] if orec else None,
            "boot_media_matches_original": (
                orec is not None and bm.get("bytes") == orec[0] and bm.get("sha256") == orec[1]),
            "manifest_input_matches_original": (
                orec is not None and rec is not None and rec["input"]["sha256"] == orec[1]
                and rec["input"]["bytes"] == orec[0]),
            "output_relpath": rec.get("output_relpath") if rec else None,
        }
    check("boot_config.logo_movies_mapped", bool(logos) and all(
        v["manifest_index"] is not None and v["original_bytes"] is not None
        and v["boot_media_matches_original"] and v["manifest_input_matches_original"]
        and v["output_relpath"] == f"movies/movie_{v['manifest_index']:02d}.mp4"
        for v in logos.values()), logos)
    ev["boot_config_logos"] = logos

    ev["passed"] = sum(1 for c in ev["checks"] if c["ok"])
    ev["total"] = len(ev["checks"])
    ev["verdict"] = "PASS" if not ev["bad"] else "FAIL"
    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(ev, indent=2) + "\n", encoding="utf-8")
    print(f"AGENT17_ORIGINAL_COMPARE_{ev['verdict']} checks={ev['passed']}/{ev['total']} "
          f"originals={len(orig)} bytes={ev['original_movies']['bytes']} "
          f"uniform720 in={in_ok}/85 out={out_ok}/85 pack_digest={recomputed[:16]}")
    for b in ev["bad"]:
        print(f"  FAIL {b['name']}: {str(b['detail'])[:160]}")
    return 0 if ev["verdict"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
