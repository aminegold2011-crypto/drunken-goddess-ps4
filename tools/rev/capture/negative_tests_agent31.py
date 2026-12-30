#!/usr/bin/env python3
"""Fault-injection (negative) acceptance tests for p49 capture evidence bundles.

Helper deliverable for task p49 (agent-31). This is a black-box test harness
that mutates a *known-good* published bundle in a scratch copy and checks that
the p49 evidence tooling actually rejects the tampered bundle:

  * decode_evidence.py  (hash / PNG / manifest / trace integrity layer)
  * validate_evidence.py (p49 acceptance bar: >= N distinct screens, <= 1 MiB,
    fresh launch only, real inputs, screen syncs, result.status == ok)

Two classes of mutations are exercised:

  raw tamper       - flip a b64 char, truncate/garble base64, corrupt a sha256
                     sidecar, alter manifest hashes/dims, tamper scenario/trace,
                     orphan or drop a screen, mark result failed, etc.
  self-consistent  - mutate the bundle AND recompute every hash / manifest
                     field / trace_sha256 so the integrity layer cannot notice;
                     only the p49 acceptance rules can catch it:
                       duplicate frame (visually identical screen),
                       only 5 screens, no launch event, attach run,
                       0 input events, 0 screen syncs,
                       over-1-MiB PNG, trace seq regression, bad event schema.

Every mutation is applied to a fresh copy of --baseline, both tools are run as
subprocesses, and the JSON report records exit codes, rejection, PASS/FAIL and
an output excerpt. A few *informational* probes document hardening gaps (e.g.
PNG chunk CRC bytes are not checked by decode_evidence.py) without failing the
suite; they are labelled `informational: true` in the report.

Pure Python standard library. Does not import or modify any capture module.

Usage:
  python tools/rev/capture/negative_tests_agent31.py \
      --tooling-dir tools/rev/capture \
      --baseline analysis/rev/captures/p49/boot_title \
      --out analysis/rev/captures/p49-verify-agent31/negative_tests.json
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

MIN_SCREENS_DEFAULT = 6


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pixel_sha256(w: int, h: int, rgb: bytes) -> str:
    """RGB8 pixel digest convention used by manifest.pixel_sha256."""
    if len(rgb) != w * h * 3:
        raise ValueError("pixel buffer size mismatch")
    return hashlib.sha256(f"{w}x{h}:rgb8\n".encode("ascii") + rgb).hexdigest()


def load_manifest(ev: Path) -> dict:
    return json.loads((ev / "manifest.json").read_text(encoding="utf-8"))


def save_manifest(ev: Path, manifest: dict) -> None:
    (ev / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def load_trace(ev: Path) -> tuple[list[dict], list[str]]:
    lines = (ev / "trace.jsonl").read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines if line.strip()]
    return events, lines


def save_trace(ev: Path, events: list[dict]) -> None:
    text = "\n".join(json.dumps(e, separators=(",", ":")) for e in events) + "\n"
    (ev / "trace.jsonl").write_text(text, encoding="utf-8", newline="\n")


def rehash_trace(ev: Path, manifest: dict) -> None:
    manifest["trace_sha256"] = sha256_file(ev / "trace.jsonl")


def screen_entry(manifest: dict, name: str) -> dict:
    for s in manifest["screens"]:
        if s["name"] == name:
            return s
    raise KeyError(name)


def shot_event(events: list[dict], name: str) -> dict:
    for e in events:
        if e.get("event") == "screenshot" and e.get("name") == name:
            return e
    raise KeyError(name)


def write_stored_png(ev: Path, manifest: dict, name: str, png: bytes, pixel_sha: str) -> None:
    """Replace a screen's stored PNG + sidecar + manifest fields (not trace)."""
    s = screen_entry(manifest, name)
    b64 = ev / (s["png"] + ".b64")
    b64.write_text(base64.b64encode(png).decode("ascii") + "\n", encoding="ascii")
    digest = sha256_bytes(png)
    (ev / (s["png"] + ".sha256")).write_text(f"{digest}  {s['png']}\n", encoding="ascii")
    s["bytes"] = len(png)
    s["sha256"] = digest
    s["raw_bytes"] = len(png)
    s["raw_sha256"] = digest
    s["pixel_sha256"] = pixel_sha
    s["lossless_repack"] = False


