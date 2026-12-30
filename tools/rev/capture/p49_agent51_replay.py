#!/usr/bin/env python3
"""Agent-51 (helper p49): state-checked fresh-launch replay driver for the
ORIGINAL shipping exe running under D3D11 WARP.

What it does
------------
Launches (optional, ``--launch``) ``dg_capture_interactive.py`` inside the
interactive console session of the RDP VM through ``run_in_session.ps1`` and
then drives the live game from this process through the p02 control protocol
(``<ctl>/command.json`` -> ``result_<id>.json``).

Two kinds of stages are used:

* **Golden-anchor stages** (boot -> title -> settings -> new game -> story
  skip -> Fam walk): the input script is the real input stream recorded in the
  p02 golden capture (``analysis/rev/captures/golden_manifest.json`` ->
  ``inputs_since_previous_curated``), replayed anchor by anchor.  After every
  anchor the driver takes a real BitBlt screenshot and classifies it against the
  32 committed golden reference PNGs (4x4 block luma signature, see
  ``docs/rev/capture.md``).  A stage only completes when the live frame matches
  the expected golden reference, so a dropped click or a slow WARP transition
  cannot silently desynchronise later stages.
* **State-checked scripted stages** (tutorial event -> bar round 1 -> drink
  selection -> turn 2 skill pick): the live-only UI transitions calibrated on
  this VM (p02 golden stream does not map 1:1 onto WARP timing there).  Every
  step is a real SendInput click/key/hold, every probe is a real screenshot
  classified against the golden bank; key anchors (bar round idle =
  ``057_bar_idle_1.png``, drink choose = ``086_drink_choose_mid.png``) are
  gated with ``wait_match`` and the session aborts loudly if they do not match.

Nothing here fabricates game state: every screenshot is taken by the p02 agent
from the live game window, every input is a real Win32 SendInput event, and the
driver only records what it observed (measured 4x4 signature scores, nearest
references, retries).

Runtime dependency (not duplicated on this helper branch)
---------------------------------------------------------
The p02 capture harness from branch ``agent-6/p02`` (commit
``cd65c4ac5955c0a4a741fbc042bd1a9d554f4f44``) must be present at the default
paths or passed explicitly:

* ``tools/rev/capture/dg_capture_interactive.py`` + ``run_in_session.ps1``
* ``analysis/rev/captures/golden_manifest.json`` + ``shots/*.png`` (32 refs)

Usage
-----
::

    python tools/rev/capture/p49_agent51_replay.py --launch ^
        --out C:\\dgps4-a51\\tools_tmp\\p49run_v2\\out ^
        --ctl C:\\dgps4-a51\\tools_tmp\\p49run_v2\\ctl

    # resume an interrupted run against the still-running interactive agent:
    python tools/rev/capture/p49_agent51_replay.py --out ... --ctl ...

Stdlib only (Python 3.10+).  The driver keeps its own event log
``<out>/driver_log.jsonl`` and state ``<out>/driver_state.json``.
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
        self.cid = int(state.read_text(encoding="utf-8").strip()) if state.exists() else 0

    def send(self, steps: list[dict], timeout: float | None = None) -> dict:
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

    def click(self, x: int, y: int, wait_ms: int = 1200, hover_ms: int = 700) -> dict:
        # Fresh-run calibration on a51: UMG on WARP can drop a click when the
        # cursor move and button down arrive within the same slow frame (the
        # button only shows hover, no activation).  Send an explicit move step
        # and let a frame pass before the click so the hit-test sees the cursor.
        r = self._send([
            {"op": "move", "x": int(x), "y": int(y), "wait_ms": int(hover_ms)},
            {"op": "click", "x": int(x), "y": int(y), "button": "left", "wait_ms": int(wait_ms)},
        ])
        self.ev("click", x=x, y=y, wait_ms=wait_ms, hover_ms=hover_ms, elapsed_ms=r.get("elapsed_ms"))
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
def stage_anchor(drv: Driver, spec, prev_ref: str | None = None) -> None:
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
    if info is None:
        # A single dropped first click leaves the UI on the previous anchor's
        # screen; the last-input retry below is then a no-op.  Diagnose: if the
        # live frame still matches the previous anchor, replay the whole golden
        # input sequence once (observed on a51 fresh run at settings_language ->
        # newgame_difficulty: Back click hovered the button without activating it).
        diag0 = drv.snapshot_probe(f"{name}_retry_diag", classify=True, state=f"{state}_retry_diag",
                                   note=f"diagnostic after {timeout_s}s without {ref}")
        if prev_ref and diag0["nearest"] == prev_ref and diag0["score"] <= 0.15:
            drv.ev("retry_full_inputs", stage=name, nearest=diag0["nearest"], score=diag0["score"])
            n2 = drv.replay_golden_inputs(gold_tag, extra_wait_ms=500)
            drv.ev("replayed_inputs_retry", stage=name, golden_tag=gold_tag, count=n2)
            info = drv.wait_match(ref, timeout_s=timeout_s, interval_s=2.0, threshold=threshold,
                                  tag_prefix=f"{name}_retry", state=state)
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
def stage_tutorial_flow(drv: Driver) -> None:
    """Fam-walk -> event skip/refuse -> bar tutorial round start -> bar idle (golden 057)."""
    if drv.done("bar_round_idle"):
        return
    if not drv.done("tutorial_drink_event"):
        drv.marker("event_scene", "after fam walk: Skip -> YES -> drink event cut-in")
        if not drv.done("event_skip_dialog"):
            drv.click(815, 441, 1800)
            drv.stage_probe("event_skip_dialog", "newgame_intro", "event_skip_confirm_dialog",
                            "Skip pressed on Fam Soule intro dialogue -> 'Skip the event scenes?' confirm",
                            "ev_skip_probe")
        if not drv.done("event_skip_yes"):
            drv.click(479, 300, 2600)
            drv.stage_probe("event_skip_yes", "newgame_intro", "event_skip_confirmed",
                            "clicked YES (479,300): event scenes skipped, transition to bar tutorial event",
                            "ev_skip_yes")
        # The drink cut-in plays ~70 s on WARP before the choice hands render.
        # On slow VMs it can stall on the preceding cut-in dialogue: if the
        # probe still looks like the Fam/quote dialogue, send two advance clicks
        # and re-probe (agent-21 observed this on a21).
        drv.sleep(76000)
        info = drv.snapshot_probe("ev_after_wait", classify=True, state="bar_tutorial_drink_event",
                                  note="bar tutorial drink event cut-in after Skip->YES: framed text + I refuse / Okay choice hands")
        if info["nearest"] in (REF_FAM_WALK, REF_STORY_SKIPPED, REF_STORY_QUOTE) and info["score"] < 0.20:
            drv.ev("tutorial_extra_advance", nearest=info["nearest"], score=info["score"])
            drv.click(480, 480, 1600)
            drv.click(480, 480, 1600)
            drv.sleep(1500)
            info = drv.snapshot_probe("ev_after_wait_b", classify=True, state="bar_tutorial_drink_event",
                                      note="bar tutorial drink event cut-in after 2 extra advance clicks")
        drv.complete_stage("tutorial_drink_event", None, info, info["score"], "newgame_intro",
                           "bar_tutorial_drink_event",
                           "bar tutorial drink event cut-in after Skip->YES: framed text + I refuse / Okay choice hands",
                           None)
    if not drv.done("event_drink_choice_refused"):
        drv.click(110, 447, 2800)
        drv.stage_probe("event_drink_choice_refused", "newgame_intro", "tutorial_choice_refuse",
                        "after choosing 'I refuse' (110,447): left hand points up, event cut-in continues",
                        "ev_refuse")
    if not drv.done("bar_tutorial_popup"):
        for _ in range(3):
            drv.click(480, 480, 1400)
        drv.stage_probe("bar_tutorial_popup", "newgame_intro", "tutorial_event_story_dialog",
                        "after 3 advance clicks: bar tutorial story dialogue before the round starts",
                        "ev_story_d1")
    if not drv.done("bar_round_idle"):
        drv.click(479, 363, 2200)
        info = drv.wait_match(REF_BAR_IDLE, timeout_s=25.0, interval_s=1.6, threshold=0.10,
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
    Turn 2 View Hand -> Turn 2 Pick a Shot screen."""
    if drv.done("turn2_pick_a_shot_settled"):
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
        drv.stage_probe("turn2_view_hand", "bar_round", "turn2_view_hand_overlay",
                        "Turn 2 View Hand overlay: face-up skill card 'Drunken Deception - Check Lv.1', "
                        "Back button, FEMME 3/6 vs YOU 1/15", "turn2_viewhand")
        drv.sleep(2000)
        drv.stage_probe("turn2_view_hand_settled", "bar_round", "turn2_view_hand_overlay",
                        "Turn 2 View Hand overlay, 2 s later", "turn2_viewhand_b")
        drv.click(812, 449, 1800)
        drv.stage_probe("turn2_view_hand_back", "bar_round", "turn2_bar_after_viewhand_back",
                        "Back from Turn 2 View Hand to turn 2 bar screen", "turn2_after_back")
    if not drv.done("turn2_lockin_click"):
        drv.click(860, 430, 2500)
        drv.stage_probe("turn2_lockin_click", "bar_round", "turn2_lockin_click",
                        "Turn 2 Lock In click (860,430) with revealed skill card", "turn2_lockin")
    if not drv.done("turn2_pick_a_shot_pre"):
        drv.sleep(8000)
        drv.stage_probe("turn2_pick_a_shot_pre", "bar_round", "turn2_pick_a_shot_transition",
                        "after Turn 2 Lock In: transition to skill card selection", "turn2_pick_pre")
    if not drv.done("turn2_pick_a_shot"):
        drv.sleep(4000)
        drv.stage_probe("turn2_pick_a_shot", "bar_round", "turn2_pick_a_shot_screen",
                        "Turn 2 'Pick a Shot!' skill screen: framed Drunken Deception card in hand, "
                        "3 glasses with ?, View Status, Pick a Shot button", "turn2_pick_shot")
    if not drv.done("turn2_pick_a_shot_settled"):
        drv.sleep(4000)
        drv.stage_probe("turn2_pick_a_shot_settled", "bar_round", "turn2_pick_a_shot_screen",
                        "Turn 2 'Pick a Shot!' skill screen, 4 s later", "turn2_pick_shot_b")


# -- extension stages (filled in from live calibration on the same session) --
def stage_extend_flow(drv: Driver) -> None:
    """Continuation beyond Turn 2 skill pick: implemented on the same session via
    ``p49_agent51_extend.py`` once calibrated; this driver stops cleanly at
    ``turn2_pick_a_shot_settled`` if no extension stages are recorded."""
    return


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
    tutorial_names = {"tutorial_drink_event", "event_drink_choice_refused", "bar_tutorial_popup", "bar_round_idle"}
    bar_names = {"bar_viewhand", "bar_tutorial_popup", "bar_lockin_ready", "drink_choose"}
    drink_names = {"drink_view_status", "drink_back", "drink_selected_glass", "turn2_view_hand", "turn2_pick_a_shot"}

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
        if flow_wanted(anchor_names):
            prev_ref = REF_TITLE
            for spec in ANCHOR_STAGES:
                if wanted(spec[0]):
                    stage_anchor(drv, spec, prev_ref=prev_ref)
                prev_ref = spec[2]
        if flow_wanted(tutorial_names):
            stage_tutorial_flow(drv)
        if flow_wanted(bar_names):
            stage_bar_flow(drv)
        if flow_wanted(drink_names):
            stage_drink_flow(drv)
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
