#!/usr/bin/env python3
"""agent-42 independent fail-closed verifier for canonical p93 v2.1 PKG.

Verifies from bytes on disk:
  * PKG sha256/bytes/magic + fresh PkgTool pkg_validate/pkg_listentries/pkg_extract logs
  * uroot tree (422 files) vs package-report staging.files (423 files) mapping
  * build-info.txt / package-report.json / SHA256SUMS.txt internal truth
  * ELF a1b86d9f + exact SELF/eboot embedded-ELF chain (oelf + ELF program bytes)
  * 3 boot pins, 3 uniform720 manifests + 85 movies + 7 shaders (validated)
  * 321 extras vs 5ad3c14a git sources, 10 bundle packs + 85 loose assets
  * build tree vs tracked 5ad3c14a (provenance check)

Exit 0 iff every check passes (unless --skip-fresh-tool-evidence for negative
controls).  All checks are recorded in the output JSON.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Pinned canonical a44 p95+p87 expectations
# ---------------------------------------------------------------------------
PKG_SHA = "c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755"
PKG_BYTES = 2784952320
ELF_SHA = "a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7"
ELF_BYTES = 8561560
EBOOT_SHA = "38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70"
EBOOT_BYTES = 6904240
OELF_SHA = "8314eaeba6144850505aae63d02a4accfa29255fc767f51527ca830ab3013ae3"
OELF_BYTES = 8797320
COMMIT = "5ad3c14af19980e608cbaf7f840f82773c52d967"
MANIFEST_SHA = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
MANIFEST_BYTES = 292017
BUNDLE_MANIFEST_SHA = "e74af7a2dbd5a71e31aa850bffa21bca8d87d45befd6f89010824fddc0754953"
BUNDLE_MANIFEST_BYTES = 1131680
PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
SHADER_MANIFEST_LF = "456d857f33c8ecf94d6d97a78d4cf45446190c566bc592d74c337e83b5811073"
SHADER_MANIFEST_CRLF = "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2"
BUILD_INFO_SHA = "2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc"
PACKAGE_REPORT_SHA = "acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51"
SHA256SUMS_SHA = "769eb36cdfbba95a3f2b825a502f6e9fececa3098af33e4fbda3738407109023"
REPRODUCE_SHA = "7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c"

BOOT_PINS = {
    "analysis/gameplay/blueprint_probe.json": (119926, "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9"),
    "analysis/gameplay/extracted/event_scripts/title.json": (8457, "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d"),
    "analysis/video/video_inventory.json": (491557, "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817"),
}
SHADER_PINS = {
    "clear.frag.sb": (240, "be391a2b3606e4bc9d4142727384b420062429ca7346000ea4d17cfdaf1c2630"),
    "dg_2d.frag.sb": (340, "411de9fafa40b7ab4b07e1575cb021db0677ad91e871522bd7fef83167030192"),
    "dg_2d.vert.sb": (228, "7a93aa8f021362e376cd1f69c23a68f162e2526c58df1ce1d2b25f7dd459540d"),
    "dg_scene3d.frag.sb": (384, "3bde95459652b1471b6728f2da925dfcb42bb1a06cc32a3281b7a50b0a3e12fb"),
    "dg_scene3d.vert.sb": (308, "7842340086b0fd04ed37654515e40b6696b5ed60f60e5280306f9ccf47abc9e3"),
    "tri_static.frag.sb": (248, "a85b5ac8f4fd4089d3a8943e11f22c597705de02da05ea24567d046bdb93200f"),
    "tri_static.vert.sb": (304, "dbc2c7f4d19c29a23c5361049cd7dac299ed6c40f36dfc0e153ced7a9e13183c"),
}
SHADER_STAGE = {
    "clear.frag.sb": 2, "dg_2d.frag.sb": 2, "dg_2d.vert.sb": 1,
    "dg_scene3d.frag.sb": 2, "dg_scene3d.vert.sb": 1,
    "tri_static.frag.sb": 2, "tri_static.vert.sb": 1,
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(4 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def git_blob_file(path: Path) -> tuple[str, int]:
    size = os.path.getsize(path)
    h = hashlib.sha1()
    h.update(b"blob " + str(size).encode("ascii") + b"\0")
    with open(path, "rb") as f:
        while True:
            b = f.read(4 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest(), size


# ---------------------------------------------------------------------------
# Embedded validate_sb.py logic (copied from 5ad3c14a scripts/ps4/opengnm)
# ---------------------------------------------------------------------------
CRC32_TABLE = []
for _i in range(256):
    c = _i
    for _b in range(8):
        c = (c >> 1) ^ (0xEDB88320 if (c & 1) else 0)
    CRC32_TABLE.append(c)


def ps4_crc32(data: bytes, start_crc: int = 0xFFFFFFFF) -> int:
    crc = start_crc
    for byte in data:
        index = (byte ^ crc) & 0xFF
        if index < 0xE0:
            index = index + ((((index - index // 7) >> 1) + index // 7) >> 2) * -6
        else:
            index = 0
        crc = CRC32_TABLE[index] ^ (crc >> 8)
    return (~crc) & 0xFFFFFFFF


def validate_shader_bytes(name: str, data: bytes, expected_type: int, expected_target: int = 1) -> dict:
    size = len(data)
    if size < 0x24 + 0x10 + 0x1C:
        raise ValueError(f"{name}: too small ({size})")
    if data[1] != 4:
        raise ValueError(f"{name}: PSSL minor {data[1]} != 4")
    if data[13] != 1:
        raise ValueError(f"{name}: PSSL code type {data[13]} != 1")
    gnm = 0x24
    if struct.unpack_from("<I", data, gnm)[0] != 0x72646853:
        raise ValueError(f"{name}: bad Shdr magic")
    gnm_type = data[gnm + 8]
    if gnm_type != expected_type:
        raise ValueError(f"{name}: stage {gnm_type} != {expected_type}")
    target = data[gnm + 11]
    if target != expected_target:
        raise ValueError(f"{name}: target {target} != {expected_target}")
    orb = data.find(b"OrbShdr")
    if orb < 0 or orb < 0x24 + 0x10 or orb + 0x1C > size:
        raise ValueError(f"{name}: OrbShdr missing/truncated")
    length_field = struct.unpack_from("<I", data, orb + 8)[0]
    gcn_size = (length_field >> 8) & 0xFFFFFF
    num_slots = data[orb + 13]
    chunk_off = data[orb + 12]
    hash0, hash1 = struct.unpack_from("<II", data, orb + 16)
    stored_crc = struct.unpack_from("<I", data, orb + 24)[0]
    if hash0 == 0 and hash1 == 0:
        raise ValueError(f"{name}: zero shader hash")
    if gcn_size == 0 or gcn_size > orb - (0x24 + 0x10):
        raise ValueError(f"{name}: bad gcn code size {gcn_size} at orb 0x{orb:x}")
    if num_slots > 0:
        if chunk_off == 0:
            raise ValueError(f"{name}: slots>0 but chunk_off 0")
        slot_off = orb - chunk_off * 4
        if slot_off < 0x24 + 0x10:
            raise ValueError(f"{name}: slots precede headers")
    code_start = orb - gcn_size
    pad_len = (-gcn_size) & 0x7
    crc_region = data[code_start:orb] + bytes(pad_len) + data[orb:orb + 24]
    computed_crc = ps4_crc32(crc_region)
    if computed_crc != stored_crc:
        raise ValueError(f"{name}: CRC mismatch stored 0x{stored_crc:08x} computed 0x{computed_crc:08x}")
    return {
        "file": name,
        "size": size,
        "sha256": hashlib.sha256(data).hexdigest(),
        "pssl_version": f"{data[0]}.{data[1]}",
        "pssl_codesize": struct.unpack_from("<I", data, 16)[0],
        "gnm_type": gnm_type,
        "gnm_target": target,
        "gcn_code_size": gcn_size,
        "orbshdr_offset": orb,
        "num_input_usage_slots": num_slots,
        "shader_hash": f"{hash1:08x}{hash0:08x}",
        "crc32": f"0x{stored_crc:08x}",
    }


# ---------------------------------------------------------------------------
# Minimal ISO-BMFF parser for prepared movies
# ---------------------------------------------------------------------------
def mp4_boxes(buf: bytes, start: int, end: int):
    pos = start
    out = []
    while pos + 8 <= end:
        size = struct.unpack_from(">I", buf, pos)[0]
        typ = buf[pos + 4:pos + 8].decode("latin1")
        hdrlen = 8
        if size == 1:
            if pos + 16 > end:
                raise ValueError("truncated largesize box")
            size = struct.unpack_from(">Q", buf, pos + 8)[0]
            hdrlen = 16
        elif size == 0:
            size = end - pos
        if size < hdrlen or pos + size > end:
            raise ValueError(f"bad box {typ} size {size} at {pos}/{end}")
        out.append((typ, pos, size, hdrlen))
        pos += size
    if pos != end:
        raise ValueError(f"trailing {end - pos} bytes at {pos}")
    return out


def mp4_info(path: Path) -> tuple[list[str], int, int]:
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(min(size, 1024 * 1024))
    # top-level boxes can be walked without loading mdat payload by seeking
    boxes = []
    with open(path, "rb") as f:
        pos = 0
        while pos + 8 <= size:
            f.seek(pos)
            hdr = f.read(8)
            if len(hdr) < 8:
                raise ValueError("short box header")
            bsize = struct.unpack_from(">I", hdr, 0)[0]
            typ = hdr[4:8].decode("latin1")
            hdrlen = 8
            if bsize == 1:
                bsize = struct.unpack_from(">Q", f.read(8), 0)[0]
                hdrlen = 16
            elif bsize == 0:
                bsize = size - pos
            if bsize < hdrlen or pos + bsize > size:
                raise ValueError(f"bad top box {typ}")
            boxes.append((typ, pos, bsize, hdrlen))
            pos += bsize
        if pos != size:
            raise ValueError("trailing bytes")
        types = [b[0] for b in boxes]
        width = height = 0
        moov = next((b for b in boxes if b[0] == "moov"), None)
        if moov is None:
            raise ValueError("no moov")
        mstart = moov[1] + moov[3]
        mend = moov[1] + moov[2]
        f.seek(mstart)
        mbuf = f.read(mend - mstart)
        for t, p, sz, hl in mp4_boxes(mbuf, 0, len(mbuf)):
            if t != "trak":
                continue
            trak = mbuf[p + hl:p + sz]
            for t2, p2, sz2, hl2 in mp4_boxes(trak, 0, len(trak)):
                if t2 != "tkhd":
                    continue
                payload = trak[p2 + hl2:p2 + sz2]
                ver = payload[0]
                off = 84 if ver == 1 else 76
                if len(payload) >= off + 8:
                    w = struct.unpack_from(">I", payload, off)[0] >> 16
                    h = struct.unpack_from(">I", payload, off + 4)[0] >> 16
                    if w * h > width * height:
                        width, height = w, h
        return types, width, height


# ---------------------------------------------------------------------------
class Checker:
    def __init__(self):
        self.checks = []

    def add(self, name: str, ok: bool, detail=""):
        ok = bool(ok)
        self.checks.append({"name": name, "ok": ok, "detail": str(detail)[:1500]})
        return ok


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--tree", required=True)
    ap.add_argument("--expected-sources", required=True)
    ap.add_argument("--tracked-tsv", required=True)
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--skip-fresh-tool-evidence", action="store_true")
    args = ap.parse_args(argv)

    C = Checker()
    facts = {}
    pkg = Path(args.pkg)
    out = Path(args.out_dir)
    uroot = Path(args.uroot)
    work = Path(args.work_dir)
    tree = Path(args.tree)

    # ---------------- 1. PKG bytes + fresh PkgTool logs ---------------------
    try:
        pkg_sha = sha256_file(pkg)
        pkg_size = os.path.getsize(pkg)
        with open(pkg, "rb") as f:
            pkg_magic = f.read(4).hex()
        facts["pkg"] = {"sha256": pkg_sha, "bytes": pkg_size, "magic": pkg_magic}
        C.add("pkg.sha256_pin", pkg_sha == PKG_SHA, pkg_sha)
        C.add("pkg.bytes_pin", pkg_size == PKG_BYTES, pkg_size)
        C.add("pkg.magic", pkg_magic == "7f434e54", pkg_magic)
    except Exception as e:
        C.add("pkg.read", False, repr(e))

    logs = {}
    for nm in ("pkg_validate.agent42.log", "pkg_listentries.agent42.log", "pkg_extract.agent42.log"):
        p = work / nm
        try:
            data = p.read_bytes()
            logs[nm] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        except Exception as e:
            logs[nm] = {"error": repr(e)}
    facts["fresh_logs"] = logs

    if not args.skip_fresh_tool_evidence:
        try:
            vtxt = (work / "pkg_validate.agent42.log").read_text(encoding="ascii", errors="replace")
            vlines = [l for l in vtxt.splitlines() if l.strip()]
            ok_lines = [l for l in vlines if l.startswith("[OK]")]
            fail_lines = [l for l in vlines if "[FAIL]" in l]
            C.add("fresh.validate.28_ok_0_fail",
                  len(ok_lines) == 28 and len(fail_lines) == 0 and len(vlines) == 28,
                  f"lines={len(vlines)} ok={len(ok_lines)} fail={len(fail_lines)}")
            C.add("fresh.validate.types_hash25_limit1_sig2",
                  sum("(Hash)" in l for l in ok_lines) == 25
                  and sum("(Limit)" in l for l in ok_lines) == 1
                  and sum("(Signature)" in l for l in ok_lines) == 2,
                  "Hash=%d Limit=%d Signature=%d" % (
                      sum("(Hash)" in l for l in ok_lines),
                      sum("(Limit)" in l for l in ok_lines),
                      sum("(Signature)" in l for l in ok_lines)))
            ltxt = (work / "pkg_listentries.agent42.log").read_text(encoding="ascii", errors="replace")
            expected_names = ["DIGESTS", "ENTRY_KEYS", "IMAGE_KEY", "GENERAL_DIGESTS", "METAS",
                              "ENTRY_NAMES", "LICENSE_DAT", "LICENSE_INFO", "PSRESERVED_DAT",
                              "PARAM_SFO", "PLAYGO_CHUNK_DAT", "PLAYGO_CHUNK_SHA",
                              "PLAYGO_MANIFEST_XML", "ICON0_PNG"]
            ldata = [l for l in ltxt.splitlines() if l.strip() and not l.lstrip().startswith("Offset")]
            names_found = [n for n in expected_names if re.search(r"\b" + n + r"\s*$", ltxt, re.M)]
            C.add("fresh.listentries.14_entries", len(ldata) == 14 and len(names_found) == 14,
                  f"data_lines={len(ldata)} names={len(names_found)}")
            C.add("fresh.listentries.param_icon_present",
                  "PARAM_SFO" in ltxt and "ICON0_PNG" in ltxt, "PARAM_SFO/ICON0_PNG in header list")
            runs_p = work / "fresh_tool_runs.json"
            if runs_p.is_file():
                runs = json.loads(runs_p.read_text(encoding="utf-8"))
                C.add("fresh.tool_exit_codes_zero",
                      runs.get("validate_exit") == 0 and runs.get("listentries_exit") == 0 and runs.get("extract_exit") == 0,
                      json.dumps(runs))
            else:
                C.add("fresh.tool_exit_codes_zero", False, "fresh_tool_runs.json missing")
        except Exception as e:
            C.add("fresh.logs", False, repr(e))

    # ---------------- 2. uroot inventory + hash every file -----------------
    ufiles = {}
    if uroot.is_dir():
        for root, dirs, files in os.walk(uroot):
            for fn in files:
                full = Path(root) / fn
                rel = full.relative_to(uroot).as_posix()
                ufiles[rel] = (os.path.getsize(full), sha256_file(full))
        usum = sum(v[0] for v in ufiles.values())
        facts["uroot"] = {"files": len(ufiles), "bytes": usum}
        C.add("uroot.files_422", len(ufiles) == 422, len(ufiles))
        C.add("uroot.bytes_2762823233", usum == 2762823233, usum)
    else:
        C.add("uroot.exists", False, str(uroot))

    # ---------------- 3. out binaries + build-info + SHA256SUMS + reproduce -
    try:
        elf_p, eboot_p, oelf_p = out / "drunken_goddess.elf", out / "drunken_goddess.eboot.bin", out / "drunken_goddess.oelf"
        elf = elf_p.read_bytes()
        eboot = eboot_p.read_bytes()
        oelf = oelf_p.read_bytes()
        facts["elf"] = {"bytes": len(elf), "sha256": hashlib.sha256(elf).hexdigest()}
        facts["eboot"] = {"bytes": len(eboot), "sha256": hashlib.sha256(eboot).hexdigest()}
        facts["oelf"] = {"bytes": len(oelf), "sha256": hashlib.sha256(oelf).hexdigest()}
        C.add("elf.sha256_pin", facts["elf"]["sha256"] == ELF_SHA and len(elf) == ELF_BYTES, facts["elf"])
        C.add("eboot.sha256_pin", facts["eboot"]["sha256"] == EBOOT_SHA and len(eboot) == EBOOT_BYTES, facts["eboot"])
        C.add("oelf.sha256_pin", facts["oelf"]["sha256"] == OELF_SHA and len(oelf) == OELF_BYTES, facts["oelf"])
        C.add("uroot.eboot_matches_out", ufiles.get("eboot.bin") == (len(eboot), facts["eboot"]["sha256"]),
              f"uroot eboot={ufiles.get('eboot.bin')}")
    except Exception as e:
        C.add("out.binaries", False, repr(e))
        elf = eboot = oelf = b""

    try:
        braw = (out / "build-info.txt").read_bytes()
        btxt = braw.decode("utf-8")
        binfo = {}
        for line in btxt.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                binfo[k] = v
        facts["build_info_sha256"] = hashlib.sha256(braw).hexdigest()
        C.add("build_info.sha256_pin", facts["build_info_sha256"] == BUILD_INFO_SHA,
              facts["build_info_sha256"])
        expected_bi = {
            "openorbis_version": "v0.5.4",
            "render_ps4_gnm": "ON",
            "package_mode": "full",
            "package_dry_run": "0",
            "content_id": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
            "title_id": "DGOD00001",
            "title": "Drunken Goddess Reflux",
            "version": "1.00",
            "elf_bytes": str(ELF_BYTES),
            "elf_sha256": ELF_SHA,
            "eboot_bytes": str(EBOOT_BYTES),
            "eboot_sha256": EBOOT_SHA,
            "oelf_bytes": str(OELF_BYTES),
            "oelf_sha256": OELF_SHA,
            "pkg_bytes": str(PKG_BYTES),
            "pkg_sha256": PKG_SHA,
            "packaging": "ok",
            "split_release": "0",
            "prepared_movies_manifest_sha256": MANIFEST_SHA,
            "extra_file_count": "321",
            "extra_file_list_count": "313",
            "report_status": "ok",
            "bundle_manifest_sha256": BUNDLE_MANIFEST_SHA,
            "bundle_packs": "10",
            "bundle_entries": "2681",
            "bundle_loose_entries": "85",
            "bundle_loose_hashes_verified": "85",
            "bundle_pack_bytes": "2444803422",
            "bundle_loose_bytes": "118386369",
            "bundle_total_bytes": "2563189791",
            "bundle_budget_bytes": "2684354560",
            "bundle_budget_headroom": "121164769",
            "bundle_budget_compliant": "true",
            "bundle_reference_verified": "true",
            "extra_asset_file_count": "321",
            "extra_asset_total_bytes": "191388946",
            "app_fself": "created-from-elf",
            "pkg_magic": "7f434e54",
            "pkg_validate_ok_checks": "28",
            "pkg_validate_fail_checks": "0",
            "pkg_listentries_entries": "14",
            "pkg_extract_checked_files": "421",
            "pkg_extract_matched_files": "421",
        }
        bad = {k: (binfo.get(k), v) for k, v in expected_bi.items() if binfo.get(k) != v}
        C.add("build_info.fields", not bad, bad if bad else f"{len(expected_bi)} fields match")
        facts["build_info_keys"] = sorted(binfo.keys())
    except Exception as e:
        C.add("build_info.read", False, repr(e))

    try:
        sums_raw = (out / "SHA256SUMS.txt").read_bytes()
        sums_txt = sums_raw.decode("utf-8")
        facts["sha256sums_sha256"] = hashlib.sha256(sums_raw).hexdigest()
        C.add("sha256sums.file_sha256_pin", facts["sha256sums_sha256"] == SHA256SUMS_SHA,
              facts["sha256sums_sha256"])
        listed = {}
        bad_sums = []
        for line in sums_txt.splitlines():
            line = line.strip()
            if not line:
                continue
            m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
            if not m:
                bad_sums.append("unparsable: " + line[:60])
                continue
            digest, name = m.group(1).lower(), m.group(2).strip()
            listed[name] = digest
            p = out / name
            if not p.is_file():
                bad_sums.append("missing " + name)
            else:
                actual = sha256_file(p)
                if actual != digest:
                    bad_sums.append(f"mismatch {name} listed={digest} actual={actual}")
        required = {"IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg", "build-info.txt", "package-report.json",
                    "drunken_goddess.elf", "drunken_goddess.eboot.bin", "drunken_goddess.oelf",
                    "pkg.gp4", "pkg-listentries.txt", "full-package.pkg-build.txt", "reproduce.sh"}
        missing_req = sorted(required - set(listed))
        C.add("sha256sums.self_consistent", not bad_sums and not missing_req,
              {"bad": bad_sums[:8], "missing_required": missing_req, "entries": len(listed)})
        C.add("sha256sums.pkg_pin", listed.get("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg") == PKG_SHA,
              listed.get("IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"))
    except Exception as e:
        C.add("sha256sums.read", False, repr(e))

    try:
        repro_raw = (out / "reproduce.sh").read_bytes()
        facts["reproduce_sha256"] = hashlib.sha256(repro_raw).hexdigest()
        C.add("reproduce.sha256_pin", facts["reproduce_sha256"] == REPRODUCE_SHA,
              facts["reproduce_sha256"])
        repro = repro_raw.decode("utf-8", errors="replace")
        m = re.search(r"^# repo_commit_at_build='([0-9a-f]{40})'$", repro, re.M)
        C.add("reproduce.repo_commit_40hex", bool(m and m.group(1) == COMMIT),
              m.group(1) if m else "missing")
    except Exception as e:
        C.add("reproduce.read", False, repr(e))

    # ---------------- 4. package-report.json truth --------------------------
    report = None
    try:
        report = json.loads((out / "package-report.json").read_text(encoding="utf-8"))
        facts["package_report_sha256"] = sha256_file(out / "package-report.json")
        C.add("report.file_sha256_pin", facts["package_report_sha256"] == PACKAGE_REPORT_SHA,
              facts["package_report_sha256"])
        C.add("report.status_mode", report.get("status") == "ok" and report.get("mode") == "full"
              and report.get("dry_run") is False, f"status={report.get('status')} mode={report.get('mode')} dry_run={report.get('dry_run')}")
        pkg_r = report.get("package", {})
        C.add("report.package_pins",
              pkg_r.get("bytes") == PKG_BYTES and pkg_r.get("sha256") == PKG_SHA
              and pkg_r.get("magic") == "7f434e54"
              and pkg_r.get("name") == "IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg",
              {k: pkg_r.get(k) for k in ("bytes", "sha256", "magic", "name")})
        pv = report.get("validation", {}).get("pkg_validate", {})
        C.add("report.pkg_validate",
              pv.get("exit_code") == 0 and pv.get("ok_checks") == 28 and pv.get("fail_checks") == 0
              and pv.get("ok_types") == {"Hash": 25, "Limit": 1, "Signature": 2}, pv)
        pl = report.get("validation", {}).get("pkg_listentries", {})
        C.add("report.pkg_listentries",
              pl.get("entries") == 14 and pl.get("has_icon0_png") is True and pl.get("has_param_sfo") is True, pl)
        pe = report.get("validation", {}).get("pkg_extract", {})
        C.add("report.pkg_extract",
              pe.get("exit_code") == 0 and pe.get("checked_files") == 421 and pe.get("matched_files") == 421
              and pe.get("mismatches") == [] and pe.get("extract_removed") is False, pe)
        bg = report.get("validation", {}).get("budget", {})
        C.add("report.budget",
              bg.get("compliant") is True and bg.get("total_bytes") == 2563189791
              and bg.get("budget_bytes") == 2684354560 and bg.get("headroom_bytes") == 121164769, bg)
        bm = report.get("validation", {}).get("bundle_manifest", {})
        C.add("report.bundle_manifest",
              bm.get("exit_code") == 0 and str(bm.get("line", "")).startswith("OK ")
              and "packs=10 entries=2681 pack_bytes=2444803422" in str(bm.get("line", ""))
              and "payloads=verified" in str(bm.get("line", "")),
              str(bm.get("line", ""))[:300])
        C.add("report.reference_verified", report.get("validation", {}).get("reference_verified") is True,
              report.get("validation", {}).get("reference_verified"))
        meta = report.get("metadata", {})
        C.add("report.metadata",
              meta.get("content_id") == "IV0000-DGOD00001_00-DRUNKENGODDESS00"
              and meta.get("title_id") == "DGOD00001" and meta.get("title") == "Drunken Goddess Reflux"
              and meta.get("version") == "1.00" and meta.get("category") == "gd"
              and meta.get("app_type") == 1, meta)
        sfo = pkg_r.get("sfo", {})
        C.add("report.sfo_fields",
              sfo.get("fields") == {"APP_VER": "1.00", "CATEGORY": "gd",
                                    "CONTENT_ID": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                                    "TITLE": "Drunken Goddess Reflux", "TITLE_ID": "DGOD00001",
                                    "VERSION": "1.00"}
              and sfo.get("sha256") == "f8b6ad254decbdbdddb9cf96baa23f2a96b72efa62ca31181c2f80a991a5925a",
              sfo)
        app_r = report.get("app", {})
        C.add("report.app_pins",
              app_r.get("elf", {}).get("sha256") == ELF_SHA and app_r.get("elf", {}).get("bytes") == ELF_BYTES
              and app_r.get("eboot", {}).get("sha256") == EBOOT_SHA and app_r.get("eboot", {}).get("bytes") == EBOOT_BYTES
              and app_r.get("fself") == "created-from-elf", app_r)
        bn = report.get("bundle", {})
        C.add("report.bundle_counts",
              bn.get("counts") == {"entries": 2681, "packs": 10, "packed_entries": 2596,
                                   "loose_entries": 85, "loose_hashes_verified": 85}
              and bn.get("lock", {}).get("build_id") == "game-bundle-v2"
              and bn.get("lock", {}).get("sha256") == "f5ca5af289f41f8de6fe01d42ed9aab4cc57afa0f137ca62e98798b58aaf6e43"
              and bn.get("lock", {}).get("complete") is True, bn.get("counts"))
        st = report.get("staging", {})
        C.add("report.staging_summary",
              st.get("file_count") == 423 and st.get("total_bytes") == 2762861862
              and st.get("extra_asset_file_count") == 321 and st.get("extra_asset_total_bytes") == 191388946
              and st.get("asset_file_count") == 96 and st.get("asset_total_bytes") == 2564321471
              and st.get("methods") == {"copy": 0, "hardlink": 417} and st.get("planned") is True,
              {k: st.get(k) for k in ("file_count", "total_bytes", "asset_file_count", "asset_total_bytes",
                                      "extra_asset_file_count", "extra_asset_total_bytes", "methods", "planned")})
        # referenced original logs in out/ must match report hashes
        log_checks = []
        for ref_key, rpath in (("pkg_validate", "full-package.pkg-build.txt"),
                               ("pkg_listentries", "pkg-listentries.txt"),
                               ("pkg_extract", "pkg-extract.log")):
            rr = report.get("validation", {}).get(ref_key, {})
            p = out / rr.get("log", rpath)
            if p.is_file():
                log_checks.append(sha256_file(p) == rr.get("log_sha256"))
            else:
                log_checks.append(False)
        C.add("report.referenced_log_hashes", all(log_checks), log_checks)
        gp = pkg_r.get("gp4", {})
        if (out / "pkg.gp4").is_file():
            C.add("report.gp4",
                  gp.get("bytes") == 53818 and gp.get("sha256") == "5a7e923507cb4799c9a8440f97db4d27e5d89d3f055f06bd983522cb0e54e8b8"
                  and sha256_file(out / "pkg.gp4") == gp.get("sha256"), gp)
        else:
            C.add("report.gp4", False, "pkg.gp4 missing")
    except Exception as e:
        C.add("report.parse", False, repr(e))

    # ---------------- 5. staging.files <-> uroot mapping --------------------
    staging_files = {}
    try:
        st = report["staging"]
        for f in st["files"]:
            staging_files[f["path"]] = f
        C.add("staging.files_count_423", len(st["files"]) == 423 and len(staging_files) == 423, len(staging_files))
        sbytes = sum(int(f["bytes"]) for f in st["files"])
        C.add("staging.total_bytes_sum", sbytes == 2762861862, sbytes)
        extras = st["extras"]
        assets = st["assets"]
        C.add("staging.extras_321_assets_96", len(extras) == 321 and len(assets) == 96,
              f"extras={len(extras)} assets={len(assets)}")
        esum = sum(int(x["bytes"]) for x in extras)
        asum = sum(int(x["bytes"]) for x in assets)
        C.add("staging.extras_assets_bytes", esum == 191388946 and asum == 2564321471,
              f"extras={esum} assets={asum}")
        # extras + assets match files entries
        inconsistent = []
        for x in extras + assets:
            f = staging_files.get(x["path"])
            if not f or int(f["bytes"]) != int(x["bytes"]) or f["sha256"] != x["sha256"]:
                inconsistent.append(x["path"])
        C.add("staging.extras_assets_in_files", not inconsistent, inconsistent[:10])
        from collections import Counter
        ek = Counter(x["kind"] for x in extras)
        ak = Counter(x["kind"] for x in assets)
        C.add("staging.kind_breakdown",
              dict(ek) == {"extra": 314, "shader": 7} and dict(ak) == {"loose": 85, "pack": 10, "manifest": 1},
              {"extras": dict(ek), "assets": dict(ak)})
        top = Counter(f["path"].split("/")[0] for f in st["files"])
        facts["staging_top_counts"] = dict(top)
        C.add("staging.top_counts",
              dict(top) == {"analysis": 184, "assets": 104, "movies": 86, "data": 43,
                            "sce_sys": 3, "sce_module": 2, "eboot.bin": 1}, dict(top))
        # uroot mapping
        uroot_mismatch = []
        for rel, (sz, sh) in ufiles.items():
            if rel == "sce_sys/keystone":
                continue
            f = staging_files.get(rel)
            if not f:
                uroot_mismatch.append(("not_in_staging", rel))
            elif int(f["bytes"]) != sz or f["sha256"] != sh:
                uroot_mismatch.append(("mismatch", rel, f["bytes"], sz, f["sha256"][:8], sh[:8]))
        missing_from_uroot = sorted(set(staging_files) - set(ufiles))
        C.add("staging.uroot_421_match", not uroot_mismatch and len(uroot_mismatch) == 0,
              {"mismatches": uroot_mismatch[:10], "count": len(uroot_mismatch)})
        C.add("staging.header_vs_keystone_only",
              missing_from_uroot == ["sce_sys/icon0.png", "sce_sys/param.sfo"]
              and set(ufiles) - set(staging_files) == {"sce_sys/keystone"},
              {"staging_not_in_uroot": missing_from_uroot, "uroot_extra": sorted(set(ufiles) - set(staging_files))})
        # extras all present in uroot and match
        extras_bad = [x["path"] for x in extras if ufiles.get(x["path"]) != (int(x["bytes"]), x["sha256"])]
        C.add("extras.all_321_in_uroot_match", not extras_bad, extras_bad[:10])
        facts["extras_top_counts"] = dict(Counter(x["path"].split("/")[0] for x in extras))
        facts["extras_total_bytes"] = esum
        facts["assets_total_bytes"] = asum
    except Exception as e:
        C.add("staging.mapping", False, repr(e))

    # ---------------- 6. boot pins -----------------------------------------
    for rel, (sz, sh) in BOOT_PINS.items():
        C.add("boot_pin." + rel, ufiles.get(rel) == (sz, sh), ufiles.get(rel))

    # ---------------- 7. uniform720 prepared manifests + 85 movies ---------
    mpaths = ["analysis/video/prepared_movies_manifest.json",
              "assets/prepared_movies_manifest.json",
              "movies/prepared_movies_manifest.json"]
    try:
        mbytes = []
        for mp in mpaths:
            p = uroot / mp
            mbytes.append(p.read_bytes())
        msha = hashlib.sha256(mbytes[0]).hexdigest()
        facts["prepared_manifest"] = {"sha256": msha, "bytes": len(mbytes[0]),
                                      "copies_identical": all(b == mbytes[0] for b in mbytes)}
        C.add("movies.manifest_3copies_370f53cf",
              len(mbytes[0]) == MANIFEST_BYTES and msha == MANIFEST_SHA
              and all(hashlib.sha256(b).hexdigest() == MANIFEST_SHA for b in mbytes),
              facts["prepared_manifest"])
        man = json.loads(mbytes[0].decode("utf-8"))
        C.add("movies.schema_policy",
              man.get("schema") == "dgps4.prepared-movies.v1" and man.get("policy") == "uniform720", man.get("schema"))
        sm = man.get("summary", {})
        C.add("movies.summary",
              sm.get("inputs") == 85 and sm.get("outputs") == 85 and sm.get("passed") == 85 and sm.get("failed") == 0
              and sm.get("actions") == {"transcode": 85} and sm.get("output_bytes") == 118386369
              and sm.get("output_resolutions") == {"1280x720": 85}
              and sm.get("output_video_profiles") == {"High@L4.0": 85}
              and sm.get("input_audio_tracks") == 84 and sm.get("input_bytes") == 484012981
              and all(v == 85 for v in sm.get("checks", {}).values()) and len(sm.get("checks", {})) == 8,
              sm)
        src = man.get("source_manifest", {})
        C.add("movies.source_manifest_pin",
              src.get("sha256") == "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
              and src.get("videos") == 85, src)
        videos = man.get("videos", [])
        C.add("movies.videos_len_85", len(videos) == 85, len(videos))
        pd = hashlib.sha256()
        videos_bad = []
        total_out = 0
        mp4_bad = []
        for i, v in enumerate(sorted(videos, key=lambda x: x["index"])):
            outv = v.get("output", {})
            idx = v.get("index")
            act = v.get("action")
            inp = v.get("input", {})
            if idx != i or v.get("ok") is not True or v.get("errors") not in ([], None):
                videos_bad.append((i, "meta"))
            exp_rel = f"movies/movie_{i:02d}.mp4"
            exp_app0 = f"/app0/movies/movie_{i:02d}.mp4"
            if v.get("output_relpath") != exp_rel or v.get("app0_path") != exp_app0:
                videos_bad.append((i, "paths"))
            if act != "transcode" or outv.get("width") != 1280 or outv.get("height") != 720:
                videos_bad.append((i, "action_or_dim"))
            if outv.get("faststart") is not True or outv.get("has_ctts") is not False:
                videos_bad.append((i, "faststart_ctts"))
            b = outv.get("bytes")
            s = outv.get("sha256")
            if not isinstance(b, int) or not isinstance(s, str) or len(s) != 64:
                videos_bad.append((i, "fields"))
                continue
            total_out += b
            # movies copy
            if ufiles.get(exp_rel) != (b, s):
                videos_bad.append((i, "movies_mismatch", ufiles.get(exp_rel), b, s))
            # assets/video loose copy
            loose_rel = f"assets/video/movie_{i:02d}.mp4"
            if ufiles.get(loose_rel) != (b, s):
                videos_bad.append((i, "assets_video_mismatch", ufiles.get(loose_rel), b, s))
            # MP4 structure
            try:
                types, w, h = mp4_info(uroot / exp_rel)
                if types != outv.get("top_level_boxes"):
                    mp4_bad.append((i, "boxes", types, outv.get("top_level_boxes")))
                if (w, h) != (1280, 720):
                    mp4_bad.append((i, "tkhd", w, h))
            except Exception as e:
                mp4_bad.append((i, "parse_error", repr(e)))
            pd.update(f"{idx}\t{act}\t{inp.get('sha256')}\t{s}\t{b}\n".encode("ascii"))
        C.add("movies.all_85_files_match", not videos_bad, videos_bad[:10])
        C.add("movies.total_output_bytes", total_out == 118386369, total_out)
        C.add("movies.all_85_mp4_structure_1280x720", not mp4_bad, mp4_bad[:10])
        pack_digest = pd.hexdigest()
        facts["pack_digest_sha256"] = pack_digest
        C.add("movies.pack_digest_recomputed",
              pack_digest == PACK_DIGEST and sm.get("pack_digest_sha256") == PACK_DIGEST, pack_digest)
        # directory exact file sets
        movies_dir = sorted(p.name for p in (uroot / "movies").iterdir() if p.is_file())
        av_dir = sorted(p.name for p in (uroot / "assets" / "video").iterdir() if p.is_file())
        C.add("movies.dir_counts_86_and_assets_video_85",
              len(movies_dir) == 86 and len(av_dir) == 85
              and movies_dir[-1] == "prepared_movies_manifest.json"
              and set(av_dir) == {f"movie_{i:02d}.mp4" for i in range(85)},
              {"movies_dir": len(movies_dir), "assets_video": len(av_dir)})
    except Exception as e:
        C.add("movies.parse", False, repr(e))

    # ---------------- 8. 7 GNM shaders + manifest --------------------------
    try:
        sdir = uroot / "assets" / "shaders"
        sfiles = sorted(p.name for p in sdir.iterdir() if p.is_file())
        C.add("shaders.exact_7_files", sfiles == sorted(SHADER_PINS), sfiles)
        shader_entries = []
        shader_bad = []
        for name in sorted(SHADER_PINS):
            p = sdir / name
            data = p.read_bytes()
            esz, esh = SHADER_PINS[name]
            if len(data) != esz or hashlib.sha256(data).hexdigest() != esh:
                shader_bad.append((name, "pin", len(data), hashlib.sha256(data).hexdigest()[:12]))
            try:
                entry = validate_shader_bytes(name, data, SHADER_STAGE[name], 1)
                shader_entries.append(entry)
                if entry["sha256"] != esh or entry["size"] != esz:
                    shader_bad.append((name, "validated_pin"))
            except Exception as e:
                shader_bad.append((name, "validate", str(e)))
        C.add("shaders.pins_and_validate_sb", not shader_bad, shader_bad[:10])
        manifest_obj = {"schema": 1, "target": "base", "gnm_target_mode": 1, "shaders": shader_entries}
        mtext_lf = json.dumps(manifest_obj, indent=2) + "\n"
        lf_sha = hashlib.sha256(mtext_lf.encode("utf-8")).hexdigest()
        crlf_sha = hashlib.sha256(mtext_lf.replace("\n", "\r\n").encode("utf-8")).hexdigest()
        facts["shader_manifest"] = {"lf_sha256": lf_sha, "crlf_sha256": crlf_sha,
                                    "entries": len(shader_entries)}
        C.add("shaders.manifest_lf_hash", lf_sha == SHADER_MANIFEST_LF, lf_sha)
        C.add("shaders.manifest_crlf_8cfd506e", crlf_sha == SHADER_MANIFEST_CRLF, crlf_sha)
    except Exception as e:
        C.add("shaders.parse", False, repr(e))

    # ---------------- 9. bundle asset manifest + packs + loose assets -------
    try:
        am_p = uroot / "assets" / "manifest.json"
        am_bytes = am_p.read_bytes()
        am_sha = hashlib.sha256(am_bytes).hexdigest()
        C.add("bundle.manifest_pin",
              len(am_bytes) == BUNDLE_MANIFEST_BYTES and am_sha == BUNDLE_MANIFEST_SHA,
              {"bytes": len(am_bytes), "sha256": am_sha})
        am = json.loads(am_bytes.decode("utf-8"))
        C.add("bundle.schema_build",
              am.get("schema") == "dg.asset-manifest/1" and am.get("build_id") == "game-bundle-v2"
              and am.get("asset_root") == "/app0/assets", f"{am.get('schema')} {am.get('build_id')}")
        packs = am.get("packs", [])
        entries = am.get("entries", [])
        C.add("bundle.counts",
              len(packs) == 10 and len(entries) == 2681,
              f"packs={len(packs)} entries={len(entries)}")
        pack_bad = []
        pack_bytes_sum = 0
        pack_ids = set()
        for pk in packs:
            pack_ids.add(pk["id"])
            rel = "assets/" + pk["path"]
            pack_bytes_sum += int(pk["bytes"])
            if ufiles.get(rel) != (int(pk["bytes"]), pk["sha256"]):
                pack_bad.append((rel, ufiles.get(rel), pk["bytes"], pk["sha256"][:12]))
        C.add("bundle.10_packs_match",
              not pack_bad and pack_bytes_sum == 2444803422, {"bad": pack_bad[:5], "bytes": pack_bytes_sum})
        loose = [e for e in entries if e.get("storage") == "loose"]
        packed = [e for e in entries if e.get("storage") == "pack"]
        loose_bad = []
        loose_bytes = 0
        loose_by_path = {}
        for e in loose:
            rel = "assets/" + e["path"]
            loose_bytes += int(e["size"])
            loose_by_path[e["path"]] = (int(e["size"]), e["sha256"])
            if ufiles.get(rel) != (int(e["size"]), e["sha256"]):
                loose_bad.append((rel, ufiles.get(rel), e["size"], e["sha256"][:12]))
        C.add("bundle.loose_85_match",
              len(loose) == 85 and len(packed) == 2596 and loose_bytes == 118386369 and not loose_bad,
              {"loose": len(loose), "packed": len(packed), "bytes": loose_bytes, "bad": loose_bad[:5]})
        total_bundle = pack_bytes_sum + loose_bytes
        C.add("bundle.total_bytes", total_bundle == 2563189791, total_bundle)
        # asset entries structural sanity
        paths = [e["path"] for e in entries]
        dup = len(paths) - len(set(paths))
        bad_packed = 0
        bad_meta = 0
        for e in packed:
            if e.get("pack") not in pack_ids:
                bad_packed += 1
            if not (isinstance(e.get("offset"), int) and isinstance(e.get("size"), int) and e["offset"] >= 0 and e["size"] >= 0):
                bad_packed += 1
            if e.get("align") not in (1, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536):
                bad_meta += 1
        C.add("bundle.entries_structural",
              dup == 0 and bad_packed == 0 and bad_meta == 0 and
              all(e.get("storage") in ("pack", "loose") for e in entries),
              {"dups": dup, "bad_packed": bad_packed, "bad_meta": bad_meta})
        # loose paths vs prepared videos
        exp_loose = {f"video/movie_{i:02d}.mp4" for i in range(85)}
        C.add("bundle.loose_matches_prepared_names", set(loose_by_path) == exp_loose,
              len(set(loose_by_path) & exp_loose))
        # assets dir exact count 104
        asset_files = [p.relative_to(uroot / "assets").as_posix() for p in (uroot / "assets").rglob("*") if p.is_file()]
        C.add("assets.dir_files_104", len(asset_files) == 104, len(asset_files))
    except Exception as e:
        C.add("bundle.parse", False, repr(e))

    # ---------------- 10. payload sources vs 5ad3c14a ----------------------
    try:
        exp_src = json.loads(Path(args.expected_sources).read_text(encoding="utf-8"))
        # 47 generated font-atlas r8 pages are content-addressed by the tracked,
        # committed manifest analysis/fonts/font_atlas_manifest.json (5ad3c14a).
        fam_rel = "analysis/fonts/font_atlas_manifest.json"
        fam_exp = exp_src.get(fam_rel)
        fam_bytes = (uroot / fam_rel).read_bytes()
        fam = json.loads(fam_bytes.decode("utf-8"))
        pages = fam.get("pages", [])
        atlas_bad = []
        atlas_generated = []
        for pg in pages:
            rel = "analysis/fonts/atlas/" + pg["file"]
            got = ufiles.get(rel)
            if got != (int(pg["bytes"]), pg["sha256"]):
                atlas_bad.append((rel, got, pg["bytes"], pg["sha256"][:12]))
            else:
                atlas_generated.append(rel)
        atlas_dir_files = sorted(
            p.relative_to(uroot).as_posix() for p in (uroot / "analysis/fonts/atlas").rglob("*") if p.is_file())
        fam_ok = (fam_exp is not None and fam_exp["bytes"] == len(fam_bytes)
                  and fam_exp["sha256"] == hashlib.sha256(fam_bytes).hexdigest()
                  and fam.get("schema") == "dg.font-atlas/1"
                  and fam.get("page_count") == 47 and len(pages) == 47
                  and fam.get("total_page_bytes") == 49283072
                  and all(pg.get("width") == 1024 and pg.get("height") == 1024 and pg.get("pixel_format") == "r8" for pg in pages)
                  and not atlas_bad
                  and atlas_dir_files == sorted(atlas_generated))
        facts["font_atlas_derived"] = {
            "manifest": fam_rel, "manifest_bytes": len(fam_bytes),
            "manifest_sha256": hashlib.sha256(fam_bytes).hexdigest(),
            "pages": len(pages), "total_page_bytes": fam.get("total_page_bytes"),
            "all_pages_match_manifest": not atlas_bad, "bad": atlas_bad[:5],
        }
        C.add("payload.font_atlas_47_pages_match_tracked_manifest", fam_ok, facts["font_atlas_derived"])
        matched = 0
        mismatched = []
        regenerated = []
        for rel, (sz, sh) in sorted(ufiles.items()):
            if not (rel.startswith("analysis/") or rel.startswith("data/")):
                continue
            if rel == "analysis/video/prepared_movies_manifest.json":
                regenerated.append((rel, sh))
                continue
            if rel in atlas_generated:
                continue
            exp = exp_src.get(rel)
            if not exp:
                mismatched.append((rel, "not_in_5ad3c14a"))
            elif exp["bytes"] != sz or exp["sha256"] != sh:
                mismatched.append((rel, "differs", exp["bytes"], sz, exp["sha256"][:10], sh[:10]))
            else:
                matched += 1
        n_analysis = sum(1 for r in ufiles if r.startswith("analysis/"))
        n_data = sum(1 for r in ufiles if r.startswith("data/"))
        facts["payload_source_identity"] = {
            "analysis_files": n_analysis, "data_files": n_data, "matched_5ad3c14a": matched,
            "derived_from_tracked_manifest": len(atlas_generated),
            "regenerated": regenerated, "mismatched": mismatched[:10]}
        C.add("payload.sources_match_5ad3c14a_or_derived_from_tracked_manifest",
              not mismatched and matched == 179 and n_analysis == 184 and n_data == 43
              and len(atlas_generated) == 47
              and regenerated == [("analysis/video/prepared_movies_manifest.json", MANIFEST_SHA)],
              facts["payload_source_identity"])
    except Exception as e:
        C.add("payload.sources", False, repr(e))

    # ---------------- 11. tree provenance vs 5ad3c14a ----------------------
    try:
        tracked = {}
        for line in Path(args.tracked_tsv).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            blob, size, path = line.split("\t", 2)
            tracked[path] = (blob, int(size))
        present = {}
        if tree.is_dir():
            for root, dirs, files in os.walk(tree):
                for fn in files:
                    p = Path(root) / fn
                    rel = p.relative_to(tree).as_posix()
                    present[rel] = p
        missing = sorted(set(tracked) - set(present))
        extra = sorted(set(present) - set(tracked))
        same = 0
        differ = []
        for rel, p in present.items():
            if rel not in tracked:
                continue
            blob, size = git_blob_file(p)
            if blob == tracked[rel][0] and size == tracked[rel][1]:
                same += 1
            else:
                differ.append(rel)
        # extra tree files that are NOT in 5ad3c14a must never enter the package
        extra_in_payload = sorted(set(extra) & set(ufiles))
        facts["build_tree_vs_5ad3c14a"] = {
            "tracked": len(tracked), "present_tracked": len([p for p in present if p in tracked]),
            "present_total": len(present), "missing": len(missing),
            "extra": extra, "same": same, "differ": len(differ),
            "differ_sample": differ[:10], "missing_sample": missing[:10],
            "extra_in_payload": extra_in_payload}
        # NOTE: the a44 build tree is a partial older snapshot (not an exact
        # 5ad3c14a checkout).  The authoritative shipped-source proof is the
        # per-file payload identity check above; the tree only contributes
        # shaders/bundle/final_inputs/runtime_inputs sources which are pinned
        # directly in staging.  We gate only that no stale tree extra ever
        # enters the payload, and record the rest as provenance facts.
        C.add("provenance.stale_tree_extras_not_in_payload", not extra_in_payload,
              {"extra": extra, "in_payload": extra_in_payload})
    except Exception as e:
        C.add("provenance.tree", False, repr(e))

    # ---------------- 12. ELF tokens / headers -----------------------------
    try:
        if not elf:
            raise ValueError("no elf")
        forbidden = [b"C:/", b"C:\\", b"Program Files", b"\\Users\\", b"/c/", b"dgps4-", b"D:/"]
        counts = {tok.decode("latin1"): elf.count(tok) for tok in forbidden}
        nd = b"/app0/assets/shaders"
        idx = elf.find(nd)
        standalone = idx >= 0 and elf[idx - 1] == 0 and elf[idx + len(nd)] == 0 and elf.count(nd) == 1
        facts["elf_tokens"] = {"forbidden": counts, "shader_literal_count": elf.count(nd),
                               "shader_nul_wrapped": standalone,
                               "DG_PS4_SHADER_DIR": elf.count(b"DG_PS4_SHADER_DIR")}
        C.add("elf.no_host_path_tokens", all(v == 0 for v in counts.values()), counts)
        C.add("elf.shader_default_clean",
              standalone and elf.count(b"DG_PS4_SHADER_DIR") == 1,
              {"shader_count": elf.count(nd), "nul": standalone, "macro": elf.count(b"DG_PS4_SHADER_DIR")})
        e_magic = elf[:4].hex()
        e_type = struct.unpack_from("<H", elf, 16)[0]
        e_machine = struct.unpack_from("<H", elf, 18)[0]
        e_entry, e_phoff, e_shoff = struct.unpack_from("<QQQ", elf, 24)
        e_phentsize, e_phnum, e_shentsize, e_shnum = struct.unpack_from("<HHHH", elf, 54)
        phdrs = [struct.unpack_from("<IIQQQQQQ", elf, e_phoff + i * e_phentsize) for i in range(e_phnum)]
        loads = [p for p in phdrs if p[0] == 1]
        # NEEDED
        shs = [struct.unpack_from("<IIQQQQIIQQ", elf, e_shoff + i * e_shentsize) for i in range(e_shnum)]
        shstr = elf[shs[struct.unpack_from("<H", elf, 62)[0]][4]:][:shs[struct.unpack_from("<H", elf, 62)[0]][5]]
        sec = {shstr[s[0]:].split(b"\0", 1)[0].decode("latin1"): i for i, s in enumerate(shs)}
        dyn = shs[sec[".dynamic"]]
        dynstr = shs[sec[".dynstr"]]
        ds = elf[dynstr[4]:dynstr[4] + dynstr[5]]
        needed = []
        pos = dyn[4]
        while pos < dyn[4] + dyn[5]:
            tag, val = struct.unpack_from("<qQ", elf, pos)
            pos += 16
            if tag == 0:
                break
            if tag == 1:
                needed.append(ds[val:].split(b"\0", 1)[0].decode("latin1"))
        facts["elf_header"] = {"magic": e_magic, "type": e_type, "machine": e_machine, "entry": hex(e_entry),
                               "phnum": e_phnum, "shnum": e_shnum, "loads": [
                                   {"off": hex(p[2]), "filesz": p[5], "memsz": p[6]} for p in loads],
                               "needed": needed}
        C.add("elf.header_pin",
              e_magic == "7f454c46" and e_type == 3 and e_machine == 62 and e_entry == 0xb9b98
              and e_phnum == 9 and e_shnum == 562 and len(loads) == 4,
              facts["elf_header"])
        C.add("elf.needed_libs",
              needed == ["libkernel.so", "libScePad.so", "libSceAudioOut.so", "libSceUserService.so",
                         "libSceGnmDriver.so", "libSceVideoOut.so"], needed)
    except Exception as e:
        C.add("elf.parse", False, repr(e))

    # ---------------- 13. exact SELF/eboot embedded ELF proof --------------
    try:
        if not eboot or not oelf or not elf:
            raise ValueError("missing binaries")
        C.add("self.magic", eboot[:4].hex() == "4f153d1d", eboot[:4].hex())
        version, mode, endian, attribs = eboot[4], eboot[5], eboot[6], eboot[7]
        key_type, header_size, meta_size, file_size, num_entries, flags = struct.unpack_from("<I2HQ2H", eboot, 8)
        C.add("self.header_fields",
              (version, mode, endian, attribs, key_type, header_size, meta_size, file_size, num_entries, flags)
              == (0, 1, 1, 0x12, 0x101, 0x3d0, 0x3d0, EBOOT_BYTES, 8, 0x22),
              dict(version=version, mode=mode, endian=endian, attribs=hex(attribs), key_type=hex(key_type),
                   header_size=hex(header_size), meta_size=hex(meta_size), file_size=file_size,
                   num_entries=num_entries, flags=hex(flags)))
        entries = []
        for i in range(num_entries):
            props, off, fsz, msz = struct.unpack_from("<4Q", eboot, 32 + 32 * i)
            entries.append((props, off, fsz, msz))
        expected_entries = [
            (0x110004, 0x7a0, 12704, 12704),
            (0x2804, 0x3940, 6504448, 6504448),
            (0x310004, 0x637940, 288, 288),
            (0x102804, 0x637a60, 147456, 147456),
            (0x510004, 0x65ba60, 32, 32),
            (0x202804, 0x65ba80, 1112, 1112),
            (0x710004, 0x65bee0, 480, 480),
            (0x802804, 0x65c0c0, 235760, 235760),
        ]
        C.add("self.entry_table", entries == expected_entries,
              [tuple(hex(x) if j < 2 else x for j, x in enumerate(e)) for e in entries])
        # digest pair sizes = ceil(nblocks/0x4000)*32
        pair_ok = True
        for di in range(4):
            data_sz = entries[2 * di + 1][2]
            nblocks = (data_sz + 0x3FFF) // 0x4000
            if entries[2 * di][2] != nblocks * 32:
                pair_ok = False
        C.add("self.digest_table_sizes", pair_ok, "4 pairs")
        e_phoff = struct.unpack_from("<Q", elf, 32)[0]
        e_phentsize = struct.unpack_from("<H", elf, 54)[0]
        e_phnum = struct.unpack_from("<H", elf, 56)[0]
        phdrs = [struct.unpack_from("<IIQQQQQQ", elf, e_phoff + i * e_phentsize) for i in range(e_phnum)]
        loads = [p for p in phdrs if p[0] == 1]
        paid, ptype, appv, fwv, digest = struct.unpack_from("<4Q32s", eboot, 0x360)
        oelf_sha = hashlib.sha256(oelf).hexdigest()
        facts["self_exinfo"] = {"paid": hex(paid), "ptype": ptype, "app_ver": appv, "fw_ver": fwv,
                                "digest": digest.hex(), "oelf_sha256": oelf_sha}
        C.add("self.exinfo_digest_is_oelf",
              paid == 0x3800000000000011 and ptype == 1 and appv == 0 and fwv == 0
              and digest.hex() == oelf_sha and oelf_sha == OELF_SHA,
              facts["self_exinfo"])
        C.add("self.npdrm_block", eboot[0x3a0:0x3a2] == bytes([3, 0]), eboot[0x3a0:0x3c0].hex())
        hdr_len = e_phoff + e_phnum * e_phentsize
        embedded_hdr = eboot[0x120:0x120 + hdr_len]
        C.add("self.embedded_oelf_header_0x120", embedded_hdr == oelf[:hdr_len] and hdr_len == 568,
              {"hdr_len": hdr_len, "match": embedded_hdr == oelf[:hdr_len]})
        seg_ok = {
            "entry1_oelf_4000_638000": eboot[entries[1][1]:entries[1][1] + entries[1][2]] == oelf[0x4000:0x638000],
            "entry3_oelf_638000_65c000": eboot[entries[3][1]:entries[3][1] + entries[3][2]] == oelf[0x638000:0x65c000],
            "entry5_oelf_65c000_65c458": eboot[entries[5][1]:entries[5][1] + entries[5][2]] == oelf[0x65c000:0x65c458],
            "entry7_oelf_tail": eboot[entries[7][1]:entries[7][1] + entries[7][2]] == oelf[len(elf):],
            "oelf_len_elf_plus_235760": len(oelf) - len(elf) == 235760,
            "tail_magic": oelf[len(elf):len(elf) + 19] == b"OPENORBIS-HOMEBREW\x00",
        }
        C.add("self.embedded_oelf_segments", all(seg_ok.values()), seg_ok)
        # vs original ELF a1b86d9f
        e1 = eboot[entries[1][1]:entries[1][1] + entries[1][2]]
        e3 = eboot[entries[3][1]:entries[3][1] + entries[3][2]]
        e5 = eboot[entries[5][1]:entries[5][1] + entries[5][2]]
        C.add("self.embedded_matches_elf_code_data",
              e1 == elf[0x4000:0x638000] and e3 == elf[0x638000:0x65c000],
              {"entry1_elf_4000_638000": e1 == elf[0x4000:0x638000],
               "entry3_elf_638000_65c000": e3 == elf[0x638000:0x65c000]})
        e5o = oelf[0x65c000:0x65c458]
        e5e = elf[0x65c000:0x65c458]
        e5_diffs = [i for i in range(len(e5o)) if e5o[i] != e5e[i]]
        C.add("self.entry5_elf_only_4byte_param_patch",
              e5_diffs == [0x10, 0x11, 0x12, 0x13] and e5e[0x10:0x14] == bytes([0x01, 0x81, 0x50, 0x04])
              and e5o[0x10:0x14] == bytes([0x51, 0x00, 0x00, 0x01]),
              {"diff_offsets": [hex(x) for x in e5_diffs], "elf": e5e[0x10:0x14].hex(), "oelf": e5o[0x10:0x14].hex()})
        # all 4 PT_LOAD covered by concatenated entries 1+3+5 range [0x4000, 0x65c458)
        concat = e1 + e3 + e5
        concat_ok = concat == oelf[0x4000:0x65c000 + len(e5)] and len(concat) == 0x65c458 - 0x4000
        loads_ok = all(p[2] >= 0x4000 and p[2] + p[5] <= 0x65c458 for p in loads)
        C.add("self.all_pt_load_segments_embedded",
              concat_ok and loads_ok and len(loads) == 4,
              {"concat_len": len(concat), "expected_len": 0x65c458 - 0x4000,
               "loads_end": [hex(p[2] + p[5]) for p in loads]})
        # ELF vs oelf diff characterization
        n = min(len(elf), len(oelf))
        diffs = [i for i in range(n) if elf[i] != oelf[i]]
        allowed = lambda i: (i < 0x238) or (0x65c010 <= i <= 0x65c013) or (0x829da8 <= i <= 0x829db9)
        bad_diffs = [i for i in diffs if not allowed(i)]
        facts["elf_oelf_diffs"] = {"count": len(diffs), "unexpected": [hex(x) for x in bad_diffs[:20]]}
        C.add("self.oelf_is_create_fself_of_elf", not bad_diffs, facts["elf_oelf_diffs"])
        # eboot benign host token + clean shader literal
        cpos = eboot.find(b"C:/")
        ctx = eboot[cpos - 22:cpos + 1 + len(b"C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf")]
        benign = (eboot.count(b"C:/") == 1 and
                  b"C:/dgps4-a30/work/p93_a44_final_p95p87/out/drunken_goddess.elf\x00" in eboot
                  and eboot.count(b"Program Files") == 0 and eboot.count(b"/c/") == 0
                  and eboot.count(b"\\Users\\") == 0)
        C.add("eboot.only_benign_create_fself_input_path", benign,
              {"C:/_count": eboot.count(b"C:/"), "Program Files": eboot.count(b"Program Files")})
        nd = b"/app0/assets/shaders"
        sidx = eboot.find(nd)
        C.add("eboot.shader_default_clean",
              sidx >= 0 and eboot[sidx - 1] == 0 and eboot[sidx + len(nd)] == 0
              and eboot.count(nd) == 1 and eboot.count(b"DG_PS4_SHADER_DIR") == 1,
              {"count": eboot.count(nd), "macro": eboot.count(b"DG_PS4_SHADER_DIR")})
    except Exception as e:
        C.add("self.parse", False, repr(e))

    # ---------------- finalize ---------------------------------------------
    passed = sum(1 for c in C.checks if c["ok"])
    failed = len(C.checks) - passed
    result = {
        "verifier": "agent-42 verify_final_a42.py",
        "verdict": "PASS" if failed == 0 else "FAIL",
        "checks_total": len(C.checks),
        "passed": passed,
        "failed": failed,
        "failures": [c for c in C.checks if not c["ok"]],
        "checks": C.checks,
        "facts": facts,
        "inputs": {
            "pkg": str(pkg), "out_dir": str(out), "uroot": str(uroot),
            "tree": str(tree), "work_dir": str(work),
        },
    }
    Path(args.json_out).write_text(json.dumps(result, indent=2, sort_keys=False), encoding="utf-8")
    print(json.dumps({"verdict": result["verdict"], "checks_total": len(C.checks),
                      "passed": passed, "failed": failed,
                      "failures": [c["name"] for c in C.checks if not c["ok"]]}, indent=2))
    for c in C.checks:
        if not c["ok"]:
            print("FAIL:", c["name"], "=>", c["detail"])
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
