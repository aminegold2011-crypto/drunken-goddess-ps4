#!/usr/bin/env python3
# AGENT-21 SNAPSHOT NOTE: logic snapshot of agent-51's
# tools/rev/capture/p49_agent51_continue.py (sha256 919dd17baea3f914a9bf441e05195578312faf39233851ca2b9b2482ac11356a)
# with the import line renamed to the byte-identical agent-21 replay
# snapshot p49_agent21_replay.py (sha256 1bca8fc7c30da850a6a5577b727664afd46382c6fdb1d5b65bf97c5841e6e274)
# and agent-21's resume fix: Drv.ev(kind, **fields) cannot take a kwarg named
# 'kind'; the three diagnostics calls passing kind=k now pass detected_kind=k
# (without this the first run crashed with TypeError after turn2_board_ready).
# Run on a21 as an independent second-VM replicate; logic credited to agent-51/agent-33.
"""Agent-51 (helper p49): seeded-save "Continue" late-flow capture driver.

Why this driver exists
----------------------
``p49_agent51_replay.py`` drives a *fresh* launch through boot -> title ->
language select -> settings -> new game -> cutscene -> Fam walk -> bar round 1
-> drink select -> Turn 2 skill pick, and records that evidence.  This companion
driver covers the LATE-flow screens the brief also asks for -- Level Result,
in-game pause/settings, return-to-title, Continue -> exploration, and the search
(E -> Talk -> bar choose) branch -- from a real in-game autosave written by the
original exe at Level 1 Round 1 Turn 1 (``GameData.sav`` 2190 B) plus
``SystemData.sav`` (1866 B, language/legal state).

It runs on the SAME p02 transport as the replay driver: ``dg_capture_interactive.py``
launched in the interactive console session via ``run_in_session.ps1``, driven
through the ``<ctl>/command.json`` protocol with real SendInput clicks/keys and
real desktop-DC BitBlt screenshots.  Output is the standard p02
``trace.jsonl`` + ``shots/*.png`` + ``driver_state.json`` so
``p49_agent51_publish.py`` / ``p49_agent51_verify.py`` bundle and verify it
unchanged.

The click/key sequence and screen-classification thresholds follow the verified
seeded-save scenario published by agent-33 (helper p49, branch
``agent-33/help-p49``): every step is gated on the live frame, the
``ui_kind`` region classifier distinguishes the Turn board / Pick-a-Shot /
3-glass Choose screens, and every accepted anchor is matched against the 32 p02
golden reference PNGs (4x4 block luma signature, see ``p49_agent51_replay.py``).

Seed saves are NOT committed (game runtime data): pass them with
``--seed-game`` / ``--seed-system``; the script hashes them, copies them into the
console user's ``AppData/LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK`` and
records the hashes in the driver log.

Usage::

    python tools/rev/capture/p49_agent51_continue.py --launch ^
        --out C:\\dgps4-a51\\tools_tmp\\p49run_cont\\out ^
        --ctl C:\\dgps4-a51\\tools_tmp\\p49run_cont\\ctl ^
        --seed-game C:\\path\\GameData.sav --seed-system C:\\path\\SystemData.sav
"""
from __future__ import annotations

import argparse
import datetime
import json
import shutil
import struct
import sys
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import p49_agent21_replay as rep  # noqa: E402  (agent-21: snapshot module name; byte-identical to agent-51 p49_agent51_replay.py)

REPO_ROOT = rep.REPO_ROOT
SAVE_DIR = Path(r"C:\Users\runneradmin\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK")
GAME_SAVE = "GameData.sav"
SYSTEM_SAVE = "SystemData.sav"

# p02 golden reference file names (analysis/rev/captures/shots/).
REF_TITLE_CONTINUE = "139_title_after_save_b.png"
REF_BAR_IDLE = "057_bar_idle_1.png"
REF_BAR_VIEWHAND = "058_bar_viewhand.png"
REF_PAUSE = "127_ingame_pause4.png"
REF_SETTINGS_GENERAL = "129_ingame_settings2.png"
REF_SETTINGS_LANGUAGE = "012_settings_language.png"
REF_DRINK_CHOOSE = "086_drink_choose_mid.png"
REF_TURN2_VIEWHAND = "094_turn2_viewhand.png"
REF_LEVEL_POPUP = "118_after_fade.png"
REF_LEVEL_STATS = "121_after_level_ok2.png"
REF_CONTINUE_LOAD = "142_continue_load3.png"
REF_DECEPTION = "144_deception_click_b.png"
REF_EXPLORE_W3 = "149_explore_w3.png"
REF_TO_TITLE = "137_to_title_dlg_b.png"
REF_SEARCH_TALK = "152_search_talk_d1.png"
REF_SEARCH_TALK_C4 = "157_search_talk_c4.png"
REF_SEARCH_BAR_CHOOSE5 = "162_search_bar_choose5.png"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


# ---------------------------------------------------------------------------
# Stdlib PNG decode -> RGB + luma metrics + region means (classifier inputs).
# ---------------------------------------------------------------------------
def decode_png_rgb(path: Path) -> tuple[bytes, int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path}")
    pos = 8
    idat = bytearray()
    w = h = None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            w, h, bd, ct, _cm, _fm, im = struct.unpack(">IIBBBBB", chunk)
            if bd != 8 or ct != 2 or im != 0:
                raise ValueError(f"unsupported PNG format bd={bd} ct={ct} im={im}: {path}")
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
    if w is None or h is None:
        raise ValueError(f"missing IHDR: {path}")
    stride = w * 3
    raw = zlib.decompress(bytes(idat))
    rows: list[bytearray] = []
    prev = bytearray(stride)
    p = 0
    for _y in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(3, stride):
                line[i] = (line[i] + line[i - 3]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - 3] if i >= 3 else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - 3] if i >= 3 else 0
                b = prev[i]
                c = prev[i - 3] if i >= 3 else 0
                pa = abs(b - c)
                pb = abs(a - c)
                pc = abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        elif f != 0:
            raise ValueError(f"bad PNG filter {f}: {path}")
        rows.append(line)
        prev = line
    return b"".join(bytes(r) for r in rows), w, h


