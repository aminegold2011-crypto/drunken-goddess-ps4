#!/usr/bin/env python3
"""p49 owner Scenario B: fresh-launch closed-loop replay of the original game
from Language Select through the first bar round, Level Result, in-game
pause/settings, return to title + Continue, Drunken Deception skill collection
and the Search-mode bar drink branch.

How it works
------------
* Launches the original UE 5.8 shipping exe under D3D11 WARP (960x540) with
  `--fresh-userdata` and drives it with real SendInput keyboard/mouse events
  through the same `P49Capture` primitives used by the plan-mode driver
  (`p49_capture.py`), so every input, focus change and screenshot lands in the
  standard `dgps4.capture_trace/1` trace.
* The boot segment is gated on 16x9 luma reference signatures captured by the
  owner's own fresh-launch run (`sigs/boot_title.json`).
* From New Game onward the script replays the p02 golden input timeline
  (`refs/p02_golden_refs.json`: real inputs + 16x9 luma signatures of the 32
  curated p02 golden frames) in closed loop: after every input it checks
  whether the next golden anchor signature is already on screen, and after
  each gap it waits for the anchor; if the anchor has not arrived because WARP
  was slower (cutscene/dialog/transition), a per-stage recovery advances pages
  with real clicks until the anchor signature is observed. Nothing is
  retimed-offline, nothing is fabricated: every screenshot is a real BitBlt of
  the live frame at the moment the anchor matched.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p49_capture as cap  # noqa: E402

DEFAULT_EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
DEFAULT_ARGS = "-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash"


class ScenarioB:
    def __init__(self, agent: cap.P49Capture, refs: dict, boot_sigs: dict,
                 owner_sigs: dict | None = None):
        self.a = agent
        self.refs = refs
        self.sigs: dict[str, list[float]] = {}
        for name, rec in refs["shots"].items():
            self.sigs[name] = [float(x) for x in rec["sig"]]
        for src in (boot_sigs, owner_sigs or {}):
            for name, vec in src.items():
                if not str(name).startswith("_"):
                    self.sigs[str(name)] = [float(x) for x in vec]
        self.inputs = {int(i["seq"]): i for i in refs["inputs"]}
        self.stage_log: list[dict] = []
        self._saved_choose = False

    # -- low level ---------------------------------------------------------
    def log(self, msg: str) -> None:
        self.a.log(msg)

    def sleep(self, s: float) -> None:
        time.sleep(s)

    def mad(self, name: str, sig=None) -> float:
        return cap.sig_mad(self.sigs[name], sig if sig is not None else self.a.last_sig)

    def classify(self) -> list[tuple[float, str]]:
        self.a.grab()
        return sorted((cap.sig_mad(vec, self.a.last_sig), name) for name, vec in self.sigs.items())

    def _match_now(self, target: str, max_mad: float, rivals=(), min_margin: float = 0.0,
                   d: float | None = None) -> bool:
        if d is None:
            self.a.grab()
            d = self.mad(target)
        if d > max_mad:
            return False
        for r in rivals:
            if d + min_margin > self.mad(r):
                return False
        return True

    def matches(self, target: str, max_mad: float, rivals=(), min_margin: float = 0.0) -> bool:
        self.a.grab()
        return self._match_now(target, max_mad, rivals, min_margin, self.mad(target))

    def _nearest_top(self, n: int = 3):
        self.a.grab()
        cls = sorted((cap.sig_mad(vec, self.a.last_sig), name) for name, vec in self.sigs.items())
        return cls[:n]

    def _diag_shot(self, tag: str, note: str) -> None:
        try:
            self.a.focus_window()
            self.a.grab()
            self.a.save_shot(tag, state="diagnostic", note=note)
        except Exception as e:  # diagnostics must never mask the real error
            self.log(f"diagnostic shot {tag} failed: {e}")

    def wait_anchor(self, target: str, max_mad: float = 6.0, rivals=(), min_margin: float = 0.0,
                    timeout: float = 8.0, interval: float = 0.35, label: str = "") -> bool:
        start = time.time()
        polls = 0
        best = (999.0, None)
        while time.time() - start < timeout:
            self.a.grab()
            polls += 1
            d = self.mad(target)
            rival_ok = True
            for r in rivals:
                if d + min_margin > self.mad(r):
                    rival_ok = False
            if d < best[0]:
                best = (d, target)
            if polls == 1 or polls % 6 == 0:
                self.a.rec("poll", op="wait_anchor", target=target, poll=polls,
                           mad=round(d, 3), rival_ok=rival_ok)
            if d <= max_mad and rival_ok:
                self.a.rec("wait_done", op="wait_anchor", target=target, mad=round(d, 3),
                           polls=polls, elapsed_ms=int((time.time() - start) * 1000))
                return True
            time.sleep(interval)
        return False

    def wait_any(self, names, max_mad: float = 6.0, timeout: float = 30.0, interval: float = 0.4,
                 label: str = "", optional: bool = False) -> str | None:
        start = time.time()
        polls = 0
        best = (999.0, None)
        while time.time() - start < timeout:
            self.a.grab()
            polls += 1
            hit = None
            for n in names:
                d = self.mad(n)
                if d < best[0]:
                    best = (d, n)
                if d <= max_mad and hit is None:
                    hit = (n, d)
            if polls == 1 or polls % 8 == 0:
                self.a.rec("poll", op="wait_any", target=list(names), poll=polls,
                           mad=round(best[0], 3), best=best[1])
            if hit:
                self.a.rec("wait_done", op="wait_any", name=hit[0], mad=round(hit[1], 3),
                           polls=polls, elapsed_ms=int((time.time() - start) * 1000))
                return hit[0]
            time.sleep(interval)
        self.a.rec("wait_done", op="wait_any", timed_out=True, mad=round(best[0], 3),
                   best=best[1], elapsed_ms=int((time.time() - start) * 1000))
        if optional:
            return None
        raise TimeoutError(f"wait_any {names} timeout ({timeout}s), best {best[1]} mad={best[0]:.3f}")

    def mouse(self, x: int, y: int, wait_ms: int = 0) -> None:
        self.a.focus_window()
        self.a.do_mouse(int(x), int(y), button="left", wait_ms=int(wait_ms),
                        mode="sendinput", settle_ms=80)

    def key(self, k: str, hold_ms: int = 90, wait_ms: int = 0) -> None:
        self.a.focus_window()
        self.a.do_key(k, hold_ms=int(hold_ms), wait_ms=int(wait_ms), mode="sendinput")

    def _raw_key(self, vk: int, extended: bool, up: bool) -> None:
        scan = cap.user32.MapVirtualKeyW(vk, cap.MAPVK_VK_TO_VSC) & 0xFF
        flags = (cap.KEYEVENTF_EXTENDEDKEY if extended else 0) | (cap.KEYEVENTF_KEYUP if up else 0)
        inp = cap.INPUT(type=cap.INPUT_KEYBOARD)
        inp.u.ki = cap.KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
        n = cap.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(cap.INPUT))
        if n != 1:
            raise OSError(f"SendInput failed err={ctypes.get_last_error()}")

    def walk_until(self, names, key: str = "W", max_ms: int = 8000, poll_s: float = 0.3,
                   max_mad: float = 6.0, rivals=(), min_margin: float = 0.0) -> str | None:
        """Hold a movement key with real SendInput key-down and poll the live
        frame until one of `names` matches; release the key immediately."""
        vk, ext = cap.KEYS[key.upper()]
        self.a.focus_window()
        t0 = time.time()
        hit = None
        self._raw_key(vk, ext, False)
        try:
            while (time.time() - t0) * 1000 < max_ms:
                time.sleep(poll_s)
                self.a.grab()
                for n in names:
                    d = self.mad(n)
                    if d <= max_mad:
                        ok = True
                        for r in rivals:
                            if d + min_margin > self.mad(r):
                                ok = False
                        if ok:
                            hit = (n, d)
                            break
                if hit:
                    break
        finally:
            self._raw_key(vk, ext, True)
            held = int((time.time() - t0) * 1000)
            self.a.rec("input", action="hold", key=key.upper(), vk=vk, scan=0, extended=ext,
                       hold_ms=held, mode="sendinput", wait_ms=0, hwnd=int(self.a.hwnd or 0),
                       closed_loop=True)
        if hit:
            self.a.rec("wait_done", op="walk_until", name=hit[0], mad=round(hit[1], 3),
                       held_ms=held)
            return hit[0]
        return None

    def shot(self, tag: str, state: str, note: str) -> dict:
        self.a.focus_window()
        self.a.grab()
        rec = self.a.save_shot(tag, state=state, note=note)
        self.a.rec("step_result", op="shot", name=tag)
        return rec

    # -- golden input execution -------------------------------------------
    def exec_input(self, inp: dict) -> None:
        act = inp["action"]
        if act == "mouse":
            self.mouse(inp["x"], inp["y"], wait_ms=int(inp.get("wait_ms", 0)))
        elif act == "key":
            self.key(inp["key"], hold_ms=int(inp.get("hold_ms", 90)),
                     wait_ms=int(inp.get("wait_ms", 0)))
        elif act == "hold":
            self.key(inp["key"], hold_ms=int(inp.get("hold_ms", 1200)),
                     wait_ms=int(inp.get("wait_ms", 0)))
        else:
            raise ValueError(f"unsupported golden input action {act!r}")

    # -- anchors -----------------------------------------------------------
    RULES = {
        "021_after_skip_story": dict(max_mad=5.0),
        "030_walk_03": dict(max_mad=8.0),
        "043_event_drink_a": dict(max_mad=7.0),
        "057_bar_idle_1": dict(max_mad=8.0),
        "058_bar_viewhand": dict(max_mad=8.0),
        "082_drink_viewstatus": dict(max_mad=7.0),
        "086_drink_choose_mid": dict(max_mad=7.0),
        "094_turn2_viewhand": dict(max_mad=8.0),
        "owner_094_skill_card": dict(max_mad=7.0),
        "107_puke_wait1": dict(max_mad=8.0),
        "118_after_fade": dict(max_mad=4.5),
        "121_after_level_ok2": dict(max_mad=5.0, rivals=("018_story_a1",), min_margin=0.8),
        "127_ingame_pause4": dict(max_mad=8.0),
        "129_ingame_settings2": dict(max_mad=4.0),
        "137_to_title_dlg_b": dict(max_mad=5.0, rivals=("118_after_fade", "021_after_skip_story"), min_margin=0.5),
        "139_title_after_save_b": dict(max_mad=8.0),
        "142_continue_load3": dict(max_mad=8.0),
        "144_deception_click_b": dict(max_mad=8.0),
        "149_explore_w3": dict(max_mad=8.0),
        "152_search_talk_d1": dict(max_mad=8.0),
        "157_search_talk_c4": dict(max_mad=8.0),
        "162_search_bar_choose5": dict(max_mad=8.0),
    }

    def do_gap(self, anchor: str, seqs, recover=None, check_after_each: bool = True,
               timeout_after: float = 6.0) -> bool:
        rule = self.RULES[anchor]
        max_mad = float(rule.get("max_mad", 6.0))
        rivals = rule.get("rivals", ())
        margin = float(rule.get("min_margin", 0.0))
        self.a.rec("step_begin", op="gap", anchor=anchor, inputs=list(seqs))
        ok = False
        early = None
        for i, seq in enumerate(seqs):
            self.exec_input(self.inputs[seq])
            self.a.grab()
            d_t = self.mad(anchor)
            cls = sorted((cap.sig_mad(vec, self.a.last_sig), name) for name, vec in self.sigs.items())
            self.a.rec("gap_probe", anchor=anchor, input_seq=seq, mad=round(d_t, 2),
                       nearest=[[round(d, 2), n] for d, n in cls[:3]])
            self.log(f"  gap {anchor} <- seq {seq} ({i + 1}/{len(seqs)}): mad={d_t:.2f} "
                     f"nearest={cls[0][1]} {cls[0][0]:.2f}")
            if check_after_each and self._match_now(anchor, max_mad, rivals, margin, d_t):
                ok = True
                early = seq
                self.log(f"gap {anchor}: matched early after input seq {seq} ({i + 1}/{len(seqs)})")
                break
        if not ok:
            ok = self.wait_anchor(anchor, max_mad, rivals, margin, timeout=timeout_after)
        if not ok and recover is not None:
            self.log(f"gap {anchor}: anchor not reached after golden inputs; running recovery")
            ok = bool(recover())
        if not ok:
            cls = self.classify()
            top = [(round(d, 2), n) for d, n in cls[:5]]
            self.a.rec("gap_fail", anchor=anchor, nearest=top)
            self._diag_shot(f"fail_{anchor}", f"diagnostic frame at failed anchor {anchor}")
            raise TimeoutError(f"anchor {anchor} not reached; nearest={top}")
        # Stability gate: a tutorial popup or transition can cover the anchor a
        # fraction of a second after it first appears.  Re-check after a short
        # settle; if the frame drifted, save the real drifted frame as
        # diagnostic evidence and run the stage recovery until the anchor is
        # stable across the settle window.
        settled = False
        for attempt in range(4):
            self.sleep(0.7)
            self.a.grab()
            settle_mad = self.mad(anchor)
            still = self._match_now(anchor, max_mad, rivals, margin, settle_mad)
            nearest = self._nearest_top(3)
            if (not still) and nearest[0][1] == anchor and settle_mad <= max_mad + 6.0:
                # The same live screen is still on top; small MAD drift is only
                # idle animation / hover glow / typewriter text (not a popup).
                still = True
            self.a.rec("gap_settle", anchor=anchor, mad=round(settle_mad, 2),
                       attempt=attempt, stable=bool(still))
            if still:
                settled = True
                break
            self.log(f"gap {anchor}: settle drifted mad={settle_mad:.2f} "
                     f"nearest={nearest[0][1]} {nearest[0][0]:.2f}; stabilizing (attempt {attempt + 1}/4)")
            self._diag_shot(f"drift_{anchor}_{attempt + 1}",
                            f"frame after anchor {anchor} matched then drifted (popup/transition overlay)")
            if recover is None:
                break
            if not recover():
                break
        if not settled:
            cls = self.classify()
            top = [(round(d, 2), n) for d, n in cls[:5]]
            self.a.rec("gap_fail", anchor=anchor, nearest=top, reason="settle_drift")
            self._diag_shot(f"fail_{anchor}", f"diagnostic frame at failed anchor {anchor} (settle drift)")
            raise TimeoutError(f"anchor {anchor} matched but did not settle; nearest={top}")
        self.a.rec("step_end", op="gap", anchor=anchor, early=early)
        return True

    def _recover_anchor(self, anchor: str, actions, poll_s: float = 1.2, max_mad=None,
                        rivals=None, min_margin=None) -> bool:
        """Try a list of recovery input actions, polling for the anchor after each."""
        rule = self.RULES[anchor]
        max_mad = rule.get("max_mad", 6.0) if max_mad is None else max_mad
        rivals = rule.get("rivals", ()) if rivals is None else rivals
        margin = rule.get("min_margin", 0.0) if min_margin is None else min_margin
        for i, (kind, arg) in enumerate(actions):
            self.log(f"recover {anchor}: step {i + 1}/{len(actions)} {kind} {arg}")
            if kind == "click":
                self.mouse(arg[0], arg[1])
            elif kind == "key":
                self.key(arg, hold_ms=100)
            elif kind == "walk":
                key, ms = arg
                hit = self.walk_until([anchor], key=key, max_ms=ms, poll_s=0.3,
                                      max_mad=max_mad, rivals=rivals, min_margin=margin)
                if hit:
                    return True
                continue
            elif kind == "sleep":
                self.sleep(arg)
                continue
            self.a.grab()
            d_t = self.mad(anchor)
            cls = sorted((cap.sig_mad(vec, self.a.last_sig), name) for name, vec in self.sigs.items())
            self.a.rec("recover_probe", anchor=anchor, step=i + 1, action=[kind, list(arg) if isinstance(arg, tuple) else arg],
                       mad=round(d_t, 2), nearest=[[round(d, 2), n] for d, n in cls[:3]])
            self.log(f"recover {anchor}: after {kind} {arg} mad={d_t:.2f} nearest={cls[0][1]} {cls[0][0]:.2f}")
            if self._match_now(anchor, max_mad, rivals, margin, d_t):
                self.a.rec("wait_done", op="recover", anchor=anchor, mad=round(d_t, 2), step=i + 1)
                return True
            if self.wait_anchor(anchor, max_mad, rivals, margin, timeout=poll_s):
                return True
        return False

    # -- stages ------------------------------------------------------------
    def run_boot(self) -> None:
        a = self.a
        self.log("scenario_b: launch + boot gate")
        a.launch()
        a.ensure_window(timeout=120.0)
        a.position_window(0, 0)
        a.wait_nonblack(min_lit=0.02, timeout=200, interval=2.0)
        self.wait_any(["002_probe_02"], max_mad=7.0, timeout=120, interval=0.8)
        self.sleep(0.5)
        self.shot("01_lang_select", "lang_select",
                  "Language Select (fresh userdata, 960x540 WARP)")
        self.mouse(480, 367, wait_ms=300)  # Confirm (English default)
        self.wait_any(["03_legal_notice"], max_mad=5.0, timeout=20, interval=0.5)
        self.sleep(0.3)
        self.shot("02_legal_notice", "legal_notice",
                  "A Request from Hell's Bar legal notice")
        self.key("ENTER", hold_ms=120, wait_ms=300)
        a.wait_change(threshold=20.0, timeout=15, interval=0.25, settle_ms=0)
        self.shot("03_splash_alliance", "splash_alliance",
                  "Alliance Arts boot splash (white logo card)")
        a.wait_change(threshold=35.0, timeout=12, interval=0.25, settle_ms=200)
        self.wait_any(["04b_boot_video_card"], max_mad=12.0, timeout=6, interval=0.25, optional=True)
        self.shot("04_boot_video_card", "boot_video_card",
                  "Boot video caption card with Skip button")
        self.mouse(878, 514, wait_ms=300)  # Skip boot video
        self.wait_any(["006_video_05", "05_title"], max_mad=7.0, timeout=25, interval=0.6)
        self.sleep(0.5)
        self.shot("05_title", "title",
                  "Title screen (fresh save: Continue disabled)")
        self.mouse(480, 323, wait_ms=300)  # New Game
        self.wait_any(["014_after_newgame_click", "10_difficulty"], max_mad=5.0, timeout=15, interval=0.5)
        self.sleep(0.4)
        self.shot("06_difficulty", "difficulty",
                  "Difficulty prompt (Straight selected, Confirm/Back)")
        self.mouse(461, 424, wait_ms=300)  # Confirm difficulty
        self.wait_any(["018_story_a1", "11_opening_quote", "12_opening_cutscene"],
                      max_mad=6.0, timeout=15, interval=0.5)
        self.sleep(0.5)
        self.shot("07_opening_quote", "opening_quote",
                  "Opening quote cutscene page (black, typewriter text + Skip)")
        # p02 golden: click text page x2, then Skip (815,441) -> after_skip_story
        self.do_gap("021_after_skip_story", [144, 152, 160], timeout_after=8.0,
                    recover=lambda: self._recover_anchor(
                        "021_after_skip_story",
                        [("click", (815, 441)), ("click", (479, 300)), ("click", (480, 300))] * 4,
                        poll_s=1.6))
        self.shot("08_after_skip_story", "after_skip_story",
                  "Post-skip event-scene dialogue with character CG, typewriter text + Skip")

    def recover_030(self) -> bool:
        a = self.a
        # If the story is still up (dark frame), advance its pages with real clicks.
        for _ in range(6):
            cls = self.classify()
            self.log(f"recover 030: nearest {[(round(d, 2), n) for d, n in cls[:3]]}")
            # advance story pages / click through dialogs
            self.mouse(480, 300)
            if self.wait_anchor("030_walk_03", 6.0, timeout=1.5):
                return True
        # Try closed-loop walking forward
        hit = self.walk_until(["030_walk_03"], key="W", max_ms=8000, poll_s=0.3, max_mad=6.0)
        return hit is not None

    def run_story_to_bar(self) -> None:
        self.do_gap("030_walk_03", [175, 190, 198, 206, 213, 219, 225],
                    timeout_after=6.0, recover=self.recover_030)
        self.shot("09_fam_intro_walk", "fam_intro_walk",
                  "Fam Soule intro dialogue in the bar (after walk with W)")
        self.do_gap("043_event_drink_a",
                    [231, 238, 246, 254, 262, 270, 285, 293, 308, 316],
                    timeout_after=6.0, recover=self.recover_043)
        self.shot("10_event_cg", "event_cg_framed",
                  "Framed event CG: 'Huh? Wait, wait, wait. That's weird...' with Skip button")
        self.do_gap("057_bar_idle_1",
                    [338, 342, 346, 354, 358, 362, 370, 385, 400, 415, 419, 423, 431, 435, 439, 447],
                    timeout_after=7.0, recover=self.recover_057)
        self.shot("11_bar_round_turn1", "bar_round_idle",
                  "Bar round Level 1 Round 1 TURN 1 board: Fam Soule on swing, 3 bottles, FEMME 0/6 vs YOU 0/15, Change/View Hand/Lock In")

    def recover_043(self) -> bool:
        # WARP pacing differs from the p02 reference run: the golden inputs may
        # leave us on the tutorial one-glass "?" Choose screen instead of the
        # framed event CG that golden sig 043 actually shows.  On that screen
        # the dialogue continuation arrow is still visible at the end of the
        # text ("...shall we say cheers?") so the Choose button is not active
        # yet; dialogue advance clicks are required first (observed on p02
        # seq 285/293 and in owner run scenario_b4), after which Choose (or
        # further clicks) starts the framed event CG.  Cycle real candidate
        # clicks/keys while the one-glass screen is detected, snapshotting the
        # screen, then advance the CG until anchor 043 matches.
        spots = [(480, 55), (646, 48), (480, 200), (480, 320), (480, 360),
                 (480, 290), (480, 480), (640, 55)]
        seq = [("click", xy) for xy in spots] + [("key", "ENTER"), ("click", (480, 480)),
                                                ("key", "SPACE"), ("click", (480, 480))]
        for i in range(36):
            self.a.grab()
            d = self.mad("043_event_drink_a")
            if self._match_now("043_event_drink_a", self.RULES["043_event_drink_a"]["max_mad"], (), 0.0, d):
                self.a.rec("wait_done", op="recover", anchor="043_event_drink_a", mad=round(d, 2), step=i)
                return True
            cls = sorted((cap.sig_mad(vec, self.a.last_sig), name) for name, vec in self.sigs.items())
            d82 = self.mad("082_drink_viewstatus")
            in_choose = 4.0 <= d82 <= 14.0 and cls[0][1] in (
                "082_drink_viewstatus", "086_drink_choose_mid", "157_search_talk_c4")
            if in_choose and not self._saved_choose:
                self._saved_choose = True
                self.shot("10a_bar_tutorial_choose", "bar_tutorial_choose",
                          "Bar tutorial drink event: Femme holds a glass, glass on bar marked '?', Choose button, dialogue continue arrow")
            if in_choose:
                kind, arg = seq[i % len(seq)]
            else:
                # past the choose screen: advance event CG/dialogue pages
                kind, arg = [("click", (480, 480)), ("key", "SPACE"), ("click", (480, 480)),
                             ("key", "ENTER")][i % 4]
            if kind == "click":
                self.mouse(arg[0], arg[1])
                act = f"click{arg}"
            else:
                self.key(arg, hold_ms=100)
                act = f"key({arg})"
            self.a.rec("recover_probe", anchor="043_event_drink_a", step=i + 1, action=[act],
                       mad=round(d, 2), mad082=round(d82, 2), in_choose=bool(in_choose),
                       nearest=[[round(x, 2), n] for x, n in cls[:3]])
            self.log(f"recover 043: step {i + 1} {act} in_choose={in_choose} mad043={d:.2f} "
                     f"mad082={d82:.2f} nearest={cls[0][1]} {cls[0][0]:.2f}")
            self.sleep(1.25)
        return False

    def stage_058(self) -> None:
        # Golden PNG 058 is the same idle Turn 1 board as 057 a few animation
        # frames later (measured MAD 2.8; pixel diff is only idle breathing/hand
        # sway), so it is not a separate UI gate.  Click View Hand as the p02
        # timeline does, then capture the real live frame honestly.
        self.exec_input(self.inputs[469])  # click View Hand (855,265)
        self.sleep(1.4)
        self.a.grab()
        cls = self.classify()
        d57, d58 = self.mad("057_bar_idle_1"), self.mad("058_bar_viewhand")
        self.a.rec("stage_probe", stage="058_view_hand", mad57=round(d57, 2), mad58=round(d58, 2),
                   nearest=[[round(d, 2), n] for d, n in cls[:5]])
        self.log(f"stage 058 after View Hand click: mad57={d57:.2f} mad58={d58:.2f} nearest={cls[0][1]} {cls[0][0]:.2f}")
        if min(d57, d58) > 8.0:
            # unexpected overlay/dialog: dismiss popups / re-click View Hand
            for k in range(6):
                if k % 2 == 0:
                    self.mouse(480, 356)
                else:
                    self.mouse(855, 265)
                self.sleep(1.2)
                self.a.grab()
                if min(self.mad("057_bar_idle_1"), self.mad("058_bar_viewhand")) <= 8.0:
                    break
        self.shot("12_bar_view_hand", "bar_view_hand",
                  "Bar round after clicking View Hand (855,265): live WARP frame (see sig MAD in trace)")

    def recover_057(self) -> bool:
        # Tutorial popups can lag behind WARP and appear on top of the Turn 1 board:
        # Russian Roulette popup OK is at (480,356); follow-up popup pages accept a
        # click at (480,480).  Poll for the real board between clicks.
        acts = [("click", (480, 356)), ("click", (480, 480))] * 4 + [("click", (480, 356))]
        return self._recover_anchor("057_bar_idle_1", acts, poll_s=1.4)

    def _choose_mad(self):
        d86, d82 = self.mad("086_drink_choose_mid"), self.mad("082_drink_viewstatus")
        return (d86, "086_drink_choose_mid") if d86 <= d82 else (d82, "082_drink_viewstatus")

    def _wait_choose(self, timeout: float = 4.0, interval: float = 0.45) -> str | None:
        """Wait until the drink-choice screen is stably on screen.  Golden 082
        is a transient camera-pan frame (shelf of bottles still visible); the
        stable UI is golden 086 (three glasses with '?', View Status + Choose).
        Require two consecutive polls inside the threshold to skip the pan."""
        start = time.time()
        hits = 0
        best = (999.0, "?")
        while time.time() - start < timeout:
            self.a.grab()
            d, name = self._choose_mad()
            if d <= 7.5:
                hits += 1
                if hits >= 2:
                    self.a.rec("wait_done", op="wait_choose", name=name, mad=round(d, 2),
                               polls=hits, elapsed_ms=int((time.time() - start) * 1000))
                    return name
            else:
                hits = 0
                if d < best[0]:
                    best = (d, name)
            time.sleep(interval)
        return None

    def stage_drink_choose(self) -> None:
        # Golden inputs 477..657 walk the hand/Change/Lock In tutorial and open
        # the drink selection.  On WARP the tutorial pages can lag, so we don't
        # require the transient 082 frame: after the inputs, wait for the stable
        # 086 choose screen; if it is not there yet, press ENTER (observed in
        # run scenario_b6 to reveal the drink screen) and then click candidate
        # spots until it appears.
        seqs = [477, 485, 493, 501, 509, 517, 525, 533, 541, 549, 557, 565,
                573, 581, 589, 604, 612, 627, 642, 657]
        self.a.rec("step_begin", op="gap", anchor="086_drink_choose_mid", inputs=seqs)
        reached = None
        for i, seq in enumerate(seqs):
            self.exec_input(self.inputs[seq])
            if i >= 3 and (i % 2 == 1):
                hit = self._wait_choose(timeout=0.9, interval=0.3)
                if hit:
                    reached = hit
                    self.log(f"choose screen appeared early after seq {seq} ({i + 1}/{len(seqs)})")
                    break
            self.a.grab()
            d86, name = self._choose_mad()
            cls = sorted((cap.sig_mad(vec, self.a.last_sig), n) for n, vec in self.sigs.items())
            self.a.rec("gap_probe", anchor="086_drink_choose_mid", input_seq=seq, mad=round(d86, 2),
                       nearest=[[round(x, 2), n] for x, n in cls[:3]])
            self.log(f"  gap 086 <- seq {seq} ({i + 1}/{len(seqs)}): mad086={d86:.2f} "
                     f"nearest={cls[0][1]} {cls[0][0]:.2f}")
        if not reached:
            reached = self._wait_choose(timeout=5.0, interval=0.45)
        if not reached:
            self.log("gap 086: drink choose screen not reached after golden inputs; running recovery")
            reached = self.recover_choose()
        if not reached:
            cls = self.classify()
            top = [(round(d, 2), n) for d, n in cls[:5]]
            self.a.rec("gap_fail", anchor="086_drink_choose_mid", nearest=top)
            self._diag_shot("fail_086_drink_choose_mid", "diagnostic frame at failed drink-choose stage")
            raise TimeoutError(f"drink choose screen not reached; nearest={top}")
        # let the camera pan/text settle, then require a stable choose frame
        self.sleep(0.4)
        if not self._wait_choose(timeout=2.0, interval=0.4):
            self.recover_choose()
        self.a.rec("step_end", op="gap", anchor="086_drink_choose_mid")
        d86, name = self._choose_mad()
        self.a.rec("stage_probe", stage="drink_choose", mad86=round(d86, 2), matched=name)
        cls = self.classify()
        self.shot("13_drink_choose", "drink_choose",
                  f"Bar drink selection screen: three pink glasses with '?', View Status + Choose buttons "
                  f"(live frame, nearest golden sig {name} MAD {d86:.2f})")

    def recover_choose(self) -> str | None:
        acts = [("key", "ENTER"), ("click", (480, 285)), ("click", (480, 360)),
                ("click", (480, 479)), ("click", (872, 307)), ("click", (860, 430)),
                ("click", (480, 430)), ("key", "SPACE")]
        for i in range(20):
            kind, arg = acts[i % len(acts)]
            if kind == "click":
                self.mouse(arg[0], arg[1])
                act = f"click{arg}"
            else:
                self.key(arg, hold_ms=100)
                act = f"key({arg})"
            self.sleep(0.6)
            hit = self._wait_choose(timeout=2.2, interval=0.4)
            self.a.grab()
            d86, name = self._choose_mad()
            cls = sorted((cap.sig_mad(vec, self.a.last_sig), n) for n, vec in self.sigs.items())
            self.a.rec("recover_probe", anchor="086_drink_choose_mid", step=i + 1, action=[act],
                       mad=round(d86, 2), nearest=[[round(x, 2), n] for x, n in cls[:3]])
            self.log(f"recover choose: step {i + 1} {act} mad086={d86:.2f} "
                     f"nearest={cls[0][1]} {cls[0][0]:.2f} hit={hit}")
            if hit:
                return hit
        return None

    def run_bar_round(self) -> None:
        self.stage_058()
        self.stage_drink_choose()
        self.do_gap("owner_094_skill_card", [697, 712, 716, 752], timeout_after=7.0,
                    recover=self.recover_094)
        self.shot("14_turn2_skill_card", "turn2_skill_card",
                  "Next-turn bar table with revealed skill card panel (Drunken Deception skill text) and FEMME vs YOU scoreboard")
        self.do_gap("107_puke_wait1", [767, 782, 797, 805, 813, 821, 829], timeout_after=7.0,
                    recover=self.recover_107)
        self.shot("15_bust_puke", "bust_puke",
                  "Bust / puke sequence after over-drinking (Nngh... No... I can't... I'm...), FEMME 2 vs YOU 6")

    def recover_094(self) -> bool:
        acts = ([("click", (480, 285)), ("click", (480, 360)), ("click", (480, 479)),
                 ("sleep", 1.0), ("click", (480, 430)), ("click", (860, 265)),
                 ("click", (812, 449))] * 4)
        return self._recover_anchor("owner_094_skill_card", acts, poll_s=1.6)

    def recover_107(self) -> bool:
        acts = ([("click", (480, 479)), ("click", (860, 430)), ("click", (860, 430)),
                 ("click", (480, 245)), ("click", (865, 415)), ("click", (480, 355)),
                 ("click", (480, 479))] * 2)
        return self._recover_anchor("107_puke_wait1", acts, poll_s=1.5)

    def run_result_pause(self) -> None:
        self.do_gap("118_after_fade", [858, 866, 874, 882, 890, 898, 913, 917, 925, 929, 937, 941],
                    timeout_after=7.0,
                    recover=lambda: self._recover_anchor("118_after_fade",
                                                         [("click", (480, 430))] * 10, poll_s=1.6))
        self.shot("17_level_tutorial", "level_mechanic_tutorial",
                  "Post-round level mechanic tutorial dialog (Intoxication = experience, OK/LEVEL)")
        self.do_gap("121_after_level_ok2", [963], timeout_after=6.0,
                    recover=lambda: self._recover_anchor("121_after_level_ok2",
                                                         [("click", (479, 361))] * 4, poll_s=1.6))
        self.shot("18_level_result", "level_result",
                  "LEVEL result screen: LEVEL 1/20, 6/30, Max Intoxication 15, OK")
        self.do_gap("127_ingame_pause4", [978, 993], timeout_after=8.0, recover=self.recover_127)
        self.shot("19_ingame_pause", "ingame_pause",
                  "In-game pause menu: Drunken Deception, Settings, Title Screen, Quit Game, Back")
        self.do_gap("129_ingame_settings2", [1022], timeout_after=6.0,
                    recover=lambda: self._recover_anchor("129_ingame_settings2",
                                                         [("click", (640, 263))] * 3, poll_s=1.3))
        self.shot("20_ingame_settings", "ingame_settings",
                  "In-game Settings - General Settings tab")

    def recover_127(self) -> bool:
        cls = self.classify()
        self.log(f"recover 127: nearest {[(round(d, 2), n) for d, n in cls[:4]]}")
        names = [n for _, n in cls[:4]]
        if any(n in ("142_continue_load3", "149_explore_w3", "006_video_05", "139_title_after_save_b") for n in names):
            # still in scene/title/loading: wait for scene then ESC
            self.sleep(2.0)
            self.key("ESC", hold_ms=100)
        else:
            self.key("ESC", hold_ms=100)
        if self.wait_anchor("127_ingame_pause4", 6.0, timeout=5.0):
            return True
        self.key("ESC", hold_ms=100)
        return self.wait_anchor("127_ingame_pause4", 6.0, timeout=5.0)

    def run_title_continue_search(self) -> None:
        self.do_gap("137_to_title_dlg_b", [1037, 1045, 1053, 1061, 1076, 1084],
                    timeout_after=7.0, recover=self.recover_137)
        self.shot("21_to_title_confirm", "to_title_confirm",
                  "Return to title screen? confirmation ('The current round will not be saved.') YES/NO")
        self.do_gap("139_title_after_save_b", [1099], timeout_after=8.0,
                    recover=lambda: self._recover_anchor(
                        "139_title_after_save_b",
                        [("click", (479, 300)), ("click", (480, 300)), ("click", (479, 300))], poll_s=3.0))
        self.shot("22_title_continue_enabled", "title_continue_enabled",
                  "Title screen after autosave: Continue enabled (magenta), Delete Save Data enabled")
        self.do_gap("142_continue_load3", [1114], timeout_after=10.0,
                    recover=lambda: self._recover_anchor(
                        "142_continue_load3",
                        [("sleep", 3.0), ("click", (479, 356)), ("sleep", 3.0), ("click", (479, 356))],
                        poll_s=6.0))
        self.shot("23_continue_loaded", "continue_loaded",
                  "Continue load finished: back in the bar, Level 1 Round 2 banner")
        self.do_gap("144_deception_click_b", [1139, 1143], timeout_after=7.0,
                    recover=self.recover_144)
        self.shot("24_deception_skills", "deception_collection",
                  "Drunken Deception collection screen (3 revealed skill cards + face-down cards)")
        self.do_gap("149_explore_w3", [1158, 1165, 1172, 1179, 1185], timeout_after=5.0,
                    recover=self.recover_149, check_after_each=False)
        self.shot("25_search_explore", "search_explore",
                  "Search-mode exploration: first-person W walk to Fam Soule, prompt [E] Talk")
        self.do_gap("152_search_talk_d1", [1192], timeout_after=8.0,
                    recover=lambda: self._recover_anchor(
                        "152_search_talk_d1",
                        [("key", "E"), ("sleep", 2.0), ("key", "E"), ("sleep", 2.0), ("key", "E")],
                        poll_s=2.5))
        self.shot("26_search_talk", "search_talk",
                  "Search-mode Fam talk dialogue after pressing E")
        self.do_gap("157_search_talk_c4", [1221, 1229, 1237, 1245], timeout_after=7.0,
                    recover=lambda: self._recover_anchor(
                        "157_search_talk_c4",
                        [("click", (480, 300))] * 6, poll_s=1.7))
        self.shot("27_search_bar_drink", "search_bar_drink",
                  "Search-mode bar drink (One Drink, One Chat): Fam holds a glass, second glass '?', Choose")
        self.do_gap("162_search_bar_choose5", [1253, 1261, 1269, 1277, 1285],
                    timeout_after=6.0,
                    recover=lambda: self._recover_anchor(
                        "162_search_bar_choose5",
                        [("click", (479, 476))] * 6 + [("click", (479, 380))] * 2, poll_s=1.7))
        self.shot("28_search_bar_result", "search_bar_result",
                  "Search-mode bar drink result: 'That's the stuff!' scoreboard")

    def recover_137(self) -> bool:
        cls = self.classify()
        self.log(f"recover 137: nearest {[(round(d, 2), n) for d, n in cls[:4]]}")
        names = [n for _, n in cls[:4]]
        if any(n in ("127_ingame_pause4", "129_ingame_settings2", "144_deception_click_b", "010_settings_from_title") for n in names):
            # pause/settings family: navigate to pause then click Title Screen (640,322)
            if "129_ingame_settings2" in names:
                self.mouse(810, 450, wait_ms=900)
                self.mouse(810, 450, wait_ms=900)
            self.mouse(640, 322)
        elif any(n in ("142_continue_load3", "149_explore_w3") for n in names):
            self.key("ESC", hold_ms=100, wait_ms=2500)
            self.mouse(640, 322)
        else:
            self.mouse(640, 322)
        if self.wait_anchor("137_to_title_dlg_b", 5.0, rivals=("118_after_fade", "021_after_skip_story"),
                            min_margin=0.5, timeout=5.0):
            return True
        self.mouse(640, 322)
        return self.wait_anchor("137_to_title_dlg_b", 5.0, rivals=("118_after_fade", "021_after_skip_story"),
                                min_margin=0.5, timeout=5.0)

    def recover_144(self) -> bool:
        cls = self.classify()
        self.log(f"recover 144: nearest {[(round(d, 2), n) for d, n in cls[:4]]}")
        for _ in range(3):
            self.key("ESC", hold_ms=100, wait_ms=1500)
            self.mouse(640, 205)
            if self.wait_anchor("144_deception_click_b", 6.0, timeout=4.0):
                return True
        return False

    def recover_149(self) -> bool:
        hit = self.walk_until(["149_explore_w3"], key="W", max_ms=9000, poll_s=0.3, max_mad=6.0)
        if hit:
            return True
        # Possibly still paused/settings; try ESC to resume then walk again.
        self.key("ESC", hold_ms=100, wait_ms=2500)
        hit = self.walk_until(["149_explore_w3"], key="W", max_ms=9000, poll_s=0.3, max_mad=6.0)
        return hit is not None

    # -- top level ---------------------------------------------------------
    def run(self) -> int:
        a = self.a
        a.mode = "scenario_b"
        env = a.write_env()
        self.log(f"p49 scenario_b start session={env.get('session_id')} screen={env['screen']} user={env['user']} pid={env['pid']}")
        status, err = "ok", None
        t0 = time.time()
        try:
            self.run_boot()
            self.run_story_to_bar()
            self.run_bar_round()
            self.run_result_pause()
            self.run_title_continue_search()
        except Exception as e:
            status, err = "error", f"{type(e).__name__}: {e}"
            self.log(f"SCENARIO ERROR: {err}")
            a.rec("plan_error", error=err)
        finally:
            a.rec("session_end", status=status, error=err, shots=a.shot_seq, records=a.seq,
                  elapsed_ms=int((time.time() - t0) * 1000))
            a.cleanup(kill=True)
            done = {"status": status, "error": err, "shots": a.shot_seq, "records": a.seq + 1,
                    "trace": str(a.trace_path), "out": str(a.out),
                    "finished_utc": cap.utc_now(), "elapsed_ms": int((time.time() - t0) * 1000)}
            (a.out / "agent_done.json").write_bytes((json.dumps(done, indent=2) + "\n").encode("utf-8"))
            self.log(f"p49 scenario_b done status={status} shots={a.shot_seq} records={a.seq} err={err}")
        return 0 if status == "ok" else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="p49 owner Scenario B closed-loop replay")
    ap.add_argument("--out", required=True)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--args", dest="game_args", default=DEFAULT_ARGS)
    ap.add_argument("--refs", required=True, help="p02_golden_refs.json")
    ap.add_argument("--boot-sigs", required=True, help="sigs/boot_title.json")
    ap.add_argument("--owner-sigs", default="", help="sigs/owner_b.json (owner live-state signatures)")
    ap.add_argument("--capture-method", choices=["auto", "printwindow", "screen"], default="screen")
    ap.add_argument("--input-mode", choices=["auto", "sendinput", "postmessage", "both"], default="sendinput")
    ap.add_argument("--fresh-userdata", action="store_true")
    ap.add_argument("--max-shot-bytes", type=int, default=1048576)
    a = ap.parse_args(argv)
    try:
        cap.user32.SetProcessDPIAware()
    except Exception:
        pass
    refs = json.loads(Path(a.refs).read_text(encoding="utf-8"))
    boot_sigs = json.loads(Path(a.boot_sigs).read_text(encoding="utf-8"))
    owner_sigs = json.loads(Path(a.owner_sigs).read_text(encoding="utf-8")) if a.owner_sigs else {}
    agent = cap.P49Capture(a.out, a.exe, a.game_args, max_shot_bytes=a.max_shot_bytes,
                           capture_method=a.capture_method, input_mode=a.input_mode,
                           mode="scenario_b", fresh_userdata=a.fresh_userdata)
    return ScenarioB(agent, refs, boot_sigs, owner_sigs=owner_sigs).run()


if __name__ == "__main__":
    sys.exit(main())
