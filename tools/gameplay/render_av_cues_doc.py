#!/usr/bin/env python3
"""Deterministically render docs/gameplay/av_cues_recovered.md from the p13 JSON.

Usage:
  python tools/gameplay/render_av_cues_doc.py [--output PATH] [--check]

The renderer reads only committed/generated workspace files:
  analysis/gameplay/av_cues_recovered.json
  analysis/gameplay/av_cues_exe_verification.json (optional, included when present)
No original game files are needed and no timestamps are emitted, so repeated
runs produce byte-identical markdown.
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_JSON = REPO_ROOT / "analysis" / "gameplay" / "av_cues_recovered.json"
DEFAULT_VERIFY = REPO_ROOT / "analysis" / "gameplay" / "av_cues_exe_verification.json"
DEFAULT_OUT = REPO_ROOT / "docs" / "gameplay" / "av_cues_recovered.md"


def cell(value) -> str:
    """Escape a value for a markdown table cell."""
    s = "" if value is None else str(value)
    return s.replace("|", "\\|").replace("\n", "<br>").replace("\r", "")


def code(value) -> str:
    s = "" if value is None else str(value)
    return "`" + s.replace("|", "\\|").replace("`", "'") + "`"


def html_code_json(obj) -> str:
    s = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "<code>" + cell(html.escape(s, quote=False)) + "</code>"


def pre_json(obj) -> list[str]:
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False)
    return ["```json", text, "```"]


def fmt_sha(r: dict) -> str:
    out = []
    if r.get("sha256"):
        out.append("sha256=" + code(r["sha256"]))
    if r.get("main_export_public_hash"):
        out.append("main_export_public_hash=" + code(r["main_export_public_hash"]))
    if r.get("member_sha256s"):
        out.append("member_sha256s=[" + ", ".join(code(h) for h in r["member_sha256s"]) + "]")
    return " ".join(out)


def describe_ref(r: dict) -> str:
    kind = r.get("kind", "?")
    status = r.get("status", "?")
    conf = r.get("confidence", "?")
    head = [f"**{kind}** {code(r.get('logical_path', ''))}",
            f"status={status}", f"confidence={conf}"]
    if r.get("role"):
        head.append(f"role={r['role']}")
    out = [" ".join(head)]
    if kind == "audio_wave":
        meta = []
        if r.get("category"):
            meta.append(f"category={r['category']}")
        if r.get("asset_name"):
            meta.append(f"asset={r['asset_name']}")
        if r.get("fragment_path"):
            meta.append("fragment=" + code(r["fragment_path"]))
        if r.get("duration_ms") is not None:
            meta.append(f"{r['duration_ms']}ms")
        if r.get("raw_size") is not None:
            meta.append(f"{r['raw_size']}B")
        if meta:
            out.append(" ".join(meta))
        if r.get("voice_link"):
            vl = r["voice_link"]
            out.append(f"voice_link: text_key={code(vl.get('text_key'))} "
                       f"table={code(vl.get('text_table'))} "
                       f"method={code(vl.get('method'))} "
                       f"confidence={vl.get('confidence')} exe_lookup_proven={vl.get('exe_lookup_proven')}")
    elif kind == "audio_sound_cue":
        if r.get("asset_name"):
            out.append(f"asset={r['asset_name']} selection={html_code_json(r.get('selection'))}")
        members = r.get("members") or []
        if members:
            out.append("members=[" + ", ".join(
                f"{m.get('asset_name')}:{m.get('sha256')}" for m in members) + "]")
    elif kind == "video_movie":
        if r.get("movie_name"):
            out.append(f"movie_name={code(r['movie_name'])} relative_path={code(r.get('relative_path'))} "
                       f"source_sha256={code(r.get('sha256'))}")
        p = r.get("prepared") or {}
        if p:
            out.append(f"prepared: {code(p.get('app0_path'))} sha256={code(p.get('sha256'))} "
                       f"bytes={p.get('bytes')} action={p.get('action')}")
        u = r.get("uniform720") or {}
        if u:
            out.append(f"uniform720: {code(u.get('app0_path'))} sha256={code(u.get('sha256'))} "
                       f"bytes={u.get('raw_size')} {u.get('width')}x{u.get('height')} "
                       f"has_audio={u.get('has_audio')}")
    elif kind == "fam_gameplay_tag":
        if r.get("tag"):
            out.append(f"tag={code(r['tag'])}")
        if r.get("direct_assets"):
            out.append("direct_assets=[" + "; ".join(
                f"{a.get('asset_name')}:{a.get('logical_path')}:sha256={a.get('sha256')}"
                for a in r["direct_assets"]) + "]")
        if r.get("chooser_subtables"):
            out.append("chooser_subtables=[" + "; ".join(
                f"{st.get('table')}.{st.get('subtable')} rows={st.get('row_count')} "
                f"candidates={st.get('candidate_count')}"
                for st in r["chooser_subtables"]) + "]")
    elif kind == "fam_animation":
        out.append(f"asset={code(r.get('asset_name'))} backend={r.get('backend')} "
                   f"package={code(r.get('package_path'))} media_source={code(r.get('media_source'))} "
                   f"duration={r.get('duration_seconds')} loop={r.get('loop')}")
    elif kind == "flipbook":
        out.append(f"asset={code(r.get('asset_name'))} frames={r.get('frame_count')} "
                   f"fps={html_code_json(r.get('fps'))} duration_ms={r.get('duration_ms')} "
                   f"loop={r.get('loop')} loop_source={r.get('loop_source')}")
        pages = r.get("atlas_pages") or []
        if pages:
            out.append("atlas_pages=[" + "; ".join(
                f"p{pg.get('page')} {pg.get('width')}x{pg.get('height')} "
                f"{pg.get('codec')} {pg.get('bytes')}B sha256={pg.get('sha256')}"
                for pg in pages) + "]")
    elif kind == "event_script":
        out.append(f"basename={code(r.get('basename'))} relative={code(r.get('relative_path'))} "
                   f"script_id={r.get('script_id')}")
    elif kind == "data_asset":
        out.append(f"role={r.get('role')} cooked_class={r.get('cooked_class')} "
                   f"package={code(r.get('package_path'))}")
        if r.get("cue4parse_property_names"):
            out.append("props=" + html_code_json(r["cue4parse_property_names"]))
    elif kind == "voice_effect_preset_candidates":
        out.append(f"profile={code(r.get('logical_path'))} candidate_count={r.get('candidate_count')} "
                   f"candidates=[" + "; ".join(
                       f"{c.get('asset_name')}:{c.get('logical_path')}:sha256={c.get('sha256')}:uasset={c.get('uasset_rel')}"
                       for c in (r.get("candidates") or [])) + "]")
    elif kind == "voice_key_candidate":
        pass
    elif kind == "asset_other":
        if r.get("package_path"):
            out.append(f"package={code(r.get('package_path'))}")
    if r.get("blockers"):
        out.append("blockers=" + "; ".join(r["blockers"]))
    sha = fmt_sha(r)
    if sha:
        out.append(sha)
    return "<br>".join(out)


def render_command_sections(d: dict) -> list[str]:
    lines = []
    cmds = d["command_semantics"]
    lines.append(f"### 4.1 Command summary ({len(cmds)} commands)")
    lines.append("")
    lines.append("| Command | av_kind | channels | action | confidence | ctor | execute | vtable | execute_continuation |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for name in sorted(cmds):
        c = cmds[name]
        cont = c.get("execute_continuation") or "—"
        if isinstance(cont, list):
            cont = ", ".join(cont)
        lines.append("| " + " | ".join([
            f"**{name}**", cell(c.get("av_kind")), cell(", ".join(c.get("channels") or [])),
            cell(c.get("action")), cell(c.get("confidence")), code(c.get("ctor")),
            code(c.get("execute")), code(c.get("vtable")), cell(cont),
        ]) + " |")
    lines.append("")
    lines.append("### 4.2 Per-command semantics, ctor defaults and property offsets")
    lines.append("")
    lines.append("Addresses are absolute virtual addresses in the original Windows UE 5.8 shipping "
                 "executable (image base `0x140000000`, SHA-256 `" + d["source_exe"]["sha256"] + "`). "
                 "Every entry below was statically disassembled by `tools/gameplay/recover_av_cues.py` and "
                 "its ctor/vtable/Execute linkage re-verified against the original executable by "
                 "`tools/gameplay/verify_av_cues_exe.py`.")
    lines.append("")
    for name in sorted(cmds):
        c = cmds[name]
        lines.append(f"#### {name}")
        lines.append("")
        lines.append(f"- av_kind: `{c.get('av_kind')}`; channels: `{', '.join(c.get('channels') or [])}`; "
                     f"action: `{c.get('action')}`")
        lines.append(f"- confidence: `{c.get('confidence')}`")
        lines.append(f"- ctor: `{c.get('ctor')}`; execute: `{c.get('execute')}`; "
                     f"vtable: `{c.get('vtable')}`")
        if c.get("execute_continuation"):
            lines.append(f"- execute_continuation: `{c['execute_continuation']}`")
        lines.append("- ctor defaults / effective-schema defaults: `" +
                     json.dumps(c.get("defaults"), sort_keys=True, ensure_ascii=False) + "`")
        offsets = c.get("property_offsets") or {}
        if offsets:
            lines.append("- property offsets: " + "; ".join(
                f"`{k}` = `{v}`" for k, v in sorted(offsets.items())))
        else:
            lines.append("- property offsets: none serialized")
        helpers = c.get("helpers") or {}
        if helpers:
            lines.append("- helpers: " + "; ".join(f"`{k}` = `{v}`" for k, v in sorted(helpers.items())))
        lines.append("- recovered rules:")
        for r in c.get("rules") or []:
            lines.append(f"  - {r}")
        lines.append("- evidence:")
        for r in c.get("evidence") or []:
            lines.append(f"  - {r}")
        lines.append("")
    return lines


def render_video_rules(d: dict) -> list[str]:
    lines = []
    ev = d["cue_events"]
    cmds = d["command_semantics"]
    lines.append("## 5. Video control rules proven from the executable")
    lines.append("")
    lines.append("Detailed disassembly rules for each video command are in section 4 (`PlayFullscreenMovie`, "
                 "`WaitFullscreenMovie`, `HideFullscreenMovie`, `PauseMovie`, `StopMovie`, `PlayMovie`, "
                 "`PlaySkillMovie`, `PreloadMovie`, `WaitMovieTime`, `PlaySequence`, `PlayStaffRoll`, "
                 "`PlayFullscreenFlipbook`, `StopFullscreenFlipbook`, `ShowComicFlipbook`). Summary of the "
                 "proven control state machine and observed script use:")
    lines.append("")
    lines.append("- **PlayFullscreenMovie** (`0x144d812a0` -> `0x144d5a180`): single shared fullscreen entry "
                 "map (`world vtable+0x170 -> [world+0x9e8]`). A second active movie is stopped first with "
                 "reason literal `Replaced`. Open failure emits `Failed` and returns false. `ChromaKey` selects "
                 "the chroma UI material path `0x144e57020`; `KeepOnEnd` stores at `entry+0xca`. `Wait=true` "
                 "binds finish callback `0x144d81550` and timer `MaxWaitSeconds` (timeout emits `Timeout` via "
                 "`0x144d5a840`); abort slot85 emits `Abort`. `Wait=false` never blocks even when `KeepOnEnd` "
                 "is true (instead a script delegate `0x144d80dc0` is bound at object `+0x70` when "
                 "`Wait==0 || KeepOnEnd!=0`).")
    lines.append("- **WaitFullscreenMovie** (`0x144d8e6a0`): blocks only when the entry is active and the "
                 "recorded handle id is non-zero; otherwise returns false immediately. Timeout emits `Timeout` "
                 "via `0x144d5a840` and finish callback is `0x144d8e800`.")
    lines.append("- **HideFullscreenMovie** (`0x144d7f430` -> `0x144d5a0c0`): active entry emits reason "
                 "`Hidden` but keeps `active=1` and the handle id, so a following `WaitFullscreenMovie` still "
                 "waits for real end/timeout/abort; hiding an already hidden entry re-emits; no active entry "
                 "runs cleanup `0x144d5a750`.")
    lines.append("- **PauseMovie** (`0x144d800b0`): pauses (`0x143c2ef70`) only when `IsPlaying` "
                 "(`0x143c2dd20`) is true. There is **no** ResumeMovie command class in the shipped exe; the "
                 "single `PauseMovie` script export leaves playback paused unless later stopped/replaced.")
    lines.append("- **StopMovie** / **StopFullscreenMovie**: see per-command rules in section 4; both call the "
                 "shared stop/cleanup helpers with command-specific reason strings.")
    lines.append("- **PreloadMovie** (`0x144d83600` -> `0x144d55af0`): `Wait=false` starts preload and returns "
                 "false immediately; `Wait=true` returns false if open already finished, otherwise binds "
                 "`HandleOpenFinished` and waits up to `MaxWaitSeconds`, timeout slot92 and cancel slot85 "
                 "clean up and finish.")
    lines.append("- **WaitMovieTime** (`0x144d8e9c0`): media-time sync, not wall-clock sleep. Requires skip "
                 "flag false, player playing or paused, and `current < Seconds`; otherwise returns false. "
                 "Timer `MaxWaitSeconds` bounds the wait; tick callback `0x144d8ec40` cleans up and finishes "
                 "when skip flag is set, `current >= Seconds`, or player is neither playing nor paused "
                 "(paused media keeps waiting; timeout slot92 `0x144d8ec20` and cancel slot85 `0x144d8e900` "
                 "also finish). Media time conversion `0x143c2cbd0`: 100-ns ticks * 1e-7.")
    lines.append("- **PlayMovie** (`0x144d81860`): resolves a `DA_ComicMovie_*` data asset to "
                 "`FamAnimationData.MediaSource`, all 13 exports map to real MP4s; defaults `WaitForStart=true`, "
                 "`MaxWaitSeconds=10.0` and no export overrides them.")
    lines.append("- **PlaySkillMovie** (`0x144d81e90`): two exports; `T_PLAYER_PUKEYKISS_A` also references "
                 "event script `CS_Trick_PukeyKiss`.")
    lines.append("- **PlaySequence** (`0x144d673b0`): resolves LevelSequence via class `0x1443b2600`, calls "
                 "`0x1443b7df0` with flags derived from `HideHud`/`HidePlayer`, binds `HandleSequenceEnded`; "
                 "the only export targets path-only `LS_PukePlayer` (hash unresolved, see blockers).")
    lines.append("")
    lines.append("Observed serialized control flags per video command:")
    lines.append("")
    lines.append("| Command | Events | Observed controls |")
    lines.append("|---|---|---|")
    video_cmds = ["PlayFullscreenMovie", "WaitFullscreenMovie", "HideFullscreenMovie", "PauseMovie",
                  "StopMovie", "StopFullscreenMovie", "PlayMovie", "PlaySkillMovie", "PreloadMovie",
                  "WaitMovieTime", "PlaySequence", "PlayStaffRoll", "PlayFullscreenFlipbook",
                  "StopFullscreenFlipbook", "ShowComicFlipbook"]
    for cmd in video_cmds:
        evs = [e for e in ev if e["command"] == cmd]
        if not evs:
            lines.append(f"| {cmd} | 0 | no script exports; defaults in section 4 |")
            continue
        keys = sorted({k for e in evs for k in e["effective_properties"]})
        parts = []
        for k in keys:
            vals = Counter(json.dumps(e["effective_properties"].get(k), sort_keys=True, ensure_ascii=True)
                           for e in evs)
            if len(vals) == 1:
                v = next(iter(vals))
                try:
                    v = json.loads(v)
                except Exception:
                    pass
                parts.append(f"{k}={v}")
            else:
                parts.append(f"{k}=" + ", ".join(
                    f"{json.loads(v)}x{n}" for v, n in sorted(vals.items())))
        lines.append(f"| {cmd} | {len(evs)} | " + cell("; ".join(parts)) + " |")
    lines.append("")
    return lines


def render_assets(d: dict) -> list[str]:
    lines = []
    a = d["assets"]
    lines.append("## 7. Asset catalogs (real paths and hashes)")
    lines.append("")
    lines.append("Every asset reference in `cue_events` resolves to one of the catalog entries below. "
                 "Audio wave hashes are PCM s16le SHA-256 values from `audio_fragment.json`; movie source "
                 "hashes are source MP4 SHA-256 values from `video_inventory`/prepared manifest; prepared "
                 "and `uniform720` hashes are the H.264/AAC outputs to ship. `uasset`/`main_export_public_hash` "
                 "values come from cooked package manifests. No original media is committed; hashes identify "
                 "the exact real asset in the local original cache.")
    lines.append("")
    lines.append(f"### 7.1 Audio waves ({len(a['audio_waves'])})")
    lines.append("")
    lines.append("| category | asset_name | logical_path | fragment_path | format | Hz/ch | ms | raw_bytes | sha256 (PCM) | uasset_rel |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for w in a["audio_waves"]:
        lines.append("| " + " | ".join([
            cell(w.get("category")), cell(w.get("asset_name")), code(w.get("logical_path")),
            code(w.get("fragment_path")), cell(w.get("format")),
            f"{w.get('sample_rate')}/{w.get('channels')}",
            str(w.get("duration_ms")), str(w.get("raw_size")), code(w.get("sha256")),
            code(w.get("uasset_rel")),
        ]) + " |")
    lines.append("")
    lines.append("Wave counts by category: " + ", ".join(
        f"`{k}`={v}" for k, v in sorted(Counter(w["category"] for w in a["audio_waves"]).items())) + ". "
                 "Confidence: `confirmed_asset` for script-serialized Sound/SE/Voice waves (113), "
                 "`hypothesis_name_convention` for text-key voice waves (656; see section 8).")
    lines.append("")

    lines.append(f"### 7.2 SoundCues ({len(a['audio_sound_cues'])})")
    lines.append("")
    for c in a["audio_sound_cues"]:
        lines.append(f"#### {c['asset_name']}")
        lines.append("")
        lines.append(f"- logical_path: {code(c['logical_path'])}; status={c['status']}; "
                     f"hash_kind={c['hash_kind']}; occurrence_count={c.get('occurrence_count')}")
        lines.append(f"- uasset: {code(c.get('uasset_rel'))} chunk={c.get('uasset_chunk')} "
                     f"offset={c.get('uasset_offset')} length={c.get('uasset_length')}")
        lines.append(f"- selection: {html_code_json(c.get('selection'))}")
        lines.append(f"- cue graph: {html_code_json(c.get('cue'))}")
        lines.append("")
        lines.append("| member | logical_path | sha256 (PCM) |")
        lines.append("|---|---|---|")
        for m in c["members"]:
            lines.append(f"| {m.get('asset_name')} | {code(m.get('logical_path'))} | {code(m.get('sha256'))} |")
        lines.append("")
        lines.append(f"Member hashes: {', '.join(code(h) for h in c['member_sha256s'])}")
        lines.append("")

    lines.append(f"### 7.3 Movies ({len(a['movies'])} script movies)")
    lines.append("")
    for m in a["movies"]:
        lines.append(f"#### {m['movie_name']} — {code(m['logical_path'])}")
        lines.append("")
        lines.append(f"- source: package {code(m.get('movie_package_path'))} relative {code(m.get('relative_path'))} "
                     f"sha256={code(m.get('sha256'))} data_size={m.get('data_size')} "
                     f"duration={m.get('container_duration_seconds')}s")
        dcm = m.get("da_comic_movie") or {}
        if dcm:
            lines.append(f"- DA_ComicMovie: {code(dcm.get('asset'))} class={code(dcm.get('class_name'))} "
                         f"media_source={code(dcm.get('media_source'))} "
                         f"tracks={html_code_json(dcm.get('tracks'))}")
        p = m.get("prepared") or {}
        lines.append(f"- prepared (action fragment policy): out={code(p.get('output_relpath'))} "
                     f"app0={code(p.get('app0_path'))} sha256={code(p.get('sha256'))} "
                     f"bytes={p.get('bytes')} {p.get('width')}x{p.get('height')} "
                     f"codec={p.get('video_codec')}/{p.get('audio_codec')} has_audio={p.get('has_audio')} "
                     f"fps={p.get('fps')} duration={p.get('duration')}")
        u = m.get("uniform720") or {}
        lines.append(f"- uniform720 fragment: path={code(u.get('path'))} app0={code(u.get('app0_path'))} "
                     f"sha256={code(u.get('sha256'))} raw_size={u.get('raw_size')} "
                     f"{u.get('width')}x{u.get('height')} codec={u.get('video_codec')}/{u.get('audio_codec')} "
                     f"has_audio={u.get('has_audio')} duration_ms={u.get('duration_ms')} "
                     f"fps={u.get('fps')} storage={u.get('storage')} residency={u.get('residency')} "
                     f"note={code(u.get('note'))}")
        v = m.get("video") or {}
        if v:
            lines.append(f"- video stream: codec={v.get('codec_name')} profile={v.get('profile')} "
                         f"level={v.get('level')} {v.get('width')}x{v.get('height')} pix_fmt={v.get('pix_fmt')} "
                         f"nb_frames={v.get('nb_frames')} avg_frame_rate={v.get('avg_frame_rate')} "
                         f"duration={v.get('duration_seconds')}")
        au = m.get("audio") or {}
        if au:
            lines.append(f"- audio stream: present={au.get('present')} codec={au.get('codec_name')} "
                         f"profile={au.get('profile')} {au.get('sample_rate_hz')}Hz channels={au.get('channels')} "
                         f"({au.get('channel_layout')}) bit_rate={au.get('bit_rate_bps')} "
                         f"duration={au.get('duration_seconds')}")
        used = [x for x in (m.get("used_by") or []) if x.get("script")]
        if used:
            lines.append("- script uses: " + "; ".join(
                f"{u.get('script')} export {u.get('export_index')} ({u.get('role')})" for u in used))
        lines.append("")

    lines.append("### 7.4 Flipbooks (94)")
    lines.append("")
    lines.append("| asset_name | category | logical_path | frames | fps | duration_ms | loop | sha256 (source webp) | bytes | atlas_pages |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for f in a["flipbooks"]:
        pages = f.get("atlas_pages") or []
        page_s = "<br>".join(
            f"p{pg.get('page')} {pg.get('width')}x{pg.get('height')} {pg.get('codec')} "
            f"{pg.get('bytes')}B sha256={pg.get('sha256')}" for pg in pages)
        fps = f.get("fps") or {}
        lines.append("| " + " | ".join([
            cell(f.get("asset_name")), cell(f.get("category")), code(f.get("logical_path")),
            str(f.get("frame_count")), cell(f"{fps.get('num')}/{fps.get('den')}"),
            str(f.get("duration_ms")), str(f.get("loop")), code(f.get("sha256")),
            str(f.get("source_webp_bytes")), cell(page_s),
        ]) + " |")
    lines.append("")

    lines.append("### 7.5 Fam animations (69)")
    lines.append("")
    lines.append("| asset_name | logical_path | backend | package_path | sha256 | flipbook front/back | duration_s | loop | role |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for f in a["fam_animations"]:
        lines.append("| " + " | ".join([
            cell(f.get("asset_name")), code(f.get("logical_path")), cell(f.get("backend")),
            code(f.get("package_path")), code(f.get("sha256")),
            cell(f"{f.get('flipbook_full_ref')} / {f.get('flipbook_back_full_ref')}"),
            str(f.get("duration_seconds")), str(f.get("loop")), cell(f.get("role")),
        ]) + " |")
    lines.append("")

    lines.append("### 7.6 Fam GameplayTags (16: 2 direct, 14 context-dependent chooser candidates)")
    lines.append("")
    lines.append("| tag | status | confidence | catalog_keys | chooser subtables | direct assets | blockers |")
    lines.append("|---|---|---|---|---|---|---|")
    for t in a["fam_tags"]:
        subt = "".join(f"{s.get('table')}.{s.get('subtable')}(rows={s.get('row_count')},cand={s.get('candidate_count')})<br>"
                       for s in (t.get("chooser_subtables") or []))
        direct = "<br>".join(f"{d.get('asset_name')} {d.get('logical_path')} sha256={d.get('sha256')}"
                             for d in (t.get("direct_assets") or []))
        lines.append("| " + " | ".join([
            code(t.get("tag")), cell(t.get("status")), cell(t.get("confidence")),
            cell("<br>".join(t.get("catalog_keys") or [])), cell(subt), cell(direct),
            cell("; ".join(t.get("blockers") or [])),
        ]) + " |")
    lines.append("")

    lines.append("### 7.7 Data assets (15)")
    lines.append("")
    lines.append("| role | logical_path | cooked_class | main_export_public_hash | package_path | serialized property names |")
    lines.append("|---|---|---|---|---|---|")
    for x in a["data_assets"]:
        lines.append("| " + " | ".join([
            cell(x.get("role")), code(x.get("logical_path")), cell(x.get("cooked_class")),
            code(x.get("main_export_public_hash")), code(x.get("package_path")),
            cell(", ".join(x.get("cue4parse_property_names") or [])),
        ]) + " |")
    lines.append("")

    lines.append("### 7.8 Event scripts referenced as assets (6)")
    lines.append("")
    lines.append("| basename | logical_path | relative_path | script_id | sha256 |")
    lines.append("|---|---|---|---|---|")
    for x in a["event_scripts"]:
        lines.append("| " + " | ".join([
            cell(x.get("basename")), code(x.get("logical_path")), code(x.get("relative_path")),
            cell(x.get("script_id")), code(x.get("sha256")),
        ]) + " |")
    lines.append("")

    lines.append("### 7.9 Voice effect profile candidates (1 profile, 5 presets)")
    lines.append("")
    for p in a["voice_effect_profiles"]:
        lines.append(f"- profile {code(p.get('logical_path'))} status={p.get('status')} "
                     f"confidence={p.get('confidence')} resolution={code(p.get('resolution'))}")
        lines.append(f"- blockers: {'; '.join(p.get('blockers') or [])}")
        lines.append("")
        lines.append("| preset asset | logical_path | sha256 | uasset_rel |")
        lines.append("|---|---|---|---|")
        for cand in p.get("candidates") or []:
            lines.append(f"| {cand.get('asset_name')} | {code(cand.get('logical_path'))} | "
                         f"{code(cand.get('sha256'))} | {code(cand.get('uasset_rel'))} |")
        lines.append("")

    lines.append("### 7.10 Missing voice key candidates (5)")
    lines.append("")
    lines.append("| logical_path | status | confidence | occurrences | blockers |")
    lines.append("|---|---|---|---|---|")
    for x in a["voice_key_candidates"]:
        lines.append("| " + " | ".join([
            code(x.get("logical_path")), cell(x.get("status")), cell(x.get("confidence")),
            str(x.get("occurrence_count")), cell("; ".join(x.get("blockers") or [])),
        ]) + " |")
    lines.append("")

    lines.append("### 7.11 Other assets (1 path-only blocker)")
    lines.append("")
    lines.append("| logical_path | package_path | status | confidence | blockers |")
    lines.append("|---|---|---|---|---|")
    for x in a["other_assets"]:
        lines.append("| " + " | ".join([
            code(x.get("logical_path")), code(x.get("package_path")), cell(x.get("status")),
            cell(x.get("confidence")), cell("; ".join(x.get("blockers") or [])),
        ]) + " |")
    lines.append("")
    return lines


def render_voice_links(d: dict) -> list[str]:
    lines = []
    vl = d["voice_links"]
    lines.append("## 8. Voice links (explicit and name-convention hypothesis)")
    lines.append("")
    lines.append("Summary: " + html_code_json(vl["summary"]))
    lines.append("")
    lines.append("| text table | total keys | matched keys | with PCM sha256 | missing keys | missing key list |")
    lines.append("|---|---|---|---|---|---|")
    for table, info in sorted(vl["by_table"].items()):
        lines.append("| " + " | ".join([
            code(table), str(info.get("total_keys")), str(info.get("matched_keys")),
            str(info.get("with_pcm_sha256")), str(info.get("missing_keys")),
            cell(", ".join(info.get("missing_key_list") or []) or "—"),
        ]) + " |")
    lines.append("")
    lines.append("### 8.1 Explicit Voice InstancedStruct assets")
    lines.append("")
    for x in vl["explicit_voice_assets"]:
        lines.append(f"- {code(x['logical_path'])} sha256={code(x['sha256'])} "
                     f"duration_ms={x.get('duration_ms')} fragment={code(x.get('fragment_path'))} "
                     f"occurrences={len(x['occurrences'])}")
        for o in x["occurrences"]:
            lines.append(f"  - {o.get('script')} export {o.get('export_index')} "
                         f"command={o.get('command')} role={o.get('role')}")
    lines.append("")
    lines.append("### 8.2 Missing text-key voice candidates")
    lines.append("")
    lines.append("| text_key | logical_path | status | confidence | blockers |")
    lines.append("|---|---|---|---|---|")
    for m in vl["missing_keys"]:
        lines.append("| " + " | ".join([
            code(m.get("text_key")), code(m.get("logical_path")), cell(m.get("status")),
            cell(m.get("confidence")), cell("; ".join(m.get("blockers") or [])),
        ]) + " |")
    lines.append("")
    lines.append(f"### 8.3 Complete text-key -> voice wave map ({len(vl['keys'])} keys)")
    lines.append("")
    lines.append("| text_key | text_table | status | lookup_path | sha256 (PCM) | fragment_path | confidence |")
    lines.append("|---|---|---|---|---|---|---|")
    for k in vl["keys"]:
        lines.append("| " + " | ".join([
            code(k.get("text_key")), code(k.get("text_table")), cell(k.get("status")),
            code(k.get("lookup_path")), code(k.get("sha256")), code(k.get("fragment_path")),
            cell(k.get("confidence")),
        ]) + " |")
    lines.append("")
    return lines


def render_script_tables(d: dict) -> list[str]:
    lines = []
    scripts = d["scripts"]
    events = d["cue_events"]
    by_script = {}
    for e in events:
        by_script.setdefault(e["script_id"], []).append(e)
    with_events = sum(1 for s in scripts if s["cue_event_count"] > 0)
    without_events = len(scripts) - with_events
    lines.append(f"## 9. Per-script / per-scene cue tables ({len(scripts)} scripts, {len(events)} cue events)")
    lines.append("")
    lines.append(f"Every EventScript in `story_bundle.json` is listed. {with_events} scripts contain one or more AV cue "
                 f"events; {without_events} scripts contain none and are listed explicitly with their export counts. Every "
                 "event row records the top-level export index, the command, the merged effective properties "
                 "(serialized observed values plus recovered ctor defaults), and every resolved/unresolved "
                 "asset reference with status, confidence and hash evidence.")
    lines.append("")
    lines.append(f"### 9.1 Script index ({len(scripts)})")
    lines.append("")
    lines.append("| script | category | exports | cue events | cue commands | asset kinds (refs) | unresolved/context | sha256 (uasset) | relative_path |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for s in scripts:
        kinds = ", ".join(f"{k}={v}" for k, v in sorted((s.get("cue_counts_by_kind") or {}).items()))
        cmds = ", ".join(f"{k}={v}" for k, v in sorted((s.get("cue_counts_by_command") or {}).items()))
        lines.append("| " + " | ".join([
            f"**{s['basename']}**", cell(s.get("category")), str(s.get("export_count")),
            str(s.get("cue_event_count")), cell(cmds or "—"), cell(kinds or "—"),
            f"unresolved={s.get('unresolved_ref_count')} context={s.get('context_dependent_ref_count')}",
            code(s.get("sha256")), code(s.get("relative_path")),
        ]) + " |")
    lines.append("")
    lines.append("### 9.2 Cue events by script")
    lines.append("")
    for s in scripts:
        sid = s["script_id"]
        evs = by_script.get(sid, [])
        lines.append(f"#### {s['basename']} ({s['category']}, {len(evs)} cue events, "
                     f"{s['export_count']} exports)")
        lines.append("")
        lines.append(f"- script_id: {code(sid)}; path: {code(s['canonical_path'])}; "
                     f"sha256={code(s.get('sha256'))}; relative_path={code(s.get('relative_path'))}")
        lines.append(f"- root_export_index: {s.get('root_export_index')}; "
                     f"execution_order_export_indices: {s.get('execution_order_export_indices')}")
        lines.append("")
        if not evs:
            lines.append("No AV cue commands in this script (all exports are non-AV control/data commands; "
                         "see `story_bundle.json` for the full decoded export list).")
            lines.append("")
            continue
        lines.append("| export | order | command | av_kind / action | effective properties | asset refs / control-only |")
        lines.append("|---|---|---|---|---|---|")
        for e in evs:
            refs = e.get("asset_refs") or []
            if refs:
                ref_html = "<br><br>".join(describe_ref(r) for r in refs)
            else:
                ref_html = ("_control-only (no asset ref); "
                            f"ref_counts={html_code_json(e.get('ref_counts'))}_")
                if e.get("blockers"):
                    ref_html += "<br>blockers=" + "; ".join(e["blockers"])
            lines.append("| " + " | ".join([
                str(e.get("export_index")), str(e.get("top_level_order_index")),
                f"**{e.get('command')}**",
                f"{e.get('av_kind')} / {e.get('action')}",
                html_code_json(e.get("effective_properties")),
                ref_html,
            ]) + " |")
        lines.append("")
    return lines


def render_cross_checks(d: dict) -> list[str]:
    lines = []
    cc = d["cross_checks"]
    lines.append("## 10. Cross-checks against peer manifests and harness data")
    lines.append("")
    lines.append("### 10.1 Traversal and coverage")
    lines.append("")
    for k in ("scripts_total", "scripts_with_cue_events", "cue_events_total",
              "cue_events_with_asset_refs", "cue_events_with_context_refs",
              "cue_events_with_unresolved_refs", "cue_events_control_only",
              "event_ref_kind_counts", "event_ref_status_counts",
              "counts_by_av_kind", "counts_by_action", "channel_occurrence_counts",
              "hash_coverage", "asset_tables"):
        lines.extend(f"- `{k}`: " + html_code_json(cc.get(k)))
    lines.append("")
    lines.append("Traversal checks: " + html_code_json(cc.get("traversal_checks")))
    lines.append("")
    lines.append("### 10.2 Audio b12 + audio fragment cross-check")
    lines.append("")
    lines.extend(pre_json(cc["audio_b12_fragment_cross_check"]))
    lines.append("")
    lines.append("### 10.3 Video uniform720 + action fragment + prepared manifest cross-check")
    lines.append("")
    lines.extend(pre_json(cc["video_uniform720_prepared_cross_check"]))
    lines.append("")
    lines.append("### 10.4 Config (`data/config/audio_cues.json`) name-match cross-check")
    lines.append("")
    lines.append("This harness config is a name-match derived cue list, **not** executable evidence; the "
                 "recovered table above is generated from decoded scripts and the shipping exe. The "
                 "cross-check below shows how the two overlap and where they differ.")
    lines.append("")
    lines.extend(pre_json(cc.get("config_cross_check")))
    lines.append("")
    if cc.get("config_cross_check_differing_top") is not None:
        lines.append("Differing scripts (top): " + html_code_json(cc["config_cross_check_differing_top"]))
        lines.append("")
    return lines


def render_non_script(d: dict) -> list[str]:
    lines = []
    ns = d["non_script_cue_sources"]
    lines.append("## 11. Non-script cue sources and runtime gaps")
    lines.append("")
    lines.append("Serialized EventScript command tables cover every script cue. These additional recovered "
                 "sources feed runtime cue selection or represent data assets/flipbooks referenced by the "
                 "command handlers; full detail is in `analysis/gameplay/av_cues_recovered.json -> "
                 "non_script_cue_sources`.")
    lines.append("")
    for key in sorted(ns):
        val = ns[key]
        if isinstance(val, list):
            lines.append(f"- `{key}`: {len(val)} entries")
            for item in val:
                lines.append(f"  - {item}")
        elif isinstance(val, dict):
            count = val.get("count")
            if count is not None:
                lines.append(f"- `{key}`: count={count}; item summary:")
                for item in val.get("items") or []:
                    if isinstance(item, dict):
                        brief = {k: item[k] for k in sorted(item)
                                 if k in ("asset_name", "logical_path", "path", "name", "category",
                                          "sha256", "status", "role", "script", "package_path")}
                        lines.append("  - " + html_code_json(brief))
                    else:
                        lines.append(f"  - {item}")
            elif key == "audio_controls":
                lines.append(f"- `{key}`: summary={html_code_json(val.get('summary'))}")
                lines.append(f"  - sound_classes={len(val.get('sound_classes') or [])}; "
                             f"sound_mixes={len(val.get('sound_mixes') or [])}; "
                             f"voice_effects={len(val.get('voice_effects') or [])}")
                if val.get("voice_effects"):
                    lines.append("  - voice_effects=" + html_code_json(val["voice_effects"]))
            elif key == "fam_chooser_tables":
                lines.append(f"- `{key}`: table_count={val.get('table_count')}")
                for t in val.get("tables") or []:
                    lines.append(f"  - {t.get('name')} {code(t.get('package_path'))} "
                                 f"root_rows={t.get('root_row_count')} exports={t.get('export_count')} "
                                 f"fallback={code(t.get('fallback_animation'))}")
            elif key == "fam_trick_cutin":
                lines.append(f"- `{key}`: flow_script={val.get('flow_script')} "
                             f"flow_script_ref={val.get('flow_script_ref')} "
                             f"combo_threshold={val.get('combo_threshold')} "
                             f"combo_threshold_op={val.get('combo_threshold_op')} "
                             f"entry_wait_seconds={val.get('entry_wait_seconds')} "
                             f"fullscreen_movie={val.get('fullscreen_movie_name')} "
                             f"fullscreen_movie_ref={code(val.get('fullscreen_movie_ref'))} "
                             f"fullscreen_chroma_key={val.get('fullscreen_chroma_key')} "
                             f"cutin_data_asset={code(val.get('cutin_data_asset'))}")
                lines.append(f"  - combo_sounds={html_code_json(val.get('combo_sounds'))}")
                lines.append(f"  - cutins count={len(val.get('cutins') or [])}")
            elif key == "fam_scripts":
                lines.append(f"- `{key}`: summary={html_code_json(val.get('summary'))}")
                lines.append("  - se_usage_by_name: " + html_code_json(val.get("se_usage_by_name")))
                lines.append("  - run_script_targets_unresolved: " + html_code_json(val.get("run_script_targets_unresolved")))
                lines.append("  - cutin_script: " + html_code_json(val.get("cutin_script")))
            elif key == "fam_script_cutin_semantics":
                brief = {k: val[k] for k in sorted(val)
                         if k in ("combo", "combo_threshold", "condition_semantics", "condition_semantics_note",
                                  "fullscreen_movie", "fullscreen_chroma_key", "single_sounds",
                                  "fullscreen_movies", "trailing_fam_table_level_if")}
                lines.append(f"- `{key}`: " + html_code_json(brief))
                lines.append(f"  - switch_cases={html_code_json(val.get('switch_cases'))}")
                lines.append(f"  - trick_cutin_tables={html_code_json(val.get('trick_cutin_tables'))}")
            else:
                lines.append(f"- `{key}`: keys=" + ", ".join(sorted(val.keys())))
        else:
            lines.append(f"- `{key}`: {val}")
    lines.append("")
    return lines


def render_unresolved(d: dict) -> list[str]:
    lines = []
    u = d["unresolved"]
    lines.append("## 12. Unresolved items and blockers (honest limitations)")
    lines.append("")
    lines.append("Summary: " + html_code_json(u["summary"]))
    lines.append("")
    lines.append(f"### 12.1 Known semantic blockers ({len(u['known_semantic_blockers'])})")
    lines.append("")
    for i, b in enumerate(u["known_semantic_blockers"], 1):
        lines.append(f"{i}. {b}")
    lines.append("")
    lines.append(f"### 12.2 Missing or partial assets ({len(u['missing_or_partial_assets'])})")
    lines.append("")
    for x in u["missing_or_partial_assets"]:
        lines.append(f"- {code(x.get('logical_path'))} — kind={x.get('kind')} status={x.get('status')} "
                     f"confidence={x.get('confidence')}: {'; '.join(x.get('blockers') or [])}")
    lines.append("")
    lines.append(f"### 12.3 Context-dependent assets ({len(u['context_dependent_assets'])})")
    lines.append("")
    for x in u["context_dependent_assets"]:
        lines.append(f"- {code(x.get('logical_path'))} — kind={x.get('kind')} status={x.get('status')} "
                     f"confidence={x.get('confidence')}: {'; '.join(x.get('blockers') or [])}")
    lines.append("")
    lines.append(f"### 12.4 Partial / ctor-default-only command handlers ({len(u['partial_or_ctor_only_handlers'])})")
    lines.append("")
    lines.append(", ".join(code(x) for x in u["partial_or_ctor_only_handlers"]))
    lines.append("")
    lines.append("For these handlers the ctor defaults, serialized properties, asset refs and hashes are "
                 "recovered and exe-verified, but the full Execute control flow (timing/UI state branches) "
                 "is not yet modelled in `tools/gameplay/av_cue_rules.py` and is labelled "
                 "`confirmed_exe_ctor_defaults` rather than `confirmed_exe`.")
    lines.append("")
    return lines


def render_exe_verification(d: dict, verify_path: Path) -> list[str]:
    lines = []
    lines.append("## 13. Executable verification evidence")
    lines.append("")
    if not verify_path.is_file():
        lines.append("`analysis/gameplay/av_cues_exe_verification.json` is not present in this checkout; run "
                     "`python tools/gameplay/verify_av_cues_exe.py --exe <original shipping exe> --json "
                     "analysis/gameplay/av_cues_exe_verification.json` to regenerate it from the local original.")
        lines.append("")
        return lines
    v = json.loads(verify_path.read_text(encoding="utf-8"))
    lines.append("Generated by `tools/gameplay/verify_av_cues_exe.py` against the original Windows UE 5.8 "
                 "shipping executable (not committed; the tool exits 2/skips when the exe or pefile/capstone "
                 "are unavailable).")
    lines.append("")
    lines.append("Exe: " + html_code_json(v.get("exe")))
    lines.append("")
    lines.append("Summary: " + html_code_json(v.get("summary")))
    lines.append("")
    lines.append("| command | ok | fields_checked | helpers_checked | ctor | execute | execute_function_end | vtable | vtable_slot_0x2a0 |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for c in v.get("commands") or []:
        lines.append("| " + " | ".join([
            f"**{c.get('command')}**", str(c.get("ok")), str(c.get("fields_checked")),
            str(c.get("helpers_checked")), code(c.get("ctor")), code(c.get("execute")),
            code(c.get("execute_function_end")), code(c.get("vtable")), code(c.get("vtable_slot_0x2a0")),
        ]) + " |")
    lines.append("")
    lines.append("Per-command checks: " + html_code_json([
        {"command": c["command"], "checks": c.get("checks")} for c in (v.get("commands") or [])
    ]))
    lines.append("")
    return lines


def render_doc(d: dict, verify_path: Path) -> str:
    lines: list[str] = []
    lines.append("# Audio/Video Cue Semantics and Trigger Tables — Recovered (p13)")
    lines.append("")
    lines.append("Task `p13` — recovered exact audio/video cue semantics, trigger tables and real asset "
                 "mappings from the original Windows UE 5.8 shipping build of *Drunken Goddess Reflux*.")
    lines.append("")
    lines.append(f"- Schema: `{d['schema']}`; generator: `{d['generator']}` version `{d['generator_version']}`")
    lines.append(f"- Canonical JSON: `analysis/gameplay/av_cues_recovered.json` "
                 f"(machine-readable source for this document)")
    lines.append(f"- Source exe: `{d['source_exe']['file']}` size={d['source_exe']['size_bytes']} "
                 f"sha256=`{d['source_exe']['sha256']}` (not committed; original cache only)")
    lines.append(f"- Address convention: {d['source_exe']['address_convention']}")
    lines.append(f"- Provenance flags: `no_ios_port_used={d['provenance']['no_ios_port_used']}`, "
                 f"`original_game_files_committed={d['provenance']['original_game_files_committed']}`")
    lines.append("")
    lines.append("## 1. Scope and how to reproduce")
    lines.append("")
    lines.append("This package contains:")
    lines.append("")
    lines.append(f"- `analysis/gameplay/av_cues_recovered.json` — full machine-readable recovery "
                 f"({len(d['command_semantics'])} command semantics, {len(d['scripts'])} scripts, "
                 f"{len(d['cue_events'])} cue events, asset catalogs with hashes, voice links, cross-checks, "
                 "unresolved/blocker lists).")
    lines.append("- `tools/gameplay/recover_av_cues.py` — deterministic static recovery generator (JSON writer, "
                 "`--check` verifies regenerated JSON byte-for-byte).")
    lines.append("- `tools/gameplay/verify_av_cues_exe.py` — independent verification of ctor/execute/vtable "
                 "linkage and ctor default stores against the original executable (skips with exit 2 if the exe "
                 "or pefile/capstone are absent).")
    lines.append("- `tools/gameplay/av_cue_rules.py` — pure deterministic cue-selection rules recovered from "
                 "proven Execute paths (no game files needed).")
    lines.append("- `tests/gameplay/test_av_cues.py` — stdlib unittest suite covering schema, generator hash, "
                 "command defaults/addresses, selection vectors, observed script properties, asset tables and "
                 "cross-checks.")
    lines.append("- `docs/gameplay/av_cues_recovered.md` — this document, rendered deterministically by "
                 "`tools/gameplay/render_av_cues_doc.py`.")
    lines.append("")
    lines.append("Commands (run from the repository root):")
    lines.append("")
    lines.append("```powershell")
    lines.append("python tools/gameplay/recover_av_cues.py --check")
    lines.append("python tools/gameplay/verify_av_cues_exe.py --exe C:\\dgps4-cache\\original\\PUKEY_GODDESS_SHOT_TRICK\\Binaries\\Win64\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe --json analysis/gameplay/av_cues_exe_verification.json")
    lines.append("python tests/gameplay/test_av_cues.py -v")
    lines.append("python tools/gameplay/render_av_cues_doc.py --check")
    lines.append("```")
    lines.append("")

    lines.append("## 2. Evidence and confidence levels")
    lines.append("")
    for k, v in sorted(d["evidence_levels"].items()):
        lines.append(f"- `{k}`: {v}")
    lines.append("")
    cc = d["cross_checks"]
    lines.append("Recovery totals from `cross_checks`:")
    lines.append("")
    lines.append(f"- scripts: {cc['scripts_total']} total, {cc['scripts_with_cue_events']} with AV cue "
                 f"events, {len(cc['scripts_without_cue_events'])} without")
    lines.append(f"- cue events: {cc['cue_events_total']} total; "
                 f"{cc['cue_events_with_asset_refs']} with asset refs; "
                 f"{cc['cue_events_with_context_refs']} with context-dependent refs; "
                 f"{cc['cue_events_with_unresolved_refs']} with unresolved refs; "
                 f"{cc['cue_events_control_only']} control-only")
    lines.append("- counts by command: " + ", ".join(
        f"`{k}`={v}" for k, v in sorted(cc["counts_by_command"].items())))
    lines.append("- counts by av_kind: " + ", ".join(
        f"`{k}`={v}" for k, v in sorted(cc["counts_by_av_kind"].items())))
    lines.append("- counts by action: " + ", ".join(
        f"`{k}`={v}" for k, v in sorted(cc["counts_by_action"].items())))
    lines.append("- ref counts by kind: " + ", ".join(
        f"`{k}`={v}" for k, v in sorted(cc["event_ref_kind_counts"].items())))
    lines.append("- ref counts by status: " + ", ".join(
        f"`{k}`={v}" for k, v in sorted(cc["event_ref_status_counts"].items())))
    lines.append(f"- asset table counts: " + ", ".join(
        f"`{k}`={v}" for k, v in sorted(cc["asset_tables"].items())))
    lines.append("")
    lines.append(f"### 2.1 Inputs ({len(d['inputs'])} manifests, hashes recorded in JSON)")
    lines.append("")
    lines.append("| input | bytes | sha256 |")
    lines.append("|---|---|---|")
    for inp in d["inputs"]:
        lines.append(f"| {code(inp['path'])} | {inp['bytes']} | {code(inp['sha256'])} |")
    lines.append("")

    lines.append("## 3. Script traversal method")
    lines.append("")
    lines.append("The generator traverses each decoded EventScript from its root export through the actual "
                 "execution-order export indices recovered in `story_bundle.json`, collecting every "
                 "top-level AV command export in execution order. It cross-checks that the count of AV-class "
                 "exports equals the count visited (no orphan AV exports) and that each script's root command "
                 "sequence matches its execution order (`cross_checks.traversal_checks`: "
                 f"scripts_scanned={cc['traversal_checks'].get('scripts_scanned')}, "
                 f"av_exports_visited={cc['traversal_checks'].get('av_exports_visited')}/"
                 f"{cc['traversal_checks'].get('av_exports_total')}, "
                 f"orphan_av_exports={cc['traversal_checks'].get('orphan_av_exports')}, "
                 f"root_mismatches={cc['traversal_checks'].get('root_commands_mismatch_count')}). Each event "
                 "merges serialized observed properties over recovered ctor defaults; `defaulted_properties` "
                 "records every defaulted field.")
    lines.append("")

    lines.append(f"## 4. Command semantics ({len(d['command_semantics'])} AV commands)")
    lines.append("")
    lines.extend(render_command_sections(d))
    lines.extend(render_video_rules(d))

    lines.append("## 6. Observed command distribution and defaults applied")
    lines.append("")
    lines.append("| command | events | av_kind | action | channels | observed values / defaulted field highlights |")
    lines.append("|---|---|---|---|---|---|")
    for cmd in sorted(d["command_semantics"]):
        spec = d["command_semantics"][cmd]
        evs = [e for e in d["cue_events"] if e["command"] == cmd]
        keys = sorted({k for e in evs for k in e["effective_properties"]})
        obs_parts = []
        for k in keys:
            vals = Counter(json.dumps(e["effective_properties"].get(k), sort_keys=True, ensure_ascii=True)
                           for e in evs)
            if len(vals) <= 6:
                rendered = ", ".join(f"{json.loads(v)}x{n}" for v, n in sorted(vals.items()))
            else:
                rendered = f"{len(vals)} distinct values"
            obs_parts.append(f"{k}: {rendered}")
        defaulted = Counter(k for e in evs for k in (e.get("defaulted_properties") or []))
        if defaulted:
            obs_parts.append("defaulted: " + ", ".join(
                f"{k}={v}" for k, v in sorted(defaulted.items())))
        lines.append("| " + " | ".join([
            f"**{cmd}**", str(len(evs)), cell(spec["av_kind"]), cell(spec["action"]),
            cell(", ".join(spec["channels"])), cell("; ".join(obs_parts)),
        ]) + " |")
    lines.append("")

    lines.extend(render_assets(d))
    lines.extend(render_voice_links(d))
    lines.extend(render_script_tables(d))
    lines.extend(render_cross_checks(d))
    lines.extend(render_non_script(d))
    lines.extend(render_unresolved(d))
    lines.extend(render_exe_verification(d, verify_path))

    lines.append("## 14. Handoff notes")
    lines.append("")
    lines.append("- Use `analysis/gameplay/av_cues_recovered.json` as the authoritative cue/asset manifest: "
                 "`scripts[]` indexes scripts, `cue_events[]` holds every event with `node_id`, export/branch "
                 "trail, effective properties and `asset_refs[]`; `assets` holds per-kind catalogs; "
                 "`non_script_cue_sources` holds SoundCue/chooser/Fam/StaffRoll context.")
    lines.append("- Runtime cue selection logic proven from the exe is implemented in "
                 "`tools/gameplay/av_cue_rules.py` and tested deterministically in "
                 "`tests/gameplay/test_av_cues.py`; do not invent selection logic for the "
                 f"{len(d['unresolved']['partial_or_ctor_only_handlers'])} ctor-only handlers until their "
                 "Execute control flow is decoded further.")
    lines.append("- Confirmed runtime-facing audio facts: `PlaySE` plays a simple one-shot through "
                 "`0x144d4ec80` only when Name empty/FadeIn<=0/Sound loop flag false/keep false (104 of 116 "
                 "script uses), otherwise extended `0x144d4e820`; fast-forward skip drops plain one-shots and "
                 "forces FadeIn=0 for loop/named/keep cues. `PlayBGM` binds to script lifetime unless "
                 "`bKeepAfterScriptEnd=true`; skip forces both fades to 0; fade values are clamped >=0. "
                 "`SetBGMVolume` only blocks when `Wait=true && Duration>0` (no script uses Wait=true). "
                 "`PlayFullscreenMovie` exports all use `Wait=false`; `WaitFullscreenMovie` blocks only with "
                 "active handle != 0; `HideFullscreenMovie` does not stop playback; `PauseMovie` has no resume "
                 "command; `WaitMovieTime` is media-time sync (not wall-clock sleep).")
    lines.append("- Real asset outputs: PCM s16le waves in `audio_fragment.json` (769 cue-referenced waves, "
                 "all SHA-256 matched, 0 mismatches); prepared movies `/app0/movies/movie_XX.mp4` "
                 "(85 passed, action fragment SHA-256/raw_size matched) and uniform720 "
                 "`/app0/assets/video/movie_XX.mp4` (85 entries, 1280x720 H.264/AAC, 84 with audio).")
    u = d["unresolved"]
    lines.append(f"- Remaining honest gaps: see section 12 ({len(u['partial_or_ctor_only_handlers'])} partial "
                 f"Execute handlers, {len(u['known_semantic_blockers'])} semantic blockers, "
                 f"{len(u['context_dependent_assets'])} context-dependent asset refs, "
                 f"{len(u['missing_or_partial_assets'])} missing/partial assets, "
                 f"{u['summary']['missing_voice_text_keys']} missing voice text keys, 1 path-only LevelSequence; "
                 "auto text-key voice mapping is a name-convention hypothesis, not instruction-proven).")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", default=str(DEFAULT_JSON))
    ap.add_argument("--verify-json", default=str(DEFAULT_VERIFY))
    ap.add_argument("--output", default=str(DEFAULT_OUT))
    ap.add_argument("--check", action="store_true",
                    help="fail if the existing output file differs from the rendered document")
    args = ap.parse_args(argv)
    d = json.loads(Path(args.json).read_text(encoding="utf-8"))
    rendered = render_doc(d, Path(args.verify_json))
    data = (rendered + "\n").encode("utf-8")
    out = Path(args.output)
    if args.check:
        if not out.is_file():
            print(f"MISSING {out}")
            return 1
        if out.read_bytes() != data:
            print(f"MISMATCH {out} (re-render with tools/gameplay/render_av_cues_doc.py)")
            return 1
        print(f"OK {out} bytes={len(data)} sha256={__import__('hashlib').sha256(data).hexdigest()}")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"WROTE {out} bytes={len(data)} sha256={__import__('hashlib').sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
