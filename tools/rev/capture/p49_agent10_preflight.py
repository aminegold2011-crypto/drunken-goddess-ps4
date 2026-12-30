#!/usr/bin/env python3
"""p49 helper (agent-10): static scenario preflight, signature separability
audit and scenario-derived label audit for original-runtime capture bundles.

Why this exists
---------------
The p49 capture worker (DgCapture/DgCapture.cs) drives the *real* Windows
UE 5.8 shipping build under D3D11 WARP with SendInput + PrintWindow.  A run
can end with `status=ok` and 48 screenshots while being silently
desynchronised (agent-42's finding): fixed sleeps + blind clicks leave the
game on one screen, and every later shot carries the right file name but
the wrong pixels.  Every `wait-screen` gate is optional-by-design in the
worker unless omitted; the scenario itself is the only contract saying
which screen each shot should show.

This tool is deliberately independent (stdlib only, no owner code shared)
and adds three checks that do not need a live launch:

  signatures  Pairwise MAD matrix across every `.sig` 16x9 luma grid.
              Reports the nearest-neighbour distance and margin for each
              signature and lists ambiguous pairs (MAD < --ambiguity-mad).
              A gate whose signature is closer than the threshold to a
              different screen's signature cannot reliably identify a
              screen.

  scenario    Static DSL preflight.  Validates op syntax/arity (catching
              malformed/newline-broken scenario files), launch/WARP args,
              referenced sig files, duplicate/invalid shot names, and
              classifies every `shot` by the screen assertion that covers
              it:
                VERIFIED  fresh mandatory screen gate (wait-screen /
                          advance-until-screen / click-until-screen /
                          wait-screen-any, possibly plus wait-color) with
                          no state-changing input between gate and shot;
                SOFT      fresh gate but marked `optional` (a timeout
                          still yields status=ok and an unverified shot);
                STALE     a screen gate exists but a state-changing input
                          (click/skey/key/...) happened after it and
                          before the shot, so the asserted sig does not
                          describe the captured frame;
                UNGATED   no screen gate applies at all (blind shot).
              Also reports `open_loop_runs`: runs of >=2 state-changing
              inputs with no screen gate between them (the desync root
              cause), and whether each run is terminated by a mandatory
              screen gate.

  labels      Scenario-derived label audit of a published bundle
              (`manifest.json` + `*.png.b64`) or raw run (`screens/*.png`).
              Expected signatures for each shot come from the scenario's
              own gate ops (no hand-written map): decode every screenshot,
              recompute the 16x9 luma grid from the pixels, and check MAD
              against the expected sig(s) plus the nearest/second-nearest
              sig among all signatures.  Flags wrong-screen (desync)
              shots, soft/stale/ungated scenario shots and nearest-sig
              confusion.

Pure stdlib (json/struct/zlib/base64/hashlib/arithmetic).  Never launches
the game and never edits inputs.  Exit codes: 0 pass, 1 findings, 2 usage.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path

GRID_COLS, GRID_ROWS = 16, 9
SHOT_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
VALID_KEYS = re.compile(r"^(0X[0-9A-Fa-f]{1,4}|[A-Za-z0-9_]{1,24})$")

# Op arity (min_args, max_args) excluding the op token itself.  None = unbounded.
OP_SPECS = {
    "set": (2, None),
    "coords": (2, 2),
    "launch": (0, None),
    "attach": (0, 0),
    "wait-window": (0, 1),
    "wait-stable": (0, 4),
    "wait-nonblack": (0, 2),
    "wait-screen": (1, 4),
    "wait-not-screen": (3, 4),
    "wait-screen-any": (3, None),
    "wait-color": (8, 9),
    "advance-until-screen": (6, 7),
    "click-until-screen": (6, 7),
    "click-until-not-screen": (6, 7),
    "sleep": (0, 1),
    "shot": (1, None),
    "key": (1, 4),
    "skey": (1, 2),
    "click": (2, 2),
    "sclick": (2, 2),
    "move": (2, 2),
    "hover": (2, 2),
    "focus": (0, 0),
    "log": (1, None),
    "windows": (0, 0),
    "kill": (0, 0),
}
# Ops that assert the current screen matches a signature (the gate is
# checked at the end of the op; any input the op itself sends is part of
# the gate attempt, not a post-gate state change).
SCREEN_GATE_OPS = {
    "wait-screen": "wait_screen",
    "wait-screen-any": "wait_screen_any",
    "advance-until-screen": "advance_until_screen",
    "click-until-screen": "click_until_screen",
}
# Negative/weak gates: they say something about the frame (or a pixel) but
# do not name the expected screen label.
WEAK_GATE_OPS = {
    "wait-color": "color",
    "wait-not-screen": "not_screen",
    "click-until-not-screen": "click_not_screen",
    "wait-nonblack": "nonblack",
    "wait-stable": "stable",
}
# Ops that can change game state (blind inputs when not bracketed by gates).
STATE_CHANGER_OPS = {
    "sclick", "click", "skey", "key",
    "advance-until-screen", "click-until-screen", "click-until-not-screen",
}
POINTER_OPS = {"hover", "move"}


# ---------------------------------------------------------------------------
# Signatures (16x9 luma grids; same text format as DgCapture/make_sig)
# ---------------------------------------------------------------------------
def read_sig(path: Path) -> dict:
    text = path.read_text(encoding="ascii", errors="strict")
    toks = text.split()
    if len(toks) < 2:
        raise ValueError("sig too short")
    cols, rows = int(toks[0]), int(toks[1])
    if cols != GRID_COLS or rows != GRID_ROWS:
        raise ValueError(f"grid {cols}x{rows} != {GRID_COLS}x{GRID_ROWS}")
    vals = [int(v) for v in toks[2:2 + cols * rows]]
    if len(vals) != cols * rows:
        raise ValueError(f"expected {cols * rows} values, got {len(vals)}")
    if any(v < 0 or v > 255 for v in vals):
        raise ValueError("grid value out of 0..255")
    return {"cols": cols, "rows": rows, "grid": vals, "path": str(path)}


def mad(a: list[int], b: list[int]) -> float:
    if len(a) != len(b):
        raise ValueError("signature lengths differ")
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def load_sigs(sigs_dir: Path) -> dict:
    if not sigs_dir.is_dir():
        raise SystemExit(f"sigs directory not found: {sigs_dir}")
    out = {}
    for p in sorted(sigs_dir.glob("*.sig")):
        out[p.stem] = read_sig(p)
    if not out:
        raise SystemExit(f"no *.sig files in {sigs_dir}")
    return out


def audit_signatures(sigs: dict, ambiguity_mad: float) -> dict:
    names = sorted(sigs)
    grids = {n: sigs[n]["grid"] for n in names}
    pair_mad = {}
    matrix = {}
    nearest = {}
    ambiguous = []
    identical = []
    for i, a in enumerate(names):
        row = {}
        best = None
        second = None
        for j, b in enumerate(names):
            if i == j:
                continue
            m = mad(grids[a], grids[b])
            row[b] = round(m, 3)
            pair_mad[(a, b)] = m
            if best is None or m < best[1]:
                second = best
                best = (b, m)
            elif second is None or m < second[1]:
                second = (b, m)
            if i < j:
                if m == 0:
                    identical.append([a, b])
                if m < ambiguity_mad:
                    ambiguous.append({"a": a, "b": b, "mad": round(m, 3)})
        matrix[a] = row
        if best is not None:
            nearest[a] = {
                "nearest": best[0],
                "nearest_mad": round(best[1], 3),
                "second": second[0] if second else None,
                "second_mad": round(second[1], 3) if second else None,
                "margin": round(second[1] - best[1], 3) if second else None,
                "below_ambiguity": best[1] < ambiguity_mad,
            }
    all_mads = sorted(pair_mad.values())
    ambiguous.sort(key=lambda x: x["mad"])
    return {
        "schema": "p49.agent10.sig_separability.v1",
        "sigs_dir": None,  # filled by caller
        "sig_count": len(names),
        "grid": [GRID_COLS, GRID_ROWS],
        "ambiguity_mad": ambiguity_mad,
        "pairwise": {
            "count": len(all_mads),
            "min": round(all_mads[0], 3) if all_mads else None,
            "median": round(all_mads[len(all_mads) // 2], 3) if all_mads else None,
            "max": round(all_mads[-1], 3) if all_mads else None,
        },
        "ambiguous_pair_count": len(ambiguous),
        "ambiguous_pairs": ambiguous,
        "identical_pairs": identical,
        "nearest_neighbors": nearest,
        "pairwise_mad": matrix,
    }


# ---------------------------------------------------------------------------
# DSL parser / static preflight
# ---------------------------------------------------------------------------
def tokenize(line: str) -> list[str]:
    """Mirror DgCapture Tokenize(): double quotes group, whitespace splits."""
    out, cur, in_q = [], [], False
    for ch in line:
        if ch == '"':
            in_q = not in_q
        elif not in_q and ch.isspace():
            if cur:
                out.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
    if cur:
        out.append("".join(cur))
    return out


def parse_scenario(text: str) -> tuple[list[dict], list[dict]]:
    """Parse DSL text into steps; return (steps, errors)."""
    steps, errors = [], []
    raw_lines = text.splitlines()
    for idx, raw in enumerate(raw_lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        toks = tokenize(line)
        if not toks:
            continue
        op = toks[0].lower()
        args = toks[1:]
        if op not in OP_SPECS:
            errors.append({
                "line": idx,
                "kind": "unknown_op",
                "op": toks[0],
                "text": line[:80],
            })
            continue
        lo, hi = OP_SPECS[op]
        if len(args) < lo or (hi is not None and len(args) > hi):
            errors.append({
                "line": idx,
                "kind": "bad_arity",
                "op": op,
                "text": line[:120],
                "got_args": len(args),
                "expected": f"{lo}..{hi}" if hi is not None else f">={lo}",
            })
            continue
        steps.append({"line": idx, "op": op, "args": args, "raw": line})
    # Detect newline-fragmented files (a real failure mode seen on 2026-12-30:
    # full_flow.dsl was rewritten one character per line).
    single = sum(1 for e in errors if e["kind"] == "unknown_op" and len(e["op"]) <= 2)
    if single >= 8 and (not steps or single >= 40) and single * 2 >= len(errors) + len(steps):
        errors.append({
            "kind": "malformed_fragmented_dsl",
            "detail": f"{single} single/two-character unknown ops; file looks "
                      f"newline-fragmented (one character per line)",
        })
    return steps, errors


def _is_optional(args: list[str]) -> bool:
    return bool(args) and args[-1].lower() == "optional"


def _gate_from_step(step: dict) -> dict | None:
    op, a = step["op"], step["args"]
    opt = _is_optional(a)
    if op == "wait-screen":
        # wait-screen sig timeout_ms max_mad [optional]
        sig = a[0]
        return {"op": op, "kind": "screen", "sigs": [Path(sig).stem], "raw_sig": sig,
                "max_mad": _float_or_none(a[2]) if len(a) >= 3 else None,
                "optional": opt, "line": step["line"]}
    if op == "wait-screen-any":
        sig_args = a[2:]
        if opt:
            sig_args = sig_args[:-1]
        return {"op": op, "kind": "screen", "sigs": [Path(s).stem for s in sig_args],
                "raw_sigs": sig_args, "max_mad": _float_or_none(a[1]),
                "optional": opt, "line": step["line"]}
    if op == "advance-until-screen":
        return {"op": op, "kind": "screen", "sigs": [Path(a[4]).stem],
                "raw_sig": a[4], "max_mad": _float_or_none(a[5]),
                "optional": opt, "line": step["line"]}
    if op == "click-until-screen":
        return {"op": op, "kind": "screen", "sigs": [Path(a[4]).stem],
                "raw_sig": a[4], "max_mad": _float_or_none(a[5]),
                "optional": opt, "line": step["line"]}
    if op == "wait-color":
        return {"op": op, "kind": "color", "optional": opt, "line": step["line"],
                "color": a[:7]}
    if op == "wait-not-screen":
        return {"op": op, "kind": "not_screen", "sigs": [Path(a[0]).stem],
                "max_mad": _float_or_none(a[1]), "optional": opt, "line": step["line"]}
    if op == "click-until-not-screen":
        return {"op": op, "kind": "click_not_screen", "sigs": [Path(a[4]).stem],
                "min_mad": _float_or_none(a[5]), "optional": opt, "line": step["line"]}
    if op == "wait-nonblack":
        return {"op": op, "kind": "nonblack", "optional": opt, "line": step["line"]}
    if op == "wait-stable":
        return {"op": op, "kind": "stable", "optional": opt, "line": step["line"]}
    return None


def _float_or_none(s: str):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _input_desc(step: dict) -> str:
    op, a = step["op"], step["args"]
    if op in ("sclick", "click"):
        return f"{op} {a[0]} {a[1]}"
    if op in ("skey", "key"):
        return f"{op} {a[0]}" + (f" {a[1]}" if op == "skey" and len(a) > 1 else "")
    if op == "advance-until-screen":
        return f"{op} {a[0]}x{a[2]} -> {Path(a[4]).stem}"
    if op == "click-until-screen":
        return f"{op} ({a[0]},{a[1]})x{a[2]} -> {Path(a[4]).stem}"
    if op == "click-until-not-screen":
        return f"{op} ({a[0]},{a[1]})x{a[2]} -> not {Path(a[4]).stem}"
    return op


def _gate_discrimination(gate: dict, sigs: dict | None) -> dict | None:
    """For a screen gate, find the nearest signature outside its accepted
    set.  If that MAD is <= the gate's max_mad, the gate would also accept a
    different screen's signature (non-discriminating)."""
    if sigs is None or gate.get("kind") != "screen":
        return None
    listed = [s for s in gate["sigs"] if s in sigs]
    if not listed:
        return None
    thr = gate.get("max_mad")
    others = [s for s in sigs if s not in gate["sigs"]]
    if not others:
        return {"confusable_sig": None, "confusable_mad": None,
                "threshold": thr, "nondiscriminating": False}
    best = None
    for a in listed:
        for b in others:
            m = mad(sigs[a]["grid"], sigs[b]["grid"])
            if best is None or m < best[1]:
                best = (b, m)
    conf_sig, conf_mad = best
    non_disc = bool(thr is not None and conf_mad <= thr)
    return {
        "threshold": thr,
        "confusable_sig": conf_sig,
        "confusable_mad": round(conf_mad, 3),
        "nondiscriminating": non_disc,
        "note": ("gate threshold >= MAD to a different sig" if non_disc else None),
    }


