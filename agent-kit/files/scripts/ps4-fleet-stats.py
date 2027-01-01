#!/usr/bin/env python3
"""Refresh /var/jb/var/mobile/stats.txt with a short, readable fleet dashboard.

Reads GitHub via REST/GraphQL using account token files (never prints tokens).
"""
import base64
import concurrent.futures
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
PROJECT_OWNER = "aminegold2011-crypto"
PROJECT_NAME = "drunken-goddess-ps4"
TOKENS = {
    "canonical": pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold2011-crypto.token"),
    "fleet1": pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold202-crypto.token"),
    "fleet2": pathlib.Path("/var/jb/var/mobile/DeepSeek/aminegold1970-bot.token"),
}
REPOS = {
    "fleet1": "aminegold202-crypto/drunken-goddess-ps4-fleet1",
    "fleet2": "aminegold1970-bot/drunken-goddess-ps4-fleet2",
    "canonical": "aminegold2011-crypto/drunken-goddess-ps4",
}
REPO_DIR = pathlib.Path(
    os.environ.get("PS4_REPO_DIR", "/var/jb/tmp/opencode/ps4-real-port")
)
OUT = pathlib.Path("/var/jb/var/mobile/stats.txt")
STATE_FILE = pathlib.Path("/var/jb/tmp/opencode/ps4-fleet-stats-state.json")
SHORT_SQUAD_NAMES = {
    "A": "Crash/Boot/Runtime",
    "B": "Build/Packaging/ELF",
    "C": "Verify/Delivery/Truth",
    "D": "Gate/Truth/Blockers/Docs",
    "E": "Slice Integration/Debug",
    "F": "Original-Game Parity/UI/AV/Logic",
}
ACTIVE_RUN_STATES = ("in_progress", "queued", "waiting", "pending", "requested")
AGENT_RANGES = {
    "fleet1": range(1, 21),
    "fleet2": range(21, 41),
    "canonical": range(41, 61),
}


def _token(name):
    return TOKENS[name].read_text().strip()


def request_json(url, token_name, payload=None, timeout=25, attempts=3):
    token = _token(token_name)
    last_err = None
    data = json.dumps(payload).encode() if payload is not None else None
    for attempt in range(attempts):
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "dgps4-stats",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
                return json.loads(raw) if raw.strip() else None
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            if e.code == 404:
                return None
        except Exception as e:
            last_err = str(e)
        if attempt + 1 < attempts:
            time.sleep(1.5 * (attempt + 1))
    print(f"api warning: {url}: {last_err}", file=sys.stderr)
    return None


def api(token_name, path, timeout=25, attempts=3):
    return request_json(
        "https://api.github.com" + path,
        token_name,
        timeout=timeout,
        attempts=attempts,
    )


def graphql(query, variables, timeout=30, attempts=3):
    return request_json(
        "https://api.github.com/graphql",
        "canonical",
        payload={"query": query, "variables": variables},
        timeout=timeout,
        attempts=attempts,
    )


def load_tasks():
    try:
        raw = subprocess.check_output(
            ["git", "-C", str(REPO_DIR), "show", "origin/main:board/tasks.json"],
            stderr=subprocess.DEVNULL,
            timeout=15,
        )
        data = json.loads(raw)
    except Exception:
        try:
            data = json.loads((REPO_DIR / "board/tasks.json").read_text())
        except Exception:
            content = api("canonical", f"/repos/{PROJECT}/contents/board/tasks.json?ref=main")
            if not (isinstance(content, dict) and content.get("content")):
                raise
            data = json.loads(base64.b64decode(content["content"]).decode("utf-8"))
    return data.get("tasks", data) if isinstance(data, dict) else data


def done_refs():
    data = api("canonical", f"/repos/{PROJECT}/git/matching-refs/heads/done")
    if data is None:
        return None
    prefix = "refs/heads/done/"
    return [r.get("ref", "")[len(prefix):] for r in data if r.get("ref", "").startswith(prefix)]


def parse_fleet_message(msg):
    if not msg or "FLEET " not in msg:
        return {}
    try:
        return json.loads(msg.split("FLEET ", 1)[1])
    except Exception:
        return {}


