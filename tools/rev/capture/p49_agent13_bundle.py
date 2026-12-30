#!/usr/bin/env python3
"""p49 agent-13: independent verifier + compact text-bundle packer for
seeded-save "Continue" capture runs of the ORIGINAL shipping UE 5.8 exe under
D3D11 WARP (960x540 windowed).

Scope (helper slice)
--------------------
The run directory is produced by the frozen standalone driver
`p49_agent33_continue.py` from branch `agent-33/help-p49` at commit
a3caaf1 (driver sha256 recorded in the bundle's run metadata; this tool does
not import or execute that driver).  This tool re-derives every claim from
the raw run on disk with its own stdlib PNG decoder:

  * every trace screenshot file exists, its bytes/sha256/dimensions/size match
    the trace record and are <= 1 MiB;
  * 4x4 block-luma signature, mean block luma, non-black pixel percentage and
    the nearest p02 golden reference are recomputed from the decoded pixels
    and compared with the trace record;
  * every anchored screenshot's anchor evaluation (`best_ref`, `best_score`,
    `ok`) is recomputed from the pixels and from the `agent_done.json` anchor
    table (best-scoring shot per anchor must match);
  * every input record is `mode == "sendinput"` and input counts are tallied;
  * save-state evidence (pre/post seed hashes, post-round autosave growth) is
    checked against the seed hashes recorded in env.json/trace.

`--publish` then writes a compact UTF-8 text-only bundle (no PNG/raw media):

    <bundle>/
      manifest.json                     sha256/size of every file (LF bytes)
      refs_p02_4x4.json                 copy of the 32 p02 golden 4x4 refs
      <prefix>/env.json                 driver env record (LF-normalized)
      <prefix>/trace.jsonl              driver trace, records verbatim (LF)
      <prefix>/shots.sha256             one line per shot: sha256 bytes dims
                                        scale luma nonblack nearest/score
      <prefix>/anchors.json             independent recomputation per anchor
      <prefix>/summary.json             counts, inputs, saves, coverage
      <prefix>/shots/<file>.png.b64     curated key frames (text base64)
      <prefix>/shots/<file>.sha256      sha256 of the decoded PNG bytes

`--verify-bundle` re-checks a published bundle offline from text alone:
manifest hashes/sizes, LF endings, no forbidden binary suffixes, every
`.png.b64` decodes to a PNG whose sha256 matches its `.sha256` and whose
dimensions/bytes are <= 1 MiB, and the decoded key frames reproduce the
anchor scores recorded in `<prefix>/anchors.json`.

`--self-test` runs synthetic PNG/sig/anchor/tamper tests.

Exit codes: 0 ok, 1 verification problems, 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import re
import struct
import sys
import tempfile
import zlib
from pathlib import Path

SCHEMA_BUNDLE = "dgps4.p49_agent13_bundle/1"
SCHEMA_SUMMARY = "dgps4.p49_agent13_summary/1"
SCHEMA_ANCHORS = "dgps4.p49_agent13_anchors/1"
SCHEMA_VERIFY = "dgps4.p49_agent13_verify/1"
SCHEMA_REFS = "dgps4.p49_agent33_refs/1"
SCHEMA_DRIVER_TRACE = "dgps4.p49_agent33_trace/1"

EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_EXE_BYTES = 151393064
EXPECTED_SEED_GAME_SHA256 = "03258026aa95d6279052c046d9e54fd169d243c592f564df1a4900935fae9193"
EXPECTED_SEED_SYSTEM_SHA256 = "7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0"
MAX_SHOT_BYTES = 1048576
BLOCK = 4
DIFF_LUMA = 12

# Same anchor contract the driver records (p02 960x540 golden frame names).
ANCHOR_SPECS = {
    "title_continue": (["139_title_after_save_b.png"], 0.15),
    "bar_round1_turn1": (["057_bar_idle_1.png", "058_bar_viewhand.png"], 0.22),
    "pause_menu": (["127_ingame_pause4.png"], 0.12),
    "settings_general": (["129_ingame_settings2.png"], 0.12),
    "settings_language": (["012_settings_language.png"], 0.12),
    "drink_select": (["086_drink_choose_mid.png"], 0.18),
    "level_popup": (["118_after_fade.png"], 0.06),
    "level_stats_screen": (["121_after_level_ok2.png"], 0.06),
    # Post-round exploration uses the same scene as p02 142/149 but the
    # post-round camera/lighting differs: measured 0.18-0.19 on a51 (next
    # candidate >0.50), so accept <=0.25 (kept in sync with the driver).
    "post_round_explore": (["142_continue_load3.png", "149_explore_w3.png"], 0.25),
    "deception_cards": (["144_deception_click_b.png"], 0.06),
    "to_title_confirm": (["137_to_title_dlg_b.png"], 0.06),
    "title_after_autosave": (["139_title_after_save_b.png"], 0.15),
    "continue_explore": (["142_continue_load3.png"], 0.12),
    "explore_walk": (["149_explore_w3.png"], 0.15),
    "search_talk": (["152_search_talk_d1.png"], 0.15),
    "search_talk_c4": (["157_search_talk_c4.png"], 0.10),
    "final_explore": (["142_continue_load3.png", "149_explore_w3.png"], 0.25),
}

# Brief-screen coverage map for the seeded-Continue route.  Each entry maps a
# p49 brief screen class to the anchor(s)/shot tag prefixes that evidence it in
# this run, plus where the fresh-launch route (other helpers) owns it.
COVERAGE_PLAN = [
    ("boot_to_title", ["title_continue"], "health notice -> splash -> title (Continue lit)"),
    ("language_select", [], "NOT in seeded route (SystemData.sav present); owned by fresh-launch helpers agent-19/51/21"),
    ("new_game_menu_nav", ["title_continue", "to_title_confirm", "deception_cards"],
     "seeded Continue + in-game pause/deception + Title confirm navigation"),
    ("bar_round_drink", ["bar_round1_turn1", "drink_select"], "Level 1 Round 1 Turn 1 board + 3-glass drink choose"),
    ("bar_round_skill_deck", ["bar_round1_turn1"], "Turn 2 board / View Hand skill card / Pick-a-Shot shots in trace tags"),
    ("bar_round_fam", [], "Fam Soule on bar board; dedicated Fam cut-in/trick owned by fresh-launch route"),
    ("search_branch", ["search_talk", "search_talk_c4"], "E Talk dialogue ('Bottoms up.') + toast/search dialogue"),
    ("result_screen", ["level_popup", "level_stats_screen"], "LEVEL tutorial popup ('Autosave Complete') + LEVEL stats/OK"),
    ("pause_settings", ["pause_menu", "settings_general", "settings_language"],
     "in-round pause + settings General/Language; post-round pause/deception in trace"),
    ("cutscene_video", [], "opening/boot videos owned by fresh-launch helpers agent-19/51; seeded route has dialogue fades"),
]


def utc_now() -> str:
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def lf_bytes(text: str) -> bytes:
    return text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(lf_bytes(text))


# ---------------------------------------------------------------------------
# PNG codec (stdlib only; 8-bit non-interlaced RGB, filters 0-4)
# ---------------------------------------------------------------------------
PNG_SIG = b"\x89PNG\r\n\x1a\n"


def _chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def encode_png_rgb(rgb: bytes, w: int, h: int, level: int = 6) -> bytes:
    stride = w * 3
    if len(rgb) != stride * h:
        raise ValueError("rgb size mismatch")
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return PNG_SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw), level)) + _chunk(b"IEND", b"")


def decode_png(data: bytes):
    """Decode an 8-bit non-interlaced RGB PNG -> (w, h, rgb_bytes)."""
    if data[:8] != PNG_SIG:
        raise ValueError("not a PNG")
    pos = 8
    idat = bytearray()
    w = h = None
    seen_end = False
    while pos + 8 <= len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        if len(chunk) != ln:
            raise ValueError("truncated PNG chunk")
        crc = struct.unpack(">I", data[pos + 8 + ln:pos + 12 + ln])[0]
        if zlib.crc32(typ + chunk) & 0xFFFFFFFF != crc:
            raise ValueError(f"bad PNG CRC in {typ!r}")
        pos += 12 + ln
        if typ == b"IHDR":
            if ln != 13:
                raise ValueError("bad IHDR length")
            w, h, bd, ct, comp, filt, im = struct.unpack(">IIBBBBB", chunk)
            if bd != 8 or ct != 2 or comp != 0 or filt != 0 or im != 0:
                raise ValueError(f"unsupported PNG format bd={bd} ct={ct} interlace={im}")
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            seen_end = True
            break
    if w is None or not seen_end:
        raise ValueError("missing IHDR/IEND")
    raw = zlib.decompress(bytes(idat))
    stride = w * 3
    if len(raw) != (stride + 1) * h:
        raise ValueError("bad PNG raw size")
    rows = []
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
            raise ValueError(f"bad PNG filter {f}")
        rows.append(line)
        prev = line
    return w, h, b"".join(bytes(r) for r in rows)


# ---------------------------------------------------------------------------
# Signature + anchor math (p02 4x4 block mean-luma contract)
# ---------------------------------------------------------------------------
def rgb_sig_stats(rgb: bytes, w: int, h: int, block: int = BLOCK):
    if w % block or h % block:
        raise ValueError(f"{w}x{h} not a multiple of {block}")
    stride = w * 3
    inv = 1.0 / (block * block)
    sig = []
    for by in range(0, h, block):
        rows = [rgb[(by + dy) * stride:(by + dy + 1) * stride] for dy in range(block)]
        for bx in range(0, w, block):
            r = g = b = 0
            base = bx * 3
            for row in rows:
                for dx in range(block):
                    o = base + dx * 3
                    r += row[o]
                    g += row[o + 1]
                    b += row[o + 2]
            sig.append(int((0.299 * r + 0.587 * g + 0.114 * b) * inv))
    nonblack = 0
    for y in range(h):
        row = rgb[y * stride:(y + 1) * stride]
        for o in range(0, len(row), 3):
            if row[o] + row[o + 1] + row[o + 2] > 24:
                nonblack += 1
    luma = sum(sig) / len(sig)
    return sig, luma, nonblack * 100.0 / (w * h)


def sig_diff(a, b, diff_luma: int = DIFF_LUMA) -> float:
    if not a or not b or len(a) != len(b):
        return 1.0
    n = 0
    for x, y in zip(a, b):
        d = x - y
        if d > diff_luma or d < -diff_luma:
            n += 1
    return n / len(a)


def load_refs(path: Path):
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if doc.get("schema") != SCHEMA_REFS:
        raise ValueError(f"unexpected refs schema: {doc.get('schema')}")
    refs = {}
    for name, r in doc["refs"].items():
        raw = zlib.decompress(base64.b64decode(r["sig_zlib_b64"]))
        if sha256_bytes(raw) != r["sig_sha256"]:
            raise ValueError(f"ref sig hash mismatch: {name}")
        sig = list(raw)
        if len(sig) != r["sig_blocks"][0] * r["sig_blocks"][1]:
            raise ValueError(f"ref sig length mismatch: {name}")
        refs[name] = {"sig": sig, "sha256": r["sha256"], "bytes": r["bytes"],
                      "width": r["width"], "height": r["height"]}
    return doc, refs


def nearest_refs(sig, refs: dict, top: int = 5):
    scored = sorted((sig_diff(sig, r["sig"]), name) for name, r in refs.items())
    return ([{"ref": name, "score": round(s, 6)} for s, name in scored[:top]],
            (float(scored[0][0]), scored[0][1]))


def anchor_eval(sig, refs: dict, anchor: str):
    allowed, thresh = ANCHOR_SPECS[anchor]
    best = None
    for name in allowed:
        if name not in refs:
            raise KeyError(f"anchor ref missing: {name}")
        s = sig_diff(sig, refs[name]["sig"])
        if best is None or s < best[0]:
            best = (s, name)
    return {"anchor": anchor, "allowed": allowed, "threshold": thresh,
            "best_ref": best[1], "best_score": round(float(best[0]), 6),
            "ok": bool(best[0] <= thresh)}


# ---------------------------------------------------------------------------
# Raw-run analysis
# ---------------------------------------------------------------------------
def analyze_run(raw_dir: Path, refs_path: Path) -> dict:
    raw_dir = Path(raw_dir)
    problems: list[str] = []
    env = json.loads((raw_dir / "env.json").read_text(encoding="utf-8"))
    done = json.loads((raw_dir / "agent_done.json").read_text(encoding="utf-8"))
    refs_doc, refs = load_refs(refs_path)
    refs_sha = sha256_file(refs_path)

    if env.get("exe_sha256") != EXPECTED_EXE_SHA256:
        problems.append(f"env exe_sha256 mismatch: {env.get('exe_sha256')}")
    if env.get("exe_bytes") != EXPECTED_EXE_BYTES:
        problems.append(f"env exe_bytes mismatch: {env.get('exe_bytes')}")
    if env.get("seed_game_sha256") != EXPECTED_SEED_GAME_SHA256:
        problems.append(f"seed_game_sha256 mismatch: {env.get('seed_game_sha256')}")
    if env.get("seed_system_sha256") != EXPECTED_SEED_SYSTEM_SHA256:
        problems.append(f"seed_system_sha256 mismatch: {env.get('seed_system_sha256')}")
    if env.get("refs_sha256") != refs_sha:
        problems.append(f"refs_sha256 mismatch: env={env.get('refs_sha256')} file={refs_sha}")

    trace_path = raw_dir / "trace.jsonl"
    records = []
    for i, line in enumerate(trace_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except Exception as e:  # noqa: BLE001
            problems.append(f"trace line {i}: invalid json: {e}")
    seqs = [r.get("seq") for r in records]
    if seqs != list(range(1, len(records) + 1)):
        problems.append("trace seq not contiguous 1..N")
    for r in records:
        if r.get("schema") != SCHEMA_DRIVER_TRACE:
            problems.append(f"trace seq {r.get('seq')}: unexpected schema {r.get('schema')!r}")
            break

    shots = []
    inputs = []
    shot_by_file = {}
    shot_by_tag = {}
    sig_by_file = {}
    max_shot_bytes = 0
    total_bytes = 0
    for rec in records:
        t = rec.get("type")
        if t == "input":
            inputs.append(rec)
            continue
        if t != "screenshot":
            continue
        frel = rec.get("file", "")
        fpath = raw_dir / frel
        entry = {"seq": rec.get("seq"), "tag": rec.get("tag"), "file": frel,
                 "trace_sha256": rec.get("png_sha256"), "trace_bytes": rec.get("png_bytes")}
        if not fpath.is_file():
            problems.append(f"missing screenshot file {frel}")
            entry["problems"] = ["missing"]
            shots.append(entry)
            continue
        data = fpath.read_bytes()
        max_shot_bytes = max(max_shot_bytes, len(data))
        total_bytes += len(data)
        sha = sha256_bytes(data)
        entry["sha256"] = sha
        entry["bytes"] = len(data)
        if len(data) > MAX_SHOT_BYTES:
            problems.append(f"{frel}: exceeds 1 MiB ({len(data)} B)")
        if sha != rec.get("png_sha256"):
            problems.append(f"{frel}: sha256 {sha} != trace {rec.get('png_sha256')}")
        if len(data) != rec.get("png_bytes"):
            problems.append(f"{frel}: bytes {len(data)} != trace {rec.get('png_bytes')}")
        if "bgra_sha256" in rec:
            entry["bgra_sha256"] = rec["bgra_sha256"]
        try:
            w, h, rgb = decode_png(data)
        except Exception as e:  # noqa: BLE001
            problems.append(f"{frel}: PNG decode failed: {e}")
            entry["problems"] = [f"decode: {e}"]
            shots.append(entry)
            continue
        entry["width"], entry["height"] = w, h
        if (w, h) != (rec.get("width"), rec.get("height")):
            problems.append(f"{frel}: dims {w}x{h} != trace {rec.get('width')}x{rec.get('height')}")
        entry["scale"] = rec.get("scale")
        if rec.get("scale") != 1.0 or (w, h) != (960, 540):
            problems.append(f"{frel}: non-native capture {w}x{h} scale={rec.get('scale')}")
            entry["problems"] = ["non-native"]
            shots.append(entry)
            continue
        sig, luma, nb = rgb_sig_stats(rgb, w, h)
        entry["luma"] = round(luma, 3)
        entry["nonblack_pct"] = round(nb, 3)
        if abs(luma - rec.get("luma", -1)) > 0.05:
            problems.append(f"{frel}: luma {luma:.3f} != trace {rec.get('luma')}")
        if abs(nb - rec.get("nonblack_pct", -1)) > 0.05:
            problems.append(f"{frel}: nonblack {nb:.3f} != trace {rec.get('nonblack_pct')}")
        top, (best_s, best_name) = nearest_refs(sig, refs, top=5)
        entry["nearest"] = best_name
        entry["nearest_score"] = round(best_s, 6)
        entry["top5"] = top
        if best_name != rec.get("nearest") or abs(best_s - rec.get("nearest_score", -1)) > 2e-4:
            problems.append(f"{frel}: nearest {best_name}:{best_s:.6f} != trace "
                            f"{rec.get('nearest')}:{rec.get('nearest_score')}")
        if "anchor" in rec and rec["anchor"]:
            anc = rec["anchor"].get("anchor")
            if anc not in ANCHOR_SPECS:
                problems.append(f"{frel}: unknown anchor {anc!r} in trace")
            else:
                ev = anchor_eval(sig, refs, anc)
                entry["anchor"] = ev
                sig_by_file[frel] = sig
                tr = rec["anchor"]
                for k in ("best_ref", "threshold", "ok"):
                    if ev[k] != tr.get(k):
                        problems.append(f"{frel}: anchor {anc} {k} recomputed {ev[k]!r} != trace {tr.get(k)!r}")
                if abs(ev["best_score"] - tr.get("best_score", -1)) > 2e-4:
                    problems.append(f"{frel}: anchor {anc} score {ev['best_score']} != trace {tr.get('best_score')}")
        shots.append(entry)
        shot_by_file[frel] = entry
        if rec.get("tag") and rec["tag"] not in shot_by_tag:
            shot_by_tag[rec["tag"]] = entry

    # Recompute the driver's per-anchor best table from pixels alone.
    anchors = {}
    for frel, entry in shot_by_file.items():
        if "anchor" not in entry:
            continue
        ev = entry["anchor"]
        anc = ev["anchor"]
        cur = anchors.get(anc)
        if cur is None or (ev["ok"] and not cur["ok"]) or \
                (ev["ok"] == cur["ok"] and ev["best_score"] < cur["best_score"]):
            anchors[anc] = dict(ev, file=frel, tag=entry.get("tag"))
    # Embed the compressed 4x4 sig of each anchor-best shot so a reader of the
    # text-only bundle can recompute every anchor score without the raw PNG.
    for anc, ev in anchors.items():
        raw_sig = bytes(sig_by_file[ev["file"]])
        ev["sig_blocks"] = [240, 135]
        ev["sig_sha256"] = sha256_bytes(raw_sig)
        ev["sig_zlib_b64"] = base64.b64encode(zlib.compress(raw_sig, 9)).decode("ascii")
    # Cross-check against agent_done.json anchors table.  The driver only
    # writes that table when the scenario returns normally; a failed run's
    # agent_done.json has no "anchors" key, in which case the recomputed table
    # above is the sole anchor evidence (noted in completeness below).
    done_anchors = done.get("anchors")
    if done_anchors is not None:
        for anc, ev in anchors.items():
            da = done_anchors.get(anc)
            if not da:
                problems.append(f"anchor {anc}: in trace but missing from agent_done.json")
                continue
            if da.get("best_ref") != ev["best_ref"] or abs(da.get("best_score", -1) - ev["best_score"]) > 2e-4 \
                    or da.get("ok") != ev["ok"]:
                problems.append(f"anchor {anc}: agent_done says {da.get('best_ref')}:{da.get('best_score')}/{da.get('ok')} "
                                f"vs recomputed {ev['best_ref']}:{ev['best_score']}/{ev['ok']}")
        for anc in done_anchors:
            if anc not in anchors:
                problems.append(f"anchor {anc}: in agent_done.json but no anchored trace screenshot")
    elif done.get("status") == "ok":
        problems.append("driver status ok but agent_done.json has no anchors table")

    # Input audit.
    input_counts: dict[str, int] = {}
    modes: dict[str, int] = {}
    for rec in inputs:
        a = str(rec.get("action"))
        input_counts[a] = input_counts.get(a, 0) + 1
        m = str(rec.get("mode"))
        modes[m] = modes.get(m, 0) + 1
        if m != "sendinput":
            problems.append(f"input seq {rec.get('seq')}: mode {m!r} != 'sendinput'")

    # Save evidence.
    saves = {"pre": None, "post": None}
    for rec in records:
        if rec.get("type") == "seed_installed":
            saves["pre"] = rec.get("pre_saves")
        if rec.get("type") == "save_state" and rec.get("phase") == "final":
            saves["post"] = rec.get("post_saves")
    if not saves["pre"]:
        problems.append("trace has no seed_installed pre_saves record")
    if not saves["post"]:
        problems.append("trace has no final save_state record")
    post_game = (saves["post"] or {}).get("GameData.sav") or {}
    post_round_autosave = bool(post_game) and post_game.get("sha256") != EXPECTED_SEED_GAME_SHA256 \
        and (post_game.get("size") or 0) > 2190

    missing_anchors = [k for k in ANCHOR_SPECS if not anchors.get(k, {}).get("ok")]
    completeness = []
    if not post_round_autosave:
        completeness.append("GameData.sav did not change/grow after the round (no post-round autosave)")
    if done.get("status") != "ok":
        completeness.append(f"driver status={done.get('status')} error={done.get('error')}")
    if missing_anchors:
        completeness.append(f"missing anchors: {missing_anchors}")
    status = done.get("status")
    error = done.get("error")
    # A run that hits an ancillary timeout still carries valid evidence for the
    # screens it did capture; report it honestly but only treat data-integrity
    # failures as verification problems.
    integrity_ok = not problems

    result = {
        "schema": "dgps4.p49_agent13_run_analysis/1",
        "raw_dir": str(raw_dir),
        "analyzed_utc": utc_now(),
        "driver": {
            "name": Path((env.get("argv") or [""])[0]).name or "unknown",
            "argv0": (env.get("argv") or [None])[0],
            "sha256": (sha256_file(raw_dir / Path((env.get("argv") or [""])[0]).name)
                       if (env.get("argv") and (raw_dir / Path(env["argv"][0]).name).is_file()) else None),
        },
        "refs_sha256": refs_sha,
        "refs_count": len(refs),
        "env": env,
        "done": {k: v for k, v in done.items() if k != "anchors"},
        "status": status,
        "error": error,
        "shot_count": len(shots),
        "input_count": len(inputs),
        "input_counts": input_counts,
        "input_modes": modes,
        "max_shot_bytes": max_shot_bytes,
        "total_png_bytes": total_bytes,
        "trace_records": len(records),
        "anchors": anchors,
        "missing_anchors": missing_anchors,
        "post_round_autosave": post_round_autosave,
        "saves": saves,
        "shots": shots,
        "problems": problems,
        "integrity_ok": integrity_ok,
        "completeness": completeness,
        "full_run_ok": integrity_ok and not completeness,
    }
    return result


def build_coverage(analysis: dict) -> list[dict]:
    anchors = analysis["anchors"]
    tags = [s["tag"] for s in analysis["shots"] if s.get("tag")]
    out = []
    for name, anc_list, note in COVERAGE_PLAN:
        ev = []
        for a in anc_list:
            x = anchors.get(a)
            if x:
                ev.append({"anchor": a, "ok": x["ok"], "file": x["file"],
                           "best_ref": x["best_ref"], "best_score": x["best_score"]})
        out.append({"screen": name, "evidence": ev,
                    "covered": bool(ev) and all(e["ok"] for e in ev),
                    "note": note})
    return out


# ---------------------------------------------------------------------------
# Bundle publishing
# ---------------------------------------------------------------------------
# Extra representative tags from the agent-13 driver (in addition to every
# anchored best shot, which is always selected automatically).
KEY_SHOT_TAGS = [
    "title_continue", "bar_round1_turn1", "bar_view_hand", "pause_menu",
    "settings_general", "settings_sound", "settings_language", "drink_select",
    "turn2_viewhand", "level_popup", "level_stats_screen",
    "post_round_explore", "post_round_pause", "deception_cards",
    "to_title_confirm", "title_after_autosave", "continue_explore",
    "explore_w3", "search_talk", "search_talk_c4", "search_bar_choose5",
    "final_explore",
]


def pick_key_shots(analysis: dict, prefix: str, raw_dir: Path, override: list[str] | None = None) -> list[dict]:
    """Choose a compact set of representative frames: every anchored best shot
    plus selected tagged frames named in KEY_SHOT_TAGS / override."""
    chosen: dict[str, dict] = {}
    if override:
        by_tag = {}
        for s in analysis["shots"]:
            if s.get("tag") and s["tag"] not in by_tag:
                by_tag[s["tag"]] = s
        for tag in override:
            if tag in by_tag:
                chosen[by_tag[tag]["file"]] = by_tag[tag]
        return list(chosen.values())
    for a, ev in analysis["anchors"].items():
        if ev.get("ok"):
            for s in analysis["shots"]:
                if s["file"] == ev["file"]:
                    chosen[s["file"]] = s
    by_tag = {}
    for s in analysis["shots"]:
        if s.get("tag") and s["tag"] not in by_tag:
            by_tag[s["tag"]] = s
    for tag in KEY_SHOT_TAGS:
        if tag in by_tag and len(chosen) < 16:
            chosen.setdefault(by_tag[tag]["file"], by_tag[tag])
    return list(chosen.values())


def publish_bundle(analysis: dict, raw_dir: Path, bundle_dir: Path, prefix: str,
                   refs_path: Path, driver_sha: str | None, key_override: list[str] | None = None,
                   include_key_shots: bool = False) -> dict:
    """Write the compact text-only evidence bundle for one run.

    Raw PNG screenshots stay on the capture host (never committed): the bundle
    pins every PNG's sha256/bytes/dims/stats in shots.sha256 and embeds the
    compressed 4x4 block-luma sig of every anchor-best shot in anchors.json so
    every anchor score can be recomputed offline without the PNGs.  With
    include_key_shots=True the selected key frames are additionally written as
    base64 text (each decoded PNG <= 1 MiB); the default is off to keep the
    repository small (same convention as analysis/rev/captures/p49_agent33).
    """
    raw_dir = Path(raw_dir)
    bundle_dir = Path(bundle_dir)
    prefix_dir = bundle_dir / prefix
    shots_dir = prefix_dir / "shots"
    # A stale shots/ dir from an earlier publish would desync the manifest.
    if shots_dir.is_dir() and not include_key_shots:
        for old in shots_dir.glob("*"):
            if old.is_file():
                old.unlink()
        try:
            shots_dir.rmdir()
        except OSError:
            pass
    prefix_dir.mkdir(parents=True, exist_ok=True)
    if include_key_shots:
        shots_dir.mkdir(parents=True, exist_ok=True)

    # refs copy (LF, verbatim JSON semantics)
    refs_text = Path(refs_path).read_text(encoding="utf-8")
    write_lf(bundle_dir / "refs_p02_4x4.json", refs_text)

    # env + trace verbatim (LF-normalized text)
    write_lf(prefix_dir / "env.json", json.dumps(analysis["env"], indent=2) + "\n")
    raw_trace_lines = []
    for line in (raw_dir / "trace.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            raw_trace_lines.append(line.strip())
    write_lf(prefix_dir / "trace.jsonl", "\n".join(raw_trace_lines) + "\n")

    # shots.sha256 (every shot)
    lines = ["# sha256  bytes  width  height  scale  luma  nonblack_pct  nearest  score  file"]
    for s in analysis["shots"]:
        if s.get("sha256") and "width" in s:
            lines.append(f"{s['sha256']}  {s['bytes']}  {s['width']}x{s['height']}  {s.get('scale')}  "
                         f"{s.get('luma')}  {s.get('nonblack_pct')}  {s.get('nearest')}:{s.get('nearest_score')}  {s['file']}")
        else:
            lines.append(f"INVALID  {s.get('file')}")
    write_lf(prefix_dir / "shots.sha256", "\n".join(lines) + "\n")

    # Key frame metadata (anchor-best shots + representative tagged shots).
    # Optional text-only base64 copies are added only with include_key_shots.
    key_shots = pick_key_shots(analysis, prefix, raw_dir, key_override)
    key_entries = []
    for s in key_shots:
        src = raw_dir / s["file"]
        data = src.read_bytes()
        if len(data) > MAX_SHOT_BYTES:
            raise ValueError(f"key shot {s['file']} > 1 MiB")
        name = Path(s["file"]).name
        entry = {"file": s["file"], "name": name, "sha256": s["sha256"],
                 "bytes": len(data), "width": s["width"], "height": s["height"],
                 "tag": s.get("tag"), "luma": s.get("luma"),
                 "nonblack_pct": s.get("nonblack_pct"), "nearest": s.get("nearest"),
                 "nearest_score": s.get("nearest_score"),
                 "published_b64": bool(include_key_shots)}
        if include_key_shots:
            b64 = base64.b64encode(data).decode("ascii")
            # wrap at 120 cols for reviewability; LF only
            wrapped = "\n".join(b64[i:i + 120] for i in range(0, len(b64), 120)) + "\n"
            write_lf(shots_dir / (name + ".b64"), wrapped)
            write_lf(shots_dir / (name + ".sha256"), f"{s['sha256']}  {name}\n")
            entry["b64_chars"] = len(b64)
        key_entries.append(entry)

    anchors_doc = {
        "schema": SCHEMA_ANCHORS,
        "run": prefix,
        "specs": {k: {"allowed": v[0], "threshold": v[1]} for k, v in ANCHOR_SPECS.items()},
        "anchors": analysis["anchors"],
        "missing_anchors": analysis["missing_anchors"],
    }
    write_lf(prefix_dir / "anchors.json", json.dumps(anchors_doc, indent=2) + "\n")

    coverage = build_coverage(analysis)
    summary = {
        "schema": SCHEMA_SUMMARY,
        "run": prefix,
        "analyzed_utc": analysis["analyzed_utc"],
        "driver": {"name": analysis["driver"].get("name"), "argv0": analysis["driver"].get("argv0"),
                   "sha256": driver_sha or analysis["driver"]["sha256"]},
        "status": analysis["status"],
        "error": analysis["error"],
        "shot_count": analysis["shot_count"],
        "input_count": analysis["input_count"],
        "input_counts": analysis["input_counts"],
        "input_modes": analysis["input_modes"],
        "max_shot_bytes": analysis["max_shot_bytes"],
        "total_png_bytes": analysis["total_png_bytes"],
        "trace_records": analysis["trace_records"],
        "anchors_ok": sorted(k for k, v in analysis["anchors"].items() if v.get("ok")),
        "anchors_failed": sorted(k for k, v in analysis["anchors"].items() if not v.get("ok")),
        "anchors_missing": sorted(analysis["missing_anchors"]),
        "post_round_autosave": analysis["post_round_autosave"],
        "post_saves": analysis["saves"].get("post"),
        "save_growth": {
            "game_pre": ((analysis["saves"].get("pre") or {}).get("GameData.sav") or {}).get("size"),
            "game_post": ((analysis["saves"].get("post") or {}).get("GameData.sav") or {}).get("size"),
            "game_post_sha256": ((analysis["saves"].get("post") or {}).get("GameData.sav") or {}).get("sha256"),
        },
        "env_core": {
            "host": analysis["env"].get("host"), "windows": analysis["env"].get("windows"),
            "python": analysis["env"].get("python"), "screen": analysis["env"].get("screen"),
            "game_args": analysis["env"].get("game_args"),
            "exe_sha256": analysis["env"].get("exe_sha256"),
            "exe_bytes": analysis["env"].get("exe_bytes"),
            "seed_game_sha256": analysis["env"].get("seed_game_sha256"),
            "seed_game_bytes": analysis["env"].get("seed_game_bytes"),
            "seed_system_sha256": analysis["env"].get("seed_system_sha256"),
            "seed_system_bytes": analysis["env"].get("seed_system_bytes"),
            "refs_sha256": analysis["env"].get("refs_sha256"),
            "captured_utc": analysis["env"].get("captured_utc"),
        },
        "key_shots": key_entries,
        "coverage": coverage,
        "integrity_ok": analysis["integrity_ok"],
        "full_run_ok": analysis["full_run_ok"],
        "completeness_notes": analysis.get("completeness", []),
        "problems": analysis["problems"],
    }
    write_lf(prefix_dir / "summary.json", json.dumps(summary, indent=2) + "\n")

    return write_manifest(bundle_dir)


def write_manifest(bundle_dir: Path) -> dict:
    bundle_dir = Path(bundle_dir)
    files = []
    for p in sorted(bundle_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(bundle_dir).as_posix()
        if rel == "manifest.json":
            continue
        data = p.read_bytes()
        files.append({"path": rel, "bytes": len(data), "sha256": sha256_bytes(data)})
    manifest = {
        "schema": SCHEMA_BUNDLE,
        "created_utc": utc_now(),
        "generator": "tools/rev/capture/p49_agent13_bundle.py",
        "files": files,
        "total_bytes": sum(f["bytes"] for f in files),
        "file_count": len(files),
    }
    write_lf(bundle_dir / "manifest.json", json.dumps(manifest, indent=2) + "\n")
    return manifest


# ---------------------------------------------------------------------------
# Bundle verification (text only)
# ---------------------------------------------------------------------------
FORBIDDEN_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".exe", ".dll",
                      ".pak", ".ucas", ".utoc", ".wav", ".wem", ".ogg", ".mp3", ".mp4",
                      ".sav", ".zip", ".7z", ".bin"}


def verify_bundle(bundle_dir: Path, refs_path: Path | None = None) -> dict:
    bundle_dir = Path(bundle_dir)
    problems: list[str] = []
    manifest_p = bundle_dir / "manifest.json"
    if not manifest_p.is_file():
        return {"schema": SCHEMA_VERIFY, "ok": False, "problems": ["missing manifest.json"]}
    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    if manifest.get("schema") != SCHEMA_BUNDLE:
        problems.append(f"manifest schema {manifest.get('schema')!r}")
    listed = {f["path"]: f for f in manifest.get("files", [])}
    actual = {}
    for p in sorted(bundle_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(bundle_dir).as_posix()
        if rel == "manifest.json":
            continue
        actual[rel] = p
    for rel in sorted(set(listed) - set(actual)):
        problems.append(f"manifest lists missing file {rel}")
    for rel in sorted(set(actual) - set(listed)):
        problems.append(f"unlisted file in bundle {rel}")
    total = 0
    for rel, p in actual.items():
        data = p.read_bytes()
        total += len(data)
        suf = p.suffix.lower()
        if suf in FORBIDDEN_SUFFIXES:
            problems.append(f"forbidden binary suffix in bundle: {rel}")
        if b"\r\n" in data:
            problems.append(f"CRLF line endings in text file: {rel}")
        f = listed.get(rel)
        if not f:
            continue
        if len(data) != f.get("bytes"):
            problems.append(f"{rel}: bytes {len(data)} != manifest {f.get('bytes')}")
        if sha256_bytes(data) != f.get("sha256"):
            problems.append(f"{rel}: sha256 != manifest")
        if suf != ".json" and suf != ".jsonl" and p.name != "shots.sha256" and suf != ".md":
            try:
                data.decode("utf-8")
            except UnicodeDecodeError:
                problems.append(f"{rel}: not UTF-8 text")
    if total != manifest.get("total_bytes"):
        problems.append(f"total_bytes {total} != manifest {manifest.get('total_bytes')}")
    if len(actual) != manifest.get("file_count"):
        problems.append(f"file_count {len(actual)} != manifest {manifest.get('file_count')}")

    # refs + per-run verification
    refs_file = bundle_dir / "refs_p02_4x4.json"
    refs = None
    if not refs_file.is_file():
        problems.append("missing refs_p02_4x4.json")
    else:
        try:
            _, refs = load_refs(refs_file)
        except Exception as e:  # noqa: BLE001
            problems.append(f"refs load failed: {e}")
    if refs_path is not None:
        try:
            _, refs = load_refs(Path(refs_path))
        except Exception as e:  # noqa: BLE001
            problems.append(f"external refs load failed: {e}")

    run_dirs = sorted({p.parent for p in actual.values() if p.name == "summary.json"})
    run_reports = []
    expected_specs = {k: {"allowed": v[0], "threshold": v[1]} for k, v in ANCHOR_SPECS.items()}
    for rd in run_dirs:
        prefix = rd.relative_to(bundle_dir).as_posix()
        summary = json.loads((rd / "summary.json").read_text(encoding="utf-8"))
        anchors_doc = json.loads((rd / "anchors.json").read_text(encoding="utf-8"))
        if summary.get("schema") != SCHEMA_SUMMARY:
            problems.append(f"{prefix}: bad summary schema")
        if anchors_doc.get("schema") != SCHEMA_ANCHORS:
            problems.append(f"{prefix}: bad anchors schema")
        if summary.get("integrity_ok") is not True:
            problems.append(f"{prefix}: integrity_ok is not true: {summary.get('problems')}")
        if summary.get("shot_count", 0) < 1:
            problems.append(f"{prefix}: no shots recorded")
        if anchors_doc.get("specs") != expected_specs:
            problems.append(f"{prefix}: anchors.json spec table differs from verifier ANCHOR_SPECS")

        # trace lines parse + seq contiguous + input audit
        trecs = []
        try:
            tlines = [l for l in (rd / "trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            trecs = [json.loads(l) for l in tlines]
            if [r.get("seq") for r in trecs] != list(range(1, len(trecs) + 1)):
                problems.append(f"{prefix}: trace seq not contiguous")
            trace_shots = [r for r in trecs if r.get("type") == "screenshot"]
            if len(trace_shots) != summary.get("shot_count"):
                problems.append(f"{prefix}: trace shots {len(trace_shots)} != summary {summary.get('shot_count')}")
            trace_inputs = [r for r in trecs if r.get("type") == "input"]
            if len(trace_inputs) != summary.get("input_count"):
                problems.append(f"{prefix}: trace inputs {len(trace_inputs)} != summary {summary.get('input_count')}")
            bad_inputs = [r for r in trace_inputs if r.get("mode") != "sendinput"]
            if bad_inputs:
                problems.append(f"{prefix}: {len(bad_inputs)} trace input(s) not mode=sendinput")
        except Exception as e:  # noqa: BLE001
            problems.append(f"{prefix}: trace parse error: {e}")
            trecs = []
        shot_recs = {r.get("file"): r for r in trecs if r.get("type") == "screenshot"}

        # shots.sha256 must pin exactly the trace screenshots
        sha_lines = [l for l in (rd / "shots.sha256").read_text(encoding="utf-8").splitlines()
                     if l.strip() and not l.startswith("#")]
        pinned = {}
        for i, l in enumerate(sha_lines, 1):
            parts = l.split()
            if len(parts) < 3 or len(parts[0]) != 64:
                problems.append(f"{prefix}: shots.sha256 line {i} malformed")
                continue
            pinned[parts[-1]] = parts[0]
        if len(pinned) != summary.get("shot_count"):
            problems.append(f"{prefix}: shots.sha256 pins {len(pinned)} shots != summary {summary.get('shot_count')}")
        for frel, rec in shot_recs.items():
            if frel not in pinned:
                problems.append(f"{prefix}: trace shot {frel} not pinned in shots.sha256")
            elif pinned[frel] != rec.get("png_sha256"):
                problems.append(f"{prefix}: shots.sha256 {frel} sha != trace png_sha256")
            if (rec.get("png_bytes") or 0) > MAX_SHOT_BYTES:
                problems.append(f"{prefix}: {frel} trace bytes {rec.get('png_bytes')} > 1 MiB")
        for frel in pinned:
            if frel not in shot_recs:
                problems.append(f"{prefix}: shots.sha256 lists {frel} absent from trace")

        # anchors: offline recomputation from the embedded 4x4 sigs + refs
        anchors_ev = anchors_doc.get("anchors") or {}
        recomputed = {}
        for anc, ev in anchors_ev.items():
            if anc not in ANCHOR_SPECS:
                problems.append(f"{prefix}: unknown anchor {anc!r} in anchors.json")
                continue
            allowed, thresh = ANCHOR_SPECS[anc]
            if ev.get("allowed") != allowed or ev.get("threshold") != thresh:
                problems.append(f"{prefix}: anchor {anc} allowed/threshold mismatch")
            try:
                raw_sig = zlib.decompress(base64.b64decode(ev["sig_zlib_b64"]))
            except Exception as e:  # noqa: BLE001
                problems.append(f"{prefix}: anchor {anc} sig decode failed: {e}")
                continue
            if sha256_bytes(raw_sig) != ev.get("sig_sha256"):
                problems.append(f"{prefix}: anchor {anc} sig_sha256 mismatch")
                continue
            if len(raw_sig) != 240 * 135:
                problems.append(f"{prefix}: anchor {anc} sig length {len(raw_sig)} != 32400")
                continue
            if refs is None:
                problems.append(f"{prefix}: refs unavailable for anchor {anc}")
                continue
            re_ev = anchor_eval(list(raw_sig), refs, anc)
            for k in ("best_ref", "best_score", "ok"):
                if re_ev[k] != ev.get(k):
                    problems.append(f"{prefix}: anchor {anc} offline recompute {k}={re_ev[k]!r} != bundle {ev.get(k)!r}")
            rec = shot_recs.get(ev.get("file"))
            if rec is None:
                problems.append(f"{prefix}: anchor {anc} file {ev.get('file')} not in trace")
            else:
                if pinned.get(ev.get("file")) != rec.get("png_sha256"):
                    problems.append(f"{prefix}: anchor {anc} shot sha mismatch")
                tra = rec.get("anchor") or {}
                if tra.get("anchor") != anc:
                    problems.append(f"{prefix}: anchor {anc} best trace shot has no matching anchor record")
            recomputed[anc] = re_ev
        ok_list = sorted(k for k, v in recomputed.items() if v.get("ok"))
        failed_list = sorted(k for k, v in recomputed.items() if not v.get("ok"))
        missing = sorted(k for k in ANCHOR_SPECS if k not in recomputed or not recomputed[k].get("ok"))
        if summary.get("anchors_ok") != ok_list:
            problems.append(f"{prefix}: summary anchors_ok {summary.get('anchors_ok')} != recomputed {ok_list}")
        if summary.get("anchors_failed") != failed_list:
            problems.append(f"{prefix}: summary anchors_failed {summary.get('anchors_failed')} != recomputed {failed_list}")
        if sorted(summary.get("anchors_missing") or []) != missing:
            problems.append(f"{prefix}: summary anchors_missing {summary.get('anchors_missing')} != recomputed {missing}")
        for c in summary.get("coverage", []):
            for e in c.get("evidence", []):
                if e.get("anchor") not in recomputed or not recomputed[e["anchor"]].get("ok"):
                    problems.append(f"{prefix}: coverage {c.get('screen')} cites non-ok anchor {e.get('anchor')}")
            if c.get("covered") and not c.get("evidence"):
                problems.append(f"{prefix}: coverage {c.get('screen')} claims covered without evidence")

        # key frame metadata must reference pinned trace shots; published
        # base64 copies are decoded and re-verified pixel by pixel.
        key_checks = []
        for ks in summary.get("key_shots", []):
            if pinned.get(ks.get("file")) != ks.get("sha256"):
                problems.append(f"{prefix}: key shot {ks.get('name')} sha != shots.sha256 pin")
            if ks.get("file") not in shot_recs:
                problems.append(f"{prefix}: key shot {ks.get('file')} not in trace")
        published_key = [ks for ks in summary.get("key_shots", []) if ks.get("published_b64")]
        for ks in published_key:
            name = ks["name"]
            b64p = rd / "shots" / (name + ".b64")
            shp = rd / "shots" / (name + ".sha256")
            if not b64p.is_file() or not shp.is_file():
                problems.append(f"{prefix}: missing key shot text {name}")
                continue
            if pinned.get(ks.get("file")) != ks.get("sha256"):
                problems.append(f"{prefix}: key shot {name} sha != shots.sha256 pin")
            try:
                raw = base64.b64decode(re.sub(r"\s+", "", b64p.read_text(encoding="ascii")), validate=True)
            except (binascii.Error, ValueError) as e:
                problems.append(f"{prefix}: {name}.b64 decode error: {e}")
                continue
            if len(raw) > MAX_SHOT_BYTES:
                problems.append(f"{prefix}: key shot {name} exceeds 1 MiB ({len(raw)} B)")
            sha = sha256_bytes(raw)
            if sha != ks.get("sha256"):
                problems.append(f"{prefix}: key shot {name} sha {sha} != summary {ks.get('sha256')}")
            if shp.read_text(encoding="ascii").split()[0] != sha:
                problems.append(f"{prefix}: key shot {name} .sha256 mismatch")
            try:
                w, h, rgb = decode_png(raw)
            except Exception as e:  # noqa: BLE001
                problems.append(f"{prefix}: key shot {name} PNG decode failed: {e}")
                continue
            if [w, h] != [ks.get("width"), ks.get("height")]:
                problems.append(f"{prefix}: key shot {name} dims {w}x{h} != {ks.get('width')}x{ks.get('height')}")
            if (w, h) != (960, 540):
                problems.append(f"{prefix}: key shot {name} non-native dims {w}x{h}")
                continue
            sig, luma, nb = rgb_sig_stats(rgb, w, h)
            check = {"name": name, "sha256": sha, "bytes": len(raw), "luma": round(luma, 3),
                     "nonblack_pct": round(nb, 3), "anchor_recheck": {}}
            if refs is not None:
                for anc, ev in anchors_doc.get("anchors", {}).items():
                    if ev.get("file") == ks.get("file"):
                        re_ev = anchor_eval(sig, refs, anc)
                        check["anchor_recheck"][anc] = re_ev
                        if re_ev["best_ref"] != ev["best_ref"] or abs(re_ev["best_score"] - ev["best_score"]) > 2e-4 \
                                or re_ev["ok"] != ev["ok"]:
                            problems.append(f"{prefix}: key shot {name} re-anchor {anc} "
                                            f"{re_ev['best_ref']}:{re_ev['best_score']} != "
                                            f"{ev['best_ref']}:{ev['best_score']}")
            key_checks.append(check)
        run_reports.append({"run": prefix, "status": summary.get("status"),
                            "shot_count": summary.get("shot_count"),
                            "input_count": summary.get("input_count"),
                            "anchors_ok": summary.get("anchors_ok"),
                            "anchors_failed": summary.get("anchors_failed"),
                            "anchors_missing": summary.get("anchors_missing"),
                            "anchors_recomputed_offline": len(recomputed),
                            "key_shots_listed": len(summary.get("key_shots", [])),
                            "key_shots_verified_b64": len(key_checks),
                            "key_checks": key_checks,
                            "full_run_ok": summary.get("full_run_ok"),
                            "post_round_autosave": summary.get("post_round_autosave")})
    if not run_dirs:
        problems.append("no run directory with summary.json found in bundle")
    return {"schema": SCHEMA_VERIFY, "ok": not problems, "problems": problems,
            "file_count": len(actual), "total_bytes": total,
            "runs": run_reports, "verified_utc": utc_now()}


# ---------------------------------------------------------------------------
# Self-test (synthetic, no game data)
# ---------------------------------------------------------------------------
def self_test() -> int:
    checks = 0

    def ok(cond, msg):
        nonlocal checks
        if not cond:
            raise AssertionError(msg)
        checks += 1

    # PNG roundtrip
    w, h = 64, 48
    rgb = bytearray()
    for y in range(h):
        for x in range(w):
            rgb += bytes(((x * 4) & 255, (y * 5) & 255, ((x + y) * 3) & 255))
    rgb = bytes(rgb)
    png = encode_png_rgb(rgb, w, h)
    dw, dh, drgb = decode_png(png)
    ok((dw, dh) == (w, h) and drgb == rgb, "PNG roundtrip mismatch")
    ok(sha256_bytes(png) == sha256_bytes(encode_png_rgb(rgb, w, h)), "PNG encode non-deterministic")
    ok(png[:8] == PNG_SIG, "PNG magic")

    # Tamper: flip a byte in IDAT or CRC -> must raise
    bad = bytearray(png)
    bad[len(bad) // 2] ^= 0xFF
    try:
        decode_png(bytes(bad))
        ok(False, "tampered PNG decoded")
    except Exception:
        ok(True, "")

    # Signature math on a known flat frame
    flat = bytes([10, 20, 30]) * (w * h)
    sig, luma, nb = rgb_sig_stats(flat, w, h)
    ok(len(sig) == (w // 4) * (h // 4), "sig block count")
    expected_luma = int((0.299 * 160 + 0.587 * 320 + 0.114 * 480) / 16.0)
    ok(all(v == expected_luma for v in sig), "sig flat value")
    ok(abs(luma - expected_luma) < 1e-9, "luma flat")
    ok(nb == 100.0, "nonblack flat")
    black = bytes([0, 0, 0]) * (w * h)
    _, lb, nbb = rgb_sig_stats(black, w, h)
    ok(lb == 0.0 and nbb == 0.0, "black stats")

    # sig_diff boundary: |delta| > 12 counts, ==12 does not
    a = [100] * 16
    b = [112] * 16
    ok(sig_diff(a, b) == 0.0, "sig_diff delta 12 should not count")
    b2 = [113] + [100] * 15
    ok(abs(sig_diff(a, b2) - 1 / 16) < 1e-12, "sig_diff delta 13 counts")
    ok(sig_diff([1, 2], [1]) == 1.0, "sig_diff length mismatch")

    # Anchor evaluation threshold semantics
    refs = {"r1": {"sig": a}, "r2": {"sig": [100] * 15 + [130]}}
    orig = ANCHOR_SPECS.get("__test__")
    try:
        ANCHOR_SPECS["__test__"] = (["r1", "r2"], 0.1)
        ev = anchor_eval(b2, refs, "__test__")
        # b2 differs from r1 in 1/16 blocks (0.0625) and from r2 in 2/16 (0.125)
        ok(ev["best_ref"] == "r1" and ev["best_score"] == 0.0625 and ev["ok"] is True,
           "anchor best ref")
        ev2 = anchor_eval([50] * 16, refs, "__test__")
        ok(ev2["ok"] is False, "anchor threshold")
    finally:
        if orig is None:
            ANCHOR_SPECS.pop("__test__", None)
        else:
            ANCHOR_SPECS["__test__"] = orig

    # Bundle manifest tamper detection using a tiny synthetic bundle
    with tempfile.TemporaryDirectory() as td:
        b = Path(td)
        write_lf(b / "a.txt", "hello\n")
        (b / "b.bin").write_bytes(b"\x00\x01")
        m = write_manifest(b)
        ok(m["file_count"] == 2, "manifest count")
        ok(lf_bytes("x\r\ny") == b"x\ny", "LF normalization")
        v = verify_bundle(b)
        ok(v["ok"] is False and any("forbidden" in p for p in v["problems"]), "binary suffix detection")
        (b / "b.bin").unlink()
        write_manifest(b)
        v = verify_bundle(b)
        ok(v["ok"] is False and any("summary.json" in p for p in v["problems"]), "no-run detection")
        write_lf(b / "a.txt", "hello2\n")
        v = verify_bundle(b)
        ok(any("sha256" in p for p in v["problems"]) or any("bytes" in p for p in v["problems"]),
           "tamper detection after manifest fix")

    print(f"self-test ok: {checks} checks")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="p49 agent-13 independent run verifier + compact bundle packer")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--raw", help="raw standalone-driver run directory")
    ap.add_argument("--refs", help="refs_p02_4x4.json")
    ap.add_argument("--bundle", help="bundle directory to publish/verify")
    ap.add_argument("--prefix", default="run1", help="run subdirectory name inside the bundle")
    ap.add_argument("--publish", action="store_true", help="publish compact text bundle from --raw")
    ap.add_argument("--analyze-json", help="write full analysis JSON to this path (outside bundle)")
    ap.add_argument("--driver-sha256", help="sha256 of the frozen driver used for the run")
    ap.add_argument("--key-tags", help="comma-separated shot tags to publish instead of auto key selection")
    ap.add_argument("--include-key-shots", action="store_true",
                    help="also publish selected key frames as base64 text under <prefix>/shots/ (off by default: text-only)")
    ap.add_argument("--verify-bundle", help="verify a published bundle offline")
    ap.add_argument("--json", action="store_true", help="print JSON report")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if a.verify_bundle:
        rep = verify_bundle(Path(a.verify_bundle), Path(a.refs) if a.refs else None)
        print(json.dumps(rep if a.json else {k: rep[k] for k in ("ok", "problems", "file_count",
                                                                "total_bytes", "verified_utc")}, indent=2))
        return 0 if rep["ok"] else 1
    if a.publish:
        if not a.raw or not a.bundle:
            ap.error("--publish requires --raw and --bundle")
        refs = Path(a.refs) if a.refs else Path(a.bundle) / "refs_p02_4x4.json"
        if not Path(a.raw, "refs_p02_4x4.json").is_file() and not refs.is_file():
            # allow refs next to raw run parent
            cand = Path(a.raw).parent / "refs_p02_4x4.json"
            if cand.is_file():
                refs = cand
        analysis = analyze_run(Path(a.raw), refs)
        if a.analyze_json:
            Path(a.analyze_json).write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
        if not analysis["integrity_ok"]:
            print("ANALYSIS PROBLEMS:", json.dumps(analysis["problems"], indent=2), file=sys.stderr)
            return 1
        key_override = [t.strip() for t in a.key_tags.split(",") if t.strip()] if a.key_tags else None
        manifest = publish_bundle(analysis, Path(a.raw), Path(a.bundle), a.prefix, refs,
                                  a.driver_sha256, key_override, a.include_key_shots)
        rep = verify_bundle(Path(a.bundle), refs)
        out = {"published": True, "bundle": str(a.bundle), "prefix": a.prefix,
               "file_count": manifest["file_count"], "total_bytes": manifest["total_bytes"],
               "bundle_verify_ok": rep["ok"], "bundle_verify_problems": rep["problems"]}
        print(json.dumps(out, indent=2))
        return 0 if rep["ok"] else 1
    ap.error("one of --self-test, --publish, --verify-bundle is required")


if __name__ == "__main__":
    sys.exit(main())
