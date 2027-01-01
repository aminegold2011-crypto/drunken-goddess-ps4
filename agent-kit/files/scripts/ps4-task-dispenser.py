#!/usr/bin/env python3
"""Phone-side REST task dispenser for the 60-agent DGPS4 fleet (no git on phone).

Mirrors fleet-board.py `next` semantics for already-running agents whose own
watchdog is on standby, using only GitHub REST APIs (Python stdlib urllib):
  1. skip agents that own an active claim or active helper ref
  2. open ready task (deps done) -> claim it for the idle agent
  3. otherwise auto-join as HELPER on an active claimed task (explicit HELP first,
     balanced by fewest helpers; DG cap 60, Taming tamXX cap 6)
  4. repeat every LOOP_SECONDS until stop file exists

The RDP watchdog polls `fleet-board.py next` every ~12s on standby; a claim or
helper ref created here for agent-N is picked up automatically as
resume-claim / resume-helper by that agent's watchdog.

Pushes marker refs to the canonical repo using the canonical token (never printed).
Stop with /var/jb/tmp/opencode/ps4-task-dispenser-rest.stop.
"""
import base64
import concurrent.futures
import datetime
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

PROJECT = "aminegold2011-crypto/drunken-goddess-ps4"
TOKEN_FILE = pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold2011-crypto.token")
LOG_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-task-dispenser-rest.log")
STOP_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-task-dispenser-rest.stop")
STATE_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-task-dispenser-rest-state.json")
PID_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-task-dispenser-rest.pid")
FLEETS = [
    ("aminegold202-crypto/drunken-goddess-ps4-fleet1",
     pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold202-crypto.token"), range(1, 21)),
    ("aminegold1970-bot/drunken-goddess-ps4-fleet2",
     pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold1970-bot.token"), range(21, 41)),
    ("aminegold2011-crypto/drunken-goddess-ps4", TOKEN_FILE, range(41, 61)),
]
RESERVED_AGENTS = set()  # 2027-01-01 user directive: give a20 board work too (no reserved agents)
MAX_AUTO_HELPERS = 60
TAMING_MAX_AUTO_HELPERS = 6
LOOP_SECONDS = 60
PREFIX = "FLEET "
BODY = "application/json"


def now_utc():
    return datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg):
    line = now_utc() + " " + msg
    try:
        with LOG_FILE.open("a") as f:
            f.write(line + "\n")
    except OSError:
        pass
    print(line, flush=True)


def token(path):
    return pathlib.Path(path).read_text().strip()


def api(tok, method, path, body=None, timeout=25, retries=3):
    """Return (status, data, headers). data is parsed JSON or text or None."""
    url = path if path.startswith("http") else "https://api.github.com" + path
    last = None
    for attempt in range(retries):
        try:
            data = json.dumps(body).encode() if body is not None else None
            headers = {
                "Authorization": "Bearer " + tok,
                "Accept": "application/vnd.github+json",
                "User-Agent": "dgps4-phone-dispenser",
                "X-GitHub-Api-Version": "2022-11-28",
            }
            if data is not None:
                headers["Content-Type"] = BODY
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
                try:
                    parsed = json.loads(raw) if raw.strip() else None
                except Exception:
                    parsed = raw
                return resp.status, parsed, dict(resp.headers)
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                parsed = json.loads(raw) if raw.strip() else None
            except Exception:
                parsed = raw
            # 4xx (except rate-limit 403/429) are terminal for this call.
            # A 403 "account was suspended" is also terminal: retrying wastes
            # 3 calls + 6s every loop while the account stays suspended.
            if e.code in (400, 404, 409, 422):
                return e.code, parsed, dict(e.headers)
            if (e.code == 403 and isinstance(parsed, dict)
                    and "suspended" in str(parsed.get("message", "")).lower()):
                return e.code, parsed, dict(e.headers)
            last = (e.code, parsed)
        except Exception as e:
            last = str(e)
        if attempt < retries - 1:
            time.sleep(2 + attempt * 2)
    return 0, last, {}


def api_get_all(tok, path):
    items = []
    url = path if path.startswith("http") else "https://api.github.com" + path
    sep = "&" if "?" in url else "?"
    url = url + sep + "per_page=100"
    for _ in range(10):
        status, data, headers = api(tok, "GET", url)
        if status != 200 or not isinstance(data, list):
            return items if items else None
        items.extend(data)
        link = headers.get("Link") or headers.get("link") or ""
        nxt = None
        for part in link.split(","):
            if 'rel="next"' in part:
                m = re.search(r"<([^>]+)>", part)
                if m:
                    nxt = m.group(1)
        if not nxt:
            break
        url = nxt
    return items


def load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except Exception:
        return {"payloads": {}, "tree": "", "main": "", "tasks": None, "tasks_main": ""}


def save_state(state):
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(STATE_FILE)


def commit_payload_cached(state, tok, sha):
    cache = state["payloads"]
    if sha in cache:
        return cache[sha] or {}
    status, data, _heads = api(tok, "GET", "/repos/" + PROJECT + "/git/commits/" + sha)
    if status != 200 or not isinstance(data, dict):
        return {}
    msg = data.get("message") or ""
    payload = {}
    if msg.startswith(PREFIX):
        try:
            payload = json.loads(msg[len(PREFIX):])
        except Exception:
            payload = {}
    cache[sha] = payload
    return payload


def prefetch_payloads(state, tok, shas):
    missing = list(dict.fromkeys(s for s in shas if s and s not in state["payloads"]))
    if not missing:
        return
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for i in range(0, len(missing), 40):
            chunk = missing[i:i + 40]
            list(ex.map(lambda s: commit_payload_cached(state, tok, s), chunk))


def fetch_refs(tok, ns):
    data = api_get_all(tok, "/repos/" + PROJECT + "/git/matching-refs/heads/" + ns)
    out = {}
    prefix = "refs/heads/" + ns + "/"
    for x in (data or []):
        ref = x.get("ref") or ""
        if ref.startswith(prefix) and x.get("object"):
            out[ref[len(prefix):]] = x["object"]["sha"]
    return out


def fetch_board(state, tok):
    status, ref, _h = api(tok, "GET", "/repos/" + PROJECT + "/git/ref/heads/main")
    if status != 200 or not isinstance(ref, dict):
        raise RuntimeError("main ref fetch failed status=%s" % status)
    main_sha = ref["object"]["sha"]
    if state.get("tasks") is not None and state.get("tasks_main") != main_sha and state.get("tree"):
        # still works with cached tree only if main unchanged; refresh below on change
        pass
    status, commit, _h = api(tok, "GET", "/repos/" + PROJECT + "/git/commits/" + main_sha)
    if status != 200 or not isinstance(commit, dict):
        raise RuntimeError("main commit fetch failed status=%s" % status)
    tree_sha = commit["tree"]["sha"]
    if state.get("tasks_main") == main_sha and state.get("tasks") is not None:
        state["tree"] = tree_sha
        return main_sha, tree_sha, state["tasks"]
    status, content, _h = api(tok, "GET", "/repos/" + PROJECT + "/contents/board/tasks.json?ref=" + main_sha)
    if status != 200 or not isinstance(content, dict) or "content" not in content:
        raise RuntimeError("board/tasks.json fetch failed status=%s" % status)
    raw = base64.b64decode(content["content"]).decode("utf-8")
    data = json.loads(raw)
    tasks = data.get("tasks", data) if isinstance(data, dict) else data
    tasks = [t for t in tasks if isinstance(t, dict) and t.get("id")]
    state["tasks"] = tasks
    state["tasks_main"] = main_sha
    state["tree"] = tree_sha
    state["main"] = main_sha
    return main_sha, tree_sha, tasks


def active_agents():
    """Agents with queued/in-progress windows-rdp runs across reachable fleets.

    Suspended fleet accounts (403 "Your account was suspended") are skipped:
    only canonical agents 41-60 remain dispatchable. Keep the old conservative
    all-60 fallback only when every fleet lookup failed (e.g. network outage),
    never when at least one fleet answered.
    """
    out = set()
    reachable = 0

    def one(entry):
        repo, tpath, rng = entry
        tok = token(tpath)
        res = set()
        status, data, _h = api(tok, "GET", "/repos/" + repo +
                               "/actions/workflows/windows-rdp.yml/runs?per_page=100")
        if status == 403 and isinstance(data, dict) and "suspended" in str(data.get("message", "")).lower():
            return None, "suspended"
        if status != 200 or not isinstance(data, dict):
            return None, "error"
        for r in data.get("workflow_runs", []):
            if r.get("status") not in ("in_progress", "queued", "waiting", "pending", "requested"):
                continue
            m = re.search(r"agent-(\d+)", r.get("display_title") or "")
            if m:
                res.add(int(m.group(1)))
        if not res:
            # API worked but no active run titles matched; treat whole fleet active
            # so we never starve idle agents waiting on known-live RDPs.
            res.update(rng)
        return res, "ok"

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        for res, state in ex.map(one, FLEETS):
            if res:
                out.update(res)
            if state == "ok":
                reachable += 1
    if reachable == 0:
        return set(range(1, 61))
    return out


def build_ref_state(state, tok):
    done_refs = fetch_refs(tok, "done")
    claim_refs = fetch_refs(tok, "claims")
    helper_refs = fetch_refs(tok, "helpers")
    done = set(done_refs.keys())
    prefetch_payloads(state, tok, list(claim_refs.values()))
    helpers_raw = {}
    for rest, sha in helper_refs.items():
        if "/agent-" not in rest:
            continue
        tid, agent_s = rest.rsplit("/agent-", 1)
        if not agent_s.isdigit():
            continue
        helpers_raw.setdefault(tid, {})["agent-" + agent_s] = sha
    # Only need payloads for helper refs on unfinished tasks (or all for cache).
    needed = []
    for tid, hm in helpers_raw.items():
        if tid in done:
            continue
        needed.extend(hm.values())
    prefetch_payloads(state, tok, needed)
    claims = {}
    for tid, sha in claim_refs.items():
        claims[tid] = {"sha": sha, "payload": commit_payload_cached(state, tok, sha)}
    helpers = {}
    for tid, hm in helpers_raw.items():
        if tid in done:
            continue
        helpers[tid] = {
            key: {"sha": sha, "payload": commit_payload_cached(state, tok, sha)}
            for key, sha in hm.items()
        }
    return done, claims, helpers


def refresh_claims_helpers(state, tok, done):
    claim_refs = fetch_refs(tok, "claims")
    helper_refs = fetch_refs(tok, "helpers")
    prefetch_payloads(state, tok, list(claim_refs.values()))
    helpers_raw = {}
    for rest, sha in helper_refs.items():
        if "/agent-" not in rest:
            continue
        tid, agent_s = rest.rsplit("/agent-", 1)
        if not agent_s.isdigit() or tid in done:
            continue
        helpers_raw.setdefault(tid, {})["agent-" + agent_s] = sha
    needed = []
    for _tid, hm in helpers_raw.items():
        needed.extend(hm.values())
    prefetch_payloads(state, tok, needed)
    claims = {tid: {"sha": sha, "payload": commit_payload_cached(state, tok, sha)}
              for tid, sha in claim_refs.items() if tid not in done}
    helpers = {tid: {key: {"sha": sha, "payload": commit_payload_cached(state, tok, sha)}
                     for key, sha in hm.items()}
               for tid, hm in helpers_raw.items()}
    return claims, helpers


def make_commit(tok, tree_sha, payload):
    msg = PREFIX + json.dumps(payload, separators=(",", ":"), sort_keys=True)
    status, data, _h = api(tok, "POST", "/repos/" + PROJECT + "/git/commits",
                           {"message": msg, "tree": tree_sha})
    if status != 201 or not isinstance(data, dict):
        return None
    return data["sha"]


def create_ref(tok, ref, sha):
    status, data, _h = api(tok, "POST", "/repos/" + PROJECT + "/git/refs",
                           {"ref": "refs/heads/" + ref, "sha": sha})
    return status == 201


def update_ref(tok, ref, sha, force=False):
    status, data, _h = api(tok, "PATCH", "/repos/" + PROJECT + "/git/refs/heads/" + ref,
                           {"sha": sha, "force": force})
    return status == 200


def agent_busy(agent, done, claims, helpers):
    for tid, c in claims.items():
        if tid not in done and c["payload"].get("agent") == agent:
            return True
    key = "agent-%d" % agent
    for tid, hm in helpers.items():
        h = hm.get(key)
        if tid not in done and h and h["payload"].get("status") != "done":
            return True
    return False


def deps_done(task, done):
    return all(d in done for d in (task.get("deps") or []))


def claim_open_task(tok, state, tree_sha, agent, tasks, done, claims, helpers):
    candidates = []
    for t in tasks:
        tid = t["id"]
        if tid in done or tid in claims:
            continue
        if not deps_done(t, done):
            continue
        candidates.append(t)
    candidates.sort(key=lambda t: (1 if t["id"].startswith("tam") else 0,
                                   t.get("priority", 50), t["id"]))
    for t in candidates:
        tid = t["id"]
        # cheap fresh check: claim ref absent right now?
        st, _d, _h = api(tok, "GET", "/repos/" + PROJECT + "/git/ref/heads/claims/" + tid, retries=1)
        if st == 200:
            continue
        payload = {
            "task": tid, "agent": agent, "role": "owner", "status": "claimed",
            "progress": 0, "note": "auto-claimed by phone REST dispenser (no-idle directive)",
            "help": "", "ts": now_utc(), "lease_minutes": 480,
        }
        sha = make_commit(tok, tree_sha, payload)
        if not sha:
            continue
        if create_ref(tok, "claims/" + tid, sha):
            claims[tid] = {"sha": sha, "payload": payload}
            return tid
    return None


def helper_score(tid, claim_payload, helpers):
    active_h = sum(1 for v in helpers.get(tid, {}).values()
                   if v["payload"].get("status") != "done")
    explicit = bool(claim_payload.get("help"))
    return active_h - (2 if explicit else 0), active_h, explicit


def assign_helper(tok, state, tree_sha, agent, tasks, done, claims, helpers):
    task_by_id = {t["id"]: t for t in tasks}
    key = "agent-%d" % agent
    # fresh snapshot so we don't race the agent's own next / another dispenser loop
    claims, helpers = refresh_claims_helpers(state, tok, done)
    if agent_busy(agent, done, claims, helpers):
        return None
    candidates = []
    for tid, c in claims.items():
        if tid not in task_by_id:
            continue
        p = c["payload"]
        if p.get("agent") == agent:
            continue
        hm = helpers.get(tid, {})
        if key in hm and hm[key]["payload"].get("status") != "done":
            continue
        score, active_h, explicit = helper_score(tid, p, helpers)
        cap = TAMING_MAX_AUTO_HELPERS if tid.startswith("tam") else MAX_AUTO_HELPERS
        if active_h >= cap:
            continue
        t = task_by_id[tid]
        candidates.append((score, active_h, t.get("priority", 50), tid, t, p))
    candidates.sort(key=lambda x: x[:4])
    for _score, _ah, prio, tid, t, cp in candidates:
        note = ("auto-offered help from phone REST dispenser" if cp.get("help")
                else "auto-joined active task from phone REST dispenser")
        payload = {"task": tid, "agent": agent, "role": "helper", "status": "active",
                   "note": note, "ts": now_utc()}
        existing = (helpers.get(tid) or {}).get(key)
        ref = "helpers/%s/%s" % (tid, key)
        if existing:
            prev = existing.get("payload") or {}
            if prev.get("status") != "done":
                continue
            payload["round"] = int(prev.get("round") or 1) + 1
            payload["previous_note"] = " ".join(str(prev.get("note") or "").split())[:160]
            sha = make_commit_with_parent(tok, tree_sha, payload, existing["sha"])
            if sha and update_ref(tok, ref, sha, force=False):
                helpers.setdefault(tid, {})[key] = {"sha": sha, "payload": payload}
                return tid
        else:
            sha = make_commit(tok, tree_sha, payload)
            if sha and create_ref(tok, ref, sha):
                helpers.setdefault(tid, {})[key] = {"sha": sha, "payload": payload}
                return tid
    return None


def make_commit_with_parent(tok, tree_sha, payload, parent_sha):
    msg = PREFIX + json.dumps(payload, separators=(",", ":"), sort_keys=True)
    status, data, _h = api(tok, "POST", "/repos/" + PROJECT + "/git/commits",
                           {"message": msg, "tree": tree_sha, "parents": [parent_sha]})
    if status != 201 or not isinstance(data, dict):
        return None
    return data["sha"]


def run_once(state):
    tok = token(TOKEN_FILE)
    _main, tree_sha, tasks = fetch_board(state, tok)
    done, claims, helpers = build_ref_state(state, tok)
    active = active_agents()
    active = {a for a in active if a not in RESERVED_AGENTS}
    busy = {a for a in range(1, 61) if agent_busy(a, done, claims, helpers)}
    idle = sorted(a for a in active if a not in busy)
    assigned = []
    remaining = []
    for agent in idle:
        tid = claim_open_task(tok, state, tree_sha, agent, tasks, done, claims, helpers)
        if tid:
            assigned.append("agent-%d->claim %s" % (agent, tid))
        else:
            remaining.append(agent)
    for agent in remaining:
        tid = assign_helper(tok, state, tree_sha, agent, tasks, done, claims, helpers)
        if tid:
            assigned.append("agent-%d->helper %s" % (agent, tid))
        else:
            assigned.append("agent-%d->none" % agent)
    save_state(state)
    if assigned:
        log("active=%d idle=%d assigned: %s" % (len(active), len(idle), ", ".join(assigned)))
    else:
        log("active=%d idle=0 assigned: none" % len(active))
    return assigned


def main():
    once = "--once" in sys.argv
    PID_FILE.write_text(str(pathlib.Path("/proc/self").resolve().name if False else ""))
    try:
        import os
        PID_FILE.write_text(str(os.getpid()))
    except Exception:
        pass
    log("REST task dispenser started" + (" (once)" if once else ""))
    state = load_state()
    while True:
        if STOP_FILE.exists():
            log("stop file present; exiting")
            return
        try:
            run_once(state)
        except Exception as e:
            log("loop error: %s" % e)
            try:
                save_state(state)
            except Exception:
                pass
        if once:
            return
        time.sleep(LOOP_SECONDS)


if __name__ == "__main__":
    main()
