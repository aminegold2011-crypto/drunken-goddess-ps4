#!/usr/bin/env python3
"""Keep all 60 windows-rdp runs active until the wave-5 PS4 port (p01-p84, incl. p30 PKG v2) is done.

Every loop: for each fleet repo, list active/queued windows-rdp runs, dispatch any missing
agent number (1-20 fleet1, 21-40 fleet2, 41-60 canonical). Uses GitHub REST via urllib.
Tokens read from local files; never printed.
Stop: all p01-p84 done refs present, or stop file exists.
"""
import json
import os
import pathlib
import time
import urllib.error
import urllib.request
import datetime

PROJECT = "aminegold2011-crypto/drunken-goddess-ps4"
FLEETS = [
    ("fleet1", "aminegold202-crypto/drunken-goddess-ps4-fleet1",
     pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold202-crypto.token"), range(1, 21)),
    ("fleet2", "aminegold1970-bot/drunken-goddess-ps4-fleet2",
     pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold1970-bot.token"), range(21, 41)),
    ("canonical", "aminegold2011-crypto/drunken-goddess-ps4",
     pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold2011-crypto.token"), range(41, 61)),
]
CANON_TOKEN = pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold2011-crypto.token")
STOP_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-rdp-keepalive.stop")
STATE_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-rdp-keepalive-state.json")
LOG_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-rdp-keepalive.log")
WAVE5 = [f"p{i:02d}" for i in range(1, 96)]
RUNNER_OS_DEFAULT = "windows-2022"   # Windows 10 generation (default fleet image)
RUNNER_OS_FALLBACK = "windows-2025"  # Windows 11 generation fallback when windows-2022 is busy
RUNNER_OS_CHOICES = (RUNNER_OS_DEFAULT, RUNNER_OS_FALLBACK)
QUEUE_FALLBACK_SECONDS = 180         # queued longer than this with free account slots => switch image
OS_SWITCH_COOLDOWN = 600             # don't flip a fleet's image more than once per 10 min


def log(msg):
    line = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC ") + msg
    try:
        with LOG_FILE.open("a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def api(token, method, path, body=None):
    url = "https://api.github.com" + path
    data = None
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "dgps4-rdp-keepalive",
    }
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")[:300]
        return e.code, raw
    except Exception as e:
        return 0, str(e)


def wave5_done(token):
    st, data = api(token, "GET", f"/repos/{PROJECT}/git/matching-refs/heads/done")
    if st != 200 or not isinstance(data, list):
        return None
    done = {r["ref"].replace("refs/heads/done/", "") for r in data}
    return [p for p in WAVE5 if p not in done]


def load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except Exception:
        return {}


def save_state(state):
    try:
        STATE_FILE.write_text(json.dumps(state, indent=1, sort_keys=True))
    except Exception:
        pass


def _parse_ts(raw):
    try:
        return datetime.datetime.strptime(str(raw), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except Exception:
        return None


def stuck_setup(token, repo, run_id, now_dt, threshold_min=10.0):
    """Return (step_name, minutes) when an in-progress run is stuck in a setup step.

    The last step ("Enable RDP/SSH and join Tailscale as agent-N") stays in_progress for
    the whole live working session, so only steps BEFORE it count as setup.
    """
    st, jobs = api(token, "GET", f"/repos/{repo}/actions/runs/{run_id}/jobs")
    if st != 200 or not isinstance(jobs, dict):
        return None
    for job in jobs.get("jobs", []):
        if job.get("status") != "in_progress":
            continue
        steps = job.get("steps") or []
        enable_num = None
        for s in steps:
            name = str(s.get("name", ""))
            if name.startswith("Enable RDP/SSH"):
                enable_num = s.get("number")
                if s.get("status") == "in_progress":
                    return None  # live agent working; not a setup hang
        cur = [s for s in steps if s.get("status") == "in_progress"]
        if not cur:
            return None
        s = cur[0]
        num = s.get("number")
        if enable_num is not None and isinstance(num, int) and isinstance(enable_num, int) and num >= enable_num:
            return None
        started = _parse_ts(s.get("started_at"))
        if not started:
            return None
        mins = (now_dt - started).total_seconds() / 60.0
        step_name = str(s.get("name", ""))
        # Restoring a large legacy checkpoint (many parts) can legitimately take
        # longer than ordinary setup steps; give it a much higher grace period.
        eff_threshold = 30.0 if step_name.startswith("Baseline and restore agent checkpoint") else threshold_min
        if mins >= eff_threshold:
            return (step_name, mins)
    return None


def account_active_count(token, repo):
    """Count in-progress Actions jobs across all workflows (account concurrency cap is 20)."""
    st, data = api(token, "GET", f"/repos/{repo}/actions/runs?per_page=100")
    if st != 200 or not isinstance(data, dict):
        return None
    return sum(1 for r in data.get("workflow_runs", []) if r.get("status") == "in_progress")


def run_job_labels(token, repo, run_id):
    """Return the runner labels of a workflow run's job (empty list if unknown)."""
    st, jobs = api(token, "GET", f"/repos/{repo}/actions/runs/{run_id}/jobs")
    if st != 200 or not isinstance(jobs, dict):
        return []
    for job in jobs.get("jobs", []):
        return [str(x) for x in (job.get("labels") or [])]
    return []


def main():
    token_map = {}
    for name, repo, tpath, rng in FLEETS:
        token_map[name] = tpath.read_text().strip()
    canon = CANON_TOKEN.read_text().strip()
    state = load_state()
    last = state.get("last_dispatch", {})
    log("keepalive started")
    while True:
        if STOP_FILE.exists():
            log("stop file present; exiting")
            return
        missing_tasks = wave5_done(canon)
        if missing_tasks is not None and len(missing_tasks) == 0:
            log("all p01-p84 done; exiting")
            return
        now = time.time()
        os_prefs = state.setdefault("runner_os", {})
        for name, repo, tpath, rng in FLEETS:
            tok = token_map[name]
            st, data = api(tok, "GET", f"/repos/{repo}/actions/workflows/windows-rdp.yml/runs?per_page=100")
            if st != 200 or not isinstance(data, dict):
                log(f"{name}: list runs failed status={st} {str(data)[:120]}")
                continue
            os_state = os_prefs.setdefault(name, {"os": RUNNER_OS_DEFAULT})
            cur_os = os_state.get("os") if os_state.get("os") in RUNNER_OS_CHOICES else RUNNER_OS_DEFAULT
            active = set()
            active_runs = {}
            queued_runs = {}
            active_now = []
            for r in data.get("workflow_runs", []):
                if r.get("status") not in ("in_progress", "queued", "waiting", "pending", "requested"):
                    continue
                active_now.append(r)
                try:
                    n = int(r.get("display_title", "").rsplit("agent-", 1)[1].strip())
                except Exception:
                    continue
                active.add(n)
                if r.get("status") == "in_progress":
                    active_runs[n] = r
                elif r.get("status") in ("queued", "waiting", "pending"):
                    queued_runs[n] = r
            now_dt = datetime.datetime.now(datetime.timezone.utc)
            cancelled_ids = set()
            # Runner image fallback: if windows-2022 (Windows 10 gen) is busy and
            # runs sit queued while the account still has free concurrency slots,
            # switch the fleet to windows-2025 (Windows 11 gen) and re-dispatch.
            in_progress_count = sum(1 for r in active_now if r.get("status") == "in_progress")
            last_switch = float(os_state.get("switched_at", 0))
            acct_ip = account_active_count(tok, repo) if queued_runs else None
            slots_free = in_progress_count < 19 and (acct_ip is None or acct_ip < 19)
            if queued_runs and slots_free and (now - last_switch) >= OS_SWITCH_COOLDOWN:
                for qn, qr in sorted(queued_runs.items()):
                    created = _parse_ts(qr.get("created_at"))
                    if not created:
                        continue
                    qsec = (now_dt - created).total_seconds()
                    if qsec < QUEUE_FALLBACK_SECONDS:
                        continue
                    labels = run_job_labels(tok, repo, qr.get("id"))
                    busy_os = next((x for x in labels if x in RUNNER_OS_CHOICES), cur_os)
                    new_os = RUNNER_OS_FALLBACK if busy_os == RUNNER_OS_DEFAULT else RUNNER_OS_DEFAULT
                    if new_os == busy_os:
                        continue
                    os_state["os"] = new_os
                    os_state["switched_at"] = now
                    os_state["reason"] = f"agent-{qn} queued {qsec:.0f}s on {busy_os} (in_progress={in_progress_count})"
                    os_prefs[name] = os_state
                    log(f"{name}: runner image BUSY {busy_os} (agent-{qn} queued {qsec:.0f}s, in_progress={in_progress_count}) -> switching fleet dispatch image to {new_os}")
                    cur_os = new_os
                    for cn, cr in sorted(queued_runs.items()):
                        rid = str(cr.get("id"))
                        lbl = run_job_labels(tok, repo, rid)
                        if new_os in lbl:
                            continue
                        st_c, _ = api(tok, "POST", f"/repos/{repo}/actions/runs/{rid}/cancel")
                        if st_c == 202:
                            active.discard(cn)
                            last.pop(str(cn), None)
                            cancelled_ids.add(rid)
                            log(f"{name}: cancelled queued agent-{cn} run {rid} on {lbl or busy_os} -> will re-dispatch on {new_os}")
                    save_state(state)
                    break
            # Stuck-setup recovery: a run whose setup step (before the live
            # "Enable RDP/SSH..." step) has been in_progress >= 10 min is hung;
            # cancel it so it is re-dispatched like any missing agent.
            checked = state.get("run_checked", {})
            stuck_cancelled = []
            for n, r in sorted(active_runs.items()):
                rid = str(r.get("id"))
                if now - float(checked.get(rid, 0)) < 180:
                    continue
                checked[rid] = now
                info = stuck_setup(tok, repo, rid, now_dt)
                if info:
                    step_name, mins = info
                    st_c, resp_c = api(tok, "POST", f"/repos/{repo}/actions/runs/{rid}/cancel")
                    log(f"{name}: agent-{n} run {rid} STUCK in setup step '{step_name}' {mins:.1f}m -> cancel status={st_c}; will re-dispatch")
                    if st_c == 202:
                        active.discard(n)
                        stuck_cancelled.append(n)
                        cancelled_ids.add(rid)
            # prune cache entries for runs no longer active
            active_ids = {str(r.get("id")) for r in active_runs.values()}
            state["run_checked"] = {k: v for k, v in checked.items() if k in active_ids}
            save_state(state)
            active_now = [r for r in active_now if str(r.get("id")) not in cancelled_ids]
            missing = [n for n in rng if n not in active]
            if missing:
                for n in missing:
                    key = str(n)
                    if now - float(last.get(key, 0)) < 150:
                        continue
                    st2, resp = api(tok, "POST", f"/repos/{repo}/actions/workflows/windows-rdp.yml/dispatches",
                                    {"ref": "main", "inputs": {"agent": str(n), "runner_os": cur_os}})
                    if st2 == 204:
                        last[key] = now
                        log(f"{name}: dispatched agent-{n} on {cur_os} (active={len(active_now)}/20)")
                    else:
                        log(f"{name}: dispatch agent-{n} on {cur_os} failed status={st2} {str(resp)[:160]}")
                state["last_dispatch"] = last
                save_state(state)
            # periodic summary every 10 min
            if int(now) % 600 < 90:
                log(f"{name}: active={len(active_now)}/20 missing={missing} image={cur_os}")
        time.sleep(75)


if __name__ == "__main__":
    main()
