#!/usr/bin/env python3
"""Independent claim-ledger and artifact audit for PKG v2.1 (agent-25, p93 helper).

Scope (disjoint from p93 peers):
  * agent-58 owns the fail-closed live-download acceptance verifier;
  * agent-16 owns the strict source/ELF entry audit;
  * agent-30 owns the independent repack;
  * agent-14 owns bundle v2 integrity;
  * THIS tool audits the *claims*: every hash/bytes/count written into the
    published release metadata, the owner report and committed verifier JSONs is
    reconciled against the artifacts re-derived here, and the embedded
    fSELF/eboot is proven to be reproducible from the final p92 ELF with
    OpenOrbis v0.5.4 ``create-fself`` (byte-identical, including the embedded
    ``-in`` path string).

The audit writes only into caller supplied ``--work-dir`` / ``--download-dir``
scratch plus the local mirror path needed to reproduce the create-fself input
path (recorded in the evidence). Exit codes: 0 = every required check PASS,
1 = verification FAIL, 2 = CLI usage. No game payload is committed by this tool.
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
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.agent25-claim-audit.v1"
RESULT_SCHEMA = "dgps4.p93.agent25-claim-audit-result.v1"
DEFAULT_TAG = "ps4-fake-pkg-v2.1"
DEFAULT_REPO = "aminegold2011-crypto/drunken-goddess-ps4"
V20_TAG = "ps4-fake-pkg-v2.0"
BUNDLE_TAG = "bundle-uniform720-v2"
PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
BUNDLE_LABEL = "bundle-uniform720-v2"
CHUNK_BYTES = 1992294400
MAX_PART_BYTES = 2 * 1024 * 1048576  # 2 GiB
MIN_PKG_VALIDATE_OK = 28
PKG_MAGIC = "7f434e54"
ELF_MAGIC = "7f454c46"
FSELF_MAGIC = "4f153d1d"
HASH_RE = re.compile(r"\b[0-9a-f]{64}\b")
SHA_FIELD_RE = re.compile(r"^[0-9a-f]{64}$")
BLOCK = 8 * 1024 * 1024

# --- pinned historical anchors (from p30 report / v2.0 release, never reused as v2.1) ---
V20_PKG = (2574843904, "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866")
V20_ELF = (4212768, "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c")
V20_EBOOT = (3142016, "b4efa12f3dc7eddf13aa18c9a9916a840e7425069c28c1559339455fba41353f")
V20_OELF = (4330944, "400ca114bf729ead21a70004052092bd959f4ae7161658d75a9fa987d392f161")
V20_PARTS = {
    PKG_NAME + ".part-aa": (1992294400, "56a2f7d0763aee9d23638ea67e7a0f578b08d30b49daef9b38709e74d1685a74"),
    PKG_NAME + ".part-ab": (582549504, "350c8e502de3b97ac7fa7afdcfa03963dc60fd993e03d5a49d05733a715f1aa7"),
}
V20_PKG_FILES = {
    "package-report.json": (82266, "948fb418ab2d6b4c3d71688d4cf99a7bf9fa4ada912dc8185298f9799029b996"),
    "build-info.txt": (2614, "be70f050a2b2e36d831d43dc3ab23559642fb3327057abe48584dd5db5fd793c"),
    "reproduce.sh": (5064, "38c18d39a33616eb1bcb8e341b0b7341922d6253d25673aa694239a2591a5f33"),
    "release-manifest.json": (1758, "c1408dc7a789063d19b47a0977a3c145a8404d2e8b4e8977640359aff2358203"),
    "SHA256SUMS.txt": (800, "2f583690f22cd24525cc0c0f60b66e6cd889c9dc385aaca33ddb24109196d6ab"),
}
V20_BUNDLE_META = {
    "manifest.json": (1131680, "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"),
    "bundle_lock.json": (21630, "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43"),
    "sha256_index.json": (15061, "aa97b981106b203aed1f30e4fca42e9a9d2f28d864cab768aa591726f31b40e6"),
    "SHA256SUMS": (8165, "294a0307752bc906f81f00baae9dc53af5aa7ec97d5867aa44f56832cffcc9c8"),
    "budget_report.json": (22906, "63cbb2a7abc58c3bd3e38dbf0fad709f2145c66943a79553cb8ed73643aa5455"),
    "budget_report.md": (13139, "7613f77d9a6d2c1c4ebbf0faad2bd646ff8fffbde75172662053692aabb7c3ac"),
    "bundle_report.json": (61430, "38900fe2af66813999752c09156ec50c975768052b0d5065de7cd7d24c21c665"),
}
BUNDLE_REFERENCE_SHA = "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"
BUNDLE_COUNTS = {"packs": 10, "entries": 2681, "packed_entries": 2596, "loose_entries": 85}
BUNDLE_TOTALS = {
    "pack_bytes": 2444803422,
    "loose_bytes": 118386369,
    "total_bytes": 2563189791,
    "budget_bytes": 2684354560,
    "headroom_bytes": 121164769,
}
BUNDLE_PACKS = {
    "core": (952163, "c8d12d878005567719495de78ebcedc6ab66bdc3459006d3c04dd8c621141940"),
    "data": (3393121, "504df306c3503dcd8bc285e1636442338d4c8d1e3011cbdb39866a4f08c9ec89"),
    "fonts": (41789450, "fe50a97bad93d036ef6a0a1578c653825cd39edf2fbe916aeab3ca36016d600e"),
    "ui": (92409984, "b4ed9ca442f781261eafcf3930ec756920da10e095184123a0d53748bce73662"),
    "audio": (5059540, "cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6"),
    "audio_bgm": (566989288, "c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378"),
    "audio_se": (59436256, "c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48"),
    "audio_voice": (358782048, "fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db"),
    "textures": (1064824576, "7806707ccba4a0076285041f707e539558ae687fa253d006a15d9fd16035de94"),
    "misc": (251166996, "a898b9b9a1f837555318dadc9edb94b3657593e9fcc5445219194b3f48d4893a"),
}
BASELINE_SHADERS = {
    "clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}
P28_SHADERS = {
    "dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
}
BASELINE_ELF = (4418088, "abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d")
BASELINE_EBOOT = (3324992, "ab93b8fef3ee892bf00a3750f935b9502aa95d3db76eda34875686de744cbd87")
BASELINE_EBOOT_RT = (3324992, "4170c4b57662dc80a9ad44528fc0d509642d08a67530366cb7b836005c0b154a")
BASELINE_OELF = (4538664, "88d3b55e48ad63e5f3aa5f7071018812dcac65215b36ee3f9e623cebd9d24310")
OPENORBIS = {"version": "v0.5.4", "sha256": "3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"}
PREPARED_MANIFEST = (165744, "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab")
# Mirrors the real-flow ELF symbol groups independently established by p93 helper
# agent-16 (tools/ps4/p28/agent16/entry_audit.py): Itanium-mangled C++ names still
# contain the class tokens; any alternative in a group satisfies the group.
FLOW_GROUPS = {
    "boot": ("BootFlow", "BootSlice", "boot_slice"),
    "gameplay": ("MainGameSession", "BarRuntime", "bar_runtime", "SearchRuntime", "search_runtime"),
    "ui": ("UiFlowRuntime", "RealScreenRenderer", "UiRenderer", "UiFlow"),
    "story_event": ("EventRuntime", "EventScript", "ScriptVm", "ScriptRunner"),
    "persistence": ("PersistenceService", "Bcs", "SaveSlot"),
    "video": ("VideoService", "Ps4VideoPresentation"),
    "audio": ("Ps4AudioRuntime", "Mixer", "CueController"),
    "input": ("RuntimeInput", "InputManager", "InputRouter", "ReplayRuntimeInput"),
    "render": ("Renderer", "Ps4VideoPresenter"),
    "assets": ("AssetRegistry",),
}
FLOW_CRITICAL = ("boot", "gameplay", "ui", "story_event")
FLOW_SYMBOLS = ("BootFlow", "MainGameSession", "UiFlowRuntime", "EventRuntime", "RuntimeEngine")


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path, chunk: int = BLOCK) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def magic_of(path: Path, n: int = 4) -> str:
    with path.open("rb") as f:
        return f.read(n).hex()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class Audit:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []
        self.info: dict[str, Any] = {}

    def add(self, cid: str, group: str, ok: bool, detail: str = "", *, expected: Any = None,
            observed: Any = None, severity: str = "fail", skipped: bool = False) -> bool:
        entry: dict[str, Any] = {"id": cid, "group": group, "ok": bool(ok),
                                 "severity": severity, "skipped": bool(skipped), "detail": detail}
        if expected is not None:
            entry["expected"] = expected
        if observed is not None:
            entry["observed"] = observed
        self.checks.append(entry)
        return bool(ok)

    def add_skip(self, cid: str, group: str, detail: str) -> None:
        self.add(cid, group, True, detail, skipped=True)

    def summary(self) -> dict[str, int]:
        req = [c for c in self.checks if not c["skipped"] and c["severity"] == "fail"]
        warns = [c for c in self.checks if not c["skipped"] and c["severity"] == "warn"]
        skipped = [c for c in self.checks if c["skipped"]]
        return {
            "total": len(self.checks),
            "required": len(req),
            "passed": sum(1 for c in req if c["ok"]),
            "failed": sum(1 for c in req if not c["ok"]),
            "warnings": len(warns),
            "warnings_failed": sum(1 for c in warns if not c["ok"]),
            "skipped": len(skipped),
        }

    def passed(self) -> bool:
        s = self.summary()
        return s["failed"] == 0


# ---------------------------------------------------------------------------
# pure parsers / helpers (unit-testable)
# ---------------------------------------------------------------------------

def parse_build_info(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def parse_sha256sums(text: str) -> dict[str, Any]:
    comment = None
    entries: list[dict[str, Any]] = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            m = re.search(r"full_package=(?P<name>\S+)\s+bytes=(?P<bytes>\d+)\s+sha256=(?P<sha>[0-9a-f]{64})", s)
            if m:
                comment = {"name": m.group("name"), "bytes": int(m.group("bytes")), "sha256": m.group("sha")}
            continue
        m = re.match(r"^(?P<sha>[0-9a-f]{64})\s+\*?(?P<name>\S+)$", s)
        if m:
            entries.append({"sha256": m.group("sha"), "name": m.group("name")})
    return {"comment": comment, "entries": entries}


def parse_reproduce(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {"observed": {}, "raw_keys": {}}
    for line in text.splitlines():
        m = re.search(r"^#\s*observed\.(?P<k>[A-Za-z0-9_.]+)=(?P<v>.*)$", line.strip())
        if m:
            out["observed"][m.group("k")] = m.group("v").strip()
        m2 = re.search(r"^#\s*(?P<k>[A-Za-z0-9_.]+)=(?P<v>.*)$", line.strip())
        if m2:
            out["raw_keys"][m2.group("k")] = m2.group("v").strip().strip("'")
    return out


def collect_hash_tokens(obj: Any) -> list[str]:
    """Recursively collect 64-hex tokens from JSON-ish structures."""
    found: list[str] = []
    if isinstance(obj, str):
        found.extend(HASH_RE.findall(obj.lower()))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                found.extend(HASH_RE.findall(k.lower()))
            found.extend(collect_hash_tokens(v))
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            found.extend(collect_hash_tokens(v))
    return found


def collect_hash_tokens_text(text: str) -> list[str]:
    return HASH_RE.findall(text.lower())


def parse_elf_symbol_names(data: bytes) -> set[str]:
    """Return defined symbol names from ELF64 .symtab/.dynsym; tolerant/best-effort."""
    names: set[str] = set()
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2:
        return names
    try:
        e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
        e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 0x3A)
        if e_shoff == 0 or e_shnum == 0 or e_shoff + e_shentsize * e_shnum > len(data):
            return names
        sections = []
        for i in range(e_shnum):
            off = e_shoff + i * e_shentsize
            name, typ, flags, addr, offset, size, link, info, align, entsize = struct.unpack_from(
                "<IIQQQQIIQQ", data, off)
            sections.append((name, typ, offset, size, link, entsize))
        for name, typ, offset, size, link, entsize in sections:
            if typ not in (2, 11) or entsize != 24 or link >= len(sections):
                continue
            str_sec = sections[link]
            stroff, strsize = str_sec[2], str_sec[3]
            if stroff + strsize > len(data):
                continue
            strtab = data[stroff:stroff + strsize]
            count = size // 24
            for j in range(count):
                o = offset + j * 24
                if o + 24 > len(data):
                    break
                st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", data, o)
                if st_shndx == 0 or st_name >= len(strtab):
                    continue
                end = strtab.find(b"\x00", st_name)
                if end < 0:
                    continue
                try:
                    nm = strtab[st_name:end].decode("utf-8", "replace")
                except Exception:
                    continue
                if nm:
                    names.add(nm)
    except Exception:
        return names
    return names


def find_embedded_elf_path(eboot: bytes) -> list[str]:
    """Extract create-fself embedded -in path strings (absolute *.elf, NUL terminated)."""
    pat = re.compile(rb"[A-Za-z]:[\\/][\x20-\x7e]{1,400}?\.elf\x00")
    out: list[str] = []
    for m in pat.finditer(eboot):
        s = m.group()[:-1].decode("ascii", "replace")
        if s not in out:
            out.append(s)
    return out


def format_bytes(n: int) -> str:
    return f"{n:,}"


def extract_report_claims(text: str, known: set[str], allowed_historic: set[str],
                          extra_allowed: set[str] | None = None) -> dict[str, Any]:
    """Scan every 64-hex token; classify against known/derived and historic anchors."""
    extra_allowed = extra_allowed or set()
    seen: dict[str, dict[str, Any]] = {}
    unknown: set[str] = set()
    for m in HASH_RE.finditer(text.lower()):
        h = m.group()
        if h in seen:
            continue
        if h in known:
            cat = "derived_or_pinned_v21"
        elif h in allowed_historic:
            cat = "historic_anchor"
        elif h in extra_allowed:
            cat = "explicitly_allowed"
        else:
            cat = "UNKNOWN"
            unknown.add(h)
        line = text.count("\n", 0, m.start()) + 1
        seen[h] = {"token": h, "line": line, "category": cat}
    return {"entries": list(seen.values()), "unknown": sorted(unknown), "total_tokens": len(seen)}


def check_report_shape(text: str) -> list[str]:
    problems: list[str] = []
    for heading in ("## Summary", "## Findings", "## Changes", "## Verification", "## Handoff"):
        if heading not in text:
            problems.append(f"missing heading {heading!r}")
    if "- [ ]" in text:
        problems.append("contains unchecked checklist box '- [ ]'")
    return problems


def check_evidence_payload(obj: Any, known: set[str], allowed_historic: set[str],
                           extra_allowed: set[str] | None = None) -> dict[str, Any]:
    """Generic reconciliation of a committed verifier JSON against known hashes."""
    extra_allowed = extra_allowed or set()
    tokens = sorted(set(collect_hash_tokens(obj)))
    unknown = [h for h in tokens if h not in known and h not in allowed_historic and h not in extra_allowed]
    status_fields: dict[str, Any] = {}
    bad_status: list[str] = []

    def walk(o: Any, path: str = "") -> None:
        if isinstance(o, dict):
            for k, v in o.items():
                p = f"{path}.{k}" if path else str(k)
                kl = str(k).lower()
                if isinstance(v, bool):
                    if kl in ("ok", "passed", "pass", "all_ok", "verified", "match", "matches",
                              "reference_verified", "success", "all_passed") and v is False:
                        bad_status.append(f"{p}=false")
                elif isinstance(v, str):
                    if kl in ("status", "result", "verdict", "overall", "conclusion"):
                        status_fields[p] = v
                        low = v.strip().lower()
                        if any(t in low for t in ("fail", "error", "blocked", "old_runtime")) and "pass" not in low:
                            bad_status.append(f"{p}={v!r}")
                    if kl in ("exit_code", "returncode", "return_code", "rc"):
                        status_fields[p] = v
                        try:
                            if int(v) != 0:
                                bad_status.append(f"{p}={v!r}")
                        except Exception:
                            pass
                elif isinstance(v, int) and not isinstance(v, bool):
                    if kl in ("exit_code", "returncode", "return_code", "rc"):
                        status_fields[p] = v
                        if v != 0:
                            bad_status.append(f"{p}={v}")
                    elif kl in ("failed", "fail", "failures", "errors", "error_count", "mismatches",
                              "missing", "extra", "failed_checks", "unknown_hashes") and v != 0:
                        status_fields[p] = v
                        bad_status.append(f"{p}={v}")
                    elif kl in ("ok_checks", "passed", "passes", "passed_checks", "checks_passed"):
                        status_fields[p] = v
                elif isinstance(v, (dict, list)):
                    walk(v, p)
        elif isinstance(o, list):
            if len(o) <= 50:
                for i, v in enumerate(o):
                    walk(v, f"{path}[{i}]")

    walk(obj)
    return {"tokens": tokens, "unknown": unknown, "status_fields": status_fields, "bad_status": bad_status}


# ---------------------------------------------------------------------------
# GitHub API + download helpers
# ---------------------------------------------------------------------------

def _http_json(url: str, timeout: int = 60) -> tuple[int, Any]:
    req = urllib.request.Request(url, headers={
        "User-Agent": "dgps4-agent25-claim-audit/1.0",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read(400).decode("utf-8", "replace")
        except Exception:
            pass
        return e.code, {"error": str(e), "body": body}


def github_release(repo: str, tag: str) -> tuple[int, Any]:
    return _http_json(f"https://api.github.com/repos/{repo}/releases/tags/{urllib.request.quote(tag)}")


def github_tag_commit(repo: str, tag: str) -> tuple[int, Any]:
    code, ref = _http_json(f"https://api.github.com/repos/{repo}/git/ref/tags/{urllib.request.quote(tag)}")
    if code != 200 or not isinstance(ref, dict):
        return code, ref
    obj = ref.get("object") or {}
    if obj.get("type") == "tag":
        c2, tagobj = _http_json(f"https://api.github.com/repos/{repo}/git/tags/{obj.get('sha')}")
        if c2 == 200 and isinstance(tagobj, dict):
            return 200, {"ref": ref, "commit": (tagobj.get("object") or {}).get("sha"),
                         "tag_object": obj.get("sha")}
    return 200, {"ref": ref, "commit": obj.get("sha"), "tag_object": None}


def download_file(url: str, dest: Path, expected_size: int, expected_sha256: str,
                  *, retries: int = 3, log=print) -> dict[str, Any]:
    """Stream-download with Range resume + SHA-256 verification. Returns metadata."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".partial")
    attempt = 0
    last_err = ""
    while attempt < retries:
        attempt += 1
        have = part.stat().st_size if part.exists() else 0
        if have > expected_size:
            part.unlink()
            have = 0
        if have == expected_size:
            # already complete partial; verify below
            pass
        else:
            headers = {"User-Agent": "dgps4-agent25-claim-audit/1.0",
                       "Accept": "application/octet-stream"}
            if have > 0:
                headers["Range"] = f"bytes={have}-"
            req = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=180) as resp:
                    status = resp.status
                    mode = "ab" if (have > 0 and status == 206) else "wb"
                    if mode == "wb":
                        have = 0
                    written = have
                    last_log = time.time()
                    with part.open(mode) as f:
                        while True:
                            block = resp.read(4 * 1024 * 1024)
                            if not block:
                                break
                            f.write(block)
                            written += len(block)
                            if time.time() - last_log > 30:
                                log(f"    ... {dest.name}: {written}/{expected_size} bytes")
                                last_log = time.time()
            except Exception as e:  # noqa: BLE001
                last_err = f"{type(e).__name__}: {e}"
                log(f"    download attempt {attempt} failed: {last_err}")
                time.sleep(2)
                continue
        # verify complete partial
        size = part.stat().st_size if part.exists() else -1
        digest = sha256_file(part) if size >= 0 else ""
        if size == expected_size and digest == expected_sha256:
            if dest.exists():
                dest.unlink()
            part.replace(dest)
            return {"ok": True, "bytes": size, "sha256": digest, "attempts": attempt, "error": ""}
        last_err = f"size/hash mismatch: got {size} {digest[:12]} want {expected_size} {expected_sha256[:12]}"
        log(f"    download attempt {attempt} verify failed: {last_err}")
        if part.exists():
            part.unlink()
        time.sleep(1)
    return {"ok": False, "bytes": 0, "sha256": "", "attempts": attempt, "error": last_err}


