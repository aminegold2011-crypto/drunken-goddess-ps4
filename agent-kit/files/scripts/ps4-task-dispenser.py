#!/usr/bin/env python3
"""Phone-side task dispenser for the 60-agent DGPS4 fleet.

Mirrors fleet-board.py `next` semantics so already-running agents (older kit copy)
still receive work when no open task is ready:
  1. skip agents that own an active claim or active helper ref
  2. open ready task (deps done) -> claim it for the agent
  3. otherwise auto-join as HELPER on an active claimed task (explicit HELP first,
     balanced by fewest helpers; 2 auto helpers per DG task, up to 60 on Taming tamXX tasks)
  4. otherwise keep the agent on standby

Pushes marker refs to the canonical repo using the canonical token (never printed).
Runs forever; stop with /var/jb/tmp/opencode/ps4-task-dispenser.stop.
"""
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

PROJECT = "aminegold2011-crypto/drunken-goddess-ps4"
TOKEN_FILE = pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold2011-crypto.token")
REPO_DIR = pathlib.Path("/var/jb/tmp/opencode/ps4-real-port")
LOG_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-task-dispenser.log")
STOP_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-task-dispenser.stop")
STATE_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-task-dispenser-state.json")
FLEETS = [
    ("aminegold202-crypto/drunken-goddess-ps4-fleet1",
     pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold202-crypto.token"), range(1, 21)),
    ("aminegold1970-bot/drunken-goddess-ps4-fleet2",
     pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold1970-bot.token"), range(21, 41)),
    ("aminegold2011-crypto/drunken-goddess-ps4",
     TOKEN_FILE, range(41, 61)),
]
MAX_AUTO_HELPERS = 60  # 2026-12-31 user directive: all 60 agents on remaining DG slices (p93/p95)
TAMING_MAX_AUTO_HELPERS = 0  # Taming paused per user directive; resumes after DG p95
AUTOJOIN_GRACE_MINUTES = 20  # don't auto-join agents that just delivered a helper slice
LOOP_SECONDS = 75
PREFIX = "FLEET "


def log(msg):
    line = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC ") + msg
    try:
        with LOG_FILE.open("a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def http_json(token, path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "User-Agent": "dgps4-task-dispenser",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode("utf-8", "replace") or "null")
    except Exception:
        return None


def active_agents():
    """Return agent numbers with queued/in-progress windows-rdp runs."""
    out = set()
    for _repo, tpath, rng in FLEETS:
        tok = tpath.read_text().strip()
        data = http_json(tok, f"/repos/{_repo}/actions/workflows/windows-rdp.yml/runs?per_page=100")
        if not isinstance(data, dict):
            # If GitHub API fails, assume all agents in this fleet are present so
            # we never starve them.
            out.update(rng)
            continue
        for r in data.get("workflow_runs", []):
            if r.get("status") not in ("in_progress", "queued", "waiting", "pending", "requested"):
                continue
            m = re.search(r"agent-(\d+)", r.get("display_title", ""))
            if m:
                out.add(int(m.group(1)))
    return out


def git(args, check=False):
    return subprocess.run(["git"] + args, cwd=REPO_DIR, capture_output=True, text=True,
                          check=check)


def sync_board():
    tok = TOKEN_FILE.read_text().strip()
    url = "https://x-access-token:%s@github.com/%s.git" % (tok, PROJECT)
    r = subprocess.run(
        ["git", "-c", "credential.helper=", "fetch", "--no-tags", "--prune", url,
         "+refs/heads/main:refs/remotes/origin/main",
         "+refs/heads/claims/*:refs/remotes/origin/claims/*",
         "+refs/heads/done/*:refs/remotes/origin/done/*",
         "+refs/heads/helpers/*:refs/remotes/origin/helpers/*"],
        cwd=REPO_DIR, capture_output=True, text=True, timeout=120,
    )
    if r.returncode != 0:
        raise RuntimeError("fetch failed: " + (r.stderr or r.stdout).strip()[:200])


def commit_payload(sha):
    r = git(["log", "-1", "--format=%B", sha])
    msg = (r.stdout or "").strip()
    if not msg.startswith(PREFIX):
        return {}
    try:
        return json.loads(msg[len(PREFIX):])
    except Exception:
        return {}


def read_board_state():
    tasks_raw = git(["show", "refs/remotes/origin/main:board/tasks.json"])
    data = json.loads(tasks_raw.stdout or "{}")
    tasks = data.get("tasks", data) if isinstance(data, dict) else data
    tasks = [t for t in tasks if isinstance(t, dict) and t.get("id")]
    task_ids = {t["id"] for t in tasks}

    def refs(ns):
        r = git(["for-each-ref", "--format=%(refname) %(objectname)",
                 f"refs/remotes/origin/{ns}"])
        out = {}
        for line in (r.stdout or "").splitlines():
            parts = line.split()
            if len(parts) == 2:
                out[parts[0]] = parts[1]
        return out

    done = {}
    for ref, sha in refs("done").items():
        tid = ref.split("refs/remotes/origin/done/", 1)[-1]
        # Done payloads are not needed for dispatching, only membership.
        done[tid] = {"sha": sha, "payload": {}}
    claims = {}
    for ref, sha in refs("claims").items():
        tid = ref.split("refs/remotes/origin/claims/", 1)[-1]
        claims[tid] = {"sha": sha, "payload": commit_payload(sha)}
    helpers = {}
    for ref, sha in refs("helpers").items():
        rest = ref.split("refs/remotes/origin/helpers/", 1)[-1]
        if "/agent-" not in rest:
            continue
        tid, agent_s = rest.rsplit("/agent-", 1)
        if tid not in task_ids:
            continue
        helpers.setdefault(tid, {})[f"agent-{agent_s}"] = {
            "sha": sha, "payload": commit_payload(sha)
        }
    return tasks, done, claims, helpers


def push_new_ref(ref, payload, parent=None, force=False):
    tree = git(["rev-parse", "refs/remotes/origin/main^{tree}"]).stdout.strip()
    args = ["-c", "user.name=dg-fleet-phone",
            "-c", "user.email=fleet@users.noreply.github.com",
            "commit-tree", tree]
    if parent:
        args += ["-p", parent]
    args += ["-m", PREFIX + json.dumps(payload, separators=(",", ":"), sort_keys=True)]
    sha = git(args).stdout.strip()
    if not sha:
        return False
    tok = TOKEN_FILE.read_text().strip()
    url = "https://x-access-token:%s@github.com/%s.git" % (tok, PROJECT)
    push_args = ["git", "-c", "credential.helper=", "push", "-q"]
    if force:
        push_args.append("--force")
    push_args += [url, f"{sha}:refs/heads/{ref}"]
    r = subprocess.run(
        push_args,
        cwd=REPO_DIR, capture_output=True, text=True, timeout=90,
    )
    return r.returncode == 0


def now_utc():
    return datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def deps_done(task, done):
    return all(d in done for d in (task.get("deps") or []))


def assign_one(agent, tasks, done, claims, helpers):
    """Assign one task/helper ref for an idle agent. Returns label or None."""
    task_by_id = {t["id"]: t for t in tasks}
    # active claim/helper already present?
    for tid, c in claims.items():
        if tid not in done and c["payload"].get("agent") == agent:
            return None
    key = f"agent-{agent}"
    for tid, hm in helpers.items():
        if tid not in done and key in hm and hm[key]["payload"].get("status") != "done":
            return None

    # Grace window: agent just delivered a helper slice and coordinator is
    # assigning its next subtask. Do not race an auto-join onto another task.
    now = datetime.datetime.utcnow()
    for _tid, hm in helpers.items():
        h = hm.get(key)
        if not h or h["payload"].get("status") != "done":
            continue
        ts = h["payload"].get("ts") or ""
        try:
            dt = datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
        except Exception:
            continue
        if (now - dt).total_seconds() < AUTOJOIN_GRACE_MINUTES * 60:
            return None

    # 1. open ready task
    candidates = []
    for t in tasks:
        tid = t["id"]
        if tid in done or tid in claims:
            continue
        if not deps_done(t, done):
            continue
        candidates.append(t)
    # DG wave5 tasks first; Taming Massage Parlor recompile tasks (tamXX) only after
    # the 11 DG tasks have owners.
    candidates.sort(key=lambda t: (1 if t["id"].startswith("tam") else 0, t.get("priority", 50), t["id"]))
    for t in candidates:
        tid = t["id"]
        payload = {
            "task": tid, "agent": agent, "role": "owner", "status": "claimed",
            "progress": 0, "note": "auto-claimed by phone dispenser", "help": "",
            "ts": now_utc(), "lease_minutes": 480,
        }
        if push_new_ref(f"claims/{tid}", payload):
            claims[tid] = {"sha": "", "payload": payload}
            return f"claimed {tid}"
        # lost race: refresh claims next loop; try other candidate
    # 2. helper on active claimed task
    help_candidates = []
    for tid, c in claims.items():
        if tid in done or tid not in task_by_id:
            continue
        p = c["payload"]
        if p.get("agent") == agent:
            continue
        if key in helpers.get(tid, {}) and helpers[tid][key]["payload"].get("status") != "done":
            continue
        active_h = sum(1 for v in helpers.get(tid, {}).values()
                       if v["payload"].get("status") != "done")
        explicit = bool(p.get("help"))
        cap = TAMING_MAX_AUTO_HELPERS if tid.startswith("tam") else MAX_AUTO_HELPERS
        if active_h >= cap:
            continue
        score = active_h - (2 if explicit else 0)
        t = task_by_id[tid]
        help_candidates.append((score, active_h, t.get("priority", 50), tid))
    help_candidates.sort()
    for score, active_h, _prio, tid in help_candidates:
        # Re-read refs right before pushing: the loop snapshot may be minutes old
        # (3 fleet API calls) and the coordinator may have assigned this agent.
        try:
            sync_board()
            _tasks, _done2, _claims2, _helpers2 = read_board_state()
        except Exception:
            return None
        for _tid, _c in _claims2.items():
            if _tid not in _done2 and _c["payload"].get("agent") == agent:
                return None
        for _tid, _hm in _helpers2.items():
            if _tid not in _done2 and key in _hm and _hm[key]["payload"].get("status") != "done":
                return None
        explicit = bool(claims[tid]["payload"].get("help"))
        note = "auto-offered help from phone dispenser" if explicit else "auto-joined active task from phone dispenser"
        payload = {
            "task": tid, "agent": agent, "role": "helper", "status": "active",
            "note": note, "ts": now_utc(),
        }
        existing_done_ref = key in helpers.get(tid, {})
        if push_new_ref(f"helpers/{tid}/agent-{agent}", payload, force=existing_done_ref):
            helpers.setdefault(tid, {})[key] = {"sha": "", "payload": payload}
            return f"helper {tid}"
    return None


def main():
    once = "--once" in sys.argv
    log("task dispenser started" + (" (once)" if once else ""))
    while True:
        if STOP_FILE.exists():
            log("stop file present; exiting")
            return
        try:
            sync_board()
            tasks, done, claims, helpers = read_board_state()
            active = active_agents()
            assigned = []
            for n in range(1, 61):
                if n not in active:
                    continue
                label = assign_one(n, tasks, done, claims, helpers)
                if label:
                    assigned.append(f"agent-{n}->{label}")
            if assigned:
                log("assigned " + ", ".join(assigned))
            else:
                log("no idle agents to assign")
        except Exception as e:
            log(f"loop error: {e}")
        if once:
            return
        time.sleep(LOOP_SECONDS)


if __name__ == "__main__":
    main()
