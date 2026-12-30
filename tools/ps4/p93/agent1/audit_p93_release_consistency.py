#!/usr/bin/env python3
"""p93 release packaging / documentation consistency audit (agent-1 helper).

Fail-closed, stdlib-only auditor for the final ``ps4-fake-pkg-v2.1`` release
report (``reports/tasks/p93.md``) and the committed release evidence under
``reports/evidence/p93/``.

What it enforces (WAVE 5 + user directives 2026-12-30 19:02Z / 19:35Z):

* ``reports/tasks/p93.md`` exists, has the required report shape, exact
  commands, hashes/bytes, the v2.0 supersession note and explicit remaining
  blockers (console/hardware PENDING; no hardware PASS claimed).
* The final PKG is delivered as ONE single full ``.pkg`` file via a >3 GiB
  host (not split parts); delivery metadata (sha256/bytes/md5/url/label) is
  committed and is consistent with ``build-info.txt``, the p30 artifact-mode
  verifier JSON, the live re-download verifier JSON, and the report.
* ``release-manifest.json`` / ``SHA256SUMS.txt`` do not describe split parts
  and the metadata file hashes match the committed evidence files.
* Staging shape is runtime-complete: 321 extras, the 3 boot-required
  ``/app0`` files pinned by SHA-256, the 7 GNM shaders / shader-manifest
  ``8cfd506e...``, and the stale action-policy movie manifest
  ``1df0c144...`` is not the staged manifest.
* Embedded ELF is one of the declared final p92 GNM-ON ELFs
  (``be81fbd2...`` 8,424,520 B or ``277b75e1...`` 8,422,760 B) and never a
  rejected/stale ELF (v2.0 ``796913c1...``, auto-flow ``931aa31a``,
  ``d6942f9a...``, rehearsal ``abc48516...``). The final PKG is never a
  superseded/stale PKG identity (v2.0 ``9fa31ab5...``, old split candidate
  ``50899a05...``, interim ``6c411665...``, 318-extra candidate ``625189d9...``,
  rehearsal ``d2711b85...``) and never carries a ``TEST-INCOMPLETE`` label.
* Every 64-hex SHA-256 token in the report is traceable to a committed evidence
  file under ``reports/evidence/p93/`` (or a known pinned constant / the final
  delivery metadata). Unknown tokens fail.

Exit codes:
  0  PASS              all blocking checks pass (final artifact verified)
  1  FAIL              at least one blocking contradiction/defect
  5  PENDING_FINAL     no blocking contradiction, but the final single-file
                       delivery/report is not committed yet (use
                       ``--require-final`` to turn this into exit 1)

Note: this tool audits the *documentation / metadata / verifier-output*
consistency of the release. It does not re-download the multi-GB PKG; pair it
with ``--pkg <downloaded.pkg>`` to hash a locally downloaded full file, or with
the independent live verifiers (agent-58 / agent-25 / agent-40) for PKG
extraction checks.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p93.agent1-release-consistency/1"
DELIVERY_SCHEMA = "dgps4.p93.final-delivery/1"

REPORT_PATH = "reports/tasks/p93.md"
EVIDENCE_DIR = "reports/evidence/p93"
METADATA_DIR = "reports/evidence/p93/release_metadata"

PKG_MAGIC = "7f434e54"
ELF_MAGIC = "7f454c46"

# --- pinned wave-5 identities -------------------------------------------------
V20_TAG = "ps4-fake-pkg-v2.0"
V20_PKG = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"
V20_ELF = "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c"
FINAL_ELFS = {
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8": 8424520,
    "277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478": 8422760,
}
REJECTED_ELFS = {
    V20_ELF: "superseded v2.0 p21 ELF",
    "931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db": "auto-flow ELF (rejected a14/a38/a16)",
    "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35": "interim p92 baseline ELF",
    "abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d": "rehearsal baseline ELF",
}
STALE_PKGS = {
    V20_PKG: "superseded v2.0 PKG",
    "50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e": "old a51 8-extra split candidate PKG (2,578,644,992 B)",
    "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191": "interim TEST-ONLY PKG (318 extras, pre-fix)",
    "625189d9f1deed1180e04c18b4ae684c0de5368728853e67f56df96e5ad1e12b": "318-extra staged candidate PKG (a48, split)",
    "d2711b859b4bb6ad3858682757f7618ead7cba9d19944aa98f3cb9856c090ebc": "owner rehearsal PKG (baseline ELF)",
}
SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
SHADERS = (
    "assets/shaders/clear.frag.sb",
    "assets/shaders/dg_2d.frag.sb",
    "assets/shaders/dg_2d.vert.sb",
    "assets/shaders/dg_scene3d.frag.sb",
    "assets/shaders/dg_scene3d.vert.sb",
    "assets/shaders/tri_static.frag.sb",
    "assets/shaders/tri_static.vert.sb",
)
# Boot-required /app0 inputs (a13/a20/a48): path -> (bytes, sha256).
BOOT_FILES = {
    "analysis/gameplay/blueprint_probe.json": (
        119926,
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    ),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457,
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    ),
    "analysis/video/video_inventory.json": (
        491557,
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
    ),
}
STALE_ACTION_MOVIES_MANIFEST = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
# Regenerated uniform720 prepared_movies_manifest from the real 85 bundle-v2
# payloads (a48, 2026-12-30 20:37Z): 292,017 B, 85/85 1280x720, output_bytes
# 118,386,369, runtime parsePreparedMovieManifest ok=true.  This is the
# expected staging manifest identity for the final single-file v2.1 build.
UNIFORM720_MANIFEST_SHA = "4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da"
UNIFORM720_MANIFEST_BYTES = 292017
STALE_ACTION_MANIFEST_PATH_SUFFIX = "/analysis/video/prepared_movies_manifest.json"
EXPECTED_EXTRAS = 321
UNIFORM_MOVIES_TOTAL_BYTES = 118386369
BUNDLE_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
BUNDLE_REFERENCE_FILE_SHA = "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"
OPENORBIS_SHA = "3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"

KNOWN_TOKENS = (
    set(FINAL_ELFS)
    | set(REJECTED_ELFS)
    | set(STALE_PKGS)
    | {
        SHADER_MANIFEST_SHA,
        STALE_ACTION_MOVIES_MANIFEST,
        UNIFORM720_MANIFEST_SHA,
        BUNDLE_MANIFEST_SHA,
        BUNDLE_REFERENCE_FILE_SHA,
        OPENORBIS_SHA,
        "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c",
    }
    | {sha for _b, sha in BOOT_FILES.values()}
)

HEX64_RE = re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{64}(?![0-9a-fA-F])")


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_hash(v: Any) -> bool:
    return isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) is not None


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[str, bytes | None]:
    h = hashlib.sha256()
    head = b""
    with path.open("rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            if len(head) < 8:
                head += b[: 8 - len(head)]
            h.update(b)
    return h.hexdigest(), head


class Source:
    """Read files either from the working tree or from a git ref."""

    def __init__(self, repo_root: Path, git_ref: str | None):
        self.repo_root = repo_root.resolve()
        self.git_ref = git_ref
        self._tree_cache: list[str] | None = None

    def _git(self, *args: str) -> bytes:
        p = subprocess.run(
            ["git", "-C", str(self.repo_root), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        if p.returncode != 0:
            raise RuntimeError(
                f"git {' '.join(args)} failed rc={p.returncode}: "
                f"{p.stderr.decode('utf-8', 'replace').strip()}"
            )
        return p.stdout

    def describe(self) -> str:
        if self.git_ref:
            try:
                sha = self._git("rev-parse", self.git_ref).decode().strip()
            except Exception:
                sha = "?"
            return f"git-ref:{self.git_ref}@{sha[:12]}"
        return f"worktree:{self.repo_root}"

    def list_files(self, prefix: str = "") -> list[str]:
        if self.git_ref:
            if self._tree_cache is None:
                out = self._git("ls-tree", "-r", "--name-only", self.git_ref)
                self._tree_cache = [ln for ln in out.decode("utf-8", "replace").splitlines() if ln]
            return [p for p in self._tree_cache if p.startswith(prefix)]
        base = self.repo_root / prefix
        if base.is_file():
            return [prefix]
        if not base.exists():
            return []
        if prefix and not prefix.endswith("/"):
            prefix_dir = prefix + "/"
        else:
            prefix_dir = prefix
        out: list[str] = []
        for p in sorted(base.rglob("*")):
            if p.is_file():
                rel = p.relative_to(self.repo_root).as_posix()
                if rel.startswith(prefix_dir):
                    out.append(rel)
        return out

    def exists(self, rel: str) -> bool:
        if self.git_ref:
            return rel in set(self.list_files(rel)) or rel in self.list_files(rel)
        return (self.repo_root / rel).exists()

    def read_bytes(self, rel: str) -> bytes | None:
        if self.git_ref:
            try:
                return self._git("show", f"{self.git_ref}:{rel}")
            except RuntimeError:
                return None
        p = self.repo_root / rel
        if not p.is_file():
            return None
        return p.read_bytes()

    def read_text(self, rel: str) -> str | None:
        b = self.read_bytes(rel)
        if b is None:
            return None
        return b.decode("utf-8", "replace")

    def read_json(self, rel: str) -> Any:
        t = self.read_text(rel)
        if t is None:
            return None
        try:
            return json.loads(t)
        except Exception:
            return None


class Checks:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add(self, group: str, cid: str, ok: bool, detail: str = "", *, severity: str = "blocking") -> bool:
        status = "ok" if ok else ("pending" if severity == "pending" else ("warning" if severity == "warning" else "fail"))
        self.items.append({"group": group, "id": cid, "status": status, "ok": bool(ok), "detail": detail})
        return bool(ok)

    def pending(self, group: str, cid: str, detail: str = "") -> bool:
        return self.add(group, cid, False, detail, severity="pending")

    def warn(self, group: str, cid: str, ok: bool, detail: str = "") -> bool:
        return self.add(group, cid, ok, detail, severity="warning")

    def fail(self, group: str, cid: str, detail: str) -> bool:
        return self.add(group, cid, False, detail)

    def passed(self, group: str, cid: str, detail: str = "") -> bool:
        return self.add(group, cid, True, detail)

    def count(self, status: str) -> int:
        return sum(1 for c in self.items if c["status"] == status)

    @property
    def failed(self) -> list[dict[str, Any]]:
        return [c for c in self.items if c["status"] == "fail"]

    @property
    def pending_items(self) -> list[dict[str, Any]]:
        return [c for c in self.items if c["status"] == "pending"]

    @property
    def warnings(self) -> list[dict[str, Any]]:
        return [c for c in self.items if c["status"] == "warning"]


# ---------------------------------------------------------------------------
# Evidence discovery
# ---------------------------------------------------------------------------

def parse_build_info(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def parse_sha256sums(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-f]{64})\s+\*?(.+)$", line)
        if m:
            out[m.group(2).strip()] = m.group(1)
    return out


def find_delivery_json(src: Source, explicit: str | None, ev_dir: str) -> tuple[str | None, dict[str, Any] | None]:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    for p in src.list_files(ev_dir):
        low = p.lower()
        if not low.endswith(".json"):
            continue
        base = low.rsplit("/", 1)[-1]
        if "delivery" in base and "verify" not in base and "audit" not in base:
            candidates.append(p)
    # prefer explicit, then canonical names
    candidates = sorted(
        dict.fromkeys(candidates),
        key=lambda p: (0 if explicit and p == explicit else 1, 0 if "final" in p.lower() else 1, len(p)),
    )
    for p in candidates:
        j = src.read_json(p)
        if isinstance(j, dict) and is_hash(j.get("sha256")) and (
            isinstance(j.get("size"), int) or isinstance(j.get("bytes"), int)
        ) and (j.get("downloadPage") or j.get("url") or j.get("directLink") or j.get("host_url")):
            return p, j
        if isinstance(j, dict) and isinstance(j.get("data"), dict):
            d = j["data"]
            if is_hash(d.get("sha256")) and (isinstance(d.get("size"), int) or isinstance(d.get("bytes"), int)):
                return p, d
    return None, None


def find_json_by_keys(src: Source, ev_dir: str, pred) -> list[tuple[str, dict[str, Any]]]:
    found: list[tuple[str, dict[str, Any]]] = []
    for p in src.list_files(ev_dir):
        if not p.lower().endswith(".json"):
            continue
        j = src.read_json(p)
        if isinstance(j, dict) and pred(p, j):
            found.append((p, j))
    return found


def json_tokens(text: str) -> set[str]:
    return set(HEX64_RE.findall(text))


# ---------------------------------------------------------------------------
# Main audit
# ---------------------------------------------------------------------------

def _extract_pkg_identity(j: dict[str, Any]) -> tuple[str | None, int | None, list[str]]:
    """Return (pkg_sha256, pkg_bytes, part_names) from a delivery/build-info/p30/manifest JSON."""
    parts: list[str] = []
    sha = None
    nbytes = None
    if is_hash(j.get("pkg_sha256")) or is_hash(j.get("sha256")):
        sha = j.get("pkg_sha256") if is_hash(j.get("pkg_sha256")) else j.get("sha256")
    if isinstance(j.get("pkg_bytes"), int):
        nbytes = j["pkg_bytes"]
    if isinstance(j.get("size"), int):
        nbytes = j["size"]
    if isinstance(j.get("bytes"), int):
        nbytes = j["bytes"]
    pkg = j.get("package")
    if isinstance(pkg, dict):
        if is_hash(pkg.get("sha256")):
            sha = pkg["sha256"]
        if isinstance(pkg.get("bytes"), int):
            nbytes = pkg["bytes"]
    for key in ("parts",):
        v = j.get(key)
        if isinstance(v, list):
            for p in v:
                if isinstance(p, dict) and isinstance(p.get("name"), str):
                    parts.append(p["name"])
                elif isinstance(p, str):
                    parts.append(p)
    return sha, nbytes, parts


def _part_like(names: list[str]) -> list[str]:
    out = []
    for n in names:
        b = str(n).lower().rsplit("/", 1)[-1]
        if re.search(r"\.part-[a-z]{2,}$", b) or ".pkg.part-" in b or re.search(r"\.pkg\.\d{3}$", b):
            out.append(str(n))
    return sorted(set(out))


def audit(src: Source, args: argparse.Namespace) -> dict[str, Any]:
    ck = Checks()
    report_rel = args.report
    ev_dir = args.evidence_dir.rstrip("/")
    meta_dir = args.release_metadata_dir.rstrip("/")
    report_text = src.read_text(report_rel)
    report_exists = report_text is not None

    # ------------------------------------------------------------------ A. report shape
    if not report_exists:
        if args.require_final:
            ck.fail("report", "report.exists", f"{report_rel} missing on {src.describe()}")
        else:
            ck.pending("report", "report.exists", f"{report_rel} missing on {src.describe()}")
        report_text = ""
    else:
        b = src.read_bytes(report_rel) or b""
        ck.passed("report", "report.exists", f"{report_rel} {len(b)} B sha256={sha256_bytes(b)}")
        ck.add("report", "report.min_bytes", len(b) >= 900, f"bytes={len(b)} required>=900")
        headings = {
            "summary": bool(re.search(r"^##\s+Summary\b", report_text, re.M)),
            "findings": bool(re.search(r"^##\s+Findings\b", report_text, re.M)),
            "changes": bool(re.search(r"^##\s+Changes\b", report_text, re.M)),
            "verification": bool(re.search(r"^##\s+Verification\b", report_text, re.M)),
            "handoff_next": bool(re.search(r"^##\s+(Handoff|Next steps)\b", report_text, re.M)),
        }
        missing_h = [k for k, v in headings.items() if not v]
        ck.add("report", "report.headings", not missing_h, f"missing={missing_h}")
        ck.add("report", "report.no_unchecked_boxes", "- [ ]" not in report_text, "unchecked '- [ ]' present" if "- [ ]" in report_text else "")
        ck.add(
            "report",
            "report.commands.p30_verifier",
            "verify_p30_release.py" in report_text,
            "report must document the tools/ps4/release_gate/verify_p30_release.py artifact-mode command",
        )
        ck.add(
            "report",
            "report.commands.live_verifier",
            bool(re.search(r"live[^\n]{0,60}verif", report_text, re.I)),
            "report must document the live re-download verifier command/output",
        )
        gofile = re.findall(r"https?://(?:gofile\.io/d/|store\d*\.gofile\.io/download/[^\s)`\"'>]+)[^\s)`\"'>]*", report_text)
        ck.add("report", "report.delivery_link", bool(gofile), f"gofile_links={gofile[:3]}")
        supersede = (V20_TAG in report_text) and ("supersed" in report_text.lower() or V20_PKG in report_text)
        ck.add("report", "report.supersedes_v20", supersede, f"must name {V20_TAG} and state supersession (hash {V20_PKG[:12]}...)")
        blockers = bool(re.search(r"PENDING|blocker", report_text, re.I)) and bool(
            re.search(r"console|hardware", report_text, re.I)
        )
        ck.add("report", "report.blockers_explicit", blockers, "must state remaining console/hardware PENDING blockers explicitly")
        ck.warn(
            "report",
            "report.no_hardware_pass_claim",
            not bool(re.search(r"(console|hardware)\s+(PASS|passed|verified)\b(?!\s*(is\s+)?PENDING)", report_text, re.I)),
            "possible hardware/console PASS claim without PENDING qualifier",
        )
    report_tokens = json_tokens(report_text)

    # ------------------------------------------------------------------ B. evidence discovery
    delivery_rel, delivery = find_delivery_json(src, args.delivery_json, ev_dir)
    build_info_rel = f"{meta_dir}/build-info.txt"
    build_info_text = src.read_text(build_info_rel)
    build_info = parse_build_info(build_info_text) if build_info_text else None
    release_manifest_rel = f"{meta_dir}/release-manifest.json"
    release_manifest = src.read_json(release_manifest_rel)
    sha_sums_rel = f"{meta_dir}/SHA256SUMS.txt"
    sha_sums_text = src.read_text(sha_sums_rel)
    sha_sums = parse_sha256sums(sha_sums_text) if sha_sums_text else None
    reproduce_text = src.read_text(f"{meta_dir}/reproduce.sh")

    # p30 verifier outputs (any JSON with dg.ps4-p30-verification-result/1 schema)
    p30_all = find_json_by_keys(
        src, ev_dir, lambda p, j: j.get("schema") == "dg.ps4-p30-verification-result/1" or (
            "p30" in p.lower() and "verdict" in j and "summary" in j
        )
    )
    # live verifier outputs (filename has live + verif, or schema mentions live-release)
    live_all = find_json_by_keys(
        src, ev_dir, lambda p, j: (
            ("live" in p.lower() and ("verif" in p.lower() or "release" in p.lower()))
            or "live-release" in str(j.get("schema", ""))
            or "live_release" in str(j.get("schema", ""))
        ) and ("verdict" in j or "ok" in j or "passed" in j or "checks" in j)
    )

    # Declared final identity: delivery > build_info > p30 > manifest.
    decl_sha: str | None = None
    decl_bytes: int | None = None
    decl_source = ""
    if delivery:
        decl_sha = delivery.get("sha256")
        decl_bytes = delivery.get("size") if isinstance(delivery.get("size"), int) else delivery.get("bytes")
        decl_source = delivery_rel or "delivery"
    elif build_info and is_hash(build_info.get("pkg_sha256")):
        decl_sha = build_info.get("pkg_sha256")
        try:
            decl_bytes = int(build_info.get("pkg_bytes", ""))
        except ValueError:
            decl_bytes = None
        decl_source = build_info_rel

    final_present = bool(delivery and is_hash(delivery.get("sha256")))

    if not final_present:
        # Distinguish "not built yet" from "committed stale release evidence".
        stale_reasons: list[str] = []
        if build_info:
            if build_info.get("split_release") == "1":
                stale_reasons.append("release_metadata/build-info.txt has split_release=1 (split parts, forbidden)")
            if build_info.get("pkg_sha256") in STALE_PKGS:
                stale_reasons.append(f"release_metadata build-info pkg_sha256={build_info.get('pkg_sha256')} is a stale/superseded PKG ({STALE_PKGS[build_info['pkg_sha256']]})")
            if build_info.get("elf_sha256") in REJECTED_ELFS:
                stale_reasons.append(f"release_metadata build-info elf_sha256={build_info.get('elf_sha256')} is rejected ({REJECTED_ELFS[build_info['elf_sha256']]})")
            if build_info.get("extra_asset_file_count") not in (None, str(EXPECTED_EXTRAS)):
                stale_reasons.append(f"release_metadata build-info extra_asset_file_count={build_info.get('extra_asset_file_count')} != {EXPECTED_EXTRAS} (old minimal staging, not runtime-complete)")
        if release_manifest:
            mold = _part_like([p.get("name") for p in release_manifest.get("parts", []) if isinstance(p, dict)])
            if mold:
                stale_reasons.append(f"release_metadata/release-manifest.json lists split parts {mold}")
        if p30_all:
            for p, j in p30_all:
                s = ((j.get("summary") or {}).get("package") or {})
                psha = s.get("sha256")
                if psha in STALE_PKGS:
                    stale_reasons.append(f"{p}: p30 verdict={j.get('verdict')} for stale PKG {psha} ({STALE_PKGS[psha]})")
                elif j.get("verdict") != "PASS":
                    stale_reasons.append(f"{p}: p30 verdict={j.get('verdict')!r} (not PASS)")
        if stale_reasons:
            ck.fail("final", "final.not_published_stale_evidence", "; ".join(stale_reasons))
        else:
            ck.pending("final", "final.delivery_metadata", f"no committed final single-file delivery metadata under {ev_dir} (build_info={bool(build_info)})")
        if delivery is None:
            ck.pending("delivery", "delivery.present", "no final delivery JSON (sha256/size/url/label) committed")
        # Still audit metadata-file integrity for the evidence that IS committed.
        _audit_metadata_files(src, ck, meta_dir, release_manifest, sha_sums, report_tokens, build_info)
        return _finish(ck, src, args, None, {}, report_tokens, final_present=False, extra={})

    # ------------------------------------------------------------------ final artifact present: full audit
    dname = str(delivery.get("name", ""))
    dlabel = str(delivery.get("label", ""))
    durl = str(delivery.get("downloadPage") or delivery.get("url") or delivery.get("directLink") or delivery.get("host_url") or "")
    dsha = delivery.get("sha256")
    dbytes = delivery.get("size") if isinstance(delivery.get("size"), int) else delivery.get("bytes")
    dmd5 = delivery.get("md5")

    ck.passed("delivery", "delivery.present", f"{delivery_rel}: name={dname!r} bytes={dbytes} sha256={dsha} url={durl[:80]}")
    ck.add("delivery", "delivery.sha256_hex", is_hash(dsha), f"sha256={dsha!r}")
    ck.add("delivery", "delivery.bytes_positive", isinstance(dbytes, int) and dbytes > 0, f"bytes={dbytes!r}")
    ck.add("delivery", "delivery.name_pkg", dname.lower().endswith(".pkg") and not _part_like([dname]), f"name={dname!r} must be a single .pkg (no part-aa/part-ab)")
    ck.add(
        "delivery",
        "delivery.no_test_label",
        "TEST-INCOMPLETE" not in dname.upper() and "TEST-INCOMPLETE" not in dlabel.upper() and "INTERIM" not in dname.upper(),
        f"name={dname!r} label={dlabel!r} must not be TEST-INCOMPLETE/interim",
    )
    ck.add("delivery", "delivery.not_stale_pkg", dsha not in STALE_PKGS, f"sha256 is forbidden stale PKG: {STALE_PKGS.get(dsha, 'ok')}")
    ck.add("delivery", "delivery.url_external", bool(durl) and "github.com" not in durl.lower() and "githubusercontent.com" not in durl.lower(), f"url={durl!r} (2.7+ GiB PKG must be hosted on a large-file host, not a GitHub release asset)")
    if dmd5 is not None:
        ck.add("delivery", "delivery.md5_hex", isinstance(dmd5, str) and re.fullmatch(r"[0-9a-f]{32}", dmd5) is not None, f"md5={dmd5!r}")
    if report_exists:
        holder = delivery.get("downloadPage") or delivery.get("url") or durl
        holder_path = re.sub(r"^https?://[^/]+", "", holder) if holder else ""
        ck.add("report", "report.delivery_link_matches", bool(holder and (holder in report_text or (holder_path and holder_path in report_text))), f"report must contain delivery url {holder!r}")

    # ---- build-info
    if build_info is None:
        if args.require_final:
            ck.fail("metadata", "build_info.present", f"{build_info_rel} missing")
        else:
            ck.pending("metadata", "build_info.present", f"{build_info_rel} missing")
        bi = {}
    else:
        bi = build_info
        ck.passed("metadata", "build_info.present", f"{build_info_rel}")
        ck.add("metadata", "build_info.packaging_ok", bi.get("packaging") == "ok" and bi.get("report_status") == "ok", f"packaging={bi.get('packaging')!r} report_status={bi.get('report_status')!r}")
        ck.add("metadata", "build_info.full_mode", bi.get("package_mode") == "full" and bi.get("package_dry_run") == "0", f"package_mode={bi.get('package_mode')!r} dry_run={bi.get('package_dry_run')!r}")
        ck.add("metadata", "build_info.pkg_validate", bi.get("pkg_validate_ok_checks") == "28" and bi.get("pkg_validate_fail_checks") == "0", f"validate ok={bi.get('pkg_validate_ok_checks')} fail={bi.get('pkg_validate_fail_checks')}")
        ck.add("metadata", "build_info.pkg_magic", bi.get("pkg_magic") == PKG_MAGIC, f"magic={bi.get('pkg_magic')!r}")
        ck.add("metadata", "build_info.pkg_sha256_matches_delivery", bi.get("pkg_sha256") == dsha, f"build-info={bi.get('pkg_sha256')!r} delivery={dsha!r}")
        ck.add("metadata", "build_info.pkg_bytes_matches_delivery", str(bi.get("pkg_bytes")) == str(dbytes), f"build-info={bi.get('pkg_bytes')!r} delivery={dbytes!r}")
        ck.add("metadata", "build_info.single_file", bi.get("split_release") == "0", f"split_release={bi.get('split_release')!r} must be 0 (single full .pkg, no split parts)")
        ck.add("metadata", "build_info.extras_321", bi.get("extra_asset_file_count") == str(EXPECTED_EXTRAS), f"extra_asset_file_count={bi.get('extra_asset_file_count')!r} required {EXPECTED_EXTRAS}")
        elf_sha = bi.get("elf_sha256")
        ck.add("metadata", "build_info.elf_final", elf_sha in FINAL_ELFS, f"elf_sha256={elf_sha!r} allowed={sorted(FINAL_ELFS)}")
        if elf_sha in FINAL_ELFS:
            ck.add("metadata", "build_info.elf_bytes", str(bi.get("elf_bytes")) == str(FINAL_ELFS[elf_sha]), f"elf_bytes={bi.get('elf_bytes')!r} expected {FINAL_ELFS[elf_sha]}")
        ck.add("metadata", "build_info.elf_not_rejected", elf_sha not in REJECTED_ELFS, f"elf is rejected identity: {REJECTED_ELFS.get(elf_sha, 'ok')}")
        ck.add("metadata", "build_info.render_gnm_on", bi.get("render_ps4_gnm") == "ON", f"render_ps4_gnm={bi.get('render_ps4_gnm')!r}")
        ck.add("metadata", "build_info.shader_dir_set", bool(bi.get("shader_dir")), f"shader_dir={bi.get('shader_dir')!r}")
        ck.add("metadata", "build_info.prepared_manifest_set", bool(bi.get("prepared_movies_manifest")), f"prepared_movies_manifest={bi.get('prepared_movies_manifest')!r}")
        pmp = str(bi.get("prepared_movies_manifest") or "").replace("\\", "/")
        ck.add(
            "metadata",
            "build_info.prepared_manifest_path_not_stale",
            bool(pmp) and not pmp.lower().endswith(STALE_ACTION_MANIFEST_PATH_SUFFIX),
            f"prepared_movies_manifest={pmp!r} points at the stale action-policy repo manifest {STALE_ACTION_MOVIES_MANIFEST}",
        )
        if bi.get("extra_file_count") is not None:
            ck.add(
                "metadata",
                "build_info.extra_file_count_consistent",
                bi.get("extra_file_count") == bi.get("extra_asset_file_count"),
                f"extra_file_count={bi.get('extra_file_count')!r} extra_asset_file_count={bi.get('extra_asset_file_count')!r}",
            )
        ck.add("metadata", "build_info.bundle_v2", bi.get("bundle_reference_label") == "bundle-uniform720-v2" and bi.get("bundle_manifest_sha256") == BUNDLE_MANIFEST_SHA, f"label={bi.get('bundle_reference_label')!r} manifest={bi.get('bundle_manifest_sha256')!r}")
        # Optional pins if the final build-info (or delivery) records them.
        stage_manifest_sha = delivery.get("prepared_movies_manifest_sha256") or bi.get("prepared_movies_manifest_sha256")
        if stage_manifest_sha:
            ck.add("metadata", "build_info.prepared_manifest_not_stale", stage_manifest_sha != STALE_ACTION_MOVIES_MANIFEST, f"staged manifest is stale action-policy {STALE_ACTION_MOVIES_MANIFEST}")
            ck.add(
                "metadata",
                "build_info.prepared_manifest_uniform720",
                stage_manifest_sha == UNIFORM720_MANIFEST_SHA,
                f"staged prepared_movies_manifest sha256={stage_manifest_sha!r} expected regenerated uniform720 manifest {UNIFORM720_MANIFEST_SHA}",
            )
        else:
            ck.warn("metadata", "build_info.prepared_manifest_sha_pinned", False, f"no prepared_movies_manifest_sha256 recorded in delivery/build-info; cannot prove staged manifest is the uniform720 manifest {UNIFORM720_MANIFEST_SHA} (not 1df0c144)")
        if bi.get("reproduce_script"):
            ck.add("metadata", "build_info.reproduce_script", bi.get("reproduce_script") == "reproduce.sh", f"reproduce_script={bi.get('reproduce_script')!r}")
        if bi.get("app_fself"):
            ck.add("metadata", "build_info.app_fself", bi.get("app_fself") == "created-from-elf", f"app_fself={bi.get('app_fself')!r}")

    # ---- release manifest: must NOT describe split parts
    if release_manifest is not None:
        schema = release_manifest.get("schema")
        if schema == "dg.ps4-release-split/1":
            parts = _part_like([p.get("name") for p in release_manifest.get("parts", []) if isinstance(p, dict)])
            ck.add("metadata", "release_manifest.single_file", not parts, f"release-manifest.json schema={schema} lists split parts {parts} (forbidden single-file deliverable)")
            pkg = release_manifest.get("package") or {}
            if is_hash(pkg.get("sha256")):
                ck.add("metadata", "release_manifest.package_matches_delivery", pkg.get("sha256") == dsha and str(pkg.get("bytes")) == str(dbytes), f"manifest={pkg.get('sha256')!r}/{pkg.get('bytes')!r} delivery={dsha!r}/{dbytes!r}")
        else:
            ck.warn("metadata", "release_manifest.schema", False, f"release-manifest.json schema={schema!r} (expected single-file release manifest, not split schema)")
    else:
        ck.warn("metadata", "release_manifest.present", False, f"{release_manifest_rel} not committed (recommended: single-file release manifest without split parts)")

    # ---- p30 artifact-mode verifier output
    final_p30 = None
    for p, j in p30_all:
        s = ((j.get("summary") or {}).get("package") or {})
        if s.get("sha256") == dsha:
            final_p30 = (p, j)
            break
    if final_p30 is None:
        detail = "no p30 verifier JSON with summary.package.sha256 == final delivery sha256"
        if p30_all:
            detail += f"; found: {[(p, ((j.get('summary') or {}).get('package') or {}).get('sha256')) for p, j in p30_all]}"
        ck.fail("verifier", "p30.final_result_present", detail)
    else:
        p, j = final_p30
        counts = j.get("counts") or {}
        summary = j.get("summary") or {}
        spkg = summary.get("package") or {}
        ck.passed("verifier", "p30.final_result_present", f"{p}")
        ck.add("verifier", "p30.verdict_pass", j.get("verdict") == "PASS" and j.get("ok") is True, f"verdict={j.get('verdict')!r} ok={j.get('ok')!r}")
        ck.add("verifier", "p30.mode_release", j.get("mode") == "release", f"mode={j.get('mode')!r}")
        ck.add("verifier", "p30.no_failures", counts.get("failed") == 0 and not j.get("errors"), f"counts={counts} errors={j.get('errors')!r}")
        ck.add("verifier", "p30.package_sha_matches", spkg.get("sha256") == dsha, f"p30={spkg.get('sha256')!r} delivery={dsha!r}")
        ck.add("verifier", "p30.package_bytes_matches", str(spkg.get("bytes")) == str(dbytes), f"p30={spkg.get('bytes')!r} delivery={dbytes!r}")
        ck.add("verifier", "p30.full_pkg_recorded", bool(j.get("full_pkg")), f"full_pkg={j.get('full_pkg')!r}")
        sbi = summary.get("build_info") or {}
        if sbi:
            ck.add("verifier", "p30.build_info_sha_matches", sbi.get("pkg_sha256") == dsha, f"p30.summary.build_info.pkg_sha256={sbi.get('pkg_sha256')!r}")
            ck.add("verifier", "p30.build_info_single_file", sbi.get("split_release") == "0", f"split_release={sbi.get('split_release')!r}")
            ck.add("verifier", "p30.build_info_extras_321", sbi.get("extra_asset_file_count") == str(EXPECTED_EXTRAS), f"extra_asset_file_count={sbi.get('extra_asset_file_count')!r}")
            ck.add("verifier", "p30.build_info_elf_final", sbi.get("elf_sha256") in FINAL_ELFS, f"elf_sha256={sbi.get('elf_sha256')!r}")
        ck.warn(
            "verifier",
            "p30.no_split_in_summary",
            not _part_like(list((((summary.get("split") or {}).get("parts_detail") or [])) and [x.get("name") for x in summary["split"]["parts_detail"] if isinstance(x, dict)] or [])),
            "p30 summary still describes split parts",
        )

    # ---- live re-download verifier evidence
    final_live = None
    for p, j in live_all:
        blob = json.dumps(j)
        if dsha in blob:
            final_live = (p, j)
            break
    if final_live is None:
        ck.fail("verifier", "live.final_result_present", f"no live re-download verifier JSON referencing final PKG sha256 {dsha[:12]}... under {ev_dir}" + (f"; candidates={[p for p, _ in live_all]}" if live_all else ""))
    else:
        p, j = final_live
        v_ok = False
        for k in ("verdict", "status", "result"):
            if isinstance(j.get(k), str) and j[k].upper() in ("PASS", "OK", "PASSED"):
                v_ok = True
        if j.get("ok") is True or j.get("passed") is True:
            v_ok = True
        if isinstance(j.get("exit_code"), int):
            v_ok = v_ok and j["exit_code"] == 0
            ck.warn("verifier", "live.exit_code_zero", j["exit_code"] == 0, f"exit_code={j['exit_code']}")
        failed = j.get("failed")
        if isinstance(j.get("checks"), list):
            bad = [c for c in j["checks"] if isinstance(c, dict) and c.get("ok") is False]
            v_ok = v_ok and not bad
        ck.passed("verifier", "live.final_result_present", f"{p}")
        ck.add("verifier", "live.verdict_pass", v_ok, f"ok={j.get('ok')!r} passed={j.get('passed')!r} verdict={j.get('verdict')!r} status={j.get('status')!r} exit_code={j.get('exit_code')!r}")
        ck.warn("verifier", "live.no_test_label", "TEST-INCOMPLETE" not in json.dumps({k: j.get(k) for k in ("name", "label", "filename")}), "live JSON still carries TEST-INCOMPLETE label")

    # ---- report <-> final identity cross-checks
    if report_exists:
        ck.add("report", "report.pkg_sha256_present", dsha in report_tokens, f"final pkg sha256 {dsha} must appear in {report_rel}")
        bstr_forms = [str(dbytes), f"{dbytes:,}"] if isinstance(dbytes, int) else []
        ck.add("report", "report.pkg_bytes_present", any(x in report_text for x in bstr_forms), f"final pkg bytes {dbytes} ({', '.join(bstr_forms)}) must appear in report")
        elf_sha = bi.get("elf_sha256") if bi else None
        if is_hash(elf_sha):
            ck.add("report", "report.elf_sha256_present", elf_sha in report_tokens, f"final ELF sha256 {elf_sha} must appear in report")
            ck.add("report", "report.elf_bytes_present", any(x in report_text for x in (str(FINAL_ELFS[elf_sha]), f"{FINAL_ELFS[elf_sha]:,}")) if elf_sha in FINAL_ELFS else False, f"ELF bytes {FINAL_ELFS.get(elf_sha)} must appear in report")
        ck.add("report", "report.extras_321_present", str(EXPECTED_EXTRAS) in report_text, "report must state the 321-extra runtime-complete staging")
        ck.add("report", "report.shader_manifest_present", SHADER_MANIFEST_SHA in report_tokens, f"report must pin shader manifest {SHADER_MANIFEST_SHA}")
        boot_missing = [p for p, (_b, s) in BOOT_FILES.items() if s not in report_tokens]
        ck.add("report", "report.boot_files_pinned", not boot_missing, f"missing boot-file sha256 in report: {boot_missing}")
        ck.add("report", "report.uniform720_manifest_claimed", "uniform720" in report_text.lower(), "report must state the uniform720 prepared-movies manifest (85/85) is staged")
        # stale action-policy manifest must not be presented as staged
        if STALE_ACTION_MOVIES_MANIFEST in report_tokens:
            ok_ctx = bool(re.search(r"(stale|old|action[- ]policy|replaced|not staged|supersed)[^\n]{0,120}" + STALE_ACTION_MOVIES_MANIFEST + "|" + STALE_ACTION_MOVIES_MANIFEST + r"[^\n]{0,120}(stale|old|action[- ]policy|replaced|not staged|supersed)", report_text, re.I))
            ck.add("report", "report.stale_movie_manifest_context", ok_ctx, "1df0c144... appears in report; it must be marked as stale/action-policy/replaced, never as staged")

    # ---- metadata files integrity (SHA256SUMS / release-manifest file records)
    _audit_metadata_files(src, ck, meta_dir, release_manifest, sha_sums, report_tokens, build_info)

    # ---- reproduce.sh commit sanity
    if reproduce_text:
        m = re.search(r"^#\s*repo_commit_at_build='([0-9a-f]{40})'$", reproduce_text, re.M)
        ck.add("metadata", "reproduce.commit_recorded", bool(m), f"repo_commit_at_build={'found' if m else 'missing'}")
        if m:
            ck.passed("metadata", "reproduce.repo_commit", m.group(1))
        ck.add("metadata", "reproduce.mode_full", "PS4_PACKAGE_MODE='full'" in reproduce_text, "reproduce.sh lacks PS4_PACKAGE_MODE='full'")
        ck.add("metadata", "reproduce.single_file", "PS4_SPLIT_RELEASE='0'" in reproduce_text and "PS4_SPLIT_RELEASE='1'" not in reproduce_text, "reproduce.sh must pin PS4_SPLIT_RELEASE='0' (single full .pkg, no split)")
        ck.add(
            "metadata",
            "reproduce.prepared_manifest_uniform720",
            bool(re.search(r"PS4_PREPARED_MOVIES_MANIFEST=.*(uniform720|4525faa9|prepared_movies_manifest\.uniform720)", reproduce_text, re.I))
            and "PS4_PREPARED_MOVIES_MANIFEST=\"${PS4_PREPARED_MOVIES_MANIFEST:-C:/dgps4-a51/repo/analysis/video/prepared_movies_manifest.json}\"" not in reproduce_text,
            "reproduce.sh must replay the regenerated uniform720 prepared_movies_manifest, not the stale action-policy analysis/video/prepared_movies_manifest.json (1df0c144...)",
        )
        ck.add(
            "metadata",
            "reproduce.extras_recorded",
            "PS4_EXTRA_FILES" in reproduce_text and "extra_file_at_build=" in reproduce_text,
            "reproduce.sh must record the 321-extra runtime staging (PS4_EXTRA_FILES / extra_file_at_build)",
        )

    # ---- hash-claim traceability
    universe: set[str] = set(KNOWN_TOKENS)
    for k in (dsha, bi.get("elf_sha256") if bi else None, delivery.get("md5") if delivery else None):
        if is_hash(k):
            universe.add(k)
    # include every 64-hex token committed anywhere under the evidence dir
    for p in src.list_files(ev_dir):
        if not p.lower().endswith((".json", ".txt", ".md", ".sh", ".sums")):
            continue
        t = src.read_text(p)
        if t:
            universe |= json_tokens(t)
    unknown = sorted(t for t in report_tokens if t not in universe)
    ck.add("claims", "claims.report_hashes_traceable", not unknown, f"tokens={len(report_tokens)} unknown={unknown}")
    # declared final identities must be traceable to committed files
    if is_hash(dsha):
        in_evidence = any(dsha in json_tokens(src.read_text(p) or "") for p in src.list_files(ev_dir))
        ck.add("claims", "claims.pkg_sha_in_committed_evidence", in_evidence or delivery_rel is not None, f"final pkg sha256 must appear in committed evidence under {ev_dir}")
    if bi and is_hash(bi.get("elf_sha256")):
        in_evidence = any(bi["elf_sha256"] in json_tokens(src.read_text(p) or "") for p in src.list_files(ev_dir))
        ck.add("claims", "claims.elf_sha_in_committed_evidence", in_evidence, f"final ELF sha256 {bi.get('elf_sha256')} must appear in committed evidence under {ev_dir}")

    # ---- optional local pkg hash
    pkg_info = None
    if args.pkg:
        pp = Path(args.pkg)
        if not pp.is_file():
            ck.fail("pkg", "pkg.exists", f"{pp} not found")
        else:
            h, head = sha256_file(pp)
            nbytes = pp.stat().st_size
            pkg_info = {"path": str(pp), "sha256": h, "bytes": nbytes, "magic": (head or b"").hex()}
            ck.add("pkg", "pkg.sha256_matches_delivery", h == dsha, f"local={h} delivery={dsha}")
            ck.add("pkg", "pkg.bytes_matches_delivery", nbytes == dbytes, f"local={nbytes} delivery={dbytes}")
            ck.add("pkg", "pkg.magic", (head or b"")[:4].hex() == PKG_MAGIC, f"magic={(head or b'')[:4].hex()} expected {PKG_MAGIC}")
            ck.add("pkg", "pkg.not_split_part_name", not _part_like([pp.name]), f"name={pp.name}")
            ck.add("pkg", "pkg.not_test_label", "TEST-INCOMPLETE" not in pp.name.upper(), f"name={pp.name}")

    # ---- optional live GitHub release/tag check
    gh = None
    if args.live_github:
        gh = _audit_github(args, ck, dsha, dbytes, durl)

    return _finish(ck, src, args, decl_sha, {
        "delivery": delivery,
        "delivery_path": delivery_rel,
        "build_info": build_info,
        "elf_sha256": bi.get("elf_sha256") if bi else None,
        "p30_result": final_p30[0] if final_p30 else None,
        "live_result": final_live[0] if final_live else None,
    }, report_tokens, final_present=True, extra={"pkg": pkg_info, "github": gh})


def _audit_metadata_files(src: Source, ck: Checks, meta_dir: str, release_manifest: Any, sha_sums: dict[str, str] | None, report_tokens: set[str], build_info: dict[str, str] | None) -> None:
    if release_manifest is not None and isinstance(release_manifest.get("files"), list):
        checked = 0
        bad: list[str] = []
        for rec in release_manifest["files"]:
            if not isinstance(rec, dict) or not isinstance(rec.get("name"), str):
                continue
            name = rec["name"]
            b = src.read_bytes(f"{meta_dir}/{name}")
            if b is None:
                continue
            checked += 1
            got = sha256_bytes(b)
            if got != rec.get("sha256") or len(b) != rec.get("bytes"):
                bad.append(f"{name}: actual={got}/{len(b)} manifest={rec.get('sha256')}/{rec.get('bytes')}")
        ck.add("metadata", "release_manifest.file_hashes_match", not bad, f"checked={checked} mismatches={bad}")
    if sha_sums:
        checked = 0
        bad2: list[str] = []
        for name, want in sha_sums.items():
            b = src.read_bytes(f"{meta_dir}/{name}")
            if b is None:
                continue
            checked += 1
            got = sha256_bytes(b)
            if got != want:
                bad2.append(f"{name}: actual={got} sums={want}")
        ck.add("metadata", "sha256sums.match_committed_files", not bad2, f"entries={len(sha_sums)} checked={checked} mismatches={bad2}")
        if release_manifest is not None and isinstance(release_manifest.get("files"), list):
            mnames = {r.get("name") for r in release_manifest["files"] if isinstance(r, dict)}
            ck.warn("metadata", "sha256sums.covers_manifest_files", mnames.issubset(set(sha_sums)), f"missing_in_sums={sorted(mnames - set(sha_sums))}")


def _audit_github(args: argparse.Namespace, ck: Checks, dsha: str, dbytes: int | None, durl: str) -> dict[str, Any]:
    repo = args.github_repo
    headers = {"User-Agent": "dgps4-p93-agent1-consistency-audit", "Accept": "application/vnd.github+json"}
    out: dict[str, Any] = {"repo": repo, "tag": args.tag}

    def get(url: str) -> tuple[int, Any]:
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            return e.code, None
        except Exception as e:  # pragma: no cover - network
            return -1, str(e)

    st, rel = get(f"https://api.github.com/repos/{repo}/releases/tags/{args.tag}")
    out["release_http"] = st
    if st == 404 or rel is None:
        ck.pending("github", "github.release_exists", f"GET /releases/tags/{args.tag} -> HTTP {st}")
    else:
        ck.passed("github", "github.release_exists", f"id={rel.get('id')} draft={rel.get('draft')} prerelease={rel.get('prerelease')}")
        ck.add("github", "github.release_not_draft", rel.get("draft") is False, f"draft={rel.get('draft')!r}")
        ck.warn("github", "github.release_prerelease", rel.get("prerelease") is True, f"prerelease={rel.get('prerelease')!r} (convention)")
        assets = [a.get("name", "") for a in rel.get("assets", []) if isinstance(a, dict)]
        out["assets"] = assets
        bad_parts = _part_like(assets)
        ck.add("github", "github.release_no_split_parts", not bad_parts, f"split-part assets on GitHub release: {bad_parts}")
        too_big = [a.get("name") for a in rel.get("assets", []) if isinstance(a, dict) and isinstance(a.get("size"), int) and a["size"] > 2 * 1024**3]
        ck.add("github", "github.release_no_over_2gib_asset", not too_big, f"assets >2 GiB (GitHub limit): {too_big}")
        body = str(rel.get("body") or "")
        ck.add("github", "github.body_has_final_pkg", (dsha in body) or (durl and durl in body), "release body must carry the final PKG sha256 and/or single-file delivery URL")
        ck.warn("github", "github.body_mentions_single_file", "single" in body.lower() or "one file" in body.lower(), "release body should state the package is ONE single .pkg file (no split parts)")
        ck.warn("github", "github.body_supersedes_v20", V20_TAG in body and "supersed" in body.lower(), "release body should state supersession of ps4-fake-pkg-v2.0")
        out["body_len"] = len(body)
    # tag -> commit
    try:
        p = subprocess.run(
            ["git", "-C", str(args.repo_root), "rev-parse", f"refs/tags/{args.tag}^{{commit}}"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
        if p.returncode == 0:
            out["tag_commit"] = p.stdout.decode().strip()
            ck.passed("github", "github.tag_commit_local", out["tag_commit"])
        else:
            ck.pending("github", "github.tag_commit_local", f"tag {args.tag} not fetched locally (git fetch origin tag {args.tag})")
    except Exception as e:
        out["tag_commit_error"] = str(e)
    return out


def _finish(
    ck: Checks,
    src: Source,
    args: argparse.Namespace,
    declared_sha: str | None,
    evidence: dict[str, Any],
    report_tokens: set[str],
    *,
    final_present: bool,
    extra: dict[str, Any],
) -> dict[str, Any]:
    n_fail = ck.count("fail")
    n_pending = ck.count("pending")
    n_warn = ck.count("warning")
    if n_fail:
        verdict, exit_code = "FAIL", 1
    elif n_pending or not final_present:
        verdict, exit_code = "PENDING_FINAL", (1 if args.require_final else 5)
    else:
        verdict, exit_code = "PASS", 0
    return {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "target": src.describe(),
        "verdict": verdict,
        "exit_code": exit_code,
        "final_release_checked": final_present,
        "declared_pkg_sha256": declared_sha,
        "counts": {
            "total": len(ck.items),
            "passed": ck.count("ok"),
            "failed": n_fail,
            "pending": n_pending,
            "warnings": n_warn,
        },
        "report_hash_tokens": len(report_tokens),
        "evidence": evidence,
        "extra": extra,
        "checks": ck.items,
        "failures": [c for c in ck.items if c["status"] == "fail"],
        "pending": [c for c in ck.items if c["status"] == "pending"],
        "warnings": [c for c in ck.items if c["status"] == "warning"],
    }


def main(argv: list[str] | None = None) -> int:
    default_root = Path(__file__).resolve().parents[4]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo-root", default=str(default_root))
    ap.add_argument("--git-ref", default=None, help="audit files from this git ref instead of the working tree")
    ap.add_argument("--report", default=REPORT_PATH)
    ap.add_argument("--evidence-dir", default=EVIDENCE_DIR)
    ap.add_argument("--release-metadata-dir", default=METADATA_DIR)
    ap.add_argument("--delivery-json", default=None, help="explicit final single-file delivery metadata JSON")
    ap.add_argument("--pkg", default=None, help="optional locally downloaded full .pkg to hash against the delivery metadata")
    ap.add_argument("--live-github", action="store_true", help="also query the GitHub API for the v2.1 tag/release")
    ap.add_argument("--github-repo", default="aminegold2011-crypto/drunken-goddess-ps4")
    ap.add_argument("--tag", default="ps4-fake-pkg-v2.1")
    ap.add_argument("--require-final", action="store_true", help="treat missing final report/delivery as FAIL instead of PENDING_FINAL")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    src = Source(Path(args.repo_root), args.git_ref)
    try:
        result = audit(src, args)
    except Exception as e:  # fail closed on auditor errors
        result = {
            "schema": SCHEMA,
            "generated_utc": utc_now(),
            "target": src.describe(),
            "verdict": "FAIL",
            "exit_code": 1,
            "error": f"{type(e).__name__}: {e}",
            "checks": [],
            "failures": [{"group": "auditor", "id": "auditor.exception", "status": "fail", "ok": False, "detail": str(e)}],
            "pending": [],
            "warnings": [],
            "counts": {"total": 0, "passed": 0, "failed": 1, "pending": 0, "warnings": 0},
        }
    if args.json_out:
        p = Path(args.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not args.quiet:
        c = result["counts"]
        print(
            f"[p93-audit] {result['verdict']} target={result['target']} "
            f"checks={c['passed']}/{c['total']} failed={c['failed']} pending={c['pending']} warnings={c['warnings']}"
        )
        for f in result.get("failures", []):
            print(f"FAIL {f['group']}.{f['id']}: {f['detail']}")
        for f in result.get("pending", []):
            print(f"PENDING {f['group']}.{f['id']}: {f['detail']}")
        for f in result.get("warnings", []):
            print(f"WARN {f['group']}.{f['id']}: {f['detail']}")
        if "error" in result:
            print(f"ERROR {result['error']}")
    return int(result.get("exit_code", 1))


if __name__ == "__main__":
    raise SystemExit(main())
