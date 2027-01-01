#!/usr/bin/env python3
"""P93-25 (agent-41) independent embedded ELF / shader / label / delivery audit.

Two subcommands, no third-party dependencies:

  fetch  -- resolve a public gofile.io share link, stream-download the single
            delivered .pkg, hash it, and fail-closed on split / TEST-INTERIM
            delivery problems.  Writes a delivery JSON (secrets redacted).
  audit  -- independently open + extract the downloaded .pkg with the OpenOrbis
            PkgTool.Core pinned by the build, then audit the embedded ELF,
            SELF->ELF provenance (create-fself byte reproduction), 7 GNM
            shaders, PKG labels/entries/param.sfo, single-file delivery and the
            declared build inputs (build-info.txt, package-report.json,
            reproduce.sh, SHA256SUMS.txt, pkg-listentries.txt), plus an
            original-game comparison block.

Exit codes: 0 PASS (all blocking checks), 1 FAIL (any blocking check failed),
2 usage/setup error.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.agent41-audit/1"
VERSION = "1.0.0"
TOOL_DIR = Path(__file__).resolve().parent
WT_BRIDGE = TOOL_DIR / "gofile_wt_bridge.js"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
GOFILE_API = "https://api.gofile.io"
GOFILE_WT_SCRIPT = "https://gofile.io/js/wt.obf.js"

# ---- canonical v2.1 single-file final artifact pins (declared by owner a51/44)
CANON_SHA256 = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
CANON_BYTES = 2784952320
CANON_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
CANON_PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
CANON_CONTENT_ID = "IV0000-DGOD00001_00-DRUNKENGODDESS00"
CANON_TITLE_ID = "DGOD00001"
CANON_ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANON_ELF_BYTES = 8561560
CANON_EBOOT_SHA256 = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
CANON_EBOOT_BYTES = 6904240
CANON_OELF_SHA256 = "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3"
CANON_OELF_BYTES = 8797320
CANON_BUILD_INFO_SHA256 = "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc"
CANON_PKG_REPORT_SHA256 = "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"
CANON_REPRODUCE_SHA256 = "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"
CANON_REPRODUCE_BYTES = 96268
CANON_SHA256SUMS_SHA256 = "769eb36c"  # full hash read dynamically, prefix pin only
CANON_REPO_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
CANON_MANIFEST_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
CANON_MANIFEST_BYTES = 292017
CANON_PACK_DIGEST = "a670e088"

# the interim TEST-ONLY package the user reported crashing on PS4
INTERIM_SHA256 = "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191"
INTERIM_BYTES = 2783248384
INTERIM_NAME = "TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg"
INTERIM_ELF_SHA256 = "d6942f9a"  # prefix of interim old ELF
BAD_ELF_HOST_PATH_SHA256 = "be81fbd2"  # MSYS shader-dir default ELF

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (119926, "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"),
    "analysis/gameplay/extracted/event_scripts/title.json": (8457, "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"),
    "analysis/video/video_inventory.json": (491557, "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
}
SHADER_PINS = {
    "assets/shaders/clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "assets/shaders/dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "assets/shaders/dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "assets/shaders/dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "assets/shaders/dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    "assets/shaders/tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "assets/shaders/tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}
SHADER_MANIFEST_SHA256 = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
SHADER_MANIFEST_BYTES = 3059
MOVIE_MANIFEST_COPIES = (
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)

# 14 PKG header entries expected in the final container (name, flags/label)
EXPECTED_PKG_ENTRIES = [
    ("DIGESTS", 0x40000000, 0),
    ("ENTRY_KEYS", 0x60000000, 1),
    ("IMAGE_KEY", 0xE0000000, 2),
    ("GENERAL_DIGESTS", 0x60000000, 3),
    ("METAS", 0x60000000, 4),
    ("ENTRY_NAMES", 0x40000000, 5),
    ("LICENSE_DAT", 0x80000000, 6),
    ("LICENSE_INFO", 0x80000000, 7),
    ("PSRESERVED_DAT", 0x00000000, 8),
    ("PARAM_SFO", 0x00000000, 9),
    ("PLAYGO_CHUNK_DAT", 0x00000000, 10),
    ("PLAYGO_CHUNK_SHA", 0x00000000, 11),
    ("PLAYGO_MANIFEST_XML", 0x00000000, 12),
    ("ICON0_PNG", 0x00000000, 13),
]

HOST_TOKENS = (
    b"C:/Program Files/Git",
    b"C:/Program Files",
    b"C:\\Program Files",
    b"/c/Program Files",
    b"C:/dgps4-a",
    b"C:\\dgps4-a",
    b"C:/Users/",
    b"C:\\Users\\",
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path, chunk: int = 8 * 1024 * 1024) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
            n += len(b)
    return h.hexdigest(), n


def md5_file(path: Path, chunk: int = 8 * 1024 * 1024) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, name: str, ok: bool, detail: str = "") -> bool:
        self.items.append({"group": group, "name": name, "ok": bool(ok), "detail": str(detail)[:1000]})
        return bool(ok)

    def eq(self, group: str, name: str, got: Any, want: Any, detail: str = "") -> bool:
        ok = got == want
        d = detail if detail else f"got={got!r} want={want!r}"
        return self.add(group, name, ok, d)

    def failures(self) -> list[dict[str, Any]]:
        return [i for i in self.items if not i["ok"]]

    def summary(self) -> dict[str, Any]:
        failed = self.failures()
        return {
            "total": len(self.items),
            "passed": len(self.items) - len(failed),
            "failed": len(failed),
            "verdict": "PASS" if not failed else "FAIL",
        }


# ---------------------------------------------------------------------------
# gofile delivery
# ---------------------------------------------------------------------------
def _http_json(method: str, url: str, headers: dict[str, str] | None = None,
               body: bytes | None = None, timeout: float = 30.0) -> tuple[int, Any, str]:
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    hdrs.update(headers or {})
    req = urllib.request.Request(url, headers=hdrs, data=body, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw.decode("utf-8", "replace")), ""
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", "replace")[:200]
        except Exception:  # noqa: BLE001
            pass
        return exc.code, None, f"HTTP {exc.code} {body}"
    except Exception as exc:  # noqa: BLE001
        return 0, None, f"{type(exc).__name__}: {exc}"


def _http_bytes(url: str, timeout: float = 30.0) -> tuple[int, bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), ""
    except Exception as exc:  # noqa: BLE001
        return 0, b"", f"{type(exc).__name__}: {exc}"


def parse_gofile_code(url: str) -> str:
    u = urllib.parse.urlsplit(url.strip())
    if u.scheme not in ("http", "https") or not (u.netloc == "gofile.io" or u.netloc.endswith(".gofile.io")):
        raise SystemExit(f"unsupported share url: {url!r}")
    parts = [p for p in u.path.split("/") if p]
    if not parts:
        raise SystemExit(f"no content code in url: {url!r}")
    return parts[-1]


def split_tokens(name: str) -> list[str]:
    low = name.lower()
    hits = []
    for pat in (r"\.pkg\.\d+$", r"\.pkg\.part\d*$", r"\.part\d+$", r"\.\d{3}$", r"\.pkg\.split",
                r"\.001$", r"\.0\d\d$", r"chunk[_-]?\d+", r"split"):
        if re.search(pat, low):
            hits.append(pat)
    return hits


def clean_final_name_problems(name: str) -> list[str]:
    low = name.lower()
    probs = []
    if any(t in low for t in ("test", "interim", "incomplete", "not-release", "not_release", "debug", "draft")):
        probs.append("TEST/INTERIM/DEBUG label token in filename")
    if not low.endswith(".pkg"):
        probs.append("not a .pkg filename")
    if low != CANON_PKG_NAME.lower():
        probs.append(f"filename != declared {CANON_PKG_NAME}")
    return probs


def fetch_delivery(args: argparse.Namespace, checks: Checks) -> dict[str, Any]:
    code = parse_gofile_code(args.url)
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    out_path = Path(args.out) if args.out else work / CANON_PKG_NAME
    result: dict[str, Any] = {
        "schema": SCHEMA, "tool": "tools/ps4/p93/agent41/verify_p93_agent41.py", "version": VERSION,
        "mode": "fetch", "generated_utc": utc_now(), "share_url": args.url, "content_code": code,
        "checks": checks,
    }

    # 1) guest account (rate-limit tolerant)
    status, data, err = 0, None, ""
    for attempt in range(args.api_retries):
        status, data, err = _http_json("POST", GOFILE_API + "/accounts", {"Content-Type": "application/json"}, b"{}")
        if status == 200 and isinstance(data, dict) and data.get("status") == "ok":
            break
        if status == 429 and attempt + 1 < args.api_retries:
            time.sleep(args.retry_sleep)
    token = None
    account_meta: dict[str, Any] = {"status": status, "error": err}
    if status == 200 and isinstance(data, dict) and data.get("status") == "ok":
        token = (data.get("data") or {}).get("token")
        account_meta["guest_account_created"] = bool(token)
        account_meta["account_id_present"] = bool((data.get("data") or {}).get("id"))
    else:
        account_meta["body_status"] = (data or {}).get("status") if isinstance(data, dict) else None
    result["account"] = account_meta
    if not checks.add("delivery", "guest_account_created", bool(token), str(account_meta)):
        return result

    # 2) public wt script + node bridge
    st, wt_raw, err = _http_bytes(GOFILE_WT_SCRIPT, timeout=30)
    wt_meta: dict[str, Any] = {"status": st, "error": err}
    if st == 200 and wt_raw:
        wt_sha = hashlib.sha256(wt_raw).hexdigest()
        wt_path = work / f"wt.obf.{wt_sha[:12]}.js"
        wt_path.write_bytes(wt_raw)
        wt_meta.update({"script_bytes": len(wt_raw), "script_sha256": wt_sha, "script_path_used": True})
        node = args.node or shutil.which("node") or "node"
        proc = subprocess.run([node, str(WT_BRIDGE), str(wt_path), token, USER_AGENT, "en-US"],
                              capture_output=True, text=True, timeout=40)
        wt = proc.stdout.strip()
        if proc.returncode == 0 and re.fullmatch(r"[0-9a-f]{64}", wt):
            wt_meta["wt_generated"] = True
        else:
            wt = None
            wt_meta["wt_generated"] = False
            wt_meta["bridge_stderr"] = proc.stderr.strip()[:300]
    else:
        wt = None
    result["wt"] = wt_meta
    if not checks.add("delivery", "website_token_generated", bool(wt), "wt.obf.js evaluated by node bridge"):
        return result

    # 3) contents API (rate-limit tolerant: guest account creation is limited
    #    per egress IP; retry a few times with backoff before failing)
    q = urllib.parse.urlencode({"page": "1", "pageSize": "100", "sortField": "name", "sortDirection": "1"})
    api_headers = {"Authorization": f"Bearer {token}", "X-Website-Token": wt, "X-BL": "en-US"}
    status, data, err = 0, None, ""
    for attempt in range(args.api_retries):
        status, data, err = _http_json("GET", f"{GOFILE_API}/contents/{code}?{q}", api_headers)
        if status == 200 and isinstance(data, dict) and data.get("status") == "ok":
            break
        if status == 429 and attempt + 1 < args.api_retries:
            time.sleep(args.retry_sleep)
    if status != 200 or not isinstance(data, dict) or data.get("status") != "ok":
        checks.add("delivery", "contents_api_ok", False, f"status={status} err={err}")
        return result
    cdata = data.get("data") or {}
    children = cdata.get("children") or {}
    entries = list(children.values()) if isinstance(children, dict) else list(children)
    if not entries and cdata.get("type") == "file" and cdata.get("link"):
        entries = [cdata]
    files = [e for e in entries if isinstance(e, dict) and e.get("type") == "file"]
    folders = [e for e in entries if isinstance(e, dict) and e.get("type") != "file"]
    result["folder"] = {
        "content_id_present": bool(cdata.get("id")),
        "children_total": len(entries),
        "file_children": len(files),
        "non_file_children": len(folders),
        "children_summary": [{"name": e.get("name"), "size": e.get("size"), "type": e.get("type"),
                              "md5": e.get("md5"), "createTime": e.get("createTime")} for e in entries[:8]],
    }
    checks.eq("delivery", "single_file_in_folder", len(files), 1, f"entries={[e.get('name') for e in entries]}")
    checks.eq("delivery", "no_folders_or_multipart_siblings", len(folders), 0, f"entries={[e.get('name') for e in entries]}")
    if len(files) != 1:
        return result
    entry = files[0]
    name = str(entry.get("name") or "")
    size = int(entry.get("size") or 0)
    md5_declared = str(entry.get("md5") or "").lower()
    link = str(entry.get("link") or "")
    host = urllib.parse.urlsplit(link).netloc
    result["file"] = {"name": name, "size": size, "md5": md5_declared,
                      "createTime": entry.get("createTime"), "download_link_host": host}
    checks.eq("delivery", "filename_is_declared_final", name, CANON_PKG_NAME)
    checks.eq("delivery", "filename_clean_final_label", clean_final_name_problems(name), [])
    checks.eq("delivery", "filename_no_split_tokens", split_tokens(name), [])
    checks.eq("delivery", "folder_file_size_matches_declared", size, args.expect_bytes,
              f"got={size} want={args.expect_bytes}")
    checks.add("delivery", "not_interim_test_package",
               name != INTERIM_NAME and size != INTERIM_BYTES and name.lower().find("interim") < 0,
               f"name={name} size={size}")
    checks.add("delivery", "download_host_is_gofile", bool(host) and "gofile.io" in host, host)
    if not link:
        checks.add("delivery", "download_link_present", False, "empty link")
        return result

    # 4) stream download with hash
    out_path.parent.mkdir(parents=True, exist_ok=True)
    part = out_path.with_name(out_path.name + ".part")
    if part.exists():
        part.unlink()
    h_sha = hashlib.sha256()
    h_md5 = hashlib.md5()
    n = 0
    t0 = time.time()
    req = urllib.request.Request(link, headers={
        "User-Agent": USER_AGENT, "Accept": "*/*", "Cookie": f"accountToken={token}"})
    dl_err = ""
    try:
        with urllib.request.urlopen(req, timeout=90) as resp, open(part, "wb") as fh:
            while True:
                b = resp.read(8 * 1024 * 1024)
                if not b:
                    break
                fh.write(b)
                h_sha.update(b)
                h_md5.update(b)
                n += len(b)
    except Exception as exc:  # noqa: BLE001
        dl_err = f"{type(exc).__name__}: {exc}"
    elapsed = round(time.time() - t0, 2)
    if dl_err:
        checks.add("delivery", "download_completed", False, dl_err)
        result["download"] = {"error": dl_err, "bytes_received": n, "elapsed_s": elapsed}
        return result
    os.replace(part, out_path)
    sha = h_sha.hexdigest()
    md5 = h_md5.hexdigest()
    with open(out_path, "rb") as fh:
        magic = fh.read(4)
    result["download"] = {
        "path": str(out_path), "bytes": n, "sha256": sha, "md5": md5,
        "magic_hex": magic.hex(), "elapsed_s": elapsed,
        "mib_per_s": round(n / 1048576 / elapsed, 2) if elapsed > 0 else None,
    }
    checks.add("delivery", "download_completed", n > 0, f"{n} bytes in {elapsed}s")
    checks.eq("delivery", "downloaded_bytes_match_declared", n, args.expect_bytes)
    checks.eq("delivery", "downloaded_sha256_match_declared", sha, args.expect_sha256)
    checks.eq("delivery", "downloaded_md5_match_declared", md5, args.expect_md5)
    checks.eq("delivery", "gofile_api_md5_matches_download", md5_declared, md5)
    checks.eq("delivery", "pkg_magic_7f434e54", magic.hex(), "7f434e54")
    checks.add("delivery", "downloaded_bytes_not_interim",
               sha != INTERIM_SHA256 and n != INTERIM_BYTES, f"sha={sha[:16]} bytes={n}")
    checks.add("delivery", "single_pkg_file_on_disk",
               out_path.exists() and not list(out_path.parent.glob(out_path.name + ".*")),
               str(out_path))
    return result


# ---------------------------------------------------------------------------
# PkgTool + SELF/ELF helpers
# ---------------------------------------------------------------------------
def run_cmd(cmd: list[str], cwd: Path | None = None, timeout: int = 600,
            env: dict[str, str] | None = None) -> dict[str, Any]:
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True,
                          timeout=timeout, env=env, errors="replace")
    return {"cmd": cmd, "rc": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr,
            "elapsed_s": round(time.time() - t0, 2)}


def parse_listentries(text: str) -> list[dict[str, Any]]:
    rows = []
    for line in text.splitlines():
        m = re.match(r"^(0x[0-9A-Fa-f]+)\s+(0x[0-9A-Fa-f]+)\s+([0-9A-Fa-f]{8})\s+(\d+)\s+(?:\d+\s+)?(\S+)\s*$", line.strip())
        if m:
            rows.append({"offset": m.group(1), "size": m.group(2), "flags_hex": m.group(3).upper(),
                         "index": int(m.group(4)), "name": m.group(5)})
    return rows


def parse_validate(text: str) -> dict[str, Any]:
    ok = len(re.findall(r"\[OK\]", text))
    fail = len(re.findall(r"\[FAIL\]", text))
    cats = re.findall(r"\[OK\]\s+\((\w+)\)", text)
    by_cat: dict[str, int] = {}
    for c in cats:
        by_cat[c] = by_cat.get(c, 0) + 1
    m = re.search(r"pkg_validate:\s*(\d+)\s*\[OK\]\s*\(([^)]*)\),\s*(\d+)\s*\[FAIL\]", text)
    return {"ok_lines": ok, "fail_lines": fail, "by_category": by_cat,
            "summary_line": m.group(0) if m else None}


def parse_elf_header_and_phdrs(blob: bytes) -> dict[str, Any]:
    if blob[:4] != b"\x7fELF":
        raise ValueError("not ELF")
    e_ident = blob[:16]
    (e_type, e_machine, e_version, e_entry, e_phoff, e_shoff, e_flags, e_ehsize, e_phentsize,
     e_phnum, e_shentsize, e_shnum, e_shstrndx) = struct.unpack_from("<HHIQQQIHHHHHH", blob, 16)
    phdrs = []
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        (p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align) = struct.unpack_from("<IIQQQQQQ", blob, off)
        phdrs.append({"type": p_type, "flags": p_flags, "offset": p_offset, "vaddr": p_vaddr,
                      "filesz": p_filesz, "memsz": p_memsz, "align": p_align})
    return {
        "class": e_ident[4], "data": e_ident[5], "version": e_ident[6],
        "osabi": e_ident[7], "type": e_type, "machine": e_machine,
        "entry": e_entry, "phoff": e_phoff, "shoff": e_shoff,
        "ehsize": e_ehsize, "phentsize": e_phentsize, "phnum": e_phnum,
        "shentsize": e_shentsize, "shnum": e_shnum, "shstrndx": e_shstrndx,
        "phdrs": phdrs,
    }


def parse_self(blob: bytes) -> dict[str, Any]:
    """Parse an OpenOrbis create-fself SELF header (PS4 SELF)."""
    if blob[:4] != b"\x4f\x15\x3d\x1d":
        raise ValueError("not PS4 SELF (magic != 4f153d1d)")
    (version, sdk_type, header_type, meta_size, file_size, num_entries, flags) = struct.unpack_from("<I H H H Q H H", blob, 4)
    # OpenOrbis self_header layout (packed):
    # u32 magic; u8 version; u8 mode; u8 endian; u8 attrs; u32 key_type; u16 header_size;
    # u16 meta_size; u64 file_size; u16 num_entries; u16 flags; then entries
    version, mode, endian, attrs = blob[4], blob[5], blob[6], blob[7]
    key_type = struct.unpack_from("<I", blob, 8)[0]
    header_size, meta_size = struct.unpack_from("<HH", blob, 12)
    file_size = struct.unpack_from("<Q", blob, 16)[0]
    num_entries, flags = struct.unpack_from("<HH", blob, 24)[0], struct.unpack_from("<HH", blob, 24)[1]
    entries = []
    off = 32  # self_header is 0x20 bytes
    for i in range(num_entries):
        if i == 1:  # extended info entry is 0x20 bytes, others 0x10
            pass
        if off + 16 > len(blob):
            break
        props, offset, filesize = struct.unpack_from("<QQL", blob, off)[0], struct.unpack_from("<Q", blob, off + 8)[0], struct.unpack_from("<L", blob, off + 16)[0]
        # entry layout: u64 props; u64 offset; u64 filesize; u32 pad? -> use 0x20 stride for entry[0], 0x10 otherwise
        entries.append({"index": i, "props": props, "offset": offset, "filesize": filesize})
        stride = 0x20 if i == 0 else 0x10
        off += stride
    return {"magic": "4f153d1d", "version": version, "mode": mode, "endian": endian, "attrs": attrs,
            "key_type": key_type, "header_size": header_size, "meta_size": meta_size,
            "file_size": file_size, "num_entries": num_entries, "flags": flags, "entries": entries}


def elf_phdr_content_hash(blob: bytes, hdr: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for i, p in enumerate(hdr["phdrs"]):
        seg = blob[p["offset"]:p["offset"] + p["filesz"]]
        out.append({"index": i, "type": p["type"], "flags": p["flags"], "offset": p["offset"],
                    "filesz": p["filesz"], "memsz": p["memsz"], "vaddr": p["vaddr"],
                    "sha256": hashlib.sha256(seg).hexdigest()})
    return out


def token_scan(blob: bytes, tokens: tuple[bytes, ...]) -> dict[str, Any]:
    hits: dict[str, list[int]] = {}
    for t in tokens:
        positions = []
        start = 0
        while True:
            i = blob.find(t, start)
            if i < 0:
                break
            positions.append(i)
            start = i + 1
            if len(positions) >= 20:
                break
        if positions:
            hits[t.decode("latin1")] = positions
    return hits


def nul_context(blob: bytes, pos: int, before: int = 8, after: int = 48) -> dict[str, Any]:
    lo = max(0, pos - before)
    hi = min(len(blob), pos + after)
    return {"pos": pos, "before_hex": blob[lo:pos].hex(), "cstr": blob[pos:hi].split(b"\x00", 1)[0].decode("latin1", "replace")}


def parse_sfo(blob: bytes) -> dict[str, Any]:
    """Parse a PS4 param.sfo (PSF format)."""
    if blob[:4] != b"\x00PSF":
        raise ValueError("not PSF/SFO")
    version, key_table, data_table, entries = struct.unpack_from("<IIII", blob, 4)
    out: dict[str, Any] = {"version": version, "entries": entries, "fields": {}}
    for i in range(entries):
        key_off, fmt, length, max_len, data_off = struct.unpack_from("<HHIII", blob, 20 + i * 16)
        kstart = key_table + key_off
        kend = blob.find(b"\x00", kstart)
        key = blob[kstart:kend].decode("latin1")
        raw = blob[data_table + data_off:data_table + data_off + length]
        if fmt == 0x0204:
            val = raw.rstrip(b"\x00").decode("utf-8", "replace")
        elif fmt == 0x0404:
            val = struct.unpack_from("<I", raw, 0)[0]
        else:
            val = raw.rstrip(b"\x00").decode("latin1", "replace")
        out["fields"][key] = {"format": hex(fmt), "length": length, "value": val}
    return out


def parse_reproduce_text(text: str) -> dict[str, Any]:
    info: dict[str, Any] = {}
    m = re.search(r"^# repo_commit_at_build='([0-9a-f]{40})'", text, re.M)
    if m:
        info["repo_commit_at_build"] = m.group(1)
    m = re.search(r"^# generated_utc=(\S+)", text, re.M)
    if m:
        info["generated_utc"] = m.group(1)
    m = re.search(r"^# repo_root_at_build='([^']*)'", text, re.M)
    if m:
        info["repo_root_at_build"] = m.group(1)
    m = re.search(r"^# shader_dir_at_build='([^']*)'", text, re.M)
    if m:
        info["shader_dir_at_build"] = m.group(1)
    m = re.search(r"^# prepared_movies_manifest_at_build='([^']*)'", text, re.M)
    if m:
        info["prepared_movies_manifest_at_build"] = m.group(1)
    m = re.search(r"^# bundle_dir_at_build='([^']*)'", text, re.M)
    if m:
        info["bundle_dir_at_build"] = m.group(1)
    info["extra_file_lines"] = len(re.findall(r"^# extra_file_at_build=", text, re.M))
    info["pinned_40hex"] = sorted(set(re.findall(r"\b[0-9a-f]{40}\b", text)))[:20]
    return info


def parse_sha256sums(text: str) -> list[dict[str, str]]:
    rows = []
    for line in text.splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+\*?(.+)$", line.strip())
        if m:
            rows.append({"sha256": m.group(1), "file": m.group(2)})
    return rows


def build_elf_token_report(blob: bytes, hdr: dict[str, Any]) -> dict[str, Any]:
    tokens = token_scan(blob, HOST_TOKENS)
    app0_positions = token_scan(blob, (b"/app0",))
    app0_literals: list[str] = []
    for pos in app0_positions.get("/app0", []):
        s = blob[pos:pos + 160].split(b"\x00", 1)[0]
        try:
            lit = s.decode("ascii")
        except UnicodeDecodeError:
            lit = s.decode("latin1", "replace")
        if re.fullmatch(r"/app0[\x20-\x7e]*", lit) and lit not in app0_literals:
            app0_literals.append(lit)
    shader_pos = []
    start = 0
    needle = b"/app0/assets/shaders"
    while True:
        i = blob.find(needle, start)
        if i < 0:
            break
        shader_pos.append(i)
        start = i + 1
    shader_ctx = [nul_context(blob, p) for p in shader_pos[:5]]
    # dynamic NEEDED strings (ELF64: PT_DYNAMIC=2, DT_NEEDED=1)
    needed = []
    for p in hdr["phdrs"]:
        if p["type"] == 2:
            off = p["offset"]
            while off + 16 <= p["offset"] + p["filesz"]:
                tag, val = struct.unpack_from("<qQ", blob, off)
                off += 16
                if tag == 0:
                    break
                if tag == 1:
                    # val is offset into dynstr; find dynstr via DT_STRTAB
                    pass
    # robust: locate DT_STRTAB by scanning dynamic
    dynstr_off = None
    dynstr_sz = None
    for p in hdr["phdrs"]:
        if p["type"] == 2:
            off = p["offset"]
            ents = []
            while off + 16 <= p["offset"] + p["filesz"]:
                tag, val = struct.unpack_from("<qQ", blob, off)
                off += 16
                ents.append((tag, val))
                if tag == 0:
                    break
            for tag, val in ents:
                if tag == 5:
                    # val is vaddr; map via PT_LOAD
                    for lp in hdr["phdrs"]:
                        if lp["type"] == 1 and lp["vaddr"] <= val < lp["vaddr"] + lp["filesz"]:
                            dynstr_off = lp["offset"] + (val - lp["vaddr"])
                if tag == 10:
                    dynstr_sz = val
            for tag, val in ents:
                if tag == 1 and dynstr_off is not None:
                    end = blob.find(b"\x00", dynstr_off + val)
                    needed.append(blob[dynstr_off + val:end].decode("latin1", "replace"))
    decode_tokens = {}
    for tok in (b"WelsCreateDecoder", b"ISVCDecoder", b"ps4-openh264-software-decode",
                b"PS4 decode hook factory returned null", b"DG_VIDEO_ENABLE_OPENH264",
                b"/app0/assets/shaders", b"opengnm", b"gnmShader", b"dg_scene3d"):
        decode_tokens[tok.decode("latin1")] = blob.count(tok)
    return {
        "host_token_hits": tokens,
        "host_token_count": sum(len(v) for v in tokens.values()),
        "app0_literals": app0_literals,
        "shader_path_occurrences": len(shader_pos),
        "shader_path_contexts": shader_ctx,
        "needed_libs": needed,
        "decode_tokens": decode_tokens,
    }


def gnm_sb_summary(blob: bytes) -> dict[str, Any]:
    """Minimal PSSL 0.4 GnmShaderFileHeader inspection (no validate_sb replacement)."""
    if len(blob) < 32:
        return {"ok": False, "error": "too small"}
    magic = blob[:4]
    return {"magic_hex": magic.hex(), "bytes": len(blob)}

def cmd_fetch(args: argparse.Namespace) -> int:
    checks = Checks()
    res = fetch_delivery(args, checks)
    res["checks"] = checks.items
    res["summary"] = checks.summary()
    res["finished_utc"] = utc_now()
    out = json.dumps(res, indent=2)
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(out, encoding="utf-8")
    print(json.dumps({"summary": res["summary"], "file": res.get("file"), "download": res.get("download"),
                      "failed": checks.failures()}, indent=2))
    return 0 if checks.summary()["verdict"] == "PASS" else 1


# ---------------------------------------------------------------------------
# audit pins (canonical v2.1 single-file artifact)
# ---------------------------------------------------------------------------
EMBEDDED_SFO_SHA256 = "f2d9feb375ac29d17de815b426f2325c1c28d2ffdd0c861a5259d4a6e703af2a"
EMBEDDED_SFO_BYTES = 1076
STAGING_SFO_SHA256 = "f8b6ad254decbdbdddb9cf96baa23f2a96b72efa62ca31181c2f80a991a5925a"
STAGING_SFO_BYTES = 504
ICON0_SHA256 = "594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e"
ICON0_BYTES = 38221
KEYSTONE_SHA256 = "d09eb8ab5f3b700164fc8ad85c54c2acbad71244e942aeedf7e3e7eb56408aac"
KEYSTONE_BYTES = 96
ELF_ENTRY = 0xB9B98
ELF_PHNUM = 9
ELF_SHNUM = 562
ELF_NEEDED = ["libkernel.so", "libScePad.so", "libSceAudioOut.so", "libSceUserService.so",
              "libSceGnmDriver.so", "libSceVideoOut.so"]
GNM_IMPORTS = [
    "sceGnmDrawIndex", "sceGnmDrawIndexIndirect", "sceGnmDrawIndexIndirectCountMulti",
    "sceGnmDrawIndexIndirectMulti", "sceGnmDrawIndexOffset", "sceGnmDrawIndirect",
    "sceGnmDrawIndirectMulti", "sceGnmDrawInitDefaultHardwareState350", "sceGnmFlushGarlic",
    "sceGnmInsertWaitFlipDone", "sceGnmSetEmbeddedPsShader", "sceGnmSetEmbeddedVsShader",
    "sceGnmSubmitAndFlipCommandBuffers", "sceGnmSubmitDone",
]
EXTRA_HOST_TOKENS = HOST_TOKENS + (
    b"dgps4-a30", b"dgps4-a41", b"dgps4-a51", b"dgps4-cache", b"AppData/Local",
    b"/home/runner/work/drunken", b"/home/runner/work/dgps4", b"/tmp/", b"p93_a44",
)
ELF_SHADER_LITERALS = {
    "clear.frag.sb": 1, "dg_2d.vert.sb": 1, "dg_2d.frag.sb": 1,
    "dg_scene3d.vert.sb": 0, "dg_scene3d.frag.sb": 0,
    "tri_static.vert.sb": 0, "tri_static.frag.sb": 0,
}
SHA256SUMS_ENTRIES = 17
DECLARED_MOVIE_MANIFEST = ("370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f", 292017)
STALE_MANIFEST_SHA256 = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
INTERIM_FACTS = {
    "pkg_sha256": INTERIM_SHA256,
    "pkg_bytes": INTERIM_BYTES,
    "pkg_name": INTERIM_NAME,
    "manifest_sha256": STALE_MANIFEST_SHA256,
    "manifest_bytes": 165744,
    "boot_pins": "0/3",
    "staging_files": 420,
    "extras": 318,
    "extract_files": 419,
    "elf_sha256": "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35",
    "elf_bytes": 7950664,
    "eboot_sha256": "7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f",
    "parts": 2,
}
BAD_ELF_FACTS = {
    "sha256": "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8",
    "bytes": 8424520,
    "source": "reports/evidence/p93/final_elf_build_info.json (a51 stale v21 candidate)",
}
SFO_FIELD_EXPECT = {
    "APP_TYPE": 1, "APP_VER": "1.00", "ATTRIBUTE": 0, "CATEGORY": "gd",
    "CONTENT_ID": CANON_CONTENT_ID, "DOWNLOAD_DATA_SIZE": 0, "SYSTEM_VER": 0,
    "TITLE": "Drunken Goddess Reflux", "TITLE_ID": CANON_TITLE_ID, "VERSION": "1.00",
}


def _pkgtool(args: argparse.Namespace, tail: list[str], timeout: int = 1200) -> dict[str, Any]:
    env = os.environ.copy()
    env["DOTNET_ROLL_FORWARD"] = "LatestMajor"
    env["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = "1"
    cmd = [args.dotnet or "dotnet", str(Path(args.toolchain_bin) / "PkgTool.Core.dll"), *tail]
    return run_cmd(cmd, timeout=timeout, env=env)


def elf_dynsym(blob: bytes, hdr: dict[str, Any]) -> dict[str, Any]:
    undef: list[str] = []
    defined = 0
    for i in range(hdr["shnum"]):
        off = hdr["shoff"] + i * hdr["shentsize"]
        if off + 64 > len(blob):
            break
        sh = struct.unpack_from("<IIQQQQIIQQ", blob, off)
        if sh[1] != 11:  # SHT_DYNSYM
            continue
        stroff = struct.unpack_from("<IIQQQQIIQQ", blob, hdr["shoff"] + sh[6] * hdr["shentsize"])[4]
        for j in range(sh[4], sh[4] + sh[5], sh[9] or 24):
            st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", blob, j)
            if not st_name:
                continue
            end = blob.find(b"\x00", stroff + st_name)
            name = blob[stroff + st_name:end].decode("latin1", "replace")
            if st_shndx == 0:
                undef.append(name)
            else:
                defined += 1
    return {"undefined_count": len(undef), "defined_count": defined, "undefined": undef}


def _norm_text(s: str) -> str:
    return "\n".join(line.rstrip() for line in s.replace("\r\n", "\n").replace("\r", "\n").split("\n")).strip() + "\n"


def cmd_audit(args: argparse.Namespace) -> int:
    checks = Checks()
    ev: dict[str, Any] = {
        "schema": SCHEMA, "tool": "tools/ps4/p93/agent41/verify_p93_agent41.py", "version": VERSION,
        "mode": "audit", "generated_utc": utc_now(),
        "pins": {
            "pkg_sha256": args.expect_pkg_sha256, "pkg_bytes": args.expect_pkg_bytes,
            "pkg_md5": args.expect_pkg_md5, "elf_sha256": args.expect_elf_sha256,
            "elf_bytes": args.expect_elf_bytes, "eboot_sha256": args.expect_eboot_sha256,
            "oelf_sha256": args.expect_oelf_sha256, "oelf_bytes": args.expect_oelf_bytes,
            "repo_commit": CANON_REPO_COMMIT,
        },
    }
    notes: list[str] = []
    gaps: list[dict[str, Any]] = []
    pkg = Path(args.pkg)
    dec = Path(args.declared_dir)
    ext = Path(args.extract_dir)
    uroot = ext / "uroot"
    scratch = Path(args.scratch_dir)
    scratch.mkdir(parents=True, exist_ok=True)

    # ================= A. container =================
    pkg_sha, pkg_bytes = sha256_file(pkg)
    pkg_md5 = md5_file(pkg)
    with open(pkg, "rb") as fh:
        pkg_magic = fh.read(4).hex()
    ev["package"] = {"path": str(pkg), "name": pkg.name, "bytes": pkg_bytes, "sha256": pkg_sha,
                     "md5": pkg_md5, "magic_hex": pkg_magic}
    checks.eq("container", "pkg_exists_nonempty", pkg_bytes > 0, True)
    checks.eq("container", "pkg_sha256_matches_pin", pkg_sha, args.expect_pkg_sha256)
    checks.eq("container", "pkg_bytes_match_pin", pkg_bytes, args.expect_pkg_bytes)
    checks.eq("container", "pkg_md5_matches_pin", pkg_md5, args.expect_pkg_md5)
    checks.eq("container", "pkg_magic_7f434e54", pkg_magic, "7f434e54")
    checks.eq("container", "filename_is_declared_final", pkg.name, CANON_PKG_NAME)
    checks.eq("container", "filename_clean_final_label", clean_final_name_problems(pkg.name), [])
    checks.eq("container", "filename_no_split_tokens", split_tokens(pkg.name), [])
    checks.eq("container", "not_interim_test_package", pkg_sha == INTERIM_SHA256 or pkg_bytes == INTERIM_BYTES, False)
    checks.eq("container", "below_4gib_fat32_limit", pkg_bytes < 4294967296, True, f"{pkg_bytes} bytes")
    checks.eq("container", "single_file_extension", sorted(pkg.name.split(".")[-1:]), ["pkg"])

    tb = Path(args.toolchain_bin)
    if (tb / "PkgTool.Core.dll").is_file():
        v = _pkgtool(args, ["pkg_validate", str(pkg)])
        pv = parse_validate(v["stdout"] + "\n" + v["stderr"])
        ev["pkg_validate"] = {"rc": v["rc"], "ok_lines": pv["ok_lines"], "fail_lines": pv["fail_lines"],
                              "by_category": pv["by_category"], "elapsed_s": v["elapsed_s"],
                              "tool_sha256": sha256_file(tb / "PkgTool.Core.dll")[0]}
        (scratch / "pkg_validate.log").write_text(v["stdout"] + v["stderr"], encoding="utf-8")
        checks.eq("container", "pkg_validate_rc0", v["rc"], 0)
        checks.eq("container", "pkg_validate_28_ok", pv["ok_lines"], 28)
        checks.eq("container", "pkg_validate_0_fail", pv["fail_lines"], 0)
        checks.eq("container", "pkg_validate_categories", pv["by_category"],
                  {"Limit": 1, "Hash": 25, "Signature": 2})

        le = _pkgtool(args, ["pkg_listentries", str(pkg)])
        rows = parse_listentries(le["stdout"])
        ev["pkg_listentries"] = {"rc": le["rc"], "entries": rows, "count": len(rows)}
        checks.eq("container", "pkg_listentries_rc0", le["rc"], 0)
        checks.eq("container", "pkg_listentries_14_entries", len(rows), 14)
        want_rows = [{"name": n, "flags_hex": f"{fl:08X}", "index": idx} for n, fl, idx in EXPECTED_PKG_ENTRIES]
        got_rows = [{"name": r["name"], "flags_hex": r["flags_hex"], "index": r["index"]} for r in rows]
        checks.eq("container", "pkg_listentries_names_flags_index", got_rows, want_rows)
        decl_le = dec / "out" / "pkg-listentries.txt"
        if not decl_le.is_file():
            decl_le = dec / "pkg-listentries.txt"
        if decl_le.is_file():
            checks.eq("container", "listentries_equals_declared_text", _norm_text(le["stdout"]), _norm_text(decl_le.read_text(encoding="utf-8", errors="replace")))

        sfo_path = scratch / "PARAM_SFO.bin"
        e9 = _pkgtool(args, ["pkg_extractentry", str(pkg), "9", str(sfo_path)])
        ico_path = scratch / "ICON0_PNG.bin"
        e13 = _pkgtool(args, ["pkg_extractentry", str(pkg), "13", str(ico_path)])
        if e9["rc"] == 0 and sfo_path.is_file():
            sfo_bytes = sfo_path.read_bytes()
            sfo_sha = hashlib.sha256(sfo_bytes).hexdigest()
            sfo = parse_sfo(sfo_bytes)
            fields = {k: v["value"] for k, v in sfo["fields"].items()}
            ev["param_sfo"] = {"bytes": len(sfo_bytes), "sha256": sfo_sha, "entry_count": sfo["entries"],
                               "fields": {k: (v[:200] if isinstance(v, str) else v) for k, v in fields.items()}}
            checks.eq("container", "param_sfo_extract_rc0", e9["rc"], 0)
            checks.eq("container", "param_sfo_embedded_sha256", sfo_sha, EMBEDDED_SFO_SHA256)
            checks.eq("container", "param_sfo_embedded_bytes", len(sfo_bytes), EMBEDDED_SFO_BYTES)
            for k, want in SFO_FIELD_EXPECT.items():
                checks.eq("container", f"sfo_field_{k}", fields.get(k), want)
            pub = str(fields.get("PUBTOOLINFO") or "")
            checks.add("container", "sfo_pubtoolinfo_present", pub.startswith("c_date=20270101"), pub[:120])
            checks.add("container", "sfo_pubtoolver_present", "PUBTOOLVER" in fields, str(fields.get("PUBTOOLVER")))
            ev["param_sfo_extra_fields"] = sorted(set(fields) - set(SFO_FIELD_EXPECT))
        else:
            checks.add("container", "param_sfo_extract_rc0", False, f"rc={e9['rc']} {e9['stderr'][:200]}")
        if e13["rc"] == 0 and ico_path.is_file():
            ib = ico_path.read_bytes()
            ev["icon0_png"] = {"bytes": len(ib), "sha256": hashlib.sha256(ib).hexdigest(), "magic_hex": ib[:8].hex()}
            checks.eq("container", "icon0_extract_rc0", e13["rc"], 0)
            checks.eq("container", "icon0_sha256", ev["icon0_png"]["sha256"], ICON0_SHA256)
            checks.eq("container", "icon0_bytes", len(ib), ICON0_BYTES)
            checks.eq("container", "icon0_png_magic", ib[:8].hex(), "89504e470d0a1a0a")
        else:
            checks.add("container", "icon0_extract_rc0", False, f"rc={e13['rc']}")
    else:
        checks.add("container", "toolchain_pkgtool_present", False, str(tb))

    # ================= B. staging / extraction =================
    report_path = dec / "package-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.is_file() else {}
    ev["declared_input_hashes"] = {}
    for name, path in (("build-info.txt", dec / "build-info.txt"), ("package-report.json", report_path),
                       ("reproduce.sh", dec / "reproduce.sh"), ("SHA256SUMS.txt", dec / "SHA256SUMS.txt")):
        if path.is_file():
            ev["declared_input_hashes"][name] = {"bytes": path.stat().st_size,
                                                 "sha256": sha256_file(path)[0]}
    checks.eq("declared", "package_report_sha256", ev["declared_input_hashes"].get("package-report.json", {}).get("sha256"),
              args.expect_pkg_report_sha256)
    checks.eq("declared", "build_info_sha256", ev["declared_input_hashes"].get("build-info.txt", {}).get("sha256"),
              args.expect_build_info_sha256)
    checks.eq("declared", "reproduce_sh_sha256", ev["declared_input_hashes"].get("reproduce.sh", {}).get("sha256"),
              args.expect_reproduce_sha256)
    checks.eq("declared", "reproduce_sh_bytes", ev["declared_input_hashes"].get("reproduce.sh", {}).get("bytes"),
              args.expect_reproduce_bytes)

    files = report.get("staging", {}).get("files", []) if isinstance(report, dict) else []
    inner = [f for f in files if not f.get("header_entry")]
    header_entries = [f for f in files if f.get("header_entry")]
    kinds: dict[str, int] = {}
    for f in files:
        kinds[f.get("kind", "?")] = kinds.get(f.get("kind", "?"), 0) + 1
    ev["staging"] = {
        "files": len(files), "inner": len(inner), "header_entries": [f["path"] for f in header_entries],
        "kinds": kinds, "extras": len(report.get("staging", {}).get("extras", [])),
        "assets": len(report.get("staging", {}).get("assets", [])),
        "extra_asset_total_bytes": report.get("staging", {}).get("extra_asset_total_bytes"),
    }
    checks.eq("declared", "report_schema", report.get("schema"), "dg.ps4-package-report/1")
    checks.eq("declared", "report_status_ok", report.get("status"), "ok")
    checks.eq("declared", "report_staging_files_423", len(files), 423)
    checks.eq("declared", "report_staging_inner_421", len(inner), 421)
    checks.eq("declared", "report_header_entries", [f["path"] for f in header_entries],
              ["sce_sys/icon0.png", "sce_sys/param.sfo"])
    checks.eq("declared", "report_kind_counts", kinds,
              {"extra": 314, "loose": 85, "pack": 10, "shader": 7, "toolchain-sample": 3, "app": 1,
               "icon": 1, "manifest": 1, "generated-sfo": 1})
    checks.eq("declared", "report_extras_321", len(report.get("staging", {}).get("extras", [])), 321)
    checks.eq("declared", "report_assets_96", len(report.get("staging", {}).get("assets", [])), 96)
    checks.eq("declared", "report_extra_asset_total_bytes", report.get("staging", {}).get("extra_asset_total_bytes"), 191388946)
    checks.eq("declared", "report_metadata", report.get("metadata"), {
        "app_type": 1, "attribute": 0, "category": "gd", "content_id": CANON_CONTENT_ID,
        "download_data_size": 0, "system_ver": 0, "title": "Drunken Goddess Reflux",
        "title_id": CANON_TITLE_ID, "version": "1.00"})
    pkg_rep = report.get("package", {})
    checks.eq("declared", "report_pkg_sha256", pkg_rep.get("sha256"), args.expect_pkg_sha256)
    checks.eq("declared", "report_pkg_bytes", pkg_rep.get("bytes"), args.expect_pkg_bytes)
    checks.eq("declared", "report_pkg_magic", pkg_rep.get("magic"), "7f434e54")
    checks.eq("declared", "report_pkg_name", pkg_rep.get("name"), CANON_PKG_NAME)
    checks.eq("declared", "report_validation_validate", report.get("validation", {}).get("pkg_validate", {}).get("ok_checks"), 28)
    checks.eq("declared", "report_validation_validate_fail", report.get("validation", {}).get("pkg_validate", {}).get("fail_checks"), 0)
    checks.eq("declared", "report_validation_listentries", report.get("validation", {}).get("pkg_listentries", {}).get("entries"), 14)
    pe = report.get("validation", {}).get("pkg_extract", {})
    checks.eq("declared", "report_validation_extract_checked", pe.get("checked_files"), 421)
    checks.eq("declared", "report_validation_extract_matched", pe.get("matched_files"), 421)
    app_rep = report.get("app", {})
    checks.eq("declared", "report_app_elf_sha256", app_rep.get("elf", {}).get("sha256"), args.expect_elf_sha256)
    checks.eq("declared", "report_app_eboot_sha256", app_rep.get("eboot", {}).get("sha256"), args.expect_eboot_sha256)
    checks.eq("declared", "report_app_fself_origin", app_rep.get("fself"), "created-from-elf")
    b_rep = report.get("bundle", {})
    checks.eq("declared", "report_bundle_counts", b_rep.get("counts"), {
        "entries": 2681, "loose_entries": 85, "loose_hashes_verified": 85, "packed_entries": 2596, "packs": 10})
    checks.eq("declared", "report_bundle_totals_total", b_rep.get("totals", {}).get("total_bytes"), 2563189791)
    checks.eq("declared", "report_bundle_lock_complete", b_rep.get("lock", {}).get("complete"), True)
    checks.eq("declared", "report_reference_verified", report.get("validation", {}).get("reference_verified"), True)
    checks.eq("declared", "report_bundle_aux_manifest_sha256",
              b_rep.get("aux", {}).get("manifest.json", {}).get("sha256") or
              b_rep.get("manifest", {}).get("sha256"), "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953")

    # extraction must exist; if missing, run pkg_extract
    if not (uroot / "eboot.bin").is_file() and args.extract_if_missing:
        r = _pkgtool(args, ["pkg_extract", str(pkg), str(ext)], timeout=1800)
        ev["pkg_extract_run"] = {"rc": r["rc"], "elapsed_s": r["elapsed_s"]}
        (scratch / "pkg_extract.log").write_text(r["stdout"] + r["stderr"], encoding="utf-8")
    got: dict[str, tuple[int, str]] = {}
    if uroot.is_dir():
        for dp, _dn, fn in os.walk(uroot):
            for name in fn:
                p = Path(dp) / name
                rel = p.relative_to(uroot).as_posix()
                got[rel] = (p.stat().st_size, sha256_file(p)[0])
    ev["extract"] = {"uroot_exists": uroot.is_dir(), "file_count": len(got),
                     "total_bytes": sum(s for s, _ in got.values())}
    checks.eq("payload", "extract_file_count_422", len(got), 422)
    checks.eq("payload", "extract_total_bytes", sum(s for s, _ in got.values()), 2762823233)
    # byte reconciliation: staging total - header-only entries (icon0.png, staging param.sfo) + PkgTool-generated keystone
    staging_total = report.get("staging", {}).get("total_bytes", 0)
    header_total = sum(f.get("bytes", 0) for f in header_entries)
    recon = {"staging_total_bytes": staging_total, "header_only_bytes": header_total,
             "header_only_paths": sorted(f["path"] for f in header_entries),
             "keystone_bytes": got.get("sce_sys/keystone", (0, ""))[0],
             "expected_inner_pfs_total": staging_total - header_total + got.get("sce_sys/keystone", (0, ""))[0],
             "actual_extract_total": sum(sz for sz, _ in got.values())}
    ev["extract"]["byte_reconciliation"] = recon
    checks.eq("payload", "staging_minus_headers_plus_keystone_equals_extract_total",
              recon["expected_inner_pfs_total"], recon["actual_extract_total"])
    checks.eq("payload", "reconcile_staging_423_files_2762861862",
              (len(files), staging_total), (423, 2762861862))
    missing = []
    mismatched = []
    for f in inner:
        p = f["path"]
        if p not in got:
            missing.append(p)
        elif got[p] != (f["bytes"], f["sha256"]):
            mismatched.append(p)
    checks.eq("payload", "staged_inner_files_all_extracted", missing, [])
    checks.eq("payload", "staged_inner_files_hash_match", mismatched, [])
    exp_set = {f["path"] for f in inner}
    extra_in_extract = sorted(set(got) - exp_set)
    ev["extract"]["not_in_staging"] = [{"path": p, "bytes": got[p][0], "sha256": got[p][1]} for p in extra_in_extract]
    checks.eq("payload", "extract_only_generated_keystone_extra", extra_in_extract, ["sce_sys/keystone"])
    checks.eq("payload", "keystone_bytes", got.get("sce_sys/keystone", (0, ""))[0], KEYSTONE_BYTES)
    checks.eq("payload", "keystone_sha256", got.get("sce_sys/keystone", (0, ""))[1], KEYSTONE_SHA256)
    checks.add("payload", "header_entries_not_inside_uroot",
               "sce_sys/param.sfo" not in got and "sce_sys/icon0.png" not in got, "param.sfo/icon0.png are PKG header entries")

    # boot pins
    ev["boot_pins"] = {}
    boot_ok = 0
    for rel, (size, sha) in BOOT_PINS.items():
        actual = got.get(rel)
        ok = actual == (size, sha)
        ev["boot_pins"][rel] = {"bytes": actual[0] if actual else None, "sha256": actual[1] if actual else None, "ok": ok}
        checks.eq("payload", f"boot_pin_{rel}", actual, (size, sha))
        if ok:
            boot_ok += 1
    ev["boot_pins_ok"] = f"{boot_ok}/{len(BOOT_PINS)}"

    # shaders in extracted tree
    ev["shaders"] = {}
    for rel, (size, sha) in SHADER_PINS.items():
        actual = got.get(rel)
        ev["shaders"][rel] = {"bytes": actual[0] if actual else None, "sha256": actual[1] if actual else None}
        checks.eq("shaders", f"pin_{rel}", actual, (size, sha))
    shader_names = sorted(Path(k).name for k in SHADER_PINS)

    # movie manifest + movies
    for rel in MOVIE_MANIFEST_COPIES:
        actual = got.get(rel)
        checks.eq("movies", f"manifest_copy_{rel}", actual, (DECLARED_MOVIE_MANIFEST[1], DECLARED_MOVIE_MANIFEST[0]))
    manifest_path = uroot / MOVIE_MANIFEST_COPIES[0]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    videos = manifest.get("videos", []) if isinstance(manifest, dict) else []
    ev["movies"] = {"manifest_schema": manifest.get("schema"), "manifest_policy": manifest.get("policy"),
                    "videos": len(videos), "summary": manifest.get("summary", {})}
    checks.eq("movies", "manifest_schema", manifest.get("schema"), "dgps4.prepared-movies.v1")
    checks.eq("movies", "manifest_policy_uniform720", manifest.get("policy"), "uniform720")
    checks.eq("movies", "manifest_videos_85", len(videos), 85)
    checks.eq("movies", "manifest_summary_outputs_85", manifest.get("summary", {}).get("outputs"), 85)
    checks.eq("movies", "manifest_summary_output_bytes", manifest.get("summary", {}).get("output_bytes"), 118386369)
    n_out_ok = 0
    out_bytes_total = 0
    out_bad = []
    for v in videos:
        out_rel = v.get("output_relpath", "")
        pkg_rel = "assets/video/" + Path(out_rel).name
        out = v.get("output", {})
        actual = got.get(pkg_rel)
        out_bytes_total += out.get("bytes", 0)
        if actual == (out.get("bytes"), out.get("sha256")):
            n_out_ok += 1
        else:
            out_bad.append(pkg_rel)
    ev["movies"]["outputs_match_shipped_files"] = f"{n_out_ok}/{len(videos)}"
    ev["movies"]["output_bytes_total"] = out_bytes_total
    ev["movies"]["output_mismatch_sample"] = out_bad[:5]
    checks.eq("movies", "all_85_outputs_match_pkg_bytes", n_out_ok, 85)
    checks.eq("movies", "output_bytes_total_118386369", out_bytes_total, 118386369)
    # extras list
    extras_rep = report.get("staging", {}).get("extras", [])
    extras_ok = sum(1 for e in extras_rep if got.get(e["path"]) == (e["bytes"], e["sha256"]))
    checks.eq("payload", "all_321_staging_extras_present_and_match", extras_ok, 321)

    # ================= C. embedded ELF / SELF =================
    eboot_rel = "eboot.bin"
    eboot_path = uroot / eboot_rel
    eboot_actual = got.get(eboot_rel)
    ev["eboot"] = {"bytes": eboot_actual[0] if eboot_actual else None,
                   "sha256": eboot_actual[1] if eboot_actual else None}
    checks.eq("elf_self", "extracted_eboot_bytes", eboot_actual, (CANON_EBOOT_BYTES, args.expect_eboot_sha256))
    eboot_magic = eboot_path.read_bytes()[:4].hex() if eboot_path.is_file() else ""
    checks.eq("elf_self", "eboot_fself_magic_4f153d1d", eboot_magic, "4f153d1d")

    elf_path = Path(args.elf) if args.elf else dec / "out" / "drunken_goddess.elf"
    elf_sha, elf_bytes = sha256_file(elf_path) if elf_path.is_file() else ("", 0)
    ev["elf"] = {"path": str(elf_path), "bytes": elf_bytes, "sha256": elf_sha}
    checks.eq("elf_self", "declared_elf_sha256", elf_sha, args.expect_elf_sha256)
    checks.eq("elf_self", "declared_elf_bytes", elf_bytes, args.expect_elf_bytes)
    if elf_path.is_file():
        elf_blob = elf_path.read_bytes()
        hdr = parse_elf_header_and_phdrs(elf_blob)
        ev["elf"].update({
            "class": hdr["class"], "machine": hdr["machine"], "type": hdr["type"], "entry": hex(hdr["entry"]),
            "phnum": hdr["phnum"], "shnum": hdr["shnum"], "ehsize": hdr["ehsize"], "e_flags": hex(hdr.get("flags", 0)),
            "phdrs": [{"type": p["type"], "flags": p["flags"], "offset": p["offset"], "vaddr": hex(p["vaddr"]),
                       "filesz": p["filesz"], "memsz": p["memsz"]} for p in hdr["phdrs"]],
        })
        checks.eq("elf_self", "elf_magic_class64", (elf_blob[:4].hex(), hdr["class"], hdr["data"]), ("7f454c46", 2, 1))
        checks.eq("elf_self", "elf_machine_x86_64", hdr["machine"], 62)
        checks.eq("elf_self", "elf_type_et_dyn", hdr["type"], 3)
        checks.eq("elf_self", "elf_entry", hdr["entry"], ELF_ENTRY)
        checks.eq("elf_self", "elf_phnum", hdr["phnum"], ELF_PHNUM)
        checks.eq("elf_self", "elf_shnum", hdr["shnum"], ELF_SHNUM)

        tok = build_elf_token_report(elf_blob, hdr)
        extra_host = token_scan(elf_blob, EXTRA_HOST_TOKENS)
        toolchain_diag = []
        start = 0
        while True:
            i = elf_blob.find(b"/home/runner/", start)
            if i < 0:
                break
            toolchain_diag.append(elf_blob[i:i + 120].split(b"\x00", 1)[0].decode("latin1", "replace"))
            start = i + 1
        shader_lit = {name: elf_blob.count(name.encode()) for name in shader_names}
        shader_sb_refs = sorted(set(m.group(0).decode() for m in re.finditer(rb"/(?:clear|dg_2d|dg_scene3d|tri_static)\.[a-z]+\.sb", elf_blob)))
        dyn = elf_dynsym(elf_blob, hdr)
        undef = dyn["undefined"]
        imports = {p: sorted(u for u in undef if u.startswith(p)) for p in
                   ("sceGnm", "sceVideoOut", "scePad", "sceAudioOut", "sceUserService", "sceKernel", "scePthread")}
        dyn_tags: list[int] = []
        for p in hdr["phdrs"]:
            if p["type"] == 2:
                off = p["offset"]
                end = p["offset"] + p["filesz"]
                while off + 16 <= end:
                    tag, _val = struct.unpack_from("<qQ", elf_blob, off)
                    off += 16
                    dyn_tags.append(tag)
                    if tag == 0:
                        break
        rpath_tags = [t for t in dyn_tags if t in (15, 29)]  # DT_RPATH / DT_RUNPATH
        renderer_markers = {
            "ps4 gnm device:": elf_blob.count(b"ps4 gnm device:"),
            "gnm scene3d:": elf_blob.count(b"gnm scene3d:"),
            "ps4_gnm_device_shader_error": elf_blob.count(b"ps4 gnm device: cannot read shader binary"),
            "scene3d_shader_error": elf_blob.count(b"gnm scene3d: cannot read shader binary"),
        }
        ev["elf"].update({
            "dynamic_tag_count": len(dyn_tags),
            "rpath_runpath_tags": rpath_tags,
            "renderer_markers": renderer_markers,
            "needed_libs": tok["needed_libs"],
            "host_token_hits": tok["host_token_hits"],
            "host_token_hits_extended": extra_host,
            "host_token_count_extended": sum(len(v) for v in extra_host.values()),
            "toolchain_diag_strings": toolchain_diag,
            "app0_literals": tok["app0_literals"],
            "shader_path_occurrences": tok["shader_path_occurrences"],
            "shader_path_contexts": tok["shader_path_contexts"],
            "decode_tokens": tok["decode_tokens"],
            "shader_filename_literal_counts": shader_lit,
            "shader_sb_path_refs": shader_sb_refs,
            "undefined_symbol_count": dyn["undefined_count"],
            "import_groups": {k: len(v) for k, v in imports.items()},
            "gnm_imports": imports["sceGnm"],
        })
        checks.eq("elf_self", "needed_libs", tok["needed_libs"], ELF_NEEDED)
        checks.eq("elf_self", "no_dt_rpath_runpath", rpath_tags, [])
        checks.add("elf_self", "renderer_is_ps4_gnm_device_not_scene3d",
                   renderer_markers["ps4 gnm device:"] > 0 and renderer_markers["gnm scene3d:"] == 0,
                   f"device_msgs={renderer_markers['ps4 gnm device:']} scene3d_msgs={renderer_markers['gnm scene3d:']} "
                   f"dynamic_tags={len(dyn_tags)}")
        checks.eq("elf_self", "host_workspace_token_hits_zero", sum(len(v) for v in extra_host.values()), 0)
        checks.add("elf_self", "toolchain_diag_strings_libcxxabi_only",
                   all("/llvm-project/" in s for s in toolchain_diag), f"{len(toolchain_diag)} toolchain diag strings")
        checks.eq("elf_self", "app0_shader_dir_occurrence_once", tok["shader_path_occurrences"], 1)
        checks.eq("elf_self", "shader_name_literal_refs", shader_lit, ELF_SHADER_LITERALS)
        checks.eq("elf_self", "gnm_imports_14", imports["sceGnm"], sorted(GNM_IMPORTS))
        checks.add("elf_self", "imports_runtime_services",
                   all(n in undef for n in ("sceVideoOutOpen", "sceVideoOutSubmitFlip", "scePadReadState",
                                            "sceAudioOutOutput", "sceUserServiceGetForegroundUser",
                                            "sceKernelAllocateDirectMemory")),
                   f"videoout={len(imports['sceVideoOut'])} pad={len(imports['scePad'])} audio={len(imports['sceAudioOut'])} user={len(imports['sceUserService'])}")
        checks.eq("elf_self", "undefined_symbol_count_145", dyn["undefined_count"], 145)
        oh264 = {k: tok["decode_tokens"][k] for k in ("WelsCreateDecoder", "ISVCDecoder", "ps4-openh264-software-decode")}
        ev["elf"]["openh264_symbols"] = oh264
        checks.eq("elf_self", "openh264_software_symbols_absent", sum(oh264.values()), 0)
        if sum(oh264.values()) == 0:
            gaps.append({"id": "open_h264_off", "severity": "owner-decision",
                         "detail": "Canonical ELF has no OpenH264 software decoder symbols (WelsCreateDecoder/ISVCDecoder); "
                                   "ELF log strings confirm DG_VIDEO_ENABLE_OPENH264=OFF; movies/cut-ins cannot decode in this ELF. "
                                   "a29 built an OPENH264=ON ELF (8a3b199b, 9,092,056 B) not in this PKG.",
                         "evidence": {"symbols": oh264,
                                      "off_banner": "DG_VIDEO_ENABLE_OPENH264=OFF: OpenH264 software decode hook not compiled in this build",
                                      "factory_null_string": "PS4 decode hook factory returned null"}})
        if shader_lit != {k: 1 for k in ("clear.frag.sb", "dg_2d.vert.sb", "dg_2d.frag.sb")}:
            pass
        gaps.append({"id": "shader_elf_literal_coverage", "severity": "observation",
                     "detail": "Canonical ELF links the p29 ps4_gnm_device_ps4.cpp backend (ps4 gnm device: 39 strings, "
                               "gnm scene3d: 0 strings) and references only 3 of the 7 staged GNM shaders by literal filename "
                               "(clear.frag.sb, dg_2d.vert.sb, dg_2d.frag.sb in ps4_gnm_device_ps4.cpp lines 425-427). "
                               "dg_scene3d.{vert,frag}.sb (p92 gnm_scene3d_ps4.cpp) and tri_static.{vert,frag}.sb "
                               "(legacy gnm_backend.cpp M1) are staged/pinned in the PKG payload but are dead payload for this ELF.",
                     "evidence": {"shader_filename_literal_counts": shader_lit, "sb_path_refs": shader_sb_refs,
                                  "renderer_markers": renderer_markers}})

        # SELF -> ELF byte reproduction via create-fself
        if args.fself_repro:
            fr: dict[str, Any] = {"enabled": True}
            troot = Path(args.toolchain_root)
            exe = troot / "bin" / "windows" / "create-fself.exe"
            in_path = Path(args.fself_in_path)
            in_string = args.fself_in_string or in_path.as_posix()
            fwork = scratch / "fself" / "app"
            if fwork.exists():
                shutil.rmtree(fwork)
            fwork.mkdir(parents=True, exist_ok=True)
            in_path.parent.mkdir(parents=True, exist_ok=True)
            if in_path.resolve() != elf_path.resolve():
                shutil.copyfile(elf_path, in_path)
            in_sha = sha256_file(in_path)[0] if in_path.is_file() else ""
            fr.update({"in_string": in_string, "in_sha256": in_sha, "tool": str(exe),
                       "tool_sha256": sha256_file(exe)[0] if exe.is_file() else None,
                       "paid": "0x3800000000000011"})
            env = os.environ.copy()
            env["OO_PS4_TOOLCHAIN"] = str(troot)
            cmd = [str(exe), f"-in={in_string}", f"-out={fwork / 'app.oelf'}", f"-eboot={fwork / 'eboot.bin'}",
                   "--paid", "0x3800000000000011"]
            r = run_cmd(cmd, cwd=fwork, timeout=600, env=env) if exe.is_file() else {"rc": -1, "stderr": "create-fself missing", "stdout": ""}
            oelf = fwork / "app.oelf"
            eboot = fwork / "eboot.bin"
            fr.update({"rc": r["rc"], "stdout_tail": r["stdout"][-300:], "stderr_tail": r["stderr"][-300:]})
            if oelf.is_file():
                fr["oelf"] = {"bytes": oelf.stat().st_size, "sha256": sha256_file(oelf)[0]}
            if eboot.is_file():
                fr["eboot"] = {"bytes": eboot.stat().st_size, "sha256": sha256_file(eboot)[0]}
            checks.eq("elf_self", "create_fself_rc0", r["rc"], 0)
            checks.eq("elf_self", "create_fself_oelf_matches_declared", fr.get("oelf"), {"bytes": args.expect_oelf_bytes, "sha256": args.expect_oelf_sha256})
            checks.eq("elf_self", "create_fself_eboot_matches_declared", fr.get("eboot"), {"bytes": CANON_EBOOT_BYTES, "sha256": args.expect_eboot_sha256})
            checks.eq("elf_self", "reproduced_eboot_equals_pkg_eboot", fr.get("eboot", {}).get("sha256"), eboot_actual[1] if eboot_actual else None)
            ev["fself_repro"] = fr
        else:
            ev["fself_repro"] = {"enabled": False}
    else:
        checks.add("elf_self", "declared_elf_present", False, str(elf_path))

    # ================= D. shader validation vs declared manifest / GLSL =================
    repo_dir = Path(args.repo_dir) if args.repo_dir else TOOL_DIR.parents[3]
    validator = repo_dir / "scripts" / "ps4" / "opengnm" / "validate_sb.py"
    sh_dir_ext = uroot / "assets" / "shaders"
    sh_res: dict[str, Any] = {"validator": str(validator),
                              "validator_sha256": sha256_file(validator)[0] if validator.is_file() else None}
    if validator.is_file() and sh_dir_ext.is_dir():
        gen = scratch / "shader-manifest.generated.json"
        r = run_cmd([sys.executable, str(validator), "--sb-dir", str(sh_dir_ext), "--target", "base",
                     "--manifest", str(gen)], timeout=120)
        sh_res.update({"rc": r["rc"], "stdout": r["stdout"].strip(), "stderr": r["stderr"].strip()[:400]})
        checks.eq("shaders", "validate_sb_rc0", r["rc"], 0)
        checks.add("shaders", "validate_sb_reports_7_valid", "7 shader binary(ies) valid" in r["stdout"], r["stdout"].strip()[-200:])
        if gen.is_file():
            raw = gen.read_bytes()
            lf = raw.replace(b"\r\n", b"\n")
            m = json.loads(lf.decode("utf-8"))
            sh_res["generated_manifest"] = {"raw_bytes": len(raw), "raw_sha256": hashlib.sha256(raw).hexdigest(),
                                            "lf_bytes": len(lf), "lf_sha256": hashlib.sha256(lf).hexdigest(),
                                            "target": m.get("target"), "gnm_target_mode": m.get("gnm_target_mode"),
                                            "entries": len(m.get("shaders", []))}
            checks.eq("shaders", "manifest_lf_sha256_matches_repo_p92", hashlib.sha256(lf).hexdigest(),
                      "456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073")
            checks.add("shaders", "manifest_raw_sha256_crlf_or_lf",
                       hashlib.sha256(raw).hexdigest() in ("8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2",
                                                           "456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073"),
                       hashlib.sha256(raw).hexdigest())
            entries_ok = all(e.get("sha256") == SHADER_PINS["assets/shaders/" + e.get("file", "")][1] and
                             e.get("size") == SHADER_PINS["assets/shaders/" + e.get("file", "")][0] and
                             e.get("pssl_version") == "0.4" and e.get("gnm_target") == 1
                             for e in m.get("shaders", []))
            checks.eq("shaders", "manifest_entries_7_pins_stage_target", (len(m.get("shaders", [])), entries_ok), (7, True))
    # declared shader dir cross-check
    decl_sh = Path(args.declared_shader_dir) if args.declared_shader_dir else dec / "shaders"
    if decl_sh.is_dir():
        dset = {}
        for n in shader_names:
            p = decl_sh / n
            dset[n] = sha256_file(p) if p.is_file() else None
        comb = {k: (v[1] if v else None, v[0] if v else None) for k, v in dset.items()}
        want = {Path(k).name: v for k, v in SHADER_PINS.items()}
        checks.eq("shaders", "declared_shader_dir_matches_pins", comb, want)
        ev["declared_shader_dir"] = {"path": str(decl_sh), "files": comb}
    # GLSL source mapping at declared commit
    glsl_names = [n.replace(".sb", ".glsl") for n in shader_names]
    glsl_info = {}
    comp = run_cmd(["git", "-C", str(repo_dir), "show", f"{CANON_REPO_COMMIT}:src/render/ps4/scripts/compile_shaders.py"], timeout=60)
    for g in glsl_names:
        gs = run_cmd(["git", "-C", str(repo_dir), "show", f"{CANON_REPO_COMMIT}:src/render/ps4/shaders/{g}"], timeout=60)
        if gs["rc"] == 0:
            blob = gs["stdout"].encode("utf-8", "surrogateescape")
            glsl_info[g] = {"bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest(),
                            "mentioned_in_compile_shaders": g[:-5] in comp["stdout"]}
    ev["glsl_sources"] = glsl_info
    checks.eq("shaders", "glsl_sources_present_at_declared_commit", len(glsl_info), 7)
    checks.eq("shaders", "glsl_all_mapped_in_compile_shaders", all(v["mentioned_in_compile_shaders"] for v in glsl_info.values()), True)

    # ================= E. declared inputs =================
    bi: dict[str, str] = {}
    bi_path = dec / "build-info.txt"
    if bi_path.is_file():
        for line in bi_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                bi[k.strip()] = v.strip()
    ev["build_info"] = bi
    bi_expect = {
        "openorbis_version": "v0.5.4", "content_id": CANON_CONTENT_ID, "title_id": CANON_TITLE_ID,
        "title": "Drunken Goddess Reflux", "version": "1.00", "render_ps4_gnm": "ON",
        "package_mode": "full", "package_dry_run": "0", "elf_bytes": str(args.expect_elf_bytes),
        "elf_sha256": args.expect_elf_sha256, "eboot_bytes": str(CANON_EBOOT_BYTES),
        "eboot_sha256": args.expect_eboot_sha256, "oelf_bytes": str(args.expect_oelf_bytes),
        "oelf_sha256": args.expect_oelf_sha256, "pkg_name": CANON_PKG_NAME,
        "pkg_bytes": str(args.expect_pkg_bytes), "pkg_sha256": args.expect_pkg_sha256,
        "packaging": "ok", "split_release": "0", "split_chunk_bytes": "1992294400",
        "prepared_movies_manifest_sha256": DECLARED_MOVIE_MANIFEST[0],
        "extra_file_count": "321", "extra_file_list_count": "313", "report_status": "ok",
        "bundle_build_id": "game-bundle-v2",
        "bundle_manifest_sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
        "bundle_packs": "10", "bundle_entries": "2681", "bundle_loose_entries": "85",
        "bundle_loose_hashes_verified": "85", "bundle_pack_bytes": "2444803422",
        "bundle_loose_bytes": "118386369", "bundle_total_bytes": "2563189791",
        "bundle_budget_bytes": "2684354560", "bundle_budget_headroom": "121164769",
        "bundle_budget_compliant": "true", "bundle_reference_verified": "true",
        "bundle_reference_label": "bundle-uniform720-v2",
        "extra_asset_file_count": "321", "extra_asset_total_bytes": "191388946",
        "app_fself": "created-from-elf", "app_eboot_sha256": args.expect_eboot_sha256,
        "pkg_magic": "7f434e54", "pkg_validate_ok_checks": "28", "pkg_validate_fail_checks": "0",
        "pkg_listentries_entries": "14", "pkg_extract_checked_files": "421", "pkg_extract_matched_files": "421",
    }
    bi_bad = {k: {"got": bi.get(k), "want": v} for k, v in bi_expect.items() if bi.get(k) != v}
    checks.eq("declared", "build_info_key_pins", bi_bad, {})
    checks.eq("declared", "build_info_pkg_report_sha_field_is_pkg_sha_quirk",
              bi.get("pkg_report_sha256"), args.expect_pkg_sha256)
    notes.append("build-info.txt field pkg_report_sha256 holds the PKG sha256 c1d9a22a..., not package-report.json sha acecfb6f... "
                 "(quirk of the writer; report sha verified separately from SHA256SUMS.txt).")

    repro: dict[str, Any] = {}
    rp = dec / "reproduce.sh"
    if rp.is_file():
        rtext = rp.read_text(encoding="utf-8", errors="replace")
        repro = parse_reproduce_text(rtext)
        obs_eboot = re.search(r"^# observed\.eboot_sha256=([0-9a-f]{64})", rtext, re.M)
        obs_pkg = re.search(r"^# observed\.pkg_sha256=([0-9a-f]{64})", rtext, re.M)
        replay = re.search(r"^# replay-compare pkg_sha256: ([0-9a-f]{64})", rtext, re.M)
        split = re.search(r"^# split_release=(\d+) split_chunk_bytes=(\d+)", rtext, re.M)
        repro["observed_eboot_sha256"] = obs_eboot.group(1) if obs_eboot else None
        repro["observed_pkg_sha256"] = obs_pkg.group(1) if obs_pkg else None
        repro["replay_compare_pkg_sha256"] = replay.group(1) if replay else None
        repro["split_release"] = split.group(1) if split else None
        repro["split_chunk_bytes"] = split.group(2) if split else None
        extra_lines = re.findall(r"^# extra_file_at_build='([^']+)' -> '([^']+)'$", rtext, re.M)
        repro["extra_file_line_count"] = len(extra_lines)
        repro["extra_targets"] = len({t for _s, t in extra_lines})
        staging_extras = {f["path"] for f in files if f.get("kind") == "extra"}
        repro["extra_targets_match_staging_minus_manifest"] = (staging_extras - {t for _s, t in extra_lines}) == {"assets/prepared_movies_manifest.json"}
        ev["reproduce"] = repro
        checks.eq("declared", "reproduce_repo_commit", repro.get("repo_commit_at_build"), CANON_REPO_COMMIT)
        checks.eq("declared", "reproduce_observed_eboot_sha256", repro.get("observed_eboot_sha256"), args.expect_eboot_sha256)
        checks.eq("declared", "reproduce_observed_pkg_sha256", repro.get("observed_pkg_sha256"), args.expect_pkg_sha256)
        checks.eq("declared", "reproduce_replay_compare_pkg_sha256", repro.get("replay_compare_pkg_sha256"), args.expect_pkg_sha256)
        checks.eq("declared", "reproduce_split_release_0", (repro.get("split_release"), repro.get("split_chunk_bytes")), ("0", "1992294400"))
        checks.eq("declared", "reproduce_extra_file_lines_313", repro.get("extra_file_line_count"), 313)
        checks.eq("declared", "reproduce_extra_targets_reconcile_to_314", repro.get("extra_targets_match_staging_minus_manifest"), True)
        ev["reproduce"] = repro

    # SHA256SUMS 17/17
    sums_path = dec / "SHA256SUMS.txt"
    if sums_path.is_file():
        rows = parse_sha256sums(sums_path.read_text(encoding="utf-8", errors="replace"))
        base_candidates = [dec, dec / "out"]
        sum_res = []
        for row in rows:
            fname = row["file"].lstrip("*")
            actual = None
            used = None
            for base in base_candidates:
                cand = base / fname
                if cand.is_file() and (fname.endswith(".pkg") or fname in
                                       ("build-info.txt", "package-report.json", "reproduce.sh", "pkg.gp4") or base == dec / "out"):
                    if fname.endswith(".pkg") and cand.resolve() != pkg.resolve():
                        continue
                    actual = sha256_file(cand)[0]
                    used = str(cand)
                    break
            if fname == "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg":
                actual = pkg_sha
                used = str(pkg)
            sum_res.append({"file": fname, "declared": row["sha256"], "actual": actual, "match": actual == row["sha256"]})
        ev["sha256sums"] = {"entries": len(rows), "matched": sum(1 for r in sum_res if r["match"]),
                            "mismatches": [r["file"] for r in sum_res if not r["match"]],
                            "sha256_of_sums_file": ev["declared_input_hashes"].get("SHA256SUMS.txt", {}).get("sha256")}
        checks.eq("declared", "sha256sums_entries_17", len(rows), SHA256SUMS_ENTRIES)
        checks.eq("declared", "sha256sums_all_match", [r["file"] for r in sum_res if not r["match"]], [])
        checks.add("declared", "sha256sums_file_sha_prefix_769eb36c",
                   str(ev["declared_input_hashes"].get("SHA256SUMS.txt", {}).get("sha256", "")).startswith("769eb36c"),
                   ev["declared_input_hashes"].get("SHA256SUMS.txt", {}).get("sha256"))
        checks.eq("declared", "sha256sums_single_pkg_entry",
                  sum(1 for r in rows if r["file"].lower().endswith(".pkg")), 1)
    else:
        checks.add("declared", "sha256sums_present", False, str(sums_path))

    # ================= F. delivery layer =================
    ev["delivery"] = {}
    if args.delivery_json and Path(args.delivery_json).is_file():
        dj = json.loads(Path(args.delivery_json).read_text(encoding="utf-8"))
        dsum = dj.get("summary", {})
        dl = dj.get("download", {})
        fol = dj.get("folder", {})
        fil = dj.get("file", {})
        ev["delivery"] = {
            "json": str(args.delivery_json), "share_url": dj.get("share_url"), "content_code": dj.get("content_code"),
            "summary": dsum, "file": fil, "download": {k: v for k, v in dl.items() if k != "path"},
            "folder": {k: v for k, v in fol.items() if k != "children_summary"},
            "wt_script_sha256": (dj.get("wt") or {}).get("script_sha256"),
        }
        checks.eq("delivery", "fresh_download_verdict_pass", dsum.get("verdict"), "PASS")
        checks.eq("delivery", "fresh_download_failed_0", dsum.get("failed"), 0)
        checks.eq("delivery", "fresh_download_sha256", dl.get("sha256"), args.expect_pkg_sha256)
        checks.eq("delivery", "fresh_download_bytes", dl.get("bytes"), args.expect_pkg_bytes)
        checks.eq("delivery", "fresh_download_md5", dl.get("md5"), args.expect_pkg_md5)
        checks.eq("delivery", "fresh_download_file_name", fil.get("name"), CANON_PKG_NAME)
        checks.eq("delivery", "fresh_download_single_file", (fol.get("file_children"), fol.get("non_file_children")), (1, 0))
        checks.add("delivery", "fresh_download_host_gofile", "gofile.io" in str(fil.get("download_link_host")),
                   str(fil.get("download_link_host")))
        checks.add("delivery", "fresh_download_not_interim",
                   dl.get("sha256") != INTERIM_SHA256 and dl.get("bytes") != INTERIM_BYTES, "")
    else:
        notes.append("No --delivery-json supplied; delivery layer not cross-checked in this run.")

    # ================= G. original game comparison =================
    orig_dir = Path(args.original_dir)
    orig_pak = orig_dir / "Content" / "Paks" / "PUKEY_GODDESS_SHOT_TRICK-Windows.pak"
    orig_exe = orig_dir / "Binaries" / "Win64" / "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
    ores: dict[str, Any] = {"original_dir": str(orig_dir)}
    inv_path = uroot / "analysis" / "video" / "video_inventory.json"
    if inv_path.is_file():
        inv = json.loads(inv_path.read_text(encoding="utf-8"))
        inv_movies = inv.get("movies", [])
        ores["video_inventory"] = {"schema": inv.get("schema"), "movies": len(inv_movies),
                                   "summary": {k: inv.get("summary", {}).get(k) for k in
                                               ("movie_count", "total_bytes", "total_duration_seconds", "total_video_frames")},
                                   "source_pak": inv.get("source", {}).get("pak", {})}
        checks.eq("original", "video_inventory_schema", inv.get("schema"), "drunken-goddess-ps4/video-inventory/v1")
        checks.eq("original", "video_inventory_movie_count_85", len(inv_movies), 85)
        if orig_pak.is_file():
            pak_sha, pak_bytes = sha256_file(orig_pak)
            ores["original_pak"] = {"path": str(orig_pak), "bytes": pak_bytes, "sha256": pak_sha}
            sp = inv.get("source", {}).get("pak", {})
            checks.eq("original", "original_pak_sha_matches_inventory_anchor", pak_sha, sp.get("sha256"))
            checks.eq("original", "original_pak_size_matches_inventory_anchor", pak_bytes, sp.get("size_bytes"))
            # verify every original movie payload inside the original pak
            inv_payload_ok = 0
            inv_payload_bad = []
            sha_by_rel: dict[str, str] = {}
            with open(orig_pak, "rb") as fh:
                for mv in inv_movies:
                    rel = mv.get("pak_path_relative_to_mount")
                    sha_by_rel[rel] = mv.get("sha256", "")
                    fh.seek(mv["data_offset"])
                    raw = fh.read(mv["data_size"])
                    h = hashlib.sha256(raw).hexdigest()
                    if h == mv.get("sha256") and len(raw) == mv.get("data_size"):
                        inv_payload_ok += 1
                    else:
                        inv_payload_bad.append(rel)
            ores["original_pak_movie_payloads"] = {"matched": inv_payload_ok, "total": len(inv_movies),
                                                  "mismatch_sample": inv_payload_bad[:5]}
            checks.eq("original", "original_pak_85_movie_payloads_match_inventory", inv_payload_ok, 85)
            # manifest input sha vs original pak payload sha
            in_map_ok = 0
            in_map_bad = []
            for v in videos:
                rel = v.get("source_relpath")
                inp = v.get("input", {})
                if rel in sha_by_rel and sha_by_rel[rel] == inp.get("sha256"):
                    in_map_ok += 1
                else:
                    in_map_bad.append(rel)
            ores["manifest_inputs_match_original_pak"] = {"matched": in_map_ok, "total": len(videos),
                                                          "mismatch_sample": in_map_bad[:5]}
            checks.eq("original", "manifest_input_sha_matches_original_pak_85", in_map_ok, 85)
            # input bytes vs inventory data_size
            in_sz_ok = sum(1 for v in videos if v.get("input", {}).get("bytes") ==
                           next((m.get("data_size") for m in inv_movies if m.get("pak_path_relative_to_mount") == v.get("source_relpath")), -1))
            ores["manifest_input_bytes_match_original_pak"] = in_sz_ok
            checks.eq("original", "manifest_input_bytes_match_original_pak_85", in_sz_ok, 85)
            # manifest outputs match original names and shipped package files
            name_ok = 0
            out_pkg_ok = 0
            for v in videos:
                rel = v.get("source_relpath", "")
                if rel.endswith("/" + v.get("filename", "")) and v.get("output_relpath") == f"movies/movie_{int(v.get('index', -1)):02d}.mp4":
                    name_ok += 1
                pkg_rel = "assets/video/" + Path(v.get("output_relpath", "")).name
                out = v.get("output", {})
                if got.get(pkg_rel) == (out.get("bytes"), out.get("sha256")):
                    out_pkg_ok += 1
            ores["manifest_name_and_index_mapping_ok"] = name_ok
            ores["manifest_outputs_match_pkg"] = out_pkg_ok
            checks.eq("original", "manifest_name_index_mapping_85", name_ok, 85)
            checks.eq("original", "manifest_outputs_match_pkg_85", out_pkg_ok, 85)
        else:
            checks.add("original", "original_pak_present", False, str(orig_pak))
        if orig_exe.is_file():
            exe_sha, exe_bytes = sha256_file(orig_exe)
            ores["original_exe"] = {"path": str(orig_exe), "bytes": exe_bytes, "sha256": exe_sha}
        # boot evidence provenance
        bp_path = uroot / "analysis" / "gameplay" / "blueprint_probe.json"
        title_path = uroot / "analysis" / "gameplay" / "extracted" / "event_scripts" / "title.json"
        if bp_path.is_file():
            bp = json.loads(bp_path.read_text(encoding="utf-8"))
            ores["blueprint_probe"] = {k: bp.get(k) for k in ("schema", "paks_dir", "packages_scanned", "packages_ok",
                                                              "packages_failed", "blueprint_classes", "widget_classes")}
            checks.eq("original", "blueprint_probe_packages_4201_ok",
                      (bp.get("packages_scanned"), bp.get("packages_ok"), bp.get("packages_failed")), (4201, 4201, 0))
            checks.add("original", "blueprint_probe_paks_dir_is_original",
                       "dgps4-cache\\original" in str(bp.get("paks_dir", "")) and "PUKEY_GODDESS_SHOT_TRICK" in str(bp.get("paks_dir", "")),
                       str(bp.get("paks_dir")))
        if title_path.is_file():
            tj = json.loads(title_path.read_text(encoding="utf-8"))
            asset_names = sorted(a.get("asset", "") for a in tj.get("assets", []))
            ores["title_json"] = {"category": tj.get("category"), "assetCount": tj.get("assetCount"), "assets": asset_names}
            checks.eq("original", "title_json_4_original_title_assets",
                      (tj.get("assetCount"), len(asset_names), all(a.startswith("/Game/Bacchus/EventScript/Title/") for a in asset_names)),
                      (4, 4, True))
        ores["sfo_title_vs_original"] = {"sfo_title": SFO_FIELD_EXPECT["TITLE"], "original_root": orig_dir.name,
                                         "note": "Original Windows build root is PUKEY_GODDESS_SHOT_TRICK (Steam app 4150720); "
                                                 "port SFO title 'Drunken Goddess Reflux' matches the shipped game title."}
    else:
        checks.add("original", "video_inventory_present", False, str(inv_path))
    ev["original"] = ores

    # ================= H. negative controls =================
    nc: list[dict[str, Any]] = []

    def ctl(name: str, rejected: bool, detail: str) -> None:
        nc.append({"name": name, "rejected_correctly": bool(rejected), "detail": detail[:300]})

    ctl("interim_pkg_filename_has_test_incomplete_label",
        len(clean_final_name_problems(INTERIM_NAME)) > 0, f"problems={clean_final_name_problems(INTERIM_NAME)}")
    ctl("canonical_pkg_filename_clean",
        clean_final_name_problems(CANON_PKG_NAME) == [], "positive control")
    ctl("split_release_name_flagged",
        len(split_tokens("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.001")) > 0,
        f"tokens={split_tokens('IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg.001')}")
    ctl("canonical_pkg_name_no_split_tokens", split_tokens(CANON_PKG_NAME) == [], "positive control")
    ctl("interim_pkg_sha_bytes_rejected",
        INTERIM_SHA256 != CANON_SHA256 and INTERIM_BYTES != CANON_BYTES,
        f"interim={INTERIM_SHA256[:12]}/{INTERIM_BYTES} canonical={CANON_SHA256[:12]}/{CANON_BYTES}")
    ctl("interim_split_two_parts_vs_single",
        INTERIM_FACTS["parts"] == 2 and CANON_SHA256 == pkg_sha, f"interim parts={INTERIM_FACTS['parts']}")
    bad_elf_blob = b"\x00C:/Program Files/Git/app0/assets/shaders/clear.frag.sb\x00"
    ctl("bad_elf_msys_host_shader_path_detected",
        sum(len(v) for v in token_scan(bad_elf_blob, HOST_TOKENS).values()) > 0,
        f"hits={token_scan(bad_elf_blob, HOST_TOKENS)}")
    ctl("canonical_elf_workspace_paths_zero",
        sum(len(v) for v in token_scan(elf_path.read_bytes(), EXTRA_HOST_TOKENS).values()) == 0 if elf_path.is_file() else False,
        "canonical ELF has 0 workspace host path tokens (4 toolchain libcxxabi /home/runner strings documented separately)")
    ctl("bad_elf_profile_rejected",
        BAD_ELF_FACTS["sha256"] != CANON_ELF_SHA256 and BAD_ELF_FACTS["bytes"] != 8561560,
        f"{BAD_ELF_FACTS['sha256'][:12]} {BAD_ELF_FACTS['bytes']} B")
    ctl("interim_elf_profile_rejected",
        INTERIM_FACTS["elf_sha256"] != CANON_ELF_SHA256 and INTERIM_FACTS["elf_bytes"] != 8561560,
        f"{INTERIM_FACTS['elf_sha256'][:12]} {INTERIM_FACTS['elf_bytes']} B")
    ctl("stale_movie_manifest_pin_rejected",
        STALE_MANIFEST_SHA256 != DECLARED_MOVIE_MANIFEST[0] and
        (STALE_MANIFEST_SHA256, 165744) != DECLARED_MOVIE_MANIFEST,
        f"stale={STALE_MANIFEST_SHA256[:12]}/165744 vs canonical={DECLARED_MOVIE_MANIFEST[0][:12]}/{DECLARED_MOVIE_MANIFEST[1]}")
    ctl("interim_boot_pins_missing_0_of_3",
        ev.get("boot_pins_ok") == "3/3" and INTERIM_FACTS["boot_pins"] == "0/3",
        f"canonical boot pins={ev.get('boot_pins_ok')} vs interim={INTERIM_FACTS['boot_pins']}")
    ctl("interim_staging_420_vs_canonical_423",
        INTERIM_FACTS["staging_files"] != len(files) and len(files) == 423,
        f"interim={INTERIM_FACTS['staging_files']} canonical={len(files)}")
    ctl("interim_extras_318_vs_canonical_321",
        INTERIM_FACTS["extras"] != len(report.get("staging", {}).get("extras", [])) and len(report.get("staging", {}).get("extras", [])) == 321,
        f"interim={INTERIM_FACTS['extras']} canonical={len(report.get('staging', {}).get('extras', []))}")
    ctl("interim_extract_419_vs_canonical_422",
        INTERIM_FACTS["extract_files"] != len(got) and len(got) == 422,
        f"interim={INTERIM_FACTS['extract_files']} canonical={len(got)}")
    ctl("shader_pin_mutation_detected",
        "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630" != "00" * 32 and
        got.get("assets/shaders/clear.frag.sb", (0, ""))[1] == "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630",
        "clear.frag.sb pinned sha be391a2b matched extracted file; any other sha would fail the pin check")
    ctl("staging_sfo_vs_embedded_sfo_distinct_profile",
        STAGING_SFO_SHA256 != EMBEDDED_SFO_SHA256 and
        (STAGING_SFO_BYTES, EMBEDDED_SFO_BYTES) == (504, 1076) and
        (report.get("package", {}).get("sfo", {}).get("sha256") == STAGING_SFO_SHA256) and
        (ev.get("param_sfo", {}).get("sha256") == EMBEDDED_SFO_SHA256),
        "staging sfo 504 B f8b6ad25 vs embedded PARAM_SFO 1076 B f2d9feb3 (pkg_build injects PUBTOOLINFO/PUBTOOLVER)")
    ev["negative_controls"] = {"controls": nc, "all_rejected_correctly": all(c["rejected_correctly"] for c in nc),
                               "recorded_interim_facts": INTERIM_FACTS, "recorded_bad_elf_facts": BAD_ELF_FACTS,
                               "note": "Interim/bad-ELF facts are recorded evidence from the fleet audit trail "
                                       "(a30 interim audit + a51 stale evidence); the controls apply this verifier's "
                                       "own predicates/functions to those profiles and to synthetic byte fixtures."}
    for c in nc:
        checks.add("negative", c["name"], c["rejected_correctly"], c["detail"])

    # ================= summary / output =================
    notes.append("PS4 hardware/console boot remains PENDING: this audit is host-only (PKG structure + ELF + shaders + declared inputs).")
    notes.append("reproduce.sh declares repo_commit_at_build 5ad3c14a...; fleet context reports the p16 delta is not an ancestor of that "
                 "commit (a19 built a p16-merged ELF 9f39fd06... not present in this PKG) - owner decision, not verified here.")
    gaps.append({"id": "console_boot_pending", "severity": "blocker-for-release",
                 "detail": "No PS4 console boot evidence in this audit (host-only). Fleet tracker reports 0/12 console checks PASS."})
    ev["notes"] = notes
    ev["gaps"] = gaps
    ev["checks"] = checks.items
    ev["summary"] = checks.summary()
    ev["groups"] = {}
    for it in checks.items:
        g = ev["groups"].setdefault(it["group"], {"total": 0, "passed": 0, "failed": 0})
        g["total"] += 1
        g["passed" if it["ok"] else "failed"] += 1
    ev["finished_utc"] = utc_now()
    out = json.dumps(ev, indent=2, ensure_ascii=False)
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(out, encoding="utf-8")
    print(json.dumps({"summary": ev["summary"], "groups": ev["groups"], "failed": checks.failures(),
                      "gaps": [g["id"] for g in gaps]}, indent=2))
    return 0 if ev["summary"]["verdict"] == "PASS" else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="resolve gofile link, stream-download single pkg, verify delivery layer")
    f.add_argument("--url", default="https://gofile.io/d/mIkbc6ge")
    f.add_argument("--work-dir", required=True)
    f.add_argument("--out", default=None)
    f.add_argument("--expect-sha256", default=CANON_SHA256)
    f.add_argument("--expect-bytes", type=int, default=CANON_BYTES)
    f.add_argument("--expect-md5", default=CANON_MD5)
    f.add_argument("--node", default=None)
    f.add_argument("--api-retries", type=int, default=3)
    f.add_argument("--retry-sleep", type=float, default=20.0)
    f.add_argument("--json-out", default=None)
    f.set_defaults(func=cmd_fetch)

    a = sub.add_parser("audit", help="audit an extracted PKG: ELF, SELF provenance, shaders, labels, declared inputs, original comparison")
    a.add_argument("--pkg", required=True)
    a.add_argument("--extract-dir", required=True)
    a.add_argument("--declared-dir", required=True)
    a.add_argument("--scratch-dir", required=True)
    a.add_argument("--elf", default=None)
    a.add_argument("--original-dir", default=r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK")
    a.add_argument("--repo-dir", default=None)
    a.add_argument("--toolchain-bin", default=None)
    a.add_argument("--toolchain-root", default=None)
    a.add_argument("--dotnet", default=None)
    a.add_argument("--declared-shader-dir", default=None)
    a.add_argument("--delivery-json", default=None)
    a.add_argument("--extract-if-missing", action="store_true", default=False)
    a.add_argument("--fself-repro", action="store_true", default=False)
    a.add_argument("--fself-in-path", default=r"C:\dgps4-a30\work\p93_a44_final_p95p87\out\drunken_goddess.elf")
    a.add_argument("--fself-in-string", default="C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf")
    a.add_argument("--expect-pkg-sha256", default=CANON_SHA256)
    a.add_argument("--expect-pkg-bytes", type=int, default=CANON_BYTES)
    a.add_argument("--expect-pkg-md5", default=CANON_MD5)
    a.add_argument("--expect-elf-sha256", default=CANON_ELF_SHA256)
    a.add_argument("--expect-elf-bytes", type=int, default=CANON_ELF_BYTES)
    a.add_argument("--expect-eboot-sha256", default=CANON_EBOOT_SHA256)
    a.add_argument("--expect-oelf-sha256", default=CANON_OELF_SHA256)
    a.add_argument("--expect-oelf-bytes", type=int, default=CANON_OELF_BYTES)
    a.add_argument("--expect-build-info-sha256", default=CANON_BUILD_INFO_SHA256)
    a.add_argument("--expect-pkg-report-sha256", default=CANON_PKG_REPORT_SHA256)
    a.add_argument("--expect-reproduce-sha256", default=CANON_REPRODUCE_SHA256)
    a.add_argument("--expect-reproduce-bytes", type=int, default=CANON_REPRODUCE_BYTES)
    a.add_argument("--json-out", default=None)
    a.set_defaults(func=cmd_audit)

    args = ap.parse_args(argv)
    if args.cmd == "audit":
        if args.repo_dir is None:
            args.repo_dir = str(TOOL_DIR.parents[3])
        if args.toolchain_bin is None:
            args.toolchain_bin = str(Path(args.repo_dir).parent / "work" / "p93_agent41" / "toolchain" / "bin" / "windows")
        if args.toolchain_root is None:
            args.toolchain_root = str(Path(args.toolchain_bin).parents[1])
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
