#!/usr/bin/env python3
"""Archive an OpenCode chat session transcript to the canonical git repo.

The transcript is saved externally as readable markdown + JSON on the agent's
dedicated archive branch ``agent-<N>/session-log`` under:

    seasons/agent-<N>/latest.md
    seasons/agent-<N>/latest.json

It is NOT restored or injected into the OpenCode session database. Before a
replacement/restart the watchdog runs ``sync`` (export current DB session and
push the latest snapshot to the repo). On a fresh RDP the watchdog runs
``fetch`` to download that snapshot into the workspace
``.agent/session-log/latest.md`` so the new session can read the previous
reasoning externally.

Secret values from known environment variables (and ``DG_ARCHIVE_REDACT``)
plus common token patterns are redacted before writing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_REPO = "aminegold2011-crypto/drunken-goddess-ps4"
ARCHIVE_BRANCH_SUFFIX = "session-log"
ARCHIVE_ROOT = "seasons"
LEGACY_ARCHIVE_ROOT = "agent-sessions"
REDACTED = "[REDACTED]"

MAX_REASONING_CHARS = 30000
MAX_TEXT_CHARS = 30000
MAX_TOOL_INPUT_CHARS = 4000
MAX_TOOL_OUTPUT_CHARS = 4000
MAX_JSON_CHARS = 4000

SECRET_ENV_NAMES = (
    "DG_ARCHIVE_REDACT",
    "GITHUB_TOKEN",
    "PROJECT_TOKEN",
    "DG_CHECKPOINT_TOKEN",
    "RDP_PASSWORD",
    "TAILSCALE_AUTHKEY",
    "FLEET_SSH_PRIVKEY",
)

SECRET_PATTERNS = (
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"(?i)Bearer\s+[A-Za-z0-9._\-]{16,}"),
)


def _log(msg):
    print(f"[session-archive] {msg}", file=sys.stderr, flush=True)


def _agent_slug(value):
    s = str(value or "").strip()
    if not s:
        raise ValueError("agent is required")
    if s.isdigit():
        s = "agent-" + s
    if not s.startswith("agent-"):
        s = "agent-" + s
    if not re.match(r"^agent-[0-9A-Za-z_-]+$", s):
        raise ValueError("invalid agent name: %r" % (value,))
    return s


def _branch_name(agent_slug):
    override = os.environ.get("DG_SESSION_ARCHIVE_BRANCH", "").strip()
    if override:
        return override
    return "%s/%s" % (agent_slug, ARCHIVE_BRANCH_SUFFIX)


def _tmp_base():
    base = (os.environ.get("DG_CHECKPOINT_STATE_DIR")
            or os.environ.get("DG_SESSION_ARCHIVE_TMP")
            or tempfile.gettempdir())
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _secret_values():
    vals = []
    for name in SECRET_ENV_NAMES:
        raw = os.environ.get(name, "")
        if not raw:
            continue
        for part in raw.splitlines():
            part = part.strip()
            if len(part) >= 8 and part not in vals:
                vals.append(part)
    # Longest first so a token containing another value is fully removed.
    vals.sort(key=len, reverse=True)
    return vals


def _redact(text, secrets):
    if text is None:
        return ""
    s = str(text)
    for secret in secrets:
        if secret and secret in s:
            s = s.replace(secret, REDACTED)
    for rx in SECRET_PATTERNS:
        s = rx.sub(REDACTED, s)
    return s


def _truncate(text, limit):
    s = str(text or "")
    if len(s) <= limit:
        return s
    return s[:limit] + "\n... [truncated %d chars]" % (len(s) - limit)


def _clean(text, secrets, limit, json_mode=False):
    if text is None:
        return ""
    if not isinstance(text, str):
        try:
            text = json.dumps(text, ensure_ascii=False, sort_keys=True)
        except Exception:
            text = str(text)
    return _truncate(_redact(text, secrets), limit)


def _parse_json(raw):
    if raw is None:
        return None
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return raw


def _ms_to_iso(value):
    try:
        ms = int(value)
    except Exception:
        return ""
    if ms <= 0:
        return ""
    if ms > 10 ** 14:
        ms = ms // 1000
    return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _snapshot_db(db_path, work_tmp):
    db_path = Path(db_path)
    if not db_path.is_file():
        raise RuntimeError("OpenCode DB not found: %s" % db_path)
    tmp_db = Path(work_tmp) / ("opencode-snapshot-%s.db" % os.getpid())
    try:
        tmp_db.unlink()
    except Exception:
        pass
    try:
        src = sqlite3.connect(str(db_path), timeout=15)
        dst = sqlite3.connect(str(tmp_db))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return tmp_db
    except Exception as e:
        _log("sqlite backup failed (%s); copying DB/WAL files" % e)
    try:
        shutil.copy2(str(db_path), str(tmp_db))
        for suffix in ("-wal", "-shm"):
            src_extra = Path(str(db_path) + suffix)
            if src_extra.is_file():
                shutil.copy2(str(src_extra), str(tmp_db) + suffix)
    except Exception as e:
        raise RuntimeError("could not snapshot OpenCode DB: %s" % e)
    return tmp_db


def _norm_dir(value):
    if not value:
        return ""
    return str(value).replace("/", "\\").rstrip("\\").lower()


def _pick_session(con, session_id, work):
    con.row_factory = sqlite3.Row
    if session_id:
        row = con.execute(
            "SELECT * FROM session_v2 WHERE id = ?", (session_id,)).fetchone()
        if row:
            return row
        _log("requested session %s not found; falling back to latest for workspace" % session_id)
    rows = con.execute(
        "SELECT * FROM session_v2 ORDER BY time_updated DESC").fetchall()
    if not rows:
        return None
    want = _norm_dir(work)
    if want:
        for row in rows:
            if _norm_dir(row["directory"]) == want:
                return row
    return rows[0]


def _text_from_content(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        chunks = []
        for item in value:
            if isinstance(item, str):
                chunks.append(item)
            elif isinstance(item, dict):
                for key in ("text", "content", "output", "message"):
                    if item.get(key):
                        chunks.append(_text_from_content(item.get(key)))
                        break
                else:
                    chunks.append(json.dumps(item, ensure_ascii=False))
        return "\n".join(x for x in chunks if x)
    if isinstance(value, dict):
        for key in ("text", "content", "output", "message"):
            if value.get(key):
                return _text_from_content(value.get(key))
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def _build_part(ptype, call_id, raw, secrets):
    data = _parse_json(raw)
    if not isinstance(data, dict):
        data = {"value": data}
    part = {"type": str(ptype or "unknown")}
    if call_id:
        part["call_id"] = str(call_id)

    if ptype in ("reasoning", "thinking"):
        text = data.get("text") or data.get("reasoning") or data.get("content") or ""
        part["text"] = _clean(text, secrets, MAX_REASONING_CHARS)
    elif ptype in ("text", "compaction"):
        text = data.get("text") or data.get("summary") or data.get("content") or ""
        part["text"] = _clean(text, secrets, MAX_TEXT_CHARS)
    elif ptype == "tool":
        name = str(data.get("name") or "tool")
        state = data.get("state") if isinstance(data.get("state"), dict) else {}
        status = str(state.get("status") or data.get("status") or "")
        part["name"] = name
        part["status"] = status
        inp = state.get("input")
        if inp is None:
            inp = data.get("input")
        if inp is not None:
            part["input"] = _clean(inp, secrets, MAX_TOOL_INPUT_CHARS)
        output = state.get("content")
        if output is None:
            output = state.get("output")
        if output is None:
            output = state.get("result")
        if output is None:
            output = data.get("output")
        if output is not None:
            part["output"] = _clean(_text_from_content(output), secrets, MAX_TOOL_OUTPUT_CHARS)
        err = state.get("error") or data.get("error")
        if err:
            part["error"] = _clean(err, secrets, MAX_TOOL_OUTPUT_CHARS)
    elif ptype == "error":
        part["text"] = _clean(data, secrets, MAX_JSON_CHARS)
    else:
        part["text"] = _clean(data, secrets, MAX_JSON_CHARS)
    return part


def _build_message(row, parts_rows, secrets):
    mtype = str(row["type"] or "unknown")
    raw = row["data"]
    data = _parse_json(raw)
    if not isinstance(data, dict):
        data = {"value": data} if data is not None else {}
    msg = {
        "seq": int(row["seq"] or 0),
        "type": mtype,
        "time": _ms_to_iso((data.get("time") or {}).get("created") if isinstance(data.get("time"), dict) else row["time_created"]),
        "parts": [],
    }
    if mtype == "user":
        text = data.get("text")
        if not text and data.get("content") is not None:
            text = _text_from_content(data.get("content"))
        msg["text"] = _clean(text or "", secrets, MAX_TEXT_CHARS)
    elif mtype == "compaction":
        summary = data.get("summary") or data.get("text") or ""
        msg["summary"] = _clean(summary, secrets, MAX_TEXT_CHARS)
        msg["reason"] = str(data.get("reason") or "")
        msg["status"] = str(data.get("status") or "")
    elif mtype == "idle":
        msg["outcome"] = str(data.get("outcome") or "")
        if data.get("error"):
            msg["error"] = _clean(data.get("error"), secrets, MAX_JSON_CHARS)
    else:
        text = data.get("text")
        if text:
            msg["text"] = _clean(text, secrets, MAX_TEXT_CHARS)
        elif not parts_rows:
            msg["text"] = _clean(data, secrets, MAX_JSON_CHARS)

    if isinstance(data, dict) and data.get("error") and "error" not in msg:
        msg["error"] = _clean(data.get("error"), secrets, MAX_JSON_CHARS)

    for prow in parts_rows:
        p = _build_part(prow["type"], prow["call_id"], prow["data"], secrets)
        if p:
            msg["parts"].append(p)

    # Some OpenCode versions put assistant/user content directly in the message
    # JSON rather than session_part rows; expose it as a fallback text part.
    if not msg["parts"] and mtype in ("assistant", "user") and data.get("content"):
        text = _text_from_content(data.get("content"))
        if text:
            msg["parts"].append({"type": "text",
                                 "text": _clean(text, secrets, MAX_TEXT_CHARS)})
    if mtype == "assistant" and data.get("finish"):
        msg["finish"] = str(data.get("finish"))
    return msg


def export_session(db_path, agent, work, out_dir, session_id="", reason="", run_id=""):
    agent_slug = _agent_slug(agent)
    secrets = _secret_values()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_base = _tmp_base() / ("session-export-%s-%d" % (agent_slug, int(time.time() * 1000)))
    tmp_base.mkdir(parents=True, exist_ok=True)
    try:
        snap = _snapshot_db(db_path, tmp_base)
        con = sqlite3.connect(str(snap))
        try:
            srow = _pick_session(con, session_id, work)
            if srow is None:
                raise RuntimeError("no OpenCode session found in %s" % db_path)
            srow = dict(srow)
            sid = str(srow["id"])
            con.row_factory = sqlite3.Row
            mrows = con.execute(
                "SELECT id, type, seq, time_created, data FROM session_message "
                "WHERE session_id = ? ORDER BY seq ASC", (sid,)).fetchall()
            messages = []
            for mrow in mrows:
                prows = con.execute(
                    "SELECT ordinal, type, call_id, data FROM session_part "
                    "WHERE message_id = ? ORDER BY ordinal ASC", (mrow["id"],)).fetchall()
                messages.append(_build_message(mrow, prows, secrets))
        finally:
            con.close()
    finally:
        shutil.rmtree(tmp_base, ignore_errors=True)

    exported_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta = {
        "version": 1,
        "agent": agent_slug,
        "session_id": sid,
        "title": str(srow.get("title") or ""),
        "slug": str(srow.get("slug") or ""),
        "directory": str(srow.get("directory") or ""),
        "version_opencode": str(srow.get("version") or ""),
        "session_created": _ms_to_iso(srow.get("time_created")),
        "session_updated": _ms_to_iso(srow.get("time_updated")),
        "exported_at": exported_at,
        "reason": str(reason or ""),
        "run_id": str(run_id or ""),
    }
    doc = dict(meta)
    doc["message_count"] = len(messages)
    doc["messages"] = messages
    json_text = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=False)

    counts = {}
    for m in messages:
        counts[m["type"]] = counts.get(m["type"], 0) + 1
    lines = []
    lines.append("# OpenCode session transcript - %s" % agent_slug)
    lines.append("")
    lines.append("- Session: `%s`" % sid)
    lines.append("- Title: %s" % (meta["title"] or "(untitled)"))
    lines.append("- Directory: `%s`" % meta["directory"])
    lines.append("- Session updated: %s" % (meta["session_updated"] or "unknown"))
    lines.append("- Exported: %s" % exported_at)
    if reason:
        lines.append("- Reason: %s" % reason)
    if run_id:
        lines.append("- Run: %s" % run_id)
    lines.append("- Messages: %d (%s)" % (
        len(messages),
        ", ".join("%s=%d" % (k, counts[k]) for k in sorted(counts)) or "none"))
    lines.append("- Repo archive: `%s/%s/latest.md` (branch `%s`)" % (ARCHIVE_ROOT, agent_slug, _branch_name(agent_slug)))
    lines.append("")
    lines.append("> External session archive saved to the canonical repo before restart.")
    lines.append("> It is NOT injected or restored into OpenCode; fresh sessions read")
    lines.append("> this file externally (workspace `.agent/session-log/latest.md`).")
    lines.append("")
    lines.append("---")
    lines.append("")

    for idx, m in enumerate(messages, 1):
        header = "## %d. %s (seq %d, %s)" % (
            idx, m["type"].upper(), m["seq"], m["time"] or "time unknown")
        lines.append(header)
        lines.append("")
        if m.get("reason"):
            lines.append("_reason=%s status=%s_" % (m.get("reason", ""), m.get("status", "")))
            lines.append("")
        if m.get("outcome"):
            lines.append("_outcome=%s_" % m["outcome"])
            lines.append("")
        if m.get("error"):
            lines.append("**Error:**")
            lines.append("")
            lines.append("~~~~")
            lines.append(m["error"])
            lines.append("~~~~")
            lines.append("")
        if m.get("summary"):
            lines.append("### Compaction summary")
            lines.append("")
            lines.append(m["summary"])
            lines.append("")
        if m.get("text"):
            lines.append(m["text"])
            lines.append("")
        for p in m.get("parts") or []:
            pt = p.get("type")
            if pt in ("reasoning", "thinking"):
                lines.append("### Reasoning")
                lines.append("")
                lines.append(p.get("text") or "")
                lines.append("")
            elif pt == "text":
                lines.append("### Text")
                lines.append("")
                lines.append(p.get("text") or "")
                lines.append("")
            elif pt == "tool":
                status = p.get("status") or "unknown"
                lines.append("### Tool: %s (%s)" % (p.get("name") or "tool", status))
                lines.append("")
                if p.get("input"):
                    lines.append("Input:")
                    lines.append("")
                    lines.append("~~~~")
                    lines.append(p["input"])
                    lines.append("~~~~")
                    lines.append("")
                if p.get("output"):
                    lines.append("Output:")
                    lines.append("")
                    lines.append("~~~~")
                    lines.append(p["output"])
                    lines.append("~~~~")
                    lines.append("")
                if p.get("error"):
                    lines.append("Error: %s" % p["error"])
                    lines.append("")
            elif pt == "error":
                lines.append("### Error")
                lines.append("")
                lines.append(p.get("text") or "")
                lines.append("")
            else:
                lines.append("### %s" % pt)
                lines.append("")
                lines.append(p.get("text") or "")
                lines.append("")
        lines.append("")
    md_text = "\n".join(lines).rstrip() + "\n"

    md_path = out_dir / "latest.md"
    json_path = out_dir / "latest.json"
    for path, content in ((md_path, md_text), (json_path, json_text + "\n")):
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, path)

    return {
        "ok": True,
        "agent": agent_slug,
        "session_id": sid,
        "messages": len(messages),
        "message_counts": counts,
        "md_bytes": len(md_text.encode("utf-8")),
        "json_bytes": len(json_text.encode("utf-8")),
        "md_path": str(md_path),
        "json_path": str(json_path),
        "title": meta["title"],
    }


def _git_env():
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def _remote_url():
    override = os.environ.get("DG_SESSION_ARCHIVE_REMOTE", "").strip()
    if override:
        return override
    repo = (os.environ.get("DG_PROJECT_REPO", "").strip() or DEFAULT_REPO)
    return "https://github.com/%s.git" % repo


def _git(args, cwd, check=True, binary=False):
    proc = subprocess.run(
        ["git"] + list(args), cwd=str(cwd), env=_git_env(),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=not binary, encoding=None if binary else "utf-8",
        errors=None if binary else "replace")
    if check and proc.returncode != 0:
        err = proc.stderr.decode("utf-8", "replace") if binary else proc.stderr
        out = proc.stdout.decode("utf-8", "replace") if binary else proc.stdout
        raise RuntimeError("git %s failed (%d): %s" % (
            " ".join(args), proc.returncode, (err or out or "").strip()[:500]))
    return proc


def _configure_git_auth(cwd):
    token = os.environ.get("PROJECT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("PROJECT_TOKEN is required for session archive git operations")
    helper = "!f() { echo username=x-access-token; echo \"password=$PROJECT_TOKEN\"; }; f"
    # Reset inherited helpers (credential manager / gh) so only the env-token
    # helper is used: no prompt, no stale credential.
    _git(["config", "--local", "--replace-all", "credential.helper", ""], cwd)
    _git(["config", "--local", "--add", "credential.helper", helper], cwd)
    _git(["config", "--local", "core.autocrlf", "false"], cwd)


def _set_git_user(cwd, agent_slug, label):
    _git(["config", "user.name", agent_slug], cwd)
    _git(["config", "user.email", "%s@fleet.local" % agent_slug], cwd)
    _ = label


def push_archive(agent, out_dir, reason="", run_id=""):
    agent_slug = _agent_slug(agent)
    out_dir = Path(out_dir)
    md_path = out_dir / "latest.md"
    json_path = out_dir / "latest.json"
    if not md_path.is_file() or not json_path.is_file():
        raise RuntimeError("session archive files missing in %s" % out_dir)
    token = os.environ.get("PROJECT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("PROJECT_TOKEN is required to push session archive")
    branch = _branch_name(agent_slug)
    tmp = Path(tempfile.mkdtemp(prefix="dg-session-push-", dir=str(_tmp_base())))
    try:
        _git(["init", "-q"], tmp)
        _configure_git_auth(tmp)
        _set_git_user(tmp, agent_slug, "archive")
        _git(["remote", "add", "origin", _remote_url()], tmp)
        _git(["checkout", "-q", "--orphan", "archive"], tmp)
        dest_rel = Path(ARCHIVE_ROOT) / agent_slug
        dest = tmp / dest_rel
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(md_path), str(dest / "latest.md"))
        shutil.copy2(str(json_path), str(dest / "latest.json"))
        _git(["add", "-f", ARCHIVE_ROOT], tmp)
        msg = "session archive %s: %s" % (agent_slug, reason or "restart")
        if run_id:
            msg += " (run %s)" % run_id
        _git(["commit", "-q", "-m", msg], tmp)
        sha = _git(["rev-parse", "HEAD"], tmp).stdout.strip()
        # Latest-only archive branch: one orphan snapshot commit per push so the
        # repo never accumulates old transcripts. Only this dedicated branch is
        # force-updated (never main or a task branch).
        _git(["push", "--force", "origin", "HEAD:refs/heads/%s" % branch], tmp)
        return {
            "ok": True,
            "agent": agent_slug,
            "branch": branch,
            "sha": sha,
            "path": (dest_rel / "latest.md").as_posix(),
            "url": "https://github.com/%s/tree/%s" % (
                (os.environ.get("DG_PROJECT_REPO", "").strip() or DEFAULT_REPO), branch),
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def fetch_archive(agent, dest_dir):
    agent_slug = _agent_slug(agent)
    token = os.environ.get("PROJECT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("PROJECT_TOKEN is required to fetch session archive")
    branch = _branch_name(agent_slug)
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="dg-session-fetch-", dir=str(_tmp_base())))
    try:
        _git(["init", "-q"], tmp)
        _configure_git_auth(tmp)
        _git(["remote", "add", "origin", _remote_url()], tmp)
        proc = _git([
            "fetch", "--depth=1", "origin",
            "+refs/heads/%s:refs/remotes/origin/archive" % branch,
        ], tmp, check=False)
        if proc.returncode != 0:
            detail = ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip()
            low = detail.lower()
            missing = ("couldn't find remote ref" in low
                       or "could not find remote ref" in low
                       or "remote ref does not exist" in low
                       or "no such remote ref" in low)
            if missing:
                # Fresh agent: no archive has been pushed yet. Return rc 0 with
                # ok=false so the caller does not retry in a tight loop.
                return {
                    "ok": False,
                    "agent": agent_slug,
                    "branch": branch,
                    "missing": True,
                    "reason": "no session archive yet on %s" % branch,
                }
            # Transient/auth/network failure: raise so the CLI exits non-zero and
            # the watchdog retries on the next loop instead of marking fetch done.
            raise RuntimeError("fetch archive %s failed: %s" % (branch, detail[:500]))
        base = "%s/%s/" % (ARCHIVE_ROOT, agent_slug)
        legacy_base = "%s/%s/" % (LEGACY_ARCHIVE_ROOT, agent_slug)
        files = {}
        for name in ("latest.md", "latest.json"):
            proc_show = _git(["show", "refs/remotes/origin/archive:%s%s" % (base, name)],
                             tmp, check=False, binary=True)
            if proc_show.returncode != 0:
                proc_show = _git(["show", "refs/remotes/origin/archive:%s%s" % (legacy_base, name)],
                                 tmp, check=False, binary=True)
                if proc_show.returncode != 0:
                    raise RuntimeError("session archive file missing for %s: %s" % (agent_slug, name))
            raw = proc_show.stdout
            target = dest_dir / name
            tmp_target = target.with_suffix(target.suffix + ".tmp")
            tmp_target.write_bytes(raw)
            os.replace(tmp_target, target)
            files[name] = len(raw)
        sha = _git(["rev-parse", "refs/remotes/origin/archive"], tmp).stdout.strip()
        head = _git(["log", "-1", "--format=%s", "refs/remotes/origin/archive"], tmp).stdout.strip()
        return {
            "ok": True,
            "agent": agent_slug,
            "branch": branch,
            "sha": sha,
            "commit": head,
            "dest": str(dest_dir),
            "md_bytes": files.get("latest.md", 0),
            "json_bytes": files.get("latest.json", 0),
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _cli():
    ap = argparse.ArgumentParser(description="Archive OpenCode session transcript to the canonical repo")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("export")
    p_exp.add_argument("--db", required=True)
    p_exp.add_argument("--agent", required=True)
    p_exp.add_argument("--work", default="")
    p_exp.add_argument("--out", required=True)
    p_exp.add_argument("--session-id", default="")
    p_exp.add_argument("--reason", default="")
    p_exp.add_argument("--run-id", default="")

    p_push = sub.add_parser("push")
    p_push.add_argument("--agent", required=True)
    p_push.add_argument("--out", required=True)
    p_push.add_argument("--reason", default="")
    p_push.add_argument("--run-id", default="")

    p_sync = sub.add_parser("sync")
    p_sync.add_argument("--db", required=True)
    p_sync.add_argument("--agent", required=True)
    p_sync.add_argument("--work", default="")
    p_sync.add_argument("--out", required=True)
    p_sync.add_argument("--session-id", default="")
    p_sync.add_argument("--reason", default="")
    p_sync.add_argument("--run-id", default="")

    p_fetch = sub.add_parser("fetch")
    p_fetch.add_argument("--agent", required=True)
    p_fetch.add_argument("--dest", required=True)

    args = ap.parse_args()
    try:
        if args.cmd == "export":
            res = export_session(args.db, args.agent, args.work, args.out,
                                 session_id=args.session_id, reason=args.reason,
                                 run_id=args.run_id)
            print(json.dumps(res, ensure_ascii=True))
            return 0
        if args.cmd == "push":
            res = push_archive(args.agent, args.out, reason=args.reason,
                               run_id=args.run_id)
            print(json.dumps(res, ensure_ascii=True))
            return 0
        if args.cmd == "sync":
            exp = export_session(args.db, args.agent, args.work, args.out,
                                 session_id=args.session_id, reason=args.reason,
                                 run_id=args.run_id)
            pushed = push_archive(args.agent, args.out, reason=args.reason,
                                  run_id=args.run_id)
            res = {"ok": True, "export": exp, "push": pushed}
            print(json.dumps(res, ensure_ascii=True))
            return 0
        if args.cmd == "fetch":
            res = fetch_archive(args.agent, args.dest)
            print(json.dumps(res, ensure_ascii=True))
            return 0
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=True))
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(_cli())
