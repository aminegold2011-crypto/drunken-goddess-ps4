#!/usr/bin/env python3
"""P95-29 (agent-8): independent story / AV / save-load parity verifier.

Checks a candidate repo worktree (plus a fresh p20 playthrough trace + save
directory produced by the candidate's dg_playthrough binary) against the
committed story bundle, AV cue table, audio/video manifests and save state.
The verifier never edits candidate files and never invents a pass: each check
is PASS, FAIL or PENDING (PENDING = required evidence not available at audit
time, e.g. no published final single-file PS4 PKG / extracted staging).

Usage:
  python tools/qa/p95_agent8_av_save_verifier.py \
      --repo-root <candidate worktree> \
      --trace <fresh trace.jsonl> \
      --save-dir <fresh save dir> \
      --trace2 <second fresh trace.jsonl> \
      --out <evidence.json> [--elf <final ELF>] [--final-pkg-root <extracted /app0>]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.p95.agent8-av-save-verification/1"
TABLE_REL = "analysis/parity/p20_av_cue_table.json"
BUNDLE_REL = "analysis/gameplay/story_bundle.json"
INDEX_REL = "analysis/gameplay/story_index.json"
SCHEMA_REL = "analysis/gameplay/event_command_schema.json"
AUDIO_MANIFEST_REL = "data/audio/audio_cue_manifest.json"
BUNDLE_V2_REL = "analysis/bundle_v2/manifest.json"
PREPARED_REL = "analysis/video/prepared_movies_manifest.json"
UNIFORM720_REL = "analysis/video/video_fragment_uniform720.json"
INVENTORY_REL = "analysis/video/video_inventory.json"
COMMITTED_TRACE_REL = "analysis/parity/p20_full_playthrough.trace.jsonl"
GOLDEN_REL = "analysis/parity/p20_trace_golden.json"
BOOT_SLICE_REL = "src/bootslice/boot_slice.cpp"

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    "analysis/video/video_inventory.json": (
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
}
DISPATCHED = ("CS_EVENT_000_00", "CS_EVENT_010_00", "CS_EVENT_020_00",
              "CS_Battle_Win", "CS_Battle_Lose")
UNIFORM720_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
UNIFORM720_OUTPUT_BYTES = 118386369


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def run(cmd, cwd: Path, timeout=600):
    p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, p.stdout, p.stderr


class Checks:
    def __init__(self):
        self.items = []

    def add(self, cid, ok, text, **extra):
        item = {"id": cid, "status": "PASS" if ok else "FAIL",
                "detail": text}
        item.update(extra)
        self.items.append(item)
        return item

    def pending(self, cid, text, **extra):
        item = {"id": cid, "status": "PENDING", "detail": text}
        item.update(extra)
        self.items.append(item)
        return item

    def counts(self):
        return {k: sum(1 for i in self.items if i["status"] == k)
                for k in ("PASS", "FAIL", "PENDING")}


def extract_story_av(bundle: dict, audio_manifest: dict):
    """Directly parse root CBS_ScriptAsset.Commands refs for PlaySE/PlayBGM."""
    man_assets = audio_manifest.get("assets") or {}
    man_cues = audio_manifest.get("cues") or {}
    by_script = {}
    skipped = []
    for asset in bundle.get("assets") or []:
        base = str(asset.get("basename") or "")
        exports = asset.get("exports") or []
        roots = [e for e in exports if e.get("is_root")]
        if not roots:
            continue
        root = roots[0]
        cmds = None
        for prop in root.get("properties") or []:
            if prop.get("name") == "Commands":
                cmds = prop.get("value")
                break
        if not isinstance(cmds, list):
            continue
        audio_exports = {}
        for e in exports:
            if e.get("class_name") in ("BCS_ChobiCommand_PlaySE",
                                       "BCS_ChobiCommand_PlayBGM"):
                audio_exports.setdefault(e.get("name"), []).append(e)
        entries = []
        for ref in cmds:
            nm = ref.get("name") if isinstance(ref, dict) else None
            if not nm:
                continue
            cands = audio_exports.get(nm) or []
            if not cands:
                if "PlaySE" in nm or "PlayBGM" in nm:
                    skipped.append({"script": base, "name": nm,
                                    "reason": "no_audio_command_export"})
                continue
            # Root children are the exports with top_level_order set (unique
            # across the bundle); package_index == export_index + 1 also holds.
            cands = [e for e in cands if e.get("top_level_order") is not None]
            if len(cands) != 1:
                skipped.append({"script": base, "name": nm,
                                "reason": "ambiguous_audio_command_export",
                                "candidates": len(cands)})
                continue
            e = cands[0]
            props = {p["name"]: p.get("value")
                     for p in (e.get("properties") or [])}
            sound = props.get("Sound")
            logical = None
            if isinstance(sound, dict):
                inst = sound.get("instanced_struct") or {}
                logical = (inst.get("properties") or {}).get("Path")
            if not logical:
                skipped.append({"script": base, "name": nm,
                                "reason": "no_sound_path"})
                continue
            parts = [p for p in str(logical).split("/") if p]
            if len(parts) < 2:
                skipped.append({"script": base, "name": nm,
                                "reason": "short_sound_path"})
                continue
            folder = parts[-2].lower()
            sname = parts[-1].split(".")[0]
            cand = f"{folder}/{sname}"
            if cand in man_assets:
                cue = cand
                info = man_assets[cue]
            elif sname in man_cues:
                cue = sname
                info = man_cues[sname]
            else:
                skipped.append({"script": base, "command": None,
                                "sound": str(logical), "cue": cand,
                                "reason": "cue_not_in_manifest"})
                continue
            command = "PlaySE" if str(e.get("class_name")).endswith("PlaySE") else "PlayBGM"
            category = str(info.get("cat") or folder)
            entry = {
                "action": "play" if command == "PlayBGM" else "one_shot",
                "category": category,
                "channel": "bgm" if command == "PlayBGM" else category,
                "command": command,
                "cue": cue,
                "export_index": int(e.get("export_index", 0)),
                "order": int(e.get("top_level_order", 0)),
            }
            if command == "PlayBGM":
                if "loop" in (info.get("flags") or []):
                    entry["loop"] = True
            else:
                if "Volume" in props:
                    entry["volume"] = float(props["Volume"])
                else:
                    entry["volume"] = 1.0
                if "Loop" in props:
                    entry["loop"] = bool(props["Loop"])
                else:
                    entry["loop"] = False
                if props.get("Name"):
                    entry["name"] = str(props["Name"])
            entries.append(entry)
        if entries:
            entries.sort(key=lambda x: (x["order"], x["export_index"]))
            by_script[base] = entries
    return by_script, skipped


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--save-dir", required=True)
    ap.add_argument("--trace2")
    ap.add_argument("--out")
    ap.add_argument("--elf")
    ap.add_argument("--final-pkg-root")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.repo_root).resolve()
    trace_p = Path(args.trace).resolve()
    save_dir = Path(args.save_dir).resolve()
    ck = Checks()
    facts = {}

    # ---- 1. story bundle integrity --------------------------------------
    bundle = index = None
    try:
        bundle = load_json(repo / BUNDLE_REL)
        index = load_json(repo / INDEX_REL)
        bp = repo / BUNDLE_REL
        ip = repo / INDEX_REL
        bsha = sha256_file(bp)
        isha = sha256_file(ip)
        assets = bundle.get("assets") or []
        basenames = {a.get("basename") for a in assets}
        idx_bundle = index.get("bundle") or {}
        idx_ok = (idx_bundle.get("sha256") == bsha
                  and idx_bundle.get("bytes") == bp.stat().st_size
                  and (index.get("counts") or {}).get("scripts") == len(assets))
        missing_req = [s for s in DISPATCHED if s not in basenames]
        ok = len(assets) == 126 and not missing_req and idx_ok
        ck.add("story_bundle_integrity", ok,
               f"assets={len(assets)} required_dispatched_missing={missing_req} "
               f"index_bundle_sha_ok={idx_ok}",
               bundle_bytes=bp.stat().st_size, bundle_sha256=bsha,
               index_bytes=ip.stat().st_size, index_sha256=isha,
               index_pinned_bundle_sha256=idx_bundle.get("sha256"))
    except Exception as exc:  # noqa: BLE001
        ck.add("story_bundle_integrity", False, f"error: {exc}")

    # ---- 2. compile_story.py --check (subprocess) -----------------------
    if bundle is not None:
        rc, out, err = run([sys.executable, "tools/assets/compile_story.py",
                            "--check", "--json"], repo)
        parsed = None
        try:
            for line in out.splitlines():
                line = line.strip()
                if line.startswith("{"):
                    parsed = json.loads(line)
                    break
        except Exception:
            parsed = None
        ok = rc == 0 and bool(parsed and parsed.get("ok") is True)
        detail = (f"rc={rc} ok={None if parsed is None else parsed.get('ok')} "
                  f"mismatches={0 if parsed is None else len(parsed.get('mismatches') or [])}")
        if parsed:
            detail += (f" regenerated_bundle_sha256={parsed.get('bundle_sha256')}"
                       f" regenerated_index_sha256={parsed.get('index_sha256')}")
        ck.add("compile_story_check", ok, detail, rc=rc,
               stderr=err[-400:],
               mismatches=(parsed or {}).get("mismatches"),
               regenerated_bundle_sha256=(parsed or {}).get("bundle_sha256"),
               regenerated_index_sha256=(parsed or {}).get("index_sha256"))

        # ---- 3. story schema metadata freshness -------------------------
        schema_p = repo / SCHEMA_REL
        schema_sha = sha256_file(schema_p)
        b_schema = ((bundle.get("source") or {}).get("command_schema_sha256"))
        i_schema = ((index.get("source") or {}).get("command_schema_sha256"))
        ok = schema_sha == b_schema == i_schema
        ck.add("story_schema_metadata_freshness", ok,
               f"current event_command_schema.json sha256={schema_sha}; "
               f"story_bundle.source.command_schema_sha256={b_schema}; "
               f"story_index.source.command_schema_sha256={i_schema}",
               schema_file_sha256=schema_sha,
               bundle_schema_sha256=b_schema,
               index_schema_sha256=i_schema)

    # ---- 4. direct story_bundle -> p20_av_cue_table projection ----------
    table = None
    try:
        table = load_json(repo / TABLE_REL)
        audio_manifest = load_json(repo / AUDIO_MANIFEST_REL)
        direct, skipped = extract_story_av(bundle, audio_manifest)
        tscripts = table.get("scripts") or {}
        mismatches = []
        for s in sorted(set(direct) | set(tscripts)):
            de = direct.get(s) or []
            te = tscripts.get(s) or []
            if len(de) != len(te):
                mismatches.append({"script": s, "kind": "count",
                                   "direct": len(de), "table": len(te)})
                continue
            for i, (d, t) in enumerate(zip(de, te)):
                for key in ("command", "export_index", "order", "cue",
                            "action", "channel", "category"):
                    if d.get(key) != t.get(key):
                        mismatches.append({"script": s, "entry": i, "key": key,
                                           "direct": d.get(key), "table": t.get(key)})
                if "loop" in t:
                    # PlaySE defaults to loop=False when raw props omit Loop
                    if bool(d.get("loop", False)) != bool(t.get("loop")):
                        mismatches.append({"script": s, "entry": i, "key": "loop",
                                           "direct": d.get("loop"), "table": t.get("loop")})
                elif "loop" in d:
                    mismatches.append({"script": s, "entry": i, "key": "loop_extra",
                                       "direct": d.get("loop"), "table": None})
                if "volume" in t:
                    if abs(float(d.get("volume", 1.0)) - float(t.get("volume"))) > 1e-9:
                        mismatches.append({"script": s, "entry": i, "key": "volume",
                                           "direct": d.get("volume"), "table": t.get("volume")})
                if "name" in t:
                    if d.get("name") != t.get("name"):
                        mismatches.append({"script": s, "entry": i, "key": "name",
                                           "direct": d.get("name"), "table": t.get("name")})
        direct_counts = {
            "scripts": len(direct),
            "entries": sum(len(v) for v in direct.values()),
            "play_bgm": sum(1 for v in direct.values() for e in v if e["command"] == "PlayBGM"),
            "play_se": sum(1 for v in direct.values() for e in v if e["command"] == "PlaySE"),
        }
        tcounts = table.get("counts") or {}
        counts_ok = all(direct_counts[k] == tcounts.get(k) for k in direct_counts)
        sel_skipped = (table.get("selection") or {}).get("skipped_unresolved") or []
        ok = counts_ok and not mismatches and not skipped and not sel_skipped
        ck.add("story_bundle_to_av_cue_table", ok,
               f"direct_counts={direct_counts} table_counts={tcounts} "
               f"direct_skipped={len(skipped)} table_skipped={len(sel_skipped)} "
               f"mismatches={len(mismatches)}",
               direct_counts=direct_counts, table_counts=tcounts,
               mismatches=mismatches[:20], direct_skipped=skipped[:10],
               dispatched_expected={
                   s: [{"order": e["order"], "export_index": e["export_index"],
                        "command": e["command"], "cue": e["cue"]}
                       for e in (direct.get(s) or [])]
                   for s in DISPATCHED})
    except Exception as exc:  # noqa: BLE001
        ck.add("story_bundle_to_av_cue_table", False, f"error: {exc}")

    # ---- 5. committed av cue table regenerates --------------------------
    if table is not None:
        rc, out, err = run([sys.executable, "tools/parity/p20_build_av_cue_table.py",
                            "--check"], repo)
        table_sha = sha256_file(repo / TABLE_REL)
        ok = rc == 0
        ck.add("av_cue_table_check", ok,
               f"rc={rc} table_sha256={table_sha} bytes={(repo / TABLE_REL).stat().st_size} "
               f"stdout={(out.strip() or err.strip())[-200:]}",
               rc=rc, table_sha256=table_sha)
        facts["table_sha256"] = table_sha

    # ---- 6/7. fresh trace format, determinism, audio projection ---------
    trace_records = None
    try:
        tbytes = trace_p.read_bytes()
        tsha = sha256_bytes(tbytes)
        trace_records = [json.loads(l) for l in tbytes.decode("utf-8").splitlines() if l.strip()]
        types = {}
        for r in trace_records:
            types[r.get("type")] = types.get(r.get("type"), 0) + 1
        summary = next((r for r in trace_records if r.get("type") == "summary"), {})
        counters = summary.get("counters") or {}
        header = next((r for r in trace_records if r.get("type") == "header"), {})
        det_ok = True
        t2sha = None
        if args.trace2:
            t2sha = sha256_file(Path(args.trace2).resolve())
            det_ok = t2sha == tsha
        # Known-good profiles: candidate a900566a (pre-p87) and the p87-merged
        # tree (agent-1/help-p95@5ad3c14a: +1 level_runtime event, fam max 14->6).
        profiles = {
            "candidate_a900566a": {
                "records": 732, "event": 557, "body": 730,
                "session_entries": 559,
                "session_trace_hash": "f142f4eacaa64e57"},
            "p87_merged_5ad3c14a": {
                "records": 733, "event": 558, "body": 731,
                "session_entries": 560,
                "session_trace_hash": "be9a6e1aeb039f74"},
        }
        base_types = {"state": 74, "input": 39, "ui": 32, "audio": 14,
                      "save": 8, "score": 4, "video": 2, "header": 1,
                      "summary": 1}
        matched_profile = None
        for pname, prof in profiles.items():
            exp_types = dict(base_types)
            exp_types["event"] = prof["event"]
            if (len(trace_records) == prof["records"] and types == exp_types
                    and counters.get("body_records") == prof["body"]
                    and counters.get("session_entries") == prof["session_entries"]
                    and counters.get("session_trace_hash") == prof["session_trace_hash"]):
                matched_profile = pname
                break
        ok = (matched_profile is not None
              and summary.get("final_screen") == "load"
              and summary.get("tick") == 2674
              and summary.get("result") == "ok"
              and counters.get("audio_cue_records") == 14
              and counters.get("audio_cue_bgm") == 5
              and counters.get("audio_cue_one_shot") == 9
              and counters.get("audio_cue_scripts") == 5
              and counters.get("av_cue_table_sha256") == facts.get("table_sha256")
              and det_ok)
        ck.add("fresh_trace_format_and_determinism", ok,
               f"profile={matched_profile} records={len(trace_records)} types={types} "
               f"final_screen={summary.get('final_screen')} "
               f"final_tick={summary.get('tick')} trace_sha256={tsha} "
               f"trace2_sha256={t2sha} deterministic={det_ok}",
               profile=matched_profile,
               trace_sha256=tsha, trace_bytes=len(tbytes),
               types=types, trace2_sha256=t2sha,
               session_entries=counters.get("session_entries"),
               session_trace_hash=counters.get("session_trace_hash"),
               header_capture_tool=header.get("capture_tool"))
        facts["fresh_trace_sha256"] = tsha
        facts["fresh_trace_bytes"] = len(tbytes)

        # audio projection
        actual_audio = []
        for r in trace_records:
            if r.get("type") == "audio":
                actual_audio.append(r)
        if table is not None:
            tscripts = table.get("scripts") or {}
            projected = []
            matched_scripts = []
            for r in trace_records:
                if r.get("type") == "event" and r.get("name") == "script":
                    detail = str(r.get("detail") or "")
                    script = detail.split()[0] if detail.split() else ""
                    if script in tscripts:
                        matched_scripts.append({"script": script, "tick": r.get("tick"),
                                                "cues": len(tscripts[script])})
                        for e in tscripts[script]:
                            rec = {"tick": r.get("tick"), "action": e["action"],
                                   "channel": e["channel"], "cue": e["cue"],
                                   "loop": bool(e.get("loop", False))}
                            if e["action"] == "one_shot":
                                rec["volume"] = float(e.get("volume", 1.0))
                            projected.append(rec)
            diffs = []
            if len(projected) != len(actual_audio):
                diffs.append({"kind": "count", "projected": len(projected),
                              "actual": len(actual_audio)})
            for i, (p, a) in enumerate(zip(projected, actual_audio)):
                for key in ("tick", "action", "channel", "cue", "loop", "volume"):
                    if key not in p and key not in a:
                        continue
                    pv = p.get(key, 1.0 if key == "volume" else None)
                    av = a.get(key, 1.0 if key == "volume" else None)
                    if key == "volume":
                        same = abs(float(pv) - float(av)) < 1e-9
                    else:
                        same = pv == av
                    if not same:
                        diffs.append({"record": i, "key": key,
                                      "projected": pv, "actual": av})
            ok = not diffs and len(actual_audio) == 14
            ck.add("trace_audio_projection_14_cues", ok,
                   f"actual_audio_records={len(actual_audio)} projected={len(projected)} "
                   f"matched_scripts={[(m['script'], m['tick'], m['cues']) for m in matched_scripts]} "
                   f"diffs={len(diffs)}",
                   actual_count=len(actual_audio), projected_count=len(projected),
                   matched_scripts=matched_scripts, diffs=diffs[:20],
                   audio_records=[{"tick": a.get("tick"), "action": a.get("action"),
                                   "channel": a.get("channel"), "cue": a.get("cue"),
                                   "loop": a.get("loop"),
                                   "volume": a.get("volume")} for a in actual_audio])
    except Exception as exc:  # noqa: BLE001
        ck.add("fresh_trace_format_and_determinism", False, f"error: {exc}")

    # ---- 8. audio assets resolution (table + trace -> manifest + bundle) -
    try:
        table = table or load_json(repo / TABLE_REL)
        audio_manifest = load_json(repo / AUDIO_MANIFEST_REL)
        bm = load_json(repo / BUNDLE_V2_REL)
        bmap = {e["path"]: e for e in bm.get("entries") or []}
        man_assets = audio_manifest.get("assets") or {}
        man_cues = audio_manifest.get("cues") or {}
        def resolve_cue(cue):
            """Resolve cue id via manifest assets or cues[] variants."""
            if cue in man_assets:
                info = man_assets[cue]
                return ("asset", ["audio/" + str(cue).lower()],
                        "loop" in (info.get("flags") or []))
            name = str(cue).split("/", 1)[1] if "/" in str(cue) else str(cue)
            if name in man_cues:
                info = man_cues[name]
                variants = [str(v) for v in (info.get("variants") or [])]
                paths = [("audio/" + v.lower()) for v in variants] or \
                        [("audio/" + str(cue).lower())]
                loop = False
                if variants and variants[0] in man_assets:
                    loop = "loop" in (man_assets[variants[0]].get("flags") or [])
                return ("cue", paths, loop)
            return (None, [], False)

        missing_manifest = []
        all_cues = set()
        bundle_missing = []
        loop_mismatch = []
        for s, entries in sorted((table.get("scripts") or {}).items()):
            for idx, e in enumerate(entries):
                cue = e["cue"]
                all_cues.add(cue)
                kind, paths, _ = resolve_cue(cue)
                if kind is None:
                    missing_manifest.append({"script": s, "entry": idx, "cue": cue})
                    continue
                entry_paths = []
                for path in paths:
                    be = bmap.get(path)
                    if be is None or not be.get("size") or not be.get("sha256"):
                        bundle_missing.append({"script": s, "cue": cue, "path": path})
                    else:
                        entry_paths.append((path, be))
                if "loop" in e and entry_paths:
                    meta = entry_paths[0][1].get("meta") or {}
                    if bool(meta.get("loop")) != bool(e.get("loop")):
                        loop_mismatch.append({"script": s, "entry": idx, "cue": cue,
                                              "meta_loop": meta.get("loop"),
                                              "table_loop": e.get("loop")})
        trace_audio = [a for a in (trace_records or []) if a.get("type") == "audio"]
        trace_cues = sorted({a.get("cue") for a in trace_audio})
        trace_cue_entries = {}
        for cue in trace_cues:
            kind, paths, _ = resolve_cue(cue)
            if kind is None:
                missing_manifest.append({"trace_cue": cue})
                continue
            path = paths[0]
            be = bmap.get(path)
            if be is None:
                bundle_missing.append({"trace_cue": cue, "path": path})
                continue
            trace_cue_entries[cue] = {
                "path": path, "size": be.get("size"),
                "sha256": be.get("sha256"), "meta": be.get("meta"),
                "manifest_kind": kind}
            meta_loop = bool((be.get("meta") or {}).get("loop"))
            for a in trace_audio:
                if a.get("cue") == cue and bool(a.get("loop")) != meta_loop:
                    loop_mismatch.append({"cue": cue, "record_loop": a.get("loop"),
                                          "meta_loop": meta_loop})
        ok = not missing_manifest and not bundle_missing and not loop_mismatch
        ck.add("audio_asset_resolution", ok,
               f"table_cues_distinct={len(all_cues)} trace_cues_distinct={len(trace_cues)} "
               f"missing_in_audio_manifest={len(missing_manifest)} "
               f"missing_in_bundle_v2={len(bundle_missing)} loop_mismatch={len(loop_mismatch)}",
               table_cues_distinct=len(all_cues),
               trace_cues=trace_cues,
               trace_cue_bundle_entries=trace_cue_entries,
               missing_in_audio_manifest=missing_manifest[:10],
               missing_in_bundle_v2=bundle_missing[:10],
               loop_mismatch=loop_mismatch[:10])
    except Exception as exc:  # noqa: BLE001
        ck.add("audio_asset_resolution", False, f"error: {exc}")

    # ---- 9. trace video records + OP_EN payload/duration ----------------
    try:
        table = table or load_json(repo / TABLE_REL)
        bm = load_json(repo / BUNDLE_V2_REL)
        inv = load_json(repo / INVENTORY_REL)
        prepared = load_json(repo / PREPARED_REL)
        uf = load_json(repo / UNIFORM720_REL)
        bmap = {e["path"]: e for e in bm.get("entries") or []}
        ufmap = {e["path"]: e for e in uf.get("entries") or []}
        vids = [r for r in (trace_records or []) if r.get("type") == "video"]
        expected_shape = (
            len(vids) == 2
            and vids[0].get("action") == "play" and vids[0].get("asset") == "T_PRERENDER_OP_EN"
            and vids[1].get("action") == "end" and vids[1].get("asset") == "T_PRERENDER_OP_EN"
            and vids[0].get("tick") == 56 and vids[1].get("tick") == 2489
            and vids[0].get("duration_ticks") == 2433
            and vids[1].get("duration_ticks") == 2433
            and vids[1].get("tick") - vids[0].get("tick") == 2433
        )
        inv_movie = next((m for m in (inv.get("movies") or [])
                          if m.get("name") == "T_PRERENDER_OP_EN"), None)
        pm_entry = next((v for v in (prepared.get("videos") or [])
                         if str(v.get("filename", "")).split(".")[0] == "T_PRERENDER_OP_EN"), None)
        movie_idx = pm_entry.get("index") if pm_entry else None
        bundle_path = f"video/movie_{movie_idx:02d}.mp4" if movie_idx is not None else None
        b_entry = bmap.get(bundle_path) if bundle_path else None
        u_entry = ufmap.get(bundle_path) if bundle_path else None
        bmeta = (b_entry or {}).get("meta") or {}
        expected_ticks = round(float(bmeta.get("duration_ms", 0)) / 1000.0 * 60.0)
        ok = (expected_shape and inv_movie is not None and pm_entry is not None
              and b_entry is not None and u_entry is not None
              and b_entry.get("sha256") == u_entry.get("sha256")
              and b_entry.get("size") == u_entry.get("raw_size")
              and expected_ticks == 2433
              and bmeta.get("width") == 1280 and bmeta.get("height") == 720
              and bmeta.get("video_codec") == "h264" and bmeta.get("has_audio") is True)
        ck.add("trace_video_records_and_payload", ok,
               f"video_records={len(vids)} shape_ok={expected_shape} "
               f"inventory_original_bytes={(inv_movie or {}).get('data_size')} "
               f"uniform720_index={movie_idx} bundle_path={bundle_path} "
               f"bundle_bytes={(b_entry or {}).get('size')} bundle_res="
               f"{(bmeta.get('width'), bmeta.get('height'))} "
               f"bundle_duration_ms={bmeta.get('duration_ms')} duration_ticks_from_bundle={expected_ticks}",
               video_records=vids,
               inventory_movie=({k: inv_movie.get(k) for k in
                                 ("name", "category", "relative_path", "data_size", "sha256")}
                                if inv_movie else None),
               prepared_action_entry=({"index": pm_entry.get("index"),
                                       "filename": pm_entry.get("filename"),
                                       "action": pm_entry.get("action"),
                                       "output": {k: (pm_entry.get("output") or {}).get(k)
                                                  for k in ("bytes", "sha256", "width", "height")}}
                                      if pm_entry else None),
               bundle_entry=({"path": b_entry.get("path"), "size": b_entry.get("size"),
                              "sha256": b_entry.get("sha256"), "meta": bmeta}
                             if b_entry else None),
               uniform720_entry=({"path": u_entry.get("path"),
                                  "raw_size": u_entry.get("raw_size"),
                                  "sha256": u_entry.get("sha256"),
                                  "meta": u_entry.get("meta")} if u_entry else None))
    except Exception as exc:  # noqa: BLE001
        ck.add("trace_video_records_and_payload", False, f"error: {exc}")

    # ---- 10. committed prepared manifest vs bundle_v2 video payloads ----
    try:
        prepared = load_json(repo / PREPARED_REL)
        bm = load_json(repo / BUNDLE_V2_REL)
        uf = load_json(repo / UNIFORM720_REL)
        bvid = {e["path"]: e for e in bm.get("entries") or []
                if str(e.get("path", "")).startswith("video/")}
        ufvid = {e["path"]: e for e in uf.get("entries") or []
                 if str(e.get("path", "")).startswith("video/")}
        matched = 0
        mismatched = []
        actions = {}
        for v in prepared.get("videos") or []:
            p = "video/movie_%02d.mp4" % int(v["index"])
            out = v["output"]
            b = bvid.get(p)
            if b is not None and b.get("size") == out.get("bytes") and b.get("sha256") == out.get("sha256"):
                matched += 1
                continue
            act = str(v.get("action"))
            actions[act] = actions.get(act, 0) + 1
            mismatched.append({
                "index": int(v["index"]), "path": p,
                "filename": v.get("filename"), "action": act,
                "prepared_bytes": out.get("bytes"),
                "bundle_bytes": (b or {}).get("size"),
                "prepared_sha256_prefix": str(out.get("sha256"))[:12],
                "bundle_sha256_prefix": str((b or {}).get("sha256"))[:12],
            })
        bundle_vs_uf_bad = [p for p, b in bvid.items()
                            if p not in ufvid
                            or ufvid[p].get("sha256") != b.get("sha256")
                            or ufvid[p].get("raw_size") != b.get("size")]
        pm_summary = prepared.get("summary") or {}
        bundle_video_bytes = sum(e.get("size", 0) for e in bvid.values())
        uf_bytes = sum(e.get("raw_size", 0) for e in ufvid.values())
        ok = (matched == 85 and len(mismatched) == 0
              and pm_summary.get("policy", prepared.get("policy")) == "uniform720"
              and pm_summary.get("output_bytes") == bundle_video_bytes == uf_bytes
              and not bundle_vs_uf_bad)
        ck.add("video_manifest_tree_vs_bundle", ok,
               f"policy={prepared.get('policy')} prepared_output_bytes={pm_summary.get('output_bytes')} "
               f"bundle_video_bytes={bundle_video_bytes} uniform720_fragment_bytes={uf_bytes} "
               f"matched={matched}/85 mismatched={len(mismatched)} actions={actions} "
               f"bundle_vs_uniform720_fragment_mismatches={len(bundle_vs_uf_bad)}",
               policy=prepared.get("policy"),
               prepared_output_bytes=pm_summary.get("output_bytes"),
               bundle_video_bytes=bundle_video_bytes,
               uniform720_fragment_bytes=uf_bytes,
               matched=matched, mismatched_count=len(mismatched),
               mismatched_actions=actions, mismatches=mismatched[:20],
               bundle_vs_uf_bad=bundle_vs_uf_bad[:10],
               prepared_manifest_sha256=sha256_file(repo / PREPARED_REL),
               note=("committed tree manifest is action-policy (1df0c144) while bundle_v2 video payloads "
                     "are uniform720; final v2.1 staging must use a regenerated uniform720 manifest "
                     "(owner canonical sha 370f53cf..., semantic pack_digest "
                     + UNIFORM720_PACK_DIGEST + ")"))
    except Exception as exc:  # noqa: BLE001
        ck.add("video_manifest_tree_vs_bundle", False, f"error: {exc}")

    # ---- 11. save/load digest pairs vs fresh save files ------------------
    try:
        saves = [r for r in (trace_records or []) if r.get("type") == "save"]
        summary = next((r for r in (trace_records or []) if r.get("type") == "summary"), {})
        counters = summary.get("counters") or {}
        slot_file = {"GameData": "GameData.sav", "SystemData": "SystemData.sav",
                     "settings": "GameUserSettings.ini"}
        by_slot = {}
        problems = []
        for r in saves:
            slot = r.get("slot")
            by_slot.setdefault(slot, []).append(r)
            if r.get("result") != "ok":
                problems.append({"slot": slot, "tick": r.get("tick"), "result": r.get("result")})
        disk = {}
        for slot, fn in slot_file.items():
            p = save_dir / fn
            if not p.exists():
                problems.append({"slot": slot, "missing_file": str(p)})
                continue
            data = p.read_bytes()
            dsha = sha256_bytes(data)
            disk[slot] = {"file": fn, "bytes": len(data), "sha256": dsha,
                          "magic": data[:4].decode("latin1")}
            recs = by_slot.get(slot) or []
            if len(recs) != 2:
                problems.append({"slot": slot, "records": len(recs)})
                continue
            save_rec, load_rec = recs[0], recs[1]
            if save_rec.get("action") != "save" or load_rec.get("action") != "load":
                problems.append({"slot": slot, "actions": [save_rec.get("action"), load_rec.get("action")]})
            if save_rec.get("sha256") != load_rec.get("sha256") or save_rec.get("size") != load_rec.get("size"):
                problems.append({"slot": slot, "pair_mismatch": [save_rec, load_rec]})
            if save_rec.get("sha256") != dsha or save_rec.get("size") != len(data):
                problems.append({"slot": slot, "disk_mismatch": [dsha, len(data)]})
            if slot in ("GameData", "SystemData") and data[:4] != b"GVAS":
                problems.append({"slot": slot, "bad_magic": data[:4].decode("latin1")})
        sum_map = {
            "GameData": ("save_profile_sha256", "save_profile_bytes"),
            "SystemData": ("save_system_sha256", "save_system_bytes"),
            "settings": ("save_settings_sha256", "save_settings_bytes"),
        }
        for slot, (sk, bk) in sum_map.items():
            if disk.get(slot) and (counters.get(sk) != disk[slot]["sha256"]
                                   or counters.get(bk) != disk[slot]["bytes"]):
                problems.append({"slot": slot, "summary_mismatch": [counters.get(sk), counters.get(bk)]})
        ok = not problems and len(saves) == 8 and len(disk) == 3
        ck.add("save_load_digests_and_files", ok,
               f"save_records={len(saves)} files={list(disk)} problems={len(problems)} "
               f"GameData={disk.get('GameData', {}).get('bytes')}B/{disk.get('GameData', {}).get('sha256', '')[:16]} "
               f"SystemData={disk.get('SystemData', {}).get('bytes')}B/{disk.get('SystemData', {}).get('sha256', '')[:16]} "
               f"settings={disk.get('settings', {}).get('bytes')}B/{disk.get('settings', {}).get('sha256', '')[:16]}",
               save_records=saves, disk=disk, problems=problems)

        # ---- 12. typed GVAS decode + roundtrip -------------------------
        detail = {}
        problems2 = []
        for slot in ("GameData", "SystemData"):
            fp = save_dir / slot_file[slot]
            rc_v, out_v, err_v = run([sys.executable, "tools/gameplay/bcs_save_codec.py",
                                      "validate", str(fp)], repo)
            rc_r, out_r, err_r = run([sys.executable, "tools/gameplay/bcs_save_codec.py",
                                      "roundtrip", str(fp)], repo)
            val = None
            try:
                val = json.loads(out_v)
            except Exception:
                val = None
            detail[slot] = {"validate_rc": rc_v, "roundtrip_rc": rc_r,
                            "class_name": (val or {}).get("class_name"),
                            "schema": (val or {}).get("schema"),
                            "values_keys": sorted(((val or {}).get("values") or {}).keys()),
                            "roundtrip_out": (out_r or err_r).strip()[-200:]}
            if rc_v != 0 or rc_r != 0 or val is None:
                problems2.append({"slot": slot, "validate_rc": rc_v, "roundtrip_rc": rc_r})
                continue
            values = val.get("values") or {}
            if values.get("SaveDataVersion") != 3:
                problems2.append({"slot": slot, "SaveDataVersion": values.get("SaveDataVersion")})
            if slot == "GameData":
                ss = (values.get("SearchState") or {}).get("fields") or {}
                want = {"bInProgress": True, "bWin": False,
                        "RemainingSearchCount": 3, "MaxSearchCount": 4,
                        "RabbitSpotName": "RabbitBarTable", "bRabbitFound": True}
                for k, v in want.items():
                    if ss.get(k) != v:
                        problems2.append({"slot": slot, "SearchState": k,
                                          "got": ss.get(k), "want": v})
                if len(ss.get("SoulAssignments") or []) != 3:
                    problems2.append({"slot": slot, "SoulAssignments": len(ss.get("SoulAssignments") or [])})
                if len(ss.get("RabbitAssignments") or []) != 8:
                    problems2.append({"slot": slot, "RabbitAssignments": len(ss.get("RabbitAssignments") or [])})
                detail[slot]["search_state"] = {
                    "keys": list(ss.keys()),
                    "soul_assignments": [((x.get("fields") or {}).get("SpotName"),
                                          (x.get("fields") or {}).get("SoulID"))
                                         for x in (ss.get("SoulAssignments") or [])],
                    "rabbit_count": len(ss.get("RabbitAssignments") or []),
                    "rabbit_assignments_sample": [
                        ((x.get("fields") or {}).get("SpotName"),
                         (x.get("fields") or {}).get("MemoID"),
                         (x.get("fields") or {}).get("bFound"))
                        for x in (ss.get("RabbitAssignments") or [])[:3]],
                    "rabbit_spot_name": ss.get("RabbitSpotName"),
                    "rabbit_found": ss.get("bRabbitFound"),
                    "remaining": ss.get("RemainingSearchCount"),
                    "max": ss.get("MaxSearchCount"),
                }
                detail[slot]["unlocked_drink_ids"] = values.get("UnlockedDrinkIDs")
                detail[slot]["coins"] = values.get("Coins")
                detail[slot]["acquired_soul_counts"] = values.get("AcquiredSoulCounts")
            else:
                if values.get("CultureName") != "en-US":
                    problems2.append({"slot": slot, "CultureName": values.get("CultureName")})
        ok = not problems2 and detail.get("GameData", {}).get("class_name") == "/Script/Bacchus.BCS_SaveGame" \
            and detail.get("SystemData", {}).get("class_name") == "/Script/Bacchus.BCS_SystemSaveGame"
        ck.add("save_gvas_decode_roundtrip", ok,
               f"GameData_schema={detail.get('GameData', {}).get('schema')} "
               f"SystemData_schema={detail.get('SystemData', {}).get('schema')} "
               f"problems={len(problems2)}",
               decode_detail=detail, problems=problems2)
    except Exception as exc:  # noqa: BLE001
        ck.add("save_load_digests_and_files", False, f"error: {exc}")

    # ---- 13. committed trace / golden freshness -------------------------
    try:
        committed_p = repo / COMMITTED_TRACE_REL
        cbytes = committed_p.read_bytes()
        csha = sha256_bytes(cbytes)
        crecords = [json.loads(l) for l in cbytes.decode("utf-8").splitlines() if l.strip()]
        golden = load_json(repo / GOLDEN_REL)
        diffs = []
        if trace_records is not None and len(crecords) == len(trace_records):
            for i, (a, b) in enumerate(zip(crecords, trace_records)):
                if a != b:
                    changed = sorted(set(a.keys()) | set(b.keys()))
                    field_diff = {k: {"committed": a.get(k), "fresh": b.get(k)}
                                  for k in changed if a.get(k) != b.get(k)}
                    diffs.append({"record_1based": i + 1, "type": a.get("type"),
                                  "fields": field_diff})
        else:
            diffs.append({"kind": "length_mismatch",
                          "committed": len(crecords),
                          "fresh": None if trace_records is None else len(trace_records)})
        # credentials: only pure diff = non-save records identical
        non_save_identical = all(d.get("type") in ("save", "summary") for d in diffs)
        golden_pin = golden.get("trace_sha256")
        golden_bytes = golden.get("trace_bytes")
        # Primary check: the tool documented for this golden (docs/parity_playthrough.md:223)
        rc_t, out_t, err_t = run([sys.executable, "tools/parity/p20_trace_tool.py",
                                  "check-golden", "--trace", str(trace_p),
                                  "--golden", str(repo / GOLDEN_REL), "--json"], repo)
        trace_tool = None
        try:
            trace_tool = json.loads(out_t)
            if not isinstance(trace_tool, dict):
                trace_tool = None
        except Exception:
            trace_tool = None
        tt_errors = list((trace_tool or {}).get("errors") or [])
        # Secondary: a31 acceptance check-golden needs an acceptance-schema golden
        # (dg-p20-acceptance-golden-v1); the committed p20_trace_golden.json is
        # dg-p20-trace-golden-v1, so also test the baseline embedded in the
        # committed a31 evidence record if present.
        rc, out, err = run([sys.executable, "tools/parity/p20_agent31_acceptance.py",
                            "check-golden", "--trace", str(trace_p),
                            "--golden", str(repo / GOLDEN_REL), "--json"], repo)
        a31 = None
        try:
            a31 = json.loads(out)
        except Exception:
            a31 = None
        a31_failed = []
        if isinstance(a31, dict):
            for k, v in a31.items():
                if isinstance(v, list):
                    for item in v:
                        if isinstance(item, dict) and item.get("ok") is False:
                            a31_failed.append({kk: item.get(kk) for kk in
                                               ("id", "detail", "expected", "actual")
                                               if kk in item})
                elif isinstance(v, dict) and v.get("ok") is False:
                    a31_failed.append({"id": k, "detail": str(v)[:200]})
        rc_b = None
        a31_baseline_failed = []
        a31_baseline_n = None
        ev_p = repo / "analysis/parity/p20_agent31_full_run_acceptance.json"
        if ev_p.exists():
            import tempfile
            try:
                ev = load_json(ev_p)
                base = ev.get("baseline")
                if isinstance(base, dict) and base.get("schema") == "dg-p20-acceptance-golden-v1":
                    with tempfile.TemporaryDirectory() as td:
                        gp = Path(td) / "baseline.json"
                        gp.write_text(json.dumps(base), encoding="utf-8")
                        rc_b, out_b, err_b = run(
                            [sys.executable, "tools/parity/p20_agent31_acceptance.py",
                             "check-golden", "--trace", str(trace_p),
                             "--golden", str(gp), "--json"], repo)
                    try:
                        bj = json.loads(out_b)
                        bchecks = bj.get("checks") or []
                        a31_baseline_n = len(bchecks)
                        for item in bchecks:
                            if isinstance(item, dict) and item.get("ok") is False:
                                a31_baseline_failed.append(
                                    {"id": item.get("id"), "detail": item.get("detail")})
                    except Exception:
                        a31_baseline_failed.append({"id": "parse_error",
                                                    "detail": (out_b or err_b)[:300]})
            except Exception as exc:  # noqa: BLE001
                a31_baseline_failed.append({"id": "evidence_read_error", "detail": str(exc)})
        ok = (csha == facts.get("fresh_trace_sha256") and rc_t == 0 and not tt_errors
              and not diffs and rc == 0)
        saved_golden = golden.get("save_load") or {}
        golden_pins = sorted({m for m in ("7a3a1ba2", "5752")
                              if m in json.dumps(golden)})
        ck.add("committed_golden_freshness", ok,
               f"fresh_sha256={facts.get('fresh_trace_sha256')} committed_trace_sha256={csha} "
               f"golden_pin={golden_pin} golden_bytes={golden_bytes} "
               f"records={len(crecords)} differing_records={[d.get('record_1based') for d in diffs]} "
               f"trace_tool_rc={rc_t} trace_tool_errors={len(tt_errors)} "
               f"a31_check_golden_rc={rc} a31_failed={len(a31_failed)} "
               f"a31_embedded_baseline_rc={rc_b} a31_embedded_failed="
               f"{[f.get('id') for f in a31_baseline_failed]}",
               fresh_sha256=facts.get("fresh_trace_sha256"),
               fresh_bytes=facts.get("fresh_trace_bytes"),
               committed_sha256=csha, committed_bytes=len(cbytes),
               golden_trace_sha256=golden_pin, golden_trace_bytes=golden_bytes,
               differing_records=diffs, non_save_records_identical=non_save_identical,
               trace_tool_rc=rc_t, trace_tool_errors=tt_errors[:10],
               a31_rc=rc, a31_failed=a31_failed[:10],
               a31_embedded_baseline_rc=rc_b,
               a31_embedded_baseline_checks=a31_baseline_n,
               a31_embedded_baseline_failed=a31_baseline_failed[:10],
               golden_save_load=saved_golden,
               golden_stale_markers=golden_pins,
               note=("committed p20 golden + committed trace + a31 evidence pin the pre-ed674676 "
                     "GameData.sav (5752 B 7a3a1ba2); fresh deterministic trace is 3dc12fa8 with "
                     "4623 B 7d65aa32; only 2 GameData save records + final summary differ. "
                     "p20_trace_tool check-golden documents this golden (docs/parity_playthrough.md); "
                     "a31 check-golden rejects it on schema (expects dg-p20-acceptance-golden-v1) and "
                     "its embedded baseline fails trace_sha256 + save_load_pairs on the fresh trace"))
    except Exception as exc:  # noqa: BLE001
        ck.add("committed_golden_freshness", False, f"error: {exc}")

    # ---- 14. boot inputs + bundle_v2 story/audio entries -----------------
    try:
        bm = load_json(repo / BUNDLE_V2_REL)
        bmap = {e["path"]: e for e in bm.get("entries") or []}
        problems = []
        boot_files = {}
        for rel, (want_sha, want_size) in BOOT_PINS.items():
            p = repo / rel
            if not p.exists():
                problems.append({"missing": rel})
                continue
            b = p.read_bytes()
            got = sha256_bytes(b)
            boot_files[rel] = {"bytes": len(b), "sha256": got}
            if got != want_sha or len(b) != want_size:
                problems.append({"pin_mismatch": rel, "got_sha": got, "got_bytes": len(b)})
        boot_slice = (repo / BOOT_SLICE_REL).read_text(encoding="utf-8") \
            if (repo / BOOT_SLICE_REL).exists() else ""
        missing_refs = [rel for rel in BOOT_PINS if Path(rel).name not in boot_slice]
        if missing_refs:
            problems.append({"boot_slice_missing_refs": missing_refs})
        bundle_has_boot = [rel for rel in BOOT_PINS if rel in bmap]
        if bundle_has_boot:
            problems.append({"boot_files_wrongly_in_bundle_manifest": bundle_has_boot})
        story_entry = bmap.get("data/story/scripts")
        index_entry = bmap.get("data/story/index")
        audio_entry = bmap.get("data/config/audio_cues")
        tree_bundle_sha = sha256_file(repo / BUNDLE_REL)
        tree_index_sha = sha256_file(repo / INDEX_REL)
        if not story_entry or story_entry.get("sha256") != tree_bundle_sha \
                or story_entry.get("raw_size") != (repo / BUNDLE_REL).stat().st_size:
            problems.append({"bundle_story_scripts_mismatch":
                             (story_entry or {}).get("sha256")})
        if not index_entry or index_entry.get("sha256") != tree_index_sha:
            problems.append({"bundle_story_index_mismatch":
                             (index_entry or {}).get("sha256")})
        if not audio_entry or not audio_entry.get("raw_size"):
            problems.append({"bundle_audio_cues_missing": True})
        ok = not problems
        ck.add("boot_inputs_and_bundle_entries", ok,
               f"boot_pins={len(boot_files)}/3 problems={len(problems)} "
               f"bundle_entries={len(bmap)} bundle_story_scripts_sha={(story_entry or {}).get('sha256')} "
               f"bundle_story_index_sha={(index_entry or {}).get('sha256')} "
               f"bundle_audio_cues_sha={(audio_entry or {}).get('sha256')}",
               boot_files=boot_files, problems=problems,
               bundle_story_scripts=story_entry, bundle_story_index=index_entry,
               bundle_audio_cues=audio_entry,
               note="3 boot inputs are /app0 extras staged outside bundle_v2; see final_package_staging")
    except Exception as exc:  # noqa: BLE001
        ck.add("boot_inputs_and_bundle_entries", False, f"error: {exc}")

    # ---- 15. final package staging (optional extracted /app0) -----------
    if args.final_pkg_root:
        try:
            root = Path(args.final_pkg_root).resolve()
            problems = []
            for rel, (want_sha, want_size) in BOOT_PINS.items():
                p = root / rel
                if not p.exists():
                    problems.append({"missing_boot": rel})
                elif sha256_bytes(p.read_bytes()) != want_sha:
                    problems.append({"boot_sha_mismatch": rel})
            man_paths = [root / "movies/prepared_movies_manifest.json",
                         root / "assets/prepared_movies_manifest.json",
                         root / "analysis/video/prepared_movies_manifest.json"]
            man_shas = []
            for p in man_paths:
                if not p.exists():
                    problems.append({"missing_manifest": str(p.relative_to(root))})
                else:
                    man_shas.append(sha256_file(p))
            manifest = None
            if man_shas and len(set(man_shas)) == 1:
                manifest = load_json(man_paths[0])
                summ = manifest.get("summary") or {}
                if manifest.get("policy") != "uniform720":
                    problems.append({"manifest_policy": manifest.get("policy")})
                if summ.get("output_bytes") != UNIFORM720_OUTPUT_BYTES:
                    problems.append({"manifest_output_bytes": summ.get("output_bytes")})
                if summ.get("pack_digest_sha256") != UNIFORM720_PACK_DIGEST:
                    problems.append({"manifest_pack_digest": summ.get("pack_digest_sha256")})
                if summ.get("passed") != 85 or summ.get("outputs") != 85:
                    problems.append({"manifest_passed": summ.get("passed")})
            elif man_shas:
                problems.append({"manifest_copies_differ": man_shas})
            os_p = root / "data/story/scripts"
            if not os_p.exists() or sha256_file(os_p) != sha256_file(repo / BUNDLE_REL):
                problems.append({"staged_story_scripts_mismatch": True})
            ck.add("final_package_staging", not problems,
                   f"root={root} problems={problems} manifest_copies_sha={sorted(set(man_shas))}",
                   manifest_copies_sha256=man_shas, problems=problems)
        except Exception as exc:  # noqa: BLE001
            ck.add("final_package_staging", False, f"error: {exc}")
    else:
        ck.pending("final_package_staging",
                   "no extracted final single-file v2.1 /app0 supplied (final PKG not published at "
                   "audit time); interim 6c411665 is TEST-only/318 extras missing 3 boot inputs; "
                   "a30 candidate 79f913b4 (2,784,821,248 B) not uploaded and metadata incomplete")

    # ---- 16. ELF shader-dir check ---------------------------------------
    if args.elf:
        try:
            data = Path(args.elf).read_bytes()
            esha = sha256_bytes(data)
            bad = b"C:/Program Files/Git/app0/assets/shaders" in data
            good = b"/app0/assets/shaders" in data
            ok = good and not bad
            ck.add("elf_shader_dir_default", ok,
                   f"elf={args.elf} bytes={len(data)} sha256={esha} "
                   f"bad_msys_path={bad} good_app0_path={good}",
                   elf_sha256=esha, bytes=len(data),
                   bad_msys_path=bad, good_app0_path=good,
                   bad_occurrences=data.count(b"C:/Program Files/Git"),
                   c_drive_strings=data.count(b"C:/"),
                   good_occurrences=data.count(b"/app0/assets/shaders"))
        except Exception as exc:  # noqa: BLE001
            ck.add("elf_shader_dir_default", False, f"error: {exc}")
    else:
        ck.pending("elf_shader_dir_default",
                   "final ELF not supplied locally for byte scan; source scripts pass "
                   "-DDG_PS4_SHADER_DIR=/app0/assets/shaders under bash on Windows without MSYS "
                   "path-conversion guards (scripts/ps4/ci/gnm_prepare.sh:131, "
                   "scripts/ps4/ci/build-ps4-gnm.sh:404); cross-agent a45 (00:06Z) reports ELF "
                   "be81fbd2/d6942f9a embed host-mangled C:/Program Files/Git/app0/assets/shaders "
                   "and a corrected rebuild F5F288ED...")

    counts = ck.counts()
    verdict = "RELEASE_READY" if counts["FAIL"] == 0 and counts["PENDING"] == 0 else "BLOCKED"
    result = {
        "schema": SCHEMA,
        "tool": "tools/qa/p95_agent8_av_save_verifier.py",
        "candidate_repo_root": str(repo),
        "trace": str(trace_p),
        "save_dir": str(save_dir),
        "counts": counts,
        "verdict": verdict,
        "checks": ck.items,
        "facts": facts,
    }
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        for item in ck.items:
            print(f"[{item['status']}] {item['id']}: {item['detail']}")
        print(f"counts={counts} verdict={verdict}")
    return 0 if verdict == "RELEASE_READY" else 2


if __name__ == "__main__":
    sys.exit(main())
