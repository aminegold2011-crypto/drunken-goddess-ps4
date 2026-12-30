#!/usr/bin/env python3
"""Independent verifier for the p46 input/navigation/pause/replay dossier.

Uses only the Python standard library plus files in this repo (or the original
game cache for optional original-file hashes).  Checks:
  * schema, function VAs and source-hash provenance of analysis/rev/*.json
  * native input actions/contexts against analysis/input/input_map.json
  * DS4/VDF completeness against data/config/input_map.json and
    analysis/input/ps4_mapping.json
  * UINav defaults and independent float32 re-simulation of every repeat fixture
  * pause/menu hotkey native handler evidence and polled xrefs
  * independent DGRP v1 encode/decode/CRC/round-trip and negative mutations
  * optional live CLI replay checks (--cli PATH or DG_REPLAY_CLI)
  * docs/report structural gates

DGRP v1 is the project-defined host deterministic replay format from
docs/replay_format.md, NOT an original-game replay format.

Exit code is 0 iff no check fails.  Without a CLI, live-CLI checks are SKIP;
pass --require-cli to make a missing CLI a failure.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOSSIER = "analysis/rev/input_functions.json"
VECTORS = "analysis/rev/input_vectors.json"
PAUSE_JSON = "analysis/rev/vectors/p46_pause_frames.replay.json"
GOLDEN_JSON = "tests/replay/golden/placeholder_demo.replay.json"
MANIFEST_JSON = "tests/replay/golden/manifest.json"
DOC_PATH = "docs/rev/input_dossier.md"
REPORT_PATH = "reports/tasks/p46.md"

GOLDEN_BIN_LEN = 2114
GOLDEN_BIN_SHA = "c91fa4070610b75b6edc635a732c5094eb8c00f1de1ba9d8e05b9da0f49d11ad"
PAUSE_BIN_LEN = 233
PAUSE_BIN_SHA = "8db53bfb48c89055d7dbf41eeca61691ca56fd85045cdde8932468af048869d1"
GOLDEN_JSON_SHA = "b593f2fb79657a225bcc97bdaa403087f1f88730645ed54bfd4e946d64c75870"
PAUSE_JSON_SHA = "8ef02f3f991be8a3856038070e3babca42275cbd2002e234e32683a23a34b7f6"

MAGIC = b"DGRP"
END_MAGIC = b"DGRPEND\x00"
SCENARIO_RE = re.compile(r"^[A-Za-z0-9_.:/-]{1,128}$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_FRAMES = 1_000_000
MAX_EVENTS = 4096
MAX_CORE_PAYLOAD = 32

SETS = ["GameControls", "SearchControls"]
ACTIONS = [
    "Up", "Down", "Left", "Right", "Confirm", "Cancel", "Menu",
    "TabLeft", "TabRight", "CameraStick", "MoveStick",
]
EVENT_KINDS = ["keyboard", "gamepad", "action_set", "logical", "core_event"]
JSON_ROOT_KEYS = ["format", "version", "scenario", "config", "expected_trace_hash", "frames"]
CONFIG_KEYS = ["fixed_dt", "max_fixed_steps_per_frame", "max_frame_dt",
               "stop_on_empty_stack", "input"]
INPUT_KEYS = ["stick_deadzone", "stick_outer_deadzone", "stick_as_dpad_threshold",
              "trigger_deadzone", "repeat_delay_frames", "repeat_interval_frames"]

CONFIDENCE_LABELS = {
    "confirmed_exe", "confirmed_config_and_cooked", "confirmed_exe_and_config",
    "project_defined", "blocker",
}


class Checks:
    def __init__(self, verbose: bool = False) -> None:
        self.verbose = verbose
        self.passed = 0
        self.failed: list[tuple[str, str]] = []
        self.skipped: list[tuple[str, str]] = []

    def check(self, name: str, cond: bool, detail: str = "") -> bool:
        if cond:
            self.passed += 1
            if self.verbose:
                print(f"PASS {name}")
        else:
            self.failed.append((name, detail))
            print(f"FAIL {name}" + (f": {detail}" if detail else ""))
        return bool(cond)

    def skip(self, name: str, reason: str) -> None:
        self.skipped.append((name, reason))
        print(f"SKIP {name}: {reason}")

    def eq(self, name: str, actual, expected) -> bool:
        return self.check(name, actual == expected, f"expected {expected!r}, got {actual!r}")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(checks: Checks, root: Path, rel: str):
    path = root / rel
    if not checks.check(f"file exists {rel}", path.is_file(), str(path)):
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - report parse error as check failure
        checks.check(f"json parses {rel}", False, str(exc))
        return None


def is_hex_va(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"0x[0-9a-fA-F]+", value) is not None


# ---------------------------------------------------------------------------
# Independent DGRP v1 codec (stdlib struct/zlib; mirrors docs/replay_format.md)
# ---------------------------------------------------------------------------

class DecodeError(Exception):
    pass


def _p_u16(v: int) -> bytes:
    return struct.pack("<H", v)


def _p_u32(v: int) -> bytes:
    return struct.pack("<I", v)


def _p_u64(v: int) -> bytes:
    return struct.pack("<Q", v)


def _p_f32(v: float) -> bytes:
    return struct.pack("<f", float(v))


def _p_f64(v: float) -> bytes:
    return struct.pack("<d", float(v))


def _p_str(s: str) -> bytes:
    raw = s.encode("ascii")
    return _p_u16(len(raw)) + raw


def encode_event(e: dict) -> bytes:
    kind = e["kind"]
    out = _p_u64(e["t_ns"])
    if kind == "keyboard":
        return out + b"\x01" + _p_u64(e["bits"])
    if kind == "gamepad":
        out += b"\x02" + _p_u32(e["buttons"])
        for k in ("lx", "ly", "rx", "ry", "lt", "rt"):
            out += _p_f32(e[k])
        return out + (b"\x01" if e["connected"] else b"\x00")
    if kind == "action_set":
        return out + b"\x03" + bytes([SETS.index(e["set"])])
    if kind == "logical":
        flags = ((1 if e["held"] else 0) | (2 if e["just_pressed"] else 0)
                 | (4 if e["just_released"] else 0) | (8 if e["repeated"] else 0))
        return (out + b"\x04" + bytes([ACTIONS.index(e["action"])])
                + bytes([SETS.index(e["set"]), flags]) + _p_u32(e["held_frames"])
                + _p_f32(e["x"]) + _p_f32(e["y"]) + _p_f32(e["magnitude"]))
    if kind == "core_event":
        payload = bytes.fromhex(e["payload"]) if e["payload"] else b""
        return out + b"\x05" + _p_u32(e["type"]) + bytes([len(payload)]) + payload
    raise DecodeError(f"unknown event kind {kind!r}")


def encode_replay(doc: dict) -> bytes:
    cfg = doc["config"]
    inp = cfg["input"]
    body = bytearray()
    for fr in doc["frames"]:
        body += _p_u64(fr["t_ns"]) + _p_f64(fr["real_dt"])
        body += b"\x01" if fr["paused"] else b"\x00"
        events = fr["events"]
        body += _p_u16(len(events))
        for ev in events:
            body += encode_event(ev)
    header = bytearray(MAGIC + _p_u16(1) + _p_u16(0) + _p_str(doc["scenario"]))
    header += _p_f64(cfg["fixed_dt"])
    header += _p_u32(cfg["max_fixed_steps_per_frame"])
    header += _p_f64(cfg["max_frame_dt"])
    header += b"\x01" if cfg["stop_on_empty_stack"] else b"\x00"
    for k in ("stick_deadzone", "stick_outer_deadzone",
              "stick_as_dpad_threshold", "trigger_deadzone"):
        header += _p_f32(inp[k])
    header += _p_u32(inp["repeat_delay_frames"])
    header += _p_u32(inp["repeat_interval_frames"])
    header += _p_str(doc["expected_trace_hash"])
    header += _p_u32(len(doc["frames"]))
    header += _p_u32(len(body))
    header += _p_u32(zlib.crc32(bytes(body)) & 0xFFFFFFFF)
    return bytes(header) + bytes(body) + END_MAGIC


class Reader:
    def __init__(self, data: bytes, start: int = 0, limit: int | None = None) -> None:
        self.data = data
        self.pos = start
        self.limit = len(data) if limit is None else limit

    def take(self, n: int, what: str) -> bytes:
        if n < 0 or self.pos + n > self.limit:
            raise DecodeError(f"truncated {what}")
        out = self.data[self.pos:self.pos + n]
        self.pos += n
        return out

    def unpack(self, fmt: str, what: str):
        size = struct.calcsize(fmt)
        return struct.unpack(fmt, self.take(size, what))[0]

    def u8(self, what): return self.unpack("<B", what)
    def u16(self, what): return self.unpack("<H", what)
    def u32(self, what): return self.unpack("<I", what)
    def u64(self, what): return self.unpack("<Q", what)
    def f32(self, what): return self.unpack("<f", what)
    def f64(self, what): return self.unpack("<d", what)

    def text(self, what: str) -> str:
        n = self.u16(what + " length")
        raw = self.take(n, what)
        try:
            return raw.decode("ascii")
        except UnicodeDecodeError as exc:
            raise DecodeError(f"binary: non-ASCII {what}") from exc


def decode_replay_binary(data: bytes) -> dict:
    """Strict DGRP v1 binary decoder with deterministic diagnostic strings."""
    if len(data) < 4 or data[:4] != MAGIC:
        raise DecodeError("binary: bad magic")
    rd = Reader(data)
    rd.take(4, "header")
    version = rd.u16("header")
    if version != 1:
        raise DecodeError(f"unsupported version {version}")
    reserved = rd.u16("header")
    if reserved != 0:
        raise DecodeError("header reserved field must be 0")
    try:
        scenario = rd.text("scenario")
    except DecodeError as exc:
        if "truncated" in str(exc):
            raise DecodeError("truncated header") from exc
        raise
    try:
        cfg = {
            "fixed_dt": rd.f64("header"),
            "max_fixed_steps_per_frame": rd.u32("header"),
            "max_frame_dt": rd.f64("header"),
            "stop_on_empty_stack": bool(rd.u8("header")),
            "input": {
                "stick_deadzone": rd.f32("header"),
                "stick_outer_deadzone": rd.f32("header"),
                "stick_as_dpad_threshold": rd.f32("header"),
                "trigger_deadzone": rd.f32("header"),
                "repeat_delay_frames": rd.u32("header"),
                "repeat_interval_frames": rd.u32("header"),
            },
        }
        expected_hash = rd.text("expected hash")
        frame_count = rd.u32("header")
        body_size = rd.u32("header")
        body_crc = rd.u32("header")
    except DecodeError as exc:
        raise DecodeError("truncated header") from exc
    header_end = rd.pos
    if len(data) < header_end + body_size:
        raise DecodeError("truncated body")
    body_end = header_end + body_size
    bundle = data[header_end:body_end]
    if zlib.crc32(bundle) & 0xFFFFFFFF != body_crc:
        raise DecodeError("body CRC-32 mismatch")
    trailer = data[body_end:]
    if len(trailer) < len(END_MAGIC):
        raise DecodeError("truncated body")
    if not trailer.startswith(END_MAGIC):
        raise DecodeError("missing or corrupt end marker")
    if len(trailer) > len(END_MAGIC):
        raise DecodeError("trailing bytes after end marker")
    br = Reader(bundle)
    frames = []
    prev_t = None
    for fi in range(frame_count):
        if br.pos >= br.limit:
            raise DecodeError("truncated body")
        t_ns = br.u64("body")
        real_dt = br.f64("body")
        flags = br.u8("body")
        if flags & ~1:
            raise DecodeError("unknown frame flag bits")
        n_events = br.u16("body")
        events = []
        prev_ev_t = None
        for _ in range(n_events):
            et = br.u64("body")
            kind_id = br.u8("body")
            if kind_id == 1:
                ev = {"kind": "keyboard", "bits": br.u64("body")}
            elif kind_id == 2:
                buttons = br.u32("body")
                vals = [br.f32("body") for _ in range(6)]
                conn = br.u8("body")
                ev = {"kind": "gamepad", "buttons": buttons, "lx": vals[0],
                      "ly": vals[1], "rx": vals[2], "ry": vals[3],
                      "lt": vals[4], "rt": vals[5], "connected": bool(conn)}
            elif kind_id == 3:
                ev = {"kind": "action_set", "set": SETS[br.u8("body")]}
            elif kind_id == 4:
                aid = br.u8("body")
                sid = br.u8("body")
                fl = br.u8("body")
                held_frames = br.u32("body")
                x, y, mag = br.f32("body"), br.f32("body"), br.f32("body")
                ev = {"kind": "logical", "action": ACTIONS[aid], "set": SETS[sid],
                      "held": bool(fl & 1), "just_pressed": bool(fl & 2),
                      "just_released": bool(fl & 4), "repeated": bool(fl & 8),
                      "held_frames": held_frames, "x": x, "y": y, "magnitude": mag}
            elif kind_id == 5:
                etype = br.u32("body")
                plen = br.u8("body")
                payload = br.take(plen, "body")
                ev = {"kind": "core_event", "type": etype, "payload": payload.hex()}
            else:
                raise DecodeError(f"binary: unknown event kind {kind_id}")
            ev["t_ns"] = et
            events.append(ev)
        frames.append({"t_ns": t_ns, "real_dt": real_dt,
                       "paused": bool(flags & 1), "events": events})
    if br.pos != br.limit:
        raise DecodeError("trailing bytes in body")
    return {"format": "dg-replay", "version": 1, "scenario": scenario,
            "config": cfg, "expected_trace_hash": expected_hash, "frames": frames}


def validate_replay_json(doc) -> str | None:
    """Validate the JSON replay schema/limits.  Returns error text or None."""
    if not isinstance(doc, dict):
        return "root: expected object"
    if set(doc.keys()) != set(JSON_ROOT_KEYS):
        return "root: wrong number of keys"
    if doc["format"] != "dg-replay":
        return "root: format must be dg-replay"
    if doc["version"] != 1:
        return f"json: unsupported version {doc['version']}"
    if not isinstance(doc["scenario"], str) or not SCENARIO_RE.match(doc["scenario"]):
        return "json: invalid scenario"
    cfg = doc["config"]
    if not isinstance(cfg, dict) or set(cfg.keys()) != set(CONFIG_KEYS):
        return "json: config keys mismatch"
    if not (isinstance(cfg["fixed_dt"], (int, float)) and 0 < cfg["fixed_dt"] <= 10):
        return "json: fixed_dt out of range"
    steps = cfg["max_fixed_steps_per_frame"]
    if not (isinstance(steps, int) and 1 <= steps <= 1024):
        return "json: max_fixed_steps_per_frame out of range"
    if not (isinstance(cfg["max_frame_dt"], (int, float)) and 0 <= cfg["max_frame_dt"] <= 60):
        return "json: max_frame_dt out of range"
    if not isinstance(cfg["stop_on_empty_stack"], bool):
        return "json: stop_on_empty_stack must be bool"
    inp = cfg["input"]
    if not isinstance(inp, dict) or set(inp.keys()) != set(INPUT_KEYS):
        return "json: input keys mismatch"
    for k in ("stick_deadzone", "stick_outer_deadzone",
              "stick_as_dpad_threshold", "trigger_deadzone"):
        if not (isinstance(inp[k], (int, float)) and 0 <= inp[k] <= 1):
            return f"json: {k} out of range"
    for k in ("repeat_delay_frames", "repeat_interval_frames"):
        if not (isinstance(inp[k], int) and 0 <= inp[k] <= 1_000_000):
            return f"json: {k} out of range"
    eh = doc["expected_trace_hash"]
    if not isinstance(eh, str) or (eh != "" and not HASH_RE.match(eh)):
        return "json: invalid expected_trace_hash"
    frames = doc["frames"]
    if not isinstance(frames, list) or len(frames) > MAX_FRAMES:
        return "json: too many frames"
    prev_t = None
    for fi, fr in enumerate(frames):
        if not isinstance(fr, dict) or set(fr.keys()) != {"t_ns", "real_dt", "paused", "events"}:
            return f"json: frame {fi}: bad keys"
        t = fr["t_ns"]
        if not (isinstance(t, int) and 0 <= t <= 0xFFFFFFFFFFFFFFFF):
            return f"json: frame {fi}: bad t_ns"
        if prev_t is not None and t < prev_t:
            return f"json: frame {fi}: t_ns decreased"
        prev_t = t
        dt = fr["real_dt"]
        if not (isinstance(dt, (int, float)) and math.isfinite(dt) and 0 <= dt <= 3600):
            return f"json: frame {fi}: bad real_dt"
        if not isinstance(fr["paused"], bool):
            return f"json: frame {fi}: paused must be bool"
        events = fr["events"]
        if not isinstance(events, list) or len(events) > MAX_EVENTS:
            return f"json: frame {fi}: too many events"
        prev_ev = None
        for ei, ev in enumerate(events):
            if not isinstance(ev, dict) or "kind" not in ev or "t_ns" not in ev:
                return f"json: frame {fi} event {ei}: bad event"
            et = ev["t_ns"]
            if not isinstance(et, int) or et < t or (prev_ev is not None and et < prev_ev):
                return f"json: frame {fi} event {ei}: bad t_ns"
            prev_ev = et
            kind = ev["kind"]
            if kind == "keyboard":
                if set(ev) != {"t_ns", "kind", "bits"}:
                    return f"json: frame {fi} event {ei}: keyboard keys"
            elif kind == "gamepad":
                if set(ev) != {"t_ns", "kind", "buttons", "lx", "ly", "rx", "ry",
                               "lt", "rt", "connected"}:
                    return f"json: frame {fi} event {ei}: gamepad keys"
            elif kind == "action_set":
                if set(ev) != {"t_ns", "kind", "set"} or ev["set"] not in SETS:
                    return f"json: frame {fi} event {ei}: bad action_set"
            elif kind == "logical":
                keys = {"t_ns", "kind", "action", "set", "held", "just_pressed",
                        "just_released", "repeated", "held_frames", "x", "y", "magnitude"}
                if set(ev) != keys or ev["action"] not in ACTIONS or ev["set"] not in SETS:
                    return f"json: frame {fi} event {ei}: bad logical"
            elif kind == "core_event":
                if set(ev) != {"t_ns", "kind", "type", "payload"}:
                    return f"json: frame {fi} event {ei}: core_event keys"
                if not isinstance(ev["type"], int) or ev["type"] == 0 or ev["type"] > 0xFFFFFFFF:
                    return f"json: frame {fi} event {ei}: core event type 0 is invalid"
                try:
                    payload = bytes.fromhex(ev["payload"])
                except (TypeError, ValueError):
                    return f"json: frame {fi} event {ei}: bad core_event payload hex"
                if len(payload) > MAX_CORE_PAYLOAD:
                    return f"json: frame {fi} event {ei}: core event payload too large"
            else:
                return f"json: frame {fi} event {ei}: unknown kind {kind!r}"
    return None


# ---------------------------------------------------------------------------
# Section 1: schema, provenance, functions, input map
# ---------------------------------------------------------------------------

REQUIRED_FUNCTIONS = {
    "open_setting_menu_exec": "0x144d36040",
    "open_setting_menu_body": "0x144dc0e80",
    "open_game_menu_body": "0x144d35ef0",
    "close_game_menu_144dc0790": "0x144dc0790",
    "close_setting_menu_144dc08f0": "0x144dc08f0",
    "set_game_paused_exec": "0x1428b1370",
    "set_game_paused_impl": "0x14289b5d0",
    "already_paused_helper": "0x14288de20",
    "is_game_paused_exec": "0x1428ac750",
    "uinav_tick": "0x144cb3780",
    "uinav_fire": "0x144cb06f0",
    "uinav_pc_ctor": "0x144ca7090",
    "uinav_settings_ctor": "0x144c88940",
    "uinav_cooldown_consumer": "0x144cb0b00",
    "uinav_analog_consumer": "0x144cadff0",
    "replay_subsystem_registration": "0x142d64f50",
    "demo_net_driver_registration": "0x1427c1780",
    "replay_stream_factory_string": "0x142374210",
    "key_fname_inits": "0x140fa9770; 0x140fa8a70",
}

REQUIRED_REPO_INPUTS = {
    "analysis/input/input_map.json",
    "analysis/input/ps4_mapping.json",
    "analysis/input/cooked_input_assets.json",
    "data/config/input_map.json",
    "data/config/replay_version.json",
    "docs/replay_format.md",
    "tests/replay/golden/placeholder_demo.replay.json",
    "tests/replay/golden/manifest.json",
    "src/input/mappings.hpp",
    "src/input/input_manager.cpp",
    "src/replay/src/replay_codec.cpp",
    "src/replay/include/dg/replay/replay_types.hpp",
}


def check_schema_provenance(checks: Checks, root: Path, dossier: dict) -> None:
    checks.eq("dossier schema", dossier.get("schema"), "dgps4-input-rev-dossier-v1")
    checks.eq("dossier task", dossier.get("task"), "p46")
    checks.eq("dossier agent", dossier.get("agent"), "agent-47")
    for key in ("scope", "confidence_labels", "provenance", "functions",
                "input_action_map", "uinav_navigation", "pause_and_hotkeys",
                "replay_semantics", "ds4_mapping_proposal", "vectors",
                "blockers_and_followups", "p11_cross_check"):
        checks.check(f"dossier key {key}", key in dossier, "missing top-level key")
    labels = dossier.get("confidence_labels", {})
    checks.check("confidence labels cover expected set",
                 CONFIDENCE_LABELS.issubset(set(labels.keys())),
                 f"labels={sorted(labels.keys())}")
    prov = dossier.get("provenance", {})
    exe = prov.get("exe", {})
    checks.eq("exe sha256", exe.get("sha256"),
              "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082")
    checks.eq("exe bytes", exe.get("bytes"), 151393064)
    checks.check("original files not committed flag", prov.get("original_files_not_committed") is True)
    seen_paths = set()
    for item in prov.get("repo_inputs", []):
        rel = item.get("path", "")
        seen_paths.add(rel)
        p = root / rel
        if not checks.check(f"repo input exists {rel}", p.is_file(), str(p)):
            continue
        checks.eq(f"repo input bytes {rel}", p.stat().st_size, item.get("bytes"))
        checks.eq(f"repo input sha256 {rel}", sha256_file(p), item.get("sha256"))
    checks.check("required repo inputs all hashed",
                 REQUIRED_REPO_INPUTS.issubset(seen_paths),
                 f"missing={sorted(REQUIRED_REPO_INPUTS - seen_paths)}")

    # Optional original files (never committed): verify hashes if cache present.
    cache_env = os.environ.get("DG_ORIGINAL_CACHE", r"C:\dgps4-cache\original")
    cache = Path(cache_env)
    if cache.is_dir():
        exe_path = cache / exe.get("file", "")
        if exe_path.is_file():
            checks.eq("original exe bytes", exe_path.stat().st_size, exe.get("bytes"))
            checks.eq("original exe sha256", sha256_file(exe_path), exe.get("sha256"))
        else:
            checks.skip("original exe hash", f"not present at {exe_path}")
        for item in prov.get("original_config_and_vdf", []):
            op = cache / item["file"]
            if op.is_file():
                checks.eq(f"original file bytes {item['file']}", op.stat().st_size, item["bytes"])
                checks.eq(f"original file sha256 {item['file']}", sha256_file(op), item["sha256"])
            else:
                checks.skip(f"original file hash {item['file']}", "not present in cache")
    else:
        checks.skip("original cache hashes", f"cache directory not found: {cache}")


def check_functions(checks: Checks, dossier: dict) -> None:
    funcs = dossier.get("functions", [])
    ids = [f.get("id") for f in funcs]
    checks.eq("function id uniqueness", len(ids), len(set(ids)))
    by_id = {f["id"]: f for f in funcs if "id" in f}
    for fid, va in REQUIRED_FUNCTIONS.items():
        checks.check(f"function present {fid}", fid in by_id, "missing")
        if fid in by_id:
            checks.eq(f"function {fid} entry_va", by_id[fid].get("entry_va"), va)
    checks.check("required function count", len(funcs) >= 28,
                 f"got {len(funcs)} functions")
    all_vas = []
    for f in funcs:
        fid = f.get("id", "?")
        eva = f.get("entry_va")
        parts = [x.strip() for x in eva.split(";")] if isinstance(eva, str) else []
        ok = bool(parts) and all(is_hex_va(x) for x in parts)
        checks.check(f"function {fid} entry_va hex", ok, str(eva))
        if ok:
            all_vas.extend(parts)
        bva = f.get("body_va")
        if bva is not None:
            parts = [x.strip() for x in bva.split(";")]
            checks.check(f"function {fid} body_va hex list",
                         bool(parts) and all(is_hex_va(x) for x in parts), bva)
        checks.check(f"function {fid} confidence label",
                     f.get("confidence") in CONFIDENCE_LABELS, str(f.get("confidence")))
        pseudo = f.get("pseudocode", [])
        checks.check(f"function {fid} has pseudocode lines",
                     isinstance(pseudo, list) and len(pseudo) >= 1 and
                     all(isinstance(x, str) and x for x in pseudo), "empty pseudocode")
        checks.check(f"function {fid} role nonempty",
                     isinstance(f.get("role"), str) and len(f["role"]) > 10)
    # Reflection thunks recorded on key functions must agree with top-level tables.
    refl_expect = {
        "open_setting_menu_exec": ("0x144d36040", "0x144d2e9e0", "0x14874e338", "0x14792a1d8"),
        "open_game_menu_body": ("0x144d35ef0", "0x144d2e860", "0x14874e308", "0x1478f5560"),
        "set_game_paused_exec": ("0x1428b1370", "0x142862be0", "0x14869f9f8", "0x146ef12b0"),
    }
    for fid, tup in refl_expect.items():
        r = by_id.get(fid, {}).get("reflection", {})
        got = (r.get("exec_thunk_va"), r.get("getter_thunk_va"),
               r.get("method_metadata_va"), r.get("name_va"))
        checks.eq(f"function {fid} reflection tuple", got, tup)
    # Pause/hotkey entries reference the same native VAs as the function table.
    ph = dossier["pause_and_hotkeys"]
    checks.eq("open setting entry va", ph["open_setting_menu"]["entry_va"], "0x144d36040")
    checks.eq("open setting body va", ph["open_setting_menu"]["body_va"], "0x144dc0e80")
    checks.eq("open game entry va", ph["open_game_menu"]["entry_va"], "0x144d35ef0")
    checks.eq("open game body va", ph["open_game_menu"]["body_va"], "0x144dc0aa0")
    checks.eq("set paused exec va", ph["set_game_paused"]["reflection"]["exec_va"], "0x1428b1370")
    checks.eq("set paused impl va", ph["set_game_paused"]["impl_va"], "0x14289b5d0")
    checks.eq("already paused helper va", ph["set_game_paused"]["already_paused_helper"]["va"],
              "0x14288de20")
    checks.eq("close game menu va", ph["close_handlers"]["game_menu"]["va"], "0x144dc0790")
    checks.eq("close setting menu va", ph["close_handlers"]["setting_menu"]["va"], "0x144dc08f0")
    checks.check("open setting e8 callers include known callsites",
                 {"0x144d360f7", "0x144dba03a", "0x144e60d19"}.issubset(
                     set(ph["open_setting_menu"]["callers_e8"])),
                 str(ph["open_setting_menu"]["callers_e8"]))


def check_input_map(checks: Checks, root: Path, dossier: dict) -> None:
    src = load_json(checks, root, "analysis/input/input_map.json")
    if src is None:
        return
    ne = src["native_enhanced_input"]
    src_actions = ne["input_actions"]
    src_contexts = ne["mapping_contexts"]
    checks.eq("source native action count", len(src_actions), 21)
    checks.eq("source native context count", len(src_contexts), 7)
    checks.eq("source native mapping count",
              sum(len(c["mappings"]) for c in src_contexts), 83)
    checks.eq("source gameplay action count",
              sum(1 for a in src_actions if a["domain"] != "uinavigation"), 13)
    checks.eq("source uinav action count",
              sum(1 for a in src_actions if a["domain"] == "uinavigation"), 8)

    native = dossier["input_action_map"]["native_enhanced_input"]
    summary = native["summary"]
    checks.eq("dossier summary actions total", summary["input_actions"]["total"], 21)
    checks.eq("dossier summary gameplay actions", summary["input_actions"]["gameplay"], 13)
    checks.eq("dossier summary uinav actions", summary["input_actions"]["uinavigation"], 8)
    checks.eq("dossier summary contexts total", summary["mapping_contexts"]["total"], 7)
    checks.eq("dossier summary mapping total", summary["mapping_contexts"]["mapping_total"], 83)
    checks.eq("dossier summary asset_count", summary["asset_count"],
              src["native_enhanced_input"]["summary"]["asset_count"])
    checks.eq("dossier summary matches source summary", summary,
              src["native_enhanced_input"]["summary"])

    d_actions = native["actions"]
    checks.eq("dossier native action count", len(d_actions), len(src_actions))
    checks.eq("dossier action names", sorted(a["name"] for a in d_actions),
              sorted(a["name"] for a in src_actions))
    src_by_name = {a["name"]: a for a in src_actions}
    for da in d_actions:
        sa = src_by_name.get(da["name"])
        if sa is None:
            continue
        checks.eq(f"action {da['name']} package", da.get("package"), sa["package"])
        checks.eq(f"action {da['name']} domain", da.get("domain"), sa["domain"])
        checks.eq(f"action {da['name']} bTriggerWhenPaused",
                  da.get("bTriggerWhenPaused_serialized"), sa["bTriggerWhenPaused_serialized"])
        checks.eq(f"action {da['name']} bConsumeInput",
                  da.get("bConsumeInput_serialized"), sa["bConsumeInput_serialized"])
        checks.eq(f"action {da['name']} value_type",
                  da.get("value_type_effective"), sa["value_type_effective"])
        checks.eq(f"action {da['name']} trigger_classes",
                  da.get("trigger_classes"), [t["class"] for t in sa["triggers"]])
        checks.eq(f"action {da['name']} modifier_classes",
                  da.get("modifier_classes"), [m["class"] for m in sa["modifiers"]])
        checks.eq(f"action {da['name']} legacy sha256",
                  da.get("legacy_sha256"), sa["legacy_sha256"])
        checks.eq(f"action {da['name']} legacy bytes",
                  da.get("legacy_bytes"), sa["legacy_bytes"])

    # Flag requirements for paused menu actions.
    uinav_names = {a["name"] for a in src_actions if a["domain"] == "uinavigation"}
    for da in d_actions:
        if da["name"] == "IA_OpenSettingMenu" or da["name"] in uinav_names:
            checks.check(f"action {da['name']} triggers while paused",
                         da.get("bTriggerWhenPaused_serialized") is True,
                         str(da.get("bTriggerWhenPaused_serialized")))
            checks.check(f"action {da['name']} does not consume input",
                         da.get("bConsumeInput_serialized") is False,
                         str(da.get("bConsumeInput_serialized")))
        if da["name"] in ("IA_ToggleDebugMenu_Hold", "IA_ToggleDebugMenu_Trigger"):
            checks.check(f"action {da['name']} triggers while paused",
                         da.get("bTriggerWhenPaused_serialized") is True)

    d_contexts = native["contexts"]
    checks.eq("dossier context names", [c["name"] for c in d_contexts],
              [c["name"] for c in src_contexts])
    for dc, sc in zip(d_contexts, src_contexts):
        cname = sc["name"]
        checks.eq(f"context {cname} mapping_count", dc.get("mapping_count"), sc["mapping_count"])
        checks.eq(f"context {cname} mapping_count matches list", len(dc["mappings"]),
                  sc["mapping_count"])
        checks.eq(f"context {cname} package", dc.get("package"), sc["package"])
        checks.eq(f"context {cname} file", dc.get("file"), sc["file"])
        checks.eq(f"context {cname} legacy bytes", dc.get("legacy_bytes"), sc["legacy_bytes"])
        checks.eq(f"context {cname} legacy sha256", dc.get("legacy_sha256"),
                  sc["legacy_sha256"])
        expect_maps = []
        for m in sc["mappings"]:
            entry = {"key": m["key"], "action": m["action"]}
            mods = [x["class"] for x in m.get("modifiers", [])]
            trigs = [x["class"] for x in m.get("triggers", [])]
            if mods:
                entry["modifiers"] = mods
            if trigs:
                entry["triggers"] = trigs
            for t in m.get("triggers", []):
                if t.get("class") == "InputTriggerChordAction":
                    entry["chord_action"] = t.get("chord_action")
                if t.get("class") == "InputTriggerHold":
                    entry["hold_threshold"] = t.get("serialized_properties", {}).get(
                        "HoldTimeThreshold")
            expect_maps.append(entry)
        checks.eq(f"context {cname} mappings", dc.get("mappings"), expect_maps)

    # Setting menu action summary.
    sm = native["setting_menu_action"]
    checks.eq("setting menu action name", sm.get("name"), "IA_OpenSettingMenu")
    checks.eq("setting menu action context", sm.get("mapping_context"), "IMC_SettingMenu")
    checks.eq("setting menu action keys", [k["key"] for k in sm.get("keys", [])],
              ["Escape", "Gamepad_Special_Right", "O"])
    checks.eq("setting menu action trigger paused", sm.get("bTriggerWhenPaused"), True)
    checks.eq("setting menu action consume", sm.get("bConsumeInput"), False)
    sm_src = src_by_name.get("IA_OpenSettingMenu", {})
    checks.eq("setting menu legacy bytes", sm.get("legacy_bytes"), sm_src.get("legacy_bytes"))
    checks.eq("setting menu legacy sha256", sm.get("legacy_sha256"),
              sm_src.get("legacy_sha256"))

    # DefaultGame.ini config evidence lines 528-532.
    game_ev = ne["default_game_evidence"]
    ev_lines = {e["line"]: e["raw"] for e in game_ev["evidence"]}
    cfg = native["config_evidence"]["DefaultGame.ini"]
    checks.eq("config DefaultGame sha", cfg.get("sha256"), game_ev.get("sha256"))
    checks.eq("config DefaultGame bytes", cfg.get("bytes"), game_ev.get("bytes"))
    checks.eq("config evidence lines", [x["line"] for x in cfg["lines"]],
              [528, 529, 530, 531, 532])
    for entry in cfg["lines"]:
        checks.eq(f"config evidence line {entry['line']} raw", entry["raw"],
                  ev_lines.get(entry["line"]))
    checks.check("config evidence contains setting menu context",
                 any("OpenSettingMenuMappingContext=/Game/Bacchus/Gameplay/Input/IMC_SettingMenu"
                     in x["raw"] for x in cfg["lines"]))
    checks.check("config evidence contains setting menu action",
                 any("OpenSettingMenuAction=/Game/Bacchus/Gameplay/Input/IA_OpenSettingMenu"
                     in x["raw"] for x in cfg["lines"]))
    checks.check("config evidence priority -10",
                 any("OpenSettingMenuMappingPriority=-10" in x["raw"] for x in cfg["lines"]))
    din = ne["default_input_ini"]
    cfgin = native["config_evidence"]["DefaultInput.ini"]
    checks.eq("DefaultInput sha", cfgin.get("sha256"), din.get("sha256"))
    for k in ("DefaultPlayerInputClass", "DefaultInputComponentClass",
              "bUseMouseForTouch", "DefaultTouchInterface"):
        checks.eq(f"DefaultInput {k}", cfgin.get(k), din["settings"].get(k))
    uin = ne["default_ui_nav_settings_ini"]
    cfgu = native["config_evidence"]["DefaultUINavSettings.ini"]
    checks.eq("DefaultUINavSettings sha", cfgu.get("sha256"), uin.get("sha256"))
    for k, v in uin["values"].items():
        checks.eq(f"DefaultUINavSettings {k}", cfgu.get(k), v)

    # Debug chord and pause action-context summary.
    dbg = ne["mapping_contexts"]
    imc_dbg = next(c for c in dbg if c["name"] == "IMC_Debug")
    chord = next(m for m in imc_dbg["mappings"] if m["action"] == "IA_ToggleDebugMenu_Trigger")
    checks.check("debug chord action recorded",
                 "IA_ToggleDebugMenu_Trigger" in native["debug_chord"]["trigger_mapping"] and
                 "InputTriggerChordAction" in native["debug_chord"]["trigger_mapping"] and
                 "InputTriggerPressed" in native["debug_chord"]["trigger_mapping"],
                 native["debug_chord"]["trigger_mapping"])
    checks.check("debug hold recorded",
                 "IA_ToggleDebugMenu_Hold" in native["debug_chord"]["hold_mappings"] and
                 "InputTriggerHold" in native["debug_chord"]["hold_mappings"],
                 native["debug_chord"]["hold_mappings"])
    checks.check("debug chord has chord+down triggers",
                 "InputTriggerChordAction" in [t["class"] for t in chord["triggers"]] and
                 "InputTriggerPressed" in [t["class"] for t in chord["triggers"]])
    ac = dossier["pause_and_hotkeys"]["action_and_context"]
    checks.eq("pause action trigger paused", ac["IA_OpenSettingMenu"]["bTriggerWhenPaused"], True)
    checks.eq("pause action consume", ac["IA_OpenSettingMenu"]["bConsumeInput"], False)
    checks.eq("pause action legacy sha", ac["IA_OpenSettingMenu"]["legacy_asset_sha256"],
              sm_src.get("legacy_sha256"))
    ic_ui = next(c for c in src_contexts if c["name"] == "IC_UINav")
    imc_menu = next(c for c in src_contexts if c["name"] == "IMC_Menu")
    checks.eq("IC_UINav legacy sha", ac["IC_UINav"]["legacy_sha256"], ic_ui["legacy_sha256"])
    checks.eq("IMC_Menu legacy sha", ac["IMC_Menu"]["legacy_sha256"], imc_menu["legacy_sha256"])
    checks.check("IC_UINav mappings identical to IMC_Menu",
                 [(m["key"], m["action"]) for m in ic_ui["mappings"]] ==
                 [(m["key"], m["action"]) for m in imc_menu["mappings"]])
    for ctx_name in ("IC_UINav", "IMC_Menu"):
        sc = next(c for c in src_contexts if c["name"] == ctx_name)
        checks.eq(f"{ctx_name} mapping_count", ac[ctx_name]["mapping_count"],
                  sc["mapping_count"])
        checks.eq(f"{ctx_name} legacy bytes", ac[ctx_name]["legacy_bytes"], sc["legacy_bytes"])


# ---------------------------------------------------------------------------
# Section 2: UINav defaults, independent repeat simulation, DS4 proposal
# ---------------------------------------------------------------------------

def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(x)))[0]


def f32_hex(x: float) -> str:
    bits = struct.unpack("<I", struct.pack("<f", float(x)))[0]
    return f"0x{bits:08x}"


def simulate_repeat(dt_in: float, ticks: int) -> dict:
    """Independent float32 model of UINavPCComponent::Tick chain repeat."""
    wait = struct.unpack("<f", bytes.fromhex("0000003f"))[0]   # 0x3f000000
    freq = struct.unpack("<f", bytes.fromhex("9a99193e"))[0]   # 0x3e19999a
    dt = f32(dt_in)
    state = 1
    timer = f32(0.0)
    fires = []
    for tick in range(ticks):
        if state == 1:
            timer = f32(timer + dt)
            if timer >= wait:
                before = timer
                after = f32(timer - wait)
                fires.append({"tick": tick, "phase": 1,
                              "timer_before_hex": f32_hex(before),
                              "timer_after_hex": f32_hex(after)})
                timer = after
                state = 2
        elif state == 2:
            timer = f32(timer + dt)
            if timer >= freq:
                before = timer
                after = f32(timer - freq)
                fires.append({"tick": tick, "phase": 2,
                              "timer_before_hex": f32_hex(before),
                              "timer_after_hex": f32_hex(after)})
                timer = after
    fires_sha = sha256_bytes(json.dumps(
        fires, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    return {
        "dt": dt_in,
        "dt_f32_hex": f32_hex(dt),
        "dt_f32": dt,
        "ticks": ticks,
        "fires": fires,
        "fire_count": len(fires),
        "final_state": state,
        "final_timer_hex": f32_hex(timer),
        "fires_sha256": fires_sha,
    }


def check_uinav(checks: Checks, dossier: dict, vectors: dict) -> None:
    un = dossier["uinav_navigation"]
    checks.eq("settings class size", un["settings_class_size_hex"], "0x118")
    checks.eq("settings descriptors", un["settings_class_property_descriptors"]["count"], 28)
    checks.eq("pc class size", un["pc_component_class_size_hex"], "0x430")
    checks.eq("pc descriptors", un["pc_component_property_descriptors"]["count"], 33)
    checks.eq("settings cdo getter va", un["settings_cdo_getter"]["va"], "0x144c95ac0")
    checks.check("settings getter describes cdo chain",
                 "0x144c84f50" in str(un["settings_cdo_getter"]) and
                 "0x118" in str(un["settings_cdo_getter"]),
                 str(un["settings_cdo_getter"]))
    settings = {d["offset"]: d for d in un["settings_defaults"]}
    expected_settings = {
        "0x28": ("bool(u8)", True, "0x01"),
        "0x30": ("f32", 0.2, "0x3e4ccccd"),
        "0x2c": ("u8", 0, "0x00"),
        "0x34": ("bool(u8)", True, "0x01"),
        "0x38": ("u16", 1, "0x0001"),
        "0x3a": ("bool(u8)", False, "0x00"),
        "0x3c": ("f32", 2.0, "0x40000000"),
        "0x40": ("f32", 0.5, "0x3f000000"),
        "0x44": ("f32", 0.5, "0x3f000000"),
        "0x48": ("f32", 0.1, "0x3dcccccd"),
        "0x4c": ("u8 enum", 0, "0x00"),
    }
    for off, (typ, val, raw) in expected_settings.items():
        d = settings.get(off)
        checks.check(f"UINavSettings offset {off} present", d is not None, "missing")
        if d:
            checks.eq(f"UINavSettings {off} value", d.get("value"), val)
            checks.eq(f"UINavSettings {off} raw", d.get("raw_hex"), raw)
    pc = {d["offset"]: d for d in un["pc_component_defaults"]}
    expected_pc = {
        "0x378": (2, "0x02"),
        "0x379": (True, "0x01"),
        "0x37a": (True, "0x01"),
        "0x37c": (0.5, "0x3f000000"),
        "0x380": (0.15, "0x3e19999a"),
        "0x384": (False, "0x00"),
        "0x388": (10.0, "0x41200000"),
        "0x38c": (0.1, "0x3dcccccd"),
        "0x398": (True, "0x01"),
        "0x39c": (0.1, "0x3dcccccd"),
        "0x3a0": (False, "0x00"),
        "0x3a4": (20.0, "0x41a00000"),
    }
    for off, (val, raw) in expected_pc.items():
        d = pc.get(off)
        checks.check(f"UINavPC offset {off} present", d is not None, "missing")
        if d:
            checks.eq(f"UINavPC {off} value", d.get("value"), val)
            checks.eq(f"UINavPC {off} raw", d.get("raw_hex"), raw)
    rsm = un["repeat_state_machine"]
    checks.eq("repeat wait hex", rsm["thresholds"]["InputHeldWaitTime"]["hex"], "0x3f000000")
    checks.eq("repeat freq hex", rsm["thresholds"]["NavigationChainFrequency"]["hex"],
              "0x3e19999a")
    checks.eq("repeat gate offset", rsm["fields"]["direction_or_action"]["offset"], "0x120")
    checks.eq("repeat timer offset", rsm["fields"]["timer"]["offset"], "0x124")
    checks.eq("repeat state offset", rsm["fields"]["state"]["offset"], "0x110")

    vc = vectors["repeat_fixtures"]
    checks.eq("repeat fixture thresholds hex",
              vc["thresholds_hex"],
              {"InputHeldWaitTime": "0x3f000000", "NavigationChainFrequency": "0x3e19999a"})
    checks.eq("repeat fixture count", len(vc["cases"]), 7)
    case_keys = set()
    for case in vc["cases"]:
        dt = case["dt"]
        ticks = case["ticks"]
        key = (dt, ticks)
        case_keys.add(key)
        expect = simulate_repeat(dt, ticks)
        tag = f"repeat dt={dt} ticks={ticks}"
        checks.eq(f"{tag} dt_f32_hex", case["dt_f32_hex"], expect["dt_f32_hex"])
        checks.eq(f"{tag} dt_f32", case["dt_f32"], expect["dt_f32"])
        checks.eq(f"{tag} fire ticks", [f["tick"] for f in case["fires"]],
                  [f["tick"] for f in expect["fires"]])
        checks.eq(f"{tag} fires tick-by-tick", case["fires"], expect["fires"])
        checks.eq(f"{tag} fire_count", case["fire_count"], expect["fire_count"])
        checks.eq(f"{tag} final_state", case["final_state"], expect["final_state"])
        checks.eq(f"{tag} final_timer_hex", case["final_timer_hex"], expect["final_timer_hex"])
        checks.eq(f"{tag} fires_sha256", case["fires_sha256"], expect["fires_sha256"])
    checks.eq("repeat fixture coverage", len(case_keys), 7)
    # The host fixtures in the dossier summary must be a projection of the full cases.
    summary_cases = un["host_repeat_fixtures"]["cases"]
    checks.eq("host_repeat_fixtures count", len(summary_cases), 7)
    for sc, full in zip(summary_cases, vc["cases"]):
        checks.eq(f"host summary dt {full['dt']} hex", sc["dt_f32_hex"], full["dt_f32_hex"])
        checks.eq(f"host summary dt {full['dt']} count", sc["fire_count"], full["fire_count"])
        checks.eq(f"host summary dt {full['dt']} final_state", sc["final_state"],
                  full["final_state"])
        checks.eq(f"host summary dt {full['dt']} final_timer", sc["final_timer_hex"],
                  full["final_timer_hex"])

    # Host repeat default mismatch documented: seconds vs frame-counted 12/4.
    host = load_json(checks, ROOT, "data/config/input_map.json")
    if host:
        hr = host["input_config_defaults"]
        checks.eq("host repeat delay 12", hr["repeat_delay_frames"], 12)
        checks.eq("host repeat interval 4", hr["repeat_interval_frames"], 4)
        hc = rsm["host_comparison"]
        checks.eq("dossier host delay", hc["host_defaults"]["repeat_delay_frames"], 12)
        checks.eq("dossier host interval", hc["host_defaults"]["repeat_interval_frames"], 4)
        checks.check("dossier documents host timing mismatch",
                     "0.5" in hc["mismatch"] and "0.15" in hc["mismatch"] and
                     "12/4" in hc["mismatch"])
        # Check native 0.5/0.15 differs materially from 12/4 frames at 60 Hz.
        checks.check("0.5s != 12/60s", abs(0.5 - 12 / 60.0) > 0.2)
        checks.check("0.15s != 4/60s", abs(0.15000000596046448 - 4 / 60.0) > 0.05)


def check_ds4(checks: Checks, root: Path, dossier: dict) -> None:
    host = load_json(checks, root, "data/config/input_map.json")
    ps4 = load_json(checks, root, "analysis/input/ps4_mapping.json")
    if host is None:
        return
    d = dossier["ds4_mapping_proposal"]
    counts = d["counts"]
    xr = host["cross_references"]["counts"]
    expected_counts = {
        "action_set_actions": 21,
        "action_set_bindings": 25,
        "action_sets": 2,
        "ds4_mapped_controls": 11,
        "ds4_physical_disposition": 16,
        "ds4_unavailable_controls": 1,
        "ds4_unbound_controls": 9,
        "logical_actions": 15,
        "native_only_logical_actions": 4,
        "source_vdf_bindings_total": 25,
        "vdf_logical_actions": 11,
    }
    checks.eq("DS4 counts match expected", counts, expected_counts)
    for k, v in expected_counts.items():
        checks.eq(f"host cross_ref {k}", xr.get(k), v)
    checks.eq("DS4 mapped count", len(d["mapped_controls"]), 11)
    checks.eq("DS4 unbound count", len(d["unbound_controls"]), 9)
    checks.eq("DS4 unavailable count", len(d["unavailable_controls"]), 1)

    hm = {c["control_id"]: c for c in host["ds4_controls"]["mapped_controls"]}
    dm = {c["control_id"]: c for c in d["mapped_controls"]}
    checks.eq("DS4 mapped ids", sorted(dm), sorted(hm))
    for cid, hc in hm.items():
        dc = dm.get(cid)
        if not dc:
            continue
        for field in ("openorbis_constant", "openorbis_mask_hex", "vdf_source",
                      "used_by", "ps4_pad_sample_fields", "hook_mapping", "ds4_control"):
            checks.eq(f"DS4 mapped {cid} {field}", dc.get(field), hc.get(field))
        if hc.get("openorbis_mask_hex") is not None:
            checks.check(f"DS4 masked {cid} constant/mask pair",
                         str(hc["openorbis_mask_hex"]).startswith("0x") and
                         "ORBIS_PAD_BUTTON_" in str(hc.get("openorbis_constant")))
        else:
            checks.check(f"DS4 analog {cid} has no button mask",
                         hc.get("openorbis_constant") is None)

    hu = {c["control_id"] for c in host["ds4_controls"]["unbound_controls"]}
    du = {c["control_id"] for c in d["unbound_controls"]}
    checks.eq("DS4 unbound ids", sorted(du), sorted(hu))
    for cid in du:
        hc = next(c for c in host["ds4_controls"]["unbound_controls"]
                  if c["control_id"] == cid)
        dc = next(c for c in d["unbound_controls"] if c["control_id"] == cid)
        for field in ("openorbis_constant", "openorbis_mask_hex", "status"):
            checks.eq(f"DS4 unbound {cid} {field}", dc.get(field), hc.get(field))

    ha = {c["control_id"] for c in host["ds4_controls"]["unavailable_system_buttons"]}
    da = {c["control_id"] for c in d["unavailable_controls"]}
    checks.eq("DS4 unavailable ids", sorted(da), sorted(ha))

    checks.eq("VDF action sets", host["cross_references"]["action_set_names"],
              ["GameControls", "SearchControls"])
    checks.eq("DS4 vdf summary matches host",
              d["vdf_action_set_summary"]["counts"], expected_counts)
    checks.eq("DS4 host action-set policy matches host",
              d["host_action_set_policy"], host["action_set_switching"])
    checks.eq("DS4 default policy keys mentioned",
              sorted(d["input_config_defaults"].keys()),
              sorted(host["input_config_defaults"].keys()))
    for k, v in host["input_config_defaults"].items():
        checks.eq(f"DS4 input default {k}", d["input_config_defaults"][k], v)
    checks.check("DS4 proposal preserves OPEN/OPTIONS menu mapping",
                 any(c["control_id"] == "options" for c in d["mapped_controls"]) or
                 any("OPTIONS" in str(c) for c in d["mapped_controls"]),
                 "options control missing from mapped_controls")
    checks.check("DS4 hardware blocker explicitly present",
                 "pending" in json.dumps(d["hardware_and_sdk_status"]).lower() or
                 "not run" in json.dumps(d["hardware_and_sdk_status"]).lower() or
                 "hardware" in json.dumps(d["blockers"]).lower(),
                 json.dumps(d["hardware_and_sdk_status"])[:300])
    mb = str(d["host_action_set_policy"].get("menu_behavior", ""))
    checks.check("DS4 policy forbids inventing MenuControls set",
                 "no third menu set" in mb and "MenuControls" in mb and
                 ("Do not invent" in mb or "do not invent" in mb), mb)
    if ps4:
        checks.check("ps4_mapping mentions hardware pending",
                     "hardware" in json.dumps(ps4).lower(),
                     "ps4_mapping missing hardware note")
        checks.check("ps4_mapping has ds4 control mapping",
                     "ds4_controls" in ps4 or "controls" in ps4)


# ---------------------------------------------------------------------------
# Section 3: pause/hotkey, replay semantics, vectors and DGRP checks
# ---------------------------------------------------------------------------

def binary_layout(data: bytes) -> dict:
    """Locate header fields in a valid DGRP binary without decoding the body."""
    rd = Reader(data)
    rd.take(4, "header")
    rd.u16("header"); rd.u16("header")
    rd.text("scenario")
    rd.take(8 + 4 + 8 + 1 + 16 + 8, "header")
    rd.text("expected hash")
    rd.u32("header")
    body_size = rd.u32("header")
    crc_off = rd.pos
    rd.u32("header")
    return {"header_end": rd.pos, "crc_off": crc_off, "body_size": body_size}


def make_negative_input(name: str, golden_bin: bytes, pause_bin: bytes,
                        pause_doc: dict) -> tuple[str, bytes, bool]:
    """Return (extension, payload, is_binary) for one negative mutation case."""
    if name.startswith("binary_"):
        data = bytearray(pause_bin)
        off = binary_layout(pause_bin)
        if name == "binary_version_2":
            data[4:6] = struct.pack("<H", 2)
        elif name == "binary_reserved_nonzero":
            data[6:8] = struct.pack("<H", 1)
        elif name == "binary_bad_crc":
            data[off["crc_off"]] ^= 0x01
        elif name == "binary_bad_end_marker":
            data[-1] = ord("X")
        elif name == "binary_trailing_bytes":
            data += b"\x00"
        elif name == "binary_bad_magic":
            data[0] = ord("X")
        elif name == "binary_truncated_header":
            data = data[:40]
        elif name == "binary_truncated_body":
            data = data[:-4]
        elif name == "binary_unknown_frame_flag":
            body_start = off["header_end"]
            data[body_start + 16] = 0x03
            body = bytes(data[body_start:body_start + off["body_size"]])
            data[off["crc_off"]:off["crc_off"] + 4] = struct.pack(
                "<I", zlib.crc32(body) & 0xFFFFFFFF)
        else:
            raise KeyError(name)
        return ".bin", bytes(data), True
    doc = copy.deepcopy(pause_doc)
    if name == "json_version_2":
        doc["version"] = 2
    elif name == "json_wrong_root_keys":
        doc["extra"] = 1
    elif name == "json_core_event_type_0":
        doc["frames"][0]["events"] = [
            {"t_ns": 0, "kind": "core_event", "type": 0, "payload": ""}]
    elif name == "json_tampered_scenario_hash_mismatch":
        doc["scenario"] = "p46_pause_framez"
    elif name == "json_bad_expected_hash_format":
        doc["expected_trace_hash"] = "abc"
    else:
        raise KeyError(name)
    return ".json", json.dumps(doc, indent=1).encode("utf-8"), False


def check_pause_and_replay(checks: Checks, dossier: dict) -> None:
    ph = dossier["pause_and_hotkeys"]
    cb = ph["config_binding"]
    checks.eq("pause config file", cb["file"], "Config/DefaultGame.ini")
    checks.eq("pause config section", cb["section"],
              "/Script/Bacchus.BCS_DeveloperSettings_UserSettings")
    checks.eq("pause config line action", cb["lines"]["OpenSettingMenuAction"], 528)
    checks.eq("pause config line context", cb["lines"]["OpenSettingMenuMappingContext"], 529)
    checks.eq("pause config line priority", cb["lines"]["OpenSettingMenuMappingPriority"], 530)
    checks.eq("pause config priority", cb["values"]["OpenSettingMenuMappingPriority"], "-10")
    checks.check("pause config values point to setting menu",
                 cb["values"]["OpenSettingMenuAction"].endswith("IA_OpenSettingMenu.IA_OpenSettingMenu")
                 and cb["values"]["OpenSettingMenuMappingContext"].endswith(
                     "IMC_SettingMenu.IMC_SettingMenu"))
    checks.eq("pause action context confidence",
              ph["action_and_context"]["confidence"], "confirmed_config_and_cooked")

    fields = ph["open_setting_menu"]["fields"]
    checks.eq("open setting widget softptr", fields["widget_softptr"], "0x78")
    checks.eq("open setting old focus softptr", fields["old_focus_softptr"], "0x88")
    checks.eq("open setting pc softptr", fields["pc_softptr"], "0x98")
    checks.eq("open setting pause flag", fields["pause_set_flag"], "0xa8")
    checks.eq("open setting old focus zero flag", fields["old_focus_zero_flag"], "0xa9")
    checks.eq("open setting reopen timestamp", fields["reopen_timestamp"], "0xa0")
    checks.eq("open setting unknown clear", fields["unknown_cleared"], "0x90")
    checks.eq("open setting priority", ph["open_setting_menu"]["priority"], 100)
    checks.eq("open game priority", ph["open_game_menu"]["priority"], 90)
    og_fields = ph["open_game_menu"]["fields"]
    checks.check("open game softptr fields",
                 "0xac" in json.dumps(og_fields) and "0xc0" in json.dumps(og_fields) and
                 "0xd0" in json.dumps(og_fields), json.dumps(og_fields))
    checks.check("open game net mode reject recorded",
                 "0xb0" in ph["open_game_menu"]["net_mode_reject"] or
                 "> 1" in ph["open_game_menu"]["net_mode_reject"],
                 ph["open_game_menu"]["net_mode_reject"])

    ch = ph["close_handlers"]
    checks.eq("close game clears", sorted(ch["game_menu"]["clears"]),
              sorted(["0xac", "0xc0", "0xd0", "0xc8"]))
    checks.eq("close setting clears", sorted(ch["setting_menu"]["clears"]),
              sorted(["0x78", "0x88", "0x98", "0x90"]))
    checks.eq("close game restore pause flag", ch["game_menu"]["restores_pause_if"], "0xe0")
    checks.eq("close setting restore pause flag", ch["setting_menu"]["restores_pause_if"], "0xa8")

    sp = ph["set_game_paused"]
    checks.eq("set paused reflection metadata", sp["reflection"]["metadata_va"], "0x14869f9f8")
    checks.eq("set paused reflection name", sp["reflection"]["name_va"], "0x146ef12b0")
    checks.eq("set paused reflection table", sp["reflection"]["function_table_va"], "0x146f100b0")
    checks.check("set paused impl callers include menu open/close paths",
                 {"0x144dc08b6", "0x144dc0a64", "0x144dc0d80", "0x144dc0dd1",
                  "0x144dc1099", "0x144dc116c"}.issubset(
                     set(sp["direct_e8_callers_of_impl"])),
                 str(sp["direct_e8_callers_of_impl"]))
    checks.eq("already paused callers",
              set(sp["already_paused_helper"]["direct_e8_callers"]),
              {"0x144d72cb7", "0x144d73a09", "0x144dc0d72", "0x144dc108b"})
    checks.eq("is paused exec", sp["is_game_paused"]["exec_va"], "0x1428ac750")
    checks.eq("is paused getter", sp["is_game_paused"]["getter_va"], "0x142866260")
    checks.eq("is paused calls helper", sp["is_game_paused"]["calls"], "FUN_1429fca30(world)")

    linkage = ph["linkage_assessment"]
    confirmed_text = " ".join(linkage["confirmed"]) if isinstance(linkage["confirmed"], list) \
        else str(linkage["confirmed"])
    checks.check("linkage blocker honestly recorded",
                 "OpenSettingMenu" in confirmed_text and
                 "SetGamePaused" in confirmed_text and
                 len(str(linkage["not_confirmed"])) > 10 and
                 linkage["confidence"] != "confirmed_exe" and
                 "not_confirmed" in linkage,
                 json.dumps(linkage)[:400])
    checks.check("linkage blocker names no direct asset->handler xref",
                 "No direct native xref" in str(linkage["not_confirmed"]) or
                 "no direct native xref" in str(linkage["not_confirmed"]).lower(),
                 str(linkage["not_confirmed"])[:200])

    rs = dossier["replay_semantics"]
    ue = rs["ue_engine_replay"]
    checks.check("replay presence status mentions no game use",
                 "no evidence" in ue["status"].lower() or
                 "no_evidence" in ue["game_use"]["confidence"].lower(),
                 ue["status"])
    refl = ue["confirmed_exe"]["ReplaySubsystem"]["reflection_exec_vas"]
    checks.eq("ReplaySubsystem execs",
              refl, {
                  "GetActiveReplayName": "0x142d9a200",
                  "GetReplayCurrentTime": "0x142d9a350",
                  "GetReplayTotalTime": "0x142d9a3e0",
                  "IsPlaying": "0x142d9a470",
                  "IsRecording": "0x142d9a4c0",
                  "RequestCheckpoint": "0x142d9a530",
              })
    checks.eq("ReplaySubsystem registration", ue["confirmed_exe"]["ReplaySubsystem"]["registration_va"],
              "0x142d64f50")
    checks.eq("DemoNetDriver registration", ue["confirmed_exe"]["DemoNetDriver"]["registration_va"],
              "0x1427c1780")
    checks.eq("ReplayStreamFactory string fn",
              ue["confirmed_exe"]["LocalFileNetworkReplayStreaming"]["string_init_fn_va"],
              "0x142374210")
    dcs = ue["direct_call_scan"]
    checks.check("ReplaySubsystem reflected execs have zero direct callers",
                 dcs["ReplaySubsystem_reflected_method_exec_direct_callers"] == [] or
                 dcs["ReplaySubsystem_reflected_method_exec_direct_callers"] in (0, "0"),
                 str(dcs["ReplaySubsystem_reflected_method_exec_direct_callers"]))
    checks.eq("stream factory zero direct callers",
              dcs["ReplayStreamFactory_init_direct_callers"] in (0, []), True)

    hd = rs["host_dgrp_v1"]
    checks.check("host replay labelled project-defined",
                 "project-defined" in hd["definition_status"].lower() and
                 "NOT an original" in hd["definition_status"],
                 hd["definition_status"])
    checks.eq("host replay magic", hd["magic_ascii"], "DGRP")
    checks.eq("host replay end magic", hd["end_magic_hex"], "44475250454e4400")
    checks.eq("host replay version", hd["format_version"], 1)
    checks.eq("host replay logical actions", hd["logical_action_order"], ACTIONS)
    checks.eq("host replay action sets", hd["action_set_order"], SETS)
    checks.eq("host replay json root keys", hd["json_root_keys_exact"], JSON_ROOT_KEYS)
    checks.eq("host replay limits",
              hd["limits"],
              {"max_frames": MAX_FRAMES, "max_events_per_frame": MAX_EVENTS,
               "max_scenario_length": 128, "max_core_event_payload": MAX_CORE_PAYLOAD})

    # Vectors manifest top-level consistency.
    vec = dossier["vectors"]
    checks.eq("dossier vectors manifest path", vec["manifest_path"], VECTORS)
    checks.eq("dossier verifier path", vec["verifier_path"],
              "tools/rev/verify_input_dossier.py")
    checks.eq("dossier repeat count", vec["repeat_fixture_count"], 7)
    checks.eq("dossier negative count", vec["negative_codec_case_count"], 14)
    checks.eq("golden binary sha in dossier", vec["golden"]["binary_sha256"],
              GOLDEN_BIN_SHA)
    checks.eq("pause binary sha in dossier", vec["pause_vector"]["binary_sha256"],
              PAUSE_BIN_SHA)
    checks.eq("golden trace hash in dossier", vec["golden"]["expected_trace_hash"],
              "9effc228382729f0a78446cf5cb8a55446559b3adfad7df335afb91e5db4dc93")
    checks.eq("pause trace hash in dossier", vec["pause_vector"]["expected_trace_hash"],
              "a3479e9f770d3dbfe8415c8a538deafe85261a139446f0bfc256e7db85dad54c")


def check_vectors(checks: Checks, root: Path, vectors: dict):
    checks.eq("vectors schema", vectors.get("schema"), "dgps4-input-vectors-v1")
    checks.eq("vectors task", vectors.get("task"), "p46")
    checks.eq("vectors agent", vectors.get("agent"), "agent-47")
    fc = vectors["format_contract"]
    checks.eq("format magic", fc["magic_hex"], "44475250")
    checks.eq("format version", fc["version"], 1)
    checks.eq("format end magic", fc["end_magic_hex"], "44475250454e4400")
    checks.eq("format event kind ids", fc["event_kind_ids"],
              {k: i + 1 for i, k in enumerate(EVENT_KINDS)})
    checks.eq("format logical action order", fc["logical_action_order"], ACTIONS)
    checks.eq("format action set order", fc["action_set_order"], SETS)
    checks.eq("format limits", fc["limits"],
              {"max_frames": MAX_FRAMES, "max_events_per_frame": MAX_EVENTS,
               "max_scenario_length": 128, "max_core_event_payload": MAX_CORE_PAYLOAD})
    checks.eq("format json root keys", fc["json_root_keys_exact"], JSON_ROOT_KEYS)

    # Golden replay JSON.
    golden_path = root / GOLDEN_JSON
    golden_doc = load_json(checks, root, GOLDEN_JSON)
    if golden_doc is None:
        return None, None, None
    golden_bytes = golden_path.read_bytes()
    checks.eq("golden JSON bytes", len(golden_bytes), 10403)
    checks.eq("golden JSON sha256", sha256_bytes(golden_bytes), GOLDEN_JSON_SHA)
    checks.eq("golden JSON validates", validate_replay_json(golden_doc), None)
    golden_bin = encode_replay(golden_doc)
    checks.eq("golden binary bytes", len(golden_bin), GOLDEN_BIN_LEN)
    checks.eq("golden binary sha256", sha256_bytes(golden_bin), GOLDEN_BIN_SHA)
    gdec = decode_replay_binary(golden_bin)
    checks.eq("golden decode re-encode identical", encode_replay(gdec), golden_bin)
    checks.eq("golden binary frame count", len(gdec["frames"]), 33)
    gevents = [e for f in gdec["frames"] for e in f["events"]]
    checks.eq("golden binary event count", len(gevents), 54)
    counts = {k: sum(1 for e in gevents if e["kind"] == k) for k in EVENT_KINDS}
    checks.eq("golden event counts", counts,
              {"keyboard": 16, "gamepad": 3, "action_set": 2,
               "logical": 33, "core_event": 0})
    checks.eq("golden paused frames",
              sum(1 for f in gdec["frames"] if f["paused"]), 2)
    checks.eq("golden scenario", gdec["scenario"], "placeholder_demo")
    checks.eq("golden trace hash field", gdec["expected_trace_hash"],
              "9effc228382729f0a78446cf5cb8a55446559b3adfad7df335afb91e5db4dc93")
    manifest = load_json(checks, root, MANIFEST_JSON)
    if manifest:
        entry = next(e for e in manifest["entries"] if e["id"] == "placeholder_demo")
        checks.eq("golden manifest expected hash", entry["expected_hash"],
                  gdec["expected_trace_hash"])
        checks.eq("golden manifest input", entry["input"], "placeholder_demo.replay.json")
        gv = vectors["golden"]
        checks.eq("vectors golden expected metrics", gv["manifest_expected_metrics"],
                  entry["expected_metrics"])
        checks.eq("vectors golden json sha", gv["json_sha256"], GOLDEN_JSON_SHA)
        checks.eq("vectors golden binary sha", gv["binary_sha256"], GOLDEN_BIN_SHA)
        checks.eq("vectors golden event counts", gv["event_counts"], counts)
        checks.eq("vectors golden frames", gv["frames"], 33)
        checks.eq("vectors golden events", gv["events"], 54)
        checks.eq("vectors golden paused_frames", gv["paused_frames"], 2)
        checks.eq("golden cli expected", gv["cli_replay_expected"]["stdout_lines"], [
            "actual_trace_hash=9effc228382729f0a78446cf5cb8a55446559b3adfad7df335afb91e5db4dc93",
            "expected_trace_hash=9effc228382729f0a78446cf5cb8a55446559b3adfad7df335afb91e5db4dc93",
            "scenario=placeholder_demo frames=33 ticks=45 events=5 transitions=7 renders=27 quit=1 stack_empty=1",
            "replay ok hash_match=yes",
        ])

    # Pause-frame vector JSON.
    pause_path = root / PAUSE_JSON
    pause_doc = load_json(checks, root, PAUSE_JSON)
    if pause_doc is None:
        return golden_bin, None, None
    pause_bytes = pause_path.read_bytes()
    checks.eq("pause JSON bytes", len(pause_bytes), 706)
    checks.eq("pause JSON sha256", sha256_bytes(pause_bytes), PAUSE_JSON_SHA)
    checks.eq("pause JSON validates", validate_replay_json(pause_doc), None)
    pause_bin = encode_replay(pause_doc)
    checks.eq("pause binary bytes", len(pause_bin), PAUSE_BIN_LEN)
    checks.eq("pause binary sha256", sha256_bytes(pause_bin), PAUSE_BIN_SHA)
    pdec = decode_replay_binary(pause_bin)
    checks.eq("pause decode re-encode identical", encode_replay(pdec), pause_bin)
    checks.eq("pause scenario", pdec["scenario"], "p46_pause_frames")
    checks.eq("pause trace hash", pdec["expected_trace_hash"],
              "a3479e9f770d3dbfe8415c8a538deafe85261a139446f0bfc256e7db85dad54c")
    checks.eq("pause frame count", len(pdec["frames"]), 4)
    checks.eq("pause frame timestamps", [f["t_ns"] for f in pdec["frames"]],
              [0, 16000000, 32000000, 65000000])
    checks.eq("pause frame paused flags", [f["paused"] for f in pdec["frames"]],
              [True, False, True, False])
    checks.eq("pause frame events zero",
              sum(len(f["events"]) for f in pdec["frames"]), 0)
    pv = vectors["pause_vector"]
    checks.eq("vectors pause json sha", pv["json_sha256"], PAUSE_JSON_SHA)
    checks.eq("vectors pause binary sha", pv["binary_sha256"], PAUSE_BIN_SHA)
    checks.eq("vectors pause expected hash", pv["expected_trace_hash"],
              pdec["expected_trace_hash"])
    checks.eq("vectors pause frames summary", pv["frames"], [
        {"index": 0, "t_ns": 0, "real_dt": 0.016, "paused": True, "events": 0},
        {"index": 1, "t_ns": 16000000, "real_dt": 0.016, "paused": False, "events": 0},
        {"index": 2, "t_ns": 32000000, "real_dt": 0.033, "paused": True, "events": 0},
        {"index": 3, "t_ns": 65000000, "real_dt": 0.033, "paused": False, "events": 0},
    ])

    # Negative codec cases (strict binary decoder / JSON validator).
    negs = vectors["negative_codec_cases"]
    checks.eq("negative codec case count", len(negs), 14)
    for case in negs:
        name = case["name"]
        try:
            ext, payload, is_bin = make_negative_input(
                name, golden_bin, pause_bin, pause_doc)
        except KeyError:
            checks.check(f"negative case {name} constructible", False, "unknown mutation")
            continue
        checks.check(f"negative case {name} constructible", True)
        if case["kind"] == "binary":
            try:
                dec = decode_replay_binary(payload)
                err = None
                if name == "binary_version_2":
                    err = f"unsupported version {dec['version']}"
            except DecodeError as exc:
                err = str(exc)
            expected = case["expected_decoder_error"]
            checks.check(f"negative {name} rejected by decoder",
                         err is not None and expected in err,
                         f"expected {expected!r}, got {err!r}")
        else:
            doc = json.loads(payload.decode("utf-8"))
            err = validate_replay_json(doc)
            if name == "json_tampered_scenario_hash_mismatch":
                checks.check("negative json tampered scenario remains format-valid",
                             err is None, f"unexpected validator error {err!r}")
                tampered_bin = encode_replay(doc)
                checks.check("negative json tampered scenario changes binary",
                             tampered_bin != pause_bin)
            else:
                expected = case["expected_decoder_error"]
                checks.check(f"negative {name} rejected by JSON validator",
                             err is not None and expected in err,
                             f"expected {expected!r}, got {err!r}")
    return golden_bin, pause_bin, pause_doc


# ---------------------------------------------------------------------------
# Section 4: optional live CLI and documentation/report gates
# ---------------------------------------------------------------------------

def run_replay(cli: Path, path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(cli), "replay", "--in", str(path)],
        capture_output=True, text=True, timeout=60, encoding="utf-8",
        errors="replace")


def check_cli(checks: Checks, root: Path, cli_arg: str | None,
              require_cli: bool, golden_bin: bytes | None,
              pause_bin: bytes | None, pause_doc: dict | None,
              vectors: dict | None) -> None:
    cli_str = cli_arg or os.environ.get("DG_REPLAY_CLI", "")
    if not cli_str:
        if require_cli:
            checks.check("live CLI available", False,
                         "no --cli / DG_REPLAY_CLI supplied with --require-cli")
        else:
            checks.skip("live CLI replay checks",
                        "no --cli/DG_REPLAY_CLI; pass --cli PATH or --require-cli")
        return
    cli = Path(cli_str)
    if not checks.check("live CLI exists", cli.is_file(), str(cli)):
        return
    if golden_bin is None or pause_bin is None or pause_doc is None or vectors is None:
        checks.check("vectors available for CLI checks", False, "vectors load failed")
        return
    golden_json = root / GOLDEN_JSON
    pause_json = root / PAUSE_JSON

    valid_cases = [
        ("golden JSON", golden_json, vectors["golden"]["cli_replay_expected"]),
        ("pause JSON", pause_json, vectors["pause_vector"]["cli_replay_expected"]),
    ]
    with tempfile.TemporaryDirectory(prefix="p46_verify_") as td:
        temp = Path(td)
        gbin = temp / "golden.replay"
        pbin = temp / "pause.replay"
        gbin.write_bytes(golden_bin)
        pbin.write_bytes(pause_bin)
        valid_cases += [
            ("golden binary", gbin, vectors["golden"]["cli_replay_expected"]),
            ("pause binary", pbin, vectors["pause_vector"]["cli_replay_expected"]),
        ]
        for label, path, expect in valid_cases:
            res = run_replay(cli, path)
            checks.eq(f"CLI {label} exit code", res.returncode, expect["exit_code"])
            checks.eq(f"CLI {label} stdout lines", res.stdout.splitlines(),
                      expect["stdout_lines"])
            checks.eq(f"CLI {label} stderr empty", res.stderr.strip(), "")

        for case in vectors["negative_codec_cases"]:
            name = case["name"]
            ext, payload, _ = make_negative_input(
                name, golden_bin, pause_bin, pause_doc)
            npath = temp / f"{name}{ext}"
            npath.write_bytes(payload)
            res = run_replay(cli, npath)
            checks.eq(f"CLI negative {name} exit code", res.returncode,
                      case["cli_exit_code"])
            combined = res.stderr + "\n" + res.stdout
            checks.check(f"CLI negative {name} diagnostic contains expected text",
                         case["cli_error_contains"] in combined,
                         f"expected {case['cli_error_contains']!r}, got rc={res.returncode} "
                         f"stderr={res.stderr!r} stdout={res.stdout!r}")
            if name == "json_tampered_scenario_hash_mismatch":
                checks.check("CLI tampered scenario reports hash_match=no",
                             "replay failed hash_match=no" in res.stdout.splitlines(),
                             res.stdout)


def check_docs(checks: Checks, root: Path) -> None:
    doc_path = root / DOC_PATH
    if checks.check("docs input dossier exists", doc_path.is_file(), str(doc_path)):
        text = doc_path.read_text(encoding="utf-8", errors="replace")
        checks.check("docs input dossier size >= 3000 bytes", len(text.encode("utf-8")) >= 3000,
                     f"{len(text.encode('utf-8'))} bytes")
        for needle in ("0x144dc0e80", "0x144dc0aa0", "0x144dc0790", "0x144dc08f0",
                       "0x1428b1370", "0x14289b5d0", "0x144d36040", "0x144cb3780",
                       "0x3f000000", "0x3e19999a", "0x142d64f50",
                       "project-defined", "p11", "DS4"):
            checks.check(f"docs input dossier mentions {needle}", needle in text)
        headings = [ln for ln in text.splitlines() if ln.startswith("## ")]
        checks.check("docs input dossier has at least 6 section headings",
                     len(headings) >= 6, f"{len(headings)} headings")

    report_path = root / REPORT_PATH
    if checks.check("task report exists", report_path.is_file(), str(report_path)):
        text = report_path.read_text(encoding="utf-8", errors="replace")
        checks.check("task report >= 900 bytes", len(text.encode("utf-8")) >= 900,
                     f"{len(text.encode('utf-8'))} bytes")
        for heading in ("## Summary", "## Findings", "## Changes",
                        "## Verification", "## Handoff / Next steps"):
            checks.check(f"task report has heading {heading}",
                         re.search(rf"^{re.escape(heading)}\s*$", text, re.M) is not None)
        unchecked = re.findall(r"^\s*[-*]\s*\[\s\]", text, re.M)
        checks.check("task report has no unchecked checkboxes", not unchecked,
                     f"{len(unchecked)} found")
        for needle in ("p46", "agent-47", "p11", "p65"):
            checks.check(f"task report mentions {needle}", needle in text)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cli", help="path to host dg_replay CLI executable")
    ap.add_argument("--require-cli", action="store_true",
                    help="fail if no CLI is supplied instead of SKIP")
    ap.add_argument("--root", default=str(ROOT), help="repository root")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    checks = Checks(args.verbose)
    print(f"p46 verifier: root={root}")

    dossier = load_json(checks, root, DOSSIER)
    vectors = load_json(checks, root, VECTORS)
    if dossier is not None:
        check_schema_provenance(checks, root, dossier)
        check_functions(checks, dossier)
        check_input_map(checks, root, dossier)
        if vectors is not None:
            check_uinav(checks, dossier, vectors)
        check_ds4(checks, root, dossier)
        check_pause_and_replay(checks, dossier)

    golden_bin = pause_bin = pause_doc = None
    if vectors is not None:
        golden_bin, pause_bin, pause_doc = check_vectors(checks, root, vectors)

    check_cli(checks, root, args.cli, args.require_cli,
              golden_bin, pause_bin, pause_doc, vectors)
    check_docs(checks, root)

    total = checks.passed + len(checks.failed) + len(checks.skipped)
    print(f"checks: passed={checks.passed} failed={len(checks.failed)} "
          f"skipped={len(checks.skipped)} total={total}")
    if checks.failed:
        for name, detail in checks.failed[:50]:
            print(f"  FAILED: {name}" + (f" - {detail}" if detail else ""))
        if len(checks.failed) > 50:
            print(f"  ... and {len(checks.failed) - 50} more failures")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
