#!/usr/bin/env python3
"""Agent-17 (helper p49): closed-loop golden-anchor replay driver for the
ORIGINAL shipping exe running under D3D11 WARP (960x540, interactive session 2).

Provenance / attribution
------------------------
The capture core is the p02 harness (branch ``agent-6/p02``, commit
``cd65c4ac5955c0a4a741fbc042bd1a9d554f4f44``) driven through its JSON control
protocol (``<ctl>/command.json`` -> ``result_<id>.json``).  The boot -> title ->
new game -> tutorial -> bar round -> Turn 2 replay stages (``ANCHOR_STAGES``,
``stage_tutorial_flow``, ``stage_bar_flow``, ``stage_drink_flow``) are adapted
from the state-checked driver shared by peer agent-51 (helper p49) with their
empirical WARP timing findings; they are kept here so this file is one
self-contained driver for a fresh launch.

Agent-17 contribution
---------------------
``stage_extend_flow``: the post-Turn-2 continuation that agent-51's driver left
empty -- Turn 2 Pick-a-Shot glass pick -> Turn 3 / puke / bust sequence -> LEVEL
result screen (golden ``121_after_level_ok2``) -> in-game pause menu
(``127_ingame_pause4``) -> in-game Settings (+Sound/Language tabs) -> Return to
title confirm (``137_to_title_dlg_b``) -> Title with Continue enabled
(``139_title_after_save_b``) -> Continue load -> Drunken Deception card view
(``144_deception_click_b``) -> Search mode exploration/walk (``149_explore_w3``)
-> Fam talk dialogue (``152_search_talk_d1``) -> search dialogue chain
(``157_search_talk_c4``) -> Search bar choose screen (``162_search_bar_choose5``).
Every step is a real Win32 SendInput event to the live window and every anchor
is gated by a BitBlt screenshot classified against the 32 committed p02 golden
reference frames (4x4 block luma signature, see ``docs/rev/capture.md``); the
driver aborts loudly (with a diagnostic screenshot) if an anchor is missed.

Runtime dependencies (not duplicated on this helper branch)
-----------------------------------------------------------
* p02 harness from branch ``agent-6/p02`` (``dg_capture_interactive.py``,
  ``dg_capture_agent.py``, ``run_in_session.ps1``)
* p02 golden bundle from ``agent-6/p02`` (``golden_manifest.json`` + 32
  ``shots/*.png``) -- pass ``--golden`` / ``--refs`` / ``--run-in-session``.

Usage
-----
::

    python tools/rev/capture/p49_agent17_replay.py --launch ^
        --out C:\\dgps4-a17\\work\\p49\\run1\\out ^
        --ctl C:\\dgps4-a17\\work\\p49\\run1\\ctl ^
        --golden ...\\golden_manifest.json --refs ...\\shots ^
        --run-in-session ...\\run_in_session.ps1

Stdlib only (Python 3.10+).  Keeps its own event log ``<out>/driver_log.jsonl``
and resumable state ``<out>/driver_state.json``.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_GOLDEN = REPO_ROOT / "analysis" / "rev" / "captures" / "golden_manifest.json"
DEFAULT_REFS_DIR = REPO_ROOT / "analysis" / "rev" / "captures" / "shots"
RUN_IN_SESSION = REPO_ROOT / "tools" / "rev" / "capture" / "run_in_session.ps1"

# 4x4 block-averaged luma signature; calibrated on the 32 p02 golden frames:
# identical UI states score <= 0.06 (title rain/fire <= 0.06), distinct states
# are >= 0.12 apart (nearest distinct neighbour 0.1205, most > 0.25).
SIG_BLOCK = 4
DIFF_LUMA = 12
DEFAULT_THRESHOLD = 0.10

# Golden reference files (names inside the golden shots/ directory).
REF_LANG_SELECT = "002_probe_02.png"
REF_TITLE = "006_video_05.png"
REF_SETTINGS_GENERAL = "010_settings_from_title.png"
REF_SETTINGS_LANGUAGE = "012_settings_language.png"
REF_DIFFICULTY = "014_after_newgame_click.png"
REF_STORY_QUOTE = "018_story_a1.png"
REF_STORY_SKIPPED = "021_after_skip_story.png"
REF_FAM_WALK = "030_walk_03.png"
REF_BAR_IDLE = "057_bar_idle_1.png"
REF_BAR_VIEWHAND = "058_bar_viewhand.png"
REF_DRINK_CHOOSE = "086_drink_choose_mid.png"
REF_TURN2_VIEWHAND = "094_turn2_viewhand.png"
REF_PUKE_WAIT1 = "107_puke_wait1.png"
REF_AFTER_FADE = "118_after_fade.png"
REF_LEVEL_RESULT = "121_after_level_ok2.png"
REF_INGAME_PAUSE = "127_ingame_pause4.png"
REF_INGAME_SETTINGS = "129_ingame_settings2.png"
REF_TO_TITLE_DLG = "137_to_title_dlg_b.png"
REF_TITLE_AFTER_SAVE = "139_title_after_save_b.png"
REF_CONTINUE_LOAD3 = "142_continue_load3.png"
REF_DECEPTION = "144_deception_click_b.png"
REF_EXPLORE_W3 = "149_explore_w3.png"
REF_SEARCH_TALK_D1 = "152_search_talk_d1.png"
REF_SEARCH_TALK_C4 = "157_search_talk_c4.png"
REF_SEARCH_BAR_CHOOSE5 = "162_search_bar_choose5.png"


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Stdlib PNG decoder -> 4x4 block luma signature (RGB 8-bit PNGs written by the
# p02 agent encoder: filter 0 rows; general filters supported for safety).
# ---------------------------------------------------------------------------
def png_block_sig(path: Path) -> list[int]:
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
    if w is None:
        raise ValueError(f"missing IHDR: {path}")
    stride = w * 3
    raw = zlib.decompress(bytes(idat))
    rows: list[bytes] = []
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
        rows.append(bytes(line))
        prev = line
    bs = SIG_BLOCK
    bw, bh = w // bs, h // bs
    sig: list[int] = []
    inv = 1.0 / (bs * bs)
    for by in range(bh):
        block = rows[by * bs:(by + 1) * bs]
        for bx in range(bw):
            r = g = b = 0
            base = bx * bs * 3
            for row in block:
                for dx in range(bs):
                    o = base + dx * 3
                    r += row[o]
                    g += row[o + 1]
                    b += row[o + 2]
            sig.append(int((0.299 * r + 0.587 * g + 0.114 * b) * inv))
    return sig


def sig_diff(a: list[int], b: list[int]) -> float:
    n = min(len(a), len(b))
    if n == 0 or len(a) != len(b):
        return 1.0
    changed = 0
    for i in range(n):
        if abs(a[i] - b[i]) > DIFF_LUMA:
            changed += 1
    return changed / n


class RefBank:
    def __init__(self, refs_dir: Path, cache_path: Path | None = None):
        self.refs_dir = refs_dir
        self.sigs: dict[str, list[int]] = {}
        cache = {}
        if cache_path and cache_path.exists():
            try:
                cache = json.loads(cache_path.read_text(encoding="utf-8"))
            except Exception:
                cache = {}
        dirty = False
        for p in sorted(refs_dir.glob("*.png")):
            c = cache.get(p.name)
            if isinstance(c, dict) and c.get("sha256") == sha256_file(p) and isinstance(c.get("sig"), list):
                self.sigs[p.name] = c["sig"]
            else:
                self.sigs[p.name] = png_block_sig(p)
                cache[p.name] = {"sha256": sha256_file(p), "sig": self.sigs[p.name]}
                dirty = True
        if cache_path and dirty:
            try:
                cache_path.write_text(json.dumps(cache), encoding="utf-8")
            except Exception:
                pass

    def classify(self, sig: list[int]) -> list[tuple[float, str]]:
        out = [(sig_diff(sig, ref), name) for name, ref in self.sigs.items()]
        out.sort()
        return out


# ---------------------------------------------------------------------------
# Control client for dg_capture_interactive.py (same protocol as
# dg_capture_ctl.py; one persistent id counter, atomic command publication).
# ---------------------------------------------------------------------------
class CtlError(RuntimeError):
    pass


class Ctl:
    def __init__(self, ctl_dir: Path, timeout: float = 300.0):
        self.ctl = ctl_dir
        self.timeout = timeout
        state = self.ctl / "_id.txt"
        idfile = int(state.read_text(encoding="utf-8").strip()) if state.exists() else 0
        ids = []
        for p in self.ctl.glob("result_*.json"):
            try:
                ids.append(int(p.stem.split("_")[1]))
            except Exception:
                pass
        self.cid = max([idfile] + ids + [0])

    def send(self, steps: list[dict], timeout: float | None = None) -> dict:
        # Never consume a pre-existing result file (attach/resume safety: a
        # stale result_<id>.json from an earlier driver process would otherwise
        # be returned as if it were this command's response).
        self.cid += 1
        while (self.ctl / f"result_{self.cid}.json").exists():
            self.cid += 1
        cid = self.cid
        cmd = {"id": cid, "steps": steps}
        tmp = self.ctl / "command.json.tmp"
        tmp.write_text(json.dumps(cmd), encoding="utf-8")
        for _ in range(40):
            try:
                os.replace(tmp, self.ctl / "command.json")
                break
            except PermissionError:
                time.sleep(0.15)
        else:
            raise CtlError("could not publish command.json")
        res_path = self.ctl / f"result_{cid}.json"
        deadline = time.time() + (timeout if timeout is not None else self.timeout)
        while time.time() < deadline:
            if res_path.exists():
                d = json.loads(res_path.read_text(encoding="utf-8"))
                (self.ctl / "_id.txt").write_text(str(cid), encoding="utf-8")
                if d.get("status") not in ("ok", "exit"):
                    raise CtlError(f"ctl id={cid} status={d.get('status')} error={d.get('error')}")
                return d
            time.sleep(0.15)
        raise CtlError(f"TIMEOUT waiting for {res_path}")


# ---------------------------------------------------------------------------
# Driver: thin observation layer on top of the p02 interactive agent.
# ---------------------------------------------------------------------------
class Driver:
    def __init__(self, out_dir: Path, ctl_dir: Path, refs_dir: Path, golden_path: Path):
        self.out = out_dir
        self.ctl_dir = ctl_dir
        self.golden_path = golden_path
        self.golden = json.loads(golden_path.read_text(encoding="utf-8"))
        self.golden_sha = sha256_file(golden_path)
        self.curated_by_tag = {e["tag"]: e for e in self.golden["curated_screenshots"]}
        self.refs = RefBank(refs_dir, cache_path=out_dir / "_ref_sigs_cache.json")
        self.ctl = Ctl(ctl_dir)
        self.state_path = out_dir / "driver_state.json"
        if self.state_path.exists():
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
        else:
            self.state = {"schema": "dgps4.agent51.p49_replay_state/2", "created_utc": utc_now(),
                          "golden_manifest_sha256": self.golden_sha, "stages": {}, "curated": []}
        self.state.setdefault("stages", {})
        self.state.setdefault("curated", [])
        self.log_path = out_dir / "driver_log.jsonl"
        self.events: list[dict] = []

    # -- logging / state ---------------------------------------------------
    def ev(self, kind: str, **fields) -> None:
        rec = {"ts_utc": utc_now(), "kind": kind}
        rec.update(fields)
        self.events.append(rec)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(json.dumps(rec, ensure_ascii=False), flush=True)

    def save_state(self) -> None:
        self.state["updated_utc"] = utc_now()
        self.state["events"] = len(self.events)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
        os.replace(tmp, self.state_path)

    def done(self, name: str) -> bool:
        return name in self.state["stages"]

    # -- raw ctl ops -------------------------------------------------------
    def _send(self, steps: list[dict], timeout: float | None = None) -> dict:
        return self.ctl.send(steps, timeout=timeout)

    def click(self, x: int, y: int, wait_ms: int = 1200, settle_ms: int = 220) -> dict:
        # Agent-17: hover first (move step) then click.  On a slow WARP frame
        # loop a click that arrives in the same frame as a large cursor jump
        # can be consumed as hover only (observed on a17 at the settings Back
        # button); a separate move + settle before the button down avoids it.
        self._send([{"op": "move", "x": int(x), "y": int(y), "wait_ms": int(settle_ms)}])
        r = self._send([{"op": "click", "x": int(x), "y": int(y), "button": "left", "wait_ms": int(wait_ms)}])
        self.ev("click", x=x, y=y, wait_ms=wait_ms, elapsed_ms=r.get("elapsed_ms"))
        return r

    def key(self, key: str, hold_ms: int = 100, wait_ms: int = 1000) -> dict:
        r = self._send([{"op": "key", "key": key, "hold_ms": int(hold_ms), "wait_ms": int(wait_ms)}])
        self.ev("key", key=key, hold_ms=hold_ms, wait_ms=wait_ms, elapsed_ms=r.get("elapsed_ms"))
        return r

    def hold(self, key: str, ms: int, sleep_ms: int = 250) -> dict:
        r = self._send([{"op": "hold", "key": key, "ms": int(ms), "sleep_ms": int(sleep_ms)}])
        self.ev("hold", key=key, ms=ms, elapsed_ms=r.get("elapsed_ms"))
        return r

    def sleep(self, ms: int) -> None:
        self._send([{"op": "sleep", "sec": round(ms / 1000.0, 3)}], timeout=max(300.0, ms / 1000.0 + 60))
        self.ev("sleep", ms=ms)

    def marker(self, state: str, note: str = "") -> None:
        self._send([{"op": "marker", "state": state, "note": note}])

    def shot(self, tag: str, state: str | None = None, note: str | None = None) -> dict:
        step: dict = {"op": "shot", "tag": tag}
        if state:
            step["state"] = state
        if note:
            step["note"] = note
        r = self._send([step])
        seq = int(r.get("shots", 0))
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", tag)[:64]
        fname = f"{seq:03d}_{safe}.png"
        path = self.out / "shots" / fname
        if not path.exists():
            cands = sorted((self.out / "shots").glob(f"{seq:03d}_*.png"))
            if not cands:
                raise CtlError(f"shot file not found for seq={seq} tag={tag}")
            path = cands[0]
            fname = path.name
        return {"seq": seq, "file": f"shots/{fname}", "path_s": str(path), "tag": tag,
                "bytes": path.stat().st_size, "sha256": sha256_file(path)}

    # -- classification / matching ----------------------------------------
    def classify_file(self, path: Path) -> dict:
        sig = png_block_sig(path)
        ranked = self.refs.classify(sig)
        return {"nearest": ranked[0][1], "score": round(ranked[0][0], 4),
                "top5": [[name, round(score, 4)] for score, name in ranked[:5]]}

    def snapshot_probe(self, tag: str, classify: bool = True, state: str | None = None,
                       note: str | None = None) -> dict:
        info = self.shot(tag, state=state, note=note)
        if classify:
            cl = self.classify_file(Path(info["path_s"]))
            info.update(cl)
            self.ev("probe", tag=tag, file=info["file"], seq=info["seq"], bytes=info["bytes"],
                    sha256=info["sha256"], nearest=cl["nearest"], score=cl["score"], top5=cl["top5"])
        else:
            self.ev("probe", tag=tag, file=info["file"], seq=info["seq"], bytes=info["bytes"],
                    sha256=info["sha256"])
        return info

    def wait_match(self, expected_ref: str, timeout_s: float = 20.0, interval_s: float = 1.8,
                   threshold: float = DEFAULT_THRESHOLD, tag_prefix: str = "probe",
                   state: str | None = None) -> dict | None:
        """Poll real screenshots until the live frame matches ``expected_ref``."""
        deadline = time.time() + timeout_s
        attempt = 0
        while True:
            attempt += 1
            tag = f"{tag_prefix}_{attempt:02d}"
            info = self.snapshot_probe(tag, classify=True, state=state, note=f"wait_match {expected_ref}")
            info["expected"] = expected_ref
            info["match"] = (info["nearest"] == expected_ref and info["score"] <= threshold)
            if info["match"]:
                return info
            if time.time() + interval_s > deadline:
                return None
            time.sleep(interval_s)

    def wait_until(self, tag_prefix: str, predicate, timeout_s: float = 20.0,
                   interval_s: float = 1.8, state: str | None = None) -> dict | None:
        """Poll real screenshots until ``predicate(info)`` is true."""
        deadline = time.time() + timeout_s
        attempt = 0
        while True:
            attempt += 1
            info = self.snapshot_probe(f"{tag_prefix}_{attempt:02d}", classify=True, state=state)
            if predicate(info):
                return info
            if time.time() + interval_s > deadline:
                return None
            time.sleep(interval_s)

    # -- golden input replay ----------------------------------------------
    def golden_inputs(self, tag: str) -> list[dict]:
        ent = self.curated_by_tag[tag]
        recs = ent["inputs_since_previous_curated"]["records"]
        # p02 golden manifest compact input records carry action/key/x/y/wait_ms
        # (no ``type`` field); raw trace input records do have type=input.
        return [r for r in recs if "action" in r]

    def replay_golden_inputs(self, tag: str, extra_wait_ms: int = 0) -> int:
        recs = self.golden_inputs(tag)
        n = 0
        for r in recs:
            action = r.get("action")
            if action == "mouse" and r.get("button") == "left":
                self.click(r["x"], r["y"], int(r.get("wait_ms", 0)) + extra_wait_ms)
            elif action == "key":
                self.key(r["key"], int(r.get("hold_ms", 100)), int(r.get("wait_ms", 0)) + extra_wait_ms)
            elif action == "hold":
                self.hold(r["key"], int(r.get("hold_ms", 1000)), sleep_ms=250)
            else:
                raise CtlError(f"unsupported golden input: {r}")
            n += 1
        return n

    # -- stage completion --------------------------------------------------
    def complete_stage(self, name: str, ref: str | None, shot: dict, score: float | None,
                       segment: str, state: str, note: str, match: bool | None,
                       extras: dict | None = None) -> None:
        entry = {
            "stage": name, "segment": segment, "state": state, "note": note,
            "golden_ref": ref, "match": match, "score": score,
            "trace_seq": shot["seq"], "file": shot["file"], "tag": shot["tag"],
            "bytes": shot["bytes"], "sha256": shot["sha256"],
            "nearest": shot.get("nearest"), "nearest_score": shot.get("score"),
        }
        if extras:
            entry.update(extras)
        self.state["stages"][name] = entry
        if ref is not None:
            # replace any earlier curated entry for the same stage
            self.state["curated"] = [c for c in self.state["curated"] if c["stage"] != name]
            self.state["curated"].append(entry)
        self.save_state()
        self.ev("stage_done", stage=name, trace_seq=shot["seq"], file=shot["file"], ref=ref,
                score=score, match=match, nearest=shot.get("nearest"))

    def stage_probe(self, name: str, segment: str, state: str, note: str, tag: str,
                    ref: str | None = None, threshold: float = DEFAULT_THRESHOLD,
                    timeout_s: float = 0.0, interval_s: float = 1.6) -> dict:
        """Take a classified probe and record it as a completed evidence stage.
        If ``ref`` is given and ``timeout_s`` > 0, poll up to ``timeout_s`` for a match."""
        if ref is not None and timeout_s > 0:
            info = self.wait_match(ref, timeout_s=timeout_s, interval_s=interval_s,
                                   threshold=threshold, tag_prefix=tag, state=state)
            if info is None:
                diag = self.snapshot_probe(f"{tag}_FAILED", classify=True, state=f"{state}_FAILED",
                                           note=f"expected {ref} not reached for stage {name}")
                self.ev("stage_failed", stage=name, expected=ref, threshold=threshold,
                        actual_nearest=diag["nearest"], actual_score=diag["score"],
                        top5=diag["top5"], diag_file=diag["file"])
                self.save_state()
                raise CtlError(f"stage {name} did not reach {ref} (nearest={diag['nearest']} {diag['score']})")
            match = True
        else:
            info = self.snapshot_probe(tag, classify=True, state=state, note=note)
            match = (info["nearest"] == ref and info["score"] <= threshold) if ref else None
        self.complete_stage(name, ref, info, info["score"], segment, state, note, match)
        return info


# ---------------------------------------------------------------------------
# Scenario definition: golden-anchor stages (replayed golden input stream).
# ---------------------------------------------------------------------------
# (stage name, golden manifest tag whose inputs to replay, golden ref file,
#  segment, state label, threshold, retry_last_click, timeout_after_inputs_s)
ANCHOR_STAGES = [
    ("title_settings_general", "settings_from_title", REF_SETTINGS_GENERAL,
     "title_settings", "title_settings_general", 0.10, True, 30.0),
    ("title_settings_language", "settings_language", REF_SETTINGS_LANGUAGE,
     "title_settings", "title_settings_language", 0.10, True, 30.0),
    ("newgame_difficulty", "after_newgame_click", REF_DIFFICULTY,
     "newgame_intro", "newgame_difficulty", 0.10, True, 32.0),
    ("story_cutscene_1", "story_a1", REF_STORY_QUOTE,
     "newgame_intro", "event_scene_story_dialogue_quote", 0.16, False, 34.0),
    ("story_skip_dialog", "after_skip_story", REF_STORY_SKIPPED,
     "newgame_intro", "skip_event_scenes_confirm_dialogue", 0.10, True, 34.0),
    ("fam_intro_walk", "walk_03", REF_FAM_WALK,
     "newgame_intro", "fam_soule_intro_dialogue_bar", 0.10, False, 48.0),
]

# Agent-17: post-Turn-2 continuation anchors.  Each entry replays the exact
# SendInput stream recorded in the p02 golden bundle between the previous
# curated shot and this golden tag, then gates on the committed golden frame.
EXTEND_ANCHOR_STAGES = [
    ("ingame_pause_menu", "ingame_pause4", REF_INGAME_PAUSE,
     "pause_settings", "ingame_pause_menu", 0.10, True, 40.0),
    ("ingame_settings", "ingame_settings2", REF_INGAME_SETTINGS,
     "pause_settings", "ingame_settings_general", 0.10, True, 40.0),
    ("to_title_dialog", "to_title_dlg_b", REF_TO_TITLE_DLG,
     "pause_settings", "return_to_title_confirm_dialog", 0.10, True, 45.0),
    ("title_after_save", "title_after_save_b", REF_TITLE_AFTER_SAVE,
     "save_load", "title_continue_enabled", 0.10, True, 45.0),
    ("continue_load_bar", "continue_load2", REF_CONTINUE_LOAD3,
     "save_load", "continue_load_bar", 0.12, False, 50.0),
    ("deception_card", "deception_click_b", REF_DECEPTION,
     "save_load", "drunken_deception_card_view", 0.10, True, 45.0),
    ("search_explore", "explore_w3", REF_EXPLORE_W3,
     "search_mode", "search_bar_explore_talk_prompt", 0.12, False, 55.0),
    ("search_talk_dialog", "search_talk_d1", REF_SEARCH_TALK_D1,
     "search_mode", "search_fam_talk_dialog", 0.10, True, 45.0),
    ("search_talk_page4", "search_talk_c4", REF_SEARCH_TALK_C4,
     "search_mode", "search_fam_talk_dialog_page4", 0.10, True, 45.0),
    ("search_bar_choose", "search_bar_choose5", REF_SEARCH_BAR_CHOOSE5,
     "search_mode", "search_bar_choose_screen", 0.10, True, 55.0),
]


def load_ready(ctl_dir: Path) -> dict | None:
    ready = ctl_dir / "ready.json"
    if not ready.exists():
        return None
    try:
        return json.loads(ready.read_text(encoding="utf-8"))
    except Exception:
        return None


def launch_agent(args, out_dir: Path, ctl_dir: Path) -> dict:
    for d in (out_dir, ctl_dir):
        d.mkdir(parents=True, exist_ok=True)
    ready = ctl_dir / "ready.json"
    if ready.exists():
        ready.unlink()
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(args.run_in_session),
           "-TaskName", args.task_name, "-Mode", "Interactive", "-OutDir", str(out_dir),
           "-CtlDir", str(ctl_dir)]
    print("launching:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=False, timeout=120)
    deadline = time.time() + 90
    while time.time() < deadline:
        info = load_ready(ctl_dir)
        if info and info.get("status") == "ready":
            return info
        time.sleep(0.5)
    raise CtlError("interactive agent did not become ready within 90s")


def ensure_launched(drv: Driver, args, out_dir: Path, ctl_dir: Path) -> dict:
    info = load_ready(ctl_dir)
    if info and info.get("status") == "ready":
        # verify the agent is still alive by answering a benign marker command
        try:
            drv.marker("driver_attach", "driver attached to running interactive agent")
            return info
        except Exception:
            pass
    return launch_agent(args, out_dir, ctl_dir)


# -- boot stages ------------------------------------------------------------
def stage_boot_black(drv: Driver, args, ready: dict) -> None:
    if drv.done("boot_black"):
        return
    t0 = float(ready.get("t0", time.time()))
    # p02 golden timing: first frame at t+30..35 s is still pure black (WARP loading)
    wait_s = max(0.0, (t0 + 30.0) - time.time())
    if wait_s > 0:
        time.sleep(wait_s)
    info = drv.snapshot_probe("boot_black", classify=False, state="boot_black_loading_frame",
                              note="initial frame after launch, WARP still loading")
    cl = drv.classify_file(Path(info["path_s"]))
    drv.complete_stage("boot_black", None, info, cl["score"], "boot_title", "boot_black_loading_frame",
                       "fresh launch loading frame before first drawn UI", None,
                       extras={"nearest_ref": cl["nearest"]})


def stage_language_select(drv: Driver, args, ready: dict) -> None:
    if drv.done("language_select"):
        return
    drv.marker("language_select", "waiting for first-launch Language Select screen")
    t0 = float(ready.get("t0") or 0.0)
    if t0 > 0:
        remain = (t0 + 78.0) - time.time()
        if remain > 0:
            time.sleep(min(remain, 95.0))
    info = drv.wait_match(REF_LANG_SELECT, timeout_s=190.0, interval_s=2.6, threshold=0.10,
                          tag_prefix="langprobe", state="language_select_first_launch")
    if info is None:
        raise CtlError("language select screen did not appear within 190 s")
    drv.complete_stage("language_select", REF_LANG_SELECT, info, info["score"], "boot_title",
                       "language_select_first_launch",
                       "first-launch Language Select (15 languages, English preselected, Confirm)",
                       True)


def stage_video_title(drv: Driver, args, ready: dict) -> None:
    if drv.done("boot_video_and_title"):
        return
    drv.marker("boot_video", "confirming English twice (ENTER x2) -> boot logo videos")
    recs = drv.golden_inputs("after_lang_confirm")
    for r in recs:
        if r.get("action") == "key":
            drv.key(r["key"], int(r.get("hold_ms", 120)), int(r.get("wait_ms", 0)))
    # boot logo videos play automatically after language confirm (~90-100 s on WARP)
    drv.sleep(1200)
    v1 = drv.snapshot_probe("boot_video_1", classify=False, state="boot_video",
                            note="boot logo video frame after language confirm")
    drv.sleep(18000)
    v2 = drv.snapshot_probe("boot_video_2", classify=False, state="boot_video",
                            note="boot logo video sequence")
    drv.sleep(20000)
    v3 = drv.snapshot_probe("boot_video_3", classify=False, state="boot_video",
                            note="boot logo video sequence")
    drv.sleep(12000)
    v4 = drv.snapshot_probe("boot_video_4", classify=False, state="boot_video",
                            note="boot logo video sequence")
    # wait for title screen (title background animates; 006_video_05 is the layout ref)
    info = drv.wait_match(REF_TITLE, timeout_s=180.0, interval_s=3.0, threshold=0.12,
                          tag_prefix="titleprobe", state="title_main_menu")
    if info is None:
        raise CtlError("title screen did not appear after boot videos")
    drv.complete_stage("boot_video_and_title", REF_TITLE, info, info["score"], "boot_title",
                       "title_main_menu",
                       "boot videos -> title screen (New Game, Continue disabled, Settings, Quit Game)",
                       True,
                       extras={"video_frames": [v1["file"], v2["file"], v3["file"], v4["file"]],
                               "video_seqs": [v1["seq"], v2["seq"], v3["seq"], v4["seq"]]})


# -- golden-anchor stages ---------------------------------------------------
def stage_anchor(drv: Driver, spec) -> None:
    (name, gold_tag, ref, segment, state, threshold, retry_last, timeout_s) = spec
    if drv.done(name):
        return
    drv.marker(state, f"replaying golden inputs for {gold_tag} -> expect {ref}")
    n = drv.replay_golden_inputs(gold_tag)
    drv.ev("replayed_inputs", stage=name, golden_tag=gold_tag, count=n)
    # Full polling budget (a21 replicate: WARP can take >10 s after the inputs on
    # a cold/slow VM; capping the first wait at 10 s aborts valid runs).
    info = drv.wait_match(ref, timeout_s=timeout_s, interval_s=1.8, threshold=threshold,
                          tag_prefix=f"{name}_probe", state=state)
    if info is None and retry_last:
        last = None
        for r in reversed(drv.golden_inputs(gold_tag)):
            if r.get("action") in ("mouse", "key"):
                last = r
                break
        if last is not None:
            drv.ev("retry_last_input", stage=name, last=last)
            if last.get("action") == "mouse":
                drv.click(last["x"], last["y"], 1500)
            else:
                drv.key(last["key"], int(last.get("hold_ms", 100)), 1500)
            info = drv.wait_match(ref, timeout_s=max(10.0, timeout_s * 0.6), interval_s=2.0,
                                  threshold=threshold, tag_prefix=f"{name}_probe", state=state)
    if info is None and name == "fam_intro_walk":
        # Agent-17: the golden replay's three W holds walk down the corridor but
        # under WARP the first-person walk can stop short of the bar trigger
        # (live screen still shows the corridor, not the Fam dialogue close-up).
        # Keep walking forward until the trigger fires, probing each time.
        for extra in range(1, 6):
            drv.ev("extra_walk", stage=name, attempt=extra, key="W", ms=2500)
            drv.hold("W", 2500, sleep_ms=1200)
            cl = drv.snapshot_probe(f"{name}_walkextra_{extra:02d}", classify=True, state=state,
                                    note=f"extra W hold {extra} to reach the Fam bar trigger")
            if cl["nearest"] == ref and cl["score"] <= threshold:
                cl["match"] = True
                cl["expected"] = ref
                info = cl
                break
    if info is None:
        diag = drv.snapshot_probe(f"{name}_FAILED", classify=True, state=f"{state}_FAILED",
                                  note=f"expected {ref} did not appear; diagnostic frame")
        drv.ev("stage_failed", stage=name, expected=ref, threshold=threshold,
               actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"],
               diag_file=diag["file"])
        drv.save_state()
        raise CtlError(f"stage {name} did not reach {ref} (nearest={diag['nearest']} {diag['score']})")
    drv.complete_stage(name, ref, info, info["score"], segment, state, gold_tag, True)


# -- state-checked scripted stages -----------------------------------------
def _skip_button_region_diff(drv: Driver, shot_path: Path,
                             ref_name: str = "043_event_drink_a.png") -> float:
    """Region diff of the framed-event Skip button (x 752..884, y 424..460)
    against the golden 043_event_drink_a.png frame (4x4 block luma metric).

    Calibrated on the run2 frames: a live framed event scene showing the Skip
    button scores 0.00, every other captured screen (bar, dialogue, popup,
    greyed skip on the confirm dialog) scores >= 0.32.  <= 0.10 => Skip visible.
    """
    sig = png_block_sig(shot_path)
    ref = drv.refs.sigs[ref_name]
    bw = 960 // SIG_BLOCK
    changed = n = 0
    for by in range(424 // SIG_BLOCK, 460 // SIG_BLOCK):
        for bx in range(752 // SIG_BLOCK, 884 // SIG_BLOCK):
            i = by * bw + bx
            if i >= len(sig) or i >= len(ref):
                continue
            n += 1
            if abs(sig[i] - ref[i]) > DIFF_LUMA:
                changed += 1
    return (changed / n) if n else 1.0


def stage_tutorial_flow(drv: Driver) -> None:
    """Fam-walk -> tutorial drink event cut-in -> Skip -> YES -> I refuse ->
    tutorial popup OK -> bar idle (golden 057).

    All waits are screen-driven: the framed event scenes are detected by the
    Skip-button region against golden 043_event_drink_a.png, the skip confirm
    dialog by golden 021_after_skip_story.png and the bar idle by
    057_bar_idle_1.png.  Verified step order (run2 live + p02 golden timeline):
    advance Fam dialogue -> framed drink cut-in with Skip (815,441) -> confirm
    YES (479,300) -> choice hands: I refuse (110,447) -> 6 story advance clicks
    (480,480) -> Russian Roulette tutorial popup OK (479,363) -> bar idle.
    """
    if drv.done("bar_round_idle"):
        return
    if not drv.done("tutorial_drink_event"):
        drv.marker("event_scene", "after fam walk: advance dialogue to framed drink event cut-in")
        if not drv.done("bar_dialogue_advance"):
            # p02 golden: walk_04 (W 1600) then Fam bar dialogue pages advanced
            # with (480,480) clicks, Choose (479,479), glass (479,360), ? (479,290).
            drv.hold("W", 1600, sleep_ms=300)
            for _ in range(4):
                drv.click(480, 480, 1600)
            drv.click(479, 479, 1800)
            drv.click(479, 360, 1600)
            drv.click(479, 290, 1600)
            drv.click(480, 480, 1600)
            drv.click(480, 480, 1600)
            drv.stage_probe("bar_dialogue_advance", "newgame_intro", "fam_bar_dialogue_advance",
                            "Fam bar dialogue pages advanced (p02 golden click stream: W 1600, "
                            "4x(480,480), Choose (479,479), glass (479,360), ? (479,290), 2x(480,480))",
                            "ev_dialogue_advance")
        # Frame the drink event cut-in: poll for the Skip button; between polls
        # advance the cut-in dialogue with (480,480) clicks (p02 golden did six).
        cutin = None
        deadline = time.time() + 150.0
        attempt = 0
        while time.time() < deadline:
            attempt += 1
            info = drv.snapshot_probe(f"drink_cutin_probe_{attempt:02d}", classify=True,
                                      state="bar_tutorial_drink_event_cutin",
                                      note="waiting for framed event cut-in with Skip button")
            diff = _skip_button_region_diff(drv, Path(info["path_s"]))
            info["skip_button_region_diff"] = round(diff, 4)
            drv.ev("skip_button_check", attempt=attempt, file=info["file"], region_diff=round(diff, 4))
            if diff <= 0.10:
                cutin = info
                break
            drv.click(480, 480, 1600)
            time.sleep(1.0)
        if cutin is None:
            diag = drv.snapshot_probe("tutorial_drink_event_FAILED", classify=True,
                                      state="tutorial_drink_event_FAILED",
                                      note="framed event cut-in with Skip button not detected")
            drv.ev("stage_failed", stage="tutorial_drink_event", expected="framed event cut-in",
                   actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"])
            drv.save_state()
            raise CtlError("tutorial drink event cut-in (Skip button) not reached")
        drv.complete_stage("tutorial_drink_event", None, cutin, cutin["score"], "newgame_intro",
                           "bar_tutorial_drink_event",
                           "framed tutorial drink event cut-in with Skip button (815,441)",
                           None, extras={"skip_button_region_diff": cutin["skip_button_region_diff"]})
    if not drv.done("event_skip_dialog"):
        drv.click(815, 441, 2500)
        # confirm dialog appears during the dark transition; poll the golden ref
        info = drv.wait_match(REF_STORY_SKIPPED, timeout_s=30.0, interval_s=2.0, threshold=0.10,
                              tag_prefix="ev2_skip_probe", state="event_skip_confirm_dialog")
        if info is None:
            drv.click(815, 441, 2500)
            info = drv.wait_match(REF_STORY_SKIPPED, timeout_s=20.0, interval_s=2.0, threshold=0.10,
                                  tag_prefix="ev2_skip_probe", state="event_skip_confirm_dialog")
        if info is None:
            diag = drv.snapshot_probe("event_skip_dialog_FAILED", classify=True,
                                      state="event_skip_dialog_FAILED",
                                      note="expected golden 021_after_skip_story.png")
            drv.ev("stage_failed", stage="event_skip_dialog", expected=REF_STORY_SKIPPED,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"])
            drv.save_state()
            raise CtlError(f"event skip confirm dialog not reached (nearest={diag['nearest']} {diag['score']})")
        drv.complete_stage("event_skip_dialog", REF_STORY_SKIPPED, info, info["score"], "newgame_intro",
                           "skip_event_scenes_confirm_dialogue",
                           "Skip pressed on framed tutorial drink event -> 'Skip the event scenes?' "
                           "confirm dialog (YES 479,300 / NO 479,354)", True)
    if not drv.done("event_skip_yes"):
        drv.click(479, 300, 3000)
        drv.sleep(6000)  # transition + choice hands ('I refuse' left / 'Okay.' right)
        info = drv.snapshot_probe("ev2_skip_yes", classify=True, state="event_choice_hands",
                                  note="after confirm YES (479,300): framed event choice hands "
                                       "'I refuse' (110,447) / 'Okay.' (860,447)")
        drv.complete_stage("event_skip_yes", None, info, info["score"], "newgame_intro",
                           "skip_event_confirmed_choice_hands",
                           "clicked YES on skip-event-scenes confirm: framed choice hands I refuse / Okay",
                           None)
    if not drv.done("event_drink_choice_refused"):
        drv.click(110, 447, 2800)
        drv.sleep(2500)
        drv.stage_probe("event_drink_choice_refused", "newgame_intro", "tutorial_choice_refuse",
                        "after choosing 'I refuse' (110,447): left hand points up, event cut-in continues",
                        "ev_refuse")
    if not drv.done("bar_tutorial_popup"):
        for _ in range(6):
            drv.click(480, 480, 1600)
        drv.sleep(1500)
        drv.stage_probe("bar_tutorial_popup", "newgame_intro", "tutorial_rule_popup",
                        "after 6 story advance clicks: tutorial rule popup 'Russian Roulette: Drink to "
                        "Survive' with OK (479,363)", "ev_story_d1")
    if not drv.done("bar_round_idle"):
        drv.click(479, 363, 2200)
        info = drv.wait_match(REF_BAR_IDLE, timeout_s=40.0, interval_s=2.0, threshold=0.10,
                              tag_prefix="bar_idle_probe", state="bar_round_idle_turn1")
        if info is None:
            # one retry: the popup OK click can be swallowed while the overlay fades in
            drv.ev("bar_idle_retry_ok", note="bar idle not matched; clicking OK (479,363) again")
            drv.click(479, 363, 2200)
            info = drv.wait_match(REF_BAR_IDLE, timeout_s=30.0, interval_s=2.0, threshold=0.10,
                                  tag_prefix="bar_idle_probe", state="bar_round_idle_turn1")
        if info is None:
            diag = drv.snapshot_probe("bar_round_idle_FAILED", classify=True, state="bar_round_idle_FAILED",
                                      note="expected golden 057_bar_idle_1.png")
            drv.ev("stage_failed", stage="bar_round_idle", expected=REF_BAR_IDLE,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"])
            drv.save_state()
            raise CtlError(f"bar_round_idle not reached (nearest={diag['nearest']} {diag['score']})")
        drv.complete_stage("bar_round_idle", REF_BAR_IDLE, info, info["score"], "bar_round",
                           "bar_round1_turn1_idle",
                           "Level 1 Round 1 TURN 1 idle: bottles 5/1/1, score 100 vs 0/15, Change / View Hand / Lock In",
                           True)
        drv.sleep(2000)
        drv.stage_probe("bar_round_idle_followup", "bar_round", "bar_round1_turn1_idle_settled",
                        "bar round idle, 2 s later (same golden 057 layout, settled animation)",
                        "bar_idle_settled")


def stage_bar_flow(drv: Driver) -> None:
    """Bar round 1 idle -> deck/Change clicks -> tutorial popups -> Lock In -> drink choose (golden 086)."""
    if drv.done("drink_choose"):
        return
    steps = [
        # (stage, action, segment, state, note, tag)
        ("bar_viewhand_click1", ("click", 855, 265, 1800), "bar_round", "bar_round1_view_hand_button_click",
         "clicked View Hand (855,265) on Turn 1 bar idle", "bar_viewhand_p1"),
        ("bar_hand_area_click", ("click", 680, 323, 1800), "bar_round", "bar_round1_hand_area_click",
         "clicked hand/deck area (680,323)", "bar_deck_click"),
        ("bar_change_click", ("click", 110, 432, 1800), "bar_round", "bar_round1_change_click",
         "clicked Change (110,432)", "bar_change_click"),
        ("bar_enter_confirm", ("key", "ENTER", 100, 1800), "bar_round", "bar_round1_enter_confirm",
         "ENTER after Change click", "bar_enter1"),
        ("bar_panel_click", ("click", 480, 430, 1800), "bar_round", "bar_round1_panel_click",
         "clicked center panel (480,430)", "bar_clickpanel"),
        ("bar_change_interaction_1", ("key", "ENTER", 90, 1600), "bar_round", "bar_round1_change_interaction_1",
         "card-change interaction: score 90 (-10), Change cost 20, left hand raised", "bar_popup_e1"),
        ("bar_fam_this_one", ("key", "ENTER", 90, 1600), "bar_round", "bar_round1_fam_this_one",
         "Fam 'This one?' reaction during card-change interaction; score 90, Change 20", "bar_popup_e2"),
        ("bar_after_space", ("key", "SPACE", 90, 1600), "bar_round", "bar_round1_after_space",
         "SPACE during card-change interaction (dismiss/advance)", "bar_after_space"),
        ("bar_lockin_first", ("click", 860, 430, 2500), "bar_round", "bar_round1_lockin_first_click",
         "first Lock In click (860,430)", "bar_lockin1"),
        ("bar_lockin_highlight", ("sleep", 4000), "bar_round", "bar_round1_lockin_highlighted",
         "Lock In highlighted pink, score 70, Change 30, Fam 'This one?'", "bar_wait_state"),
        ("bar_lockin_confirm", ("click", 860, 430, 3000), "bar_round", "bar_round1_lockin_confirm_click",
         "second Lock In click: hand reaches for glass (transition to drink select)", "bar_lockin_try2"),
    ]
    for name, action, segment, state, note, tag in steps:
        if drv.done(name):
            continue
        kind = action[0]
        if kind == "click":
            drv.click(action[1], action[2], action[3])
        elif kind == "key":
            drv.key(action[1], action[2], action[3])
        elif kind == "sleep":
            drv.sleep(action[1])
        drv.stage_probe(name, segment, state, note, tag)
    if not drv.done("drink_choose"):
        drv.sleep(7000)
        info = drv.wait_match(REF_DRINK_CHOOSE, timeout_s=50.0, interval_s=2.0, threshold=0.10,
                              tag_prefix="drink_screen_probe", state="drink_select")
        if info is None:
            diag = drv.snapshot_probe("drink_choose_FAILED", classify=True, state="drink_choose_FAILED",
                                      note="expected golden 086_drink_choose_mid.png")
            drv.ev("stage_failed", stage="drink_choose", expected=REF_DRINK_CHOOSE,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"])
            drv.save_state()
            raise CtlError(f"drink_choose not reached (nearest={diag['nearest']} {diag['score']})")
        drv.complete_stage("drink_choose", REF_DRINK_CHOOSE, info, info["score"], "bar_round",
                           "drink_select_three_glasses",
                           "Drink selection: 3 glasses with ? marks, Choose button, View Status, FEMME 0/6 vs YOU 0/15",
                           True)


def stage_drink_flow(drv: Driver) -> None:
    """Drink choose -> View Status/close-up -> choose middle glass -> confirm -> drink ->
    Turn 2 View Hand (golden 094) -> Back to turn 2 board."""
    if drv.done("turn2_view_hand_back"):
        return
    if not drv.done("drink_view_status"):
        drv.click(872, 307, 1800)
        drv.stage_probe("drink_view_status", "bar_round", "drink_select_view_status_click",
                        "View Status button highlighted on drink selection screen", "drink_viewstatus")
    if not drv.done("drink_click_middle_glass"):
        drv.click(872, 307, 1500)
        drv.click(480, 365, 1600)
        drv.stage_probe("drink_click_middle_glass", "bar_round", "drink_select_middle_glass_clicked",
                        "clicked middle glass (480,365) on drink selection", "drink_click_middle")
    if not drv.done("drink_zoom_settled"):
        drv.sleep(2000)
        drv.stage_probe("drink_zoom_settled", "bar_round", "drink_select_middle_zoom",
                        "drink selection close-up: middle glass zoomed, remaining glasses ?, Back button",
                        "drink_zoom_settled")
    if not drv.done("drink_back_to_choose"):
        drv.click(806, 494, 1800)
        drv.stage_probe("drink_back_to_choose", "bar_round", "drink_select_back_to_choose",
                        "Back from glass close-up to drink choose screen", "drink_back_choose")
    if not drv.done("drink_glass_selected"):
        drv.click(480, 285, 2500)
        drv.stage_probe("drink_glass_selected", "bar_round", "drink_select_glass_selected",
                        "middle glass selected (480,285); ? highlighted pink", "drink_chosen")
    if not drv.done("drink_selected_glass"):
        drv.click(480, 360, 1400)
        drv.click(480, 479, 2800)
        drv.stage_probe("drink_selected_glass", "bar_round", "drink_confirm_glass_lifted",
                        "after Choose (480,479): hand lifts chosen glass, remaining two glasses, middle ? pink",
                        "drink_confirm")
        drv.sleep(8000)
        drv.stage_probe("after_drink_1", "bar_round", "after_drink_1",
                        "drink cut-in / result sequence frame 1", "after_drink_1")
        drv.sleep(8000)
        drv.stage_probe("after_drink_2", "bar_round", "after_drink_2",
                        "drink cut-in / result sequence frame 2", "after_drink_2")
        drv.sleep(10000)
        drv.stage_probe("after_drink_3", "bar_round", "after_drink_3",
                        "drink cut-in / result sequence frame 3", "after_drink_3")
    if not drv.done("turn2_view_hand"):
        drv.click(860, 265, 1800)
        info = drv.wait_match(REF_TURN2_VIEWHAND, timeout_s=25.0, interval_s=2.0, threshold=0.10,
                              tag_prefix="turn2_viewhand_probe", state="turn2_view_hand_overlay")
        if info is None:
            # Run-to-run variant: same Turn 2 View Hand overlay layout, but the
            # dealt skill card / drink score can differ from p02 golden 094
            # (observed on a17 run1 and run2: face-up card 'Drunken Deception -
            # Check Lv. 1' text panel, board FEMME 2/6 vs YOU 2/15; b4 ~0.40
            # against 094, while every non-View-Hand screen scores >= 0.52).
            diag = drv.snapshot_probe("turn2_viewhand_variant", classify=True,
                                      state="turn2_view_hand_overlay_variant",
                                      note="expected golden 094_turn2_viewhand.png")
            if diag["nearest"] == REF_TURN2_VIEWHAND and diag["score"] <= 0.50:
                drv.ev("viewhand_variant_accepted", nearest=diag["nearest"], score=diag["score"],
                       file=diag["file"], top5=diag["top5"])
                drv.complete_stage("turn2_view_hand", None, diag, diag["score"], "bar_round",
                                   "turn2_view_hand_overlay_variant",
                                   "Turn 2 View Hand overlay (run variant, not a golden anchor): "
                                   "face-up skill card 'Drunken Deception - Check Lv. 1' panel, Back "
                                   "button, board FEMME 2/6 vs YOU 2/15; nearest golden "
                                   f"094_turn2_viewhand.png at b4={diag['score']} > 0.10 because the "
                                   "dealt card and drink score differ from p02", None)
                info = diag
            else:
                drv.ev("stage_failed", stage="turn2_view_hand", expected=REF_TURN2_VIEWHAND,
                       actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"])
                drv.save_state()
                raise CtlError(f"turn2_view_hand not reached (nearest={diag['nearest']} {diag['score']})")
        if info.get("expected") == REF_TURN2_VIEWHAND and info.get("match"):
            drv.complete_stage("turn2_view_hand", REF_TURN2_VIEWHAND, info, info["score"], "bar_round",
                               "turn2_view_hand_overlay",
                               "Turn 2 View Hand overlay (golden 094): revealed skill card art at "
                               "bottom, Back button, FEMME 1/6 vs YOU 1/15", True)
        drv.sleep(2000)
        drv.stage_probe("turn2_view_hand_settled", "bar_round", "turn2_view_hand_overlay",
                        "Turn 2 View Hand overlay, 2 s later", "turn2_viewhand_b")
    if not drv.done("turn2_view_hand_back"):
        drv.click(812, 449, 1800)
        drv.stage_probe("turn2_view_hand_back", "bar_round", "turn2_bar_after_viewhand_back",
                        "Back from Turn 2 View Hand to turn 2 bar screen", "turn2_after_back")


# -- extension stages (agent-17: post-Turn-2 continuation) ------------------
_BAR_LIKE_REFS = {"058_bar_viewhand.png", "057_bar_idle_1.png"}


def _ext_wait(drv: Driver, name: str, ref: str, timeout_s: float, threshold: float,
              tag_prefix: str, state: str, segment: str, note: str,
              interval_s: float = 2.0) -> dict:
    info = drv.wait_match(ref, timeout_s=timeout_s, interval_s=interval_s, threshold=threshold,
                          tag_prefix=tag_prefix, state=state)
    if info is None:
        diag = drv.snapshot_probe(f"{name}_FAILED", classify=True, state=f"{state}_FAILED",
                                  note=f"expected golden {ref}")
        drv.ev("stage_failed", stage=name, expected=ref, threshold=threshold,
               actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"],
               diag_file=diag["file"])
        drv.save_state()
        raise CtlError(f"stage {name} did not reach {ref} (nearest={diag['nearest']} {diag['score']})")
    drv.complete_stage(name, ref, info, info["score"], segment, state, note, True)
    return info


def _ext_click_until(drv: Driver, stage: str, ref: str, x: int, y: int, max_clicks: int,
                     wait_ms: int, threshold: float, tag_prefix: str, state: str,
                     segment: str, note: str, interval_s: float = 1.2) -> dict:
    """Click (x,y) until the live frame matches ``ref``.

    Used for advance chains whose page count depends on WARP animation pacing
    (p02 golden used 12 identical clicks for the puke chain and 5 for the
    search bar drink result); every click is followed by a classified probe so
    the chain stops on the exact golden screen."""
    info = None
    for i in range(1, max_clicks + 1):
        drv.click(x, y, wait_ms)
        p = drv.snapshot_probe(f"{tag_prefix}_{i:02d}", classify=True, state=state,
                               note=f"{tag_prefix} click {i} at ({x},{y})")
        if p["nearest"] == ref and p["score"] <= threshold:
            info = p
            drv.ev("click_until_matched", stage=stage, clicks=i, file=p["file"],
                   score=p["score"], ref=ref)
            break
        time.sleep(interval_s)
    if info is None:
        diag = drv.snapshot_probe(f"{stage}_FAILED", classify=True, state=f"{state}_FAILED",
                                  note=f"expected golden {ref} after {max_clicks} clicks")
        drv.ev("stage_failed", stage=stage, expected=ref, threshold=threshold,
               actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"],
               diag_file=diag["file"])
        drv.save_state()
        raise CtlError(f"stage {stage} did not reach {ref} after {max_clicks} clicks "
                       f"(nearest={diag['nearest']} {diag['score']})")
    drv.complete_stage(stage, ref, info, info["score"], segment, state, note, True)
    return info


def stage_extend_flow(drv: Driver) -> None:
    """Turn 2 Lock In -> Pick-a-Shot -> drink -> puke/bust -> LEVEL result
    (121) -> in-game pause (127) -> settings (129) -> return-to-title confirm
    (137) -> title w/ Continue (139) -> Continue load (142) -> Drunken
    Deception card (144) -> search explore (149) -> Fam talk (152/157) ->
    search bar choose (162).

    Inputs follow the p02 golden SendInput stream; every golden anchor is gated
    by a 4x4 block-luma signature match before the next step runs.  Waits are
    state-driven (wait_match / wait_until) rather than replaying the long p02
    human pauses, so the flow finishes in minutes instead of an hour.  Every
    stage is resumable via driver_state.json (drv.done)."""
    # -- 1. Turn 2 board -> Lock In -> Pick a Shot screen --------------------
    if not drv.done("turn2_pick_a_shot"):
        drv.sleep(1500)
        drv.click(860, 430, 2500)
        # The turn 2 board still classifies as bar_viewhand (~0.26) right after
        # the click; the Pick-a-Shot screen is far from every curated bar ref
        # (run1: nearest 006/144, score ~0.54).  Require two consecutive
        # non-bar probes so we do not click on a fade frame.
        def pick_like(p):
            return p.get("score", 0.0) >= 0.40 and p.get("nearest") not in _BAR_LIKE_REFS
        pick = None
        streak = 0
        deadline = time.time() + 100.0
        attempt = 0
        while time.time() < deadline:
            attempt += 1
            p = drv.snapshot_probe(f"turn2_pick_wait_{attempt:02d}", classify=True,
                                   state="turn2_pick_a_shot_transition",
                                   note="waiting for Pick a Shot screen")
            if pick_like(p):
                streak += 1
                if streak >= 2:
                    pick = p
                    break
            else:
                streak = 0
            time.sleep(2.5)
        if pick is None:
            diag = drv.snapshot_probe("turn2_pick_a_shot_FAILED", classify=True,
                                      state="turn2_pick_a_shot_FAILED",
                                      note="Lock In did not reach the Pick a Shot screen")
            drv.ev("stage_failed", stage="turn2_pick_a_shot", expected="pick_a_shot_screen",
                   actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"])
            drv.save_state()
            raise CtlError(f"Pick a Shot screen not reached (nearest={diag['nearest']} {diag['score']})")
        drv.sleep(3000)  # let the "I'll let you play any way you like." line finish typing
        drv.complete_stage("turn2_lockin_click", None, pick, pick["score"], "bar_round",
                           "turn2_pick_a_shot_transition",
                           "Turn 2 Lock In click (860,430) -> Pick a Shot transition frame (non-bar sig)",
                           None)
        drv.stage_probe("turn2_pick_a_shot", "bar_round", "turn2_pick_a_shot_screen",
                        "Turn 2 'Pick a Shot!' screen: three ? glasses, Drunken Deception card in "
                        "hand, View Status, Pick a Shot button, FEMME 3/6 vs YOU 1/15",
                        "turn2_pick_shot")
        drv.sleep(1500)
        drv.stage_probe("turn2_pick_a_shot_settled", "bar_round", "turn2_pick_a_shot_screen",
                        "Turn 2 'Pick a Shot!' screen, 1.5 s later", "turn2_pick_shot_b")
    # -- 2. Pick first glass -> confirm -> chosen glass -> OK ---------------
    if not drv.done("turn2_glass_select"):
        drv.click(480, 245, 1500)
        drv.stage_probe("turn2_glass_select", "bar_round", "turn2_glass_select",
                        "Turn 2 Pick-a-Shot: clicked first '?' glass (480,245)", "turn2_glass_select")
        drv.sleep(1200)
        drv.stage_probe("turn2_glass_select_settled", "bar_round", "turn2_glass_select",
                        "Turn 2 Pick-a-Shot first glass selected, 1.2 s later", "turn2_glass_select_b")
    if not drv.done("turn2_glass_picked"):
        drv.click(865, 415, 2500)
        drv.stage_probe("turn2_glass_picked", "bar_round", "turn2_glass_picked",
                        "Turn 2 Pick-a-Shot: confirmed shot (865,415)", "turn2_glass_picked")
        drv.sleep(2500)
        drv.stage_probe("turn2_glass_picked_settled", "bar_round", "turn2_glass_picked",
                        "after Pick a Shot confirm (865,415), 2.5 s later", "turn2_glass_picked_b")
    if not drv.done("turn2_glass_drink"):
        drv.click(480, 355, 1200)
        drv.stage_probe("turn2_glass_drink", "bar_round", "turn2_glass_drink",
                        "Turn 2: clicked chosen glass (480,355)", "turn2_glass_drink")
    if not drv.done("turn2_drink_ok"):
        drv.click(480, 479, 3000)
        drv.stage_probe("turn2_drink_ok", "bar_round", "turn2_drink_ok",
                        "Turn 2: OK on drink confirm (480,479) -> drink cut-in", "turn2_drink_ok")
    # -- 3. Drink cut-in -> puke/bust dialogue (107) --------------------------
    if not drv.done("puke_wait"):
        _ext_wait(drv, "puke_wait", REF_PUKE_WAIT1, 200.0, 0.12,
                  "puke_probe", "puke_wait1", "puke_result",
                  "puke/bust dialogue 'Nngh... No... I can't... I'm...' score 84, FEMME 2/6 vs "
                  "YOU 6/15 (golden 107_puke_wait1)", interval_s=2.5)
    # -- 4. Puke dialogue click chain -> after_fade tutorial dialog (118) ----
    if not drv.done("after_fade"):
        _ext_click_until(drv, "after_fade", REF_AFTER_FADE, 480, 430, 40, 2000, 0.10,
                         "puke_advance", "puke_dialogue_advance", "puke_result",
                         "post-round LEVEL tutorial dialog: 'The Intoxication you build up from "
                         "drinking is your experience...' OK/LEVEL (golden 118_after_fade)",
                         interval_s=1.0)
    # -- 5. LEVEL tutorial OK -> result screen (121) --------------------------
    if not drv.done("after_level_ok"):
        drv.click(479, 361, 2000)
        _ext_wait(drv, "after_level_ok", REF_LEVEL_RESULT, 45.0, 0.10,
                  "level_ok_probe", "after_level_ok2", "puke_result",
                  "LEVEL result screen: LEVEL 1/20, 6/30, Max Intoxication 15, Starting Hand "
                  "Size 00, Max Hand Size 02, Lives 00, OK (golden 121_after_level_ok2)")
    # -- 6. LEVEL result OK -> bar -> ESC -> pause menu (127) -> settings (129)
    if not drv.done("level_result_confirm"):
        drv.click(479, 367, 2500)
        drv.sleep(6000)
        drv.stage_probe("level_result_confirm", "pause_settings", "bar_after_level_result",
                        "clicked OK on LEVEL result screen (479,367) -> back to bar autosave",
                        "level_result_ok")
    if not drv.done("ingame_pause_menu"):
        drv.sleep(5000)
        drv.key("ESC", 90, 1500)
        _ext_wait(drv, "ingame_pause_menu", REF_INGAME_PAUSE, 70.0, 0.10,
                  "pause_probe", "ingame_pause_menu", "pause_settings",
                  "in-game pause menu: Drunken Deception / Settings / Title Screen / Quit Game, "
                  "stats 84, 6/30, LEVEL 1, Level 1 Round 2 (golden 127_ingame_pause4)",
                  interval_s=2.5)
    if not drv.done("ingame_settings"):
        drv.sleep(2000)
        drv.click(640, 263, 2200)
        _ext_wait(drv, "ingame_settings", REF_INGAME_SETTINGS, 40.0, 0.10,
                  "ingsettings_probe", "ingame_settings_general", "pause_settings",
                  "in-game Settings: General Settings tab (golden 129_ingame_settings2)")
    # -- 7. Settings tabs -> Back -> pause Back -> ESC -> Title Screen (137)
    if not drv.done("ingame_settings_sound"):
        drv.click(480, 155, 1800)
        drv.sleep(1200)
        drv.stage_probe("ingame_settings_sound", "pause_settings", "ingame_settings_sound",
                        "in-game Settings: Sound Settings tab (480,155)", "ingsettings_sound")
    if not drv.done("ingame_settings_language"):
        drv.click(750, 155, 1800)
        drv.sleep(1200)
        drv.stage_probe("ingame_settings_language", "pause_settings", "ingame_settings_language",
                        "in-game Settings: Language Settings tab (750,155)", "ingsettings_lang")
    if not drv.done("ingame_settings_back"):
        drv.click(810, 450, 1800)
        drv.sleep(1200)
        drv.stage_probe("ingame_settings_back", "pause_settings", "settings_back_to_pause",
                        "Back from in-game Settings (810,450) -> pause menu", "settings_back_pause")
    if not drv.done("to_title_dialog"):
        drv.sleep(2000)
        drv.click(810, 450, 2500)
        drv.stage_probe("to_title_dialog_click1", "pause_settings", "pause_back_to_game",
                        "clicked pause menu Back (810,450) -> back to game", "pause_after_back")
        drv.sleep(4000)
        drv.key("ESC", 90, 3000)
        # wait until the pause menu is back on screen before clicking Title Screen
        info = drv.wait_match(REF_INGAME_PAUSE, timeout_s=35.0, interval_s=2.0, threshold=0.12,
                              tag_prefix="pause2_probe", state="pause_for_title")
        if info is None:
            drv.stage_probe("pause2_retry_esc", "pause_settings", "pause_for_title",
                            "pause menu not matched after ESC; sending one more ESC", "pause2_retry")
            drv.key("ESC", 90, 3000)
        drv.click(640, 322, 3000)
        _ext_wait(drv, "to_title_dialog", REF_TO_TITLE_DLG, 45.0, 0.10,
                  "totitle_probe", "return_to_title_confirm_dialog", "pause_settings",
                  "Return to Title confirmation dialog: 'Return to the title screen? The current "
                  "round will not be saved.' YES/NO (golden 137_to_title_dlg_b)")
    # -- 8. YES -> title w/ Continue enabled (139) -> Continue load (142) -----
    if not drv.done("title_after_save"):
        drv.click(479, 300, 4000)
        _ext_wait(drv, "title_after_save", REF_TITLE_AFTER_SAVE, 75.0, 0.10,
                  "title_save_probe", "title_continue_enabled", "save_load",
                  "Title screen after autosave: Continue enabled (magenta), Delete Save Data "
                  "enabled (golden 139_title_after_save_b)", interval_s=2.5)
    if not drv.done("continue_load_bar"):
        drv.click(479, 356, 3000)
        _ext_wait(drv, "continue_load_bar", REF_CONTINUE_LOAD3, 120.0, 0.12,
                  "continue_probe", "continue_load_bar", "save_load",
                  "Continue load -> loaded save: back in the bar, banner Level 1 Round 2 "
                  "(golden 142_continue_load3)", interval_s=2.5)
    # -- 9. ESC -> pause -> Drunken Deception collection (144) -> Back -------
    if not drv.done("deception_card"):
        drv.sleep(12000)
        drv.key("ESC", 90, 3200)
        # wait for the pause menu (same stats as 127) before clicking the top button
        p = drv.wait_match(REF_INGAME_PAUSE, timeout_s=30.0, interval_s=2.0, threshold=0.15,
                           tag_prefix="search_pause_probe", state="search_pause_before_deception")
        if p is None:
            diag = drv.snapshot_probe("search_pause_before_deception", classify=True,
                                      state="search_pause_before_deception",
                                      note="pause menu probe after Continue load + ESC")
            drv.ev("pause_probe_miss", nearest=diag["nearest"], score=diag["score"])
        else:
            drv.stage_probe("deception_card_pause", "search_mode", "search_pause_before_deception",
                            "ESC paused after Continue load at bar start", "search_pause")
        drv.click(640, 205, 2500)
        _ext_wait(drv, "deception_card", REF_DECEPTION, 45.0, 0.10,
                  "deception_probe", "drunken_deception_card_view", "save_load",
                  "Drunken Deception collection screen (from pause menu): 3 revealed skill cards + "
                  "face-down cards, Back (golden 144_deception_click_b)")
    # -- 10. Search mode: Back -> W walk -> ESC -> W -> W -> explore (149) ----
    if not drv.done("search_explore"):
        drv.click(810, 450, 2500)
        drv.stage_probe("search_after_deception_back", "search_mode", "after_deception_back",
                        "Back from Deception card view (810,450)", "after_deception_back")
        drv.sleep(1500)
        drv.hold("W", 1500, sleep_ms=300)
        drv.stage_probe("search_explore_w1", "search_mode", "explore_w1",
                        "hold W 1500 ms (first walk)", "explore_w1")
        drv.key("ESC", 90, 3000)
        drv.stage_probe("search_resumed_esc", "search_mode", "resumed_after_esc",
                        "ESC to resume search mode exploration", "resumed_after_esc")
        drv.hold("W", 2200, sleep_ms=300)
        drv.stage_probe("search_explore_w2", "search_mode", "explore_w2",
                        "hold W 2200 ms (second walk)", "explore_w2")
        drv.hold("W", 2200, sleep_ms=300)
        info = drv.wait_match(REF_EXPLORE_W3, timeout_s=30.0, interval_s=2.0, threshold=0.12,
                              tag_prefix="explore_probe", state="search_bar_explore_talk_prompt")
        if info is None:
            for extra in range(1, 5):
                drv.ev("extra_walk", stage="search_explore", attempt=extra, key="W", ms=2200)
                drv.hold("W", 2200, sleep_ms=400)
                info = drv.wait_match(REF_EXPLORE_W3, timeout_s=10.0, interval_s=2.0,
                                      threshold=0.12, tag_prefix="explore_probe",
                                      state="search_bar_explore_talk_prompt")
                if info is not None:
                    break
        if info is None:
            diag = drv.snapshot_probe("search_explore_FAILED", classify=True,
                                      state="search_explore_FAILED",
                                      note="expected golden 149_explore_w3.png")
            drv.ev("stage_failed", stage="search_explore", expected=REF_EXPLORE_W3,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"])
            drv.save_state()
            raise CtlError(f"search_explore not reached (nearest={diag['nearest']} {diag['score']})")
        drv.complete_stage("search_explore", REF_EXPLORE_W3, info, info["score"], "search_mode",
                           "search_bar_explore_talk_prompt",
                           "Search mode exploration: first-person walk to Fam Soule, prompt [E] Talk "
                           "(golden 149_explore_w3)", True)
    # -- 11. E -> Fam talk dialogue (152) -> 4 clicks -> One Drink One Chat (157)
    if not drv.done("search_talk_dialog"):
        drv.key("E", 90, 2000)
        _ext_wait(drv, "search_talk_dialog", REF_SEARCH_TALK_D1, 75.0, 0.10,
                  "talk_probe", "search_fam_talk_dialog", "search_mode",
                  "Fam Soule talk dialogue after pressing E: 'Hurry, let's do it. Hearts racing, "
                  "he...' (golden 152_search_talk_d1)", interval_s=2.5)
    if not drv.done("search_talk_page4"):
        # Verified on a17 run2 (trace shots 125-133 + 141-143/159-161): after the
        # talk dialogue reaches the Normal-mode choice popup (3 options when the
        # drink is unused: Challenge Femme / Continue Exploring / One Drink, One
        # Chat), clicking the bottom option (480,300) = "One Drink, One Chat"
        # enters CS_Search_BarDrink.  When BarDrinkUsed() is already true the
        # popup drops to 2 options (Challenge Femme / Continue Exploring at
        # y=246/292, shots 143 and 161) and the same (480,300) click just picks
        # Continue Exploring -> no golden 157 possible in that save.
        info = None
        for attempt in range(1, 4):
            drv.click(480, 300, 2200)
            info = drv.wait_match(REF_SEARCH_TALK_C4, timeout_s=12.0, interval_s=2.0,
                                  threshold=0.10, tag_prefix="talk4_probe",
                                  state="search_fam_talk_dialog_page4")
            if info is not None:
                break
        if info is None:
            # Do NOT click again: on a save where the One Drink, One Chat branch
            # was already consumed the 2-option popup swallows (480,300) and
            # maps to Continue Exploring; extra clicks would just end the talk.
            diag = drv.snapshot_probe("search_talk_page4_FAILED", classify=True,
                                      state="search_talk_page4_FAILED",
                                      note="expected golden 157_search_talk_c4.png (requires a save "
                                           "with BarDrinkUsed()==false so the talk popup offers "
                                           "the 3rd option One Drink, One Chat)")
            drv.ev("stage_failed", stage="search_talk_page4", expected=REF_SEARCH_TALK_C4,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"])
            drv.save_state()
            raise CtlError(f"search_talk_page4 not reached (nearest={diag['nearest']} {diag['score']})")
        drv.complete_stage("search_talk_page4", REF_SEARCH_TALK_C4, info, info["score"], "search_mode",
                           "search_fam_talk_dialog_page4",
                           "Search mode bar drink (One Drink, One Chat): Fam holds a glass, second "
                           "glass marked ?, Choose button (golden 157_search_talk_c4)", True)
    # -- 12. Choose sequence -> "That's the stuff!" result (162) --------------
    if not drv.done("search_bar_choose"):
        drv.click(479, 476, 2200)
        drv.stage_probe("search_bar_choose_1", "search_mode", "search_bar_choose_1",
                        "One Drink One Chat: click Choose (479,476)", "search_choose_1")
        drv.click(479, 380, 2000)
        drv.stage_probe("search_bar_choose_2", "search_mode", "search_bar_choose_2",
                        "One Drink One Chat: click glass/option (479,380)", "search_choose_2")
        drv.click(479, 476, 2500)
        drv.stage_probe("search_bar_choose_3", "search_mode", "search_bar_choose_3",
                        "One Drink One Chat: click Choose (479,476) #2", "search_choose_3")
        _ext_click_until(drv, "search_bar_choose", REF_SEARCH_BAR_CHOOSE5, 479, 476, 12, 2500,
                         0.10, "search_choose_wait", "search_bar_choose_screen", "search_mode",
                         "Search mode bar drink result: 'That's the stuff!' and scoreboard FEMME 0 "
                         "vs YOU 0 with crossed-out drink icon (golden 162_search_bar_choose5)",
                         interval_s=1.5)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent-51 p49 state-checked fresh-launch replay driver")
    ap.add_argument("--out", required=True, help="raw capture output directory of the interactive agent")
    ap.add_argument("--ctl", required=True, help="control directory of the interactive agent")
    ap.add_argument("--golden", default=str(DEFAULT_GOLDEN))
    ap.add_argument("--refs", default=str(DEFAULT_REFS_DIR))
    ap.add_argument("--run-in-session", default=str(RUN_IN_SESSION))
    ap.add_argument("--launch", action="store_true", help="launch the interactive agent first")
    ap.add_argument("--task-name", default="DG_A51_P49")
    ap.add_argument("--only", default="", help="comma separated stage names to run (default: all)")
    ap.add_argument("--skip-boot", action="store_true", help="skip boot stages (already past them)")
    ap.add_argument("--assume-stage", default="",
                    help="comma separated anchor stage names already on screen: probe + match + record "
                         "without replaying their inputs (attach/resume on a live session)")
    ap.add_argument("--stop-after", default="", help="stop cleanly after this stage name")
    a = ap.parse_args(argv)

    out_dir = Path(a.out).resolve()
    ctl_dir = Path(a.ctl).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ctl_dir.mkdir(parents=True, exist_ok=True)
    drv = Driver(out_dir, ctl_dir, Path(a.refs), Path(a.golden))
    only = {s.strip() for s in a.only.split(",") if s.strip()}

    ready = ensure_launched(drv, a, out_dir, ctl_dir) if a.launch else load_ready(ctl_dir)
    if ready is None:
        ready = {"status": "unknown", "t0": time.time()}
    drv.ev("driver_start", out=str(out_dir), ctl=str(ctl_dir), golden=str(a.golden),
           golden_sha256=drv.golden_sha, ready=ready, launch=a.launch, only=sorted(only),
           task_name=a.task_name)

    def wanted(name: str) -> bool:
        return (not only) or (name in only)

    anchor_names = {s[0] for s in ANCHOR_STAGES}
    tutorial_names = {"bar_dialogue_advance", "tutorial_drink_event", "event_skip_dialog",
                      "event_skip_yes", "event_drink_choice_refused", "bar_tutorial_popup",
                      "bar_round_idle"}
    bar_names = {"bar_viewhand", "bar_tutorial_popup", "bar_lockin_ready", "drink_choose"}
    drink_names = {"drink_view_status", "drink_back", "drink_selected_glass", "turn2_view_hand",
                   "turn2_view_hand_back", "turn2_lockin_1"}

    def flow_wanted(names: set[str]) -> bool:
        return (not only) or bool(names & only)

    try:
        if not a.skip_boot and flow_wanted({"boot_black", "language_select", "boot_video_and_title"}):
            if wanted("boot_black") and a.launch:
                stage_boot_black(drv, a, ready)
            if wanted("language_select"):
                stage_language_select(drv, a, ready)
            if wanted("boot_video_and_title"):
                stage_video_title(drv, a, ready)
        assume = {s.strip() for s in a.assume_stage.split(",") if s.strip()}
        if assume:
            specs = {s[0]: s for s in ANCHOR_STAGES}
            extra_specs = {
                "bar_round_idle": ("bar_round_idle", "", REF_BAR_IDLE, "bar_round",
                                   "bar_round1_turn1_idle", 0.10, False, 20.0),
                "drink_choose": ("drink_choose", "", REF_DRINK_CHOOSE, "bar_round",
                                 "drink_select_three_glasses", 0.10, False, 20.0),
            }
            specs.update(extra_specs)
            for name in assume:
                if name not in specs:
                    raise CtlError(f"--assume-stage unknown stage {name}")
                (aname, gold_tag, ref, segment, state, threshold, retry_last, timeout_s) = specs[name]
                info = drv.wait_match(ref, timeout_s=12.0, interval_s=1.5, threshold=threshold,
                                      tag_prefix=f"{name}_assume", state=state)
                if info is None:
                    diag = drv.snapshot_probe(f"{name}_assume_FAILED", classify=True,
                                              state=f"{state}_FAILED",
                                              note=f"expected {ref} for assumed stage {name}")
                    drv.ev("stage_failed", stage=name, expected=ref, threshold=threshold,
                           actual_nearest=diag["nearest"], actual_score=diag["score"], top5=diag["top5"])
                    drv.save_state()
                    raise CtlError(f"assumed stage {name} not on screen (nearest={diag['nearest']} {diag['score']})")
                drv.complete_stage(name, ref, info, info["score"], segment, state,
                                   f"{gold_tag} (assumed on live screen; inputs delivered before attach)",
                                   True)
        if flow_wanted(anchor_names):
            for spec in ANCHOR_STAGES:
                if spec[0] in assume:
                    continue
                if wanted(spec[0]):
                    stage_anchor(drv, spec)
        if flow_wanted(tutorial_names):
            stage_tutorial_flow(drv)
        if flow_wanted(bar_names):
            stage_bar_flow(drv)
        if flow_wanted(drink_names):
            stage_drink_flow(drv)
        extend_names = {"turn2_pick_a_shot", "turn2_glass_select", "turn2_glass_picked",
                        "turn2_glass_drink", "turn2_drink_ok", "puke_wait", "after_fade",
                        "after_level_ok", "level_result_confirm", "ingame_pause_menu",
                        "ingame_settings", "ingame_settings_sound", "ingame_settings_language",
                        "ingame_settings_back", "to_title_dialog", "title_after_save",
                        "continue_load_bar", "deception_card", "search_explore",
                        "search_talk_dialog", "search_talk_page4", "search_bar_choose",
                        "extend"}
        if (not only) or bool(extend_names & only):
            stage_extend_flow(drv)
        drv.ev("driver_done", status="ok", curated=len(drv.state["curated"]),
               stages=len(drv.state["stages"]))
        return 0
    except CtlError as e:
        drv.ev("driver_done", status="error", error=str(e), curated=len(drv.state["curated"]),
               stages=len(drv.state["stages"]))
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
