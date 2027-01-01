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
        for name, fut in fut_runs.items():
            try:
                runs = fut.result()
            except Exception:
                runs = None
            if runs is None:
                print(f"snapshot incomplete ({name} runs fetch failed); keeping previous stats.txt",
                      file=sys.stderr)
                return 1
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
    other_tasks = sorted(
        (t for t in remaining if t not in dg_tasks and t not in tam_tasks),
        key=lambda t: str(t["id"]),
    )

    w5_total = sum(1 for t in tasks if re.fullmatch(r"p\d+", str(t["id"])))
    w5_done = sum(1 for tid in done_ids if re.fullmatch(r"p\d+", str(tid)))
    tam_total = sum(1 for t in tasks if str(t["id"]).startswith("tam"))
    tam_done = sum(1 for tid in done_ids if str(tid).startswith("tam"))

    now = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    total_runners = len(active_nums)
    unclaimed = [t["id"] for t in remaining if t["id"] not in owners]
    helper_total = sum(len(v) for v in helpers_by_task.values())

    total_agents = sum(len(rng) for rng in AGENT_RANGES.values())
    lines = []
    lines.append(f"Drunken Goddess PS4 fleet — {now}")
    lines.append(
        f"Progress: {len(done_ids)}/{len(tasks)} done · "
        f"Wave 5 {w5_done}/{w5_total} · Taming {tam_done}/{tam_total}"
    )
    if big_team_tasks:
        big_rows = sum(len(t.get("big_team", {}).get("subtasks", [])) for t in big_team_tasks)
        big_squads = sum(len(t.get("big_team", {}).get("squads", [])) for t in big_team_tasks)
        lines.append(
            f"Big team: {len(big_team_tasks)} parent DG tasks split into {big_rows} subtask rows across {big_squads} squads"
            f" · {helper_total} active subtask agents + {len(owners)} owners"
            f" · {len(idle)} idle runners · {len(unclaimed)} unclaimed board tasks"
        )
    else:
        lines.append(
            f"Active: {len(owners)} tasks ("
            f"{sum(1 for t in dg_tasks if t['id'] in owners)} DG, "
            f"{sum(1 for t in tam_tasks if t['id'] in owners)} Taming)"
            f" · {helper_total} helpers"
            f" · {len(unclaimed)} unclaimed"
        )
    lines.append(
        f"Runners: {total_runners}/{total_agents} active — "
        + " · ".join(
            f"{name} {len(runners[name])}/20" for name in ("fleet1", "fleet2", "canonical")
        )
    )
    if any(failures.values()):
        lines.append(
            "Failed runs (6h): "
            + " · ".join(
                f"{name} {failures[name]}" for name in ("fleet1", "fleet2", "canonical")
            )
        )
    lines.append("")

    def render_tasks(label, items):
        lines.append(f"{label}:")
        if not items:
            lines.append("  (none)")
            return
        for t in items:
            tid = t["id"]
            p = owners.get(tid)
            if not p:
                blocked = [d for d in (t.get("deps") or []) if d not in done_ids]
                why = f"blocked by {','.join(blocked)}" if blocked else "ready, unclaimed"
                lines.append(f"  {tid:<5} — {why}")
                continue
            owner = p.get("agent", "?")
            prog = short_progress(p.get("progress", 0))
            h = sorted(helpers_by_task.get(tid, set()))
            helper_s = (
                f" +{len(h)} subtask agent" if len(h) == 1
                else f" +{len(h)} subtask agents" if h else ""
            )
            runner_warn = ""
            if isinstance(owner, int) and owner not in active_nums:
                runner_warn = " [runner off]"
            note = short_note(p.get("note", ""))
            suffix = f" — {note}" if note else ""
            lines.append(f"  {tid:<5} {prog:>3}%  agent-{owner}{helper_s}{runner_warn}{suffix}")

    def subtask_status(tid, sub):
        agent = sub.get("agent")
        if sub.get("reserved"):
            return "reserved test RDP"
        if sub.get("superseded_by"):
            return f"rotated→{sub['superseded_by']}"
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

    def wrap_entries(prefix, entries, width=150):
        out = []
        cur = prefix
        for entry in entries:
            piece = entry if cur == prefix else " · " + entry
            if cur != prefix and len(cur) + len(piece) > width:
                out.append(cur)
                cur = prefix + entry
            else:
                cur += piece
        if cur.strip():
            out.append(cur)
        return out

    def render_big_team():
        if not big_team_tasks:
            return
        lines.append("")
        lines.append("DG big team (split subtask rows):")
        for t in sorted(big_team_tasks, key=lambda x: str(x["id"])):
            tid = t["id"]
            bt = t.get("big_team", {})
            p = owners.get(tid, {})
            owner = p.get("agent", bt.get("owner", "?"))
            prog = short_progress(p.get("progress", 0))
            subs = bt.get("subtasks", [])
            sqs = bt.get("squads", [])
            squad_txt = ", ".join(f"{sq['id']} {sq['name']} (lead a{sq['lead']})" for sq in sqs)
            lines.append(
                f"  {tid} {prog:>3}%  owner agent-{owner} · {len(subs)} subtask rows · {squad_txt}"
            )
            for sq in sqs:
                entries = []
                for sub in subs:
                    if sub.get("squad") != sq.get("id"):
                        continue
                    entries.append(f"a{sub.get('agent')} {sub.get('row')} {subtask_status(tid, sub)}")
                if entries:
                    lines.append(f"    Squad {sq['id']} (lead a{sq['lead']}) {sq['name']}:")
                    lines.extend(wrap_entries("      ", entries))
            extra_subs = [sub for sub in subs if sub.get("squad") not in {sq.get("id") for sq in sqs}]
            if extra_subs:
                entries = [f"a{sub.get('agent')} {sub.get('row')} {subtask_status(tid, sub)}" for sub in extra_subs]
                lines.extend(wrap_entries(f"    Unassigned squad rows: ", entries))

    render_tasks("DG parent tasks", dg_tasks)
    render_big_team()
    if tam_tasks:
        lines.append("")
        render_tasks("Taming active", tam_tasks)
    if other_tasks:
        lines.append("")
        render_tasks("Other active", other_tasks)

    if helpers_by_task:
        parts = []
        for tid in sorted(
            helpers_by_task, key=lambda x: (not str(x).startswith("tam"), str(x))
        ):
            n = len(helpers_by_task[tid])
            parts.append(f"{tid} {n}")
        lines.append("")
        lines.append(f"Subtask agents by parent: {' · '.join(parts)} ({helper_total} total)")

    offline = sorted(
        a for rng in AGENT_RANGES.values() for a in rng if a not in active_nums
    )
    attention = []
    runner_off = []
    for tid, p in owners.items():
        owner = p.get("agent")
        if isinstance(owner, int) and owner not in active_nums:
            runner_off.append(f"{tid} (agent-{owner})")
    if runner_off:
        attention.append("Task owner runner off: " + ", ".join(sorted(runner_off)))
    if unclaimed:
        attention.append("Unclaimed: " + ", ".join(sorted(unclaimed)))
    if stale_helper_refs:
        attention.append(f"Stale subtask refs (runner off): {stale_helper_refs}")
    if idle:
        groups = []
        for name in ("fleet1", "fleet2", "canonical"):
            ids = [a for a in idle if a in AGENT_RANGES[name]]
            if ids:
                groups.append(f"{name} " + ",".join(str(a) for a in ids))
        attention.append(f"Idle runners ({len(idle)}): " + " · ".join(groups))
    if offline:
        groups = []
        for name in ("fleet1", "fleet2", "canonical"):
            n = sum(1 for a in offline if a in AGENT_RANGES[name])
            groups.append(f"{name} {n}")
        attention.append(
            f"Offline agents ({len(offline)}/{total_agents}): " + " · ".join(groups)
        )
    if attention:
        lines.append("")
        lines.append("Attention:")
        lines.extend("  " + x for x in attention)

    text = "\n".join(lines) + "\n"
    tmp = OUT.with_suffix(".txt.tmp")
    tmp.write_text(text)
    os.replace(tmp, OUT)
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