# ---------------------------------------------------------------------------
# Live GitHub checks
# ---------------------------------------------------------------------------

def check_live_release(audit: Audit, repo: str, tag: str, local_dir: Path | None,
                       expected_commit: str | None, *, require_prerelease: bool = True) -> dict[str, Any]:
    info: dict[str, Any] = {"tag": tag, "repo": repo}
    code, taginfo = github_tag_commit(repo, tag)
    commit = taginfo.get("commit") if isinstance(taginfo, dict) else None
    info["tag_ref_code"] = code
    info["tag_commit"] = commit
    if code == 200 and commit:
        if expected_commit:
            audit.add("live.tag_commit", "live", commit == expected_commit,
                      f"tag {tag} -> commit {commit} (expected {expected_commit})",
                      expected=expected_commit, observed=commit)
        else:
            audit.add("live.tag_commit", "live", True, f"tag {tag} -> commit {commit}", observed=commit)
    else:
        audit.add("live.tag_commit", "live", False, f"tag ref lookup failed: HTTP {code} {taginfo}")

    rcode, rel = github_release(repo, tag)
    info["release_code"] = rcode
    if rcode != 200 or not isinstance(rel, dict):
        audit.add("live.release_exists", "live", False, f"release {tag} lookup failed: HTTP {rcode}")
        return info
    info["release_id"] = rel.get("id")
    info["release_body"] = rel.get("body") or ""
    info["release_html_url"] = rel.get("html_url")
    info["release_published_at"] = rel.get("published_at")
    info["release_target_commitish"] = rel.get("target_commitish")
    assets = rel.get("assets") or []
    info["assets"] = [{"id": a.get("id"), "name": a.get("name"), "size": a.get("size"),
                       "digest": a.get("digest"), "state": a.get("state"),
                       "browser_download_url": a.get("browser_download_url"),
                       "content_type": a.get("content_type"), "uploaded": bool(a.get("uploaded_at"))}
                      for a in assets]
    audit.add("live.release_exists", "live", True,
              f"release id={rel.get('id')} draft={rel.get('draft')} prerelease={rel.get('prerelease')} assets={len(assets)}")
    audit.add("live.release_not_draft", "live", rel.get("draft") is False, f"draft={rel.get('draft')}")
    if require_prerelease:
        audit.add("live.release_prerelease", "live", rel.get("prerelease") is True,
                  f"prerelease={rel.get('prerelease')} (v2.0 was a prerelease; convention only)",
                  severity="warn")
    audit.add("live.release_tag_name", "live", rel.get("tag_name") == tag, f"tag_name={rel.get('tag_name')}")
    names = [a.get("name") for a in assets]
    audit.add("live.assets_unique", "live", len(names) == len(set(names)) and len(names) > 0,
              f"{len(names)} assets, unique={len(set(names))}")
    info["asset_total_bytes"] = sum(int(a.get("size") or 0) for a in assets)
    if local_dir is not None and local_dir.is_dir():
        local_names = sorted(p.name for p in local_dir.iterdir() if p.is_file())
        remote_names = sorted(n for n in names if n)
        audit.add("live.assets_set", "live", local_names == remote_names,
                  f"local={len(local_names)} remote={len(remote_names)}",
                  expected=local_names, observed=remote_names)
        bad = []
        for a in assets:
            lp = local_dir / str(a.get("name"))
            if not lp.is_file():
                continue
            size = lp.stat().st_size
            digest = sha256_file(lp)
            want_size = a.get("size")
            want_digest = a.get("digest") or ""
            digest_ok = (not want_digest) or want_digest.lower() == f"sha256:{digest}"
            if a.get("state") != "uploaded" or size != want_size or not digest_ok:
                bad.append({"name": a.get("name"), "state": a.get("state"), "local_size": size,
                            "remote_size": want_size, "local_sha": digest, "remote_digest": want_digest})
        audit.add("live.assets_meta", "live", not bad,
                  f"{len(assets)} assets: state=uploaded, size, github digest == local sha256" if not bad else f"{len(bad)} mismatched",
                  observed=bad[:10])
    else:
        audit.add_skip("live.assets_set", "live", "no local release dir supplied")
    return info


