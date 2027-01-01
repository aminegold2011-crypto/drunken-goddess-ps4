#!/usr/bin/env python3
"""agent-4 (p93 helper): independent fail-closed verifier for the a19 successor
candidate PKG 961a4c82 (combined p16 + OpenH264=ON ELF 881542f9) against the
published canonical v2.1 payload (PKG c1d9a22a / ELF a1b86d9f).

Checks (stdlib only, deterministic, no timestamps):
  * artifact SHA256SUMS 17/17 and hard-coded pins for PKG/ELF/eboot/oelf/build-info/
    package-report/reproduce.sh;
  * package-report + build-info consistency and PkgTool validate/listentries logs;
  * candidate uroot 421/421 staged match (icon0/param.sfo vs keystone are the only
    staging/extract asymmetries, same as canonical), candidate vs canonical staging
    (423 entries) and extracted uroot (422 files): ONLY eboot.bin may differ;
  * payload pins: 3 boot pins, 3x uniform720 manifest 370f53cf (292,017 B), 7
    shaders, 85 movies 118,386,369 B with set hash 6137241d...;
  * ELF: clean host tokens, 1 NUL-wrapped /app0/assets/shaders, OpenH264 symbols
    present, same 6 DT_NEEDED libs, 4 PT_LOAD;
  * SELF/eboot embedded-ELF chain: 8 entries, digest-pair sizes, ex_info digest ==
    sha256(oelf), embedded oelf header, e1/e3/e5 == ELF/oelf slices, 4-byte param
    patch, OPENORBIS-HOMEBREW tail, ELF-vs-oelf diffs confined to header + patch +
    SELF conversion window, only one benign create-fself C:/ input path;
  * reproduce.sh provenance: single-file full mode + 40-hex repo_commit_at_build
    (FAIL-CLOSED: candidate 'unknown' is rejected);
  * optional PkgTool validate/listentries logs and p30 release-gate JSON results;
  * optional host boot-slice summaries/trace equality.

Exit code 0 only if every check passes; 1 otherwise (the candidate is expected to
exit 1 on reproduce.repo_commit_recorded until rebuilt from a real git checkout).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
import tempfile
from pathlib import Path

# ---- hard pins (published canonical v2.1 + a19 successor 961a4c82) ----------
CAND_PKG_SHA = "961a4c822037266951eb0a55c4e098f60b12cf0ae59056e44214eb7c55c4cbbb"
CAND_PKG_BYTES = 2785411072
CAND_ELF_SHA = "881542f990d92e116d967c2e5bacb7685650d7226cb15099ac53bf41280dc11d"
CAND_ELF_BYTES = 9092056
CAND_EBOOT_SHA = "18424a6ae4c02387e4dcac7ec5e8486aec6a426417641ec3412767ed307118dd"
CAND_EBOOT_BYTES = 7382464
CAND_OELF_SHA = "3806aac89cf18eab51f2e271b55339f5b1e2740d9d238225f2673eed569e3010"
CAND_OELF_BYTES = 9329976
CAND_BUILD_INFO_SHA = "07c4d3360e72584fb4dc00ff578c3d9f2ce71c38f4731518b884292616fb2026"
CAND_REPORT_SHA = "09a81fa7364c6f71c321fa8a33b9f98b2cc92e62a81b9669b8a819b04194c79d"
CAND_REPRODUCE_SHA = "6d9d7477c3ca31033fec83cc56ae85108e39dbce0b0a9b713f319ba1c2faee88"
CANON_PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
CANON_PKG_BYTES = 2784952320
CANON_ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
CANON_ELF_BYTES = 8561560
CANON_REPORT_SHA = "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"
CANON_REPRO_COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
CANON_UROOT_FILES = 422
CANON_UROOT_BYTES = 2762823233
CAND_UROOT_FILES = 422
CAND_UROOT_BYTES = 2763301457

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (
        119926, "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"),
    "analysis/gameplay/extracted/event_scripts/title.json": (
        8457, "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"),
    "analysis/video/video_inventory.json": (
        491557, "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
}
MANIFEST_PATHS = (
    "assets/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
)
MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_BYTES = 292017
SHADERS = [
    "assets/shaders/clear.frag.sb",
    "assets/shaders/dg_2d.frag.sb",
    "assets/shaders/dg_2d.vert.sb",
    "assets/shaders/dg_scene3d.frag.sb",
    "assets/shaders/dg_scene3d.vert.sb",
    "assets/shaders/tri_static.frag.sb",
    "assets/shaders/tri_static.vert.sb",
]
MOVIES_COUNT = 85
MOVIES_BYTES = 118386369
MOVIES_SET_SHA = "6137241d92667f961d3fb75d5c8ee1b9d7e36dd58dde1f80ce3b231008372ed6"
NEEDED = [
    "libkernel.so", "libScePad.so", "libSceAudioOut.so",
    "libSceUserService.so", "libSceGnmDriver.so", "libSceVideoOut.so",
]
HOST_TOKENS = [b"C:/", b"C:\\", b"Program Files", b"/Git/", b"/Users/", b"dgps4-a",
               b"\\app0\\assets\\shaders"]
CAND_ELF_SYMBOLS = {
    "WelsCreateDecoder": 2,
    "WelsDestroyDecoder": 1,
    "ISVCDecoder": 1,
    "ps4-openh264-software-decode": 1,
}
CAND_EBOOT_ENTRIES = [
    (0x110004, 0x7a0, 13632, 13632),
    (0x2804, 0x3ce0, 0x6a8000, 0x6a8000),
    (0x310004, 0x6abce0, 288, 288),
    (0x102804, 0x6abe00, 147456, 147456),
    (0x510004, 0x6cfe00, 32, 32),
    (0x202804, 0x6cfe20, 1112, 1112),
    (0x710004, 0x6d0280, 480, 480),
    (0x802804, 0x6d0460, 237920, 237920),
]
CAND_BENIGN_INPUT_PATH = b"C:/dgps4-a45/work/p93_a19_oh264_pkg/out/drunken_goddess.elf\x00"
# ELF-vs-oelf diffs outside the 0x238-byte header + 4-byte param patch window
OELF_CONVERSION_WINDOW = (0x8AB5E8, 0x8AB5F9)
BOOTSLICE_TRACE_HASH = "f476557f2ade1144"
BOOTSLICE_TICKS = 2482
BOOTSLICE_TRACE_FILE_SHA = "1e64558cd25f5af6f90db85abdf7d3ffce87bbeb86bb0389eb79fe8e33e70ffb"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            c = f.read(8 * 1024 * 1024)
            if not c:
                break
            h.update(c)
    return h.hexdigest()


def walk_tree(root: Path) -> dict:
    out = {}
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            full = Path(dp) / f
            rel = full.relative_to(root).as_posix()
            b = full.read_bytes()
            out[rel] = (len(b), sha256_bytes(b))
    return out


def parse_sha256sums_text(text: str) -> dict:
    entries, bad = {}, []
    for line in text.splitlines():
        m = re.match(r"^([0-9a-f]{64}) \*(.+)$", line.strip())
        if m:
            entries[m.group(2)] = m.group(1)
        elif line.strip():
            bad.append(line.strip())
    return {"entries": entries, "bad_lines": bad}


def extract_repro_field(text: str, key: str):
    # header lines pack several key=value pairs per line, e.g.
    # "# mode=full dry_run=0" and "# split_release=0 split_chunk_bytes=1992294400"
    for line in text.splitlines():
        if not line.startswith("#"):
            continue
        m = re.search(r"(?:^#\s*|\s)" + re.escape(key) + r"=(\S+)", line)
        if m:
            return m.group(1).strip()
    return None


def extract_repo_commit(text: str):
    val = extract_repro_field(text, "repo_commit_at_build")
    if val is None:
        return None
    m = re.fullmatch(r"'([0-9a-f]{40})'", val)
    return m.group(1) if m else None


def parse_build_info(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def parse_staging(rep: dict) -> dict:
    m = {}
    for key in ("extras", "assets", "files"):
        for e in rep["staging"].get(key, []):
            p = e.get("path") or e.get("stage_path") or e.get("rel")
            m[p] = (e.get("bytes"), e.get("sha256"))
    return m


def parse_elf_header(b: bytes) -> dict:
    e_type, e_machine = struct.unpack_from("<HH", b, 16)
    e_entry = struct.unpack_from("<Q", b, 24)[0]
    e_phoff = struct.unpack_from("<Q", b, 32)[0]
    e_shoff = struct.unpack_from("<Q", b, 40)[0]
    e_phentsize = struct.unpack_from("<H", b, 54)[0]
    e_phnum = struct.unpack_from("<H", b, 56)[0]
    e_shnum = struct.unpack_from("<H", b, 60)[0]
    return {"e_type": e_type, "e_machine": e_machine, "e_entry": e_entry,
            "e_phoff": e_phoff, "e_shoff": e_shoff, "e_phentsize": e_phentsize,
            "e_phnum": e_phnum, "e_shnum": e_shnum}


def elf_needed(b: bytes, hdr: dict):
    e_shentsize = struct.unpack_from("<H", b, 58)[0]
    e_shstrndx = struct.unpack_from("<H", b, 62)[0]
    shdrs = [struct.unpack_from("<IIQQQQIIQQ", b, hdr["e_shoff"] + i * e_shentsize)
             for i in range(hdr["e_shnum"])]
    shstr = b[shdrs[e_shstrndx][4]:shdrs[e_shstrndx][4] + shdrs[e_shstrndx][5]]

    def nm(off):
        end = shstr.find(b"\0", off)
        return shstr[off:end].decode("latin1")

    dyn = next(sh for sh in shdrs if nm(sh[0]) == ".dynamic")
    dynstr_sh = next(sh for sh in shdrs if nm(sh[0]) == ".dynstr")
    dynstr = b[dynstr_sh[4]:dynstr_sh[4] + dynstr_sh[5]]
    needed = []
    for off in range(dyn[4], dyn[4] + dyn[5], 16):
        tag, val = struct.unpack_from("<QQ", b, off)
        if tag == 0:
            break
        if tag == 1:
            needed.append(dynstr[val:].split(b"\0", 1)[0].decode("latin1"))
    return needed


def elf_loads(b: bytes, hdr: dict):
    phdrs = [struct.unpack_from("<IIQQQQQQ", b, hdr["e_phoff"] + i * hdr["e_phentsize"])
             for i in range(hdr["e_phnum"])]
    return [p for p in phdrs if p[0] == 1]


class Verifier:
    def __init__(self):
        self.checks = []

    def check(self, name: str, ok: bool, detail=None):
        self.checks.append({"name": name, "ok": bool(ok), "detail": detail})

    def result(self):
        passed = sum(1 for c in self.checks if c["ok"])
        failed = [c for c in self.checks if not c["ok"]]
        return {
            "verifier": "tools/ps4/p93/agent4/verify_successor_961a4c82_agent4.py",
            "verdict": "PASS" if not failed else "BLOCKED",
            "checks_total": len(self.checks),
            "passed": passed,
            "failed": len(failed),
            "failures": failed,
            "checks": self.checks,
        }


def verify(args) -> dict:
    C = Verifier()
    facts = {}
    cand_dir = Path(args.cand_dir)
    cand_uroot = Path(args.cand_uroot)
    canon_dir = Path(args.canon_dir)
    canon_uroot = Path(args.canon_uroot)

    # ---------------- 1. artifact hashes + pins ----------------------------
    sums_text = (cand_dir / "SHA256SUMS.txt").read_text(encoding="utf-8")
    parsed = parse_sha256sums_text(sums_text)
    sums_ok, sums_fail = 0, []
    for name, exp in parsed["entries"].items():
        p = cand_dir / name
        if not p.is_file():
            sums_fail.append({"name": name, "reason": "missing"})
            continue
        got = sha256_file(p)
        if got == exp:
            sums_ok += 1
        else:
            sums_fail.append({"name": name, "expect": exp, "observed": got})
    C.check("artifacts.sha256sums_17_of_17",
            len(parsed["entries"]) == 17 and not parsed["bad_lines"] and sums_ok == 17 and not sums_fail,
            {"entries": len(parsed["entries"]), "ok": sums_ok, "fail": sums_fail,
             "bad_lines": parsed["bad_lines"], "sha256sums_file_sha": sha256_file(cand_dir / "SHA256SUMS.txt")})

    pins = {
        "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg": (CAND_PKG_BYTES, CAND_PKG_SHA),
        "drunken_goddess.elf": (CAND_ELF_BYTES, CAND_ELF_SHA),
        "drunken_goddess.eboot.bin": (CAND_EBOOT_BYTES, CAND_EBOOT_SHA),
        "drunken_goddess.oelf": (CAND_OELF_BYTES, CAND_OELF_SHA),
        "build-info.txt": (2944, CAND_BUILD_INFO_SHA),
        "package-report.json": (285060, CAND_REPORT_SHA),
        "reproduce.sh": (114456, CAND_REPRODUCE_SHA),
    }
    pin_fail = []
    pin_facts = {}
    for name, (bsz, bsha) in pins.items():
        p = cand_dir / name
        got_b, got_s = p.stat().st_size, sha256_file(p)
        pin_facts[name] = {"bytes": got_b, "sha256": got_s}
        if (got_b, got_s) != (bsz, bsha):
            pin_fail.append(name)
    facts["candidate_pins"] = pin_facts
    C.check("artifacts.candidate_pins", not pin_fail, {"mismatch": pin_fail})

    canon_pins = {
        "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg": (CANON_PKG_BYTES, CANON_PKG_SHA),
        "drunken_goddess.elf": (CANON_ELF_BYTES, CANON_ELF_SHA),
        "package-report.json": (272190, CANON_REPORT_SHA),
    }
    cpf = []
    for name, (bsz, bsha) in canon_pins.items():
        p = canon_dir / name
        if not p.is_file() or (p.stat().st_size, sha256_file(p)) != (bsz, bsha):
            cpf.append(name)
    C.check("artifacts.canonical_pins", not cpf, {"mismatch": cpf})

    # ---------------- 2. package-report + build-info -----------------------
    cand_rep = json.loads((cand_dir / "package-report.json").read_text(encoding="utf-8"))
    canon_rep = json.loads((canon_dir / "package-report.json").read_text(encoding="utf-8"))
    report_ok = (
        cand_rep.get("status") == "ok" and cand_rep.get("mode") == "full"
        and cand_rep.get("dry_run") is False
        and cand_rep["package"]["bytes"] == CAND_PKG_BYTES
        and cand_rep["package"]["sha256"] == CAND_PKG_SHA
        and cand_rep["package"]["magic"] == "7f434e54"
        and cand_rep["app"]["elf"]["sha256"] == CAND_ELF_SHA
        and cand_rep["app"]["elf"]["bytes"] == CAND_ELF_BYTES
        and cand_rep["app"]["eboot"]["sha256"] == CAND_EBOOT_SHA
        and cand_rep["app"]["eboot"]["bytes"] == CAND_EBOOT_BYTES
        and cand_rep["app"].get("fself") == "created-from-elf"
        # app.oelf is null in both canonical and candidate package-report (oelf is
        # only recorded in build-info + the out dir); assert that shape explicitly.
        and cand_rep["app"].get("oelf") is None and canon_rep["app"].get("oelf") is None
    )
    C.check("report.candidate_self_consistent", report_ok, {
        "status": cand_rep.get("status"), "mode": cand_rep.get("mode"),
        "dry_run": cand_rep.get("dry_run"),
        "pkg": {k: cand_rep["package"].get(k) for k in ("bytes", "sha256", "magic")},
        "elf": {k: cand_rep["app"]["elf"].get(k) for k in ("bytes", "sha256")},
        "eboot": {k: cand_rep["app"]["eboot"].get(k) for k in ("bytes", "sha256")},
        "app_oelf_in_package_report": cand_rep["app"].get("oelf"),
        "app_oelf_in_canonical_package_report": canon_rep["app"].get("oelf"),
    })

    cand_bi = parse_build_info((cand_dir / "build-info.txt").read_text(encoding="utf-8"))
    bi_expect = {
        "elf_bytes": str(CAND_ELF_BYTES), "elf_sha256": CAND_ELF_SHA,
        "eboot_bytes": str(CAND_EBOOT_BYTES), "eboot_sha256": CAND_EBOOT_SHA,
        "oelf_bytes": str(CAND_OELF_BYTES), "oelf_sha256": CAND_OELF_SHA,
        "pkg_bytes": str(CAND_PKG_BYTES), "pkg_sha256": CAND_PKG_SHA,
        "pkg_magic": "7f434e54", "pkg_validate_ok_checks": "28",
        "pkg_validate_fail_checks": "0", "pkg_listentries_entries": "14",
        "pkg_extract_checked_files": "421", "pkg_extract_matched_files": "421",
        "prepared_movies_manifest_sha256": MANIFEST_SHA,
        "extra_file_count": "321", "shader_file_count": "7",
        "bundle_build_id": "game-bundle-v2", "bundle_packs": "10",
        "bundle_entries": "2681", "bundle_loose_entries": "85",
        "bundle_pack_bytes": "2444803422", "bundle_loose_bytes": "118386369",
        "bundle_total_bytes": "2563189791", "bundle_manifest_sha256":
            "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953",
        "report_status": "ok", "package_mode": "full", "split_release": "0",
    }
    bi_mismatch = {k: {"expect": v, "got": cand_bi.get(k)} for k, v in bi_expect.items() if cand_bi.get(k) != v}
    # pkg_report_sha256 holds the PKG sha in both canonical and candidate (known key misnomer)
    bi_note = {"pkg_report_sha256_field": cand_bi.get("pkg_report_sha256"),
               "equals_pkg_sha": cand_bi.get("pkg_report_sha256") == CAND_PKG_SHA}
    C.check("build_info.consistency", not bi_mismatch, {"mismatch": bi_mismatch,
            "keys": len(cand_bi), "note": bi_note})

    val_ok, val_detail = True, {}
    for lbl, path in [("cand_recorded", cand_dir / "full-package.pkg-build.txt"),
                      ("cand_local", args.cand_validate_log),
                      ("canon_local", args.canon_validate_log)]:
        if not path:
            continue
        t = Path(path).read_text(encoding="utf-8", errors="replace")
        ok_n, fail_n = t.count("[OK]"), t.count("[FAIL]")
        val_detail[lbl] = {"ok": ok_n, "fail": fail_n}
        if ok_n != 28 or fail_n != 0:
            val_ok = False
    for lbl, path in [("cand_recorded", cand_dir / "pkg-listentries.txt"),
                      ("cand_local", args.cand_listentries_log),
                      ("canon_local", args.canon_listentries_log)]:
        if not path:
            continue
        lines = [l for l in Path(path).read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
        val_detail[lbl + "_entries"] = len(lines) - 1
        if len(lines) - 1 != 14:
            val_ok = False
    C.check("pkgtool.validate_28_0_listentries_14", val_ok, val_detail)

    # ---------------- 3. staging + extracted payload -----------------------
    cand_uroot_map = walk_tree(cand_uroot)
    canon_uroot_map = walk_tree(canon_uroot)
    cand_stage = parse_staging(cand_rep)
    canon_stage = parse_staging(canon_rep)
    facts["uroot_counts"] = {
        "candidate": {"files": len(cand_uroot_map), "bytes": sum(v[0] for v in cand_uroot_map.values())},
        "canonical": {"files": len(canon_uroot_map), "bytes": sum(v[0] for v in canon_uroot_map.values())},
    }
    C.check("payload.uroot_counts",
            len(cand_uroot_map) == CAND_UROOT_FILES
            and sum(v[0] for v in cand_uroot_map.values()) == CAND_UROOT_BYTES
            and len(canon_uroot_map) == CANON_UROOT_FILES
            and sum(v[0] for v in canon_uroot_map.values()) == CANON_UROOT_BYTES,
            facts["uroot_counts"])

    def stage_vs_uroot(stage, uroot, label):
        direct = set(stage) & set(uroot)
        bad = sorted(p for p in direct if tuple(stage[p]) != tuple(uroot[p]))
        only_s = sorted(set(stage) - set(uroot))
        only_u = sorted(set(uroot) - set(stage))
        return {"label": label, "staged": len(stage), "direct": len(direct), "mismatch": bad,
                "only_staged": only_s, "only_extracted": only_u}

    sv_cand = stage_vs_uroot(cand_stage, cand_uroot_map, "candidate")
    sv_canon = stage_vs_uroot(canon_stage, canon_uroot_map, "canonical")
    facts["staging_vs_uroot"] = {"candidate": sv_cand, "canonical": sv_canon}
    C.check("payload.candidate_staging_vs_uroot",
            len(cand_stage) == 423 and sv_cand["direct"] == 421 and not sv_cand["mismatch"]
            and sv_cand["only_staged"] == ["sce_sys/icon0.png", "sce_sys/param.sfo"]
            and sv_cand["only_extracted"] == ["sce_sys/keystone"], sv_cand)
    C.check("payload.canonical_staging_vs_uroot",
            len(canon_stage) == 423 and sv_canon["direct"] == 421 and not sv_canon["mismatch"]
            and sv_canon["only_staged"] == ["sce_sys/icon0.png", "sce_sys/param.sfo"]
            and sv_canon["only_extracted"] == ["sce_sys/keystone"], sv_canon)

    only_c, only_k = sorted(set(canon_stage) - set(cand_stage)), sorted(set(cand_stage) - set(canon_stage))
    diff_stage = sorted(p for p in set(canon_stage) & set(cand_stage) if tuple(canon_stage[p]) != tuple(cand_stage[p]))
    stage_diff = {p: {"canonical": canon_stage[p], "candidate": cand_stage[p]} for p in diff_stage}
    facts["staging_compare"] = {"canonical_entries": len(canon_stage), "candidate_entries": len(cand_stage),
                                "only_canonical": only_c, "only_candidate": only_k, "diff": stage_diff}
    C.check("payload.staging_only_eboot_differs",
            len(canon_stage) == 423 and len(cand_stage) == 423 and not only_c and not only_k
            and diff_stage == ["eboot.bin"]
            and tuple(stage_diff["eboot.bin"]["canonical"]) == (6904240, "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70")
            and tuple(stage_diff["eboot.bin"]["candidate"]) == (CAND_EBOOT_BYTES, CAND_EBOOT_SHA),
            facts["staging_compare"])

    u_only_c, u_only_k = sorted(set(canon_uroot_map) - set(cand_uroot_map)), sorted(set(cand_uroot_map) - set(canon_uroot_map))
    u_diff = sorted(p for p in set(canon_uroot_map) & set(cand_uroot_map)
                    if tuple(canon_uroot_map[p]) != tuple(cand_uroot_map[p]))
    uroot_diff = {p: {"canonical": canon_uroot_map[p], "candidate": cand_uroot_map[p]} for p in u_diff}
    facts["uroot_compare"] = {"only_canonical": u_only_c, "only_candidate": u_only_k, "diff": uroot_diff}
    C.check("payload.uroot_only_eboot_differs",
            not u_only_c and not u_only_k and u_diff == ["eboot.bin"]
            and tuple(uroot_diff["eboot.bin"]["canonical"]) == (6904240, "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70")
            and tuple(uroot_diff["eboot.bin"]["candidate"]) == (CAND_EBOOT_BYTES, CAND_EBOOT_SHA),
            facts["uroot_compare"])

    boot_ok = all(tuple(cand_uroot_map.get(p, (None, None))) == pin for p, pin in BOOT_PINS.items())
    C.check("payload.boot_pins_3", boot_ok,
            {p: cand_uroot_map.get(p) for p in BOOT_PINS})

    man = {p: cand_uroot_map.get(p) for p in MANIFEST_PATHS}
    C.check("payload.uniform720_manifest_x3_370f53cf",
            all(v == (MANIFEST_BYTES, MANIFEST_SHA) for v in man.values()), man)

    shader_map = {p: cand_uroot_map.get(p) for p in SHADERS}
    extra_shaders = sorted(p for p in cand_uroot_map if p.startswith("assets/shaders/") and p not in SHADERS)
    C.check("payload.shaders_7",
            all(v is not None for v in shader_map.values()) and not extra_shaders,
            {"shaders": shader_map, "unexpected": extra_shaders})

    movies = {p: v for p, v in cand_uroot_map.items() if p.startswith("movies/movie_") and p.endswith(".mp4")}
    movies_set = sha256_bytes("".join(f"{p}:{v[1]}\n" for p, v in sorted(movies.items())).encode())
    canon_movies = {p: v for p, v in canon_uroot_map.items() if p.startswith("movies/movie_") and p.endswith(".mp4")}
    canon_set = sha256_bytes("".join(f"{p}:{v[1]}\n" for p, v in sorted(canon_movies.items())).encode())
    C.check("payload.movies_85_118386369",
            len(movies) == MOVIES_COUNT and sum(v[0] for v in movies.values()) == MOVIES_BYTES
            and movies_set == MOVIES_SET_SHA and canon_set == MOVIES_SET_SHA and movies == canon_movies,
            {"count": len(movies), "bytes": sum(v[0] for v in movies.values()),
             "set_sha256": movies_set, "canonical_set_sha256": canon_set})

    # ---------------- 4. ELF audit -----------------------------------------
    celf = (cand_dir / "drunken_goddess.elf").read_bytes()
    kelf = (canon_dir / "drunken_goddess.elf").read_bytes()
    hdr_c = parse_elf_header(celf)
    hdr_k = parse_elf_header(kelf)
    loads_c = elf_loads(celf, hdr_c)
    needed_c = elf_needed(celf, hdr_c)
    needed_k = elf_needed(kelf, hdr_k)
    facts["elf_header"] = {"candidate": hdr_c, "canonical": hdr_k,
                           "loads": [(hex(p[2]), p[5], hex(p[2] + p[5])) for p in loads_c],
                           "needed_candidate": needed_c, "needed_canonical": needed_k}
    C.check("elf.header_and_needed",
            hdr_c["e_type"] == 3 and hdr_c["e_machine"] == 62 and hdr_c["e_entry"] == 0xb9b98
            and hdr_c["e_phnum"] == 9 and len(loads_c) == 4
            and needed_c == NEEDED and needed_k == NEEDED
            and hdr_k["e_entry"] == 0xb9b98, facts["elf_header"])

    def token_map(b):
        tm = {t.decode("latin1"): b.count(t) for t in HOST_TOKENS}
        tm["/app0/assets/shaders(raw)"] = b.count(b"/app0/assets/shaders")
        tm["NUL-wrapped /app0/assets/shaders"] = b.count(b"\x00/app0/assets/shaders\x00")
        return tm

    tok_c, tok_k = token_map(celf), token_map(kelf)
    facts["elf_tokens"] = {"candidate": tok_c, "canonical": tok_k}
    clean_c = (all(tok_c[t.decode("latin1")] == 0 for t in HOST_TOKENS)
               and tok_c["NUL-wrapped /app0/assets/shaders"] == 1)
    clean_k = (all(tok_k[t.decode("latin1")] == 0 for t in HOST_TOKENS)
               and tok_k["NUL-wrapped /app0/assets/shaders"] == 1)
    C.check("elf.clean_tokens", clean_c and clean_k,
            {"candidate_clean": clean_c, "canonical_clean": clean_k})

    sym_c = {s: celf.count(s.encode()) for s in CAND_ELF_SYMBOLS}
    sym_k = {s: kelf.count(s.encode()) for s in CAND_ELF_SYMBOLS}
    facts["openh264_symbols"] = {"candidate": sym_c, "canonical": sym_k}
    C.check("elf.openh264_symbols_present",
            sym_c == CAND_ELF_SYMBOLS and sym_k["WelsCreateDecoder"] == 0 and sym_k["ISVCDecoder"] == 0
            and celf.count(b"OpenH264 v2.6.0 software decode hook") == 1
            and kelf.count(b"OpenH264 v2.6.0 software decode hook") == 1,
            facts["openh264_symbols"])

    # ---------------- 5. SELF / eboot chain --------------------------------
    eb = (cand_dir / "drunken_goddess.eboot.bin").read_bytes()
    oelf = (cand_dir / "drunken_goddess.oelf").read_bytes()
    version, mode, endian, attribs = eb[4], eb[5], eb[6], eb[7]
    key_type, header_size, meta_size, file_size, num_entries, flags = struct.unpack_from("<I2HQ2H", eb, 8)
    entries = [struct.unpack_from("<4Q", eb, 32 + 32 * i) for i in range(num_entries)]
    self_hdr = {"magic": eb[:4].hex(), "version": version, "mode": mode, "endian": endian,
                "attribs": hex(attribs), "key_type": hex(key_type), "header_size": hex(header_size),
                "meta_size": hex(meta_size), "file_size": file_size, "num_entries": num_entries,
                "flags": hex(flags), "expected_entries": [list(e) for e in CAND_EBOOT_ENTRIES],
                "entries": [list(e) for e in entries]}
    facts["self_header"] = self_hdr
    C.check("self.header_and_entries",
            eb[:4] == bytes.fromhex("4f153d1d")
            and (version, mode, endian, attribs) == (0, 1, 1, 0x12)
            and key_type == 0x101 and header_size == 0x3d0 and meta_size == 0x3d0
            and file_size == CAND_EBOOT_BYTES == len(eb)
            and num_entries == 8 and flags == 0x22
            and entries == CAND_EBOOT_ENTRIES, self_hdr)

    pair_ok = True
    for di in range(4):
        data_sz = entries[2 * di + 1][2]
        nblocks = (data_sz + 0x3FFF) // 0x4000
        if entries[2 * di][2] != nblocks * 32:
            pair_ok = False
    paid, ptype, appv, fwv, digest = struct.unpack_from("<4Q32s", eb, 0x360)
    oelf_sha = sha256_bytes(oelf)
    exinfo = {"paid": hex(paid), "ptype": ptype, "app_version": appv, "fw_version": fwv,
              "digest": digest.hex(), "oelf_sha256": oelf_sha}
    facts["self_exinfo"] = exinfo
    C.check("self.digest_pairs_and_exinfo",
            pair_ok and paid == 0x3800000000000011 and ptype == 1 and appv == 0 and fwv == 0
            and digest.hex() == oelf_sha == CAND_OELF_SHA and eb[0x3a0:0x3a2] == bytes([3, 0]),
            {"pairs_ok": pair_ok, **exinfo})

    hdr_len = hdr_c["e_phoff"] + hdr_c["e_phnum"] * hdr_c["e_phentsize"]
    C.check("self.embedded_oelf_header",
            hdr_len == 568 and eb[0x120:0x120 + hdr_len] == oelf[:hdr_len], {"hdr_len": hdr_len})

    e1 = eb[entries[1][1]:entries[1][1] + entries[1][2]]
    e3 = eb[entries[3][1]:entries[3][1] + entries[3][2]]
    e5 = eb[entries[5][1]:entries[5][1] + entries[5][2]]
    e7 = eb[entries[7][1]:entries[7][1] + entries[7][2]]
    concat = e1 + e3 + e5
    seg = {
        "e1_eq_elf_4000_6ac000": e1 == celf[0x4000:0x6ac000],
        "e3_eq_elf_6ac000_6d0000": e3 == celf[0x6ac000:0x6d0000] == oelf[0x6ac000:0x6d0000],
        "e5_eq_oelf_6d0000_6d0458": e5 == oelf[0x6d0000:0x6d0458],
        "concat_eq_oelf_4000_6d0458": concat == oelf[0x4000:0x6d0458],
        "all_pt_load_covered": len(loads_c) == 4 and all(p[2] >= 0x4000 and p[2] + p[5] <= 0x6d0458 for p in loads_c),
        "e7_eq_oelf_tail": e7 == oelf[len(celf):],
        "oelf_tail_len_237920": len(oelf) - len(celf) == 237920,
        "tail_magic_OPENORBIS": oelf[len(celf):len(celf) + 19] == b"OPENORBIS-HOMEBREW\x00",
    }
    C.check("self.embedded_segments_cover_pt_loads", all(seg.values()), seg)

    e5e = celf[0x6d0000:0x6d0458]
    e5d = [i for i in range(len(e5)) if e5[i] != e5e[i]]
    C.check("self.param_patch_4bytes",
            e5d == [0x10, 0x11, 0x12, 0x13]
            and e5e[0x10:0x14] == bytes([0x01, 0x81, 0x50, 0x04])
            and e5[0x10:0x14] == bytes([0x51, 0x00, 0x00, 0x01]),
            {"diff_offsets": [hex(x) for x in e5d], "elf": e5e[0x10:0x14].hex(), "oelf": e5[0x10:0x14].hex()})

    diffs = [i for i in range(len(celf)) if celf[i] != oelf[i]]
    bad_diffs = [i for i in diffs
                 if not (i < 0x238 or 0x6d0010 <= i <= 0x6d0013
                         or OELF_CONVERSION_WINDOW[0] <= i <= OELF_CONVERSION_WINDOW[1])]
    C.check("self.oelf_is_create_fself_of_elf", not bad_diffs,
            {"diff_count": len(diffs), "unexpected": [hex(x) for x in bad_diffs[:20]]})

    eb_tokens = {t.decode("latin1"): eb.count(t) for t in
                 [b"C:/", b"Program Files", b"/c/", b"\\Users\\", b"/app0/assets/shaders"]}
    nd = b"/app0/assets/shaders"
    sidx = eb.find(nd)
    ben_ok = (eb.count(b"C:/") == 1 and eb.count(CAND_BENIGN_INPUT_PATH) == 1
              and eb.count(b"Program Files") == 0 and eb.count(b"/c/") == 0
              and eb.count(b"\\Users\\") == 0)
    sh_ok = (sidx >= 0 and eb[sidx - 1] == 0 and eb[sidx + len(nd)] == 0
             and eb.count(nd) == 1 and eb.count(b"DG_PS4_SHADER_DIR") == 1)
    facts["eboot_tokens"] = {**eb_tokens, "shader_token_offset": hex(sidx) if sidx >= 0 else None,
                             "benign_input_path": True}
    C.check("eboot.benign_input_path_and_clean_shader_default",
            ben_ok and sh_ok, {"benign_ok": ben_ok, "shader_ok": sh_ok, **facts["eboot_tokens"]})

    # ---------------- 6. reproduce.sh provenance + optional p30 gate -------
    cand_repro = (cand_dir / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    canon_repro = (canon_dir / "reproduce.sh").read_text(encoding="utf-8", errors="replace")
    cand_commit = extract_repo_commit(cand_repro)
    canon_commit = extract_repo_commit(canon_repro)
    cand_raw = extract_repro_field(cand_repro, "repo_commit_at_build")
    repro_shape = (
        cand_repro.startswith("#!") and "write_reproduce.py" in cand_repro
        and extract_repro_field(cand_repro, "mode") == "full"
        and extract_repro_field(cand_repro, "dry_run") == "0"
        and extract_repro_field(cand_repro, "split_release") == "0"
    )
    C.check("reproduce.single_file_full_mode", repro_shape,
            {"mode": extract_repro_field(cand_repro, "mode"),
             "dry_run": extract_repro_field(cand_repro, "dry_run"),
             "split_release": extract_repro_field(cand_repro, "split_release")})
    C.check("reproduce.repo_commit_recorded", cand_commit is not None,
            {"raw_value": cand_raw, "parsed_commit": cand_commit,
             "required": "40-hex repo_commit_at_build (verify_p30_release.py single-file gate)",
             "canonical_value": canon_commit})
    C.check("reproduce.canonical_commit_pin", canon_commit == CANON_REPRO_COMMIT,
            {"raw_value": extract_repro_field(canon_repro, "repo_commit_at_build"),
             "expected": CANON_REPRO_COMMIT})

    if args.p30_cand_json and args.p30_canon_json:
        pc = json.loads(Path(args.p30_cand_json).read_text(encoding="utf-8"))
        pk = json.loads(Path(args.p30_canon_json).read_text(encoding="utf-8"))
        pc_fail = [c["name"] for c in pc.get("checks", []) if not c.get("ok", True)]
        pk_fail = [c["name"] for c in pk.get("checks", []) if not c.get("ok", True)]
        facts["p30_release_gate"] = {
            "canonical": {"ok": pk.get("ok"), "checks": len(pk.get("checks", [])), "failed": pk_fail},
            "candidate": {"ok": pc.get("ok"), "checks": len(pc.get("checks", [])), "failed": pc_fail},
        }
        C.check("release_gate.canonical_single_file_pass",
                pk.get("ok") is True and len(pk.get("checks", [])) == 160 and not pk_fail,
                facts["p30_release_gate"]["canonical"])
        C.check("release_gate.candidate_single_file_exactly_one_reproduce_failure",
                pc.get("ok") is False and len(pc.get("checks", [])) == 160
                and pc_fail == ["reproduce.repo_commit_recorded"],
                facts["p30_release_gate"]["candidate"])

    # ---------------- 7. optional boot-slice summaries ---------------------
    if args.bootslice_cand_dir and args.bootslice_canon_dir:
        bs = {}
        for lbl, d in [("candidate", Path(args.bootslice_cand_dir)), ("canonical", Path(args.bootslice_canon_dir))]:
            s = json.loads((d / "summary.json").read_text(encoding="utf-8"))
            tr = s.get("trace") or {}
            tr_sha = sha256_file(d / "trace.txt") if (d / "trace.txt").is_file() else None
            bs[lbl] = {"ok": s.get("ok"), "reached_title": s.get("reached_title"),
                       "ticks": s.get("ticks"), "final_phase": s.get("final_phase"),
                       "error": s.get("error"), "trace_hash": tr.get("hash"),
                       "trace_lines": tr.get("lines"), "trace_file_sha256": tr_sha}
        facts["bootslice"] = bs
        ok_all = all(
            v["ok"] is True and v["reached_title"] is True and v["ticks"] == BOOTSLICE_TICKS
            and v["final_phase"] == "title" and (v["error"] in ("", None))
            and v["trace_hash"] == BOOTSLICE_TRACE_HASH and v["trace_file_sha256"] == BOOTSLICE_TRACE_FILE_SHA
            for v in bs.values()
        )
        C.check("bootslice.candidate_and_canonical_title_identical", ok_all, bs)

    out = C.result()
    out["facts"] = facts
    return out


def selftest() -> int:
    passed = 0
    total = 0

    def t(name, cond):
        nonlocal passed, total
        total += 1
        if cond:
            passed += 1
        else:
            print("SELFTEST FAIL:", name)

    good = "a" * 64
    p = parse_sha256sums_text(f"{good} *file.bin\n{'f' * 64} *two.bin\n\n")
    t("parse_sums_count", len(p["entries"]) == 2 and p["entries"]["two.bin"] == "f" * 64 and not p["bad_lines"])
    p2 = parse_sha256sums_text("not a sums line\n")
    t("parse_sums_badline", not p2["entries"] and len(p2["bad_lines"]) == 1)
    t("commit_unknown_rejected", extract_repo_commit("#!/bin/bash\n# repo_commit_at_build='unknown'\n") is None)
    t("commit_40hex_accepted", extract_repo_commit(f"# repo_commit_at_build='{CANON_REPRO_COMMIT}'\n") == CANON_REPRO_COMMIT)
    t("commit_short_rejected", extract_repo_commit("# repo_commit_at_build='5ad3c14a'\n") is None)
    t("fields_parse", extract_repro_field("# mode=full\n# split_release=0\n", "mode") == "full")
    # walk_tree determinism
    with tempfile.TemporaryDirectory() as td:
        q = Path(td) / "sub"
        q.mkdir()
        (q / "x.txt").write_bytes(b"x")
        m = walk_tree(Path(td))
        t("walk_tree_hash", list(m) == ["sub/x.txt"] and m["sub/x.txt"] == (1, sha256_bytes(b"x")))
    print(json.dumps({"selftest": "PASS" if passed == total else "FAIL", "passed": passed, "total": total}))
    return 0 if passed == total else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--cand-dir")
    ap.add_argument("--cand-uroot")
    ap.add_argument("--canon-dir")
    ap.add_argument("--canon-uroot")
    ap.add_argument("--cand-validate-log")
    ap.add_argument("--cand-listentries-log")
    ap.add_argument("--canon-validate-log")
    ap.add_argument("--canon-listentries-log")
    ap.add_argument("--bootslice-cand-dir")
    ap.add_argument("--bootslice-canon-dir")
    ap.add_argument("--p30-cand-json")
    ap.add_argument("--p30-canon-json")
    ap.add_argument("--out-json", required=False)
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    for req in ("cand_dir", "cand_uroot", "canon_dir", "canon_uroot", "out_json"):
        if not getattr(args, req):
            ap.error(f"--{req.replace('_', '-')} is required")
    res = verify(args)
    res["inputs"] = {k: getattr(args, k) for k in
                     ("cand_dir", "cand_uroot", "canon_dir", "canon_uroot", "cand_validate_log",
                      "cand_listentries_log", "canon_validate_log", "canon_listentries_log",
                      "bootslice_cand_dir", "bootslice_canon_dir", "p30_cand_json", "p30_canon_json")}
    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"verdict": res["verdict"], "checks_total": res["checks_total"],
                      "passed": res["passed"], "failed": res["failed"],
                      "failures": [c["name"] for c in res["failures"]]}, indent=1))
    return 0 if res["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
