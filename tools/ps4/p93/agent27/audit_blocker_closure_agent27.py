#!/usr/bin/env python3
"""Agent-27 P93-38 helper: blocker evidence closure audit on the fixed-ELF v2.1 candidate.

Two read-only modes (standard library only, no network):

1. ``candidate`` - audit a canonical p93 build output directory (a44's single-file
   PKG v2.1 build) and optionally its extracted ``uroot`` directly from bytes:

   * PKG / ELF / eboot size, sha256 and magic vs ``build-info.txt`` and the
     expected canonical pins;
   * ELF host-path / shader-dir token scan (fixed shader default
     ``/app0/assets/shaders`` NUL-wrapped, zero Windows build-host paths);
   * eboot.bin token scan (zero host shader paths, benign create-fself ``-in``
     path tolerated and reported);
   * ``reproduce.sh`` provenance: 40-hex ``# repo_commit_at_build='<sha>'``
     matching the canonical source commit and ``PS4_SPLIT_RELEASE='0'``;
   * ``build-info.txt`` required fields and ``SHA256SUMS.txt`` self-check;
   * ``package-report.json`` consistency (full mode, validate/extract counts);
   * extracted ``uroot``: the three boot-required inputs missing from the interim
     crashing PKG, three identical uniform720 prepared-movies manifests with
     semantic pack_digest recomputation, seven GNM shaders, movie layout;
   * an ELF gap probe for the OpenH264 decode hook (reported as OPEN_GAP, never
     counted as an artifact failure).

2. ``closure`` - combine a candidate audit JSON with committed repo evidence
   (read through ``git show`` / ``git grep`` on the given refs) and produce a
   truthful CLOSED / OPEN ledger for the interim-PS4-crash closure, release
   artifact metadata truth, owner committed evidence staleness, publish/live
   verification, console verification and known source gaps. It never trusts a
   committed PASS artifact whose bytes pin the bad ELF / split package.

Exit codes: candidate mode 0 if artifact verdict is PASS else 1; closure mode
0 unless the candidate artifact verdict is FAIL.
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

SCHEMA_CANDIDATE = "p93.agent27.candidate_audit/1"
SCHEMA_CLOSURE = "p93.agent27.closure_ledger/1"
TOOL_ID = "agent-27/p93/P93-38/audit_blocker_closure_agent27"

CANONICAL = {
    "pkg_name": "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
    "pkg_sha256": "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755",
    "pkg_bytes": 2784952320,
    "pkg_magic": "7f434e54",
    "elf_sha256": "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7",
    "elf_bytes": 8561560,
    "elf_magic": "7f454c46",
    "eboot_sha256": "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70",
    "eboot_bytes": 6904240,
    "eboot_magic": "4f153d1d",
    "source_commit": "5ad3c14af19980e608cbaf7f840f82773c52d967",
    "manifest_sha256": "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f",
    "manifest_bytes": 292017,
    "manifest_source_manifest_sha256": "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b",
    "manifest_pack_digest": "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa",
    "manifest_output_bytes": 118386369,
    "manifest_movies": 85,
    "manifest_resolution": "1280x720",
    "extra_file_count": 321,
    "extra_asset_total_bytes": 191388946,
    "bundle_manifest_sha256": "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
    "target_commit_id": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
    "title": "Drunken Goddess Reflux",
    "title_id": "DGOD00001",
    "boot_pins": {
        "analysis/gameplay/blueprint_probe.json": (
            "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
            119926,
        ),
        "analysis/gameplay/extracted/event_scripts/title.json": (
            "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
            8457,
        ),
        "analysis/video/video_inventory.json": (
            "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
            491557,
        ),
    },
    "manifest_paths": [
        "analysis/video/prepared_movies_manifest.json",
        "movies/prepared_movies_manifest.json",
        "assets/prepared_movies_manifest.json",
    ],
    "shaders": {
        "clear.frag.sb": ("be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630", 240),
        "dg_2d.frag.sb": ("411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192", 340),
        "dg_2d.vert.sb": ("7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d", 228),
        "dg_scene3d.frag.sb": ("3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb", 384),
        "dg_scene3d.vert.sb": ("7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3", 308),
        "tri_static.frag.sb": ("a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f", 248),
        "tri_static.vert.sb": ("dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c", 304),
    },
    "uroot_file_count": 422,
    "movies_mp4_count": 85,
    "video_assets_mp4_count": 85,
    "stale_markers": ["be81fbd2", "50899a05", "796913c1", "f5f288ed", "d6942f9a"],
    "owner_evidence_paths": [
        "reports/evidence/p93/verify_p30_release_v21_artifact.json",
        "reports/evidence/p93/final_elf_build_info.json",
        "reports/evidence/p93/release_metadata/release-manifest.json",
        "reports/evidence/p93/release_metadata/build-info.txt",
        "analysis/release_gate/final_elf_build_info.json",
    ],
}


def utcnow():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def parse_build_info(text):
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip()
    return out


SUMS_RE = re.compile(r"^([0-9a-f]{64}) \*(.+)$")


def parse_sums(text):
    entries, errors = [], []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\r")
        if not line.strip():
            continue
        match = SUMS_RE.match(line)
        if not match:
            errors.append(f"line {lineno}: bad format {line[:80]!r}")
            continue
        entries.append((match.group(1), match.group(2).strip()))
    return entries, errors


def make_check(cid, title, status, expected=None, actual=None, detail="", required=True, group="artifact"):
    return {
        "id": cid,
        "title": title,
        "group": group,
        "required": required,
        "status": status,
        "expected": expected,
        "actual": actual,
        "detail": detail,
    }


def _token_counts(data, tokens):
    return {tok.decode("ascii", "replace"): data.count(tok) for tok in tokens}


def _standalone_nul(data, token):
    count = data.count(token)
    hits = []
    start = 0
    while len(hits) < 4:
        idx = data.find(token, start)
        if idx < 0:
            break
        before = data[idx - 1] if idx > 0 else -1
        after = data[idx + len(token)] if idx + len(token) < len(data) else -1
        hits.append({"offset": idx, "before": before, "after": after})
        start = idx + 1
    return count, hits


def audit_candidate(candidate_dir, uroot=None, pins=None):
    """Audit a candidate build output dir (and optionally extracted uroot)."""
    pins = dict(CANONICAL if pins is None else pins)
    cdir = Path(candidate_dir)
    checks = []
    facts = {"candidate_dir": str(cdir), "generated_utc": utcnow()}

    build_info_path = cdir / "build-info.txt"
    bi = parse_build_info(build_info_path.read_text(encoding="utf-8", errors="replace")) if build_info_path.is_file() else {}
    facts["build_info_present"] = build_info_path.is_file()

    # A01 pkg -----------------------------------------------------------------
    pkg_name = bi.get("pkg_name") or pins["pkg_name"]
    pkg_path = cdir / pkg_name
    if pkg_path.is_file():
        pkg_size = pkg_path.stat().st_size
        pkg_sha = sha256_file(pkg_path)
        with open(pkg_path, "rb") as fh:
            pkg_magic = fh.read(4).hex()
        facts["pkg"] = {"name": pkg_name, "bytes": pkg_size, "sha256": pkg_sha, "magic": pkg_magic}
        problems = []
        if str(pkg_size) != bi.get("pkg_bytes"):
            problems.append(f"size {pkg_size} != build-info pkg_bytes {bi.get('pkg_bytes')!r}")
        if pkg_sha != bi.get("pkg_sha256"):
            problems.append("sha256 != build-info pkg_sha256")
        if pkg_size != pins["pkg_bytes"]:
            problems.append(f"size {pkg_size} != canonical pin {pins['pkg_bytes']}")
        if pkg_sha != pins["pkg_sha256"]:
            problems.append(f"sha256 {pkg_sha} != canonical pin {pins['pkg_sha256']}")
        if pkg_magic != pins["pkg_magic"]:
            problems.append(f"magic {pkg_magic} != {pins['pkg_magic']}")
        checks.append(make_check(
            "A01", "PKG bytes/sha256/magic", "PASS" if not problems else "FAIL",
            expected={"bytes": pins["pkg_bytes"], "sha256": pins["pkg_sha256"], "magic": pins["pkg_magic"]},
            actual=facts["pkg"], detail="; ".join(problems),
        ))
    else:
        facts["pkg"] = {"name": pkg_name, "present": False}
        checks.append(make_check("A01", "PKG bytes/sha256/magic", "FAIL", expected={"present": True},
                                 actual={"present": False}, detail=f"missing {pkg_path}"))

    # A02 elf -----------------------------------------------------------------
    elf_path = cdir / "drunken_goddess.elf"
    elf_data = None
    if elf_path.is_file():
        elf_data = elf_path.read_bytes()
        elf_size = len(elf_data)
        elf_sha = sha256_bytes(elf_data)
        elf_magic = elf_data[:4].hex()
        facts["elf"] = {"bytes": elf_size, "sha256": elf_sha, "magic": elf_magic}
        problems = []
        if str(elf_size) != bi.get("elf_bytes"):
            problems.append(f"size {elf_size} != build-info elf_bytes {bi.get('elf_bytes')!r}")
        if elf_sha != bi.get("elf_sha256"):
            problems.append("sha256 != build-info elf_sha256")
        if elf_size != pins["elf_bytes"]:
            problems.append(f"size {elf_size} != canonical pin {pins['elf_bytes']}")
        if elf_sha != pins["elf_sha256"]:
            problems.append(f"sha256 {elf_sha} != canonical pin {pins['elf_sha256']}")
        if elf_magic != pins["elf_magic"]:
            problems.append(f"magic {elf_magic} != {pins['elf_magic']}")
        checks.append(make_check(
            "A02", "ELF bytes/sha256/magic", "PASS" if not problems else "FAIL",
            expected={"bytes": pins["elf_bytes"], "sha256": pins["elf_sha256"], "magic": pins["elf_magic"]},
            actual=facts["elf"], detail="; ".join(problems),
        ))
    else:
        facts["elf"] = {"present": False}
        checks.append(make_check("A02", "ELF bytes/sha256/magic", "FAIL", expected={"present": True},
                                 actual={"present": False}, detail=f"missing {elf_path}"))

    # A03 eboot ---------------------------------------------------------------
    eboot_path = cdir / "drunken_goddess.eboot.bin"
    eboot_data = None
    if eboot_path.is_file():
        eboot_data = eboot_path.read_bytes()
        eboot_size = len(eboot_data)
        eboot_sha = sha256_bytes(eboot_data)
        eboot_magic = eboot_data[:4].hex()
        facts["eboot"] = {"bytes": eboot_size, "sha256": eboot_sha, "magic": eboot_magic}
        problems = []
        if str(eboot_size) != bi.get("eboot_bytes"):
            problems.append(f"size {eboot_size} != build-info eboot_bytes {bi.get('eboot_bytes')!r}")
        if eboot_sha != bi.get("eboot_sha256"):
            problems.append("sha256 != build-info eboot_sha256")
        if eboot_size != pins["eboot_bytes"]:
            problems.append(f"size {eboot_size} != canonical pin {pins['eboot_bytes']}")
        if eboot_sha != pins["eboot_sha256"]:
            problems.append(f"sha256 {eboot_sha} != canonical pin {pins['eboot_sha256']}")
        if eboot_magic != pins["eboot_magic"]:
            problems.append(f"magic {eboot_magic} != {pins['eboot_magic']}")
        checks.append(make_check(
            "A03", "eboot bytes/sha256/magic", "PASS" if not problems else "FAIL",
            expected={"bytes": pins["eboot_bytes"], "sha256": pins["eboot_sha256"], "magic": pins["eboot_magic"]},
            actual=facts["eboot"], detail="; ".join(problems),
        ))
    else:
        facts["eboot"] = {"present": False}
        checks.append(make_check("A03", "eboot bytes/sha256/magic", "FAIL", expected={"present": True},
                                 actual={"present": False}, detail=f"missing {eboot_path}"))

    # A04 ELF token scan ------------------------------------------------------
    if elf_data is None:
        checks.append(make_check("A04", "ELF shader default + host token scan", "FAIL",
                                 expected={"host_tokens": 0, "shader_token": 1}, actual={"elf": "missing"}))
    else:
        forbidden = [b"C:/Program Files", b"C:\\Program Files", b"Program Files/Git", b"C:/", b"C:\\",
                     b"dgps4-a", b"dgps4-cache"]
        counts = _token_counts(elf_data, forbidden)
        shader = b"/app0/assets/shaders"
        scount, shits = _standalone_nul(elf_data, shader)
        standalone_ok = scount == 1 and shits and shits[0]["before"] == 0 and shits[0]["after"] == 0
        problems = [f"host token {tok}={cnt}" for tok, cnt in counts.items() if cnt]
        if scount != 1:
            problems.append(f"/app0/assets/shaders count={scount}")
        elif not standalone_ok:
            problems.append("/app0/assets/shaders not NUL-wrapped")
        facts["elf_tokens"] = {"forbidden": counts, "shader_token_count": scount, "shader_hits": shits}
        checks.append(make_check(
            "A04", "ELF shader default + host token scan", "PASS" if not problems else "FAIL",
            expected={"forbidden_all_zero": True, "shader_token": 1, "nul_wrapped": True},
            actual=facts["elf_tokens"], detail="; ".join(problems),
        ))

    # A05 eboot token scan ----------------------------------------------------
    if eboot_data is None:
        checks.append(make_check("A05", "eboot shader default + host path scan", "FAIL",
                                 expected={"host_shader_path": 0}, actual={"eboot": "missing"}))
    else:
        forbidden = [b"Program Files", b"C:\\", b"dgps4-cache"]
        counts = _token_counts(eboot_data, forbidden)
        shader = b"/app0/assets/shaders"
        scount, shits = _standalone_nul(eboot_data, shader)
        standalone_ok = scount == 1 and shits and shits[0]["before"] == 0 and shits[0]["after"] == 0
        cdrive = eboot_data.count(b"C:/")
        benign_match = None
        benign_ok = True
        if cdrive > 1:
            benign_ok = False
        elif cdrive == 1:
            match = re.search(rb"C:/[ -~]*?/drunken_goddess\.elf", eboot_data)
            if not match:
                benign_ok = False
            else:
                benign_match = match.group(0).decode("ascii", "replace")
                # any dgps4-a token must live inside that single create-fself input path
                mask = bytearray(eboot_data)
                for i in range(match.start(), match.end()):
                    mask[i] = 0
                if bytes(mask).count(b"dgps4-a"):
                    benign_ok = False
        problems = [f"forbidden token {tok}={cnt}" for tok, cnt in counts.items() if cnt]
        if not (scount == 1 and standalone_ok):
            problems.append(f"/app0/assets/shaders count={scount} standalone={bool(standalone_ok)}")
        if not benign_ok:
            problems.append(f"C:/ occurrences={cdrive} not confined to create-fself -in ELF path")
        facts["eboot_tokens"] = {
            "forbidden": counts, "shader_token_count": scount, "c_drive_count": cdrive,
            "benign_create_fself_input": benign_match,
        }
        checks.append(make_check(
            "A05", "eboot shader default + host path scan", "PASS" if not problems else "FAIL",
            expected={"forbidden_all_zero": True, "shader_token": 1, "nul_wrapped": True,
                      "c_drive_count_max": 1},
            actual=facts["eboot_tokens"], detail="; ".join(problems),
        ))

    # A06 reproduce.sh --------------------------------------------------------
    repro_path = cdir / "reproduce.sh"
    if repro_path.is_file():
        rtext = repro_path.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"^# repo_commit_at_build='([0-9a-f]{40})'$", rtext, re.M)
        commit = match.group(1) if match else None
        split_export = "export PS4_SPLIT_RELEASE='0'" in rtext
        unknown_marker = "repo_commit_at_build='unknown'" in rtext
        facts["reproduce"] = {
            "sha256": sha256_bytes(rtext.encode("utf-8", "replace")),
            "repo_commit_at_build": commit, "split_release_zero": split_export,
            "unknown_marker": unknown_marker,
        }
        problems = []
        if not match:
            problems.append("no 40-hex '# repo_commit_at_build=<sha>' line")
        elif commit != pins["source_commit"]:
            problems.append(f"repo_commit_at_build {commit} != canonical {pins['source_commit']}")
        if unknown_marker:
            problems.append("contains repo_commit_at_build='unknown'")
        if not split_export:
            problems.append("missing export PS4_SPLIT_RELEASE='0'")
        checks.append(make_check(
            "A06", "reproduce.sh provenance (40-hex repo commit, split=0)", "PASS" if not problems else "FAIL",
            expected={"repo_commit_at_build": pins["source_commit"], "split_release_zero": True},
            actual=facts["reproduce"], detail="; ".join(problems),
        ))
    else:
        facts["reproduce"] = {"present": False}
        checks.append(make_check("A06", "reproduce.sh provenance (40-hex repo commit, split=0)", "FAIL",
                                 expected={"present": True}, actual={"present": False}, detail=f"missing {repro_path}"))

    # A07 build-info ----------------------------------------------------------
    bi_expected = {
        "packaging": "ok",
        "report_status": "ok",
        "split_release": "0",
        "package_mode": "full",
        "render_ps4_gnm": "ON",
        "extra_file_count": str(pins["extra_file_count"]),
        "extra_asset_file_count": str(pins["extra_file_count"]),
        "extra_asset_total_bytes": str(pins["extra_asset_total_bytes"]),
        "prepared_movies_manifest_sha256": pins["manifest_sha256"],
        "pkg_sha256": pins["pkg_sha256"],
        "elf_sha256": pins["elf_sha256"],
        "eboot_sha256": pins["eboot_sha256"],
        "pkg_bytes": str(pins["pkg_bytes"]),
        "elf_bytes": str(pins["elf_bytes"]),
        "eboot_bytes": str(pins["eboot_bytes"]),
        "pkg_validate_fail_checks": "0",
        "pkg_validate_ok_checks": "28",
        "pkg_extract_checked_files": "421",
        "pkg_extract_matched_files": "421",
        "pkg_listentries_entries": "14",
        "bundle_manifest_sha256": pins["bundle_manifest_sha256"],
        "bundle_budget_compliant": "true",
    }
    bi_mismatch = []
    for key, want in bi_expected.items():
        got = bi.get(key)
        if got != want:
            bi_mismatch.append({"key": key, "expected": want, "actual": got})
    facts["build_info"] = {"present": facts["build_info_present"], "mismatches": bi_mismatch}
    checks.append(make_check(
        "A07", "build-info.txt required fields", "PASS" if not bi_mismatch and facts["build_info_present"] else "FAIL",
        expected={k: bi_expected[k] for k in ("packaging", "report_status", "split_release", "extra_file_count")},
        actual={"mismatches": bi_mismatch[:12], "mismatch_count": len(bi_mismatch)},
        detail="" if not bi_mismatch else f"{len(bi_mismatch)} mismatching field(s)",
    ))

    # A08 SHA256SUMS ----------------------------------------------------------
    sums_path = cdir / "SHA256SUMS.txt"
    if sums_path.is_file():
        entries, parse_errors = parse_sums(sums_path.read_text(encoding="utf-8", errors="replace"))
        required_names = {pkg_name, "build-info.txt", "package-report.json", "reproduce.sh",
                          "drunken_goddess.elf", "drunken_goddess.eboot.bin"}
        verified, mismatches, missing, missing_optional = 0, [], [], []
        listed = set()
        for digest, name in entries:
            listed.add(name)
            path = cdir / name
            if not path.is_file():
                missing.append(name)
                if name not in required_names:
                    missing_optional.append(name)
                continue
            actual = sha256_file(path)
            if actual == digest:
                verified += 1
            else:
                mismatches.append({"name": name, "expected": digest, "actual": actual})
        missing_required = [n for n in missing if n in required_names]
        unlisted_required = sorted(required_names - listed)
        problems = []
        if parse_errors:
            problems.append(f"{len(parse_errors)} bad SHA256SUMS line(s)")
        if mismatches:
            problems.append(f"{len(mismatches)} hash mismatch(es)")
        if missing_required:
            problems.append(f"missing required file(s): {missing_required}")
        if unlisted_required:
            problems.append(f"required file(s) not listed: {unlisted_required}")
        facts["sums"] = {
            "entries": len(entries), "verified": verified, "mismatches": mismatches,
            "missing": missing, "missing_optional": missing_optional,
            "missing_required": missing_required, "parse_errors": parse_errors,
            "unlisted_required": unlisted_required,
        }
        checks.append(make_check(
            "A08", "SHA256SUMS.txt self-verification", "PASS" if not problems else "FAIL",
            expected={"all_listed_files_match": True, "required_listed": sorted(required_names)},
            actual={"entries": len(entries), "verified": verified, "mismatch_count": len(mismatches),
                    "missing_required": missing_required, "missing_optional_count": len(missing_optional)},
            detail="; ".join(problems),
        ))
    else:
        facts["sums"] = {"present": False}
        checks.append(make_check("A08", "SHA256SUMS.txt self-verification", "FAIL",
                                 expected={"present": True}, actual={"present": False}, detail=f"missing {sums_path}"))

    # A09 package-report.json -------------------------------------------------
    report_path = cdir / "package-report.json"
    if report_path.is_file():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError as exc:
            report = None
            report_err = str(exc)
        else:
            report_err = ""
        if report is None:
            facts["package_report"] = {"parse_error": report_err}
            checks.append(make_check("A09", "package-report.json consistency", "FAIL",
                                     expected={"json": True}, actual={"parse_error": report_err}))
        else:
            def dig(doc, *keys):
                cur = doc
                for key in keys:
                    if not isinstance(cur, dict) or key not in cur:
                        return None
                    cur = cur[key]
                return cur

            rproblems = []
            expectations = [
                ("schema", dig(report, "schema"), "dg.ps4-package-report/1"),
                ("mode", dig(report, "mode"), "full"),
                ("status", dig(report, "status"), "ok"),
                ("dry_run", dig(report, "dry_run"), False),
                ("extra_asset_file_count", dig(report, "extra_asset_file_count"), pins["extra_file_count"]),
                ("extra_asset_total_bytes", dig(report, "extra_asset_total_bytes"), pins["extra_asset_total_bytes"]),
                ("app.elf.sha256", dig(report, "app", "elf", "sha256"), pins["elf_sha256"]),
                ("app.elf.bytes", dig(report, "app", "elf", "bytes"), pins["elf_bytes"]),
                ("app.eboot.sha256", dig(report, "app", "eboot", "sha256"), pins["eboot_sha256"]),
                ("app.eboot.bytes", dig(report, "app", "eboot", "bytes"), pins["eboot_bytes"]),
                ("package.sha256", dig(report, "package", "sha256"), pins["pkg_sha256"]),
                ("package.bytes", dig(report, "package", "bytes"), pins["pkg_bytes"]),
                ("package.magic", dig(report, "package", "magic"), pins["pkg_magic"]),
                ("package.pkg_validate.exit_code", dig(report, "package", "pkg_validate", "exit_code"), 0),
                ("package.pkg_validate.ok_checks", dig(report, "package", "pkg_validate", "ok_checks"), 28),
                ("package.pkg_validate.fail_checks", dig(report, "package", "pkg_validate", "fail_checks"), 0),
                ("validation.pkg_extract.exit_code", dig(report, "validation", "pkg_extract", "exit_code"), 0),
                ("validation.pkg_extract.checked_files", dig(report, "validation", "pkg_extract", "checked_files"), 421),
                ("validation.pkg_extract.matched_files", dig(report, "validation", "pkg_extract", "matched_files"), 421),
                ("validation.pkg_extract.mismatches", dig(report, "validation", "pkg_extract", "mismatches"), []),
                ("validation.pkg_listentries.entries", dig(report, "validation", "pkg_listentries", "entries"), 14),
                ("validation.budget.compliant", dig(report, "validation", "budget", "compliant"), True),
                ("metadata.title", dig(report, "metadata", "title"), pins["title"]),
                ("metadata.title_id", dig(report, "metadata", "title_id"), pins["title_id"]),
                ("metadata.content_id", dig(report, "metadata", "content_id"), pins["target_commit_id"]),
            ]
            for name, got, want in expectations:
                if got != want:
                    rproblems.append({"field": name, "expected": want, "actual": got})
            facts["package_report"] = {
                "sha256": sha256_file(report_path), "mismatches": rproblems,
                "pkg_validate": dig(report, "package", "pkg_validate"),
                "extra_asset_file_count": dig(report, "extra_asset_file_count"),
            }
            checks.append(make_check(
                "A09", "package-report.json consistency", "PASS" if not rproblems else "FAIL",
                expected={"status": "ok", "mode": "full", "pkg_validate_ok": 28, "pkg_extract_matched": 421},
                actual={"mismatches": rproblems[:12], "mismatch_count": len(rproblems)},
                detail="" if not rproblems else f"{len(rproblems)} mismatching field(s)",
            ))
    else:
        facts["package_report"] = {"present": False}
        checks.append(make_check("A09", "package-report.json consistency", "FAIL",
                                 expected={"present": True}, actual={"present": False}, detail=f"missing {report_path}"))

    # A10 extracted uroot -----------------------------------------------------
    if uroot is None:
        facts["uroot"] = {"provided": False}
        checks.append(make_check("A10", "extracted uroot: boot pins, manifests, shaders", "SKIP",
                                 expected={"provided": True}, actual={"provided": False},
                                 detail="--uroot not provided"))
    else:
        uroot_dir = Path(uroot)
        if not uroot_dir.is_dir():
            facts["uroot"] = {"provided": True, "exists": False}
            checks.append(make_check("A10", "extracted uroot: boot pins, manifests, shaders", "FAIL",
                                     expected={"exists": True}, actual={"exists": False},
                                     detail=f"missing {uroot_dir}"))
        else:
            uproblems = []
            files = [p for p in uroot_dir.rglob("*") if p.is_file()]
            file_count = len(files)
            if file_count != pins["uroot_file_count"]:
                uproblems.append(f"file count {file_count} != {pins['uroot_file_count']}")
            boot = {}
            for rel, (want_sha, want_bytes) in pins["boot_pins"].items():
                p = uroot_dir / rel
                if not p.is_file():
                    boot[rel] = {"present": False}
                    uproblems.append(f"boot pin missing {rel}")
                    continue
                got_sha = sha256_file(p)
                got_bytes = p.stat().st_size
                boot[rel] = {"bytes": got_bytes, "sha256": got_sha}
                if got_sha != want_sha or got_bytes != want_bytes:
                    uproblems.append(f"boot pin mismatch {rel}: {got_bytes}B {got_sha}")
            manifests = {}
            first_manifest = None
            for rel in pins["manifest_paths"]:
                p = uroot_dir / rel
                if not p.is_file():
                    manifests[rel] = {"present": False}
                    uproblems.append(f"manifest missing {rel}")
                    continue
                got_sha = sha256_file(p)
                got_bytes = p.stat().st_size
                manifests[rel] = {"bytes": got_bytes, "sha256": got_sha}
                if got_sha != pins["manifest_sha256"] or got_bytes != pins["manifest_bytes"]:
                    uproblems.append(f"manifest mismatch {rel}: {got_bytes}B {got_sha}")
                if first_manifest is None:
                    first_manifest = p
            semantics = {"evaluated": False}
            if first_manifest is not None:
                try:
                    mdoc = json.loads(first_manifest.read_text(encoding="utf-8", errors="replace"))
                except json.JSONDecodeError as exc:
                    uproblems.append(f"manifest json parse error: {exc}")
                    mdoc = None
                if isinstance(mdoc, dict):
                    vids = mdoc.get("videos") or []
                    summary = mdoc.get("summary") or {}
                    lines = []
                    tot_bytes = 0
                    resolutions = set()
                    all_ok = True
                    indexes = []
                    for v in sorted(vids, key=lambda x: x.get("index", -1)):
                        out = v.get("output") or {}
                        inp = v.get("input") or {}
                        indexes.append(v.get("index"))
                        lines.append("%s\t%s\t%s\t%s\t%s" % (
                            v.get("index"), v.get("action"), inp.get("sha256"), out.get("sha256"), out.get("bytes")))
                        tot_bytes += int(out.get("bytes") or 0)
                        resolutions.add(f"{out.get('width')}x{out.get('height')}")
                        all_ok = all_ok and bool(v.get("ok")) and not (v.get("errors") or [])
                    payload = ("\n".join(lines) + "\n").encode("ascii", "replace")
                    recomputed_digest = sha256_bytes(payload)
                    semantics = {
                        "evaluated": True,
                        "schema": mdoc.get("schema"),
                        "policy": mdoc.get("policy"),
                        "source_manifest_sha256": (mdoc.get("source_manifest") or {}).get("sha256"),
                        "source_manifest_videos": (mdoc.get("source_manifest") or {}).get("videos"),
                        "videos": len(vids),
                        "indexes_0_to_84": indexes == list(range(pins["manifest_movies"])),
                        "all_videos_ok": all_ok,
                        "output_bytes_sum": tot_bytes,
                        "resolutions": sorted(resolutions),
                        "summary_outputs": summary.get("outputs"),
                        "summary_passed": summary.get("passed"),
                        "summary_failed": summary.get("failed"),
                        "summary_output_bytes": summary.get("output_bytes"),
                        "summary_output_resolutions": summary.get("output_resolutions"),
                        "declared_pack_digest": summary.get("pack_digest_sha256"),
                        "recomputed_pack_digest": recomputed_digest,
                    }
                    sem_expect = [
                        ("schema", mdoc.get("schema"), "dgps4.prepared-movies.v1"),
                        ("policy", mdoc.get("policy"), "uniform720"),
                        ("source_manifest.sha256", semantics["source_manifest_sha256"],
                         pins["manifest_source_manifest_sha256"]),
                        ("source_manifest.videos", semantics["source_manifest_videos"], pins["manifest_movies"]),
                        ("videos", len(vids), pins["manifest_movies"]),
                        ("indexes_0_to_N", semantics["indexes_0_to_84"], True),
                        ("all_videos_ok", all_ok, True),
                        ("output_bytes_sum", tot_bytes, pins["manifest_output_bytes"]),
                        ("resolutions", sorted(resolutions), [pins["manifest_resolution"]]),
                        ("summary.outputs", summary.get("outputs"), pins["manifest_movies"]),
                        ("summary.passed", summary.get("passed"), pins["manifest_movies"]),
                        ("summary.failed", summary.get("failed"), 0),
                        ("summary.output_bytes", summary.get("output_bytes"), pins["manifest_output_bytes"]),
                        ("summary.output_resolutions", summary.get("output_resolutions"),
                         {pins["manifest_resolution"]: pins["manifest_movies"]}),
                        ("declared_pack_digest", summary.get("pack_digest_sha256"), pins["manifest_pack_digest"]),
                        ("recomputed_pack_digest", recomputed_digest, pins["manifest_pack_digest"]),
                    ]
                    for name, got, want in sem_expect:
                        if got != want:
                            uproblems.append(f"manifest semantics {name}: got {got!r} want {want!r}")
            shaders_dir = uroot_dir / "assets" / "shaders"
            shaders = {}
            if shaders_dir.is_dir():
                for p in sorted(shaders_dir.iterdir()):
                    if p.is_file():
                        shaders[p.name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
            want_shaders = {name: {"bytes": size, "sha256": sha}
                            for name, (sha, size) in pins["shaders"].items()}
            if shaders != want_shaders:
                missing_sh = sorted(set(want_shaders) - set(shaders))
                extra_sh = sorted(set(shaders) - set(want_shaders))
                bad_sh = sorted(n for n in set(shaders) & set(want_shaders) if shaders[n] != want_shaders[n])
                uproblems.append(f"shaders mismatch missing={missing_sh} extra={extra_sh} bad={bad_sh}")
            movies_dir = uroot_dir / "movies"
            video_dir = uroot_dir / "assets" / "video"
            movies_mp4 = sorted(p.name for p in movies_dir.glob("*.mp4")) if movies_dir.is_dir() else []
            video_mp4 = sorted(p.name for p in video_dir.glob("*.mp4")) if video_dir.is_dir() else []
            if len(movies_mp4) != pins["movies_mp4_count"]:
                uproblems.append(f"movies/*.mp4 count {len(movies_mp4)} != {pins['movies_mp4_count']}")
            if len(video_mp4) != pins["video_assets_mp4_count"]:
                uproblems.append(f"assets/video/*.mp4 count {len(video_mp4)} != {pins['video_assets_mp4_count']}")
            root_eboot = uroot_dir / "eboot.bin"
            uroot_eboot = None
            if root_eboot.is_file():
                uroot_eboot = {"bytes": root_eboot.stat().st_size, "sha256": sha256_file(root_eboot)}
                if uroot_eboot["bytes"] != pins["eboot_bytes"] or uroot_eboot["sha256"] != pins["eboot_sha256"]:
                    uproblems.append("uroot/eboot.bin != canonical eboot")
            else:
                uproblems.append("uroot/eboot.bin missing")
            facts["uroot"] = {
                "provided": True, "exists": True, "file_count": file_count,
                "boot_pins": boot, "manifests": manifests, "manifest_semantics": semantics,
                "shaders": shaders, "movies_mp4_count": len(movies_mp4),
                "video_assets_mp4_count": len(video_mp4), "root_eboot": uroot_eboot,
            }
            checks.append(make_check(
                "A10", "extracted uroot: boot pins, manifests, shaders", "PASS" if not uproblems else "FAIL",
                expected={
                    "file_count": pins["uroot_file_count"],
                    "boot_pins": {k: {"bytes": v[1], "sha256": v[0]} for k, v in pins["boot_pins"].items()},
                    "manifest_sha256": pins["manifest_sha256"],
                    "manifest_bytes": pins["manifest_bytes"],
                    "manifest_pack_digest": pins["manifest_pack_digest"],
                    "shaders": want_shaders,
                },
                actual={"file_count": file_count, "boot": boot, "manifest_semantics": semantics,
                        "shader_count": len(shaders), "movies_mp4_count": len(movies_mp4),
                        "video_assets_mp4_count": len(video_mp4)},
                detail="; ".join(uproblems),
            ))

    # A11 gap probe: video decode hook ---------------------------------------
    if elf_data is not None:
        wels = elf_data.count(b"WelsCreateDecoder")
        hook_null = elf_data.count(b"PS4 decode hook factory returned null")
        off_marker = elf_data.count(b"DG_VIDEO_ENABLE_OPENH264=OFF")
        on_marker = elf_data.count(b"DG_VIDEO_ENABLE_OPENH264=ON")
        gap = wels == 0 and (hook_null >= 1 or off_marker >= 1)
        facts["video_decode_gap"] = {
            "wels_create_decoder_tokens": wels,
            "null_decode_hook_error_tokens": hook_null,
            "openh264_off_marker_tokens": off_marker,
            "openh264_on_marker_tokens": on_marker,
            "decoder_hook_linked": wels > 0,
            "gap_observed": gap,
        }
        checks.append(make_check(
            "A11", "PS4 video decode hook linkage (gap probe, not an artifact check)",
            "OPEN_GAP" if gap else "PASS", required=False, group="gap",
            expected={"wels_create_decoder_tokens_min": 1, "null_decode_hook_error_tokens": 0},
            actual=facts["video_decode_gap"],
            detail=("ELF has no OpenH264 decoder entrypoint and embeds the null decode-hook error path; "
                    "PS4 movie decode is not functional in this ELF (non-crash gap, see agent-9 review)")
                   if gap else "OpenH264 decoder entrypoint linked",
        ))
    else:
        checks.append(make_check("A11", "PS4 video decode hook linkage (gap probe, not an artifact check)",
                                 "SKIP", required=False, group="gap", actual={"elf": "missing"}))

    artifact = [c for c in checks if c["group"] == "artifact"]
    gaps = [c for c in checks if c["group"] == "gap"]
    summary = {
        "artifact_checks": len(artifact),
        "passed": sum(1 for c in artifact if c["status"] == "PASS"),
        "failed": sum(1 for c in artifact if c["status"] == "FAIL"),
        "skipped": sum(1 for c in artifact if c["status"] == "SKIP"),
        "gap_checks": len(gaps),
        "open_gaps": sum(1 for c in gaps if c["status"] == "OPEN_GAP"),
        "verdict": "FAIL" if any(c["status"] == "FAIL" for c in artifact if c["required"]) else "PASS",
    }
    return {
        "schema": SCHEMA_CANDIDATE,
        "tool": TOOL_ID,
        "generated_utc": utcnow(),
        "pins": {k: pins[k] for k in ("pkg_sha256", "pkg_bytes", "elf_sha256", "elf_bytes",
                                      "eboot_sha256", "eboot_bytes", "source_commit",
                                      "manifest_sha256")},
        "checks": checks,
        "facts": facts,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# closure mode
# ---------------------------------------------------------------------------


def git_run(repo, *args, timeout=180):
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def git_show(repo, ref, path):
    rc, out, _ = git_run(repo, "show", f"{ref}:{path}")
    return out if rc == 0 else None


def git_resolve(repo, spec):
    rc, out, _ = git_run(repo, "rev-parse", "--verify", "--quiet", spec)
    return out.strip() if rc == 0 and out.strip() else None


def git_ref_exists(repo, ref):
    return git_resolve(repo, f"{ref}^{{commit}}") is not None


def git_grep_files(repo, ref, needle, paths=("reports", "analysis")):
    rc, out, _ = git_run(repo, "grep", "-l", "-I", "--fixed-strings", needle, ref, "--", *paths)
    if rc != 0:
        return []
    prefix = ref + ":"
    files = []
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(prefix):
            line = line[len(prefix):]
        files.append(line)
    return sorted(set(files))


def audit_committed_evidence(repo, refs, pins, source_ref):
    stale_markers = pins["stale_markers"]
    files = []
    for ref in refs:
        if not git_ref_exists(repo, ref):
            files.append({"ref": ref, "path": None, "status": "REF_MISSING"})
            continue
        for path in pins["owner_evidence_paths"]:
            text = git_show(repo, ref, path)
            if text is None:
                continue
            stale = [m for m in stale_markers if m in text]
            canonical = (pins["pkg_sha256"] in text) or (pins["elf_sha256"] in text)
            if stale and not canonical:
                status = "STALE"
            elif stale and canonical:
                status = "MIXED"
            elif canonical:
                status = "CANONICAL"
            else:
                status = "OTHER"
            files.append({
                "ref": ref, "path": path, "status": status,
                "stale_markers": stale, "contains_canonical": canonical,
                "sha256": sha256_bytes(text.encode("utf-8", "replace")),
            })

    canonical_claims = []
    live_evidence = []
    console_evidence = []
    for ref in refs:
        if not git_ref_exists(repo, ref):
            continue
        hits = set()
        hits.update(git_grep_files(repo, ref, pins["pkg_sha256"]))
        hits.update(git_grep_files(repo, ref, pins["elf_sha256"]))
        for path in sorted(hits):
            text = git_show(repo, ref, path)
            if text is None:
                continue
            parsed_pass = False
            verdict = None
            try:
                doc = json.loads(text)
            except (json.JSONDecodeError, ValueError):
                doc = None
            if isinstance(doc, dict):
                verdict = doc.get("verdict") or doc.get("result")
                if verdict is None and "ok" in doc:
                    verdict = "PASS" if doc.get("ok") is True else "FAIL"
                parsed_pass = str(verdict).upper() == "PASS"
            lower_path = path.lower()
            has_gofile = "gofile.io" in text
            entry = {
                "ref": ref, "path": path, "json_verdict_pass": parsed_pass,
                "verdict": verdict, "mentions_gofile": has_gofile,
                "sha256": sha256_bytes(text.encode("utf-8", "replace")),
            }
            canonical_claims.append(entry)
            if parsed_pass and any(tok in lower_path for tok in ("live", "release", "delivery", "gofile", "download")):
                live_evidence.append(entry)
            if parsed_pass and any(tok in lower_path for tok in ("console", "hardware", "ps4_hw", "device_run")):
                console_evidence.append(entry)

    return {
        "evidence_files": files,
        "canonical_claim_files": canonical_claims,
        "live_evidence": live_evidence,
        "console_evidence": console_evidence,
        "stale_evidence_files": [f for f in files if f["status"] in ("STALE", "MIXED")],
        "canonical_evidence_files": [f for f in files if f["status"] == "CANONICAL"],
    }


def check_release_published(repo, pins, tag_name="ps4-fake-pkg-v2.1"):
    tag_commit = git_resolve(repo, f"refs/tags/{tag_name}^{{commit}}")
    report = git_show(repo, "origin/main", "reports/tasks/p93.md")
    report_canonical = bool(report) and (
        pins["pkg_sha256"] in (report or "") or pins["elf_sha256"] in (report or ""))
    return {
        "tag_name": tag_name,
        "tag_present": tag_commit is not None,
        "tag_commit": tag_commit,
        "owner_report_present": report is not None,
        "owner_report_canonical": report_canonical,
    }


def check_source_gaps(repo, source_ref):
    native_rules = git_resolve(repo, f"{source_ref}:src/gameplay/search_native_rules.cpp")
    coll_src = git_resolve(repo, f"{source_ref}:src/gameplay/search_collection.cpp")
    p16_coll = git_resolve(repo, "b713d4ef:src/gameplay/search_collection.cpp")
    p16_ref_ok = git_resolve(repo, "b713d4ef^{commit}") is not None
    return {
        "source_ref": source_ref,
        "source_ref_resolvable": git_resolve(repo, f"{source_ref}^{{commit}}") is not None,
        "search_native_rules_present": native_rules is not None,
        "search_collection_blob": coll_src,
        "p16_ref_resolvable": p16_ref_ok,
        "p16_search_collection_blob": p16_coll,
        "p16_search_collection_differs": bool(coll_src and p16_coll and coll_src != p16_coll),
    }


def build_closure(candidate_audit, repo, refs=None, source_ref=None, pins=None):
    pins = dict(CANONICAL if pins is None else pins)
    refs = refs or ["origin/agent-51/p93", "origin/main"]
    source_ref = source_ref or pins["source_commit"]
    checks = {c["id"]: c for c in candidate_audit.get("checks", [])}
    facts = candidate_audit.get("facts", {})
    artifact_verdict = candidate_audit.get("summary", {}).get("verdict", "FAIL")

    committed = audit_committed_evidence(repo, refs, pins, source_ref)
    gaps = check_source_gaps(repo, source_ref)
    release = check_release_published(repo, pins)
    ref_tips = {ref: git_resolve(repo, f"{ref}^{{commit}}") for ref in refs}

    def row(rid, area, title, status, evidence, residual=""):
        return {"id": rid, "area": area, "title": title, "status": status,
                "evidence": evidence, "residual": residual}

    rows = []
    a10_ok = checks.get("A10", {}).get("status") == "PASS"
    boot = facts.get("uroot", {}).get("boot_pins")
    rows.append(row(
        "CR-1", "crash", "Interim PS4 crash cause 1: 3 boot-required /app0 inputs missing "
                         "(Boot.umap -> CS_Title_NewGame -> MediaPlaybackFailed logo)",
        "CLOSED" if a10_ok else "OPEN",
        {"boot_pins": boot, "a10": checks.get("A10", {}).get("status")},
        "" if a10_ok else "shadow content not verified present in extracted uroot (A10 not PASS)",
    ))
    msem = facts.get("uroot", {}).get("manifest_semantics", {})
    rows.append(row(
        "CR-2", "crash", "Interim crash cause 2: stale action-policy prepared_movies_manifest "
                         "(1df0c144, 19/85 policy mismatch) instead of uniform720",
        "CLOSED" if a10_ok and msem.get("recomputed_pack_digest") == pins["manifest_pack_digest"] else "OPEN",
        {"manifests": facts.get("uroot", {}).get("manifests"), "manifest_semantics": msem},
        "" if a10_ok else "uniform720 manifest copies not verified in extracted uroot",
    ))
    elf_ok = checks.get("A02", {}).get("status") == "PASS" and checks.get("A04", {}).get("status") == "PASS" \
        and checks.get("A05", {}).get("status") == "PASS"
    rows.append(row(
        "CR-3", "crash", "Interim crash cause 3: MSYS-mangled shader default path in ELF "
                         "(be81fbd2 'C:/Program Files/Git/app0/assets/shaders')",
        "CLOSED" if elf_ok else "OPEN",
        {"elf": facts.get("elf"), "elf_tokens": facts.get("elf_tokens"),
         "eboot_tokens": facts.get("eboot_tokens")},
        "" if elf_ok else "canonical clean-shader ELF/eboot not verified",
    ))
    rows.append(row(
        "CR-4", "console", "Physical PS4 console boot/crash verification of the final package",
        "CLOSED" if committed["console_evidence"] else "OPEN",
        {"console_evidence": committed["console_evidence"]},
        "" if committed["console_evidence"] else
        "no committed PASS verification artifact referencing the canonical artifact with console/hardware in path",
    ))

    rel1_ok = all(checks.get(cid, {}).get("status") == "PASS" for cid in ("A01", "A02", "A03", "A07", "A08", "A09"))
    rows.append(row(
        "REL-1", "release", "Canonical artifact truth (PKG/ELF/eboot bytes+hashes, build-info, "
                            "package-report, SHA256SUMS)",
        "CLOSED" if rel1_ok else "OPEN",
        {cid: checks.get(cid, {}).get("status") for cid in ("A01", "A02", "A03", "A07", "A08", "A09")},
        "" if rel1_ok else "one or more artifact truth checks failed",
    ))
    reload_ok = checks.get("A06", {}).get("status") == "PASS"
    rows.append(row(
        "REL-2", "release", "reproduce.sh build provenance: 40-hex repo_commit_at_build == canonical source commit",
        "CLOSED" if reload_ok else "OPEN",
        facts.get("reproduce", {}),
        "" if reload_ok else "reproduce.sh provenance line missing/unknown or wrong commit",
    ))
    rel3_ok = not committed["stale_evidence_files"] and bool(committed["canonical_evidence_files"])
    rows.append(row(
        "REL-3", "release", "Owner committed release evidence refreshed to canonical artifact "
                            "(no stale be81fbd2 / split 50899a05 PASS artifacts)",
        "CLOSED" if rel3_ok else "OPEN",
        {"stale_evidence_files": committed["stale_evidence_files"],
         "canonical_evidence_files": committed["canonical_evidence_files"]},
        "" if rel3_ok else "committed owner evidence still pins stale bad-ELF/split artifact or lacks canonical evidence",
    ))
    rows.append(row(
        "REL-4", "release", "Live fresh-download verification of the published canonical PKG link "
                            "(committed machine-readable PASS JSON referencing canonical PKG)",
        "CLOSED" if committed["live_evidence"] else "OPEN",
        {"live_evidence": committed["live_evidence"],
         "canonical_claim_files": committed["canonical_claim_files"]},
        "" if committed["live_evidence"] else
        "no committed PASS live/download verification JSON referencing the canonical PKG at audit time",
    ))
    rel5_ok = release["tag_present"] and release["owner_report_canonical"]
    rows.append(row(
        "REL-5", "release", "ps4-fake-pkg-v2.1 tag + owner p93 report/evidence on main refreshed to canonical artifact",
        "CLOSED" if rel5_ok else "OPEN",
        release,
        "" if rel5_ok else
        "release tag ps4-fake-pkg-v2.1 absent and/or reports/tasks/p93.md on origin/main does not cite the canonical artifact",
    ))

    vgap = checks.get("A11", {})
    gap_open = vgap.get("status") == "OPEN_GAP"
    rows.append(row(
        "GAP-1", "gap", "PS4 video decode hook unavailable (DG_VIDEO_ENABLE_OPENH264=OFF; null decode-hook factory)",
        "OPEN" if gap_open else "CLOSED",
        vgap.get("actual", {}),
        "non-crash console gap: boot/title does not hit the video decode hook path (agent-9 review); "
        "PS4 movie/cut-in playback not functional in this ELF" if gap_open else "",
    ))
    p16_gap = (not gaps["search_native_rules_present"]) or gaps["p16_search_collection_differs"]
    rows.append(row(
        "GAP-2", "gap", "p16 post-closure search rules absent from canonical source tree "
                        "(search_native_rules.{h,cpp}, U10 CanAdvanceChallenge fix)",
        "OPEN" if p16_gap else "CLOSED",
        gaps,
        "" if not p16_gap else "canonical source is missing p16 search-rule fix merged on agent-28/help-p16 @ b713d4ef",
    ))

    closed = [r["id"] for r in rows if r["status"] == "CLOSED"]
    open_rows = [r["id"] for r in rows if r["status"] != "CLOSED"]
    release_open = [rid for rid in open_rows if not rid.startswith("GAP-")]
    if artifact_verdict != "PASS":
        overall = "CANDIDATE_ARTIFACT_FAIL"
    elif release_open:
        overall = "CANDIDATE_VERIFIED_PENDING_RELEASE_CLOSURE"
    elif open_rows:
        overall = "RELEASE_CLOSED_WITH_DECLARED_GAPS"
    else:
        overall = "ALL_TRACKED_ROWS_CLOSED"
    summary = {
        "artifact_verdict": artifact_verdict,
        "closed": closed,
        "open": open_rows,
        "open_release_rows": release_open,
        "open_gap_rows": [rid for rid in open_rows if rid.startswith("GAP-")],
        "overall": overall,
    }
    return {
        "schema": SCHEMA_CLOSURE,
        "tool": TOOL_ID,
        "generated_utc": utcnow(),
        "candidate_audit_summary": candidate_audit.get("summary"),
        "pins": {k: pins[k] for k in ("pkg_sha256", "pkg_bytes", "elf_sha256", "elf_bytes",
                                      "eboot_sha256", "eboot_bytes", "source_commit")},
        "ref_tips": ref_tips,
        "rows": rows,
        "committed_evidence": committed,
        "source_gaps": gaps,
        "release": release,
        "summary": summary,
        "notes": [
            "GAP rows are declared product/release gaps, not artifact-integrity failures.",
            "Rows owned by other p93/p95 agents (p20 golden drift, parity_original, console gate table) "
            "are intentionally not scored here; consult P93-40/P93-33/P95 reports.",
        ],
    }


def render_closure_markdown(ledger):
    lines = []
    lines.append("# p93 agent-27 blocker evidence closure ledger")
    lines.append("")
    lines.append(f"- generated_utc: `{ledger['generated_utc']}`")
    s = ledger["summary"]
    lines.append(f"- artifact_verdict: `{s['artifact_verdict']}`")
    lines.append(f"- overall: `{s['overall']}`")
    lines.append(f"- closed: {', '.join(s['closed']) or '(none)'}")
    lines.append(f"- open: {', '.join(s['open']) or '(none)'}")
    lines.append("")
    lines.append("| Row | Area | Status | Blocker | Residual |")
    lines.append("|---|---|---|---|---|")
    for r in ledger["rows"]:
        residual = (r["residual"] or "").replace("|", "/")
        lines.append(f"| {r['id']} | {r['area']} | **{r['status']}** | {r['title']} | {residual} |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=("candidate", "closure"), required=True)
    parser.add_argument("--candidate-dir", help="candidate build output dir (candidate mode)")
    parser.add_argument("--uroot", help="extracted uroot dir (candidate mode, optional)")
    parser.add_argument("--candidate-audit", help="candidate audit JSON (closure mode)")
    parser.add_argument("--repo", help="git repo dir for committed evidence (closure mode)")
    parser.add_argument("--refs", default="origin/agent-51/p93,origin/main",
                        help="comma-separated refs for committed evidence (closure mode)")
    parser.add_argument("--source-ref", default=CANONICAL["source_commit"],
                        help="source tree ref/commit for gap checks (closure mode)")
    parser.add_argument("--out", required=True, help="output JSON path")
    parser.add_argument("--md-out", help="optional markdown ledger path (closure mode)")
    args = parser.parse_args(argv)

    if args.mode == "candidate":
        if not args.candidate_dir:
            parser.error("--candidate-dir required in candidate mode")
        result = audit_candidate(args.candidate_dir, uroot=args.uroot)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n", encoding="utf-8")
        print(json.dumps({"schema": result["schema"], "summary": result["summary"],
                          "out": str(out)}, indent=2))
        return 0 if result["summary"]["verdict"] == "PASS" else 1
    else:
        if not args.candidate_audit or not args.repo:
            parser.error("--candidate-audit and --repo required in closure mode")
        audit_doc = json.loads(Path(args.candidate_audit).read_text(encoding="utf-8", errors="replace"))
        refs = [r.strip() for r in args.refs.split(",") if r.strip()]
        ledger = build_closure(audit_doc, Path(args.repo), refs=refs, source_ref=args.source_ref)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(ledger, indent=2, sort_keys=False) + "\n", encoding="utf-8")
        if args.md_out:
            Path(args.md_out).write_text(render_closure_markdown(ledger), encoding="utf-8")
        print(json.dumps({"schema": ledger["schema"], "summary": ledger["summary"],
                          "out": str(out)}, indent=2))
        return 0 if ledger["summary"]["artifact_verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
