#!/usr/bin/env python3
"""P93-21 independent staging/hash audit for the Drunken Goddess Reflux PS4 PKG.

Agent-28 helper tool.  It re-derives every staging/hash claim from the shipped
artifact bytes (PKG, PkgTool extraction, raw ELF, PkgTool entries, metadata) and
compares them against pins that were gathered independently from:

* the repository at source commit 5ad3c14a (boot pins, bundle SHA256SUMS,
  tracked extra files),
* agent-30's staging source inputs (runtime_inputs extras + shader dir),
* agent-12's committed canonical uniform720 manifest,

The builder's package-report.json / build-info.txt are only used as a
*consistency cross-check* against the measured bytes, never as the primary
source of truth.

Exit code 0 = PASS (every registered check passed), 1 = FAIL.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import struct
import sys
from datetime import datetime, timezone

SCHEMA = "dgps4.p93.agent28.staging-audit/1"
CHUNK = 4 * 1024 * 1024


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> tuple[int, str]:
    h = hashlib.sha256()
    n = 0
    with path.open("rb") as fh:
        while True:
            b = fh.read(CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
    return n, h.hexdigest()


def add(checks: list, cid: str, ok: bool, detail, data=None) -> bool:
    entry = {"id": cid, "ok": bool(ok), "detail": detail}
    if data is not None:
        entry["data"] = data
    checks.append(entry)
    return bool(ok)


# --------------------------------------------------------------------------
# Minimal independent MP4 (ISO BMFF) probe used to confirm uniform720 output
# --------------------------------------------------------------------------
def _iter_boxes(buf: bytes, start: int, end: int):
    off = start
    while off + 8 <= end:
        size = struct.unpack_from(">I", buf, off)[0]
        typ = buf[off + 4:off + 8].decode("latin1")
        hdr = 8
        if size == 1:
            if off + 16 > end:
                break
            size = struct.unpack_from(">Q", buf, off + 8)[0]
            hdr = 16
        elif size == 0:
            size = end - off
        if size < hdr or off + size > end:
            break
        yield typ, off + hdr, off + size
        off += size


def _children(buf: bytes, box):
    typ, pstart, pend = box
    return list(_iter_boxes(buf, pstart, pend))


def mp4_probe(buf: bytes) -> dict:
    """Independent parser: dims (tkhd), faststart, ctts, codec tags."""
    top = list(_iter_boxes(buf, 0, len(buf)))
    top_types = [t for t, _, _ in top]
    info = {
        "top_types": top_types,
        "moov_before_mdat": ("moov" in top_types and "mdat" in top_types and
                             top_types.index("moov") < top_types.index("mdat")),
        "has_ftyp": "ftyp" in top_types,
        "ctts_found": False,
        "tkhd_dims": [],
        "stsd_formats": [],
        "parse_ok": False,
    }
    moov = next((b for b in top if b[0] == "moov"), None)
    if moov is None:
        return info
    for b in _children(buf, moov):
        if b[0] != "trak":
            continue
        w = h = 0
        for c in _children(buf, b):
            if c[0] == "tkhd":
                payload = buf[c[1]:c[2]]
                if len(payload) >= 8:
                    w = struct.unpack_from(">I", payload, len(payload) - 8)[0]
                    h = struct.unpack_from(">I", payload, len(payload) - 4)[0]
                    w = (w >> 16) & 0xFFFF
                    h = (h >> 16) & 0xFFFF
            if c[0] == "mdia":
                for d in _children(buf, c):
                    if d[0] != "minf":
                        continue
                    for e in _children(buf, d):
                        if e[0] != "stbl":
                            continue
                        for f in _children(buf, e):
                            if f[0] == "ctts":
                                info["ctts_found"] = True
                            if f[0] == "stsd":
                                p = buf[f[1]:f[2]]
                                if len(p) >= 8:
                                    cnt = struct.unpack_from(">I", p, 4)[0]
                                    o = 8
                                    for _ in range(cnt):
                                        if o + 8 > len(p):
                                            break
                                        sz = struct.unpack_from(">I", p, o)[0]
                                        fmt = p[o + 4:o + 8].decode("latin1")
                                        info["stsd_formats"].append(fmt)
                                        if sz < 8:
                                            break
                                        o += sz
        info["tkhd_dims"].append([w, h])
    info["parse_ok"] = True
    return info


# --------------------------------------------------------------------------
# Shader binary validation (independent re-implementation of the PS4 GNM
# .sb structural checks + manifest format pinned by validate_sb.py, so the
# 7 staged .sb files can be checked without importing builder code).
# --------------------------------------------------------------------------
CRC32_TABLE = []
for _i in range(256):
    _c = _i
    for _b in range(8):
        _c = (_c >> 1) ^ (0xEDB88320 if (_c & 1) else 0)
    CRC32_TABLE.append(_c)


def ps4_crc32(data: bytes) -> int:
    crc = 0xFFFFFFFF
    for byte in data:
        idx = (byte ^ crc) & 0xFF
        if idx < 0xE0:
            idx = idx + ((((idx - idx // 7) >> 1) + idx // 7) >> 2) * -6
        else:
            idx = 0
        crc = CRC32_TABLE[idx] ^ (crc >> 8)
    return (~crc) & 0xFFFFFFFF


STAGE_BY_SUFFIX = {".vert.sb": 1, ".frag.sb": 2, ".geom.sb": 3, ".comp.sb": 4, ".tesc.sb": 7}
REQUIRED_SHADER_TYPES = {
    "clear.frag.sb": 2, "dg_2d.vert.sb": 1, "dg_2d.frag.sb": 2,
    "tri_static.vert.sb": 1, "tri_static.frag.sb": 2,
}
SHADER_FIELDS = ("file", "size", "sha256", "pssl_version", "pssl_codesize", "gnm_type",
                 "gnm_target", "gcn_code_size", "orbshdr_offset", "num_input_usage_slots",
                 "shader_hash", "crc32")


def validate_sb_one(name: str, data: bytes, target: int = 1) -> dict:
    if len(data) < 0x24 + 0x10 + 0x1C:
        raise ValueError(f"{name}: too small ({len(data)} bytes)")
    vermajor, verminor = data[0], data[1]
    pssl_codesize = struct.unpack_from("<I", data, 16)[0]
    if verminor != 4:
        raise ValueError(f"{name}: PSSL version minor {verminor} != 4")
    if data[13] != 1:
        raise ValueError(f"{name}: PSSL code type {data[13]} != 1 (ISA)")
    gnm_off = 0x24
    magic = struct.unpack_from("<I", data, gnm_off)[0]
    if magic != 0x72646853:
        raise ValueError(f"{name}: GNM magic 0x{magic:08x} != 0x72646853")
    gnm_type = data[gnm_off + 8]
    expected_type = REQUIRED_SHADER_TYPES.get(name) or STAGE_BY_SUFFIX.get(
        next((s for s in STAGE_BY_SUFFIX if name.endswith(s)), ""), 0)
    if gnm_type != expected_type:
        raise ValueError(f"{name}: GNM stage type {gnm_type} != expected {expected_type}")
    target_byte = data[gnm_off + 11]
    if target_byte != target:
        raise ValueError(f"{name}: GNM target GPU mode {target_byte} != expected {target}")
    orb = data.find(b"OrbShdr")
    if orb < 0:
        raise ValueError(f"{name}: 'OrbShdr' binary info signature not found")
    if orb < 0x24 + 0x10:
        raise ValueError(f"{name}: 'OrbShdr' overlaps shader headers")
    if orb + 0x1C > len(data):
        raise ValueError(f"{name}: truncated GnmShaderBinaryInfo at 0x{orb:x}")
    length_field = struct.unpack_from("<I", data, orb + 8)[0]
    gcn_code_size = (length_field >> 8) & 0xFFFFFF
    num_slots = data[orb + 13]
    chunk_off = data[orb + 12]
    hash0 = struct.unpack_from("<I", data, orb + 16)[0]
    hash1 = struct.unpack_from("<I", data, orb + 20)[0]
    stored_crc = struct.unpack_from("<I", data, orb + 24)[0]
    if hash0 == 0 and hash1 == 0:
        raise ValueError(f"{name}: shader hash is zero")
    if gcn_code_size == 0:
        raise ValueError(f"{name}: GCN code size is zero")
    if gcn_code_size > orb - (0x24 + 0x10):
        raise ValueError(f"{name}: GCN code size {gcn_code_size} does not fit before OrbShdr")
    if num_slots > 0:
        if chunk_off == 0:
            raise ValueError(f"{name}: numinputusageslots={num_slots} but chunk offset is 0")
        slot_off = orb - chunk_off * 4
        if slot_off < 0x24 + 0x10:
            raise ValueError(f"{name}: input usage slots precede shader headers")
    code_start = orb - gcn_code_size
    pad_len = (-gcn_code_size) & 0x7
    crc_region = (data[code_start:orb] + bytes(pad_len) +
                  data[orb:orb + 24])
    computed_crc = ps4_crc32(crc_region)
    if computed_crc != stored_crc:
        raise ValueError(
            f"{name}: PS4 CRC32 mismatch (stored 0x{stored_crc:08x}, computed 0x{computed_crc:08x})")
    return {
        "file": name,
        "size": len(data),
        "sha256": sha256_bytes(data),
        "pssl_version": f"{vermajor}.{verminor}",
        "pssl_codesize": pssl_codesize,
        "gnm_type": gnm_type,
        "gnm_target": target_byte,
        "gcn_code_size": gcn_code_size,
        "orbshdr_offset": orb,
        "num_input_usage_slots": num_slots,
        "shader_hash": f"{hash1:08x}{hash0:08x}",
        "crc32": f"0x{stored_crc:08x}",
    }


def shader_manifest_digest(shader_bytes: dict) -> tuple[str, int, str]:
    """Return (crlf_sha256, bytes, lf_sha256) for the sorted manifest JSON."""
    entries = []
    for name in sorted(shader_bytes):
        entries.append(validate_sb_one(name, shader_bytes[name], target=1))
    doc = {"schema": 1, "target": "base", "gnm_target_mode": 1, "shaders": entries}
    text = json.dumps(doc, indent=2) + "\n"
    crlf = text.replace("\n", "\r\n").encode("utf-8")
    lf = text.encode("utf-8")
    return sha256_bytes(crlf), len(crlf), sha256_bytes(lf)


# --------------------------------------------------------------------------
# Main audit
# --------------------------------------------------------------------------
def run_audit(args) -> dict:
    spec = json.loads(pathlib.Path(args.spec).read_text(encoding="utf-8"))
    extras_src = json.loads(pathlib.Path(args.extras_source).read_text(encoding="utf-8"))
    checks: list = []
    measurements: dict = {}
    root = pathlib.Path(args.uroot)
    pkg_path = pathlib.Path(args.pkg)
    elf_path = pathlib.Path(args.elf)

    def tree_hash(rel: str):
        p = root / rel
        if not p.is_file():
            return None
        if rel not in hash_cache:
            hash_cache[rel] = sha256_file(p)
        return hash_cache[rel]

    hash_cache: dict = {}

    # ---------------- package identity / label / split ----------------
    cand = spec["candidate"]
    pkg_exists = pkg_path.is_file()
    pkg_bytes = pkg_size = pkg_sha = None
    pkg_magic = None
    pkg_label_ok = False
    if pkg_exists:
        pkg_size, pkg_sha = sha256_file(pkg_path)
        with pkg_path.open("rb") as fh:
            pkg_magic = fh.read(4).hex()
        name = pkg_path.name
        label_hits = [t for t in cand["forbidden_pkg_name_tokens"]
                      if t.lower() in name.lower()]
        pkg_label_ok = (name == cand["pkg_name"] and not label_hits)
        add(checks, "package_label", pkg_label_ok, {
            "name": name, "expected_name": cand["pkg_name"],
            "forbidden_token_hits": label_hits,
        })
        withdrawn_hit = pkg_sha in set(cand.get("withdrawn_pkg_sha256", []))
        add(checks, "package_identity",
            pkg_sha == cand["pkg_sha256"] and pkg_size == cand["pkg_bytes"]
            and pkg_magic == cand["pkg_magic"]
            and pkg_size <= cand.get("pkg_max_bytes", 4 * 1024 ** 3)
            and not withdrawn_hit,
            {
                "bytes": pkg_size, "sha256": pkg_sha, "magic": pkg_magic,
                "expected_bytes": cand["pkg_bytes"], "expected_sha256": cand["pkg_sha256"],
                "expected_magic": cand["pkg_magic"],
                "withdrawn_sha_hit": withdrawn_hit,
            })
        # split-release siblings: <pkg_name>.0/.1/.part* etc.
        sibs = []
        pdir = pkg_path.parent
        pat = re.compile(r"^" + re.escape(cand["pkg_name"].rsplit(".", 1)[0]) + r"\.(pkg\.\d+|\d+|part\d*|chunk\d*)$")
        for ent in pdir.iterdir():
            if ent.name == pkg_path.name:
                continue
            if pat.match(ent.name) or ent.name.startswith(pkg_path.name + "."):
                sibs.append(ent.name)
        add(checks, "package_not_split", len(sibs) == 0, {
            "sibling_chunk_files": sorted(sibs),
            "split_chunk_limit_bytes_hint": 1992294400,
        })
    else:
        add(checks, "package_label", False, "PKG file missing")
        add(checks, "package_identity", False, "PKG file missing")
        add(checks, "package_not_split", False, "PKG file missing")

    # ---------------- PkgTool logs ----------------
    if args.pkg_validate_log:
        logp = pathlib.Path(args.pkg_validate_log)
        if logp.is_file():
            lines = logp.read_text(encoding="utf-8", errors="replace").splitlines()
            ok_lines = [l for l in lines if l.strip().startswith("[OK]")]
            fail_lines = [l for l in lines if l.strip().startswith("[FAIL]")]
            types = {}
            for l in ok_lines:
                m = re.search(r"\((\w+)\)", l)
                if m:
                    types[m.group(1)] = types.get(m.group(1), 0) + 1
            add(checks, "pkgtool_pkg_validate_log",
                len(fail_lines) == 0 and len(ok_lines) == 28
                and types == {"Hash": 25, "Limit": 1, "Signature": 2},
                {"ok_checks": len(ok_lines), "fail_checks": len(fail_lines), "ok_types": types})
        else:
            add(checks, "pkgtool_pkg_validate_log", False, "log file missing")
    if args.pkg_listentries_log:
        logp = pathlib.Path(args.pkg_listentries_log)
        if logp.is_file():
            lines = [l.strip() for l in logp.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
            entries = []
            for l in lines:
                m = re.match(r"^0x[0-9A-Fa-f]+\s+0x[0-9A-Fa-f]+\s+[0-9A-Fa-f]+\s+\d+\s+(?:\d+\s+)?(\S+)$", l)
                if m:
                    entries.append(m.group(1))
            expected_names = ["DIGESTS", "ENTRY_KEYS", "IMAGE_KEY", "GENERAL_DIGESTS", "METAS",
                              "ENTRY_NAMES", "LICENSE_DAT", "LICENSE_INFO", "PSRESERVED_DAT",
                              "PARAM_SFO", "PLAYGO_CHUNK_DAT", "PLAYGO_CHUNK_SHA",
                              "PLAYGO_MANIFEST_XML", "ICON0_PNG"]
            add(checks, "pkgtool_pkg_listentries_log",
                entries == expected_names,
                {"entry_count": len(entries), "entries": entries})
        else:
            add(checks, "pkgtool_pkg_listentries_log", False, "log file missing")

    # ---------------- SFO / ICON0 entries ----------------
    if args.param_sfo:
        sfo_spec = spec["sfo_entry"]
        p = pathlib.Path(args.param_sfo)
        if p.is_file():
            b = p.read_bytes()
            missing_lits = [s for s in sfo_spec["required_literals"]
                            if s.encode("utf-8") not in b]
            okay = len(b) == sfo_spec["bytes"] and sha256_bytes(b) == sfo_spec["sha256"] and not missing_lits
            add(checks, "sfo_entry", okay, {
                "bytes": len(b), "sha256": sha256_bytes(b),
                "expected_bytes": sfo_spec["bytes"], "expected_sha256": sfo_spec["sha256"],
                "missing_literals": missing_lits,
            })
        else:
            add(checks, "sfo_entry", False, "param.sfo entry file missing")
    if args.icon0:
        ic_spec = spec["icon0_entry"]
        p = pathlib.Path(args.icon0)
        if p.is_file():
            b = p.read_bytes()
            png_ok = b[:8] == b"\x89PNG\r\n\x1a\n"
            w = h = None
            if png_ok and len(b) >= 24 and b[12:16] == b"IHDR":
                w, h = struct.unpack(">II", b[16:24])
            okay = (len(b) == ic_spec["bytes"] and sha256_bytes(b) == ic_spec["sha256"]
                    and png_ok and w == ic_spec["png_width"] and h == ic_spec["png_height"])
            add(checks, "icon0_entry", okay, {
                "bytes": len(b), "sha256": sha256_bytes(b), "png": png_ok,
                "width": w, "height": h,
            })
        else:
            add(checks, "icon0_entry", False, "icon0 entry file missing")

    # ---------------- tree hashing + layout ----------------
    if not root.is_dir():
        add(checks, "layout_counts", False, "uroot directory missing")
        tree_files = []
    else:
        rels = []
        for dirpath, _dirnames, filenames in os.walk(root):
            for fn in filenames:
                p = pathlib.Path(dirpath) / fn
                rel = p.relative_to(root).as_posix()
                rels.append(rel)
        rels.sort()
        for rel in rels:
            tree_hash(rel)
        tree_files = rels
        total_bytes = sum(hash_cache[r][0] for r in rels)
        top = {}
        for r in rels:
            t = r.split("/")[0]
            top[t] = top.get(t, 0) + 1
        forbidden_present = [r for r in rels
                             if r.split("/")[-1] in set(spec["layout"].get("forbidden_member_names", []))]
        add(checks, "layout_counts",
            len(rels) == spec["layout"]["file_count"]
            and total_bytes == spec["layout"]["total_bytes"]
            and top == spec["layout"]["top_counts"]
            and not forbidden_present,
            {"file_count": len(rels), "total_bytes": total_bytes,
             "top_counts": top, "expected_top_counts": spec["layout"]["top_counts"],
             "forbidden_members_present": forbidden_present})
        measurements["uroot_total_bytes"] = total_bytes
        measurements["uroot_file_count"] = len(rels)
    # core files
    core_bad = []
    core_meas = {}
    for rel, exp in spec["core_files"].items():
        got = tree_hash(rel)
        core_meas[rel] = {"bytes": got[0], "sha256": got[1]} if got else None
        if not got or got[0] != exp["bytes"] or got[1] != exp["sha256"]:
            core_bad.append(rel)
    add(checks, "core_files", not core_bad, {"mismatches": core_bad, "files": core_meas})

    # ---------------- boot pins ----------------
    boot_detail = {}
    boot_bad = []
    for pin in spec["boot_pins"]:
        got = tree_hash(pin["path"])
        ok = bool(got and got[0] == pin["bytes"] and got[1] == pin["sha256"])
        boot_detail[pin["path"]] = {
            "present": got is not None,
            "bytes": got[0] if got else None,
            "sha256": got[1] if got else None,
            "expected_bytes": pin["bytes"], "expected_sha256": pin["sha256"],
            "git_5ad3c14a_sha256": pin.get("git_5ad3c14a_sha256"),
            "ok": ok,
        }
        if not ok:
            boot_bad.append(pin["path"])
    add(checks, "boot_pins", not boot_bad, {"mismatches": boot_bad, "pins": boot_detail})

    # ---------------- uniform720 manifest ----------------
    m_spec = spec["uniform720_manifest"]
    copy_detail = {}
    copy_bad = []
    canonical_copy = None
    for rel in m_spec["copies"]:
        got = tree_hash(rel)
        ok = bool(got and got[0] == m_spec["bytes"] and got[1] == m_spec["canonical_sha256"])
        copy_detail[rel] = {"bytes": got[0] if got else None,
                            "sha256": got[1] if got else None, "ok": ok}
        if not ok:
            copy_bad.append(rel)
        if got and got[1] == m_spec["canonical_sha256"] and canonical_copy is None:
            canonical_copy = rel
    if canonical_copy is None and tree_files:
        canonical_copy = "movies/prepared_movies_manifest.json"
    add(checks, "uniform720_manifest_copies", not copy_bad and len(copy_detail) == 3, {
        "copies": copy_detail, "mismatches": copy_bad,
        "stale_rejected_sha256": m_spec.get("stale_rejected_sha256", []),
    })

    manifest_doc = None
    manifest_error = None
    if canonical_copy and tree_hash(canonical_copy):
        try:
            manifest_doc = json.loads((root / canonical_copy).read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            manifest_error = str(exc)
    else:
        manifest_error = "canonical manifest copy missing"
    sem_errors = []
    if manifest_doc is None:
        sem_errors.append(f"parse: {manifest_error}")
    else:
        if manifest_doc.get("schema") != m_spec["schema"]:
            sem_errors.append(f"schema={manifest_doc.get('schema')}")
        if manifest_doc.get("policy") != m_spec["policy"]:
            sem_errors.append(f"policy={manifest_doc.get('policy')}")
        videos = manifest_doc.get("videos")
        if not isinstance(videos, list) or len(videos) != m_spec["video_count"]:
            sem_errors.append(f"videos_count={len(videos) if isinstance(videos, list) else None}")
            videos = videos if isinstance(videos, list) else []
        summary = manifest_doc.get("summary") or {}
        for k, v in (("inputs", 85), ("outputs", 85), ("passed", 85), ("failed", 0),
                     ("escalated", 0), ("output_bytes", m_spec["output_bytes"])):
            if summary.get(k) != v:
                sem_errors.append(f"summary.{k}={summary.get(k)!r}!={v!r}")
        if summary.get("actions") != {"transcode": 85}:
            sem_errors.append(f"summary.actions={summary.get('actions')!r}")
        if summary.get("output_resolutions") != m_spec["output_resolutions"]:
            sem_errors.append(f"summary.output_resolutions={summary.get('output_resolutions')!r}")
        if summary.get("output_video_profiles") != m_spec["output_video_profiles"]:
            sem_errors.append(f"summary.output_video_profiles={summary.get('output_video_profiles')!r}")
        if summary.get("pack_digest_sha256") != m_spec["pack_digest_sha256"]:
            sem_errors.append(f"summary.pack_digest_sha256={summary.get('pack_digest_sha256')!r}")
        digest_lines = []
        seen_out = set()
        total_out = 0
        for i, v in enumerate(videos):
            idx = v.get("index")
            if idx != i:
                sem_errors.append(f"v[{i}].index={idx}")
            if v.get("ok") is not True or v.get("errors"):
                sem_errors.append(f"v[{i}].ok/errors")
            out = v.get("output") or {}
            inp = v.get("input") or {}
            if out.get("width") != m_spec["width"] or out.get("height") != m_spec["height"]:
                sem_errors.append(f"v[{i}].output.dims={out.get('width')}x{out.get('height')}")
            if out.get("video_codec") != "h264" or out.get("profile") != "High" or out.get("level") != 40:
                sem_errors.append(f"v[{i}].output.codec={out.get('video_codec')}/{out.get('profile')}/{out.get('level')}")
            if out.get("pix_fmt") != "yuv420p":
                sem_errors.append(f"v[{i}].output.pix_fmt={out.get('pix_fmt')}")
            if out.get("faststart") is not True or out.get("has_ctts") is not False:
                sem_errors.append(f"v[{i}].output.faststart/ctts")
            verify = v.get("verify") or {}
            for fk in ("probe", "decode", "faststart", "no_ctts", "frames", "fps", "duration", "audio"):
                if verify.get(fk) is not True:
                    sem_errors.append(f"v[{i}].verify.{fk}")
            if verify.get("errors"):
                sem_errors.append(f"v[{i}].verify.errors")
            rel = v.get("output_relpath")
            if rel != f"movies/movie_{i:02d}.mp4":
                sem_errors.append(f"v[{i}].output_relpath={rel}")
            if rel in seen_out:
                sem_errors.append(f"v[{i}].duplicate_relpath")
            seen_out.add(rel)
            total_out += out.get("bytes", 0)
            digest_lines.append(
                f"{idx}\t{v.get('action')}\t{inp.get('sha256')}\t{out.get('sha256')}\t{out.get('bytes')}\n")
        if total_out != m_spec["output_bytes"]:
            sem_errors.append(f"sum(output.bytes)={total_out}")
        recomputed = sha256_bytes("".join(digest_lines).encode("ascii"))
        if recomputed != m_spec["pack_digest_sha256"]:
            sem_errors.append(f"recomputed_pack_digest={recomputed}")
        sem_detail = {
            "videos": len(videos), "sum_output_bytes": total_out,
            "recomputed_pack_digest": recomputed, "error_count": len(sem_errors),
            "errors_sample": sem_errors[:12],
        }
        measurements["manifest_recomputed_pack_digest"] = recomputed
    add(checks, "uniform720_manifest_semantics", not sem_errors,
        sem_detail if manifest_doc is not None else {"error_count": len(sem_errors), "errors_sample": sem_errors[:12]})

    # ---------------- movie payloads (movies/ + assets/video/ + MP4 probe) ----------------
    payload_errors = []
    mp4_errors = []
    payload_files_checked = 0
    mp4_checked = 0
    if manifest_doc and isinstance(manifest_doc.get("videos"), list):
        for i, v in enumerate(manifest_doc["videos"]):
            out = v.get("output") or {}
            sha = out.get("sha256")
            nbytes = out.get("bytes")
            for rel in (f"movies/movie_{i:02d}.mp4", f"assets/video/movie_{i:02d}.mp4"):
                got = tree_hash(rel)
                payload_files_checked += 1
                if not got:
                    payload_errors.append(f"{rel}: missing")
                elif got[0] != nbytes or got[1] != sha:
                    payload_errors.append(f"{rel}: got {got[0]}B/{got[1][:12]} want {nbytes}B/{str(sha)[:12]}")
            got_m = tree_hash(f"movies/movie_{i:02d}.mp4")
            if got_m:
                data = (root / f"movies/movie_{i:02d}.mp4").read_bytes()
                probe = mp4_probe(data)
                mp4_checked += 1
                max_w = max((d[0] for d in probe["tkhd_dims"]), default=0)
                max_h = max((d[1] for d in probe["tkhd_dims"]), default=0)
                want_audio = bool(out.get("has_audio"))
                audio_ok = ("mp4a" in probe["stsd_formats"]) == want_audio
                if not (probe["parse_ok"] and probe["has_ftyp"] and probe["moov_before_mdat"]
                        and not probe["ctts_found"] and max_w == m_spec["width"]
                        and max_h == m_spec["height"] and "avc1" in probe["stsd_formats"]
                        and audio_ok):
                    mp4_errors.append(
                        f"movie_{i:02d}: dims={max_w}x{max_h} faststart={probe['moov_before_mdat']} "
                        f"ctts={probe['ctts_found']} formats={probe['stsd_formats']}")
        add(checks, "uniform720_movie_payloads",
            not payload_errors and payload_files_checked == 170,
            {"files_checked": payload_files_checked, "errors": payload_errors[:12],
             "error_count": len(payload_errors)})
        add(checks, "uniform720_mp4_containers",
            not mp4_errors and mp4_checked == m_spec["video_count"],
            {"mp4_checked": mp4_checked, "error_count": len(mp4_errors),
             "errors": mp4_errors[:12]})
    else:
        add(checks, "uniform720_movie_payloads", False, "manifest not parseable")
        add(checks, "uniform720_mp4_containers", False, "manifest not parseable")

    # ---------------- original-game coverage (video_inventory.json) ----------------
    inv_errors = []
    inv_checked = 0
    inv_path = "analysis/video/video_inventory.json"
    inv_doc = None
    if tree_hash(inv_path):
        try:
            inv_doc = json.loads((root / inv_path).read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            inv_errors.append(f"inventory parse: {exc}")
    else:
        inv_errors.append("video_inventory.json missing")
    if inv_doc and manifest_doc and isinstance(manifest_doc.get("videos"), list):
        inv_movies = inv_doc.get("movies") or []
        inv_by_name = {m.get("name"): m for m in inv_movies}
        if len(inv_movies) != 85:
            inv_errors.append(f"inventory movies count={len(inv_movies)}")
        covered = set()
        for i, v in enumerate(manifest_doc["videos"]):
            fn = v.get("filename") or ""
            name = fn[:-4] if fn.lower().endswith(".mp4") else fn
            m = inv_by_name.get(name)
            if not m:
                inv_errors.append(f"v[{i}] {name}: not in inventory")
                continue
            covered.add(name)
            inp = v.get("input") or {}
            if m.get("sha256") != inp.get("sha256"):
                inv_errors.append(f"v[{i}] {name}: source sha mismatch")
            if m.get("data_size") != inp.get("bytes"):
                inv_errors.append(f"v[{i}] {name}: source bytes mismatch")
            if m.get("pak_path_relative_to_mount") != v.get("source_relpath"):
                inv_errors.append(f"v[{i}] {name}: source_relpath mismatch")
            inv_checked += 1
        if covered != set(inv_by_name):
            inv_errors.append(f"coverage {len(covered)}/{len(inv_by_name)}")
    add(checks, "uniform720_original_inventory",
        not inv_errors and inv_checked == 85,
        {"checked": inv_checked, "error_count": len(inv_errors), "errors": inv_errors[:12]})

    # ---------------- shaders ----------------
    sh_spec = spec["shaders"]
    sh_errors = []
    sh_bytes = {}
    for s in sh_spec["files"]:
        rel = "assets/shaders/" + s["name"]
        got = tree_hash(rel)
        if not got:
            sh_errors.append(f"{rel}: missing")
            continue
        if got[0] != s["bytes"] or got[1] != s["sha256"]:
            sh_errors.append(f"{rel}: got {got[0]}B/{got[1][:12]} want {s['bytes']}B/{s['sha256'][:12]}")
            continue
        sh_bytes[s["name"]] = (root / rel).read_bytes()
    # exactly 7 files in assets/shaders
    sh_dir = root / "assets" / "shaders"
    actual_shader_names = sorted(p.name for p in sh_dir.iterdir()) if sh_dir.is_dir() else []
    if actual_shader_names != sorted(s["name"] for s in sh_spec["files"]):
        sh_errors.append(f"shader dir entries={actual_shader_names}")
    sh_manifest_sha = None
    if len(sh_bytes) == len(sh_spec["files"]):
        try:
            crlf_sha, nbytes, lf_sha = shader_manifest_digest(sh_bytes)
            sh_manifest_sha = crlf_sha
            if crlf_sha != sh_spec["manifest_sha256"] or nbytes != sh_spec["manifest_bytes"]:
                sh_errors.append(
                    f"shader manifest sha={crlf_sha} bytes={nbytes} want {sh_spec['manifest_sha256']}/{sh_spec['manifest_bytes']}")
        except Exception as exc:  # noqa: BLE001
            sh_errors.append(f"shader validation: {exc}")
    add(checks, "shaders", not sh_errors,
        {"errors": sh_errors[:12], "error_count": len(sh_errors),
         "shader_manifest_sha256": sh_manifest_sha})
    measurements["shader_manifest_sha256"] = sh_manifest_sha

    # ---------------- bundle manifest / packs / loose movies ----------------
    b_spec = spec["bundle"]
    bm_rel = "assets/manifest.json"
    bm_got = tree_hash(bm_rel)
    bm_doc = None
    bm_errors = []
    if not bm_got:
        bm_errors.append("assets/manifest.json missing")
    else:
        if bm_got[0] != b_spec["manifest_bytes"] or bm_got[1] != b_spec["manifest_sha256"]:
            bm_errors.append(f"manifest bytes/sha {bm_got[0]}/{bm_got[1]} != {b_spec['manifest_bytes']}/{b_spec['manifest_sha256']}")
        try:
            bm_doc = json.loads((root / bm_rel).read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            bm_errors.append(f"parse: {exc}")
    if bm_doc is not None:
        if bm_doc.get("schema") != b_spec["schema"]:
            bm_errors.append(f"schema={bm_doc.get('schema')}")
        if bm_doc.get("build_id") != b_spec["build_id"]:
            bm_errors.append(f"build_id={bm_doc.get('build_id')}")
        if len(bm_doc.get("packs") or []) != b_spec["packs"]:
            bm_errors.append(f"packs={len(bm_doc.get('packs') or [])}")
        if len(bm_doc.get("entries") or []) != b_spec["entries"]:
            bm_errors.append(f"entries={len(bm_doc.get('entries') or [])}")
        loose = [e for e in bm_doc.get("entries") or [] if e.get("storage") == "loose"]
        if len(loose) != b_spec["loose_entries"]:
            bm_errors.append(f"loose={len(loose)}")
    add(checks, "bundle_manifest", not bm_errors,
        {"errors": bm_errors[:12],
         "measured": {"bytes": bm_got[0], "sha256": bm_got[1]} if bm_got else None})

    # packs
    pack_errors = []
    pack_measured = {}
    expected_pack_paths = {p["path"] for p in b_spec["pack_list"]}
    pack_dir = root / "assets" / "packs"
    actual_pack_files = sorted(p.relative_to(root / "assets").as_posix()
                               for p in pack_dir.iterdir()) if pack_dir.is_dir() else []
    if set(actual_pack_files) != expected_pack_paths:
        pack_errors.append(f"pack files set mismatch: {sorted(set(actual_pack_files) ^ expected_pack_paths)}")
    for p in b_spec["pack_list"]:
        rel = "assets/" + p["path"]
        got = tree_hash(rel)
        pack_measured[p["path"]] = {"bytes": got[0], "sha256": got[1]} if got else None
        if not got:
            pack_errors.append(f"{rel}: missing")
            continue
        if got[0] != p["bytes"] or got[1] != p["sha256"]:
            pack_errors.append(f"{rel}: got {got[0]}/{got[1][:12]} want {p['bytes']}/{p['sha256'][:12]}")
        sums_sha = b_spec["sha256sums"].get(p["path"])
        if sums_sha != got[1]:
            pack_errors.append(f"{rel}: SHA256SUMS mismatch")
    if bm_doc is not None:
        mpacks = {pk.get("path"): pk for pk in bm_doc.get("packs") or []}
        for p in b_spec["pack_list"]:
            mp = mpacks.get(p["path"])
            if not mp or mp.get("sha256") != p["sha256"] or mp.get("bytes") != p["bytes"]:
                pack_errors.append(f"{p['path']}: bundle manifest pack record mismatch")
        pack_sum = sum((mpacks.get(p["path"], {}).get("bytes", 0)) for p in b_spec["pack_list"])
        if pack_sum != b_spec["pack_bytes_total"]:
            pack_errors.append(f"pack_sum={pack_sum}")
    add(checks, "bundle_packs", not pack_errors,
        {"error_count": len(pack_errors), "errors": pack_errors[:12],
         "packs": len(pack_measured)})

    # loose movies (assets/video/)
    loose_errors = []
    loose_measured = 0
    if bm_doc is not None:
        loose = [e for e in bm_doc.get("entries") or [] if e.get("storage") == "loose"]
        loose_names = set()
        for e in loose:
            relpath = e.get("path")  # video/movie_XX.mp4
            rel = "assets/" + relpath
            loose_names.add(relpath)
            got = tree_hash(rel)
            loose_measured += 1
            if not got:
                loose_errors.append(f"{rel}: missing")
                continue
            if got[0] != e.get("size") or got[1] != e.get("sha256"):
                loose_errors.append(f"{rel}: bytes/sha mismatch vs bundle manifest entry")
            if b_spec["sha256sums"].get(relpath) != got[1]:
                loose_errors.append(f"{rel}: SHA256SUMS mismatch")
        if loose_names != {f"video/movie_{i:02d}.mp4" for i in range(85)}:
            loose_errors.append("loose entry names not movie_00..84")
        if sum(e.get("size", 0) for e in loose) != b_spec["loose_bytes_total"]:
            loose_errors.append("loose bytes total mismatch")
        # SHA256SUMS map completeness: 96 paths = manifest.json + 10 packs + 85 video
        expected_sum_paths = {"manifest.json"} | expected_pack_paths | {f"video/movie_{i:02d}.mp4" for i in range(85)}
        if set(b_spec["sha256sums"].keys()) != expected_sum_paths:
            loose_errors.append("spec sha256sums path set mismatch")
        if b_spec["sha256sums"].get("manifest.json") != (bm_got[1] if bm_got else None):
            loose_errors.append("manifest.json SHA256SUMS mismatch")
    else:
        loose_errors.append("bundle manifest not parseable")
    # exact assets/video directory contents
    av_dir = root / "assets" / "video"
    av_files = sorted(p.name for p in av_dir.iterdir()) if av_dir.is_dir() else []
    if av_files != [f"movie_{i:02d}.mp4" for i in range(85)]:
        loose_errors.append(f"assets/video entries mismatch ({len(av_files)})")
    add(checks, "bundle_loose_movies", not loose_errors,
        {"checked": loose_measured, "error_count": len(loose_errors), "errors": loose_errors[:12]})

    # ---------------- extras (321 = 313 runtime extras + 8 assets extras) ----------------
    exp_map = {}
    for e in extras_src["files"]:
        exp_map[e["path"]] = {"bytes": e["bytes"], "sha256": e["sha256"],
                              "git_5ad3c14a_sha256": e.get("git_5ad3c14a_sha256")}
    for e in spec["extras"]["assets_extras"]:
        exp_map[e["path"]] = {"bytes": e["bytes"], "sha256": e["sha256"], "git_5ad3c14a_sha256": None}
    core_prefixes = ("sce_sys/", "sce_module/")
    core_exact = {"eboot.bin", "assets/manifest.json"}
    core_prefix_assets = ("assets/packs/", "assets/video/")
    actual_extras = {}
    for rel in tree_files:
        if rel in core_exact or rel.startswith(core_prefixes) or rel.startswith(core_prefix_assets):
            continue
        actual_extras[rel] = tree_hash(rel)
    missing = sorted(set(exp_map) - set(actual_extras))
    unexpected = sorted(set(actual_extras) - set(exp_map))
    actual_extra_bytes = sum(v[0] for v in actual_extras.values())
    extra_top = {}
    for rel in actual_extras:
        t = rel.split("/")[0]
        extra_top[t] = extra_top.get(t, 0) + 1
    add(checks, "extras_set",
        len(actual_extras) == spec["extras"]["count"]
        and len(exp_map) == spec["extras"]["count"]
        and actual_extra_bytes == spec["extras"]["total_bytes"]
        and not missing and not unexpected
        and extra_top == {"analysis": 184, "assets": 8, "data": 43, "movies": 86},
        {"actual_count": len(actual_extras), "expected_count": spec["extras"]["count"],
         "actual_total_bytes": actual_extra_bytes,
         "expected_total_bytes": spec["extras"]["total_bytes"],
         "top_breakdown": extra_top,
         "missing": missing[:12], "missing_count": len(missing),
         "unexpected": unexpected[:12], "unexpected_count": len(unexpected)})
    hash_errors = []
    git_checked = 0
    git_match = 0
    for rel, exp in exp_map.items():
        got = actual_extras.get(rel)
        if not got:
            hash_errors.append(f"{rel}: missing")
            continue
        if got[0] != exp["bytes"] or got[1] != exp["sha256"]:
            hash_errors.append(f"{rel}: got {got[0]}B/{got[1][:12]} want {exp['bytes']}B/{exp['sha256'][:12]}")
        if exp.get("git_5ad3c14a_sha256"):
            git_checked += 1
            if got[1] == exp["git_5ad3c14a_sha256"]:
                git_match += 1
    add(checks, "extras_hashes", not hash_errors,
        {"checked": len(exp_map) - len(missing), "error_count": len(hash_errors),
         "errors": hash_errors[:12],
         "git_5ad3c14a_tracked_checked": git_checked,
         "git_5ad3c14a_match": git_match})

    # ---------------- ELF + eboot identity/content/binding ----------------
    e_spec = spec["candidate"]
    elf_bytes = elf_path.read_bytes() if elf_path.is_file() else None
    if elf_bytes is not None:
        elf_sha = sha256_bytes(elf_bytes)
        add(checks, "elf_identity",
            len(elf_bytes) == e_spec["elf_bytes"] and elf_sha == e_spec["elf_sha256"],
            {"bytes": len(elf_bytes), "sha256": elf_sha,
             "expected_bytes": e_spec["elf_bytes"], "expected_sha256": e_spec["elf_sha256"]})
        tok = spec["elf_rules"]["shader_token"].encode("ascii")
        sub_count = elf_bytes.count(tok)
        wrap_count = elf_bytes.count(b"\x00" + tok + b"\x00")
        add(checks, "elf_shader_path",
            sub_count == spec["elf_rules"]["wrapped_token_count"]
            and wrap_count == spec["elf_rules"]["wrapped_token_count"],
            {"substring_count": sub_count, "nul_wrapped_count": wrap_count,
             "expected_wrapped_count": spec["elf_rules"]["wrapped_token_count"],
             "token": spec["elf_rules"]["shader_token"]})
        host_counts = {}
        for forb in spec["elf_rules"]["forbidden_substrings"]:
            host_counts[forb] = elf_bytes.count(forb.encode("utf-8"))
        add(checks, "elf_no_host_tokens", all(v == 0 for v in host_counts.values()),
            {"counts": host_counts})
    else:
        add(checks, "elf_identity", False, "ELF file missing")
        add(checks, "elf_shader_path", False, "ELF file missing")
        add(checks, "elf_no_host_tokens", False, "ELF file missing")

    eboot = tree_hash("eboot.bin")
    eb_bytes = None
    if eboot:
        eb_bytes = (root / "eboot.bin").read_bytes()
        add(checks, "eboot_identity",
            len(eb_bytes) == e_spec["eboot_bytes"] and eboot[1] == e_spec["eboot_sha256"]
            and eb_bytes[:4].hex() == spec["eboot_rules"]["magic"],
            {"bytes": len(eb_bytes), "sha256": eboot[1], "magic": eb_bytes[:4].hex(),
             "expected_bytes": e_spec["eboot_bytes"], "expected_sha256": e_spec["eboot_sha256"],
             "expected_magic": spec["eboot_rules"]["magic"]})
        tok = spec["eboot_rules"]["shader_token"].encode("ascii")
        sub_count = eb_bytes.count(tok)
        wrap_count = eb_bytes.count(b"\x00" + tok + b"\x00")
        add(checks, "eboot_shader_path",
            sub_count == spec["eboot_rules"]["wrapped_token_count"]
            and wrap_count == spec["eboot_rules"]["wrapped_token_count"],
            {"substring_count": sub_count, "nul_wrapped_count": wrap_count,
             "expected_wrapped_count": spec["eboot_rules"]["wrapped_token_count"]})
        hcounts = {}
        for forb in spec["eboot_rules"]["forbidden_substrings"]:
            hcounts[forb] = eb_bytes.count(forb.encode("utf-8"))
        cd_count = eb_bytes.count(b"C:/")
        cd_ctx_ok = True
        cd_ctx = None
        if cd_count:
            pos = eb_bytes.find(b"C:/")
            nxt = eb_bytes.find(b"\x00", pos)
            seg = eb_bytes[pos:nxt] if nxt > 0 else b""
            prev_nul = pos > 0 and eb_bytes[pos - 1] == 0
            cd_ctx_ok = bool(cd_count <= spec["eboot_rules"]["allowed_c_drive_token_max"]
                             and prev_nul and seg.endswith(b".elf"))
            cd_ctx = seg.decode("latin1") if seg else None
        add(checks, "eboot_no_host_tokens",
            all(v == 0 for v in hcounts.values()) and cd_count <= spec["eboot_rules"]["allowed_c_drive_token_max"]
            and cd_ctx_ok,
            {"counts": hcounts, "c_drive_count": cd_count,
             "c_drive_context_ok": cd_ctx_ok, "c_drive_context": cd_ctx})
        # binding raw ELF <-> SELF payload
        bind = spec["eboot_rules"]["binding"]
        bind_errors = []
        matched = 0
        if elf_bytes is None:
            bind_errors.append("raw ELF missing")
        else:
            for key in ("ph0", "ph1", "ph2", "ph3a"):
                bo = bind[key]["eboot_off"]
                eo = bind[key]["elf_off"]
                ln = bind[key]["bytes"]
                if bo + ln > len(eb_bytes) or eo + ln > len(elf_bytes):
                    bind_errors.append(f"{key}: out of range")
                    continue
                a = eb_bytes[bo:bo + ln]
                b = elf_bytes[eo:eo + ln]
                if a == b:
                    matched += ln
                else:
                    diff = sum(1 for x, y in zip(a, b) if x != y)
                    bind_errors.append(f"{key}: {diff} byte(s) differ")
            p3 = bind["ph3b"]
            bo, eo, ln = p3["eboot_off"], p3["elf_off"], p3["bytes"]
            if bo + ln > len(eb_bytes) or eo + ln > len(elf_bytes):
                bind_errors.append("ph3b: out of range")
            else:
                a = eb_bytes[bo:bo + ln]
                b = elf_bytes[eo:eo + ln]
                poff = p3["patched_4_bytes"]["offset"]
                want_e = bytes.fromhex(p3["patched_4_bytes"]["eboot_hex"])
                want_f = bytes.fromhex(p3["patched_4_bytes"]["elf_hex"])
                if not (a[:poff] == b[:poff] and a[poff + 4:] == b[poff + 4:]
                        and a[poff:poff + 4] == want_e and b[poff:poff + 4] == want_f):
                    bind_errors.append("ph3b: tail mismatch")
                else:
                    matched += ln - 4
        add(checks, "elf_eboot_binding", not bind_errors,
            {"matched_pt_load_bytes": matched, "errors": bind_errors,
             "elf_header_inside_eboot": eb_bytes[0x120:0x124].hex(),
             "binding": bind})
    else:
        add(checks, "eboot_identity", False, "eboot.bin missing")
        add(checks, "eboot_shader_path", False, "eboot.bin missing")
        add(checks, "eboot_no_host_tokens", False, "eboot.bin missing")
        add(checks, "elf_eboot_binding", False, "eboot.bin missing")

    # ---------------- metadata consistency (build-info / package-report) ----------------
    measured = {
        "pkg_bytes": pkg_size, "pkg_sha256": pkg_sha, "pkg_magic": pkg_magic,
        "elf_bytes": len(elf_bytes) if elf_bytes is not None else None,
        "elf_sha256": sha256_bytes(elf_bytes) if elf_bytes is not None else None,
        "eboot_bytes": len(eb_bytes) if eb_bytes is not None else None,
        "eboot_sha256": eboot[1] if eboot else None,
        "extras_count": len(actual_extras),
        "extras_bytes": actual_extra_bytes,
        "manifest_sha256": (tree_hash("movies/prepared_movies_manifest.json") or [None, None])[1],
        "bundle_manifest_sha256": bm_got[1] if bm_got else None,
        "bundle_packs": len(actual_pack_files) if pack_dir.is_dir() else 0,
        "bundle_entries": len(bm_doc.get("entries") or []) if bm_doc else None,
        "bundle_loose_entries": len([e for e in (bm_doc.get("entries") or []) if e.get("storage") == "loose"]) if bm_doc else None,
    }

    if args.build_info:
        bi_path = pathlib.Path(args.build_info)
        if bi_path.is_file():
            raw = bi_path.read_bytes()
            bi_sha = sha256_bytes(raw)
            kv = {}
            for line in raw.decode("utf-8", errors="replace").splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    kv[k.strip()] = v.strip()
            wanted = {
                "packaging": "ok", "package_mode": "full", "package_dry_run": "0",
                "render_ps4_gnm": "ON", "split_release": "0",
                "content_id": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                "title_id": "DGOD00001", "title": "Drunken Goddess Reflux", "version": "1.00",
                "pkg_name": cand["pkg_name"],
                "pkg_bytes": str(measured["pkg_bytes"]), "pkg_sha256": str(measured["pkg_sha256"]),
                "pkg_magic": str(measured["pkg_magic"]),
                "elf_bytes": str(measured["elf_bytes"]), "elf_sha256": str(measured["elf_sha256"]),
                "eboot_bytes": str(measured["eboot_bytes"]), "eboot_sha256": str(measured["eboot_sha256"]),
                "app_eboot_sha256": str(measured["eboot_sha256"]),
                "extra_file_count": str(measured["extras_count"]),
                "extra_file_list_count": "313",
                "extra_asset_file_count": str(measured["extras_count"]),
                "extra_asset_total_bytes": str(measured["extras_bytes"]),
                "prepared_movies_manifest_sha256": str(measured["manifest_sha256"]),
                "bundle_manifest_sha256": str(measured["bundle_manifest_sha256"]),
                "bundle_build_id": "game-bundle-v2",
                "bundle_packs": str(measured["bundle_packs"]),
                "bundle_entries": str(measured["bundle_entries"]),
                "bundle_loose_entries": str(measured["bundle_loose_entries"]),
                "bundle_pack_bytes": "2444803422", "bundle_loose_bytes": "118386369",
                "bundle_total_bytes": "2563189791", "bundle_budget_bytes": "2684354560",
                "bundle_budget_headroom": "121164769", "bundle_budget_compliant": "true",
                "bundle_reference_verified": "true",
                "app_fself": "created-from-elf", "report_status": "ok",
                "pkg_validate_ok_checks": "28", "pkg_validate_fail_checks": "0",
                "pkg_listentries_entries": "14",
                "pkg_extract_checked_files": "421", "pkg_extract_matched_files": "421",
            }
            field_bad = []
            for k, v in wanted.items():
                if kv.get(k) != v:
                    field_bad.append(f"{k}: got {kv.get(k)!r} want {v!r}")
            pin_bad = []
            if bi_sha != cand["build_info_sha256"] or len(raw) != cand["build_info_bytes"]:
                pin_bad.append(f"build-info bytes/sha {len(raw)}/{bi_sha} != {cand['build_info_bytes']}/{cand['build_info_sha256']}")
            add(checks, "metadata_build_info", not field_bad and not pin_bad,
                {"field_mismatches": field_bad, "pin_mismatches": pin_bad,
                 "bytes": len(raw), "sha256": bi_sha})
        else:
            add(checks, "metadata_build_info", False, "build-info.txt missing")
    if args.package_report:
        pr_path = pathlib.Path(args.package_report)
        if pr_path.is_file():
            raw = pr_path.read_bytes()
            pr_sha = sha256_bytes(raw)
            pr_err = []
            if pr_sha != cand["package_report_sha256"] or len(raw) != cand["package_report_bytes"]:
                pr_err.append(f"report pin mismatch {len(raw)}/{pr_sha}")
            try:
                rep = json.loads(raw.decode("utf-8"))
            except Exception as exc:  # noqa: BLE001
                rep = None
                pr_err.append(f"parse: {exc}")
            if rep is not None:
                if rep.get("status") != "ok" or rep.get("mode") != "full" or rep.get("dry_run") is not False:
                    pr_err.append("status/mode/dry_run")
                if rep.get("extra_asset_file_count") != 321 or rep.get("extra_asset_total_bytes") != 191388946:
                    pr_err.append("top-level extra counts")
                pkg = rep.get("package") or {}
                if (pkg.get("sha256") != measured["pkg_sha256"] or pkg.get("bytes") != measured["pkg_bytes"]
                        or pkg.get("name") != cand["pkg_name"]):
                    pr_err.append("package identity block")
                pv = pkg.get("pkg_validate") or {}
                if pv.get("exit_code") != 0 or pv.get("ok_checks") != 28 or pv.get("fail_checks") != 0:
                    pr_err.append("pkg_validate block")
                pl = pkg.get("pkg_listentries") or {}
                if pl.get("entries") != 14 or pl.get("has_icon0_png") is not True or pl.get("has_param_sfo") is not True:
                    pr_err.append("pkg_listentries block")
                sfo = pkg.get("sfo") or {}
                if sfo.get("fields") != {"APP_VER": "1.00", "CATEGORY": "gd",
                                         "CONTENT_ID": "IV0000-DGOD00001_00-DRUNKENGODDESS00",
                                         "TITLE": "Drunken Goddess Reflux", "TITLE_ID": "DGOD00001",
                                         "VERSION": "1.00"}:
                    pr_err.append("sfo fields")
                app = rep.get("app") or {}
                if (app.get("eboot") or {}).get("sha256") != measured["eboot_sha256"]:
                    pr_err.append("app.eboot")
                if (app.get("elf") or {}).get("sha256") != measured["elf_sha256"]:
                    pr_err.append("app.elf")
                st = rep.get("staging") or {}
                if st.get("file_count") != 423 or len(st.get("files") or []) != 423:
                    pr_err.append(f"staging.file_count={st.get('file_count')}/{len(st.get('files') or [])}")
                if len(st.get("extras") or []) != 321 or len(st.get("assets") or []) != 96:
                    pr_err.append("staging extras/assets count")
                # compare declared staging extras/assets/files vs measured
                rep_extras = {e["path"]: (e["bytes"], e["sha256"]) for e in st.get("extras") or []}
                if rep_extras != {k: (v[0], v[1]) for k, v in actual_extras.items()}:
                    diffk = sorted(set(rep_extras) ^ set(actual_extras))[:5]
                    valdiff = [k for k in set(rep_extras) & set(actual_extras)
                               if rep_extras[k] != (actual_extras[k][0], actual_extras[k][1])][:5]
                    pr_err.append(f"staging.extras != measured (keys {len(diffk)} vals {len(valdiff)})")
                rep_assets = {e["path"]: (e["bytes"], e["sha256"]) for e in st.get("assets") or []}
                meas_assets = {}
                for rel in tree_files:
                    if rel == "assets/manifest.json" or rel.startswith("assets/packs/") or rel.startswith("assets/video/"):
                        g = tree_hash(rel)
                        meas_assets[rel] = (g[0], g[1])
                if rep_assets != meas_assets:
                    pr_err.append(f"staging.assets != measured ({len(rep_assets)} vs {len(meas_assets)})")
                # staging.files: 423 entries = 422 tree files except keystone? + param.sfo + icon0.png
                rep_files = {e["path"]: (e["bytes"], e["sha256"]) for e in st.get("files") or []}
                file_mismatch = []
                for rel, (b, s) in rep_files.items():
                    if rel in ("sce_sys/param.sfo", "sce_sys/icon0.png"):
                        continue
                    if rel not in hash_cache:
                        file_mismatch.append(rel)
                    else:
                        if hash_cache[rel] != (b, s):
                            file_mismatch.append(rel)
                if file_mismatch:
                    pr_err.append(f"staging.files mismatch: {file_mismatch[:5]}")
                val = rep.get("validation") or {}
                pe = val.get("pkg_extract") or {}
                if pe.get("exit_code") != 0 or pe.get("checked_files") != 421 or pe.get("matched_files") != 421 or pe.get("mismatches") != []:
                    pr_err.append("validation.pkg_extract block")
                bm = val.get("bundle_manifest") or {}
                if bm.get("exit_code") != 0 or "packs=10 entries=2681" not in str(bm.get("line", "")) or "payloads=verified" not in str(bm.get("line", "")):
                    pr_err.append("validation.bundle_manifest block")
                bud = val.get("budget") or {}
                if bud.get("compliant") is not True or bud.get("total_bytes") != 2563189791:
                    pr_err.append("validation.budget block")
            add(checks, "metadata_package_report", not pr_err,
                {"errors": pr_err[:12], "error_count": len(pr_err), "bytes": len(raw), "sha256": pr_sha})
        else:
            add(checks, "metadata_package_report", False, "package-report.json missing")
    if args.reproduce:
        rp = pathlib.Path(args.reproduce)
        if rp.is_file():
            raw = rp.read_bytes()
            txt = raw.decode("utf-8", errors="replace")
            errs = []
            if len(raw) != cand["reproduce_bytes"] or sha256_bytes(raw) != cand["reproduce_sha256"]:
                errs.append("bytes/sha mismatch")
            if f"repo_commit_at_build='{cand['source_commit']}'" not in txt:
                errs.append("repo_commit_at_build line missing/mismatched")
            for needle in ("mode=full", "split_release=0"):
                if needle not in txt:
                    errs.append(f"{needle} missing")
            add(checks, "metadata_reproduce", not errs,
                {"errors": errs, "bytes": len(raw), "sha256": sha256_bytes(raw)})
        else:
            add(checks, "metadata_reproduce", False, "reproduce.sh missing")
    if args.sha256sums:
        sp = pathlib.Path(args.sha256sums)
        art = pathlib.Path(args.artifact_dir) if args.artifact_dir else pkg_path.parent
        if sp.is_file():
            raw = sp.read_bytes()
            entries = {}
            for line in raw.decode("utf-8", errors="replace").splitlines():
                m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line.strip())
                if m:
                    entries[m.group(2)] = m.group(1).lower()
            key_names = [cand["pkg_name"], "build-info.txt", "drunken_goddess.elf",
                         "drunken_goddess.eboot.bin", "drunken_goddess.oelf",
                         "package-report.json", "reproduce.sh"]
            errs = []
            checked = 0
            for name, want in entries.items():
                fp = art / name
                if fp.is_file():
                    if fp.stat().st_size > 800 * 1024 * 1024:
                        # pkg already hashed above
                        got = pkg_sha if name == cand["pkg_name"] else sha256_file(fp)[1]
                    else:
                        got = sha256_file(fp)[1]
                    checked += 1
                    if got != want:
                        errs.append(f"{name}: sha mismatch")
            for k in key_names:
                if k not in entries:
                    errs.append(f"{k}: not listed")
                elif not (art / k).is_file():
                    errs.append(f"{k}: file missing in artifact dir")
            add(checks, "metadata_sha256sums", not errs,
                {"errors": errs, "entries": len(entries), "checked_present": checked,
                 "file_bytes": len(raw), "file_sha256": sha256_bytes(raw)})
        else:
            add(checks, "metadata_sha256sums", False, "SHA256SUMS missing")

    failed = [c["id"] for c in checks if not c["ok"]]
    verdict = "PASS" if not failed else "FAIL"
    return {
        "schema": SCHEMA,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tool": "tools/ps4/p93/agent28/audit_staging_agent28.py",
        "inputs": {
            "uroot": str(root), "pkg": str(pkg_path), "elf": str(elf_path),
            "spec": str(pathlib.Path(args.spec)),
            "extras_source": str(pathlib.Path(args.extras_source)),
        },
        "verdict": verdict,
        "summary": {"checks_total": len(checks),
                    "checks_passed": len(checks) - len(failed),
                    "checks_failed": len(failed), "failed_ids": failed},
        "measurements": {
            **measured,
            "pkg_validate_log_ok": None,
            "uroot_total_bytes": measurements.get("uroot_total_bytes"),
            "shader_manifest_sha256": measurements.get("shader_manifest_sha256"),
            "manifest_recomputed_pack_digest": measurements.get("manifest_recomputed_pack_digest"),
        },
        "checks": checks,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--uroot", required=True, help="PkgTool-extracted uroot directory")
    ap.add_argument("--pkg", required=True, help="PKG file")
    ap.add_argument("--elf", required=True, help="standalone raw ELF built from source commit")
    ap.add_argument("--spec", required=True, help="expected final spec JSON (agent28 pins)")
    ap.add_argument("--extras-source", required=True, help="expected extras JSON (agent30 source hashes)")
    ap.add_argument("--build-info")
    ap.add_argument("--package-report")
    ap.add_argument("--reproduce")
    ap.add_argument("--sha256sums")
    ap.add_argument("--artifact-dir")
    ap.add_argument("--param-sfo")
    ap.add_argument("--icon0")
    ap.add_argument("--pkg-validate-log")
    ap.add_argument("--pkg-listentries-log")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    result = run_audit(args)
    text = json.dumps(result, indent=2) + "\n"
    if args.out:
        outp = pathlib.Path(args.out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(text, encoding="utf-8", newline="\n")
    print(f"AGENT28_STAGING_AUDIT_{result['verdict']} "
          f"checks={result['summary']['checks_passed']}/{result['summary']['checks_total']} "
          f"failed={result['summary']['checks_failed']}")
    if result["summary"]["failed_ids"]:
        print("FAILED: " + ", ".join(result["summary"]["failed_ids"]))
    else:
        for c in result["checks"]:
            print(f"  PASS {c['id']}")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
