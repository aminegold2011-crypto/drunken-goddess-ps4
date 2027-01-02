#!/usr/bin/env python3
"""p93 helper agent-38: fresh-download delivery verifier for the single-file PKG.

Fail-closed independent verification of the **delivery layer** of the p93
Drunken Goddess Reflux PS4 fake-PKG:

  gofile share page -> public contents API -> stream download ->
  re-hash downloaded bytes -> reject split parts / TEST-INTERIM labels for the
  final release -> optional OpenOrbis PkgTool.Core validate / listentries /
  extract on the downloaded bytes.

Nothing advertised by the uploader is trusted: the tool resolves the share
link itself, downloads the bytes itself, and re-computes sha256 + md5 + size +
PKG magic.  Usage:

  # final v2.1 single-file link (expectations are mandatory in final mode)
  python verify_delivery_download.py --mode final \
      --url https://gofile.io/d/<code> \
      --expect-sha256 <64-hex> --expect-bytes <N> \
      [--expect-filename DrunkenGoddessReflux-...-v2.1.pkg] \
      [--delivery-json final_delivery.json] \
      [--pkgtool C:/.../PkgTool.Core.exe] --work-dir D:/work/p93_agent38/final \
      --json-out analysis/release_gate/p93_agent38/final_delivery_verify.json

  # interim TEST-ONLY rehearsal / negative control (built-in pins)
  python verify_delivery_download.py --mode interim \
      --url https://gofile.io/d/izfkEH6A --work-dir D:/work/p93_agent38/interim

  # verify bytes already on disk (no network); expectations still apply
  python verify_delivery_download.py --mode final --local-file path/to/file.pkg \
      --expect-sha256 <64-hex> --expect-bytes <N>

Exit codes: 0 PASS (all checks), 1 FAIL (fail closed), 2 usage/setup error.

No tokens or secrets are written to the JSON output: the gofile guest account
token and any download cookie are redacted; only the public wt script hash and
non-secret API metadata are recorded.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.agent38-delivery-download/1"
TOOL = "tools/ps4/p93/agent38/verify_delivery_download.py"
VERSION = "1.3.0"

PKG_MAGIC = b"\x7fCNT"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
GOFILE_API = "https://api.gofile.io"
GOFILE_ACCOUNTS = GOFILE_API + "/accounts"
GOFILE_CONTENTS = GOFILE_API + "/contents"
GOFILE_WT_SCRIPT = "https://gofile.io/js/wt.obf.js"
GOFILE_LANGUAGE = "en-US"

# Known interim TEST-ONLY artifact (the package the user reported crashing).
INTERIM_SHA256 = "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191"
INTERIM_BYTES = 2783248384
INTERIM_MD5 = "b969116a7c79717b5c768f4bb501d628"
INTERIM_FILENAME = "TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg"
INTERIM_PAGE = "https://gofile.io/d/izfkEH6A"
INTERIM_CONTENT_CODE = "QvtaBV7M"
INTERIM_CONTENT_ID = "786d9496-5335-458a-90e4-f586e373f8c4"

# ---------------------------------------------------------------------------
# Final v2.1 payload pins (verified on the extracted /app0 tree after
# PkgTool.Core pkg_extract).  These are the runtime-crash-fix invariants:
# the interim package the user reported crashing lacked the 3 boot-required
# files, shipped the stale action-policy movie manifest 1df0c144..., and had
# 318 extras instead of 321.
# ---------------------------------------------------------------------------
BOOT_PINS: tuple[tuple[str, int, str], ...] = (
    ("analysis/gameplay/blueprint_probe.json", 119926,
     "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"),
    ("analysis/gameplay/extracted/event_scripts/title.json", 8457,
     "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"),
    ("analysis/video/video_inventory.json", 491557,
     "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
)
SHADER_PINS: tuple[tuple[str, int, str], ...] = (
    ("assets/shaders/clear.frag.sb", 240,
     "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    ("assets/shaders/dg_2d.frag.sb", 340,
     "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    ("assets/shaders/dg_2d.vert.sb", 228,
     "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    ("assets/shaders/dg_scene3d.frag.sb", 384,
     "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    ("assets/shaders/dg_scene3d.vert.sb", 308,
     "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    ("assets/shaders/tri_static.frag.sb", 248,
     "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    ("assets/shaders/tri_static.vert.sb", 304,
     "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
)
MOVIE_MANIFEST_COPIES = ("assets/prepared_movies_manifest.json",
                         "analysis/video/prepared_movies_manifest.json",
                         "movies/prepared_movies_manifest.json")
# The uniform720 manifest generator embeds generated_utc + wall_seconds, so
# a48's original 4525faa9 file (lost with the replaced RDP, never committed)
# is not byte-reproducible.  agent-12 regenerated the same semantic manifest
# at 292,017 B / sha256 370f53cf... (2027-01-01, verified independently by
# agent-38).  Final packages may carry either pinned identity; anything else
# (in particular the stale action-policy manifest) fails closed.
UNIFORM720_MANIFEST_SHA256_ORIGINAL = "4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da"
UNIFORM720_MANIFEST_SHA256_REGENERATED = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
UNIFORM720_MANIFEST_ALLOWED_SHA256 = {
    UNIFORM720_MANIFEST_SHA256_ORIGINAL: "a48-original-uniform720-4525faa9",
    UNIFORM720_MANIFEST_SHA256_REGENERATED: "agent12-regenerated-uniform720-370f53cf",
}
UNIFORM720_MANIFEST_BYTES = 292017
UNIFORM720_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
UNIFORM720_SOURCE_MANIFEST_SHA256 = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
UNIFORM720_INPUT_BYTES = 484012981
UNIFORM720_OUTPUT_BYTES = 118386369
STALE_MOVIE_MANIFEST_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
STALE_MOVIE_MANIFEST_BYTES = 165744
EXTRAS_FINAL = 321
EXTRAS_INTERIM = 318
EXTRAS_PREFIX_COUNTS_FINAL = {"analysis": 184, "movies": 86, "data": 43, "assets": 8}
EXTRAS_PREFIX_COUNTS_INTERIM = {"analysis": 181, "movies": 86, "data": 43, "assets": 8}
ASSET_FILE_COUNT = 96

# Package identities that must never be presented as the final v2.1 release.
# (8-hex prefixes are enough to reject the known superseded artifacts.)
FORBIDDEN_FINAL_SHA256_PREFIXES = {
    "6c411665": "interim TEST-INCOMPLETE-NOT-RELEASE package (pre-fix, user-reported crash)",
    "625189d9": "pre-fix 318-extra candidate (missing 3 boot-required /app0 files)",
    "50899a05": "stale split 8-extra draft package",
    "e68992e0": "a51 split 8-extra final_out candidate with auto-flow ELF 931aa31a",
    "9fa31ab5": "ps4-fake-pkg-v2.0 (old p21 ELF 796913c1)",
}
FORBIDDEN_FINAL_MD5 = {
    "b969116a7c79717b5c768f4bb501d628": "interim TEST-ONLY md5",
}
# Substrings that must never appear in a FINAL release filename.
FINAL_FORBIDDEN_NAME_TOKENS = ("TEST-INCOMPLETE", "NOT-RELEASE", "NOT_RELEASE",
                               "INTERIM", "INCOMPLETE", "DRAFT")
SPLIT_PART_PATTERNS = (
    re.compile(r"part[-_.][a-z]{1,3}(?:[-_.]|$)", re.IGNORECASE),    # part-aa, part_ab
    re.compile(r"part[-_.]?\d{1,3}(?:[-_.]|$)", re.IGNORECASE),      # part-1, part1, part_01
    re.compile(r"\.part\d*(?:[-_.]|$)", re.IGNORECASE),              # file.pkg.part / .part1
    re.compile(r"\.00[1-9](?:\.|$)"),                                # split archive volumes .001..
    re.compile(r"\.z\d{2}(?:\.|$)", re.IGNORECASE),                  # zip volumes .z01..
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
MD5_RE = re.compile(r"^[0-9a-f]{32}$")
GOFILE_PAGE_RE = re.compile(r"^https?://(?:www\.)?gofile\.io/d/([A-Za-z0-9]+)(?:[/?#].*)?$", re.IGNORECASE)


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------
# check collector
# --------------------------------------------------------------------------
class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, name: str, ok: bool, detail: str = "") -> bool:
        self.items.append({"group": group, "name": name, "ok": bool(ok),
                           "detail": str(detail)})
        return bool(ok)

    def eq(self, group: str, name: str, got: Any, want: Any, detail: str = "") -> bool:
        return self.add(group, name, got == want, detail or f"got={got!r} want={want!r}")

    def failures(self) -> list[dict[str, Any]]:
        return [item for item in self.items if not item["ok"]]

    def summary(self) -> dict[str, int]:
        passed = sum(1 for item in self.items if item["ok"])
        return {"total": len(self.items), "passed": passed,
                "failed": len(self.items) - passed}


# --------------------------------------------------------------------------
# pure helpers (unit-tested)
# --------------------------------------------------------------------------
def parse_gofile_page(url: str) -> str:
    """Return the content code from https://gofile.io/d/<code>, else raise."""
    match = GOFILE_PAGE_RE.match(url.strip())
    if not match:
        raise ValueError(f"not a gofile share page URL: {url!r}")
    return match.group(1)