def iso_to_epoch(ts):
    try:
        return int(
            (
                datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
                - datetime.datetime(1970, 1, 1)
            ).total_seconds()
        )
    except Exception:
        return 0


def fetch_ref_commits(prefix, max_pages=10):
    """Return [(name, epoch, FLEET payload)] for refs under refs/heads/<prefix>/."""
    query = (
        "query($owner:String!,$name:String!,$prefix:String!,$cursor:String){"
        "repository(owner:$owner,name:$name){"
        "refs(refPrefix:$prefix,first:100,after:$cursor){"
        "pageInfo{hasNextPage endCursor}"
        "nodes{name target{... on Commit{committedDate message}}}}}}"
    )
    ref_prefix = f"refs/heads/{prefix}/"
    items = []
    cursor = None
    for _page in range(max_pages):
        data = graphql(
            query,
            {
                "owner": PROJECT_OWNER,
                "name": PROJECT_NAME,
                "prefix": ref_prefix,
                "cursor": cursor,
            },
        )
        if not data:
            return None
        if data.get("errors"):
            print(f"graphql warning: {data['errors'][:1]}", file=sys.stderr)
            return None
        repo = (data.get("data") or {}).get("repository") or {}
        refs = repo.get("refs") or {}
        for node in refs.get("nodes") or []:
            target = node.get("target") or {}
            msg = target.get("message", "")
            items.append(
                (
                    node.get("name", ""),
                    iso_to_epoch(target.get("committedDate", "")),
                    parse_fleet_message(msg),
                )
            )
        page = refs.get("pageInfo") or {}
        if not page.get("hasNextPage"):
            break
        cursor = page.get("endCursor")
    return items


def workflow_runs(token_name, repo):
    data = api(
        token_name,
        f"/repos/{repo}/actions/workflows/windows-rdp.yml/runs?per_page=100",
        timeout=25,
        attempts=3,
    )
    if not isinstance(data, dict):
        return None
    return data.get("workflow_runs", [])


def short_note(value, limit=50):
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,.;:-")
    return cut + "…"


def short_progress(value):
    try:
        return int(float(value))
    except Exception:
        return 0


