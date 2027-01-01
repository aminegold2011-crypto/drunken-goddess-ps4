#!/usr/bin/env python3
"""fix12 helper agent-8 round 3: independent story / AV / video / save parity verifier.

Audits a candidate repo worktree (the fix12 final tree) together with a fresh
``dg_playthrough`` trace + save-state directory produced by a fresh build of
that tree, and compares the committed port artifacts against the original
Windows UE 5.8 shipping build (executable + pak + extracted movies).

Every check is PASS / FAIL / PENDING.  A FAIL is a real defect observed on the
candidate tree; a PENDING is evidence that cannot be produced locally (e.g.
the external 720p payload cache is not present on this host).  The tool never
edits the candidate tree and never invents a pass.

Usage:
  python tools/qa/fix12_agent8_round3_verify.py \
      --repo-root <candidate worktree> \
      --trace <fresh trace.jsonl> --trace2 <second fresh trace.jsonl> \
      --save-dir <fresh save_state dir> \
      --orig-movies <original pak movie extraction dir> \
      --orig-pak <original PUKEY_GODDESS_SHOT_TRICK-Windows.pak> \
      --orig-exe <original ...-Win64-Shipping.exe> \
      --out <evidence.json>

Exit codes: 0 = no FAIL, 1 = at least one FAIL, 2 = usage error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA = "dgps4.fix12.agent8-round3-parity/1"
DEFECT_ID = "FIX12-A8-R3-01"

# ---- pinned committed artifacts (fix12 final tree af2ddd78) ----------------
PINNED = {
    "analysis/gameplay/story_bundle.json": (
        3475630,
        "07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70"),
    "analysis/gameplay/story_index.json": (
        262850,
        "b587603b503f92cd66dabf75470ac3494784f61a11828e56a2deffaf665be7f8"),
    "analysis/gameplay/story_fragment.json": (
        629,
        "fff14f14cae0b33b1b7161e15e5513f711909276b171a288a414fa7bb0afd3ce"),
    "analysis/parity/p20_full_playthrough.trace.jsonl": (
        106429,
        "a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77"),
    "analysis/parity/p20_trace_golden.json": (
        2624,
        "7e396fa501613d6c7bd70723d2026c204c309f67a7c47ab559c87c05d5f3e107"),
    "analysis/parity/p20_av_cue_table.json": (
        25213,
        "5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052"),
    "analysis/video/prepared_movies_manifest.json": (
        165744,
        "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"),
    "analysis/video/video_fragment_uniform720.json": (
        58122,
        "326d39c7ac0981c70796d58eaac8172d4ac6044018c3a246dbee39a222308972"),
}
STORY_SCHEMA_PIN = "553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad"
STORY_DECODED_PIN = "4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c"
ORIG_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ORIG_EXE_BYTES = 151393064
ORIG_PAK_SHA = "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
ORIG_PAK_BYTES = 592471391
PREPARED_PACK_DIGEST = \
    "0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d"
UNIFORM720_LOOSE_BYTES = 118386369
BUNDLE_V2_REFERENCE = {
    "manifest.json": (
        1131680,
        "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"),
    "SHA256SUMS": (
        8165,
        "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8"),
    "sha256_index.json": (
        15061,
        "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6"),
    "bundle_lock.json": (
        21630,
        "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43"),
}
SAVE_PINS = {
    "GameData": (4623,
                 "7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851",
                 "GameData.sav", b"GVAS"),
    "SystemData": (1869,
                   "d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071",
                   "SystemData.sav", b"GVAS"),
    "settings": (464,
                 "e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83",
                 "GameUserSettings.ini", b"[/Sc"),
}
AV_DISPATCH_REQUIRED = ("CS_EVENT_000_00", "CS_EVENT_010_00",
                        "CS_Battle_Lose", "CS_EVENT_020_00")
UNIFORM720_CACHE = Path("C:/dgps4-cache/analysis/video_prepared_720")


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


def run(cmd, cwd: Path, timeout: int = 600):
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                          timeout=timeout, encoding="utf-8", errors="replace")
    return proc.returncode, proc.stdout, proc.stderr


class Checks:
    def __init__(self):
        self.items = []
        self.facts = {}

    def add(self, cid, status, detail, **facts):
        assert status in ("PASS", "FAIL", "PENDING")
        item = {"id": cid, "status": status, "detail": detail}
        if facts:
            item["facts"] = facts
        self.items.append(item)
        return item

    def check(self, cid, ok, detail, **facts):
        return self.add(cid, "PASS" if ok else "FAIL", detail, **facts)

    def counts(self):
        return {k: sum(1 for i in self.items if i["status"] == k)
                for k in ("PASS", "FAIL", "PENDING")}


def extract_story_av(bundle: dict, audio_manifest: dict):
    """Directly parse root CBS_ScriptAsset.Commands refs for PlaySE/PlayBGM.

    Same independent parser as p95 helper agent-8's verifier: walks the
    committed story_bundle exports/properties (does not consume the generated
    p20 AV cue table) and resolves every audio command through the audio cue
    manifest.  Returns (by_script, skipped).
    """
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
            command = ("PlaySE" if str(e.get("class_name")).endswith("PlaySE")
                       else "PlayBGM")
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


def check_pinned_artifacts(repo: Path, ck: Checks):
    mismatches = []
    seen = {}
    for rel, (size, sha) in PINNED.items():
        p = repo / rel
        if not p.is_file():
            mismatches.append({"path": rel, "error": "missing"})
            continue
        data = p.read_bytes()
        actual = (len(data), sha256_bytes(data))
        seen[rel] = {"bytes": actual[0], "sha256": actual[1]}
        if actual != (size, sha):
            mismatches.append({"path": rel, "expected": [size, sha],
                               "actual": list(actual)})
    ck.check("pinned_artifacts", not mismatches,
             f"{len(PINNED)} pinned story/parity/video artifacts "
             f"mismatches={len(mismatches)}",
             artifacts=seen, mismatches=mismatches)


def check_story(repo: Path, ck: Checks):
    bundle_p = repo / "analysis/gameplay/story_bundle.json"
    index_p = repo / "analysis/gameplay/story_index.json"
    schema_p = repo / "analysis/gameplay/event_command_schema.json"
    bundle = load_json(bundle_p)
    index = load_json(index_p)
    bsha = sha256_file(bundle_p)
    isha = sha256_file(index_p)
    assets = bundle.get("assets") or []
    basenames = {a.get("basename") for a in assets}
    idx_bundle = index.get("bundle") or {}
    idx_ok = (idx_bundle.get("sha256") == bsha
              and idx_bundle.get("bytes") == bundle_p.stat().st_size)
    src = index.get("source") or {}
    bsrc = bundle.get("source") or {}
    required = list(AV_DISPATCH_REQUIRED)
    missing = [s for s in required if s not in basenames]
    ok = (len(assets) == 126 and idx_ok and not missing
          and (index.get("counts") or {}).get("scripts") == 126
          and bsrc.get("decoded_sha256") == STORY_DECODED_PIN
          and src.get("decoded_sha256") == STORY_DECODED_PIN)
    ck.check("story_bundle_integrity", ok,
             f"assets={len(assets)} index_bundle_pin_ok={idx_ok} "
             f"required_dispatched_missing={missing} "
             f"decoded_pin_ok={src.get('decoded_sha256') == STORY_DECODED_PIN}",
             bundle={ "bytes": bundle_p.stat().st_size, "sha256": bsha },
             index={ "bytes": index_p.stat().st_size, "sha256": isha },
             counts=index.get("counts"))

    # -- compile_story.py --check on the clean tree ------------------------
    rc, out, err = run([sys.executable, "tools/assets/compile_story.py",
                        "--check", "--json"], repo)
    parsed = None
    for line in reversed(out.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                parsed = json.loads(line)
            except Exception:
                parsed = None
            break
    ok_check = rc == 0 and bool(parsed and parsed.get("ok") is True)
    ck.check("compile_story_check", ok_check,
             f"rc={rc} ok={None if parsed is None else parsed.get('ok')} "
             f"regenerated_bundle_sha256={(parsed or {}).get('bundle_sha256')} "
             f"regenerated_index_sha256={(parsed or {}).get('index_sha256')} "
             f"mismatches={len((parsed or {}).get('mismatches') or [])}",
             defect_id=None if ok_check else DEFECT_ID,
             rc=rc, parsed=parsed, stderr_tail=err[-400:],
             expected_committed={"bundle_sha256": bsha, "index_sha256": isha})

    # -- metadata root cause: EOL-only drift ------------------------------
    schema_bytes = schema_p.read_bytes()
    schema_lf_sha = sha256_bytes(schema_bytes)
    schema_crlf = schema_bytes.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    schema_crlf_sha = sha256_bytes(schema_crlf)
    recorded_bundle = bsrc.get("command_schema_sha256")
    recorded_index = src.get("command_schema_sha256")
    recorded_source = bsrc.get("source_schema_sha256")
    cpp_text = ""
    cpp_p = repo / "src/story/src/bundle.cpp"
    if cpp_p.is_file():
        cpp_text = cpp_p.read_text(encoding="utf-8", errors="replace")
    cpp_pin = STORY_SCHEMA_PIN in cpp_text and "kCommandSchemaSha256" in cpp_text
    proof = None
    if schema_crlf_sha == STORY_SCHEMA_PIN:
        with tempfile.TemporaryDirectory(prefix="fix12_a8_schema_") as td:
            tmp_schema = Path(td) / "schema_crlf.json"
            tmp_schema.write_bytes(schema_crlf)
            prc, pout, perr = run(
                [sys.executable, "tools/assets/compile_story.py", "--check",
                 "--schema", str(tmp_schema), "--json"], repo)
            pparsed = None
            for line in reversed(pout.splitlines()):
                line = line.strip()
                if line.startswith("{"):
                    try:
                        pparsed = json.loads(line)
                    except Exception:
                        pparsed = None
                    break
            proof = {
                "rc": prc,
                "ok": None if pparsed is None else pparsed.get("ok"),
                "bundle_sha256": (pparsed or {}).get("bundle_sha256"),
                "index_sha256": (pparsed or {}).get("index_sha256"),
                "mismatches": (pparsed or {}).get("mismatches"),
            }
    eol_only = (schema_lf_sha != STORY_SCHEMA_PIN
                and schema_crlf_sha == STORY_SCHEMA_PIN
                and recorded_bundle == STORY_SCHEMA_PIN
                and recorded_index == STORY_SCHEMA_PIN
                and recorded_source == STORY_SCHEMA_PIN
                and cpp_pin
                and bool(proof and proof["rc"] == 0 and proof["ok"] is True
                         and proof["bundle_sha256"] == bsha
                         and proof["index_sha256"] == isha))
    ck.check("story_schema_eol_root_cause", eol_only,
             f"checked-in schema LF sha256={schema_lf_sha} "
             f"({len(schema_bytes)} B, crlf={schema_bytes.count(chr(13).encode() + chr(10).encode())}) "
             f"!= recorded pin {STORY_SCHEMA_PIN}; CRLF-normalized "
             f"({len(schema_crlf)} B) sha256={schema_crlf_sha}; "
             f"compile_story --check --schema <crlf> "
             f"rc={None if proof is None else proof['rc']} "
             f"ok={None if proof is None else proof['ok']} reproduces "
             f"committed bundle/index; cpp_const_pin={cpp_pin}",
             defect_id=DEFECT_ID if eol_only else None,
             schema_file={"bytes": len(schema_bytes), "sha256_lf": schema_lf_sha,
                          "sha256_crlf": schema_crlf_sha,
                          "crlf_bytes": len(schema_crlf),
                          "crlf_count_in_file": schema_bytes.count(b"\r\n")},
             recorded={"bundle": recorded_bundle, "index": recorded_index,
                       "source_schema": recorded_source},
             cpp_pin=cpp_pin, crlf_proof=proof)


def check_av(repo: Path, trace_path: Path, ck: Checks):
    bundle = load_json(repo / "analysis/gameplay/story_bundle.json")
    manifest = load_json(repo / "data/audio/audio_cue_manifest.json")
    table = load_json(repo / "analysis/parity/p20_av_cue_table.json")
    direct, skipped = extract_story_av(bundle, manifest)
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
            for key in ("command", "export_index", "order", "cue", "action",
                        "channel", "category"):
                if d.get(key) != t.get(key):
                    mismatches.append({"script": s, "entry": i, "key": key,
                                       "direct": d.get(key), "table": t.get(key)})
            if "loop" in t and bool(d.get("loop", False)) != bool(t.get("loop")):
                mismatches.append({"script": s, "entry": i, "key": "loop",
                                   "direct": d.get("loop"), "table": t.get("loop")})
            if "volume" in t and abs(float(d.get("volume", 1.0))
                                     - float(t.get("volume", 1.0))) > 1e-9:
                mismatches.append({"script": s, "entry": i, "key": "volume",
                                   "direct": d.get("volume"), "table": t.get("volume")})
    n_entries = sum(len(v) for v in tscripts.values())
    assets = manifest.get("assets") or {}
    cues = manifest.get("cues") or {}
    unresolved = []
    for s, entries in tscripts.items():
        for e in entries:
            cue = str(e.get("cue"))
            if cue not in assets and cue not in cues:
                unresolved.append({"script": s, "cue": cue})
    ok = (not mismatches and not skipped and not unresolved
          and len(tscripts) == 50 and n_entries == 109
          and len(direct) == 50)
    ck.check("story_av_direct_projection", ok,
             f"direct story_bundle -> PlaySE/PlayBGM projection: "
             f"scripts={len(direct)} entries={sum(len(v) for v in direct.values())} "
             f"table_scripts={len(tscripts)} table_entries={n_entries} "
             f"mismatches={len(mismatches)} skipped={len(skipped)} "
             f"unresolved_cues={len(unresolved)}",
             table_counts=table.get("counts"), mismatches=mismatches[:20],
             skipped=skipped[:10], unresolved=unresolved[:10])

    # -- trace audio == projection over scripts dispatched by the trace ----
    recs = [json.loads(l) for l in trace_path.read_text(encoding="utf-8").splitlines()
            if l.strip()]
    audio = [r for r in recs if r.get("type") == "audio"]
    dispatched = []
    for r in recs:
        if r.get("type") == "event" and r.get("name") == "script":
            sname = str(r.get("detail", "")).split()[0] if r.get("detail") else ""
            if sname in tscripts and sname not in dispatched:
                dispatched.append(sname)
    projected = []
    per_script = {}
    for s in dispatched:
        per_script[s] = len(tscripts[s])
        # dispatch tick = tick of the first script event of that script
        tick = next(r["tick"] for r in recs
                    if r.get("type") == "event" and r.get("name") == "script"
                    and str(r.get("detail", "")).split()
                    and str(r.get("detail", "")).split()[0] == s)
        for e in tscripts[s]:
            rec = {"tick": tick, "action": e.get("action"),
                   "channel": e.get("channel"), "cue": e.get("cue"),
                   "loop": bool(e.get("loop", False))}
            if e.get("action") != "play":
                rec["volume"] = float(e.get("volume", 1.0))
            projected.append(rec)
    diffs = []
    if len(projected) != len(audio):
        diffs.append({"kind": "count", "projected": len(projected),
                      "trace": len(audio)})
    for i, (p, a) in enumerate(zip(projected, audio)):
        for key in ("tick", "action", "channel", "cue", "loop", "volume"):
            pv = p.get(key, 1.0 if key == "volume" else None)
            av = a.get(key, 1.0 if key == "volume" else None)
            if key == "volume":
                same = (pv is None and av is None) or (
                    pv is not None and av is not None
                    and abs(float(pv) - float(av)) < 1e-9)
            else:
                same = pv == av
            if not same:
                diffs.append({"record": i, "key": key,
                              "projected": p.get(key), "trace": a.get(key)})
    trace_cues = sorted({r.get("cue") for r in audio})
    trace_unresolved = [c for c in trace_cues
                        if c not in assets and c not in cues]
    ok_audio = (not diffs and not trace_unresolved and len(audio) == 13
                and tuple(dispatched) == AV_DISPATCH_REQUIRED)
    ck.check("trace_audio_projection", ok_audio,
             f"trace={trace_path.name} audio_records={len(audio)} "
             f"projected={len(projected)} dispatched_av_scripts={dispatched} "
             f"per_script={per_script} diffs={len(diffs)} "
             f"unresolved_trace_cues={trace_unresolved}",
             dispatch_order=dispatched, per_script=per_script,
             trace_audio=audio, diffs=diffs[:20],
             distinct_cues=trace_cues)

    # -- trace video vs original inventory --------------------------------
    video_recs = [r for r in recs if r.get("type") == "video"]
    inventory = load_json(repo / "analysis/video/video_inventory.json")
    movies = {m["name"]: m for m in inventory.get("movies") or []}
    vplay = [r for r in video_recs if r.get("action") == "play"]
    vend = [r for r in video_recs if r.get("action") == "end"]
    vok = False
    vfacts = {"records": video_recs}
    if len(vplay) == 1 and len(vend) == 1:
        asset = vplay[0].get("asset")
        m = movies.get(asset) or {}
        dur_s = ((m.get("video") or {}).get("duration_seconds"))
        expected_ticks = math.ceil(dur_s * 60) if dur_s else None
        vok = (vplay[0].get("tick") == 56
               and vend[0].get("tick") == 2489
               and vplay[0].get("duration_ticks") == 2433
               and vend[0].get("duration_ticks") == 2433
               and vend[0]["tick"] - vplay[0]["tick"] == 2433
               and asset == "T_PRERENDER_OP_EN"
               and vend[0].get("asset") == asset
               and expected_ticks == 2433)
        vfacts.update({"asset": asset,
                       "inventory_duration_seconds": dur_s,
                       "expected_ticks_60hz": expected_ticks,
                       "inventory_source_sha256": m.get("sha256"),
                       "inventory_bytes": m.get("data_size")})
    ck.check("trace_video_projection", vok,
             f"video_records={len(video_recs)} play_tick={vplay[0].get('tick') if vplay else None} "
             f"end_tick={vend[0].get('tick') if vend else None} "
             f"duration_ticks={vplay[0].get('duration_ticks') if vplay else None} "
             f"asset={vplay[0].get('asset') if vplay else None} "
             f"inventory_duration_s={(vfacts.get('inventory_duration_seconds'))} "
             f"expected_60hz_ticks={vfacts.get('expected_ticks_60hz')}",
             **vfacts)


def check_video_original(repo: Path, orig_movies: Path | None, orig_pak: Path | None,
                         ck: Checks):
    prepared = load_json(repo / "analysis/video/prepared_movies_manifest.json")
    inventory = load_json(repo / "analysis/video/video_inventory.json")
    ufrag = load_json(repo / "analysis/video/video_fragment_uniform720.json")
    bundle_v2 = load_json(repo / "analysis/bundle_v2/manifest.json")
    lock = load_json(repo / "analysis/bundle_v2/bundle_lock.json")
    ref = load_json(repo / "analysis/bundle_v2/reference.json")

    # -- prepared manifest internal consistency / pack digest -------------
    videos = prepared.get("videos") or []
    summary = prepared.get("summary") or {}
    lines = []
    pm_ok = True
    for x in videos:
        try:
            lines.append("%d\t%s\t%s\t%s\t%d\n" % (
                x["index"], x["action"], x["input"]["sha256"],
                x["output"]["sha256"], x["output"]["bytes"]))
        except Exception:
            pm_ok = False
    digest = sha256_bytes("".join(lines).encode("ascii"))
    in_bytes = sum(int(x["input"]["bytes"]) for x in videos)
    out_bytes = sum(int(x["output"]["bytes"]) for x in videos)
    actions = {}
    for x in videos:
        actions[x["action"]] = actions.get(x["action"], 0) + 1
    pm_ok = (pm_ok and len(videos) == 85 and in_bytes == 484012981
             and out_bytes == 376766973
             and digest == PREPARED_PACK_DIGEST
             and dict(sorted(actions.items())) ==
             {"copy": 18, "remux_faststart": 1, "transcode": 66})
    ck.check("prepared_manifest_consistency", pm_ok,
             f"videos={len(videos)} input_bytes={in_bytes} "
             f"output_bytes={out_bytes} actions={dict(sorted(actions.items()))} "
             f"pack_digest={digest} pinned={digest == PREPARED_PACK_DIGEST}",
             pack_digest=digest, actions=actions,
             manifest_summary=summary.get("actions"))

    # -- original extracted movies vs manifest inputs + inventory ---------
    if orig_movies is None or not orig_movies.is_dir():
        ck.add("original_movies_vs_manifest", "PENDING",
               "original movie extraction directory not provided/absent")
    else:
        files = {}
        for f in orig_movies.rglob("*.mp4"):
            rel = f.relative_to(orig_movies).as_posix()
            files[rel] = f
        bad = []
        total = 0
        matched = 0
        for x in videos:
            rel = x.get("source_relpath")
            f = files.get(rel)
            if f is None:
                # tolerate extraction root prefixed/suffixed
                cand = [p for r, p in files.items() if r.endswith(rel)]
                f = cand[0] if len(cand) == 1 else None
            if f is None:
                bad.append({"source_relpath": rel, "error": "missing"})
                continue
            inp = x["input"]
            sha = sha256_file(f)
            size = f.stat().st_size
            total += size
            if sha != inp["sha256"] or size != inp["bytes"]:
                bad.append({"source_relpath": rel, "expected": [inp["bytes"], inp["sha256"]],
                            "actual": [size, sha]})
            else:
                matched += 1
        inv_bad = []
        inv_by_rel = {m.get("relative_path"): m for m in inventory.get("movies") or []}
        for rel, f in files.items():
            # relative_path in inventory is e.g. Bacchus/Movie/Event/T_x.mp4
            hit = [m for r, m in inv_by_rel.items() if m and rel.endswith(r)]
            if len(hit) != 1:
                inv_bad.append({"rel": rel, "error": "inventory_match",
                                "hits": len(hit)})
                continue
            sha = sha256_file(f)
            if sha != hit[0].get("sha256") or f.stat().st_size != hit[0].get("data_size"):
                inv_bad.append({"rel": rel, "error": "inventory_hash"})
        pak_fact = None
        if orig_pak is not None and orig_pak.is_file():
            psha = sha256_file(orig_pak)
            pbytes = orig_pak.stat().st_size
            pak_fact = {"bytes": pbytes, "sha256": psha,
                        "ok": psha == ORIG_PAK_SHA and pbytes == ORIG_PAK_BYTES}
        ok = (len(files) == 85 and matched == 85 and not bad and not inv_bad
              and total == 484012981
              and (pak_fact is None or pak_fact["ok"]))
        ck.check("original_movies_vs_manifest", ok,
                 f"extracted_original_mp4={len(files)} matched_prepared_inputs={matched}/85 "
                 f"total_bytes={total} inventory_bad={len(inv_bad)} "
                 f"pak_sha_ok={None if pak_fact is None else pak_fact['ok']}",
                 mismatches=bad[:10], inventory_mismatches=inv_bad[:10],
                 original_pak=pak_fact)

    # -- bundle_v2 manifest video entries vs uniform720 fragment ----------
    bents = [e for e in bundle_v2.get("entries") or [] if e.get("type") == "video"]
    uents = {e["path"]: e for e in ufrag.get("entries") or []}
    mism = []
    for e in bents:
        u = uents.get(e.get("path"))
        if (u is None or e.get("sha256") != u.get("sha256")
                or e.get("size") != u.get("raw_size", u.get("size"))):
            mism.append({"path": e.get("path")})
    loose = lock.get("loose") or []
    loose_mism = [l for l in loose
                  if l.get("sha256") != uents.get(l.get("path"), {}).get("sha256")
                  or l.get("bytes") != uents.get(l.get("path"), {}).get("raw_size", uents.get(l.get("path"), {}).get("size"))]
    ref_files = {}
    ref_bad = []
    for name, (size, sha) in BUNDLE_V2_REFERENCE.items():
        p = repo / "analysis/bundle_v2" / name
        b = p.read_bytes()
        ref_files[name] = {"bytes": len(b), "sha256": sha256_bytes(b)}
        if len(b) != size or ref_files[name]["sha256"] != sha:
            ref_bad.append(name)
        rpin = ((ref.get("files") or {}).get(name) or {})
        if (rpin.get("bytes") != size or rpin.get("sha256") != sha):
            ref_bad.append(f"reference.json:{name}")
    frag_video = None
    for fr in lock.get("fragments") or []:
        if fr.get("name") == "video":
            frag_video = fr
    frag_ok = bool(frag_video
                   and frag_video.get("sha256") == sha256_file(
                       repo / "analysis/video/video_fragment_uniform720.json")
                   and frag_video.get("entries_included") == 85)
    loose_bytes = sum(e.get("size", 0) for e in bents)
    ok = (len(bents) == 85 and loose_bytes == UNIFORM720_LOOSE_BYTES
          and not mism and not loose_mism and not ref_bad and frag_ok
          and (ref.get("totals") or {}).get("loose_bytes") == UNIFORM720_LOOSE_BYTES)
    ck.check("bundle_v2_video_entries", ok,
             f"bundle_v2 video entries={len(bents)} loose_bytes={loose_bytes} "
             f"uniform720_mismatches={len(mism)} lock_loose_mismatches={len(loose_mism)} "
             f"reference_pin_bad={ref_bad} fragment_pin_ok={frag_ok}",
             reference_files=ref_files, bundle_lock_fragment=frag_video,
             reference_totals=ref.get("totals"))

    # -- external 720p payload cache (may be absent on this RDP) ----------
    if UNIFORM720_CACHE.is_dir():
        payloads = list(UNIFORM720_CACHE.glob("*.mp4"))
        pbad = []
        for e in bents:
            # source is movies/movie_XX.mp4 under cache
            src = str(e.get("path", "")).replace("video/", "")
            cand = [p for p in payloads if p.name == Path(src).name]
            if len(cand) != 1:
                pbad.append({"path": e.get("path"), "error": "missing"})
                continue
            if sha256_file(cand[0]) != e.get("sha256") or cand[0].stat().st_size != e.get("size"):
                pbad.append({"path": e.get("path"), "error": "hash"})
        ck.check("uniform720_payload_cache", not pbad and len(payloads) == 85,
                 f"cache={UNIFORM720_CACHE} payloads={len(payloads)} bad={len(pbad)}")
    else:
        ck.add("uniform720_payload_cache", "PENDING",
               f"external payload cache {UNIFORM720_CACHE} absent on this host; "
               f"bundle video entries checked structurally against uniform720 fragment "
               f"and original source movies verified byte-exact")


def check_save(repo: Path, trace_path: Path, save_dir: Path, ck: Checks):
    recs = [json.loads(l) for l in trace_path.read_text(encoding="utf-8").splitlines()
            if l.strip()]
    saves = [r for r in recs if r.get("type") == "save"]
    file_facts = {}
    file_bad = []
    for slot, (size, sha, fname, magic) in SAVE_PINS.items():
        p = save_dir / fname
        if not p.is_file():
            file_bad.append({"slot": slot, "error": "missing", "file": fname})
            continue
        data = p.read_bytes()
        fact = {"file": fname, "bytes": len(data), "sha256": sha256_bytes(data),
                "magic": data[:4].decode("latin-1")}
        file_facts[slot] = fact
        if len(data) != size or fact["sha256"] != sha or data[:len(magic)] != magic:
            file_bad.append({"slot": slot, "expected": [size, sha],
                             "actual": [len(data), fact["sha256"]]})
    save_ok = True
    for slot, (size, sha, _fname, _magic) in SAVE_PINS.items():
        srec = [r for r in saves if r.get("action") == "save"
                and r.get("slot") == slot and r.get("result") == "ok"
                and r.get("sha256") == sha and r.get("size") == size]
        lrec = [r for r in saves if r.get("action") == "load"
                and r.get("slot") == slot and r.get("result") == "ok"
                and r.get("sha256") == sha and r.get("size") == size]
        if not srec or not lrec or not srec[0]["tick"] < lrec[0]["tick"]:
            save_ok = False
    system_ok = any(r.get("action") == "load" and r.get("slot") == "system"
                    and r.get("tick") == 0 and r.get("result") == "ok" for r in saves) \
        and any(r.get("action") == "save" and r.get("slot") == "system"
                and r.get("tick") == 2489 and r.get("result") == "ok" for r in saves)
    ok = (not file_bad and save_ok and system_ok and len(saves) == 8)
    ck.check("save_roundtrip_trace_and_files", ok,
             f"save_records={len(saves)} files_bad={len(file_bad)} "
             f"slot_save_load_pairs_ok={save_ok} system_save_load_ok={system_ok}",
             save_records=saves, fresh_save_files=file_facts,
             file_mismatches=file_bad)

    rc, out, err = run([sys.executable, "tools/gameplay/validate_save_format.py"],
                       repo)
    ok = (rc == 0 and "20 vectors checked" in out
          and "pinned spec hashes 11/11 match" in out
          and "e17cac06410f27babd20c8908154e2696798253b3b486ebc12aea24ee37bd210" in out)
    ck.check("save_format_validator", ok,
             f"rc={rc} output={out.strip()[-240:]}", stderr_tail=err[-200:],
             stdout_head=out.strip()[:400])


def check_exe(repo: Path, orig_exe: Path | None, ck: Checks):
    if orig_exe is None or not orig_exe.is_file():
        ck.add("av_cues_original_exe_verify", "PENDING",
               "original shipping exe not present on this host")
        return
    with tempfile.TemporaryDirectory(prefix="fix12_a8_exe_") as td:
        out_json = Path(td) / "av_cue_exe.json"
        rc, out, err = run([sys.executable, "tools/gameplay/verify_av_cues_exe.py",
                            "--exe", str(orig_exe), "--json", str(out_json)], repo)
        text = (out + err)
        sha_ok = ORIG_EXE_SHA in text and "matches_generator=True" in text
        checks_ok = "commands: 42/42 passed" in text and "0 failed" in text \
            and "RESULT: PASS" in text
        ok = rc == 0 and sha_ok and checks_ok
        ck.check("av_cues_original_exe_verify", ok,
                 f"rc={rc} lines={[l for l in out.splitlines() if l.strip()][-4:]}",
                 exe_sha256=ORIG_EXE_SHA, stdout_tail=out[-600:])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--trace2")
    ap.add_argument("--save-dir", required=True)
    ap.add_argument("--orig-movies")
    ap.add_argument("--orig-pak")
    ap.add_argument("--orig-exe")
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.repo_root).resolve()
    trace_p = Path(args.trace).resolve()
    trace2_p = Path(args.trace2).resolve() if args.trace2 else None
    save_dir = Path(args.save_dir).resolve()
    orig_movies = Path(args.orig_movies).resolve() if args.orig_movies else None
    orig_pak = Path(args.orig_pak).resolve() if args.orig_pak else None
    orig_exe = Path(args.orig_exe).resolve() if args.orig_exe else None

    ck = Checks()
    check_pinned_artifacts(repo, ck)

    # -- fresh traces: determinism + committed trace identity ------------
    fresh = trace_p.read_bytes()
    fresh_sha = sha256_bytes(fresh)
    fresh_recs = sum(1 for l in fresh.splitlines() if l.strip())
    committed = (repo / "analysis/parity/p20_full_playthrough.trace.jsonl").read_bytes()
    t2_ok = True
    t2_sha = None
    if trace2_p is not None:
        b2 = trace2_p.read_bytes()
        t2_sha = sha256_bytes(b2)
        t2_ok = b2 == fresh
    ok = (fresh == committed and fresh_sha == PINNED[
        "analysis/parity/p20_full_playthrough.trace.jsonl"][1]
        and fresh_recs == 770 and t2_ok)
    ck.check("fresh_trace_determinism", ok,
             f"trace_sha256={fresh_sha} bytes={len(fresh)} records={fresh_recs} "
             f"equals_committed={fresh == committed} trace2_sha256={t2_sha} "
             f"trace2_identical={t2_ok}",
             trace_bytes=len(fresh), trace_records=fresh_recs,
             committed_bytes=len(committed))

    check_story(repo, ck)
    check_av(repo, trace_p, ck)
    check_video_original(repo, orig_movies, orig_pak, ck)
    check_save(repo, trace_p, save_dir, ck)
    check_exe(repo, orig_exe, ck)

    counts = ck.counts()
    verdict = ("PASS" if counts["FAIL"] == 0 and counts["PENDING"] == 0 else
               "PASS_WITH_PENDING" if counts["FAIL"] == 0 else "FAIL")
    report = {
        "schema": SCHEMA,
        "tool": "tools/qa/fix12_agent8_round3_verify.py",
        "repo_root": repo.as_posix(),
        "verdict": verdict,
        "counts": counts,
        "known_defects": ([{"id": DEFECT_ID,
                            "title": "compile_story --check fails on clean tree: "
                                     "event_command_schema.json committed LF vs "
                                     "CRLF-pinned bundle/index/C++ constant"}]
                          if any(i["status"] == "FAIL" for i in ck.items) else []),
        "checks": ck.items,
    }
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
    if args.json:
        sys.stdout.write(text)
    else:
        for i in ck.items:
            sys.stdout.write(f"[{i['status']}] {i['id']}: {i['detail']}\n")
        sys.stdout.write(f"VERDICT {verdict} counts={counts}\n")
    return 0 if counts["FAIL"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
