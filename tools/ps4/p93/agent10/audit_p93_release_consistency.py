#!/usr/bin/env python3
"""p93 release packaging / documentation consistency audit (agent-10 helper,
successor of agent-1's auditor).

Fail-closed, stdlib-only auditor for the FINAL ``ps4-fake-pkg-v2.1`` release
report (``reports/tasks/p93.md``), the committed release evidence under
``reports/evidence/p93/`` and the live GitHub release/tag ``ps4-fake-pkg-v2.1``.

Fork provenance: based on
``tools/ps4/p93/agent1/audit_p93_release_consistency.py``
(origin/agent-1/help-p93@fc6d167c).  Agent-1's pins targeted the pre-fix p92
ELFs (``be81fbd2``/``277b75e1``) and the first uniform720 regeneration
(``4525faa9``) and therefore FAILED 4 checks + 1 warning on the published
tag.  This successor re-pins to the published canonical v2.1 identities
(owner agent-51, tag ``ps4-fake-pkg-v2.1`` = commit 35e15dee):

* Final embedded ELF ``a1b86d9f...`` (8,561,560 B, clean shader path, p95+p87).
* uniform720 prepared-movies manifest ``370f53cf...`` (292,017 B).
* Single-file release schema ``dg.ps4-release-single/1`` accepted (agent-1's
  schema check warned on it because it only understood the split schema).
* Newly published GitHub release: asset digests are compared against the
  committed tag blobs; CRLF<->LF-only drift is reported as a warning (semantic
  JSON equality is checked), any other difference fails.
* SHA256SUMS.txt must carry the ``# full_package=... bytes=... sha256=...``
  header and the final ``<pkg>.pkg`` line; delivery.source_commit must match
  reproduce.sh ``repo_commit_at_build``.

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
* Embedded ELF is the declared final v2.1 ELF (``a1b86d9f...``, 8,561,560 B)
  and never a rejected/stale/unadopted ELF (pre-fix ``be81fbd2``/``277b75e1``,
  interim ``d6942f9a``, stale fallback ``f5f288ed``/``950c7ed0``, unadopted
  post-p16 / OpenH264-ON candidates ``9f39fd06``/``8a3b199b``/``881542f9``,
  v2.0 ``796913c1``, auto-flow ``931aa31a``, rehearsal ``abc48516``).  The
  final PKG is never a superseded/stale PKG identity (v2.0 ``9fa31ab5``, old
  split candidate ``50899a05``, interim ``6c411665``, 318-extra candidate
  ``625189d9``, rehearsal ``d2711b85``, retracted bad-ELF ``14681c9e``, plus
  known-bad prefixes for superseded helper builds) and never carries a
  ``TEST-INCOMPLETE`` label.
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
the independent live verifiers (agent-38 / agent-25 / agent-40) for PKG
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

SCHEMA = "dgps4.p93.agent10-release-consistency/2"
UPSTREAM_TOOL = "tools/ps4/p93/agent1/audit_p93_release_consistency.py@fc6d167c"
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
FINAL_TAG = "ps4-fake-pkg-v2.1"
FINAL_PKG = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
FINAL_PKG_BYTES = 2784952320
FINAL_PKG_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
FINAL_ELF = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
FINAL_ELF_BYTES = 8561560
FINAL_EBOOT = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
FINAL_EBOOT_BYTES = 6904240
FINAL_OELF = "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3"
FINAL_OELF_BYTES = 8797320
FINAL_SOURCE_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
# The single adopted final ELF of the published ps4-fake-pkg-v2.1 release
# (owner agent-51, 2027-01-01).  Agent-1's pre-fix pins (be81fbd2/277b75e1)
# moved to REJECTED_ELFS: both bake the host-mangled shader default.
FINAL_ELFS = {
    FINAL_ELF: FINAL_ELF_BYTES,
}
REJECTED_ELFS = {
    V20_ELF: "superseded v2.0 p21 ELF",
    "931aa31a926ac65d4461beb297b683c83830df1f5095d34d13603bd21edb12db": "auto-flow ELF (rejected a14/a38/a16)",
    "d6942f9ad43896a168a41db8db8bab3c1f82e20825b71f91506e9ffea7538f35": "interim p92 baseline ELF (host-mangled shader dir)",
    "abc48516240509c0c35aa314f74b06286d8d395c4983f439eceda750075ce17d": "rehearsal baseline ELF",
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311479c6a8": "pre-fix p92 ELF with mangled C:/Program Files/Git shader default (UNSHIPPABLE; never ship)",
    "277b75e170ae039b78419cc4c40b9b083cd8cd45b801aef1e16086085fcaf478": "pre-fix p92 candidate ELF (superseded by fixed a1b86d9f)",
    "9f39fd066c4553e5cc008961f15a8ebc272d6c58aee6d993a38cbb9a347d6dd3": "unadopted post-p16 merged-tree ELF (a19/a45; not the shipped release)",
    "881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d": "unadopted post-p16 + OpenH264-ON combined ELF (a19/a45; not the shipped release)",
}
# Superseded / non-adopted candidate identities that are only known to the
# fleet by hash prefix (full 64-hex values were never published in the board or
# chat logs).  A final artifact may never match one of these prefixes.
REJECTED_ELF_PREFIXES = {
    "f5f288ed": "stale-source fallback ELF f5f288ed (a59/a24, superseded by a1b86d9f)",
    "950c7ed0": "stale-source fallback ELF 950c7ed0 (no p87 symbols, superseded)",
    "8a3b199b": "OpenH264-ON-only ELF 8a3b199b (a29; never adopted for v2.1)",
}
STALE_PKGS = {
    V20_PKG: "superseded v2.0 PKG",
    "50899a05d768fdf0506a2ab271d79dea1bc23dc1eeebfa0601ae2f2c126e9d2e": "old a51 8-extra split candidate PKG (2,578,644,992 B)",
    "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191": "interim TEST-ONLY PKG (318 extras, pre-fix; user crash report)",
    "625189d9f1deed1180e04c18b4ae684c0de5368728853e67f56df96e5ad1e12b": "318-extra staged candidate PKG (a48, split)",
    "d2711b859b4bb6ad3858682757f7618ead7cba9d19944aa98f3cb9856c090ebc": "owner rehearsal PKG (baseline ELF)",
    "14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82": "a13 pre-fix PKG with bad ELF be81fbd2 (a50 link 3riUYlij RETRACTED)",
}
STALE_PKG_PREFIXES = {
    "85696293": "a59 superseded fallback PKG 85696293 (ELF f5f288ed)",
    "6a334b32": "a24 superseded candidate PKG 6a334b32 (build-info provenance gaps)",
    "515bfc8f": "a19/a45 unadopted post-p16 PKG 515bfc8f (ELF 9f39fd06)",
    "79f913b4": "a30 earlier final_a50 PKG 79f913b4 (superseded before canonical a44)",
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
# payloads (agent-12, 2026-12-31): 292,017 B, 85/85 1280x720, output_bytes
# 118,386,369, pack_digest a670e088..., uniform720 policy.  This is the
# staging manifest identity shipped in the final single-file v2.1 package (3
# identical copies).  The earlier a48 regeneration 4525faa9... is superseded
# (generated_utc wall-clock only) and 1df0c144... is the stale action-policy
# manifest from the interim package.
UNIFORM720_MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
UNIFORM720_MANIFEST_BYTES = 292017
UNIFORM720_SUPERSEDED = {
    "4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da": "a48 first uniform720 regeneration (superseded by agent-12 370f53cf, generated_utc differs only)",
}
UNIFORM720_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
STALE_ACTION_MANIFEST_PATH_SUFFIX = "/analysis/video/prepared_movies_manifest.json"
EXPECTED_EXTRAS = 321
UNIFORM_MOVIES_TOTAL_BYTES = 118386369
BUNDLE_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
BUNDLE_REFERENCE_FILE_SHA = "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"
OPENORBIS_SHA = "3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"
# Published ps4-fake-pkg-v2.1 tag target (origin/agent-51/p93, 2027-01-01).
FINAL_TAG_COMMIT = "35e15deebadc136b9ad76ed51be3d407c6d2afa2"
# reproduce.sh carries one '# extra_file_at_build=' record per file in the
# 313-entry extra-file list (the 321 staged extras = 313 extras + 7 shaders +
# 1 prepared movie manifest recorded separately, as verified by p30 160/160).
EXPECTED_EXTRA_FILE_LIST_COUNT = 313
# Assets uploaded to the public GitHub release ps4-fake-pkg-v2.1 (release id
# 504364633, published 2027-01-01T01:00:42Z): name -> (bytes, sha256).
EXPECTED_RELEASE_ASSETS = {
    "build-info.txt": (2776, "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc"),
    "final_delivery.json": (2383, "c0cc0e1b055ecdb4847fee4ce379b8417e9f89cf97dc56d49c955b2d1e8cc43b"),
    "live_release_verification_v21.json": (14826, "d3caf85c06a8aaa51a9cd10a3f1406101ec1dfe735ccebfa565c7e53d6fec3d1"),
    "package-report.json": (272190, "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"),
    "release-manifest.json": (789, "732400311ee014b32faa07e1c0f5b8e9f8665f1b0a27bd663e92b7624fd87cdf"),
    "reproduce.sh": (96268, "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"),
    "SHA256SUMS.txt": (646, "ff70bcb4a9e05008a731c495dda0beeb688d80c46061f2c70627a821096d96b3"),
    "verify_p30_release_v21_artifact.json": (38239, "18245bd2ab5e898c37550461df99c12366eceea06aee5d8465f1062925724127"),
}
# Release asset name -> committed tag blob path.
RELEASE_ASSET_BLOBS = {
    "build-info.txt": "reports/evidence/p93/release_metadata/build-info.txt",
    "final_delivery.json": "reports/evidence/p93/final_delivery.json",
    "live_release_verification_v21.json": "reports/evidence/p93/live_release_verification_v21.json",
    "package-report.json": "reports/evidence/p93/release_metadata/package-report.json",
    "release-manifest.json": "reports/evidence/p93/release_metadata/release-manifest.json",
    "reproduce.sh": "reports/evidence/p93/release_metadata/reproduce.sh",
    "SHA256SUMS.txt": "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
    "verify_p30_release_v21_artifact.json": "reports/evidence/p93/verify_p30_release_v21_artifact.json",
}

KNOWN_TOKENS = (
    set(FINAL_ELFS)
    | set(REJECTED_ELFS)
    | set(STALE_PKGS)
    | set(UNIFORM720_SUPERSEDED)
    | {
        SHADER_MANIFEST_SHA,
        STALE_ACTION_MOVIES_MANIFEST,
        UNIFORM720_MANIFEST_SHA,
        UNIFORM720_PACK_DIGEST,
        BUNDLE_MANIFEST_SHA,
        BUNDLE_REFERENCE_FILE_SHA,
        OPENORBIS_SHA,
        FINAL_PKG,
        FINAL_TAG,
        FINAL_EBOOT,
        FINAL_OELF,
        "796913c1cd43c978765925d1bd8e4a6f176817a3401493d58fce56aed5aca92c",
    }
    | {sha for _b, sha in BOOT_FILES.values()}
)


def rejected_elf_reason(elf_sha: Any) -> str | None:
    """Return why an ELF hash is rejected/non-final, or None if not known-bad."""
    if not isinstance(elf_sha, str):
        return None
    if elf_sha in REJECTED_ELFS:
        return REJECTED_ELFS[elf_sha]
    low = elf_sha.lower()
    for pref, reason in REJECTED_ELF_PREFIXES.items():
        if low.startswith(pref):
            return reason
    return None


def stale_pkg_reason(pkg_sha: Any) -> str | None:
    """Return why a PKG hash is stale/superseded, or None if not known-bad."""
    if not isinstance(pkg_sha, str):
        return None
    if pkg_sha in STALE_PKGS:
        return STALE_PKGS[pkg_sha]
    low = pkg_sha.lower()
    for pref, reason in STALE_PKG_PREFIXES.items():
        if low.startswith(pref):
            return reason
    return None

HEX64_RE = re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{64}(?![0-9a-fA-F])")


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_hash(v: Any) -> bool:
    return isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) is not None


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[str, bytes | None, str]:
    """Stream a file once; return (sha256_hex, first_8_bytes, md5_hex)."""
    h = hashlib.sha256()
    m = hashlib.md5()
    head = b""
    with path.open("rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            if len(head) < 8:
                head += b[: 8 - len(head)]
            h.update(b)
            m.update(b)
    return h.hexdigest(), head, m.hexdigest()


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


def parse_sha256sums_header(text: str) -> dict[str, str]:
    """Parse the '# full_package=<name> bytes=<n> sha256=<hash>' header."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("#"):
            continue
        s = s.lstrip("#").strip()
        if s.startswith("full_package="):
            for part in s.split():
                if "=" in part:
                    k, v = part.split("=", 1)
                    out[k.strip()] = v.strip()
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
            sr = stale_pkg_reason(build_info.get("pkg_sha256"))
            if sr:
                stale_reasons.append(f"release_metadata build-info pkg_sha256={build_info.get('pkg_sha256')} is a stale/superseded PKG ({sr})")
            rr = rejected_elf_reason(build_info.get("elf_sha256"))
            if rr:
                stale_reasons.append(f"release_metadata build-info elf_sha256={build_info.get('elf_sha256')} is rejected ({rr})")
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
                spr = stale_pkg_reason(psha)
                if spr:
                    stale_reasons.append(f"{p}: p30 verdict={j.get('verdict')} for stale PKG {psha} ({spr})")
                elif j.get("verdict") != "PASS":
                    stale_reasons.append(f"{p}: p30 verdict={j.get('verdict')!r} (not PASS)")
        if stale_reasons:
            ck.fail("final", "final.not_published_stale_evidence", "; ".join(stale_reasons))
        else:
            ck.pending("final", "final.delivery_metadata", f"no committed final single-file delivery metadata under {ev_dir} (build_info={bool(build_info)})")
        if delivery is None:
            ck.pending("delivery", "delivery.present", "no final delivery JSON (sha256/size/url/label) committed")
        # Still audit metadata-file integrity for the evidence that IS committed.
        _audit_metadata_files(src, ck, meta_dir, release_manifest, sha_sums, sha_sums_text, report_tokens, build_info, None, None)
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
    spr = stale_pkg_reason(dsha)
    ck.add("delivery", "delivery.not_stale_pkg", spr is None, f"sha256 is forbidden stale PKG: {spr or 'ok'}")
    ck.add(
        "delivery",
        "delivery.final_identity",
        dsha == FINAL_PKG and dbytes == FINAL_PKG_BYTES,
        f"delivery={dsha!r}/{dbytes!r} published ps4-fake-pkg-v2.1={FINAL_PKG}/{FINAL_PKG_BYTES}",
    )
    ck.add("delivery", "delivery.url_external", bool(durl) and "github.com" not in durl.lower() and "githubusercontent.com" not in durl.lower(), f"url={durl!r} (2.7+ GiB PKG must be hosted on a large-file host, not a GitHub release asset)")
    if dmd5 is not None:
        ck.add("delivery", "delivery.md5_hex", isinstance(dmd5, str) and re.fullmatch(r"[0-9a-f]{32}", dmd5) is not None, f"md5={dmd5!r}")
        ck.add("delivery", "delivery.md5_final", dmd5 == FINAL_PKG_MD5, f"delivery md5={dmd5!r} published={FINAL_PKG_MD5}")
    if "single_file" in delivery:
        ck.add("delivery", "delivery.single_file_flag", delivery.get("single_file") is True, f"single_file={delivery.get('single_file')!r}")
    if "split_release" in delivery:
        ck.add("delivery", "delivery.split_release_zero", str(delivery.get("split_release")) == "0", f"split_release={delivery.get('split_release')!r}")
    if delivery.get("source_commit") is not None:
        ck.add("delivery", "delivery.source_commit_final", delivery.get("source_commit") == FINAL_SOURCE_COMMIT, f"source_commit={delivery.get('source_commit')!r} expected {FINAL_SOURCE_COMMIT}")
    if delivery.get("embedded_elf_sha256") is not None:
        ck.add("delivery", "delivery.embedded_elf_final", delivery.get("embedded_elf_sha256") == FINAL_ELF, f"embedded_elf_sha256={delivery.get('embedded_elf_sha256')!r} expected {FINAL_ELF}")
    if delivery.get("embedded_elf_bytes") is not None:
        ck.add("delivery", "delivery.embedded_elf_bytes_final", delivery.get("embedded_elf_bytes") == FINAL_ELF_BYTES, f"embedded_elf_bytes={delivery.get('embedded_elf_bytes')!r} expected {FINAL_ELF_BYTES}")
    if delivery.get("embedded_eboot_sha256") is not None:
        ck.add("delivery", "delivery.embedded_eboot_final", delivery.get("embedded_eboot_sha256") == FINAL_EBOOT, f"embedded_eboot_sha256={delivery.get('embedded_eboot_sha256')!r} expected {FINAL_EBOOT}")
    if delivery.get("embedded_oelf_sha256") is not None:
        ck.add("delivery", "delivery.embedded_oelf_final", delivery.get("embedded_oelf_sha256") == FINAL_OELF, f"embedded_oelf_sha256={delivery.get('embedded_oelf_sha256')!r} expected {FINAL_OELF}")
    if delivery.get("shader_manifest_sha256") is not None:
        ck.add("delivery", "delivery.shader_manifest_pin", delivery.get("shader_manifest_sha256") == SHADER_MANIFEST_SHA, f"shader_manifest_sha256={delivery.get('shader_manifest_sha256')!r} expected {SHADER_MANIFEST_SHA}")
    if delivery.get("package_report_sha256") is not None:
        pr_bytes = src.read_bytes(f"{meta_dir}/package-report.json")
        pr_actual = sha256_bytes(pr_bytes) if pr_bytes is not None else None
        pr_claimed = delivery.get("package_report_sha256")
        ck.add(
            "delivery",
            "delivery.package_report_sha_matches",
            pr_actual is not None and pr_claimed == pr_actual,
            f"delivery package_report_sha256={pr_claimed!r} actual metadata/package-report.json={pr_actual!r}",
        )
    if delivery.get("bundle_manifest_sha256") is not None:
        ck.add("delivery", "delivery.bundle_manifest_pin", delivery.get("bundle_manifest_sha256") == BUNDLE_MANIFEST_SHA, f"bundle_manifest_sha256={delivery.get('bundle_manifest_sha256')!r} expected {BUNDLE_MANIFEST_SHA}")
    if delivery.get("bundle_reference_label") is not None:
        ck.add("delivery", "delivery.bundle_label_pin", delivery.get("bundle_reference_label") == "bundle-uniform720-v2", f"bundle_reference_label={delivery.get('bundle_reference_label')!r}")
    if delivery.get("bundle_reference_file_sha256") is not None:
        ck.add("delivery", "delivery.bundle_reference_file_pin", delivery.get("bundle_reference_file_sha256") == BUNDLE_REFERENCE_FILE_SHA, f"bundle_reference_file_sha256={delivery.get('bundle_reference_file_sha256')!r} expected {BUNDLE_REFERENCE_FILE_SHA}")
    if delivery.get("openorbis_sha256") is not None:
        ck.add("delivery", "delivery.openorbis_pin", delivery.get("openorbis_sha256") == OPENORBIS_SHA, f"openorbis_sha256={delivery.get('openorbis_sha256')!r} expected {OPENORBIS_SHA}")
    if delivery.get("extra_asset_file_count") is not None:
        ck.add("delivery", "delivery.extras_321", delivery.get("extra_asset_file_count") == EXPECTED_EXTRAS, f"extra_asset_file_count={delivery.get('extra_asset_file_count')!r} expected {EXPECTED_EXTRAS}")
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
        if bi.get("pkg_report_sha256") is not None:
            ck.add(
                "metadata",
                "build_info.pkg_report_sha256_is_pkg_sha",
                bi.get("pkg_report_sha256") == dsha,
                f"build-info pkg_report_sha256={bi.get('pkg_report_sha256')!r} (emitted by build-ps4-full-package.sh as package.sha256; despite the key name it holds the PKG sha, not package-report.json sha) delivery={dsha!r}",
            )
        ck.add("metadata", "build_info.extras_321", bi.get("extra_asset_file_count") == str(EXPECTED_EXTRAS), f"extra_asset_file_count={bi.get('extra_asset_file_count')!r} required {EXPECTED_EXTRAS}")
        elf_sha = bi.get("elf_sha256")
        ck.add("metadata", "build_info.elf_final", elf_sha in FINAL_ELFS, f"elf_sha256={elf_sha!r} allowed={sorted(FINAL_ELFS)}")
        if elf_sha in FINAL_ELFS:
            ck.add("metadata", "build_info.elf_bytes", str(bi.get("elf_bytes")) == str(FINAL_ELFS[elf_sha]), f"elf_bytes={bi.get('elf_bytes')!r} expected {FINAL_ELFS[elf_sha]}")
        err_reason = rejected_elf_reason(elf_sha)
        ck.add("metadata", "build_info.elf_not_rejected", err_reason is None, f"elf is rejected identity: {err_reason or 'ok'}")
        if bi.get("eboot_sha256") is not None:
            ck.add("metadata", "build_info.eboot_final", bi.get("eboot_sha256") == FINAL_EBOOT, f"eboot_sha256={bi.get('eboot_sha256')!r} expected {FINAL_EBOOT}")
            ck.add("metadata", "build_info.eboot_bytes", str(bi.get("eboot_bytes")) == str(FINAL_EBOOT_BYTES), f"eboot_bytes={bi.get('eboot_bytes')!r} expected {FINAL_EBOOT_BYTES}")
        if bi.get("oelf_sha256") is not None:
            ck.add("metadata", "build_info.oelf_final", bi.get("oelf_sha256") == FINAL_OELF, f"oelf_sha256={bi.get('oelf_sha256')!r} expected {FINAL_OELF}")
            ck.add("metadata", "build_info.oelf_bytes", str(bi.get("oelf_bytes")) == str(FINAL_OELF_BYTES), f"oelf_bytes={bi.get('oelf_bytes')!r} expected {FINAL_OELF_BYTES}")
        if bi.get("app_eboot_sha256") is not None:
            ck.add("metadata", "build_info.app_eboot_final", bi.get("app_eboot_sha256") == FINAL_EBOOT, f"app_eboot_sha256={bi.get('app_eboot_sha256')!r} expected {FINAL_EBOOT}")
        ck.add("metadata", "build_info.render_gnm_on", bi.get("render_ps4_gnm") == "ON", f"render_ps4_gnm={bi.get('render_ps4_gnm')!r}")
        ck.add("metadata", "build_info.shader_dir_set", bool(bi.get("shader_dir")), f"shader_dir={bi.get('shader_dir')!r}")
        ck.add(
            "metadata",
            "build_info.shader_dir_not_host_mangled",
            bool(bi.get("shader_dir")) and "program files/git" not in str(bi.get("shader_dir")).lower() and "msys" not in str(bi.get("shader_dir")).lower(),
            f"shader_dir={bi.get('shader_dir')!r} must be a build-host staging path (not a MSYS-mangled C:/Program Files/Git path)",
        )
        if bi.get("pkg_listentries_entries") is not None:
            ck.add("metadata", "build_info.pkg_listentries_14", str(bi.get("pkg_listentries_entries")) == "14", f"pkg_listentries_entries={bi.get('pkg_listentries_entries')!r} expected 14 (single-file PKG)")
        if bi.get("pkg_extract_checked_files") is not None:
            ck.add(
                "metadata",
                "build_info.pkg_extract_verified",
                str(bi.get("pkg_extract_checked_files")) == str(bi.get("pkg_extract_matched_files")) and str(bi.get("pkg_extract_checked_files")) not in ("", "0", "None"),
                f"pkg_extract checked={bi.get('pkg_extract_checked_files')!r} matched={bi.get('pkg_extract_matched_files')!r}",
            )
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

    # ---- release manifest: single-file schema accepted, never split parts, matches delivery
    if release_manifest is not None:
        schema = release_manifest.get("schema")
        ck.add(
            "metadata",
            "release_manifest.schema_single",
            schema == "dg.ps4-release-single/1",
            f"release-manifest.json schema={schema!r} (expected dg.ps4-release-single/1; split schema dg.ps4-release-split/1 is forbidden)",
        )
        raw_parts = release_manifest.get("parts")
        part_names: list[str] = []
        if isinstance(raw_parts, list):
            for p in raw_parts:
                if isinstance(p, dict) and isinstance(p.get("name"), str):
                    part_names.append(p["name"])
                elif isinstance(p, str):
                    part_names.append(p)
        file_names = [
            r.get("name")
            for r in release_manifest.get("files", [])
            if isinstance(r, dict) and isinstance(r.get("name"), str)
        ]
        parts = sorted(set(_part_like(part_names) + _part_like(file_names)))
        ck.add(
            "metadata",
            "release_manifest.single_file",
            not parts and not raw_parts,
            f"schema={schema} parts={raw_parts!r} split-like-files={parts} (forbidden single-file deliverable)",
        )
        pkg = release_manifest.get("package")
        pkg = pkg if isinstance(pkg, dict) else {}
        ck.add(
            "metadata",
            "release_manifest.package_matches_delivery",
            is_hash(pkg.get("sha256"))
            and pkg.get("sha256") == dsha
            and str(pkg.get("bytes")) == str(dbytes)
            and pkg.get("magic") in (None, PKG_MAGIC),
            f"manifest={pkg.get('sha256')!r}/{pkg.get('bytes')!r}/{pkg.get('magic')!r} delivery={dsha!r}/{dbytes!r}",
        )
        ck.add(
            "metadata",
            "release_manifest.package_final",
            pkg.get("sha256") == FINAL_PKG and pkg.get("bytes") == FINAL_PKG_BYTES,
            f"manifest package={pkg.get('sha256')!r}/{pkg.get('bytes')!r} published={FINAL_PKG}/{FINAL_PKG_BYTES}",
        )
    else:
        ck.fail("metadata", "release_manifest.present", f"{release_manifest_rel} not committed (required: single-file release manifest without split parts)")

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
        if isinstance(counts.get("passed"), int) and isinstance(counts.get("total"), int):
            ck.add(
                "verifier",
                "p30.counts_all_passed",
                counts.get("failed") == 0 and counts["passed"] == counts["total"] and counts["total"] > 0,
                f"counts={counts}",
            )
        ck.add("verifier", "p30.package_sha_matches", spkg.get("sha256") == dsha, f"p30={spkg.get('sha256')!r} delivery={dsha!r}")
        ck.add("verifier", "p30.package_bytes_matches", str(spkg.get("bytes")) == str(dbytes), f"p30={spkg.get('bytes')!r} delivery={dbytes!r}")
        ck.add("verifier", "p30.full_pkg_recorded", bool(j.get("full_pkg")), f"full_pkg={j.get('full_pkg')!r}")
        sbi = summary.get("build_info") or {}
        if sbi:
            ck.add("verifier", "p30.build_info_sha_matches", sbi.get("pkg_sha256") == dsha, f"p30.summary.build_info.pkg_sha256={sbi.get('pkg_sha256')!r}")
            ck.add("verifier", "p30.build_info_single_file", sbi.get("split_release") == "0", f"split_release={sbi.get('split_release')!r}")
            ck.add("verifier", "p30.build_info_extras_321", sbi.get("extra_asset_file_count") == str(EXPECTED_EXTRAS), f"extra_asset_file_count={sbi.get('extra_asset_file_count')!r}")
            ck.add("verifier", "p30.build_info_elf_final", sbi.get("elf_sha256") in FINAL_ELFS, f"elf_sha256={sbi.get('elf_sha256')!r}")
            if sbi.get("prepared_movies_manifest_sha256") is not None:
                ck.add(
                    "verifier",
                    "p30.build_info_prepared_manifest_uniform720",
                    sbi.get("prepared_movies_manifest_sha256") == UNIFORM720_MANIFEST_SHA,
                    f"p30.summary.build_info.prepared_movies_manifest_sha256={sbi.get('prepared_movies_manifest_sha256')!r} expected {UNIFORM720_MANIFEST_SHA}",
                )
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
        if j.get("checks_failed") is not None:
            ck.add("verifier", "live.checks_failed_zero", j.get("checks_failed") == 0, f"checks_failed={j.get('checks_failed')!r}")
        if isinstance(j.get("checks_passed"), int) and isinstance(j.get("checks_total"), int):
            ck.add(
                "verifier",
                "live.checks_all_passed",
                j.get("checks_failed", 0) == 0 and j["checks_passed"] == j["checks_total"] and j["checks_total"] > 0,
                f"checks={j['checks_passed']}/{j['checks_total']} failed={j.get('checks_failed')!r}",
            )
        obs = j.get("observed")
        if isinstance(obs, dict):
            obs_ok = (
                obs.get("sha256") == dsha
                and (dbytes is None or obs.get("bytes") == dbytes)
                and obs.get("magic") in (None, PKG_MAGIC)
                and (dmd5 is None or obs.get("md5") in (None, dmd5))
            )
            ck.add(
                "verifier",
                "live.observed_matches_delivery",
                obs_ok,
                f"observed={{sha256={obs.get('sha256')!r} bytes={obs.get('bytes')!r} md5={obs.get('md5')!r} magic={obs.get('magic')!r}}} delivery={dsha!r}/{dbytes!r}/{dmd5!r}",
            )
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
    _audit_metadata_files(src, ck, meta_dir, release_manifest, sha_sums, sha_sums_text, report_tokens, build_info, dsha, dbytes)

    # ---- reproduce.sh commit sanity
    if reproduce_text:
        m = re.search(r"^#\s*repo_commit_at_build='([0-9a-f]{40})'$", reproduce_text, re.M)
        ck.add("metadata", "reproduce.commit_recorded", bool(m), f"repo_commit_at_build={'found' if m else 'missing'}")
        if m:
            ck.passed("metadata", "reproduce.repo_commit", m.group(1))
            ck.add("metadata", "reproduce.source_commit_final", m.group(1) == FINAL_SOURCE_COMMIT, f"repo_commit_at_build={m.group(1)!r} published source={FINAL_SOURCE_COMMIT}")
            if delivery.get("source_commit") is not None:
                ck.add(
                    "metadata",
                    "reproduce.source_commit_matches_delivery",
                    m.group(1) == delivery.get("source_commit"),
                    f"reproduce repo_commit_at_build={m.group(1)!r} delivery.source_commit={delivery.get('source_commit')!r}",
                )
            ck.add(
                "metadata",
                "reproduce.tag_or_ref_records_source",
                f"# repo_commit_at_build='{FINAL_SOURCE_COMMIT}'" in reproduce_text,
                f"reproduce.sh must record the final v2.1 source commit {FINAL_SOURCE_COMMIT}",
            )
        ck.add("metadata", "reproduce.mode_full", "PS4_PACKAGE_MODE='full'" in reproduce_text, "reproduce.sh lacks PS4_PACKAGE_MODE='full'")
        ck.add("metadata", "reproduce.single_file", "PS4_SPLIT_RELEASE='0'" in reproduce_text and "PS4_SPLIT_RELEASE='1'" not in reproduce_text, "reproduce.sh must pin PS4_SPLIT_RELEASE='0' (single full .pkg, no split)")
        manifest_lines = [ln for ln in reproduce_text.splitlines() if "PS4_PREPARED_MOVIES_MANIFEST=" in ln]
        manifest_ok = any(
            re.search(r"PS4_PREPARED_MOVIES_MANIFEST=.*(uniform720|370f53cf)", ln, re.I)
            and "analysis/video/prepared_movies_manifest.json" not in ln
            and "4525faa9" not in ln.lower()
            for ln in manifest_lines
        ) and not any("analysis/video/prepared_movies_manifest.json" in ln for ln in manifest_lines)
        ck.add(
            "metadata",
            "reproduce.prepared_manifest_uniform720",
            manifest_ok,
            f"reproduce.sh must replay the agent-12 uniform720 prepared_movies_manifest (370f53cf...), not the stale action-policy analysis/video/prepared_movies_manifest.json (1df0c144...) or superseded a48 4525faa9...; lines={manifest_lines[:3]}",
        )
        n_extra_records = len(re.findall(r"^#\s*extra_file_at_build=", reproduce_text, re.M))
        bi_list_count = (bi or {}).get("extra_file_list_count")
        try:
            bi_list_count_int = int(bi_list_count) if bi_list_count is not None else None
        except ValueError:
            bi_list_count_int = None
        expected_records_ok = True
        if bi_list_count_int is not None:
            expected_records_ok = n_extra_records == bi_list_count_int == EXPECTED_EXTRA_FILE_LIST_COUNT
        ck.add(
            "metadata",
            "reproduce.extras_recorded",
            "PS4_EXTRA_FILES" in reproduce_text and "extra_file_at_build=" in reproduce_text and n_extra_records > 0,
            f"reproduce.sh must record the runtime staging (PS4_EXTRA_FILES / extra_file_at_build); records={n_extra_records}",
        )
        ck.add(
            "metadata",
            "reproduce.extra_file_records",
            expected_records_ok,
            f"reproduce extra_file_at_build records={n_extra_records} build-info extra_file_list_count={bi_list_count!r} expected={EXPECTED_EXTRA_FILE_LIST_COUNT}",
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

    # ---- optional local pkg hash (single streaming pass: sha256 + md5)
    pkg_info = None
    if args.pkg:
        pp = Path(args.pkg)
        if not pp.is_file():
            ck.fail("pkg", "pkg.exists", f"{pp} not found")
        else:
            h, head, md5 = sha256_file(pp)
            nbytes = pp.stat().st_size
            pkg_info = {"path": str(pp), "sha256": h, "bytes": nbytes, "md5": md5, "magic": (head or b"").hex()}
            spr_local = stale_pkg_reason(h)
            ck.add("pkg", "pkg.sha256_matches_delivery", h == dsha, f"local={h} delivery={dsha}")
            ck.add("pkg", "pkg.sha256_matches_final", h == FINAL_PKG, f"local={h} published={FINAL_PKG}")
            ck.add("pkg", "pkg.not_stale_pkg", spr_local is None, f"sha256 is forbidden stale PKG: {spr_local or 'ok'}")
            ck.add("pkg", "pkg.bytes_matches_delivery", nbytes == dbytes, f"local={nbytes} delivery={dbytes}")
            ck.add("pkg", "pkg.md5_matches_delivery", dmd5 is None or md5 == dmd5, f"local={md5} delivery={dmd5!r}")
            ck.add("pkg", "pkg.md5_matches_final", md5 == FINAL_PKG_MD5, f"local={md5} published={FINAL_PKG_MD5}")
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


def _audit_metadata_files(
    src: Source,
    ck: Checks,
    meta_dir: str,
    release_manifest: Any,
    sha_sums: dict[str, str] | None,
    sha_sums_text: str | None,
    report_tokens: set[str],
    build_info: dict[str, str] | None,
    dsha: str | None,
    dbytes: int | None,
) -> None:
    if dsha is not None and sha_sums is None:
        ck.fail("metadata", "sha256sums.present", f"{meta_dir}/SHA256SUMS.txt missing or has no parseable entries")
    if release_manifest is not None and isinstance(release_manifest.get("files"), list):
        checked = 0
        bad: list[str] = []
        missing: list[str] = []
        for rec in release_manifest["files"]:
            if not isinstance(rec, dict) or not isinstance(rec.get("name"), str):
                continue
            name = rec["name"]
            b = src.read_bytes(f"{meta_dir}/{name}")
            if b is None:
                missing.append(name)
                continue
            checked += 1
            got = sha256_bytes(b)
            if got != rec.get("sha256") or len(b) != rec.get("bytes"):
                bad.append(f"{name}: actual={got}/{len(b)} manifest={rec.get('sha256')}/{rec.get('bytes')}")
        ck.add("metadata", "release_manifest.file_hashes_match", not bad and not missing, f"checked={checked} mismatches={bad} missing={missing}")
    if sha_sums is not None:
        checked = 0
        bad2: list[str] = []
        missing2: list[str] = []
        for name, want in sha_sums.items():
            if name.lower().endswith(".pkg"):
                continue  # the multi-GB PKG itself is not committed under release_metadata/
            b = src.read_bytes(f"{meta_dir}/{name}")
            if b is None:
                missing2.append(name)
                continue
            checked += 1
            got = sha256_bytes(b)
            if got != want:
                bad2.append(f"{name}: actual={got} sums={want}")
        ck.add(
            "metadata",
            "sha256sums.match_committed_files",
            not bad2 and not missing2,
            f"entries={len(sha_sums)} checked={checked} mismatches={bad2} missing={missing2}",
        )
        parts_in_sums = _part_like(list(sha_sums))
        ck.add("metadata", "sha256sums.no_split_parts", not parts_in_sums, f"split-part entries: {parts_in_sums}")
        sum_names = set(sha_sums)
        if release_manifest is not None and isinstance(release_manifest.get("files"), list):
            mnames = {r.get("name") for r in release_manifest["files"] if isinstance(r, dict) and isinstance(r.get("name"), str)}
            missing_sums = sorted(n for n in mnames if n not in sum_names)
            if dsha is not None:
                ck.add("metadata", "sha256sums.covers_manifest_files", not missing_sums, f"missing_in_sums={missing_sums}")
            else:
                ck.warn("metadata", "sha256sums.covers_manifest_files", not missing_sums, f"missing_in_sums={missing_sums}")
        committed_meta = [p.rsplit("/", 1)[-1] for p in src.list_files(meta_dir) if p.rsplit("/", 1)[-1] != "SHA256SUMS.txt"]
        uncovered = sorted(n for n in committed_meta if n not in sum_names)
        if dsha is not None:
            ck.add("metadata", "sha256sums.covers_metadata_files", not uncovered, f"metadata files without a SHA256SUMS entry: {uncovered}")
    if dsha is not None:
        header = parse_sha256sums_header(sha_sums_text or "")
        hdr_sha = header.get("sha256")
        hdr_bytes = header.get("bytes")
        hdr_name = header.get("full_package")
        ck.add(
            "metadata",
            "sha256sums.header_final_pkg",
            bool(hdr_name and hdr_name.lower().endswith(".pkg"))
            and hdr_sha == dsha
            and (dbytes is None or str(hdr_bytes) == str(dbytes)),
            f"header full_package={hdr_name!r} bytes={hdr_bytes!r} sha256={hdr_sha!r} expected delivery={dsha!r}/{dbytes!r}",
        )
        if sha_sums is not None and hdr_name:
            ck.add(
                "metadata",
                "sha256sums.final_pkg_entry",
                sha_sums.get(hdr_name) == dsha,
                f"entries[{hdr_name!r}]={sha_sums.get(hdr_name)!r} delivery={dsha!r}",
            )


def _audit_github(args: argparse.Namespace, ck: Checks, dsha: str, dbytes: int | None, durl: str) -> dict[str, Any]:
    repo = args.github_repo
    headers = {"User-Agent": "dgps4-p93-agent10-consistency-audit", "Accept": "application/vnd.github+json"}
    out: dict[str, Any] = {"repo": repo, "tag": args.tag, "expected_assets": sorted(EXPECTED_RELEASE_ASSETS)}

    def get_json(url: str) -> tuple[int, Any]:
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            return e.code, None
        except Exception as e:  # pragma: no cover - network
            return -1, str(e)

    def get_bytes(url: str) -> tuple[int, bytes | None]:
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, None
        except Exception:  # pragma: no cover - network
            return -1, None

    def tag_blob(rel: str) -> bytes | None:
        try:
            p = subprocess.run(
                ["git", "-C", str(args.repo_root), "show", f"{args.tag}:{rel}"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            return p.stdout if p.returncode == 0 else None
        except Exception:
            return None

    st, rel = get_json(f"https://api.github.com/repos/{repo}/releases/tags/{args.tag}")
    out["release_http"] = st
    if st == 404 or not isinstance(rel, dict):
        ck.pending("github", "github.release_exists", f"GET /releases/tags/{args.tag} -> HTTP {st}")
    else:
        ck.passed(
            "github",
            "github.release_exists",
            f"id={rel.get('id')} draft={rel.get('draft')} prerelease={rel.get('prerelease')} published={rel.get('published_at')} target={rel.get('target_commitish')}",
        )
        out["release_id"] = rel.get("id")
        out["published_at"] = rel.get("published_at")
        ck.add("github", "github.release_not_draft", rel.get("draft") is False, f"draft={rel.get('draft')!r}")
        ck.warn("github", "github.release_prerelease", rel.get("prerelease") is True, f"prerelease={rel.get('prerelease')!r} (convention for fake/unsigned PKG releases)")
        ck.add(
            "github",
            "github.release_target_commit_final",
            rel.get("target_commitish") == FINAL_TAG_COMMIT,
            f"target_commitish={rel.get('target_commitish')!r} expected {FINAL_TAG_COMMIT}",
        )
        assets_raw = [a for a in rel.get("assets", []) if isinstance(a, dict)]
        names = sorted(str(a.get("name", "")) for a in assets_raw)
        out["assets"] = names
        ck.add(
            "github",
            "github.assets_exact_set",
            set(names) == set(EXPECTED_RELEASE_ASSETS),
            f"missing={sorted(set(EXPECTED_RELEASE_ASSETS) - set(names))} extra={sorted(set(names) - set(EXPECTED_RELEASE_ASSETS))}",
        )
        bad_parts = _part_like(names)
        ck.add("github", "github.release_no_split_parts", not bad_parts, f"split-part assets on GitHub release: {bad_parts}")
        pkg_assets = [n for n in names if n.lower().endswith(".pkg")]
        ck.add("github", "github.release_no_pkg_asset", not pkg_assets, f".pkg assets attached to GitHub release: {pkg_assets} (PKG must live on gofile, >2 GiB)")
        too_big = [a.get("name") for a in assets_raw if isinstance(a.get("size"), int) and a["size"] > 2 * 1024**3]
        ck.add("github", "github.release_no_over_2gib_asset", not too_big, f"assets >2 GiB (GitHub limit): {too_big}")
        body = str(rel.get("body") or "")
        ck.add("github", "github.body_has_final_pkg", (dsha in body) or bool(durl and durl in body), "release body must carry the final PKG sha256 and/or single-file delivery URL")
        ck.warn("github", "github.body_mentions_single_file", "single" in body.lower() or "one file" in body.lower(), "release body should state the package is ONE single .pkg file (no split parts)")
        ck.warn("github", "github.body_supersedes_v20", V20_TAG in body and "supersed" in body.lower(), "release body should state supersession of ps4-fake-pkg-v2.0")
        out["body_len"] = len(body)

        # Release assets: API digest/size pins, re-downloaded bytes, and committed tag blob comparison.
        digest_bad: list[str] = []
        missing_digest: list[str] = []
        downloaded_bad: list[str] = []
        exact_blob: list[str] = []
        crlf_only: list[str] = []
        blob_bad: list[str] = []
        blob_missing: list[str] = []
        asset_info: dict[str, Any] = {}
        for a in assets_raw:
            name = str(a.get("name", ""))
            exp = EXPECTED_RELEASE_ASSETS.get(name)
            if exp is None:
                continue
            ebytes, esha = exp
            dg = a.get("digest")
            if isinstance(dg, str) and dg.startswith("sha256:"):
                if dg.split(":", 1)[1] != esha:
                    digest_bad.append(f"{name}: api-digest={dg}")
            else:
                missing_digest.append(name)
            if a.get("size") != ebytes:
                digest_bad.append(f"{name}: api-size={a.get('size')!r} expected={ebytes}")
            st2, data = get_bytes(str(a.get("browser_download_url") or ""))
            actual_sha = sha256_bytes(data) if data is not None else None
            asset_info[name] = {
                "bytes": len(data) if data is not None else None,
                "sha256": actual_sha,
                "download_http": st2,
            }
            if data is None or actual_sha != esha or len(data) != ebytes:
                downloaded_bad.append(
                    f"{name}: actual={actual_sha}/{len(data) if data is not None else None} expected={esha}/{ebytes}"
                )
                continue
            blob_rel = RELEASE_ASSET_BLOBS.get(name)
            if not blob_rel:
                continue
            blob = tag_blob(blob_rel)
            if blob is None:
                blob_missing.append(f"{name} ({args.tag}:{blob_rel})")
                continue
            if blob == data:
                exact_blob.append(name)
            elif data == blob.replace(b"\n", b"\r\n"):
                if name.endswith(".json"):
                    try:
                        sem_eq = json.loads(blob) == json.loads(data)
                    except Exception:
                        sem_eq = False
                    if sem_eq:
                        crlf_only.append(name)
                    else:
                        blob_bad.append(f"{name}: asset differs by CRLF only but JSON semantics differ from tag blob")
                else:
                    blob_bad.append(f"{name}: asset differs by CRLF only from tag blob {blob_rel}")
            else:
                blob_bad.append(f"{name}: asset={actual_sha}/{len(data)} tag-blob={sha256_bytes(blob)}/{len(blob)}")
        out["asset_info"] = asset_info
        out["asset_exact_tag_blob"] = sorted(exact_blob)
        out["asset_crlf_only_json_equal"] = sorted(crlf_only)
        ck.add(
            "github",
            "github.assets_digests_match_published",
            not digest_bad and not missing_digest,
            f"mismatches={digest_bad} missing_api_digest={missing_digest}",
        )
        ck.add(
            "github",
            "github.assets_download_hashes_match_published",
            not downloaded_bad and len(asset_info) == len(EXPECTED_RELEASE_ASSETS),
            f"downloaded={len(asset_info)}/{len(EXPECTED_RELEASE_ASSETS)} mismatches={downloaded_bad}",
        )
        ck.add(
            "github",
            "github.assets_match_tag_blobs",
            not blob_bad and not blob_missing,
            f"exact={len(exact_blob)} crlf-only-json-equal={sorted(crlf_only)} mismatches={blob_bad} tag_blob_missing={blob_missing}",
        )
        ck.warn(
            "github",
            "github.assets_line_endings_match_tag_blobs",
            not crlf_only,
            f"assets uploaded with CRLF while committed tag blobs are LF (byte digest differs, JSON semantics equal): {sorted(crlf_only)}",
        )
    # tag -> commit
    try:
        p = subprocess.run(
            ["git", "-C", str(args.repo_root), "rev-parse", f"refs/tags/{args.tag}^{{commit}}"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
        if p.returncode == 0:
            out["tag_commit"] = p.stdout.decode().strip()
            ck.passed("github", "github.tag_commit_local", out["tag_commit"])
            ck.add(
                "github",
                "github.tag_commit_matches_final",
                out["tag_commit"] == FINAL_TAG_COMMIT,
                f"local tag commit={out['tag_commit']!r} expected {FINAL_TAG_COMMIT}",
            )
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
        "tool": "tools/ps4/p93/agent10/audit_p93_release_consistency.py",
        "upstream_tool": UPSTREAM_TOOL,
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