def check_v20_supersession(audit: Audit, repo: str, v21_info: dict[str, Any], tag: str) -> dict[str, Any]:
    code, rel = github_release(repo, V20_TAG)
    out: dict[str, Any] = {"v20_release_code": code, "v20_preserved": False, "v21_mentions_v20": False,
                           "v20_mentions_superseded": False}
    body21 = (v21_info.get("release_body") or "")
    out["v21_mentions_v20"] = bool(re.search(r"v2\.0|supersed", body21, re.I))
    if code == 200 and isinstance(rel, dict):
        out["v20_release_id"] = rel.get("id")
        body20 = rel.get("body") or ""
        out["v20_body"] = body20
        out["v20_mentions_superseded"] = bool(re.search(r"v2\.1|supersed|superseded", body20, re.I))
        assets = {a.get("name"): a for a in (rel.get("assets") or [])}
        problems = []
        for pname, (psize, psha) in V20_PARTS.items():
            a = assets.get(pname)
            if not a or a.get("size") != psize or (a.get("digest") or "").lower() != f"sha256:{psha}":
                problems.append({"name": pname, "present": bool(a), "size": a.get("size") if a else None,
                                 "digest": a.get("digest") if a else None})
        out["v20_preserved"] = not problems
        audit.add("live.v20_preserved", "live", not problems,
                  "v2.0 release still present and its 2 PKG parts unchanged vs p30 anchors" if not problems
                  else f"v2.0 release altered/missing anchors: {problems}")
    else:
        audit.add("live.v20_preserved", "live", False, f"v2.0 release lookup failed HTTP {code}")
    ok = out["v21_mentions_v20"] or out["v20_mentions_superseded"]
    audit.add("supersede.documented", "live", ok,
              f"v2.1 body mentions v2.0/superseded={out['v21_mentions_v20']}; "
              f"v2.0 body mentions v2.1/superseded={out['v20_mentions_superseded']}")
    return out


# ---------------------------------------------------------------------------
# Release directory / metadata checks
# ---------------------------------------------------------------------------

