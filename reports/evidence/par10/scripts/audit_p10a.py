#!/usr/bin/env python3
"""par10 P10-A original-vs-port audio/cue inventory audit (agent-53 owner).

Compares the original extracted asset tables / p13 recovered cue semantics with
the port audio cue manifest, catalog, config, gameplay audio metadata, and the
p20 AV cue table. Writes a machine-readable audit JSON and prints a compact
summary. No original media is read here; all inputs are committed derived
tables or the p13 recovered dataset dumped from git history.
"""
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict

WT = r"C:\dgps4-a53\work\wt_p95"
WORK = r"C:\dgps4-a53\work\par10"


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def short(v):
    if isinstance(v, dict):
        return v.get("asset") or v.get("name") or v.get("$ref")
    return v


def main():
    out = {}
    manifest = load(os.path.join(WT, "data/audio/audio_cue_manifest.json"))
    config = load(os.path.join(WT, "data/config/audio_cues.json"))
    catalog = load(os.path.join(WT, "data/audio/audio_catalog.json"))
    audio_meta = load(os.path.join(WT, "data/gameplay/audio_metadata.json"))
    extracted_manifest = load(os.path.join(WT, "analysis/audio/extracted_manifest.json"))
    b12 = load(os.path.join(WT, "analysis/audio/audio_cues.json"))
    orig_waves = load(os.path.join(WT, "analysis/gameplay/extracted/audio/cues.json"))
    orig_scues = load(os.path.join(WT, "analysis/gameplay/extracted/audio/sound_cues.json"))
    orig_sys = load(os.path.join(WT, "analysis/gameplay/extracted/audio/sound_system.json"))
    p13 = load(os.path.join(WORK, "av_cues_recovered.json"))
    p20_table = load(os.path.join(WT, "analysis/parity/p20_av_cue_table.json"))
    rerun_manifest = load(os.path.join(WORK, "extracted_manifest_rerun.json"))

    # ---------- input hashes ----------
    out["inputs"] = {
        name: {"path": rel, "bytes": os.path.getsize(os.path.join(WT, rel)), "sha256": sha256_file(os.path.join(WT, rel))}
        for name, rel in [
            ("port_cue_manifest", "data/audio/audio_cue_manifest.json"),
            ("port_config_audio_cues", "data/config/audio_cues.json"),
            ("port_audio_catalog", "data/audio/audio_catalog.json"),
            ("port_audio_metadata", "data/gameplay/audio_metadata.json"),
            ("port_extracted_manifest", "analysis/audio/extracted_manifest.json"),
            ("orig_b12_audio_cues", "analysis/audio/audio_cues.json"),
            ("orig_waves", "analysis/gameplay/extracted/audio/cues.json"),
            ("orig_sound_cues", "analysis/gameplay/extracted/audio/sound_cues.json"),
            ("orig_sound_system", "analysis/gameplay/extracted/audio/sound_system.json"),
            ("port_p20_av_cue_table", "analysis/parity/p20_av_cue_table.json"),
        ]
    }
    out["inputs"]["p13_av_cues_recovered"] = {
        "path": "git:e96359cb:analysis/gameplay/av_cues_recovered.json",
        "bytes": os.path.getsize(os.path.join(WORK, "av_cues_recovered.json")),
        "sha256": sha256_file(os.path.join(WORK, "av_cues_recovered.json")),
    }
    out["inputs"]["rerun_extracted_manifest"] = {
        "path": "work/par10/extracted_manifest_rerun.json",
        "bytes": os.path.getsize(os.path.join(WORK, "extracted_manifest_rerun.json")),
        "sha256": sha256_file(os.path.join(WORK, "extracted_manifest_rerun.json")),
    }

    # ---------- original wave key map ----------
    orig = {}
    for a in orig_waves["assets"]:
        cat = a["audioCategory"].lower()
        key = cat + "/" + a["name"]
        props = a.get("properties") or {}
        au = a.get("audio") or {}
        sound_class = short(props.get("SoundClassObject")) or au.get("soundClass")
        looping = bool(au.get("looping", props.get("bLooping", False)))
        orig[key] = {
            "asset": a["asset"],
            "name": a["name"],
            "cat": cat,
            "channels": props.get("NumChannels", au.get("channels")),
            "sample_rate": props.get("SampleRate", au.get("sampleRate")),
            "duration": props.get("Duration", au.get("durationSeconds")),
            "frames": props.get("TotalSamples", au.get("totalSamples")),
            "looping": looping,
            "bLooping_raw": props.get("bLooping"),
            "sound_class": sound_class,
            "format": (a.get("stream") or {}).get("format") or au.get("format"),
            "data_bytes": (a.get("stream") or {}).get("dataBytes"),
        }
    out["original_wave_count"] = len(orig)

    # ---------- port manifest assets ----------
    man_assets = manifest["assets"]
    cat_entries = {e["asset_id"]: e for e in catalog["entries"]}
    am_cues = {}
    for c in audio_meta["data"]["cues"]:
        am_cues[c["audioCategory"].lower() + "/" + c["id"]] = c
    ex_assets = {}
    for a in extracted_manifest["assets"]:
        if a.get("in_game_audio") is False:
            continue
        # path: e.g. BGM/bgm010.wav
        rel = a["path"].replace("\\", "/")
        parts = rel.split("/")
        key = parts[0].lower() + "/" + parts[-1].rsplit(".", 1)[0]
        ex_assets[key] = a

    keys_orig = set(orig)
    keys_man = set(man_assets)
    keys_cat = set(cat_entries)
    keys_am = set(am_cues)
    keys_ex = set(ex_assets)
    out["key_sets"] = {
        "orig_waves": len(keys_orig),
        "port_manifest_assets": len(keys_man),
        "port_catalog_entries": len(keys_cat),
        "port_audio_metadata_cues": len(keys_am),
        "extracted_manifest_game_assets": len(keys_ex),
        "missing_in_manifest": sorted(keys_orig - keys_man),
        "extra_in_manifest": sorted(keys_man - keys_orig),
        "missing_in_catalog": sorted(keys_orig - keys_cat),
        "extra_in_catalog": sorted(keys_cat - keys_orig),
        "missing_in_audio_metadata": sorted(keys_orig - keys_am),
        "extra_in_audio_metadata": sorted(keys_am - keys_orig),
        "missing_in_extracted_manifest": sorted(keys_orig - keys_ex),
    }

    # ---------- per-asset field diffs ----------
    def norm_dur(x):
        return round(float(x), 3) if x is not None else None

    diffs = {
        "manifest_cat": [], "catalog_category": [], "catalog_sample_rate": [], "catalog_channels": [],
        "catalog_duration_ms": [], "catalog_loop": [], "catalog_bus": [], "manifest_loop_flag": [],
        "audio_metadata_loop": [], "audio_metadata_channels": [], "audio_metadata_rate": [],
        "audio_metadata_duration": [], "extracted_manifest_vs_orig": [],
    }
    CLASS_TO_BUS = {
        "/Game/Bacchus/Audio/SC_BGM": "BGM",
        "/Game/Bacchus/Audio/SC_SE": "SFX",
        "/Game/Bacchus/Audio/SC_Voice": "Voice",
        "/Game/Bacchus/Audio/SC_Master": "Master",
    }
    cat_bus_by_cat = defaultdict(Counter)
    for k, o in orig.items():
        m = man_assets.get(k)
        c = cat_entries.get(k)
        am = am_cues.get(k)
        ex = ex_assets.get(k)
        exp_bus = CLASS_TO_BUS.get(o["sound_class"]) if o["sound_class"] else None
        if m is not None:
            if m.get("cat") != o["cat"]:
                diffs["manifest_cat"].append({"key": k, "orig": o["cat"], "port": m.get("cat")})
            port_loop = "loop" in (m.get("flags") or [])
            if port_loop != o["looping"]:
                diffs["manifest_loop_flag"].append({
                    "key": k, "orig_bLooping": o["looping"], "port_flag": port_loop,
                    "prio": m.get("prio"), "fam": m.get("fam"), "sound_class": o["sound_class"],
                })
        if c is not None:
            if c.get("category") != o["cat"]:
                diffs["catalog_category"].append({"key": k, "orig": o["cat"], "port": c.get("category")})
            meta = c.get("meta") or {}
            if int(meta.get("sample_rate", -1)) != int(o["sample_rate"]):
                diffs["catalog_sample_rate"].append({"key": k, "orig": o["sample_rate"], "port": meta.get("sample_rate")})
            if int(meta.get("channels", -1)) != int(o["channels"]):
                diffs["catalog_channels"].append({"key": k, "orig": o["channels"], "port": meta.get("channels")})
            if norm_dur(meta.get("duration_ms")) != int(round(o["duration"] * 1000)):
                diffs["catalog_duration_ms"].append({"key": k, "orig_ms": int(round(o["duration"] * 1000)), "port_ms": meta.get("duration_ms")})
            if bool(c.get("loop")) != o["looping"]:
                diffs["catalog_loop"].append({"key": k, "orig_bLooping": o["looping"], "port_loop": c.get("loop")})
            cat_bus_by_cat[o["cat"]][c.get("bus")] += 1
            if exp_bus is not None and c.get("bus") != exp_bus:
                diffs["catalog_bus"].append({"key": k, "orig_sound_class": o["sound_class"], "expected_bus": exp_bus, "port_bus": c.get("bus")})
            elif exp_bus is None:
                # original SoundClassObject missing -> note port bus
                diffs.setdefault("catalog_bus_no_orig_class", []).append({"key": k, "port_bus": c.get("bus"), "category": o["cat"]})
        if am is not None:
            p = am.get("properties") or {}
            if bool(p.get("looping")) != o["looping"]:
                diffs["audio_metadata_loop"].append({"key": k, "orig": o["looping"], "port": p.get("looping")})
            if p.get("channels") != o["channels"]:
                diffs["audio_metadata_channels"].append({"key": k, "orig": o["channels"], "port": p.get("channels")})
            if p.get("sampleRate") != o["sample_rate"]:
                diffs["audio_metadata_rate"].append({"key": k, "orig": o["sample_rate"], "port": p.get("sampleRate")})
            if p.get("durationSeconds") is not None and abs(float(p["durationSeconds"]) - float(o["duration"])) > 0.0006:
                diffs["audio_metadata_duration"].append({"key": k, "orig": o["duration"], "port": p.get("durationSeconds")})
        if ex is not None:
            for fld, ov in [("channels", o["channels"]), ("sample_rate", o["sample_rate"])]:
                if int(ex.get(fld, -1)) != int(ov):
                    diffs["extracted_manifest_vs_orig"].append({"key": k, "field": fld, "orig": ov, "port": ex.get(fld)})
            if abs(float(ex.get("duration", -1)) - float(o["duration"])) > 0.0006:
                diffs["extracted_manifest_vs_orig"].append({"key": k, "field": "duration", "orig": o["duration"], "port": ex.get("duration")})
            if int(ex.get("frames", -1)) != int(o["frames"]):
                diffs["extracted_manifest_vs_orig"].append({"key": k, "field": "frames", "orig": o["frames"], "port": ex.get("frames")})

    # loops detail
    orig_loops = sorted(k for k, o in orig.items() if o["looping"])
    man_loops = sorted(k for k, m in man_assets.items() if "loop" in (m.get("flags") or []))
    out["loops"] = {
        "orig_bLooping_true": len(orig_loops),
        "port_manifest_loop_flags": len(man_loops),
        "port_catalog_loop_true": sum(1 for c in cat_entries.values() if c.get("loop")),
        "port_audio_metadata_loopingCues": audio_meta["counts"].get("loopingCues"),
        "orig_loop_by_cat": dict(Counter(k.split("/")[0] for k in orig_loops)),
        "port_manifest_loop_by_cat": dict(Counter(k.split("/")[0] for k in man_loops)),
        "orig_loops_missing_port_loop_flag": sorted(set(orig_loops) - set(man_loops)),
        "port_loop_flags_not_in_orig": sorted(set(man_loops) - set(orig_loops)),
        "orig_loops_are_all_catalog_entries": all(k in cat_entries for k in orig_loops),
        "catalog_loop_detail": {k: cat_entries[k].get("loop") for k in orig_loops if k in cat_entries},
    }
    out["field_diffs"] = diffs
    out["catalog_bus_by_category"] = {cat: dict(cnt) for cat, cnt in cat_bus_by_cat.items()}

    # ---------- where are the missed loop assets referenced? p13 ----------
    missing_loops = set(out["loops"]["orig_loops_missing_port_loop_flag"])
    p13_ref_scripts = defaultdict(set)
    for ev in p13["cue_events"]:
        for r in ev.get("asset_refs") or []:
            cat = r.get("category")
            nm = r.get("asset_name")
            if cat and nm:
                key = cat + "/" + nm
                if key in missing_loops:
                    p13_ref_scripts[key].add(ev.get("script_basename") or ev.get("script_id") or ev.get("script"))
    out["missed_loop_refs_p13"] = {k: sorted(v) for k, v in sorted(p13_ref_scripts.items())}
    # p13 loop field vs original extracted looping
    p13_waves = {w["category"] + "/" + w["asset_name"]: w for w in p13["assets"]["audio_waves"]}
    out["p13_vs_orig"] = {
        "p13_waves": len(p13_waves),
        "p13_loops_true": sum(1 for w in p13_waves.values() if w.get("loop")),
        "p13_loop_not_orig": sorted(k for k, w in p13_waves.items() if bool(w.get("loop")) != orig.get(k, {}).get("looping")),
        "p13_waves_not_in_orig": sorted(set(p13_waves) - set(orig)),
        "orig_waves_not_in_p13": sorted(set(orig) - set(p13_waves)),
    }

    # ---------- SoundCues / controls ----------
    # original 5 SoundCues: members from extracted sound_cues.json objects + b12 waves list
    orig_sc = {}
    for s in orig_scues["assets"]:
        objs = s.get("objects") or {}
        members = []
        nodes = []
        for oid, o in objs.items():
            nodes.append(o.get("className"))
            props = o.get("properties") or {}
            for pk, pv in props.items():
                if isinstance(pv, dict) and pv.get("asset"):
                    members.append(pv["asset"])
        orig_sc[s["name"]] = {"path": s["asset"], "nodes": sorted(set(nodes)), "members": members, "props": s.get("properties")}
    # b12 sound_cues has wave lists
    b12_sc = {c["cue"]: c for c in b12.get("sound_cues", [])}
    port_sc = {k: v for k, v in manifest["cues"].items() if v.get("src") == "SC"}
    sc_cmp = {}
    for name, oc in orig_sc.items():
        pc = port_sc.get(name)
        b = b12_sc.get(name, {})
        orig_waves = sorted({m.split("/")[-1] for m in oc["members"]})
        b12_waves = sorted({w.split("/")[-1] for w in b.get("waves", [])})
        port_variants = sorted({v.split("/")[-1] for v in (pc or {}).get("variants", [])})
        sc_cmp[name] = {
            "orig_extracted_members": orig_waves,
            "b12_waves": b12_waves,
            "port_variants": port_variants,
            "match": orig_waves == port_variants,
            "orig_nodes": oc["nodes"],
            "port_nodes": (pc or {}).get("nodes"),
            "b12_category": b.get("category"),
            "port_mode": (pc or {}).get("mode"),
        }
    out["sound_cues"] = {
        "orig_extracted_count": len(orig_sc),
        "b12_count": len(b12_sc),
        "port_sc_cues": len(port_sc),
        "detail": sc_cmp,
        "port_sc_names_not_orig": sorted(set(port_sc) - set(orig_sc)),
    }

    # sound system controls
    orig_sys_kind = []
    for a in orig_sys["assets"]:
        orig_sys_kind.append({"name": a["name"], "className": a["className"], "path": a["asset"]})
    port_controls = manifest["controls"]
    out["controls"] = {
        "orig_sound_system": orig_sys_kind,
        "port_controls": port_controls,
        "orig_names": sorted(x["name"] for x in orig_sys_kind),
        "port_names": sorted(k.split("/")[-1] for k in port_controls),
        "orig_class_counts": dict(Counter(x["className"] for x in orig_sys_kind)),
    }

    # sound system properties: SoundMix classes and SoundClass parent/children
    sys_props = {a["name"]: a.get("properties") for a in orig_sys["assets"]}
    out["sound_system_properties"] = sys_props

    # ---------- cues vs p13 ----------
    p13_scripts = {s["basename"]: s for s in p13["scripts"]}
    p13_events_by_script = defaultdict(list)
    for ev in p13["cue_events"]:
        sb = ev.get("script_basename") or ev.get("script")
        p13_events_by_script[sb].append(ev)
    p13_audio_scripts = {s for s, evs in p13_events_by_script.items() if evs}
    port_cs = {k: v for k, v in manifest["cues"].items() if v.get("src") == "CS"}
    p13_cmd_counts = Counter(ev.get("command") for ev in p13["cue_events"])
    out["cues_vs_p13"] = {
        "p13_scripts": len(p13_scripts),
        "p13_scripts_with_cue_events": len(p13_audio_scripts),
        "p13_cue_events": len(p13["cue_events"]),
        "p13_command_counts": dict(p13_cmd_counts),
        "port_cs_cues": len(port_cs),
        "port_cs_scripts_not_in_p13_audio": sorted(set(port_cs) - p13_audio_scripts),
        "p13_audio_scripts_not_in_port_cs": sorted(p13_audio_scripts - set(port_cs)),
        "p13_audio_scripts_detail": {s: len(p13_events_by_script[s]) for s in sorted(p13_audio_scripts - set(port_cs))},
        "port_cs_empty_cues": sorted(k for k, v in port_cs.items() if not any((v.get("refs") or {}).values())),
    }

    # per-script asset refs: p13 wave refs vs port refs
    def port_refs_of(cue):
        refs = cue.get("refs") or {}
        s = set()
        for cat, lst in refs.items():
            for x in lst or []:
                s.add(x)
        # add SC cue names referenced
        return s

    p13_refs_by_script = {}
    for ev in p13["cue_events"]:
        sb = ev.get("script_basename") or ev.get("script")
        refs = p13_refs_by_script.setdefault(sb, set())
        for r in ev.get("asset_refs") or []:
            if r.get("kind") == "audio_wave" or r.get("asset_name"):
                cat = r.get("category") or "?"
                refs.add(cat + "/" + r["asset_name"])
        # explicit sound_cue asset refs
        for r in ev.get("sound_cue_refs") or []:
            refs.add(str(r))
    # check event keys for sound cue references
    ev_keys = Counter()
    for ev in p13["cue_events"]:
        for k in ev:
            ev_keys[k] += 1
    out["cues_vs_p13"]["p13_event_keys"] = dict(ev_keys)

    ref_diff = {}
    for sb in sorted(set(port_cs) | p13_audio_scripts):
        pr = port_refs_of(port_cs.get(sb, {})) if sb in port_cs else set()
        p13r = p13_refs_by_script.get(sb, set())
        # separate sound-cue-like names from wave refs: p13 refs include audio_wave entries only here
        only_port = sorted(pr - p13r)
        only_p13 = sorted(p13r - pr)
        if only_port or only_p13:
            ref_diff[sb] = {"port_only": only_port, "p13_only": only_p13}
    out["cues_vs_p13"]["per_script_ref_diff"] = ref_diff

    # refined audio-only comparison: p13 audio_wave refs and audio_sound_cue refs per script
    p13_wave_refs = defaultdict(set)
    p13_scue_refs = defaultdict(set)
    for ev in p13["cue_events"]:
        sb = ev.get("script_basename")
        for r in ev.get("asset_refs") or []:
            if r.get("kind") == "audio_wave":
                p13_wave_refs[sb].add((r.get("category") or "?") + "/" + r["asset_name"])
            elif r.get("kind") == "audio_sound_cue":
                p13_scue_refs[sb].add(r["asset_name"])
    ref_cmp = {"wave_diff": {}, "scue_diff": {}, "port_only_union": [], "p13_only_union": []}
    port_only_union = set()
    p13_only_union = set()
    for sb in sorted(set(port_cs) | set(p13_wave_refs) | set(p13_scue_refs)):
        pc = port_cs.get(sb)
        pr = port_refs_of(pc) if pc else set()
        pr_sc = set((pc or {}).get("cues") or [])
        p13r = p13_wave_refs.get(sb, set())
        p13sc = p13_scue_refs.get(sb, set())
        op = sorted(pr - p13r)
        op13 = sorted(p13r - pr)
        if op or op13:
            ref_cmp["wave_diff"][sb] = {"port_only": op, "p13_only": op13}
            port_only_union.update(op)
            p13_only_union.update(op13)
        osc = sorted(pr_sc - p13sc)
        osc13 = sorted(p13sc - pr_sc)
        if osc or osc13:
            ref_cmp["scue_diff"][sb] = {"port_only": osc, "p13_only": osc13}
    ref_cmp["port_only_union"] = sorted(port_only_union)
    ref_cmp["p13_only_union"] = sorted(p13_only_union)
    ref_cmp["wave_diff_count"] = len(ref_cmp["wave_diff"])
    ref_cmp["scue_diff_count"] = len(ref_cmp["scue_diff"])
    out["ref_compare"] = ref_cmp

    # port manifest unmapped waves that p13 references
    p13_referenced_waves = set(p13_refs_by_script.get(s, set()) for s in [])  # placeholder
    all_p13_refs = set()
    for s, rs in p13_refs_by_script.items():
        all_p13_refs |= rs
    unmapped = set(manifest["summary"].get("unmapped_wave_keys", [])) if manifest["summary"].get("unmapped_wave_keys") else None
    # find unmapped list in config cross_references
    xr = config.get("cross_references") or {}
    out["cues_vs_p13"]["config_cross_ref_counts"] = xr.get("counts")
    # which manifest waves are not referenced by any CS/SC cue (compute from manifest structure)
    referenced = set()
    for k, v in manifest["cues"].items():
        if v.get("src") == "SC":
            referenced.update(v.get("variants", []))
            for cr in v.get("cs_refs", []) or []:
                pass
        else:
            referenced.update(port_refs_of(v))
    # SC references in CS handled via cues
    for k, v in manifest["cues"].items():
        if v.get("src") == "CS":
            for cue_ref in v.get("cue_refs", []) or []:
                referenced.add(cue_ref)
    all_assets = set(manifest["assets"])
    computed_unmapped = sorted(all_assets - referenced)
    out["cues_vs_p13"]["computed_unmapped_waves"] = len(computed_unmapped)
    out["cues_vs_p13"]["unmapped_referenced_by_p13"] = sorted(set(computed_unmapped) & all_p13_refs)
    out["cues_vs_p13"]["mapped_but_not_p13_referenced"] = sorted((all_assets - set(computed_unmapped)) - all_p13_refs)[:60]
    out["cues_vs_p13"]["mapped_but_not_p13_referenced_count"] = len((all_assets - set(computed_unmapped)) - all_p13_refs)

    # p13 cue events referencing unmapped waves: details
    unref_details = []
    for ev in p13["cue_events"]:
        for r in ev.get("asset_refs") or []:
            key = (r.get("category") or "?") + "/" + r.get("asset_name", "")
            if key in set(out["cues_vs_p13"]["unmapped_referenced_by_p13"]):
                unref_details.append({
                    "script": ev.get("script_basename"), "export_index": ev.get("export_index"),
                    "command": ev.get("command"), "asset": key,
                    "confidence": r.get("confidence"), "role": r.get("role"),
                })
    out["cues_vs_p13"]["unmapped_referenced_details"] = unref_details[:80]
    out["cues_vs_p13"]["unmapped_referenced_detail_count"] = len(unref_details)

    # ---------- manifest vs config consistency ----------
    out["manifest_vs_config"] = {
        "assets_equal": manifest["assets"] == config.get("assets"),
        "cues_equal": manifest["cues"] == config.get("cues"),
        "controls_equal": manifest["controls"] == config.get("controls"),
        "mix_equal": manifest["mix"] == config.get("mix"),
        "sound_classes_equal": manifest["sound_classes"] == config.get("sound_classes"),
        "bgm_families_equal": manifest["bgm_families"] == config.get("bgm_families"),
        "se_numbered_groups_equal": manifest["se_numbered_groups"] == config.get("se_numbered_groups"),
    }
    # stale status fields in config
    def count_statuses(obj, path=""):
        cnt = Counter()
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, str) and (v.startswith("pending") or v in ("predicted_pending_x02", "unresolved", "candidate")):
                    cnt[v] += 1
                elif isinstance(v, (dict, list)):
                    cnt.update(count_statuses(v))
        elif isinstance(obj, list):
            for v in obj:
                if isinstance(v, (dict, list)):
                    cnt.update(count_statuses(v))
        return cnt
    cfg_status = count_statuses({k: v for k, v in config.items() if k != "provenance"})
    out["config_status_strings"] = dict(cfg_status)
    # audio_metadata stream vs original
    out["manifest_source_check"] = {
        "manifest_source": manifest.get("source"),
        "b12_sha256_actual": out["inputs"]["orig_b12_audio_cues"]["sha256"],
        "b12_bytes_actual": out["inputs"]["orig_b12_audio_cues"]["bytes"],
        "config_sources": config.get("provenance", {}).get("sources"),
    }

    # ---------- p20 av cue table ----------
    tbl_entries = [e for v in p20_table["scripts"].values() for e in v]
    p20_loops = [e for e in tbl_entries if e.get("loop")]
    out["p20_av_cue_table"] = {
        "schema": p20_table.get("schema"),
        "counts": p20_table.get("counts"),
        "selection": p20_table.get("selection"),
        "loops": len(p20_loops),
        "loop_entries": p20_loops,
        "loop_non_bgm": [e for e in p20_loops if e.get("channel") != "bgm"],
        "loop_assets_not_orig_loop": sorted({e["asset"].split("/")[-1] + "|" + e["category"] for e in tbl_entries if bool(e.get("loop")) != orig.get(e["category"] + "/" + e["asset"].split("/")[-1], {}).get("looping")}),
        "assets_missing_from_catalog": sorted({e["asset"] for e in tbl_entries if e["category"] + "/" + e["asset"].split("/")[-1] not in orig}),
    }

    # ---------- p13 command semantics stats ----------
    def prop_val(ev, name):
        for src in ("observed_properties", "effective_properties", "properties", "props"):
            p = ev.get(src)
            if isinstance(p, dict) and name in p:
                return p[name]
        return None

    cmd_stats = {}
    for cmd in ["PlayBGM", "PlaySE", "StopBGM", "StopSE", "SetBGMVolume", "PlayMovie", "WaitMovieTime", "Dialogue", "VoiceSyncDialogue"]:
        evs = [e for e in p13["cue_events"] if e.get("command") == cmd]
        if not evs:
            continue
        st = {"count": len(evs), "keys": sorted({k for e in evs for k in e})}
        for prop in ["Loop", "FadeInTime", "FadeOutTime", "Volume", "Duration", "Wait", "KeepPlaying", "Name", "Seconds", "IsLoop", "Priority"]:
            vals = Counter()
            for e in evs:
                v = prop_val(e, prop)
                if v is not None:
                    vals[json.dumps(v, sort_keys=True)[:80]] += 1
            if vals:
                st[prop] = dict(vals)
        cmd_stats[cmd] = st
    out["p13_command_stats"] = cmd_stats

    # p13 semantics key info for WaitMovieTime etc
    sem = p13.get("command_semantics", {})
    out["p13_command_semantics"] = {k: {kk: vv for kk, vv in v.items() if kk in ("evidence_level", "hypothesis", "exe_address", "confidence", "observed_rules", "notes", "description", "rule")} if isinstance(v, dict) else v for k, v in sem.items()}

    # write
    path = os.path.join(WORK, "p10a_audit.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("wrote", path, os.path.getsize(path), "bytes")
    return out


if __name__ == "__main__":
    o = main()
    print("orig waves", o["original_wave_count"], "key_sets:", {k: v for k, v in o["key_sets"].items() if not isinstance(v, list)})
    for k, v in o["key_sets"].items():
        if isinstance(v, list) and v:
            print("  ", k, len(v), v[:10])
    print("loops:", {k: v for k, v in o["loops"].items() if not isinstance(v, dict)})
    print("missed loop refs:", o["missed_loop_refs_p13"])
    print("diffs:", {k: len(v) for k, v in o["field_diffs"].items()})
    print("bus by cat:", o["catalog_bus_by_category"])
    print("sound_cues:", {k: (v["match"], len(v["port_variants"]), len(v["orig_extracted_members"])) for k, v in o["sound_cues"]["detail"].items()})
    print("p13 vs orig:", {k: (len(v) if isinstance(v, list) else v) for k, v in o["p13_vs_orig"].items()})
    print("cues_vs_p13:", {k: (len(v) if isinstance(v, (list, dict)) and k not in ("p13_scripts", "p13_scripts_with_cue_events", "p13_cue_events", "port_cs_cues", "p13_command_counts", "computed_unmapped_waves", "mapped_but_not_p13_referenced_count", "unmapped_referenced_detail_count", "config_cross_ref_counts", "p13_event_keys") else v) for k, v in o["cues_vs_p13"].items()})
    print("manifest_vs_config:", {k: v for k, v in o["manifest_vs_config"].items() if k != "mix_equal"})
    print("config_status:", o["config_status_strings"])
    print("p20 table:", {k: (len(v) if isinstance(v, list) else v) for k, v in o["p20_av_cue_table"].items() if k != "loop_entries"})
    print("p13 cmd stats keys:", {k: v["count"] for k, v in o["p13_command_stats"].items()})