def resign_screen_in_trace(events: list[dict], name: str, png: bytes, pixel_stats: dict | None = None) -> None:
    e = shot_event(events, name)
    e["sha256"] = sha256_bytes(png)
    e["bytes"] = len(png)
    if pixel_stats:
        for k in ("mean_luma", "nonblack_pct", "color_classes"):
            if k in pixel_stats:
                e[k] = pixel_stats[k]


def noise_png(w: int, h: int, seed: bytes = b"agent31-negative-test") -> tuple[bytes, str]:
    """Deterministic incompressible RGB8 PNG (larger than 1 MiB at 1024x576)."""
    need = w * h * 3
    rgb = bytearray()
    counter = 0
    while len(rgb) < need:
        rgb.extend(hashlib.sha256(seed + counter.to_bytes(8, "big")).digest())
        counter += 1
    rgb_b = bytes(rgb[:need])
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)  # filter None
        raw.extend(rgb_b[y * stride:(y + 1) * stride])

    def chunk(typ: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 1)) + chunk(b"IEND", b"")
    return png, pixel_sha256(w, h, rgb_b)


def flip_png_chunk_crc(png: bytes, chunk_type: bytes = b"IHDR") -> bytes:
    """Return a copy of PNG with one CRC byte of the given chunk flipped (data intact)."""
    data = bytearray(png)
    pos = 8
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        typ = bytes(data[pos + 4:pos + 8])
        crc_pos = pos + 8 + length
        if typ == chunk_type:
            if crc_pos + 4 > len(data):
                raise ValueError("truncated chunk")
            data[crc_pos] ^= 0xFF
            return bytes(data)
        pos = crc_pos + 4
    raise ValueError(f"chunk {chunk_type!r} not found")


def run_tool(tool: Path, ev: Path, timeout: int = 120) -> tuple[int, str]:
    cmd = [sys.executable, str(tool), str(ev), "--quiet"]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    out = (proc.stdout + proc.stderr).strip()
    return proc.returncode, out[-600:]


# --------------------------------------------------------------------------
# Mutators. Each returns a dict: {"decode_reject": bool, "validate_reject": bool}
# (at least one True for a normal case; both False only for informational probes).
# --------------------------------------------------------------------------


def case_b64_flip_char(ev: Path, m: dict, ctx: dict) -> dict:
    p = ev / (screen_entry(m, ctx["target"])["png"] + ".b64")
    text = p.read_text(encoding="ascii")
    idx = 10
    repl = "A" if text[idx] != "A" else "B"
    p.write_text(text[:idx] + repl + text[idx + 1:], encoding="ascii")
    return {"decode_reject": True, "validate_reject": False}