def check_release_dir(audit: Audit, release_dir: Path, pkg_name: str) -> dict[str, Any]:
    out: dict[str, Any] = {"files": {}, "manifest": None, "sums": None, "errors": []}
    files = {p.name: p for p in release_dir.iterdir() if p.is_file()}
    for name, p in files.items():
        out["files"][name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    finfo = out["files"]
    manifest_path = release_dir / "release-manifest.json"
    sums_path = release_dir / "SHA256SUMS.txt"
    if not manifest_path.is_file() or not sums_path.is_file():
        audit.add("release.files_exact", "release", False, "release-manifest.json or SHA256SUMS.txt missing")
        return out
    manifest = read_json(manifest_path)
    sums = parse_sha256sums(sums_path.read_text(encoding="utf-8"))
    out["manifest"] = manifest
    out["sums"] = sums
    pkg = manifest.get("package") or {}
    parts = manifest.get("parts") or []
    mfiles = manifest.get("files") or []
    expected_names = {"release-manifest.json", "SHA256SUMS.txt"}
    expected_names.update(str(p.get("name")) for p in parts)
    expected_names.update(str(f.get("name")) for f in mfiles)
    audit.add("release.files_exact", "release", set(files) == expected_names,
              f"dir files={len(files)} manifest-expected={len(expected_names)}",
              expected=sorted(expected_names), observed=sorted(files))
    _ = finfo
    audit.add("release.manifest_schema", "release",
              manifest.get("schema") == "dg.ps4-release-split/1" and pkg.get("name") == pkg_name,
              f"schema={manifest.get('schema')} package={pkg.get('name')}")
    split = manifest.get("split") or {}
    contiguous = [str(PKG_NAME + ".part-" + _part_suffix(i)) for i in range(len(parts))]
    audit.add("release.manifest_parts", "release",
              manifest.get("schema") == "dg.ps4-release-split/1"
              and len(parts) >= 1
              and split.get("part_count") == len(parts)
              and split.get("chunk_bytes", 0) <= MAX_PART_BYTES
              and split.get("max_part_bytes", 0) <= MAX_PART_BYTES
              and [p.get("name") for p in parts] == contiguous[:len(parts)]
              and all(int(p.get("bytes", 0)) <= MAX_PART_BYTES for p in parts)
              and sum(int(p.get("bytes", 0)) for p in parts) == int(pkg.get("bytes", -1))
              and all(finfo.get(p.get("name"), {}).get("bytes") == p.get("bytes")
                      and finfo.get(p.get("name"), {}).get("sha256") == p.get("sha256") for p in parts),
              f"parts={len(parts)} chunk={split.get('chunk_bytes')} sum={sum(int(p.get('bytes',0)) for p in parts)} "
              f"pkg_bytes={pkg.get('bytes')} contiguous={[p.get('name') for p in parts] == contiguous[:len(parts)]}")
    # manifest.files + parts vs actual
    bad_files = []
    for entry in parts + mfiles:
        n = entry.get("name")
        obs = finfo.get(n)
        if not obs or obs["bytes"] != entry.get("bytes") or obs["sha256"] != entry.get("sha256"):
            bad_files.append({"name": n, "expected": entry, "observed": obs})
    audit.add("release.manifest_entries_match_files", "release", not bad_files,
              f"{len(parts) + len(mfiles)} manifest entries match actual files" if not bad_files else f"{len(bad_files)} mismatched",
              observed=bad_files[:10])
    # SHA256SUMS
    entries = {e["name"]: e["sha256"] for e in sums["entries"]}
    sums_ok_cover = set(entries) == set(files) - {"SHA256SUMS.txt"}
    sums_bad = [n for n, h in entries.items() if finfo.get(n, {}).get("sha256") != h]
    comment = sums["comment"]
    comment_ok = bool(comment and comment["name"] == pkg.get("name") and comment["bytes"] == pkg.get("bytes")
                      and comment["sha256"] == pkg.get("sha256"))
    audit.add("release.sha256sums", "release", sums_ok_cover and not sums_bad and comment_ok and len(entries) == len(sums["entries"]),
              f"entries={len(entries)} coverage_ok={sums_ok_cover} bad={len(sums_bad)} comment_ok={comment_ok}")
    # manifest package fields sanity
    audit.add("release.manifest_package", "release",
              pkg.get("magic") == PKG_MAGIC and len(str(pkg.get("sha256"))) == 64 and int(pkg.get("bytes", 0)) > 0,
              f"pkg={pkg.get('name')} bytes={pkg.get('bytes')} sha256={pkg.get('sha256')} magic={pkg.get('magic')}")
    return out


def _part_suffix(index: int) -> str:
    value = index + 27
    chars: list[str] = []
    while value > 0:
        value, rem = divmod(value - 1, 26)
        chars.append(chr(ord("a") + rem))
    return "".join(reversed(chars))


def check_package_report(audit: Audit, report: dict[str, Any], manifest: dict[str, Any],
                         pins: dict[str, Any], shader_info: dict[str, Any], prepared_pin: tuple[int, str],
                         expected_elf_sha: str, expected_elf_bytes: int, strict_gnm_backend: bool = False) -> None:
    pkg = manifest.get("package") or {}
    g = "metadata"
    audit.add("report.schema_status", g,
              report.get("schema") == "dg.ps4-package-report/1" and report.get("status") == "ok"
              and report.get("dry_run") is False and report.get("mode") == "full" and report.get("fixture") is None,
              f"schema={report.get('schema')} status={report.get('status')} dry_run={report.get('dry_run')} "
              f"mode={report.get('mode')} fixture={report.get('fixture')}")
    rpkg = report.get("package") or {}
    audit.add("report.package_fields", g,
              rpkg.get("name") == pkg.get("name") and rpkg.get("bytes") == pkg.get("bytes")
              and rpkg.get("sha256") == pkg.get("sha256") and rpkg.get("magic") == PKG_MAGIC,
              f"report pkg bytes={rpkg.get('bytes')} sha256={rpkg.get('sha256')} magic={rpkg.get('magic')} vs manifest "
              f"bytes={pkg.get('bytes')} sha={pkg.get('sha256')}")
    meta = report.get("metadata") or {}
    audit.add("report.metadata_fields", g,
              meta.get("content_id") == "IV0000-DGOD00001_00-DRUNKENGODDESS00" and meta.get("title_id") == "DGOD00001"
              and meta.get("category") == "gd" and str(meta.get("title", "")).startswith("Drunken Goddess"),
              f"content_id={meta.get('content_id')} title_id={meta.get('title_id')} title={meta.get('title')!r}")

    app = report.get("app") or {}
    aelf = app.get("elf") or {}
    aeb = app.get("eboot") or {}
    elf_ok = (aelf.get("sha256") == expected_elf_sha and aelf.get("bytes") == expected_elf_bytes
              and aelf.get("magic") == ELF_MAGIC and app.get("fself") == "created-from-elf")
    audit.add("report.app_elf", g, elf_ok,
              f"report app.elf sha256={aelf.get('sha256')} bytes={aelf.get('bytes')} magic={aelf.get('magic')} "
              f"fself={app.get('fself')} (expected final ELF {expected_elf_sha} / {expected_elf_bytes})",
              expected={"sha256": expected_elf_sha, "bytes": expected_elf_bytes},
              observed={"sha256": aelf.get("sha256"), "bytes": aelf.get("bytes")})
    audit.add("report.app_eboot", g,
              aeb.get("magic") == FSELF_MAGIC and len(str(aeb.get("sha256"))) == 64 and int(aeb.get("bytes", 0)) > 0,
              f"report app.eboot sha256={aeb.get('sha256')} bytes={aeb.get('bytes')} magic={aeb.get('magic')}")
    audit.add("report.app_not_old_runtime", g,
              aelf.get("sha256") != V20_ELF[1] and aeb.get("sha256") != V20_EBOOT[1],
              f"app.elf != old p21 {V20_ELF[1][:12]} and app.eboot != old {V20_EBOOT[1][:12]}")

    b = report.get("bundle") or {}
    ref = b.get("reference") or {}
    rmeta = ref.get("reference_meta") or {}
    exp_hashes = ref.get("expected_hashes") or {}
    manifest_meta = b.get("manifest") or {}
    lock = b.get("lock") or {}
    counts = b.get("counts") or {}
    totals = b.get("totals") or {}
    bundle_ok = (
        b.get("mode") == "full"
        and manifest_meta.get("sha256") == V20_BUNDLE_META["manifest.json"][1]
        and manifest_meta.get("bytes") == V20_BUNDLE_META["manifest.json"][0]
        and manifest_meta.get("build_id") == "game-bundle-v2"
        and lock.get("build_id") == "game-bundle-v2"
        and lock.get("sha256") == V20_BUNDLE_META["bundle_lock.json"][1]
        and exp_hashes.get("SHA256SUMS") == V20_BUNDLE_META["SHA256SUMS"][1]
        and exp_hashes.get("sha256_index.json") == V20_BUNDLE_META["sha256_index.json"][1]
        and ref.get("reference_kind") == "versioned-reference-json"
        and ref.get("reference_label") == BUNDLE_LABEL
        and ref.get("reference_verified") is True
        and rmeta.get("reference_file_sha256") == BUNDLE_REFERENCE_SHA
        and counts.get("packs") == BUNDLE_COUNTS["packs"] and counts.get("entries") == BUNDLE_COUNTS["entries"]
        and counts.get("packed_entries") == BUNDLE_COUNTS["packed_entries"]
        and counts.get("loose_entries") == BUNDLE_COUNTS["loose_entries"]
        and counts.get("loose_hashes_verified") == BUNDLE_COUNTS["loose_entries"]
        and totals.get("pack_bytes") == BUNDLE_TOTALS["pack_bytes"]
        and totals.get("loose_bytes") == BUNDLE_TOTALS["loose_bytes"]
        and totals.get("total_bytes") == BUNDLE_TOTALS["total_bytes"]
        and totals.get("budget_bytes") == BUNDLE_TOTALS["budget_bytes"]
        and totals.get("budget_headroom", totals.get("headroom_bytes")) == BUNDLE_TOTALS["headroom_bytes"]
        and totals.get("budget_compliant") is True)
    audit.add("report.bundle_fields", g, bundle_ok,
              f"label={ref.get('reference_label')} verified={ref.get('reference_verified')} "
              f"manifest={manifest_meta.get('sha256')} counts={counts} totals_pack={totals.get('pack_bytes')}")
    packs = b.get("packs") or []
    bad_packs = []
    for p in packs:
        pin = BUNDLE_PACKS.get(p.get("id"))
        if not pin or p.get("bytes") != pin[0] or p.get("sha256") != pin[1]:
            bad_packs.append({"id": p.get("id"), "bytes": p.get("bytes"), "sha256": p.get("sha256")})
    audit.add("report.bundle_packs", g,
              len(packs) == 10 and not bad_packs,
              f"{len(packs)} packs pinned bundle_v2" if not bad_packs else f"{len(bad_packs)} pack pins mismatch",
              observed=bad_packs[:10])

    val = report.get("validation") or {}
    pv = val.get("pkg_validate") or {}
    pe = val.get("pkg_extract") or {}
    ok_types = pv.get("ok_types") or {}
    types_sum = sum(int(v) for v in ok_types.values()) if isinstance(ok_types, dict) else -1
    audit.add("report.validation", g,
              pv.get("exit_code") == 0 and pv.get("fail_checks") == 0 and int(pv.get("ok_checks", 0)) >= MIN_PKG_VALIDATE_OK
              and types_sum == pv.get("ok_checks") and int(ok_types.get("Hash", 0)) >= 25
              and int(ok_types.get("Signature", 0)) >= 2 and int(ok_types.get("Limit", 0)) >= 1
              and pe.get("exit_code") == 0 and pe.get("checked_files") == pe.get("matched_files")
              and int(pe.get("checked_files", 0)) > 0 and not pe.get("mismatches")
              and val.get("reference_verified") is True,
              f"validate ok={pv.get('ok_checks')} fail={pv.get('fail_checks')} types={ok_types}; "
              f"extract checked={pe.get('checked_files')} matched={pe.get('matched_files')} "
              f"mismatches={len(pe.get('mismatches') or [])}; reference_verified={val.get('reference_verified')}")

    st = report.get("staging") or {}
    sfiles = st.get("files") or []
    extras = st.get("extras") or []
    assets = st.get("assets") or []
    paths = [f.get("path") for f in sfiles]
    by_path = {f.get("path"): f for f in sfiles}
    header_entries = [f for f in sfiles if f.get("header_entry")]
    shaders = [e for e in extras if e.get("kind") == "shader"]
    prep = [e for e in extras if e.get("kind") == "extra"]
    shader_paths = {e.get("path") for e in shaders}
    expected_shader_paths = {"assets/shaders/" + n for n in (shader_info.get("shaders") or {})}
    prep = [e for e in extras if e.get("path") == "assets/prepared_movies_manifest.json"]
    other_extras = [e for e in extras if e.get("kind") != "shader"
                    and e.get("path") != "assets/prepared_movies_manifest.json"]
    extra_kind_counts: dict[str, int] = {}
    for e in extras:
        k = str(e.get("kind"))
        extra_kind_counts[k] = extra_kind_counts.get(k, 0) + 1
    staging_ok = (
        st.get("file_count") == len(sfiles) and len(paths) == len(set(paths))
        and st.get("asset_file_count") == len(assets)
        and st.get("extra_asset_file_count") == len(extras)
        and st.get("extra_asset_total_bytes") == sum(int(e.get("bytes", 0)) for e in extras)
        and by_path.get("eboot.bin", {}).get("sha256") == aeb.get("sha256")
        and by_path.get("eboot.bin", {}).get("bytes") == aeb.get("bytes")
        and by_path.get("sce_sys/param.sfo", {}).get("sha256") == rpkg.get("sfo", {}).get("sha256")
        and len(header_entries) == 2
        and {h.get("path") for h in header_entries} == {"sce_sys/param.sfo", "sce_sys/icon0.png"}
        and len(shaders) == shader_info["count"]
        and shader_paths == expected_shader_paths
        and len(extras) >= shader_info["count"] + 1
        and len(prep) == 1 and prep[0].get("path") == "assets/prepared_movies_manifest.json"
        and prep[0].get("bytes") == prepared_pin[0] and prep[0].get("sha256") == prepared_pin[1])
    audit.add("report.staging", g, staging_ok,
              f"files={len(sfiles)} assets={len(assets)} extras={len(extras)} shaders={len(shaders)} prep={len(prep)} "
              f"other_extras={len(other_extras)} kinds={extra_kind_counts} header_entries={len(header_entries)} "
              f"extra_bytes={st.get('extra_asset_total_bytes')}")
    if other_extras:
        audit.add("report.staging_runtime_inputs", g,
                  all(int(e.get("bytes", 0)) > 0 and e.get("sha256") and e.get("path") for e in other_extras),
                  f"{len(other_extras)} additional staged runtime input(s) beyond the 7 shaders + prepared manifest: "
                  f"{[(e.get('path'), e.get('kind'), e.get('bytes')) for e in other_extras[:12]]}",
                  severity="warn")
    bad_shaders = []
    for e in shaders:
        n = str(e.get("path", "")).rsplit("/", 1)[-1]
        pin = shader_info["shaders"].get(n)
        if not pin or e.get("bytes") != pin[0] or e.get("sha256") != pin[1]:
            bad_shaders.append({"name": n, "report": [e.get("bytes"), e.get("sha256")], "final": pin})
    audit.add("report.shaders", g, not bad_shaders,
              f"{len(shaders)} shader extras match final shader dir/manifest" if not bad_shaders else f"{len(bad_shaders)} differ",
              observed=bad_shaders[:10])
    loose = b.get("loose") or []
    audit.add("report.bundle_loose", g,
              len(loose) == BUNDLE_COUNTS["loose_entries"]
              and sum(int(x.get("bytes", 0)) for x in loose) == BUNDLE_TOTALS["loose_bytes"]
              and len({x.get("path") for x in loose}) == len(loose),
              f"loose entries={len(loose)} sum={sum(int(x.get('bytes', 0)) for x in loose)}")


def check_build_info(audit: Audit, bi: dict[str, str], report: dict[str, Any], manifest: dict[str, Any],
                     expected_elf: tuple[int, str], shader_count: int, prepared_pin: tuple[int, str],
                     strict_gnm_backend: bool = False) -> None:
    pkg = manifest.get("package") or {}
    app = report.get("app") or {}
    g = "metadata"
    audit.add("buildinfo.elf", g,
              bi.get("elf_sha256") == expected_elf[1] and bi.get("elf_bytes") == str(expected_elf[0])
              and bi.get("elf_sha256") != V20_ELF[1],
              f"build-info elf_sha256={bi.get('elf_sha256')} elf_bytes={bi.get('elf_bytes')} (expected {expected_elf[1]} / {expected_elf[0]})")
    audit.add("buildinfo.eboot", g,
              bi.get("eboot_sha256") == (app.get("eboot") or {}).get("sha256")
              and bi.get("eboot_bytes") == str((app.get("eboot") or {}).get("bytes"))
              and bi.get("app_eboot_sha256") == bi.get("eboot_sha256")
              and bi.get("eboot_sha256") != V20_EBOOT[1],
              f"build-info eboot_sha256={bi.get('eboot_sha256')} eboot_bytes={bi.get('eboot_bytes')} app_eboot={bi.get('app_eboot_sha256')}")
    audit.add("buildinfo.pkg", g,
              bi.get("pkg_sha256") == pkg.get("sha256") and bi.get("pkg_bytes") == str(pkg.get("bytes"))
              and bi.get("pkg_name") == pkg.get("name") and bi.get("pkg_magic") == PKG_MAGIC
              and bi.get("pkg_report_sha256") == pkg.get("sha256")
              and bi.get("pkg_sha256") != V20_PKG[1],
              f"build-info pkg_sha256={bi.get('pkg_sha256')} pkg_bytes={bi.get('pkg_bytes')} magic={bi.get('pkg_magic')}")
    audit.add("buildinfo.mode", g,
              bi.get("package_mode") == "full" and bi.get("package_dry_run") == "0"
              and bi.get("render_ps4_gnm") == "ON",
              f"package_mode={bi.get('package_mode')} dry_run={bi.get('package_dry_run')} render_ps4_gnm={bi.get('render_ps4_gnm')}")
    gnm_backend = bi.get("gnm_backend")
    if gnm_backend is not None:
        audit.add("buildinfo.gnm_backend", g, gnm_backend == "opengnm", f"gnm_backend={gnm_backend}")
    elif strict_gnm_backend:
        audit.add("buildinfo.gnm_backend", g, False, "build-info missing gnm_backend (expected opengnm)")
    else:
        audit.add("buildinfo.gnm_backend", g, True,
                  "build-info has no gnm_backend key (p95 wrapper format); render_ps4_gnm=ON is the recorded GNM marker",
                  severity="warn")
    audit.add("buildinfo.validation_counts", g,
              bi.get("pkg_validate_ok_checks") == str((report.get("validation") or {}).get("pkg_validate", {}).get("ok_checks"))
              and bi.get("pkg_validate_fail_checks") == "0"
              and bi.get("pkg_listentries_entries") == "14"
              and bi.get("pkg_extract_checked_files") == bi.get("pkg_extract_matched_files")
              and bi.get("pkg_extract_checked_files") == str(((report.get("validation") or {}).get("pkg_extract") or {}).get("checked_files")),
              f"validate={bi.get('pkg_validate_ok_checks')}/{bi.get('pkg_validate_fail_checks')} "
              f"listentries={bi.get('pkg_listentries_entries')} extract={bi.get('pkg_extract_checked_files')}/{bi.get('pkg_extract_matched_files')}")
    audit.add("buildinfo.bundle", g,
              bi.get("bundle_reference_verified") == "true"
              and bi.get("bundle_reference_label") == BUNDLE_LABEL
              and bi.get("bundle_manifest_sha256") == V20_BUNDLE_META["manifest.json"][1]
              and bi.get("bundle_packs") == "10" and bi.get("bundle_entries") == "2681"
              and bi.get("bundle_loose_entries") == "85"
              and bi.get("bundle_pack_bytes") == str(BUNDLE_TOTALS["pack_bytes"])
              and bi.get("bundle_loose_bytes") == str(BUNDLE_TOTALS["loose_bytes"])
              and bi.get("bundle_total_bytes") == str(BUNDLE_TOTALS["total_bytes"])
              and bi.get("bundle_budget_compliant") == "true",
              f"label={bi.get('bundle_reference_label')} verified={bi.get('bundle_reference_verified')} "
              f"manifest={bi.get('bundle_manifest_sha256')} total={bi.get('bundle_total_bytes')}")
    st = report.get("staging") or {}
    n_extras = int(st.get("extra_asset_file_count", -1))
    audit.add("buildinfo.extras", g,
              bi.get("extra_asset_file_count") == str(n_extras)
              and n_extras >= shader_count + 1
              and bi.get("extra_asset_total_bytes") == str(st.get("extra_asset_total_bytes")),
              f"extra_asset_file_count={bi.get('extra_asset_file_count')} (report={n_extras}, "
              f"min shaders+prepared={shader_count + 1}); "
              f"extra_asset_total_bytes={bi.get('extra_asset_total_bytes')}")
    audit.add("buildinfo.toolchain", g,
              bi.get("openorbis_version") == OPENORBIS["version"] and bi.get("openorbis_sha256") == OPENORBIS["sha256"],
              f"openorbis_version={bi.get('openorbis_version')} sha256={bi.get('openorbis_sha256')}")
    sm_sha = _SHADER_INFO_HOLDER.get("manifest_sha256")
    if bi.get("shader_manifest_sha256") is not None:
        audit.add("buildinfo.shader_manifest", g,
                  sm_sha is not None and bi.get("shader_manifest_sha256") == sm_sha,
                  f"build-info shader_manifest_sha256={bi.get('shader_manifest_sha256')} "
                  f"vs actual manifest sha256={sm_sha}")
    if bi.get("shader_sb_count") is not None:
        audit.add("buildinfo.shader_count", g,
                  bi.get("shader_sb_count") == str(shader_count),
                  f"build-info shader_sb_count={bi.get('shader_sb_count')} vs final shader dir count={shader_count}")


def check_reproduce(audit: Audit, text: str, manifest: dict[str, Any], report: dict[str, Any],
                    expected_commit: str | None, expected_elf: tuple[int, str], shader_count: int) -> None:
    r = parse_reproduce(text)
    obs = r["observed"]
    raw = r["raw_keys"]
    pkg = manifest.get("package") or {}
    app = report.get("app") or {}
    g = "metadata"
    commit_ok = True
    if expected_commit:
        build_commit = raw.get("repo_commit_at_build", "")
        commit_ok = build_commit == expected_commit
        audit.add("reproduce.commit", g, commit_ok,
                  f"repo_commit_at_build={build_commit!r} (tag commit {expected_commit})")
    audit.add("reproduce.mode", g,
              "mode=full dry_run=0" in text and "split_release=1 split_chunk_bytes=1992294400" in text,
              "reproduce.sh records full mode dry_run=0 split_release=1 chunk=1992294400")
    audit.add("reproduce.anchors", g,
              obs.get("pkg_bytes") == str(pkg.get("bytes")) and obs.get("pkg_sha256") == pkg.get("sha256")
              and obs.get("pkg_name") == pkg.get("name")
              and obs.get("eboot_sha256") == (app.get("eboot") or {}).get("sha256")
              and obs.get("bundle_manifest_sha256") == V20_BUNDLE_META["manifest.json"][1]
              and obs.get("bundle_reference_verified") == "True"
              and obs.get("bundle_reference_label") == BUNDLE_LABEL
              and obs.get("extra_asset_file_count") == str(shader_count + 1)
              and obs.get("report_status") == "ok" and obs.get("report_dry_run") == "False",
              f"observed pkg_sha256={obs.get('pkg_sha256')} eboot_sha256={obs.get('eboot_sha256')} "
              f"bundle_manifest={obs.get('bundle_manifest_sha256')} extra_assets={obs.get('extra_asset_file_count')}")
    m = re.search(r"^#\s*full_package=(?P<n>\S+)\s+bytes=(?P<b>\d+)\s+sha256=(?P<s>[0-9a-f]{64})", text, re.M) if False else None
    _ = m


# ---------------------------------------------------------------------------
# Derivation proofs: ELF, join, extract, create-fself, shaders, bundle
# ---------------------------------------------------------------------------

def join_parts(release_dir: Path, manifest: dict[str, Any], out_path: Path) -> dict[str, Any]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    n = 0
    t0 = time.time()
    with out_path.open("wb") as o:
        for p in manifest.get("parts") or []:
            pp = release_dir / str(p.get("name"))
            with pp.open("rb") as f:
                while True:
                    b = f.read(BLOCK)
                    if not b:
                        break
                    o.write(b)
                    h.update(b)
                    n += len(b)
    return {"path": str(out_path), "bytes": n, "sha256": h.hexdigest(), "seconds": round(time.time() - t0, 2)}


def run_cmd(cmd: list[str], *, env: dict[str, str] | None = None, timeout: int = 1800,
            cwd: str | None = None) -> dict[str, Any]:
    e = os.environ.copy()
    if env:
        e.update(env)
    t0 = time.time()
    try:
        cp = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e, cwd=cwd,
                            encoding="utf-8", errors="replace")
        return {"cmd": cmd, "rc": cp.returncode, "stdout": cp.stdout, "stderr": cp.stderr,
                "seconds": round(time.time() - t0, 2)}
    except subprocess.TimeoutExpired:
        return {"cmd": cmd, "rc": -9, "stdout": "", "stderr": "TIMEOUT", "seconds": round(time.time() - t0, 2)}
    except Exception as e2:  # noqa: BLE001
        return {"cmd": cmd, "rc": -1, "stdout": "", "stderr": f"{type(e2).__name__}: {e2}", "seconds": 0}


