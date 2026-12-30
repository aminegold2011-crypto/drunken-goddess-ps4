#!/usr/bin/env python3
"""Interactive calibration mode for the p02 reference capture harness.

Runs inside the interactive Windows desktop session (session 2 on the fleet
runner, launched via a scheduled task as runneradmin). It launches the ORIGINAL
shipping executable exactly like dg_capture_agent.py and then polls a control
directory for JSON commands, executing them with the same CaptureAgent helper
methods (real SendInput keys/mouse, real desktop-DC BitBlt screenshots, JSONL
trace). This is how the golden plan was discovered and calibrated by hand.

Command file protocol (atomic write temp -> rename):
  <ctl>/command.json = {"id": 1, "steps": [ {...}, ... ]}
Each step is a dg_capture_agent plan operation (key, keys, click, move, sleep,
shot, shot_full, marker, wait_change, wait_stable, focus, position,
window_info, save_sig, wait_exit, kill) plus:
  {"op": "hold", "key": "W", "ms": 1500}        key down, wait, key up
  {"op": "exit"}                                stop agent, kill game
When done, <ctl>/result_<id>.json is written with status/error/window/shots.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dg_capture_agent as dga  # noqa: E402


def atomic_write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def run_hold(agent: dga.CaptureAgent, step: dict) -> None:
    key = step["key"].upper()
    if key not in dga.KEYS:
        raise ValueError(f"unknown key {key!r}")
    vk, extended = dga.KEYS[key]
    mode = step.get("mode") or agent.input_mode
    if mode == "auto":
        mode = "sendinput" if agent.focus_window() else "postmessage"
    ms = int(step.get("ms", 1000))
    scan = dga.user32.MapVirtualKeyW(vk, dga.MAPVK_VK_TO_VSC) & 0xFF
    if mode in ("sendinput", "both"):
        agent._send_key_raw(vk, extended, hold_ms=ms)
    if mode in ("postmessage", "both"):
        agent._post_key_raw(vk, extended, hold_ms=ms)
    agent.rec("input", action="hold", key=key, vk=vk, scan=scan, extended=extended, hold_ms=ms,
              mode=mode, hwnd=int(agent.hwnd or 0))
    agent.log(f"hold {key} {ms}ms mode={mode}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Interactive p02 capture controller")
    ap.add_argument("--out", required=True, help="output directory for trace/shots")
    ap.add_argument("--ctl", required=True, help="control directory (command.json / result_<id>.json)")
    ap.add_argument("--exe", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
    ap.add_argument("--args", dest="game_args",
                    default="-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash")
    ap.add_argument("--max-shot-bytes", type=int, default=1048576)
    ap.add_argument("--input-mode", default="auto", choices=["auto", "sendinput", "postmessage", "both"])
    ap.add_argument("--max-idle", type=float, default=3600.0, help="exit if no command for this many seconds")
    a = ap.parse_args(argv)

    out = Path(a.out)
    ctl = Path(a.ctl)
    out.mkdir(parents=True, exist_ok=True)
    ctl.mkdir(parents=True, exist_ok=True)
    try:
        dga.user32.SetProcessDPIAware()
    except Exception:
        pass

    agent = dga.CaptureAgent(str(out), a.exe, a.game_args, [], max_shot_bytes=a.max_shot_bytes,
                             input_mode=a.input_mode)
    env = agent.write_env()
    agent.log(f"interactive agent start session={env.get('session_id')} screen={env['screen']} user={env['user']}")
    agent.rec("session_start", exe=a.exe, exe_sha256=env.get("exe_sha256"), game_args=a.game_args,
              host=env.get("host"), user=env.get("user"), mode="interactive")
    try:
        agent.launch()
        info = agent.ensure_window(timeout=120)
        ok = False
        try:
            agent.position_window()
            ok = agent.focus_window()
        except Exception as e:
            agent.log(f"initial position/focus failed (continuing): {type(e).__name__}: {e}")
        agent.log(f"window ready title={info['title']!r} focus={ok}")
    except Exception as e:
        agent.log(f"STARTUP FAILED: {type(e).__name__}: {e}")
        agent.rec("plan_error", error=f"startup: {type(e).__name__}: {e}")
        atomic_write_json(ctl / "ready.json", {"status": "startup_failed", "error": str(e), "out": str(out)})
        agent.cleanup(kill=True)
        return 1
    atomic_write_json(ctl / "ready.json", {"status": "ready", "pid": agent.proc.pid, "hwnd": agent.hwnd,
                                           "title": info["title"], "out": str(out), "t0": agent.t0})

    last_id = 0
    last_cmd = time.time()
    status = "ok"
    err = None
    while True:
        if agent.proc.poll() is not None:
            agent.log(f"game exited rc={agent.proc.returncode}")
            agent.rec("process_exit", pid=agent.proc.pid, rc=agent.proc.returncode)
            status = "game_exited"
            break
        if time.time() - last_cmd > a.max_idle:
            agent.log("max idle reached")
            status = "idle_timeout"
            break
        cmd_path = ctl / "command.json"
        if not cmd_path.exists():
            time.sleep(0.15)
            continue
        try:
            cmd = json.loads(cmd_path.read_text(encoding="utf-8"))
        except Exception:
            time.sleep(0.1)
            continue
        cid = int(cmd.get("id", 0))
        if cid <= last_id:
            time.sleep(0.1)
            continue
        last_id = cid
        last_cmd = time.time()
        steps = cmd.get("steps")
        if steps is None:
            steps = [cmd.get("step", {})]
        t0 = time.time()
        step_err = None
        exit_requested = False
        for step in steps:
            op = step.get("op")
            agent.rec("ctl_step", id=cid, step=step)
            if op == "exit":
                exit_requested = True
                break
            try:
                if op == "hold":
                    run_hold(agent, step)
                    if step.get("sleep_ms"):
                        time.sleep(int(step["sleep_ms"]) / 1000.0)
                else:
                    agent.run_step(step)
            except Exception as e:
                step_err = f"{type(e).__name__}: {e}"
                agent.log(f"ctl id={cid} step op={op} FAILED: {step_err}")
                agent.rec("ctl_error", id=cid, op=op, error=step_err)
                break
        win = None
        try:
            if agent.hwnd and dga.user32.IsWindow(agent.hwnd):
                win = agent.window_info(agent.hwnd)
            else:
                w = agent.find_window()
                win = w
        except Exception:
            pass
        res = {"id": cid, "status": "exit" if exit_requested else ("error" if step_err else "ok"),
               "error": step_err, "elapsed_ms": int((time.time() - t0) * 1000),
               "window": win, "shots": agent.shot_seq, "records": agent.seq,
               "proc_alive": agent.proc.poll() is None}
        atomic_write_json(ctl / f"result_{cid}.json", res)
        if exit_requested:
            status = "exit_requested"
            break

    try:
        if agent.proc is not None and agent.proc.poll() is None:
            agent.cleanup(kill=True)
        agent.rec("session_end", status=status, error=err, shots=agent.shot_seq, records=agent.seq)
        done = {"status": status, "error": err, "shots": agent.shot_seq, "records": agent.seq,
                "out": str(out), "finished_utc": dga.utc_now()}
        atomic_write_json(out / "agent_done.json", done)
        agent.log(f"interactive agent done status={status} shots={agent.shot_seq} records={agent.seq}")
    finally:
        if agent.trace_fp and not agent.trace_fp.closed:
            agent.trace_fp.close()
    return 0 if status in ("ok", "exit_requested") else 2


if __name__ == "__main__":
    sys.exit(main())
