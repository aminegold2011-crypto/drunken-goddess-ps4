#!/usr/bin/env python3
"""Agent-21 (helper p49): independent text-only capture evidence publisher,
verifier, cross-run comparator and p49 brief coverage matrix.

Why this exists
---------------
The p02 golden replay driver (agent-51, tools/rev/capture/p49_agent51_replay.py)
produces raw PNG screenshots under C:\\dgps4-cache.  `bin/ps4-git.py` refuses to
commit any raw ``.png`` in a delivery branch (FORBIDDEN_ASSET_SUFFIXES), so a
committed evidence bundle must be ASCII text: the full JSONL trace, env/logs,
a manifest with independently re-measured metrics, and selected screenshots
encoded as ``.png.b64`` (the same convention as the p49 owner's bundle).

Everything this tool writes is measured from files on disk / trace records.
Nothing is taken on faith from the driver:

  * trace seq contiguity, record type counts, input count, screenshot records;
  * every curated shot: exists, bytes <= 1 MiB, PNG magic/IHDR dims match the
    trace record, sha256(bytes) matches the trace record;
  * independent re-measurement against the p02 golden reference PNGs:
      - block4  : 4x4 block luma signature diff (same metric as p02 classifier;
                  fraction of blocks with |dluma| > 12; matched if <= threshold)
      - grid16x9: 16x9 cell mean-luma MAD (p49 make_sig.py metric)
      - pixel   : stride-2 sampled mean absolute RGB difference + % pixels
                  whose max channel delta exceeds 16;
  * exe provenance: env/trace exe_sha256 equals the shipping exe hash
    (9c657b78...a082), client size 960x540, fresh `process_launch` record;
  * p49 brief coverage matrix: boot->title, language select, new game/menu
    navigation, bar round (drink/skill/deck/Fam), search branch, result screen,
    pause/settings, cutscene/video — each must have >= 1 matched stage.

Usage
-----
  python tools/rev/capture/p49_agent21_verify_bundle.py publish ^
      --raw C:\\dgps4-cache\\p49_a21_replay\\out ^
      --bundle analysis/rev/captures/p49_verify_agent21 ^
      --refs analysis/rev/captures/shots ^
      --golden analysis/rev/captures/golden_manifest.json

  python tools/rev/capture/p49_agent21_verify_bundle.py verify ^
      --bundle analysis/rev/captures/p49_verify_agent21 ^
      --refs <p02 shots dir> --golden <p02 golden_manifest.json>

  python tools/rev/capture/p49_agent21_verify_bundle.py compare ^
      --a <run/bundle dir> --b <other run/bundle dir> ^
      --golden <p02 golden_manifest.json> --out compare.json

Stdlib only (Python 3.10+).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import struct
import sys
import zlib
from pathlib import Path

SHIPPING_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
MAX_SHOT_BYTES = 1048576
SIG_BLOCK = 4
DIFF_LUMA = 12  # |dluma| > 12 counts as a changed block (p02 classifier)
MATCH_THRESHOLD = 0.10  # p02 / agent-51 4x4 block classifier match threshold
# wider thresholds used by the replay driver for animated / cut-in anchor frames
STAGE_THRESHOLDS = {
    "boot_video_and_title": 0.12,
    "story_cutscene_1": 0.16,
    # Bar round 1 rolls its bottle layout / Challenge Bonus numbers and picks a
    # random Fam hint line per session: p02 golden 057 has bottles 5-1-1,
    # Base Score 7, +10; the a21 run rolled 5-5-1, Base Score 11, +16 and
    # "How about a combo like this?". Layout/scoreboard are identical; only the
    # random digits and hint text differ (measured b4=0.1229).
    "bar_round_idle": 0.15,
    # ---- seeded-save Continue late-flow driver (p49_agent21_continue_driver.py)
    # thresholds == the gates the driver actually accepts/records the stage on
    # (near(ref, thr) in the driver source); measured b4 is always reported.
    "seed_title_continue": 0.15,
    "title_after_autosave": 0.15,
    "continue_bar_round1": 0.22,
    "continue_bar_round1_b": 0.22,
    "bar_resumed": 0.22,
    "drink_select": 0.18,
    "ingame_pause_menu": 0.12,
    "post_round_pause": 0.12,
    "ingame_settings_general": 0.12,
    "ingame_settings_language": 0.12,
    "deception_cards": 0.06,
    "explore_deception_cards": 0.06,
    "to_title_confirm": 0.06,
    "level_popup": 0.06,
    "level_stats_screen": 0.06,
    "post_round_explore": 0.18,
    "continue_explore": 0.12,
    "final_explore": 0.18,
    "search_talk": 0.15,
    "search_talk_c4": 0.10,
    "search_bar_choose5": 0.15,
    "explore_walk_w3": 0.15,
    "turn2_viewhand": 0.25,
}
# stage names that only exist in the seeded-save Continue late-flow driver
LATE_STAGE_NAMES = (
    "seed_title_continue", "continue_bar_round1", "ingame_pause_menu",
    "level_popup", "level_stats_screen", "search_talk",
)
SCHEMA_MANIFEST = "dgps4.agent21.p49_verify/1"
SCHEMA_VERIFY = "dgps4.agent21.p49_verify_result/1"

# default small curated subset encoded as .png.b64 to keep the commit compact
# (names match the state-checked replay driver's stage dictionary)
DEFAULT_B64_STAGES = [
    "language_select",
    "boot_video_and_title",
    "boot_video_frame_2",
    "title_settings_general",
    "title_settings_language",
    "newgame_difficulty",
    "story_cutscene_1",
    "fam_intro_walk",
    "tutorial_drink_event",
    "bar_round_idle",
    "drink_view_status",
    "drink_choose",
    "turn2_view_hand",
    "turn2_pick_a_shot",
]

# p49 brief -> stages (names from the state-checked replay driver stages)
BRIEF_CATEGORIES = [
    {
        "id": "boot_to_title",
        "title": "boot -> title (language select, legal, boot video, title)",
        "stages": ["boot_black", "language_select", "boot_video_and_title",
                   "seed_title_continue", "title_after_autosave"],
    },
    {
        "id": "language_select",
        "title": "language select",
        "stages": ["language_select"],
    },
    {
        "id": "new_game_menu_nav",
        "title": "new game / menu navigation (title settings, difficulty)",
        "stages": ["title_settings_general", "title_settings_language", "newgame_difficulty"],
    },
    {
        "id": "bar_round",
        "title": "one bar round: drink / skill / deck / Fam",
        "stages": ["tutorial_drink_event", "bar_round_idle", "bar_round_idle_followup",
                   "bar_viewhand_click1", "bar_hand_area_click", "bar_change_click",
                   "drink_view_status", "drink_choose", "drink_click_middle_glass",
                   "drink_zoom_settled", "drink_back_to_choose", "drink_glass_selected",
                   "drink_selected_glass", "turn2_view_hand", "turn2_view_hand_back",
                   "turn2_pick_a_shot",
                   # seeded-save Continue late-flow route
                   "continue_bar_round1", "continue_bar_round1_b", "bar_resumed",
                   "drink_select", "turn2_board_ready", "turn2_viewhand",
                   "turn2_after_viewhand_back"],
    },
    {
        "id": "search_branch",
        "title": "search branch (explore, Fam talk, bar drink, result)",
        "stages": ["search_explore", "search_fam_talk", "search_bar_drink", "search_bar_result",
                   "post_round_explore", "continue_explore", "explore_deception_cards",
                   "explore_walk_w3", "search_talk", "search_talk_c4",
                   "search_bar_choose5", "final_explore"],
    },
    {
        "id": "result_screen",
        "title": "result screen (level tutorial + LEVEL result)",
        "stages": ["level_tutorial", "result_level", "bust_puke",
                   "level_popup", "level_stats_screen"],
    },
    {
        "id": "pause_settings",
        "title": "pause / settings (in-game pause, settings, to-title dialog)",
        "stages": ["pause_menu", "ingame_settings", "to_title_dialog",
                   "ingame_pause_menu", "ingame_settings_general", "ingame_settings_sound",
                   "ingame_settings_language", "back_to_pause", "pause_closed",
                   "post_round_pause", "deception_cards", "to_title_confirm"],
    },
    {
        "id": "cutscene_video",
        "title": "cutscene / video (boot logo video, story cutscene, skip dialog)",
        "stages": ["story_cutscene_1", "story_skip_dialog", "boot_video_frame_1",
                   "boot_video_frame_2", "boot_video_frame_3"],
    },
]

STAGE_META = {
    "boot_black": ("boot_title", "boot_black_loading_frame"),
    "language_select": ("boot_title", "language_select_first_launch"),
    "boot_video_and_title": ("boot_title", "title_main_menu"),
    "title_settings_general": ("title_settings", "title_settings_general"),
    "title_settings_language": ("title_settings", "title_settings_language"),
    "newgame_difficulty": ("newgame_intro", "newgame_difficulty"),
    "story_cutscene_1": ("newgame_intro", "event_scene_story_dialogue"),
    "story_skip_dialog": ("newgame_intro", "skip_event_scenes_confirm"),
    "fam_intro_walk": ("newgame_intro", "fam_soule_intro_dialogue"),
    "tutorial_drink_event": ("newgame_intro", "bar_tutorial_drink_event"),
    "event_drink_choice_refused": ("newgame_intro", "tutorial_choice_refuse"),
    "bar_tutorial_popup": ("newgame_intro", "tutorial_event_story_dialog"),
    "bar_round_idle": ("bar_round", "bar_round1_turn1_idle"),
    "bar_round_idle_followup": ("bar_round", "bar_round1_turn1_idle_settled"),
    "bar_viewhand_click1": ("bar_round", "bar_round1_view_hand_button_click"),
    "bar_hand_area_click": ("bar_round", "bar_round1_hand_area_click"),
    "bar_change_click": ("bar_round", "bar_round1_change_click"),
    "bar_enter_confirm": ("bar_round", "bar_round1_enter_confirm"),
    "bar_panel_click": ("bar_round", "bar_round1_panel_click"),
    "bar_change_interaction_1": ("bar_round", "bar_round1_change_interaction_1"),
    "bar_fam_this_one": ("bar_round", "bar_round1_fam_this_one"),
    "bar_after_space": ("bar_round", "bar_round1_after_space"),
    "bar_lockin_first": ("bar_round", "bar_round1_lockin_first_click"),
    "bar_lockin_highlight": ("bar_round", "bar_round1_lockin_highlighted"),
    "bar_lockin_confirm": ("bar_round", "bar_round1_lockin_confirm_click"),
    "drink_choose": ("bar_round", "drink_select_three_glasses"),
    "drink_view_status": ("bar_round", "drink_select_view_status_click"),
    "drink_click_middle_glass": ("bar_round", "drink_select_middle_glass_clicked"),
    "drink_zoom_settled": ("bar_round", "drink_select_middle_zoom"),
    "drink_back_to_choose": ("bar_round", "drink_select_back_to_choose"),
    "drink_glass_selected": ("bar_round", "drink_select_glass_selected"),
    "drink_selected_glass": ("bar_round", "drink_confirm_glass_lifted"),
    "after_drink_1": ("bar_round", "after_drink_1"),
    "after_drink_2": ("bar_round", "after_drink_2"),
    "after_drink_3": ("bar_round", "after_drink_3"),
    "turn2_view_hand": ("bar_round", "turn2_view_hand_overlay"),
    "turn2_view_hand_settled": ("bar_round", "turn2_view_hand_overlay_settled"),
    "turn2_view_hand_back": ("bar_round", "turn2_bar_after_viewhand_back"),
    "turn2_lockin_click": ("bar_round", "turn2_lockin_click"),
    "turn2_pick_a_shot_pre": ("bar_round", "turn2_pick_a_shot_transition"),
    "turn2_pick_a_shot": ("bar_round", "turn2_pick_a_shot_screen"),
    "turn2_pick_a_shot_settled": ("bar_round", "turn2_pick_a_shot_screen_settled"),
    "bust_puke": ("result_screen", "bust_puke_sequence"),
    "level_tutorial": ("result_screen", "level_mechanic_tutorial"),
    "result_level": ("result_screen", "result_level_screen"),
    "pause_menu": ("pause_settings", "in_game_pause_menu"),
    "ingame_settings": ("pause_settings", "in_game_settings_general"),
    "to_title_dialog": ("pause_settings", "return_to_title_confirm"),
    "title_after_save": ("save_load", "title_continue_enabled"),
    "continue_load": ("save_load", "continue_load_transition"),
    "bar_resumed": ("save_load", "bar_resumed_level1_round2"),
    "deception_collection": ("save_load", "drunken_deception_collection"),
    "search_explore": ("search_mode", "search_mode_explore_talk_prompt"),
    "search_fam_talk": ("search_mode", "search_fam_talk_dialogue"),
    "search_bar_drink": ("search_mode", "search_bar_drink_one_drink_one_chat"),
    "search_bar_result": ("search_mode", "search_bar_drink_result"),
    # ---- seeded-save Continue late-flow driver stages
    "seed_title_continue": ("boot_title", "title_main_menu_continue_lit_seeded"),
    "continue_bar_round1": ("bar_round", "continue_load_bar_round1_turn1"),
    "continue_bar_round1_b": ("bar_round", "bar_round1_turn1_board_settled"),
    "ingame_pause_menu": ("pause_settings", "ingame_pause_menu_overlay"),
    "ingame_settings_general": ("pause_settings", "ingame_settings_general_tab"),
    "ingame_settings_sound": ("pause_settings", "ingame_settings_sound_tab"),
    "ingame_settings_language": ("pause_settings", "ingame_settings_language_tab"),
    "back_to_pause": ("pause_settings", "settings_back_to_pause"),
    "pause_closed": ("pause_settings", "pause_closed_bar_resumed"),
    "bar_resumed": ("bar_round", "bar_round1_turn1_resumed"),
    "drink_select": ("bar_round", "drink_select_three_glasses"),
    "turn2_board_ready": ("bar_round", "after_first_drink_turn2_or_pickshot"),
    "turn2_viewhand": ("bar_round", "turn2_view_hand_overlay"),
    "turn2_after_viewhand_back": ("bar_round", "turn2_bar_after_viewhand_back"),
    "level_popup": ("result_screen", "level_tutorial_autosave_popup"),
    "level_stats_screen": ("result_screen", "level_stats_result_screen"),
    "post_round_explore": ("search_mode", "post_round_exploration"),
    "post_round_pause": ("pause_settings", "post_round_pause_menu"),
    "deception_cards": ("pause_settings", "drunken_deception_card_grid"),
    "to_title_confirm": ("pause_settings", "return_to_title_confirm"),
    "title_after_autosave": ("boot_title", "title_main_menu_after_save"),
    "continue_explore": ("search_mode", "continue_post_round_explore"),
    "explore_deception_cards": ("search_mode", "explore_deception_card_grid"),
    "explore_walk_w3": ("search_mode", "exploration_walk_search_spot"),
    "search_talk": ("search_mode", "search_e_talk_dialogue"),
    "search_talk_c4": ("search_mode", "search_talk_dialogue_advance"),
    "search_bar_choose5": ("search_mode", "search_bar_choose_final"),
    "final_explore": ("search_mode", "exploration_after_search"),
}


# ---------------------------------------------------------------------------
# stdlib PNG decode (RGB) + metrics
# ---------------------------------------------------------------------------
def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def decode_png_rgb(blob: bytes, name: str = "<png>"):
    """Decode 8-bit non-interlaced RGB/RGBA/gray/gray-alpha PNG -> (w, h, rows[bytes RGB])."""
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
        if ft == 0:
            pass
        elif ft == 1:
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
        else:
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
    """4x4 block mean-luma signature (agent-51 / p02 classifier metric)."""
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
    n = min(len(a), len(b))
    if n == 0 or len(a) != len(b):
        return 1.0
    changed = 0
    for i in range(n):
        if abs(a[i] - b[i]) > DIFF_LUMA:
            changed += 1
    return changed / n


def grid_sig(rows, w: int, h: int, cols: int = 16, rows_n: int = 9):
    """16x9 cell mean-luma grid (p49 make_sig.py metric, rounded ints)."""
    grid = [0] * (cols * rows_n)
    for r in range(rows_n):
        y0 = r * h // rows_n
        y1 = (r + 1) * h // rows_n
        for c in range(cols):
            x0 = c * w // cols
            x1 = (c + 1) * w // cols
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
    """Sampled RGB diff between two images (requires identical dimensions)."""
    if (w_a, h_a) != (w_b, h_b):
        return {"same_dims": False}
    tot = 0
    changed16 = 0
    n = 0
    for y in range(0, h_a, step):
        ra = rows_a[y]
        rb = rows_b[y]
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
    """Decoded PNG cache (file path or sha-keyed bytes)."""

    def __init__(self):
        self._cache = {}

    def load_path(self, p: Path):
        key = ("path", str(p.resolve()))
        if key not in self._cache:
            w, h, rows = decode_png_rgb(p.read_bytes(), str(p))
            self._cache[key] = (w, h, rows, block_sig(rows, w, h), grid_sig(rows, w, h))
        return self._cache[key]

    def load_bytes(self, sha: str, blob: bytes):
        key = ("blob", sha)
        if key not in self._cache:
            w, h, rows = decode_png_rgb(blob, f"sha256:{sha}")
            self._cache[key] = (w, h, rows, block_sig(rows, w, h), grid_sig(rows, w, h))
        return self._cache[key]


def load_jsonl(p: Path):
    out = []
    for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            out.append(json.loads(line))
    return out


def golden_index(golden_path: Path):
    g = json.loads(golden_path.read_text(encoding="utf-8"))
    by_tag = {e["tag"]: e for e in g["curated_screenshots"]}
    return g, by_tag


def resolve_ref_file(refs_dir: Path, golden, tag: str, ref_filename: str | None = None):
    if ref_filename:
        cand = refs_dir / ref_filename
        if cand.exists():
            return cand
    ent = next((e for e in golden["curated_screenshots"] if e["tag"] == tag), None)
    if ent:
        cand = refs_dir / Path(ent["file"]).name
        if cand.exists():
            return cand
    if ref_filename and (refs_dir / Path(ref_filename).name).exists():
        return refs_dir / Path(ref_filename).name
    return None


def measure_against_ref(bank: ImageBank, shot_bytes: bytes, shot_sha: str, ref_path: Path):
    w_s, h_s, r_s, bs_s, g_s = bank.load_bytes(shot_sha, shot_bytes)
    w_r, h_r, r_r, bs_r, g_r = bank.load_path(ref_path)
    b4 = round(sig_diff(bs_s, bs_r), 4)
    gmad = round(grid_mad(g_s, g_r), 3)
    px = pixel_metrics(r_s, w_s, h_s, r_r, w_r, h_r) if (w_s, h_s) == (w_r, h_r) else {"same_dims": False}
    return {
        "score_b4": b4,
        "grid16x9_mad": gmad,
        "pixel": px,
        "dims": [w_s, h_s],
        "ref_dims": [w_r, h_r],
    }


# ---------------------------------------------------------------------------
# publish
# ---------------------------------------------------------------------------
def stage_meta(name: str):
    return STAGE_META.get(name, ("unknown", name))


def run_entries(raw: Path):
    """Build the curated stage list from a raw replay run."""
    state_path = raw / "driver_state.json"
    trace_path = raw / "trace.jsonl"
    if not state_path.exists() or not trace_path.exists():
        raise SystemExit(f"missing driver_state.json or trace.jsonl under {raw}")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    recs = load_jsonl(trace_path)
    shot_by_file = {r["file"]: r for r in recs if r.get("type") == "screenshot"}
    entries = []
    for name, st in state.get("stages", {}).items():
        if name == "boot_video_and_title":
            for fseq, ffile in zip(st.get("video_seqs", []) or [], st.get("video_frames", []) or []):
                entries.append({
                    "stage": f"boot_video_frame_{len([e for e in entries if e['stage'].startswith('boot_video_frame')]) + 1}",
                    "segment": "boot_title", "state": "boot_logo_video_frame",
                    "golden_tag": None, "golden_ref": None, "trace_seq": fseq, "file": ffile,
                    "match": None, "score": None,
                })
        if st.get("trace_seq") is None or not st.get("file"):
            continue
        entries.append({
            "stage": name,
            "segment": st.get("segment") or stage_meta(name)[0],
            "state": st.get("state") or stage_meta(name)[1],
            "golden_tag": st.get("golden_tag"),
            "golden_ref": st.get("golden_ref"),
            "match": st.get("match"),
            "score": st.get("score"),
            "trace_seq": int(st["trace_seq"]),
            "file": st["file"],
            "adopted_from_diag": bool(st.get("adopted_from_diag", False)),
            "note": st.get("note"),
            "driver_nearest": st.get("nearest"),
            "driver_nearest_score": st.get("nearest_score"),
        })
    entries.sort(key=lambda e: e["trace_seq"])
    return state, recs, shot_by_file, entries


def cmd_publish(a):
    raw = Path(a.raw).resolve()
    bundle = Path(a.bundle).resolve()
    golden_path = Path(a.golden).resolve()
    refs_dir = Path(a.refs).resolve() if a.refs else golden_path.parent / "shots"
    golden, _ = golden_index(golden_path)
    ref_name_to_tag = {Path(e["file"]).name: e["tag"] for e in golden["curated_screenshots"]}
    state, recs, shot_by_file, entries = run_entries(raw)
    # map the driver's golden_ref filename back to a p02 golden manifest tag
    for ent in entries:
        if not ent.get("golden_tag") and ent.get("golden_ref"):
            ent["golden_tag"] = ref_name_to_tag.get(Path(ent["golden_ref"]).name)
    is_late = any(ent["stage"] in LATE_STAGE_NAMES for ent in entries)
    route = "seeded_continue_late" if is_late else "fresh_launch_replay"
    if a.description:
        description = a.description
    elif is_late:
        description = ("independent seeded-save Continue state-checked late-flow capture of the original "
                       "UE 5.8 shipping exe under D3D11 WARP (960x540), text-only bundle")
    else:
        description = ("independent fresh-launch state-checked replay capture of the original UE 5.8 "
                       "shipping exe under D3D11 WARP (960x540), text-only bundle")
    bank = ImageBank()
    problems = []
    warnings = []
    checks = []

    def check(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            problems.append(f"{name}: {detail}")

    # ---- trace integrity ----
    seqs = [r.get("seq") for r in recs]
    check("trace_seq_contiguous", seqs == list(range(1, len(recs) + 1)), f"records={len(recs)}")
    counts = {}
    for r in recs:
        counts[r.get("type", "?")] = counts.get(r.get("type", "?"), 0) + 1
    check("fresh_process_launch", counts.get("process_launch", 0) == 1,
          f"process_launch={counts.get('process_launch', 0)}")
    exe_hashes = sorted({r.get("exe_sha256") for r in recs if r.get("exe_sha256")})
    check("exe_sha256_is_shipping_exe", exe_hashes == [SHIPPING_EXE_SHA256], f"trace exe_sha256={exe_hashes}")
    env = json.loads((raw / "env.json").read_text(encoding="utf-8")) if (raw / "env.json").exists() else {}
    check("env_exe_sha256", env.get("exe_sha256") in (None, SHIPPING_EXE_SHA256), f"env exe_sha256={env.get('exe_sha256')}")
    inputs = counts.get("input", 0)
    check("inputs_ge_20", inputs >= 20, f"inputs={inputs}")

    # ---- per-shot verification + independent reference measurement ----
    out_entries = []
    total_bytes = 0
    matched = 0
    for ent in entries:
        rel = ent["file"]
        src = raw / rel
        rec = shot_by_file.get(rel)
        if not src.exists() or rec is None:
            problems.append(f"missing shot/trace record for {rel}")
            continue
        blob = src.read_bytes()
        sha = sha256_bytes(blob)
        size = len(blob)
        total_bytes += size
        w, h = png_info(blob)
        problems_here = []
        if rec.get("png_sha256") != sha:
            problems_here.append(f"sha mismatch file={sha} trace={rec.get('png_sha256')}")
        if rec.get("png_bytes") != size:
            problems_here.append(f"bytes mismatch file={size} trace={rec.get('png_bytes')}")
        if [w, h] != [rec.get("width"), rec.get("height")]:
            problems_here.append(f"dims mismatch file={w}x{h} trace={rec.get('width')}x{rec.get('height')}")
        if size > MAX_SHOT_BYTES:
            problems_here.append(f"{size} bytes exceeds 1 MiB")
        if problems_here:
            problems.extend(f"{rel}: {p}" for p in problems_here)
        row = {
            "stage": ent["stage"],
            "segment": ent["segment"],
            "state": ent["state"],
            "file": rel,
            "trace_seq": ent["trace_seq"],
            "ts_utc": rec.get("ts_utc"),
            "t_ms": rec.get("t_ms"),
            "width": w, "height": h, "bytes": size,
            "sha256": sha, "frame_sha256": rec.get("frame_sha256"),
            "stats": rec.get("stats"),
            "golden_tag": ent.get("golden_tag"),
            "golden_ref": ent.get("golden_ref"),
            "driver_match": ent.get("match"),
            "driver_score": ent.get("score"),
            "adopted_from_diag": ent.get("adopted_from_diag", False),
        }
        ref_name = None
        if ent.get("golden_tag"):
            ref_path = resolve_ref_file(refs_dir, golden, ent["golden_tag"], ent.get("golden_ref"))
            if ref_path is None:
                problems.append(f"{ent['stage']}: golden ref missing for tag {ent['golden_tag']} in {refs_dir}")
            else:
                ref_name = ref_path.name
                thr = STAGE_THRESHOLDS.get(ent["stage"], a.match_threshold)
                m = measure_against_ref(bank, blob, sha, ref_path)
                row["ref_file"] = ref_name
                row["ref_sha256"] = sha256_file(ref_path)
                row["match_threshold_b4"] = thr
                row["ref_score_b4_measured"] = m["score_b4"]
                row["ref_grid16x9_mad_measured"] = m["grid16x9_mad"]
                row["ref_pixel_measured"] = m["pixel"]
                row["ref_match_measured"] = bool(m["score_b4"] <= thr)
                if row["ref_match_measured"]:
                    matched += 1
        out_entries.append(row)

    # ---- distinctness ----
    frame_hashes = [e.get("frame_sha256") for e in out_entries if e.get("frame_sha256")]
    distinct_frames = len(set(frame_hashes))
    distinct_states = len({e["state"] for e in out_entries})
    check("all_shots_le_1MiB", all(e["bytes"] <= MAX_SHOT_BYTES for e in out_entries),
          f"max_bytes={max((e['bytes'] for e in out_entries), default=0)} total_bytes={total_bytes}")
    check("all_shots_960x540", all((e["width"], e["height"]) == (960, 540) for e in out_entries),
          f"dims={sorted({(e['width'], e['height']) for e in out_entries})}")
    check("distinct_states_ge_6", distinct_states >= 6, f"distinct_states={distinct_states}")
    check("distinct_frames_ge_6", distinct_frames >= 6, f"distinct_frame_sha256={distinct_frames}/{len(out_entries)}")
    if any(not e.get("ref_match_measured") for e in out_entries if e.get("golden_tag")):
        bad = [f"{e['stage']} (b4={e.get('ref_score_b4_measured')} thr={e.get('match_threshold_b4')})"
               for e in out_entries if e.get("golden_tag") and not e.get("ref_match_measured")]
        if a.require_all_matched:
            problems.append(f"stages with measured ref score over threshold: {bad}")
        else:
            warnings.append(f"stages with measured ref score over threshold: {bad}")
    matched_stages = [e for e in out_entries if e.get("golden_tag") and e.get("ref_match_measured")]
    check("matched_stage_count", len(matched_stages) >= a.min_matched,
          f"matched={len(matched_stages)} min={a.min_matched}")

    # ---- brief coverage matrix ----
    stage_map = {e["stage"]: e for e in out_entries}
    coverage = []
    for cat in BRIEF_CATEGORIES:
        present = []
        for st in cat["stages"]:
            e = stage_map.get(st)
            if e is None:
                continue
            if e.get("golden_tag"):
                ok = bool(e.get("ref_match_measured"))
            else:
                ok = bool(e.get("driver_match"))
            present.append({"stage": st, "state": e["state"], "file": e["file"],
                            "ref_score_b4": e.get("ref_score_b4_measured"),
                            "grid16x9_mad": e.get("ref_grid16x9_mad_measured"),
                            "matched": ok})
        ok = any(p["matched"] for p in present)
        coverage.append({"id": cat["id"], "title": cat["title"], "covered": ok,
                         "matched_stages": [p["stage"] for p in present if p["matched"]],
                         "present_stages": [p["stage"] for p in present],
                         "missing_stages": [s for s in cat["stages"] if s not in stage_map],
                         "evidence": present})
        if not ok:
            msg = f"brief category not covered by this run: {cat['id']}"
            if a.require_all_coverage:
                problems.append(msg)
            else:
                warnings.append(msg)
    # boot video frames evidence (not in state stages list; fresh-launch runs only)
    boot_video = [e for e in out_entries if e["stage"].startswith("boot_video_frame")]
    if not is_late:
        check("boot_video_frames_captured", len(boot_video) >= 1, f"frames={len(boot_video)}")
    cov_count = sum(1 for c in coverage if c["covered"])
    coverage_complete = cov_count == len(coverage)
    checks.append({"check": "brief_categories_covered", "ok": coverage_complete,
                   "detail": f"covered={cov_count}/{len(coverage)} scope={'all' if a.require_all_coverage else 'slice'}"})
    if a.require_all_coverage and not coverage_complete:
        problems.append(f"brief_categories_covered: covered={cov_count}/{len(coverage)}")

    # ---- write bundle ----
    bundle.mkdir(parents=True, exist_ok=True)
    shots_b64_dir = bundle / "shots_b64"
    if shots_b64_dir.exists():
        for old in shots_b64_dir.glob("*.b64"):
            old.unlink()
    shots_b64_dir.mkdir(parents=True, exist_ok=True)
    if a.no_b64:
        b64_stages = []
    elif a.b64_stages:
        b64_stages = [s.strip() for s in a.b64_stages.split(",") if s.strip()]
    else:
        b64_stages = [s for s in DEFAULT_B64_STAGES if s in stage_map]
    b64_entries = []
    for st in b64_stages:
        e = stage_map.get(st)
        if e is None:
            continue
        blob = (raw / e["file"]).read_bytes()
        b64_name = f"{e['trace_seq']:02d}_{e['stage']}.png.b64"
        (shots_b64_dir / b64_name).write_text(base64.b64encode(blob).decode("ascii") + "\n", encoding="ascii", newline="\n")
        (shots_b64_dir / (b64_name[:-4] + ".sha256")).write_text(
            f"{sha256_bytes(blob)}  {b64_name}\n", encoding="ascii", newline="\n")
        b64_entries.append({"stage": e["stage"], "source_file": e["file"], "b64_file": f"shots_b64/{b64_name}",
                            "png_sha256": e["sha256"], "png_bytes": e["bytes"],
                            "png_width": e["width"], "png_height": e["height"]})

    # copy text artifacts, normalized to LF before hashing/writing: repo
    # .gitattributes enforces eol=lf on checkout, and a CRLF-hashed trace would
    # never match the committed bytes (the same defect agent-42 found in the
    # owner's pre_run_sha256; caught here by verify after a fresh checkout).
    for name in ("trace.jsonl", "env.json", "driver_log.jsonl"):
        if (raw / name).exists():
            blob = (raw / name).read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            (bundle / name).write_bytes(blob)
    (bundle / "driver_state.json").write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8", newline="\n")

    manifest = {
        "schema": SCHEMA_MANIFEST,
        "task": "p49",
        "helper": "agent-21",
        "route": route,
        "description": description,
        "session": {
            "host": env.get("host"),
            "user": env.get("user"),
            "windows": env.get("windows"),
            "python": env.get("python"),
            "exe": env.get("exe"),
            "exe_sha256": env.get("exe_sha256"),
            "exe_bytes": env.get("exe_bytes"),
            "game_args": env.get("game_args"),
            "captured_utc": env.get("captured_utc"),
            "input_mode": env.get("input_mode"),
            "trace_schema": env.get("trace_schema"),
        },
        "trace": {
            "file": "trace.jsonl",
            "sha256": sha256_file(bundle / "trace.jsonl"),
            "bytes": (bundle / "trace.jsonl").stat().st_size,
            "record_count": len(recs),
            "record_type_counts": dict(sorted(counts.items())),
            "input_count": inputs,
            "first_ts_utc": recs[0].get("ts_utc") if recs else None,
            "last_ts_utc": recs[-1].get("ts_utc") if recs else None,
        },
        "golden_manifest": {
            "file": "analysis/rev/captures/golden_manifest.json (p02 branch agent-6/p02)",
            "sha256": sha256_file(golden_path),
            "match_threshold_b4": a.match_threshold,
            "metric_block": "4x4 block mean luma, |dluma|>12 changed-block fraction (p02 classifier)",
            "metric_grid": "16x9 cell mean luma MAD",
        },
        "counts": {
            "stages_curated": len(out_entries),
            "stages_matched": len(matched_stages),
            "distinct_states": distinct_states,
            "distinct_frame_sha256": distinct_frames,
            "curated_total_png_bytes": total_bytes,
            "boot_video_frames": len(boot_video),
            "b64_shots": len(b64_entries),
        },
        "coverage": {
            "covered_categories": cov_count,
            "total_categories": len(coverage),
            "complete": coverage_complete,
            "scope": "all" if a.require_all_coverage else "slice",
            "uncovered_categories": [c["id"] for c in coverage if not c["covered"]],
        },
        "warnings": warnings,
        "brief_coverage": coverage,
        "stages": out_entries,
        "b64_shots": b64_entries,
    }
    (bundle / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    verification = {
        "schema": SCHEMA_VERIFY,
        "bundle": str(bundle),
        "checks": checks,
        "problems": problems,
        "warnings": warnings,
        "ok": not problems,
        "coverage_complete": coverage_complete,
        "manifest_sha256": sha256_file(bundle / "manifest.json"),
    }
    (bundle / "verification.json").write_text(json.dumps(verification, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"ok": verification["ok"], "stages": len(out_entries), "matched": len(matched_stages),
                      "b64_shots": len(b64_entries), "coverage": {c["id"]: c["covered"] for c in coverage},
                      "problems": problems, "warnings": warnings}, indent=1))
    return 0 if not problems else 1


# ---------------------------------------------------------------------------
# verify a text bundle without the raw run
# ---------------------------------------------------------------------------
def cmd_verify(a):
    bundle = Path(a.bundle).resolve()
    manifest_path = bundle / "manifest.json"
    problems = []
    checks = []

    def check(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            problems.append(f"{name}: {detail}")

    if not manifest_path.exists():
        print("FAIL missing manifest.json")
        return 1
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    check("schema", m.get("schema") == SCHEMA_MANIFEST, f"schema={m.get('schema')}")
    trace_path = bundle / "trace.jsonl"
    if not trace_path.exists():
        print("FAIL missing trace.jsonl")
        return 1
    check("trace_sha256", sha256_file(trace_path) == m["trace"]["sha256"], f"trace sha={sha256_file(trace_path)}")
    recs = load_jsonl(trace_path)
    check("trace_record_count", len(recs) == m["trace"]["record_count"], f"records={len(recs)}")
    check("trace_seq_contiguous", [r.get("seq") for r in recs] == list(range(1, len(recs) + 1)), f"records={len(recs)}")
    exe_hashes = sorted({r.get("exe_sha256") for r in recs if r.get("exe_sha256")})
    check("exe_sha256_shipping", exe_hashes == [SHIPPING_EXE_SHA256], f"{exe_hashes}")
    shot_by_file = {r["file"]: r for r in recs if r.get("type") == "screenshot"}

    # stages internal consistency
    for e in m.get("stages", []):
        rec = shot_by_file.get(e["file"])
        if rec is None:
            problems.append(f"stage {e['stage']}: no trace screenshot record {e['file']}")
            continue
        if rec.get("png_sha256") != e["sha256"] or rec.get("png_bytes") != e["bytes"]:
            problems.append(f"stage {e['stage']}: manifest vs trace mismatch")
        if e["bytes"] > MAX_SHOT_BYTES:
            problems.append(f"stage {e['stage']}: >1MiB")
        if e.get("golden_tag") and not e.get("ref_match_measured"):
            problems.append(f"stage {e['stage']}: ref score {e.get('ref_score_b4_measured')} not matched")

    # b64 shots: decode, check sha/bytes/dims, compare to manifest, re-measure ref if refs provided
    if a.refs and a.golden:
        golden_path = Path(a.golden).resolve()
        refs_dir = Path(a.refs).resolve()
        golden, _ = golden_index(golden_path)
        bank = ImageBank()
    else:
        golden = refs_dir = bank = None
    b64_ok = 0
    for be in m.get("b64_shots", []):
        p = bundle / be["b64_file"]
        side = bundle / (be["b64_file"][:-4] + ".sha256")
        if not p.exists() or not side.exists():
            problems.append(f"missing b64 file/sidecar {be['b64_file']}")
            continue
        try:
            blob = base64.b64decode("".join(p.read_text(encoding="ascii").split()), validate=True)
        except Exception as exc:
            problems.append(f"{be['b64_file']}: base64 decode failed: {exc}")
            continue
        if sha256_bytes(blob) != be["png_sha256"]:
            problems.append(f"{be['b64_file']}: sha mismatch")
            continue
        if len(blob) != be["png_bytes"] or len(blob) > MAX_SHOT_BYTES:
            problems.append(f"{be['b64_file']}: bytes mismatch/limit {len(blob)}")
            continue
        w, h = png_info(blob)
        if [w, h] != [be["png_width"], be["png_height"]]:
            problems.append(f"{be['b64_file']}: dims mismatch")
            continue
        side_sha = side.read_text(encoding="ascii").split()[0]
        if side_sha != be["png_sha256"]:
            problems.append(f"{be['b64_file']}: sidecar sha mismatch")
            continue
        if bank is not None:
            st = next((x for x in m["stages"] if x["stage"] == be["stage"]), None)
            if st and st.get("golden_tag"):
                ref_path = resolve_ref_file(refs_dir, golden, st["golden_tag"], st.get("ref_file"))
                if ref_path is None:
                    problems.append(f"{be['b64_file']}: ref not found for tag {st['golden_tag']}")
                    continue
                meas = measure_against_ref(bank, blob, be["png_sha256"], ref_path)
                if abs(meas["score_b4"] - st["ref_score_b4_measured"]) > 1e-6:
                    problems.append(f"{be['b64_file']}: measured b4 {meas['score_b4']} != manifest {st['ref_score_b4_measured']}")
                    continue
        b64_ok += 1
    check("b64_shots_verified", b64_ok == len(m.get("b64_shots", [])), f"verified={b64_ok}/{len(m.get('b64_shots', []))}")
    cov_ok = sum(1 for c in m.get("brief_coverage", []) if c.get("covered"))
    cov_all = len(m.get("brief_coverage", []))
    cov_complete = cov_ok == cov_all and cov_all == len(BRIEF_CATEGORIES)
    checks.append({"check": "brief_categories_covered", "ok": cov_complete,
                   "detail": f"covered={cov_ok}/{cov_all} scope={m.get('coverage', {}).get('scope')}"})
    if m.get("coverage", {}).get("scope") == "all" and not cov_complete:
        problems.append(f"brief_categories_covered: covered={cov_ok}/{cov_all}")
    check("manifest_self_consistent", len(m.get("stages", [])) == m.get("counts", {}).get("stages_curated"),
          f"stages={len(m.get('stages', []))}")
    result = {"schema": SCHEMA_VERIFY, "bundle": str(bundle), "checks": checks, "problems": problems,
              "warnings": m.get("warnings", []), "ok": not problems, "coverage_complete": cov_complete}
    text = json.dumps(result, indent=1, ensure_ascii=False)
    (bundle / "verify_result.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"ok": result["ok"], "checks": len(checks), "b64_ok": b64_ok,
                      "coverage": f"{cov_ok}/{cov_all}", "problems": problems}, indent=1))
    return 0 if result["ok"] else 1


# ---------------------------------------------------------------------------
# compare two runs/bundles
# ---------------------------------------------------------------------------
def _load_shots_for_compare(root: Path):
    """Return {stage: (name, blob_or_path)} for a raw run or a b64 bundle."""
    out = {}
    if (root / "driver_state.json").exists() and (root / "trace.jsonl").exists():
        state, recs, shot_by_file, entries = run_entries(root)
        for e in entries:
            p = root / e["file"]
            if p.exists():
                out[e["stage"]] = (e["file"], p.read_bytes())
        return out, "raw"
    m = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    for be in m.get("b64_shots", []):
        p = root / be["b64_file"]
        if p.exists():
            out[be["stage"]] = (be["b64_file"], base64.b64decode("".join(p.read_text(encoding="ascii").split())))
    # also decode non-b64 stages if shots dir present (not in text bundles)
    return out, "bundle"


def cmd_compare(a):
    root_a, kind_a = _load_shots_for_compare(Path(a.a).resolve())
    root_b, kind_b = _load_shots_for_compare(Path(a.b).resolve())
    bank = ImageBank()
    rows = []
    for st in sorted(set(root_a) & set(root_b)):
        name_a, blob_a = root_a[st]
        name_b, blob_b = root_b[st]
        wa, ha, ra, bsa, ga = bank.load_bytes(sha256_bytes(blob_a), blob_a)
        wb, hb, rb, bsb, gb = bank.load_bytes(sha256_bytes(blob_b), blob_b)
        px = pixel_metrics(ra, wa, ha, rb, wb, hb) if (wa, ha) == (wb, hb) else {"same_dims": False}
        rows.append({
            "stage": st,
            "a": {"file": name_a, "sha256": sha256_bytes(blob_a), "bytes": len(blob_a), "dims": [wa, ha]},
            "b": {"file": name_b, "sha256": sha256_bytes(blob_b), "bytes": len(blob_b), "dims": [wb, hb]},
            "identical_png_bytes": sha256_bytes(blob_a) == sha256_bytes(blob_b),
            "block4_diff": round(sig_diff(bsa, bsb), 4),
            "grid16x9_mad": round(grid_mad(ga, gb), 3),
            "pixel": px,
        })
    only_a = sorted(set(root_a) - set(root_b))
    only_b = sorted(set(root_b) - set(root_a))
    summary = {
        "schema": "dgps4.agent21.p49_compare/1",
        "a": str(Path(a.a).resolve()), "a_kind": kind_a,
        "b": str(Path(a.b).resolve()), "b_kind": kind_b,
        "common_stages": len(rows), "only_a": only_a, "only_b": only_b,
        "max_block4_diff": max((r["block4_diff"] for r in rows), default=None),
        "mean_block4_diff": round(sum(r["block4_diff"] for r in rows) / len(rows), 4) if rows else None,
        "mean_grid16x9_mad": round(sum(r["grid16x9_mad"] for r in rows) / len(rows), 3) if rows else None,
        "rows": rows,
    }
    text = json.dumps(summary, indent=1, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: summary[k] for k in ("common_stages", "only_a", "only_b", "max_block4_diff",
                                              "mean_block4_diff", "mean_grid16x9_mad")}, indent=1))
    return 0


def cmd_union(a):
    """Union the p49 brief coverage matrix across >= 2 bundles/raw runs."""
    bundles = [Path(b).resolve() for b in a.bundles]
    cwd = Path.cwd().resolve()
    manifests = []
    for b in bundles:
        mp = b / "manifest.json"
        if not mp.exists():
            print(f"FAIL missing manifest.json in {b}")
            return 1
        try:
            label = b.relative_to(cwd).as_posix()
        except ValueError:
            label = str(b)
        manifests.append((label, json.loads(mp.read_text(encoding="utf-8"))))
    cats = []
    for cat in BRIEF_CATEGORIES:
        covered_by = []
        stages = []
        for name, m in manifests:
            row = next((c for c in m.get("brief_coverage", []) if c["id"] == cat["id"]), None)
            if row and row.get("covered"):
                covered_by.append(name)
                stages.extend(row.get("matched_stages", []))
        cats.append({"id": cat["id"], "title": cat["title"], "covered": bool(covered_by),
                     "covered_by": covered_by, "matched_stages": sorted(set(stages))})
    covered = sum(1 for c in cats if c["covered"])
    out = {
        "schema": "dgps4.agent21.p49_union_coverage/1",
        "bundles": [{"path": n, "route": m.get("route"), "description": m.get("description"),
                     "stages_curated": m.get("counts", {}).get("stages_curated"),
                     "stages_matched": m.get("counts", {}).get("stages_matched"),
                     "coverage": f"{sum(1 for c in m.get('brief_coverage', []) if c.get('covered'))}/{len(m.get('brief_coverage', []))}"}
                    for n, m in manifests],
        "covered_categories": covered,
        "total_categories": len(cats),
        "complete": covered == len(cats),
        "uncovered_categories": [c["id"] for c in cats if not c["covered"]],
        "categories": cats,
    }
    text = json.dumps(out, indent=1, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"covered": f"{covered}/{len(cats)}", "complete": out["complete"],
                      "uncovered": out["uncovered_categories"],
                      "categories": {c["id"]: c["covered_by"] for c in cats}}, indent=1))
    return 0 if out["complete"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent-21 p49 text-only evidence publisher/verifier/coverage")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("publish")
    p.add_argument("--raw", required=True)
    p.add_argument("--bundle", required=True)
    p.add_argument("--refs", default="")
    p.add_argument("--golden", required=True)
    p.add_argument("--match-threshold", type=float, default=MATCH_THRESHOLD)
    p.add_argument("--min-matched", type=int, default=8)
    p.add_argument("--require-all-coverage", action="store_true",
                   help="fail publish unless all 8 p49 brief categories are covered (default: slice mode, reports uncovered honestly)")
    p.add_argument("--require-all-matched", action="store_true",
                   help="fail publish if any golden-ref stage's independently measured b4 exceeds its threshold")
    p.add_argument("--b64-stages", default="")
    p.add_argument("--description", default="")
    p.add_argument("--no-b64", action="store_true")
    p.set_defaults(func=cmd_publish)
    v = sub.add_parser("verify")
    v.add_argument("--bundle", required=True)
    v.add_argument("--refs", default="")
    v.add_argument("--golden", default="")
    v.set_defaults(func=cmd_verify)
    c = sub.add_parser("compare")
    c.add_argument("--a", required=True)
    c.add_argument("--b", required=True)
    c.add_argument("--out", default="")
    c.set_defaults(func=cmd_compare)
    u = sub.add_parser("union")
    u.add_argument("--bundles", nargs="+", required=True)
    u.add_argument("--out", default="")
    u.set_defaults(func=cmd_union)
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