def main():
    tasks = load_tasks()
    task_ids = {t["id"] for t in tasks}

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        fut_done = ex.submit(done_refs)
        fut_claims = ex.submit(fetch_ref_commits, "claims")
        fut_helpers = ex.submit(fetch_ref_commits, "helpers")
        fut_runs = {
            name: ex.submit(workflow_runs, name, repo)
            for name, repo in REPOS.items()
        }

        try:
            done_raw = fut_done.result()
            claim_items = fut_claims.result()
            helper_items = fut_helpers.result()
        except Exception as exc:
            print(f"snapshot fetch failed: {exc}", file=sys.stderr)
            return 1
        if done_raw is None or claim_items is None or helper_items is None:
            print("snapshot incomplete (GitHub fetch failed); keeping previous stats.txt",
                  file=sys.stderr)
            return 1
        done_ids = {tid for tid in done_raw if tid in task_ids}
        if not done_ids:
            print("snapshot rejected (0 done refs); keeping previous stats.txt",
                  file=sys.stderr)
            return 1
        runs_by_name = {}
        unavailable_runners = set()
        for name, fut in fut_runs.items():
            try:
                runs = fut.result()
            except Exception:
                runs = None
            if runs is None:
                if name == "canonical":
                    print(f"snapshot incomplete ({name} runs fetch failed); keeping previous stats.txt",
                          file=sys.stderr)
                    return 1
                # 2027-01-01: fleet1/fleet2 GitHub accounts suspended (403) -> runner list
                # unavailable, but keep stats.txt fresh from the canonical fleet instead.
                unavailable_runners.add(name)
                runs_by_name[name] = []
                continue
            runs_by_name[name] = runs

    # Owners from claims/<task> (open tasks only).
    owners = {}
    for name, ts, payload in claim_items:
        tid = name.strip("/")
        if tid not in task_ids or tid in done_ids:
            continue
        p = dict(payload or {})
        if p.get("agent") is not None:
            try:
                p["agent"] = int(p["agent"])
            except Exception:
                pass
        owners[tid] = p

    # Active runners + recent failures per fleet.
    runners = {}
    failures = {}
    cutoff = datetime.datetime.utcnow() - datetime.timedelta(hours=6)
    for name in ("fleet1", "fleet2", "canonical"):
        runs = runs_by_name.get(name, [])
        active = [r for r in runs if r.get("status") in ACTIVE_RUN_STATES]
        nums = set()
        for r in active:
            m = re.search(r"agent-(\d+)", r.get("display_title", "") or "")
            if m:
                nums.add(int(m.group(1)))
        runners[name] = nums
        recent_fail = 0
        for r in runs:
            if r.get("conclusion") != "failure":
                continue
            ts = r.get("created_at") or ""
            try:
                dt = datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
            except ValueError:
                continue
            if dt >= cutoff:
                recent_fail += 1
        failures[name] = recent_fail

    active_nums = set().union(*runners.values()) if runners else set()
    owner_agents = {
        p["agent"] for p in owners.values() if isinstance(p.get("agent"), int)
    }

    # Helpers: keep one current assignment per running, non-owner agent.
    # The newest non-done helper ref wins; when timestamps tie, higher progress wins.
    newest_helper = {}
    stale_helper_refs = 0
    for name, ts, hp in helper_items:
        if "/agent-" not in name:
            continue
        tid, agent_s = name.rsplit("/agent-", 1)
        tid = tid.strip("/")
        if tid not in task_ids or tid in done_ids:
            continue
        try:
            agent = int(agent_s)
        except ValueError:
            continue
        if hp.get("status") == "done":
            continue
        if agent not in active_nums:
            stale_helper_refs += 1
            continue
        if agent in owner_agents:
            continue
        cand = (ts, short_progress(hp.get("progress", 0)), tid, agent, hp)
        prev = newest_helper.get(agent)
        if prev is None or cand[:3] > prev[:3]:
            newest_helper[agent] = cand

    helpers_by_task = {}
    for ts, prog, tid, agent, hp in newest_helper.values():
        helpers_by_task.setdefault(tid, set()).add(agent)

    # Latest helper ref per (agent, task), including done rows, for split-row status.
    latest_helper_for_task = {}
    for name, ts, hp in helper_items:
        if "/agent-" not in name:
            continue
        tid, agent_s = name.rsplit("/agent-", 1)
        tid = tid.strip("/")
        try:
            agent = int(agent_s)
        except ValueError:
            continue
        key = (agent, tid)
        prev = latest_helper_for_task.get(key)
        if prev is None or ts >= prev[0]:
            latest_helper_for_task[key] = (ts, hp or {})

    latest_agent_helper = {}
    for (agent, _tid), (ts, hp) in latest_helper_for_task.items():
        prev = latest_agent_helper.get(agent)
        if prev is None or ts >= prev[0]:
            latest_agent_helper[agent] = (ts, hp)

    # Big-team split metadata lives on the parent board task (p93/p95).
    big_team_tasks = [
        t for t in tasks if isinstance(t.get("big_team"), dict)
    ]

    # Assign agents to their current role.
    agent_task = {}
    for tid, p in owners.items():
        if isinstance(p.get("agent"), int):
            agent_task[p["agent"]] = (tid, p, "owner")
    for tid, agents in helpers_by_task.items():
        for a in agents:
            if a not in agent_task:
                agent_task[a] = (tid, {"agent": a, "progress": 0}, "helper")
    reserved_idle = []
    idle = sorted(a for a in active_nums if a not in agent_task)

    remaining = [t for t in tasks if t["id"] not in done_ids]
    dg_tasks = sorted(
        (t for t in remaining if re.fullmatch(r"p\d+", str(t["id"]))),
        key=lambda t: int(t["id"][1:]),
    )
    tam_tasks = sorted(
        (t for t in remaining if str(t["id"]).startswith("tam")),
        key=lambda t: str(t["id"]),
    )
    par_tasks = sorted(
        (t for t in remaining if re.fullmatch(r"par\d+", str(t["id"]))),
        key=lambda t: str(t["id"]),
    )
    other_tasks = sorted(
        (t for t in remaining if t not in dg_tasks and t not in tam_tasks and t not in par_tasks),
        key=lambda t: str(t["id"]),
    )

    w5_total = sum(1 for t in tasks if re.fullmatch(r"p\d+", str(t["id"])))
    w5_done = sum(1 for tid in done_ids if re.fullmatch(r"p\d+", str(tid)))
    tam_total = sum(1 for t in tasks if str(t["id"]).startswith("tam"))
    tam_done = sum(1 for tid in done_ids if str(tid).startswith("tam"))
    par_total = sum(1 for t in tasks if re.fullmatch(r"par\d+", str(t["id"])))
    par_done = sum(1 for tid in done_ids if re.fullmatch(r"par\d+", str(tid)))
    dg_total = sum(1 for t in tasks if not str(t["id"]).startswith("tam"))
    dg_done = sum(1 for tid in done_ids if not str(tid).startswith("tam"))

    now = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    total_runners = len(active_nums)
    unclaimed = [t["id"] for t in remaining if t["id"] not in owners]
    helper_total = sum(len(v) for v in helpers_by_task.values())

    total_agents = sum(len(rng) for rng in AGENT_RANGES.values())
    lines = []
    lines.append(f"Drunken Goddess PS4 fleet — {now}")
    # Never mix the two games' progress counters: each game reports its own percent + done/total.
    def pct_str(done, total):
        return f"{100.0 * done / total:.1f}%" if total else "0.0%"

    progress_bits = []
    if dg_total:
        progress_bits.append(f"DG {pct_str(dg_done, dg_total)} ({dg_done}/{dg_total} done)")
    if tam_total:
        progress_bits.append(f"Taming {pct_str(tam_done, tam_total)} ({tam_done}/{tam_total} done)")
    lines.append("Progress: " + " · ".join(progress_bits))
    dg_detail = []
    if w5_total:
        dg_detail.append(f"Wave 5 {pct_str(w5_done, w5_total)} ({w5_done}/{w5_total})")
    if par_total:
        dg_detail.append(f"Parity {pct_str(par_done, par_total)} ({par_done}/{par_total})")
    if dg_detail:
        lines.append("DG milestones: " + " · ".join(dg_detail))
    owner_agent_count = len(
        {p.get("agent") for p in owners.values() if isinstance(p.get("agent"), int)}
    )
    helper_agent_count = len({a for agents in helpers_by_task.values() for a in agents})
    if big_team_tasks or par_total:
        reserved_bit = f" + {len(reserved_idle)} reserved" if reserved_idle else ""
        lines.append(
            f"Team: {owner_agent_count} owners + {helper_agent_count} helpers + {len(idle)} idle{reserved_bit} = "
            f"{owner_agent_count + helper_agent_count + len(idle) + len(reserved_idle)}/{total_agents}"
        )
    else:
        lines.append(
            f"Active: {owner_agent_count} owners · {helper_agent_count} helpers · {len(unclaimed)} unclaimed"
        )
    runner_bits = []
    for name in ("fleet1", "fleet2", "canonical"):
        if name in unavailable_runners:
            runner_bits.append(f"{name} n/a (account suspended)")
        else:
            runner_bits.append(f"{name} {len(runners[name])}/20")
    lines.append(f"Runners: {total_runners}/{total_agents} active — " + " · ".join(runner_bits))
    if any(failures.values()):
        lines.append(
            "Failed runs (6h): "
            + " · ".join(
                f"{name} {failures[name]}" for name in ("fleet1", "fleet2", "canonical")
            )
        )
    lines.append("")

    def subtask_status(tid, sub):
        agent = sub.get("agent")
        if sub.get("reserved"):
            return "reserved test RDP"
        if sub.get("superseded_by"):
            return f"rotated->{sub['superseded_by']}"
        if not isinstance(agent, int):
            return "unassigned"
        rec = latest_helper_for_task.get((agent, tid))
        if rec is None:
            return "no ref"
        hp = rec[1] or {}
        if hp.get("status") == "done":
            return "done"
        prog = short_progress(hp.get("progress", 0))
        if hp.get("progress") is not None:
            return f"{prog}%" if agent in active_nums else f"{prog}% runner-off"
        return "active" if agent in active_nums else "runner-off"

    def wrap_entries(prefix, entries, width=100):
        out = []
        cur = prefix
        for entry in entries:
            piece = entry if cur == prefix else " · " + entry
            if cur != prefix and len(cur) + len(piece) > width:
                out.append(cur)
                cur = "    " + entry
            else:
                cur += piece
        if cur.strip():
            out.append(cur)
        return out

    def squad_short(sq):
        return SHORT_SQUAD_NAMES.get(sq.get("id"), sq.get("name", ""))

    def render_big_team():
        if not big_team_tasks:
            return
        lines.append("DG big team:")
        for t in sorted(big_team_tasks, key=lambda x: str(x["id"])):
            tid = t["id"]
            bt = t.get("big_team", {})
            p = owners.get(tid, {})
            owner = p.get("agent", bt.get("owner", "?"))
            if tid in done_ids:
                lines.append(f"{tid} 100% done owner a{owner} (task completed)")
                continue
            prog = short_progress(p.get("progress", 0))
            warn = " [runner off]" if isinstance(owner, int) and owner not in active_nums else ""
            lines.append(f"{tid} {prog}% owner a{owner}{warn}")
            sqs = bt.get("squads", [])
            for sq in sqs:
                entries = []
                done = reserved = rotated = off = 0
                for sub in bt.get("subtasks", []):
                    if sub.get("squad") != sq.get("id"):
                        continue
                    if sub.get("reserved"):
                        reserved += 1
                        continue
                    if sub.get("superseded_by"):
                        rotated += 1
                        continue
                    agent = sub.get("agent")
                    rec = latest_helper_for_task.get((agent, tid))
                    if rec is None:
                        continue
                    hp = rec[1] or {}
                    if hp.get("status") == "done":
                        done += 1
                        continue
                    if not isinstance(agent, int) or agent not in active_nums:
                        off += 1
                        continue
                    if hp.get("progress") is not None:
                        entries.append(f"a{agent} {short_progress(hp.get('progress', 0))}%")
                    else:
                        entries.append(f"a{agent} act")
                extra = []
                if done:
                    extra.append(f"done {done}")
                if reserved:
                    extra.append(f"reserved {reserved}")
                if rotated:
                    extra.append(f"rotated {rotated}")
                if off:
                    extra.append(f"off {off}")
                prefix = f"  {sq['id']} {squad_short(sq)} a{sq['lead']}: "
                if entries:
                    wrapped = wrap_entries(prefix, entries)
                    if extra:
                        wrapped[-1] += f" · {', '.join(extra)}"
                    lines.extend(wrapped)
                else:
                    state = ", ".join(extra) if extra else "none active"
                    lines.append(f"  {sq['id']} {squad_short(sq)} a{sq['lead']}: {state}")

    def compact_unowned(items):
        """Return one-line strings for unowned tasks, collapsing same blocked reason."""
        whys = []
        for t in items:
            blocked = [d for d in (t.get("deps") or []) if d not in done_ids]
            why = f"blocked by {','.join(blocked)}" if blocked else "ready"
            whys.append((t["id"], why))
        if whys and len(set(w for _, w in whys)) == 1 and len(whys) > 1:
            return [f"{whys[0][0]}–{whys[-1][0]} {whys[0][1]}"]
        return [f"{tid} {why}" for tid, why in whys]

    def render_owned_or_compact(label, items):
        if not items:
            return
        parts = []
        for t in items:
            tid = t["id"]
            p = owners.get(tid)
            if not p:
                parts.append((tid, None, t))
            else:
                parts.append((tid, p, t))
        if all(p is None for _, p, _ in parts):
            for sentence in compact_unowned(items):
                lines.append(f"{label}: {sentence}")
            return
        lines.append(f"{label}:")
        for tid, p, t in parts:
            if p is None:
                why = "blocked by " + ",".join(d for d in (t.get("deps") or []) if d not in done_ids) if any(d not in done_ids for d in (t.get("deps") or [])) else "ready, unclaimed"
                lines.append(f"  {tid} — {why}")
                continue
            owner = p.get("agent", "?")
            prog = short_progress(p.get("progress", 0))
            h = sorted(helpers_by_task.get(tid, set()))
            helper_s = f" +{len(h)} agents" if h else ""
            runner_warn = " [runner off]" if isinstance(owner, int) and owner not in active_nums else ""
            lines.append(f"  {tid} {prog}% owner a{owner}{helper_s}{runner_warn}")

    def render_parity():
        if not par_total:
            return
        if not par_tasks:
            return
        entries = []
        for t in par_tasks:
            tid = t["id"]
            p = owners.get(tid)
            if not p:
                blocked = [d for d in (t.get("deps") or []) if d not in done_ids]
                entries.append(f"{tid} blocked({','.join(blocked)})" if blocked else f"{tid} unclaimed")
                continue
            owner = p.get("agent", "?")
            prog = short_progress(p.get("progress", 0))
            h = sorted(helpers_by_task.get(tid, set()))
            s = f"{tid} a{owner} {prog}%"
            if h:
                s += f" +{len(h)}"
            if isinstance(owner, int) and owner not in active_nums:
                s += " [off]"
            entries.append(s)
        lines.append(f"Parity par01-par{par_total:02d} ({par_done}/{par_total} done):")
        for ln in wrap_entries("  ", entries, width=110):
            lines.append(ln)

    render_big_team()
    render_parity()
    render_owned_or_compact("Taming", tam_tasks)
    render_owned_or_compact("DG other", other_tasks)

    blocked_tasks = [
        t["id"] for t in remaining
        if t["id"] not in owners and any(d not in done_ids for d in (t.get("deps") or []))
    ]
    ready_unclaimed = [tid for tid in unclaimed if tid not in blocked_tasks]

    offline = sorted(
        a for rng in AGENT_RANGES.values() for a in rng if a not in active_nums
    )
    attention = []
    runner_off = []
    for tid, p in owners.items():
        owner = p.get("agent")
        if isinstance(owner, int) and owner not in active_nums:
            runner_off.append(f"{tid} a{owner}")
    if runner_off:
        attention.append("Owner runner off: " + ", ".join(sorted(runner_off)))
    if ready_unclaimed:
        attention.append("Ready unclaimed: " + ", ".join(sorted(ready_unclaimed)))
    if stale_helper_refs:
        attention.append(f"Stale refs (runner off): {stale_helper_refs}")
    if idle:
        attention.append(f"Idle ({len(idle)}): " + ", ".join(f"a{a}" for a in idle))
    if reserved_idle:
        attention.append("Reserved test RDP: " + ", ".join(f"a{a}" for a in reserved_idle))
    if offline:
        groups = []
        for name in ("fleet1", "fleet2", "canonical"):
            n = sum(1 for a in offline if a in AGENT_RANGES[name])
            groups.append(f"{name} {n}")
        attention.append(f"Offline ({len(offline)}/{total_agents}): " + " · ".join(groups))
    if attention:
        lines.append("")
        lines.extend(attention)

    text = "\n".join(lines) + "\n"

    # Rewrite stats.txt only when a progress percentage increases or a task completes.
    # Baseline is still refreshed every poll so a reassigned row counts from its new %.
    progress_now = {}
    for a, (_tid, p, _role) in agent_task.items():
        progress_now[str(a)] = short_progress(p.get("progress", 0))
    for a, (_ts, hp) in latest_agent_helper.items():
        if agent_task.get(a, (None, None, "helper"))[2] == "owner":
            continue
        hp = hp or {}
        prog = 100 if hp.get("status") == "done" else short_progress(hp.get("progress", 0))
        if prog > progress_now.get(str(a), 0):
            progress_now[str(a)] = prog
    state = {}
    try:
        state = json.loads(STATE_FILE.read_text())
    except Exception:
        state = {}
    prev_prog = state.get("progress") or {}
    prev_done = state.get("done")
    increased = any(float(v) > float(prev_prog.get(k, 0)) for k, v in progress_now.items())
    done_up = prev_done is None or len(done_ids) > prev_done
    force = "--force" in sys.argv[1:]
    should_write = force or (not OUT.exists()) or increased or done_up or not state
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps({"progress": progress_now, "done": len(done_ids), "ts": now}, indent=1))
    except OSError:
        pass
    if should_write:
        tmp = OUT.with_suffix(".txt.tmp")
        tmp.write_text(text)
        os.replace(tmp, OUT)
        print(text, end="")
    else:
        print(f"(stats.txt unchanged: no +% since last write; done={len(done_ids)} agents={len(progress_now)})\n", end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
