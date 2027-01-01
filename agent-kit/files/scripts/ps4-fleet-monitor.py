#!/usr/bin/env python3
"""Event-driven watcher for the Drunken Goddess PS4 60-agent fleet.

Polls GitHub for board done/claims marker refs and active windows-rdp runs in
the three fleet repos. Exits when an actionable change is detected (new/removed
done task, new/released claim, or active-run set change) or after --max-seconds
so the main agent can re-arm / send a heartbeat.

State is persisted to /var/jb/tmp/opencode/ps4-monitor-state.json.
Tokens are read from local files and never printed.
"""
import argparse
import datetime
import json
import os
import pathlib
import subprocess
import sys
import time

PROJECT = "aminegold2011-crypto/drunken-goddess-ps4"
TOKENS = {
    "canonical": pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold2011-crypto.token"),
    "fleet1": pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold202-crypto.token"),
    "fleet2": pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold1970-bot.token"),
}
REPOS = {
    "fleet1": ("aminegold202-crypto/drunken-goddess-ps4-fleet1", range(1, 21)),
    "fleet2": ("aminegold1970-bot/drunken-goddess-ps4-fleet2", range(21, 41)),
    "canonical": ("aminegold2011-crypto/drunken-goddess-ps4", range(41, 61)),
}
STATE_PATH = pathlib.Path("/var/jb/tmp/opencode/ps4-monitor-state.json")
LOG_PATH = pathlib.Path("/var/jb/tmp/opencode/ps4-monitor.log")


def now_utc():
    return datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")


def log(msg):
    line = f"{now_utc()} {msg}"
    print(line, flush=True)
    try:
        with LOG_PATH.open("a") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def gh(token_name, *args):
    env = dict(os.environ)
    env["GH_TOKEN"] = TOKENS[token_name].read_text().strip()
    try:
        p = subprocess.run(["gh", *args], capture_output=True, text=True, env=env, timeout=45)
    except Exception:
        return None
    if p.returncode != 0:
        return None
    return p.stdout


def refs(kind):
    out = gh("canonical", "api", f"repos/{PROJECT}/git/matching-refs/heads/{kind}")
    if out is None:
        return None
    try:
        data = json.loads(out)
    except Exception:
        return None
    return sorted(r["ref"].split("/", 3)[-1] for r in data)


def active_runs():
    result = {}
    for name, (repo, expected) in REPOS.items():
        out = gh(name, "api", f"repos/{repo}/actions/workflows/windows-rdp.yml/runs?per_page=100")
        if out is None:
            result[name] = None
            continue
        try:
            runs = json.loads(out).get("workflow_runs", [])
        except Exception:
            result[name] = None
            continue
        active = [r for r in runs if r.get("status") in ("in_progress", "queued")]
        nums = []
        for r in active:
            title = r.get("display_title", "")
            try:
                nums.append(int(title.rsplit("agent-", 1)[1].strip()))
            except Exception:
                pass
        missing = sorted(set(expected) - set(nums))
        result[name] = {"count": len(active), "missing": missing}
    return result


def snapshot():
    done = refs("done")
    claims = refs("claims")
    runs = active_runs()
    if done is None or claims is None or any(v is None for v in runs.values()):
        return None
    return {"done": done, "claims": claims, "runs": runs}


def load_state():
    try:
        return json.loads(STATE_PATH.read_text())
    except Exception:
        return None


def save_state(snap):
    try:
        STATE_PATH.write_text(json.dumps(snap, sort_keys=True))
    except Exception:
        pass


def summarize(snap):
    parts = [f"done={len(snap['done'])}", f"claims={len(snap['claims'])}"]
    for name in ("fleet1", "fleet2", "canonical"):
        r = snap["runs"][name]
        s = f"{name}={r['count']}/20"
        if r["missing"]:
            s += " missing:" + ",".join(str(x) for x in r["missing"])
        parts.append(s)
    return " | ".join(parts)


def diff(old, new):
    changes = []
    od, nd = set(old["done"]), set(new["done"])
    if nd - od:
        changes.append("new done: " + " ".join(sorted(nd - od)))
    if od - nd:
        changes.append("done removed: " + " ".join(sorted(od - nd)))
    oc, nc = set(old["claims"]), set(new["claims"])
    if nc - oc:
        changes.append("new claims: " + " ".join(sorted(nc - oc)))
    if oc - nc:
        changes.append("released claims: " + " ".join(sorted(oc - nc)))
    for name in ("fleet1", "fleet2", "canonical"):
        ro, rn = old["runs"][name], new["runs"][name]
        if ro != rn:
            if rn is None:
                changes.append(f"{name}: runs unavailable")
            else:
                changes.append(f"{name}: active {ro['count']}->{rn['count']} missing={rn['missing']}")
    return changes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=75)
    ap.add_argument("--max-seconds", type=int, default=1800)
    args = ap.parse_args()

    start = time.time()
    baseline = load_state()
    first = snapshot()
    if first is None:
        # transient API failure: retry once shortly
        time.sleep(10)
        first = snapshot()
    if first is None:
        print("monitor: unable to fetch initial snapshot", flush=True)
        return 2
    if baseline is None:
        baseline = first
        save_state(baseline)
        log("monitor baseline: " + summarize(baseline))
    else:
        existing = diff(baseline, first)
        if existing:
            log("monitor change at start: " + "; ".join(existing))
            log("monitor summary: " + summarize(first))
            save_state(first)
            return 0
        log("monitor watching: " + summarize(first))

    last = first
    while time.time() - start < args.max_seconds:
        time.sleep(args.interval)
        snap = snapshot()
        if snap is None:
            continue
        changes = diff(last, snap)
        if changes:
            log("monitor change: " + "; ".join(changes))
            log("monitor summary: " + summarize(snap))
            # update the persisted baseline to the newest snapshot but also
            # include what changed so the caller can act on it
            save_state(snap)
            return 0
        last = snap
    log("monitor heartbeat (no change): " + summarize(last))
    save_state(last)
    return 0


if __name__ == "__main__":
    sys.exit(main())
