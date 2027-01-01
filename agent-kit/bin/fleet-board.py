#!/usr/bin/env python3
"""Shared 60-agent task board for the Drunken Goddess PS4 port.

The board lives in the main project git repository as lightweight marker refs:
  refs/heads/claims/<task>                 active claim by one agent
  refs/heads/helpers/<task>/agent-<N>      active/finished helper on a task
  refs/heads/done/<task>                   completed task record
Task definitions live in board/tasks.json on main.

Every marker ref points at a commit whose message starts with `FLEET ` followed
by one line of compact JSON.  Commits reuse the main tree, so refs are tiny and
all reads/writes use plain git (no GitHub REST rate limits).  Claims are atomic
because the first `git push origin <sha>:refs/heads/claims/<task>` wins; later
pushes are rejected as non-fast-forward.

Usage (run inside the agent workspace; requires repo clone at ./repo):
  python bin/fleet-board.py list [--json]
  python bin/fleet-board.py show <task>
  python bin/fleet-board.py next --agent N [--json]
  python bin/fleet-board.py claim <task> --agent N [--note TEXT]
  python bin/fleet-board.py progress <task> <pct> --agent N [--note TEXT]
  python bin/fleet-board.py request-help <task> --agent N --note TEXT
  python bin/fleet-board.py clear-help <task> --agent N
  python bin/fleet-board.py offer-help <task> --agent N [--note TEXT]
  python bin/fleet-board.py helper-progress <task> <pct> --agent N [--note TEXT]
  python bin/fleet-board.py helper-done <task> --agent N [--note TEXT]
  python bin/fleet-board.py done <task> --agent N --note TEXT [--branch BRANCH]
  python bin/fleet-board.py release <task> --agent N [--note TEXT]
  python bin/fleet-board.py my --agent N [--json]
  python bin/fleet-board.py watchdog-info --agent N
  python bin/fleet-board.py stats

Environment:
  DG_PROJECT_REPO   owner/name of the main repo (default aminegold2011-crypto/drunken-goddess-ps4)
  DG_REPO_DIR       local clone path (default ./repo)
  PROJECT_TOKEN     token used by the repo's git credential helper (never printed)
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_REPO = "aminegold2011-crypto/drunken-goddess-ps4"
TASK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
PREFIX = "FLEET "
LEASE_MINUTES = 480
TASK_REPORT_MIN_BYTES = 900
HELPER_REPORT_MIN_BYTES = 400
# 2026-12-31 user directive: all 60 agents work the remaining DG slices (p93/p95)
# plus the Taming follow-ups once p95 unlocks them; allow every idle agent to auto-join.
MAX_AUTO_HELPERS = 60
TAMING_MAX_AUTO_HELPERS = 8  # 2027-01-01: Taming active again after p95 (tam07-tam11); allow helpers per tam task
REQUIRED_REPORT_HEADINGS = ("## Summary", "## Changes", "## Verification")


def now_utc() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(value: str):
    try:
        return _dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_dt.timezone.utc)
    except Exception:
        return None


def repo_dir() -> Path:
    raw = os.environ.get("DG_REPO_DIR") or os.path.join(os.getcwd(), "repo")
    return Path(raw).resolve()


def run_git(args, cwd=None, check=True, input_text=None, env_extra=None):
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.setdefault("GIT_AUTHOR_NAME", "dg-fleet-agent")
    env.setdefault("GIT_AUTHOR_EMAIL", "fleet@users.noreply.github.com")
    env.setdefault("GIT_COMMITTER_NAME", "dg-fleet-agent")
    env.setdefault("GIT_COMMITTER_EMAIL", "fleet@users.noreply.github.com")
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(
        ["git"] + list(args),
        cwd=str(cwd or repo_dir()),
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed ({proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}")
    return proc


def decode_msg(text: str):
    payload = None
    for line in (text or "").splitlines():
        if line.startswith(PREFIX):
            try:
                payload = json.loads(line[len(PREFIX):])
            except Exception:
                payload = None
    return payload


def commit_payload(sha: str, cwd: Path):
    proc = run_git(["log", "-1", "--format=%B", sha], cwd=cwd, check=False)
    if proc.returncode != 0:
        return None
    return decode_msg(proc.stdout)


def fetch_board(cwd: Path):
    """Fetch task definitions and all board marker refs from origin."""
    run_git(["fetch", "--no-tags", "origin", "+refs/heads/main:refs/remotes/origin/main"], cwd=cwd)
    # Marker refs may not exist yet; fetch each namespace separately and ignore
    # 'couldn't find remote ref' style failures.
    for ns in ("claims", "done", "helpers"):
        run_git(
            ["fetch", "--no-tags", "--prune", "origin",
             f"+refs/heads/{ns}/*:refs/remotes/origin/{ns}/*"],
            cwd=cwd, check=False,
        )


def load_tasks(cwd: Path):
    proc = run_git(["show", "refs/remotes/origin/main:board/tasks.json"], cwd=cwd, check=False)
    if proc.returncode != 0:
        return []
    try:
        data = json.loads(proc.stdout)
    except Exception:
        return []
    tasks = data.get("tasks", []) if isinstance(data, dict) else []
    return [t for t in tasks if isinstance(t, dict) and t.get("id")]


def list_refs(cwd: Path, prefix: str):
    proc = run_git(["for-each-ref", "--format=%(refname)", f"refs/remotes/origin/{prefix}"], cwd=cwd, check=False)
    return [x.strip() for x in proc.stdout.splitlines() if x.strip()]


def read_board(cwd: Path):
    fetch_board(cwd)
    tasks = load_tasks(cwd)
    done = {}
    for ref in list_refs(cwd, "done"):
        tid = ref.split("refs/remotes/origin/done/", 1)[-1]
        sha = run_git(["rev-parse", ref], cwd=cwd, check=False).stdout.strip()
        done[tid] = {"sha": sha, "payload": commit_payload(sha, cwd) or {}}
    claims = {}
    for ref in list_refs(cwd, "claims"):
        tid = ref.split("refs/remotes/origin/claims/", 1)[-1]
        sha = run_git(["rev-parse", ref], cwd=cwd, check=False).stdout.strip()
        claims[tid] = {"sha": sha, "payload": commit_payload(sha, cwd) or {}}
    helpers = {}
    for ref in list_refs(cwd, "helpers"):
        rest = ref.split("refs/remotes/origin/helpers/", 1)[-1]
        parts = rest.split("/")
        if len(parts) != 2 or not parts[1].startswith("agent-"):
            continue
        tid, agent_s = parts[0], parts[1]
        sha = run_git(["rev-parse", ref], cwd=cwd, check=False).stdout.strip()
        helpers.setdefault(tid, {})[agent_s] = {"sha": sha, "payload": commit_payload(sha, cwd) or {}}
    return {"tasks": tasks, "done": done, "claims": claims, "helpers": helpers}


def task_state(board, task):
    tid = task["id"]
    if tid in board["done"]:
        return "done"
    if tid in board["claims"]:
        return "claimed"
    return "open"


def deps_done(board, task):
    deps = task.get("deps") or []
    return all(d in board["done"] for d in deps)


def make_commit(cwd: Path, payload: dict, parents=None):
    tree = run_git(["rev-parse", "refs/remotes/origin/main^{tree}"], cwd=cwd).stdout.strip()
    msg = PREFIX + json.dumps(payload, separators=(",", ":"), sort_keys=True)
    args = ["commit-tree", tree]
    for p in parents or []:
        args += ["-p", p]
    args += ["-m", msg]
    return run_git(args, cwd=cwd).stdout.strip()


def push_ref(cwd: Path, sha: str, ref: str, force=False):
    args = ["push", "origin", f"{sha}:{ref}"]
    if force:
        args.insert(2, "--force")
    proc = run_git(args, cwd=cwd, check=False)
    return proc.returncode == 0, (proc.stderr or proc.stdout or "").strip()


def delete_remote_ref(cwd: Path, ref: str):
    return run_git(["push", "origin", "--delete", ref], cwd=cwd, check=False)


def refresh_tracking(cwd: Path, ns: str, name: str):
    # Optional: local tracking refs update only on fetch; reads always refetch.
    return None


def find_task(tasks, tid):
    for t in tasks:
        if t["id"] == tid:
            return t
    return None


def ensure_agent_arg(args):
    agent = getattr(args, "agent", None)
    if agent is None:
        env_agent = os.environ.get("DG_AGENT_NUMBER", "").strip()
        if env_agent.isdigit():
            agent = int(env_agent)
    if not agent or agent < 1 or agent > 60:
        raise SystemExit("--agent N (1..60) is required")
    return int(agent)


def check_task_id(tid):
    if not TASK_ID_RE.match(tid or ""):
        raise SystemExit(f"invalid task id: {tid!r}")


def cmd_list(args):
    cwd = repo_dir()
    board = read_board(cwd)
    rows = []
    for t in board["tasks"]:
        st = task_state(board, t)
        claim = board["claims"].get(t["id"], {}).get("payload", {})
        done = board["done"].get(t["id"], {}).get("payload", {})
        helpers = board["helpers"].get(t["id"], {})
        active_helpers = sorted(k for k, v in helpers.items() if (v.get("payload") or {}).get("status") != "done")
        row = {
            "id": t["id"],
            "title": t.get("title", ""),
            "priority": t.get("priority", 50),
            "area": t.get("area", ""),
            "state": st,
            "deps_ok": deps_done(board, t),
            "deps": t.get("deps") or [],
            "owner": claim.get("agent"),
            "progress": claim.get("progress", 0) if st == "claimed" else (100 if st == "done" else 0),
            "note": claim.get("note", ""),
            "help": claim.get("help", ""),
            "helpers": active_helpers,
            "completed_by": done.get("agent"),
            "completed_note": done.get("note", ""),
            "branch": done.get("branch", ""),
        }
        rows.append(row)
    rows.sort(key=lambda r: (r["priority"], r["id"]))
    if args.json:
        print(json.dumps({"tasks": rows, "counts": counts(board)}, indent=2))
        return 0
    if not rows:
        print("(no tasks defined yet)")
        return 0
    print(f"{'ID':<16} {'STATE':<8} {'OWNER':<6} {'%':>4} {'PRI':>3} {'HELP':<4} {'DEPS':<4} TITLE")
    for r in rows:
        owner = f"a{r['owner']}" if r["owner"] else ""
        help_s = "HELP" if r["help"] else ""
        deps_s = "ok" if r["deps_ok"] else "wait"
        print(f"{r['id']:<16} {r['state']:<8} {owner:<6} {r['progress']:>4} {r['priority']:>3} {help_s:<4} {deps_s:<4} {r['title']}")
    c = counts(board)
    print(f"-- open={c['open']} claimed={c['claimed']} done={c['done']} help={c['help']} helpers={c['helpers']} total={c['total']}")
    return 0


def counts(board):
    c = {"open": 0, "claimed": 0, "done": 0, "help": 0, "helpers": 0, "total": len(board["tasks"])}
    for t in board["tasks"]:
        st = task_state(board, t)
        c[st] += 1
        if st == "claimed":
            c["help"] += 1 if board["claims"].get(t["id"], {}).get("payload", {}).get("help") else 0
            c["helpers"] += len(board["helpers"].get(t["id"], {}))
    return c


def cmd_show(args):
    cwd = repo_dir()
    check_task_id(args.task)
    board = read_board(cwd)
    t = find_task(board["tasks"], args.task)
    if not t:
        print(f"task not found: {args.task}", file=sys.stderr)
        return 1
    state = task_state(board, t)
    claim = board["claims"].get(args.task, {}).get("payload")
    done = board["done"].get(args.task, {}).get("payload")
    helpers = {k: v.get("payload") for k, v in board["helpers"].get(args.task, {}).items()}
    out = {"task": t, "state": state, "deps_ok": deps_done(board, t), "claim": claim, "done": done, "helpers": helpers}
    if args.json:
        print(json.dumps(out, indent=2, sort_keys=True))
        return 0
    print(f"TASK {t['id']} — {t.get('title','')}  [{state}]")
    print(f"priority={t.get('priority',50)} area={t.get('area','')} deps={t.get('deps') or []} deps_ok={deps_done(board,t)}")
    if t.get("files"):
        print("files:", ", ".join(t["files"]))
    if t.get("brief"):
        print("\n" + t["brief"].strip())
    if t.get("acceptance"):
        print("\nACCEPTANCE:\n" + t["acceptance"].strip())
    if claim:
        print("\nCLAIM:", json.dumps(claim, indent=2, sort_keys=True))
    if helpers:
        print("\nHELPERS:")
        for aid, hp in sorted(helpers.items()):
            print(f"  {aid}: {json.dumps(hp, sort_keys=True)}")
    if done:
        print("\nDONE:", json.dumps(done, indent=2, sort_keys=True))
    if t.get("spec"):
        p = run_git(["show", f"refs/remotes/origin/main:{t['spec']}"], cwd=cwd, check=False)
        if p.returncode == 0:
            print("\n--- spec: " + t["spec"] + " ---\n" + p.stdout)
    return 0


def do_claim(cwd: Path, board, tid: str, agent: int, note: str = ""):
    if not find_task(board["tasks"], tid):
        return False, f"task not found: {tid}"
    if tid in board["done"]:
        return False, f"task already done: {tid}"
    if tid in board["claims"]:
        owner = board["claims"][tid]["payload"].get("agent")
        if owner == agent:
            return True, "already-owner"
        return False, f"already claimed by agent-{owner}"
    missing_deps = [d for d in (find_task(board["tasks"], tid).get("deps") or []) if d not in board["done"]]
    if missing_deps:
        return False, f"dependencies not done: {', '.join(missing_deps)}"
    payload = {
        "task": tid, "agent": agent, "role": "owner", "status": "claimed",
        "progress": 0, "note": note or "claimed", "help": "", "ts": now_utc(),
        "lease_minutes": LEASE_MINUTES,
    }
    sha = make_commit(cwd, payload)
    ok, msg = push_ref(cwd, sha, f"refs/heads/claims/{tid}")
    if not ok:
        return False, msg.splitlines()[-1] if msg else "push rejected (already claimed)"
    return True, sha


def cmd_claim(args):
    cwd = repo_dir()
    tid = args.task
    check_task_id(tid)
    agent = ensure_agent_arg(args)
    board = read_board(cwd)
    if tid in board["claims"] and board["claims"][tid]["payload"].get("agent") == agent:
        print(f"agent-{agent} already owns claim {tid} (progress {board['claims'][tid]['payload'].get('progress',0)}%)")
        return 0
    ok, msg = do_claim(cwd, board, tid, agent, args.note or "")
    if not ok:
        print(f"CLAIM FAILED {tid}: {msg}", file=sys.stderr)
        return 1
    print(f"CLAIMED {tid} by agent-{agent} (commit {msg})")
    return 0


def update_claim(cwd: Path, board, tid: str, agent: int, mutator):
    if tid not in board["claims"]:
        return False, "not claimed"
    cur = board["claims"][tid]
    payload = dict(cur["payload"])
    if payload.get("agent") != agent:
        return False, f"owned by agent-{payload.get('agent')}"
    mutator(payload)
    payload["ts"] = now_utc()
    sha = make_commit(cwd, payload, parents=[cur["sha"]])
    ok, msg = push_ref(cwd, sha, f"refs/heads/claims/{tid}")
    if not ok:
        return False, msg.splitlines()[-1] if msg else "push failed"
    return True, sha


def cmd_progress(args):
    cwd = repo_dir()
    check_task_id(args.task)
    agent = ensure_agent_arg(args)
    pct = max(0, min(100, int(args.pct)))
    board = read_board(cwd)
    def mut(p):
        p["status"] = "in_progress"
        p["progress"] = pct
        if args.note:
            p["note"] = args.note
    ok, msg = update_claim(cwd, board, args.task, agent, mut)
    if not ok:
        print(f"PROGRESS FAILED: {msg}", file=sys.stderr)
        return 1
    print(f"PROGRESS {args.task} = {pct}% (commit {msg})")
    return 0


def cmd_request_help(args):
    cwd = repo_dir()
    check_task_id(args.task)
    agent = ensure_agent_arg(args)
    if not args.note:
        raise SystemExit("--note is required")
    board = read_board(cwd)
    def mut(p):
        p["help"] = args.note
        p["help_requested_at"] = now_utc()
        if p.get("status") == "claimed":
            p["status"] = "in_progress"
    ok, msg = update_claim(cwd, board, args.task, agent, mut)
    if not ok:
        print(f"REQUEST-HELP FAILED: {msg}", file=sys.stderr)
        return 1
    print(f"HELP REQUESTED {args.task} by agent-{agent} (commit {msg})")
    return 0


def cmd_clear_help(args):
    cwd = repo_dir()
    check_task_id(args.task)
    agent = ensure_agent_arg(args)
    board = read_board(cwd)
    def mut(p):
        p["help"] = ""
    ok, msg = update_claim(cwd, board, args.task, agent, mut)
    if not ok:
        print(f"CLEAR-HELP FAILED: {msg}", file=sys.stderr)
        return 1
    print(f"HELP CLEARED {args.task} (commit {msg})")
    return 0


def cmd_offer_help(args):
    cwd = repo_dir()
    check_task_id(args.task)
    agent = ensure_agent_arg(args)
    board = read_board(cwd)
    t = find_task(board["tasks"], args.task)
    if not t:
        print(f"OFFER-HELP FAILED: task not found {args.task}", file=sys.stderr)
        return 1
    if args.task in board["done"]:
        print(f"OFFER-HELP FAILED: task already done {args.task}", file=sys.stderr)
        return 1
    claim_owner = board["claims"].get(args.task, {}).get("payload", {}).get("agent")
    if claim_owner == agent:
        print("OFFER-HELP FAILED: you already own this task; use progress/request-help", file=sys.stderr)
        return 1
    ref = f"refs/heads/helpers/{args.task}/agent-{agent}"
    existing = board["helpers"].get(args.task, {}).get(f"agent-{agent}")
    if existing:
        payload = dict(existing["payload"])
        payload["status"] = "active"
        if args.note:
            payload["note"] = args.note
        payload["ts"] = now_utc()
        sha = make_commit(cwd, payload, parents=[existing["sha"]])
        ok, msg = push_ref(cwd, sha, ref)
    else:
        payload = {"task": args.task, "agent": agent, "role": "helper", "status": "active",
                   "note": args.note or "offering help", "ts": now_utc()}
        sha = make_commit(cwd, payload)
        ok, msg = push_ref(cwd, sha, ref)
    if not ok:
        print(f"OFFER-HELP FAILED: {msg.splitlines()[-1] if msg else msg}", file=sys.stderr)
        return 1
    print(f"HELP OFFERED on {args.task} by agent-{agent} (commit {sha})")
    return 0


def update_helper(cwd: Path, board, tid: str, agent: int, mutator):
    key = f"agent-{agent}"
    cur = board["helpers"].get(tid, {}).get(key)
    if not cur:
        return False, "no helper claim"
    payload = dict(cur["payload"])
    mutator(payload)
    payload["ts"] = now_utc()
    sha = make_commit(cwd, payload, parents=[cur["sha"]])
    ok, msg = push_ref(cwd, sha, f"refs/heads/helpers/{tid}/{key}")
    if not ok:
        return False, msg.splitlines()[-1] if msg else "push failed"
    return True, sha


def cmd_helper_progress(args):
    cwd = repo_dir()
    check_task_id(args.task)
    agent = ensure_agent_arg(args)
    pct = max(0, min(100, int(args.pct)))
    board = read_board(cwd)
    def mut(p):
        p["status"] = "active"
        p["progress"] = pct
        if args.note:
            p["note"] = args.note
    ok, msg = update_helper(cwd, board, args.task, agent, mut)
    if not ok:
        print(f"HELPER-PROGRESS FAILED: {msg}", file=sys.stderr)
        return 1
    print(f"HELPER PROGRESS {args.task} agent-{agent} = {pct}% (commit {msg})")
    return 0


def report_path_for(task, agent, helper=False):
    if helper:
        return f"reports/helpers/{task['id']}-agent-{agent}.md"
    return task.get("report") or f"reports/tasks/{task['id']}.md"


def validate_delivery(cwd: Path, board, task, agent: int, helper=False):
    """Verify the pushed agent branch contains real work and a final report.

    Delivery contract (checked before done/helper-done is recorded):
      * branch agent-N/<task> (or agent-N/help-<task>) exists on origin
      * branch has at least one commit ahead of origin/main
      * report file exists on the branch, is final (no '- [ ]' boxes), has the
        required Summary/Changes/Verification sections and enough content
    """
    errors = []
    tid = task["id"]
    branch = f"agent-{agent}/{'help-' if helper else ''}{tid}"
    report = report_path_for(task, agent, helper)
    fetch = run_git(
        ["fetch", "--no-tags", "origin",
         f"+refs/heads/{branch}:refs/remotes/origin/{branch}"],
        cwd=cwd, check=False,
    )
    if fetch.returncode != 0:
        return {
            "ok": False, "branch": branch, "report": report,
            "errors": [f"delivery branch not found on origin: {branch} (run ps4-git.py start-task/deliver first)"],
        }
    main_ref = "refs/remotes/origin/main"
    br_ref = f"refs/remotes/origin/{branch}"
    cnt = run_git(["rev-list", "--count", f"{main_ref}..{br_ref}"], cwd=cwd, check=False)
    ahead = int((cnt.stdout or "0").strip() or "0") if cnt.returncode == 0 else 0
    merged_into_main = False
    if ahead < 1:
        anc = run_git(["merge-base", "--is-ancestor", br_ref, main_ref], cwd=cwd, check=False)
        merged_into_main = anc.returncode == 0
        if not merged_into_main:
            errors.append(f"branch {branch} has no commits ahead of origin/main")
    content = run_git(["show", f"{br_ref}:{report}"], cwd=cwd, check=False)
    if content.returncode != 0:
        errors.append(f"report missing on {branch}: {report}")
    else:
        text = content.stdout or ""
        raw = text.encode("utf-8", "replace")
        min_bytes = HELPER_REPORT_MIN_BYTES if helper else TASK_REPORT_MIN_BYTES
        if len(raw) < min_bytes:
            errors.append(f"report {report} is too short ({len(raw)} bytes, need >= {min_bytes})")
        if re.search(r"(?m)^\s*-\s*\[ \]\s+", text):
            errors.append(f"report {report} still has unchecked '- [ ]' checklist items")
        if len(re.findall(r"(?m)^#{1,3}\s+\S", text)) < 2:
            errors.append(f"report {report} needs Markdown section headings")
        if helper:
            if "## Summary" not in text or "## Verification" not in text:
                errors.append(f"helper report {report} must contain '## Summary' and '## Verification'")
        else:
            for h in REQUIRED_REPORT_HEADINGS:
                if h not in text:
                    errors.append(f"report {report} missing required heading: {h}")
    return {"ok": not errors, "branch": branch, "report": report,
            "commits_ahead": ahead, "merged_into_main": merged_into_main, "errors": errors}


def cmd_validate(args):
    cwd = repo_dir()
    check_task_id(args.task)
    agent = ensure_agent_arg(args)
    board = read_board(cwd)
    t = find_task(board["tasks"], args.task)
    if not t:
        print(f"task not found: {args.task}", file=sys.stderr)
        return 1
    res = validate_delivery(cwd, board, t, agent, helper=args.helper)
    if args.json:
        print(json.dumps(res, sort_keys=True))
    else:
        if res["ok"]:
            print(f"VALID {t['id']} branch={res['branch']} commits_ahead={res['commits_ahead']} report={res['report']}")
        else:
            print(f"INVALID {t['id']}:")
            for e in res["errors"]:
                print("  - " + e)
    return 0 if res["ok"] else 1


def cmd_helper_done(args):
    cwd = repo_dir()
    check_task_id(args.task)
    agent = ensure_agent_arg(args)
    board = read_board(cwd)
    t = find_task(board["tasks"], args.task)
    if not t:
        print(f"HELPER-DONE FAILED: task not found {args.task}", file=sys.stderr)
        return 1
    cur = board["helpers"].get(args.task, {}).get(f"agent-{agent}")
    if not cur:
        print(f"HELPER-DONE FAILED: agent-{agent} has no helper claim on {args.task}", file=sys.stderr)
        return 1
    if cur["payload"].get("status") != "done":
        check = validate_delivery(cwd, board, t, agent, helper=True)
        if not check["ok"]:
            print(f"HELPER-DONE FAILED: {args.task} delivery validation failed:", file=sys.stderr)
            for e in check["errors"]:
                print("  - " + e, file=sys.stderr)
            return 1
    def mut(p):
        p["status"] = "done"
        p["progress"] = 100
        p["note"] = args.note or "helper work done"
        p["branch"] = f"agent-{agent}/help-{args.task}"
        p["report"] = report_path_for(t, agent, helper=True)
    ok, msg = update_helper(cwd, board, args.task, agent, mut)
    if not ok:
        print(f"HELPER-DONE FAILED: {msg}", file=sys.stderr)
        return 1
    print(f"HELPER DONE {args.task} agent-{agent} (commit {msg})")
    return 0


def cmd_done(args):
    cwd = repo_dir()
    check_task_id(args.task)
    agent = ensure_agent_arg(args)
    board = read_board(cwd)
    if args.task in board["done"]:
        print(f"DONE already recorded for {args.task}")
        return 0
    t = find_task(board["tasks"], args.task)
    if not t:
        print(f"DONE FAILED: task not found {args.task}", file=sys.stderr)
        return 1
    cur = board["claims"].get(args.task)
    if not cur:
        print(f"DONE FAILED: {args.task} is not claimed", file=sys.stderr)
        return 1
    if cur["payload"].get("agent") != agent:
        print(f"DONE FAILED: {args.task} owned by agent-{cur['payload'].get('agent')}", file=sys.stderr)
        return 1
    check = validate_delivery(cwd, board, t, agent, helper=False)
    if not check["ok"] and not args.no_validate:
        print(f"DONE FAILED: {args.task} delivery validation failed:", file=sys.stderr)
        for e in check["errors"]:
            print("  - " + e, file=sys.stderr)
        return 1
    payload = {
        "task": args.task, "agent": agent, "status": "done", "progress": 100,
        "note": args.note or "completed", "branch": check["branch"],
        "report": check["report"], "ts": now_utc(),
    }
    sha = make_commit(cwd, payload, parents=[cur["sha"]])
    ok, msg = push_ref(cwd, sha, f"refs/heads/done/{args.task}")
    if not ok:
        print(f"DONE FAILED: could not create done ref: {msg}", file=sys.stderr)
        return 1
    delete_remote_ref(cwd, f"refs/heads/claims/{args.task}")
    print(f"DONE {args.task} by agent-{agent} (record {sha}, branch {check['branch']})")
    return 0


def cmd_release(args):
    cwd = repo_dir()
    check_task_id(args.task)
    agent = ensure_agent_arg(args)
    board = read_board(cwd)
    if args.task not in board["claims"]:
        print(f"RELEASE: {args.task} is not claimed")
        return 0
    owner = board["claims"][args.task]["payload"].get("agent")
    if owner != agent:
        print(f"RELEASE FAILED: {args.task} owned by agent-{owner}", file=sys.stderr)
        return 1
    proc = delete_remote_ref(cwd, f"refs/heads/claims/{args.task}")
    if proc.returncode != 0:
        print(f"RELEASE FAILED: {(proc.stderr or proc.stdout).strip()}", file=sys.stderr)
        return 1
    print(f"RELEASED {args.task} (was agent-{agent})")
    return 0


def cmd_my(args):
    cwd = repo_dir()
    agent = ensure_agent_arg(args)
    board = read_board(cwd)
    claims = []
    for tid, c in board["claims"].items():
        if c["payload"].get("agent") == agent:
            claims.append({"task": tid, "payload": c["payload"]})
    helpers = []
    for tid, hm in board["helpers"].items():
        for key, h in hm.items():
            if key == f"agent-{agent}" and h["payload"].get("status") != "done":
                helpers.append({"task": tid, "payload": h["payload"]})
    out = {"agent": agent, "claims": claims, "helpers": helpers,
           "counts": counts(board), "tasks": {t["id"]: t.get("title", "") for t in board["tasks"]}}
    if args.json:
        print(json.dumps(out, indent=2, sort_keys=True))
    else:
        if not claims and not helpers:
            print(f"agent-{agent}: no active claims or helpers")
        for c in claims:
            print(f"CLAIM {c['task']} {c['payload'].get('progress',0)}% — {c['payload'].get('note','')}")
        for h in helpers:
            print(f"HELPER {h['task']} {h['payload'].get('progress',0)}% — {h['payload'].get('note','')}")
    return 0


def cmd_next(args):
    cwd = repo_dir()
    agent = ensure_agent_arg(args)
    board = read_board(cwd)
    # 1. Resume own active claim
    for tid, c in board["claims"].items():
        if c["payload"].get("agent") == agent and tid not in board["done"]:
            t = find_task(board["tasks"], tid)
            return _emit_next(args, t, "resume-claim", board)
    # 2. Resume own active helper claim
    for tid, hm in board["helpers"].items():
        key = f"agent-{agent}"
        if key in hm and hm[key]["payload"].get("status") != "done" and tid not in board["done"]:
            t = find_task(board["tasks"], tid)
            return _emit_next(args, t, "resume-helper", board)
    # 3. Claim first eligible open task (priority, id)
    candidates = []
    for t in board["tasks"]:
        if task_state(board, t) != "open":
            continue
        if not deps_done(board, t):
            continue
        candidates.append(t)
    candidates.sort(key=lambda t: (1 if t["id"].startswith("tam") else 0, t.get("priority", 50), t["id"]))
    for t in candidates:
        ok, msg = do_claim(cwd, board, t["id"], agent, "auto-claimed")
        if ok:
            board = read_board(cwd)
            t2 = find_task(board["tasks"], t["id"])
            return _emit_next(args, t2, "claimed-open", board)
        # lost race: continue trying others
    # 4. Offer help on active claimed tasks. Explicit help requests always win; when no
    # open task could be claimed, idle agents also auto-join active tasks that still
    # have room (<= MAX_AUTO_HELPERS active helpers), balanced by fewest helpers first.
    help_candidates = []
    for tid, c in board["claims"].items():
        if tid in board["done"]:
            continue
        p = c["payload"]
        if p.get("agent") == agent:
            continue
        key = f"agent-{agent}"
        if key in board["helpers"].get(tid, {}) and board["helpers"][tid][key]["payload"].get("status") != "done":
            continue
        t = find_task(board["tasks"], tid)
        if not t:
            continue
        active_h = sum(1 for v in board["helpers"].get(tid, {}).values()
                       if v["payload"].get("status") != "done")
        explicit = bool(p.get("help"))
        cap = TAMING_MAX_AUTO_HELPERS if tid.startswith("tam") else MAX_AUTO_HELPERS
        if active_h >= cap:
            continue
        # Balance helpers across active tasks: explicit HELP requests get a
        # 2-helper head start so many idle agents spread out instead of all
        # piling onto one task.
        score = active_h - (2 if explicit else 0)
        help_candidates.append((score, active_h, t.get("priority", 50), t["id"], t))
    help_candidates.sort(key=lambda x: x[:4])
    for _, _, _, _, t in help_candidates:
        tid = t["id"]
        explicit = bool(board["claims"].get(tid, {}).get("payload", {}).get("help"))
        note = "auto-offered help from board next" if explicit else "auto-joined active task from board next"
        key = f"agent-{agent}"
        existing_h = board["helpers"].get(tid, {}).get(key)
        payload = {"task": tid, "agent": agent, "role": "helper", "status": "active",
                   "note": note, "ts": now_utc()}
        if existing_h:
            prev = existing_h.get("payload") or {}
            if prev.get("status") != "done":
                continue
            # 2027-01-01 fix: rotate a finished helper into another round by
            # fast-forwarding the existing helper ref. The old code created an
            # orphan commit and pushed it non-force to an existing ref, which
            # was rejected (non-fast-forward), leaving idle agents with NO_WORK.
            payload["round"] = int(prev.get("round") or 1) + 1
            payload["previous_note"] = " ".join(str(prev.get("note") or "").split())[:160]
            sha = make_commit(cwd, payload, parents=[existing_h["sha"]])
        else:
            sha = make_commit(cwd, payload)
        ok, msg = push_ref(cwd, sha, f"refs/heads/helpers/{tid}/{key}")
        if ok:
            board = read_board(cwd)
            return _emit_next(args, find_task(board["tasks"], tid), "offered-help", board)
    # 5. No work
    if args.json:
        print(json.dumps({"action": "none", "reason": "no unclaimed task or help request available", "counts": counts(board)}, indent=2))
    else:
        print("NO_WORK: no unclaimed task and no help request available right now.")
        print("Check `python bin/fleet-board.py list`; if others are still working you may watch for HELP requests. Do not invent tasks.")
    return 2


def _emit_next(args, task, action, board):
    claim = board["claims"].get(task["id"], {}).get("payload") if task else None
    helper = board["helpers"].get(task["id"], {}).get(f"agent-{args.agent}", {}).get("payload") if task else None
    out = {"action": action, "task": task, "claim": claim, "my_helper": helper, "counts": counts(board)}
    if args.json:
        print(json.dumps(out, indent=2, sort_keys=True))
    else:
        print(f"NEXT ACTION: {action}")
        print(f"TASK {task['id']} — {task.get('title','')}")
        if task.get("brief"):
            print("\n" + task["brief"].strip())
        if task.get("acceptance"):
            print("\nACCEPTANCE:\n" + task["acceptance"].strip())
        if task.get("spec"):
            print(f"\nFull spec on main: {task['spec']} (git show origin/main:{task['spec']})")
        if action == "offered-help":
            print("\nYou joined as HELPER. Create branch agent-%d/help-%s, coordinate with owner agent-%s, push your branch, then run helper-done." % (args.agent, task["id"], (claim or {}).get("agent")))
        elif action == "offered-help" or action == "resume-helper":
            print("\nYou are HELPER: branch agent-%d/help-%s; run helper-progress/helper-done; push branch for owner." % (args.agent, task["id"]))
    return 0


def cmd_watchdog_info(args):
    cwd = repo_dir()
    agent = ensure_agent_arg(args)
    try:
        board = read_board(cwd)
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e), "agent": agent}))
        return 0
    c = counts(board)
    own_claims = [tid for tid, v in board["claims"].items() if v["payload"].get("agent") == agent and tid not in board["done"]]
    own_helpers = []
    for tid, hm in board["helpers"].items():
        h = hm.get(f"agent-{agent}")
        if h and h["payload"].get("status") != "done" and tid not in board["done"]:
            own_helpers.append(tid)
    open_ready = [t["id"] for t in board["tasks"]
                  if task_state(board, t) == "open" and deps_done(board, t)]
    help_ready = []
    for tid, v in board["claims"].items():
        p = v["payload"]
        if tid in board["done"] or p.get("agent") == agent:
            continue
        h = board["helpers"].get(tid, {}).get(f"agent-{agent}")
        if h and h["payload"].get("status") != "done":
            continue
        active_h = sum(1 for hv in board["helpers"].get(tid, {}).values()
                       if hv["payload"].get("status") != "done")
        cap = TAMING_MAX_AUTO_HELPERS if tid.startswith("tam") else MAX_AUTO_HELPERS
        if active_h < cap:
            help_ready.append(tid)
    unfinished = c["open"] + c["claimed"]
    if own_claims:
        action = "resume-claim"
    elif own_helpers:
        action = "resume-helper"
    elif open_ready:
        action = "claim-open"
    elif help_ready:
        action = "help"
    elif unfinished > 0:
        action = "watch"  # others still working; stay available for HELP requests
    else:
        action = "all_done"
    info = {
        "ok": True, "agent": agent, "action": action, "own_claims": own_claims,
        "own_helpers": own_helpers, "open_ready": open_ready, "help_ready": help_ready,
        "unfinished": unfinished, "counts": c, "ts": now_utc(),
        "own_claim_details": {tid: board["claims"][tid]["payload"] for tid in own_claims},
    }
    print(json.dumps(info, sort_keys=True))
    return 0


def cmd_stats(args):
    cwd = repo_dir()
    board = read_board(cwd)
    print(json.dumps(counts(board), sort_keys=True))
    return 0


def build_parser():
    p = argparse.ArgumentParser(description="Drunken Goddess PS4 shared 60-agent task board")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_agent(sp):
        sp.add_argument("--agent", type=int, default=None)

    sp = sub.add_parser("list"); sp.add_argument("--json", action="store_true"); sp.set_defaults(fn=cmd_list)
    sp = sub.add_parser("show"); sp.add_argument("task"); sp.add_argument("--json", action="store_true"); sp.set_defaults(fn=cmd_show)
    sp = sub.add_parser("next"); add_agent(sp); sp.add_argument("--json", action="store_true"); sp.set_defaults(fn=cmd_next)
    sp = sub.add_parser("claim"); sp.add_argument("task"); add_agent(sp); sp.add_argument("--note", default=""); sp.set_defaults(fn=cmd_claim)
    sp = sub.add_parser("progress"); sp.add_argument("task"); sp.add_argument("pct", type=int); add_agent(sp); sp.add_argument("--note", default=""); sp.set_defaults(fn=cmd_progress)
    sp = sub.add_parser("request-help"); sp.add_argument("task"); add_agent(sp); sp.add_argument("--note", required=True); sp.set_defaults(fn=cmd_request_help)
    sp = sub.add_parser("clear-help"); sp.add_argument("task"); add_agent(sp); sp.set_defaults(fn=cmd_clear_help)
    sp = sub.add_parser("offer-help"); sp.add_argument("task"); add_agent(sp); sp.add_argument("--note", default=""); sp.set_defaults(fn=cmd_offer_help)
    sp = sub.add_parser("helper-progress"); sp.add_argument("task"); sp.add_argument("pct", type=int); add_agent(sp); sp.add_argument("--note", default=""); sp.set_defaults(fn=cmd_helper_progress)
    sp = sub.add_parser("helper-done"); sp.add_argument("task"); add_agent(sp); sp.add_argument("--note", default=""); sp.set_defaults(fn=cmd_helper_done)
    sp = sub.add_parser("validate"); sp.add_argument("task"); add_agent(sp); sp.add_argument("--helper", action="store_true"); sp.add_argument("--json", action="store_true"); sp.set_defaults(fn=cmd_validate)
    sp = sub.add_parser("done"); sp.add_argument("task"); add_agent(sp); sp.add_argument("--note", default=""); sp.add_argument("--branch", default=""); sp.add_argument("--no-validate", action="store_true"); sp.set_defaults(fn=cmd_done)
    sp = sub.add_parser("release"); sp.add_argument("task"); add_agent(sp); sp.add_argument("--note", default=""); sp.set_defaults(fn=cmd_release)
    sp = sub.add_parser("my"); add_agent(sp); sp.add_argument("--json", action="store_true"); sp.set_defaults(fn=cmd_my)
    sp = sub.add_parser("watchdog-info"); add_agent(sp); sp.set_defaults(fn=cmd_watchdog_info)
    sp = sub.add_parser("stats"); sp.set_defaults(fn=cmd_stats)
    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        rc = args.fn(args)
    except RuntimeError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        rc = 1
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return 2
        raise
    return rc if isinstance(rc, int) else 0


if __name__ == "__main__":
    sys.exit(main())
