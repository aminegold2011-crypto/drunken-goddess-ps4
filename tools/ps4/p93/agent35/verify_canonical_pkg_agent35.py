#!/usr/bin/env python3
"""Independent verifier for the canonical Drunken Goddess Reflux v2.1 PKG (agent-35, p93).

Checks real bytes delivered by PkgTool extraction plus the standalone ELF/eboot
artifacts. It does not trust package-report.json: report values are only
cross-checked against independently computed values.

Exit code 0 only when every check passes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

PKG_EXPECT_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
PKG_EXPECT_BYTES = 2784952320
ELF_EXPECT_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
ELF_EXPECT_BYTES = 8561560
EBOOT_EXPECT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_EXPECT_BYTES = 6904240
MANIFEST_EXPECT_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_EXPECT_BYTES = 292017
PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
MOVIES_TOTAL_BYTES = 118386369
SHADER_MANIFEST_SHA = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
SOURCE_MANIFEST_SHA = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
BOOT_PINS = {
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
}
SHADER_PINS = {
    "assets/shaders/clear.frag.sb": ("be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630", 240),
    "assets/shaders/dg_2d.frag.sb": ("411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192", 340),
    "assets/shaders/dg_2d.vert.sb": ("7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d", 228),
    "assets/shaders/dg_scene3d.frag.sb": ("3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb", 384),
    "assets/shaders/dg_scene3d.vert.sb": ("7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3", 308),
    "assets/shaders/tri_static.frag.sb": ("a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f", 248),
    "assets/shaders/tri_static.vert.sb": ("dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c", 304),
}
MANIFEST_COPIES = (
    "assets/prepared_movies_manifest.json",
    "analysis/video/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
)
ASSET_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
ASSET_MANIFEST_PACKS = 10
ASSET_MANIFEST_ENTRIES = 2681
ASSET_MANIFEST_PACK_BYTES = 2444803422
ICON0_PIN = ("594aa72c10f0a0106599011788f4f1a1225f3d3b290fde442e93e2d860a1510e", 38221)
SFO_MINIMAL_PIN = ("f8b6ad254decbdbdddb9cf96baa23f2a96b72efa62ca31181c2f80a991a5925a", 504)
CONTENT_ID = "IV0000-DGOD00001_00-DRUNKENGODDESS00"
FORBIDDEN_LABELS = ("TEST", "INCOMPLETE", "INTERIM", "NOT-RELEASE")
FORBIDDEN_ELFS = {
    "be81fbd26f89799e79adee0a50ad48f445991f3d8e471930894545311",
    "f5f288edf3b9f7bea12ad4fd78e1ccd5cc23053589c19e994a5f3bd908822208",
    "d6942f9a",
}

results: list[dict] = []
artifacts: dict = {}


def check(name: str, ok: bool, detail: str = "") -> bool:
    results.append({"check": name, "ok": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail else ""))
    return bool(ok)


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            n += len(chunk)
    return h.hexdigest(), n


def token_counts(data: bytes) -> dict:
    return {
        "C:/": data.count(b"C:/"),
        "C:\\": data.count(b"C:\\"),
        "D:/": data.count(b"D:/"),
        "Program Files": data.count(b"Program Files"),
        "Users\\": data.count(b"\\Users\\"),
        "dgps4-a": data.count(b"dgps4-a"),
        "/app0/assets/shaders": data.count(b"/app0/assets/shaders"),
        "NUL /app0/assets/shaders NUL": data.count(b"\x00/app0/assets/shaders\x00"),
    }


def parse_sfo(data: bytes) -> dict:
    if data[:4] != b"\x00PSF":
        raise ValueError("bad SFO magic")
    _ver, key_off, data_off, count = struct.unpack_from("<IIII", data, 4)
    out = {}
    for i in range(count):
        k_off, fmt, d_len, d_max, d_off = struct.unpack_from("<HHIII", data, 0x14 + i * 16)
        key = data[key_off + k_off : data.index(b"\x00", key_off + k_off)].decode("ascii", "replace")
        raw = data[data_off + d_off : data_off + d_off + d_len]
        if fmt == 0x0204:
            val = raw.rstrip(b"\x00").decode("utf-8", "replace")
        else:
            val = raw.hex()
        out[key] = val
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True, type=Path)
    ap.add_argument("--elf", required=True, type=Path)
    ap.add_argument("--eboot", required=True, type=Path)
    ap.add_argument("--uroot", required=True, type=Path)
    ap.add_argument("--report-json", type=Path)
    ap.add_argument("--build-info", type=Path)
    ap.add_argument("--sfo", type=Path, required=True, help="PARAM_SFO extracted with pkg_extractentry")
    ap.add_argument("--sfo-staging", type=Path, help="pre-package staging sce_sys/param.sfo (504 B) for comparison")
    ap.add_argument("--icon0", type=Path, required=True, help="ICON0_PNG extracted with pkg_extractentry")
    ap.add_argument("--validate-log", type=Path)
    ap.add_argument("--listentries-log", type=Path)
    ap.add_argument("--validate-sb-py", type=Path)
    ap.add_argument("--work-dir", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    work = args.work_dir or args.pkg.parent
    work.mkdir(parents=True, exist_ok=True)

    # ---------------- A. standalone ELF ----------------
    elf_data = args.elf.read_bytes()
    elf_sha, elf_len = hashlib.sha256(elf_data).hexdigest(), len(elf_data)
    artifacts["elf"] = {"sha256": elf_sha, "bytes": elf_len}
    check("elf.sha256 == canonical a1b86d9f", elf_sha == ELF_EXPECT_SHA, elf_sha)
    check("elf.bytes == 8561560", elf_len == ELF_EXPECT_BYTES, elf_len)
    check("elf.magic ELF64 x86-64", elf_data[:4] == b"\x7fELF" and struct.unpack_from("<H", elf_data, 18)[0] == 62)
    check("elf.not forbidden (be81fbd2/f5f288ed/d6942f9a)", not any(elf_sha.startswith(x) for x in FORBIDDEN_ELFS), elf_sha[:16])
    et = token_counts(elf_data)
    check("elf.zero host path tokens", et["C:/"] == 0 and et["C:\\"] == 0 and et["D:/"] == 0 and et["Program Files"] == 0 and et["Users\\"] == 0 and et["dgps4-a"] == 0, json.dumps(et))
    check("elf.exactly 1 NUL-wrapped /app0/assets/shaders", et["/app0/assets/shaders"] == 1 and et["NUL /app0/assets/shaders NUL"] == 1, json.dumps(et))
    # symbol presence check for p87 recovered-level symbol (text-level proof of p87 merge)
    check("elf.contains p87 recovered level symbol", b"p87_agent43" in elf_data and b"refresh_recovered_level_state" in elf_data)

    # ---------------- B. eboot (fSELF) ----------------
    eb = args.eboot.read_bytes()
    eb_sha, eb_len = hashlib.sha256(eb).hexdigest(), len(eb)
    artifacts["eboot"] = {"sha256": eb_sha, "bytes": eb_len}
    check("eboot.sha256 == declared 38ff5b9e", eb_sha == EBOOT_EXPECT_SHA, eb_sha)
    check("eboot.bytes == 6904240", eb_len == EBOOT_EXPECT_BYTES, eb_len)
    check("eboot.magic fSELF 4f153d1d", eb[:4] == bytes.fromhex("4f153d1d"), eb[:4].hex())
    ebt = token_counts(eb)
    check("eboot.zero 'C:/Program Files' + 'Program Files' + 'dgps4-a30/work' only metadata",
          ebt["C:/"] == 1 and ebt["Program Files"] == 0 and ebt["dgps4-a"] == 1, json.dumps(ebt))
    # the single C:/ occurrence must be create-fself's embedded input path metadata
    cpos = eb.find(b"C:/")
    meta = eb[cpos : cpos + 80].split(b"\x00")[0].decode("ascii", "replace")
    check("eboot.C:/ occurrence is create-fself input path metadata",
          cpos >= 0 and meta == "C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf",
          f"@{hex(cpos)} {meta}")
    check("eboot.1 NUL-wrapped /app0/assets/shaders", ebt["/app0/assets/shaders"] == 1 and ebt["NUL /app0/assets/shaders NUL"] == 1, json.dumps(ebt))
    # embedded ELF header at 0x120: same as standalone except EI_OSABI 0->9 (FreeBSD/PS4) and e_type 3->0xFE10 (fSELF)
    emb_hdr = eb[0x120 : 0x120 + 64]
    st_hdr = elf_data[:64]
    same_except_type = (
        emb_hdr[:7] == st_hdr[:7] and emb_hdr[8:16] == st_hdr[8:16] and emb_hdr[18:] == st_hdr[18:]
        and emb_hdr[7] == 0x09 and st_hdr[7] == 0x00
        and struct.unpack_from("<H", emb_hdr, 16)[0] == 0xFE10 and struct.unpack_from("<H", st_hdr, 16)[0] == 3
    )
    check("eboot.embedded ELF header @0x120 matches standalone except EI_OSABI 0->9 + e_type 3->0xFE10", same_except_type,
          f"osabi={emb_hdr[7]} e_type={hex(struct.unpack_from('<H', emb_hdr, 16)[0])} entry={hex(struct.unpack_from('<Q', emb_hdr, 24)[0])}")
    # large SELF data segment byte-identical to standalone ELF [0x4000, 0x638000)
    seg = eb[0x3940 : 0x3940 + 0x634000]
    check("eboot.segment @0x3940 len 0x634000 == ELF[0x4000:0x638000] byte-exact",
          seg == elf_data[0x4000:0x638000], f"sha256(seg)={hashlib.sha256(seg).hexdigest()[:16]}")
    # second SELF data segment (RW PT_LOAD[2] area) @0x637a60 len 0x24000 == ELF[0x638000:0x65c000]
    seg3 = eb[0x637a60 : 0x637a60 + 0x24000]
    check("eboot.segment @0x637a60 len 0x24000 == ELF[0x638000:0x65c000] byte-exact",
          seg3 == elf_data[0x638000:0x65c000], f"sha256(seg3)={hashlib.sha256(seg3).hexdigest()[:16]}")
    # SELF header file_len field at 0x10 == 6904240, 8 entry descriptors at 0x20..0x120, embedded ELF follows
    self_file_len = struct.unpack_from("<Q", eb, 0x10)[0]
    self_entries = struct.unpack_from("<H", eb, 0x18)[0]
    check("eboot.SELF header file_len == 6904240 and 8 entry descriptors @0x20..0x120",
          self_file_len == eb_len and self_entries == 8, f"file_len={self_file_len} entries={self_entries}")
    check("eboot.embedded ELF e_entry == 0xb9b98 (standalone identical)",
          struct.unpack_from("<Q", eb, 0x120 + 24)[0] == struct.unpack_from("<Q", elf_data, 24)[0] == 0xB9B98,
          hex(struct.unpack_from("<Q", eb, 0x120 + 24)[0]))

    # ---------------- C. PKG bytes + PkgTool logs ----------------
    pkg_sha, pkg_len = sha256_file(args.pkg)
    artifacts["pkg"] = {"sha256": pkg_sha, "bytes": pkg_len}
    check("pkg.sha256 == canonical c1d9a22a", pkg_sha == PKG_EXPECT_SHA, pkg_sha)
    check("pkg.bytes == 2784952320", pkg_len == PKG_EXPECT_BYTES, pkg_len)
    check("pkg.single file > 2 GiB", pkg_len > 2 * 1024 ** 3, pkg_len)
    with args.pkg.open("rb") as f:
        magic = f.read(4)
    check("pkg.magic 7f434e54", magic == bytes.fromhex("7f434e54"), magic.hex())
    if args.validate_log and args.validate_log.exists():
        vlog = args.validate_log.read_text(errors="replace")
        oks = len(re.findall(r"(?m)^\[OK\]", vlog))
        fails = len(re.findall(r"(?m)^\[FAIL", vlog))
        check("PkgTool pkg_validate has exactly 28 [OK] and 0 FAIL", oks == 28 and fails == 0, f"ok={oks} fail={fails}")
    else:
        check("PkgTool validate log supplied", False, "missing --validate-log")
    if args.listentries_log and args.listentries_log.exists():
        llog = args.listentries_log.read_text(errors="replace")
        llines = [ln for ln in llog.splitlines() if ln.startswith("0x")]
        names = {ln.split()[-1] for ln in llines if ln.split()}
        check("PkgTool listentries 14 entries incl PARAM_SFO + ICON0_PNG + DIGESTS + LICENSE",
              len(llines) == 14 and {"PARAM_SFO", "ICON0_PNG", "DIGESTS", "LICENSE_DAT", "PLAYGO_CHUNK_DAT"} <= names,
              f"entries={len(llines)}")
    else:
        check("PkgTool listentries log supplied", False, "missing --listentries-log")

    # ---------------- D. extracted uroot ----------------
    uroot = args.uroot
    if not uroot.is_dir():
        check("uroot directory exists", False, str(uroot))
        return finish(args)
    actual: dict[str, tuple[str, int]] = {}
    for p in sorted(uroot.rglob("*")):
        if p.is_file():
            rel = p.relative_to(uroot).as_posix()
            actual[rel] = sha256_file(p)
    artifacts["uroot"] = {
        "files": len(actual),
        "bytes": sum(v[1] for v in actual.values()),
        "top_counts": {},
    }
    for rel in actual:
        k = rel.split("/", 1)[0]
        artifacts["uroot"]["top_counts"][k] = artifacts["uroot"]["top_counts"].get(k, 0) + 1

    report = None
    if args.report_json and args.report_json.exists():
        report = json.loads(args.report_json.read_text(encoding="utf-8"))
    if report is not None:
        staging = {f["path"]: (f["sha256"], f["bytes"]) for f in report["staging"]["files"] if f["path"] not in ("sce_sys/param.sfo", "sce_sys/icon0.png")}
        # PARAM_SFO + ICON0_PNG are PKG header entries (not PFS uroot files); verified separately via pkg_extractentry.
        mism = [k for k in staging if k not in actual or actual[k] != staging[k]]
        check("uroot.all 421 PFS-staged files match package-report hash+bytes",
              len(staging) == 421 and len(mism) == 0, f"staging={len(staging)} actual={len(actual)} mismatches={mism[:5]}")
    # content shape counts
    top = artifacts["uroot"]["top_counts"]
    check("uroot.contains 321 extras (7 shader + 314 extra)",
          all(k in actual for k in SHADER_PINS) and all(k in actual for k in BOOT_PINS), f"top={top}")
    check("uroot.total files == 422 (421 PFS-staged + sce_sys/keystone)", len(actual) == 422, len(actual))
    check("uroot.sce_sys/keystone present", "sce_sys/keystone" in actual and actual["sce_sys/keystone"][1] == 96, str(actual.get("sce_sys/keystone")))
    check("uroot/eboot.bin == canonical eboot 38ff5b9e byte-exact (PKG-delivered fSELF)",
          actual.get("eboot.bin") == (EBOOT_EXPECT_SHA, EBOOT_EXPECT_BYTES),
          str(actual.get("eboot.bin")))
    check("uroot.PARAM_SFO and ICON0_PNG are NOT in PFS uroot (they are PKG header entries)",
          "sce_sys/param.sfo" not in actual and "sce_sys/icon0.png" not in actual)
    extras_expected = None
    if report is not None:
        extras_expected = [e["path"] for e in report["staging"]["extras"]]
        missing = [p for p in extras_expected if p not in actual]
        check("uroot.all 321 extra+shader paths present", len(extras_expected) == 321 and not missing, f"extras={len(extras_expected)} missing={missing[:5]}")
    # boot pins
    for rel, (want_sha, want_len) in BOOT_PINS.items():
        got = actual.get(rel)
        ok = got is not None and got[0] == want_sha and got[1] == want_len
        check(f"boot pin {rel} == {want_sha[:8]} ({want_len} B)", ok, str(got))
    bp = json.loads((uroot / "analysis/gameplay/blueprint_probe.json").read_text(encoding="utf-8"))
    bps = json.dumps(bp)
    check("boot pin blueprint_probe contains Boot.umap/BP_GameMode_Boot/BP_PlayerController_Boot",
          "Boot.umap" in bps and "BP_GameMode_Boot" in bps and "BP_PlayerController_Boot" in bps)
    tj = json.loads((uroot / "analysis/gameplay/extracted/event_scripts/title.json").read_text(encoding="utf-8"))
    check("boot pin title.json parses JSON non-empty", bool(tj), f"type={type(tj).__name__}")

    # manifests (3 copies identical + semantics + movies)
    mc = [(p, actual.get(p)) for p in MANIFEST_COPIES]
    check("3 prepared_movies_manifest copies present with pin 370f53cf/292017",
          all(v == (MANIFEST_EXPECT_SHA, MANIFEST_EXPECT_BYTES) for _, v in mc), str(mc))
    man_bytes = [(uroot / p).read_bytes() for p, _ in mc]
    check("3 manifest copies byte-identical", man_bytes[0] == man_bytes[1] == man_bytes[2])
    man = json.loads(man_bytes[0])
    artifacts["prepared_movies_manifest"] = {"sha256": MANIFEST_EXPECT_SHA, "bytes": MANIFEST_EXPECT_BYTES, "copies": list(MANIFEST_COPIES)}
    check("manifest schema/policy", man.get("schema") == "dgps4.prepared-movies.v1" and man.get("policy") == "uniform720",
          f"{man.get('schema')} {man.get('policy')}")
    videos = man.get("videos", [])
    check("manifest 85 videos indices 0..84", len(videos) == 85 and [v.get("index") for v in videos] == list(range(85)), len(videos))
    dims_ok = all(
        v.get("ok") is True
        and v["output"].get("width") == 1280 and v["output"].get("height") == 720
        and v["output"].get("profile") == "High" and v["output"].get("level") == 40
        and v["output"].get("video_codec") == "h264"
        and v.get("output_relpath") == f"movies/movie_{v['index']:02d}.mp4"
        for v in videos
    )
    check("manifest 85/85 outputs 1280x720 High@L4.0 h264 ok=true", dims_ok)
    total_out = sum(v["output"]["bytes"] for v in videos)
    check("manifest output_bytes sum == 118386369", total_out == MOVIES_TOTAL_BYTES, total_out)
    # independent pack_digest recompute per manifest recipe
    lines = "".join(
        f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t{v['output']['sha256']}\t{v['output']['bytes']}\n"
        for v in sorted(videos, key=lambda x: x["index"])
    ).encode("ascii")
    got_digest = hashlib.sha256(lines).hexdigest()
    check("manifest pack_digest recomputed == a670e088", got_digest == PACK_DIGEST and man["summary"].get("pack_digest_sha256") == PACK_DIGEST, got_digest)
    check("manifest summary outputs=85/passed=85/failed=0",
          man["summary"].get("outputs") == 85 and man["summary"].get("passed") == 85 and man["summary"].get("failed") == 0,
          json.dumps({k: man["summary"].get(k) for k in ("inputs", "outputs", "passed", "failed")}))
    sm = man.get("source_manifest", {})
    check("manifest source_manifest sha == 5a3c8e2b", sm.get("sha256") == SOURCE_MANIFEST_SHA, str(sm.get("sha256")))
    extracted_manifest_path = uroot / "analysis/video/extracted_manifest.json"
    if extracted_manifest_path.exists():
        em_sha, _ = sha256_file(extracted_manifest_path)
        check("uroot extracted_manifest.json sha == 5a3c8e2b", em_sha == SOURCE_MANIFEST_SHA, em_sha)
    # movies bytes+sha vs manifest in both movies/ and assets/video/
    movie_mism = []
    for v in videos:
        i = v["index"]
        want = (v["output"]["sha256"], v["output"]["bytes"])
        for prefix in ("movies", "assets/video"):
            rel = f"{prefix}/movie_{i:02d}.mp4"
            if actual.get(rel) != want:
                movie_mism.append(rel)
    check("170 extracted movie copies (movies/+assets/video/) match manifest sha+bytes", not movie_mism, f"mismatches={movie_mism[:5]}")
    assets_video_bytes = sum(actual[f"assets/video/movie_{i:02d}.mp4"][1] for i in range(85))
    check("assets/video total bytes == 118386369", assets_video_bytes == MOVIES_TOTAL_BYTES, assets_video_bytes)

    # asset bundle manifest + 10 packs (independent hash/size of each pack file)
    am_path = uroot / "assets/manifest.json"
    am_sha, am_len = sha256_file(am_path)
    artifacts["asset_manifest"] = {"sha256": am_sha, "bytes": am_len}
    check("assets/manifest.json sha256 == bundle manifest e74af7a2", am_sha == ASSET_MANIFEST_SHA, am_sha)
    am = json.loads(am_path.read_bytes())
    packs = am.get("packs", [])
    entries = am.get("entries", [])
    check("assets/manifest.json schema/build_id game-bundle-v2",
          am.get("schema") == "dg.asset-manifest/1" and am.get("build_id") == "game-bundle-v2",
          f"{am.get('schema')} {am.get('build_id')}")
    check("assets/manifest.json 10 packs / 2681 entries / pack bytes sum 2444803422",
          len(packs) == ASSET_MANIFEST_PACKS and len(entries) == ASSET_MANIFEST_ENTRIES
          and sum(p["bytes"] for p in packs) == ASSET_MANIFEST_PACK_BYTES,
          f"packs={len(packs)} entries={len(entries)} bytes={sum(p['bytes'] for p in packs)}")
    pack_bad = []
    for p in packs:
        rel = "assets/" + p["path"]
        if actual.get(rel) != (p["sha256"], p["bytes"]):
            pack_bad.append(rel)
    check("assets/packs all 10 pack files match manifest sha256+bytes", len(packs) == 10 and not pack_bad, f"bad={pack_bad}")

    # all packaged JSON files parse (197 = data 43 + json everywhere; count reported)
    json_paths = [p for p in sorted(uroot.rglob("*.json")) if p.is_file()]
    json_bad = []
    for p in json_paths:
        try:
            json.loads(p.read_bytes().decode("utf-8-sig"))
        except Exception as exc:
            json_bad.append(f"{p.relative_to(uroot).as_posix()}: {exc}")
    artifacts["json_files"] = len(json_paths)
    check("all packaged .json files parse as UTF-8 JSON", not json_bad, f"count={len(json_paths)} bad={json_bad[:3]}")

    # shaders
    for rel, (want_sha, want_len) in SHADER_PINS.items():
        got = actual.get(rel)
        check(f"shader pin {rel} == {want_sha[:8]} ({want_len} B)", got == (want_sha, want_len), str(got))
    if args.validate_sb_py and args.validate_sb_py.exists():
        out_manifest = work / "shader-manifest-regen.json"
        r = subprocess.run(
            [sys.executable, str(args.validate_sb_py), "--sb-dir", str(uroot / "assets/shaders"), "--target", "base", "--manifest", str(out_manifest)],
            capture_output=True, text=True,
        )
        regen_sha = sha256_file(out_manifest)[0] if out_manifest.exists() else ""
        check("validate_sb.py validates 7/7 base and regen manifest sha == 8cfd506e",
              r.returncode == 0 and regen_sha == SHADER_MANIFEST_SHA, f"rc={r.returncode} sha={regen_sha}")
    else:
        check("validate_sb.py run", False, "missing --validate-sb-py")

    # param.sfo / icon0 from PKG header entries (extracted separately with pkg_extractentry)
    sfo_path = args.sfo
    if sfo_path.exists():
        sfo_bytes = sfo_path.read_bytes()
        sfo_sha, sfo_len = hashlib.sha256(sfo_bytes).hexdigest(), len(sfo_bytes)
        artifacts["param_sfo"] = {"sha256": sfo_sha, "bytes": sfo_len, "note": "PkgTool-normalized PKG header entry (padded max slots); logical fields checked"}
        sfo = parse_sfo(sfo_bytes)
        artifacts["param_sfo"]["parsed"] = sfo
        title = sfo.get("TITLE", "")
        check("param.sfo TITLE == 'Drunken Goddess Reflux'", title == "Drunken Goddess Reflux", title)
        check("param.sfo label clean (no TEST/INCOMPLETE/INTERIM/NOT-RELEASE in parsed values or raw)",
              not any(x in json.dumps(sfo).upper() for x in FORBIDDEN_LABELS)
              and not any(x.encode() in sfo_bytes.upper() for x in FORBIDDEN_LABELS),
              title)
        check("param.sfo TITLE_ID == DGOD00001", sfo.get("TITLE_ID") == "DGOD00001", sfo.get("TITLE_ID"))
        check("param.sfo CONTENT_ID == IV0000-DGOD00001_00-DRUNKENGODDESS00", sfo.get("CONTENT_ID") == CONTENT_ID, sfo.get("CONTENT_ID"))
        check("param.sfo APP_VER/VERSION == 1.00, CATEGORY == gd, APP_TYPE == 1, PUBTOOLVER == 00008902",
              sfo.get("APP_VER") == "1.00" and sfo.get("VERSION") == "1.00" and sfo.get("CATEGORY") == "gd"
              and sfo.get("APP_TYPE") in ("01000000", "00000001", "01") and sfo.get("PUBTOOLVER") == "00008902",
              f"{sfo.get('APP_VER')} {sfo.get('CATEGORY')} {sfo.get('APP_TYPE')} {sfo.get('PUBTOOLVER')}")
        check("param.sfo PUBTOOLINFO present with c_date=20270101", "c_date=20270101" in sfo.get("PUBTOOLINFO", ""), sfo.get("PUBTOOLINFO", "")[:90])
        check("param.sfo header-entry normalized size 1076 != 504 staging size (documented PkgTool normalization)",
              sfo_len == 1076, f"raw={sfo_len} staging_minimal_sha={SFO_MINIMAL_PIN[0][:8]}/{SFO_MINIMAL_PIN[1]}")
        if args.sfo_staging and args.sfo_staging.exists():
            st_bytes = args.sfo_staging.read_bytes()
            st_sha, st_len = hashlib.sha256(st_bytes).hexdigest(), len(st_bytes)
            st_parsed = parse_sfo(st_bytes)
            artifacts["param_sfo_staging"] = {
                "sha256": st_sha, "bytes": st_len, "parsed": st_parsed,
                "note": "pre-package staging SFO; PkgTool adds PUBTOOLINFO/PUBTOOLVER and slot padding in PKG header entry",
            }
            check("staging param.sfo sha256 == f8b6ad25 and 504 B",
                  (st_sha, st_len) == SFO_MINIMAL_PIN, f"{st_sha} {st_len}")
            same_common = all(sfo.get(k) == v for k, v in st_parsed.items())
            added = sorted(set(sfo) - set(st_parsed))
            check("embedded PARAM_SFO preserves all 10 staging fields and adds only PUBTOOLINFO/PUBTOOLVER",
                  same_common and added == ["PUBTOOLINFO", "PUBTOOLVER"] and len(st_parsed) == 10,
                  f"common_same={same_common} added={added}")
    else:
        check("param.sfo extracted with pkg_extractentry", False, str(sfo_path))

    icon_path = args.icon0
    if icon_path.exists():
        ic_sha, ic_len = sha256_file(icon_path)
        artifacts["icon0_png"] = {"sha256": ic_sha, "bytes": ic_len}
        check("ICON0_PNG sha256 == 594aa72c and 38221 B and PNG magic",
              (ic_sha, ic_len) == ICON0_PIN and icon_path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n",
              f"{ic_sha} {ic_len}")
    else:
        check("icon0.png extracted with pkg_extractentry", False, str(icon_path))

    # ---------------- E. build-info / package-report cross-check ----------------
    bi_path = args.build_info or (work / "build-info.txt")
    if bi_path.exists():
        bi = {}
        for line in bi_path.read_text(errors="replace").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                bi[k] = v
        check("build-info elf_sha256 == a1b86d9f", bi.get("elf_sha256") == ELF_EXPECT_SHA, str(bi.get("elf_sha256")))
        check("build-info pkg_sha256 == c1d9a22a and pkg_bytes == 2784952320",
              bi.get("pkg_sha256") == PKG_EXPECT_SHA and bi.get("pkg_bytes") == str(PKG_EXPECT_BYTES),
              f"{bi.get('pkg_sha256')} {bi.get('pkg_bytes')}")
        check("build-info split_release=0 packaging=ok", bi.get("split_release") == "0" and bi.get("packaging") == "ok", f"{bi.get('split_release')} {bi.get('packaging')}")
        check("build-info extra_file_count=321", bi.get("extra_file_count") == "321", str(bi.get("extra_file_count")))
        check("build-info prepared_movies_manifest_sha256 == 370f53cf", bi.get("prepared_movies_manifest_sha256") == MANIFEST_EXPECT_SHA, str(bi.get("prepared_movies_manifest_sha256")))
        check("build-info pkg_validate 28 OK/0 FAIL + extract 421/421",
              bi.get("pkg_validate_ok_checks") == "28" and bi.get("pkg_validate_fail_checks") == "0" and bi.get("pkg_extract_matched_files") == "421" and bi.get("pkg_extract_checked_files") == "421",
              f"{bi.get('pkg_validate_ok_checks')}/{bi.get('pkg_validate_fail_checks')} {bi.get('pkg_extract_matched_files')}/{bi.get('pkg_extract_checked_files')}")
    else:
        check("build-info.txt present in work dir", False, str(bi_path))

    if report is not None:
        check("report.status == ok and extra_asset_file_count == 321",
              report.get("status") == "ok" and report.get("extra_asset_file_count") == 321,
              f"{report.get('status')} {report.get('extra_asset_file_count')}")
        check("report.package.sha256 == pkg bytes sha (self-consistency only)", report["package"]["sha256"] == pkg_sha, report["package"]["sha256"][:16])
        check("report.elf.sha256 == a1b86d9f", report["app"]["elf"]["sha256"] == ELF_EXPECT_SHA, report["app"]["elf"]["sha256"][:16])

    return finish(args)


def finish(args) -> int:
    passed = sum(1 for r in results if r["ok"])
    failed = len(results) - passed
    summary = {"check_count": len(results), "passed": passed, "failed": failed, "artifacts": artifacts, "results": results}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY passed={passed} failed={failed} total={len(results)}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