def is_gofile_download_host(host: str) -> bool:
    host = (host or "").lower().rsplit("@", 1)[-1].split(":", 1)[0]
    return host == "gofile.io" or host.endswith(".gofile.io")


def sha_prefix_verdict(sha256: str, md5: str) -> str | None:
    """Return a rejection reason if the identity is a forbidden package."""
    sha256 = (sha256 or "").lower()
    md5 = (md5 or "").lower()
    for prefix, reason in FORBIDDEN_FINAL_SHA256_PREFIXES.items():
        if sha256.startswith(prefix):
            return f"sha256 {prefix}... is forbidden: {reason}"
    if md5 in FORBIDDEN_FINAL_MD5:
        return f"md5 {md5} is forbidden: {FORBIDDEN_FINAL_MD5[md5]}"
    return None


def split_part_tokens(name: str) -> list[str]:
    """Return split-part markers found in a filename (empty when not split)."""
    hits: list[str] = []
    base = Path(name.replace("\\", "/")).name
    for pattern in SPLIT_PART_PATTERNS:
        m = pattern.search(base)
        if m:
            hits.append(m.group(0))
    return hits


def final_name_problems(name: str) -> list[str]:
    """Return reasons a filename is not acceptable as the FINAL single-file PKG."""
    problems: list[str] = []
    base = Path((name or "").replace("\\", "/")).name
    if not base:
        return ["empty filename"]
    if not base.lower().endswith(".pkg"):
        problems.append("filename does not end with .pkg")
    upper = base.upper()
    for token in FINAL_FORBIDDEN_NAME_TOKENS:
        if token.upper() in upper:
            problems.append(f"forbidden final-name token {token!r}")
    if base != name:
        problems.append("filename contains a directory component")
    parts = split_part_tokens(base)
    if parts:
        problems.append(f"split-part marker(s) in filename: {parts}")
    lowered = base.lower()
    if "split" in lowered or "parts" in lowered:
        problems.append("filename indicates a split release")
    return problems


def interim_name_problems(name: str) -> list[str]:
    """Return reasons a filename is not the known interim TEST-ONLY package."""
    base = Path((name or "").replace("\\", "/")).name
    problems: list[str] = []
    if "TEST-INCOMPLETE-NOT-RELEASE" not in base:
        problems.append("interim filename lacks TEST-INCOMPLETE-NOT-RELEASE label")
    if not base.lower().endswith(".pkg"):
        problems.append("interim filename does not end with .pkg")
    parts = split_part_tokens(base)
    if parts:
        problems.append(f"split-part marker(s) in filename: {parts}")
    return problems


def select_single_delivery_file(children: list[dict[str, Any]], mode: str) -> dict[str, Any] | None:
    """Pick the single delivery file from a folder listing; None when ambiguous.

    A folder with more than one file is ambiguous for a single-file delivery
    (and is how split releases look), so only an exact single file qualifies.
    """
    files = [c for c in children if isinstance(c, dict) and c.get("type") == "file"]
    if len(files) != 1:
        return None
    return files[0]


def stream_hash_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> dict[str, Any]:
    sha = hashlib.sha256()
    md5 = hashlib.md5()
    total = 0
    with path.open("rb") as handle:
        first = handle.read(4)
        handle.seek(0)
        while True:
            block = handle.read(chunk_size)
            if not block:
                break
            total += len(block)
            sha.update(block)
            md5.update(block)
    return {"bytes": total, "sha256": sha.hexdigest(), "md5": md5.hexdigest(),
            "magic": first.hex()}


def redact_url(url: str) -> str:
    """Drop query strings (may carry tokens) from a URL before logging it."""
    try:
        parts = urllib.parse.urlsplit(url)
        return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    except Exception:
        return url.split("?", 1)[0]


