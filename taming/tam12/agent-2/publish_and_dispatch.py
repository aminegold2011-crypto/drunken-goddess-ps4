#!/usr/bin/env python3
"""Publish the tam12 candidate to MDRG and dispatch taming-ios.yml (mode=compile).

The canonical fleet token (PROJECT_TOKEN) is pull-only on
aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS.  Pushing a branch and
dispatching a workflow requires a token with push/admin permission (the fleet2
account aminegold1970-bot).  This script never prints or stores the token: it
reads it from an environment variable (default MDRG_FLEET2_TOKEN).

Modes:
  --probe-only   report token identity + repo permissions + workflow state (no writes)
  --dry-run      probe + build the git tree request in memory (no writes)
  --publish      probe, create commit on --branch via REST API (no local git push)
  --dispatch     dispatch workflow_dispatch on --branch and report run ID/status
  --all          publish then dispatch (implies poll)
  --run-id N     poll/collect an already dispatched run without dispatching

Typical use by a fleet2-capable agent:
  set MDRG_FLEET2_TOKEN=...   (never commit)
  python publish_and_dispatch.py --candidate candidate --all \
      --branch tam12/candidate --export-run-id 52770793666 --overlay-revision 3 \
      --logs-dir evidence/ci-logs --json-out evidence/publish_dispatch.json
"""
import argparse
import base64
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

DEFAULT_REPO = "aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS"
DEFAULT_WORKFLOW = "taming-ios.yml"
CANDIDATE_FILES = (
    ".github/workflows/taming-ios.yml",
    "scripts/taming/apply_taming_overlay.py",
)
OVERLAY_DIR = "taming-overrides"


class ApiError(RuntimeError):
    def __init__(self, status, method, path, body):
        super().__init__("%s %s -> HTTP %s: %s" % (method, path, status, body[:500]))
        self.status = status