def case_b64_truncate(ev: Path, m: dict, ctx: dict) -> dict:
    p = ev / (screen_entry(m, ctx["target"])["png"] + ".b64")
    text = p.read_text(encoding="ascii").strip()
    p.write_text(text[: len(text) // 2], encoding="ascii")
    return {"decode_reject": True, "validate_reject": False}


def case_b64_insert_invalid_char(ev: Path, m: dict, ctx: dict) -> dict:
    p = ev / (screen_entry(m, ctx["target"])["png"] + ".b64")
    text = p.read_text(encoding="ascii").strip()
    p.write_text(text[:20] + "!" + text[20:], encoding="ascii")
    return {"decode_reject": True, "validate_reject": False}


def case_sha_file_wrong(ev: Path, m: dict, ctx: dict) -> dict:
    s = screen_entry(m, ctx["target"])
    p = ev / (s["png"] + ".sha256")
    first = "0" if s["sha256"][0] != "0" else "1"
    p.write_text(f"{first}{s['sha256'][1:]}  {s['png']}\n", encoding="ascii")
    return {"decode_reject": True, "validate_reject": False}


def case_sha_file_missing(ev: Path, m: dict, ctx: dict) -> dict:
    s = screen_entry(m, ctx["target"])
    (ev / (s["png"] + ".sha256")).unlink()
    return {"decode_reject": True, "validate_reject": False}


def case_manifest_bytes_mismatch(ev: Path, m: dict, ctx: dict) -> dict:
    screen_entry(m, ctx["target"])["bytes"] += 1
    save_manifest(ev, m)
    return {"decode_reject": True, "validate_reject": False}


def case_manifest_dims_swapped(ev: Path, m: dict, ctx: dict) -> dict:
    s = screen_entry(m, ctx["target"])
    s["width"], s["height"] = s["height"], s["width"]
    save_manifest(ev, m)
    return {"decode_reject": True, "validate_reject": False}


def case_manifest_sha_mismatch(ev: Path, m: dict, ctx: dict) -> dict:
    s = screen_entry(m, ctx["target"])
    s["sha256"] = ("0" if s["sha256"][0] != "0" else "1") + s["sha256"][1:]
    save_manifest(ev, m)
    return {"decode_reject": True, "validate_reject": False}


def case_manifest_pixel_sha_mismatch(ev: Path, m: dict, ctx: dict) -> dict:
    s = screen_entry(m, ctx["target"])
    s["pixel_sha256"] = ("0" if s["pixel_sha256"][0] != "0" else "1") + s["pixel_sha256"][1:]
    save_manifest(ev, m)
    return {"decode_reject": True, "validate_reject": False}


def case_manifest_missing_screen(ev: Path, m: dict, ctx: dict) -> dict:
    m["screens"] = [s for s in m["screens"] if s["name"] != ctx["target"]]
    save_manifest(ev, m)
    return {"decode_reject": True, "validate_reject": False}


def case_orphan_b64(ev: Path, m: dict, ctx: dict) -> dict:
    s = screen_entry(m, ctx["target"])
    src = ev / (s["png"] + ".b64")
    (ev / "99_orphan.png.b64").write_text(src.read_text(encoding="ascii"), encoding="ascii")
    (ev / "99_orphan.png.sha256").write_text(f"{s['sha256']}  99_orphan.png\n", encoding="ascii")
    return {"decode_reject": True, "validate_reject": False}


def case_result_status_failed(ev: Path, m: dict, ctx: dict) -> dict:
    res = json.loads((ev / "result.json").read_text(encoding="utf-8"))
    res["status"] = "error"
    res["last_error"] = "injected failure"
    (ev / "result.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    m["result"] = res
    save_manifest(ev, m)
    return {"decode_reject": True, "validate_reject": False}


def case_scenario_tamper(ev: Path, m: dict, ctx: dict) -> dict:
    p = ev / "scenario.dsl"
    p.write_text(p.read_text(encoding="utf-8") + "# injected tamper line\n", encoding="utf-8")
    return {"decode_reject": True, "validate_reject": False}


def case_trace_tamper_no_rehash(ev: Path, m: dict, ctx: dict) -> dict:
    p = ev / "trace.jsonl"
    text = p.read_text(encoding="utf-8")
    p.write_text(text + '{"schema":"dg.original.capture.v1","seq":99999,"t_ms":99999999,"event":"marker","text":"injected"}\n',
                 encoding="utf-8")
    return {"decode_reject": True, "validate_reject": False}


def case_duplicate_frame_self_consistent(ev: Path, m: dict, ctx: dict) -> dict:
    a, b = ctx["target"], ctx["second"]
    sa = screen_entry(m, a)
    png = base64.b64decode((ev / (sa["png"] + ".b64")).read_text(encoding="ascii").strip(), validate=True)
    write_stored_png(ev, m, b, png, sa["pixel_sha256"])
    events, _ = load_trace(ev)
    ea = shot_event(events, a)
    resign_screen_in_trace(events, b, png, {
        "mean_luma": ea.get("mean_luma"), "nonblack_pct": ea.get("nonblack_pct"), "color_classes": ea.get("color_classes"),
    })
    save_trace(ev, events)
    rehash_trace(ev, m)
    save_manifest(ev, m)
    return {"decode_reject": False, "validate_reject": True}


def case_too_few_screens_self_consistent(ev: Path, m: dict, ctx: dict) -> dict:
    keep_n = ctx["min_screens"] - 1
    drop = m["screens"][keep_n:]
    drop_names = {s["name"] for s in drop}
    for s in drop:
        for suffix in (".b64", ".sha256"):
            p = ev / (s["png"] + suffix)
            if p.exists():
                p.unlink()
    m["screens"] = m["screens"][:keep_n]
    m["run_screens_total"] = keep_n
    events, _ = load_trace(ev)
    events = [e for e in events if not (e.get("event") == "screenshot" and e.get("name") in drop_names)]
    save_trace(ev, events)
    rehash_trace(ev, m)
    res = json.loads((ev / "result.json").read_text(encoding="utf-8"))
    res["screens"] = [s["name"] for s in m["screens"]]
    (ev / "result.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    m["result"] = res
    save_manifest(ev, m)
    return {"decode_reject": False, "validate_reject": True}


def case_no_launch_event_self_consistent(ev: Path, m: dict, ctx: dict) -> dict:
    events, _ = load_trace(ev)
    events = [e for e in events if e.get("event") != "launch"]
    save_trace(ev, events)
    rehash_trace(ev, m)
    save_manifest(ev, m)
    return {"decode_reject": False, "validate_reject": True}


def case_attach_run_self_consistent(ev: Path, m: dict, ctx: dict) -> dict:
    events, _ = load_trace(ev)
    out = []
    for e in events:
        if e.get("event") == "launch":
            e = dict(e)
            e["event"] = "attach"
        out.append(e)
    save_trace(ev, out)
    res = json.loads((ev / "result.json").read_text(encoding="utf-8"))
    res["attach"] = True
    (ev / "result.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    m["result"] = res
    rehash_trace(ev, m)
    save_manifest(ev, m)
    return {"decode_reject": False, "validate_reject": True}


def case_too_few_inputs_self_consistent(ev: Path, m: dict, ctx: dict) -> dict:
    events, _ = load_trace(ev)
    for e in events:
        if e.get("event") in ("click", "key", "hover"):
            e["event"] = "sleep"
    save_trace(ev, events)
    rehash_trace(ev, m)
    save_manifest(ev, m)
    return {"decode_reject": False, "validate_reject": True}


def case_too_few_syncs_self_consistent(ev: Path, m: dict, ctx: dict) -> dict:
    events, _ = load_trace(ev)
    for e in events:
        if e.get("event") in ("wait_screen", "wait_nonblack", "wait_stable", "wait_not_screen",
                              "wait_screen_any", "wait_color", "advance_screen", "click_screen",
                              "click_not_screen"):
            e["event"] = "marker"
    save_trace(ev, events)
    rehash_trace(ev, m)
    save_manifest(ev, m)
    return {"decode_reject": False, "validate_reject": True}


def case_over_1mib_self_consistent(ev: Path, m: dict, ctx: dict) -> dict:
    target = ctx["target"]
    s = screen_entry(m, target)
    png, px = noise_png(int(s["width"]), int(s["height"]))
    if len(png) <= int(m.get("max_png_bytes", 1024 * 1024)):
        raise AssertionError("noise PNG was not > 1 MiB")
    write_stored_png(ev, m, target, png, px)
    events, _ = load_trace(ev)
    resign_screen_in_trace(events, target, png)
    save_trace(ev, events)
    rehash_trace(ev, m)
    save_manifest(ev, m)
    return {"decode_reject": True, "validate_reject": False}


def case_trace_seq_regression_self_consistent(ev: Path, m: dict, ctx: dict) -> dict:
    events, _ = load_trace(ev)
    # make event #3 share the seq of event #2 (non-increasing)
    idx = min(2, len(events) - 1)
    if idx >= 1:
        events[idx]["seq"] = events[idx - 1]["seq"]
    save_trace(ev, events)
    rehash_trace(ev, m)
    save_manifest(ev, m)
    return {"decode_reject": True, "validate_reject": False}


def case_trace_bad_schema_self_consistent(ev: Path, m: dict, ctx: dict) -> dict:
    events, _ = load_trace(ev)
    events[0]["schema"] = "bogus.schema.v0"
    save_trace(ev, events)
    rehash_trace(ev, m)
    save_manifest(ev, m)
    return {"decode_reject": True, "validate_reject": False}


def case_info_png_chunk_crc(ev: Path, m: dict, ctx: dict) -> dict:
    target = ctx["target"]
    s = screen_entry(m, target)
    png = base64.b64decode((ev / (s["png"] + ".b64")).read_text(encoding="ascii").strip(), validate=True)
    bad = flip_png_chunk_crc(png, b"IHDR")
    write_stored_png(ev, m, target, bad, s["pixel_sha256"])
    events, _ = load_trace(ev)
    resign_screen_in_trace(events, target, bad)
    save_trace(ev, events)
    rehash_trace(ev, m)
    save_manifest(ev, m)
    return {"decode_reject": False, "validate_reject": False}


def case_info_manifest_schema(ev: Path, m: dict, ctx: dict) -> dict:
    m["schema"] = "bogus.manifest.v0"
    save_manifest(ev, m)
    return {"decode_reject": False, "validate_reject": False}


def case_info_fake_exe_sha(ev: Path, m: dict, ctx: dict) -> dict:
    events, _ = load_trace(ev)
    fake = "0" * 64
    for e in events:
        if e.get("event") in ("env", "launch"):
            e["exe_sha256"] = fake
    save_trace(ev, events)
    rehash_trace(ev, m)
    save_manifest(ev, m)
    return {"decode_reject": False, "validate_reject": False}


def case_info_pre_run_sha(ev: Path, m: dict, ctx: dict) -> dict:
    p = ev / "pre_run.json"
    if p.exists():
        p.write_text(p.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    return {"decode_reject": False, "validate_reject": False}


CASES = [
    # (name, mutator, kind, description)
    ("b64_flip_char", case_b64_flip_char, "raw", "flip one base64 character in a stored screenshot"),
    ("b64_truncate", case_b64_truncate, "raw", "truncate a stored .png.b64 to half length"),
    ("b64_insert_invalid_char", case_b64_insert_invalid_char, "raw", "insert a non-base64 character"),
    ("sha_file_wrong", case_sha_file_wrong, "raw", "corrupt the first hex digit in a .png.sha256 sidecar"),
    ("sha_file_missing", case_sha_file_missing, "raw", "delete a .png.sha256 sidecar"),
    ("manifest_bytes_mismatch", case_manifest_bytes_mismatch, "raw", "increment manifest screens[].bytes by 1"),
    ("manifest_dims_swapped", case_manifest_dims_swapped, "raw", "swap width/height in manifest for a screen"),
    ("manifest_sha_mismatch", case_manifest_sha_mismatch, "raw", "alter manifest screens[].sha256"),
    ("manifest_pixel_sha_mismatch", case_manifest_pixel_sha_mismatch, "raw", "alter manifest screens[].pixel_sha256"),
    ("manifest_missing_screen", case_manifest_missing_screen, "raw", "drop a screen from manifest while files remain"),
    ("orphan_b64", case_orphan_b64, "raw", "add an extra 99_orphan.png.b64 not listed in manifest"),
    ("result_status_failed", case_result_status_failed, "raw", "set result.status=error consistently in result/manifest"),
    ("scenario_tamper", case_scenario_tamper, "raw", "append a line to scenario.dsl without updating hashes"),
    ("trace_tamper_no_rehash", case_trace_tamper_no_rehash, "raw", "append a marker event without updating trace_sha256"),
    ("duplicate_frame_self_consistent", case_duplicate_frame_self_consistent, "self",
     "replace screen #2 with screen #1 pixels and re-sign every hash/manifest field/trace_sha256"),
    ("too_few_screens_self_consistent", case_too_few_screens_self_consistent, "self",
     "drop screens down to min_screens-1 and re-sign manifest/trace"),
    ("no_launch_event_self_consistent", case_no_launch_event_self_consistent, "self",
     "remove the launch event and re-sign trace_sha256"),
    ("attach_run_self_consistent", case_attach_run_self_consistent, "self",
     "relabel launch->attach, set result.attach=true, and re-sign trace_sha256"),
    ("too_few_inputs_self_consistent", case_too_few_inputs_self_consistent, "self",
     "relabel all click/key/hover events to sleep and re-sign trace_sha256"),
    ("too_few_syncs_self_consistent", case_too_few_syncs_self_consistent, "self",
     "relabel all wait/sync events to marker and re-sign trace_sha256"),
    ("over_1mib_self_consistent", case_over_1mib_self_consistent, "self",
     "replace a screen with a deterministic >1 MiB PNG and re-sign all hashes"),
    ("trace_seq_regression_self_consistent", case_trace_seq_regression_self_consistent, "self",
     "make trace seq non-increasing and re-sign trace_sha256"),
    ("trace_bad_schema_self_consistent", case_trace_bad_schema_self_consistent, "self",
     "change trace event schema string and re-sign trace_sha256"),
    ("info_png_chunk_crc", case_info_png_chunk_crc, "info",
     "flip a PNG IHDR chunk CRC byte (pixel data intact) and re-sign all hashes"),
    ("info_manifest_schema", case_info_manifest_schema, "info", "set manifest.schema to a bogus string"),
    ("info_fake_exe_sha", case_info_fake_exe_sha, "info",
     "set env.exe_sha256 and launch.exe_sha256 to 64 zeros and re-sign trace_sha256"),
    ("info_pre_run_sha", case_info_pre_run_sha, "info",
     "mutate pre_run.json without updating manifest.pre_run_sha256"),
]


def copy_bundle(src: Path, dst: Path) -> None:
    shutil.copytree(src, dst)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tooling-dir", required=True, help="directory containing decode_evidence.py and validate_evidence.py")
    ap.add_argument("--baseline", required=True, help="known-good published bundle directory")
    ap.add_argument("--out", default="", help="write JSON report here (optional)")
    ap.add_argument("--min-screens", type=int, default=MIN_SCREENS_DEFAULT)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    tooling = Path(args.tooling_dir).resolve()
    baseline = Path(args.baseline).resolve()
    decode_tool = tooling / "decode_evidence.py"
    validate_tool = tooling / "validate_evidence.py"
    for t in (decode_tool, validate_tool):
        if not t.is_file():
            raise SystemExit(f"missing tool: {t}")
    if not (baseline / "manifest.json").is_file():
        raise SystemExit(f"baseline is not a published bundle (manifest.json missing): {baseline}")

    manifest = load_manifest(baseline)
    screens = manifest.get("screens", [])
    if len(screens) < 2:
        raise SystemExit("baseline needs at least 2 screens")
    ctx = {
        "min_screens": args.min_screens,
        "target": screens[0]["name"],
        "second": screens[1]["name"],
    }
    tool_hashes = {
        "decode_evidence.py": sha256_file(decode_tool),
        "validate_evidence.py": sha256_file(validate_tool),
    }
    for helper in ("pngpack.py", "make_sig.py"):
        hp = tooling / helper
        if hp.is_file():
            tool_hashes[helper] = sha256_file(hp)

    report = {
        "schema": "p49.agent31.negative_tests.v1",
        "tooling_dir": str(tooling),
        "tooling_sha256": tool_hashes,
        "baseline": {
            "path": str(baseline),
            "manifest_sha256": sha256_file(baseline / "manifest.json"),
            "trace_sha256": manifest.get("trace_sha256"),
            "screens": [s["name"] for s in screens],
            "baseline_pixel_digests_unique": len({s["pixel_sha256"] for s in screens}) == len(screens),
            "pre_run_sha256_manifest": manifest.get("pre_run_sha256"),
            "pre_run_sha256_actual": sha256_file(baseline / "pre_run.json") if (baseline / "pre_run.json").exists() else None,
            "pre_run_sha256_matches": (
                manifest.get("pre_run_sha256") == sha256_file(baseline / "pre_run.json")
                if (baseline / "pre_run.json").exists() else None
            ),
        },
        "positive_control": {},
        "cases": [],
    }

    with tempfile.TemporaryDirectory(prefix="p49_neg_") as tmp:
        tmp_path = Path(tmp)

        # Positive control: untouched copy must pass both tools.
        pc_dir = tmp_path / "positive_control"
        copy_bundle(baseline, pc_dir)
        dec_rc, dec_out = run_tool(decode_tool, pc_dir)
        val_rc, val_out = run_tool(validate_tool, pc_dir)
        report["positive_control"] = {
            "decode_rc": dec_rc, "validate_rc": val_rc,
            "pass": dec_rc == 0 and val_rc == 0,
            "decode_output": dec_out, "validate_output": val_out,
        }

        for name, fn, kind, desc in CASES:
            case_dir = tmp_path / name
            copy_bundle(baseline, case_dir)
            m = load_manifest(case_dir)
            try:
                expect = fn(case_dir, m, ctx)
            except Exception as e:  # harness bug or unexpected baseline shape
                report["cases"].append({
                    "name": name, "kind": kind, "description": desc,
                    "harness_error": f"{type(e).__name__}: {e}", "pass": False,
                })
                continue
            dec_rc, dec_out = run_tool(decode_tool, case_dir)
            val_rc, val_out = run_tool(validate_tool, case_dir)
            rejected = dec_rc != 0 or val_rc != 0
            if kind == "info":
                passed = True  # informational: records observed behavior only
                expected_text = "informational"
            else:
                # A rejection at either layer counts, but self-consistent cases must
                # reach the acceptance layer (decode must accept them first), otherwise
                # the mutation failed to isolate the rule under test.
                if kind == "self":
                    passed = dec_rc == 0 and val_rc != 0 if expect.get("validate_reject") else (dec_rc != 0)
                else:
                    passed = dec_rc != 0
                expected_text = json.dumps(expect)
            entry = {
                "name": name,
                "kind": kind,
                "description": desc,
                "expected": expected_text,
                "decode_rc": dec_rc,
                "validate_rc": val_rc,
                "rejected": rejected,
                "pass": passed,
                "decode_output": dec_out,
                "validate_output": val_out,
            }
            if kind == "info":
                entry["observed_enforced"] = rejected
                entry["gap"] = not rejected
            report["cases"].append(entry)
            if args.verbose:
                tag = "PASS" if passed else "FAIL"
                gap = " (gap)" if kind == "info" and not rejected else ""
                print(f"[{tag}] {name:38s} decode_rc={dec_rc} validate_rc={val_rc}{gap}")

    normal = [c for c in report["cases"] if c.get("kind") in ("raw", "self")]
    info = [c for c in report["cases"] if c.get("kind") == "info"]
    report["summary"] = {
        "positive_control_pass": report["positive_control"]["pass"],
        "normal_cases": len(normal),
        "normal_passed": sum(1 for c in normal if c.get("pass")),
        "normal_failed": [c["name"] for c in normal if not c.get("pass")],
        "informational_cases": len(info),
        "informational_enforced": [c["name"] for c in info if c.get("observed_enforced")],
        "informational_gaps": [c["name"] for c in info if c.get("gap")],
        "all_pass": report["positive_control"]["pass"] and all(c.get("pass") for c in normal),
    }

    print(f"[negative-tests] baseline={baseline.name} screens={len(screens)} min_screens={args.min_screens}")
    print(f"[negative-tests] positive_control rc=({report['positive_control']['decode_rc']},"
          f"{report['positive_control']['validate_rc']}) pass={report['positive_control']['pass']}")
    print(f"[negative-tests] normal={report['summary']['normal_passed']}/{report['summary']['normal_cases']} "
          f"failed={report['summary']['normal_failed']}")
    print(f"[negative-tests] informational gaps={report['summary']['informational_gaps']}")
    for c in report["cases"]:
        if c.get("harness_error"):
            print(f"  HARNESS ERROR {c['name']}: {c['harness_error']}")
        elif not c.get("pass"):
            print(f"  FAIL {c['name']}: decode_rc={c.get('decode_rc')} validate_rc={c.get('validate_rc')} "
                  f"decode={c.get('decode_output','')[:160]!r} validate={c.get('validate_output','')[:160]!r}")

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"[negative-tests] wrote {out}")
    return 0 if report["summary"]["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
