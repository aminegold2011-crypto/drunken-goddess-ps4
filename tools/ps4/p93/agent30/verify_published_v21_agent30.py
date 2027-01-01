#!/usr/bin/env python3
"""agent-30 final audit of the PUBLISHED p93 single-file PKG v2.1 release.

Deterministic, offline, fail-closed verification of the published
`ps4-fake-pkg-v2.1` artifact identity and its release metadata on the agent-30
build machine (where the canonical a44 build output lives).  It cross-checks:

  * the single full .pkg bytes (size / sha256 / md5 / magic / filename),
  * the GitHub release metadata assets against the release directory
    (SHA256SUMS, release-manifest.json, build-info.txt, package-report.json,
    reproduce.sh, final_delivery.json),
  * the PkgTool-extracted uroot (422 files = 421 staged + keystone) against
    package-report staging hashes and the crash-fix invariants:
      - 321 extras, 3 boot-required pins present with exact sha256,
      - 3 identical uniform720 prepared_movies_manifest copies (370f53cf),
        85/85 output payloads match the manifest,
      - clean eboot.bin: 0 host-path tokens, 1 NUL-wrapped
        `/app0/assets/shaders`, single benign `C:/` create-fself metadata,
  * when given the interim TEST package-report.json: the exact staging delta
    between the user's crashing package 6c411665 and the shipped c1d9a22a
    (+3 boot pins only, 3 manifests + eboot changed, nothing else).

It does not trust any verifier summary from another agent; it recomputes the
hashes from bytes.  Exit 0 = all checks PASS, 2 = at least one FAIL,
1 = usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

PKG_NAME = "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
PKG_BYTES = 2784952320
PKG_SHA256 = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
PKG_MD5 = "2ff15c6578807a96f54cb398f18ca41a"
ELF_SHA256 = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
ELF_BYTES = 8561560
EBOOT_SHA256 = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_BYTES = 6904240
MANIFEST_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_BYTES = 292017
MANIFEST_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
MANIFEST_COPIES = (
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)
BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        119926, "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457, "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"),
    "analysis/video/video_inventory.json": (
        491557, "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
}
INTERIM_SHA256 = "6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191"
RELEASE_TAG = "ps4-fake-pkg-v2.1"
EXPECTED_GH_ASSETS = {
    "build-info.txt", "final_delivery.json", "live_release_verification_v21.json",
    "package-report.json", "release-manifest.json", "reproduce.sh",
    "SHA256SUMS.txt", "verify_p30_release_v21_artifact.json",
}
METADATA_ASSETS = (
    "build-info.txt", "package-report.json", "release-manifest.json",
    "reproduce.sh", "SHA256SUMS.txt",
)


def sha256_file(path: Path, block: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(block)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def md5_file(path: Path, block: int = 8 * 1024 * 1024) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(block)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, cid: str, ok: bool, detail: str, **data) -> bool:
        item = {"id": cid, "status": "PASS" if ok else "FAIL", "detail": detail}
        if data:
            item["data"] = data
        self.items.append(item)
        if not ok:
            print(f"[FAIL] {cid}: {detail}")
        return bool(ok)

    def summary(self) -> dict:
        passed = sum(1 for x in self.items if x["status"] == "PASS")
        failed = len(self.items) - passed
        return {"total": len(self.items), "passed": passed, "failed": failed,
                "verdict": "PASS" if failed == 0 else "FAIL"}


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def parse_sha256sums(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) == 2 and re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            out[parts[1].strip().lstrip("*")] = parts[0]
    return out


def scan_eboot(data: bytes) -> dict:
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "host_git_shader_path": data.count(b"C:/Program Files/Git"),
        "program_files": data.count(b"Program Files"),
        "c_drive_colon": data.count(b"C:/"),
        "nul_wrapped_app0_shaders": len(re.findall(rb"\x00/app0/assets/shaders\x00", data)),
    }


def scan_elf(data: bytes) -> dict:
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "c_drive_colon": data.count(b"C:/"),
        "c_drive_backslash": data.count(b"C:\\"),
        "program_files": data.count(b"Program Files"),
        "users_dir": data.count(b"\\Users\\"),
        "nul_wrapped_app0_shaders": len(re.findall(rb"\x00/app0/assets/shaders\x00", data)),
        "any_app0_shaders": data.count(b"/app0/assets/shaders"),
    }


def verify_pkg(ck: Checks, pkg: Path) -> None:
    ck.add("pkg.exists", pkg.is_file(), f"{pkg}")
    if not pkg.is_file():
        return
    name = pkg.name
    ck.add("pkg.single_file_name", name == PKG_NAME and ".part-" not in name
           and "TEST" not in name.upper() and "INTERIM" not in name.upper(), name)
    size = pkg.stat().st_size
    ck.add("pkg.bytes", size == PKG_BYTES, f"{size}")
    with pkg.open("rb") as fh:
        magic = fh.read(4)
    ck.add("pkg.magic", magic == b"\x7fCNT", magic.hex())
    h = sha256_file(pkg)
    ck.add("pkg.sha256", h == PKG_SHA256, h)
    m = md5_file(pkg)
    ck.add("pkg.md5", m == PKG_MD5, m)


def verify_metadata(ck: Checks, pkg: Path, meta_dir: Path) -> dict:
    meta: dict = {}
    for name in METADATA_ASSETS:
        p = meta_dir / name
        ok = p.is_file()
        ck.add(f"meta.{name}.present", ok, str(p))
        if ok:
            meta[name] = p.read_bytes()
    if len(meta) != len(METADATA_ASSETS):
        return meta
    # SHA256SUMS 5 entries, all recomputable
    sums = parse_sha256sums(meta["SHA256SUMS.txt"].decode("utf-8"))
    ck.add("sums.entry_count", len(sums) == 5, f"{sorted(sums)}")
    actual = {n: hashlib.sha256(b).hexdigest() for n, b in meta.items()
              if n != "SHA256SUMS.txt"}
    actual[PKG_NAME] = PKG_SHA256
    # SHA256SUMS.txt does not list itself; it lists the 4 other metadata + pkg
    sums_ok = all(sums.get(n) == h for n, h in actual.items())
    ck.add("sums.entries_match", sums_ok, json.dumps(sums, sort_keys=True))
    ck.add("sums.no_extra", set(sums) == set(actual),
           f"extra={sorted(set(sums) - set(actual))} missing={sorted(set(actual) - set(sums))}")
    # release-manifest
    rm = json.loads(meta["release-manifest.json"].decode("utf-8"))
    pkg_block = rm.get("package") or {}
    ck.add("release_manifest.schema", rm.get("schema") == "dg.ps4-release-single/1",
           str(rm.get("schema")))
    ck.add("release_manifest.package", pkg_block == {
        "bytes": PKG_BYTES, "magic": "7f434e54", "name": PKG_NAME, "sha256": PKG_SHA256},
        json.dumps(pkg_block, sort_keys=True))
    files_ok = True
    for f in rm.get("files") or []:
        data = meta.get(f.get("name"))
        good = data is not None and len(data) == f.get("bytes") and \
            hashlib.sha256(data).hexdigest() == f.get("sha256")
        files_ok = files_ok and good
    ck.add("release_manifest.files", files_ok and len(rm.get("files") or []) == 3,
           f"{len(rm.get('files') or [])} entries")
    # build-info
    bi = parse_kv(meta["build-info.txt"].decode("utf-8"))
    expect_bi = {
        "pkg_name": PKG_NAME, "pkg_bytes": str(PKG_BYTES), "pkg_sha256": PKG_SHA256,
        "elf_sha256": ELF_SHA256, "elf_bytes": str(ELF_BYTES),
        "eboot_sha256": EBOOT_SHA256, "eboot_bytes": str(EBOOT_BYTES),
        "extra_file_count": "321", "prepared_movies_manifest_sha256": MANIFEST_SHA256,
        "split_release": "0", "package_mode": "full", "package_dry_run": "0",
        "packaging": "ok", "pkg_validate_ok_checks": "28", "pkg_validate_fail_checks": "0",
        "pkg_extract_checked_files": "421", "pkg_extract_matched_files": "421",
        "pkg_listentries_entries": "14", "render_ps4_gnm": "ON",
    }
    bad = {k: (bi.get(k), v) for k, v in expect_bi.items() if bi.get(k) != v}
    ck.add("build_info.fields", not bad, json.dumps(bad, sort_keys=True))
    # reproduce.sh
    rep = meta["reproduce.sh"].decode("utf-8", "replace")
    checks = {
        "repo_commit": "repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'" in rep,
        "split_zero": "# split_release=0" in rep,
        "mode_full": "# mode=full dry_run=0" in rep,
        "manifest_override": "prepared_movies_manifest.uniform720.agent12-370f53cf.json" in rep,
        "observed_pkg_sha": f"# observed.pkg_sha256={PKG_SHA256}" in rep,
        "observed_eboot_sha": f"# observed.eboot_sha256={EBOOT_SHA256}" in rep,
        "observed_extras_321": "# observed.extra_asset_file_count=321" in rep,
        "observed_bundle_manifest": "# observed.bundle_manifest_sha256=e74af7a2" in rep,
        "no_unknown_commit": "repo_commit_at_build='unknown'" not in rep,
    }
    ck.add("reproduce.checks", all(checks.values()), json.dumps(checks, sort_keys=True))
    # Provenance note (not a failure): the actual build injected a prebuilt ELF via
    # PS4_ELF (see a44 run recipe); the generated reproduce.sh records observed hashes
    # but does not export PS4_ELF, so an independent replay needs that input supplied.
    ck.add("reproduce.prebuilt_elf_env_not_embedded", "PS4_ELF" not in rep,
           "reproduce.sh records observed elf/eboot/pkg hashes but does not export PS4_ELF; "
           "replay requires supplying the ELF injection env from the build recipe")
    # package-report summary
    report = json.loads(meta["package-report.json"].decode("utf-8"))
    pkg_rep = report.get("package") or {}
    ck.add("report.package", pkg_rep.get("sha256") == PKG_SHA256
           and pkg_rep.get("bytes") == PKG_BYTES, f"{pkg_rep.get('sha256')}")
    st = report.get("staging") or {}
    ck.add("report.staging_counts", st.get("file_count") == 423
           and st.get("extra_asset_file_count") == 321
           and st.get("asset_file_count") == 96,
           f"files={st.get('file_count')} extras={st.get('extra_asset_file_count')}")
    meta["_report"] = report
    meta["_build_info"] = bi
    return meta


def verify_extract(ck: Checks, root: Path, report: dict) -> None:
    st = {f["path"]: (f["bytes"], f["sha256"]) for f in report["staging"]["files"]}
    files = {}
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            p = Path(dp) / f
            files[p.relative_to(root).as_posix()] = p
    ck.add("extract.file_count", len(files) == 422, f"{len(files)}")
    # sce_sys/icon0.png + sce_sys/param.sfo are PKG-header entries (PARAM_SFO /
    # ICON0_PNG), not files inside the PFS uroot; the other 421 staged files are.
    header_entries = {"sce_sys/icon0.png", "sce_sys/param.sfo"}
    missing = sorted(set(st) - set(files))
    ck.add("extract.staging_missing_only_header_entries", missing == sorted(header_entries),
           f"{missing}")
    extra = sorted(set(files) - set(st))
    ck.add("extract.only_keystone_extra", extra == ["sce_sys/keystone"], f"{extra}")
    mism = []
    for rel, (size, sha) in st.items():
        p = files.get(rel)
        if p is None:
            continue
        if p.stat().st_size != size or sha256_file(p) != sha:
            mism.append(rel)
    ck.add("extract.staging_hashes", not mism, f"{mism[:5]} count={len(mism)}")
    # boot pins
    for rel, (size, sha) in BOOT_PINS.items():
        p = root / rel
        ok = p.is_file() and p.stat().st_size == size and sha256_file(p) == sha
        ck.add(f"boot_pin.{rel}", ok, sha if ok else "MISSING/MISMATCH")
    # manifest copies
    copies = {}
    for rel in MANIFEST_COPIES:
        p = root / rel
        ok = p.is_file()
        copies[rel] = sha256_file(p) if ok else None
    ck.add("manifest.three_identical", all(v == MANIFEST_SHA256 for v in copies.values())
           and len(set(copies.values())) == 1, json.dumps(copies))
    # manifest semantics + payload parity
    mp = root / MANIFEST_COPIES[2]
    if mp.is_file():
        man = json.loads(mp.read_text(encoding="utf-8"))
        vids = man.get("videos") or []
        summ = man.get("summary") or {}
        ck.add("manifest.policy_uniform720", man.get("policy") == "uniform720",
               str(man.get("policy")))
        ck.add("manifest.summary", len(vids) == 85 and summ.get("outputs") == 85
               and summ.get("failed") == 0 and summ.get("escalated") == 0
               and summ.get("output_bytes") == 118386369
               and (summ.get("actions") or {}).get("transcode") == 85,
               json.dumps(summ, sort_keys=True)[:300])
        ck.add("manifest.pack_digest", summ.get("pack_digest_sha256") == MANIFEST_PACK_DIGEST,
               str(summ.get("pack_digest_sha256")))
        # recompute the pack digest from per-entry fields per the declared recipe:
        # "sha256 over ASCII lines 'index\taction\tinput_sha256\toutput_sha256\toutput_bytes\n'
        #  for index 0..84 in ascending order"
        hr = hashlib.sha256()
        for it in sorted(vids, key=lambda x: x.get("index", 0)):
            o = it.get("output") or {}
            i = it.get("input") or {}
            hr.update(f"{it.get('index')}\t{it.get('action')}\t{i.get('sha256')}\t"
                      f"{o.get('sha256')}\t{o.get('bytes')}\n".encode("ascii"))
        ck.add("manifest.pack_digest_recomputed", hr.hexdigest() == MANIFEST_PACK_DIGEST,
               f"{hr.hexdigest()}")
        ck.add("manifest.entry_dimensions", all(
            (it.get("output") or {}).get("width") == 1280
            and (it.get("output") or {}).get("height") == 720
            and (it.get("output") or {}).get("profile") == "High"
            and (it.get("output") or {}).get("level") == 40 for it in vids),
            "85 x 1280x720 High@L4.0")
        bad_movies = []
        for it in vids:
            rel = it.get("output_relpath")
            o = it.get("output") or {}
            p = root / rel
            if not p.is_file() or p.stat().st_size != o.get("bytes") \
                    or sha256_file(p) != o.get("sha256"):
                bad_movies.append(rel)
        ck.add("manifest.movie_payload_parity", not bad_movies,
               f"{bad_movies[:5]} count={len(bad_movies)}")
    # eboot
    eb = root / "eboot.bin"
    if eb.is_file():
        scan = scan_eboot(eb.read_bytes())
        ck.add("eboot.identity", scan["sha256"] == EBOOT_SHA256
               and scan["bytes"] == EBOOT_BYTES, json.dumps(scan, sort_keys=True))
        ck.add("eboot.clean_shader_dir", scan["host_git_shader_path"] == 0
               and scan["program_files"] == 0
               and scan["nul_wrapped_app0_shaders"] == 1
               and scan["c_drive_colon"] == 1,
               json.dumps(scan, sort_keys=True))


def verify_elf(ck: Checks, elf: Path) -> None:
    if not elf.is_file():
        ck.add("elf.present", False, str(elf))
        return
    scan = scan_elf(elf.read_bytes())
    ck.add("elf.identity", scan["sha256"] == ELF_SHA256 and scan["bytes"] == ELF_BYTES,
           f"{scan['sha256']} {scan['bytes']}")
    ck.add("elf.clean_shader_dir", scan["c_drive_colon"] == 0
           and scan["c_drive_backslash"] == 0 and scan["program_files"] == 0
           and scan["users_dir"] == 0 and scan["nul_wrapped_app0_shaders"] == 1
           and scan["any_app0_shaders"] == 1, json.dumps(scan, sort_keys=True))


def verify_interim_delta(ck: Checks, interim_report_path: Path, final_report: dict) -> dict:
    ir = json.loads(interim_report_path.read_text(encoding="utf-8"))
    pkg = ir.get("package") or {}
    ck.add("interim.pkg_identity", pkg.get("sha256") == INTERIM_SHA256
           and pkg.get("bytes") == 2783248384, f"{pkg.get('sha256')} {pkg.get('bytes')}")
    si = {f["path"]: (f["bytes"], f["sha256"]) for f in ir["staging"]["files"]}
    sf = {f["path"]: (f["bytes"], f["sha256"]) for f in final_report["staging"]["files"]}
    only_f = sorted(set(sf) - set(si))
    only_i = sorted(set(si) - set(sf))
    changed = sorted(k for k in set(si) & set(sf) if si[k] != sf[k])
    ck.add("delta.only_final_three_boot_pins", only_f == sorted(BOOT_PINS),
           f"{only_f}")
    ck.add("delta.only_interim_empty", only_i == [], f"{only_i}")
    ck.add("delta.changed_exactly", changed == sorted(list(MANIFEST_COPIES) + ["eboot.bin"]),
           f"{changed}")
    ck.add("interim.staging_counts", ir["staging"].get("file_count") == 420
           and ir["staging"].get("extra_asset_file_count") == 318,
           f"files={ir['staging'].get('file_count')} extras={ir['staging'].get('extra_asset_file_count')}")
    man_i = {k: v for k, v in si.items() if k in MANIFEST_COPIES}
    ck.add("interim.stale_manifest_hash", all(
        v == (165744, "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab")
        for v in man_i.values()) and len(man_i) == 3, json.dumps(man_i))
    ck.add("interim.stale_eboot_hash",
           si.get("eboot.bin") == (6372928, "7922a2a2d695c710905ce5bf7639705bba3fbe6f680b4c6b3022d599732f716f"),
           str(si.get("eboot.bin")))
    ck.add("interim.no_boot_pins", all(k not in si for k in BOOT_PINS), "absent")
    return {"only_final": only_f, "only_interim": only_i, "changed": changed}


def verify_github_release(ck: Checks, rel_json: Path, assets_dir: Path,
                          meta_dir: Path) -> dict:
    rel = json.loads(rel_json.read_text(encoding="utf-8"))
    ck.add("github.tag", rel.get("tag_name") == RELEASE_TAG, str(rel.get("tag_name")))
    ck.add("github.published", rel.get("draft") is False, f"draft={rel.get('draft')}")
    ck.add("github.target", str(rel.get("target_commitish", "")).startswith("35e15dee"),
           str(rel.get("target_commitish")))
    assets = {a["name"]: a for a in rel.get("assets") or []}
    ck.add("github.asset_names", set(assets) == EXPECTED_GH_ASSETS,
           f"{sorted(assets)}")
    dig_ok = True
    local_hashes = {}
    for name, a in assets.items():
        p = assets_dir / name
        if not p.is_file():
            dig_ok = False
            continue
        h = sha256_file(p)
        local_hashes[name] = h
        if a.get("digest") != f"sha256:{h}":
            dig_ok = False
    ck.add("github.asset_digests", dig_ok, json.dumps(local_hashes, sort_keys=True))
    same_meta = {}
    for name in METADATA_ASSETS:
        a = assets_dir / name
        b = meta_dir / name
        same_meta[name] = a.is_file() and b.is_file() and a.read_bytes() == b.read_bytes()
    ck.add("github.metadata_matches_release_dir", all(same_meta.values()),
           json.dumps(same_meta, sort_keys=True))
    fd = json.loads((assets_dir / "final_delivery.json").read_text(encoding="utf-8"))
    ck.add("delivery.identity", fd.get("sha256") == PKG_SHA256
           and fd.get("size") == PKG_BYTES and fd.get("single_file") is True
           and fd.get("url") == "https://gofile.io/d/mIkbc6ge"
           and fd.get("release_tag") == RELEASE_TAG
           and "TEST" not in str(fd.get("label", "")).upper(),
           f"{fd.get('url')} {fd.get('label')}")
    body = rel.get("body") or ""
    claims = {
        "sha256": PKG_SHA256 in body,
        "bytes": "2,784,952,320" in body,
        "official_link": "https://gofile.io/d/mIkbc6ge" in body,
        "elf": ELF_SHA256 in body,
        "manifest": MANIFEST_SHA256 in body,
        "supersedes_v20": "9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866" in body,
        "honest_console_pending": "PENDING" in body,
    }
    ck.add("github.body_claims", all(claims.values()), json.dumps(claims, sort_keys=True))
    lv = json.loads((assets_dir / "live_release_verification_v21.json").read_text(encoding="utf-8"))
    ck.add("github.live_verifier_asset", lv.get("verdict") == "PASS"
           and (lv.get("summary") or {}).get("passed") == 64
           and lv.get("sha256") == PKG_SHA256 and lv.get("bytes") == PKG_BYTES
           and lv.get("download_page") == "https://gofile.io/d/mIkbc6ge",
           f"{lv.get('verdict')} {lv.get('summary')}")
    pa = json.loads((assets_dir / "verify_p30_release_v21_artifact.json").read_text(encoding="utf-8"))
    ck.add("github.p30_verifier_asset", pa.get("verdict") == "PASS"
           and (pa.get("counts") or {}).get("passed") == 160
           and (pa.get("counts") or {}).get("failed") == 0,
           f"{pa.get('verdict')} {pa.get('counts')}")
    return {"tag": rel.get("tag_name"), "draft": rel.get("draft"),
            "prerelease": rel.get("prerelease"), "target_commitish": rel.get("target_commitish"),
            "assets": local_hashes}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--release-dir", required=True,
                    help="directory with the release metadata (SHA256SUMS etc.)")
    ap.add_argument("--extract-root", required=True, help="PkgTool pkg_extract uroot")
    ap.add_argument("--elf", help="drunken_goddess.elf path (optional scan)")
    ap.add_argument("--interim-report",
                    help="package-report.json of the interim TEST package 6c411665")
    ap.add_argument("--gh-release-json", help="GitHub API release JSON (ps4-fake-pkg-v2.1)")
    ap.add_argument("--gh-assets-dir", help="downloaded GitHub release assets dir")
    ap.add_argument("--json-out", help="write evidence JSON")
    args = ap.parse_args(argv)

    ck = Checks()
    pkg = Path(args.pkg).resolve()
    meta_dir = Path(args.release_dir).resolve()
    extract_root = Path(args.extract_root).resolve()
    verify_pkg(ck, pkg)
    meta = verify_metadata(ck, pkg, meta_dir)
    delta = None
    if "_report" in meta and extract_root.is_dir():
        verify_extract(ck, extract_root, meta["_report"])
    else:
        ck.add("extract.available", False, str(extract_root))
    if args.elf:
        verify_elf(ck, Path(args.elf).resolve())
    if args.interim_report and "_report" in meta:
        delta = verify_interim_delta(ck, Path(args.interim_report).resolve(), meta["_report"])
    gh = None
    if args.gh_release_json and args.gh_assets_dir:
        gh = verify_github_release(ck, Path(args.gh_release_json).resolve(),
                                   Path(args.gh_assets_dir).resolve(), meta_dir)
    summary = ck.summary()
    evidence = {
        "schema": "dgps4.p93.agent30-published-v21-audit/1",
        "tool": "tools/ps4/p93/agent30/verify_published_v21_agent30.py",
        "generated_utc": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": summary["verdict"],
        "summary": summary,
        "pkg": {"path": str(pkg), "sha256": PKG_SHA256, "bytes": PKG_BYTES},
        "interim_delta": delta,
        "github_release": gh,
        "checks": ck.items,
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"AGENT30_PUBLISHED_V21_{summary['verdict']}: total={summary['total']} "
          f"passed={summary['passed']} failed={summary['failed']}")
    return 0 if summary["failed"] == 0 else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # usage/IO error
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
