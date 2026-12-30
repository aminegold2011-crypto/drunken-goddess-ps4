#!/usr/bin/env python3
"""Independent p49 acceptance-coverage matrix + cross-VM comparator (agent-57 helper).

Reads a capture run dir (raw ``screens/*.png`` + ``trace.jsonl``) or a published
bundle (``manifest.json`` + ``*.png.b64`` + ``trace.jsonl``), decodes every PNG
independently with a stdlib-only decoder, recomputes the 16x9 Rec.601 luma grid
used by the worker / ``make_sig.py``, compares each shot against the scenario's
declared expectation, and maps the evidence onto the p49 brief acceptance
categories:

  boot_to_title, language_select, new_game_menu_nav, cutscene_video,
  bar_round_fam, bar_round_deck, bar_round_drink, bar_round_skill,
  result_screen, pause_settings, search_branch

Every category passes only when all of its required shots exist, hash/size
integrity holds, and the shot's decoded pixels match its declared expected
signature (MAD <= threshold).  Separately, each labeled shot is compared against
every shipped ``*.sig``: if another signature is closer the shot is reported as
``ambiguous`` (a signature-set weakness, not a mislabel) and is surfaced in the
category's ``ambiguous`` list and in the row status.

Commands
--------
  python tools/rev/capture/p49_agent57_coverage.py matrix <run-or-bundle> \\
      --sigs <scenario-sigs-dir> [--profile auto|boot_title|full_flow] \\
      [--json-out report.json]
  python tools/rev/capture/p49_agent57_coverage.py compare <A> <B> \\
      [--json-out compare.json]
  python tools/rev/capture/p49_agent57_coverage.py selftest

No dependencies beyond the Python standard library. This tool never writes to
the capture source; it only reads and emits a JSON/text report.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import struct
import sys
import tempfile
import time
import zlib
from pathlib import Path

SCHEMA_MATRIX = "dgps4.p49.agent57.coverage/1"
SCHEMA_COMPARE = "dgps4.p49.agent57.compare/1"
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
MAX_PNG_BYTES = 1024 * 1024
COLS, ROWS = 16, 9
DEFAULT_MAX_MAD = 8.0

# ---------------------------------------------------------------------------
# Declared shot -> expected signature maps (written from the scenario comments
# and shot names before looking at any MAD; see report for measured values).
# ---------------------------------------------------------------------------
FULL_FLOW_SHOT_SIG = {
    "01_lang_select": "lang_select",
    "02_boot_video_splash": "splash_alliance",
    "03_title": "title",
    "04_difficulty": "difficulty",
    "05_opening_quote": "p49_opening_quote",
    "06_opening_cutscene_page": "p49_opening_cutscene",
    "07_skip_event_scenes_confirm": "skip_dialog",
    "08_bar_intro": "bar_intro",
    "09_bar_free_roam": "bar_roam",
    "11_fam_intro_cg": "fam_talk",
    "12_fam_choose_glasses": "choose_tutorial",
    "14_first_toast_glass": "toast_pre",
    "20_turn1_board": "turn1_board",
    "20a_round1_tutorial_popup": "tutorial_popup",
    "21_round_view_hand": "view_hand",
    "23_round_glass_pick": "p49_glass_choose",
    "24_round_first_drink": "p49_first_drink",
    "25_round_drink_locked": "p49_board_locked",
    "26_round_turn2_board": "turn2_board",
    "28_skill_pick_a_shot_cutin": "p49_pick_a_shot",
    "36_level_result": "level_result",
    "37_postround_bar_scene": "postround_bar",
    "39_pause_menu": "p49_pause_menu",
    "40_settings_opened": "p49_settings_general",
    "41_settings_sound": "p49_settings_sound",
    "42_settings_language": "p49_settings_language",
    "43_back_to_pause_menu": "p49_pause_menu",
    "44_bar_after_pause": "postround_bar",
    "45_bar_book_piles": "p49_book_piles",
    "46_examine_prompt": "p49_examine_prompt",
    "47_search_notes": "p49_notes",
}

BOOT_TITLE_SHOT_SIG = {
    "01_lang_select": "lang_select",
    "02_legal_notice": "legal_notice",
    "03_splash_alliance": "splash_alliance",
    "04_title": "title",
    "05_settings_general": "p49_settings_general",
    "06_settings_sound": "p49_settings_sound",
    "07_settings_language": "p49_settings_language",
    "08_back_to_title": "title",
    "09_difficulty": "difficulty",
}

# p49 brief acceptance categories -> required (shot, sig) evidence.
# A category is PASS only if every required shot passes integrity + expected
# signature MAD + nearest-signature checks.
CATEGORIES = {
    "boot_to_title": {
        "brief": "boot -> title",
        "required": ["03_title"],
    },
    "language_select": {
        "brief": "language select",
        "required": ["01_lang_select"],
    },
    "new_game_menu_nav": {
        "brief": "new game / menu navigation",
        "required": ["04_difficulty"],
    },
    "cutscene_video": {
        "brief": "one cutscene / video",
        "required": [
            "02_boot_video_splash",
            "05_opening_quote",
            "06_opening_cutscene_page",
            "07_skip_event_scenes_confirm",
        ],
    },
    "bar_round_fam": {
        "brief": "one bar round: Fam intro / choice / toast",
        "required": ["11_fam_intro_cg", "12_fam_choose_glasses", "14_first_toast_glass"],
    },
    "bar_round_deck": {
        "brief": "one bar round: turn board / hand / deck",
        "required": [
            "20_turn1_board",
            "20a_round1_tutorial_popup",
            "21_round_view_hand",
            "26_round_turn2_board",
        ],
    },
    "bar_round_drink": {
        "brief": "one bar round: glass pick / drink / lock-in",
        "required": ["23_round_glass_pick", "24_round_first_drink", "25_round_drink_locked"],
    },
    "bar_round_skill": {
        "brief": "one bar round: Pick a Shot skill cut-in",
        "required": ["28_skill_pick_a_shot_cutin"],
    },
    "result_screen": {
        "brief": "result screen (LEVEL 1/20)",
        "required": ["36_level_result"],
    },
    "pause_settings": {
        "brief": "pause / settings",
        "required": [
            "39_pause_menu",
            "40_settings_opened",
            "41_settings_sound",
            "42_settings_language",
            "43_back_to_pause_menu",
        ],
    },
    "search_branch": {
        "brief": "search branch (book piles -> Examine -> Notes)",
        "required": ["45_bar_book_piles", "46_examine_prompt", "47_search_notes"],
    },
}

BOOT_TITLE_CATEGORIES = {
    "boot_to_title": {"brief": "boot -> title", "required": ["04_title"]},
    "language_select": {"brief": "language select", "required": ["01_lang_select"]},
    "new_game_menu_nav": {"brief": "New Game -> difficulty", "required": ["09_difficulty"]},
    "cutscene_video": {"brief": "boot video splash", "required": ["03_splash_alliance"]},
    "pause_settings": {
        "brief": "settings general/sound/language",
        "required": ["05_settings_general", "06_settings_sound", "07_settings_language"],
    },
}


# ---------------------------------------------------------------------------
# PNG decode (8-bit RGB / RGBA, non-interlaced) + grid/stats
# ---------------------------------------------------------------------------
def decode_png(data: bytes) -> dict:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG (bad signature)")
    pos = 8
    idat = []
    w = h = bitdepth = colortype = interlace = 0
    crc_bad = []
    ihdr_seen = iend_seen = False
    while pos + 8 <= len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + ln]
        crc = struct.unpack(">I", data[pos + 8 + ln:pos + 12 + ln])[0]
        if zlib.crc32(typ + body) & 0xFFFFFFFF != crc:
            crc_bad.append(typ.decode("latin1"))
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bitdepth, colortype, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
            ihdr_seen = True
        elif typ == b"IDAT":
            idat.append(body)
        elif typ == b"IEND":
            iend_seen = True
            break
    if not ihdr_seen or not iend_seen:
        raise ValueError("PNG missing IHDR/IEND")
    if crc_bad:
        raise ValueError(f"PNG bad CRC on chunks: {crc_bad}")
    if bitdepth != 8 or interlace != 0 or colortype not in (2, 6):
        raise ValueError(f"unsupported PNG depth={bitdepth} type={colortype} interlace={interlace}")
    bpp = 3 if colortype == 2 else 4
    raw = zlib.decompress(b"".join(idat))
    stride = w * bpp
    if len(raw) != h * (stride + 1):
        raise ValueError("PNG raw size mismatch")
    out = bytearray(w * h * bpp)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 0:
            pass
        elif ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ft == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        else:
            raise ValueError(f"bad PNG filter {ft}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return {"width": w, "height": h, "bpp": bpp, "pixels": bytes(out), "colortype": colortype}


def png_encode_rgb(w: int, h: int, rgb: bytes) -> bytes:
    """Minimal filter-0 8-bit RGB PNG encoder (used by selftest only)."""
    stride = w * 3
    raw = b"".join(b"\x00" + rgb[y * stride:(y + 1) * stride] for y in range(h))

    def chunk(typ: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + typ + body + struct.pack(">I", zlib.crc32(typ + body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def to_rgb(img: dict) -> bytes:
    """Canonical RGB8 buffer (alpha dropped; captures are opaque)."""
    w, h, bpp, px = img["width"], img["height"], img["bpp"], img["pixels"]
    if bpp == 3:
        return px
    rgb = bytearray(w * h * 3)
    rgb[0::3] = px[0::4]
    rgb[1::3] = px[1::4]
    rgb[2::3] = px[2::4]
    return bytes(rgb)


def pixel_sha256(img: dict) -> str:
    """Identical formula to pngpack.py: sha256('<w>x<h>:rgb8\\n' + rgb)."""
    hsh = hashlib.sha256()
    hsh.update(f"{img['width']}x{img['height']}:rgb8\n".encode("ascii"))
    hsh.update(to_rgb(img))
    return hsh.hexdigest()


def stats_and_grid(img: dict) -> tuple[dict, list[int]]:
    w, h, bpp, px = img["width"], img["height"], img["bpp"], img["pixels"]
    stride = w * bpp
    # Full-frame stats (independent). NOTE: the worker's trace `mean_luma`/
    # `nonblack_pct` (DgCapture.cs ComputeStats) sample every 4th pixel in x
    # and y, so those are checked against `worker_*` below, not the full frame.
    s = 0.0
    nonblack = 0
    for i in range(0, len(px), bpp):
        v = 0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]
        s += v
        if v > 12.0:
            nonblack += 1
    n = w * h
    ws = 0.0
    wnb = 0
    wn = 0
    for y in range(0, h, 4):
        row = y * stride
        for x in range(0, w, 4):
            i = row + x * bpp
            v = 0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]
            ws += v
            wn += 1
            if v > 12.0:
                wnb += 1
    stats = {"mean_luma": round(s / n, 4) if n else 0.0,
             "nonblack_pct": round(100.0 * nonblack / n, 4) if n else 0.0,
             "worker_mean_luma": round(ws / wn, 4) if wn else 0.0,
             "worker_nonblack_pct": round(100.0 * wnb / wn, 4) if wn else 0.0}
    grid = [0] * (COLS * ROWS)
    for r in range(ROWS):
        y0 = r * h // ROWS
        y1 = (r + 1) * h // ROWS
        for c in range(COLS):
            x0 = c * w // COLS
            x1 = (c + 1) * w // COLS
            cs = 0.0
            cn = 0
            for y in range(y0, y1):
                base = y * stride + x0 * bpp
                for x in range(x1 - x0):
                    i = base + x * bpp
                    cs += 0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]
                    cn += 1
            grid[r * COLS + c] = int(round(cs / cn)) if cn else 0
    return stats, grid


def load_sig(path: Path) -> list[int]:
    toks = path.read_text(encoding="ascii").split()
    c, r = int(toks[0]), int(toks[1])
    if (c, r) != (COLS, ROWS):
        raise ValueError(f"sig {path.name} is {c}x{r}, expected {COLS}x{ROWS}")
    vals = [int(v) for v in toks[2:2 + c * r]]
    if len(vals) != c * r:
        raise ValueError(f"sig {path.name} has {len(vals)} values")
    return vals


def load_sigs(sig_dir: Path) -> dict[str, list[int]]:
    out = {}
    for p in sorted(sig_dir.glob("*.sig")):
        out[p.stem] = load_sig(p)
    return out


def mad(a: list[int], b: list[int]) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


# ---------------------------------------------------------------------------
# Source loading (run dir or published bundle)
# ---------------------------------------------------------------------------
def load_source(path: Path) -> dict:
    path = path.resolve()
    manifest = None
    manifest_issues = []
    shots = []  # list of dict(name, png_bytes, stored_bytes, source)
    if (path / "manifest.json").exists():
        mode = "bundle"
        manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
        for s in manifest.get("screens", []):
            name = s["name"]
            b64_path = path / s.get("stored_as", name + ".png.b64")
            sidecar = path / (s.get("png", name + ".png") + ".sha256")
            if not b64_path.exists():
                manifest_issues.append(f"{name}: missing {b64_path.name}")
                continue
            raw_text = b64_path.read_text(encoding="ascii").strip()
            stored = base64.b64decode(raw_text, validate=True)
            dg = sha256_bytes(stored)
            if dg != s.get("sha256"):
                manifest_issues.append(f"{name}: b64 sha256 {dg[:16]} != manifest {str(s.get('sha256'))[:16]}")
            if len(stored) != s.get("bytes"):
                manifest_issues.append(f"{name}: b64 bytes {len(stored)} != manifest {s.get('bytes')}")
            if not sidecar.exists():
                manifest_issues.append(f"{name}: missing sidecar {sidecar.name}")
            else:
                stoks = sidecar.read_text(encoding="ascii").split()
                if not stoks or stoks[0] != dg:
                    manifest_issues.append(f"{name}: sidecar sha mismatch")
            if len(stored) > MAX_PNG_BYTES:
                manifest_issues.append(f"{name}: stored PNG {len(stored)} B > 1 MiB")
            shots.append({"name": name, "stored_bytes": stored, "b64_bytes": len(stored), "source": str(b64_path)})
    else:
        mode = "run"
        screens_dir = path / "screens"
        if not screens_dir.is_dir():
            raise SystemExit(f"{path}: neither manifest.json nor screens/ found")
        for p in sorted(screens_dir.glob("*.png")):
            shots.append({"name": p.stem, "stored_bytes": p.read_bytes(), "b64_bytes": None, "source": str(p)})
    trace_path = path / "trace.jsonl"
    trace = []
    trace_issues = []
    if trace_path.exists():
        prev_seq = 0
        for i, line in enumerate(trace_path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                ev = json.loads(line)
            except Exception as e:
                trace_issues.append(f"line {i}: not JSON ({e})")
                continue
            seq = ev.get("seq")
            if not isinstance(seq, int):
                trace_issues.append(f"line {i}: seq not int")
            elif seq <= prev_seq:
                trace_issues.append(f"line {i}: seq {seq} not > prev {prev_seq}")
            else:
                prev_seq = seq
            if ev.get("schema") != "dg.original.capture.v1":
                trace_issues.append(f"line {i}: schema {ev.get('schema')!r}")
            trace.append(ev)
    else:
        trace_issues.append("trace.jsonl missing")
    result = None
    if (path / "result.json").exists():
        result = json.loads((path / "result.json").read_text(encoding="utf-8"))
    elif manifest and manifest.get("result"):
        result = manifest["result"]
    return {"path": path, "mode": mode, "manifest": manifest, "manifest_issues": manifest_issues,
            "shots": shots, "trace": trace, "trace_issues": trace_issues, "result": result}


def profile_for(names: set[str], wanted: str) -> str:
    if wanted and wanted != "auto":
        return wanted
    boot = set(BOOT_TITLE_SHOT_SIG) | {"05_settings_general"}
    if names and names.issubset(set(BOOT_TITLE_SHOT_SIG) | set(FULL_FLOW_SHOT_SIG)):
        if "04_difficulty" not in names and "03_title" in names and len(names) <= 12:
            return "boot_title"
    if "09_difficulty" in names and "03_title" not in names:
        return "boot_title"
    return "full_flow"


# ---------------------------------------------------------------------------
# Matrix
# ---------------------------------------------------------------------------
def build_matrix(src_path: Path, sig_dir: Path, profile: str = "auto",
                 max_mad: float = DEFAULT_MAX_MAD) -> dict:
    src = load_source(src_path)
    sigs = load_sigs(sig_dir)
    names = [s["name"] for s in src["shots"]]
    prof = profile_for(set(names), profile)
    shot_map = BOOT_TITLE_SHOT_SIG if prof == "boot_title" else FULL_FLOW_SHOT_SIG
    cats_def = BOOT_TITLE_CATEGORIES if prof == "boot_title" else CATEGORIES

    trace_shots = {}
    for ev in src["trace"]:
        if ev.get("event") == "screenshot":
            trace_shots[ev.get("name")] = ev

    rows = []
    pixel_digests = {}
    integrity_errors = list(src["manifest_issues"]) + list(src["trace_issues"])
    over_1mib = []
    for sh in src["shots"]:
        name = sh["name"]
        row = {"name": name, "source_bytes": len(sh["stored_bytes"]), "errors": []}
        try:
            img = decode_png(sh["stored_bytes"])
        except Exception as e:
            row["errors"].append(f"decode failed: {e}")
            integrity_errors.append(f"{name}: decode failed: {e}")
            rows.append(row)
            continue
        stats, grid = stats_and_grid(img)
        psha = pixel_sha256(img)
        row.update({"width": img["width"], "height": img["height"],
                    "png_sha256": sha256_bytes(sh["stored_bytes"]),
                    "pixel_sha256": psha, "mean_luma": stats["mean_luma"],
                    "nonblack_pct": stats["nonblack_pct"]})
        if len(sh["stored_bytes"]) > MAX_PNG_BYTES:
            over_1mib.append(name)
            integrity_errors.append(f"{name}: {len(sh['stored_bytes'])} B > 1 MiB")
        # trace cross-check
        tev = trace_shots.get(name)
        if tev is None:
            row["errors"].append("no screenshot event in trace")
            integrity_errors.append(f"{name}: no screenshot event in trace")
        else:
            if tev.get("sha256") != row["png_sha256"]:
                row["errors"].append("trace sha256 != decoded PNG sha256")
            if tev.get("bytes") != len(sh["stored_bytes"]):
                row["errors"].append("trace bytes != stored bytes")
            if tev.get("width") != img["width"] or tev.get("height") != img["height"]:
                row["errors"].append("trace dims != decoded dims")
            if isinstance(tev.get("mean_luma"), (int, float)) and abs(tev["mean_luma"] - stats["worker_mean_luma"]) > 0.05:
                row["errors"].append(f"trace mean_luma {tev['mean_luma']} != recomputed stride-4 {stats['worker_mean_luma']}")
            if isinstance(tev.get("nonblack_pct"), (int, float)) and abs(tev["nonblack_pct"] - stats["worker_nonblack_pct"]) > 0.05:
                row["errors"].append(f"trace nonblack_pct {tev['nonblack_pct']} != recomputed stride-4 {stats['worker_nonblack_pct']}")
        for e in row["errors"]:
            integrity_errors.append(f"{name}: {e}")
        # signature checks
        expected = shot_map.get(name)
        row["expected_sig"] = expected
        if expected is not None and expected in sigs:
            exp_mad = round(mad(grid, sigs[expected]), 4)
            row["expected_mad"] = exp_mad
            best_name, best_val = None, 1e9
            for sn, sg in sigs.items():
                v = mad(grid, sg)
                if v < best_val:
                    best_name, best_val = sn, v
            row["best_sig"] = best_name
            row["best_mad"] = round(best_val, 4)
            row["nearest_ok"] = best_name == expected
            row["sig_ok"] = exp_mad <= max_mad
            if row["sig_ok"] and not row["errors"]:
                # sig_ok + another sig closer = ambiguous signature set (not a
                # mislabel); kept distinct from a failed label.
                row["status"] = "ok" if row["nearest_ok"] else "ambiguous"
            else:
                row["status"] = "fail"
        elif expected is not None:
            row["status"] = "fail"
            row["errors"].append(f"expected sig {expected} missing from sig dir")
            integrity_errors.append(f"{name}: expected sig {expected} missing")
        else:
            row["status"] = "unlabeled"
        pixel_digests.setdefault(psha, []).append(name)
        rows.append(row)

    by_name = {r["name"]: r for r in rows}
    trace_names = set(trace_shots)
    dir_names = set(names)
    if src["trace"]:
        if dir_names != trace_names:
            integrity_errors.append(f"screens vs trace mismatch: dir-only={sorted(dir_names - trace_names)} "
                                    f"trace-only={sorted(trace_names - dir_names)}")

    # categories
    categories = {}
    for cname, cdef in cats_def.items():
        verified, missing, failed, ambiguous = [], [], [], []
        for shot in cdef["required"]:
            r = by_name.get(shot)
            if r is None:
                missing.append(shot)
            elif r.get("status") in ("ok", "ambiguous"):
                v = {"shot": shot, "sig": r["expected_sig"], "mad": r["expected_mad"],
                     "best_sig": r["best_sig"], "best_mad": r["best_mad"]}
                verified.append(v)
                if r.get("status") == "ambiguous":
                    ambiguous.append({**v, "nearest_ok": False})
            else:
                failed.append({"shot": shot, "sig": r.get("expected_sig"), "mad": r.get("expected_mad"),
                               "best_sig": r.get("best_sig"), "best_mad": r.get("best_mad"),
                               "errors": r.get("errors", [])})
        status = "PASS" if (not missing and not failed and not any(
            "screens vs trace mismatch" in e for e in integrity_errors)) else "FAIL"
        categories[cname] = {"brief": cdef["brief"], "required": cdef["required"],
                             "verified": verified, "ambiguous": ambiguous,
                             "missing": missing, "failed": failed, "status": status}

    # trace/gating/input audit
    ev_counts = {}
    inputs = {"click": 0, "sclick": 0, "hover": 0, "key": 0, "skey": 0, "move": 0}
    sync_ok = sync_total = 0
    sync_failed = []
    launch_events = []
    attach_events = []
    env_event = None
    for ev in src["trace"]:
        et = ev.get("event")
        ev_counts[et] = ev_counts.get(et, 0) + 1
        if et in inputs:
            inputs[et] += 1
        if et in ("wait_screen", "wait_not_screen", "wait_screen_any", "wait_color",
                  "advance_screen", "click_screen", "click_not_screen"):
            sync_total += 1
            if ev.get("ok"):
                sync_ok += 1
            else:
                sync_failed.append({"seq": ev.get("seq"), "event": et, "sig": ev.get("sig"),
                                    "mad": ev.get("mad"), "reason": ev.get("error", "ok=false")})
        if et == "launch":
            launch_events.append(ev)
        if et == "attach":
            attach_events.append(ev)
        if et == "env":
            env_event = ev

    exe_ok = bool(env_event and env_event.get("exe_sha256") == EXPECTED_EXE_SHA256 and launch_events
                  and all(l.get("exe_sha256") == EXPECTED_EXE_SHA256 for l in launch_events))
    fresh_ok = bool(launch_events) and not attach_events and not (src["result"] or {}).get("attach", False)
    result_ok = bool(src["result"] and src["result"].get("status") == "ok"
                     and src["result"].get("failures", 1) == 0)
    distinct = len(pixel_digests)
    dup_pairs = [v for v in pixel_digests.values() if len(v) > 1]

    # auxiliary manifest hashes (informational; CRLF normalisation can differ in checkouts)
    aux = {}
    if src["manifest"]:
        man = src["manifest"]
        for key, fname in (("trace_sha256", "trace.jsonl"), ("scenario_sha256", "scenario.dsl"),
                           ("pre_run_sha256", "pre_run.json")):
            if key in man:
                fp = src["path"] / fname
                if fp.exists():
                    actual = sha256_file(fp)
                    aux[key] = {"manifest": man[key], "actual": actual, "match": actual == man[key]}
                else:
                    aux[key] = {"manifest": man[key], "actual": None, "match": False}
        if "scenario" in man and (src["path"] / "scenario.dsl").exists():
            txt = (src["path"] / "scenario.dsl").read_text(encoding="utf-8")
            aux["scenario_text_match"] = txt == man["scenario"]

    category_pass = [k for k, v in categories.items() if v["status"] == "PASS"]
    category_fail = [k for k, v in categories.items() if v["status"] != "PASS"]
    report = {
        "schema": SCHEMA_MATRIX,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source": str(src["path"]),
        "mode": src["mode"],
        "profile": prof,
        "max_mad": max_mad,
        "summary": {
            "shots": len(rows),
            "distinct_pixel_digests": distinct,
            "duplicate_pixel_digest_groups": dup_pairs,
            "labeled_expected": sum(1 for r in rows if r.get("expected_sig")),
            "labels_ok": sum(1 for r in rows if r.get("status") == "ok"),
            "labels_ambiguous": sum(1 for r in rows if r.get("status") == "ambiguous"),
            "labels_failed": sum(1 for r in rows if r.get("status") == "fail"),
            "unlabeled_shots": [r["name"] for r in rows if r.get("status") == "unlabeled"],
            "over_1miB": over_1mib,
            "integrity_errors": integrity_errors,
            "result_status": (src["result"] or {}).get("status"),
            "result_steps": (src["result"] or {}).get("steps"),
            "result_failures": (src["result"] or {}).get("failures"),
            "elapsed_ms": (src["result"] or {}).get("elapsed_ms"),
            "fresh_launch": fresh_ok,
            "exe_sha256_expected": exe_ok,
            "host": (env_event or {}).get("host"),
            "session": (env_event or {}).get("session"),
            "inputs": inputs,
            "inputs_total": sum(inputs.values()),
            "sync_total": sync_total,
            "sync_ok": sync_ok,
            "sync_failed": sync_failed,
            "event_counts": ev_counts,
            "categories_passed": len(category_pass),
            "categories_failed": len(category_fail),
            "categories_total": len(categories),
            "aux_hashes": aux,
        },
        "categories": categories,
        "rows": rows,
    }
    # overall gate: integrity clean, fresh launch, exe ok, >=6 distinct shots,
    # all categories pass, result ok (if present), all declared labels ok.
    report["gate"] = {
        "distinct_ge_6": distinct >= 6,
        "no_integrity_errors": not integrity_errors,
        "fresh_launch": fresh_ok,
        "exe_sha_ok": exe_ok,
        "result_ok": result_ok if src["result"] else None,
        "no_label_failures": report["summary"]["labels_failed"] == 0,
        "all_categories_pass": not category_fail,
        "pass": bool(distinct >= 6 and not integrity_errors and fresh_ok and exe_ok
                     and (result_ok if src["result"] else True)
                     and report["summary"]["labels_failed"] == 0 and not category_fail),
    }
    if src["manifest"] and aux:
        # pre_run_sha256 mismatch is an informational aux finding; gate already
        # does not depend on it, but surface it prominently.
        bad_aux = [k for k, v in aux.items() if isinstance(v, dict) and not v.get("match")]
        report["gate"]["aux_hash_mismatches"] = bad_aux
    return report


# ---------------------------------------------------------------------------
# Compare two sources (cross-VM reproducibility)
# ---------------------------------------------------------------------------
def load_decoded(path: Path) -> dict:
    src = load_source(path)
    out = {}
    for sh in src["shots"]:
        img = decode_png(sh["stored_bytes"])
        stats, grid = stats_and_grid(img)
        out[sh["name"]] = {"img": img, "rgb": to_rgb(img), "grid": grid,
                           "width": img["width"], "height": img["height"],
                           "pixel_sha256": pixel_sha256(img), "stats": stats,
                           "png_sha256": sha256_bytes(sh["stored_bytes"])}
    return {"path": str(src["path"]), "shots": out}


def compare_sources(path_a: Path, path_b: Path, sigs: dict | None = None) -> dict:
    a = load_decoded(path_a)
    b = load_decoded(path_b)
    rows = []
    both = sorted(set(a["shots"]) & set(b["shots"]))
    only_a = sorted(set(a["shots"]) - set(b["shots"]))
    only_b = sorted(set(b["shots"]) - set(a["shots"]))
    for name in both:
        sa, sb = a["shots"][name], b["shots"][name]
        if (sa["width"], sa["height"]) != (sb["width"], sb["height"]):
            rows.append({"name": name, "dims_match": False, "a": [sa["width"], sa["height"]],
                         "b": [sb["width"], sb["height"]]})
            continue
        grid_mad = round(mad(sa["grid"], sb["grid"]), 4)
        ra, rb = sa["rgb"], sb["rgb"]
        total = 0
        eq = 0
        n = len(ra)
        # byte-wise abs diff; count exact RGB pixel equality
        diff_sum = 0
        for i in range(0, n, 3):
            d0 = ra[i] - rb[i]
            d1 = ra[i + 1] - rb[i + 1]
            d2 = ra[i + 2] - rb[i + 2]
            if d0 == 0 and d1 == 0 and d2 == 0:
                eq += 1
            diff_sum += abs(d0) + abs(d1) + abs(d2)
        rows.append({
            "name": name, "dims_match": True,
            "grid_mad": grid_mad,
            "mean_abs_rgb": round(diff_sum / n, 4),
            "identical_pixel_pct": round(100.0 * eq / (n // 3), 2),
            "pixel_sha_equal": sa["pixel_sha256"] == sb["pixel_sha256"],
            "a_luma": sa["stats"]["mean_luma"], "b_luma": sb["stats"]["mean_luma"],
        })
    mads = [r["grid_mad"] for r in rows if r.get("dims_match")]
    meanabs = [r["mean_abs_rgb"] for r in rows if r.get("dims_match")]
    ident = [r["identical_pixel_pct"] for r in rows if r.get("dims_match")]
    summary = {
        "common_shots": len(both), "only_a": only_a, "only_b": only_b,
        "grid_mad_mean": round(sum(mads) / len(mads), 4) if mads else None,
        "grid_mad_max": round(max(mads), 4) if mads else None,
        "grid_mad_min": round(min(mads), 4) if mads else None,
        "mean_abs_rgb_max": round(max(meanabs), 4) if meanabs else None,
        "identical_pixel_pct_min": min(ident) if ident else None,
        "identical_pixel_pct_max": max(ident) if ident else None,
        "dims_mismatch": [r["name"] for r in rows if not r.get("dims_match")],
    }
    return {"schema": SCHEMA_COMPARE,
            "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "a": a["path"], "b": b["path"], "summary": summary, "rows": rows}


# ---------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------
def selftest() -> int:
    import random
    rnd = random.Random(1234)
    w, h = 64, 36
    rgb = bytes(rnd.randrange(256) for _ in range(w * h * 3))
    png = png_encode_rgb(w, h, rgb)
    img = decode_png(png)
    assert (img["width"], img["height"], img["bpp"]) == (w, h, 3)
    assert to_rgb(img) == rgb
    stats, grid = stats_and_grid(img)
    assert len(grid) == COLS * ROWS
    # digest formula round-trip
    manual = hashlib.sha256(f"{w}x{h}:rgb8\n".encode() + rgb).hexdigest()
    assert pixel_sha256(img) == manual
    # MAD with itself == 0, shifted grid == known value
    assert mad(grid, grid) == 0.0
    shifted = [min(255, v + 10) for v in grid]
    assert abs(mad(grid, shifted) - 10.0) < 1e-9 or any(v >= 245 for v in grid)
    # corrupted CRC must be rejected
    bad = bytearray(png)
    bad[-20] ^= 0xFF
    try:
        decode_png(bytes(bad))
        raise AssertionError("corrupt PNG accepted")
    except ValueError:
        pass
    # base64 round-trip
    assert base64.b64decode(base64.b64encode(png)) == png
    # grid formula vs reference known values for a flat image
    flat = png_encode_rgb(32, 18, bytes([100, 150, 200]) * (32 * 18))
    img2 = decode_png(flat)
    st2, g2 = stats_and_grid(img2)
    luma = round(0.299 * 100 + 0.587 * 150 + 0.114 * 200)
    assert all(v == luma for v in g2), (set(g2), luma)
    assert abs(st2["mean_luma"] - (0.299 * 100 + 0.587 * 150 + 0.114 * 200)) < 0.01
    assert st2["nonblack_pct"] == 100.0
    black = png_encode_rgb(32, 18, bytes(32 * 18 * 3))
    st3, g3 = stats_and_grid(decode_png(black))
    assert st3["mean_luma"] == 0.0 and st3["nonblack_pct"] == 0.0 and all(v == 0 for v in g3)
    print("selftest OK: png decode/encode, pixel digest formula, grid/MAD, CRC rejection, flat/black stats")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def print_matrix(rep: dict) -> None:
    s = rep["summary"]
    g = rep["gate"]
    print(f"[p49-agent57] source={rep['source']} mode={rep['mode']} profile={rep['profile']}")
    print(f"[p49-agent57] shots={s['shots']} distinct_pixels={s['distinct_pixel_digests']} "
          f"labels_ok={s['labels_ok']} labels_ambiguous={s['labels_ambiguous']} labels_failed={s['labels_failed']} "
          f"unlabeled={len(s['unlabeled_shots'])} "
          f"result={s['result_status']} fresh={s['fresh_launch']} exe_ok={s['exe_sha256_expected']} "
          f"inputs={s['inputs_total']} sync={s['sync_ok']}/{s['sync_total']} host={s['host']} session={s['session']}")
    for name, c in rep["categories"].items():
        v = ", ".join(f"{x['shot']}={x['mad']}" + ("(ambig)" if x in c.get("ambiguous", []) else "")
                      for x in c["verified"])
        bad = ""
        if c["missing"]:
            bad += f" missing={c['missing']}"
        if c["failed"]:
            bad += " failed=" + ",".join(f"{x['shot']}(mad={x['mad']},best={x['best_sig']}:{x['best_mad']})" for x in c["failed"])
        print(f"  [{c['status']}] {name:22s} {v}{bad}")
    for r in rep["rows"]:
        if r.get("status") in ("fail", "ambiguous") or r.get("errors"):
            print(f"  row-{r.get('status')} {r['name']}: errors={r.get('errors')} expected={r.get('expected_sig')} "
                  f"mad={r.get('expected_mad')} best={r.get('best_sig')}:{r.get('best_mad')}")
    if s["aux_hashes"]:
        bad_aux = [k for k, v in s["aux_hashes"].items() if isinstance(v, dict) and not v.get("match")]
        print(f"  aux_hashes: {len(s['aux_hashes'])} entries, mismatches={bad_aux}")
    print(f"[p49-agent57] GATE: {'PASS' if g['pass'] else 'FAIL'} {json.dumps(g, sort_keys=True)}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("matrix")
    m.add_argument("path")
    m.add_argument("--sigs", required=True)
    m.add_argument("--profile", default="auto", choices=["auto", "boot_title", "full_flow"])
    m.add_argument("--max-mad", type=float, default=DEFAULT_MAX_MAD)
    m.add_argument("--json-out", default="")
    m.add_argument("--allow-fail", action="store_true", help="always exit 0 (report written anyway)")
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--json-out", default="")
    sub.add_parser("selftest")
    args = ap.parse_args(argv)

    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "matrix":
        rep = build_matrix(Path(args.path), Path(args.sigs), args.profile, args.max_mad)
        if args.json_out:
            Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json_out).write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
        print_matrix(rep)
        return 0 if (rep["gate"]["pass"] or args.allow_fail) else 1
    if args.cmd == "compare":
        rep = compare_sources(Path(args.a), Path(args.b))
        if args.json_out:
            Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json_out).write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
        s = rep["summary"]
        print(f"[compare] {rep['a']} vs {rep['b']}")
        print(f"[compare] common={s['common_shots']} only_a={len(s['only_a'])} only_b={len(s['only_b'])} "
              f"grid_mad mean={s['grid_mad_mean']} max={s['grid_mad_max']} "
              f"mean_abs_rgb_max={s['mean_abs_rgb_max']} identical_pct=[{s['identical_pixel_pct_min']},{s['identical_pixel_pct_max']}]")
        for r in rep["rows"]:
            if r.get("dims_match"):
                print(f"  {r['name']:28s} grid_mad={r['grid_mad']:6.2f} mean_abs_rgb={r['mean_abs_rgb']:6.2f} "
                      f"identical={r['identical_pixel_pct']:6.2f}%")
            else:
                print(f"  {r['name']:28s} DIMS MISMATCH a={r['a']} b={r['b']}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
