#!/usr/bin/env python3
"""fix01 helper agent-46: independent original P01-E reference extraction.

Reads the committed ORIGINAL shipping-exe capture evidence from a candidate
tree (``analysis/rev/captures/p49/boot_title/*``, ``analysis/parity/p89_live_capture_a34/*``,
``analysis/rev/captures/trace.jsonl`` p02) and writes a compact machine-readable
reference JSON that the fix01 parity verifier (``verify_boot_parity.py``) and the
report cite.

It does NOT re-capture the original game and never copies PNG/PPM captures or
game media into git.  PNG bytes are base64-decoded in memory only to verify the
committed SHA-256 values and (for the five boot-stage shots of p49) to
independently recompute the frame luma statistics from pixels using the same
BT.709 integer approximation as the original capture driver
(``tools/rev/capture/p49_capture.py::frame_stats``).

Usage:
  python tools/ps4/fix01/agent46/extract_original_reference.py \
      --cand-root <candidate-worktree> \
      --out reports/evidence/fix01/agent46/original_p01e_reference.json
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import pathlib
import struct
import sys
import zlib

SCHEMA = "dgps4.fix01.original_p01e_reference/1"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_record(path: pathlib.Path, *, base: pathlib.Path | None = None) -> dict:
    rec = {
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }
    if base is not None:
        try:
            rec["path"] = path.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            rec["path"] = path.name
    else:
        rec["path"] = path.name
    return rec


def load_json(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_jsonl(path: pathlib.Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def decode_png(data: bytes) -> tuple[int, int, int, bytes]:
    """Minimal non-interlaced 8-bit PNG decoder returning (w, h, channels, raw)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos = 8
    idat = bytearray()
    w = h = bit_depth = color_type = interlace = None
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, bit_depth, color_type, _cm, _fm, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if bit_depth != 8 or interlace != 0 or color_type not in (2, 6):
        raise ValueError(f"unsupported PNG bit_depth={bit_depth} color_type={color_type} interlace={interlace}")
    bpp = 3 if color_type == 2 else 4
    raw = zlib.decompress(bytes(idat))
    stride = w * bpp
    if len(raw) != h * (stride + 1):
        raise ValueError("unexpected decompressed PNG size")
    out = bytearray(h * stride)
    prev = bytearray(stride)
    in_pos = 0
    for y in range(h):
        ftype = raw[in_pos]
        in_pos += 1
        row = raw[in_pos:in_pos + stride]
        in_pos += stride
        cur = bytearray(stride)
        if ftype == 0:
            cur[:] = row
        elif ftype == 1:
            for i in range(bpp):
                cur[i] = row[i]
            for i in range(bpp, stride):
                cur[i] = (row[i] + cur[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                cur[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(bpp):
                cur[i] = (row[i] + (prev[i] >> 1)) & 0xFF
            for i in range(bpp, stride):
                cur[i] = (row[i] + ((cur[i - bpp] + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(bpp):
                cur[i] = (row[i] + prev[i]) & 0xFF
            for i in range(bpp, stride):
                a = cur[i - bpp]
                b = prev[i]
                c = prev[i - bpp]
                p = a + b - c
                pa = p - a
                if pa < 0:
                    pa = -pa
                pb = p - b
                if pb < 0:
                    pb = -pb
                pc = p - c
                if pc < 0:
                    pc = -pc
                if pa <= pb and pa <= pc:
                    pr = a
                elif pb <= pc:
                    pr = b
                else:
                    pr = c
                cur[i] = (row[i] + pr) & 0xFF
        else:
            raise ValueError(f"bad PNG filter {ftype}")
        out[y * stride:(y + 1) * stride] = cur
        prev = cur
    return w, h, bpp, bytes(out)


def pixel_stats(png_bytes: bytes) -> dict:
    """Full-frame + sample_step=2 stats matching p49_capture.frame_stats."""
    w, h, bpp, raw = decode_png(png_bytes)
    sum_r = sum_g = sum_b = 0
    # sample_step=2 grid, same integer luma as p49_capture.py
    lit_n = 0
    sumsq = 0.0
    lsum = 0
    n = 0
    for y in range(0, h, 2):
        base = y * w * bpp
        for x in range(0, w, 2):
            o = base + x * bpp
            r, g, b = raw[o], raw[o + 1], raw[o + 2]
            luma = (77 * r + 150 * g + 29 * b) >> 8
            lsum += luma
            sumsq += luma * luma
            if luma > 24:
                lit_n += 1
            n += 1
    mean = lsum / n
    var = max(0.0, sumsq / n - mean * mean)
    # full-frame float luma (BT.709 weights)
    fl = 0.0
    fsumsq = 0.0
    flit = 0
    nf = w * h
    for y in range(0, h):
        base = y * w * bpp
        for x in range(w):
            o = base + x * bpp
            r, g, b = raw[o], raw[o + 1], raw[o + 2]
            sum_r += r
            sum_g += g
            sum_b += b
            l = 0.2126 * r + 0.7152 * g + 0.0722 * b
            fl += l
            fsumsq += l * l
            if l > 24:
                flit += 1
    fmean = fl / nf
    fvar = max(0.0, fsumsq / nf - fmean * fmean)
    return {
        "width": w,
        "height": h,
        "channels": bpp,
        "frame_stats_step2": {
            "mean_luma": round(mean, 3),
            "std_luma": round(var ** 0.5, 3),
            "lit_ratio": round(lit_n / n, 5),
            "sample_step": 2,
        },
        "full_frame_stats_bt709": {
            "mean_rgb": [round(sum_r / nf, 3), round(sum_g / nf, 3), round(sum_b / nf, 3)],
            "mean_luma": round(fmean, 3),
            "std_luma": round(fvar ** 0.5, 3),
            "lit_ratio_gt24": round(flit / nf, 5),
        },
    }


STAGE_BY_SHOT = {
    "01_lang_select": "language_select",
    "03_legal_notice": "legal_notice",
    "04_splash_alliance": "logo_white_card",
    "04b_boot_video_card": "logo_video_card",
    "05_title": "title",
    "06_settings_general": "settings_general",
    "07_settings_sound": "settings_sound",
    "08_settings_language": "settings_language",
    "09_title_after_settings": "title_after_settings",
    "10_difficulty": "difficulty",
    "11_opening_quote": "opening_quote",
    "12_opening_cutscene": "opening_cutscene",
}

SIG_TO_STAGE = {
    "01_lang_select": "language_select",
    "03_legal_notice": "legal_notice",
    "05_title": "title",
    "06_settings_general": "settings_general",
    "07_settings_sound": "settings_sound",
    "08_settings_language": "settings_language",
    "10_difficulty": "difficulty",
    "11_opening_quote": "opening_quote",
}


def classify_wait_done(rec: dict, prev_stage: str | None) -> str | None:
    op = rec.get("op")
    if op == "wait_nonblack":
        return "first_nonblack"
    if op == "wait_any_sig":
        return SIG_TO_STAGE.get(rec.get("name", ""))
    if op == "wait_nearest_sig":
        return SIG_TO_STAGE.get(rec.get("target", ""))
    if op == "wait_change":
        luma = rec.get("mean_luma")
        if isinstance(luma, (int, float)) and luma >= 200.0:
            return "logo_white_card"
        if prev_stage == "logo_white_card":
            return "logo_video_card"
        if prev_stage == "opening_quote":
            return "opening_cutscene"
        return "visual_change"
    if op == "wait_color":
        return "hover_highlight"
    return op


def input_role(rec: dict, next_obs: str | None) -> str:
    action = rec.get("action")
    if action == "mouse":
        if rec.get("button") == "none":
            return "language_select_hover_confirm"
        mapping = {
            "language_select->legal_notice": "language_select_confirm_click",
            "logo_video_card->title": "logo_skip_click",
            "title->settings_general": "title_open_settings",
            "settings_general->settings_sound": "settings_sound_tab",
            "settings_sound->settings_language": "settings_language_tab",
            "settings_language->title_after_settings": "settings_close",
            "settings_language->title": "settings_close",
            "title_after_settings->difficulty": "title_new_game",
            "difficulty->opening_quote": "difficulty_confirm",
        }
        return mapping.get(f"{rec.get('prev_stage')}->{next_obs}", f"mouse_click_to_{next_obs}")
    if action == "key":
        key = rec.get("key")
        if key == "ENTER":
            if next_obs == "logo_white_card":
                return "legal_notice_dismiss_enter"
            return f"key_enter_to_{next_obs}"
        if key == "SPACE":
            return f"key_space_to_{next_obs}"
        return f"key_{str(key).lower()}_to_{next_obs}"
    return f"{action}_to_{next_obs}"


def extract_capture(
    *,
    cand_root: pathlib.Path,
    name: str,
    role: str,
    trace_path: pathlib.Path,
    env_path: pathlib.Path | None,
    manifest_path: pathlib.Path | None,
    shots_dir: pathlib.Path | None,
    decode_stage_shots: bool,
    expected_png_stats: bool = True,
) -> dict:
    rows = load_jsonl(trace_path)
    launch_t = None
    for r in rows:
        if r.get("type") == "process_launch":
            launch_t = r.get("t_ms")
            break
    if launch_t is None:
        raise ValueError(f"{trace_path}: no process_launch record")
    out: dict = {
        "role": role,
        "trace": file_record(trace_path, base=cand_root),
        "records": len(rows),
        "launch_anchor_t_ms": launch_t,
        "anchors": {},
        "stages": [],
        "inputs": [],
        "screenshots": [],
        "timeline": [],
    }
    if env_path and env_path.exists():
        env = load_json(env_path)
        out["env"] = file_record(env_path, base=cand_root)
        out["env"].update({
            "host": env.get("host"),
            "windows": env.get("windows"),
            "exe": env.get("exe"),
            "exe_sha256": env.get("exe_sha256"),
            "exe_bytes": env.get("exe_bytes"),
            "game_args": env.get("game_args"),
            "capture_method": env.get("capture_method"),
            "fresh_userdata": env.get("fresh_userdata"),
            "captured_utc": env.get("captured_utc"),
        })
    if manifest_path and manifest_path.exists():
        man = load_json(manifest_path)
        out["manifest"] = file_record(manifest_path, base=cand_root)
        out["manifest"].update({
            "name": man.get("name"),
            "description": man.get("description"),
            "exe_sha256": man.get("exe_sha256"),
            "exe_bytes": man.get("exe_bytes"),
            "game_args": man.get("game_args"),
            "fresh_userdata": man.get("fresh_userdata"),
            "host": man.get("host"),
            "shot_count": man.get("shot_count"),
            "total_png_bytes": man.get("total_png_bytes"),
            "run_result": man.get("run_result"),
        })
        tr = man.get("trace") or {}
        if tr.get("sha256"):
            out["manifest"]["trace_sha_matches"] = tr.get("sha256") == out["trace"]["sha256"]
            out["manifest"]["trace_records_match"] = tr.get("records") == len(rows)

    shots_by_tag: dict[str, dict] = {}
    prev_stage_for_role: str | None = None
    stage_seen: dict[str, dict] = {}
    pending_inputs: list[dict] = []
    for idx, r in enumerate(rows):
        t = r.get("type")
        t_ms = r.get("t_ms")
        rel = None if t_ms is None or launch_t is None else t_ms - launch_t
        if t == "session_start":
            out["anchors"]["session_start"] = {
                "raw_ms": t_ms, "exe_sha256": r.get("exe_sha256"),
                "game_args": r.get("game_args"), "fresh_userdata": r.get("fresh_userdata"),
                "exe": r.get("exe"),
            }
        elif t in ("userdata_reset", "window_found", "window_positioned"):
            keep = {k: v for k, v in r.items() if k not in ("schema", "seq", "ts_utc", "type", "t_ms")}
            keep["raw_ms"] = t_ms
            keep["rel_launch_ms"] = rel
            out["anchors"][t] = keep
        elif t == "wait_done":
            stage = classify_wait_done(r, prev_stage_for_role)
            ev = {
                "raw_ms": t_ms, "rel_launch_ms": rel,
                "op": r.get("op"), "stage": stage,
                "elapsed_ms": r.get("elapsed_ms"),
            }
            if r.get("mean_luma") is not None:
                ev["mean_luma"] = r.get("mean_luma")
                ev["std_luma"] = r.get("std_luma")
                ev["lit_ratio"] = r.get("lit_ratio")
            if r.get("mad") is not None:
                ev["mad"] = r.get("mad")
            if r.get("name") or r.get("target"):
                ev["target"] = r.get("name") or r.get("target")
            out["timeline"].append({"rel_launch_ms": rel, "kind": "observed", **{k: v for k, v in ev.items() if k != "rel_launch_ms"}})
            if stage and stage not in ("hover_highlight", "visual_change"):
                if stage not in stage_seen:
                    stage_seen[stage] = {"stage": stage, "first_observed_rel_ms": rel,
                                         "first_observed_raw_ms": t_ms, "observations": []}
                    out["stages"].append(stage_seen[stage])
                stage_seen[stage]["observations"].append(ev)
            # resolve pending input roles against next observed wait_done
            for pin in pending_inputs:
                if pin["next_observed"] is None:
                    pin["next_observed"] = stage or r.get("op")
                    pin["semantic"] = input_role(pin, pin["next_observed"])
            if stage and stage not in ("first_nonblack", "hover_highlight", "visual_change", "screenshot"):
                prev_stage_for_role = stage
        elif t == "screenshot":
            tag = r.get("tag")
            rec = {
                "tag": tag,
                "stage": STAGE_BY_SHOT.get(tag, tag),
                "raw_ms": t_ms, "rel_launch_ms": rel,
                "png_sha256": r.get("png_sha256"), "png_bytes": r.get("png_bytes"),
                "width": r.get("width"), "height": r.get("height"),
                "trace_stats": r.get("stats"),
                "state": r.get("state"), "note": r.get("note"),
            }
            base = shots_dir / (pathlib.Path(r.get("file", "")).name + ".b64") if shots_dir else None
            if base and base.exists():
                png = base64.b64decode(base.read_text(encoding="utf-8"))
                rec["decoded_sha256"] = sha256_bytes(png)
                rec["decoded_bytes"] = len(png)
                rec["decoded_matches_trace"] = rec["decoded_sha256"] == r.get("png_sha256")
                sidecar = base.with_suffix("")  # drop .b64 -> .png.sha256
                if sidecar.exists():
                    side = sidecar.read_text(encoding="utf-8").strip().split()[0]
                    rec["sidecar_sha256"] = side
                    rec["sidecar_matches"] = side == rec["decoded_sha256"]
                if decode_stage_shots and tag in STAGE_BY_SHOT and STAGE_BY_SHOT[tag] in (
                    "language_select", "legal_notice", "logo_white_card", "logo_video_card", "title"
                ):
                    st = pixel_stats(png)
                    rec["decoded_pixel_stats"] = st
                    if expected_png_stats and r.get("stats"):
                        rec["decoded_stats_match_trace"] = (
                            st["frame_stats_step2"]["mean_luma"] == r["stats"].get("mean_luma")
                            and st["frame_stats_step2"]["std_luma"] == r["stats"].get("std_luma")
                            and st["frame_stats_step2"]["lit_ratio"] == r["stats"].get("lit_ratio")
                        )
            out["screenshots"].append(rec)
            shots_by_tag[tag] = rec
            out["timeline"].append({
                "rel_launch_ms": rel, "kind": "screenshot", "tag": tag,
                "stage": rec["stage"], "mean_luma": (rec.get("trace_stats") or {}).get("mean_luma"),
            })
            st = STAGE_BY_SHOT.get(tag)
            if st in stage_seen:
                stage_seen[st].setdefault("shot", rec)
        elif t == "input":
            prev = prev_stage_for_role
            pin = {
                "order": len(out["inputs"]) + 1,
                "raw_ms": t_ms, "rel_launch_ms": rel,
                "action": r.get("action"), "key": r.get("key"), "vk": r.get("vk"),
                "button": r.get("button"), "x": r.get("x"), "y": r.get("y"),
                "screen_x": r.get("screen_x"), "screen_y": r.get("screen_y"),
                "prev_stage": prev, "next_observed": None, "semantic": None,
            }
            if r.get("action") != "mouse" or r.get("button") != "none":
                pending_inputs.append(pin)
            else:
                pin["next_observed"] = "hover_highlight"
                pin["semantic"] = "language_select_hover_confirm"
            out["inputs"].append(pin)
            out["timeline"].append({
                "rel_launch_ms": rel, "kind": "input", "action": r.get("action"),
                "key": r.get("key"), "button": r.get("button"),
                "x": r.get("x"), "y": r.get("y"),
            })
    # attach elapsed to next stage observation
    ordered = out["stages"]
    for i, st in enumerate(ordered):
        if i + 1 < len(ordered):
            st["until_next_observed_ms"] = ordered[i + 1]["first_observed_rel_ms"] - st["first_observed_rel_ms"]
    # resolve any remaining pending roles using the last known stage
    for pin in pending_inputs:
        if pin["next_observed"] is None:
            pin["next_observed"] = prev_stage_for_role
            pin["semantic"] = input_role(pin, pin["next_observed"])
    out["first_visible_frame"] = {
        "stage": "language_select",
        "shot_tag": "01_lang_select",
        "shot_rel_launch_ms": shots_by_tag.get("01_lang_select", {}).get("rel_launch_ms"),
        "mean_luma": (shots_by_tag.get("01_lang_select", {}).get("trace_stats") or {}).get("mean_luma"),
        "png_sha256": shots_by_tag.get("01_lang_select", {}).get("png_sha256"),
        "width": 960,
        "height": 540,
        "evidence": "first non-black stage after fresh launch; user-gated (no auto-advance)",
    }
    # verify all decoded PNG hashes where available
    out["screenshots_verified"] = sum(1 for s in out["screenshots"] if s.get("decoded_matches_trace"))
    out["screenshots_present_in_tree"] = sum(1 for s in out["screenshots"] if "decoded_sha256" in s)
    return out


def extract_p02(cand_root: pathlib.Path) -> dict:
    trace_path = cand_root / "analysis/rev/captures/trace.jsonl"
    rows = load_jsonl(trace_path)
    launch = next(r["t_ms"] for r in rows if r.get("type") == "process_launch")
    shots = []
    for r in rows:
        if r.get("type") == "screenshot":
            shots.append({
                "rel_launch_ms": r.get("t_ms", 0) - launch,
                "tag": r.get("tag"),
                "mean_luma": (r.get("stats") or {}).get("mean_luma"),
                "std_luma": (r.get("stats") or {}).get("std_luma"),
                "lit_ratio": (r.get("stats") or {}).get("lit_ratio"),
                "png_sha256": r.get("png_sha256"),
                "png_bytes": r.get("png_bytes"),
                "note": r.get("note", ""),
            })
    return {
        "role": "supplementary_corroboration_unclosed_loop",
        "trace": file_record(trace_path, base=cand_root),
        "records": len(rows),
        "launch_anchor_t_ms": launch,
        "limitation": "older unclosed-loop 960x540 run; sleeps/wall timings are not comparable to the closed-loop p49/a34 captures; screenshots are not committed in the candidate tree",
        "screenshots": shots,
        "boot_segment_shots": [s for s in shots if s["tag"] in (
            "probe_01", "probe_02", "after_lang_confirm", "after_splash_wait",
            "after_splash_wait2", "video_05", "video_06", "video_07", "video_08",
            "settings_from_title",
        )],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--original-exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    args = ap.parse_args()
    cand = pathlib.Path(args.cand_root).resolve()

    p49_dir = cand / "analysis/rev/captures/p49/boot_title"
    a34_dir = cand / "analysis/parity/p89_live_capture_a34"
    p49 = extract_capture(
        cand_root=cand, name="p49_boot_title", role="primary",
        trace_path=p49_dir / "trace.jsonl",
        env_path=p49_dir / "env.json",
        manifest_path=p49_dir / "manifest.json",
        shots_dir=p49_dir / "shots",
        decode_stage_shots=True,
    )
    a34 = extract_capture(
        cand_root=cand, name="a34_replicate", role="replicate",
        trace_path=a34_dir / "trace.jsonl",
        env_path=a34_dir / "env.json",
        manifest_path=None,
        shots_dir=None,
        decode_stage_shots=False,
    )
    p02 = extract_p02(cand)

    exe_sha_expected = p49.get("env", {}).get("exe_sha256")
    local_exe = pathlib.Path(args.original_exe)
    exe_check = {
        "expected_sha256": exe_sha_expected,
        "expected_bytes": p49.get("env", {}).get("exe_bytes"),
        "local_cache_path": str(local_exe),
        "local_present": local_exe.exists(),
    }
    if local_exe.exists():
        exe_check["local_sha256"] = sha256_file(local_exe)
        exe_check["local_bytes"] = local_exe.stat().st_size
        exe_check["verified"] = (
            exe_check["local_sha256"] == exe_check["expected_sha256"]
            and exe_check["local_bytes"] == exe_check["expected_bytes"]
        )

    golden_path = cand / "tools/parity/goldens/originals/p49/p49.boot_title.jsonl"
    golden = None
    if golden_path.exists():
        grows = load_jsonl(golden_path)
        golden = {
            **file_record(golden_path, base=cand),
            "records": len(grows),
            "keyboard_inputs": [r for r in grows if r.get("type") == "input" and r.get("device") == "keyboard"],
            "mouse_inputs": [r for r in grows if r.get("type") == "input" and r.get("device") == "mouse"],
        }

    def stage_map(cap: dict) -> dict:
        return {s["stage"]: s for s in cap["stages"]}

    p49s = stage_map(p49)
    a34s = stage_map(a34)
    p49i = {i["semantic"]: i for i in p49["inputs"] if i.get("semantic")}
    a34i = {i["semantic"]: i for i in a34["inputs"] if i.get("semantic")}

    timing = {
        "note": "All values are rel_launch_ms measured on the ORIGINAL Windows-2022Server WARP software-rendered capture (not PS4 hardware timings). Host port ticks are simulated fixed-step time and are NOT directly comparable to WARP wall latency; compare order/input gating/anchors only.",
        "p49": {
            "first_nonblack_ms": stage_seen_ms(p49, "first_nonblack"),
            "language_select_ms": stage_seen_ms(p49, "language_select"),
            "language_select_confirm_click_ms": p49i.get("language_select_confirm_click", {}).get("rel_launch_ms"),
            "legal_notice_ms": stage_seen_ms(p49, "legal_notice"),
            "legal_notice_dismiss_enter_ms": p49i.get("legal_notice_dismiss_enter", {}).get("rel_launch_ms"),
            "logo_white_card_ms": stage_seen_ms(p49, "logo_white_card"),
            "logo_video_card_ms": stage_seen_ms(p49, "logo_video_card"),
            "logo_skip_click_ms": p49i.get("logo_skip_click", {}).get("rel_launch_ms"),
            "title_ms": stage_seen_ms(p49, "title"),
            "opening_quote_ms": stage_seen_ms(p49, "opening_quote"),
            "cutscene_space_ms": p49i.get("key_space_to_opening_cutscene", {}).get("rel_launch_ms"),
        },
        "a34": {
            "first_nonblack_ms": stage_seen_ms(a34, "first_nonblack"),
            "language_select_ms": stage_seen_ms(a34, "language_select"),
            "language_select_confirm_click_ms": a34i.get("language_select_confirm_click", {}).get("rel_launch_ms"),
            "legal_notice_ms": stage_seen_ms(a34, "legal_notice"),
            "legal_notice_dismiss_enter_ms": a34i.get("legal_notice_dismiss_enter", {}).get("rel_launch_ms"),
            "logo_white_card_ms": stage_seen_ms(a34, "logo_white_card"),
            "logo_video_card_ms": stage_seen_ms(a34, "logo_video_card"),
            "logo_skip_click_ms": a34i.get("logo_skip_click", {}).get("rel_launch_ms"),
            "title_ms": stage_seen_ms(a34, "title"),
            "opening_quote_ms": stage_seen_ms(a34, "opening_quote"),
            "cutscene_space_ms": a34i.get("key_space_to_opening_cutscene", {}).get("rel_launch_ms"),
        },
    }

    contract = {
        "derivation": "p49/a34 observed order/inputs + agent-7 par01 cross-review adjudication (white Alliance Arts card is the opening ~1.75 s of localized T_PRERENDER_OP_* movie, not a separate splash asset) + agent-50 M1-M10 mismatch list",
        "fresh_launch_visible_sequence": ["language_select", "boot_notice", "boot_logo", "title"],
        "legacy_visible_sequence_in_par01_terms": ["language_select", "legal_notice", "logo_white_card", "logo_video_card", "title"],
        "invisible_bootstrap_states": ["boot_checks", "loading"],
        "bootstrap_rule": "boot_checks/loading may exist as internal transient states but must not be the first rendered/presented frame; synchronous tick-1 loading must land in language_select before any frame is presented",
        "splash_rule": {
            "standalone_state_required": False,
            "identity": "opening white Alliance Arts card of localized logo movie T_PRERENDER_OP_EN/JP/SC.mp4 (~1.75 s at 24 fps = frames 1..43); no separate splash asset exists in original pak",
            "port_status_note": "host boot slice uses metadata-only media timer (payload_present=false); real decode/presentation tracked under fix09 and host/console parity. Do not encode the 0.1 s synthetic splash_seconds or <=9.3 s WARP white-card stall as a timing target.",
        },
        "user_gating": [
            {"state": "language_select", "requires": "explicit confirm user input; no auto-confirm without input", "original_evidence": "p49 hover 37374 ms + click 40591 ms; a34 hover 38270 ms + click 41197 ms; no advance before click"},
            {"state": "boot_notice", "requires": "explicit confirm/cancel user input after min input gate; no auto-advance on 0.75 s hold", "original_evidence": "p49 ENTER 43228 ms (notice observed 41467 ms); a34 ENTER 43844 ms (notice observed 42033 ms); original WB_Boot Start notice_timeline 0.5 s fade-in + 4.5 s hold + 0.5 s fade-out = 5.5 s, no observed auto-advance"},
            {"state": "boot_logo", "requires": "finish (duration 40.541667 s) or explicit skip user input; skip only after min input gate", "original_evidence": "p49 Skip click (878,514) 61549 ms; a34 Skip click 65709 ms; real movie 973 frames 40.541667 s"},
        ],
        "input_semantics": [
            {"original_input": "mouse click Confirm on Language Select", "port_event": "confirm while state language_select", "expected_transition": "language_select -> boot_notice (fresh first run)", "original_p49_rel_ms": p49i.get("language_select_confirm_click", {}).get("rel_launch_ms"), "original_a34_rel_ms": a34i.get("language_select_confirm_click", {}).get("rel_launch_ms")},
            {"original_input": "ENTER to dismiss Legal Notice", "port_event": "confirm while state boot_notice", "expected_transition": "boot_notice -> boot_logo", "original_p49_rel_ms": p49i.get("legal_notice_dismiss_enter", {}).get("rel_launch_ms"), "original_a34_rel_ms": a34i.get("legal_notice_dismiss_enter", {}).get("rel_launch_ms")},
            {"original_input": "Skip click (878,514) on logo movie", "port_event": "confirm/cancel while state boot_logo", "expected_transition": "boot_logo -> title", "original_p49_rel_ms": p49i.get("logo_skip_click", {}).get("rel_launch_ms"), "original_a34_rel_ms": a34i.get("logo_skip_click", {}).get("rel_launch_ms")},
            {"original_input": "SPACE on opening quote (post-Title flow)", "port_event": "confirm while state opening_quote/cutscene (NOT Title New Game)", "expected_transition": "opening_quote -> opening_cutscene", "original_p49_rel_ms": p49i.get("key_space_to_opening_cutscene", {}).get("rel_launch_ms"), "original_a34_rel_ms": a34i.get("key_space_to_opening_cutscene", {}).get("rel_launch_ms")},
        ],
        "first_visible_frame": {
            "state": "language_select",
            "dimensions": [960, 540],
            "original_mean_luma": {
                "p49_shot_01": (p49.get("first_visible_frame") or {}).get("mean_luma"),
                "a34_shot_01": (a34.get("first_visible_frame") or {}).get("mean_luma"),
                "p02_probe_02": next((s["mean_luma"] for s in p02["screenshots"] if s["tag"] == "probe_02"), None),
            },
            "original_png_sha256": {
                "p49_shot_01": (p49.get("first_visible_frame") or {}).get("png_sha256"),
                "a34_shot_01": (a34.get("first_visible_frame") or {}).get("png_sha256"),
            },
            "host_luma_band": [3.0, 16.0],
            "host_rule": "port software framebuffer must be 960x540, non-black, rendered in language_select (not loading), luma consistent with the dark language-select screen (~7-8 observed original) and clearly distinct from the baseline loading frame (luma 34.612)",
            "baseline_port_loading_frame": {
                "state": "loading", "sha256": "6085683dcacf08c27dc66c5d83ab8ca90421eafd234bfcadc07855ee523c5bc5",
                "mean_luma": 34.612, "draws": 38, "tris": 76,
            },
        },
        "real_movie_and_console_pending": [
            "M8: host boot slice logo playback is metadata-only (payload_present=false, summary_video videos=0); real decoded logo movie frame 0 white card is tracked by fix09 and cannot pass on this branch.",
            "M9: PS4 GNM first presented frame / console timing / persistence wiring is source-derived only and BLOCKED without PS4 hardware.",
            "Host software framebuffer cannot equal original WARP PNG sha256; first-frame parity is asserted on state, dimensions, luma band and a new pinned host hash after fix, never by faking original captures.",
        ],
    }

    doc = {
        "schema": SCHEMA,
        "task": "fix01",
        "produced_by": "tools/ps4/fix01/agent46/extract_original_reference.py",
        "provenance": "Independent extraction from committed original shipping-exe WARP capture evidence in candidate tree a520f1f1 (p49 primary, a34 replicate, p02 supplementary); original game not re-run; PNG bytes decoded in memory only for hash/stat verification; no captures/media copied into git.",
        "original_exe": exe_check,
        "golden_p49_boot_title": golden,
        "captures": {"p49_boot_title": p49, "a34_replicate": a34},
        "p02_corroboration": p02,
        "timing_anchors_rel_launch_ms": timing,
        "expected_contract": contract,
    }
    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {out_path} bytes={out_path.stat().st_size} sha256={sha256_file(out_path)}")
    print("p49 stages:", [(s["stage"], s["first_observed_rel_ms"]) for s in p49["stages"]])
    print("a34 stages:", [(s["stage"], s["first_observed_rel_ms"]) for s in a34["stages"]])
    print("p49 shots verified:", p49["screenshots_verified"], "/", p49["screenshots_present_in_tree"],
          "pixel_stats_match:", [s["tag"] for s in p49["screenshots"] if "decoded_stats_match_trace" in s and s["decoded_stats_match_trace"]],
          "pixel_stats_mismatch:", [s["tag"] for s in p49["screenshots"] if "decoded_stats_match_trace" in s and not s["decoded_stats_match_trace"]])
    return 0


def stage_seen_ms(cap: dict, stage: str):
    for s in cap["stages"]:
        if s["stage"] == stage:
            return s["first_observed_rel_ms"]
    return None


if __name__ == "__main__":
    sys.exit(main())