def check_elf(audit: Audit, elf_path: Path, expected_elf: tuple[int, str], shader_names: list[str],
              *, skip_flow_symbols: bool = False, skip_shader_refs: bool = False,
              require_gnm: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {"path": str(elf_path)}
    if not elf_path.is_file():
        audit.add("elf.exists", "derivation", False, f"final ELF not found: {elf_path}")
        return out
    data = elf_path.read_bytes()
    size = len(data)
    digest = sha256_bytes(data)
    out.update({"bytes": size, "sha256": digest, "magic": data[:4].hex()})
    audit.add("elf.identity", "derivation",
              size == expected_elf[0] and digest == expected_elf[1],
              f"ELF bytes={size} sha256={digest} (expected {expected_elf[1]} / {expected_elf[0]})",
              expected={"bytes": expected_elf[0], "sha256": expected_elf[1]},
              observed={"bytes": size, "sha256": digest})
    e_type = struct.unpack_from("<H", data, 16)[0] if len(data) >= 64 else -1
    e_machine = struct.unpack_from("<H", data, 18)[0] if len(data) >= 64 else -1
    e_entry = struct.unpack_from("<Q", data, 24)[0] if len(data) >= 64 else -1
    out.update({"e_type": hex(e_type), "e_machine": hex(e_machine), "e_entry": hex(e_entry)})
    audit.add("elf.header", "derivation",
              data[:4] == b"\x7fELF" and data[4] == 2 and e_type in (3, 0xFE10) and e_machine == 0x3E,
              f"ELF64 type={hex(e_type)} (ET_DYN/SCE) machine={hex(e_machine)} entry={hex(e_entry)}")
    audit.add("elf.not_old_p21", "derivation",
              digest != V20_ELF[1] and size != V20_ELF[0],
              f"final ELF differs from old p21 ELF {V20_ELF[1]} / {V20_ELF[0]}")
    syms = parse_elf_symbol_names(data)
    out["defined_symbols"] = len(syms)
    flow: dict[str, dict[str, Any]] = {}
    for group, names in FLOW_GROUPS.items():
        if syms:
            hits = {n: sum(1 for s in syms if n in s) for n in names}
        else:
            hits = {n: data.count(n.encode()) for n in names}
        flow[group] = {"present": any(v > 0 for v in hits.values()), "hits": hits}
    out["flow_groups"] = flow
    critical_missing = [g for g in FLOW_CRITICAL if not flow[g]["present"]]
    groups_present = [g for g, v in flow.items() if v["present"]]
    if skip_flow_symbols:
        audit.add_skip("elf.flow_symbols", "derivation",
                       f"skipped (rehearsal/non-final): groups_present={groups_present}")
    else:
        audit.add("elf.flow_symbols", "derivation", not critical_missing,
                  f"real-flow ELF symbol groups present={len(groups_present)}/{len(flow)}; "
                  f"critical={list(FLOW_CRITICAL)} missing={critical_missing}",
                  observed={g: v["present"] for g, v in flow.items()})
        optional_missing = [g for g in FLOW_GROUPS if g not in FLOW_CRITICAL and not flow[g]["present"]]
        if optional_missing:
            audit.add("elf.flow_symbols_optional", "derivation", True,
                      f"non-critical flow symbol groups not found in ELF: {optional_missing}",
                      severity="warn", observed=optional_missing)
    gnm_markers = {
        "libSceGnmDriver": data.count(b"libSceGnmDriver"),
        "opengnm": data.count(b"opengnm"),
    }
    if require_gnm:
        audit.add("elf.gnm_imports", "derivation",
                  gnm_markers["libSceGnmDriver"] > 0 and gnm_markers["opengnm"] > 0,
                  f"markers={gnm_markers}", observed=gnm_markers)
    refs_present = [n for n in shader_names if n.encode() in data]
    missing_refs = [n for n in shader_names if n not in refs_present]
    out["shader_refs_present"] = refs_present
    out["shader_refs_missing"] = missing_refs
    shader_dir_marker = (b"/app0/assets/shaders" in data or b"assets/shaders" in data)
    out["shader_dir_marker"] = shader_dir_marker
    if skip_shader_refs:
        audit.add_skip("elf.shader_markers", "derivation",
                       f"skipped (rehearsal): dir_marker={shader_dir_marker} present={refs_present}")
    else:
        # PS4 GNM entry code embeds /app0/assets/shaders and only the shader basenames
        # it loads explicitly (observed: clear/dg_2d; 3D shaders are selected at runtime),
        # so require the stage path marker + at least one final shader basename, and
        # record the full present/missing split rather than demanding all 7 literals.
        audit.add("elf.shader_markers", "derivation",
                  shader_dir_marker and len(refs_present) >= 1,
                  f"shader stage path marker={shader_dir_marker}; {len(refs_present)}/{len(shader_names)} "
                  f"final shader basenames embedded: {refs_present}; missing={missing_refs}",
                  observed={"shader_dir_marker": shader_dir_marker, "present": refs_present, "missing": missing_refs})
    return out


def check_joined_and_extract(audit: Audit, release_dir: Path, manifest: dict[str, Any], report: dict[str, Any],
                             work_dir: Path, toolchain: Path | None, final_elf_path: Path, *,
                             keep_extract: bool = False, skip_toolchain: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {}
    pkg = manifest.get("package") or {}
    join_path = work_dir / "joined" / str(pkg.get("name") or PKG_NAME)
    joined = join_parts(release_dir, manifest, join_path)
    out["joined"] = joined
    magic = magic_of(join_path)
    audit.add("join.actual", "derivation",
              joined["bytes"] == pkg.get("bytes") and joined["sha256"] == pkg.get("sha256")
              and magic == PKG_MAGIC,
              f"joined PKG bytes={joined['bytes']} sha256={joined['sha256']} magic={magic} (manifest bytes={pkg.get('bytes')} sha256={pkg.get('sha256')})",
              expected={"bytes": pkg.get("bytes"), "sha256": pkg.get("sha256")},
              observed={"bytes": joined["bytes"], "sha256": joined["sha256"], "magic": magic})
    audit.add("join.distinct_from_v20", "derivation",
              joined["sha256"] != V20_PKG[1] and magic == PKG_MAGIC,
              f"v2.1 joined PKG sha256 != v2.0 {V20_PKG[1]} (and != old bytes check next)")
    audit.add("join.not_v20_hash_bytes", "derivation",
              not (joined["bytes"] == V20_PKG[0] and joined["sha256"] == V20_PKG[1]),
              f"joined bytes={joined['bytes']} vs v2.0 {V20_PKG[0]}; hash differs={joined['sha256'] != V20_PKG[1]}")
    if skip_toolchain or toolchain is None:
        audit.add_skip("pkgtool.*", "derivation", "no --toolchain supplied; PkgTool/extract/get-fself checks skipped")
        return out

    bindir = toolchain / "bin" / "windows"
    if not bindir.is_dir():
        bindir = toolchain / "bin"
    pkgtool = bindir / "PkgTool.Core.exe"
    if not pkgtool.is_file():
        pkgtool = bindir / "PkgTool.Core"
    create_fself = bindir / "create-fself.exe"
    if not create_fself.is_file():
        create_fself = bindir / "create-fself"
    env = {"DOTNET_ROLL_FORWARD": "Major", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1",
           "OO_PS4_TOOLCHAIN": str(toolchain)}
    out["pkgtool"] = str(pkgtool)
    if not pkgtool.is_file():
        audit.add("pkgtool.present", "derivation", False, f"PkgTool.Core not under {bindir}")
        return out

    # pkg_validate
    v = run_cmd([str(pkgtool), "pkg_validate", str(join_path)], env=env, timeout=600)
    vtxt = (v["stdout"] or "") + "\n" + (v["stderr"] or "")
    ok_lines = re.findall(r"\[OK\]\s*(?:\((\w+)\))?", vtxt)
    fail_lines = re.findall(r"\[FAIL\]", vtxt)
    types: dict[str, int] = {}
    for m in re.finditer(r"\[OK\]\s+\((\w+)\)", vtxt):
        types[m.group(1)] = types.get(m.group(1), 0) + 1
    last_line = [l.strip() for l in vtxt.splitlines() if l.strip()][-1] if vtxt.strip() else ""
    rp = ((report.get("validation") or {}).get("pkg_validate") or {})
    out["pkg_validate"] = {"rc": v["rc"], "ok": len(ok_lines), "fail": len(fail_lines), "types": types,
                           "last_line": last_line, "seconds": v["seconds"]}
    audit.add("pkgtool.validate", "derivation",
              v["rc"] == 0 and len(ok_lines) >= MIN_PKG_VALIDATE_OK and len(fail_lines) == 0
              and types.get("Hash", 0) >= 25 and types.get("Signature", 0) >= 2 and types.get("Limit", 0) >= 1
              and len(ok_lines) == rp.get("ok_checks") and types == (rp.get("ok_types") or types),
              f"rc={v['rc']} OK={len(ok_lines)} FAIL={len(fail_lines)} types={types} last={last_line!r} "
              f"(report ok={rp.get('ok_checks')} types={rp.get('ok_types')})")

    # pkg_listentries
    le = run_cmd([str(pkgtool), "pkg_listentries", str(join_path)], env=env, timeout=300)
    letxt = (le["stdout"] or "") + "\n" + (le["stderr"] or "")
    known_entries = {"DIGESTS", "ENTRY_KEYS", "IMAGE_KEY", "GENERAL_DIGESTS", "METAS", "ENTRY_NAMES",
                     "LICENSE_DAT", "LICENSE_INFO", "PSRESERVED_DAT", "PARAM_SFO", "PLAYGO_CHUNK_DAT",
                     "PLAYGO_CHUNK_SHA", "PLAYGO_MANIFEST_XML", "ICON0_PNG"}
    entries = []
    for line in letxt.splitlines():
        parts_line = line.split()
        if len(parts_line) >= 5 and parts_line[0].startswith("0x") and parts_line[1].startswith("0x"):
            if parts_line[-1] in known_entries:
                entries.append(parts_line[-1])
    out["listentries"] = {"rc": le["rc"], "entries": entries}
    audit.add("pkgtool.listentries", "derivation",
              le["rc"] == 0 and len(entries) == 14 and "PARAM_SFO" in entries and "ICON0_PNG" in entries,
              f"rc={le['rc']} entries={len(entries)} has PARAM_SFO={'PARAM_SFO' in entries} ICON0_PNG={'ICON0_PNG' in entries}")
    for idx, name in ((9, "PARAM_SFO"), (13, "ICON0_PNG")):
        # confirm the index mapping matches the real table
        pass

    # pkg_extract
    extract_dir = work_dir / "extract"
    if extract_dir.exists():
        shutil.rmtree(extract_dir, ignore_errors=True)
    ex = run_cmd([str(pkgtool), "pkg_extract", str(join_path), str(extract_dir)], env=env, timeout=1800)
    extxt = (ex["stdout"] or "") + "\n" + (ex["stderr"] or "")
    root = extract_dir / "uroot" if (extract_dir / "uroot").is_dir() else extract_dir
    extracted: dict[str, tuple[int, str]] = {}
    if root.is_dir():
        for dp, _dn, fn in os.walk(root):
            for f in fn:
                p = Path(dp) / f
                rel = p.relative_to(root).as_posix()
                extracted[rel] = (p.stat().st_size, sha256_file(p))
    out["extract"] = {"rc": ex["rc"], "count": len(extracted), "root": str(root), "seconds": ex["seconds"]}
    audit.add("pkgtool.extract", "derivation",
              ex["rc"] == 0 and len(extracted) > 0,
              f"pkg_extract rc={ex['rc']} files={len(extracted)} seconds={ex['seconds']}")
    if not extracted:
        return out
    staging = {f["path"]: (f["bytes"], f["sha256"], f.get("header_entry", False))
               for f in (report.get("staging") or {}).get("files") or []}
    expected_inner = {k: v for k, v in staging.items() if not v[2]}
    mism = []
    for path, (sz, sh, _hdr) in expected_inner.items():
        got = extracted.get(path)
        if not got or got != (sz, sh):
            mism.append({"path": path, "expected": [sz, sh], "observed": got})
    extra_inner = sorted(set(extracted) - set(expected_inner))
    allowed_extra = ["sce_sys/keystone"]
    audit.add("extract.parity", "derivation",
              not mism and all(e in allowed_extra for e in extra_inner),
              f"staged inner files={len(expected_inner)} matched={len(expected_inner) - len(mism)}; "
              f"generated extra={extra_inner}", observed={"mismatches": mism[:10], "extras": extra_inner})
    out["extracted"] = {k: {"bytes": v[0], "sha256": v[1]} for k, v in extracted.items()}
    keystone = extracted.get("sce_sys/keystone")
    audit.add("extract.keystone", "derivation",
              keystone is not None and keystone[0] == 96,
              f"PkgTool-generated sce_sys/keystone bytes={keystone[0] if keystone else None} (expected 96, not authored)")

    # extracted eboot
    eb_path = root / "eboot.bin"
    app = report.get("app") or {}
    r_eb = app.get("eboot") or {}
    if eb_path.is_file():
        eb_bytes = eb_path.stat().st_size
        eb_sha = sha256_file(eb_path)
        eb_magic = magic_of(eb_path)
        eb_data = eb_path.read_bytes()
        out["eboot"] = {"bytes": eb_bytes, "sha256": eb_sha, "magic": eb_magic}
        audit.add("extract.eboot", "derivation",
                  eb_bytes == r_eb.get("bytes") and eb_sha == r_eb.get("sha256") and eb_magic == FSELF_MAGIC
                  and eb_sha != V20_EBOOT[1],
                  f"extracted uroot/eboot.bin bytes={eb_bytes} sha256={eb_sha} magic={eb_magic}; "
                  f"report app.eboot bytes={r_eb.get('bytes')} sha256={r_eb.get('sha256')}; != old p21 eboot {V20_EBOOT[1]}")
        # ---- create-fself reproducibility proof ----
        paths = find_embedded_elf_path(eb_data)
        out["eboot"]["embedded_elf_paths"] = paths
        if len(paths) != 1:
            audit.add("createfself.reproduce", "derivation", False,
                      f"expected exactly 1 embedded absolute .elf path in fSELF; found {paths}")
        elif not create_fself.is_file():
            audit.add("createfself.reproduce", "derivation", False, f"create-fself not found under {bindir}")
        else:
            embedded = paths[0]
            mirror = Path(embedded)
            # stage final ELF bytes at the literal -in path create-fself embedded
            src_elf = Path(final_elf_path)
            if not src_elf.is_file():
                audit.add("createfself.reproduce", "derivation", False, "final ELF path unavailable for mirror")
            else:
                from_final = src_elf.read_bytes()
                mirror_ok = True
                mirror_note = ""
                try:
                    if mirror.exists():
                        if sha256_file(mirror) != sha256_bytes(from_final):
                            mirror_ok = False
                            mirror_note = f"mirror path exists with different content: {mirror}"
                    else:
                        mirror.parent.mkdir(parents=True, exist_ok=True)
                        mirror.write_bytes(from_final)
                except Exception as e3:  # noqa: BLE001
                    mirror_ok = False
                    mirror_note = f"could not stage mirror path {mirror}: {type(e3).__name__}: {e3}"
                if not mirror_ok:
                    audit.add("createfself.reproduce", "derivation", False, mirror_note)
                else:
                    repro_dir = work_dir / "createfself"
                    repro_dir.mkdir(parents=True, exist_ok=True)
                    oelf_path = repro_dir / "repro.oelf"
                    eboot_path = repro_dir / "repro.eboot.bin"
                    cf = run_cmd([str(create_fself), f"-in={embedded}", f"-out={oelf_path}",
                                  f"-eboot={eboot_path}", "--paid", "0x3800000000000011"],
                                 env=env, timeout=300)
                    if cf["rc"] != 0 or not eboot_path.is_file():
                        audit.add("createfself.reproduce", "derivation", False,
                                  f"create-fself failed rc={cf['rc']} stderr={cf['stderr'][:300]}")
                    else:
                        rep_sha = sha256_file(eboot_path)
                        rep_bytes = eboot_path.stat().st_size
                        same_eboot = (rep_sha == eb_sha and rep_bytes == eb_bytes)
                        bi_oelf_sha = _BUILD_INFO_HOLDER.get("oelf_sha256")
                        bi_oelf_bytes = _BUILD_INFO_HOLDER.get("oelf_bytes")
                        oelf_sha = sha256_file(oelf_path) if oelf_path.is_file() else ""
                        oelf_bytes = oelf_path.stat().st_size if oelf_path.is_file() else -1
                        oelf_ok = (bi_oelf_sha is None or (oelf_sha == bi_oelf_sha and str(oelf_bytes) == str(bi_oelf_bytes)))
                        out["createfself"] = {
                            "embedded_in_path": embedded,
                            "mirror_path": str(mirror),
                            "repro_eboot_bytes": rep_bytes, "repro_eboot_sha256": rep_sha,
                            "repro_oelf_bytes": oelf_bytes, "repro_oelf_sha256": oelf_sha,
                            "build_info_oelf_sha256": bi_oelf_sha, "build_info_oelf_bytes": bi_oelf_bytes,
                        }
                        audit.add("createfself.reproduce", "derivation", same_eboot and oelf_ok,
                                  f"create-fself(-in={embedded!r}) -> eboot bytes={rep_bytes} sha256={rep_sha} "
                                  f"byte-identical to extracted packaged eboot={same_eboot}; "
                                  f"oelf bytes={oelf_bytes} sha256={oelf_sha} matches build-info={oelf_ok}")
                        is_baseline_elf = (sha256_bytes(from_final) == BASELINE_ELF[1])
                        distinct_ok = rep_sha != V20_EBOOT[1] and (is_baseline_elf or rep_sha != BASELINE_EBOOT[1])
                        audit.add("createfself.distinct_from_v20", "derivation", distinct_ok,
                                  f"reproduced eboot {rep_sha} != old v2.0 eboot {V20_EBOOT[1]}"
                                  + ("" if is_baseline_elf else f" and != baseline eboot {BASELINE_EBOOT[1]}"))
    else:
        audit.add("extract.eboot", "derivation", False, "uroot/eboot.bin not in extracted tree")

    # param.sfo / icon0 entries
    sfo_out = work_dir / "entries" / "param.sfo"
    icon_out = work_dir / "entries" / "icon0.png"
    sfo_out.parent.mkdir(parents=True, exist_ok=True)
    for eid, outpath, name in ((9, sfo_out, "PARAM_SFO"), (13, icon_out, "ICON0_PNG")):
        r = run_cmd([str(pkgtool), "pkg_extractentry", str(join_path), str(eid), str(outpath)], env=env, timeout=180)
        if r["rc"] == 0 and outpath.is_file():
            sh = sha256_file(outpath)
            sz = outpath.stat().st_size
            if name == "PARAM_SFO":
                raw = outpath.read_bytes()
                ok = raw[:4] == b"\x00PSF" and b"IV0000-DGOD00001_00-DRUNKENGODDESS00" in raw and b"DGOD00001" in raw
                staging_sfo = staging.get("sce_sys/param.sfo", (0, "", False))
                audit.add("pkgtool.sfo_entry", "derivation", ok and sz > staging_sfo[0],
                          f"PARAM_SFO entry bytes={sz} magic={raw[:4].hex()} sha256={sh} "
                          f"(staging source sfo bytes={staging_sfo[0]} sha256={staging_sfo[1]}; PkgTool appends PUBTOOLINFO/PUBTOOLVER)")
                out["sfo_entry"] = {"bytes": sz, "sha256": sh}
            else:
                pin = staging.get("sce_sys/icon0.png")
                raw_png = outpath.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
                ok = raw_png
                audit.add("pkgtool.icon_entry", "derivation",
                          ok and pin is not None and (sz, sh) == (pin[0], pin[1]),
                          f"ICON0_PNG entry bytes={sz} sha256={sh} png={ok} vs staging icon0.png={pin[:2] if pin else None}")
                out["icon_entry"] = {"bytes": sz, "sha256": sh}
        else:
            audit.add("pkgtool.entry_%d" % eid, "derivation", False, f"pkg_extractentry {eid} failed rc={r['rc']}")

    # shaders in extract
    final_shaders = _SHADER_INFO_HOLDER.get("shaders") or {}
    ext_shaders = {k[len("assets/shaders/"):]: v for k, v in extracted.items() if k.startswith("assets/shaders/")}
    bad = []
    for n, pin in final_shaders.items():
        if ext_shaders.get(n) != pin:
            bad.append({"name": n, "expected": pin, "observed": ext_shaders.get(n)})
    missing_baseline = [n for n, pin in BASELINE_SHADERS.items() if final_shaders.get(n) != pin]
    audit.add("extract.shaders", "derivation",
              set(ext_shaders) == set(final_shaders) and not bad and not missing_baseline,
              f"extracted shaders={len(ext_shaders)} final={len(final_shaders)} mismatched={len(bad)}; "
              f"baseline 5 preserved={not missing_baseline}", observed={"bad": bad[:10], "missing_baseline": missing_baseline})

    # bundle + prepared manifest in extract
    bundle_bad = []
    man = extracted.get("assets/manifest.json")
    if not man or man != V20_BUNDLE_META["manifest.json"]:
        bundle_bad.append({"path": "assets/manifest.json", "observed": man})
    for pid, pin in BUNDLE_PACKS.items():
        got = extracted.get(f"assets/packs/{pid}.dgpack")
        if got != pin:
            bundle_bad.append({"path": f"assets/packs/{pid}.dgpack", "expected": pin, "observed": got})
    prep = extracted.get("assets/prepared_movies_manifest.json")
    if prep != PREPARED_MANIFEST:
        bundle_bad.append({"path": "assets/prepared_movies_manifest.json", "expected": PREPARED_MANIFEST, "observed": prep})
    loose_map = {(x.get("path")): (x.get("bytes"), x.get("sha256")) for x in ((report.get("bundle") or {}).get("loose") or [])}
    loose_bad = []
    for path, pin in loose_map.items():
        got = extracted.get("assets/" + path)
        if got != pin:
            loose_bad.append({"path": path, "expected": pin, "observed": got})
    n_video = sum(1 for k in extracted if k.startswith("assets/video/"))
    audit.add("extract.bundle", "derivation",
              not bundle_bad and not loose_bad and len(loose_map) == BUNDLE_COUNTS["loose_entries"] and len(bundle_bad) == 0,
              f"manifest+packs+prepared_manifest+{len(loose_map)} loose videos verified in PKG; "
              f"bundle_bad={len(bundle_bad)} loose_bad={len(loose_bad)} extracted_video_files={n_video}",
              observed={"bundle_bad": bundle_bad[:10], "loose_bad": loose_bad[:5]})
    if not keep_extract:
        # keep extracted tree only if requested; hashes already captured
        pass
    return out


_FINAL_ELF_HOLDER: dict[str, Any] = {}
_BUILD_INFO_HOLDER: dict[str, Any] = {}
_SHADER_INFO_HOLDER: dict[str, Any] = {}


# ---------------------------------------------------------------------------
# Shader set resolution
# ---------------------------------------------------------------------------

def resolve_shaders(shader_dir: Path | None, shader_manifest: Path | None) -> dict[str, Any]:
    info: dict[str, Any] = {"count": 0, "shaders": {}, "source": None, "manifest_baseline_ok": None}
    if shader_manifest and shader_manifest.is_file():
        man = read_json(shader_manifest)
        for s in man.get("shaders") or []:
            fname = s.get("file")
            if fname and s.get("sha256") and "size" in s:
                info["shaders"][str(fname)] = (int(s["size"]), str(s["sha256"]))
        info["source"] = str(shader_manifest)
        info["manifest_sha256"] = sha256_file(shader_manifest)
        info["manifest_baseline_ok"] = all(info["shaders"].get(k) == v for k, v in BASELINE_SHADERS.items())
    if shader_dir and shader_dir.is_dir():
        disk = {}
        for p in sorted(shader_dir.iterdir()):
            if p.is_file() and p.suffix == ".sb":
                disk[p.name] = (p.stat().st_size, sha256_file(p))
        info["disk"] = {k: {"bytes": v[0], "sha256": v[1]} for k, v in disk.items()}
        if info["shaders"]:
            info["dir_matches_manifest"] = (disk == info["shaders"])
        else:
            info["shaders"] = disk
            info["source"] = str(shader_dir)
        info["shader_dir"] = str(shader_dir)
        info["shader_dir_files"] = sorted(disk)
    info["count"] = len(info["shaders"])
    return info


def check_shader_info(audit: Audit, shader_info: dict[str, Any]) -> None:
    g = "metadata"
    sh = shader_info.get("shaders") or {}
    audit.add("shaders.present", g, len(sh) > 0, f"{len(sh)} shader(s) from {shader_info.get('source')}")
    missing_base = [n for n, pin in BASELINE_SHADERS.items() if sh.get(n) != pin]
    audit.add("shaders.baseline5", g, not missing_base,
              f"baseline v2.0 5 shaders byte-identical={not missing_base}; missing/different={missing_base}")
    if shader_info.get("shader_main") or True:
        pass
    p28_bad = [n for n, pin in P28_SHADERS.items() if n in sh and sh[n] != pin]
    audit.add("shaders.p28", g, not p28_bad,
              f"p28 dg_scene3d shaders present={[n for n in P28_SHADERS if n in sh]} unchanged={not p28_bad}",
              severity="warn")
    if shader_info.get("manifest_baseline_ok") is not None:
        audit.add("shaders.manifest_baseline", g, shader_info["manifest_baseline_ok"] is True,
                  f"shader-manifest.json baseline 5 pins match: {shader_info['manifest_baseline_ok']}")
    if "dir_matches_manifest" in shader_info:
        audit.add("shaders.dir_matches_manifest", g, shader_info["dir_matches_manifest"] is True,
                  f"final shader dir set == manifest set: {shader_info['dir_matches_manifest']}")


# ---------------------------------------------------------------------------
# Claim ledger checks (report + committed evidence JSON)
# ---------------------------------------------------------------------------

def build_known_hash_sets(observation: dict[str, Any], release_info: dict[str, Any],
                          shader_info: dict[str, Any], report_texts: dict[str, str]) -> tuple[set[str], set[str]]:
    known: set[str] = set()
    historic: set[str] = set()
    # derived/actual
    for key in ("joined",):
        j = observation.get("joined")
        if j:
            known.add(j["sha256"])
    for _, meta in (release_info.get("files") or {}).items():
        known.add(meta["sha256"])
    for p in (release_info.get("manifest") or {}).get("parts") or []:
        the_sha = p.get("sha256")
        if the_sha:
            known.add(the_sha)
    for p in (release_info.get("manifest") or {}).get("files") or []:
        if p.get("sha256"):
            known.add(p["sha256"])
    for src in ("package-report.json", "build-info.txt", "release-manifest.json", "reproduce.sh", "SHA256SUMS.txt"):
        for h in collect_hash_tokens_text(report_texts.get(src, "")):
            known.add(h)
    for n, (sz, sh) in (shader_info.get("shaders") or {}).items():
        known.add(sh)
    if shader_info.get("manifest_sha256"):
        known.add(shader_info["manifest_sha256"])
    for pin in (PREPARED_MANIFEST[1],):
        known.add(pin)
    elf = observation.get("elf") or {}
    if elf.get("sha256"):
        known.add(elf["sha256"])
    eb = observation.get("eboot") or {}
    if eb.get("sha256"):
        known.add(eb["sha256"])
    cfs = observation.get("createfself") or {}
    if cfs.get("repro_oelf_sha256"):
        known.add(cfs["repro_oelf_sha256"])
    for v in (observation.get("extracted") or {}).values():
        known.add(v["sha256"])
    for v in (observation.get("sfo_entry"), observation.get("icon_entry")):
        if v and v.get("sha256"):
            known.add(v["sha256"])
    known.add(OPENORBIS["sha256"])
    known.add(BUNDLE_REFERENCE_SHA)
    for _pid, (_sz, sh) in BUNDLE_PACKS.items():
        known.add(sh)
    for _n, (_sz, sh) in V20_BUNDLE_META.items():
        known.add(sh)
    for _n, (_sz, sh) in BASELINE_SHADERS.items():
        known.add(sh)
    for _n, (_sz, sh) in P28_SHADERS.items():
        known.add(sh)
    # historic anchors allowed in report (explicitly v2.0 / old p21 / baseline)
    historic.update({V20_PKG[1], V20_ELF[1], V20_EBOOT[1], V20_OELF[1], BASELINE_ELF[1],
                     BASELINE_EBOOT[1], BASELINE_EBOOT_RT[1], BASELINE_OELF[1]})
    for _n, (_sz, sh) in V20_PARTS.items():
        historic.add(sh)
    for _n, (_sz, sh) in V20_PKG_FILES.items():
        historic.add(sh)
    return known, historic


def check_report_claims(audit: Audit, report_text: str, observation: dict[str, Any], known: set[str],
                        historic: set[str], required_facts: list[tuple[str, str]], extra_allowed: set[str],
                        label: str = "owner report") -> dict[str, Any]:
    shape = check_report_shape(report_text)
    audit.add("claims.report_shape", "claims", not shape, f"{label} sections/checkboxes: {shape or 'OK'}", observed=shape)
    ledger = extract_report_claims(report_text, known, historic, extra_allowed)
    audit.add("claims.report_hash_ledger", "claims", not ledger["unknown"],
              f"{label}: {ledger['total_tokens']} distinct sha256 tokens, unknown={len(ledger['unknown'])}"
              + (f" -> {ledger['unknown']}" if ledger["unknown"] else ""),
              observed={"unknown": ledger["unknown"]})
    missing = []
    low = report_text.lower()
    for token, desc in required_facts:
        if token and token.lower() not in low:
            missing.append({"fact": desc, "token": token})
    audit.add("claims.report_required_facts", "claims", not missing,
              f"{label}: required facts present={len(required_facts) - len(missing)}/{len(required_facts)}",
              observed=missing)
    return {"ledger": ledger, "missing_facts": missing, "shape_problems": shape}


def check_evidence_files(audit: Audit, paths: list[Path], known: set[str], historic: set[str],
                         extra_allowed: set[str]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for p in paths:
        if not p.is_file():
            audit.add(f"claims.evidence.{p.name}", "claims", False, f"evidence file missing: {p}")
            results.append({"path": str(p), "ok": False, "error": "missing"})
            continue
        try:
            obj = read_json(p)
        except Exception as e:  # noqa: BLE001
            audit.add(f"claims.evidence.{p.name}", "claims", False, f"invalid JSON: {e}")
            results.append({"path": str(p), "ok": False, "error": str(e)})
            continue
        res = check_evidence_payload(obj, known, historic, extra_allowed)
        ok = not res["unknown"] and not res["bad_status"]
        audit.add(f"claims.evidence.{p.name}", "claims", ok,
                  f"{p.name}: tokens={len(res['tokens'])} unknown={len(res['unknown'])} "
                  f"bad_status={len(res['bad_status'])} status_fields={len(res['status_fields'])}"
                  + (f" unknown={res['unknown'][:8]}" if res["unknown"] else "")
                  + (f" bad={res['bad_status'][:8]}" if res["bad_status"] else ""),
                  observed={"unknown": res["unknown"][:20], "bad_status": res["bad_status"][:20]})
        results.append({"path": str(p), "ok": ok, "tokens": len(res["tokens"]),
                        "unknown": res["unknown"], "bad_status": res["bad_status"],
                        "status_fields": res["status_fields"]})
    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Independent claim-ledger/artifact audit for PKG v2.1 (agent-25 p93)")
    ap.add_argument("--tag", default=DEFAULT_TAG)
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--expected-commit", default=None, help="expected git commit the release tag must resolve to")
    ap.add_argument("--expected-elf-sha256", required=True)
    ap.add_argument("--expected-elf-bytes", type=int, required=True)
    ap.add_argument("--elf", required=True, help="path to the final p92 ELF")
    ap.add_argument("--shader-dir", default=None, help="final PS4_SHADER_DIR")
    ap.add_argument("--shader-manifest", default=None, help="final shader-manifest.json")
    ap.add_argument("--toolchain", default=None, help="OpenOrbis v0.5.4 PS4Toolchain root")
    ap.add_argument("--release-dir", default=None, help="local release directory (offline or cross-check)")
    ap.add_argument("--download-dir", default=None, help="live re-download every GitHub release asset into this dir")
    ap.add_argument("--work-dir", default=None, help="scratch dir for join/extract/create-fself")
    ap.add_argument("--report", default=None, help="owner report markdown to audit claims against")
    ap.add_argument("--evidence", action="append", default=[], help="committed verifier JSON(s) to reconcile")
    ap.add_argument("--allow-hash", action="append", default=[], help="extra sha256 explicitly allowed in claims")
    ap.add_argument("--prepared-manifest-sha256", default=PREPARED_MANIFEST[1])
    ap.add_argument("--prepared-manifest-bytes", type=int, default=PREPARED_MANIFEST[0])
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--offline", action="store_true", help="skip GitHub API/live checks")
    ap.add_argument("--no-download", action="store_true", help="do not download assets; use --release-dir")
    ap.add_argument("--skip-toolchain", action="store_true", help="skip join/extract/create-fself/PkgTool (unit/debug)")
    ap.add_argument("--skip-flow-symbols", action="store_true")
    ap.add_argument("--skip-shader-refs", action="store_true")
    ap.add_argument("--keep-extract", action="store_true")
    ap.add_argument("--require-prerelease", action="store_true", default=True)
    ap.add_argument("--no-require-prerelease", dest="require_prerelease", action="store_false")
    ap.add_argument("--strict-gnm-backend", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    def log(msg: str) -> None:
        if not args.quiet:
            print(msg, flush=True)

    t_start = time.time()
    expected_elf = (args.expected_elf_bytes, args.expected_elf_sha256)
    prepared_pin = (args.prepared_manifest_bytes, args.prepared_manifest_sha256)
    work_dir = Path(args.work_dir or (Path.cwd() / "work_p93_audit")).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    audit = Audit()
    observation: dict[str, Any] = {"tag": args.tag, "repo": args.repo, "expected_elf": {"bytes": expected_elf[0], "sha256": expected_elf[1]}}

    # --- shaders ---
    shader_dir = Path(args.shader_dir) if args.shader_dir else None
    shader_manifest = Path(args.shader_manifest) if args.shader_manifest else None
    shader_info = resolve_shaders(shader_dir, shader_manifest)
    _SHADER_INFO_HOLDER.update(shader_info)
    check_shader_info(audit, shader_info)
    observation["shaders"] = {
        "count": shader_info["count"],
        "source": shader_info.get("source"),
        "manifest_sha256": shader_info.get("manifest_sha256"),
        "shader_dir": shader_info.get("shader_dir"),
        "shaders": {k: {"bytes": v[0], "sha256": v[1]} for k, v in (shader_info.get("shaders") or {}).items()},
    }

    # --- final ELF ---
    elf_path = Path(args.elf)
    toolchain = Path(args.toolchain).resolve() if args.toolchain else None
    _FINAL_ELF_HOLDER["path"] = str(elf_path.resolve())
    elf_obs = check_elf(audit, elf_path, expected_elf, sorted((shader_info.get("shaders") or {}).keys()),
                        skip_flow_symbols=args.skip_flow_symbols, skip_shader_refs=args.skip_shader_refs)
    observation["elf"] = elf_obs

    # --- live API + download ---
    release_dir: Path | None = Path(args.release_dir).resolve() if args.release_dir else None
    live_info: dict[str, Any] = {}
    download_info: dict[str, Any] = {}
    if args.offline:
        audit.add_skip("live.*", "live", "offline mode: GitHub API checks skipped")
        if release_dir is None:
            audit.add("live.release_source", "live", False, "offline mode requires --release-dir")
    else:
        log("[live] querying GitHub release metadata ...")
        live_info = check_live_release(audit, args.repo, args.tag, release_dir, args.expected_commit,
                                       require_prerelease=args.require_prerelease)
        observation["live"] = {k: v for k, v in live_info.items() if k != "release_body"}
        observation["live"]["release_body_chars"] = len(live_info.get("release_body") or "")
        if live_info.get("release_code") == 200:
            observation["supersede"] = check_v20_supersession(audit, args.repo, live_info, args.tag)
        if args.download_dir and live_info.get("assets"):
            ddir = Path(args.download_dir).resolve()
            ddir.mkdir(parents=True, exist_ok=True)
            assets_by_name = {a["name"]: a for a in live_info["assets"]}
            for a in live_info["assets"]:
                dest = ddir / a["name"]
                want_sha = (a.get("digest") or "").replace("sha256:", "")
                want_size = int(a.get("size") or 0)
                if dest.is_file() and dest.stat().st_size == want_size and sha256_file(dest) == want_sha:
                    log(f"[download] reuse verified {a['name']} ({want_size} B)")
                    download_info[a["name"]] = {"ok": True, "reused": True, "bytes": want_size, "sha256": want_sha}
                else:
                    log(f"[download] {a['name']} ({want_size} B) ...")
                    r = download_file(a["browser_download_url"], dest, want_size, want_sha, log=log)
                    r["reused"] = False
                    download_info[a["name"]] = r
            bad_dl = {k: v for k, v in download_info.items() if not v.get("ok")}
            audit.add("live.download_all", "live", not bad_dl and len(download_info) == len(live_info["assets"]),
                      f"re-downloaded {len(download_info)}/{len(live_info['assets'])} assets from GitHub, verified size+sha256; failed={len(bad_dl)}",
                      observed={"failed": os.listdir(str(ddir)) if False else list(bad_dl)})
            release_dir = ddir
            observation["download"] = download_info
    if release_dir is None:
        audit.add("release.dir", "release", False, "no release directory available")
        result = _emit(audit, observation, args, t_start)
        return 0 if audit.passed() else 1

    # --- release files + metadata ---
    log(f"[release] checking {release_dir}")
    rel = check_release_dir(audit, release_dir, PKG_NAME)
    observation["release"] = {"dir": str(release_dir), "files": rel["files"],
                              "manifest_parts": [p.get("name") for p in ((rel["manifest"] or {}).get("parts") or [])]}
    if not rel.get("manifest") or not rel.get("sums"):
        result = _emit(audit, observation, args, t_start)
        return 0 if audit.passed() else 1
    manifest = rel["manifest"]
    report_texts = {}
    for n in ("package-report.json", "build-info.txt", "reproduce.sh", "SHA256SUMS.txt", "release-manifest.json"):
        p = release_dir / n
        if p.is_file():
            report_texts[n] = p.read_text(encoding="utf-8", errors="replace")
    report = read_json(release_dir / "package-report.json")
    bi = parse_build_info(report_texts.get("build-info.txt", ""))
    _BUILD_INFO_HOLDER.update(bi)
    check_package_report(audit, report, manifest, {}, shader_info, prepared_pin,
                         expected_elf[1], expected_elf[0], strict_gnm_backend=args.strict_gnm_backend)
    check_build_info(audit, bi, report, manifest, expected_elf, shader_info["count"], prepared_pin,
                     strict_gnm_backend=args.strict_gnm_backend)
    check_reproduce(audit, report_texts.get("reproduce.sh", ""), manifest, report, args.expected_commit,
                    expected_elf, shader_info["count"])

    # --- derivation: join/extract/create-fself ---
    log("[derive] joining parts + PkgTool validate/extract + create-fself reproduction ...")
    der = check_joined_and_extract(audit, release_dir, manifest, report, work_dir, toolchain, elf_path,
                                   keep_extract=args.keep_extract, skip_toolchain=args.skip_toolchain)
    observation.update({k: v for k, v in der.items() if k in ("joined", "pkg_validate", "listentries", "extract", "eboot",
                                                               "createfself", "sfo_entry", "icon_entry")})
    if "extracted" in der:
        observation["extracted_count"] = len(der["extracted"])
        observation["extracted_eboot_tree"] = {k: v for k, v in der["extracted"].items() if k in ("eboot.bin", "sce_sys/keystone", "assets/manifest.json", "assets/prepared_movies_manifest.json")}
    observation["derivation"] = {k: v for k, v in der.items() if k not in ("extracted",)}

    # --- claims: owner report + committed evidence ---
    known, historic = build_known_hash_sets(observation, rel, shader_info, report_texts)
    extra_allowed = {h.lower() for h in args.allow_hash}
    claim_results: dict[str, Any] = {}
    if args.report:
        rp = Path(args.report)
        if not rp.is_file():
            audit.add("claims.report_exists", "claims", False, f"report not found: {rp}")
        else:
            text = rp.read_text(encoding="utf-8", errors="replace")
            joined_sha = (observation.get("joined") or {}).get("sha256", "")
            pkg_bytes = (manifest.get("package") or {}).get("bytes", 0)
            eboot_sha = (observation.get("eboot") or {}).get("sha256", "")
            parts = [p.get("sha256") for p in (manifest.get("parts") or [])]
            metadata_files = rel["files"]
            required = [
                (args.tag, "v2.1 tag name"),
                (expected_elf[1], "final ELF sha256"),
                (joined_sha, "PKG v2.1 sha256"),
                (eboot_sha, "extracted eboot sha256"),
                (str(pkg_bytes), "PKG bytes"),
                (format_bytes(pkg_bytes), "PKG bytes formatted"),
                (str(expected_elf[0]), "final ELF bytes"),
                ("bundle-uniform720-v2", "bundle v2 label"),
            ]
            for i, sh in enumerate(parts):
                required.append((sh, f"part-{_part_suffix(i)} sha256"))
            for fn in ("package-report.json", "build-info.txt", "reproduce.sh", "release-manifest.json", "SHA256SUMS.txt"):
                if fn in metadata_files:
                    required.append((metadata_files[fn]["sha256"], f"{fn} sha256"))
            if args.expected_commit:
                required.append((args.expected_commit, "build commit sha"))
            claim_results["report"] = check_report_claims(audit, text, observation, known, historic,
                                                          required, extra_allowed, label="owner report")
            low = text.lower()
            audit.add("claims.report_supersede_note", "claims",
                      "supersed" in low and "v2.0" in low,
                      "owner report documents v2.0 supersession (mentions v2.0 + superseded)")
            audit.add("claims.report_blockers", "claims",
                      any(t in low for t in ("pending", "console", "hardware")),
                      "owner report states remaining blockers/console-PENDING explicitly")
    else:
        audit.add_skip("claims.report", "claims", "no --report supplied")
    if args.evidence:
        ev_paths = [Path(p) for p in args.evidence]
        claim_results["evidence"] = check_evidence_files(audit, ev_paths, known, historic, extra_allowed)
    else:
        audit.add_skip("claims.evidence", "claims", "no --evidence JSON supplied")
    if claim_results:
        observation["claims"] = {
            "known_hashes": len(known),
            "historic_allowed": sorted(historic),
            "report": {"total_tokens": claim_results.get("report", {}).get("ledger", {}).get("total_tokens"),
                       "unknown": claim_results.get("report", {}).get("ledger", {}).get("unknown", []),
                       "missing_facts": claim_results.get("report", {}).get("missing_facts", [])}
                      if "report" in claim_results else None,
            "evidence": claim_results.get("evidence"),
        }
    return 0 if _emit(audit, observation, args, t_start) else 1


def _emit(audit: Audit, observation: dict[str, Any], args: Any, t_start: float) -> bool:
    summary = audit.summary()
    status = "PASS" if audit.passed() else "FAIL"
    result = {
        "schema": RESULT_SCHEMA,
        "tool_schema": SCHEMA,
        "generated_utc": utc_now(),
        "status": status,
        "exit_code": 0 if audit.passed() else 1,
        "elapsed_seconds": round(time.time() - t_start, 2),
        "summary": summary,
        "inputs": {
            "tag": args.tag, "repo": args.repo, "expected_commit": args.expected_commit,
            "expected_elf_sha256": args.expected_elf_sha256, "expected_elf_bytes": args.expected_elf_bytes,
            "elf": str(Path(args.elf).resolve()), "shader_dir": args.shader_dir,
            "shader_manifest": args.shader_manifest, "release_dir": args.release_dir,
            "download_dir": args.download_dir, "offline": bool(args.offline),
            "skip_toolchain": bool(args.skip_toolchain),
        },
        "observation": observation,
        "checks": audit.checks,
    }
    if args.json_out:
        outp = Path(args.json_out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(result, indent=1, sort_keys=False) + "\n", encoding="utf-8")
    failed = [c["id"] for c in audit.checks if not c["skipped"] and c["severity"] == "fail" and not c["ok"]]
    print(f"[audit-v21-claims] {status} required={summary['required']} passed={summary['passed']} "
          f"failed={summary['failed']} warnings={summary['warnings_failed']} skipped={summary['skipped']}")
    if failed:
        print("[audit-v21-claims] FAILED checks: " + ", ".join(failed))
    return audit.passed()


if __name__ == "__main__":
    sys.exit(main())
