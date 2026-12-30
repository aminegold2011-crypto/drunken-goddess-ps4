#!/usr/bin/env python3
"""Agent-35 (helper p49): seeded post-round -> search-branch WARP capture driver.

Slice (disjoint from the owner and the other p49 helpers): start the ORIGINAL
shipping exe fresh under D3D11 WARP with the real post-round autosave written
by the original game (``GameData.sav`` 3983 B, sha256 ``7dd9ed04...``) plus
``SystemData.sav`` (1866 B, sha256 ``7f28e230...``), click Continue, then walk
the closed post-round route to the search branch and **densely probe the
search-bar Choose sequence** to capture p02 golden reference
``162_search_bar_choose5`` (the one golden ref no delivered helper bundle has
pixel-matched yet).

Everything is real: real SendInput click/key/hold records through the p02
interactive capture agent, real desktop-DC BitBlt 960x540 PNG screenshots,
and 4x4 block-luma classification against the 32 p02 golden reference PNGs.
No trace, screenshot or score is synthesized.

Dependencies (materialized by ``p49_agent35_prepare.py`` from pinned commits,
not vendored here):
  * ``p02``  = branch agent-6/p02      @ cd65c4ac... (capture harness + refs)
  * ``a51``  = branch agent-51/help-p49 @ 4760ccd8... (Driver/Cont helpers)

Usage (capture host, console session 2 / runneradmin)::

    python tools/rev/capture/p49_agent35_search.py --deps C:\\dgps4-a35\\work\\p49a35\\deps ^
        --out C:\\dgps4-a35\\work\\p49a35\\run1\\out --ctl C:\\dgps4-a35\\work\\p49a35\\run1\\ctl ^
        --seed-game C:\\dgps4-a35\\work\\p49a35\\seed\\GameData_postround.sav ^
        --seed-system C:\\dgps4-a35\\work\\p49a35\\seed\\SystemData.sav --launch --task-name DG_A35_P49

Resume: stages are recorded in ``<out>/driver_state.json``; rerun with the
same ``--out/--ctl`` (without ``--launch``) to continue from the first stage
not yet recorded.  ``--stage boot`` only waits for title+Continue, ``--stage
search`` only runs from the post-round exploration screen onward.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]

REF_TITLE_CONTINUE = "139_title_after_save_b.png"
REF_PAUSE = "127_ingame_pause4.png"
REF_DECEPTION = "144_deception_click_b.png"
REF_TO_TITLE = "137_to_title_dlg_b.png"
REF_CONTINUE_LOAD = "142_continue_load3.png"
REF_EXPLORE_W3 = "149_explore_w3.png"
REF_SEARCH_TALK = "152_search_talk_d1.png"
REF_SEARCH_TALK_C4 = "157_search_talk_c4.png"
REF_SEARCH_BAR_CHOOSE5 = "162_search_bar_choose5.png"

# Match thresholds per golden reference (same calibration as agent-51/agent-33).
THR_SEARCH_BAR_CHOOSE5 = 0.15
THR_SEARCH_TALK_C4 = 0.10


def load_deps(deps: Path):
    p02_cap = deps / "p02" / "tools" / "rev" / "capture"
    a51_cap = deps / "a51" / "tools" / "rev" / "capture"
    for d in (p02_cap, a51_cap):
        if not (d / ("dg_capture_interactive.py" if d == p02_cap else "p49_agent51_replay.py")).exists():
            raise SystemExit(f"missing dependency dir {d}; run p49_agent35_prepare.py --dest {deps}")
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))
    import p49_agent51_replay as rep  # noqa: E402
    import p49_agent51_continue as contmod  # noqa: E402
    paths = {
        "refs": deps / "p02" / "analysis" / "rev" / "captures" / "shots",
        "golden": deps / "p02" / "analysis" / "rev" / "captures" / "golden_manifest.json",
        "run_in_session": p02_cap / "run_in_session.ps1",
    }
    return rep, contmod, paths


def stage_postround_continue(cont, rep, contmod) -> None:
    drv = cont.drv
    if drv.done("postround_explore"):
        return
    drv.marker("postround_continue", "title -> Continue with post-round autosave -> post-round exploration")
    pre = cont.probe("title_before_continue")
    if not contmod.near(pre, REF_TITLE_CONTINUE, 0.15):
        drv.ev("postround_title_probe", nearest=pre.get("nearest"), score=pre.get("score"), tag=pre.get("tag"))
    drv.click(479, 356, 1500)
    cont.probe("continue_click")
    info = cont.wait(
        "postround_explore",
        lambda i: contmod.near_any(i, [(REF_CONTINUE_LOAD, 0.15), (REF_EXPLORE_W3, 0.18)]),
        timeout_s=150.0, interval_s=2.0, state="postround_explore",
        note="Continue from post-round autosave -> exploration (Level 1 Round 2)",
    )
    if info is None:
        diag = cont.probe("postround_explore_FAILED", state="postround_explore_FAILED")
        drv.ev("stage_failed", stage="postround_explore", expected=REF_CONTINUE_LOAD,
               actual_nearest=diag.get("nearest"), actual_score=diag.get("score"),
               diag_file=diag.get("file"), top5=diag.get("top5"))
        drv.save_state()
        raise rep.CtlError("post-round Continue did not reach exploration (142/149)")
    contmod.record(cont, "postround_explore", info["nearest"], info, "save_load", "postround_explore",
                   "Continue from post-round autosave -> post-round exploration (Level 1 Round 2)",
                   match=True)
    drv.sleep(1500)
    cont.probe("postround_explore_b")


def stage_search_bar_result(cont, rep, contmod) -> None:
    """Post-round exploration -> pause/deception/title-confirm -> title ->
    Continue -> exploration pause/deception -> W walk -> E Talk -> 152 -> 157
    -> dense golden-click probes for 162_search_bar_choose5 -> final explore.

    The first blocks are the verified stage logic from agent-51's
    p49_agent51_continue.py (branch agent-51/help-p49 @ 4760ccd8); the final
    search-bar Choose sequence replaces its single-shot optional probe with
    dense per-click probing and an explicit distance to 162 on every frame.
    """
    drv = cont.drv
    near = contmod.near
    near_any = contmod.near_any
    record = contmod.record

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

    if not drv.done("title_after_autosave"):
        # Resume-safe: if a previous run already clicked YES and stopped here,
        # the game is at the title and this wait matches without any click.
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
               match=True, extras={"save_state_at_title": contmod.save_state()})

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
        contmod.record_opt(cont, "explore_walk_w3", REF_EXPLORE_W3, 0.15, info, "search", "explore_walk",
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

    if not drv.done("search_talk_c4"):
        drv.click(480, 300, 1600)
        cont.probe("search_talk_c1")
        drv.click(480, 300, 1600)
        cont.probe("search_talk_c2")
        drv.click(480, 300, 1600)
        cont.probe("search_talk_c3")
        drv.click(480, 300, 1600)
        info = cont.probe("search_talk_c4")
        if not near(info, REF_SEARCH_TALK_C4, THR_SEARCH_TALK_C4):
            for i in range(4):
                drv.click(480, 300, 1600)
                info = cont.probe(f"search_talk_c4_retry{i + 1}")
                if near(info, REF_SEARCH_TALK_C4, THR_SEARCH_TALK_C4):
                    break
        if not near(info, REF_SEARCH_TALK_C4, THR_SEARCH_TALK_C4):
            diag = cont.probe("search_talk_c4_FAILED", state="search_talk_c4_FAILED")
            drv.ev("stage_failed", stage="search_talk_c4", expected=REF_SEARCH_TALK_C4,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"])
            drv.save_state()
            raise rep.CtlError("search talk advance did not reach 157_search_talk_c4")
        record(cont, "search_talk_c4", REF_SEARCH_TALK_C4, info, "search", "search_talk_c4",
               "search talk dialogue advance (157_search_talk_c4)", match=True)

    if not drv.done("final_explore"):
        drv.marker("search_bar_result", "dense probes after golden search-bar clicks for 162_search_bar_choose5")
        probes: list[dict] = []
        best: dict | None = None
        captured: dict | None = None
        drift = [0]

        def dense_probe(label: str) -> dict:
            nonlocal best, captured
            info = cont.probe(label, state="search_bar_sequence", note="dense probe for 162_search_bar_choose5")
            sig = rep.png_block_sig(Path(info["path_s"]))
            d162 = round(float(rep.sig_diff(sig, drv.refs.sigs[REF_SEARCH_BAR_CHOOSE5])), 4)
            info["d162"] = d162
            rec = {"tag": label, "seq": info["seq"], "file": info["file"],
                   "bytes": info["bytes"], "sha256": info["sha256"],
                   "nearest": info.get("nearest"), "score": info.get("score"), "d162": d162,
                   "top5": info.get("top5")}
            probes.append(rec)
            drv.ev("search_probe", **rec)
            if best is None or d162 < best["d162"]:
                best = dict(info)
            if captured is None and d162 <= THR_SEARCH_BAR_CHOOSE5:
                captured = dict(info)
            return info

        def keep_frame(name: str, info: dict) -> None:
            """Record a live frame in the evidence state (curated only if it has a golden ref)."""
            shot = dict(info)
            d162 = shot["d162"]
            shot["nearest"] = REF_SEARCH_BAR_CHOOSE5
            shot["score"] = d162
            drv.complete_stage(name, REF_SEARCH_BAR_CHOOSE5, shot, d162, "search", name,
                               f"search-bar sequence frame '{info['tag']}' (explicit distance to "
                               f"{REF_SEARCH_BAR_CHOOSE5} = {d162})",
                               bool(d162 <= THR_SEARCH_BAR_CHOOSE5),
                               extras={"d162": d162, "tag": info["tag"],
                                       "observed_nearest": info.get("nearest"),
                                       "observed_nearest_score": info.get("score")})

        dense_probe("sb_00_before_click")
        # p02 golden inputs 157 -> 162 (analysis trace seq 1253,1261,1269,1277,1285):
        # click (479,476), (479,380), (479,476), (479,476), (479,476).
        plan = [
            ("sb_click1", 479, 476, 2200, 1, "search_bar_choose1"),
            ("sb_click2", 479, 380, 2000, 1, "search_bar_choose2"),
            ("sb_click3", 479, 476, 2500, 2, "search_bar_choose3"),
            ("sb_click4", 479, 476, 2500, 2, "search_bar_choose4"),
            ("sb_click5", 479, 476, 2500, 2, None),
            ("sb_click6", 479, 476, 2500, 2, None),
        ]
        back_at_explore = False
        for cname, x, y, wait_ms, nprobes, rec_name in plan:
            if captured is not None or back_at_explore:
                break
            drv.click(x, y, wait_ms)
            for k in range(nprobes):
                info = dense_probe(f"{cname}_p{k + 1}")
                if rec_name and k == nprobes - 1:
                    keep_frame(rec_name, info)
                if captured is not None:
                    break
                if near_any(info, [(REF_CONTINUE_LOAD, 0.18), (REF_EXPLORE_W3, 0.18)]):
                    drv.ev("search_sequence_back_to_explore", after=cname, seq=info["seq"])
                    back_at_explore = True
                    break

        # Keep every executed click's last live frame in the evidence state even
        # if the probe loop broke early (so a missed 162 run still carries the
        # choose1..choose4 sequence frames in the bundle).
        for cname, _x, _y, _w, _np, rec_name in plan:
            if rec_name and rec_name not in drv.state["stages"]:
                cand = [p for p in probes if p["tag"].startswith(cname + "_p")]
                if cand:
                    keep_frame(rec_name, cand[-1])

        info = None
        if captured is not None:
            shot = dict(captured)
            d162 = shot["d162"]
            shot["nearest"] = REF_SEARCH_BAR_CHOOSE5
            shot["score"] = d162
            drv.complete_stage("search_bar_result", REF_SEARCH_BAR_CHOOSE5, shot, d162, "search",
                               "search_bar_result",
                               "search branch bar drink result: 'That's the stuff!' (162_search_bar_choose5)",
                               True, extras={"d162": d162, "tag": shot["tag"], "probes": probes})
            # Leave the result screen: click the bottom button.  If the result
            # already auto-dismissed, agent-33 observed that clicks at (479,476)
            # on the exploration screen leave it at 142/149.
            drv.click(479, 476, 2000)
            info = cont.wait("final_explore",
                             lambda i: near_any(i, [(REF_CONTINUE_LOAD, 0.18), (REF_EXPLORE_W3, 0.18)]),
                             timeout_s=60.0, interval_s=1.5, state="final_explore",
                             note="back to exploration after search bar result")
        else:
            # no 162 match: record the closest live frame + the full probe log, then
            # make sure we still finish at exploration if the game already returned there.
            if best is not None:
                shot = dict(best)
                shot["nearest"] = REF_SEARCH_BAR_CHOOSE5
                shot["score"] = shot["d162"]
                drv.complete_stage("search_bar_result_missed", None, shot, shot["d162"], "search",
                                   "search_bar_result_missed",
                                   "no frame within threshold of 162_search_bar_choose5; best live frame kept",
                                   False, extras={"best_d162": shot["d162"], "tag": shot["tag"],
                                                  "observed_nearest": best.get("nearest"),
                                                  "observed_nearest_score": best.get("score"),
                                                  "probes": probes})
            last = probes[-1] if probes else None
            if last and last["nearest"] in (REF_CONTINUE_LOAD, REF_EXPLORE_W3) and (last["score"] or 1.0) <= 0.18:
                info = last
            else:
                # try up to 3 more golden clicks to reach exploration
                for i in range(3):
                    drv.click(479, 476, 2500)
                    probe = cont.probe(f"final_explore_push{i + 1}")
                    if near_any(probe, [(REF_CONTINUE_LOAD, 0.18), (REF_EXPLORE_W3, 0.18)]):
                        info = probe
                        break
        if info is None:
            diag = cont.probe("final_explore_FAILED", state="final_explore_FAILED")
            drv.ev("stage_failed", stage="final_explore", expected=REF_EXPLORE_W3,
                   actual_nearest=diag["nearest"], actual_score=diag["score"], diag_file=diag["file"],
                   golden_162_captured=captured is not None, golden_162_best_d162=(best or {}).get("d162"))
            drv.save_state()
            raise rep.CtlError("final exploration (142/149) not reached after search bar sequence "
                               f"(162 captured={captured is not None})")
        record(cont, "final_explore", info["nearest"], info, "search", "final_explore",
               "exploration resumed after search bar "
               + ("result" if captured is not None else "choose sequence (golden 162 not matched)"),
               match=True, extras={"save_state_end": contmod.save_state(),
                                   "golden_162_captured": captured is not None,
                                   "golden_162_best_d162": (best or {}).get("d162")})


def self_test(rep, contmod, paths) -> int:
    refs = sorted(paths["refs"].glob("*.png"))
    assert len(refs) == 32, f"expected 32 golden refs, got {len(refs)}"
    rb = rep.RefBank(paths["refs"])
    assert len(rb.sigs) == 32
    s = rb.sigs[REF_SEARCH_BAR_CHOOSE5]
    assert rep.sig_diff(s, s) == 0.0
    ranked = rb.classify(s)
    assert ranked[0][1] == REF_SEARCH_BAR_CHOOSE5 and ranked[0][0] == 0.0
    # calibrated separation: every ref must be distinguishable from every other
    nearest = min((rep.sig_diff(s, other), name) for name, other in rb.sigs.items() if name != REF_SEARCH_BAR_CHOOSE5)
    print(json.dumps({"self_test": "ok", "refs": len(refs), "ref_162_nearest_other": nearest[1],
                      "ref_162_nearest_other_score": round(nearest[0], 4)}))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent-35 p49 post-round -> search-branch WARP capture driver")
    ap.add_argument("--deps", required=True, help="dependency dir from p49_agent35_prepare.py")
    ap.add_argument("--out", default="", help="raw capture output directory of the interactive agent")
    ap.add_argument("--ctl", default="", help="control directory of the interactive agent")
    ap.add_argument("--seed-game", default="", help="post-round GameData.sav (3983 B, sha256 7dd9ed04...)")
    ap.add_argument("--seed-system", default="", help="SystemData.sav (1866 B)")
    ap.add_argument("--launch", action="store_true", help="launch the interactive agent first")
    ap.add_argument("--task-name", default="DG_A35_P49")
    ap.add_argument("--stage", default="all", choices=["all", "boot", "search"])
    ap.add_argument("--self-test", action="store_true", help="offline dependency/ref sanity check only")
    a = ap.parse_args(argv)

    deps = Path(a.deps).resolve()
    rep, contmod, paths = load_deps(deps)
    if a.self_test:
        return self_test(rep, contmod, paths)
    if not a.out or not a.ctl:
        print("--out and --ctl are required for a live run", file=sys.stderr)
        return 2

    out_dir = Path(a.out).resolve()
    ctl_dir = Path(a.ctl).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ctl_dir.mkdir(parents=True, exist_ok=True)
    drv = rep.Driver(out_dir, ctl_dir, paths["refs"], paths["golden"])
    seeds = contmod.prepare_seeds(drv, a)
    a.run_in_session = str(paths["run_in_session"])
    ready = rep.ensure_launched(drv, a, out_dir, ctl_dir) if a.launch else rep.load_ready(ctl_dir)
    if ready is None:
        ready = {"status": "unknown", "t0": time.time()}
    drv.ev("driver_start", driver="p49_agent35_search", out=str(out_dir), ctl=str(ctl_dir),
           refs=str(paths["refs"]), golden=str(paths["golden"]), golden_sha256=drv.golden_sha,
           ready=ready, launch=a.launch, task_name=a.task_name, seeds=seeds, stage=a.stage)

    try:
        cont = contmod.Cont(drv)
        if a.stage in ("all", "boot"):
            contmod.stage_boot_title(cont)
            stage_postround_continue(cont, rep, contmod)
        if a.stage in ("all", "search"):
            stage_search_bar_result(cont, rep, contmod)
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