class GitHub:
    def __init__(self, token):
        self.token = token

    def request(self, method, path, payload=None, accept="application/vnd.github+json", raw=False):
        url = path if path.startswith("http") else "https://api.github.com" + path
        data = None
        headers = {"Accept": accept, "User-Agent": "dgps4-a2-tam12"}
        if self.token and url.startswith("https://api.github.com"):
            headers["Authorization"] = "Bearer " + self.token
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                body = resp.read()
                if raw:
                    return resp.status, dict(resp.headers), body
                if resp.status == 204 or not body:
                    return resp.status, None
                return resp.status, json.loads(body.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            raise ApiError(exc.code, method, path, body)

    def download_redirect(self, path):
        """GET an API endpoint that redirects to a signed download URL."""
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None
        opener = urllib.request.build_opener(NoRedirect)
        req = urllib.request.Request(path, headers={
            "Authorization": "Bearer " + self.token,
            "Accept": "application/vnd.github+json",
            "User-Agent": "dgps4-a2-tam12",
        })
        try:
            opener.open(req, timeout=120)
            return b""
        except urllib.error.HTTPError as exc:
            if exc.code in (301, 302, 303, 307, 308):
                location = exc.headers.get("Location")
                if not location:
                    raise ApiError(exc.code, "GET", path, "redirect without Location")
                req2 = urllib.request.Request(location, headers={"User-Agent": "dgps4-a2-tam12"})
                with urllib.request.urlopen(req2, timeout=300) as resp:
                    return resp.read()
            raise ApiError(exc.code, "GET", path, exc.read().decode("utf-8", "replace"))


def collect_candidate(candidate):
    cand = Path(candidate).resolve()
    files = []
    for rel in CANDIDATE_FILES:
        p = cand / rel
        if not p.is_file():
            raise SystemExit("missing candidate file: " + rel)
        files.append((rel, p))
    overlay = cand / OVERLAY_DIR
    if not overlay.is_dir():
        raise SystemExit("missing candidate overlay dir")
    for p in sorted(overlay.rglob("*")):
        if p.is_file():
            files.append((p.relative_to(cand).as_posix(), p))
    seen = set()
    out = []
    total = 0
    for rel, p in files:
        if rel in seen:
            raise SystemExit("duplicate candidate path: " + rel)
        seen.add(rel)
        data = p.read_bytes()
        if b"\x00" in data[:8192]:
            raise SystemExit("NUL bytes in candidate file: " + rel)
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise SystemExit("non-UTF-8 candidate file (binary not allowed): " + rel)
        total += len(data)
        out.append((rel, text, len(data)))
    return out, total


def probe(api, repo, workflow):
    info = {"repo": repo, "workflow": workflow}
    code, user = api.request("GET", "/user")
    info["login"] = user.get("login")
    code, r = api.request("GET", "/repos/" + repo)
    perms = r.get("permissions", {})
    info["permissions"] = perms
    info["default_branch"] = r.get("default_branch")
    info["can_write"] = bool(perms.get("push") or perms.get("admin"))
    try:
        code, wf = api.request("GET", "/repos/%s/actions/workflows/%s" % (repo, workflow))
        info["workflow_state"] = wf.get("state")
        info["workflow_id"] = wf.get("id")
        info["workflow_path"] = wf.get("path")
        code, runs = api.request("GET", "/repos/%s/actions/workflows/%s/runs?per_page=5" % (repo, workflow))
        info["recent_runs"] = [
            {"id": x.get("id"), "status": x.get("status"), "conclusion": x.get("conclusion"),
             "head_branch": x.get("head_branch"), "head_sha": x.get("head_sha"),
             "created_at": x.get("created_at"), "event": x.get("event")}
            for x in runs.get("workflow_runs", [])
        ]
        info["total_runs"] = runs.get("total_count")
    except ApiError as exc:
        info["workflow_probe_error"] = str(exc)
    return info


def build_tree_entries(api, repo, base_branch, candidate_files):
    code, ref = api.request("GET", "/repos/%s/git/ref/heads/%s" % (repo, base_branch))
    parent_sha = ref["object"]["sha"]
    code, commit = api.request("GET", "/repos/%s/git/commits/%s" % (repo, parent_sha))
    base_tree_sha = commit["tree"]["sha"]
    code, tree = api.request("GET", "/repos/%s/git/trees/%s?recursive=1" % (repo, base_tree_sha))
    existing = {}
    for entry in tree.get("tree", []):
        if entry.get("type") == "blob":
            existing[entry["path"]] = entry["sha"]
    entries = []
    cand_paths = set()
    for rel, text, size in candidate_files:
        cand_paths.add(rel)
        entries.append({"path": rel, "mode": "100644", "type": "blob", "content": text})
    # Remove stale files under taming-overrides/ that the candidate no longer supplies.
    removed = [p for p in existing if p.startswith(OVERLAY_DIR + "/") and p not in cand_paths]
    for p in sorted(removed):
        entries.append({"path": p, "mode": "100644", "type": "blob", "sha": None})
    return {
        "parent_sha": parent_sha,
        "base_tree_sha": base_tree_sha,
        "entries": entries,
        "removed": removed,
        "changed_existing": sorted(
            rel for rel, _t, _s in [(r, t, s) for r, t, s in candidate_files]
            if rel in existing and existing[rel] != blob_sha(text_for(candidate_files, rel))
        ),
    }


def text_for(candidate_files, rel):
    for r, t, _s in candidate_files:
        if r == rel:
            return t
    return ""


def blob_sha(text):
    import hashlib
    data = text.encode("utf-8")
    return hashlib.sha1(b"blob %d\x00" % len(data) + data).hexdigest()


def publish(api, repo, base_branch, branch, candidate_files, message):
    plan = build_tree_entries(api, repo, base_branch, candidate_files)
    code, new_tree = api.request("POST", "/repos/%s/git/trees" % repo, {
        "base_tree": plan["base_tree_sha"],
        "tree": plan["entries"],
    })
    code, new_commit = api.request("POST", "/repos/%s/git/commits" % repo, {
        "message": message,
        "tree": new_tree["sha"],
        "parents": [plan["parent_sha"]],
    })
    commit_sha = new_commit["sha"]
    ref_path = "/repos/%s/git/refs/heads/%s" % (repo, branch)
    try:
        code, _ = api.request("GET", "/repos/%s/git/ref/heads/%s" % (repo, branch))
        code, _ = api.request("PATCH", ref_path, {"sha": commit_sha, "force": False})
        ref_action = "updated"
    except ApiError as exc:
        if exc.status != 404:
            raise
        code, _ = api.request("POST", "/repos/%s/git/refs" % repo, {
            "ref": "refs/heads/" + branch, "sha": commit_sha,
        })
        ref_action = "created"
    return {
        "branch": branch,
        "base_branch": base_branch,
        "parent_sha": plan["parent_sha"],
        "commit_sha": commit_sha,
        "tree_sha": new_tree["sha"],
        "entries": len(plan["entries"]),
        "removed_stale": plan["removed"],
        "ref_action": ref_action,
    }


def dispatch(api, repo, workflow, branch, mode, export_run_id, overlay_revision):
    inputs = {
        "mode": str(mode),
        "export_run_id": str(export_run_id),
        "overlay_revision": str(overlay_revision),
    }
    api.request("POST", "/repos/%s/actions/workflows/%s/dispatches" % (repo, workflow), {
        "ref": branch, "inputs": inputs,
    })
    return {"dispatched": True, "ref": branch, "workflow": workflow, "inputs": inputs}


def find_run(api, repo, workflow, branch, head_sha=None, wait_seconds=90):
    deadline = time.time() + wait_seconds
    while True:
        code, runs = api.request(
            "GET", "/repos/%s/actions/workflows/%s/runs?branch=%s&event=workflow_dispatch&per_page=10"
            % (repo, workflow, urllib.request.quote(branch, safe="")))
        items = runs.get("workflow_runs", [])
        if head_sha:
            items = [x for x in items if x.get("head_sha") == head_sha]
        if items or time.time() >= deadline:
            return items[0] if items else None
        time.sleep(5)


def poll_run(api, repo, run_id, timeout_seconds, interval=15):
    deadline = time.time() + timeout_seconds
    last = None
    while True:
        code, run = api.request("GET", "/repos/%s/actions/runs/%s" % (repo, run_id))
        last = {
            "id": run.get("id"), "status": run.get("status"), "conclusion": run.get("conclusion"),
            "head_branch": run.get("head_branch"), "head_sha": run.get("head_sha"),
            "html_url": run.get("html_url"), "created_at": run.get("created_at"),
            "updated_at": run.get("updated_at"), "name": run.get("name"),
        }
        if run.get("status") == "completed" or time.time() >= deadline:
            return last
        time.sleep(interval)


def fetch_logs(api, repo, run_id, logs_dir):
    out = Path(logs_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    data = api.download_redirect("/repos/%s/actions/runs/%s/logs" % (repo, run_id))
    zip_path = out / ("run-%s-logs.zip" % run_id)
    zip_path.write_bytes(data)
    extracted = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for name in zf.namelist():
                safe = name.replace("\\", "/")
                if safe.startswith("/") or ".." in safe.split("/"):
                    continue
                target = out / safe
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(name))
                extracted.append(safe)
    except zipfile.BadZipFile:
        pass
    return {"zip": str(zip_path), "zip_bytes": len(data), "extracted": len(extracted)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--candidate", default=str(Path(__file__).resolve().parent / "candidate"))
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--workflow", default=DEFAULT_WORKFLOW)
    ap.add_argument("--base-branch", default="main")
    ap.add_argument("--branch", default="tam12/candidate")
    ap.add_argument("--token-env", default="MDRG_FLEET2_TOKEN",
                    help="environment variable holding the fleet2 admin token (never printed)")
    ap.add_argument("--mode", default="compile")
    ap.add_argument("--export-run-id", default="52770793666")
    ap.add_argument("--overlay-revision", default="3")
    ap.add_argument("--message", default="tam12 candidate: wave-2 clean overrides + marker fixes + UI shader warning fixes (overlay revision 3)")
    ap.add_argument("--probe-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--dispatch", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--run-id", type=int, default=None)
    ap.add_argument("--wait", action="store_true", help="poll dispatched run until completion")
    ap.add_argument("--poll-timeout", type=int, default=120)
    ap.add_argument("--logs-dir", default=None)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    token = os.environ.get(args.token_env, "")
    doc = {
        "schema": "tam12-publish-dispatch/1",
        "token_env": args.token_env,
        "token_present": bool(token),
        "repo": args.repo,
        "workflow": args.workflow,
        "branch": args.branch,
        "mode": args.mode,
        "export_run_id": str(args.export_run_id),
        "overlay_revision": str(args.overlay_revision),
    }
    if not token:
        doc["blocker"] = (
            "no write token in environment variable %s; PROJECT_TOKEN is pull-only on %s "
            "(push=false, admin=false), so push + workflow_dispatch must be run on a "
            "fleet2-capable agent/phone with the aminegold1970-bot token" % (args.token_env, args.repo))
        doc["ok"] = False
        text = json.dumps(doc, indent=2) + "\n"
        if args.json_out:
            Path(args.json_out).write_text(text, encoding="utf-8", newline="\n")
        print(text)
        print("publish_and_dispatch: BLOCKED - " + doc["blocker"])
        return 2

    api = GitHub(token)
    probe_info = probe(api, args.repo, args.workflow)
    doc["probe"] = probe_info
    if not probe_info.get("can_write"):
        doc["blocker"] = (
            "token for %s has permissions %s (push/admin false); push + workflow_dispatch "
            "require the fleet2 aminegold1970-bot admin token (MDRG_FLEET2_TOKEN)"
            % (probe_info.get("login"), probe_info.get("permissions")))
        doc["ok"] = False
        text = json.dumps(doc, indent=2) + "\n"
        if args.json_out:
            Path(args.json_out).write_text(text, encoding="utf-8", newline="\n")
        print(text)
        print("publish_and_dispatch: BLOCKED - " + doc["blocker"])
        return 2

    candidate_files, total_bytes = collect_candidate(args.candidate)
    doc["candidate"] = {"dir": str(Path(args.candidate).resolve()), "files": len(candidate_files), "bytes": total_bytes}

    if args.dry_run:
        plan = build_tree_entries(api, args.repo, args.base_branch, candidate_files)
        doc["dry_run"] = {
            "parent_sha": plan["parent_sha"],
            "base_tree_sha": plan["base_tree_sha"],
            "entries": len(plan["entries"]),
            "removed_stale": plan["removed"],
        }
        doc["ok"] = True
    elif args.probe_only:
        doc["ok"] = True

    do_publish = args.publish or args.all
    do_dispatch = args.dispatch or args.all
    if do_publish:
        doc["publish"] = publish(api, args.repo, args.base_branch, args.branch,
                                 candidate_files, args.message)
    run_id = args.run_id
    if do_dispatch:
        doc["dispatch"] = dispatch(api, args.repo, args.workflow, args.branch,
                                   args.mode, args.export_run_id, args.overlay_revision)
        head_sha = doc.get("publish", {}).get("commit_sha")
        run = find_run(api, args.repo, args.workflow, args.branch, head_sha=head_sha, wait_seconds=90)
        if run is None:
            doc["run"] = None
            doc["ok"] = False
            doc["blocker"] = "dispatch accepted but no workflow_dispatch run found within 90s"
        else:
            run_id = run["id"]
            doc["run"] = {"id": run["id"], "status": run.get("status"), "conclusion": run.get("conclusion"),
                          "head_sha": run.get("head_sha"), "html_url": run.get("html_url")}
            doc["ok"] = True
    elif args.run_id:
        code, run = api.request("GET", "/repos/%s/actions/runs/%s" % (args.repo, args.run_id))
        doc["run"] = {"id": run.get("id"), "status": run.get("status"), "conclusion": run.get("conclusion"),
                      "head_branch": run.get("head_branch"), "head_sha": run.get("head_sha"),
                      "html_url": run.get("html_url")}
        doc["ok"] = True
    elif not args.probe_only and not args.dry_run:
        doc["ok"] = True

    if run_id and (args.wait or args.all or args.run_id):
        final = poll_run(api, args.repo, run_id, args.poll_timeout)
        doc["run"] = final
        if args.logs_dir and final.get("status") == "completed":
            code, run = api.request("GET", "/repos/%s/actions/runs/%s" % (args.repo, run_id))
            run = {k: run.get(k) for k in ("id", "status", "conclusion", "head_branch", "head_sha", "html_url", "name")}
            doc["run"] = run
            try:
                doc["logs"] = fetch_logs(api, args.repo, run_id, args.logs_dir)
            except ApiError as exc:
                doc["logs_error"] = str(exc)

    text = json.dumps(doc, indent=2) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(text, encoding="utf-8", newline="\n")
    print(text)
    print("publish_and_dispatch: %s" % ("OK" if doc.get("ok") else "FAILED"))
    return 0 if doc.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