def preflight_scenario(text: str, sigs: dict | None = None,
                       strict_sigs: bool = True) -> dict:
    """Static preflight of one scenario text.  Returns a JSON-able report."""
    steps, errors = parse_scenario(text)
    # --- structural validation -------------------------------------------
    issues: list[dict] = list(errors)
    missing_sigs: set[str] = set()
    launch_args = None
    coords = None
    seen_ops = []
    shot_names: dict[str, int] = {}
    launch_line = None
    attach_line = None
    first_wait_window = None
    last_launchish_line = None
    gate_disc_rows: list[dict] = []

    def add_issue(kind, line, **kw):
        d = {"kind": kind, "line": line}
        d.update(kw)
        issues.append(d)

    for st in steps:
        op, a, ln = st["op"], st["args"], st["line"]
        seen_ops.append(op)
        if op == "set":
            if a[0] == "args":
                launch_args = " ".join(a[1:])
        elif op == "coords":
            try:
                coords = (int(a[0], 0), int(a[1], 0))
                if coords[0] <= 0 or coords[1] <= 0:
                    raise ValueError
            except ValueError:
                add_issue("bad_coords", ln, args=a)
        elif op in ("launch", "attach"):
            if op == "launch":
                launch_line = ln
            else:
                attach_line = ln
            last_launchish_line = ln
        elif op == "wait-window":
            if first_wait_window is None:
                first_wait_window = ln
        elif op == "shot":
            name = a[0]
            if not SHOT_NAME_RE.match(name):
                add_issue("invalid_shot_name", ln, name=name)
            if name in shot_names:
                add_issue("duplicate_shot_name", ln, name=name,
                          first_line=shot_names[name])
            else:
                shot_names[name] = ln
        elif op in ("wait-screen", "wait-screen-any", "advance-until-screen",
                    "click-until-screen", "wait-not-screen", "click-until-not-screen"):
            raw_sigs = []
            if op == "wait-screen":
                raw_sigs = [a[0]]
            elif op in ("wait-screen-any",):
                raw_sigs = list(a[2:])
                if _is_optional(a):
                    raw_sigs = raw_sigs[:-1]
            elif op in ("advance-until-screen", "click-until-screen"):
                raw_sigs = [a[4]]
            elif op == "wait-not-screen":
                raw_sigs = [a[0]]
            elif op == "click-until-not-screen":
                raw_sigs = [a[4]]
            for s in raw_sigs:
                stem = Path(s).stem
                if sigs is not None and stem not in sigs:
                    missing_sigs.add(stem)
                    add_issue("missing_sig", ln, sig=s, resolved=stem)
        if op == "log":
            pass
    if launch_line is None and attach_line is None:
        add_issue("no_launch", None, detail="scenario has neither launch nor attach")
    if first_wait_window is not None and last_launchish_line is not None and \
            first_wait_window < last_launchish_line:
        add_issue("wait_window_before_launch", first_wait_window,
                  launch_line=last_launchish_line)
    if launch_args is None:
        add_issue("no_launch_args", None, detail="`set args ...` missing")
    else:
        low = launch_args.lower()
        for flag in ("-d3d11", "-allowsoftwarerendering", "-windowed"):
            if flag not in low:
                add_issue("launch_flag_missing", None, flag=flag, args=launch_args)
        if not re.search(r"-resx=\d+", launch_args, re.I) or \
                not re.search(r"-resy=\d+", launch_args, re.I):
            add_issue("launch_res_missing", None, args=launch_args)
        if "-d3d12" in low:
            add_issue("d3d12_flag_present", None, args=launch_args)
    if coords is None:
        add_issue("no_coords", None, detail="`coords W H` missing")
    if "shot" not in seen_ops:
        add_issue("no_shots", None)
    if "kill" not in seen_ops[-3:] and "kill" not in seen_ops:
        add_issue("no_kill", None)

    # --- shot classification ---------------------------------------------
    shots: list[dict] = []
    last_screen_gate: dict | None = None
    last_any_gate: dict | None = None
    state_changers_since_screen_gate = 0
    state_changers_since_any_gate = 0
    inputs_since_screen_gate: list[dict] = []
    shot_index = 0

    # open-loop run tracking: consecutive state-changing inputs with no
    # screen gate between them.
    open_runs: list[dict] = []
    cur_run: dict | None = None

    def close_run(next_gate: dict | None):
        nonlocal cur_run
        if cur_run is None:
            return
        run = cur_run
        cur_run = None
        if run["n_inputs"] >= 2:
            gate = next_gate
            run["next_gate"] = None if gate is None else {
                "line": gate["line"], "op": gate["op"],
                "sigs": gate.get("sigs"), "optional": gate.get("optional", False),
            }
            # Risk: an open-loop run of >=2 state-changing inputs.  It is
            # only bounded if a mandatory fresh screen gate follows (the
            # next gate counts as bounding only if it is a screen gate and
            # mandatory and not itself part of the run).
            bounded = bool(gate and gate["kind"] == "screen" and not gate.get("optional"))
            run["risk"] = "medium_bounded" if bounded else "high_unbounded"
            open_runs.append(run)

    for st in steps:
        op, a, ln = st["op"], st["args"], st["line"]
        gate = _gate_from_step(st)
        if gate is not None:
            if gate["kind"] == "screen":
                disc = _gate_discrimination(gate, sigs)
                if disc is not None:
                    gate_disc_rows.append({
                        "line": ln, "op": op, "sigs": gate["sigs"],
                        "max_mad": gate.get("max_mad"),
                        "optional": gate["optional"], **disc})
                close_run(gate)
                last_screen_gate = gate
                state_changers_since_screen_gate = 0
                inputs_since_screen_gate = []
                last_any_gate = gate
                state_changers_since_any_gate = 0
                continue
            # weak gate
            last_any_gate = gate
            state_changers_since_any_gate = 0
            if op == "click-until-not-screen":
                # This op clicks until `sig` is gone: it changes state and
                # lands on an unknown different screen, so any earlier screen
                # expectation no longer applies.  It also belongs to the
                # current input run, not to a bounding screen gate.
                last_screen_gate = None
                inputs_since_screen_gate = []
                if cur_run is not None:
                    cur_run["n_inputs"] += 1
                    cur_run["end_line"] = ln
                    cur_run["ops"].append(_input_desc(st))
            elif cur_run is not None and op in ("wait-not-screen", "wait-color",
                                                "wait-nonblack", "wait-stable"):
                # a weak gate after a blind input run does not assert the
                # next screen label; keep the run open across it.
                pass
            continue

        if op == "shot":
            shot_index += 1
            shot = {
                "index": shot_index,
                "name": a[0],
                "line": ln,
            }
            if last_screen_gate is None:
                shot["verdict"] = "UNGATED"
                shot["gate"] = None
                shot["expected_sigs"] = []
                shot["state_changers_since_gate"] = None
            else:
                g = last_screen_gate
                shot["gate"] = {
                    "line": g["line"], "op": g["op"], "sigs": g["sigs"],
                    "max_mad": g.get("max_mad"), "optional": g["optional"],
                }
                shot["expected_sigs"] = list(g["sigs"])
                shot["state_changers_since_gate"] = len(inputs_since_screen_gate)
                if inputs_since_screen_gate:
                    shot["verdict"] = "STALE"
                    shot["inputs_after_gate"] = list(inputs_since_screen_gate)
                elif g["optional"]:
                    shot["verdict"] = "SOFT"
                else:
                    shot["verdict"] = "VERIFIED"
            if last_any_gate is not None and last_any_gate["kind"] != "screen":
                shot["weak_gate"] = {"line": last_any_gate["line"],
                                     "op": last_any_gate["op"],
                                     "kind": last_any_gate["kind"],
                                     "optional": last_any_gate["optional"]}
            shots.append(shot)
            continue

        if op in STATE_CHANGER_OPS:
            self_gated = op in ("advance-until-screen", "click-until-screen",
                                "click-until-not-screen")
            desc = _input_desc(st)
            if self_gated:
                # It performs inputs and ends with a gate (close_run is
                # invoked above for screen gates); record it as an input
                # event before the gate arrives, but the gate resets state.
                # We handle by appending to current run *before* gate
                # processing would have closed it; since gate processing
                # ran above, account for it as the closing run instead.
                pass
            else:
                state_changers_since_screen_gate += 1
                state_changers_since_any_gate += 1
                inputs_since_screen_gate.append({"line": ln, "op": op, "desc": desc})
                if cur_run is None:
                    cur_run = {"start_line": ln, "end_line": ln, "n_inputs": 0, "ops": []}
                cur_run["n_inputs"] += 1
                cur_run["end_line"] = ln
                cur_run["ops"].append(desc)
        elif op in ("sleep", "focus", "hover", "move", "log"):
            pass
    close_run(None)

    # For optional-terminated commitment: also note a run whose next gate is
    # optional screen gate (already high_unbounded because not mandatory).
    # A run with a single input is not an "open loop" but if a blind STALE
    # shot follows it it's covered by the shot verdict.

    verdict_counts = {}
    for s in shots:
        verdict_counts[s["verdict"]] = verdict_counts.get(s["verdict"], 0) + 1
    issue_kinds = {}
    for it in issues:
        issue_kinds[it["kind"]] = issue_kinds.get(it["kind"], 0) + 1
    blind_shots = [s for s in shots if s["verdict"] in ("UNGATED", "STALE")]
    soft_shots = [s for s in shots if s["verdict"] == "SOFT"]
    nondisc = [g for g in gate_disc_rows if g["nondiscriminating"]]
    return {
        "schema": "p49.agent10.scenario_preflight.v1",
        "scenario": {
            "steps": len(steps),
            "comment_or_blank_lines": len(text.splitlines()) - len(steps),
            "total_lines": len(text.splitlines()),
            "launch_args": launch_args,
            "coords": list(coords) if coords else None,
            "fresh_launch": attach_line is None and launch_line is not None,
        },
        "issue_count": len(issues),
        "issues": issues,
        "issue_kinds": issue_kinds,
        "shots_total": len(shots),
        "verdict_counts": verdict_counts,
        "blind_shot_count": len(blind_shots),
        "blind_shots": [
            {"name": s["name"], "line": s["line"], "verdict": s["verdict"],
             "gate": s["gate"], "inputs_after_gate": s.get("inputs_after_gate", [])}
            for s in blind_shots
        ],
        "soft_shots": [
            {"name": s["name"], "line": s["line"], "gate": s["gate"]}
            for s in soft_shots
        ],
        "open_loop_runs_total": len(open_runs),
        "open_loop_high_risk_count": sum(1 for r in open_runs if r["risk"] == "high_unbounded"),
        "open_loop_runs": open_runs,
        "gates_checked_for_discrimination": len(gate_disc_rows),
        "nondiscriminating_gate_count": len(nondisc),
        "nondiscriminating_gates": nondisc,
        "gate_discrimination": gate_disc_rows,
        "shots": shots,
    }


