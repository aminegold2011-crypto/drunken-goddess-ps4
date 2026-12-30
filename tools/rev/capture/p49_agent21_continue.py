#!/usr/bin/env python3
"""agent-21 p49 continuation helper for the live a21 interactive capture session.

After ``p49_agent21_replay.py`` aborted at ``fam_intro_walk`` because the WARP
timing had already dismissed the Fam Soule dialogue, this helper re-attaches to
the *same* still-running interactive agent (same out/ctl dirs, same trace.jsonl
and driver_state.json) and completes the manual-calibration pieces of the bar
tutorial transition:

  1. ``record-tutorial``: record the framed tutorial drink-event cut-in stage
     (``tutorial_drink_event``) from an already captured probe.
  2. ``skip-dialog``: click Skip on the cut-in and wait for the
     "Skip the event scenes?" confirm dialog (matches 021_after_skip_story.png).
  3. ``skip-yes``: click YES and wait for the transition to the bar tutorial
     choice screen.

After these stages are recorded, re-running the state-checked driver with
``--skip-boot`` resumes the normal flow (stage_tutorial_flow sees
tutorial_drink_event/event_skip_dialog/event_skip_yes done, then refuses the
drink, advances the dialogue and waits for bar_round_idle 057, then runs
stage_bar_flow and stage_drink_flow).

All stage records, probes, clicks and state updates go through
``p49_agent21_replay.Driver`` so the evidence stays in the same trace.jsonl /
driver_state.json as the rest of the run.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import p49_agent21_replay as R  # noqa: E402

DEFAULT_OUT = r"C:\dgps4-cache\p49_a21_replay\out"
DEFAULT_CTL = r"C:\dgps4-cache\p49_a21_replay\ctl"
DEFAULT_REFS = r"C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\shots"
DEFAULT_GOLDEN = r"C:\dgps4-cache\p49_tools\p02\analysis\rev\captures\golden_manifest.json"


def make_driver(a) -> R.Driver:
    return R.Driver(Path(a.out).resolve(), Path(a.ctl).resolve(),
                    Path(a.refs).resolve(), Path(a.golden).resolve())


def cmd_record_tutorial(a) -> int:
    drv = make_driver(a)
    if drv.done("tutorial_drink_event"):
        print("tutorial_drink_event already recorded")
        return 0
    rel = a.file.replace("\\", "/")
    path = drv.out / rel
    if not path.exists():
        raise SystemExit(f"missing probe file: {path}")
    cl = drv.classify_file(path)
    shot = {"seq": a.seq, "file": rel, "tag": path.stem, "bytes": path.stat().st_size,
            "sha256": R.sha256_file(path), "nearest": cl["nearest"], "score": cl["score"]}
    note = (a.note or "Framed bar tutorial drink-event cut-in: Fam laughing, "
            "'Huh? Wait, wait, wait. That's weird. That's so, so weird.', Skip button; "
            "closest golden 043_event_drink_a (animated cut-in frame, border identical)")
    drv.complete_stage("tutorial_drink_event", None, shot, cl["score"], "newgame_intro",
                       "bar_tutorial_drink_event", note, None,
                       extras={"nearest_ref": cl["nearest"]})
    return 0


def cmd_skip_dialog(a) -> int:
    drv = make_driver(a)
    if drv.done("event_skip_dialog"):
        print("event_skip_dialog already recorded")
        return 0
    info = None
    for attempt in range(1, 4):
        drv.ev("skip_click", attempt=attempt, x=815, y=441)
        drv.click(815, 441, 1800)
        info = drv.wait_match(R.REF_STORY_SKIPPED, timeout_s=float(a.timeout),
                              interval_s=1.8, threshold=0.10,
                              tag_prefix=f"cont_skip_dialog_{attempt}",
                              state="event_skip_confirm_dialog")
        if info is not None:
            break
    if info is None:
        diag = drv.snapshot_probe("cont_skip_dialog_FAILED", classify=True,
                                  state="event_skip_confirm_dialog_FAILED",
                                  note="expected 021_after_skip_story.png after Skip click")
        raise SystemExit(f"skip confirm dialog did not appear (nearest={diag['nearest']} {diag['score']})")
    drv.complete_stage("event_skip_dialog", R.REF_STORY_SKIPPED, info, info["score"],
                       "newgame_intro", "event_skip_confirm_dialog",
                       "Skip pressed on the bar tutorial drink-event cut-in -> "
                       "'Skip the event scenes?' YES/NO confirm dialog", True)
    return 0


def cmd_skip_yes(a) -> int:
    drv = make_driver(a)
    if drv.done("event_skip_yes"):
        print("event_skip_yes already recorded")
        return 0
    drv.marker("event_skip_confirmed", "clicking YES (479,300) on 'Skip the event scenes?'")
    drv.click(479, 300, 3000)
    # p02 golden trace: YES -> ~10 s transition (luma 27.7 then 49.2 = choice hands screen).
    # WARP on a21 can be slower; poll a few frames and record the settled frame.
    time.sleep(float(a.first_wait))
    first = drv.snapshot_probe("cont_skip_yes", classify=True, state="event_skip_confirmed",
                               note="after YES (479,300): event scenes skipped, transition frame")
    time.sleep(float(a.settle_wait))
    settled = drv.snapshot_probe("cont_skip_yes_settled", classify=True,
                                 state="event_skip_confirmed",
                                 note="settled frame after YES: bar tutorial drink choice screen")
    drv.complete_stage("event_skip_yes", None, settled, settled["score"], "newgame_intro",
                       "event_skip_confirmed",
                       "clicked YES (479,300): event scenes skipped, transition to the "
                       "bar tutorial drink choice screen (I refuse / Okay hands)",
                       None, extras={"transition_probe": first["file"],
                                     "settled_probe": settled["file"],
                                     "nearest_ref": settled["nearest"]})
    return 0


def cmd_record_stage(a) -> int:
    drv = make_driver(a)
    if drv.done(a.stage):
        print(f"{a.stage} already recorded")
        return 0
    rel = a.file.replace("\\", "/")
    path = drv.out / rel
    if not path.exists():
        raise SystemExit(f"missing probe file: {path}")
    cl = drv.classify_file(path)
    score = cl["score"]
    match = None
    extras = {"nearest_ref": cl["nearest"]}
    if a.ref:
        ref_path = Path(a.refs).resolve() / a.ref
        if not ref_path.exists():
            raise SystemExit(f"missing golden ref: {ref_path}")
        sig = R.png_block_sig(path)
        ref_sig = R.png_block_sig(ref_path)
        score = round(R.sig_diff(sig, ref_sig), 4)
        match = bool(score <= a.threshold)
        extras["threshold_override"] = a.threshold
        extras["threshold_reason"] = a.reason
    shot = {"seq": a.seq, "file": rel, "tag": path.stem, "bytes": path.stat().st_size,
            "sha256": R.sha256_file(path), "nearest": cl["nearest"], "score": score}
    drv.complete_stage(a.stage, a.ref, shot, score, a.segment, a.state, a.note, match,
                       extras=extras)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent-21 p49 continuation helper")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--ctl", default=DEFAULT_CTL)
    ap.add_argument("--refs", default=DEFAULT_REFS)
    ap.add_argument("--golden", default=DEFAULT_GOLDEN)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("record-tutorial")
    p1.add_argument("--seq", type=int, required=True)
    p1.add_argument("--file", required=True, help="path relative to --out, e.g. shots/040_...png")
    p1.add_argument("--note", default="")
    p1.set_defaults(func=cmd_record_tutorial)

    p2 = sub.add_parser("skip-dialog")
    p2.add_argument("--timeout", type=float, default=25.0)
    p2.set_defaults(func=cmd_skip_dialog)

    p3 = sub.add_parser("skip-yes")
    p3.add_argument("--first-wait", type=float, default=8.0)
    p3.add_argument("--settle-wait", type=float, default=12.0)
    p3.set_defaults(func=cmd_skip_yes)

    p4 = sub.add_parser("record-stage", help="record a stage from an already captured probe file")
    p4.add_argument("--stage", required=True)
    p4.add_argument("--seq", type=int, required=True)
    p4.add_argument("--file", required=True)
    p4.add_argument("--segment", required=True)
    p4.add_argument("--state", required=True)
    p4.add_argument("--note", default="")
    p4.add_argument("--ref", default="", help="golden ref filename under --refs (optional)")
    p4.add_argument("--threshold", type=float, default=R.DEFAULT_THRESHOLD)
    p4.add_argument("--reason", default="", help="why a threshold override is justified")
    p4.set_defaults(func=cmd_record_stage)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    raise SystemExit(main())