def frame_stats(rgb: bytes, w: int, h: int) -> tuple[float, float]:
    """(mean block luma, nonblack_pct) using the same conventions as agent-33:
    luma = mean of 4x4 block mean int(luma); nonblack = pixels with R+G+B > 24."""
    stride = w * 3
    bs = 4
    inv = 1.0 / (bs * bs)
    total = 0.0
    nb = 0
    nblk = 0
    for by in range(0, h, bs):
        for bx in range(0, w, bs):
            s = 0.0
            for dy in range(bs):
                row = rgb[(by + dy) * stride + bx * 3:(by + dy) * stride + (bx + bs) * 3]
                for o in range(0, len(row), 3):
                    s += 0.299 * row[o] + 0.587 * row[o + 1] + 0.114 * row[o + 2]
            total += int(s * inv)
            nblk += 1
    for o in range(0, len(rgb), 3):
        if rgb[o] + rgb[o + 1] + rgb[o + 2] > 24:
            nb += 1
    return round(total / max(1, nblk), 3), round(nb * 100.0 / max(1, w * h), 3)


def region_mean(rgb: bytes, w: int, x0: int, y0: int, x1: int, y1: int) -> tuple[float, float, float]:
    stride = w * 3
    sr = sg = sb = 0
    n = 0
    for y in range(y0, y1):
        row = rgb[y * stride + x0 * 3:y * stride + x1 * 3]
        for o in range(0, len(row), 3):
            sr += row[o]
            sg += row[o + 1]
            sb += row[o + 2]
            n += 1
    if not n:
        return 0.0, 0.0, 0.0
    return sr / n, sg / n, sb / n


# ---------------------------------------------------------------------------
# Observation wrapper: screenshot probe + classify + pixel stats.
# ---------------------------------------------------------------------------
class Cont:
    def __init__(self, drv: rep.Driver):
        self.drv = drv
        self._attempts: dict[str, int] = {}

    def probe(self, tag: str, state: str | None = None, note: str | None = None) -> dict:
        info = self.drv.snapshot_probe(tag, classify=True, state=state, note=note)
        rgb, w, h = decode_png_rgb(Path(info["path_s"]))
        luma, nb = frame_stats(rgb, w, h)
        info.update({"rgb": rgb, "w": w, "h": h, "luma": luma, "nonblack_pct": nb})
        return info

    def auto(self, prefix: str, state: str | None = None, note: str | None = None) -> dict:
        n = self._attempts.get(prefix, 0) + 1
        self._attempts[prefix] = n
        return self.probe(f"{prefix}_{n:02d}", state=state, note=note)

    def wait(self, prefix: str, pred, timeout_s: float, interval_s: float = 2.0,
             state: str | None = None, note: str | None = None) -> dict | None:
        # Each probe itself costs ~3-5 s on WARP (BitBlt + classify), so use
        # the full polling budget instead of giving up when probe+interval
        # would cross the deadline.
        deadline = time.time() + timeout_s
        while True:
            info = self.auto(prefix, state=state, note=note)
            if pred(info):
                return info
            remaining = deadline - time.time()
            if remaining <= 0:
                return None
            time.sleep(min(interval_s, remaining))


def near(info: dict, ref: str, thr: float) -> bool:
    return info.get("nearest") == ref and isinstance(info.get("score"), (int, float)) and info["score"] <= thr


def near_any(info: dict, specs: list[tuple[str, float]]) -> bool:
    return any(near(info, ref, thr) for ref, thr in specs)


def is_level_popup(info: dict) -> bool:
    return near(info, REF_LEVEL_POPUP, 0.06)


def ui_kind(cont: Cont, info: dict) -> str:
    """Classify choose / turn board / pick-a-shot / other from the live frame."""
    if near(info, REF_DRINK_CHOOSE, 0.18):
        return "choose"
    r, g, b = region_mean(info["rgb"], info["w"], 700, 108, 935, 135)
    if 100.0 < r < 200.0 and 90.0 < g < 190.0 and 90.0 < b < 190.0 \
            and abs(r - g) < 40.0 and abs(r - b) < 40.0:
        return "turn2_board"
    r, g, b = region_mean(info["rgb"], info["w"], 850, 405, 915, 430)
    if r > 170.0 and (r - g) > 90.0 and (b - g) > 25.0:
        return "pick_shot"
    return "other"


def record(cont: Cont, name: str, ref: str | None, info: dict, segment: str, state: str,
           note: str, match: bool | None = None, extras: dict | None = None) -> None:
    drv = cont.drv
    if ref is not None:
        if match is None:
            match = near(info, ref, 0.20)
        score = info["score"] if info.get("nearest") == ref else info.get("score")
    else:
        score = info.get("score")
    drv.complete_stage(name, ref, info, score, segment, state, note, match, extras=extras)


def record_opt(cont: Cont, name: str, ref: str, thr: float, info: dict, segment: str, state: str,
               note: str, extras: dict | None = None) -> None:
    """Record with a golden ref only when the live frame actually matches it."""
    if near(info, ref, thr):
        record(cont, name, ref, info, segment, state, note, match=True, extras=extras)
    else:
        record(cont, name, None, info, segment, state, note, match=None, extras=extras)


def save_state() -> dict:
    out = {}
    for name in (GAME_SAVE, SYSTEM_SAVE):
        p = SAVE_DIR / name
        if p.exists():
            out[name] = {"size": p.stat().st_size, "sha256": rep.sha256_file(p),
                         "mtime_ns": p.stat().st_mtime_ns}
        else:
            out[name] = None
    return out


def prepare_seeds(drv: rep.Driver, args) -> dict:
    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    info = {"save_dir": str(SAVE_DIR)}
    for src_arg, dst_name in ((args.seed_game, GAME_SAVE), (args.seed_system, SYSTEM_SAVE)):
        if not src_arg:
            continue
        src = Path(src_arg).resolve()
        dst = SAVE_DIR / dst_name
        blob = src.read_bytes()
        dst.write_bytes(blob)
        info[dst_name] = {"source": str(src), "size": len(blob), "sha256": rep.sha256_file(dst)}
    drv.ev("seed_saves", **info)
    return info


