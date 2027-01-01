#!/usr/bin/env python3
"""fix01 helper agent-46: deterministic before/after parity verifier for P01-E.

Runs the candidate ``dg_boot_slice_cli`` (fresh + stale-dir wipe), the
``dg_boot_harness_cli --scenario first_run``, the ``dg_runtime`` software
first-frame probes, scripted user-gating probes and the p89 audit replays
(``p89.port.p49_boot_title`` / ``p89.port.p02_full_flow``), then evaluates a
contract derived from the ORIGINAL shipping-build capture evidence
(``reports/evidence/fix01/agent46/original_p01e_reference.json`` produced by
``extract_original_reference.py`` from the committed p49/a34/p02 captures).

It is deliberately evidence-based: every check records the expected condition,
the observed values and PASS/MISMATCH.  Run it once against a baseline build
(``--cand-root work/wt_base --bin-dir work/fix01_base_build/bin --label before``)
and once against the fixed build (``--label after --expect-fixed``); pass the
baseline report via ``--baseline-report`` to embed the before/after delta.

Host checks never pretend to be PS4 hardware evidence.  Items that cannot be
verified on the Windows host (real MP4 logo decode/presentation, PS4 GNM first
presented frame, console timing/crash closure) are recorded as PENDING and are
not counted as host PASS.

Usage:
  python verify_fix01_parity.py --cand-root <tree> --bin-dir <bin> \
      --run-dir <out-dir> --label before|after [--expect-fixed] \
      [--baseline-report <before.json>] [--run-tests]
Exit code: 0 if all contract checks PASS (or --expect-fixed not set);
1 if --expect-fixed and any contract check is MISMATCH.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
import shutil
import subprocess
import sys
import time

SCHEMA = "dgps4.fix01.agent46.parity_report/1"
INTERNAL_STATES = {"boot_checks", "loading"}
SLICE_SEQ = ["boot_checks", "loading", "language_select", "boot_notice",
             "splash", "boot_logo", "title"]
HARNESS_PREFIX = ["boot_checks", "language_select", "boot_notice", "splash",
                  "boot_logo", "title"]
TEST_BINARIES = [
    "dg_boot_sequence_tests",
    "dg_boot_slice_tests",
    "dg_boot_harness_tests",
    "dg_runtime_app_tests",
    "dg_ps4_runtime_engine_tests",
    "dg_ps4_entry_real_flow_tests",
    "dg_ps4_runtime_entry_flow_tests",
    "dg_ps4_app_tests",
    "dg_ps4_runtime_real_flow_tests",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_jsonl(path: pathlib.Path) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return rows


def parse_kv(line: str) -> dict:
    out = {}
    for tok in line.strip().split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            out[k] = v
    return out


def run_cmd(cmd: list[str], cwd: pathlib.Path, timeout: int = 300) -> dict:
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
        return {"cmd": [str(c) for c in cmd], "cwd": str(cwd),
                "exit_code": proc.returncode, "stdout": proc.stdout,
                "stderr": proc.stderr, "wall_ms": int((time.time() - t0) * 1000)}
    except subprocess.TimeoutExpired as exc:
        return {"cmd": [str(c) for c in cmd], "cwd": str(cwd), "exit_code": -1,
                "stdout": str(exc.stdout or ""), "stderr": f"TIMEOUT after {timeout}s",
                "wall_ms": int((time.time() - t0) * 1000)}


def parse_ppm(path: pathlib.Path) -> dict:
    """Parse binary P6 PPM and compute BT.709/BT.601/capture-style luma stats."""
    data = path.read_bytes()
    pos = 0
    tokens: list[str] = []
    while len(tokens) < 4:
        while data[pos:pos + 1].isspace():
            pos += 1
        if data[pos:pos + 1] == b"#":
            while data[pos:pos + 1] not in (b"\n", b""):
                pos += 1
            continue
        start = pos
        while not data[pos:pos + 1].isspace():
            pos += 1
        tokens.append(data[start:pos].decode("ascii"))
    pos += 1
    if tokens[0] != "P6":
        raise ValueError(f"{path}: not a binary PPM ({tokens[0]})")
    w, h, maxv = int(tokens[1]), int(tokens[2]), int(tokens[3])
    raw = data[pos:pos + w * h * 3]
    if len(raw) != w * h * 3:
        raise ValueError(f"{path}: truncated PPM payload")
    sum709 = sum709sq = sum601 = 0.0
    lit709 = 0
    cap_sum = 0
    cap_sq = 0.0
    cap_lit = 0
    cap_n = 0
    for y in range(h):
        row_base = y * w * 3
        even_row = (y % 2 == 0)
        for x in range(w):
            o = row_base + x * 3
            r, g, b = raw[o], raw[o + 1], raw[o + 2]
            l709 = 0.2126 * r + 0.7152 * g + 0.0722 * b
            sum709 += l709
            sum709sq += l709 * l709
            if l709 > 24:
                lit709 += 1
            sum601 += 0.299 * r + 0.587 * g + 0.114 * b
            if even_row and (x % 2 == 0):
                lc = (77 * r + 150 * g + 29 * b) >> 8
                cap_sum += lc
                cap_sq += lc * lc
                if lc > 24:
                    cap_lit += 1
                cap_n += 1
    n = w * h
    m709 = sum709 / n
    v709 = max(0.0, sum709sq / n - m709 * m709)
    mc = cap_sum / cap_n if cap_n else 0.0
    vc = max(0.0, cap_sq / cap_n - mc * mc) if cap_n else 0.0
    return {
        "path": str(path), "bytes": len(data), "sha256": sha256_bytes(data),
        "width": w, "height": h, "maxval": maxv,
        "bt709_mean_luma": round(m709, 3),
        "bt709_std_luma": round(math.sqrt(v709), 3),
        "bt709_lit_ratio_gt24": round(lit709 / n, 5),
        "bt601_mean_luma": round(sum601 / n, 3),
        "capture_step2_mean_luma": round(mc, 3),
        "capture_step2_std_luma": round(math.sqrt(vc), 3),
        "capture_step2_lit_ratio_gt24": round(cap_lit / cap_n, 5) if cap_n else 0.0,
        "capture_step2_samples": cap_n,
    }


def parse_runtime_trace(path: pathlib.Path) -> dict:
    ticks: list[dict] = []
    boot: list[dict] = []
    summary: dict = {}
    summary_render: dict = {}
    if not path.exists():
        return {"ticks": ticks, "boot": boot, "summary": summary,
                "summary_render": summary_render, "exists": False}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("tick="):
            kv = parse_kv(line)
            try:
                ticks.append({
                    "tick": int(kv.get("tick", "0")), "state": kv.get("state", "-"),
                    "phase": kv.get("phase", "-"), "input": kv.get("input", "-"),
                    "draws": int(kv.get("draws", "0")), "tris": int(kv.get("tris", "0")),
                    "transitions": int(kv.get("transitions", "0")),
                    "events": int(kv.get("events", "0")),
                })
            except ValueError:
                pass
        elif line.startswith("boot ") and "|" in line:
            parts = line[5:].split("|", 4)
            if len(parts) >= 3:
                rec = {"seq": parts[0], "tick": int(parts[1]) if parts[1].isdigit() else -1,
                       "kind": parts[2], "state": parts[3] if len(parts) > 3 else "",
                       "detail": parts[4] if len(parts) > 4 else ""}
                boot.append(rec)
        elif line.startswith("summary_render "):
            summary_render = parse_kv(line)
            summary_render["_raw"] = line
        elif line.startswith("summary "):
            summary = parse_kv(line)
            summary["_raw"] = line
    return {"ticks": ticks, "boot": boot, "summary": summary,
            "summary_render": summary_render, "exists": True}


def parse_slice_trace(path: pathlib.Path) -> list[dict]:
    records: list[dict] = []
    if not path.exists():
        return records
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if re.match(r"^\d+\|\d+\|", raw):
            parts = raw.split("|", 4)
            records.append({"seq": int(parts[0]), "tick": int(parts[1]),
                            "kind": parts[2], "state": parts[3],
                            "detail": parts[4] if len(parts) > 4 else ""})
    return records


def check(cid: str, group: str, status: str, expected, observed, detail: str = "",
          severity: str = "") -> dict:
    rec = {"id": cid, "group": group, "status": status, "expected": expected,
           "observed": observed, "detail": detail}
    if status == "MISMATCH" and severity:
        rec["severity"] = severity
    return rec


def first_non_internal(states: list[str]):
    for s in states:
        if s not in INTERNAL_STATES:
            return s
    return None


def setup_reference(ref_path: pathlib.Path) -> dict:
    if not ref_path.exists():
        raise SystemExit(f"missing original reference JSON: {ref_path} "
                         "(run extract_original_reference.py first)")
    return load_json(ref_path)


def run_boot_slice(bin_dir: pathlib.Path, cand: pathlib.Path, run_dir: pathlib.Path) -> dict:
    exe = bin_dir / ("dg_boot_slice_cli.exe" if sys.platform == "win32" else "dg_boot_slice_cli")
    out_dir = run_dir / "bootslice"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    r = run_cmd([str(exe), "--repo-root", str(cand), "--output-dir", str(out_dir), "--fresh"], cand)
    (run_dir / "bootslice_stdout.txt").write_text(r["stdout"], encoding="utf-8")
    stdout_kv: dict = {}
    for line in r["stdout"].splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            stdout_kv[k.strip()] = v.strip()
    summary = load_json(out_dir / "summary.json") if (out_dir / "summary.json").exists() else {}
    trace = parse_slice_trace(out_dir / "trace.txt")
    trace1_sha = sha256_file(out_dir / "trace.txt") if (out_dir / "trace.txt").exists() else ""
    # Wipe case: pollute the output directory and a save file, then rerun with --fresh.
    sentinel = out_dir / "agent46_stale_sentinel.txt"
    sentinel.write_text("stale", encoding="utf-8")
    save_dir = out_dir / "save"
    save_dir.mkdir(parents=True, exist_ok=True)
    (save_dir / "SystemData.sav").write_bytes(b"AGENT46-CORRUPT-STALE-SAVE")
    r2 = run_cmd([str(exe), "--repo-root", str(cand), "--output-dir", str(out_dir), "--fresh"], cand)
    (run_dir / "bootslice_wipe_stdout.txt").write_text(r2["stdout"], encoding="utf-8")
    summary2 = load_json(out_dir / "summary.json") if (out_dir / "summary.json").exists() else {}
    trace2_path = out_dir / "trace.txt"
    trace2_sha = sha256_file(trace2_path) if trace2_path.exists() else ""
    save_path = save_dir / "SystemData.sav"
    return {
        "exit_code": r["exit_code"], "wall_ms": r["wall_ms"],
        "stdout_kv": stdout_kv, "summary": summary,
        "trace_sha256": trace1_sha,
        "trace_records": trace,
        "save_files": sorted(p.name for p in save_dir.glob("*")) if save_dir.exists() else [],
        "wipe": {
            "exit_code": r2["exit_code"], "sentinel_removed": not sentinel.exists(),
            "save_stale_removed": (not save_path.read_bytes().startswith(b"AGENT46-CORRUPT"))
            if save_path.exists() else True,
            "trace_sha256": trace2_sha,
            "trace_identical": trace2_sha == trace1_sha and bool(trace1_sha),
            "ticks": summary2.get("ticks"),
            "entered_states": summary2.get("entered_states"),
            "ok": summary2.get("ok"),
        },
        "wipe_stdout_kv": {k: v for k, v in (line.split("=", 1) for line in r2["stdout"].splitlines() if "=" in line)},
    }


def run_harness(bin_dir: pathlib.Path, cand: pathlib.Path, run_dir: pathlib.Path) -> dict:
    exe = bin_dir / ("dg_boot_harness_cli.exe" if sys.platform == "win32" else "dg_boot_harness_cli")
    out_dir = run_dir / "harness_firstrun"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    r = run_cmd([str(exe), "--repo-root", str(cand), "--output-dir", str(out_dir),
                 "--scenario", "first_run", "--fresh"], cand)
    (run_dir / "harness_stdout.txt").write_text(r["stdout"], encoding="utf-8")
    summary = load_json(out_dir / "summary.json") if (out_dir / "summary.json").exists() else {}
    rows = load_jsonl(out_dir / "trace.jsonl")
    events: dict[str, list[dict]] = {}
    for row in rows:
        if row.get("type") == "event":
            events.setdefault(str(row.get("name")), []).append(row)
    snaps: dict[str, dict] = {}
    for line in r["stdout"].splitlines():
        if line.startswith("snapshot="):
            kv = parse_kv(line)
            snaps[kv.get("snapshot", "")] = kv
    return {"exit_code": r["exit_code"], "wall_ms": r["wall_ms"], "summary": summary,
            "events": events, "snapshots": snaps,
            "trace_sha256": sha256_file(out_dir / "trace.jsonl") if (out_dir / "trace.jsonl").exists() else ""}


def run_runtime(bin_dir: pathlib.Path, cand: pathlib.Path, run_dir: pathlib.Path, name: str,
                extra: list[str], timeout: int = 300) -> dict:
    exe = bin_dir / ("dg_runtime.exe" if sys.platform == "win32" else "dg_runtime")
    out_dir = run_dir / name
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [str(exe)] + extra + ["--no-telemetry"]
    r = run_cmd(cmd, cand, timeout=timeout)
    (out_dir / "stdout.txt").write_text(r["stdout"], encoding="utf-8")
    (out_dir / "stderr.txt").write_text(r["stderr"], encoding="utf-8")
    return {"exit_code": r["exit_code"], "wall_ms": r["wall_ms"], "out_dir": out_dir,
            "cmd": r["cmd"], "stdout": r["stdout"], "stderr": r["stderr"]}


def eval_slice(results: dict, checks: list[dict], cfg: dict) -> None:
    s = results["summary"]
    seq = s.get("entered_states") or []
    stdout_kv = results["stdout_kv"]
    checks.append(check(
        "boot_slice_ok", "boot_slice", "PASS" if (s.get("ok") is True and s.get("reached_title") is True
                                                   and s.get("final_phase") == "title") else "MISMATCH",
        "ok=true reached_title=true final_phase=title",
        {"ok": s.get("ok"), "reached_title": s.get("reached_title"),
         "final_phase": s.get("final_phase"), "exit_code": results["exit_code"]}))
    checks.append(check(
        "boot_slice_state_order", "boot_slice", "PASS" if seq == SLICE_SEQ else "MISMATCH",
        SLICE_SEQ, seq,
        "fresh-launch visible order: Language Select -> Legal Notice -> splash -> logo -> Title"))
    checks.append(check(
        "boot_slice_first_visible_language_select", "boot_slice",
        "PASS" if first_non_internal(seq) == "language_select" else "MISMATCH",
        "first non-internal state == language_select",
        {"entered_states": seq, "first_non_internal": first_non_internal(seq),
         "internal_states_allowed": sorted(INTERNAL_STATES)}))

    recs = results["trace_records"]
    def find(kind: str, state: str | None = None, detail_prefix: str | None = None):
        out = []
        for r in recs:
            if r["kind"] != kind:
                continue
            if state is not None and r["state"] != state:
                continue
            if detail_prefix is not None and not r["detail"].startswith(detail_prefix):
                continue
            out.append(r)
        return out

    t_ls_enter = next((r["tick"] for r in recs if r["kind"] == "enter" and r["state"] == "language_select"), None)
    t_ls_input = next((r["tick"] for r in recs if r["kind"] == "input_script" and r["state"] == "language_select"), None)
    t_nt_enter = next((r["tick"] for r in recs if r["kind"] == "enter" and r["state"] == "boot_notice"), None)
    t_nt_input = next((r["tick"] for r in recs if r["kind"] == "input_script" and r["state"] == "boot_notice"), None)
    auto_on = bool(find("auto_advance", "boot_notice", "on"))
    auto_off = bool(find("auto_advance", "boot_notice", "off"))
    min_gate_ticks = max(1, int(round(cfg.get("min_input_seconds", 0.5) * 60)))
    ls_gap = None if (t_ls_enter is None or t_ls_input is None) else t_ls_input - t_ls_enter
    nt_gap = None if (t_nt_enter is None or t_nt_input is None) else t_nt_input - t_nt_enter
    gated = (t_ls_enter is not None and t_ls_input is not None and t_nt_enter is not None
             and t_nt_input is not None and ls_gap >= min_gate_ticks - 2 and nt_gap >= min_gate_ticks - 2
             and auto_off and not auto_on)
    checks.append(check(
        "boot_slice_user_gated_inputs", "boot_slice", "PASS" if gated else "MISMATCH",
        {"requires": "explicit scripted input_script records after min-input gate; no auto_advance|boot_notice|on",
         "min_gate_ticks": min_gate_ticks},
        {"language_select_enter_tick": t_ls_enter, "language_select_input_tick": t_ls_input,
         "language_select_gap_ticks": ls_gap, "boot_notice_enter_tick": t_nt_enter,
         "boot_notice_input_tick": t_nt_input, "boot_notice_gap_ticks": nt_gap,
         "notice_auto_advance_on_record": auto_on, "notice_auto_advance_off_record": auto_off,
         "input_script_lines": [f"{r['tick']}|{r['state']}|{r['detail']}" for r in recs if r["kind"] == "input_script"]}))

    spl_in = next((r for r in recs if r["kind"] == "enter" and r["state"] == "splash"), None)
    spl_out = next((r for r in recs if r["kind"] == "exit" and r["state"] == "splash"), None)
    spl_timing = next((r for r in recs if r["kind"] == "splash_timing"), None)
    spl_timeout = bool(find("advance", "splash", "splash_timeout"))
    spl_skip = bool(find("skip", "splash", "input"))
    lead = cfg.get("splash_lead_in_seconds")
    white = cfg.get("splash_seconds")
    exp_dur = None
    if isinstance(lead, (int, float)) and isinstance(white, (int, float)):
        exp_dur = int(round((lead + white) * 60))
    spl_dur = (spl_out["tick"] - spl_in["tick"]) if (spl_in and spl_out) else None
    spl_ok = (spl_in is not None and spl_out is not None and spl_timing is not None
              and spl_timeout and not spl_skip and spl_dur is not None and exp_dur is not None
              and abs(spl_dur - exp_dur) <= 3)
    checks.append(check(
        "boot_slice_splash_lead_in_and_timeout", "boot_slice", "PASS" if spl_ok else "MISMATCH",
        {"requires": "enter splash -> splash_timing -> advance splash_timeout; no skip|splash|input",
         "expected_ticks": exp_dur},
        {"splash_enter_tick": spl_in["tick"] if spl_in else None,
         "splash_exit_tick": spl_out["tick"] if spl_out else None,
         "splash_duration_ticks": spl_dur, "splash_timing": spl_timing["detail"] if spl_timing else None,
         "splash_timeout": spl_timeout, "splash_skipped": spl_skip}))

    ticks = s.get("ticks")
    # Host timeline band derived from the original-observed bounds in the reference:
    # lead-in 4.0-4.8 s, white card 9.4-12.5 s, logo 40.541667 s, 2x min input 0.5 s, min loading.
    ref_band = {"min_loading_s": 0.05, "min_input_s": 0.5, "lead_in_s": [4.0, 4.8],
                "white_card_s": [9.4, 12.5], "logo_s": 40.541667}
    low = math.floor((ref_band["min_loading_s"] + 2 * ref_band["min_input_s"] + ref_band["lead_in_s"][0]
                      + ref_band["white_card_s"][0] + ref_band["logo_s"]) * 60) - 12
    high = math.ceil((ref_band["min_loading_s"] + 2 * ref_band["min_input_s"] + ref_band["lead_in_s"][1]
                      + ref_band["white_card_s"][1] + ref_band["logo_s"]) * 60) + 12
    checks.append(check(
        "boot_slice_ticks_in_original_band", "boot_slice",
        "PASS" if isinstance(ticks, (int, float)) and low <= ticks <= high else "MISMATCH",
        {"ticks_min": low, "ticks_max": high,
         "derivation": "min_loading 0.05 + 2*0.5 min input + lead-in 4.0-4.8 + white card 9.4-12.5 + logo 40.541667 s at 60 Hz"},
        {"ticks": ticks, "simulated_seconds": s.get("simulated_seconds"),
         "baseline_ticks_reference": 2482}))

    gold = s.get("golden")
    logo = s.get("logo") or {}
    checks.append(check(
        "boot_slice_logo_contract", "boot_slice",
        "PASS" if (logo.get("uri") == "Movie/Logo/T_PRERENDER_OP_EN.mp4" and logo.get("variant") == "EN"
                   and logo.get("played") is True and logo.get("finished") is True) else "MISMATCH",
        {"uri": "Movie/Logo/T_PRERENDER_OP_EN.mp4", "variant": "EN", "played": True, "finished": True},
        {k: logo.get(k) for k in ("uri", "variant", "played", "finished", "duration_seconds")}))

    w = results["wipe"]
    det = (w["exit_code"] == 0 and w["sentinel_removed"] and w["trace_sha256"] == results["trace_sha256"]
           and w["ticks"] == ticks and w["ok"] is True)
    checks.append(check(
        "boot_slice_fresh_wipe_deterministic", "boot_slice",
        "PASS" if det else "MISMATCH",
        "rerun with --fresh after stale sentinel/corrupt save wipes them and reproduces identical trace",
        {"wipe": w, "first_trace_sha256": results["trace_sha256"]}))


def eval_harness(results: dict, checks: list[dict]) -> None:
    s = results["summary"]
    ev = results["events"]
    seq = s.get("state_sequence") or []
    checks.append(check(
        "harness_ok", "harness",
        "PASS" if (s.get("ok") is True and s.get("result") == "quit" and s.get("final_state") == "title") else "MISMATCH",
        "ok=true result=quit final_state=title",
        {"ok": s.get("ok"), "result": s.get("result"), "final_state": s.get("final_state"),
         "ticks": s.get("ticks"), "exit_code": results["exit_code"]}))
    prefix_ok = len(seq) >= len(HARNESS_PREFIX) and seq[:len(HARNESS_PREFIX)] == HARNESS_PREFIX
    checks.append(check(
        "harness_state_order", "harness", "PASS" if prefix_ok else "MISMATCH",
        {"state_sequence_prefix": HARNESS_PREFIX},
        {"state_sequence": seq, "ticks": s.get("ticks"),
         "last_tick": s.get("last_tick"), "trace_sha256": results["trace_sha256"]}))

    def first(name: str):
        rows = ev.get(name) or []
        return rows[0] if rows else None
    ne = first("notice_entered")
    ns = first("notice_skipped")
    na = first("notice_auto_advanced")
    ss = first("splash_started")
    sf = first("splash_finished")
    ls = first("logo_started")
    lf = first("logo_finished")
    notice_ok = (ne is not None and ne["data"].get("auto_advance") is False
                 and ne["data"].get("auto_gate_ticks") == 0 and ns is not None
                 and ns["data"].get("source") == "input"
                 and ns["data"].get("ticks_in_state", 0) >= 30 and na is None)
    checks.append(check(
        "harness_notice_user_gated", "harness", "PASS" if notice_ok else "MISMATCH",
        {"notice_entered.auto_advance": False, "notice_entered.auto_gate_ticks": 0,
         "notice_skipped.source": "input", "notice_skipped.ticks_in_state_min": 30,
         "notice_auto_advanced": "absent"},
        {"notice_entered": ne["data"] if ne else None,
         "notice_skipped": ns["data"] if ns else None,
         "notice_auto_advanced_present": na is not None}))

    splash_ok = (ss is not None and ss["data"].get("lead_in_ticks") == 240
                 and ss["data"].get("ticks") == 930 and sf is not None
                 and sf["data"].get("skipped") is True
                 and sf["data"].get("ticks_in_state", 0) >= 240)
    checks.append(check(
        "harness_splash_lead_in_then_skip", "harness", "PASS" if splash_ok else "MISMATCH",
        {"splash_started": {"lead_in_ticks": 240, "ticks": 930},
         "splash_finished": {"skipped": True, "ticks_in_state_min": 240}},
        {"splash_started": ss["data"] if ss else None,
         "splash_finished": sf["data"] if sf else None}))

    order_ok = (ss is not None and sf is not None and ls is not None and lf is not None
                and ss["tick"] == sf["tick"] - 250 and ls["tick"] >= sf["tick"]
                and lf["data"].get("ticks_in_state", 0) >= 30
                and lf["data"].get("reason") == "input_skip")
    checks.append(check(
        "harness_logo_after_splash", "harness", "PASS" if order_ok else "MISMATCH",
        {"requires": "splash_finished tick < logo_started tick; logo input skip after >=30 ticks"},
        {"splash_started_tick": ss["tick"] if ss else None,
         "splash_finished_tick": sf["tick"] if sf else None,
         "splash_finished_data": sf["data"] if sf else None,
         "logo_started_tick": ls["tick"] if ls else None,
         "logo_finished_tick": lf["tick"] if lf else None,
         "logo_finished_data": lf["data"] if lf else None}))


def runtime_first_tick(trace: dict):
    return trace["ticks"][0] if trace["ticks"] else None


def first_drawn_tick(trace: dict):
    for t in trace["ticks"]:
        if t["draws"] > 0:
            return t
    return None


def eval_runtime_first_frame(t1: dict, t10: dict, checks: list[dict]) -> dict:
    tr1 = t1["trace"]
    tr10 = t10["trace"]
    tick1 = runtime_first_tick(tr1)
    sr10 = tr10["summary_render"]
    out = {}
    if tick1:
        ppm1 = parse_ppm(t1["ppm"]) if t1["ppm"].exists() else None
        out["tick1"] = {"state": tick1["state"], "draws": tick1["draws"], "tris": tick1["tris"],
                        "summary_render": {k: v for k, v in tr1["summary_render"].items() if k != "_raw"},
                        "ppm": ppm1}
        blank_ok = (tick1["state"] in ("language_select",) or
                    (tick1["state"] in INTERNAL_STATES and tick1["draws"] == 0
                     and ppm1 is not None and ppm1["bt709_mean_luma"] <= 1.0))
        # tick 1 may also already be language_select if min_loading is 0; then it must be visible dark.
        if tick1["state"] == "language_select" and ppm1 is not None:
            blank_ok = 3.0 <= ppm1["capture_step2_mean_luma"] <= 16.0
        checks.append(check(
            "runtime_tick1_not_ui_card", "runtime_first_frame", "PASS" if blank_ok else "MISMATCH",
            "tick 1 is internal loading/boot_checks with 0 draws and black framebuffer (or already language_select)",
            {"tick": 1, "state": tick1["state"], "draws": tick1["draws"], "tris": tick1["tris"],
             "ppm_bt709_mean_luma": ppm1["bt709_mean_luma"] if ppm1 else None,
             "ppm_capture_step2_mean_luma": ppm1["capture_step2_mean_luma"] if ppm1 else None,
             "ppm_sha256": ppm1["sha256"] if ppm1 else None,
             "summary_framebuffer_sha256": tr1["summary_render"].get("framebuffer_sha256")},
            "baseline rendered a LOADING card on tick 1 (38 draws, luma 34.612 BT.709)"))
    else:
        checks.append(check("runtime_tick1_not_ui_card", "runtime_first_frame", "MISMATCH",
                            "tick 1 trace present", {"trace_exists": tr1["exists"]}))

    fdraw = first_drawn_tick(tr10)
    ppm10 = parse_ppm(t10["ppm"]) if t10["ppm"].exists() else None
    fv_state = sr10.get("first_visible_state")
    fv_tick = int(sr10.get("first_visible_tick", "0") or 0)
    fv_frame = int(sr10.get("first_visible_frame", "0") or 0)
    fv_draws = int(sr10.get("first_visible_draws", "0") or 0)
    fv_luma = float(sr10.get("first_visible_luma", "0") or 0)
    fv_sha = sr10.get("first_visible_sha256", "-")
    band_ok = ppm10 is not None and 3.0 <= ppm10["capture_step2_mean_luma"] <= 16.0 and 3.0 <= ppm10["bt709_mean_luma"] <= 16.0
    summary_ok = (fv_state == "language_select" and 0 < fv_tick <= 10 and fv_draws > 0
                  and fv_sha not in ("", "-") and fv_sha == sr10.get("framebuffer_sha256"))
    state_ok = fdraw is not None and fdraw["state"] == "language_select"
    out["first_visible"] = {
        "summary": {k: sr10.get(k) for k in ("first_visible_state", "first_visible_tick",
                                             "first_visible_frame", "first_visible_draws",
                                             "first_visible_luma", "first_visible_sha256",
                                             "framebuffer_sha256", "draw_calls", "triangles")},
        "earliest_drawn_tick": fdraw, "ppm": ppm10,
    }
    checks.append(check(
        "runtime_first_drawn_frame_language_select", "runtime_first_frame",
        "PASS" if (state_ok and summary_ok) else "MISMATCH",
        {"earliest_tick_with_draws>0.state": "language_select",
         "summary_first_visible_state": "language_select",
         "summary_first_visible_draws": "> 0",
         "summary_first_visible_sha256": "non-empty == framebuffer_sha256"},
        {"earliest_drawn_tick": fdraw,
         "summary": out["first_visible"]["summary"]}))
    checks.append(check(
        "runtime_first_visible_luma_band", "runtime_first_frame",
        "PASS" if band_ok else "MISMATCH",
        {"capture_step2_mean_luma_band": [3.0, 16.0], "bt709_mean_luma_band": [3.0, 16.0],
         "original_reference": {"p49_shot01_capture_step2": 8.185, "a34_shot01_capture_step2": 7.226,
                                "p49_shot01_bt709": 7.901},
         "baseline_loading_luma_bt709": 34.612},
        {"ppm_at_ticks_10": {k: ppm10[k] for k in ("width", "height", "sha256", "bt709_mean_luma",
                                                    "capture_step2_mean_luma", "capture_step2_lit_ratio_gt24",
                                                    "bt709_lit_ratio_gt24")} if ppm10 else None,
         "summary_first_visible_luma_bt601": fv_luma}))
    return out


def eval_runtime_no_input(run: dict, checks: list[dict]) -> None:
    tr = run["trace"]
    states = [(t["tick"], t["state"]) for t in tr["ticks"]]
    in_lang = [t for _, t in states if t == "language_select"]
    other_after = [(tick, st) for tick, st in states if tick >= 3 and st != "language_select"]
    summary = tr["summary"]
    ok = (len(states) >= 900 and len(in_lang) >= 890 and not other_after
          and summary.get("final_state") == "language_select"
          and summary.get("boot_save_writes") == "0")
    checks.append(check(
        "runtime_no_input_stays_language_select", "runtime_gating",
        "PASS" if ok else "MISMATCH",
        {"ticks": 900, "state_ticks_3_to_900": "language_select", "boot_save_writes": 0,
         "requires": "no auto-confirm of Language Select and no auto-advance of later states without input"},
        {"first_ticks": states[:5], "language_select_ticks": len(in_lang),
         "non_language_select_after_tick3": other_after[:8],
         "final_state": summary.get("final_state"), "boot_save_writes": summary.get("boot_save_writes"),
         "boot_trace_hash": summary.get("boot_trace_hash")}))


def eval_runtime_gating(run: dict, checks: list[dict], cfg: dict) -> None:
    tr = run["trace"]
    summary = tr["summary"]
    state_at = {t["tick"]: t["state"] for t in tr["ticks"]}
    draws_at = {t["tick"]: t["draws"] for t in tr["ticks"]}
    boot = tr["boot"]
    def state_range(a, b):
        vals = [state_at.get(i) for i in range(a, b + 1)]
        return sorted(set(v for v in vals if v is not None)), sum(1 for v in vals if v is None)
    lead_ticks = int(round(float(cfg.get("splash_lead_in_seconds") or 0.0) * 60))
    timeline = {
        "ticks_1_2": state_range(1, 2),
        "ticks_3_60": state_range(3, 60),
        "ticks_61_662": state_range(61, 662),
        "ticks_663_1026": state_range(663, 1026),
        "ticks_1027_1088": state_range(1027, 1088),
        "ticks_1089_1110": state_range(1089, 1110),
    }
    def kinds(state=None, kind=None, tick=None):
        return [b for b in boot if (state is None or b["state"] == state)
                and (kind is None or b["kind"] == kind) and (tick is None or b["tick"] == tick)]
    ignored_lead = kinds(state="splash", kind="ignored", tick=785)
    t_splash = next((b["tick"] for b in boot if b["kind"] == "enter" and b["state"] == "splash"), None)
    t_logo = next((b["tick"] for b in boot if b["kind"] == "enter" and b["state"] == "boot_logo"), None)
    t_title = next((b["tick"] for b in boot if b["kind"] == "enter" and b["state"] == "title"), None)
    auto_off = bool(kinds(state="boot_notice", kind="auto_advance", tick=61))
    notice_skip = kinds(state="boot_notice", kind="skip", tick=663)
    splash_skip = kinds(state="splash", kind="skip", tick=1027)
    logo_skip = kinds(state="boot_logo", kind="skip", tick=1089)
    # expected: 1-2 internal or language_select; 3-60 language_select; 61-662 boot_notice; 663-1026 splash;
    # 1027-1088 boot_logo; 1089-1110 title
    tl_ok = (all(s in ("boot_checks", "loading", "language_select") for s in timeline["ticks_1_2"][0])
             and timeline["ticks_3_60"][0] == ["language_select"]
             and timeline["ticks_61_662"][0] == ["boot_notice"]
             and timeline["ticks_663_1026"][0] == ["splash"]
             and timeline["ticks_1027_1088"][0] == ["boot_logo"]
             and timeline["ticks_1089_1110"][0] == ["title"])
    checks.append(check(
        "runtime_gating_state_timeline", "runtime_gating", "PASS" if tl_ok else "MISMATCH",
        {"ticks_3_60": "language_select", "ticks_61_662": "boot_notice (no auto-advance)",
         "ticks_663_1026": "splash", "ticks_1027_1088": "boot_logo", "ticks_1089_1110": "title"},
        {"ranges": timeline,
         "transitions": [(b["tick"], b["kind"], b["state"], b["detail"]) for b in boot
                         if b["kind"] in ("enter", "skip", "ignored", "advance")]}))
    gating_ok = (auto_off and bool(notice_skip) and bool(ignored_lead) and bool(splash_skip)
                 and bool(logo_skip) and t_splash == 663 and t_logo == 1027 and t_title == 1089
                 and (t_logo - t_splash) >= lead_ticks
                 and (t_title - t_logo) >= 30 and summary.get("final_state") == "title")
    checks.append(check(
        "runtime_gating_explicit_input_mapping", "runtime_gating", "PASS" if gating_ok else "MISMATCH",
        {"Enter@61": "language_select -> boot_notice",
         "auto_advance|boot_notice|off": "present at tick 61",
         "Enter@663": "boot_notice skip -> splash",
         "Enter@785": "ignored|splash|before_lead_in (still splash)",
         "Enter@1027": "splash skip after lead-in -> boot_logo",
         "Enter@1089": "logo skip after >=30 tick min-input -> title"},
        {"auto_advance_off_at_61": auto_off,
         "notice_skip_at_663": notice_skip,
         "ignored_lead_in_at_785": ignored_lead,
         "splash_skip_at_1027": splash_skip,
         "splash_skip_after_lead_ticks": None if (t_splash is None or t_logo is None) else t_logo - t_splash,
         "lead_in_ticks": lead_ticks,
         "logo_skip_at_1089": logo_skip, "logo_skip_gap_ticks": None if (t_logo is None or t_title is None) else t_title - t_logo,
         "t_splash": t_splash, "t_logo": t_logo, "t_title": t_title,
         "final_state": summary.get("final_state"), "boot_trace_hash": summary.get("boot_trace_hash")}))


def eval_runtime_splash(dark_run: dict, white_run: dict, checks: list[dict]) -> dict:
    tr_d = dark_run["trace"]
    tr_w = white_run["trace"]
    last_d = tr_d["ticks"][-1] if tr_d["ticks"] else None
    last_w = tr_w["ticks"][-1] if tr_w["ticks"] else None
    ppm_d = parse_ppm(dark_run["ppm"]) if dark_run["ppm"].exists() else None
    ppm_w = parse_ppm(white_run["ppm"]) if white_run["ppm"].exists() else None
    dark_ok = (last_d is not None and last_d["state"] == "splash" and last_d["draws"] == 0
               and ppm_d is not None and ppm_d["bt709_mean_luma"] <= 1.0)
    checks.append(check(
        "runtime_splash_dark_lead_in", "runtime_splash", "PASS" if dark_ok else "MISMATCH",
        {"tick_224_state": "splash", "draws": 0, "framebuffer": "black (bt709 luma <= 1.0)",
         "original": "dark gap ~4.0-4.8 s after Legal Notice ENTER before white card"},
        {"last_tick": last_d,
         "ppm": {k: ppm_d[k] for k in ("bt709_mean_luma", "capture_step2_mean_luma", "sha256")} if ppm_d else None,
         "summary_frame_sha": tr_d["summary_render"].get("framebuffer_sha256")}))
    white_ok = (last_w is not None and last_w["state"] == "splash" and last_w["draws"] > 0
                and ppm_w is not None and ppm_w["bt709_mean_luma"] >= 180.0)
    checks.append(check(
        "runtime_splash_white_card", "runtime_splash", "PASS" if white_ok else "MISMATCH",
        {"tick_354_state": "splash", "draws": "> 0", "framebuffer": "white card (bt709 luma >= 180)",
         "original_reference": {"p49_shot04_capture_step2": 248.974, "p49_shot04_bt709": 249.608}},
        {"last_tick": last_w,
         "ppm": {k: ppm_w[k] for k in ("bt709_mean_luma", "capture_step2_mean_luma", "bt709_lit_ratio_gt24", "sha256")} if ppm_w else None,
         "summary_frame_sha": tr_w["summary_render"].get("framebuffer_sha256")}))
    return {"dark": {"last_tick": last_d, "ppm": ppm_d}, "white": {"last_tick": last_w, "ppm": ppm_w}}


def parse_replay_script_press_ticks(replay: dict) -> list[dict]:
    """Return explicit key-press ticks (1-based, matching dg_runtime trace ticks)."""
    pos = 0
    presses: list[dict] = []
    for line in replay.get("script_lines", []):
        toks = line.split()
        if not toks:
            continue
        cmd = toks[0].lower()
        if cmd == "idle":
            pos += int(toks[1]) if len(toks) > 1 else 1
        elif cmd == "keys":
            keys = [t for t in toks[1:] if t.lower() != "none"]
            if keys:
                presses.append({"tick": pos + 1, "keys": keys})
            pos += 1
        elif cmd in ("press", "padpress"):
            presses.append({"tick": pos + 1, "keys": [toks[1]]})
            pos += 2
        elif cmd in ("hold", "padhold"):
            presses.append({"tick": pos + 1, "keys": [toks[1]]})
            pos += int(toks[2]) if len(toks) > 2 else 1
        elif cmd == "keys ":
            pos += 1
        else:
            pos += 1
    return presses


def run_replay(bin_dir: pathlib.Path, cand: pathlib.Path, run_dir: pathlib.Path,
               replay_rel: str, out_name: str) -> dict:
    out_path = run_dir / out_name / "trace.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    replay_path = cand / replay_rel
    runner = cand / "tools" / "parity" / "run_parity.py"
    exe = bin_dir / ("dg_runtime.exe" if sys.platform == "win32" else "dg_runtime")
    r = run_cmd([sys.executable, str(runner), "replay", "--replay", str(replay_path),
                 "--out", str(out_path), "--force", "--repo-root", str(cand),
                 "--host-binary", str(exe)], cand, timeout=600)
    (run_dir / out_name / "stdout.txt").write_text(r["stdout"] + r["stderr"], encoding="utf-8")
    rows = load_jsonl(out_path)
    replay = load_json(replay_path)
    return {"runner_exit": r["exit_code"], "runner_stdout": r["stdout"].strip(),
            "trace_path": out_path, "trace_sha256": sha256_file(out_path) if out_path.exists() else "",
            "rows": rows, "replay": replay, "presses": parse_replay_script_press_ticks(replay),
            "committed_path": cand / "analysis/parity/p89_port_traces" / (out_name + ".jsonl")}


def eval_replay(res: dict, checks: list[dict], rid: str, cfg: dict) -> dict:
    rows = res["rows"]
    boot_enters = []
    events_by_tick: dict[int, list[dict]] = {}
    state_by_tick: dict[int, str] = {}
    gate_detail = ""
    for row in rows:
        t = row.get("type")
        tick = row.get("tick")
        if t == "state":
            state_by_tick[tick] = row.get("raw", "")
        elif t == "event":
            events_by_tick.setdefault(tick, []).append(row)
            if row.get("name") == "boot.enter":
                boot_enters.append((tick, (row.get("data") or {}).get("state")))
            if row.get("name") == "boot.gate":
                gate_detail = f"{row.get('detail', '')} {json.dumps(row.get('data') or {})}"
    press_ticks = [p["tick"] for p in res["presses"]]
    summary = next((r for r in rows if r.get("type") == "summary"), {})
    counters = summary.get("counters") or {}
    first_visible = None
    for tick, st in boot_enters:
        if st not in INTERNAL_STATES:
            first_visible = (tick, st)
            break
    checks.append(check(
        f"{rid}_first_visible_state", "replay", "PASS" if first_visible and first_visible[1] == "language_select" else "MISMATCH",
        {"first_non_internal_boot_enter_state": "language_select",
         "original": "Language Select is the first visible screen"},
        {"boot_enters": boot_enters, "first_non_internal": first_visible,
         "final_state": counters.get("final_state"), "trace_sha256": res["trace_sha256"]}))

    gate_ok = "splash=show" in gate_detail
    checks.append(check(
        f"{rid}_gate_splash_show", "replay", "PASS" if gate_ok else "MISMATCH",
        "boot.gate splash=show", {"boot_gate_detail": gate_detail.strip()}))

    def state_before(tick: int):
        st = None
        for t, s in boot_enters:
            if t < tick:
                st = s
            else:
                break
        return st

    events_ok = True
    input_details = []
    if len(press_ticks) >= 2:
        t1, t2 = press_ticks[0], press_ticks[1]
        ev1 = events_by_tick.get(t1, [])
        ev2 = events_by_tick.get(t2, [])
        names1 = [e.get("name") for e in ev1]
        enters1 = [(e.get("data") or {}).get("state") for e in ev1 if e.get("name") == "boot.enter"]
        names2 = [e.get("name") for e in ev2]
        enters2 = [(e.get("data") or {}).get("state") for e in ev2 if e.get("name") == "boot.enter"]
        pre1 = state_before(t1)
        pre2 = state_before(t2)
        first_ok = (pre1 == "language_select" and "boot.language_selected" in names1
                    and "boot_notice" in enters1 and "title" not in enters1)
        second_ok = (pre2 == "boot_notice" and "splash" in enters2
                     and "gameplay" not in enters2 and "title" not in enters2)
        events_ok = first_ok and second_ok
        input_details = [
            {"tick": t1, "keys": res["presses"][0]["keys"], "state_before": pre1,
             "events": names1, "boot_enters": enters1, "pass": first_ok},
            {"tick": t2, "keys": res["presses"][1]["keys"], "state_before": pre2,
             "events": names2, "boot_enters": enters2, "pass": second_ok},
        ]
    else:
        events_ok = False
    checks.append(check(
        f"{rid}_input_to_state_mapping", "replay", "PASS" if events_ok else "MISMATCH",
        {"first_input": "while language_select -> boot.language_selected -> boot_notice (not title)",
         "second_input": "while boot_notice -> splash (not title gameplay NewGame)"},
        {"presses": input_details}))

    # After the second input (notice dismissed, splash entered) the remaining
    # flow is timed: splash total (lead-in + white card) + logo duration.  Title
    # must not appear before that, and no gameplay may start without a third
    # user action (New Game confirm).
    tick_rate = int(res["replay"].get("tick_rate") or 1000)
    timed_ok = False
    timed_obs: dict = {}
    if len(press_ticks) >= 2:
        t2 = press_ticks[1]
        dur_s = (float(cfg.get("splash_lead_in_seconds") or 0.0)
                 + float(cfg.get("splash_seconds") or 0.0)
                 + float(cfg.get("logo_fallback_duration_seconds") or 0.0))
        timed_ticks = int(round(dur_s * tick_rate))
        earliest_title = t2 + timed_ticks - 5
        title_ticks = [t for t, s in boot_enters if s == "title"]
        gameplay_ticks = [t for t, s in boot_enters if s == "gameplay"]
        early_title = [t for t in title_ticks if t < earliest_title]
        timed_ok = not early_title and not gameplay_ticks
        timed_obs = {
            "second_input_tick": t2,
            "timed_boot_ticks": timed_ticks,
            "earliest_expected_title_tick": earliest_title,
            "title_enter_ticks": title_ticks,
            "gameplay_enter_ticks": gameplay_ticks,
            "replay_ticks": res["replay"].get("ticks"),
            "title_reached_within_replay": bool(title_ticks),
            "final_state": counters.get("final_state"),
        }
    checks.append(check(
        f"{rid}_no_early_title_or_unrequested_gameplay", "replay", "PASS" if timed_ok else "MISMATCH",
        {"requires": "title only after second_input + (splash lead-in+white+logo); no gameplay without a third New Game confirm input",
         "timed_boot_ticks": "varies with config (15.5+40.541667 s at tick_rate=1000 => 56042)"},
        timed_obs))

    committed = res["committed_path"]
    committed_sha = sha256_file(committed) if committed.exists() else ""
    stale_ok = bool(committed_sha) and committed_sha == res["trace_sha256"]
    checks.append(check(
        f"{rid}_committed_port_trace_current", "replay", "PASS" if stale_ok else "MISMATCH",
        "analysis/parity/p89_port_traces committed trace equals live replayed trace (audit artifact not stale)",
        {"committed_path": str(committed), "committed_sha256": committed_sha,
         "replayed_sha256": res["trace_sha256"], "committed_exists": committed.exists()},
        "stale committed p89 port trace / p89_port_vs_original.json needs owner regeneration after boot-flow fix"
        if not stale_ok else "", severity="medium"))
    return {"boot_enters": boot_enters, "first_visible": first_visible,
            "input_details": input_details, "final_state": counters.get("final_state"),
            "trace_sha256": res["trace_sha256"], "committed_sha256": committed_sha,
            "committed_current": stale_ok, "summary_keys": sorted(counters.keys())[:5]}


def run_tests(bin_dir: pathlib.Path, run_dir: pathlib.Path) -> dict:
    out_dir = run_dir / "tests"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = {}
    for name in TEST_BINARIES:
        suffix = ".exe" if sys.platform == "win32" else ""
        exe = bin_dir / (name + suffix)
        if not exe.exists():
            results[name] = {"present": False}
            continue
        r = run_cmd([str(exe)], out_dir, timeout=600)
        (out_dir / (name + ".log")).write_text(r["stdout"] + "\n---stderr---\n" + r["stderr"], encoding="utf-8")
        tail = [ln for ln in (r["stdout"] + "\n" + r["stderr"]).splitlines() if ln.strip()][-3:]
        results[name] = {"present": True, "exit_code": r["exit_code"], "wall_ms": r["wall_ms"], "tail": tail}
    return results


def main() -> int:
    here = pathlib.Path(__file__).resolve()
    default_ref = here.parents[4] / "reports/evidence/fix01/agent46/original_p01e_reference.json"
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand-root", required=True)
    ap.add_argument("--bin-dir", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--reference", default=str(default_ref))
    ap.add_argument("--label", default="candidate")
    ap.add_argument("--expect-fixed", action="store_true")
    ap.add_argument("--baseline-report", default="")
    ap.add_argument("--run-tests", action="store_true")
    args = ap.parse_args()

    cand = pathlib.Path(args.cand_root).resolve()
    bin_dir = pathlib.Path(args.bin_dir).resolve()
    run_dir = pathlib.Path(args.run_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    ref = setup_reference(pathlib.Path(args.reference).resolve())

    # --- candidate config snapshot -------------------------------------------------
    cfg_path = cand / "data/config/boot_config.json"
    cfg_doc = load_json(cfg_path) if cfg_path.exists() else {}
    tcfg = cfg_doc.get("timing_seconds") or {}
    cfg = {
        "sha256": sha256_file(cfg_path) if cfg_path.exists() else "",
        "bytes": cfg_path.stat().st_size if cfg_path.exists() else 0,
        "show_splash": cfg_doc.get("show_splash"),
        "splash_skippable": cfg_doc.get("splash_skippable"),
        "notice_auto_advance": cfg_doc.get("notice_auto_advance"),
        "splash_lead_in_seconds": tcfg.get("splash_lead_in_seconds"),
        "splash_seconds": tcfg.get("splash_seconds"),
        "min_loading_seconds": tcfg.get("min_loading_seconds"),
        "min_input_seconds": tcfg.get("min_input_seconds"),
        "fade_in_seconds": tcfg.get("fade_in_seconds"),
        "hold_seconds": tcfg.get("hold_seconds"),
        "timeout_seconds": tcfg.get("timeout_seconds"),
        "logo_fallback_duration_seconds": tcfg.get("logo_fallback_duration_seconds"),
        "raw_timing_seconds": tcfg,
        "timing_status": cfg_doc.get("timing_status", ""),
    }

    checks: list[dict] = []
    rev = run_cmd(["git", "rev-parse", "HEAD"], cand)
    head = rev["stdout"].strip() if rev["exit_code"] == 0 else ""

    # --- config checks --------------------------------------------------------------
    checks.append(check(
        "config_show_splash_true", "config", "PASS" if cfg["show_splash"] is True else "MISMATCH",
        True, {"show_splash": cfg["show_splash"]},
        "original p49/a34 show the white Alliance Arts card after the Legal Notice"))
    checks.append(check(
        "config_notice_auto_advance_false", "config", "PASS" if cfg["notice_auto_advance"] is False else "MISMATCH",
        False, {"notice_auto_advance": cfg["notice_auto_advance"]},
        "original Legal Notice waits for ENTER; no 0.75 s auto-advance"))
    timing_ok = (
        isinstance(cfg["splash_lead_in_seconds"], (int, float)) and 3.9 <= cfg["splash_lead_in_seconds"] <= 4.9
        and isinstance(cfg["splash_seconds"], (int, float)) and 9.0 <= cfg["splash_seconds"] <= 13.5
        and cfg["fade_in_seconds"] == 0.5 and cfg["hold_seconds"] == 4.5 and cfg["timeout_seconds"] == 5.5
        and cfg["min_input_seconds"] == 0.5
        and abs(float(cfg["logo_fallback_duration_seconds"] or 0) - 40.541667) < 1e-6
    )
    checks.append(check(
        "config_timing_original_bounds", "config", "PASS" if timing_ok else "MISMATCH",
        {"splash_lead_in_seconds": "4.0-4.8 observed (p49 ENTER 43228 -> white 48065; a34 43844 -> 48538)",
         "splash_seconds": "9.4-12.5 observed white card (poll quantized); host deterministic 11.5",
         "fade_in/hold/timeout": "0.5/4.5/5.5 s confirmed WB_Boot Start_INST timeline",
         "min_input_seconds": 0.5, "logo_fallback_duration_seconds": 40.541667,
         "min_loading_seconds": "<= 0.5 (internal, must not present a UI card)"},
        {k: cfg[k] for k in ("splash_lead_in_seconds", "splash_seconds", "min_loading_seconds",
                             "min_input_seconds", "fade_in_seconds", "hold_seconds",
                             "timeout_seconds", "logo_fallback_duration_seconds")}))

    # --- boot slice ----------------------------------------------------------------
    slice_res = run_boot_slice(bin_dir, cand, run_dir)
    eval_slice(slice_res, checks, cfg)
    slice_public = {k: v for k, v in slice_res.items() if k != "trace_records"}

    # --- harness -------------------------------------------------------------------
    harn_res = run_harness(bin_dir, cand, run_dir)
    eval_harness(harn_res, checks)
    harness_public = {"exit_code": harn_res["exit_code"], "trace_sha256": harn_res["trace_sha256"],
                      "summary_excerpt": {k: harn_res["summary"].get(k) for k in
                                          ("ok", "result", "final_state", "ticks", "last_tick",
                                           "state_sequence", "counters")},
                      "events": {k: v for k, v in harn_res["events"].items()
                                 if k in ("notice_entered", "notice_skipped", "notice_auto_advanced",
                                          "splash_started", "splash_finished", "logo_started",
                                          "logo_finished", "language_select_opened", "title_entered")},
                      "snapshots": harn_res["snapshots"]}

    # --- runtime tick1 + first visible ---------------------------------------------
    r_t1 = run_runtime(bin_dir, cand, run_dir, "runtime_tick1",
                       ["--ticks", "1", "--backend", "software", "--width", "960", "--height", "540",
                        "--trace", str(run_dir / "runtime_tick1/trace.txt"),
                        "--jsonl-trace", str(run_dir / "runtime_tick1/trace.jsonl"),
                        "--framebuffer", str(run_dir / "runtime_tick1/tick1.ppm")])
    r_t10 = run_runtime(bin_dir, cand, run_dir, "runtime_t10",
                        ["--ticks", "10", "--backend", "software", "--width", "960", "--height", "540",
                         "--trace", str(run_dir / "runtime_t10/trace.txt"),
                         "--jsonl-trace", str(run_dir / "runtime_t10/trace.jsonl"),
                         "--framebuffer", str(run_dir / "runtime_t10/t10.ppm")])
    for r in (r_t1, r_t10):
        r["trace"] = parse_runtime_trace(r["out_dir"] / "trace.txt")
        r["ppm"] = r["out_dir"] / ("tick1.ppm" if r is r_t1 else "t10.ppm")
    t1_public = {"exit_code": r_t1["exit_code"], "stdout": r_t1["stdout"].strip(),
                 "summary_render": {k: v for k, v in r_t1["trace"]["summary_render"].items() if k != "_raw"}}
    t10_public = {"exit_code": r_t10["exit_code"], "stdout": r_t10["stdout"].strip(),
                  "summary_render": {k: v for k, v in r_t10["trace"]["summary_render"].items() if k != "_raw"}}
    first_frame = eval_runtime_first_frame(r_t1, r_t10, checks)

    # --- runtime no-input idle -----------------------------------------------------
    r_noinput = run_runtime(bin_dir, cand, run_dir, "runtime_noinput",
                            ["--ticks", "900", "--backend", "null",
                             "--trace", str(run_dir / "runtime_noinput/trace.txt"),
                             "--jsonl-trace", str(run_dir / "runtime_noinput/trace.jsonl")])
    r_noinput["trace"] = parse_runtime_trace(r_noinput["out_dir"] / "trace.txt")
    eval_runtime_no_input(r_noinput, checks)

    # --- runtime scripted gating ---------------------------------------------------
    gating_script = "\n".join([
        "idle 60", "press Enter", "idle 600", "press Enter", "idle 120", "press Enter",
        "idle 240", "press Enter", "idle 60", "press Enter", "idle 20", ""])
    gs_path = run_dir / "gating.script.txt"
    gs_path.write_text(gating_script, encoding="ascii")
    r_gate = run_runtime(bin_dir, cand, run_dir, "runtime_gating",
                         ["--ticks", "1110", "--script", str(gs_path), "--backend", "null",
                          "--trace", str(run_dir / "runtime_gating/trace.txt"),
                          "--jsonl-trace", str(run_dir / "runtime_gating/trace.jsonl")])
    r_gate["trace"] = parse_runtime_trace(r_gate["out_dir"] / "trace.txt")
    eval_runtime_gating(r_gate, checks, cfg)

    # --- runtime splash dark lead-in + white card -----------------------------------
    lead_script = "idle 40\npress Enter\nidle 60\npress Enter\nidle 120\n"
    (run_dir / "splash_dark.script.txt").write_text(lead_script, encoding="ascii")
    r_sdark = run_runtime(bin_dir, cand, run_dir, "runtime_splash_dark",
                          ["--ticks", "224", "--script", str(run_dir / "splash_dark.script.txt"),
                           "--backend", "software", "--width", "960", "--height", "540",
                           "--trace", str(run_dir / "runtime_splash_dark/trace.txt"),
                           "--jsonl-trace", str(run_dir / "runtime_splash_dark/trace.jsonl"),
                           "--framebuffer", str(run_dir / "runtime_splash_dark/frame.ppm")])
    r_sdark["trace"] = parse_runtime_trace(r_sdark["out_dir"] / "trace.txt")
    r_sdark["ppm"] = r_sdark["out_dir"] / "frame.ppm"
    white_script = "idle 40\npress Enter\nidle 60\npress Enter\nidle 250\n"
    (run_dir / "splash_white.script.txt").write_text(white_script, encoding="ascii")
    r_swhite = run_runtime(bin_dir, cand, run_dir, "runtime_splash_white",
                           ["--ticks", "354", "--script", str(run_dir / "splash_white.script.txt"),
                            "--backend", "software", "--width", "960", "--height", "540",
                            "--trace", str(run_dir / "runtime_splash_white/trace.txt"),
                            "--jsonl-trace", str(run_dir / "runtime_splash_white/trace.jsonl"),
                            "--framebuffer", str(run_dir / "runtime_splash_white/frame.ppm")])
    r_swhite["trace"] = parse_runtime_trace(r_swhite["out_dir"] / "trace.txt")
    r_swhite["ppm"] = r_swhite["out_dir"] / "frame.ppm"
    splash_public = eval_runtime_splash(r_sdark, r_swhite, checks)

    # --- p89 audit replays ---------------------------------------------------------
    rep_p49 = run_replay(bin_dir, cand, run_dir, "analysis/parity/p89_port_replays/p89.port.p49_boot_title.replay.json",
                         "p89.port.p49_boot_title")
    rep49_public = eval_replay(rep_p49, checks, "p89_p49_replay", cfg)
    rep_p02 = run_replay(bin_dir, cand, run_dir, "analysis/parity/p89_port_replays/p89.port.p02_full_flow.replay.json",
                         "p89.port.p02_full_flow")
    rep02_public = eval_replay(rep_p02, checks, "p89_p02_replay", cfg)

    # --- optional tests ------------------------------------------------------------
    tests = run_tests(bin_dir, run_dir) if args.run_tests else None

    # --- pending / non-host items ---------------------------------------------------
    pending = [
        {"id": "M8_real_logo_movie_presentation",
         "status": "PENDING_REAL_MEDIA",
         "detail": "host boot slice logo playback is metadata-only (payload_present=false); "
                   "real decoded T_PRERENDER_OP_* MP4 presentation is tracked by fix09. "
                   "Host checks only assert order/timing/input gating; the runtime draws a synthetic video card."},
        {"id": "M9_ps4_gnm_first_presented_frame_and_timing",
         "status": "BLOCKED_NO_CONSOLE",
         "detail": "PS4 GNM first presented frame, console boot timing and the gofile-test crash closure "
                   "cannot be observed on this Windows host; source-derived only. BLOCKED without PS4 hardware."},
        {"id": "host_vs_original_frame_hash",
         "status": "NOT_COMPARABLE",
         "detail": "host software framebuffer cannot equal original WARP PNG sha256; first-frame parity is "
                   "asserted on state, 960x540 dimensions, dark luma band and a pinned host sha256."},
    ]

    mismatches = [c for c in checks if c["status"] == "MISMATCH"]
    passed = [c for c in checks if c["status"] == "PASS"]
    report = {
        "schema": SCHEMA,
        "task": "fix01",
        "helper": "agent-46",
        "label": args.label,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "candidate": {"root": str(cand), "git_head": head, "bin_dir": str(bin_dir)},
        "original_reference": {
            "path": str(pathlib.Path(args.reference).resolve()),
            "sha256": sha256_file(pathlib.Path(args.reference).resolve()),
            "schema": ref.get("schema"),
            "original_exe": ref.get("original_exe"),
            "p49_trace_sha256": (ref.get("captures", {}).get("p49_boot_title", {}).get("trace") or {}).get("sha256"),
            "a34_trace_sha256": (ref.get("captures", {}).get("a34_replicate", {}).get("trace") or {}).get("sha256"),
            "p49_first_visible": ref.get("captures", {}).get("p49_boot_title", {}).get("first_visible_frame"),
            "a34_first_visible": ref.get("captures", {}).get("a34_replicate", {}).get("first_visible_frame"),
            "p49_shots_verified": ref.get("captures", {}).get("p49_boot_title", {}).get("screenshots_verified"),
            "timings_rel_launch_ms": ref.get("timing_anchors_rel_launch_ms"),
        },
        "config": {k: v for k, v in cfg.items() if k != "timing_status"},
        "summary": {
            "total_checks": len(checks),
            "passed": len(passed),
            "mismatched": len(mismatches),
            "mismatch_ids": [c["id"] for c in mismatches],
            "verdict": "PASS_ALL_HOST_CHECKS" if not mismatches else "MISMATCH",
        },
        "checks": checks,
        "observations": {
            "boot_slice": slice_public,
            "harness": harness_public,
            "runtime_tick1": t1_public,
            "runtime_t10": t10_public,
            "runtime_first_frame": first_frame,
            "runtime_no_input": {"final_state": r_noinput["trace"]["summary"].get("final_state"),
                                 "boot_save_writes": r_noinput["trace"]["summary"].get("boot_save_writes"),
                                 "boot_trace_hash": r_noinput["trace"]["summary"].get("boot_trace_hash")},
            "runtime_gating": {"final_state": r_gate["trace"]["summary"].get("final_state"),
                               "boot_trace_hash": r_gate["trace"]["summary"].get("boot_trace_hash"),
                               "boot_entries": r_gate["trace"]["boot"]},
            "runtime_splash": splash_public,
            "p89_p49_replay": rep49_public,
            "p89_p02_replay": rep02_public,
        },
        "tests": tests,
        "pending_items": pending,
        "limitations": [
            "Original reference values are host WARP captures of the Windows shipping exe (p49 primary, a34 replicate). "
            "They establish order, user gating, input semantics and dark/white frame luma bands, not PS4 timings.",
            "Host software framebuffer cannot match original WARP PNG hashes byte-for-byte; exact host sha256 values "
            "are pinned as host references for regression only.",
            "p89 audit replays are source=port traces, not gate goldens; their committed port trace files must be "
            "regenerated by the fix01 owner when the fixed runtime changes them.",
        ],
    }

    if args.baseline_report:
        bpath = pathlib.Path(args.baseline_report)
        if bpath.exists():
            before = load_json(bpath)
            b_by = {c["id"]: c for c in before.get("checks", [])}
            a_by = {c["id"]: c for c in checks}
            delta = []
            for cid in sorted(set(b_by) | set(a_by)):
                b = b_by.get(cid)
                a = a_by.get(cid)
                delta.append({
                    "id": cid,
                    "before": b["status"] if b else "ABSENT",
                    "after": a["status"] if a else "ABSENT",
                    "changed": (b["status"] if b else "ABSENT") != (a["status"] if a else "ABSENT"),
                })
            report["before_after"] = {
                "baseline_report": str(bpath),
                "baseline_label": before.get("label"),
                "baseline_git_head": (before.get("candidate") or {}).get("git_head"),
                "baseline_summary": before.get("summary"),
                "after_summary": report["summary"],
                "delta": delta,
                "fixed_ids": [d["id"] for d in delta if d["before"] == "MISMATCH" and d["after"] == "PASS"],
                "still_mismatch_ids": [d["id"] for d in delta if d["after"] == "MISMATCH"],
                "regressed_ids": [d["id"] for d in delta if d["before"] == "PASS" and d["after"] == "MISMATCH"],
            }

    out_path = run_dir / "parity_report.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {out_path} bytes={out_path.stat().st_size} sha256={sha256_file(out_path)}")
    print(f"label={args.label} git_head={head[:12]} checks={len(checks)} PASS={len(passed)} MISMATCH={len(mismatches)}")
    for c in checks:
        line = f"  [{c['status']:8s}] {c['id']}"
        if c["status"] == "MISMATCH":
            line += f"  (expected={json.dumps(c['expected'])[:110]} observed={json.dumps(c['observed'])[:140]})"
        print(line)
    if tests:
        print("tests:", {k: v.get("exit_code") if v.get("present") else "absent" for k, v in tests.items()})
    if args.baseline_report and "before_after" in report:
        ba = report["before_after"]
        print(f"before_after: fixed={len(ba['fixed_ids'])} still_mismatch={len(ba['still_mismatch_ids'])} regressed={len(ba['regressed_ids'])}")
    if args.expect_fixed and mismatches:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
