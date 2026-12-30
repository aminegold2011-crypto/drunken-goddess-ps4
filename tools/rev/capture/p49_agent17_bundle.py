#!/usr/bin/env python3
"""Agent-17 (p49 helper): text-only evidence bundle publisher + verifier for the
post-Turn-2 continuation WARP replay slice.

Raw PNG screenshots stay in the a17 work directory (``work/p49/run2/out``)
because the delivery policy forbids committing ``.png`` files.  This tool
publishes a compact, self-contained ASCII bundle:

  * manifest.json            every captured stage with trace seq, bytes,
                             sha256, p02 golden ref and independently
                             re-measured block4 / grid16x9 / pixel metrics;
  * driver_state.json        raw replay state written by the driver;
  * driver_log.jsonl         full driver event log;
  * trace.jsonl              full interactive-agent trace (inputs + shots);
  * env.json, run_config.json
  * shots_b64/*.png.b64      selected key screenshots (base64 of the exact
                             PNG bytes) + .sha256 of the decoded PNG;
  * verification.json        publish-time verification result.

The verifier re-reads every bundle file from disk, re-decodes the base64 PNGs,
checks hashes against the trace and re-measures the golden-anchor scores
against the p02 reference PNGs; it never trusts the numbers recorded by the
driver.

Usage (stdlib only, Python 3.10+)::

  python tools/rev/capture/p49_agent17_bundle.py publish ^
      --raw C:\\dgps4-a17\\work\\p49\\run2\\out ^
      --bundle analysis/rev/captures/p49_agent17 ^
      --refs C:\\dgps4-a17\\work\\p49\\p02_ref\\analysis\\rev\\captures\\shots ^
      --golden C:\\dgps4-a17\\work\\p49\\p02_ref\\analysis\\rev\\captures\\golden_manifest.json

  python tools/rev/capture/p49_agent17_bundle.py verify ^
      --bundle analysis/rev/captures/p49_agent17 ^
      --refs ..\\shots --golden ..\\golden_manifest.json
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import struct
import sys
import zlib
from pathlib import Path

SCHEMA_MANIFEST = "dgps4.agent17.p49_bundle/1"
SCHEMA_VERIFY = "dgps4.agent17.p49_verify_result/1"
SHIPPING_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
MAX_SHOT_BYTES = 1048576
SIG_BLOCK = 4
DIFF_LUMA = 12

# Same gating thresholds the driver uses for each golden-anchored stage.
STAGE_THRESHOLDS = {
    "boot_video_and_title": 0.12,
    "story_cutscene_1": 0.16,
    "puke_wait": 0.12,
    "continue_load_bar": 0.12,
    "search_explore": 0.12,
}
DEFAULT_THRESHOLD = 0.10

# Extension slice (agent-17's unique contribution): 11 matched golden anchors +
# 5 intermediate/evidence states of the post-Turn-2 continuation.
# turn2_view_hand is a run variant (dealt card + score differ from p02 094 ->
# b4 ~0.45), recorded without a golden ref; the two search-bar-drink anchors
# (157/162) are PENDING because the One Drink, One Chat branch was consumed
# during the exploratory live continuation (BarDrinkUsed()==true) and the talk
# menu then omits the option (see PENDING_ANCHORS / report).
B64_STAGES = [
    "puke_wait",
    "after_fade",
    "after_level_ok",
    "ingame_pause_menu",
    "ingame_settings",
    "to_title_dialog",
    "title_after_save",
    "continue_load_bar",
    "deception_card",
    "search_explore",
    "search_talk_dialog",
    "turn2_view_hand",
    "bar_round_idle",
    "live_tutorial_skip_confirm",
    "live_tutorial_rule_popup",
    "search_talk_choice_first_pass",
    "search_talk_choice_menu_used",
    "search_bar_drink_toast",
    "search_bar_drink_fam_result",
]

EXTENSION_ANCHOR_STAGES = [
    ("puke_wait", "puke_wait1", "107_puke_wait1.png"),
    ("after_fade", "after_fade", "118_after_fade.png"),
    ("after_level_ok", "after_level_ok2", "121_after_level_ok2.png"),
    ("ingame_pause_menu", "ingame_pause4", "127_ingame_pause4.png"),
    ("ingame_settings", "ingame_settings2", "129_ingame_settings2.png"),
    ("to_title_dialog", "to_title_dlg_b", "137_to_title_dlg_b.png"),
    ("title_after_save", "title_after_save_b", "139_title_after_save_b.png"),
    ("continue_load_bar", "continue_load3", "142_continue_load3.png"),
    ("deception_card", "deception_click_b", "144_deception_click_b.png"),
    ("search_explore", "explore_w3", "149_explore_w3.png"),
    ("search_talk_dialog", "search_talk_d1", "152_search_talk_d1.png"),
    ("search_talk_page4", "search_talk_c4", "157_search_talk_c4.png"),
    ("search_bar_choose", "search_bar_choose5", "162_search_bar_choose5.png"),
]
EXTENSION_ANCHOR_MAP = {s: (tag, ref) for s, tag, ref in EXTENSION_ANCHOR_STAGES}
PENDING_ANCHORS = {
    "search_talk_page4":
        "One Drink, One Chat WaitSelectGlass screen (golden 157). The branch was entered during "
        "the live continuation (trace shots 125-133: toast 'To you and me', 'Ooh, that burns so "
        "good!', 'Drink it,' dialogue) but the settled WaitSelectGlass frame was not probed before "
        "the exploratory click selected the glass; afterwards BarDrinkUsed()==true makes the game "
        "omit the option from the talk menu (2-option popup, shots 143 and 161), also after a "
        "Continue reload (shots 150-161). Needs a save with BarDrinkUsed()==false (fresh run).",
    "search_bar_choose":
        "Search-mode bar drink result 'That's the stuff!' (golden 162). Only reachable through "
        "One Drink, One Chat -> WaitSelectGlass (see search_talk_page4); PENDING for the same "
        "fresh-save reason.",
}

BRIEF_CATEGORIES = [
    ("boot_to_title", "boot -> title (loading frame, language select, boot videos, title)",
     ["boot_black", "language_select", "boot_video_and_title"]),
    ("language_select", "first-launch language select", ["language_select"]),
    ("new_game_menu_nav", "title settings + New Game difficulty select",
     ["title_settings_general", "title_settings_language", "newgame_difficulty"]),
    ("cutscene_video", "story cutscene + skip confirm + boot logo video frames",
     ["story_cutscene_1", "story_skip_dialog", "boot_video_and_title"]),
    ("bar_round", "bar round: tutorial event, deck/Change/View Hand, drink, Turn 2",
     ["tutorial_drink_event", "bar_round_idle", "bar_viewhand_click1", "bar_change_click",
      "bar_lockin_first", "drink_choose", "drink_view_status", "drink_selected_glass",
      "turn2_view_hand", "turn2_view_hand_back", "turn2_pick_a_shot"]),
    ("puke_bust", "Turn 2 Pick-a-Shot -> drink -> puke/bust dialogue (107)",
     ["turn2_glass_select", "turn2_glass_picked", "turn2_glass_drink", "turn2_drink_ok",
      "puke_wait"]),
    ("result_screen", "LEVEL tutorial dialog (118) + LEVEL result screen (121)",
     ["after_fade", "after_level_ok"]),
    ("pause_settings", "in-game pause (127), Settings (129), Return-to-title confirm (137)",
     ["ingame_pause_menu", "ingame_settings", "ingame_settings_sound",
      "ingame_settings_language", "to_title_dialog"]),
    ("save_load", "title with Continue (139) -> Continue load (142) -> Drunken Deception (144)",
     ["title_after_save", "continue_load_bar", "deception_card"]),
    ("search_branch", "search explore (149), Fam talk (152/157), bar choose result (162)",
     ["search_explore", "search_talk_dialog", "search_talk_page4", "search_bar_choose"]),
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def decode_png_rgb(blob: bytes, name: str = "<png>"):
    """Decode 8-bit non-interlaced PNG -> (w, h, rows of RGB bytes)."""
    if blob[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {name}")
    pos = 8
    idat = bytearray()
    w = h = bd = ct = im = None
    while pos < len(blob):
        if pos + 8 > len(blob):
            raise ValueError(f"truncated PNG chunk header: {name}")
        ln, typ = struct.unpack(">I4s", blob[pos:pos + 8])
        body = blob[pos + 8:pos + 8 + ln]
        crc = blob[pos + 8 + ln:pos + 12 + ln]
        if len(body) != ln or len(crc) != 4:
            raise ValueError(f"truncated PNG chunk {typ!r}: {name}")
        if zlib.crc32(typ + body) & 0xFFFFFFFF != struct.unpack(">I", crc)[0]:
            raise ValueError(f"bad PNG chunk CRC for {typ!r}: {name}")
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bd, ct, _cm, _fm, im = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT":
            idat += body
        elif typ == b"IEND":
            break
    if w is None:
        raise ValueError(f"missing IHDR: {name}")
    if bd != 8 or im != 0 or ct not in (0, 2, 4, 6):
        raise ValueError(f"unsupported PNG format depth={bd} color={ct} interlace={im}: {name}")
    bpp = {0: 1, 2: 3, 4: 2, 6: 4}[ct]
    stride = w * bpp
    raw = zlib.decompress(bytes(idat))
    if len(raw) != h * (stride + 1):
        raise ValueError(f"PNG IDAT size mismatch: {name}")
    rows_in = []
    prev = bytearray(stride)
    p = 0
    for _y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        elif ft != 0:
            raise ValueError(f"bad PNG filter {ft}: {name}")
        rows_in.append(bytes(line))
        prev = line
    if ct == 2:
        rows = rows_in
    elif ct == 6:
        rows = [bytes(b for i in range(0, stride, 4) for b in (r[i], r[i + 1], r[i + 2])) for r in rows_in]
    elif ct == 0:
        rows = [bytes(b for v in r for b in (v, v, v)) for r in rows_in]
    else:  # ct == 4 gray+alpha
        rows = [bytes(b for i in range(0, stride, 2) for b in (r[i], r[i], r[i])) for r in rows_in]
    return w, h, rows


def png_info(blob: bytes):
    if blob[:8] != b"\x89PNG\r\n\x1a\n" or blob[12:16] != b"IHDR":
        raise ValueError("not a PNG")
    w, h = struct.unpack(">II", blob[16:24])
    return w, h


def block_sig(rows, w: int, h: int, bs: int = SIG_BLOCK):
    """4x4 block mean-luma signature (p02 / driver classifier metric)."""
    bw, bh = w // bs, h // bs
    inv = 1.0 / (bs * bs)
    sig = []
    for by in range(bh):
        band = rows[by * bs:(by + 1) * bs]
        for bx in range(bw):
            r = g = b = 0
            base = bx * bs * 3
            for row in band:
                for dx in range(bs):
                    o = base + dx * 3
                    r += row[o]
                    g += row[o + 1]
                    b += row[o + 2]
            sig.append(int((0.299 * r + 0.587 * g + 0.114 * b) * inv))
    return sig


def sig_diff(a, b) -> float:
    if len(a) != len(b) or not a:
        return 1.0
    changed = sum(1 for x, y in zip(a, b) if abs(x - y) > DIFF_LUMA)
    return changed / len(a)


def grid_sig(rows, w: int, h: int, cols: int = 16, rows_n: int = 9):
    grid = [0] * (cols * rows_n)
    for r in range(rows_n):
        y0, y1 = r * h // rows_n, (r + 1) * h // rows_n
        for c in range(cols):
            x0, x1 = c * w // cols, (c + 1) * w // cols
            s = 0.0
            n = 0
            for y in range(y0, y1):
                row = rows[y]
                for x in range(x0, x1):
                    o = x * 3
                    s += 0.299 * row[o] + 0.587 * row[o + 1] + 0.114 * row[o + 2]
                    n += 1
            grid[r * cols + c] = int(round(s / n)) if n else 0
    return grid


def grid_mad(a, b) -> float:
    if len(a) != len(b) or not a:
        return 255.0
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def pixel_metrics(rows_a, w_a, h_a, rows_b, w_b, h_b, step: int = 2):
    if (w_a, h_a) != (w_b, h_b):
        return {"same_dims": False}
    tot = changed16 = n = 0
    for y in range(0, h_a, step):
        ra, rb = rows_a[y], rows_b[y]
        for x in range(0, w_a, step):
            o = x * 3
            dr = abs(ra[o] - rb[o])
            dg = abs(ra[o + 1] - rb[o + 1])
            db = abs(ra[o + 2] - rb[o + 2])
            tot += dr + dg + db
            if max(dr, dg, db) > 16:
                changed16 += 1
            n += 1
    return {
        "same_dims": True,
        "sample_step": step,
        "samples": n,
        "mean_abs_rgb_diff": round(tot / (3 * n), 3) if n else 0.0,
        "pct_pixels_changed_gt16": round(100.0 * changed16 / n, 2) if n else 0.0,
    }


class ImageBank:
    def __init__(self):
        self._cache = {}

    def load_bytes(self, sha: str, blob: bytes):
        key = ("blob", sha)
        if key not in self._cache:
            w, h, rows = decode_png_rgb(blob, f"sha256:{sha}")
            self._cache[key] = (w, h, rows, block_sig(rows, w, h), grid_sig(rows, w, h))
        return self._cache[key]


def load_jsonl(p: Path):
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def threshold_for(stage: str) -> float:
    return STAGE_THRESHOLDS.get(stage, DEFAULT_THRESHOLD)


def ref_filename_for(stage: str, state_entry: dict, golden_by_file: dict):
    ref = state_entry.get("golden_ref")
    if ref:
        return ref
    if stage in EXTENSION_ANCHOR_MAP:
        return EXTENSION_ANCHOR_MAP[stage][1]
    return None


def build_stage_entries(state: dict, trace_recs: list, raw: Path, refs_dir: Path | None,
                        golden: dict | None) -> tuple[list, list]:
    issues: list[str] = []
    shot_by_file = {r.get("file"): r for r in trace_recs if r.get("type") == "screenshot"}
    golden_by_file = {}
    if golden:
        for e in golden["curated_screenshots"]:
            golden_by_file[Path(e["file"]).name] = e
    bank = ImageBank()
    ref_cache = {}
    out = []
    for name, st in state.get("stages", {}).items():
        if st.get("trace_seq") is None or not st.get("file"):
            continue
        entry = {
            "stage": name,
            "segment": st.get("segment"),
            "state": st.get("state"),
            "golden_tag": None,
            "golden_ref": st.get("golden_ref"),
            "match": st.get("match"),
            "driver_score": st.get("score"),
            "note": st.get("note"),
            # state trace_seq is the interactive agent shot ordinal (= numeric
            # filename prefix); trace_seq below is the record seq in trace.jsonl.
            "state_trace_seq": int(st["trace_seq"]),
            "trace_seq": None,
            "file": st["file"],
            "bytes": st.get("bytes"),
            "png_sha256": st.get("sha256"),
        }
        if name in EXTENSION_ANCHOR_MAP and not entry["golden_ref"]:
            entry["golden_ref"] = EXTENSION_ANCHOR_MAP[name][1]
        if entry["golden_ref"]:
            ge = golden_by_file.get(Path(entry["golden_ref"]).name)
            if ge:
                entry["golden_tag"] = ge["tag"]
        p = raw / entry["file"]
        stage_issues = []
        if not p.exists():
            stage_issues.append(f"{name}: shot file missing: {entry['file']}")
            entry["issues"] = stage_issues
            issues.extend(stage_issues)
            out.append(entry)
            continue
        blob = p.read_bytes()
        sha = sha256_bytes(blob)
        try:
            w, h = png_info(blob)
        except Exception as e:  # pragma: no cover
            w = h = 0
            stage_issues.append(f"{name}: bad PNG: {e}")
        if len(blob) > MAX_SHOT_BYTES:
            stage_issues.append(f"{name}: {len(blob)} bytes > 1 MiB")
        if sha != entry["png_sha256"]:
            stage_issues.append(f"{name}: sha256 mismatch state={entry['png_sha256']} disk={sha}")
        if entry["bytes"] != len(blob):
            stage_issues.append(f"{name}: bytes mismatch state={entry['bytes']} disk={len(blob)}")
        prefix = Path(entry["file"]).name.split("_", 1)[0]
        if not prefix.isdigit() or int(prefix) != entry["state_trace_seq"]:
            stage_issues.append(f"{name}: filename prefix {prefix} != state shot seq {entry['state_trace_seq']}")
        tr = shot_by_file.get(entry["file"])
        if tr is None:
            stage_issues.append(f"{name}: no screenshot record for {entry['file']} in trace.jsonl")
        else:
            entry["trace_seq"] = tr.get("seq")
            if tr.get("png_sha256") != sha:
                stage_issues.append(f"{name}: trace png_sha256 mismatch")
            if tr.get("png_bytes") != len(blob):
                stage_issues.append(f"{name}: trace png_bytes mismatch")
            if tr.get("width") != w or tr.get("height") != h:
                stage_issues.append(f"{name}: trace dims {tr.get('width')}x{tr.get('height')} != PNG {w}x{h}")
        entry["measured"] = None
        entry["threshold"] = threshold_for(name)
        if entry["golden_ref"] and refs_dir is not None:
            ref_path = refs_dir / Path(entry["golden_ref"]).name
            if not ref_path.exists():
                stage_issues.append(f"{name}: golden ref not found: {ref_path}")
            else:
                if ref_path.name not in ref_cache:
                    rblob = ref_path.read_bytes()
                    ref_cache[ref_path.name] = (ImageBank().load_bytes(sha256_bytes(rblob), rblob))
                w_s, h_s, r_s, bs_s, g_s = bank.load_bytes(sha, blob)
                w_r, h_r, r_r, bs_r, g_r = ref_cache[ref_path.name]
                b4 = round(sig_diff(bs_s, bs_r), 4)
                gmad = round(grid_mad(g_s, g_r), 3)
                px = pixel_metrics(r_s, w_s, h_s, r_r, w_r, h_r) if (w_s, h_s) == (w_r, h_r) else {"same_dims": False}
                entry["measured"] = {
                    "score_b4": b4,
                    "grid16x9_mad": gmad,
                    "pixel": px,
                    "dims": [w_s, h_s],
                    "ref_dims": [w_r, h_r],
                    "b4_match": b4 <= entry["threshold"],
                }
                if not entry["measured"]["b4_match"]:
                    stage_issues.append(f"{name}: b4 {b4} > threshold {entry['threshold']}")
                if h_s != 540 or w_s != 960:
                    stage_issues.append(f"{name}: unexpected dims {w_s}x{h_s} (expected 960x540)")
        entry["issues"] = stage_issues
        entry["ok"] = not stage_issues
        issues.extend(stage_issues)
        out.append(entry)
    out.sort(key=lambda e: (e["trace_seq"] is None, e["trace_seq"] or 0, e["state_trace_seq"]))
    return out, issues


def cmd_publish(a):
    raw = Path(a.raw).resolve()
    bundle = Path(a.bundle).resolve()
    refs_dir = Path(a.refs).resolve() if a.refs else None
    golden_path = Path(a.golden).resolve() if a.golden else None
    golden = json.loads(golden_path.read_text(encoding="utf-8")) if golden_path else None
    state = json.loads((raw / "driver_state.json").read_text(encoding="utf-8"))
    trace_recs = load_jsonl(raw / "trace.jsonl")
    entries, issues = build_stage_entries(state, trace_recs, raw, refs_dir, golden)

    if bundle.exists():
        shutil.rmtree(bundle)
    (bundle / "shots_b64").mkdir(parents=True)

    # copy raw run metadata / logs
    copied = []
    for fname in ("driver_state.json", "driver_log.jsonl", "trace.jsonl", "env.json", "run_config.json"):
        src = raw / fname
        if src.exists():
            shutil.copy2(src, bundle / fname)
            copied.append(fname)

    # trace summary
    types = {}
    inputs = 0
    shots = 0
    for r in trace_recs:
        t = r.get("type")
        types[t] = types.get(t, 0) + 1
        if t == "input":
            inputs += 1
        elif t == "screenshot":
            shots += 1
    ts = [r.get("ts_utc") for r in trace_recs if r.get("ts_utc")]
    launch = next((r for r in trace_recs if r.get("type") == "process_launch"), None)
    sess = next((r for r in trace_recs if r.get("type") == "session_start"), None)

    by_stage = {e["stage"]: e for e in entries}
    b64_entries = []
    for stage in B64_STAGES:
        e = by_stage.get(stage)
        if not e or not e.get("ok"):
            continue
        blob = (raw / e["file"]).read_bytes()
        rel = f"shots_b64/{e['trace_seq']:03d}_{stage}.png.b64"
        (bundle / rel).write_text(base64.b64encode(blob).decode("ascii"), encoding="ascii")
        (bundle / (rel + ".sha256")).write_text(sha256_bytes(blob) + "\n", encoding="ascii")
        b64_entries.append({
            "stage": stage, "file": rel, "sha256_file": rel + ".sha256",
            "png_sha256": sha256_bytes(blob), "png_bytes": len(blob),
            "source": e["file"], "trace_seq": e["trace_seq"],
        })

    ext_anchors = []
    for name, tag, ref in EXTENSION_ANCHOR_STAGES:
        e = by_stage.get(name)
        if e is None:
            ext_anchors.append({
                "stage": name, "golden_tag": tag, "golden_ref": ref, "missing": True,
                "pending": name in PENDING_ANCHORS,
                "pending_reason": PENDING_ANCHORS.get(name),
            })
        else:
            ext_anchors.append({
                "stage": name, "golden_tag": tag, "golden_ref": ref,
                "trace_seq": e["trace_seq"], "file": e["file"],
                "png_sha256": e["png_sha256"], "bytes": e["bytes"],
                "driver_score": e["driver_score"],
                "measured_b4": (e.get("measured") or {}).get("score_b4"),
                "threshold": e["threshold"],
                "b4_match": (e.get("measured") or {}).get("b4_match"),
                "ok": e.get("ok"),
            })
    covers = []
    for cid, title, stages in BRIEF_CATEGORIES:
        present = [s for s in stages if s in by_stage and by_stage[s].get("ok") and by_stage[s].get("golden_ref")]
        covers.append({"id": cid, "title": title, "stages": stages,
                       "matched_stages": present, "covered": bool(present)})

    manifest = {
        "schema": SCHEMA_MANIFEST,
        "task": "p49",
        "helper": "agent-17",
        "slice": "fresh-launch post-Turn-2 continuation: Turn 2 Pick-a-Shot -> drink -> puke/bust "
                 "-> LEVEL result -> in-game pause/settings -> return to title -> Continue load -> "
                 "Drunken Deception -> search explore -> Fam talk (152) [+ One Drink, One Chat "
                 "branch evidence; 157/162 PENDING: BarDrinkUsed()==true after exploratory use]",
        "raw_source": str(raw),
        "golden_manifest": ({"path": str(golden_path), "sha256": sha256_file(golden_path),
                             "curated": len(golden["curated_screenshots"])} if golden_path else None),
        "exe": {
            "path": (sess or {}).get("exe", (launch or {}).get("exe")),
            "sha256": (sess or {}).get("exe_sha256", (launch or {}).get("exe_sha256")),
            "shipping_expected_sha256": SHIPPING_EXE_SHA256,
            "pid": (launch or {}).get("pid"),
        },
        "trace_summary": {
            "records": len(trace_recs), "types": types, "inputs": inputs, "screenshots": shots,
            "first_ts_utc": min(ts) if ts else None, "last_ts_utc": max(ts) if ts else None,
        },
        "counts": {
            "stages": len(entries),
            "golden_anchored": sum(1 for e in entries if e.get("golden_ref")),
            "golden_b4_matches": sum(1 for e in entries
                                     if (e.get("measured") or {}).get("b4_match") is True),
            "distinct_states": len({e["state"] for e in entries if e.get("state")}),
            "b64_shots": len(b64_entries),
            "curated_total_bytes": sum(e["bytes"] or 0 for e in entries),
            "curated_max_bytes": max([e["bytes"] or 0 for e in entries] or [0]),
        },
        "extension_anchors": ext_anchors,
        "brief_coverage": covers,
        "stages": entries,
        "b64_shots": b64_entries,
        "copied_files": copied,
        "publish_issues": issues,
    }
    (bundle / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    proc_ok = (manifest["exe"].get("sha256") == SHIPPING_EXE_SHA256)
    pending_names = [name for name, _t, _r in EXTENSION_ANCHOR_STAGES if name in PENDING_ANCHORS]
    anchor_problems = []
    for x in ext_anchors:
        if x.get("missing") and not x.get("pending"):
            anchor_problems.append(f"required extension anchor missing: {x['stage']}")
        elif not x.get("missing") and not (x.get("ok") and x.get("b4_match")):
            anchor_problems.append(f"extension anchor not matched: {x['stage']} (b4={x.get('measured_b4')})")
    verify = {
        "schema": SCHEMA_VERIFY,
        "ok": (not issues) and proc_ok and len(entries) > 0 and not anchor_problems,
        "problems": issues + anchor_problems + ([] if proc_ok else
                              [f"exe sha256 {manifest['exe'].get('sha256')} != shipping {SHIPPING_EXE_SHA256}"]),
        "stages": len(entries),
        "golden_anchors_ok": sum(1 for e in ext_anchors
                                 if not e.get("missing") and e.get("ok") and e.get("b4_match")),
        "golden_anchors_required": len(EXTENSION_ANCHOR_STAGES) - len(PENDING_ANCHORS),
        "golden_anchors_total": len(EXTENSION_ANCHOR_STAGES),
        "pending_anchors": pending_names,
        "b64_shots": len(b64_entries),
    }
    (bundle / "verification.json").write_text(json.dumps(verify, indent=2), encoding="utf-8")
    print(json.dumps({"bundle": str(bundle), "ok": verify["ok"], "stages": len(entries),
                      "golden_matches": manifest["counts"]["golden_b4_matches"],
                      "b64_shots": len(b64_entries), "issues": issues[:10]}))
    return 0 if verify["ok"] else 1


def cmd_verify(a):
    bundle = Path(a.bundle).resolve()
    refs_dir = Path(a.refs).resolve() if a.refs else None
    golden_path = Path(a.golden).resolve() if a.golden else None
    golden = json.loads(golden_path.read_text(encoding="utf-8")) if golden_path else None
    problems = []
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    trace_recs = load_jsonl(bundle / "trace.jsonl")
    shot_by_file = {r.get("file"): r for r in trace_recs if r.get("type") == "screenshot"}
    if manifest["golden_manifest"] and golden_path:
        if sha256_file(golden_path) != manifest["golden_manifest"]["sha256"]:
            problems.append("golden manifest sha256 mismatch")
    if manifest["exe"].get("sha256") != SHIPPING_EXE_SHA256:
        problems.append("exe sha256 is not the shipping exe sha256")
    exe_ok = manifest["exe"].get("sha256") == SHIPPING_EXE_SHA256
    seqs = [r.get("seq") for r in trace_recs]
    if seqs != list(range(1, len(seqs) + 1)):
        problems.append("trace seq not contiguous from 1")
    for x in manifest.get("extension_anchors", []):
        if x.get("missing"):
            if not x.get("pending"):
                problems.append(f"required extension anchor missing: {x['stage']}")
        elif not (x.get("ok") and x.get("b4_match")):
            problems.append(f"extension anchor not matched: {x['stage']} (b4={x.get('measured_b4')})")

    # verify b64 shots decode and match manifest + trace
    b64_ok = 0
    for be in manifest.get("b64_shots", []):
        p = bundle / be["file"]
        if not p.exists():
            problems.append(f"b64 missing: {be['file']}")
            continue
        raw = base64.b64decode(p.read_text(encoding="ascii"))
        sha = sha256_bytes(raw)
        if sha != be["png_sha256"]:
            problems.append(f"b64 sha mismatch for {be['file']}")
        shaf = bundle / be["sha256_file"]
        if not shaf.exists() or shaf.read_text(encoding="ascii").strip() != sha:
            problems.append(f"b64 sidecar sha256 mismatch for {be['file']}")
        try:
            w, h = png_info(raw)
            if (w, h) != (960, 540):
                problems.append(f"b64 dims {w}x{h} for {be['file']}")
        except Exception as e:
            problems.append(f"b64 PNG parse failed {be['file']}: {e}")
        tr = shot_by_file.get(be["source"])
        if tr is None or tr.get("png_sha256") != sha:
            problems.append(f"b64 source not in trace with same sha: {be['file']}")
        b64_ok += 1

    # verify manifest stages against trace records and (if given) golden refs
    trace_ok = 0
    remeasured = 0
    bank = ImageBank()
    ref_cache = {}
    for e in manifest.get("stages", []):
        tr = shot_by_file.get(e["file"])
        if tr is None:
            problems.append(f"stage {e['stage']}: missing trace screenshot record")
            continue
        if tr.get("png_sha256") != e["png_sha256"] or tr.get("png_bytes") != e["bytes"]:
            problems.append(f"stage {e['stage']}: manifest/trace hash+size mismatch")
            continue
        if tr.get("seq") != e.get("trace_seq"):
            problems.append(f"stage {e['stage']}: trace record seq {tr.get('seq')} != manifest {e.get('trace_seq')}")
            continue
        trace_ok += 1
        if e.get("golden_ref") and refs_dir is not None:
            ref_path = refs_dir / Path(e["golden_ref"]).name
            if not ref_path.exists():
                problems.append(f"stage {e['stage']}: golden ref missing {ref_path}")
                continue
            if e["file"] in shot_by_file and (bundle / "shots_b64").exists():
                pass
        if e.get("golden_ref") and golden is not None:
            # Only possible to decode raw bytes from the .b64 copy in this bundle
            be = next((b for b in manifest.get("b64_shots", []) if b["source"] == e["file"]), None)
            if be is not None and refs_dir is not None:
                ref_path = refs_dir / Path(e["golden_ref"]).name
                if not ref_path.exists():
                    continue
                raw = base64.b64decode((bundle / be["file"]).read_text(encoding="ascii"))
                rblob = ref_path.read_bytes()
                if ref_path.name not in ref_cache:
                    ref_cache[ref_path.name] = bank.load_bytes(sha256_bytes(rblob), rblob)
                w_s, h_s, _r, bs_s, g_s = bank.load_bytes(sha256_bytes(raw), raw)
                w_r, h_r, _rr, bs_r, g_r = ref_cache[ref_path.name]
                b4 = round(sig_diff(bs_s, bs_r), 4)
                gmad = round(grid_mad(g_s, g_r), 3)
                m = e.get("measured") or {}
                if abs(b4 - m.get("score_b4", -1)) > 0.0002:
                    problems.append(f"stage {e['stage']}: b4 re-measure {b4} != manifest {m.get('score_b4')}")
                if abs(gmad - m.get("grid16x9_mad", -1)) > 0.002:
                    problems.append(f"stage {e['stage']}: grid MAD re-measure {gmad} != manifest {m.get('grid16x9_mad')}")
                if b4 > threshold_for(e["stage"]):
                    problems.append(f"stage {e['stage']}: b4 {b4} > threshold {threshold_for(e['stage'])}")
                remeasured += 1
    # verify copied raw logs exist and match manifest counts
    for fname in manifest.get("copied_files", []):
        if not (bundle / fname).exists():
            problems.append(f"copied file missing: {fname}")
    if (bundle / "driver_state.json").exists():
        st = json.loads((bundle / "driver_state.json").read_text(encoding="utf-8"))
        if len([v for v in st.get("stages", {}).values()
                if v.get("trace_seq") is not None]) != len(manifest.get("stages", [])):
            problems.append("driver_state stage count != manifest stage count")
    result = {
        "schema": SCHEMA_VERIFY,
        "ok": not problems,
        "problems": problems,
        "checks": {
            "trace_records": len(trace_recs),
            "trace_seq_contiguous": seqs == list(range(1, len(seqs) + 1)),
            "exe_sha256_ok": exe_ok,
            "stages_trace_verified": trace_ok,
            "stages_total": len(manifest.get("stages", [])),
            "b64_ok": b64_ok,
            "b64_total": len(manifest.get("b64_shots", [])),
            "golden_remeasured": remeasured,
            "extension_anchors_ok": sum(1 for x in manifest.get("extension_anchors", [])
                                        if not x.get("missing") and x.get("ok") and x.get("b4_match")),
            "extension_anchors_required": len(EXTENSION_ANCHOR_STAGES) - len(PENDING_ANCHORS),
            "extension_anchors_total": len(EXTENSION_ANCHOR_STAGES),
            "pending_anchors": [name for name, _t, _r in EXTENSION_ANCHOR_STAGES if name in PENDING_ANCHORS],
        },
        "manifest_sha256": sha256_file(bundle / "manifest.json"),
    }
    (bundle / "verify_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"ok": result["ok"], "problems": problems[:20], "checks": result["checks"]}))
    return 0 if result["ok"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="agent-17 p49 bundle publisher/verifier")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("publish")
    p.add_argument("--raw", required=True)
    p.add_argument("--bundle", required=True)
    p.add_argument("--refs", default="")
    p.add_argument("--golden", default="")
    p.set_defaults(func=cmd_publish)
    v = sub.add_parser("verify")
    v.add_argument("--bundle", required=True)
    v.add_argument("--refs", default="")
    v.add_argument("--golden", default="")
    v.set_defaults(func=cmd_verify)
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
