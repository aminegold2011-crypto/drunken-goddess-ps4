#!/usr/bin/env python3
"""p95 helper agent-25: independent fail-closed truth audit of the published
ps4-fake-pkg-v2.1 release metadata / crash-fix payload / provenance.

This tool is OFFLINE: it reads a local directory holding the release assets
downloaded from the GitHub release ``ps4-fake-pkg-v2.1`` plus the saved GitHub
release JSON, and inspects the local git repository for tag/tree/ancestry
facts. It never invents a PASS: every check is computed from real bytes or
git objects, and failures are reported with exact expected vs actual values.

Checks are grouped:
  * release_metadata_integrity  - asset hashes vs GitHub digests, SHA256SUMS,
    release-manifest, final_delivery, build-info, package-report, committed
    evidence blobs at the tag.
  * package_payload_crash_fix   - the 3 boot pins, uniform720 prepared movies
    manifest (3 paths), absence of stale action-policy manifest 1df0c144, 7
    shader binaries, bundle + validation facts recorded in package-report.
  * provenance_tag_vs_source    - whether the tagged tree can rebuild the
    declared source / embed the shipped ELF, and how it relates to main/p95/p93.
  * release_notes_truth         - release body + reports truthfulness (honest
    disclosures present, no RELEASE_READY/console-verified overclaims).
  * original_game_pins          - original-derived pins (original exe/pak
    hashes in analysis/ps4/original_runtime_inputs.json; boot pins; uniform720
    85/85 movie payload bytes/sha in committed p93 evidence at the tag).
  * console_verification        - sign-off table truthfulness + presence of
    real PS4 hardware evidence (blocker: none exists).

Exit codes:
  0  audit ran and release_truth == "TRUTHFUL_BLOCKED_CONSISTENT" or better
     (i.e. no audit-defect beyond honestly-declared blockers)... NOTE: this
     release is expected to be BLOCKED; exit 2 when any blocker check fails
     (truthful BLOCKED verdict), exit 3 when release metadata is false/inconsistent.
Run with --out to persist the JSON report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Pinned expectations (canonical ps4-fake-pkg-v2.1 release / crash fix)
# ---------------------------------------------------------------------------
TAG_NAME = "ps4-fake-pkg-v2.1"
TAG_COMMIT = "35e15deebadc136b9ad76ed51be3d407c6d2afa2"
DECLARED_SOURCE_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
P95_TIP_DEFAULT = "4bf6eace09bed2e67c4a5e47717a58f98bb63a49"
P93_TIP_DEFAULT = "d8d0a25f634d0058f6997891dc3a73ffde1f6945"

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
PKG_BYTES = 2784952320
PKG_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
PKG_MAGIC = "7f434e54"
ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
ELF_BYTES = 8561560
EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_BYTES = 6904240
OELF_SHA = "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3"
OELF_BYTES = 8797320
PREPARED_MOVIES_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
PREPARED_MOVIES_BYTES = 292017
STALE_MOVIES_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
PKG_REPORT_SHA = "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"
PKG_REPORT_BYTES = 272190
BUILD_INFO_SHA = "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc"
BUILD_INFO_BYTES = 2776
REPRODUCE_SHA = "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"
REPRODUCE_BYTES = 96268
RELEASE_MANIFEST_SHA = "732400311ee014b32faa07e1c0f5b8e9f8665f1b0a27bd663e92b7624fd87cdf"
RELEASE_MANIFEST_BYTES = 789
SHA256SUMS_SHA = "ff70bcb4a9e05008a731c495dda0beeb688d80c46061f2c70627a821096d96b3"
SHA256SUMS_BYTES = 646
FINAL_DELIVERY_SHA = "c0cc0e1b055ecdb4847fee4ce379b8417e9f89cf97dc56d49c955b2d1e8cc43b"
FINAL_DELIVERY_BYTES = 2383
LIVE_VERIFY_SHA = "d3caf85c06a8aaa51a9cd10a3f1406101ec1dfe735ccebfa565c7e53d6fec3d1"
LIVE_VERIFY_BYTES = 14826
P30_ARTIFACT_SHA = "18245bd2ab5e898c37550461df99c12366eceea06aee5d8465f1062925724127"
P30_ARTIFACT_BYTES = 38239
BUNDLE_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
BUNDLE_REF_SHA = "11333767ea300b7153ba3d2e4272a03c6361a99ac2940fad1591114e7036c85c"
OPENORBIS_SHA = "3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"
V20_PREV_SHA = "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866"
INTERIM_SHA = "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191"
INTERIM_BYTES = 2783248384
IMPLICIT_REPORT_SHA = "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"

EXPECTED_RELEASE_ASSETS = {
    "build-info.txt": (BUILD_INFO_BYTES, BUILD_INFO_SHA),
    "final_delivery.json": (FINAL_DELIVERY_BYTES, FINAL_DELIVERY_SHA),
    "live_release_verification_v21.json": (LIVE_VERIFY_BYTES, LIVE_VERIFY_SHA),
    "package-report.json": (PKG_REPORT_BYTES, PKG_REPORT_SHA),
    "release-manifest.json": (RELEASE_MANIFEST_BYTES, RELEASE_MANIFEST_SHA),
    "reproduce.sh": (REPRODUCE_BYTES, REPRODUCE_SHA),
    "SHA256SUMS.txt": (SHA256SUMS_BYTES, SHA256SUMS_SHA),
    "verify_p30_release_v21_artifact.json": (P30_ARTIFACT_BYTES, P30_ARTIFACT_SHA),
}

# Raw assets committed at the tag under reports/evidence/p93/release_metadata/
RAW_COMMITTED_MAP = {
    "build-info.txt": "reports/evidence/p93/release_metadata/build-info.txt",
    "package-report.json": "reports/evidence/p93/release_metadata/package-report.json",
    "reproduce.sh": "reports/evidence/p93/release_metadata/reproduce.sh",
    "release-manifest.json": "reports/evidence/p93/release_metadata/release-manifest.json",
    "SHA256SUMS.txt": "reports/evidence/p93/release_metadata/SHA256SUMS.txt",
}
# JSON assets committed at the tag; release upload bytes are CRLF, blobs LF.
JSON_COMMITTED_MAP = {
    "final_delivery.json": "reports/evidence/p93/final_delivery.json",
    "live_release_verification_v21.json": "reports/evidence/p93/live_release_verification_v21.json",
    "verify_p30_release_v21_artifact.json": "reports/evidence/p93/verify_p30_release_v21_artifact.json",
}

BOOT_PINS = [
    ("analysis/gameplay/blueprint_probe.json",
     "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9", 119926),
    ("analysis/gameplay/extracted/event_scripts/title.json",
     "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d", 8457),
    ("analysis/video/video_inventory.json",
     "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817", 491557),
]

SHADER_PINS = [
    ("assets/shaders/clear.frag.sb", "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630", 240),
    ("assets/shaders/dg_2d.frag.sb", "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192", 340),
    ("assets/shaders/dg_2d.vert.sb", "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d", 228),
    ("assets/shaders/dg_scene3d.frag.sb", "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb", 384),
    ("assets/shaders/dg_scene3d.vert.sb", "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3", 308),
    ("assets/shaders/tri_static.frag.sb", "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f", 248),
    ("assets/shaders/tri_static.vert.sb", "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c", 304),
]

MOVIE_MANIFEST_PATHS = [
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
]

# Original game key files (original cache evidence, analysis/ps4/original_runtime_inputs.json)
ORIGINAL_EXE_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ORIGINAL_EXE_BYTES = 151393064
ORIGINAL_PAK_SHA = "5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb"
ORIGINAL_PAK_BYTES = 592471391
ORIGINAL_UNIFORM720_OUTPUT_BYTES = 118386369
ORIGINAL_UNIFORM720_INPUT_BYTES = 484012981
ORIGINAL_UNIFORM720_SOURCE_MANIFEST = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
UNIFORM720_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"

FORBIDDEN_BODY_CLAIMS = [
    (r"release[ _-]?ready", "RELEASE_READY claim"),
    (r"console[ _-]verified", "console-verified claim"),
    (r"verified on ps4", "verified on PS4 claim"),
    (r"ps4[ _-]verified", "PS4-verified claim"),
    (r"crash[ _-]fixed on ps4", "crash fixed on PS4 claim"),
    (r"hardware[ _-]verified", "hardware-verified claim"),
    (r"all (12 )?gates pass", "all gates pass claim"),
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def git_ok(repo: Path, *args: str) -> bool:
    return run_git(repo, *args).returncode == 0


def git_out(repo: Path, *args: str) -> str:
    r = run_git(repo, *args)
    return r.stdout.strip()


def git_blob(repo: Path, ref: str, path: str) -> bytes | None:
    r = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{path}"],
                       capture_output=True)
    return r.stdout if r.returncode == 0 else None


def git_tree_id(repo: Path, spec: str) -> str:
    return git_out(repo, "rev-parse", spec)


def git_ancestor(repo: Path, older: str, newer: str) -> tuple[bool, str]:
    r = run_git(repo, "merge-base", "--is-ancestor", older, newer)
    mb = git_out(repo, "merge-base", older, newer)
    return r.returncode == 0, mb


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def load_json_bytes(data: bytes):
    return json.loads(data.decode("utf-8", errors="replace").lstrip("\ufeff"))


def load_json_file(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))


class Audit:
    def __init__(self, release_dir: Path, repo: Path, release_json: Path | None,
                 p95_tip: str, p93_tip: str, main_ref: str):
        self.release_dir = release_dir
        self.repo = repo
        self.release_json = release_json
        self.p95_tip = p95_tip
        self.p93_tip = p93_tip
        self.main_ref = main_ref
        self.checks: list[dict] = []
        self.notes: list[dict] = []
        self.facts: dict = {}
        self.files: dict[str, Path] = {}

    def check(self, cid: str, group: str, ok: bool, detail: str, severity: str = "blocker"):
        self.checks.append({
            "id": cid, "group": group, "ok": bool(ok),
            "severity": severity, "detail": detail,
        })

    def note(self, nid: str, group: str, detail: str):
        self.notes.append({"id": nid, "group": group, "detail": detail})

    # -- top-level --------------------------------------------------------
    def run(self) -> dict:
        self._load_release_dir()
        self._group_release_metadata()
        self._group_payload_crash_fix()
        self._group_provenance()
        self._group_notes_truth()
        self._group_original_pins()
        self._group_console()
        return self._summarize()

    def _load_release_dir(self):
        if self.release_dir.is_dir():
            for p in sorted(self.release_dir.iterdir()):
                if p.is_file():
                    self.files[p.name] = p

    # -- Group A ----------------------------------------------------------
    def _group_release_metadata(self):
        g = "release_metadata_integrity"
        rj = None
        if self.release_json and self.release_json.is_file():
            try:
                rj = load_json_file(self.release_json)
            except Exception as exc:  # noqa: BLE001
                self.check("a01_release_json_parse", g, False, f"release JSON parse error: {exc}")
        else:
            self.check("a01_release_json_present", g, False, "release JSON not supplied/missing")

        # a01 release JSON fields
        if rj is not None:
            fields = {
                "tag_name": rj.get("tag_name"),
                "draft": rj.get("draft"),
                "prerelease": rj.get("prerelease"),
                "target_commitish": rj.get("target_commitish"),
                "published_at": rj.get("published_at"),
                "name": rj.get("name"),
            }
            self.facts["release_json"] = fields
            ok = (fields["tag_name"] == TAG_NAME and fields["draft"] is False
                  and fields["prerelease"] is True
                  and str(fields["target_commitish"] or "").startswith(TAG_COMMIT)
                  and bool(fields["published_at"]))
            self.check(
                "a01_release_json_fields", g, ok,
                f"tag_name={fields['tag_name']!r} draft={fields['draft']!r} "
                f"prerelease={fields['prerelease']!r} target_commitish={fields['target_commitish']!r} "
                f"published_at={fields['published_at']!r} (expect prerelease=true, draft=false, "
                f"tag={TAG_NAME}, target={TAG_COMMIT}, published)")

            # a02 asset set vs release JSON
            rj_assets = {a.get("name"): a for a in rj.get("assets", [])}
            missing = sorted(set(rj_assets) - set(self.files))
            extra = sorted(set(self.files) - set(rj_assets))
            self.check(
                "a02_release_asset_set", g,
                not missing and not extra and set(rj_assets) == set(EXPECTED_RELEASE_ASSETS),
                f"release JSON assets={len(rj_assets)} local files={len(self.files)} "
                f"missing={missing} extra={extra} "
                f"expected_set_match={set(rj_assets) == set(EXPECTED_RELEASE_ASSETS)}")

            # a03/a04 sha + size vs GitHub digest
            bad_sha, bad_size = [], []
            for name, a in sorted(rj_assets.items()):
                if name not in self.files:
                    continue
                p = self.files[name]
                digest = str(a.get("digest") or "")
                actual = sha256_file(p)
                if digest != f"sha256:{actual}":
                    bad_sha.append(f"{name}: gh={digest} actual=sha256:{actual}")
                if p.stat().st_size != a.get("size"):
                    bad_size.append(f"{name}: gh={a.get('size')} actual={p.stat().st_size}")
            self.check("a03_release_assets_sha_match_github_digest", g, not bad_sha,
                       "all assets match GitHub digest" if not bad_sha else "; ".join(bad_sha))
            self.check("a04_release_assets_sizes_match_github", g, not bad_size,
                       "all asset sizes match GitHub metadata" if not bad_size else "; ".join(bad_size))
        else:
            self.check("a02_release_asset_set", g, False, "skipped: release JSON missing")

        # a05 pinned critical assets (name, bytes, sha)
        bad = []
        for name, (size, sha) in EXPECTED_RELEASE_ASSETS.items():
            p = self.files.get(name)
            if p is None:
                bad.append(f"{name}: missing")
            elif p.stat().st_size != size or sha256_file(p) != sha:
                bad.append(f"{name}: bytes={p.stat().st_size} sha={sha256_file(p)} expected={size}/{sha}")
        self.check("a05_pinned_release_assets", g, not bad,
                   f"8/8 pinned assets match" if not bad else "; ".join(bad))

        # load JSON assets if present
        pr = fd = bi = rm = sums = None
        try:
            if "package-report.json" in self.files:
                pr = load_json_file(self.files["package-report.json"])
            if "final_delivery.json" in self.files:
                fd = load_json_file(self.files["final_delivery.json"])
            if "build-info.txt" in self.files:
                bi = parse_kv(self.files["build-info.txt"].read_text(encoding="utf-8", errors="replace"))
            if "release-manifest.json" in self.files:
                rm = load_json_file(self.files["release-manifest.json"])
            if "SHA256SUMS.txt" in self.files:
                sums = self.files["SHA256SUMS.txt"].read_text(encoding="utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001
            self.check("a06_metadata_json_parse", g, False, f"metadata parse error: {exc}")

        # a06 package-report self hash
        self.check("a06_package_report_sha_self", g,
                   "package-report.json" in self.files and sha256_file(self.files["package-report.json"]) == PKG_REPORT_SHA,
                   f"package-report sha={sha256_file(self.files['package-report.json']) if 'package-report.json' in self.files else 'missing'} expected={PKG_REPORT_SHA}")

        # a07 SHA256SUMS pkg pin + single-file comment
        if sums is not None:
            lines = [ln.strip() for ln in sums.splitlines()]
            body_lines = [ln for ln in lines if ln and not ln.startswith("#")]
            entries = {}
            dup = []
            for ln in body_lines:
                m = re.match(r"^([0-9a-f]{64})\s+\*?(\S+)$", ln)
                if not m:
                    dup.append(f"unparsable:{ln[:80]}")
                    continue
                if m.group(2) in entries:
                    dup.append(f"duplicate:{m.group(2)}")
                entries[m.group(2)] = m.group(1)
            full_comment = [ln for ln in lines if ln.startswith("# full_package=")]
            single_comment = [ln for ln in lines if "single-file release" in ln]
            ok_pkg = (entries.get(PKG_NAME) == PKG_SHA and len(full_comment) == 1
                      and f"bytes={PKG_BYTES}" in full_comment[0]
                      and f"sha256={PKG_SHA}" in full_comment[0]
                      and len(single_comment) == 1)
            self.check("a07_sha256sums_pkg_pin", g, ok_pkg and not dup,
                       f"pkg_pinned={entries.get(PKG_NAME) == PKG_SHA} full_package_comment={len(full_comment)} "
                       f"single_file_comment={len(single_comment)} bad_lines={dup}")
            # a08 local entries match actual files
            need = {"package-report.json", "build-info.txt", "reproduce.sh", "release-manifest.json"}
            mism, missing_ent = [], []
            for name, sha in entries.items():
                if name == PKG_NAME:
                    continue
                if name not in self.files:
                    missing_ent.append(name)
                elif sha256_file(self.files[name]) != sha:
                    mism.append(f"{name}: listed={sha} actual={sha256_file(self.files[name])}")
            missing_need = sorted(need - set(entries))
            self.check("a08_sha256sums_local_entries", g,
                       not mism and not missing_ent and not missing_need,
                       f"entries={len(entries)} mismatches={mism} missing_files={missing_ent} required_missing={missing_need}")
        else:
            self.check("a07_sha256sums_pkg_pin", g, False, "SHA256SUMS.txt missing")
            self.check("a08_sha256sums_local_entries", g, False, "SHA256SUMS.txt missing")

        # a09/a10 release-manifest
        if rm is not None:
            pkg = rm.get("package") or {}
            files_list = rm.get("files") or []
            by_name = {f.get("name"): f for f in files_list}
            expected_files = {
                "package-report.json": (PKG_REPORT_BYTES, PKG_REPORT_SHA),
                "build-info.txt": (BUILD_INFO_BYTES, BUILD_INFO_SHA),
                "reproduce.sh": (REPRODUCE_BYTES, REPRODUCE_SHA),
            }
            ok = (rm.get("schema") == "dg.ps4-release-single/1"
                  and pkg.get("name") == PKG_NAME and pkg.get("bytes") == PKG_BYTES
                  and pkg.get("sha256") == PKG_SHA and pkg.get("magic") == PKG_MAGIC
                  and "parts" not in rm
                  and set(by_name) == set(expected_files)
                  and all(by_name[n].get("bytes") == s and by_name[n].get("sha256") == h
                          for n, (s, h) in expected_files.items()))
            self.check("a09_release_manifest_valid", g, ok,
                       f"schema={rm.get('schema')} package={pkg.get('name')}/{pkg.get('bytes')}/{pkg.get('sha256')} "
                       f"files={sorted(by_name)} parts_present={'parts' in rm}")
            bad = []
            for n, f in by_name.items():
                p = self.files.get(n)
                if p is None or p.stat().st_size != f.get("bytes") or sha256_file(p) != f.get("sha256"):
                    bad.append(n)
            self.check("a10_release_manifest_files_match_actual", g, not bad,
                       "all manifest-listed files match actual bytes/sha" if not bad else f"mismatch: {bad}")
        else:
            self.check("a09_release_manifest_valid", g, False, "release-manifest.json missing")
            self.check("a10_release_manifest_files_match_actual", g, False, "release-manifest.json missing")

        # a11/a12 final_delivery
        if fd is not None:
            exp = {
                "schema": "dgps4.p93.final-delivery/1",
                "name": PKG_NAME, "filename": PKG_NAME,
                "size": PKG_BYTES, "bytes": PKG_BYTES, "sha256": PKG_SHA,
                "md5": PKG_MD5, "magic": PKG_MAGIC,
                "single_file": True, "split_release": "0",
                "release_tag": TAG_NAME, "source_commit": DECLARED_SOURCE_COMMIT,
                "embedded_elf_sha256": ELF_SHA, "embedded_elf_bytes": ELF_BYTES,
                "embedded_eboot_sha256": EBOOT_SHA, "embedded_oelf_sha256": OELF_SHA,
                "prepared_movies_manifest_sha256": PREPARED_MOVIES_SHA,
                "shader_manifest_sha256": SHADER_MANIFEST_SHA,
                "package_report_sha256": PKG_REPORT_SHA,
                "bundle_reference_label": "bundle-uniform720-v2",
                "bundle_manifest_sha256": BUNDLE_MANIFEST_SHA,
                "bundle_reference_file_sha256": BUNDLE_REF_SHA,
                "openorbis_sha256": OPENORBIS_SHA,
                "extra_asset_file_count": 321,
                "host": "gofile.io",
                "downloadPage": "https://gofile.io/d/mIkbc6ge",
                "url": "https://gofile.io/d/mIkbc6ge",
                "content_code": "EEzPvoWF", "folder_code": "mIkbc6ge",
                "file_id": "e0e540b3-c54d-4588-8dbd-55a3aa9aa773",
                "server": "store-eu-par-22", "uploaded_utc": "2027-01-01T00:44:22Z",
                "label": "ps4-fake-pkg-v2.1 final single-file",
            }
            diff = [f"{k}: got={fd.get(k)!r} expect={v!r}" for k, v in exp.items() if fd.get(k) != v]
            self.check("a11_final_delivery_identity", g, not diff,
                       "all final_delivery identity fields match" if not diff else "; ".join(diff[:8]))
            mirrors = fd.get("mirrors") or []
            m_urls = {m.get("url") for m in mirrors if isinstance(m, dict)}
            sup = fd.get("supersedes") or {}
            ok = ({"https://gofile.io/d/shdjU7So", "https://gofile.io/d/bIQhZEZ8"} <= m_urls
                  and sup.get("tag") == "ps4-fake-pkg-v2.0" and sup.get("sha256") == V20_PREV_SHA)
            self.check("a12_final_delivery_mirrors_supersession", g, ok,
                       f"mirrors={sorted(m_urls)} supersedes={sup}")
        else:
            self.check("a11_final_delivery_identity", g, False, "final_delivery.json missing")
            self.check("a12_final_delivery_mirrors_supersession", g, False, "final_delivery.json missing")

        # a13 build-info
        if bi is not None:
            exp_bi = {
                "render_ps4_gnm": "ON", "package_mode": "full", "package_dry_run": "0",
                "split_release": "0", "content_id": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                "title_id": "DGOD00001", "version": "1.00",
                "openorbis_sha256": OPENORBIS_SHA,
                "elf_bytes": str(ELF_BYTES), "elf_sha256": ELF_SHA,
                "eboot_bytes": str(EBOOT_BYTES), "eboot_sha256": EBOOT_SHA,
                "oelf_bytes": str(OELF_BYTES), "oelf_sha256": OELF_SHA,
                "pkg_name": PKG_NAME, "pkg_bytes": str(PKG_BYTES), "pkg_sha256": PKG_SHA,
                "pkg_magic": PKG_MAGIC, "packaging": "ok", "report_status": "ok",
                "prepared_movies_manifest_sha256": PREPARED_MOVIES_SHA,
                "extra_file_count": "321", "extra_asset_file_count": "321",
                "extra_asset_total_bytes": "191388946",
                "bundle_build_id": "game-bundle-v2", "bundle_manifest_sha256": BUNDLE_MANIFEST_SHA,
                "bundle_packs": "10", "bundle_entries": "2681", "bundle_loose_entries": "85",
                "bundle_loose_hashes_verified": "85",
                "bundle_pack_bytes": "2444803422", "bundle_loose_bytes": "118386369",
                "bundle_total_bytes": "2563189791", "bundle_budget_bytes": "2684354560",
                "bundle_budget_compliant": "true", "bundle_reference_verified": "true",
                "bundle_reference_label": "bundle-uniform720-v2",
                "app_eboot_sha256": EBOOT_SHA, "pkg_validate_ok_checks": "28",
                "pkg_validate_fail_checks": "0", "pkg_listentries_entries": "14",
                "pkg_extract_checked_files": "421", "pkg_extract_matched_files": "421",
                "bundle_manifest_sha256": BUNDLE_MANIFEST_SHA,
            }
            diff = [f"{k}: got={bi.get(k)!r} expect={v!r}" for k, v in exp_bi.items() if bi.get(k) != v]
            self.check("a13_build_info_identity", g, not diff,
                       "all build-info fields match" if not diff else "; ".join(diff[:8]))
            # known mislabel (warn)
            pr_key = bi.get("pkg_report_sha256")
            self.check("a14_build_info_pkg_report_sha_key", g, pr_key == PKG_REPORT_SHA,
                       f"build-info pkg_report_sha256={pr_key} vs package-report.json sha={PKG_REPORT_SHA} "
                       f"(key currently carries PKG sha {PKG_SHA}; key misnomer, non-blocking)",
                       severity="warn")
        else:
            self.check("a13_build_info_identity", g, False, "build-info.txt missing")

        # a15 cross consistency
        if fd is not None and pr is not None and bi is not None:
            cross_ok = (fd.get("sha256") == pr.get("package", {}).get("sha256") == bi.get("pkg_sha256")
                        and fd.get("bytes") == pr.get("package", {}).get("bytes") == int(bi.get("pkg_bytes", -1))
                        and fd.get("embedded_elf_sha256") == pr.get("app", {}).get("elf", {}).get("sha256")
                        and fd.get("embedded_elf_bytes") == pr.get("app", {}).get("elf", {}).get("bytes")
                        and fd.get("embedded_eboot_sha256") == pr.get("app", {}).get("eboot", {}).get("sha256") == bi.get("eboot_sha256")
                        and fd.get("extra_asset_file_count") == pr.get("extra_asset_file_count") == 321
                        and fd.get("package_report_sha256") == sha256_file(self.files["package-report.json"]))
            self.check("a15_metadata_cross_consistency", g, cross_ok,
                       "final_delivery / package-report / build-info agree on pkg+ELF+eboot+extras+report sha")
        else:
            self.check("a15_metadata_cross_consistency", g, False, "one of final_delivery/package-report/build-info missing")

        # a16 reproduce.sh pinned fields + external refs fact
        if "reproduce.sh" in self.files:
            rs = self.files["reproduce.sh"].read_text(encoding="utf-8", errors="replace")
            m_commit = re.search(r"repo_commit_at_build='([^']+)'", rs)
            m_split = re.search(r"# split_release=(\S+)", rs)
            m_mode = re.search(r"# mode=(\S+) dry_run=(\S+)", rs)
            a30 = rs.count("dgps4-a30")
            extra_lines = rs.count("# extra_file_at_build=")
            self.facts["reproduce"] = {
                "lines": len(rs.splitlines()),
                "repo_commit_at_build": m_commit.group(1) if m_commit else None,
                "split_release": m_split.group(1) if m_split else None,
                "mode": m_mode.groups() if m_mode else None,
                "external_a30_refs": a30,
                "extra_file_at_build_lines": extra_lines,
                "has_ps4_split_release_0": "PS4_SPLIT_RELEASE='0'" in rs,
            }
            ok = (m_commit is not None and m_commit.group(1) == DECLARED_SOURCE_COMMIT
                  and m_split is not None and m_split.group(1) == "0"
                  and m_mode is not None and m_mode.group(1) == "full"
                  and "PS4_SPLIT_RELEASE='0'" in rs)
            self.check("a16_reproduce_script_pins", g, ok,
                       f"repo_commit={self.facts['reproduce']['repo_commit_at_build']} split={self.facts['reproduce']['split_release']} "
                       f"mode={self.facts['reproduce']['mode']} external_a30_refs={a30} extra_inputs={extra_lines}")
        else:
            self.check("a16_reproduce_script_pins", g, False, "reproduce.sh missing")

        # a17/a18 committed evidence at tag
        committed_raw_ok, committed_raw_bad = True, []
        for name, path in RAW_COMMITTED_MAP.items():
            if name not in self.files:
                committed_raw_bad.append(f"{name}: missing local")
                continue
            blob = git_blob(self.repo, TAG_COMMIT, path)
            if blob is None:
                committed_raw_bad.append(f"{name}: missing at tag {path}")
                continue
            if sha256_file(self.files[name]) != sha256_bytes(blob):
                committed_raw_bad.append(f"{name}: release sha != tag blob sha {sha256_bytes(blob)}")
        committed_raw_ok = not committed_raw_bad
        self.check("a17_tag_committed_raw_assets_match", g, committed_raw_ok,
                   "5/5 raw release assets byte-identical to tag blobs" if committed_raw_ok else "; ".join(committed_raw_bad))

        json_bad, crlf_notes = [], []
        for name, path in JSON_COMMITTED_MAP.items():
            if name not in self.files:
                json_bad.append(f"{name}: missing local")
                continue
            blob = git_blob(self.repo, TAG_COMMIT, path)
            if blob is None:
                json_bad.append(f"{name}: missing at tag {path}")
                continue
            rel = load_json_file(self.files[name])
            com = load_json_bytes(blob)
            if rel != com:
                json_bad.append(f"{name}: JSON differs from tag blob")
            else:
                raw_same = self.files[name].read_bytes() == blob
                crlf_notes.append(f"{name}: raw_equal={raw_same} release_size={self.files[name].stat().st_size} tag_blob_size={len(blob)}")
        self.check("a18_tag_committed_json_assets_semantically_equal", g, not json_bad,
                   "; ".join(json_bad) if json_bad else "; ".join(crlf_notes))
        self.facts["json_asset_byte_differences"] = crlf_notes

        # a19/a20 attached verifier evidence claims
        try:
            p30 = load_json_file(self.files["verify_p30_release_v21_artifact.json"])
            cnt = p30.get("counts") or {}
            ok = (p30.get("verdict") == "PASS" and p30.get("ok") is True
                  and p30.get("mode") == "release"
                  and cnt.get("failed") == 0 and cnt.get("passed") == cnt.get("total")
                  and cnt.get("total", 0) >= 160
                  and not p30.get("errors"))
            self.check("a19_attached_p30_artifact_verifier_claim", g, ok,
                       f"verdict={p30.get('verdict')} ok={p30.get('ok')} mode={p30.get('mode')} counts={cnt} errors={len(p30.get('errors') or [])}")
        except Exception as exc:  # noqa: BLE001
            self.check("a19_attached_p30_artifact_verifier_claim", g, False, f"parse error: {exc}")
        try:
            live = load_json_file(self.files["live_release_verification_v21.json"])
            ok = (live.get("verdict") == "PASS" and live.get("ok") is True
                  and live.get("passed") is True
                  and live.get("checks_failed") == 0
                  and live.get("checks_passed") == live.get("checks_total")
                  and live.get("sha256") == PKG_SHA and live.get("bytes") == PKG_BYTES
                  and live.get("md5") == PKG_MD5
                  and live.get("file_id") == "e0e540b3-c54d-4588-8dbd-55a3aa9aa773")
            self.check("a20_attached_live_download_verifier_claim", g, ok,
                       f"verdict={live.get('verdict')} checks={live.get('checks_passed')}/{live.get('checks_total')} "
                       f"sha={live.get('sha256')} bytes={live.get('bytes')} md5={live.get('md5')} mode={live.get('mode')}")
        except Exception as exc:  # noqa: BLE001
            self.check("a20_attached_live_download_verifier_claim", g, False, f"parse error: {exc}")

    # -- Group B ----------------------------------------------------------
    def _group_payload_crash_fix(self):
        g = "package_payload_crash_fix"
        p = self.files.get("package-report.json")
        if p is None:
            self.check("b00_package_report_present", g, False, "package-report.json missing")
            return
        pr = load_json_file(p)
        raw = p.read_text(encoding="utf-8", errors="replace")
        pkg = pr.get("package") or {}
        app = pr.get("app") or {}
        st = pr.get("staging") or {}
        val = pr.get("validation") or {}
        bundle = pr.get("bundle") or {}

        ok = (pr.get("schema") == "dg.ps4-package-report/1" and pr.get("status") == "ok"
              and pr.get("mode") == "full" and pr.get("dry_run") is False
              and pkg.get("sha256") == PKG_SHA and pkg.get("bytes") == PKG_BYTES
              and pkg.get("magic") == PKG_MAGIC and pkg.get("name") == PKG_NAME
              and app.get("elf", {}).get("sha256") == ELF_SHA
              and app.get("elf", {}).get("bytes") == ELF_BYTES
              and app.get("elf", {}).get("magic") == "7f454c46"
              and app.get("eboot", {}).get("sha256") == EBOOT_SHA
              and app.get("eboot", {}).get("bytes") == EBOOT_BYTES
              and app.get("fself") == "created-from-elf")
        self.check("b01_package_report_identity", g, ok,
                   f"schema={pr.get('schema')} status={pr.get('status')} mode={pr.get('mode')} dry_run={pr.get('dry_run')} "
                   f"pkg={pkg.get('sha256')}/{pkg.get('bytes')} elf={app.get('elf', {}).get('sha256')}/{app.get('elf', {}).get('bytes')} "
                   f"eboot={app.get('eboot', {}).get('sha256')}/{app.get('eboot', {}).get('bytes')}")

        extras = st.get("extras") or []
        files = st.get("files") or []
        assets = st.get("assets") or []
        extra_paths = [e.get("path") for e in extras]
        ok = (pr.get("extra_asset_file_count") == 321
              and st.get("extra_asset_file_count") == 321
              and st.get("extra_asset_total_bytes") == 191388946
              and st.get("file_count") == 423 and len(files) == 423
              and st.get("asset_file_count") == 96 and len(assets) == 96
              and st.get("asset_total_bytes") == 2564321471
              and len(extras) == 321 and len(set(extra_paths)) == 321
              and st.get("total_bytes") == 2762861862)
        self.check("b02_staging_counts", g, ok,
                   f"extras={len(extras)}/{st.get('extra_asset_file_count')} files={len(files)}/{st.get('file_count')} "
                   f"assets={len(assets)}/{st.get('asset_file_count')} extra_bytes={st.get('extra_asset_total_bytes')} "
                   f"total_bytes={st.get('total_bytes')}")

        pv = pkg.get("pkg_validate") or {}
        ple = pkg.get("pkg_listentries") or {}
        pex = val.get("pkg_extract") or {}
        vpv = val.get("pkg_validate") or {}
        ok = (pv.get("ok_checks") == 28 and pv.get("fail_checks") == 0 and pv.get("exit_code") == 0
              and vpv.get("ok_checks") >= 28 and vpv.get("fail_checks") == 0 and vpv.get("exit_code") == 0
              and ple.get("entries") == 14 and ple.get("has_icon0_png") is True and ple.get("has_param_sfo") is True
              and (val.get("pkg_listentries") or {}).get("entries") == 14
              and pex.get("checked_files") == 421 and pex.get("matched_files") == 421
              and not pex.get("mismatches") and pex.get("exit_code") == 0
              and val.get("reference_verified") is True
              and (val.get("budget") or {}).get("compliant") is True)
        self.check("b03_pkg_validate_listentries_extract", g, ok,
                   f"pkg_validate ok={pv.get('ok_checks')} fail={pv.get('fail_checks')} listentries={ple.get('entries')} "
                   f"extract checked={pex.get('checked_files')} matched={pex.get('matched_files')} mismatches={len(pex.get('mismatches') or [])} "
                   f"reference_verified={val.get('reference_verified')} budget_compliant={(val.get('budget') or {}).get('compliant')}")

        lock = bundle.get("lock") or {}
        man = bundle.get("manifest") or {}
        counts = bundle.get("counts") or {}
        totals = bundle.get("totals") or {}
        ref = bundle.get("reference") or {}
        ok = (lock.get("build_id") == "game-bundle-v2" and lock.get("complete") is True
              and man.get("schema") == "dg.asset-manifest/1" and man.get("asset_root") == "/app0/assets"
              and man.get("sha256") == BUNDLE_MANIFEST_SHA and man.get("bytes") == 1131680
              and counts.get("packs") == 10 and counts.get("entries") == 2681
              and counts.get("loose_entries") == 85 and counts.get("loose_hashes_verified") == 85
              and totals.get("total_bytes") == 2563189791 and totals.get("pack_bytes") == 2444803422
              and totals.get("loose_bytes") == 118386369 and totals.get("budget_bytes") == 2684354560
              and totals.get("budget_compliant") is True and totals.get("budget_headroom") == 121164769
              and ref.get("reference_label") == "bundle-uniform720-v2" and ref.get("reference_verified") is True
              and len(bundle.get("loose") or []) == 85)
        self.check("b04_bundle_identity_and_budget", g, ok,
                   f"manifest={man.get('sha256')} packs={counts.get('packs')} entries={counts.get('entries')} "
                   f"loose={counts.get('loose_entries')} verified={counts.get('loose_hashes_verified')} "
                   f"total={totals.get('total_bytes')} budget_ok={totals.get('budget_compliant')} ref={ref.get('reference_label')}/{ref.get('reference_verified')}")

        by_path = {e.get("path"): e for e in extras}
        by_path_all = {e.get("path"): e for e in files}
        for i, (path, sha, size) in enumerate(BOOT_PINS, start=1):
            e = by_path.get(path)
            f = by_path_all.get(path)
            ok = (e is not None and e.get("sha256") == sha and e.get("bytes") == size
                  and f is not None and f.get("sha256") == sha and f.get("bytes") == size)
            self.check(f"b0{4 + i}_boot_pin_{path.rsplit('/', 1)[-1].replace('.', '_')}", g, ok,
                       f"{path}: sha={e.get('sha256') if e else None} bytes={e.get('bytes') if e else None} "
                       f"expected={sha}/{size}; in_files={f is not None}")

        bad = []
        for mp in MOVIE_MANIFEST_PATHS:
            e = by_path.get(mp)
            f = by_path_all.get(mp)
            if not (e and e.get("sha256") == PREPARED_MOVIES_SHA and e.get("bytes") == PREPARED_MOVIES_BYTES
                    and f and f.get("sha256") == PREPARED_MOVIES_SHA and f.get("bytes") == PREPARED_MOVIES_BYTES):
                bad.append(mp)
        self.check("b08_uniform720_manifest_3paths", g, not bad,
                   f"3 paths with sha={PREPARED_MOVIES_SHA} bytes={PREPARED_MOVIES_BYTES}" if not bad else f"bad/missing: {bad}")

        stale_hits = raw.lower().count(STALE_MOVIES_SHA) + raw.lower().count("1df0c144")
        stale_entries = [e.get("path") for e in extras + files if "1df0c144" in str(e.get("sha256", "")).lower()]
        self.check("b09_stale_action_policy_manifest_absent", g,
                   stale_hits == 0 and not stale_entries,
                   f"raw occurrences of 1df0c144={raw.lower().count('1df0c144')} stale_sha_count={raw.lower().count(STALE_MOVIES_SHA)} entries={stale_entries}")

        shader_entries = sorted(
            (e.get("path"), e.get("sha256"), e.get("bytes"))
            for e in extras if e.get("kind") == "shader"
        )
        expected_shaders = sorted(SHADER_PINS)
        shader_files = sorted(
            (f.get("path"), f.get("sha256"), f.get("bytes"))
            for f in files if str(f.get("path", "")).startswith("assets/shaders/")
        )
        self.check("b10_shader_binaries_7_pinned", g,
                   shader_entries == expected_shaders and shader_files == expected_shaders,
                   f"extras shader entries={len(shader_entries)} files shader entries={len(shader_files)} "
                   f"all_pinned_match={shader_entries == expected_shaders and shader_files == expected_shaders}")

        # fact: host-path tokens in package-report (a30 build paths are recorded; informational)
        self.facts["package_report"] = {
            "generated_utc": pr.get("generated_utc"),
            "package_path": pkg.get("path"),
            "staging_dir": st.get("staging_dir"),
            "extras_kinds": {k: sum(1 for e in extras if e.get("kind") == k)
                             for k in sorted({e.get("kind") for e in extras})},
        }
        self.note("b11_pkg_bytes_not_reverified_locally", g,
                  "the 2.78 GB PKG binary itself was NOT re-downloaded in this run; payload closure is "
                  "derived from the attached package-report.json (sha256 acecfb6f pinned) and prior p93 "
                  "agent-25 fresh-download/boot-slice evidence on branch agent-25/help-p93@1700f1cf")

    # -- Group C ----------------------------------------------------------
    def _group_provenance(self):
        g = "provenance_tag_vs_source"
        repo = self.repo
        if not (repo / ".git").exists() and not git_ok(repo, "rev-parse", "--git-dir"):
            self.check("c00_git_repo", g, False, f"{repo} is not a git repository")
            return

        r = run_git(repo, "cat-file", "-t", TAG_NAME)
        tag_type = r.stdout.strip()
        tag_commit = git_out(repo, "rev-parse", f"{TAG_NAME}^{{commit}}")
        self.facts["tag"] = {"name": TAG_NAME, "object_type": tag_type, "commit": tag_commit}
        self.check("c01_tag_commit_resolves", g,
                   tag_commit == TAG_COMMIT and tag_type in ("commit", "tag"),
                   f"tag {TAG_NAME} type={tag_type} commit={tag_commit} expected={TAG_COMMIT}")

        # source commit exists + declared in final_delivery/reproduce (checked in A)
        src_exists = git_ok(repo, "cat-file", "-e", f"{DECLARED_SOURCE_COMMIT}^{{commit}}")
        self.check("c02_declared_source_commit_exists", g, src_exists,
                   f"declared source_commit {DECLARED_SOURCE_COMMIT} present={src_exists}")

        # c03 declared source ancestor of tag?
        anc, mb = git_ancestor(repo, DECLARED_SOURCE_COMMIT, tag_commit)
        self.facts["tag_vs_source"] = {"source_is_ancestor_of_tag": anc, "merge_base": mb}
        self.check("c03_declared_source_is_ancestor_of_tag", g, anc,
                   f"is_ancestor({DECLARED_SOURCE_COMMIT[:8]}, tag {tag_commit[:8]})={anc} merge_base={mb[:12] if mb else mb}")

        # c04 tag src tree vs declared source src tree
        tag_src = git_tree_id(repo, f"{tag_commit}^{{tree}}:src") if tag_commit else ""
        src_src = git_tree_id(repo, f"{DECLARED_SOURCE_COMMIT}^{{tree}}:src")
        diffstat = git_out(repo, "diff", "--shortstat", DECLARED_SOURCE_COMMIT, tag_commit, "--", "src")
        self.facts["tag_vs_source"].update({"tag_src_tree": tag_src, "source_src_tree": src_src, "src_diff": diffstat})
        self.check("c04_tag_src_tree_equals_declared_source", g,
                   bool(tag_src) and tag_src == src_src,
                   f"tag src tree={tag_src} declared source src tree={src_src} diff={diffstat}")

        # c05 tag tree contains gate tools / key wave-5 sources?
        gate_paths = [
            "tools/ps4/release_gate/release_gate.py",
            "tools/ps4/release_gate/verify_p30_release.py",
            "src/gameplay/fam_rules.cpp",
            "src/runtime/runtime_engine.cpp",
            "reports/tasks/p87.md",
            "reports/tasks/p95.md",
            "reports/tasks/p93.md",
            "reports/evidence/p93/final_delivery.json",
        ]
        present, missing = {}, []
        for p in gate_paths:
            exists = git_ok(repo, "cat-file", "-e", f"{tag_commit}:{p}")
            present[p] = exists
            if not exists:
                missing.append(p)
        self.facts["tag_tree_paths"] = present
        self.check("c05_tag_tree_has_p93_report_and_final_delivery", g,
                   present["reports/tasks/p93.md"] and present["reports/evidence/p93/final_delivery.json"],
                   f"p93_report={present['reports/tasks/p93.md']} final_delivery={present['reports/evidence/p93/final_delivery.json']}")
        self.check("c06_tag_tree_has_wave5_gate_and_p87_p95_files", g, not missing,
                   f"missing at tag: {missing}")

        # c07 declared source commit has p93 single-file verifier / final_delivery?
        vsrc = git_blob(repo, DECLARED_SOURCE_COMMIT, "tools/ps4/release_gate/verify_p30_release.py")
        has_single = vsrc is not None and b"dg.ps4-release-single" in vsrc
        has_fd = git_ok(repo, "cat-file", "-e", f"{DECLARED_SOURCE_COMMIT}:reports/evidence/p93/final_delivery.json")
        self.check("c07_declared_source_has_p93_single_file_verifier_and_delivery", g,
                   has_single and has_fd,
                   f"single_file_mode_in_verify_p30={has_single} p93_final_delivery_present={has_fd}")

        # c08 tag tree reproducible from declared source without external inputs?
        rs_blob = git_blob(repo, tag_commit, "reports/evidence/p93/release_metadata/reproduce.sh")
        rs_text = rs_blob.decode("utf-8", errors="replace") if rs_blob else ""
        ext_refs = rs_text.count("dgps4-a30")
        ext_extra = rs_text.count("# extra_file_at_build=")
        self.check("c08_tag_tree_self_contained_rebuild_inputs", g,
                   rs_blob is not None and ext_refs == 0,
                   f"tag reproduce.sh external a30 host refs={ext_refs} external extra-file inputs={ext_extra} "
                   f"(build inputs outside git: runtime_inputs + uniform720 manifest + shader dir)")

        # c09 tag ancestor of p95 tip?
        has_p95 = git_ok(repo, "cat-file", "-e", f"{self.p95_tip}^{{commit}}")
        if has_p95:
            anc_p95, mb_p95 = git_ancestor(repo, tag_commit, self.p95_tip)
            self.facts["p95_tip"] = {"commit": self.p95_tip, "tag_is_ancestor": anc_p95, "merge_base": mb_p95,
                                     "subject": git_out(repo, "log", "-1", "--format=%s", self.p95_tip)}
            self.check("c09_tag_is_ancestor_of_p95_tip", g, anc_p95,
                       f"is_ancestor(tag {tag_commit[:8]}, p95 tip {self.p95_tip[:8]})={anc_p95} merge_base={mb_p95[:12]}")
            src_in_p95, mb_src = git_ancestor(repo, DECLARED_SOURCE_COMMIT, self.p95_tip)
            self.facts["p95_tip"]["declared_source_is_ancestor"] = src_in_p95
            self.check("c10_p95_tip_contains_declared_source", g, src_in_p95,
                       f"is_ancestor(source {DECLARED_SOURCE_COMMIT[:8]}, p95 tip {self.p95_tip[:8]})={src_in_p95} merge_base={mb_src[:12]}")
            src_tree = git_tree_id(repo, f"{self.p95_tip}^{{tree}}:src")
            self.check("c11_p95_tip_src_equals_declared_source", g, src_tree == src_src,
                       f"p95 tip src tree={src_tree} source src tree={src_src}")
        else:
            self.check("c09_tag_is_ancestor_of_p95_tip", g, False, f"p95 tip {self.p95_tip} not present in repo")

        # c12 main state
        has_main = git_ok(repo, "cat-file", "-e", f"{self.main_ref}^{{commit}}")
        if has_main:
            main_commit = git_out(repo, "rev-parse", f"{self.main_ref}^{{commit}}")
            tag_in_main, _ = git_ancestor(repo, tag_commit, main_commit)
            src_in_main, _ = git_ancestor(repo, DECLARED_SOURCE_COMMIT, main_commit)
            self.facts["main"] = {"ref": self.main_ref, "commit": main_commit,
                                  "contains_tag": tag_in_main, "contains_source": src_in_main}
            self.check("c12_main_contains_release_or_source", g, tag_in_main or src_in_main,
                       f"main {main_commit[:8]}: contains_tag={tag_in_main} contains_declared_source={src_in_main}")
        else:
            self.check("c12_main_contains_release_or_source", g, False, f"main ref {self.main_ref} not present")

        # c13 p93 tip contains tag + final evidence
        if git_ok(repo, "cat-file", "-e", f"{self.p93_tip}^{{commit}}"):
            tag_in_p93, _ = git_ancestor(repo, tag_commit, self.p93_tip)
            self.facts["p93_tip"] = {"commit": self.p93_tip, "contains_tag": tag_in_p93,
                                     "subject": git_out(repo, "log", "-1", "--format=%s", self.p93_tip)}
            self.check("c13_p93_tip_contains_tag", g, tag_in_p93,
                       f"is_ancestor(tag {tag_commit[:8]}, p93 tip {self.p93_tip[:8]})={tag_in_p93}")
        else:
            self.check("c13_p93_tip_contains_tag", g, False, f"p93 tip {self.p93_tip} not present")

        # facts: file counts & drift
        tag_files = len(git_out(repo, "ls-tree", "-r", "--name-only", tag_commit).splitlines())
        p95_files = len(git_out(repo, "ls-tree", "-r", "--name-only", self.p95_tip).splitlines()) if has_p95 else 0
        self.facts["file_counts"] = {"tag_tree": tag_files, "p95_tip_tree": p95_files}

    # -- Group D ----------------------------------------------------------
    def _group_notes_truth(self):
        g = "release_notes_truth"
        repo = self.repo
        body = ""
        if self.release_json and self.release_json.is_file():
            try:
                body = str(load_json_file(self.release_json).get("body") or "")
            except Exception:  # noqa: BLE001
                body = ""
        lb = body.lower()
        self.check("d01_body_discloses_console_pending", g,
                   ("pending" in lb and ("ps4 hardware" in lb or "console/hardware" in lb or "on ps4 hardware" in lb)),
                   "release body discloses PS4 console/hardware verification is PENDING")
        self.check("d02_body_discloses_openh264_off", g,
                   "openh264 off" in lb and ("decode" in lb),
                   "release body discloses OpenH264 OFF / null decode hook")
        self.check("d03_body_discloses_p16_absent", g,
                   "p16 post-closure delta not in" in lb and "5ad3c14a" in lb,
                   "release body discloses p16 delta not in 5ad3c14a")
        self.check("d04_body_discloses_stale_repo_manifest", g,
                   "1df0c144" in lb and "370f53cf" in lb and "stale" in lb,
                   "release body discloses tracked repo default manifest 1df0c144 is stale vs package 370f53cf")
        hits = [f"{label}: /{pat}/" for pat, label in FORBIDDEN_BODY_CLAIMS if re.search(pat, lb)]
        self.check("d05_body_no_false_release_or_console_claims", g, not hits,
                   "no RELEASE_READY/console-verified overclaim in release body" if not hits else "; ".join(hits))
        self.check("d06_body_retires_interim_package", g,
                   INTERIM_SHA[:8] in lb and "interim" in lb,
                   "release body names interim package 6c411665 as retired/crash package")

        p93 = git_blob(repo, TAG_COMMIT, "reports/tasks/p93.md")
        if p93 is not None:
            t93 = p93.decode("utf-8", errors="replace")
            l93 = t93.lower()
            ok = ("openh264 off" in l93 and "p16 post-closure delta not in" in l93
                  and "console/hardware execution pending" in l93 and "1df0c144" in l93
                  and "pending" in l93)
            self.check("d07_tag_p93_report_discloses_residual_gaps", g, ok,
                       f"HTTP-residual-gaps OpenH264={'openh264 off' in l93} p16={'p16 post-closure delta not in' in l93} "
                       f"console_pending={'console/hardware execution pending' in l93} stale_manifest={'1df0c144' in l93}")
            bad = [label for pat, label in FORBIDDEN_BODY_CLAIMS if re.search(pat, l93)]
            self.check("d08_tag_p93_report_no_false_release_claims", g, not bad,
                       "no forbidden overclaims in tag p93 report" if not bad else "; ".join(bad))
        else:
            self.check("d07_tag_p93_report_discloses_residual_gaps", g, False, "reports/tasks/p93.md missing at tag")

        p95 = git_blob(repo, self.p95_tip, "reports/tasks/p95.md")
        if p95 is not None:
            t95 = p95.decode("utf-8", errors="replace")
            l95 = t95.lower()
            ok = ("blocked (not release_ready)" in l95 and "0/12" in l95 and "pending" in l95)
            self.check("d09_p95_report_declares_blocked_truthfully", g, ok,
                       f"p95 report says BLOCKED (NOT RELEASE_READY) + 0/12 console PENDING")
        else:
            self.check("d09_p95_report_declares_blocked_truthfully", g, False, "reports/tasks/p95.md missing at p95 tip")

    # -- Group E ----------------------------------------------------------
    def _group_original_pins(self):
        g = "original_game_pins"
        repo = self.repo
        ori = git_blob(repo, self.p95_tip, "analysis/ps4/original_runtime_inputs.json")
        ok = False
        detail = "analysis/ps4/original_runtime_inputs.json missing"
        if ori is not None:
            try:
                d = load_json_bytes(ori)
                kf = {k.get("path"): (k.get("bytes"), k.get("sha256")) for k in d.get("key_files", [])}
                exe = kf.get("PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe")
                pak = kf.get("PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak")
                ok = exe == (ORIGINAL_EXE_BYTES, ORIGINAL_EXE_SHA) and pak == (ORIGINAL_PAK_BYTES, ORIGINAL_PAK_SHA)
                detail = f"original exe pin={exe} expected={(ORIGINAL_EXE_BYTES, ORIGINAL_EXE_SHA)}; original pak pin={pak} expected={(ORIGINAL_PAK_BYTES, ORIGINAL_PAK_SHA)}"
            except Exception as exc:  # noqa: BLE001
                detail = f"parse error: {exc}"
        self.check("e01_original_key_file_pins", g, ok, detail)

        pr_path = self.files.get("package-report.json")
        if pr_path is not None:
            pr = load_json_file(pr_path)
            extras = {e.get("path"): e for e in pr.get("staging", {}).get("extras", [])}
            bad = []
            for path, sha, size in BOOT_PINS:
                e = extras.get(path)
                if not (e and e.get("sha256") == sha and e.get("bytes") == size):
                    bad.append(path)
            self.check("e02_boot_pins_match_original_derived_hashes", g, not bad,
                       f"3 boot pins match original-derived pins f65d1295/f393fbe3/a706f8b9" if not bad else f"bad: {bad}")
            loose = pr.get("bundle", {}).get("loose") or []
            loose_ok = (len(loose) == 85
                        and pr.get("bundle", {}).get("totals", {}).get("loose_bytes") == ORIGINAL_UNIFORM720_OUTPUT_BYTES
                        and all(str(x.get("path", "")).startswith("video/movie_") for x in loose))
            self.check("e03_uniform720_85_movies_match_original_derived_bytes", g, loose_ok,
                       f"loose movie entries={len(loose)} loose_bytes={pr.get('bundle', {}).get('totals', {}).get('loose_bytes')} "
                       f"expected_output_bytes={ORIGINAL_UNIFORM720_OUTPUT_BYTES}")
        p93 = git_blob(repo, TAG_COMMIT, "reports/tasks/p93.md")
        if p93 is not None:
            t = re.sub(r"\s+", " ", p93.decode("utf-8", errors="replace"))
            ok = ("85/85 outputs 1280x720" in t and "118,386,369" in t and "484,012,981" in t
                  and UNIFORM720_PACK_DIGEST in t and ORIGINAL_UNIFORM720_SOURCE_MANIFEST in t)
            self.check("e04_tag_p93_report_states_original_media_compare", g, ok,
                       "tag p93 report records original media compare: 85/85 uniform720 1280x720, input 484,012,981 B, "
                       "output 118,386,369 B, pack_digest a670e088, source_manifest 5a3c8e2b")
        else:
            self.check("e04_tag_p93_report_states_original_media_compare", g, False, "p93 report missing")

        c44 = git_blob(repo, TAG_COMMIT, "reports/evidence/p93/agent13/closure_a44.json")
        cneg = git_blob(repo, TAG_COMMIT, "reports/evidence/p93/agent13/closure_negctl_missing3.json")
        ok = False
        detail = "closure evidence missing at tag"
        if c44 is not None and cneg is not None:
            try:
                a = load_json_bytes(c44)
                n = load_json_bytes(cneg)
                ok = (a.get("passed") is True and a.get("checks_passed") == 50 and a.get("checks_total") == 50
                      and n.get("passed") is False
                      and "AssetMissing: missing asset: Boot.umap" in str(n.get("start_error")))
                detail = (f"closure_a44 passed={a.get('passed')} {a.get('checks_passed')}/{a.get('checks_total')}; "
                          f"negctl passed={n.get('passed')} {n.get('checks_passed')}/{n.get('checks_total')} "
                          f"error={str(n.get('start_error'))[:90]}")
            except Exception as exc:  # noqa: BLE001
                detail = f"parse error: {exc}"
        self.check("e05_tag_committed_boot_slice_positive_and_negative_controls", g, ok, detail)

        self.note("e06_original_cache_not_provisioned", g,
                  "C:\\dgps4-cache\\original is not present on agent-25 RDP; original-game comparison is via "
                  "pinned original-derived hashes (exe 9c657b78, pak 5ce71aed, 3 boot pins, 85/85 uniform720 "
                  "movies) and prior p93 agent-25 boot-slice run on the freshly downloaded official payload "
                  "(title trace f476557f2ade1144, branch agent-25/help-p93@1700f1cf)")

    # -- Group F ----------------------------------------------------------
    def _group_console(self):
        g = "console_verification"
        repo = self.repo

        def parse_signoff(text: str):
            rows = {}
            for ln in text.splitlines():
                m = re.match(r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([A-Za-z_]+)\s*\|", ln)
                if m and 1 <= int(m.group(1)) <= 12:
                    rows[int(m.group(1))] = (m.group(2).strip(), m.group(3).strip())
            return rows

        for label, ref in (("tag", TAG_COMMIT), ("p95_tip", self.p95_tip)):
            blob = git_blob(repo, ref, "docs/ps4/release_signoff.md")
            if blob is None:
                self.check(f"f01_{label}_signoff_table_truthful_pending", g, False, "release_signoff.md missing")
                continue
            rows = parse_signoff(blob.decode("utf-8", errors="replace"))
            st = [v[1].upper() for v in rows.values()]
            ok = len(rows) == 12 and st.count("PENDING") == 12 and st.count("PASS") == 0
            self.check(f"f01_{label}_signoff_table_truthful_pending", g, ok,
                       f"{label} signoff rows={len(rows)} statuses={dict((s, st.count(s)) for s in sorted(set(st)))}")

        # no verified run dir evidence in repo at tag / p95 tip
        hits = []
        for ref in (TAG_COMMIT, self.p95_tip):
            out = git_out(repo, "ls-tree", "-r", "--name-only", ref)
            for p in out.splitlines():
                if p.startswith("reports/evidence/device/") or "signoff_run" in p or p.startswith("device_runs/"):
                    hits.append(f"{ref[:8]}:{p}")
        self.check("f02_ps4_console_evidence_run_present", g, bool(hits),
                   "no committed PS4 device run evidence directory found at tag/p95 tip (0/12 console gates PENDING)"
                   if not hits else f"candidates: {hits[:5]}")

    # -- summary ----------------------------------------------------------
    def _summarize(self) -> dict:
        groups: dict[str, dict] = {}
        for c in self.checks:
            g = groups.setdefault(c["group"], {"checks": 0, "passed": 0, "failed_blocker": 0,
                                              "failed_warn": 0, "failures": []})
            g["checks"] += 1
            if c["ok"]:
                g["passed"] += 1
            elif c["severity"] == "blocker":
                g["failed_blocker"] += 1
                g["failures"].append({"id": c["id"], "severity": "blocker", "detail": c["detail"]})
            else:
                g["failed_warn"] += 1
                g["failures"].append({"id": c["id"], "severity": c["severity"], "detail": c["detail"]})
        for g in groups.values():
            if g["failed_blocker"]:
                g["status"] = "BLOCKED"
            elif g["failed_warn"]:
                g["status"] = "PASS_WITH_WARN"
            else:
                g["status"] = "PASS"
        total_blocker = sum(g["failed_blocker"] for g in groups.values())
        total_warn = sum(g["failed_warn"] for g in groups.values())
        passed = sum(g["passed"] for g in groups.values())
        # Release-truth classification:
        #   metadata_consistent = asset integrity + crash payload + notes truth + original pins all PASS
        #   release allowed only if provenance + console also PASS
        meta_groups = ["release_metadata_integrity", "package_payload_crash_fix",
                       "release_notes_truth", "original_game_pins"]
        meta_ok = all(groups.get(k, {}).get("failed_blocker", 1) == 0 for k in meta_groups)
        # warn-only failures in metadata group (build-info key misnomer) don't block
        blockers = []
        for gname, gdata in groups.items():
            for f in gdata["failures"]:
                if f["severity"] == "blocker":
                    blockers.append(f"[{gname}] {f['id']}: {f['detail']}")
        return {
            "schema": "dgps4.p95.agent25.release-delivery-audit.v1",
            "generated_utc": utc_now(),
            "tool": "tools/ps4/p95/agent25/audit_release_delivery_a25.py",
            "inputs": {
                "release_dir": str(self.release_dir),
                "repo": str(self.repo),
                "release_json": str(self.release_json) if self.release_json else None,
                "tag": TAG_NAME, "tag_commit": TAG_COMMIT,
                "p95_tip": self.p95_tip, "p93_tip": self.p93_tip, "main_ref": self.main_ref,
            },
            "verdict": {
                "status": "BLOCKED" if total_blocker else "PASS",
                "release_truth": "TRUTHFUL_BLOCKED" if (meta_ok and total_blocker) else (
                    "RELEASE_READY_CANDIDATE" if meta_ok and not total_blocker else "INCONSISTENT_OR_FALSE"),
                "metadata_groups_consistent": meta_ok,
                "checks_total": len(self.checks),
                "checks_passed": passed,
                "blocker_failures": total_blocker,
                "warn_failures": total_warn,
                "groups": {k: {"status": v["status"], "checks": v["checks"], "passed": v["passed"],
                               "failed_blocker": v["failed_blocker"], "failed_warn": v["failed_warn"]}
                           for k, v in groups.items()},
                "blockers": blockers,
                "warn_failures_list": [f for gname, gd in groups.items() for f in gd["failures"]
                                       if f["severity"] != "blocker"],
            },
            "facts": self.facts,
            "notes": self.notes,
            "checks": self.checks,
        }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--release-dir", required=True, help="directory with downloaded ps4-fake-pkg-v2.1 release assets")
    ap.add_argument("--repo", required=True, help="git repository holding the tag and candidate refs")
    ap.add_argument("--release-json", default="", help="saved GitHub release JSON")
    ap.add_argument("--p95-tip", default=P95_TIP_DEFAULT)
    ap.add_argument("--p93-tip", default=P93_TIP_DEFAULT)
    ap.add_argument("--main-ref", default="origin/main")
    ap.add_argument("--out", default="", help="write JSON report to this path")
    args = ap.parse_args(argv)

    audit = Audit(Path(args.release_dir), Path(args.repo),
                  Path(args.release_json) if args.release_json else None,
                  args.p95_tip, args.p93_tip, args.main_ref)
    report = audit.run()
    text = json.dumps(report, indent=2)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    v = report["verdict"]
    print(f"AUDIT status={v['status']} release_truth={v['release_truth']} "
          f"checks={v['checks_passed']}/{v['checks_total']} blocker_failures={v['blocker_failures']} "
          f"warn_failures={v['warn_failures']}")
    for k, g in v["groups"].items():
        print(f"  {k:28s} {g['status']:14s} passed={g['passed']}/{g['checks']} blocker_fail={g['failed_blocker']} warn_fail={g['failed_warn']}")
    for b in v["blockers"]:
        print(f"  BLOCKER {b}")
    for w in v["warn_failures_list"]:
        print(f"  WARN    [{w['id']}] {w['detail']}")
    return 0 if v["status"] == "PASS" else (2 if v["release_truth"] == "TRUTHFUL_BLOCKED" else 3)


if __name__ == "__main__":
    sys.exit(main())
