#!/usr/bin/env python3
"""Periodic checkpoint/restore for agent workflow workspaces (stdlib only).

State is stored as assets on the GitHub release tagged ``agent-state``:
  - state-<agent>-<ts>.json          manifest (latest complete snapshot)
  - state-<agent>-<ts>-pNN.tgz       tar.gz parts with changed/new files

Snapshots are incremental during a run (unchanged files are reused from
earlier parts) and always self-contained relative to the pristine workspace
baseline created by ``prepare_baseline``. Only allowlisted durable agent files
are captured and restored (workspace repo/work, task assignment/progress,
AGENTS.md and agent-kit helpers), so a replacement RDP resumes the same task.
OpenCode runtime state (session DB, config, auth/cache), the local share-folder
copy (re-provisioned fresh from repo agent-kit/files on every RDP),
diagnostics, downloads and other non-allowlisted paths are never restored:
every RDP starts with a completely fresh OpenCode and fresh kit. Session
transcripts (seasons) are archived externally to the repo under
seasons/agent-<N>/history/<season-id>.md + .json (plus latest.md/.json and
history/index.json) on branch agent-<N>/session-log, preserving previous
seasons, and fetched into .agent/session-log/latest.md + history/ (never
injected into OpenCode; list/read with session_archive.py list|read).
"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath

RELEASE_TAG = "agent-state"
RELEASE_NAME = "Agent state checkpoints"
STATE_KEY = "state/opencode/opencode.db"
PART_TARGET = 192 * 1024 * 1024          # target size per uploaded part
MAX_PART = 1900 * 1024 * 1024             # GitHub release asset hard limit (~2 GB)
MAX_RESTORE_MEMBER = 128 * 1024 * 1024     # skip oversized build/staging artifacts on restore
KEEP_LAST = 3                             # manifests kept per agent (fallback if newest is corrupt)


def _log(msg):
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [checkpoint] {msg}", flush=True)


def temp_root():
    base = (os.environ.get("DG_CHECKPOINT_STATE_DIR")
            or os.environ.get("RUNNER_TEMP")
            or tempfile.gettempdir())
    root = Path(base) / "dg-checkpoints"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _opencode_db_path():
    override = os.environ.get("DG_OPENCODE_DB", "").strip()
    if override:
        return Path(override)
    return Path.home() / ".local/share/opencode/opencode.db"


def _downloads_dir():
    override = os.environ.get("DG_DOWNLOADS_DIR", "").strip()
    if override:
        return Path(override)
    return Path.home() / "Downloads"


def _baseline_path(agent):
    return temp_root() / f"baseline-{agent}.json"


def _state_path(agent):
    return temp_root() / f"state-{agent}.json"


def _sha256_file(path, bufsize=1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(bufsize)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


class _HashingReader:
    """File wrapper that hashes exactly the bytes a tarfile addfile() consumed."""

    def __init__(self, raw):
        self._raw = raw
        self.hash = hashlib.sha256()
        self.count = 0

    def read(self, size=-1):
        data = self._raw.read(size)
        if data:
            self.hash.update(data)
            self.count += len(data)
        return data


def _load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return default


def _save_json(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True))
    os.replace(tmp, p)


def _iter_tree(root, prefix):
    root = Path(root)
    if not root.is_dir():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git",)]
        for fn in filenames:
            p = Path(dirpath) / fn
            try:
                if p.is_symlink() or not p.is_file():
                    continue
                rel = p.relative_to(root).as_posix()
            except Exception:
                continue
            yield prefix + rel, p


def _is_durable_agent_key(key):
    """Durable agent progress that must survive a replacement RDP.

    current-task.json is sanitized after restore (session pointers stripped) so
    the new RDP resumes the owned task in a brand-new OpenCode session. Progress
    and notes are plain workspace data and are safe to restore.
    """
    if key == "workspace/.agent/current-task.json":
        return True
    if key.startswith("workspace/.agent/progress/"):
        return True
    if key.startswith("workspace/.agent/notes/"):
        return True
    return False


RESTORE_ALLOWED_EXACT = frozenset({
    "workspace/TASK.md",
    "workspace/AGENTS.md",
    "workspace/GLOBAL_AGENTS.md",
})
RESTORE_ALLOWED_PREFIXES = (
    "workspace/repo/",
    "workspace/work/",
    "workspace/bin/",
    "workspace/skills/",
)
# Share snapshots (workspace files/ mirror or repo/agent-kit/files checkout) are
# reference data, not durable agent state: every RDP gets the current snapshot
# from the repo instead of restoring a potentially stale checkpoint copy.
SHARE_EXCLUDED_PREFIXES = (
    "workspace/files/",
    "workspace/repo/agent-kit/files/",
)


def _is_restore_allowed(key):
    """Explicit allowlist of durable agent files safe/useful to restore.

    Anything not listed here is skipped even if an old manifest contains it:
    OpenCode state/session DB/config/auth/cache, share-folder copies (phone
    snapshot, workspace mirror or repo agent-kit/files checkout), .agent
    runtime/watchdog/session-log state and diagnostics, Downloads, and stale
    scratch paths outside repo/work.
    """
    if key.startswith(SHARE_EXCLUDED_PREFIXES):
        return False
    if key in RESTORE_ALLOWED_EXACT:
        return True
    if key.startswith(RESTORE_ALLOWED_PREFIXES):
        return True
    return _is_durable_agent_key(key)


def _iter_current(work):
    for key, p in _iter_tree(work, "workspace/"):
        if _is_restore_allowed(key):
            yield key, p


def _safe_rel(rel):
    pp = PurePosixPath(rel)
    return (not pp.is_absolute()) and all(part not in ("..", "") for part in pp.parts)


def _key_to_path(key, work, home=None):
    if key.startswith("workspace/"):
        rel = key[len("workspace/"):]
        if not _safe_rel(rel):
            raise ValueError(f"unsafe checkpoint path: {key!r}")
        return Path(work) / rel
    if key.startswith("home/Downloads/"):
        rel = key[len("home/Downloads/"):]
        if not _safe_rel(rel):
            raise ValueError(f"unsafe checkpoint path: {key!r}")
        return _downloads_dir() / rel
    if key == STATE_KEY:
        return _opencode_db_path()
    raise ValueError(f"unknown checkpoint key: {key!r}")


def prepare_baseline(work, agent):
    """Record the pristine (pre-restore) workspace state used for delta detection."""
    work = Path(work).resolve()
    entries = {}
    for key, p in _iter_current(work):
        try:
            st = p.stat()
            entries[key] = {
                "size": st.st_size,
                "mtime": st.st_mtime_ns,
                "sha256": _sha256_file(p),
            }
        except Exception as e:
            _log(f"baseline skip {key}: {e}")
    _save_json(_baseline_path(agent), entries)
    _log(f"baseline recorded agent={agent} files={len(entries)}")
    return entries


def _backup_state_db(temp_dir):
    src = _opencode_db_path()
    if not src.is_file():
        return None
    dst = Path(temp_dir) / f"opencode-{os.getpid()}-{int(time.time() * 1000)}.db"
    try:
        dst.unlink()
    except Exception:
        pass
    for attempt in range(3):
        try:
            s = sqlite3.connect(str(src), timeout=10)
            d = sqlite3.connect(str(dst))
            try:
                s.backup(d)
            finally:
                d.close()
                s.close()
            return dst
        except Exception as e:
            try:
                if dst.exists():
                    dst.unlink()
            except Exception:
                pass
            if attempt == 2:
                _log(f"sqlite backup failed: {e}")
            time.sleep(0.5)
    try:
        shutil.copy2(src, dst)
        return dst
    except Exception:
        return None


def _normalize_restored_db(path):
    """Clear stale in-flight flags left by a runner that died/was cancelled mid-turn.

    OpenCode's server auto-resumes any session whose last assistant message
    never reached ``time.completed`` (it injects "The server restarted while
    you were working. Continue from where you left off").  The watchdog opens a
    fresh session for the restored board assignment, so an auto-resumed old
    session would run concurrently with the new one and corrupt the shared
    workspace.  Close every dangling assistant turn and running tool here
    before the OpenCode service (re)starts, and drop undelivered inbox items.
    """
    try:
        con = sqlite3.connect(str(path), timeout=10)
        try:
            cur = con.cursor()
            tables = {r[0] for r in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if "session_v2" in tables:
                cols = {r[1] for r in cur.execute('PRAGMA table_info("session_v2")')}
                if "time_busy" in cols:
                    cur.execute('UPDATE "session_v2" SET time_busy=NULL '
                                'WHERE time_busy IS NOT NULL')
                # SessionRestart resumes every session with time_suspended set;
                # clear the suspension/lease so restored sessions stay dormant.
                if "time_suspended" in cols:
                    cur.execute('UPDATE "session_v2" SET time_suspended=NULL '
                                'WHERE time_suspended IS NOT NULL')
                if "resume_attempts" in cols:
                    cur.execute('UPDATE "session_v2" SET resume_attempts=0 '
                                'WHERE resume_attempts != 0')
                if "doorbell" in cols:
                    cur.execute('UPDATE "session_v2" SET doorbell=0 '
                                'WHERE doorbell != 0')
            if "session_message" in tables:
                now_ms = int(time.time() * 1000)
                rows = cur.execute(
                    "SELECT id, data FROM session_message WHERE type='assistant'"
                ).fetchall()
                for mid, raw in rows:
                    try:
                        d = json.loads(raw)
                    except Exception:
                        continue
                    if not isinstance(d, dict):
                        continue
                    t = d.get("time")
                    if not isinstance(t, dict) or t.get("completed"):
                        continue
                    end_ms = t.get("streamed") or t.get("firstToken") or t.get("created") or now_ms
                    t["completed"] = end_ms
                    d["finish"] = "error"
                    d["error"] = {"type": "aborted",
                                  "message": "Interrupted by checkpoint restore"}
                    cur.execute("UPDATE session_message SET data=? WHERE id=?",
                                (json.dumps(d, separators=(",", ":")), mid))
                    if "session_part" not in tables:
                        continue
                    prows = cur.execute(
                        "SELECT ordinal, type, data FROM session_part WHERE message_id=?",
                        (mid,)).fetchall()
                    for ordinal, ptype, praw in prows:
                        try:
                            pd = json.loads(praw)
                        except Exception:
                            continue
                        if not isinstance(pd, dict):
                            continue
                        changed = False
                        pt = pd.get("time")
                        if isinstance(pt, dict) and not pt.get("completed"):
                            pt["completed"] = pt.get("created") or end_ms
                            changed = True
                        if ptype == "tool":
                            st = pd.get("state")
                            if isinstance(st, dict) and st.get("status") in ("running", "pending"):
                                st["status"] = "error"
                                st.setdefault("input", {})
                                st["error"] = {"type": "aborted",
                                               "message": "Tool execution interrupted by checkpoint restore: "
                                                          + str(pd.get("name", "tool"))}
                                changed = True
                        if changed:
                            cur.execute(
                                "UPDATE session_part SET data=? WHERE message_id=? AND ordinal=?",
                                (json.dumps(pd, separators=(",", ":")), mid, ordinal))
            if "session_inbox" in tables:
                cur.execute('DELETE FROM "session_inbox"')
            if "job" in tables:
                cols = {r[1] for r in cur.execute('PRAGMA table_info("job")')}
                if "status" in cols:
                    cur.execute(
                        'UPDATE "job" SET status=\'error\', error=\'Interrupted by checkpoint restore\' '
                        "WHERE status IN ('running','pending','queued')")
            con.commit()
        finally:
            con.close()
    except Exception as e:
        _log(f"restored db normalize skipped: {e}")


def _scan_changes(work, baseline):
    current = {}
    for key, p in _iter_current(work):
        try:
            current[key] = (p, p.stat())
        except Exception:
            continue
    changed = []
    for key, (p, st) in current.items():
        b = baseline.get(key)
        if b and b.get("size") == st.st_size and b.get("mtime") == st.st_mtime_ns:
            continue
        try:
            digest = _sha256_file(p)
        except Exception:
            continue
        if b and b.get("sha256") == digest:
            continue
        changed.append({"key": key, "path": str(p), "size": st.st_size, "sha256": digest})
    deleted = [k for k in baseline.keys() if k not in current]
    return changed, sorted(deleted)


# ---------------------------------------------------------------------------
# GitHub release asset store
# ---------------------------------------------------------------------------
class GitHubHttpError(RuntimeError):
    def __init__(self, code, reason, body="", retry_after=""):
        self.code = code
        self.reason = reason
        self.body = body
        self.retry_after = retry_after
        super().__init__(f"HTTP {code} {reason}: {body}" if body else f"HTTP {code} {reason}")


class GitHubReleaseStore:
    def __init__(self, repo, token):
        self.repo = repo
        self.token = token
        self.api = "https://api.github.com"
        self.release = None

    def _headers(self, extra=None):
        h = {
            "Authorization": "Bearer " + self.token,
            "Accept": "application/vnd.github+json",
            "User-Agent": "dg-agent-checkpoint",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if extra:
            h.update(extra)
        return h

    def _json(self, method, url, payload=None, timeout=60):
        data = json.dumps(payload).encode() if payload is not None else None
        headers = self._headers({"Content-Type": "application/json"} if data is not None else None)
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
        except urllib.error.HTTPError as e:
            try:
                body = e.read().decode("utf-8", "ignore")[:300]
            except Exception:
                body = ""
            raise GitHubHttpError(e.code, str(e.reason), body, e.headers.get("Retry-After", "")) from e
        return json.loads(body) if body else None

    def get_release(self, create=False, refresh=False):
        if self.release is not None and not refresh:
            return self.release
        url = f"{self.api}/repos/{self.repo}/releases/tags/{RELEASE_TAG}"
        try:
            rel = self._json("GET", url)
        except GitHubHttpError as e:
            if e.code != 404:
                raise
            if not create:
                return None
            try:
                rel = self._json(
                    "POST", f"{self.api}/repos/{self.repo}/releases",
                    {"tag_name": RELEASE_TAG, "name": RELEASE_NAME, "prerelease": True,
                     "body": "Automatic periodic checkpoints of agent workspaces/downloads "
                             "(used by agent.yml / action_runner.py)."})
            except GitHubHttpError as e2:
                if e2.code == 422:
                    rel = self._json("GET", url)
                else:
                    raise
        self.release = rel
        return rel

    def list_assets(self, fresh=False):
        rel = self.get_release(create=False, refresh=fresh)
        if not rel:
            return []
        # Release responses embed the complete asset list in a single API call
        # (verified >500 assets); paginating /releases/{id}/assets (5+ calls per
        # restore) contributed to GitHub secondary rate limits / 403s.
        embedded = rel.get("assets")
        if isinstance(embedded, list):
            return embedded
        out = []
        page = 1
        while True:
            chunk = self._json(
                "GET",
                f"{self.api}/repos/{self.repo}/releases/{rel['id']}/assets?per_page=100&page={page}")
            if not chunk:
                break
            out.extend(chunk)
            if len(chunk) < 100:
                break
            page += 1
        return out

    def upload_asset(self, name, path, content_type="application/octet-stream"):
        rel = self.get_release(create=True)
        path = Path(path)
        size = path.stat().st_size
        url = (f"https://uploads.github.com/repos/{self.repo}/releases/{rel['id']}"
               f"/assets?name={urllib.parse.quote(name)}")
        last_err = None
        for attempt in range(1, 4):
            try:
                with open(path, "rb") as f:
                    headers = self._headers({
                        "Content-Type": content_type,
                        "Content-Length": str(size),
                    })
                    req = urllib.request.Request(url, data=f, method="POST", headers=headers)
                    with urllib.request.urlopen(req, timeout=900) as r:
                        asset = json.loads(r.read())
                if self.release is not None and isinstance(self.release.get("assets"), list):
                    self.release["assets"].append(asset)
                return asset
            except urllib.error.HTTPError as e:
                body = ""
                try:
                    body = e.read().decode("utf-8", "ignore")[:300]
                except Exception:
                    pass
                last_err = f"HTTP {e.code} {body}"
                if e.code in (401, 403, 404, 422):
                    raise RuntimeError(f"upload {name} failed: {last_err}")
            except Exception as e:
                last_err = str(e)
            _log(f"upload {name} attempt {attempt} failed: {last_err}; retrying")
            time.sleep(2 * attempt)
        raise RuntimeError(f"upload {name} failed: {last_err}")

    def download_asset(self, asset, dest):
        # Prefer the public browser download URL: it redirects straight to the
        # asset CDN and does not consume the 1000 req/hour GITHUB_TOKEN API quota
        # (60 fleet runners calling the API asset endpoint triggered 403s).
        browser = asset.get("browser_download_url")
        api_url = asset.get("url")
        candidates = []
        if browser:
            candidates.append((browser, {"User-Agent": "dg-agent-checkpoint"}))
        if api_url:
            candidates.append((api_url, {
                "Authorization": "Bearer " + self.token,
                "Accept": "application/octet-stream",
                "User-Agent": "dg-agent-checkpoint",
            }))
        last_err = ""
        for url, headers in candidates:
            for attempt in range(1, 4):
                try:
                    req = urllib.request.Request(url, headers=headers)
                    with urllib.request.urlopen(req, timeout=900) as r, open(dest, "wb") as f:
                        shutil.copyfileobj(r, f, 1024 * 1024)
                    return
                except urllib.error.HTTPError as e:
                    try:
                        body = e.read().decode("utf-8", "ignore")[:200]
                    except Exception:
                        body = ""
                    last_err = f"HTTP {e.code} {body}"
                    if e.code in (401, 403, 404):
                        break
                except Exception as e:
                    last_err = str(e)
                _log(f"download {asset.get('name')} attempt {attempt} failed via "
                     f"{'browser' if url == browser else 'api'}: {last_err}; retrying")
                time.sleep(2 * attempt)
        raise RuntimeError(f"download {asset.get('name')} failed: {last_err}")

    def delete_asset(self, asset_id):
        try:
            self._json("DELETE",
                       f"{self.api}/repos/{self.repo}/releases/assets/{asset_id}", timeout=60)
            if self.release is not None and isinstance(self.release.get("assets"), list):
                self.release["assets"] = [a for a in self.release["assets"] if a.get("id") != asset_id]
            return True
        except Exception as e:
            _log(f"delete asset {asset_id} failed: {e}")
            return False


# ---------------------------------------------------------------------------
# Checkpointer (runs in a background thread while OpenCode works)
# ---------------------------------------------------------------------------
class Checkpointer:
    def __init__(self, work, agent, unit, store, interval=120):
        self.work = Path(work).resolve()
        self.agent = agent
        self.unit = unit
        self.store = store
        self.interval = max(15, int(interval))
        self.baseline = _load_json(_baseline_path(agent), {}) or {}
        st = _load_json(_state_path(agent), {}) or {}
        self.uploaded = st.get("uploaded", {}) if isinstance(st, dict) else {}
        self.parts_meta = st.get("parts", {}) if isinstance(st, dict) else {}
        self.last_digest = st.get("last_digest", "") if isinstance(st, dict) else ""
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread = None
        self._stopped = False

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.thread = threading.Thread(target=self._loop, name="dg-checkpoint", daemon=True)
        self.thread.start()
        _log(f"started agent={self.agent} interval={self.interval}s")

    def _loop(self):
        while not self.stop_event.wait(self.interval):
            try:
                self.checkpoint_once()
            except Exception as e:
                _log(f"checkpoint error: {e}")

    def stop(self, final=True):
        if self._stopped:
            return
        self._stopped = True
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=5)
        if final:
            try:
                self.checkpoint_once()
            except Exception as e:
                _log(f"final checkpoint error: {e}")

    def _save_state(self):
        _save_json(_state_path(self.agent), {
            "uploaded": self.uploaded,
            "parts": self.parts_meta,
            "last_digest": self.last_digest,
        })

    def checkpoint_once(self):
        with self.lock:
            return self._checkpoint_locked()

    def _checkpoint_locked(self):
        temp_dir = temp_root()
        changed, deleted = _scan_changes(self.work, self.baseline)

        # Only allowlisted durable agent files are checkpointed/restored
        # (workspace repo/work, task progress, AGENTS.md and agent-kit helpers).
        # OpenCode state, share-folder copies (re-provisioned from the repo),
        # diagnostics and downloads are skipped; every RDP installs OpenCode
        # fresh with a brand-new session.
        state_tmp = None
        entries = list(changed)
        state_sha = ""
        if state_tmp:
            try:
                state_sha = _sha256_file(state_tmp)
                entries.append({
                    "key": STATE_KEY,
                    "path": str(state_tmp),
                    "size": state_tmp.stat().st_size,
                    "sha256": state_sha,
                })
            except Exception as e:
                _log(f"state db hash failed: {e}")
                state_tmp = None

        # Digest of the logical state (what would be restored).
        digest_src = json.dumps({
            "files": sorted((e["key"], e["sha256"]) for e in entries),
            "deleted": deleted,
        }, sort_keys=True)
        digest = hashlib.sha256(digest_src.encode()).hexdigest()
        if digest == self.last_digest and digest_src == '{"deleted": [], "files": []}':
            return False
        # If nothing changed relative to the pristine baseline and we already
        # have a saved manifest for this exact state, skip redundant uploads.
        if digest == self.last_digest:
            return False
        if not entries and not deleted:
            return False

        ts = int(time.time() * 1000)
        parts_dir = Path(temp_dir) / f"parts-{self.agent}-{ts}"
        parts_dir.mkdir(parents=True, exist_ok=True)

        files_manifest = {}
        new_entries = []
        for e in entries:
            meta = self.uploaded.get(e["sha256"])
            if meta and meta.get("part") in self.parts_meta:
                files_manifest[e["key"]] = {
                    "part": meta["part"],
                    "member": meta.get("member", e["key"]),
                    "sha256": e["sha256"],
                    "size": e["size"],
                }
            else:
                new_entries.append(e)

        new_entries.sort(key=lambda x: x["key"])
        groups = []
        cur = []
        cur_size = 0
        for e in new_entries:
            sz = e["size"]
            if cur and cur_size + sz > PART_TARGET:
                groups.append(cur)
                cur = []
                cur_size = 0
            cur.append(e)
            cur_size += sz
        if cur:
            groups.append(cur)

        uploaded_now = {}
        uploaded_parts_now = {}
        part_names = []
        try:
            for idx, group in enumerate(groups, 1):
                part_name = f"state-{self.agent}-{ts}-p{idx:02d}.tgz"
                part_path = parts_dir / part_name
                written = []
                with tarfile.open(part_path, "w:gz", compresslevel=1) as tf:
                    for e in group:
                        src = Path(e["path"])
                        try:
                            raw = open(src, "rb")
                        except OSError:
                            continue
                        with raw:
                            st = os.fstat(raw.fileno())
                            if st.st_size > MAX_PART:
                                _log(f"SKIP too large for release asset: {e['key']} "
                                     f"({st.st_size} bytes)")
                                continue
                            ti = tarfile.TarInfo(name=e["key"])
                            ti.size = int(st.st_size)
                            ti.mtime = int(st.st_mtime)
                            ti.mode = st.st_mode & 0o777
                            ti.uid = 0
                            ti.gid = 0
                            ti.uname = ""
                            ti.gname = ""
                            reader = _HashingReader(raw)
                            tf.addfile(ti, reader)
                        # Record the hash/size of the bytes actually written into the
                        # tar. The file can change between _scan_changes() and this
                        # read; using the earlier scan hash made restore fail with
                        # "checksum mismatch for <key>" (agent-30 p93, 2026-12-30).
                        if reader.count != ti.size:
                            raise RuntimeError(f"file changed while checkpointing: {e['key']}")
                        actual = dict(e)
                        actual["sha256"] = reader.hash.hexdigest()
                        actual["size"] = reader.count
                        written.append(actual)
                if not written:
                    try:
                        part_path.unlink()
                    except Exception:
                        pass
                    continue
                part_size = part_path.stat().st_size
                part_sha = _sha256_file(part_path)
                _log(f"uploading {part_name} ({part_size/1048576:.2f} MiB, "
                     f"{len(written)} files)")
                self.store.upload_asset(part_name, part_path)
                part_names.append(part_name)
                uploaded_parts_now[part_name] = {"sha256": part_sha, "size": part_size}
                for e in written:
                    files_manifest[e["key"]] = {
                        "part": part_name,
                        "member": e["key"],
                        "sha256": e["sha256"],
                        "size": e["size"],
                    }
                    uploaded_now[e["sha256"]] = {"part": part_name, "member": e["key"]}

            if not files_manifest and not deleted:
                return False

            manifest_name = f"state-{self.agent}-{ts}.json"
            parts_used = {}
            for info in files_manifest.values():
                pn = info["part"]
                if pn in uploaded_parts_now:
                    parts_used[pn] = uploaded_parts_now[pn]
                elif pn in self.parts_meta:
                    parts_used[pn] = self.parts_meta[pn]
                else:
                    parts_used[pn] = {"sha256": "", "size": 0}
            manifest = {
                "version": 2,
                "agent": self.agent,
                "unit": self.unit,
                "ts": ts,
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts / 1000.0)),
                "run_id": os.environ.get("DG_RUN_ID", ""),
                "run_number": os.environ.get("DG_RUN_NUMBER", ""),
                "files": dict(sorted(files_manifest.items())),
                "deleted": deleted,
                "parts": parts_used,
            }
            manifest_path = parts_dir / manifest_name
            manifest_path.write_text(json.dumps(manifest, sort_keys=True, indent=1))
            _log(f"uploading {manifest_name} ({len(files_manifest)} files, "
                 f"{len(deleted)} deleted, {len(parts_used)} parts)")
            self.store.upload_asset(manifest_name, manifest_path,
                                    content_type="application/json")

            self.uploaded.update(uploaded_now)
            self.parts_meta.update(uploaded_parts_now)
            self.last_digest = digest
            self._save_state()
            self._prune(ts, manifest_name, set(parts_used.keys()))
            _log(f"checkpoint saved agent={self.agent} ts={ts} files={len(files_manifest)} "
                 f"deleted={len(deleted)} new_parts={len(part_names)}")
            return True
        except Exception as e:
            # Best-effort cleanup of parts uploaded before the failure; no manifest
            # was recorded, so they are unreferenced.
            _log(f"checkpoint failed, cleaning up: {e}")
            try:
                assets = {a.get("name"): a for a in self.store.list_assets(fresh=True)}
                for pn in parts_used_names(part_names):
                    a = assets.get(pn)
                    if a:
                        self.store.delete_asset(a.get("id"))
            except Exception:
                pass
            raise
        finally:
            shutil.rmtree(parts_dir, ignore_errors=True)
            if state_tmp:
                try:
                    state_tmp.unlink()
                except Exception:
                    pass

    def _prune(self, ts, manifest_name, referenced_parts):
        try:
            assets = self.store.list_assets(fresh=True)
        except Exception as e:
            _log(f"prune list failed: {e}")
            return
        rx = re.compile(r"^state-" + re.escape(self.agent) + r"-(\d+)(?:-p\d+)?\.(?:json|tgz)$")
        # Keep the newest KEEP_LAST manifests and every part they reference so a
        # corrupt newest checkpoint can fall back to the previous one on restore.
        manifests = []
        for a in assets:
            name = a.get("name", "")
            m = rx.match(name)
            if m and name.endswith(".json"):
                manifests.append((int(m.group(1)), a))
        manifests.sort(key=lambda x: x[0], reverse=True)
        keep = set(referenced_parts) | {manifest_name}
        for _, man_asset in manifests[:max(1, KEEP_LAST)]:
            keep.add(man_asset.get("name", ""))
            tmp = temp_root() / f"prune-{self.agent}-{int(time.time())}.json"
            try:
                self.store.download_asset(man_asset, tmp)
                man = json.loads(tmp.read_text())
                for pn in (man.get("parts") or {}).keys():
                    keep.add(pn)
            except Exception as e:
                # If a kept manifest cannot be inspected, do not delete anything.
                _log(f"prune skipped (cannot read kept manifest {man_asset.get('name')}: {e})")
                return
            finally:
                try:
                    tmp.unlink()
                except OSError:
                    pass
        removed = 0
        for a in assets:
            name = a.get("name", "")
            m = rx.match(name)
            if not m:
                continue
            if name in keep:
                continue
            if int(m.group(1)) <= ts:
                if self.store.delete_asset(a.get("id")):
                    removed += 1
        if removed:
            _log(f"pruned {removed} old asset(s) for {self.agent}")

def parts_used_names(names):
    return list(names)


# ---------------------------------------------------------------------------
# Restore
# ---------------------------------------------------------------------------
def _try_restore_manifest(store, work, agent, assets, ts, man_asset, tmp_base):
    """Restore one manifest. Raises before touching the workspace on any verify error."""
    tmp_dir = Path(tmp_base) / f"restore-{agent}-{ts}-{int(time.time() * 1000)}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    staged = []
    sidecars = []
    try:
        man_path = tmp_dir / "manifest.json"
        store.download_asset(man_asset, man_path)
        manifest = json.loads(man_path.read_text())
        if manifest.get("agent") != agent:
            raise RuntimeError("manifest agent mismatch")
        raw_files = manifest.get("files", {})
        # Strict allowlist restore: only durable agent files (repo/work,
        # AGENTS.md/agent kit, task progress) are restored. OpenCode state/session
        # DB, share-folder copies (re-provisioned from repo agent-kit/files),
        # diagnostics, downloads and any other path are skipped even if present
        # in an old manifest.
        files = {k: v for k, v in raw_files.items() if _is_restore_allowed(k)}
        if len(files) != len(raw_files):
            _log(f"Ignoring {len(raw_files) - len(files)} non-allowlisted checkpoint file(s) "
                 "(OpenCode state, home memory, diagnostics, downloads, etc.)")
        oversized = {k: v for k, v in files.items()
                     if int(v.get("size", 0) or 0) > MAX_RESTORE_MEMBER}
        if oversized:
            files = {k: v for k, v in files.items() if k not in oversized}
            big_mb = sum(int(v.get("size", 0) or 0) for v in oversized.values()) / (1024 * 1024)
            _log(f"Skipping {len(oversized)} oversized checkpoint file(s) ({big_mb:.0f} MiB; "
                 "build/staging artifacts are regenerated locally so restore stays bounded)")
        deleted = [k for k in manifest.get("deleted", []) if _is_restore_allowed(k)]
        assets_by_name = {a.get("name"): a for a in assets}
        parts_needed = sorted({info["part"] for info in files.values()})
        part_paths = {}
        for pn in parts_needed:
            a = assets_by_name.get(pn)
            if not a:
                raise RuntimeError(f"missing checkpoint part asset: {pn}")
            p = tmp_dir / pn
            store.download_asset(a, p)
            pm = manifest.get("parts", {}).get(pn, {})
            want = pm.get("sha256", "")
            if want and _sha256_file(p) != want:
                raise RuntimeError(f"part checksum mismatch: {pn}")
            part_paths[pn] = p

        work = Path(work).resolve()
        tars = {pn: tarfile.open(p, "r:gz") for pn, p in part_paths.items()}
        try:
            # Phase 1: extract/verify every member into a sidecar temp next to its
            # destination. The workspace is not modified yet, so a bad checksum
            # leaves the previous workspace completely intact.
            for key, info in sorted(files.items()):
                pn = info["part"]
                tf = tars.get(pn)
                if tf is None:
                    raise RuntimeError(f"missing part {pn} for {key}")
                try:
                    member = tf.getmember(info.get("member", key))
                except KeyError:
                    raise RuntimeError(f"member {info.get('member', key)} missing in {pn}")
                dest = _key_to_path(key, work)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest_tmp = dest.with_name(dest.name + ".dg-restore-tmp")
                sidecars.append(dest_tmp)
                fsrc = tf.extractfile(member)
                if fsrc is None:
                    raise RuntimeError(f"member {member.name} not extractable")
                h = hashlib.sha256()
                with open(dest_tmp, "wb") as out:
                    while True:
                        b = fsrc.read(1024 * 1024)
                        if not b:
                            break
                        h.update(b)
                        out.write(b)
                want_sha = info.get("sha256", "")
                if want_sha and h.hexdigest() != want_sha:
                    dest_tmp.unlink()
                    raise RuntimeError(f"checksum mismatch for {key}")
                try:
                    os.chmod(dest_tmp, member.mode & 0o777)
                except Exception:
                    pass
                if key == "workspace/.agent/current-task.json":
                    # Keep task assignment/progress but strip the OpenCode session
                    # pointer so the fresh RDP starts a brand-new OpenCode session.
                    try:
                        ct = json.loads(dest_tmp.read_text())
                        if isinstance(ct, dict):
                            for fld in ("sessionId", "session", "lastSessionId"):
                                ct.pop(fld, None)
                            dest_tmp.write_text(json.dumps(ct, indent=2))
                    except Exception as e:
                        _log(f"current-task sanitize skipped: {e}")
                staged.append((dest, dest_tmp))
        finally:
            for tf in tars.values():
                try:
                    tf.close()
                except Exception:
                    pass

        # Phase 2: everything verified -- apply deletions and swap files in.
        for key in deleted:
            try:
                p = _key_to_path(key, work)
                if p.is_file() or p.is_symlink():
                    p.unlink()
            except Exception as e:
                _log(f"delete restore warn {key}: {e}")
        restored_files = 0
        for dest, dest_tmp in staged:
            os.replace(dest_tmp, dest)
            restored_files += 1

        # Seed local uploaded/parts state from the restored manifest so the first
        # checkpoint after a replacement reuses existing release parts instead of
        # re-uploading every allowlisted file restored from the manifest.
        if files:
            uploaded = {}
            for key, info in files.items():
                sha = info.get("sha256", "")
                if sha:
                    uploaded[sha] = {
                        "part": info.get("part", ""),
                        "member": info.get("member", key),
                    }
            parts_meta = {}
            for pn, pm in (manifest.get("parts") or {}).items():
                if isinstance(pm, dict):
                    parts_meta[pn] = {"sha256": pm.get("sha256", ""),
                                      "size": pm.get("size", 0)}
            last_digest = hashlib.sha256(json.dumps({
                "files": sorted((k, v.get("sha256", "")) for k, v in files.items()),
                "deleted": deleted,
            }, sort_keys=True).encode()).hexdigest()
            _save_json(_state_path(agent), {
                "uploaded": uploaded,
                "parts": parts_meta,
                "last_digest": last_digest,
            })
            _log(f"seeded checkpoint state agent={agent} uploaded={len(uploaded)} "
                 f"parts={len(parts_meta)}")

        _log(f"restored checkpoint agent={agent} from={man_asset.get('name')} "
             f"files={restored_files} deleted={len(deleted)} parts={len(part_paths)}")
        return {
            "restored": True,
            "from": man_asset.get("name", ""),
            "ts": ts,
            "files": restored_files,
            "deleted": len(deleted),
        }
    except Exception:
        for item in sidecars:
            try:
                if item.exists():
                    item.unlink()
            except OSError:
                pass
        raise
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def restore_latest(work, agent, repo, token):
    """Download and apply the newest usable checkpoint manifest for ``agent``.

    Tries the newest manifest first and falls back to older kept manifests when a
    part/file checksum fails. Returns a dict with ``restored`` (bool) and metadata.
    Never raises and never partially mutates the workspace on a corrupt checkpoint.
    """
    if not repo or not token:
        return {"restored": False, "error": True, "reason": "no repo/token"}
    store = GitHubReleaseStore(repo, token)
    try:
        rel = store.get_release(create=False)
        if not rel:
            _log("no agent-state release yet; starting fresh")
            return {"restored": False, "fresh": True, "reason": "no release"}
        assets = store.list_assets()
        rx = re.compile(r"^state-" + re.escape(agent) + r"-(\d+)\.json$")
        manifests = []
        for a in assets:
            m = rx.match(a.get("name", ""))
            if m:
                manifests.append((int(m.group(1)), a))
        if not manifests:
            _log(f"no checkpoint manifest for {agent}; starting fresh")
            return {"restored": False, "fresh": True, "reason": "no manifest"}
        manifests.sort(key=lambda x: x[0], reverse=True)
        tmp_base = temp_root()
        last_err = ""
        for ts, man_asset in manifests:
            try:
                return _try_restore_manifest(store, work, agent, assets, ts, man_asset, tmp_base)
            except Exception as e:
                last_err = str(e)
                _log(f"checkpoint {man_asset.get('name')} unusable for {agent}: {e}; trying older manifest")
        _log(f"restore failed for {agent}: {last_err} (no usable checkpoint; workspace untouched)")
        return {"restored": False, "error": True, "fresh": False, "reason": last_err}
    except Exception as e:
        _log(f"restore failed for {agent}: {e}")
        if isinstance(e, GitHubHttpError) and e.code in (403, 429):
            return {"restored": False, "fresh": True,
                    "reason": f"checkpoint API rate-limited/unavailable ({e}); starting fresh"}
        return {"restored": False, "error": True, "fresh": False, "reason": str(e)}


def restore_latest_quiet(work, agent):
    repo = os.environ.get("DG_REPO", "")
    token = os.environ.get("DG_CHECKPOINT_TOKEN", "")
    return restore_latest(work, agent, repo, token)


def make_checkpointer(work, agent, unit):
    repo = os.environ.get("DG_REPO", "")
    token = os.environ.get("DG_CHECKPOINT_TOKEN", "")
    if not repo or not token:
        _log("checkpointing disabled (missing DG_REPO / DG_CHECKPOINT_TOKEN)")
        return None
    try:
        interval = int(os.environ.get("DG_CHECKPOINT_INTERVAL", "120"))
    except ValueError:
        interval = 120
    store = GitHubReleaseStore(repo, token)
    return Checkpointer(work, agent, unit, store, interval=interval)


# ---------------------------------------------------------------------------
# CLI (used by the Windows agent watchdog and the Windows workflow)
# ---------------------------------------------------------------------------
def _cli():
    import argparse
    ap = argparse.ArgumentParser(description="Drunken Goddess agent checkpoint helper")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("baseline", "restore", "save"):
        p = sub.add_parser(name)
        p.add_argument("--work", required=True)
        p.add_argument("--agent", required=True)
        if name == "save":
            p.add_argument("--unit", default="")
            p.add_argument("--final", action="store_true")
    args = ap.parse_args()
    if args.cmd == "baseline":
        entries = prepare_baseline(args.work, args.agent)
        print(json.dumps({"ok": True, "agent": args.agent, "files": len(entries)}, sort_keys=True))
        return 0
    if args.cmd == "restore":
        result = restore_latest_quiet(args.work, args.agent)
        print(json.dumps({"ok": bool(result.get("restored")), **result}, sort_keys=True))
        # 0 = restored or no checkpoint yet (fresh start); 3 = checkpoints exist
        # but every candidate failed integrity verification (workspace untouched).
        if result.get("error"):
            return 3
        return 0
    repo = os.environ.get("DG_REPO", "").strip()
    token = os.environ.get("DG_CHECKPOINT_TOKEN", "").strip()
    if not repo or not token:
        print(json.dumps({"ok": False, "error": "missing DG_REPO/DG_CHECKPOINT_TOKEN"}))
        return 2
    store = GitHubReleaseStore(repo, token)
    checkpointer = Checkpointer(args.work, args.agent, args.unit, store, interval=60)
    changed = checkpointer.checkpoint_once()
    print(json.dumps({"ok": True, "agent": args.agent, "unit": args.unit,
                      "changed": bool(changed), "final": bool(args.final)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