# --------------------------------------------------------------------------
# HTTP helpers
# --------------------------------------------------------------------------
def _request_json(method: str, url: str, headers: dict[str, str] | None = None,
                  body: bytes | None = None, timeout: float = 30.0) -> tuple[int, Any, str]:
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    hdrs.update(headers or {})
    req = urllib.request.Request(url, headers=hdrs, data=body, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            status = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        status = exc.code
    except Exception as exc:  # network failure
        return -1, None, f"{type(exc).__name__}: {exc}"
    try:
        payload = json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        payload = None
    return status, payload, raw[:400].decode("utf-8", "replace")


def create_guest_account(timeout: float = 30.0) -> tuple[str | None, dict[str, Any]]:
    """POST /accounts with an empty JSON body -> guest account token."""
    status, payload, text = _request_json(
        "POST", GOFILE_ACCOUNTS, {"Content-Type": "application/json"}, b"{}", timeout)
    meta: dict[str, Any] = {"http_status": status}
    if isinstance(payload, dict) and payload.get("status") == "ok":
        data = payload.get("data") or {}
        token = data.get("token")
        if isinstance(token, str) and token:
            meta.update({"api_status": "ok", "tier": data.get("tier"),
                         "account_id_present": bool(data.get("id"))})
            return token, meta
    meta["error"] = text[:200]
    return None, meta


def fetch_wt_script(work_dir: Path, url: str = GOFILE_WT_SCRIPT,
                    timeout: float = 30.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    sha = hashlib.sha256(raw).hexdigest()
    dest = work_dir / f"wt.obf.{sha[:12]}.js"
    dest.write_bytes(raw)
    return {"scripts_url": url, "script_bytes": len(raw), "script_sha256": sha,
            "script_path": str(dest)}


def generate_website_token(node_exe: str, bridge_js: Path, wt_script: Path,
                           account_token: str, timeout: float = 30.0) -> tuple[str | None, str]:
    """Run the node bridge to compute X-Website-Token from the live wt script."""
    cmd = [node_exe, str(bridge_js), str(wt_script), account_token, USER_AGENT, GOFILE_LANGUAGE]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"
    if proc.returncode != 0:
        return None, f"bridge rc={proc.returncode}: {(proc.stderr or '').strip()[:300]}"
    token = (proc.stdout or "").strip().splitlines()[-1] if (proc.stdout or "").strip() else ""
    if not SHA256_RE.match(token):
        return None, f"bridge returned non-hex token: {token[:80]!r}"
    return token, ""


def resolve_gofile(url: str, work_dir: Path, node_exe: str, bridge_js: Path,
                   timeout: float = 30.0) -> dict[str, Any]:
    """Resolve a gofile share page to the single file entry + download link.

    Returns a dict; the guest account token and download link are kept under
    private keys (``_account_token``, ``_link``) and never serialised to JSON.
    """
    result: dict[str, Any] = {"page_url": url, "stage": "init"}
    try:
        code = parse_gofile_page(url)
    except ValueError as exc:
        result.update({"ok": False, "error": str(exc)})
        return result
    result["content_code"] = code

    token, acc_meta = create_guest_account(timeout)
    result["account"] = acc_meta
    if not token:
        result.update({"ok": False, "error": "guest account creation failed"})
        return result
    result["stage"] = "wt"

    try:
        wt_meta = fetch_wt_script(work_dir, timeout=timeout)
    except Exception as exc:
        result.update({"ok": False, "error": f"wt script fetch failed: {type(exc).__name__}: {exc}"})
        return result
    wt_script_path = Path(wt_meta["script_path"])
    wt_meta_out = {k: v for k, v in wt_meta.items() if k != "script_path"}
    wt_meta_out["script_path_basename"] = wt_script_path.name
    result["wt"] = wt_meta_out

    wt_token, err = generate_website_token(node_exe, bridge_js, wt_script_path, token, timeout)
    if not wt_token:
        result.update({"ok": False, "error": f"website token generation failed: {err}"})
        return result
    result["stage"] = "contents"

    query = urllib.parse.urlencode({"page": "1", "pageSize": "100",
                                    "sortField": "name", "sortDirection": "1"})
    api_url = f"{GOFILE_CONTENTS}/{urllib.parse.quote(code)}?{query}"
    status, payload, text = _request_json(
        "GET", api_url,
        {"Authorization": f"Bearer {token}", "X-Website-Token": wt_token,
         "X-BL": GOFILE_LANGUAGE}, None, timeout)
    result["contents_http_status"] = status
    if status != 200 or not isinstance(payload, dict) or payload.get("status") != "ok":
        api_status = payload.get("status") if isinstance(payload, dict) else None
        result.update({"ok": False, "error": f"contents API failed: http={status} api_status={api_status} body={text[:160]}"})
        return result
    data = payload.get("data") or {}
    result["api_data_type"] = data.get("type")
    result["api_can_access"] = data.get("canAccess")
    if data.get("canAccess") is False:
        result.update({"ok": False, "error": "contents API reports canAccess=false"})
        return result

    children = data.get("children") if isinstance(data.get("children"), dict) else {}
    child_list = [c for c in children.values() if isinstance(c, dict)]
    result["folder_children"] = [
        {"name": c.get("name"), "type": c.get("type"), "size": c.get("size"),
         "md5": c.get("md5"), "id": c.get("id")} for c in child_list
    ]

    entry: dict[str, Any] | None
    if data.get("type") == "file" and data.get("link"):
        entry = data
    elif data.get("type") == "folder":
        entry = select_single_delivery_file(child_list, "final")
    else:
        entry = None
    if not entry:
        result.update({"ok": False, "error": "share does not resolve to exactly one file entry"})
        return result

    result["stage"] = "resolved"
    result.update({
        "ok": True,
        "file": {
            "id": entry.get("id"), "name": entry.get("name"), "type": entry.get("type"),
            "size_advertised": entry.get("size"), "md5_advertised": entry.get("md5"),
            "create_time": entry.get("createTime"), "download_count": entry.get("downloadCount"),
            "servers": entry.get("servers"), "server_selected": entry.get("serverSelected"),
        },
        "_account_token": token,
        "_link": entry.get("link"),
        "download_link_host": urllib.parse.urlsplit(entry.get("link") or "").netloc,
        "download_link_redacted": redact_url(entry.get("link") or ""),
    })
    return result


def download_stream(link: str, dest: Path, account_token: str,
                    chunk_size: int = 8 * 1024 * 1024, timeout: float = 90.0,
                    resume: bool = True) -> dict[str, Any]:
    """Stream ``link`` to ``dest`` (resumable via .part) and hash the bytes."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    offset = 0
    if resume and part.exists():
        offset = part.stat().st_size
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*",
               "Cookie": f"accountToken={account_token}"}
    if offset > 0:
        headers["Range"] = f"bytes={offset}-"
    req = urllib.request.Request(link, headers=headers, method="GET")
    started = time.time()
    sha = hashlib.sha256()
    md5 = hashlib.md5()
    info: dict[str, Any] = {"dest": str(dest), "resumed_from": offset}
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        info.update({"ok": False, "error": f"HTTP {exc.code} on download link", "http_status": exc.code})
        return info
    except Exception as exc:
        info.update({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
        return info

    with resp:
        status = resp.status
        hdrs = {k.lower(): v for k, v in resp.headers.items()}
        info.update({
            "http_status": status,
            "final_host": urllib.parse.urlsplit(resp.geturl()).netloc,
            "final_url_redacted": redact_url(resp.geturl()),
            "content_length": hdrs.get("content-length"),
            "content_range": hdrs.get("content-range"),
            "content_disposition": hdrs.get("content-disposition"),
            "content_type": hdrs.get("content-type"),
            "accept_ranges": hdrs.get("accept-ranges"),
            "server": hdrs.get("server"),
            "etag": hdrs.get("etag"),
            "last_modified": hdrs.get("last-modified"),
        })
        if status == 206 and offset > 0:
            m = re.match(r"bytes (\d+)-(\d+)/(\d+|\*)", hdrs.get("content-range", ""))
            if not m or int(m.group(1)) != offset:
                info.update({"ok": False, "error": "unexpected Content-Range for resume", "http_status": status})
                return info
            mode = "ab"
            existing = PartHasher(part)
            existing.hash_into(sha, md5, chunk_size)
            total = offset
            declared_total = int(m.group(3)) if m.group(3).isdigit() else None
            expected_body = int(m.group(2)) - int(m.group(1)) + 1
        elif status == 200:
            mode = "wb"
            total = 0
            declared_total = int(hdrs["content-length"]) if hdrs.get("content-length", "").isdigit() else None
            expected_body = declared_total
            info["resumed_from"] = 0
        else:
            info.update({"ok": False, "error": f"unexpected HTTP status {status}", "http_status": status})
            return info

        first4 = b""
        body_bytes = 0
        try:
            with part.open(mode) as handle:
                while True:
                    block = resp.read(chunk_size)
                    if not block:
                        break
                    if len(first4) < 4:
                        first4 += block[:4 - len(first4)]
                    handle.write(block)
                    sha.update(block)
                    md5.update(block)
                    body_bytes += len(block)
                    total += len(block)
        except Exception as exc:
            info.update({"ok": False, "error": f"stream interrupted: {type(exc).__name__}: {exc}",
                         "bytes_written_now": total, "partial_kept": str(part)})
            return info

    elapsed = max(time.time() - started, 1e-6)
    info.update({
        "ok": True,
        "bytes": total,
        "body_bytes_this_request": body_bytes,
        "body_bytes_expected": expected_body,
        "declared_total_from_response": declared_total,
        "sha256": sha.hexdigest(),
        "md5": md5.hexdigest(),
        "magic": first4.hex(),
        "elapsed_seconds": round(elapsed, 3),
        "throughput_mib_per_s": round((total / (1024 * 1024)) / elapsed, 2) if body_bytes else 0.0,
        "partial_kept": str(part),
    })
    if declared_total is not None and total != declared_total:
        info["ok"] = False
        info["error"] = f"size mismatch: downloaded {total} != declared {declared_total}"
        return info
    if expected_body is not None and body_bytes != expected_body:
        info["ok"] = False
        info["error"] = f"body size mismatch: got {body_bytes} != expected {expected_body}"
        return info
    part.replace(dest)
    info["partial_finalized"] = True
    return info


class PartHasher:
    def __init__(self, path: Path) -> None:
        self.path = path

    def hash_into(self, sha: Any, md5: Any, chunk_size: int) -> None:
        with self.path.open("rb") as handle:
            while True:
                block = handle.read(chunk_size)
                if not block:
                    break
                sha.update(block)
                md5.update(block)


# --------------------------------------------------------------------------
# PkgTool.Core integration (optional)
# --------------------------------------------------------------------------
def run_pkgtool(pkgtool: Path, pkg: Path, extract_dir: Path, timeout: float = 900.0) -> dict[str, Any]:
    """Run PkgTool.Core pkg_validate / pkg_listentries / pkg_extract on the bytes."""
    env = dict(os.environ)
    # Empty-string env vars are common under non-interactive SSH; setdefault
    # would keep "" and PkgTool.Core pkg_extract dies with 0xE0434352
    # (MissingMethod/roll-forward exception in MemoryMappedFile.CreateFromFile).
    if not env.get("DOTNET_ROLL_FORWARD"):
        env["DOTNET_ROLL_FORWARD"] = "Major"
    if not env.get("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"):
        env["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = "1"
    result: dict[str, Any] = {"pkgtool": str(pkgtool), "version": None}
    try:
        v = subprocess.run([str(pkgtool), "version"], capture_output=True, text=True,
                           timeout=60, env=env)
        result["version"] = (v.stdout or "").strip().splitlines()[:3]
    except Exception as exc:
        result["version_error"] = f"{type(exc).__name__}: {exc}"

    def _run(label: str, args: list[str], tmo: float) -> dict[str, Any]:
        started = time.time()
        try:
            proc = subprocess.run([str(pkgtool)] + args, capture_output=True, text=True,
                                  timeout=tmo, env=env)
            out = proc.stdout or ""
            err = proc.stderr or ""
            return {"label": label, "rc": proc.returncode, "stdout": out, "stderr": err,
                    "elapsed_seconds": round(time.time() - started, 2)}
        except Exception as exc:
            return {"label": label, "rc": -1, "stdout": "", "stderr": f"{type(exc).__name__}: {exc}",
                    "elapsed_seconds": round(time.time() - started, 2)}

    val = _run("pkg_validate", ["pkg_validate", str(pkg)], timeout)
    val_out = val.get("stdout", "") + "\n" + val.get("stderr", "")
    val.update({
        "ok_lines": len(re.findall(r"\[OK\]", val_out)),
        "fail_lines": len(re.findall(r"\[FAIL\]", val_out)),
        "warn_lines": len(re.findall(r"\[WARN", val_out)),
        "tail": "\n".join(val_out.strip().splitlines()[-6:]),
    })
    val.pop("stdout", None)
    val.pop("stderr", None)
    result["validate"] = val

    lst = _run("pkg_listentries", ["pkg_listentries", str(pkg)], timeout)
    lst_out = (lst.get("stdout", "") or "") + "\n" + (lst.get("stderr", "") or "")
    # PkgTool.Core pkg_listentries prints the PKG entry table as
    # "<offset>  <size>  <flags>  <index>  [enc]  <name>" lines starting 0x.
    entry_lines = [ln for ln in lst_out.splitlines()
                   if re.match(r"^\s*0x[0-9A-Fa-f]+\s+0x[0-9A-Fa-f]+\s", ln)]
    lst.update({"entry_lines": len(entry_lines), "tail": "\n".join(lst_out.strip().splitlines()[-4:])})
    lst.pop("stdout", None)
    lst.pop("stderr", None)
    result["listentries"] = lst

    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    extract_dir.mkdir(parents=True, exist_ok=True)
    ext = _run("pkg_extract", ["pkg_extract", str(pkg), str(extract_dir)], max(timeout, 900.0))
    files = [p for p in extract_dir.rglob("*") if p.is_file()]
    ext.update({"extract_dir": str(extract_dir), "file_count": len(files)})
    ext_out = (ext.get("stdout", "") or "") + "\n" + (ext.get("stderr", "") or "")
    ext["tail"] = "\n".join(ext_out.strip().splitlines()[-4:])
    ext.pop("stdout", None)
    ext.pop("stderr", None)
    result["extract"] = ext
    return result


# --------------------------------------------------------------------------
# delivery metadata (optional cross-check)
# --------------------------------------------------------------------------
def audit_delivery_metadata(checks: Checks, meta: dict[str, Any], observed: dict[str, Any],
                            resolved: dict[str, Any], mode: str) -> None:
    page = meta.get("downloadPage") or meta.get("page_url")
    if mode == "interim":
        if page is not None:
            checks.eq("delivery_json", "delivery.downloadPage", page, INTERIM_PAGE)
    else:
        checks.add("delivery_json", "delivery.downloadPage_is_gofile_page",
                   isinstance(page, str) and bool(GOFILE_PAGE_RE.match(page)),
                   f"downloadPage={page!r}")
        if page and resolved.get("content_code"):
            try:
                checks.eq("delivery_json", "delivery.downloadPage_matches_url_code",
                          parse_gofile_page(page), resolved["content_code"])
            except ValueError as exc:
                checks.add("delivery_json", "delivery.downloadPage_matches_url_code", False, str(exc))
    code = meta.get("contentCode")
    if code is not None and resolved.get("content_code") is not None:
        checks.eq("delivery_json", "delivery.contentCode_matches_resolved", code, resolved["content_code"])
    name = meta.get("name") or meta.get("filename")
    if name is not None:
        checks.eq("delivery_json", "delivery.name_matches_downloaded", name, observed.get("filename"))
    if meta.get("size") is not None:
        checks.eq("delivery_json", "delivery.size_matches_downloaded", meta.get("size"), observed.get("bytes"))
    if meta.get("sha256") is not None:
        checks.eq("delivery_json", "delivery.sha256_matches_downloaded", meta.get("sha256"), observed.get("sha256"))
    if meta.get("md5") is not None:
        checks.eq("delivery_json", "delivery.md5_matches_downloaded", meta.get("md5"), observed.get("md5"))
    if meta.get("bytes") is not None:
        checks.eq("delivery_json", "delivery.bytes_matches_downloaded", meta.get("bytes"), observed.get("bytes"))
    label = meta.get("label")
    if mode == "final" and isinstance(label, str):
        upper = label.upper()
        bad = [t for t in FINAL_FORBIDDEN_NAME_TOKENS if t.upper() in upper or t.upper() in (name or "").upper()]
        checks.add("delivery_json", "delivery.label_is_release", not bad, f"label={label!r} bad_tokens={bad}")
    if mode == "interim" and isinstance(label, str):
        checks.add("delivery_json", "delivery.label_is_interim_test",
                   "TEST-INCOMPLETE-NOT-RELEASE" in label.upper(), f"label={label!r}")


# --------------------------------------------------------------------------
# extracted /app0 payload audit (crash-fix invariants)
# --------------------------------------------------------------------------
def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(8 * 1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def classify_uniform720_manifest(total_bytes: int | None, sha256: str | None,
                                 expected_sha256: str | None = None) -> str | None:
    """Return the matched manifest pin label, or None if not a pinned uniform720 manifest."""
    if not sha256 or total_bytes != UNIFORM720_MANIFEST_BYTES:
        return None
    sha256 = sha256.lower()
    if expected_sha256:
        expected_sha256 = expected_sha256.lower()
        return f"expected:{expected_sha256[:12]}" if sha256 == expected_sha256 else None
    return UNIFORM720_MANIFEST_ALLOWED_SHA256.get(sha256)


def semantic_uniform720_problems(parsed: Any, total_bytes: int | None) -> list[str]:
    """Return semantic invariant problems for a regenerated uniform720 manifest.

    Raw sha256 is run-volatile (``generated_utc`` + ``summary.wall_seconds``
    are hashed), so final verification pins the semantic content: 292,017 B,
    schema/policy, source manifest 5a3c8e2b..., 85/85 transcode 1280x720
    High@L4.0, input 484,012,981 B, output 118,386,369 B, pack digest
    a670e088..., and every one of the 85 video outputs at 1280x720.
    """
    problems: list[str] = []
    if total_bytes != UNIFORM720_MANIFEST_BYTES:
        problems.append(f"bytes={total_bytes} want {UNIFORM720_MANIFEST_BYTES}")
    if not isinstance(parsed, dict):
        return problems + ["manifest is not a JSON object"]
    if parsed.get("schema") != "dgps4.prepared-movies.v1":
        problems.append(f"schema={parsed.get('schema')!r}")
    if parsed.get("policy") != "uniform720":
        problems.append(f"policy={parsed.get('policy')!r}")
    source = parsed.get("source_manifest") if isinstance(parsed.get("source_manifest"), dict) else {}
    if str(source.get("sha256") or "").lower() != UNIFORM720_SOURCE_MANIFEST_SHA256:
        problems.append(f"source_manifest.sha256={source.get('sha256')!r}")
    if source.get("videos") != 85:
        problems.append(f"source_manifest.videos={source.get('videos')!r}")
    summary = parsed.get("summary") if isinstance(parsed.get("summary"), dict) else {}
    for key, want in (("inputs", 85), ("outputs", 85), ("passed", 85), ("failed", 0), ("escalated", 0)):
        if summary.get(key) != want:
            problems.append(f"summary.{key}={summary.get(key)!r} want {want}")
    if summary.get("actions") != {"transcode": 85}:
        problems.append(f"summary.actions={summary.get('actions')!r}")
    if summary.get("output_resolutions") != {"1280x720": 85}:
        problems.append(f"summary.output_resolutions={summary.get('output_resolutions')!r}")
    if summary.get("output_video_profiles") != {"High@L4.0": 85}:
        problems.append(f"summary.output_video_profiles={summary.get('output_video_profiles')!r}")
    if summary.get("input_bytes") != UNIFORM720_INPUT_BYTES:
        problems.append(f"summary.input_bytes={summary.get('input_bytes')!r}")
    if summary.get("output_bytes") != UNIFORM720_OUTPUT_BYTES:
        problems.append(f"summary.output_bytes={summary.get('output_bytes')!r}")
    if str(summary.get("pack_digest_sha256") or "").lower() != UNIFORM720_PACK_DIGEST:
        problems.append(f"summary.pack_digest_sha256={summary.get('pack_digest_sha256')!r}")
    videos = parsed.get("videos")
    if not isinstance(videos, list) or len(videos) != 85:
        problems.append(f"videos_len={len(videos) if isinstance(videos, list) else type(videos).__name__} want 85")
    else:
        bad_dims = [v.get("index") for v in videos
                    if not isinstance(v, dict)
                    or (v.get("output") or {}).get("width") != 1280
                    or (v.get("output") or {}).get("height") != 720]
        if bad_dims:
            problems.append(f"videos not 1280x720 at indices {bad_dims[:6]}")
    return problems


def analyze_extracted_payload(extract_dir: Path,
                              expect_manifest_sha256: str | None = None) -> dict[str, Any]:
    """Inspect ``extract_dir/uroot`` after PkgTool.Core pkg_extract.

    Returns the observed crash-fix profile: boot-pin files, 7 shaders, 3 movie
    manifest copies (+ parsed policy/summary), extras counts and asset count.
    """
    uroot = extract_dir / "uroot"
    profile: dict[str, Any] = {"uroot": str(uroot), "uroot_present": uroot.is_dir()}
    if not uroot.is_dir():
        return profile

    wanted = {rel for rel, _size, _sha in BOOT_PINS}
    wanted |= {rel for rel, _size, _sha in SHADER_PINS}
    wanted |= set(MOVIE_MANIFEST_COPIES)
    observed: dict[str, dict[str, Any]] = {}
    extras_counts = {"analysis": 0, "movies": 0, "data": 0, "assets": 0}
    asset_files = 0
    total_files = 0
    for dirpath, _dirnames, filenames in os.walk(uroot):
        for name in filenames:
            path = Path(dirpath) / name
            rel = path.relative_to(uroot).as_posix()
            total_files += 1
            if (rel.startswith("analysis/") or rel.startswith("movies/")
                    or rel.startswith("data/")):
                extras_counts[rel.split("/", 1)[0]] += 1
            elif rel == "assets/prepared_movies_manifest.json" or rel.startswith("assets/shaders/"):
                extras_counts["assets"] += 1
            if rel == "assets/manifest.json" or rel.startswith("assets/video/") or rel.startswith("assets/packs/"):
                asset_files += 1
            if rel in wanted:
                size = path.stat().st_size
                observed[rel] = {"exists": True, "bytes": size, "sha256": _file_sha256(path)}

    def _pin(rel: str, size: int, sha: str) -> dict[str, Any]:
        got = observed.get(rel)
        ok = bool(got and got["bytes"] == size and got["sha256"] == sha)
        return {"rel": rel, "want_bytes": size, "want_sha256": sha,
                "exists": bool(got), "bytes": got["bytes"] if got else None,
                "sha256": got["sha256"] if got else None, "ok": ok,
                "absent": got is None}

    profile["boot_pins"] = [_pin(rel, size, sha) for rel, size, sha in BOOT_PINS]
    profile["shaders"] = [_pin(rel, size, sha) for rel, size, sha in SHADER_PINS]
    manifests: list[dict[str, Any]] = []
    parsed_candidates: list[dict[str, Any]] = []
    for rel in MOVIE_MANIFEST_COPIES:
        got = observed.get(rel)
        pin_label = (classify_uniform720_manifest(got["bytes"], got["sha256"], expect_manifest_sha256)
                     if got else None)
        parsed_obj: Any = None
        semantic_problems: list[str] = ["manifest missing"]
        if got:
            try:
                parsed_obj = json.loads((uroot / rel).read_text(encoding="utf-8"))
                semantic_problems = semantic_uniform720_problems(parsed_obj, got["bytes"])
                if isinstance(parsed_obj, dict):
                    parsed_candidates.append(parsed_obj)
            except Exception as exc:
                semantic_problems = [f"JSON parse failed: {type(exc).__name__}: {exc}"]
        semantic_ok = not semantic_problems
        is_stale = bool(got and got["bytes"] == STALE_MOVIE_MANIFEST_BYTES
                        and got["sha256"] == STALE_MOVIE_MANIFEST_SHA256)
        if expect_manifest_sha256:
            accept = bool(pin_label is not None and semantic_ok)
            accept_label = pin_label if accept else None
        else:
            accept = bool(semantic_ok and not is_stale)
            if accept:
                accept_label = pin_label or f"semantic-uniform720-{(got['sha256'] or '')[:12]}"
            else:
                accept_label = None
        entry: dict[str, Any] = {
            "rel": rel, "exists": bool(got),
            "bytes": got["bytes"] if got else None,
            "sha256": got["sha256"] if got else None,
            "raw_pin": pin_label,
            "semantic_ok": semantic_ok,
            "semantic_problems": semantic_problems[:8],
            "is_uniform720": accept,
            "matched_pin": accept_label,
            "is_stale_action_policy": is_stale,
        }
        manifests.append(entry)
    parsed_manifest: dict[str, Any] | None = next(
        (o for o in parsed_candidates if "policy" in o or "summary" in o),
        parsed_candidates[0] if parsed_candidates else None)
    profile["movie_manifests"] = manifests
    if isinstance(parsed_manifest, dict):
        summary = parsed_manifest.get("summary") if isinstance(parsed_manifest.get("summary"), dict) else {}
        videos = parsed_manifest.get("videos")
        source = parsed_manifest.get("source_manifest") if isinstance(parsed_manifest.get("source_manifest"), dict) else {}
        profile["movie_manifest_parsed"] = {
            "schema": parsed_manifest.get("schema"),
            "policy": parsed_manifest.get("policy"),
            "inputs": summary.get("inputs"),
            "outputs": summary.get("outputs"),
            "passed": summary.get("passed"),
            "failed": summary.get("failed"),
            "escalated": summary.get("escalated"),
            "actions": summary.get("actions"),
            "output_resolutions": summary.get("output_resolutions"),
            "output_video_profiles": summary.get("output_video_profiles"),
            "input_bytes": summary.get("input_bytes"),
            "output_bytes": summary.get("output_bytes"),
            "pack_digest_sha256": summary.get("pack_digest_sha256"),
            "source_manifest_sha256": source.get("sha256"),
            "videos_len": len(videos) if isinstance(videos, list) else None,
        }
    # Embedded eboot runtime-default audit.  The rejected be81fbd2 ELF has the
    # compile-time shader default "C:/Program Files/Git/app0/assets/shaders"
    # (MSYS path-converted); its eboot therefore carries that host path and no
    # NUL-delimited clean "/app0/assets/shaders" token.  Fixed F5F288ED carries
    # exactly one NUL-wrapped /app0/assets/shaders and zero drive-qualified
    # app0 shader paths.  The eboot also embeds its create-fself input path
    # (e.g. C:/.../drunken_goddess.elf), so we do not require zero C:/ tokens.
    eboot_path = uroot / "eboot.bin"
    eboot_info: dict[str, Any] = {"exists": eboot_path.is_file()}
    if eboot_path.is_file():
        eb = eboot_path.read_bytes()
        drive_app0 = re.findall(rb"[A-Za-z]:[^\x00]{0,240}/app0/assets/shaders", eb)
        eboot_info.update({
            "bytes": len(eb),
            "sha256": hashlib.sha256(eb).hexdigest(),
            "magic": eb[:4].hex(),
            "clean_app0_shader_default_token_present": b"\x00/app0/assets/shaders\x00" in eb,
            "bad_git_shader_path_present": b"Program Files/Git/app0/assets/shaders" in eb,
            "drive_qualified_app0_shader_path_count": len(drive_app0),
            "c_drive_token_count": eb.count(b"C:/"),
        })
    profile["eboot"] = eboot_info
    profile["extras_counts"] = extras_counts
    profile["extras_total"] = sum(extras_counts.values())
    profile["asset_files"] = asset_files
    profile["total_files"] = total_files
    return profile


def audit_payload(checks: Checks, profile: dict[str, Any], mode: str) -> None:
    """Fail-closed checks over the extracted payload profile."""
    checks.add("payload", "extracted_uroot_present", profile.get("uroot_present") is True,
               f"uroot={profile.get('uroot')}")
    if not profile.get("uroot_present"):
        return
    eb = profile.get("eboot") or {}
    if mode == "final":
        checks.add("payload", "eboot_present", eb.get("exists") is True,
                   f"bytes={eb.get('bytes')} sha256={eb.get('sha256')}")
        checks.eq("payload", "eboot_magic_4f153d1d", eb.get("magic"), "4f153d1d")
        checks.add("payload", "eboot_clean_app0_shader_default_token",
                   eb.get("clean_app0_shader_default_token_present") is True,
                   "requires NUL-delimited /app0/assets/shaders (fixed F5F288ED default)")
        checks.add("payload", "eboot_no_host_shader_path",
                   bool(eb.get("exists")) and eb.get("bad_git_shader_path_present") is False
                   and eb.get("drive_qualified_app0_shader_path_count") == 0,
                   f"bad_git={eb.get('bad_git_shader_path_present')} "
                   f"drive_app0_count={eb.get('drive_qualified_app0_shader_path_count')} "
                   f"c_drive_tokens={eb.get('c_drive_token_count')}")
        boot_ok = 0
        for pin in profile["boot_pins"]:
            checks.add("payload", f"boot_pin.{pin['rel']}", pin["ok"],
                       f"bytes={pin['bytes']} sha256={pin['sha256']} (want {pin['want_bytes']} B {pin['want_sha256'][:16]}...)")
            boot_ok += 1 if pin["ok"] else 0
        checks.eq("payload", "boot_pins_verified_count", boot_ok, len(BOOT_PINS))
        shader_ok = 0
        for pin in profile["shaders"]:
            checks.add("payload", f"shader.{Path(pin['rel']).name}", pin["ok"],
                       f"bytes={pin['bytes']} sha256={(pin['sha256'] or '')[:16]}...")
            shader_ok += 1 if pin["ok"] else 0
        checks.eq("payload", "shaders_verified_count", shader_ok, len(SHADER_PINS))
        uniform_ok = 0
        stale_any = 0
        semantic_ok_count = 0
        for man in profile["movie_manifests"]:
            checks.add("payload", f"movie_manifest.{man['rel']}", man["is_uniform720"],
                       f"bytes={man['bytes']} sha256={(man['sha256'] or '')[:16]}... "
                       f"matched_pin={man.get('matched_pin')} semantic_ok={man.get('semantic_ok')} "
                       f"problems={man.get('semantic_problems')}")
            uniform_ok += 1 if man["is_uniform720"] else 0
            stale_any += 1 if man["is_stale_action_policy"] else 0
            semantic_ok_count += 1 if man.get("semantic_ok") else 0
        checks.eq("payload", "movie_manifest_copies_uniform720_count", uniform_ok, len(MOVIE_MANIFEST_COPIES))
        checks.eq("payload", "movie_manifest_copies_semantic_ok_count", semantic_ok_count, len(MOVIE_MANIFEST_COPIES))
        checks.eq("payload", "stale_movie_manifest_copies_absent_count", stale_any, 0)
        copy_shas = {man.get("sha256") for man in profile["movie_manifests"] if man.get("sha256")}
        checks.eq("payload", "movie_manifest_copies_identical", len(copy_shas), 1)
        parsed = profile.get("movie_manifest_parsed") or {}
        checks.eq("payload", "movie_manifest_policy", parsed.get("policy"), "uniform720")
        checks.add("payload", "movie_manifest_summary_85_0",
                   parsed.get("inputs") == 85 and parsed.get("outputs") == 85 and parsed.get("passed") == 85
                   and parsed.get("failed") == 0 and parsed.get("escalated") == 0,
                   f"inputs={parsed.get('inputs')} outputs={parsed.get('outputs')} passed={parsed.get('passed')} "
                   f"failed={parsed.get('failed')} escalated={parsed.get('escalated')}")
        checks.eq("payload", "movie_manifest_pack_digest", parsed.get("pack_digest_sha256"), UNIFORM720_PACK_DIGEST)
        checks.eq("payload", "movie_manifest_output_bytes", parsed.get("output_bytes"), UNIFORM720_OUTPUT_BYTES)
        checks.eq("payload", "movie_manifest_input_bytes", parsed.get("input_bytes"), UNIFORM720_INPUT_BYTES)
        checks.eq("payload", "movie_manifest_actions_transcode_85", parsed.get("actions"), {"transcode": 85})
        checks.eq("payload", "movie_manifest_resolutions_1280x720_85", parsed.get("output_resolutions"),
                  {"1280x720": 85})
        checks.eq("payload", "movie_manifest_video_profiles_high_l4_0_85", parsed.get("output_video_profiles"),
                  {"High@L4.0": 85})
        checks.eq("payload", "movie_manifest_source_manifest_sha256", parsed.get("source_manifest_sha256"),
                  UNIFORM720_SOURCE_MANIFEST_SHA256)
        checks.eq("payload", "movie_manifest_videos_len", parsed.get("videos_len"), 85)
        checks.eq("payload", "extras_total", profile.get("extras_total"), EXTRAS_FINAL)
        checks.eq("payload", "extras_prefix_counts", profile.get("extras_counts"), EXTRAS_PREFIX_COUNTS_FINAL)
        checks.eq("payload", "asset_files", profile.get("asset_files"), ASSET_FILE_COUNT)
    else:
        # Interim negative control: the downloaded bytes must exhibit the exact
        # pre-fix crash profile (missing boot pins, stale action-policy movie
        # manifest, 318 extra files).
        absent = sum(1 for pin in profile["boot_pins"] if pin["absent"])
        checks.eq("payload", "interim_repro_boot_pins_missing_count", absent, len(BOOT_PINS))
        stale_ok = sum(1 for man in profile["movie_manifests"] if man["is_stale_action_policy"])
        checks.eq("payload", "interim_repro_stale_movie_manifest_copies_count", stale_ok, len(MOVIE_MANIFEST_COPIES))
        parsed = profile.get("movie_manifest_parsed") or {}
        checks.eq("payload", "interim_repro_movie_manifest_policy", parsed.get("policy"), "action")
        checks.eq("payload", "interim_repro_extras_total", profile.get("extras_total"), EXTRAS_INTERIM)
        checks.eq("payload", "interim_repro_asset_files", profile.get("asset_files"), ASSET_FILE_COUNT)
        checks.add("payload", "interim_repro_eboot_bad_host_shader_path",
                   eb.get("exists") is True and eb.get("bad_git_shader_path_present") is True
                   and eb.get("drive_qualified_app0_shader_path_count", 0) >= 1
                   and eb.get("clean_app0_shader_default_token_present") is False,
                   f"bad_git={eb.get('bad_git_shader_path_present')} "
                   f"drive_app0_count={eb.get('drive_qualified_app0_shader_path_count')} "
                   f"clean_token={eb.get('clean_app0_shader_default_token_present')}")


# --------------------------------------------------------------------------
# main audit
# --------------------------------------------------------------------------
def run_audit(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    mode = args.mode
    checks = Checks()
    started = time.time()
    work_dir = Path(args.work_dir).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    try:
        repo_root = Path(__file__).resolve().parents[5]
    except IndexError:
        repo_root = Path(__file__).resolve().parent
    bridge_js = repo_root / "tools" / "ps4" / "p93" / "agent38" / "gofile_wt_bridge.js"
    if not bridge_js.exists():
        bridge_js = Path(__file__).resolve().parent / "gofile_wt_bridge.js"

    expect_sha = (args.expect_sha256 or "").lower() or None
    expect_bytes = args.expect_bytes
    expect_name = args.expect_filename
    if mode == "interim":
        expect_sha = expect_sha or INTERIM_SHA256
        expect_bytes = INTERIM_BYTES if expect_bytes is None else expect_bytes
        expect_name = expect_name or INTERIM_FILENAME
    if mode == "final":
        if not expect_sha or expect_bytes is None:
            return {"schema": SCHEMA, "tool": TOOL, "error":
                    "final mode requires --expect-sha256 and --expect-bytes (no metadata-only pass)"}, 2
    if expect_sha and not SHA256_RE.match(expect_sha):
        return {"schema": SCHEMA, "tool": TOOL, "error": f"invalid --expect-sha256: {expect_sha!r}"}, 2
    if expect_bytes is not None and expect_bytes <= 0:
        return {"schema": SCHEMA, "tool": TOOL, "error": f"invalid --expect-bytes: {expect_bytes!r}"}, 2
    if args.expect_manifest_sha256:
        args.expect_manifest_sha256 = args.expect_manifest_sha256.lower()
        if not SHA256_RE.match(args.expect_manifest_sha256):
            return {"schema": SCHEMA, "tool": TOOL,
                    "error": f"invalid --expect-manifest-sha256: {args.expect_manifest_sha256!r}"}, 2

    report: dict[str, Any] = {
        "schema": SCHEMA, "tool": TOOL, "tool_version": VERSION,
        "generated_utc": utc_now(), "mode": mode,
        "work_dir": str(work_dir),
        "expectations": {"sha256": expect_sha, "bytes": expect_bytes, "filename": expect_name},
        "environment": {"python": sys.version.split()[0], "platform": sys.platform},
    }

    resolved: dict[str, Any] = {}
    dl: dict[str, Any] = {}
    dest: Path | None = None
    filename: str | None = None

    if args.local_file:
        dest = Path(args.local_file).resolve()
        filename = dest.name
        report["source"] = {"kind": "local_file", "path": str(dest)}
        checks.add("source", "local_file_exists", dest.is_file(), str(dest))
        if dest.is_file():
            observed = stream_hash_file(dest)
            dl = {"ok": True, "bytes": observed["bytes"], "sha256": observed["sha256"],
                  "md5": observed["md5"], "magic": observed["magic"], "dest": str(dest),
                  "http_status": None, "final_host": None}
    else:
        if not args.url:
            return {"schema": SCHEMA, "tool": TOOL, "error": "either --url or --local-file is required"}, 2
        report["source"] = {"kind": "gofile_page", "url": args.url}
        report["generated_utc"] = utc_now()
        resolved = resolve_gofile(args.url, work_dir, args.node, bridge_js, args.http_timeout)
        resolved_pub = {k: v for k, v in resolved.items() if not k.startswith("_")}
        report["resolve"] = resolved_pub
        checks.add("resolve", "gofile_page_code_parsed", bool(resolved.get("content_code")),
                   str(resolved.get("content_code")))
        checks.add("resolve", "guest_account_created", bool(resolved.get("account", {}).get("api_status") == "ok"),
                   json.dumps(resolved.get("account", {})))
        checks.add("resolve", "wt_script_fetched", bool(resolved.get("wt", {}).get("script_sha256")),
                   f"script_sha256={resolved.get('wt', {}).get('script_sha256')}")
        checks.add("resolve", "contents_api_ok", resolved.get("ok") is True,
                   resolved.get("error", f"http={resolved.get('contents_http_status')}"))
        if not resolved.get("ok"):
            report["checks"] = checks.items
            report["summary"] = checks.summary()
            report["verdict"] = "DELIVERY_DOWNLOAD_FAIL"
            report["elapsed_seconds"] = round(time.time() - started, 2)
            return report, 1
        file_meta = resolved["file"]
        filename = file_meta.get("name")
        report["resolved_file"] = file_meta
        checks.add("resolve", "single_file_selected", bool(filename), f"name={filename!r}")
        if mode == "final":
            checks.add("resolve", "resolved_not_interim_content_id",
                       file_meta.get("id") != INTERIM_CONTENT_ID and resolved.get("content_code") != INTERIM_CONTENT_CODE,
                       f"content_code={resolved.get('content_code')} id={file_meta.get('id')}")
            checks.add("resolve", "download_link_host_is_gofile",
                       is_gofile_download_host(resolved.get("download_link_host", "")),
                       f"host={resolved.get('download_link_host')}")
        if resolved.get("folder_children"):
            checks.add("resolve", "folder_has_exactly_one_file",
                       len([c for c in resolved["folder_children"] if c.get("type") == "file"]) == 1,
                       f"children={[c.get('name') for c in resolved['folder_children']]}")

        dest = work_dir / (expect_name or filename or "downloaded.pkg")
        # Never trust the server filename for path traversal; use basename only.
        dest = work_dir / Path(dest.name).name
        report["download_dest"] = str(dest)
        dl = download_stream(resolved["_link"], dest, resolved["_account_token"],
                             timeout=args.download_timeout, resume=not args.no_resume)
        dl_pub = {k: v for k, v in dl.items() if k not in ("dest",)}
        report["download"] = dl_pub
        checks.add("download", "http_download_ok", dl.get("ok") is True, dl.get("error", f"http={dl.get('http_status')}"))
        if dl.get("ok"):
            checks.add("download", "download_status_200_or_206", dl.get("http_status") in (200, 206),
                       f"status={dl.get('http_status')}")
            checks.add("download", "download_from_gofile_host",
                       is_gofile_download_host(dl.get("final_host") or ""),
                       f"final_host={dl.get('final_host')}")
            if file_meta.get("size") is not None:
                checks.eq("download", "download_bytes_match_api_size", dl.get("bytes"), file_meta.get("size"))
            if file_meta.get("md5"):
                checks.eq("download", "download_md5_matches_api_md5", dl.get("md5"), file_meta.get("md5"))
            cd = dl.get("content_disposition") or ""
            if cd:
                checks.add("download", "content_disposition_provided", True, cd)
            observed = {"bytes": dl.get("bytes"), "sha256": dl.get("sha256"), "md5": dl.get("md5"),
                        "magic": dl.get("magic"), "filename": filename}

    if dl.get("ok") and dest is not None:
        if "observed" not in locals():
            observed = {"bytes": dl.get("bytes"), "sha256": dl.get("sha256"), "md5": dl.get("md5"),
                        "magic": dl.get("magic"), "filename": filename}
        report["observed"] = observed
        # --- identity checks -------------------------------------------------
        checks.add("identity", "sha256_wellformed", bool(SHA256_RE.match(observed.get("sha256") or "")),
                   observed.get("sha256"))
        checks.eq("identity", "sha256_matches_expected", observed.get("sha256"), expect_sha)
        if expect_bytes is not None:
            checks.eq("identity", "bytes_match_expected", observed.get("bytes"), expect_bytes)
        if expect_name:
            checks.eq("identity", "filename_matches_expected", filename, expect_name)
        checks.eq("identity", "pkg_magic_7f434e54", observed.get("magic"), PKG_MAGIC.hex())
        if mode == "final":
            forbid = sha_prefix_verdict(observed.get("sha256") or "", observed.get("md5") or "")
            checks.add("identity", "not_a_forbidden_superseded_identity", forbid is None, forbid or "ok")

        # --- label / single-file checks -------------------------------------
        if mode == "final":
            problems = final_name_problems(filename or "")
            checks.add("label", "final_filename_has_no_test_interim_split_markers", not problems,
                       "; ".join(problems) or f"name={filename}")
            if filename and filename != (resolved.get("file", {}).get("name") if resolved else filename):
                checks.add("label", "resolved_name_matches_downloaded_name", False,
                           f"{resolved.get('file', {}).get('name')!r} != {filename!r}")
        else:
            problems = interim_name_problems(filename or "")
            checks.add("label", "interim_filename_carries_test_incomplete_label", not problems,
                       "; ".join(problems) or f"name={filename}")
            checks.eq("label", "interim_md5_pin", observed.get("md5"), INTERIM_MD5)

        # --- delivery metadata cross-check (optional) ------------------------
        if args.delivery_json:
            try:
                meta = json.loads(Path(args.delivery_json).read_text(encoding="utf-8"))
                if not isinstance(meta, dict):
                    raise ValueError("delivery JSON must be an object")
                checks.add("delivery_json", "delivery_json_parsed", True, args.delivery_json)
                audit_delivery_metadata(checks, meta, {**observed, "filename": filename}, resolved, mode)
            except Exception as exc:
                checks.add("delivery_json", "delivery_json_parsed", False, f"{type(exc).__name__}: {exc}")

        # --- PkgTool.Core (optional) ----------------------------------------
        if args.pkgtool and not args.no_pkgtool:
            pkgtool = Path(args.pkgtool)
            checks.add("pkgtool", "pkgtool_exists", pkgtool.is_file(), str(pkgtool))
            if pkgtool.is_file():
                extract_dir = work_dir / "extract"
                pt = run_pkgtool(pkgtool, dest, extract_dir, timeout=args.pkgtool_timeout)
                report["pkgtool"] = pt
                val = pt["validate"]
                checks.add("pkgtool", "pkg_validate_rc0", val.get("rc") == 0, f"rc={val.get('rc')}")
                checks.add("pkgtool", "pkg_validate_no_fail_lines", val.get("fail_lines") == 0,
                           f"ok={val.get('ok_lines')} fail={val.get('fail_lines')}")
                checks.add("pkgtool", "pkg_validate_ok_lines_min", val.get("ok_lines", 0) >= 20,
                           f"ok_lines={val.get('ok_lines')}")
                if args.expect_validate_ok is not None:
                    checks.eq("pkgtool", "pkg_validate_ok_lines_expected", val.get("ok_lines"), args.expect_validate_ok)
                lst = pt["listentries"]
                checks.add("pkgtool", "pkg_listentries_rc0", lst.get("rc") == 0, f"rc={lst.get('rc')} entries={lst.get('entry_lines')}")
                checks.add("pkgtool", "pkg_listentries_entries_min10", lst.get("entry_lines", 0) >= 10,
                           f"entries={lst.get('entry_lines')}")
                ext = pt["extract"]
                checks.add("pkgtool", "pkg_extract_rc0", ext.get("rc") == 0, f"rc={ext.get('rc')}")
                checks.add("pkgtool", "pkg_extract_files_present", ext.get("file_count", 0) >= 100,
                           f"files={ext.get('file_count')}")
                if args.expect_extract_files is not None:
                    checks.eq("pkgtool", "pkg_extract_files_expected", ext.get("file_count"), args.expect_extract_files)
                if args.expect_listentries is not None:
                    checks.eq("pkgtool", "pkg_listentries_expected", lst.get("entry_lines"), args.expect_listentries)
                if not args.no_payload_pins and ext.get("rc") == 0:
                    profile = analyze_extracted_payload(extract_dir, args.expect_manifest_sha256)
                    report["payload"] = profile
                    audit_payload(checks, profile, mode)
        elif mode == "final" and not args.no_payload_pins:
            # Final mode must prove the crash-fix payload invariants on the
            # extracted bytes; silently skipping payload pins is not a pass.
            checks.add("payload", "pkgtool_required_for_payload_pins", False,
                       "final mode requires --pkgtool (or explicit --no-payload-pins)")

    summary = checks.summary()
    report["checks"] = checks.items
    report["summary"] = summary
    report["failures"] = checks.failures()
    report["elapsed_seconds"] = round(time.time() - started, 2)
    passed = summary["failed"] == 0 and summary["total"] > 0 and dl.get("ok") is True
    report["verdict"] = "DELIVERY_DOWNLOAD_PASS" if passed else "DELIVERY_DOWNLOAD_FAIL"
    return report, 0 if passed else 1


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--url", help="gofile share page URL (https://gofile.io/d/<code>)")
    p.add_argument("--local-file", help="verify an existing local file instead of downloading")
    p.add_argument("--mode", choices=["final", "interim"], default="final")
    p.add_argument("--expect-sha256", help="expected package sha256 (mandatory in final mode)")
    p.add_argument("--expect-bytes", type=int, help="expected package size in bytes (mandatory in final mode)")
    p.add_argument("--expect-filename", help="expected delivered filename")
    p.add_argument("--expect-manifest-sha256",
                   help="require all 3 movie manifest copies to equal this sha256 "
                        "(default: accept pinned uniform720 4525faa9... or regenerated 370f53cf...)")
    p.add_argument("--delivery-json", help="optional final_delivery.json / delivery metadata to cross-check")
    p.add_argument("--work-dir", default="work/p93_agent38/delivery", help="download/extract work directory")
    p.add_argument("--json-out", help="write the JSON report to this path")
    p.add_argument("--pkgtool", help="path to OpenOrbis PkgTool.Core.exe (optional)")
    p.add_argument("--no-pkgtool", action="store_true", help="skip PkgTool even if --pkgtool is given")
    p.add_argument("--no-payload-pins", action="store_true",
                   help="skip extracted /app0 payload (boot pins/shaders/uniform720 manifest/extras) checks")
    p.add_argument("--node", default="node", help="node executable for the wt bridge")
    p.add_argument("--http-timeout", type=float, default=30.0)
    p.add_argument("--download-timeout", type=float, default=120.0)
    p.add_argument("--pkgtool-timeout", type=float, default=900.0)
    p.add_argument("--no-resume", action="store_true", help="ignore existing .part file")
    p.add_argument("--expect-validate-ok", type=int, help="expected PkgTool [OK] line count")
    p.add_argument("--expect-extract-files", type=int, help="expected PkgTool extract file count")
    p.add_argument("--expect-listentries", type=int, help="expected PkgTool listentries count")
    p.add_argument("--quiet", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    report, rc = run_audit(args)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    if not args.quiet:
        if "error" in report and "checks" not in report:
            print(f"[agent38-delivery] ERROR {report['error']}", file=sys.stderr)
        else:
            s = report.get("summary", {})
            obs = report.get("observed", {})
            print(f"[agent38-delivery] {report.get('verdict')} mode={report.get('mode')} "
                  f"checks={s.get('passed')}/{s.get('total')} failed={s.get('failed')} "
                  f"sha256={obs.get('sha256')} bytes={obs.get('bytes')} "
                  f"elapsed={report.get('elapsed_seconds')}s")
            for item in report.get("failures", []):
                print(f"  FAIL [{item['group']}] {item['name']}: {item['detail']}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
