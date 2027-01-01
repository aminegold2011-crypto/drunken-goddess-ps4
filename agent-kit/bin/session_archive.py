#!/usr/bin/env python3
"""Archive OpenCode chat session transcripts (seasons) to the canonical git repo.

Every season is saved externally as readable markdown + JSON on the agent's
dedicated archive branch ``agent-<N>/session-log`` under:

    seasons/agent-<N>/history/<season-id>.md
    seasons/agent-<N>/history/<season-id>.json
    seasons/agent-<N>/history/index.json
    seasons/agent-<N>/latest.md
    seasons/agent-<N>/latest.json

Previous seasons are kept in the repo (normal fast-forward commits, never
orphan force-pushes) and listed in ``history/index.json``. Legacy latest-only
archives are migrated into history on the next push, and legacy
``agent-sessions/`` paths remain readable.

It is NOT restored or injected into the OpenCode session database. Before a
replacement/restart the watchdog runs ``sync`` (export current DB session and
push a new season snapshot to the repo). On a fresh RDP the watchdog runs
``fetch`` to download the latest snapshot plus every previous season into the
workspace ``.agent/session-log/`` (``latest.md``/``latest.json`` and
``history/``). Agents can list and read previous seasons explicitly with
``list`` and ``read``; the scripts never import anything into OpenCode's DB.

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
HISTORY_DIRNAME = "history"
INDEX_FILENAME = "index.json"
ARCHIVE_VERSION = 2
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
        "title": _clean(srow.get("title") or "", secrets, 500),
        "slug": _clean(srow.get("slug") or "", secrets, 200),
        "directory": _redact(str(srow.get("directory") or ""), secrets),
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
    lines.append("- Repo archive: `%s/%s/latest.md` + `%s/%s/%s/` (previous seasons; branch `%s`)" % (
        ARCHIVE_ROOT, agent_slug, ARCHIVE_ROOT, agent_slug, HISTORY_DIRNAME, _branch_name(agent_slug)))
    lines.append("")
    lines.append("> External session archive saved to the canonical repo before restart.")
    lines.append("> It is NOT injected or restored into OpenCode; fresh sessions read")
    lines.append("> latest + previous seasons externally (`.agent/session-log/latest.md`")
    lines.append("> and `.agent/session-log/%s/`; list/read via `session_archive.py list|read`)." % HISTORY_DIRNAME)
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


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write_bytes_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _is_missing_ref_detail(detail):
    low = (detail or "").lower()
    return ("couldn't find remote ref" in low
            or "could not find remote ref" in low
            or "remote ref does not exist" in low
            or "no such remote ref" in low)


def _season_id_for(meta, existing_ids):
    exported = str((meta or {}).get("exported_at") or "")
    stamp = re.sub(r"[^0-9TZ]", "", exported.replace("-", "").replace(":", ""))
    if not re.match(r"^\d{8}T\d{6}Z$", stamp):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session_id = str((meta or {}).get("session_id") or "")
    frag = re.sub(r"[^A-Za-z0-9]", "", session_id).lower()[:8]
    base = stamp + ("-" + frag if frag else "")
    season_id = base
    counter = 2
    while season_id in existing_ids:
        season_id = "%s-%d" % (base, counter)
        counter += 1
    return season_id


def _entry_from_meta(season_id, meta, md_bytes, json_bytes):
    meta = meta if isinstance(meta, dict) else {}
    try:
        message_count = int(meta.get("message_count") or 0)
    except Exception:
        message_count = 0
    return {
        "id": season_id,
        "archived_at": str(meta.get("exported_at") or _now_iso()),
        "session_id": str(meta.get("session_id") or ""),
        "title": str(meta.get("title") or ""),
        "reason": str(meta.get("reason") or ""),
        "run_id": str(meta.get("run_id") or ""),
        "session_updated": str(meta.get("session_updated") or ""),
        "message_count": message_count,
        "md": "%s/%s.md" % (HISTORY_DIRNAME, season_id),
        "json": "%s/%s.json" % (HISTORY_DIRNAME, season_id),
        "md_bytes": int(md_bytes),
        "json_bytes": int(json_bytes),
    }


def _empty_index(agent_slug, branch):
    return {
        "version": ARCHIVE_VERSION,
        "agent": agent_slug,
        "branch": branch,
        "latest": "",
        "updated_at": "",
        "seasons": [],
    }


def _parse_meta_bytes(raw):
    try:
        meta = json.loads(raw.decode("utf-8", "replace"))
        return meta if isinstance(meta, dict) else {}
    except Exception:
        return {}


def _read_index_file(path):
    path = Path(path)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("seasons"), list):
        return None
    return data


def _find_legacy_latest(tmp, agent_slug):
    for root in (ARCHIVE_ROOT, LEGACY_ARCHIVE_ROOT):
        d = Path(tmp) / root / agent_slug
        md = d / "latest.md"
        js = d / "latest.json"
        if md.is_file() and not md.is_symlink() and js.is_file() and not js.is_symlink():
            return md, js
    return None


def _legacy_season(tmp, agent_slug):
    legacy = _find_legacy_latest(tmp, agent_slug)
    if not legacy:
        return None
    md_path, json_path = legacy
    md_bytes = md_path.read_bytes()
    json_bytes = json_path.read_bytes()
    meta = _parse_meta_bytes(json_bytes)
    season_id = _season_id_for(meta, set())
    entry = _entry_from_meta(season_id, meta, len(md_bytes), len(json_bytes))
    return season_id, entry, md_bytes, json_bytes


def _load_index_for_push(tmp, agent_slug, branch):
    agent_dir = Path(tmp) / ARCHIVE_ROOT / agent_slug
    data = _read_index_file(agent_dir / HISTORY_DIRNAME / INDEX_FILENAME)
    if data is not None:
        seasons = [e for e in data.get("seasons", []) if isinstance(e, dict) and e.get("id")]
        data["seasons"] = seasons
        data["version"] = ARCHIVE_VERSION
        data["agent"] = agent_slug
        data["branch"] = branch
        if not data.get("latest") and seasons:
            data["latest"] = str(seasons[-1].get("id") or "")
        return data
    index = _empty_index(agent_slug, branch)
    legacy = _legacy_season(tmp, agent_slug)
    if legacy:
        season_id, entry, md_bytes, json_bytes = legacy
        hist_dir = agent_dir / HISTORY_DIRNAME
        hist_dir.mkdir(parents=True, exist_ok=True)
        _write_bytes_atomic(hist_dir / (season_id + ".md"), md_bytes)
        _write_bytes_atomic(hist_dir / (season_id + ".json"), json_bytes)
        index["seasons"].append(entry)
        index["latest"] = season_id
    return index


def _open_archive_branch(agent_slug):
    branch = _branch_name(agent_slug)
    tmp = Path(tempfile.mkdtemp(prefix="dg-session-branch-", dir=str(_tmp_base())))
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
            if _is_missing_ref_detail(detail):
                shutil.rmtree(tmp, ignore_errors=True)
                return None, branch, detail
            raise RuntimeError("fetch archive %s failed: %s" % (branch, detail[:500]))
        _git(["checkout", "-q", "-B", "archive", "refs/remotes/origin/archive"], tmp)
        return tmp, branch, ""
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def _index_for_checkout(tmp, agent_slug, branch):
    agent_dir = Path(tmp) / ARCHIVE_ROOT / agent_slug
    data = _read_index_file(agent_dir / HISTORY_DIRNAME / INDEX_FILENAME)
    if data is not None:
        seasons = [e for e in data.get("seasons", []) if isinstance(e, dict) and e.get("id")]
        data["seasons"] = seasons
        data["version"] = data.get("version") or ARCHIVE_VERSION
        data["agent"] = agent_slug
        data["branch"] = branch
        if not data.get("latest") and seasons:
            data["latest"] = str(seasons[-1].get("id") or "")
        return data
    legacy = _legacy_season(tmp, agent_slug)
    if legacy:
        season_id, entry, _, _ = legacy
        return {
            "version": 1,
            "agent": agent_slug,
            "branch": branch,
            "latest": season_id,
            "seasons": [entry],
        }
    return None


def _push_archive_once(agent_slug, branch, md_bytes, json_bytes, latest_meta, reason, run_id):
    tmp, branch, _ = _open_archive_branch(agent_slug)
    if tmp is None:
        tmp = Path(tempfile.mkdtemp(prefix="dg-session-push-", dir=str(_tmp_base())))
        _git(["init", "-q"], tmp)
        _configure_git_auth(tmp)
        _git(["remote", "add", "origin", _remote_url()], tmp)
        _git(["checkout", "-q", "--orphan", "archive"], tmp)
    try:
        _set_git_user(tmp, agent_slug, "archive")
        index = _load_index_for_push(tmp, agent_slug, branch)
        existing_ids = {str(e.get("id")) for e in index.get("seasons", [])
                        if isinstance(e, dict) and e.get("id")}
        season_id = _season_id_for(latest_meta, existing_ids)
        agent_dir = tmp / ARCHIVE_ROOT / agent_slug
        hist_dir = agent_dir / HISTORY_DIRNAME
        hist_dir.mkdir(parents=True, exist_ok=True)
        _write_bytes_atomic(hist_dir / (season_id + ".md"), md_bytes)
        _write_bytes_atomic(hist_dir / (season_id + ".json"), json_bytes)
        _write_bytes_atomic(agent_dir / "latest.md", md_bytes)
        _write_bytes_atomic(agent_dir / "latest.json", json_bytes)
        entry = _entry_from_meta(season_id, latest_meta, len(md_bytes), len(json_bytes))
        seasons = [e for e in index.get("seasons", [])
                   if isinstance(e, dict) and e.get("id")]
        seasons.append(entry)
        seasons.sort(key=lambda e: (str(e.get("archived_at") or ""), str(e.get("id") or "")))
        index = {
            "version": ARCHIVE_VERSION,
            "agent": agent_slug,
            "branch": branch,
            "latest": season_id,
            "updated_at": _now_iso(),
            "seasons": seasons,
        }
        _write_bytes_atomic(
            hist_dir / INDEX_FILENAME,
            (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        _git(["add", "-f", ARCHIVE_ROOT], tmp)
        msg = "session archive %s: %s" % (agent_slug, reason or "restart")
        if run_id:
            msg += " (run %s)" % run_id
        msg += " [season %s]" % season_id
        _git(["commit", "-q", "-m", msg], tmp)
        sha = _git(["rev-parse", "HEAD"], tmp).stdout.strip()
        push_proc = _git(["push", "origin", "HEAD:refs/heads/%s" % branch], tmp, check=False)
        if push_proc.returncode != 0:
            detail = ((push_proc.stderr or "") + "\n" + (push_proc.stdout or "")).strip()
            raise RuntimeError("git push failed: %s" % detail[:500])
        return {
            "ok": True,
            "agent": agent_slug,
            "branch": branch,
            "sha": sha,
            "season_id": season_id,
            "seasons_count": len(seasons),
            "path": (Path(ARCHIVE_ROOT) / agent_slug / "latest.md").as_posix(),
            "season_md": (Path(ARCHIVE_ROOT) / agent_slug / HISTORY_DIRNAME / (season_id + ".md")).as_posix(),
            "season_json": (Path(ARCHIVE_ROOT) / agent_slug / HISTORY_DIRNAME / (season_id + ".json")).as_posix(),
            "history_index": (Path(ARCHIVE_ROOT) / agent_slug / HISTORY_DIRNAME / INDEX_FILENAME).as_posix(),
            "url": "https://github.com/%s/tree/%s" % (
                (os.environ.get("DG_PROJECT_REPO", "").strip() or DEFAULT_REPO), branch),
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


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
    md_bytes = md_path.read_bytes()
    json_bytes = json_path.read_bytes()
    latest_meta = _parse_meta_bytes(json_bytes)
    branch = _branch_name(agent_slug)
    last_error = None
    for attempt in range(1, 4):
        try:
            return _push_archive_once(agent_slug, branch, md_bytes, json_bytes,
                                      latest_meta, reason, run_id)
        except Exception as e:
            last_error = e
            if attempt < 3:
                time.sleep(1.5 * attempt)
    raise RuntimeError("push session archive failed after 3 attempts: %s" % last_error)


def _copy_history_dir(src_hist, dest_hist):
    dest_hist = Path(dest_hist)
    dest_hist.mkdir(parents=True, exist_ok=True)
    copied = {}
    src_hist = Path(src_hist)
    if not src_hist.is_dir():
        return copied
    for ent in sorted(src_hist.iterdir()):
        if not ent.is_file() or ent.is_symlink():
            continue
        name = ent.name
        if not re.match(r"^[A-Za-z0-9._-]+$", name):
            continue
        if not (name == INDEX_FILENAME or name.endswith(".md") or name.endswith(".json")):
            continue
        raw = ent.read_bytes()
        _write_bytes_atomic(dest_hist / name, raw)
        copied[name] = len(raw)
    return copied


def fetch_archive(agent, dest_dir):
    agent_slug = _agent_slug(agent)
    token = os.environ.get("PROJECT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("PROJECT_TOKEN is required to fetch session archive")
    branch = _branch_name(agent_slug)
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    tmp, branch, _ = _open_archive_branch(agent_slug)
    if tmp is None:
        # Fresh agent: no archive has been pushed yet. Return rc 0 with ok=false
        # so the caller does not retry in a tight loop.
        return {
            "ok": False,
            "agent": agent_slug,
            "branch": branch,
            "missing": True,
            "reason": "no session archive yet on %s" % branch,
        }
    try:
        files = {}
        for name in ("latest.md", "latest.json"):
            src = None
            for root in (ARCHIVE_ROOT, LEGACY_ARCHIVE_ROOT):
                candidate = tmp / root / agent_slug / name
                if candidate.is_file() and not candidate.is_symlink():
                    src = candidate
                    break
            if src is None:
                raise RuntimeError("session archive file missing for %s: %s" % (agent_slug, name))
            raw = src.read_bytes()
            _write_bytes_atomic(dest_dir / name, raw)
            files[name] = len(raw)
        copied = _copy_history_dir(
            tmp / ARCHIVE_ROOT / agent_slug / HISTORY_DIRNAME,
            dest_dir / HISTORY_DIRNAME)
        sha = _git(["rev-parse", "refs/remotes/origin/archive"], tmp).stdout.strip()
        head = _git(["log", "-1", "--format=%s", "refs/remotes/origin/archive"], tmp).stdout.strip()
        index = _local_index(dest_dir, agent_slug, branch)
        seasons = [str(e.get("id")) for e in (index or {}).get("seasons", [])
                   if isinstance(e, dict) and e.get("id")]
        return {
            "ok": True,
            "agent": agent_slug,
            "branch": branch,
            "sha": sha,
            "commit": head,
            "dest": str(dest_dir),
            "md_bytes": files.get("latest.md", 0),
            "json_bytes": files.get("latest.json", 0),
            "history_files": len(copied),
            "seasons_count": len(seasons),
            "seasons": seasons,
            "latest_season": (index or {}).get("latest", ""),
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _local_index(source_dir, agent_slug, branch):
    source_dir = Path(source_dir)
    data = _read_index_file(source_dir / HISTORY_DIRNAME / INDEX_FILENAME)
    if data is not None:
        seasons = [e for e in data.get("seasons", []) if isinstance(e, dict) and e.get("id")]
        data["seasons"] = seasons
        data["agent"] = agent_slug
        data["branch"] = branch
        if not data.get("latest") and seasons:
            data["latest"] = str(seasons[-1].get("id") or "")
        return data
    latest_md = source_dir / "latest.md"
    latest_json = source_dir / "latest.json"
    if latest_json.is_file() and not latest_json.is_symlink():
        raw = latest_json.read_bytes()
        meta = _parse_meta_bytes(raw)
        season_id = _season_id_for(meta, set())
        entry = _entry_from_meta(
            season_id, meta,
            latest_md.stat().st_size if latest_md.is_file() else 0,
            len(raw))
        entry["md"] = "latest.md"
        entry["json"] = "latest.json"
        return {
            "version": 1,
            "agent": agent_slug,
            "branch": branch,
            "latest": season_id,
            "seasons": [entry],
        }
    return None


def list_archive(agent, source_dir=""):
    agent_slug = _agent_slug(agent)
    branch = _branch_name(agent_slug)
    if source_dir:
        index = _local_index(source_dir, agent_slug, branch)
        if index is None:
            return {"ok": False, "agent": agent_slug, "branch": branch,
                    "missing": True, "reason": "no local session archive in %s" % source_dir,
                    "seasons": [], "count": 0}
        return {"ok": True, "agent": agent_slug, "branch": branch,
                "source": str(source_dir), "latest": index.get("latest", ""),
                "seasons": index.get("seasons", []),
                "count": len(index.get("seasons", []))}
    tmp, branch, _ = _open_archive_branch(agent_slug)
    if tmp is None:
        return {"ok": False, "agent": agent_slug, "branch": branch,
                "missing": True, "reason": "no session archive yet on %s" % branch,
                "seasons": [], "count": 0}
    try:
        index = _index_for_checkout(tmp, agent_slug, branch)
        sha = _git(["rev-parse", "refs/remotes/origin/archive"], tmp).stdout.strip()
        if index is None:
            return {"ok": False, "agent": agent_slug, "branch": branch,
                    "sha": sha, "missing": True,
                    "reason": "archive branch %s has no seasons" % branch,
                    "seasons": [], "count": 0}
        return {
            "ok": True,
            "agent": agent_slug,
            "branch": branch,
            "sha": sha,
            "latest": index.get("latest", ""),
            "seasons": index.get("seasons", []),
            "count": len(index.get("seasons", [])),
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _resolve_season(index, season):
    season = str(season or "latest").strip()
    seasons = [e for e in (index.get("seasons") or [])
               if isinstance(e, dict) and e.get("id")]
    if season == "latest":
        latest_id = str(index.get("latest") or (str(seasons[-1].get("id")) if seasons else ""))
        for e in seasons:
            if str(e.get("id")) == latest_id:
                return e
        if seasons:
            return seasons[-1]
        raise RuntimeError("no archived seasons found")
    for e in seasons:
        if str(e.get("id")) == season:
            return e
    matches = [e for e in seasons if str(e.get("id")).startswith(season)]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise RuntimeError("season prefix %r is ambiguous: %s" % (
            season, ", ".join(str(e.get("id")) for e in matches)))
    ids = ", ".join(str(e.get("id")) for e in seasons) or "none"
    raise RuntimeError("season %r not found; available: %s" % (season, ids))


def _safe_subpath(base, rel):
    base = Path(base).resolve()
    rel = str(rel or "").replace("\\", "/")
    if not rel or rel.startswith("/") or ".." in rel.split("/"):
        return None
    target = (base / rel).resolve()
    try:
        target.relative_to(base)
    except Exception:
        return None
    return target


def read_archive(agent, season="latest", part="md", out_path="", source_dir=""):
    agent_slug = _agent_slug(agent)
    branch = _branch_name(agent_slug)
    part_norm = str(part or "md").strip().lower()
    if part_norm in ("md", "markdown", "markdown.md"):
        part_norm = "md"
    elif part_norm == "json":
        part_norm = "json"
    else:
        raise RuntimeError("part must be 'md' or 'json' (got %r)" % (part,))
    if source_dir:
        base = Path(source_dir)
        index = _local_index(base, agent_slug, branch)
        if index is None:
            raise RuntimeError("no local session archive in %s" % base)
        entry = _resolve_season(index, season)
        target = _safe_subpath(base, entry.get(part_norm))
        if target is None or not target.is_file() or target.is_symlink():
            fallback = _safe_subpath(base, "latest.%s" % part_norm)
            if fallback is None or not fallback.is_file() or fallback.is_symlink():
                raise RuntimeError("session archive file missing for %s season %s (%s)" % (
                    agent_slug, entry.get("id"), part_norm))
            target = fallback
        raw = target.read_bytes()
        season_id = str(entry.get("id") or "")
        rel_path = str(target.relative_to(base.resolve()))
    else:
        tmp, branch, _ = _open_archive_branch(agent_slug)
        if tmp is None:
            raise RuntimeError("no session archive yet on %s" % branch)
        try:
            index = _index_for_checkout(tmp, agent_slug, branch)
            if index is None:
                raise RuntimeError("archive branch %s has no seasons" % branch)
            entry = _resolve_season(index, season)
            season_id = str(entry.get("id") or "")
            candidates = []
            rel = str(entry.get(part_norm) or "")
            if rel:
                candidates.append((Path(ARCHIVE_ROOT) / agent_slug / rel).as_posix())
            candidates.append((Path(ARCHIVE_ROOT) / agent_slug / ("latest.%s" % part_norm)).as_posix())
            candidates.append((Path(LEGACY_ARCHIVE_ROOT) / agent_slug / ("latest.%s" % part_norm)).as_posix())
            target = None
            rel_path = ""
            for cand in candidates:
                p = _safe_subpath(tmp, cand)
                if p is not None and p.is_file() and not p.is_symlink():
                    target = p
                    rel_path = cand
                    break
            if target is None:
                raise RuntimeError("session archive file missing for %s season %s (%s)" % (
                    agent_slug, season_id, part_norm))
            raw = target.read_bytes()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    text = _redact(raw.decode("utf-8", "replace"), _secret_values())
    out_data = text.encode("utf-8")
    summary = {
        "ok": True,
        "agent": agent_slug,
        "branch": branch,
        "season": season_id,
        "part": part_norm,
        "path": rel_path,
        "bytes": len(out_data),
        "session_id": str(entry.get("session_id") or ""),
        "archived_at": str(entry.get("archived_at") or ""),
        "reason": str(entry.get("reason") or ""),
        "run_id": str(entry.get("run_id") or ""),
        "title": str(entry.get("title") or ""),
    }
    if out_path:
        out_p = Path(out_path)
        _write_bytes_atomic(out_p, out_data)
        summary["out"] = str(out_p)
        return summary
    summary["text"] = text
    return summary


def _cli():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Archive OpenCode session transcripts (seasons) to the canonical repo")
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

    p_list = sub.add_parser("list")
    p_list.add_argument("--agent", required=True)
    p_list.add_argument("--source", default="")
    p_list.add_argument("--json", action="store_true")

    p_read = sub.add_parser("read")
    p_read.add_argument("--agent", required=True)
    p_read.add_argument("--season", default="latest")
    p_read.add_argument("--part", default="md")
    p_read.add_argument("--out", default="")
    p_read.add_argument("--source", default="")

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
        if args.cmd == "list":
            res = list_archive(args.agent, source_dir=args.source)
            if args.json:
                print(json.dumps(res, ensure_ascii=True))
            elif not res.get("ok"):
                print("(no archived seasons for agent) %s" % (res.get("reason") or ""))
            else:
                print("agent=%s branch=%s latest=%s seasons=%d%s" % (
                    res.get("agent"), res.get("branch"), res.get("latest") or "-",
                    res.get("count", 0),
                    (" source=%s" % res["source"]) if res.get("source") else ""))
                for e in res.get("seasons") or []:
                    mark = "*" if str(e.get("id")) == str(res.get("latest")) else " "
                    title = str(e.get("title") or "").replace("\n", " ")[:80]
                    print("%s %s  %s  session=%s  reason=%s  messages=%s  md=%sB json=%sB  %s" % (
                        mark, e.get("id"), e.get("archived_at") or "?",
                        e.get("session_id") or "?", e.get("reason") or "-",
                        e.get("message_count", 0), e.get("md_bytes", 0),
                        e.get("json_bytes", 0), title))
            return 0
        if args.cmd == "read":
            res = read_archive(args.agent, season=args.season, part=args.part,
                               out_path=args.out, source_dir=args.source)
            if args.out:
                print(json.dumps(res, ensure_ascii=True))
            else:
                sys.stdout.write(res.pop("text", ""))
                if not res.get("text"):
                    pass
            return 0
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=True))
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(_cli())