# ---------------------------------------------------------------------------
# Screen-driving helpers (adaptation of agent-33's verified seeded scenario).
# ---------------------------------------------------------------------------
def resolve_choose_glass(cont: Cont, prefix: str) -> dict:
    drv = cont.drv
    drv.click(480, 360, 2400)
    info = cont.probe(f"{prefix}_glass_click")
    if ui_kind(cont, info) != "choose":
        return info
    drv.click(480, 285, 2400)
    info = cont.probe(f"{prefix}_confirm_click")
    if ui_kind(cont, info) != "choose":
        return info
    drv.click(480, 360, 2200)
    info = cont.probe(f"{prefix}_glass_click_2")
    if ui_kind(cont, info) != "choose":
        return info
    drv.click(480, 285, 2200)
    info = cont.probe(f"{prefix}_confirm_click_2")
    if ui_kind(cont, info) != "choose":
        return info
    diag = cont.probe(f"{prefix}_FAILED_choose_stuck")
    drv.ev("stage_failed", stage=prefix, expected="choose glass accepted",
           actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
    drv.save_state()
    raise rep.CtlError(f"{prefix}: Choose UI did not accept the middle-glass selection")


def resolve_pick_shot(cont: Cont, prefix: str) -> str:
    drv = cont.drv
    drv.click(480, 245, 1800)
    info = cont.probe(f"{prefix}_pick_1")
    k = ui_kind(cont, info)
    if k == "choose":
        return "choose"
    if k == "other":
        return "pick_shot"
    drv.click(865, 415, 2500)
    info = cont.probe(f"{prefix}_pick_2")
    k = ui_kind(cont, info)
    if k == "choose":
        return "choose"
    if k == "other":
        return "pick_shot"
    drv.click(480, 355, 1500)
    info = cont.probe(f"{prefix}_pick_3")
    k = ui_kind(cont, info)
    if k == "choose":
        return "choose"
    if k == "other":
        drv.click(480, 479, 2800)
        info = cont.probe(f"{prefix}_pick_4")
        return "choose" if ui_kind(cont, info) == "choose" else "pick_shot"
    for j in range(3):
        drv.click(480, 479, 2500)
        info = cont.probe(f"{prefix}_pick_retry_{j + 1}")
        k = ui_kind(cont, info)
        if k == "choose":
            return "choose"
        if k == "other":
            return "pick_shot"
    drv.ev("stage_failed", stage=prefix, expected="pick-shot complete", actual_nearest=info["nearest"],
           actual_score=info["score"], diag_file=info["file"], detected_kind=k)
    drv.save_state()
    raise rep.CtlError(f"{prefix}: Pick-a-Shot UI did not complete (kind={k})")


def resolve_glass_selection(cont: Cont, prefix: str, timeout_s: float = 60.0) -> str:
    drv = cont.drv
    deadline = time.time() + timeout_s
    other_since = None
    board_since = None
    last = None
    while time.time() < deadline:
        info = cont.auto(f"{prefix}_sel")
        last = info
        k = ui_kind(cont, info)
        if k == "choose":
            resolve_choose_glass(cont, prefix)
            return "choose"
        if k == "pick_shot":
            res = resolve_pick_shot(cont, prefix)
            if res != "choose":
                return "pick_shot"
            resolve_choose_glass(cont, prefix + "_choose")
            return "pick_shot+choose"
        if k == "turn2_board":
            other_since = None
            if board_since is None:
                board_since = time.time()
            elif time.time() - board_since > 2.5:
                drv.click(860, 430, 2500)
                cont.probe(f"{prefix}_board_lockin")
                board_since = time.time()
            else:
                drv.sleep(800)
            continue
        board_since = None
        if other_since is None:
            other_since = time.time()
        elif time.time() - other_since > 4.0:
            drv.click(480, 300, 1800)
            cont.probe(f"{prefix}_card_advance")
            other_since = time.time()
        else:
            drv.sleep(1000)
    diag = cont.probe(f"{prefix}_FAILED_no_ui")
    drv.ev("stage_failed", stage=prefix, expected="glass-selection UI", actual_nearest=diag["nearest"],
           actual_score=diag["score"], diag_file=diag["file"],
           last_nearest=(last or {}).get("nearest"))
    drv.save_state()
    raise rep.CtlError(f"{prefix}: no glass-selection UI appeared within {timeout_s}s")


def advance_until_kind(cont: Cont, target_kinds, max_clicks: int = 16,
                       click_xy: tuple[int, int] = (480, 430), prefix: str | None = None):
    drv = cont.drv
    tagged = {1: "a", 2: "b", 3: "c", 5: "d", 8: "e", 11: "f", 14: "g"}
    for i in range(1, max_clicks + 1):
        info = cont.probe(f"{prefix or 'adv'}_pre_{i:02d}")
        k = ui_kind(cont, info)
        if k in target_kinds:
            return info, k
        if is_level_popup(info):
            return info, "level_popup"
        drv.click(click_xy[0], click_xy[1], 2200 if i <= 3 else 1800)
        if prefix and i in tagged:
            info2 = cont.probe(f"{prefix}_{tagged[i]}")
            k2 = ui_kind(cont, info2)
            if k2 in target_kinds:
                return info2, k2
            if is_level_popup(info2):
                return info2, "level_popup"
        if i >= 6 and i % 3 == 0:
            drv.sleep(1500)
    info = cont.probe(f"{prefix or 'adv'}_final")
    return info, ui_kind(cont, info)


def board_lockin(cont: Cont, prefix: str) -> str:
    drv = cont.drv
    k = "turn2_board"
    for j in range(3):
        drv.click(860, 430, 2500)
        info = cont.probe(f"{prefix}_lockin_{j + 1}")
        k = ui_kind(cont, info)
        if k != "turn2_board":
            return k
        drv.sleep(1200)
    return k


def advance_to_level_popup(cont: Cont, max_turns: int = 4, max_clicks: int = 30,
                           prefix: str = "finish") -> dict:
    drv = cont.drv
    tagged = {1: "adv1", 3: "adv2", 5: "adv3", 8: "puke_a", 10: "puke_b", 12: "puke_c",
              14: "dlg_a2", 16: "dlg_b2", 18: "dlg_c2"}
    for turn in range(1, max_turns + 1):
        entered_ui = None
        for i in range(1, max_clicks + 1):
            info = cont.auto(f"{prefix}_t{turn}_p")
            if is_level_popup(info):
                return info
            k = ui_kind(cont, info)
            if k in ("choose", "pick_shot", "turn2_board"):
                entered_ui = k
                break
            drv.click(480, 430, 1900 if i <= 12 else 1500)
            if turn == 1 and i in tagged:
                info2 = cont.probe(f"{prefix}_{tagged[i]}")
                if is_level_popup(info2):
                    return info2
            if i >= 13 and i % 3 == 0:
                drv.sleep(2000)
        if entered_ui == "choose":
            resolve_glass_selection(cont, f"{prefix}_choose_{turn}", timeout_s=60.0)
            drv.sleep(2000)
            cont.probe(f"{prefix}_after_choose_{turn}")
            continue
        if entered_ui == "pick_shot":
            resolve_glass_selection(cont, f"{prefix}_pick_{turn}", timeout_s=60.0)
            drv.sleep(2000)
            cont.probe(f"{prefix}_after_pick_{turn}")
            continue
        if entered_ui == "turn2_board":
            cont.probe(f"{prefix}_turn{turn}_board")
            k2 = board_lockin(cont, f"{prefix}_turn{turn}")
            if k2 == "turn2_board":
                drv.click(698, 375, 1600)
                info = cont.probe(f"{prefix}_turn{turn}_ack")
                k2 = ui_kind(cont, info)
                if k2 == "turn2_board":
                    drv.click(860, 430, 2500)
                    info = cont.probe(f"{prefix}_turn{turn}_lockin_retry")
                    k2 = ui_kind(cont, info)
            if k2 == "turn2_board":
                diag = cont.probe(f"{prefix}_FAILED_board_stuck")
                drv.ev("stage_failed", stage=f"{prefix}_turn{turn}", expected="board leaves after Lock In",
                       actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
                drv.save_state()
                raise rep.CtlError(f"{prefix}: turn {turn} board did not leave after Lock In")
            if k2 in ("choose", "pick_shot"):
                res = resolve_glass_selection(cont, f"{prefix}_turn{turn}", timeout_s=60.0)
                cont.probe(f"{prefix}_turn{turn}_after_{res.replace('+', '_')}")
            drv.sleep(2000)
            cont.probe(f"{prefix}_turn{turn}_after_lockin")
            continue
        info = cont.wait(f"{prefix}_lpwait", is_level_popup, timeout_s=60.0, interval_s=1.5)
        if info is not None:
            return info
        break
    diag = cont.probe(f"{prefix}_FAILED_no_popup")
    drv.ev("stage_failed", stage=prefix, expected=REF_LEVEL_POPUP,
           actual_nearest=diag["nearest"], actual_score=diag["score"],
           top5=diag.get("top5"), diag_file=diag["file"])
    drv.save_state()
    raise rep.CtlError(f"{prefix}: level popup not reached after {max_turns} turns")


# ---------------------------------------------------------------------------
# Scenario stages
# ---------------------------------------------------------------------------
def stage_boot_title(cont: Cont, timeout_s: float = 900.0) -> None:
    drv = cont.drv
    if drv.done("seed_title_continue"):
        return
    t_start = time.time()
    dismissed = 0
    last_dismiss = 0.0
    while time.time() < t_start + timeout_s:
        info = cont.auto("title_wait", state="boot_to_title",
                         note="waiting for title with Continue lit (139_title_after_save_b)")
        if near(info, REF_TITLE_CONTINUE, 0.15):
            record(cont, "seed_title_continue", REF_TITLE_CONTINUE, info, "boot_title",
                   "title_main_menu_continue_lit",
                   "title screen after seeded SystemData.sav: Continue enabled (139_title_after_save_b)",
                   match=True, extras={"health_notice_dismissals": dismissed,
                                       "boot_wait_s": round(time.time() - t_start, 1)})
            return
        now = time.time()
        if (now - t_start > 45.0 and 2.0 <= info["luma"] <= 15.0
                and 1.5 <= info["nonblack_pct"] <= 15.0
                and (dismissed == 0 or now - last_dismiss > 20.0) and dismissed < 4):
            drv.ev("boot_health_notice", attempt=info["tag"], luma=info["luma"],
                   nonblack_pct=info["nonblack_pct"], file=info["file"])
            drv.key("ENTER", 100, 3000)
            dismissed += 1
            last_dismiss = time.time()
            continue
        drv.sleep(2000)
    diag = cont.probe("seed_title_FAILED", state="seed_title_FAILED")
    drv.ev("stage_failed", stage="seed_title_continue", expected=REF_TITLE_CONTINUE,
           actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
    drv.save_state()
    raise rep.CtlError("title with Continue lit not reached within timeout")


def stage_continue_and_pause_settings(cont: Cont) -> None:
    drv = cont.drv
    if not drv.done("continue_bar_round1"):
        drv.marker("continue_load", "clicking Continue (title 479,356) -> bar Level 1 Round 1 Turn 1")
        drv.click(479, 356, 1200)
        info = cont.wait("continue_bar", lambda i: near_any(i, [(REF_BAR_IDLE, 0.22), (REF_BAR_VIEWHAND, 0.22)]),
                         timeout_s=120.0, interval_s=2.0, state="bar_round1_turn1",
                         note="Continue -> load -> bar Level 1 Round 1 Turn 1")
        if info is None:
            drv.click(480, 356, 1500)
            info = cont.wait("continue_bar2", lambda i: near_any(i, [(REF_BAR_IDLE, 0.22), (REF_BAR_VIEWHAND, 0.22)]),
                             timeout_s=60.0, interval_s=2.0, state="bar_round1_turn1")
        if info is None:
            diag = cont.probe("continue_bar_FAILED", state="continue_bar_FAILED")
            drv.ev("stage_failed", stage="continue_bar_round1", expected=REF_BAR_IDLE,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("Continue did not reach bar Round 1 Turn 1 board")
        record(cont, "continue_bar_round1", info["nearest"], info, "bar_round", "bar_round1_turn1",
               "Continue from seeded autosave -> bar Level 1 Round 1 Turn 1 board", match=True,
               extras={"save_state_at_load": save_state()})
        drv.sleep(1500)
        info_b = cont.probe("continue_bar_round1_b")
        record_opt(cont, "continue_bar_round1_b", info_b["nearest"], 0.22, info_b, "bar_round",
                   "bar_round1_turn1", "bar Round 1 Turn 1 board, 1.5 s later") if info_b["nearest"] in (
            REF_BAR_IDLE, REF_BAR_VIEWHAND) else None

    if not drv.done("ingame_pause_menu"):
        # Resume-safe: a previous driver invocation may have stopped after the
        # pause overlay already opened on WARP; never toggle ESC blindly.
        pre = cont.probe("pause_pre")
        info = pre if near(pre, REF_PAUSE, 0.12) else None
        if info is None:
            drv.key("ESC", 90, 1800)
            info = cont.wait("pause", lambda i: near(i, REF_PAUSE, 0.12), timeout_s=45.0, interval_s=1.5,
                             state="pause_menu", note="ESC in-round -> pause menu")
        if info is None:
            diag = cont.probe("pause_FAILED", state="pause_FAILED")
            drv.ev("stage_failed", stage="ingame_pause_menu", expected=REF_PAUSE,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("in-round pause menu (127_ingame_pause4) not reached after ESC")
        record(cont, "ingame_pause_menu", REF_PAUSE, info, "pause_settings", "ingame_pause_menu",
               "ESC in-round -> pause menu overlay on the bar screen", match=True)

    if not drv.done("ingame_settings_general"):
        drv.click(640, 263, 2200)
        info = cont.wait("settings_gen", lambda i: near(i, REF_SETTINGS_GENERAL, 0.12), timeout_s=45.0,
                         interval_s=1.5, state="ingame_settings_general",
                         note="pause -> Settings -> General tab")
        if info is None:
            diag = cont.probe("settings_gen_FAILED", state="ingame_settings_general_FAILED")
            drv.ev("stage_failed", stage="ingame_settings_general", expected=REF_SETTINGS_GENERAL,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("in-game settings General tab (129_ingame_settings2) not reached")
        record(cont, "ingame_settings_general", REF_SETTINGS_GENERAL, info, "pause_settings",
               "ingame_settings_general", "in-game Settings General tab (opened from pause menu)",
               match=True)

    if not drv.done("ingame_settings_sound"):
        drv.click(482, 156, 1800)
        info = cont.probe("settings_sound")
        record(cont, "ingame_settings_sound", None, info, "pause_settings", "ingame_settings_sound",
               "in-game Settings Sound tab (click 482,156)", match=None)

    if not drv.done("ingame_settings_language"):
        drv.click(749, 156, 1800)
        info = cont.wait("settings_lang", lambda i: near(i, REF_SETTINGS_LANGUAGE, 0.12), timeout_s=45.0,
                         interval_s=1.5, state="ingame_settings_language",
                         note="in-game Settings Language tab")
        if info is None:
            diag = cont.probe("settings_lang_FAILED", state="ingame_settings_language_FAILED")
            drv.ev("stage_failed", stage="ingame_settings_language", expected=REF_SETTINGS_LANGUAGE,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("in-game settings Language tab (012_settings_language) not reached")
        record(cont, "ingame_settings_language", REF_SETTINGS_LANGUAGE, info, "pause_settings",
               "ingame_settings_language", "in-game Settings Language tab", match=True)

    if not drv.done("pause_closed"):
        drv.click(810, 450, 1600)
        info = cont.probe("back_to_pause")
        record(cont, "back_to_pause", None, info, "pause_settings", "back_to_pause",
               "Back from Settings Language tab -> pause menu again", match=None)
        drv.click(810, 450, 2500)
        info = cont.probe("pause_closed")
        record(cont, "pause_closed", None, info, "pause_settings", "pause_closed",
               "pause closed (resume button) -> back to bar screen", match=None)
        drv.sleep(1500)
        info = cont.wait("bar_resumed", lambda i: near_any(i, [(REF_BAR_IDLE, 0.22), (REF_BAR_VIEWHAND, 0.22)]),
                         timeout_s=30.0, interval_s=1.5, state="bar_resumed")
        if info is not None:
            record(cont, "bar_resumed", info["nearest"], info, "bar_round", "bar_resumed",
                   "bar Round 1 Turn 1 resumed after closing pause/settings", match=True)


def stage_round_to_result(cont: Cont) -> None:
    drv = cont.drv
    if not drv.done("drink_select"):
        drv.marker("bar_round_play", "view hand -> deck -> Change -> Lock In -> drink selection")
        drv.click(855, 265, 1500)
        cont.probe("bar_view_hand")
        drv.click(680, 323, 1800)
        cont.probe("bar_deck_click")
        drv.click(110, 432, 1800)
        cont.probe("bar_change_click")
        drv.key("ENTER", 100, 1800)
        cont.probe("bar_enter1")
        drv.click(480, 430, 1800)
        cont.probe("bar_click_panel")
        drv.key("ENTER", 90, 1200)
        cont.probe("tut_e1")
        drv.click(870, 441, 2500)
        cont.probe("after_lockin1")
        drv.sleep(2000)
        cont.probe("after_lockin1_b")
        drv.click(860, 430, 2500)
        cont.probe("lockin2")
        drv.sleep(2000)
        info = cont.wait("drink_select", lambda i: near(i, REF_DRINK_CHOOSE, 0.18) or is_level_popup(i),
                         timeout_s=30.0, interval_s=2.0, state="drink_select",
                         note="drink selection: 3 glasses with ? marks")
        if info is None:
            # One extra Lock-in click on slow WARP, then keep waiting.
            drv.click(860, 430, 2500)
            info = cont.wait("drink_select2", lambda i: near(i, REF_DRINK_CHOOSE, 0.18), timeout_s=20.0,
                             interval_s=2.0, state="drink_select")
        if info is None or not near(info, REF_DRINK_CHOOSE, 0.18):
            diag = info or cont.probe("drink_select_FAILED", state="drink_select_FAILED")
            drv.ev("stage_failed", stage="drink_select", expected=REF_DRINK_CHOOSE,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("drink selection (086_drink_choose_mid) not reached")
        record(cont, "drink_select", REF_DRINK_CHOOSE, info, "bar_round", "drink_select",
               "drink selection: 3 glasses with ? marks, Choose, View Status", match=True)

    if not drv.done("turn2_board_ready"):
        info = resolve_choose_glass(cont, "drink")
        cont.probe("first_drink_a")
        drv.sleep(2000)
        cont.probe("first_drink_b")
        drv.sleep(2000)
        cont.probe("first_drink_c")
        info, k = advance_until_kind(cont, ("turn2_board", "pick_shot"), max_clicks=16,
                                     click_xy=(480, 430), prefix="after_drink")
        if k not in ("turn2_board", "pick_shot"):
            diag = info
            drv.ev("stage_failed", stage="turn2_board_ready", expected="turn2 board or pick_shot",
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"],
                   detected_kind=k)
            drv.save_state()
            raise rep.CtlError(f"after first drink: Turn 2 board/pick_shot not reached (kind={k})")
        record(cont, "turn2_board_ready", None, info, "bar_round", f"turn2_{k}",
               f"after first-drink cutscene advance: Turn 2 screen classified as '{k}'", match=None)
        drv.ev("turn2_kind", detected_kind=k, nearest=info["nearest"], score=info["score"])

    if not drv.done("search_talk"):
        if not drv.done("turn2_viewhand"):
            drv.click(860, 265, 2000)
            info = cont.probe("turn2_viewhand_probe")
            record_opt(cont, "turn2_viewhand", REF_TURN2_VIEWHAND, 0.25, info, "bar_round",
                       "turn2_view_hand", "Turn 2 View Hand overlay (skill card inspect)", extras=None)
            drv.sleep(1000)
            cont.probe("turn2_viewhand_b")
            drv.click(812, 449, 2000)
            info = cont.probe("after_viewhand_back")
            record(cont, "turn2_after_viewhand_back", None, info, "bar_round", "turn2_bar",
                   "Back from Turn 2 View Hand overlay", match=None)
            drv.sleep(2000)
            cont.probe("turn2_ready")
            drv.click(860, 430, 2500)
            cont.probe("turn2_after_lockin")
            drv.sleep(2000)
            cont.probe("turn2_lockin_wait")
            drv.click(860, 430, 2500)
            cont.probe("turn2_lockin_click2")
        else:
            drv.click(860, 430, 2500)
            cont.probe("turn2_lockin_click2")

        second_ui = resolve_glass_selection(cont, "turn2", timeout_s=60.0)
        drv.ev("turn2_glass_selection", result=second_ui)
        drv.sleep(2000)
        cont.probe("turn2_cutscene_a")
        drv.sleep(2000)
        cont.probe("turn2_cutscene_b")
        drv.sleep(2000)
        cont.probe("turn2_cutscene_c")

        info = advance_to_level_popup(cont, max_turns=4, max_clicks=30, prefix="finish")
        record(cont, "level_popup", REF_LEVEL_POPUP, info, "result", "level_popup",
               "LEVEL tutorial popup with 'Autosave Complete' after round end (118_after_fade)", match=True)
        drv.sleep(1500)
        cont.probe("level_popup_b")

        drv.click(479, 361, 2000)
        info = cont.wait("level_stats", lambda i: near(i, REF_LEVEL_STATS, 0.06), timeout_s=45.0,
                         interval_s=1.5, state="level_stats_screen", note="LEVEL stats result screen")
        if info is None:
            diag = cont.probe("level_stats_FAILED", state="level_stats_FAILED")
            drv.ev("stage_failed", stage="level_stats_screen", expected=REF_LEVEL_STATS,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("LEVEL stats result screen (121_after_level_ok2) not reached")
        record(cont, "level_stats_screen", REF_LEVEL_STATS, info, "result", "level_stats_screen",
               "LEVEL stats result screen (121_after_level_ok2)", match=True)
        drv.sleep(1500)
        cont.probe("level_stats_screen_b")

        drv.click(479, 367, 2500)
        info = cont.wait("post_explore", lambda i: near_any(i, [(REF_CONTINUE_LOAD, 0.12), (REF_EXPLORE_W3, 0.18)]),
                         timeout_s=60.0, interval_s=1.5, state="post_round_explore",
                         note="post-round exploration after LEVEL stats OK")
        if info is None:
            drv.click(479, 367, 1500)
            info = cont.wait("post_explore2", lambda i: near_any(i, [(REF_CONTINUE_LOAD, 0.12), (REF_EXPLORE_W3, 0.18)]),
                             timeout_s=45.0, interval_s=1.5, state="post_round_explore")
        if info is None:
            diag = cont.probe("post_explore_FAILED", state="post_round_explore_FAILED")
            drv.ev("stage_failed", stage="post_round_explore", expected=REF_EXPLORE_W3,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("post-round exploration not reached after LEVEL stats OK")
        record(cont, "post_round_explore", info["nearest"], info, "search", "post_round_explore",
               "post-round exploration (autosave written by the original game)", match=True,
               extras={"save_state_post_round": save_state()})
        drv.ev("save_state", phase="post_round", saves=save_state())


def stage_post_round_to_search(cont: Cont) -> None:
    drv = cont.drv
    if not drv.done("post_round_pause"):
        drv.marker("post_pause", "post-round ESC -> pause -> Drunken Deception -> Title confirm")
        pre = cont.probe("post_pause_pre")
        info = pre if near(pre, REF_PAUSE, 0.12) else None
        if info is None:
            drv.key("ESC", 90, 1800)
            cont.probe("post_pause_open")
            drv.sleep(2000)
            info = cont.wait("post_pause", lambda i: near(i, REF_PAUSE, 0.12), timeout_s=45.0, interval_s=1.5,
                             state="post_round_pause", note="post-round pause menu")
        if info is None:
            diag = cont.probe("post_pause_FAILED", state="post_round_pause_FAILED")
            drv.ev("stage_failed", stage="post_round_pause", expected=REF_PAUSE,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("post-round pause menu (127) not reached")
        record(cont, "post_round_pause", REF_PAUSE, info, "pause_settings", "post_round_pause",
               "post-round pause menu (Level 1 Round 2 state)", match=True)

    if not drv.done("deception_cards"):
        drv.click(640, 205, 2500)
        cont.probe("deception_click")
        info = cont.wait("deception_cards", lambda i: near(i, REF_DECEPTION, 0.06), timeout_s=45.0,
                         interval_s=1.5, state="deception_cards", note="Drunken Deception card grid")
        if info is None:
            diag = cont.probe("deception_cards_FAILED", state="deception_cards_FAILED")
            drv.ev("stage_failed", stage="deception_cards", expected=REF_DECEPTION,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("Drunken Deception card grid (144_deception_click_b) not reached")
        record(cont, "deception_cards", REF_DECEPTION, info, "pause_settings", "deception_cards",
               "Drunken Deception card grid opened from pause menu", match=True)
        drv.click(810, 450, 2500)
        cont.probe("after_deception_back")

    if not drv.done("to_title_confirm"):
        drv.click(640, 322, 3000)
        info = cont.wait("to_title", lambda i: near(i, REF_TO_TITLE, 0.06), timeout_s=45.0, interval_s=1.5,
                         state="to_title_confirm", note="Title Screen confirm dialog")
        if info is None:
            diag = cont.probe("to_title_FAILED", state="to_title_confirm_FAILED")
            drv.ev("stage_failed", stage="to_title_confirm", expected=REF_TO_TITLE,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("Title Screen confirm dialog (137_to_title_dlg_b) not reached")
        record(cont, "to_title_confirm", REF_TO_TITLE, info, "title", "to_title_confirm",
               "Title Screen confirm dialog: 'Return to the title screen?'", match=True)
        drv.sleep(1500)
        cont.probe("to_title_confirm_b")

        drv.click(479, 300, 4000)
        cont.probe("title_after_save_probe")
        drv.sleep(3000)
        info = cont.wait("title_after_autosave", lambda i: near(i, REF_TITLE_CONTINUE, 0.15), timeout_s=60.0,
                         interval_s=1.5, state="title_after_autosave", note="title after return-to-title")
        if info is None:
            diag = cont.probe("title_after_autosave_FAILED", state="title_after_autosave_FAILED")
            drv.ev("stage_failed", stage="title_after_autosave", expected=REF_TITLE_CONTINUE,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("title after return-to-title (139) not reached")
        record(cont, "title_after_autosave", REF_TITLE_CONTINUE, info, "title", "title_after_autosave",
               "title screen after YES on return-to-title confirm (Continue lit, post-round autosave)",
               match=True, extras={"save_state_at_title": save_state()})

    if not drv.done("continue_explore"):
        drv.click(479, 356, 1500)
        info = cont.wait("continue_explore", lambda i: near(i, REF_CONTINUE_LOAD, 0.12), timeout_s=120.0,
                         interval_s=2.0, state="continue_explore",
                         note="Continue from post-round autosave -> exploration")
        if info is None:
            diag = cont.probe("continue_explore_FAILED", state="continue_explore_FAILED")
            drv.ev("stage_failed", stage="continue_explore", expected=REF_CONTINUE_LOAD,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("Continue post-round -> exploration (142_continue_load3) not reached")
        record(cont, "continue_explore", REF_CONTINUE_LOAD, info, "search", "continue_explore",
               "Continue from post-round autosave -> exploration", match=True)
        drv.sleep(2000)
        cont.probe("continue_explore_b")

    if not drv.done("search_talk"):
        drv.marker("explore_search", "exploration pause -> deception -> back -> ESC -> W walk -> E Talk")
        drv.key("ESC", 90, 3200)
        cont.probe("explore_pause")
        drv.click(640, 205, 2500)
        cont.probe("explore_deception_click")
        info = cont.wait("explore_deception", lambda i: near(i, REF_DECEPTION, 0.06), timeout_s=45.0,
                         interval_s=1.5, state="explore_deception_cards", note="exploration pause -> deception")
        if info is None:
            diag = cont.probe("explore_deception_FAILED", state="explore_deception_FAILED")
            drv.ev("stage_failed", stage="explore_deception_cards", expected=REF_DECEPTION,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("exploration deception card grid (144) not reached")
        record(cont, "explore_deception_cards", REF_DECEPTION, info, "search", "explore_deception_cards",
               "Drunken Deception card grid opened from exploration pause menu", match=True)
        drv.click(810, 450, 2500)
        cont.probe("explore_after_deception_back")
        drv.key("ESC", 90, 2500)
        cont.probe("resumed_after_esc")

        drv.hold("W", 1500, 1000)
        cont.probe("explore_w1")
        drv.hold("W", 2200, 1000)
        cont.probe("explore_w2")
        drv.hold("W", 2200, 1000)
        info = cont.probe("explore_w3")
        record_opt(cont, "explore_walk_w3", REF_EXPLORE_W3, 0.15, info, "search", "explore_walk",
                   "exploration walk (W holds) at search spot", extras=None)
        drv.key("E", 90, 2000)
        cont.probe("search_talk_fade")
        drv.sleep(1000)
        cont.probe("search_talk_fade_b")
        drv.sleep(3000)
        cont.probe("search_talk_fade_c")
        info = cont.wait("search_talk", lambda i: near(i, REF_SEARCH_TALK, 0.15), timeout_s=300.0,
                         interval_s=2.0, state="search_talk", note="search (E -> Talk) dialogue")
        if info is None:
            diag = cont.probe("search_talk_FAILED", state="search_talk_FAILED")
            drv.ev("stage_failed", stage="search_talk", expected=REF_SEARCH_TALK,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"],
                   top5=diag.get("top5"))
            drv.save_state()
            raise rep.CtlError("search talk (152_search_talk_d1) not reached after E")
        record(cont, "search_talk", REF_SEARCH_TALK, info, "search", "search_talk",
               "search branch: E at exploration spot -> black fade -> talk dialogue (152_search_talk_d1)",
               match=True)

    if not drv.done("final_explore"):
        drv.click(480, 300, 1600)
        cont.probe("search_talk_c1")
        drv.click(480, 300, 1600)
        cont.probe("search_talk_c2")
        drv.click(480, 300, 1600)
        cont.probe("search_talk_c3")
        drv.click(480, 300, 1600)
        info = cont.probe("search_talk_c4")
        if not near(info, REF_SEARCH_TALK_C4, 0.10):
            for i in range(4):
                drv.click(480, 300, 1600)
                info = cont.probe(f"search_talk_c4_retry{i + 1}")
                if near(info, REF_SEARCH_TALK_C4, 0.10):
                    break
        if not near(info, REF_SEARCH_TALK_C4, 0.10):
            diag = cont.probe("search_talk_c4_FAILED", state="search_talk_c4_FAILED")
            drv.ev("stage_failed", stage="search_talk_c4", expected=REF_SEARCH_TALK_C4,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("search talk advance did not reach 157_search_talk_c4")
        record(cont, "search_talk_c4", REF_SEARCH_TALK_C4, info, "search", "search_talk_c4",
               "search talk dialogue advance (157_search_talk_c4)", match=True)

        drv.click(479, 476, 2200)
        cont.probe("search_bar_choose1")
        drv.click(479, 380, 2000)
        cont.probe("search_bar_choose2")
        drv.click(479, 476, 2500)
        cont.probe("search_bar_choose3")
        drv.click(479, 476, 2500)
        cont.probe("search_bar_choose4")
        drv.click(479, 476, 2500)
        info = cont.probe("search_bar_choose5")
        record_opt(cont, "search_bar_choose5", REF_SEARCH_BAR_CHOOSE5, 0.15, info, "search",
                   "search_bar_choose", "search branch bar choose sequence final screen",
                   extras=None)
        drv.sleep(2000)
        info = cont.wait("final_explore", lambda i: near_any(i, [(REF_CONTINUE_LOAD, 0.18), (REF_EXPLORE_W3, 0.18)]),
                         timeout_s=60.0, interval_s=1.5, state="final_explore",
                         note="back to exploration after search bar sequence")
        if info is None:
            diag = cont.probe("final_explore_FAILED", state="final_explore_FAILED")
            drv.ev("stage_failed", stage="final_explore", expected=REF_EXPLORE_W3,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("final exploration (142/149) not reached after search bar sequence")
        record(cont, "final_explore", info["nearest"], info, "search", "final_explore",
               "exploration resumed after search bar choose sequence", match=True,
               extras={"save_state_end": save_state()})
        drv.ev("save_state", phase="end", saves=save_state())


# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent-51 p49 seeded-save Continue late-flow driver")
    ap.add_argument("--out", required=True, help="raw capture output directory of the interactive agent")
    ap.add_argument("--ctl", required=True, help="control directory of the interactive agent")
    ap.add_argument("--golden", default=str(rep.DEFAULT_GOLDEN))
    ap.add_argument("--refs", default=str(rep.DEFAULT_REFS_DIR))
    ap.add_argument("--run-in-session", default=str(rep.RUN_IN_SESSION))
    ap.add_argument("--launch", action="store_true", help="launch the interactive agent first")
    ap.add_argument("--task-name", default="DG_A51_P49_CONT")
    ap.add_argument("--seed-game", default="", help="GameData.sav to install as the Continue seed")
    ap.add_argument("--seed-system", default="", help="SystemData.sav (language/legal state)")
    ap.add_argument("--stage", default="", help="run only one stage group: boot|pause|round|search")
    a = ap.parse_args(argv)

    out_dir = Path(a.out).resolve()
    ctl_dir = Path(a.ctl).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ctl_dir.mkdir(parents=True, exist_ok=True)
    drv = rep.Driver(out_dir, ctl_dir, Path(a.refs), Path(a.golden))
    seeds = prepare_seeds(drv, a)

    ready = rep.ensure_launched(drv, a, out_dir, ctl_dir) if a.launch else rep.load_ready(ctl_dir)
    if ready is None:
        ready = {"status": "unknown", "t0": time.time()}
    drv.ev("driver_start", driver="p49_agent51_continue", out=str(out_dir), ctl=str(ctl_dir),
           golden=str(a.golden), golden_sha256=drv.golden_sha, ready=ready, launch=a.launch,
           task_name=a.task_name, seeds=seeds, stage=a.stage)

    groups = [s.strip() for s in a.stage.split(",") if s.strip()] or ["boot", "pause", "round", "search"]

    def want(g: str) -> bool:
        return g in groups

    try:
        cont = Cont(drv)
        if want("boot"):
            stage_boot_title(cont)
        if want("pause"):
            stage_continue_and_pause_settings(cont)
        if want("round"):
            stage_round_to_result(cont)
        if want("search"):
            stage_post_round_to_search(cont)
        drv.ev("driver_done", status="ok", curated=len(drv.state["curated"]),
               stages=len(drv.state["stages"]))
        return 0
    except rep.CtlError as e:
        drv.ev("driver_done", status="error", error=str(e), curated=len(drv.state["curated"]),
               stages=len(drv.state["stages"]))
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