# ---------------------------------------------------------------------------
# PNG decode + 16x9 luma grid (independent implementation)
# ---------------------------------------------------------------------------
def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def png_luma_grid(data: bytes, cols: int = GRID_COLS, rows: int = GRID_ROWS) -> dict:
    """Decode an 8-bit non-interlaced PNG (gray/RGB/gray+A/RGBA) and return
    width/height/color_type + 16x9 mean-luma grid computed as
    0.299R+0.587G+0.114B, cell bounds floor(c*W/cols), round() per cell."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos = 8
    ihdr = None
    idat = bytearray()
    seen_iend = False
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        crc = data[pos + 8 + length:pos + 12 + length]
        if len(body) != length or len(crc) != 4:
            raise ValueError(f"truncated PNG chunk {ctype!r}")
        if (zlib.crc32(ctype + body) & 0xFFFFFFFF) != struct.unpack(">I", crc)[0]:
            raise ValueError(f"bad CRC on PNG chunk {ctype!r}")
        if ctype == b"IHDR":
            w, h, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
            ihdr = (w, h, depth, color, comp, filt, interlace)
        elif ctype == b"IDAT":
            idat += body
        elif ctype == b"IEND":
            seen_iend = True
            break
        pos += 12 + length
    if ihdr is None or not seen_iend:
        raise ValueError("missing IHDR/IEND")
    w, h, depth, color, comp, filt, interlace = ihdr
    if comp != 0 or filt != 0 or interlace != 0:
        raise ValueError("unsupported PNG options")
    if depth != 8 or color not in (0, 2, 4, 6):
        raise ValueError(f"unsupported PNG depth={depth} color={color}")
    ch = {0: 1, 2:3, 4: 2, 6: 4}[color]
    stride = w * ch
    raw = zlib.decompress(bytes(idat))
    if len(raw) != h * (stride + 1):
        raise ValueError(f"bad IDAT size {len(raw)} != {h * (stride + 1)}")
    # Grid cell geometry
    x_bounds = [(c * w) // cols for c in range(cols + 1)]
    x_col = [0] * w
    for c in range(cols):
        for x in range(x_bounds[c], x_bounds[c + 1]):
            x_col[x] = c
    acc = [0.0] * (cols * rows)
    cnt = [0] * (cols * rows)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 0xFF
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ft == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ft == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 0xFF
        elif ft != 0:
            raise ValueError(f"bad PNG filter {ft}")
        prev = line
        r = (y * rows) // h
        base = r * cols
        if color == 2:  # RGB
            for x in range(w):
                i = x * 3
                lum = 0.299 * line[i] + 0.587 * line[i + 1] + 0.114 * line[i + 2]
                k = base + x_col[x]
                acc[k] += lum
                cnt[k] += 1
        elif color == 6:  # RGBA
            for x in range(w):
                i = x * 4
                lum = 0.299 * line[i] + 0.587 * line[i + 1] + 0.114 * line[i + 2]
                k = base + x_col[x]
                acc[k] += lum
                cnt[k] += 1
        elif color == 0:  # gray
            for x in range(w):
                lum = float(line[x])
                k = base + x_col[x]
                acc[k] += lum
                cnt[k] += 1
        elif color == 4:  # gray+A
            for x in range(w):
                lum = float(line[x * 2])
                k = base + x_col[x]
                acc[k] += lum
                cnt[k] += 1
    grid = [int(round(acc[i] / cnt[i])) if cnt[i] else 0 for i in range(cols * rows)]
    return {"width": w, "height": h, "color_type": color, "grid": grid}


# ---------------------------------------------------------------------------
# labels: scenario-derived per-shot screen audit of a bundle / raw run
# ---------------------------------------------------------------------------
def _find_screen_map_from_steps(steps: list[dict]) -> dict:
    """Map shot name -> expected sig list + gate context from scenario steps."""
    last_screen_gate = None
    inputs_since: list[dict] = []
    out = {}
    for st in steps:
        gate = _gate_from_step(st)
        if gate is not None:
            if gate["kind"] == "screen":
                last_screen_gate = gate
                inputs_since = []
            elif st["op"] == "click-until-not-screen":
                # closes an overlay and lands on an unknown screen
                last_screen_gate = None
                inputs_since = []
            continue
        if st["op"] == "shot":
            exp = list(last_screen_gate["sigs"]) if last_screen_gate else []
            if last_screen_gate is None:
                status = "UNGATED"
            elif inputs_since:
                status = "STALE"
            elif last_screen_gate["optional"]:
                status = "SOFT"
            else:
                status = "VERIFIED"
            out[st["args"][0]] = {
                "expected_sigs": exp,
                "gate": None if last_screen_gate is None else {
                    "line": last_screen_gate["line"], "op": last_screen_gate["op"],
                    "max_mad": last_screen_gate.get("max_mad"),
                    "optional": last_screen_gate["optional"],
                },
                "scenario_status": status,
                "inputs_after_gate": list(inputs_since),
                "line": st["line"],
            }
        elif st["op"] in STATE_CHANGER_OPS and st["op"] not in (
                "advance-until-screen", "click-until-screen",
                "click-until-not-screen"):
            inputs_since.append({"line": st["line"], "op": st["op"],
                                 "desc": _input_desc(st)})
    return out


def _load_screen_images(target: Path) -> tuple[list[dict], dict]:
    """Return ([{name, png_bytes, source}], meta) from a bundle or raw run."""
    images = []
    meta = {"input": str(target)}
    if (target / "manifest.json").is_file():
        meta["kind"] = "published_bundle"
        man = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        meta["manifest_schema"] = man.get("schema")
        meta["run"] = man.get("run")
        meta["partial"] = man.get("partial")
        names = set()
        for ent in man.get("screens", []):
            name = ent["name"]
            names.add(name)
            b64_path = target / (ent.get("stored_as") or f"{name}.png.b64")
            raw_text = b64_path.read_text(encoding="ascii")
            png = base64.b64decode("".join(raw_text.split()))
            images.append({"name": name, "png_bytes": png,
                           "source": b64_path.name,
                           "manifest_sha256": ent.get("sha256")})
        meta["omitted_screens"] = [o.get("name") for o in man.get("omitted_screens", [])]
    elif (target / "screens").is_dir():
        meta["kind"] = "raw_run"
        for p in sorted((target / "screens").glob("*.png")):
            images.append({"name": p.stem, "png_bytes": p.read_bytes(),
                           "source": p.name})
    else:
        raise SystemExit(f"not a bundle (manifest.json) or raw run (screens/): {target}")
    return images, meta


def audit_labels(target: Path, scenario_text: str, sigs: dict,
                 max_mad: float, verbose: bool = True,
                 duplicate_mad: float = 3.0) -> dict:
    steps, perrors = parse_scenario(scenario_text)
    expectation = _find_screen_map_from_steps(steps)
    images, meta = _load_screen_images(target)
    rows = []
    failures = []
    decoded_grids: list[tuple[str, list[int]]] = []
    for img in images:
        name = img["name"]
        exp = expectation.get(name)
        decoded = png_luma_grid(img["png_bytes"])
        grid = decoded["grid"]
        decoded_grids.append((name, grid))
        scored = sorted(((mad(grid, sigs[s]["grid"]), s) for s in sigs))
        nearest_mad, nearest = scored[0]
        second_mad, second = scored[1] if len(scored) > 1 else (None, None)
        row = {
            "name": name,
            "width": decoded["width"],
            "height": decoded["height"],
            "nearest_sig": nearest,
            "nearest_mad": round(nearest_mad, 3),
            "second_sig": second,
            "second_mad": round(second_mad, 3) if second_mad is not None else None,
            "nearest_margin": round(second_mad - nearest_mad, 3) if second_mad is not None else None,
        }
        if exp is None:
            row["expected_sigs"] = []
            row["scenario_status"] = "NOT_IN_SCENARIO"
            row["verdict"] = "NOT_IN_SCENARIO"
            failures.append({"name": name, "reason": "not_in_scenario",
                             "nearest_sig": nearest, "nearest_mad": round(nearest_mad, 3)})
        else:
            exp_sigs = exp["expected_sigs"]
            row["expected_sigs"] = exp_sigs
            row["gate"] = exp["gate"]
            row["scenario_status"] = exp["scenario_status"]
            if not exp_sigs:
                row["verdict"] = "NO_EXPECTED_SIG"
                row["expected_mad"] = None
                row["expected_pass"] = None
                failures.append({"name": name, "reason": "no_expected_sig",
                                 "scenario_status": exp["scenario_status"],
                                 "nearest_sig": nearest,
                                 "nearest_mad": round(nearest_mad, 3)})
            else:
                per = {s: round(mad(grid, sigs[s]["grid"]), 3) for s in exp_sigs
                       if s in sigs}
                missing = [s for s in exp_sigs if s not in sigs]
                best_mad = min(per.values()) if per else None
                matched = [s for s, m in per.items() if m <= max_mad]
                row["expected_mads"] = per
                row["expected_mad"] = best_mad
                row["expected_pass"] = bool(best_mad is not None and best_mad <= max_mad)
                row["missing_sigs"] = missing
                row["expected_matched"] = matched
                # Nearest-sig confusion: a different screen signature is
                # closer to the frame than the expected signature(s).
                if nearest not in exp_sigs and nearest_mad + 0.5 < (best_mad if best_mad is not None else 1e9):
                    row["nearest_conflict"] = True
                else:
                    row["nearest_conflict"] = False
                if row["expected_pass"] and not row["nearest_conflict"]:
                    row["verdict"] = "PASS"
                elif row["expected_pass"] and row["nearest_conflict"]:
                    row["verdict"] = "PASS_NEAREST_CONFLICT"
                else:
                    row["verdict"] = "FAIL"
                    failures.append({
                        "name": name, "reason": "label_mismatch",
                        "expected_sigs": exp_sigs, "expected_mads": per,
                        "nearest_sig": nearest,
                        "nearest_mad": round(nearest_mad, 3),
                        "scenario_status": exp["scenario_status"],
                    })
        rows.append(row)
        if verbose:
            ev = row.get("expected_mad")
            print(f"{name:36s} {row['verdict']:22s} nearest={row['nearest_sig']:<24s} "
                  f"mad={row['nearest_mad']:6.2f} expected={row.get('expected_sigs')} "
                  f"exp_mad={ev} scen={row.get('scenario_status')}")
    # shots declared in scenario but absent from images (e.g. partial bundle)
    image_names = {i["name"] for i in images}
    scenario_shots = list(expectation.keys())
    missing_images = [s for s in scenario_shots if s not in image_names]
    by_verdict = {}
    for r in rows:
        by_verdict[r["verdict"]] = by_verdict.get(r["verdict"], 0) + 1
    scenario_status_counts = {}
    for r in rows:
        st = r.get("scenario_status", "NOT_IN_SCENARIO")
        scenario_status_counts[st] = scenario_status_counts.get(st, 0) + 1
    failure_nearest = {}
    for r in rows:
        if r["verdict"] in ("FAIL", "NOT_IN_SCENARIO"):
            failure_nearest[r["nearest_sig"]] = failure_nearest.get(r["nearest_sig"], 0) + 1
    # Near-duplicate screenshots: distinct shot names whose 16x9 luma grids
    # are nearly identical = stuck-screen signal independent of labels.
    dup_pairs = []
    for i in range(len(decoded_grids)):
        na, ga = decoded_grids[i]
        for j in range(i + 1, len(decoded_grids)):
            nb, gb = decoded_grids[j]
            d = mad(ga, gb)
            if d <= duplicate_mad:
                dup_pairs.append({"a": na, "b": nb, "mad": round(d, 3)})
    dup_pairs.sort(key=lambda x: x["mad"])
    return {
        "schema": "p49.agent10.label_audit.v1",
        "target": str(target),
        "meta": meta,
        "sigs_count": len(sigs),
        "max_mad": max_mad,
        "scenario_parse_errors": perrors,
        "screens_total": len(rows),
        "passed": sum(1 for r in rows if r["verdict"].startswith("PASS")),
        "failed": sum(1 for r in rows if r["verdict"] in ("FAIL", "NOT_IN_SCENARIO")),
        "no_expected_sig": sum(1 for r in rows if r["verdict"] == "NO_EXPECTED_SIG"),
        "nearest_conflict_count": sum(1 for r in rows if r.get("nearest_conflict")),
        "verdict_counts": by_verdict,
        "scenario_status_counts": scenario_status_counts,
        "failure_nearest_sig_counts": failure_nearest,
        "duplicate_mad": duplicate_mad,
        "duplicate_screen_pair_count": len(dup_pairs),
        "duplicate_screen_pairs": dup_pairs,
        "scenario_shots_missing_images": missing_images,
        "failures": failures,
        "screens": rows,
    }


# ---------------------------------------------------------------------------
# sig-match: nearest signatures for a directory of reference PNGs
# ---------------------------------------------------------------------------
def audit_png_dir(png_dir: Path, sigs: dict, recursive: bool = False) -> dict:
    paths = sorted(png_dir.rglob("*.png") if recursive else png_dir.glob("*.png"))
    rows = []
    for p in paths:
        try:
            dec = png_luma_grid(p.read_bytes())
        except Exception as exc:  # noqa: BLE001 - report per-file decode errors
            rows.append({"file": str(p.name), "error": str(exc)})
            continue
        scored = sorted((mad(dec["grid"], sigs[s]["grid"]), s) for s in sigs)
        rows.append({
            "file": str(p.name),
            "width": dec["width"],
            "height": dec["height"],
            "top3": [{"sig": s, "mad": round(m, 3)} for m, s in scored[:3]],
        })
    matched = [r for r in rows if "top3" in r]
    return {
        "schema": "p49.agent10.sig_match.v1",
        "png_dir": str(png_dir),
        "sigs_count": len(sigs),
        "png_count": len(rows),
        "decoded": len(matched),
        "results": rows,
    }


def cmd_sig_match(args) -> int:
    sigs = load_sigs(Path(args.sigs))
    rep = audit_png_dir(Path(args.dir), sigs, recursive=args.recursive)
    print(f"[sig-match] {rep['png_dir']}: "
          f"{rep['decoded']}/{rep['png_count']} PNGs decoded against {rep['sigs_count']} sigs")
    for r in rep["results"]:
        if "top3" in r:
            t = r["top3"]
            print(f"  {r['file']:<36s} nearest={t[0]['sig']:<24s} {t[0]['mad']:6.2f}  "
                  f"2nd={t[1]['sig']:<22s} {t[1]['mad']:6.2f}  margin={t[1]['mad'] - t[0]['mad']:6.2f}")
        else:
            print(f"  {r['file']:<36s} ERROR {r['error']}")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"[sig-match] wrote {args.json}")
    return 0 if rep["decoded"] == rep["png_count"] else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def cmd_signatures(args) -> int:
    sigs = load_sigs(Path(args.sigs))
    rep = audit_signatures(sigs, args.ambiguity_mad)
    rep["sigs_dir"] = str(Path(args.sigs))
    print(f"[signatures] {rep['sig_count']} sigs; pairwise MAD min={rep['pairwise']['min']} "
          f"median={rep['pairwise']['median']} max={rep['pairwise']['max']}; "
          f"ambiguous(<{args.ambiguity_mad})={rep['ambiguous_pair_count']} "
          f"identical={len(rep['identical_pairs'])}")
    for p in rep["ambiguous_pairs"]:
        print(f"  AMBIGUOUS {p['a']} ~ {p['b']} MAD={p['mad']}")
    closest = sorted(rep["nearest_neighbors"].items(),
                     key=lambda kv: kv[1]["nearest_mad"])[:8]
    print("  closest sig pairs (nearest_neighbor MAD):")
    for name, nb in closest:
        print(f"    {name:<26s} -> {nb['nearest']:<26s} {nb['nearest_mad']:6.2f} "
              f"(2nd {nb['second']} {nb['second_mad']}, margin {nb['margin']})")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"[signatures] wrote {args.json}")
    return 1 if (rep["ambiguous_pair_count"] and args.fail_on_ambiguous) else 0


def cmd_scenario(args) -> int:
    dsl_bytes = Path(args.dsl).read_bytes()
    text = dsl_bytes.decode("utf-8")
    sigs = None
    if args.sigs:
        sigs = load_sigs(Path(args.sigs))
    rep = preflight_scenario(text, sigs)
    rep["dsl"] = str(Path(args.dsl))
    rep["dsl_bytes"] = len(dsl_bytes)
    rep["dsl_sha256"] = hashlib.sha256(dsl_bytes).hexdigest()
    rep["sigs_used"] = None if sigs is None else len(sigs)
    sc = rep["scenario"]
    print(f"[scenario] {args.dsl}: {sc['steps']} steps / {rep['shots_total']} shots; "
          f"verdicts={rep['verdict_counts']}; issues={rep['issue_count']} "
          f"{rep['issue_kinds']}; open_loop_runs={rep['open_loop_runs_total']} "
          f"(high_risk={rep['open_loop_high_risk_count']}); "
          f"nondiscriminating_gates={rep['nondiscriminating_gate_count']}"
          f"/{rep['gates_checked_for_discrimination']}")
    if rep["nondiscriminating_gates"] and args.verbose:
        print("  non-discriminating screen gates (threshold >= MAD to another sig):")
        for g in rep["nondiscriminating_gates"]:
            print(f"    L{g['line']:<4d} {g['op']} {','.join(g['sigs'])} "
                  f"max_mad={g['max_mad']} confusable={g['confusable_sig']} "
                  f"(MAD {g['confusable_mad']}){' optional' if g['optional'] else ''}")
    if rep["blind_shots"]:
        print("  blind/stale shots:")
        for s in rep["blind_shots"]:
            g = s["gate"]
            gt = "none" if not g else f"{g['op']}@{g['line']}:{','.join(g['sigs'])}"
            print(f"    L{s['line']:<4d} {s['name']:<34s} {s['verdict']:<6s} last_gate={gt} "
                  f"inputs_after={len(s.get('inputs_after_gate', []))}")
    if rep["issues"]:
        print("  issues:")
        for it in rep["issues"][:30]:
            print(f"    {it}")
        if len(rep["issues"]) > 30:
            print(f"    ... {len(rep['issues']) - 30} more")
    if rep["open_loop_runs_total"] and args.verbose:
        print("  open-loop input runs (>=2 state-changing inputs with no screen gate between):")
        for r in rep["open_loop_runs"]:
            ng = r["next_gate"]
            ngt = "none" if not ng else f"{ng['op']}@{ng['line']}:{','.join(ng['sigs'] or [])}{' optional' if ng['optional'] else ''}"
            print(f"    L{r['start_line']}-L{r['end_line']} n={r['n_inputs']} "
                  f"[{'; '.join(r['ops'][:6])}{'...' if len(r['ops']) > 6 else ''}] "
                  f"next_gate={ngt} risk={r['risk']}")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"[scenario] wrote {args.json}")
    hard_fail = rep["issue_count"] > 0
    if args.fail_on_blind and (rep["blind_shot_count"] or rep["open_loop_high_risk_count"]):
        hard_fail = True
    if args.fail_on_soft and rep["verdict_counts"].get("SOFT"):
        hard_fail = True
    if args.fail_on_gate_ambiguity and rep["nondiscriminating_gate_count"]:
        hard_fail = True
    return 1 if hard_fail else 0


def cmd_labels(args) -> int:
    target = Path(args.target)
    sigs = load_sigs(Path(args.sigs))
    scenario_path = Path(args.scenario) if args.scenario else target / "scenario.dsl"
    if not scenario_path.is_file():
        raise SystemExit(f"scenario not found: {scenario_path}")
    scenario_bytes = scenario_path.read_bytes()
    text = scenario_bytes.decode("utf-8")
    rep = audit_labels(target, text, sigs, args.max_mad, verbose=not args.quiet,
                       duplicate_mad=args.duplicate_mad)
    rep["scenario"] = str(scenario_path)
    rep["scenario_sha256"] = hashlib.sha256(scenario_bytes).hexdigest()
    print(f"[labels] {target}: {rep['passed']}/{rep['screens_total']} pass, "
          f"failed={rep['failed']}, no_expected_sig={rep['no_expected_sig']}, "
          f"nearest_conflicts={rep['nearest_conflict_count']}; "
          f"scenario_status={rep['scenario_status_counts']}")
    if rep["failures"]:
        print("  failures:")
        for f in rep["failures"]:
            print(f"    {f['name']}: {f['reason']} nearest={f.get('nearest_sig')}"
                  f"({f.get('nearest_mad')}) expected={f.get('expected_sigs')} "
                  f"scen={f.get('scenario_status')}")
    if rep["scenario_shots_missing_images"]:
        print(f"  scenario shots absent from images ({len(rep['scenario_shots_missing_images'])}): "
              f"{', '.join(rep['scenario_shots_missing_images'][:12])}"
              f"{'...' if len(rep['scenario_shots_missing_images']) > 12 else ''}")
    if rep["failure_nearest_sig_counts"]:
        print(f"  failed-shot nearest-sig histogram (stuck-screen signal): "
              f"{rep['failure_nearest_sig_counts']}")
    if rep["duplicate_screen_pair_count"]:
        print(f"  near-duplicate screen pairs (16x9 grid MAD <= {rep['duplicate_mad']}): "
              f"{rep['duplicate_screen_pair_count']}")
        for d in rep["duplicate_screen_pairs"][:12]:
            print(f"    {d['a']} ~ {d['b']} MAD={d['mad']}")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"[labels] wrote {args.json}")
    fail = rep["failed"] > 0
    if args.fail_ungated and rep["no_expected_sig"]:
        fail = True
    return 1 if fail else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="p49 helper (agent-10): static scenario/signature preflight and label audit")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("signatures", help="pairwise signature separability audit")
    s.add_argument("--sigs", required=True)
    s.add_argument("--ambiguity-mad", type=float, default=6.0)
    s.add_argument("--json")
    s.add_argument("--fail-on-ambiguous", action="store_true")
    s.set_defaults(func=cmd_signatures)

    s = sub.add_parser("scenario", help="static DSL preflight (blind/stale shots, open-loop inputs)")
    s.add_argument("dsl")
    s.add_argument("--sigs", help="signature directory for missing-sig validation")
    s.add_argument("--json")
    s.add_argument("--verbose", action="store_true")
    s.add_argument("--fail-on-blind", action="store_true",
                   help="exit 1 if any UNGATED/STALE shot or high-risk open-loop run")
    s.add_argument("--fail-on-soft", action="store_true",
                   help="exit 1 if any shot is covered only by an optional gate")
    s.add_argument("--fail-on-gate-ambiguity", action="store_true",
                   help="exit 1 if any screen gate threshold >= MAD to another sig")
    s.set_defaults(func=cmd_scenario)

    s = sub.add_parser("sig-match", help="nearest signatures for a directory of reference PNGs")
    s.add_argument("dir")
    s.add_argument("--sigs", required=True)
    s.add_argument("--recursive", action="store_true")
    s.add_argument("--json")
    s.set_defaults(func=cmd_sig_match)

    s = sub.add_parser("labels", help="audit screenshots against scenario-derived expected sigs")
    s.add_argument("target", help="published bundle dir or raw run dir")
    s.add_argument("--scenario", help="scenario .dsl (default: <target>/scenario.dsl)")
    s.add_argument("--sigs", required=True)
    s.add_argument("--max-mad", type=float, default=8.0)
    s.add_argument("--duplicate-mad", type=float, default=3.0,
                   help="threshold for reporting near-duplicate screen pairs")
    s.add_argument("--json")
    s.add_argument("--quiet", action="store_true")
    s.add_argument("--fail-ungated", action="store_true",
                   help="exit 1 if any shot has no scenario screen expectation")
    s.set_defaults(func=cmd_labels)

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
